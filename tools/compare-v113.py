#!/usr/bin/env python3
"""v113 전/후 비교 — 사용자 캡처 34165와 같은 배관(티·레듀샤·엘보·게이트밸브)을 v112·v113으로 같은 자리에서 촬영.

/workspace/v112-tree (git worktree, 웹 v112)와 현재 작업트리(v113)를 나란히 띄워 같은 장면을 찍는다.
"""
import functools
import http.server
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

CUR = '/workspace/projects/smile-piping-3d'
OLD = '/workspace/v112-tree'
OUT = '/workspace/shots-v113'
os.makedirs(OUT, exist_ok=True)

SCENE = r"""
async (ver) => {
  const a = window.__app;
  const S = await import('./js/store.js?v=' + ver);
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  a.state.equipment.length = 0;
  a.state.pipes.length = 0;
  const eq = (type, o) => { const s = S.makeEquipment(type, o); a.state.equipment.push(s); return s; };
  const pipe = (name, bore, pts) => { a.state.pipes.push(S.makePipe({ name, bore, points: pts })); };
  const faces = (s) => S.equipConnectFaces(s);
  const y = 1.0;
  // 본관 100A — 티의 직진 양 끝에서 끊어 그린다(티 몸통을 배관이 관통하지 않게)
  const tee = eq('tee', { name: 'T-1 티', x: 2.6, y, z: 0, bore1: '100A', bore2: '100A', dir: [1, 0, 0], conn: 'none' });
  const tf = faces(tee);
  const br = tf.find((f) => f.nid === 'branch');
  const runA = tf.find((f) => f.nid === 'runA');
  const runB = tf.find((f) => f.nid === 'runB');
  pipe('배관-M1', '100A', [{ x: 0.2, y, z: 0 }, runA.tip]);
  pipe('배관-M2', '100A', [runB.tip, { x: 4.6, y, z: 0 }]);
  // 본관 위 티(100A) → 위로 50A 레듀샤 → 엘보 → 게이트밸브 → 엘보
  const rd = S.reducerDims('100A', '50A');
  const red = eq('reducer', { name: 'R-1 레듀샤', x: br.tip.x, y: br.tip.y + rd.w / 2, z: br.tip.z, bore1: '100A', bore2: '50A', dir: [0, 1, 0], conn: 'none' });
  const rf = faces(red);
  const top = rf.find((f) => f.nid === 'faceB');
  const el = eq('elbow', { name: 'EL-1 90° 엘보', x: top.tip.x, y: top.tip.y + S.elbowDims('elbow', '50A').face, z: top.tip.z, bore: '50A', bore1: '50A', conn: 'none', inDir: [0, -1, 0], outDir: [1, 0, 0] });
  const ef = faces(el);
  const out = ef.find((f) => f.nid === 'legB');
  const v = eq('valve', { name: '게이트밸브-1', x: out.tip.x + 0.07 + 0.14, y: out.tip.y, z: out.tip.z, bore: '50A', bore1: '50A', dir: [1, 0, 0], conn: 'flange' });
  const vf = faces(v);
  const vin = vf.find((f) => f.tip.x < v.x);
  pipe('배관-V1', '50A', [out.tip, vin.tip]);
  const vout = vf.find((f) => f.tip.x > v.x);
  const el2 = eq('elbow', { name: 'EL-2 90° 엘보', x: vout.tip.x + S.elbowDims('elbow', '50A').face, y: vout.tip.y, z: vout.tip.z, bore: '50A', bore1: '50A', conn: 'none', inDir: [-1, 0, 0], outDir: [0, -1, 0] });
  const e2f = faces(el2);
  const e2a = e2f.find((f) => f.nid === 'legA');
  pipe('배관-V2', '50A', [vout.tip, e2a.tip]);
  a.rebuild();
  const dw = document.querySelector('#drawer');
  if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  const pr = document.querySelector('#props');
  if (pr) { pr.style.display = 'none'; pr.hidden = true; }
  a.selection = null;
  a.renderProps();
  a.camAnim = null;
  a.controls.minDistance = 0.05;
  window.dispatchEvent(new Event('resize'));
  return { eq: a.state.equipment.map((e) => e.name), pipes: a.state.pipes.length };
}
"""

VIEWS = {
    'user': "()=>{const a=window.__app;a.camera.position.set(3.35,1.75,1.55);a.controls.target.set(2.55,1.05,0);a.controls.update();}",
    'close': "()=>{const a=window.__app;a.camera.position.set(2.95,1.45,0.62);a.controls.target.set(2.6,1.15,0);a.controls.update();}",
}


LINK_SCENE = r"""
async (ver) => {
  const a = window.__app;
  const S = await import('./js/store.js?v=' + ver);
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  a.state.equipment.length = 0;
  a.state.pipes.length = 0;
  const y = 0.5;
  const v = S.makeEquipment('valve', { name: '게이트밸브-1', x: 2.0, y, z: 0, bore: '50A', bore1: '50A', dir: [1, 0, 0], conn: 'flange' });
  a.state.equipment.push(v);
  const f = S.equipConnectFaces(v);
  const lb = f.find((x) => x.tip.x < v.x);
  const rb = f.find((x) => x.tip.x > v.x);
  a.state.pipes.push(S.makePipe({ name: '배관-A1', bore: '50A', points: [lb.tip, { x: 0.4, y, z: 0 }] }));
  a.state.pipes.push(S.makePipe({ name: '배관-A2', bore: '50A', points: [rb.tip, { x: 3.6, y, z: 0 }] }));
  a.state.pipes.push(S.makePipe({ name: '배관-A3분기', bore: '50A', points: [{ x: 1.2, y, z: 0 }, { x: 1.2, y: y + 0.8, z: 0 }] }));
  a.state.pipes.push(S.makePipe({ name: '배관-B1', bore: '50A', points: [{ x: 0.4, y, z: 0.14 }, { x: 3.6, y, z: 0.14 }] }));
  const e2 = S.makeEquipment('elbow', { name: 'EL-2 90° 엘보', x: 3.6, y, z: 0.14, bore: '50A', bore1: '50A', conn: 'none', inDir: [-1, 0, 0], outDir: [0, 1, 0] });
  a.state.equipment.push(e2);
  const fe = S.equipConnectFaces(e2);
  const legB = fe.find((x) => x.nid === 'legB') || fe[1];
  a.state.pipes.push(S.makePipe({ name: '배관-B2', bore: '50A', points: [legB.tip, { x: legB.tip.x, y: legB.tip.y + 0.6, z: legB.tip.z }] }));
  a.rebuild();
  const dw = document.querySelector('#drawer');
  if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  a.selection = { kind: 'equipment', id: v.id };
  a.multiSel = [];
  a.multiMode = false;
  a.linkAllConnected();
  a.camAnim = null;
  a.controls.minDistance = 0.05;
  a.camera.position.set(2.0, 2.4, 1.5);
  a.controls.target.set(2.0, 0.5, 0.07);
  a.controls.update();
  const names = a.selectionList().map((x) => {
    const sp = a.specOf ? a.specOf({ kind: x.kind, id: x.id }) : null;
    return (sp && sp.name) || x.id;
  });
  return { n: a.selectionList().length, names };
}
"""


class Q(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()


def serve(root, port):
    os.chdir(root)
    srv = Q(('127.0.0.1', port), functools.partial(H, directory=root))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def shot(pw, url, ver, tag):
    b = pw.chromium.launch()
    p = b.new_page(viewport={'width': 900, 'height': 760}, device_scale_factor=2)
    errs = []
    p.on('pageerror', lambda e: errs.append(str(e)))
    p.goto(url, wait_until='networkidle')
    p.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
    p.reload(wait_until='networkidle')
    p.wait_for_timeout(500)
    info = p.evaluate(SCENE, ver)
    p.wait_for_timeout(500)
    for name, js in VIEWS.items():
        p.evaluate(js)
        p.wait_for_timeout(450)
        p.screenshot(path=f'{OUT}/cmp-{tag}-{name}.png')
    print(tag, ver, info, '오류', errs[:2])
    b.close()


def main():
    a = serve(CUR, 8911)
    b = serve(OLD, 8912)
    with sync_playwright() as pw:
        shot(pw, 'http://127.0.0.1:8912/index.html?v=112', '112', 'before')
        shot(pw, 'http://127.0.0.1:8911/index.html?v=113', '113', 'after')
        for url, ver, tag in (('http://127.0.0.1:8912/index.html?v=112', '112', 'before'),
                              ('http://127.0.0.1:8911/index.html?v=113', '113', 'after')):
            b2 = pw.chromium.launch()
            pp = b2.new_page(viewport={'width': 900, 'height': 760}, device_scale_factor=2)
            pp.goto(url, wait_until='networkidle')
            pp.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
            pp.reload(wait_until='networkidle')
            pp.wait_for_timeout(500)
            r = pp.evaluate(LINK_SCENE, ver)
            pp.wait_for_timeout(500)
            pp.screenshot(path=f'{OUT}/cmp-{tag}-link.png')
            print(tag, ver, '연결된 것 모두 →', r['n'], r['names'])
            b2.close()
    a.shutdown()
    b.shutdown()


if __name__ == '__main__':
    sys.exit(main())
