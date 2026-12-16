#!/usr/bin/env python3
"""v124 진단 — 대표 장면의 잇기 후보 전부를 찍어 본다 (임시)."""
import functools, http.server, json, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright

PORT = 8903
ROOT = '/workspace/projects/smile-piping-3d'
import importlib.util
spec = importlib.util.spec_from_file_location('v', os.path.join(ROOT, 'tools/verify-v124.py'))
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


DUMP = r"""
() => {
  const a = window.__app;
  const st = a.linkRoute;
  if (!st) return { err: 'no route', toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' };
  return st.cands.map((c, i) => ({
    i, len: +c.len.toFixed(2), col: c.colCount || 0,
    hits: (c.colHits || []).map((h) => h.name),
    score: +(c.score || 0).toFixed(2), al: c.al == null ? null : +c.al.toFixed(2),
    elbows: (c.elbows || []).length,
    pts: c.points.map((p) => [+p.x.toFixed(2), +p.y.toFixed(2), +p.z.toFixed(2)]),
  }));
}
"""


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    v.PORT = PORT
    with sync_playwright() as pw:
        b, page, errs = v.boot(pw)
        s = page.evaluate(v.SCENE_HERO)
        page.wait_for_timeout(400)
        page.evaluate(v.TAP, s['B'])
        page.wait_for_timeout(500)
        d = page.evaluate(DUMP)
        print(json.dumps(d, ensure_ascii=False, indent=1))
        print('toast:', page.evaluate("()=>(document.querySelector('#toastHost .toast')||{}).textContent||''"))
        print('errs:', errs[:3])
        b.close()
    httpd.shutdown()


if __name__ == '__main__':
    main()
