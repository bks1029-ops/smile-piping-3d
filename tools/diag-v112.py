#!/usr/bin/env python3
"""v112 진단 — 45° 엘보 벽선의 X자 꼬임·수염 재현/확인.

각 엘보마다 (사용자 `34146` 2D 우대각):
 A. 벽선 자기 교차(인접하지 않은 두 선분이 만남) — X자 루프
 B. 벽선 점의 중심선 기준 부호 반전 — 반전(cusp)
 C. 벽선 선분이 중심선 진행과 반대(역행)
 D. 수염 — 벽선 끝이 **그 접합면에 붙은 직관 벽선 끝**에서 떨어진 거리(mm)
사용: python3 tools/diag-v112.py [VERSION] [--shots]
"""
import functools
import http.server
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8872
ROOT = '/workspace/projects/smile-piping-3d'
args = [a for a in sys.argv[1:] if not a.startswith('--')]
VER = args[0] if args else '111'
OUT = '/workspace/shots-v112'
os.makedirs(OUT, exist_ok=True)
SHOTS = '--shots' in sys.argv


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


JS = r"""
([view]) => {
  const a = window.__app, dxf = a.__dxf, store = a.__store;
  const st = a.state;
  const P = (q) => dxf.projectPoint(q, view);
  const sheet = dxf.buildPlan(st, { view });
  const prims = sheet.prims;
  const ptsOf = (p) => {
    if (p.k === 'p') return p.pts;
    if (p.k === 'l') return [p.a, p.b];
    return [];
  };
  const dist = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]);
  const cross = (o, a1, b) => (a1[0] - o[0]) * (b[1] - o[1]) - (a1[1] - o[1]) * (b[0] - o[0]);
  const segX = (p1, p2, p3, p4) => {
    const d1 = cross(p3, p4, p1), d2 = cross(p3, p4, p2), d3 = cross(p1, p2, p3), d4 = cross(p1, p2, p4);
    const e = 1e-12;
    if (Math.abs(d1) < e || Math.abs(d2) < e || Math.abs(d3) < e || Math.abs(d4) < e) return false;
    return ((d1 > 0) !== (d2 > 0)) && ((d3 > 0) !== (d4 > 0));
  };
  const near = (poly, q) => {
    let best = null;
    for (let i = 1; i < poly.length; i += 1) {
      const a0 = poly[i - 1], b0 = poly[i];
      const dx = b0[0] - a0[0], dy = b0[1] - a0[1];
      const L2 = dx * dx + dy * dy;
      if (L2 < 1e-12) continue;
      let t = ((q[0] - a0[0]) * dx + (q[1] - a0[1]) * dy) / L2;
      t = Math.max(0, Math.min(1, t));
      const px = a0[0] + dx * t, py = a0[1] + dy * t;
      const d = Math.hypot(q[0] - px, q[1] - py);
      if (!best || d < best.d) best = { d, px, py, dx, dy };
    }
    return best;
  };
  const pipes = prims.filter((p) => p.layer === 'PIPE').map((p) => ptsOf(p)).filter((q) => q.length >= 2);
  const centers = prims.filter((p) => p.layer === 'PIPE-CENTER').map((p) => ptsOf(p)).filter((q) => q.length >= 3);
  const res = [];

  (st.equipment || []).forEach((e) => {
    if (!e || (e.type !== 'elbow' && e.type !== 'elbow45')) return;
    let faces = [];
    try { faces = (store.equipConnectFaces(e) || []).filter((f) => f && f.tip); } catch (err) { faces = []; }
    if (faces.length < 2) return;
    const p0 = P(faces[0].tip), p1 = P(faces[1].tip);
    if (dist(p0, p1) < 0.004) return;                      // 화면에서 두 다리가 겹침
    const rw = store.boreOd(e.bore || e.bore1 || '100A') / 2;
    // 이 엘보의 벽선 — 끝이 두 접합면 반폭 자리(±rw)에 있는 다점 폴리라인
    const at = (q, p) => Math.abs(dist(q, p) - rw) < Math.max(0.004, rw * 0.06);
    const walls = pipes.filter((q) => q.length >= 2
      && ((at(q[0], p0) && at(q[q.length - 1], p1)) || (at(q[0], p1) && at(q[q.length - 1], p0))));
    const cen = centers.find((q) => q.length >= 6
      && ((dist(q[0], p0) < 0.006 && dist(q[q.length - 1], p1) < 0.006)
        || (dist(q[0], p1) < 0.006 && dist(q[q.length - 1], p0) < 0.006)));
    // 접합면에 붙은 직관 벽선 끝 — 벽선이 맞물려야 하는 자리
    const jointWalls = (p) => {
      const out = [];
      pipes.forEach((q) => {
        if (q.length > 3) return;
        [q[0], q[q.length - 1]].forEach((r) => { if (dist(r, p) < rw * 2.0) out.push(r); });
      });
      return out;
    };
    const jw0 = jointWalls(p0), jw1 = jointWalls(p1);
    const gapTo = (q, list) => (list.length ? list.reduce((m, r) => Math.min(m, dist(q, r)), Infinity) : null);
    res.push({
      id: e.id, type: e.type, rw: +rw.toFixed(3), nWalls: walls.length,
      c: [+e.x.toFixed(2), +e.y.toFixed(2), +e.z.toFixed(2)], j0: [+p0[0].toFixed(3), +p0[1].toFixed(3)], j1: [+p1[0].toFixed(3), +p1[1].toFixed(3)],
      walls: walls.map((q) => {
        const xs = [];
        for (let i = 1; i < q.length; i += 1) {
          for (let j = i + 2; j < q.length; j += 1) {
            if (i === 1 && j === q.length - 1) continue;
            if (segX(q[i - 1], q[i], q[j - 1], q[j])) xs.push([i, j]);
          }
        }
        let flips = 0, reverse = 0, prev = 0;
        if (cen) {
          q.forEach((r) => {
            const nb = near(cen, r);
            if (!nb || nb.d < 1e-6) return;
            const s = Math.sign(nb.dx * (r[1] - nb.py) - nb.dy * (r[0] - nb.px));
            if (s) { if (prev && s !== prev) flips += 1; prev = s; }
          });
          for (let i = 1; i < q.length; i += 1) {
            const nb = near(cen, q[i]);
            if (!nb) continue;
            const dl = Math.hypot(q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1]);
            if (dl < 1e-6) continue;
            const cl = Math.hypot(nb.dx, nb.dy) || 1;
            const dot = ((q[i][0] - q[i - 1][0]) * nb.dx + (q[i][1] - q[i - 1][1]) * nb.dy) / (dl * cl);
            if (dot <= 0.02) reverse += 1;
          }
        }
        const g0 = gapTo(q[0], dist(q[0], p1) < dist(q[0], p0) ? jw1 : jw0);
        const g1 = gapTo(q[q.length - 1], dist(q[q.length - 1], p1) < dist(q[q.length - 1], p0) ? jw1 : jw0);
        const bx = q.reduce((m, r) => [Math.min(m[0], r[0]), Math.min(m[1], r[1]), Math.max(m[2], r[0]), Math.max(m[3], r[1])], [1e9, 1e9, -1e9, -1e9]);
        return { n: q.length, xs, flips, reverse, g0: g0 == null ? null : +g0.toFixed(4), g1: g1 == null ? null : +g1.toFixed(4), box: bx };
      }),
    });
  });
  return { view, res };
}
"""


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    bad = 0
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        errs = []
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v={VER}', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate("async(v)=>{const a=window.__app;a.__store=await import('./js/store.js?v='+v);a.__dxf=await import('./js/dxf.js?v='+v);try{a.closeModal()}catch(e){};try{a.setTutorial(false)}catch(e){}}", VER)
        page.evaluate(open(f'{ROOT}/tools/_scene-v112.js').read())
        for view in ('iso-r', 'iso-l', 'top', 'front', 'side'):
            r = page.evaluate(JS, [view])
            print(f"\n== {view}")
            for e in r['res']:
                if not e['walls']:
                    print(f"  {e['id']} {e['type']}: 벽선 없음(화면에서 눌림)")
                    continue
                for k, w in enumerate(e['walls']):
                    flags = []
                    if w['xs']:
                        flags.append(f"자기교차 {len(w['xs'])} {w['xs'][:3]}")
                    if w['flips']:
                        flags.append(f"부호반전 {w['flips']}")
                    if w['reverse']:
                        flags.append(f"역행 {w['reverse']}")
                    for nm, g in (('틈0', w['g0']), ('틈1', w['g1'])):
                        if g is not None and g > 0.0015:
                            flags.append(f"{nm} {g*1000:.1f}mm")
                    if e['nWalls'] < 2:
                        flags.append('벽선 1개뿐')
                    if flags:
                        bad += 1
                    print(f"  {e['id']} {e['type']:<7} {e['c']} j={e['j0']}->{e['j1']} w{k} n={w['n']:>2} rw={e['rw']} "
                          + ('⚠ ' + ' · '.join(flags) if flags else 'OK'))
                    if SHOTS and flags:
                        bx = w['box']
                        page.evaluate("([b])=>{const a=window.__app;a.setMode('plan',true);const t=a.twoD;t.setView(window.__dv);t.fit();"
                                      "const w=b[2]-b[0],h=b[3]-b[1];t.cam.cx=(b[0]+b[2])/2;t.cam.cy=(b[1]+b[3])/2;"
                                      "t.cam.scale=Math.min(600/Math.max(w,1e-3),460/Math.max(h,1e-3),30000);t.schedule();}", [bx])
                        page.wait_for_timeout(350)
                        page.screenshot(path=f"{OUT}/diag-{VER}-{view}-{e['id']}-w{k}.png")
                        page.evaluate("()=>{window.__app.setMode('3d',true);}")
            if SHOTS:
                page.evaluate("([v])=>{const a=window.__app;a.setMode('plan',true);window.__dv=v;a.twoD.setView(v);a.twoD.fit();}", [view])
                page.wait_for_timeout(400)
                page.evaluate("()=>{window.__app.twoD.fit();}")
                page.wait_for_timeout(250)
                page.screenshot(path=f'{OUT}/diag-{VER}-{view}.png')
                page.evaluate("()=>{window.__app.setMode('3d',true);}")
        print(f"\n문제 {bad}건 · 콘솔오류 {len(errs)} {errs[:2]}")
        b.close()
    httpd.shutdown()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
