#!/usr/bin/env python3
"""P&ID 화면만 빠르게 그려 보는 스크립트 (개발 반복용)."""
import functools, http.server, json, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright

PORT = 8817
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


SCENE = open('/workspace/projects/smile-piping-3d/tools/_scene-big.js').read()


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errs = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.goto(f'{BASE}index.html?v=104', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
            localStorage.setItem('smilePiping3D.mode', 'pid');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(700)
        page.evaluate("""async () => {
          const a = window.__app;
          a.__store = await import('./js/store.js?v=104');
          a.__dxf = await import('./js/dxf.js?v=104');
          try { a.closeModal(); } catch (e) {}
          try { a.setTutorial(false); } catch (e) {}
        }""")
        info = page.evaluate(SCENE)
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.twoD.fit(); }")
        page.wait_for_timeout(300)
        d = page.evaluate("() => { const a=window.__app; const s=a.__dxf.buildPlan(a.state,{dimAll:true,view:'top'}); const ds=s.prims.filter(p=>p.k==='t'&&p.layer==='DIM').map(p=>p.s); const uniq=[...new Set(ds)]; return {n:ds.length, uniq}; }")
        print('dims', d)
        print('scene', info)
        page.evaluate("() => { const a=window.__app; a.setMode('pid', true); }")
        page.wait_for_timeout(400)
        page.evaluate("() => { const a=window.__app; a.toast('', {timeout:1}); a.twoD.fit(); }")
        page.wait_for_timeout(500)
        stats = page.evaluate("""() => {
          const a = window.__app; const t = a.twoD;
          const s = a.__dxf.buildPid(a.state, {});
          const b = s.bounds;
          return { w:+(b.max[0]-b.min[0]).toFixed(2), h:+(b.max[1]-b.min[1]).toFixed(2),
                   scale:+t.cam.scale.toFixed(1), chains: s.chains };
        }""")
        print('stats', stats)
        for name, js in [
            ('fit', "() => { const a=window.__app; a.twoD.fit(); }"),
            ('zoom2', "() => { const a=window.__app; const t=a.twoD; t.cam.scale *= 2.0; t.schedule(); }"),
        ]:
            page.evaluate(js)
            page.wait_for_timeout(350)
            page.screenshot(path=f'{ROOT}/preview-pid-{name}.png')
            print('shot', name)
        print('errors', errs[:4])
        browser.close()
    httpd.shutdown()


if __name__ == '__main__':
    raise SystemExit(main())
