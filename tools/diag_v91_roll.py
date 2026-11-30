#!/usr/bin/env python3
"""스트레이너 축 회전(roll) 확인 — 0° / +45° / +90° 를 같은 카메라로 찍어 비교한다."""
import functools
import http.server
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8795
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    handler = functools.partial(Handler, directory=ROOT)
    srv = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 900, 'height': 900}, device_scale_factor=1)
        page = ctx.new_page()
        page.goto(f'{BASE}?v=91', wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(800)
        for _ in range(3):
            if page.evaluate("() => !document.querySelector('#modalRoot').hidden"):
                page.evaluate("""() => { const btns = [...document.querySelectorAll('#modalActions button')];
                  const b = btns.find((x) => /건너뛰기|나중에/.test(x.textContent)) || btns[0]; if (b) b.click(); }""")
                page.wait_for_timeout(400)
            else:
                break
        page.evaluate('() => window.__app.closeTutorial()')
        page.evaluate("""() => {
          const a = window.__app;
          a.runCommandLine('펌프');
          const p = a.state.equipment.find((e) => e.type === 'pump');
          a.select('equipment', p.id); a.nozContinue('in');
          a.runCommandLine('스트레이너');
          const y = a.state.equipment.find((e) => e.type === 'yvalve');
          a.select('equipment', y.id);
        }""")
        page.wait_for_timeout(700)
        page.evaluate("() => window.__app.clearSelection()")
        for deg in (0, 45, 90):
            page.evaluate("""(d) => {
              const a = window.__app;
              const y = a.state.equipment.find((e) => e.type === 'yvalve');
              y.roll = d; if (!d) delete y.roll;
              a.rebuild(); a.refreshScene && a.refreshScene();
            }""", deg)
            page.wait_for_timeout(500)
            page.evaluate("() => { const a = window.__app; const y = a.state.equipment.find((e) => e.type === 'yvalve');"
                          " a.controls.target.set(y.x, y.y, y.z); a.camera.position.set(y.x + 1.6, y.y + 1.1, y.z + 1.7);"
                          " a.camera.lookAt(a.controls.target); a.controls.update(); }")
            page.wait_for_timeout(500)
            page.screenshot(path=os.path.join(ROOT, f'preview-v91-roll-{deg}.png'))
        ctx.close()
        b.close()


if __name__ == '__main__':
    main()
