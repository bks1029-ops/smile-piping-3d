#!/usr/bin/env python3
"""이지배관 v126 라이브 확인 — 배포된 GitHub Pages 에서 '출발 쪽 관경 우선' 잇기가 실제로 도는지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=126

  · version.json = v1.0.37 / v126 / versionCode 39 · APK·AAB 경로·크기
  · 라이브 index.html 이 main.js?v=126 으로 부르고 🔁 전환 버튼(#linkBarBore)이 있는지
  · 라이브 main.js 에 boreAtPoint()·toggleLinkBore() 가 있는지
  · 라이브 화면에서 50A 밸브 → 80A 배관 잇기: 미리보기·확정 배관·엘보가 **50A**,
    🔁 버튼으로 80A 전환 시 경로·엘보가 80A 로 다시 계산되는지
  · APK·AAB 다운로드 HTTP 200 · APK 크기 = version.json apkBytes · download.html 문구

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v126-live.py
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
APK_URL = LIVE + 'downloads/easypipe-v1.0.37.apk'
AAB_URL = LIVE + 'downloads/easypipe-v1.0.37.aab'
OUT = '/workspace/shots-v126'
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
  a.__store = await import('./js/store.js?v=126');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  a.__look = (cx, cy, cz, tx, ty, tz) => {
    a.camAnim = null;
    a.camera.position.set(cx, cy, cz);
    a.controls.target.set(tx, ty, tz);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    a._orbitD = a.camera.position.distanceTo(a.controls.target);
    a.camera.updateMatrixWorld(true);
  };
  a.__screenOf = (p) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const v = new a.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  a.__pipeRadius = (id) => {
    const obj = a.findObject({ kind: 'pipe', id });
    let rad = null;
    const visit = (o) => {
      if (!o || rad != null) return;
      if (o.isMesh && o.geometry && o.geometry.type === 'CylinderGeometry') {
        rad = +o.geometry.parameters.radiusTop.toFixed(5);
      }
      (o.children || []).forEach(visit);
    };
    visit(obj);
    return rad;
  };
  // 사용자 장면 — 50A 수직 게이트밸브 + 그 위 80A 배관
  a.__scene = () => {
    const S = a.__store;
    a.cancelLinkRoute();
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false;
    const gv = S.makeEquipment('valve', { name: 'GV-50A', x: 0, y: 0.6, z: 0, bore: '50A', axis: 'y' });
    const dst = S.makePipe({ name: 'P-80A', bore: '80A', material: 'carbon',
      points: [{ x: 1.4, y: 1.7, z: 0 }, { x: 0.6, y: 1.7, z: 0 }] });
    a.state.equipment.push(gv); a.state.pipes.push(dst);
    a.rebuild();
    const out = S.equipConnectFaces(gv).find((f) => f.nid === 'faceB');
    a.setCmdBore('50A');
    a.setCmdCursor({ ...out.tip }, true);
    a.__look(0.75, 1.45, 2.35, 0.55, 1.15, 0);
    a.setLinkMode(true);
    return { A: { ...out.tip }, B: { x: 0.6, y: 1.7, z: 0 }, od50: S.boreOd('50A'), od80: S.boreOd('80A') };
  };
  a.__tap = (p) => { const scr = a.__screenOf(p); a.handleCanvasTap({ clientX: scr.x, clientY: scr.y }); return scr; };
  a.__route = () => {
    const st = a.linkRoute;
    if (!st) return { err: 'no route' };
    const r = st.cands[st.index];
    const btn = document.querySelector('#linkBarBore');
    return {
      bore: st.bore, boreFrom: st.boreFrom, boreTo: st.boreTo,
      runs: (r.runs || []).length,
      elbowBores: (r.elbows || []).map((e) => e.bore),
      points: r.points.length,
      info: (document.querySelector('#linkBarInfo') || {}).textContent || '',
      boreBtn: btn ? { hidden: !!btn.hidden, text: (btn.textContent || '').trim() } : null,
    };
  };
  a.__commit = () => {
    const before = new Set(a.state.pipes.map((p) => p.id));
    const beforeE = new Set(a.state.equipment.map((e) => e.id));
    if (!a.linkRoute) return { err: 'no route' };
    a.commitLinkRoute();
    const np = a.state.pipes.filter((p) => !before.has(p.id));
    const ne = a.state.equipment.filter((e) => !beforeE.has(e.id));
    return {
      pipeBores: np.map((p) => p.bore), nPipes: np.length,
      elbowBores: ne.map((e) => e.bore), nElbows: ne.length,
      pipeIds: np.map((p) => p.id), cmdBore: a.cmdBore,
      toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
    };
  };
  return true;
}
"""


def main():
    st, body = http(LIVE + 'version.json')
    ver = json.loads(body.decode('utf-8')) if st == 200 else {}
    check('라이브 version.json — 1.0.37 / v126 / versionCode 39',
          ver.get('versionName') == '1.0.37' and ver.get('webVersion') == 'v126' and ver.get('versionCode') == 39,
          str(ver))
    st, body = http(LIVE + 'index.html')
    html = body.decode('utf-8', 'ignore')
    check('라이브 index.html — main.js?v=126 · ?v=125 없음', 'main.js?v=126' in html and '?v=125' not in html, str(st))
    check('라이브 index.html — 🔁 전환 버튼(#linkBarBore) 있음', 'linkBarBore' in html, str(st))
    st, body = http(LIVE + 'js/main.js?v=126')
    js = body.decode('utf-8', 'ignore')
    check('라이브 main.js — boreAtPoint()·toggleLinkBore()·출발 관경 우선',
          'boreAtPoint(from)' in js and 'toggleLinkBore' in js and 'rebuildLinkCands' in js, f'{len(js):,}B')
    st, body = http(APK_URL)
    check('APK 다운로드 HTTP 200 + 크기 일치', st == 200 and len(body) == ver.get('apkBytes'), f'{st} {len(body):,}B')
    st, body = http(AAB_URL, 'HEAD')
    check('AAB 다운로드 HTTP 200', st == 200, str(st))
    st, body = http(LIVE + 'download.html')
    dl = body.decode('utf-8', 'ignore')
    check('라이브 download.html — easypipe-v1.0.37.apk', 'easypipe-v1.0.37.apk' in dl and 'v1.0.36' not in dl, str(st))

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 1000, 'height': 800})
        page = ctx.new_page()
        page.set_default_timeout(20000)
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.goto(LIVE + '?v=126', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.dirFrame','plan');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(900)
        page.evaluate(SETUP)
        s = page.evaluate("() => window.__app.__scene()")
        page.wait_for_timeout(300)
        page.evaluate("(p) => window.__app.__tap(p)", s['B'])
        page.wait_for_timeout(400)
        r = page.evaluate("() => window.__app.__route()")
        print('  미리보기:', json.dumps(r, ensure_ascii=False))
        page.screenshot(path=f'{OUT}/v126-live-preview-50a.png')
        check('라이브 — 기본 관경 50A (출발 우선)', r.get('bore') == '50A' and r.get('boreTo') == '80A',
              json.dumps({'bore': r.get('bore'), 'from': r.get('boreFrom'), 'to': r.get('boreTo')}, ensure_ascii=False))
        b_ = r.get('boreBtn') or {}
        check('라이브 — [🔁 50A→80A] 버튼 표시', b_.get('hidden') is False and '50A' in b_.get('text', '') and '80A' in b_.get('text', ''),
              json.dumps(b_, ensure_ascii=False))
        page.click('#linkBarBore')
        page.wait_for_timeout(350)
        r2 = page.evaluate("() => window.__app.__route()")
        print('  전환 후:', json.dumps(r2, ensure_ascii=False))
        check('라이브 — 전환하면 80A 로 경로·엘보 재계산',
              r2.get('bore') == '80A' and all(x == '80A' for x in r2.get('elbowBores', [])),
              json.dumps({'bore': r2.get('bore'), 'e': r2.get('elbowBores')}, ensure_ascii=False))
        page.click('#linkBarBore')
        page.wait_for_timeout(300)
        c = page.evaluate("() => window.__app.__commit()")
        page.wait_for_timeout(300)
        page.screenshot(path=f'{OUT}/v126-live-committed-50a.png')
        print('  확정:', json.dumps(c, ensure_ascii=False))
        check('라이브 — 연결한 배관·엘보가 모두 50A', c.get('nPipes', 0) > 0
              and all(x == '50A' for x in c.get('pipeBores', [])) and all(x == '50A' for x in c.get('elbowBores', [])),
              json.dumps({'p': c.get('pipeBores'), 'e': c.get('elbowBores')}, ensure_ascii=False))
        rad = page.evaluate("(id) => window.__app.__pipeRadius(id)", c['pipeIds'][0]) if c.get('pipeIds') else None
        check('라이브 — 실제 원통 반지름 = 50A 외경', rad is not None and abs(rad - s['od50'] / 2) < 0.006,
              f'{rad} vs {s["od50"]/2:.5f}')
        check('라이브 — 커서 관경 50A 로 이어짐', c.get('cmdBore') == '50A', str(c.get('cmdBore')))
        page.evaluate("() => { const a = window.__app; a.__look(0.85, 1.05, 1.25, 0.45, 0.95, 0); }")
        page.wait_for_timeout(300)
        page.screenshot(path=f'{OUT}/v126-live-closeup-50a.png')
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
