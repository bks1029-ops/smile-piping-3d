#!/usr/bin/env python3
"""이지배관 v127 라이브 확인 — 배포된 GitHub Pages 에서 2D·P&ID 새 심볼이 실제로 도는지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=127

  · version.json = v1.0.38 / v127 / versionCode 40 · APK·AAB 경로·크기
  · 라이브 index.html 이 main.js?v=127 로 부르는지
  · 라이브 dxf.js 에 pidSymConnect()·isoEquipDetailed()·짧은 중심선 제외가 있는지
  · 라이브 화면에서 P&ID 우대각·평면: 펌프 원+토출 삼각형+받침선·태그, 열교환기 캡슐·지그재그,
    2D 우대각: 펌프·열교환기 선화 부품 수, 콘솔 오류 0
  · APK·AAB 다운로드 HTTP 200 · APK 크기 = version.json apkBytes · download.html 문구

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v127-live.py
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
VER = '1.0.38'
CODE = 40
WEB = 'v127'
APK_URL = LIVE + f'downloads/easypipe-v{VER}.apk'
AAB_URL = LIVE + f'downloads/easypipe-v{VER}.aab'
OUT = '/workspace/shots-v127'
os.makedirs(OUT, exist_ok=True)
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


def http(url, method='GET'):
    req = urllib.request.Request(url, method=method, headers={'Cache-Control': 'no-store'})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, r.read()
    except Exception as exc:
        return getattr(exc, 'code', 0), b''


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=127');
  a.__dxf = await import('./js/dxf.js?v=127');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  const S = a.__store;
  const V = (x, y, z) => ({ x, y, z });
  a.__clear = () => {
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null; a.focusView = null;
  };
  a.__mkPipe = (bore, pts) => {
    const p = S.makePipe({ bore, points: pts.map((q) => ({ x: q.x, y: q.y, z: q.z })) });
    a.state.pipes.push(p); return p;
  };
  a.__scene = () => {
    a.__clear();
    const p1 = S.makeEquipment('pump', { name: 'P-101', pumpType: 'horizontal', x: -2.6, y: 0, z: 0 });
    const p2 = S.makeEquipment('pump', { name: 'P-102', pumpType: 'vertical', x: 0.4, y: 0, z: 0 });
    const hx = S.makeEquipment('hx', { name: 'E-101', x: 3.0, y: 0, z: 1.6 });
    a.state.equipment.push(p1, p2, hx);
    const n1 = S.equipNozzles(p1).find((n) => n.dir === 'in');
    const o1 = S.equipNozzles(p1).find((n) => n.dir === 'out');
    a.__mkPipe('150A', [n1.tip, { x: n1.tip.x - 1.1, y: n1.tip.y, z: n1.tip.z }]);
    a.__mkPipe('100A', [o1.tip, { x: o1.tip.x, y: o1.tip.y + 0.9, z: o1.tip.z }]);
    const nu = S.equipNozzles(hx).find((n) => n.dir === 'up');
    if (nu) a.__mkPipe(nu.bore, [nu.tip, { x: nu.tip.x, y: nu.tip.y + 0.7, z: nu.tip.z }]);
    a.rebuild();
    return { eq: a.state.equipment.length, pipes: a.state.pipes.length };
  };
  a.__pid = (view) => {
    const dxf = a.__dxf, S = a.__store;
    const prims = dxf.buildPid(a.state, { view }).prims;
    const eq = a.state.equipment;
    const pump = eq.find((e) => e.name === 'P-101');
    const hx = eq.find((e) => e.type === 'hx');
    const c = dxf.projectPoint({ x: pump.x - 0.26 * (pump.w / 1.15), y: (pump.y || 0) + 0.40 * (pump.h / 0.85), z: pump.z }, view);
    const R = Math.max(0.15, Math.min(0.268 * (pump.w / 1.15), 2.2));
    const circle = prims.filter((p) => p.k === 'c' && p.layer === 'EQUIP'
      && Math.hypot(p.c[0] - c[0], p.c[1] - c[1]) < 0.02 && Math.abs(p.r - R) < R * 0.06).length;
    const tri = prims.filter((p) => p.k === 'p' && p.closed && p.pts.length === 3
      && p.pts.every((q) => Math.hypot(q[0] - c[0], q[1] - c[1]) < R * 1.25)).length;
    const base = prims.filter((p) => p.k === 'l' && p.layer === 'EQUIP'
      && Math.abs(p.a[1] - p.b[1]) < 0.01
      && Math.min(p.a[1], p.b[1]) > c[1] + R * 0.9 && Math.min(p.a[1], p.b[1]) < c[1] + R * 1.6).length;
    const hc = dxf.projectPoint({ x: hx.x, y: S.hxBody(hx).cy, z: hx.z }, view);
    const capsule = prims.filter((p) => p.k === 'p' && p.closed && p.pts.length >= 12
      && p.pts.every((q) => Math.hypot(q[0] - hc[0], q[1] - hc[1]) < 6)).length;
    const zig = prims.filter((p) => p.k === 'p' && !p.closed && p.pts.length >= 10
      && p.pts.every((q) => Math.hypot(q[0] - hc[0], q[1] - hc[1]) < 6)).length;
    const texts = prims.filter((p) => p.k === 't').map((p) => p.s);
    return { circle, tri, base, capsule, zig, tags: ['P-101', 'P-102', 'E-101'].filter((t) => texts.includes(t)) };
  };
  a.__plan = (view) => {
    const dxf = a.__dxf, S = a.__store;
    const prims = dxf.buildPlan(a.state, { view }).prims;
    const count = (e, pad) => {
      const c = dxf.projectPoint({ x: e.x, y: (e.y || 0) + e.h * 0.5, z: e.z }, view);
      const half = Math.max(e.w, e.d) * (e.type === 'hx' ? 1.0 : 0.95);
      let n = 0, rings = 0;
      prims.forEach((p) => {
        if (p.layer !== 'EQUIP') return;
        const pts = p.k === 'l' ? [p.a, p.b] : (p.pts || []);
        if (!pts.length) return;
        if (!pts.every((q) => Math.hypot(q[0] - c[0], q[1] - c[1]) < half * 2)) return;
        n += 1;
        if (p.k === 'p' && p.closed) rings += 1;
      });
      return { n, rings };
    };
    const pump = a.state.equipment.find((e) => e.name === 'P-101');
    const hx = a.state.equipment.find((e) => e.type === 'hx');
    const lens = [];
    prims.forEach((p) => {
      if (p.layer !== 'PIPE-CENTER') return;
      const pts = p.k === 'l' ? [p.a, p.b] : p.pts;
      let L = 0;
      for (let i = 1; i < pts.length; i += 1) L += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
      lens.push(+L.toFixed(3));
    });
    return { pump: count(pump), hx: count(hx), minCentre: lens.length ? Math.min(...lens) : null };
  };
  return true;
}
"""


def main():
    st, body = http(LIVE + 'version.json')
    ver = json.loads(body.decode('utf-8')) if st == 200 else {}
    check(f'라이브 version.json — {VER} / {WEB} / versionCode {CODE}',
          ver.get('versionName') == VER and ver.get('webVersion') == WEB and ver.get('versionCode') == CODE, str(ver))
    st, body = http(LIVE + 'index.html')
    html = body.decode('utf-8', 'ignore')
    Q = '?v=' + WEB[1:]
    check(f'라이브 index.html — main.js{Q} · ?v=126 없음',
          f'main.js{Q}' in html and Q in html and '?v=126' not in html, str(st))
    st, body = http(LIVE + 'js/dxf.js?v=127')
    js = body.decode('utf-8', 'ignore')
    check('라이브 dxf.js — pidSymConnect()·isoEquipDetailed()·짧은 중심선 제외',
          'function pidSymConnect' in js and 'function isoEquipDetailed' in js and 'planLen >= 0.25' in js,
          f'{len(js):,}B')
    check('라이브 dxf.js — pidBodySym 이 planBody 로 넘어가지 않는다',
          'planBody(sh, occ, e, sel, v)' not in js)
    st, body = http(APK_URL)
    check('APK 다운로드 HTTP 200 + 크기 일치', st == 200 and len(body) == ver.get('apkBytes'), f'{st} {len(body):,}B')
    st, body = http(AAB_URL, 'HEAD')
    check('AAB 다운로드 HTTP 200', st == 200, str(st))
    st, body = http(LIVE + 'download.html')
    dl = body.decode('utf-8', 'ignore')
    check(f'라이브 download.html — easypipe-v{VER}.apk', f'easypipe-v{VER}.apk' in dl and 'v1.0.37' not in dl, str(st))

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 1100, 'height': 820})
        page = ctx.new_page()
        page.set_default_timeout(25000)
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.goto(LIVE + '?v=' + WEB[1:], wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.dirFrame','plan');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(1000)
        page.evaluate(SETUP)
        s = page.evaluate("() => window.__app.__scene()")
        check('라이브 장면 — 펌프 2종·열교환기·배관', s['eq'] == 3 and s['pipes'] >= 3, str(s))
        for view in ['top', 'iso-r']:
            r = page.evaluate("(v) => window.__app.__pid(v)", view)
            print('  P&ID', view, json.dumps(r, ensure_ascii=False))
            check(f'라이브 P&ID {view} — 펌프 원+토출 삼각형+받침선',
                  r['circle'] == 1 and r['tri'] == 1 and r['base'] >= 1, json.dumps(r, ensure_ascii=False))
            check(f'라이브 P&ID {view} — 열교환기 캡슐+지그재그 코일', r['capsule'] >= 1 and r['zig'] >= 1, json.dumps(r, ensure_ascii=False))
            check(f'라이브 P&ID {view} — 장비 태그', len(r['tags']) >= 2, str(r['tags']))
        page.evaluate("() => window.__app.setMode('pid', true)")
        page.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", 'iso-r')
        page.wait_for_timeout(700)
        page.screenshot(path=f'{OUT}/v127-live-pid-iso.png')
        r = page.evaluate("() => window.__app.__plan('iso-r')")
        print('  2D iso', json.dumps(r, ensure_ascii=False))
        check('라이브 2D 우대각 — 펌프 선화(프림 40 이상·고리 8 이상)', r['pump']['n'] >= 40 and r['pump']['rings'] >= 8,
              json.dumps(r['pump'], ensure_ascii=False))
        check('라이브 2D 우대각 — 열교환기 선화(프림 25 이상)', r['hx']['n'] >= 25, json.dumps(r['hx'], ensure_ascii=False))
        check('라이브 2D — 12cm 미만 중심선 조각 없음', r['minCentre'] is None or r['minCentre'] >= 0.115, str(r['minCentre']))
        page.evaluate("() => window.__app.setMode('plan', true)")
        page.evaluate("(v) => { const a = window.__app; a.twoD.setView(v); a.twoD.fit(); }", 'iso-r')
        page.wait_for_timeout(700)
        page.screenshot(path=f'{OUT}/v127-live-2d-iso.png')
        check('라이브 콘솔 오류 0', len(errs) == 0, str(errs[:3]))
        b.close()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n=== {ok}/{len(results)} PASS')
    for n, o, d in results:
        if not o:
            print('  FAIL:', n, '—', d)
    sys.exit(0 if ok == len(results) else 1)


if __name__ == '__main__':
    main()
