#!/usr/bin/env python3
"""안드로이드 앱의 웹↔네이티브 다리(JS shim)를 실제 웹앱에 물려 확인한다.

MainActivity.kt 안의 injectNativeShim() JS 를 그대로 꺼내 브라우저에서 실행하고,
window.EasyPipe 자리에 가짜 브리지를 꽂아 다음이 실제로 불리는지 본다:
 1. JSON 저장(downloadText → a[download])  → EasyPipe.saveBase64(name.json, application/json)
 2. PNG 저장(data: → blob:)                → EasyPipe.saveBase64(name.png, image/png)
 3. window.print()                          → EasyPipe.printPage(landscape)
 4. 용지 방향 세로일 때                     → EasyPipe.printPage(false)
 5. 🎤 버튼                                 → EasyPipe.startVoice() (웹앱 안내문구 차단)

로컬: python3 tools/test_native_bridge.py
"""
import base64
import functools
import http.server
import json
import os
import re
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = '/workspace/projects/smile-piping-3d'
KOTLIN = os.path.join(ROOT, 'android-app', 'app', 'src', 'main', 'java', 'com', 'smile', 'easypipe', 'MainActivity.kt')
PORT = 8790
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


def extract_shim():
    src = open(KOTLIN, encoding='utf-8').read()
    m = re.search(r'val js = """\n(.*?)\n\s*"""\.trimIndent\(\)', src, re.S)
    if not m:
        raise SystemExit('MainActivity.kt 에서 shim JS 를 찾지 못했습니다')
    # Kotlin raw string 은 이스케이프가 없다 — JS 소스 그대로다.
    return m.group(1)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


MOCK = '''() => {
  window.__calls = [];
  window.EasyPipe = {
    saveBase64: function (n, b, m) { window.__calls.push({ fn: 'save', n: n, m: m, b64: b }); },
    printPage: function (l) { window.__calls.push({ fn: 'print', l: !!l }); },
    requestMic: function () { window.__calls.push({ fn: 'mic' }); },
    startVoice: function () { window.__calls.push({ fn: 'voice' }); },
    toast: function (t) { window.__calls.push({ fn: 'toast', t: t }); },
  };
  window.__printCalled = 0;
  return true;
}'''


def main():
    shim = extract_shim()
    print('shim 길이:', len(shim), '자')
    handler = functools.partial(Handler, directory=ROOT)
    srv = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    errs = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                                is_mobile=True, has_touch=True)
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto(f'http://127.0.0.1:{PORT}/?v=89', wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(700)
        if page.evaluate("() => !document.querySelector('#modalRoot').hidden"):
            page.evaluate("() => window.__app.closeModal()")
        page.evaluate(MOCK)
        page.add_script_tag(content=shim)
        check('0. shim 이 한 번만 붙는다 (__easyPipeNative)', page.evaluate('() => window.__easyPipeNative === true'))

        # 1. JSON 저장
        page.evaluate("() => window.__app.saveJson()")
        page.wait_for_function("() => window.__calls.some((c) => c.fn === 'save')", timeout=8000)
        call = page.evaluate("() => window.__calls.find((c) => c.fn === 'save')")
        raw = base64.b64decode(call['b64'])
        check('1. JSON 저장 → saveBase64 로 파일명·MIME 이 넘어간다',
              call['n'].startswith('smile-piping-') and call['n'].endswith('.json') and call['m'] == 'application/json',
              json.dumps({'n': call['n'], 'm': call['m']}, ensure_ascii=False))
        check('1. 넘어온 base64 가 실제 JSON 도면이다', raw.lstrip()[:1] == b'{' and b'"equipment"' in raw,
              raw[:30].decode('utf-8', 'replace'))

        # 2. PNG 저장 (data: URL → blob: → saveBase64)
        page.evaluate("() => window.__calls.length = 0")
        png = ('data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')
        page.evaluate("(u) => window.__app.downloadDataUrl('smile-piping-cut1.png', u)", png)
        page.wait_for_function("() => window.__calls.some((c) => c.fn === 'save')", timeout=8000)
        img = page.evaluate("() => window.__calls.find((c) => c.fn === 'save')")
        check('2. PNG 저장 → saveBase64(name.png, image/png)',
              img['n'] == 'smile-piping-cut1.png' and img['m'] == 'image/png',
              json.dumps({'n': img['n'], 'm': img['m']}, ensure_ascii=False))
        check('2. PNG 바이트가 그대로 넘어온다', base64.b64decode(img['b64'])[:8] == b'\x89PNG\r\n\x1a\n', '')

        # 3·4. 인쇄 — 가로(기본) / 세로
        page.evaluate("() => window.__calls.length = 0")
        page.evaluate("() => window.__app.doPrint()")
        page.wait_for_function("() => window.__calls.some((c) => c.fn === 'print')", timeout=5000)
        landscape = page.evaluate("() => window.__calls.find((c) => c.fn === 'print').l")
        page.evaluate("() => { const o = document.querySelector('#ppOrient'); o.value = 'portrait'; }")
        page.evaluate("() => window.__calls.length = 0")
        page.evaluate("() => window.__app.doPrint()")
        page.wait_for_function("() => window.__calls.some((c) => c.fn === 'print')", timeout=5000)
        portrait = page.evaluate("() => window.__calls.find((c) => c.fn === 'print').l")
        check('3. window.print() → printPage(가로=true) — 기본 A4 가로', landscape is True, str(landscape))
        check('4. 용지 방향 세로면 printPage(false)', portrait is False, str(portrait))

        # 5. 마이크 버튼 — 웹앱의 "지원하지 않습니다" 알림을 막고 네이티브 인식으로 넘긴다
        page.evaluate("() => window.__calls.length = 0")
        page.evaluate("() => document.querySelector('#cmdMic').click()")
        page.wait_for_timeout(400)
        calls = page.evaluate("() => window.__calls")
        check('5. 🎤 버튼 → startVoice() 로 넘어간다',
              any(c['fn'] == 'voice' for c in calls), json.dumps(calls, ensure_ascii=False))
        check('5. 웹앱의 "음성 인식을 지원하지 않습니다" 알림은 뜨지 않는다',
              not any(c['fn'] == 'toast' for c in calls), json.dumps(calls, ensure_ascii=False))
        page.evaluate("() => window.__app.runCommandLine('50에이 오른쪽 1000')")
        page.wait_for_timeout(300)
        check('5. 인식된 문장이 명령으로 실행된다 (배관 1개 그려짐)',
              page.evaluate("() => window.__app.state.pipes.length") >= 1,
              str(page.evaluate("() => window.__app.state.pipes.length")))

        check('6. shim 실행 중 페이지 오류 0건', not errs, '; '.join(errs[:3]))
        page.close()
        browser.close()

    bad = [r for r in results if not r[1]]
    print('\n' + ('전체 통과' if not bad else f'실패 {len(bad)}건') + f' / {len(results)}항목')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
