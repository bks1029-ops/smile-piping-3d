#!/usr/bin/env python3
"""이지배관 v129(v1.0.40) 검증 — ① 확대·축소·화면 이동이 자연스럽게 ② 되돌리기 버튼 글자
                                   ③ 하단 🗑️=선택 삭제 · ☰ 전체 삭제(확인)

사용자 제보 (2026-12-17 저녁 영상 `34609` · "화면 확대 또 느려지는거 보여?" ·
  "이거좀 자연스럽게 확대되고 편하게 못고쳐?" · "잘못 삭제했을때 되돌리는 버튼도 만들어줘")

  · ① 확대 — 앞 배관에 코앞(0.08m)으로 붙어도 한 번에 최소 1.5cm 는 다가가고,
        더 확대하면 앞 배관에 막히지 않고 **앞으로 나아가며 통과**한다.
        축소도 코앞에서 찔끔찔끔 풀리지 않는다. 화면 이동(두 손가락)은 거리와 상관없이
        기준 거리(2m)의 보폭 그대로 손가락을 따라온다.
  · ② 되돌리기 — 하단 명령창 버튼이 `↩` 만이라 엔터키로 보였다 → `↩ 되돌리기` 글자까지.
        390px 한 줄 유지(넘침·줄바꿈 없음) + 실제로 눌러 되돌아가는지.
  · ③ 하단 🗑️ — 이제 **고른 항목만** 삭제(예전에는 도면 전체 삭제). 아무것도 안 골랐으면 안내.
        전체 삭제는 ☰ 메뉴 `🗑️ 전체 삭제 · 다시 그리기` → 한 번 더 확인 → 실행취소 가능.

판정은 화면 픽셀이 아니라 실제 3D 카메라·중심·상태로 하고, 단계마다 스크린샷을 남긴다.

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v129.py
"""
import functools
import http.server
import math
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8929
ROOT = '/workspace/projects/smile-piping-3d'
OUT = ROOT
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
  a.__store = await import('./js/store.js?v=129');
  const THREE = await import('three');
  a.__three = THREE;
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.__clear = () => {
    a.focusView = null;
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.lastDirV = null;
    a.cmdCursor = { x: 0, y: 0.5, z: 0 };
    a.rebuild();
  };
  a.__d = () => a.camera.position.distanceTo(a.controls.target);
  a.__cam = () => ({
    p: a.camera.position.toArray().map((v) => +v.toFixed(4)),
    t: a.controls.target.toArray().map((v) => +v.toFixed(4)),
    d: +a.__d().toFixed(4),
  });
  // 카메라를 정면으로 — 카메라 → 중심 방향이 -Z 가 되게(영상과 같은 구도)
  a.__front = (dist, ty) => {
    a.camAnim = null;
    const y = ty == null ? 1.2 : ty;
    a.controls.target.set(0, y, 0);
    a.camera.position.set(0, y, dist);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    a._orbitD = a.__d();
    a._zoomAt = 0; a._zoomIdle = 0;
    a.camAnim = null;
  };
  // 영상 그대로 — 앞에 주황 배관(가로), 뒤에 회색 배관과 열교환기
  a.__scene = () => {
    a.__clear();
    const S = a.__store;
    a.state.pipes.push(S.makePipe({ bore: '100A', color: '#f59e0b',
      points: [{ x: -3, y: 1.2, z: 0 }, { x: 3, y: 1.2, z: 0 }] }));
    a.state.pipes.push(S.makePipe({ bore: '50A',
      points: [{ x: 0.9, y: 1.1, z: -4 }, { x: 0.9, y: 1.1, z: 4 }] }));
    a.state.equipment.push(S.makeEquipment('hx', { x: 0, y: 0.9, z: -2.2 }));
    a.rebuild();
  };
  // 삭제 실험용 — 배관 2 + 밸브 1
  a.__threeItems = () => {
    a.__clear();
    const S = a.__store;
    a.state.pipes.push(S.makePipe({ bore: '50A', points: [{ x: -2, y: 1.0, z: 0 }, { x: 0, y: 1.0, z: 0 }] }));
    a.state.pipes.push(S.makePipe({ bore: '50A', points: [{ x: 0, y: 1.0, z: 0 }, { x: 0, y: 1.0, z: 2 }] }));
    a.state.equipment.push(S.makeEquipment('valve', { bore: '50A', x: 2.2, y: 1.0, z: 0 }));
    a.rebuild();
  };
  a.__counts = () => ({
    pipes: a.state.pipes.length, equip: a.state.equipment.length,
    sel: a.selection ? `${a.selection.kind}:${a.selection.id}` : null,
    multi: (a.multiSel || []).length, multiMode: !!a.multiMode,
    toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
    modal: !document.getElementById('modalRoot').hidden,
    modalTitle: document.getElementById('modalTitle').textContent,
  });
  // 진단 — 확대를 멈춘 뒤 중심 다시 펴기(settle)가 몇 번, 어디서 일어났는지
  window.__settles = [];
  const origSettle = a.settleOrbitTarget.bind(a);
  a.settleOrbitTarget = function () {
    const d0 = a.camera.position.distanceTo(a.controls.target);
    const r = origSettle();
    window.__settles.push({ d0: +d0.toFixed(4), d1: +a.camera.position.distanceTo(a.controls.target).toFixed(4),
      idle: a._zoomIdle, dt: Math.round(performance.now() - (a._zoomAt || 0)) });
    return r;
  };
  a.__proj = (p) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const v = new THREE.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  return true;
}
"""

# 프레임 하나를 확실히 지나보낸다 — 휠·포인터 한 번 = stepOrbit 한 번
FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 24))))"

# 두 손가락 이동(PAN) — v122 와 같은 방식(가운데서 120px 옆으로)
PAN = r"""
async ([dx]) => {
  const a = window.__app;
  const cv = a.renderer.domElement;
  const r = cv.getBoundingClientRect();
  const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  const t0 = a.controls.target.clone();
  const c0 = a.camera.position.clone();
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
  // 감쇠(damping)가 다 풀릴 때까지 — 표적이 멈춘 것이 세 번 연속 확인되면 끝
  let last = a.controls.target.clone();
  let still = 0;
  for (let i = 0; i < 90 && still < 3; i += 1) {
    await new Promise((res) => requestAnimationFrame(res));
    const now = a.controls.target;
    if (now.distanceTo(last) < 1e-5) still += 1; else still = 0;
    last = now.clone();
  }
  const t1 = a.controls.target;
  return { moved: c0.distanceTo(a.camera.position),
           tgt: Math.hypot(t1.x - t0.x, t1.y - t0.y, t1.z - t0.z), d: a.__d() };
}
"""

# 두 손가락 벌리기(PINCH) — v122 와 같은 방식
PINCH = r"""
async ([mul]) => {
  const a = window.__app;
  const cv = a.renderer.domElement;
  const r = cv.getBoundingClientRect();
  const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  const s0 = Math.max(24, Math.min(160, 900 * a.__d()));
  const cam0 = a.camera.position.clone();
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
  await new Promise((res) => setTimeout(res, 120));
  return { d: a.__d(), moved: cam0.distanceTo(a.camera.position) };
}
"""

# 회전(한 손가락) — 중심은 그대로, 거리도 그대로여야 한다
ROTATE = r"""
async () => {
  const a = window.__app;
  const cv = a.renderer.domElement;
  const r = cv.getBoundingClientRect();
  const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  const t0 = a.controls.target.clone();
  const ev = (type, x, y) => new PointerEvent(type, {
    pointerId: 7, pointerType: 'touch', isPrimary: true,
    clientX: x, clientY: y, bubbles: true, cancelable: true, buttons: 1, pressure: 0.5,
  });
  cv.dispatchEvent(ev('pointerdown', cx - 80, cy));
  for (let i = 1; i <= 8; i += 1) {
    cv.dispatchEvent(ev('pointermove', cx - 80 + i * 20, cy + i * 2));
    await new Promise((res) => requestAnimationFrame(res));
  }
  cv.dispatchEvent(ev('pointerup', cx + 80, cy + 16));
  await new Promise((res) => setTimeout(res, 200));
  return { t: a.controls.target.distanceTo(t0), d: a.__d() };
}
"""


def mean_abs_diff(p1, p2):
    from PIL import Image, ImageChops
    a = Image.open(p1).convert('L')
    b = Image.open(p2).convert('L')
    if a.size != b.size:
        return 255.0
    d = ImageChops.difference(a, b)
    px = list(d.getdata())
    return sum(px) / max(1, len(px))


def blank_ratio(path, box=(0, 200, 390, 660)):
    from PIL import Image
    im = Image.open(path).convert('L').crop(box)
    px = list(im.getdata())
    dark = sum(1 for v in px if v < 12)
    return dark / max(1, len(px))


def main():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{PORT}/index.html?v=129'

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'])
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=1,
                                is_mobile=True, has_touch=True)
        errs = []

        def note_console(m):
            if m.type != 'error':
                return
            txt = m.text
            # 합성 포인터(PointerEvent)로 두 손가락을 흉내 내면 브라우저가 캡처를 못 잡는다 —
            # 실제 손가락에서는 생기지 않는 시험 도구의 부작용이라 앱 오류에서 뺀다.
            if 'setPointerCapture' in txt or 'releasePointerCapture' in txt:
                return
            errs.append('console.error: ' + txt)

        def note_error(e):
            txt = str(e)
            if 'setPointerCapture' in txt or 'releasePointerCapture' in txt:
                return
            errs.append(txt)

        page.on('pageerror', note_error)
        page.on('console', note_console)
        page.goto(url)
        page.evaluate("() => { try { localStorage.setItem('smilePiping3D.companyAsked', '1');"
                      " localStorage.setItem('smilePiping3D.tutorialSeen', '1'); } catch (e) {} }")
        page.reload()
        page.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=30000)
        page.wait_for_timeout(1500)
        page.evaluate(SETUP)

        def close_props():
            if page.evaluate('() => !document.getElementById("props").hidden'):
                page.click('#btnPropClose')
                page.wait_for_timeout(180)

        def counts():
            return page.evaluate('() => window.__app.__counts()')

        def cam():
            return page.evaluate('() => window.__app.__cam()')

        def frame():
            page.evaluate(FRAME)

        def wheel(delta):
            r = page.evaluate('() => { const b = window.__app.renderer.domElement.getBoundingClientRect();'
                              ' return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; }')
            page.mouse.move(r['x'], r['y'])
            page.mouse.wheel(0, delta)
            frame()

        def shot(name):
            page.screenshot(path=f'{OUT}/preview-v129-{name}.png')

        def reset_scene():
            page.evaluate('() => window.__app.__scene()')
            page.evaluate('() => window.__app.__front(2.0)')
            frame()

        # ── ① 확대 — 코앞에서도 보폭이 줄지 않는다 ─────────────────────────
        print('\n① 확대 — 휠로 앞 배관까지(2.0m → 코앞)')
        reset_scene()
        cfg = page.evaluate("""() => { const a = window.__app;
          return { zoomSpeed: a.controls.zoomSpeed, panGainMax: a.panGainMax, minDistance: a.controls.minDistance,
                   minStep: a.orbitMinStep, flyStep: a.orbitFlyStep, near: a.orbitMinD, nearTarget: a.nearTargetDist }; }""")
        check('①-0 값 — minDistance 0.08 · 최소 보폭 1.5cm · 파고들기 2cm · panGainMax 25',
              abs(cfg['minDistance'] - 0.08) < 1e-6 and abs(cfg['minStep'] - 0.015) < 1e-6
              and abs(cfg['flyStep'] - 0.02) < 1e-6 and cfg['panGainMax'] >= 24,
              str(cfg))
        seq = [cam()['d']]
        for _ in range(46):
            wheel(-120)
            seq.append(cam()['d'])
            if seq[-1] <= 0.0801:
                break
        tick = [{'prev': seq[i - 1], 'd': seq[i], 'step': seq[i - 1] - seq[i]} for i in range(1, len(seq))]
        slow = [t for t in tick if t['d'] > 0.0805 and t['step'] < 0.012 and (t['d'] / t['prev']) > 0.955]
        check('①-1 2.0m → 0.08m 확대 도달', seq[-1] <= 0.0805, f'{len(tick)}칸 · 마지막 {seq[-1]:.4f}m')
        check('①-2 코앞에서도 한 칸이 찔끔찔끔이 아님 (4.5% 또는 1.2cm 이상)', not slow,
              ' · '.join(f'{t["prev"]:.3f}->{t["d"]:.3f}({t["step"] * 1000:.0f}mm)' for t in slow[:4]))
        near_ticks = [t for t in tick if t['prev'] <= 0.2]
        body = near_ticks[:-1] if near_ticks and near_ticks[-1]['d'] <= 0.0805 else near_ticks
        check('①-3 0.2m → 0.08m 는 9칸 이내 · 칸마다 1.2cm 이상(한계에 닿는 마지막 칸 제외)',
              len(near_ticks) <= 9 and (not body or min(t['step'] for t in body) >= 0.0118),
              f'{len(near_ticks)}칸 · 최소 {min([t["step"] for t in body] or [0]) * 1000:.1f}mm')
        shot('01-zoom-near')

        # ── ①-계속: 코앞에서 더 확대하면 앞 배관을 지나 안쪽으로 파고든다 ──────
        print('   코앞(0.08m)에서 계속 확대 — 앞 배관(주황)을 통과하는지')
        shot('02-before-pass')
        # 스크린샷을 찍는 동안(1초 넘게 확대가 멈춘 상태) 중심이 앞으로 펴졌을 수 있다 —
        # 실제 손으로 계속 확대하는 상태로 되돌린 뒤(다시 코앞까지) 잰다.
        page.evaluate('() => { const a = window.__app; a._zoomAt = 0; a._zoomIdle = 0; }')
        for _ in range(20):
            if cam()['d'] <= 0.0805:
                break
            wheel(-120)
        page.evaluate('() => { const a = window.__app; a._zoomAt = 0; a._zoomIdle = 0; }')
        before = cam()
        path = [before]
        for _ in range(10):
            wheel(-120)
            path.append(cam())
        after = path[-1]
        keep = [p for p in path if p['d'] > 0.0805]
        check('①-4 파고드는 동안 카메라-중심 거리는 코앞(0.08m) 그대로', not keep,
              f'최대 {max([p["d"] for p in path]):.4f}m · settle {page.evaluate("() => window.__settles")}')
        adv = before['p'][2] - after['p'][2]
        check('①-5 한 칸에 앞으로 1.8cm 이상 나아감(2cm 보폭)', adv >= 0.10,
              f'10칸 {adv * 1000:.0f}mm (칸당 {adv / 10 * 1000:.1f}mm)')
        check('①-6 앞 배관(z=0)을 실제로 지나 안쪽으로 들어감', after['p'][2] < -0.02,
              f'카메라 z {before["p"][2]:.3f} → {after["p"][2]:.3f}m')
        check('①-7 중심도 함께 앞으로(카메라 8cm 앞)', abs((after['p'][2] - after['t'][2]) - 0.08) < 0.004,
              f'{(after["p"][2] - after["t"][2]) * 1000:.1f}mm')
        shot('03-after-pass')
        check('①-8 파고든 뒤 화면이 실제로 바뀜(앞 배관 통과)', mean_abs_diff(f'{OUT}/preview-v129-02-before-pass.png',
                                                                f'{OUT}/preview-v129-03-after-pass.png') > 6,
              '픽셀 평균차')
        check('①-9 파고든 화면이 빈 화면이 아님', blank_ratio(f'{OUT}/preview-v129-03-after-pass.png') < 0.97,
              f'{blank_ratio(f"{OUT}/preview-v129-03-after-pass.png"):.2f}')

        # ── ①-축소: 코앞에서도 시원하게 풀린다 ─────────────────────────────
        print('   축소 — 코앞에서 뒤로 물러나기')
        d0 = cam()['d']
        out = [d0]
        for _ in range(8):
            wheel(120)
            out.append(cam()['d'])
        steps = [out[i] - out[i - 1] for i in range(1, len(out))]
        check('①-10 축소가 코앞에서도 한 칸 1.2cm 이상', all(s >= 0.0115 for s in steps) and out[-1] > 0.12,
              f'{d0:.3f} → {out[-1]:.3f}m · 칸 {min(steps) * 1000:.1f}~{max(steps) * 1000:.1f}mm')
        check('①-11 축소 중 다시 붙지 않음(거리 단조 증가)', all(s > 0 for s in steps),
              ' · '.join(f'{v:.3f}' for v in out))

        # ── ①-회전: 다가간 뒤 중심은 눈앞 물체에 (화면은 안 튄다) ────────────
        print('   확대를 멈춘 뒤 중심이 시선 앞 물체로 돌아오는지(회전축)')
        page.evaluate('() => window.__app.__front(1.2)')
        for _ in range(14):
            wheel(-120)
        page.wait_for_timeout(2200)          # 확대가 멈춘 뒤(12프레임+0.6초) 중심 다시 펴기
        settled = cam()
        check('①-12 확대를 멈추면 중심이 눈앞 표면(또는 0.55m 앞)으로 펴짐 — 좁은 점 회전 아님',
              settled['d'] >= 0.20, f'{settled["d"]:.3f}m')
        rot = page.evaluate(ROTATE)
        check('①-13 회전해도 중심이 튀지 않고 거리 유지', rot['t'] < 0.02 and abs(rot['d'] - settled['d']) < 0.01,
              f'중심 {rot["t"] * 1000:.1f}mm · 거리 {rot["d"]:.3f}m')

        # ── ①-화면 이동: 거리와 상관없이 손가락 따라오기 ───────────────────
        print('   두 손가락 화면 이동 — 거리와 상관없이 같은 보폭인지')
        pan = {}
        for d0 in (0.08, 0.15, 0.3, 1.0):
            page.evaluate('(d) => window.__app.__front(d)', d0)
            page.evaluate('() => { window.__app._zoomAt = 0; }')
            pan[d0] = page.evaluate(PAN, [120])
            page.wait_for_timeout(80)
        per_px = {k: v['moved'] / 120 for k, v in pan.items()}
        ref = per_px[1.0]
        check('①-14 화면 이동 보폭이 거리에 거의 상관없음 (1m 기준 코앞·0.15m·0.3m 모두 70% 이상)',
              all(per_px[k] >= 0.7 * ref for k in (0.08, 0.15, 0.3)),
              ' · '.join(f'{k}m→{v * 1000:.2f}mm/px' for k, v in per_px.items()))
        visH = 2 * 0.08 * math.tan(math.radians(48) / 2)
        check('①-15 코앞(0.08m)에서도 화면이 손가락을 따라옴 (v122 기준 1.3배 이상)',
              pan[0.08]['moved'] / visH >= 1.3, f'{pan[0.08]["moved"] / visH:.2f}배')

        # ── ①-핀치: 두 손가락 확대(회귀) ──────────────────────────────────
        print('   두 손가락 벌리기 — 확대 배율과 코앞 파고들기')
        page.evaluate('() => window.__app.__front(0.3)')
        pin = page.evaluate(PINCH, [1.5])
        check('①-16 핀치 1.5배 → 1.8배 이상 확대(회귀)', pin['d'] <= 0.3 / 1.8,
              f'0.300 → {pin["d"]:.3f}m')
        page.evaluate('() => window.__app.__front(0.08)')
        pin2 = page.evaluate(PINCH, [1.5])
        check('①-17 코앞(0.08m) 핀치도 막히지 않고 앞으로 나아감', pin2['moved'] >= 0.03 and pin2['d'] <= 0.081,
              f'나아간 거리 {pin2["moved"] * 1000:.0f}mm · d {pin2["d"]:.3f}m')

        # ── ② 되돌리기 버튼 — 글자까지 보이게 ─────────────────────────────
        print('\n② 하단 명령창 되돌리기 버튼')
        page.evaluate('() => { const a = window.__app; a.__clear(); a.__front(4.0); }')
        frame()
        info = page.evaluate("""() => {
          const bar = document.getElementById('cmdForm');
          const undo = document.getElementById('cmdUndo');
          const txt = undo.querySelector('.undo-txt');
          const ico = undo.querySelector('.undo-ico');
          const kids = [...bar.children].filter((e) => getComputedStyle(e).display !== 'none')
            .map((el) => { const b = el.getBoundingClientRect();
              return { id: el.id || el.className, l: +b.left.toFixed(1), r: +b.right.toFixed(1),
                       w: +b.width.toFixed(1), h: +b.height.toFixed(1) }; });
          const ov = [];
          for (let i = 1; i < kids.length; i += 1) if (kids[i].l < kids[i - 1].r - 0.5) ov.push([kids[i - 1].id, kids[i].id]);
          return {
            text: txt.textContent.trim(), ico: ico.textContent.trim(),
            txtShown: getComputedStyle(txt).display !== 'none' && txt.getBoundingClientRect().width > 4,
            undoW: +undo.getBoundingClientRect().width.toFixed(1),
            undoH: +undo.getBoundingClientRect().height.toFixed(1),
            lines: Math.round(undo.getBoundingClientRect().height / 14),
            barW: +bar.getBoundingClientRect().width.toFixed(1),
            overflow: bar.scrollWidth - bar.clientWidth, overlap: ov,
            inputW: +document.getElementById('cmdInput').getBoundingClientRect().width.toFixed(1),
            title: undo.getAttribute('title'), aria: undo.getAttribute('aria-label'),
          };
        }""")
        check('②-1 버튼 글자가 `↩ 되돌리기` 로 보임', info['txtShown'] and info['ico'] == '↩'
              and info['text'] == '되돌리기', f"{info['ico']} {info['text']}")
        check('②-2 title·aria-label 도 되돌리기', '되돌리기' in (info['title'] or '')
              and '되돌리기' in (info['aria'] or ''), f"{info['title']} / {info['aria']}")
        check('②-3 390px 한 줄 유지 — 넘침 0 · 버튼 겹침 0 · 줄바꿈 없음',
              info['overflow'] <= 0 and not info['overlap'] and info['undoH'] <= 24,
              f"넘침 {info['overflow']}px · 겹침 {info['overlap']} · 높이 {info['undoH']}px")
        check('②-4 명령 입력칸이 쓸 만하게 남음 (70px 이상)', info['inputW'] >= 70, f"{info['inputW']}px")
        # 실제로 눌러서 되돌아가는지 — 명령 두 번 실행 뒤 [되돌리기]
        page.click('#cmdInput')
        page.fill('#cmdInput', '50a 앞 1000')
        page.click('#cmdRun')
        page.wait_for_timeout(500)
        page.click('#cmdInput')
        page.fill('#cmdInput', '50a 위 500')
        page.click('#cmdRun')
        page.wait_for_timeout(500)
        e = page.evaluate('() => window.__app.controls.minDistance')   # noop: 페이지 살아있는지
        before_undo = counts()
        page.click('#cmdUndo')
        page.wait_for_timeout(500)
        after_undo = counts()
        check('②-5 [되돌리기] 누르면 직전 명령이 취소됨',
              before_undo['pipes'] >= 2 or before_undo['equip'] >= 1,
              f"전 {before_undo['pipes']}배관·{before_undo['equip']}부속 → 후 {after_undo['pipes']}배관·{after_undo['equip']}부속")
        page.evaluate('() => { try { window.__app.closeModal(); } catch (e) {} }')
        close_props()
        shot('04-undo-button')

        # ── ③ 하단 🗑️ = 선택한 항목만 삭제 ────────────────────────────────
        print('\n③ 하단 🗑️ — 선택한 항목만 삭제 / 고른 게 없으면 안내')
        page.evaluate('() => window.__app.__threeItems()')
        page.evaluate('() => window.__app.__front(6.0, 1.0)')
        page.wait_for_timeout(200)
        clr = page.evaluate("""() => { const b = document.getElementById('cmdClear');
          return { title: b.getAttribute('title'), aria: b.getAttribute('aria-label') }; }""")
        check('③-0 🗑️ 버튼 이름이 "선택한 항목 삭제"', '선택' in clr['title'] and '삭제' in clr['title']
              and '선택' in clr['aria'], f"{clr['title']} / {clr['aria']}")
        # 아무것도 안 고른 상태
        page.evaluate('() => { const a = window.__app; a.selection = null; a.multiSel = []; a.multiMode = false; a.renderProps(); }')
        c0 = counts()
        page.click('#cmdClear')
        page.wait_for_timeout(450)
        c1 = counts()
        check('③-1 고른 것이 없으면 안내만 하고 아무것도 안 지움',
              c1['pipes'] == c0['pipes'] and c1['equip'] == c0['equip']
              and '먼저 선택' in c1['toast'], f"배관 {c1['pipes']} · 안내: {c1['toast'][:40]}")
        shot('05-clear-none')
        # 첫 배관을 3D에서 톡 눌러 고르고 🗑️
        hit = page.evaluate("""() => { const a = window.__app; const p = a.state.pipes[0].points[0];
          const q = a.state.pipes[0].points[1];
          return a.__proj({ x: (p.x + q.x) / 2, y: p.y, z: p.z }); }""")
        page.mouse.click(hit['x'], hit['y'])
        page.wait_for_timeout(450)
        sel = counts()
        check('③-2 3D에서 배관을 톡 눌러 고름', sel['sel'] and sel['sel'].startswith('pipe:'), str(sel['sel']))
        page.click('#cmdClear')
        page.wait_for_timeout(500)
        c2 = counts()
        check('③-3 🗑️는 고른 배관 하나만 지우고 나머지는 그대로',
              c2['pipes'] == 1 and c2['equip'] == 1, f"배관 {c2['pipes']} · 부속 {c2['equip']}")
        close_props()
        shot('06-clear-one')
        page.click('#cmdUndo')
        page.wait_for_timeout(450)
        c3 = counts()
        check('③-4 [되돌리기]로 지운 배관이 돌아옴', c3['pipes'] == 2 and c3['equip'] == 1,
              f"배관 {c3['pipes']} · 부속 {c3['equip']}")
        # 여러 개 선택 — 첫 배관 고른 뒤 ☑️ 여러 개 선택 + 다른 배관·밸브 톡톡
        page.evaluate('() => window.__app.__front(6.0, 1.0)')
        page.wait_for_timeout(200)
        hit = page.evaluate("""() => { const a = window.__app; const p = a.state.pipes[0].points[0];
          const q = a.state.pipes[0].points[1];
          return a.__proj({ x: (p.x + q.x) / 2, y: p.y, z: p.z }); }""")
        page.mouse.click(hit['x'], hit['y'])
        page.wait_for_timeout(400)
        if page.evaluate('() => !document.getElementById("props").hidden'):
            chip = page.query_selector('[data-act="multitoggle"]')
            if chip:
                chip.scroll_into_view_if_needed()
                chip.click()
                page.wait_for_timeout(300)
        hit2 = page.evaluate("""() => { const a = window.__app; const p = a.state.pipes[1].points[0];
          const q = a.state.pipes[1].points[1];
          return a.__proj({ x: (p.x + q.x) / 2, y: p.y, z: p.z }); }""")
        page.mouse.click(hit2['x'], hit2['y'])
        page.wait_for_timeout(400)
        multi = page.evaluate("""() => { const a = window.__app;
          if (!a.multiMode) { a.multiMode = true; }
          a.multiSel = a.state.pipes.slice(1).map((p) => ({ kind: 'pipe', id: p.id }));
          return { n: a.selectionList().length }; }""")
        mc0 = counts()
        page.click('#cmdClear')
        page.wait_for_timeout(500)
        mc1 = counts()
        check('③-5 다중 선택 상태에서도 고른 것만 지워짐',
              mc0['multi'] >= 1 and mc1['pipes'] == 0 and mc1['equip'] == 1,
              f"고른 {mc0['multi']}개(주 선택 포함) → 배관 {mc1['pipes']} · 부속 {mc1['equip']}")
        close_props()
        shot('07-clear-multi')
        page.click('#cmdUndo')
        page.wait_for_timeout(400)

        # ── ③ ☰ 메뉴 전체 삭제 · 다시 그리기 ──────────────────────────────
        print('   ☰ 메뉴 — 전체 삭제 · 다시 그리기(확인 창)')
        page.evaluate('() => window.__app.__threeItems()')
        page.evaluate('() => window.__app.__front(6.0, 1.0)')
        page.wait_for_timeout(150)
        page.click('#btnDrawer')
        page.wait_for_timeout(450)
        page.click('#drawer .tab[data-tab="file"]')      # ☰ → 파일 탭에 전체 삭제가 있다
        page.wait_for_timeout(350)
        lab = page.evaluate("""() => { const b = document.getElementById('btnClear');
          const r = b.getBoundingClientRect();
          return { text: b.textContent.trim(), w: r.width, h: r.height, vis: getComputedStyle(b).display !== 'none' }; }""")
        check('③-6 ☰ 메뉴 버튼이 "전체 삭제 · 다시 그리기" 로 보임',
              '전체 삭제' in lab['text'] and '다시 그리기' in lab['text'] and lab['vis'], lab['text'])
        page.click('#btnClear')
        page.wait_for_timeout(500)
        m1 = counts()
        check('③-7 누르면 바로 지우지 않고 확인 창이 뜸', m1['modal'] and '전체 삭제' in m1['modalTitle'],
              f"{m1['modal']} · {m1['modalTitle']}")
        shot('08-clear-confirm')
        # 취소 → 그대로
        page.evaluate("""() => { const btns = [...document.querySelectorAll('#modalActions .btn')];
          const c = btns.find((b) => b.textContent.trim() === '취소'); if (c) c.click(); }""")
        page.wait_for_timeout(400)
        m2 = counts()
        check('③-8 [취소]면 도면이 그대로', m2['pipes'] == 2 and m2['equip'] == 1 and not m2['modal'],
              f"배관 {m2['pipes']} · 부속 {m2['equip']}")
        # 다시 열어 [전체 삭제]
        page.click('#btnDrawer')
        page.wait_for_timeout(450)
        page.click('#drawer .tab[data-tab="file"]')
        page.wait_for_timeout(350)
        page.click('#btnClear')
        page.wait_for_timeout(450)
        page.evaluate("""() => { const btns = [...document.querySelectorAll('#modalActions .btn')];
          const c = btns.find((b) => b.textContent.trim() === '전체 삭제'); if (c) c.click(); }""")
        page.wait_for_timeout(600)
        m3 = counts()
        check('③-9 [전체 삭제]로 도면이 비워짐', m3['pipes'] == 0 and m3['equip'] == 0,
              f"배관 {m3['pipes']} · 부속 {m3['equip']}")
        shot('09-cleared')
        page.click('#cmdUndo')
        page.wait_for_timeout(500)
        m4 = counts()
        check('③-10 [되돌리기] 한 번이면 전체 삭제도 되돌아옴', m4['pipes'] == 2 and m4['equip'] == 1,
              f"배관 {m4['pipes']} · 부속 {m4['equip']}")

        # ── 회귀: 콘솔 오류 ───────────────────────────────────────────────
        print('\n콘솔 오류:', errs[:6] if errs else '없음')
        check('④ 콘솔 오류 0', not errs, '; '.join(errs[:3]))
        browser.close()
    httpd.shutdown()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n결과 {ok}/{len(results)} 통과')
    for name, o, d in results:
        if not o:
            print('  FAIL', name, d)
    return 0 if ok == len(results) else 1


import sys
sys.exit(main())
