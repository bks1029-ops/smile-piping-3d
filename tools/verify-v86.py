#!/usr/bin/env python3
"""v86 검증 — ① 「사용 방법」 팝업 현행화 ② 45° 경사 꺾임 엘보 누락·겹침 수정.

사용자 제보(2026-11-28):
  · `32518` — 「사용 방법」 팝업이 초기 버전 설명 그대로 → "사용방법 업데이트 해야겠다"
  · `32527` — "45도 이상하게 그려진다" — 수평→45° 아래 꺾임에 45° 엘보가 빠지고,
    위 꺾임에서는 직관이 엘보 끝면이 아닌 안쪽에서 시작해 파고들었다.

검사 항목
 A. 사용 방법 팝업 — 제목·최신 기능(조이스틱 45°·피팅값 자동계산·오프셋/✂절단·🔗잇기·🧲자석·
    🖨️인쇄·업체명·1·2·4컷·수량표/절단표) 반영, 구형 문구('3D에서 배관 그리기') 없음
 B. 팝업 레이아웃 — PC(1440) 두 칸 카드·넘침 0, 모바일(390) 한 칸·본문 스크롤·넘침 0·확인 버튼 보임
 C. 45° 꺾임 기하 — 수평→45° 상승/하강/수평, 45°→수평: 꺾임마다 45° 엘보가 서고
    엘보 양쪽 접합면이 배관 시작·끝점과 **0mm(≤0.5mm)** 로 맞물린다 (fitAuto ON·OFF 각각)
 D. 파고듦 없음 — 배관 끝이 엘보 중심에서 face보다 가까이 들어가지 않는다
 E. 45°+90° 혼합 경로, 3구간 연속 45° 지그재그 — 모든 꺾임에 엘보·접합면 일치
 F. 되돌아가는 45° — 엘보 하나로 이을 수 없으므로 그리지 않고 안내(겹친 배관 없음)
 G. 회귀 — 45° 엘보 face 63.5 · 오프셋 500(707.1/580.1) · 절단 길이 합 + 엘보값 = 중심선
 H. 콘솔 오류 0

로컬: python3 tools/verify-v86.py          (127.0.0.1:8786)
라이브: python3 tools/verify-v86.py --live
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8786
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


# ── 공통 JS ────────────────────────────────────────────────────────────
# 장면의 45° 조인트를 기하로 잰다 — 엘보 접합면 ↔ 배관 끝 거리, 엘보 중심까지 거리.
JOINTS = '''() => {
  const a = window.__app;
  const S = window.__store;
  const R = (v) => Math.round(v * 10000) / 10;      // m → 0.1mm
  const elbows = a.state.equipment.filter((e) => /elbow/.test(e.type)).map((e) => {
    const faces = S.equipConnectFaces(e);
    const dims = S.elbowDims(e.type, e.bore || '100A');
    // 다리 사이 각 — 두 접합면 법선(엘보에서 바깥으로) 사이 각
    const [f1, f2] = faces;
    const dot = f1.axis.x * f2.axis.x + f1.axis.y * f2.axis.y + f1.axis.z * f2.axis.z;
    return {
      type: e.type, bore: e.bore, face: R(dims.face),
      at: { x: R(e.x), y: R(e.y), z: R(e.z) },
      legsDeg: Math.round(Math.acos(Math.max(-1, Math.min(1, dot))) * 1800 / Math.PI) / 10,
      faces: faces.map((f) => ({ x: R(f.tip.x), y: R(f.tip.y), z: R(f.tip.z),
        ax: { x: Math.round(f.axis.x * 1000) / 1000, y: Math.round(f.axis.y * 1000) / 1000, z: Math.round(f.axis.z * 1000) / 1000 } })),
    };
  });
  const ends = [];
  a.state.pipes.forEach((p, pi) => {
    const pts = p.points;
    [0, pts.length - 1].forEach((i) => {
      const q = pts[i];
      const inner = pts[i === 0 ? 1 : pts.length - 2] || q;
      let bf = null;
      elbows.forEach((e) => e.faces.forEach((f) => {
        const d = Math.hypot(f.x - q.x, f.y - q.y, f.z - q.z);
        if (!bf || d < bf.d) bf = { d, e };
      }));
      let bc = null;
      elbows.forEach((e) => {
        const d = Math.hypot(e.at.x - q.x, e.at.y - q.y, e.at.z - q.z);
        if (!bc || d < bc.d) bc = { d, e };
      });
      const dx = q.x - inner.x, dy = q.y - inner.y, dz = q.z - inner.z;
      const dl = Math.hypot(dx, dy, dz) || 1;
      ends.push({
        pipe: pi, at: i, p: { x: R(q.x), y: R(q.y), z: R(q.z) },
        dir: { x: Math.round(dx / dl * 1000) / 1000, y: Math.round(dy / dl * 1000) / 1000,
          z: Math.round(dz / dl * 1000) / 1000 },
        faceGap: bf ? R(bf.d) : null, faceType: bf ? bf.e.type : null,
        centerGap: bc ? R(bc.d) : null, centerType: bc ? bc.e.type : null,
      });
    });
  });
  // 배관 끝끼리 맞닿은 '이음' — 엘보가 있어야 하는 자리
  const joints = [];
  for (let i = 0; i < ends.length; i += 1) {
    for (let j = i + 1; j < ends.length; j += 1) {
      const A = ends[i], B = ends[j];
      if (A.pipe === B.pipe) continue;
      const d = Math.hypot(A.p.x - B.p.x, A.p.y - B.p.y, A.p.z - B.p.z);
      if (d > 1) continue;
      const elbow = elbows.find((e) => Math.hypot(e.at.x - A.p.x, e.at.y - A.p.y, e.at.z - A.p.z) <= 1);
      joints.push({ at: A.p, gap: R(d), elbow: elbow ? elbow.type : null });
    }
  }
  return {
    pipes: a.state.pipes.length,
    elbows, ends, joints,
    toast: Array.from(document.querySelectorAll('#toastHost .toast')).map((t) => t.textContent).join(' | '),
    notes: a.state.pipes.map((p) => p.points.length),
  };
}'''

# 한 경로를 그리고 조인트를 잰다 — steps: [['seg',axis,sign,meters] | ['diag',axis,mode,sign,vert,meters]]
ROUTE = '''async (args) => {
  const [steps, fit, bore, start] = args;
  const a = window.__app;
  a.closeModal && a.closeModal();
  a.clearAll({ silent: true });
  a.pending = null;
  a.setDiag45(false, true);
  a.setFitAuto(!!fit, true);
  a.setCmdBore(bore || '100A', true);
  a.setDirFrame('plan', true);
  a.setCmdCursor(start || { x: 0, y: 0, z: 0 }, true);
  steps.forEach((s) => {
    if (s[0] === 'seg') {
      a.setDiag45(false, true);
      a.execOps([{ op: 'seg', world: true, axis: s[1], sign: s[2], meters: s[3] }], { source: 'cmd' });
    } else if (s[0] === 'dir') {
      a.setDiag45(false, true);
      a.execOps([{ op: 'seg', world: true, dir: { x: s[1][0], y: s[1][1], z: s[1][2] }, meters: s[2] }],
        { source: 'cmd' });
    } else if (s[0] === 'diag') {
      a.setDiagMode(s[2]);
      a.execOps([{ op: 'diag', world: true, axis: s[1], sign: s[3], vert: s[4], angle: 45,
        meters: s[5] }], { source: 'cmd' });
      a.setDiag45(false, true);
    }
  });
  a.rebuild();
  return null;
}'''

HELP_UI = '''() => {
  const a = window.__app;
  a.openHelp();
  const card = document.querySelector('#modalRoot .modal-card');
  const body = document.querySelector('#modalBody');
  const root = document.querySelector('#modalRoot');
  const cr = card.getBoundingClientRect();
  const br = body.getBoundingClientRect();
  const wide = card.classList.contains('wide');
  // 본문 안쪽 요소가 카드 밖으로 넘치는지
  let over = -1e9;
  Array.from(body.querySelectorAll('*')).forEach((el) => {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return;
    over = Math.max(over, r.right - br.right, br.left - r.left);
  });
  const cols = getComputedStyle(body.querySelector('.help-grid')).gridTemplateColumns.split(' ').length;
  const text = body.textContent;
  const btn = Array.from(document.querySelectorAll('#modalActions .btn')).find((b) => b.textContent.trim() === '확인');
  const btnR = btn ? btn.getBoundingClientRect() : null;
  return {
    hidden: root.hidden, title: document.querySelector('#modalTitle').textContent.trim(),
    wide, cols, text,
    card: { l: Math.round(cr.left), t: Math.round(cr.top), r: Math.round(cr.right), b: Math.round(cr.bottom),
      w: Math.round(cr.width), h: Math.round(cr.height) },
    body: { scrollH: body.scrollHeight, clientH: body.clientHeight, overflowY: getComputedStyle(body).overflowY },
    overflowX: Math.round(over * 10) / 10,
    vw: window.innerWidth, vh: window.innerHeight,
    scrollW: document.documentElement.scrollWidth,
    btn: btnR ? { l: Math.round(btnR.left), r: Math.round(btnR.right), t: Math.round(btnR.top), b: Math.round(btnR.bottom) } : null,
  };
}'''


def joint_problems(g, expect_elbows, expect_types=None):
    """조인트 검사.

    · 꺾임마다 엘보가 서고(개수), 엘보의 **양쪽 접합면**이 배관 시작·끝점과 0.5mm 안으로
      맞물려야 한다 — 이것이 '엘보 누락'과 '직관이 엘보 안쪽에서 시작'을 함께 잡는다.
    · 배관 끝이 엘보 중심보다 face 안쪽으로 들어가면 파고듦.
    · 배관 끝끼리 0.5mm 안으로 맞닿았는데 엘보가 없으면 이음 없이 겹친 것.
    """
    bad = []
    if len(g['elbows']) != expect_elbows:
        bad.append(f"엘보 {len(g['elbows'])}개 (기대 {expect_elbows})")
    if expect_types:
        got = sorted(e['type'] for e in g['elbows'])
        if got != sorted(expect_types):
            bad.append(f"엘보 종류 {got} (기대 {sorted(expect_types)})")
    for e in g['elbows']:
        for f in e['faces']:
            near = min((((en['p']['x'] - f['x']) ** 2 + (en['p']['y'] - f['y']) ** 2
                         + (en['p']['z'] - f['z']) ** 2) ** 0.5 for en in g['ends']), default=9e9)
            if near > 0.5:
                bad.append(f"{e['type']} 접합면 {f['x'], f['y'], f['z']} 에 배관 끝이 없다 ({round(near, 2)}mm)")
        if e['type'] == 'elbow45' and abs(e['legsDeg'] - 135) > 0.2:
            bad.append(f"45° 엘보 다리 각 {e['legsDeg']}° (135° 여야)")
        if e['type'] == 'elbow' and abs(e['legsDeg'] - 90) > 0.2:
            bad.append(f"엘보 다리 각 {e['legsDeg']}° (90° 여야)")
    # 파고듦 — 배관 끝이 엘보 중심에서 face보다 가까우면 엘보 몸체 안이다
    for en in g['ends']:
        if en['centerGap'] is None:
            continue
        e = next((x for x in g['elbows'] if x['type'] == en['centerType']), None)
        if e and en['centerGap'] < e['face'] - 0.6:
            # 다리 방향이 다른 엘보(다른 조인트)일 수 있으니 접합면과도 견준다
            if en['faceGap'] is None or en['faceGap'] > 0.5:
                bad.append(f"배관끝 {en['p']} 이 {e['type']} 몸체 안 (중심 {en['centerGap']} < face {e['face']})")
    # 엘보 없이 맞닿은 배관 끝
    for i in range(len(g['ends'])):
        for j in range(i + 1, len(g['ends'])):
            A, B = g['ends'][i], g['ends'][j]
            if A['pipe'] == B['pipe']:
                continue
            d = ((A['p']['x'] - B['p']['x']) ** 2 + (A['p']['y'] - B['p']['y']) ** 2
                 + (A['p']['z'] - B['p']['z']) ** 2) ** 0.5
            if d > 0.5:
                continue
            has = any(((e['at']['x'] - A['p']['x']) ** 2 + (e['at']['y'] - A['p']['y']) ** 2
                       + (e['at']['z'] - A['p']['z']) ** 2) ** 0.5 <= 1 for e in g['elbows'])
            if not has:
                bad.append(f"엘보 없이 맞닿은 이음 @{A['p']}")
    return bad


def run_help(browser, errs):
    """A·B. 사용 방법 팝업"""
    page = browser.new_page(viewport={'width': 1440, 'height': 900})
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(BASE + '?v=86', wait_until='networkidle')
    page.wait_for_function('window.__app && window.__app.state', timeout=30000)
    page.wait_for_timeout(600)
    g = page.evaluate(HELP_UI)
    t = g['text']
    need = [
        ('조이스틱 방향', '← ↑ → 앞 ↓ 뒤' in t),
        ('45° 위·아래·수평', '위45°' in t and '아래45°' in t and '수평45°' in t),
        ('피팅값 자동계산', '피팅값 자동계산' in t),
        ('45° 오프셋·직관 절단', '45° 오프셋' in t and '직관 절단' in t),
        ('🔗 잇기', '잇기' in t),
        ('🧲 자석·정렬선', '자석' in t and '정렬' in t),
        ('🖨️ 도면 인쇄', '도면 인쇄' in t and '컷 담기' in t),
        ('A4 가로/세로·1·2·4컷', 'A4 가로/세로' in t and '1·2·4컷' in t),
        ('수량표·절단표', '수량표' in t and '절단표' in t),
        ('업체명', '업체명' in t),
        ('손 그리기', '손 그리기' in t),
    ]
    check('A. 「사용 방법」 팝업이 열리고 제목이 그대로다', not g['hidden'] and g['title'] == '사용 방법',
          json.dumps({'title': g['title'], 'hidden': g['hidden']}, ensure_ascii=False))
    miss = [n for n, ok in need if not ok]
    check('A. 현재 기능이 모두 들어 있다 (' + ', '.join(n for n, _ in need) + ')', not miss,
          '빠짐: ' + ', '.join(miss) if miss else '')
    old = [s for s in ['3D에서 배관 그리기', '높이는 HUD의 숫자로', '바닥을 터치해 점을 찍'] if s in t]
    check('A. 구형 안내 문구(3D에서 배관 그리기 등)가 남아 있지 않다', not old, json.dumps(old, ensure_ascii=False))
    check('B. PC 1440 — 사용 방법 카드가 두 칸으로 넓게 펼쳐진다 (wide·2열)',
          g['wide'] and g['cols'] == 2, json.dumps({'wide': g['wide'], 'cols': g['cols']}, ensure_ascii=False))
    check('B. PC 1440 — 카드가 화면 안에 있고 본문이 가로로 넘치지 않는다',
          g['card']['l'] >= 0 and g['card']['r'] <= g['vw'] and g['card']['t'] >= 0
          and g['card']['b'] <= g['vh'] and g['overflowX'] <= 0.5 and g['scrollW'] <= g['vw'],
          json.dumps({'card': g['card'], 'overflowX': g['overflowX'], 'vw': g['vw']}, ensure_ascii=False))
    page.evaluate("() => window.__app.closeModal()")
    page.close()

    # 모바일 390×844
    errs2 = []
    page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page.on('console', lambda m: errs2.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errs2.append('pageerror: ' + str(e)))
    page.goto(BASE + '?v=86', wait_until='networkidle')
    page.wait_for_function('window.__app && window.__app.state', timeout=30000)
    page.wait_for_timeout(600)
    page.evaluate("() => window.__app.openHelp()")
    page.wait_for_timeout(400)
    m = page.evaluate(HELP_UI)
    check('B. 모바일 390 — 사용 방법 카드가 화면 안에 들어오고 한 칸으로 쌓인다',
          m['card']['l'] >= 0 and m['card']['r'] <= m['vw'] + 0.5 and m['card']['b'] <= m['vh'] + 0.5
          and m['cols'] == 1 and m['wide'], json.dumps({'card': m['card'], 'cols': m['cols'], 'vw': m['vw']}, ensure_ascii=False))
    check('B. 모바일 390 — 본문이 스크롤되고 가로 넘침이 없다',
          m['body']['overflowY'] == 'auto' and m['body']['scrollH'] > m['body']['clientH']
          and m['overflowX'] <= 0.5 and m['scrollW'] <= m['vw'],
          json.dumps({'body': m['body'], 'overflowX': m['overflowX'], 'scrollW': m['scrollW']}, ensure_ascii=False))
    check('B. 모바일 390 — 확인 버튼이 화면 안에 보인다',
          m['btn'] and m['btn']['b'] <= m['vh'] + 0.5 and m['btn']['r'] <= m['vw'] + 0.5,
          json.dumps(m['btn'], ensure_ascii=False))
    check('B. 모바일 390 — 콘솔 오류 0건', not errs2, '; '.join(errs2[:3]))
    # 미리보기 ① — 모바일 사용 방법 팝업
    page.evaluate("() => { const b = document.querySelector('#modalBody'); b.scrollTop = 0; }")
    page.wait_for_timeout(250)
    page.screenshot(path=os.path.join(ROOT, 'preview-v86-help.png'))
    page.evaluate("() => window.__app.closeModal()")
    page.close()


def run_geometry(browser, errs):
    """C·D·E·F. 45° 꺾임 기하"""
    page = browser.new_page(viewport={'width': 1440, 'height': 900})
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(BASE + '?v=86', wait_until='networkidle')
    page.wait_for_function('window.__app && window.__app.state', timeout=30000)
    page.wait_for_timeout(600)
    page.evaluate("""async () => { window.__store = await import('./js/store.js?v=86'); }""")

    def route(steps, fit=True, bore='50A', start=None):
        page.evaluate(ROUTE, [steps, fit, bore, start])
        page.wait_for_timeout(120)
        return page.evaluate(JOINTS)

    # C1 — 수평 → 45° 상승 → 수평 (사용자 `32527` 상황, fitAuto ON)
    g = route([['seg', 'x', 1, 3], ['diag', 'x', 'up', 1, 1, 0.835], ['seg', 'x', 1, 2]], True)
    bad = joint_problems(g, 2, ['elbow45', 'elbow45'])
    check('C. 수평→45° 상승→수평 — 꺾임 2곳 모두 45° 엘보가 서고 접합면이 0.5mm 안으로 맞물린다',
          not bad and len(g['elbows']) == 2 and all(e['type'] == 'elbow45' for e in g['elbows'])
          and all(e['legsDeg'] == 135 for e in g['elbows']),
          '; '.join(bad) if bad else json.dumps([{k: e[k] for k in ('type', 'at', 'face', 'legsDeg')} for e in g['elbows']], ensure_ascii=False))
    # C2 — 같은 경로 fitAuto OFF
    g = route([['seg', 'x', 1, 3], ['diag', 'x', 'up', 1, 1, 0.835], ['seg', 'x', 1, 2]], False)
    bad = joint_problems(g, 2, ['elbow45', 'elbow45'])
    check('C. fitAuto OFF 에서도 꺾임 2곳 엘보·접합면 0.5mm 일치 (배관은 자르지 않고 엘보를 끝에 붙임)',
          not bad and len(g['elbows']) == 2, '; '.join(bad) if bad else
          json.dumps([e['at'] for e in g['elbows']], ensure_ascii=False))
    # C3 — 45° 아래로 내려가며 수평
    g = route([['seg', 'x', 1, 2], ['diag', 'x', 'down', 1, -1, 0.835], ['seg', 'x', 1, 2]],
              True, '50A', {'x': 0, 'y': 2, 'z': 0})
    bad = joint_problems(g, 2, ['elbow45', 'elbow45'])
    check('C. 높은 곳에서 45° 아래로 내려가 수평 — 꺾임 2곳 엘보·접합면 일치', not bad, '; '.join(bad))
    # C4 — 45° 수평(XZ 바닥 대각선) → 수평 — 앞 배관은 +Z, 대각선은 +X+Z, 다음은 +X
    g = route([['seg', 'z', 1, 2], ['dir', [0.7071, 0, 0.7071], 0.835], ['seg', 'x', 1, 2]], True)
    bad = joint_problems(g, 2, ['elbow45', 'elbow45'])
    check('C. 수평 45°(바닥 대각선) → 수평 — 꺾임 2곳 엘보·접합면 일치', not bad, '; '.join(bad))
    # C5 — 100A (엘보값 63.5mm)
    g = route([['seg', 'x', 1, 3], ['diag', 'x', 'up', 1, 1, 1.2], ['seg', 'x', 1, 2]], True, '100A')
    bad = joint_problems(g, 2, ['elbow45', 'elbow45'])
    check('C. 100A — 45° 엘보 face 63.5mm, 접합면 0.5mm 일치',
          not bad and all(abs(e['face'] - 63.5) < 0.05 for e in g['elbows']),
          '; '.join(bad) if bad else json.dumps([e['face'] for e in g['elbows']]))
    # E1 — 45° → 90° 혼합 (45° 상승 뒤 수직)
    g = route([['seg', 'x', 1, 2], ['diag', 'x', 'up', 1, 1, 0.835], ['seg', 'z', 1, 1.5]], True)
    bad = joint_problems(g, 2, ['elbow45', 'elbow'])
    check('E. 45° 상승 → 앞(90°) 혼합 — 45° 엘보 + 90° 엘보가 각각 서고 접합면 일치',
          not bad and sorted(e['type'] for e in g['elbows']) == ['elbow', 'elbow45'],
          '; '.join(bad) if bad else json.dumps([(e['type'], e['legsDeg'], e['at']) for e in g['elbows']], ensure_ascii=False))
    # E2 — 45° 지그재그 (상승 → 하강) 3꺾임
    g = route([['seg', 'x', 1, 2], ['diag', 'x', 'up', 1, 1, 0.835], ['diag', 'x', 'down', 1, -1, 0.835],
               ['seg', 'x', 1, 2]], True)
    bad = joint_problems(g, 3, ['elbow45', 'elbow', 'elbow45'])   # 상승45 → 하강45 = 90° 꺾임
    check('E. 45° 지그재그(상승→하강→수평) — 45°·90°·45° 엘보가 서고 접합면 일치', not bad, '; '.join(bad))
    # F — 되돌아가는 45° (엘보 하나로 이을 수 없음) — 그리지 않고 안내
    page.evaluate("() => { window.__app.closeModal && window.__app.closeModal(); }")
    g = route([['seg', 'x', -1, 3]], True)
    before = g['pipes']
    g = route([['seg', 'x', -1, 3], ['diag', 'x', 'up', 1, 1, 0.835]], True)
    blocked = page.evaluate("() => window.__app.lastBlocked || ''")
    toast = page.evaluate("() => (document.querySelector('#toastHost .toast') || {}).textContent || ''")
    check('F. 되돌아가는 45°(다리 사이 45°)는 그리지 않고 「엘보 하나로 이을 수 없습니다」로 안내',
          g['pipes'] == 1 and not g['elbows'] and '이을 수 없' in blocked and '이을 수 없' in toast,
          json.dumps({'pipes': g['pipes'], 'elbows': len(g['elbows']), 'blocked': blocked[:50], 'toast': toast[:60]}, ensure_ascii=False))
    # ── S. 사용자 2026-11-29 제보 3장 (32540·32544·32546·32548) ──
    # S1. 수평 → 아래45° — 45° 엘보 (32546: 엘보와 직관 사이 빈 틈)
    for fit in (True, False):
        g = route([['seg', 'x', 1, 2], ['diag', 'x', 'down', 1, -1, 0.8], ['seg', 'x', 1, 1.5]],
                  fit, '50A', {'x': 0, 'y': 1.4, 'z': 0})
        bad = joint_problems(g, 2, ['elbow45', 'elbow45'])
        check(f'S. 수평 → 아래45° → 수평 (fitAuto {"ON" if fit else "OFF"}) — 45° 엘보 2개, 앞뒤 접합면 0.5mm 일치',
              not bad, '; '.join(bad))
    # S2. 아래45° → 위45° — 두 벡터 사잇각 90° → 90° 엘보 (32544: 엘보가 아예 없음)
    for fit in (True, False):
        g = route([['seg', 'x', 1, 2], ['diag', 'x', 'down', 1, -1, 0.8], ['diag', 'x', 'up', 1, 1, 0.8]],
                  fit, '50A', {'x': 0, 'y': 1.6, 'z': 0})
        bad = joint_problems(g, 2, ['elbow45', 'elbow'])
        check(f'S. 아래45° → 위45° (fitAuto {"ON" if fit else "OFF"}) — 가운데 90° 엘보, 접합면 0.5mm 일치',
              not bad, '; '.join(bad))
    # S3. 위45° → 아래45° — 90° 엘보 (32542: 엘보가 뒤집혀 직관을 파고듦)
    for fit in (True, False):
        g = route([['seg', 'x', 1, 2], ['diag', 'x', 'up', 1, 1, 0.8], ['diag', 'x', 'down', 1, -1, 0.8]],
                  fit, '50A', {'x': 0, 'y': 0, 'z': 0})
        bad = joint_problems(g, 2, ['elbow45', 'elbow'])
        check(f'S. 위45° → 아래45° (fitAuto {"ON" if fit else "OFF"}) — 가운데 90° 엘보, 접합면 0.5mm 일치',
              not bad, '; '.join(bad))
    # S4. 위45° → 수평(45° OFF) — 45° 엘보 (32540)
    for fit in (True, False):
        g = route([['seg', 'x', 1, 2], ['diag', 'x', 'down', 1, -1, 0.8], ['seg', 'x', 1, 1.5]],
                  fit, '50A', {'x': 0, 'y': 1.4, 'z': 0})
        bad = joint_problems(g, 2, ['elbow45', 'elbow45'])
        check(f'S. 45° 경사 → 수평(→) (fitAuto {"ON" if fit else "OFF"}) — 45° 엘보, 안쪽 파고듦 없음',
              not bad, '; '.join(bad))
    # S5. 연속 지그재그 (32548) — 수평 → 아래45 → 위45 → 아래45 → 수평 : 45°·90°·90°·45°
    for fit in (True, False):
        g = route([['seg', 'x', 1, 2], ['diag', 'x', 'down', 1, -1, 0.8], ['diag', 'x', 'up', 1, 1, 0.8],
                   ['diag', 'x', 'down', 1, -1, 0.8], ['seg', 'x', 1, 1.5]],
                  fit, '50A', {'x': 0, 'y': 1.6, 'z': 0})
        bad = joint_problems(g, 4, ['elbow45', 'elbow', 'elbow', 'elbow45'])
        check(f'S. 연속 지그재그 4꺾임 (fitAuto {"ON" if fit else "OFF"}) — 45°·90°·90°·45° 엘보, 모든 접합면 일치',
              not bad, '; '.join(bad[:4]))
    # S6. 직전 방향이 없는 상태(새 배관)로 이어 그어도 빈 이음이 남지 않는다 — 후처리 엘보
    g = page.evaluate('''() => {
      const a = window.__app;
      a.clearAll({ silent: true });
      a.setFitAuto(true, true);
      a.setCmdBore('50A', true);
      a.setDirFrame('plan', true);
      a.setCmdCursor({ x: 0, y: 0, z: 0 }, true);
      a.setDiag45(false, true);
      a.execOps([{ op: 'seg', world: true, axis: 'x', sign: 1, meters: 2 }], { source: 'cmd' });
      // 새 배관으로 끊고(lastDirV = null) 같은 점에서 45° 상승 — 예전에는 엘보가 안 섰다
      const c = { ...a.cmdCursor };
      a.execOps([{ op: 'newpipe' }], { source: 'cmd' });
      a.lastDirV = null;
      a.setCmdCursor(c, true);
      a.execOps([{ op: 'seg', world: true, dir: { x: 0.7071067811865476, y: 0.7071067811865476, z: 0 },
        meters: 0.9 }], { source: 'cmd' });
      a.rebuild();
      return null;
    }''')
    page.wait_for_timeout(120)
    g = page.evaluate(JOINTS)
    bad = joint_problems(g, 1, ['elbow45'])
    check('S. 직전 방향이 없어도 맞닿은 배관 끝에는 엘보가 서고 접합면이 0.5mm로 맞물린다 (후처리)',
          not bad, '; '.join(bad))

    # G — 회귀: 45° 엘보 face · 오프셋 · 절단 길이
    reg = page.evaluate('''async () => {
      const S = window.__store;
      const a = window.__app;
      a.clearAll({ silent: true });
      a.setCmdBore('100A', true);
      const off = a.offset45Info(500);
      // 45° 잇기와 같은 경로의 절단 합 + 엘보값 = 중심선
      a.setCmdBore('100A', true);
      a.setFitAuto(true, true);
      a.setCmdCursor({ x: 0, y: 0, z: 0 }, true);
      a.setDiag45(false, true);
      a.execOps([{ op: 'seg', world: true, axis: 'x', sign: 1, meters: 2 }], { source: 'cmd' });
      a.setDiagMode('up');
      a.execOps([{ op: 'diag', world: true, axis: 'x', sign: 1, vert: 1, angle: 45, meters: 1 }], { source: 'cmd' });
      a.setDiag45(false, true);
      a.execOps([{ op: 'seg', world: true, axis: 'x', sign: 1, meters: 2 }], { source: 'cmd' });
      const cuts = [];
      a.state.pipes.forEach((p, pi) => {
        for (let i = 1; i < p.points.length; i += 1) {
          const s = a.segCutInfo(p, i);
          if (s) cuts.push({ cut: s.cut, center: s.center });
        }
      });
      return {
        face45: S.elbowDims('elbow45', '100A').face,
        face45_50: S.elbowDims('elbow45', '50A').face,
        off: { hyp: off.hyp, cut: off.cut, B: off.B },
        cuts: cuts.map((c) => ({ cut: Math.round(c.cut * 1000 * 10) / 10, center: Math.round(c.center * 1000 * 10) / 10 })),
      };
    }''')
    check('G. 회귀 — 45° 엘보 face 100A 63.5 · 50A 34.9mm',
          abs(reg['face45'] - 0.0635) < 1e-6 and abs(reg['face45_50'] - 0.0349) < 1e-6,
          json.dumps({'100A': reg['face45'], '50A': reg['face45_50']}))
    check('G. 회귀 — 45° 오프셋 500 (빗변 707.1 · 절단 580.1 · 엘보 63.5)',
          abs(reg['off']['hyp'] - 0.7071) < 0.001 and abs(reg['off']['cut'] - 0.5801) < 0.002
          and abs(reg['off']['B'] - 0.0635) < 0.0001, json.dumps(reg['off']))
    # 2m → 45° 1m → 2m : 중심선 5,000mm, 45° 엘보 4면(63.5×4)이 직관에서 빠진다
    sum_cut = sum(c['cut'] for c in reg['cuts'])
    sum_ctr = sum(c['center'] for c in reg['cuts'])
    check('G. 회귀 — 절단 3구간 합 + 45° 엘보값(63.5×4) = 중심선 5,000mm',
          len(reg['cuts']) == 3 and abs(sum_cut + 0.0635 * 4 * 1000 - 5000) < 2
          and abs(sum_ctr - 5000) < 2,
          json.dumps({'cut': round(sum_cut), 'center': round(sum_ctr), 'rows': reg['cuts']}, ensure_ascii=False))

    # 미리보기 ② — 연속 지그재그(45°·90°·90°·45°)와 45°→수평 꺾임을 한 화면에
    page.evaluate('''() => {
      const a = window.__app;
      a.closeModal && a.closeModal();
      a.clearAll({ silent: true });
      a.setFitAuto(true, true);
      a.setCmdBore('50A', true);
      a.setDirFrame('plan', true);
      a.setCmdCursor({ x: 0, y: 1.5, z: 0 }, true);
      a.setDiag45(false, true);
      a.execOps([{ op: 'seg', world: true, axis: 'x', sign: 1, meters: 2.2 }], { source: 'cmd' });
      a.setDiagMode('down');
      a.execOps([{ op: 'diag', world: true, axis: 'x', sign: 1, vert: -1, angle: 45, meters: 0.8 }], { source: 'cmd' });
      a.setDiagMode('up');
      a.execOps([{ op: 'diag', world: true, axis: 'x', sign: 1, vert: 1, angle: 45, meters: 0.8 }], { source: 'cmd' });
      a.setDiagMode('down');
      a.execOps([{ op: 'diag', world: true, axis: 'x', sign: 1, vert: -1, angle: 45, meters: 0.8 }], { source: 'cmd' });
      a.setDiag45(false, true);
      a.execOps([{ op: 'seg', world: true, axis: 'x', sign: 1, meters: 1.6 }], { source: 'cmd' });
      a.rebuild();
      a.setDims(true);
      a.clearSelection();
      a.setDrawerOpen(false);
      a.camAnim = null;
      a.controls.minDistance = 0.15;
      const pts = [];
      a.state.pipes.forEach((p) => p.points.forEach((q) => pts.push(q)));
      const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y);
      const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
      const cy = (Math.min(...ys) + Math.max(...ys)) / 2;
      a.camera.position.set(cx - 0.9, cy + 1.0, 3.5);
      a.controls.target.set(cx + 0.35, cy - 0.02, 0);
      a.controls.update();
    }''')
    page.wait_for_timeout(900)
    page.screenshot(path=os.path.join(ROOT, 'preview-v86-45elbow.png'),
                    clip={'x': 316, 'y': 0, 'width': 1124, 'height': 900})
    page.close()


def main():
    live = '--live' in sys.argv
    srv = None
    if not live:
        srv = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            errs = []
            run_help(b, errs)
            run_geometry(b, errs)
            check('H. 콘솔 오류 0건 (데스크톱)', not errs, '; '.join(errs[:3]))
            b.close()
    finally:
        if srv:
            srv.shutdown()

    ok = sum(1 for _, passed, _ in results if passed)
    print(f'\n{ok}/{len(results)} PASS')
    fails = [n for n, passed, _ in results if not passed]
    if fails:
        print('FAIL: ' + ' · '.join(fails))
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
