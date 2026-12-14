#!/usr/bin/env python3
"""이지배관 v116 라이브 확인 — 배포된 GitHub Pages 에서 티 분기구 정면 진입이 실제로 도는지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=116

  · version.json 이 v1.0.27 / v116 / APK 경로를 가리키는지
  · 라이브 웹앱에서 같은 높이의 수평 배관 → 티 분기구(+Y) 잇기가 위로 → 수평 → −Y 정면 진입인지

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v116-live.py
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
OUT = '/workspace/shots-v116'
os.makedirs(OUT, exist_ok=True)
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=116');
  a.__three = await import('three');
  a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
  a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
  a.rebuild();
  try { a.setDrawerOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  window.dispatchEvent(new Event('resize'));
  return { hasBpre: a.linkRoutes.toString().includes('Bpre'), webVersion: (document.querySelector('script[src*="main.js"]') || {}).src };
}
"""

SCENE = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  const tee = S.makeEquipment('tee', { name: 'TE-1', x: 0, y: 0.9, z: 0, bore1: '50A', bore2: '50A', dir: [1, 0, 0], branch: 'up', conn: 'none' });
  a.state.equipment.push(tee);
  const tp = S.teePorts(tee).find((p) => p.nid === 'branch');
  const end = { x: +(tp.tip.x - 0.12).toFixed(4), y: tp.tip.y, z: tp.tip.z };
  a.state.pipes.push(S.makePipe({ name: '수평-삽입', bore: '50A', points: [{ x: +(end.x - 0.904).toFixed(4), y: end.y, z: end.z }, end] }));
  a.rebuild();
  a.setCmdBore('50A');
  a.setCmdCursor({ ...end }, true);
  a.camAnim = null;
  a.camera.position.set(1.15, 1.75, 1.55);
  a.controls.target.set(0, 1.2, 0);
  a.controls.update();
  a.setLinkMode(true);
  const r = a.renderer.domElement.getBoundingClientRect();
  const v = new a.__three.Vector3(tp.tip.x, tp.tip.y, tp.tip.z).project(a.camera);
  const scr = { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  a.handleCanvasTap({ clientX: scr.x, clientY: scr.y });
  const st = a.linkRoute;
  if (!st) return { err: 'no route' };
  const c = st.cands[st.index];
  const pts = c.points;
  const u = (p, q) => { const l = Math.hypot(q.x - p.x, q.y - p.y, q.z - p.z) || 1; return { x: (q.x - p.x) / l, y: (q.y - p.y) / l, z: (q.z - p.z) / l }; };
  const first = u(pts[0], pts[1]);
  const last = u(pts[pts.length - 2], pts[pts.length - 1]);
  const gap = Math.hypot(pts[pts.length - 1].x - tp.tip.x, pts[pts.length - 1].y - tp.tip.y, pts[pts.length - 1].z - tp.tip.z) * 1000;
  const before = a.state.pipes.length;
  a.commitLinkRoute();
  const newPipes = a.state.pipes.slice(before);
  const elbows = a.state.equipment.filter((e) => e.type === 'elbow');
  return {
    points: pts.map((p) => [+p.x.toFixed(3), +p.y.toFixed(3), +p.z.toFixed(3)]),
    first: [+first.x.toFixed(2), +first.y.toFixed(2), +first.z.toFixed(2)],
    last: [+last.x.toFixed(2), +last.y.toFixed(2), +last.z.toFixed(2)],
    gapMm: +gap.toFixed(2),
    n: pts.length,
    elbows: elbows.length,
    nPipes: newPipes.length,
    info: (document.querySelector('#linkBarInfo') || {}).textContent || '',
  };
}
"""


def main():
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 900, 'height': 780})
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(LIVE + '?v=116', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(900)
        s = page.evaluate(SETUP)
        print('  ', s)
        check('라이브 main.js 가 v116 (사전 진입점 코드 포함)', s['hasBpre'] is True, str(s['hasBpre']))
        check('라이브 index.html 이 ?v=116 로 부름', 'v=116' in (s['webVersion'] or ''), str(s['webVersion']))

        r = page.evaluate(SCENE)
        print('  ', json.dumps(r, ensure_ascii=False))
        if r.get('err'):
            check('라이브 잇기 미리보기', False, str(r))
        else:
            check('라이브 — 첫 구간 위(+Y)', r['first'][1] > 0.99, str(r['first']))
            check('라이브 — 마지막 −Y 정면 진입', r['last'][1] < -0.99, str(r['last']))
            check('라이브 — 분기구 접합면 0mm', r['gapMm'] < 1.0, f"{r['gapMm']}mm")
            check('라이브 — 엘보 2개', r['elbows'] == 2, str(r['elbows']))
            page.screenshot(path=f'{OUT}/v116-live-branch.png')
        check('콘솔 오류 0', not errs, str(errs[:3]))
        b.close()

    # version.json — 라이브 배포본이 v1.0.27 을 가리키는가
    import urllib.request
    with urllib.request.urlopen(LIVE + 'version.json', timeout=20) as fh:
        v = json.load(fh)
    check('라이브 version.json versionName 1.0.27', v.get('versionName') == '1.0.27', str(v.get('versionName')))
    check('라이브 version.json webVersion v116', v.get('webVersion') == 'v116', str(v.get('webVersion')))
    check('라이브 version.json APK 경로', v.get('apk') == 'downloads/easypipe-v1.0.27.apk', str(v.get('apk')))

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
