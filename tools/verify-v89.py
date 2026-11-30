#!/usr/bin/env python3
"""v89 검증 — ① 첫 실행 업체명 입력 팝업 ② 사용 방법의 업체명 안내 ③ 브랜드 '이지배관' ④ 저장 호환.

검사 항목
 A. 첫 실행 팝업 — 업체명이 아직 없을 때 한 번 뜬다(안내 문구·빈 입력칸·placeholder·두 버튼)
 B. 저장하고 시작 — 입력값이 printCompany(localStorage)·인쇄 머리글/바닥글·인쇄 설정칸에 들어가고,
    다시 열면 팝업이 뜨지 않는다
 C. 건너뛰기 — 기본값 '이지배관'으로 시작하고 다시 묻지 않는다
 D. 브랜드 — 제목·헤더·마크·부제가 이지배관, 팝업을 닫은 화면에 '스마일산업' 표기 없음
 E. 사용 방법 — 업체명 등록·인쇄 칸에서 바꾸기 안내와 이지배관·최신 기능 문구
 F. 저장 호환 — localStorage 키(smilePiping3D.v1) 그대로, 기존 도면이 새 빌드에서도 열린다
 G. 업체명 마이그레이션 — 예전 기본값 '스마일산업'이 저장돼 있으면 '이지배관'으로 옮긴다
 H. 캐시 버스터 v=89 · 콘솔 오류 0 · 모바일 390×844 에서 팝업이 화면 안에 들어온다

로컬: python3 tools/verify-v89.py          (127.0.0.1:8788)
라이브: python3 tools/verify-v89.py --live
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8788
ROOT = '/workspace/projects/smile-piping-3d'
LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
BASE = LIVE if '--live' in sys.argv else f'http://127.0.0.1:{PORT}/'
VER = sys.argv[sys.argv.index('--ver') + 1] if '--ver' in sys.argv else '89'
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
  const modalOpen = !!(q('#modalRoot') && !q('#modalRoot').hidden);
  const modalText = modalOpen ? (q('#modalBody') || {}).innerText || '' : '';
  const bodyNoModal = (document.body.innerText || '').split(modalText).join('');
  return {
    title: document.title,
    brand: (q('#topbar .brand-text strong') || {}).textContent || '',
    mark: (q('#topbar .brand .mark') || {}).textContent || '',
    sub: (q('#topbar .brand-text span') || {}).textContent || '',
    desc: (q('meta[name="description"]') || {}).content || '',
    ppCompany: (q('#ppCompany') || {}).value,
    ppPlaceholder: (q('#ppCompany') || {}).placeholder,
    smile: (bodyNoModal.match(/스마일산업/g) || []).length,
    modalOpen,
    scriptSrc: [...document.querySelectorAll('script[src]')].map((s) => s.getAttribute('src')),
    cssHref: [...document.querySelectorAll('link[rel=stylesheet]')].map((s) => s.getAttribute('href')),
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
    vw: window.innerWidth,
    vh: window.innerHeight,
  };
}'''

ASK = '''() => {
  const q = (s) => document.querySelector(s);
  const modal = q('#modalRoot');
  const body = q('#modalBody') || {};
  const input = q('#companyAskInput');
  const btns = [...document.querySelectorAll('#modalActions button')].map((b) => b.textContent.trim());
  const rect = (el) => { if (!el) return null; const r = el.getBoundingClientRect();
    return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom) }; };
  return {
    open: !!(modal && !modal.hidden),
    title: (q('#modalTitle') || {}).textContent || '',
    hint: (body.innerText || ''),
    hasInput: !!input,
    value: input ? input.value : null,
    placeholder: input ? input.placeholder : '',
    maxLength: input ? input.maxLength : null,
    buttons: btns,
    card: rect(q('#modalRoot .modal-card')),
    inputBox: rect(input),
    btnBox: rect(q('#modalActions button:last-child')),
    vw: window.innerWidth, vh: window.innerHeight,
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
    focused: input ? document.activeElement === input : false,
  };
}'''

PRINT = '''() => {
  const a = window.__app;
  const png = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==';
  a.buildPrintSheet([{ id: 't1', title: '검증 컷', memo: '', url: png, bg: 'white' }], { perPage: 1 });
  const head = document.querySelector('#printSheet .ps-brand b');
  const foot = document.querySelector('#printSheet .ps-foot');
  return {
    brand: a.printBrand(), company: a.ppCompany,
    head: head ? head.textContent : '', foot: foot ? foot.textContent : '',
  };
}'''

HELP = '''() => {
  const body = document.querySelector('#modalBody') || {};
  const text = body.innerText || '';
  return {
    open: !document.querySelector('#modalRoot').hidden,
    title: (document.querySelector('#modalTitle') || {}).textContent || '',
    text,
    order: ['①', '②', '③', '④'].map((n) => text.indexOf(n)),
  };
}'''


def open_page(browser, viewport=None, mobile=False):
    errs = []
    kw = dict(viewport=viewport or {'width': 1440, 'height': 900})
    if mobile:
        kw.update(device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx = browser.new_context(**kw)
    page = ctx.new_page()
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(f'{BASE}?v={VER}', wait_until='networkidle')
    page.wait_for_function('window.__app && window.__app.state', timeout=30000)
    page.wait_for_timeout(900)
    return ctx, page, errs


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()

        # ── A·B. 첫 실행 팝업 → 저장하고 시작 ────────────────────
        ctx, page, errs = open_page(browser)
        a = page.evaluate(ASK)
        print(json.dumps(a, ensure_ascii=False))
        check('A. 업체명이 없으면 첫 실행에 팝업이 뜬다', a['open'], a['title'])
        check('A. 제목이 「업체명을 알려주세요」', a['title'].strip() == '업체명을 알려주세요', a['title'])
        check('A. 안내 문구가 인쇄·저장 업체명 안내다',
              '도면 인쇄·저장에 들어갈 업체명' in a['hint'] and '인쇄 설정에서 언제든 바꿀 수 있어요' in a['hint'],
              a['hint'].replace('\n', ' ')[:80])
        check('A. 입력칸은 비어 있고 placeholder 가 예시를 보여 준다',
              a['hasInput'] and a['value'] == '' and a['placeholder'] == '예) 스마일산업 / 개인 이름',
              json.dumps({'value': a['value'], 'ph': a['placeholder']}, ensure_ascii=False))
        check('A. 버튼이 「건너뛰기」·「저장하고 시작」',
              a['buttons'] == ['건너뛰기', '저장하고 시작'], json.dumps(a['buttons'], ensure_ascii=False))
        page.screenshot(path=os.path.join(ROOT, 'preview-v89-ask.png'))

        page.evaluate("() => { const i = document.querySelector('#companyAskInput'); i.value = '테스트배관'; }")
        page.evaluate("() => [...document.querySelectorAll('#modalActions button')].find((b) => b.textContent.trim() === '저장하고 시작').click()")
        page.wait_for_timeout(500)
        b = page.evaluate(PRINT)
        st = page.evaluate("() => ({ co: window.__app.ppCompany, ls: localStorage.getItem('smilePiping3D.printCompany'),"
                           " asked: localStorage.getItem('smilePiping3D.companyAsked'),"
                           " open: !document.querySelector('#modalRoot').hidden,"
                           " val: (document.querySelector('#ppCompany') || {}).value })")
        check('B. 저장하면 팝업이 닫히고 printCompany 에 입력값이 들어간다',
              (not st['open']) and st['ls'] == '테스트배관' and st['co'] == '테스트배관',
              json.dumps(st, ensure_ascii=False))
        check('B. 인쇄 설정 업체명 칸에도 같은 값', st['val'] == '테스트배관', st['val'])
        check('B. 인쇄 머리글·바닥글에 업체명이 자동 반영',
              b['head'].strip() == '테스트배관 3D 배관 도면' and b['foot'].strip().startswith('테스트배관'),
              json.dumps({'head': b['head'], 'foot': b['foot']}, ensure_ascii=False))
        check('B. 다시 묻지 않도록 표시를 남긴다', st['asked'] == '1', st['asked'])

        page.reload(wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(700)
        again = page.evaluate(ASK)
        check('B. 다음 실행에는 팝업이 다시 뜨지 않고 업체명이 남아 있다',
              (not again['open']) and page.evaluate("() => window.__app.ppCompany") == '테스트배관',
              f"open={again['open']}")

        # ── D. 브랜드 표기 (팝업이 닫힌 화면) ────────────────────
        br = page.evaluate(BRAND)
        check('D. 페이지 제목이 이지배관', br['title'] == '이지배관', br['title'])
        check('D. 헤더 제목이 이지배관', br['brand'].strip() == '이지배관', br['brand'])
        check("D. 헤더 마크가 'E'", br['mark'].strip() == 'E', br['mark'])
        check('D. 부제가 3D 배관 레이아웃', '3D 배관' in br['sub'], br['sub'])
        check('D. 설명(meta)에 이지배관·스마일산업 없음',
              '이지배관' in br['desc'] and '스마일산업' not in br['desc'], br['desc'])
        check('D. 화면 글자에 스마일산업 표기 없음', br['smile'] == 0, f"{br['smile']}건")
        check('H. css·js 를 v=89 로 부른다',
              all('v=89' in (x or '') for x in br['cssHref'] + br['scriptSrc']),
              json.dumps(br['cssHref'] + br['scriptSrc'], ensure_ascii=False))
        check('H. PC 콘솔 오류 0건', not errs, '; '.join(errs[:3]))

        # ── E. 사용 방법 팝업 ───────────────────────────────────
        page.evaluate("() => window.__app.openHelp()")
        page.wait_for_timeout(400)
        h = page.evaluate(HELP)
        ht = h['text']
        check('E. 「사용 방법」이 열리고 제목이 그대로다', h['open'] and h['title'] == '사용 방법', h['title'])
        check('E. 첫 실행 업체명 등록 안내가 있다',
              '내 업체명 등록' in ht and '회원가입' in ht and '머리글' in ht, '')
        check('E. 인쇄 화면 업체명 칸에서 바꿀 수 있다고 안내한다',
              '도면 인쇄 · 컷 담기' in ht and '업체명' in ht and '언제든' in ht, '')
        check('E. 인쇄 섹션에도 내 업체명이 들어간다고 적혀 있다',
              '처음 등록한 내 업체명이 그대로 들어가고' in ht, '')
        check('E. 이지배관 브랜드 문구로 시작한다', '이지배관 —' in ht, ht[:40].replace('\n', ' '))
        check('E. 안내 번호가 ①→④ 순서로 이어진다',
              all(v >= 0 for v in h['order']) and h['order'] == sorted(h['order']),
              json.dumps(h['order']))
        check('E. 앱의 사진첩·Downloads 저장·인쇄 창 안내가 있다',
              '포토 피커' in ht and 'Downloads' in ht and 'PDF' in ht, '')
        page.screenshot(path=os.path.join(ROOT, 'preview-v89-help.png'))
        page.evaluate("() => window.__app.closeModal()")
        page.wait_for_timeout(200)
        check('E. 사용 방법을 열고 닫는 동안 콘솔 오류가 없다', not errs, '; '.join(errs[:3]))
        ctx.close()

        # ── C. 건너뛰기 → 기본값 ─────────────────────────────────
        ctx, page, errs2 = open_page(browser)
        page.evaluate("() => [...document.querySelectorAll('#modalActions button')].find((b) => b.textContent.trim() === '건너뛰기').click()")
        page.wait_for_timeout(400)
        skip = page.evaluate("() => ({ co: window.__app.ppCompany, ls: localStorage.getItem('smilePiping3D.printCompany'),"
                             " asked: localStorage.getItem('smilePiping3D.companyAsked'),"
                             " open: !document.querySelector('#modalRoot').hidden })")
        check("C. 건너뛰면 기본값 '이지배관'으로 시작하고 팝업이 닫힌다",
              skip['co'] == '이지배관' and skip['ls'] == '이지배관' and (not skip['open']),
              json.dumps(skip, ensure_ascii=False))
        page.reload(wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(600)
        check('C. 건너뛴 뒤 다시 열어도 묻지 않는다',
              not page.evaluate(ASK)['open'], '')
        check('H. 건너뛰기 흐름 콘솔 오류 0건', not errs2, '; '.join(errs2[:3]))
        ctx.close()

        # ── E·F. 저장 호환 ───────────────────────────────────────
        ctx, page, errs3 = open_page(browser)
        page.evaluate("() => [...document.querySelectorAll('#modalActions button')].find((b) => b.textContent.trim() === '건너뛰기').click()")
        legacy = {
            'version': 1, 'connV': 2, 'name': 'v86에서 저장한 도면',
            'equipment': [], 'pipes': [],
            'floorPlan': {'src': None, 'aspect': 1, 'visible': True, 'opacity': 0.55,
                          'width': 12, 'rot': 0, 'x': 0, 'z': 0},
        }
        page.evaluate("(v) => localStorage.setItem('smilePiping3D.v1', JSON.stringify(v))", legacy)
        page.evaluate("() => { localStorage.setItem('smilePiping3D.printCompany', '스마일산업');"
                      " localStorage.removeItem('smilePiping3D.companyAsked'); }")
        page.reload(wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(600)
        kept = page.evaluate('() => ({ name: window.__app.state.name, co: window.__app.ppCompany,'
                             " val: (document.querySelector('#ppCompany') || {}).value, open: !document.querySelector('#modalRoot').hidden })")
        check('F. 기존 키(smilePiping3D.v1)의 도면이 그대로 열린다', kept['name'] == 'v86에서 저장한 도면', kept['name'])
        check("G. 예전 기본 업체명 '스마일산업'이 '이지배관'으로 옮겨지고 다시 묻지 않는다",
              kept['co'] == '이지배관' and kept['val'] == '이지배관' and (not kept['open']),
              json.dumps(kept, ensure_ascii=False))
        check('H. 저장 호환 흐름 콘솔 오류 0건', not errs3, '; '.join(errs3[:3]))
        ctx.close()

        # ── G. 모바일 390×844 ────────────────────────────────────
        ctx, page, errs4 = open_page(browser, {'width': 390, 'height': 844}, mobile=True)
        m = page.evaluate(ASK)
        check('H. 모바일 390 — 팝업이 화면 안에 들어오고 넘침이 없다',
              m['open'] and m['card']['l'] >= 0 and m['card']['r'] <= m['vw'] + 0.5
              and m['card']['t'] >= 0 and m['card']['b'] <= m['vh'] + 0.5 and m['overflowX'] <= 0.5,
              json.dumps({'card': m['card'], 'vw': m['vw'], 'vh': m['vh'], 'overflowX': m['overflowX']}, ensure_ascii=False))
        check('H. 모바일 390 — 입력칸과 「저장하고 시작」이 보인다',
              m['inputBox'] and m['inputBox']['b'] <= m['vh'] and m['btnBox'] and m['btnBox']['b'] <= m['vh'],
              json.dumps({'input': m['inputBox'], 'btn': m['btnBox']}, ensure_ascii=False))
        check('H. 모바일 390 — 콘솔 오류 0건', not errs4, '; '.join(errs4[:3]))
        page.screenshot(path=os.path.join(ROOT, 'preview-v89-ask-mobile.png'))
        ctx.close()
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
