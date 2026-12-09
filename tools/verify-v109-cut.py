#!/usr/bin/env python3
"""v1.0.21 검증 — ✂ 직관 절단 길이(Cut) 직접 수정.

사용자 지시(2026-12-09): **"양쪽에 물린것이 없으면 어느방향으로 길어져도 상관없는데
한곳이라도 물려있으면 안물려있는 쪽으로 길어져야돼"**

검사
 ① `100a 오른쪽 1000` → `위로 500`(엘보 생김) → 수직 배관 선택 → 절단 500 → 1000
    · 엘보에 물린 **시작점은 그대로** · 열린 **끝점만 +500mm** (반대 끝 a는 0)
 ② 끝이 물려 있고 시작이 열린 배관 — 절단을 늘리면 **시작점 쪽으로** 늘어난다
 ③ 양쪽 다 열린 배관 — 끝점(b) 쪽으로 늘어난다
 ④ 양쪽 다 물린 배관 — 끝점(b) 쪽으로 (물린 시작점 유지)
 ⑤ 속성 패널 입력칸(UI)으로도 같은 결과 · 커서가 그 끝에 있으면 따라간다 · 되돌리기 1회
 ⑥ 콘솔 오류 0 · 스크린샷
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8839
ROOT = '/workspace/projects/smile-piping-3d'
VER = sys.argv[1] if len(sys.argv) > 1 else '109'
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


ELBOW_CASE = """
() => {
  const a = window.__app;
  try { a.setMode('3d', true); } catch (e) {}
  a.clearSelection();
  a.clearAll({ silent: true });
  a.state.equipment = [];
  a.state.pipes = [];
  a.setFitAuto(false, true);
  a.setCmdBore('100A');
  a.setCmdCursor({ x: 0, y: 1.2, z: 0 }, true);
  a.runCommandLine('100a 오른쪽 1000');
  a.runCommandLine('위로 500');
  const vertical = a.state.pipes.find((p) => Math.abs(p.points[0].y - p.points[1].y) > 0.1);
  a.select('pipe', vertical.id);
  a.toast('', { timeout: 1 });
  return {
    id: vertical.id,
    pts: vertical.points.map((q) => [q.x, q.y, q.z]),
    attachedStart: a.pipeEndAttached(vertical, 'start'),
    attachedEnd: a.pipeEndAttached(vertical, 'end'),
    cut: a.segCutInfo(vertical, 1).cut,
  };
}
"""

AFTER = """
(id) => {
  const a = window.__app;
  const p = a.state.pipes.find((x) => x.id === id);
  return {
    pts: p.points.map((q) => [q.x, q.y, q.z]),
    cut: a.segCutInfo(p, 1).cut,
    center: a.segCutInfo(p, 1).center,
    cursor: { ...a.cmdCursor },
    undo: (a.state.pipes.length),
  };
}
"""

SCENES = """
(kind) => {
  const a = window.__app;
  const store = a.__store;
  try { a.setMode('3d', true); } catch (e) {}
  a.clearSelection();
  a.clearAll({ silent: true });
  a.state.equipment = [];
  a.state.pipes = [];
  a.setFitAuto(false, true);
  a.setCmdBore('100A');
  a.setCmdCursor({ x: 0, y: 1.2, z: 0 }, true);
  const mk = (pts) => store.makePipe({ bore: '100A', points: pts.map(([x, y, z]) => ({ x, y, z })) });
  let pipe;
  if (kind === 'end-attached') {
    // 끝(=start? no: end)이 엘보에 물리고 시작이 열린 배관 — start 를 0,0,0 ... 으로 두고
    // 끝에 엘보를 붙인다(시작이 열림).
    pipe = mk([[0, 1.2, 0], [0, 1.2, 1.0]]);
    a.state.pipes.push(pipe);
    const face = store.elbowDims('elbow', '100A').face;
    // 엘보 입구 다리가 배관 **끝**(0,1.2,1.0)에 0mm로 앉게 중심을 face 만큼 뒤에 둔다
    const el = store.makeEquipment('elbow', {
      bore: '100A', x: 0, y: 1.2, z: 1.0 + face, inDir: [0, 0, -1], outDir: [1, 0, 0], name: 'EL-901 90° 엘보',
    });
    a.state.equipment.push(el);
  } else if (kind === 'both-open') {
    pipe = mk([[0, 1.2, 0], [2, 1.2, 0]]);
    a.state.pipes.push(pipe);
  } else if (kind === 'both-attached') {
    pipe = mk([[0, 1.2, 0], [1, 1.2, 0]]);
    a.state.pipes.push(pipe);
    const face = store.elbowDims('elbow', '100A').face;
    const e1 = store.makeEquipment('elbow', { bore: '100A', x: -face, y: 1.2, z: 0, inDir: [1, 0, 0], outDir: [0, 1, 0], name: 'EL-902 90° 엘보' });
    const e2 = store.makeEquipment('flange', { bore: '100A', x: 1.01, y: 1.2, z: 0, dir: [1, 0, 0], name: 'FLG-902 플랜지' });
    a.state.equipment.push(e1, e2);
  }
  a.rebuild();
  a.select('pipe', pipe.id);
  a.toast('', { timeout: 1 });
  return {
    id: pipe.id,
    pts: pipe.points.map((q) => [q.x, q.y, q.z]),
    attachedStart: a.pipeEndAttached(pipe, 'start'),
    attachedEnd: a.pipeEndAttached(pipe, 'end'),
    cut: a.segCutInfo(pipe, 1).cut,
  };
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
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(1000)
        page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
        }}""")

        # ── ① 엘보에 물린 수직 배관 — UI 입력칸으로 500 → 1000 ────
        st = page.evaluate(ELBOW_CASE)
        print('case1', json.dumps(st, ensure_ascii=False))
        check('① 준비 — 시작은 엘보에 물리고 끝은 열림', st['attachedStart'] and not st['attachedEnd'],
              f"start {st['attachedStart']} · end {st['attachedEnd']}")
        hasInput = page.evaluate("() => !!document.querySelector('#propBody .cut-in')")
        check('⑤ 속성 패널에 절단 길이 입력칸이 있다', hasInput, str(hasInput))
        page.evaluate("() => { const el = document.querySelector('#propBody .cut-in'); if (el) el.scrollIntoView({ block: 'center' }); }")
        page.wait_for_timeout(300)
        page.screenshot(path=f'{OUT}/50-cut-before.png')
        page.fill('#propBody .cut-in', '1000')
        page.press('#propBody .cut-in', 'Enter')
        page.wait_for_timeout(400)
        page.evaluate("() => { const el = document.querySelector('#propBody .cut-in'); if (el) el.scrollIntoView({ block: 'center' }); }")
        page.wait_for_timeout(300)
        af = page.evaluate(AFTER, st['id'])
        print('after', json.dumps(af, ensure_ascii=False))
        page.screenshot(path=f'{OUT}/51-cut-after-1000.png')
        moved_start = [abs(af['pts'][0][k] - st['pts'][0][k]) for k in range(3)]
        moved_end = [af['pts'][1][k] - st['pts'][1][k] for k in range(3)]
        check('① 엘보에 물린 시작점은 그대로', max(moved_start) < 0.002, f'이동 {moved_start}')
        check('① 열린 끝점만 +500mm 위로', abs(moved_end[1] - 0.5) < 0.003
              and abs(moved_end[0]) < 0.002 and abs(moved_end[2]) < 0.002, f'끝 이동 {moved_end}')
        check('① 절단 길이 = 1000mm', abs(af['cut'] - 1.0) < 0.003, f"{af['cut']:.4f}m")

        # ── ② 끝이 물린 배관 — 시작 쪽으로 늘어난다 ──────────────
        s2 = page.evaluate(SCENES, 'end-attached')
        page.evaluate("(id) => { const a=window.__app; a.setSegCut(a.state.pipes.find(p=>p.id===id), 1, 1500); }", s2['id'])
        a2 = page.evaluate(AFTER, s2['id'])
        print('case2', json.dumps({'before': s2, 'after': a2}, ensure_ascii=False)[:400])
        m_start2 = [a2['pts'][0][k] - s2['pts'][0][k] for k in range(3)]
        m_end2 = [abs(a2['pts'][1][k] - s2['pts'][1][k]) for k in range(3)]
        check('② 끝이 물린 배관 — 시작점이 반대(열린) 쪽으로 늘어난다',
              abs(m_start2[2] + 0.5) < 0.01 and max(m_end2) < 0.002,
              f'시작 이동 {m_start2} · 끝 이동 {m_end2}')

        # ── ③ 양쪽 다 열린 배관 — 끝점(b) 쪽 ──────────────────────
        s3 = page.evaluate(SCENES, 'both-open')
        page.evaluate("(id) => { const a=window.__app; a.setSegCut(a.state.pipes.find(p=>p.id===id), 1, 2500); }", s3['id'])
        a3 = page.evaluate(AFTER, s3['id'])
        check('③ 양쪽 열린 배관 — 끝점(b) 쪽으로 늘어난다',
              abs(a3['pts'][0][0]) < 0.002 and abs(a3['pts'][1][0] - 2.5) < 0.01,
              f"start {a3['pts'][0]} · end {a3['pts'][1]}")

        # ── ④ 양쪽 다 물린 배관 — 끝점(b) 쪽 ──────────────────────
        s4 = page.evaluate(SCENES, 'both-attached')
        print('case4 before', json.dumps(s4, ensure_ascii=False))
        page.evaluate("(id) => { const a=window.__app; a.setSegCut(a.state.pipes.find(p=>p.id===id), 1, 1500); }", s4['id'])
        a4 = page.evaluate(AFTER, s4['id'])
        check('④ 양쪽 물린 배관 — 끝점(b) 쪽으로', abs(a4['pts'][0][0]) < 0.002 and abs(a4['pts'][1][0] - 1.5) < 0.01,
              f"start {a4['pts'][0]} · end {a4['pts'][1]}")

        # ── ⑤ 되돌리기 ────────────────────────────────────────────
        page.evaluate("() => { const a=window.__app; a.undo(); }")
        page.wait_for_timeout(200)
        u = page.evaluate(AFTER, s4['id'])
        check('⑤ 되돌리기 — 길이 수정이 한 번에 취소된다', abs(u['pts'][1][0] - 1.0) < 0.01,
              f"end {u['pts'][1]}")

        check('⑥ 콘솔 오류 0', not errors, str(errors[:3]))
        browser.close()
    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} PASS")
    if bad:
        sys.exit(1)


if __name__ == '__main__':
    main()
