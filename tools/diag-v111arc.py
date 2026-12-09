#!/usr/bin/env python3
"""v111 2D 엘보 호 진단 — 실패 엘보의 호 끝점·벽선 끝점 좌표."""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8862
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
        page.evaluate(open(f'{ROOT}/tools/{scene}').read())
        out = page.evaluate("""(view)=>{
          const a=window.__app, dxf=a.__dxf, store=a.__store, st=a.state;
          const P=(q)=>dxf.projectPoint(q,view);
          const s=dxf.buildPlan(st,{view});
          const pipeP=s.prims.filter(p=>p.layer==='PIPE'&&p.k==='p');
          const res=[];
          (st.equipment||[]).forEach(e=>{
            if(e.type!=='elbow'&&e.type!=='elbow45') return;
            const faces=(store.equipConnectFaces(e)||[]).filter(f=>f&&f.tip).map(f=>P(f.tip));
            if(faces.length<2) return;
            const rw=store.boreOd(e.bore||e.bore1||'100A')/2;
            const near=(q)=>Math.min(Math.hypot(q[0]-faces[0][0],q[1]-faces[0][1]),Math.hypot(q[0]-faces[1][0],q[1]-faces[1][1]));
            const arcs=pipeP.filter(p=>p.pts.length>=6&&(near(p.pts[0])<rw*1.6||near(p.pts[p.pts.length-1])<rw*1.6));
            res.push({id:e.id,type:e.type,faces:faces.map(f=>f.map(v=>+v.toFixed(3))),
              arcs:arcs.map(p=>({n:p.pts.length,a:p.pts[0].map(v=>+v.toFixed(3)),b:p.pts[p.pts.length-1].map(v=>+v.toFixed(3))}))});
          });
          return res;
        }""", view)
        print(json.dumps(out, ensure_ascii=False, indent=1))
        print('errs', errs[:3])
        b.close()
    httpd.shutdown()


if __name__ == '__main__':
    main()
