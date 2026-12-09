#!/usr/bin/env python3
"""v111 화면 확인용 — 2D/P&ID 보기별 스크린샷 (390×844)."""
import functools
import http.server
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8852
ROOT = '/workspace/projects/smile-piping-3d'
VER = sys.argv[1] if len(sys.argv) > 1 else '111'
BASE = f'http://127.0.0.1:{PORT}/'
OUT = f'/workspace/shots-v{VER}'
os.makedirs(OUT, exist_ok=True)
SCENE = open(f'{ROOT}/tools/_scene-v111.js').read()


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errs = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(f'{BASE}index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
            localStorage.setItem('smilePiping3D.mode', 'pid');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate("""async () => {
          const a = window.__app;
          a.__store = await import('./js/store.js?v=%s');
          a.__dxf = await import('./js/dxf.js?v=%s');
          try { a.closeModal(); } catch (e) {}
          try { a.setTutorial(false); } catch (e) {}
        }""" % (VER, VER))
        info = page.evaluate(SCENE)
        print('scene', info)
        page.wait_for_timeout(300)
        for mode in ('pid', 'plan'):
            page.evaluate("(m) => { const a = window.__app; a.setMode(m, true); }", mode)
            for v in ('iso-r', 'iso-l', 'top', 'front', 'side'):
                page.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", v)
                page.wait_for_timeout(350)
                page.evaluate("() => { const a = window.__app; a.twoD.fit(); }")
                page.wait_for_timeout(250)
                path = f'{OUT}/{mode}-{v}.png'
                page.screenshot(path=path)
                print('shot', path)
        print('errors', errs[:6])
        browser.close()
    httpd.shutdown()


if __name__ == '__main__':
    main()
