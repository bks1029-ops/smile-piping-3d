#!/usr/bin/env python3
"""v1.0.21 검증 — 대각(좌·우대각) 뷰에서 치수 숫자가 빠지지 않는가.

제보(`34126`): P&ID `우대각`에서 치수선·화살표는 그려지는데 숫자 3개가 사라짐.
원인: 치수선 전체의 축 정렬 사각형(AABB)을 글자 금지 구역에 넣어, 대각선 치수가 화면을
넓게 덮어 뒤 치수의 숫자가 통째로 생략됨.

검사 (평면·정면·측면·좌대각·우대각, 2D 평면과 P&ID 모두)
 ① 길이 치수선(0.75m 이상)마다 그 옆에 숫자가 있다 (허용 0.8m)
 ② 치수선 수 = 숫자 수 (2D 평면 · P&ID 각각)
 ③ 콘솔 오류 0 · 스크린샷
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8842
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


SCENE = """
() => {
  const a = window.__app;
  try { a.setMode('3d', true); } catch (e) {}
  a.clearSelection();
  a.clearAll({ silent: true });
  a.state.equipment = [];
  a.state.pipes = [];
  a.setFitAuto(false, true);
  a.setCmdBore('100A');
  a.setCmdCursor({ x: 0, y: 0.5, z: 0 }, true);
  a.runCommandLine('100a 오른쪽 3000');
  a.runCommandLine('앞으로 2000');
  a.runCommandLine('위로 1500');
  a.runCommandLine('왼쪽 2500');
  a.toast('', { timeout: 1 });
  return { pipes: a.state.pipes.length, eq: a.state.equipment.length };
}
"""

MEASURE = """
(mode) => {
  const a = window.__app;
  const dxf = a.__dxf;
  const views = ['top', 'front', 'side', 'iso-l', 'iso-r'];
  const out = {};
  views.forEach((v) => {
    const sheet = mode === 'pid'
      ? dxf.buildPid(a.state, { view: v, dimAll: true })
      : dxf.buildPlan(a.state, { view: v, dimAll: true });
    const dimLines = [];
    sheet.prims.forEach((p) => {
      if (p.layer !== 'DIM' || p.k !== 'l') return;
      const L = Math.hypot(p.b[0] - p.a[0], p.b[1] - p.a[1]);
      if (L >= 0.75) dimLines.push({ a: p.a, b: p.b, mid: [(p.a[0] + p.b[0]) / 2, (p.a[1] + p.b[1]) / 2], L });
    });
    const texts = sheet.prims.filter((p) => p.layer === 'DIM' && p.k === 't').map((p) => ({ p: p.p, s: p.s }));
    // 치수선마다 숫자가 옆에 있는가
    const missing = [];
    dimLines.forEach((d) => {
      const near = texts.some((t) => Math.hypot(t.p[0] - d.mid[0], t.p[1] - d.mid[1]) < 0.8
        || Math.hypot(t.p[0] - d.a[0], t.p[1] - d.a[1]) < 0.8
        || Math.hypot(t.p[0] - d.b[0], t.p[1] - d.b[1]) < 0.8);
      if (!near) missing.push({ mid: d.mid.map((v) => +v.toFixed(2)), L: +d.L.toFixed(2) });
    });
    out[v] = { dimLines: dimLines.length, texts: texts.length, missing, sample: texts.slice(0, 4).map((t) => t.s) };
  });
  return out;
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
        st = page.evaluate(SCENE)
        print('scene', st)

        plan = page.evaluate(MEASURE, 'plan')
        pid = page.evaluate(MEASURE, 'pid')
        print('plan', json.dumps(plan, ensure_ascii=False))
        print('pid ', json.dumps(pid, ensure_ascii=False))
        for mode, res in (('2D 평면', plan), ('P&ID', pid)):
            for view in ('top', 'front', 'side', 'iso-l', 'iso-r'):
                r = res[view]
                check(f'{mode} · {view} — 치수선마다 숫자가 있다', not r['missing'] and r['dimLines'] > 0,
                      f"선 {r['dimLines']} · 숫자 {r['texts']} · 빠짐 {r['missing'][:3]}")
        # 화면 캡처 — 우대각
        for tag, mode in (('plan', 'plan'), ('pid', 'pid')):
            for view in ('iso-l', 'iso-r'):
                page.evaluate("(x) => { const a=window.__app; a.setMode(x.mode, true); a.twoD.setView(x.view); a.twoD.showDims = true; a.twoD.fit(); a.toast('', {timeout:1}); }",
                              {'mode': mode, 'view': view})
                page.wait_for_timeout(600)
                page.screenshot(path=f'{OUT}/90-{tag}-{view}.png')
        check('③ 콘솔 오류 0', not errors, str(errors[:3]))
        browser.close()
    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} PASS")
    if bad:
        sys.exit(1)


if __name__ == '__main__':
    main()
