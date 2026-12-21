#!/usr/bin/env python3
"""이지배관 v146 라이브(GitHub Pages) 확인 — 버전 배지 v146 · 🎯 직선 맞춤(티 X 0.000m) · 📏 가상 연장선(±6m · 초록 강조) ·
undo · 예시 도면 회귀 · version.json·download.html·APK/AAB 라이브 200 · 콘솔 에러 0."""
import json

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d'
URL = f'{BASE}/index.html?v=146'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


SETUP = r"""
() => {
  const a = window.__app;
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.focusNewEquipment = () => false; a.afterDrawCamera = () => {}; a.followCursorIntoView = () => {}; a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  window.__camAt = (x, y, z, tx, ty, tz) => { const a2 = window.__app; a2.camAnim = null;
    a2.camera.position.set(x, y, z); a2.controls.target.set(tx, ty, tz); a2.controls.update(); a2.markDirty && a2.markDirty(); };
  window.__screen = async (x, y, z) => {
    const T = await import('./vendor/three.module.js');
    const a2 = window.__app; a2.camera.updateMatrixWorld(); a2.camera.updateProjectionMatrix();
    const v = new T.Vector3(x, y, z).project(a2.camera);
    const r = a2.renderer.domElement.getBoundingClientRect();
    const sx = r.left + (v.x * 0.5 + 0.5) * r.width, sy = r.top + (-v.y * 0.5 + 0.5) * r.height;
    return { x: sx, y: sy, onCanvas: document.elementFromPoint(sx, sy) === a2.renderer.domElement };
  };
  window.__live = {
    photo: () => { const st = window.__store; a.clearSelection();
      a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
      const hp = st.makePipe({ name: '가로 배관', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: -3, y: 0.8, z: 0 }, { x: 3, y: 0.8, z: 0 }] });
      const vp = st.makePipe({ name: '세로 배관', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: 0, y: 2.6, z: 0 }, { x: 0, y: 5.2, z: 0 }] });
      const tee = st.makeEquipment('tee', { name: '티 분기관', x: 0.5, y: 0.8, z: 0, bore: '100A', branch: 'up' });
      a.state.pipes.push(hp, vp); a.state.equipment.push(tee); a.rebuild(); a.select('equipment', tee.id);
      return { tee: tee.id }; },
    guides: () => a.axisGuides.map((g) => ({ nid: g.nid, aligned: g.aligned, color: g.color, with: g.alignedWith, x: g.point.x })),
    lines: () => a.axisGuidePool.filter((l) => l.visible).map((l) => { const p = l.geometry.attributes.position;
      const d = Math.hypot(p.getX(1) - p.getX(0), p.getY(1) - p.getY(0), p.getZ(1) - p.getZ(0));
      return { len: d, color: '#' + l.material.color.getHexString() }; }),
    eq: () => { const e = a.state.equipment[0]; return { x: e.x, y: e.y, z: e.z }; },
  };
  return true;
}
"""


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, has_touch=True, is_mobile=True)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text[:200]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append('PERR ' + str(e)[:300]))
        resp = pg.goto(URL, wait_until='networkidle')
        check('라이브 index.html?v=146 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v146 (웹 v146 · 앱 v1.0.57)',
              ver and ver['t'] == 'v146' and 'v146' in ver['title'] and '1.0.57' in ver['title'], str(ver))
        src = pg.evaluate("""async () => {
            const m = await (await fetch('./js/main.js?v=146')).text();
            const i = await (await fetch('./index.html?v=146')).text();
            const c = await (await fetch('./css/style.css?v=146')).text();
            return { main146: (m.match(/\\?v=146/g) || []).length, main145: (m.match(/\\?v=145/g) || []).length,
              pick: m.includes('pickAlignMode') && m.includes('tryPickAlignAt(ev)') && m.includes('alignSelectedToTarget(items, targetSpec)')
                && m.includes('data-act="pickalign"') && m.includes('pushUndo(\\'🎯 직선 맞춤\\')'),
              guide: m.includes('const GUIDE_HALF_LEN = 6.0') && m.includes('const GUIDE_ALIGN_TOL = 0.005')
                && m.includes('const GUIDE_ALIGNED_COLOR = 0x4ade80') && m.includes('updateAxisGuides()') && m.includes('setupAxisGuides()'),
              index: i.includes('id="pickBar"') && i.includes('>v146<'), css: c.includes('.pick-bar') && c.includes('#d89b2a') };
        }""")
        check('라이브 스크립트 v146 — main.js ?v=146 12곳(?v=145 0) · pickAlignMode·updateAxisGuides·GUIDE 상수 · pickBar·.pick-bar',
              src['main146'] >= 12 and src['main145'] == 0 and src['pick'] and src['guide'] and src['index'] and src['css'], str(src))

        pg.evaluate(SETUP)
        pg.evaluate("async () => { window.__store = await import('./js/store.js?v=146'); }")
        pg.evaluate("() => window.__live.photo()")
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__camAt(3.5, 4.2, 7.5, 0.2, 1.8, 0)")
        pg.wait_for_timeout(250)
        g0 = pg.evaluate("() => window.__live.guides()")
        l0 = pg.evaluate("() => window.__live.lines()")
        check('라이브 📏 가상 연장선 — 티 3포트 3줄 · ±6m(12m) · branch 호박색(#ffc247) · runA/B 초록(#4ade80)',
              len(g0) == 3 and len(l0) == 3 and all(abs(l['len'] - 12.0) < 0.002 for l in l0)
              and any(g['nid'] == 'branch' and not g['aligned'] and g['color'] == '#ffc247' for g in g0)
              and any(g['nid'] == 'runA' and g['aligned'] and g['color'] == '#4ade80' for g in g0),
              f"guides={[(g['nid'], g['aligned'], g['color']) for g in g0]} lines={[round(l['len'],3) for l in l0]}")

        pg.wait_for_timeout(1050)
        pg.locator('[data-act="pickalign"]').click()
        pg.wait_for_timeout(200)
        mode = pg.evaluate("() => ({ m: window.__app.pickAlignMode, bar: !document.querySelector('#pickBar').hidden, cls: document.querySelector('[data-act=\"pickalign\"]').className })")
        check('라이브 🎯 직선 맞춤 모드 — 버튼 .on · 안내 바 표시', mode['m'] and mode['bar'] and 'on' in mode['cls'], str(mode))
        sc = pg.evaluate("async () => await window.__screen(0, 3.6, 0)")
        if not sc['onCanvas']:
            sc = pg.evaluate("async () => await window.__screen(0, 3.2, 0)")
        pg.mouse.click(sc['x'], sc['y'])
        pg.wait_for_timeout(350)
        eq1 = pg.evaluate("() => window.__live.eq()")
        g1 = pg.evaluate("() => window.__live.guides()")
        toast = pg.evaluate("() => { const el = document.querySelector('#toastHost .toast'); return el ? el.textContent : ''; }")
        br = [g for g in g1 if g['nid'] == 'branch'][0] if any(g['nid'] == 'branch' for g in g1) else None
        check('라이브 직선 맞춤 — 세로 배관 탭 → 티 X 0.000m(Y 0.8·Z 0 유지) · branch 초록(세로 배관 중심선) · 토스트 일직선',
              abs(eq1['x']) < 0.0005 and abs(eq1['y'] - 0.8) < 0.0005 and abs(eq1['z']) < 0.0005
              and br and br['aligned'] and br['color'] == '#4ade80' and br['with'] == '세로 배관 중심선'
              and '일직선 맞춤' in toast and '0.0mm' in toast,
              f"eq={eq1} branch={br} toast={toast[:60]}")
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        eq2 = pg.evaluate("() => window.__live.eq()")
        g2 = pg.evaluate("() => window.__live.guides()")
        check('라이브 되돌리기 — 티 X 0.500m 복원 · 가상선 숨김', abs(eq2['x'] - 0.5) < 0.0005 and len(g2) == 0, f"eq={eq2} guides={len(g2)}")

        pg.evaluate("() => window.__app.loadExample()")
        pg.wait_for_timeout(1100)
        ex = pg.evaluate("() => ({ mode: window.__app.mode, pipes: window.__app.state.pipes.length, eq: window.__app.state.equipment.length })")
        check('라이브 예시 도면 회귀 — 정상 로드', ex['pipes'] >= 2 and ex['eq'] >= 2, str(ex))
        check('라이브 콘솔·페이지 에러 0', not errs, str(errs[:2]))
        c.close()

        c2 = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        p2 = c2.new_page()
        vj_resp = p2.goto(f'{BASE}/version.json', wait_until='networkidle')
        vj = json.loads(p2.inner_text('body'))
        check('라이브 version.json — 1.0.57 / 59 / v146',
              vj_resp.status == 200 and vj['versionName'] == '1.0.57' and vj['versionCode'] == 59 and vj['webVersion'] == 'v146',
              f"{vj['versionName']} / {vj['versionCode']} / {vj['webVersion']}")
        dl_resp = p2.goto(f'{BASE}/download.html', wait_until='networkidle')
        dl_txt = p2.inner_text('body')
        check('라이브 download.html — v1.0.57 · easypipe-v1.0.57.apk 링크 · 1.0.56 없음',
              dl_resp.status == 200 and 'v1.0.57' in dl_txt and '1.0.56' not in dl_txt,
              p2.evaluate("() => { const a = document.getElementById('apkBtn'); return a ? a.getAttribute('href') : null; }"))
        for path, size in [(vj['apk'], vj['apkBytes']), (vj['aab'], vj['aabBytes']), ('downloads/easypipe.apk', vj['apkBytes'])]:
            rr = p2.request.get(f'{BASE}/{path}')
            body_len = len(rr.body())
            check(f'라이브 {path} HTTP 200 · {size:,}B', rr.status == 200 and body_len == size, f'{rr.status} {body_len:,}B')
        c2.close()
        b.close()

    n = sum(1 for r in results if r[1])
    print(f'\n=== {n}/{len(results)} PASS ===')
    for f in [r for r in results if not r[1]]:
        print(' -', f[0], '::', f[2])


if __name__ == '__main__':
    main()
