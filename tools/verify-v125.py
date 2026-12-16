#!/usr/bin/env python3
"""이지배관 v125(v1.0.36 · versionCode 38) 검증 — 배관·부속 도장 색감 통일.

사용자 제보(2026-12-16 밤 · 캡처 34468): 파란 배관 라인에서 **직관은 밝은 파랑**인데
엘보·티 같은 부속만 **어두운 남색**으로 갈라져 보였다("색이 왜 달라?").
원인 — 직관(buildPipe)은 색을 고르면 도장한 관 재질 `MAT(color, 0.86, 0.02)`
      (거칠게 · 금속 반사 없음)을 쓰는데, 부속은 색만 갈아 끼우고 금속성
      (metalness 0.8)을 그대로 두어 같은 파랑이 어둡게 반사됐다.

이 스크립트가 확인하는 것
  ① 파란 라인의 배관·엘보·티·레듀샤·캡·플랜지·니쁠·밸브가 **모두 같은 도장 재질**
     (roughness 0.86 / metalness 0.02 · 색 #1f5fd0)로 그려진다.
  ② 색을 고르지 않은 기본 부속은 예전 그대로 **금속**(metalness ≥ 0.7)이다.
     은색·아연도 같은 중성 밝은 회색도 금속 유지, 검정·파랑 같은 도장색만 도장 처리.
  ③ 실제 화면 픽셀에서 직관과 엘보의 밝기가 같아졌다(고치기 전 재질로 되돌린 컷과 대조).
  ④ 모바일 390×844 · 콘솔 오류 0.

로컬:
  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v125.py
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright
from PIL import Image

PORT = 8905
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v125'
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
  a.__store = await import('./js/store.js?v=125');
  a.__builders = await import('./js/builders.js?v=125');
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
    a.camera.updateMatrixWorld(true);          // __screenOf 가 같은 프레임에서 바로 뜨도록
    if (a.renderer && a.scene) a.renderer.render(a.scene, a.camera);
  };
  a.__screenOf = (p) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const v = new a.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  a.__obj = (id) => a.findObject({ kind: 'equipment', id });
  // 부속 그룹의 **몸통 재질**(= 그 부속 색과 같은 색 메시) 마감을 모은다.
  a.__finish = (id) => {
    const S = a.__store;
    const spec = a.state.equipment.find((e) => e.id === id);
    const obj = a.__obj(id);
    const want = String((spec && spec.color) || '').toLowerCase();
    const all = new Map();
    let finish = null;
    const visit = (o) => {
      if (!o) return;
      if (o.userData && o.userData.finish && !finish) finish = o.userData.finish;
      if (o.isMesh && o.material) {
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach((m) => {
          const hex = m.color ? '#' + m.color.getHexString() : '';
          const key = `${hex}|${m.roughness}|${m.metalness}`;
          if (!all.has(key)) all.set(key, { hex, r: +m.roughness.toFixed(4), m: +m.metalness.toFixed(4) });
        });
      }
      (o.children || []).forEach(visit);
    };
    visit(obj);
    const mats = [...all.values()];
    return {
      id, type: spec && spec.type, color: want, finish,
      body: mats.filter((x) => x.hex === want),
      mats,
    };
  };
  // 배관 직관 재질
  a.__pipeMat = (id) => {
    const p = a.state.pipes.find((x) => x.id === id);
    if (!p) return null;
    const obj = a.findObject({ kind: 'pipe', id });
    let out = null;
    const visit = (o) => {
      if (!o || out) return;
      if (o.isMesh && o.geometry && o.geometry.type === 'CylinderGeometry') {
        const m = o.material;
        out = { hex: '#' + m.color.getHexString(), r: +m.roughness.toFixed(4), m: +m.metalness.toFixed(4) };
      }
      (o.children || []).forEach(visit);
    };
    visit(obj);
    return out;
  };
  // 부속 로컬 좌표 → 월드 좌표 (화면 픽셀 비교용)
  a.__worldOf = (id, local) => {
    const obj = a.__obj(id);
    obj.updateWorldMatrix(true, false);        // rebuild 직후 — 행렬이 아직 안 풀렸을 수 있다
    const v = new a.__three.Vector3(local[0], local[1], local[2]).applyMatrix4(obj.matrixWorld);
    return { x: v.x, y: v.y, z: v.z };
  };
  // 고치기 전 재질(금속성 0.8 / 거칠기 0.4)로 되돌린 '전' 컷 재현 —
  //  몸통과 같은 색 메시에만 옛 재질을 입힌다(형상·조명은 그대로).
  a.__revertOld = (id) => {
    const spec = a.state.equipment.find((e) => e.id === id);
    const want = String((spec && spec.color) || '').toLowerCase();
    let n = 0;
    const visit = (o) => {
      if (!o) return;
      if (o.isMesh && o.material) {
        const m = o.material;
        if (m.color && ('#' + m.color.getHexString()) === want) {
          o.material = new a.__three.MeshStandardMaterial({ color: m.color.clone(), roughness: 0.4, metalness: 0.8 });
          n += 1;
        }
      }
      (o.children || []).forEach(visit);
    };
    visit(a.__obj(id));
    return n;
  };
  return true;
}
"""


# ── 씬 A: 파란 라인 한 줄 — 직관 + 엘보·티·밸브·레듀샤·플랜지·캡·니쁠 전부 같은 파랑 ──
SCENE_BLUE = r"""
() => {
  const a = window.__app, S = a.__store;
  a.__clear();
  const BLUE = '#1f5fd0';
  const H = 0.6;
  const eq = a.state.equipment, pp = a.state.pipes;
  const ed = S.elbowDims('elbow', '80A');
  const face = ed.R + ed.Ls;                       // 엘보 중심 → 접합면
  // ① 왼쪽 끝 수직관 → 90° 엘보 → 직관
  const el = S.makeEquipment('elbow', { name: 'EL-1', x: -face, y: H, z: 0, bore: '80A',
    inDir: [0, -1, 0], outDir: [1, 0, 0], color: BLUE });
  const up = S.makePipe({ name: 'UP-80A', bore: '80A', material: 'carbon', color: BLUE,
    points: [{ x: -face, y: H - face, z: 0 }, { x: -face, y: 0.0, z: 0 }] });
  const pa = S.makePipe({ name: 'A-80A', bore: '80A', material: 'carbon', color: BLUE,
    points: [{ x: 0, y: H, z: 0 }, { x: 1.0, y: H, z: 0 }] });
  // ② 티 (분기 위로) → 직관
  const td = S.teeDims('80A', '80A');
  const tee = S.makeEquipment('tee', { name: 'TE-1', x: 1.0 + td.L / 2, y: H, z: 0,
    bore: '80A', bore1: '80A', bore2: '80A', color: BLUE });
  let x = 1.0 + td.L;
  const pb = S.makePipe({ name: 'B-80A', bore: '80A', material: 'carbon', color: BLUE,
    points: [{ x, y: H, z: 0 }, { x: x + 0.9, y: H, z: 0 }] });
  x += 0.9;
  // ③ 게이트밸브 → 레듀샤(80A→50A) → 직관 → 플랜지 → 캡
  const valve = S.makeEquipment('valve', { name: 'GV-1', x: x + 0.132, y: H, z: 0, bore: '80A', color: BLUE });
  x = valve.x + valve.w / 2;
  const rd = S.reducerDims('80A', '50A');
  const red = S.makeEquipment('reducer', { name: 'RD-1', x: x + rd.H / 2, y: H, z: 0,
    bore: '80A', bore1: '80A', bore2: '50A', color: BLUE });
  x += rd.H;
  const pc = S.makePipe({ name: 'C-50A', bore: '50A', material: 'carbon', color: BLUE,
    points: [{ x, y: H, z: 0 }, { x: x + 0.5, y: H, z: 0 }] });
  x += 0.5;
  const fl = S.makeEquipment('flange', { name: 'FL-1', x: x + S.flangeTh('50A') / 2, y: H, z: 0, bore: '50A', color: BLUE });
  x += S.flangeTh('50A');
  const cap = S.makeEquipment('cap', { name: 'CP-1', x: x + S.capDims('50A').E / 2, y: H, z: 0, bore: '50A', color: BLUE });
  // ④ 티 분기 위로 니쁠
  const nip = S.makeEquipment('nipple', { name: 'NI-1', x: tee.x, y: H + td.M + 0.05, z: 0,
    bore: '80A', axis: 'y', color: BLUE });
  pp.push(up, pa, pb, pc);
  eq.push(el, tee, valve, red, fl, cap, nip);
  a.rebuild();
  a.__look(-0.2, 1.4, 3.4, 1.35, 0.85, 0);
  return {
    blue: BLUE,
    pipeIds: pp.map((p) => p.id),
    equipIds: eq.map((e) => e.id),
    face, teeLen: td.L, teeM: td.M,
  };
}
"""

# ── 씬 B: 색을 고르지 않은 기본 부속 + 중성 은색 + 검정 ──────────────────────
SCENE_NEUTRAL = r"""
() => {
  const a = window.__app, S = a.__store;
  a.__clear();
  const H = 0.6;
  const plain = [
    S.makeEquipment('elbow', { name: 'EL-plain', x: 0, y: H, z: 0, bore: '80A', inDir: [0, -1, 0], outDir: [1, 0, 0] }),
    S.makeEquipment('tee', { name: 'TE-plain', x: 0.6, y: H, z: 0, bore: '80A', bore1: '80A', bore2: '80A' }),
    S.makeEquipment('reducer', { name: 'RD-plain', x: 1.2, y: H, z: 0, bore: '80A', bore1: '80A', bore2: '50A' }),
    S.makeEquipment('flange', { name: 'FL-plain', x: 1.8, y: H, z: 0, bore: '80A' }),
    S.makeEquipment('valve', { name: 'GV-plain', x: 2.4, y: H, z: 0, bore: '80A' }),
  ];
  // 은색(#c8ced4 — 사진에서 읽은 '은색'·아연도)은 금속 그대로
  const silver = S.makeEquipment('elbow', { name: 'EL-silver', x: 3.0, y: H, z: 0, bore: '80A',
    inDir: [0, -1, 0], outDir: [1, 0, 0], color: '#c8ced4' });
  // 검정 도장은 도장 처리
  const black = S.makeEquipment('elbow', { name: 'EL-black', x: 3.6, y: H, z: 0, bore: '80A',
    inDir: [0, -1, 0], outDir: [1, 0, 0], color: '#3a3f44' });
  a.state.equipment.push(...plain, silver, black);
  a.rebuild();
  a.__look(1.8, 1.6, 3.4, 1.8, 0.85, 0);
  return {
    plainIds: plain.map((e) => e.id),
    silverId: silver.id, silverColor: silver.color,
    blackId: black.id, blackColor: black.color,
    // store 기본색(무도장 판정 기준) — 기계 회색·은색·검정·파랑
    defaults: (a.__builders.isPaintedFitting({ type: 'elbow', color: '#c9d0d6' }) === false)
      && (a.__builders.isPaintedFitting({ type: 'elbow', color: '#1f5fd0' }) === true)
      && (a.__builders.isPaintedFitting({ type: 'elbow', color: '#c8ced4' }) === false)
      && (a.__builders.isPaintedFitting({ type: 'elbow', color: '#3a3f44' }) === true)
      && (a.__builders.isPaintedFitting({ type: 'bfly', color: '#1f5fd0' }) === true)
      && (a.__builders.isPaintedFitting({ type: 'valve', color: '#cfd4d8' }) === false)
      && (a.__builders.isPaintedFitting({ type: 'yvalve', color: '#c0392b' }) === true),
  };
}
"""

# ── 씬 C: 직관·엘보를 나란히 크게 — 화면 픽셀로 색감 비교 ────────────────────
SCENE_PIXEL = r"""
() => {
  const a = window.__app, S = a.__store;
  a.__clear();
  const BLUE = '#1f5fd0';
  const H = 0.62;
  const ed = S.elbowDims('elbow', '80A');
  const face = ed.R + ed.Ls;
  const p = S.makePipe({ name: 'PIX-80A', bore: '80A', material: 'carbon', color: BLUE,
    points: [{ x: -0.62, y: H, z: 0 }, { x: 0.0, y: H, z: 0 }] });
  const el = S.makeEquipment('elbow', { name: 'PIX-EL', x: 0.30, y: H, z: 0, bore: '80A',
    inDir: [-1, 0, 0], outDir: [0, 1, 0], color: BLUE });
  a.state.pipes.push(p); a.state.equipment.push(el);
  a.rebuild();
  // 직관 표면 2점(중심선 위)과 엘보 곡관 3점(곡관 20°·45°·70° 지점의 중심선) —
  // 화면 좌표만 쓰므로 관 중심선의 x·y 로 충분하다(카메라는 +Z 를 본다).
  const pipePts = [{ x: -0.31, y: H, z: 0 }, { x: -0.12, y: H, z: 0 }];
  const ringAt = (deg) => {
    const f = deg * Math.PI / 180;
    return [ed.R + ed.R * Math.cos(f), ed.R + ed.R * Math.sin(f), 0];   // 엘보 로컬 곡관 중심 (R,R)
  };
  const elbowLocals = [ringAt(200), ringAt(225), ringAt(250)];
  const elbowPts = elbowLocals.map((l) => a.__worldOf(el.id, l));
  const all = pipePts.concat(elbowPts);
  const cx = all.reduce((t, q) => t + q.x, 0) / all.length;
  const cy = all.reduce((t, q) => t + q.y, 0) / all.length;
  const d = 0.66;                 // 두 부품(0.6m 간격)이 화면에 다 들어오는 거리
  a.__look(cx, cy, d, cx, cy, 0);
  return {
    pipeId: p.id, elbowId: el.id, elbowLocals,
    pipeR: ed.r, R: ed.R,
    pipeScreen: pipePts.map((q) => a.__screenOf(q)),
    elbowScreen: elbowPts.map((q) => a.__screenOf(q)),
    viewport: { w: a.renderer.domElement.clientWidth, h: a.renderer.domElement.clientHeight },
  };
}
"""

# ── 씬 D: 사용자 캡처 재현 — 파란 라인 + 검은 배관 + 은색 밸브 ────────────────
SCENE_USER = r"""
() => {
  const a = window.__app, S = a.__store;
  a.__clear();
  const BLUE = '#1f5fd0';
  const eq = a.state.equipment, pp = a.state.pipes;
  // 검은(기본) 배관 두 줄
  pp.push(S.makePipe({ name: 'DARK-1', bore: '100A', material: 'carbon',
    points: [{ x: -1.4, y: 0.5, z: -0.5 }, { x: 2.2, y: 0.5, z: -0.5 }] }));
  pp.push(S.makePipe({ name: 'DARK-2', bore: '80A', material: 'carbon',
    points: [{ x: -1.4, y: 0.5, z: -0.8 }, { x: 2.2, y: 0.5, z: -0.8 }] }));
  // 파란 라인: 직관 → 엘보 → 수직 → 엘보 → 직관 → 티(분기 위) → 밸브 → 레듀샤 → 캡
  const H = 0.85;
  const ed = S.elbowDims('elbow', '80A');
  const face = ed.R + ed.Ls;
  const e1 = S.makeEquipment('elbow', { name: 'EL-A', x: -1.1, y: H, z: 0, bore: '80A',
    inDir: [0, -1, 0], outDir: [1, 0, 0], color: BLUE });
  pp.push(S.makePipe({ name: 'BL-1', bore: '80A', material: 'carbon', color: BLUE,
    points: [{ x: -1.1, y: H - face, z: 0 }, { x: -1.1, y: 0.35, z: 0 }] }));
  pp.push(S.makePipe({ name: 'BL-2', bore: '80A', material: 'carbon', color: BLUE,
    points: [{ x: -1.1 + face, y: H, z: 0 }, { x: 0.2, y: H, z: 0 }] }));
  const td = S.teeDims('80A', '80A');
  const tee = S.makeEquipment('tee', { name: 'TE-A', x: 0.2 + td.L / 2, y: H, z: 0,
    bore: '80A', bore1: '80A', bore2: '80A', color: BLUE });
  let x = 0.2 + td.L;
  pp.push(S.makePipe({ name: 'BL-3', bore: '80A', material: 'carbon', color: BLUE,
    points: [{ x, y: H, z: 0 }, { x: x + 0.55, y: H, z: 0 }] }));
  x += 0.55;
  const gv = S.makeEquipment('valve', { name: 'GV-A', x: x + 0.132, y: H, z: 0, bore: '80A', color: BLUE });
  x = gv.x + gv.w / 2;
  const rd = S.reducerDims('80A', '50A');
  const red = S.makeEquipment('reducer', { name: 'RD-A', x: x + rd.H / 2, y: H, z: 0,
    bore: '80A', bore1: '80A', bore2: '50A', color: BLUE });
  x += rd.H;
  pp.push(S.makePipe({ name: 'BL-4', bore: '50A', material: 'carbon', color: BLUE,
    points: [{ x, y: H, z: 0 }, { x: x + 0.45, y: H, z: 0 }] }));
  x += 0.45;
  const bp = S.makeEquipment('bfly', { name: 'BF-A', x: x + 0.09, y: H, z: 0, bore: '50A', color: BLUE });
  x = bp.x + bp.w / 2;
  const e2 = S.makeEquipment('elbow', { name: 'EL-B', x: x + face, y: H, z: 0, bore: '50A',
    inDir: [-1, 0, 0], outDir: [0, 1, 0], color: BLUE });
  pp.push(S.makePipe({ name: 'BL-5', bore: '50A', material: 'carbon', color: BLUE,
    points: [{ x: x + face, y: H + face, z: 0 }, { x: x + face, y: 1.7, z: 0 }] }));
  // 티 분기 위로 파란 니쁠 + 은색 게이트밸브(무도장)
  const nip = S.makeEquipment('nipple', { name: 'NI-A', x: tee.x, y: H + td.M + 0.05, z: 0,
    bore: '80A', axis: 'y', color: BLUE });
  const silverV = S.makeEquipment('valve', { name: 'GV-S', x: tee.x, y: H + td.M + 0.30, z: 0,
    bore: '80A', axis: 'y' });
  eq.push(e1, tee, gv, red, bp, e2, nip, silverV);
  a.rebuild();
  a.__look(0.6, 1.5, 3.1, 0.5, 1.0, -0.2);
  return {
    blue: BLUE,
    pipeIds: pp.map((p) => p.id), equipIds: [e1.id, tee.id, gv.id, red.id, bp.id, e2.id, nip.id],
    silverId: silverV.id,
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


def patch_mean(path, pt, k=7):
    """스크린샷에서 pt 주변 k×k 픽셀 평균색."""
    im = Image.open(path).convert('RGB')
    cx, cy = int(round(pt['x'])), int(round(pt['y']))
    px = im.load()
    vals = []
    for yy in range(cy - k // 2, cy + k // 2 + 1):
        for xx in range(cx - k // 2, cx + k // 2 + 1):
            if 0 <= xx < im.width and 0 <= yy < im.height:
                vals.append(px[xx, yy])
    if not vals:
        return None
    n = len(vals)
    return tuple(sum(v[i] for v in vals) / n for i in range(3))


def lum(rgb):
    return (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255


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
    page.goto(f'http://127.0.0.1:{PORT}/index.html?v=125', wait_until='networkidle')
    page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.dirFrame','plan');}")
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(700)
    page.evaluate(SETUP)
    return b, page, errs


def file_checks():
    ver = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json — 1.0.36 / versionCode 38 / v125',
          ver['versionName'] == '1.0.36' and ver['versionCode'] == 38 and ver['webVersion'] == 'v125', str(ver))
    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html 캐시 버스터 ?v=125', idx.count('?v=125') >= 2 and '?v=124' not in idx)
    jsall = ''.join(open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()
                    for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
    check('js 모듈 import 전부 ?v=125', '?v=124' not in jsall and '?v=125' in jsall)
    gradle = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts — versionCode 38 / 1.0.36', 'versionCode = 38' in gradle and 'versionName = "1.0.36"' in gradle)
    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html — easypipe-v1.0.36.apk · v1.0.35 없음', 'easypipe-v1.0.36.apk' in dl and 'v1.0.35' not in dl)
    apk = os.path.join(ROOT, ver['apk'])
    aab = os.path.join(ROOT, ver['aab'])
    check('APK 파일 있음', os.path.exists(apk), f"{ver['apk']} {os.path.getsize(apk) if os.path.exists(apk) else 0}B")
    check('AAB 파일 있음', os.path.exists(aab), f"{ver['aab']} {os.path.getsize(aab) if os.path.exists(aab) else 0}B")


def blue_line_checks(page):
    print('\n# ① 파란 라인 — 직관과 부속이 같은 도장 재질(0.86 / 0.02)')
    s = page.evaluate(SCENE_BLUE)
    page.wait_for_timeout(450)
    shot(page, 'v125-01-blue-line')
    pm = page.evaluate("(id) => window.__app.__pipeMat(id)", s['pipeIds'][0])
    print('  배관 재질:', pm)
    check('배관 직관 — 도장 재질 0.86 / 0.02', pm and abs(pm['r'] - 0.86) < 1e-6 and abs(pm['m'] - 0.02) < 1e-6, str(pm))
    fins = page.evaluate("(ids) => ids.map((id) => window.__app.__finish(id))", s['equipIds'])
    names = {f['type']: f for f in fins}
    for t, label in [('elbow', '엘보'), ('tee', '티'), ('valve', '게이트밸브'), ('reducer', '레듀샤'),
                     ('flange', '플랜지'), ('cap', '캡'), ('nipple', '니쁠')]:
        f = names.get(t)
        if not f:
            check(f'{label} — 씬에 있음', False, t)
            continue
        body = f['body']
        ok = bool(body) and all(abs(b['r'] - 0.86) < 1e-6 and abs(b['m'] - 0.02) < 1e-6 for b in body) \
            and all(b['hex'] == s['blue'] for b in body)
        check(f'{label} 몸통 — 배관과 같은 도장 재질·같은 파랑', ok, json.dumps(body, ensure_ascii=False))
        check(f'{label} finish.painted = true', bool(f['finish'] and f['finish'].get('painted')), json.dumps(f['finish'], ensure_ascii=False))
    # 보조 재질(비드·나사산·칼라)도 금속 반사가 남지 않아야 한다
    aux_bad = []
    for f in fins:
        for m in f['mats']:
            if m['hex'] == s['blue']:
                continue
            # 용접 경계선(#3b4249)·속판 같은 의도된 어두운 부품은 제외
            if m['hex'] in ('#3b4249', '#1a2026', '#1f252b', '#20252b', '#2c3238', '#aab2ba', '#9aa3ab', '#8b949c'):
                continue
            if m['m'] > 0.1:
                aux_bad.append({'type': f['type'], **m})
    check('부속의 색조 보조 재질(비드·나사산 등)도 금속성 0.1 이하', not aux_bad, json.dumps(aux_bad[:4], ensure_ascii=False))


def neutral_checks(page):
    print('\n# ② 색을 고르지 않은 부속은 금속 그대로 · 중성 은색도 금속')
    s = page.evaluate(SCENE_NEUTRAL)
    page.wait_for_timeout(350)
    shot(page, 'v125-02-neutral')
    fins = page.evaluate("(ids) => ids.map((id) => window.__app.__finish(id))", s['plainIds'])
    for f in fins:
        body = f['body']
        ok = bool(body) and all(b['m'] >= 0.7 and b['r'] <= 0.55 for b in body)
        check(f'무도장 {f["type"]} — 금속 유지 (metalness ≥ 0.7)', ok, json.dumps(body, ensure_ascii=False))
        check(f'무도장 {f["type"]} finish.painted = false', bool(f['finish']) and f['finish'].get('painted') is False,
              json.dumps(f['finish'], ensure_ascii=False))
    sv = page.evaluate("(id) => window.__app.__finish(id)", s['silverId'])
    check('은색(#c8ced4)으로 칠한 엘보 — 금속 유지', bool(sv['body']) and all(b['m'] >= 0.7 for b in sv['body']),
          json.dumps(sv['body'], ensure_ascii=False))
    bk = page.evaluate("(id) => window.__app.__finish(id)", s['blackId'])
    check('검정(#3a3f44)으로 칠한 엘보 — 도장 처리(0.86 / 0.02)',
          bool(bk['body']) and all(abs(b['r'] - 0.86) < 1e-6 and abs(b['m'] - 0.02) < 1e-6 for b in bk['body']),
          json.dumps(bk['body'], ensure_ascii=False))
    check('판정 함수 — 기본색·은색은 무도장, 파랑·검정은 도장', s['defaults'], '')


def mean_rgb(vals):
    vals = [v for v in vals if v]
    if not vals:
        return None
    return tuple(sum(v[i] for v in vals) / len(vals) for i in range(3))


def worst_channel_diff(a, b):
    return max(abs(a[i] - b[i]) for i in range(3))


def pixel_checks(page):
    print('\n# ③ 화면 픽셀 — 직관과 엘보 색감 비교 (고치기 전 재질 컷과 대조)')
    s = page.evaluate(SCENE_PIXEL)
    page.wait_for_timeout(450)
    after = shot(page, 'v125-03-pixel-after')
    mp_a = mean_rgb([patch_mean(after, q) for q in s['pipeScreen']])
    me_a = [patch_mean(after, q) for q in s['elbowScreen']]
    n = page.evaluate("(id) => window.__app.__revertOld(id)", s['elbowId'])
    page.wait_for_timeout(350)
    before = shot(page, 'v125-04-pixel-before')
    mp_b = mean_rgb([patch_mean(before, q) for q in s['pipeScreen']])
    me_b = [patch_mean(before, q) for q in s['elbowScreen']]
    print('  직관 픽셀', mp_a, '| 엘보 픽셀(3점)', me_a, '| 옛 재질 엘보(3점)', me_b, f'(되돌린 메시 {n}개)')
    if not (mp_a and all(me_a) and mp_b and all(me_b)):
        check('픽셀 표본', False, 'no sample')
        return
    da = max(worst_channel_diff(q, mp_a) for q in me_a)
    db = max(worst_channel_diff(q, mp_b) for q in me_b)
    la = min(lum(q) for q in me_a) / max(1e-6, lum(mp_a))
    check('픽셀 — 엘보 3점 모두 직관과 채널 차 40 이하 (한 가지 색감)', da <= 40, f'maxΔ={da:.1f} after={[tuple(round(v) for v in q) for q in me_a]} pipe={tuple(round(v) for v in mp_a)}')
    check('픽셀 — 엘보 가장 어두운 점도 직관 밝기의 80% 이상', la >= 0.8, f'min ratio={la:.3f}')
    check('대조 — 고치기 전 재질(0.4/0.8)에서는 같은 파랑이 채널 50 이상 벌어진다', db >= 50, f'maxΔ={db:.1f} before={[tuple(round(v) for v in q) for q in me_b]}')
    check('대조 — 고치기 전보다 직관과의 차이가 크게 줄었다', da < db * 0.6, f'after={da:.1f} before={db:.1f}')


def user_scene_checks(page):
    print('\n# ④ 사용자 캡처 장면 재현 — 파란 라인 전체 한 가지 색감')
    s = page.evaluate(SCENE_USER)
    page.wait_for_timeout(500)
    shot(page, 'v125-05-user-scene')
    fins = page.evaluate("(ids) => ids.map((id) => window.__app.__finish(id))", s['equipIds'])
    bad = [f['type'] for f in fins if not (f['finish'] and f['finish']['painted'])]
    check('파란 라인의 부속 7종 모두 도장 상태', not bad, str(bad))
    bad2 = []
    for f in fins:
        for b in f['body']:
            if b['hex'] != s['blue'] or abs(b['r'] - 0.86) > 1e-6 or abs(b['m'] - 0.02) > 1e-6:
                bad2.append({'type': f['type'], **b})
    check('파란 라인 부속 몸통 = #1f5fd0 · 0.86 / 0.02', not bad2, json.dumps(bad2[:4], ensure_ascii=False))
    sv = page.evaluate("(id) => window.__app.__finish(id)", s['silverId'])
    check('같은 장면의 은색 게이트밸브(무도장)는 금속 유지', bool(sv['body']) and all(b['m'] >= 0.7 for b in sv['body']),
          json.dumps(sv['body'], ensure_ascii=False))
    # 확대 컷 — 사용자가 본 '색이 다른' 자리
    page.evaluate("() => { const a = window.__app; a.__look(0.9, 1.15, 1.25, 0.85, 0.95, 0); }")
    page.wait_for_timeout(300)
    shot(page, 'v125-06-user-closeup')
    page.evaluate("() => { const a = window.__app; a.__look(0.7, 1.4, 2.6, 0.55, 1.0, -0.1); }")
    page.wait_for_timeout(250)
    shot(page, 'v125-07-user-iso')
    page.evaluate("() => { const a = window.__app; a.__look(0.9, 1.05, 0.15, 0.9, 1.0, -0.2); }")
    page.wait_for_timeout(250)
    shot(page, 'v125-08-user-front')


def mobile_checks(pw):
    print('\n# ⑤ 모바일 390×844 — 파란 라인 색감')
    b, page, errs = boot(pw, 390, 844, mobile=True)
    s = page.evaluate(SCENE_USER)
    page.wait_for_timeout(500)
    page.evaluate("() => { const a = window.__app; a.__look(1.1, 1.7, 3.4, 0.35, 1.0, -0.2); }")
    page.wait_for_timeout(300)
    shot(page, 'v125-09-mobile')
    fins = page.evaluate("(ids) => ids.map((id) => window.__app.__finish(id))", s['equipIds'])
    bad = [f['type'] for f in fins if not (f['finish'] and f['finish']['painted'])]
    check('모바일 — 파란 라인 부속 모두 도장', not bad, str(bad))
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
        blue_line_checks(page)
        neutral_checks(page)
        pixel_checks(page)
        user_scene_checks(page)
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
