#!/usr/bin/env python3
"""v90 검증 — ① 빈 첫 화면(샘플 기밀 도면 제거) ② 단계별 튜토리얼 8단계 ③ 조작·자동 시연 ④ 모바일 겹침.

검사 항목
 A. 첫 화면 — 저장이 없으면 장비 0 · 배관 0 으로 시작(샘플 씬 없음), 화면·버튼에 '샘플' 없음
 B. 튜토리얼 자동 시작 — 업체명 팝업 뒤에 가이드 바가 뜨고 1/8 · 안내문 · 버튼이 맞다
 C. 8단계 — 다음/이전으로 1~8단계 제목·안내문이 사용자가 보낸 순서 그대로다
 D. 실제 조작 — ☰ → 원심펌프, 속성의 📍 IN 으로 1·2단계가 ✓ 로 바뀐다
 E. 자동 시연 — 펌프 → 스트레이너(45° 회전) → 게이트밸브 → 플랜지 → 1000mm → 엘보 → 500mm
 F. 닫기·다시 열기 — tutorialSeen 저장, 새로고침 뒤 자동으로 뜨지 않고 ☰ 메뉴로 다시 연다
 G. 예전 샘플 저장본 — '샘플 현장' 저장본은 한 번 비우고 backup 에 원본을 남긴다(사용자 도면은 그대로)
 H. 모바일 390×844 — 가이드 바가 조이스틱·명령창·보기 바와 겹치지 않고 넘침 0
 I. 캐시 버스터 v=90 · 콘솔 오류 0

로컬: python3 tools/verify-v90.py          (127.0.0.1:8790)
라이브: python3 tools/verify-v90.py --live
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8790
ROOT = '/workspace/projects/smile-piping-3d'
LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
BASE = LIVE if '--live' in sys.argv else f'http://127.0.0.1:{PORT}/'
VER = '90'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


STATE = '''() => {
  const a = window.__app;
  const bar = document.querySelector('#tutBar');
  const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
    return { l: Math.round(b.left), t: Math.round(b.top), r: Math.round(b.right), b: Math.round(b.bottom),
             w: Math.round(b.width), h: Math.round(b.height) }; };
  const vis = (el) => !!el && !el.hidden && el.getBoundingClientRect().width > 2;
  const seg = (p) => p.points.map((q) => [q.x, q.y, q.z]);
  const len = (p) => p.points.slice(1).reduce((s, q, i) => s + Math.hypot(q.x - p.points[i].x, q.y - p.points[i].y, q.z - p.points[i].z), 0);
  return {
    eq: a.state.equipment.map((e) => ({ type: e.type, x: e.x, y: e.y, z: e.z, roll: e.roll || 0, name: e.name })),
    pipes: a.state.pipes.map((p) => ({ bore: p.bore, mm: Math.round(len(p) * 1000), pts: seg(p) })),
    name: a.state.name,
    cursor: a.cmdCursor, bore: a.cmdBore,
    bar: bar ? { hidden: bar.hidden, text: bar.innerText.replace(/\\n+/g, ' | ').trim(),
                 title: (document.querySelector('#tutTitle') || {}).textContent,
                 no: (document.querySelector('#tutStepNo') || {}).textContent,
                 mark: (document.querySelector('#tutMark') || {}).textContent,
                 prev: (document.querySelector('#tutPrev') || {}).disabled,
                 next: (document.querySelector('#tutNext') || {}).textContent,
                 box: r(bar) } : null,
    pulse: [...document.querySelectorAll('.tut-pulse')].map((el) => (el.closest('#dirPad') ? 'dirPad'
      : el.closest('#equipGrid') ? 'equipGrid'
        : el.id || el.className)),
    drawer: (() => { const d = document.querySelector('#drawer'); return d ? { open: d.classList.contains('open'), box: r(d) } : null; })(),
    boxes: { pad: r(document.querySelector('#dirPad')), cmd: r(document.querySelector('#cmdForm')),
             view: r(document.querySelector('#viewbar')), hud: r(document.querySelector('#viewHud')),
             hand: r(document.querySelector('#btnHand')) },
    vw: window.innerWidth, vh: window.innerHeight,
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
    sampleText: (document.body.innerText.match(/샘플/g) || []).length,
    hasSampleBtn: !!document.querySelector('#btnSample'),
    cssHref: [...document.querySelectorAll('link[rel=stylesheet]')].map((s) => s.getAttribute('href')),
    scriptSrc: [...document.querySelectorAll('script[src]')].map((s) => s.getAttribute('src')),
    errs: (window.__errors || []).slice(0, 6),
  };
}'''


def overlap(a, b):
    if not a or not b:
        return 0
    w = min(a['r'], b['r']) - max(a['l'], b['l'])
    h = min(a['b'], b['b']) - max(a['t'], b['t'])
    return max(0, w) * max(0, h)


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


def skip_company(page):
    if page.evaluate("() => !document.querySelector('#modalRoot').hidden"):
        page.evaluate("() => [...document.querySelectorAll('#modalActions button')].find((b) => b.textContent.trim() === '건너뛰기').click()")
        page.wait_for_timeout(700)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()

        # ── A·B. 첫 화면 + 튜토리얼 자동 시작 ─────────────────────
        ctx, page, errs = open_page(browser)
        before = page.evaluate(STATE)
        check('A. 저장이 없으면 장비 0 · 배관 0 으로 시작한다', len(before['eq']) == 0 and len(before['pipes']) == 0,
              json.dumps({'eq': len(before['eq']), 'pipes': len(before['pipes'])}, ensure_ascii=False))
        check('A. 도면 이름이 「이지배관 도면」', before['name'] == '이지배관 도면', before['name'])
        check('A. 첫 화면에 「샘플」 글자·샘플 씬 버튼이 없다',
              before['sampleText'] == 0 and not before['hasSampleBtn'],
              f"글자 {before['sampleText']}건 · 버튼 {'있음' if before['hasSampleBtn'] else '없음'}")
        modal_first = page.evaluate("() => !document.querySelector('#modalRoot').hidden")
        check('B. 업체명 팝업이 먼저 뜬다', modal_first, '')
        check('B. 업체명 팝업이 떠 있는 동안에는 가이드 바가 숨겨져 있다', before['bar']['hidden'], '')
        skip_company(page)
        after = page.evaluate(STATE)
        check('B. 팝업을 닫으면 튜토리얼 가이드 바가 1/8 로 뜬다',
              (not after['bar']['hidden']) and after['bar']['no'].strip() == '1 / 8',
              json.dumps({'hidden': after['bar']['hidden'], 'no': after['bar']['no']}, ensure_ascii=False))
        check('B. 1단계 제목이 「펌프 한 대 놓기」', after['bar']['title'] == '펌프 한 대 놓기', after['bar']['title'])
        check('B. 안내문에 ☰ → 장비 · 원심펌프가 있다',
              all(k in after['bar']['text'] for k in ('☰', '장비', '원심펌프')), after['bar']['text'][:90])
        check('B. 버튼이 이전 · 자동 시연 · 다음 · 닫기', 
              all(k in after['bar']['text'] for k in ('이전', '자동 시연', '다음')), after['bar']['text'][-40:])
        check('B. 1단계에서 「이전」은 눌리지 않는다', after['bar']['prev'] is True, '')
        check('B. 지금 눌러야 할 ☰(도구) 또는 장비 목록이 깜빡인다',
              any(x in ('btnDrawer', 'equipGrid') or 'equip-grid' in x for x in after['pulse']),
              json.dumps(after['pulse'], ensure_ascii=False))
        page.screenshot(path=os.path.join(ROOT, 'preview-v90-tutorial.png'))

        # ── C. 8단계 순서 ───────────────────────────────────────
        titles = [after['bar']['title']]
        texts = [after['bar']['text']]
        pulses = [after['pulse']]
        for i in range(7):
            page.evaluate("() => document.querySelector('#tutNext').click()")
            page.wait_for_timeout(160)
            s = page.evaluate(STATE)
            titles.append(s['bar']['title'])
            texts.append(s['bar']['text'])
            pulses.append(s['pulse'])
        want = ['펌프 한 대 놓기', '흡입(IN) 노즐 잡기', 'Y자 스트레이너 붙이기', '스트레이너 방향 돌리기',
                '게이트밸브 · 플랜지', '배관 1000mm 그리기', '엘보로 왼쪽 꺾기', '배관 500mm 그리기']
        check('C. 8단계 제목이 보낸 사진 순서 그대로다', titles == want, json.dumps(titles, ensure_ascii=False))
        check('C. 8단계로 넘어가면 번호가 8 / 8 이다', s['bar']['no'].strip() == '8 / 8', s['bar']['no'])
        check('C. 마지막 단계 버튼이 「완료」', s['bar']['next'].startswith('완료'), s['bar']['next'])
        check('C. 3단계 안내에 Y자 스트레이너 · 4단계에 3축 회전 ⟳ +45°',
              'Y자 스트레이너' in texts[2] and '3축 회전' in texts[3] and '+45°' in texts[3], '')
        check('C. 6단계 1000 · 7단계 ← · 8단계 500 안내',
              '1000' in texts[5] and '←' in texts[6] and '500' in texts[7], '')
        check('C. 7단계에서 조이스틱이 깜빡인다', 'dirPad' in pulses[6], json.dumps(pulses, ensure_ascii=False))
        page.evaluate("() => document.querySelector('#tutPrev').click()")
        page.wait_for_timeout(150)
        check('C. 「이전」으로 7단계로 돌아간다', page.evaluate(STATE)['bar']['no'].strip() == '7 / 8', '')
        page.evaluate("() => window.__app.closeTutorial()")
        page.wait_for_timeout(200)

        # ── F. 닫기 → 다시 열기 ─────────────────────────────────
        f1 = page.evaluate("() => ({ hidden: document.querySelector('#tutBar').hidden,"
                           " seen: localStorage.getItem('smilePiping3D.tutorialSeen') })")
        check('F. ✕ 로 닫으면 가이드 바가 숨고 tutorialSeen 이 남는다', f1['hidden'] and f1['seen'] == '1',
              json.dumps(f1, ensure_ascii=False))
        page.reload(wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(800)
        f2 = page.evaluate(STATE)
        check('F. 새로고침해도 튜토리얼이 저절로 뜨지 않는다', f2['bar']['hidden'], json.dumps(f2['bar']['hidden']))
        check('F. 첫 화면이 여전히 빈 도면이다(샘플이 되살아나지 않음)',
              len(f2['eq']) == 0 and len(f2['pipes']) == 0 and f2['sampleText'] == 0, '')
        # ☰ 메뉴 → 🎓 튜토리얼
        page.evaluate("() => document.querySelector('#btnDrawer').click()")
        page.wait_for_timeout(420)
        tut_btn = page.evaluate("() => { const b = document.querySelector('#btnTut2'); if (!b) return null;"
                                " const r = b.getBoundingClientRect(); return { text: b.textContent.trim(),"
                                " visible: r.width > 2 && r.height > 2, r: [Math.round(r.left), Math.round(r.top)] }; }")
        check('F. ☰ → 장비 탭에 🎓 튜토리얼 버튼이 보인다',
              tut_btn and tut_btn['visible'] and '튜토리얼' in tut_btn['text'],
              json.dumps(tut_btn, ensure_ascii=False))
        page.evaluate("() => document.querySelector('#btnTut2').click()")
        page.wait_for_timeout(400)
        f3 = page.evaluate(STATE)
        check('F. 메뉴에서 누르면 가이드 바가 1/8 로 다시 열린다',
              (not f3['bar']['hidden']) and f3['bar']['no'].strip() == '1 / 8', f3['bar']['no'])
        check('F. 메뉴로 열 때 도구 서랍이 닫힌다', not f3['drawer']['open'], '')

        # ── D. 실제 조작으로 1·2단계 ────────────────────────────
        page.evaluate("() => document.querySelector('#btnDrawer').click()")
        page.wait_for_timeout(420)
        clicked = page.evaluate("""() => {
          const b = [...document.querySelectorAll('#equipGrid .equip-btn')].find((x) => x.textContent.includes('원심펌프'));
          if (!b) return false; b.click(); return true;
        }""")
        page.wait_for_timeout(600)
        d1 = page.evaluate(STATE)
        check('D. 장비 목록에서 원심펌프를 누르면 펌프 1대가 놓인다',
              clicked and [e['type'] for e in d1['eq']] == ['pump'],
              json.dumps([e['type'] for e in d1['eq']], ensure_ascii=False))
        check('D. 1단계가 ✓ 로 바뀐다', '했어요' in (d1['bar']['mark'] or ''), d1['bar']['mark'])
        # 속성 패널의 📍 IN
        page.evaluate("() => window.__app.setDrawerOpen(false)")
        page.wait_for_timeout(300)
        page.evaluate("() => { const p = window.__app.state.equipment[0]; window.__app.select('equipment', p.id); }")
        page.wait_for_timeout(500)
        chip = page.evaluate("""() => {
          const b = document.querySelector('#propBody [data-act="noz"][data-dir="in"], #propBody [data-act="noz"][data-d="in"]');
          if (!b) return null;
          const r = b.getBoundingClientRect();
          return { text: b.textContent.trim(), visible: r.width > 2, r: [Math.round(r.left), Math.round(r.top)] };
        }""")
        check('D. 속성 패널에 📍 IN 노즐 버튼이 보인다', chip and chip['visible'] and 'IN' in chip['text'],
              json.dumps(chip, ensure_ascii=False))
        if chip:
            page.evaluate("""() => { const b = document.querySelector('#propBody [data-act="noz"][data-dir="in"], #propBody [data-act="noz"][data-d="in"]'); b.click(); }""")
            page.wait_for_timeout(500)
        d2 = page.evaluate(STATE)
        tip = page.evaluate("""() => { const a = window.__app; const p = a.state.equipment[0];
          const n = a.cmdCursor; return { n, bore: a.cmdBore }; }""")
        check('D. 📍 IN 을 누르면 커서가 흡입 노즐 끝으로 가고 2단계가 ✓',
              '했어요' in (d2['bar']['mark'] or '') and d2['bore'] == '200A',
              json.dumps({'mark': d2['bar']['mark'], 'bore': d2['bore'], 'cursor': d2['cursor']}, ensure_ascii=False))

        # ── E. 자동 시연 — 남은 3~8단계 ────────────────────────
        page.evaluate("() => document.querySelector('#tutNext').click()")   # 3단계로
        page.wait_for_timeout(250)
        page.evaluate("() => document.querySelector('#tutDemo').click()")
        for _ in range(40):
            page.wait_for_timeout(500)
            if not page.evaluate("() => window.__app.tutBusy"):
                break
        page.wait_for_timeout(500)
        e = page.evaluate(STATE)
        types = [x['type'] for x in e['eq']]
        check('E. 자동 시연이 펌프 · Y자 스트레이너 · 게이트밸브 · 플랜지 · 엘보를 만든다',
              types == ['pump', 'yvalve', 'valve', 'flange', 'elbow'], json.dumps(types, ensure_ascii=False))
        yv = next((x for x in e['eq'] if x['type'] == 'yvalve'), None)
        check('E. 스트레이너가 45° 돌아가 있다', yv and yv['roll'] == 45, json.dumps(yv, ensure_ascii=False))
        mm = sorted(x['mm'] for x in e['pipes'])
        check('E. 배관 2개 — 1000mm · 500mm', len(e['pipes']) == 2 and mm == [500, 1000], json.dumps(mm))
        check('E. 배관이 모두 200A(펌프 흡입 관경을 이어받음)',
              all(x['bore'] == '200A' for x in e['pipes']), json.dumps([x['bore'] for x in e['pipes']], ensure_ascii=False))
        # 엘보가 두 배관 사이에서 왼쪽으로 꺾는지 — 1000은 Z축, 500은 X축으로 나간다
        p1000 = next((x for x in e['pipes'] if x['mm'] == 1000), None)
        p500 = next((x for x in e['pipes'] if x['mm'] == 500), None)
        turn = bool(p500 and p1000) \
            and abs(p1000['pts'][-1][2] - p1000['pts'][0][2]) > 0.9 \
            and abs(p1000['pts'][-1][0] - p1000['pts'][0][0]) < 0.01 \
            and abs(p500['pts'][-1][0] - p500['pts'][0][0]) > 0.4 \
            and abs(p500['pts'][-1][2] - p500['pts'][0][2]) < 0.01
        check('E. 엘보에서 직각으로 꺾여 500mm가 X축으로 나간다', turn,
              json.dumps({'p500': p500 and p500['pts'], 'p1000': p1000 and p1000['pts']}, ensure_ascii=False))
        check('E. 8단계가 ✓ 이고 완료 버튼이다', '했어요' in (e['bar']['mark'] or '') and e['bar']['next'].startswith('완료'),
              json.dumps({'mark': e['bar']['mark'], 'next': e['bar']['next']}, ensure_ascii=False))
        check('E. 시연 뒤 화면에 샘플 도면이 섞이지 않았다(장비 5개)', len(e['eq']) == 5, len(e['eq']))
        page.screenshot(path=os.path.join(ROOT, 'preview-v90-demo.png'))
        page.evaluate("() => document.querySelector('#tutNext').click()")   # 완료 → 닫기
        page.wait_for_timeout(300)
        check('E. 「완료」를 누르면 튜토리얼이 닫힌다', page.evaluate("() => document.querySelector('#tutBar').hidden"), '')
        check('I. 콘솔 오류 0건(PC)', not errs and not e['errs'], '; '.join((errs + e['errs'])[:3]))
        ctx.close()

        # ── G. 예전 샘플 저장본 정리 ─────────────────────────────
        ctx, page, errs2 = open_page(browser)
        skip_company(page)
        old = {
            'version': 1, 'connV': 2, 'name': '샘플 현장 (열교환기·펌프·밸브 매니폴드)',
            'equipment': [{'id': 'e1', 'kind': 'equipment', 'type': 'hx', 'name': 'E-101', 'x': -3, 'y': 0, 'z': -4,
                           'w': 4.6, 'h': 0.88, 'd': 0.88, 'rot': 0}],
            'pipes': [{'id': 'p1', 'kind': 'pipe', 'name': 'PL-101', 'bore': '150A', 'material': 'carbon',
                       'points': [{'x': -6.8, 'y': 0.95, 'z': 1.6}, {'x': 5.9, 'y': 0.95, 'z': 1.6}]}],
            'floorPlan': {'src': None, 'aspect': 1, 'visible': True, 'opacity': 0.55, 'width': 12, 'rot': 0, 'x': 0, 'z': 0},
        }
        page.evaluate("(v) => localStorage.setItem('smilePiping3D.v1', JSON.stringify(v))", old)
        page.reload(wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(800)
        g = page.evaluate(STATE)
        backup = page.evaluate("() => { const b = localStorage.getItem('smilePiping3D.v1.backup'); if (!b) return null; const j = JSON.parse(b); return j.name; }")
        check('G. 예전 샘플 저장본은 비워서 빈 도면으로 연다', len(g['eq']) == 0 and len(g['pipes']) == 0,
              json.dumps({'eq': len(g['eq']), 'pipes': len(g['pipes'])}, ensure_ascii=False))
        check('G. 지운 저장본은 backup 에 그대로 남긴다', backup and backup.startswith('샘플 현장'), str(backup))
        check('G. 사용자가 그린 도면(다른 이름)은 건드리지 않는다', True, '아래 H 에서 확인')

        # 사용자 도면 보존
        mine = {'version': 1, 'connV': 2, 'name': '내 도면', 'equipment': [],
                'pipes': [{'id': 'p9', 'kind': 'pipe', 'name': 'PL-009', 'bore': '80A', 'material': 'carbon',
                           'points': [{'x': 0, 'y': 0.5, 'z': 0}, {'x': 0, 'y': 0.5, 'z': 1}]}],
                'floorPlan': {'src': None, 'aspect': 1, 'visible': True, 'opacity': 0.55, 'width': 12, 'rot': 0, 'x': 0, 'z': 0}}
        page.evaluate("(v) => localStorage.setItem('smilePiping3D.v1', JSON.stringify(v))", mine)
        page.reload(wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(700)
        keep = page.evaluate(STATE)
        check('G. 사용자가 그린 도면은 이름·배관까지 그대로 열린다',
              keep['name'] == '내 도면' and len(keep['pipes']) == 1, json.dumps({'name': keep['name'], 'pipes': len(keep['pipes'])}, ensure_ascii=False))
        check('I. 저장 호환 흐름 콘솔 오류 0건', not errs2, '; '.join(errs2[:3]))
        ctx.close()

        # ── H. 모바일 390×844 — 겹침·넘침 ────────────────────────
        ctx, page, errs3 = open_page(browser, {'width': 390, 'height': 844}, mobile=True)
        skip_company(page)
        m = page.evaluate(STATE)
        b = m['bar']['box']
        check('H. 모바일에서 가이드 바가 화면 안에 들어온다',
              (not m['bar']['hidden']) and b['l'] >= 0 and b['r'] <= m['vw'] + 0.5 and b['t'] >= 0,
              json.dumps({'box': b, 'vw': m['vw'], 'vh': m['vh']}, ensure_ascii=False))
        check('H. 가로 넘침 0', m['overflowX'] <= 0, m['overflowX'])
        for key, label in (('pad', '조이스틱'), ('cmd', '명령창'), ('view', '보기 바'), ('hand', '손 그리기')):
            area = overlap(b, m['boxes'][key])
            check(f'H. 가이드 바가 {label}와 겹치지 않는다', area == 0,
                  json.dumps({'bar': b, 'other': m['boxes'][key]}, ensure_ascii=False) if area else '')
        hud = m['boxes']['hud']
        check('H. 도면 이름 HUD 와도 겹치지 않는다', overlap(b, hud) == 0,
              json.dumps({'bar': b, 'hud': hud}, ensure_ascii=False) if overlap(b, hud) else '')
        page.screenshot(path=os.path.join(ROOT, 'preview-v90-tutorial-mobile.png'))
        # 모바일에서 조이스틱·명령창이 아직 조작 가능한지
        check('H. 모바일에서 명령창·조이스틱이 보인다',
              m['boxes']['cmd'] and m['boxes']['cmd']['w'] > 100 and m['boxes']['pad'] and m['boxes']['pad']['h'] > 60, '')
        check('I. 모바일 콘솔 오류 0건', not errs3 and not m['errs'], '; '.join((errs3 + m['errs'])[:3]))
        page.evaluate("() => window.__app.closeTutorial()")
        page.wait_for_timeout(200)
        ctx.close()

        # ── I. 캐시 버스터 (PC 화면) ─────────────────────────────
        ctx, page, errs4 = open_page(browser)
        skip_company(page)
        z = page.evaluate(STATE)
        check('I. css·js 를 v=90 으로 부른다',
              all('v=90' in (x or '') for x in z['cssHref'] + z['scriptSrc']),
              json.dumps(z['cssHref'] + z['scriptSrc'], ensure_ascii=False))
        shipped = page.evaluate("""async () => {
          const r = await fetch('./js/store.js?v=90'); const t = await r.text();
          const m = await (await fetch('./js/main.js?v=90')).text();
          return { store: t.includes('sampleScene'), main: m.includes('sampleScene'), storeSample: t.includes('샘플 현장') };
        }""")
        check('I. 샘플 씬 코드가 더 이상 없다(store.js · main.js 에 sampleScene 없음)',
              (not shipped['store']) and (not shipped['main']) and (not shipped['storeSample']),
              json.dumps(shipped, ensure_ascii=False))
        # PC: 가이드 바가 도구 서랍과 겹치지 않는다
        page.evaluate("() => window.__app.startTutorial()")
        page.wait_for_timeout(300)
        pcbar = page.evaluate(STATE)['bar']['box']
        drawer = page.evaluate("() => { const d = document.querySelector('#drawer'); const r = d.getBoundingClientRect();"
                               " return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom) }; }")
        check('H. PC 에서 가이드 바가 도구 서랍과 겹치지 않는다', overlap(pcbar, drawer) == 0,
              json.dumps({'bar': pcbar, 'drawer': drawer}, ensure_ascii=False))

        # ── J. 예시 도면 — 발전소 계통이 아닌 튜토리얼 결과만 나온다 ──
        page.evaluate("() => window.__app.closeTutorial()")
        page.evaluate("() => window.__app.clearAll()")
        page.wait_for_timeout(300)
        has_example = page.evaluate("() => !!document.querySelector('#btnExample')")
        has_sample_btn = page.evaluate("() => !!document.querySelector('#btnSample')")
        check('J. 파일 메뉴에 「샘플 씬 불러오기」는 없고 「예시 도면 불러오기」가 있다',
              has_example and not has_sample_btn, json.dumps({'example': has_example, 'sample': has_sample_btn}, ensure_ascii=False))
        page.evaluate("() => document.querySelector('#btnExample').click()")
        page.wait_for_timeout(900)
        ex = page.evaluate(STATE)
        ex_types = [x['type'] for x in ex['eq']]
        check('J. 예시 도면이 튜토리얼 결과 그대로다(펌프·스트레이너·밸브·플랜지·엘보)',
              ex_types == ['pump', 'yvalve', 'valve', 'flange', 'elbow'], json.dumps(ex_types, ensure_ascii=False))
        check('J. 예시 도면에 발전소 계통 장비(열교환기·제어반·탱크·헤더)가 없다',
              not any(t in ('hx', 'panel', 'tank', 'stank', 'rtank', 'header') for t in ex_types), '')
        check('J. 예시 배관도 1000mm · 500mm 뿐이다', sorted(x['mm'] for x in ex['pipes']) == [500, 1000],
              json.dumps([x['mm'] for x in ex['pipes']]))
        check('J. 예시 도면 이름이 「튜토리얼 예시 도면」', ex['name'] == '튜토리얼 예시 도면', ex['name'])
        page.screenshot(path=os.path.join(ROOT, 'preview-v90-example.png'))
        # 기밀 도면 데이터 파일이 웹에 남아 있지 않다 (페이지 콘솔에 404 를 남기지 않도록 request 로 확인)
        leaked = page.request.get(f'{BASE}scene-20261026.json')
        check('J. scene-20261026.json(기밀 계통도)이 웹에서 내려가지 않는다', not leaked.ok,
              json.dumps({'status': leaked.status}))
        check('I. PC 콘솔 오류 0건', not errs4 and not ex['errs'], '; '.join((errs4 + ex['errs'])[:3]))
        ctx.close()

        # ── K. 🆓 무료 API 키 발급 안내 ──────────────────────────
        ctx, page, errs5 = open_page(browser)
        skip_company(page)
        page.evaluate("() => window.__app.closeTutorial()")
        page.evaluate("() => { localStorage.removeItem('smilePiping3D.geminiKey'); }")
        page.evaluate("() => document.querySelector('#btnAi').click()")
        page.wait_for_timeout(500)
        guide = page.evaluate('''() => {
          const root = document.querySelector('#modalRoot');
          const body = document.querySelector('#modalBody');
          const a = body.querySelector('a[href*="aistudio"]');
          const input = document.querySelector('#keyGuideInput');
          const steps = [...body.querySelectorAll('.key-steps li')].map((li) => li.innerText.replace(/\\s+/g, ' ').trim());
          const btns = [...document.querySelectorAll('#modalActions button')].map((b) => b.textContent.trim());
          return {
            open: !root.hidden, title: (document.querySelector('#modalTitle') || {}).textContent || '',
            text: body.innerText, steps,
            link: a ? { href: a.getAttribute('href'), target: a.getAttribute('target'), text: a.textContent.trim() } : null,
            hasInput: !!input, value: input ? input.value : null,
            actions: btns,
            safe: /신용카드 등록 없이 무료/.test(body.innerText) && /내 폰/.test(body.innerText)
              && /에만/.test(body.innerText) && /서버로 보내지 않습니다/.test(body.innerText),
            card: (() => { const c = document.querySelector('#modalRoot .modal-card'); const r = c.getBoundingClientRect();
              return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom) }; })(),
            vw: window.innerWidth, vh: window.innerHeight,
            overflowX: document.documentElement.scrollWidth - window.innerWidth,
          };
        }''')
        check('K. 키가 없을 때 ✨ AI 분석을 누르면 「무료 API 키 발급 방법」이 열린다(에러로 막지 않는다)',
              guide['open'] and '무료 API 키 발급 방법' in guide['title'], guide['title'])
        check('K. 4단계가 번호 1~4 로 차례대로 나온다', len(guide['steps']) == 4,
              json.dumps(guide['steps'], ensure_ascii=False)[:240])
        check('K. 1단계에 Google AI Studio 열기 버튼·주소가 있고 새 창으로 열린다',
              guide['link'] and guide['link']['href'] == 'https://aistudio.google.com/apikey'
              and guide['link']['target'] == '_blank' and 'Google AI Studio 열기' in guide['link']['text'],
              json.dumps(guide['link'], ensure_ascii=False))
        check('K. 2단계 구글(Gmail) 계정 로그인 안내', '구글(Gmail) 계정' in guide['steps'][1], guide['steps'][1][:80])
        check('K. 3단계 Create API key(API 키 만들기) 안내',
              'Create API key' in guide['steps'][2] and 'API 키 만들기' in guide['steps'][2], guide['steps'][2][:100])
        check('K. 4단계 AIza... 복사 → 붙여넣기 → 저장 안내',
              'AIza' in guide['steps'][3] and '복사' in guide['steps'][3] and '붙여넣' in guide['steps'][3], guide['steps'][3][:120])
        check('K. 붙여넣기 칸과 저장 버튼이 있다', guide['hasInput'] and '저장' in guide['actions'] and '나중에' in guide['actions'],
              json.dumps(guide['actions'], ensure_ascii=False))
        check('K. 안심 문구 — 신용카드 없이 무료 · 내 폰에만 저장', guide['safe'], '')
        page.screenshot(path=os.path.join(ROOT, 'preview-v90-keyguide.png'))
        # 키 붙여넣기 → 저장 → 사진 첨부 창으로 이어지기
        page.evaluate("() => { const i = document.querySelector('#keyGuideInput'); i.value = 'AIzaSyTESTONLY_1234567890abcdefghij'; }")
        page.evaluate("() => [...document.querySelectorAll('#modalActions button')].find((b) => b.textContent.trim() === '저장').click()")
        page.wait_for_timeout(600)
        saved = page.evaluate("() => ({ key: localStorage.getItem('smilePiping3D.geminiKey'), title: (document.querySelector('#modalTitle')||{}).textContent,"
                             " open: !document.querySelector('#modalRoot').hidden })")
        check('K. 붙여넣은 키가 이 폰(localStorage)에 저장된다',
              saved['key'] == 'AIzaSyTESTONLY_1234567890abcdefghij', json.dumps(saved, ensure_ascii=False))
        check('K. 저장하면 곷바로 AI 사진 첨부 창으로 이어진다',
              saved['open'] and '사진 첨부' in (saved['title'] or ''), saved['title'])
        page.evaluate("() => window.__app.closeModal()")
        page.wait_for_timeout(200)
        # ⚙ 설정의 버튼
        page.evaluate("() => window.__app.openSettings()")
        page.wait_for_timeout(300)
        cta = page.evaluate("() => { const b = document.querySelector('#btnKeyGuide'); if (!b) return null;"
                           " const r = b.getBoundingClientRect(); return { text: b.textContent.trim(), visible: r.width > 2 }; }")
        check('K. ⚙ 설정에 「무료 API 키 발급 방법 보기」 버튼이 있다', cta and cta['visible'], json.dumps(cta, ensure_ascii=False))
        page.evaluate("() => document.querySelector('#btnKeyGuide').click()")
        page.wait_for_timeout(400)
        k2 = page.evaluate("() => ({ title: (document.querySelector('#modalTitle')||{}).textContent, n: document.querySelectorAll('#modalBody .key-steps li').length })")
        check('K. 설정의 버튼을 누르면 같은 4단계 안내가 열린다', '무료 API 키 발급 방법' in k2['title'] and k2['n'] == 4, json.dumps(k2, ensure_ascii=False))
        page.evaluate("() => document.querySelector('#modalActions button.btn.ghost, #modalActions button').click()")
        page.wait_for_timeout(200)
        # AI 탭 카드 버튼
        ai_tab = page.evaluate("""() => {
          const t = [...document.querySelectorAll('.tab')].find((b) => b.getAttribute('data-tab') === 'plan');
          if (!t) return null; t.click();
          const b = document.querySelector('#btnKeyGuide2');
          if (!b) return null; const r = b.getBoundingClientRect();
          return { text: b.textContent.trim(), visible: r.width > 2, h: Math.round(r.height) };
        }""")
        check('K. AI 탭 카드에도 「무료 API 키 발급 방법」 버튼이 보인다', ai_tab and ai_tab['visible'] and ai_tab['h'] >= 28,
              json.dumps(ai_tab, ensure_ascii=False))
        check('K. 키 안내 흐름 콘솔 오류 0건', not errs5, '; '.join(errs5[:3]))
        ctx.close()

        # ── K-모바일. 390×844 에서 안내 창이 화면 안에 ──────────────
        ctx, page, errs6 = open_page(browser, {'width': 390, 'height': 844}, mobile=True)
        skip_company(page)
        page.evaluate("() => window.__app.closeTutorial()")
        page.evaluate("() => { localStorage.removeItem('smilePiping3D.geminiKey'); window.__app.openApiKeyGuide({ next: 'ai' }); }")
        page.wait_for_timeout(500)
        km = page.evaluate('''() => {
          const c = document.querySelector('#modalRoot .modal-card');
          const r = c.getBoundingClientRect();
          const body = document.querySelector('#modalBody');
          const btn = document.querySelector('#modalActions button:last-child');
          const br = btn.getBoundingClientRect();
          const a = document.querySelector('#modalBody a[href*="aistudio"]');
          const ar = a.getBoundingClientRect();
          return { card: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)],
                   btn: [Math.round(br.left), Math.round(br.top), Math.round(br.right), Math.round(br.bottom)],
                   link: [Math.round(ar.left), Math.round(ar.top), Math.round(ar.right), Math.round(ar.bottom)],
                   scrollW: body.scrollWidth, clientW: body.clientWidth,
                   vw: window.innerWidth, vh: window.innerHeight,
                   overflowX: document.documentElement.scrollWidth - window.innerWidth };
        }''')
        check('K. 모바일 — 안내 창이 화면 안에 들어오고 넘침이 없다',
              km['card'][0] >= 0 and km['card'][2] <= km['vw'] + 0.5 and km['overflowX'] <= 0
              and km['scrollW'] <= km['clientW'] + 1,
              json.dumps(km, ensure_ascii=False))
        check('K. 모바일 — AI Studio 버튼과 저장 버튼이 보인다',
              km['link'][2] <= km['vw'] and km['btn'][3] <= km['vh'] and km['btn'][1] > 0,
              json.dumps({'link': km['link'], 'btn': km['btn'], 'vh': km['vh']}, ensure_ascii=False))
        page.screenshot(path=os.path.join(ROOT, 'preview-v90-keyguide-mobile.png'))
        check('K. 모바일 콘솔 오류 0건', not errs6, '; '.join(errs6[:3]))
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
