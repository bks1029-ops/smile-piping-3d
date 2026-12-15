#!/usr/bin/env python3
"""v119 고치기 **전**(v118 코드)과 **후**(v119)를 같은 장면으로 나란히 — 어긋남 크기 비교.

같은 명령: `80a 오른쪽 600` → `45엘보` → `50` → `티`
  · before = git HEAD(v118) 의 js/ · index.html 을 /tmp 에 풀어 서빙
  · after  = 현재 작업 트리(v119)

출력: /workspace/shots-v119/v119-tee-45deg-before.png · v119-tee-45deg-after.png
"""
import functools
import http.server
import json
import os
import socketserver
import subprocess
import threading

from playwright.sync_api import sync_playwright

ROOT = '/workspace/projects/smile-piping-3d'
BEFORE = '/tmp/v118head'
OUT = '/workspace/shots-v119'
os.makedirs(OUT, exist_ok=True)

MEASURE = r"""
async (ver) => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=' + ver);
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  const S = a.__store;
  a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
  a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
  a.pending = null; a.diag45 = false; a.lastDirV = null;
  a.cmdCursor = { x: 0, y: 0.5, z: 0 }; a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0; a.cmdBore = '100A';
  a.setCmdConn('none', true);
  a.rebuild();
  a.runCommandLine('80a 오른쪽 600');
  a.runCommandLine('45엘보');
  a.runCommandLine('50');
  a.runCommandLine('티');
  const e = a.state.equipment.find((q) => q.type === 'tee');
  const ports = S.equipPorts(e);
  const P = a.state.pipes[1].points;      // 45° 배관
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
  a.__cam = (p, t) => { a.camAnim = null; a.camera.position.set(p[0], p[1], p[2]);
    a.controls.target.set(t[0], t[1], t[2]); a.camera.lookAt(a.controls.target); a.controls.update(); };
  a.__cam([e.x - 0.42, e.y + 0.34, 0.62], [e.x - 0.02, e.y - 0.02, 0]);
  return {
    teeCenter: [+e.x.toFixed(4), +e.y.toFixed(4), +e.z.toFixed(4)],
    dir: e.dir || null, entranceNid: ent.p.nid,
    overlap: +(-along).toFixed(6), perp: +Math.hypot(...perp).toFixed(6),
    entranceTip: [+ent.p.tip.x.toFixed(4), +ent.p.tip.y.toFixed(4), +ent.p.tip.z.toFixed(4)],
    pipeEnd: [+end.x.toFixed(4), +end.y.toFixed(4), +end.z.toFixed(4)],
  };
}
"""


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(root, port):
    httpd = Quiet(('127.0.0.1', port), functools.partial(H, directory=root))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()


def main():
    os.makedirs(BEFORE, exist_ok=True)
    subprocess.run(f'git -C {ROOT} archive HEAD js index.html | tar -x -C {BEFORE}',
                   shell=True, check=True)
    for name in ('css', 'vendor'):
        p = os.path.join(BEFORE, name)
        if not os.path.exists(p):
            os.symlink(os.path.join(ROOT, name), p)
    if not os.path.exists(os.path.join(BEFORE, 'favicon.svg')):
        os.symlink(os.path.join(ROOT, 'favicon.svg'), os.path.join(BEFORE, 'favicon.svg'))

    serve(BEFORE, 8903)
    serve(ROOT, 8904)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for tag, port, ver in (('before', 8903, 118), ('after', 8904, 119)):
            ctx = b.new_context(viewport={'width': 900, 'height': 780}, device_scale_factor=2)
            page = ctx.new_page()
            page.goto(f'http://127.0.0.1:{port}/index.html?v={ver}', wait_until='networkidle')
            page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
            page.reload(wait_until='networkidle')
            page.wait_for_timeout(800)
            m = page.evaluate(MEASURE, str(ver))
            print(tag, json.dumps(m, ensure_ascii=False))
            page.wait_for_timeout(500)
            page.screenshot(path=f'{OUT}/v119-tee-45deg-{tag}.png')
            ctx.close()
        b.close()


if __name__ == '__main__':
    main()
