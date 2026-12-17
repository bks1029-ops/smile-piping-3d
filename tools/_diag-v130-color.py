#!/usr/bin/env python3
"""v130 색상 칩 클릭 진단 — 밸브에서 칩이 안 먹는 이유 확인 (임시)."""
import functools, http.server, os, socketserver, threading
from playwright.sync_api import sync_playwright

PORT = 8931
ROOT = '/workspace/projects/smile-piping-3d'
import importlib.util
spec = importlib.util.spec_from_file_location('v', os.path.join(ROOT, 'tools/verify-v130.py'))
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'])
        page = b.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        page.on('pageerror', lambda e: print('PAGEERROR', e))
        page.on('console', lambda m: print('CONSOLE', m.type, m.text[:200]) if m.type == 'error' else None)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=130')
        page.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        page.wait_for_timeout(1500)
        page.evaluate(v.SETUP)
        s = page.evaluate("() => window.__app.__sceneOne('valve')")
        print('scene', s)
        page.evaluate('([k, id]) => window.__app.__pick(k, id)', ['equipment', s['equip']])
        page.evaluate(v.FRAME)
        print('panel', page.evaluate('() => window.__app.__panel()')['now'])
        print('sel', page.evaluate('() => JSON.stringify(window.__app.selection)'),
              page.evaluate('() => window.__app.selectedSpecs().length'))
        box = page.evaluate("""() => { const c = document.querySelector('.color-chip[data-col="#ef4444"]');
            const r = c.getBoundingClientRect(); const p = document.getElementById('props').getBoundingClientRect();
            return { chip: [r.left, r.top, r.width, r.height], panel: [p.left, p.top, p.width, p.height],
                     hidden: document.getElementById('props').hidden,
                     top: document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)?.outerHTML.slice(0, 120) }; }""")
        print('box', box)
        page.click('.color-chip[data-col="#ef4444"]')
        page.evaluate(v.FRAME)
        print('after click spec', page.evaluate('([k, id]) => window.__app.__spec(k, id)', ['equipment', s['equip']]))
        print('toast', page.evaluate("() => (document.querySelector('#toastHost .toast') || {}).textContent || ''"))
        print('panel now', page.evaluate('() => window.__app.__panel()')['now'])
        # JS로 직접 눌러 보기
        page.evaluate("""() => document.querySelector('.color-chip[data-col="#ef4444"]').click()""")
        page.evaluate(v.FRAME)
        print('after js click spec', page.evaluate('([k, id]) => window.__app.__spec(k, id)', ['equipment', s['equip']]))
        b.close()
    httpd.shutdown()


if __name__ == '__main__':
    main()
