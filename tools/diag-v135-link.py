#!/usr/bin/env python3
"""v135 진단 — 150A 엘보 출구 → 티 분기구 자동 잇기 후보를 여러 오프셋에서 출력."""
import functools, http.server, os, socketserver, threading
from playwright.sync_api import sync_playwright

PORT = 8944
ROOT = '/workspace/projects/smile-piping-3d'


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


JS = r"""
async () => {
  const a = window.__app;
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  const S = await import('./js/store.js?v=135');
  a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
  a.selection = null; a.rebuild();
  const outline = (c) => ({
    elbows: (c.elbows || []).length,
    len: +c.len.toFixed(3),
    pre: c.pre, legBad: c.legBad, al: c.al, score: +c.score.toFixed(2),
    col: c.colCount,
    pts: c.points.map((p) => [p.x, p.y, p.z].map((v) => +v.toFixed(3))),
  });
  const out = {};
  const zs = [0.3, 0.8, 1.5];
  const dxs = [0, 0.03, 0.08, 0.12, 0.2, 0.3];
  const dys = [0, 0.03, 0.08, 0.12, 0.2];
  for (const dz of zs) for (const dx of dxs) for (const dy of dys) {
    // A = 엘보 출구 (왼쪽 라인), 출구 방향 +Z.  B = 티 분기구 (오른쪽 라인), 진입 방향 +Z.
    const from = { x: 0, y: 1.0, z: 0 };
    const to = { x: dx, y: 1.0 + dy, z: dz };
    const fromDir = { x: 0, y: 0, z: 1 };
    const toDir = { x: 0, y: 0, z: 1 };
    const cs = a.linkRoutes(from, to, { fromDir, toDir, bore: '150A' });
    out[`dz=${dz} dx=${dx} dy=${dy}`] = cs.map(outline);
  }
  return out;
}
"""


def main():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 1280, 'height': 800})
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        pg.goto(f'http://127.0.0.1:{PORT}/index.html?v=135', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(800)
        res = pg.evaluate(JS)
        b.close()
    for k, cs in res.items():
        if k == '__full' or not cs:
            continue
        c0 = cs[0]
        print(f"{k:28s} n={len(cs)} top: el={c0['elbows']} len={c0['len']} pre={c0['pre']} legBad={c0['legBad']} al={c0['al']} score={c0['score']} pts={c0['pts'][:3]}")


if __name__ == '__main__':
    main()
