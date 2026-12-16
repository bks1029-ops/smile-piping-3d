#!/usr/bin/env python3
"""v122 — 3D 확대(Zoom)·화면이동(Pan) 속도 실측.

 · 휠 줌: 한 칸(deltaY=-120)마다 카메라-중심 거리 d 의 변화율
 · 핀치 줌: 두 손가락을 1.5배 벌렸을 때 d 의 변화율
 · 두 손가락 이동: 120px 끌었을 때 중심(월드)이 움직인 거리 / 그 거리를 화면 비율로

사용: python3 tools/_diag-v122-zoom.py [tag]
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

PORT = 8892
ROOT = '/workspace/projects/smile-piping-3d'
TAG = sys.argv[1] if len(sys.argv) > 1 else 'now'
OUT = '/workspace/shots-v122'
os.makedirs(OUT, exist_ok=True)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


BOOT = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=122');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  const S = a.__store;
  a.__setup = () => {
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null; a.focusView = null;
    // 배관 하나 + 밸브 하나 — 확대·이동 기준 장면
    a.state.pipes.push(S.makePipe({ bore: '100A', points: [{ x: -6, y: 1.2, z: 0 }, { x: 6, y: 1.2, z: 0 }] }));
    a.state.pipes.push(S.makePipe({ bore: '50A', points: [{ x: 0, y: 1.2, z: -3 }, { x: 0, y: 1.2, z: 3 }] }));
    const v = S.makeEquipment('valve', { bore: '100A', x: 1.5, y: 1.2, z: 0 });
    a.state.equipment.push(v);
    a.rebuild();
    a.__lookAt({ x: 1.5, y: 1.2, z: 0 }, 1.0);
  };
  // 카메라를 중심에서 d 만큼 떨어뜨려 둔다(방향은 그대로)
  a.__lookAt = (t, d) => {
    a.camAnim = null;
    const c = a.controls;
    c.target.set(t.x, t.y, t.z);
    const dir = { x: 0.55, y: 0.62, z: 0.56 };
    const l = Math.hypot(dir.x, dir.y, dir.z);
    a.camera.position.set(t.x + dir.x / l * d, t.y + dir.y / l * d, t.z + dir.z / l * d);
    a.camera.lookAt(c.target);
    c.update();
    return a.camera.position.distanceTo(c.target);
  };
  a.__d = () => a.camera.position.distanceTo(a.controls.target);
  a.__tgt = () => ({ x: a.controls.target.x, y: a.controls.target.y, z: a.controls.target.z });
  a.__visH = () => 2 * a.__d() * Math.tan((a.camera.fov * Math.PI / 180) / 2);
  return true;
}
"""

PINCH = r"""
async ([dur, mul]) => {
  const a = window.__app;
  const cv = a.renderer.domElement;
  const r = cv.getBoundingClientRect();
  const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  const spread = () => {
    const d0 = a.__d();
    const px = Math.min(160, Math.max(40, 900 * d0));   // 가까울수록 손가락 간격을 좁게
    return Math.max(24, px);
  };
  const s0 = spread();
  const ev = (type, id, x, y) => new PointerEvent(type, {
    pointerId: id, pointerType: 'touch', isPrimary: id === 1,
    clientX: x, clientY: y, bubbles: true, cancelable: true, buttons: 1, pressure: 0.5,
  });
  cv.dispatchEvent(ev('pointerdown', 1, cx - s0, cy));
  cv.dispatchEvent(ev('pointerdown', 2, cx + s0, cy));
  const steps = 6;
  for (let i = 1; i <= steps; i += 1) {
    const s = s0 * (1 + (mul - 1) * (i / steps));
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
  const ev = (type, id, x, y) => new PointerEvent(type, {
    pointerId: id, pointerType: 'touch', isPrimary: id === 1,
    clientX: x, clientY: y, bubbles: true, cancelable: true, buttons: 1, pressure: 0.5,
  });
  const t0 = a.__tgt();
  cv.dispatchEvent(ev('pointerdown', 1, cx - 60, cy));
  cv.dispatchEvent(ev('pointerdown', 2, cx + 60, cy));
  const steps = 8;
  for (let i = 1; i <= steps; i += 1) {
    const ddx = dx * (i / steps);
    cv.dispatchEvent(ev('pointermove', 1, cx - 60 + ddx, cy));
    cv.dispatchEvent(ev('pointermove', 2, cx + 60 + ddx, cy));
    await new Promise((res) => requestAnimationFrame(res));
  }
  cv.dispatchEvent(ev('pointerup', 1, cx - 60 + dx, cy));
  cv.dispatchEvent(ev('pointerup', 2, cx + 60 + dx, cy));
  await new Promise((res) => setTimeout(res, 300));    // damping 이 풀릴 때까지
  const t1 = a.__tgt();
  return Math.hypot(t1.x - t0.x, t1.y - t0.y, t1.z - t0.z);
}
"""


def main():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    res = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 1000, 'height': 820}, device_scale_factor=1, has_touch=True)
        page = ctx.new_page()
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=122', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate(BOOT)
        page.evaluate("() => window.__app.__setup()")
        print('zoomSpeed =', page.evaluate("() => window.__app.controls.zoomSpeed"),
              ' panSpeed =', page.evaluate("() => window.__app.controls.panSpeed"),
              ' panGainMax =', page.evaluate("() => window.__app.panGainMax"),
              ' minDistance =', page.evaluate("() => window.__app.controls.minDistance"))

        # ── ① 휠 줌: 1.0m 에서 한 칸씩 당겨 0.15m 까지 ──
        page.evaluate("() => window.__app.__lookAt({x:1.5,y:1.2,z:0}, 1.0)")
        seq = [1.0]
        for _ in range(60):
            page.mouse.move(500, 400)
            page.mouse.wheel(0, -120)
            page.wait_for_timeout(45)
            seq.append(page.evaluate("() => window.__app.__d()"))
            if seq[-1] < 0.15:
                break
        ratios = [round(seq[i] / seq[i - 1], 4) for i in range(1, len(seq))]
        print(f'휠 줌 1.0 → {seq[-1]:.3f}m : {len(ratios)}칸 · 칸당 배율 {ratios[0]:.4f} ~ {ratios[-1]:.4f}')
        res['wheel_in'] = {'start': seq[0], 'end': seq[-1], 'notches': len(ratios),
                           'ratio_first': ratios[0], 'ratio_last': ratios[-1]}
        # 칸당 배율을 거리 구간별로
        buckets = {}
        for i in range(1, len(seq)):
            bkt = '1m+' if seq[i - 1] >= 1.0 else ('0.3~1m' if seq[i - 1] >= 0.3 else ('0.15~0.3' if seq[i - 1] >= 0.15 else '<0.15'))
            buckets.setdefault(bkt, []).append(seq[i] / seq[i - 1])
        for k, v in buckets.items():
            print(f'   {k:9s} 칸당 평균 배율 {sum(v)/len(v):.4f} ({len(v)}칸)')
        res['wheel_buckets'] = {k: round(sum(v) / len(v), 4) for k, v in buckets.items()}

        # ── ② 휠 줌 아웃: 0.15m → 2m ──
        page.evaluate("() => window.__app.__lookAt({x:1.5,y:1.2,z:0}, 0.15)")
        seq2 = [0.15]
        for _ in range(80):
            page.mouse.move(500, 400)
            page.mouse.wheel(0, 120)
            page.wait_for_timeout(45)
            seq2.append(page.evaluate("() => window.__app.__d()"))
            if seq2[-1] > 2.0:
                break
        r2 = [seq2[i] / seq2[i - 1] for i in range(1, len(seq2))]
        print('   줌아웃 수열:', ' '.join(f'{v:.3f}' for v in seq2[:14]))
        print(f'휠 줌아웃 0.15 → {seq2[-1]:.3f}m : {len(r2)}칸 · 칸당 배율 {min(r2):.4f} ~ {max(r2):.4f}')
        res['wheel_out'] = {'end': seq2[-1], 'notches': len(r2), 'ratio_min': round(min(r2), 4), 'ratio_max': round(max(r2), 4)}

        # ── ③ 핀치 ──
        pinch = {}
        for d0 in (1.0, 0.3, 0.15):
            page.evaluate("(d) => window.__app.__lookAt({x:1.5,y:1.2,z:0}, d)", d0)
            page.wait_for_timeout(80)
            before = page.evaluate("() => window.__app.__d()")
            page.evaluate(PINCH, [12, 1.5])
            after = page.evaluate("() => window.__app.__d()")
            pinch[d0] = {'before': round(before, 3), 'after': round(after, 3), 'ratio': round(before / after, 3)}
            print(f'핀치 ×1.5 @ {d0}m : {before:.3f} → {after:.3f}  (배율 {before/after:.3f})')
        res['pinch'] = pinch

        # ── ④ 두 손가락 이동 ──
        pan = {}
        for d0 in (1.0, 0.3, 0.15, 0.08):
            page.evaluate("(d) => window.__app.__lookAt({x:1.5,y:1.2,z:0}, d)", d0)
            page.wait_for_timeout(80)
            moved = page.evaluate(PAN, [120])
            d = page.evaluate("() => window.__app.__d()")
            visH = 2 * d * math.tan(math.radians(48) / 2)
            pan[d0] = {'moved_m': round(moved, 3), 'screen_frac': round(moved / visH, 3)}
            print(f'이동 120px @ {d0:0.2f}m : 월드 {moved:.3f}m = 화면 {moved/visH:.2f}배')
        res['pan'] = pan
        json.dump(res, open(f'{OUT}/diag-zoom-{TAG}.json', 'w'), ensure_ascii=False, indent=1)
        b.close()


if __name__ == '__main__':
    main()
