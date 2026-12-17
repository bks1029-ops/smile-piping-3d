#!/usr/bin/env python3
"""이지배관 v128(v1.0.39) 검증 — 45° 엘보·회전 방향·색상 이어받기.

사용자 제보 (2026-12-17 `34593`·`34595`·`34597`·`34599`·`34601`, "45도 수정만 지금 몇번째야")
  ① 보라 배관 끝에 앉는 엘보가 은색으로 그려졌다 (색 이어받기 안 됨).
  ② 90°/45° 엘보를 속성에서 45° 돌린 뒤 `2000`을 치면 회전된 출구가 아니라
     회전 전 축(←)으로 나가거나 그 자리에서 45° 엘보가 하나 더 붙었다.
  ③ 패드 `45°` + `←`(수평)를 고르고 45° 엘보를 놓으면 왼쪽 45°가 아니라 **위로 들렸다**.
  ④ 보라 배관 끝 45° 엘보가 배관 끝에서 떠서 어긋나 붙었다(입구 0mm 안 맞음).

이 스크립트는 **실제 모바일 UI 버튼**(패드 ←·↑·45°, 명령창 입력 + [실행], 팔레트 `45° 엘보`,
속성창 `↻ 우 45°` 회전, 색상 칩)을 눌러 사용자가 겪은 4가지를 그대로 재현하고,
단계마다 3D 캔버스 스크린샷을 남긴다. 판정은 화면 픽셀이 아니라 실제 3D 기하(접합면·배관 끝·
메시 재질색)로 한다.

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v128.py
"""
import functools
import http.server
import json
import math
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8928
ROOT = '/workspace/projects/smile-piping-3d'
OUT = ROOT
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
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(true); } catch (e) {}
  // 시험 중 카메라가 저절로 따라가면 화면 좌표 투영이 흔들린다 — 그 기능만 끄고 앱 로직은 그대로 둔다.
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  const THREE = await import('three');
  window.__three = THREE;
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
  // 지금 도면(배관·부속)만 기준으로 등각·평면 시점을 잡는다 — 앱의 grid/바닥은 빼고.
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
  window.__frame = (dirV, fill, tiltY) => {
    const box = window.__box();
    const c = box.isEmpty() ? new THREE.Vector3(0, 1, 0) : box.getCenter(new THREE.Vector3());
    const size = box.isEmpty() ? new THREE.Vector3(1, 1, 1) : box.getSize(new THREE.Vector3());
    const radius = Math.max(0.45, size.length() / 2);
    const vFov = THREE.MathUtils.degToRad(a.camera.fov);
    const hFov = 2 * Math.atan(Math.tan(vFov / 2) * Math.max(0.5, a.camera.aspect));
    const fov = Math.min(vFov, hFov);
    const dist = radius / Math.sin(fov / 2) * (fill || 1.05);
    const d = dirV.clone().normalize();
    window.__look(c.x + d.x * dist, Math.max(0.2, c.y + d.y * dist), c.z + d.z * dist,
      c.x, (tiltY == null ? c.y : tiltY), c.z);
  };
  window.__fit = () => window.__frame(new THREE.Vector3(0.92, 0.62, 0.95), 1.05);
  window.__top = () => window.__frame(new THREE.Vector3(0.001, 1, 0.0016), 1.0, 0);
  window.__geo = async () => {
    const S = await import('./js/store.js?v=128');
    const g = (p) => ({ x: +p.x.toFixed(4), y: +p.y.toFixed(4), z: +p.z.toFixed(4) });
    return {
      pipes: a.state.pipes.map((p) => ({
        id: p.id, color: p.color || null, bore: p.bore,
        pts: p.points.map(g),
        len: +((p.points || []).reduce((s, q, i) => (i ? s + Math.hypot(q.x - p.points[i - 1].x, q.y - p.points[i - 1].y, q.z - p.points[i - 1].z) : 0), 0)).toFixed(4),
      })),
      equip: a.state.equipment.map((e) => ({
        id: e.id, type: e.type, color: e.color || null, yaw: e.yaw || 0,
        faces: S.equipConnectFaces(e).map((f) => ({ nid: f.nid, tip: g(f.tip), axis: g(f.axis) })),
      })),
      cursor: g(a.cmdCursor), lastDir: a.lastDirV, pending: a.pending,
      diag45: a.diag45, marked: a.cmdMarked, dirFrame: a.dirFrame,
      toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
    };
  };
  // 부속 메시에 실제로 칠해진 재질색 — spec.color 가 아니라 화면에 나오는 색을 본다
  window.__meshCols = (id) => {
    const obj = a.findObject({ kind: 'equipment', id });
    const out = [];
    const visit = (o) => {
      if (!o) return;
      if (o.isMesh && o.material) {
        const ms = Array.isArray(o.material) ? o.material : [o.material];
        ms.forEach((m) => {
          if (m && m.color) out.push('#' + m.color.getHexString());
        });
      }
      (o.children || []).forEach(visit);
    };
    visit(obj);
    const uniq = [...new Set(out)];
    return uniq.sort((p, q) => q.length - p.length);
  };
  return true;
}
"""


def dist(p, q):
    return math.sqrt(sum((p[k] - q[k]) ** 2 for k in 'xyz'))


def unit(v):
    l = math.sqrt(sum(v[k] ** 2 for k in 'xyz')) or 1
    return {k: v[k] / l for k in 'xyz'}


def angle(a, b):
    a, b = unit(a), unit(b)
    return math.degrees(math.acos(max(-1, min(1, sum(a[k] * b[k] for k in 'xyz')))))


def main():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{PORT}/index.html?v=128'
    PURPLE = '#a855f7'

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'])
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=1,
                                is_mobile=True, has_touch=True)
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' else None)
        page.goto(url)
        page.wait_for_timeout(2500)
        page.evaluate(SETUP)

        def new_page():
            p = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=1,
                                 is_mobile=True, has_touch=True)
            p.on('pageerror', lambda e: errs.append(str(e)))
            p.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' else None)
            p.goto(url)
            p.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=30000)
            p.wait_for_timeout(1200)
            p.evaluate(SETUP)
            return p

        def fresh():
            """장면마다 **새 탭**을 띄운다 — 헤드리스 소프트웨어 GL이 여러 번 그리면 탭이 죽어
            (흰 화면) 캡처가 빈다. 장면별로 새 렌더러 컨텍스트를 쓴다."""
            nonlocal page
            old = page
            page = new_page()
            try:
                old.close()
            except Exception:
                pass

        def reset(y=0.4):
            page.evaluate("""(y) => {
              const a = window.__app;
              try { a.closeModal(); } catch (e) {}
              try { a.setDrawerOpen(false); } catch (e) {}
              a.cancelLinkRoute();
              a.focusView = null;
              a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
              a.selection = null; a.multiSel = []; a.multiMode = false;
              a.pending = null; a.diag45 = false; a.lastDirV = null;
              a.cmdCursor = { x: 0, y: y, z: 0 };
              a.setCmdBore('50A'); a.setCmdConn('none', true);
              a.dirFrame = 'me';
              a.rebuild();
              document.querySelectorAll('#props').forEach((p) => { p.hidden = true; });
              a.highlightPad();
              window.__look(2.2, 2.0, 3.2, 0, 0.9, -0.5);
            }""", y)
            page.wait_for_timeout(150)

        def close_props():
            if page.evaluate('() => !document.getElementById("props").hidden'):
                page.click('#btnPropClose')
                page.wait_for_timeout(200)

        def run_cmd(text):
            """실제 명령창 입력 + [실행] 버튼 클릭."""
            close_props()
            page.click('#cmdInput')
            page.fill('#cmdInput', text)
            page.click('#cmdRun')
            page.wait_for_timeout(650)

        def tap(p, keep_props=False):
            """3D 캔버스를 실제로 눌러 그 자리에 커서를 두거나 고른다."""
            scr = page.evaluate('(p) => window.__screenOf(p)', p)
            page.mouse.click(scr['x'], scr['y'])
            page.wait_for_timeout(350)
            if not keep_props:
                close_props()

        def color_purple(p_on_pipe):
            tap(p_on_pipe, keep_props=True)
            page.click('[data-act="pcol"][data-col="#a855f7"]')
            page.wait_for_timeout(300)
            close_props()

        def pad(sel):
            page.click(sel)
            page.wait_for_timeout(200)

        def add_from_palette(kind):
            page.click('#btnDrawer')
            page.wait_for_timeout(500)
            btn = page.query_selector(f'#equipGrid .equip-btn[data-type="{kind}"]')
            btn.scroll_into_view_if_needed()
            btn.click()
            page.wait_for_timeout(700)
            page.evaluate('() => window.__app.setDrawerOpen(false)')
            page.wait_for_timeout(200)

        def ensure_props(el):
            """엘보 속성창(3축 회전)이 떠 있게 — 팔레트로 붙인 뒤 선택이 유지되면 그대로,
            아니면 엘보 끝면을 실제로 톡 눌러 고른다."""
            def shown():
                return page.evaluate('() => !document.getElementById("props").hidden')
            def is_sel():
                return el['id'] in page.evaluate('() => JSON.stringify(window.__app.selection || null)')
            if shown() and is_sel():
                return True
            for f in el['faces']:
                tap(f['tip'], keep_props=True)
                if shown() and is_sel():
                    return True
            return False

        def rotate_sel(axis, deg):
            btn = page.query_selector(f'[data-act="rot3"][data-k="{axis}"][data-d="{deg}"]')
            btn.scroll_into_view_if_needed()
            btn.click()
            page.wait_for_timeout(600)
            close_props()

        def geo():
            return page.evaluate('() => window.__geo()')

        def snap(path, tries=3):
            """캔버스가 빈 화면(흰 화면)으로 찍히면 한 번 더 그려 다시 찍는다."""
            from PIL import Image
            for i in range(tries):
                page.evaluate("""() => {
                  const a = window.__app;
                  a.camAnim = null;
                  a.camera.updateMatrixWorld(true);
                  a.renderer.render(a.scene, a.camera);
                }""")
                page.wait_for_timeout(320)
                page.screenshot(path=path)
                im = Image.open(path).convert('L').crop((0, 220, 780, 1300))
                px = list(im.getdata())
                mean = sum(px) / max(1, len(px))
                if mean < 150:
                    return True
                print(f'    (빈 화면으로 찍혀 다시 렌더 {i + 1})')
            return False

        def shot(name, top=False):
            close_props()
            page.evaluate('() => window.__fit()')
            page.wait_for_timeout(250)
            snap(f'{OUT}/preview-v128-{name}.png')
            print(f'    · {OUT}/preview-v128-{name}.png')
            if top:
                page.evaluate('() => window.__top()')
                page.wait_for_timeout(250)
                snap(f'{OUT}/preview-v128-{name}-top.png')
                print(f'    · {OUT}/preview-v128-{name}-top.png')

        def elbows(g):
            return [e for e in g['equip'] if e['type'] in ('elbow', 'elbow45')]

        # ── 시나리오 ①: 수직 보라 배관 → 90° 엘보 → 속성에서 45° 회전 → `2000` ──────
        print('\n① 수직 보라 배관 + 90° 엘보(팔레트) + ↻ 우 45° + `2000`')
        reset(0.4)
        run_cmd('50a 위 1000')
        g = geo()
        pipe_end = g['pipes'][0]['pts'][-1]
        color_purple({'x': pipe_end['x'], 'y': pipe_end['y'] - 0.45, 'z': pipe_end['z']})
        g = geo()
        check('①-1 배관이 보라로 칠해짐', g['pipes'][0]['color'] == PURPLE, g['pipes'][0]['color'])
        tap(pipe_end)                                  # 커서를 배관 끝에 다시 둔다
        add_from_palette('elbow')
        g = geo()
        els = elbows(g)
        check('①-2 엘보가 1개 붙음', len(els) == 1, f'{len(els)}개')
        el = els[0]
        legA = next(f for f in el['faces'] if f['nid'] == 'legA')
        legB = next(f for f in el['faces'] if f['nid'] == 'legB')
        check('①-3 엘보 색 = 배관 색(보라)', el['color'] == PURPLE, str(el['color']))
        cols = page.evaluate('(id) => window.__meshCols(id)', el['id'])
        check('①-4 엘보 메시 재질도 보라(도장)', any(c.startswith(PURPLE) for c in cols), str(cols[:3]))
        check('①-5 입구가 배관 끝에 0mm', dist(legA['tip'], pipe_end) < 0.001,
              f"{round(dist(legA['tip'], pipe_end) * 1000, 2)}mm")
        shot('01-elbow-90')

        tap({'x': el['faces'][1]['tip']['x'], 'y': el['faces'][1]['tip']['y'], 'z': el['faces'][1]['tip']['z']},
            keep_props=True)
        ok_sel = ensure_props(el)
        check('①-6b 회전할 엘보를 3D에서 골랐음', ok_sel, page.evaluate('() => JSON.stringify(window.__app.selection || null)'))
        rot = page.query_selector('[data-act="rot3"][data-k="yaw"][data-d="45"]')
        if rot is None:                                # 엘보가 안 골라졌으면 몸통을 눌러 고른다
            mid = unit({'x': legA['tip']['x'] + legB['tip']['x'] - el['faces'][0]['tip']['x'],
                        'y': legA['tip']['y'] + legB['tip']['y'] - el['faces'][0]['tip']['y'],
                        'z': legA['tip']['z'] + legB['tip']['z'] - el['faces'][0]['tip']['z']})
            tap(mid, keep_props=True)
        rotate_sel('yaw', 45)
        g = geo()
        el = elbows(g)[0]
        legB2 = next(f for f in el['faces'] if f['nid'] == 'legB')
        check('①-6 회전 뒤 커서가 새 출구 면에 섬', dist(g['cursor'], legB2['tip']) < 0.001,
              f"{round(dist(g['cursor'], legB2['tip']) * 1000, 2)}mm")
        check('①-7 진행 방향 = 회전된 출구 축',
              g['lastDir'] is not None and angle(g['lastDir'], legB2['axis']) < 1,
              f"{round(angle(g['lastDir'], legB2['axis']), 2) if g['lastDir'] else 'null'}°")
        shot('02-elbow-rot45')
        run_cmd('2000')
        g = geo()
        p2 = g['pipes'][1]
        check('①-8 `2000`이 새 출구에서 시작(0mm)', dist(p2['pts'][0], legB2['tip']) < 0.002,
              f"{round(dist(p2['pts'][0], legB2['tip']) * 1000, 2)}mm")
        seg_dir = unit({'x': p2['pts'][1]['x'] - p2['pts'][0]['x'],
                        'y': p2['pts'][1]['y'] - p2['pts'][0]['y'],
                        'z': p2['pts'][1]['z'] - p2['pts'][0]['z']})
        check('①-9 배관이 회전된 출구 방향으로 직진', angle(seg_dir, legB2['axis']) < 1,
              f"{round(angle(seg_dir, legB2['axis']), 2)}°")
        check('①-10 길이가 2000mm', abs(p2['len'] - 2.0) < 0.01, f"{p2['len']}m")
        check('①-11 이은 배관도 보라', p2['color'] == PURPLE, str(p2['color']))
        check('①-12 엘보가 더 붙지 않음', len(elbows(g)) == 1, f"{len(elbows(g))}개")
        shot('03-after-2000', top=True)

        # ── 시나리오 ②: 수평 보라 배관 끝 + 패드 `45°`·`←` + 45° 엘보 → `1000` ──────
        print('\n② 수평 보라 배관 + 패드 45°·← + 45° 엘보(팔레트) → `1000`')
        fresh()
        reset(0.4)
        run_cmd('50a 앞 1000')                        # 화면 안쪽(−Z)으로 1m
        g = geo()
        pipe_end = g['pipes'][0]['pts'][-1]
        color_purple({'x': pipe_end['x'], 'y': pipe_end['y'], 'z': pipe_end['z'] + 0.45})
        g = geo()
        check('②-1 배관이 보라로 칠해짐', g['pipes'][0]['color'] == PURPLE, g['pipes'][0]['color'])
        tap(pipe_end)
        pad('#pad45')                                  # 45° 켜기
        pad('#dirPad .pad-btn[data-dir="x:-1"]')       # ←
        g = geo()
        check('②-2 패드에 45°·←가 잡힘', g['diag45'] and g['pending'] is not None
              and g['pending'].get('op') == 'diag', json.dumps(g['pending'], ensure_ascii=False))
        shot('04-pad-45-left')
        add_from_palette('elbow45')
        g = geo()
        els = elbows(g)
        check('②-3 45° 엘보가 붙음', len(els) == 1 and els[0]['type'] == 'elbow45',
              str([e['type'] for e in els]))
        el = els[0]
        legA = next(f for f in el['faces'] if f['nid'] == 'legA')
        legB = next(f for f in el['faces'] if f['nid'] == 'legB')
        check('②-4 입구가 배관 끝에 0mm', dist(legA['tip'], pipe_end) < 0.001,
              f"{round(dist(legA['tip'], pipe_end) * 1000, 2)}mm")
        check('②-5 꺾임이 45°(다리 사이 135°)', abs(angle(legA['axis'], legB['axis']) - 135) < 1.5,
              f"{round(angle(legA['axis'], legB['axis']), 2)}°")
        check('②-6 위로 들리지 않음 (출구 y = 0)', abs(legB['axis']['y']) < 0.02, str(legB['axis']))
        check('②-7 수평으로 고른 쪽(왼쪽)으로 꺾임', legB['axis']['z'] > 0.5 or legB['axis']['x'] < -0.5,
              str(legB['axis']))
        check('②-8 엘보 색 = 보라', el['color'] == PURPLE, str(el['color']))
        shot('05-elbow45-horizontal', top=True)
        run_cmd('1000')
        g = geo()
        p2 = g['pipes'][1]
        check('②-9 `1000`이 45° 엘보 출구에서 시작(0mm)', dist(p2['pts'][0], legB['tip']) < 0.002,
              f"{round(dist(p2['pts'][0], legB['tip']) * 1000, 2)}mm")
        seg_dir = unit({'x': p2['pts'][1]['x'] - p2['pts'][0]['x'],
                        'y': p2['pts'][1]['y'] - p2['pts'][0]['y'],
                        'z': p2['pts'][1]['z'] - p2['pts'][0]['z']})
        check('②-10 이은 배관이 엘보 출구 방향으로 직진', angle(seg_dir, legB['axis']) < 1,
              f"{round(angle(seg_dir, legB['axis']), 2)}°")
        check('②-11 이은 배관이 보라', p2['color'] == PURPLE, str(p2['color']))
        check('②-12 45° 엘보가 더 붙지 않음', len(elbows(g)) == 1, f"{len(elbows(g))}개")
        shot('06-elbow45-after-1000', top=True)

        # ── 시나리오 ③: 회전한 엘보 출구에 45° 엘보 → `2000` (추가 엘보 없이 직진) ──
        print('\n③ 90° 엘보 ↻45° → 45° 엘보 → `2000` / 수직→45°→수평(합계 90°) → `2000`')
        fresh()
        reset(0.4)
        run_cmd('50a 위 1000')
        g = geo()
        pipe_end = g['pipes'][0]['pts'][-1]
        color_purple({'x': pipe_end['x'], 'y': pipe_end['y'] - 0.45, 'z': pipe_end['z']})
        tap(pipe_end)
        add_from_palette('elbow')
        g = geo()
        el = elbows(g)[0]
        mid90 = legs_mid(el)
        tap(mid90, keep_props=True)
        ok_sel = ensure_props(el)
        check('③-0 회전할 엘보를 3D에서 골랐음', ok_sel, page.evaluate('() => JSON.stringify(window.__app.selection || null)'))
        rotate_sel('yaw', 45)
        g = geo()
        el = elbows(g)[0]
        legB = next(f for f in el['faces'] if f['nid'] == 'legB')
        check('③-1 90° 엘보 회전 뒤 커서가 새 출구', dist(g['cursor'], legB['tip']) < 0.001,
              f"{round(dist(g['cursor'], legB['tip']) * 1000, 2)}mm")
        pad('#pad45')
        pad('#dirPad .pad-btn[data-dir="y:1"]')
        add_from_palette('elbow45')
        g = geo()
        els = elbows(g)
        check('③-2 엘보 2개(90° + 45°)', len(els) == 2, str([e['type'] for e in els]))
        e45 = [e for e in els if e['type'] == 'elbow45'][0]
        a45 = next(f for f in e45['faces'] if f['nid'] == 'legA')
        b45 = next(f for f in e45['faces'] if f['nid'] == 'legB')
        check('③-3 45° 엘보 입구가 90° 엘보 출구에 0mm', dist(a45['tip'], legB['tip']) < 0.002,
              f"{round(dist(a45['tip'], legB['tip']) * 1000, 2)}mm")
        check('③-4 45° 엘보가 45°만 더 꺾음', abs(angle(a45['axis'], b45['axis']) - 135) < 1.5,
              f"{round(angle(a45['axis'], b45['axis']), 2)}°")
        shot('07-elbow90-plus-45')
        run_cmd('2000')
        g = geo()
        p2 = g['pipes'][1]
        check('③-5 `2000`이 45° 엘보 출구에서 시작(0mm)', dist(p2['pts'][0], b45['tip']) < 0.002,
              f"{round(dist(p2['pts'][0], b45['tip']) * 1000, 2)}mm")
        seg_dir = unit({'x': p2['pts'][1]['x'] - p2['pts'][0]['x'],
                        'y': p2['pts'][1]['y'] - p2['pts'][0]['y'],
                        'z': p2['pts'][1]['z'] - p2['pts'][0]['z']})
        check('③-6 출구 방향으로 곧장 직진', angle(seg_dir, b45['axis']) < 1,
              f"{round(angle(seg_dir, b45['axis']), 2)}°")
        check('③-7 엘보가 더 붙지 않음(그대로 2개)', len(elbows(g)) == 2, f"{len(elbows(g))}개")
        check('③-8 길이가 2000mm', abs(p2['len'] - 2.0) < 0.01, f"{p2['len']}m")
        shot('08-rot-then-45-after-2000')

        # ③-b 사용자 캡처 `34601` 그대로 — 수직 → 45° 엘보(↑) → 45° 엘보(↓) → 수평
        print('    ③-b 수직 → 45° 엘보(45°↑) → 45° 엘보(45°↓) → 합계 90° 수평 → `2000`')
        fresh()
        reset(0.4)
        run_cmd('50a 위 1000')
        g = geo()
        color_purple({'x': 0, 'y': 0.95, 'z': 0})
        tap(g['pipes'][0]['pts'][-1])
        pad('#pad45')
        pad('#dirPad .pad-btn[data-dir="y:1"]')
        add_from_palette('elbow45')
        g = geo()
        e1 = elbows(g)[0]
        b1 = next(f for f in e1['faces'] if f['nid'] == 'legB')
        pad('#pad45')
        pad('#dirPad .pad-btn[data-dir="y:-1"]')
        add_from_palette('elbow45')
        g = geo()
        els = elbows(g)
        e2 = els[1]
        a2 = next(f for f in e2['faces'] if f['nid'] == 'legA')
        b2 = next(f for f in e2['faces'] if f['nid'] == 'legB')
        check('③-9 두 45° 엘보가 0mm로 이어짐', dist(a2['tip'], b1['tip']) < 0.002,
              f"{round(dist(a2['tip'], b1['tip']) * 1000, 2)}mm")
        check('③-10 합계 꺾임 90°(수직 → 수평)', abs(abs(b2['axis']['y']) - 0) < 0.02, str(b2['axis']))
        shot('08b-two-45', top=True)
        run_cmd('2000')
        g = geo()
        p2 = g['pipes'][1]
        check('③-11 `2000`이 그 출구에서 곧장(추가 엘보 없음)', len(elbows(g)) == 2
              and dist(p2['pts'][0], b2['tip']) < 0.002 and abs(p2['len'] - 2.0) < 0.01,
              f"엘보 {len(elbows(g))}개 · 시작 {round(dist(p2['pts'][0], b2['tip']) * 1000, 2)}mm · {p2['len']}m")
        shot('08c-two-45-after-2000')

        # ── 시나리오 ④: 명령창 `45도 엘보` — 회전한 엘보 출구에서 0mm 로 맞물림 ─────
        print('\n④ 명령창 `45도 엘보` — 앞 배관 끝 방향으로 입구 0mm')
        fresh()
        reset(0.4)
        run_cmd('50a 앞 1000')
        g = geo()
        pipe0 = g['pipes'][0]
        color_purple(pipe0['pts'][-1])
        tap(pipe0['pts'][-1])
        run_cmd('45도 엘보')
        g = geo()
        els = elbows(g)
        check('④-1 명령으로 45° 엘보가 붙음', len(els) == 1 and els[0]['type'] == 'elbow45',
              str([e['type'] for e in els]))
        el4 = els[0]
        a4 = next(f for f in el4['faces'] if f['nid'] == 'legA')
        b4 = next(f for f in el4['faces'] if f['nid'] == 'legB')
        check('④-2 입구가 배관 끝에 0mm', dist(a4['tip'], pipe0['pts'][-1]) < 0.001,
              f"{round(dist(a4['tip'], pipe0['pts'][-1]) * 1000, 2)}mm")
        flow = unit({k: pipe0['pts'][-1][k] - pipe0['pts'][0][k] for k in 'xyz'})
        check('④-3 입구 축이 배관 끝 방향과 마주 봄(180° 반대)', angle(a4['axis'], flow) > 179,
              f"{round(angle(a4['axis'], flow), 2)}°")
        check('④-4 엘보 색 = 보라', el4['color'] == PURPLE, str(el4['color']))
        shot('09-cmd-elbow45')

        # ── 회귀: 일반 그리기 꺾임(보라 배관 + `2000 오른쪽`)의 엘보도 보라 ─────────
        print('\n⑤ 회귀 — 일반 그리기 꺾임 엘보 색 이어받기 + 특수 밸브는 제 색')
        fresh()
        reset(0.4)
        run_cmd('50a 위 1000')
        g = geo()
        color_purple({'x': 0, 'y': 0.95, 'z': 0})
        tap(g['pipes'][0]['pts'][-1])
        run_cmd('2000 오른쪽')
        g = geo()
        els = elbows(g)
        check('⑤-1 꺾임 엘보가 1개 생김', len(els) == 1, f"{len(els)}개")
        check('⑤-2 꺾임 엘보도 보라', els and els[0]['color'] == PURPLE, str(els[0]['color'] if els else None))
        check('⑤-3 새 배관도 보라', g['pipes'][1]['color'] == PURPLE, str(g['pipes'][1]['color']))
        shot('10-corner-elbow-color')

        reset(0.4)
        run_cmd('50a 위 1000')
        g = geo()
        color_purple({'x': 0, 'y': 0.95, 'z': 0})
        tap(g['pipes'][0]['pts'][-1])
        add_from_palette('bfly')
        g = geo()
        bf = [e for e in g['equip'] if e['type'] == 'bfly'][0]
        check('⑤-4 파란 버터플라이는 제 색 유지', bf['color'].lower() == '#1f5fd0', str(bf['color']))
        reset(0.4)
        run_cmd('50a 위 1000')
        color_purple({'x': 0, 'y': 0.95, 'z': 0})
        tap(geo()['pipes'][0]['pts'][-1])
        add_from_palette('yvalve')
        g = geo()
        yv = [e for e in g['equip'] if e['type'] == 'yvalve'][0]
        check('⑤-5 빨간 Y 스트레이너는 제 색 유지', yv['color'].lower() == '#c0392b', str(yv['color']))

        print('\n콘솔 오류:', errs[:6] if errs else '없음')
        check('⑥ 콘솔 오류 0', not errs, '; '.join(errs[:3]))
        browser.close()
    httpd.shutdown()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n결과 {ok}/{len(results)} 통과')
    for name, o, d in results:
        if not o:
            print('  FAIL', name, d)
    return 0 if ok == len(results) else 1


def legs_mid(el):
    a = next(f for f in el['faces'] if f['nid'] == 'legA')['tip']
    b = next(f for f in el['faces'] if f['nid'] == 'legB')['tip']
    # 엘보 몸통 가운데 — 두 면 사이를 잇는 대각선의 중점 쪽
    return {'x': (a['x'] + b['x']) / 2 + (a['x'] - b['x']) * 0.35,
            'y': (a['y'] + b['y']) / 2 + (a['y'] - b['y']) * 0.35,
            'z': (a['z'] + b['z']) / 2 + (a['z'] - b['z']) * 0.35}


import sys
sys.exit(main())
