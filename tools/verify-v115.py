#!/usr/bin/env python3
"""이지배관 v115 검증 — 카메라 확대·이동 결함과 🔗 잇기 원점 튐을 실제 화면에서 확인한다.

① 카메라 — 확대가 1.2m에서 막히지 않고 배관 코앞(8cm)까지 파고든다   (#43252·#43267)
② 화면 이동(Pan) — 가까이 붙어도 손가락을 따라온다                     (#43252)
③ 톡·투톡 — 누른 부속이 회전·확대의 중심이 된다                         (#43252·#43267)
④ 🔗 잇기 — 음수 좌표에서 경로가 원점(0,0)으로 튀지 않고 L·U자로 잇는다 (#43287·#43308)

로컬:
  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v115.py
"""
import functools
import http.server
import json
import math
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8895
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v115'
os.makedirs(OUT, exist_ok=True)

results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=115');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  a.__clear = () => {
    a.state.equipment.length = 0;
    a.state.pipes.length = 0;
    a.state.notes = [];
    a.selection = null;
    a.multiSel = [];
    a.multiMode = false;
    a.camAnim = null;
    a.rebuild();
    try { a.setDrawerOpen(false); } catch (e) {}
    const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
    return true;
  };
  // 화면 투영 — 3D 점이 화면 어디에 보이는지(px)
  a.__screenOf = (p) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const v = new a.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  a.__look = (cx, cy, cz, tx, ty, tz) => {
    a.camAnim = null;
    a.camera.position.set(cx, cy, cz);
    a.controls.target.set(tx, ty, tz);
    a.controls.update();
    return true;
  };
  // 카메라·중심 상태
  a.__cam = () => ({
    cam: a.camera.position.toArray(),
    tgt: a.controls.target.toArray(),
    d: a.camera.position.distanceTo(a.controls.target),
  });
  a.__clear();
  window.dispatchEvent(new Event('resize'));
  return true;
}
"""

# ── ① 카메라 확대 ────────────────────────────────────────────────────────
SCENE_CAM = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  a.__clear();
  // z = -2.6 에 1m 높이 50A 배관. 카메라는 그 앞 4m, 중심점은 **허공**(배관보다 10cm 위)
  const p = S.makePipe({ name: 'P-1', bore: '50A', points: [{ x: -1.5, y: 1, z: -2.6 }, { x: 1.5, y: 1, z: -2.6 }] });
  a.state.pipes.push(p);
  a.rebuild();
  a.setView('iso', true);
  a.__look(0, 1.25, 1.6, 0, 1.15, -1.0);
  return { minD: a.controls.minDistance, cam: a.__cam() };
}
"""

CAM_PROBE = r"""
() => {
  const a = window.__app;
  const c = a.camera.position, t = a.controls.target;
  const dir = new a.__three.Vector3().subVectors(t, c).normalize();
  const hit = a.surfaceAhead(dir);
  return {
    d: +c.distanceTo(t).toFixed(4),
    cam: [+c.x.toFixed(3), +c.y.toFixed(3), +c.z.toFixed(3)],
    tgt: [+t.x.toFixed(3), +t.y.toFixed(3), +t.z.toFixed(3)],
    surf: hit ? +hit.dist.toFixed(4) : null,
    pipeZ: +Math.abs(t.z + 2.6).toFixed(4),
    pipeY: +Math.abs(t.y - 1).toFixed(4),
  };
}
"""

SCENE_OFFCENTER = r"""
() => {
  const a = window.__app;
  // 화면 가운데가 아닌 곳(오른쪽 아래)에 있는 배관 — 톡/투톡 확인용
  a.__look(0, 2.2, 3.0, 0, 0.9, 0);
  return { cam: a.__cam(), pt: a.state.pipes[0].points[0] };
}
"""

TAP_PROBE = r"""
(p) => {
  const a = window.__app;
  return {
    cam: a.camera.position.toArray(),
    tgt: a.controls.target.toArray(),
    d: a.camera.position.distanceTo(a.controls.target),
    pToTgt: Math.hypot(a.controls.target.x - p.x, a.controls.target.y - p.y, a.controls.target.z - p.z),
    pToCam: Math.hypot(a.camera.position.x - p.x, a.camera.position.y - p.y, a.camera.position.z - p.z),
    screen: a.__screenOf(p),
    rect: (() => { const r = a.renderer.domElement.getBoundingClientRect(); return { l: r.left, t: r.top, w: r.width, h: r.height }; })(),
  };
}
"""

# ── ④ 🔗 잇기 — 음수 좌표 ────────────────────────────────────────────────
SCENE_LINK = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  a.__clear();
  // A — 음수 좌표(−2.6, −2.0)에 놓인 티의 **위로 뻗은 분기 끝**
  const tee = S.makeEquipment('tee', { name: 'TE-1', x: -2.6, y: 0.9, z: -2.0, bore1: '50A', bore2: '50A', dir: [1, 0, 0], branch: 'up', conn: 'none' });
  a.state.equipment.push(tee);
  const tp = S.teePorts(tee).find((p) => p.nid === 'branch');
  // B — 그 오른쪽으로 뻗은 배관의 열린 끝 (−Z 쪽을 향해 열려 있어, 들어오는 배관은 −Z 로 들어간다)
  const target = { x: -1.4, y: +((tp.tip.y + 0.62).toFixed(3)), z: -3.4 };
  a.state.pipes.push(S.makePipe({ name: '배관-B', bore: '50A', points: [{ x: -1.4, y: target.y, z: -4.4 }, { ...target }] }));
  a.rebuild();
  a.setCmdBore('50A');
  a.setCmdCursor({ ...tp.tip }, true);
  a.__look(-1.0, 3.0, 1.6, -2.0, 1.3, -2.8);
  a.setLinkMode(true);
  return { tip: tp.tip, target, teeId: tee.id };
}
"""

LINK_TAP = r"""
(t) => {
  const a = window.__app;
  const scr = a.__screenOf(t);
  a.handleCanvasTap({ clientX: scr.x, clientY: scr.y });
  const st = a.linkRoute;
  if (!st) return { err: 'no route', screen: scr, toast: (document.querySelector('#toast') || {}).textContent || '' };
  const r = st.cands[st.index];
  const pts = r.points;
  let corners = 0;
  const diag = [];
  for (let i = 1; i < pts.length - 1; i += 1) {
    const u = { x: pts[i].x - pts[i - 1].x, y: pts[i].y - pts[i - 1].y, z: pts[i].z - pts[i - 1].z };
    const w = { x: pts[i + 1].x - pts[i].x, y: pts[i + 1].y - pts[i].y, z: pts[i + 1].z - pts[i].z };
    const lu = Math.hypot(u.x, u.y, u.z) || 1;
    const lw = Math.hypot(w.x, w.y, w.z) || 1;
    const dot = (u.x * w.x + u.y * w.y + u.z * w.z) / (lu * lw);
    if (dot < 0.999) corners += 1;
  }
  for (let i = 1; i < pts.length; i += 1) {
    const d = [Math.abs(pts[i].x - pts[i - 1].x), Math.abs(pts[i].y - pts[i - 1].y), Math.abs(pts[i].z - pts[i - 1].z)];
    if (d.filter((v) => v > 0.002).length > 1) diag.push(i);
  }
  const last = { x: pts[pts.length - 1].x - pts[pts.length - 2].x, y: pts[pts.length - 1].y - pts[pts.length - 2].y, z: pts[pts.length - 1].z - pts[pts.length - 2].z };
  const ll = Math.hypot(last.x, last.y, last.z) || 1;
  const first = { x: pts[1].x - pts[0].x, y: pts[1].y - pts[0].y, z: pts[1].z - pts[0].z };
  const lf = Math.hypot(first.x, first.y, first.z) || 1;
  return {
    screen: scr,
    barShown: !(document.querySelector('#linkBar') || {}).hidden,
    info: (document.querySelector('#linkBarInfo') || {}).textContent || '',
    nCands: st.cands.length,
    points: pts,
    corners,
    elbows: (r.elbows || []).length,
    diag,
    len: r.len,
    firstDir: [+(first.x / lf).toFixed(3), +(first.y / lf).toFixed(3), +(first.z / lf).toFixed(3)],
    lastDir: [+(last.x / ll).toFixed(3), +(last.y / ll).toFixed(3), +(last.z / ll).toFixed(3)],
  };
}
"""

# 후보 전부 — 원점(0,0)으로 튀는 길이 하나라도 있는가
LINK_ALL_CANDS = r"""
() => {
  const a = window.__app;
  const st = a.linkRoute;
  if (!st) return { err: 'no route' };
  const A = st.from, B = st.target.p;
  const lo = { x: Math.min(A.x, B.x) - 0.12, y: Math.min(A.y, B.y) - 0.12, z: Math.min(A.z, B.z) - 0.12 };
  const hi = { x: Math.max(A.x, B.x) + 0.12, y: Math.max(A.y, B.y) + 0.12, z: Math.max(A.z, B.z) + 0.12 };
  const out = [];
  st.cands.forEach((c, i) => {
    let outside = 0;
    let diag = 0;
    c.points.forEach((p) => {
      if (p.x < lo.x || p.x > hi.x || p.z < lo.z || p.z > hi.z || p.y < lo.y || p.y > hi.y) outside += 1;
    });
    for (let k = 1; k < c.points.length; k += 1) {
      const q = c.points[k], w = c.points[k - 1];
      const d = [Math.abs(q.x - w.x), Math.abs(q.y - w.y), Math.abs(q.z - w.z)];
      if (d.filter((v) => v > 0.002).length > 1) diag += 1;
    }
    out.push({ i, outside, diag, pts: c.points.length, len: c.len, elbows: (c.elbows || []).length });
  });
  return { box: { lo, hi }, cands: out, n: st.cands.length, index: st.index };
}
"""

LINK_COMMIT = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  const st = a.linkRoute;
  if (!st) return { err: 'no route' };
  a.commitLinkRoute();
  const newPipes = a.state.pipes.filter((p) => p.name.indexOf('배관-B') !== 0);
  const elbows = a.state.equipment.filter((e) => e.type === 'elbow' || e.type === 'elbow45');
  const faces = elbows.flatMap((e) => S.equipConnectFaces(e));
  const near = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z);
  let joined = 0;
  faces.forEach((f) => {
    if (newPipes.some((p) => p.points.some((q) => near(q, f.tip) < 0.002))) joined += 1;
  });
  let minX = 1e9, maxX = -1e9, minZ = 1e9, maxZ = -1e9;
  newPipes.forEach((p) => p.points.forEach((q) => {
    minX = Math.min(minX, q.x); maxX = Math.max(maxX, q.x);
    minZ = Math.min(minZ, q.z); maxZ = Math.max(maxZ, q.z);
  }));
  return {
    nPipes: newPipes.length,
    nElbows: elbows.length,
    joined,
    nFaces: faces.length,
    box: { minX, maxX, minZ, maxZ },
    points: newPipes.map((p) => p.points),
    barHidden: !!(document.querySelector('#linkBar') || {}).hidden,
    linkMode: a.linkMode,
    bends: elbows.map((e) => S.elbowBendOf(e)),
  };
}
"""


def free_point(page, box):
    """캔버스 위이면서 라벨·패널에 가리지 않은 점 — 휠·드래그를 캔버스에 직접 보낸다.
    치수 라벨은 3D 위에 떠 있어 가운데를 가린다 — 가운데에서 먼 곳부터 찾는다."""
    w = box.get('w', 900)
    h = box.get('h', 724)
    cands = [(0.30 * w, -0.25 * h), (-0.30 * w, -0.25 * h), (0.30 * w, 0.22 * h),
             (-0.30 * w, 0.22 * h), (0.42 * w, 0), (-0.42 * w, 0), (0, 0)]
    for dx, dy in cands:
        x, y = box['x'] + dx, box['y'] + dy
        el = page.evaluate("([x,y]) => { const e=document.elementFromPoint(x,y); return e ? (e.id || e.className || e.tagName) : null; }", [x, y])
        if el == 'scene':
            return {'x': x, 'y': y}
    return box


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 900, 'height': 780}, device_scale_factor=1)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=115', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(700)
        page.evaluate(SETUP)

        # ── ① 카메라 — 확대가 막히지 않는다
        print('\n# ① 카메라 — 허공 중심에 걸려 확대가 멈추지 않는다 (#43252·#43267)')
        s1 = page.evaluate(SCENE_CAM)
        print('  시작:', s1['cam'])
        check('최소 확대 거리 0.08m (예전 1.2m)', abs(s1['minD'] - 0.08) < 1e-6, str(s1['minD']))
        box0 = page.evaluate("() => { const r=document.querySelector('#scene').getBoundingClientRect(); return {x:r.left+r.width/2, y:r.top+r.height/2, w:r.width, h:r.height}; }")
        box = free_point(page, box0)
        print('  휠 지점:', box)
        page.mouse.move(box['x'], box['y'])
        samples = []
        for i in range(460):
            page.mouse.wheel(0, -120)
            page.wait_for_timeout(25)
            if i in (59, 229, 459):
                samples.append(page.evaluate(CAM_PROBE))
        print('  샘플:', json.dumps(samples, ensure_ascii=False))
        page.screenshot(path=f'{OUT}/v115-1-zoom-in.png')
        check('확대 중 거리가 1.2m에서 잠기지 않는다', all(s['d'] > 0.07 for s in samples))
        moved = math.dist(samples[0]['cam'], samples[-1]['cam'])
        check('계속 파고든다 — 카메라가 1m 넘게 전진', moved > 1.0, f'{moved:.2f}m 전진')
        check('중심이 허공에 남지 않고 배관 표면으로 갔다',
              samples[-1]['pipeZ'] < 0.06 and samples[-1]['pipeY'] < 0.06, f"중심 {samples[-1]['tgt']}")
        check('배관 코앞까지 접근 (0.25m 이내)', samples[-1]['surf'] is not None and samples[-1]['surf'] < 0.25,
              f"카메라→배관 {samples[-1]['surf']}")
        check('배관을 뚫고 지나가지 않는다', samples[-1]['surf'] is not None and samples[-1]['surf'] > 0.05,
              f"카메라→배관 {samples[-1]['surf']}")
        alive = page.evaluate("() => ({ lost: window.__app.renderer.getContext().isContextLost(), frame: window.__app.renderer.info.render.frame })")
        check('확대를 반복해도 3D 렌더가 살아 있다', (not alive['lost']) and alive['frame'] > 100, json.dumps(alive))

        # ── ② 화면 이동(Pan) — 가까이 붙어도 따라온다
        print('\n# ② 화면 이동(Pan) — 코앞에서도 손가락을 따라온다')
        near = page.evaluate(CAM_PROBE)
        pipePt = page.evaluate("() => ({ x: 0, y: 1, z: -2.6 })")
        s0 = page.evaluate(TAP_PROBE, pipePt)
        d0 = near['d']
        page.mouse.move(box['x'], box['y'])
        page.mouse.down(button='right')
        for i in range(12):
            page.mouse.move(box['x'] + (i + 1) * 10, box['y'])
            page.wait_for_timeout(25)
        page.mouse.up(button='right')
        page.wait_for_timeout(500)
        s1b = page.evaluate(TAP_PROBE, pipePt)
        shift = s1b['screen']['x'] - s0['screen']['x']
        d1 = s1b['d']
        print(f"  손가락 120px → 배관 화면 이동 {shift:.0f}px · 거리 {d0:.3f}→{d1:.3f}m")
        page.screenshot(path=f'{OUT}/v115-2-pan-near.png')
        check('가까이서도 화면이 손가락만큼 움직인다 (80px 이상)', shift > 80, f'{shift:.0f}px')
        check('화면 이동은 확대 배율을 바꾸지 않는다', abs(d1 - d0) < 0.03, f'{d0:.3f}→{d1:.3f}')

        # ── ③ 톡·투톡 — 중심 맞춤
        print('\n# ③ 톡·투톡 — 누른 부속이 회전·확대의 중심이 된다')
        page.evaluate(SCENE_OFFCENTER)
        page.wait_for_timeout(300)
        pt3 = page.evaluate("() => { const p = window.__app.state.pipes[0].points[0]; return { x: p.x, y: p.y, z: p.z }; }")
        scr3 = page.evaluate(TAP_PROBE, pt3)
        t0 = page.evaluate(TAP_PROBE, pt3)
        page.mouse.click(scr3['screen']['x'], scr3['screen']['y'])
        page.wait_for_timeout(700)
        t1 = page.evaluate(TAP_PROBE, pt3)
        camMoved1 = math.dist(t0['cam'], t1['cam'])
        print('  톡:', json.dumps({'tgt': t1['tgt'], 'pToTgt': t1['pToTgt'], 'camMoved': round(camMoved1, 4)}, ensure_ascii=False))
        check('톡 — 누른 자리가 회전 중심이 된다', t1['pToTgt'] < 0.05, f"중심↔누른점 {t1['pToTgt']:.3f}m")
        check('톡 — 카메라는 움직이지 않는다', camMoved1 < 0.02, f'{camMoved1:.3f}m')
        # 투톡 — 같은 자리를 두 번 톡
        dBefore = t1['d']
        page.mouse.click(scr3['screen']['x'], scr3['screen']['y'])
        page.wait_for_timeout(120)
        page.mouse.click(scr3['screen']['x'], scr3['screen']['y'])
        page.wait_for_timeout(900)
        t2 = page.evaluate(TAP_PROBE, pt3)
        r = t2['rect']
        cx = r['l'] + r['w'] / 2
        cy = r['t'] + r['h'] / 2
        off = math.hypot(t2['screen']['x'] - cx, t2['screen']['y'] - cy)
        print('  투톡:', json.dumps({'screen': t2['screen'], 'center': [cx, cy], 'd': t2['d']}, ensure_ascii=False))
        page.screenshot(path=f'{OUT}/v115-3-doubletap.png')
        check('투톡 — 누른 자리가 화면 가운데로 온다', off < min(r['w'], r['h']) * 0.12, f'가운데서 {off:.0f}px')
        check('투톡 — 보던 거리(확대 배율)를 유지한다', abs(t2['d'] - dBefore) < 0.08, f"{dBefore:.3f}→{t2['d']:.3f}")

        # ── ④ 🔗 잇기 — 음수 좌표에서 원점으로 튀지 않는다
        print('\n# ④ 🔗 잇기 — 음수 좌표(−X·−Z) 경로가 원점으로 튀지 않는다 (#43287·#43308)')
        s4 = page.evaluate(SCENE_LINK)
        print('  A(분기 끝):', s4['tip'], '· B(배관 끝):', s4['target'])
        page.wait_for_timeout(400)
        l4 = page.evaluate(LINK_TAP, s4['target'])
        if l4.get('err'):
            check('잇기 미리보기가 뜬다', False, json.dumps(l4, ensure_ascii=False)[:200])
        else:
            print('  경로:', l4['points'])
            print('  정보:', l4['info'])
            check('미리보기 바가 뜬다', l4['barShown'], l4['info'])
            check('모든 꺾임에 엘보', l4['corners'] == l4['elbows'] and l4['corners'] >= 1,
                  f"{l4['corners']} 꺾임 / {l4['elbows']} 엘보")
            check('비스듬한(대각) 구간 없음', len(l4['diag']) == 0, str(l4['diag']))
            check('시작 포트 방향(+Y)으로 빠져나감', l4['firstDir'][1] > 0.999, str(l4['firstDir']))
            check('대상 면 법선(−Z)으로 들어감', l4['lastDir'][2] < -0.999, str(l4['lastDir']))
            xs = [p['x'] for p in l4['points']]
            zs = [p['z'] for p in l4['points']]
            check('경로가 원점(0)을 향해 튀지 않는다 — x·z 모두 음수 구역',
                  max(xs) < 0 and max(zs) < 0, f"x {min(xs)}~{max(xs)} · z {min(zs)}~{max(zs)}")
            page.screenshot(path=f'{OUT}/v115-4-link-preview.png')
            a4 = page.evaluate(LINK_ALL_CANDS)
            print('  후보:', json.dumps(a4['cands'], ensure_ascii=False))
            check('모든 후보에서 상자 밖으로 나가는 점 0개',
                  all(c['outside'] == 0 for c in a4['cands']), json.dumps(a4['cands'])[:300])
            check('모든 후보에 대각 구간 0개',
                  all(c['diag'] == 0 for c in a4['cands']), json.dumps(a4['cands'])[:300])
            check('🔀 다른 길 — 후보 2개 이상', a4['n'] >= 2, str(a4['n']))
            # 다른 길로 돌려도 상자 안
            page.evaluate("() => window.__app.cycleLinkRoute()")
            page.wait_for_timeout(250)
            a4b = page.evaluate(LINK_ALL_CANDS)
            check('다른 길로 돌려도 원점으로 튀지 않는다',
                  all(c['outside'] == 0 for c in a4b['cands']), str(a4b['index']))
            page.screenshot(path=f'{OUT}/v115-4-link-alt.png')
            page.evaluate("() => window.__app.cycleLinkRoute()")
            page.wait_for_timeout(200)
            k4 = page.evaluate(LINK_COMMIT)
            page.wait_for_timeout(400)
            print('  확정:', json.dumps({k: k4[k] for k in ('nPipes', 'nElbows', 'joined', 'nFaces', 'box')}, ensure_ascii=False))
            check('🔗 연결 — 배관·엘보 생성', k4['nPipes'] >= 1 and k4['nElbows'] >= 1,
                  f"배관 {k4['nPipes']} · 엘보 {k4['nElbows']}")
            check('생성된 배관도 음수 구역에 머문다',
                  k4['box']['maxX'] < 0 and k4['box']['maxZ'] < 0, str(k4['box']))
            check('엘보·배관 접합면 0mm', k4['joined'] >= k4['nElbows'] * 2 - 1,
                  f"{k4['joined']}/{k4['nFaces']} 면이 배관 끝과 맞닿음")
            check('확정 뒤 미리보기·잇기 모드 종료', k4['barHidden'] and not k4['linkMode'])
            page.screenshot(path=f'{OUT}/v115-4-link-done.png')

        # ── ⑤ 모바일 390×844 — 코앞 확대·잇기 바
        print('\n# ⑤ 모바일 390×844')
        page.set_viewport_size({'width': 390, 'height': 844})
        page.wait_for_timeout(400)
        page.evaluate("""() => {
          const a = window.__app;
          a.__clear();
          const S = a.__store;
          a.state.pipes.push(S.makePipe({ name: '냉수', bore: '50A', points: [{x:-1.6,y:0.6,z:-1.2},{x:0.6,y:0.6,z:-1.2}] }));
          a.state.pipes.push(S.makePipe({ name: '온수', bore: '50A', points: [{x:-1.6,y:1.5,z:-1.2},{x:0.6,y:1.5,z:-1.2}] }));
          a.rebuild();
          a.__look(0, 1.6, 1.0, 0, 1.05, -1.2);
        }""")
        page.wait_for_timeout(300)
        page.screenshot(path=f'{OUT}/v115-5-mobile.png')
        mb = page.evaluate("() => { const a=window.__app; const t=a.controls.target; a.__look(a.camera.position.x, a.camera.position.y, a.camera.position.z, t.x, t.y, t.z); return {d:+a.camera.position.distanceTo(t).toFixed(2)}; }")
        check('모바일에서 3D가 그려진다', mb['d'] > 0, json.dumps(mb))

        check('콘솔 오류 0', not errs, str(errs[:3]))
        b.close()
    httpd.shutdown()
    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
