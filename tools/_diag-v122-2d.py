#!/usr/bin/env python3
"""v122 — 2D·P&ID 실제 그린 결과 검사 (수정 전/후).

dxf.buildPlan / buildPid 가 돌려준 items 의 pipe 점(drawn)을 3D 정본 투영과 견준다.
 · dev2 > 20mm (화면에서 끝이 움직였다) 인데, 그 배관 끝 3D 자리에 실제 엘보 접합면이
   허용치 안에 없으면 = **엉뚱한 곳으로 끌려간 끝** (사용자 `34442`·`34444` 의 휘어짐)
 · 치수 숫자(text prims)도 모아 3D 실제 길이(1000mm 등)와 견준다.

사용: python3 tools/_diag-v122-2d.py [tag]
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8895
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


BOOT = open('/workspace/projects/smile-piping-3d/tools/_scene-v122.js').read()

MEASURE = r"""
([view, mode]) => {
  const a = window.__app, dxf = a.__dxf, S = a.__store;
  const P = (q) => dxf.projectPoint(q, view);
  const res = mode === 'pid'
    ? dxf.buildPid(a.state, { view, dimAll: true })
    : dxf.buildPlan(a.state, { view, dimAll: true });
  // 엘보 접합면 — 3D 자리 + 허용치
  const faces = [];
  (a.state.equipment || []).forEach((e) => {
    if (!e || (e.type !== 'elbow' && e.type !== 'elbow45')) return;
    let fl = 0;
    try { fl = S.elbowDims(e.type, e.bore).face || 0; } catch (err) {}
    const tol = Math.max(0.06, fl * 1.25);
    try { (S.equipConnectFaces(e) || []).forEach((f) => { if (f && f.tip) faces.push({ p: f.tip, tol }); }); } catch (err) {}
  });
  const out = { pipes: [], bad: 0, texts: [] };
  (res.items || []).forEach((it) => {
    if (it.kind !== 'pipe') return;
    const pipe = (a.state.pipes || []).find((p) => p.id === it.id);
    if (!pipe || (pipe.points || []).length < 2) return;
    const p3 = pipe.points;
    const tru = p3.map(P);
    const drawn = it.pts || [];
    const n = Math.min(tru.length, drawn.length);
    // 그린 점 각각이 정본에서 얼마나 움직였는가 — 끝점만 본다
    const ends = [];
    [[0, 0], [n - 1, n - 1]].forEach(([ti, di]) => {
      if (!tru[ti] || !drawn[di]) return;
      const dev = Math.hypot(tru[ti][0] - drawn[di][0], tru[ti][1] - drawn[di][1]);
      const q3 = p3[ti];
      let best = 1e9;
      faces.forEach((f) => { best = Math.min(best, Math.hypot(f.p.x - q3.x, f.p.y - q3.y, f.p.z - q3.z)); });
      ends.push({ dev: +dev.toFixed(4), d3: +best.toFixed(4) });
      if (dev > 0.02 && best > 0.07) out.bad += 1;
    });
    out.pipes.push({ id: it.id, bore: pipe.bore, ends });
  });
  // 치수 글자 — '1,000' 같은 숫자만
  (res.prims || []).forEach((pr) => {
    if (pr.k === 't' && /^[\d,]+$/.test(String(pr.s || ''))) out.texts.push(pr.s);
  });
  return out;
}
"""


def main():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 1000, 'height': 820}, device_scale_factor=2)
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=122', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate(BOOT)
        print('scene:', page.evaluate("() => window.__app.__scene('u')"))
        page.wait_for_timeout(300)
        total_bad = 0
        for view in ['top', 'iso-r', 'iso-l', 'front', 'side']:
            for mode in ['plan', 'pid']:
                r = page.evaluate(MEASURE, [view, mode])
                total_bad += r['bad']
                ends = []
                for p in r['pipes']:
                    for e in p['ends']:
                        if e['dev'] > 0.02:
                            ends.append(f"{p['bore']}:{e['dev']:.3f}/3D{e['d3']:.2f}")
                print(f"  {view:6s} {mode:4s} 파이프 {len(r['pipes'])} · 움직인 끝 {len(ends)} · 엉뚱 {r['bad']}"
                      + (f" — {', '.join(ends)}" if ends else ''))
                json.dump(r, open(f'{OUT}/diag-2d-{TAG}-{view}-{mode}.json', 'w'), ensure_ascii=False)
            r = page.evaluate(MEASURE, [view, 'plan'])
            print(f"     치수 글자: {sorted(set(r['texts']))[:14]}")
        print('=== 엉뚱하게 끌려간 배관 끝:', total_bad, '건')
        print('console errors:', errs[:4] if errs else 'none')
        b.close()


if __name__ == '__main__':
    main()
