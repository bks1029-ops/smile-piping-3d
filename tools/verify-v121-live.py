#!/usr/bin/env python3
"""이지배관 v121 라이브 확인 — 배포된 GitHub Pages 에서 배관 집중 보기(부분 수정)가 실제로 도는지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=121

  · version.json 이 v1.0.32 / v121 / versionCode 34 / APK 경로를 가리키는지
  · 라이브 index.html 이 `main.js?v=121`·`style.css?v=121` 로 부르고 #focusBar 가 있는지
  · 라이브에서 ① 이 배관만 보기(다른 라인 숨김·레이캐스트 제외) ② 주변만 보기 ±2칸·±1칸
    ③ 고른 것만 보기 ④ 새 배관 자동 표시 ⑤ 전체 보기 복귀
  · APK·AAB 다운로드 URL HTTP 200 · APK 크기 = version.json apkBytes

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v121-live.py
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
OUT = '/workspace/shots-v121'
os.makedirs(OUT, exist_ok=True)
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=121');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  a.__clear = () => {
    a.focusView = null;
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.lastDirV = null; a.cmdCursor = { x: 0, y: 0.5, z: 0 };
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0; a.cmdBore = '100A';
    a.setCmdConn('none', true);
    a.rebuild();
  };
  a.__cam = (p, t) => {
    a.camAnim = null;
    a.camera.position.set(p[0], p[1], p[2]);
    a.controls.target.set(t[0], t[1], t[2]);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
  };
  a.__hitAt = (pt) => {
    const T = a.__three;
    const rc = new T.Raycaster();
    const cam = a.camera.position.clone();
    const dir = new T.Vector3(pt.x - cam.x, pt.y - cam.y, pt.z - cam.z).normalize();
    rc.set(cam, dir); rc.near = 0; rc.far = 400;
    const hit = a.firstPickHit(rc);
    return hit ? { kind: hit.kind, id: hit.id } : null;
  };
  a.__vis = () => {
    const out = { eq: [], pipes: [], hiddenEq: [], hiddenPipes: [] };
    a.root.children.forEach((ch) => {
      const pk = ch.userData && ch.userData.pick; if (!pk) return;
      if (pk.kind === 'equipment') (ch.visible ? out.eq : out.hiddenEq).push(pk.id);
      else (ch.visible ? out.pipes : out.hiddenPipes).push(pk.id);
    });
    return out;
  };
  a.__build = () => {
    a.__clear();
    a.cmdBore = '50A'; a.cmdMaterial = 'carbon'; a.setCmdConn('none', true);
    a.cmdCursor = { x: 0, y: 0.5, z: 0 }; a.lastDirV = null;
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0;
    a.runCommandLine('50a 오른쪽으로 2000 앞으로 1500 오른쪽으로 2000 게이트밸브 50a 앞으로 1500 오른쪽으로 2000');
    a.cmdCursor = { x: -2, y: 0.5, z: 5 }; a.lastDirV = null;
    a.runCommandLine('50a 오른쪽으로 1800 앞으로 1000');
    a.camAnim = null;
    a.rebuild();
    a.camAnim = null;
    const pipes = a.state.pipes, eq = a.state.equipment;
    const valve = eq.find((e) => e.type === 'valve');
    return {
      chainPipes: pipes.slice(0, 5).map((p) => p.id), chainEq: eq.slice(0, 5).map((e) => e.id),
      lineAPipes: pipes.slice(5, 7).map((p) => p.id), lineAEq: eq.slice(5, 6).map((e) => e.id),
      valveId: valve ? valve.id : null,
      totalPipes: pipes.length, totalEq: eq.length,
    };
  };
  window.dispatchEvent(new Event('resize'));
  return true;
}
"""


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 1100, 'height': 800})
        page.set_default_timeout(8000)
        errs = []
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(LIVE + 'index.html?v=121', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(1200)
        page.evaluate(SETUP)
        sc = page.evaluate("() => window.__app.__build()")
        chain = sc['chainPipes'] + sc['chainEq']
        print(f"  라이브 시나리오: 체인 {len(chain)}개 · 라인A {len(sc['lineAPipes']) + len(sc['lineAEq'])}개")

        # ① 이 배관만 보기
        page.evaluate("(id) => window.__app.select('pipe', id)", sc['chainPipes'][0])
        page.click('#propBody [data-act="focusisolate"]')
        page.wait_for_timeout(400)
        st = page.evaluate("""() => { const a = window.__app; return { mode: a.focusView && a.focusView.mode, vis: a.__vis(),
          info: document.querySelector('#focusInfo').textContent, barHidden: document.querySelector('#focusBar').hidden }; }""")
        check('라이브 ① 이 배관만 보기 — 체인 10개만 보이고 라인A 숨김',
              st['mode'] == 'isolate' and set(st['vis']['pipes']) == set(sc['chainPipes']) and set(st['vis']['eq']) == set(sc['chainEq'])
              and set(st['vis']['hiddenPipes']) == set(sc['lineAPipes']) and set(st['vis']['hiddenEq']) == set(sc['lineAEq']),
              st['info'])
        hit = page.evaluate("""(ids) => { const a = window.__app; const lp = a.state.pipes.find(p => p.id === ids.lineA); const cp = a.state.pipes.find(p => p.id === ids.chain);
          a.__cam([1.0, 14, 0.01], [1.0, 0.5, 0]);
          const mid = (p) => ({ x: (p.points[0].x + p.points[p.points.length - 1].x) / 2, y: p.points[0].y, z: (p.points[0].z + p.points[p.points.length - 1].z) / 2 });
          return { hidden: a.__hitAt(mid(lp)), visible: a.__hitAt(mid(cp)) }; }""",
                          {'lineA': sc['lineAPipes'][0], 'chain': sc['chainPipes'][0]})
        check('라이브 ① 숨긴 라인은 레이캐스트 안 맞음 · 보이는 체인은 맞음',
              hit['hidden'] is None and hit['visible'] and hit['visible']['id'] == sc['chainPipes'][0], str(hit))
        page.evaluate("() => { const a = window.__app; a.camAnim = null; a.setView('iso', true); a.camAnim = null; }")
        page.wait_for_timeout(450)
        page.screenshot(path=f'{OUT}/v121-live-isolate.png')

        # ② 주변만 보기 ±2칸 · ±1칸
        page.click('#focusClear')
        page.wait_for_timeout(300)
        page.evaluate("() => window.__app.clearSelection()")
        page.evaluate("(id) => window.__app.select('equipment', id)", sc['valveId'])
        page.click('#propBody [data-act="focusnear"]')
        page.wait_for_timeout(400)
        n2 = page.evaluate("() => ({ hops: window.__app.focusView && window.__app.focusView.hops, n: window.__app.focusVisibleSpecCount(), info: document.querySelector('#focusInfo').textContent })")
        check('라이브 ② 주변만 보기 ±2칸 — 5개', n2['hops'] == 2 and n2['n'] == 5, str(n2))
        page.screenshot(path=f'{OUT}/v121-live-near2.png')
        page.click('#focusPlus'); page.wait_for_timeout(300)
        np1 = page.evaluate("() => ({ hops: window.__app.focusView && window.__app.focusView.hops, n: window.__app.focusVisibleSpecCount() })")
        check('라이브 ② [+1칸] → ±3칸 · 7개', np1['hops'] == 3 and np1['n'] == 7, str(np1))
        page.click('#focusMinus'); page.wait_for_timeout(200)
        page.click('#focusMinus'); page.wait_for_timeout(300)
        nm1 = page.evaluate("() => ({ hops: window.__app.focusView && window.__app.focusView.hops, n: window.__app.focusVisibleSpecCount() })")
        check('라이브 ② [-1칸]×2 → ±1칸 · 3개', nm1['hops'] == 1 and nm1['n'] == 3, str(nm1))

        # ③ 여러 개 선택 → 고른 것만 보기
        page.click('#focusClear'); page.wait_for_timeout(250)
        page.evaluate("() => window.__app.clearSelection()")
        page.evaluate("(id) => { const a = window.__app; a.select('pipe', id); a.multiMode = true; a.toggleMulti('equipment', a.state.equipment.find(e => e.type === 'valve').id); }", sc['chainPipes'][0])
        page.wait_for_timeout(200)
        page.click('#propBody [data-act="focuspicked"]')
        page.wait_for_timeout(400)
        pk = page.evaluate("() => ({ mode: window.__app.focusView && window.__app.focusView.mode, vis: window.__app.__vis(), n: window.__app.focusVisibleSpecCount(), info: document.querySelector('#focusInfo').textContent })")
        check('라이브 ③ 고른 것만 보기 — 체인 첫 배관 + 밸브 2개만',
              pk['mode'] == 'picked' and pk['n'] == 2 and set(pk['vis']['pipes']) == {sc['chainPipes'][0]} and set(pk['vis']['eq']) == {sc['valveId']}, pk['info'])
        page.screenshot(path=f'{OUT}/v121-live-picked.png')

        # ④ 새 배관 자동 표시
        np_ = page.evaluate("""() => { const a = window.__app; a.cmdCursor = { x: 6, y: 0.5, z: 6 }; a.lastDirV = null;
          a.runCommandLine('50a 오른쪽으로 1200');
          const np = a.state.pipes[a.state.pipes.length - 1];
          const ch = a.root.children.find(c => c.userData.pick && c.userData.pick.id === np.id);
          return { id: np.id, visible: !!ch && ch.visible, n: a.focusVisibleSpecCount(), info: document.querySelector('#focusInfo').textContent }; }""")
        check('라이브 ④ 집중 보기 중 새 배관 자동 표시(3개)',
              np_['visible'] and np_['n'] == 3 and '3개만 보는 중' in np_['info'], str(np_))

        # ⑤ 전체 보기
        page.click('#focusClear'); page.wait_for_timeout(300)
        cl = page.evaluate("""() => { const a = window.__app; return { f: a.focusView, all: a.root.children.every(c => c.visible),
          nPipes: a.state.pipes.length, nEq: a.state.equipment.length, vis: a.__vis(), bar: document.querySelector('#focusBar').hidden }; }""")
        check('라이브 ⑤ 전체 보기 — 모두 보임·배너 숨김',
              cl['f'] is None and cl['all'] and cl['bar'] and len(cl['vis']['pipes']) == cl['nPipes'] and len(cl['vis']['eq']) == cl['nEq'],
              f"{len(cl['vis']['pipes'])}/{cl['nPipes']} · {len(cl['vis']['eq'])}/{cl['nEq']}")

        real = [e for e in errs if 'favicon' not in e and 'Failed to load resource' not in e]
        check('라이브 콘솔 오류 0', len(real) == 0, '; '.join(real[:3]) if real else '없음')
        b.close()

    with urllib.request.urlopen(LIVE + 'version.json', timeout=20) as fh:
        v = json.load(fh)
    check('라이브 version.json versionName 1.0.32', v.get('versionName') == '1.0.32', str(v.get('versionName')))
    check('라이브 version.json webVersion v121', v.get('webVersion') == 'v121', str(v.get('webVersion')))
    check('라이브 version.json versionCode 34', v.get('versionCode') == 34, str(v.get('versionCode')))
    check('라이브 version.json APK 경로', v.get('apk') == 'downloads/easypipe-v1.0.32.apk', str(v.get('apk')))
    idx = urllib.request.urlopen(LIVE + 'index.html', timeout=20).read().decode('utf-8', 'ignore')
    check('라이브 index.html — main.js?v=121 · style.css?v=121 · #focusBar',
          'js/main.js?v=121' in idx and 'css/style.css?v=121' in idx and 'id="focusBar"' in idx, 'index')

    for path in ('', 'download.html', 'downloads/easypipe-v1.0.32.apk', 'downloads/easypipe-v1.0.32.aab',
                 'version.json', 'js/main.js?v=121'):
        url = LIVE + path
        try:
            req = urllib.request.Request(url, method='HEAD')
            with urllib.request.urlopen(req, timeout=25) as r:
                code, size = r.status, int(r.headers.get('Content-Length') or 0)
        except Exception as e:
            code, size = 0, 0
            print('   ', url, 'ERR', e)
        check(f'HTTP 200 — /{path or "index"}', code == 200, f'{code} · {size}B')
        if path.endswith('.apk'):
            check('APK 크기 = version.json apkBytes', size == v.get('apkBytes'), f'{size} vs {v.get("apkBytes")}')

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    for n, o, d in results:
        if not o:
            print('  FAIL ' + n + (f' — {d}' if d else ''))
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
