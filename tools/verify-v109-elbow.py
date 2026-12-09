#!/usr/bin/env python3
"""v1.0.21 검증 — 엘보 끝면에 붙인 부속의 **방향**.

사용자 제보: "레듀샤가 방향을 못잡아" — 수직 아래로 꺾인 90° 엘보의 아래 출구면에
레듀샤를 이어 붙였는데 아래([0,-1,0])로 서지 않고 수평으로 누워 엘보 옆으로 튀어나옴.

원인: store.js `equipPorts()`에 elbow가 빠져 `portNearCursor()`가 엘보 끝면을 못 찾았고,
`addFittingAtCursor()`가 이전 진행 방향(inlineDirAtCursor)으로 부속을 눕혔다.

검사
 ① `100a 오른쪽 1000` → `엘보 아래` → `100x50 레듀샤`
    · 레듀샤 dir = [0,-1,0] · 큰 면(faceA) = 엘보 출구 면 · 몸통이 면 아래로 · 커서는 그 아래 끝
 ② 엘보 아래 출구에 볼밸브·티·니쁠도 같은 방향으로 앉는다
 ③ 위로 꺾인 엘보(`엘보 위로`) 아래·위 방향도 그대로
 ④ 회귀: 수평 배관 끝에 붙인 레듀샤는 수평 방향 유지 · `equipPorts(엘보)` = 2면(입구·출구)
 ⑤ 콘솔 오류 0 · 스크린샷
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8838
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


CASE = """
(arg) => {
  const a = window.__app;
  const store = a.__store;
  try { a.setMode('3d', true); } catch (e) {}
  a.clearSelection();
  a.clearAll({ silent: true });
  a.state.equipment = [];
  a.state.pipes = [];
  a.setFitAuto(false, true);
  a.setCmdBore('100A');
  a.setCmdCursor({ x: 0, y: 1.2, z: 0 }, true);
  a.runCommandLine(arg.pipe || '100a 오른쪽 1000');
  a.runCommandLine(arg.elbow);                     // 엘보 방향
  const el = a.state.equipment.find((e) => e.type === 'elbow' || e.type === 'elbow45');
  const faceB = el ? (store.equipConnectFaces(el).find((f) => f.nid === 'legB')) : null;
  const ports = el ? store.equipPorts(el).length : 0;
  const curBefore = { ...a.cmdCursor };
  a.runCommandLine(arg.fitting);                   // 엘보 면에 붙일 부속
  const fit = a.state.equipment.filter((e) => e.type !== 'elbow' && e.type !== 'elbow45')[0];
  const faces = fit ? (store.equipConnectFaces(fit) || []).map((f) => ({ nid: f.nid, tip: [f.tip.x, f.tip.y, f.tip.z] })) : [];
  const axisOf = (() => {
    if (!fit) return null;
    if (Array.isArray(fit.dir)) {
      const l = Math.hypot(...fit.dir) || 1;
      return fit.dir.map((v) => Math.round((v / l) * 1000) / 1000);
    }
    const ax = store.equipFlowAxis(fit);
    return [ax.x, ax.y, ax.z].map((v) => Math.round(v * 1000) / 1000);
  })();
  return {
    case: arg.name,
    elbow: el ? { x: el.x, y: el.y, z: el.z, outDir: el.outDir, faceB: faceB ? [faceB.tip.x, faceB.tip.y, faceB.tip.z] : null } : null,
    ports,
    curBefore,
    fit: fit ? { type: fit.type, x: fit.x, y: fit.y, z: fit.z, dir: fit.dir, w: fit.w, faces } : null,
    axis: axisOf,
    cursor: { ...a.cmdCursor },
    toast: (document.querySelector('#toast') || {}).textContent,
  };
}
"""

AX = {
    'down': [0, -1, 0],
    'up': [0, 1, 0],
    'right': [1, 0, 0],
}


def near3(v, w, tol=0.04):
    return all(abs(a - b) <= tol for a, b in zip(v, w))


def shot(page, path, view='iso'):
    page.evaluate("(v) => { const a = window.__app; try { a.toast('', { timeout: 1 }); } catch (e) {} a.setView(v, true); }", view)
    page.wait_for_timeout(500)
    page.screenshot(path=path)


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

        # ── ① 엘보 아래 + 레듀샤 ─────────────────────────────────────
        r1 = page.evaluate(CASE, {'name': 'elbow-down-reducer', 'elbow': '엘보 아래', 'fitting': '100x50 레듀샤'})
        print(json.dumps(r1, ensure_ascii=False)[:700])
        check('① 엘보 아래 출구 레듀샤 — dir = [0,-1,0]', r1['axis'] is not None and near3(r1['axis'], AX['down'], 0.001),
              f"axis {r1['axis']}")
        check('① 레듀샤 큰 면 = 엘보 출구 면', bool(r1['fit']) and r1['fit']['faces'][0]['nid'] == 'faceA'
              and near3(r1['fit']['faces'][0]['tip'], r1['elbow']['faceB'], 0.01),
              f"레듀샤 faceA {r1['fit']['faces'][0]['tip'] if r1['fit'] else None} · 엘보 면 {r1['elbow']['faceB']}")
        check('① 레듀샤 몸통이 엘보 면 아래로 선다', bool(r1['fit'])
              and r1['fit']['faces'][1]['tip'][1] < r1['fit']['faces'][0]['tip'][1] - 0.05
              and abs(r1['fit']['faces'][1]['tip'][0] - r1['fit']['faces'][0]['tip'][0]) < 0.005,
              f"faces {r1['fit']['faces'] if r1['fit'] else None}")
        check('① 커서가 레듀샤 아래 끝으로', bool(r1['fit']) and r1['cursor']['y'] < r1['fit']['faces'][0]['tip'][1] - 0.05
              and abs(r1['cursor']['x'] - r1['fit']['faces'][0]['tip'][0]) < 0.005, str(r1['cursor']))
        check('④ equipPorts(엘보) = 입구·출구 두 면', r1['ports'] == 2, str(r1['ports']))
        shot(page, f'{OUT}/40-elbow-down-reducer.png', 'front')
        shot(page, f'{OUT}/40b-elbow-down-reducer-iso.png', 'iso')

        # ── ② 엘보 아래 + 볼밸브 / 티 / 니쁠 ───────────────────────────
        for name, cmd, typ in (('valve', '100a 볼밸브', 'ball'), ('tee', '100a 티', 'tee'), ('nipple', '100a 니쁠', 'nipple')):
            r = page.evaluate(CASE, {'name': 'elbow-down-' + name, 'elbow': '엘보 아래', 'fitting': cmd})
            ok = r['axis'] is not None and near3(r['axis'], AX['down'], 0.001)
            check(f'② 엘보 아래 출구 {name} — 수직 아래 방향', ok, f"axis {r['axis']} · {r['fit']['type'] if r['fit'] else None}")
            if name == 'valve':
                shot(page, f'{OUT}/41-elbow-down-valve.png', 'front')

        # ── ③ 위로 꺾인 엘보 ─────────────────────────────────────────
        r3 = page.evaluate(CASE, {'name': 'elbow-up-reducer', 'elbow': '엘보 위로', 'fitting': '100x50 레듀샤'})
        check('③ 엘보 위로 출구 레듀샤 — dir = [0,1,0]', r3['axis'] is not None and near3(r3['axis'], AX['up'], 0.001),
              f"axis {r3['axis']}")
        shot(page, f'{OUT}/42-elbow-up-reducer.png', 'front')

        # ── ④ 회귀: 수평 배관 끝 레듀샤 ───────────────────────────────
        r4 = page.evaluate(CASE, {'name': 'pipe-end-reducer', 'elbow': '', 'fitting': '100x50 레듀샤'})
        check('④ 수평 배관 끝 레듀샤 — 수평 방향 유지',
              r4['axis'] is not None and abs(r4['axis'][1]) < 0.001 and abs(abs(r4['axis'][0]) - 1) < 0.001,
              f"axis {r4['axis']}")

        # ── ⑤ P&ID·2D에서도 엘보 아래 레듀샤가 수직으로 ─────────────────
        geo = page.evaluate("""() => {
          const a = window.__app;
          const dxf = a.__dxf;
          const rd = a.state.equipment.find((e) => e.type === 'reducer');
          const pidTop = dxf.buildPid(a.state, { view: 'top', dimAll: false });
          const planFront = dxf.buildPlan(a.state, { view: 'front', dimAll: false });
          const near = (p, z) => {
            const pts = p.k === 'l' ? [p.a, p.b] : p.k === 'c' || p.k === 'a' ? [p.c] : (p.pts || []);
            return pts.some((q) => Math.abs(q[1] - z) < 0.4);
          };
          return {
            pidFitting: pidTop.prims.filter((p) => p.layer === 'FITTING' && near(p, rd.z)).length,
            planFront: planFront.prims.length,
          };
        }""")
        check('⑤ P&ID에서도 레듀샤 기호가 그려진다', geo['pidFitting'] >= 3, json.dumps(geo))
        check('⑤ 콘솔 오류 0', not errors, str(errors[:3]))
        browser.close()
    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} PASS")
    if bad:
        sys.exit(1)


if __name__ == '__main__':
    main()
