#!/usr/bin/env python3
"""v112 사용자 흐름 확인 — 명령창으로 45° 엘보 배관을 그린 뒤 2D 우대각 검사·스크린샷.

사용자 캡처 `34146` 처럼 명령으로 그린 도면에서 45° 엘보 벽선이 깨끗한지 본다.
"""
import functools
import http.server
import importlib.util
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8883
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v112'
os.makedirs(OUT, exist_ok=True)
spec = importlib.util.spec_from_file_location('v112', f'{ROOT}/tools/verify-v112.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CMDS = [
    '50a 오른쪽 1000',
    '45도 위 1000',
    '오른쪽 800',
    '45도 오프셋 500',
]


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    mod.results.clear()
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=112', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(700)
        page.evaluate("async()=>{const a=window.__app;a.__store=await import('./js/store.js?v=112');a.__dxf=await import('./js/dxf.js?v=112');try{a.closeModal()}catch(e){};try{a.setTutorial(false)}catch(e){}}")
        for c in CMDS:
            page.evaluate("(t)=>{try{window.__app.runCommandLine(t);}catch(e){}}", c)
            page.wait_for_timeout(250)
        info = page.evaluate("()=>({pipes:(window.__app.state.pipes||[]).length, eq:(window.__app.state.equipment||[]).map(e=>e.type)})")
        print('도면', info)
        mod.check('명령 4줄로 45° 엘보 2개 이상 생성', info['eq'].count('elbow45') >= 2, str(info['eq']))
        els = page.evaluate(mod.JS, ['iso-r'])
        print('iso-r 엘보', [(e['type'], e['nWalls']) for e in els])
        xs = sum(len(w['xs']) for e in els for w in e['walls'])
        fl = sum(w['flips'] for e in els for w in e['walls'])
        rv = sum(w['reverse'] for e in els for w in e['walls'])
        gaps = [max([g for g in (w['g0'], w['g1']) if g is not None] or [0]) for e in els for w in e['walls']]
        mod.check('명령 도면 — 자기 교차 0', xs == 0, f'{xs}건')
        mod.check('명령 도면 — 부호 반전 0', fl == 0, f'{fl}건')
        mod.check('명령 도면 — 역행 0', rv == 0, f'{rv}건')
        mod.check('명령 도면 — 끝점 틈 0.0mm', max(gaps or [0]) <= 0.0015, f'{max(gaps or [0])*1000:.1f}mm')
        page.evaluate("()=>{const a=window.__app;a.setMode('plan',true);a.twoD.setView('iso-r');a.twoD.fit();}")
        page.wait_for_timeout(700)
        page.screenshot(path=f'{OUT}/e2e-v112-iso-r.png')
        page.evaluate("()=>{const t=window.__app.twoD;t.cam.cx=t.cam.cx;t.cam.scale=600;t.schedule();}")
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/e2e-v112-iso-r-zoom.png')
        mod.check('콘솔 오류 0', not errs, str(errs[:3]))
        b.close()
    httpd.shutdown()
    ok = sum(1 for _, o, _ in mod.results if o)
    print(f'\n{ok}/{len(mod.results)} PASS')
    return 0 if ok == len(mod.results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
