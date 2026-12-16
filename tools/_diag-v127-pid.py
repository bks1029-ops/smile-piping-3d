#!/usr/bin/env python3
"""v127 진단 — P&ID iso-r 프림 목록에서 큰 삼각형(정체불명) 찾기."""
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8918
ROOT = '/workspace/projects/smile-piping-3d'


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    scene = open(ROOT + '/tools/_scene-v127.js').read()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        page = b.new_page(viewport={'width': 1100, 'height': 820})
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=127', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(500)
        page.evaluate(scene)
        page.evaluate("() => window.__app.__scene('main')")
        page.evaluate("() => window.__app.setMode('pid', true)")
        page.wait_for_timeout(200)
        page.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", 'iso-r')
        page.wait_for_timeout(300)
        out = page.evaluate("""() => {
          const a = window.__app;
          const dxf = a.__dxf;
          const pid = dxf.buildPid(a.state, { view: 'iso-r' });
          const dump = [];
          pid.prims.forEach((p, i) => {
            if (p.layer !== 'FITTING') return;
            const pts0 = p.k === 'l' ? [p.a, p.b] : (p.pts || []);
            const bx0 = Math.min(...pts0.map(q=>q[0])), bx1 = Math.max(...pts0.map(q=>q[0])), by0 = Math.min(...pts0.map(q=>q[1])), by1 = Math.max(...pts0.map(q=>q[1]));
            if (bx1 < -0.4 || bx0 > 1.2 || by1 < 0.1 || by0 > 1.3) return;
            const pts = p.k === 'l' ? [p.a, p.b] : (p.pts || []);
            dump.push({ i, k: p.k, layer: p.layer, n: pts.length, a: pts[0] && [+pts[0][0].toFixed(2), +pts[0][1].toFixed(2)], b: pts[pts.length-1] && [+pts[pts.length-1][0].toFixed(2), +pts[pts.length-1][1].toFixed(2)] });
          });
          const fits = a.state.equipment.filter(e => ['valve','ball','check','bfly','elbow','elbow45'].includes(e.type)).map(e => ({ type: e.type, name: e.name, x: e.x, y: e.y, z: e.z, iso: dxf.projectPoint({x:e.x,y:e.y,z:e.z}, 'iso-r').map(v=>+v.toFixed(2)) }));
          return { dump, fits };
        }""")
        print(json.dumps(out, ensure_ascii=False))
        b.close()


if __name__ == '__main__':
    main()
