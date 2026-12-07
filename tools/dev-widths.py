import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8889
ROOT = '/workspace/projects/smile-piping-3d'


class Q(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


os.chdir(ROOT)
httpd = Q(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
threading.Thread(target=httpd.serve_forever, daemon=True).start()

with sync_playwright() as pw:
    b = pw.chromium.launch(args=['--disable-http-cache'])
    for w, h in [(320, 640), (360, 740), (375, 667), (390, 844), (414, 896), (768, 1024)]:
        c = b.new_context(viewport={'width': w, 'height': h})
        p = c.new_page()
        p.goto(f'http://127.0.0.1:{PORT}/?v=101', wait_until='domcontentloaded')
        p.wait_for_function('window.__app && window.__app.state', timeout=30000)
        p.wait_for_timeout(900)
        p.evaluate("()=>{const a=window.__app; try{a.closeModal();}catch(e){}}")
        p.evaluate("()=>window.__app.setMode('plan')")
        p.wait_for_timeout(500)
        r = p.evaluate("""() => { const d = document.documentElement;
          const g = (s) => { const e = document.querySelector(s); if (!e) return null; const q = e.getBoundingClientRect();
            return [Math.round(q.x), Math.round(q.y), Math.round(q.width), Math.round(q.height)]; };
          return { sw: d.scrollWidth, cw: d.clientWidth,
                   brand: g('.brand'), mode: g('#modeBar'), act: g('.top-actions'),
                   two: g('#twoBar'), cmd: g('#cmdForm') }; }""")
        print(w, json.dumps(r, ensure_ascii=False), flush=True)
        if w == 360:
            p.screenshot(path=os.path.join(ROOT, 'dev-360.png'), timeout=9000)
        c.close()
    b.close()
