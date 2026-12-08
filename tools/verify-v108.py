#!/usr/bin/env python3
"""v108 검증 — 2D 평면 티·엘보·인라인 부속을 **배관과 같은 이중선**으로.

사용자 제보(2026-12-08 `34008`·`34010`): **"티에서 배관이 끊겨 보인다 / 엘보 호가 배관 중심선과
어긋난다 / 밸브 앞뒤가 떠 있다."**

검사:
 ① 접합면 배관 벽 끝 = 부속 벽선 끝 (5mm 이내) — 티·엘보·인라인 부속 전부
 ② 인라인 부속 심볼 가장자리 ~ 접합면 구간이 두 벽선으로 덮인다 (표본 6점 · 6mm 이내)
 ③ 배관 끝이 접합면에서 6cm 떨어진 경우도 이중선으로 이어진다
 ④ 콘솔 오류 0 · 대조 스크린샷(전체 + 티·엘보·밸브 확대 + 정면·측면·좌대각)
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8834
ROOT = '/workspace/projects/smile-piping-3d'
VER = sys.argv[1] if len(sys.argv) > 1 else '108'
BASE = f'http://127.0.0.1:{PORT}/'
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


SCENE = open(os.path.join(ROOT, 'tools', '_scene-2d-fit.js')).read()

MEASURE = r"""
() => {
  const a = window.__app;
  const dxf = a.__dxf;
  const store = a.__store;
  const V = 'top';
  const plan = dxf.buildPlan(a.state, { view: V, dimAll: false });
  const segs = [];
  const ends = [];        // [점, 선분번호] — 접합면에서 **두 선분이 만나는지**를 센다
  const pushSeg = (a0, b0) => { const i = segs.length; segs.push([a0, b0]); ends.push([a0, i], [b0, i]); return i; };
  plan.prims.forEach((p) => {
    if (p.layer !== 'PIPE') return;
    if (p.k === 'l') { pushSeg(p.a, p.b); }
    else if (p.k === 'p' || p.k === 'f') {
      for (let i = 1; i < p.pts.length; i += 1) pushSeg(p.pts[i - 1], p.pts[i]);
    } else if (p.k === 'c') {
      const n = 28;
      for (let i = 0; i < n; i += 1) {
        const a0 = (i / n) * Math.PI * 2, a1 = ((i + 1) / n) * Math.PI * 2;
        const q0 = [p.c[0] + p.r * Math.cos(a0), p.c[1] + p.r * Math.sin(a0)];
        const q1 = [p.c[0] + p.r * Math.cos(a1), p.c[1] + p.r * Math.sin(a1)];
        pushSeg(q0, q1);
      }
    } else if (p.k === 'a') {
      const n = 20;
      for (let i = 0; i < n; i += 1) {
        const a0 = (p.a0 + ((p.a1 - p.a0) * i) / n) * Math.PI / 180;
        const a1 = (p.a0 + ((p.a1 - p.a0) * (i + 1)) / n) * Math.PI / 180;
        const q0 = [p.c[0] + p.r * Math.cos(a0), p.c[1] + p.r * Math.sin(a0)];
        const q1 = [p.c[0] + p.r * Math.cos(a1), p.c[1] + p.r * Math.sin(a1)];
        pushSeg(q0, q1);
      }
    }
  });
  const d2 = (p, a0, b0) => {
    const dx = b0[0] - a0[0], dy = b0[1] - a0[1];
    const L2 = dx * dx + dy * dy;
    let t = L2 > 1e-12 ? ((p[0] - a0[0]) * dx + (p[1] - a0[1]) * dy) / L2 : 0;
    t = Math.max(0, Math.min(1, t));
    return Math.hypot(p[0] - (a0[0] + dx * t), p[1] - (a0[1] + dy * t));
  };
  const nearLine = (p) => { let m = Infinity; segs.forEach((s) => { const d = d2(p, s[0], s[1]); if (d < m) m = d; }); return m; };
  const nearEnd = (p) => { let m = Infinity; ends.forEach((q) => { const d = Math.hypot(p[0] - q[0][0], p[1] - q[0][1]); if (d < m) m = d; }); return m; };
  /** 그 점에서 만나는 **서로 다른 선분** 수 */
  const meetAt = (p, tol) => {
    const set = new Set();
    ends.forEach(([q, i]) => { if (Math.hypot(p[0] - q[0], p[1] - q[1]) <= (tol || 0.005)) set.add(i); });
    return set.size;
  };
  const P = (q) => [q.x, q.z];
  const out = [];
  const fitTypes = ['tee', 'elbow', 'elbow45', 'valve', 'ball', 'check', 'bfly', 'yvalve',
    'reducer', 'flange', 'nipple', 'union', 'bellows'];
  const unit = (v) => { const l = Math.hypot(v[0], v[1]) || 1; return [v[0] / l, v[1] / l]; };
  const perp = (u) => [-u[1], u[0]];
  a.state.equipment.filter((e) => fitTypes.includes(e.type)).forEach((e) => {
    const faces = (store.equipConnectFaces(e) || []).filter((f) => f && f.tip);
    if (!faces.length) return;
    const c = P(e);
    const pf = (f) => P(f.tip);
    const runA = faces.find((f) => f.nid === 'runA');
    const runB = faces.find((f) => f.nid === 'runB');
    const br = faces.find((f) => f.nid === 'branch');
    const runAxis = (runA && runB) ? unit([pf(runB)[0] - pf(runA)[0], pf(runB)[1] - pf(runA)[1]]) : null;
    let worst = 0, worstAt = null;
    faces.forEach((f) => {
      const p = pf(f);
      const R = Math.hypot(p[0] - c[0], p[1] - c[1]);
      let u = null, rw = store.boreOd(f.bore || e.bore1 || e.bore || '100A') / 2;
      if (e.type === 'tee' && runAxis && (f.nid === 'runA' || f.nid === 'runB')) u = runAxis;
      else if (e.type === 'tee') {
        if (R < 0.03) return;                       // 화면 밖(수직) 분기 — 원으로 표시
        u = unit([p[0] - c[0], p[1] - c[1]]);
      } else if (R < Math.max(0.01, rw * 0.5)) return;   // 화면 밖 접합면 — 원으로 표시
      else u = unit([p[0] - c[0], p[1] - c[1]]);
      const q1 = perp(u);
      // 인라인 부속: 심볼이 이미 접합면에 닿으면(틈 없음) 벽이 한 선분만 있어도 정상
      if (!['tee', 'elbow', 'elbow45'].includes(e.type) && R <= dxf.pidFittingExtent(e) + 0.004) return;
      [1, -1].forEach((k) => {
        const want = [p[0] + q1[0] * rw * k, p[1] + q1[1] * rw * k];
        // 배관 벽과 부속 벽선(호·본관 벽)이 만나야 한다 — 한 선분만 있으면 끊긴 것
        if (meetAt(want, 0.005) < 2) {
          worst = Math.max(worst, 0.05);
          worstAt = { face: f.nid, want: want.map((v) => +v.toFixed(3)), meet: meetAt(want, 0.005) };
        }
      });
    });
    const info = { type: e.type, name: e.name, wallGap: +worst.toFixed(4), worstAt };
    if (!['tee', 'elbow', 'elbow45'].includes(e.type)) {
      const ext = dxf.pidFittingExtent(e);
      let gaps = [];
      let perpOff = 0;
      faces.forEach((f) => {
        const p = pf(f);
        const rx = p[0] - c[0], ry = p[1] - c[1];
        const L = Math.hypot(rx, ry) || 1;
        const A = [rx / L, ry / L], pr = [-A[1], A[0]];
        const fw = store.boreOd(f.bore || e.bore || '100A') / 2;
        perpOff = Math.max(perpOff, +Math.abs(rx * A[1] - ry * A[0]).toFixed(4));
        if (L <= ext + 0.004) { gaps.push(0); return; }
        let worstSide = 0;
        for (let i = 0; i <= 6; i += 1) {
          const s = ext + ((L - ext) * i) / 6;
          [-1, 1].forEach((k) => {
            const q = [c[0] + A[0] * s + pr[0] * fw * k, c[1] + A[1] * s + pr[1] * fw * k];
            const d = nearLine(q);
            if (d > worstSide) worstSide = d;
          });
        }
        gaps.push(+worstSide.toFixed(4));
      });
      info.bridgeGap = gaps;
      info.perpOff = perpOff;
    }
    out.push(info);
  });
  // 배관 끝 ↔ 접합면 틈(12cm 이내)이 벽선으로 이어졌는가
  const facePts = [];
  a.state.equipment.forEach((e) => {
    try { (store.equipConnectFaces(e) || []).forEach((f) => { if (f && f.tip) facePts.push(P(f.tip)); }); } catch (err) { /* 무시 */ }
  });
  const gapRows = [];
  a.state.pipes.forEach((p) => {
    const q = p.points || [];
    if (q.length < 2) return;
    const rw = store.boreOd(p.bore) / 2;
    [[q[0], q[1]], [q[q.length - 1], q[q.length - 2]]].forEach(([end, prev]) => {
      const E = P(end), R = P(prev);
      const dx = E[0] - R[0], dy = E[1] - R[1], L = Math.hypot(dx, dy);
      if (L < 0.02) return;
      if (facePts.some((t) => Math.hypot(t[0] - E[0], t[1] - E[1]) < 0.004)) return;   // 이미 접합면에 닿음
      let best = null;
      facePts.forEach((t) => {
        const d = Math.hypot(t[0] - E[0], t[1] - E[1]);
        if (d < 0.004 || d > 0.12) return;
        const dot = ((t[0] - E[0]) * dx + (t[1] - E[1]) * dy) / (d * L);
        if (dot < 0.55) return;
        if (!best || d < best.d) best = { d, t };
      });
      if (!best) return;
      const ux = dx / L, uy = dy / L, pr = [-uy, ux];
      let worst = 0;
      for (let i = 0; i <= 6; i += 1) {
        const s = i / 6;
        [-1, 1].forEach((k) => {
          const pt = [E[0] + (best.t[0] - E[0]) * s + pr[0] * rw * k,
            E[1] + (best.t[1] - E[1]) * s + pr[1] * rw * k];
          const d = nearLine(pt);
          if (d > worst) worst = d;
        });
      }
      gapRows.push({ d: +best.d.toFixed(3), worst: +worst.toFixed(4), bore: p.bore,
        at: [+E[0].toFixed(3), +E[1].toFixed(3)], to: [+best.t[0].toFixed(3), +best.t[1].toFixed(3)] });
    });
  });
  return { prims: plan.prims.length, items: out, gapRows };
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
        page.goto(f'{BASE}index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
            localStorage.setItem('smilePiping3D.mode', 'plan');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
        }}""")
        info = page.evaluate(SCENE)
        print('scene', info)
        m = page.evaluate(MEASURE)
        for it in m['items']:
            print(json.dumps(it, ensure_ascii=False))
        bad_face = [i for i in m['items'] if i['wallGap'] > 0.005]
        bad_bridge = [i for i in m['items'] if i.get('bridgeGap') and max(i['bridgeGap']) > 0.004]
        check('접합면 배관 벽 끝 = 부속 벽선 끝 (5mm 이내)', not bad_face,
              json.dumps([(i['type'], i['name'], i['wallGap'], i['worstAt']) for i in bad_face], ensure_ascii=False))
        check('인라인 부속 심볼 가장자리 ~ 접합면 두 벽선이 덮인다', not bad_bridge,
              json.dumps([(i['type'], i['bridgeGap']) for i in bad_bridge], ensure_ascii=False))

        page.evaluate("""() => {
          const a = window.__app;
          a.setMode('plan', true); a.twoD.setView('top'); a.twoD.fit();
        }""")
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/01-plan-fit-all.png')
        # 티·엘보 확대
        for name, cx, cy, sc in [
            ('02-tee-riser', 0.0, 0.0, 260), ('03-tee-branch', 4.2, 0.7, 260),
            ('04-elbow-flat', 0.0, 3.4, 260), ('05-elbow-riser', 4.2, 3.4, 260),
            ('06-elbow45', 1.6, 7.2, 260), ('07-inline-a', 1.0, 10.0, 200),
            ('08-inline-b', 1.0, 15.5, 200), ('09-user-tee', 0.0, 26.0, 240),
            ('10-user-valve', 2.6, 26.0, 240)]:
            page.evaluate("""([cx, cy, sc]) => {
              const a = window.__app;
              a.twoD.cam.cx = cx; a.twoD.cam.cy = cy; a.twoD.cam.scale = sc;
              a.twoD.schedule();
            }""", [cx, cy, sc])
            page.wait_for_timeout(350)
            page.screenshot(path=f'{OUT}/{name}.png')
        check('배관 끝 틈(12cm 이내)이 이중선으로 이어진다',
              len(m['gapRows']) >= 4 and all(g['worst'] <= 0.006 for g in m['gapRows']),
              json.dumps(m['gapRows'], ensure_ascii=False))
        # 보기 전환(정면·측면·좌대각)에서도 같은 부속이 그려지고 오류 0
        for vname, cx, cy in [('front', 0.0, -1.2), ('side', 3.4, -1.2), ('iso-l', 3.5, 1.2)]:
            page.evaluate("""([v, cx, cy]) => {
              const a = window.__app;
              a.twoD.setView(v); a.twoD.cam.cx = cx; a.twoD.cam.cy = cy; a.twoD.cam.scale = 150;
              a.twoD.schedule();
            }""", [vname, cx, cy])
            page.wait_for_timeout(350)
            page.screenshot(path=f'{OUT}/20-view-{vname}.png')
        check('콘솔 오류 0', not errors, '; '.join(errors[:3]))
        browser.close()
    fails = [r for r in results if not r[1]]
    print(f'\n{len(results) - len(fails)}/{len(results)} PASS')
    if fails:
        sys.exit(1)


if __name__ == '__main__':
    main()
