#!/usr/bin/env python3
"""v124 장면 사진 — 대표 장면을 여러 각도에서 찍는다 (임시 도구)."""
import functools, http.server, importlib.util, json, os, socketserver, threading
from playwright.sync_api import sync_playwright

PORT = 8904
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v124'
spec = importlib.util.spec_from_file_location('v', os.path.join(ROOT, 'tools/verify-v124.py'))
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def cam(page, pos, tgt):
    page.evaluate("([p, t]) => { const a = window.__app; a.__look(p[0], p[1], p[2], t[0], t[1], t[2]); }", [pos, tgt])
    page.wait_for_timeout(220)


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    v.PORT = PORT
    with sync_playwright() as pw:
        b, page, errs = v.boot(pw, 1200, 900)
        s = page.evaluate(v.SCENE_HERO)
        page.wait_for_timeout(400)
        cam(page, (3.2, 2.1, 3.0), (1.8, 0.9, 0))
        page.evaluate(v.TAP, s['B'])
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/v124-20-hero-preview-iso.png')
        k = page.evaluate(v.COMMIT, s)
        page.wait_for_timeout(500)
        print('hero:', json.dumps({x: k[x] for x in ('nPipes', 'nElbows', 'minPath', 'minElbow', 'toast')}, ensure_ascii=False))
        cam(page, (3.2, 2.1, 3.0), (1.8, 0.9, 0))
        page.screenshot(path=f'{OUT}/v124-21-hero-iso.png')
        cam(page, (1.75, 0.9, 3.6), (1.75, 0.9, 0))
        page.screenshot(path=f'{OUT}/v124-22-hero-front.png')
        cam(page, (2.0, 2.9, 2.4), (1.8, 0.85, 0))
        page.screenshot(path=f'{OUT}/v124-23-hero-high.png')
        cam(page, (2.6, 1.25, 1.6), (1.8, 0.85, 0))
        page.screenshot(path=f'{OUT}/v124-24-hero-close.png')

        # 꺾임 모서리 씬
        s2 = page.evaluate(v.SCENE_CORNER)
        page.wait_for_timeout(300)
        cam(page, (1.9, 1.5, 2.6), (1.2, 0.95, 0))
        page.evaluate(v.TAP, s2['B'])
        page.wait_for_timeout(350)
        page.screenshot(path=f'{OUT}/v124-25-corner-preview.png')
        k2 = page.evaluate(v.COMMIT, s2)
        page.wait_for_timeout(400)
        print('corner:', json.dumps({x: k2[x] for x in ('nPipes', 'nElbows', 'minPath', 'minElbow')}, ensure_ascii=False))
        cam(page, (1.9, 1.5, 2.6), (1.2, 0.95, 0))
        page.screenshot(path=f'{OUT}/v124-26-corner-done.png')

        print('errs:', errs[:3])
        b.close()
    httpd.shutdown()


if __name__ == '__main__':
    main()
