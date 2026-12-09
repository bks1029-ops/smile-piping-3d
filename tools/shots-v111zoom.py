#!/usr/bin/env python3
"""v111 확대 스크린샷 — 장면 파일·모드·보기·확대 배율을 인자로 받는다.

usage: shots-v111zoom.py <scene.js> <pid|plan> <view> <tag> [cx cy scale]
  cx, cy 는 2D 좌표(생략하면 화면 맞춤).
"""
import functools
import http.server
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8854
ROOT = '/workspace/projects/smile-piping-3d'
VER = '111'
BASE = f'http://127.0.0.1:{PORT}/'
OUT = '/workspace/shots-v111'
os.makedirs(OUT, exist_ok=True)


class Q(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    scene = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else 'pid'
    view = sys.argv[3] if len(sys.argv) > 3 else 'top'
    tag = sys.argv[4] if len(sys.argv) > 4 else 'shot'
    cam = sys.argv[5:8]
    os.chdir(ROOT)
    httpd = Q(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(BASE + f'index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.mode','pid');}""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate("""async()=>{const a=window.__app;a.__store=await import('./js/store.js?v=%s');a.__dxf=await import('./js/dxf.js?v=%s');try{a.closeModal()}catch(e){};try{a.setTutorial(false)}catch(e){}}""" % (VER, VER))
        print('scene', page.evaluate(open(scene).read()))
        page.evaluate("([m,v])=>{const a=window.__app;a.setMode(m,true);a.twoD.setView(v);a.twoD.fit();}", [mode, view])
        page.wait_for_timeout(400)
        if len(cam) == 3:
            page.evaluate("""(c)=>{const t=window.__app.twoD;t.cam.cx=+c[0];t.cam.cy=+c[1];t.cam.scale=+c[2];t.draw();}""", cam)
            page.wait_for_timeout(300)
        path = f'{OUT}/{tag}.png'
        page.screenshot(path=path)
        print('shot', path)
        print('errors', errs[:5])
        b.close()
    httpd.shutdown()


if __name__ == '__main__':
    main()
