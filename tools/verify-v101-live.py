#!/usr/bin/env python3
"""v101 라이브 확인 — 배포된 https://bks1029-ops.github.io/smile-piping-3d/ 에서 2D·DXF가 실제로 동작하는지."""
import json
import time

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d/'
VER = '101'
results = []
T0 = [0.0]


def check(name, ok, detail=''):
    if not T0[0]:
        T0[0] = time.time()
    results.append((name, bool(ok), detail))
    print(f'[{time.time() - T0[0]:6.1f}s] ' + ('PASS ' if ok else 'FAIL ') + name
          + (f' — {detail}' if detail else ''))


with sync_playwright() as pw:
    b = pw.chromium.launch(args=['--disable-http-cache'])
    c = b.new_context(viewport={'width': 390, 'height': 844})
    p = c.new_page()
    errs = []
    p.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    p.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    p.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
    p.wait_for_function('window.__app && window.__app.state', timeout=40000)
    p.wait_for_timeout(2000)
    p.evaluate("""() => { const a = window.__app;
      try { localStorage.setItem('smilePiping3D.companyAsked','1'); localStorage.setItem('smilePiping3D.tutorialSeen','1'); } catch (e) {}
      try { a.finishCompanyAsk('이지배관'); } catch (e) {}
      try { a.closeModal(); } catch (e) {} }""")
    # 라이브 모듈이 v101 로 물려 있는지
    mods = p.evaluate("""() => fetch('./js/main.js').then((r) => r.text()).then((t) => ({
      v101: t.includes("twod.js?v=101") && t.includes("dxf.js?v=101"),
      old: /\\?v=(?:9[0-9]|100)(?!\\d)/.test(t) }))""")
    check('① 라이브 main.js 가 twod.js·dxf.js 를 v101 로 물고 있다', mods['v101'] and not mods['old'], json.dumps(mods))

    p.evaluate("() => window.__app.setMode('plan')")
    p.wait_for_timeout(600)
    p.evaluate("""async () => { const a = window.__app, st = await import('./js/store.js?v=101');
      a.clearAll({ silent: true });
      a.state.pipes.push(st.makePipe({ bore: '100A', name: 'CW',
        points: [{ x: 0, y: 1.5, z: 0 }, { x: 4, y: 1.5, z: 0 }] }));
      a.state.pipes.push(st.makePipe({ bore: '100A', name: 'CW',
        points: [{ x: 4, y: 1.5, z: 0 }, { x: 4, y: 2.7, z: 0 }] }));
      a.state.equipment.push(st.makeEquipment('tank', { x: 5, y: 0, z: 0, w: 1.4, h: 1.6, d: 1.4, name: 'T-101' }));
      a.repairJoints(a.state.pipes, []);
      a.rebuild();
      a.twoD.fit(); }""")
    p.wait_for_timeout(700)
    st = p.evaluate("""() => { const a = window.__app, t = a.twoD;
      const sheet = t.buildSheet();
      const texts = sheet.prims.filter((q) => q.k === 't').map((q) => q.s);
      return { mode: a.mode, canvas: getComputedStyle(document.getElementById('canvas2d')).display,
               scale: Math.round(t.cam.scale * 10) / 10, prims: sheet.prims.length,
               elbow: a.state.equipment.filter((e) => e.type === 'elbow').length,
               elLabel: texts.some((s) => s.includes('EL +1,500')),
               dim: texts.filter((s) => /^[\\d,]+$/.test(s)).slice(0, 3) }; }""")
    check('② 라이브 2D 평면 — 캔버스·배관 이중선·EL 라벨·치수·엘보',
          st['mode'] == 'plan' and st['canvas'] == 'block' and st['prims'] > 12
          and st['elbow'] >= 1 and st['elLabel'] and st['dim'], json.dumps(st, ensure_ascii=False))

    p.evaluate("() => window.__app.setMode('pid')")
    p.wait_for_timeout(600)
    pid = p.evaluate("""() => { const a = window.__app;
      const sheet = a.twoD.buildSheet();
      const texts = sheet.prims.filter((q) => q.k === 't').map((q) => q.s);
      return { mode: a.twoD.mode, tags: texts.filter((s) => /^L-\\d+/.test(s)), n: sheet.prims.length }; }""")
    check('③ 라이브 P&ID — 라인 번호가 있는 직교 계통도',
          pid['mode'] == 'pid' and len(pid['tags']) >= 2, json.dumps(pid, ensure_ascii=False))

    dxf = p.evaluate("""async () => { const a = window.__app;
      const dxf = await import('./js/dxf.js?v=101');
      const sheet = dxf.buildPlan(a.state, { dimAll: true });
      const txt = dxf.toDXF(sheet.prims, {});
      const back = dxf.parseDXF(txt);
      return { len: txt.length, ok: txt.includes('AC1024') && txt.trim().endsWith('EOF'),
               ent: back.stats, layers: back.layers.slice(0, 6).map((l) => l.name) }; }""")
    check('④ 라이브 DXF 내보내기·재해석 — AC1024 · 엔티티·레이어',
          dxf['ok'] and dxf['ent']['polyline'] >= 2 and 'PIPE' in dxf['layers']
          and 'DIM' in dxf['layers'] and 'TEXT' in dxf['layers'],
          json.dumps(dxf, ensure_ascii=False))

    dl = p.evaluate("""() => fetch('./download.html').then((r) => r.text()).then((t) => ({
      v: t.includes('easypipe-v1.0.13.apk'), name: t.includes('이지배관-v1.0.13.apk'),
      latest: t.includes('최신 v1.0.13'), sm: t.includes('스마일산업') }))""")
    check('⑤ download.html — v1.0.13 링크·최신 표기 (스마일산업 0건 유지)',
          dl['v'] and dl['name'] and dl['latest'] and not dl['sm'], json.dumps(dl, ensure_ascii=False))

    ovf = p.evaluate("() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth })")
    check('⑥ 라이브 가로 넘침 0 · 콘솔 오류 0', ovf['sw'] <= ovf['cw'] and not errs,
          json.dumps(ovf) + ' ' + '; '.join(errs[:3]))
    b.close()

passed = sum(1 for _, ok, _ in results if ok)
print(f'\n=== {passed}/{len(results)} PASS ===')
raise SystemExit(0 if passed == len(results) else 1)
