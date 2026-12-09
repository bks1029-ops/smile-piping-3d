#!/usr/bin/env python3
"""v1.0.23 (웹 v112) 검증 — 2D 45° 엘보 벽선 X자 꼬임·수염 (사용자 `34146`).

사용자 제보(2026-12-10 `34146`, 2D 우대각): 45° 엘보에서 양쪽/안쪽 벽선이 X자로 교차하고
끝이 수염처럼 삐져나옴.

검사(엘보마다, 보기마다):
 A. 벽선 자기 교차 0건 — 인접하지 않은 두 선분이 가운데에서 만나지 않는다
 B. 중심선 기준 부호 반전 0건 — 벽선이 중심선을 넘어 뒤집히지 않는다
 C. 역행 선분 0건 — 벽선이 중심선 진행과 반대로 가지 않는다
 D. 벽선 끝 ↔ 그 접합면에 붙은 직관 벽선 끝 틈 0.0mm
 E. 엘보마다 벽선 2개(바깥·안쪽)가 모두 그려진다
콘솔 오류 0 도 함께 본다.
장면: tools/_scene-v112.js(45° 5개 + 90° 1개) · tools/_scene-v111d.js(45° 하나)
"""
import functools
import http.server
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8882
ROOT = '/workspace/projects/smile-piping-3d'
VER = '112'
OUT = '/workspace/shots-v112'
os.makedirs(OUT, exist_ok=True)
results = []
SCENES = ('_scene-v112.js', '_scene-v111d.js')
VIEWS = ('iso-r', 'iso-l', 'top', 'front', 'side')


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


JS = r"""
([view]) => {
  const a = window.__app, dxf = a.__dxf, store = a.__store;
  const sheet = dxf.buildPlan(a.state, { view });
  const prims = sheet.prims;
  const ptsOf = (p) => p.k === 'p' ? p.pts : p.k === 'l' ? [p.a, p.b] : [];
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
  const pipes = prims.filter((p) => p.layer === 'PIPE').map(ptsOf).filter((q) => q.length >= 2);
  const centers = prims.filter((p) => p.layer === 'PIPE-CENTER').map(ptsOf).filter((q) => q.length >= 3);
  const res = [];
  (a.state.equipment || []).forEach((e) => {
    if (!e || (e.type !== 'elbow' && e.type !== 'elbow45')) return;
    let faces = [];
    try { faces = (store.equipConnectFaces(e) || []).filter((f) => f && f.tip); } catch (err) { faces = []; }
    if (faces.length < 2) return;
    const p0 = dxf.projectPoint(faces[0].tip, view), p1 = dxf.projectPoint(faces[1].tip, view);
    if (dist(p0, p1) < 0.004) return;                    // 두 다리가 화면에서 겹침 — 그릴 호가 없다
    const rw = store.boreOd(e.bore || e.bore1 || '100A') / 2;
    const at = (q, p) => Math.abs(dist(q, p) - rw) < Math.max(0.004, rw * 0.06);
    const walls = pipes.filter((q) => q.length >= 2
      && ((at(q[0], p0) && at(q[q.length - 1], p1)) || (at(q[0], p1) && at(q[q.length - 1], p0))));
    const cen = centers.find((q) => q.length >= 6
      && ((dist(q[0], p0) < 0.006 && dist(q[q.length - 1], p1) < 0.006)
        || (dist(q[0], p1) < 0.006 && dist(q[q.length - 1], p0) < 0.006)));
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
    const item = { id: e.id, type: e.type, nWalls: walls.length, walls: [] };
    walls.forEach((q) => {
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
      item.walls.push({ n: q.length, xs, flips, reverse, g0, g1 });
    });
    res.push(item);
  });
  return res;
}
"""


def run(page, scene, view, tag):
    page.evaluate(open(f'{ROOT}/tools/{scene}').read())
    els = page.evaluate(JS, [view])
    t = tag
    xs = sum(len(w['xs']) for e in els for w in e['walls'])
    check(f'A 벽선 자기 교차 0 {t}/{view}', xs == 0, f'엘보 {len(els)} · 자기교차 {xs}건')
    fl = sum(w['flips'] for e in els for w in e['walls'])
    check(f'B 중심선 부호 반전 0 {t}/{view}', fl == 0, f'반전 {fl}건')
    rv = sum(w['reverse'] for e in els for w in e['walls'])
    check(f'C 역행 선분 0 {t}/{view}', rv == 0, f'역행 {rv}건')
    gaps = [max([g for g in (w['g0'], w['g1']) if g is not None] or [0]) for e in els for w in e['walls']]
    worst = max(gaps or [0])
    check(f'D 직관 벽선과 끝점 틈 0.0mm {t}/{view}', worst <= 0.0015, f'최대 틈 {worst*1000:.1f}mm · 벽선 {len(gaps)}개')
    one = [e['id'] for e in els if e['nWalls'] < 2]
    check(f'E 엘보 벽선 바깥·안쪽 2개 {t}/{view}', not one, f'한쪽만 {one}')
    return els


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v={VER}', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate("async(v)=>{const a=window.__app;a.__store=await import('./js/store.js?v='+v);a.__dxf=await import('./js/dxf.js?v='+v);try{a.closeModal()}catch(e){};try{a.setTutorial(false)}catch(e){}}", VER)
        for scene, tag in (('_scene-v112.js', 'runs'), ('_scene-v111d.js', 'e45')):
            for view in VIEWS:
                run(page, scene, view, tag)
        check('F 콘솔 오류 0', not errs, str(errs[:3]))
        b.close()
    httpd.shutdown()
    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
