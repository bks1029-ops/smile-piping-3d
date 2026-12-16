#!/usr/bin/env python3
"""v122 — 2D·P&ID 화면 스크린샷(작업용).

사용: python3 tools/_shots-v122-2d.py [tag]
  · shots-v122/2d-{tag}-{plan|pid}-{view}.png
"""
import functools
import http.server
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8891
ROOT = '/workspace/projects/smile-piping-3d'
TAG = sys.argv[1] if len(sys.argv) > 1 else 'now'
OUT = '/workspace/shots-v122'
os.makedirs(OUT, exist_ok=True)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    boot = open(ROOT + '/tools/_scene-v122.js').read()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 430, 'height': 900}, device_scale_factor=2)
        page = ctx.new_page()
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=122', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate(boot)
        page.evaluate("() => window.__app.__scene('u')")
        page.wait_for_timeout(300)
        for mode in ['plan', 'pid']:
            page.evaluate("(m) => window.__app.setMode(m, true)", mode)
            for view in ['iso-r', 'iso-l', 'top', 'front']:
                page.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", view)
                page.wait_for_timeout(550)
                page.locator('#canvas2d').screenshot(path=f'{OUT}/2d-{TAG}-{mode}-{view}.png')
        b.close()
        print('saved', OUT)


if __name__ == '__main__':
    main()
