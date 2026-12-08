#!/usr/bin/env python3
"""v104 화면 비교용 — 같은 대형 장면을 3D · 2D 평면 · 좌대각 · 우대각 · P&ID 로 찍는다."""
import functools, http.server, json, os, socketserver, threading
from playwright.sync_api import sync_playwright

PORT = 8821
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
OUT = '/workspace/shots-v104'


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    os.chdir(ROOT)
    os.makedirs(OUT, exist_ok=True)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errs = []
    SCENE = open('tools/_scene-big.js').read()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.goto(f'{BASE}index.html?v=104', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
            localStorage.setItem('smilePiping3D.mode', '3d');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(800)
        page.evaluate("""async () => {
          const a = window.__app;
          a.__store = await import('./js/store.js?v=104');
          a.__dxf = await import('./js/dxf.js?v=104');
          try { a.closeModal(); } catch (e) {}
          try { a.setTutorial(false); } catch (e) {}
        }""")
        print('scene', page.evaluate(SCENE))
        page.wait_for_timeout(600)
        # 3D — 등각으로 전체가 보이게
        page.evaluate("() => { const a=window.__app; a.setMode('3d', true); try{a.setView('top');}catch(e){} a.toast('', {timeout:1}); }")
        page.wait_for_timeout(900)
        page.screenshot(path=f'{OUT}/01-3d-top.png')
        page.evaluate("() => { const a=window.__app; try{a.setView('iso');}catch(e){} }")
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/01b-3d-iso.png')
        for name, js in [
            ('02-plan', "() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.twoD.fit(); a.toast('', {timeout:1}); }"),
            ('03-iso-l', "() => { const a=window.__app; a.twoD.setView('iso-l'); a.twoD.fit(); a.toast('', {timeout:1}); }"),
            ('04-iso-r', "() => { const a=window.__app; a.twoD.setView('iso-r'); a.twoD.fit(); a.toast('', {timeout:1}); }"),
            ('05-pid', "() => { const a=window.__app; a.setMode('pid', true); a.twoD.fit(); a.toast('', {timeout:1}); }"),
        ]:
            page.evaluate(js)
            page.wait_for_timeout(600)
            page.screenshot(path=f'{OUT}/{name}.png')
            print('shot', name)
        # 2D 확대 — 엘보·밸브 접속 확인 (평면, 펌프 근처)
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(500)
        page.evaluate("""() => { const a=window.__app; const t = a.twoD;
          const p = a.state.equipment.find((e) => e.type === 'pump');
          t.cam.cx = p.x + 0.5; t.cam.cy = p.z + 0.6; t.cam.scale = 80; t.schedule(); }""")
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/06-plan-zoom.png')
        # 좌대각 확대
        page.evaluate("() => { const a=window.__app; a.twoD.setView('iso-l'); }")
        page.wait_for_timeout(500)
        page.evaluate("""() => { const a=window.__app; const t = a.twoD;
          const p = a.state.equipment.find((e) => e.type === 'pump');
          const m = t.fromWorld({x:p.x, y:p.y, z:p.z});
          t.cam.cx = m.u; t.cam.cy = m.v; t.cam.scale = 70; t.schedule(); }""")
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/07-iso-zoom.png')
        print('errors', errs[:5])
        ui = page.evaluate("""() => {
          const r = (id) => { const e = document.getElementById(id); if (!e) return null; const b = e.getBoundingClientRect();
            return { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height) }; };
          return { pad: r('twoPad'), bar: r('twoBar'), cmd: r('cmdForm'),
                   views: [...document.querySelectorAll('#twoViews [data-view]')].map((b) => b.dataset.view),
                   dirs: [...document.querySelectorAll('#twoPad [data-tpdir]')].map((b) => b.dataset.tpdir),
                   overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth };
        }""")
        print('ui', json.dumps(ui, ensure_ascii=False))
        browser.close()
    httpd.shutdown()


if __name__ == '__main__':
    raise SystemExit(main())
