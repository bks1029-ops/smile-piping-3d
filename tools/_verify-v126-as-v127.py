#!/usr/bin/env python3
"""이지배관 v126(v1.0.37) 회귀 — v127 기준으로 파일 검사만 갱신해 실행 — 자동 잇기가 **출발 쪽 관경**을 먼저 따른다.

사용자 제보(2026-12-16 밤): "밸브 50a인데 왜 80a로 그려?"
  · 50A 게이트밸브 끝(출발)에서 80A 배관(도착)으로 🔗 자동 잇기를 하면,
    `tryLinkAt()` 이 `BORES[t.bore] ? t.bore : cmdBore` 로 **도착 관경(80A)**을 먼저 골라
    밸브 바로 위부터 80A 배관·엘보가 그려졌다.

고친 것 (v126)
  ① `tryLinkAt()` — 출발지에 물린 부속·배관의 관경 → 커서 관경(cmdBore) → 그래도 없을 때만 도착 관경.
  ② 미리보기 바 [🔁 50A→80A] 전환 버튼 — 출발/도착 관경이 다를 때 한 번 눌러
     **도착 관경 기준으로 경로·엘보 크기까지 다시 계산**한다.
  ③ 미리보기 정보 줄에 지금 기준 관경을 표시.

이 스크립트가 확인하는 것
  ① 사용자 장면 재현 — 50A 밸브(수직) 위 80A 배관: 기본 관경 50A, 만든 배관·엘보 모두 50A,
     실제 3D 원통 반지름도 50A 외경.
  ② 전환 버튼 — 80A 로 한 번에 재계산(경로 후보 재생성·엘보 80A), 되돌리면 다시 50A.
  ③ 전환 후 [🔗 연결] — 80A 로 그려지고 커서 관경도 80A 로 이어진다.
  ④ 커서 관경이 80A 로 남아 있어도 **출발 부속 50A**가 이긴다.
  ⑤ 출발이 50A 배관 끝 → 80A 배관: 역시 50A.
  ⑥ 관경이 같으면 전환 버튼은 숨는다.
  ⑦ 레듀샤 50A 면에서 잇기 → 그 면 관경(50A)을 따른다.
  ⑧ 회귀 — 색 이어받기(v123·v124)·부속 도장 재질(v125)·장애물 회피 경로 유지.
  ⑨ 모바일 390×844 — 미리보기 바가 한 줄에 들어오고(넘침 없음) 콘솔 오류 0.

로컬:
  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v126.py
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8936
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v127/regress-v126'
os.makedirs(OUT, exist_ok=True)

results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=127');
  a.__builders = await import('./js/builders.js?v=127');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  a.__clear = () => {
    a.cancelLinkRoute();
    a.focusView = null;
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.lastDirV = null;
    a.cmdCursor = { x: 0, y: 0.5, z: 0 };
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0; a.cmdBore = '80A';
    a.cmdMaterial = 'carbon'; a.dirFrame = 'plan';
    try { a.setLinkMode(false); } catch (e) {}
    a.setCmdConn('none', true);
    a.rebuild();
  };
  a.__look = (cx, cy, cz, tx, ty, tz) => {
    a.camAnim = null;
    a.camera.position.set(cx, cy, cz);
    a.controls.target.set(tx, ty, tz);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    a._orbitD = a.camera.position.distanceTo(a.controls.target);
    a.camera.updateMatrixWorld(true);
    if (a.renderer && a.scene) a.renderer.render(a.scene, a.camera);
  };
  a.__screenOf = (p) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const v = new a.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  // 대상 점을 실제 캔버스 탭으로 눌러 🔗 잇기 미리보기를 띄운다 (v114 이후 흐름 그대로)
  a.__tap = (p) => {
    const scr = a.__screenOf(p);
    a.handleCanvasTap({ clientX: scr.x, clientY: scr.y });
    return scr;
  };
  a.__route = () => {
    const st = a.linkRoute;
    if (!st) return { err: 'no route', toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' };
    const r = st.cands[st.index];
    const btn = document.querySelector('#linkBarBore');
    return {
      bore: st.bore, boreFrom: st.boreFrom, boreTo: st.boreTo,
      points: r.points.map((p) => [+p.x.toFixed(4), +p.y.toFixed(4), +p.z.toFixed(4)]),
      runs: (r.runs || []).map((seg) => seg.map((p) => [+p.x.toFixed(4), +p.y.toFixed(4), +p.z.toFixed(4)])),
      from: [+st.from.x.toFixed(4), +st.from.y.toFixed(4), +st.from.z.toFixed(4)],
      elbows: (r.elbows || []).map((e) => ({ bore: e.bore, type: e.type, bend: Math.round(e.bend || 90) })),
      nElbows: (r.elbows || []).length,
      len: +(+r.len).toFixed(3),
      nCands: st.cands.length,
      colCount: r.colCount || 0,
      color: st.color || null,
      info: (document.querySelector('#linkBarInfo') || {}).textContent || '',
      barShown: !(document.querySelector('#linkBar') || {}).hidden,
      boreBtn: btn ? { hidden: !!btn.hidden, text: (btn.textContent || '').trim(), title: btn.title || '' } : null,
      toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
    };
  };
  // [🔗 연결] 확정 — 새로 생긴 배관·엘보의 관경과 **실제 3D 원통 반지름**
  a.__commit = () => {
    const before = new Set(a.state.pipes.map((p) => p.id));
    const beforeE = new Set(a.state.equipment.map((e) => e.id));
    if (!a.linkRoute) return { err: 'no route' };
    a.commitLinkRoute();
    const np = a.state.pipes.filter((p) => !before.has(p.id));
    const ne = a.state.equipment.filter((e) => !beforeE.has(e.id));
    return {
      pipeBores: np.map((p) => p.bore),
      pipeColors: np.map((p) => p.color || null),
      pipePoints: np.map((p) => p.points),
      nPipes: np.length,
      elbowBores: ne.map((e) => e.bore),
      elbowTypes: ne.map((e) => e.type),
      nElbows: ne.length,
      pipeIds: np.map((p) => p.id),
      cmdBore: a.cmdBore,
      cursor: { x: +a.cmdCursor.x.toFixed(3), y: +a.cmdCursor.y.toFixed(3), z: +a.cmdCursor.z.toFixed(3) },
      linkMode: !!a.linkMode,
      toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
    };
  };
  // 배관 원통 반지름(실제 메시) — 관경이 화면에 그대로 반영됐는지 픽셀이 아니라 기하로 확인
  a.__pipeRadius = (id) => {
    const obj = a.findObject({ kind: 'pipe', id });
    let rad = null;
    const visit = (o) => {
      if (!o || rad != null) return;
      if (o.isMesh && o.geometry && o.geometry.type === 'CylinderGeometry') {
        rad = +o.geometry.parameters.radiusTop.toFixed(5);
      }
      (o.children || []).forEach(visit);
    };
    visit(obj);
    return rad;
  };
  a.__elbowFinish = (id) => {
    const spec = a.state.equipment.find((e) => e.id === id);
    return { bore: spec && spec.bore, type: spec && spec.type, color: (spec && spec.color) || null };
  };
  return true;
}
"""

# ── 씬 ①: 사용자 장면 — 50A 수직 게이트밸브 위로 80A 배관을 잇는다 ──────────────
SCENE_VALVE = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  const H = 0.6;
  // 50A 단조 게이트밸브 — 수직(축 Y), 출구는 위쪽 면
  const gv = S.makeEquipment('valve', { name: 'GV-50A', x: 0, y: H, z: 0, bore: '50A', axis: 'y' });
  // 80A 배관 — 밸브 위에서 −X 에서 +X 로 뻗고, 왼쪽 끝(0.6)이 접속구
  const dst = S.makePipe({ name: 'P-80A', bore: '80A', material: 'carbon',
    points: [{ x: 1.4, y: 1.7, z: 0 }, { x: 0.6, y: 1.7, z: 0 }] });
  a.state.equipment.push(gv); a.state.pipes.push(dst);
  a.rebuild();
  const faces = S.equipConnectFaces(gv);
  const out = faces.find((f) => f.nid === 'faceB') || faces[faces.length - 1];
  a.setCmdBore('50A');                       // aimAt() 이 밸브를 집었을 때와 같은 상태
  a.setCmdCursor({ ...out.tip }, true);
  a.__look(0.75, 1.45, 2.35, 0.55, 1.15, 0);
  a.setLinkMode(true);
  return {
    A: { ...out.tip }, B: { x: 0.6, y: 1.7, z: 0 },
    valveW: gv.w, valveFaceBore: out.bore,
    faces: faces.map((f) => ({ nid: f.nid, tip: f.tip, bore: f.bore })),
    od50: S.boreOd('50A'), od80: S.boreOd('80A'),
  };
}
"""

# ── 씬 ②: 커서 관경이 80A 로 남아 있어도 출발 부속(50A)이 이긴다 ────────────────
SCENE_CMDBORE_80 = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  const H = 0.6;
  const gv = S.makeEquipment('valve', { name: 'GV-50A', x: 0, y: H, z: 0, bore: '50A', axis: 'y' });
  const dst = S.makePipe({ name: 'P-80A', bore: '80A', material: 'carbon',
    points: [{ x: 1.4, y: 1.7, z: 0 }, { x: 0.6, y: 1.7, z: 0 }] });
  a.state.equipment.push(gv); a.state.pipes.push(dst);
  a.rebuild();
  const out = S.equipConnectFaces(gv).find((f) => f.nid === 'faceB');
  a.setCmdBore('80A');                       // 조이스틱 관경이 80A 로 남아 있는 경우
  a.setCmdCursor({ ...out.tip }, true);
  a.__look(0.75, 1.45, 2.35, 0.55, 1.15, 0);
  a.setLinkMode(true);
  return { A: { ...out.tip }, B: { x: 0.6, y: 1.7, z: 0 } };
}
"""

# ── 씬 ③: 출발이 50A 배관 끝 → 80A 배관 ───────────────────────────────────────
SCENE_PIPE_50 = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  const src = S.makePipe({ name: 'SRC-50A', bore: '50A', material: 'carbon',
    points: [{ x: -0.9, y: 0.6, z: 0 }, { x: 0, y: 0.6, z: 0 }] });
  const dst = S.makePipe({ name: 'DST-80A', bore: '80A', material: 'carbon',
    points: [{ x: 1.4, y: 1.5, z: 0 }, { x: 0.5, y: 1.5, z: 0 }] });
  a.state.pipes.push(src, dst);
  a.rebuild();
  a.setCmdBore('50A');
  a.setCmdCursor({ x: 0, y: 0.6, z: 0 }, true);
  a.__look(0.5, 1.4, 2.6, 0.4, 1.0, 0);
  a.setLinkMode(true);
  return { A: { x: 0, y: 0.6, z: 0 }, B: { x: 0.5, y: 1.5, z: 0 } };
}
"""

# ── 씬 ④: 관경이 같은 경우(80A → 80A) — 전환 버튼이 숨는다 ─────────────────────
SCENE_SAME = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  const gv = S.makeEquipment('valve', { name: 'GV-80A', x: 0, y: 0.6, z: 0, bore: '80A', axis: 'y' });
  const dst = S.makePipe({ name: 'P-80A', bore: '80A', material: 'carbon',
    points: [{ x: 1.4, y: 1.7, z: 0 }, { x: 0.6, y: 1.7, z: 0 }] });
  a.state.equipment.push(gv); a.state.pipes.push(dst);
  a.rebuild();
  const out = S.equipConnectFaces(gv).find((f) => f.nid === 'faceB');
  a.setCmdBore('80A');
  a.setCmdCursor({ ...out.tip }, true);
  a.__look(0.75, 1.45, 2.35, 0.55, 1.15, 0);
  a.setLinkMode(true);
  return { A: { ...out.tip }, B: { x: 0.6, y: 1.7, z: 0 } };
}
"""

# ── 씬 ⑤: 레듀샤 50A 면(80A→50A)에서 잇기 — 그 면 관경을 따른다 ───────────────
SCENE_REDUCER = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  const rd = S.reducerDims('80A', '50A');
  const red = S.makeEquipment('reducer', { name: 'RD-1', x: 0, y: 0.6, z: 0,
    bore: '80A', bore1: '80A', bore2: '50A' });
  const dst = S.makePipe({ name: 'P-80A', bore: '80A', material: 'carbon',
    points: [{ x: 1.4, y: 1.7, z: 0 }, { x: 0.6, y: 1.7, z: 0 }] });
  a.state.equipment.push(red); a.state.pipes.push(dst);
  a.rebuild();
  const faces = S.equipConnectFaces(red);
  // 관경이 작은 쪽(50A) 면 — 레듀샤는 큰 관 → 작은 관 방향이 흐름이다
  const small = faces.find((f) => f.bore === '50A') || faces[faces.length - 1];
  a.setCmdBore('50A');
  a.setCmdCursor({ ...small.tip }, true);
  a.__look(0.75, 1.45, 2.35, 0.55, 1.15, 0);
  a.setLinkMode(true);
  return {
    A: { ...small.tip }, B: { x: 0.6, y: 1.7, z: 0 },
    faces: faces.map((f) => ({ nid: f.nid, bore: f.bore, tip: f.tip })), rdH: rd.H,
  };
}
"""

# ── 씬 ⑦: 사용자 캡처 그대로 — 단조(50A) 게이트밸브 + 커서 관경은 80A ─────
SCENE_FORGED = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  // 사용자 캡처(2026-12-16 10:09 · 캡처 34471): 수직관 위 **단조 50A 게이트밸브**, 그 위로 80A 배관.
  const gv = S.makeEquipment('valve', { name: 'GV-50A-단조', x: 0, y: 0.6, z: 0, bore: '50A', axis: 'y', conn: 'forged' });
  const below = S.makePipe({ name: 'BELOW-50A', bore: '50A', material: 'carbon',
    points: [{ x: 0, y: 0.0, z: 0 }, { x: 0, y: 0.4, z: 0 }] });
  const dst = S.makePipe({ name: 'UP-80A', bore: '80A', material: 'carbon',
    points: [{ x: 1.3, y: 1.7, z: 0 }, { x: 0.5, y: 1.7, z: 0 }] });
  a.state.equipment.push(gv); a.state.pipes.push(below, dst);
  a.rebuild();
  const faces = S.equipConnectFaces(gv);
  const out = faces.find((f) => f.nid === 'faceB') || faces[faces.length - 1];
  a.setCmdBore('80A');                    // 커서 관경은 80A 로 남아 있는 상태
  a.setCmdCursor({ ...out.tip }, true);
  a.__look(0.8, 1.4, 2.3, 0.5, 1.1, 0);
  a.setLinkMode(true);
  return { A: { ...out.tip }, B: { x: 0.5, y: 1.7, z: 0 },
           faces: faces.map((f) => ({ nid: f.nid, tip: f.tip, bore: f.bore || null, hasBore: !!f.bore })) };
}
"""

# ── 씬 ⑥: 회귀 — 색 이어받기(파란 50A 배관 끝 → 80A 배관) + 부속 도장 재질 ─────
SCENE_REGRESS = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  const BLUE = '#1f5fd0';
  const src = S.makePipe({ name: 'SRC-BLUE', bore: '50A', material: 'carbon', color: BLUE,
    points: [{ x: -0.9, y: 0.6, z: 0 }, { x: 0, y: 0.6, z: 0 }] });
  const dst = S.makePipe({ name: 'DST-80A', bore: '80A', material: 'carbon',
    points: [{ x: 1.4, y: 1.5, z: 0 }, { x: 0.5, y: 1.5, z: 0 }] });
  // 길을 막는 기존 100A 배관 — 장애물 회피가 계속 도는지
  const wall = S.makePipe({ name: 'WALL-100A', bore: '100A', material: 'carbon',
    points: [{ x: 0.0, y: 1.05, z: -0.6 }, { x: 0.0, y: 1.05, z: 0.6 }] });
  // 파란 90° 엘보 — 도장 재질(0.86/0.02) 확인용
  const el = S.makeEquipment('elbow', { name: 'EL-BLUE', x: 2.2, y: 0.6, z: 0, bore: '80A',
    inDir: [-1, 0, 0], outDir: [0, 1, 0], rot: a.rotForDir({ x: 0, y: 1, z: 0 }, 0), color: BLUE });
  a.state.pipes.push(src, dst, wall); a.state.equipment.push(el);
  a.rebuild();
  a.setCmdBore('50A');
  a.setCmdCursor({ x: 0, y: 0.6, z: 0 }, true);
  a.__look(0.9, 1.5, 2.9, 0.5, 1.0, 0);
  a.setLinkMode(true);
  return {
    A: { x: 0, y: 0.6, z: 0 }, B: { x: 0.5, y: 1.5, z: 0 }, blue: BLUE,
    elbowId: el.id,
    painted: {
      blue: a.__builders.isPaintedFitting({ type: 'elbow', color: BLUE }),
      silver: a.__builders.isPaintedFitting({ type: 'elbow', color: '#c8ced4' }),
    },
  };
}
"""


def shot(page, name):
    try:
        page.screenshot(path=f'{OUT}/{name}.png')
        return f'{OUT}/{name}.png'
    except Exception as exc:
        print('   (스크린샷 건너뜀:', str(exc)[:60], ')')
        return None


def file_checks():
    ver = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json — 1.0.38 / versionCode 40 / v127',
          ver['versionName'] == '1.0.38' and ver['versionCode'] == 40 and ver['webVersion'] == 'v127', str(ver))
    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html 캐시 버스터 ?v=127', idx.count('?v=127') >= 2 and '?v=125' not in idx)
    check('index.html — 🔁 전환 버튼(#linkBarBore) 있음', 'linkBarBore' in idx)
    jsall = ''.join(open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()
                    for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
    check('js 모듈 import 전부 ?v=127', '?v=125' not in jsall and '?v=127' in jsall)
    main = open(os.path.join(ROOT, 'js', 'main.js'), encoding='utf-8').read()
    check('main.js — boreAtPoint() · 출발 관경 우선 · toggleLinkBore()',
          'boreAtPoint(from)' in main and 'toggleLinkBore' in main and 'rebuildLinkCands' in main)
    gradle = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts — versionCode 40 / 1.0.38',
          'versionCode = 40' in gradle and 'versionName = "1.0.38"' in gradle)
    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html — easypipe-v1.0.38.apk · v1.0.37 없음', 'easypipe-v1.0.38.apk' in dl and 'v1.0.37' not in dl)
    apk = os.path.join(ROOT, ver['apk'])
    aab = os.path.join(ROOT, ver['aab'])
    check('APK 파일 있음', os.path.exists(apk), f"{ver['apk']} {os.path.getsize(apk) if os.path.exists(apk) else 0}B")
    check('AAB 파일 있음', os.path.exists(aab), f"{ver['aab']} {os.path.getsize(aab) if os.path.exists(aab) else 0}B")


def case_valve_default(page):
    print('\n# ① 50A 밸브 → 80A 배관 — 기본 관경 50A (사용자 장면)')
    s = page.evaluate(SCENE_VALVE)
    page.wait_for_timeout(250)
    page.evaluate("(p) => window.__app.__tap(p)", s['B'])
    page.wait_for_timeout(350)
    r = page.evaluate("() => window.__app.__route()")
    print('  미리보기:', json.dumps({k: r.get(k) for k in ('bore', 'boreFrom', 'boreTo', 'info', 'nElbows')}, ensure_ascii=False))
    print('  경로:', r.get('points'))
    shot(page, 'v126-01-preview-50a')
    check('출발/도착 관경을 각각 잡았다 (50A / 80A)', r.get('boreFrom') == '50A' and r.get('boreTo') == '80A',
          f"{r.get('boreFrom')} / {r.get('boreTo')}")
    check('기본 관경 = 출발 쪽 50A', r.get('bore') == '50A', str(r.get('bore')))
    check('경로 시작점 = 밸브 출구 면', r.get('from') == [round(v, 4) for v in (s['A']['x'], s['A']['y'], s['A']['z'])],
          f"{r.get('from')} vs {s['A']}")
    check('미리보기 엘보가 전부 50A', r.get('nElbows', 0) > 0 and all(e['bore'] == '50A' for e in r.get('elbows', [])),
          json.dumps(r.get('elbows'), ensure_ascii=False))
    check('미리보기 정보 줄에 50A 표시', '50A' in (r.get('info') or ''), r.get('info'))
    b = r.get('boreBtn') or {}
    check('🔁 전환 버튼이 뜬다 (50A→80A)', b.get('hidden') is False and '50A' in b.get('text', '') and '80A' in b.get('text', ''),
          json.dumps(b, ensure_ascii=False))
    c = page.evaluate("() => window.__app.__commit()")
    page.wait_for_timeout(300)
    shot(page, 'v126-02-committed-50a')
    print('  확정:', json.dumps({k: c.get(k) for k in ('pipeBores', 'elbowBores', 'nPipes', 'nElbows', 'cmdBore')}, ensure_ascii=False))
    check('연결한 배관 전부 50A', c.get('nPipes', 0) > 0 and all(x == '50A' for x in c.get('pipeBores', [])), str(c.get('pipeBores')))
    check('세운 엘보 전부 50A', all(x == '50A' for x in c.get('elbowBores', [])), str(c.get('elbowBores')))
    check('연결 후 커서 관경도 50A 로 이어짐', c.get('cmdBore') == '50A', str(c.get('cmdBore')))
    check('연결 후 잇기 모드 종료', c.get('linkMode') is False, str(c.get('linkMode')))
    rad = page.evaluate("(id) => window.__app.__pipeRadius(id)", c['pipeIds'][0]) if c.get('pipeIds') else None
    r50, r80 = s['od50'] / 2, s['od80'] / 2
    print(f'  첫 배관 원통 반지름 {rad}m (50A 외경/2={r50:.5f} · 80A 외경/2={r80:.5f})')
    check('실제 3D 원통 반지름 = 50A 외경', rad is not None and abs(rad - r50) < 0.006, f'{rad} vs {r50:.5f}')
    # 밸브 바로 위 = 50A (예전에는 여기서부터 80A 였다)
    first = (c.get('pipePoints') or [[]])[0]
    check('배관 첫 구간이 밸브 출구에서 위로 뻗는다',
          bool(first) and abs(first[0]['x'] - s['A']['x']) < 0.02 and abs(first[0]['z'] - s['A']['z']) < 0.02,
          json.dumps(first, ensure_ascii=False))
    page.evaluate("() => { const a = window.__app; a.__look(0.85, 1.05, 1.25, 0.45, 0.95, 0); }")
    page.wait_for_timeout(250)
    shot(page, 'v126-03-valve-closeup')


def case_toggle(page):
    print('\n# ② [🔁 50A→80A] 전환 — 도착 관경 기준으로 다시 계산')
    s = page.evaluate(SCENE_VALVE)
    page.wait_for_timeout(250)
    page.evaluate("(p) => window.__app.__tap(p)", s['B'])
    page.wait_for_timeout(300)
    before = page.evaluate("() => window.__app.__route()")
    page.click('#linkBarBore')
    page.wait_for_timeout(300)
    r = page.evaluate("() => window.__app.__route()")
    print('  전환 후:', json.dumps({k: r.get(k) for k in ('bore', 'info', 'nElbows')}, ensure_ascii=False), '|', r.get('toast'))
    print('  경로:', r.get('points'))
    shot(page, 'v126-04-toggled-80a')
    check('전환하면 관경이 80A', r.get('bore') == '80A', str(r.get('bore')))
    check('전환하면 직관 구간을 관경에 맞춰 다시 계산한다 (엘보 면만큼 더/덜 비움)',
          r.get('nCands', 0) > 0 and r.get('runs') != before.get('runs'),
          f"{json.dumps(before.get('runs'), ensure_ascii=False)} → {json.dumps(r.get('runs'), ensure_ascii=False)}")
    check('전환한 경로의 엘보가 80A', all(e['bore'] == '80A' for e in r.get('elbows', [])),
          json.dumps(r.get('elbows'), ensure_ascii=False))
    b = r.get('boreBtn') or {}
    check('버튼 문구가 80A→50A 로 바뀐다', '80A' in b.get('text', '') and '50A' in b.get('text', ''),
          json.dumps(b, ensure_ascii=False))
    check('미리보기 정보 줄도 80A', '80A' in (r.get('info') or ''), r.get('info'))
    # 되돌리기
    page.click('#linkBarBore')
    page.wait_for_timeout(250)
    back = page.evaluate("() => window.__app.__route()")
    check('한 번 더 누르면 50A 로 되돌아온다', back.get('bore') == '50A' and back.get('points') == before.get('points'),
          json.dumps({'bore': back.get('bore')}, ensure_ascii=False))
    # 80A 로 바꾼 뒤 연결
    page.click('#linkBarBore')
    page.wait_for_timeout(200)
    c = page.evaluate("() => window.__app.__commit()")
    page.wait_for_timeout(250)
    shot(page, 'v126-05-committed-80a')
    check('80A 로 전환해 연결하면 배관도 80A', c.get('nPipes', 0) > 0 and all(x == '80A' for x in c.get('pipeBores', [])),
          str(c.get('pipeBores')))
    check('80A 로 전환해 연결하면 엘보도 80A', all(x == '80A' for x in c.get('elbowBores', [])), str(c.get('elbowBores')))
    check('연결 후 커서 관경 80A', c.get('cmdBore') == '80A', str(c.get('cmdBore')))
    rad = page.evaluate("(id) => window.__app.__pipeRadius(id)", c['pipeIds'][0]) if c.get('pipeIds') else None
    print(f'  80A 배관 원통 반지름 {rad}m (80A 외경/2={s["od80"]/2:.5f})')
    check('실제 3D 원통 반지름 = 80A 외경', rad is not None and abs(rad - s['od80'] / 2) < 0.006, f'{rad}')
    # ①과 **같은 카메라**로 — 예전 동작(80A) 재현 컷
    page.evaluate("() => { const a = window.__app; a.__look(0.85, 1.05, 1.25, 0.45, 0.95, 0); }")
    page.wait_for_timeout(250)
    shot(page, 'v126-05b-committed-80a-closeup')


def case_cmd_bore(page):
    print('\n# ③ 커서 관경이 80A 여도 출발 부속(50A)이 이긴다')
    s = page.evaluate(SCENE_CMDBORE_80)
    page.wait_for_timeout(200)
    page.evaluate("(p) => window.__app.__tap(p)", s['B'])
    page.wait_for_timeout(300)
    r = page.evaluate("() => window.__app.__route()")
    check('cmdBore 80A 인데도 미리보기 관경 50A', r.get('bore') == '50A', json.dumps({'bore': r.get('bore'), 'from': r.get('boreFrom')}, ensure_ascii=False))
    c = page.evaluate("() => window.__app.__commit()")
    page.wait_for_timeout(200)
    check('그래도 배관·엘보는 50A', all(x == '50A' for x in c.get('pipeBores', []))
          and all(x == '50A' for x in c.get('elbowBores', [])), json.dumps({'p': c.get('pipeBores'), 'e': c.get('elbowBores')}, ensure_ascii=False))


def case_pipe_departure(page):
    print('\n# ④ 출발이 50A 배관 끝 → 80A 배관')
    s = page.evaluate(SCENE_PIPE_50)
    page.wait_for_timeout(200)
    page.evaluate("(p) => window.__app.__tap(p)", s['B'])
    page.wait_for_timeout(300)
    r = page.evaluate("() => window.__app.__route()")
    check('배관 끝 출발도 그 배관 관경(50A)', r.get('bore') == '50A' and r.get('boreTo') == '80A',
          json.dumps({'bore': r.get('bore'), 'from': r.get('boreFrom'), 'to': r.get('boreTo')}, ensure_ascii=False))
    shot(page, 'v126-06-pipe-departure')
    c = page.evaluate("() => window.__app.__commit()")
    page.wait_for_timeout(200)
    check('연결 배관 전부 50A', all(x == '50A' for x in c.get('pipeBores', [])), str(c.get('pipeBores')))


def case_same_bore(page):
    print('\n# ⑤ 관경이 같으면(80A→80A) 전환 버튼은 숨는다')
    s = page.evaluate(SCENE_SAME)
    page.wait_for_timeout(200)
    page.evaluate("(p) => window.__app.__tap(p)", s['B'])
    page.wait_for_timeout(300)
    r = page.evaluate("() => window.__app.__route()")
    b = r.get('boreBtn') or {}
    check('관경 80A · 전환 버튼 숨김', r.get('bore') == '80A' and b.get('hidden') is True,
          json.dumps({'bore': r.get('bore'), 'btn': b}, ensure_ascii=False))
    c = page.evaluate("() => window.__app.__commit()")
    page.wait_for_timeout(200)
    check('80A 로 연결', all(x == '80A' for x in c.get('pipeBores', [])), str(c.get('pipeBores')))


def case_reducer(page):
    print('\n# ⑥ 레듀샤 50A 면에서 잇기 — 그 면 관경을 따른다')
    s = page.evaluate(SCENE_REDUCER)
    page.wait_for_timeout(200)
    page.evaluate("(p) => window.__app.__tap(p)", s['B'])
    page.wait_for_timeout(300)
    r = page.evaluate("() => window.__app.__route()")
    print('  레듀샤 면:', json.dumps(s['faces'], ensure_ascii=False))
    check('레듀샤 작은 면(50A)을 출발 관경으로', r.get('bore') == '50A', json.dumps({'bore': r.get('bore'), 'from': r.get('boreFrom')}, ensure_ascii=False))
    c = page.evaluate("() => window.__app.__commit()")
    page.wait_for_timeout(200)
    check('연결 배관 50A·엘보 50A', all(x == '50A' for x in c.get('pipeBores', []))
          and all(x == '50A' for x in c.get('elbowBores', [])), json.dumps({'p': c.get('pipeBores'), 'e': c.get('elbowBores')}, ensure_ascii=False))


def case_forged(page):
    print('\n# ⑦ 사용자 캡처 그대로 — 단조 50A 게이트밸브(커서 관경은 80A)')
    s = page.evaluate(SCENE_FORGED)
    page.wait_for_timeout(200)
    print('  단조 밸브 접합면:', json.dumps(s['faces'], ensure_ascii=False))
    page.evaluate("(p) => window.__app.__tap(p)", s['B'])
    page.wait_for_timeout(300)
    r = page.evaluate("() => window.__app.__route()")
    shot(page, 'v126-10-forged-preview')
    check('단조 밸브도 그 부속 관경(50A)이 출발 관경', r.get('bore') == '50A',
          json.dumps({'bore': r.get('bore'), 'from': r.get('boreFrom'), 'to': r.get('boreTo')}, ensure_ascii=False))
    c = page.evaluate("() => window.__app.__commit()")
    page.wait_for_timeout(250)
    check('단조 밸브 위 배관·엘보가 50A (캡처의 80A 재현 안 됨)', all(x == '50A' for x in c.get('pipeBores', []))
          and all(x == '50A' for x in c.get('elbowBores', [])), json.dumps({'p': c.get('pipeBores'), 'e': c.get('elbowBores')}, ensure_ascii=False))
    rad = page.evaluate("(id) => window.__app.__pipeRadius(id)", c['pipeIds'][0]) if c.get('pipeIds') else None
    check('밸브 바로 위 원통 반지름 = 50A 외경', rad is not None and abs(rad - 0.03025) < 0.006, str(rad))
    page.evaluate("() => { const a = window.__app; a.__look(0.9, 1.0, 1.15, 0.35, 0.95, 0); }")
    page.wait_for_timeout(250)
    shot(page, 'v126-11-forged-closeup')


def case_regress(page):
    print('\n# ⑦ 회귀 — 색 이어받기 · 장애물 회피 · 부속 도장 재질')
    s = page.evaluate(SCENE_REGRESS)
    page.wait_for_timeout(200)
    page.evaluate("(p) => window.__app.__tap(p)", s['B'])
    page.wait_for_timeout(350)
    r = page.evaluate("() => window.__app.__route()")
    print('  미리보기:', json.dumps({k: r.get(k) for k in ('bore', 'color', 'colCount', 'nCands', 'info')}, ensure_ascii=False))
    shot(page, 'v126-07-regress-preview')
    check('v126 — 출발 관경 50A 유지', r.get('bore') == '50A', str(r.get('bore')))
    check('v123/124 — 파란 배관 색을 이어받는다', r.get('color') == s['blue'], str(r.get('color')))
    check('v123/124 — 후보가 여러 길이고 관통 경로보다 우회 경로', r.get('nCands', 0) >= 2, str(r.get('nCands')))
    c = page.evaluate("() => window.__app.__commit()")
    page.wait_for_timeout(250)
    check('연결 배관 색 = 파랑 · 관경 50A',
          all(x == s['blue'] for x in c.get('pipeColors', [])) and all(x == '50A' for x in c.get('pipeBores', [])),
          json.dumps({'c': c.get('pipeColors'), 'b': c.get('pipeBores')}, ensure_ascii=False))
    el = page.evaluate("(id) => window.__app.__elbowFinish(id)", s['elbowId'])
    check('v125 — 파란 엘보는 도장색, 은색은 금속', s['painted']['blue'] is True and s['painted']['silver'] is False,
          json.dumps({'fin': el, 'painted': s['painted']}, ensure_ascii=False))


def mobile_checks(pw):
    print('\n# ⑧ 모바일 390×844 — 미리보기 바 한 줄·전환 버튼')
    b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, device_scale_factor=3)
    page = ctx.new_page()
    page.set_default_timeout(8000)
    errs = []
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
    page.goto(f'http://127.0.0.1:{PORT}/index.html?v=127', wait_until='networkidle')
    page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.dirFrame','plan');}")
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(700)
    page.evaluate(SETUP)
    s = page.evaluate(SCENE_VALVE)
    page.wait_for_timeout(200)
    page.evaluate("(p) => window.__app.__tap(p)", s['B'])
    page.wait_for_timeout(350)
    r = page.evaluate("() => window.__app.__route()")
    shot(page, 'v126-08-mobile-preview')
    box = page.evaluate("""() => {
      const bar = document.querySelector('#linkBar');
      const btn = document.querySelector('#linkBarBore');
      const rb = bar.getBoundingClientRect();
      return {
        barLeft: +rb.left.toFixed(1), barRight: +rb.right.toFixed(1), barW: +rb.width.toFixed(1),
        overflowX: bar.scrollWidth - bar.clientWidth,
        btnVisible: !btn.hidden && btn.getBoundingClientRect().width > 0,
        btnText: (btn.textContent || '').trim(),
        vw: window.innerWidth, docOverflow: document.documentElement.scrollWidth - window.innerWidth,
      };
    }""")
    print('  바 배치:', json.dumps(box, ensure_ascii=False))
    check('모바일 — 미리보기 바가 화면 안에 들어온다', box['barLeft'] >= 0 and box['barRight'] <= box['vw'] + 0.5, json.dumps(box, ensure_ascii=False))
    check('모바일 — 바 안쪽 가로 넘침 없음', box['overflowX'] <= 1, str(box['overflowX']))
    check('모바일 — 페이지 가로 넘침 없음', box['docOverflow'] <= 0, str(box['docOverflow']))
    check('모바일 — 🔁 전환 버튼이 보인다', box['btnVisible'] is True and '80A' in box['btnText'], json.dumps(box, ensure_ascii=False))
    check('모바일 — 미리보기 관경 50A', r.get('bore') == '50A', str(r.get('bore')))
    page.tap('#linkBarBore')
    page.wait_for_timeout(300)
    r2 = page.evaluate("() => window.__app.__route()")
    check('모바일 — 탭으로 80A 전환', r2.get('bore') == '80A', str(r2.get('bore')))
    shot(page, 'v126-09-mobile-toggled')
    real = [e for e in errs if 'releasePointerCapture' not in e]
    check('모바일 콘솔 오류 0', len(real) == 0, str(real[:3]))
    b.close()


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    file_checks()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 1000, 'height': 800})
        page = ctx.new_page()
        page.set_default_timeout(8000)
        errs = []
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=127', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.dirFrame','plan');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(700)
        page.evaluate(SETUP)
        case_valve_default(page)
        case_toggle(page)
        case_cmd_bore(page)
        case_pipe_departure(page)
        case_same_bore(page)
        case_reducer(page)
        case_forged(page)
        case_regress(page)
        real = [e for e in errs if 'releasePointerCapture' not in e]
        check('데스크톱 콘솔 오류 0', len(real) == 0, str(real[:3]))
        b.close()
        mobile_checks(pw)
    httpd.shutdown()
    ok = sum(1 for _, o, _ in results if o)
    print(f'\n=== {ok}/{len(results)} PASS')
    for n, o, d in results:
        if not o:
            print('  FAIL:', n, '—', d)
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
