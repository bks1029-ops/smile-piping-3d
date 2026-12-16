#!/usr/bin/env python3
"""모바일 카메라 확인용 임시 진단."""
import functools, http.server, importlib.util, json, os, socketserver, threading
from playwright.sync_api import sync_playwright

PORT = 8905
ROOT = '/workspace/projects/smile-piping-3d'
spec = importlib.util.spec_from_file_location('v', os.path.join(ROOT, 'tools/verify-v124.py'))
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


CAMS = r"""
() => { const a = window.__app; return {
  pos: a.camera.position.toArray().map((x) => +x.toFixed(2)),
  tgt: a.controls.target.toArray().map((x) => +x.toFixed(2)),
  fov: a.camera.fov, aspect: +a.camera.aspect.toFixed(3),
}; }
"""


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    v.PORT = PORT
    with sync_playwright() as pw:
        b, page, errs = v.boot(pw, 390, 844, mobile=True)
        print('after boot:', page.evaluate(CAMS))
        page.evaluate(v.SCENE_ELBOW_COLOR)
        page.wait_for_timeout(300)
        print('after scene:', page.evaluate(CAMS))
        page.screenshot(path='/tmp/cam_a.png')
        page.evaluate("() => { const a = window.__app; a.__look(3.7, 2.9, 5.2, 1.5, 1.0, 0); }")
        page.wait_for_timeout(300)
        print('after look:', page.evaluate(CAMS))
        page.wait_for_timeout(600)
        print('later:', page.evaluate(CAMS))
        page.screenshot(path='/tmp/cam_b.png')
        print('errs', errs[:3])
        b.close()
    httpd.shutdown()


if __name__ == '__main__':
    main()
