#!/usr/bin/env python3
"""v129 진단 — 코앞 파고들기 중 settle 이 끼어드는지."""
import functools
import http.server
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8936
ROOT = '/workspace/projects/smile-piping-3d'
FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 24))))"

SETUP = r"""
async () => {
  const a = window.__app; const S = await import('./js/store.js?v=129');
  const THREE = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  a.camAnim = null;
  a.state.pipes.push(S.makePipe({ bore: '100A', color: '#f59e0b', points: [{x:-3,y:1.2,z:0},{x:3,y:1.2,z:0}] }));
  a.state.pipes.push(S.makePipe({ bore: '50A', points: [{x:0.9,y:1.1,z:-4},{x:0.9,y:1.1,z:4}] }));
  a.state.equipment.push(S.makeEquipment('hx', { x: 0, y: 0.9, z: -2.2 }));
  a.rebuild();
  a.camera.position.set(0, 1.2, 2.0); a.controls.target.set(0, 1.2, 0);
  a.camera.lookAt(a.controls.target); a.controls.update(); a._orbitD = a.__d ? a.__d() : a.camera.position.distanceTo(a.controls.target);
  window.__log = [];
  const orig = a.settleOrbitTarget.bind(a);
  a.settleOrbitTarget = function () {
    const d0 = a.camera.position.distanceTo(a.controls.target);
    const r = orig();
    window.__log.push({ settle: +d0.toFixed(4), after: +a.camera.position.distanceTo(a.controls.target).toFixed(4),
      idle: a._zoomIdle, dt: Math.round(performance.now() - a._zoomAt) });
    return r;
  };
  const origFly = a.stepOrbit.bind(a);
  a.stepOrbit = function () { window.__frames = (window.__frames || 0) + 1; return origFly(); };
  return true;
}
"""


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'])
        p = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
        p.goto(f'http://127.0.0.1:{PORT}/index.html?v=129')
        p.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=30000)
        p.wait_for_timeout(1500)
        p.evaluate(SETUP)
        # 0.08 근처까지
        pt = p.evaluate('() => { const b = window.__app.renderer.domElement.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; }')
        for _ in range(40):
            p.mouse.move(pt['x'], pt['y'])
            p.mouse.wheel(0, -120)
            p.evaluate(FRAME)
            if p.evaluate('() => window.__app.camera.position.distanceTo(window.__app.controls.target)') <= 0.0805:
                break
        print('frames so far', p.evaluate('() => window.__frames'))
        p.evaluate('() => { window.__log = []; window.__frames = 0; }')
        for i in range(10):
            p.mouse.move(pt['x'], pt['y'])
            p.mouse.wheel(0, -120)
            p.evaluate(FRAME)
            st = p.evaluate("""() => { const a = window.__app;
              return { d: +a.camera.position.distanceTo(a.controls.target).toFixed(4),
                       z: +a.camera.position.z.toFixed(4), idle: a._zoomIdle, frames: window.__frames,
                       intent: a._zoomIntent, zoomAt: Math.round(performance.now() - (a._zoomAt || 0)) }; }""")
            print(i, st, p.evaluate('() => window.__log'))
        b.close()
    httpd.shutdown()


main()
