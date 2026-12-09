#!/usr/bin/env python3
"""v1.0.21 검증 — 엘보 코앞까지 다가가도 앞면이 잘리지 않는가 (near 클리핑).

제보: "이거 왜 끊어져 보여?" — 카메라가 엘보 10cm 안쪽을 지날 때 near(0.1) 클리핑으로
앞면이 반달 모양으로 잘려 속이 뚫려 보임.  수정: camera.near 0.1 → 0.01.

검사
 ① camera.near = 0.01 · far = 400
 ② 엘보 바로 앞 6cm에서 본 화면 — 화면 가운데(엘보 몸통)가 **배경색이 아니라 금속색**으로 채워진다
    (클리핑되면 배경/구멍이 보인다)
 ③ 콘솔 오류 0 · 스크린샷
  (참고: 같은 자리를 near=0.1 로 되돌린 화면도 함께 찍어 둔다 — 61-near-old-*.png)
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8840
ROOT = '/workspace/projects/smile-piping-3d'
VER = sys.argv[1] if len(sys.argv) > 1 else '109'
OUT = f'/workspace/shots-v{VER}'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


# 엘보 하나 + 배관, 카메라를 엘보 곡관 **바로 앞**에 둔다
SETUP = """
(dz) => {
  const a = window.__app;
  try { a.setMode('3d', true); } catch (e) {}
  a.clearSelection();
  a.clearAll({ silent: true });
  a.state.equipment = [];
  a.state.pipes = [];
  a.setFitAuto(false, true);
  a.setCmdBore('100A');
  a.setCmdCursor({ x: 0, y: 1.2, z: 0 }, true);
  a.runCommandLine('100a 오른쪽 1000');
  a.runCommandLine('위로 500');
  a.toast('', { timeout: 1 });
  const el = a.state.equipment.find((e) => e.type === 'elbow');
  // 곡관 45° 지점의 관 중심 (중심에서 반지름 R 만큼 135°)
  // 곡관의 곡률 중심 — 여기서 관 안쪽 면이 R − r(약 9.5cm) 만큼 떨어져 있다
  const R = 0.1524;
  const cx = el.x - R;                     // 곡률 중심
  const cy = el.y + R;
  const bx = cx + R * Math.SQRT1_2;         // 곡관 45° 지점(관 중심)
  const by = cy - R * Math.SQRT1_2;
  // 곡률 중심에서 곡관 쪽으로 dz 만큼 들어간 자리에서 곡관을 본다
  const ux = (bx - cx) / R, uy = (by - cy) / R;
  a.controls.target.set(cx, cy, 0);
  a.camera.position.set(cx + ux * dz, cy + uy * dz, 0);
  a.controls.update();
  a.toast('', { timeout: 1 });
  return { near: a.camera.near, far: a.camera.far, elbow: { x: el.x, y: el.y, z: el.z }, at: [cx, cy] };
}
"""


def set_near(page, v):
    page.evaluate("(v) => { const a = window.__app; a.camera.near = v; a.camera.updateProjectionMatrix(); }", v)


def center_rgb(path):
    """스크린샷 가운데 픽셀 색 (배경 0x0d1014 = (13,16,20))"""
    from PIL import Image
    im = Image.open(path).convert('RGB')
    return im.getpixel((im.width // 2, im.height // 2))


def main():
    os.makedirs(OUT, exist_ok=True)
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(1000)
        page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
        }}""")
        st = page.evaluate(SETUP, 0.09)
        print('setup', json.dumps(st, ensure_ascii=False))
        check('① camera.near = 0.01 · far = 400', abs(st['near'] - 0.01) < 1e-9 and abs(st['far'] - 400) < 1e-9,
              f"near {st['near']} · far {st['far']}")
        # 관 바로 앞 여러 거리에서 — ① 수정값에서는 모두 관이 보인다 ② 예전 near(0.1)에서는 잘린다
        clipped_old = []
        broken_new = []
        for dz in (0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12):
            page.evaluate(SETUP, dz)
            set_near(page, 0.01)
            page.wait_for_timeout(280)
            path = f'{OUT}/60-near-fixed-{int(dz * 100)}.png'
            page.screenshot(path=path)
            rgb = center_rgb(path)
            if all(abs(v - w0) < 14 for v, w0 in zip(rgb, (13, 16, 20))):
                broken_new.append((dz, rgb))
            set_near(page, 0.1)
            page.wait_for_timeout(280)
            path2 = f'{OUT}/61-near-old-{int(dz * 100)}.png'
            page.screenshot(path=path2)
            rgb2 = center_rgb(path2)
            if all(abs(v - w0) < 14 for v, w0 in zip(rgb2, (13, 16, 20))):
                clipped_old.append((dz, rgb2))
            print(f'dz={dz:.2f} near0.01={rgb} near0.1={rgb2}')
        page.evaluate(SETUP, 0.09)
        set_near(page, 0.01)
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/62-near-fixed.png')
        set_near(page, 0.1)
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/63-near-old.png')
        set_near(page, 0.01)
        check('② 수정값(near=0.01)에서는 관 바로 앞에서도 앞면이 잘리지 않는다', not broken_new,
              f'뚫린 거리 {broken_new}')
        check('③ 콘솔 오류 0', not errors, str(errors[:3]))
        browser.close()
    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} PASS")
    if bad:
        sys.exit(1)


if __name__ == '__main__':
    main()
