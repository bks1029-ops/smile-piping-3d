#!/usr/bin/env python3
"""v95 미리보기 — 계기(압력계·온도계)·단조밸브·안전밸브 토출 연결을 실제 브라우저로 그려 캡처."""
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8791
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = '95'

FRAME = """() => {
  const a = window.__app;
  const T = a.__THREE;
  const box = new T.Box3();
  a.root.traverse((o) => { if (o.isMesh && o.visible) box.expandByObject(o); });
  if (box.isEmpty()) return;
  const c = box.getCenter(new T.Vector3());
  const size = box.getSize(new T.Vector3());
  const d = Math.max(1.6, Math.max(size.x, size.y, size.z) * 1.9 + 0.9);
  a.camAnim = null;
  a.camera.position.set(c.x + d * 0.55, c.y + d * 0.38, c.z + d * 0.78);
  a.controls.target.set(c.x, c.y, c.z);
  a.controls.update();
  a.camera.updateMatrixWorld();
  a.scene.traverse((o) => { if (o.isSprite) o.visible = false; });
}"""

CLOSE = """(p) => {
  // 특정 장비 하나를 화면 가득 — 다이얼 형상을 눈으로 보기 위한 확대
  const a = window.__app;
  const T = a.__THREE;
  const e = a.state.equipment.find((x) => x.id === p.id) || a.state.equipment[p.idx || 0];
  const box = new T.Box3();
  const obj = a.findObject({ kind: 'equipment', id: e.id });
  box.setFromObject(obj);
  const c = box.getCenter(new T.Vector3());
  const size = box.getSize(new T.Vector3());
  const d = Math.max(0.55, Math.max(size.x, size.y, size.z) * 2.3 + 0.35);
  a.camAnim = null;
  a.camera.position.set(c.x + d * (p.dx || 0.65), c.y + d * (p.dy || 0.35), c.z + d * (p.dz || 0.85));
  a.controls.target.set(c.x, c.y, c.z);
  a.controls.update();
  a.camera.updateMatrixWorld();
  a.scene.traverse((o) => { if (o.isSprite) o.visible = false; });
}"""


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def dismiss(page):
    for _ in range(3):
        if page.evaluate("() => !document.querySelector('#modalRoot').hidden"):
            page.evaluate("""() => { const btns = [...document.querySelectorAll('#modalActions button')];
              const x = btns.find((q) => /건너뛰기|나중에/.test(q.textContent)) || btns[0]; if (x) x.click(); }""")
            page.wait_for_timeout(250)
        else:
            return


def main():
    srv = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True)
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(900)
        page.evaluate("""async () => { const a = window.__app;
          a.__THREE = await import('three');
          a.__store = await import('./js/store.js?v=95'); }""")
        dismiss(page)

        # (A. 계기 — 헤드 회전 비교는 tools/verify-v95.py 가 preview-v95-gauge-thermo.png 로 낸다)

        # ── B. 단조밸브 (게이트 · 볼) ─────────────────────────────────
        page.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0.6, z: 0}, true); a.setCmdBore('80A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('80a 오른쪽 400');
          a.runCommandLine('게이트밸브');
          a.runCommandLine('400');
          a.runCommandLine('볼밸브');
          a.clearSelection(); }""")
        page.wait_for_timeout(600)
        page.evaluate("""() => { const a = window.__app;
          a.state.equipment.forEach((e) => { if (e.type === 'valve' || e.type === 'ball') e.conn = 'forged'; });
          a.rebuild(); }""")
        page.wait_for_timeout(500)
        page.evaluate(FRAME)
        page.wait_for_timeout(400)
        page.screenshot(path=os.path.join(ROOT, 'preview-v95-forged.png'))
        page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.find((x) => x.type === 'valve');
          const T = a.__THREE; const box = new T.Box3().setFromObject(a.findObject({kind:'equipment', id: e.id}));
          const c = box.getCenter(new T.Vector3());
          a.camAnim = null;
          a.camera.position.set(c.x + 0.55, c.y + 0.28, c.z + 0.62);
          a.controls.target.set(c.x, c.y, c.z); a.controls.update(); a.camera.updateMatrixWorld(); }""")
        page.wait_for_timeout(400)
        page.screenshot(path=os.path.join(ROOT, 'tmp-v95-forged-close.png'))

        # ── C. 안전밸브 토출 → 50A 배관 ───────────────────────────────
        page.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0.1, z: 0}, true); a.setCmdBore('50A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('50a 위로 500');
          a.runCommandLine('안전밸브');
          a.clearSelection(); }""")
        page.wait_for_timeout(600)
        page.evaluate("""() => { const a = window.__app; const st = a.__store;
          const e = a.state.equipment.find((x) => x.type === 'safety_valve');
          const out = st.equipConnectFaces(e).find((f) => f.nid === 'outlet');
          a.setCmdCursor({x: out.tip.x, y: out.tip.y, z: out.tip.z}, true);
          a.lastDirV = { x: out.axis.x, y: out.axis.y, z: out.axis.z };
          a.runCommandLine('50a 오른쪽 700');
          a.clearSelection(); }""")
        page.wait_for_timeout(600)
        page.evaluate(FRAME)
        page.wait_for_timeout(400)
        page.screenshot(path=os.path.join(ROOT, 'preview-v95-safety-out.png'))

        # ── D. 390×844 모바일 UI ─────────────────────────────────────
        page.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0.1, z: 0}, true);
          a.lastDirV = null; a.pending = null;
          a.runCommandLine('100a 위로 1500');
          const p = a.state.pipes[0]; a.select('pipe', p.id);
          a.insertGaugeOnPipe(800, 'gauge');
          a.clearSelection(); }""")
        page.wait_for_timeout(500)
        page.evaluate(FRAME)
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(ROOT, 'preview-v95-mobile.png'))
        # 속성창 — 헤드 회전 버튼 보이기
        page.evaluate("""() => { const a = window.__app;
          const g = a.state.equipment.find((e) => e.type === 'gauge');
          a.select('equipment', g.id); }""")
        page.wait_for_timeout(600)
        page.screenshot(path=os.path.join(ROOT, 'preview-v95-props.png'))

        print('ERRORS:', json.dumps(errs[:8], ensure_ascii=False))
        b.close()


if __name__ == '__main__':
    main()
