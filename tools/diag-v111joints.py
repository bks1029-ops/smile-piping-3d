#!/usr/bin/env python3
"""v111 진단 — 엘보 조인트·배관 끝 좌표 덤프."""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8855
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
        print('scene', page.evaluate(open(scene).read()))
        page.evaluate("()=>{const a=window.__app;a.setMode('pid',true);a.twoD.setView(window.__view||'iso-r');}")
        out = page.evaluate("""(view)=>{
          const a=window.__app; const dxf=a.__dxf; const store=a.__store;
          const eq=a.state.equipment.filter(e=>e.type==='elbow'||e.type==='elbow45');
          const res=[];
          eq.forEach(e=>{
            const faces=(store.equipConnectFaces(e)||[]).filter(f=>f&&f.tip);
            res.push({id:e.id,type:e.type,
              faces:faces.map(f=>({nid:f.nid,tip:f.tip,p:dxf.projectPoint(f.tip,view)})),
              pos:dxf.projectPoint(e,view)});
          });
          const pipes=a.state.pipes.map(p=>({id:p.id,bore:p.bore,pts:p.points.map(q=>dxf.projectPoint(q,view))}));
          return {view,eq:res,pipes};
        }""", view)
        print(json.dumps(out, ensure_ascii=False, indent=1))
        print('errs', errs[:3])
        b.close()
    httpd.shutdown()


if __name__ == '__main__':
    main()
