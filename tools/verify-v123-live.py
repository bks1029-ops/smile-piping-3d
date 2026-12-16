#!/usr/bin/env python3
"""이지배관 v123 라이브 확인 — 배포된 GitHub Pages 에서 v123 기능(장애물 우회·색 이어받기)이 실제로 도는지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=123

  · version.json = v1.0.34 / v123 / versionCode 36 · APK·AAB 경로·크기
  · 라이브 index.html 이 main.js?v=123 로 부르는지 · main.js 안에 v123 코드가 있는지
  · 라이브에서 ① 가로지르는 200A 메인 배관을 피해 +Y 우회(충돌 0) ② 출발쪽 파란 배관 색 이어받기
  · APK·AAB 다운로드 HTTP 200 · APK 크기 = version.json apkBytes · download.html 문구

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v123-live.py
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
APK_URL = LIVE + 'downloads/easypipe-v1.0.34.apk'
AAB_URL = LIVE + 'downloads/easypipe-v1.0.34.aab'
OUT = '/workspace/shots-v123'
os.makedirs(OUT, exist_ok=True)
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


def http(url, method='GET'):
    req = urllib.request.Request(url, method=method, headers={'Cache-Control': 'no-store'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()
    except Exception as exc:
        return getattr(exc, 'code', 0), b''


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=123');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  a.__screenOf = (p) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const v = new a.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  a.__run = () => {
    const S = a.__store;
    a.cancelLinkRoute();
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.lastDirV = null;
    a.cmdCursor = { x: 0, y: 0.5, z: 0 }; a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0; a.cmdBore = '80A';
    a.cmdMaterial = 'carbon'; a.dirFrame = 'plan';
    a.setCmdConn('none', true);
    a.state.pipes.push(
      S.makePipe({ name: 'MAIN-200A', bore: '200A', points: [{ x: 1.75, y: 0.6, z: -1.6 }, { x: 1.75, y: 0.6, z: 1.6 }] }),
      S.makePipe({ name: 'SRC-80A', bore: '80A', color: '#1f5fd0', points: [{ x: 0.4, y: 0.6, z: 0 }, { x: 1.0, y: 0.6, z: 0 }] }),
      S.makePipe({ name: 'DST-80A', bore: '80A', points: [{ x: 2.5, y: 0.6, z: 0 }, { x: 3.1, y: 0.6, z: 0 }] }),
    );
    a.rebuild();
    a.setCmdBore('80A');
    a.setCmdCursor({ x: 1.0, y: 0.6, z: 0 }, true);
    a.camAnim = null;
    a.camera.position.set(2.6, 2.0, 3.4);
    a.controls.target.set(1.5, 0.65, 0.0);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    a.setLinkMode(true);
    const scr = a.__screenOf({ x: 2.5, y: 0.6, z: 0 });
    a.handleCanvasTap({ clientX: scr.x, clientY: scr.y });
    const st = a.linkRoute;
    if (!st) return { err: 'no route', toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' };
    const r = st.cands[st.index];
    const maxY = Math.max(...r.points.map((p) => p.y));
    const out = { n: r.points.length, col: r.colCount || 0, maxY: +maxY.toFixed(4), elbows: r.elbows.length,
      color: st.color || null, nCands: st.cands.length, pts: r.points.map((p) => [+p.x.toFixed(3), +p.y.toFixed(3), +p.z.toFixed(3)]) };
    const before = new Set(a.state.pipes.map((p) => p.id));
    const beforeEq = new Set(a.state.equipment.map((e) => e.id));
    a.commitLinkRoute();
    out.newPipeColors = a.state.pipes.filter((p) => !before.has(p.id)).map((p) => p.color || null);
    out.newElbowColors = a.state.equipment.filter((e) => !beforeEq.has(e.id)).map((e) => e.color || null);
    out.toast = (document.querySelector('#toastHost .toast') || {}).textContent || '';
    return out;
  };
  return true;
}
"""


def main():
    st, body = http(LIVE + 'version.json')
    ver = json.loads(body.decode('utf-8')) if st == 200 else {}
    check('라이브 version.json — 1.0.34 / v123 / versionCode 36',
          ver.get('versionName') == '1.0.34' and ver.get('webVersion') == 'v123' and ver.get('versionCode') == 36, str(ver))
    st, body = http(LIVE + 'index.html')
    html = body.decode('utf-8', 'ignore')
    check('라이브 index.html — main.js?v=123', 'main.js?v=123' in html and '?v=122' not in html, str(st))
    st, body = http(LIVE + 'js/main.js?v=123')
    js = body.decode('utf-8', 'ignore')
    check('라이브 main.js — v123 코드(linkObstacles·routeCollision·pipeColorNear·colCount)',
          'linkObstacles' in js and 'routeCollision' in js and 'pipeColorNear' in js and 'colCount' in js,
          f'{len(js)}B')
    st, body = http(APK_URL)
    check('APK 다운로드 HTTP 200 + 크기 일치', st == 200 and len(body) == ver.get('apkBytes'), f'{st} {len(body):,}B')
    st, body = http(AAB_URL, 'HEAD')
    check('AAB 다운로드 HTTP 200', st == 200, str(st))
    st, body = http(LIVE + 'download.html')
    dl = body.decode('utf-8', 'ignore')
    check('라이브 download.html — v1.0.34 · easypipe-v1.0.34.apk',
          'easypipe-v1.0.34.apk' in dl and 'v1.0.33' not in dl, str(st))

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 1000, 'height': 800})
        page = ctx.new_page()
        page.set_default_timeout(15000)
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.goto(LIVE + '?v=123', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.dirFrame','plan');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(900)
        page.evaluate(SETUP)
        r = page.evaluate("() => window.__app.__run()")
        if r.get('err'):
            check('라이브 자동 잇기 실행', False, json.dumps(r, ensure_ascii=False)[:300])
        else:
            print('  경로:', r['pts'], '| 후보', r['nCands'], '| toast', r['toast'])
            check('라이브 — 가로지르는 배관을 피해 +Y 우회 (충돌 0)', r['col'] == 0 and r['maxY'] > 0.6 + 0.108,
                  json.dumps({k: r[k] for k in ('col', 'maxY', 'elbows')}, ensure_ascii=False))
            check('라이브 — 새 배관·엘보가 출발쪽 파랑(#1f5fd0) 이어받음',
                  r['newPipeColors'] and all(c == '#1f5fd0' for c in r['newPipeColors'])
                  and r['newElbowColors'] and all(c == '#1f5fd0' for c in r['newElbowColors']),
                  str(r['newPipeColors']) + ' / ' + str(r['newElbowColors']))
        check('라이브 콘솔 오류 0', len(errs) == 0, str(errs[:3]))
        page.screenshot(path=f'{OUT}/v123-live.png')
        b.close()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n=== {ok}/{len(results)} PASS')
    for n, o, d in results:
        if not o:
            print('  FAIL:', n, '—', d)
    sys.exit(0 if ok == len(results) else 1)


if __name__ == '__main__':
    main()
