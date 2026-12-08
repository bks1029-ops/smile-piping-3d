#!/usr/bin/env python3
"""v107 검증 — 장비 발자국(2D 평면·P&ID)이 3D와 **같은 자세**(equipBasis)를 쓰는가.

사용자 제보(2026-12-08 `34001` 3D ↔ `33999` P&ID): 3D에서는 펌프 2대가 둘 다 같은 가로 방향
(+X 모터 · +Z 흡입)인데 P&ID에서는 왼쪽 펌프만 90° 세로로 그려졌다.
원인: dxf.js planBody/pidBodySym/isoRingPts 가 rotBasis(e.rot) 만 써서 spec.yaw·spec.dir 을 무시했다.

검사:
 ① planBasisOf 단위 — rot 0·90·-90·180, rot 90 + yaw -90(=0), rot 0 + yaw 90(=90), dir [0,0,1](=-90)
 ② 2D 평면·P&ID 의 장비 도형 = 3D equipBasis 의 X·Z 투영 (펌프·탱크·열교환기 × rot·yaw·dir 조합)
 ③ 펌프 2대(rot 0 / rot 90 + yaw -90)의 2D 평면·P&ID 프리미티브가 **평행 이동만 다르고 같은 도형**
 ④ 이징 5종(rot 0·90·90+(-90)·0+90·dir) 모두 3D basis 열과 2D 축이 일치
 ⑤ 화면 — 3D·2D 평면·P&ID 스크린샷(대조용)
 ⑥ 콘솔 오류 0
"""
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8837
ROOT = '/workspace/projects/smile-piping-3d'
LIVE = os.environ.get('EASYPIPE_LIVE') == '1'
BASE = 'https://bks1029-ops.github.io/smile-piping-3d/' if LIVE else f'http://127.0.0.1:{PORT}/'
VER = '107'
OUT = '/workspace/shots-v107-live-yaw' if LIVE else '/workspace/shots-v107'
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


BASIS_JS = r"""
() => {
  const a = window.__app;
  const dxf = a.__dxf;
  const store = a.__store;
  const ang = (b) => {
    const t = Math.atan2(-b.ax[1], b.ax[0]) * 180 / Math.PI;
    return Math.round(((t + 540) % 360) - 180);
  };
  const sameAngle = (a, b) => Math.abs(((a - b + 540) % 360) - 180) < 0.5;
  const cases = [
    { name: 'rot 0', spec: { type: 'pump', rot: 0 }, want: 0 },
    { name: 'rot 90', spec: { type: 'pump', rot: 90 }, want: 90 },
    { name: 'rot -90', spec: { type: 'pump', rot: -90 }, want: -90 },
    { name: 'rot 180', spec: { type: 'pump', rot: 180 }, want: 180 },
    { name: 'rot 90 + yaw -90', spec: { type: 'pump', rot: 90, yaw: -90 }, want: 0 },
    { name: 'rot 0 + yaw 90', spec: { type: 'pump', rot: 0, yaw: 90 }, want: 90 },
    { name: 'rot 0 + yaw 45', spec: { type: 'pump', rot: 0, yaw: 45 }, want: 45 },
    { name: 'dir [0,0,1]', spec: { type: 'pump', dir: [0, 0, 1] }, want: -90 },
    { name: 'dir [0,0,-1]', spec: { type: 'pump', dir: [0, 0, -1] }, want: 90 },
    { name: 'rot 0 + pitch 90 (눕힘)', spec: { type: 'pump', rot: 0, pitch: 90 }, want: 0 },
  ];
  const unit = cases.map((c) => {
    const b = dxf.planBasisOf(c.spec);
    const got = ang(b);
    // 3D basis 의 X·Z 투영과 같은 방향인가 (유로가 세로로 눕는 pitch 90° 은 X 투영이 0 — Z 로 판정)
    const M = store.equipBasis(c.spec);
    const proj = [M[0], M[6]];
    const valid = Math.hypot(proj[0], proj[1]) > 0.2;
    const dot = valid ? b.ax[0] * proj[0] + b.ax[1] * proj[1] : 1;
    return { name: c.name, want: c.want, got, dot: +dot.toFixed(3),
             ok: sameAngle(got, c.want) && dot > 0.9 };
  });

  // ② 장비 도형 = 3D basis 투영 — 발자국 네 모서리 좌표를 직접 계산해 비교
  const spec2eq = (spec, x, z) => {
    const e = store.makeEquipment(spec.type || 'pump',
      Object.assign({ x, y: 0, z, w: 1.15, h: 0.85, d: 0.6, name: 'T' }, spec));
    return e;
  };
  const combos = [
    { type: 'pump', rot: 0 }, { type: 'pump', rot: 90 }, { type: 'pump', rot: 90, yaw: -90 },
    { type: 'pump', yaw: 90 }, { type: 'pump', dir: [0, 0, 1] }, { type: 'pump', yaw: -35 },
    { type: 'rtank', w: 2.4, h: 1.8, d: 1.8, rot: 0 },
    { type: 'rtank', w: 2.4, h: 1.8, d: 1.8, yaw: 90 },
    { type: 'hx', w: 2.8, h: 0.8, d: 0.8, rot: 90, yaw: -30 },
  ];
  const geom = combos.map((c) => {
    const e = spec2eq(c, 0, 0);
    const b = dxf.planBasisOf(e);
    const M = store.equipBasis(e);
    const nx = (v) => { const l = Math.hypot(v[0], v[1]) || 1; return [v[0] / l, v[1] / l]; };
    const ax3 = nx([M[0], M[6]]), az3 = nx([M[2], M[8]]);
    const dAx = Math.hypot(b.ax[0] - ax3[0], b.ax[1] - ax3[1]);
    const dAz = Math.hypot(b.az[0] - az3[0], b.az[1] - az3[1]);
    return { name: c.type + ' ' + JSON.stringify(c), dAx: +dAx.toFixed(4), dAz: +dAz.toFixed(4),
             ok: dAx < 0.02 && dAz < 0.02 };
  });
  return { unit, geom };
}
"""

SCENE_JS = r"""
() => {
  const a = window.__app;
  const store = a.__store;
  const mk = (type, o) => store.makeEquipment(type, o);
  // 왼쪽 펌프 = rot 0 / 오른쪽 펌프 = rot 90 + yaw -90 (3D에서는 둘 다 +X 모터 · +Z 흡입)
  const A = mk('pump', { x: 0, y: 0, z: 0, w: 1.15, h: 0.85, d: 0.6, rot: 0, name: 'P-101' });
  const B = mk('pump', { x: 0, y: 0, z: -2.6, w: 1.15, h: 0.85, d: 0.6, rot: 90, yaw: -90, name: 'P-102' });
  a.state.equipment = [A, B];
  a.state.pipes = [];
  a.rebuild();
  // 흡입·토출 배관 — 노즐 끝에서 뽑아 3D·2D·P&ID 가 같은 자리에 그려지는지 함께 본다
  const nz = (e) => store.equipNozzles(e);
  [A, B].forEach((e, i) => {
    const inn = nz(e).find((n) => n.dir === 'in');
    const out = nz(e).find((n) => n.dir === 'out');
    if (inn) {
      a.state.pipes.push(store.makePipe({ bore: '80A', points: [
        { x: inn.tip.x, y: inn.tip.y, z: inn.tip.z },
        { x: inn.tip.x, y: inn.tip.y, z: inn.tip.z + 1.1 },
      ] }));
    }
    if (out) {
      a.state.pipes.push(store.makePipe({ bore: '65A', points: [
        { x: out.tip.x, y: out.tip.y, z: out.tip.z },
        { x: out.tip.x, y: out.tip.y + 1.0, z: out.tip.z },
        { x: out.tip.x + 1.4, y: out.tip.y + 1.0, z: out.tip.z },
      ] }));
    }
  });
  a.rebuild();
  return { eq: a.state.equipment.length, pipes: a.state.pipes.length, ids: [A.id, B.id] };
}
"""

PUMP_SAME_JS = r"""
() => {
  const a = window.__app;
  const dxf = a.__dxf;
  const store = a.__store;
  const A = a.state.equipment[0], B = a.state.equipment[1];
  // 두 펌프의 3D basis 가 같은가
  const M = store.equipBasis(A), N = store.equipBasis(B);
  let maxd = 0;
  for (let i = 0; i < 9; i += 1) maxd = Math.max(maxd, Math.abs(M[i] - N[i]));
  // 각 펌프 자기 중심 기준으로 도형을 옮겨 같은 집합인지 비교
  const sig = (prims, e) => {
    const r = Math.max(e.w, e.d) * 0.95;
    const near = (p) => Math.hypot(p[0] - e.x, p[1] - e.z) <= r + 0.05;
    const out = [];
    prims.forEach((p) => {
      if (p.layer !== 'EQUIP') return;
      const rel = (q) => [+(q[0] - e.x).toFixed(3), +(q[1] - e.z).toFixed(3)];
      if (p.k === 'l') { if (near(p.a) || near(p.b)) out.push('l' + JSON.stringify([rel(p.a), rel(p.b)])); }
      else if (p.k === 'p' || p.k === 'f') { if (p.pts.some(near)) out.push(p.k + ':' + JSON.stringify(p.pts.map(rel))); }
      else if (p.k === 'c') { if (near(p.c)) out.push('c' + JSON.stringify([rel(p.c), +p.r.toFixed(3)])); }
    });
    return out.sort();
  };
  const res = {};
  ['buildPlan', 'buildPid'].forEach((fn) => {
    const s = dxf[fn](a.state, { view: 'top', dimAll: false });
    const sa = sig(s.prims, A), sb = sig(s.prims, B);
    res[fn] = { n: sa.length, nb: sb.length, same: sa.join('|') === sb.join('|'),
                head: sa.slice(0, 2), headB: sb.slice(0, 2) };
  });
  return { basisDelta: +maxd.toFixed(4), plan: res.buildPlan, pid: res.buildPid,
           rotA: A.rot, yawA: A.yaw, rotB: B.rot, yawB: B.yaw };
}
"""


def main():
    os.makedirs(OUT, exist_ok=True)
    if not LIVE:
        os.chdir(ROOT)
        httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(f'{BASE}index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
            localStorage.setItem('smilePiping3D.mode', 'plan');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(700)
        page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
        }}""")

        basis = page.evaluate(BASIS_JS)
        bad = [u for u in basis['unit'] if not u['ok']]
        check('① planBasisOf — rot·yaw·dir 조합 각도', not bad,
              json.dumps(basis['unit'], ensure_ascii=False))
        badg = [g for g in basis['geom'] if not g['ok']]
        check('② 장비 발자국 축 = 3D equipBasis 의 X·Z 투영', not badg,
              json.dumps(basis['geom'], ensure_ascii=False))

        scene = page.evaluate(SCENE_JS)
        print('scene', scene)
        page.wait_for_timeout(500)
        same = page.evaluate(PUMP_SAME_JS)
        print('same', json.dumps(same, ensure_ascii=False)[:900])
        check('③ 펌프 2대(rot 0 / rot 90+yaw -90) 3D 자세 동일', same['basisDelta'] < 0.001,
              f"basis 차이 {same['basisDelta']}")
        check('③-2 2D 평면에서 두 펌프 도형 동일(평행 이동만)', same['plan']['same'] and same['plan']['n'] > 3,
              f"plan {same['plan']}")
        check('③-3 P&ID에서 두 펌프 도형 동일(평행 이동만)', same['pid']['same'] and same['pid']['n'] > 3,
              f"pid {same['pid']}")

        # ⑤ 화면 — 2D· P&ID 는 같은 배율로, 3D 는 두 펌프가 한눈에 들어오는 자세로
        def shot2d(name, mode, cam):
            info = page.evaluate("""async ([m, c]) => {
              const a = window.__app;
              a.setMode(m, true); a.toast('', { timeout: 1 });
              a.twoD.setView('top');
              await new Promise((r) => setTimeout(r, 320));
              a.twoD.cam.scale = c.scale; a.twoD.cam.cx = c.cx; a.twoD.cam.cy = c.cy;
              a.twoD.schedule();
              await new Promise((r) => setTimeout(r, 260));
              a.twoD.cam.scale = c.scale; a.twoD.cam.cx = c.cx; a.twoD.cam.cy = c.cy;
              a.twoD.schedule();
              return { mode: a.mode, key: a.twoD.camKey, cam: { ...a.twoD.cam } };
            }""", [mode, cam])
            page.wait_for_timeout(500)
            page.screenshot(path=f'{OUT}/{name}.png')
            return info

        page.evaluate("""() => { const a = window.__app; a.setMode('3d', true); a.toast('', { timeout: 1 }); }""")
        page.wait_for_timeout(500)
        cam3 = page.evaluate("""() => {
          const a = window.__app;
          a.camAnim = null;
          a.camera.position.set(0.2, 3.8, 6.8);
          a.controls.target.set(0, 0.5, -1.4);
          a.controls.update();
          return { p: a.camera.position.toArray(), t: a.controls.target.toArray() };
        }""")
        print('3d cam', cam3)
        page.wait_for_timeout(900)
        page.screenshot(path=f'{OUT}/01-3d.png')

        zcam = {'scale': 78, 'cx': 0.35, 'cy': -1.3}
        print('plan cam', shot2d('02-2d-plan', 'plan', zcam))
        print('pid cam', shot2d('03-pid', 'pid', zcam))
        fcam = {'scale': 62, 'cx': 0.35, 'cy': -1.3}
        print('plan fit', shot2d('04-2d-plan-fit', 'plan', fcam))
        print('pid fit', shot2d('05-pid-fit', 'pid', fcam))

        err = [e for e in errors if 'favicon' not in e]
        check('⑥ 콘솔 오류 0', not err, json.dumps(err[:4], ensure_ascii=False))
        browser.close()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    for n, o, d in results:
        if not o:
            print('FAILED:', n, '—', d)
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
