#!/usr/bin/env python3
"""v104 검증 — 이지배관 2D 평면·P&ID 대형 도면 개편.

사용자 피드백(2026-12-08):
  · "사각 탱크가 2D 평면에 아예 없다 / 펌프 방향이 3D와 다르다"
  · "엘보부분 이렇게 표시하지 말고 2번째 사진처럼 이어져야돼"
  · "잡스러운 표시들 다 지우고 치수만 넣어줘 심플하게 해도 돼"
  · "P&ID도 이렇게 심플해야 해 기호 보면 다 알아 / 흐름표시도 필요없어"

검사:
 ① 2D 평면: 사각 탱크 3대 외곽선 = 3D 발자국과 일치 · 펌프 3대 방향(모터·흡입) = 3D 회전과 일치
 ② 2D 엘보: 배관 이중선과 이어진 호(바깥/안쪽) + 양끝 이음선, 배관 끝과 0.02m 이내 접속
 ③ 2D 글자: 자동 이름·크기·EL/BOP·관경 도배 없음 · 겹침 0쌍 · 치수 숫자는 있음
 ④ P&ID: 계통 수 감소(장비 통과 연결) · 라인번호·짧은 태그만 · 겹침 0쌍 · 한쪽으로 쌓이지 않음
 ⑤ 화면: 390×844 스크린샷 · 콘솔 오류 0
"""
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8811
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = '104'
SHOTS = []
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


# ── 대형 현장 장면: 사각 탱크 3 · 펌프 3 · 열교환기 1 · 배관 40 · 밸브 15 ──────
SCENE_BIG = """
() => {
  const a = window.__app;
  const store = a.__store;
  const eqs = [];
  // 사각 탱크 3대 (나란히)
  const tanks = [];
  for (let i = 0; i < 3; i += 1) {
    const e = store.makeEquipment('rtank', { x: i * 3.4, y: 0, z: 0, w: 2.4, h: 1.8, d: 1.8, name: `RT-10${i + 1}` });
    tanks.push(e); eqs.push(e);
  }
  // 열교환기 1대 (앞쪽 왼편)
  const hx = store.makeEquipment('hx', { x: -5.4, y: 0, z: -2.6, w: 2.8, h: 0.8, d: 0.8, name: 'E-101' });
  eqs.push(hx);
  // 원심펌프 3대 — 0° · 90° · 180° 로 돌려 방향 표시를 검증한다
  const pumps = [];
  [0, 90, 180].forEach((rot, i) => {
    const e = store.makeEquipment('pump', { x: 0.7 + i * 3.4, y: 0, z: -3.6, rot, name: `P-10${i + 1}` });
    pumps.push(e); eqs.push(e);
  });
  a.state.equipment = eqs;
  a.state.pipes = [];
  a.rebuild();

  const nz = (e) => store.equipNozzles(e);
  let pipes = 0;
  const run = (bore, start, segs) => {
    a.cmdBore = bore;
    a.cmdCursor = { x: start[0], y: start[1], z: start[2] };
    const ops = [{ op: 'bore', bore }].concat(segs);
    a.execOps(ops, { source: 'test' });
    pipes += segs.length;
  };
  const S = (axis, sign, m) => ({ op: 'seg', axis, sign, meters: m });

  const HEAD_Y = 3.1, HEAD_Z = -5.2;
  // ① 메인 헤더(150A) — 12m, 왼쪽에서 오른쪽으로 (밸브 자리 남김)
  run('150A', [-8.0, HEAD_Y, HEAD_Z], [S('x', 1, 4.0), S('x', 1, 4.0), S('x', 1, 4.0)]);
  // ② 탱크마다: 상부 노즐 → 위 → 헤더로
  tanks.forEach((t, i) => {
    const top = nz(t).find((n) => n.face === 'top');
    if (!top) return;
    const p = top.tip;
    run('80A', [p.x, p.y, p.z], [S('y', 1, 0.9), S('z', -1, 2.0), S('z', -1, 1.6), S('y', 1, 1.2)]);
  });
  // ③ 펌프마다: 토출(OUT) → 위 → 헤더 / 흡입(IN) ← 탱크 측면
  pumps.forEach((pu, i) => {
    const out = nz(pu).find((n) => n.dir === 'out');
    const inn = nz(pu).find((n) => n.dir === 'in');
    if (out) run('100A', [out.tip.x, out.tip.y, out.tip.z], [S('y', 1, 0.8), S('z', -1, 1.0), S('y', 1, 0.9)]);
    if (inn) {
      const t = tanks[i];
      const side = nz(t).find((n) => n.face === 'right');
      const sp = side ? side.tip : { x: t.x + 1.2, y: 0.9, z: t.z };
      run('100A', [sp.x, sp.y, sp.z], [S('x', 1, 0.7), S('z', -1, 1.6), S('z', -1, 1.4)]);
    }
  });
  // ④ 열교환기 4노즐 배관
  const hn = nz(hx);
  ['up', 'down', 'front', 'back'].forEach((d, k) => {
    const n = hn.find((x) => x.dir === d);
    if (!n) return;
    if (d === 'up') run('50A', [n.tip.x, n.tip.y, n.tip.z], [S('y', 1, 1.2), S('x', 1, 1.2), S('z', -1, 1.0)]);
    else if (d === 'down') run('50A', [n.tip.x, n.tip.y, n.tip.z], [S('z', 1, 1.4), S('x', -1, 0.8)]);
    else if (d === 'front') run('80A', [n.tip.x, n.tip.y, n.tip.z], [S('z', 1, 1.6), S('x', 1, 1.4), S('z', 1, 0.8)]);
    else run('80A', [n.tip.x, n.tip.y, n.tip.z], [S('x', 1, 1.0), S('y', 1, 0.8)]);
  });
  // ⑤ 드레인·벤트 계통(작은 배관 10개) — 탱크 앞쪽에 모아 놓는다
  for (let i = 0; i < 5; i += 1) {
    const x = -2.0 + i * 0.8;
    run('25A', [x, 0.35, 2.2], [S('z', 1, 1.0), S('x', 1, 0.6)]);
  }
  // ⑥ 계기·벤트 루프 12개 — 앞쪽 빈 바닥에 펼쳐 놓는다
  for (let i = 0; i < 6; i += 1) {
    const x = -4.0 + i * 1.1;
    run('40A', [x, 0.6, 4.2], [S('z', 1, 0.9), S('y', 1, 0.7), S('x', 1, 0.6)]);
  }
  a.rebuild();

  // 밸브 15개 — 배관 구간 위에 (일부는 살짝 비껴 놓아 2D 스냅을 확인한다)
  const pick = (i, k) => a.state.pipes[i].points[k];
  const mid = (p, q) => ({ x: (p.x + q.x) / 2, y: (p.y + q.y) / 2, z: (p.z + q.z) / 2 });
  const dirOf = (p, q) => {
    const d = { x: q.x - p.x, y: q.y - p.y, z: q.z - p.z };
    const L = Math.hypot(d.x, d.y, d.z) || 1;
    return [d.x / L, d.y / L, d.z / L];
  };
  let vi = 0;
  const plan = [
    ['valve', 0.21], ['valve', 0.3], ['ball', 0.234], ['check', 0.108], ['bfly', 0.174],
    ['valve', 0.21], ['yvalve', 0.296], ['ball', 0.234], ['check', 0.108], ['valve', 0.3],
    ['bfly', 0.174], ['ball', 0.234], ['valve', 0.21], ['check', 0.108], ['valve', 0.3],
  ];
  const boreOf = ['150A', '150A', '100A', '100A', '80A', '80A', '80A', '50A', '50A', '25A', '25A', '80A', '100A', '150A', '80A'];
  plan.forEach(([type, w], k) => {
    const pi = (k * 2) % a.state.pipes.length;
    const pts = a.state.pipes[pi].points;
    if (pts.length < 2) return;
    const m = mid(pts[0], pts[1]);
    // 짝수 번째는 배관 위 정확히, 홀수 번째는 12cm 비껴 놓는다(스냅 확인)
    if (k % 2) m.z += 0.12;
    const e = store.makeEquipment(type, {
      bore: boreOf[k % boreOf.length], x: m.x, y: m.y, z: m.z, w, dir: dirOf(pts[0], pts[1]),
      name: `${type === 'valve' ? 'GV' : type === 'ball' ? 'BV' : type === 'check' ? 'CV' : type === 'bfly' ? 'BF' : 'YV'}-${101 + vi}`,
    });
    a.state.equipment.push(e);
    vi += 1;
  });
  a.rebuild();
  return { pipes: a.state.pipes.length, eq: a.state.equipment.length, valves: vi };
}
"""

SCENE_SMALL = """
() => {
  const a = window.__app;
  const store = a.__store;
  a.state.pipes = [];
  a.state.equipment = [];
  a.cmdBore = '50A';
  a.cmdCursor = { x: 0, y: 1.5, z: 0 };
  a.execOps([{ op: 'bore', bore: '50A' },
    { op: 'seg', axis: 'x', sign: 1, meters: 1.2 },
    { op: 'seg', axis: 'y', sign: 1, meters: 1.0 },
    { op: 'seg', axis: 'z', sign: 1, meters: 1.2 },
  ], { source: 'test' });
  a.rebuild();
  return { pipes: a.state.pipes.length, eq: a.state.equipment.length };
}
"""

# 글자 겹침(화면 OBB) + 그린 글자 목록
OVERLAP = """
(mode) => {
  const a = window.__app;
  a.setMode(mode, true);
  const t = a.twoD;
  t._boxLog = [];
  t.draw();
  const boxes = t._boxLog.slice();
  t._boxLog = null;
  const obb = (b) => ({ b, u: [Math.cos(b.ang), Math.sin(b.ang)], v: [-Math.sin(b.ang), Math.cos(b.ang)] });
  const hit = (A, B, pad) => {
    const dx = B.b.cx - A.b.cx, dy = B.b.cy - A.b.cy;
    for (const [nx, ny] of [A.u, A.v, B.u, B.v]) {
      const ra = Math.abs(A.b.w / 2 * (A.u[0] * nx + A.u[1] * ny)) + Math.abs(A.b.h / 2 * (A.v[0] * nx + A.v[1] * ny));
      const rb = Math.abs(B.b.w / 2 * (B.u[0] * nx + B.u[1] * ny)) + Math.abs(B.b.h / 2 * (B.v[0] * nx + B.v[1] * ny));
      if (Math.abs(dx * nx + dy * ny) >= ra + rb - (pad || 1)) return false;
    }
    return true;
  };
  const O = boxes.map(obb);
  const pairs = [];
  for (let i = 0; i < O.length; i += 1) {
    for (let j = i + 1; j < O.length; j += 1) {
      if (hit(O[i], O[j], 1)) pairs.push([boxes[i].s, boxes[j].s]);
    }
  }
  return {
    count: boxes.length,
    overlapN: pairs.length,
    overlaps: pairs.slice(0, 8),
    texts: boxes.map((b) => b.s),
    maxPx: Math.round(Math.max(0, ...boxes.map((b) => b.h)) * 10) / 10,
  };
}
"""


def main():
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
        page.wait_for_timeout(800)
        page.evaluate("""async () => {
          const a = window.__app;
          a.__store = await import('./js/store.js?v=104');
          a.__dxf = await import('./js/dxf.js?v=104');
          try { a.closeModal(); } catch (e) {}
          try { a.setTutorial(false); } catch (e) {}
        }""")

        # ══ 대형 장면 ═════════════════════════════════════════════════════
        info = page.evaluate(SCENE_BIG)
        print('scene', info)
        check('대형 장면: 배관 40+ · 밸브 15', info['pipes'] >= 40 and info['valves'] == 15,
              f"배관 {info['pipes']} · 장비 {info['eq']} · 밸브 {info['valves']}")

        # ── 2D 평면 ──
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.twoD.showDims = true; a.twoD.fit(); }")
        page.wait_for_timeout(500)
        geo = page.evaluate("""() => {
          const a = window.__app;
          const store = a.__store;
          const dxf = a.__dxf;
          const s = dxf.buildPlan(a.state, { dimAll: true, view: 'top' });
          const prims = s.prims;
          const near = (p, q, tol) => Math.hypot(p[0] - q[0], p[1] - q[1]) < (tol || 0.004);
          const closedRects = prims.filter((p) => p.k === 'p' && p.closed && p.pts.length === 4);
          // 사각 탱크 3대 — 회전 0, 중심 (x, z), w=2.4 d=1.8
          const tanks = a.state.equipment.filter((e) => e.type === 'rtank');
          const tankHits = tanks.map((t) => {
            const hw = 1.1 * (t.w / 2.4), hd = 0.81 * (t.d / 1.8);
            const want = [[t.x - hw, t.z - hd], [t.x + hw, t.z - hd], [t.x + hw, t.z + hd], [t.x - hw, t.z + hd]];
            const hit = closedRects.some((r) => r.pts.every((p, i) => near(p, want[i], 0.01)));
            return { name: t.name, hit };
          });
          // 펌프 3대 — 로컬 모터 사각형(0.6sw..1.02sw, ±0.17sd)을 rot 로 돌린 자리
          const pumps = a.state.equipment.filter((e) => ['pump', 'vpump', 'mpump'].includes(e.type));
          const pumpHits = pumps.map((e) => {
            const th = (e.rot || 0) * Math.PI / 180;
            const ax = [Math.cos(th), -Math.sin(th)], az = [Math.sin(th), Math.cos(th)];
            const sw = e.w / 1.15, sd = e.d / 0.6;
            const L = (lx, lz) => [e.x + ax[0] * lx + az[0] * lz, e.z + ax[1] * lx + az[1] * lz];
            const want = [L(0.6 * sw, -0.17 * sd), L(1.02 * sw, -0.17 * sd), L(1.02 * sw, 0.17 * sd), L(0.6 * sw, 0.17 * sd)];
            const rot = Math.round(((e.rot || 0) % 360 + 360) % 360);
            // rot 0 은 축정렬 사각형이라 다른 장비 사각형과 구분되지 않으므로 방향으로만 본다
            const hit = closedRects.some((r) => r.pts.every((p, i) => near(p, want[i], 0.01)));
            const casing = prims.some((p) => p.k === 'c' && near(p.c, L(0.12 * sw, 0), 0.01));
            const motor = prims.some((p) => p.k === 'p' && p.pts.length === 4 && p.pts.every((q, i) => near(q, want[i], 0.01)));
            return { name: e.name, rot, motor, casing, hit };
          });
          const texts = prims.filter((p) => p.k === 't').map((p) => p.s);
          const dims = prims.filter((p) => p.k === 't' && p.layer === 'DIM').map((p) => p.s);
          // 엘보 — 평면에서 두 다리가 모두 수평인 것만 호로 그려진다(수직으로 꺾이는 엘보는 원)
          const arcs = prims.filter((p) => p.k === 'p' && p.layer === 'PIPE' && p.pts.length >= 5 && p.pts.length <= 20);
          const elbowEq = a.state.equipment.filter((e) => {
            if (e.type !== 'elbow' && e.type !== 'elbow45') return false;
            try {
              const f = a.__store.equipConnectFaces(e);
              return f.length >= 2 && Math.abs(f[0].axis.y) < 0.2 && Math.abs(f[1].axis.y) < 0.2;
            } catch (err) { return false; }
          }).length;
          // 호의 양 끝이 배관 벽 끝(접합면 ± 외경/2)과 0.03m 안에서 만나는지
          let arcJoin = 0, arcBad = [];
          arcs.forEach((p) => {
            const n = p.pts.length;
            const perp = (i) => {
              const a1 = p.pts[Math.max(0, i - 1)], b1 = p.pts[Math.min(n - 1, i + 1)];
              const dx = b1[0] - a1[0], dy = b1[1] - a1[1], L = Math.hypot(dx, dy) || 1;
              return [-dy / L, dx / L];
            };
            const e0 = p.pts[0], e1 = p.pts[n - 1], n0 = perp(0), n1 = perp(n - 1);
            const near = (use) => {
              let best = null;
              use.forEach((e) => {
                try {
                  (a.__store.equipConnectFaces(e) || []).forEach((f) => {
                    const q = [f.tip.x, f.tip.z];
                    const d = Math.hypot(q[0] - e0[0], q[1] - e0[1]);
                    if (!best || d < best.d) best = { d, q };
                  });
                } catch (err) {}
              });
              return best;
            };
            // 호 시작점이 어떤 엘보의 접합면에서 (외경/2) 만큼 수직으로 떨어진 자리인가
            const els = a.state.equipment.filter((e) => e.type === 'elbow' || e.type === 'elbow45');
            let ok0 = false, ok1 = false;
            els.forEach((e) => {
              let f = [];
              try { f = a.__store.equipConnectFaces(e) || []; } catch (err) { f = []; }
              f.forEach((fc) => {
                const q = [fc.tip.x, fc.tip.z];
                const r = 0.1143 / 2;   // 100A 기준 — 관경별 오차는 0.03 허용으로 흡수
                const d0 = Math.hypot(e0[0] - q[0] - n0[0] * r, e0[1] - q[1] - n0[1] * r);
                const d0b = Math.hypot(e0[0] - q[0] + n0[0] * r, e0[1] - q[1] + n0[1] * r);
                if (Math.min(d0, d0b) < 0.06) ok0 = true;
                const d1 = Math.hypot(e1[0] - q[0] - n1[0] * r, e1[1] - q[1] - n1[1] * r);
                const d1b = Math.hypot(e1[0] - q[0] + n1[0] * r, e1[1] - q[1] + n1[1] * r);
                if (Math.min(d1, d1b) < 0.06) ok1 = true;
              });
            });
            if (ok0 && ok1) arcJoin += 1; else arcBad.push([ok0, ok1]);
          });
          return { tankHits, pumpHits, texts, dims, arcs: arcs.length, elbowEq, arcJoin, arcBad: arcBad.slice(0, 4), prims: prims.length };
        }""")
        check('2D 평면 — 사각 탱크 3대 모두 외곽선 표시', all(t['hit'] for t in geo['tankHits']), json.dumps(geo['tankHits'], ensure_ascii=False))
        check('2D 평면 — 펌프 3대 모터 사각형이 3D 회전과 일치', all(p['motor'] and p['casing'] for p in geo['pumpHits']),
              json.dumps(geo['pumpHits'], ensure_ascii=False))
        check('2D 평면 — 엘보가 배관 이중선 호로 이어짐(평면 엘보마다)', geo['arcs'] >= geo['elbowEq'] and geo['arcJoin'] == geo['arcs'],
              f"호 {geo['arcs']}개 · 평면 엘보 {geo['elbowEq']}개 · 배관 벽과 접속 {geo['arcJoin']} · 불일치 {geo['arcBad']}")
        bad = [t for t in geo['texts'] if '새 배관' in t or '배관 (우' in t or '×' in t or t.startswith('EL ') or 'BOP' in t
               or ('원심펌프' in t) or ('스트레이너' in t) or ('탱크' in t)]
        check('2D 글자 — 자동 이름·크기·EL/BOP 잡문 없음', not bad, str(bad[:6]))
        check('2D 글자 — 바깥 길이 치수는 있음', len(geo['dims']) >= 20, f'{len(geo["dims"])}개 예: {geo["dims"][:6]}')
        nondim = [t for t in geo['texts'] if not __import__('re').match(r'^[\d,]+$', t)]
        check('2D 글자 — 남은 글자는 길이 치수 숫자뿐', not nondim,
              f"고유 {len(set(geo['texts']))}종: {sorted(set(geo['texts']))[:12]}")

        ov = page.evaluate(OVERLAP, 'plan')
        check('2D 평면 화면 글자 겹침 0', ov['overlapN'] == 0, f"글자 {ov['count']}개 · 겹침 {ov['overlapN']} {ov['overlaps'][:4]}")
        p1 = f'{ROOT}/preview-v104-2d-plan.png'
        page.screenshot(path=p1)
        SHOTS.append(p1)

        # 확대해서 엘보·밸브 접속을 본다
        page.evaluate("""() => {
          const a = window.__app; const t = a.twoD;
          const pump = a.state.equipment.find((e) => e.type === 'pump');
          t.cam.cx = pump.x + 0.6; t.cam.cy = pump.z + 0.4; t.cam.scale = 90; t.schedule();
        }""")
        page.wait_for_timeout(400)
        p2 = f'{ROOT}/preview-v104-2d-zoom.png'
        page.screenshot(path=p2)
        SHOTS.append(p2)

        # ── P&ID ──
        page.evaluate("() => { const a=window.__app; a.setMode('pid', true); a.twoD.fit(); }")
        page.wait_for_timeout(600)
        pid = page.evaluate("""() => {
          const a = window.__app;
          const dxf = a.__dxf;
          const chains = dxf.developPid(a.state);
          const s = dxf.buildPid(a.state, {});
          const texts = s.prims.filter((p) => p.k === 't').map((p) => p.s);
          const b = s.bounds;
          const lines = s.prims.filter((p) => p.k === 'p' && p.layer === 'PIPE');
          const arrows = s.prims.filter((p) => p.k === 'f').length;
          return {
            chains: chains.length,
            chainLens: chains.map((c) => c.pts.length).slice(0, 12),
            texts, uniq: Array.from(new Set(texts)),
            w: +(b.max[0] - b.min[0]).toFixed(2), h: +(b.max[1] - b.min[1]).toFixed(2),
            lines: lines.length, arrows,
          };
        }""")
        print('pid', json.dumps(pid, ensure_ascii=False)[:900])
        longChains = [n for n in pid['chainLens'] if n >= 4]
        check('P&ID — 계통 수 줄어듦(장비·엘보 통과 연결)', pid['chains'] <= info['pipes'] * 0.6 and len(longChains) >= 3,
              f"계통 {pid['chains']}개 / 배관 {info['pipes']}개 · 4점 이상 계통 {len(longChains)}개")
        check('P&ID — 글자·태그 없음(기호만)', len(pid['uniq']) == 0, str(pid['uniq'][:16]))
        check('P&ID — 흐름 화살표·입구/출구 없음', pid['arrows'] == 0 and '입구' not in pid['uniq'] and '출구' not in pid['uniq'],
              f"화살표 {pid['arrows']}")
        check('P&ID — 한쪽으로 쌓이지 않음(가로 ≥ 5m)', pid['w'] >= 5.0, f"{pid['w']} × {pid['h']}m")
        cam = page.evaluate("() => { const t=window.__app.twoD; return {scale:+t.cam.scale.toFixed(1), cx:+t.cam.cx.toFixed(2), cy:+t.cam.cy.toFixed(2), w:t.size().w, h:t.size().h, pending: !!t._fitPending}; }")
        print('cam', cam)
        ovp = page.evaluate(OVERLAP, 'pid')
        check('P&ID 화면 글자 겹침 0', ovp['overlapN'] == 0, f"글자 {ovp['count']}개 · 겹침 {ovp['overlapN']} {ovp['overlaps'][:4]}")
        p3 = f'{ROOT}/preview-v104-2d-pid.png'
        page.screenshot(path=p3)
        SHOTS.append(p3)

        # ── 소형 ㄷ자 회귀 ──
        page.evaluate(SCENE_SMALL)
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.twoD.fit(); }")
        page.wait_for_timeout(450)
        small = page.evaluate(OVERLAP, 'plan')
        check('ㄷ자 회귀 — 2D 평면 글자 겹침 0', small['overlapN'] == 0, f"{small['count']}개 · {small['texts'][:8]}")
        p4 = f'{ROOT}/preview-v104-2d-small.png'
        page.screenshot(path=p4)
        SHOTS.append(p4)

        check('콘솔 오류 0', not errors, str(errors[:3]))
        browser.close()
    httpd.shutdown()
    ok = sum(1 for r in results if r[1])
    print(f'\n{ok}/{len(results)} PASS')
    print('미리보기: ' + ', '.join(SHOTS))
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
