#!/usr/bin/env python3
"""v129 진단 — 확대·축소·파고들기·화면 이동 실측(개발용)."""
import functools
import http.server
import json
import math
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8934
ROOT = '/workspace/projects/smile-piping-3d'

SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=128');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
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
  a.__cam = () => ({ p: a.camera.position.toArray().map((v) => +v.toFixed(4)),
                     t: a.controls.target.toArray().map((v) => +v.toFixed(4)), d: +a.__d().toFixed(4) });
  // 영상 그대로 — 앞에 주황 배관 하나, 뒤쪽에 회색 배관·열교환기
  a.__scene = () => {
    a.__clear();
    const S = a.__store;
    a.state.pipes.push(S.makePipe({ bore: '100A', color: '#f59e0b',
      points: [{ x: -3, y: 1.2, z: 0 }, { x: 3, y: 1.2, z: 0 }] }));
    a.state.pipes.push(S.makePipe({ bore: '50A',
      points: [{ x: 0, y: 1.1, z: -4 }, { x: 0, y: 1.1, z: 4 }] }));
    a.state.equipment.push(S.makeEquipment('hx', { x: 0, y: 0.9, z: -2.2 }));
    a.rebuild();
  };
  // 진단 — settle·anchor 가 언제 불렸는지
  window.__log = [];
  const wrap = (name) => {
    const orig = a[name].bind(a);
    a[name] = function (...args) {
      const d0 = a.__d();
      const t0 = a.controls.target.clone();
      const r = orig(...args);
      window.__log.push({ f: name, d0: +d0.toFixed(4), d1: +a.__d().toFixed(4),
        t0: t0.toArray().map((v) => +v.toFixed(3)),
        t1: a.controls.target.toArray().map((v) => +v.toFixed(3)) });
      return r;
    };
  };
  wrap('settleOrbitTarget');
  wrap('anchorOrbitTarget');
  return true;
}
"""


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'])
        p = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
        errs = []
        p.on('pageerror', lambda e: errs.append(str(e)))
        p.on('console', lambda m: errs.append('console.error: ' + m.text) if m.type == 'error' else None)
        p.goto(f'http://127.0.0.1:{PORT}/index.html?v=128')
        p.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=30000)
        p.wait_for_timeout(1500)
        p.evaluate(SETUP)
        print('setup ok')
        p.evaluate('() => window.__app.__scene()')
        # 앞 배관을 정면으로 보는 시점 — 2m 앞
        p.evaluate("""() => { const a = window.__app; a.__lookAt({x:0,y:1.2,z:0}, 2.0);
          a.camera.position.set(0, 1.2, 2.0); a.controls.target.set(0, 1.2, 0);
          a.camera.lookAt(a.controls.target); a.controls.update(); a._orbitD = a.__d(); }""")
        cv = p.evaluate('() => { const r = window.__app.renderer.domElement.getBoundingClientRect(); return {x: r.left + r.width/2, y: r.top + r.height/2}; }')
        seq = [p.evaluate('() => window.__app.__cam()')]
        for i in range(40):
            p.mouse.move(cv['x'], cv['y'])
            p.mouse.wheel(0, -120)
            p.wait_for_timeout(60)
            seq.append(p.evaluate('() => window.__app.__cam()'))
        print('=== 줌인 (휠 40칸) ===')
        prev = None
        for i, s in enumerate(seq):
            if prev:
                print(i, 'd=%.4f' % s['d'], 'Δ=%.4f' % (prev['d'] - s['d']),
                      'cam=%s tgt=%s' % (s['p'], s['t']))
            else:
                print(i, 'd=%.4f' % s['d'], 'cam=%s tgt=%s' % (s['p'], s['t']))
            prev = s
        # 줌아웃
        seq2 = [p.evaluate('() => window.__app.__cam()')]
        for i in range(30):
            p.mouse.move(cv['x'], cv['y'])
            p.mouse.wheel(0, 120)
            p.wait_for_timeout(60)
            seq2.append(p.evaluate('() => window.__app.__cam()'))
        print('=== 줌아웃 ===')
        prev = None
        for i, s in enumerate(seq2):
            if prev:
                print(i, 'd=%.4f' % s['d'], 'Δ=%+.4f' % (prev['d'] - s['d']), 'tgt=%s' % (s['t'],))
            else:
                print(i, 'd=%.4f' % s['d'])
            prev = s
        for it in p.evaluate('() => window.__log').__iter__():
            print(it)
        print('errors:', errs[:5])
        b.close()
    httpd.shutdown()


main()
