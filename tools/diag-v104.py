#!/usr/bin/env python3
"""개발 중 진단 — 배관 끝과 장비 접합면 거리, P&ID 계통 수"""
import functools, http.server, json, os, socketserver, threading
from playwright.sync_api import sync_playwright

PORT = 8813
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errs = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844})
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto(f'{BASE}index.html?v=104', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(700)
        out = page.evaluate("""async () => {
          const a = window.__app;
          const store = await import('./js/store.js?v=104');
          const dxf = await import('./js/dxf.js?v=104');
          a.state.equipment = [];
          a.state.pipes = [];
          a.cmdBore = '100A';
          a.cmdCursor = { x: 0, y: 1.2, z: 0 };
          a.execOps([{ op: 'bore', bore: '100A' },
            { op: 'seg', axis: 'x', sign: 1, meters: 2 },
            { op: 'seg', axis: 'z', sign: 1, meters: 2 },
            { op: 'seg', axis: 'y', sign: 1, meters: 1 },
          ], { source: 'test' });
          a.rebuild();
          const ends = [];
          a.state.pipes.forEach((p) => {
            const q = p.points;
            ends.push(q[0], q[q.length - 1]);
          });
          const elbows = a.state.equipment.filter((e) => e.type === 'elbow' || e.type === 'elbow45');
          const faces = elbows.map((e) => (store.equipConnectFaces(e) || []).map((f) => f.tip));
          const near = ends.map((q) => {
            let best = 9;
            faces.forEach((fs) => fs.forEach((t) => { best = Math.min(best, Math.hypot(t.x - q.x, t.y - q.y, t.z - q.z)); }));
            return +best.toFixed(4);
          });
          const ports = elbows.map((e) => (store.equipPorts(e) || []).length);
          const chains = dxf.developPid(a.state).map((c) => ({ n: c.pts.length, segEq: c.segEq }));
          // 포트 매칭 직접 재현
          const p0 = a.state.pipes[0].points[0];
          let best = null;
          a.state.equipment.forEach((e) => {
            let list = [];
            try { list = store.equipConnectFaces(e) || []; } catch (err) { list = []; }
            list.forEach((n) => {
              if (!n || !n.tip) return;
              const d = Math.hypot(n.tip.x - p0.x, n.tip.y - p0.y, n.tip.z - p0.z);
              if (d < 0.14 && (!best || d < best.d)) best = { d, id: e.id, nid: n.nid };
            });
          });
          const eqList = a.state.equipment.map((e) => ({ type: e.type, w: e.w, faces: (store.equipConnectFaces(e) || []).length }));
          const src = dxf.developPid.toString().slice(0, 200);
          const keys = [];
          a.state.pipes.forEach((pp, i) => {
            [0, pp.points.length - 1].forEach((idx) => {
              const q = pp.points[idx];
              let bb = null;
              a.state.equipment.forEach((e) => {
                let list = [];
                try { list = store.equipConnectFaces(e) || []; } catch (err) { list = []; }
                list.forEach((n) => {
                  if (!n || !n.tip) return;
                  const d = Math.hypot(n.tip.x - q.x, n.tip.y - q.y, n.tip.z - q.z);
                  if (d < 0.14 && (!bb || d < bb.d)) bb = { d, id: e.id, nid: n.nid };
                });
              });
              keys.push(bb ? `E:${bb.id}:${bb.nid}` : `P:${q.x},${q.y},${q.z}`);
            });
          });
          return { pipes: a.state.pipes.length, elbows: elbows.length, facesPerElbow: faces.map((f) => f.length),
            ports, near, chains, eqList, keys, src };
        }""")
        print(json.dumps(out, ensure_ascii=False)[:1500])
        print('errors', errs[:3])
        browser.close()
    httpd.shutdown()


if __name__ == '__main__':
    raise SystemExit(main())
