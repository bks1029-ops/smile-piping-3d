#!/usr/bin/env python3
"""v122 — 2D/ISO 엘보 모서리 '갈고리·꼬임' 원인 추적(작업용).

최소 장면(수직관 → 엘보 → 수평관)을 2D 우대각으로 그려, 모서리 근처 prim 을 모두 찍는다.
"""
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8890
ROOT = '/workspace/projects/smile-piping-3d'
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
  a.__dxf = await import('./js/dxf.js?v=122');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  const S = a.__store;
  const V = (x, y, z) => ({ x, y, z });
  a.__simple = () => {
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null; a.focusView = null;
    const t1 = V(0, 1, 0), t2 = V(0, 1, 1);          // 수직(아래→위) → 앞(+Z)
    const face = S.elbowDims('elbow', '50A').face;
    const c = V(0 + t1.x * face, 1 + t1.y * face, 0 + t1.z * face);
    const e = S.makeEquipment('elbow', {
      bore: '50A', x: c.x, y: c.y, z: c.z,
      inDir: [-t1.x, -t1.y, -t1.z], outDir: [t2.x, t2.y, t2.z],
    });
    a.state.equipment.push(e);
    const faces = S.equipConnectFaces(e) || [];
    const A = (faces.find((f) => f.nid === 'legA') || faces[0]).tip;
    const B = (faces.find((f) => f.nid === 'legB') || faces[1]).tip;
    a.state.pipes.push(S.makePipe({ bore: '50A', points: [V(0, 0.4, 0), A] }));
    a.state.pipes.push(S.makePipe({ bore: '50A', points: [B, V(0, 1 + face, 1.2)] }));
    a.rebuild();
    return { elbow: { x: c.x, y: c.y, z: c.z }, A, B };
  };
  return true;
}
"""

DUMP = r"""
([view]) => {
  const a = window.__app, dxf = a.__dxf;
  const r = dxf.buildPlan(a.state, { view });
  return (r.prims || []).map((p) => ({ k: p.k, layer: p.layer, pts: p.pts || null, a: p.a || null, b: p.b || null, c: p.c || null, r: p.r || null, s: p.s || null, thin: !!p.thin, dash: !!p.dash }));
}
"""


def main():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 430, 'height': 900}, device_scale_factor=2)
        page = ctx.new_page()
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=122', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate(BOOT)
        print('scene:', page.evaluate("() => window.__app.__simple()"))
        for view in ['iso-r', 'top']:
            prims = page.evaluate(DUMP, [view])
            print(f'── {view} — prim {len(prims)}개')
            for p in prims:
                pts = p['pts'] or ([p['a'], p['b']] if p['a'] else [])
                if p['c']:
                    pts = [[p['c'][0] - p['r'], p['c'][1] - p['r']], [p['c'][0] + p['r'], p['c'][1] + p['r']]]
                flat = ' '.join(f'({q[0]:.3f},{q[1]:.3f})' for q in pts)
                print(f"   {p['k']} {p['layer']:10s}{' thin' if p['thin'] else ''}{' dash' if p['dash'] else ''} {flat[:110]}")
            json.dump(prims, open(f'{OUT}/diag-corner-{view}.json', 'w'), ensure_ascii=False)
            page.evaluate("(m) => window.__app.setMode('plan', true)", 'plan')
            page.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", view)
            page.wait_for_timeout(500)
            page.locator('#canvas2d').screenshot(path=f'{OUT}/corner-{view}.png')
            page.evaluate("() => window.__app.setMode('3d', true)")
        b.close()


if __name__ == '__main__':
    main()
