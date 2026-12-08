#!/usr/bin/env python3
"""v105 눈으로 보기 — 대형 장면의 P&ID 확대 컷(탱크·펌프·열교환기)과 작은 ㄷ자 장면."""
import functools
import http.server
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8833
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = '105'
OUT = '/workspace/shots-v105'


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    os.makedirs(OUT, exist_ok=True)
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto(f'{BASE}index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(700)
        page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
        }}""")
        page.evaluate(open('tools/_scene-big.js').read())
        page.wait_for_timeout(400)
        page.evaluate("() => { const a=window.__app; a.setMode('pid', true); }")
        page.wait_for_timeout(700)

        def look(px, pz, scale, path):
            page.evaluate("""([cx, cz, sc]) => { const t=window.__app.twoD;
              t.cam.cx = cx; t.cam.cy = cz; t.cam.scale = sc; t.schedule(); }""", [px, pz, scale])
            page.wait_for_timeout(450)
            page.screenshot(path=path)
            print('shot', path)

        look(-5.4, -2.6, 110, f'{OUT}/20-pid-hx.png')       # 열교환기
        look(3.4, -0.6, 80, f'{OUT}/21-pid-tank-pump.png')  # 탱크·펌프 접속부
        look(0.5, -5.2, 55, f'{OUT}/22-pid-header.png')     # 헤더

        # 3D · 다른 2D 보기가 그대로인지(회귀) — 스크린샷으로 눈 확인
        page.evaluate("() => { const a=window.__app; a.setMode('3d', true); try{a.setView('iso');}catch(e){} a.toast('', {timeout:1}); }")
        page.wait_for_timeout(900)
        page.screenshot(path=f'{OUT}/25-3d-iso.png')
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('iso-l'); a.twoD.fit(); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(600)
        page.screenshot(path=f'{OUT}/26-plan-iso-l.png')
        page.evaluate("() => { const a=window.__app; a.twoD.setView('front'); a.twoD.fit(); }")
        page.wait_for_timeout(600)
        page.screenshot(path=f'{OUT}/27-plan-front.png')

        # 작은 ㄷ자 장면
        page.evaluate("""() => {
          const a = window.__app; const store = a.__store;
          a.state.pipes = []; a.state.equipment = [];
          a.cmdBore = '50A'; a.cmdCursor = { x: 0, y: 1.5, z: 0 };
          a.execOps([{ op: 'bore', bore: '50A' },
            { op: 'seg', axis: 'x', sign: 1, meters: 1.2 },
            { op: 'seg', axis: 'y', sign: 1, meters: 1.0 },
            { op: 'seg', axis: 'z', sign: 1, meters: 1.2 },
          ], { source: 'test' });
          const t1 = store.makeEquipment('tank', { x: 1.6, y: 0, z: 0, name: 'T-101' });
          const p1 = store.makeEquipment('pump', { x: 1.9, y: 0, z: 1.9, name: 'P-101' });
          a.state.equipment.push(t1, p1);
          a.rebuild();
        }""")
        page.wait_for_timeout(600)
        page.evaluate("() => { const t=window.__app.twoD; t.fit(); }")
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/23-pid-small.png')
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.twoD.fit(); }")
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/24-plan-small.png')
        print('errors', errs[:3])
        browser.close()
    httpd.shutdown()


if __name__ == '__main__':
    raise SystemExit(main())
