#!/usr/bin/env python3
"""이지배관 v128 라이브 확인 — 배포된 GitHub Pages 에서 엘보 4가지 수정이 실제로 도는지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=128

  · version.json = v1.0.39 / v128 / versionCode 41 · APK·AAB 경로·크기
  · 라이브 index.html 이 main.js?v=128 로 부르는지
  · 라이브 js/main.js 에 v128 코드(PAINT_INHERIT_TYPES · syncCursorToElbow · padAxisPick · dirAtPoint)가 있는지
  · **라이브 화면에서 실제 모바일 UI 클릭**으로 사용자 4가지를 다시 재현:
     ① 보라 배관 → 90° 엘보(팔레트) → 속성 ↻우45° → `2000`  : 엘보 색·0mm·회전 출구 방향
     ② 수평 보라 배관 → 패드 45°+← → 45° 엘보 → `1000`       : 위로 안 들림(y=0)·0mm·곧장
     ③ 수직 → 45° 엘보(↑) → 45° 엘보(↓) → `2000`            : 합계 90° 수평·추가 엘보 0
  · APK·AAB 다운로드 HTTP 200 · APK 크기 = version.json apkBytes · download.html 문구
  · 콘솔 오류 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v128-live.py
"""
import json
import math
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
VER = '1.0.39'
CODE = 41
WEB = 'v128'
APK_URL = LIVE + f'downloads/easypipe-v{VER}.apk'
AAB_URL = LIVE + f'downloads/easypipe-v{VER}.aab'
OUT = '/workspace/shots-v128'
os.makedirs(OUT, exist_ok=True)
results = []
PURPLE = '#a855f7'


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


def dist(p, q):
    return math.sqrt(sum((p[k] - q[k]) ** 2 for k in 'xyz'))


def unit(v):
    l = math.sqrt(sum(v[k] ** 2 for k in 'xyz')) or 1
    return {k: v[k] / l for k in 'xyz'}


def angle(a, b):
    a, b = unit(a), unit(b)
    return math.degrees(math.acos(max(-1, min(1, sum(a[k] * b[k] for k in 'xyz')))))


SETUP = r"""
async () => {
  const a = window.__app;
  const THREE = await import('three');
  a.__store = await import('./js/store.js?v=128');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(true); } catch (e) {}
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  window.__look = (cx, cy, cz, tx, ty, tz) => {
    a.camAnim = null;
    a.camera.position.set(cx, cy, cz);
    a.controls.target.set(tx, ty, tz);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    a._orbitD = a.camera.position.distanceTo(a.controls.target);
    a.camera.updateMatrixWorld(true);
    a.renderer.render(a.scene, a.camera);
  };
  window.__screenOf = (p) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const v = new THREE.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  window.__box = () => {
    const box = new THREE.Box3();
    const add = (o) => { if (o) { o.updateWorldMatrix(true, true); box.expandByObject(o); } };
    a.state.pipes.forEach((p) => add(a.findObject({ kind: 'pipe', id: p.id })));
    a.state.equipment.forEach((e) => add(a.findObject({ kind: 'equipment', id: e.id })));
    if (box.isEmpty()) {
      a.state.pipes.forEach((p) => (p.points || []).forEach((q) => box.expandByPoint(new THREE.Vector3(q.x, q.y, q.z))));
      a.state.equipment.forEach((e) => box.expandByPoint(new THREE.Vector3(e.x, e.y, e.z)));
    }
    return box;
  };
  window.__fit = () => {
    const box = window.__box();
    const c = box.isEmpty() ? new THREE.Vector3(0, 1, 0) : box.getCenter(new THREE.Vector3());
    const size = box.isEmpty() ? new THREE.Vector3(1, 1, 1) : box.getSize(new THREE.Vector3());
    const radius = Math.max(0.45, size.length() / 2);
    const vFov = THREE.MathUtils.degToRad(a.camera.fov);
    const hFov = 2 * Math.atan(Math.tan(vFov / 2) * Math.max(0.5, a.camera.aspect));
    const dist = radius / Math.sin(Math.min(vFov, hFov) / 2) * 1.05;
    const d = new THREE.Vector3(0.92, 0.62, 0.95).normalize();
    window.__look(c.x + d.x * dist, Math.max(0.2, c.y + d.y * dist), c.z + d.z * dist, c.x, c.y, c.z);
  };
  window.__geo = () => {
    const S = a.__store;
    const g = (p) => ({ x: +p.x.toFixed(4), y: +p.y.toFixed(4), z: +p.z.toFixed(4) });
    return {
      pipes: a.state.pipes.map((p) => ({
        color: p.color || null, pts: p.points.map(g),
        len: +((p.points || []).reduce((s, q, i) => (i ? s + Math.hypot(q.x - p.points[i - 1].x, q.y - p.points[i - 1].y, q.z - p.points[i - 1].z) : 0), 0)).toFixed(4),
      })),
      equip: a.state.equipment.map((e) => ({
        id: e.id, type: e.type, color: e.color || null,
        faces: S.equipConnectFaces(e).map((f) => ({ nid: f.nid, tip: g(f.tip), axis: g(f.axis) })),
      })),
      cursor: g(a.cmdCursor), lastDir: a.lastDirV, pending: a.pending,
      toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
    };
  };
  return true;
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
    check(f'라이브 index.html — main.js?v=128', 'main.js?v=128' in html and '?v=127' not in html, str(st))
    st, body = http(LIVE + 'js/main.js?v=128')
    js = body.decode('utf-8', 'ignore')
    marks = ['PAINT_INHERIT_TYPES', 'syncCursorToElbow', 'padAxisPick', 'dirAtPoint', 'equipPaintAt']
    check('라이브 js/main.js — v128 코드 5종', all(m in js for m in marks),
          ','.join(m for m in marks if m not in js) or f'{len(js):,}B')
    st, body = http(APK_URL)
    check('APK 다운로드 HTTP 200 + 크기 일치', st == 200 and len(body) == ver.get('apkBytes'),
          f'{st} {len(body):,}B / {ver.get("apkBytes")}')
    st, body = http(AAB_URL, 'HEAD')
    check('AAB 다운로드 HTTP 200', st == 200, str(st))
    st, body = http(LIVE + 'download.html')
    dl = body.decode('utf-8', 'ignore')
    check(f'라이브 download.html — easypipe-v{VER}.apk', f'easypipe-v{VER}.apk' in dl and 'v1.0.38' not in dl, str(st))

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=1,
                          is_mobile=True, has_touch=True)
        page.set_default_timeout(30000)
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.goto(LIVE + '?v=128', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=30000)
        page.wait_for_timeout(800)
        page.evaluate(SETUP)

        def close_props():
            if page.evaluate('() => !document.getElementById("props").hidden'):
                page.click('#btnPropClose')
                page.wait_for_timeout(180)

        def reset(y=0.4):
            page.evaluate("""(y) => {
              const a = window.__app;
              try { a.closeModal(); } catch (e) {}
              try { a.setDrawerOpen(false); } catch (e) {}
              a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
              a.selection = null; a.pending = null; a.diag45 = false; a.lastDirV = null;
              a.cmdCursor = { x: 0, y: y, z: 0 };
              a.setCmdBore('50A'); a.setCmdConn('none', true); a.dirFrame = 'me';
              a.rebuild();
              document.querySelectorAll('#props').forEach((p) => { p.hidden = true; });
              a.highlightPad();
              window.__look(2.2, 2.0, 3.2, 0, 0.9, -0.5);
            }""", y)
            page.wait_for_timeout(150)

        def run_cmd(text):
            close_props()
            page.click('#cmdInput')
            page.fill('#cmdInput', text)
            page.click('#cmdRun')
            page.wait_for_timeout(600)

        def tap(p, keep=False):
            scr = page.evaluate('(p) => window.__screenOf(p)', p)
            page.mouse.click(scr['x'], scr['y'])
            page.wait_for_timeout(320)
            if not keep:
                close_props()

        def color_purple(p):
            tap(p, keep=True)
            page.click('[data-act="pcol"][data-col="#a855f7"]')
            page.wait_for_timeout(280)
            close_props()

        def pad(sel):
            page.click(sel)
            page.wait_for_timeout(180)

        def add(kind):
            page.click('#btnDrawer')
            page.wait_for_timeout(450)
            btn = page.query_selector(f'#equipGrid .equip-btn[data-type="{kind}"]')
            btn.scroll_into_view_if_needed()
            btn.click()
            page.wait_for_timeout(600)
            page.evaluate('() => window.__app.setDrawerOpen(false)')
            page.wait_for_timeout(150)

        def geo():
            return page.evaluate('() => window.__geo()')

        def shot(name):
            close_props()
            page.evaluate('() => window.__fit()')
            page.wait_for_timeout(250)
            page.screenshot(path=f'{OUT}/v128-live-{name}.png')
            print(f'    · {OUT}/v128-live-{name}.png')

        def elbows(g):
            return [e for e in g['equip'] if e['type'] in ('elbow', 'elbow45')]

        # ① 보라 수직 배관 → 90° 엘보 → ↻우45° → 2000
        reset()
        run_cmd('50a 위 1000')
        g = geo()
        end = g['pipes'][0]['pts'][-1]
        color_purple({'x': end['x'], 'y': end['y'] - 0.45, 'z': end['z']})
        tap(end)
        add('elbow')
        g = geo()
        el = elbows(g)[0]
        legA = next(f for f in el['faces'] if f['nid'] == 'legA')
        legB = next(f for f in el['faces'] if f['nid'] == 'legB')
        check('① 라이브 — 엘보 색이 배관 색(보라)을 이어받음', el['color'] == PURPLE, str(el['color']))
        check('① 라이브 — 엘보 입구가 배관 끝에 0mm', dist(legA['tip'], end) < 0.001,
              f"{round(dist(legA['tip'], end) * 1000, 2)}mm")
        shot('01-elbow-color')
        tap(legB['tip'], keep=True)
        if page.evaluate('() => document.getElementById("props").hidden'):
            tap(legA['tip'], keep=True)
        btn = page.query_selector('[data-act="rot3"][data-k="yaw"][data-d="45"]')
        btn.scroll_into_view_if_needed()
        btn.click()
        page.wait_for_timeout(550)
        close_props()
        g = geo()
        el = elbows(g)[0]
        legB = next(f for f in el['faces'] if f['nid'] == 'legB')
        check('① 라이브 — 회전 뒤 커서가 새 출구', dist(g['cursor'], legB['tip']) < 0.001,
              f"{round(dist(g['cursor'], legB['tip']) * 1000, 2)}mm")
        check('① 라이브 — 진행 방향 = 회전된 출구 축',
              g['lastDir'] and angle(g['lastDir'], legB['axis']) < 1,
              f"{round(angle(g['lastDir'], legB['axis']), 2) if g['lastDir'] else 'null'}°")
        run_cmd('2000')
        g = geo()
        p2 = g['pipes'][1]
        seg = unit({k: p2['pts'][1][k] - p2['pts'][0][k] for k in 'xyz'})
        check('① 라이브 — 2000이 회전된 출구에서 곧장(0mm·방향·길이)',
              dist(p2['pts'][0], legB['tip']) < 0.002 and angle(seg, legB['axis']) < 1
              and abs(p2['len'] - 2.0) < 0.01 and len(elbows(g)) == 1,
              f"{round(dist(p2['pts'][0], legB['tip']) * 1000, 2)}mm · {round(angle(seg, legB['axis']), 2)}° · {p2['len']}m · 엘보 {len(elbows(g))}")
        check('① 라이브 — 이은 배관도 보라', p2['color'] == PURPLE, str(p2['color']))
        shot('02-after-2000')

        # ② 수평 보라 배관 → 패드 45°+← → 45° 엘보 → 1000
        reset()
        run_cmd('50a 앞 1000')
        g = geo()
        end = g['pipes'][0]['pts'][-1]
        color_purple({'x': end['x'], 'y': end['y'], 'z': end['z'] + 0.45})
        tap(end)
        pad('#pad45')
        pad('#dirPad .pad-btn[data-dir="x:-1"]')
        add('elbow45')
        g = geo()
        el = elbows(g)[0]
        legA = next(f for f in el['faces'] if f['nid'] == 'legA')
        legB = next(f for f in el['faces'] if f['nid'] == 'legB')
        check('② 라이브 — 45° 엘보 입구 0mm·색 이어받기',
              dist(legA['tip'], end) < 0.001 and el['color'] == PURPLE,
              f"{round(dist(legA['tip'], end) * 1000, 2)}mm · {el['color']}")
        check('② 라이브 — 위로 들리지 않음(출구 y=0)·45° 꺾임',
              abs(legB['axis']['y']) < 0.02 and abs(angle(legA['axis'], legB['axis']) - 135) < 1.5,
              f"{legB['axis']} · {round(angle(legA['axis'], legB['axis']), 2)}°")
        shot('03-elbow45-horizontal')
        run_cmd('1000')
        g = geo()
        p2 = g['pipes'][1]
        seg = unit({k: p2['pts'][1][k] - p2['pts'][0][k] for k in 'xyz'})
        check('② 라이브 — 이은 배관이 그 방향으로 곧장(추가 엘보 0)',
              len(elbows(g)) == 1 and dist(p2['pts'][0], legB['tip']) < 0.002 and angle(seg, legB['axis']) < 1,
              f"엘보 {len(elbows(g))} · {round(dist(p2['pts'][0], legB['tip']) * 1000, 2)}mm · {round(angle(seg, legB['axis']), 2)}°")
        shot('04-elbow45-after-1000')

        # ③ 수직 → 45°(↑) → 45°(↓) → 2000 (캡처 34601)
        reset()
        run_cmd('50a 위 1000')
        color_purple({'x': 0, 'y': 0.95, 'z': 0})
        tap(geo()['pipes'][0]['pts'][-1])
        pad('#pad45')
        pad('#dirPad .pad-btn[data-dir="y:1"]')
        add('elbow45')
        g = geo()
        b1 = next(f for f in elbows(g)[0]['faces'] if f['nid'] == 'legB')
        pad('#pad45')
        pad('#dirPad .pad-btn[data-dir="y:-1"]')
        add('elbow45')
        g = geo()
        els = elbows(g)
        a2 = next(f for f in els[1]['faces'] if f['nid'] == 'legA')
        b2 = next(f for f in els[1]['faces'] if f['nid'] == 'legB')
        check('③ 라이브 — 두 45° 엘보 0mm · 합계 90° 수평',
              len(els) == 2 and dist(a2['tip'], b1['tip']) < 0.002 and abs(b2['axis']['y']) < 0.02,
              f"엘보 {len(els)} · {round(dist(a2['tip'], b1['tip']) * 1000, 2)}mm · {b2['axis']}")
        shot('05-two-45')
        run_cmd('2000')
        g = geo()
        p2 = g['pipes'][1]
        check('③ 라이브 — 2000이 그 출구에서 곧장(추가 엘보 없음)',
              len(elbows(g)) == 2 and dist(p2['pts'][0], b2['tip']) < 0.002 and abs(p2['len'] - 2.0) < 0.01,
              f"엘보 {len(elbows(g))} · {p2['len']}m")
        shot('06-two-45-after-2000')

        check('라이브 콘솔 오류 0', len(errs) == 0, str(errs[:3]))
        b.close()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n=== {ok}/{len(results)} PASS')
    for n, o, d in results:
        if not o:
            print('  FAIL:', n, '—', d)
    sys.exit(0 if ok == len(results) else 1)


if __name__ == '__main__':
    main()
