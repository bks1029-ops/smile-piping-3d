#!/usr/bin/env python3
"""이지배관 Play 스토어 스크린샷 촬영 — 실제 앱 화면을 모바일 해상도(1080×1920)로 담는다.

사용: python3 tools/store_shots.py [--only 1,2,3,4]
결과: play-store-assets/screenshot-1..4.png
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import time

from playwright.sync_api import sync_playwright

PORT = 8799
ROOT = '/workspace/projects/smile-piping-3d'
OUT = os.path.join(ROOT, 'play-store-assets')
BASE = f'http://127.0.0.1:{PORT}/'

ONLY = None
if '--only' in sys.argv:
    ONLY = [int(x) for x in sys.argv[sys.argv.index('--only') + 1].split(',')]


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Handler, directory=ROOT)
    srv = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def boot(page):
    """앱을 열고 첫 실행 팝업을 건너뛴 상태로 만든다."""
    page.goto(BASE, wait_until='load')
    page.wait_for_timeout(2500)


def shot(page, name):
    path = os.path.join(OUT, name)
    page.screenshot(path=path)
    print('saved', path)


def main():
    os.makedirs(OUT, exist_ok=True)
    serve()
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = browser.new_context(viewport={'width': 540, 'height': 960}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, locale='ko-KR')
        ctx.add_init_script("""
          try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.printCompany', '');
          } catch (e) {}
        """)
        page = ctx.new_page()
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append(str(e)))
        boot(page)
        print('title:', page.title())
        print('webgl:', page.evaluate("() => { const c=document.createElement('canvas'); return !!(c.getContext('webgl2')||c.getContext('webgl')); }"))
        print('modal hidden:', page.evaluate("() => document.querySelector('#modalRoot').hidden"))
        print('counts:', page.evaluate("() => document.querySelector('#sceneCount').textContent"))
        shot(page, 'raw-main.png')
        print('errors:', json.dumps(errors[:5], ensure_ascii=False))
        browser.close()


if __name__ == '__main__':
    main()
