#!/usr/bin/env python3
"""v1.0.21 검증 — 2D 평면·정면 엘보 이음(관통·엇갈림).

사용자 캡처(`34116`·`34118`): 2D 평면/정면에서 직관이 엘보를 뚫고 지나가고 엘보 호가
배관 끝과 어긋나 보임.

검사
 ① 명령으로 그린 수평→수직 엘보 — 평면·정면에서 호 끝점 = 배관 벽 끝점 (6mm 이내)
 ② 배관 끝이 엘보 **속(코너)** 까지 들어가 있어도 도면에는 접합면에서 잘린다 (관통 0)
 ③ 바닥 가까이(EL 0.05)서 아래로 꺾인 엘보 — 정면에서도 호가 배관과 맞는다(q3.y 클램프 제거)
 ④ 엘보 내부(호 안쪽)를 지나는 배관 벽선이 없다
 ⑤ P&ID도 같다 — 관통 0 · 접합면에서 선이 끊긴다
 ⑥ 콘솔 오류 0 · 스크린샷
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8841
ROOT = '/workspace/projects/smile-piping-3d'
VER = sys.argv[1] if len(sys.argv) > 1 else '110'
OUT = f'/workspace/shots-v{VER}'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


BUILD = """
(kind) => {
  const a = window.__app;
  const store = a.__store;
  try { a.setMode('3d', true); } catch (e) {}
  a.clearSelection();
  a.clearAll({ silent: true });
  a.state.equipment = [];
  a.state.pipes = [];
  a.setFitAuto(false, true);
  a.setCmdBore('50A');
  const mk = (pts) => store.makePipe({ bore: '50A', points: pts.map(([x, y, z]) => ({ x, y, z })) });
  if (kind === 'cmd') {
    a.setCmdCursor({ x: 0, y: 1.5, z: 0 }, true);
    a.runCommandLine('50a 오른쪽 3000');
    a.runCommandLine('위로 3000');
  } else if (kind === 'overshoot') {
    // 엘보 출구 면(정확)에서 배관 끝을 엘보 **코너**까지 밀어넣은 경우
    const el = store.makeEquipment('elbow', {
      bore: '50A', x: 1.0, y: 1.5, z: 0, inDir: [-1, 0, 0], outDir: [0, 0, 1], name: 'EL-801 90° 엘보',
    });
    a.state.equipment.push(el);
    const faces = store.equipConnectFaces(el);
    const fA = faces.find((f) => f.nid === 'legA').tip;
    const fB = faces.find((f) => f.nid === 'legB').tip;
    // 들어오는 배관 — 끝을 엘보 코너(면 너머)까지 밀어넣는다
    a.state.pipes.push(mk([[fA.x - 2, fA.y, fA.z], [el.x, fA.y, el.z]]));
    // 나가는 배관 — 끝을 코너에서 시작(면 안쪽까지 파고듦)
    a.state.pipes.push(mk([[el.x, fB.y, el.z], [fB.x, fB.y, fB.z + 2]]));
  } else if (kind === 'floor') {
    // 바닥 가까이서 아래로 꺾이는 엘보 — q3.y 가 음수가 되는 자리
    const el = store.makeEquipment('elbow', {
      bore: '50A', x: 0.5, y: 0.3, z: 0, inDir: [1, 0, 0], outDir: [0, -1, 0], name: 'EL-802 90° 엘보',
    });
    a.state.equipment.push(el);
    const faces = store.equipConnectFaces(el);
    const fA = faces.find((f) => f.nid === 'legA').tip;
    const fB = faces.find((f) => f.nid === 'legB').tip;
    a.state.pipes.push(mk([[fA.x - 2, fA.y, fA.z], [fA.x, fA.y, fA.z]]));
    a.state.pipes.push(mk([[fB.x, fB.y, fB.z], [fB.x, Math.max(0, fB.y - 2), fB.z]]));
  }
  a.rebuild();
  a.toast('', { timeout: 1 });
  return { kind, pipes: a.state.pipes.length, eq: a.state.equipment.length };
}
"""

MEASURE = """
(view) => {
  const a = window.__app;
  const dxf = a.__dxf;
  const store = a.__store;
  const V = view === 'pid' ? 'top' : view;
  const build = view === 'pid' ? dxf.buildPid : dxf.buildPlan;
  const plan = build(a.state, { view: V, dimAll: false });
  const P = dxf.projectPoint;
  const pipes = plan.items.filter((it) => it.kind === 'pipe' && it.pts && it.pts.length >= 2);
  const segD = (q, s0, s1) => {
    const dx = s1[0] - s0[0], dy = s1[1] - s0[1];
    const L2 = dx * dx + dy * dy;
    let t = L2 > 1e-12 ? ((q[0] - s0[0]) * dx + (q[1] - s0[1]) * dy) / L2 : 0;
    t = Math.max(0, Math.min(1, t));
    return Math.hypot(q[0] - (s0[0] + dx * t), q[1] - (s0[1] + dy * t));
  };
  const out = [];
  a.state.equipment.filter((e) => e.type === 'elbow' || e.type === 'elbow45').forEach((e) => {
    const face = store.elbowDims(e.type, e.bore || '100A').face;
    const faces = (store.equipConnectFaces(e) || []).filter((f) => f.tip).map((f) => P(f.tip, V));
    // 각 접합면에 **그려진 배관의 끝점**이 닿는가
    const endsHit = faces.map((f) => {
      let m = Infinity;
      pipes.forEach((it) => { m = Math.min(m, Math.hypot(it.pts[0][0] - f[0], it.pts[0][1] - f[1]),
        Math.hypot(it.pts[it.pts.length - 1][0] - f[0], it.pts[it.pts.length - 1][1] - f[1])); });
      return +m.toFixed(4);
    });
    // 엘보 코너(두 다리 중심선 교점)에 가장 가까운 그려진 배관 점 — 관통이면 0 에 가깝다
    const corner = P(e, V);
    let near = Infinity;
    pipes.forEach((it) => {
      let len = 0;
      for (let i = 1; i < it.pts.length; i += 1) len += Math.hypot(it.pts[i][0] - it.pts[i - 1][0], it.pts[i][1] - it.pts[i - 1][1]);
      if (len < 0.02) return;                      // 라이저(이 보기에서 길이 0)는 무시
      for (let i = 1; i < it.pts.length; i += 1) {
        if (Math.hypot(it.pts[i][0] - it.pts[i - 1][0], it.pts[i][1] - it.pts[i - 1][1]) < 0.002) continue;
        near = Math.min(near, segD(corner, it.pts[i - 1], it.pts[i]));
      }
    });
    out.push({ face, faces: faces.map((f) => f.map((v) => +v.toFixed(3))), endsHit, nearCorner: +near.toFixed(4), prims: plan.prims.length,
      items: pipes.map((it) => it.pts.map((q) => q.map((v) => +v.toFixed(3)))), corner: corner.map((v) => +v.toFixed(3)) });
  });
  return out;
}
"""


def main():
    os.makedirs(OUT, exist_ok=True)
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(1000)
        page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
        }}""")

        # ① 명령 장면 — 평면 · 정면
        page.evaluate(BUILD, 'cmd')
        for view in ('top', 'front'):
            page.evaluate("(v) => { const a=window.__app; a.setMode('plan', true); a.twoD.setView(v); a.twoD.showDims = true; a.twoD.fit(); a.toast('', {timeout:1}); }", view)
            page.wait_for_timeout(600)
            page.screenshot(path=f'{OUT}/85-2d-{view}-cmd.png')
        m = page.evaluate(MEASURE, 'top')
        print('cmd top', json.dumps(m, ensure_ascii=False))
        check('① 평면 — 엘보 접합면에 배관 끝이 닿는다', all(x < 0.006 for x in m[0]['endsHit']), str(m[0]['endsHit']))
        check('④ 평면 — 배관이 엘보 코너(속)까지 파고들지 않는다',
              m[0]['nearCorner'] >= m[0]['face'] * 0.85, f"코너까지 {m[0]['nearCorner']} · face {m[0]['face']}")
        mf = page.evaluate(MEASURE, 'front')
        print('cmd front', json.dumps(mf, ensure_ascii=False))
        check('① 정면 — 엘보 접합면에 배관 선 끝이 닿는다', all(x < 0.006 for x in mf[0]['endsHit']), str(mf[0]['endsHit']))

        # ② 배관 끝이 엘보 속(코너)까지 들어간 장면
        page.evaluate(BUILD, 'overshoot')
        for view in ('top', 'front'):
            page.evaluate("(v) => { const a=window.__app; a.setMode('plan', true); a.twoD.setView(v); a.twoD.showDims = false; a.twoD.fit(); a.toast('', {timeout:1}); }", view)
            page.wait_for_timeout(600)
            page.screenshot(path=f'{OUT}/86-2d-{view}-overshoot.png')
        mo = page.evaluate(MEASURE, 'top')
        print('overshoot top', json.dumps(mo, ensure_ascii=False))
        check('② 배관 끝이 엘보 속까지 들어가도 도면은 접합면에서 자른다',
              all(x < 0.006 for x in mo[0]['endsHit']) and mo[0]['nearCorner'] >= mo[0]['face'] * 0.85,
              f"endsHit {mo[0]['endsHit']} · 코너까지 {mo[0]['nearCorner']} (face {mo[0]['face']})")

        # ③ 바닥 가까이 아래로 꺾인 엘보 — 정면
        page.evaluate(BUILD, 'floor')
        for view in ('top', 'front'):
            page.evaluate("(v) => { const a=window.__app; a.setMode('plan', true); a.twoD.setView(v); a.twoD.showDims = false; a.twoD.fit(); a.toast('', {timeout:1}); }", view)
            page.wait_for_timeout(600)
            page.screenshot(path=f'{OUT}/87-2d-{view}-floor.png')
        mfl = page.evaluate(MEASURE, 'front')
        print('floor front', json.dumps(mfl, ensure_ascii=False))
        check('③ 바닥 가까운 아래 꺾임 — 정면에서도 호가 배관과 맞는다',
              all(x < 0.03 for x in mfl[0]['endsHit']), str(mfl[0]['endsHit']))

        # ⑤ P&ID
        page.evaluate(BUILD, 'overshoot')
        mp = page.evaluate(MEASURE, 'pid')
        print('pid', json.dumps(mp, ensure_ascii=False))
        # v1.0.22 — P&ID는 단선이므로 배관이 엘보 접합면이 아니라 **두 중심선의 교차 꼭짓점**에서 만난다.
        #  (사용자 `34133`: 접합면·엘보 중심을 따로 그려 삼각형·마름모 선이 생기고 수직관이 꺾여 보였다.)
        #  → 배관 끝은 꼭짓점(면에서 face 만큼 바깥) 에서 멈추고, 그 너머(엘보 속)로 파고들지 않는다.
        check('⑤ P&ID — 관통 없음 · 두 배관이 꼭짓점에서 만난다(v1.0.22)',
              mp[0]['nearCorner'] <= 0.004 and max(mp[0]['endsHit']) <= mp[0]['face'] * 2.0,
              f"endsHit {mp[0]['endsHit']} · 코너까지 {mp[0]['nearCorner']} (face {mp[0]['face']})")
        page.evaluate("() => { const a=window.__app; a.setMode('pid', true); a.twoD.showDims=false; a.twoD.fit(); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(600)
        page.screenshot(path=f'{OUT}/88-pid-overshoot.png')

        check('⑥ 콘솔 오류 0', not errors, str(errors[:3]))
        browser.close()
    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} PASS")
    if bad:
        sys.exit(1)


if __name__ == '__main__':
    main()
