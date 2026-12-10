#!/usr/bin/env python3
"""v113 확대 미리보기 — 용접 경계선이 실제로 보이는지 접합부를 아주 가까이에서 촬영."""
import functools
import http.server
import importlib.util
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8898
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v113'
os.makedirs(OUT, exist_ok=True)
spec = importlib.util.spec_from_file_location('v113', f'{ROOT}/tools/verify-v113.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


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
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={'width': 900, 'height': 700}, device_scale_factor=2)
        p.goto(f'http://127.0.0.1:{PORT}/index.html?v=113', wait_until='networkidle')
        p.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        p.reload(wait_until='networkidle')
        p.wait_for_timeout(400)
        p.evaluate(mod.SETUP)
        s1 = p.evaluate(mod.SCENE1)
        p.wait_for_timeout(300)
        j = s1['joint']
        e = s1['elbowFace']
        # 티 왼쪽 — 레듀샤 맞댐
        p.evaluate("(j)=>{const a=window.__app;a.camAnim=null;a.controls.minDistance=0.05;a.camera.position.set(j.x-0.10,j.y+0.07,0.13);a.controls.target.set(j.x-0.03,j.y,0);a.controls.update();}", j)
        p.wait_for_timeout(400)
        p.screenshot(path=f'{OUT}/z1-tee-reducer.png')
        # 티 오른쪽 — 배관 맞댐
        p.evaluate("(j)=>{const a=window.__app;a.camAnim=null;a.camera.position.set(j.x+0.16,j.y+0.10,0.16);a.controls.target.set(j.x+0.10,j.y,0);a.controls.update();}", j)
        p.wait_for_timeout(400)
        p.screenshot(path=f'{OUT}/z2-tee-pipe.png')
        # 엘보 — 배관·티와 맞붙는 자리
        p.evaluate("(e)=>{const a=window.__app;a.camAnim=null;a.camera.position.set(e.x-0.14,e.y+0.10,0.18);a.controls.target.set(e.x-0.06,e.y+0.02,0);a.controls.update();}", e)
        p.wait_for_timeout(400)
        p.screenshot(path=f'{OUT}/z3-elbow.png')
        b.close()
    httpd.shutdown()


if __name__ == '__main__':
    main()
