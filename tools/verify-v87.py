#!/usr/bin/env python3
"""v87 검증 — 브랜드 이름 변경(스마일산업 3D 배관 → 이지배관)과 기존 저장 도면 호환.

검사 항목
 A. 브랜드 표기 — 페이지 제목·헤더·설명·인쇄 업체명 기본값이 '이지배관', 화면에 '스마일산업' 없음
 B. 인쇄 도면 머리글·바닥글 — 업체명 기본값이 '이지배관'으로 들어간다
 C. 저장 호환 — localStorage 키(smilePiping3D.v1) 그대로, 기존 도면이 새 빌드에서도 열린다
 D. 업체명 마이그레이션 — 예전 기본값 '스마일산업'이 저장돼 있으면 '이지배관'으로 옮긴다
 E. 캐시 버스터 — html 이 css/js 를 v=87 로 부른다
 F. 콘솔 오류 0 · 모바일 390×844 가로 넘침 없음

로컬: python3 tools/verify-v87.py          (127.0.0.1:8787)
라이브: python3 tools/verify-v87.py --live
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8787
ROOT = '/workspace/projects/smile-piping-3d'
LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
BASE = LIVE if '--live' in sys.argv else f'http://127.0.0.1:{PORT}/'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


BRAND = '''() => {
  const q = (s) => document.querySelector(s);
  const txt = document.body.innerText || '';
  return {
    title: document.title,
    brand: (q('#topbar .brand-text strong') || {}).textContent || '',
    mark: (q('#topbar .brand .mark') || {}).textContent || '',
    sub: (q('#topbar .brand-text span') || {}).textContent || '',
    desc: (q('meta[name="description"]') || {}).content || '',
    ppCompany: (q('#ppCompany') || {}).value,
    ppPlaceholder: (q('#ppCompany') || {}).placeholder,
    smile: (txt.match(/스마일산업/g) || []).length,
    smileHtml: (document.documentElement.innerHTML.match(/스마일산업/g) || []).length,
    brandText: ((q('#topbar .brand') || {}).innerText || ''),
    scriptSrc: [...document.querySelectorAll('script[src]')].map((s) => s.getAttribute('src')),
    cssHref: [...document.querySelectorAll('link[rel=stylesheet]')].map((s) => s.getAttribute('href')),
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
    vw: window.innerWidth,
  };
}'''

PRINT = '''() => {
  const a = window.__app;
  const png = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==';
  a.ppCompany = a.ppCompany;                       // 기본값 그대로
  a.buildPrintSheet([{ id: 't1', title: '검증 컷', memo: '', url: png, bg: 'white' }], { perPage: 1 });
  const head = document.querySelector('#printSheet .ps-brand b');
  const foot = document.querySelector('#printSheet .ps-foot');
  return {
    brand: a.printBrand(),
    head: head ? head.textContent : '',
    foot: foot ? foot.textContent : '',
    company: a.ppCompany,
  };
}'''


def main():
    errs = []
    with sync_playwright() as p:
        browser = p.chromium.launch()

        # ── PC 1440 ────────────────────────────────────────────
        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.goto(BASE + '?v=87', wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(700)
        b = page.evaluate(BRAND)
        print(json.dumps(b, ensure_ascii=False))
        check('A. 페이지 제목이 이지배관', b['title'] == '이지배관', b['title'])
        check('A. 헤더 제목이 이지배관', b['brand'].strip() == '이지배관', b['brand'])
        check("A. 헤더 마크가 'E' (스마일산업 'S' 아님)", b['mark'].strip() == 'E', b['mark'])
        check('A. 부제가 3D 배관 레이아웃', '3D 배관' in b['sub'], b['sub'])
        check('A. 설명(meta)에 이지배관, 스마일산업 없음',
              '이지배관' in b['desc'] and '스마일산업' not in b['desc'], b['desc'])
        check('A. 인쇄 업체명 기본값·placeholder 이지배관',
              b['ppCompany'] == '이지배관' and b['ppPlaceholder'] == '이지배관',
              f"{b['ppCompany']} / {b['ppPlaceholder']}")
        check('A. 화면 글자에 스마일산업 없음', b['smile'] == 0, f"화면 {b['smile']}건")
        check('A. HTML 소스에 스마일산업 없음(마이그레이션 예외 제외)', b['smileHtml'] == 0, f"소스 {b['smileHtml']}건")
        check('E. css·js 를 v=87 로 부른다',
              all('v=87' in (x or '') for x in b['cssHref'] + b['scriptSrc']),
              json.dumps(b['cssHref'] + b['scriptSrc'], ensure_ascii=False))

        pr = page.evaluate(PRINT)
        check('B. 인쇄 머리글이 「이지배관 3D 배관 도면」',
              pr['head'].strip() == '이지배관 3D 배관 도면', pr['head'])
        check('B. 인쇄 바닥글이 이지배관으로 시작', pr['foot'].strip().startswith('이지배관'), pr['foot'])
        page.wait_for_timeout(200)
        page.screenshot(path=os.path.join(ROOT, 'preview-v87-brand.png'))

        # ── C. 기존 저장 도면 호환 ──────────────────────────────
        legacy = {
            'version': 1, 'connV': 2, 'name': 'v86에서 저장한 도면',
            'equipment': [], 'pipes': [],
            'floorPlan': {'src': None, 'aspect': 1, 'visible': True, 'opacity': 0.55,
                          'width': 12, 'rot': 0, 'x': 0, 'z': 0},
        }
        page.evaluate("(v) => localStorage.setItem('smilePiping3D.v1', JSON.stringify(v))", legacy)
        page.evaluate("() => localStorage.setItem('smilePiping3D.printCompany', '스마일산업')")
        page.reload(wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(600)
        kept = page.evaluate('() => ({ name: window.__app.state.name, co: window.__app.ppCompany,'
                             " val: (document.querySelector('#ppCompany') || {}).value })")
        check('C. 기존 키(smilePiping3D.v1)의 도면이 그대로 열린다', kept['name'] == 'v86에서 저장한 도면', kept['name'])
        check("D. 예전 기본 업체명 '스마일산업'이 '이지배관'으로 옮겨진다",
              kept['co'] == '이지배관' and kept['val'] == '이지배관',
              json.dumps(kept, ensure_ascii=False))
        check('F. PC 콘솔 오류 0건', not errs, '; '.join(errs[:3]))
        page.close()

        # ── 모바일 390×844 ─────────────────────────────────────
        errs2 = []
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                                is_mobile=True, has_touch=True)
        page.on('console', lambda m: errs2.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs2.append('pageerror: ' + str(e)))
        page.goto(BASE + '?v=87', wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(900)
        m = page.evaluate(BRAND)
        check('F. 모바일 390 — 헤더에 이지배관이 보이고 가로 넘침이 없다',
              '이지배관' in m['brandText'] and m['overflowX'] <= 0.5,
              json.dumps({'brand': m['brandText'].replace('\n', ' '), 'overflowX': m['overflowX'],
                          'vw': m['vw']}, ensure_ascii=False))
        check('F. 모바일 390 — 콘솔 오류 0건', not errs2, '; '.join(errs2[:3]))
        page.screenshot(path=os.path.join(ROOT, 'preview-v87-mobile.png'))
        page.close()
        browser.close()

    bad = [r for r in results if not r[1]]
    print('\n' + ('전체 통과' if not bad else f'실패 {len(bad)}건') + f' / {len(results)}항목')
    return 1 if bad else 0


if __name__ == '__main__':
    if '--live' not in sys.argv:
        handler = functools.partial(Handler, directory=ROOT)
        srv = Quiet(('127.0.0.1', PORT), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    sys.exit(main())
