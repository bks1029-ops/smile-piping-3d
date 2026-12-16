#!/usr/bin/env python3
"""v122 작업용 — 펌프 모양 선택 창 · 펌프/배관 속성 패널 스크린샷."""
import functools, http.server, os, socketserver, threading
from playwright.sync_api import sync_playwright
PORT = 8884
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v122'
os.makedirs(OUT, exist_ok=True)
class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def end_headers(self):
        self.send_header('Cache-Control', 'no-store'); super().end_headers()
httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
with sync_playwright() as pw:
    b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
    for name, kw in [('desktop', {'viewport': {'width': 1000, 'height': 820}}),
                     ('mobile', {'viewport': {'width': 390, 'height': 844}, 'is_mobile': True, 'has_touch': True, 'device_scale_factor': 3})]:
        p = b.new_context(**kw).new_page()
        p.goto(f'http://127.0.0.1:{PORT}/index.html?v=122', wait_until='networkidle')
        p.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        p.reload(wait_until='networkidle'); p.wait_for_timeout(900)
        p.evaluate("()=>{try{window.__app.closeModal();}catch(e){}; window.__app.chooseAndAdd('pump', true);}")
        p.wait_for_timeout(600)
        p.screenshot(path=f'{OUT}/v122-pump-picker-{name}.png')
        p.evaluate("""async () => { const a = window.__app; const S = await import('./js/store.js?v=122');
          try { a.closeModal(); } catch (e) {}
          a.state.equipment.length = 0; a.state.pipes.length = 0;
          a.state.equipment.push(S.makeEquipment('pump', { pumpType: 'vertical', x: 0, y: 0, z: 0 }));
          a.rebuild();
          a.select('equipment', a.state.equipment[0].id); a.renderProps(); }""")
        p.wait_for_timeout(700)
        p.screenshot(path=f'{OUT}/v122-pump-props-{name}.png')
        # 배관 속성(맨 위 치수)
        p.evaluate("""async () => { const a = window.__app; const S = await import('./js/store.js?v=122');
          a.state.equipment.length = 0; a.state.pipes.length = 0;
          const pipe = S.makePipe({ bore: '50A', points: [{x:0,y:0.5,z:0},{x:2,y:0.5,z:0},{x:2,y:0.5,z:1.5}] });
          a.state.pipes.push(pipe); a.rebuild();
          a.select('pipe', pipe.id); a.renderProps(); }""")
        p.wait_for_timeout(700)
        p.screenshot(path=f'{OUT}/v122-pipe-props-{name}.png')
    b.close()
print('ok')
