#!/usr/bin/env python3
"""v107 검증 — 이지배관 P&ID: ① 배관이 접합면·노즐까지 끊김 없이 이어짐 ② 펌프 방향 = 2D 평면·3D
③ 바깥 길이 치수 표시 ④ P&ID에서도 하단 보기 전환(평면·정면·측면·좌대각·우대각) + 방향키 바 표시.

사용자 제보(2026-12-08 `33984`·`33986`): **"펌프 방향 또 왜이래 / 그리고 배관도 안 이어져 있고 /
치수는 어디갔어 / 방향키랑 정면 측면은 왜 없고"**

검사:
 ① P&ID 2D 평면과 같은 자리(좌표 일치) — v105 회귀
 ② **끊김 0** — 부속 유로 축을 따라 1cm 간격으로 표본을 잡아 가장 가까운 선(배관·심볼)까지의 거리 ≤ 20mm
 ③ **노즐 접속** — 배관이 물린 장비 노즐 끝이 배관 선과 10mm 이내
 ④ **펌프 방향** — P&ID pump·vpump·mpump 프리미티브가 2D 평면(planBody)과 완전히 같다(0·90·180°)
 ⑤ **치수** — P&ID에 바깥 길이 치수 숫자가 있고(≥15) 글자는 숫자뿐
 ⑥ **보기 5종** — P&ID 평면/정면/측면/좌대각/우대각이 각각 그려지고 서로 다른 도형
 ⑦ **하단 바** — P&ID에서 보기 전환·방향키 바가 보이고, 도구 바·명령창과 겹침 0px
 ⑧ **방향키 동작** — P&ID에서 ←→↑↓ 톡 = 1,000mm 배관이 그려진다
 ⑨ 2D 평면 회귀(치수·이중선·중심선) · 콘솔 오류 0 · 390×844 가로 넘침 0
"""
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8833
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = '107'
OUT = '/workspace/shots-v107'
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


SCENE_BIG = open(os.path.join(ROOT, 'tools', '_scene-big.js')).read()

GAP_JS = r"""
() => {
  const a = window.__app;
  const dxf = a.__dxf;
  const store = a.__store;
  const V = 'top';
  const pid = dxf.buildPid(a.state, { view: V, dimAll: true });
  const P = (q) => [q.x, q.z];
  const segs = [];
  const collect = (prims, layers) => prims.forEach((p) => {
    if (!layers.includes(p.layer)) return;
    if (p.k === 'l') segs.push([p.a, p.b]);
    else if (p.k === 'p' || p.k === 'f') {
      for (let i = 1; i < p.pts.length; i += 1) segs.push([p.pts[i - 1], p.pts[i]]);
      if (p.closed && p.pts.length > 2) segs.push([p.pts[p.pts.length - 1], p.pts[0]]);
    } else if (p.k === 'c') {
      // 원은 24각형으로 근사
      for (let i = 0; i < 24; i += 1) {
        const a0 = (i / 24) * Math.PI * 2, a1 = ((i + 1) / 24) * Math.PI * 2;
        segs.push([[p.c[0] + p.r * Math.cos(a0), p.c[1] + p.r * Math.sin(a0)],
          [p.c[0] + p.r * Math.cos(a1), p.c[1] + p.r * Math.sin(a1)]]);
      }
    } else if (p.k === 'a') {
      const n = 16;
      for (let i = 0; i < n; i += 1) {
        const a0 = p.a0 + ((p.a1 - p.a0) * i) / n, a1 = p.a0 + ((p.a1 - p.a0) * (i + 1)) / n;
        const r0 = p.a0 * Math.PI / 180, r1 = p.a1 * Math.PI / 180;
        segs.push([[p.c[0] + p.r * Math.cos(r0 + ((r1 - r0) * i) / n), p.c[1] + p.r * Math.sin(r0 + ((r1 - r0) * i) / n)],
          [p.c[0] + p.r * Math.cos(r0 + ((r1 - r0) * (i + 1)) / n), p.c[1] + p.r * Math.sin(r0 + ((r1 - r0) * (i + 1)) / n)]]);
        void a0; void a1;
      }
    }
  });
  collect(pid.prims, ['PIPE', 'FITTING', 'EQUIP']);
  const d2 = (p, a0, b0) => {
    const dx = b0[0] - a0[0], dy = b0[1] - a0[1];
    const L2 = dx * dx + dy * dy;
    let t = L2 > 1e-12 ? ((p[0] - a0[0]) * dx + (p[1] - a0[1]) * dy) / L2 : 0;
    t = Math.max(0, Math.min(1, t));
    return Math.hypot(p[0] - (a0[0] + dx * t), p[1] - (a0[1] + dy * t));
  };
  const nearest = (p) => {
    let m = Infinity;
    segs.forEach((s) => { const d = d2(p, s[0], s[1]); if (d < m) m = d; });
    return m;
  };

  // ② 부속 유로 축을 따라 표본 — 접합면 → 심볼 가장자리 구간이 **배관 선**으로 덮였는가
  const fitTypes = ['valve', 'ball', 'check', 'bfly', 'yvalve', 'reducer', 'flange', 'nipple', 'union', 'bellows'];
  const fits = a.state.equipment.filter((e) => fitTypes.includes(e.type));
  const pipeSegs = [];
  pid.prims.forEach((p) => {
    if (p.layer !== 'PIPE') return;
    if (p.k === 'l') pipeSegs.push([p.a, p.b]);
    else if (p.k === 'p') for (let i = 1; i < p.pts.length; i += 1) pipeSegs.push([p.pts[i - 1], p.pts[i]]);
  });
  const nearPipe = (p) => {
    let m = Infinity;
    pipeSegs.forEach((s) => { const d = d2(p, s[0], s[1]); if (d < m) m = d; });
    return m;
  };
  const report = fits.map((e) => {
    let faces = [];
    try { faces = store.equipConnectFaces(e) || []; } catch (err) { faces = []; }
    if (faces.length < 2) return { name: e.name, skip: '면 없음' };
    const p0 = P(faces[0].tip), p1 = P(faces[1].tip);
    const L = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]);
    if (L < 1e-6) return { name: e.name, skip: '수직(투영 0)' };
    const ux = (p1[0] - p0[0]) / L, uy = (p1[1] - p0[1]) / L;
    const cx = (p0[0] + p1[0]) / 2, cy = (p0[1] + p1[1]) / 2;
    // 배관에서 비켜 난 부속(화면은 배관 위로 스냅해 그림)은 보이는 틈이 없다 — 건너뛴다
    if (nearPipe(p0) > 0.03 || nearPipe(p1) > 0.03) return { name: e.name, skip: '배관 밖' };
    const ext = a.__dxf.pidFittingExtent(e);
    const half = L / 2;
    let worst = 0;
    [-1, 1].forEach((sg) => {
      const s0 = ext, s1 = Math.max(ext, half);
      const n = Math.max(2, Math.ceil((s1 - s0) / 0.01));
      for (let i = 0; i <= n; i += 1) {
        const s = s0 + ((s1 - s0) * i) / n;
        const q = [cx + ux * s * sg, cy + uy * s * sg];
        const d = nearPipe(q);
        if (d > worst) worst = d;
      }
    });
    return { type: e.type, name: e.name, face: +L.toFixed(3), ext: +ext.toFixed(3), gap: +worst.toFixed(4) };
  });
  const gaps = report.filter((g) => g.gap != null);
  const bad = gaps.filter((g) => g.gap > 0.02);
  const skipped = report.filter((g) => g.skip);

  // ③ 노즐 접속 — 배관 끝이 노즐 끝에 닿아 있는가
  const pipeEnds = [];
  a.state.pipes.forEach((p) => {
    const q = (p.points || []).filter((v) => v && Number.isFinite(v.x));
    if (q.length) { pipeEnds.push(P(q[0])); pipeEnds.push(P(q[q.length - 1])); }
  });
  const nozzles = [];
  a.state.equipment.forEach((e) => {
    if (['valve','ball','check','bfly','yvalve','reducer','flange','nipple','union','bellows','elbow','elbow45','tee','gauge','thermometer','flow','support','cap'].includes(e.type)) return;
    try {
      (store.equipNozzles(e) || []).forEach((n) => { if (n && n.tip) nozzles.push({ name: e.name, face: n.face || n.dir, p: P(n.tip) }); });
    } catch (err) { /* 무시 */ }
  });
  const nozzleUsed = nozzles.filter((n) => pipeEnds.some((q) => Math.hypot(q[0] - n.p[0], q[1] - n.p[1]) < 0.2));
  const nozzleGaps = nozzleUsed.map((n) => {
    let best = 0, bd = Infinity;
    pipeEnds.forEach((q) => { const d = Math.hypot(q[0] - n.p[0], q[1] - n.p[1]); if (d < bd) { bd = d; best = d; } });
    const lineD = nearest(n.p);
    return { name: n.name, face: n.face, endDist: +bd.toFixed(4), lineDist: +lineD.toFixed(4) };
  });
  const nozzleBad = nozzleGaps.filter((n) => n.lineDist > 0.01);

  return {
    fits: gaps.length, gapBad: bad.slice(0, 6), gapMax: gaps.length ? Math.max(...gaps.map((g) => g.gap)) : null,
    skipped: skipped.length, skippedWhy: skipped.slice(0, 4),
    nozzles: nozzleUsed.length, nozzleBad: nozzleBad.slice(0, 6),
    prims: pid.prims.length,
  };
}
"""

PUMP_JS = r"""
() => {
  const a = window.__app;
  const dxf = a.__dxf;
  const pid = dxf.buildPid(a.state, { view: 'top', dimAll: false });
  const plan = dxf.buildPlan(a.state, { view: 'top', dimAll: false });
  const eqs = a.state.equipment.filter((e) => ['pump', 'vpump', 'mpump'].includes(e.type));
  const near = (p, c, r) => Math.hypot(p[0] - c[0], p[1] - c[1]) <= r;
  const sig = (prims, e) => {
    const r = Math.max(e.w, e.d) * 0.9;
    return prims.filter((p) => {
      if (p.layer !== 'EQUIP') return false;
      if (p.k === 'l') return near(p.a, [e.x, e.z], r) || near(p.b, [e.x, e.z], r);
      if (p.k === 'p' || p.k === 'f') return p.pts.some((q) => near(q, [e.x, e.z], r));
      if (p.k === 'c' || p.k === 'a') return near(p.c, [e.x, e.z], r);
      return false;
    }).map((p) => (p.k === 'l' ? `l ${p.a} ${p.b}`
      : (p.k === 'p' || p.k === 'f') ? `${p.k} ${p.layer} ${JSON.stringify(p.pts)}`
        : p.k === 'c' ? `c ${p.c} ${p.r.toFixed(3)}` : `a ${p.c} ${p.r.toFixed(3)}`));
  };
  return eqs.map((e) => {
    const sp = sig(pid.prims, e);
    const sq = sig(plan.prims, e);
    // 서로 같은 도형 집합인가(순서 무시)
    const A = sp.slice().sort().join('|'), B = sq.slice().sort().join('|');
    return { type: e.type, rot: e.rot || 0, name: e.name, n: sp.length, same: A === B };
  });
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
        page.wait_for_timeout(700)
        page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
        }}""")

        info = page.evaluate(SCENE_BIG)
        print('scene', info)
        check('대형 장면(탱크 3·펌프 3·열교환기 1·배관 40+·밸브 15)',
              info['pipes'] >= 40 and info['valves'] == 15,
              f"배관 {info['pipes']} · 장비 {info['eq']} · 밸브 {info['valves']}")

        # ① 좌표 일치 (v105 회귀)
        geo = page.evaluate(r"""() => {
          const a = window.__app;
          const pid = a.__dxf.buildPid(a.state, { view: 'top', dimAll: true });
          const near = (p, q, tol) => Math.hypot(p[0] - q[0], p[1] - q[1]) <= (tol || 0.002);
          const polys = pid.prims.filter((p) => p.k === 'p' && p.layer === 'PIPE');
          const pipes = a.state.pipes.map((pipe) => {
            const want = [];
            (pipe.points || []).forEach((q) => {
              if (!q || !Number.isFinite(q.x)) return;
              const p = [q.x, q.z];
              const last = want[want.length - 1];
              if (last && near(p, last)) return;
              want.push(p);
            });
            let L = 0;
            for (let i = 1; i < want.length; i += 1) L += Math.hypot(want[i][0] - want[i - 1][0], want[i][1] - want[i - 1][1]);
            if (L < 0.02) return { skip: true };
            // v1.0.22 — P&ID는 엘보 자리에서 배관 끝을 **중심선 교차 꼭짓점**으로 늘인다(엘보 반경만큼).
            //  같은 자리에 그린다는 규칙은 그대로 — 끝점만 배관 방향으로 최대 0.2m 늘어난다.
            const hit = polys.some((pl) => pl.pts.length === want.length
              && pl.pts.every((q, i) => near(q, want[i]) || (i === 0 || i === want.length - 1)
                && Math.hypot(q[0] - want[i][0], q[1] - want[i][1]) <= 0.2));
            return { hit };
          });
          const texts = pid.prims.filter((p) => p.k === 't');
          const bad = texts.filter((p) => p.layer !== 'DIM' || !/^[\d,]+$/.test(p.s));
          return {
            n: pipes.filter((p) => !p.skip).length, hit: pipes.filter((p) => p.hit).length,
            texts: texts.length, bad: bad.slice(0, 5).map((p) => p.s),
            dims: texts.filter((p) => p.layer === 'DIM').length,
            thick: pid.prims.filter((p) => p.thick && p.layer === 'PIPE').length,
            center: pid.prims.filter((p) => p.layer === 'PIPE-CENTER').length,
            fills: pid.prims.filter((p) => p.k === 'f' && p.layer !== 'DIM').length,
          };
        }""")
        print('geo', json.dumps(geo, ensure_ascii=False)[:600])
        check('P&ID 배관이 2D 평면과 같은 자리(점 좌표 일치)', geo['hit'] == geo['n'],
              f"{geo['hit']}/{geo['n']}")
        check('P&ID는 단선(두꺼운 관·중심선 없음)', geo['thick'] == 0 and geo['center'] == 0,
              f"thick {geo['thick']} · center {geo['center']}")

        # ②③ 끊김·노즐
        gap = page.evaluate(GAP_JS)
        print('gap', json.dumps(gap, ensure_ascii=False)[:800])
        check('P&ID 부속 접합면까지 배관이 끊김 없이 이어짐 (표본 1cm · 최대 20mm 이내)',
              not gap['gapBad'] and gap['fits'] >= 8,
              f"부속 {gap['fits']}개 · 최대 틈 {gap['gapMax']}m · 끊김 {gap['gapBad']} · 건너뜀 {gap['skipped']}")
        check('P&ID 장비 노즐 끝과 배관이 이어짐 (10mm 이내)',
              not gap['nozzleBad'], f"노즐 {gap['nozzles']}개 · 끊김 {gap['nozzleBad']}")

        # ④ 펌프 방향
        pumps = page.evaluate(PUMP_JS)
        print('pumps', json.dumps(pumps, ensure_ascii=False)[:700])
        check('P&ID 펌프 기호 = 2D 평면(3D 회전 0·90·180°)과 완전히 같다',
              pumps and all(p['same'] for p in pumps),
              json.dumps(pumps, ensure_ascii=False)[:300])

        # ⑤ 치수
        check('P&ID 바깥 길이 치수 표시 · 글자는 숫자뿐',
              geo['dims'] >= 15 and not geo['bad'] and geo['fills'] == 0,
              f"치수 {geo['dims']}개 · 잡문 {geo['bad']} · 화살촉채움 {geo['fills']}")

        # ⑥ 보기 5종
        views = page.evaluate("""() => {
          const a = window.__app;
          const out = {};
          ['top', 'front', 'side', 'iso-l', 'iso-r'].forEach((v) => {
            const s = a.__dxf.buildPid(a.state, { view: v, dimAll: true });
            const bx = s.bounds;
            out[v] = {
              prims: s.prims.length,
              dims: s.prims.filter((p) => p.layer === 'DIM' && p.k === 't').length,
              pipes: s.prims.filter((p) => p.k === 'p' && p.layer === 'PIPE').length,
              size: [+(bx.max[0] - bx.min[0]).toFixed(2), +(bx.max[1] - bx.min[1]).toFixed(2)],
            };
          });
          return out;
        }""")
        print('views', json.dumps(views, ensure_ascii=False))
        check('P&ID 보기 5종(평면·정면·측면·좌대각·우대각) 모두 그려지고 서로 다르다',
              len({json.dumps(views[k]['size']) for k in views}) == 5
              and all(views[k]['pipes'] > 20 for k in views)
              and views['front']['dims'] > 0 and views['side']['dims'] > 0,
              json.dumps(views, ensure_ascii=False)[:400])

        # ⑦⑧ 화면 — P&ID에서 하단 바
        bar = page.evaluate("""() => {
          const a = window.__app;
          a.setMode('pid', true);
          a.twoD.setView('top');
          a.twoD.fit();
          a.updateTwoBar();
          a.positionTwoPad();
          return new Promise((res) => setTimeout(() => {
            const pad = document.getElementById('twoPad');
            const barEl = document.getElementById('twoBar');
            const cmd = document.getElementById('cmdbar') || document.querySelector('.cmd-bar');
            const r = pad.getBoundingClientRect(), b = barEl.getBoundingClientRect();
            const c = cmd ? cmd.getBoundingClientRect() : null;
            const views = [...document.querySelectorAll('#twoViews [data-view]')].map((x) => ({
              v: x.dataset.view, on: x.classList.contains('active'), w: Math.round(x.getBoundingClientRect().width) }));
            res({
              padShown: getComputedStyle(pad).display !== 'none' && r.height > 20,
              pad: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
              bar: [Math.round(b.left), Math.round(b.top), Math.round(b.width), Math.round(b.height)],
              cmd: c ? [Math.round(c.left), Math.round(c.top), Math.round(c.width), Math.round(c.height)] : null,
              views,
              overflow: document.documentElement.scrollWidth - window.innerWidth,
            });
          }, 350));
        }""")
        print('bar', json.dumps(bar, ensure_ascii=False)[:600])
        overlap = 0
        if bar['cmd']:
            overlap = max(0, min(bar['pad'][1] + bar['pad'][3], bar['cmd'][1]) - max(bar['pad'][1], bar['cmd'][1])) if (
                bar['pad'][1] + bar['pad'][3] > bar['cmd'][1] and bar['pad'][1] < bar['cmd'][1] + bar['cmd'][3]) else 0
        pad_bar_touch = bar['pad'][1] + bar['pad'][3] - bar['bar'][1]
        check('P&ID에서 하단 보기 전환·방향키 바가 보인다',
              bar['padShown'] and len(bar['views']) == 5 and sum(1 for v in bar['views'] if v['w'] > 20) == 5,
              json.dumps(bar, ensure_ascii=False)[:300])
        check('P&ID 하단 바가 도구 바·명령창을 가리지 않는다(겹침 0px)',
              overlap == 0 and abs(pad_bar_touch) <= 12 and bar['overflow'] <= 0,
              f"겹침 {overlap}px · 도구바 간격 {pad_bar_touch}px · 넘침 {bar['overflow']}px")

        page.screenshot(path=f'{OUT}/10-pid-top-bar.png')

        # 방향키로 긋기 — 2D 평면과 **같은 결과**여야 한다
        tap_js = """(mode) => {
          const a = window.__app;
          a.state.pipes = []; a.state.equipment = []; a.rebuild();
          a.twoD.anchor = null; a.twoD.anchor3 = null;
          a.setMode(mode, true); a.twoD.setView('top'); a.twoD.el = 1.5;
          a.twoD.cam.cx = 0; a.twoD.cam.cy = 0; a.twoD.cam.scale = 60; a.twoD.schedule();
          const taps = [...document.querySelectorAll('#twoPad [data-tpdir]')];
          taps[3].click();          // →
          taps[2].click();          // ↓
          const seg = (p) => {
            const q = (p && p.points) || [];
            if (q.length < 2) return null;
            return { dx: +(q[1].x - q[0].x).toFixed(3), dy: +(q[1].y - q[0].y).toFixed(3),
                     dz: +(q[1].z - q[0].z).toFixed(3), y: +q[0].y.toFixed(3) };
          };
          return { n: a.state.pipes.length, s: a.state.pipes.map(seg).filter(Boolean).slice(-2) };
        }"""
        pd_pid = page.evaluate(tap_js, 'pid')
        pd_plan = page.evaluate(tap_js, 'plan')
        print('padDraw pid', pd_pid, 'plan', pd_plan)
        okDraw = (pd_pid['n'] == 2 and len(pd_pid['s']) == 2
                  and abs(pd_pid['s'][0]['dx'] - 1.0) < 0.1 and abs(pd_pid['s'][0]['dz']) < 0.01
                  and abs(pd_pid['s'][1]['dz'] - 1.0) < 0.1 and abs(pd_pid['s'][1]['dx']) < 0.01
                  and abs(pd_pid['s'][0]['y'] - 1.5) < 0.01
                  and pd_pid == pd_plan)
        check('P&ID 방향키 톡 = 1,000mm · 2D 평면과 같은 결과',
              okDraw, f"P&ID {pd_pid} · 평면 {pd_plan}")
        page.evaluate(SCENE_BIG)          # 방향키 시험으로 비운 장면을 되돌린다
        page.wait_for_timeout(300)

        # 보기 전환 버튼 — 정면을 눌러 실제로 정면 P&ID가 그려지는가
        viewsw = page.evaluate("""() => {
          const a = window.__app;
          a.setMode('pid', true);
          const btn = [...document.querySelectorAll('#twoViews [data-view]')].find((b) => b.dataset.view === 'front');
          btn.click();
          return new Promise((res) => setTimeout(() => {
            const s = a.twoD.sheet;
            res({ view: a.twoD.view, mode: a.twoD.mode, sheetView: s && s.view, active: btn.classList.contains('active'),
                  hint: document.getElementById('twoHint').textContent });
          }, 500));
        }""")
        print('viewSwitch', json.dumps(viewsw, ensure_ascii=False))
        check('P&ID에서 정면·측면 버튼이 실제 도면에 반영된다',
              viewsw['sheetView'] == 'front' and viewsw['active'] and 'P&ID' in viewsw['hint'],
              json.dumps(viewsw, ensure_ascii=False)[:260])
        page.screenshot(path=f'{OUT}/11-pid-front.png')

        # 3D · 2D 평면 · P&ID 화면 (같은 배율로 대조)
        def shot(name, mode, view, cam=None, wait=700):
            page.evaluate("(m) => { const a = window.__app; a.setMode(m, true); a.toast('', { timeout: 1 }); }", mode)
            page.wait_for_timeout(350)
            if view:
                page.evaluate("(v) => { window.__app.twoD.setView(v); }", view)
                page.wait_for_timeout(250)
            if cam:
                page.evaluate("""(c) => { const t = window.__app.twoD;
                  t.cam.scale = c.scale; t.cam.cx = c.cx; t.cam.cy = c.cy; t.schedule(); }""", cam)
            else:
                page.evaluate("() => { window.__app.twoD.fit(); }")
            page.wait_for_timeout(wait)
            page.screenshot(path=f'{OUT}/{name}.png')

        shot('12-pid-fit', 'pid', 'top')
        cam = page.evaluate("() => { const t = window.__app.twoD; return { scale: t.cam.scale, cx: t.cam.cx, cy: t.cam.cy }; }")
        shot('13-plan-fit', 'plan', 'top', cam)          # 같은 배율의 2D 평면
        shot('14-pid-same-scale', 'pid', 'top', cam)     # 같은 배율의 P&ID
        # 확대 컷 — 펌프·밸브 접속부
        pump = page.evaluate("() => { const p = window.__app.state.equipment.find((e) => e.type === 'pump'); return { x: p.x, z: p.z }; }")
        zcam = {'scale': 110, 'cx': pump['x'] + 1.5, 'cy': pump['z'] + 1.6}
        shot('15-pid-pump-zoom', 'pid', 'top', zcam)
        shot('16-plan-pump-zoom', 'plan', 'top', zcam)
        # 헤더·밸브 구간 확대
        hcam = {'scale': 95, 'cx': -2.0, 'cy': -4.4}
        shot('18-pid-header-zoom', 'pid', 'top', hcam)
        shot('19-plan-header-zoom', 'plan', 'top', hcam)
        # 정면·측면·대각 P&ID
        shot('11-pid-front', 'pid', 'front')
        shot('20-pid-side', 'pid', 'side')
        shot('21-pid-iso', 'pid', 'iso-r')
        # 3D — 같은 장면
        page.evaluate("() => { const a = window.__app; a.setMode('3d', true); a.toast('', { timeout: 1 }); if (a.fitView) a.fitView(); }")
        page.wait_for_timeout(1100)
        page.screenshot(path=f'{OUT}/17-3d.png')

        # ⑨ 2D 평면 회귀
        page.evaluate("() => { const a = window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.twoD.fit(); }")
        page.wait_for_timeout(450)
        reg = page.evaluate("""() => {
          const a = window.__app;
          const s = a.__dxf.buildPlan(a.state, { dimAll: true, view: 'top' });
          const texts = s.prims.filter((p) => p.k === 't').map((p) => p.s);
          const bad = texts.filter((t) => !/^[\\d,]+$/.test(t));
          return { texts: texts.length, dims: s.prims.filter((p) => p.k === 't' && p.layer === 'DIM').length,
                   bad: bad.slice(0, 5), center: s.prims.filter((p) => p.layer === 'PIPE-CENTER').length,
                   pipe: s.prims.filter((p) => p.k === 'p' && p.layer === 'PIPE').length };
        }""")
        check('2D 평면 회귀 — 글자는 길이 치수뿐 · 이중선·중심선 그대로',
              not reg['bad'] and reg['dims'] >= 20 and reg['center'] > 0 and reg['pipe'] > 50,
              json.dumps(reg, ensure_ascii=False)[:260])

        # DXF(P&ID) — 치수 글자가 함께 나가는가
        dxf = page.evaluate("""() => {
          const a = window.__app;
          const s = a.__dxf.buildPid(a.state, { view: 'top', dimAll: true });
          const txt = a.__dxf.toDXF(s.prims, { title: 'v107-test' });
          const ent = txt.slice(txt.indexOf('ENTITIES'));
          const n = (k) => (ent.match(new RegExp('\\n' + k + '\\n', 'g')) || []).length;
          return { bytes: txt.length, text: n('TEXT'), line: n('LINE'), poly: n('LWPOLYLINE'), circle: n('CIRCLE') };
        }""")
        print('dxf', dxf)
        check('DXF(P&ID) — 선·폴리라인·원 + 치수 글자가 함께 나간다',
              dxf['text'] > 10 and (dxf['line'] + dxf['poly'] + dxf['circle']) > 30,
              json.dumps(dxf, ensure_ascii=False))

        err = [e for e in errors if 'favicon' not in e]
        check('콘솔 오류 0', not err, json.dumps(err[:4], ensure_ascii=False))
        browser.close()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    for n, o, d in results:
        if not o:
            print('FAILED:', n, '—', d)
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
