#!/usr/bin/env python3
"""v107 대조 컷 — 같은 장면(펌프 2대: rot 0 / rot 90 + yaw -90)을 3D · 2D 평면 · P&ID · 좌대각으로 찍는다.

결과: /workspace/projects/smile-piping-3d/preview-v107-{3d,2d-plan,pid,iso}.png (390×844 · dpr 2)
"""
import functools
import http.server
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8843
ROOT = '/workspace/projects/smile-piping-3d'
OUT = ROOT
VER = '107'

SCENE = """
() => {
  const a = window.__app; const store = a.__store;
  const A = store.makeEquipment('pump', { x: 0, y: 0, z: 0, w: 1.15, h: 0.85, d: 0.6, rot: 0, name: 'P-101' });
  const B = store.makeEquipment('pump', { x: 0, y: 0, z: -2.6, w: 1.15, h: 0.85, d: 0.6, rot: 90, yaw: -90, name: 'P-102' });
  a.state.equipment = [A, B]; a.state.pipes = []; a.rebuild();
  const nz = (e) => store.equipNozzles(e);
  [A, B].forEach((e) => {
    const inn = nz(e).find((n) => n.dir === 'in');
    const out = nz(e).find((n) => n.dir === 'out');
    if (inn) a.state.pipes.push(store.makePipe({ bore: '80A', points: [
      { x: inn.tip.x, y: inn.tip.y, z: inn.tip.z }, { x: inn.tip.x, y: inn.tip.y, z: inn.tip.z + 1.1 }] }));
    if (out) a.state.pipes.push(store.makePipe({ bore: '65A', points: [
      { x: out.tip.x, y: out.tip.y, z: out.tip.z }, { x: out.tip.x, y: out.tip.y + 1.0, z: out.tip.z },
      { x: out.tip.x + 1.4, y: out.tip.y + 1.0, z: out.tip.z }] }));
  });
  a.rebuild();
  return { eq: a.state.equipment.length, pipes: a.state.pipes.length };
}
"""


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v={VER}', wait_until='networkidle')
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
        }}""")
        print('scene', page.evaluate(SCENE))
        page.wait_for_timeout(400)

        def shot2d(name, mode, view, cam):
            page.evaluate("""async ([m, v, c]) => {
              const a = window.__app;
              a.setMode(m, true); a.toast('', { timeout: 1 });
              a.twoD.setView(v);
              await new Promise((r) => setTimeout(r, 320));
              if (c) { a.twoD.cam.scale = c.scale; a.twoD.cam.cx = c.cx; a.twoD.cam.cy = c.cy; a.twoD.schedule(); }
              else { a.twoD.fit(); }
              await new Promise((r) => setTimeout(r, 300));
              if (c) { a.twoD.cam.scale = c.scale; a.twoD.cam.cx = c.cx; a.twoD.cam.cy = c.cy; a.twoD.schedule(); }
            }""", [mode, view, cam])
            page.wait_for_timeout(600)
            page.screenshot(path=f'{OUT}/{name}.png')
            print('shot', name)

        page.evaluate("() => { const a = window.__app; a.setMode('3d', true); a.toast('', { timeout: 1 }); }")
        page.wait_for_timeout(500)
        page.evaluate("""() => { const a = window.__app; a.camAnim = null;
          a.camera.position.set(0.2, 3.8, 6.8); a.controls.target.set(0, 0.5, -1.4); a.controls.update(); }""")
        page.wait_for_timeout(900)
        page.screenshot(path=f'{OUT}/preview-v107-3d.png')
        print('shot 3d')

        cam = {'scale': 78, 'cx': 0.35, 'cy': -1.3}
        shot2d('preview-v107-2d-plan', 'plan', 'top', cam)
        shot2d('preview-v107-pid', 'pid', 'top', cam)
        shot2d('preview-v107-iso', 'plan', 'iso-r', None)
        shot2d('preview-v107-pid-iso', 'pid', 'iso-r', None)
        browser.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
