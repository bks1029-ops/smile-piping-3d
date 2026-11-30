#!/usr/bin/env python3
"""이지배관 — 피처 그래픽(1024×500) 배경용 3D 렌더를 가로 화면에서 뽑는다."""
import base64
import functools
import http.server
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8822
ROOT = '/workspace/projects/smile-piping-3d'
OUT = os.path.join(ROOT, 'play-store-assets')
BASE = f'http://127.0.0.1:{PORT}/'


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    srv = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main():
    serve()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = browser.new_context(viewport={'width': 1024, 'height': 500}, device_scale_factor=2,
                                  is_mobile=False, has_touch=False, locale='ko-KR')
        ctx.add_init_script("""try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.printCompany', '');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
            localStorage.setItem('smilePiping3D.dimsAll', 'on');
          } catch (e) {}""")
        page = ctx.new_page()
        page.goto(BASE, wait_until='load')
        page.wait_for_timeout(2600)
        page.evaluate("() => window.__app.clearAll({silent: true})")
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
        url = page.evaluate("""() => { const a = window.__app; const V = a.camera.position.constructor; a.camAnim = null;
            a.controls.target.set(0.9, 1.25, 0.1);
            a.camera.position.copy(a.controls.target).addScaledVector(new V(0.95, 0.40, 1.0).normalize(), 7.2);
            a.controls.update();
            return a.captureView({white: false, dims: true}).url; }""")
        path = os.path.join(OUT, 'banner-scene.png')
        with open(path, 'wb') as f:
            f.write(base64.b64decode(url.split(',', 1)[1]))
        print('saved', path)
        browser.close()


if __name__ == '__main__':
    main()
