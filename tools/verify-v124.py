#!/usr/bin/env python3
"""이지배관 v124(v1.0.35 · versionCode 37) 검증 — 부속 색 이어받기 + 엘보 모서리까지 장애물 회피.

사용자 제보(2026-12-16):
  ① 파란 엘보 끝에서 🔗 자동 잇기를 시작하면 새 배관·엘보가 기본 재질색으로 그려졌다.
     pipeColorNear 가 기존 **배관 중심선 50mm** 만 보아, 엘보 면(80A 114mm) 너머의 색을 못 찾았다.
     → 부속(엘보·45°엘보·티·밸브·레듀샤·플랜지 …)이 스스로 가진 색, 또는 그 부속의 다른 접속구에
       물린 배관의 색을 이어받는다.
  ② 우회로가 꺾이는 **엘보 모서리**가 뒤쪽 배관·은색 엘보와 겹쳤다.
     routeCollision 이 엘보 자리를 비운 직관 구간(pe.runs)만 재고 출발·도착 주변 반경(약 230mm)을
     통째로 빼 버려, 정작 엘보가 앉는 자리와 접속구 옆을 지나가는 배관을 아무도 재지 않았다.
     → 경로 전체(꺾임 모서리 포함)를 재고, 접속구에 **닿아 있는** 대상만 오탐에서 뺀다.
      1·2차 우회가 또 걸리면 3차까지 더 넓은 우회 높이·방향을 탐색한다.

로컬:
  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v124.py
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8902
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v124'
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
  a.__store = await import('./js/store.js?v=124');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  a.__clear = () => {
    a.focusView = null;
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.lastDirV = null;
    a.cmdCursor = { x: 0, y: 0.5, z: 0 };
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0; a.cmdBore = '80A';
    a.cmdMaterial = 'carbon'; a.dirFrame = 'plan';
    try { a.setLinkMode(false); } catch (e) {}
    a.setCmdConn('none', true);
    a.linkRoute = null;
    a.rebuild();
  };
  a.__look = (cx, cy, cz, tx, ty, tz) => {
    a.camAnim = null;
    a.camera.position.set(cx, cy, cz);
    a.controls.target.set(tx, ty, tz);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    a._orbitD = a.camera.position.distanceTo(a.controls.target);
  };
  a.__screenOf = (p) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const v = new a.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  a.__segDist = (p1, q1, p2, q2) => {
    const sub = (u, v) => ({ x: u.x - v.x, y: u.y - v.y, z: u.z - v.z });
    const dot = (u, v) => u.x * v.x + u.y * v.y + u.z * v.z;
    const add = (u, v, t) => ({ x: u.x + v.x * t, y: u.y + v.y * t, z: u.z + v.z * t });
    const len = (u) => Math.hypot(u.x, u.y, u.z);
    const d1 = sub(q1, p1), d2 = sub(q2, p2), r = sub(p1, p2);
    const A = dot(d1, d1), E = dot(d2, d2), F = dot(d2, r);
    const cl = (v) => Math.max(0, Math.min(1, v));
    let s = 0, t = 0;
    if (A <= 1e-12 && E <= 1e-12) return len(r);
    if (A <= 1e-12) { s = 0; t = cl(F / E); }
    else {
      const C = dot(d1, r);
      if (E <= 1e-12) { t = 0; s = cl(-C / A); }
      else {
        const B = dot(d1, d2), den = A * E - B * B;
        s = den > 1e-12 ? cl((B * F - C * E) / den) : 0;
        t = (B * s + F) / E;
        if (t < 0) { t = 0; s = cl(-C / A); }
        else if (t > 1) { t = 1; s = cl((B - C) / A); }
      }
    }
    return len(sub(add(p1, d1, s), add(p2, d2, t)));
  };
  // 부속 메시의 월드 상자 — 장애물 실측용
  a.__eqBox = (id) => {
    const obj = a.findObject({ kind: 'equipment', id });
    const b3 = new a.__three.Box3();
    const visit = (o) => {
      if (!o) return;
      if (o.isMesh && o.geometry) {
        if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
        if (o.geometry.boundingBox) b3.union(o.geometry.boundingBox.clone().applyMatrix4(o.matrixWorld));
      }
      (o.children || []).forEach(visit);
    };
    visit(obj);
    if (b3.isEmpty()) return null;
    return { min: { x: b3.min.x, y: b3.min.y, z: b3.min.z }, max: { x: b3.max.x, y: b3.max.y, z: b3.max.z } };
  };
  // 새로 만든 배관·엘보가 기존 배관·장비에 실제로 파고들었는지 실측한다 (중심선 간격 − 반지름 합)
  //  · 접속 대상(출발·도착 접속구에 닿아 있는 배관·부속)은 접속부 자체라 재지 않는다
  a.__clearance = (ids) => {
    const S = a.__store;
    const newPipes = new Set(ids.newPipeIds || []);
    const newEq = new Set(ids.newEqIds || []);
    const R = (bore, material) => S.boreOd(bore) / 2 + (((S.MATERIALS || {})[material] || {}).jacket || 0);
    const A = ids.A || null, B = ids.B || null;
    const near = (p, q) => (p && q && Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z) <= 0.035);
    const pipesAsTarget = new Set();
    const eqAsTarget = new Set();
    a.state.pipes.forEach((p) => {
      const pts = p.points || [];
      if (!pts.length) return;
      if (near(pts[0], A) || near(pts[0], B) || near(pts[pts.length - 1], A) || near(pts[pts.length - 1], B)) pipesAsTarget.add(p.id);
    });
    a.state.equipment.forEach((e) => {
      const ports = [];
      S.equipPorts(e).forEach((n) => { if (n && n.tip) ports.push(n.tip); });
      S.equipConnectFaces(e).forEach((n) => { if (n && n.tip) ports.push(n.tip); });
      if (ports.some((q) => near(q, A) || near(q, B))) eqAsTarget.add(e.id);
    });
    const obs = [];
    a.state.pipes.forEach((p) => {
      if (newPipes.has(p.id) || pipesAsTarget.has(p.id)) return;
      const pts = p.points || [];
      for (let i = 1; i < pts.length; i += 1) {
        obs.push({ id: p.id, kind: 'pipe', r: R(p.bore, p.material), a: pts[i - 1], b: pts[i] });
      }
    });
    a.state.equipment.forEach((e) => {
      if (newEq.has(e.id) || eqAsTarget.has(e.id)) return;
      const box = a.__eqBox(e.id);
      if (box) obs.push({ id: e.id, kind: 'eq', r: 0, box });
    });
    const gapOf = (d, ob) => d - (ob.r || 0);
    const pbd = (p, box) => {
      const dx = p.x < box.min.x ? box.min.x - p.x : (p.x > box.max.x ? p.x - box.max.x : 0);
      const dy = p.y < box.min.y ? box.min.y - p.y : (p.y > box.max.y ? p.y - box.max.y : 0);
      const dz = p.z < box.min.z ? box.min.z - p.z : (p.z > box.max.z ? p.z - box.max.z : 0);
      return Math.sqrt(dx * dx + dy * dy + dz * dz);
    };
    let minPath = Infinity, minElbow = Infinity, worst = null;
    // ① 경로(직관·꺾임 모두) — 선분마다 20mm 간격으로 실측
    (ids.pipePoints || []).forEach((pts) => {
      for (let i = 1; i < pts.length; i += 1) {
        const a0 = pts[i - 1], b0 = pts[i];
        const len = Math.hypot(b0.x - a0.x, b0.y - a0.y, b0.z - a0.z);
        const n = Math.max(4, Math.ceil(len / 0.02));
        for (let k = 0; k <= n; k += 1) {
          const u = k / n;
          const p = { x: a0.x + (b0.x - a0.x) * u, y: a0.y + (b0.y - a0.y) * u, z: a0.z + (b0.z - a0.z) * u };
          obs.forEach((ob) => {
            const d = ob.kind === 'pipe' ? a.__segDist(p, p, ob.a, ob.b) : pbd(p, ob.box);
            const g = gapOf(d, ob);
            if (g < minPath) { minPath = g; worst = { where: 'path', ob: ob.id, kind: ob.kind, d: +d.toFixed(4), g: +g.toFixed(4) }; }
          });
        }
      }
    });
    // ② 새로 서는 엘보 몸통 — 꺾임 모서리에서 엘보 외경 반지름
    (ids.elbows || []).forEach((eb) => {
      const re = S.boreOd(eb.bore) / 2;
      const c = { x: eb.x, y: eb.y, z: eb.z };
      obs.forEach((ob) => {
        const d = ob.kind === 'pipe' ? a.__segDist(c, c, ob.a, ob.b) : pbd(c, ob.box);
        const g = d - (ob.r || 0) - re;
        if (g < minElbow) { minElbow = g; worst = { where: 'elbow', ob: ob.id, kind: ob.kind, d: +d.toFixed(4), g: +g.toFixed(4) }; }
      });
    });
    return {
      minPath: minPath === Infinity ? null : +minPath.toFixed(4),
      minElbow: minElbow === Infinity ? null : +minElbow.toFixed(4),
      worst,
    };
  };
  return true;
}
"""

ROUTE_INFO = r"""
() => {
  const a = window.__app;
  const st = a.linkRoute;
  if (!st) return { err: 'no route', toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' };
  const r = st.cands[st.index];
  const pts = r.points;
  const unit = (p, q) => { const l = Math.hypot(q.x - p.x, q.y - p.y, q.z - p.z) || 1; return { x: (q.x - p.x) / l, y: (q.y - p.y) / l, z: (q.z - p.z) / l }; };
  let corners = 0;
  for (let i = 1; i < pts.length - 1; i += 1) {
    const u = unit(pts[i - 1], pts[i]), w = unit(pts[i], pts[i + 1]);
    if (u.x * w.x + u.y * w.y + u.z * w.z < 0.999) corners += 1;
  }
  const maxY = Math.max(...pts.map((p) => p.y));
  const minY = Math.min(...pts.map((p) => p.y));
  return {
    points: pts.map((p) => [+p.x.toFixed(4), +p.y.toFixed(4), +p.z.toFixed(4)]),
    n: pts.length, corners, maxY: +maxY.toFixed(4), minY: +minY.toFixed(4),
    elbows: (r.elbows || []).length,
    elbowBends: (r.elbows || []).map((e) => Math.round(e.bend)),
    len: +r.len.toFixed(3),
    colCount: r.colCount || 0, colOverlap: +(r.colOverlap || 0).toFixed(3),
    colHits: (r.colHits || []).map((h) => ({ id: h.id, kind: h.kind, name: h.name })),
    color: st.color || null,
    nCands: st.cands.length,
    info: (document.querySelector('#linkBarInfo') || {}).textContent || '',
    barShown: !(document.querySelector('#linkBar') || {}).hidden,
    toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
  };
}
"""

TAP = r"""
(t) => {
  const a = window.__app;
  const scr = a.__screenOf(t);
  a.handleCanvasTap({ clientX: scr.x, clientY: scr.y });
  return scr;
}
"""

COMMIT = r"""
(ids) => {
  const a = window.__app;
  const beforePipes = new Set(a.state.pipes.map((p) => p.id));
  const beforeEq = new Set(a.state.equipment.map((e) => e.id));
  if (!a.linkRoute) return { err: 'no route' };
  a.commitLinkRoute();
  const newPipes = a.state.pipes.filter((p) => !beforePipes.has(p.id));
  const newEq = a.state.equipment.filter((e) => !beforeEq.has(e.id));
  const out = {
    nPipes: newPipes.length,
    nElbows: newEq.length,
    pipeColors: newPipes.map((p) => p.color || null),
    elbowColors: newEq.map((e) => e.color || null),
    elbowTypes: newEq.map((e) => e.type),
    pipeBores: newPipes.map((p) => p.bore),
    toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
    linkMode: !!a.linkMode,
    newPipeIds: newPipes.map((p) => p.id),
    newEqIds: newEq.map((e) => e.id),
    pipePoints: newPipes.map((p) => p.points),
    elbows: newEq.map((e) => ({ id: e.id, x: e.x, y: e.y, z: e.z, bore: e.bore, type: e.type })),
  };
  const c = a.__clearance({ newPipeIds: out.newPipeIds, newEqIds: out.newEqIds, pipePoints: out.pipePoints, elbows: out.elbows, A: ids.A, B: ids.B });
  out.minPath = c.minPath; out.minElbow = c.minElbow; out.worst = c.worst;
  return out;
}
"""

# ── 씬 ①: 파란 엘보 끝에서 잇기 ──────────────────────────────────────────
# 80A 파란 배관 → 파란 90° 엘보(입구 −X · 출구 +Y) → 엘보 출구 면에서 자동 잇기 시작
SCENE_ELBOW_COLOR = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  const src = S.makePipe({ name: 'SRC-80A', bore: '80A', material: 'carbon', color: '#1f5fd0',
    points: [{ x: 0.2, y: 0.6, z: 0 }, { x: 1.086, y: 0.6, z: 0 }] });
  const el = S.makeEquipment('elbow', { name: 'EL-101', x: 1.2, y: 0.6, z: 0, bore: '80A',
    inDir: [-1, 0, 0], outDir: [0, 1, 0], rot: a.rotForDir({ x: 0, y: 1, z: 0 }, 0), color: '#1f5fd0' });
  const dst = S.makePipe({ name: 'DST-80A', bore: '80A', material: 'carbon',
    points: [{ x: 2.4, y: 1.4, z: 0 }, { x: 3.0, y: 1.4, z: 0 }] });
  a.state.pipes.push(src, dst); a.state.equipment.push(el);
  a.rebuild();
  const faces = S.equipConnectFaces(el);
  const up = faces.find((f) => Math.abs(f.axis.y) > 0.9) || faces[1];
  a.setCmdBore('80A');
  a.setCmdCursor({ ...up.tip }, true);
  a.__look(2.3, 2.3, 3.4, 1.4, 1.0, 0.0);
  a.setLinkMode(true);
  return { A: { ...up.tip }, B: { x: 2.4, y: 1.4, z: 0 }, elbowFaces: faces.map((f) => ({ nid: f.nid, tip: f.tip, axis: f.axis })) };
}
"""

# ── 씬 ②: 색이 없는 엘보 + 다른 다리에 파란 배관 ────────────────────────────
SCENE_ELBOW_LEGACY = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  const src = S.makePipe({ name: 'SRC-80A', bore: '80A', material: 'carbon', color: '#22c55e',
    points: [{ x: 0.2, y: 0.6, z: 0 }, { x: 1.086, y: 0.6, z: 0 }] });
  const el = S.makeEquipment('elbow', { name: 'EL-102', x: 1.2, y: 0.6, z: 0, bore: '80A',
    inDir: [-1, 0, 0], outDir: [0, 1, 0], rot: a.rotForDir({ x: 0, y: 1, z: 0 }, 0) });
  const dst = S.makePipe({ name: 'DST-80A', bore: '80A', material: 'carbon',
    points: [{ x: 2.4, y: 1.4, z: 0 }, { x: 3.0, y: 1.4, z: 0 }] });
  a.state.pipes.push(src, dst); a.state.equipment.push(el);
  a.rebuild();
  const faces = S.equipConnectFaces(el);
  const up = faces.find((f) => Math.abs(f.axis.y) > 0.9) || faces[1];
  a.setCmdBore('80A');
  a.setCmdCursor({ ...up.tip }, true);
  a.__look(2.3, 2.3, 3.4, 1.4, 1.0, 0.0);
  a.setLinkMode(true);
  return { A: { ...up.tip }, B: { x: 2.4, y: 1.4, z: 0 }, elbowColor: el.color };
}
"""

# ── 씬 ③: 우회로 꺾임 모서리 바로 뒤에 배관이 있는 경우 ────────────────────
# A(0,0.6,0) → B(2.4,1.4,0). 예전 코드는 +X 로 나간 뒤(x=2.149) 위로 꺾는 길을 골랐고,
# 그 꺾임 모서리에서 50mm 대각 뒤에 있는 80A 배관을 새 엘보가 파고들었다.
# pe.runs 는 꺾임마다 엘보 face(80A 114mm)만큼 비워 두므로 그 자리를 아무도 재지 않았다.
SCENE_CORNER = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  const src = S.makePipe({ name: 'SRC-80A', bore: '80A', material: 'carbon',
    points: [{ x: -0.6, y: 0.6, z: 0 }, { x: 0.0, y: 0.6, z: 0 }] });
  const behind = S.makePipe({ name: 'BACK-80A', bore: '80A', material: 'carbon',
    points: [{ x: 2.185, y: 0.565, z: -0.8 }, { x: 2.185, y: 0.565, z: 0.8 }] });
  const dst = S.makePipe({ name: 'DST-80A', bore: '80A', material: 'carbon',
    points: [{ x: 2.4, y: 1.4, z: 0 }, { x: 3.0, y: 1.4, z: 0 }] });
  a.state.pipes.push(src, behind, dst);
  a.rebuild();
  a.setCmdBore('80A');
  a.setCmdCursor({ x: 0, y: 0.6, z: 0 }, true);
  a.__look(2.2, 1.6, 2.6, 1.4, 0.9, 0.0);
  a.setLinkMode(true);
  return { A: { x: 0, y: 0.6, z: 0 }, B: { x: 2.4, y: 1.4, z: 0 }, behindId: behind.id };
}
"""

# ── 씬 ④: 파란 엘보 → 200A 메인 배관 + 그 위를 가로막는 80A 배관 (3차 우회) ──
SCENE_HERO = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  const src = S.makePipe({ name: 'SRC-80A', bore: '80A', material: 'carbon', color: '#1f5fd0',
    points: [{ x: 0.2, y: 0.6, z: 0 }, { x: 1.086, y: 0.6, z: 0 }] });
  const el = S.makeEquipment('elbow', { name: 'EL-103', x: 1.2, y: 0.6, z: 0, bore: '80A',
    inDir: [-1, 0, 0], outDir: [0, 1, 0], rot: a.rotForDir({ x: 0, y: 1, z: 0 }, 0), color: '#1f5fd0' });
  const main = S.makePipe({ name: 'MAIN-200A', bore: '200A', material: 'carbon',
    points: [{ x: 1.9, y: 0.714, z: -2.6 }, { x: 1.9, y: 0.714, z: 2.6 }] });
  const above = S.makePipe({ name: 'TOP-80A', bore: '80A', material: 'carbon',
    points: [{ x: 1.15, y: 1.02, z: -2.6 }, { x: 1.15, y: 1.02, z: 2.6 }] });
  const dst = S.makePipe({ name: 'DST-80A', bore: '80A', material: 'carbon',
    points: [{ x: 2.6, y: 0.714, z: 0 }, { x: 3.2, y: 0.714, z: 0 }] });
  a.state.pipes.push(src, main, above, dst); a.state.equipment.push(el);
  a.rebuild();
  const faces = S.equipConnectFaces(el);
  const up = faces.find((f) => Math.abs(f.axis.y) > 0.9) || faces[1];
  a.setCmdBore('80A');
  a.setCmdCursor({ ...up.tip }, true);
  a.__look(2.8, 2.6, 3.8, 1.6, 0.9, 0.0);
  a.setLinkMode(true);
  return { A: { ...up.tip }, B: { x: 2.6, y: 0.714, z: 0 }, mainId: main.id, aboveId: above.id };
}
"""


def shot(page, name):
    try:
        page.screenshot(path=f'{OUT}/{name}.png')
    except Exception as exc:
        print('   (스크린샷 건너뜀:', str(exc)[:60], ')')


def boot(pw, w=1000, h=800, dpr=1, mobile=False):
    b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
    kw = {'viewport': {'width': w, 'height': h}, 'device_scale_factor': dpr}
    if mobile:
        kw.update({'is_mobile': True, 'has_touch': True, 'device_scale_factor': 3})
    ctx = b.new_context(**kw)
    page = ctx.new_page()
    page.set_default_timeout(8000)
    errs = []
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
    page.goto(f'http://127.0.0.1:{PORT}/index.html?v=124', wait_until='networkidle')
    page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.dirFrame','plan');}")
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(700)
    page.evaluate(SETUP)
    return b, page, errs


def file_checks():
    ver = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json — 1.0.35 / versionCode 37 / v124',
          ver['versionName'] == '1.0.35' and ver['versionCode'] == 37 and ver['webVersion'] == 'v124', str(ver))
    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html 캐시 버스터 ?v=124', idx.count('?v=124') >= 2 and '?v=123' not in idx)
    jsall = ''.join(open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()
                    for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
    check('js 모듈 import 전부 ?v=124', '?v=123' not in jsall and '?v=124' in jsall)
    gradle = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts — versionCode 37 / 1.0.35', 'versionCode = 37' in gradle and 'versionName = "1.0.35"' in gradle)
    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html — easypipe-v1.0.35.apk · v1.0.34 없음', 'easypipe-v1.0.35.apk' in dl and 'v1.0.34' not in dl)
    apk = os.path.join(ROOT, ver['apk'])
    aab = os.path.join(ROOT, ver['aab'])
    check('APK 파일 있음', os.path.exists(apk), f"{ver['apk']} {os.path.getsize(apk) if os.path.exists(apk) else 0}B")
    check('AAB 파일 있음', os.path.exists(aab), f"{ver['aab']} {os.path.getsize(aab) if os.path.exists(aab) else 0}B")


def elbow_color_checks(page):
    print('\n# ① 파란 엘보 끝에서 자동 잇기 — 색 이어받기')
    s = page.evaluate(SCENE_ELBOW_COLOR)
    page.wait_for_timeout(350)
    print('  엘보 접속면:', json.dumps(s['elbowFaces'], ensure_ascii=False))
    page.evaluate(TAP, s['B'])
    page.wait_for_timeout(350)
    p = page.evaluate(ROUTE_INFO)
    if p.get('err'):
        check('파란 엘보 씬 — 잇기 미리보기', False, json.dumps(p, ensure_ascii=False)[:300])
        return
    print('  경로:', p['points'], '|', p['info'])
    check('파란 엘보 끝 — 미리보기 색이 파랑(#1f5fd0)', p['color'] == '#1f5fd0', str(p['color']))
    check('파란 엘보 끝 — 접속부 오탐 없음 (충돌 0)', p['colCount'] == 0, f"col={p['colCount']} {p['colHits']}")
    shot(page, 'v124-01-elbow-color-preview')
    k = page.evaluate(COMMIT, s)
    page.wait_for_timeout(400)
    if k.get('err'):
        check('파란 엘보 씬 — 🔗 연결 확정', False, json.dumps(k, ensure_ascii=False)[:200])
        return
    print('  확정:', json.dumps({x: k[x] for x in ('nPipes', 'nElbows', 'pipeColors', 'elbowColors', 'minPath', 'minElbow')}, ensure_ascii=False))
    check('새 배관 전부 파랑 이어받음', k['pipeColors'] and all(c == '#1f5fd0' for c in k['pipeColors']), str(k['pipeColors']))
    check('새 엘보도 파랑 이어받음', k['nElbows'] >= 1 and all(c == '#1f5fd0' for c in k['elbowColors']), str(k['elbowColors']))
    check('새 배관이 기존 배관·부속을 파고들지 않는다', k['minPath'] is not None and k['minPath'] >= -1e-3, str(k['worst']))
    shot(page, 'v124-02-elbow-color-done')

    print('\n# ② 색 없는 엘보 + 다른 다리에 색 배관 — 그 색을 이어받는다')
    s2 = page.evaluate(SCENE_ELBOW_LEGACY)
    page.wait_for_timeout(300)
    print('  엘보 color(기본값):', s2['elbowColor'])
    page.evaluate(TAP, s2['B'])
    page.wait_for_timeout(300)
    p2 = page.evaluate(ROUTE_INFO)
    check('부속 기본색은 이어받지 않고, 물린 배관 색(초록)을 이어받음',
          (not p2.get('err')) and p2['color'] == '#22c55e', str(p2.get('color')))
    k2 = page.evaluate(COMMIT, s2)
    page.wait_for_timeout(300)
    check('② 새 배관·엘보 모두 초록', (not k2.get('err')) and k2['pipeColors'] and all(c == '#22c55e' for c in k2['pipeColors'])
          and all(c == '#22c55e' for c in k2['elbowColors']), json.dumps([k2.get('pipeColors'), k2.get('elbowColors')], ensure_ascii=False))
    shot(page, 'v124-03-elbow-legacy-color')

    # 색 없는 라인은 기본(재질색) 유지
    nd = page.evaluate(r"""
    () => {
      const a = window.__app, S = a.__store;
      a.cancelLinkRoute(); a.__clear();
      const src = S.makePipe({ name: 'SRC', bore: '80A', points: [{ x: 0.2, y: 0.6, z: 0 }, { x: 0.9, y: 0.6, z: 0 }] });
      const el = S.makeEquipment('elbow', { name: 'EL', x: 1.014, y: 0.6, z: 0, bore: '80A',
        inDir: [-1, 0, 0], outDir: [0, 1, 0], rot: a.rotForDir({ x: 0, y: 1, z: 0 }, 0) });
      const dst = S.makePipe({ name: 'DST', bore: '80A', points: [{ x: 2.4, y: 0.714, z: 0 }, { x: 2.9, y: 0.714, z: 0 }] });
      a.state.pipes.push(src, dst); a.state.equipment.push(el);
      a.rebuild();
      const up = S.equipConnectFaces(el).find((f) => Math.abs(f.axis.y) > 0.9);
      a.setCmdBore('80A');
      a.setCmdCursor({ ...up.tip }, true);
      a.dirFrame = 'plan';
      a.runCommandLine('80a 오른쪽으로 800');
      const added = a.state.pipes.filter((p) => p.id !== src.id && p.id !== dst.id);
      return { added: added.length, colors: added.map((p) => p.color || null) };
    }
    """)
    check('색 없는 라인 이어 그리기 — 기본 재질색(색 없음) 유지',
          nd['added'] >= 1 and all(c is None for c in nd['colors']), json.dumps(nd, ensure_ascii=False))


def corner_checks(page):
    print('\n# ③ 우회로 꺾임 모서리 뒤 배관 — 엘보 모서리까지 피해 우회')
    s = page.evaluate(SCENE_CORNER)
    page.wait_for_timeout(350)
    page.evaluate(TAP, s['B'])
    page.wait_for_timeout(400)
    p = page.evaluate(ROUTE_INFO)
    if p.get('err'):
        check('꺾임 모서리 씬 — 잇기 미리보기', False, json.dumps(p, ensure_ascii=False)[:300])
        return
    print('  경로:', p['points'], '|', p['info'])
    check('모서리 뒤 배관을 피하는 길 선택 (충돌 0)', p['colCount'] == 0, f"col={p['colCount']} {p['colHits']}")
    shot(page, 'v124-04-corner-preview')
    k = page.evaluate(COMMIT, s)
    page.wait_for_timeout(400)
    if k.get('err'):
        check('꺾임 모서리 씬 — 🔗 연결 확정', False, json.dumps(k, ensure_ascii=False)[:200])
        return
    print('  확정:', json.dumps({x: k[x] for x in ('nPipes', 'nElbows', 'minPath', 'minElbow', 'worst')}, ensure_ascii=False))
    check('새 배관이 뒤쪽 배관을 파고들지 않는다', k['minPath'] is not None and k['minPath'] >= -1e-3, str(k['worst']))
    check('⭐ 새 엘보 몸통이 뒤쪽 배관과 겹치지 않는다 (모서리 실측 간격 ≥ 0)',
          k['minElbow'] is not None and k['minElbow'] >= -1e-3, str(k['worst']))
    shot(page, 'v124-05-corner-done')


def hero_checks(page):
    print('\n# ④ 파란 엘보 + 200A 메인 + 위를 막는 80A — 3차 우회 + 색 (대표 장면)')
    s = page.evaluate(SCENE_HERO)
    page.wait_for_timeout(400)
    page.evaluate(TAP, s['B'])
    page.wait_for_timeout(450)
    p = page.evaluate(ROUTE_INFO)
    if p.get('err'):
        check('대표 장면 — 잇기 미리보기', False, json.dumps(p, ensure_ascii=False)[:300])
        return
    print('  경로:', p['points'], '|', p['info'])
    check('대표 장면 — 장애물 완전 회피 (충돌 0)', p['colCount'] == 0, f"col={p['colCount']} {p['colHits']}")
    check('대표 장면 — 메인 배관 위로 넘어간다', p['maxY'] > 0.714 + 0.2163 / 2, f"maxY={p['maxY']}")
    check('대표 장면 — 미리보기 색 파랑', p['color'] == '#1f5fd0', str(p['color']))
    shot(page, 'v124-06-hero-preview')
    k = page.evaluate(COMMIT, s)
    page.wait_for_timeout(500)
    if k.get('err'):
        check('대표 장면 — 🔗 연결 확정', False, json.dumps(k, ensure_ascii=False)[:200])
        return
    print('  확정:', json.dumps({x: k[x] for x in ('nPipes', 'nElbows', 'minPath', 'minElbow', 'toast', 'worst')}, ensure_ascii=False))
    check('대표 장면 — 새 배관·엘보 모두 파랑', all(c == '#1f5fd0' for c in k['pipeColors']) and all(c == '#1f5fd0' for c in k['elbowColors']),
          json.dumps([k['pipeColors'], k['elbowColors']], ensure_ascii=False))
    check('대표 장면 — 기존 배관을 파고들지 않는다', k['minPath'] is not None and k['minPath'] >= -1e-3, str(k['worst']))
    check('대표 장면 — 엘보 모서리도 겹치지 않는다', k['minElbow'] is not None and k['minElbow'] >= -1e-3, str(k['worst']))
    shot(page, 'v124-07-hero-done')
    page.evaluate("() => { const a = window.__app; a.focusView = 'reset'; a.__look(2.0, 1.7, 2.6, 1.5, 0.85, 0); }")
    page.wait_for_timeout(250)
    shot(page, 'v124-08-hero-iso')


def mobile_checks(pw):
    print('\n# ⑤ 모바일 390×844 — 파란 엘보 잇기')
    b, page, errs = boot(pw, 390, 844, mobile=True)
    s = page.evaluate(SCENE_ELBOW_COLOR)
    page.wait_for_timeout(400)
    # 세로 화면은 가로보다 훨씬 좁게 보인다 — 전체가 들어오게 카메라를 뒤로
    page.evaluate("() => { const a = window.__app; a.__look(3.7, 2.9, 5.2, 1.5, 1.0, 0); }")
    page.wait_for_timeout(200)
    page.evaluate(TAP, s['B'])
    page.wait_for_timeout(400)
    p = page.evaluate(ROUTE_INFO)
    if p.get('err'):
        check('모바일 — 잇기 미리보기', False, json.dumps(p, ensure_ascii=False)[:300])
    else:
        check('모바일 — 파란 엘보에서 색 이어받음', p['color'] == '#1f5fd0', str(p['color']))
        check('모바일 — 미리보기 바 표시', p['barShown'], p['info'])
        shot(page, 'v124-09-mobile-preview')
        k = page.evaluate(COMMIT, s)
        page.wait_for_timeout(400)
        shot(page, 'v124-10-mobile-done')
        if not k.get('err'):
            check('모바일 — 새 배관·엘보 파랑', all(c == '#1f5fd0' for c in k['pipeColors']) and all(c == '#1f5fd0' for c in k['elbowColors']),
                  json.dumps([k['pipeColors'], k['elbowColors']], ensure_ascii=False))
    real = [e for e in errs if 'releasePointerCapture' not in e]
    check('모바일 콘솔 오류 0', len(real) == 0, str(real[:3]))
    b.close()


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    file_checks()
    with sync_playwright() as pw:
        b, page, errs = boot(pw)
        elbow_color_checks(page)
        corner_checks(page)
        hero_checks(page)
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
