#!/usr/bin/env python3
"""이지배관 v137 라이브(GitHub Pages) 확인 — 버전 배지 · 예시 도면 2D 10보기 치수 · 접힘 치수 막대 ·
2D 맞춤 safe rect · MASK 펌프 호 · 🧲 맞춤 이미 맞음 안내 · 👁️ 이 배관만 보기 큰 장비 유지."""
import os

from playwright.sync_api import sync_playwright

URL = 'https://bks1029-ops.github.io/smile-piping-3d/index.html?v=137'
ROOT = '/workspace/projects/smile-piping-3d'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 1536, 'height': 743}, device_scale_factor=1)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text[:200]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append(str(e)[:300]))
        resp = pg.goto(URL, wait_until='networkidle')
        check('라이브 index.html?v=137 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 버전 배지 v137 · 웹 v137 · 앱 v1.0.48',
              ver and ver['t'] == 'v137' and '웹 v137 · 앱 v1.0.48' in (ver.get('title') or ''), str(ver))

        pg.evaluate("""() => { const a = window.__app; try { a.closeModal(); a.setTutorial(false); a.setDrawerOpen(false); a.setPadOpen(false); } catch (e) {} }""")
        # 2D 평면으로 간 뒤 예시 도면 불러오기 — v137 에서는 3D 경로로 만들어 직각 1,000/500 이어야
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(450)
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1500)
        ex = pg.evaluate("""() => { const a = window.__app;
          const p = a.state.pipes.map((q) => q.points);
          return { mode: a.mode, n: p.length,
            l1: Math.abs(p[0][1].x - p[0][0].x), l2: p.length > 1 ? Math.abs(p[1][1].z - p[1][0].z) : 0 }; }""")
        check('라이브 — 2D에서 예시 도면 불러오기 → 1,000(X)·500(Z) 직각 (1,500 합침 없음)',
              ex['mode'] == 'plan' and ex['n'] == 2 and abs(ex['l1'] - 1.0) < 1e-6 and abs(ex['l2'] - 0.5) < 1e-6, str(ex))

        dims = {}
        for mode in ['plan', 'pid']:
            pg.locator(f'#modeBar [data-mode="{mode}"]').click()
            pg.wait_for_timeout(400)
            for view in ['top', 'front', 'side', 'iso-l', 'iso-r']:
                pg.locator(f'#twoViews [data-view="{view}"]').click()
                pg.wait_for_timeout(350)
                d = pg.evaluate("""() => { const t = window.__app.twoD; const s = t.sheet;
                  return { dims: s ? s.prims.filter((p) => p.k === 't' && p.layer === 'DIM').map((p) => p.s) : [],
                    bars: s ? s.prims.filter((p) => p.layer === 'DIM' && p.k === 'l' && !p.thin).length : 0,
                    arrows: s ? s.prims.filter((p) => p.layer === 'DIM' && p.k === 'f').length : 0 }; }""")
                dims[mode + ':' + view] = d
        all10 = all(('1,000' in v['dims']) and ('500' in v['dims']) and ('1,500' not in v['dims']) for v in dims.values())
        check('라이브 — 2D·P&ID 10보기 모두 1,000·500 분리 치수(1,500 없음)', all10 and len(dims) == 10,
              '10/10' if all10 else str({k: v['dims'] for k, v in dims.items() if not (('1,000' in v['dims']) and ('500' in v['dims']))}))
        check('라이브 — 2D 측면 접힘 치수 막대 + 화살촉(치수선 모양)',
              dims['plan:side']['bars'] >= 2 and dims['plan:side']['arrows'] >= 2, str(dims['plan:side']))

        # 2D 평면 맞춤 — 왼쪽 도구 패널과 겹침 0
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(350)
        pg.locator('#twoViews [data-view="top"]').click()
        pg.wait_for_timeout(400)
        m = pg.evaluate("""() => { const t = window.__app.twoD; const bb = t.sheetBounds(t.sheet);
          const p0 = t.toScreen(bb.min[0], bb.min[1]), p1 = t.toScreen(bb.max[0], bb.max[1]);
          const box = { l: Math.min(p0[0], p1[0]), r: Math.max(p0[0], p1[0]) };
          const dw = document.getElementById('drawer').getBoundingClientRect();
          return { boxL: Math.round(box.l), drawerR: Math.round(dw.right) }; }""")
        check('라이브 — 2D 평면 맞춤: 도면 왼쪽 경계가 왼쪽 패널 오른쪽(≥)에 있다',
              m['boxL'] >= m['drawerR'], str(m))

        # 2D 측면 — MASK 판 1.05r · 펌프 외곽 원과 교차 0
        pg.locator('#twoViews [data-view="side"]').click()
        pg.wait_for_timeout(450)
        mk = pg.evaluate("""() => { const t = window.__app.twoD; const s = t.sheet;
          const masks = s.prims.filter((p) => p.layer === 'MASK').map((p) => {
            const xs = p.pts.map((q) => q[0]), ys = p.pts.map((q) => q[1]);
            const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2;
            return { cx, cy, rr: Math.max(...p.pts.map((q) => Math.hypot(q[0] - cx, q[1] - cy))) };
          });
          const circ = s.prims.filter((p) => p.layer === 'EQUIP' && p.k === 'c').map((p) => ({ c: p.c, r: p.r }));
          return { n: masks.length, masks, circ }; }""")
        pump = mk['circ'][0] if mk['circ'] else None
        arc_bad = []
        if pump:
            for mm in mk['masks']:
                d = ((mm['cx'] - pump['c'][0]) ** 2 + (mm['cy'] - pump['c'][1]) ** 2) ** 0.5
                if abs(d - pump['r']) < mm['rr'] - 1e-4:
                    arc_bad.append(round(abs(d - pump['r']), 4))
        check('라이브 — 2D 측면 MASK 3개(≤1.05r급) · 펌프 원 호 교차 0', mk['n'] >= 3 and pump and not arc_bad,
              f"n={mk['n']} r={pump['r'] if pump else None} arc_bad={arc_bad}")

        # 🧲 맞춤 — 이미 맞은 밸브
        pg.locator('#modeBar [data-mode="3d"]').click()
        pg.wait_for_timeout(500)
        pg.evaluate("""() => { const a = window.__app; const S = a.__store || null; }""")
        pg.evaluate("""async () => { const a = window.__app; a.__store = await import('./js/store.js?v=137');
          a.__clear = () => { a.focusView = null; a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
            a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null; a.pending = null; a.diag45 = false;
            a.lastDirV = null; a.undoStack = []; a.magnetSnap = true; a.rebuild(); };
          a.__clear();
          const S = a.__store; const z = 2.0, X = 1.0;
          const p1 = S.makePipe({ name: 'PL-LOW', bore: '50A', material: 'carbon', color: '#8b5cf6', points: [{ x: X, y: 0.0, z }, { x: X, y: 0.5, z }] });
          a.state.pipes.push(p1);
          const v = S.makeEquipment('valve', { name: 'GV-101 게이트밸브', x: X, y: 0.57, z, bore: '50A', dir: [0, 1, 0] });
          a.state.equipment.push(v);
          const p2 = S.makePipe({ name: 'PL-MID', bore: '50A', material: 'carbon', color: '#8b5cf6', points: [{ x: X, y: 0.64, z }, { x: X, y: 0.89, z }] });
          a.state.pipes.push(p2);
          a.rebuild(); a.select('equipment', v.id); a.propsGuardUntil = 0; a.propsGhostUntil = 0; window.__vid = v.id;
        }""")
        pg.wait_for_timeout(250)
        pg.locator('#props [data-act="alignsnap"]').click()
        pg.wait_for_timeout(250)
        toast = pg.evaluate("() => (document.querySelector('#toastHost .toast') || {}).textContent || ''")
        check('라이브 — 이미 맞은 밸브 🧲 맞춤 → "이미 … 맞아 있습니다 (0.0mm)"',
              ('이미' in toast) and ('맞아 있습니다' in toast) and ('0.0mm' in toast) and ('60mm 안에' not in toast), toast[:70])

        # 👁️ 이 배관만 보기 — 큰 장비 유지
        iso = pg.evaluate("""() => { const a = window.__app; const S = a.__store;
          a.__clear();
          const pump = S.makeEquipment('pump', { name: 'PUMP-101', x: 0, y: 0, z: 0, bore: '50A' });
          const tank = S.makeEquipment('tank', { name: 'TK-101', x: 6.0, y: 0, z: 1.0, bore: '50A' });
          const pA = S.makePipe({ name: 'PL-A', bore: '50A', material: 'carbon', points: [{ x: 1.0, y: 0.5, z: 0 }, { x: 2.5, y: 0.5, z: 0 }] });
          const pB = S.makePipe({ name: 'PL-B', bore: '50A', material: 'carbon', points: [{ x: 4.0, y: 0.5, z: 3.0 }, { x: 5.5, y: 0.5, z: 3.0 }] });
          a.state.equipment.push(pump, tank); a.state.pipes.push(pA, pB); a.rebuild();
          a.select('pipe', pA.id); a.propsGuardUntil = 0; a.propsGhostUntil = 0;
          return { pump: pump.id, tank: tank.id, pB: pB.id }; }""")
        pg.wait_for_timeout(250)
        pg.locator('#propBody [data-act="focusisolate"]').click()
        pg.wait_for_timeout(300)
        st = pg.evaluate("""(ids) => { const a = window.__app;
          let pumpVis = false, pBVis = null;
          a.root.children.forEach((ch) => { const pk = ch.userData && ch.userData.pick; if (!pk) return;
            if (pk.kind === 'equipment' && pk.id === ids.pump) pumpVis = ch.visible;
            if (pk.kind === 'pipe' && pk.id === ids.pB) pBVis = ch.visible; });
          return { pumpVis, pBVis, tankVis: a.focusSpecVisible('equipment', ids.tank), info: document.querySelector('#focusInfo').textContent }; }""", iso)
        check('라이브 — 이 배관만 보기: 큰 장비(펌프·탱크) 보임 · 다른 배관 숨김 · 배너 (장비 포함)',
              st['pumpVis'] and st['tankVis'] and (st['pBVis'] is False) and ('(장비 포함)' in st['info']), str(st))

        pg.screenshot(path=os.path.join(ROOT, 'preview-v137-live.png'))
        check('라이브 콘솔·페이지 에러 0', not errs, str(errs[:2]) if errs else '없음')
        b.close()
    npass = sum(1 for _, ok, _ in results if ok)
    print(f'\n=== v137 라이브 확인: {npass}/{len(results)} PASS ===')
    for name, ok, d in results:
        if not ok:
            print('  FAIL', name, d)


if __name__ == '__main__':
    main()
