#!/usr/bin/env python3
"""v122 작업용 — 2D·P&ID 배관 끝이 **3D 로 멀리 있는 엘보 접합면**으로 끌려가는지 진단.

현재 규칙(dxf.js trimPipeEndsToFaces)을 그대로 재현해, 규칙이 발동하는데도
3D 거리가 35mm 를 넘는 (배관 끝 ↔ 엘보 접합면) 쌍을 찾는다 = 2D 에서 엉뚱하게 휘는 원인.

사용: python3 tools/_diag-v122-faces.py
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

PORT = 8893
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v122'
os.makedirs(OUT, exist_ok=True)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


BOOT = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=122');
  a.__dxf = await import('./js/dxf.js?v=122');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }

  const S = a.__store;
  const V = (x, y, z) => ({ x, y, z });
  a.__clear = () => {
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.focusView = null; a.pending = null;
  };
  a.__mkPipe = (bore, pts) => {
    const p = S.makePipe({ bore, points: pts.map((q) => ({ x: q.x, y: q.y, z: q.z })) });
    a.state.pipes.push(p); return p;
  };
  const nrm = (v) => { const l = Math.hypot(v.x, v.y, v.z) || 1; return V(v.x / l, v.y / l, v.z / l); };
  const addv = (p, v, s) => V(p.x + v.x * s, p.y + v.y * s, p.z + v.z * s);
  a.__bend = (bore, type, P, tIn, tOut) => {
    const t1 = nrm(tIn), t2 = nrm(tOut);
    const f = S.elbowDims(type, bore).face;
    const c = addv(P, t1, f);
    const e = S.makeEquipment(type, {
      bore, x: c.x, y: c.y, z: c.z,
      inDir: [-t1.x, -t1.y, -t1.z], outDir: [t2.x, t2.y, t2.z],
    });
    a.state.equipment.push(e);
    const faces = (S.equipConnectFaces(e) || []);
    const A = faces.find((q) => q.nid === 'legA') || faces[0];
    const B = faces.find((q) => q.nid === 'legB') || faces[1];
    return { e, A: A && A.tip, B: B && B.tip };
  };

  // ── 사용자 캡처(`34442`·`34444`·`34447`)와 같은 복합 배관 ──
  a.__scene = (kind) => {
    a.__clear();
    const X = V(1, 0, 0), Z = V(0, 0, 1), UP = V(0, 1, 0), DN = V(0, -1, 0);

    // ① 150A 헤더 — 왼쪽에서 와서 90° 엘보로 +Z 로 꺾인다 (EL 1.5)
    {
      const b = a.__bend('150A', 'elbow', V(0, 1.5, 0), X, Z);
      a.__mkPipe('150A', [V(-6, 1.5, 0), b.A]);
      a.__mkPipe('150A', [b.B, V(0, 1.5, 6)]);
    }
    // ② 헤더 위 게이트밸브 2개
    ['150A', '150A'].forEach((bore, i) => {
      const e = S.makeEquipment('valve', { bore, x: -2.2 - i * 1.6, y: 1.5, z: 0 });
      e.rot = 0;
      a.state.equipment.push(e);
    });
    // ③ 50A 수직 U자 점프 — 헤더 바로 옆에서 올라가 헤더 위를 넘고 반대쪽으로 내려간다
    //    아래 두 끝은 **맨 끝(자유 끝)** 이고, 2D 평면에서는 헤더 엘보 접합면과 겹쳐 보인다.
    if (kind === 'u') {
      const x0 = 0.06, z0 = -0.34;       // 헤더 엘보 접합면 바로 옆
      const x1 = x0 + 1.4, z1 = z0 + 1.4;
      const yBot = 0.9, yTop = 1.62;
      const b1 = a.__bend('50A', 'elbow', V(x0, yTop, z0), UP, X);
      const b2 = a.__bend('50A', 'elbow', V(x1, yTop, z1), X, DN);
      a.__mkPipe('50A', [V(x0, yBot, z0), b1.A]);
      a.__mkPipe('50A', [b1.B, b2.A]);
      a.__mkPipe('50A', [b2.B, V(x1, yBot, z1)]);
      // 밸브 뒤쪽으로 이어지는 50A 배관 — 엘보 하나로 위로 꺾인다
      const b3 = a.__bend('50A', 'elbow', V(-2.2, 1.5, 1.6), Z, UP);
      a.__mkPipe('50A', [V(-2.2, 1.5, 0.6), b3.A]);
      a.__mkPipe('50A', [b3.B, V(-2.2, 2.4, 1.6)]);
    }
    // ④ 같은 자리(평면)에서 높이만 다른 50A 가지관 여러 개 — 2D 에서 겹치는 배관
    for (let i = 0; i < 3; i += 1) {
      const y = 0.35 + i * 0.12;
      const b = a.__bend('50A', 'elbow', V(2.4 + i * 0.02, y, 2.4), X, UP);
      a.__mkPipe('50A', [V(0.9, y, 2.4), b.A]);
      a.__mkPipe('50A', [b.B, V(2.4 + i * 0.02, y + 0.9, 2.4)]);
    }
    // ⑤ 위층 수평 배관 — 끝이 **평면에서는** 헤더 엘보 접합면 바로 옆, 높이는 0.9m 위.
    //    (현장의 다단 배관: 2D 평면에서 겹쳐 보이는 서로 다른 높이의 배관)
    a.__mkPipe('50A', [V(-3.2, 2.4, 0.02), V(-0.15, 2.4, 0.02)]);
    // ⑥ 밸브 뒤쪽에서 위로 올라가는 50A — 끝이 아래층 엘보 접합면 2D 근처
    a.__mkPipe('50A', [V(-3.6, 1.9, 0.0), V(-0.10, 1.9, 0.0)]);
    a.rebuild();
    return a.state.equipment.length + '장비 / ' + a.state.pipes.length + '배관';
  };
  return true;
}
"""

# 현재 규칙 재현 + 3D 거리 측정
DIAG = r"""
([view]) => {
  const a = window.__app, S = a.__store, dxf = a.__dxf;
  const P = (q) => dxf.projectPoint(q, view);
  const faces = [];       // { tip3, axis3, p2, a2, e }
  const proxies = [];     // 엘보가 아닌 부속 접합면 (막는 자리)
  const spans = [];
  (a.state.equipment || []).forEach((e) => {
    if (!e) return;
    const isEl = (e.type === 'elbow' || e.type === 'elbow45');
    let fl = [];
    try { fl = (isEl ? S.equipConnectFaces(e) : S.equipConnectFaces(e)) || []; } catch (err) { fl = []; }
    const ps = [];
    fl.forEach((f) => {
      if (!f || !f.tip) return;
      const p2 = P(f.tip);
      ps.push(p2);
      if (!f.axis) return;
      const a2 = P(f.axis);
      const al = Math.hypot(a2[0], a2[1]);
      if (al < 0.2) return;
      if (isEl) faces.push({ tip: f.tip, ax: f.axis, p2, a2: [a2[0] / al, a2[1] / al], e });
      else proxies.push({ tip: f.tip, p2 });
    });
    for (let i = 0; i < ps.length; i += 1) for (let j = i + 1; j < ps.length; j += 1) {
      if (Math.hypot(ps[i][0] - ps[j][0], ps[i][1] - ps[j][1]) > 0.004) spans.push([ps[i], ps[j]]);
    }
  });
  const segDist2D = (p, s0, s1) => {
    const dx = s1[0] - s0[0], dy = s1[1] - s0[1];
    const L2 = dx * dx + dy * dy;
    let t = L2 > 1e-12 ? ((p[0] - s0[0]) * dx + (p[1] - s0[1]) * dy) / L2 : 0;
    t = Math.max(0, Math.min(1, t));
    return Math.hypot(p[0] - (s0[0] + dx * t), p[1] - (s0[1] + dy * t));
  };
  const hits = [];
  (a.state.pipes || []).forEach((pipe) => {
    const p3 = pipe.points || [];
    if (p3.length < 2) return;
    const pts = p3.map(P);
    [[0, 1], [pts.length - 1, pts.length - 2]].forEach(([i, j]) => {
      const q = pts[i], r = pts[j];
      if (!q || !r) return;
      const dx = q[0] - r[0], dy = q[1] - r[1];
      const L = Math.hypot(dx, dy);
      if (L < 0.02) return;
      const ux = dx / L, uy = dy / L;
      if (spans.some((sp) => segDist2D(q, sp[0], sp[1]) < 0.012)) return;
      let best = null, onFace = false;
      faces.forEach((f) => {
        const fx = f.p2[0] - q[0], fy = f.p2[1] - q[1];
        const d = Math.hypot(fx, fy);
        if (d < 0.002) { onFace = true; return; }
        if (d > 0.15) return;
        const along = fx * ux + fy * uy;
        const lat = Math.abs(fx * uy - fy * ux);
        if (lat > 0.05) return;
        if (Math.abs(ux * f.a2[0] + uy * f.a2[1]) < 0.85) return;
        const ul = [fx / d, fy / d];
        const blocked = proxies.some((b) => {
          const bx = b.p2[0] - q[0], by = b.p2[1] - q[1];
          const bd = Math.hypot(bx, by);
          if (bd < 0.003 || bd >= d - 0.003) return false;
          return (bx * ul[0] + by * ul[1]) / bd > 0.9;
        });
        if (blocked) return;
        if (!best || Math.abs(along) < Math.abs(best.along)) best = { d, f, along };
      });
      if (onFace || !best) return;
      const src = p3[i];
      const d3 = Math.hypot(src.x - best.f.tip.x, src.y - best.f.tip.y, src.z - best.f.tip.z);
      hits.push({
        pipe: pipe.id, bore: pipe.bore, end: i === 0 ? 'start' : 'end',
        d2: +best.d.toFixed(3), d3: +d3.toFixed(3), type: best.f.e.type,
      });
    });
  });
  return hits;
}
"""


def main():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 1000, 'height': 820}, device_scale_factor=2)
        page = ctx.new_page()
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=122', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate(BOOT)
        print('scene:', page.evaluate("() => window.__app.__scene('u')"))
        page.wait_for_timeout(300)
        bad = 0
        for view in ['top', 'iso-r', 'iso-l', 'front', 'side']:
            hits = page.evaluate(DIAG, view)
            print(f'── {view} — 트리밍 {len(hits)}건')
            for h in hits:
                flag = '  <== 3D 로 멀다(엉뚱)' if h['d3'] > 0.035 else ''
                if h['d3'] > 0.035:
                    bad += 1
                print(f"   {h['bore']:5s} {h['pipe']} {h['end']:5s} d2={h['d2']:.3f} d3={h['d3']:.3f}{flag}")
            json.dump(hits, open(f'{OUT}/diag-faces-{view}.json', 'w'), ensure_ascii=False, indent=1)
        print('=== 3D 로 먼 곳으로 끌려간 끝:', bad, '건')
        b.close()


if __name__ == '__main__':
    main()
