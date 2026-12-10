#!/usr/bin/env python3
"""v113 모바일 스모크 — 390×844(사용자 폰 크기)에서 명령 그리기·부속 붙이기·3D/2D/P&ID 전환·콘솔 오류 확인."""
import functools
import http.server
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8896
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v113'
os.makedirs(OUT, exist_ok=True)


class Q(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()


def main():
    os.chdir(ROOT)
    httpd = Q(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        p.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        p.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        p.goto(f'http://127.0.0.1:{PORT}/index.html?v=113', wait_until='networkidle')
        p.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        p.reload(wait_until='networkidle')
        p.wait_for_timeout(700)
        p.evaluate("()=>{try{window.__app.closeModal()}catch(e){};try{window.__app.setTutorial(false)}catch(e){}}")
        for c in ['80a 오른쪽 1500', '80x50 레듀샤', '위로 800', '엘보써서 오른쪽 1200', '50a 티 위로 600',
                  '게이트밸브', '오른쪽 500', '캡']:
            p.evaluate("(t)=>{try{window.__app.runCommandLine(t)}catch(e){}}", c)
            p.wait_for_timeout(220)
        info = p.evaluate("()=>({pipes:(window.__app.state.pipes||[]).length, eq:(window.__app.state.equipment||[]).map(e=>e.type)})")
        print('도면:', info)
        p.screenshot(path=f'{OUT}/v113-mobile-3d.png')
        for mode in ('2d-plan', '2d-pid'):
            m = 'plan' if mode == '2d-plan' else 'pid'
            p.evaluate("(m)=>{try{const a=window.__app;a.setMode(m,true);a.twoD.setView('plan');a.twoD.fit();}catch(e){}}", m)
            p.wait_for_timeout(700)
            p.screenshot(path=f'{OUT}/v113-mobile-{mode}.png')
        p.evaluate("()=>{window.__app.setMode('3d',true);}")
        p.wait_for_timeout(400)
        print('오류:', errs[:4])
        b.close()
    httpd.shutdown()
    return 0 if not errs else 1


if __name__ == '__main__':
    raise SystemExit(main())
