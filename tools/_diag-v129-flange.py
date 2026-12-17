#!/usr/bin/env python3
"""진단 — 겹친 플랜지 탭 선택이 v129 에서 왜 밸브로 가는지."""
import functools
import http.server
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8941
ROOT = sys.argv[1] if len(sys.argv) > 1 else '/workspace/projects/smile-piping-3d'


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


JS = r"""() => {
  const a = window.__app;
  const THREE = a.__THREE;
  const fl = a.state.equipment.find((e) => e.type === 'flange');
  const v = a.state.equipment.find((e) => e.type === 'valve');
  const r = a.renderer.domElement.getBoundingClientRect();
  const p = new THREE.Vector3(fl.x, fl.y + 0.10, fl.z).project(a.camera);
  const x = r.left + (p.x * 0.5 + 0.5) * r.width, y = r.top + (-p.y * 0.5 + 0.5) * r.height;
  const el = document.elementFromPoint(x, y);
  const cv = a.renderer.domElement;
  const ray = a.raycastAt ? null : null;
  return { fl: [fl.x, fl.y, fl.z], flId: fl.id, vId: v.id,
           cam: a.camera.position.toArray().map((q) => +q.toFixed(3)),
           tgt: a.controls.target.toArray().map((q) => +q.toFixed(3)),
           d: +a.camera.position.distanceTo(a.controls.target).toFixed(3),
           orbitD: a._orbitD == null ? null : +a._orbitD.toFixed(3),
           screen: [+x.toFixed(1), +y.toFixed(1)],
           hit: el ? (el.id || el.tagName) : null,
           sel: a.selection ? a.selection.id : null };
}"""


def main():
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True)
        p = ctx.new_page()
        p.goto(f'http://127.0.0.1:{PORT}/index.html')
        p.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=30000)
        p.wait_for_timeout(1500)
        p.evaluate("""async () => {
          const a = window.__app; a.__THREE = await import('three');
          try { a.closeModal(); } catch (e) {}
          try { a.setTutorial(false); } catch (e) {}
        }""")
        p.evaluate("""() => { const a = window.__app; a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0.6, z: 0}, true); a.setCmdBore('100A', true); }""")
        p.wait_for_timeout(250)
        p.evaluate("(c) => window.__app.runCommandLine(c)", '앞으로 2000')
        p.wait_for_timeout(300)
        p.evaluate("(c) => window.__app.runCommandLine(c)", '게이트밸브')
        p.wait_for_timeout(420)
        p.evaluate("(c) => window.__app.runCommandLine(c)", '플랜지')
        p.wait_for_timeout(400)
        p.evaluate("() => window.__app.clearSelection()")
        p.wait_for_timeout(400)
        info = p.evaluate(JS)
        print('before zoom:', info)
        p.evaluate("""(p) => { const a = window.__app;
          a.camera.position.set(p.x + p.d * 0.55, p.y + p.d * 0.45, p.z + p.d * 0.7);
          a.controls.target.set(p.x, p.y, p.z);
          a.controls.update(); a.camera.updateMatrixWorld(); }""",
                   {'x': info['fl'][0], 'y': info['fl'][1], 'z': info['fl'][2], 'd': 1.6})
        p.wait_for_timeout(300)
        info2 = p.evaluate(JS)
        print('after zoom :', info2)
        p.touchscreen.tap(info2['screen'][0], info2['screen'][1])
        p.wait_for_timeout(700)
        info3 = p.evaluate(JS)
        print('after tap  :', info3)
        print('PASS' if info3['sel'] == info['flId'] else 'FAIL(밸브/다른 것 선택됨)')
        b.close()
    httpd.shutdown()


main()
