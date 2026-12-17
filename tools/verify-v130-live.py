#!/usr/bin/env python3
"""이지배관 v130(v1.0.41) 라이브 확인 — 배포된 GitHub Pages 에서 **부속·장비 색상 UI가 배관과 같은지**.

  https://bks1029-ops.github.io/smile-piping-3d/?v=130

  사용자 제보: "파이프 기본 색상선택이랑 엘보 색상 선택이랑 왜 달라?" ·
               "엘보 뿐만 아니라 밸브 장비 등 모두 배관 색상 선택이랑 똑같이 해줘"

  · version.json = v1.0.41 / v130 / versionCode 43 · APK·AAB 경로·크기
  · 라이브 index.html 이 main.js?v=130 · style.css?v=130 을 부르는지
  · 라이브 js/main.js 에 v130 코드(공용 colorField · equipLineColor 판정 · 같은 칩)가 있는지
  · **라이브 화면에서 실제 조작**으로:
     ① 배관·엘보·티·게이트밸브·버터플라이·펌프·열교환기·탱크 모두
        `🎨 색상 — 라인 구분` + [기본]+7색 칩 + 직접 고르기 (예전 `회전 · 색상` 없음)
     ② 기본색이 파랑인 버터플라이·펌프도 머리 `재질색` · [기본] 켜짐
     ③ 라이브에서 파랑 칩 → 3D 엘보가 실제로 파래짐 · [기본] → 은색으로 돌아옴
     ④ 3개(배관+엘보+밸브) 함께 골라도 같은 칩 · 한 번에 바뀜
  · APK·AAB 다운로드 HTTP 200 · APK 크기 = version.json apkBytes · download.html 문구
  · 콘솔 오류 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v130-live.py
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
VER = '1.0.41'
CODE = 43
WEB = 'v130'
APK_URL = LIVE + f'downloads/easypipe-v{VER}.apk'
AAB_URL = LIVE + f'downloads/easypipe-v{VER}.aab'
OUT = '/workspace/shots-v130'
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
  a.__store = await import('./js/store.js?v=130');
  const THREE = await import('three');
  a.__three = THREE;
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.__clear = () => {
    a.focusView = null;
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.lastDirV = null;
    a.undoStack = [];
    a.rebuild();
  };
  a.__sceneOne = (type) => {
    a.__clear();
    const S = a.__store;
    a.state.pipes.push(S.makePipe({ bore: '100A',
      points: [{ x: -2.2, y: 1.1, z: 0 }, { x: -0.6, y: 1.1, z: 0 }] }));
    const e = S.makeEquipment(type || 'elbow', { x: 0.9, y: 1.1, z: 0.2 });
    a.state.equipment.push(e);
    a.rebuild();
    a.camAnim = null;
    a.controls.target.set(0, 1.1, 0);
    a.camera.position.set(0.1, 1.9, 3.4);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    return { pipe: a.state.pipes[0].id, equip: e.id, base: (S.EQUIP_TYPES[type || 'elbow'] || {}).color };
  };
  a.__spec = (kind, id) => {
    const s = kind === 'pipe' ? a.state.pipes.find((p) => p.id === id) : a.state.equipment.find((e) => e.id === id);
    return s ? { color: s.color === undefined ? null : s.color } : null;
  };
  a.__panel = () => {
    const body = document.getElementById('propBody');
    const secs = [...body.querySelectorAll('.prop-section')].map((e) => e.textContent.trim());
    const chips = [...body.querySelectorAll('.color-chip')].map((b) => ({
      col: b.dataset.col, on: b.classList.contains('on'), text: b.textContent.trim(),
    }));
    const now = body.querySelector('.color-now');
    const sel = a.getSelectedSpec();
    return {
      open: !document.getElementById('props').hidden,
      selecting: sel ? (sel.type || 'pipe') : null,
      secs, chips,
      now: now ? now.textContent.trim() : null,
      colorInputs: body.querySelectorAll('input[type="color"]').length,
      direct: [...body.querySelectorAll('input[type="color"]')].some((i) => i.dataset.f === 'color' || i.dataset.pcol),
      hasColorSection: secs.some((s) => s.indexOf('🎨 색상 — 라인 구분') === 0),
      oldTurnColor: secs.some((s) => s.indexOf('회전 · 색상') === 0),
      multi: secs.some((s) => s.indexOf('🎨 고른') === 0),
    };
  };
  a.__hexes = () => {
    const out = new Set();
    a.root.traverse((o) => {
      if (o.isMesh && o.material && o.material.color) out.add('#' + o.material.color.getHexString());
    });
    return [...out];
  };
  a.__pick = (kind, id) => { a.select(kind, id); return true; };
  a.__multi = (kind, id) => { a.toggleMulti(kind, id); return true; };
  return true;
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 30))))"


def near(hexa, hexb, tol=14):
    if not hexa or not hexb:
        return False
    a = [int(hexa[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(hexb[i:i + 2], 16) for i in (1, 3, 5)]
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def has_near(hexes, target, tol=14):
    return any(near(h, target, tol) for h in hexes)


def main():
    st, body = http(LIVE + 'version.json')
    ver = json.loads(body.decode('utf-8')) if st == 200 else {}
    check(f'라이브 version.json — {VER} / {WEB} / versionCode {CODE}',
          ver.get('versionName') == VER and ver.get('webVersion') == WEB and ver.get('versionCode') == CODE,
          str(ver))

    st, body = http(LIVE + 'index.html')
    html = body.decode('utf-8', 'ignore')
    check(f'라이브 index.html — main.js?v=130 · style.css?v=130 (v129 없음)',
          'main.js?v=130' in html and 'style.css?v=130' in html and '?v=129' not in html, str(st))

    st, body = http(LIVE + 'js/main.js?v=130')
    js = body.decode('utf-8', 'ignore')
    marks = ['colorField(spec)', 'equipLineColor(spec)', 'syncColorChips', 'data-pcol', 'color-now',
             '<div class="prop-section">회전</div>']
    check('라이브 js/main.js — v130 색상 통일 코드 6종', all(m in js for m in marks),
          ','.join(m for m in marks if m not in js) or f'{len(js):,}B')
    check('라이브 js/main.js — 예전 `회전 · 색상` 칸 없음', '회전 · 색상' not in js,
          '문자열 남음' if '회전 · 색상' in js else '없음')

    st, body = http(APK_URL)
    check('APK 다운로드 HTTP 200 + 크기 일치', st == 200 and len(body) == ver.get('apkBytes'),
          f'{st} {len(body):,}B / {ver.get("apkBytes")}')
    st, _ = http(AAB_URL, 'HEAD')
    check('AAB 다운로드 HTTP 200', st == 200, str(st))
    st, body = http(LIVE + 'download.html')
    dl = body.decode('utf-8', 'ignore')
    check(f'라이브 download.html — easypipe-v{VER}.apk · v1.0.40 없음',
          f'easypipe-v{VER}.apk' in dl and 'v1.0.40' not in dl, str(st))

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
        page.goto(LIVE + '?v=130', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');"
                      "localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        page.wait_for_timeout(900)
        page.evaluate(SETUP)

        page.evaluate('() => { window.__app.propsGuardUntil = 0; window.__app.propsGhostUntil = 0; }')

        def scene(t):
            return page.evaluate('(t) => window.__app.__sceneOne(t)', t)

        def pick(kind, ident):
            page.evaluate('([k, id]) => window.__app.__pick(k, id)', [kind, ident])
            page.evaluate('() => { const a = window.__app; a.propsGuardUntil = 0; a.propsGhostUntil = 0; }')
            page.evaluate(FRAME)
            page.wait_for_timeout(90)

        def chip(col):
            page.locator(f'.color-chip[data-col="{col}"]').click()
            page.evaluate(FRAME)
            page.wait_for_timeout(60)

        def panel():
            return page.evaluate('() => window.__app.__panel()')

        def spec_of(kind, ident):
            return page.evaluate('([k, id]) => window.__app.__spec(k, id)', [kind, ident])

        def hexes():
            return page.evaluate('() => window.__app.__hexes()')

        # ── ① 라이브 — 배관·부속·장비 색상 UI 같은지 ──────────────────────
        print('\n① 라이브 — 배관·엘보·티·밸브·펌프·열교환기·탱크 색상 UI')
        want = ['elbow', 'tee', 'valve', 'bfly', 'pump', 'hx', 'tank']
        bad = []
        for t in want:
            s = scene(t)
            pick('equipment', s['equip'])
            p = panel()
            if not (p['open'] and p['hasColorSection'] and not p['oldTurnColor'] and len(p['chips']) == 8
                    and p['chips'][0]['text'] == '기본' and p['colorInputs'] == 1 and p['direct']
                    and p['chips'][0]['on'] and p['now'] == '재질색'):
                bad.append((t, p['open'], p['chips'][0]['on'] if p['chips'] else None, p['now'],
                            len(p['chips']), p['colorInputs'], p['oldTurnColor']))
        s = scene('elbow')
        pick('pipe', s['pipe'])
        pp = panel()
        if not (pp['hasColorSection'] and len(pp['chips']) == 8 and pp['colorInputs'] == 1 and pp['direct']):
            bad.append(('pipe', pp['hasColorSection'], len(pp['chips']), pp['colorInputs']))
        check('① 라이브 — 배관·엘보·티·밸브·펌프·열교환기·탱크 모두 같은 색상 UI',
              not bad, f'문제 {bad}' if bad else f'{len(want) + 1}종 확인')

        # ── ② 파랑 기본색 부속 — [기본]이 재질색 ──────────────────────────
        print('② 라이브 — 기본색이 파랑인 버터플라이·펌프')
        rows = []
        for t in ('bfly', 'pump'):
            s = scene(t)
            pick('equipment', s['equip'])
            p = panel()
            rows.append((t, s['base'], p['now'], [c['col'] for c in p['chips'] if c['on']]))
        check('② 라이브 — 파랑 기본색 부속도 머리 "재질색" · [기본] 켜짐',
              all(r[2] == '재질색' and r[3] == [''] for r in rows),
              ' · '.join(f'{r[0]}={r[1]}→{r[2]}' for r in rows))

        # ── ③ 라이브 — 엘보 색이 실제로 바뀐다 ───────────────────────────
        print('③ 라이브 — 엘보 파랑 칩 → 3D · [기본] → 은색')
        s = scene('elbow')
        pick('equipment', s['equip'])
        chip('#3b82f6')
        page.wait_for_timeout(250)
        page.screenshot(path=f'{OUT}/v130-live-01-elbow-blue.png')
        h1 = hexes()
        s1 = spec_of('equipment', s['equip'])
        chip('')
        page.wait_for_timeout(250)
        page.screenshot(path=f'{OUT}/v130-live-02-elbow-base.png')
        h2 = hexes()
        s2 = spec_of('equipment', s['equip'])
        check('③ 라이브 — 엘보 파랑 칩 → 3D 재질 #3b82f6', s1['color'] == '#3b82f6' and has_near(h1, '#3b82f6'),
              f'{s1["color"]} · 3D {[x for x in h1 if near(x, "#3b82f6")]}')
        check('③ 라이브 — [기본] → 재질색(#c9d0d6) 복귀 · 3D 파랑 없음',
              near(s2['color'] or '', s['base'] or '') and not has_near(h2, '#3b82f6'),
              f'{s2["color"]} (기본 {s["base"]})')

        # ── ④ 라이브 — 밸브도 같은 칩 ────────────────────────────────────
        print('④ 라이브 — 게이트밸브·버터플라이도 같은 칩')
        vb = []
        for t in ('valve', 'bfly'):
            s = scene(t)
            pick('equipment', s['equip'])
            chip('#ef4444')
            one = spec_of('equipment', s['equip'])
            hv = hexes()
            chip('')
            two = spec_of('equipment', s['equip'])
            vb.append((t, one['color'] == '#ef4444' and has_near(hv, '#ef4444')
                       and near(two['color'] or '', s['base'] or '')))
        check('④ 라이브 — 밸브 빨강 → 3D 반영 · [기본] → 재질색', all(x[1] for x in vb),
              ' · '.join(f'{a}={"O" if b else "X"}' for a, b in vb))

        # ── ⑤ 라이브 — 여러 개 한 번에 ───────────────────────────────────
        print('⑤ 라이브 — 배관+엘보+밸브 함께')
        m = page.evaluate("""() => {
          const a = window.__app;
          const s = a.__sceneOne('elbow');
          const S = a.__store;
          const v = S.makeEquipment('valve', { bore: '100A', x: 1.6, y: 1.1, z: 0.9 });
          a.state.equipment.push(v); a.rebuild();
          a.__multi('pipe', s.pipe);
          a.__multi('equipment', s.equip);
          a.__multi('equipment', v.id);
          a.propsGuardUntil = 0; a.propsGhostUntil = 0;
          return { pipe: s.pipe, elbow: s.equip, valve: v.id };
        }""")
        page.evaluate(FRAME)
        page.wait_for_timeout(140)
        pm = panel()
        chip('#22c55e')
        got = page.evaluate("""(m) => ['pipe', 'elbow', 'valve'].map((k) =>
          window.__app.__spec(k === 'pipe' ? 'pipe' : 'equipment', m[k]).color)""", m)
        page.wait_for_timeout(200)
        page.screenshot(path=f'{OUT}/v130-live-03-multi.png')
        chip('')
        back = page.evaluate("""(m) => ['pipe', 'elbow', 'valve'].map((k) =>
          window.__app.__spec(k === 'pipe' ? 'pipe' : 'equipment', m[k]).color)""", m)
        check('⑤ 라이브 — 3개 함께 골라도 같은 칩([기본]+7색) · 직접 고르기',
              pm['multi'] and len(pm['chips']) == 8 and pm['direct'] and pm['chips'][0]['on'],
              f'칩 {len(pm["chips"])} · 머리 {pm["now"]}')
        check('⑤ 라이브 — 초록 한 번에 셋 다 #22c55e · [기본] → 배관 색 없음·부속 재질색',
              got == ['#22c55e'] * 3 and back[0] is None and back[1] and back[2],
              f'{got} → {back}')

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
