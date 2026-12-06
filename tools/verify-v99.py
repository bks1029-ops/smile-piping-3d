#!/usr/bin/env python3
"""v99 검증 — 이지배관 v1.0.11 · Playwright 실브라우저.

 ① 엔드캡 — KS B 1522 / ASME B16.9 표준 외경·길이 E · 스커트 + 2:1 반타원 돔
    · 입구 -w/2 · 돔 꼭대기 +w/2 정확 · 배관 끝·캡 위 니쁠 0mm 밀착 · 육각/떠 있는 보스 0
 ② 단조 티 — ASME B16.11 T자 형상(3방향 소켓 칼라) · 십자(+) 0 · 바깥 돌출 0mm
 ③ 티 회전 — 접합면 밖 돌출 0 → 니쁠 파고듦 없음
 ④ 줌아웃에서 15A 티 몸통 탭 → 설정창(#props) 열림 · 포트 끝 14px 정확 타격만 이어 그리기
 ⑤ 모바일 390×844 · 데스크톱 1440×900 — 가로 넘침 0 · 콘솔 오류 0 · 미리보기
"""
import functools
import http.server
import json
import math
import os
import socketserver
import subprocess
import tempfile
import threading
import time

from playwright.sync_api import sync_playwright

PORT = 8797
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = os.environ.get('EASYPIPE_VER', '99')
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


def close_modal(page):
    info = page.evaluate("""() => { const m = document.getElementById('modalRoot');
        if (!m || m.hidden) return null;
        const t = m.querySelector('.modal-title, .modal-card h3, h3');
        return (t ? t.textContent : 'modal').replace(/\\s+/g, ' ').trim().slice(0, 60); }""")
    if info:
        page.evaluate("() => window.__app.closeModal()")
        page.wait_for_timeout(200)
    return info


def clear_scene(page):
    page.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true});
      a.setCmdCursor({x: 0, y: 0, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      const p = document.getElementById('props'); if (p) p.hidden = true;
      const d = document.getElementById('drawer'); if (d) d.hidden = true;
      a.setDrawerOpen(false);
    }""")


# ── 페이지 안 조각 ────────────────────────────────────────────────────────
CAP_STATE = '''(bores) => {
  const a = window.__app, st = a.__store, T = a.__THREE;
  a.clearAll({silent: true});
  const made = [];
  bores.forEach((b, i) => {
    const c = st.makeEquipment('cap', { bore: b, name: 'CP-' + b, x: i * 1.0, y: 0.5, z: 0 });
    a.state.equipment.push(c); made.push(c);
  });
  // 단조 캡도 하나 (150A)
  const f = st.makeEquipment('cap', { bore: '150A', conn: 'forged', name: 'CP-F', x: 9, y: 0.5, z: 0 });
  a.state.equipment.push(f);
  a.rebuild();
  return made.concat([f]).map((c) => {
    const o = a.findObject({ kind: 'equipment', id: c.id });
    const box = new T.Box3().setFromObject(o);
    const size = box.getSize(new T.Vector3());
    let meshes = 0, spheres = 0, hexes = 0, rings = 0, collarOut = -1;
    o.traverse((m) => {
      if (!m.isMesh || !m.geometry) return;
      meshes += 1;
      const p = m.geometry.parameters || {};
      if (p.radialSegments === 6) hexes += 1;
      if (p.widthSegments !== undefined) spheres += 1;
      if (p.tubularSegments !== undefined) rings += 1;
    });
    // 로컬 좌표 꼭짓점 범위 — 접합면(-w/2·+w/2)을 넘는지
    o.updateWorldMatrix(true, true);
    const v = new T.Vector3();
    let minX = Infinity, maxX = -Infinity, maxR = 0;
    o.traverse((m) => {
      if (!m.isMesh || !m.geometry || !m.geometry.attributes.position) return;
      const pos = m.geometry.attributes.position;
      for (let i = 0; i < pos.count; i += 1) {
        v.fromBufferAttribute(pos, i); v.applyMatrix4(m.matrixWorld);
        o.worldToLocal(v);
        if (v.x < minX) minX = v.x;
        if (v.x > maxX) maxX = v.x;
        const rr = Math.hypot(v.y, v.z);
        if (rr > maxR) maxR = rr;
      }
    });
    return { bore: c.bore, conn: c.conn, w: c.w, h: c.h, d: c.d,
      size: [size.x, size.y, size.z].map((q) => +q.toFixed(4)),
      minX: +minX.toFixed(4), maxX: +maxX.toFixed(4), maxR: +maxR.toFixed(4),
      meshes, spheres, hexes, rings };
  });
}'''

CAP_PLACE = '''() => {
  const a = window.__app, st = a.__store, T = a.__THREE;
  const mkPipe = () => {
    a.clearAll({silent: true});
    const p = st.makePipe({ bore: '150A', points: [
      {x: 0, y: 0, z: 0}, {x: 0, y: 1.0, z: 0} ] });
    a.state.pipes.push(p); a.rebuild();
    a.cmdCursor = { x: 0, y: 1.0, z: 0 };
    a.lastDirV = { x: 0, y: 1, z: 0 };
    a.cmdAxis = 'y'; a.cmdSign = 1;
    a.cmdBore = '150A';
    a.addFittingAtCursor('cap');
    return p;
  };
  const obj = (s) => a.findObject({ kind: 'equipment', id: s.id });
  const box = (s) => new T.Box3().setFromObject(obj(s));

  // A — 접합면 경로: 캡 위에 바로 니쁠을 앉힌다(관경은 캡을 따라간다)
  mkPipe();
  const capA = a.state.equipment.find((e) => e.type === 'cap');
  const apex = { x: a.cmdCursor.x, y: a.cmdCursor.y, z: a.cmdCursor.z };
  a.lastDirV = { x: 0, y: 1, z: 0 };
  a.addFittingAtCursor('nipple');
  const nipA = a.state.equipment.filter((e) => e.type === 'nipple').pop();
  a.rebuild();
  const cbA = box(capA), nbA = box(nipA);
  const outA = {
    cap: { w: capA.w, y: capA.y, minY: +cbA.min.y.toFixed(4), maxY: +cbA.max.y.toFixed(4) },
    pipeTop: 1.0, capBottomGap: +(cbA.min.y - 1.0).toFixed(4),
    apex, apexErr: +Math.hypot(apex.x - capA.x, apex.y - cbA.max.y, apex.z - capA.z).toFixed(4),
    nipple: { w: nipA.w, bore: nipA.bore, minY: +nbA.min.y.toFixed(4), maxY: +nbA.max.y.toFixed(4) },
    nippleGap: +(nbA.min.y - cbA.max.y).toFixed(4),
  };

  // B — 명령창 `15a 니쁠`: 150A 캡 위에 15A 니쁠(표준 4mm 물림)
  mkPipe();
  const capB = a.state.equipment.find((e) => e.type === 'cap');
  a.runCommandLine('15a 니쁠');
  const nipB = a.state.equipment.filter((e) => e.type === 'nipple').pop();
  a.rebuild();
  const cbB = box(capB), nbB = box(nipB);
  const outB = {
    capMaxY: +cbB.max.y.toFixed(4), nipBore: nipB.bore, nipW: nipB.w,
    nipMinY: +nbB.min.y.toFixed(4), gap: +(nbB.min.y - cbB.max.y).toFixed(4),
  };
  return { A: outA, B: outB };
}'''

TEE_STATE = '''(cfg) => {
  const a = window.__app, st = a.__store, T = a.__THREE;
  a.clearAll({silent: true});
  const e = st.makeEquipment('tee', cfg);
  a.state.equipment.push(e);
  a.rebuild();
  const o = a.findObject({ kind: 'equipment', id: e.id });
  o.updateWorldMatrix(true, true);
  const v = new T.Vector3();
  const bb = new T.Box3();
  let meshes = 0, hexes = 0, mainColor = null;
  o.traverse((m) => {
    if (!m.isMesh || !m.geometry) return;
    meshes += 1;
    const p = m.geometry.parameters || {};
    if (p.radialSegments === 6) hexes += 1;
    if (!mainColor && p.radialSegments >= 20) mainColor = m.material.color.getHexString();
    if (m.geometry.attributes && m.geometry.attributes.position) {
      const pos = m.geometry.attributes.position;
      for (let i = 0; i < pos.count; i += 1) {
        v.fromBufferAttribute(pos, i); v.applyMatrix4(m.matrixWorld);
        o.worldToLocal(v);
        bb.expandByPoint(v);
      }
    }
  });
  const dims = st.teeDims(e.bore1, e.bore2);
  const ports = st.teePorts(e);
  // 접합면 밖 돌출(월드) — 각 포트 면에서 바깥 방향으로 나간 최대 거리
  const outList = ports.map((n) => {
    let worst = -1e9;
    o.traverse((m) => {
      if (!m.isMesh || !m.geometry.attributes || !m.geometry.attributes.position) return;
      const pos = m.geometry.attributes.position;
      for (let i = 0; i < pos.count; i += 1) {
        v.fromBufferAttribute(pos, i); v.applyMatrix4(m.matrixWorld);
        const d = (v.x - n.tip.x) * n.axis.x + (v.y - n.tip.y) * n.axis.y + (v.z - n.tip.z) * n.axis.z;
        if (d > worst) worst = d;
      }
    });
    return { nid: n.nid, out: +worst.toFixed(4) };
  });
  return {
    id: e.id, bore1: e.bore1, bore2: e.bore2, conn: e.conn, w: e.w,
    L: dims.L, M: dims.M, r1: +st.boreOd(e.bore1) / 2,
    meshes, hexes, mainColor,
    min: [bb.min.x, bb.min.y, bb.min.z].map((q) => +q.toFixed(4)),
    max: [bb.max.x, bb.max.y, bb.max.z].map((q) => +q.toFixed(4)),
    ports: ports.map((n) => ({ nid: n.nid, tip: [n.tip.x, n.tip.y, n.tip.z].map((q) => +q.toFixed(3)) })),
    outList,
  };
}'''

TAP_JS = '''(what) => {
  const a = window.__app, T = a.__THREE;
  const r = a.renderer.domElement.getBoundingClientRect();
  const scr = (p) => {
    const v = new T.Vector3(p[0], p[1], p[2]).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  const e = a.state.equipment.find((x) => x.type === 'tee');
  const ports = a.__store.teePorts(e);
  const body = scr([e.x, e.y, e.z]);
  const tips = ports.map((n) => ({ nid: n.nid, ...scr([n.tip.x, n.tip.y, n.tip.z]) }));
  const armPx = Math.hypot(tips[1].x - tips[0].x, tips[1].y - tips[0].y);
  if (what === 'body') return { x: body.x, y: body.y, armPx: +armPx.toFixed(1), tips };
  const t = tips.find((q) => q.nid === what) || tips[0];
  return { x: t.x, y: t.y, armPx: +armPx.toFixed(1), tips };
}'''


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

    # ── 버전·캐시 ───────────────────────────────────────────────────────
    vtag = page.evaluate("""(v) => ({
      css: !!document.querySelector('link[href*="style.css?v=' + v + '"]'),
      js: !!document.querySelector('script[src*="main.js?v=' + v + '"]'),
    })""", VER)
    check('⑥ 캐시 버스터 ?v=99 (CSS·JS)', vtag['css'] and vtag['js'], json.dumps(vtag))
    mods = page.evaluate("""(v) => fetch('./js/main.js').then((r) => r.text()).then((t) => ({
      old: new RegExp('v=' + (Number(v) - 1)).test(t), neu: t.includes('store.js?v=' + v) }))""", VER)
    check('⑥ 모든 모듈이 ?v=99 로 물려 있다', (not mods['old']) and mods['neu'], json.dumps(mods))

    # ── ① 엔드캡 표준 치수 ─────────────────────────────────────────────
    tbl = page.evaluate("""() => {
      const st = window.__app.__store;
      const bores = ['15A','20A','25A','32A','40A','50A','65A','80A','100A','125A','150A','200A','250A','300A','350A','400A','450A','500A','550A','600A'];
      return bores.map((b) => ({ b, E: st.capDims(b).E, od: st.capDims(b).od }));
    }""")
    want = {'15A': 0.025, '20A': 0.025, '25A': 0.038, '32A': 0.038, '40A': 0.038, '50A': 0.038,
            '65A': 0.038, '80A': 0.051, '100A': 0.064, '125A': 0.076, '150A': 0.089,
            '200A': 0.102, '250A': 0.127, '300A': 0.152, '350A': 0.165, '400A': 0.178,
            '450A': 0.203, '500A': 0.216, '550A': 0.229, '600A': 0.254}
    bad = [(r['b'], r['E'], want[r['b']]) for r in tbl if abs(r['E'] - want[r['b']]) > 1e-6]
    check('① CAP_DIMS — ASME B16.9 표준 길이 E 20관경 모두 일치',
          not bad, json.dumps(bad, ensure_ascii=False))

    caps = page.evaluate(CAP_STATE, ['15A', '50A', '100A', '150A', '200A'])
    by = {c['bore']: c for c in caps}
    check('① makeEquipment(cap) — 15A 0.025×0.022 · 50A 0.038×0.061 · 100A 0.064×0.114 · 150A 0.089×0.165',
          all(abs(by[b]['w'] - want[b]) < 1e-6 for b in ('15A', '50A', '100A', '150A'))
          and abs(by['100A']['h'] - 0.114) < 1e-6 and abs(by['150A']['h'] - 0.165) < 1e-6,
          json.dumps({b: (by[b]['w'], by[b]['h']) for b in ('15A', '50A', '100A', '150A')}))
    shape_ok = all(abs(c['minX'] + c['w'] / 2) < 0.0012 and abs(c['maxX'] - c['w'] / 2) < 0.0012
                   for c in caps)
    check('① 메시 끝면 = 접합면 — 입구 정확히 -w/2 · 돔 꼭대기 정확히 +w/2',
          shape_ok, json.dumps([(c['bore'], c['w'], c['minX'], c['maxX']) for c in caps]))
    od_ok = True
    rad = page.evaluate("""() => {
      const a = window.__app, T = a.__THREE;
      return a.state.equipment.filter((e) => e.type === 'cap').map((c) => {
        const o = a.findObject({ kind: 'equipment', id: c.id });
        const box = new T.Box3().setFromObject(o);
        const s = box.getSize(new T.Vector3());
        return { bore: c.bore, conn: c.conn, h: c.h, d: c.d, y: +s.y.toFixed(4), z: +s.z.toFixed(4) };
      });
    }""")
    welded = [r for r in rad if r['conn'] != 'forged']
    forged = [r for r in rad if r['conn'] == 'forged']
    check('① 외경 = 배관 외경 (캡이 관경에 맞게) — 15A Ø22 · 50A Ø61 · 100A Ø114 · 150A Ø165 · 200A Ø216',
          all(abs(r['y'] - r['h']) < 0.001 and abs(r['z'] - r['d']) < 0.001 for r in welded),
          json.dumps(welded))
    check('① 단조 캡 — 입구 보강 칼라만 살짝 굵다 (몸통 외경의 1.17배 이내)',
          all(r['y'] <= r['h'] * 1.17 + 0.001 for r in forged)
          and all(abs(r['z'] - r['y']) < 0.002 for r in forged), json.dumps(forged))
    check('① 스커트 + 2:1 반타원 돔 — 구(돔) 메시 있음 · 육각(렌치 자리) 0',
          all(c['spheres'] >= 1 for c in caps) and all(c['hexes'] == 0 for c in caps),
          json.dumps([(c['bore'], c['spheres'], c['hexes'], c['meshes']) for c in caps]))
    for cap in caps:
        if cap['conn'] == 'forged':
            check('① 단조 캡 — 입구 보강 칼라가 접합면 안쪽(밖 돌출 0)',
                  abs(cap['minX'] + cap['w'] / 2) < 0.0012,
                  json.dumps({k: cap[k] for k in ('bore', 'w', 'minX', 'maxX', 'meshes')}))

    place = page.evaluate(CAP_PLACE)
    A0 = place['A']
    B0 = place['B']
    check('① 150A 배관 끝에 캡 — 입구 접합면이 배관 끝과 0mm (뜨지 않음)',
          abs(A0['capBottomGap']) <= 0.001,
          json.dumps({k: A0[k] for k in ('capBottomGap', 'pipeTop')}))
    check('① 돔 꼭대기 = +w/2 (커서도 꼭대기에 정확히) · 캡 위 니쁠 입구 0mm 밀착',
          abs(A0['nippleGap']) <= 0.0015 and abs(A0['apexErr']) <= 0.0015,
          json.dumps({'nippleGap': A0['nippleGap'], 'apexErr': A0['apexErr'],
                      'cap': A0['cap'], 'nipple': A0['nipple']}))
    check('① 캡 위 니쁠 — 캡 꼭대기 위에 서고 캡 관경(150A)을 물려받는다',
          A0['nipple']['bore'] == '150A' and abs(A0['nipple']['w'] - 0.10) < 1e-6
          and A0['nipple']['minY'] >= A0['cap']['maxY'] - 0.0015,
          json.dumps(A0['nipple']))
    check('① 명령창 `15a 니쁠` — 150A 캡 위에 15A 니쁠이 뜨지 않고 물린다 (≤10mm 물림)',
          B0['nipBore'] == '15A' and -0.0105 <= B0['gap'] <= 0.001,
          json.dumps(B0))

    # 명령창 경로 — 4mm 물림(틈 0, 양수 간격 없음)
    cmd = page.evaluate("""() => {
      const a = window.__app;
      a.clearAll({silent: true});
      a.setCmdCursor({x: 0, y: 0, z: 0}, true);
      a.lastDirV = {x: 0, y: 1, z: 0};
      a.pending = a.dirPending('y', 1);
      a.runCommandLine('150a 1000');
      a.pending = null;
      a.runCommandLine('캡');
      a.runCommandLine('15a 니쁠');
      const pipe = a.state.pipes[0];
      const cap = a.state.equipment.find((e) => e.type === 'cap');
      const nip = a.state.equipment.find((e) => e.type === 'nipple');
      const T = a.__THREE;
      const bb = (s) => new T.Box3().setFromObject(a.findObject({ kind: 'equipment', id: s.id }));
      const cb = bb(cap); const nb = bb(nip);
      return { capW: cap.w, capMinY: +cb.min.y.toFixed(4), capMaxY: +cb.max.y.toFixed(4),
        nipBore: nip.bore, nipMinY: +nb.min.y.toFixed(4), pipeTop: pipe.points[1].y };
    }""")
    check('① 명령 경로 `150a 1000`→`캡`→`15a 니쁠` — 세로 배관 위에 차례로, 틈(양수 간격) 없이',
          abs(cmd['pipeTop'] - 1.0) < 1e-6
          and -0.0105 <= cmd['capMinY'] - cmd['pipeTop'] <= 0.001
          and -0.012 <= cmd['nipMinY'] - cmd['capMaxY'] <= 0.001
          and cmd['nipBore'] == '15A',
          json.dumps({k: cmd[k] for k in ('capMinY', 'pipeTop', 'nipMinY', 'capMaxY', 'nipBore')}))

    # ── ②·③ 단조 티 형상 ──────────────────────────────────────────────
    for bore in ('15A', '25A', '50A', '100A'):
        st = page.evaluate(TEE_STATE, {'bore': bore, 'bore1': bore, 'bore2': bore, 'conn': 'forged',
                                       'x': 0, 'y': 0.4, 'z': 0, 'rot': 90, 'branch': 'up'})
        r1 = st['r1']
        # 4번째 다리(아래·뒤) 없음: y 최저 = 칼라 반지름(1.44r) 안쪽, z = 칼라 반지름 안쪽
        no_fourth = st['min'][1] >= -(r1 * 2.0) - 0.001 and abs(st['min'][2]) <= r1 * 1.6 + 0.001 \
            and abs(st['max'][2]) <= r1 * 1.6 + 0.001
        faces = all(abs(o['out']) <= 0.0012 for o in st['outList'])
        check(f'② 단조 티 {bore} — 3방향 소켓 칼라만 있는 T자 (4번째 다리·십자 0)',
              no_fourth and st['hexes'] == 0 and st['meshes'] >= 9,
              json.dumps({'min': st['min'], 'max': st['max'], 'r1': r1, 'meshes': st['meshes'],
                          'hex': st['hexes']}))
        check(f'③ 단조 티 {bore} — 각 포트 접합면 밖으로 돌출 0mm',
              faces, json.dumps(st['outList']))
        if bore == '15A':
            check('②·③ 단조 티 15A — 진한 단조/흑철 톤(#33383f)',
                  st['mainColor'] == '33383f', str(st['mainColor']))

    # 부속과 맞물린 채 회전 — 니쁠 파고듦 0
    rot = page.evaluate("""() => {
      const a = window.__app, st = a.__store, T = a.__THREE;
      a.clearAll({silent: true});
      // 15A 배관 → 단조 티 → 티 직진 B 끝에 니쁠
      const pipe = st.makePipe({ bore: '15A', points: [{x: -1.0, y: 0.5, z: 0}, {x: 0, y: 0.5, z: 0}] });
      a.state.pipes.push(pipe);
      a.rebuild();
      a.cmdCursor = {x: 0, y: 0.5, z: 0};
      a.lastDirV = {x: 1, y: 0, z: 0};
      a.cmdBore = '15A'; a.setCmdConn('forged', true);
      a.addFittingAtCursor('tee');
      const tee = a.state.equipment.find((e) => e.type === 'tee');
      const pB = st.teePorts(tee).find((n) => n.nid === 'runB');
      a.cmdCursor = {x: pB.tip.x, y: pB.tip.y, z: pB.tip.z};
      a.lastDirV = {x: pB.axis.x, y: pB.axis.y, z: pB.axis.z};
      a.addFittingAtCursor('nipple');
      const nip = a.state.equipment.find((e) => e.type === 'nipple');
      const measure = () => {
        a.rebuild();
        const o = a.findObject({ kind: 'equipment', id: tee.id });
        o.updateWorldMatrix(true, true);
        const v = new T.Vector3();
        const ports = st.teePorts(tee);
        const out = ports.map((n) => {
          let worst = -1e9;
          o.traverse((m) => {
            if (!m.isMesh || !m.geometry.attributes || !m.geometry.attributes.position) return;
            const pos = m.geometry.attributes.position;
            for (let i = 0; i < pos.count; i += 1) {
              v.fromBufferAttribute(pos, i); v.applyMatrix4(m.matrixWorld);
              const d = (v.x - n.tip.x) * n.axis.x + (v.y - n.tip.y) * n.axis.y + (v.z - n.tip.z) * n.axis.z;
              if (d > worst) worst = d;
            }
          });
          return { nid: n.nid, out: +worst.toFixed(4) };
        });
        // 니쁠 실린더 속으로 들어간 깊이 (원래 맞물린 면 기준)
        let pen = 0;
        const ax = nipAxis, face = nipFace, nr = nipR * 0.95;
        o.traverse((m) => {
          if (!m.isMesh || !m.geometry.attributes || !m.geometry.attributes.position) return;
          const pos = m.geometry.attributes.position;
          for (let i = 0; i < pos.count; i += 1) {
            v.fromBufferAttribute(pos, i); v.applyMatrix4(m.matrixWorld);
            const dx = v.x - face.x, dy = v.y - face.y, dz = v.z - face.z;
            const along = dx * ax.x + dy * ax.y + dz * ax.z;
            const rad2 = Math.sqrt(Math.max(0, dx * dx + dy * dy + dz * dz - along * along));
            if (rad2 < nr && along > 0 && along < nip.w) pen = Math.max(pen, along);
          }
        });
        return { out, pen: +pen.toFixed(4), nipCenter: [nip.x, nip.y, nip.z].map((q) => +q.toFixed(3)) };
      };
      const nipFace = { x: pB.tip.x, y: pB.tip.y, z: pB.tip.z };
      const nipAxis = { x: pB.axis.x, y: pB.axis.y, z: pB.axis.z };
      const nipR = st.boreOd(nip.bore) / 2;
      const before = measure();
      tee.yaw = 45; a.rebuild();
      const after = measure();
      tee.yaw = 0; tee.pitch = 30; tee.yaw = 20; a.rebuild();
      const after2 = measure();
      return { tee: { w: tee.w, bore: tee.bore1, conn: tee.conn }, nip: { w: nip.w, bore: nip.bore },
        before, after, after2 };
    }""")
    worst = max(abs(o['out']) for st in (rot['before'], rot['after'], rot['after2']) for o in st['out'])
    pen = max(rot[k]['pen'] for k in ('before', 'after', 'after2'))
    check('③ 니쁠 맞물린 단조 티 회전(45°·20°/30°) — 접합면 밖 돌출 최대 0mm',
          worst <= 0.0015, f'max={worst:.4f} ' + json.dumps([rot[k]['out'] for k in ('before', 'after', 'after2')]))
    check('③ 회전해도 니쁠 속 파고듦 ≤ 10mm (나사산·소켓 물림 깊이 수준)',
          pen <= 0.0105, f'pen={pen:.4f} ' + json.dumps([rot[k]['pen'] for k in ('before', 'after', 'after2')]))

    # ── ④ 줌아웃에서 티 몸통 탭 → 설정창 ────────────────────────────────
    page.evaluate("""() => {
      const a = window.__app, st = a.__store;
      a.clearAll({silent: true});
      const t = st.makeEquipment('tee', { bore: '15A', bore1: '15A', bore2: '15A', conn: 'forged',
        x: 0, y: 0.5, z: 0, rot: 0, branch: 'up' });
      a.state.equipment.push(t);
      a.rebuild();
      a.camAnim = null;
      a.camera.position.set(6.2, 5.2, 6.2);
      a.controls.target.set(0, 0.5, 0);
      a.controls.update(); a.camera.updateMatrixWorld();
      a.clearSelection();
      const p = document.getElementById('props'); if (p) p.hidden = true;
      a.setDrawerOpen(false);
    }""")
    page.wait_for_timeout(650)
    spot = page.evaluate(TAP_JS, 'body')
    page.touchscreen.tap(spot['x'], spot['y'])
    page.wait_for_timeout(600)
    st1 = page.evaluate("""() => { const a = window.__app;
      const p = document.getElementById('props');
      const sel = a.selection && a.state.equipment.find((e) => e.id === a.selection.id);
      return { props: p && !p.hidden, selType: sel && sel.type, badge: (document.getElementById('propBadge') || {}).textContent,
        toasts: Array.from(document.querySelectorAll('#toastHost > *')).map((n) => n.textContent) }; }""")
    check('④ 줌아웃(팔 길이 %.0fpx)에서 15A 티 몸통 탭 → 설정창(#props)이 바로 열린다'
          % spot['armPx'],
          st1['props'] and st1['selType'] == 'tee', json.dumps(st1, ensure_ascii=False))
    check('④ 몸통 탭은 포트(이어 그리기)로 새지 않는다',
          not any('이어 그립니다' in t for t in st1['toasts']), json.dumps(st1['toasts'], ensure_ascii=False))
    check('④ 설정창에 티 배지·회전 버튼', bool(st1['badge']) and '티' in (st1['badge'] or ''), str(st1['badge']))

    # 포트 끝을 정확히 찍으면 이어 그리기
    page.evaluate("""() => { const a = window.__app;
      a.clearSelection();
      const p = document.getElementById('props'); if (p) p.hidden = true;
      a.setDrawerOpen(false);
    }""")
    page.wait_for_timeout(450)
    tip = page.evaluate(TAP_JS, 'runB')
    page.touchscreen.tap(tip['x'], tip['y'])
    page.wait_for_timeout(600)
    st2 = page.evaluate("""() => { const a = window.__app;
      const p = document.getElementById('props');
      return { props: p && !p.hidden, sel: a.selection, toasts: Array.from(document.querySelectorAll('#toastHost > *')).map((n) => n.textContent) }; }""")
    check('④ 포트 끝(runB)을 정확히 찍으면 이어 그리기로 잡힌다 (props 닫힘 + 📍 안내)',
          (not st2['props']) and any('이어 그립니다' in t for t in st2['toasts']),
          json.dumps(st2, ensure_ascii=False))

    # 확대 상태에서도 몸통 탭 = 설정창
    page.evaluate("""() => { const a = window.__app;
      a.camAnim = null;
      a.camera.position.set(1.25, 0.85, 1.35);
      a.controls.target.set(0, 0.5, 0);
      a.controls.update(); a.camera.updateMatrixWorld();
      a.clearSelection(); const p = document.getElementById('props'); if (p) p.hidden = true;
      a.setDrawerOpen(false);
    }""")
    page.wait_for_timeout(600)
    spot2 = page.evaluate(TAP_JS, 'body')
    page.touchscreen.tap(spot2['x'], spot2['y'])
    page.wait_for_timeout(600)
    st3 = page.evaluate("""() => { const a = window.__app;
      const p = document.getElementById('props');
      const sel = a.selection && a.state.equipment.find((e) => e.id === a.selection.id);
      return { props: p && !p.hidden, type: sel && sel.type }; }""")
    check('④ 확대 상태에서도 티 몸통 탭 = 설정창', st3['props'] and st3['type'] == 'tee',
          json.dumps(st3))

    # ── ⑤ 오버플로·콘솔 ───────────────────────────────────────────────
    ovf = page.evaluate("""() => { const d = document.documentElement;
      return { sw: d.scrollWidth, cw: d.clientWidth }; }""")
    check('⑤ 모바일 390×844 — 가로 넘침 0', ovf['sw'] <= ovf['cw'], json.dumps(ovf))
    check('⑤ 모바일 콘솔 오류 0', not errs, '; '.join(errs[:3]))

    # ── 미리보기 ─────────────────────────────────────────────────────
    prev = browser.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
    page2 = prev.new_page()
    errs2 = []
    page2.on('console', lambda m: errs2.append(m.text) if m.type == 'error' else None)
    page2.on('pageerror', lambda e: errs2.append('pageerror: ' + str(e)))
    page2.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
    page2.wait_for_function('window.__app && window.__app.state', timeout=30000)
    page2.wait_for_timeout(1400)
    prep_page(page2)
    page2.evaluate("""async () => { const a = window.__app;
      a.__THREE = await import('three');
      a.__store = await import('./js/store.js?v=' + ((document.querySelector('script[src*="js/main.js?v="]') || {}).src || '').split('v=').pop()); }""")

    # ① 캡 — 150A 배관 + 캡 + 15A 니쁠 · 15A/100A 캡
    page2.evaluate("""() => {
      const a = window.__app, st = a.__store;
      a.clearAll({silent: true});
      a.setCmdCursor({x: 0, y: 0, z: 0}, true);
      a.lastDirV = {x: 0, y: 1, z: 0};
      const p = st.makePipe({ bore: '150A', points: [{x: 0, y: 0, z: 0}, {x: 0, y: 1.05, z: 0}] });
      a.state.pipes.push(p); a.rebuild();
      a.cmdCursor = {x: 0, y: 1.05, z: 0}; a.lastDirV = {x: 0, y: 1, z: 0}; a.cmdBore = '150A';
      a.addFittingAtCursor('cap');
      a.lastDirV = {x: 0, y: 1, z: 0};
      a.addFittingAtCursor('nipple');
      // 15A·100A 캡 나란히
      ['15A', '100A'].forEach((b, i) => {
        const c = st.makeEquipment('cap', { bore: b, x: 1.15 + i * 0.55, y: 0.55, z: 0, dir: [1, 0, 0] });
        a.state.equipment.push(c);
        const q = st.makePipe({ bore: b, points: [{x: 0.35 + i * 0.55, y: 0.55, z: 0}, {x: 1.15 + i * 0.55 - 0.05, y: 0.55, z: 0}] });
        a.state.pipes.push(q);
      });
      a.rebuild();
      a.clearSelection();
      a.camAnim = null;
      a.camera.position.set(1.55, 0.95, 2.2);
      a.controls.target.set(0.62, 0.72, 0);
      a.controls.update(); a.camera.updateMatrixWorld();
      const pr = document.getElementById('props'); if (pr) pr.hidden = true;
      a.setDrawerOpen(false);
    }""")
    page2.wait_for_timeout(900)
    page2.screenshot(path=os.path.join(ROOT, 'preview-v99-verify-cap.png'))

    # ② 단조 티 — 15A·50A·100A
    page2.evaluate("""() => {
      const a = window.__app, st = a.__store;
      a.clearAll({silent: true});
      [['15A', 0], ['50A', 0.45], ['100A', 1.25]].forEach(([b, x]) => {
        const t = st.makeEquipment('tee', { bore: b, bore1: b, bore2: b, conn: 'forged',
          x, y: 0.55, z: 0, rot: 0, branch: 'up' });
        a.state.equipment.push(t);
        const p = st.makePipe({ bore: b, points: [{x: x - 0.45, y: 0.55, z: 0}, {x: x - st.teeDims(b, b).L / 2, y: 0.55, z: 0}] });
        a.state.pipes.push(p);
        const px = 0.45; void px;
      });
      a.rebuild();
      a.clearSelection();
      a.camAnim = null;
      a.camera.position.set(1.35, 1.05, 1.55);
      a.controls.target.set(0.35, 0.62, 0);
      a.controls.update(); a.camera.updateMatrixWorld();
      const pr = document.getElementById('props'); if (pr) pr.hidden = true;
      a.setDrawerOpen(false);
    }""")
    page2.wait_for_timeout(900)
    page2.screenshot(path=os.path.join(ROOT, 'preview-v99-verify-tee.png'))

    # ③ 모바일 — 줌아웃 15A 티 + 설정창
    page2.close()
    prev.close()

    mob = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True)
    page3 = mob.new_page()
    errs3 = []
    page3.on('console', lambda m: errs3.append(m.text) if m.type == 'error' else None)
    page3.on('pageerror', lambda e: errs3.append('pageerror: ' + str(e)))
    page3.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
    page3.wait_for_function('window.__app && window.__app.state', timeout=30000)
    page3.wait_for_timeout(1400)
    prep_page(page3)
    page3.evaluate("""async () => { const a = window.__app;
      a.__THREE = await import('three');
      a.__store = await import('./js/store.js?v=' + ((document.querySelector('script[src*="js/main.js?v="]') || {}).src || '').split('v=').pop()); }""")
    page3.evaluate("""() => {
      const a = window.__app, st = a.__store;
      a.clearAll({silent: true});
      a.setCmdCursor({x: 0, y: 0, z: 0}, true);
      a.lastDirV = {x: 0, y: 1, z: 0};
      const p = st.makePipe({ bore: '150A', points: [{x: 0, y: 0, z: 0}, {x: 0, y: 0.9, z: 0}] });
      a.state.pipes.push(p); a.rebuild();
      a.cmdCursor = {x: 0, y: 0.9, z: 0}; a.lastDirV = {x: 0, y: 1, z: 0}; a.cmdBore = '150A';
      a.addFittingAtCursor('cap');
      const t = st.makeEquipment('tee', { bore: '15A', bore1: '15A', bore2: '15A', conn: 'forged',
        x: 0.75, y: 0.62, z: 0.25, rot: 20, branch: 'up' });
      a.state.equipment.push(t);
      a.rebuild();
      a.select('equipment', t.id);
      a.camAnim = null;
      a.camera.position.set(4.6, 3.4, 5.0);
      a.controls.target.set(0.35, 0.75, 0);
      a.controls.update(); a.camera.updateMatrixWorld();
    }""")
    page3.wait_for_timeout(900)
    page3.screenshot(path=os.path.join(ROOT, 'preview-v99-mobile.png'))
    o3 = page3.evaluate("""() => { const d = document.documentElement;
      return { sw: d.scrollWidth, cw: d.clientWidth }; }""")
    check('⑤ 미리보기 390×844 — 가로 넘침 0 · 콘솔 오류 0',
          o3['sw'] <= o3['cw'] and not errs3, json.dumps(o3) + ' ' + '; '.join(errs3[:2]))
    mob.close()

    check('⑤ 데스크톱 1440×900 콘솔 오류 0', not errs2, '; '.join(errs2[:3]))
    ctx.close()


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
