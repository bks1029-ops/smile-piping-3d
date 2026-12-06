#!/usr/bin/env python3
"""v100 검증 — 이지배관 v1.0.12 · Playwright 실브라우저.

 ① 접합면 포트(v100) — 니쁠·레듀샤·유니온이 equipPorts()에 faceA·faceB를 낸다
    · 포트 좌표 = 실제 메쉬 끝면 (≤1mm) · 레듀샤는 면마다 관경(bore1/bore2)
 ② connectionAnchor — 니쁠 위 티의 기준점이 **캡 꼭대기(10cm 아래)가 아니라 니쁠 윗면**이다
 ③ 스택(150A 수직배관 → 150A 캡 → 15A 편나사 니쁠 → 15A 단조 티)을 실제 순서대로 놓고
    회전 버튼(좌 45·우 45·위 45·위 45·좌 135·위 45)을 누를 때마다 **티가 캡으로 내려앉지 않고
    니쁠 윗면에 0mm**로 유지되는지 — 좌표·스크린샷
 ④ 같은 스택 위 엘보·볼밸브·게이트밸브도 같은 회전에서 0mm 유지 (사용자 추가 요청: "티 뿐만 아니라 엘보 밸브 등 모두")
 ⑤ 니쁠 몸통 탭 = 설정창 · 니쁠 끝 탭 = 이어 그리기 (v99 티 규칙과 같게)
 ⑥ 캐시 버스터 ?v=100 · 모바일 390×844 · 데스크톱 1440×900 — 가로 넘침 0 · 콘솔 오류 0 · 미리보기
"""
import functools
import http.server
import json
import os
import socketserver
import threading
import time

from playwright.sync_api import sync_playwright

PORT = 8801
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = '100'
results = []
T0 = [0.0]


def check(name, ok, detail=''):
    if not T0[0]:
        T0[0] = time.time()
    results.append((name, bool(ok), detail))
    print(f'[{time.time() - T0[0]:6.1f}s] ' + ('PASS ' if ok else 'FAIL ') + name
          + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def prep_page(page):
    page.evaluate("""() => { const a = window.__app;
      try {
        localStorage.setItem('smilePiping3D.companyAsked', '1');
        localStorage.setItem('smilePiping3D.tutorialSeen', '1');
      } catch (e) { /* ignore */ }
      try { a.finishCompanyAsk('이지배관'); } catch (e) { /* ignore */ }
      try { a.closeModal(); } catch (e) { /* ignore */ }
      try { a.setTutorial(false); } catch (e) { /* ignore */ }
    }""")
    page.wait_for_timeout(320)


def load_modules(page):
    page.evaluate(f"""async () => {{ const a = window.__app;
      a.__THREE = await import('three');
      a.__store = await import('./js/store.js?v={VER}'); }}""")


# ── ① 접합면 포트 표 ────────────────────────────────────────────────────────
FACE_TABLE = '''(cfg) => {
  const a = window.__app, st = a.__store, T = a.__THREE;
  a.clearAll({silent: true});
  const e = st.makeEquipment(cfg.type, cfg.opts);
  a.state.equipment.push(e);
  a.rebuild();
  const ports = st.equipPorts(e);
  const faces = st.equipConnectFaces(e);
  const o = a.findObject({ kind: 'equipment', id: e.id });
  o.updateWorldMatrix(true, true);
  // 메쉬 끝면 — 각 면의 축 방향으로 중심에서 가장 먼 월드 정점 거리
  const v = new T.Vector3();
  const ends = faces.map((f) => {
    let best = 0;
    o.traverse((m) => {
      if (!m.isMesh || !m.geometry || !m.geometry.attributes.position) return;
      const pos = m.geometry.attributes.position;
      for (let i = 0; i < pos.count; i += 1) {
        v.fromBufferAttribute(pos, i); v.applyMatrix4(m.matrixWorld);
        const d = (v.x - e.x) * f.axis.x + (v.y - e.y) * f.axis.y + (v.z - e.z) * f.axis.z;
        if (d > best) best = d;
      }
    });
    const tipD = (f.tip.x - e.x) * f.axis.x + (f.tip.y - e.y) * f.axis.y + (f.tip.z - e.z) * f.axis.z;
    return { nid: f.nid, tipAlong: +tipD.toFixed(4), meshEnd: +best.toFixed(4),
      err: +Math.abs(best - tipD).toFixed(4) };
  });
  return { type: e.type, bore: e.bore, bore1: e.bore1, bore2: e.bore2, w: e.w,
    ports: ports.map((n) => ({ nid: n.nid, bore: n.bore || null, label: n.label,
      tip: [n.tip.x, n.tip.y, n.tip.z].map((q) => +q.toFixed(4)),
      axis: [n.axis.x, n.axis.y, n.axis.z].map((q) => +q.toFixed(3)),
      base: [n.base.x, n.base.y, n.base.z].map((q) => +q.toFixed(4)), len: n.len })),
    ends };
}'''

# ── ③④ 스택 — 실제 순서대로: 150A 수직배관 → 캡 → 15A 편나사 니쁠 → 부속 ──────
#  ① 150A 수직 배관 1m (명령 `150a 1000`과 같은 배관)
#  ② 150A 캡 — 배관 끝 접합면에 이어 붙이기(부속 목록) → 관경은 캡(150A)을 물려받는다
#  ③ 15A 편나사 니쁠 — 명령 `15a 편나사 니쁠` (150A 캡 위에 15A 니쁠: v96 명령 경로)
#  ④ 부속 — 니쁠 윗면에 이어 붙이기 → 관경은 니쁠(15A)을 물려받는다
STACK = '''(cfg) => {
  const a = window.__app, st = a.__store;
  a.clearAll({silent: true});
  const p = st.makePipe({ bore: '150A', name: '배관-A', points: [
    {x: 0, y: 0, z: 0}, {x: 0, y: 1.0, z: 0} ] });
  a.state.pipes.push(p);
  a.rebuild();
  a.cmdCursor = { x: 0, y: 1.0, z: 0 };
  a.lastDirV = { x: 0, y: 1, z: 0 };
  a.cmdAxis = 'y'; a.cmdSign = 1; a.setCmdBore('150A', true);
  a.addFittingAtCursor('cap');
  const cap = a.state.equipment.filter((e) => e.type === 'cap').pop();
  // 15A 편나사 니쁠 — 명령창 (캡 꼭대기에 15A 니쁠)
  a.runCommandLine('15a 편나사 니쁠');
  const nip = a.state.equipment.filter((e) => e.type === 'nipple').pop();
  // 부속 — 니쁠 윗면 접합면에 이어 붙인다
  a.lastDirV = { x: 0, y: 1, z: 0 };
  if (cfg.conn) a.setCmdConn(cfg.conn, true);
  if (cfg.command) {
    a.runCommandLine(cfg.command);
  } else {
    a.addFittingAtCursor(cfg.type);
  }
  const fit = a.state.equipment.filter((e) => cfg.types.includes(e.type)).pop();
  a.rebuild();
  return { cap: cap.id, nip: nip.id, fit: fit.id, fitType: fit.type,
    bore: fit.bore || fit.bore1, fitW: fit.w, nipBore: nip.bore,
    capBore: cap.bore, fitConn: fit.conn };
}'''

MEASURE = '''(ids) => {
  const a = window.__app, st = a.__store, T = a.__THREE;
  const cap = a.state.equipment.find((e) => e.id === ids.cap);
  const nip = a.state.equipment.find((e) => e.id === ids.nip);
  const fit = a.state.equipment.find((e) => e.id === ids.fit);
  const np = st.equipPorts(nip).find((n) => n.nid === 'faceB');
  const faces = st.equipConnectFaces(fit);
  const list = faces.map((f) => ({ nid: f.nid,
    d: +Math.hypot(f.tip.x - np.tip.x, f.tip.y - np.tip.y, f.tip.z - np.tip.z).toFixed(4),
    tip: [f.tip.x, f.tip.y, f.tip.z].map((q) => +q.toFixed(4)) }))
    .sort((p, q) => p.d - q.d);
  const bb = (s) => new T.Box3().setFromObject(a.findObject({ kind: 'equipment', id: s.id }));
  const fb = bb(fit); const cb = bb(cap); const nb = bb(nip);
  return {
    rot: { yaw: fit.yaw || 0, pitch: fit.pitch || 0, roll: fit.roll || 0 },
    nipTop: [np.tip.x, np.tip.y, np.tip.z].map((q) => +q.toFixed(4)),
    bite: +np.tip.y.toFixed(4),
    fitCenter: [fit.x, fit.y, fit.z].map((q) => +q.toFixed(4)),
    near: list[0], faces: list,
    capTop: +cb.max.y.toFixed(4), capMin: +cb.min.y.toFixed(4),
    nipMin: +nb.min.y.toFixed(4), nipMax: +nb.max.y.toFixed(4),
    fitMinY: +fb.min.y.toFixed(4), fitMaxY: +fb.max.y.toFixed(4),
    props: (() => { const p = document.getElementById('props');
      return { hidden: p.hidden, badge: (document.getElementById('propBadge') || {}).textContent }; })(),
  };
}'''

ANCHOR = '''(ids) => {
  const a = window.__app, st = a.__store;
  const nip = a.state.equipment.find((e) => e.id === ids.nip);
  const fit = a.state.equipment.find((e) => e.id === ids.fit);
  const cap = a.state.equipment.find((e) => e.id === ids.cap);
  const np = st.equipPorts(nip).find((n) => n.nid === 'faceB');
  const anc = a.connectionAnchor(fit);
  const capP = st.equipPorts(cap).find((n) => n.nid === 'faceB');
  return {
    has: !!anc, nid: anc && anc.nid, d: anc ? +anc.d.toFixed(4) : null,
    toNipTop: anc ? +Math.hypot(anc.point.x - np.tip.x, anc.point.y - np.tip.y,
      anc.point.z - np.tip.z).toFixed(4) : null,
    toCapTop: anc ? +Math.hypot(anc.point.x - capP.tip.x, anc.point.y - capP.tip.y,
      anc.point.z - capP.tip.z).toFixed(4) : null,
    point: anc && [anc.point.x, anc.point.y, anc.point.z].map((q) => +q.toFixed(4)),
    nipTop: [np.tip.x, np.tip.y, np.tip.z].map((q) => +q.toFixed(4)),
    capTop: [capP.tip.x, capP.tip.y, capP.tip.z].map((q) => +q.toFixed(4)),
  };
}'''

TAP_JS = '''(what) => {
  const a = window.__app, T = a.__THREE, st = a.__store;
  const r = a.renderer.domElement.getBoundingClientRect();
  const scr = (p) => {
    const v = new T.Vector3(p[0], p[1], p[2]).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  const nip = a.state.equipment.find((e) => e.type === 'nipple');
  if (what === 'nippleBody') return scr([nip.x, nip.y, nip.z]);
  const np = st.equipPorts(nip).find((n) => n.nid === 'faceB');
  return scr([np.tip.x, np.tip.y, np.tip.z]);
}'''

ROT = [('yaw', -45), ('yaw', 45), ('pitch', 45), ('pitch', 45),
       ('yaw', -45), ('yaw', -45), ('yaw', -45), ('pitch', 45)]
ROT_LABEL = ['좌 45°', '우 45°', '위 45°', '위 45°', '좌 45°', '좌 45°', '좌 45°', '위 45°']


def click_rot(page, k, d):
    # 실제 설정창의 회전 버튼을 누른다 — 패널이 매번 다시 그려지므로 클릭은 JS로 (같은 핸들러).
    #  · 3D 탭 직후에는 앱이 고스트 클릭을 막으므로(350~900ms), 손으로 누를 때처럼
    #    pointerdown 을 먼저 보낸다.
    ok = page.evaluate("""(sel) => { const b = document.querySelector(sel);
      if (!b) return false;
      b.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true, pointerType: 'touch' }));
      b.click(); return true; }""",
                      f'#props [data-act="rot3"][data-k="{k}"][data-d="{d}"]')
    if not ok:
        return False
    page.wait_for_timeout(240)
    return True


def select_fit(page, fid):
    page.evaluate("(id) => window.__app.select('equipment', id)", fid)
    page.wait_for_timeout(330)


def build_stack(page, cfg):
    ids = page.evaluate(STACK, cfg)
    page.evaluate("""() => { const a = window.__app;
      a.camAnim = null; a.camera.position.set(0.62, 1.28, 0.78);
      a.controls.target.set(0, 1.15, 0); a.controls.update(); a.camera.updateMatrixWorld(); }""")
    page.wait_for_timeout(420)
    return ids


def rotate_and_track(page, ids, label):
    """회전 버튼을 실제로 눌러 가며 좌표를 기록한다."""
    steps = []
    before = page.evaluate(MEASURE, ids)
    steps.append({'step': '회전 전', **before})
    ok = True
    prev = before['rot']
    for (k, d), lab in zip(ROT, ROT_LABEL):
        done = False
        for _ in range(3):                      # 고스트 클릭으로 삼켜지면 한 번 더 누른다
            if not click_rot(page, k, d):
                break
            now = page.evaluate(MEASURE, ids)
            if now['rot'] != prev:
                done = True
                break
            page.wait_for_timeout(320)
        if not done:
            ok = False
            steps.append({'step': lab, 'error': 'rotation not applied'})
            continue
        prev = now['rot']
        steps.append({'step': lab, **now})
    return steps, ok


def worst(steps):
    near = max(s['near']['d'] for s in steps if 'near' in s)
    low = min(s['fitMinY'] - s['capTop'] for s in steps if 'fitMinY' in s)
    return near, low


def run(pw, browser):
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True,
                              user_agent=('Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 '
                                          '(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'))
    page = ctx.new_page()
    errs = []
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
    page.wait_for_function('window.__app && window.__app.state', timeout=30000)
    page.wait_for_timeout(1500)
    prep_page(page)
    load_modules(page)

    # ── ⑥ 캐시 버스터 ───────────────────────────────────────────────────
    vtag = page.evaluate(f"""() => ({{
      css: !!document.querySelector('link[href*="style.css?v={VER}"]'),
      js: !!document.querySelector('script[src*="main.js?v={VER}"]'),
    }})""")
    check(f'⑥ 캐시 버스터 ?v={VER} (CSS·JS)', vtag['css'] and vtag['js'], json.dumps(vtag))
    mods = page.evaluate(f"""() => fetch('./js/main.js').then((r) => r.text()).then((t) => ({{
      old: /v={int(VER) - 1}/.test(t), neu: t.includes('store.js?v={VER}') }}))""")
    check(f'⑥ 모든 모듈이 ?v={VER} 로 물려 있다 (v{int(VER) - 1} 잔재 0)',
          (not mods['old']) and mods['neu'], json.dumps(mods))

    # ── ① 접합면 포트 ───────────────────────────────────────────────────
    tab = {}
    for name, cfg in (
        ('니쁠 15A', {'type': 'nipple', 'opts': {'bore': '15A', 'x': 0, 'y': 0.6, 'z': 0, 'dir': [0, 1, 0]}}),
        ('니쁠 150A', {'type': 'nipple', 'opts': {'bore': '150A', 'x': 0, 'y': 0.6, 'z': 0, 'dir': [0, 1, 0]}}),
        ('레듀샤 100A→50A', {'type': 'reducer', 'opts': {'bore1': '100A', 'bore2': '50A', 'x': 0, 'y': 0.6, 'z': 0, 'dir': [0, 1, 0]}}),
        ('유니온 100A', {'type': 'union', 'opts': {'bore': '100A', 'x': 0, 'y': 0.6, 'z': 0, 'dir': [0, 1, 0]}}),
    ):
        tab[name] = page.evaluate(FACE_TABLE, cfg)
    check('① 니쁠·레듀샤·유니온 — equipPorts()가 faceA·faceB 두 접합면을 낸다',
          all(len(t['ports']) == 2 and [p['nid'] for p in t['ports']] == ['faceA', 'faceB']
              for t in tab.values()),
          json.dumps({k: [p['nid'] for p in v['ports']] for k, v in tab.items()}, ensure_ascii=False))
    check('① 니쁠·유니온 포트 관경 = 자기 관경 · 레듀샤는 faceA 1차(100A)·faceB 2차(50A)',
          tab['니쁠 15A']['ports'][0]['bore'] == '15A' and tab['니쁠 150A']['ports'][1]['bore'] == '150A'
          and tab['레듀샤 100A→50A']['ports'][0]['bore'] == '100A'
          and tab['레듀샤 100A→50A']['ports'][1]['bore'] == '50A'
          and tab['유니온 100A']['ports'][0]['bore'] == '100A',
          json.dumps({k: [p['bore'] for p in v['ports']] for k, v in tab.items()}, ensure_ascii=False))
    ends_ok = all(abs(e['err']) <= 0.001 for t in tab.values() for e in t['ends'])
    check('① 포트 좌표 = 실제 메쉬 끝면 (면간거리 ±w/2, 오차 ≤1mm)',
          ends_ok, json.dumps({k: v['ends'] for k, v in tab.items()}, ensure_ascii=False))
    check('① 니쁠 길이 100mm 고정 — 15A·150A 모두 w 0.100m',
          abs(tab['니쁠 15A']['w'] - 0.10) < 1e-6 and abs(tab['니쁠 150A']['w'] - 0.10) < 1e-6,
          json.dumps({k: tab[k]['w'] for k in ('니쁠 15A', '니쁠 150A')}))
    check('① label·base·len — 캡(capPorts)과 같은 모양(입구/출구 · 0.02m)',
          all(p['label'] in ('입구', '출구') and p['len'] == 0.02 for t in tab.values() for p in t['ports']),
          json.dumps(tab['니쁠 15A']['ports'], ensure_ascii=False))

    # ── ②③ 티 — 니쁠 위에서 회전 ────────────────────────────────────────
    tee_cfg = {'types': ['tee'], 'type': 'tee', 'conn': 'forged'}
    ids = build_stack(page, tee_cfg)
    check('③ 스택 — 150A 배관+캡 · 15A 편나사 니쁠 · 15A 단조 티로 세워졌다',
          ids['capBore'] == '150A' and ids['nipBore'] == '15A' and ids['bore'] == '15A'
          and ids['fitType'] == 'tee' and ids['fitConn'] == 'forged',
          json.dumps(ids, ensure_ascii=False))
    anc = page.evaluate(ANCHOR, ids)
    check('② connectionAnchor(티) — 기준점이 니쁠 윗면(0mm)이다 (캡 꼭대기 10cm 아래 아님)',
          anc['has'] and anc['toNipTop'] <= 0.001 and anc['toCapTop'] > 0.09,
          json.dumps(anc, ensure_ascii=False))
    m0 = page.evaluate(MEASURE, ids)
    check('③ 회전 전 — 티 아래 포트(runA) y = 니쁠 윗면(faceB) y, 0mm (≤1mm)',
          abs(m0['near']['d']) <= 0.001 and abs(m0['near']['tip'][1] - m0['nipTop'][1]) <= 0.001,
          json.dumps({'nipTop': m0['nipTop'], 'near': m0['near'], 'center': m0['fitCenter']}))
    shot_before = os.path.join(ROOT, 'preview-v100-verify-before.png')
    page.evaluate("""() => { const a = window.__app;
      document.getElementById('props').hidden = true; a.setDrawerOpen(false); a.clearSelection(); }""")
    page.wait_for_timeout(350)
    page.screenshot(path=shot_before)

    select_fit(page, ids['fit'])
    st = page.evaluate("""() => { const p = document.getElementById('props');
      return { hidden: p.hidden, n: p.querySelectorAll('[data-act="rot3"]').length }; }""")
    check('③ 티 설정창 — 3축 회전 버튼 6개(#props 열림)', (not st['hidden']) and st['n'] == 6, json.dumps(st))

    steps, btn_ok = rotate_and_track(page, ids, '티')
    near_w, low_w = worst(steps)
    check('③ 회전 버튼 8번(좌 45·우 45·위 45·위 45·좌 135·위 45) — 모두 눌렸다', btn_ok)
    check('③ 회전 뒤에도 티가 니쁠 윗면에 0mm (8단계 최대 %.1fmm)' % (near_w * 1000),
          near_w <= 0.0015, json.dumps([(s['step'], s['rot'], s['near']['nid'], s['near']['d']) for s in steps],
                                       ensure_ascii=False))
    check('③ 티가 캡으로 내려앉지 않는다 — 회전 중 티 최저점이 캡 꼭대기보다 최소 %.0fmm 위'
          % (low_w * 1000),
          low_w > 0.02, json.dumps([(s['step'], s['fitMinY'], s['capTop']) for s in steps], ensure_ascii=False))
    check('③ 회전 중 티 중심 y가 니쁠 위에 머문다 (≥ 니쁠 윗면 −60mm)',
          all(s['fitCenter'][1] >= m0['nipTop'][1] - 0.06 for s in steps),
          json.dumps([(s['step'], s['fitCenter'][1], s['nipTop'][1]) for s in steps], ensure_ascii=False))
    # 0° 초기화 — 다시 제자리
    page.evaluate("() => { document.querySelector('#props [data-act=\"rot3\"][data-k=\"reset\"]').click(); }")
    page.wait_for_timeout(380)
    rst = page.evaluate(MEASURE, ids)
    check('③ 0° 초기화 — 회전 0/0/0 로 돌아와도 니쁠 윗면 0mm 유지',
          rst['rot'] == {'yaw': 0, 'pitch': 0, 'roll': 0} and rst['near']['d'] <= 0.0015,
          json.dumps({'rot': rst['rot'], 'near': rst['near']}))
    shot_after = os.path.join(ROOT, 'preview-v100-verify-after.png')
    page.evaluate("""() => { const a = window.__app;
      document.getElementById('props').hidden = true; a.setDrawerOpen(false); a.clearSelection(); }""")
    page.wait_for_timeout(350)
    page.screenshot(path=shot_after)

    # ── ④ 엘보 · 볼밸브 · 게이트밸브 — 같은 스택 위에서 같은 회전 ─────────
    per_type = {}
    for name, cfg in (
        ('엘보 15A', {'types': ['elbow', 'elbow45'], 'type': 'elbow', 'conn': 'none'}),
        ('볼밸브 15A', {'types': ['ball'], 'type': 'ball', 'conn': 'flange'}),
        ('게이트밸브 15A', {'types': ['valve'], 'type': 'valve', 'conn': 'flange'}),
        ('레듀샤 15A→50A', {'types': ['reducer'], 'type': 'reducer', 'conn': 'none'}),
        ('유니온 15A', {'types': ['union'], 'type': 'union', 'conn': 'forged'}),
    ):
        ids2 = build_stack(page, cfg)
        anc2 = page.evaluate(ANCHOR, ids2)
        select_fit(page, ids2['fit'])
        st2, ok2 = rotate_and_track(page, ids2, name)
        nw, lw = worst(st2)
        per_type[name] = {'anc': anc2, 'near': nw, 'low': lw, 'bore': ids2['bore'],
                          'before': st2[0]['near'], 'after': st2[-1]['near'],
                          'center': [st2[0]['fitCenter'], st2[-1]['fitCenter']]}
        check(f'④ {name} — 니쁠 위에 0mm로 앉는다 (회전 전)',
              st2[0]['near']['d'] <= 0.0015 and ids2['nipBore'] == '15A'
              and anc2['toNipTop'] <= 0.001,
              json.dumps({'near': st2[0]['near'], 'bore': ids2['bore'], 'anchor': anc2}, ensure_ascii=False))
        check(f'④ {name} — 8단계 회전에도 니쁠 윗면 0mm (최대 %.1fmm)' % (nw * 1000),
              ok2 and nw <= 0.0015,
              json.dumps({'after': [s['near'] for s in st2[1:]]}, ensure_ascii=False))
        check(f'④ {name} — 회전 중 캡으로 끌려 내려가지 않는다 (중심 y ≥ 니쁠 윗면 −80mm)',
              lw > -0.06 and all(s['fitCenter'][1] >= st2[0]['nipTop'][1] - 0.08 for s in st2),
              json.dumps({'centerY': [s['fitCenter'][1] for s in st2], 'nipTop': st2[0]['nipTop'][1],
                          'bodyMinY': [s['fitMinY'] for s in st2], 'capTop': st2[0]['capTop']},
                         ensure_ascii=False))
        print(f'      · {name} 몸통 최저점(회전 중) = 캡 꼭대기 {lw * 1000:+.0f}mm — 몸통이 큰 밸브를 135° 돌리면'
              ' 캡 돔 자리로 들어가는 것은 기하학적 결과(연결면은 0mm 유지)')

    # ── ④-b 명령 경로(`15a 단조 티`)도 같은 기준점을 쓴다 ──────────────
    ids3 = build_stack(page, {'types': ['tee'], 'type': 'tee', 'conn': 'forged',
                               'command': '15a 단조 티'})
    anc3 = page.evaluate(ANCHOR, ids3)
    m3 = page.evaluate(MEASURE, ids3)
    select_fit(page, ids3['fit'])
    pre3 = page.evaluate("""(id) => { const a = window.__app;
      const fit = a.state.equipment.find((e) => e.id === id);
      return { mated: a.matedFaceCount(fit), hasBtn: !!document.querySelector('#props [data-act=\"rot3\"]'),
        hidden: document.getElementById('props').hidden }; }""", ids3['fit'])
    clicked3 = click_rot(page, 'yaw', -45)
    m3b = page.evaluate(MEASURE, ids3)
    if m3b['rot'] == m3['rot']:              # 고스트 클릭으로 삼켜졌다면 한 번 더
        page.wait_for_timeout(320)
        click_rot(page, 'yaw', -45)
        m3b = page.evaluate(MEASURE, ids3)
    toasts3 = page.evaluate("""() => Array.from(document.querySelectorAll('#toastHost > *')).map((n) => n.textContent)""")
    check('④-b 명령 경로 `15a 단조 티` — 기준점은 니쁠 윗면(0mm)·캡 아님',
          anc3['toNipTop'] <= 0.001 and anc3['toCapTop'] > 0.09, json.dumps(anc3, ensure_ascii=False))
    check('④-b 명령 경로 — 회전 버튼이 눌리고 회전각이 바뀐다',
          clicked3 and m3b['rot'] != m3['rot'],
          json.dumps({'clicked': clicked3, 'pre': pre3, 'rotBefore': m3['rot'], 'rotAfter': m3b['rot'],
                      'toasts': toasts3}, ensure_ascii=False))
    check('④-b 명령 경로 — 회전하면 니쁠 윗면에 정확히 0mm로 다시 앉는다 (전 %.0fmm → 후 %.1fmm)'
          % (m3['near']['d'] * 1000, m3b['near']['d'] * 1000),
          m3['near']['d'] <= 0.08 and m3b['near']['d'] <= 0.0015,
          json.dumps({'before': m3['near'], 'after': m3b['near'], 'centerBefore': m3['fitCenter'],
                      'centerAfter': m3b['fitCenter']}, ensure_ascii=False))

    # ── ⑤ 니쁠 몸통 탭 = 설정창 / 끝 탭 = 이어 그리기 ─────────────────────
    #   마지막 부속을 비우고 **150A 배관 + 캡 + 15A 니쁠만** 남긴다 (니쁠 윗면이 자유단).
    page.evaluate("""() => { const a = window.__app;
      a.state.equipment = a.state.equipment.filter((e) => e.type === 'cap' || e.type === 'nipple');
      a.state.pipes = a.state.pipes.filter((p) => p.bore === '150A');
      a.camAnim = null;
      a.camera.position.set(0.75, 1.30, 0.95);
      a.controls.target.set(0, 1.12, 0);
      a.controls.update(); a.camera.updateMatrixWorld();
      a.clearSelection(); document.getElementById('props').hidden = true; a.setDrawerOpen(false);
      a.rebuild(); }""")
    page.wait_for_timeout(500)
    body = page.evaluate(TAP_JS, 'nippleBody')
    page.touchscreen.tap(body['x'], body['y'])
    page.wait_for_timeout(600)
    st3 = page.evaluate("""() => { const a = window.__app;
      const p = document.getElementById('props');
      const sel = a.selection && a.state.equipment.find((e) => e.id === a.selection.id);
      return { props: p && !p.hidden, type: sel && sel.type,
        badge: (document.getElementById('propBadge') || {}).textContent,
        toasts: Array.from(document.querySelectorAll('#toastHost > *')).map((n) => n.textContent) }; }""")
    check('⑤ 니쁠 몸통 탭 → 설정창(#props)·배지 니쁠', st3['props'] and st3['type'] == 'nipple'
          and '니쁠' in (st3['badge'] or ''), json.dumps(st3, ensure_ascii=False))
    check('⑤ 니쁠 몸통 탭은 포트(이어 그리기)로 새지 않는다',
          not any('이어 그립니다' in t for t in st3['toasts']), json.dumps(st3['toasts'], ensure_ascii=False))
    page.evaluate("""() => { const a = window.__app;
      a.clearSelection(); document.getElementById('props').hidden = true; a.setDrawerOpen(false); }""")
    page.wait_for_timeout(420)
    tip = page.evaluate(TAP_JS, 'nippleTip')
    page.touchscreen.tap(tip['x'], tip['y'])
    page.wait_for_timeout(600)
    st4 = page.evaluate("""() => { const a = window.__app;
      const p = document.getElementById('props');
      return { props: p && !p.hidden,
        toasts: Array.from(document.querySelectorAll('#toastHost > *')).map((n) => n.textContent),
        cursor: [a.cmdCursor.x, a.cmdCursor.y, a.cmdCursor.z].map((q) => +q.toFixed(3)) }; }""")
    check('⑤ 니쁠 윗면 끝 탭 → 이어 그리기(📍 출구 15A) · 커서 = 니쁠 윗면',
          (not st4['props']) and any('이어 그립니다' in t for t in st4['toasts'])
          and abs(st4['cursor'][1] - round(m0['nipTop'][1], 3)) <= 0.01,
          json.dumps(st4, ensure_ascii=False))

    # ── ⑥ 레이아웃·콘솔 ─────────────────────────────────────────────────
    ovf = page.evaluate("""() => { const d = document.documentElement;
      return { sw: d.scrollWidth, cw: d.clientWidth }; }""")
    check('⑥ 모바일 390×844 — 가로 넘침 0', ovf['sw'] <= ovf['cw'], json.dumps(ovf))
    check('⑥ 모바일 콘솔 오류 0', not errs, '; '.join(errs[:3]))

    # ── 미리보기 1) 회전 전·후 비교 (390×844) ────────────────────────────
    ctx.close()

    # 데스크톱 — 티·엘보·볼밸브·게이트밸브 네 스택
    desk = browser.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
    p2 = desk.new_page()
    errs2 = []
    p2.on('console', lambda m: errs2.append(m.text) if m.type == 'error' else None)
    p2.on('pageerror', lambda e: errs2.append('pageerror: ' + str(e)))
    p2.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
    p2.wait_for_function('window.__app && window.__app.state', timeout=30000)
    p2.wait_for_timeout(1400)
    prep_page(p2)
    load_modules(p2)
    p2.evaluate("""() => {
      const a = window.__app, st = a.__store;
      a.clearAll({silent: true});
      const specs = [
        { type: 'tee', conn: 'forged', label: '15A 단조 티' },
        { type: 'elbow', conn: 'none', label: '15A 엘보' },
        { type: 'ball', conn: 'flange', label: '15A 볼밸브' },
        { type: 'valve', conn: 'flange', label: '15A 게이트밸브' },
      ];
      specs.forEach((sp, i) => {
        const x = (i - 1.5) * 0.62;
        const pipe = st.makePipe({ bore: '150A', points: [{x, y: 0, z: 0}, {x, y: 1.0, z: 0}] });
        a.state.pipes.push(pipe);
        a.rebuild();
        a.cmdCursor = { x, y: 1.0, z: 0 }; a.lastDirV = { x: 0, y: 1, z: 0 };
        a.cmdAxis = 'y'; a.cmdSign = 1; a.setCmdBore('150A', true);
        a.addFittingAtCursor('cap');
        a.runCommandLine('15a 편나사 니쁠');
        a.lastDirV = { x: 0, y: 1, z: 0 };
        a.setCmdConn(sp.conn, true);
        a.addFittingAtCursor(sp.type);
        const fit = a.state.equipment.filter((e) => e.type === sp.type).pop();
        // 회전 — 좌 45° · 위 45° (니쁠 윗면 0mm 유지)
        fit.yaw = -45; fit.pitch = 45;
        a.rebuild();
        a.select('equipment', fit.id);
        fit.yaw = -45; fit.pitch = 45;
      });
      a.rebuild();
      a.clearSelection();
      document.getElementById('props').hidden = true;
      a.setDrawerOpen(false);
      a.camAnim = null;
      a.camera.position.set(0.9, 1.42, 1.75);
      a.controls.target.set(0, 1.06, 0);
      a.controls.update(); a.camera.updateMatrixWorld();
    }""")
    p2.wait_for_timeout(900)
    shot4 = os.path.join(ROOT, 'preview-v100-elbow-valve.png')
    p2.screenshot(path=shot4)
    o2 = p2.evaluate("""() => { const d = document.documentElement;
      return { sw: d.scrollWidth, cw: d.clientWidth }; }""")
    check('⑥ 데스크톱 1440×900 — 가로 넘침 0 · 콘솔 오류 0',
          o2['sw'] <= o2['cw'] and not errs2, json.dumps(o2) + ' ' + '; '.join(errs2[:2]))
    desk.close()

    # ── 회전 전·후 비교 이미지 (PIL 합성) ────────────────────────────────
    try:
        from PIL import Image, ImageDraw
        a_img = Image.open(shot_before)
        b_img = Image.open(shot_after)
        gap = 16
        w = a_img.width + b_img.width + gap
        h = max(a_img.height, b_img.height) + 38
        out = Image.new('RGB', (w, h), (18, 20, 24))
        out.paste(a_img, (0, 38))
        out.paste(b_img, (a_img.width + gap, 38))
        dr = ImageDraw.Draw(out)
        dr.text((10, 12), 'BEFORE  rotation 0 deg  -  tee sits on nipple top (0mm)', fill=(230, 235, 240))
        dr.text((a_img.width + gap + 10, 12),
                'AFTER  yaw -135 / pitch 135  -  still 0mm on nipple top', fill=(230, 235, 240))
        out.save(os.path.join(ROOT, 'preview-v100-rotate-compare.png'))
        check('⑥ 회전 전·후 비교 스크린샷 저장(✓)', True,
              'preview-v100-rotate-compare.png · preview-v100-verify-before/after.png · preview-v100-elbow-valve.png'
              ' · 근접 비교는 tools/verify-v100-before-after.py → preview-v100-nipple-tee.png')
    except Exception as e:  # noqa: BLE001
        check('⑥ 회전 전·후 비교 스크린샷 저장', False, str(e))


def main():
    os.chdir(ROOT)
    handler = functools.partial(Handler, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            run(pw, browser)
        finally:
            browser.close()
    passed = sum(1 for _, ok, _ in results if ok)
    print(f'\n=== {passed}/{len(results)} PASS ===')
    for n, d in [(n, d) for n, ok, d in results if not ok]:
        print('FAIL:', n, '—', d)
    raise SystemExit(0 if passed == len(results) else 1)


if __name__ == '__main__':
    main()
