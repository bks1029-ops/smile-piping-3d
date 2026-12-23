#!/usr/bin/env python3
"""이지배관 v155 라이브(GitHub Pages) 확인 — #appVer v155 · ?v=155 · v155 표식(xzBlocked·anchorX) ·
티 분기관 ↔ EL-192 90° 엘보 입구 `↔️ 좌우 맞춤` → ΔX +836mm · 0.0mm · 이미 맞음 축 안내 ·
배관 중심선 ΔZ −300mm · version.json·download.html·APK/AAB 라이브 200 · 콘솔 0."""
import json

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d'
URL = f'{BASE}/index.html?v=155'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


SETUP = r"""
async () => {
  const a = window.__app;
  window.__three = await import('./vendor/three.module.js');
  const stUrl = performance.getEntriesByType('resource').map((e) => e.name).find((n) => n.includes('/js/store.js')) || './js/store.js';
  window.__store = await import(stUrl);
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.focusNewEquipment = () => false; a.afterDrawCamera = () => {}; a.followCursorIntoView = () => {}; a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
  hide(['#drawer', '#viewHud', '#hud', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#drawHud', '#handTip']);
  if (a.cmdMarker) a.cmdMarker.visible = false;
  window.__toast = () => { const els = document.querySelectorAll('#toastHost .toast'); return els.length ? els[els.length - 1].textContent : ''; };
  window.__camAt = (x, y, z, tx, ty, tz) => { const a = window.__app; a.camAnim = null;
    a.camera.position.set(x, y, z); a.controls.target.set(tx, ty, tz); a.controls.update(); a.markDirty && a.markDirty(); };
  window.__screenOf = (p) => { const r = a.renderer.domElement.getBoundingClientRect();
    const v = new window.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height }; };
  window.__tapAt = (p) => { const s = window.__screenOf(p); window.__app.handleCanvasTap({ clientX: s.x, clientY: s.y }); return s; };
  window.__clickProp = (sel) => { const el = document.querySelector('#propBody ' + sel); if (!el) return false; el.click(); return true; };
  window.__resetDraw = () => {
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute && a.cancelLinkRoute(); a.clearSelection && a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    a.dirFrame = 'plan';
    a.cmdBore = '80A'; a.cmdConn = 'none'; a.cmdMaterial = 'carbon';
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0;
    a.lastDirV = null; a.pending = null; a.fitAuto = false; a.diag45 = false;
    a.setCmdCursor({ x: 0, y: 0, z: 0 }, true);
    a.undoStack.length = 0;
    a.rebuild && a.rebuild();
  };
  // 재현 씬 — 수평 흑관 위 티 분기관 ↔ EL-192 90° 엘보 입구(가로 −X 포트)
  window.__sceneXZ = (zOff) => {
    const st = window.__store;
    window.__resetDraw();
    const zE = zOff == null ? 0 : zOff;
    const P = st.makePipe({ name: 'PL-101 흑관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: -1.2, y: 0.30, z: 0 }, { x: 1.2, y: 0.30, z: 0 }] });
    const tee = st.makeEquipment('tee', { name: 'TE-121 티 분기관', bore: '80A', bore1: '80A', bore2: '80A',
      x: -0.40, y: 0.30, z: 0, branch: 'up', rot: 0 });
    const el = st.makeEquipment('elbow', { name: 'EL-192 90° 엘보', bore: '80A',
      x: 0.55, y: 1.10, z: zE, inDir: [-1, 0, 0], outDir: [0, 0, 1] });
    a.state.pipes.push(P); a.state.equipment.push(tee, el);
    a.rebuild();
    window.__teeId = tee.id;
    const inlet = st.equipConnectFaces(el).find((f) => f.nid === 'legA');
    window.__inlet = { ...inlet.tip };
    window.__tapEl = { x: 0.55, y: 1.10, z: zE };
    window.__camAt(0.6, 1.8, 3.2, 0.05, 0.72, 0.05);
    return { tee: { x: tee.x, y: tee.y, z: tee.z }, inlet: inlet.tip };
  };
  window.__tee = () => { const e = a.state.equipment.find((x) => x.id === window.__teeId); return e ? { x: e.x, y: e.y, z: e.z } : null; };
  window.__xzInfo = () => { const a = window.__app; const t = window.__tee();
    const sup = t ? a.supportHorizontalAxisOf([{ spec: a.state.equipment.find((x) => x.id === window.__teeId) }]) : null;
    return { tee: t, sup, toast: window.__toast(), mode: !!a.pickAlignMode, undo: a.undoStack.length, lastMove: a.lastMove,
      dxInlet: t ? +(t.x - window.__inlet.x).toFixed(5) : null, dzInlet: t ? +(t.z - window.__inlet.z).toFixed(5) : null }; };
  window.__runXZ = () => { const a = window.__app; a.select('equipment', window.__teeId); a.propsGuardUntil = 0; a.propsGhostUntil = 0;
    return window.__clickProp('button[data-act="pickalign"]'); };
  // 배관 중심선 대상(기존)
  window.__scenePipe = () => {
    const st = window.__store;
    window.__resetDraw();
    const P1 = st.makePipe({ name: 'PL-201 기준 배관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: -0.5, y: 1.2, z: 0 }, { x: 0.5, y: 1.2, z: 0 }] });
    const P2 = st.makePipe({ name: 'PL-202 옮길 배관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: -0.5, y: 1.0, z: 0.3 }, { x: 0.5, y: 1.0, z: 0.3 }] });
    a.state.pipes.push(P1, P2);
    a.rebuild();
    window.__p2 = P2.id; window.__tgt = { x: 0.1, y: 1.2, z: 0 };
    window.__camAt(0.1, 2.5, 2.2, 0.1, 1.1, 0.1);
  };
  window.__pipePts = (id) => { const p = a.state.pipes.find((x) => x.id === id); return p ? p.points.map((q) => ({ ...q })) : null; };
  window.__selPipe2 = () => { const a = window.__app; a.select('pipe', window.__p2); a.propsGuardUntil = 0; a.propsGhostUntil = 0; };
  return true;
}
"""


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, has_touch=True, is_mobile=True)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.fitAuto','off');}catch(e){}")
        pg = c.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text[:200]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append('PERR ' + str(e)[:300]))
        resp = pg.goto(URL, wait_until='networkidle')
        check('라이브 index.html?v=155 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v155 (웹 v155 · 앱 v1.0.66)',
              ver and ver['t'] == 'v155' and 'v155' in ver['title'] and '1.0.66' in ver['title'], str(ver))
        src = pg.evaluate("""async () => {
            const m = await (await fetch('./js/main.js?v=155')).text();
            const i = await (await fetch('./index.html?v=155')).text();
            return { m155: (m.match(/\\?v=155/g) || []).length,
              old: (m.match(/\\?v=154/g) || []).length,
              main: m.includes('xzBlocked') && m.includes('const anchorX = isPipeSrc ? src.pf.p.x')
                && m.includes('rawX = tPoint.x - anchorX') && m.includes('좌우(X)') && m.includes('앞뒤(Z)')
                && m.includes('얹힌 배관(') && m.includes('res.avoidOf'),
              index: i.includes('>v155<') && i.includes('웹 v155 · 앱 v1.0.66') && i.includes('?v=155') && !i.includes('?v=154') };
        }""")
        check('라이브 스크립트 v155 — main.js ?v=155 12곳↑(구버전 0) · xzBlocked·anchorX·rawX·좌우(X)·앞뒤(Z)·얹힌 배관 안내 · index',
              src['m155'] >= 12 and src['old'] == 0 and src['main'] and src['index'], str(src))

        pg.evaluate(SETUP)
        pg.wait_for_timeout(150)

        # ① 재현 — 티 분기관 ↔ EL-192 90° 엘보 입구 · ↔️ 좌우 맞춤
        s1 = pg.evaluate("() => window.__sceneXZ(0)")
        pg.wait_for_timeout(280)
        okb = pg.evaluate("() => window.__runXZ()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tapEl)")
        pg.wait_for_timeout(400)
        a1 = pg.evaluate("() => window.__xzInfo()")
        check('라이브 재현(티 x −0.400 ↔ EL-192 입구 x 0.436) `↔️ 좌우 맞춤` → 티 X 0.436 (ΔX +836mm) · Y 0.30 · Z 0 유지',
              okb and abs(a1['tee']['x'] - 0.436) < 0.001 and abs(a1['tee']['y'] - 0.30) < 0.001
              and abs(a1['tee']['z']) < 0.001,
              f"tee={a1['tee']} inlet={s1['inlet']}")
        check('라이브 티 중심 = 엘보 입구 수직선상 0.0mm (ΔX·ΔZ 0.000m) · 얹힌 배관(X) 위 유지 · 토스트 `ΔX +836mm`·`EL-192 90° 엘보 입구`·`0.0mm`',
              abs(a1['dxInlet']) < 0.0005 and abs(a1['dzInlet']) < 0.0005 and a1['sup'] == 'x'
              and 'ΔX +836mm' in a1['toast'] and 'EL-192 90° 엘보 입구' in a1['toast'] and '0.0mm' in a1['toast']
              and a1['lastMove'] == '↔️ 좌우 맞춤 · EL-192 90° 엘보 입구 · 0.0mm (ΔX +836mm 이동)',
              f"dxInlet={a1['dxInlet']} dzInlet={a1['dzInlet']} toast={a1['toast']!r}")
        pg.evaluate("() => window.__runXZ()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tapEl)")
        pg.wait_for_timeout(350)
        a2 = pg.evaluate("() => window.__xzInfo()")
        check('라이브 다시 누름(이미 맞음) → 안 움직임 · `이미 EL-192 90° 엘보 입구와 좌우(X)·앞뒤(Z) 맞음 · 0.0mm`',
              abs(a2['tee']['x'] - 0.436) < 0.001 and a2['undo'] == a1['undo']
              and '좌우(X)·앞뒤(Z) 맞음' in a2['toast'] and '이미 EL-192 90° 엘보 입구' in a2['toast']
              and '0.0mm' in a2['toast'],
              f"toast={a2['toast']!r} undo={a2['undo']}")

        # ② 얹힌 배관 축만 맞고 Z +60mm 차이 — 안 움직임 + 이유 안내
        pg.evaluate("() => window.__sceneXZ(0.06)")
        pg.wait_for_timeout(280)
        pg.evaluate("() => { window.__runXZ(); }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tapEl)")
        pg.wait_for_timeout(400)
        a3 = pg.evaluate("() => window.__xzInfo()")
        pg.evaluate("() => window.__runXZ()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tapEl)")
        pg.wait_for_timeout(350)
        a4 = pg.evaluate("() => window.__xzInfo()")
        check('라이브 Z +60mm 차이 — X 로만 836mm 이동 후 다시 누르면 안 움직임 · `좌우(X) 이미 맞음 · 앞뒤(Z) +60mm 차이 — 얹힌 배관(X축) 위라 그 축으로만 이동합니다`',
              abs(a3['tee']['x'] - 0.436) < 0.001 and abs(a3['tee']['z']) < 0.001
              and 'ΔX +836mm' in a3['toast'] and 'ΔZ' not in a3['toast']
              and abs(a4['tee']['x'] - 0.436) < 0.001 and abs(a4['tee']['z']) < 0.001 and a4['undo'] == a3['undo']
              and '좌우(X) 이미 맞음' in a4['toast'] and '앞뒤(Z) +60mm 차이' in a4['toast']
              and '얹힌 배관(X축)' in a4['toast'],
              f"a3={a3['toast']!r} a4={a4['toast']!r}")

        # ③ 배관 중심선 대상(기존 동작) — ΔZ −300mm · 이미 맞음 축 안내
        pg.evaluate("() => window.__scenePipe()")
        pg.wait_for_timeout(280)
        pg.evaluate("() => { window.__selPipe2(); }")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign\"]')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tgt)")
        pg.wait_for_timeout(350)
        p1 = pg.evaluate("() => ({ pts: window.__pipePts(window.__p2), toast: window.__toast(), undo: window.__app.undoStack.length })")
        check('라이브 배관↔배관 ↔️ 좌우 맞춤 → Z 0.3 → 0 (ΔZ −300mm) · Y 1.0 유지 · `ΔZ -300mm`',
              abs(p1['pts'][0]['z']) < 0.0005 and abs(p1['pts'][0]['y'] - 1.0) < 0.0005
              and 'ΔZ -300mm' in p1['toast'] and p1['undo'] == 1,
              f"pts0={p1['pts'][0]} toast={p1['toast'][:70]!r}")
        pg.evaluate("() => { window.__selPipe2(); }")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign\"]')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tgt)")
        pg.wait_for_timeout(350)
        p2 = pg.evaluate("() => window.__toast()")
        check('라이브 이미 맞은 배관 중심선 → `일직선입니다 · 앞뒤(Z) 이미 맞음 · 0.0mm`',
              '일직선입니다' in p2 and '앞뒤(Z) 이미 맞음' in p2 and '0.0mm' in p2, f"toast={p2!r}")

        # ④ 예시 도면 회귀 + 콘솔 0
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
        check('라이브 version.json — 1.0.66 / 68 / v155',
              vj_resp.status == 200 and vj['versionName'] == '1.0.66' and vj['versionCode'] == 68 and vj['webVersion'] == 'v155',
              f"{vj['versionName']} / {vj['versionCode']} / {vj['webVersion']}")
        dl_resp = p2.goto(f'{BASE}/download.html', wait_until='networkidle')
        dl_txt = p2.inner_text('body')
        href = p2.evaluate("() => { const a = document.getElementById('apkBtn'); return a ? a.getAttribute('href') : ''; }")
        check('라이브 download.html — v1.0.66 · easypipe-v1.0.66.apk 링크 · 1.0.65 없음',
              dl_resp.status == 200 and 'v1.0.66' in dl_txt and '1.0.65' not in dl_txt
              and href.endswith('easypipe-v1.0.66.apk'), str(href))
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
