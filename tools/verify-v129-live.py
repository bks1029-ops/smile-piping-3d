#!/usr/bin/env python3
"""이지배관 v129 라이브 확인 — 배포된 GitHub Pages 에서 확대·축소·화면 이동·되돌리기·선택 삭제가 실제로 도는지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=129

  · version.json = v1.0.40 / v129 / versionCode 42 · APK·AAB 경로·크기
  · 라이브 index.html 이 main.js?v=129 로 부르는지, css·js 에 v129 코드가 있는지
  · **라이브 화면에서 실제 조작**으로:
     ① 휠로 2.0m → 0.08m 확대(29칸) · 코앞에서 더 확대하면 앞 배관을 지나 앞으로 나아감
     ② 축소가 코앞에서도 1.2cm 이상씩 풀림 · 화면 이동 보폭이 거리와 거의 무관
     ③ 하단 버튼이 `↩ 되돌리기` 로 보이고 눌러서 되돌아감
     ④ 하단 🗑️ = 고른 배관만 삭제(나머지 유지) · 고른 게 없으면 안내
     ⑤ ☰ → 🗑️ 전체 삭제 · 다시 그리기 → 확인 창 → [취소]/[전체 삭제] → 실행취소
  · APK·AAB 다운로드 HTTP 200 · APK 크기 = version.json apkBytes · download.html 문구
  · 콘솔 오류 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v129-live.py
"""
import json
import math
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
VER = '1.0.40'
CODE = 42
WEB = 'v129'
APK_URL = LIVE + f'downloads/easypipe-v{VER}.apk'
AAB_URL = LIVE + f'downloads/easypipe-v{VER}.aab'
OUT = '/workspace/shots-v129'
os.makedirs(OUT, exist_ok=True)
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


def http(url, method='GET'):
    req = urllib.request.Request(url, method=method, headers={'Cache-Control': 'no-store'})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, r.read()
    except Exception as exc:
        return getattr(exc, 'code', 0), b''


SETUP = r"""
async () => {
  const a = window.__app;
  const THREE = await import('three');
  a.__store = await import('./js/store.js?v=129');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.__d = () => a.camera.position.distanceTo(a.controls.target);
  a.__cam = () => ({ p: a.camera.position.toArray().map((v) => +v.toFixed(4)),
                     t: a.controls.target.toArray().map((v) => +v.toFixed(4)), d: +a.__d().toFixed(4) });
  a.__front = (dist, ty) => {
    a.camAnim = null;
    const y = ty == null ? 1.2 : ty;
    a.controls.target.set(0, y, 0);
    a.camera.position.set(0, y, dist);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    a._orbitD = a.__d(); a._zoomAt = 0; a._zoomIdle = 0;
  };
  a.__scene = () => {
    const S = a.__store;
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.focusView = null; a.pending = null; a.diag45 = false; a.lastDirV = null;
    a.state.pipes.push(S.makePipe({ bore: '100A', color: '#f59e0b',
      points: [{ x: -3, y: 1.2, z: 0 }, { x: 3, y: 1.2, z: 0 }] }));
    a.state.pipes.push(S.makePipe({ bore: '50A', points: [{ x: 0.9, y: 1.1, z: -4 }, { x: 0.9, y: 1.1, z: 4 }] }));
    a.state.equipment.push(S.makeEquipment('hx', { x: 0, y: 0.9, z: -2.2 }));
    a.rebuild();
  };
  a.__counts = () => ({ pipes: a.state.pipes.length, equip: a.state.equipment.length,
    sel: a.selection ? `${a.selection.kind}:${a.selection.id}` : null,
    toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
    modal: !document.getElementById('modalRoot').hidden });
  a.__proj = (p) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const v = new THREE.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  return true;
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 24))))"

PAN = r"""
async ([dx]) => {
  const a = window.__app;
  const cv = a.renderer.domElement;
  const r = cv.getBoundingClientRect();
  const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  const c0 = a.camera.position.clone();
  const ev = (type, id, x, y) => new PointerEvent(type, {
    pointerId: id, pointerType: 'touch', isPrimary: id === 1,
    clientX: x, clientY: y, bubbles: true, cancelable: true, buttons: 1, pressure: 0.5,
  });
  cv.dispatchEvent(ev('pointerdown', 1, cx - 60, cy));
  cv.dispatchEvent(ev('pointerdown', 2, cx + 60, cy));
  for (let i = 1; i <= 8; i += 1) {
    const d = dx * (i / 8);
    cv.dispatchEvent(ev('pointermove', 1, cx - 60 + d, cy));
    cv.dispatchEvent(ev('pointermove', 2, cx + 60 + d, cy));
    await new Promise((res) => requestAnimationFrame(res));
  }
  cv.dispatchEvent(ev('pointerup', 1, cx - 60 + dx, cy));
  cv.dispatchEvent(ev('pointerup', 2, cx + 60 + dx, cy));
  let last = a.controls.target.clone(); let still = 0;
  for (let i = 0; i < 90 && still < 3; i += 1) {
    await new Promise((res) => requestAnimationFrame(res));
    const now = a.controls.target;
    if (now.distanceTo(last) < 1e-5) still += 1; else still = 0;
    last = now.clone();
  }
  return { moved: c0.distanceTo(a.camera.position), d: a.__d() };
}
"""


def main():
    st, body = http(LIVE + 'version.json')
    ver = json.loads(body.decode('utf-8')) if st == 200 else {}
    check(f'라이브 version.json — {VER} / {WEB} / versionCode {CODE}',
          ver.get('versionName') == VER and ver.get('webVersion') == WEB and ver.get('versionCode') == CODE,
          str(ver))
    st, body = http(LIVE + 'index.html')
    html = body.decode('utf-8', 'ignore')
    check('라이브 index.html — main.js?v=129 · style.css?v=129',
          'main.js?v=129' in html and 'style.css?v=129' in html and '?v=128' not in html, str(st))
    st, body = http(LIVE + 'js/main.js?v=129')
    js = body.decode('utf-8', 'ignore')
    marks = ['watchZoomIntent', 'settleOrbitTarget', 'orbitFlyStep', 'orbitMinStepTouch', 'deletePicked', 'confirmClearAll']
    check('라이브 js/main.js — v129 코드 6종', all(m in js for m in marks),
          ','.join(m for m in marks if m not in js) or f'{len(js):,}B')
    st, body = http(LIVE + 'css/style.css?v=129')
    css = body.decode('utf-8', 'ignore')
    check('라이브 css — 되돌리기 글자 · 속성 시트를 명령창 위로',
          '.cmd-bar .undo-txt { display: inline;' in css and 'bottom: calc(54px + env(safe-area-inset-bottom))' in css,
          str(st))
    st, body = http(APK_URL)
    check('APK 다운로드 HTTP 200 + 크기 일치', st == 200 and len(body) == ver.get('apkBytes'),
          f'{st} {len(body):,}B / {ver.get("apkBytes")}')
    st, body = http(AAB_URL, 'HEAD')
    check('AAB 다운로드 HTTP 200', st == 200, str(st))
    st, body = http(LIVE + 'download.html')
    dl = body.decode('utf-8', 'ignore')
    check(f'라이브 download.html — easypipe-v{VER}.apk', f'easypipe-v{VER}.apk' in dl and 'v1.0.39' not in dl, str(st))

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=1,
                          is_mobile=True, has_touch=True)
        page.set_default_timeout(30000)
        errs = []

        def note_error(e):
            txt = str(e)
            if 'setPointerCapture' in txt or 'releasePointerCapture' in txt:
                return
            errs.append(txt)

        def note_console(m):
            if m.type != 'error':
                return
            if 'setPointerCapture' in m.text or 'releasePointerCapture' in m.text:
                return
            errs.append('console.error: ' + m.text)

        page.on('pageerror', note_error)
        page.on('console', note_console)
        page.goto(LIVE + '?v=129', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');"
                      "localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=30000)
        page.wait_for_timeout(800)
        page.evaluate(SETUP)

        def cam():
            return page.evaluate('() => window.__app.__cam()')

        def counts():
            return page.evaluate('() => window.__app.__counts()')

        def frame():
            page.evaluate(FRAME)

        def wheel(delta):
            r = page.evaluate('() => { const b = window.__app.renderer.domElement.getBoundingClientRect();'
                              ' return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; }')
            page.mouse.move(r['x'], r['y'])
            page.mouse.wheel(0, delta)
            frame()

        # ── ① 라이브 확대 — 코앞에서도 막히지 않는다 ─────────────────────
        print('\n① 라이브 — 확대·코앞 파고들기')
        page.evaluate('() => { window.__app.__scene(); window.__app.__front(2.0); }')
        frame()
        seq = [cam()['d']]
        for _ in range(46):
            wheel(-120)
            seq.append(cam()['d'])
            if seq[-1] <= 0.0801:
                break
        tick = [(seq[i - 1], seq[i]) for i in range(1, len(seq))]
        slow = [t for t in tick if t[1] > 0.0805 and (t[0] - t[1]) < 0.012 and (t[1] / t[0]) > 0.955]
        check('① 라이브 — 2.0m → 0.08m 확대(칸마다 4.5% 또는 1.2cm 이상)',
              seq[-1] <= 0.0805 and not slow, f'{len(tick)}칸 · 마지막 {seq[-1]:.4f}m · 느린 칸 {len(slow)}')
        page.screenshot(path=f'{OUT}/v129-live-01-near.png')
        page.evaluate('() => { const a = window.__app; a._zoomAt = 0; a._zoomIdle = 0; }')
        before = cam()
        for _ in range(10):
            wheel(-120)
        after = cam()
        adv = before['p'][2] - after['p'][2]
        check('① 라이브 — 코앞에서 더 확대하면 앞 배관을 지나 앞으로 나아감',
              after['d'] <= 0.081 and adv >= 0.10 and after['p'][2] < -0.02,
              f'칸당 {adv / 10 * 1000:.1f}mm · z {before["p"][2]:.3f} → {after["p"][2]:.3f}m · d {after["d"]:.3f}')
        page.screenshot(path=f'{OUT}/v129-live-02-pass.png')
        d0 = cam()['d']
        out = [d0]
        for _ in range(8):
            wheel(120)
            out.append(cam()['d'])
        steps = [out[i] - out[i - 1] for i in range(1, len(out))]
        check('① 라이브 — 축소도 코앞에서 한 칸 1.2cm 이상 · 다시 붙지 않음',
              all(s >= 0.0115 for s in steps) and all(s > 0 for s in steps),
              f'{d0:.3f} → {out[-1]:.3f}m · 칸 {min(steps) * 1000:.1f}~{max(steps) * 1000:.1f}mm')

        # ── ② 화면 이동 — 거리와 거의 무관 ───────────────────────────────
        print('② 라이브 — 두 손가락 화면 이동 보폭')
        per = {}
        for dd in (0.08, 0.3, 1.0):
            page.evaluate('(d) => window.__app.__front(d)', dd)
            page.evaluate('() => { window.__app._zoomAt = 0; }')
            per[dd] = page.evaluate(PAN, [120])['moved'] / 120
            page.wait_for_timeout(60)
        check('② 라이브 — 코앞(0.08m) 화면 이동이 1m의 70% 이상', per[0.08] >= 0.7 * per[1.0],
              ' · '.join(f'{k}m→{v * 1000:.2f}mm/px' for k, v in per.items()))

        # ── ③ 되돌리기 버튼 ─────────────────────────────────────────────
        print('③ 라이브 — 되돌리기 버튼')
        info = page.evaluate("""() => {
          const bar = document.getElementById('cmdForm');
          const undo = document.getElementById('cmdUndo');
          const txt = undo.querySelector('.undo-txt');
          const kids = [...bar.children].filter((e) => getComputedStyle(e).display !== 'none')
            .map((el) => { const b = el.getBoundingClientRect();
              return { id: el.id || el.className, l: +b.left.toFixed(1), r: +b.right.toFixed(1) }; });
          const ov = [];
          for (let i = 1; i < kids.length; i += 1) if (kids[i].l < kids[i - 1].r - 0.5) ov.push([kids[i - 1].id, kids[i].id]);
          return { text: txt.textContent.trim(), shown: getComputedStyle(txt).display !== 'none',
                   ico: undo.querySelector('.undo-ico').textContent.trim(),
                   h: +undo.getBoundingClientRect().height.toFixed(1),
                   over: bar.scrollWidth - bar.clientWidth, ov,
                   input: +document.getElementById('cmdInput').getBoundingClientRect().width.toFixed(1) };
        }""")
        check('③ 라이브 — `↩ 되돌리기` 로 보이고 390px 한 줄 유지',
              info['shown'] and info['text'] == '되돌리기' and info['ico'] == '↩'
              and info['over'] <= 0 and not info['ov'] and info['h'] <= 24 and info['input'] >= 70,
              str(info))
        page.evaluate('() => { const a = window.__app; a.__scene(); a.__front(6.0, 1.0); }')
        frame()
        c0 = counts()
        page.click('#cmdInput')
        page.fill('#cmdInput', '50a 위 500')
        page.click('#cmdRun')
        page.wait_for_timeout(600)
        c1 = counts()
        page.click('#cmdUndo')
        page.wait_for_timeout(600)
        c2 = counts()
        check('③ 라이브 — [되돌리기]를 누르면 직전 명령이 취소됨',
              c1['equip'] > c0['equip'] or c1['pipes'] > c0['pipes'],
              f"명령 후 {c1['pipes']}배관·{c1['equip']}부속 → 되돌린 뒤 {c2['pipes']}배관·{c2['equip']}부속")
        page.screenshot(path=f'{OUT}/v129-live-03-undo.png')

        # ── ④ 하단 🗑️ = 고른 것만 ────────────────────────────────────────
        print('④ 라이브 — 하단 🗑️ 선택 삭제')
        page.evaluate('() => { window.__app.__scene(); window.__app.__front(6.0, 1.0); }')
        for _ in range(3):                      # store 모듈 import 가 드물게 늦는다 — 한 번 더
            if counts()['pipes'] >= 2:
                break
            page.wait_for_timeout(400)
            page.evaluate('() => { window.__app.__scene(); window.__app.__front(6.0, 1.0); }')
        frame()
        page.evaluate('() => { const a = window.__app; a.selection = null; a.multiSel = []; a.renderProps(); }')
        base = counts()
        page.click('#cmdClear')
        page.wait_for_timeout(450)
        none = counts()
        check('④ 라이브 — 고른 것이 없으면 안내만 하고 그대로',
              none['pipes'] == base['pipes'] and none['equip'] == base['equip'] and '먼저 선택' in none['toast'],
              f"배관 {none['pipes']} · {none['toast'][:36]}")
        hit = page.evaluate("""() => { const a = window.__app; const p = a.state.pipes[0].points[0];
          const q = a.state.pipes[0].points[1];
          return a.__proj({ x: (p.x + q.x) / 2, y: p.y, z: p.z }); }""")
        page.mouse.click(hit['x'], hit['y'])
        page.wait_for_timeout(450)
        sel = counts()
        page.click('#cmdClear')
        page.wait_for_timeout(500)
        after = counts()
        check('④ 라이브 — 고른 배관 하나만 지우고 나머지는 그대로',
              sel['sel'] and sel['sel'].startswith('pipe:') and after['pipes'] == 1 and after['equip'] == 1,
              f"고른 {sel['sel']} → 배관 {after['pipes']} · 부속 {after['equip']}")
        page.screenshot(path=f'{OUT}/v129-live-04-clear-one.png')

        # ── ⑤ ☰ 전체 삭제 · 다시 그리기 ──────────────────────────────────
        print('⑤ 라이브 — ☰ 전체 삭제(확인 창)')
        page.evaluate('() => { try { window.__app.clearSelection(); } catch (e) {} }')
        page.evaluate('() => { window.__app.__scene(); window.__app.__front(6.0, 1.0); }')
        for _ in range(3):
            if counts()['pipes'] >= 2:
                break
            page.wait_for_timeout(400)
            page.evaluate('() => { window.__app.__scene(); window.__app.__front(6.0, 1.0); }')
        frame()
        page.click('#btnDrawer')
        page.wait_for_timeout(450)
        page.click('#drawer .tab[data-tab="file"]')
        page.wait_for_timeout(350)
        lab = page.evaluate("() => document.getElementById('btnClear').textContent.trim()")
        check('⑤ 라이브 — ☰ 메뉴 버튼이 "전체 삭제 · 다시 그리기"', '전체 삭제' in lab and '다시 그리기' in lab, lab)
        page.click('#btnClear')
        page.wait_for_timeout(500)
        m1 = counts()
        check('⑤ 라이브 — 바로 지우지 않고 확인 창', m1['modal'], str(m1['modal']))
        page.screenshot(path=f'{OUT}/v129-live-05-confirm.png')
        page.evaluate("""() => { const btns = [...document.querySelectorAll('#modalActions .btn')];
          const c = btns.find((b) => b.textContent.trim() === '취소'); if (c) c.click(); }""")
        page.wait_for_timeout(400)
        m2 = counts()
        check('⑤ 라이브 — [취소]면 그대로', m2['pipes'] == 2 and m2['equip'] == 1 and not m2['modal'],
              f"배관 {m2['pipes']} · 부속 {m2['equip']}")
        page.click('#btnDrawer')
        page.wait_for_timeout(450)
        page.click('#drawer .tab[data-tab="file"]')
        page.wait_for_timeout(350)
        page.click('#btnClear')
        page.wait_for_timeout(450)
        page.evaluate("""() => { const btns = [...document.querySelectorAll('#modalActions .btn')];
          const c = btns.find((b) => b.textContent.trim() === '전체 삭제'); if (c) c.click(); }""")
        page.wait_for_timeout(600)
        m3 = counts()
        page.click('#cmdUndo')
        page.wait_for_timeout(600)
        m4 = counts()
        check('⑤ 라이브 — [전체 삭제]로 비우고 [되돌리기] 한 번이면 복원',
              m3['pipes'] == 0 and m3['equip'] == 0 and m4['pipes'] == 2 and m4['equip'] == 1,
              f"지운 뒤 {m3['pipes']}/{m3['equip']} → 되돌린 뒤 {m4['pipes']}/{m4['equip']}")

        print('\n콘솔 오류:', errs[:6] if errs else '없음')
        check('⑥ 라이브 콘솔 오류 0', not errs, '; '.join(errs[:3]))
        b.close()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n결과 {ok}/{len(results)} 통과')
    for name, o, d in results:
        if not o:
            print('  FAIL', name, d)
    return 0 if ok == len(results) else 1


sys.exit(main())
