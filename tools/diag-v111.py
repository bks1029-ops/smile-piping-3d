#!/usr/bin/env python3
"""빠른 진단 — P&ID prim 목록·뷰 상태 확인."""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8853
ROOT = '/workspace/projects/smile-piping-3d'
VER = sys.argv[1] if len(sys.argv) > 1 else '111'
MODE = sys.argv[2] if len(sys.argv) > 2 else 'pid'
VIEW = sys.argv[3] if len(sys.argv) > 3 else 'top'
BASE = f'http://127.0.0.1:{PORT}/'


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
SCENE = open(ROOT + '/tools/_scene-v111.js').read()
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
    print('scene', page.evaluate(SCENE))
    page.evaluate("([m,v])=>{const a=window.__app;a.setMode(m,true);a.twoD.setView(v);a.twoD.fit();}", [MODE, VIEW])
    page.wait_for_timeout(500)
    out = page.evaluate("""()=>{const a=window.__app;const t=a.twoD;const s=t.buildSheet();const by={};s.prims.forEach(p=>{const k=p.layer+':'+p.k;by[k]=(by[k]||0)+1});
      const pipes=s.prims.filter(p=>p.layer==='PIPE').map(p=>p.k==='p'?p.pts:(p.k==='l'?[p.a,p.b]:p.c));
      return {mode:t.mode,view:t.view,sheetMode:s.mode,by,n:s.prims.length,pipePrims:s.prims.filter(p=>p.layer==='PIPE').length, pipeSample:pipes.slice(0,14)};}""")
    print(json.dumps(out, ensure_ascii=False))
    print('errs', errs[:3])
    b.close()
httpd.shutdown()
