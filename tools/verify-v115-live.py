#!/usr/bin/env python3
"""이지배관 v115 라이브 확인 — 배포된 GitHub Pages 에서 카메라·잇기 수정이 실제로 도는지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=115

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v115-live.py
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
OUT = '/workspace/shots-v115'
os.makedirs(OUT, exist_ok=True)
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=115');
  a.__three = await import('three');
  a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
  a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
  a.rebuild();
  try { a.setDrawerOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  window.dispatchEvent(new Event('resize'));
  return { minD: a.controls.minDistance, near: a.nearTargetDist, hasAnchor: typeof a.anchorOrbitTarget };
}
"""


def main():
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 900, 'height': 780})
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(LIVE + '?v=115', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(900)
        s = page.evaluate(SETUP)
        print('  ', s)
        check('라이브 최소 확대 거리 0.08m', abs(s['minD'] - 0.08) < 1e-6, str(s['minD']))
        check('중심 붙임 함수가 라이브에 있음', s['hasAnchor'] == 'function', str(s['hasAnchor']))

        # 배관 코앞까지 확대
        page.evaluate("""async () => {
          const a = window.__app; const S = a.__store;
          a.state.pipes.push(S.makePipe({ name: 'P-1', bore: '50A', points: [{ x: -1.5, y: 1, z: -2.6 }, { x: 1.5, y: 1, z: -2.6 }] }));
          a.rebuild(); a.camAnim = null;
          a.camera.position.set(0, 1.25, 1.6); a.controls.target.set(0, 1.15, -1.0); a.controls.update();
        }""")
        page.wait_for_timeout(400)
        box = page.evaluate("() => { const r=document.querySelector('#scene').getBoundingClientRect(); return {x:r.left+r.width/2, y:r.top+r.height/2, w:r.width, h:r.height}; }")
        page.mouse.move(box['x'] + box['w'] * 0.3, box['y'] - box['h'] * 0.25)
        for i in range(460):
            page.mouse.wheel(0, -120)
            page.wait_for_timeout(22)
        page.wait_for_timeout(400)
        cam = page.evaluate("""() => { const a=window.__app; const c=a.camera.position, t=a.controls.target;
          const dir = new a.__three.Vector3().subVectors(t, c).normalize();
          const hit = a.surfaceAhead(dir);
          return { d:+c.distanceTo(t).toFixed(3), surf: hit ? +hit.dist.toFixed(3) : null,
                   tz:+t.z.toFixed(2), ty:+t.y.toFixed(2), lost: a.renderer.getContext().isContextLost() }; }""")
        print('  ', cam)
        page.screenshot(path=f'{OUT}/v115-live-close.png')
        check('라이브에서 배관 코앞(0.25m 이내)까지 확대', cam['surf'] is not None and cam['surf'] < 0.25, str(cam['surf']))
        check('중심이 배관 표면에 앉음 (z −2.6·y 1 근처)', abs(cam['tz'] + 2.6) < 0.1 and abs(cam['ty'] - 1) < 0.1, f"{cam['tz']}/{cam['ty']}")
        check('라이브 렌더 살아 있음', not cam['lost'])

        # 음수 좌표 잇기
        routes = page.evaluate("""() => {
          const a = window.__app;
          const A = { x: -2.6, y: 0.964, z: -2.0 };
          const B = { x: -1.4, y: 1.584, z: -3.4 };
          const cands = a.linkRoutes(A, B, { fromDir: { x: 0, y: 1, z: 0 }, toDir: { x: 0, y: 0, z: -1 }, bore: '50A' });
          return cands.map((c) => ({ pts: c.points, elbows: (c.elbows || []).length, len: +c.len.toFixed(2) }));
        }""")
        print('  ', json.dumps(routes, ensure_ascii=False)[:260])
        inside = all(
            all(min(-2.6, -1.4) - 0.12 <= p['x'] <= max(-2.6, -1.4) + 0.12
                and min(-2.0, -3.4) - 0.12 <= p['z'] <= max(-2.0, -3.4) + 0.12 for p in r['pts'])
            for r in routes
        )
        check('라이브 잇기 — 모든 후보가 음수 좌표 구역 안(원점 튐 0)', inside, f'{len(routes)}후보')
        best = routes[0]
        last = {'x': best['pts'][-1]['x'] - best['pts'][-2]['x'], 'z': best['pts'][-1]['z'] - best['pts'][-2]['z']}
        check('도착 면 법선(−Z)으로 들어감', last['z'] < -0.999 and abs(last['x']) < 0.01, str(last))
        check('꺾임마다 엘보', best['elbows'] >= 1, str(best['elbows']))
        check('콘솔 오류 0', not errs, str(errs[:3]))
        b.close()
    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
