#!/usr/bin/env python3
"""이지배관 v131(v1.0.42) 라이브 확인 — 배포된 GitHub Pages 에서 **밸브·부속·장비 플랜지까지 몸통 색**인지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=131

  사용자 제보: "이건 왜 색상이 부분만 바뀌지?" — 웨이퍼 체크밸브(CV-101)를 파랑으로 바꿨더니
  가운데 몸통만 파래지고 양쪽 플랜지가 은색으로 남았다.

  · version.json = v1.0.42 / v131 / versionCode 44 · APK·AAB 경로·크기
  · 라이브 index.html 이 main.js?v=131 · style.css?v=131 을 부르는지 (v130 없음)
  · 라이브 js/builders.js 에 v131 코드(facePaintMat · 4종 부속 플랜지 · 장비 노즐)가 있는지
  · **라이브 화면에서 실제 조작**으로:
     ① 체크밸브 파랑 → 양쪽 플랜지 2장 모두 #3b82f6 · 도장 재질 → [기본] → 은색 강재 복귀
     ② 볼밸브 빨강 → 플랜지 2장 빨강 · ③ 유량계 파랑 → 플랜지 2장 파랑 · ④ 벨로우즈 초록 → 플랜지 2장 초록
     ⑤ 안전밸브(플랜지 4장) · Y 스트레이너 캡 · 유니온 소켓 끝단도 몸통 색
     ⑥ 장비(펌프·헤더·탱크) 파랑 → 노즐 플랜지까지 파랑 · [기본] → 원래대로
  · APK·AAB 다운로드 HTTP 200 · APK 크기 = version.json apkBytes · download.html 문구
  · 콘솔 오류 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v131-live.py
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
VER = '1.0.42'
CODE = 44
WEB = 'v131'
APK_URL = LIVE + f'downloads/easypipe-v{VER}.apk'
AAB_URL = LIVE + f'downloads/easypipe-v{VER}.aab'
APK_LOCAL = f'/workspace/projects/smile-piping-3d/downloads/easypipe-v{VER}.apk'
OUT = '/workspace/shots-v131'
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
  a.__store = await import('./js/store.js?v=131');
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
  a.__rootOf = (id) => a.root.children.find((o) => o.userData && o.userData.spec && o.userData.spec.id === id);
  a.__sceneOne = (type, opt) => {
    a.__clear();
    const S = a.__store;
    const o = opt || {};
    const e = S.makeEquipment(type, { x: 0, y: 1.0, z: 0, ...(o.patch || {}) });
    if (o.color) e.color = o.color;
    a.state.equipment.push(e);
    a.rebuild();
    a.camAnim = null;
    const root = a.__rootOf(e.id);
    const box = new THREE.Box3().setFromObject(root);
    const c = box.getCenter(new THREE.Vector3());
    const sz = box.getSize(new THREE.Vector3());
    const d = Math.max(sz.x, sz.y, sz.z, 0.18) * 2.15;
    a.controls.target.copy(c);
    a.camera.position.set(c.x + d * 0.58, c.y + d * 0.40, c.z + d * 0.80);
    a.camera.lookAt(c);
    a.controls.update();
    const upW = new THREE.Vector3(0, 1, 0).applyQuaternion(a.camera.quaternion).multiplyScalar(-0.17 * d);
    a.camera.position.add(upW);
    a.controls.target.add(upW);
    a.controls.update();
    return { equip: e.id, base: (S.EQUIP_TYPES[type] || {}).color, type };
  };
  a.__spec = (id) => {
    const s = a.state.equipment.find((e) => e.id === id);
    return s ? { color: s.color === undefined ? null : s.color, type: s.type } : null;
  };
  a.__meshList = (id) => {
    const root = a.__rootOf(id);
    if (!root) return null;
    const out = [];
    root.traverse((o) => {
      if (!o.isMesh || !o.material || !o.material.color) return;
      out.push({
        hex: '#' + o.material.color.getHexString(),
        r: Math.round(Number(o.material.roughness || 0) * 1000) / 1000,
        m: Math.round(Number(o.material.metalness || 0) * 1000) / 1000,
        flange: !!o.userData.flange,
        edge: !!o.userData.flangeEdge,
      });
    });
    return out;
  };
  a.__pick = (kind, id) => { a.select(kind, id); return true; };
  return true;
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 30))))"


def near(hexa, hexb, tol=14):
    if not (isinstance(hexa, str) and isinstance(hexb, str) and len(hexa) == 7 and len(hexb) == 7):
        return False
    a = [int(hexa[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(hexb[i:i + 2], 16) for i in (1, 3, 5)]
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def main():
    st, body = http(LIVE + 'version.json')
    ver = json.loads(body.decode('utf-8')) if st == 200 else {}
    check(f'라이브 version.json — {VER} / {WEB} / versionCode {CODE}',
          ver.get('versionName') == VER and ver.get('webVersion') == WEB and ver.get('versionCode') == CODE,
          str(ver))

    st, body = http(LIVE + 'index.html')
    html = body.decode('utf-8', 'ignore')
    check('라이브 index.html — main.js?v=131 · style.css?v=131 (v130 없음)',
          'main.js?v=131' in html and 'style.css?v=131' in html and '?v=130' not in html, str(st))

    st, body = http(LIVE + 'js/builders.js?v=131')
    js = body.decode('utf-8', 'ignore')
    marks = ['function facePaintMat(spec, bodyMat, steel)',
             'equipFlangeSide(g, spec, sx, { defW: 0.108, defH: 0.26, defD: 0.22, bodyEnd: 0.03, neckR: 0.1, mat: facePaintMat(spec, bodyMat, steel) })',
             'equipFlangeSide(g, spec, sx, { defW: 0.234, defH: 0.34, defD: 0.24, bodyEnd: 0.1, mat: facePaintMat(spec, bodyMat, steel) })',
             'R, (od / 2) * 1.03, T, facePaintMat(spec, bodyMat, steel), bore);',
             'flangeMesh(g, c, dir, flangeOd(n.bore) / 2, n.r * 1.03, T, paintedNoz ? bodyMat : ring, n.bore);']
    check('라이브 js/builders.js — v131 플랜지·노즐 색상 통일 코드 5종', all(m in js for m in marks),
          ','.join(m[:30] for m in marks if m not in js) or f'{len(js):,}B')

    st, body = http(LIVE + 'js/main.js?v=131')
    mjs = body.decode('utf-8', 'ignore')
    check('라이브 js/main.js — v130 색상 UI 코드 유지(회귀)', 'equipLineColor(spec)' in mjs and 'syncColorChips' in mjs,
          f'{len(mjs):,}B')

    st, body = http(APK_URL)
    check('APK 다운로드 HTTP 200 + 크기 일치', st == 200 and len(body) == ver.get('apkBytes'),
          f'{st} {len(body):,}B / {ver.get("apkBytes")}')
    if os.path.exists(APK_LOCAL):
        check('라이브 APK = 로컬 APK (바이트 동일)', body == open(APK_LOCAL, 'rb').read(),
              f'{len(body):,}B')
    st, _ = http(AAB_URL, 'HEAD')
    check('AAB 다운로드 HTTP 200', st == 200, str(st))
    st, body = http(LIVE + 'download.html')
    dl = body.decode('utf-8', 'ignore')
    check(f'라이브 download.html — easypipe-v{VER}.apk · v1.0.41 없음',
          f'easypipe-v{VER}.apk' in dl and 'v1.0.41' not in dl and '1.0.41' not in dl, str(st))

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
        page.goto(LIVE + '?v=131', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');"
                      "localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        page.wait_for_timeout(900)
        page.evaluate(SETUP)
        page.evaluate('() => { window.__app.propsGuardUntil = 0; window.__app.propsGhostUntil = 0; }')

        def shot(path):
            from PIL import Image, ImageStat
            for i in range(5):
                try:
                    page.evaluate(FRAME)
                    page.wait_for_timeout(260)
                    page.screenshot(path=path)
                    im = Image.open(path).convert('L').crop((20, 120, 370, 430))
                    if ImageStat.Stat(im).stddev[0] > 6.0:
                        return True
                except Exception as exc:
                    print('   (스크린샷 재시도', i + 1, str(exc)[:60], ')')
                page.wait_for_timeout(450)
            return False

        def scene(t):
            return page.evaluate('(t) => window.__app.__sceneOne(t, {})', t)

        def pick(id_):
            page.evaluate('(id) => window.__app.__pick("equipment", id)', id_)
            page.evaluate('() => { const a = window.__app; a.propsGuardUntil = 0; a.propsGhostUntil = 0; }')
            page.evaluate(FRAME)
            page.wait_for_timeout(90)

        def chip(col):
            page.locator(f'.color-chip[data-col="{col}"]').click()
            page.evaluate(FRAME)
            page.wait_for_timeout(80)

        def meshes(id_):
            return page.evaluate('(id) => window.__app.__meshList(id)', id_) or []

        def spec_of(id_):
            return page.evaluate('(id) => window.__app.__spec(id)', id_)

        # ── ① 체크밸브 파랑 — 라이브에서 가장 먼저 ─────────────────────
        print('\n① 라이브 — 체크밸브 파랑 → 양쪽 플랜지까지 · [기본] → 은색')
        s = scene('check')
        pick(s['equip'])
        base = [m['hex'] for m in meshes(s['equip']) if m['flange']]
        chip('#3b82f6')
        page.wait_for_timeout(200)
        shot(f'{OUT}/v131-live-01-check-blue.png')
        fl = [m for m in meshes(s['equip']) if m['flange']]
        s1 = spec_of(s['equip'])
        check('① 라이브 — 체크밸브 파랑 → 플랜지 2장 모두 #3b82f6 · 금속성 0.02',
              len(fl) == 2 and all(near(m['hex'], '#3b82f6') for m in fl) and all(m['m'] <= 0.1 for m in fl)
              and s1['color'] == '#3b82f6',
              f'{s1["color"]} · {[(m["hex"], m["m"]) for m in fl]}')
        chip('')
        page.wait_for_timeout(200)
        fl2 = [m for m in meshes(s['equip']) if m['flange']]
        s2 = spec_of(s['equip'])
        check('① 라이브 — [기본] → 플랜지 #9aa3ab 금속 0.85 복귀',
              [m['hex'] for m in fl2] == base and all(m['m'] >= 0.7 for m in fl2)
              and near(s2['color'] or '', s['base'] or ''),
              f'{s2["color"]} · {[(m["hex"], m["m"]) for m in fl2]}')

        # ── ② 볼밸브 빨강 · 유량계 파랑 · 벨로우즈 초록 ────────────────
        print('② 라이브 — 볼밸브 빨강 · 유량계 파랑 · 벨로우즈 초록')
        bad = []
        for t, col, fn in (('ball', '#ef4444', 'v131-live-02-ball-red.png'),
                           ('flow', '#3b82f6', 'v131-live-03-flow-blue.png'),
                           ('bellows', '#22c55e', 'v131-live-04-bellows-green.png')):
            s = scene(t)
            pick(s['equip'])
            bb = [m['hex'] for m in meshes(s['equip']) if m['flange']]
            chip(col)
            page.wait_for_timeout(200)
            shot(f'{OUT}/{fn}')
            fl = [m for m in meshes(s['equip']) if m['flange']]
            if not (len(fl) == 2 and all(near(m['hex'], col) for m in fl) and all(m['m'] <= 0.1 for m in fl)):
                bad.append((t, [(m['hex'], m['m']) for m in fl]))
            chip('')
            back = [m['hex'] for m in meshes(s['equip']) if m['flange']]
            if back != bb:
                bad.append((t, 'back', back, bb))
        check('② 라이브 — 볼밸브·유량계·벨로우즈 플랜지 2장 모두 그 색 · [기본] 복귀', not bad, str(bad[:3]))

        # ── ③ 안전밸브(4장) · Y 스트레이너 캡 · 유니온 소켓 ─────────────
        print('③ 라이브 — 안전밸브 플랜지 4장 · Y 스트레이너 · 유니온')
        bad3 = []
        s = scene('safety_valve')
        pick(s['equip'])
        chip('#3b82f6')
        page.wait_for_timeout(200)
        shot(f'{OUT}/v131-live-05-safety-valve-blue.png')
        fl = [m for m in meshes(s['equip']) if m['flange']]
        if not (len(fl) == 4 and all(near(m['hex'], '#3b82f6') for m in fl)):
            bad3.append(('safety_valve', [(m['hex'], m['m']) for m in fl]))
        chip('')
        for t in ('yvalve', 'union'):
            s = scene(t)
            pick(s['equip'])
            before = [m['hex'] for m in meshes(s['equip'])]
            chip('#22c55e')
            page.wait_for_timeout(200)
            ms = meshes(s['equip'])
            fl = [m for m in ms if m['flange']]
            if fl:
                if not all(near(m['hex'], '#22c55e') for m in fl):
                    bad3.append((t, 'flange', [(m['hex'], m['m']) for m in fl]))
            else:
                # 유니온 — 강재 소켓 끝단(#9aa3ab)이 몸통 색(#22c55e)으로 바뀐다
                if '#9aa3ab' in [m['hex'] for m in ms] or not any(near(m['hex'], '#22c55e') for m in ms):
                    bad3.append((t, sorted(set(m['hex'] for m in ms))))
            chip('')
            if [m['hex'] for m in meshes(s['equip'])] != before:
                bad3.append((t, 'back'))
        check('③ 라이브 — 안전밸브 플랜지 4장 · Y 캡 · 유니온 소켓 끝 모두 몸통 색', not bad3, str(bad3[:3]))

        # ── ④ 장비 — 노즐 플랜지까지 몸통 색 ────────────────────────────
        print('④ 라이브 — 펌프·헤더·탱크 노즐까지 몸통 색')
        bad4 = []
        for t, fn in (('pump', 'v131-live-06-pump-blue.png'), ('header', 'v131-live-07-header-blue.png'),
                      ('tank', None)):
            s = scene(t)
            pick(s['equip'])
            bb = [m['hex'] for m in meshes(s['equip']) if m['flange']]
            chip('#3b82f6')
            page.wait_for_timeout(200)
            if fn:
                shot(f'{OUT}/{fn}')
            fl = [m for m in meshes(s['equip']) if m['flange']]
            if not fl or not all(near(m['hex'], '#3b82f6') for m in fl):
                bad4.append((t, sorted(set(m['hex'] for m in fl))))
            chip('')
            if [m['hex'] for m in meshes(s['equip']) if m['flange']] != bb:
                bad4.append((t, 'back'))
        check('④ 라이브 — 장비 3종 노즐·플랜지 #3b82f6 · [기본] 복귀', not bad4, str(bad4[:3]))

        print('\n콘솔 오류:', errs[:6] if errs else '없음')
        check('⑤ 라이브 콘솔 오류 0', not errs, '; '.join(errs[:3]))
        b.close()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n결과 {ok}/{len(results)} 통과')
    for name, o, d in results:
        if not o:
            print('  FAIL', name, d)
    return 0 if ok == len(results) else 1


sys.exit(main())
