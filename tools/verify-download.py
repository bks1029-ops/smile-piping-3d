#!/usr/bin/env python3
"""download.html 검증 — 390×844 실브라우저에서 깨짐·넘침 없음 + 기기 감지 3종.

v1.0.8(v96)부터 — 버튼에서 `이 기기` 배지·오른쪽 화살표(↓·→)를 모두 뺐다.
  · .fit / .arrow 요소 0개 · 두 버튼 글자에 화살표 0개 · 페이지에 `이 기기` 0회
  · 기기에 따른 골드 강조(.primary)만 남는다


로컬 정적 서버를 띄워 실제 HTTP로 연다(GitHub Pages와 같은 상대경로 동작 확인).
"""
import functools
import http.server
import json
import os
import re
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8794
ROOT = '/workspace/projects/smile-piping-3d'
URL = f'http://127.0.0.1:{PORT}/download.html'

UA_ANDROID = ('Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 '
              '(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36')
UA_IPHONE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 '
             '(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1')
UA_PC = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
         '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
UA_IPAD = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 '
           '(KHTML, like Gecko) Version/17.0 Safari/605.1.15')
UA_KAKAO = UA_ANDROID + ' KAKAOTALK 10.4.3'

results = []

# 최신 버전 — version.json이 정본 (버전이 올라가도 이 스크립트를 고칠 필요 없게)
_ver_json = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
APP_VER = _ver_json['versionName']
APK_NAME = f'easypipe-v{APP_VER}.apk'


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


MEASURE = r'''() => {
  const box = (sel) => { const el = document.querySelector(sel); if (!el) return null;
    const b = el.getBoundingClientRect();
    return {l: Math.round(b.left), r: Math.round(b.right), t: Math.round(b.top), b: Math.round(b.bottom),
            w: Math.round(b.width), h: Math.round(b.height), scrollW: el.scrollWidth, clientW: el.clientWidth}; };
  const over = [];
  document.querySelectorAll('.wrap *').forEach((n) => {
    const b = n.getBoundingClientRect();
    if (!b.width) return;
    if (b.right > innerWidth + 0.5 || b.left < -0.5) over.push((n.id || n.className || n.tagName) + ' ' + Math.round(b.left) + '~' + Math.round(b.right));
    if (n.scrollWidth > n.clientWidth + 1 && getComputedStyle(n).overflowX === 'visible') over.push('scroll:' + (n.id || n.className || n.tagName) + ' ' + n.scrollWidth + '>' + n.clientWidth);
  });
  return {
    devClass: document.body.className,
    hasDevHint: !!document.getElementById('devHint'),
    badge: document.querySelector('.badge').textContent.replace(/\s+/g, ' ').trim(),
    tagline: document.querySelector('.tagline').innerText,
    foot: document.querySelector('.foot').innerText.replace(/\s+/g, ' ').trim(),
    smileLeft: (document.body.innerText + document.documentElement.outerHTML).includes('스마일산업'),
    doc: {scrollW: document.documentElement.scrollWidth, clientW: document.documentElement.clientWidth,
          innerW: innerWidth, scrollH: document.documentElement.scrollHeight},
    primary: [...document.querySelectorAll('.dl-btn.primary')].map(e => e.id),
    apk: (() => { const a = document.getElementById('apkBtn'); return {href: a.getAttribute('href'), download: a.getAttribute('download'), type: a.getAttribute('type'), text: a.innerText.replace(/\s+/g, ' ').trim()}; })(),
    web: (() => { const a = document.getElementById('webBtn'); return {href: a.getAttribute('href'), text: a.innerText.replace(/\s+/g, ' ').trim()}; })(),
    fit: [...document.querySelectorAll('.fit')].map(e => e.closest('.dl-btn').id),
    fitCount: document.querySelectorAll('.fit').length,
    arrowCount: document.querySelectorAll('.arrow').length,
    btnArrows: [...document.querySelectorAll('.dl-btn')].map(e => (e.innerText.match(/[↓→]/g) || []).length),
    fitText: (document.body.innerText + document.documentElement.outerHTML).includes('이 기기'),
    icon: (() => { const i = document.querySelector('.app-icon'); return {src: i.currentSrc || i.src, w: i.naturalWidth, h: i.naturalHeight}; })(),
    overflow: over.slice(0, 8),
    cardAndroid: box('#cardAndroid'), cardIos: box('#cardIos'),
    kakaoShown: getComputedStyle(document.getElementById('kakaoWarn')).display,
    apkVer: document.querySelector('#apkBtn .s').textContent.replace(/\s+/g, ' ').trim(),
    metaVer: document.querySelector('.meta-line span').textContent.replace(/\s+/g, ' ').trim(),
  };
}'''


def run(ua, mobile, tag, shot=None, full=False, w=390, h=844, url=URL):
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2,
                            is_mobile=mobile, has_touch=mobile, user_agent=ua)
        pg = ctx.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append(str(e)))
        resp = pg.goto(url, wait_until='networkidle')
        check(f'[{tag}] HTTP {resp.status} download.html', resp.status == 200, url)
        pg.wait_for_timeout(250)
        m = pg.evaluate(MEASURE)
        print(f'[{tag}] {m["doc"]} primary={m["primary"]} dev={m["devClass"]!r}')
        print(f'[{tag}] badge={m["badge"]!r} tagline={m["tagline"]!r}')
        check(f'[{tag}] 배지 문구 — 스마일산업 없음', m['badge'] == '배관·설비 현장', m['badge'])
        check(f'[{tag}] 소개 문구 2줄 간결화',
              m['tagline'].strip() == '3D 배관을 그리고\n치수와 직관 절단 길이까지 한 번에.', repr(m['tagline']))
        check(f'[{tag}] 기기 안내 배너(devHint) 제거', not m['hasDevHint'], f"hasDevHint={m['hasDevHint']}")
        check(f'[{tag}] 페이지 전체에 "스마일산업" 0', not m['smileLeft'], f"smileLeft={m['smileLeft']}")
        check(f'[{tag}] 푸터 \'이지배관 · 문의 bks1029@gmail.com\'',
              '이지배관 · 문의 bks1029@gmail.com' in m['foot'], m['foot'])
        check(f'[{tag}] 가로 넘침 0', m['doc']['scrollW'] <= m['doc']['clientW'] + 0 and not m['overflow'],
              f'scrollW={m["doc"]["scrollW"]} clientW={m["doc"]["clientW"]} over={m["overflow"]}')
        check(f'[{tag}] 앱 아이콘 로드', m['icon']['w'] == 512 and m['icon']['h'] == 512, str(m['icon']))
        check('[apk] href/download/type', m['apk']['href'] == f'./downloads/{APK_NAME}'
              and m['apk']['download'] == f'이지배관-v{APP_VER}.apk'
              and m['apk']['type'] == 'application/vnd.android.package-archive', str(m['apk']))
        check('[web] 링크', m['web']['href'] == 'https://bks1029-ops.github.io/smile-piping-3d/', m['web']['href'])
        # 용량은 빌드마다 달라진다 — 버전 문자열과 형식만 본다(용량은 version.json 의 apkBytes)
        check(f'[{tag}] 버전 표기 v{APP_VER}',
              re.fullmatch(rf'v{re.escape(APP_VER)} · [\d.]+MB · Android 8\.0 이상', m['apkVer'] or '') is not None
              and m['metaVer'] == f'최신 v{APP_VER}', f"apk={m['apkVer']!r} meta={m['metaVer']!r}")
        check(f'[{tag}] 버튼 단순화 — .fit 배지 0 · .arrow 0 · 버튼 안 화살표 0',
              m['fitCount'] == 0 and m['arrowCount'] == 0 and sum(m['btnArrows']) == 0,
              f"fit={m['fitCount']} arrow={m['arrowCount']} btnArrows={m['btnArrows']}")
        check(f'[{tag}] 페이지에 "이 기기" 배지 문구 0회', not m['fitText'], f"fitText={m['fitText']}")
        if tag == 'android':
            check('[android] apk 버튼만 골드 강조(배지 없이)', m['primary'] == ['apkBtn'],
                  f'primary={m["primary"]}')
        if tag == 'iphone':
            check('[iphone] 웹 버튼 강조', m['primary'] == ['webBtn'], f'primary={m["primary"]}')
            check('[iphone] 아이폰 안내 카드가 먼저', m['cardIos']['t'] < m['cardAndroid']['t'],
                  f"ios={m['cardIos']['t']} android={m['cardAndroid']['t']}")
        if tag == 'pc':
            check('[pc] 웹 버튼 강조', m['primary'] == ['webBtn'], f'primary={m["primary"]}')
        if tag == 'ipad':
            check('[ipad] Macintosh UA + 터치 → 아이폰·웹 취급', m['primary'] == ['webBtn'] and 'is-ios' in m['devClass'],
                  f'primary={m["primary"]} dev={m["devClass"]}')
        if tag == 'kakao':
            check('[kakao] 다른 브라우저로 열기 안내 표시', m['kakaoShown'] == 'block', m['kakaoShown'])
        else:
            check(f'[{tag}] 카톡 안내 숨김', m['kakaoShown'] == 'none', m['kakaoShown'])
        check(f'[{tag}] 콘솔 오류 0', not errs, '; '.join(errs[:3]))

        if shot:
            pg.screenshot(path=shot, full_page=full)
            pg.screenshot(path='/workspace/tmp/download-full.png', full_page=True)
            print(f'[{tag}] saved {shot}')
        if tag == 'android':
            pg.evaluate("document.getElementById('apkBtn').click()")
            pg.wait_for_timeout(300)
            note = pg.evaluate("() => { const n=document.getElementById('dlNote'); return n ? n.innerText : null; }")
            check('[android] 다운로드 안내 문구 표시',
                  bool(note) and f'이지배관-v{APP_VER}.apk' in (note or ''), str(note))
            with pg.expect_download() as dl:
                pg.evaluate("() => { const a=document.getElementById('apkBtn'); const c=a.cloneNode(true); a.replaceWith(c); c.click(); }")
            d = dl.value
            print(f'[android] download suggested_filename={d.suggested_filename!r}')
            check('[android] APK 실제 다운로드 시작', 'apk' in d.suggested_filename.lower(), d.suggested_filename)
        b.close()


import os as _os
_apk = _os.path.join(ROOT, 'downloads', APK_NAME)
check(f'[file] downloads/{APK_NAME} 존재', _os.path.isfile(_apk),
      f'{_os.path.getsize(_apk) if _os.path.isfile(_apk) else 0} bytes')
check('[file] APK 크기 = version.json apkBytes',
      _os.path.isfile(_apk) and _os.path.getsize(_apk) == _ver_json.get('apkBytes'),
      f"{_os.path.getsize(_apk) if _os.path.isfile(_apk) else 0} vs {_ver_json.get('apkBytes')}")

functools.partial(Quiet, Handler)
socketserver.TCPServer.allow_reuse_address = True
httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
threading.Thread(target=httpd.serve_forever, daemon=True).start()

OUT = '/workspace/projects/smile-piping-3d/'
run(UA_ANDROID, True, 'android', shot=OUT + 'preview-download-mobile.png')
run(UA_IPHONE, True, 'iphone', shot='/workspace/tmp/download-iphone.png')
run(UA_PC, False, 'pc', shot='/workspace/tmp/download-pc.png')
run(UA_IPAD, True, 'ipad', w=834, h=1112)
run(UA_KAKAO, True, 'kakao', shot='/workspace/tmp/download-kakao.png')
run(UA_ANDROID, True, 'small360', w=360, h=640)
# 깃허브 페이지스 라이브 확인 (반영 후 실제 서버에서 같은 문구 검사)
run(UA_ANDROID, True, 'live', url='https://bks1029-ops.github.io/smile-piping-3d/download.html')

httpd.shutdown()
bad = [r for r in results if not r[1]]
print(f'\n=== {len(results) - len(bad)}/{len(results)} PASS ===')
for n, ok, d in results:
    if not ok:
        print('FAILED:', n, d)
