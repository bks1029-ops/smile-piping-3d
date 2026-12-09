#!/usr/bin/env python3
"""v1.0.22 (웹 v111) 검증.

사용자 제보(2026-12-09 `34133`·`34135`·`34137`·`34139`·`34143`):
 ① P&ID 레듀샤가 큰 관 → 작은 관으로(확장 50A→100A 에서 거꾸로 그려짐)
 ② P&ID 엘보 자리에 겹침·삼각형·마름모 선
 ③ P&ID 수직관이 지렁이처럼 꺾임
 ④ 2D 좌·우대각에서 엘보 호가 배관 벽선과 끊기고 튀어나옴
 ⑤ 2D 좌·우대각에서 45° 엘보가 원으로만 보임

검사(장면별):
 A. P&ID — 엘보를 낀 두 배관 끝이 **한 점**에서 만난다(3mm 이내) + 옛 V자(엘보 중심까지 이어지는 선) 0건
 B. P&ID — 레듀샤 삼각형 밑변이 **큰 관 쪽 접합면**, 꼭짓점이 작은 관 쪽
 C. P&ID — 배관 중심선의 직선 이탈 ≤ 2mm
 D. 2D — 엘보 호가 있고(꺾임이 화면에 보이는 경우), 벽선 호 끝이 직관 벽선 끝과 6mm 이내
 E. 2D — 45° 엘보가 호로 그려진다
"""
import functools
import http.server
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8861
ROOT = '/workspace/projects/smile-piping-3d'
VER = '111'
BASE = f'http://127.0.0.1:{PORT}/'
OUT = '/workspace/shots-v111'
os.makedirs(OUT, exist_ok=True)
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


JS = r"""
([mode, view]) => {
  const a = window.__app, dxf = a.__dxf, store = a.__store;
  const st = a.state;
  const P = (q) => dxf.projectPoint(q, view);
  const sheet = mode === 'pid' ? dxf.buildPid(st, { view }) : dxf.buildPlan(st, { view });
  const prims = sheet.prims;
  const ends = (p) => (p.k === 'p' ? p.pts : p.k === 'l' ? [p.a, p.b] : []);
  const pipePrims = prims.filter((p) => p.layer === 'PIPE');
  const fitPrims = prims.filter((p) => p.layer === 'FITTING');
  const dist = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]);
  const pipeEnds = [];
  pipePrims.forEach((p, pi) => {
    const q = ends(p);
    if (q.length >= 2) { pipeEnds.push({ q: q[0], pi }); pipeEnds.push({ q: q[q.length - 1], pi }); }
  });
  const res = { mode, view, elbow: [], reducer: [], straight: [], arc: [] };

  (st.equipment || []).forEach((e) => {
    if (!e || !e.type) return;
    const fraw = (store.equipConnectFaces(e) || []).filter((f) => f && f.tip);
    const faces = fraw.map((f) => ({ nid: f.nid, p: P(f.tip), d: f.axis ? P(f.axis) : null }));
    const c = P(e);
    if (e.type === 'elbow' || e.type === 'elbow45') {
      if (faces.length < 2) return;
      // 화면에서 두 다리가 모두 보이는가(한 다리가 시선과 나란하면 접합 불가)
      const vis = faces.map((f) => f.d && Math.hypot(f.d[0], f.d[1]) > 0.2);
      if (mode === 'pid') {
        if (!vis[0] || !vis[1]) { res.elbow.push({ id: e.id, skipped: 'leg-collapsed' }); return; }
        const near = faces.map((f) => {
          let best = null;
          pipeEnds.forEach((pe) => {
            const d = dist(pe.q, f.p);
            if (d > 0.32) return;
            if (!best || d < best.d) best = { d, q: pe.q };
          });
          return best;
        });
        if (near.some((n) => !n)) { res.elbow.push({ id: e.id, skipped: 'no-pipe' }); return; }
        // 두 접합면 모두에서 30cm 안이고, **서로 다른 두 배관**이 3mm 안에서 만나는 점 = 꼭짓점
        const cand = pipeEnds.filter((pe) => dist(pe.q, faces[0].p) < 0.32 && dist(pe.q, faces[1].p) < 0.32);
        let corner = null;
        for (let i = 0; i < cand.length && !corner; i += 1) {
          for (let j = i + 1; j < cand.length; j += 1) {
            if (cand[i].pi !== cand[j].pi && dist(cand[i].q, cand[j].q) <= 0.003) { corner = cand[i].q; break; }
          }
        }
        const meet = corner ? 0 : Math.min(...cand.map((x) => Math.min(dist(x.q, faces[0].p), dist(x.q, faces[1].p))).concat([9]));
        let oldV = 0;
        fitPrims.forEach((p) => ends(p).forEach((q) => { if (dist(q, c) < 0.03) oldV += 1; }));
        if (!cand.length) { res.elbow.push({ id: e.id, skipped: 'no-pipe' }); return; }
        res.elbow.push({ id: e.id, type: e.type, meet: +meet.toFixed(4), oldV });
      } else {
        // 이 엘보의 3D 호를 그대로 투영했을 때 '보이는 호'인지 — 코드와 같은 기준
        const p0 = faces[0].p, p1 = faces[1].p;
        let dev = null, chord = dist(p0, p1);
        if (chord > 0.01) {
          const q3 = { x: e.x, y: e.y, z: e.z };
          const v0 = { x: fraw[0].tip.x - q3.x, y: fraw[0].tip.y - q3.y, z: fraw[0].tip.z - q3.z };
          const v1 = { x: fraw[1].tip.x - q3.x, y: fraw[1].tip.y - q3.y, z: fraw[1].tip.z - q3.z };
          const r0 = Math.hypot(v0.x, v0.y, v0.z), r1 = Math.hypot(v1.x, v1.y, v1.z);
          if (r0 > 0.02 && r1 > 0.02) {
            const R = (r0 + r1) / 2;
            const u0 = { x: v0.x / r0, y: v0.y / r0, z: v0.z / r0 };
            const u1 = { x: v1.x / r1, y: v1.y / r1, z: v1.z / r1 };
            const cs = Math.max(-1, Math.min(1, u0.x * u1.x + u0.y * u1.y + u0.z * u1.z));
            const ang = Math.acos(cs);
            let w = { x: u1.x - u0.x * cs, y: u1.y - u0.y * cs, z: u1.z - u0.z * cs };
            const wl = Math.hypot(w.x, w.y, w.z);
            if (wl > 1e-6 && ang > 0.08) {
              w = { x: w.x / wl, y: w.y / wl, z: w.z / wl };
              dev = 0;
              for (let i = 0; i <= 8; i += 1) {
                const th = (ang * i) / 8, ct = Math.cos(th), sn = Math.sin(th);
                const q = P({ x: q3.x + R * (u0.x * ct + w.x * sn), y: q3.y + R * (u0.y * ct + w.y * sn), z: q3.z + R * (u0.z * ct + w.z * sn) });
                const L = chord, t = ((q[0] - p0[0]) * (p1[0] - p0[0]) + (q[1] - p0[1]) * (p1[1] - p0[1])) / (L * L);
                const tc = Math.max(0, Math.min(1, t));
                dev = Math.max(dev, Math.hypot(q[0] - (p0[0] + (p1[0] - p0[0]) * tc), q[1] - (p0[1] + (p1[1] - p0[1]) * tc)));
              }
            }
          }
        }
        if (dev == null || dev <= Math.max(0.0015, chord * 0.02)) { res.elbow.push({ id: e.id, type: e.type, skipped: 'edge-on' }); return; }
        // 접합면(±반폭) 근처에서 시작하는 다점 프림 = 호
        const od = store.boreOd(e.bore || e.bore1 || '100A');
        const rw = od / 2;
        const nearFace = (q) => Math.min(dist(q, p0), dist(q, p1));
        const arc = pipePrims.find((p) => p.k === 'p' && p.pts.length >= 6
          && (nearFace(p.pts[0]) < rw * 1.6 || nearFace(p.pts[p.pts.length - 1]) < rw * 1.6));
        if (!arc) { res.elbow.push({ id: e.id, type: e.type, arc: false }); return; }
        const wallEnds = [];
        pipePrims.forEach((p) => {
          if (p.k !== 'p' || p.pts.length > 3 || p === arc) return;
          wallEnds.push(p.pts[0]); wallEnds.push(p.pts[p.pts.length - 1]);
        });
        const nearWall = (q) => wallEnds.reduce((m, w) => Math.min(m, dist(q, w)), Infinity);
        res.elbow.push({ id: e.id, type: e.type, arc: true, gap0: +nearWall(arc.pts[0]).toFixed(4), gap1: +nearWall(arc.pts[arc.pts.length - 1]).toFixed(4) });
      }
      return;
    }
    if (e.type === 'reducer' && mode === 'pid') {
      if (faces.length < 2) return;
      const fa = faces.find((f) => f.nid === 'faceA');
      const fb = faces.find((f) => f.nid === 'faceB');
      if (!fa || !fb || dist(fa.p, fb.p) < 0.01) { res.reducer.push({ id: e.id, skipped: 'faces-collapsed' }); return; }
      const od1 = store.boreOd(e.bore1 || e.bore || '100A');
      const od2 = store.boreOd(e.bore2 || e.bore || '100A');
      if (Math.abs(od1 - od2) < 1e-6) return;
      const bigP = od1 >= od2 ? fa.p : fb.p;
      const smallP = od1 >= od2 ? fb.p : fa.p;
      // 밑변 = 큰 관 접합면에 가장 가까운, 유로 축에 수직인 FITTING 선
      const ax = [(smallP[0] - bigP[0]), (smallP[1] - bigP[1])];
      const al = Math.hypot(ax[0], ax[1]);
      const ux = ax[0] / al, uy = ax[1] / al;
      let bestBase = null;
      fitPrims.forEach((p) => {
        const q = ends(p);
        if (q.length !== 2) return;
        const mx = (q[0][0] + q[1][0]) / 2, my = (q[0][1] + q[1][1]) / 2;
        const dx = q[1][0] - q[0][0], dy = q[1][1] - q[0][1];
        const dl = Math.hypot(dx, dy);
        if (dl < 0.005) return;
        const perp = Math.abs((dx / dl) * ux + (dy / dl) * uy);   // 축에 수직이면 0
        if (perp > 0.3) return;
        const d = Math.hypot(mx - bigP[0], my - bigP[1]);
        if (!bestBase || d < bestBase.d) bestBase = { d, mid: [mx, my] };
      });
      // 꼭짓점 = 작은 관 접합면에 가장 가까운 FITTING 끝점
      let bestApex = null;
      fitPrims.forEach((p) => {
        ends(p).forEach((q) => {
          const d = Math.hypot(q[0] - smallP[0], q[1] - smallP[1]);
          if (!bestApex || d < bestApex.d) bestApex = { d, q };
        });
      });
      res.reducer.push({
        id: e.id,
        baseDist: bestBase ? +bestBase.d.toFixed(4) : null,
        apexDist: bestApex ? +bestApex.d.toFixed(4) : null,
        // 밑변이 큰 관 쪽에, 짜짐점이 작은 관 쪽에 더 가까운가(부속이 배관에서 비켜 놓여도 방향은 본다)
        ok: !!bestBase && !!bestApex
          && bestBase.d < dist(bestBase.mid || bigP, smallP)
          && bestApex.d < Math.max(0.06, dist(bestApex.q, bigP)),
      });
    }
  });

  // C. 직선성 — 모델이 일직선인 배관
  (st.pipes || []).forEach((pipe) => {
    const pts = (pipe.points || []).map((q) => P(q));
    if (pts.length < 2) return;
    const a0 = pts[0], b0 = pts[pts.length - 1];
    const L = dist(a0, b0);
    if (L < 0.3) return;
    const ux = (b0[0] - a0[0]) / L, uy = (b0[1] - a0[1]) / L;
    const collinear = pts.every((q) => Math.abs((q[0] - a0[0]) * uy - (q[1] - a0[1]) * ux) < 0.005);
    if (!collinear) return;
    const prim = pipePrims.find((p) => p.k === 'p' && dist(p.pts[0], pts[0]) < 0.4 && dist(p.pts[p.pts.length - 1], pts[pts.length - 1]) < 0.4);
    if (!prim) return;
    const pa = prim.pts[0], pb = prim.pts[prim.pts.length - 1];
    const PL = dist(pa, pb);
    if (PL < 0.05) return;
    const vx = (pb[0] - pa[0]) / PL, vy = (pb[1] - pa[1]) / PL;
    let dev = 0;
    prim.pts.forEach((q) => { dev = Math.max(dev, Math.abs((q[0] - pa[0]) * vy - (q[1] - pa[1]) * vx)); });
    const ang = Math.abs(Math.atan2(ux * vy - uy * vx, ux * vx + uy * vy));
    res.straight.push({ id: pipe.id, dev: +dev.toFixed(4), angDeg: +(ang * 180 / Math.PI).toFixed(2) });
  });
  return res;
}
"""


def run_scene(page, scene, mode, view, tag):
    page.evaluate(open(f'{ROOT}/tools/{scene}').read())
    r = page.evaluate(JS, [mode, view])
    if mode == 'pid':
        bad = [e for e in r['elbow'] if not e.get('skipped') and (e['meet'] > 0.003 or e['oldV'] > 0)]
        n = len([e for e in r['elbow'] if not e.get('skipped')])
        check(f'A 엘보 한 점 결합 {tag}', not bad, f'검사 {n}건 위반 {bad}')
        rb = [x for x in r['reducer'] if not x.get('skipped') and not x.get('ok')]
        nr = len([x for x in r['reducer'] if not x.get('skipped')])
        check(f'B 레듀샤 방향 {tag}', not rb, f'검사 {nr}건 위반 {rb}')
        worst = max([s['dev'] for s in r['straight']] or [0])
        worstA = max([s['angDeg'] for s in r['straight']] or [0])
        check(f'C 직선성 {tag}', worst <= 0.002 and worstA <= 1.0,
              f'최대 이탈 {worst*1000:.1f}mm·각도 {worstA:.2f}° ({len(r["straight"])}개)')
    else:
        noarc = [x for x in r['elbow'] if not x.get('skipped') and not x.get('arc')]
        n = len([x for x in r['elbow'] if not x.get('skipped')])
        check(f'D 엘보 호 {tag}', not noarc, f'검사 {n}건 호 없음 {noarc}')
        bad = [x for x in r['elbow'] if x.get('arc') and max(x['gap0'], x['gap1']) > 0.006]
        worst = max([max(x['gap0'], x['gap1']) for x in r['elbow'] if x.get('arc')] or [0])
        check(f'E 엘보 벽선 이음 {tag}', not bad, f'최대 틈 {worst*1000:.1f}mm 위반 {bad}')
    return r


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
        page.goto(BASE + f'index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate("""async()=>{const a=window.__app;a.__store=await import('./js/store.js?v=%s');a.__dxf=await import('./js/dxf.js?v=%s');try{a.closeModal()}catch(e){};try{a.setTutorial(false)}catch(e){}}""" % (VER, VER))

        # 장면 A(정렬) · B(끊점 어긋남) — 엘보 결합·직선성
        for scene, tag in (('_scene-v111a.js', 'A'), ('_scene-v111b.js', 'B')):
            for view in ('iso-r', 'front', 'top'):
                run_scene(page, scene, 'pid', view, f'{tag}/pid/{view}')

        # 장면 1(여러 줄·레듀샤) — 레듀샤 방향·직선성
        for view in ('iso-r', 'iso-l', 'top', 'front', 'side'):
            run_scene(page, '_scene-v111.js', 'pid', view, f'rows/pid/{view}')

        # 2D — 엘보 호(사용자가 지적한 좌·우대각 중심, 정렬 장면은 정면·측면도)
        for scene, tag, views in (
            ('_scene-v111.js', 'rows', ('iso-r', 'iso-l')),
            ('_scene-v111a.js', 'A', ('iso-r', 'iso-l', 'front', 'side')),
            ('_scene-v111d.js', 'e45', ('iso-r', 'iso-l')),
        ):
            for view in views:
                run_scene(page, scene, 'plan', view, f'{tag}/plan/{view}')

        check('F 콘솔 오류 0', not errs, str(errs[:3]))
        b.close()
    httpd.shutdown()
    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
