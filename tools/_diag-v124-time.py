#!/usr/bin/env python3
"""v124 잇기 응답 시간 측정 (탭 → 후보 계산) — 임시."""
import functools, http.server, importlib.util, json, os, socketserver, threading
from playwright.sync_api import sync_playwright

PORT = 8906
ROOT = '/workspace/projects/smile-piping-3d'
spec = importlib.util.spec_from_file_location('v', os.path.join(ROOT, 'tools/verify-v124.py'))
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


BIG = r"""
() => {
  const a = window.__app, S = a.__store;
  a.cancelLinkRoute(); a.__clear();
  // 기존 도면처럼 배관 12줄 + 부속 8개가 깔린 상태
  for (let i = 0; i < 6; i += 1) {
    const y = 0.35 + i * 0.22;
    a.state.pipes.push(S.makePipe({ name: 'L' + i, bore: i % 2 ? '50A' : '100A',
      points: [{ x: -2, y, z: -1 + i * 0.3 }, { x: 3, y, z: -1 + i * 0.3 }] }));
  }
  for (let i = 0; i < 6; i += 1) {
    const x = 0.4 + i * 0.45;
    a.state.pipes.push(S.makePipe({ name: 'V' + i, bore: '80A',
      points: [{ x, y: 0.2, z: 0.6 - i * 0.2 }, { x, y: 1.9, z: 0.6 - i * 0.2 }] }));
  }
  for (let i = 0; i < 8; i += 1) {
    a.state.equipment.push(S.makeEquipment('elbow', { name: 'E' + i, x: 0.7 + i * 0.3, y: 0.9, z: 0.35,
      bore: '50A', inDir: [-1, 0, 0], outDir: [0, 1, 0], rot: a.rotForDir({ x: 0, y: 1, z: 0 }, 0) }));
  }
  const dst = S.makePipe({ name: 'DST', bore: '80A', points: [{ x: 2.6, y: 1.55, z: 0 }, { x: 3.2, y: 1.55, z: 0 }] });
  a.state.pipes.push(dst);
  a.rebuild();
  a.setCmdBore('80A');
  a.setCmdCursor({ x: -1.4, y: 1.55, z: 0 }, true);
  a.__look(3.0, 2.6, 3.6, 0.9, 1.0, 0.0);
  a.setLinkMode(true);
  return { A: { x: -1.4, y: 1.55, z: 0 }, B: { x: 2.6, y: 1.55, z: 0 } };
}
"""

TIMEIT = r"""
(t) => {
  const a = window.__app;
  const scr = a.__screenOf(t);
  const t0 = performance.now();
  a.handleCanvasTap({ clientX: scr.x, clientY: scr.y });
  const t1 = performance.now();
  return { ms: +(t1 - t0).toFixed(1), cands: a.linkRoute ? a.linkRoute.cands.length : 0 };
}
"""


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    v.PORT = PORT
    with sync_playwright() as pw:
        b, page, errs = v.boot(pw, 390, 844, mobile=True)
        for name, scene in (('hero', v.SCENE_HERO), ('corner', v.SCENE_CORNER), ('elbow', v.SCENE_ELBOW_COLOR), ('big', BIG)):
            s = page.evaluate(scene)
            page.wait_for_timeout(250)
            r = page.evaluate(TIMEIT, s['B'])
            print(name, json.dumps(r, ensure_ascii=False))
            page.evaluate("() => { const a = window.__app; a.cancelLinkRoute(); }")
        print('errs', errs[:3])
        b.close()
    httpd.shutdown()


if __name__ == '__main__':
    main()
