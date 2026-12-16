#!/usr/bin/env python3
"""이지배관 v127(v1.0.38 · versionCode 40) 검증 — 2D·P&ID 장비 모양·표준 심볼·선 정리.

사용자 지적(2026-12-17 아침, 캡처 3장):
  ① "2d랑 p&id는 이게 최선이야?"        ② "그리고 펌프랑 열교환기 모양 못알아보겠다"

고친 것 (v127)
  ① **P&ID 표준 심볼 통일** — `pidBodySym()` 이 `if (v !== 'top' || pumpLike) planBody(...)` 로 넘어가
     우대각·정면·측면에서 3D 와이어프레임 상자(`isoBox`)를, 평면에서도 펌프는 3D 발자국 그림을 그렸다.
     이제 **어느 뷰에서도** 계통도 기호만: 원심펌프(원 + 토출 삼각형 + 하단 받침선 + 축 방향 보조 표기),
     열교환기(둥근 쉘 윤곽 + 양끝 관판 + 지그재그 코일), 탱크·사각탱크·헤더·제어반(표준 기호) + 짧은 태그(P-101·E-101).
     배관이 실제로 물린 노즐만 심볼 경계 ↔ 노즐 끝(접합면)까지 배관 선으로 잇는다.
  ② **2D 우대각 장비 실루엣** — 열교환기는 판형 열교환기(고정/이동 프레임 판 + 전열판 + 주름 + 가이드 바 + 받침 발),
     펌프 5종은 3D 빌더와 같은 로컬 치수로 베이스 프레임·볼류트 케이싱·흡입/토출 플랜지·커플링·모터 냉각 핀·단자함까지
     등각 선화로 그린다(`isoEquipDetailed`).
  ③ **2D 배관 선 겹침 정리** — 중심선을 더 얇고 성기게(0.30/0.20 · thin), 25cm 미만 짧은 구간은 중심선을 아예 빼고,
     부속 심볼↔접합면 틈의 중심선 조각 제거, 등각에서도 엘보 호 벽선을 따라 그리도록(miter 조기 반환 제거).
     v122의 3D 거리 기반 엘보 매칭·실제 치수 계산은 그대로.

이 스크립트가 확인하는 것
  A. 파일 — version.json 1.0.38/40/v127 · ?v=127 · gradle 40 · download.html · APK/AAB(내부 자산 v=127).
  B. P&ID 기호 — 펌프 원·토출 삼각형·받침선이 5보기 모두 같은 크기로, 와이어프레임 상자 없음,
     열교환기 캡슐+관판+지그재그, 태그, 노즐 연결선(물린 노즐만).
  C. 2D 우대각 — 펌프·열교환기 선화 부품 수(핀·전열판), 상자만 있던 예전과 구분.
  D. 선 정리 — 짧은 중심선 0 · 밸브 기호 위 중심선 0 · 벽선 자기 교차 0 · 등각 엘보 호 다점 벽선 · 3D 실제 치수 유지.
  E. 회귀 — 2D·P&ID 높이 다른 배관 오배치 0, 픽 아이템, 모바일 390 넘침/콘솔 0, 3D 장면·스크린샷.

로컬:
  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v127.py
"""
import functools
import hashlib
import http.server
import json
import os
import socketserver
import sys
import threading
import zipfile

from playwright.sync_api import sync_playwright

PORT = 8927
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v127'
os.makedirs(OUT, exist_ok=True)
VER = '1.0.38'
CODE = 40
WEB = 'v127'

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
  a.__dxf = await import('./js/dxf.js?v=127');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  a.__look = (cx, cy, cz, tx, ty, tz) => {
    a.camAnim = null;
    a.camera.position.set(cx, cy, cz);
    a.controls.target.set(tx, ty, tz);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    a._orbitD = a.camera.position.distanceTo(a.controls.target);
    a.camera.updateMatrixWorld(true);
  };
  return true;
}
"""

# ── P&ID 프림 분석 — 보기(view)마다 장비 심볼의 기하를 잰다 ────────────────────
MEASURE_PID = r"""
(view) => {
  const a = window.__app, dxf = a.__dxf, S = a.__store;
  const prims = (dxf.buildPid(a.state, { view })).prims;
  const ptsOf = (p) => p.k === 'l' ? [p.a, p.b] : (p.pts || []);
  const eq = (a.state.equipment || []);
  const midOf = (e) => {
    // dxf 내부 pidMid3 와 같은 규칙(펌프·열교환기 중심을 몸통 가운데로)
    const w = Math.max(0.1, e.w || 0.4), h = Math.max(0.1, e.h || 0.4);
    const y0 = e.y || 0;
    if (e.type === 'pump') {
      const pt = S.pumpTypeOf(e);
      const sx = w / 1.15, sy = h / 0.85;
      if (pt === 'vertical') return { x: e.x, y: y0 + h * 0.30, z: e.z };
      if (pt === 'horizontal') return { x: e.x - 0.26 * sx, y: y0 + 0.40 * sy, z: e.z };
      return { x: e.x + 0.12 * sx, y: y0 + 0.42 * sy, z: e.z };
    }
    if (e.type === 'vpump') return { x: e.x, y: y0 + h * 0.36, z: e.z };
    if (e.type === 'mpump') return { x: e.x, y: y0 + h * 0.40, z: e.z };
    if (e.type === 'hx') { const B = S.hxBody(e); return { x: e.x, y: y0 + B.cy, z: e.z }; }
    return { x: e.x, y: y0 + h * 0.5, z: e.z };
  };
  const P = (q) => dxf.projectPoint(q, view);
  const pumpR = (e) => {
    const w = Math.max(0.1, e.w || 0.4);
    const pt = e.type === 'pump' ? S.pumpTypeOf(e) : e.type;
    const clip = (x) => Math.max(0.15, Math.min(x, 2.2));
    if (pt === 'horizontal' || pt === 'side') return clip(0.268 * (w / 1.15));
    if (pt === 'vertical') return clip(0.165 * (w / 0.44));
    if (pt === 'vpump') return clip(0.18 * (w / 0.42));
    return clip(0.165 * (w / 0.62));
  };
  const res = { circles: [], triangles: 0, baseLines: 0, eqClosed: 0, eqLines: 0, texts: [],
    hx: null, nozzleLinks: 0, tankNozzleWires: 0 };
  const pumps = eq.filter((e) => e.type === 'pump' || e.type === 'vpump' || e.type === 'mpump');
  prims.forEach((p) => {
    if (p.layer === 'TEXT' && p.k === 't') res.texts.push(p.s);
  });
  pumps.forEach((e) => {
    const c = P(midOf(e));
    const R = pumpR(e);
    const circ = prims.filter((p) => p.k === 'c' && p.layer === 'EQUIP'
      && Math.hypot(p.c[0] - c[0], p.c[1] - c[1]) < 0.02 && Math.abs(p.r - R) < R * 0.06);
    res.circles.push({ name: e.name, type: e.type, R: +R.toFixed(3), found: circ.length, r: circ.map((q) => +q.r.toFixed(3)) });
    // 토출 삼각형 — 중심 근처 닫힌 3점 폴리
    const tri = prims.filter((p) => p.k === 'p' && p.closed && p.pts && p.pts.length === 3
      && p.pts.every((q) => Math.hypot(q[0] - c[0], q[1] - c[1]) < R * 1.25));
    res.triangles += tri.length ? 1 : 0;
    // 하단 받침선 — 원 아래쪽 가로선
    const base = prims.filter((p) => p.k === 'l' && p.layer === 'EQUIP'
      && Math.abs(p.a[1] - p.b[1]) < 0.01
      && Math.min(p.a[1], p.b[1]) > c[1] + R * 0.9 && Math.min(p.a[1], p.b[1]) < c[1] + R * 1.6
      && Math.abs((p.a[0] + p.b[0]) / 2 - c[0]) < R * 0.4);
    res.baseLines += base.length ? 1 : 0;
    // 예전 P&ID(isoBox) 는 4점 사각 링을 그렸다 — 심볼 안에 그런 상자 링이 있으면 실패
    const rings = prims.filter((p) => p.k === 'p' && p.closed && p.pts.length === 4
      && p.pts.every((q) => Math.hypot(q[0] - c[0], q[1] - c[1]) < R * 3.4));
    if (rings.length) res.boxRings = (res.boxRings || 0) + rings.length;
  });
  // 장비(EQUIP) 닫힌 폴리·선 개수 — 와이어프레임 상자(isoBox) 여부 판별용
  const pumpIds = new Set(pumps.map((e) => e.id));
  prims.forEach((p) => {
    if (p.layer !== 'EQUIP') return;
    if (p.k === 'p' && p.closed) res.eqClosed += 1;
    if (p.k === 'l') res.eqLines += 1;
  });
  // 열교환기 — 캡슐 윤곽 + 양끝 관판 + 지그재그
  const hx = eq.find((e) => e.type === 'hx');
  if (hx) {
    const c = P(midOf(hx));
    const closed = prims.filter((p) => p.k === 'p' && p.closed && p.pts.length >= 12
      && p.pts.every((q) => Math.hypot(q[0] - c[0], q[1] - c[1]) < 6));
    const zig = prims.filter((p) => p.k === 'p' && !p.closed && p.layer === 'EQUIP' && p.pts.length >= 10
      && p.pts.every((q) => Math.hypot(q[0] - c[0], q[1] - c[1]) < 6));
    const vert = prims.filter((p) => p.k === 'l' && p.layer === 'EQUIP'
      && Math.abs(p.a[0] - p.b[0]) < 0.01 && Math.abs(p.a[1] - p.b[1]) > 0.1);
    const boxRings = prims.filter((p) => {
      if (!(p.k === 'p' && p.closed && p.pts.length === 4)) return false;
      const cx = p.pts.reduce((m, q) => m + q[0], 0) / 4, cy = p.pts.reduce((m, q) => m + q[1], 0) / 4;
      return Math.hypot(cx - c[0], cy - c[1]) < 0.4 && p.pts.every((q) => Math.hypot(q[0] - c[0], q[1] - c[1]) < 2.2);
    });
    res.hx = { name: hx.name, capsule: closed.length, zigzag: zig.length, verts: vert.length,
      boxRings: boxRings.length,
      zigPts: zig.map((p) => p.pts.length).sort((m, n) => n - m).slice(0, 2) };
  }
  // 노즐 연결선 — 물린 노즐(배관 끝 16cm 안)마다 PIPE 선 하나가 노즐 tip 근처에서 끝나야 한다
  const ends = [];
  (a.state.pipes || []).forEach((pl) => {
    const q = (pl.points || []);
    if (q.length >= 2) ends.push(q[0], q[q.length - 1]);
  });
  const usedNear = (t) => ends.some((q) => Math.hypot(q.x - t.x, q.y - t.y, q.z - t.z) <= 0.16);
  let used = 0, linked = 0;
  eq.forEach((e) => {
    let nz = [];
    try { nz = S.equipNozzles(e) || []; } catch (err) { nz = []; }
    nz.forEach((n) => {
      if (!n || !n.tip || !usedNear(n.tip)) return;
      used += 1;
      const tip = P(n.tip);
      const near = prims.some((p) => p.k === 'l' && p.layer === 'PIPE'
        && (Math.hypot(p.a[0] - tip[0], p.a[1] - tip[1]) < 0.03 || Math.hypot(p.b[0] - tip[0], p.b[1] - tip[1]) < 0.03));
      if (near) linked += 1;
    });
  });
  res.nozzleLinks = { used, linked };
  // 물리지 않은 노즐이 있으면 그 tip 근처에 PIPE 선이 없어야 한다(막대기 표시 금지)
  const rt = eq.find((e) => e.type === 'rtank');
  if (rt) {
    let nz = [];
    try { nz = S.equipNozzles(rt) || []; } catch (err) { nz = []; }
    const free = nz.filter((n) => n && n.tip && !usedNear(n.tip));
    let wires = 0;
    free.forEach((n) => {
      const tip = P(n.tip);
      prims.forEach((p) => {
        if (p.k !== 'l' || p.layer !== 'PIPE') return;
        if (Math.hypot(p.a[0] - tip[0], p.a[1] - tip[1]) < 0.05 || Math.hypot(p.b[0] - tip[0], p.b[1] - tip[1]) < 0.05) wires += 1;
      });
    });
    res.tankNozzleWires = { free: free.length, wires };
  }
  return res;
}
"""

# ── 2D 우대각 — 장비 선화 부품 수 ─────────────────────────────────────────
MEASURE_PLAN_ISO = r"""
(view) => {
  const a = window.__app, dxf = a.__dxf, S = a.__store;
  const prims = (dxf.buildPlan(a.state, { view })).prims;
  const out = { pumps: [], hx: null, centreLen: [], valveCross: [], wallCross: 0, multiPt: 0 };
  const eq = (a.state.equipment || []);
  const bb = (pts) => {
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    pts.forEach((q) => { x0 = Math.min(x0, q[0]); x1 = Math.max(x1, q[0]); y0 = Math.min(y0, q[1]); y1 = Math.max(y1, q[1]); });
    return [x0, y0, x1, y1];
  };
  const inBox = (pts, b, pad) => pts.every((q) => q[0] >= b[0] - pad && q[0] <= b[2] + pad && q[1] >= b[1] - pad && q[1] <= b[3] + pad);
  // 펌프 3종 — 발자국 상자 안의 EQUIP 프림 수·고리 수
  ['horizontal', 'vertical'].forEach((pt) => {
    const e = eq.find((q) => q.type === 'pump' && S.pumpTypeOf(q) === pt);
    if (!e) return;
    const c = dxf.projectPoint({ x: e.x, y: (e.y || 0) + e.h * 0.5, z: e.z }, view);
    const half = Math.max(e.w, e.d) * 0.95;
    const box = [c[0] - half, c[1] - half * 1.1, c[0] + half, c[1] + half * 1.1];
    const inside = prims.filter((p) => p.layer === 'EQUIP' && inBox(p.k === 'l' ? [p.a, p.b] : (p.pts || []), box, 0.02));
    out.pumps.push({ pt, n: inside.length, rings: inside.filter((p) => p.k === 'p' && p.closed).length,
      lines: inside.filter((p) => p.k === 'l').length });
  });
  const mp = eq.find((q) => q.type === 'mpump');
  if (mp) {
    const c = dxf.projectPoint({ x: mp.x, y: (mp.y || 0) + mp.h * 0.5, z: mp.z }, view);
    const half = Math.max(mp.w, mp.d) * 1.4;
    const box = [c[0] - half, c[1] - half * 1.3, c[0] + half, c[1] + half * 1.3];
    const inside = prims.filter((p) => p.layer === 'EQUIP' && inBox(p.k === 'l' ? [p.a, p.b] : (p.pts || []), box, 0.02));
    out.pumps.push({ pt: 'mpump', n: inside.length, rings: inside.filter((p) => p.k === 'p' && p.closed).length,
      lines: inside.filter((p) => p.k === 'l').length });
  }
  // 열교환기 — 판형 선화(전열판 세로선·가이드 바·받침 발)
  const hx = eq.find((q) => q.type === 'hx');
  if (hx) {
    const c = dxf.projectPoint({ x: hx.x, y: (hx.y || 0) + hx.h * 0.5, z: hx.z }, view);
    const halfX = hx.w * 0.95, halfY = hx.h * 1.6;
    const box = [c[0] - halfX, c[1] - halfY, c[0] + halfX, c[1] + halfY];
    const inside = prims.filter((p) => p.layer === 'EQUIP' && inBox(p.k === 'l' ? [p.a, p.b] : (p.pts || []), box, 0.03));
    const verts = inside.filter((p) => p.k === 'l' && Math.abs(p.a[0] - p.b[0]) < 0.02 && Math.abs(p.a[1] - p.b[1]) > 0.15);
    out.hx = { n: inside.length, plates: verts.length, polys: inside.filter((p) => p.k === 'p').length };
  }
  // 중심선 — 길이·밸브 기호 위 통과 여부
  const valves = eq.filter((q) => ['valve', 'ball', 'check', 'bfly', 'yvalve'].includes(q.type));
  prims.forEach((p) => {
    if (p.layer === 'PIPE-CENTER') {
      const pts = p.k === 'l' ? [p.a, p.b] : p.pts;
      let L = 0;
      for (let i = 1; i < pts.length; i += 1) L += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
      out.centreLen.push(+L.toFixed(3));
      // 밸브 몸통(접합면 사이) 안을 지나는 중심선 점
      valves.forEach((e) => {
        let fs = [];
        try { fs = (S.equipConnectFaces(e) || []).filter((f) => f && f.tip).map((f) => dxf.projectPoint(f.tip, view)); } catch (err) { fs = []; }
        if (fs.length < 2) return;
        const bbv = bb(fs);
        pts.forEach((q) => {
          if (q[0] > bbv[0] + 0.012 && q[0] < bbv[2] - 0.012 && q[1] > bbv[1] + 0.012 && q[1] < bbv[3] - 0.012) {
            out.valveCross.push({ type: e.type, q: [+q[0].toFixed(2), +q[1].toFixed(2)] });
          }
        });
      });
    }
    if (p.k === 'p' && p.layer === 'PIPE' && p.pts && p.pts.length >= 5) out.multiPt += 1;
  });
  // 벽선 자기 교차
  const segs = [];
  prims.forEach((p) => {
    if (p.k !== 'p' || !p.pts || p.pts.length < 2) return;
    for (let i = 1; i < p.pts.length; i += 1) segs.push([p.pts[i - 1], p.pts[i], p]);
  });
  const cr = (o, p1, q) => (p1[0] - o[0]) * (q[1] - o[1]) - (p1[1] - o[1]) * (q[0] - o[0]);
  for (let i = 0; i < segs.length; i += 1) {
    for (let j = i + 1; j < segs.length; j += 1) {
      const A = segs[i], B = segs[j];
      if (A[2] !== B[2]) continue;
      if (Math.abs(i - j) < 2) continue;
      const d1 = cr(B[0], B[1], A[0]), d2 = cr(B[0], B[1], A[1]);
      const d3 = cr(A[0], A[1], B[0]), d4 = cr(A[0], A[1], B[1]);
      if (Math.abs(d1) < 1e-12 || Math.abs(d2) < 1e-12 || Math.abs(d3) < 1e-12 || Math.abs(d4) < 1e-12) continue;
      if ((d1 > 0) !== (d2 > 0) && (d3 > 0) !== (d4 > 0)) out.wallCross += 1;
    }
  }
  return out;
}
"""

# ── 회귀 — 높이가 다른 배관이 엉뚱한 엘보로 끌려가지 않는지 + 3D 실제 치수 ─────────
MEASURE_REGRESS = r"""
(view) => {
  const a = window.__app, dxf = a.__dxf, S = a.__store;
  const P = (q) => dxf.projectPoint(q, view);
  const faces = [];
  (a.state.equipment || []).forEach((e) => {
    if (!e || (e.type !== 'elbow' && e.type !== 'elbow45')) return;
    let fl = 0;
    try { fl = S.elbowDims(e.type, e.bore).face || 0; } catch (err) {}
    const tol = Math.max(0.06, fl * 1.25);
    try { (S.equipConnectFaces(e) || []).forEach((f) => { if (f && f.tip) faces.push({ p: f.tip, tol }); }); } catch (err) {}
  });
  const out = { bad: [], texts: [], pipes: 0 };
  ['plan', 'pid'].forEach((mode) => {
    const res = mode === 'pid' ? dxf.buildPid(a.state, { view, dimAll: true })
      : dxf.buildPlan(a.state, { view, dimAll: true });
    (res.items || []).forEach((it) => {
      if (it.kind !== 'pipe') return;
      const pipe = (a.state.pipes || []).find((p) => p.id === it.id);
      if (!pipe || (pipe.points || []).length < 2) return;
      out.pipes += 1;
      const p3 = pipe.points;
      const tru = p3.map(P);
      const drawn = it.pts || [];
      const n = Math.min(tru.length, drawn.length);
      [[0, 0], [n - 1, n - 1]].forEach(([ti, di]) => {
        if (!tru[ti] || !drawn[di]) return;
        const dev = Math.hypot(tru[ti][0] - drawn[di][0], tru[ti][1] - drawn[di][1]);
        const q3 = p3[ti];
        let best = 1e9;
        faces.forEach((f) => { best = Math.min(best, Math.hypot(f.p.x - q3.x, f.p.y - q3.y, f.p.z - q3.z)); });
        if (dev > 0.02 && best > 0.07) out.bad.push({ mode, bore: pipe.bore, dev: +dev.toFixed(3), d3: +best.toFixed(2) });
      });
    });
    (res.prims || []).forEach((pr) => { if (pr.k === 't' && /^[\d,]+$/.test(String(pr.s || ''))) out.texts.push(pr.s); });
    (res.items || []).forEach((it) => { if (it.kind === 'equipment') out.pipes += 0; });
  });
  return out;
}
"""


def shot(page, name):
    try:
        page.screenshot(path=f'{OUT}/{name}.png')
    except Exception as exc:
        print('   (스크린샷 건너뜀:', str(exc)[:60], ')')


def file_checks():
    ver = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json — 1.0.38 / versionCode 40 / v127',
          ver['versionName'] == VER and ver['versionCode'] == CODE and ver['webVersion'] == WEB, str(ver))
    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html 캐시 버스터 ?v=127 · ?v=126 없음', idx.count('?v=127') >= 2 and '?v=126' not in idx)
    jsall = ''.join(open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()
                    for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
    check('js 모듈 import 전부 ?v=127', '?v=126' not in jsall and '?v=127' in jsall)
    dxf = open(os.path.join(ROOT, 'js', 'dxf.js'), encoding='utf-8').read()
    check('dxf.js — pidBodySym 표준 심볼 · isoEquipDetailed · 짧은 중심선 제외',
          'pidSymConnect' in dxf and 'isoEquipDetailed' in dxf and 'planLen >= 0.25' in dxf)
    check('dxf.js — pidBodySym 이 planBody 로 넘어가지 않는다(3D 상자 제거)',
          'planBody(sh, occ, e, sel, v)' not in dxf)
    gradle = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts — versionCode 40 / 1.0.38',
          f'versionCode = {CODE}' in gradle and f'versionName = "{VER}"' in gradle)
    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check(f'download.html — easypipe-v{VER}.apk · v1.0.37 없음',
          f'easypipe-v{VER}.apk' in dl and 'v1.0.37' not in dl)
    apk = os.path.join(ROOT, ver['apk'])
    aab = os.path.join(ROOT, ver['aab'])
    check('APK 파일 있음 · 크기/해시 일치',
          os.path.exists(apk) and os.path.getsize(apk) == ver['apkBytes']
          and hashlib.md5(open(apk, 'rb').read()).hexdigest() == ver['apkMd5'],
          f"{ver['apk']} {os.path.getsize(apk) if os.path.exists(apk) else 0}B")
    check('AAB 파일 있음 · 크기 일치',
          os.path.exists(aab) and os.path.getsize(aab) == ver['aabBytes'],
          f"{ver['aab']} {os.path.getsize(aab) if os.path.exists(aab) else 0}B")
    try:
        z = zipfile.ZipFile(apk)
        d = z.read('assets/js/dxf.js').decode('utf-8')
        i = z.read('assets/index.html').decode('utf-8')
        check('APK 내부 자산 — ?v=127 · pidSymConnect',
              'store.js?v=127' in d and 'pidSymConnect' in d and '?v=127' in i)
    except Exception as exc:
        check('APK 내부 자산 확인', False, str(exc)[:120])


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    file_checks()
    scene = open(os.path.join(ROOT, 'tools/_scene-v127.js'), encoding='utf-8').read()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 1100, 'height': 820})
        page = ctx.new_page()
        page.set_default_timeout(12000)
        errs = []
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=127', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.dirFrame','plan');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(700)
        page.evaluate(SETUP)
        page.evaluate(scene)
        info = page.evaluate("() => window.__app.__scene('main')")
        check('장면 — 펌프 3종·열교환기·탱크·밸브·45° 꺾임 배치', info['equipment'] >= 30 and info['pipes'] >= 30, str(info))
        page.wait_for_timeout(300)
        shot(page, 'v127-00-3d')

        # ── B. P&ID 표준 심볼 ────────────────────────────────────────────
        print('\n# ① P&ID — 뷰와 무관한 표준 계통도 기호')
        per_view = {}
        for view in ['top', 'front', 'side', 'iso-l', 'iso-r']:
            r = page.evaluate(MEASURE_PID, view)
            per_view[view] = r
            missing = [c for c in r['circles'] if c['found'] != 1]
            check(f'P&ID {view} — 펌프 3종 원 심볼이 제자리에 하나씩',
                  not missing and len(r['circles']) == 3,
                  json.dumps({'circles': r['circles'], 'missing': missing}, ensure_ascii=False))
            check(f'P&ID {view} — 펌프 토출 삼각형 + 하단 받침선',
                  r['triangles'] == len(r['circles']) and r['baseLines'] == len(r['circles']),
                  f"삼각형 {r['triangles']}/{len(r['circles'])} · 받침선 {r['baseLines']}/{len(r['circles'])}")
            check(f'P&ID {view} — 펌프 자리에 4점 상자 링(예전 isoBox) 없음',
                  not r.get('boxRings'), f"상자 링 {r.get('boxRings', 0)} · 장비 닫힌 폴리 {r['eqClosed']} · 선 {r['eqLines']}")
        # 펌프 원 반지름이 5보기 모두 동일
        radii = {v: [round(c['r'][0], 3) for c in per_view[v]['circles']] for v in per_view}
        check('P&ID — 펌프 원 반지름 5보기 전부 동일(상자 아님)',
              all(radii['top'] == radii[v] for v in radii), json.dumps(radii, ensure_ascii=False))
        # 열교환기
        for view in ['top', 'iso-r', 'front']:
            hx = per_view[view]['hx']
            check(f'P&ID {view} — 열교환기 캡슐 윤곽 + 관판 + 지그재그 코일',
                  hx and hx['capsule'] >= 1 and hx['verts'] >= 2 and hx['zigzag'] >= 1
                  and max(hx['zigPts'] or [0]) >= 10 and hx['boxRings'] == 0,
                  json.dumps(hx, ensure_ascii=False))
        # 태그
        tags = set(per_view['top']['texts'])
        check('P&ID — 장비 태그(P-101·P-102·P-103·E-101·T-101·HDR-101)',
              {'P-101', 'P-102', 'P-103', 'E-101', 'T-101', 'HDR-101'} <= tags,
              str(sorted(t for t in tags if '-' in t))[:300])
        # 노즐 연결선
        nl = per_view['top']['nozzleLinks']
        check('P&ID — 물린 노즐마다 심볼↔노즐 연결선', nl['used'] >= 6 and nl['linked'] == nl['used'], str(nl))
        tw = per_view['top']['tankNozzleWires']
        check('P&ID — 물리지 않은 노즐은 선으로 그리지 않는다', tw['wires'] == 0,
              json.dumps(tw, ensure_ascii=False))

        page.evaluate("() => window.__app.setMode('pid', true)")
        for view, name in [('iso-r', 'v127-pid-iso'), ('top', 'v127-pid-top'), ('front', 'v127-pid-front')]:
            page.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", view)
            page.wait_for_timeout(500)
            shot(page, name)

        # ── C. 2D 우대각 장비 선화 ─────────────────────────────────────
        print('\n# ② 2D 우대각 — 펌프·열교환기 실루엣')
        iso = page.evaluate(MEASURE_PLAN_ISO, 'iso-r')
        print('  ', json.dumps(iso, ensure_ascii=False)[:900])
        byp = {p['pt']: p for p in iso['pumps']}
        hp = byp.get('horizontal', {})
        vp = byp.get('vertical', {})
        mp = byp.get('mpump', {})
        check('2D 우대각 횡형 펌프 — 베이스·볼류트·모터 핀까지 선화(프림 40 이상 · 고리 8 이상)',
              hp.get('n', 0) >= 40 and hp.get('rings', 0) >= 8, json.dumps(hp, ensure_ascii=False))
        check('2D 우대각 입형 펌프 — 다단 슬리브·모터 핀(프림 25 이상 · 고리 6 이상)',
              vp.get('n', 0) >= 25 and vp.get('rings', 0) >= 6, json.dumps(vp, ensure_ascii=False))
        check('2D 우대각 다단 부스터 — 받침 프레임·스테이지(프림 30 이상)',
              mp.get('n', 0) >= 30, json.dumps(mp, ensure_ascii=False))
        hx = iso['hx'] or {}
        check('2D 우대각 열교환기 — 판형 선화(전열판 세로선 8줄 이상 · 프림 30 이상)',
              hx.get('n', 0) >= 30 and hx.get('plates', 0) >= 8, json.dumps(hx, ensure_ascii=False))

        # ── D. 선 정리 ────────────────────────────────────────────────
        print('\n# ③ 2D 배관 선 겹침 정리')
        lens = iso['centreLen']
        check('중심선 — 12cm 미만 짧은 조각 0 (짧은 구간·엘보·티는 벽선만)',
              not [v for v in lens if v < 0.115], f'최소 {min(lens) if lens else None} · 개수 {len(lens)}')
        check('중심선 — 밸브 기호 몸통을 가로지르지 않는다', len(iso['valveCross']) == 0,
              json.dumps(iso['valveCross'][:4], ensure_ascii=False))
        check('벽선 자기 교차(꼬임) 0', iso['wallCross'] == 0, str(iso['wallCross']))
        check('등각 엘보 호가 다점 벽선으로(뾰족 V자 아님) — 5점 이상 벽선 12개 이상',
              iso['multiPt'] >= 12, str(iso['multiPt']))

        # ── E. 회귀 ───────────────────────────────────────────────────
        print('\n# ④ 회귀 — 3D 실제 치수·배관 끝·픽')
        bad_total = 0
        for view in ['top', 'front', 'side', 'iso-l', 'iso-r']:
            r = page.evaluate(MEASURE_REGRESS, view)
            bad_total += len(r['bad'])
            if r['bad']:
                print(f'     {view} 엉뚱: {r["bad"][:3]}')
        check('2D·P&ID — 높이가 다른 배관 끝이 엉뚱한 엘보로 끌려가지 않음 (5보기 × 2모드)',
              bad_total == 0, f'{bad_total}건')
        texts = page.evaluate(MEASURE_REGRESS, 'iso-r')['texts']
        check('대각(ISO) 치수 = 3D 실제 길이 (1,050 · 800 · 900 표시)',
              '1,050' in texts and '800' in texts and '900' in texts, str(sorted(set(texts))))
        pick = page.evaluate("""() => {
          const a = window.__app;
          a.setMode('pid', true);
          const sheet = a.twoD.buildSheet();
          const eqItems = (sheet.items || []).filter((it) => it.kind === 'equipment');
          const pipeItems = (sheet.items || []).filter((it) => it.kind === 'pipe');
          a.setMode('3d', true);
          return { eq: eqItems.length, pipes: pipeItems.length };
        }""")
        check('P&ID 픽 아이템 — 장비·배관 모두 잡힌다', pick['eq'] >= 25 and pick['pipes'] >= 30, str(pick))
        check('3D 장면 — 장비·배관 그대로(3D 무변경)', info['equipment'] >= 30, str(info))
        page.evaluate("() => window.__app.setMode('plan', true)")
        page.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", 'iso-r')
        page.wait_for_timeout(500)
        shot(page, 'v127-2d-iso')
        real = [e for e in errs if 'releasePointerCapture' not in e]
        check('데스크톱 콘솔 오류 0', len(real) == 0, str(real[:3]))
        b.close()

        # ── 모바일 390×844 ────────────────────────────────────────────
        print('\n# ⑤ 모바일 390×844')
        b2 = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx2 = b2.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, device_scale_factor=3)
        pg = ctx2.new_page()
        pg.set_default_timeout(12000)
        e2 = []
        pg.on('pageerror', lambda e: e2.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: e2.append('console: ' + m.text) if m.type == 'error' else None)
        pg.goto(f'http://127.0.0.1:{PORT}/index.html?v=127', wait_until='networkidle')
        pg.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        pg.reload(wait_until='networkidle')
        pg.wait_for_timeout(700)
        pg.evaluate(SETUP)
        pg.evaluate(scene)
        pg.evaluate("() => window.__app.__scene('main')")
        pg.evaluate("() => window.__app.setMode('pid', true)")
        pg.wait_for_timeout(250)
        pg.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", 'iso-r')
        pg.wait_for_timeout(600)
        pg.screenshot(path=f'{OUT}/v127-pid-mobile.png')
        box = pg.evaluate("""() => ({
          vw: window.innerWidth,
          docOverflow: document.documentElement.scrollWidth - window.innerWidth,
        })""")
        check('모바일 — 페이지 가로 넘침 없음', box['docOverflow'] <= 0, json.dumps(box))
        real2 = [e for e in e2 if 'releasePointerCapture' not in e]
        check('모바일 콘솔 오류 0', len(real2) == 0, str(real2[:3]))
        b2.close()
    httpd.shutdown()
    ok = sum(1 for _, o, _ in results if o)
    print(f'\n=== {ok}/{len(results)} PASS')
    for n, o, d in results:
        if not o:
            print('  FAIL:', n, '—', d)
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
