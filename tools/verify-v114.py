#!/usr/bin/env python3
"""이지배관 v114 검증 — 7개 항목을 헤드리스 크로미움으로 실제 화면에서 확인한다.

① 레듀샤 2차 관경 연동          (#42860)
② 엘보 자유 각도·자동 조준      (#42961)
③ 🔗 잇기 정석 경로·엘보 삽입   (#43059·#43080·#43096)
④ 티 '분기구로 붙이기'          (#43104)
⑤ '연결된 것 모두' 10mm 정밀화   (#43142)
⑥ 배관 색상 구분                (#43171)
⑦ 메모(부속 메모·독립 메모)      (#43193)

로컬:
  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v114.py
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8894
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v114'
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


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=114');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  a.dirFrame = 'plan';
  a.controls.minDistance = 0.12;
  // 화면 투영·탭 확인용 도우미
  a.__screenOf = (p) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const v = new a.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  a.__tap = (p) => {
    const s = a.__screenOf(p);
    a.handleCanvasTap({ clientX: s.x, clientY: s.y });
    return s;
  };
  // 속성창 고스트 탭 잠금(모바일 대비)을 실제 손가락처럼 통과하는 클릭
  a.__clickEl = (el) => {
    if (!el) return false;
    el.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true }));
    el.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, cancelable: true }));
    el.click();
    return true;
  };
  a.__look = (cx, cy, cz, dist, tx, ty, tz) => {
    a.camAnim = null;
    const d = dist || 2.2;
    a.camera.position.set(cx, cy, cz);
    a.controls.target.set(tx, ty, tz);
    a.controls.update();
    return true;
  };
  a.__clear = () => {
    a.state.equipment.length = 0;
    a.state.pipes.length = 0;
    a.state.notes = [];
    a.selection = null;
    a.multiSel = [];
    a.multiMode = false;
    a.rebuild();
    try { a.setDrawerOpen(false); } catch (e) {}
    const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
    return true;
  };
  a.__clear();
  window.dispatchEvent(new Event('resize'));
  return true;
}
"""

# ── ① 레듀샤 2차 관경 연동 ────────────────────────────────────────────────
SCENE1 = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  a.__clear();
  const y = 0.5;
  // 125A 배관 → 레듀샤(125A→50A) → 게이트밸브(125A) → 125A 배관
  const red = S.makeEquipment('reducer', { name: 'R-1 레듀샤', x: 1.4, y, z: 0, bore1: '125A', bore2: '50A', dir: [1, 0, 0], conn: 'none' });
  a.state.equipment.push(red);
  let f = S.equipConnectFaces(red);
  const fa = f.find((x) => x.nid === 'faceA');
  const fb = f.find((x) => x.nid === 'faceB');
  a.state.pipes.push(S.makePipe({ name: '배관-1', bore: '125A', points: [{ x: 0.5, y, z: 0 }, { ...fa.tip }] }));
  const valve = S.makeEquipment('valve', { name: 'G-1 게이트밸브', x: +(fb.tip.x + 0.2).toFixed(3), y, z: 0, bore: '125A', dir: [1, 0, 0], conn: 'flange' });
  a.state.equipment.push(valve);
  // 왼쪽 플랜지 면을 레듀샤 출구에 0mm로 맞춘다(밸브 길이는 관경 표를 따른다)
  let v0 = S.equipConnectFaces(valve);
  const vl0 = v0.find((x) => x.tip.x < valve.x);
  valve.x = +(valve.x + (fb.tip.x - vl0.tip.x)).toFixed(3);
  f = S.equipConnectFaces(valve);
  const vL = f.find((x) => x.tip.x < valve.x);
  const vR = f.find((x) => x.tip.x > valve.x);
  a.state.pipes.push(S.makePipe({ name: '배관-2', bore: '125A', points: [{ ...vR.tip }, { x: 3.0, y, z: 0 }] }));
  a.rebuild();
  a.select('equipment', red.id);
  return {
    red: red.id, valve: valve.id,
    faces: S.equipConnectFaces(red).map((x) => ({ nid: x.nid, tip: x.tip })),
    valveFaces: S.equipConnectFaces(valve).map((x) => ({ nid: x.nid, tip: x.tip })),
    valveBore: valve.bore, valveH: valve.h,
    pipeBores: a.state.pipes.map((p) => p.bore),
    vLeft: vL.tip,
  };
}
"""

CHANGE_BORE2 = r"""
(bore) => {
  const a = window.__app;
  const sel = document.querySelector('#propBody select[data-f="bore2"]');
  if (!sel) return { err: 'no select' };
  sel.value = bore;
  sel.dispatchEvent(new Event('input', { bubbles: true }));
  const S = a.__store;
  const red = a.state.equipment.find((e) => e.type === 'reducer');
  const valve = a.state.equipment.find((e) => e.type === 'valve');
  return {
    bore2: red.bore2,
    valveBore: valve.bore,
    valveH: valve.h,
    valveFlangeOd: S.flangeOd(valve.bore),
    cmdBore: a.cmdBore,
    pipeBores: a.state.pipes.map((p) => ({ name: p.name, bore: p.bore })),
    faces: S.equipConnectFaces(red).map((x) => ({ nid: x.nid, tip: x.tip })),
    valveFaces: S.equipConnectFaces(valve).map((x) => ({ nid: x.nid, tip: x.tip })),
    toast: (document.querySelector('#toast') || {}).textContent || '',
  };
}
"""

# ── ② 엘보 자동 조준 ──────────────────────────────────────────────────────
SCENE2 = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  a.__clear();
  const y = 0.5;
  // 세로로 올라온 배관 끝에 90° 엘보가 물려 있다 (legA가 아래 배관을 봄)
  const el = S.makeEquipment('elbow', { name: 'EL-1 90° 엘보', x: 1.0, y: 1.2, z: 0, bore: '100A', inDir: [0, -1, 0], outDir: [1, 0, 0], conn: 'none' });
  a.state.equipment.push(el);
  let f = S.equipConnectFaces(el);
  const legA = f.find((x) => x.nid === 'legA');
  a.state.pipes.push(S.makePipe({ name: '배관-1', bore: '100A', points: [{ x: 1.0, y: 0.2, z: 0 }, { ...legA.tip }] }));
  // 상대 — 대각으로 비스듬히 떨어진 배관 끝
  const target = { x: 2.3, y: 0.55, z: 0.7 };
  a.state.pipes.push(S.makePipe({ name: '배관-2', bore: '100A', points: [{ x: 2.3, y: 0.55, z: 1.8 }, { ...target }] }));
  a.rebuild();
  a.select('equipment', el.id);
  a.__look(0.2, 1.6, 2.2, 2.6, 1.6, 0.9, 0.5);
  return {
    el: el.id,
    legA: legA.tip,
    target,
    faces: S.equipConnectFaces(el).map((x) => ({ nid: x.nid, tip: x.tip })),
    bend: S.elbowBendOf(el),
    dims: S.elbowDims('elbow', '100A'),
  };
}
"""

AIM_TAP = r"""
(t) => {
  const a = window.__app;
  const el = a.state.equipment.find((e) => e.type === 'elbow');
  a.select('equipment', el.id);
  a.armAimElbow(el);
  const armed = !!a.aimPick;
  const scr = a.__tap(t);
  const S = a.__store;
  const faces = S.equipConnectFaces(el);
  const legB = faces.find((x) => x.nid === 'legB');
  const newPipe = a.state.pipes.find((p) => p.name.indexOf('배관-3') === 0 || (p.points && p.points.length === 2
    && Math.hypot(p.points[0].x - legB.tip.x, p.points[0].y - legB.tip.y, p.points[0].z - legB.tip.z) < 0.002));
  return {
    armed,
    screen: scr,
    outDir: el.outDir,
    center: { x: el.x, y: el.y, z: el.z },
    legB,
    bend: S.elbowBendOf(el),
    face: S.elbowDims(el.type, el.bore, S.elbowBendOf(el)).face,
    pipes: a.state.pipes.map((p) => ({ name: p.name, points: p.points })),
    newPipe: newPipe ? newPipe.points : null,
    aimPick: a.aimPick,
    toast: (document.querySelector('#toast') || {}).textContent || '',
  };
}
"""

NUM_ANGLE = r"""
() => {
  const a = window.__app;
  const el = a.state.equipment.find((e) => e.type === 'elbow');
  a.select('equipment', el.id);
  const out = {};
  const inp = document.querySelector('#propBody input[data-rotf="yaw"]');
  out.hasInput = !!inp;
  if (inp) {
    inp.value = '30';
    inp.dispatchEvent(new Event('change', { bubbles: true }));
    out.yaw = el.yaw;
  }
  // ±1° 미세 회전 (위·아래)
  const b1 = document.querySelector('#propBody button[data-act="rot3"][data-k="pitch"][data-d="1"]');
  out.hasPlus1 = !!b1;
  a.__clickEl(b1);
  out.pitch1 = el.pitch;
  const b5 = document.querySelector('#propBody button[data-act="rot3"][data-k="pitch"][data-d="5"]');
  a.__clickEl(b5);
  out.pitch6 = el.pitch;
  const bm1 = document.querySelector('#propBody button[data-act="rot3"][data-k="pitch"][data-d="-1"]');
  a.__clickEl(bm1);
  out.pitch5 = el.pitch;
  // 각도 직접 입력칸 3개(좌우·위아래·축)가 모두 있는가
  out.fields = Array.from(document.querySelectorAll('#propBody input[data-rotf]')).map((n) => n.dataset.rotf);
  out.hasAimBtn = !!document.querySelector('#propBody button[data-act="aim"]');
  return out;
}
"""

# ── ③ 🔗 잇기 정석 경로 ───────────────────────────────────────────────────
SCENE3 = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  a.__clear();
  // A — 위로 뻗은 티 분기 끝 (시작 포트)
  const tee = S.makeEquipment('tee', { name: 'T-1 티', x: 0.4, y: 0.9, z: 0, bore1: '100A', bore2: '100A', dir: [1, 0, 0], branch: 'up', conn: 'none' });
  a.state.equipment.push(tee);
  const tp = S.teePorts(tee).find((p) => p.nid === 'branch');
  // B — 오른쪽 대각에 열린 배관 끝 (배관이 +X 쪽으로 뻗어 있어 끝면이 −X를 봄)
  const target = { x: 2.6, y: tp.tip.y + 0.62, z: 0.5 };
  a.state.pipes.push(S.makePipe({ name: '배관-B', bore: '100A', points: [{ x: 3.4, y: target.y, z: 0.5 }, { ...target }] }));
  a.rebuild();
  a.setCmdCursor({ ...tp.tip }, true);
  a.__look(0.2, 2.2, 2.8, 3.2, 1.4, 1.1, 0.3);
  a.setLinkMode(true);
  return { tip: tp.tip, axis: tp.axis, target, teeId: tee.id };
}
"""

LINK_TAP = r"""
(t) => {
  const a = window.__app;
  const scr = a.__tap(t);
  const st = a.linkRoute;
  if (!st) return { err: 'no route', toast: (document.querySelector('#toast') || {}).textContent || '' };
  const r = st.cands[st.index];
  // 꺾임(내부 꼭짓점) 개수와 엘보 개수 — 모든 모서리에 엘보가 서야 한다
  const pts = r.points;
  let corners = 0;
  const diag = [];
  for (let i = 1; i < pts.length - 1; i += 1) {
    const u = { x: pts[i].x - pts[i - 1].x, y: pts[i].y - pts[i - 1].y, z: pts[i].z - pts[i - 1].z };
    const w = { x: pts[i + 1].x - pts[i].x, y: pts[i + 1].y - pts[i].y, z: pts[i + 1].z - pts[i].z };
    const lu = Math.hypot(u.x, u.y, u.z) || 1;
    const lw = Math.hypot(w.x, w.y, w.z) || 1;
    const dot = (u.x * w.x + u.y * w.y + u.z * w.z) / (lu * lw);
    if (dot < 0.999) corners += 1;
  }
  for (let i = 1; i < pts.length; i += 1) {
    const d = [Math.abs(pts[i].x - pts[i - 1].x), Math.abs(pts[i].y - pts[i - 1].y), Math.abs(pts[i].z - pts[i - 1].z)];
    const nz = d.filter((v) => v > 0.002).length;
    if (nz > 1) diag.push(i);
  }
  const first = { x: pts[1].x - pts[0].x, y: pts[1].y - pts[0].y, z: pts[1].z - pts[0].z };
  const lf = Math.hypot(first.x, first.y, first.z) || 1;
  const last = { x: pts[pts.length - 1].x - pts[pts.length - 2].x, y: pts[pts.length - 1].y - pts[pts.length - 2].y, z: pts[pts.length - 1].z - pts[pts.length - 2].z };
  const ll = Math.hypot(last.x, last.y, last.z) || 1;
  return {
    screen: scr,
    nCands: st.cands.length,
    info: (document.querySelector('#linkBarInfo') || {}).textContent || '',
    barShown: !(document.querySelector('#linkBar') || {}).hidden,
    points: pts,
    corners,
    elbows: (r.elbows || []).map((e) => ({ type: e.type, at: e.at })),
    diag,
    firstDir: { x: first.x / lf, y: first.y / lf, z: first.z / lf },
    lastDir: { x: last.x / ll, y: last.y / ll, z: last.z / ll },
    len: r.len,
    target: st.target.p,
  };
}
"""

LINK_ALT_COMMIT = r"""
() => {
  const a = window.__app;
  const st = a.linkRoute;
  if (!st) return { err: 'no route' };
  const first = st.cands[st.index];
  // 🔀 다른 길 — 후보가 2개 이상이면 다른 경로로 바뀐다
  const before = JSON.stringify(first.points);
  a.cycleLinkRoute();
  const alt = a.linkRoute ? a.linkRoute.cands[a.linkRoute.index] : null;
  const altChanged = !!alt && JSON.stringify(alt.points) !== before;
  if (altChanged) { a.cycleLinkRoute(); }   // 원래 길로 되돌린다
  // 🔗 연결 — 확정
  a.commitLinkRoute();
  const S = a.__store;
  const pipes = a.state.pipes.map((p) => ({ name: p.name, points: p.points, bore: p.bore }));
  const newPipes = pipes.filter((p) => p.name.indexOf('배관-B') !== 0);
  const elbows = a.state.equipment.filter((e) => e.type === 'elbow' || e.type === 'elbow45');
  // 이어진 자리 — 배관 끝과 엘보 면이 0mm 로 붙었는가
  const faces = elbows.flatMap((e) => S.equipConnectFaces(e));
  const near = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z);
  let joined = 0;
  faces.forEach((f) => {
    if (newPipes.some((p) => p.points.some((q) => near(q, f.tip) < 0.002))) joined += 1;
  });
  return {
    altChanged,
    barHidden: !!(document.querySelector('#linkBar') || {}).hidden,
    linkMode: a.linkMode,
    nCands: st.cands.length,
    pipes: newPipes,
    elbows: elbows.map((e) => ({ type: e.type, x: e.x, y: e.y, z: e.z, bend: S.elbowBendOf(e) })),
    joined,
    nFaces: faces.length,
    cursor: a.cmdCursor,
    toast: (document.querySelector('#toast') || {}).textContent || '',
  };
}
"""

# ── ④ 티 분기구로 붙이기 ──────────────────────────────────────────────────
SCENE4 = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  a.__clear();
  const y = 0.5;
  a.state.pipes.push(S.makePipe({ name: '배관-1', bore: '100A', points: [{ x: 0.2, y, z: 0 }, { x: 1.2, y, z: 0 }] }));
  const tee = S.makeEquipment('tee', { name: 'T-1 티', x: 1.2, y, z: 0, bore1: '100A', bore2: '100A', dir: [1, 0, 0], branch: 'up', conn: 'none' });
  a.state.equipment.push(tee);
  a.rebuild();
  a.select('equipment', tee.id);
  a.__look(0.4, 1.3, 1.8, 2.0, 1.0, 0.5, 0);
  return { tee: tee.id, pipeEnd: { x: 1.2, y, z: 0 }, ports: S.teePorts(tee).map((p) => ({ nid: p.nid, tip: p.tip, axis: p.axis })) };
}
"""

TEE_BRANCH = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  const tee = a.state.equipment.find((e) => e.type === 'tee');
  a.select('equipment', tee.id);
  const btn = document.querySelector('#propBody button[data-act="teeBranch"]');
  const hasBtn = !!btn;
  a.__clickEl(btn);
  const p1 = S.teePorts(tee);
  const b1 = p1.find((p) => p.nid === 'branch');
  const rA1 = p1.find((p) => p.nid === 'runA');
  const rB1 = p1.find((p) => p.nid === 'runB');
  // 한 번 더 누르면 직진이 90° 돌아간다
  const btn2 = document.querySelector('#propBody button[data-act="teeBranch"]');
  a.__clickEl(btn2);
  const p2 = S.teePorts(tee);
  const b2 = p2.find((p) => p.nid === 'branch');
  const rA2 = p2.find((p) => p.nid === 'runA');
  const dot = (u, v) => u.x * v.x + u.y * v.y + u.z * v.z;
  return {
    hasBtn,
    branch: { tip: b1.tip, axis: b1.axis },
    runA: { tip: rA1.tip, axis: rA1.axis },
    runB: { tip: rB1.tip, axis: rB1.axis },
    branch2: { tip: b2.tip, axis: b2.axis },
    runA2: { axis: rA2.axis },
    perpA: dot(rA1.axis, b1.axis),
    perpB: dot(rB1.axis, b1.axis),
    opposite: dot(rA1.axis, rB1.axis),
    cycleDot: dot(rA1.axis, rA2.axis),
    mateNid: tee.mateNid,
    toast: (document.querySelector('#toast') || {}).textContent || '',
  };
}
"""

# ── ⑤ 연결된 것 모두 10mm ─────────────────────────────────────────────────
SCENE5 = r"""
(gap) => {
  const a = window.__app;
  const S = a.__store;
  a.__clear();
  const y = 0.5;
  // A 계통 — 배관 1 + 밸브 + 배관 2 (0mm로 딱 붙음)
  const valve = S.makeEquipment('valve', { name: 'A-밸브', x: 1.0, y, z: 0, bore: '50A', dir: [1, 0, 0], conn: 'flange' });
  a.state.equipment.push(valve);
  const f = S.equipConnectFaces(valve);
  const vL = f.find((q) => q.tip.x < valve.x);
  const vR = f.find((q) => q.tip.x > valve.x);
  a.state.pipes.push(S.makePipe({ name: 'A-배관1', bore: '50A', points: [{ x: 0.2, y, z: 0 }, { ...vL.tip }] }));
  a.state.pipes.push(S.makePipe({ name: 'A-배관2', bore: '50A', points: [{ ...vR.tip }, { x: 1.8, y, z: 0 }] }));
  // B 계통 — A-배관2 끝에서 gap(m) 만큼 띄운 배관 (같은 축)
  const bStart = { x: 1.8 + gap, y, z: 0 };
  a.state.pipes.push(S.makePipe({ name: 'B-배관1', bore: '50A', points: [bStart, { x: 1.8 + gap + 1.0, y, z: 0 }] }));
  a.state.pipes.push(S.makePipe({ name: 'B-배관2', bore: '50A', points: [{ x: 1.8 + gap + 1.0, y, z: 0 }, { x: 1.8 + gap + 1.0, y, z: 0.8 }] }));
  a.rebuild();
  a.select('equipment', valve.id);
  a.linkAllConnected();
  const names = a.selectionList().map((s) => (a.state.equipment.find((e) => e.id === s.id)
    || a.state.pipes.find((p) => p.id === s.id) || {}).name);
  return { names, n: names.length };
}
"""

# ── ⑥ 배관 색상 ──────────────────────────────────────────────────────────
SCENE6 = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  a.__clear();
  const y = 0.5;
  const p1 = S.makePipe({ name: '냉수-1', bore: '50A', points: [{ x: 0.2, y, z: 0 }, { x: 1.6, y, z: 0 }] });
  const p2 = S.makePipe({ name: '온수-1', bore: '50A', points: [{ x: 0.2, y, z: 0.6 }, { x: 1.6, y, z: 0.6 }] });
  a.state.pipes.push(p1, p2);
  const valve = S.makeEquipment('valve', { name: 'V-1', x: 2.2, y, z: 0, bore: '50A', dir: [1, 0, 0], conn: 'flange' });
  a.state.equipment.push(valve);
  a.rebuild();
  a.select('pipe', p1.id);
  return {
    p1: p1.id, p2: p2.id, valve: valve.id,
    hasPicker: !!document.querySelector('#propBody input[type="color"][data-f="color"]'),
    chips: document.querySelectorAll('#propBody button[data-act="pcol"]').length,
  };
}
"""

COLOR_ONE = r"""
() => {
  const a = window.__app;
  const chip = document.querySelector('#propBody button[data-act="pcol"][data-col="#3b82f6"]');
  const hasChips = !!chip && document.querySelectorAll('#propBody button[data-act="pcol"]').length >= 8;
  a.__clickEl(chip);
  const p1 = a.state.pipes[0];
  let meshHits = 0;
  a.root.traverse((o) => {
    if (o.isMesh && o.material && o.material.color && o.material.color.getHexString() === '3b82f6') meshHits += 1;
  });
  const dot = (document.querySelector('#pipeList li.active .dot') || {}).style;
  return { hasChips, p1Color: p1.color, meshHits, listDot: dot ? dot.background : null };
}
"""

COLOR_MULTI = r"""
() => {
  const a = window.__app;
  const p1 = a.state.pipes[0];
  const p2 = a.state.pipes[1];
  const valve = a.state.equipment[0];
  a.selection = { kind: 'pipe', id: p1.id };
  a.multiSel = [{ kind: 'pipe', id: p2.id }, { kind: 'equipment', id: valve.id }];
  a.multiMode = true;
  a.renderProps();
  return { chips: document.querySelectorAll('#propBody button[data-act="pcol"]').length };
}
"""

COLOR_MULTI_CLICK = r"""
() => {
  const a = window.__app;
  const p1 = a.state.pipes[0];
  const p2 = a.state.pipes[1];
  const valve = a.state.equipment[0];
  const red = document.querySelector('#propBody button[data-act="pcol"][data-col="#ef4444"]');
  a.__clickEl(red);
  const multi = { p1: p1.color, p2: p2.color, valve: valve.color };
  const back = document.querySelector('#propBody button[data-act="pcol"][data-col=""]');
  a.__clickEl(back);
  const reset = { p1: p1.color || null, p2: p2.color || null, valve: valve.color };
  return { multi, reset };
}
"""


# ── ⑦ 메모 ───────────────────────────────────────────────────────────────
SCENE7 = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  a.__clear();
  const y = 0.5;
  const p1 = S.makePipe({ name: '메모배관', bore: '50A', points: [{ x: 0.3, y, z: 0 }, { x: 2.0, y, z: 0 }] });
  a.state.pipes.push(p1);
  a.rebuild();
  a.select('pipe', p1.id);
  const inp = document.querySelector('#propBody input[data-f="memo"]');
  const hasInput = !!inp;
  if (inp) {
    inp.value = '냉수 공급 메인';
    inp.dispatchEvent(new Event('input', { bubbles: true }));
  }
  const labels = Array.from(document.querySelectorAll('#memoLayer .memo-label')).map((el) => el.textContent);
  a.setCmdCursor({ x: 1.0, y: 0.8, z: 0.4 }, true);
  const hasBtn = !!document.querySelector('#btnMemo');
  if (hasBtn) document.querySelector('#btnMemo').click();
  const noteInp = document.querySelector('#noteText');
  const modalOpen = !!noteInp;
  if (noteInp) noteInp.value = '철거 예정';
  const act = document.querySelector('#modalActions button');
  a.__clickEl(act);
  const notes = (a.state.notes || []).map((n) => ({ id: n.id, text: n.text, x: n.x, y: n.y, z: n.z }));
  const labels2 = Array.from(document.querySelectorAll('#memoLayer .memo-label')).map((el) => el.textContent);
  return { hasInput, hasBtn, modalOpen, memo: p1.memo, labels, notes, labels2, noteLayerCount: document.querySelectorAll('#memoLayer .memo-label').length };
}
"""

NOTE_EDIT = r"""
() => {
  const a = window.__app;
  const note = (a.state.notes || [])[0];
  if (!note) return { err: 'no note' };
  a.openNoteEditor(note.id);
  const inp = document.querySelector('#noteText');
  if (inp) inp.value = '철거 예정 (내일)';
  const mvBtn = document.querySelector('#modalBody [data-nmv="x:1"]');
  a.__clickEl(mvBtn);          // 오른쪽 100mm
  const inp2 = document.querySelector('#noteText');
  if (inp2) inp2.value = '철거 예정 (내일)';
  const btnSave = document.querySelectorAll('#modalActions button')[0];
  a.__clickEl(btnSave);
  const after = (a.state.notes || [])[0];
  const labels = Array.from(document.querySelectorAll('#memoLayer .memo-label')).map((el) => el.textContent);
  // 삭제
  a.openNoteEditor(after.id);
  const btnDel = document.querySelectorAll('#modalActions button')[1];
  a.__clickEl(btnDel);
  const left = (a.state.notes || []).length;
  const labelsAfterDel = Array.from(document.querySelectorAll('#memoLayer .memo-label')).map((el) => el.textContent);
  // 되돌리기 — 삭제가 Undo로 되살아난다
  a.undo();
  const restored = (a.state.notes || []).length;
  return {
    text: after.text, x: after.x, labels, left, labelsAfterDel, restored,
    labelsRestored: Array.from(document.querySelectorAll('#memoLayer .memo-label')).map((el) => el.textContent),
  };
}
"""

NOTE_SAVE = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  const p = a.state.pipes[0];
  if (p && !p.memo) p.memo = '냉수 공급 메인';
  a.state.notes = a.state.notes || [];
  if (!a.state.notes.length) a.state.notes.push({ id: 'ntest', text: '저장 확인', x: 1, y: 0.8, z: 0.4 });
  const json = JSON.parse(JSON.stringify(a.state));
  const back = S.normalizeState(json);
  return {
    pipeMemo: (back.pipes[0] || {}).memo,
    notes: (back.notes || []).map((n) => n.text),
  };
}
"""


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 900, 'height': 780}, device_scale_factor=2)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=114', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(700)
        page.evaluate(SETUP)

        # ── ① 레듀샤 2차 관경 연동
        print('\n# ① 레듀샤 2차 관경 연동 (#42860)')
        s1 = page.evaluate(SCENE1)
        page.wait_for_timeout(300)
        page.screenshot(path=f'{OUT}/v114-1-before.png')
        r1 = page.evaluate(CHANGE_BORE2, '80A')
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/v114-1-after.png')
        print('  before:', s1['valveBore'], s1['pipeBores'], s1['valveH'])
        print('  after :', r1['valveBore'], r1['pipeBores'], r1['cmdBore'], r1['valveH'])
        check('레듀샤 bore2 = 80A 적용', r1['bore2'] == '80A', str(r1['bore2']))
        check('출구 밸브 관경이 80A로 동기화', r1['valveBore'] == '80A', str(r1['valveBore']))
        pb = {p['name']: p['bore'] for p in r1['pipeBores']}
        check('출구 뒤 배관은 80A · 입구(125A) 배관은 그대로',
              pb.get('배관-2') == '80A' and pb.get('배관-1') == '125A', str(pb))
        check('작업 관경(cmdBore) 80A', r1['cmdBore'] == '80A', str(r1['cmdBore']))
        fa = next((x for x in r1['faces'] if x['nid'] == 'faceB'), None)
        vf = sorted(r1['valveFaces'], key=lambda x: abs(x['tip']['x'] - (fa['tip']['x'] if fa else 0)))[0] if fa else None
        gap = abs(fa['tip']['x'] - vf['tip']['x']) if (fa and vf) else 9
        check('레듀샤 출구 ↔ 밸브 면 0mm 유지', gap < 0.002, f'틈 {gap * 1000:.1f}mm')
        check('밸브 플랜지가 80A 크기(185mm)로 줄어듦',
              abs(r1['valveFlangeOd'] - 0.185) < 1e-6 and r1['valveH'] < s1['valveH'],
              f"flangeOd {r1['valveFlangeOd']} · h {s1['valveH']}→{r1['valveH']}")

        # ── ② 엘보 자동 조준
        print('\n# ② 엘보 자유 각도·자동 조준 (#42961)')
        s2 = page.evaluate(SCENE2)
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/v114-2-before.png')
        n2 = page.evaluate(NUM_ANGLE)
        print('  각도 입력:', n2)
        check('각도 직접 입력칸 3축(yaw·pitch·roll)', n2['fields'] == ['yaw', 'pitch', 'roll'], str(n2['fields']))
        check('숫자 입력 30° 적용', n2.get('yaw') == 30, str(n2.get('yaw')))
        check('±1°·±5° 미세 회전', n2.get('hasPlus1') and n2.get('pitch1') == 1 and n2.get('pitch6') == 6
              and n2.get('pitch5') == 5, f"{n2.get('pitch1')}/{n2.get('pitch6')}/{n2.get('pitch5')}")
        check('🎯 자동 조준 버튼 있음', bool(n2.get('hasAimBtn')), str(n2.get('hasAimBtn')))
        # 회전값을 되돌리고 자동 조준
        page.evaluate("() => { const a=window.__app; const el=a.state.equipment.find(e=>e.type==='elbow'); el.yaw=0; delete el.yaw; el.pitch=0; delete el.pitch; a.refreshScene(); a.select('equipment', el.id); }")
        s2b = page.evaluate(SCENE2)
        page.evaluate("() => window.__app.__look(0.2, 1.6, 2.2, 2.6, 1.6, 0.9, 0.5)")
        page.wait_for_timeout(300)
        a2 = page.evaluate(AIM_TAP, s2b['target'])
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/v114-2-after-aim.png')
        print('  조준:', a2['outDir'], 'bend', a2['bend'], 'face', a2['face'])
        c = a2['center']
        tgt = s2b['target']
        d = [tgt['x'] - c['x'], tgt['y'] - c['y'], tgt['z'] - c['z']]
        dl = (d[0] ** 2 + d[1] ** 2 + d[2] ** 2) ** 0.5 or 1
        out = a2['outDir']
        dot = (d[0] / dl) * out[0] + (d[1] / dl) * out[1] + (d[2] / dl) * out[2]
        check('엘보가 상대 끝을 정확히 바라봄', dot > 0.999, f'방향 일치 {dot:.4f}')
        legB = a2['legB']['tip']
        check('새 출구에서 상대 끝까지 배관이 이어짐',
              bool(a2['newPipe']) and min(
                  abs(a2['newPipe'][0]['x'] - legB['x']) + abs(a2['newPipe'][0]['y'] - legB['y']) + abs(a2['newPipe'][0]['z'] - legB['z']),
                  abs(a2['newPipe'][1]['x'] - legB['x']) + abs(a2['newPipe'][1]['y'] - legB['y']) + abs(a2['newPipe'][1]['z'] - legB['z'])) < 0.004,
              str(a2['newPipe']))
        check('꺾임 각도가 임의각(90°·45° 아님)', abs(a2['bend'] - 90) > 1 and abs(a2['bend'] - 45) > 1,
              f"{a2['bend']}°")
        check('임의각 엘보 면거리 = R·tan(bend/2)',
              abs(a2['face'] - 0.1524 * __import__('math').tan(a2['bend'] * __import__('math').pi / 360)) < 0.0015,
              f"face {a2['face']}")
        check('입구(legA)가 붙은 자리에 그대로', abs(s2b['legA']['x'] - 1.0) < 0.002
              and abs(s2b['legA']['y'] - (1.2 - 0.1524)) < 0.003,
              f"{s2b['legA']}")

        # ── ③ 🔗 잇기 정석 경로
        print('\n# ③ 🔗 잇기 정석 경로·엘보 삽입 (#43059·#43080·#43096)')
        s3 = page.evaluate(SCENE3)
        page.wait_for_timeout(400)
        l3 = page.evaluate(LINK_TAP, s3['target'])
        print('  경로:', l3['points'])
        print('  꺾임', l3['corners'], '엘보', len(l3['elbows']), '대각구간', l3['diag'])
        check('미리보기 바·점선이 뜸', l3['barShown'], l3['info'])
        check('미리보기 단계에서는 아직 배관이 안 생김',
              page.evaluate("() => window.__app.state.pipes.filter(p => p.name.indexOf('배관-B') !== 0).length") == 0)
        check('모든 꺾임에 엘보 삽입', l3['corners'] == len(l3['elbows']) and l3['corners'] >= 1,
              f"{l3['corners']} 꺾임 / {len(l3['elbows'])} 엘보")
        check('비스듬한(대각) 구간 없음', len(l3['diag']) == 0, str(l3['diag']))
        check('시작 포트 방향(+Y)으로 빠져나감', l3['firstDir']['y'] > 0.999, str(l3['firstDir']))
        check('대상 면 법선(+X)으로 들어감', l3['lastDir']['x'] > 0.999, str(l3['lastDir']))
        k3 = page.evaluate(LINK_ALT_COMMIT)
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/v114-3-link.png')
        print('  확정:', k3['pipes'], k3['elbows'])
        check('🔀 다른 길 — 다른 후보로 바뀜', k3['altChanged'], f"후보 {k3['nCands']}개")
        check('🔗 연결 — 배관·엘보 생성', len(k3['pipes']) >= 1 and len(k3['elbows']) >= 1,
              f"배관 {len(k3['pipes'])} · 엘보 {len(k3['elbows'])}")
        check('엘보·배관 접합면 0mm', k3['joined'] >= len(k3['elbows']) * 2 - 1,
              f"{k3['joined']}/{k3['nFaces']} 면이 배관 끝과 맞닿음")
        check('확정 뒤 미리보기·잇기 모드 종료', k3['barHidden'] and not k3['linkMode'],
              f"bar {k3['barHidden']} · link {k3['linkMode']}")

        # ── ④ 티 분기구로 붙이기
        print("\n# ④ 티 '분기구로 붙이기' (#43104)")
        s4 = page.evaluate(SCENE4)
        page.wait_for_timeout(300)
        page.screenshot(path=f'{OUT}/v114-4-before.png')
        t4 = page.evaluate(TEE_BRANCH)
        page.wait_for_timeout(300)
        page.screenshot(path=f'{OUT}/v114-4-after.png')
        print(' ', json.dumps(t4, ensure_ascii=False)[:400])
        check('버튼 있음', t4['hasBtn'], str(t4['hasBtn']))
        br = t4['branch']['tip']
        pe = s4['pipeEnd']
        gap4 = ((br['x'] - pe['x']) ** 2 + (br['y'] - pe['y']) ** 2 + (br['z'] - pe['z']) ** 2) ** 0.5
        check('분기구가 배관 끝에 0mm로 물림', gap4 < 0.002, f'틈 {gap4 * 1000:.1f}mm')
        check('분기구가 배관 끝을 마주 봄 (축 반대)', t4['branch']['axis']['x'] < -0.999, str(t4['branch']['axis']))
        check('직진 양쪽이 분기 축에 수직', abs(t4['perpA']) < 0.01 and abs(t4['perpB']) < 0.01,
              f"{t4['perpA']:.3f}/{t4['perpB']:.3f}")
        check('직진 A·B가 서로 반대', t4['opposite'] < -0.999, f"{t4['opposite']:.3f}")
        check('한 번 더 누르면 직진이 90° 돎', abs(t4['cycleDot']) < 0.01, f"{t4['cycleDot']:.3f}")
        check('분기구 접합으로 기억(mateNid)', t4['mateNid'] == 'branch', str(t4['mateNid']))

        # ── ⑤ 연결된 것 모두 10mm
        print("\n# ⑤ '연결된 것 모두' 10mm 정밀화 (#43142)")
        r5a = page.evaluate(SCENE5, 0.03)
        check('30mm 틈 — 분리된 B 계통 미선택', not any(str(n).startswith('B-') for n in r5a['names']),
              f"{r5a['n']}개: {r5a['names']}")
        check('30mm 틈 — 진짜 연결된 A 계통만 선택', r5a['n'] == 3, f"{r5a['names']}")
        r5b = page.evaluate(SCENE5, 0.0)
        check('0mm로 붙이면 B 계통도 함께 선택', any(str(n).startswith('B-') for n in r5b['names']),
              f"{r5b['n']}개: {r5b['names']}")

        # ── ⑥ 배관 색상
        print('\n# ⑥ 배관 색상 구분 (#43171)')
        c6 = page.evaluate(SCENE6)
        page.wait_for_timeout(500)
        c6a = page.evaluate(COLOR_ONE)
        page.wait_for_timeout(300)
        page.screenshot(path=f'{OUT}/v114-6-color.png')
        print(' ', json.dumps({**c6, **c6a}, ensure_ascii=False)[:400])
        check('색상 프리셋 칩 8종 + 컬러피커', c6a['hasChips'] and c6['hasPicker'],
              f"chips {c6a['hasChips']} · picker {c6['hasPicker']}")
        check('배관 색 적용', c6a['p1Color'] == '#3b82f6', str(c6a['p1Color']))
        check('3D 메시에도 그 색이 입혀짐', c6a['meshHits'] > 0, f"{c6a['meshHits']}개 메시")
        check('배관 목록 점도 그 색', c6a['listDot'] in ('rgb(59, 130, 246)', '#3b82f6', 'rgb(59,130,246)'),
              str(c6a['listDot']))
        c6b = page.evaluate(COLOR_MULTI)
        page.wait_for_timeout(500)
        check('여러 개 선택 패널에도 색 칩', c6b['chips'] >= 8, str(c6b['chips']))
        c6c = page.evaluate(COLOR_MULTI_CLICK)
        page.wait_for_timeout(300)
        print('  multi:', c6c)
        check('다중 선택 일괄 색 변경',
              c6c['multi']['p1'] == '#ef4444' and c6c['multi']['p2'] == '#ef4444'
              and c6c['multi']['valve'] == '#ef4444', str(c6c['multi']))
        check('기본(재질색) 복귀', c6c['reset']['p1'] is None and c6c['reset']['p2'] is None,
              str(c6c['reset']))

        # ── ⑦ 메모
        print('\n# ⑦ 메모 — 부속 메모·독립 메모 (#43193)')
        m7 = page.evaluate(SCENE7)
        page.wait_for_timeout(300)
        page.screenshot(path=f'{OUT}/v114-7-memo.png')
        print(' ', json.dumps(m7, ensure_ascii=False)[:400])
        check('속성창 메모 입력칸', m7['hasInput'], str(m7['hasInput']))
        check('배관 메모 저장 + 3D 라벨 표시',
              m7['memo'] == '냉수 공급 메인' and any('냉수 공급 메인' in s for s in m7['labels']),
              f"{m7['memo']} / {m7['labels']}")
        check('📝 메모 버튼·입력창', m7['hasBtn'] and m7['modalOpen'],
              f"btn {m7['hasBtn']} modal {m7['modalOpen']}")
        check('독립 메모 생성', len(m7['notes']) == 1, str(m7['notes']))
        check('독립 메모 라벨 표시', any('철거 예정' in s for s in m7['labels2']), str(m7['labels2']))
        e7 = page.evaluate(NOTE_EDIT)
        print('  편집:', json.dumps(e7, ensure_ascii=False)[:300])
        check('메모 내용 수정', '내일' in (e7.get('text') or ''), str(e7.get('text')))
        check('메모 옮기기 (오른쪽 100mm)', e7.get('x') is not None and e7['x'] > 1.09, str(e7.get('x')))
        check('메모 삭제', e7.get('left') == 0, f"남은 {e7.get('left')}개")
        check('삭제 후 라벨도 사라짐', not any('철거' in s for s in e7.get('labelsAfterDel', [])), str(e7.get('labelsAfterDel')))
        check('되돌리기로 메모 복구', e7.get('restored') == 1, str(e7.get('restored')))
        sv = page.evaluate(NOTE_SAVE)
        check('저장·불러오기(normalizeState)에 메모·독립메모 포함',
              sv['pipeMemo'] == '냉수 공급 메인' and len(sv['notes']) >= 1, json.dumps(sv, ensure_ascii=False))

        # ── 모바일 뷰(390×844) 스크린샷 — 색·메모·잇기 바가 겹치지 않는지
        print('\n# 모바일 뷰(390×844)')
        page.set_viewport_size({'width': 390, 'height': 844})
        page.wait_for_timeout(400)
        page.evaluate("""() => {
          const a = window.__app;
          a.__clear();
          const S = a.__store;
          const y = 0.5;
          const p1 = S.makePipe({ name: '냉수', bore: '50A', points: [{x:0.2,y,z:0},{x:1.8,y,z:0}] });
          p1.color = '#3b82f6';
          const p2 = S.makePipe({ name: '온수', bore: '50A', points: [{x:0.2,y,z:0.7},{x:1.8,y,z:0.7}] });
          p2.color = '#ef4444';
          p2.memo = '온수 리턴 — 기존 배관 유지';
          a.state.pipes.push(p1, p2);
          a.state.notes = [{ id: 'n1', text: '천장 관통 예정', x: 1.0, y: 1.15, z: 0.35 }];
          a.rebuild();
          a.selection = null;
          a.renderProps();
          a.__look(0.2, 1.5, 2.4, 2.9, 0.9, 0.6, 0.3);
        }""")
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/v114-7-mobile.png')
        # 잇기 미리보기 바 — 모바일에서 잘리지 않는지
        page.evaluate("() => { const a=window.__app; a.setCmdCursor({x:0.2,y:0.5,z:0}, true); a.setLinkMode(true); }")
        page.evaluate("""() => {
          const a = window.__app;
          a.linkRoute = { from: {x:0.2,y:0.5,z:0}, target: { p: {x:1.8,y:0.5,z:0.7}, label: '온수 끝', bore: '50A' }, bore: '50A', cands: a.linkRoutes({x:0.2,y:0.5,z:0}, {x:1.8,y:0.5,z:0.7}, { fromDir: {x:-1,y:0,z:0}, toDir: {x:1,y:0,z:0}, bore: '50A' }), index: 0 };
          a.showLinkRoute();
        }""")
        page.wait_for_timeout(400)
        bar = page.evaluate("""() => {
          const el = document.querySelector('#linkBar');
          if (!el) return null;
          const r = el.getBoundingClientRect();
          return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, w: innerWidth, h: innerHeight, hidden: el.hidden };
        }""")
        print('  linkBar:', bar)
        check('모바일에서 잇기 바가 화면 안에 들어옴',
              bool(bar) and not bar['hidden'] and bar['left'] >= 0 and bar['right'] <= bar['w'] + 0.5,
              json.dumps(bar) if bar else 'none')
        page.screenshot(path=f'{OUT}/v114-3-link-mobile.png')

        check('콘솔 오류 0', not errs, str(errs[:3]))
        b.close()
    httpd.shutdown()
    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
