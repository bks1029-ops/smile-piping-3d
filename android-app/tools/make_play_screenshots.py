#!/usr/bin/env python3
"""Play 스토어 등록용 휴대폰 스크린샷(1080×1920, 9:16)을 웹앱에서 찍는다.

Play 규격: 휴대폰 스크린샷 2장 이상, 320~3840px, 16:9 ~ 9:16 비율.
360×640 CSS + deviceScaleFactor 3 = 1080×1920.
"""
import functools
import http.server
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

ROOT = '/workspace/projects/smile-piping-3d'
OUT = os.path.join(ROOT, 'android-app', 'store', 'screenshots')
PORT = 8791


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    os.makedirs(OUT, exist_ok=True)
    handler = functools.partial(Handler, directory=ROOT)
    srv = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': 360, 'height': 640}, device_scale_factor=3,
                                is_mobile=True, has_touch=True)
        page.goto(f'http://127.0.0.1:{PORT}/?v=89', wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(1200)

        # 1) 첫 실행 업체명 입력 — 앱을 처음 열었을 때
        page.screenshot(path=os.path.join(OUT, '01-업체명.png'))
        # 회사명을 넣고 시작한 상태로 만든다
        page.evaluate("() => { const i = document.querySelector('#companyAskInput'); if (i) i.value = '스마일산업'; }")
        page.evaluate("() => { const b = [...document.querySelectorAll('#modalActions button')].find((x) => x.textContent.includes('저장')); if (b) b.click(); }")
        page.wait_for_timeout(900)

        # 2) 3D 배관 화면 (등각)
        page.evaluate("() => window.__app.setView('iso', true)")
        page.wait_for_timeout(900)
        page.screenshot(path=os.path.join(OUT, '02-3D배관.png'))

        # 3) 파일 탭 — JSON·Fusion 360(.py)·OBJ 내보내기
        page.evaluate("() => { window.__app.setDrawerOpen(true); document.querySelector('.tab[data-tab=\"file\"]').click(); }")
        page.wait_for_timeout(700)
        page.screenshot(path=os.path.join(OUT, '03-내보내기.png'))
        page.evaluate("() => window.__app.setDrawerOpen(false)")
        page.wait_for_timeout(400)

        # 4) 도면 인쇄 · 컷 담기 (A4 도면 + 업체명)
        page.evaluate("() => { window.__app.openPrintPanel(); window.__app.addCut(); }")
        page.wait_for_timeout(900)
        page.screenshot(path=os.path.join(OUT, '04-도면인쇄.png'))
        page.evaluate("() => window.__app.closePrintPanel()")
        page.wait_for_timeout(300)

        # 5) 사용 방법
        page.evaluate("() => window.__app.openHelp()")
        page.wait_for_timeout(500)
        page.evaluate("() => { const b = document.querySelector('#modalBody'); if (b) b.scrollTop = 0; }")
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(OUT, '05-사용방법.png'))
        page.close()
        browser.close()

    for f in sorted(os.listdir(OUT)):
        print(f, os.path.getsize(os.path.join(OUT, f)))


if __name__ == '__main__':
    main()
