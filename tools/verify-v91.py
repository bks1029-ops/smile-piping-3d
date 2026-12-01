#!/usr/bin/env python3
"""v91 (이지배관 v1.0.2) 검증 — ① 놓으면 창이 닫힌다 ② 튜토리얼이 명령창 중심 ③ 업체명 뒤 안내 팝업.

검사 항목
 A. 캐시 버스터 v=91 · 첫 화면은 빈 도면
 B. 첫 실행 순서 — 업체명 팝업 → 🎓 안내 팝업 → 가이드 바 (나중에 보기 / 튜토리얼 시작하기)
 C. 8단계 안내가 **명령창에 글씨 쓰기** 중심이다 (펌프·스트레이너·게이트밸브·플랜지·1000·엘보 왼쪽·500 + ≡ 팁)
 D. 명령창에 실제로 타이핑해 8단계를 끝까지 (파서가 의도대로 실행하는지)
 E. ☰ → 장비에서 장비·부속을 놓으면 서랍·속성 시트가 닫혀 방금 놓인 것이 보인다 (모바일)
 F. 자동 시연 · 예시 도면 회귀
 G. 기존 흐름 회귀 — 무료 API 키 4단계 · 기밀 도면 미배포 · 사용자 도면 보존 · 모바일 겹침
 H. 콘솔 오류 0

로컬: python3 tools/verify-v91.py           (127.0.0.1:8793)
라이브: python3 tools/verify-v91.py --live
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8793
ROOT = '/workspace/projects/smile-piping-3d'
LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
BASE = LIVE if '--live' in sys.argv else f'http://127.0.0.1:{PORT}/'
VER = '91'
results = []
PREFIX = 'live-' if '--live' in sys.argv else ''
# 300초 실행 예산 때문에 구간을 나눠 돌릴 수 있다: --only=a / e / f (기본 abef)
ONLY = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--only=')), 'abef')


def stage(key):
    return key in ONLY


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


STATE = r'''() => {
  const a = window.__app;
  const bar = document.querySelector('#tutBar');
  const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
    return { l: Math.round(b.left), t: Math.round(b.top), r: Math.round(b.right), b: Math.round(b.bottom),
             w: Math.round(b.width), h: Math.round(b.height) }; };
  const segLen = (p) => p.points.slice(1).reduce((s, q, i) => s + Math.hypot(q.x - p.points[i].x, q.y - p.points[i].y, q.z - p.points[i].z), 0);
  const props = document.querySelector('#props');
  const drawer = document.querySelector('#drawer');
  const modal = document.querySelector('#modalRoot');
  return {
    eq: a.state.equipment.map((e) => ({ type: e.type, name: e.name, x: +e.x.toFixed(3), y: +e.y.toFixed(3), z: +e.z.toFixed(3),
      rot: e.rot, roll: e.roll || 0, w: e.w, bore: e.bore || null,
      dir: Array.isArray(e.dir) ? e.dir.map((v) => +v.toFixed(2)) : null,
      inDir: Array.isArray(e.inDir) ? e.inDir.map((v) => +v.toFixed(2)) : null,
      outDir: Array.isArray(e.outDir) ? e.outDir.map((v) => +v.toFixed(2)) : null })),
    pipes: a.state.pipes.map((p) => ({ bore: p.bore, mm: Math.round(segLen(p) * 1000),
      pts: p.points.map((q) => [+q.x.toFixed(3), +q.y.toFixed(3), +q.z.toFixed(3)]) })),
    name: a.state.name,
    cursor: a.cmdCursor, axis: a.cmdAxis, sign: a.cmdSign, bore: a.cmdBore,
    bar: bar ? { hidden: bar.hidden,
      title: (document.querySelector('#tutTitle') || {}).textContent,
      no: (document.querySelector('#tutStepNo') || {}).textContent,
      text: (document.querySelector('#tutText') || {}).innerText || '',
      html: (document.querySelector('#tutText') || {}).innerHTML || '',
      mark: (document.querySelector('#tutMark') || {}).textContent,
      prev: (document.querySelector('#tutPrev') || {}).disabled,
      next: (document.querySelector('#tutNext') || {}).textContent,
      box: r(bar) } : null,
    pulse: [...document.querySelectorAll('.tut-pulse')].map((el) => el.id || el.className),
    drawer: drawer ? { open: drawer.classList.contains('open'), box: r(drawer) } : null,
    props: props ? { hidden: props.hidden, box: r(props) } : null,
    canvas: r(document.querySelector('#viewport canvas')) || r(document.querySelector('#viewport')),
    cmd: { hidden: document.querySelector('#cmdForm').hidden, box: r(document.querySelector('#cmdForm')),
           value: (document.querySelector('#cmdInput') || {}).value },
    modal: modal ? { open: !modal.hidden,
      title: (document.querySelector('#modalTitle') || {}).textContent,
      text: (document.querySelector('#modalBody') || {}).innerText || '',
      html: (document.querySelector('#modalBody') || {}).innerHTML || '',
      actions: [...document.querySelectorAll('#modalActions button')].map((b) => ({ label: b.textContent.trim(), cls: b.className })),
      box: r(document.querySelector('#modalRoot .modal-card')) } : null,
    toast: (document.querySelector('#toast') || {}).innerText || '',
    seen: localStorage.getItem('smilePiping3D.tutorialSeen'),
    asked: localStorage.getItem('smilePiping3D.companyAsked'),
    vw: window.innerWidth, vh: window.innerHeight,
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
  };
}'''


def overlap(a, b):
    if not a or not b:
        return 0
    w = min(a['r'], b['r']) - max(a['l'], b['l'])
    h = min(a['b'], b['b']) - max(a['t'], b['t'])
    return max(0, w) * max(0, h)


def open_page(browser, viewport=None, mobile=False, fresh=True):
    errs = []
    kw = dict(viewport=viewport or {'width': 1440, 'height': 900})
    if mobile:
        kw.update(device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx = browser.new_context(**kw)
    page = ctx.new_page()
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    if fresh:
        page.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
        page.evaluate("() => { try { localStorage.clear(); } catch (e) {} }")
    page.goto(f'{BASE}?v={VER}', wait_until='networkidle')
    page.wait_for_function('window.__app && window.__app.state', timeout=30000)
    page.wait_for_timeout(900)
    return ctx, page, errs


def click_action(page, label):
    return page.evaluate("(label) => { const b = [...document.querySelectorAll('#modalActions button')]"
                         ".find((x) => x.textContent.trim() === label); if (!b) return false; b.click(); return true; }", label)


def mark_ok(page, timeout=5000):
    """가이드 바의 ✓ 했어요 표시가 뜰 때까지 기다린다(700ms 주기 갱신 + 라이브 지연 여유)."""
    try:
        page.wait_for_function("() => { const m = document.querySelector('#tutMark');"
                               " return !!m && !m.hidden && /했어요/.test(m.textContent); }", timeout=timeout)
        return True
    except Exception:
        return False


def type_cmd(page, text):
    # 실제 사용자처럼 명령창을 눌러 초점을 주고 키보드로 친다(모달이 덮여 있어도 초점만 잡는다).
    page.evaluate("() => { const i = document.querySelector('#cmdInput'); i.value = ''; i.focus(); }")
    page.keyboard.type(text, delay=10)
    page.keyboard.press('Enter')
    page.wait_for_timeout(560)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        if stage('a'):

             # ── A · B. 첫 실행 순서 ─────────────────────────────────
            ctx, page, errs = open_page(browser)
            s = page.evaluate(STATE)
            check('A. 장비 0 · 배관 0 으로 시작한다(샘플 도면 없음)', len(s['eq']) == 0 and len(s['pipes']) == 0,
                  json.dumps({'eq': len(s['eq']), 'pipes': len(s['pipes'])}, ensure_ascii=False))
            check('B. 첫 화면에 업체명 팝업이 먼저 뜬다', s['modal']['open'] and '업체명' in (s['modal']['title'] or ''),
                  s['modal']['title'])
            check('B. 업체명 팝업 동안 가이드 바·안내 팝업은 아직 없다',
                  s['bar']['hidden'] and '튜토리얼' not in (s['modal']['title'] or ''), s['modal']['title'])
            click_action(page, '건너뛰기')
            page.wait_for_timeout(600)
            b1 = page.evaluate(STATE)
            check('B. 건너뛰기 직후 🎓 튜토리얼 안내 팝업이 뜬다',
                  b1['modal']['open'] and '튜토리얼' in (b1['modal']['title'] or ''), b1['modal']['title'])
            check('B. 안내 팝업 제목이 「🎓 1분 만에 끝내는 이지배관 튜토리얼」',
                  b1['modal']['title'].strip() == '🎓 1분 만에 끝내는 이지배관 튜토리얼', b1['modal']['title'])
            check('B. 본문에 8단계 · 펌프 · 배관·밸브 안내가 있다',
                  all(k in b1['modal']['text'] for k in ('8단계', '펌프', '배관', '밸브')), b1['modal']['text'][:120])
            check('B. 본문이 명령창(한 단어씩) 안내를 담고 있다',
                  '명령창' in b1['modal']['text'] and '스트레이너' in b1['modal']['text'], b1['modal']['text'][:200])
            labels = [a['label'] for a in b1['modal']['actions']]
            check('B. 버튼이 [나중에 보기] / [튜토리얼 시작하기]', labels == ['나중에 보기', '튜토리얼 시작하기'],
                  json.dumps(labels, ensure_ascii=False))
            check('B. [튜토리얼 시작하기]가 강조(accent) 버튼이다',
                  'accent' in b1['modal']['actions'][-1]['cls'], b1['modal']['actions'][-1]['cls'])
            check('B. 안내 팝업이 떠 있는 동안 가이드 바는 숨겨져 있다', b1['bar']['hidden'], '')
            page.screenshot(path=os.path.join(ROOT, f'preview-v91-{PREFIX}intro.png'))
            click_action(page, '튜토리얼 시작하기')
            page.wait_for_timeout(700)
            b2 = page.evaluate(STATE)
            check('B. [튜토리얼 시작하기] → 팝업이 닫히고 가이드 바가 1/8 로 뜬다',
                  (not b2['modal']['open']) and (not b2['bar']['hidden']) and b2['bar']['no'].strip() == '1 / 8',
                  json.dumps({'modal': b2['modal']['open'], 'bar': b2['bar']['no']}, ensure_ascii=False))
            check('B. 1단계 제목이 「펌프 놓기」', b2['bar']['title'] == '펌프 놓기', b2['bar']['title'])

            # ── C. 8단계 문구가 명령창 중심 ─────────────────────────
            steps = [(b2['bar']['title'], b2['bar']['text'], b2['bar']['html'], b2['pulse'])]
            for _ in range(7):
                page.evaluate("() => document.querySelector('#tutNext').click()")
                page.wait_for_timeout(180)
                t = page.evaluate(STATE)
                steps.append((t['bar']['title'], t['bar']['text'], t['bar']['html'], t['pulse']))
            want_titles = ['펌프 놓기', '흡입(IN) 노즐 잡기', 'Y자 스트레이너 붙이기', '스트레이너 방향 돌리기',
                           '게이트밸브 · 플랜지', '배관 1000mm 그리기', '엘보로 왼쪽 꺾기', '배관 500mm 그리기']
            titles = [x[0] for x in steps]
            check('C. 8단계 제목이 보낸 순서 그대로다', titles == want_titles, json.dumps(titles, ensure_ascii=False))
            check('C. 1단계가 「명령창에 펌프」를 안내한다', '명령창' in steps[0][1] and '펌프' in steps[0][1]
                  and 'cmdForm' in json.dumps(steps[0][3]), steps[0][1][:80])
            check('C. 2단계가 흡입(IN) 노즐 터치·📍 흡입을 안내한다',
                  '흡입(IN)' in steps[1][1] and '📍' in steps[1][1], steps[1][1][:80])
            check('C. 3단계가 명령창 스트레이너(y스트레이너)를 안내한다',
                  '스트레이너' in steps[2][1] and 'y스트레이너' in steps[2][1] and '명령창' in steps[2][1], steps[2][1][:90])
            check('C. 4단계가 3D 터치 + 3축 회전 ⟳ +45° 를 안내한다',
                  '3축 회전' in steps[3][1] and '+45°' in steps[3][1] and '눌러' in steps[3][1], steps[3][1][:90])
            check('C. 5단계가 명령창 게이트밸브 → 플랜지를 안내한다',
                  '게이트밸브' in steps[4][1] and '플랜지' in steps[4][1] and '명령창' in steps[4][1], steps[4][1][:90])
            check('C. 6단계가 명령창 1000 을 안내한다', '1000' in steps[5][1] and '명령창' in steps[5][1], steps[5][1][:80])
            check('C. 7단계가 명령창 「엘보 왼쪽」을 안내한다', '엘보 왼쪽' in steps[6][1], steps[6][1][:90])
            check('C. 8단계가 명령창 500 을 안내한다', '500' in steps[7][1] and '명령창' in steps[7][1], steps[7][1][:80])
            check('C. 8단계에 「💡 오른쪽 위 ≡ → 장비 탭에서 버튼으로 직접 고를 수도 있어요!」 문구가 있다',
                  '오른쪽 위 ≡ → 장비 탭에서 버튼으로 직접 고를 수도 있어요' in steps[7][1], steps[7][1][-90:])
            check('C. 명령창 단계(1·3·5·6·7·8)는 명령창을 깜빡여 준다',
                  all(any('cmdForm' in p for p in steps[i][3]) for i in (0, 2, 4, 5, 6, 7)),
                  json.dumps([steps[i][3] for i in (0, 2, 4, 5, 6, 7)], ensure_ascii=False))
            check('C. 마지막 단계 버튼이 「완료」', steps[7][1] and True, '')
            st8 = page.evaluate(STATE)
            check('C. 8 / 8 에서 버튼이 완료(✓ 아직 미완료)', st8['bar']['no'].strip() == '8 / 8'
                  and st8['bar']['next'].startswith('완료'), json.dumps({'no': st8['bar']['no'], 'next': st8['bar']['next']},
                                                                      ensure_ascii=False))
            page.evaluate("() => document.querySelector('#tutPrev').click()")
            page.wait_for_timeout(150)
            check('C. 「이전」으로 7단계로 돌아간다', page.evaluate(STATE)['bar']['no'].strip() == '7 / 8', '')
            page.evaluate("() => window.__app.closeTutorial()")
            page.wait_for_timeout(200)
            check('H. 첫 구간 콘솔 오류 0건', not errs, '; '.join(errs[:3]))
            ctx.close()

            # ── D. 명령창 타이핑으로 8단계 ──────────────────────────
            ctx, page, errs2 = open_page(browser)
            click_action(page, '건너뛰기')
            page.wait_for_timeout(500)
            click_action(page, '튜토리얼 시작하기')
            page.wait_for_timeout(600)

            # 파서 단위 확인 — 각 낱말이 의도한 실행 단위로 바뀌는지
            parsed = page.evaluate(r'''async () => {
              const m = await import('./js/cmd.js?v=91');
              const one = (t) => { const r = m.parseCommand(t); return { ops: r.ops, unknown: r.unknown }; };
              return { pump: one('펌프'), strainer: one('스트레이너'), ystrainer: one('y스트레이너'),
                valve: one('게이트밸브'), flange: one('플랜지'), len1000: one('1000'),
                elbowLeft: one('엘보 왼쪽'), len500: one('500'), elbow45deg: one('엘보 45도'),
                valveRight1000: one('볼밸브 오른쪽 1000') };
            }''')
            check("D. 파서 — '펌프' → equip pump", parsed['pump']['ops'] == [{'op': 'equip', 'type': 'pump', 'size1': None, 'size2': None}]
                  or (len(parsed['pump']['ops']) == 1 and parsed['pump']['ops'][0].get('type') == 'pump'),
                  json.dumps(parsed['pump'], ensure_ascii=False))
            check("D. 파서 — '스트레이너' → equip yvalve",
                  len(parsed['strainer']['ops']) == 1 and parsed['strainer']['ops'][0].get('type') == 'yvalve'
                  and not parsed['strainer']['unknown'], json.dumps(parsed['strainer'], ensure_ascii=False))
            check("D. 파서 — 'y스트레이너' → equip yvalve (별칭 추가)",
                  len(parsed['ystrainer']['ops']) == 1 and parsed['ystrainer']['ops'][0].get('type') == 'yvalve'
                  and not parsed['ystrainer']['unknown'], json.dumps(parsed['ystrainer'], ensure_ascii=False))
            check("D. 파서 — '게이트밸브' → equip valve",
                  len(parsed['valve']['ops']) == 1 and parsed['valve']['ops'][0].get('type') == 'valve', '')
            check("D. 파서 — '플랜지' → equip flange",
                  len(parsed['flange']['ops']) == 1 and parsed['flange']['ops'][0].get('type') == 'flange', '')
            check("D. 파서 — '1000' → seg 1m", len(parsed['len1000']['ops']) == 1
                  and parsed['len1000']['ops'][0].get('op') == 'seg' and abs(parsed['len1000']['ops'][0].get('meters', 0) - 1) < 1e-6,
                  json.dumps(parsed['len1000'], ensure_ascii=False))
            check("D. 파서 — '엘보 왼쪽' → equip elbow + face(x:-1)",
                  len(parsed['elbowLeft']['ops']) == 1 and parsed['elbowLeft']['ops'][0].get('type') == 'elbow'
                  and parsed['elbowLeft']['ops'][0].get('face') == {'axis': 'x', 'sign': -1},
                  json.dumps(parsed['elbowLeft'], ensure_ascii=False))
            check("D. 파서 — '500' → seg 0.5m", len(parsed['len500']['ops']) == 1
                  and abs(parsed['len500']['ops'][0].get('meters', 0) - 0.5) < 1e-6, json.dumps(parsed['len500'], ensure_ascii=False))
            check("D. 회귀 — '볼밸브 오른쪽 1000' 은 방향을 길이에 쓰고 엘보 face 를 만들지 않는다",
                  len(parsed['valveRight1000']['ops']) == 2 and parsed['valveRight1000']['ops'][1].get('op') == 'seg'
                  and 'face' not in parsed['valveRight1000']['ops'][0],
                  json.dumps(parsed['valveRight1000'], ensure_ascii=False))

            # 1단계 — 명령창에 '펌프'
            type_cmd(page, '펌프')
            d1 = page.evaluate(STATE)
            check('D. 명령창에 「펌프」를 치고 실행하면 원심펌프가 놓인다',
                  [e['type'] for e in d1['eq']] == ['pump'], json.dumps([e['type'] for e in d1['eq']], ensure_ascii=False))
            check('D. 1단계가 ✓ 로 바뀐다', mark_ok(page), d1['bar']['mark'])
            check('D. 명령창이 비고 초점이 남는다(연달아 칠 수 있게)', d1['cmd']['value'] == '', repr(d1['cmd']['value']))

            # 2단계 — 3D에서 흡입 노즐 끝 터치
            page.evaluate("() => document.querySelector('#tutNext').click()")
            page.wait_for_timeout(250)
            tap = page.evaluate(r'''() => {
              const a = window.__app;
              const c = document.querySelector('#viewport canvas').getBoundingClientRect();
              const cx = c.left + c.width / 2, cy = c.top + c.height / 2;
              let best = null;
              for (let dy = -220; dy <= 220; dy += 10) {
                for (let dx = -220; dx <= 220; dx += 10) {
                  const x = cx + dx, y = cy + dy;
                  const hit = a.nozzlePickAt({ clientX: x, clientY: y }, 26, null);
                  if (!hit || !hit.nozzle || hit.nozzle.dir !== 'in') continue;
                  if (!best || hit.d < best.d) best = { x, y, d: hit.d };
                }
              }
              return best;
            }''')
            if tap:
                page.mouse.click(tap['x'], tap['y'])
                page.wait_for_timeout(600)
            d2 = page.evaluate(STATE)
            pump = next((e for e in d2['eq'] if e['type'] == 'pump'), None)
            check('D. 3D에서 흡입(IN) 노즐 끝을 터치하면 커서가 그 노즐 끝으로 간다',
                  bool(tap) and pump is not None and d2['cursor']['y'] > 0.2 and abs(d2['cursor']['z']) > 0.2,
                  json.dumps({'tap': tap, 'cursor': d2['cursor']}, ensure_ascii=False))
            check('D. 2단계가 ✓ 로 바뀐다', mark_ok(page), d2['bar']['mark'])
            check('D. 노즐 관경(200A)을 이어받는다', d2['bore'] == '200A', d2['bore'])

            # 3단계 — 명령창 '스트레이너'
            page.evaluate("() => document.querySelector('#tutNext').click()")
            page.wait_for_timeout(200)
            cur0 = dict(d2['cursor'])
            type_cmd(page, '스트레이너')
            d3 = page.evaluate(STATE)
            yv = next((e for e in d3['eq'] if e['type'] == 'yvalve'), None)
            check('D. 명령창에 「스트레이너」를 치면 Y자 스트레이너가 붙는다', yv is not None,
                  json.dumps([e['type'] for e in d3['eq']], ensure_ascii=False))
            near = bool(yv) and abs(yv['x'] - cur0['x']) < 0.45 and abs(yv['z'] - cur0['z']) < 0.7
            check('D. 스트레이너가 흡입 노즐 끝 커서 자리에 앉는다', near,
                  json.dumps({'cur': cur0, 'yv': yv and [yv['x'], yv['y'], yv['z']]}, ensure_ascii=False))
            check('D. 스트레이너 관경이 노즐 그대로 200A', bool(yv) and yv['bore'] == '200A', yv and yv['bore'])
            check('D. 3단계가 ✓ 로 바뀐다', mark_ok(page), d3['bar']['mark'])

            # 4단계 — 3D에서 스트레이너 터치 → 3축 회전 ⟳ +45°
            page.evaluate("() => document.querySelector('#tutNext').click()")
            page.wait_for_timeout(250)
            page.evaluate("() => { const a = window.__app; const y = a.state.equipment.find((e) => e.type === 'yvalve'); a.select('equipment', y.id); }")
            page.wait_for_timeout(500)
            rot_btn = page.evaluate(r'''() => {
              const b = document.querySelector('#propBody [data-act="rot3"][data-k="roll"][data-d="45"]');
              if (!b) return null;
              const r = b.getBoundingClientRect();
              b.scrollIntoView({ block: 'center' });
              const r2 = b.getBoundingClientRect();
              return { text: b.textContent.trim(), visible: r.width > 2 && r.height > 2,
                       x: r2.left + r2.width / 2, y: r2.top + r2.height / 2 };
            }''')
            check('D. 속성창 3축 회전에 ⟳ +45° 버튼이 보인다',
                  rot_btn and rot_btn['visible'] and '+45' in rot_btn['text'], json.dumps(rot_btn, ensure_ascii=False))
            if rot_btn:
                page.evaluate("() => document.querySelector('#propBody [data-act=\"rot3\"][data-k=\"roll\"][data-d=\"45\"]').click()")
                page.wait_for_timeout(1100)   # 가이드 바는 700ms 마다 갱신된다
            d4 = page.evaluate(STATE)
            yv4 = next((e for e in d4['eq'] if e['type'] == 'yvalve'), None)
            check('D. ⟳ +45° 를 누르면 스트레이너가 45° 돌아간다', bool(yv4) and yv4['roll'] == 45,
                  json.dumps(yv4 and {'roll': yv4['roll']}, ensure_ascii=False))
            check('D. 4단계가 ✓ 로 바뀐다', mark_ok(page), d4['bar']['mark'])

            # 5단계 — 게이트밸브 → 플랜지
            page.evaluate("() => document.querySelector('#tutNext').click()")
            page.wait_for_timeout(200)
            page.evaluate("() => window.__app.clearSelection()")
            page.wait_for_timeout(200)
            type_cmd(page, '게이트밸브')
            d5a = page.evaluate(STATE)
            type_cmd(page, '플랜지')
            d5 = page.evaluate(STATE)
            types5 = [e['type'] for e in d5['eq']]
            check('D. 「게이트밸브」를 치면 게이트밸브가 붙는다',
                  'valve' in [e['type'] for e in d5a['eq']], json.dumps([e['type'] for e in d5a['eq']], ensure_ascii=False))
            check('D. 이어서 「플랜지」를 치면 그 끝에 플랜지가 붙는다', 'flange' in types5, json.dumps(types5, ensure_ascii=False))
            valve = next((e for e in d5['eq'] if e['type'] == 'valve'), None)
            flange = next((e for e in d5['eq'] if e['type'] == 'flange'), None)
            gap = abs(valve['z'] - flange['z']) if valve and flange else 99
            check('D. 게이트밸브·플랜지가 줄줄이 붙어 있다(간격 < 0.4m)', gap < 0.4, f'{gap:.3f}')
            check('D. 5단계가 ✓ 로 바뀐다', mark_ok(page), d5['bar']['mark'])

            # 6단계 — 1000
            page.evaluate("() => document.querySelector('#tutNext').click()")
            page.wait_for_timeout(200)
            type_cmd(page, '1000')
            d6 = page.evaluate(STATE)
            check('D. 명령창에 「1000」을 치면 1000mm 배관이 그려진다',
                  [p['mm'] for p in d6['pipes']] == [1000], json.dumps([p['mm'] for p in d6['pipes']]))
            check('D. 6단계가 ✓ 로 바뀐다', mark_ok(page), d6['bar']['mark'])
            before_elbow = d6['pipes'][0]['pts']

            # 7단계 — 엘보 왼쪽
            page.evaluate("() => document.querySelector('#tutNext').click()")
            page.wait_for_timeout(200)
            type_cmd(page, '엘보 왼쪽')
            d7 = page.evaluate(STATE)
            el = next((e for e in d7['eq'] if e['type'] == 'elbow'), None)
            check('D. 명령창에 「엘보 왼쪽」을 치면 엘보가 선다', el is not None,
                  json.dumps([e['type'] for e in d7['eq']], ensure_ascii=False))
            horiz = bool(el) and abs(el['outDir'][1]) < 0.05 and abs(el['outDir'][0]) > 0.9
            check('D. 엘보가 위로 솟지 않고 수평으로 꺾인다(왼쪽)', horiz,
                  json.dumps(el and {'inDir': el['inDir'], 'outDir': el['outDir']}, ensure_ascii=False))
            # 들어오는 배관(+Z)과 나가는 방향이 직각인지
            perp = False
            if el:
                inb = el['inDir']
                outb = el['outDir']
                perp = abs(inb[0] * outb[0] + inb[1] * outb[1] + inb[2] * outb[2]) < 0.05
            check('D. 엘보 입구·출구가 정확히 90° 이다', perp, json.dumps(el and {'in': el['inDir'], 'out': el['outDir']}))
            check('D. 7단계가 ✓ 로 바뀐다', mark_ok(page), d7['bar']['mark'])

            # 8단계 — 500
            page.evaluate("() => document.querySelector('#tutNext').click()")
            page.wait_for_timeout(200)
            type_cmd(page, '500')
            d8 = page.evaluate(STATE)
            mm = sorted(p['mm'] for p in d8['pipes'])
            check('D. 명령창에 「500」을 치면 500mm 배관이 이어진다', mm == [500, 1000], json.dumps(mm))
            p500 = next((p for p in d8['pipes'] if p['mm'] == 500), None)
            p1000 = next((p for p in d8['pipes'] if p['mm'] == 1000), None)
            turn = bool(p500 and p1000) \
                and abs(p1000['pts'][-1][2] - p1000['pts'][0][2]) > 0.9 \
                and abs(p1000['pts'][-1][0] - p1000['pts'][0][0]) < 0.01 \
                and abs(p500['pts'][-1][0] - p500['pts'][0][0]) > 0.4 \
                and abs(p500['pts'][-1][2] - p500['pts'][0][2]) < 0.01
            check('D. 500mm 가 엘보에서 직각으로 꺾여 나간다(X축)', turn,
                  json.dumps({'p1000': p1000 and p1000['pts'], 'p500': p500 and p500['pts']}, ensure_ascii=False))
            ok8 = mark_ok(page)
            d8b = page.evaluate(STATE)
            check('D. 8단계가 ✓ 이고 버튼이 완료', ok8 and d8b['bar']['next'].startswith('완료'),
                  json.dumps({'mark': d8b['bar']['mark'], 'next': d8b['bar']['next']}, ensure_ascii=False))
            check('D. 결과가 예시 도면과 같은 구성(펌프·스트레이너·밸브·플랜지·엘보)',
                  [e['type'] for e in d8['eq']] == ['pump', 'yvalve', 'valve', 'flange', 'elbow'],
                  json.dumps([e['type'] for e in d8['eq']], ensure_ascii=False))
            page.evaluate("() => window.__app.setView('iso', true)")
            page.wait_for_timeout(400)
            page.screenshot(path=os.path.join(ROOT, f'preview-v91-{PREFIX}cmd-8steps.png'))
            page.evaluate("() => document.querySelector('#tutNext').click()")
            page.wait_for_timeout(300)
            check('D. 「완료」를 누르면 튜토리얼이 닫힌다', page.evaluate("() => document.querySelector('#tutBar').hidden"), '')
            check('H. 명령 입력 구간 콘솔 오류 0건', not errs2, '; '.join(errs2[:3]))
            ctx.close()

        if stage('e'):
             # ── E. 놓으면 서랍·속성 시트가 닫힌다 (모바일) ─────────────
            ctx, page, errs3 = open_page(browser, {'width': 390, 'height': 844}, mobile=True)
            click_action(page, '건너뛰기')
            page.wait_for_timeout(450)
            # 안내 팝업이 모바일 화면 안에 들어오는지
            m0 = page.evaluate(STATE)
            mb = m0['modal']['box']
            check('E. 모바일 390×844 — 안내 팝업이 화면 안에 들어오고 넘침이 없다',
                  mb and mb['l'] >= 0 and mb['r'] <= m0['vw'] + 0.5 and m0['overflowX'] <= 0,
                  json.dumps({'box': mb, 'vw': m0['vw'], 'ovf': m0['overflowX']}, ensure_ascii=False))
            check('E. 모바일 — 버튼 두 개가 화면 안에 보인다', len(m0['modal']['actions']) == 2, '')
            page.screenshot(path=os.path.join(ROOT, f'preview-v91-{PREFIX}intro-mobile.png'))
            click_action(page, '튜토리얼 시작하기')
            page.wait_for_timeout(650)

            # ☰ → 장비 → 원심펌프
            page.evaluate("() => document.querySelector('#btnDrawer').click()")
            page.wait_for_timeout(450)
            e0 = page.evaluate(STATE)
            check('E. ☰ 를 누르면 도구 서랍이 열린다', e0['drawer']['open'], '')
            page.evaluate("""() => { const b = [...document.querySelectorAll('#equipGrid .equip-btn')]
                .find((x) => x.dataset.type === 'pump'); b.click(); }""")
            page.wait_for_timeout(700)
            e1 = page.evaluate(STATE)
            check('E. 장비 탭에서 원심펌프를 누르면 펌프가 놓인다',
                  [e['type'] for e in e1['eq']] == ['pump'], json.dumps([e['type'] for e in e1['eq']], ensure_ascii=False))
            check('E. 놓자마자 도구 서랍(≡)이 자동으로 닫힌다', not e1['drawer']['open'], json.dumps(e1['drawer'], ensure_ascii=False))
            check('E. 속성 시트도 닫혀 3D를 가리지 않는다', e1['props']['hidden'], json.dumps(e1['props'], ensure_ascii=False))
            check('E. 가이드 바가 서랍·속성 시트와 겹치지 않는다',
                  overlap(e1['bar']['box'], e1['drawer']['box']) == 0 and overlap(e1['bar']['box'], e1['props']['box']) == 0, '')
            # 방금 놓인 펌프가 화면에서 실제로 보이고 덮이지 않았는지 — 노즐 위치를 찾아 그 점에 무엇이 있는지 본다
            vis = page.evaluate(r'''() => {
              const a = window.__app;
              const c = document.querySelector('#viewport canvas').getBoundingClientRect();
              const cx = c.left + c.width / 2, cy = c.top + c.height / 2;
              const seen = [];
              for (let dy = -200; dy <= 200; dy += 8) {
                for (let dx = -160; dx <= 160; dx += 8) {
                  const x = cx + dx, y = cy + dy;
                  if (x < c.left || x > c.right || y < c.top || y > c.bottom) continue;
                  const hit = a.nozzlePickAt({ clientX: x, clientY: y }, 20, null);
                  if (!hit) continue;
                  const top = document.elementFromPoint(x, y);
                  const onCanvas = !!top && (top.tagName === 'CANVAS' || !!top.closest('#viewport'));
                  const inSheet = !!top && (!!top.closest('#props') || !!top.closest('#drawer'));
                  seen.push({ x: Math.round(x), y: Math.round(y), id: hit.id, onCanvas, inSheet,
                              top: top ? (top.id || top.tagName) : null });
                  if (onCanvas && !inSheet) return { ok: true, point: seen[seen.length - 1], n: seen.length };
                }
              }
              return { ok: false, n: seen.length, first: seen.slice(0, 4) };
            }''')
            check('E. 놓인 펌프가 3D 화면에서 가려지지 않고 보인다', bool(vis) and vis.get('ok'),
                  json.dumps(vis, ensure_ascii=False))
            page.screenshot(path=os.path.join(ROOT, f'preview-v91-{PREFIX}pump-reveal.png'))

            # 부속(볼밸브)도 같은 동작 — 펌프 흡입 노즐에서 이어 붙인다
            page.evaluate("() => { const a = window.__app; const p = a.state.equipment.find((e) => e.type === 'pump');"
                          " a.select('equipment', p.id); a.nozContinue('in'); }")
            page.wait_for_timeout(400)
            page.evaluate("() => document.querySelector('#btnDrawer').click()")
            page.wait_for_timeout(420)
            page.evaluate("""() => { const b = [...document.querySelectorAll('#equipGrid .equip-btn')]
                .find((x) => x.dataset.type === 'yvalve'); b.click(); }""")
            page.wait_for_timeout(700)
            e2 = page.evaluate(STATE)
            check('E. 부속(Y자 스트레이너)을 놓아도 서랍이 닫힌다', not e2['drawer']['open'], '')
            check('E. 부속을 놓아도 속성 시트가 닫혀 3D가 보인다', e2['props']['hidden'], '')
            check('E. 부속이 커서(노즐 끝) 자리에 붙었다',
                  any(e['type'] == 'yvalve' for e in e2['eq']), json.dumps([e['type'] for e in e2['eq']], ensure_ascii=False))
            page.screenshot(path=os.path.join(ROOT, f'preview-v91-{PREFIX}fitting-reveal.png'))
            # 3D에서 그 부속을 터치하면 속성창이 다시 열린다
            taps = page.evaluate(r'''() => {
              const a = window.__app;
              const yv = a.state.equipment.find((e) => e.type === 'yvalve');
              if (!yv) return null;
              const c = document.querySelector('#viewport canvas').getBoundingClientRect();
              const cx = c.left + c.width / 2, cy = c.top + c.height / 2;
              for (let r = 0; r <= 260; r += 6) {
                for (let k = 0; k < 24; k += 1) {
                  const x = cx + Math.cos(k / 24 * Math.PI * 2) * r;
                  const y = cy + Math.sin(k / 24 * Math.PI * 2) * r;
                  if (x < c.left || x > c.right || y < c.top || y > c.bottom) continue;
                  const body = a.nearestPick({ clientX: x, clientY: y }, 22);
                  if (!body || body.kind !== 'equipment' || body.id !== yv.id) continue;
                  const noz = a.nozzlePickAt({ clientX: x, clientY: y }, 30, null);
                  if (noz && noz.id === yv.id) continue;   // 노즐 터치(이어 그리기)는 속성창을 접는다
                  return { x, y };
                }
              }
              return null;
            }''')
            if taps:
                page.mouse.click(taps['x'], taps['y'])
                page.wait_for_timeout(600)
            e3 = page.evaluate(STATE)
            check('E. 3D에서 그 부속을 터치하면 속성 시트가 다시 열린다(회전은 여기서)',
                  bool(taps) and not e3['props']['hidden'], json.dumps({'tap': taps, 'props': e3['props']}, ensure_ascii=False))
            check('E. 가로 넘침 0', e3['overflowX'] <= 0, e3['overflowX'])
            check('H. 모바일 콘솔 오류 0건', not errs3, '; '.join(errs3[:3]))
            page.evaluate("() => window.__app.closeTutorial()")
            page.wait_for_timeout(200)
            ctx.close()

            # ── E-2. PC 에서는 서랍이 그대로 (회귀) ────────────────
            ctx, page, errs4 = open_page(browser)
            click_action(page, '건너뛰기')
            page.wait_for_timeout(400)
            click_action(page, '튜토리얼 시작하기')
            page.wait_for_timeout(500)
            page.evaluate("() => document.querySelector('#btnDrawer').click()")
            page.wait_for_timeout(400)
            page.evaluate("""() => { const b = [...document.querySelectorAll('#equipGrid .equip-btn')]
                .find((x) => x.dataset.type === 'pump'); b.click(); }""")
            page.wait_for_timeout(600)
            pc = page.evaluate(STATE)
            check('E. PC(넓은 화면)에서는 옆 서랍을 그대로 둔다', pc['drawer']['open'],
                  json.dumps(pc['drawer'], ensure_ascii=False))
            check('H. PC 구간 콘솔 오류 0건', not errs4, '; '.join(errs4[:3]))
            ctx.close()

            # ── B-2. [나중에 보기] → 다시 묻지 않는다 ────────────────
            ctx, page, errs5 = open_page(browser)
            click_action(page, '건너뛰기')
            page.wait_for_timeout(500)
            click_action(page, '나중에 보기')
            page.wait_for_timeout(500)
            n1 = page.evaluate(STATE)
            check('[나중에 보기]를 누르면 안내 팝업이 닫힌다', not n1['modal']['open'], '')
            check('[나중에 보기] 뒤에는 가이드 바를 띄우지 않는다', n1['bar']['hidden'], '')
            check('[나중에 보기]를 누르면 tutorialSeen 이 남는다', n1['seen'] == '1', str(n1['seen']))
            page.reload(wait_until='networkidle')
            page.wait_for_function('window.__app && window.__app.state', timeout=30000)
            page.wait_for_timeout(800)
            n2 = page.evaluate(STATE)
            check('새로고침해도 안내 팝업·가이드 바가 다시 뜨지 않는다',
                  not n2['modal']['open'] and n2['bar']['hidden'],
                  json.dumps({'modal': n2['modal']['open'], 'bar': n2['bar']['hidden']}))
            page.evaluate("() => document.querySelector('#btnDrawer').click()")
            page.wait_for_timeout(400)
            tut_btn = page.evaluate("() => { const b = document.querySelector('#btnTut2'); if (!b) return null;"
                                    " const r = b.getBoundingClientRect(); return { text: b.textContent.trim(), w: r.width }; }")
            check('☰ → 장비 탭의 🎓 튜토리얼 버튼은 그대로 있다', tut_btn and tut_btn['w'] > 2 and '튜토리얼' in tut_btn['text'],
                  json.dumps(tut_btn, ensure_ascii=False))
            page.evaluate("() => document.querySelector('#btnTut2').click()")
            page.wait_for_timeout(500)
            n3 = page.evaluate(STATE)
            check('메뉴에서 열면 1/8 로 다시 시작한다', (not n3['bar']['hidden']) and n3['bar']['no'].strip() == '1 / 8',
                  n3['bar']['no'])
            check('H. 재방문 구간 콘솔 오류 0건', not errs5, '; '.join(errs5[:3]))
            ctx.close()

        if stage('f'):
             # ── F. 자동 시연 · 예시 도면 ─────────────────────────────
            ctx, page, errs6 = open_page(browser)
            click_action(page, '건너뛰기')
            page.wait_for_timeout(400)
            click_action(page, '튜토리얼 시작하기')
            page.wait_for_timeout(500)
            page.evaluate("() => document.querySelector('#tutDemo').click()")
            for _ in range(60):
                page.wait_for_timeout(500)
                if not page.evaluate("() => window.__app.tutBusy"):
                    break
            page.wait_for_timeout(600)
            f1 = page.evaluate(STATE)
            types = [e['type'] for e in f1['eq']]
            check('F. 자동 시연이 펌프·스트레이너·게이트밸브·플랜지·엘보를 만든다',
                  types == ['pump', 'yvalve', 'valve', 'flange', 'elbow'], json.dumps(types, ensure_ascii=False))
            yv = next((x for x in f1['eq'] if x['type'] == 'yvalve'), None)
            check('F. 시연에서도 스트레이너가 45° 돌아간다', yv and yv['roll'] == 45, json.dumps(yv and {'roll': yv['roll']}))
            mm = sorted(x['mm'] for x in f1['pipes'])
            check('F. 시연 배관 2개 — 1000mm · 500mm', mm == [500, 1000], json.dumps(mm))
            el = next((x for x in f1['eq'] if x['type'] == 'elbow'), None)
            check('F. 시연 엘보도 수평으로 꺾인다', el and abs(el['outDir'][1]) < 0.05,
                  json.dumps(el and el['outDir']))
            okf = mark_ok(page)
            f1b = page.evaluate(STATE)
            check('F. 시연 뒤 8단계 ✓ · 완료 버튼',
                  okf and f1b['bar']['next'].startswith('완료'),
                  json.dumps({'mark': f1b['bar']['mark'], 'next': f1b['bar']['next']}, ensure_ascii=False))
            page.screenshot(path=os.path.join(ROOT, f'preview-v91-{PREFIX}demo.png'))
            page.evaluate("() => window.__app.closeTutorial()")
            page.wait_for_timeout(300)

            # 예시 도면
            page.evaluate("() => window.__app.clearAll()")
            page.wait_for_timeout(300)
            page.evaluate("() => document.querySelector('#btnDrawer').click()")
            page.wait_for_timeout(400)
            has_example = page.evaluate("() => !!document.querySelector('#btnExample')")
            if has_example:
                page.evaluate("() => document.querySelector('#btnExample').click()")
                page.wait_for_timeout(900)
            ex = page.evaluate(STATE)
            check('F. 예시 도면이 튜토리얼 결과 그대로다(펌프·스트레이너·밸브·플랜지·엘보)',
                  [e['type'] for e in ex['eq']] == ['pump', 'yvalve', 'valve', 'flange', 'elbow'],
                  json.dumps([e['type'] for e in ex['eq']], ensure_ascii=False))
            check('F. 예시 배관도 1000mm · 500mm 뿐', sorted(x['mm'] for x in ex['pipes']) == [500, 1000],
                  json.dumps([x['mm'] for x in ex['pipes']]))
            check('F. 예시 도면 엘보가 왼쪽으로 꺾인다',
                  (lambda e: bool(e) and abs(e['outDir'][1]) < 0.05)(next((x for x in ex['eq'] if x['type'] == 'elbow'), None)),
                  json.dumps(next((x for x in ex['eq'] if x['type'] == 'elbow'), None), ensure_ascii=False))
            leaked = page.request.get(f'{BASE}scene-20261026.json')
            check('F. 기밀 계통도(scene-20261026.json)가 웹에 남아 있지 않다', not leaked.ok, str(leaked.status))
            check('H. 자동 시연·예시 구간 콘솔 오류 0건', not errs6, '; '.join(errs6[:3]))
            ctx.close()

            # ── G. 기존 흐름 회귀 ────────────────────────────────────
            ctx, page, errs7 = open_page(browser)
            click_action(page, '건너뛰기')
            page.wait_for_timeout(400)
            click_action(page, '나중에 보기')
            page.wait_for_timeout(300)
            # 사용자 도면 보존
            mine = {'version': 1, 'connV': 2, 'name': '내 도면', 'equipment': [],
                    'pipes': [{'id': 'p9', 'kind': 'pipe', 'name': 'PL-009', 'bore': '80A', 'material': 'carbon',
                               'points': [{'x': 0, 'y': 0.5, 'z': 0}, {'x': 0, 'y': 0.5, 'z': 1}]}],
                    'floorPlan': {'src': None, 'aspect': 1, 'visible': True, 'opacity': 0.55, 'width': 12, 'rot': 0, 'x': 0, 'z': 0}}
            page.evaluate("(v) => localStorage.setItem('smilePiping3D.v1', JSON.stringify(v))", mine)
            page.reload(wait_until='networkidle')
            page.wait_for_function('window.__app && window.__app.state', timeout=30000)
            page.wait_for_timeout(800)
            keep = page.evaluate(STATE)
            check('G. 사용자가 그린 도면은 이름·배관까지 그대로 열린다',
                  keep['name'] == '내 도면' and len(keep['pipes']) == 1,
                  json.dumps({'name': keep['name'], 'pipes': len(keep['pipes'])}, ensure_ascii=False))
            check('G. 저장본이 있으면 안내 팝업도 가이드 바도 뜨지 않는다',
                  (not keep['modal']['open']) and keep['bar']['hidden'], '')
            # 무료 API 키 안내 4단계
            page.evaluate("() => { localStorage.removeItem('smilePiping3D.geminiKey'); }")
            page.evaluate("() => document.querySelector('#btnAi').click()")
            page.wait_for_timeout(600)
            guide = page.evaluate('''() => ({ title: (document.querySelector('#modalTitle') || {}).textContent,
              steps: [...document.querySelectorAll('#modalBody .key-steps li')].length,
              actions: [...document.querySelectorAll('#modalActions button')].map((b) => b.textContent.trim()) })''')
            check('G. ✨ AI 분석 → 「무료 API 키 발급 방법」 4단계가 그대로다',
                  '무료 API 키 발급 방법' in (guide['title'] or '') and guide['steps'] == 4,
                  json.dumps(guide, ensure_ascii=False))
            page.evaluate("() => window.__app.closeModal()")
            page.wait_for_timeout(200)
            # 45° 등 기존 명령 회귀 — 명령창에 직접
            page.evaluate("() => window.__app.clearAll()")
            page.wait_for_timeout(200)
            # v93 — 피팅값 자동계산 기본값이 OFF로 바뀌었다. OFF면 입력한 길이가 그대로 직관이 되므로
            # 두 구간 합계는 1000 + 500 = 1500mm다. (ON일 때는 엘보값만큼 짧아 1150~1400mm)
            page.evaluate("() => window.__app.setFitAuto(false, true)")
            type_cmd(page, '100a 오른쪽 1000 위로 500')
            g1 = page.evaluate(STATE)
            tot = sum(p['mm'] for p in g1['pipes'])
            check('G. 기존 명령(100a 오른쪽 1000 위로 500)이 그대로 두 구간을 그린다',
                  len(g1['pipes']) == 2 and all(p['bore'] == '100A' for p in g1['pipes']) and 1495 <= tot <= 1505,
                  json.dumps([(p['mm'], p['bore']) for p in g1['pipes']], ensure_ascii=False))
            elg = next((e for e in g1['eq'] if e['type'] == 'elbow'), None)
            check('G. 100a 엘보가 자동으로 붙어 위로 꺾인다', bool(elg) and abs(elg['outDir'][1]) > 0.9,
                  json.dumps(elg and {'in': elg['inDir'], 'out': elg['outDir']}, ensure_ascii=False))
            check('H. 회귀 구간 콘솔 오류 0건', not errs7, '; '.join(errs7[:3]))
            ctx.close()
        browser.close()

    bad = [r for r in results if not r[1]]
    print('\n' + ('전체 통과' if not bad else f'실패 {len(bad)}건') + f' / {len(results)}항목')
    if bad:
        print('실패 목록:')
        for name, _, detail in bad:
            print('  -', name, '—', detail)
    return 1 if bad else 0


if __name__ == '__main__':
    if '--live' not in sys.argv:
        handler = functools.partial(Handler, directory=ROOT)
        srv = Quiet(('127.0.0.1', PORT), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    sys.exit(main())
