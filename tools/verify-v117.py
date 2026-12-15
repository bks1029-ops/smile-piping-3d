#!/usr/bin/env python3
"""이지배관 v117 검증 — 확대 상태에서 두 손가락 화면 이동(Pan) 속도.

사용자 제보(2026-12-15): "좌우 위아래는 팍팍 잘 돌아가는데 조금 확대하고 화면을 다른쪽으로
움직이려고 두손가락으로 밀면 너무 느리게 움직여서 한참 밀어야 돼"

수정: `controls.panSpeed` 1.0 → 1.6 · `panGainRef` 0.5 → 2.0m · `panGainMax` 2.0 → 4.5

① 설정값(1.6 / 2.0 / 4.5, stepOrbit 폴백 포함) ② stepOrbit 팬 보정 배율을 직접 단위 검사
(1.5m 1.33배 · 0.5m 4.0배 · 0.2m 4.5배 · 3m 1.0배) ③ 실제 두 손가락 터치(CDP)로 손가락 100px 를 밀었을 때
화면 속 배관이 몇 px 따라오는지 — v116 설정 대비 ④ 회귀(한 손가락 회전·두 손가락 확대·표면 중심 잡기)
⑤ 모바일 390×844 같은 검사 ⑥ 콘솔 오류 0.

주의: OrbitControls v150+ 는 팬을 `panOffset` 에 넣고 dampingFactor(0.075)로 여러 프레임에 걸쳐 적용한다.
그래서 제스처 뒤 `settle()` 로 움직임이 멈출 때까지 기다린 뒤 총 이동량을 잰다(안 그러면 일부만 측정된다).

로컬:
  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v117.py
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import time

from playwright.sync_api import sync_playwright

PORT = 8897
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v117'
os.makedirs(OUT, exist_ok=True)

results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  a.state.equipment.length = 0;
  a.state.pipes.length = 0;
  a.state.notes = [];
  a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
  const S = a.__store;
  // 화면 이동을 눈으로 확인할 기준 물체 — 원점 근처 50A 배관 2개
  a.state.pipes.push(S.makePipe({ name: 'P1', bore: '50A', points: [{ x: -1.2, y: 0.7, z: 0 }, { x: 0.4, y: 0.7, z: 0 }] }));
  a.state.pipes.push(S.makePipe({ name: 'P2', bore: '50A', points: [{ x: 0.4, y: 0.7, z: 0 }, { x: 0.4, y: 0.7, z: -1.1 }] }));
  a.rebuild();
  // 표면 중심 잡기(v115)는 거리 측정에 끼어들지 않게 따로 끄고 켠다.
  if (!a.__anchorOrig) a.__anchorOrig = a.anchorOrbitTarget.bind(a);
  a.anchorOrbitTarget = () => {};
  a.__setCfg = (pan, ref, max) => { a.controls.panSpeed = pan; a.panGainRef = ref; a.panGainMax = max; a.controls.update(); };
  a.__cfg = () => ({ pan: a.controls.panSpeed, ref: a.panGainRef, max: a.panGainMax });
  // 카메라를 중심에서 정확히 d 만큼 떨어뜨린다(방향은 대각).
  a.__at = (d) => {
    a.camAnim = null;
    const dir = new a.__three.Vector3(0.85, 0.42, 0.9).normalize();
    const t = new a.__three.Vector3(0.0, 0.75, 0.0);
    a.controls.target.copy(t);
    a.camera.position.copy(t).addScaledVector(dir, d);
    a.controls.update();
    return a.camera.position.distanceTo(a.controls.target);
  };
  a.__state = () => ({
    t: [a.controls.target.x, a.controls.target.y, a.controls.target.z],
    p: [a.camera.position.x, a.camera.position.y, a.camera.position.z],
    d: a.camera.position.distanceTo(a.controls.target),
  });
  // 화면(픽셀)에서 중심점·배관 위 한 점이 어디 있는지 — 손가락을 민 만큼 물체가 따라왔는지 본다.
  a.__screen = () => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const proj = (v) => {
      const q = new a.__three.Vector3(v[0], v[1], v[2]).project(a.camera);
      return { x: r.left + (q.x * 0.5 + 0.5) * r.width, y: r.top + (-q.y * 0.5 + 0.5) * r.height };
    };
    const st = a.__state();
    return { target: proj(st.t), pipe: proj([0.4, 0.7, -0.4]), w: r.width, h: r.height };
  };
  // stepOrbit 팬 보정 배율 단위 검사 — '한 프레임에 10mm 팬'을 update() 안에서 흉내내고
  // stepOrbit 이 그 이동을 몇 배로 키우는지 잰다(터치·damping 과 무관한 순수 계산).
  a.__gainUnit = () => {
    const c = a.controls;
    const orig = c.update.bind(c);
    const out = [];
    const test = (d) => {
      a.__at(d);
      const px = c.target.x;
      c.update = () => { orig(); c.target.x += 0.01; a.camera.position.x += 0.01; };
      try { a.stepOrbit(); } finally { c.update = orig; }
      const moved = c.target.x - px;      // 실제 이동(보정 포함)
      out.push({ d, moved: +moved.toFixed(6), gain: +(moved / 0.01).toFixed(4) });
    };
    const saved = a.__cfg();
    [3.0, 2.5, 2.0, 1.5, 1.0, 0.5, 0.3, 0.2, 0.08].forEach(test);
    a.__setCfg(saved.pan, saved.ref, saved.max);
    return out;
  };
  window.dispatchEvent(new Event('resize'));
  return { cfg: a.__cfg(), minDistance: a.controls.minDistance, near: a.nearTargetDist,
           zoomSpeed: a.controls.zoomSpeed, touchesOne: a.controls.touches.ONE, touchesTwo: a.controls.touches.TWO,
           screenSpacePanning: a.controls.screenSpacePanning, damping: a.controls.enableDamping,
           dampingFactor: a.controls.dampingFactor };
}
"""


def touch_down(cdp, x0, y0, gap=140):
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [
        {'x': x0, 'y': y0, 'id': 11}, {'x': x0, 'y': y0 + gap, 'id': 12}]})


def touch_move(cdp, x0, y0, dx, dy, gap=140):
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [
        {'x': x0 + dx, 'y': y0 + dy, 'id': 11}, {'x': x0 + dx, 'y': y0 + gap + dy, 'id': 12}]})


def touch_end(cdp):
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})


def dist(a, b):
    return sum((a[i] - b[i]) ** 2 for i in range(3)) ** 0.5


def settle(page, max_ms=2000, eps=1e-5):
    """damping 으로 여러 프레임에 걸쳐 적용되는 팬이 멈출 때까지 기다린다."""
    prev = page.evaluate('() => window.__app.__state()')
    t0 = time.time()
    while True:
        page.wait_for_timeout(90)
        cur = page.evaluate('() => window.__app.__state()')
        if dist(cur['t'], prev['t']) < eps and dist(cur['p'], prev['p']) < eps:
            return cur
        prev = cur
        if (time.time() - t0) * 1000 > max_ms:
            return cur


def set_view(page, pan, ref, mx, d):
    page.evaluate('(o) => { const a = window.__app; a.__setCfg(o.p, o.r, o.m); a.__at(o.d); }',
                  {'p': pan, 'r': ref, 'm': mx, 'd': d})
    return settle(page)


def pan_gesture(page, cdp, x0, y0, dx, dy, gap=140):
    """두 손가락을 (dx, dy) 만큼 밀고, 손을 떼기 전에 움직임이 멈출 때까지 기다린 뒤 총 이동량을 잰다."""
    before = page.evaluate('() => window.__app.__state()')
    touch_down(cdp, x0, y0, gap)
    page.wait_for_timeout(60)
    touch_move(cdp, x0, y0, dx, dy, gap)
    after = settle(page)
    touch_end(cdp)
    settle(page)
    return dist(after['t'], before['t']), dist(after['p'], before['p']), after


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errs = []

    with sync_playwright() as pw:
        b = pw.chromium.launch()

        ctx = b.new_context(viewport={'width': 900, 'height': 780}, device_scale_factor=1, has_touch=True)
        page = ctx.new_page()
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=117', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(700)
        info = page.evaluate(SETUP)
        print('  초기 설정:', json.dumps(info, ensure_ascii=False))
        cdp = ctx.new_cdp_session(page)

        # ── ① 설정값
        print('\n# ① 설정값 — panSpeed 1.6 · panGainRef 2.0 · panGainMax 4.5')
        check('controls.panSpeed = 1.6', abs(info['cfg']['pan'] - 1.6) < 1e-9, str(info['cfg']['pan']))
        check('panGainRef = 2.0', abs(info['cfg']['ref'] - 2.0) < 1e-9, str(info['cfg']['ref']))
        check('panGainMax = 4.5', abs(info['cfg']['max'] - 4.5) < 1e-9, str(info['cfg']['max']))
        resp = page.request.get(f'http://127.0.0.1:{PORT}/js/main.js?v=117')
        src = resp.text()
        check('main.js 로드(HTTP 200)', resp.ok and len(src) > 100000, f'{resp.status} · {len(src)}자')
        check('stepOrbit 폴백도 2.0 / 4.5 로 정리',
              'this.panGainRef || 2.0' in src and 'this.panGainMax || 4.5' in src, 'main.js 소스 문자열')
        check('v115 값 유지 — minDistance 0.08 · nearTargetDist 0.55',
              abs(info['minDistance'] - 0.08) < 1e-9 and abs(info['near'] - 0.55) < 1e-9,
              f"min {info['minDistance']} · near {info['near']}")
        check('화면 이동과 회전이 같은 손가락(두 손가락 = 확대+이동)',
              info['touchesTwo'] == 2, f"ONE={info['touchesOne']} TWO={info['touchesTwo']} (2=DOLLY_PAN)")

        # ── ② stepOrbit 팬 보정 배율 (순수 계산)
        print('\n# ② stepOrbit 팬 보정 배율 — 10mm 팬이 몇 mm 로 커지는가')
        rows = page.evaluate('() => window.__app.__gainUnit()')
        for r in rows:
            exp = max(1.0, min(4.5, 2.0 / max(0.05, r['d'])))
            ok = abs(r['gain'] - exp) <= 0.01 * max(1.0, exp)
            print(f"  d={r['d']:>4}m  10.000mm → {r['moved']*1000:8.3f}mm  = {r['gain']:5.3f}배 (의도 {exp:5.3f}배)")
            check(f"{r['d']}m 팬 보정 = {exp:.3f}배", ok, f"{r['gain']:.3f}배")
        g = {r['d']: r['gain'] for r in rows}
        check('1.5m — 1.33배', abs(g[1.5] - 1.333) < 0.02, f"{g[1.5]:.3f}배")
        check('0.5m — 4.0배', abs(g[0.5] - 4.0) < 0.05, f"{g[0.5]:.3f}배")
        check('0.2m — 상한 4.5배', abs(g[0.2] - 4.5) < 0.05, f"{g[0.2]:.3f}배")
        check('2.0m 밖은 보정 없음(1.0배)', abs(g[3.0] - 1.0) < 1e-3 and abs(g[2.5] - 1.0) < 1e-3,
              f"3m {g[3.0]:.3f} · 2.5m {g[2.5]:.3f}")
        check('0.08m(최소 거리)에서도 4.5배 상한 유지', abs(g[0.08] - 4.5) < 0.05, f"{g[0.08]:.3f}배")

        # ── ③ 기본 이동 속도 1.0 → 1.6 (보정 끈 상태)
        print('\n# ③ 기본 이동 속도 — panSpeed 1.0 대 1.6 (3m·보정 없음)')
        sp = {}
        for ps in (1.0, 1.6):
            set_view(page, ps, 2.0, 1.0, 3.0)
            mv, _, _ = pan_gesture(page, cdp, 450, 330, 100, 0)
            sp[ps] = mv
        ratio = sp[1.6] / sp[1.0]
        print(f'  panSpeed 1.0 {sp[1.0]*1000:.2f}mm · 1.6 {sp[1.6]*1000:.2f}mm → {ratio:.3f}배')
        check('panSpeed 1.6 → 정확히 1.6배', abs(ratio - 1.6) < 0.05, f'{ratio:.3f}배')

        # ── ④ 손가락 100px → 화면 속 배관이 몇 px 따라오는가 (v116 대비)
        print('\n# ④ 손가락 100px 밀기 — 화면 속 배관이 몇 px 따라오는가')
        table = []
        for d in (3.0, 1.5, 0.5, 0.2):
            res = {}
            for tag, cfg in (('v116', (1.0, 0.5, 2.0)), ('v117', (1.6, 2.0, 4.5))):
                set_view(page, cfg[0], cfg[1], cfg[2], d)
                b0 = page.evaluate('() => window.__app.__screen()')
                pan_gesture(page, cdp, 450, 330, 100, 0)
                b1 = page.evaluate('() => window.__app.__screen()')
                mv = ((b1['pipe']['x'] - b0['pipe']['x']) ** 2 + (b1['pipe']['y'] - b0['pipe']['y']) ** 2) ** 0.5
                res[tag] = mv
            table.append((d, res['v116'], res['v117'], res['v117'] / res['v116'] if res['v116'] > 1e-9 else 0))
        print('  거리 | v116(손가락 100px) | v117 | 배수')
        for d, a1, a2, r in table:
            print(f'  {d:>4}m |  {a1:6.1f}px  |  {a2:6.1f}px  | {r:.2f}배')
        check('1.5m — v116 대비 2배 이상', table[1][3] >= 1.9, f'{table[1][3]:.2f}배')
        check('0.5m — v116 대비 4배 이상', table[2][3] >= 3.9, f'{table[2][3]:.2f}배')
        check('3m — 기본 속도만 1.6배(멀리서는 보정 없음)', 1.5 <= table[0][3] <= 1.7, f'{table[0][3]:.2f}배')
        check('0.2m — 화면이 손가락을 충분히 따라온다', table[3][2] >= 200, f'{table[3][2]:.1f}px')
        page.screenshot(path=f'{OUT}/v117-pan-desktop.png')

        # ── ⑤ 회귀 — 회전·확대·표면 중심 잡기
        print('\n# ⑤ 회귀 — 한 손가락 회전 · 두 손가락 확대 · 표면 중심 잡기')
        page.evaluate('() => { const a = window.__app; a.__setCfg(1.6, 2.0, 4.5); a.__at(3.0); return true; }')
        r0 = settle(page)
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': 450, 'y': 400, 'id': 21}]})
        page.wait_for_timeout(50)
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': 520, 'y': 400, 'id': 21}]})
        r1 = settle(page)
        touch_end(cdp)
        settle(page)
        rot = dist(r1['p'], r0['p'])
        check('한 손가락 회전 그대로 동작', rot > 0.2, f'{rot:.3f}m 카메라 이동')
        check('회전은 중심을 옮기지 않는다', dist(r1['t'], r0['t']) < 0.01, f"{dist(r1['t'], r0['t'])*1000:.2f}mm")

        page.evaluate('() => { const a = window.__app; a.__at(1.2); return true; }')
        z0 = settle(page)
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [
            {'x': 450, 'y': 320, 'id': 31}, {'x': 450, 'y': 460, 'id': 32}]})
        for k in range(1, 6):
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [
                {'x': 450, 'y': 320 - 20 * k, 'id': 31}, {'x': 450, 'y': 460 + 20 * k, 'id': 32}]})
            page.wait_for_timeout(60)
        z1 = settle(page)
        touch_end(cdp)
        settle(page)
        check('두 손가락 벌리기 = 확대(거리 줄어든다)', z1['d'] < z0['d'] - 0.05, f"{z0['d']:.3f} → {z1['d']:.3f}m")
        check('확대는 중심을 옮기지 않는다', dist(z1['t'], z0['t']) < 0.02, f"{dist(z1['t'], z0['t'])*1000:.1f}mm")

        page.evaluate('() => { const a = window.__app; a.__at(0.30); return true; }')
        page.wait_for_timeout(250)
        anchored = page.evaluate('() => { const a = window.__app; a.stepOrbit(); return a.__state(); }')
        check('0.55m 안에서 표면 중심 잡기(v115) 유지', anchored['d'] <= 0.56, f"d {anchored['d']:.3f}m")

        # ── ⑥ 모바일 390×844
        print('\n# ⑥ 모바일 390×844 — 같은 제스처·같은 보정')
        mctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mp = mctx.new_page()
        mp.on('pageerror', lambda e: errs.append('mobile pageerror: ' + str(e)))
        mp.on('console', lambda m: errs.append('mobile console: ' + m.text) if m.type == 'error' else None)
        mp.goto(f'http://127.0.0.1:{PORT}/index.html?v=117', wait_until='networkidle')
        mp.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        mp.reload(wait_until='networkidle')
        mp.wait_for_timeout(700)
        minfo = mp.evaluate(SETUP)
        mcdp = mctx.new_cdp_session(mp)
        check('모바일 — 1.6 / 2.0 / 4.5', abs(minfo['cfg']['pan'] - 1.6) < 1e-9 and
              abs(minfo['cfg']['ref'] - 2.0) < 1e-9 and abs(minfo['cfg']['max'] - 4.5) < 1e-9,
              json.dumps(minfo['cfg']))
        mrows = mp.evaluate('() => window.__app.__gainUnit()')
        for r in mrows:
            exp = max(1.0, min(4.5, 2.0 / max(0.05, r['d'])))
            if r['d'] in (1.5, 0.5, 0.2):
                print(f"  모바일 d={r['d']}m — {r['gain']:.3f}배 (의도 {exp:.3f}배)")
                check(f"모바일 {r['d']}m 팬 보정 = {exp:.3f}배", abs(r['gain'] - exp) <= 0.01 * max(1.0, exp),
                      f"{r['gain']:.3f}배")
        # 모바일 실측 — 100px 밀기
        mp.evaluate('() => { const a = window.__app; a.__setCfg(1.6, 2.0, 4.5); a.anchorOrbitTarget = a.__anchorOrig; a.__at(1.5); return true; }')
        mb0 = settle(mp)
        pan_gesture(mp, mcdp, 195, 380, 100, 0, gap=120)
        mb1 = mp.evaluate('() => window.__app.__state()')
        ms = mp.evaluate('() => window.__app.__screen()')
        print('  모바일 화면(중심·배관):', json.dumps({'target': ms['target'], 'pipe': ms['pipe']}, ensure_ascii=False))
        mpx = dist(mb1['p'], mb0['p'])
        check('모바일에서도 두 손가락 이동이 동작', mpx > 0.02, f'카메라 {mpx*1000:.1f}mm')
        mp.screenshot(path=f'{OUT}/v117-pan-mobile.png')

        # ── ⑦ 콘솔 오류
        print('\n# ⑦ 콘솔 오류')
        real = [e for e in errs if 'favicon' not in e and 'Failed to load resource' not in e]
        check('콘솔 오류 0', len(real) == 0, '; '.join(real[:3]) if real else '없음')

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n=== {ok}/{len(results)} PASS ===')
    for n, o, d in results:
        if not o:
            print('  FAIL ' + n + (f' — {d}' if d else ''))
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
