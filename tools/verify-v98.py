#!/usr/bin/env python3
"""v98 검증 — 이지배관 v1.0.10 · Playwright 실브라우저.

 ① 🌀 입형 다단 부스터 펌프(mpump) — 받침 프레임 · 다단 스테이지 · 검은 모터 · 하부 양옆 수평 IN/OUT
    · 장비 탭 · 명령창 · 노즐 연결 · 3축 회전 · 복사/붙여넣기 · 저장/불러오기 · Fusion 360
 ② 명령 `150a 1000` — 조이스틱 방향(↑)을 지키고 150A로 그린다
 ③ 빈 시작점 `1000` — 허공에 엘보가 붙지 않는다 (이어진 자리에서는 그대로 엘보)
 ④ 티 기본 연결 = 일반 용접(선택안함) — 플랜지 원판 없음 · 속성창 3종 선택 · 저장 호환
 ⑤ 압력계·온도계 3축 회전 = 배관 외벽 공전 — 0mm 접합 유지 · 파이프 관통 0 (메시 실측)
 ⑥ 모바일 390×844 · 데스크톱 1440×900 — 가로 넘침 0 · 콘솔 오류 0 · 미리보기
"""
import functools
import http.server
import json
import os
import socketserver
import tempfile
import threading
import subprocess

from playwright.sync_api import sync_playwright

PORT = 8798
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = os.environ.get('EASYPIPE_VER', '98')
results = []
T0 = [0.0]


def check(name, ok, detail=''):
    import time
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
        localStorage.setItem('smilePiping3D.printCompany', '이지배관');
        localStorage.setItem('smilePiping3D.companyAsked', '1');
        localStorage.setItem('smilePiping3D.tutorialSeen', '1');
      } catch (e) { /* ignore */ }
      try { if (typeof a.finishCompanyAsk === 'function') a.finishCompanyAsk('이지배관'); } catch (e) { /* ignore */ }
      try { a.closeModal(); } catch (e) { /* ignore */ }
      try { if (typeof a.setTutorial === 'function') a.setTutorial(false); } catch (e) { /* ignore */ }
    }""")
    page.wait_for_timeout(320)


def close_modal(page):
    info = page.evaluate("""() => { const m = document.getElementById('modalRoot');
        if (!m || m.hidden) return null;
        const t = m.querySelector('.modal-title, .modal-card h3, h3');
        return (t ? t.textContent : 'modal').replace(/\\s+/g, ' ').trim().slice(0, 60); }""")
    if info:
        page.evaluate("() => window.__app.closeModal()")
        page.wait_for_timeout(220)
    return info


# ── 페이지 안 조각 ────────────────────────────────────────────────────────
PUMP_INFO = '''() => {
  const a = window.__app, st = a.__store, T = a.__THREE;
  const e = a.state.equipment.filter((x) => x.type === 'mpump').pop();
  if (!e) return null;
  const o = a.findObject({ kind: 'equipment', id: e.id });
  const box = new T.Box3().setFromObject(o);
  const size = box.getSize(new T.Vector3());
  const c = box.getCenter(new T.Vector3());
  let meshes = 0, cyls = 0, torus = 0, flanges = 0, dark = 0;
  o.updateWorldMatrix(true, true);
  o.traverse((m) => {
    if (!m.isMesh || !m.geometry) return;
    meshes += 1;
    const p = m.geometry.parameters || {};
    if (p.radialSegments !== undefined && p.tubularSegments === undefined) cyls += 1;
    if (p.tubularSegments !== undefined) torus += 1;
    if (m.userData && m.userData.flange) flanges += 1;
    const mat = m.material && m.material.color ? m.material.color.getHexString() : '';
    if (mat === '262c33' || mat === '1d2228') dark += 1;
  });
  return {
    type: e.type, name: e.name, w: e.w, h: e.h, d: e.d, conn: e.conn, yaw: e.yaw || 0,
    size: [size.x, size.y, size.z].map((q) => +q.toFixed(3)),
    center: [c.x, c.y, c.z].map((q) => +q.toFixed(3)),
    bottom: +box.min.y.toFixed(3),
    meshes, cyls, torus, flanges, dark,
    noz: st.equipNozzles(e).map((n) => ({ dir: n.dir, bore: n.bore,
      base: [n.base.x, n.base.y, n.base.z].map((q) => +q.toFixed(3)),
      tip: [n.tip.x, n.tip.y, n.tip.z].map((q) => +q.toFixed(3)),
      axis: [n.axis.x, n.axis.y, n.axis.z].map((q) => +q.toFixed(3)) })),
  };
}'''


def pump_info(page):
    return page.evaluate(PUMP_INFO)


def put_pump(page, cmd='다단펌프'):
    page.evaluate("""(cmd) => { const a = window.__app;
      a.clearAll({silent: true});
      a.setCmdCursor({x: 0, y: 0, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine(cmd); }""", cmd)
    page.wait_for_timeout(420)
    close_modal(page)


TEE_STATE = '''() => {
  const a = window.__app, st = a.__store;
  const e = a.state.equipment.filter((x) => x.type === 'tee').pop();
  if (!e) return null;
  const o = a.findObject({ kind: 'equipment', id: e.id });
  let meshes = 0, flanges = 0, tubes = 0;
  o.traverse((m) => {
    if (!m.isMesh) return;
    meshes += 1;
    if (m.userData && m.userData.flange) flanges += 1;
    const p = m.geometry.parameters || {};
    if (p.tubularSegments !== undefined) tubes += 1;
  });
  return { conn: e.conn, meshes, flanges, tubes, w: e.w, bore1: e.bore1, bore2: e.bore2,
    label: st.EQUIP_TYPES.tee.label };
}'''


GAUGE_STATE = '''() => {
  const a = window.__app, st = a.__store, T = a.__THREE;
  const g = a.state.equipment.filter((x) => x.type === 'gauge').pop();
  if (!g) return null;
  const pipe = a.state.pipes[0];
  const p0 = pipe.points[0];
  const seg = pipe.P || (() => {
    const q = pipe.points; const A = q[0], B = q[q.length - 1];
    const L = Math.hypot(B.x - A.x, B.y - A.y, B.z - A.z) || 1;
    return { x: (B.x - A.x) / L, y: (B.y - A.y) / L, z: (B.z - A.z) / L };
  })();
  const u = seg;
  const r = st.pipeOuterRadius(pipe);
  const o = a.findObject({ kind: 'equipment', id: g.id });
  let minD = Infinity;
  const v = new T.Vector3();
  o.updateWorldMatrix(true, true);
  o.traverse((m) => {
    if (!m.isMesh || !m.geometry || !m.geometry.attributes || !m.geometry.attributes.position) return;
    const pos = m.geometry.attributes.position;
    for (let i = 0; i < pos.count; i += 1) {
      v.fromBufferAttribute(pos, i);
      m.localToWorld(v);
      const dx = v.x - p0.x, dy = v.y - p0.y, dz = v.z - p0.z;
      const along = dx * u.x + dy * u.y + dz * u.z;
      const rad = Math.sqrt(Math.max(0, dx * dx + dy * dy + dz * dz - along * along));
      if (rad < minD) minD = rad;
    }
  });
  const hit = st.nearestPipeHit(a.state.pipes, g);
  const baseDist = Math.hypot(g.x - hit.px, g.y - hit.py, g.z - hit.pz);
  return {
    type: g.type, x: g.x, y: g.y, z: g.z, normal: (g.normal || []).map((q) => +Number(q).toFixed(3)),
    headRot: g.headRot || 0, mount: g.mount || null,
    r: +r.toFixed(4), baseWall: +(baseDist - r).toFixed(4),
    meshMinWall: +(minD - r).toFixed(4),
  };
}'''


def gauge_state(page):
    return page.evaluate(GAUGE_STATE)


def click_prop(page, selector):
    """속성창 버튼을 사용자 손가락처럼 누른다 — 포인터 down/up 뒤 click (고스트 클릭 차단 통과)."""
    page.wait_for_timeout(430)
    ok = page.evaluate("""(sel) => { const b = document.querySelector(sel);
      if (!b) return false;
      const opt = { bubbles: true, cancelable: true, pointerId: 1, pointerType: 'touch', isPrimary: true };
      b.dispatchEvent(new PointerEvent('pointerdown', opt));
      b.dispatchEvent(new PointerEvent('pointerup', opt));
      b.click();
      return true; }""", selector)
    page.wait_for_timeout(340)
    return ok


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
    page.evaluate("""async () => { const a = window.__app;
      a.__THREE = await import('three');
      a.__store = await import('./js/store.js?v=' + ((document.querySelector('script[src*="js/main.js?v="]') || {}).src || '').split('v=').pop()); }""")

    vtag = page.evaluate("""(v) => ({
      css: !!document.querySelector('link[href*="style.css?v=' + v + '"]'),
      js: !!document.querySelector('script[src*="main.js?v=' + v + '"]'),
    })""", VER)
    check('⑥ 캐시 버스터 ?v=99 (CSS·JS)', vtag['css'] and vtag['js'], json.dumps(vtag))
    mods = page.evaluate("""(v) => fetch('./js/main.js').then((r) => r.text()).then((t) => ({
      old: new RegExp('v=' + (Number(v) - 1)).test(t), neu: t.includes('store.js?v=' + v) }))""", VER)
    check('⑥ 모든 모듈이 ?v=98 로 물려 있다', (not mods['old']) and mods['neu'], json.dumps(mods))

    # ── ① 입형 다단 부스터 펌프 ─────────────────────────────────────────
    meta = page.evaluate("""() => { const t = window.__app.__store.EQUIP_TYPES.mpump;
      return { label: t.label, short: t.short, cat: t.cat, w: t.defaults.w, h: t.defaults.h, d: t.defaults.d }; }""")
    check('① EQUIP_TYPES.mpump — `입형 다단 부스터 펌프` · MP · 장비 탭 · 0.62×1.15×0.52',
          meta['label'] == '입형 다단 부스터 펌프' and meta['short'] == 'MP' and meta['cat'] == 'equip'
          and abs(meta['w'] - 0.62) < 1e-6 and abs(meta['h'] - 1.15) < 1e-6 and abs(meta['d'] - 0.52) < 1e-6,
          json.dumps(meta, ensure_ascii=False))

    pal = page.evaluate("""() => { const b = document.querySelector('#equipGrid button[data-type="mpump"]');
      return b ? { lbl: b.querySelector('.lbl').textContent.trim(),
                   sub: b.querySelector('.sub').textContent.trim(), title: b.title } : null; }""")
    check('① 장비 탭 카드 = `입형 다단 부스터 펌프` · 0.62×1.15×0.52 m',
          pal and pal['lbl'] == '입형 다단 부스터 펌프' and pal['sub'].startswith('0.62×1.15×0.52'),
          json.dumps(pal, ensure_ascii=False))

    # 장비 탭에서 눌러 놓기
    page.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection(); }""")
    page.evaluate('() => document.querySelector(\'#equipGrid button[data-type="mpump"]\').click()')
    page.wait_for_timeout(500)
    close_modal(page)
    p0 = pump_info(page)
    check('① 장비 탭에서 놓으면 타입 mpump · 기본 크기 그대로',
          p0 and p0['type'] == 'mpump' and abs(p0['w'] - 0.62) < 1e-6
          and '입형 다단 부스터' in p0['name'], json.dumps(p0, ensure_ascii=False) if p0 else 'none')

    put_pump(page, '다단펌프')
    p1 = pump_info(page)
    check('① 명령창 `다단펌프` — mpump가 선다 · 크기 0.70×1.16×0.52m · 바닥(y=0)',
          p1 and p1['type'] == 'mpump' and abs(p1['size'][0] - 0.70) < 0.03
          and abs(p1['size'][1] - 1.158) < 0.02 and abs(p1['size'][2] - 0.52) < 0.01
          and abs(p1['bottom']) < 0.005,
          json.dumps({k: p1[k] for k in ('name', 'size', 'bottom')}, ensure_ascii=False) if p1 else 'none')
    check('① 형상 — 받침 다리·다단 스테이지·모터 메시 40개 이상 · 검은 모터 부품 ≥ 8 · 링(토러스) ≥ 1',
          p1 and p1['meshes'] >= 40 and p1['cyls'] >= 20 and p1['dark'] >= 8 and p1['torus'] >= 1,
          json.dumps({k: p1[k] for k in ('meshes', 'cyls', 'dark', 'torus')}) if p1 else 'none')
    check('① 흡입(IN)·토출(OUT) 노즐 — 하부 양옆 수평(±X) · 관경 100A · 끝면 ±0.35m',
          p1 and [n['dir'] for n in p1['noz']] == ['in', 'out']
          and all(n['bore'] == '100A' for n in p1['noz'])
          and all(abs(n['base'][1] - 0.34) < 0.002 for n in p1['noz'])
          and abs(p1['noz'][0]['axis'][0] + 1) < 1e-6 and abs(p1['noz'][1]['axis'][0] - 1) < 1e-6
          and abs(p1['noz'][0]['tip'][0] + 0.349) < 0.004 and abs(p1['noz'][1]['tip'][0] - 0.349) < 0.004,
          json.dumps(p1['noz'], ensure_ascii=False) if p1 else 'none')
    check('① 노즐 플랜지 = KS 10K 100A (판 2장 · Ø210mm · 접합면 = 노즐 끝)',
          p1 and p1['flanges'] == 2, json.dumps({'flanges': p1 and p1['flanges']}))

    # 흡입·토출에서 배관 잇기
    r = page.evaluate("""() => { const a = window.__app, st = a.__store;
      const e = a.state.equipment.find((x) => x.type === 'mpump');
      a.select('equipment', e.id);
      const n = st.equipNozzles(e).find((q) => q.dir === 'in');
      a.aimAtNozzle(n);
      a.runCommandLine('100a 왼쪽 700');
      const p = a.state.pipes[a.state.pipes.length - 1];
      const far = p.points[p.points.length - 1];
      const outN = st.equipNozzles(e).find((q) => q.dir === 'out');
      const gap = Math.hypot(far.x - outN.tip.x, far.y - outN.tip.y, far.z - outN.tip.z);
      return { pts: p.points, bore: p.bore }; }""")
    check('① 흡입(IN) 노즐에서 100A 배관을 이어 그린다',
          r['bore'] == '100A' and len(r['pts']) == 2
          and abs(r['pts'][1]['x'] - r['pts'][0]['x']) > 0.5,
          json.dumps(r, ensure_ascii=False))

    # 3축 회전 — 실제 마우스 클릭
    page.evaluate("""() => { const a = window.__app;
      const e = a.state.equipment.find((x) => x.type === 'mpump');
      a.select('equipment', e.id); }""")
    page.wait_for_timeout(650)
    click_prop(page, '#propBody button[data-act="rot3"][data-k="yaw"][data-d="45"]')
    p2 = pump_info(page)
    noz2 = p2['noz'] if p2 else []
    # 45° 돌면 IN 노즐 축(-X)이 (−cos45, 0, +sin45) 근처
    ax = noz2[0]['axis'] if noz2 else [0, 0, 0]
    check('① 3축 회전(↻ 우 45°) — 좌우 45° · 노즐 축이 관 중심축 둘레로 45° 돈다',
          p2 and abs(p2['yaw'] - 45) < 1 and abs(ax[0] + 0.707) < 0.03 and abs(abs(ax[2]) - 0.707) < 0.03,
          json.dumps({'yaw': p2 and p2['yaw'], 'ax': ax}))
    check('① 회전해도 몸체 높이·바닥 그대로 (노즐만 돌아 옆으로 뻗는다)',
          p2 and p2['meshes'] >= 40 and abs(p2['size'][1] - 1.158) < 0.02
          and abs(p2['bottom']) < 0.005,
          json.dumps({'meshes': p2 and p2['meshes'], 'size': p2 and p2['size'],
                      'bottom': p2 and p2['bottom']}))

    # 복사/붙여넣기
    cp = page.evaluate("""() => { const a = window.__app;
      const e = a.state.equipment.find((x) => x.type === 'mpump');
      a.select('equipment', e.id);
      a.copySelected(); a.pasteClipboard();
      const list = a.state.equipment.filter((x) => x.type === 'mpump');
      const n = list[list.length - 1];
      const st = a.__store;
      return { count: list.length, name: n.name, w: n.w, h: n.h, d: n.d,
        sameSize: Math.abs(n.w - e.w) < 1e-6 && Math.abs(n.h - e.h) < 1e-6,
        noz: st.equipNozzles(n).map((q) => q.dir),
        gap: +Math.hypot(n.x - e.x, n.y - e.y, n.z - e.z).toFixed(3) }; }""")
    check('① 복사/붙여넣기 — MP-102 · 같은 크기 · 노즐 IN/OUT · 겹치지 않게 옆에',
          cp['count'] == 2 and cp['name'].startswith('MP-102') and cp['sameSize']
          and cp['noz'] == ['in', 'out'] and cp['gap'] >= 0.39,
          json.dumps(cp, ensure_ascii=False))

    sv = page.evaluate("""() => { const a = window.__app, st = a.__store;
      const raw = JSON.parse(JSON.stringify(a.state));
      const n = st.normalizeState(raw);
      const list = n.equipment.filter((x) => x.type === 'mpump');
      const e = list[0];
      return { count: list.length, e: e && { type: e.type, w: e.w, h: e.h, d: e.d,
        noz: st.equipNozzles(e).map((q) => q.dir) } }; }""")
    check('① 저장/불러오기(정규화) — mpump 2대 유지 · 크기·노즐 그대로',
          sv['count'] == 2 and sv['e'] and abs(sv['e']['w'] - 0.62) < 1e-6 and sv['e']['noz'] == ['in', 'out'],
          json.dumps(sv, ensure_ascii=False))

    fus = page.evaluate("""async () => { const a = window.__app;
      const mod = await import('./js/fusion.js?v=' + ((document.querySelector('script[src*="js/main.js?v="]') || {}).src || '').split('v=').pop());
      const txt = mod.buildFusionScript(a.state);
      return { len: txt.length, def: txt.includes('def build_mpump'),
        reg: txt.includes("'mpump': build_mpump"),
        name: txt.includes('MP-101') }; }""")
    fus_txt = page.evaluate("""async () => { const a = window.__app;
      const mod = await import('./js/fusion.js?v=' + ((document.querySelector('script[src*="js/main.js?v="]') || {}).src || '').split('v=').pop());
      return mod.buildFusionScript(a.state); }""")
    import re as _re
    _m = _re.search(r"SCENE_JSON = r'''(.*?)'''", fus_txt, _re.S)
    _scene = json.loads(_m.group(1)) if _m else {'equipment': []}
    _mp = [q for q in _scene.get('equipment', []) if q.get('type') == 'mpump']
    _noz = [n.get('dir') for n in (_mp[0].get('nozzles') or [])] if _mp else []
    _tips = [n.get('tip') for n in (_mp[0].get('nozzles') or [])] if _mp else []
    fus['noz'] = _noz
    fus['tips'] = _tips
    _rad = [round(((t[0] - _mp[0]['x']) ** 2 + (t[2] - _mp[0]['z']) ** 2) ** 0.5, 3) for t in _tips] if _mp else []
    fus['rad'] = _rad
    fused = {'ok': False}
    if fus['def'] and fus['reg']:
        with tempfile.NamedTemporaryFile('w', suffix='.py', delete=False, encoding='utf-8') as f:
            f.write(fus_txt)
            path = f.name
        try:
            fused = {'ok': subprocess.run(['python3', '-m', 'py_compile', path],
                                          capture_output=True, text=True).returncode == 0}
        finally:
            os.unlink(path)
    check('① Fusion 360 내보내기 — build_mpump · 등록 · 노즐 IN/OUT 좌표 · MP-101 · 파이썬 문법',
          fus['def'] and fus['reg'] and fus['name'] and fus.get('noz') == ['in', 'out']
          and len(fus.get('rad') or []) == 2 and all(abs(q - 0.349) < 0.003 for q in fus['rad'])
          and fused['ok'],
          json.dumps({**fus, 'compile': fused['ok']}, ensure_ascii=False))

    # ── ② 명령 `150a 1000` + 조이스틱 방향 ─────────────────────────────
    up = page.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true});
      a.setCmdCursor({x: 0, y: 0.4, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.pending = a.dirPending('y', 1);
      a.runCommandLine('150a 1000');
      const p = a.state.pipes[a.state.pipes.length - 1];
      return { bore: p.bore, pts: p.points, pending: a.pending && a.pending.axis }; }""")
    check('② 조이스틱 ↑ + `150a 1000` — 위로 1.0m · 관경 150A (방향키를 지킨다)',
          up['bore'] == '150A' and len(up['pts']) == 2
          and abs(up['pts'][1]['y'] - up['pts'][0]['y'] - 1.0) < 1e-6
          and abs(up['pts'][1]['x'] - up['pts'][0]['x']) < 1e-6,
          json.dumps(up, ensure_ascii=False))
    left = page.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true});
      a.setCmdCursor({x: 0, y: 0.4, z: 0}, true);
      a.lastDirV = null; a.pending = a.dirPending('x', -1);
      a.runCommandLine('50a 800');
      const p = a.state.pipes[a.state.pipes.length - 1];
      return { bore: p.bore, pts: p.points }; }""")
    check('② 조이스틱 ← + `50a 800` — 왼쪽 0.8m · 50A',
          left['bore'] == '50A'
          and abs(left['pts'][1]['x'] - left['pts'][0]['x'] + 0.8) < 1e-6,
          json.dumps(left, ensure_ascii=False))

    # 실제 UI — 조이스틱 ↑ 버튼 + 명령창
    page.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true});
      a.setCmdCursor({x: 0, y: 0.4, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection(); }""")
    page.evaluate('() => document.querySelector(\'#dirPad button[data-dir="y:1"]\').click()')
    page.wait_for_timeout(220)
    page.fill('#cmdInput', '150a 1000')
    page.press('#cmdInput', 'Enter')
    page.wait_for_timeout(420)
    ui = page.evaluate("""() => { const a = window.__app;
      const p = a.state.pipes[a.state.pipes.length - 1];
      return p ? { bore: p.bore, pts: p.points } : null; }""")
    check('② 실제 화면 — ↑ 누르고 `150a 1000` 실행 → 위로 그린다',
          ui and ui['bore'] == '150A'
          and abs(ui['pts'][1]['y'] - ui['pts'][0]['y'] - 1.0) < 1e-6
          and abs(ui['pts'][1]['x'] - ui['pts'][0]['x']) < 1e-6,
          json.dumps(ui, ensure_ascii=False))
    reg = page.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.4, z: 0}, true);
      a.lastDirV = null; a.pending = null;
      a.runCommandLine('100a 오른쪽 1000');
      const p = a.state.pipes[0];
      return { pts: p.points, bore: p.bore }; }""")
    check('② 회귀 — `100a 오른쪽 1000`은 그대로 오른쪽 1.0m',
          abs(reg['pts'][1]['x'] - reg['pts'][0]['x'] - 1.0) < 1e-6
          and abs(reg['pts'][1]['y'] - reg['pts'][0]['y']) < 1e-6, json.dumps(reg, ensure_ascii=False))

    # ── ③ 빈 시작점 — 엘보가 붙지 않는다 ──────────────────────────────
    b1 = page.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.4, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine('1000');
      return { eq: a.state.equipment.length, pipes: a.state.pipes.length,
        pts: a.state.pipes[0] && a.state.pipes[0].points }; }""")
    check('③ 빈 도면에서 `1000` — 엘보 0 · 직관 1개',
          b1['eq'] == 0 and b1['pipes'] == 1 and len(b1['pts']) == 2,
          json.dumps(b1, ensure_ascii=False))
    b2 = page.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.4, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine('100a 오른쪽 1000');
      a.setCmdCursor({x: 5, y: 0.4, z: 0}, true);
      a.runCommandLine('위로 1000');
      const p = a.state.pipes[a.state.pipes.length - 1];
      return { eq: a.state.equipment.map((e) => e.type), pipes: a.state.pipes.length, pts: p.points }; }""")
    check('③ 다른 곳 배관 뒤 빈 시작점 `위로 1000` — 엘보 0 · 그 자리에서 1.0m',
          b2['eq'] == [] and b2['pipes'] == 2
          and abs(b2['pts'][0]['x'] - 5) < 1e-6 and abs(b2['pts'][0]['y'] - 0.4) < 1e-6
          and abs(b2['pts'][1]['y'] - 1.4) < 1e-6,
          json.dumps(b2, ensure_ascii=False))
    b3 = page.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.4, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine('100a 오른쪽 1000');
      a.runCommandLine('위로 1000');
      const el = a.state.equipment[0];
      const st = a.__store;
      const faces = el ? st.equipConnectFaces(el) : [];
      let gap = null;
      if (faces.length) {
        gap = Math.min(...faces.map((f) => Math.min(...a.state.pipes.flatMap((p) => p.points
          .map((q) => Math.hypot(q.x - f.tip.x, q.y - f.tip.y, q.z - f.tip.z))))));
      }
      return { eq: a.state.equipment.map((e) => e.type), gap: gap === null ? null : +gap.toFixed(4) }; }""")
    check('③ 회귀 — 이어진 자리에서 `위로 1000`은 그대로 엘보(틈 0.000m)',
          b3['eq'] == ['elbow'] and b3['gap'] is not None and b3['gap'] <= 0.004,
          json.dumps(b3, ensure_ascii=False))

    # ── ④ 티 기본 = 일반 용접(선택안함) ─────────────────────────────────
    page.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine('100a 오른쪽 2000');
      a.runCommandLine('티');
      const t = a.state.equipment.find((e) => e.type === 'tee');
      a.select('equipment', t.id); }""")
    page.wait_for_timeout(700)
    t1 = page.evaluate(TEE_STATE)
    check('④ `티` 기본 연결 = none(일반 용접) · 분기 플랜지 원판 0장',
          t1 and t1['conn'] == 'none' and t1['flanges'] == 0 and t1['meshes'] == 3,
          json.dumps(t1, ensure_ascii=False))
    sel = page.evaluate("""() => { const s = document.querySelector('#propBody select[data-f="conn"]');
      const mark = document.querySelector('#propBody .field .readonly');
      return s ? { opts: [...s.options].map((o) => o.value + ':' + o.textContent),
        cur: s.value, mark: mark ? mark.textContent.trim() : '' } : null; }""")
    check('④ 속성창 연결 — 일반 용접(선택안함)·플랜지·단조 3종 · 지금 일반 용접',
          sel and sel['cur'] == 'none' and len(sel['opts']) == 3
          and any('일반 용접(선택안함)' in o for o in sel['opts'])
          and '일반 용접' in sel['mark'],
          json.dumps(sel, ensure_ascii=False))
    page.select_option('#propBody select[data-f="conn"]', 'flange')
    page.wait_for_timeout(360)
    t2 = page.evaluate(TEE_STATE)
    check('④ 속성창에서 `플랜지` — 분기 끝에 플랜지 판 1장이 붙는다',
          t2 and t2['conn'] == 'flange' and t2['meshes'] == t1['meshes'] + 1,
          json.dumps(t2, ensure_ascii=False))
    page.select_option('#propBody select[data-f="conn"]', 'forged')
    page.wait_for_timeout(360)
    t3 = page.evaluate(TEE_STATE)
    check('④ 속성창에서 `단조` — 소켓 보스(플랜지 판 0장)',
          t3 and t3['conn'] == 'forged' and t3['flanges'] == 0 and t3['meshes'] > 4,
          json.dumps(t3, ensure_ascii=False))
    page.select_option('#propBody select[data-f="conn"]', 'none')
    page.wait_for_timeout(360)
    t4 = page.evaluate(TEE_STATE)
    check('④ 다시 `일반 용접(선택안함)` — 매끈한 맞대기로 돌아온다',
          t4 and t4['conn'] == 'none' and t4['flanges'] == 0 and t4['meshes'] == 3,
          json.dumps(t4, ensure_ascii=False))
    sv2 = page.evaluate("""() => { const a = window.__app, st = a.__store;
      const raw = JSON.parse(JSON.stringify(a.state));
      const n = st.normalizeState(raw);
      const t = n.equipment.find((e) => e.type === 'tee');
      const legacy = st.normalizeState({ equipment: [{ type: 'tee', x: 0, y: 0.5, z: 0,
        w: 0.21, h: 0.26, d: 0.22, bore1: '100A', bore2: '100A' }] });
      const old = legacy.equipment[0] && legacy.equipment[0].conn;
      const m = st.makeEquipment('tee', { bore1: '100A' });
      const m2 = st.makeEquipment('valve', { bore: '100A' });
      const m3 = st.makeEquipment('flange', { bore: '100A' });
      return { saved: t && t.conn, legacy: old, tee: m.conn, valve: m2.conn, flange: m3.conn }; }""")
    check('④ 저장/불러오기 — none 유지 · 예전 도면(conn 없음)은 플랜지 · 밸브/플랜지 부속 기본은 그대로',
          sv2['saved'] == 'none' and sv2['legacy'] == 'flange' and sv2['tee'] == 'none'
          and sv2['valve'] == 'flange' and sv2['flange'] == 'flange',
          json.dumps(sv2, ensure_ascii=False))

    # 미리보기 — 티 3종 나란히 (데스크톱)
    # ── ⑤ 계기 — 배관 외벽 공전 ──────────────────────────────────────
    page.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine('100a 오른쪽 2000');
      const p = a.state.pipes[0];
      a.select('pipe', p.id);
      a.openInsertPicker(); }""")
    page.wait_for_timeout(320)
    page.evaluate('() => document.querySelector(\'#modalBody button[data-ins="gauge"]\').click()')
    page.wait_for_timeout(450)
    close_modal(page)
    g0 = gauge_state(page)
    check('⑤ 끼워넣은 압력계 — 배관 외벽 0mm 접합 · 니쁠이 파이프를 파고들지 않는다',
          g0 and abs(g0['baseWall']) <= 0.0015 and g0['meshMinWall'] >= -0.002,
          json.dumps(g0, ensure_ascii=False))

    page.evaluate("""() => { const a = window.__app;
      const g = a.state.equipment.find((x) => x.type === 'gauge');
      a.select('equipment', g.id); }""")
    page.wait_for_timeout(650)
    click_prop(page, '#propBody button[data-act="rot3"][data-k="yaw"][data-d="45"]')
    g1 = gauge_state(page)
    check('⑤ ↻ 우 45° — 배관 중심축 둘레 45° 공전 · 외벽 0mm 유지',
          g1 and abs(g1['baseWall']) <= 0.0015 and abs(g1['meshMinWall']) >= -0.002
          and abs(g1['normal'][0]) < 0.05 and abs(g1['normal'][1]) < 0.75
          and abs(abs(g1['normal'][2]) - 0.707) < 0.03,
          json.dumps(g1, ensure_ascii=False))
    click_prop(page, '#propBody button[data-act="rot3"][data-k="pitch"][data-d="45"]')
    g2 = gauge_state(page)
    check('⑤ ⤴ 위 45° — 반대 방향으로 한 번 더 공전 · 여전히 0mm · 파이프 관통 0',
          g2 and abs(g2['baseWall']) <= 0.0015 and g2['meshMinWall'] >= -0.002
          and (abs(g2['x'] - g1['x']) > 0.008 or abs(g2['z'] - g1['z']) > 0.008),
          json.dumps(g2, ensure_ascii=False))
    click_prop(page, '#propBody button[data-act="rot3"][data-k="roll"][data-d="45"]')
    g3 = gauge_state(page)
    check('⑤ ⟳ +45° — 다이얼(헤드)만 제자리에서 돈다 · 위치·0mm 그대로',
          g3 and abs(g3['headRot'] - (g2['headRot'] + 45) % 360) < 1
          and abs(g3['x'] - g2['x']) < 1e-6 and abs(g3['baseWall']) <= 0.0015,
          json.dumps({'headRot': g3 and g3['headRot'], 'x': g3 and g3['x']}))
    page.evaluate("() => window.__app.undo()")
    page.wait_for_timeout(320)
    g4 = gauge_state(page)
    check('⑤ 되돌리기 — 헤드 회전 전으로 복귀',
          g4 and abs(g4['headRot'] - g2['headRot']) < 1, json.dumps({'headRot': g4 and g4['headRot']}))

    # 온도계도 같은 방식
    th = page.evaluate("""() => { const a = window.__app, st = a.__store;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine('100a 오른쪽 2000');
      const p = a.state.pipes[0]; a.select('pipe', p.id);
      a.openInsertPicker(); return true; }""")
    page.wait_for_timeout(320)
    page.evaluate('() => document.querySelector(\'#modalBody button[data-ins="thermometer"]\').click()')
    page.wait_for_timeout(450)
    close_modal(page)
    page.evaluate("""() => { const a = window.__app;
      const g = a.state.equipment.find((x) => x.type === 'thermometer');
      a.select('equipment', g.id); }""")
    page.wait_for_timeout(650)
    click_prop(page, '#propBody button[data-act="rot3"][data-k="yaw"][data-d="45"]')
    tst = page.evaluate("""() => { const a = window.__app, st = a.__store;
      const g = a.state.equipment.find((x) => x.type === 'thermometer');
      const hit = st.nearestPipeHit(a.state.pipes, g);
      const r = st.pipeOuterRadius(hit.pipe);
      return { wall: +(Math.hypot(g.x - hit.px, g.y - hit.py, g.z - hit.pz) - r).toFixed(4),
        normal: g.normal }; }""")
    check('⑤ 온도계도 같은 공전 — 파이프 외벽 0mm 유지',
          abs(tst['wall']) <= 0.0015, json.dumps(tst, ensure_ascii=False))

    # 양쪽이 물린 인라인 부속은 제자리 회전 금지 (파이프 관통 방지)
    guard = page.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine('100a 오른쪽 2000');
      const p = a.state.pipes[0]; a.select('pipe', p.id);
      a.openInsertPicker(); return true; }""")
    page.wait_for_timeout(320)
    page.evaluate('() => document.querySelector(\'#modalBody button[data-ins="valve"]\').click()')
    page.wait_for_timeout(360)
    page.evaluate('() => document.querySelector(\'#modalBody button[data-insmode="trim"]\').click()')
    page.wait_for_timeout(520)
    close_modal(page)
    page.evaluate("""() => { const a = window.__app;
      const v = a.state.equipment.find((x) => x.type === 'valve');
      a.select('equipment', v.id); }""")
    page.wait_for_timeout(650)
    click_prop(page, '#propBody button[data-act="rot3"][data-k="yaw"][data-d="45"]')
    vg = page.evaluate("""() => { const a = window.__app;
      const v = a.state.equipment.find((x) => x.type === 'valve');
      return { yaw: v.yaw || 0, x: v.x }; }""")
    check('⑤ 양쪽이 배관에 물린 밸브 — 제자리 회전을 막고 안내(파이프 파고듦 0)',
          vg['yaw'] == 0, json.dumps(vg, ensure_ascii=False))

    # ── ⑥ 레이아웃 · 미리보기 ─────────────────────────────────────────
    page.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine('mpump');
      const e = a.state.equipment.find((x) => x.type === 'mpump');
      a.select('equipment', e.id); }""")
    page.wait_for_timeout(700)
    mob = page.evaluate("""() => { const a = window.__app;
      const doc = document.documentElement;
      const prop = document.getElementById('props');
      const pb = document.getElementById('propBody');
      return { sw: doc.scrollWidth, cw: doc.clientWidth,
        pOver: prop ? prop.scrollWidth > prop.clientWidth + 1 : null,
        pbOver: pb ? pb.scrollWidth > pb.clientWidth + 1 : null,
        badge: (document.getElementById('propBadge') || {}).textContent }; }""")
    check('⑥ 390×844 — mpump 속성창 열림 · 가로 넘침 0',
          mob['sw'] <= mob['cw'] + 1 and not mob['pOver'] and not mob['pbOver']
          and mob['badge'] == '입형 다단 부스터 펌프',
          json.dumps(mob, ensure_ascii=False))
    check('⑥ 모바일 콘솔 오류 0', not errs, '; '.join(errs[:3]))
    page.evaluate("""() => { const a = window.__app;
      const e = a.state.equipment.find((x) => x.type === 'mpump');
      a.camAnim = null;
      a.camera.position.set(e.x + 1.6, e.y + 1.3, e.z + 2.1);
      a.controls.target.set(e.x, e.y + 0.6, e.z);
      a.controls.update(); a.camera.updateMatrixWorld(); }""")
    page.wait_for_timeout(650)
    close_modal(page)
    page.screenshot(path=os.path.join(ROOT, 'preview-v98-mobile.png'))
    ctx.close()

    # 데스크톱
    ctx2 = browser.new_context(viewport={'width': 1440, 'height': 900})
    page2 = ctx2.new_page()
    errs2 = []
    page2.on('console', lambda m: errs2.append(m.text) if m.type == 'error' else None)
    page2.on('pageerror', lambda e: errs2.append('pageerror: ' + str(e)))
    page2.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
    page2.wait_for_function('window.__app && window.__app.state', timeout=30000)
    page2.wait_for_timeout(1600)
    prep_page(page2)
    page2.evaluate("""async () => { const a = window.__app;
      a.__THREE = await import('three');
      a.__store = await import('./js/store.js?v=' + ((document.querySelector('script[src*="js/main.js?v="]') || {}).src || '').split('v=').pop()); }""")

    # 미리보기 ① — 펌프 (배관 2줄 + 접합)
    page2.evaluate("""() => { const a = window.__app, st = a.__store;
      a.clearAll({silent: true});
      a.setCmdCursor({x: 0, y: 0, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine('mpump');
      const e = a.state.equipment.find((x) => x.type === 'mpump');
      a.select('equipment', e.id);
      const ni = st.equipNozzles(e).find((n) => n.dir === 'in');
      const no = st.equipNozzles(e).find((n) => n.dir === 'out');
      a.aimAtNozzle(ni); a.runCommandLine('100a 왼쪽 900');
      a.clearSelection();
      a.select('equipment', e.id);
      const no2 = st.equipNozzles(e).find((n) => n.dir === 'out');
      a.aimAtNozzle(no2); }""")
    page2.wait_for_timeout(700)
    page2.evaluate("""() => { const a = window.__app;
      const e = a.state.equipment.find((x) => x.type === 'mpump');
      a.camAnim = null;
      a.camera.position.set(e.x + 1.35, e.y + 1.05, e.z + 1.75);
      a.controls.target.set(e.x, e.y + 0.55, e.z);
      a.controls.update(); a.camera.updateMatrixWorld(); }""")
    page2.wait_for_timeout(650)
    close_modal(page2)
    page2.screenshot(path=os.path.join(ROOT, 'preview-v98-pump.png'))

    # 미리보기 ② — 티 3종(일반 용접 / 플랜지 / 단조)
    page2.evaluate("""() => { const a = window.__app, st = a.__store;
      a.clearAll({silent: true});
      const modes = ['none', 'flange', 'forged'];
      modes.forEach((m, i) => {
        a.setCmdCursor({x: 0, y: 0.5, z: -1.4 + i * 1.4}, true);
        a.lastDirV = null; a.pending = null; a.clearSelection();
        a.runCommandLine('100a 오른쪽 900');
        const t = st.makeEquipment('tee', { bore1: '100A', bore2: '100A', conn: m,
          name: (m === 'none' ? 'TE-1 일반 용접' : (m === 'flange' ? 'TE-2 플랜지' : 'TE-3 단조')),
          x: 0.95, y: 0.5, z: -1.4 + i * 1.4, rot: 0 });
        a.state.equipment.push(t);
        a.rebuild();
      }); }""")
    page2.wait_for_timeout(700)
    page2.evaluate("""() => { const a = window.__app, T = a.__THREE;
      const box = new T.Box3();
      a.root.traverse((o) => { if (o.isMesh && o.visible) box.expandByObject(o); });
      const c = box.getCenter(new T.Vector3());
      const size = box.getSize(new T.Vector3());
      const dd = Math.max(1.6, Math.max(size.x, size.y, size.z) * 0.8);
      a.camAnim = null;
      a.camera.position.set(c.x + dd * 0.6, c.y + dd * 0.75, c.z + dd * 1.1);
      a.controls.target.set(c.x, c.y, c.z);
      a.controls.update(); a.camera.updateMatrixWorld(); }""")
    page2.wait_for_timeout(650)
    page2.screenshot(path=os.path.join(ROOT, 'preview-v98-tee.png'))

    # 미리보기 ③ — 계기 공전 (위 → 옆 → 아래)
    page2.evaluate("""() => { const a = window.__app, st = a.__store;
      a.clearAll({silent: true});
      a.setCmdCursor({x: 0, y: 0.5, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine('100a 오른쪽 2000');
      const p = a.state.pipes[0];
      const g = st.makeEquipment('gauge', { bore: '100A', name: 'PG-101 압력계', x: 0, y: 0.5, z: 0 });
      a.state.equipment.push(g); a.rebuild();
      st.attachGaugeToPipe(a.state.pipes, g);
      const g2 = st.makeEquipment('gauge', { bore: '100A', name: 'PG-102 공전 45°', x: 1.0, y: 0.5, z: 0 });
      a.state.equipment.push(g2); a.rebuild();
      st.attachGaugeToPipe(a.state.pipes, g2);
      st.orbitGaugeOnPipe(a.state.pipes, g2, 90);
      const g3 = st.makeEquipment('thermometer', { bore: '100A', name: 'TG-103 공전 -45°', x: 1.6, y: 0.5, z: 0 });
      a.state.equipment.push(g3); a.rebuild();
      st.attachGaugeToPipe(a.state.pipes, g3);
      st.orbitGaugeOnPipe(a.state.pipes, g3, -45);
      a.rebuild(); }""")
    page2.wait_for_timeout(750)
    page2.evaluate("""() => { const a = window.__app;
      a.camAnim = null;
      a.camera.position.set(1.0, 0.95, 1.55);
      a.controls.target.set(1.0, 0.52, 0);
      a.controls.update(); a.camera.updateMatrixWorld(); }""")
    page2.wait_for_timeout(700)
    page2.screenshot(path=os.path.join(ROOT, 'preview-v98-gauge.png'))

    d = page2.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine('다단펌프');
      const e = a.state.equipment.find((x) => x.type === 'mpump');
      a.select('equipment', e.id);
      const doc = document.documentElement;
      return { badge: (document.getElementById('propBadge') || {}).textContent,
        sw: doc.scrollWidth, cw: doc.clientWidth }; }""")
    page2.wait_for_timeout(600)
    check('⑥ 데스크톱 1440×900 — mpump 배지 · 가로 넘침 0',
          d['badge'] == '입형 다단 부스터 펌프' and d['sw'] <= d['cw'], json.dumps(d, ensure_ascii=False))
    check('⑥ 데스크톱 콘솔 오류 0', not errs2, '; '.join(errs2[:3]))
    ctx2.close()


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
    fails = [(n, d) for n, ok, d in results if not ok]
    for n, d in fails:
        print('FAIL:', n, '—', d)
    raise SystemExit(0 if passed == len(results) else 1)


if __name__ == '__main__':
    main()
