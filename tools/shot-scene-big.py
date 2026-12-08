#!/usr/bin/env python3
"""대형 장면(scene-big)을 2D 평면으로 그려 스크린샷 — v108 회귀 눈검사용."""
import functools
import http.server
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8835
ROOT = '/workspace/projects/smile-piping-3d'
VER = sys.argv[1] if len(sys.argv) > 1 else '108'
OUT = f'/workspace/shots-v{VER}'


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


SCENE = open(os.path.join(ROOT, 'tools', '_scene-big.js')).read()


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
            localStorage.setItem('smilePiping3D.mode', 'plan');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
        }}""")
        info = page.evaluate(SCENE)
        print('scene', info)
        page.evaluate("""() => {
          const a = window.__app;
          a.setMode('plan', true); a.twoD.setView('top'); a.twoD.fit();
        }""")
        page.wait_for_timeout(600)
        page.screenshot(path=f'{OUT}/30-big-plan.png')
        for name, cx, cy, sc in [('31-big-left', -3.0, -2.0, 150), ('32-big-right', 5.0, -2.0, 150),
                                 ('33-big-bottom', 0.0, 3.0, 150)]:
            page.evaluate("""([cx, cy, sc]) => {
              const a = window.__app;
              a.twoD.cam.cx = cx; a.twoD.cam.cy = cy; a.twoD.cam.scale = sc; a.twoD.schedule();
            }""", [cx, cy, sc])
            page.wait_for_timeout(350)
            page.screenshot(path=f'{OUT}/{name}.png')
        print('errors', errors[:3])
        browser.close()


if __name__ == '__main__':
    main()
