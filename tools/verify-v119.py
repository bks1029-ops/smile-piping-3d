#!/usr/bin/env python3
"""이지배관 v121 검증 — 45° 경사 배관 끝에 명령창으로 놓는 인라인 부속(티·밸브·레듀샤·플랜지)의 자리.

사용자 제보(2026-12-15 `34406`·`34418`):
  "45도에 티를 그리니까 이렇게 그려지네" / "지우고 다시 그리니까 그려졌어"

원인: `execOps` 가 인라인 부속을 놓을 때 기울기(`spec.dir`)는 45° 를 따라갔으나,
      위치(`spec.x/y/z`)와 커서 전진은 직교 `axis` 한 축으로만 옮겨 대각선에서 비껴 앉았다.

수정 (`js/main.js` execOps 인라인 부속 자리):
  · `putEquip` 이 실제로 쓴 진행 벡터(spec.dir)를 정규화한 `dvDir` 로 위치·커서를 전진
  · `prevDir`·`lastDirV` 도 `dvDir` 로 유지 — 뒤이은 배관·부속도 45° 를 잇는다

검증:
  ① 45° 경사 배관 끝 + 인라인 부속 6종 — 입구 접합면이 배관 끝에 설계 겹침(≤4mm) 그대로,
     옆 어긋남 ≤1mm, 중심축 = 45°, 커서 전진 = (w − 2·겹침) 대각선
  ② 티 — runA 가 입구 접합면 · runA 축 = −45° · 분기구는 위쪽 수직 · 세 접속구가 한 평면
  ③ 45° 경로 3가지(명령 `45엘보`+`50`, 조이스틱 45°+↑, `45도 오른쪽`)에서 같은 결과
  ④ 부속 뒤 이어 그리기 — 45° 방향 유지 · 엘보가 더 앉지 않음 · 출구 접합면에 맞물림
  ⑤ 90°·수직 기준값 그대로(회귀) — 자리·커서·겹침이 예전과 같다
  ⑥ 파일·버전 — v121 · 1.0.32 · versionCode 34 · ?v=121 · download.html
  ⑦ 모바일 390×844 — 같은 겹침·같은 방향
  ⑧ 스크린샷 `/workspace/shots-v121/v121-tee-45deg.png` (+ 넓은 컷)
  ⑨ 콘솔 오류 0

로컬:
  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v121.py
"""
import functools
import http.server
import json
import os
import re
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8899
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v121'
os.makedirs(OUT, exist_ok=True)
results = []
C45 = 0.70710678


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=121');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  const S = a.__store;
  const V = (o) => [+o.x.toFixed(5), +o.y.toFixed(5), +o.z.toFixed(5)];
  a.__clear = () => {
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.diagMode = 'up';
    a.lastDirV = null; a.cmdCursor = { x: 0, y: 0.5, z: 0 };
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0; a.cmdBore = '100A';
    a.setCmdConn('none', true);
    a.rebuild();
  };
  a.__reset2 = a.__clear;
  a.__pipes = () => a.state.pipes.map((p) => p.points.map(V));
  // ── 부속 ↔ 배관 접합면 계측
  //   inPipeIdx 배관의 **끝**이 부속 입구에 닿아 있어야 한다.
  //   outPipeIdx 를 주면 그 배관 **시작**이 부속 출구에 닿아 있는지도 잰다.
  a.__fit = (eqIdx, inPipeIdx, outPipeIdx) => {
    const e = a.state.equipment[eqIdx];
    if (!e) return { err: 'no equip' };
    const ports = S.equipPorts(e);
    if (!ports.length) return { err: 'no ports ' + e.type };
    const pipes = a.state.pipes;
    const P = pipes[inPipeIdx].points;
    const end = P[P.length - 1], prev = P[P.length - 2];
    let u = [end.x - prev.x, end.y - prev.y, end.z - prev.z];
    const ul = Math.hypot(...u) || 1;
    u = u.map((v) => v / ul);
    let ent = null;
    ports.forEach((p) => {
      const along = (p.tip.x - end.x) * u[0] + (p.tip.y - end.y) * u[1] + (p.tip.z - end.z) * u[2];
      if (!ent || along < ent.along) ent = { along, p };
    });
    const d = [ent.p.tip.x - end.x, ent.p.tip.y - end.y, ent.p.tip.z - end.z];
    const along = d[0] * u[0] + d[1] * u[1] + d[2] * u[2];
    const perp = [d[0] - along * u[0], d[1] - along * u[1], d[2] - along * u[2]];
    const dv = Array.isArray(e.dir) && Math.hypot(e.dir[0], e.dir[1], e.dir[2]) > 1e-6
      ? e.dir.map((v) => v / Math.hypot(e.dir[0], e.dir[1], e.dir[2])) : null;
    const out = {
      type: e.type, w: e.w, dir: dv ? dv.map((v) => +v.toFixed(5)) : null,
      center: V({ x: e.x, y: e.y, z: e.z }), pipeEnd: V(end), pipeDir: u.map((v) => +v.toFixed(5)),
      entranceNid: ent.p.nid, along: +along.toFixed(6), overlap: +(-along).toFixed(6),
      perp: +Math.hypot(...perp).toFixed(6),
      /* 옛 방식(직교 axis 한 축 — 진행 방향의 가장 큰 성분)이었다면 놓였을 자리.
         고치기 전 어긋났을 거리 = |새 자리 − 옛 자리|. 45° 에서는 대각선 대신 x 한 축으로만
         전진해 그만큼 비껴 앉았다. */
      oldCenter: (() => {
        const half = Math.max(0, (e.w || 0) / 2 - Math.min(0.004, (e.w || 0) * 0.15));
        const ax = Math.abs(u[0]) >= Math.abs(u[1]) && Math.abs(u[0]) >= Math.abs(u[2]) ? 'x'
          : (Math.abs(u[2]) >= Math.abs(u[1]) ? 'z' : 'y');
        const sg = u[ax === 'x' ? 0 : (ax === 'y' ? 1 : 2)] < 0 ? -1 : 1;
        return V({ x: end.x + (ax === 'x' ? sg * half : 0),
          y: end.y + (ax === 'y' ? sg * half : 0),
          z: end.z + (ax === 'z' ? sg * half : 0) });
      })(),
      cursor: V(a.cmdCursor),
      lastDirV: a.lastDirV ? V(a.lastDirV) : null,
      ports: ports.map((p) => ({ nid: p.nid, tip: V(p.tip), axis: V(p.axis) })),
      nEquip: a.state.equipment.length,
      types: a.state.equipment.map((q) => q.type),
    };
    const runA = ports.find((p) => p.nid === 'runA');
    if (runA) {
      const runB = ports.find((p) => p.nid === 'runB');
      const br = ports.find((p) => p.nid === 'branch');
      out.runA = V(runA.tip);
      out.runAaxis = V(runA.axis);
      // runA 는 직진 −X 끝 → 그 축은 진행 방향의 **반대** 여야 한다
      out.runAaxisDotMinusDir = +(runA.axis.x * u[0] + runA.axis.y * u[1] + runA.axis.z * u[2]).toFixed(5);
      out.runAxisDotDir = runA && runB
        ? +(((runB.tip.x - runA.tip.x) * u[0] + (runB.tip.y - runA.tip.y) * u[1] + (runB.tip.z - runA.tip.z) * u[2])
          / (Math.hypot(runB.tip.x - runA.tip.x, runB.tip.y - runA.tip.y, runB.tip.z - runA.tip.z) || 1)).toFixed(5) : null;
      out.branch = br ? V(br.tip) : null;
      out.branchUp = br ? +(br.tip.y - e.y).toFixed(5) : null;
      // 분기구가 직진축과 정확히 수직인가
      if (br && runA) {
        const ax = [runB.tip.x - runA.tip.x, runB.tip.y - runA.tip.y, runB.tip.z - runA.tip.z];
        const al = Math.hypot(...ax) || 1;
        const bv = [br.tip.x - e.x, br.tip.y - e.y, br.tip.z - e.z];
        const bl = Math.hypot(...bv) || 1;
        out.branchPerp = +Math.abs((ax[0] * bv[0] + ax[1] * bv[1] + ax[2] * bv[2]) / (al * bl)).toFixed(5);
        // 세 접속구가 한 평면(직진축·분기축이 만드는 평면) 위 — z 성분 0
        out.portsPlanarZ = +Math.max(Math.abs(runA.tip.z - e.z), Math.abs(runB.tip.z - e.z), Math.abs(br.tip.z - e.z)).toFixed(6);
      }
    }
    if (outPipeIdx !== undefined && outPipeIdx !== null && pipes[outPipeIdx]) {
      const O = pipes[outPipeIdx].points;
      const st = O[0], nx = O[1] || O[0];
      let ou = [nx.x - st.x, nx.y - st.y, nx.z - st.z];
      const ol = Math.hypot(...ou) || 1;
      ou = ou.map((v) => v / ol);
      let exit = null;
      ports.forEach((p) => {
        const along = (p.tip.x - st.x) * ou[0] + (p.tip.y - st.y) * ou[1] + (p.tip.z - st.z) * ou[2];
        if (!exit || along > exit.along) exit = { along, p };
      });
      out.exitNid = exit.p.nid;
      out.exitGap = +Math.hypot(exit.p.tip.x - st.x, exit.p.tip.y - st.y, exit.p.tip.z - st.z).toFixed(6);
      out.outPipeDir = ou.map((v) => +v.toFixed(5));
    }
    return out;
  };
  a.__last = () => a.state.equipment[a.state.equipment.length - 1];
  a.__cam = (p, t) => {
    a.camAnim = null;
    a.camera.position.set(p[0], p[1], p[2]);
    a.controls.target.set(t[0], t[1], t[2]);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
  };
  window.dispatchEvent(new Event('resize'));
  return true;
}
"""


def boot(pw, w=900, h=780, dpr=2):
    b = pw.chromium.launch()
    ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=dpr)
    page = ctx.new_page()
    page.goto(f'http://127.0.0.1:{PORT}/index.html?v=121', wait_until='networkidle')
    page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(700)
    page.evaluate(SETUP)
    return b, page


def len_2ov(w):
    """인라인 부속이 커서를 전진시키는 거리 = w − 2·겹침."""
    ov = min(0.004, w * 0.15) if w > 0 else 0
    return w - ov * 2, ov


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errs = []
    with sync_playwright() as pw:
        b, page, = boot(pw)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)

        # ── ① 45° 경사 배관 끝 + 인라인 부속 6종
        print('\n# ① 45° 경사 배관 끝 + 인라인 부속 — 입구 접합면·중심축·커서')
        CASES = [
            ('티', '티', 'tee'),
            ('게이트밸브', '게이트밸브', 'valve'),
            ('레듀샤 100a 80a', '레듀샤', 'reducer'),
            ('볼밸브', '볼밸브', 'ball'),
            ('플랜지', '플랜지', 'flange'),
            ('Y스트레이너', 'Y스트레이너', 'yvalve'),
        ]
        for tag, cmd, eqt in CASES:
            d = page.evaluate("""(o) => { const a = window.__app; a.__clear();
              a.runCommandLine('100a 오른쪽 800');
              a.runCommandLine('45엘보');
              a.runCommandLine('50');
              const pi = a.state.pipes.length - 1;
              a.runCommandLine(o.cmd);
              const f = a.__fit(a.state.equipment.length - 1, pi, null);
              f.eqW = a.state.equipment[a.state.equipment.length - 1].w;
              f.nPipes = a.state.pipes.length;
              f.notes = a.state.notes.map((n) => n.text || n);
              return f; }""", {'cmd': cmd})
            w = d['w']
            adv, ov = len_2ov(w)
            exp_cursor = [d['pipeEnd'][0] + C45 * adv, d['pipeEnd'][1] + C45 * adv, d['pipeEnd'][2]]
            cur_err = max(abs(d['cursor'][i] - exp_cursor[i]) for i in range(3))
            old_dev = (abs(d['oldCenter'][0] - d['center'][0]) ** 2 + abs(d['oldCenter'][1] - d['center'][1]) ** 2) ** 0.5
            print(f"  {tag}: w={w*1000:.0f}mm · 접합면 {d['entranceNid']} · 겹침 {d['overlap']*1000:.1f}mm"
                  f"(설계 {ov*1000:.0f}mm) · 옆어긋남 {d['perp']*1000:.2f}mm · 축 {d['dir']}"
                  f" · 커서오차 {cur_err*1000:.1f}mm · 예전방식 편차 {old_dev*1000:.0f}mm")
            check(f'① {tag} — 입구 접합면이 배관 끝에 (겹침 ≤5mm · 설계값 대비 ≤1.5mm)',
                  d['overlap'] <= 0.005 and abs(d['overlap'] - ov) <= 0.0015,
                  f"겹침 {d['overlap']*1000:.1f}mm / 설계 {ov*1000:.0f}mm")
            check(f'① {tag} — 옆으로 비껴 앉지 않는다(수직 어긋남 ≤1mm)', d['perp'] <= 0.001,
                  f"{d['perp']*1000:.2f}mm")
            check(f'① {tag} — 중심축이 45° 배관과 일치',
                  d['dir'] is not None and abs(d['dir'][0] - C45) < 2e-3 and abs(d['dir'][1] - C45) < 2e-3
                  and abs(d['dir'][2]) < 2e-3, str(d['dir']))
            check(f'① {tag} — 커서가 대각선으로 (w − 2·겹침) 만큼 전진',
                  cur_err <= 1e-3, f"오차 {cur_err*1000:.2f}mm · 커서 {d['cursor']}")
            check(f'① {tag} — 부속은 하나만(엘보가 더 앉지 않음)',
                  d['nEquip'] == 2 and d['types'] == ['elbow45', eqt], str(d['types']))

        # ── ② 티의 세 접속구
        print('\n# ② 티 — runA 가 입구 · runA 축 = −45° · 분기구 위쪽 수직 · 한 평면')
        t = page.evaluate("""() => { const a = window.__app; a.__clear();
          a.runCommandLine('100a 오른쪽 800');
          a.runCommandLine('45엘보');
          a.runCommandLine('50');
          const pi = a.state.pipes.length - 1;
          a.runCommandLine('티');
          return a.__fit(a.state.equipment.length - 1, pi, null); }""")
        print('  ', json.dumps({k: t[k] for k in ('entranceNid', 'along', 'dir', 'runAaxisDotMinusDir',
                                                 'runAxisDotDir', 'branchUp', 'branchPerp', 'portsPlanarZ')},
                              ensure_ascii=False))
        check('② 티 입구 = runA(직진 −X 면)', t['entranceNid'] == 'runA', t['entranceNid'])
        check('② runA 축 = 진행 방향의 반대(−45°)', abs(t['runAaxisDotMinusDir'] + 1) < 2e-3,
              str(t['runAaxisDotMinusDir']))
        check('② 직진축(runA→runB) = 45° 그대로', abs(t['runAxisDotDir'] - 1) < 2e-3, str(t['runAxisDotDir']))
        check('② 분기구가 위(+Y)로 선다', t['branchUp'] > 0.05, f"+{t['branchUp']*1000:.0f}mm")
        check('② 분기구가 직진축과 정확히 수직', t['branchPerp'] < 2e-3, str(t['branchPerp']))
        check('② 세 접속구가 한 평면 위(z = 티 중심 z)', t['portsPlanarZ'] < 2e-3, str(t['portsPlanarZ']))

        # ── ③ 세 가지 45° 경로
        print('\n# ③ 45° 경로 3가지(명령·조이스틱 45°+↑ · `45도 오른쪽`) — 같은 결과')
        routes = [
            ('명령 45엘보 + 50', """() => { const a = window.__app; a.__clear();
              a.runCommandLine('100a 오른쪽 800'); a.runCommandLine('45엘보'); a.runCommandLine('50'); }"""),
            ('조이스틱 45° ON + ↑', """() => { const a = window.__app; a.__clear();
              a.runCommandLine('100a 오른쪽 800'); a.runCommandLine('45엘보');
              a.setDiagMode('up'); a.tapDir('y', 1); a.runCommandLine('50'); }"""),
            ('45도 오른쪽 500mm', """() => { const a = window.__app; a.__clear();
              a.runCommandLine('100a 오른쪽 800'); a.runCommandLine('45도 오른쪽 500'); }"""),
        ]
        for tag, js in routes:
            d = page.evaluate("""(js) => { const a = window.__app;
              (new Function('return ' + js))()();
              const pi = a.state.pipes.length - 1;
              a.runCommandLine('티');
              return a.__fit(a.state.equipment.length - 1, pi, null); }""", js)
            print(f"  {tag}: 배관방향 {d['pipeDir']} · 티축 {d['dir']} · 겹침 {d['overlap']*1000:.1f}mm"
                  f" · 옆어긋남 {d['perp']*1000:.2f}mm")
            check(f'③ {tag} — 티 접합면 맞물림(겹침 ≤5mm · 옆 ≤1mm)',
                  d['overlap'] <= 0.005 and d['perp'] <= 0.001,
                  f"{d['overlap']*1000:.1f}mm / {d['perp']*1000:.2f}mm")
            check(f'③ {tag} — 티 중심축 = 배관 방향',
                  max(abs(d['dir'][i] - d['pipeDir'][i]) for i in range(3)) < 3e-3,
                  f"{d['dir']} vs {d['pipeDir']}")

        # ── ④ 부속 뒤 이어 그리기
        print('\n# ④ 티·밸브 뒤 이어 그리기 — 45° 유지 · 엘보 추가 없음 · 출구 맞물림')
        for tag, cmds, eqt in (('티', ["100a 오른쪽 800", "45엘보", "50", "티", "300"], 'tee'),
                               ('게이트밸브', ["100a 오른쪽 800", "45엘보", "50", "게이트밸브", "300"], 'valve'),
                               ('레듀샤', ["100a 오른쪽 800", "45엘보", "50", "레듀샤 100a 80a", "300"], 'reducer')):
            d = page.evaluate("""(cmds) => { const a = window.__app; a.__clear();
              cmds.forEach((c) => a.runCommandLine(c));
              const ei = a.state.equipment.findIndex((e) => e.type !== 'elbow45');
              const f = a.__fit(ei, ei > 0 ? 1 : 0, a.state.pipes.length - 1);
              return f; }""", cmds)
            print(f"  {tag}: 뒤 배관방향 {d['outPipeDir']} · 출구 {d['exitNid']} 틈 {d['exitGap']*1000:.1f}mm"
                  f" · 엘보 {d['types'].count('elbow45')}개 · 부속 {d['types']}")
            check(f'④ {tag} — 뒤 배관이 45° 방향 그대로',
                  abs(d['outPipeDir'][0] - C45) < 3e-3 and abs(d['outPipeDir'][1] - C45) < 3e-3,
                  str(d['outPipeDir']))
            check(f'④ {tag} — 뒤 배관이 출구 접합면에 맞물린다(틈 ≤5mm)', d['exitGap'] <= 0.005,
                  f"{d['exitGap']*1000:.1f}mm · {d['exitNid']}")
            check(f'④ {tag} — 엘보가 더 앉지 않는다(엘보45 1개)', d['types'].count('elbow45') == 1, str(d['types']))

        # ── ⑤ 90°·수직 기준값(회귀)
        print('\n# ⑤ 90°·수직 — 자리·커서·겹침이 v118 그대로')
        for tag, cmds, eqt in (('90° x축 티', ["100a 오른쪽 800", "티"], 'tee'),
                               ('수직 y축 티', ["100a 위로 800", "티"], 'tee'),
                               ('90° x축 게이트밸브', ["100a 오른쪽 800", "게이트밸브"], 'valve')):
            d = page.evaluate("""(cmds) => { const a = window.__app; a.__clear();
              cmds.forEach((c) => a.runCommandLine(c));
              return a.__fit(a.state.equipment.length - 1, a.state.pipes.length - 1, null); }""", cmds)
            adv, ov = len_2ov(d['w'])
            u = d['pipeDir']
            exp_cursor = [d['pipeEnd'][0] + u[0] * adv, d['pipeEnd'][1] + u[1] * adv, d['pipeEnd'][2] + u[2] * adv]
            cur_err = max(abs(d['cursor'][i] - exp_cursor[i]) for i in range(3))
            same_as_old = max(abs(d['oldCenter'][i] - d['center'][i]) for i in range(3))
            print(f"  {tag}: 중심 {d['center']} · 겹침 {d['overlap']*1000:.1f}mm · 커서 {d['cursor']}"
                  f" · 예전 자리와 차 {same_as_old*1000:.2f}mm")
            check(f'⑤ {tag} — 겹침이 직관 4mm 그대로', abs(d['overlap'] - min(0.004, d['w'] * 0.15)) <= 0.0012,
                  f"{d['overlap']*1000:.1f}mm")
            check(f'⑤ {tag} — 옆 어긋남 0', d['perp'] <= 0.001, f"{d['perp']*1000:.2f}mm")
            check(f'⑤ {tag} — 커서 전진 그대로', cur_err <= 1e-3, f"오차 {cur_err*1000:.2f}mm")
            check(f'⑤ {tag} — 축 방향일 때는 예전 자리와 같다(90°·수직 무변경)',
                  same_as_old <= 1e-3, f"{same_as_old*1000:.2f}mm")

        # ── ⑥ 스크린샷
        print('\n# ⑥ 스크린샷 — 45° 티 접합부')
        pos = page.evaluate("""() => { const a = window.__app; a.__clear();
          a.runCommandLine('80a 오른쪽 600');
          a.runCommandLine('45엘보');
          a.runCommandLine('50');
          a.runCommandLine('티');
          const e = a.state.equipment[a.state.equipment.length - 1];
          return { x: e.x, y: e.y, z: e.z }; }""")
        page.evaluate("""(p) => { const a = window.__app;
          a.__cam([p.x - 0.42, p.y + 0.34, 0.62], [p.x - 0.02, p.y - 0.02, 0]); }""", pos)
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/v121-tee-45deg.png')
        page.evaluate("""(p) => { const a = window.__app;
          a.__cam([p.x - 0.95, p.y + 0.55, 1.35], [p.x - 0.12, p.y - 0.18, 0]); }""", pos)
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/v121-tee-45deg-wide.png')
        check('⑥ 스크린샷 저장', os.path.exists(f'{OUT}/v121-tee-45deg.png'),
              f'{OUT}/v121-tee-45deg.png · {OUT}/v121-tee-45deg-wide.png')

        # ── ⑦ 파일·버전
        print('\n# ⑦ 파일·버전 — v121 · 1.0.32 · versionCode 34')
        vj = json.loads(page.request.get(f'http://127.0.0.1:{PORT}/version.json').text())
        check('version.json — webVersion v121', vj.get('webVersion') == 'v121', str(vj.get('webVersion')))
        check('version.json — versionName 1.0.32', vj.get('versionName') == '1.0.32', str(vj.get('versionName')))
        check('version.json — versionCode 34', vj.get('versionCode') == 34, str(vj.get('versionCode'))) # 2026-12-16 스토어 제출 때 31 이 Play 번들 라이브러리에 남아 32 로 재빌드
        check('version.json — APK/AAB 경로 v1.0.32',
              vj.get('apk') == 'downloads/easypipe-v1.0.32.apk' and vj.get('aab') == 'downloads/easypipe-v1.0.32.aab',
              f"{vj.get('apk')} · {vj.get('aab')}")
        check('version.json — apkBytes·md5 있음',
              isinstance(vj.get('apkBytes'), int) and len(str(vj.get('apkMd5'))) == 32,
              f"{vj.get('apkBytes')} B · {vj.get('apkMd5')}")
        idx = page.request.get(f'http://127.0.0.1:{PORT}/index.html').text()
        check('index.html — main.js?v=121', 'js/main.js?v=121' in idx, 'main.js')
        check('index.html — style.css?v=121', 'css/style.css?v=121' in idx, 'style.css')
        bad = []
        for f in ('main', 'builders', 'store', 'cmd', 'dxf', 'fusion', 'twod'):
            src = page.request.get(f'http://127.0.0.1:{PORT}/js/{f}.js').text()
            for v in set(re.findall(r'\?v=(\d+)', src)):
                if v != '121':
                    bad.append(f'{f}.js → v{v}')
        check('js — 모든 모듈 import 캐시버스터 ?v=121', not bad, json.dumps(bad[:5], ensure_ascii=False))
        dl = page.request.get(f'http://127.0.0.1:{PORT}/download.html').text()
        check('download.html — APK 직링크 easypipe-v1.0.32.apk', 'easypipe-v1.0.32.apk' in dl, 'APK 링크')
        check('download.html — 최신 v1.0.32 표기', '최신 v1.0.32' in dl, '메타 줄')
        check('download.html — 예전 v1.0.29 링크 없음', 'v1.0.29' not in dl, 'v1.0.29')

        # ── ⑧ 모바일
        print('\n# ⑧ 모바일 390×844 — 같은 겹침·같은 방향')
        mctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=3,
                             is_mobile=True, has_touch=True)
        mp = mctx.new_page()
        try:
            page.close()
            page.context.close()
        except Exception:
            pass
        mp.bring_to_front()
        mp.on('pageerror', lambda e: errs.append('mobile pageerror: ' + str(e)))
        mp.on('console', lambda m: errs.append('mobile console: ' + m.text) if m.type == 'error' else None)
        mp.goto(f'http://127.0.0.1:{PORT}/index.html?v=121', wait_until='networkidle')
        mp.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        mp.reload(wait_until='networkidle')
        mp.wait_for_timeout(1200)
        mp.evaluate(SETUP)
        md = mp.evaluate("""() => { const a = window.__app; a.__clear();
          a.runCommandLine('80a 오른쪽 600'); a.runCommandLine('45엘보'); a.runCommandLine('50');
          const pi = a.state.pipes.length - 1;
          a.runCommandLine('티');
          const f = a.__fit(a.state.equipment.length - 1, pi, null);
          const e = a.state.equipment[a.state.equipment.length - 1];
          a.__cam([e.x - 0.45, e.y + 0.36, 0.66], [e.x - 0.02, e.y - 0.02, 0]);
          return f; }""")
        print(f"  모바일: 겹침 {md['overlap']*1000:.1f}mm · 옆어긋남 {md['perp']*1000:.2f}mm · 축 {md['dir']}")
        check('모바일 — 티 접합면 맞물림(겹침 ≤5mm · 옆 ≤1mm)',
              md['overlap'] <= 0.005 and md['perp'] <= 0.001,
              f"{md['overlap']*1000:.1f}mm / {md['perp']*1000:.2f}mm")
        check('모바일 — 티 중심축 45°', abs(md['dir'][0] - C45) < 2e-3 and abs(md['dir'][1] - C45) < 2e-3,
              str(md['dir']))
        mp.wait_for_timeout(600)
        mp.screenshot(path=f'{OUT}/v121-mobile.png')

        # ── ⑨ 콘솔
        print('\n# ⑨ 콘솔 오류')
        real = [e for e in errs if 'favicon' not in e and 'Failed to load resource' not in e]
        check('콘솔 오류 0', len(real) == 0, '; '.join(real[:3]) if real else '없음')
        b.close()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n=== {ok}/{len(results)} PASS ===')
    for n, o, d in results:
        if not o:
            print('  FAIL ' + n + (f' — {d}' if d else ''))
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
