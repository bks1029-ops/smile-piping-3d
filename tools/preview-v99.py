#!/usr/bin/env python3
"""v99 미리보기 — 장면마다 새 브라우저(첫 프레임)로 찍는다."""
import functools, http.server, os, socketserver, threading
from playwright.sync_api import sync_playwright

PORT = 8789
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'


class Q(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


SCENES = [
    ('preview-v99-cap.png', """() => {
      const a = window.__app, st = a.__store;
      a.clearAll({silent: true});
      const p = st.makePipe({bore:'150A', points:[{x:0,y:0,z:0},{x:0,y:0.42,z:0}]});
      a.state.pipes.push(p); a.rebuild();
      a.cmdCursor={x:0,y:0.42,z:0}; a.lastDirV={x:0,y:1,z:0}; a.cmdAxis='y'; a.cmdSign=1; a.cmdBore='150A';
      a.addFittingAtCursor('cap');
      a.runCommandLine('15a 니쁠');
      const t = st.makeEquipment('tee', {bore:'50A', bore1:'50A', bore2:'50A', conn:'forged',
        x:0.34, y:0.34, z:0.10, rot:0, branch:'up'});
      a.state.equipment.push(t);
      a.rebuild(); a.clearSelection();
    }"""),
    ('preview-v99-tee.png', """() => {
      const a = window.__app, st = a.__store;
      a.clearAll({silent: true});
      [['15A', 0.0, 0.30], ['50A', 0.34, 0.34], ['100A', 1.0, 0.50]].forEach(([b, x, y]) => {
        const t = st.makeEquipment('tee', {bore:b, bore1:b, bore2:b, conn:'forged', x, y, z:0, rot:0, branch:'up'});
        a.state.equipment.push(t);
      });
      a.rebuild(); a.clearSelection();
    }"""),
    ('preview-v99-cap-bores.png', """() => {
      const a = window.__app, st = a.__store;
      a.clearAll({silent: true});
      ['15A','25A','50A','100A','150A','200A'].forEach((b, i) => {
        const c = st.makeEquipment('cap', {bore:b, x: i * 0.65, y: 0.5, z:0, dir:[1,0,0]});
        a.state.equipment.push(c);
        const ex = st.capDims(b).E / 2;
        const p = st.makePipe({bore:b, points:[{x:i*0.65-ex-0.40,y:0.5,z:0},{x:i*0.65-ex,y:0.5,z:0}]});
        a.state.pipes.push(p);
      });
      a.rebuild(); a.clearSelection();
    }"""),
]


def main():
    os.chdir(ROOT)
    httpd = Q(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        for name, js in SCENES:
            b = pw.chromium.launch()
            ctx = b.new_context(viewport={'width': 1200, 'height': 820}, device_scale_factor=1)
            page = ctx.new_page()
            page.goto(f'{BASE}?v=99', wait_until='domcontentloaded')
            page.wait_for_function('window.__app && window.__app.state', timeout=30000)
            page.wait_for_timeout(1300)
            page.evaluate("""() => { const a=window.__app; try{a.closeModal()}catch(e){}
              try { localStorage.setItem('smilePiping3D.companyAsked','1'); } catch (e) {} }""")
            page.evaluate("""async () => { const a=window.__app;
              a.__THREE=await import('three'); a.__store=await import('./js/store.js?v=99'); }""")
            page.evaluate(js)
            page.wait_for_timeout(700)
            page.reload(wait_until='domcontentloaded')
            page.wait_for_function('window.__app && window.__app.state', timeout=30000)
            page.wait_for_timeout(1600)
            page.evaluate("""() => { const a=window.__app; try{a.closeModal()}catch(e){} }""")
            print(name, page.evaluate("""() => ({ n: window.__app.state.equipment.length,
              p: window.__app.state.pipes.length,
              cam: window.__app.camera.position.toArray().map((q) => +q.toFixed(2)) })"""))
            page.screenshot(path=os.path.join(ROOT, name))
            b.close()


if __name__ == '__main__':
    main()
