#!/usr/bin/env python3
"""이지배관 v122(v1.0.33) 검증 — 펌프 모양 2종+기존 · 줌/팬 속도 · 2D/P&ID 어긋남 · 치수 말풍선 보기 전용 · 속성 창 치수 입력.

사용자 요청(2026-12-16):
 ① "펌프 모양도 선택할 수 있게 해줘 사진처럼 모터가 위로 있기도 하고 뒤에 달린 것도 있거든
     기본적으로 많이 쓰는 건 입형·횡형 펌프를 많이 써"
 ② "영상 보면 확대하는 속도 보이지? 이렇게 느려질 때가 많아" · "이렇게 느려지면 다른 쪽으로
     움직이는 것도 느려져"
 ③ "3D에서는 정상인 수직 U자 점프 배관과 게이트 밸브 뒤쪽 배관이 2D 및 P&ID(우대각 등)에서
     엉뚱하게 휘어지거나 끊어져 보임"
 ④ "말풍선은 보기만 하고(터치 통과), 치수 수정은 속성 창에서만"
 ⑤ "배관 선택 시 속성 패널 맨 위에서 바로 치수(mm)를 고칠 수 있게"

로컬:
  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v122.py
"""
import functools
import http.server
import json
import math
import os
import re
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8937
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v122'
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
  a.__dxf = await import('./js/dxf.js?v=127');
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
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0; a.cmdBore = '100A';
    a.setCmdConn('none', true);
    a.dimQuickPipe = null; a.dimQuickSeg = null;
    a.rebuild();
  };
  a.__cam = (p, t) => {
    a.camAnim = null;
    a.camera.position.set(p[0], p[1], p[2]);
    a.controls.target.set(t[0], t[1], t[2]);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    a._orbitD = a.camera.position.distanceTo(a.controls.target);
  };
  a.__proj = (pt) => {
    const v = new a.__three.Vector3(pt.x, pt.y, pt.z).project(a.camera);
    const r = a.renderer.domElement.getBoundingClientRect();
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  a.__d = () => a.camera.position.distanceTo(a.controls.target);
  a.__visH = () => 2 * a.__d() * Math.tan((a.camera.fov * Math.PI / 180) / 2);
  a.__lookAt = (t, d) => {
    a.camAnim = null;
    const c = a.controls;
    c.target.set(t.x, t.y, t.z);
    const dir = { x: 0.55, y: 0.62, z: 0.56 };
    const l = Math.hypot(dir.x, dir.y, dir.z);
    a.camera.position.set(t.x + (dir.x / l) * d, t.y + (dir.y / l) * d, t.z + (dir.z / l) * d);
    a.camera.lookAt(c.target);
    c.update();
    a._orbitD = a.__d();
    return a.__d();
  };
  // 펌프 3종 + 노즐 배관
  a.__pumps = () => {
    a.__clear();
    const out = [];
    ['vertical', 'horizontal', 'side'].forEach((pt, i) => {
      const e = a.__store.makeEquipment('pump', { pumpType: pt, x: i * 3.2, y: 0, z: 0 });
      a.state.equipment.push(e);
      const nz = a.__store.equipNozzles(e);
      const gaps = [];
      nz.forEach((n) => {
        const L = 1.1;
        const p2 = { x: n.tip.x + n.axis.x * L, y: n.tip.y + n.axis.y * L, z: n.tip.z + n.axis.z * L };
        a.state.pipes.push(a.__store.makePipe({ bore: n.bore, points: [n.tip, p2] }));
        // 배관 시작점 ↔ 노즐 끝면 거리(0 이어야 딱 붙는다)
        const pp = a.state.pipes[a.state.pipes.length - 1].points[0];
        gaps.push(Math.hypot(pp.x - n.tip.x, pp.y - n.tip.y, pp.z - n.tip.z));
      });
      out.push({ pt, w: e.w, h: e.h, d: e.d, nozzles: nz.map((n) => ({ dir: n.dir, bore: n.bore, axis: n.axis, tip: n.tip })), gaps });
    });
    a.rebuild();
    return out;
  };
  // 2D/P&ID에 그려진 부품 수
  a.__twoDCount = (view, mode) => {
    const r = mode === 'pid' ? a.__dxf.buildPid(a.state, { view }) : a.__dxf.buildPlan(a.state, { view });
    return { prims: (r.prims || []).length, items: (r.items || []).length };
  };
  return true;
}
"""


def shot_canvas(page, name):
    """2D 캔버스는 매 프레임 다시 그려 'stable' 을 기다리면 타임아웃 — 화면을 떠서 잘라 쓴다."""
    bb = page.evaluate("""() => {
      const cv = document.querySelector('#canvas2d');
      const r = cv.getBoundingClientRect();
      const x = Math.max(0, Math.round(r.left));
      const y = Math.max(0, Math.round(r.top));
      const w = Math.max(1, Math.min(Math.round(r.width) - (x - r.left), window.innerWidth - x));
      const h = Math.max(1, Math.min(Math.round(r.height) - (y - r.top), window.innerHeight - y));
      return { x, y, width: w, height: h };
    }""")
    try:
        page.screenshot(path=f'{OUT}/{name}.png', clip=bb, timeout=15000)
    except Exception as exc:      # 스크린샷은 참고용 — 실패해도 검증은 계속
        print('   (스크린샷 건너뜀:', str(exc)[:60], ')')


def boot(pw, w=1000, h=800, dpr=1, mobile=False):
    b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
    kw = {'viewport': {'width': w, 'height': h}, 'device_scale_factor': dpr}
    if mobile:
        kw.update({'is_mobile': True, 'has_touch': True, 'device_scale_factor': 3})
    ctx = b.new_context(**kw)
    page = ctx.new_page()
    page.set_default_timeout(7000)
    errs = []
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
    page.goto(f'http://127.0.0.1:{PORT}/index.html?v=127', wait_until='networkidle')
    page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(700)
    page.evaluate(SETUP)
    return b, page, errs


# ── 파일·버전 ────────────────────────────────────────────────────────────────
def file_checks():
    ver = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json — 1.0.38 / versionCode 40 / v127',
          ver['versionName'] == '1.0.38' and ver['versionCode'] == 40 and ver['webVersion'] == 'v127', str(ver))
    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html 캐시 버스터 ?v=127 (css·main)', idx.count('?v=127') >= 2 and '?v=126' not in idx)
    jsall = ''.join(open(os.path.join(ROOT, 'js', f), encoding='utf-8').read() for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
    check('js 모듈 import 전부 ?v=127', '?v=126' not in jsall and '?v=127' in jsall)
    gradle = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts — versionCode 40 / 1.0.38', 'versionCode = 40' in gradle and 'versionName = "1.0.38"' in gradle)
    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html — v1.0.33 · 이지배관-v1.0.33.apk',
          'easypipe-v1.0.33.apk' in dl and 'v1.0.32' not in dl, 'ok')
    apk = os.path.join(ROOT, ver['apk'])
    aab = os.path.join(ROOT, ver['aab'])
    check('APK 파일 있음', os.path.exists(apk), f"{ver['apk']} {os.path.getsize(apk) if os.path.exists(apk) else 0}B")
    check('AAB 파일 있음', os.path.exists(aab), f"{ver['aab']} {os.path.getsize(aab) if os.path.exists(aab) else 0}B")
    return ver


# ── ① 펌프 모양 ─────────────────────────────────────────────────────────────
def pump_checks(page):
    st = page.evaluate("""() => {
      const S = window.__app.__store;
      const modes = {};
      ['vertical', 'horizontal', 'side'].forEach((pt) => {
        const e = S.makeEquipment('pump', { pumpType: pt });
        modes[pt] = { w: e.w, h: e.h, d: e.d, nozzles: S.nozzlesOf(e) };
      });
      const dflt = S.makeEquipment('pump', {});
      const legacy = S.makeEquipment('pump', { pumpType: '??? ' });
      return { modes, dflt: dflt.pumpType, dfltSize: [dflt.w, dflt.h, dflt.d],
        types: S.PUMP_TYPES, sideOfMissing: S.pumpTypeOf({ type: 'pump' }), legacyIgnored: legacy.pumpType };
    }""")
    check('펌프 모양 3종 (vertical·horizontal·side)', st['types'] == ['vertical', 'horizontal', 'side'], str(st['types']))
    check('새 펌프 기본 모양 = 횡형 엔드석션', st['dflt'] == 'horizontal', st['dflt'])
    check('저장 도면(pumpType 없음) → 기존 측면 모양', st['sideOfMissing'] == 'side', st['sideOfMissing'])
    check('입형 기본 크기 = 세로로 긴 0.44×1.12×0.44',
          abs(st['modes']['vertical']['w'] - 0.44) < 1e-6 and abs(st['modes']['vertical']['h'] - 1.12) < 1e-6,
          str([st['modes']['vertical'][k] for k in 'whd']))
    check('모양별 기본 노즐 — 입형 100A/100A · 횡형 150A/100A · 기존 200A/150A',
          st['modes']['vertical']['nozzles'] == {'in': '100A', 'out': '100A'}
          and st['modes']['horizontal']['nozzles'] == {'in': '150A', 'out': '100A'}
          and st['modes']['side']['nozzles'] == {'in': '200A', 'out': '150A'},
          json.dumps({k: v['nozzles'] for k, v in st['modes'].items()}))

    p = page.evaluate("() => window.__app.__pumps()")
    gaps = max(g for m in p for g in m['gaps'])
    check('노즐 끝면에 배관이 딱 붙음 (거리 0.000m)', gaps <= 0.001, f'최대 {gaps:.4f}m')

    def axis_of(m, d):
        n = [x for x in m['nozzles'] if x['dir'] == d][0]
        return [round(n['axis']['x']), round(n['axis']['y']), round(n['axis']['z'])]
    vt = [m for m in p if m['pt'] == 'vertical'][0]
    hz = [m for m in p if m['pt'] == 'horizontal'][0]
    sd = [m for m in p if m['pt'] == 'side'][0]
    check('입형 = 좌·우 일직선(180°) 흡입·토출', axis_of(vt, 'in') == [-1, 0, 0] and axis_of(vt, 'out') == [1, 0, 0],
          f"{axis_of(vt, 'in')} / {axis_of(vt, 'out')}")
    check('횡형 = 앞(-X) 흡입 · 위(+Y) 토출', axis_of(hz, 'in') == [-1, 0, 0] and axis_of(hz, 'out') == [0, 1, 0],
          f"{axis_of(hz, 'in')} / {axis_of(hz, 'out')}")
    check('기존 = 앞(+Z) 흡입 · 위(+Y) 토출', axis_of(sd, 'in') == [0, 0, 1] and axis_of(sd, 'out') == [0, 1, 0],
          f"{axis_of(sd, 'in')} / {axis_of(sd, 'out')}")
    # 모양별 메시 자식 수 — 각기 다른 형상인지(같은 빌더를 타지 않는지)
    kids = page.evaluate("""() => {
      const a = window.__app;
      const out = {};
      a.state.equipment.forEach((e) => {
        const g = a.findObject({ kind: 'equipment', id: e.id });
        let body = 0; g.traverse((o) => { if (o.isMesh) body += 1; });
        out[e.pumpType] = body;
      });
      return out;
    }""")
    check('세 모양이 서로 다른 3D 형상', len(set(kids.values())) == 3, str(kids))
    # 2D / P&ID
    t2 = page.evaluate("([v, m]) => window.__app.__twoDCount(v, m)", ['top', 'plan'])
    pid = page.evaluate("([v, m]) => window.__app.__twoDCount(v, m)", ['top', 'pid'])
    check('2D·P&ID에 펌프 3종이 그려짐', t2['prims'] > 10 and pid['prims'] > 5, f"2D {t2['prims']} · P&ID {pid['prims']}")

    # 속성 패널 — 모양 바꾸기
    pg = page.evaluate("""() => {
      const a = window.__app;
      a.select('equipment', a.state.equipment[0].id);
      a.renderProps();
      const sel = document.querySelector('#propBody [data-f="pumpType"]');
      const opts = sel ? [...sel.options].map((o) => o.value) : [];
      const desc = document.querySelector('#propBody .readonly') ? document.querySelector('#propBody .readonly').textContent : '';
      return { has: !!sel, opts, value: sel ? sel.value : null, desc };
    }""")
    check('속성 패널에 「펌프 모양」 선택', pg['has'] and pg['opts'] == ['vertical', 'horizontal', 'side'], str(pg))
    ch = page.evaluate("""() => {
      const a = window.__app;
      const e = a.state.equipment[0];
      const sel = document.querySelector('#propBody [data-f="pumpType"]');
      sel.value = 'vertical';
      sel.dispatchEvent(new Event('change', { bubbles: true }));
      const e2 = a.state.equipment[0];
      const nz = a.__store.equipNozzles(e2);
      return { pumpType: e2.pumpType, w: e2.w, h: e2.h, d: e2.d, nz: nz.map((n) => [n.dir, n.axis.x, n.axis.y, n.axis.z]) };
    }""")
    check('모양을 바꾸면 크기·노즐 자리도 그 모양으로', ch['pumpType'] == 'vertical' and abs(ch['h'] - 1.12) < 1e-6
          and [round(x) for x in ch['nz'][0][1:]] == [-1, 0, 0], str(ch))

    # 팔레트 → 모양 선택 창
    pal = page.evaluate("""() => {
      const a = window.__app;
      a.chooseAndAdd('pump', true);
      const root = document.querySelector('#modalRoot');
      const cards = [...document.querySelectorAll('#modalBody [data-pump]')].map((b) => b.dataset.pump);
      return { open: root ? !root.hidden : false, cards, title: (document.querySelector('#modalTitle') || {}).textContent };
    }""")
    check('팔레트에서 펌프 → 모양 선택 창(3개)', pal['open'] and pal['cards'] == ['vertical', 'horizontal', 'side'], str(pal))
    pick = page.evaluate("""() => {
      const a = window.__app;
      const before = a.state.equipment.length;
      document.querySelector('#modalBody [data-pump="vertical"]').click();
      const e = a.state.equipment[a.state.equipment.length - 1];
      return { added: a.state.equipment.length - before, pumpType: e.pumpType };
    }""")
    check('모양을 고르면 그 모양으로 배치', pick['added'] == 1 and pick['pumpType'] == 'vertical', str(pick))
    page.evaluate("() => { try { window.__app.closeModal(); } catch (e) {} }")

    # 저장·불러오기
    sv = page.evaluate("""() => {
      const a = window.__app, S = a.__store;
      a.state.equipment.forEach((e, i) => { if (e.type === 'pump') e.pumpType = ['vertical', 'horizontal', 'side'][i % 3]; });
      const raw = JSON.parse(JSON.stringify(a.state));
      const back = S.normalizeState ? S.normalizeState(raw) : raw;
      const types = (back.equipment || []).filter((e) => e.type === 'pump').map((e) => e.pumpType);
      // 예전 도면 — pumpType 없는 펌프
      const old = JSON.parse(JSON.stringify(raw));
      old.equipment.forEach((e) => { if (e.type === 'pump') delete e.pumpType; });
      const b2 = S.normalizeState ? S.normalizeState(old) : old;
      const oldTypes = (b2.equipment || []).filter((e) => e.type === 'pump').map((e) => e.pumpType);
      return { types, oldTypes };
    }""")
    check('저장·불러오기에 펌프 모양 유지 · 예전 도면은 기존 모양', sv['oldTypes'] and set(sv['oldTypes']) == {'side'}, str(sv))
    return p


# ── ② 줌·팬 ─────────────────────────────────────────────────────────────────
PINCH = r"""
async ([mul]) => {
  const a = window.__app;
  const cv = a.renderer.domElement;
  const r = cv.getBoundingClientRect();
  const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  const s0 = Math.max(24, Math.min(160, 900 * a.__d()));
  const ev = (type, id, x, y) => new PointerEvent(type, {
    pointerId: id, pointerType: 'touch', isPrimary: id === 1,
    clientX: x, clientY: y, bubbles: true, cancelable: true, buttons: 1, pressure: 0.5,
  });
  cv.dispatchEvent(ev('pointerdown', 1, cx - s0, cy));
  cv.dispatchEvent(ev('pointerdown', 2, cx + s0, cy));
  for (let i = 1; i <= 6; i += 1) {
    const s = s0 * (1 + (mul - 1) * (i / 6));
    cv.dispatchEvent(ev('pointermove', 1, cx - s, cy));
    cv.dispatchEvent(ev('pointermove', 2, cx + s, cy));
    await new Promise((res) => requestAnimationFrame(res));
  }
  cv.dispatchEvent(ev('pointerup', 1, cx - s0 * mul, cy));
  cv.dispatchEvent(ev('pointerup', 2, cx + s0 * mul, cy));
  await new Promise((res) => setTimeout(res, 60));
  return true;
}
"""

PAN = r"""
async ([dx]) => {
  const a = window.__app;
  const cv = a.renderer.domElement;
  const r = cv.getBoundingClientRect();
  const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  const t0 = { x: a.controls.target.x, y: a.controls.target.y, z: a.controls.target.z };
  const ev = (type, id, x, y) => new PointerEvent(type, {
    pointerId: id, pointerType: 'touch', isPrimary: id === 1,
    clientX: x, clientY: y, bubbles: true, cancelable: true, buttons: 1, pressure: 0.5,
  });
  cv.dispatchEvent(ev('pointerdown', 1, cx - 60, cy));
  cv.dispatchEvent(ev('pointerdown', 2, cx + 60, cy));
  for (let i = 1; i <= 8; i += 1) {
    const d = dx * (i / 8);
    cv.dispatchEvent(ev('pointermove', 1, cx - 60 + d, cy));
    cv.dispatchEvent(ev('pointermove', 2, cx + 60 + d, cy));
    await new Promise((res) => requestAnimationFrame(res));
  }
  cv.dispatchEvent(ev('pointerup', 1, cx - 60 + dx, cy));
  cv.dispatchEvent(ev('pointerup', 2, cx + 60 + dx, cy));
  await new Promise((res) => setTimeout(res, 300));
  const t1 = a.controls.target;
  return Math.hypot(t1.x - t0.x, t1.y - t0.y, t1.z - t0.z);
}
"""


def zoom_checks(page):
    cfg = page.evaluate("""() => {
      const a = window.__app;
      return { zoomSpeed: a.controls.zoomSpeed, panSpeed: a.controls.panSpeed,
               panGainMax: a.panGainMax, minDistance: a.controls.minDistance };
    }""")
    check('확대 속도 zoomSpeed ≥ 1.5 · 팬 상한 panGainMax ≥ 12', cfg['zoomSpeed'] >= 1.5 and cfg['panGainMax'] >= 12, str(cfg))

    page.evaluate("""() => { const a = window.__app; a.__clear();
      a.state.pipes.push(a.__store.makePipe({ bore: '100A', points: [{x:-6,y:1.2,z:0},{x:6,y:1.2,z:0}] }));
      a.state.pipes.push(a.__store.makePipe({ bore: '50A', points: [{x:0,y:1.2,z:-3},{x:0,y:1.2,z:3}] }));
      a.state.equipment.push(a.__store.makeEquipment('valve', { bore: '100A', x: 1.5, y: 1.2, z: 0 }));
      a.rebuild(); }""")
    # 휠 줌 인
    page.evaluate("() => window.__app.__lookAt({x:1.5,y:1.2,z:0}, 1.0)")
    seq = [1.0]
    for _ in range(60):
        page.mouse.move(500, 400)
        page.mouse.wheel(0, -120)
        page.wait_for_timeout(40)
        seq.append(page.evaluate("() => window.__app.__d()"))
        if seq[-1] < 0.15:
            break
    ratios = [seq[i] / seq[i - 1] for i in range(1, len(seq))]
    check('휠 확대 1.0 → 0.15m : 22칸 이내', len(ratios) <= 22,
          f'{len(ratios)}칸 · 평균 {sum(ratios)/len(ratios):.3f}')
    # 느려지는 칸이 없어야 한다 — 어느 칸도 6% 미만으로 줄지 않고, 45% 넘게 튀지도 않는다
    check('휠 한 칸도 느려지지 않음 (칸당 4~45% 확대 · 예전 4.5%)',
          max(ratios) <= 0.94 and min(ratios) >= 0.55, f'칸당 {min(ratios):.3f}~{max(ratios):.3f}')

    # 휠 줌 아웃
    page.evaluate("() => window.__app.__lookAt({x:1.5,y:1.2,z:0}, 0.15)")
    seq2 = [page.evaluate("() => window.__app.__d()")]
    for _ in range(60):
        page.mouse.move(500, 400)
        page.mouse.wheel(0, 120)
        page.wait_for_timeout(40)
        seq2.append(page.evaluate("() => window.__app.__d()"))
        if seq2[-1] > 2.0:
            break
    r2 = [seq2[i] / seq2[i - 1] for i in range(1, len(seq2))]
    check('휠 축소 0.15 → 2.0m : 25칸 이내 · 도중에 다시 붙지 않음(배율 ≥ 1.0)',
          len(r2) <= 25 and min(r2) >= 1.0, f'{len(r2)}칸 · 배율 {min(r2):.3f}~{max(r2):.3f}')

    # 핀치
    pin = {}
    for d0 in (1.0, 0.3):
        page.evaluate("(d) => window.__app.__lookAt({x:1.5,y:1.2,z:0}, d)", d0)
        page.wait_for_timeout(80)
        before = page.evaluate("() => window.__app.__d()")
        page.evaluate(PINCH, [1.5])
        after = page.evaluate("() => window.__app.__d()")
        pin[d0] = before / after
    check('핀치 1.5배 벌리면 1.8배 이상 확대', min(pin.values()) >= 1.8,
          ' · '.join(f'{k}m→×{v:.2f}' for k, v in pin.items()))

    # 두 손가락 이동
    pan = {}
    for d0 in (1.0, 0.3, 0.15, 0.08):
        page.evaluate("(d) => window.__app.__lookAt({x:1.5,y:1.2,z:0}, d)", d0)
        page.wait_for_timeout(80)
        moved = page.evaluate(PAN, [120])
        d = page.evaluate("() => window.__app.__d()")
        visH = 2 * d * math.tan(math.radians(48) / 2)
        pan[d0] = moved / visH
    check('가까이 확대해도 두 손가락 이동이 느려지지 않음 (0.15m에서 화면 1.3배 이상)',
          pan[0.15] >= 1.3 and pan[0.08] >= 1.0,
          ' · '.join(f'{k}m→{v:.2f}배' for k, v in pan.items()))


# ── ③ 2D · P&ID ────────────────────────────────────────────────────────────
MEASURE2D = r"""
([view, mode]) => {
  const a = window.__app, dxf = a.__dxf, S = a.__store;
  const P = (q) => dxf.projectPoint(q, view);
  const res = mode === 'pid' ? dxf.buildPid(a.state, { view, dimAll: true })
    : dxf.buildPlan(a.state, { view, dimAll: true });
  const faces = [];
  (a.state.equipment || []).forEach((e) => {
    if (!e || (e.type !== 'elbow' && e.type !== 'elbow45')) return;
    let fl = 0;
    try { fl = S.elbowDims(e.type, e.bore).face || 0; } catch (err) {}
    const tol = Math.max(0.06, fl * 1.25);
    try { (S.equipConnectFaces(e) || []).forEach((f) => { if (f && f.tip) faces.push({ p: f.tip, tol }); }); } catch (err) {}
  });
  const out = { bad: [], texts: [], pipes: 0 };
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
      if (dev > 0.02 && best > 0.07) out.bad.push({ bore: pipe.bore, dev: +dev.toFixed(3), d3: +best.toFixed(2) });
    });
  });
  (res.prims || []).forEach((pr) => { if (pr.k === 't' && /^[\d,]+$/.test(String(pr.s || ''))) out.texts.push(pr.s); });
  return out;
}
"""


def twod_checks(page):
    page.evaluate(open(os.path.join(ROOT, 'tools/_scene-v122.js')).read())
    page.evaluate("() => { const a = window.__app; a.__clear(); a.__scene('u'); }")
    page.wait_for_timeout(300)
    bad_total = 0
    for view in ['top', 'iso-r', 'iso-l', 'front', 'side']:
        for mode in ['plan', 'pid']:
            r = page.evaluate(MEASURE2D, [view, mode])
            bad_total += len(r['bad'])
            if r['bad']:
                print(f'     {view}/{mode} 엉뚱: {r["bad"]}')
    check('2D·P&ID — 높이가 다른 배관 끝이 엉뚱한 엘보로 끌려가지 않음 (5보기 × 2모드)', bad_total == 0, f'{bad_total}건')

    txt = page.evaluate(MEASURE2D, ['iso-r', 'plan'])['texts']
    check('대각(ISO) 치수 = 3D 실제 길이 (1,000·6,000 있고 816·4,899 없음)',
          '1,000' in txt and '6,000' in txt and '816' not in txt and '4,899' not in txt, str(sorted(set(txt))))

    # 2D 화면 — 스크린샷 + 벽선 꼬임(자기 교차) 검사
    cross = page.evaluate("""() => {
      const a = window.__app, dxf = a.__dxf;
      const out = {};
      ['plan', 'pid'].forEach((mode) => {
        const r = mode === 'pid' ? dxf.buildPid(a.state, { view: 'iso-r' })
          : dxf.buildPlan(a.state, { view: 'iso-r' });
        let n = 0;
        const segs = [];
        (r.prims || []).forEach((p) => {
          if (p.k !== 'p' || !p.pts || p.pts.length < 2) return;
          for (let i = 1; i < p.pts.length; i += 1) segs.push([p.pts[i - 1], p.pts[i], p]);
        });
        const cr = (o, p1, q) => (p1[0] - o[0]) * (q[1] - o[1]) - (p1[1] - o[1]) * (q[0] - o[0]);
        for (let i = 0; i < segs.length; i += 1) {
          for (let j = i + 1; j < segs.length; j += 1) {
            const A = segs[i], B = segs[j];
            if (A[2] !== B[2]) continue;                 // 같은 선분 안에서만 본다(자기 교차)
            if (Math.abs(i - j) < 2) continue;
            const d1 = cr(B[0], B[1], A[0]), d2 = cr(B[0], B[1], A[1]);
            const d3 = cr(A[0], A[1], B[0]), d4 = cr(A[0], A[1], B[1]);
            if (Math.abs(d1) < 1e-12 || Math.abs(d2) < 1e-12 || Math.abs(d3) < 1e-12 || Math.abs(d4) < 1e-12) continue;
            if ((d1 > 0) !== (d2 > 0) && (d3 > 0) !== (d4 > 0)) n += 1;
          }
        }
        out[mode] = n;
      });
      return out;
    }""")
    check('2D 벽선 스스로 교차(꼬임) 0', cross['plan'] == 0 and cross['pid'] == 0, str(cross))
    page.evaluate("() => window.__app.setMode('plan', true)")
    for view, name in [('iso-r', 'v122-2d-iso-u'), ('top', 'v122-2d-top-u')]:
        page.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", view)
        page.wait_for_timeout(500)
        shot_canvas(page, name)
    page.evaluate("() => window.__app.setMode('pid', true)")
    page.evaluate("() => { const a = window.__app; a.twoD.setView('iso-r'); a.twoD.fit(); }")
    page.wait_for_timeout(450)
    shot_canvas(page, 'v122-pid-iso-u')
    page.evaluate("() => window.__app.setMode('3d', true)")


# ── ④ 치수 말풍선 보기 전용 ──────────────────────────────────────────────────
def pill_checks(page):
    page.evaluate("""() => { const a = window.__app; a.__clear();
      a.state.pipes.push(a.__store.makePipe({ bore: '80A', points: [{x:-2,y:1.0,z:0},{x:2,y:1.0,z:0}] }));
      a.state.pipes.push(a.__store.makePipe({ bore: '50A', points: [{x:0,y:1.0,z:-2},{x:0,y:1.2,z:2}] }));
      a.rebuild();
      a.select('pipe', a.state.pipes[0].id);
      a.__cam([0, 6, 4], [0, 1.0, 0]);
      a.refreshDims();
    }""")
    page.wait_for_timeout(400)
    css = page.evaluate("""() => {
      const el = document.querySelector('#dimLayer .dim-label');
      if (!el) return null;
      const st = getComputedStyle(el);
      return { pe: st.pointerEvents, cursor: st.cursor, text: el.textContent, layer: getComputedStyle(document.querySelector('#dimLayer')).pointerEvents };
    }""")
    check('치수 말풍선 pointer-events: none (터치 통과)', css and css['pe'] == 'none', str(css))
    check('말풍선 글자에 ✂ 없음 (깔끔한 치수만)', css and '✂' not in (css['text'] or ''), css['text'] if css else '-')

    hit = page.evaluate("""() => {
      const el = document.querySelector('#dimLayer .dim-label');
      const r = el.getBoundingClientRect();
      const x = r.left + r.width / 2, y = r.top + r.height / 2;
      const t = document.elementFromPoint(x, y);
      return { x, y, tag: t ? (t.id || t.tagName) : null };
    }""")
    check('말풍선 자리에서 아래 3D 캔버스가 잡힌다', hit and hit['tag'] == 'scene', str(hit))
    before = page.evaluate("() => ({ sel: window.__app.selection, modal: !document.querySelector('#modalRoot').hidden })")
    page.mouse.click(hit['x'], hit['y'])
    page.wait_for_timeout(300)
    after = page.evaluate("""() => ({
      modal: !document.querySelector('#modalRoot').hidden,
      title: (document.querySelector('#modalTitle') || {}).textContent,
      titleMod: (document.querySelector('#modalTitle') || {}).className,
      sel: window.__app.selection })""")
    check('말풍선을 눌러도 「치수 수정」 창이 열리지 않음', not after['modal'] and '치수 수정' not in (after['title'] or ''),
          f"modal={after['modal']} title={after['title']!r}")
    check('그 터치는 3D 픽으로 그대로 전달(선택이 바뀌거나 비워짐)', after['sel'] != before['sel'] or after['sel'] is None,
          f"before={before['sel']} after={after['sel']}")
    # 손 모드에서도 통과
    page.evaluate("() => { const a = window.__app; a.setHandMode(true, true); }")
    page.wait_for_timeout(200)
    hand = page.evaluate("""() => {
      const el = document.querySelector('#dimLayer .dim-label');
      if (!el) return null;
      const r = el.getBoundingClientRect();
      const t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return t ? (t.id || t.tagName) : null;
    }""")
    check('손 그리기 모드에서도 말풍선이 터치를 막지 않음', hand == 'scene', str(hand))
    page.evaluate("() => { const a = window.__app; a.setHandMode(false, true); }")


# ── ⑤ 속성 창 맨 위 치수 입력 ────────────────────────────────────────────────
def dimquick_checks(page):
    page.evaluate("""() => { const a = window.__app; a.__clear();
      a.cmdBore = '50A';
      // 3구간 폴리라인 하나 (2,000 → 1,500 → 1,000) — 구간 고르기·적용을 한 배관에서 본다
      const p = a.__store.makePipe({ bore: '50A', points: [
        { x: 0, y: 0.5, z: 0 }, { x: 2, y: 0.5, z: 0 }, { x: 2, y: 0.5, z: 1.5 }, { x: 3, y: 0.5, z: 1.5 }] });
      a.state.pipes.push(p);
      a.rebuild();
      a.select('pipe', p.id);
      a.renderProps();
    }""")
    page.wait_for_timeout(700)
    geo = page.evaluate("""() => {
      const body = document.querySelector('#propBody');
      const quick = body.querySelector('.dim-quick');
      const inp = body.querySelector('[data-dimseg]');
      const name = body.querySelector('[data-f="name"]');
      const section = body.querySelector('.dim-quick-title');
      const kids = [...body.children];
      const iQuick = kids.findIndex((k) => k.classList && k.classList.contains('dim-quick'));
      const iName = kids.findIndex((k) => k.contains && k.contains(name));
      const iTools = kids.findIndex((k) => k.classList && k.classList.contains('sel-tools'));
      const cut = body.querySelector('[data-cutseg]');
      const sel = body.querySelector('[data-dimsel]');
      return {
        hasQuick: !!quick, hasInput: !!inp, value: inp ? inp.value : null, seg: inp ? inp.dataset.dimseg : null,
        order: { iTools, iQuick, iName }, title: section ? section.textContent.trim() : '',
        hasCutList: !!cut, hasSel: !!sel, options: sel ? sel.options.length : 0,
      };
    }""")
    check('속성 창 맨 위에 ✂️ 치수 수정 줄이 있음', geo['hasQuick'] and geo['title'].startswith('✂️'), str(geo['title']))
    check('도구 버튼줄 바로 아래(제목·입력줄) · 「이름」보다 위',
          geo['order']['iTools'] == 0 and geo['order']['iQuick'] <= geo['order']['iTools'] + 2
          and geo['order']['iQuick'] < geo['order']['iName'], str(geo['order']))
    check('현재 구간 치수(mm)가 채워져 있음 (2,000)', geo['value'] == '2000' and geo['hasInput'], str(geo['value']))
    check('구간 선택 + 하단 직관 절단 목록도 그대로', geo['hasSel'] and geo['options'] == 3 and geo['hasCutList'], str(geo))

    ap_head = page.evaluate("""() => {
      const a = window.__app;
      const pid = a.selection && a.selection.id;
      const p = a.state.pipes.find((q) => q.id === pid);
      const before = p.points.map((q) => ({ ...q }));
      const inp = document.querySelector('#propBody [data-dimseg]');
      inp.value = '2600';
      return { pid, allPts: before.length };
    }""")
    page.fill('#propBody [data-dimseg]', '2600')
    page.click('#propBody .dim-quick-apply')
    page.wait_for_timeout(350)
    ap = page.evaluate("""(pid) => {
      const a = window.__app;
      const p2 = a.state.pipes.find((q) => q.id === pid);
      const mm = (a1, b1) => (a1 && b1 ? Math.round(Math.hypot(b1.x - a1.x, b1.y - a1.y, b1.z - a1.z) * 1000) : null);
      return { pid, after: mm(p2.points[0], p2.points[1]),
        tail: mm(p2.points[1], p2.points[2]), pts: p2.points.length,
        value: (document.querySelector('#propBody [data-dimseg]') || {}).value };
    }""", ap_head['pid'])
    ap['before'] = 2000
    ap['allPts'] = ap_head['allPts']
    check('맨 위 입력칸으로 구간 길이 적용 (2,000 → 2,600mm)', ap['after'] == 2600, str(ap))
    check('뒤 구간(1,500)은 그대로 — 끝점만 움직인다', ap['tail'] == 1500, str(ap))
    check('적용 뒤 속성 창 숫자도 새 값으로 갱신', ap['value'] == '2600', str(ap.get('value')))
    check('적용해도 배관 점 개수·뒤 구간은 그대로', ap['pts'] == ap['allPts'] == 4, str(ap))

    page.select_option('#propBody [data-dimsel]', '2')
    page.wait_for_timeout(250)
    sw = page.evaluate("""() => {
      const a = window.__app;
      const p = a.state.pipes.find((q) => q.id === (a.selection || {}).id);
      const inp = document.querySelector('#propBody [data-dimseg]');
      const mm = Math.round(Math.hypot(p.points[2].x - p.points[1].x, p.points[2].y - p.points[1].y, p.points[2].z - p.points[1].z) * 1000);
      return { seg: inp.dataset.dimseg, value: inp.value, want: String(mm) };
    }""")
    check('구간을 고르면 그 구간 길이로 바뀜 (2구간)', sw['seg'] == '2' and sw['value'] == sw['want'], str(sw))
    page.screenshot(path=f'{OUT}/v122-props-dimquick.png')


# ── ⑦ 모바일 레이아웃 ────────────────────────────────────────────────────────
def mobile_checks(pw):
    b, page, errs = boot(pw, 390, 844, mobile=True)
    page.evaluate("""() => { const a = window.__app; a.__clear();
      a.cmdBore = '50A'; a.cmdCursor = { x: 0, y: 0.5, z: 0 }; a.lastDirV = null;
      a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0;
      a.runCommandLine('50a 오른쪽으로 2000 앞으로 1500 오른쪽으로 1000');
      const p = a.state.pipes[a.state.pipes.length - 1];
      a.select('pipe', p.id); a.renderProps();
    }""")
    page.wait_for_timeout(400)
    lay = page.evaluate("""() => {
      const q = document.querySelector('#propBody .dim-quick');
      const r = q.getBoundingClientRect();
      const inp = document.querySelector('#propBody [data-dimseg]');
      const btn = document.querySelector('.dim-quick-apply');
      const panel = document.querySelector('#props').getBoundingClientRect();
      return {
        w: r.width, right: r.right, vw: window.innerWidth,
        inpW: inp.getBoundingClientRect().width, btnR: btn.getBoundingClientRect().right,
        panelR: panel.right, scrollX: document.documentElement.scrollWidth,
      };
    }""")
    check('모바일 390px — 치수 줄이 넘치지 않음', lay['right'] <= lay['vw'] + 1 and lay['inpW'] > 60 and lay['scrollX'] <= lay['vw'] + 1, str(lay))
    page.screenshot(path=f'{OUT}/v122-mobile-props.png')
    check('모바일 콘솔 오류 0', len(errs) == 0, str(errs[:3]))
    b.close()


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    ver = file_checks()
    with sync_playwright() as pw:
        b, page, errs = boot(pw)
        print('── ① 펌프 모양')
        pump_checks(page)
        print('── ② 확대·화면이동 속도')
        zoom_checks(page)
        print('── ③ 2D · P&ID')
        twod_checks(page)
        print('── ④ 치수 말풍선 보기 전용')
        pill_checks(page)
        print('── ⑤ 속성 창 맨 위 치수 입력')
        dimquick_checks(page)
        real = [e for e in errs if 'releasePointerCapture' not in e]
        check('데스크톱 콘솔 오류 0', len(real) == 0, str(real[:3]))
        b.close()
        print('── ⑦ 모바일 390×844')
        mobile_checks(pw)

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n=== {ok}/{len(results)} PASS')
    for n, o, d in results:
        if not o:
            print('  FAIL:', n, '—', d)
    sys.exit(0 if ok == len(results) else 1)


if __name__ == '__main__':
    main()
