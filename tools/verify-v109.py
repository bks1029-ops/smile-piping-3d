#!/usr/bin/env python3
"""v1.0.21 검증 — ① 엘보 자동 붙이기가 중간 부속(레듀샤·니쁠·플랜지·밸브)을 침범하지 않는가
② P&ID 기호를 블로그 「배관 · P&ID 기호 표」 기준(레듀샤 삼각형·표준 밸브·플랜지/캡·PI/TI/FI)으로.

검사
 ①-A 재현: `150a 왼쪽 1000` → `150x100 레듀샤` → 조이스틱 ↑ `500`
     · PL-001 끝점 = -1.000 (레듀샤 큰 면 -0.996) — 끌려가지 않는다
     · 레듀샤가 살아 있고, 작은 면(-1.136) = 엘보 입구, 배관이 레듀샤 몸통을 덮지 않는다
 ①-B 다른 부속(니쁠·플랜지·볼밸브·유니온·티) 뒤에 엘보를 붙여도 배관 끝이 끌려가지 않는다
 ②-A 레듀샤 = 동심 삼각형(큰 쪽 수직선 1 + 꼭짓점으로 모이는 2선), 내부에 배관 선 관통 없음
 ②-B 밸브 기호: 게이트 ▷|◁ · 볼 ▷○◁ · 체크 ▷◀(한쪽 채움) · 버터플라이 |●| · 안전밸브 스프링
 ②-C 플랜지 || · 유니온 | | | · 캡 ⊐ · 계기 ○+PI/TI/FI · 플렉시블 주름
 ②-D P&ID 배관이 접합면까지 이어짐(끊김 0) · 길이 치수 1,000 / 500
 ③ 2D 평면은 그대로(레듀샤 사다리꼴·티/엘보 이중선) — P&ID와 도형이 다르다
 ④ 콘솔 오류 0 · 390×844 캡처
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8836
ROOT = '/workspace/projects/smile-piping-3d'
VER = sys.argv[1] if len(sys.argv) > 1 else '109'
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


SCENE = open(os.path.join(ROOT, 'tools', '_scene-pid-sym.js')).read()

RESET = """
() => {
  const a = window.__app;
  a.clearAll({ silent: true });
  a.state.equipment = [];
  a.state.pipes = [];
  a.setFitAuto(false, true);
  a.setCmdBore('100A');
  a.setCmdCursor({ x: 0, y: 0.5, z: 0 }, true);
  try { a.toast('', { timeout: 1 }); } catch (e) {}
  return true;
}
"""

REPRO = """
() => {
  const a = window.__app;
  const out = {};
  a.runCommandLine('150a 왼쪽 1000');
  a.runCommandLine('150x100 레듀샤');
  const beforeEnd = a.state.pipes[0].points.slice(-1)[0];
  a.pending = a.dirPending('y', 1);
  a.runCommandLine('500');
  const st = a.state;
  const rd = st.equipment.find((e) => e.type === 'reducer');
  const el = st.equipment.find((e) => e.type === 'elbow');
  const faces = (e) => a.__store.equipConnectFaces(e).map((f) => ({ nid: f.nid, p: [f.tip.x, f.tip.y, f.tip.z] }));
  out.pipes = st.pipes.map((p) => ({ name: p.name, bore: p.bore, pts: p.points.map((q) => [q.x, q.y, q.z]) }));
  out.reducer = rd ? { faces: faces(rd), w: rd.w, bore1: rd.bore1, bore2: rd.bore2 } : null;
  out.elbow = el ? { faces: faces(el), bore: el.bore } : null;
  out.beforeEnd = [beforeEnd.x, beforeEnd.y, beforeEnd.z];
  // 3D 겹침 — 150A 배관 끝이 레듀샤 몸통(큰 면 ~ 작은 면) 안으로 들어갔는가
  if (rd && out.pipes.length) {
    const f = faces(rd);
    const x0 = Math.min(f[0].p[0], f[1].p[0]);
    const x1 = Math.max(f[0].p[0], f[1].p[0]);
    const end = out.pipes[0].pts[out.pipes[0].pts.length - 1];
    out.overlap = (end[0] < x0 - 0.006) && (end[0] > x1 + 0.006) ? false : !(end[0] <= x0 + 0.006 && end[0] >= x0 - 0.02);
    out.pipeEndX = end[0];
    out.reducerSpan = [x0, x1];
  }
  return out;
}
"""

BEHIND = """
() => {
  const a = window.__app;
  const kinds = [
    ['니쁠', '50a 니쁠', '50A'],
    ['플랜지', '50a 플랜지', '50A'],
    ['볼밸브', '50a 볼밸브', '50A'],
    ['유니온', '50a 유니온', '50A'],
    ['게이트밸브', '50a 게이트밸브', '50A'],
  ];
  const out = [];
  kinds.forEach(([label, cmd]) => {
    a.clearAll({ silent: true });
    a.state.equipment = [];
    a.state.pipes = [];
    a.setFitAuto(false, true);
    a.setCmdCursor({ x: 0, y: 0.5, z: 0 }, true);
    a.runCommandLine('50a 왼쪽 800');
    a.runCommandLine(cmd);
    const fit = a.state.equipment[a.state.equipment.length - 1];
    const fs = a.__store.equipConnectFaces(fit).filter((f) => f && f.tip);
    const xs = fs.map((f) => f.tip.x);
    const faceIn = Math.max(...xs);           // 배관이 물린 쪽(왼쪽으로 그었으니 +X 쪽 면)
    const before = a.state.pipes[0].points.slice(-1)[0].x;
    a.pending = a.dirPending('y', 1);
    a.runCommandLine('500');
    const after = a.state.pipes[0].points.slice(-1)[0].x;
    const elbow = a.state.equipment.find((e) => e.type === 'elbow');
    out.push({
      label, faceIn: +faceIn.toFixed(4), before: +before.toFixed(4), after: +after.toFixed(4),
      elbow: !!elbow, pipes: a.state.pipes.length,
      // 배관 끝이 부속 앞면에서 2cm 안에 그대로 있는가
      kept: Math.abs(after - before) < 0.001,
    });
  });
  return out;
}
"""

PID = """
() => {
  const a = window.__app;
  const dxf = a.__dxf;
  const store = a.__store;
  const res = {};
  // ── 재현 장면으로 P&ID ─────────────────────────────────────────────
  a.clearAll({ silent: true });
  a.state.equipment = [];
  a.state.pipes = [];
  a.setFitAuto(false, true);
  a.setCmdBore('100A');
  a.setCmdCursor({ x: 0, y: 0.5, z: 0 }, true);
  a.runCommandLine('150a 왼쪽 1000');
  a.runCommandLine('150x100 레듀샤');
  a.pending = a.dirPending('y', 1);
  a.runCommandLine('500');
  const pid = dxf.buildPid(a.state, { dimAll: true });
  const st = a.state;
  const rd = st.equipment.find((e) => e.type === 'reducer');
  const faces = store.equipConnectFaces(rd).map((f) => ({ nid: f.nid, p: [f.tip.x, f.tip.z] }));
  const fit = pid.prims.filter((p) => p.layer === 'FITTING');
  const pipeLine = pid.prims.filter((p) => p.layer === 'PIPE');
  const lines = [];
  const pushLn = (p) => {
    if (p.k === 'l') lines.push([p.a, p.b]);
    else if (p.k === 'p' || p.k === 'f') { for (let i = 1; i < p.pts.length; i += 1) lines.push([p.pts[i - 1], p.pts[i]]); }
    else if (p.k === 'c') {
      const n = 24;
      for (let i = 0; i < n; i += 1) {
        const a0 = (i / n) * Math.PI * 2, a1 = ((i + 1) / n) * Math.PI * 2;
        lines.push([[p.c[0] + p.r * Math.cos(a0), p.c[1] + p.r * Math.sin(a0)], [p.c[0] + p.r * Math.cos(a1), p.c[1] + p.r * Math.sin(a1)]]);
      }
    }
  };
  pipeLine.forEach(pushLn);
  const d2 = (q, a0, b0) => {
    const dx = b0[0] - a0[0], dy = b0[1] - a0[1];
    const L2 = dx * dx + dy * dy;
    let t = L2 > 1e-12 ? ((q[0] - a0[0]) * dx + (q[1] - a0[1]) * dy) / L2 : 0;
    t = Math.max(0, Math.min(1, t));
    return Math.hypot(q[0] - (a0[0] + dx * t), q[1] - (a0[1] + dy * t));
  };
  const nearPipe = (q) => {
    let m = Infinity;
    lines.forEach((s) => { const d = d2(q, s[0], s[1]); if (d < m) m = d; });
    return m;
  };
  const fA = faces.find((f) => f.nid === 'faceA');
  const fB = faces.find((f) => f.nid === 'faceB');
  const x0 = Math.min(fA.p[0], fB.p[0]);      // 큰 면
  const x1 = Math.max(fA.p[0], fB.p[0]);      // 작은 면(꼭짓점)
  // 삼각형: 큰 면의 수직선 + 꼭짓점으로 모이는 두 선
  const bigIsA = fA.p[0] < fB.p[0];
  const apex = [bigIsA ? fB.p[0] : fA.p[0], fB.p[1]];
  const tri = fit.filter((p) => {
    const q = p.k === 'l' ? [p.a, p.b] : p.pts;
    return q && q.every((v) => Math.abs(v[1]) < 0.2 && v[0] > x0 - 0.05 && v[0] < x1 + 0.05);
  });
  // 내부 표본점 — 삼각형 안쪽(축 위·위·아래)
  const inside = [
    [(x0 + x1) / 2, 0], [(x0 + x1) / 2, 0.025], [(x0 + x1) / 2, -0.025],
    [x0 + (x1 - x0) * 0.75, 0], [x0 + (x1 - x0) * 0.25, 0.04], [x0 + (x1 - x0) * 0.25, -0.04],
  ];
  const insideHits = inside.map((q) => ({ q: q.map((v) => +v.toFixed(3)), d: +nearPipe(q).toFixed(4) }));
  res.reducer = {
    faces: faces.map((f) => ({ nid: f.nid, p: f.p.map((v) => +v.toFixed(4)) })),
    triN: tri.length,
    triKinds: tri.map((p) => p.k),
    insideHits,
    minInside: Math.min(...insideHits.map((h) => h.d)),
  };
  // 접합면에서 P&ID 배관이 이어지는가
  const ends = [];
  pipeLine.forEach((p) => {
    if (p.k === 'l') ends.push(p.a, p.b);
    else if (p.k === 'p') ends.push(p.pts[0], p.pts[p.pts.length - 1]);
  });
  res.joints = st.equipment.map((e) => {
    let fs = [];
    try { fs = store.equipConnectFaces(e) || []; } catch (err) { fs = []; }
    const ok = fs.filter((f) => f && f.tip).every((f) => ends.some((q) => Math.hypot(q[0] - f.tip.x, q[1] - f.tip.z) < 0.03));
    return { type: e.type, n: fs.length, ok };
  });
  // 치수 글자
  res.dims = pid.prims.filter((p) => p.k === 't' && p.layer === 'DIM').map((p) => p.s);

  // ── 기호 장면 ─────────────────────────────────────────────────────
  return res;
}
"""

SYMS = """
() => {
  const a = window.__app;
  const dxf = a.__dxf;
  const store = a.__store;
  const scene = (SCENE_FN) => SCENE_FN();
  window.__scenePidSym();
  const pid = dxf.buildPid(a.state, { dimAll: false });
  const by = {};
  const near = (p, z) => {
    const pts = p.k === 'l' ? [p.a, p.b]
      : p.k === 'c' || p.k === 'a' ? [p.c]
        : p.k === 't' ? [p.p] : (p.pts || []);
    return pts.some((q) => q && Math.abs(q[1] - z) < 0.6);
  };
  a.state.equipment.forEach((e) => {
    by[e.type + ':' + e.name] = pid.prims.filter((p) => near(p, e.z)).map((p) => {
      const q = { k: p.k, layer: p.layer };
      if (p.k === 'l') q.pts = [p.a, p.b];
      else if (p.k === 'c') q.c = p.c, q.r = p.r;
      else if (p.k === 't') q.s = p.s, q.text = true;
      else q.pts = p.pts;
      return q;
    });
  });
  return by;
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
            localStorage.setItem('smilePiping3D.fitAuto', 'off');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(900)
        page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
          window.__scenePidSym = {SCENE};
        }}""")

        # ── ①-A 재현 ─────────────────────────────────────────────────
        page.evaluate("() => { window.__app.clearAll({silent:true}); window.__app.state.equipment=[]; window.__app.state.pipes=[]; window.__app.setFitAuto(false,true); window.__app.setCmdBore('100A'); window.__app.setCmdCursor({x:0,y:0.5,z:0}, true); }")
        rep = page.evaluate(REPRO)
        print(json.dumps(rep, ensure_ascii=False)[:900])
        check('①A PL-001 끝점이 -1.000 그대로', abs(rep['beforeEnd'][0] + 1.0) < 0.002 and
              abs(rep['pipes'][0]['pts'][-1][0] + 1.0) < 0.002,
              f"끝점 {rep['pipes'][0]['pts'][-1][0]:.4f} (명령 후 {rep['beforeEnd'][0]:.4f})")
        check('①A 레듀샤가 살아 있다(작은 면 = 엘보 입구)', bool(rep['reducer']) and bool(rep['elbow']) and
              abs(rep['reducer']['faces'][1]['p'][0] - rep['elbow']['faces'][0]['p'][0]) < 0.002,
              f"레듀샤 {rep['reducer']['faces'] if rep['reducer'] else None} · 엘보 {rep['elbow']['faces'] if rep['elbow'] else None}")
        check('①A 배관이 레듀샤 몸통을 덮지 않는다', rep['pipeEndX'] >= rep['reducerSpan'][0] - 0.02,
              f"배관 끝 {rep['pipeEndX']:.3f} · 레듀샤 {rep['reducerSpan']}")
        check('①A 100A 엘보 + 500mm 수직 배관', len(rep['pipes']) == 2 and rep['pipes'][1]['bore'] == '100A' and
              abs((rep['pipes'][1]['pts'][1][1] - rep['pipes'][1]['pts'][0][1]) - 0.5) < 0.002,
              f"{[p['pts'] for p in rep['pipes']]}")

        # 3D 캡처
        for nm in ('iso', 'front', 'top'):
            page.evaluate("(nm) => { const a = window.__app; try { a.setMode('3d', true); } catch (e) {} a.toast('', { timeout: 1 }); a.setView(nm, true); }", nm)
            page.wait_for_timeout(450)
            page.screenshot(path=f'{OUT}/01-3d-{nm}.png')

        # ── ①-B 다른 부속 뒤 엘보 ─────────────────────────────────────
        behind = page.evaluate(BEHIND)
        print(json.dumps(behind, ensure_ascii=False))
        check('①B 부속 뒤 엘보 — 배관 끝이 끌려가지 않는다', all(b['kept'] for b in behind),
              json.dumps([{b['label']: f"{b['before']}→{b['after']}"} for b in behind if not b['kept']], ensure_ascii=False))
        check('①B 엘보는 모두 붙었다', all(b['elbow'] for b in behind) and all(b['pipes'] == 2 for b in behind),
              json.dumps(behind, ensure_ascii=False)[:300])

        # ── ①-C 정상 경우는 그대로 — 부속 없는 꺾임에서 배관이 엘보 면에 앉는다
        normal = page.evaluate("""() => {
          const a = window.__app;
          const out = [];
          // (1) 부속 없이 꺾임 — `100a 오른쪽 1000` + `위로 500`
          a.clearAll({ silent: true });
          a.state.equipment = [];
          a.state.pipes = [];
          a.setFitAuto(false, true);
          a.setCmdBore('100A');
          a.setCmdCursor({ x: 0, y: 0.5, z: 0 }, true);
          a.runCommandLine('100a 오른쪽 1000');
          a.runCommandLine('위로 500');
          const el = a.state.equipment.find((e) => e.type === 'elbow');
          const fs = el ? a.__store.equipConnectFaces(el) : [];
          const ends = a.state.pipes.map((p) => p.points[p.points.length - 1]);
          out.push({
            case: 'elbow-only',
            seated: fs.length === 2 && fs.every((f) => ends.some((q) => Math.hypot(q.x - f.tip.x, q.y - f.tip.y, q.z - f.tip.z) < 0.003)
              || a.state.pipes.some((p) => p.points.some((q) => Math.hypot(q.x - f.tip.x, q.y - f.tip.y, q.z - f.tip.z) < 0.003))),
          });
          // (2) 플랜지 뒤 엘보 — 플랜지는 제자리, 배관 끝도 그대로
          a.clearAll({ silent: true });
          a.state.equipment = [];
          a.state.pipes = [];
          a.setFitAuto(false, true);
          a.setCmdCursor({ x: 0, y: 0.5, z: 0 }, true);
          a.runCommandLine('100a 오른쪽 1000');
          a.runCommandLine('100a 플랜지');
          const fl = a.state.equipment.find((e) => e.type === 'flange');
          const ff = a.__store.equipConnectFaces(fl);
          const pipeEnd = a.state.pipes[0].points[a.state.pipes[0].points.length - 1];
          a.runCommandLine('위로 500');
          const pipeEnd2 = a.state.pipes[0].points[a.state.pipes[0].points.length - 1];
          const el2 = a.state.equipment.find((e) => e.type === 'elbow');
          out.push({
            case: 'flange-then-elbow',
            pipeKept: Math.abs(pipeEnd2.x - pipeEnd.x) < 0.001,
            elbowSeated: !!el2 && a.__store.equipConnectFaces(el2).some((f) =>
              Math.hypot(f.tip.x - ff[ff.length - 1].tip.x, f.tip.y - ff[ff.length - 1].tip.y, f.tip.z - ff[ff.length - 1].tip.z) < 0.003),
          });
          return out;
        }""")
        print(json.dumps(normal, ensure_ascii=False))
        check('①C 부속 없는 꺾임 — 배관이 엘보 면에 앉는다', all(n['seated'] for n in normal if n['case'] == 'elbow-only'),
              json.dumps(normal, ensure_ascii=False))
        fl = [n for n in normal if n['case'] == 'flange-then-elbow'][0]
        check('①C 플랜지 뒤 엘보 — 배관 끝 유지 + 엘보는 플랜지 면에 앉는다', fl['pipeKept'] and fl['elbowSeated'],
              json.dumps(fl, ensure_ascii=False))

        # ── ② P&ID ───────────────────────────────────────────────────
        pid = page.evaluate(PID)
        print('reducer', json.dumps(pid['reducer'], ensure_ascii=False)[:600])
        print('dims', pid['dims'])
        check('②A 레듀샤 = 삼각형 3선(수직선 1 + 꼭짓점 2)', pid['reducer']['triN'] == 3,
              f"{pid['reducer']['triKinds']}")
        check('②A 삼각형 내부에 배관 선이 없다', pid['reducer']['minInside'] > 0.012,
              f"가장 가까운 배관 선 {pid['reducer']['minInside']}m · {pid['reducer']['insideHits']}")
        check('②D 접합면까지 배관이 이어진다', all(j['ok'] for j in pid['joints']),
              json.dumps(pid['joints'], ensure_ascii=False))
        check('②D 길이 치수 1,000 (P&ID 평면)', '1,000' in pid['dims'], str(pid['dims']))
        # 세로 500 라이저는 P&ID 정면 보기에서 확인한다
        dims_f = page.evaluate("""() => {
          const a = window.__app;
          const pid = a.__dxf.buildPid(a.state, { dimAll: true, view: 'front' });
          return pid.prims.filter((p) => p.k === 't' && p.layer === 'DIM').map((p) => p.s);
        }""")
        # 500mm 수직 배관은 P&ID 평면에서 라이저 원(○)으로 — 2D 치수는 0.75m 미만 규약상 생략된다
        riser = page.evaluate("""() => {
          const a = window.__app;
          const pid = a.__dxf.buildPid(a.state, { dimAll: true, view: 'top' });
          const rd = a.state.equipment.find((e) => e.type === 'reducer');
          return pid.prims.filter((p) => p.k === 'c' && p.layer === 'PIPE'
            && Math.hypot(p.c[0] - rd.x, p.c[1] - (rd.z + 0.012)) < 0.3).length;
        }""")
        check('②D 500 수직 배관은 P&ID에서 라이저 원(○)', riser >= 1, f"원 {riser}개")
        print('   (참고) 2D 치수 문턱 0.75m — 500 라이저 치수는 P&ID/2D에 그려지지 않는다:', dims_f)

        # P&ID 화면 캡처
        page.evaluate("() => { const a = window.__app; a.setMode('pid', true); a.twoD.showDims = true; a.twoD.fit(); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(700)
        page.screenshot(path=f'{OUT}/02-pid.png')
        page.evaluate("""() => { const a = window.__app; const t = a.twoD;
          const rd = a.state.equipment.find((e) => e.type === 'reducer');
          t.cam.cx = rd.x; t.cam.cy = rd.z; t.cam.scale = 900; t.schedule(); }""")
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/03-pid-reducer-zoom.png', clip={'x': 0, 'y': 0, 'width': 390, 'height': 520})

        # ── ②-A~C 기호 장면 ──────────────────────────────────────────
        page.evaluate("() => { window.__app.setMode('pid', true); }")
        syms = page.evaluate(SYMS)
        types = {}
        for k, v in syms.items():
            types[k.split(':')[0]] = v
        print('symbol types', list(syms.keys()))
        v = types.get('valve') or []
        check('②B 게이트밸브 = 보우타이 2삼각형 + 가운데 수직선',
              sum(1 for p in v if p['k'] == 'p') >= 2 and sum(1 for p in v if p['k'] == 'l' and p['layer'] == 'FITTING') >= 1,
              json.dumps([p['k'] for p in v]))
        v = types.get('ball') or []
        check('②B 볼밸브 = 보우타이 + 동그라미', sum(1 for p in v if p['k'] == 'p') >= 2 and any(p['k'] == 'c' for p in v),
              json.dumps([p['k'] for p in v]))
        v = types.get('check') or []
        check('②B 체크밸브 = 보우타이 + 한쪽 채움', sum(1 for p in v if p['k'] == 'p') >= 2 and any(p['k'] == 'f' for p in v),
              json.dumps([p['k'] for p in v]))
        v = types.get('bfly') or []
        check('②B 버터플라이 = |●| (수직선 + 찬 원)', any(p['k'] == 'f' for p in v) and any(p['k'] == 'l' and p['layer'] == 'FITTING' for p in v),
              json.dumps([p['k'] for p in v]))
        v = types.get('safety_valve') or []
        check('②B 안전밸브 = 보우타이 + 스프링(지그재그)', any(p['k'] == 'p' and len(p.get('pts') or []) >= 7 for p in v),
              json.dumps([(p['k'], len(p.get('pts') or [])) for p in v]))
        v = types.get('flange') or []
        check('②C 플랜지 = || (수직선 2)', sum(1 for p in v if p['k'] == 'l' and p['layer'] == 'FITTING') == 2,
              json.dumps([p['k'] for p in v]))
        v = types.get('union') or []
        check('②C 유니온 = | | | (수직선 3)', sum(1 for p in v if p['k'] == 'l' and p['layer'] == 'FITTING') == 3,
              json.dumps([p['k'] for p in v]))
        v = types.get('cap') or []
        check('②C 캡 = ⊐ (수직선 + 다리 2)', sum(1 for p in v if p['k'] == 'l' and p['layer'] == 'FITTING') >= 3,
              json.dumps([p['k'] for p in v]))
        v = types.get('gauge') or []
        check('②C 압력계 = ○ + PI', any(p['k'] == 'c' for p in v) and any(p.get('s') == 'PI' for p in v),
              json.dumps([(p['k'], p.get('s')) for p in v]))
        v = types.get('thermometer') or []
        check('②C 온도계 = ○ + TI', any(p['k'] == 'c' for p in v) and any(p.get('s') == 'TI' for p in v),
              json.dumps([(p['k'], p.get('s')) for p in v]))
        v = types.get('flow') or []
        check('②C 유량계 = ○ + FI + 양쪽 배관', any(p['k'] == 'c' for p in v) and any(p.get('s') == 'FI' for p in v),
              json.dumps([(p['k'], p.get('s')) for p in v]))
        v = types.get('bellows') or []
        check('②C 플렉시블 = 주름(지그재그)', any(p['k'] == 'p' and len(p.get('pts') or []) >= 9 for p in v),
              json.dumps([(p['k'], len(p.get('pts') or [])) for p in v]))

        # 기호 장면 캡처
        page.evaluate("() => { const a=window.__app; a.setMode('pid', true); a.twoD.showDims = false; a.twoD.fit(); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(700)
        page.screenshot(path=f'{OUT}/04-pid-symbols.png')
        page.evaluate("""() => { const a=window.__app; const t=a.twoD;
          const zs = a.state.equipment.map((e) => e.z); const z0 = Math.min(...zs), z1 = Math.max(...zs);
          t.cam.cx = 0; t.cam.cy = z0; t.cam.scale = 330; t.schedule(); }""")
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/05-pid-sym-top.png', clip={'x': 0, 'y': 0, 'width': 390, 'height': 700})

        # ── ③ 2D 평면 회귀 ───────────────────────────────────────────
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.showDims = false; a.twoD.fit(); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(700)
        page.screenshot(path=f'{OUT}/06-plan-symbols.png')
        plan = page.evaluate("""() => {
          const a = window.__app;
          const dxf = a.__dxf;
          const plan = dxf.buildPlan(a.state, { view: 'top', dimAll: false });
          const pid = dxf.buildPid(a.state, { view: 'top', dimAll: false });
          const rd = a.state.equipment.find((e) => e.type === 'reducer');
          const near = (p) => {
            const pts = p.k === 'l' ? [p.a, p.b] : p.k === 'c' || p.k === 'a' ? [p.c] : (p.pts || []);
            return pts.some((q) => Math.abs(q[1] - rd.z) < 0.5);
          };
          const pf = plan.prims.filter((p) => p.layer === 'FITTING' && near(p)).map((p) => ({ k: p.k, n: (p.pts || []).length, closed: !!p.closed }));
          const qf = pid.prims.filter((p) => p.layer === 'FITTING' && near(p)).map((p) => ({ k: p.k, n: (p.pts || []).length, closed: !!p.closed }));
          return { plan: pf, pid: qf };
        }""")
        print('plan reducer', json.dumps(plan, ensure_ascii=False))
        check('③ 2D 평면 레듀샤는 사다리꼴(닫힌 4점) 그대로', any(p['k'] == 'p' and p['n'] == 4 and p['closed'] for p in plan['plan']),
              json.dumps(plan['plan'], ensure_ascii=False))
        check('③ P&ID 레듀샤는 삼각형(3선)', len([p for p in plan['pid'] if p['k'] == 'l']) == 3,
              json.dumps(plan['pid'], ensure_ascii=False))

        check('④ 콘솔 오류 0', not errors, str(errors[:3]))
        browser.close()

    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} PASS")
    if bad:
        print('FAILED:', [r[0] for r in bad])
        sys.exit(1)


if __name__ == '__main__':
    main()
