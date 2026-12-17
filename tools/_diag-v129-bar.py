#!/usr/bin/env python3
"""v129 진단 — 모바일 390px 명령창 버튼 폭(되돌리기 글자 넣기 전/후 여유 확인)."""
import functools
import http.server
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8931
ROOT = '/workspace/projects/smile-piping-3d'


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
        p.goto(f'http://127.0.0.1:{PORT}/index.html?v=128')
        p.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=30000)
        p.wait_for_timeout(1500)
        p.evaluate("""() => { const a = window.__app; try{a.closeModal()}catch(e){}; try{a.setTutorial(false)}catch(e){}; }""")
        p.wait_for_timeout(400)
        info = p.evaluate("""() => {
          const bar = document.querySelector('#cmdForm');
          const r = bar.getBoundingClientRect();
          const out = { bar: [r.width, r.height, r.left, r.top] };
          out.kids = [...bar.children].map((el) => {
            const b = el.getBoundingClientRect();
            const st = getComputedStyle(el);
            return [el.id || el.className, +b.width.toFixed(1), +b.height.toFixed(1), b.left.toFixed(1), st.display];
          });
          out.barScroll = [bar.scrollWidth, bar.clientWidth];
          out.inputVal = document.querySelector('#cmdInput').getBoundingClientRect().width;
          out.font = getComputedStyle(document.querySelector('#cmdUndo')).fontSize;
          out.pad = document.querySelector('#padUndo').getBoundingClientRect().width;
          return out;
        }""")
        print(info)
        p.screenshot(path='/workspace/projects/smile-piping-3d/.temp/v129-bar-before.png')
        b.close()
    httpd.shutdown()


main()
