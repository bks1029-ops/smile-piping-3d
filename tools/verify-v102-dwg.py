#!/usr/bin/env python3
"""v102 DWG 변환 연결 검증 — 실제 서버 없이 변환 API 를 흉내 내 앱 흐름을 확인한다.

 ① DWG 불러오기: .dwg 를 고르면 /convert/dwg-to-dxf 로 올리고, 돌아온 DXF 를 미리보기로 띄운다
 ② 참조 도면으로 깔기까지 이어진다
 ③ DWG 내보내기: 만든 DXF 를 /convert/dxf-to-dwg 로 보내고 .dwg 파일을 내려받는다
 ④ 서버가 죽어 있으면 안내 창(다시 시도 · DXF 안내)으로 넘어가고 앱은 멈추지 않는다
"""
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

APP_PORT = 8804
API_PORT = 8805
ROOT = '/workspace/projects/smile-piping-3d'
VER = '102'
FIXTURE = f'{ROOT}/tools/fixtures/sample-piping-plane.dxf'
results = []
last = {'upload': None, 'download': None}


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class AppHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


class ApiHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _cors(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Headers', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET,POST,OPTIONS')
        self.send_header('Access-Control-Expose-Headers', 'Content-Disposition,X-Convert-Ms')

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        if self.path.startswith('/health'):
            body = json.dumps({'ok': True, 'service': 'easypipe-dwg', 'engine': 'LibreDWG-mock',
                               'dwg2dxf': True, 'dxf2dwg': True, 'maxBytes': 16777216}).encode()
            self.send_response(200)
            self._cors()
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self._cors()
        self.end_headers()

    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0)
        raw = self.rfile.read(n) if n else b''
        last['upload'] = {'path': self.path, 'bytes': len(raw),
                          'has_dwg': b'AC10' in raw, 'has_dxf': b'SECTION' in raw}
        if self.path.endswith('/dwg-to-dxf'):
            body = open(FIXTURE, 'rb').read()
            name, ctype = 'converted.dxf', 'application/dxf'
        elif self.path.endswith('/dxf-to-dwg'):
            body = b'AC1024' + b'\x00' * 64 + b'MOCK-DWG'
            name, ctype = 'drawing.dwg', 'application/acad'
        else:
            self.send_response(404)
            self._cors()
            self.end_headers()
            return
        self.send_response(200)
        self._cors()
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Disposition', f'attachment; filename="{name}"')
        self.send_header('X-Convert-Ms', '420')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    os.chdir(ROOT)
    app = Quiet(('127.0.0.1', APP_PORT), functools.partial(AppHandler, directory=ROOT))
    api = Quiet(('127.0.0.1', API_PORT), ApiHandler)
    threading.Thread(target=app.serve_forever, daemon=True).start()
    threading.Thread(target=api.serve_forever, daemon=True).start()

    fake_dwg = f'{ROOT}/tools/fixtures/_mock-upload.dwg'
    with open(fake_dwg, 'wb') as f:
        f.write(b'AC1024' + b'\x00' * 128 + b'MOCK DWG HEADER')

    errors = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(f'http://127.0.0.1:{APP_PORT}/index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
            localStorage.setItem('smilePiping3D.mode', 'plan');
            localStorage.setItem('smilePiping3d.dwgApi', 'http://127.0.0.1:8805');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(800)
        page.evaluate("""() => { const a = window.__app;
          try { a.closeModal(); } catch (e) {}
          try { a.setTutorial(false); } catch (e) {}
          try { a.setViewbar(false); } catch (e) {}
          a.openDrawer && a.openDrawer(false); }""")

        # ① DWG 불러오기 — 파일 선택창에 mock .dwg 를 넣는다
        page.evaluate("""() => { const a = window.__app; a.dwgImportPick(); }""")
        page.set_input_files('#dwgFile', fake_dwg)
        page.wait_for_timeout(1200)
        up = last['upload'] or {}
        check('DWG 업로드 → /convert/dwg-to-dxf', up.get('path') == '/convert/dwg-to-dxf' and up.get('bytes', 0) > 32,
              json.dumps(up))
        check('업로드 내용이 DWG(AC10) 헤더', up.get('has_dwg') is True, str(up.get('has_dwg')))
        title = page.evaluate("() => (document.querySelector('#modalTitle') || {}).textContent || ''")
        check('변환된 DXF 미리보기 창', 'DWG' in title and 'DXF' in title, title[:60])
        body = page.evaluate("() => (document.querySelector('#modalBody') || {}).textContent || ''")
        check('미리보기에 도형 수·레이어', ('도형' in body) and ('T-101' in body or 'PIPE' in body or '레이어' in body), body[:80])

        # ② 참조 도면으로 깔기
        page.evaluate("""() => { const btns = [...document.querySelectorAll('#modalActions button')];
          const b = btns.find((x) => x.textContent.includes('참조 도면으로')); if (b) b.click(); }""")
        page.wait_for_timeout(900)
        ref = page.evaluate("() => { const r = window.__app.state.dxfRef; return r ? { n: r.prims.length, name: r.name } : null; }")
        check('참조 도면으로 깔림', bool(ref) and ref['n'] > 10, json.dumps(ref, ensure_ascii=False))

        # ③ DWG 내보내기 — 다운로드 이벤트
        page.evaluate("""async () => { const a = window.__app;
          const s = await import('./js/store.js?v=102');
          a.state.pipes.push(s.makePipe({ bore: '80A', points: [{x:1,y:1.5,z:1},{x:4,y:1.5,z:1}] }));
          a.rebuild();
        }""")
        page.wait_for_timeout(300)
        with page.expect_download(timeout=15000) as dl:
            page.evaluate("() => window.__app.dwgExport()")
        d = dl.value
        info = page.evaluate("() => window.__app.t ? 1 : 1")
        check('DWG 파일 내려받음', d.suggested_filename.endswith('.dwg'), d.suggested_filename)
        check('내보낸 DXF 가 서버로 감', (last['upload'] or {}).get('path') == '/convert/dxf-to-dwg'
              and (last['upload'] or {}).get('has_dxf') is True, json.dumps(last['upload']))

        # ④ 서버가 죽었을 때 — 안내 창
        page.evaluate("""() => { localStorage.setItem('smilePiping3d.dwgApi', 'http://127.0.0.1:9'); }""")
        page.evaluate("() => { const a = window.__app; if (a.closeModal) a.closeModal(); a.dwgExport(); }")
        page.wait_for_timeout(2500)
        body2 = page.evaluate("() => ((document.querySelector('#modalTitle') || {}).textContent || '') + ((document.querySelector('#modalBody') || {}).textContent || '')")
        check('서버 불통이면 안내 창(다시 시도·DXF)', ('다시 시도' in body2) and ('DXF' in body2), body2[:80])
        real = [e for e in errors if 'ERR_UNSAFE_PORT' not in e and 'ERR_CONNECTION_REFUSED' not in e
                and 'Failed to load resource' not in e]
        check('콘솔 오류 0(서버 끊김 안내 제외)', not real, str(real[:3]))
        page.screenshot(path=f'{ROOT}/preview-v102-dwg-ui.png')
        b.close()
    app.shutdown()
    api.shutdown()
    try:
        os.remove(fake_dwg)
    except OSError:
        pass
    ok = sum(1 for r in results if r[1])
    print(f'\n{ok}/{len(results)} PASS')
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
