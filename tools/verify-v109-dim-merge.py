#!/usr/bin/env python3
"""v1.0.21 검증 — 일직선으로 이어 붙인 배관은 **총 기장 치수 1개**.

지시(2026-12-09): "배관을 두개합쳐서 일직선이면 총 기장만 나와야지 이어붙인곳 치수가 나오면 안돼"

검사
 ① `100a 오른쪽 500` + `100a 오른쪽 500`(일직선 두 배관) — 2D·P&ID 에서 1,000 하나만, 500 두 개 없음
 ② 한 배관 폴리라인이 일직선으로 이어진 경우(꺾임점 없음)도 총 기장 1개
 ③ 중간에 엘보·밸브·레듀샤가 끼면 구간별 치수 유지 (합치지 않음)
 ④ 관경이 다르면 합치지 않음 (500 + 500 → 500 · 500)
 ⑤ 꺾이면 합치지 않음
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

PORT = 8843
ROOT = '/workspace/projects/smile-piping-3d'
VER = sys.argv[1] if len(sys.argv) > 1 else '110'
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


BUILD = """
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
  const mk = (pts, bore) => store.makePipe({ bore: bore || '100A', points: pts.map(([x, y, z]) => ({ x, y, z })) });
  if (kind === 'two-straight') {
    a.setCmdCursor({ x: 0, y: 1.5, z: 0 }, true);
    a.runCommandLine('100a 오른쪽 500');
    a.runCommandLine('100a 오른쪽 500');
  } else if (kind === 'polyline') {
    // 한 배관 안에서 일직선 두 구간(중간에 아무것도 없음)
    a.state.pipes.push(mk([[0, 1.5, 0], [0.5, 1.5, 0], [1.0, 1.5, 0]]));
  } else if (kind === 'with-valve') {
    a.setCmdCursor({ x: 0, y: 1.5, z: 0 }, true);
    a.runCommandLine('100a 오른쪽 1000');
    a.runCommandLine('100a 볼밸브');
    a.runCommandLine('100a 오른쪽 1000');
  } else if (kind === 'diff-bore') {
    a.setCmdCursor({ x: 0, y: 1.5, z: 0 }, true);
    a.runCommandLine('100a 오른쪽 1000');
    a.setCmdBore('50A');
    a.runCommandLine('50a 오른쪽 1000');
  } else if (kind === 'bend') {
    a.setCmdCursor({ x: 0, y: 1.5, z: 0 }, true);
    a.runCommandLine('100a 오른쪽 1000');
    a.runCommandLine('앞으로 1000');
  }
  a.rebuild();
  a.toast('', { timeout: 1 });
  return { pipes: a.state.pipes.map((p) => p.points.map((q) => [q.x, q.y, q.z])), eq: a.state.equipment.map((e) => e.type) };
}
"""

DIMS = """
(mode) => {
  const a = window.__app;
  const dxf = a.__dxf;
  const view = mode === 'plan-top' ? 'top' : (mode === 'pid' ? 'top' : 'front');
  const sheet = mode === 'pid'
    ? dxf.buildPid(a.state, { view, dimAll: true })
    : dxf.buildPlan(a.state, { view, dimAll: true });
  return {
    texts: sheet.prims.filter((p) => p.layer === 'DIM' && p.k === 't').map((p) => p.s),
    lines: sheet.prims.filter((p) => p.layer === 'DIM' && p.k === 'l'
      && Math.hypot(p.b[0] - p.a[0], p.b[1] - p.a[1]) > 0.3).length,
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

        # ① 두 배관 일직선
        sc = page.evaluate(BUILD, 'two-straight')
        print('two-straight', json.dumps(sc, ensure_ascii=False))
        for mode in ('plan', 'pid'):
            d = page.evaluate(DIMS, mode)
            print(mode, d)
            ok = d['texts'] == ['1,000']
            check(f'① 두 배관 일직선 — {mode.upper()} 치수는 1,000 하나', ok, str(d['texts']))
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('front'); a.twoD.showDims = true; a.twoD.fit(); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(600)
        page.screenshot(path=f'{OUT}/92-merge-front.png')
        page.evaluate("() => { const a=window.__app; a.setMode('pid', true); a.twoD.setView('top'); a.twoD.showDims = true; a.twoD.fit(); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(600)
        page.screenshot(path=f'{OUT}/93-merge-pid.png')

        # ② 폴리라인 일직선
        page.evaluate(BUILD, 'polyline')
        d2 = page.evaluate(DIMS, 'plan')
        check('② 한 배관 폴리라인 일직선 — 총 기장 1,000 하나', d2['texts'] == ['1,000'], str(d2['texts']))

        # ③ 중간에 밸브 — 구간별 유지
        sc3 = page.evaluate(BUILD, 'with-valve')
        print('with-valve', json.dumps(sc3, ensure_ascii=False))
        d3 = page.evaluate(DIMS, 'plan')
        check('③ 밸브가 끼면 구간별 치수 유지 (1,000 · 1,000 — 2,000 아님)',
              sorted(d3['texts']) == ['1,000', '1,000'], str(d3['texts']))

        # ④ 관경이 다르면 합치지 않음
        page.evaluate(BUILD, 'diff-bore')
        d4 = page.evaluate(DIMS, 'plan')
        check('④ 관경이 다르면 합치지 않음 (1,000 · 1,000)', sorted(d4['texts']) == ['1,000', '1,000'], str(d4['texts']))

        # ⑤ 꺾이면 합치지 않음
        page.evaluate(BUILD, 'bend')
        d5 = page.evaluate(DIMS, 'plan-top')
        check('⑤ 꺾이면 구간별 치수 (1,000 · 1,000)', sorted(d5['texts']) == ['1,000', '1,000'], str(d5['texts']))

        check('⑥ 콘솔 오류 0', not errors, str(errors[:3]))
        browser.close()
    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} PASS")
    if bad:
        sys.exit(1)


if __name__ == '__main__':
    main()
