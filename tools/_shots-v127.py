#!/usr/bin/env python3
"""v127 — 배포용 미리보기 스크린샷(preview-v127-*.png) + 모바일."""
import functools
import http.server
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8917
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v127'
os.makedirs(OUT, exist_ok=True)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


HIDE_BOTTOM = "() => { for (const id of ['twoBar','twoPad','cmdForm']) { const el = document.getElementById(id); if (el) el.style.display = 'none'; } }"


def main():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    scene = open(ROOT + '/tools/_scene-v127.js').read()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 1100, 'height': 820}, device_scale_factor=2)
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=127', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate(scene)
        info = page.evaluate("() => window.__app.__scene('main')")
        print('scene:', info)
        page.wait_for_timeout(400)
        shots = [
            ('plan', 'top', 'preview-v127-2d-top'),
            ('plan', 'iso-r', 'preview-v127-2d-iso'),
            ('plan', 'front', 'preview-v127-2d-front'),
            ('pid', 'iso-r', 'preview-v127-pid-iso'),
            ('pid', 'top', 'preview-v127-pid-top'),
            ('pid', 'front', 'preview-v127-pid-front'),
        ]
        for mode, view, name in shots:
            page.evaluate("(m) => window.__app.setMode(m, true)", mode)
            page.wait_for_timeout(200)
            page.evaluate(HIDE_BOTTOM)
            page.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", view)
            page.wait_for_timeout(600)
            page.screenshot(path=f'{OUT}/{name}.png')
            print('shot', name)
        # 2D 우대각 확대 — 펌프·열교환기·꺾임 디테일
        page.evaluate("() => window.__app.setMode('plan', true)")
        page.wait_for_timeout(200)
        page.evaluate(HIDE_BOTTOM)
        page.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); a.twoD.zoomAt(560, 420, 1.5); }", 'iso-r')
        page.wait_for_timeout(500)
        page.locator('#canvas2d').screenshot(path=f'{OUT}/preview-v127-2d-iso-zoom.png')
        print('shot preview-v127-2d-iso-zoom')
        print('console errors:', errs[:5] if errs else 'none')
        b.close()

        # 모바일 390×844
        b2 = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx2 = b2.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, device_scale_factor=3)
        pg = ctx2.new_page()
        e2 = []
        pg.on('console', lambda m: e2.append(m.text[:300]) if m.type == 'error' else None)
        pg.goto(f'http://127.0.0.1:{PORT}/index.html?v=127', wait_until='networkidle')
        pg.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        pg.reload(wait_until='networkidle')
        pg.wait_for_timeout(600)
        pg.evaluate(scene)
        pg.evaluate("() => window.__app.__scene('main')")
        pg.wait_for_timeout(400)
        pg.evaluate("() => window.__app.setMode('pid', true)")
        pg.wait_for_timeout(250)
        pg.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", 'iso-r')
        pg.wait_for_timeout(600)
        pg.screenshot(path=f'{OUT}/preview-v127-pid-mobile.png')
        pg.evaluate("() => window.__app.setMode('plan', true)")
        pg.wait_for_timeout(250)
        pg.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", 'iso-r')
        pg.wait_for_timeout(600)
        pg.screenshot(path=f'{OUT}/preview-v127-2d-mobile.png')
        print('mobile console errors:', e2[:5] if e2 else 'none')
        b2.close()


if __name__ == '__main__':
    main()
