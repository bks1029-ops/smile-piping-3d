#!/usr/bin/env python3
"""v129 진단 — 코앞 핀치·화면 이동 보폭을 프레임 단위로 본다."""
import functools
import http.server
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8937
ROOT = '/workspace/projects/smile-piping-3d'

SETUP = r"""
async () => {
  const a = window.__app; const S = await import('./js/store.js?v=129');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  a.camAnim = null;
  a.state.pipes.push(S.makePipe({ bore: '100A', color: '#f59e0b', points: [{x:-3,y:1.2,z:0},{x:3,y:1.2,z:0}] }));
  a.rebuild();
  a.__d = () => a.camera.position.distanceTo(a.controls.target);
  a.__front = (dist, y) => {
    a.camAnim = null;
    a.controls.target.set(0, y == null ? 1.2 : y, 0);
    a.camera.position.set(0, y == null ? 1.2 : y, dist);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    a._orbitD = a.__d(); a._zoomAt = 0; a._zoomIdle = 0;
  };
  window.__frames = [];
  const orig = a.stepOrbit.bind(a);
  let last = null;
  a.stepOrbit = function () {
    const d0 = a.__d();
    const c0 = a.camera.position.clone();
    const t0 = a.controls.target.clone();
    const r = orig();
    const d1 = a.__d();
    window.__frames.push({ d0: +d0.toFixed(4), d1: +d1.toFixed(4),
      cam: +c0.distanceTo(a.camera.position).toFixed(4), tgt: +t0.distanceTo(a.controls.target).toFixed(4),
      intent: a._zoomIntent, idle: a._zoomIdle, zoomAt: a._zoomAt ? Math.round(performance.now() - a._zoomAt) : 0 });
    if (window.__frames.length > 400) window.__frames.shift();
    return r;
  };
  return true;
}
"""

PINCH = r"""
async ([mul]) => {
  const a = window.__app;
  const cv = a.renderer.domElement;
  const r = cv.getBoundingClientRect();
  const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  const s0 = Math.max(24, Math.min(160, 900 * a.__d()));
  const ev = (type, id, x, y) => new PointerEvent(type, {
    pointerId: id, pointerType: 'touch', isPrimary: id === 1,
    clientX: x, clientY: y, bubbles: true, cancelable: true, buttons: 1, pressure: 0.5,
  });
  cv.dispatchEvent(ev('pointerdown', 1, cx - s0, cy));
  cv.dispatchEvent(ev('pointerdown', 2, cx + s0, cy));
  for (let i = 1; i <= 6; i += 1) {
    const s = s0 * (1 + (mul - 1) * (i / 6));
    cv.dispatchEvent(ev('pointermove', 1, cx - s, cy));
    cv.dispatchEvent(ev('pointermove', 2, cx + s, cy));
    await new Promise((res) => requestAnimationFrame(res));
  }
  cv.dispatchEvent(ev('pointerup', 1, cx - s0 * mul, cy));
  cv.dispatchEvent(ev('pointerup', 2, cx + s0 * mul, cy));
  await new Promise((res) => setTimeout(res, 200));
  return { d: a.__d(), z: a.camera.position.z };
}
"""

PAN = r"""
async ([dx]) => {
  const a = window.__app;
  const cv = a.renderer.domElement;
  const r = cv.getBoundingClientRect();
  const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  const t0 = a.controls.target.clone();
  const ev = (type, id, x, y) => new PointerEvent(type, {
    pointerId: id, pointerType: 'touch', isPrimary: id === 1,
    clientX: x, clientY: y, bubbles: true, cancelable: true, buttons: 1, pressure: 0.5,
  });
  cv.dispatchEvent(ev('pointerdown', 1, cx - 60, cy));
  cv.dispatchEvent(ev('pointerdown', 2, cx + 60, cy));
  for (let i = 1; i <= 8; i += 1) {
    const d = dx * (i / 8);
    cv.dispatchEvent(ev('pointermove', 1, cx - 60 + d, cy));
    cv.dispatchEvent(ev('pointermove', 2, cx + 60 + d, cy));
    await new Promise((res) => requestAnimationFrame(res));
  }
  cv.dispatchEvent(ev('pointerup', 1, cx - 60 + dx, cy));
  cv.dispatchEvent(ev('pointerup', 2, cx + 60 + dx, cy));
  let last = a.controls.target.clone(); let still = 0;
  for (let i = 0; i < 120 && still < 4; i += 1) {
    await new Promise((res) => requestAnimationFrame(res));
    const now = a.controls.target;
    if (now.distanceTo(last) < 1e-5) still += 1; else still = 0;
    last = now.clone();
  }
  return { moved: a.controls.target.distanceTo(t0), d: a.__d() };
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
        p.evaluate('() => window.__app.__front(0.08)')
        p.evaluate('() => { window.__frames = []; }')
        r = p.evaluate(PINCH, [1.5])
        print('PINCH at 0.08 →', r)
        for f in p.evaluate('() => window.__frames')[:40]:
            print('   ', f)
        for d0 in (0.08, 0.15, 0.3, 1.0):
            p.evaluate('(d) => window.__app.__front(d)', d0)
            p.evaluate('() => { window.__frames = []; }')
            r = p.evaluate(PAN, [120])
            print('PAN at', d0, '→', {k: round(v, 4) for k, v in r.items()}, 'mm/px', round(r['moved'] / 120 * 1000, 3))
            fr = p.evaluate('() => window.__frames')
            print('    frames', len(fr), 'target sums', round(sum(x['tgt'] for x in fr), 4),
                  'zoom-ish', [x for x in fr if abs(x['d1'] - x['d0']) > 1e-4][:3])
        b.close()
    httpd.shutdown()


main()
