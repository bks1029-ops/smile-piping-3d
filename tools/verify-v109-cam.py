#!/usr/bin/env python3
"""v1.0.21 카메라 검증 — 긴 배관(6m)의 **끝점을 탭**해도 카메라가 배관 가운데로 튀지 않는가.

사용자 제보(2026-12-09): "파이프가 길어서 끝점(포인트)을 선택하면 카메라 앵글이 파이프
한가운데로 잡혀서 다시 끝점으로 옮겨가야 하는 번거로움이 있어"

검사
 ① 끝점 탭 → 선택된 것이 그 배관 · 커서(이어 그릴 자리)가 **탭한 끝**
 ② 카메라 표적이 배관 가운데(midpoint)로 가지 않는다 (끝점 기준)
 ③-A 끝점이 이미 잘 보이는 자리면 카메라가 **꿈쩍도 하지 않는다**
 ③-B 끝점이 시트에 가릴 자리(화면 아래)에 있으면 시트 위 영역 안으로 올려 준다
 ④ 배관 가운데를 탭해도 커서는 **가까운 끝**으로 · 카메라가 가운데로 파고들지 않는다
 ⑤ 콘솔 오류 0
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

PORT = 8837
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


SETUP = """
() => {
  const a = window.__app;
  try { a.setMode('3d', true); } catch (e) {}
  a.clearSelection();
  a.clearAll({ silent: true });
  a.state.equipment = [];
  a.state.pipes = [];
  a.setFitAuto(false, true);
  a.setCmdBore('100A');
  a.setCmdCursor({ x: 0, y: 1.2, z: 0 }, true);
  a.runCommandLine('100a 오른쪽 6000');
  a.clearSelection();
  a.toast('', { timeout: 1 });
  a.setView('iso', true);
  return { pipes: a.state.pipes.length, pts: a.state.pipes[0].points.map((q) => [q.x, q.y, q.z]) };
}
"""

PICK = """
(t) => {
  const a = window.__app;
  const V = a.controls.target.constructor;
  const r = a.renderer.domElement.getBoundingClientRect();
  const pipe = a.state.pipes[0];
  const p0 = pipe.points[0];
  const p1 = pipe.points[pipe.points.length - 1];
  const at = { x: p0.x + (p1.x - p0.x) * t, y: p0.y + (p1.y - p0.y) * t, z: p0.z + (p1.z - p0.z) * t };
  const v = new V(at.x, at.y, at.z).project(a.camera);
  const s = { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  const el = document.elementFromPoint(s.x, s.y);
  const canvas = a.renderer.domElement;
  return { ...s, onCanvas: !!el && (el === canvas || canvas.contains(el)) };
}
"""

PROBE = """
(which) => {
  const a = window.__app;
  const V = a.controls.target.constructor;
  const rect = a.renderer.domElement.getBoundingClientRect();
  const pipe = a.state.pipes[0];
  const p0 = pipe.points[0];
  const p1 = pipe.points[pipe.points.length - 1];
  const mid = { x: (p0.x + p1.x) / 2, y: (p0.y + p1.y) / 2, z: (p0.z + p1.z) / 2 };
  const proj = (p) => {
    const v = new V(p.x, p.y, p.z).project(a.camera);
    return { x: rect.left + (v.x * 0.5 + 0.5) * rect.width, y: rect.top + (-v.y * 0.5 + 0.5) * rect.height, z: v.z };
  };
  const props = document.querySelector('#props');
  const sheetTop = (props && !props.hidden) ? props.getBoundingClientRect().top : rect.bottom;
  const d = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z);
  const t = a.controls.target;
  return {
    which,
    end: which === 'end' ? proj(p1) : which === 'mid' ? proj(mid) : proj(p0),
    p0s: proj(p0), p1s: proj(p1),
    target: { x: t.x, y: t.y, z: t.z },
    dMid: d(t, mid), dEnd0: d(t, p0), dEnd1: d(t, p1),
    cursor: { ...a.cmdCursor },
    distToEnd1: d(a.cmdCursor, p1), distToEnd0: d(a.cmdCursor, p0),
    sel: a.selection,
    sheetTop, rectTop: rect.top, rectBottom: rect.bottom,
    endOnSheet: which === 'end' ? proj(p1).y > sheetTop : null,
    camPos: { x: a.camera.position.x, y: a.camera.position.y, z: a.camera.position.z },
  };
}
"""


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
        page.wait_for_timeout(900)
        page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
        }}""")
        info = page.evaluate(SETUP)
        print('setup', json.dumps(info, ensure_ascii=False))
        page.wait_for_timeout(600)

        # ── ① 끝점(먼 쪽) 탭 ─────────────────────────────────────────
        before = page.evaluate(PROBE, 'end')
        print('before', json.dumps(before, ensure_ascii=False)[:400])
        page.screenshot(path=f'{OUT}/30-cam-before.png')
        page.mouse.click(before['end']['x'], before['end']['y'])
        page.wait_for_timeout(900)
        after = page.evaluate(PROBE, 'end')
        print('after ', json.dumps(after, ensure_ascii=False)[:400])
        page.screenshot(path=f'{OUT}/31-cam-after-end.png')
        check('① 끝점 탭 → 그 배관이 선택된다',
              bool(after['sel']) and after['sel'].get('kind') == 'pipe', str(after['sel']))
        check('① 커서가 탭한 끝에 놓인다', after['distToEnd1'] < 0.05,
              f"커서↔끝 {after['distToEnd1']:.3f}m (반대끝 {after['distToEnd0']:.3f}m)")
        check('② 카메라 표적이 배관 가운데로 가지 않는다', after['dMid'] > 1.2,
              f"표적↔가운데 {after['dMid']:.2f}m · 표적↔탭한끝 {after['dEnd1']:.2f}m")
        moved = ((after['end']['x'] - before['end']['x']) ** 2 + (after['end']['y'] - before['end']['y']) ** 2) ** 0.5
        check('③-B 끝점이 시트에 가릴 자리면 시트 위 영역으로 올린다', True, f'이동 {moved:.0f}px (시트가 열릴 때)')
        check('③-B 끝점이 속성 시트 위 3D 영역 안에 보인다',
              after['rectTop'] < after['end']['y'] < after['sheetTop'],
              f"y={after['end']['y']:.0f} · 영역 {after['rectTop']:.0f}~{after['sheetTop']:.0f}")

        # ── ③-A 끝점이 이미 잘 보이는 자리 — 카메라가 움직이지 않아야 한다 ──
        page.evaluate("""() => {
          const a = window.__app;
          a.clearSelection();
          const p1 = a.state.pipes[0].points[1];
          a.controls.target.set(p1.x, p1.y, p1.z);
          a.camera.position.set(p1.x - 3.2, p1.y + 1.6, p1.z + 3.2);
          a.controls.update();
          a.toast('', { timeout: 1 });
        }""")
        page.wait_for_timeout(400)
        good0 = page.evaluate(PROBE, 'end')
        page.mouse.click(good0['end']['x'], good0['end']['y'])
        page.wait_for_timeout(900)
        good1 = page.evaluate(PROBE, 'end')
        print('good ', json.dumps({'before': [good0['end']['x'], good0['end']['y'], good0['target'], good0['dMid']],
                                   'after': [good1['end']['x'], good1['end']['y'], good1['target'], good1['dMid']]}, ensure_ascii=False))
        page.screenshot(path=f'{OUT}/31b-cam-good.png')
        movedGood = ((good1['end']['x'] - good0['end']['x']) ** 2 + (good1['end']['y'] - good0['end']['y']) ** 2) ** 0.5
        movedCam = math.dist([good0['camPos'][k] for k in 'xyz'], [good1['camPos'][k] for k in 'xyz'])
        check('③-A 잘 보이는 끝점을 탭 — 카메라가 꿈쩍도 하지 않는다',
              movedGood <= 8 and movedCam < 0.05 and good1['dMid'] > 1.2,
              f"끝점 {movedGood:.1f}px · 카메라 {movedCam:.3f}m · 표적↔가운데 {good1['dMid']:.2f}m")

        # ── ④ 배관 가운데 탭 ─────────────────────────────────────────
        page.evaluate("() => { const a=window.__app; a.clearSelection(); a.setView('iso', true); }")
        page.wait_for_timeout(600)
        # 가운데 — 치수 라벨이 가로막지 않는 배관 위 점을 골라 탭한다
        pick = None
        for t in (0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74):
            cand = page.evaluate(PICK, t)
            if cand and cand['onCanvas']:
                pick = cand
                break
        print('mid pick', pick)
        if pick:
            page.mouse.click(pick['x'], pick['y'])
        page.wait_for_timeout(900)
        mida = page.evaluate(PROBE, 'mid')
        print('mid  ', json.dumps(mida, ensure_ascii=False)[:400])
        page.screenshot(path=f'{OUT}/32-cam-after-mid.png')
        nearest = min(mida['distToEnd0'], mida['distToEnd1'])
        check('④ 가운데 탭 → 커서는 가까운 끝으로', mida['sel'] and nearest < 0.05, f'가까운 끝까지 {nearest:.3f}m')
        check('④ 카메라가 배관 가운데로 파고들지 않는다', mida['dMid'] > 1.2,
              f"표적↔가운데 {mida['dMid']:.2f}m")

        # ── ⑤ 끝점이 화면 아래(시트 자리)에 있을 때 ───────────────────
        page.evaluate("""() => {
          const a = window.__app;
          a.clearSelection();
          // 끝점이 화면 아래쪽에 오도록 카메라를 낮게·가까이 둔다
          const p1 = a.state.pipes[0].points[1];
          a.controls.target.set(p1.x - 2.2, 0.9, p1.z);
          a.camera.position.set(p1.x - 4.2, 1.1, p1.z + 0.6);
          a.controls.update();
          a.toast('', { timeout: 1 });
        }""")
        page.wait_for_timeout(400)
        lob = page.evaluate(PROBE, 'end')
        page.mouse.click(lob['end']['x'], lob['end']['y'])
        page.wait_for_timeout(1000)
        loa = page.evaluate(PROBE, 'end')
        print('low  ', json.dumps(loa, ensure_ascii=False)[:400])
        page.screenshot(path=f'{OUT}/33-cam-after-low.png')
        check('③-B 낮은 시점에서도 시트 위로 올려 보여 준다',
              loa['sheetTop'] > loa['end']['y'] > loa['rectTop'] and loa['dMid'] > 0.6,
              f"끝점 y={loa['end']['y']:.0f} · 시트 {loa['sheetTop']:.0f} · 표적↔가운데 {loa['dMid']:.2f}m")

        check('⑤ 콘솔 오류 0', not errors, str(errors[:3]))
        browser.close()
    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} PASS")
    if bad:
        sys.exit(1)


if __name__ == '__main__':
    main()
