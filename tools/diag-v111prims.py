#!/usr/bin/env python3
"""v111 진단 2 — buildPid prims (FITTING/PIPE) 좌표 덤프."""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8856
ROOT = '/workspace/projects/smile-piping-3d'
VER = '111'
BASE = f'http://127.0.0.1:{PORT}/'


class Q(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    scene = sys.argv[1] if len(sys.argv) > 1 else 'tools/_scene-v111a.js'
    view = sys.argv[2] if len(sys.argv) > 2 else 'iso-r'
    layers = (sys.argv[3] if len(sys.argv) > 3 else 'FITTING').split(',')
    os.chdir(ROOT)
    httpd = Q(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 390, 'height': 844})
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto(BASE + f'index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.mode','pid');}""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate("""async()=>{const a=window.__app;a.__store=await import('./js/store.js?v=%s');a.__dxf=await import('./js/dxf.js?v=%s');try{a.closeModal()}catch(e){};try{a.setTutorial(false)}catch(e){}}""" % (VER, VER))
        page.evaluate(open(scene).read())
        out = page.evaluate("""([view,layers])=>{
          const a=window.__app; const s=a.__dxf.buildPid(a.state,{view});
          const pick=s.prims.filter(p=>layers.includes(p.layer)).map(p=>({k:p.k,layer:p.layer,
            pts:(p.pts||[]).map(q=>[+q[0].toFixed(3),+q[1].toFixed(3)]),
            a:p.a&&[+p.a[0].toFixed(3),+p.a[1].toFixed(3)],
            b:p.b&&[+p.b[0].toFixed(3),+p.b[1].toFixed(3)],
            c:p.c&&[+p.c[0].toFixed(3),+p.c[1].toFixed(3)], r:p.r&&+p.r.toFixed(3)}));
          return pick;
        }""", [view, layers])
        for p in out:
            print(json.dumps(p, ensure_ascii=False))
        print('errs', errs[:3])
        b.close()
    httpd.shutdown()


if __name__ == '__main__':
    main()
