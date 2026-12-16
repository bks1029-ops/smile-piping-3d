#!/usr/bin/env python3
"""v122 — 펌프 3종 모양 3D 스크린샷 + 노즐 배관 연결 확인(작업용).

  · 각 모양을 놓고 흡입·토출 노즐 끝(tip)에서 배관을 한 칸씩 그어 붙인다.
  · 3D + 2D(평면·우대각) + P&ID 화면을 찍고, 노즐 tip 과 배관 끝의 거리를 찍는다.
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8889
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v122'
os.makedirs(OUT, exist_ok=True)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


BOOT = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=122');
  a.__dxf = await import('./js/dxf.js?v=122');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  const S = a.__store;
  a.__pumps = () => {
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null; a.focusView = null;
    const out = [];
    ['vertical', 'horizontal', 'side'].forEach((pt, i) => {
      const e = S.makeEquipment('pump', { pumpType: pt, x: i * 3.2, y: 0, z: 0 });
      a.state.equipment.push(e);
      const nz = S.equipNozzles(e);
      // 노즐 tip 에서 바깥으로 배관 한 칸 (그 자리에 딱 붙는지 = tip 좌표가 정본)
      nz.forEach((n) => {
        const L = 1.1;
        const p2 = { x: n.tip.x + n.axis.x * L, y: n.tip.y + n.axis.y * L, z: n.tip.z + n.axis.z * L };
        a.state.pipes.push(S.makePipe({ bore: n.bore, points: [n.tip, p2] }));
      });
      out.push({ pt, nozzles: nz.map((n) => ({ dir: n.dir, bore: n.bore, tip: n.tip, axis: n.axis })) });
    });
    a.rebuild();
    return out;
  };
  a.__frame = (x, y, z, d) => {
    a.camAnim = null;
    const c = a.controls;
    c.target.set(x, y, z);
    const dir = { x: 0.62, y: 0.48, z: 0.62 };
    const l = Math.hypot(dir.x, dir.y, dir.z);
    a.camera.position.set(x + dir.x / l * d, y + dir.y / l * d, z + dir.z / l * d);
    a.camera.lookAt(c.target);
    c.update();
  };
  return true;
}
"""


def main():
    tag = sys.argv[1] if len(sys.argv) > 1 else 'now'
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    boot = open(ROOT + '/tools/_scene-v122.js').read()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 1000, 'height': 760}, device_scale_factor=2)
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=122', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(700)
        page.evaluate(BOOT)
        info = page.evaluate("() => window.__app.__pumps()")
        print(json.dumps(info, ensure_ascii=False, indent=1))
        page.wait_for_timeout(400)
        # 각 펌프 하나씩 클로즈업
        for i, pt in enumerate(['vertical', 'horizontal', 'side']):
            page.evaluate("([x,y,z,d]) => window.__app.__frame(x,y,z,d)", [i * 3.2, 0.6, 0, 3.4])
            page.wait_for_timeout(450)
            page.screenshot(path=f'{OUT}/pump-{tag}-3d-{pt}.png')
        # 2D / P&ID
        page.evaluate("() => window.__app.setMode('plan', true)")
        for view in ['top', 'iso-r', 'front']:
            page.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", view)
            page.wait_for_timeout(500)
            page.locator('#canvas2d').screenshot(path=f'{OUT}/pump-{tag}-2d-{view}.png')
        page.evaluate("() => window.__app.setMode('pid', true)")
        page.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", 'top')
        page.wait_for_timeout(500)
        page.locator('#canvas2d').screenshot(path=f'{OUT}/pump-{tag}-pid-top.png')
        print('console errors:', errs[:4] if errs else 'none')
        b.close()


if __name__ == '__main__':
    main()
