#!/usr/bin/env python3
"""이지배관 v136(v1.0.47 · versionCode 49) 검증 — 부속 자석 스냅 · 15mm 미세 중심 맞춤 · 🧲 맞춤 버튼 ·
2D·P&ID 10보기 치수(1,000·500) · 흰 배경 컷 여백 · 인쇄 패널 vs 2D 하단 바 · 측면 단면 기호 펼침.

  · ⓪ 파일: js 13파일 esprima · index `?v=136` 2곳(`?v=135` 0) · js 6파일 `?v=136` · #appVer v136 ·
       version.json 1.0.47/49/v136 · APK 크기·MD5 · AAB 크기 · download.html v1.0.47 · gradle 49/1.0.47 ·
       version-log v136 · 새 코드 표식(microAlignSnap·specAnchorPoints·alignsnap·collapsedPipeDim·sectionStackOffsets·MASK)
  · ① 사진 34674 재현 — 수직 50A 배관 사이 게이트밸브(5mm)·스윙체크밸브(4mm) 어긋:
       🧲 맞춤 버튼(속성 창) 존재·클릭 → 각각 중심축 0.0mm(x=1.000) · 토스트 0.0mm · 3D 스크린샷
  · ② 보폭 이동(+1mm X) → 자석이 5mm 어긋난 밸브를 접합면 0.0mm로 붙임 · 🧲 꺼짐이면 안 붙음
  · ③ 60mm 자석 — 40mm 떨어진 밸브, −10mm 이동 → 0.0mm로 붙음 · 15mm 넘는 이격은 미세 맞춤이 끌지 않음
  · ④ 같은 축 옆 어긋남(옆 5mm·축 25mm) → 옆 좌표만 0.0mm(축 방향 틈 유지) · 옆 20mm는 그대로
  · ⑤ 이미 맞춰진 밸브를 X +10mm로 옮기면 다시 끌려오지 않음(그대로 10mm)
  · ⑥ 배치(commitCmd) — 새 배관이 기존 배관 끝에 5mm 옆 어긋나게 그려지면 0.0mm로 맞춰짐
  · ⑦ 🎓 예시 도면 불러오기(실제 버튼) — 좌표 원래대로(파이프 −1.539~−2.539 / 500) · 2D·P&ID 10보기 모두
       `1,000`·`500` 분리 치수 표시 · 측면 단면 기호 3개가 서로 다른 자리로 펼쳐짐 · 2D 측면 스크린샷
  · ⑧ 흰 배경 컷(`twoD.capture`) — 도면 경계에 맞춘 크기(≤2200px·뷰포트 비율 아님) · 오른쪽 빈 여백 없음 ·
       흰 배경 비율·내용 차지 비율 · 스크린샷(preview-v136-print-cut.png)
  · ⑨ 인쇄 패널 열림(1280·1024·900) — #twoBar·#twoPad 가 패널·자식 버튼과 겹침 0 · 패널 닫으면 원복 ·
       스크린샷(preview-v136-print-panel.png)
  · ⑩ 콘솔·페이지 에러 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v136.py
"""
import base64
import functools
import hashlib
import http.server
import io
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8971
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.47'
CODE = 49
WEB = 'v136'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


SETUP = r"""
async () => {
  const a = window.__app;
  const S = await import('./js/store.js?v=136');
  a.__store = S;
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  a.__clear = () => {
    a.focusView = null;
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.lastDirV = null;
    a.undoStack = [];
    a.magnetSnap = true;
    a.rebuild();
  };
  // 수직 50A 배관 기둥 — 모두 x=1.000, z=2.000 중심축.
  //  · 아래 배관 0~0.5m · 게이트밸브(중심 x=1+vx, 아래 면 y=0.5·위 면 0.64)
  //  · 가운데 배관 0.64~0.89 · 스윙체크밸브(중심 x=1+cx, 아래 면 0.89·위 면 1.028) · 위 배관 1.028~1.4
  a.__sceneStack = (vx, cx) => {
    a.__clear();
    const z = 2.0, X = 1.0;
    const p1 = S.makePipe({ name: 'PL-LOW', bore: '50A', material: 'carbon', color: '#8b5cf6',
      points: [{ x: X, y: 0.0, z }, { x: X, y: 0.5, z }] });
    a.state.pipes.push(p1);
    const v = S.makeEquipment('valve', { name: 'GV-101 게이트밸브', x: X + vx, y: 0.57, z, bore: '50A', dir: [0, 1, 0] });
    a.state.equipment.push(v);
    const p2 = S.makePipe({ name: 'PL-MID', bore: '50A', material: 'carbon', color: '#8b5cf6',
      points: [{ x: X, y: 0.64, z }, { x: X, y: 0.89, z }] });
    a.state.pipes.push(p2);
    const c = S.makeEquipment('check', { name: 'CV-101 스윙체크밸브', x: X + cx, y: 0.959, z, bore: '50A', dir: [0, 1, 0] });
    a.state.equipment.push(c);
    const p3 = S.makePipe({ name: 'PL-TOP', bore: '50A', material: 'carbon', color: '#8b5cf6',
      points: [{ x: X, y: 1.028, z }, { x: X, y: 1.4, z }] });
    a.state.pipes.push(p3);
    a.rebuild();
    return { valve: v.id, check: c.id, p1: p1.id, p2: p2.id, p3: p3.id,
      vfaces: S.equipConnectFaces(v).map((f) => f.tip), cfaces: S.equipConnectFaces(c).map((f) => f.tip) };
  };
  a.__state = () => {
    const f = (id) => { const e = a.state.equipment.find((q) => q.id === id); return e ? S.equipConnectFaces(e) : null; };
    return {
      eq: a.state.equipment.map((e) => ({ id: e.id, type: e.type, name: e.name, x: e.x, y: e.y, z: e.z })),
      pipes: a.state.pipes.map((p) => ({ id: p.id, name: p.name, pts: p.points.map((q) => ({ x: q.x, y: q.y, z: q.z })) })),
      toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
    };
  };
  a.__select = (id) => { a.select('equipment', id); a.propsGuardUntil = 0; a.propsGhostUntil = 0; return true; };
  a.__look = (cx, cy, cz, tx, ty, tz) => {
    a.camAnim = null;
    a.camera.position.set(cx, cy, cz);
    a.controls.target.set(tx, ty, tz);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    if (a.renderer && a.scene) a.renderer.render(a.scene, a.camera);
  };
  return true;
}
"""
FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def shot(page, name, region=None):
    path = os.path.join(ROOT, name)
    for i in range(6):
        try:
            page.evaluate(FRAME)
            page.wait_for_timeout(400 if i else 260)
            if region:
                page.screenshot(path=path, clip=region)
            else:
                page.screenshot(path=path)
            if os.path.exists(path) and os.path.getsize(path) > 15000:
                return path
        except Exception as exc:
            print('   (스크린샷 재시도', name, str(exc)[:60], ')')
        page.wait_for_timeout(400)
    return path


def near3(p, q, tol=0.0012):
    return p and q and max(abs(p['x'] - q['x']), abs(p['y'] - q['y']), abs(p['z'] - q['z'])) <= tol


def file_checks():
    print('\n⓪ 파일 — 버전 · 캐시 버스터 · esprima · APK/AAB · 원본')
    js_files = sorted(f for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
    try:
        import esprima
        bad = []
        for f in js_files:
            try:
                esprima.parseModule(open(os.path.join(ROOT, 'js', f), encoding='utf-8').read())
            except Exception as exc:
                bad.append(f + ':' + str(exc)[:60])
        check(f'js/*.js {len(js_files)}파일 esprima 구문 검사', len(js_files) == 13 and not bad,
              str(bad[:2]) if bad else f'{len(js_files)}개 OK')
    except ImportError:
        check('esprima 구문 검사', False, 'python esprima 없음')

    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html ?v=136 2곳(css·main.js) · ?v=135 없음',
          idx.count('?v=136') == 2 and '?v=135' not in idx,
          f"v136={idx.count('?v=136')} v135={idx.count('?v=135')}")
    stale = [f for f in js_files if '?v=135' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=136' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=135 없음 · ?v=136 사용(6파일)', not stale and len(used) == 6,
          f'v136 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v136 · 앱 v1.0.47)',
          'id="appVer"' in idx and '>v136<' in idx and '웹 v136 · 앱 v1.0.47' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.47 / 49 / v136',
          vj.get('versionName') == VER and vj.get('versionCode') == CODE and vj.get('webVersion') == WEB,
          f"{vj.get('versionName')} / {vj.get('versionCode')} / {vj.get('webVersion')}")
    apk = os.path.join(ROOT, vj.get('apk', ''))
    aab = os.path.join(ROOT, vj.get('aab', ''))
    apk_ok = os.path.exists(apk) and os.path.getsize(apk) == vj.get('apkBytes')
    md5 = hashlib.md5(open(apk, 'rb').read()).hexdigest() if os.path.exists(apk) else ''
    check('APK 존재·크기·MD5 일치',
          apk_ok and md5 == vj.get('apkMd5'),
          f"{vj.get('apk')} {os.path.getsize(apk) if os.path.exists(apk) else 0:,}B · md5 {md5}")
    check('AAB 존재·크기 일치', os.path.exists(aab) and os.path.getsize(aab) == vj.get('aabBytes'),
          f"{os.path.getsize(aab) if os.path.exists(aab) else 0:,}B")
    check('downloads/easypipe.apk = easypipe-v1.0.47.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk'))
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.47 링크 · 1.0.46 없음', 'easypipe-v1.0.47.apk' in dl and '1.0.46' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 49 / 1.0.47',
          'versionCode = 49' in gr and 'versionName = "1.0.47"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v136(1.0.47) 항목', '| **136** | **1.0.47**' in logtxt)
    check('docs/android-app.md 최신 1.0.47 / 49', 'versionCode `49` · versionName `1.0.47`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    main = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    dxf = open(os.path.join(ROOT, 'js/dxf.js'), encoding='utf-8').read()
    twod = open(os.path.join(ROOT, 'js/twod.js'), encoding='utf-8').read()
    check('main.js — microAlignSnap · specAnchorPoints · alignTargets3D · microAlignSkipKeys · snapSelectedToNearest',
          all(k in main for k in ['microAlignSnap(items, opts)', 'specAnchorPoints(spec)', 'alignTargets3D(excludeIds)',
                                  'microAlignSkipKeys(items)', 'snapSelectedToNearest()']))
    check('main.js — 🧲 맞춤 버튼(data-act="alignsnap") · 핸들러', 'data-act="alignsnap"' in main and "act === 'alignsnap'" in main)
    check('dxf.js — collapsedPipeDim · sectionStackOffsets · MASK', all(k in dxf for k in ['collapsedPipeDim', 'sectionStackOffsets', 'MASK']))
    check('twod.js — 도면 경계 맞춤 capture(cam·usable) · MASK 배경색',
          'const usable = {' in twod and 'frameCam' in twod and '[LAYERS.MASK]: T.bg' in twod)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 49 / 1.0.47',
          "versionCode='49'" in apk_badging and "versionName='1.0.47'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — main.js ?v=136 · microAlignSnap · index v136', '?v=136' in m and 'microAlignSnap' in m and 'v136' in i2)
    except Exception as exc:
        check('APK assets 확인', False, str(exc)[:80])


def run_browser():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 1280, 'height': 800}, device_scale_factor=1)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=136', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(900)
        pg.evaluate(SETUP)

        # ══════════════════════════════════════════════════════════════════
        print('\n① 사진 34674 재현 — 5mm·4mm 어긋난 게이트밸브·스윙체크밸브 → 🧲 맞춤 버튼으로 0.0mm')
        sc = pg.evaluate('() => window.__app.__sceneStack(0.005, 0.004)')
        vid, cid = sc['valve'], sc['check']
        check('장면 — 게이트밸브 접합면 x=1.005(5mm 어긋) · 체크밸브 x=1.004(4mm 어긋)',
              all(abs(f['x'] - 1.005) < 1e-6 for f in sc['vfaces']) and all(abs(f['x'] - 1.004) < 1e-6 for f in sc['cfaces']),
              f"v={sc['vfaces']} c={sc['cfaces']}")
        pg.evaluate('(id) => window.__app.__select(id)', vid)
        pg.wait_for_timeout(200)
        btn = pg.evaluate("() => { const b = document.querySelector('#props [data-act=\"alignsnap\"]'); return b ? b.textContent.trim() : null; }")
        check('속성 창 위치 이동 줄에 🧲 맞춤 버튼 있음', btn == '🧲 맞춤', str(btn))
        pg.locator('#props [data-act="alignsnap"]').click()
        pg.wait_for_timeout(250)
        st = pg.evaluate('() => window.__app.__state()')
        v = [e for e in st['eq'] if e['id'] == vid][0]
        vf = pg.evaluate('(id) => window.__app.__store.equipConnectFaces(window.__app.state.equipment.find((q) => q.id === id))', vid)
        check('게이트밸브 🧲 맞춤 → 중심축 x=1.000(0.0mm) · 아래·위 접합면 모두 x=1.000',
              abs(v['x'] - 1.0) < 1e-9 and all(abs(f['tip']['x'] - 1.0) < 1e-9 for f in vf),
              f"x={v['x']} faces={[f['tip']['x'] for f in vf]}")
        check('맞춤 토스트 — 0.0mm 표시', '0.0mm' in st['toast'] and '맞췄어요' in st['toast'], st['toast'][:70])

        pg.evaluate('(id) => window.__app.__select(id)', cid)
        pg.wait_for_timeout(200)
        pg.locator('#props [data-act="alignsnap"]').click()
        pg.wait_for_timeout(250)
        st = pg.evaluate('() => window.__app.__state()')
        ch = [e for e in st['eq'] if e['id'] == cid][0]
        cf = pg.evaluate('(id) => window.__app.__store.equipConnectFaces(window.__app.state.equipment.find((q) => q.id === id))', cid)
        check('스윙체크밸브 🧲 맞춤 → 중심축 x=1.000 · 접합면 모두 x=1.000',
              abs(ch['x'] - 1.0) < 1e-9 and all(abs(f['tip']['x'] - 1.0) < 1e-9 for f in cf),
              f"x={ch['x']} faces={[f['tip']['x'] for f in cf]}")
        # 맞춘 뒤 두 밸브 접합면 ↔ 배관 끝 0.0mm 확인
        align_err = pg.evaluate("""(ids) => {
          const a = window.__app; const S = a.__store;
          const v = a.state.equipment.find((e) => e.id === ids[0]);
          const c = a.state.equipment.find((e) => e.id === ids[1]);
          const fl = (e) => S.equipConnectFaces(e).map((f) => f.tip);
          const lowEnd = a.state.pipes.find((p) => p.name === 'PL-LOW').points[1];
          const mid = a.state.pipes.find((p) => p.name === 'PL-MID').points;
          const top = a.state.pipes.find((p) => p.name === 'PL-TOP').points[0];
          const d = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z);
          const vf = fl(v), cf = fl(c);
          const vLow = vf.reduce((m, f) => (f.y < m.y ? f : m));
          const vTop = vf.reduce((m, f) => (f.y > m.y ? f : m));
          const cLow = cf.reduce((m, f) => (f.y < m.y ? f : m));
          const cTop = cf.reduce((m, f) => (f.y > m.y ? f : m));
          return [d(vLow, lowEnd), d(vTop, mid[0]), d(cLow, mid[1]), d(cTop, top)];
        }""", [vid, cid])
        check('맞춘 뒤 접합면 4곳 모두 0.0mm (밸브↔배관 끝)', all(x <= 0.0005 for x in align_err),
              str([round(x, 5) for x in align_err]))
        # 3D 스크린샷 — 사진처럼 수직 배관·밸브가 한 줄로 딱 맞은 모습
        pg.evaluate('() => { const a = window.__app; a.__select("%s"); }' % vid)
        pg.evaluate('() => window.__app.__look(2.55, 1.15, 3.0, 1.0, 0.82, 2.0)')
        pg.wait_for_timeout(250)
        shot(pg, 'preview-v136-align-valves.png')

        # ══════════════════════════════════════════════════════════════════
        print('\n② 보폭 이동(+1mm X) → 자석이 5mm 어긋 남 밸브를 0.0mm로 · 자석 꺼짐이면 그대로')
        sc = pg.evaluate('() => window.__app.__sceneStack(0.005, 0.0)')
        pg.evaluate('(id) => window.__app.__select(id)', sc['valve'])
        pg.evaluate("() => window.__app.moveSelectedStep('x', 1, 0.001)")
        pg.wait_for_timeout(150)
        st = pg.evaluate('() => window.__app.__state()')
        v = [e for e in st['eq'] if e['id'] == sc['valve']][0]
        check('+1mm X 이동(자석 켜짐) → 🧲 배관 끝에 붙어 x=1.000 · 토스트 0.0mm',
              abs(v['x'] - 1.0) < 1e-9 and '0.0mm' in st['toast'] and '🧲' in st['toast'],
              f"x={v['x']} · {st['toast'][:60]}")

        sc = pg.evaluate('() => window.__app.__sceneStack(0.005, 0.0)')
        pg.evaluate("() => { window.__app.magnetSnap = false; }")
        pg.evaluate('(id) => window.__app.__select(id)', sc['valve'])
        pg.evaluate("() => window.__app.moveSelectedStep('x', 1, 0.001)")
        pg.wait_for_timeout(150)
        st = pg.evaluate('() => window.__app.__state()')
        v = [e for e in st['eq'] if e['id'] == sc['valve']][0]
        check('+1mm X 이동(자석 꺼짐) → 1.006 그대로(맞춤 없음)', abs(v['x'] - 1.006) < 1e-9, f"x={v['x']}")
        pg.evaluate("() => { window.__app.magnetSnap = true; }")

        # ══════════════════════════════════════════════════════════════════
        print('\n③ 60mm 자석 — 40mm 떨어진 부속도 · 15mm 넘는 이격은 미세 맞춤이 안 끌음')
        sc = pg.evaluate('() => window.__app.__sceneStack(0.0, 0.0)')
        pg.evaluate("""(id) => { const a = window.__app; const e = a.state.equipment.find((q) => q.id === id); e.y += 0.040; a.rebuild(); a.__select(id); }""", sc['valve'])
        pg.evaluate("() => window.__app.moveSelectedStep('y', -1, 0.01)")
        pg.wait_for_timeout(150)
        st = pg.evaluate('() => window.__app.__state()')
        v = [e for e in st['eq'] if e['id'] == sc['valve']][0]
        check('40mm 뜬 밸브 −10mm 이동 → 60mm 자석이 접합면 0.0mm(y=0.57)로 붙임',
              abs(v['y'] - 0.57) < 1e-9 and '🧲' in st['toast'], f"y={v['y']} · {st['toast'][:60]}")

        res = pg.evaluate("""(id) => {
          const a = window.__app; const e = a.state.equipment.find((q) => q.id === id);
          e.x = 1.020; e.y = 0.57; a.rebuild();     // 옆 20mm (>15mm) 어긋 — 의도적 이격
          const r = a.microAlignSnap([e], { force: true, tol: 0.015, axial: 0.15 });
          return { r: r ? r.kind : null, x: e.x };
        }""", sc['valve'])
        check('옆 20mm(>15mm) 어긋은 미세 맞춤이 끌지 않음(null · x=1.020 그대로)',
              res['r'] is None and abs(res['x'] - 1.02) < 1e-9, str(res))

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 같은 축 옆 어긋남(옆 5mm·축 25mm) → 옆 좌표만 0.0mm · 축 방향 틈은 그대로')
        sc = pg.evaluate('() => window.__app.__sceneStack(0.0, 0.0)')
        res = pg.evaluate("""(id) => {
          const a = window.__app; const e = a.state.equipment.find((q) => q.id === id);
          e.x = 1.005; e.y = 0.57 + 0.025; a.rebuild();
          const r = a.microAlignSnap([e], { force: true, tol: 0.015, axial: 0.15 });
          return { r: r ? { kind: r.kind, delta: r.delta, label: r.port.label } : null, x: e.x, y: e.y };
        }""", sc['valve'])
        check('옆 5mm·축 25mm → 중심축만 맞춤(delta x=−0.005 · x=1.000 · y 유지)',
              res['r'] and res['r']['kind'] == 'axis' and abs(res['x'] - 1.0) < 1e-9
              and abs(res['y'] - 0.595) < 1e-9 and abs(res['r']['delta']['x'] + 0.005) < 1e-9,
              str(res))

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 이미 맞춰진 밸브를 X +10mm로 옮기면 다시 끌려오지 않음')
        sc = pg.evaluate('() => window.__app.__sceneStack(0.0, 0.0)')
        pg.evaluate('(id) => window.__app.__select(id)', sc['valve'])
        pg.evaluate("() => window.__app.moveSelectedStep('x', 1, 0.01)")
        pg.wait_for_timeout(150)
        st = pg.evaluate('() => window.__app.__state()')
        v = [e for e in st['eq'] if e['id'] == sc['valve']][0]
        check('0.0mm로 붙어 있던 밸브 +10mm X → x=1.010 그대로(끌려 돌아오지 않음)',
              abs(v['x'] - 1.01) < 1e-9, f"x={v['x']} · {st['toast'][:60]}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ 배치(commitCmd) — 새 배관이 기존 배관 끝에 5mm 옆 어긋나게 그려지면 0.0mm')
        sc = pg.evaluate('() => window.__app.__sceneStack(0.0, 0.0)')
        res = pg.evaluate("""() => {
          const a = window.__app; const S = a.__store;
          const n = S.makePipe({ name: 'PL-NEW', bore: '50A', material: 'carbon',
            points: [{ x: 1.005, y: 1.4, z: 2 }, { x: 1.005, y: 1.9, z: 2 }] });
          a.commitCmd([n], [], []);
          return { pts: n.points.map((q) => ({ x: q.x, y: q.y, z: q.z })) };
        }""")
        check('새 배관(옆 5mm 어긋, 위 배관 끝 y=1.4에 닿음) → commitCmd 가 x=1.000으로 0.0mm 맞춤',
              all(abs(p['x'] - 1.0) < 1e-9 for p in res['pts']) and abs(res['pts'][0]['y'] - 1.4) < 1e-9,
              str(res['pts']))

        # ══════════════════════════════════════════════════════════════════
        print('\n⑦ 🎓 예시 도면 불러오기(실제 버튼 클릭) — 좌표 회귀 · 2D·P&ID 10보기 치수 · 단면 기호 펼침')
        pg.evaluate("() => { const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = ''; dw.hidden = false; } }")
        pg.wait_for_timeout(150)
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1500)
        pg.evaluate("() => { const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; } }")
        pg.evaluate(FRAME)
        ex = pg.evaluate("""() => {
          const a = window.__app;
          return {
            pipes: a.state.pipes.map((p) => ({ name: p.name, pts: p.points.map((q) => [q.x, q.y, q.z]) })),
            eq: a.state.equipment.map((e) => ({ type: e.type, x: e.x, y: e.y, z: e.z })),
          };
        }""")
        p1 = ex['pipes'][0]['pts']
        p2 = ex['pipes'][1]['pts']
        # 커서 자리에 따라 전체가 평행이동하므로 길이·방향(1,000 X · 500 Z)으로 본다 — 미세 맞춤이 길이를 줄이지 않아야
        len1 = abs(p1[1][0] - p1[0][0]); len2 = abs(p2[1][2] - p2[0][2])
        check('예시 도면 배관 2개 — 1,000(X) · 500(Z) 길이 그대로 · 평행이동만 (미세 맞춤이 예시를 건드리지 않음)',
              len(ex['pipes']) == 2 and abs(len1 - 1.0) < 1e-6 and abs(len2 - 0.5) < 1e-6
              and abs(p1[0][1] - 0.4) < 1e-9 and abs(p2[0][1] - 0.4) < 1e-9,
              f"len1={len1:.4f} len2={len2:.4f} p1={p1} p2={p2}")
        check('예시 도면 장비 5종(pump·yvalve·valve·flange·elbow)',
              sorted(e['type'] for e in ex['eq']) == sorted(['pump', 'yvalve', 'valve', 'flange', 'elbow']),
              str([e['type'] for e in ex['eq']]))

        dims = pg.evaluate("""async () => {
          const a = window.__app;
          const dxf = await import('./js/dxf.js?v=136');
          const out = {};
          for (const mode of ['plan', 'pid']) {
            for (const view of ['top', 'front', 'side', 'iso-l', 'iso-r']) {
              const sheet = mode === 'pid'
                ? dxf.buildPid(a.state, { dimAll: true, selId: null, view })
                : dxf.buildPlan(a.state, { dimAll: true, selId: null, view });
              out[mode + ':' + view] = sheet.prims.filter((p) => p.k === 't' && p.layer === 'DIM').map((p) => p.s);
            }
          }
          return out;
        }""")
        all10 = True
        miss = []
        for k, v in dims.items():
            ok = any('1,000' == s or '1,000' in s for s in v) and any('500' == s for s in v)
            if not ok:
                all10 = False
                miss.append(f"{k}={v}")
        check('2D·P&ID 10보기 모두 DIM 레이어에 1,000 · 500 분리 치수',
              len(dims) == 10 and all10,
              ('10/10 OK' if all10 else '; '.join(miss)))
        checks = {
            'plan:front': ('500', '1,000'), 'plan:side': ('1,000', '500'),
            'pid:front': ('500', '1,000'), 'pid:side': ('1,000', '500'),
        }
        ok4 = all(all(t in dims[k] for t in ts) for k, ts in checks.items())
        check('정면(500·1,000)·측면(1,000·500) — 2D·P&ID 모두 빠진 치수 없음', ok4,
              str({k: dims[k] for k in checks}))

        stack = pg.evaluate("""async () => {
          const a = window.__app;
          const dxf = await import('./js/dxf.js?v=136');
          const sheet = dxf.buildPlan(a.state, { dimAll: true, selId: null, view: 'side' });
          const circ = sheet.prims.filter((p) => p.k === 'c' && p.layer === 'FITTING' && Math.abs(p.r - 0.0825) < 0.002)
            .map((p) => [Math.round(p.c[0] * 1000) / 1000, Math.round(p.c[1] * 1000) / 1000]);
          const masks = sheet.prims.filter((p) => p.layer === 'MASK').length;
          const leaders = sheet.prims.filter((p) => p.k === 'l' && p.dash && p.layer === 'FITTING').length;
          const uniq = [...new Set(circ.map((q) => q[0]))];
          return { circ, uniq, masks, leaders };
        }""")
        check('측면 단면 기호 3개(밸브·스트레이너·플랜지)가 서로 다른 자리로 펼쳐짐(겹침 0)',
              len(stack['uniq']) >= 3, str(stack['circ']))
        check('펼친 기호마다 배경 가리기 판(MASK) · 점선 지시선 있음',
              stack['masks'] >= 3 and stack['leaders'] >= 3, f"mask={stack['masks']} leader={stack['leaders']}")

        # 2D 측면 스크린샷 (실제 2D 화면)
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(600)
        pg.locator('#twoViews [data-view="side"]').click()
        pg.wait_for_timeout(600)
        pg.evaluate(FRAME)
        side_dims = pg.evaluate("() => { const t = window.__app.twoD; const s = t && t.sheet; return s ? s.prims.filter((p) => p.k === 't' && p.layer === 'DIM').map((p) => p.s) : []; }")
        check('2D 측면 화면에 1,000 · 500 둘 다 보임', '1,000' in side_dims and '500' in side_dims, str(side_dims))
        shot(pg, 'preview-v136-2d-side.png')

        # ══════════════════════════════════════════════════════════════════
        print('\n⑧ 흰 배경 컷(`현재 화면 컷 담기`) — 도면 경계에 맞춘 크기·여백 정리')
        pg.locator('#twoViews [data-view="top"]').click()
        pg.wait_for_timeout(500)
        cap = pg.evaluate("""() => {
          const a = window.__app;
          const c = a.twoD.capture({ white: true });
          return { w: c.w, h: c.h, url: c.url };
        }""")
        raw = base64.b64decode(cap['url'].split(',')[1])
        cut_path = os.path.join(ROOT, 'preview-v136-print-cut.png')
        open(cut_path, 'wb').write(raw)
        check('흰 배경 컷 PNG — 도면 경계 맞춤 크기(≤2200px · 뷰포트 3072×1374 아님)',
              600 <= cap['w'] <= 2200 and 420 <= cap['h'] <= 1700 and not (cap['w'] == 3072), f"{cap['w']}×{cap['h']}")
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(raw)).convert('RGB')
            imW, imH = im.size
            px = im.load()
            # 내용(비흰색) 경계 상자 — 흰 여백 비율
            x0, y0, x1, y1 = imW, imH, -1, -1
            for y in range(0, imH, 2):
                for x in range(0, imW, 2):
                    r, g, b = px[x, y]
                    if r < 245 or g < 245 or b < 245:
                        if x < x0: x0 = x
                        if y < y0: y0 = y
                        if x > x1: x1 = x
                        if y > y1: y1 = y
            right_gap = (imW - 1 - x1) / imW
            left_gap = x0 / imW
            fill_w = (x1 - x0) / imW
            check('컷 PNG — 오른쪽 빈 여백 6% 이하 · 왼쪽 여백 2~8% (내용이 가로로 꽉 참)',
                  right_gap <= 0.06 and 0.01 <= left_gap <= 0.08 and fill_w >= 0.88,
                  f"left={left_gap:.3f} right={right_gap:.3f} fillW={fill_w:.3f}")
            # 흰 배경 비율(표본) — 인쇄용 흰 종이 컷인지
            tot = 0; wh = 0
            for y in range(0, imH, 8):
                for x in range(0, imW, 8):
                    r, g, b = px[x, y]; tot += 1
                    if r >= 248 and g >= 248 and b >= 248: wh += 1
            check('컷 PNG — 흰 배경(흰 픽셀 비율 ≥ 60%)', tot > 0 and wh / tot >= 0.6,
                  f"white={wh / max(1, tot):.2f} · {imW}×{imH}")
        except Exception as exc:
            check('컷 PNG 여백 분석', False, str(exc)[:90])

        # ══════════════════════════════════════════════════════════════════
        print('\n⑨ 인쇄 패널 열림 — 2D 하단 바(#twoBar·#twoPad) 겹침 0 (1280·1024·900)')
        pg.evaluate("() => { const a = window.__app; a.setMode('plan'); a.openPrintPanel(); }")
        pg.wait_for_timeout(500)
        pg.evaluate(FRAME)
        m = pg.evaluate("""() => {
          const R = (sel) => { const el = document.querySelector(sel); if (!el) return null;
            const b = el.getBoundingClientRect(); return { l: b.left, t: b.top, r: b.right, b: b.bottom }; };
          const overlap = (a, b) => a && b && a.l < b.r - 0.5 && a.r > b.l + 0.5 && a.t < b.b - 0.5 && a.b > b.t + 0.5;
          const pp = R('#printPanel'), bar = R('#twoBar'), pad = R('#twoPad');
          const hits = [];
          document.querySelectorAll('#printPanel button, #printPanel input, #printPanel select, #printPanel img').forEach((el) => {
            const b = el.getBoundingClientRect(); if (!b.width || !b.height) return;
            const q = { l: b.left, t: b.top, r: b.right, b: b.bottom };
            if (overlap(q, bar) || overlap(q, pad)) hits.push(el.id || el.className || el.tagName);
          });
          return { pp, bar, pad, ovBar: overlap(bar, pp), ovPad: overlap(pad, pp), hits };
        }""")
        check('1280×800 — 패널 열림: #twoBar·#twoPad 겹침 0 · 패널 자식 버튼 겹침 0',
              not m['ovBar'] and not m['ovPad'] and not m['hits'] and m['bar']['r'] <= m['pp']['l'] + 0.5,
              f"bar.r={m['bar']['r']:.0f} pp.l={m['pp']['l']:.0f} hits={m['hits']}")
        bar_r_open = m['bar']['r']
        shot(pg, 'preview-v136-print-panel.png')

        for vw, vh in [(1024, 768), (900, 700)]:
            pg.set_viewport_size({'width': vw, 'height': vh})
            pg.wait_for_timeout(350)
            pg.evaluate("() => { window.__app.positionTwoPad(); }")
            pg.wait_for_timeout(200)
            m = pg.evaluate("""() => {
              const R = (sel) => { const el = document.querySelector(sel); if (!el) return null;
                const b = el.getBoundingClientRect(); return { l: b.left, t: b.top, r: b.right, b: b.bottom }; };
              const overlap = (a, b) => a && b && a.l < b.r - 0.5 && a.r > b.l + 0.5 && a.t < b.b - 0.5 && a.b > b.t + 0.5;
              const pp = R('#printPanel'), bar = R('#twoBar'), pad = R('#twoPad');
              const hits = [];
              document.querySelectorAll('#printPanel button, #printPanel input, #printPanel select').forEach((el) => {
                const b = el.getBoundingClientRect(); if (!b.width || !b.height) return;
                const q = { l: b.left, t: b.top, r: b.right, b: b.bottom };
                if (overlap(q, bar) || overlap(q, pad)) hits.push(el.id || el.className || el.tagName);
              });
              return { ovBar: overlap(bar, pp), ovPad: overlap(pad, pp), hits, barR: bar.r, ppL: pp.l };
            }""")
            check(f'{vw}×{vh} — 패널 열림: #twoBar·#twoPad 겹침 0 · 패널 자식 겹침 0',
                  not m['ovBar'] and not m['ovPad'] and not m['hits'],
                  f"ovBar={m['ovBar']} ovPad={m['ovPad']} hits={m['hits']}")
        pg.set_viewport_size({'width': 1280, 'height': 800})
        pg.wait_for_timeout(300)
        # 패널 닫으면 다시 넓게 복귀
        pg.evaluate("() => { window.__app.closePrintPanel(); }")
        pg.wait_for_timeout(400)
        back = pg.evaluate("""() => {
          const bar = document.querySelector('#twoBar').getBoundingClientRect();
          const pp = document.querySelector('#printPanel');
          return { hidden: pp.hidden, barR: bar.right };
        }""")
        check('패널 닫으면 #twoBar 가 다시 넓게(열림보다 오른쪽 +100px 이상) 복귀',
              back['hidden'] and back['barR'] >= bar_r_open + 100, f"open={bar_r_open:.0f} closed={back['barR']:.0f}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑩ 콘솔·페이지 에러')
        ce = [e for e in errs if 'setPointerCapture' not in e and 'releasePointerCapture' not in e]
        pe = [e for e in perrs if 'setPointerCapture' not in e and 'releasePointerCapture' not in e]
        check('콘솔 에러 0', len(ce) == 0, str(ce[:3]) if ce else '없음')
        check('페이지 에러 0', len(pe) == 0, str(pe[:3]) if pe else '없음')
        try:
            b.close()
        except Exception:
            pass


def main():
    file_checks()
    run_browser()
    npass = sum(1 for _, ok, _ in results if ok)
    print(f'\n=== v136 검증 결과: {npass}/{len(results)} PASS ===')
    if npass != len(results):
        print('FAIL 항목:')
        for name, ok, detail in results:
            if not ok:
                print('  -', name, '—', detail)


if __name__ == '__main__':
    main()
