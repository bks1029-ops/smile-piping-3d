#!/usr/bin/env python3
"""이지배관 v117 라이브 확인 — 배포된 GitHub Pages 에서 화면 이동 속도가 실제로 도는지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=117

  · version.json 이 v1.0.28 / v117 / APK 경로를 가리키는지
  · 라이브 웹앱에 panSpeed 1.6 · panGainRef 2.0 · panGainMax 4.5 가 들어갔는지
  · stepOrbit 팬 보정이 1.5m 1.33배 · 0.5m 4.0배 · 0.2m 4.5배인지
  · 실제 두 손가락 100px 밀기로 화면이 따라오는지 (v116 대비 빠른지)

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v117-live.py
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
OUT = '/workspace/shots-v117'
os.makedirs(OUT, exist_ok=True)
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=117');
  a.__three = await import('three');
  a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
  a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
  a.rebuild();
  try { a.setDrawerOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  const S = a.__store;
  const p = S.makePipe({ name: 'P1', bore: '50A', points: [{ x: -1.2, y: 0.7, z: 0 }, { x: 0.4, y: 0.7, z: 0 }] });
  a.state.pipes.push(p);
  a.rebuild();
  if (!a.__anchorOrig) a.__anchorOrig = a.anchorOrbitTarget.bind(a);
  a.anchorOrbitTarget = () => {};
  a.__setCfg = (pan, ref, max) => { a.controls.panSpeed = pan; a.panGainRef = ref; a.panGainMax = max; a.controls.update(); };
  a.__at = (d) => {
    a.camAnim = null;
    const dir = new a.__three.Vector3(0.85, 0.42, 0.9).normalize();
    const t = new a.__three.Vector3(0.0, 0.75, 0.0);
    a.controls.target.copy(t);
    a.camera.position.copy(t).addScaledVector(dir, d);
    a.controls.update();
  };
  a.__state = () => ({ t: [a.controls.target.x, a.controls.target.y, a.controls.target.z],
                       p: [a.camera.position.x, a.camera.position.y, a.camera.position.z],
                       d: a.camera.position.distanceTo(a.controls.target) });
  a.__screen = () => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const proj = (v) => { const q = new a.__three.Vector3(v[0], v[1], v[2]).project(a.camera);
      return { x: r.left + (q.x * 0.5 + 0.5) * r.width, y: r.top + (-q.y * 0.5 + 0.5) * r.height }; };
    const st = a.__state();
    return { target: proj(st.t), pipe: proj([0.4, 0.7, -0.4]), w: r.width, h: r.height };
  };
  a.__gainUnit = () => {
    const c = a.controls;
    const orig = c.update.bind(c);
    const out = [];
    const test = (d) => {
      a.__at(d);
      const px = c.target.x;
      c.update = () => { orig(); c.target.x += 0.01; a.camera.position.x += 0.01; };
      try { a.stepOrbit(); } finally { c.update = orig; }
      out.push({ d, gain: +((c.target.x - px) / 0.01).toFixed(4) });
    };
    [3.0, 2.0, 1.5, 0.5, 0.2].forEach(test);
    return out;
  };
  window.dispatchEvent(new Event('resize'));
  return {
    cfg: { pan: a.controls.panSpeed, ref: a.panGainRef, max: a.panGainMax },
    mainSrc: (document.querySelector('script[src*="main.js"]') || {}).src,
    minDistance: a.controls.minDistance,
    near: a.nearTargetDist,
  };
}
"""


def settle(page, max_ms=2000, eps=1e-5):
    import time
    prev = page.evaluate('() => window.__app.__state()')
    t0 = time.time()
    while True:
        page.wait_for_timeout(90)
        cur = page.evaluate('() => window.__app.__state()')
        dl = sum((cur['t'][i] - prev['t'][i]) ** 2 for i in range(3)) ** 0.5
        dp = sum((cur['p'][i] - prev['p'][i]) ** 2 for i in range(3)) ** 0.5
        if dl < eps and dp < eps:
            return cur
        prev = cur
        if (time.time() - t0) * 1000 > max_ms:
            return cur


def main():
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={'width': 900, 'height': 780}, device_scale_factor=1, has_touch=True)
        page = ctx.new_page()
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(LIVE + '?v=117', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(900)
        s = page.evaluate(SETUP)
        print('  ', json.dumps(s, ensure_ascii=False))
        check('라이브 index.html 이 ?v=117 로 부름', 'v=117' in (s['mainSrc'] or ''), str(s['mainSrc']))
        check('라이브 panSpeed 1.6', abs(s['cfg']['pan'] - 1.6) < 1e-9, str(s['cfg']['pan']))
        check('라이브 panGainRef 2.0 · panGainMax 4.5',
              abs(s['cfg']['ref'] - 2.0) < 1e-9 and abs(s['cfg']['max'] - 4.5) < 1e-9, json.dumps(s['cfg']))
        check('라이브 v115 값 유지 (0.08 / 0.55)',
              abs(s['minDistance'] - 0.08) < 1e-9 and abs(s['near'] - 0.55) < 1e-9,
              f"min {s['minDistance']} · near {s['near']}")

        rows = page.evaluate('() => window.__app.__gainUnit()')
        g = {r['d']: r['gain'] for r in rows}
        print('  팬 보정:', json.dumps(rows, ensure_ascii=False))
        check('라이브 — 1.5m 1.333배', abs(g[1.5] - 1.333) < 0.02, f"{g[1.5]:.3f}배")
        check('라이브 — 0.5m 4.000배', abs(g[0.5] - 4.0) < 0.05, f"{g[0.5]:.3f}배")
        check('라이브 — 0.2m 4.500배', abs(g[0.2] - 4.5) < 0.05, f"{g[0.2]:.3f}배")
        check('라이브 — 2m 밖 보정 없음', abs(g[3.0] - 1.0) < 1e-3, f"{g[3.0]:.3f}배")

        # 실제 두 손가락 100px — 1.5m 에서 화면이 v116(1:1 수준)보다 확실히 따라오는가
        cdp = ctx.new_cdp_session(page)
        page.evaluate('() => { const a = window.__app; a.__setCfg(1.6, 2.0, 4.5); a.__at(1.5); }')
        settle(page)
        b0 = page.evaluate('() => window.__app.__screen()')
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [
            {'x': 450, 'y': 330, 'id': 11}, {'x': 450, 'y': 470, 'id': 12}]})
        page.wait_for_timeout(60)
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [
            {'x': 550, 'y': 330, 'id': 11}, {'x': 550, 'y': 470, 'id': 12}]})
        settle(page)
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        settle(page)
        b1 = page.evaluate('() => window.__app.__screen()')
        mv = ((b1['pipe']['x'] - b0['pipe']['x']) ** 2 + (b1['pipe']['y'] - b0['pipe']['y']) ** 2) ** 0.5
        print(f'  라이브 1.5m — 손가락 100px → 화면 {mv:.1f}px')
        check('라이브 — 손가락 100px 에 화면이 150px 이상 따라온다', mv >= 150, f'{mv:.1f}px')
        page.screenshot(path=f'{OUT}/v117-live-pan.png')
        check('콘솔 오류 0', not errs, str(errs[:3]))
        b.close()

    import urllib.request
    with urllib.request.urlopen(LIVE + 'version.json', timeout=20) as fh:
        v = json.load(fh)
    check('라이브 version.json versionName 1.0.28', v.get('versionName') == '1.0.28', str(v.get('versionName')))
    check('라이브 version.json webVersion v117', v.get('webVersion') == 'v117', str(v.get('webVersion')))
    check('라이브 version.json APK 경로', v.get('apk') == 'downloads/easypipe-v1.0.28.apk', str(v.get('apk')))
    check('라이브 version.json versionCode 29', v.get('versionCode') == 29, str(v.get('versionCode')))

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    for n, o, d in results:
        if not o:
            print('  FAIL ' + n + (f' — {d}' if d else ''))
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
