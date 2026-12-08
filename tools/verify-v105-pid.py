#!/usr/bin/env python3
"""v105 검증 — 이지배관 P&ID를 '2D 평면 그대로의 단선 + 기호'로 전면 재작성.

사용자 지시(2026-12-08):
  · "2d를 그냥 선으로 바꾸고 기호만 넣으면 되는데 이게 뭐야"
  · "이렇게 선이랑 기호 장비만 그리면 되는데"
  · "Iso는 두꺼운 관으로 p&id만 선으로 그리고"

검사:
 ① P&ID 배관이 2D 평면(X-Z)과 **같은 자리** — 배관마다 점 좌표 일치 · 도면 중심 일치
 ② 배관은 단선 — PIPE 레이어에 thick(두꺼운 관)·중심선 없음 · 라이저는 작은 원
 ③ 장비 기호 — 탱크 원·사각 외곽 + 맨홀, 펌프 원 + 토출선, 열교환기 외곽 + 코일, 자리·크기 일치
 ④ 글자·화살표 0 — TEXT 프리미티브 없음 · 채움 화살촉 없음
 ⑤ 엘보·티 — 접합면까지 선이 이어짐(끊김 0)
 ⑥ 2D 평면 회귀 — v104 그대로(글자는 길이 치수뿐)
 ⑦ DXF 내보내기 — P&ID 도면이 ENTITIES에 TEXT 0 · 선/원으로 나감
 ⑧ 390×844 화면 · 콘솔 오류 0
"""
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8831
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = os.environ.get('EASYPIPE_VER', '105')
VER_IS_105 = (VER == '105')
OUT = '/workspace/shots-v105'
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
        page.wait_for_timeout(800)
        page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
        }}""")

        info = page.evaluate(SCENE_BIG)
        print('scene', info)
        check('대형 장면(탱크 3·펌프 3·열교환기 1·배관 40+)', info['pipes'] >= 40 and info['valves'] == 15,
              f"배관 {info['pipes']} · 장비 {info['eq']} · 밸브 {info['valves']}")

        page.evaluate("(v) => { window.__easypipeVer = v; }", VER)
        geo = page.evaluate("""() => {
          const a = window.__app;
          const dxf = a.__dxf;
          const VER = window.__easypipeVer;
          const st = a.state;
          const pid = dxf.buildPid(st, { dimAll: VER !== '105' });
          const plan = dxf.buildPlan(st, { dimAll: false, view: 'top' });
          const near = (p, q, tol) => Math.hypot(p[0] - q[0], p[1] - q[1]) <= (tol || 0.002);
          const proj = (pipe) => {
            const q3 = (pipe.points || []).filter((q) => q && Number.isFinite(q.x));
            const want = [];
            q3.forEach((q) => {
              const p = [q.x, q.z];
              const last = want[want.length - 1];
              if (last && Math.hypot(p[0] - last[0], p[1] - last[1]) < 0.002) return;
              want.push(p);
            });
            let L = 0;
            for (let i = 1; i < want.length; i += 1) L += Math.hypot(want[i][0] - want[i - 1][0], want[i][1] - want[i - 1][1]);
            return { want, L };
          };

          // ① 배관마다 P&ID 폴리라인 점이 2D 평면 투영과 같은가
          const polys = pid.prims.filter((p) => p.k === 'p' && p.layer === 'PIPE');
          const pipes = st.pipes.map((pipe) => {
            const { want, L } = proj(pipe);
            if (L < 0.02) return { id: pipe.id, skip: true };
            const hit = polys.some((pl) => pl.pts.length === want.length && pl.pts.every((q, i) => near(q, want[i])));
            return { id: pipe.id, n: want.length, hit };
          });
          // 라이저(위로만 선 배관) — 평면도처럼 작은 원
          const risers = st.pipes.filter((pipe) => proj(pipe).L < 0.02);
          const riserOk = risers.filter((pipe) => {
            const c = proj(pipe).want[0];
            return pid.prims.some((p) => p.k === 'c' && p.layer === 'PIPE' && near(p.c, c, 0.02));
          }).length;

          // ② 단선
          // v106 — 굵은 선 검사는 **배관 레이어**만(펌프 볼류트 원은 기호라 굵기가 있다)
          const thick = pid.prims.filter((p) => p.thick && (VER === '105' || p.layer === 'PIPE')).length;
          const centerLine = pid.prims.filter((p) => p.layer === 'PIPE-CENTER').length;
          // ④ 글자·화살표
          const texts = pid.prims.filter((p) => p.k === 't').length;
          // v106 — 치수 화살촉(채움)은 정상 · 그 밖의 채움(흐름 화살표)은 없어야 한다
          const fills = pid.prims.filter((p) => p.k === 'f' && (VER === '105' || p.layer !== 'DIM')).length;
          // v106부터 P&ID에도 **바깥 길이 치수**가 들어간다 — 글자는 DIM 숫자뿐이어야 한다.
          const stray = pid.prims.filter((p) => p.k === 't' && (p.layer !== 'DIM' || !/^[\d,]+$/.test(p.s))).length;

          // ③ 장비 기호 자리·크기
          const eqs = st.equipment.filter((e) => ['tank','stank','rtank','pump','vpump','mpump','hx'].includes(e.type));
          const circles = pid.prims.filter((p) => p.k === 'c');
          const rects = pid.prims.filter((p) => p.k === 'p' && p.closed && p.pts.length === 4);
          const eqHits = eqs.map((e) => {
            const c = [e.x, e.z];
            const at = rects.some((r) => {
              const xs = r.pts.map((q) => q[0]), zs = r.pts.map((q) => q[1]);
              const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cz = (Math.min(...zs) + Math.max(...zs)) / 2;
              const wr = Math.max(...xs) - Math.min(...xs), dr = Math.max(...zs) - Math.min(...zs);
              return Math.hypot(cx - c[0], cz - c[1]) < 0.02 && Math.abs(wr - e.w) < 0.05 && Math.abs(dr - e.d) < 0.05;
            });
            const circ = circles.some((p) => Math.hypot(p.c[0] - c[0], p.c[1] - c[1]) < Math.max(0.12, Math.min(e.w, e.d) * 0.4));
            return { type: e.type, name: e.name, rect: at, circ };
          });
          const manhole = st.equipment.filter((e) => ['tank','stank','rtank'].includes(e.type)).map((e) => {
            const rr = Math.min(e.w, e.d) / 2;
            const small = circles.some((p) => p.r < rr * 0.6 && Math.hypot(p.c[0] - e.x, p.c[1] - e.z) < rr);
            return { name: e.name, small };
          });
          const zig = pid.prims.filter((p) => p.k === 'p' && !p.closed && p.pts.length >= 9).length;
          // 펌프 토출선 — 볼류트 원에서 흡입 반대쪽(로컬 -Z)으로 뻗은 선
          const pumpsOk = st.equipment.filter((e) => ['pump','vpump','mpump'].includes(e.type)).map((e) => {
            const vr = Math.max(0.1, Math.min(0.20 * (e.d / 0.6), 0.30));
            const th = (e.rot || 0) * Math.PI / 180;
            const ax = [Math.cos(th), -Math.sin(th)], az = [Math.sin(th), Math.cos(th)];
            const L = (lx, lz) => [e.x + ax[0] * lx + az[0] * lz, e.z + ax[1] * lx + az[1] * lz];
            const lx = 0.12 * (e.w / 1.15);
            const a0 = e.type === 'pump' ? L(lx, -vr) : L(Math.min(e.w, e.d) * 0.42, 0);
            // v106 — 펌프는 2D 평면과 같은 그림 · v105는 로컬 -Z 토출선
            const line = VER !== '105' ? (() => {
              const plan = dxf.buildPlan(a.state, { view: 'top', dimAll: false });
              const key = (p) => (p.k === 'l' ? `l${p.a}${p.b}`
                : (p.k === 'p' || p.k === 'f') ? `${p.k}${JSON.stringify(p.pts)}`
                  : `${p.k}${p.c}${p.r && p.r.toFixed(3)}`);
              const near = (prim, e2) => {
                const r = Math.max(e2.w, e2.d) * 0.9;
                const pts = prim.k === 'l' ? [prim.a, prim.b] : prim.k === 'c' || prim.k === 'a' ? [prim.c] : prim.pts || [];
                return pts.some((q) => Math.hypot(q[0] - e2.x, q[1] - e2.z) <= r);
              };
              const A = pid.prims.filter((p) => p.layer === 'EQUIP' && near(p, e)).map(key).sort().join('|');
              const B = plan.prims.filter((p) => p.layer === 'EQUIP' && near(p, e)).map(key).sort().join('|');
              return A === B && A.length > 0;
            })() : pid.prims.some((p) => p.k === 'l'
              && Math.hypot(p.a[0] - a0[0], p.a[1] - a0[1]) < 0.04
              && Math.hypot(p.b[0] - a0[0], p.b[1] - a0[1]) > 0.15);
            return { name: e.name, line };
          });

          // ⑤ 엘보·티 — 접합면에 선 끝이 닿는가
          const ends = [];
          pid.prims.forEach((p) => {
            if (p.k === 'l' && p.layer === 'PIPE') ends.push(p.a, p.b);
            if (p.k === 'p' && p.layer === 'PIPE') ends.push(p.pts[0], p.pts[p.pts.length - 1]);
          });
          const joints = st.equipment.filter((e) => ['elbow','elbow45','tee'].includes(e.type));
          let joinOk = 0; const joinBad = [];
          joints.forEach((e) => {
            let faces = [];
            try { faces = a.__store.equipConnectFaces(e) || []; } catch (err) { faces = []; }
            if (faces.length < 2) return;
            const okAll = faces.every((f) => ends.some((q) => Math.hypot(q[0] - f.tip.x, q[1] - f.tip.z) < 0.03));
            if (okAll) joinOk += 1; else joinBad.push(e.name);
          });

          const b1 = pid.bounds, b2 = plan.bounds;
          const c1 = [(b1.min[0] + b1.max[0]) / 2, (b1.min[1] + b1.max[1]) / 2];
          const c2 = [(b2.min[0] + b2.max[0]) / 2, (b2.min[1] + b2.max[1]) / 2];
          return {
            pipeN: pipes.length, pipeHit: pipes.filter((p) => p.hit).length,
            pipeMiss: pipes.filter((p) => p.hit === false).slice(0, 4),
            riserN: risers.length, riserOk, thick, centerLine, texts, fills, stray,
            eqHits, manhole, zig, pumpsOk,
            jointN: joints.length, joinOk, joinBad: joinBad.slice(0, 4),
            centerPid: c1.map((v) => +v.toFixed(2)), centerPlan: c2.map((v) => +v.toFixed(2)),
            boxPid: [+b1.min[0].toFixed(2), +b1.min[1].toFixed(2), +b1.max[0].toFixed(2), +b1.max[1].toFixed(2)],
            boxPlan: [+b2.min[0].toFixed(2), +b2.min[1].toFixed(2), +b2.max[0].toFixed(2), +b2.max[1].toFixed(2)],
            prims: pid.prims.length,
          };
        }""")
        print(json.dumps({k: v for k, v in geo.items() if k not in ('eqHits',)}, ensure_ascii=False)[:1500])
        check('P&ID 배관이 2D 평면과 같은 자리(점 좌표 일치)',
              geo['pipeHit'] + geo['riserN'] == geo['pipeN'] and not geo['pipeMiss'],
              f"{geo['pipeHit']}/{geo['pipeN'] - geo['riserN']} · 라이저 {geo['riserN']} · 불일치 {geo['pipeMiss']}")
        check('P&ID 도면 중심 = 2D 평면 중심', 
              abs(geo['centerPid'][0] - geo['centerPlan'][0]) < 0.1 and abs(geo['centerPid'][1] - geo['centerPlan'][1]) < 0.1,
              f"P&ID {geo['centerPid']} · 평면 {geo['centerPlan']} · 크기 P&ID {geo['boxPid']} / 평면 {geo['boxPlan']}")
        check('라이저(위로만 선 배관)는 작은 원', geo['riserOk'] == geo['riserN'], f"{geo['riserOk']}/{geo['riserN']}")
        check('배관은 단선(두꺼운 관·중심선 없음)', geo['thick'] == 0 and geo['centerLine'] == 0,
              f"thick {geo['thick']} · PIPE-CENTER {geo['centerLine']}")
        if VER == '105':
            check('글자 0 · 화살촉 0', geo['texts'] == 0 and geo['fills'] == 0, f"text {geo['texts']} · fill {geo['fills']}")
        else:   # v106 — 길이 치수는 남기고 잡문 0 · 채움 화살촉 0
            check('글자는 길이 치수뿐 · 잡문 0', geo['texts'] > 0 and geo['stray'] == 0 and geo['fills'] == 0,
                  f"text {geo['texts']} · 잡문 {geo['stray']} · fill {geo['fills']}")
        check('장비 기호(원·사각)가 2D 평면 자리·크기와 일치',
              all(v['rect'] or v['circ'] for v in geo['eqHits']),
              json.dumps([v for v in geo['eqHits'] if not (v['rect'] or v['circ'])], ensure_ascii=False)[:300])
        check('탱크 기호에 맨홀 원', all(m['small'] for m in geo['manhole']), json.dumps(geo['manhole'], ensure_ascii=False))
        check('펌프 기호에 토출선' if VER == '105' else '펌프 기호 = 2D 평면과 같은 그림',
              all(p['line'] for p in geo['pumpsOk']), json.dumps(geo['pumpsOk'], ensure_ascii=False)[:260])
        check('열교환기 지그재그 코일', geo['zig'] >= 1, f"지그재그 {geo['zig']}개")
        check('엘보·티 — 접합면까지 선이 이어짐', geo['joinOk'] == geo['jointN'] and geo['jointN'] > 0,
              f"{geo['joinOk']}/{geo['jointN']} · 끊김 {geo['joinBad']}")

        # ── 화면: 2D 평면 ↔ P&ID 를 같은 배율로 ─────────────────────────
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.twoD.showDims = false; a.twoD.fit(); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(600)
        cam = page.evaluate("() => { const t=window.__app.twoD; return {scale: t.cam.scale, cx: t.cam.cx, cy: t.cam.cy}; }")
        p_plan = f'{OUT}/10-plan-top.png'
        page.screenshot(path=p_plan)
        page.evaluate("""(c) => { const a=window.__app; a.setMode('pid', true);
          const t=a.twoD; t.cam.scale=c.scale; t.cam.cx=c.cx; t.cam.cy=c.cy; t.schedule(); a.toast('', {timeout:1}); }""", cam)
        page.wait_for_timeout(600)
        p_pid = f'{OUT}/11-pid.png'
        page.screenshot(path=p_pid)
        page.evaluate("() => { window.__app.twoD.fit(); }")
        page.wait_for_timeout(500)
        p_pid_fit = f'{OUT}/12-pid-fit.png'
        page.screenshot(path=p_pid_fit)

        # 확대 컷 — 펌프 접속부
        page.evaluate("""() => { const a=window.__app; const t=a.twoD;
          const p = a.state.equipment.find((e) => e.type === 'pump');
          t.cam.cx = p.x + 1.2; t.cam.cy = p.z + 0.8; t.cam.scale = 95; t.schedule(); }""")
        page.wait_for_timeout(500)
        p_zoom_pid = f'{OUT}/13-pid-zoom.png'
        page.screenshot(path=p_zoom_pid)
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); }")
        page.wait_for_timeout(400)
        page.evaluate("""() => { const a=window.__app; const t=a.twoD;
          const p = a.state.equipment.find((e) => e.type === 'pump');
          t.cam.cx = p.x + 1.2; t.cam.cy = p.z + 0.8; t.cam.scale = 95; t.schedule(); }""")
        page.wait_for_timeout(500)
        p_zoom_plan = f'{OUT}/14-plan-zoom.png'
        page.screenshot(path=p_zoom_plan)

        # 탱크·열교환기 확대(P&ID)
        page.evaluate("""() => { const a=window.__app; a.setMode('pid', true); const t=a.twoD;
          const e = a.state.equipment.find((x) => x.type === 'hx');
          t.cam.cx = e.x; t.cam.cy = e.z; t.cam.scale = 80; t.schedule(); }""")
        page.wait_for_timeout(500)
        p_hx_pid = f'{OUT}/15-pid-hx.png'
        page.screenshot(path=p_hx_pid)

        # ── P&ID에서 그리기: 좌표가 평면과 같은 규칙인가 ────────────────
        drawOk = page.evaluate(f"""async () => {{
          const a = window.__app;
          const store = await import('./js/store.js?v={VER}');
          a.state.pipes = []; a.state.equipment = [];
          a.rebuild();
          a.setMode('pid', true);
          const t = a.twoD;
          t.el = 1.5;
          t.commitSegment({{ u: 0, v: 0, wy: 1.5 }}, {{ u: 2, v: 0, wy: 1.5 }});
          const p = a.state.pipes[a.state.pipes.length - 1];
          const q = p ? p.points : [];
          const back = t.fromWorld({{ x: 1.0, y: 1.5, z: 3.0 }});
          const fwd = t.toWorld({{ u: 0, v: 0, wy: 1.5 }});
          return {{
            n: q.length,
            a: q[0] ? [q[0].x, q[0].y, q[0].z] : null,
            b: q[1] ? [q[1].x, q[1].y, q[1].z] : null,
            back: [back.u, back.v, back.wy], fwd: [fwd.x, fwd.y, fwd.z],
          }};
        }}""")
        print('draw', drawOk)
        okDraw = (drawOk['a'] == [0, 1.5, 0] and drawOk['b'] == [2, 1.5, 0]
                  and drawOk['back'][:3] == [1, 3, 1.5] and drawOk['fwd'] == [0, 1.5, 0])
        check('P&ID에서 그린 배관 = 평면과 같은 X-Z 자리(높이 EL 1.5)', okDraw, json.dumps(drawOk, ensure_ascii=False))

        # ── 2D 평면 회귀(v104 그대로) ─────────────────────────────────
        page.evaluate(SCENE_BIG)
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.twoD.fit(); }")
        page.wait_for_timeout(450)
        reg = page.evaluate("""() => {
          const a = window.__app;
          const s = a.__dxf.buildPlan(a.state, { dimAll: true, view: 'top' });
          const prims = s.prims;
          const texts = prims.filter((p) => p.k === 't').map((p) => p.s);
          const dims = prims.filter((p) => p.k === 't' && p.layer === 'DIM').map((p) => p.s);
          const bad = texts.filter((t) => !/^[\\d,]+$/.test(t));
          const thickDouble = prims.filter((p) => p.k === 'p' && p.layer === 'PIPE').length;
          const center = prims.filter((p) => p.layer === 'PIPE-CENTER').length;
          return { texts: texts.length, dims: dims.length, bad: bad.slice(0, 6), thickDouble, center };
        }""")
        check('2D 평면 회귀 — 글자는 길이 치수뿐 · 이중선·중심선 그대로',
              not reg['bad'] and reg['dims'] >= 20 and reg['center'] > 0 and reg['thickDouble'] > 50,
              f"글자 {reg['texts']} · 치수 {reg['dims']} · 잡문 {reg['bad']} · PIPE {reg['thickDouble']} · 중심선 {reg['center']}")

        # ── DXF 내보내기 (P&ID) ──────────────────────────────────────
        dxf = page.evaluate("""() => {
          const a = window.__app;
          const VER = window.__easypipeVer;
          const s = a.__dxf.buildPid(a.state, { dimAll: VER !== '105' });
          const txt = a.__dxf.toDXF(s.prims, { title: 'v105-test' });
          const ent = txt.slice(txt.indexOf('ENTITIES'));
          const n = (k) => (ent.match(new RegExp('\\\\n' + k + '\\\\n', 'g')) || []).length;
          return {
            bytes: txt.length, text: n('TEXT'), line: n('LINE'), poly: n('LWPOLYLINE'), circle: n('CIRCLE'),
            head: txt.split('\\n').slice(0, 8),
          };
        }""")
        print('dxf', dxf)
        check('DXF(P&ID) — ENTITIES에 선·폴리라인·원(+길이 치수)으로 출력',
              (dxf['text'] == 0 if VER == '105' else dxf['text'] > 0)
              and (dxf['line'] + dxf['poly'] + dxf['circle']) > 30,
              f"LINE {dxf['line']} · LWPOLYLINE {dxf['poly']} · CIRCLE {dxf['circle']} · TEXT {dxf['text']} · {dxf['bytes']}B")

        # ── 화면 밖으로 넘침 ──────────────────────────────────────────
        ov = page.evaluate("""() => {
          const d = document.documentElement;
          const pad = document.getElementById('twoPad'), bar = document.getElementById('twoBar');
          const R = (e) => { if (!e) return null; const b = e.getBoundingClientRect(); return [Math.round(b.top), Math.round(b.bottom)]; };
          return { overflow: d.scrollWidth - d.clientWidth, pad: R(pad), bar: R(bar) };
        }""")
        check('화면 넘침 0', ov['overflow'] == 0, json.dumps(ov, ensure_ascii=False))
        check('콘솔 오류 0', not errors, str(errors[:3]))
        browser.close()
    httpd.shutdown()
    ok = sum(1 for r in results if r[1])
    print(f'\n{ok}/{len(results)} PASS')
    print('미리보기: ' + ', '.join([p_plan, p_pid, p_pid_fit, p_zoom_pid, p_zoom_plan, p_hx_pid]))
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
