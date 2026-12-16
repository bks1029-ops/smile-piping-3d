#!/usr/bin/env python3
"""이지배관 v123(v1.0.34) 검증 — 🔗 자동 잇기 장애물 우회 + 배관 색상 이어받기.

사용자 제보(2026-12-16):
  ① 80A 배관 끝과 다른 배관 끝을 자동 잇기(🔗)했을 때 중간에 지나가는 굵은 메인 배관을
     그대로 관통해 뚫고 지나갔다 → 기존 배관(원통 반지름+여유)·장비(AABB+여유)와의
     선분 충돌을 검사해 충돌 0인 직교 U자 우회 후보를 골라야 한다.
  ② 파란색 배관(color 지정)에서 자동 잇기를 하면 새로 이어진 배관이 기본 회색으로 생겼다
     → 출발쪽 배관의 color(없으면 도착쪽)를 새 배관·엘보에 그대로 이어받는다.
     일반 이어 그리기(execOps)도 색을 이어받는다.

로컬:
  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v123.py
"""
import functools
import http.server
import json
import math
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8899
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v123'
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
  a.__store = await import('./js/store.js?v=123');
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
  // 선분 ↔ 선분 거리 (검증용)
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
  return true;
}
"""

CLEAR_LINK = r"""
() => {
  const a = window.__app;
  a.routeCollision = a.__origRC || a.routeCollision;
  a.cancelLinkRoute();
  a.__clear();
  return true;
}
"""

# ── 씬 ①: 80A 출발(파랑) → 80A 도착(기본색), 가운데 200A 메인 배관이 Z축으로 가로지름 ──
SCENE_CROSS = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  const main = S.makePipe({ name: 'MAIN-200A', bore: '200A', material: 'carbon', points: [{ x: 1.75, y: 0.6, z: -1.6 }, { x: 1.75, y: 0.6, z: 1.6 }] });
  const src = S.makePipe({ name: 'SRC-80A', bore: '80A', material: 'carbon', color: '#1f5fd0', points: [{ x: 0.4, y: 0.6, z: 0 }, { x: 1.0, y: 0.6, z: 0 }] });
  const dst = S.makePipe({ name: 'DST-80A', bore: '80A', material: 'carbon', points: [{ x: 2.5, y: 0.6, z: 0 }, { x: 3.1, y: 0.6, z: 0 }] });
  a.state.pipes.push(main, src, dst);
  a.rebuild();
  a.setCmdBore('80A');
  a.setCmdCursor({ x: 1.0, y: 0.6, z: 0 }, true);
  a.__look(2.6, 2.0, 3.4, 1.5, 0.65, 0.0);
  a.setLinkMode(true);
  return { A: { x: 1.0, y: 0.6, z: 0 }, B: { x: 2.5, y: 0.6, z: 0 }, mainId: main.id, srcId: src.id, dstId: dst.id };
}
"""

# ── 씬 ②: 색 — 도착쪽만 파랑 / 둘 다 색이 다를 때 출발 우선 ──
SCENE_COLOR_DST = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  const src = S.makePipe({ name: 'SRC', bore: '80A', points: [{ x: 0.4, y: 0.6, z: 0 }, { x: 1.0, y: 0.6, z: 0 }] });
  const dst = S.makePipe({ name: 'DST', bore: '80A', color: '#e74c3c', points: [{ x: 2.2, y: 0.6, z: 0 }, { x: 2.8, y: 0.6, z: 0 }] });
  a.state.pipes.push(src, dst);
  a.rebuild();
  a.setCmdBore('80A');
  a.setCmdCursor({ x: 1.0, y: 0.6, z: 0 }, true);
  a.__look(2.2, 1.8, 3.0, 1.4, 0.6, 0.0);
  a.setLinkMode(true);
  return { A: { x: 1.0, y: 0.6, z: 0 }, B: { x: 2.2, y: 0.6, z: 0 } };
}
"""

SCENE_COLOR_BOTH = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  const src = S.makePipe({ name: 'SRC', bore: '80A', color: '#1f5fd0', points: [{ x: 0.4, y: 0.6, z: 0 }, { x: 1.0, y: 0.6, z: 0 }] });
  const dst = S.makePipe({ name: 'DST', bore: '80A', color: '#d8b02a', points: [{ x: 2.2, y: 0.6, z: 0 }, { x: 2.8, y: 0.6, z: 0 }] });
  a.state.pipes.push(src, dst);
  a.rebuild();
  a.setCmdBore('80A');
  a.setCmdCursor({ x: 1.0, y: 0.6, z: 0 }, true);
  a.__look(2.2, 1.8, 3.0, 1.4, 0.6, 0.0);
  a.setLinkMode(true);
  return { A: { x: 1.0, y: 0.6, z: 0 }, B: { x: 2.2, y: 0.6, z: 0 } };
}
"""

# ── 씬 ③: 장비(탱크)가 가운데를 막고 있음 ──
SCENE_TANK = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  const tank = S.makeEquipment('tank', { name: 'TK-1', x: 1.75, y: 0, z: 0, w: 0.8, h: 1.0, d: 0.8 });
  const src = S.makePipe({ name: 'SRC', bore: '80A', points: [{ x: 0.05, y: 0.55, z: 0 }, { x: 0.75, y: 0.55, z: 0 }] });
  const dst = S.makePipe({ name: 'DST', bore: '80A', points: [{ x: 2.75, y: 0.55, z: 0 }, { x: 3.35, y: 0.55, z: 0 }] });
  a.state.equipment.push(tank);
  a.state.pipes.push(src, dst);
  a.rebuild();
  a.setCmdBore('80A');
  a.setCmdCursor({ x: 0.75, y: 0.55, z: 0 }, true);
  a.__look(2.6, 2.8, 4.0, 1.6, 0.6, 0.0);
  a.setLinkMode(true);
  return { A: { x: 0.75, y: 0.55, z: 0 }, B: { x: 2.75, y: 0.55, z: 0 }, tankId: tank.id };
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

ROUTE_INFO = r"""
() => {
  const a = window.__app;
  const st = a.linkRoute;
  if (!st) return { err: 'no route', toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' };
  const r = st.cands[st.index];
  const pts = r.points;
  let maxY = -1e9, minY = 1e9, maxZ = -1e9, minZ = 1e9;
  pts.forEach((p) => { maxY = Math.max(maxY, p.y); minY = Math.min(minY, p.y); maxZ = Math.max(maxZ, p.z); minZ = Math.min(minZ, p.z); });
  const unit = (p, q) => { const l = Math.hypot(q.x - p.x, q.y - p.y, q.z - p.z) || 1; return { x: (q.x - p.x) / l, y: (q.y - p.y) / l, z: (q.z - p.z) / l }; };
  let corners = 0, diags = 0;
  for (let i = 1; i < pts.length - 1; i += 1) {
    const u = unit(pts[i - 1], pts[i]), w = unit(pts[i], pts[i + 1]);
    const d = u.x * w.x + u.y * w.y + u.z * w.z;
    if (d < 0.999) corners += 1;
    if (d < -0.9) diags += 1;
  }
  let axisBreaks = 0;
  for (let i = 1; i < pts.length; i += 1) {
    const d = [Math.abs(pts[i].x - pts[i - 1].x), Math.abs(pts[i].y - pts[i - 1].y), Math.abs(pts[i].z - pts[i - 1].z)];
    if (d.filter((v) => v > 0.002).length > 1) axisBreaks += 1;
  }
  return {
    points: pts.map((p) => [+p.x.toFixed(4), +p.y.toFixed(4), +p.z.toFixed(4)]),
    n: pts.length, corners, diags, axisBreaks,
    elbows: (r.elbows || []).length,
    elbowBends: (r.elbows || []).map((e) => Math.round(e.bend)),
    len: +r.len.toFixed(3), score: +(r.score || 0).toFixed(2),
    colCount: r.colCount || 0, colOverlap: +(r.colOverlap || 0).toFixed(3),
    maxY: +maxY.toFixed(4), minY: +minY.toFixed(4), maxZ: +maxZ.toFixed(4), minZ: +minZ.toFixed(4),
    color: st.color || null,
    nCands: st.cands.length,
    cands: st.cands.map((c, i) => ({ i, len: +c.len.toFixed(3), col: c.colCount || 0, ov: +(c.colOverlap || 0).toFixed(3),
      score: +(c.score || 0).toFixed(2), n: c.points.length,
      maxY: +Math.max(...c.points.map((p) => p.y)).toFixed(3), minZ: +Math.min(...c.points.map((p) => p.z)).toFixed(3) })),
    info: (document.querySelector('#linkBarInfo') || {}).textContent || '',
    barShown: !(document.querySelector('#linkBar') || {}).hidden,
    toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
  };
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
  const main = a.state.pipes.find((p) => p.id === ids.mainId);
  let minGap = 1e9;
  if (main) {
    newPipes.forEach((p) => {
      for (let i = 1; i < p.points.length; i += 1) {
        for (let j = 1; j < main.points.length; j += 1) {
          const d = a.__segDist(p.points[i - 1], p.points[i], main.points[j - 1], main.points[j]);
          if (d < minGap) minGap = d;
        }
      }
    });
  }
  // 탱크 메시 상자와의 최소 거리
  let tankGap = 1e9;
  if (ids.tankId) {
    const obj = a.findObject({ kind: 'equipment', id: ids.tankId });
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
    const pbd = (p) => {
      const dx = p.x < b3.min.x ? b3.min.x - p.x : (p.x > b3.max.x ? p.x - b3.max.x : 0);
      const dy = p.y < b3.min.y ? b3.min.y - p.y : (p.y > b3.max.y ? p.y - b3.max.y : 0);
      const dz = p.z < b3.min.z ? b3.min.z - p.z : (p.z > b3.max.z ? p.z - b3.max.z : 0);
      return Math.sqrt(dx * dx + dy * dy + dz * dz);
    };
    newPipes.forEach((p) => {
      for (let i = 1; i < p.points.length; i += 1) {
        for (let k = 0; k <= 40; k += 1) {
          const u = k / 40;
          const q = { x: p.points[i - 1].x + (p.points[i].x - p.points[i - 1].x) * u,
                      y: p.points[i - 1].y + (p.points[i].y - p.points[i - 1].y) * u,
                      z: p.points[i - 1].z + (p.points[i].z - p.points[i - 1].z) * u };
          tankGap = Math.min(tankGap, pbd(q));
        }
      }
    });
  }
  return {
    nPipes: newPipes.length,
    pipeColors: newPipes.map((p) => p.color || null),
    pipePoints: newPipes.map((p) => p.points),
    nElbows: newEq.length,
    elbowColors: newEq.map((e) => e.color || null),
    elbowTypes: newEq.map((e) => e.type),
    minGap: minGap === 1e9 ? null : +minGap.toFixed(4),
    tankGap: tankGap === 1e9 ? null : +tankGap.toFixed(4),
    toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
    linkMode: !!a.linkMode,
  };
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
    page.goto(f'http://127.0.0.1:{PORT}/index.html?v=123', wait_until='networkidle')
    page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.dirFrame','plan');}")
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(700)
    page.evaluate(SETUP)
    return b, page, errs


def file_checks():
    ver = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json — 1.0.34 / versionCode 36 / v123',
          ver['versionName'] == '1.0.34' and ver['versionCode'] == 36 and ver['webVersion'] == 'v123', str(ver))
    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html 캐시 버스터 ?v=123 (css·main)', idx.count('?v=123') >= 2 and '?v=122' not in idx)
    jsall = ''.join(open(os.path.join(ROOT, 'js', f), encoding='utf-8').read() for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
    check('js 모듈 import 전부 ?v=123', '?v=122' not in jsall and '?v=123' in jsall)
    gradle = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts — versionCode 36 / 1.0.34', 'versionCode = 36' in gradle and 'versionName = "1.0.34"' in gradle)
    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html — v1.0.34 · 이지배관-v1.0.34.apk', 'easypipe-v1.0.34.apk' in dl and 'v1.0.33' not in dl, 'ok')
    apk = os.path.join(ROOT, ver['apk'])
    aab = os.path.join(ROOT, ver['aab'])
    check('APK 파일 있음', os.path.exists(apk), f"{ver['apk']} {os.path.getsize(apk) if os.path.exists(apk) else 0}B")
    check('AAB 파일 있음', os.path.exists(aab), f"{ver['aab']} {os.path.getsize(aab) if os.path.exists(aab) else 0}B")
    return ver


def cross_checks(page):
    print('\n# ① 교차하는 200A 메인 배관 — 자동 잇기 우회')
    s = page.evaluate(SCENE_CROSS)
    page.wait_for_timeout(350)
    page.evaluate(TAP, s['B'])
    page.wait_for_timeout(350)
    p = page.evaluate(ROUTE_INFO)
    if p.get('err'):
        check('교차 씬 — 잇기 미리보기', False, json.dumps(p, ensure_ascii=False)[:300])
        return
    print('  경로:', p['points'])
    print('  미리보기:', p['info'], '| 후보', json.dumps(p['cands'], ensure_ascii=False))
    check('미리보기 바가 뜬다', p['barShown'], p['info'])
    check('1순위 경로는 충돌 0 (관통 없음)', p['colCount'] == 0, f"col={p['colCount']} ov={p['colOverlap']}")
    check('메인 배관 위로 넘어간다 (+Y 우회)', p['maxY'] > 0.6 + 0.216 / 2, f"maxY={p['maxY']} (메인 상단 {0.6 + 0.216 / 2})")
    check('직관적 직교 경로 — 비스듬한 구간 0 · 되돌아감 0', p['axisBreaks'] == 0 and p['diags'] == 0, f"breaks={p['axisBreaks']} diags={p['diags']}")
    check('꺾임마다 엘보 (꺾임 = 엘보)', p['corners'] == p['elbows'] and p['elbows'] >= 2,
          f"{p['corners']} 꺾임 / {p['elbows']} 엘보 {p['elbowBends']}")
    check('미리보기 색 — 출발쪽 파랑을 이어받음 (#1f5fd0)', p['color'] == '#1f5fd0', str(p['color']))
    check('후보 중 충돌 없는 길이 먼저', p['cands'][0]['col'] == 0, json.dumps(p['cands'][:4], ensure_ascii=False))
    shot(page, 'v123-01-cross-preview')

    k = page.evaluate(COMMIT, s)
    page.wait_for_timeout(450)
    if k.get('err'):
        check('🔗 연결 확정', False, json.dumps(k, ensure_ascii=False)[:200])
        return
    print('  확정:', json.dumps({x: k[x] for x in ('nPipes', 'nElbows', 'elbowTypes', 'minGap', 'toast', 'pipeColors', 'elbowColors')}, ensure_ascii=False))
    check('배관·엘보 생성', k['nPipes'] >= 3 and k['nElbows'] >= 2, f"배관 {k['nPipes']} · 엘보 {k['nElbows']}")
    check('새 배관 전부 파란색 이어받음 (#1f5fd0)', all(c == '#1f5fd0' for c in k['pipeColors']), str(k['pipeColors']))
    check('새 엘보도 파란색 이어받음 (#1f5fd0)', all(c == '#1f5fd0' for c in k['elbowColors']), str(k['elbowColors']))
    # 80A OD 88.9mm · 200A OD 216.3mm — 중심선 간격이 두 반지름 합(0.1526m) 이상이어야 관통 아님
    need = 0.0889 / 2 + 0.2163 / 2
    check('생성 배관이 메인 배관을 관통하지 않는다 (중심 간격 ≥ 반지름 합)', k['minGap'] is not None and k['minGap'] >= need + 0.03,
          f"최소 간격 {k['minGap']}m vs 필요 {need:.4f}m")
    check('확정 뒤 잇기 모드 종료', not k['linkMode'])
    check('확정 토스트', '연결했습니다' in k['toast'], k['toast'])
    shot(page, 'v123-02-cross-done')


def color_checks(page):
    print('\n# ② 색 이어받기 — 도착쪽 색 · 출발 우선 · 일반 이어 그리기')
    # 도착쪽만 색이 있을 때
    s2 = page.evaluate(SCENE_COLOR_DST)
    page.wait_for_timeout(300)
    page.evaluate(TAP, s2['B'])
    page.wait_for_timeout(250)
    p2 = page.evaluate(ROUTE_INFO)
    check('도착쪽 색(빨강) — 미리보기 색', (not p2.get('err')) and p2['color'] == '#e74c3c', str(p2.get('color')))
    k2 = page.evaluate(COMMIT, {})
    page.wait_for_timeout(300)
    check('도착쪽 색(빨강) — 새 배관 color 이어받음', (not k2.get('err')) and k2['pipeColors'] and all(c == '#e74c3c' for c in k2['pipeColors']), str(k2.get('pipeColors')))
    shot(page, 'v123-03-color-target-only')

    # 둘 다 색이 다를 때 — 출발 우선
    s3 = page.evaluate(SCENE_COLOR_BOTH)
    page.wait_for_timeout(300)
    page.evaluate(TAP, s3['B'])
    page.wait_for_timeout(250)
    p3 = page.evaluate(ROUTE_INFO)
    check('둘 다 색 — 출발쪽(파랑) 우선', (not p3.get('err')) and p3['color'] == '#1f5fd0', str(p3.get('color')))
    k3 = page.evaluate(COMMIT, {})
    page.wait_for_timeout(300)
    check('둘 다 색 — 새 배관 전부 파랑', (not k3.get('err')) and k3['pipeColors'] and all(c == '#1f5fd0' for c in k3['pipeColors']), str(k3.get('pipeColors')))
    shot(page, 'v123-04-color-priority')

    # 일반 이어 그리기 (명령창 · execOps)
    nd = page.evaluate(r"""
    () => {
      const a = window.__app, S = a.__store;
      a.cancelLinkRoute(); a.__clear();
      const src = S.makePipe({ name: 'SRC', bore: '80A', color: '#1f5fd0', points: [{ x: 0.2, y: 0.6, z: 0 }, { x: 1.0, y: 0.6, z: 0 }] });
      a.state.pipes.push(src);
      a.rebuild();
      a.setCmdBore('80A');
      a.setCmdCursor({ x: 1.0, y: 0.6, z: 0 }, true);
      a.dirFrame = 'plan';
      a.runCommandLine('80a 오른쪽으로 800');
      const added = a.state.pipes.filter((p) => p.id !== src.id);
      return {
        added: added.length, colors: added.map((p) => p.color || null),
        len: added.length ? +Math.hypot(added[0].points[added[0].points.length - 1].x - added[0].points[0].x,
          added[0].points[added[0].points.length - 1].y - added[0].points[0].y,
          added[0].points[added[0].points.length - 1].z - added[0].points[0].z).toFixed(3) : 0,
      };
    }
    """)
    check('일반 이어 그리기 — 새 배관도 파랑 이어받음', nd['added'] >= 1 and all(c == '#1f5fd0' for c in nd['colors']), json.dumps(nd, ensure_ascii=False))
    shot(page, 'v123-05-normal-draw-color')

    # 색 없는 배관에선 기본(색 없음) 유지
    nd0 = page.evaluate(r"""
    () => {
      const a = window.__app, S = a.__store;
      a.cancelLinkRoute(); a.__clear();
      const src = S.makePipe({ name: 'SRC', bore: '80A', points: [{ x: 0.2, y: 0.6, z: 0 }, { x: 1.0, y: 0.6, z: 0 }] });
      a.state.pipes.push(src);
      a.rebuild();
      a.setCmdBore('80A');
      a.setCmdCursor({ x: 1.0, y: 0.6, z: 0 }, true);
      a.dirFrame = 'plan';
      a.runCommandLine('80a 오른쪽으로 800');
      const added = a.state.pipes.filter((p) => p.id !== src.id);
      return { added: added.length, colors: added.map((p) => p.color || null) };
    }
    """)
    check('색 없는 배관 이어 그리기 — 기본 재질색(색 없음) 유지', nd0['added'] >= 1 and all(c is None for c in nd0['colors']), json.dumps(nd0, ensure_ascii=False))


def tank_checks(page):
    print('\n# ③ 가운데 탱크(장비 AABB) — 자동 잇기 우회')
    s = page.evaluate(SCENE_TANK)
    page.wait_for_timeout(350)
    page.evaluate(TAP, s['B'])
    page.wait_for_timeout(350)
    p = page.evaluate(ROUTE_INFO)
    if p.get('err'):
        check('탱크 씬 — 잇기 미리보기', False, json.dumps(p, ensure_ascii=False)[:300])
        return
    print('  경로:', p['points'], '|', p['info'])
    check('탱크 씬 — 1순위 충돌 0', p['colCount'] == 0, f"col={p['colCount']}")
    went_over = p['maxY'] > 1.0 or abs(p['maxZ']) > 0.4 or abs(p['minZ']) > 0.4
    check('탱크 상자 밖으로 우회 (위 또는 옆)', went_over, f"maxY={p['maxY']} minZ={p['minZ']} maxZ={p['maxZ']}")
    shot(page, 'v123-06-tank-preview')
    k = page.evaluate(COMMIT, s)
    page.wait_for_timeout(400)
    if k.get('err'):
        check('탱크 씬 연결 확정', False, json.dumps(k, ensure_ascii=False)[:200])
        return
    need = 0.0889 / 2
    check('탱크 몸체를 파고들지 않는다 (표면과 새 배관 외경 이상 간격)', k['tankGap'] is not None and k['tankGap'] >= need - 2e-3,
          f"간격 {k['tankGap']}m vs 반지름 {need:.4f}m")
    shot(page, 'v123-07-tank-done')


def fallback_checks(page):
    print('\n# ④ 모든 후보가 걸릴 때 — 최소 겹침 경로 + 토스트 알림')
    s = page.evaluate(SCENE_CROSS)
    page.wait_for_timeout(350)
    page.evaluate(r"""
    () => {
      const a = window.__app;
      a.__origRC = a.routeCollision.bind(a);
      a.routeCollision = function (runs, bore, A, B, obstacles) {
        const res = a.__origRC(runs, bore, A, B, obstacles);
        if (res.count > 0) return res;
        return { count: 1, overlap: 0.12, hits: [{ id: 'fake', kind: 'equipment', name: '가짜 장애물',
          box: { min: { x: 1.7, y: 0.55, z: -0.1 }, max: { x: 1.8, y: 0.65, z: 0.1 } }, overlap: 0.12 }] };
      };
    }
    """)
    page.evaluate(TAP, s['B'])
    page.wait_for_timeout(350)
    p = page.evaluate(ROUTE_INFO)
    if p.get('err'):
        check('전부 충돌 씬 — 잇기 미리보기', False, json.dumps(p, ensure_ascii=False)[:300])
        page.evaluate(CLEAR_LINK)
        return
    print('  미리보기:', p['info'], '| toast:', p['toast'])
    check('모든 후보가 걸리면 충돌 수 최소 후보 선택', p['colCount'] == 1 and all(c['col'] == 1 for c in p['cands']), json.dumps(p['cands'][:4], ensure_ascii=False))
    check('미리보기 바에 겹침 경고 표시', '겹침' in p['info'], p['info'])
    check('사용자에게 토스트로 알림', '장애물' in p['toast'] and '겹침' in p['toast'], p['toast'])
    shot(page, 'v123-08-all-collide-toast')
    # 확정 토스트도 경고를 담는다
    k = page.evaluate(COMMIT, s)
    page.wait_for_timeout(300)
    check('확정 토스트에도 겹침 경고', (not k.get('err')) and '겹칩니다' in k['toast'], str(k.get('toast')))
    page.evaluate(CLEAR_LINK)


def mobile_checks(pw):
    print('\n# ⑤ 모바일 390×844')
    b, page, errs = boot(pw, 390, 844, mobile=True)
    s = page.evaluate(SCENE_CROSS)
    page.wait_for_timeout(400)
    page.evaluate(TAP, s['B'])
    page.wait_for_timeout(350)
    p = page.evaluate(ROUTE_INFO)
    if p.get('err'):
        check('모바일 — 잇기 미리보기', False, json.dumps(p, ensure_ascii=False)[:300])
    else:
        check('모바일에서도 충돌 0 우회 경로', p['colCount'] == 0 and p['maxY'] > 0.6 + 0.108, f"col={p['colCount']} maxY={p['maxY']}")
        check('모바일 — 미리보기 바 표시', p['barShown'], p['info'])
        shot(page, 'v123-09-mobile-preview')
        k = page.evaluate(COMMIT, s)
        page.wait_for_timeout(300)
        shot(page, 'v123-10-mobile-done')
        if not k.get('err'):
            check('모바일 — 새 배관 파란색', all(c == '#1f5fd0' for c in k['pipeColors']), str(k['pipeColors']))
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
        cross_checks(page)
        color_checks(page)
        tank_checks(page)
        fallback_checks(page)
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
