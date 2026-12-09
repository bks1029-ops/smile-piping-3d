#!/usr/bin/env python3
"""v111 진단 3 — buildPlan prims 덤프(영역 필터)."""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8857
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
    scene = sys.argv[1]
    view = sys.argv[2]
    x0, y0, x1, y1 = [float(v) for v in sys.argv[3:7]]
    layers = sys.argv[7].split(',') if len(sys.argv) > 7 else ['PIPE', 'PIPE-CENTER']
    os.chdir(ROOT)
    httpd = Q(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 390, 'height': 844})
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto(BASE + f'index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate("""async()=>{const a=window.__app;a.__store=await import('./js/store.js?v=%s');a.__dxf=await import('./js/dxf.js?v=%s');try{a.closeModal()}catch(e){};try{a.setTutorial(false)}catch(e){}}""" % (VER, VER))
        page.evaluate(open(scene).read())
        out = page.evaluate("""([view,box,layers])=>{
          const a=window.__app; const s=a.__dxf.buildPlan(a.state,{view});
          const inBox=(q)=>q&&q[0]>=box[0]&&q[0]<=box[2]&&q[1]>=box[1]&&q[1]<=box[3];
          return s.prims.filter(p=>layers.includes(p.layer)).map(p=>{
            const pts=p.k==='p'?p.pts:(p.k==='l'?[p.a,p.b]:(p.k==='c'||p.k==='a')?[p.c]:[]);
            return {k:p.k,layer:p.layer,pts:pts.map(q=>[+q[0].toFixed(3),+q[1].toFixed(3)]),r:p.r};
          }).filter(p=>p.pts.some(inBox));
        }""", [view, [x0, y0, x1, y1], layers])
        for p in out:
            print(json.dumps(p, ensure_ascii=False))
        print('errs', errs[:3])
        b.close()
    httpd.shutdown()


if __name__ == '__main__':
    main()
