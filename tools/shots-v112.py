#!/usr/bin/env python3
"""v112 화면 확인 — 45° 엘보 접합부 확대 스크린샷 (사용자 `34146` 2D 우대각).

사용: python3 tools/shots-v112.py before|after [SCENE]
  · 각 엘보의 두 접합면 중앙으로 카메라를 옮겨 1,200 px/m 로 찍는다(관 114mm → 화면 137px).
  · 샷: shots-v112/{tag}-{view}-{n}.png
"""
import functools
import http.server
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8880
ROOT = '/workspace/projects/smile-piping-3d'
TAG = sys.argv[1] if len(sys.argv) > 1 else 'after'
SCENE = sys.argv[2] if len(sys.argv) > 2 else '_scene-v112.js'
OUT = '/workspace/shots-v112'
SCALE = int(os.environ.get('SCALE', '1200'))
os.makedirs(OUT, exist_ok=True)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


JS = r"""
([view]) => {
  const a = window.__app, dxf = a.__dxf, store = a.__store;
  const out = [];
  (a.state.equipment || []).forEach((e) => {
    if (!e || (e.type !== 'elbow' && e.type !== 'elbow45')) return;
    const faces = (store.equipConnectFaces(e) || []).filter((f) => f && f.tip);
    if (faces.length < 2) return;
    const p0 = dxf.projectPoint(faces[0].tip, view), p1 = dxf.projectPoint(faces[1].tip, view);
    out.push({ id: e.id, type: e.type, cx: (p0[0] + p1[0]) / 2, cy: (p0[1] + p1[1]) / 2 });
  });
  return out;
}
"""


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=112', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate("async(v)=>{const a=window.__app;a.__store=await import('./js/store.js?v='+v);a.__dxf=await import('./js/dxf.js?v='+v);try{a.closeModal()}catch(e){};try{a.setTutorial(false)}catch(e){}}", '112')
        page.evaluate(open(f'{ROOT}/tools/{SCENE}').read())
        page.evaluate("()=>{window.__app.setMode('plan',true);}")
        for view in ('iso-r', 'iso-l', 'front', 'top'):
            page.evaluate("(v)=>{const a=window.__app;a.twoD.setView(v);a.twoD.fit();}", view)
            page.wait_for_timeout(350)
            els = page.evaluate(JS, [view])
            for n, e in enumerate(els):
                page.evaluate("([cx,cy,s])=>{const t=window.__app.twoD;t.cam.cx=cx;t.cam.cy=cy;t.cam.scale=s;t.schedule();}", [e['cx'], e['cy'], SCALE])
                page.wait_for_timeout(260)
                path = f"{OUT}/{TAG}-{view}-{n}.png"
                page.screenshot(path=path)
                print('shot', path, e['type'], f"({e['cx']:.2f},{e['cy']:.2f})")
        b.close()
    httpd.shutdown()


if __name__ == '__main__':
    main()
