#!/usr/bin/env python3
"""v94 검증 — 이지배관 v1.0.6 (7가지) · Playwright 실브라우저.

 ① 🧭 45° 조이스틱 단순화 — 서브 바(위45°·아래45°·수평45°)·대각 화살표 변환 제거,
     상·하·좌·우·앞·뒤 + `45°` 토글만
 ② 🎯 엘보 선택 시 커서·방향 — 엘보 중심이 아니라 **출구 끝면(outDir)**, 이어 그린 배관이
     엘보를 파고들지 않는다(90°·45°)
 ③ ◜ 45° 꺾임 — 직전 배관 방향을 이어받아 **바깥 45°** 로만 꺾이고, 엘보 출구 면 법선 =
     새 배관 방향(비틀림 0)
 ④ 🔍 확대해서 그릴 때 자동 축소 방지 — 커서가 화면 안이면 카메라 그대로, 밖이면 같은 거리로 이동
 ⑤ 🔩 소켓(니쁠) 노즐·니쁠 부속 → 연결 방식 `단조` 자동, 단조 밸브는 플랜지 판 없이
 ⑥ 🛡️ 안전밸브 형상 보완(하부 입구 → 보울 + 측면 토출 → 본넷 → 스프링 커버 → 캡) +
     측면 토출 플랜지 포트(3D 터치·속성창 「📍 토출」)
 ⑦ ⏲️ 압력계 vs 온도계 분리 — 부속 목록·끼워넣기·명령창, 3D 형상 차별화(압력계는 세운 다이얼)
"""
import functools
import http.server
import math
import json
import os
import socketserver
import threading
import time

from playwright.sync_api import sync_playwright

PORT = 8798
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = '95'
results = []
T0 = [0.0]


def check(name, ok, detail=''):
    if not T0[0]:
        T0[0] = time.time()
    results.append((name, bool(ok), detail))
    print(f'[{time.time() - T0[0]:6.1f}s] ' + ('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


# ── 페이지 안에서 쓰는 조각들 ───────────────────────────────────────────
PAD_INFO = '''() => {
  const a = window.__app;
  const row = document.querySelector('#padDiagRow');
  const dirs = [...document.querySelectorAll('#dirPad [data-dir]')].map((b) => b.textContent.trim());
  a.setDiag45(false, true);
  const off = [...document.querySelectorAll('#dirPad [data-dir]')].map((b) => b.textContent.trim());
  a.setDiag45(true, true);
  const on = [...document.querySelectorAll('#dirPad [data-dir]')].map((b) => b.textContent.trim());
  const d45 = document.querySelector('#pad45');
  const kb = document.querySelector('#kbDiag45');
  const rowBox = row ? getComputedStyle(row).display : null;
  a.setDiag45(false, true);
  return {
    hasRow: !!row, rowDisplay: rowBox, diagBtns: document.querySelectorAll('[data-diag]').length,
    dirs, off, on, pad45: d45 ? d45.textContent.trim() : null,
    pad45Active: d45 ? d45.classList.contains('active') : null,
    kb: kb ? kb.textContent.trim() : null,
  };
}'''

ELBOW_AIM = '''(kind) => {
  const a = window.__app;
  const st = a.__store;
  const e = a.state.equipment.find((x) => x.type === (kind === '45' ? 'elbow45' : 'elbow'));
  if (!e) return null;
  a.select('equipment', e.id);
  const faces = st.equipConnectFaces(e);
  const legA = faces.find((f) => f.nid === 'legA');
  const legB = faces.find((f) => f.nid === 'legB');
  const c = a.cmdCursor;
  const dOut = Math.hypot(c.x - legB.tip.x, c.y - legB.tip.y, c.z - legB.tip.z);
  const dIn = Math.hypot(c.x - legA.tip.x, c.y - legA.tip.y, c.z - legA.tip.z);
  const axis = { x: 0, y: 0, z: 0 };
  axis[a.cmdAxis] = a.cmdSign;
  const dAxis = Math.hypot(axis.x - e.outDir[0], axis.y - e.outDir[1], axis.z - e.outDir[2]);
  const ld = a.lastDirV || { x: 0, y: 0, z: 0 };
  const dLast = Math.hypot(ld.x - e.outDir[0], ld.y - e.outDir[1], ld.z - e.outDir[2]);
  return {
    type: e.type, outDir: e.outDir, inDir: e.inDir,
    dOut: +dOut.toFixed(3), dIn: +dIn.toFixed(3),
    centerDist: +Math.hypot(c.x - e.x, c.y - e.y, c.z - e.z).toFixed(3),
    dAxis: +dAxis.toFixed(3), dLast: +dLast.toFixed(3),
    cursor: [c.x, c.y, c.z], face: [legB.tip.x, legB.tip.y, legB.tip.z],
  };
}'''

ELBOW_CONTINUE = '''() => {
  const a = window.__app;
  const st = a.__store;
  const pipes = a.state.pipes;
  const e = a.state.equipment.find((x) => x.type === 'elbow' || x.type === 'elbow45');
  const faces = st.equipConnectFaces(e);
  const legB = faces.find((f) => f.nid === 'legB');
  const p = pipes[pipes.length - 1];
  const q = p.points;
  const s = q[0];
  const s2 = q[1] || q[0];
  const L = Math.hypot(s2.x - s.x, s2.y - s.y, s2.z - s.z) || 1;
  const u = { x: (s2.x - s.x) / L, y: (s2.y - s.y) / L, z: (s2.z - s.z) / L };
  const dot = u.x * legB.axis.x + u.y * legB.axis.y + u.z * legB.axis.z;
  return {
    gap: +Math.hypot(s.x - legB.tip.x, s.y - legB.tip.y, s.z - legB.tip.z).toFixed(4),
    dot: +dot.toFixed(4), len: +L.toFixed(3),
  };
}'''

DIAG_INFO = '''() => {
  const a = window.__app;
  const pipes = a.state.pipes;
  const e = a.state.equipment.filter((x) => x.type === 'elbow' || x.type === 'elbow45').pop();
  if (!e || pipes.length < 1) return null;
  const p = pipes[pipes.length - 1];
  const q = p.points;
  const s = q[0], s2 = q[1] || q[0];
  const L = Math.hypot(s2.x - s.x, s2.y - s.y, s2.z - s.z) || 1;
  const u = { x: (s2.x - s.x) / L, y: (s2.y - s.y) / L, z: (s2.z - s.z) / L };
  const dot = u.x * e.outDir[0] + u.y * e.outDir[1] + u.z * e.outDir[2];
  // inDir = 엘보 중심에서 **들어오는 배관 쪽**을 보는 방향 → 배관의 진행 방향은 −inDir
  const ang = (180 - Math.acos(Math.max(-1, Math.min(1,
    u.x * e.inDir[0] + u.y * e.inDir[1] + u.z * e.inDir[2]))) * 180 / Math.PI);
  return { type: e.type, outDir: e.outDir, inDir: e.inDir, pipeDir: [u.x, u.y, u.z],
           dot: +dot.toFixed(4), bend: +ang.toFixed(2) };
}'''

CAM_STATE = '''() => {
  const a = window.__app;
  const T = a.__THREE;
  const band = a.visibleBand();
  const rr = a.renderer.domElement.getBoundingClientRect();
  const v = new T.Vector3(a.cmdCursor.x, a.cmdCursor.y, a.cmdCursor.z).project(a.camera);
  const px = rr.left + (v.x * 0.5 + 0.5) * rr.width;
  const py = rr.top + (-v.y * 0.5 + 0.5) * rr.height;
  return {
    dist: +a.camera.position.distanceTo(a.controls.target).toFixed(3),
    camAnim: !!a.camAnim,
    px: Math.round(px), py: Math.round(py),
    band: band ? [Math.round(band.top), Math.round(band.bottom), Math.round(rr.left), Math.round(rr.right)] : null,
  };
}'''

SV_INFO = '''() => {
  const a = window.__app;
  const st = a.__store;
  const e = a.state.equipment.find((x) => x.type === 'safety_valve');
  if (!e) return null;
  const obj = a.findObject({ kind: 'equipment', id: e.id });
  const T = a.__THREE;
  const yBot = e.y - e.h / 2, yTop = e.y + e.h / 2;
  let plates = 0, lowestPlate = null, topMesh = -1e9, midLower = 0;
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const b = new T.Box3().setFromObject(o);
    if (b.max.y > topMesh) topMesh = b.max.y;
    if (o.userData && o.userData.flange) {
      plates += 1;
      const cy = (b.min.y + b.max.y) / 2;
      if (!lowestPlate || cy < lowestPlate.y) lowestPlate = { y: +cy.toFixed(3), bottom: +b.min.y.toFixed(3), R: +o.userData.flange.R.toFixed(3) };
    }
  });
  const faces = st.equipConnectFaces(e);
  const inlet = faces.find((f) => f.nid === 'inlet');
  const outlet = faces.find((f) => f.nid === 'outlet');
  // 보울(공 모양 몸통) 메시 — 구 지오메트리
  let bowl = null;
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const g = o.geometry;
    if (g && g.type === 'SphereGeometry') {
      const b = new T.Box3().setFromObject(o);
      bowl = { cy: +((b.min.y + b.max.y) / 2).toFixed(3), w: +(b.max.x - b.min.x).toFixed(3) };
    }
  });
  return {
    h: e.h, y: e.y, yBot: +yBot.toFixed(3), yTop: +yTop.toFixed(3),
    plates, lowestPlate, topMesh: +topMesh.toFixed(3), bowl,
    faces: faces.map((f) => ({ nid: f.nid, label: f.label, tip: f.tip, axis: f.axis })),
    inletGap: inlet ? +Math.abs(inlet.tip.y - yBot).toFixed(4) : null,
    outletTip: outlet ? outlet.tip : null,
    outletAxis: outlet ? outlet.axis : null,
  };
}'''

GAUGE_INFO = '''(type) => {
  const a = window.__app;
  const e = a.state.equipment.filter((x) => x.type === type).pop();
  if (!e) return null;
  const obj = a.findObject({ kind: 'equipment', id: e.id });
  const T = a.__THREE;
  // 다이얼(가장 큰 원판) 중심·법선 — 원기둥 지오메트리 중 반지름이 가장 큰 것
  let best = null;
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const g = o.geometry;
    if (!g || !/CylinderGeometry/.test(g.type)) return;
    const par = g.parameters || {};
    const r = par.radiusTop || 0;
    if (!best || r > best.r) {
      const b = new T.Box3().setFromObject(o);
      const c = b.getCenter(new T.Vector3());
      // 원기둥 축 = 가장 얇은 축
      const size = b.getSize(new T.Vector3());
      const axis = size.x <= size.y && size.x <= size.z ? 'x' : (size.z <= size.x && size.z <= size.y ? 'z' : 'y');
      best = { r: +r.toFixed(3), c: [c.x, c.y, c.z], axis, size: [size.x, size.y, size.z] };
    }
  });
  const mount = [e.x, e.y, e.z];
  const n = e.normal || null;
  const dialUp = best ? (best.axis === 'y' ? 1 : 0) : null;   // 1 = 눕힌 다이얼(면이 위)
  return {
    type: e.type, mount, normal: n, dial: best, dialAxis: best ? best.axis : null,
    dialAbove: best ? +(best.c[1] - e.y).toFixed(3) : null,
    pressure: obj.userData && obj.userData.pressure ? obj.userData.pressure : null,
  };
}'''



FRAME = """() => {
  // 미리보기용 화면 맞춤 — 지금 그린 것들이 한 화면에 보기 좋게 들어오게(자동 추적은 하지 않는다).
  const a = window.__app;
  const T = a.__THREE;
  const box = new T.Box3();
  a.root.traverse((o) => { if (o.isMesh && o.visible) box.expandByObject(o); });
  if (box.isEmpty()) return;
  const c = box.getCenter(new T.Vector3());
  const size = box.getSize(new T.Vector3());
  const d = Math.max(2.6, Math.max(size.x, size.y, size.z) * 2.0 + 1.8);
  a.camAnim = null;
  a.camera.position.set(c.x + d * 0.62, c.y + d * 0.52, c.z + d * 0.70);
  a.controls.target.set(c.x, c.y, c.z);
  a.controls.update();
  a.camera.updateMatrixWorld();
  // 화면 구석의 X·Y·Z 축 글자(스프라이트)는 미리보기에서 가린다
  a.scene.traverse((o) => { if (o.isSprite) o.visible = false; });
}"""


def dismiss(page, rounds=3):
    for _ in range(rounds):
        if page.evaluate("() => !document.querySelector('#modalRoot').hidden"):
            page.evaluate("""() => { const btns = [...document.querySelectorAll('#modalActions button')];
              const x = btns.find((q) => /건너뛰기|나중에/.test(q.textContent)) || btns[0]; if (x) x.click(); }""")
            page.wait_for_timeout(280)
        else:
            return


def run(page, cmd, wait=260):
    page.evaluate("(c) => window.__app.runCommandLine(c)", cmd)
    page.wait_for_timeout(wait)


def fresh(page, cursor=None):
    c = cursor or {'x': 0, 'y': 0.6, 'z': 0}
    page.evaluate("""(c) => { const a = window.__app; a.clearAll({silent: true});
      a.setCmdCursor(c, true); a.setCmdBore('100A', true); a.lastDirV = null; a.pending = null;
      a.clearSelection(); }""", c)
    page.wait_for_timeout(220)


def main():
    srv = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    with sync_playwright() as p:
        b = p.chromium.launch()
        # ── 모바일 390×844 ───────────────────────────────────────────────
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True)
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(900)
        page.evaluate("""async () => { const a = window.__app;
          a.__THREE = await import('three');
          a.__store = await import('./js/store.js?v=95'); }""")
        dismiss(page)

        # 캐시 버스터 — 특정 번호에 묶지 않고 "CSS·JS가 같은 번호"인지로 본다(배포마다 올라간다).
        vtag = page.evaluate("""() => {
          const l = document.querySelector('link[href*="style.css?v="]');
          const sc = document.querySelector('script[src*="main.js?v="]');
          return { cv: l ? l.getAttribute('href').split('v=')[1] : null,
                   jv: sc ? sc.getAttribute('src').split('v=')[1] : null };
        }""")
        check('캐시 버스터 — CSS·JS 같은 ?v=', bool(vtag['cv']) and vtag['cv'] == vtag['jv'], json.dumps(vtag))

        # ── ① 45° 조이스틱 단순화 ───────────────────────────────────────
        pad = page.evaluate(PAD_INFO)
        check('① 45° 서브 바(#padDiagRow)가 없다', pad['hasRow'] is False, json.dumps(pad, ensure_ascii=False)[:160])
        check('① 대각 화살표 변환 버튼([data-diag]) 0개', pad['diagBtns'] == 0, f"n={pad['diagBtns']}")
        check('① 방향 버튼은 45° 켜도 ←→앞뒤 그대로다',
              pad['off'] == pad['on'] and pad['on'][:6] == ['←', '↑', '→', '앞', '↓', '뒤'],
              f"{pad['off']} → {pad['on']}")
        check('① 45° 토글 버튼 하나로 켜고 끈다', pad['pad45'] == '45°', str(pad['pad45']))
        check('① 키보드 1줄 바 45° 칩 = 90° ↔ 45°', pad['kb'] in ('90°', '45°'), str(pad['kb']))
        # 실제 토글 클릭
        page.click('#pad45')
        page.wait_for_timeout(250)
        on = page.evaluate("() => ({ on: window.__app.diag45, mode: window.__app.diagMode,"
                           " cls: document.querySelector('#pad45').classList.contains('active') })")
        page.click('#pad45')
        page.wait_for_timeout(250)
        off = page.evaluate("() => ({ on: window.__app.diag45 })")
        check('① [45°] 버튼을 누르면 켜지고 다시 누르면 90°', on['on'] is True and on['mode'] == 'up'
              and on['cls'] is True and off['on'] is False, json.dumps({'on': on, 'off': off}, ensure_ascii=False))
        # 45° 방향 버튼 → 45° 경사로 그려진다
        fresh(page, {'x': 0, 'y': 0.3, 'z': 0})
        page.evaluate("""() => { const a = window.__app; a.setDirFrame('plan', true); a.setDiag45(true, true);
          a.pending = a.dirPending('x', 1); a.padDraw(a.pending, 1.0); }""")
        page.wait_for_timeout(300)
        seg45 = page.evaluate("""() => { const q = window.__app.state.pipes[0].points;
          const L = Math.hypot(q[1].x - q[0].x, q[1].y - q[0].y, q[1].z - q[0].z);
          return { dx: +(q[1].x - q[0].x).toFixed(3), dy: +(q[1].y - q[0].y).toFixed(3),
                   dz: +(q[1].z - q[0].z).toFixed(3), L: +L.toFixed(3) }; }""")
        check('① 45° 켜고 → 를 누르면 45° 오르는 경사(0.707·0.707)',
              abs(seg45['dx'] - 0.707) < 0.01 and abs(seg45['dy'] - 0.707) < 0.01
              and abs(seg45['dz']) < 0.005 and abs(seg45['L'] - 1.0) < 0.02, json.dumps(seg45))
        page.evaluate("() => window.__app.setDiag45(false, true)")
        page.evaluate(FRAME)
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(ROOT, 'preview-v94-pad.png'))

        # ── ② 엘보 선택 — 커서가 출구 끝면 ─────────────────────────────
        fresh(page, {'x': 0, 'y': 0.5, 'z': 0})
        page.evaluate("() => window.__app.setDiag45(false, true)")
        run(page, '오른쪽 1000')
        run(page, '위로 1000', 420)
        aim = page.evaluate(ELBOW_AIM, '90')
        check('② 90° 엘보를 고르면 커서가 출구 끝면(0.000m)',
              aim and aim['dOut'] < 0.002 and aim['dIn'] > 0.05,
              json.dumps(aim, ensure_ascii=False))
        check('② 커서가 엘보 중심이 아니다', aim and aim['centerDist'] > 0.08, f"center={aim and aim['centerDist']}")
        check('② 방향이 outDir 그대로 (lastDirV·cmdAxis·cmdSign)',
              aim and aim['dLast'] < 0.01 and aim['dAxis'] < 0.01,
              f"dLast={aim and aim['dLast']} dAxis={aim and aim['dAxis']}")
        run(page, '500', 420)
        cont = page.evaluate(ELBOW_CONTINUE)
        check('② 이어 그린 배관이 엘보 출구 면에서 0.000m · 같은 방향(파고듦 없음)',
              cont and cont['gap'] < 0.002 and cont['dot'] > 0.999 and abs(cont['len'] - 0.5) < 0.02,
              json.dumps(cont))
        page.evaluate(FRAME)
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(ROOT, 'preview-v94-elbow-aim.png'))
        # 45° 엘보도 같은 규칙
        fresh(page, {'x': 0, 'y': 0.5, 'z': 0})
        run(page, '오른쪽 1000')
        page.evaluate("() => window.__app.setDiagMode('up')")
        run(page, '45도 위로 800', 420)
        aim45 = page.evaluate(ELBOW_AIM, '45')
        check('② 45° 엘보도 커서 = 출구 면 · 방향 = outDir',
              aim45 and aim45['dOut'] < 0.002 and aim45['dLast'] < 0.01,
              json.dumps(aim45, ensure_ascii=False))
        page.evaluate("() => window.__app.setDiag45(false, true)")

        # ── ③ 45° 꺾임 — 바깥 45° · 비틀림 0 ──────────────────────────
        fresh(page, {'x': 0, 'y': 0.35, 'z': 0})
        page.evaluate("""() => { const a = window.__app; a.setDirFrame('plan', true); a.setDiagMode('up');
          a.pending = a.dirPending('x', 1); a.padDraw(a.pending, 1.0); }""")
        page.wait_for_timeout(280)
        page.evaluate("""() => { const a = window.__app;
          a.setDiagMode('up'); a.pending = a.dirPending('z', 1); a.padDraw(a.pending, 1.0); }""")
        page.wait_for_timeout(320)
        d1 = page.evaluate(DIAG_INFO)
        check('③ 45° 에서 방향을 바꾸면 45° 엘보가 서고 꺾임이 정확히 45°',
              d1 and d1['type'] == 'elbow45' and abs(d1['bend'] - 45) < 1.0, json.dumps(d1, ensure_ascii=False))
        check('③ 새 배관 방향 = 엘보 출구 면 법선 (비틀림 0)', d1 and abs(d1['dot'] - 1.0) < 0.002,
              f"dot={d1 and d1['dot']}")
        # 세 번째 꺾임 — 반대쪽 방향(←)으로도 바깥 45° 로만 꺾인다
        page.evaluate("""() => { const a = window.__app;
          a.setDiagMode('up'); a.pending = a.dirPending('x', -1); a.padDraw(a.pending, 0.8); }""")
        page.wait_for_timeout(320)
        d2 = page.evaluate(DIAG_INFO)
        check('③ 다른 방향으로 꺾어도 45° · 비틀림 0',
              d2 and d2['type'] == 'elbow45' and abs(d2['bend'] - 45) < 1.0 and abs(d2['dot'] - 1.0) < 0.002,
              json.dumps(d2, ensure_ascii=False))
        page.evaluate(FRAME)
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(ROOT, 'preview-v94-diag45.png'))
        page.evaluate("() => window.__app.setDiag45(false, true)")

        # ── ④ 확대 중 자동 축소 방지 ──────────────────────────────────
        fresh(page, {'x': 0, 'y': 0.6, 'z': 0})
        page.evaluate("""() => { const a = window.__app; const T = a.__THREE;
          a.camera.position.set(2.4, 2.0, 2.6); a.controls.target.set(0, 0.6, 0);
          a.controls.update(); a.camera.updateMatrixWorld(); }""")
        page.wait_for_timeout(300)
        c0 = page.evaluate(CAM_STATE)
        run(page, '오른쪽 800', 420)          # 커서가 화면 안에 그대로 있는 짧은 배관
        c1 = page.evaluate(CAM_STATE)
        check('④ 확대해 놓고 짧게 그리면 카메라가 줌아웃하지 않는다',
              abs(c1['dist'] - c0['dist']) < 0.02 and c1['camAnim'] is False,
              f"dist {c0['dist']} → {c1['dist']} anim={c1['camAnim']}")
        # 커서가 화면 밖으로 — 같은 거리로만 따라간다
        run(page, '오른쪽 6000', 900)
        page.wait_for_timeout(700)
        c2 = page.evaluate(CAM_STATE)
        inBand = c2['band'] and c2['band'][0] <= c2['py'] <= c2['band'][1]
        check('④ 커서가 화면 밖으로 나가면 같은 확대 배율(거리) 그대로 커서 쪽으로만 따라간다',
              abs(c2['dist'] - c1['dist']) < 0.05 and inBand,
              f"dist {c1['dist']} → {c2['dist']} py={c2['py']} band={c2['band']}")
        page.screenshot(path=os.path.join(ROOT, 'preview-v94-cam.png'))

        # ── ⑤ 소켓 노즐·니쁠 → 단조 자동 ────────────────────────────────
        sock = page.evaluate("""() => {
          const a = window.__app; const st = a.__store;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.6, z: 0}, true);
          a.setCmdBore('80A', true); a.lastDirV = null; a.setCmdConn('none', true);
          a.runCommandLine('탱크');
          const tk = a.state.equipment.find((e) => e.type === 'tank');
          const n = st.equipNozzles(tk)[0];
          st.setTankNozzle(tk, n.nid, { conn: 'socket' });
          a.rebuild();
          a.select('equipment', tk.id);
          a.nozContinue(n.nid);
          const connAfterNoz = a.cmdConn;
          a.addFittingAtCursor('ball');
          const ball = a.state.equipment.filter((e) => e.type === 'ball').pop();
          const obj = a.findObject({ kind: 'equipment', id: ball.id });
          let plates = 0;
          obj.traverse((o) => { if (o.isMesh && o.userData && o.userData.flange) plates += 1; });
          const faces = st.equipConnectFaces(ball);
          const n2 = st.equipNozzles(a.state.equipment.find((e) => e.id === tk.id))[0];
          const dists = faces.map((f) => Math.hypot(f.tip.x - n2.tip.x, f.tip.y - n2.tip.y, f.tip.z - n2.tip.z));
          const inFace = { d: Math.min(...dists) };
          return { connAfterNoz, ballConn: ball.conn, cmdConn: a.cmdConn, plates,
                   sealGap: +inFace.d.toFixed(4), bore: ball.bore, nozzleBore: n2.bore };
        }""")
        check('⑤ 소켓(니쁠) 노즐을 잡으면 연결 방식이 단조로 이어받는다',
              sock['connAfterNoz'] == 'forged', json.dumps(sock, ensure_ascii=False))
        check('⑤ 그 끝에 단 볼밸브도 단조형 — 플랜지 판 0장',
              sock['ballConn'] == 'forged' and sock['plates'] == 0, f"conn={sock['ballConn']} plates={sock['plates']}")
        check('⑤ 단조 밸브가 노즐 끝에 0.000m로 앉는다', sock['sealGap'] < 0.002, f"gap={sock['sealGap']}")
        nip = page.evaluate("""() => {
          const a = window.__app;
          a.setCmdConn('none', true);
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true);
          a.lastDirV = null; a.runCommandLine('오른쪽 800'); a.runCommandLine('니쁠');
          const np = a.state.equipment.find((e) => e.type === 'nipple');
          a.setCmdConn('none', true);
          a.select('equipment', np.id);
          const c1 = a.cmdConn;
          a.clearSelection();
          return { conn: c1, type: np.type };
        }""")
        check('⑤ 니쁠 부속을 고르면 다음 연결 방식이 단조', nip['conn'] == 'forged', json.dumps(nip))
        page.evaluate(FRAME)
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(ROOT, 'preview-v94-socket.png'))

        # ── ⑥ 안전밸브 형상 · 측면 토출 포트 ──────────────────────────
        fresh(page, {'x': 0, 'y': 0.0, 'z': 0})
        page.evaluate("() => { const a = window.__app; a.setCmdBore('50A', true); a.runCommandLine('50a 위로 800'); }")
        page.wait_for_timeout(400)
        page.evaluate("(t) => window.__app.addFittingAtCursor(t)", 'safety_valve')
        page.wait_for_timeout(600)
        sv = page.evaluate(SV_INFO)
        check('⑥ 입구 플랜지 바닥면 = 부속 아래 끝(−H/2) — 바닥에 판이 겹쳐 뜨지 않는다',
              sv and abs(sv['lowestPlate']['bottom'] - sv['yBot']) < 0.003,
              f"lowest={sv and sv['lowestPlate']} yBot={sv and sv['yBot']}")
        check('⑥ 둥근 주물 몸통(보울)이 있다', sv and sv['bowl'] and sv['bowl']['w'] > 0.05,
              json.dumps(sv['bowl'] if sv else None))
        check('⑥ 상단 캡까지가 부속 높이와 같다(위로 솟은 스프링 커버+캡)',
              sv and sv['topMesh'] <= sv['yTop'] + 0.06 and sv['topMesh'] > sv['yTop'] - 0.12,
              f"top={sv and sv['topMesh']} yTop={sv and sv['yTop']}")
        check('⑥ 접합면 2곳 = 아래 입구 + 옆 토출 (상단 캡은 포트 아님)',
              sv and len(sv['faces']) == 2
              and [f['nid'] for f in sv['faces']] == ['inlet', 'outlet']
              and sv['faces'][0]['label'] == '아래' and sv['faces'][1]['label'] == '토출',
              json.dumps(sv['faces'] if sv else None, ensure_ascii=False))
        check('⑥ 입구 면이 부속 아래 끝에 정확히', sv and sv['inletGap'] < 0.002, f"gap={sv and sv['inletGap']}")
        # 속성창 버튼
        props = page.evaluate("""() => {
          const a = window.__app;
          const e = a.state.equipment.find((x) => x.type === 'safety_valve');
          a.select('equipment', e.id);
          const btns = [...document.querySelectorAll('#props [data-act="port"]')].map((b) => b.textContent.trim());
          const over = document.querySelector('#props').scrollWidth - document.querySelector('#props').clientWidth;
          return { btns, over };
        }""")
        check('⑥ 속성창 「접합면 · 이어 그리기」에 📍 아래 · 📍 토출 두 버튼',
              len(props['btns']) == 2 and '토출' in props['btns'][0] + props['btns'][1]
              and '아래' in props['btns'][0] + props['btns'][1], json.dumps(props, ensure_ascii=False))
        check('⑥ 속성창 가로 넘침 0', props['over'] <= 0, f"over={props['over']}")
        # 📍 토출 버튼 → 커서가 토출 면으로 + 이어 그리기
        page.evaluate("""() => { const a = window.__app; a.setDiag45(false, true); a.pending = null;
          const b = [...document.querySelectorAll('#props [data-act="port"]')]
          .find((x) => /토출/.test(x.textContent)); b.click(); }""")
        page.wait_for_timeout(500)
        cont2 = page.evaluate("""() => { const a = window.__app;
          const c = a.cmdCursor; const e = a.state.equipment.find((x) => x.type === 'safety_valve');
          const before = a.state.pipes.length;
          return { cursor: [c.x, c.y, c.z], e: [e.x, e.y, e.z], pipes: before }; }""")
        run(page, '600', 450)
        from_out = page.evaluate("""() => { const a = window.__app; const st = a.__store;
          const e = a.state.equipment.find((x) => x.type === 'safety_valve');
          const out = st.equipConnectFaces(e).find((f) => f.nid === 'outlet');
          const p = a.state.pipes[a.state.pipes.length - 1]; const q = p.points;
          const L = Math.hypot(q[1].x - q[0].x, q[1].y - q[0].y, q[1].z - q[0].z) || 1;
          const u = { x: (q[1].x - q[0].x) / L, y: (q[1].y - q[0].y) / L, z: (q[1].z - q[0].z) / L };
          return { gap: +Math.hypot(q[0].x - out.tip.x, q[0].y - out.tip.y, q[0].z - out.tip.z).toFixed(4),
                   dot: +(u.x * out.axis.x + u.y * out.axis.y + u.z * out.axis.z).toFixed(3), len: +L.toFixed(3) }; }""")
        check('⑥ 📍 토출 로 이어 그린 배관 — 토출 면에서 0.000m · 토출 축 방향',
              from_out['gap'] < 0.003 and from_out['dot'] > 0.999, json.dumps(from_out))
        page.evaluate(FRAME)
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(ROOT, 'preview-v94-safety.png'))
        # 3D에서 옆 토출 플랜지를 톡 누르면 그 자리로 커서
        #  (방금 그린 배관이 앞을 가리지 않게 되돌리고, 사용자처럼 그 부속으로 다가가 눌러 본다)
        page.evaluate("""() => { const a = window.__app;
          a.undo(); a.clearSelection();
          const e = a.state.equipment.find((x) => x.type === 'safety_valve');
          a.camera.position.set(e.x + 0.55, e.y + 0.33, e.z + 0.7);
          a.controls.target.set(e.x, e.y, e.z); a.controls.update(); a.camera.updateMatrixWorld(); }""")
        page.wait_for_timeout(400)
        tap = page.evaluate("""() => { const a = window.__app; const st = a.__store;
          const e = a.state.equipment.find((x) => x.type === 'safety_valve');
          const out = st.equipConnectFaces(e).find((f) => f.nid === 'outlet');
          const T = a.__THREE; const rr = a.renderer.domElement.getBoundingClientRect();
          const v = new T.Vector3(out.tip.x, out.tip.y, out.tip.z).project(a.camera);
          return { x: rr.left + (v.x * 0.5 + 0.5) * rr.width, y: rr.top + (-v.y * 0.5 + 0.5) * rr.height,
                   tip: out.tip, inCanvas: v.z < 1 && v.z > -1 }; }""")
        page.evaluate("() => { const a = window.__app; a.clearSelection(); a.setCmdCursor({x: -1.5, y: 0.2, z: -1.5}, true); }")
        page.wait_for_timeout(300)
        if tap['inCanvas']:
            page.touchscreen.tap(tap['x'], tap['y'])
            page.wait_for_timeout(700)
        after_tap = page.evaluate("""() => { const a = window.__app; const c = a.cmdCursor;
          const e = a.state.equipment.find((x) => x.type === 'safety_valve');
          return { cursor: [c.x, c.y, c.z], e: [e.x, e.y, e.z] }; }""")
        dist_tap = math.dist(after_tap['cursor'], [tap['tip']['x'], tap['tip']['y'], tap['tip']['z']])
        check('⑥ 3D에서 옆 토출 플랜지를 톡 누르면 그 면이 커서가 된다', dist_tap < 0.05,
              f"dist={dist_tap:.3f} tapped={tap['inCanvas']}")

        # ── ⑦ 압력계 vs 온도계 ────────────────────────────────────────
        pal = page.evaluate("""() => {
          const a = window.__app;
          const grid = document.querySelector('#equipGrid');
          const types = [...grid.querySelectorAll('[data-type]')].map((b) => b.dataset.type);
          a.openInsertPicker && 0;
          return { types: types.filter((t) => t === 'gauge' || t === 'thermometer'),
                   labelG: (document.querySelector('#equipGrid [data-type="gauge"]') || {}).textContent,
                   labelT: (document.querySelector('#equipGrid [data-type="thermometer"]') || {}).textContent };
        }""")
        check('⑦ 부속 목록에 압력계·온도계가 따로 있다',
              pal['types'] == ['gauge', 'thermometer'] and '압력계' in (pal['labelG'] or '')
              and '온도계' in (pal['labelT'] or ''), json.dumps(pal, ensure_ascii=False))
        cmdtype = page.evaluate("""() => {
          const a = window.__app;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.3, z: 0}, true);
          a.runCommandLine('압력계');
          const g = a.state.equipment.filter((e) => e.type === 'gauge').length;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.3, z: 0}, true);
          a.runCommandLine('온도계');
          const t = a.state.equipment.filter((e) => e.type === 'thermometer').length;
          return { gauge: g, thermo: t };
        }""")
        check('⑦ 명령창 `압력계` / `온도계` 가 서로 다른 부속으로', cmdtype['gauge'] >= 1 and cmdtype['thermo'] >= 1,
              json.dumps(cmdtype))
        # 끼워넣기 목록 — 배관에 압력계·온도계 둘 다
        ins = page.evaluate("""() => {
          const a = window.__app;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true);
          a.lastDirV = null; a.runCommandLine('오른쪽 2000');
          const p = a.state.pipes[0];
          a.select('pipe', p.id);
          a.openInsertPicker();
          const chips = [...document.querySelectorAll('#modalBody [data-ins]')].map((b) => b.dataset.ins);
          a.closeModal();
          return { chips, hasG: chips.includes('gauge'), hasT: chips.includes('thermometer') };
        }""")
        check('⑦ ✂️ 중간에 끼워넣기에 압력계·온도계 둘 다', ins['hasG'] and ins['hasT'], json.dumps(ins))
        # 수직관 압력계 — 세운 다이얼
        gv = page.evaluate("""() => {
          const a = window.__app;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.2, z: 0}, true);
          a.lastDirV = null; a.runCommandLine('100a 위로 2000');
          const p = a.state.pipes[0]; a.select('pipe', p.id);
          a.insertGaugeOnPipe(1000, 'gauge');
          const g = a.state.equipment.find((e) => e.type === 'gauge');
          return { x: g.x, y: g.y, z: g.z, normal: g.normal, mount: g.mount };
        }""")
        page.wait_for_timeout(500)
        ginfo = page.evaluate(GAUGE_INFO, 'gauge')
        check('⑦ 수직관 압력계 — 다이얼이 서서 배관 바깥을 본다(눕지 않음)',
              ginfo and ginfo['dialAxis'] == 'z' and ginfo['dialAbove'] is not None and ginfo['dialAbove'] > 0.03,
              json.dumps(ginfo, ensure_ascii=False)[:260])
        check('⑦ 수직관 압력계 — 니쁠+엘보로 위로 꺾여 다이얼이 부착점보다 위에 있다',
              ginfo and ginfo['pressure'] and ginfo['pressure']['topMount'] is False,
              json.dumps(ginfo['pressure'] if ginfo else None))
        # 수평관 압력계 — 세운 다이얼
        gh = page.evaluate("""() => {
          const a = window.__app;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true);
          a.lastDirV = null; a.runCommandLine('100a 오른쪽 2000');
          const p = a.state.pipes[0]; a.select('pipe', p.id);
          a.insertGaugeOnPipe(1000, 'gauge');
          return true;
        }""")
        page.wait_for_timeout(500)
        ghinfo = page.evaluate(GAUGE_INFO, 'gauge')
        check('⑦ 수평관 압력계 — 위로 볼밸브를 달고 다이얼을 세운다(면이 수평 아님)',
              ghinfo and ghinfo['dialAxis'] in ('x', 'z') and ghinfo['pressure']
              and ghinfo['pressure']['topMount'] is True,
              json.dumps({'axis': ghinfo and ghinfo['dialAxis'], 'p': ghinfo and ghinfo['pressure']}))
        page.evaluate(FRAME)
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(ROOT, 'preview-v94-gauge.png'))
        # 온도계 — 직각 스템 + 다이얼
        th = page.evaluate("""() => {
          const a = window.__app;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.2, z: 0}, true);
          a.lastDirV = null; a.runCommandLine('100a 위로 2000');
          const p = a.state.pipes[0]; a.select('pipe', p.id);
          a.insertGaugeOnPipe(1000, 'thermometer');
          const t = a.state.equipment.find((e) => e.type === 'thermometer');
          return { type: t.type, normal: t.normal };
        }""")
        page.wait_for_timeout(500)
        tinfo = page.evaluate(GAUGE_INFO, 'thermometer')
        check('⑦ 온도계는 압력계와 다른 형상 — 다이얼이 배관 바깥(법선)을 본다',
              tinfo and tinfo['dialAxis'] == 'z' and abs(tinfo['dialAbove']) < 0.12
              and (tinfo['pressure'] is None),
              json.dumps(tinfo, ensure_ascii=False)[:260])
        check('⑦ 온도계는 배관 외벽에 붙는다(니쁠 직각)', abs(th['normal'][1]) < 0.1 and abs(th['normal'][0]) + abs(th['normal'][2]) > 0.9,
              json.dumps(th))
        # 되돌리기 — 계기만 사라진다
        undo = page.evaluate("""() => { const a = window.__app;
          a.undo(); return { th: a.state.equipment.filter((e) => e.type === 'thermometer').length,
                             pipes: a.state.pipes.length }; }""")
        check('⑦ 온도계 달기 실행취소 1회 — 계기만 사라지고 배관 그대로',
              undo['th'] == 0 and undo['pipes'] >= 1, json.dumps(undo))
        page.evaluate(FRAME)
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(ROOT, 'preview-v94-thermo.png'))

        # ── 저장·내보내기 ────────────────────────────────────────────
        exp = page.evaluate("""async () => {
          const a = window.__app;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.2, z: 0}, true);
          a.lastDirV = null; a.runCommandLine('100a 위로 800');
          a.setCmdCursor({x: 0, y: 0.8, z: 0}, true);
          a.addFittingAtCursor('safety_valve');
          const p = a.state.pipes[0]; a.setCmdCursor({x: 0, y: 0.5, z: 0}, true);
          a.select('pipe', p.id); a.insertGaugeOnPipe(400, 'thermometer'); a.clearSelection();
          a.select('pipe', p.id); a.insertGaugeOnPipe(600, 'gauge'); a.clearSelection();
          const st = a.saveState ? a.saveState() : null;
          const norm = (await import('./js/store.js?v=94')).normalizeState(JSON.parse(JSON.stringify(a.state)));
          const m = await import('./js/fusion.js?v=94');
          const py = m.buildFusionScript(a.state);
          return { types: norm.equipment.map((e) => e.type).sort(),
                   pyHasThermo: /build_thermometer|_Well|_Dial/.test(py),
                   pyHasSV: /build_safety_valve/.test(py),
                   pyHasGauge: /build_pressure_gauge/.test(py),
                   len: py.length };
        }""")
        check('바꿔 저장해도 압력계·온도계·안전밸브가 그대로 열린다(정규화 유지)',
              'gauge' in exp['types'] and 'thermometer' in exp['types'] and 'safety_valve' in exp['types'],
              json.dumps(exp['types']))
        check('Fusion 360 스크립트에 압력계·온도계·안전밸브가 각각 반영된다',
              exp['pyHasThermo'] and exp['pyHasSV'] and exp['pyHasGauge'], json.dumps(exp)[:200])
        syntax = page.evaluate("""async () => {
          const m = await import('./js/fusion.js?v=94');
          const a = window.__app;
          return m.buildFusionScript(a.state).slice(0, 40);
        }""")
        check('Fusion 스크립트 생성 정상', bool(syntax), syntax)

        check('콘솔 오류 0건 (모바일)', len(errs) == 0, json.dumps(errs[:3], ensure_ascii=False))
        over = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check('모바일 가로 넘침 0', over <= 0, f'{over}px')
        ctx.close()

        # ── 데스크톱 1440×900 ────────────────────────────────────────
        ctx2 = b.new_context(viewport={'width': 1440, 'height': 900})
        page2 = ctx2.new_page()
        errs2 = []
        page2.on('console', lambda m: errs2.append(m.text) if m.type == 'error' else None)
        page2.on('pageerror', lambda e: errs2.append('pageerror: ' + str(e)))
        page2.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
        page2.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page2.wait_for_timeout(900)
        page2.evaluate("""async () => { const a = window.__app;
          a.__THREE = await import('three'); a.__store = await import('./js/store.js?v=95'); }""")
        dismiss(page2)
        pad2 = page2.evaluate(PAD_INFO)
        check('① 데스크톱도 45° 서브 바 없음 · 방향 버튼 그대로',
              pad2['hasRow'] is False and pad2['diagBtns'] == 0 and pad2['off'] == pad2['on'],
              json.dumps(pad2, ensure_ascii=False)[:140])
        d_aim = page2.evaluate("""() => {
          const a = window.__app; a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0.5, z: 0}, true); a.setDirFrame('plan', true);
          a.lastDirV = null; a.runCommandLine('오른쪽 1000'); a.runCommandLine('위로 1000');
          return true;
        }""")
        page2.wait_for_timeout(400)
        aim2 = page2.evaluate(ELBOW_AIM, '90')
        check('② 데스크톱 — 엘보 커서가 출구 면', aim2 and aim2['dOut'] < 0.002, json.dumps(aim2, ensure_ascii=False))
        sv2 = page2.evaluate("""() => {
          const a = window.__app; a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0, z: 0}, true); a.setCmdBore('100A', true); a.lastDirV = null;
          a.runCommandLine('100a 위로 800'); a.addFittingAtCursor('safety_valve');
          return true;
        }""")
        page2.wait_for_timeout(600)
        sv2i = page2.evaluate(SV_INFO)
        check('⑥ 데스크톱 — 안전밸브 형상·포트 정상',
              sv2i and len(sv2i['faces']) == 2 and abs(sv2i['lowestPlate']['bottom'] - sv2i['yBot']) < 0.003,
              json.dumps(sv2i and sv2i['faces'], ensure_ascii=False))
        page2.evaluate(FRAME)
        page2.wait_for_timeout(300)
        page2.screenshot(path=os.path.join(ROOT, 'preview-v94-desktop.png'))
        check('콘솔 오류 0건 (데스크톱)', len(errs2) == 0, json.dumps(errs2[:3], ensure_ascii=False))
        ctx2.close()
        b.close()

    ok = sum(1 for r in results if r[1])
    print(f'\n=== {ok}/{len(results)} PASS ===')
    if ok != len(results):
        print('FAILED:')
        for n, o, d in results:
            if not o:
                print('  -', n, d)
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
