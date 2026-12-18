#!/usr/bin/env python3
"""이지배관 v138 라이브(GitHub Pages) 확인 — 버전 배지 v138 · 📐 CAD 뷰 토글(밝은 바탕·외곽선·디테일) ·
끄면 다크 복귀 · H빔 파이프 랙(rack) · 콘솔 에러 0."""
import os

from playwright.sync_api import sync_playwright

URL = 'https://bks1029-ops.github.io/smile-piping-3d/index.html?v=138'
ROOT = '/workspace/projects/smile-piping-3d'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 1536, 'height': 900}, device_scale_factor=1)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text[:200]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append(str(e)[:300]))
        resp = pg.goto(URL, wait_until='networkidle')
        check('라이브 index.html?v=138 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 버전 배지 v138 · 웹 v138 · 앱 v1.0.49',
              ver and ver['t'] == 'v138' and '웹 v138 · 앱 v1.0.49' in (ver.get('title') or ''), str(ver))
        has_btn = pg.evaluate("() => !!document.querySelector('#btnCadView')")
        check('라이브 — 📐 CAD 뷰 버튼(#btnCadView) 있음', has_btn)

        # 쇼케이스 장면(랙 + 100A 라인: 플랜지·벨로우즈·게이트밸브·압력계·Y스트레이너)
        setup = pg.evaluate("""async () => {
          const a = window.__app;
          const S = await import('./js/store.js?v=138');
          try { a.closeModal(); a.setTutorial(false); a.setDrawerOpen(false); a.setPadOpen(false); } catch (e) {}
          a.followCursorIntoView = () => {}; a.afterDrawCamera = () => {}; a.focusNewEquipment = () => false; a.camAnim = null;
          a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
          a.selection = null; a.multiSel = []; a.multiMode = false;
          const y1 = 1.70, z1 = 0;
          const p1 = S.makePipe({ name: 'PL-100', bore: '100A', material: 'carbon', color: '#dcc23e', points: [{ x: -1.1, y: y1, z: z1 }, { x: 1.1, y: y1, z: z1 }] });
          a.state.pipes.push(p1);
          const rack = S.makeEquipment('rack', { name: 'RK-101', x: 0, y: 0, z: z1, w: 2.4, h: 1.6, d: 0.9 });
          const fl = S.makeEquipment('flange', { name: 'FL-101', x: -0.62, y: y1, z: z1, bore: '100A', dir: [1, 0, 0] });
          const bl = S.makeEquipment('bellows', { name: 'FJ-101', x: -0.34, y: y1, z: z1, bore: '100A', dir: [1, 0, 0] });
          const gv = S.makeEquipment('valve', { name: 'GV-101', x: 0.02, y: y1, z: z1, bore: '100A', dir: [1, 0, 0] });
          const pg0 = S.makeEquipment('gauge', { name: 'PG-101', x: 0.42, y: y1, z: z1, bore: '100A' });
          S.attachGaugeToPipe(a.state.pipes, pg0);
          const yv = S.makeEquipment('yvalve', { name: 'YV-101', x: 0.74, y: y1, z: z1, bore: '100A', dir: [1, 0, 0] });
          a.state.equipment.push(rack, fl, bl, gv, pg0, yv);
          a.rebuild();
          a.camera.position.set(2.45, 2.25, 4.35); a.controls.target.set(0.0, 1.25, 0.35);
          a.camera.lookAt(a.controls.target); a.controls.update();
          return { rack: !!S.EQUIP_TYPES.rack, bellows: bl.id };
        }""")
        check('라이브 — store.js v138 · EQUIP_TYPES.rack(H빔 파이프 랙) 있음', setup['rack'])
        pg.wait_for_timeout(300)
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(700)
        st = pg.evaluate("""() => {
          const a = window.__app; let edges = 0, inst = 0, bolts = 0;
          a.root.traverse((o) => { if (o.isLineSegments && o.userData.cadEdge) edges += 1;
            if (o.isInstancedMesh) { inst += 1; if (o.userData.flangeBolts) bolts += o.userData.flangeBolts.n; } });
          const labelCss = getComputedStyle(document.body).getPropertyValue('--x') || '';
          return { cad: a.cadView, body: document.body.classList.contains('cad-view'), bg: a.scene.background.getHexString(),
            edges, inst, bolts, stored: localStorage.getItem('smilePiping3D.cadView'), labelCss };
        }""")
        check('라이브 — 📐 CAD 뷰 켜짐: 밝은 바탕 f4f6f9 · body.cad-view · 외곽선·볼트 링 생성 · localStorage on',
              st['cad'] and st['body'] and st['bg'] == 'f4f6f9' and st['edges'] > 50 and st['inst'] > 0
              and st['bolts'] > 0 and st['stored'] == 'on',
              f"bg={st['bg']} edges={st['edges']} inst={st['inst']} bolts={st['bolts']}")
        # 벨로우즈 타이로드 4개
        tie = pg.evaluate("""(id) => { const a = window.__app; let t = 0;
          a.root.children.forEach((ch) => { if (ch.userData && ch.userData.pick && ch.userData.pick.id === id)
            ch.traverse((o) => { if (o.userData && o.userData.bellows) t = o.userData.bellows.tieRods; }); });
          return t; }""", setup['bellows'])
        check('라이브 — 벨로우즈(100A) 타이로드 4개', tie == 4, str(tie))
        pg.screenshot(path=os.path.join(ROOT, 'preview-v138-live.png'))

        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(650)
        off = pg.evaluate("""() => { const a = window.__app; let edges = 0, inst = 0;
          a.root.traverse((o) => { if (o.isLineSegments && o.userData.cadEdge) edges += 1; if (o.isInstancedMesh) inst += 1; });
          return { cad: a.cadView, body: document.body.classList.contains('cad-view'), bg: a.scene.background.getHexString(),
            edges, inst, stored: localStorage.getItem('smilePiping3D.cadView') }; }""")
        check('라이브 — CAD 뷰 끄기 → 다크(0d1014) 복귀 · 외곽선·디테일 0 · 저장 off',
              (not off['cad']) and (not off['body']) and off['bg'] == '0d1014' and off['edges'] == 0
              and off['inst'] == 0 and off['stored'] == 'off', str(off))

        check('라이브 콘솔·페이지 에러 0', not errs, str(errs[:2]) if errs else '없음')
        b.close()
    npass = sum(1 for _, ok, _ in results if ok)
    print(f'\n=== v138 라이브 확인: {npass}/{len(results)} PASS ===')
    for name, ok, d in results:
        if not ok:
            print('  FAIL', name, d)


if __name__ == '__main__':
    main()
