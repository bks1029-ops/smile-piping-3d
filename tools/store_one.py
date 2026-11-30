#!/usr/bin/env python3
"""이지배관 스토어 스크린샷 1장씩 촬영 — python3 tools/store_one.py 1|2|3|4

헤드리스에서 WebGL 캔버스는 합성 타이밍이 밀려 예전 프레임이 찍히므로,
UI는 그대로 스크린샷하고 3D는 앱의 captureView(동기 렌더)로 뽑아 캔버스 자리에 합성한 뒤,
캔버스 위에 떠 있던 UI 패널(조이스틱·명령창·HUD 등)을 원래 스크린샷에서 잘라 다시 얹는다.
"""
import base64
import functools
import http.server
import io
import os
import socketserver
import sys
import threading

from PIL import Image
from playwright.sync_api import sync_playwright

PORT = 8821
ROOT = '/workspace/projects/smile-piping-3d'
OUT = os.path.join(ROOT, 'play-store-assets')
BASE = f'http://127.0.0.1:{PORT}/'
WHICH = sys.argv[1] if len(sys.argv) > 1 else '1'


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    srv = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def shot(page, name, dist=None, target=None, d=None):
    page.evaluate("""() => { const a = window.__app; a.camAnim = null;
        if (window.__cam) { a.camera.position.fromArray(window.__cam.p); a.controls.target.fromArray(window.__cam.t); a.controls.update(); }
        const d = document.querySelector('#dimLayer'); if (d) d.style.visibility = 'hidden'; }""")
    page.wait_for_timeout(500)
    print('  cam dist', round(page.evaluate("() => window.__app.camera.position.distanceTo(window.__app.controls.target)"), 2))

    meta = page.evaluate("""() => {
      const a = window.__app;
      const cv = a.renderer.domElement;
      const r = cv.getBoundingClientRect();
      const overlays = [];
      [...document.querySelectorAll('#viewport > *, #stage > *')].forEach((el) => {
        if (el === cv || el.id === 'dimLayer' || el.id === 'printSheet') return;
        const b = el.getBoundingClientRect();
        const st = getComputedStyle(el);
        if (b.width < 3 || b.height < 3 || st.display === 'none' || st.visibility === 'hidden') return;
        if (b.width * b.height > 0.85 * window.innerWidth * window.innerHeight) return;  // 화면 전체를 덮는 레이어 제외
        overlays.push([b.x, b.y, b.width, b.height]);
      });
      return { rect: [r.x, r.y, r.width, r.height], overlays, vw: window.innerWidth, vh: window.innerHeight };
    }""")
    if dist is not None:
        cap = page.evaluate("""([dist, t, d]) => {
            const a = window.__app; const V = a.camera.position.constructor; a.camAnim = null;
            a.controls.target.set(t[0], t[1], t[2]);
            a.camera.position.copy(a.controls.target).addScaledVector(new V(d[0], d[1], d[2]).normalize(), dist);
            a.controls.update();
            return a.captureView({ white: false, dims: true }).url;
          }""", [dist, list(target), list(d)])
    else:
        cap = page.evaluate("() => window.__app.captureView({ white: false, dims: true }).url")
    page.screenshot(path=os.path.join(OUT, '_ui.png'), timeout=90000)

    ui = Image.open(os.path.join(OUT, '_ui.png')).convert('RGB')
    gl = Image.open(io.BytesIO(base64.b64decode(cap.split(',', 1)[1]))).convert('RGB')
    s = ui.width / float(meta['vw'])
    rx, ry, rw, rh = [int(round(v * s)) for v in meta['rect']]
    gl = gl.resize((rw, rh), Image.LANCZOS)
    ui.paste(gl, (rx, ry))
    for ox, oy, ow, oh in meta['overlays']:
        box = (int(round(ox * s)), int(round(oy * s)), int(round(ox * s)) + int(round(ow * s)), int(round(oy * s)) + int(round(oh * s)))
        crop = Image.open(os.path.join(OUT, '_ui.png')).convert('RGB').crop(box)
        ui.paste(crop, (box[0], box[1]))
    ui.save(os.path.join(OUT, name))
    print('saved', name, len(meta['overlays']), 'overlays')


def cam(page, dist, target, d):
    page.evaluate("""([dist, t, d]) => {
      const a = window.__app; const V = a.camera.position.constructor; a.camAnim = null;
      a.controls.target.set(t[0], t[1], t[2]);
      a.camera.position.copy(a.controls.target).addScaledVector(new V(d[0], d[1], d[2]).normalize(), dist);
      a.controls.update();
      window.__cam = { p: a.camera.position.toArray(), t: a.controls.target.toArray() };
    }""", [dist, list(target), list(d)])
    page.wait_for_timeout(800)


def build_plant(page):
    page.evaluate("() => window.__app.clearAll({ silent: true })")
    page.wait_for_timeout(400)
    for t, x, z, extra in [('stank', -3.2, 0.2, {}), ('pump', -1.2, 1.0, {}),
                           ('hx', 1.6, -0.8, {'hxType': 'shell'}), ('panel', 3.9, 1.2, {})]:
        page.evaluate("""([t, x, z, extra]) => { const a = window.__app;
            a.controls.target.set(x, 0.5, z); a.addEquipment(t, extra); a.clearSelection(); }""", [t, x, z, extra])
        page.wait_for_timeout(200)
    page.evaluate("() => window.__app.setCmdCursor({x: -2.2, y: 0.9, z: 0.2}, false)")
    for cmd in ['150a 오른쪽 1200', '위로 1100', '오른쪽 1600', '앞으로 1200', '아래로 1000', '오른쪽 700']:
        page.evaluate("(c) => window.__app.runCommandLine(c)", cmd)
        page.wait_for_timeout(250)
    page.evaluate("() => window.__app.dismissToast()")


def build_run(page):
    page.evaluate("() => window.__app.clearAll({ silent: true })")
    page.wait_for_timeout(300)
    page.evaluate("() => document.querySelector('#pad45').click()")
    page.evaluate("() => document.querySelector('#btnConn').click()")
    page.wait_for_timeout(250)
    page.evaluate("() => window.__app.setCmdCursor({x: 0, y: 0.5, z: 0}, false)")
    for cmd in ['150a 오른쪽 4000', '45도 위 2000', '위로 1800', '오른쪽 3000', '볼밸브', '오른쪽 1200']:
        page.evaluate("(c) => window.__app.runCommandLine(c)", cmd)
        page.wait_for_timeout(300)
    page.evaluate("() => window.__app.dismissToast()")


def main():
    serve()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = browser.new_context(viewport={'width': 540, 'height': 960}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, locale='ko-KR')
        ctx.add_init_script("""try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.printCompany', '');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
            localStorage.setItem('smilePiping3D.dimsAll', 'on');
          } catch (e) {}""")
        page = ctx.new_page()
        page.goto(BASE, wait_until='load')
        page.wait_for_timeout(2600)
        page.evaluate("() => document.querySelector('#viewHud').click()")

        if WHICH == '1':
            build_plant(page)
            cam(page, 9.6, (0.5, 1.15, 0.15), (0.9, 0.4, 1.0))
            shot(page, 'screenshot-1.png')
        elif WHICH == '2':
            build_run(page)
            page.evaluate("() => { const i = document.querySelector('#cmdInput'); if (i) i.value = '45도 위 2000'; }")
            cam(page, 8.2, (3.2, 2.3, 0.0), (0.9, 0.38, 1.0))
            shot(page, 'screenshot-2.png', 8.2, (3.2, 2.3, 0.0), (0.9, 0.38, 1.0))
        elif WHICH == '3':
            build_run(page)
            page.evaluate("() => { const i = document.querySelector('#cmdInput'); if (i) i.value = '45도 위 2000'; }")
            page.evaluate("""() => { const a = window.__app; const ps = a.state.pipes;
                a.select('pipe', (ps[1] || ps[0]).id); }""")
            page.wait_for_timeout(700)
            page.evaluate("""() => {
              const b = document.querySelector('#props .prop-body');
              const el = document.querySelector('#props .cut-list') || document.querySelector('#props .cut-row');
              if (b && el) b.scrollTop += el.getBoundingClientRect().top - b.getBoundingClientRect().top - 20;
            }""")
            page.wait_for_timeout(400)
            cam(page, 6.4, (5.0, 1.9, 0.0), (0.9, 0.38, 1.0))
            shot(page, 'screenshot-3.png')
        elif WHICH == '4':
            build_plant(page)
            page.evaluate("() => { const i = document.querySelector('#cmdInput'); if (i) i.value = '150a 오른쪽 1200'; }")
            page.evaluate("() => window.__app.openPrintPanel()")
            page.wait_for_timeout(500)
            cam(page, 9.6, (0.5, 1.15, 0.15), (0.9, 0.4, 1.0))
            page.evaluate("() => document.querySelector('#ppAdd').click()")
            page.wait_for_timeout(700)
            cam(page, 8.0, (-1.1, 1.1, -0.3), (0.2, 0.45, 1.0))
            page.evaluate("() => document.querySelector('#ppAdd').click()")
            page.wait_for_timeout(800)
            print('cuts', page.evaluate("() => document.querySelectorAll('#ppList li').length"))
            page.evaluate("() => { const a = window.__app; a.dismissToast(); }")
            cam(page, 9.6, (0.5, 1.15, 0.15), (0.9, 0.4, 1.0))
            shot(page, 'screenshot-4.png')
            page.evaluate("""() => { const a = window.__app;
                a.ppPerPage = 1; a.ppOrient = 'landscape'; a.ppBom = true;
                return a.buildPrintSheet(a.cuts); }""")
            page.wait_for_timeout(700)
            page.emulate_media(media='print')
            page.wait_for_timeout(500)
            sheet = page.query_selector('#printSheet')
            if sheet:
                sheet.screenshot(path=os.path.join(OUT, 'a4-preview.png'), timeout=60000)
                print('saved a4-preview.png')
        browser.close()


if __name__ == '__main__':
    main()
