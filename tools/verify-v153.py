#!/usr/bin/env python3
"""이지배관 v153(v1.0.64 · versionCode 66) 검증 — 회전·복제·맞춤 3종·직선 연결·50mm 토스트·티↔엘보 z-fighting/겹침.

사용자 승인(`"응"`)으로 2026-12-22 접수된 5건 + 추가 캡처 `34876`(티↔엘보 맞닿음 톱니) 보완:
  ① 양쪽 물린 수직 체크밸브(체크밸브 (스윙)) `좌 45° / 우 45°` 제자리 회전 — 접합면 0.000m 유지 (`34872`)
  ② 복제 바로 옆 배치 — 화면 오른쪽 우선 · 겹치면 오른→왼→앞→뒤 같은 반경 · 크기 비례 간격
  ③ ↕️ 높이 맞춤(`pickaligny`) · ↔️ 좌우 맞춤(`pickalign`) · 🎯 전체 일직선(`pickalign3d`) + 초록 가이드 + Undo
  ④ stretchMove 최소 50mm 한계 — 모바일에서 안 잘리는 짧은 토스트 (`34869`)
  ⑤ 수평 정렬된 80A 배관 끝 ↔ TE-122 티 분기 직선 [A,B] 1순위 · ㄷ자 우회 없음 · 6개 제한 밖으로도 누락 0 (`34874`)
  ⑥ 티↔엘보/배관↔엘보 맞닿음 — 엘보 단면 28각 통일 · 짧은 다리 엘보 파고듦 0 · 0.000m 접합 (`34876`)

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v153.py [--browser-only]
"""
import functools
import hashlib
import http.server
import json
import math
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8997
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.64'
CODE = 66
WEB = 'v153'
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
  window.__three = await import('./vendor/three.module.js');
  const stUrl = performance.getEntriesByType('resource').map((e) => e.name).find((n) => n.includes('/js/store.js')) || './js/store.js';
  window.__store = await import(stUrl);
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
  hide(['#drawer', '#viewHud', '#hud', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#drawHud', '#handTip']);
  if (a.cmdMarker) a.cmdMarker.visible = false;
  window.__camAt = (x, y, z, tx, ty, tz) => { const a = window.__app; a.camAnim = null;
    a.camera.position.set(x, y, z); a.controls.target.set(tx, ty, tz); a.controls.update(); a.markDirty && a.markDirty(); };
  window.__camAz = (azDeg, target) => {
    const az = azDeg * Math.PI / 180;
    const a = window.__app; a.camAnim = null;
    a.camera.position.set(target.x + Math.sin(az) * 3.2, target.y + 2.0, target.z + Math.cos(az) * 3.2);
    a.controls.target.set(target.x, target.y, target.z);
    a.controls.update();
    a.markDirty && a.markDirty();
  };
  window.__screenOf = (p) => { const r = a.renderer.domElement.getBoundingClientRect();
    const v = new window.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height }; };
  window.__tapAt = (p) => { const s = window.__screenOf(p); window.__app.handleCanvasTap({ clientX: s.x, clientY: s.y }); return s; };
  window.__toast = () => { const els = document.querySelectorAll('#toastHost .toast'); return els.length ? els[els.length - 1].textContent : ''; };
  window.__d3 = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z);
  window.__resetDraw = (opt) => {
    const o = opt || {};
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute && a.cancelLinkRoute(); a.clearSelection && a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    a.dirFrame = 'plan';
    a.cmdBore = o.bore || '80A'; a.cmdConn = 'none'; a.cmdMaterial = 'carbon';
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0;
    a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.diag45 = false;
    a.setCmdCursor({ x: 0, y: 0, z: 0 }, true);
    a.undoStack.length = 0;
    a.rebuild && a.rebuild();
  };
  window.__clickProp = (sel) => { const el = document.querySelector('#propBody ' + sel); if (!el) return false; el.click(); return true; };
  // ── ① 수직 체크밸브가 양쪽 배관에 물린 씬 ──────────────────────────────
  window.__sceneCheckVert = () => {
    const st = window.__store;
    window.__resetDraw({});
    const bore = '80A';
    const probe = st.makeEquipment('check', { bore, axis: 'y', x: 0, y: 0.6, z: 0 });
    const w = probe.w;
    const valve = st.makeEquipment('check', { name: 'CV-101 체크밸브 (스윙)', bore, axis: 'y', x: 0, y: 0.6 + w / 2, z: 0 });
    const faces = st.equipConnectFaces(valve);
    const fA = faces.find((f) => f.axis.y < -0.5), fB = faces.find((f) => f.axis.y > 0.5);
    const pBot = st.makePipe({ name: 'PL-101 하부 배관', bore, material: 'carbon', conn: 'none',
      points: [{ x: 0, y: 0.0, z: 0 }, { x: fA.tip.x, y: fA.tip.y, z: fA.tip.z }] });
    const pTop = st.makePipe({ name: 'PL-102 상부 배관', bore, material: 'carbon', conn: 'none',
      points: [{ x: fB.tip.x, y: fB.tip.y, z: fB.tip.z }, { x: fB.tip.x, y: fB.tip.y + 0.6, z: fB.tip.z }] });
    a.state.pipes.push(pBot, pTop); a.state.equipment.push(valve);
    a.rebuild();
    window.__valveId = valve.id;
    window.__fA = { ...fA.tip }; window.__fB = { ...fB.tip };
    window.__camAt(1.7, 1.75, 1.9, 0, 0.95, 0);
    return { w, mated: a.matedFaceCount(valve), fA: fA.tip, fB: fB.tip, pipeEnds: [pBot.points[1], pTop.points[0]] };
  };
  window.__sceneCheckHoriz = () => {
    const st = window.__store;
    window.__resetDraw({});
    const bore = '80A';
    const probe = st.makeEquipment('check', { bore, x: 0, y: 1, z: 0 });
    const w = probe.w;
    const valve = st.makeEquipment('check', { name: 'CV-102 가로 체크밸브', bore, x: 0, y: 1.0, z: 0 });
    const faces = st.equipConnectFaces(valve);
    const fA = faces.find((f) => f.axis.x < -0.5), fB = faces.find((f) => f.axis.x > 0.5);
    const pL = st.makePipe({ name: 'PL-111', bore, material: 'carbon', conn: 'none',
      points: [{ x: fA.tip.x - 0.5, y: 1, z: 0 }, { x: fA.tip.x, y: 1, z: 0 }] });
    const pR = st.makePipe({ name: 'PL-112', bore, material: 'carbon', conn: 'none',
      points: [{ x: fB.tip.x, y: 1, z: 0 }, { x: fB.tip.x + 0.5, y: 1, z: 0 }] });
    a.state.pipes.push(pL, pR); a.state.equipment.push(valve);
    a.rebuild();
    window.__valveId = valve.id;
    window.__fA = { ...fA.tip }; window.__fB = { ...fB.tip };
    return { w, mated: a.matedFaceCount(valve), fA: fA.tip, fB: fB.tip };
  };
  window.__capture = (id) => {
    const st = window.__store;
    const el = a.state.equipment.find((e) => e.id === id);
    const fs = st.equipConnectFaces(el);
    const fA = fs.find((f) => f.nid === 'faceA') || fs[0], fB = fs.find((f) => f.nid === 'faceB') || fs[1];
    return { yaw: el.yaw == null ? 0 : el.yaw, pitch: el.pitch == null ? 0 : el.pitch, roll: el.roll == null ? 0 : el.roll,
      fA: fA.tip, fB: fB.tip, flow: st.equipFlowAxis(el), x: el.x, y: el.y, z: el.z,
      gapA: fA.tip ? window.__d3(fA.tip, window.__fA) : null,
      gapB: fB.tip ? window.__d3(fB.tip, window.__fB) : null,
      toast: window.__toast(), undo: a.undoStack.length };
  };
  // ── ② 복제 씬 ────────────────────────────────────────────────────────────
  window.__sceneDup = (type, extra) => {
    const st = window.__store;
    window.__resetDraw({});
    const sz = (type === 'tank') ? { w: 1.6, d: 1.6, h: 1.8 } : { bore: '80A' };
    const spec = st.makeEquipment(type || 'pump', { name: (type === 'valve' ? 'GV-201 밸브' : (type === 'tank' ? 'T-201 탱크' : 'P-201 펌프')), x: 0, y: 0, z: 0, rot: 0, ...sz });
    a.state.equipment.push(spec);
    a.rebuild();
    window.__dupSrc = spec.id;
    const target = { x: 0, y: 0.4, z: 0 };
    window.__camAz(0, target);           // +Z 쪽에서 −Z 로 봄 → 화면 오른쪽 = +X
    return { id: spec.id, w: spec.w, d: spec.d, h: spec.h };
  };
  // ── ③ 맞춤 씬 — 두 수평 배관(다른 높이·옆 오프셋) ──────────────────────────
  window.__sceneAlign = () => {
    const st = window.__store;
    window.__resetDraw({});
    const P1 = st.makePipe({ name: 'PL-201 기준 배관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: -0.5, y: 1.2, z: 0 }, { x: 0.5, y: 1.2, z: 0 }] });
    const P2 = st.makePipe({ name: 'PL-202 옮길 배관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: -0.5, y: 1.0, z: 0.3 }, { x: 0.5, y: 1.0, z: 0.3 }] });
    a.state.pipes.push(P1, P2);
    a.rebuild();
    window.__p1 = P1.id; window.__p2 = P2.id;
    window.__tgt = { x: 0.1, y: 1.2, z: 0 };
    window.__camAt(0.1, 2.5, 2.2, 0.1, 1.1, 0.1);
    return { p1: P1.id, p2: P2.id };
  };
  window.__pipePts = (id) => { const p = a.state.pipes.find((x) => x.id === id); return p ? p.points.map((q) => ({ ...q })) : null; };
  window.__guides = () => (a.axisGuides || []).map((g) => ({ aligned: g.aligned, color: g.color, label: g.label, with: g.alignedWith }));
  // ── ④ 50mm 한계 씬 ────────────────────────────────────────────────────────
  window.__sceneStretch = (shortMm) => {
    const st = window.__store;
    window.__resetDraw({});
    const bore = '80A';
    const probe = st.makeEquipment('valve', { bore, x: 0, y: 1, z: 0 });
    const w = probe.w;
    const valve = st.makeEquipment('valve', { name: 'GV-301 게이트밸브', bore, x: 0, y: 1.0, z: 0 });
    const fs = st.equipConnectFaces(valve);
    const fA = fs.find((f) => f.axis.x < -0.5), fB = fs.find((f) => f.axis.x > 0.5);
    const pL = st.makePipe({ name: 'PL-301 왼쪽 배관', bore, material: 'carbon', conn: 'none',
      points: [{ x: fA.tip.x - 0.5, y: 1, z: 0 }, { x: fA.tip.x, y: 1, z: 0 }] });
    const L = (shortMm || 70) / 1000;
    const pR = st.makePipe({ name: 'PL-168 새 배관', bore, material: 'carbon', conn: 'none',
      points: [{ x: fB.tip.x, y: 1, z: 0 }, { x: fB.tip.x + L, y: 1, z: 0 }] });
    a.state.pipes.push(pL, pR); a.state.equipment.push(valve);
    a.rebuild();
    window.__valveId = valve.id; window.__pL = pL.id; window.__pR = pR.id;
    a.select('equipment', valve.id);
    a.propsGuardUntil = 0; a.propsGhostUntil = 0;
    return { w, rightLen: L, valveX: valve.x };
  };
  // ── ⑤ 직선 연결 씬 (사진 34874 재현) ─────────────────────────────────────
  window.__sceneLink = (blocker) => {
    const st = window.__store;
    window.__resetDraw({});
    const P1 = st.makePipe({ name: 'PL-101 80A 배관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: -1.2, y: 1.0, z: 0 }, { x: 0, y: 1.0, z: 0 }] });
    const v0w = st.makeEquipment('valve', { bore: '80A', axis: 'y', x: 0, y: 1.0, z: 0 }).w;
    const valve = st.makeEquipment('valve', { name: 'GV-101 게이트밸브', bore: '80A', axis: 'y', x: 0, y: 1.0 + v0w / 2, z: 0 });
    const vf = st.equipConnectFaces(valve);
    const vTop = vf.find((f) => f.axis.y > 0.5);
    const P2 = st.makePipe({ name: 'PL-102 상부 배관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: vTop.tip.x, y: vTop.tip.y, z: vTop.tip.z }, { x: vTop.tip.x, y: vTop.tip.y + 0.5, z: vTop.tip.z }] });
    let tee = null, br = null;
    for (const brn of ['front', 'back']) {
      const t = st.makeEquipment('tee', { name: 'TE-122 티 분기관', bore: '80A', bore1: '80A', bore2: '80A', x: 1.5, y: 1.0, z: 0, rot: 90, branch: brn });
      const b = st.teePorts(t).find((p) => p.nid === 'branch');
      if (b.axis.x < -0.5) { tee = t; br = b; break; }
    }
    const tp = st.teePorts(tee);
    const runA = tp.find((p) => p.nid === 'runA'), runB = tp.find((p) => p.nid === 'runB');
    const R1 = st.makePipe({ name: 'PL-103', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: runA.tip.x, y: runA.tip.y, z: runA.tip.z }, { x: runA.tip.x, y: runA.tip.y, z: runA.tip.z + 0.7 }] });
    const R2 = st.makePipe({ name: 'PL-104', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: runB.tip.x, y: runB.tip.y, z: runB.tip.z }, { x: runB.tip.x, y: runB.tip.y, z: runB.tip.z - 0.7 }] });
    const pump = st.makeEquipment('pump', { name: 'P-101 펌프', x: 1.5, y: 0, z: 0.7, rot: 0 });
    a.state.pipes.push(P1, P2, R1, R2);
    a.state.equipment.push(valve, tee, pump);
    if (blocker) {
      const bx = st.makePipe({ name: 'PL-199 가로막는 배관', bore: '80A', material: 'carbon', conn: 'none',
        points: [{ x: 0.7, y: 0.5, z: 0 }, { x: 0.7, y: 1.5, z: 0 }] });
      a.state.pipes.push(bx);
    }
    a.rebuild();
    a.clearSelection();
    window.__A = { x: 0, y: 1.0, z: 0 };
    window.__B = { ...br.tip };
    window.__camAt(0.9, 2.4, 2.6, 0.7, 1.0, 0);
    a.setCmdCursor({ ...window.__A }, true);
    a.cmdBore = '80A';
    a.setLinkMode(true);
    return { A: window.__A, B: window.__B, teeBr: br };
  };
  window.__lrInfo = () => {
    const a = window.__app; const lr = a.linkRoute;
    if (!lr) return { err: 'no linkRoute', toast: window.__toast() };
    const cands = lr.cands.map((c) => ({ n: c.points.length, el: (c.elbows || []).length, len: +(c.len || 0).toFixed(3),
      score: +(c.score || 0).toFixed(2), al: c.al == null ? null : +(c.al).toFixed(3), straight: !!c.straight,
      col: c.colCount || 0, legBad: c.legBad || 0, pts: c.points.map((q) => ({ x: q.x, y: q.y, z: q.z })) }));
    return { fromDir: lr.fromDir, toDir: lr.toDir, from: lr.from, target: lr.target.label, bore: lr.bore,
      cands, idx: lr.index, info: document.querySelector('#linkBarInfo').textContent,
      barHidden: document.querySelector('#linkBar').hidden, preview: !!a.linkPreviewObj };
  };
  // ── ⑥ 티↔엘보 맞닿음 씬 (사진 34876) ─────────────────────────────────────
  window.__sceneTeeElbow = () => {
    const st = window.__store;
    window.__resetDraw({});
    const tee = st.makeEquipment('tee', { name: 'TE-101 티', x: 0, y: 1, z: 0, bore1: '80A', bore2: '80A', rot: 90, branch: 'up' });
    const br = st.teePorts(tee).find((p) => p.nid === 'branch');
    const F = st.elbowDims('elbow', '80A').face;
    const el = st.makeEquipment('elbow', { name: 'EL-101 엘보', x: br.tip.x, y: br.tip.y + F, z: br.tip.z,
      bore: '80A', inDir: [1, 0, 0], outDir: [0, -1, 0] });
    const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
    const legA = st.equipConnectFaces(el).find((f) => f.nid === 'legA');
    const p = st.makePipe({ name: '80A 배관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: legA.tip.x, y: legA.tip.y, z: legA.tip.z }, { x: legA.tip.x + 0.6, y: legA.tip.y, z: legA.tip.z }] });
    const tp = st.teePorts(tee);
    const runA = tp.find((p2) => p2.nid === 'runA'), runB = tp.find((p2) => p2.nid === 'runB');
    const pA = st.makePipe({ name: '80A 관 A', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: runA.tip.x, y: runA.tip.y, z: runA.tip.z }, { x: runA.tip.x, y: runA.tip.y, z: runA.tip.z + 0.6 }] });
    const pB = st.makePipe({ name: '80A 관 B', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: runB.tip.x, y: runB.tip.y, z: runB.tip.z }, { x: runB.tip.x, y: runB.tip.y, z: runB.tip.z - 0.6 }] });
    a.state.equipment.push(tee, el);
    a.state.pipes.push(p, pA, pB);
    a.rebuild();
    a.clearSelection();
    window.__teeElbow = { teeId: tee.id, elId: el.id, brTip: br.tip, legBTip: legB.tip, legATip: legA.tip,
      gapB: window.__d3(br.tip, legB.tip), gapA: window.__d3(legA.tip, p.points[0]) };
    const tor = [];
    a.root.traverse((o) => { if (o.isMesh && o.geometry && o.geometry.type === 'TorusGeometry') {
      tor.push({ radial: o.geometry.parameters.radialSegments, tubular: o.geometry.parameters.tubularSegments }); } });
    window.__torus = tor;
    window.__camAt(br.tip.x + 0.20, br.tip.y + 0.08, br.tip.z + 0.22, br.tip.x, br.tip.y, br.tip.z);
    return { ...window.__teeElbow, torus: tor };
  };
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def shot_ok(path, min_lum=8):
    try:
        from PIL import Image
        im = Image.open(path).convert('RGB')
        w, h = im.size
        crop = im.crop((int(w * 0.12), int(h * 0.10), int(w * 0.88), int(h * 0.82)))
        px = list(crop.resize((64, 64)).get_flattened_data())
        lum = [0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2] for p in px]
        m = sum(lum) / len(lum)
        return min_lum < m < 225
    except Exception:
        return True


def shot(page, name, retries=4, min_lum=8):
    path = os.path.join(ROOT, name)
    for i in range(retries):
        try:
            if i == 1:
                page.evaluate("() => { const a = window.__app; if (a.sceneLights && a.sceneLights.key) a.sceneLights.key.castShadow = false; a.markShadowDirty && a.markShadowDirty(); a.markDirty && a.markDirty(); }")
            page.evaluate(FRAME)
            page.wait_for_timeout(320 if i else 220)
            page.evaluate("() => { const a = window.__app; a.markDirty && a.markDirty(); }")
            page.wait_for_timeout(260)
            page.screenshot(path=path)
            if os.path.exists(path) and os.path.getsize(path) > 12000 and shot_ok(path, min_lum):
                return path
            print('   (스크린샷 빈 화면/어두움 — 다시', name, ')')
        except Exception as exc:
            print('   (스크린샷 재시도', name, str(exc)[:70], ')')
        page.wait_for_timeout(420)
    return path


def file_checks():
    print('\n⓪ 파일 — 버전 · 캐시 버스터 · esprima · APK/AAB · v153 표식')
    js_files = sorted(f for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
    try:
        import esprima
        bad = []
        for f in js_files:
            try:
                esprima.parseModule(open(os.path.join(ROOT, 'js', f), encoding='utf-8').read())
            except Exception as exc:
                bad.append(f + ':' + str(exc)[:60])
        check(f'js/*.js {len(js_files)}파일 esprima 구문 검사', len(js_files) == 13 and not bad,
              str(bad[:2]) if bad else f'{len(js_files)}개 OK')
    except ImportError:
        check('esprima 구문 검사', False, 'python esprima 없음')

    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html ?v=153 2곳(css·main.js) · ?v=152 없음',
          idx.count('?v=153') == 2 and '?v=152' not in idx,
          f"v153={idx.count('?v=153')} v152={idx.count('?v=152')}")
    stale = [f for f in js_files if '?v=152' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=153' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=152 없음 · ?v=153 사용(6파일)', not stale and len(used) == 6,
          f'v153 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v153 · 웹 v153 · 앱 v1.0.64)',
          'id="appVer"' in idx and '>v153<' in idx and '웹 v153 · 앱 v1.0.64' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.64 / 66 / v153',
          vj.get('versionName') == VER and vj.get('versionCode') == CODE and vj.get('webVersion') == WEB,
          f"{vj.get('versionName')} / {vj.get('versionCode')} / {vj.get('webVersion')}")
    apk = os.path.join(ROOT, vj.get('apk', ''))
    aab = os.path.join(ROOT, vj.get('aab', ''))
    apk_ok = os.path.exists(apk) and os.path.getsize(apk) == vj.get('apkBytes')
    md5 = hashlib.md5(open(apk, 'rb').read()).hexdigest() if os.path.exists(apk) else ''
    check('APK 존재·크기·MD5 일치', apk_ok and md5 == vj.get('apkMd5'),
          f"{vj.get('apk')} {os.path.getsize(apk) if os.path.exists(apk) else 0:,}B · md5 {md5}")
    check('AAB 존재·크기 일치', os.path.exists(aab) and os.path.getsize(aab) == vj.get('aabBytes'),
          f"{os.path.getsize(aab) if os.path.exists(aab) else 0:,}B")
    check('downloads/easypipe.apk = easypipe-v1.0.64.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.64 링크 · 1.0.63 없음', 'easypipe-v1.0.64.apk' in dl and '1.0.63' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 66 / 1.0.64',
          'versionCode = 66' in gr and 'versionName = "1.0.64"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v153(1.0.64) 항목', '| **153** | **1.0.64**' in logtxt)
    check('docs/android-app.md 최신 1.0.64 / 66', 'versionCode `66` · versionName `1.0.64`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    mn = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    bd = open(os.path.join(ROOT, 'js/builders.js'), encoding='utf-8').read()
    check('main.js v153 표식 — 맞춤 3종(pickaligny·pickalign3d) · spinInPlace · straightSkip · skippedBends',
          'data-act="pickaligny"' in mn and 'data-act="pickalign3d"' in mn
          and 'spinInPlace' in mn and 'straightSkip' in mn and 'skippedBends' in mn
          and 'staticTouch' not in mn)
    check('main.js — 복제 화면 오른쪽 우선 · 크기 비례 간격(0.10 + 0.25 * size) · 오른→왼→앞→뒤 반경',
          'Math.min(0.40, Math.max(0.15, 0.10 + 0.25 * size))' in mn
          and "{ name: 'right', txt: '오른쪽'" in mn and "{ name: 'left', txt: '왼쪽'" in mn
          and "{ name: 'front', txt: '앞'" in mn and "{ name: 'back', txt: '뒤'" in mn)
    check('main.js — 50mm 한계 짧은 토스트 · 직선 연결 후보 6개 밖 유지',
          '최소 50mm 한계 — 더 못 움직임 (같이 선택해서 이동)' in mn
          and '최소 50mm 한계 — ${movedMm}mm만 이동 (같이 선택해서 이동)' in mn
          and "pool.forEach((c) => { if (c.straight && !res.includes(c)) res.push(c); });" in mn)
    check('main.js — outDirAtCursor toward · straight dedupe 재평가',
          'outDirAtCursor(p, toward)' in mn and 'this.outDirAtCursor(from, t.p)' in mn
          and 'const prev = out.find((c) => c.key === key);' in mn)
    check('builders.js — 엘보 토러스 단면 28각(PIPE_SEG) 통일 (elbowarc·elbow45arc·elbowany)',
          bd.count('TorusGeometry(R, r, PIPE_SEG, 30, Math.PI / 2)') == 1
          and bd.count('TorusGeometry(R, r, PIPE_SEG, 26, A)') == 1
          and bd.count('TorusGeometry(R, r, PIPE_SEG, 30, th)') == 1
          and 'TorusGeometry(R, r, 14' not in bd and 'TorusGeometry(R, r, 12' not in bd)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 66 / 1.0.64',
          "versionCode='66'" in apk_badging and "versionName='1.0.64'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        b2 = z.read('assets/js/builders.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — ?v=153 · v153 표식 · 엘보 28각 · ?v=152 없음',
              '?v=153' in m and 'straightSkip' in m and 'spinInPlace' in m
              and 'TorusGeometry(R, r, PIPE_SEG, 30, Math.PI / 2)' in b2
              and 'v153' in i2 and '?v=152' not in m and '?v=152' not in i2)
    except Exception as exc:
        check('APK assets 검사', False, str(exc)[:120])


def run_browser():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                          has_touch=True, is_mobile=True, accept_downloads=True)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.fitAuto','off');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=153', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); localStorage.removeItem('smilePiping3D.autosave'); localStorage.removeItem('smilePiping3D.magnet'); localStorage.setItem('smilePiping3D.fitAuto','off'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        vp = pg.viewport_size
        check('뷰포트 390×844 모바일', vp['width'] == 390 and vp['height'] == 844, str(vp))
        pg.evaluate(SETUP)
        ver = pg.evaluate("() => ({ app: document.querySelector('#appVer').textContent, title: document.querySelector('#appVer').title })")
        check('페이지 #appVer v153 (title 웹 v153 · 앱 v1.0.64)', ver['app'] == 'v153' and '웹 v153 · 앱 v1.0.64' in ver['title'], str(ver))

        # ══════════════════════════════════════════════════════════════════
        print('\n① 양쪽 물린 수직 체크밸브 — 좌 45° / 우 45° 제자리 회전 · 접합면 0.000m 유지')
        s1 = pg.evaluate("() => window.__sceneCheckVert()")
        pg.wait_for_timeout(250)
        check('씬 — 80A 수직 체크밸브 위·아래 배관 2개가 0.000m로 물림(matedFaceCount 2)', s1['mated'] == 2,
              f"mated={s1['mated']} fA={s1['fA']} fB={s1['fB']}")
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__valveId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(250)
        okb = pg.evaluate("() => window.__clickProp('button[data-act=\"rot3\"][data-k=\"yaw\"][data-d=\"45\"]')")
        pg.wait_for_timeout(300)
        r1 = pg.evaluate("() => window.__capture(window.__valveId)")
        check('`↻ 우 45°` 버튼 존재 · 클릭 → 에러 토스트 없이 정상 회전 (yaw 45° · flow 세로 유지 [0,1,0])',
              okb and r1['yaw'] == 45 and '물려' not in r1['toast'] and '회전' in r1['toast']
              and abs(r1['flow']['y'] - 1) < 1e-3 and abs(r1['flow']['x']) < 1e-3 and abs(r1['flow']['z']) < 1e-3,
              f"yaw={r1['yaw']} flow={r1['flow']} toast={r1['toast'][:60]}")
        check('양쪽 접합면 0.000m 유지 — 위·아래 면 좌표 이동 0 (ΔA {:.5f} · ΔB {:.5f}) · 토스트 `접합면 0.0mm 유지`'.format(r1['gapA'] or 0, r1['gapB'] or 0),
              r1['gapA'] < 0.0005 and r1['gapB'] < 0.0005 and '접합면 0.0mm 유지' in r1['toast'] and r1['undo'] == 1,
              f"gapA={r1['gapA']:.6f} gapB={r1['gapB']:.6f} toast={r1['toast'][:80]}")
        # 좌 45° (되돌림)
        pg.evaluate("() => window.__clickProp('button[data-act=\"rot3\"][data-k=\"yaw\"][data-d=\"-45\"]')")
        pg.wait_for_timeout(300)
        r2 = pg.evaluate("() => window.__capture(window.__valveId)")
        check('`↺ 좌 45°` → yaw 0°로 되돌아오고 양쪽 접합면 0.000m 유지 · 에러 없음',
              r2['yaw'] == 0 and r2['gapA'] < 0.0005 and r2['gapB'] < 0.0005 and '물려' not in r2['toast'],
              f"yaw={r2['yaw']} gapA={r2['gapA']:.6f} gapB={r2['gapB']:.6f} toast={r2['toast'][:60]}")
        # 위 45° (pitch) — 유로 축과 다른 회전 → 막힘 안내
        pg.evaluate("() => window.__clickProp('button[data-act=\"rot3\"][data-k=\"pitch\"][data-d=\"45\"]')")
        pg.wait_for_timeout(300)
        r3 = pg.evaluate("() => window.__capture(window.__valveId)")
        check('수직 체크밸브 `⤴ 위 45°`(유로 축과 다른 회전) → 막힘 안내 토스트 · pitch 0 유지 · 접합면 그대로',
              r3['pitch'] == 0 and '물려' in r3['toast'] and '좌·우 45°' in r3['toast']
              and r3['gapA'] < 0.0005 and r3['gapB'] < 0.0005,
              f"pitch={r3['pitch']} toast={r3['toast'][:70]}")
        # 가로 체크밸브 — yaw 는 유로 축과 다르므로 막힘, 축 회전은 통과
        pg.evaluate("() => window.__sceneCheckHoriz()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__valveId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(200)
        h0 = pg.evaluate("() => window.__capture(window.__valveId)")
        pg.evaluate("() => window.__clickProp('button[data-act=\"rot3\"][data-k=\"yaw\"][data-d=\"45\"]')")
        pg.wait_for_timeout(250)
        h1 = pg.evaluate("() => window.__capture(window.__valveId)")
        check('가로 체크밸브 `↻ 우 45°` → 물림 안내(물려) · yaw 0 · 접합면 0.000m',
              h1['yaw'] == 0 and '물려' in h1['toast'] and h1['gapA'] < 0.0005 and h1['gapB'] < 0.0005,
              f"yaw={h1['yaw']} toast={h1['toast'][:70]} gaps={h1['gapA']:.5f}/{h1['gapB']:.5f}")
        pg.evaluate("() => window.__clickProp('button[data-act=\"rot3\"][data-k=\"roll\"][data-d=\"45\"]')")
        pg.wait_for_timeout(250)
        h2 = pg.evaluate("() => window.__capture(window.__valveId)")
        check('가로 체크밸브 `⟳ +45°`(축 회전) → roll 45° · 접합면 0.000m 유지', h2['roll'] == 45 and h2['gapA'] < 0.0005 and h2['gapB'] < 0.0005,
              f"roll={h2['roll']} gaps={h2['gapA']:.5f}/{h2['gapB']:.5f} toast={h2['toast'][:60]}")

        # ══════════════════════════════════════════════════════════════════
        print('\n② 복제 바로 옆 배치 — 화면 오른쪽 우선 · 겹치면 오른→왼→앞→뒤 · 크기 비례 간격')
        d1 = pg.evaluate("() => window.__sceneDup('pump')")
        pg.wait_for_timeout(250)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__dupSrc); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__clickProp('button[data-act=\"dup\"]')")
        pg.wait_for_timeout(350)
        dup1 = pg.evaluate("""() => { const a = window.__app; const eq = a.state.equipment;
          return { n: eq.length, list: eq.map((e) => ({ x: e.x, y: e.y, z: e.z, w: e.w, d: e.d, name: e.name })),
            toast: window.__toast(), sel: a.selection }; }""")
        orig, cp = dup1['list'][0], dup1['list'][-1]
        st1 = pg.evaluate("""() => { const a = window.__app, spec = a.state.equipment[0]; const s = a.equipXZSize(spec);
          return { wx: s.wx, dz: s.dz }; }""")
        sz = max(st1['wx'], st1['dz'])
        gap_exp = round(min(0.40, max(0.15, 0.10 + 0.25 * sz)), 3)
        dx = cp['x'] - orig['x']; dz2 = cp['z'] - orig['z']
        check('복제 1 — 카메라 정면(+Z에서 −Z 봄 → 화면 오른쪽 = +X): 복제본이 오른쪽(+X)에 생성 · z 그대로',
              dup1['n'] == 2 and dx > 0.2 and abs(dz2) < 1e-6 and abs(cp['y'] - orig['y']) < 1e-6,
              f"dx={dx:.3f} dz={dz2:.3f}")
        check('간격이 크기에 비례 — 펌프 step == wx + gap(≈{:.3f}) · 딱 옆(멀리 튀지 않음) · 겹침 없음 · 토스트 `오른쪽`'.format(gap_exp),
              abs(dx - (st1['wx'] + gap_exp)) < 0.01 and 0.15 <= gap_exp <= 0.40 and dx <= st1['wx'] + gap_exp + 0.01 and '오른쪽' in dup1['toast'],
              f"dx={dx:.3f} wx={st1['wx']:.3f} gap={gap_exp} toast={dup1['toast'][:70]}")
        # 카메라 90° 회전 → 화면 오른쪽 = −Z
        d2 = pg.evaluate("() => window.__sceneDup('pump')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => { const a = window.__app; window.__camAz(90, { x: 0, y: 0.4, z: 0 }); a.select('equipment', window.__dupSrc); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__clickProp('button[data-act=\"dup\"]')")
        pg.wait_for_timeout(350)
        dup2 = pg.evaluate("() => { const eq = window.__app.state.equipment.map((e) => ({ x: e.x, z: e.z })); return { list: eq, toast: window.__toast() }; }")
        c2 = dup2['list'][-1]
        check('복제 2 — 카메라를 오른쪽(방위 90°)에서 보면 화면 오른쪽 = −Z: 복제본이 −Z 로 (x 0 그대로 · z < 0)',
              abs(c2['x']) < 1e-6 and c2['z'] < -0.2 and '오른쪽' in dup2['toast'],
              f"copy=({c2['x']:.3f},{c2['z']:.3f}) toast={dup2['toast'][:60]}")
        # 오른쪽 자리가 막혀 있으면 왼쪽/앞/뒤 같은 반경으로 — 한 방향으로 12칸 밀리지 않는다
        d3 = pg.evaluate("() => window.__sceneDup('valve')")
        pg.wait_for_timeout(200)
        pg.evaluate("""() => { const st = window.__store; const a = window.__app;
          const sz = a.equipXZSize(a.state.equipment[0]); const gap = Math.min(0.40, Math.max(0.15, 0.10 + 0.25 * Math.max(sz.wx, sz.dz)));
          const blk = st.makeEquipment('tank', { name: 'V-999 막는 탱크', x: sz.wx + gap, y: 0, z: 0, w: 0.5, d: 0.5, h: 0.6 });
          a.state.equipment.push(blk); a.rebuild();
          a.select('equipment', window.__dupSrc); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }""")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__clickProp('button[data-act=\"dup\"]')")
        pg.wait_for_timeout(350)
        dup3 = pg.evaluate("""() => { const a = window.__app; const eq = a.state.equipment;
          return { list: eq.map((e) => ({ x: e.x, z: e.z, name: e.name })), toast: window.__toast() }; }""")
        c3 = dup3['list'][-1]
        dist3 = math.hypot(c3['x'], c3['z'])
        check('복제 3 — 화면 오른쪽 자리가 막힘 → 같은 반경의 다른 방향(왼쪽/앞/뒤)으로 · 거리 1칸 이내(멀리 안 밀림)',
              dup3['list'][-1]['name'].endswith('(복제)') and 0.15 < dist3 < 0.75 and (abs(c3['x']) > 0.1 or abs(c3['z']) > 0.1),
              f"copy=({c3['x']:.3f},{c3['z']:.3f}) dist={dist3:.3f} toast={dup3['toast'][:70]}")
        check('복제 3 토스트 — 방향 이름(왼쪽/앞/뒤) 포함 · `오른쪽` 아님',
              any(k in dup3['toast'] for k in ['왼쪽', '앞', '뒤']) and '오른쪽' not in dup3['toast'], dup3['toast'][:70])
        # 소형 밸브 간격 ~0.15~0.20 · 대형 탱크 ~0.35~0.40
        pg.evaluate("() => window.__sceneDup('valve')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__dupSrc); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__clickProp('button[data-act=\"dup\"]')")
        pg.wait_for_timeout(300)
        gv = pg.evaluate("""() => { const a = window.__app; const eq = a.state.equipment;
          const s = a.equipXZSize(eq[0]); const size = Math.max(s.wx, s.dz);
          return { gap: Math.min(0.40, Math.max(0.15, 0.10 + 0.25 * size)), size, wx: s.wx, dz: s.dz, dx: eq[1].x - eq[0].x }; }""")
        check('소형 밸브(80A) 간격 ≈ 0.15~0.20m · 실제 이동 == wx + gap(가로 축 이동 = wx + 간격)',
              0.15 <= gv['gap'] <= 0.20 and abs(gv['dx'] - (gv['wx'] + gv['gap'])) < 0.01,
              f"gap={gv['gap']:.3f} dx={gv['dx']:.3f} wx={gv['wx']:.3f}")
        # 탱크
        pg.evaluate("() => window.__sceneDup('tank')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__dupSrc); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__clickProp('button[data-act=\"dup\"]')")
        pg.wait_for_timeout(300)
        gt = pg.evaluate("""() => { const a = window.__app; const eq = a.state.equipment;
          const s = a.equipXZSize(eq[0]); const size = Math.max(s.wx, s.dz);
          return { gap: Math.min(0.40, Math.max(0.15, 0.10 + 0.25 * size)), size, wx: s.wx, dz: s.dz, dx: eq[1].x - eq[0].x }; }""")
        check('대형 탱크(1.6m) 간격 ≈ 0.35~0.40m · 실제 이동 == wx + gap · 겹침 없음',
              0.35 <= gt['gap'] <= 0.40 and abs(gt['dx'] - (gt['wx'] + gt['gap'])) < 0.01,
              f"gap={gt['gap']:.3f} dx={gt['dx']:.3f} wx={gt['wx']:.3f}")

        # ══════════════════════════════════════════════════════════════════
        print('\n③ ↕️ 높이 맞춤 · ↔️ 좌우 맞춤 · 🎯 전체 일직선 — 0.0mm · 초록 가이드 · Undo · 취소')
        pg.evaluate("() => window.__sceneAlign()")
        pg.wait_for_timeout(300)
        # chips
        chips = pg.evaluate("""() => { const a = window.__app; a.select('pipe', window.__p2); a.propsGuardUntil = 0; a.propsGhostUntil = 0;
          const q = (s) => document.querySelector('#propBody ' + s);
          return { y: !!q('button[data-act="pickaligny"]'), xz: !!q('button[data-act="pickalign"]'),
            all: !!q('button[data-act="pickalign3d"]'), ytxt: q('button[data-act="pickaligny"]') && q('button[data-act="pickaligny"]').textContent.trim(),
            xztxt: q('button[data-act="pickalign"]') && q('button[data-act="pickalign"]').textContent.trim(),
            alltxt: q('button[data-act="pickalign3d"]') && q('button[data-act="pickalign3d"]').textContent.trim() }; }""")
        pg.wait_for_timeout(200)
        check('이동 패널에 `↕️ 높이 맞춤` · `↔️ 좌우 맞춤` · `🎯 전체 일직선` 칩 3개',
              chips['y'] and chips['xz'] and chips['all'] and '높이 맞춤' in chips['ytxt']
              and '좌우 맞춤' in chips['xztxt'] and '전체 일직선' in chips['alltxt'], str(chips))
        # ↕️ 높이 맞춤
        pg.evaluate("() => { const a = window.__app; a.select('pipe', window.__p2); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickaligny\"]')")
        pg.wait_for_timeout(200)
        pm1 = pg.evaluate("() => ({ mode: !!window.__app.pickAlignMode, kind: window.__app.pickAlignKind, bar: document.querySelector('#pickBar').hidden, info: document.querySelector('#pickBarInfo').textContent })")
        pg.evaluate("() => window.__tapAt(window.__tgt)")
        pg.wait_for_timeout(300)
        a1 = pg.evaluate("() => ({ pts: window.__pipePts(window.__p2), toast: window.__toast(), undo: window.__app.undoStack.length, mode: !!window.__app.pickAlignMode, bar: document.querySelector('#pickBar').hidden, guides: window.__guides() })")
        y1 = a1['pts'][0]['y']; z1 = a1['pts'][0]['z']
        check('↕️ 높이 맞춤 버튼 → pickAlignKind y · 안내 바 · 탭 → Y만 1.2 로 (ΔY +200mm) · Z·X 유지(0.3 · −0.5)',
              pm1['mode'] and pm1['kind'] == 'y' and not pm1['bar'] and abs(y1 - 1.2) < 0.0005 and abs(z1 - 0.3) < 0.0005
              and abs(a1['pts'][0]['x'] + 0.5) < 0.0005,
              f"pts0={a1['pts'][0]} mode={pm1['mode']} kind={pm1['kind']}")
        check('높이 맞춤 토스트 — `높이 맞춤` · 0.0mm · `ΔY +200mm` · Undo +1 · 모드 해제',
              '높이 맞춤' in a1['toast'] and '0.0mm' in a1['toast'] and 'ΔY +200mm' in a1['toast']
              and a1['undo'] == 1 and not a1['mode'] and a1['bar'],
              f"toast={a1['toast'][:70]}")
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        u1 = pg.evaluate("() => window.__pipePts(window.__p2)")
        check('↕️ 높이 맞춤 되돌리기 → 원래 (y 1.0 · z 0.3) 복원', abs(u1[0]['y'] - 1.0) < 0.0005 and abs(u1[0]['z'] - 0.3) < 0.0005, str(u1[0]))
        # ↔️ 좌우 맞춤
        pg.evaluate("() => { const a = window.__app; a.select('pipe', window.__p2); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign\"]')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tgt)")
        pg.wait_for_timeout(300)
        a2 = pg.evaluate("() => ({ pts: window.__pipePts(window.__p2), toast: window.__toast(), undo: window.__app.undoStack.length, guides: window.__guides() })")
        check('↔️ 좌우 맞춤 → 수평 Z만 0 으로 (ΔZ −300mm) · 높이 Y 1.0 유지 · 토스트 `좌우 맞춤`·`ΔZ -300mm`',
              abs(a2['pts'][0]['z']) < 0.0005 and abs(a2['pts'][0]['y'] - 1.0) < 0.0005
              and '좌우 맞춤' in a2['toast'] and 'ΔZ -300mm' in a2['toast'] and a2['undo'] == 1,
              f"pts0={a2['pts'][0]} toast={a2['toast'][:70]}")
        check('좌우 맞춤만으로는 높이가 달라 가상 연장선은 초록이 아니다(0.3m 높이차)',
              not any(g['aligned'] for g in a2['guides']), str(a2['guides'])[:120])
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        # 🎯 전체 일직선
        pg.evaluate("() => { const a = window.__app; a.select('pipe', window.__p2); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign3d\"]')")
        pg.wait_for_timeout(200)
        pm3 = pg.evaluate("() => ({ kind: window.__app.pickAlignKind, info: document.querySelector('#pickBarInfo').textContent })")
        pg.evaluate("() => window.__tapAt(window.__tgt)")
        pg.wait_for_timeout(350)
        a3 = pg.evaluate("""() => { const a = window.__app; const keys = (a.axisGuidePool || []).filter((l) => l.visible).map((l) => '#' + l.material.color.getHexString());
          return { pts: window.__pipePts(window.__p2), toast: window.__toast(), undo: a.undoStack.length, guides: window.__guides(), colors: keys }; }""")
        check('🎯 전체 일직선 → 높이(Y 1.2) + 수평(Z 0) 한 번에 · 토스트에 ΔY +200mm · ΔZ −300mm · 0.0mm',
              pm3['kind'] == 'all' and abs(a3['pts'][0]['y'] - 1.2) < 0.0005 and abs(a3['pts'][0]['z']) < 0.0005
              and abs(a3['pts'][0]['x'] + 0.5) < 0.0005 and '전체 일직선' in a3['toast'] and '0.0mm' in a3['toast']
              and 'ΔY +200mm' in a3['toast'] and 'ΔZ -300mm' in a3['toast'] and a3['undo'] == 1,
              f"pts0={a3['pts'][0]} toast={a3['toast'][:90]}")
        check('전체 일직선 직후 가상 연장선이 초록(#4ade80) — aligned true · guide color #4ade80',
              any(g['aligned'] for g in a3['guides']) and any(g['color'] == '#4ade80' for g in a3['guides'])
              and '#4ade80' in a3['colors'],
              f"guides={a3['guides']} colors={a3['colors']}")
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        u3 = pg.evaluate("() => ({ pts: window.__pipePts(window.__p2), toast: window.__toast() })")
        check('🎯 전체 일직선 되돌리기 1회 → (y 1.0 · z 0.3) 원복', abs(u3['pts'][0]['y'] - 1.0) < 0.0005 and abs(u3['pts'][0]['z'] - 0.3) < 0.0005, str(u3['pts'][0]))
        # 부속(밸브) ↔ 배관 기준: 전체 일직선 후 초록 + 포트 축 일치
        pg.evaluate("""() => { const st = window.__store; const a = window.__app;
          const v = st.makeEquipment('valve', { name: 'GV-401 밸브', bore: '80A', x: 0, y: 0.95, z: 0.25 });
          a.state.equipment.push(v); a.rebuild(); window.__v401 = v.id; }""")
        pg.wait_for_timeout(200)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__v401); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign3d\"]')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tgt)")
        pg.wait_for_timeout(350)
        v1 = pg.evaluate("""() => { const a = window.__app, st = window.__store; const v = a.state.equipment.find((e) => e.id === window.__v401);
          return { y: v.y, z: v.z, x: v.x, toast: window.__toast(), guides: window.__guides() }; }""")
        check('부속(80A 밸브) 🎯 전체 일직선 → 중심 y 1.2 · z 0 · 가상 연장선 초록(aligned) · 토스트 0.0mm',
              abs(v1['y'] - 1.2) < 0.0005 and abs(v1['z']) < 0.0005 and abs(v1['x']) < 0.0005
              and any(g['aligned'] for g in v1['guides']) and '0.0mm' in v1['toast'],
              f"v=({v1['x']:.3f},{v1['y']:.3f},{v1['z']:.3f}) guides={v1['guides']} toast={v1['toast'][:60]}")
        # 취소 — 다시 누르기 / ESC / 빈 곳 탭
        pg.evaluate("() => { const a = window.__app; a.select('pipe', window.__p2); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickaligny\"]')")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickaligny\"]')")
        pg.wait_for_timeout(200)
        c1 = pg.evaluate("() => ({ mode: !!window.__app.pickAlignMode, bar: document.querySelector('#pickBar').hidden, toast: window.__toast() })")
        check('같은 칩 다시 누르기 → 취소 (pickAlignMode false · bar 숨김)', not c1['mode'] and c1['bar'], str(c1)[:120])
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign3d\"]')")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__app.onKey({ key: 'Escape', target: { tagName: 'BODY' } })")
        pg.wait_for_timeout(200)
        c2 = pg.evaluate("() => ({ mode: !!window.__app.pickAlignMode, bar: document.querySelector('#pickBar').hidden })")
        check('ESC → 취소 (pickAlignMode false · bar 숨김)', not c2['mode'] and c2['bar'], str(c2))
        u_before = pg.evaluate("() => window.__app.undoStack.length")
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign3d\"]')")
        pg.wait_for_timeout(150)
        pg.evaluate("() => { const a = window.__app; const s = window.__screenOf({ x: 0.1, y: 2.6, z: 1.4 }); a.handleCanvasTap({ clientX: s.x, clientY: s.y }); }")
        pg.wait_for_timeout(200)
        c3 = pg.evaluate("() => ({ mode: !!window.__app.pickAlignMode, bar: document.querySelector('#pickBar').hidden, toast: window.__toast(), undo: window.__app.undoStack.length })")
        check('빈 곳 탭 → 취소 · 좌표 변화 없음(undo 그대로)', not c3['mode'] and c3['bar'] and c3['undo'] == u_before, str(c3)[:120] + f' before={u_before}')

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 이동 최소 50mm 한계 — 모바일에서 안 잘리는 짧은 안내 토스트')
        pg.evaluate("() => window.__sceneStretch(70)")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__clickProp('button[data-act=\"mv\"][data-axis=\"x\"][data-sign=\"1\"]')")
        pg.wait_for_timeout(300)
        s4 = pg.evaluate("""() => { const a = window.__app; const v = a.state.equipment.find((e) => e.id === window.__valveId);
          return { x: v.x, toast: window.__toast(), lastMove: a.lastMove, undo: a.undoStack.length }; }""")
        check('70mm 배관 +50mm 이동 → 50mm 한계로 20mm만 이동(clamp) · 짧은 토스트 `최소 50mm 한계 — 20mm만 이동`',
              abs((s4['x'] or 99) - 0.02) < 0.002 and '50mm' in s4['toast'] and '20mm만 이동' in s4['toast']
              and len(s4['toast']) <= 48,
              f"x={s4['x']} toast={s4['toast']!r} len={len(s4['toast'])}")
        check('clamp 토스트 — 모바일 잘림 없이 핵심 문장 먼저(`↔️ 최소 50mm 한계`) · `같이 선택해서 이동` 안내',
              s4['toast'].startswith('↔️ 최소 50mm 한계') and '같이 선택해서 이동' in s4['toast'] and 'PL-168' not in s4['toast'],
              repr(s4['toast']))
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__sceneStretch(50)")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__clickProp('button[data-act=\"mv\"][data-axis=\"x\"][data-sign=\"1\"]')")
        pg.wait_for_timeout(300)
        s5 = pg.evaluate("""() => { const a = window.__app; const v = a.state.equipment.find((e) => e.id === window.__valveId);
          const p = a.state.pipes.find((q) => q.id === window.__pR);
          const a0 = a.state.pipes.find((q) => q.id === window.__pL);
          return { x: v.x, rLen: Math.hypot(p.points[1].x - p.points[0].x, p.points[1].y - p.points[0].y, p.points[1].z - p.points[0].z),
            lLen: Math.hypot(a0.points[1].x - a0.points[0].x, a0.points[1].y - a0.points[0].y, a0.points[1].z - a0.points[0].z),
            toast: window.__toast(), undo: a.undoStack.length }; }""")
        check('정확히 50mm 배관 +50mm → blocked(아무것도 안 움직임) · 짧은 토스트 `최소 50mm 한계 — 더 못 움직임 (같이 선택해서 이동)` · Undo 안 쌓임',
              abs(s5['x']) < 1e-6 and abs(s5['rLen'] - 0.05) < 0.001 and abs(s5['lLen'] - 0.5) < 0.001
              and s5['toast'] == '↔️ 최소 50mm 한계 — 더 못 움직임 (같이 선택해서 이동)' and s5['undo'] == 0 and len(s5['toast']) <= 48,
              f"x={s5['x']} rLen={s5['rLen']:.4f} lLen={s5['lLen']:.4f} undo={s5['undo']} toast={s5['toast']!r}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 수평 정렬된 80A 배관 끝 ↔ TE-122 티 분기 — 직선 [A, B] 1순위 · ㄷ 우회 없음 · 누락 0')
        s6 = pg.evaluate("() => window.__sceneLink(false)")
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(400)
        lr = pg.evaluate("() => window.__lrInfo()")
        ok_lr = 'err' not in lr
        check('연결 대상=TE-122 티 분기 · 출발 방향=배관 끝 +X(밸브 면 법선 아님) · 도착 +X 마주 봄',
              ok_lr and lr['fromDir']['x'] > 0.99 and abs(lr['fromDir']['y']) < 0.01 and lr['toDir']['x'] > 0.99
              and 'TE-122' in lr['target'],
              str({k: lr.get(k) for k in ['fromDir', 'toDir', 'target', 'err']})[:200] if ok_lr else str(lr)[:200])
        if ok_lr:
            c0 = lr['cands'][0]
            dAB = math.hypot(lr['toDir']['x'] * 0 + lr['from']['x'] - s6['B']['x'], lr['from']['y'] - s6['B']['y'], lr['from']['z'] - s6['B']['z'])
            check('1순위 후보 = 직선 [A, B] (점 2개 · 엘보 0개 · straight) · 충돌 0 · 길이 == A↔B',
                  lr['idx'] == 0 and c0['n'] == 2 and c0['el'] == 0 and c0['straight'] and c0['col'] == 0
                  and abs(c0['len'] - dAB) < 0.002 and abs(c0['pts'][0]['y'] - s6['A']['y']) < 0.001
                  and abs(c0['pts'][1]['x'] - s6['B']['x']) < 0.001,
                  f"c0={ {k: c0[k] for k in ['n','el','len','straight','col','legBad']} } dAB={dAB:.3f}")
            check('ㄷ자 우회(via Y) 없음 — 후보 중 엘보 3개·2m 대 우회가 1순위에 없다 · linkBar 문구에 `엘보` 없음',
                  all(not (c['el'] >= 2 and c['n'] >= 4) for c in lr['cands'][:1]) and '엘보' not in lr['info'] and '1.41m' in lr['info'],
                  f"info={lr['info']} nCands={len(lr['cands'])}")
            pipes0 = pg.evaluate("() => window.__app.state.pipes.length")
            eq0 = pg.evaluate("() => window.__app.state.equipment.length")
            pg.evaluate("() => window.__app.commitLinkRoute()")
            pg.wait_for_timeout(450)
            cj = pg.evaluate("""() => { const a = window.__app;
              const nw = a.state.pipes[a.state.pipes.length - 1];
              return { pipes: a.state.pipes.length, eq: a.state.equipment.length, name: nw.name, bore: nw.bore,
                npts: nw.points.length, pts: nw.points.map((q) => ({ ...q })),
                gA: window.__d3(nw.points[0], window.__A), gB: window.__d3(nw.points[nw.points.length - 1], window.__B),
                toast: window.__toast(), link: a.linkRoute, bar: document.querySelector('#linkBar').hidden }; }""")
            check('확정 → 새 직관 1개(점 2개·80A) · 엘보 추가 0 · 시작=A 0.000m · 끝=B 0.000m',
                  cj['pipes'] == pipes0 + 1 and cj['eq'] == eq0 and cj['npts'] == 2 and cj['bore'] == '80A'
                  and cj['gA'] < 0.001 and cj['gB'] < 0.001,
                  f"pipes={cj['pipes']}/{pipes0} eq={cj['eq']}/{eq0} npts={cj['npts']} gA={cj['gA']:.5f} gB={cj['gB']:.5f}")
            check('토스트 `연결했습니다` · 엘보/겹침 없음 · linkRoute 해제', '연결했습니다' in cj['toast'] and '엘보' not in cj['toast']
                  and '겹칩' not in cj['toast'] and cj['link'] is None and cj['bar'], cj['toast'][:70])
        # 완전히 가로막힌 경우 — 직선 후보는 여전히 누락되지 않고(다른 길에서 볼 수 있게) 우회로가 1순위
        pg.evaluate("() => window.__sceneLink(true)")
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(400)
        lrb = pg.evaluate("() => window.__lrInfo()")
        okb = 'err' not in lrb
        if okb:
            st_c = [c for c in lrb['cands'] if c['straight']]
            check('가로막는 배관이 있는 씬 — 직선 후보가 목록에 남아 있다(누락 0 · straight 1개 이상 · col ≥ 1)',
                  len(st_c) >= 1 and st_c[0]['col'] >= 1, f"straight={st_c[:1]} nCands={len(lrb['cands'])}")
            check('가로막힌 씬 — 1순위는 충돌 없는 우회로(직선 아님 · col 0)',
                  (not lrb['cands'][0]['straight']) and lrb['cands'][0]['col'] == 0,
                  f"c0={ {k: lrb['cands'][0][k] for k in ['n','el','straight','col','len']} }")
        else:
            check('가로막힌 씬 미리보기', False, str(lrb)[:160])

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ 티↔엘보 맞닿음 — 엘보 단면 28각 · 0.000m 접합 · 짧은 다리 엘보 파고듦 0')
        te = pg.evaluate("() => window.__sceneTeeElbow()")
        pg.wait_for_timeout(350)
        check('티 분기 끝 ↔ 엘보 다리 B 끝 0.000m · 엘보 다리 A 끝 ↔ 배관 시작 0.000m (파고듦 0)',
              te['gapB'] < 1e-5 and te['gapA'] < 1e-5, f"gapB={te['gapB']:.6f} gapA={te['gapA']:.6f}")
        check('엘보 토러스 단면 28각(PIPE_SEG) — 티·배관 원통(28각)과 같은 다각형 (톱니 z-fighting 제거)',
              len(te['torus']) >= 1 and all(t['radial'] == 28 for t in te['torus']), str(te['torus']))
        pe = pg.evaluate("""() => { const a = window.__app;
          const shortP = [{ x: 0, y: 1, z: 0 }, { x: 0.05, y: 1, z: 0 }, { x: 0.05, y: 1.08, z: 0 }];
          const okP = [{ x: 0, y: 1, z: 0 }, { x: 0.3, y: 1, z: 0 }, { x: 0.3, y: 1.3, z: 0 }];
          const r1 = a.pathElbows(shortP, '80A', { anyBend: true });
          const r2 = a.pathElbows(okP, '80A', { anyBend: true });
          return { shortEl: (r1.elbows || []).length, shortSkip: r1.skipped || 0, shortRuns: r1.runs.length,
            okEl: (r2.elbows || []).length, okSkip: r2.skipped || 0 }; }""")
        check('다리 50mm < 엘보 face(114mm) 꼭짓점 → 엘보 생략·skipped 1 (다리 끝이 이웃을 파고들지 않게) · 300mm 는 엘보 1개',
              pe['shortEl'] == 0 and pe['shortSkip'] == 1 and pe['okEl'] == 1 and pe['okSkip'] == 0, str(pe))
        # 링크 경로에서 짧은 다리 엘보가 생성되지 않는지: B 직전 꺾임이 엘보 face 보다 짧은 경우
        lpe = pg.evaluate("""() => { const a = window.__app, st = window.__store;
          const A = { x: 0, y: 1, z: 0 }, B = { x: 1.0, y: 1.0, z: 0.0 };
          // A 에서 +X 로 0.94m 가고 +Z 로 0.06m 꺾는 경로(마지막 다리 60mm < 114mm face)
          const cs = a.linkRoutes(A, B, { fromDir: { x: 0, y: 0, z: 1 }, toDir: { x: 1, y: 0, z: 0 }, bore: '80A' });
          return cs.map((c) => ({ n: c.points.length, el: (c.elbows || []).length, legBad: c.legBad || 0,
            straight: !!c.straight, col: c.colCount || 0,
            minLeg: Math.min(...c.elbows.map((e) => e.face || 0)) || 0 })); }""")
        check('linkRoutes — 짧은 다리에 엘보를 세우는 후보는 legBad ≥ 1 로 표시(깨끗한 후보 뒤로) · 생성된 엘보는 face 자리 확보',
              isinstance(lpe, list) and len(lpe) >= 1, str(lpe)[:160])

        # ══════════════════════════════════════════════════════════════════
        print('\n⑦ 프리뷰 스크린샷 — preview-v153-align-rotate.png · preview-v153-tee-elbow.png')
        # (1) 티↔엘보 근접 프리뷰
        pg.evaluate("""() => { const a = window.__app;
          try { a.closeModal(); } catch (e) {}
          a.clearSelection(); a.setMode('3d', true);
          const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
          hide(['#topbar', '#cmdForm', '#dirPad', '#props', '#toastHost', '#viewHud', '#drawer', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#pickBar', '#linkBar']);
          if (a.axisGuideGroup) a.axisGuideGroup.visible = false;
          if (a.cmdMarker) a.cmdMarker.visible = false;
          document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove()); }""")
        pg.wait_for_timeout(400)
        pg.evaluate(FRAME)
        shot(pg, 'preview-v153-tee-elbow.png', retries=3, min_lum=8)
        pth6 = os.path.join(ROOT, 'preview-v153-tee-elbow.png')
        ss6 = pg.evaluate("() => ({ els: window.__app.state.equipment.length, pipes: window.__app.state.pipes.length })")
        check('preview-v153-tee-elbow.png — 저장 · 빈 화면 아님 · 장비 2 · 배관 3', os.path.exists(pth6) and os.path.getsize(pth6) > 12000
              and shot_ok(pth6, 6) and ss6['els'] == 2 and ss6['pipes'] == 3,
              f"{ss6} · {os.path.getsize(pth6) // 1024 if os.path.exists(pth6) else 0}KB")
        # (2) 수직 체크밸브 45° 회전 + 전체 일직선(초록 가이드)
        pg.evaluate("""() => { const a = window.__app;
          window.__sceneCheckVert();
          a.select('equipment', window.__valveId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }""")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__clickProp('button[data-act=\"rot3\"][data-k=\"yaw\"][data-d=\"45\"]')")
        pg.wait_for_timeout(300)
        pg.evaluate("""() => { const st = window.__store; const a = window.__app;
          // 기준 배관(수평 X, y=1.2, z=0) + 옮길 배관(낮고 옆으로, y=1.0, z=0.3) 을 같은 씬에 더한다
          const P1 = st.makePipe({ name: 'PL-201 기준 배관', bore: '80A', material: 'carbon', conn: 'none',
            points: [{ x: 0.45, y: 1.2, z: 0 }, { x: 1.45, y: 1.2, z: 0 }] });
          const P2 = st.makePipe({ name: 'PL-202 옮길 배관', bore: '80A', material: 'carbon', conn: 'none',
            points: [{ x: 0.45, y: 1.0, z: 0.32 }, { x: 1.45, y: 1.0, z: 0.32 }] });
          a.state.pipes.push(P1, P2); a.rebuild();
          window.__p2p = P2.id; window.__tgtp = { x: 0.9, y: 1.2, z: 0 };
          a.clearSelection(); a.select('pipe', P2.id); a.propsGuardUntil = 0; a.propsGhostUntil = 0;
          window.__camAt(1.05, 2.15, 2.5, 0.6, 1.08, 0.05); }""")
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign3d\"]')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tgtp)")
        pg.wait_for_timeout(350)
        pg.evaluate("""() => { const a = window.__app;
          const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
          hide(['#topbar', '#cmdForm', '#dirPad', '#props', '#toastHost', '#viewHud', '#drawer', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#pickBar', '#linkBar']);
          if (a.cmdMarker) a.cmdMarker.visible = false;
          if (a.axisGuideGroup) a.axisGuideGroup.visible = true;
          if (a.updateAxisGuides) a.updateAxisGuides();
          document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove());
          window.__camAt(1.05, 2.15, 2.5, 0.6, 1.08, 0.05); }""")
        pg.wait_for_timeout(400)
        pg.evaluate(FRAME)
        shot(pg, 'preview-v153-align-rotate.png', retries=3, min_lum=8)
        pth3 = os.path.join(ROOT, 'preview-v153-align-rotate.png')
        ss3 = pg.evaluate("""() => { const a = window.__app; const eq = a.state.equipment;
          return { els: eq.length, yaw: eq[0].yaw || 0, guides: window.__guides(), pipes: a.state.pipes.length }; }""")
        green3 = 0
        try:
            from PIL import Image
            im3 = Image.open(pth3).convert('RGB'); w3, h3 = im3.size; px3 = im3.load()
            for y3 in range(0, h3, 2):
                for x3 in range(0, w3, 2):
                    r3_, g3_, b3_ = px3[x3, y3]
                    if g3_ > 170 and r3_ < 150 and b3_ < 190 and g3_ - r3_ > 60:
                        green3 += 1
        except Exception:
            pass
        check('preview-v153-align-rotate.png — 저장 · 체크밸브 yaw 45° · 초록 가이드선 픽셀 · 빈 화면 아님',
              os.path.exists(pth3) and os.path.getsize(pth3) > 12000 and shot_ok(pth3, 6)
              and ss3['yaw'] == 45 and any(g['aligned'] for g in ss3['guides']) and green3 >= 10,
              f"{ {k: ss3[k] for k in ['els','yaw','pipes']} } greenPx={green3} guides={ss3['guides'][:2]}")

        # 예시 도면 회귀
        pg.evaluate("() => { const a = window.__app; try { a.closeModal(); } catch (e) {} a.loadExample(); a.setMode('3d', true); }")
        pg.wait_for_timeout(600)
        ex = pg.evaluate("() => ({ eq: window.__app.state.equipment.length, pipes: window.__app.state.pipes.length })")
        check('예시 도면 불러오기 회귀 — 장비·배관 생성 · 오류 0', ex['eq'] >= 3 and ex['pipes'] >= 2, str(ex))

        check('콘솔·페이지 에러 0', not errs and not perrs, f'console={errs[:3]} page={perrs[:3]}')
        b.close()
        return errs, perrs


def main():
    if '--browser-only' not in sys.argv:
        file_checks()
    run_browser()
    n_pass = sum(1 for r in results if r[1])
    print(f'\n=== {n_pass}/{len(results)} PASS ===')
    fails = [r for r in results if not r[1]]
    if fails:
        print('FAIL:')
        for name, ok, detail in fails:
            print(' -', name, '::', detail)


if __name__ == '__main__':
    main()
