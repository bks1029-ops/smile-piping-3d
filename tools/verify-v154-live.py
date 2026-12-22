#!/usr/bin/env python3
"""이지배관 v154 라이브(GitHub Pages) 확인 — #appVer v154 · ?v=154 · v154 표식(margin 0.002 · avoidOf · 피함) ·
근접 통과(20~35mm) → 직선 [A,B] 1순위 충돌 0 · 실제 관통 → 우회 + 부품명 표시 + 🔀 다른 길 직선 후보 ·
version.json·download.html·APK/AAB 라이브 200 · 콘솔 에러 0."""
import json

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d'
URL = f'{BASE}/index.html?v=154'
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
  window.__d3 = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z);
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
  window.__scene154 = (mode) => {
    const st = window.__store;
    window.__resetDraw();
    const OD = 0.0891;
    const P1 = st.makePipe({ name: 'PL-101 80A 배관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: -1.2, y: 1.0, z: 0 }, { x: 0, y: 1.0, z: 0 }] });
    const v0w = st.makeEquipment('valve', { bore: '80A', axis: 'y', x: 0, y: 1.0, z: 0 }).w;
    const valve = st.makeEquipment('valve', { name: 'GV-101 게이트밸브', bore: '80A', axis: 'y', x: 0, y: 1.0 + v0w / 2, z: 0 });
    const vf = st.equipConnectFaces(valve); const vTop = vf.find((f) => f.axis.y > 0.5);
    const P2 = st.makePipe({ name: 'PL-102 상부 배관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: vTop.tip.x, y: vTop.tip.y, z: vTop.tip.z }, { x: vTop.tip.x, y: vTop.tip.y + 0.5, z: vTop.tip.z }] });
    let tee = null, br = null;
    for (const brn of ['front', 'back']) {
      const t = st.makeEquipment('tee', { name: 'TE-123 티 분기관', bore: '80A', bore1: '80A', bore2: '80A', x: 1.5, y: 1.0, z: 0, rot: 90, branch: brn });
      const b = st.teePorts(t).find((p) => p.nid === 'branch');
      if (b.axis.x < -0.5) { tee = t; br = b; break; }
    }
    const tp = st.teePorts(tee);
    const runA = tp.find((p) => p.nid === 'runA'), runB = tp.find((p) => p.nid === 'runB');
    const R1 = st.makePipe({ name: 'PL-103', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: runA.tip.x, y: runA.tip.y, z: runA.tip.z }, { x: runA.tip.x, y: runA.tip.y, z: runA.tip.z + 0.7 }] });
    const R2 = st.makePipe({ name: 'PL-104', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: runB.tip.x, y: runB.tip.y, z: runB.tip.z }, { x: runB.tip.x, y: runB.tip.y, z: runB.tip.z - 0.7 }] });
    const pump = st.makeEquipment('pump', { name: 'P-101 펌프', x: 1.5, y: 0, z: 0.7, rot: 0 });
    a.state.pipes.push(P1, P2, R1, R2); a.state.equipment.push(valve, tee, pump);
    if (mode === 'near') {
      a.state.pipes.push(
        st.makePipe({ name: 'PL-150 근접 상부 배관', bore: '80A', material: 'carbon', conn: 'none',
          points: [{ x: 0.55, y: 1.0 + OD + 0.025, z: 0 }, { x: 1.15, y: 1.0 + OD + 0.025, z: 0 }] }),
        st.makePipe({ name: 'PL-151 근접 옆 배관', bore: '80A', material: 'carbon', conn: 'none',
          points: [{ x: 0.2, y: 1.0, z: OD + 0.030 }, { x: 1.1, y: 1.0, z: OD + 0.030 }] }),
        st.makePipe({ name: 'PL-152 근접 수직 배관', bore: '80A', material: 'carbon', conn: 'none',
          points: [{ x: 0.35, y: 1.0 + OD + 0.020, z: 0 }, { x: 0.35, y: 1.9, z: 0 }] }));
    } else if (mode === 'real') {
      a.state.pipes.push(st.makePipe({ name: 'PL-160 가로막는 배관', bore: '80A', material: 'carbon', conn: 'none',
        points: [{ x: 0.7, y: 0.4, z: 0 }, { x: 0.7, y: 1.6, z: 0 }] }));
    }
    a.rebuild(); a.clearSelection();
    window.__A = { x: 0, y: 1.0, z: 0 }; window.__B = { ...br.tip };
    window.__camAt(0.9, 2.2, 2.6, 0.7, 1.02, 0);
    a.setCmdCursor({ ...window.__A }, true); a.cmdBore = '80A'; a.setLinkMode(true); a.linkRoute = null;
    return { A: window.__A, B: window.__B };
  };
  window.__obsPad = () => {
    const a = window.__app; const obs = a.linkObstacles('80A');
    const p = obs.find((o) => o.kind === 'pipe' && /PL-150/.test(o.name || '')) || obs.find((o) => o.kind === 'pipe');
    const e = obs.find((o) => o.kind === 'equipment');
    return { pipePad: p ? +((p.box.max.y - Math.max(...p.segs.map((s) => Math.max(s[0].y, s[1].y))) - p.r - 0.04455)).toFixed(5) : null,
      eqPad: e && e.rawBox ? +(e.rawBox.min.x - e.box.min.x - 0.04455).toFixed(5) : null };
  };
  window.__lrInfo = () => {
    const a = window.__app; const lr = a.linkRoute;
    if (!lr) return { err: 'no linkRoute', toast: window.__toast() };
    const cands = lr.cands.map((c) => ({ n: c.points.length, el: (c.elbows || []).length, len: +(c.len || 0).toFixed(3),
      straight: !!c.straight, col: c.colCount || 0, hits: (c.colHits || []).map((h) => h.name) }));
    return { cands, idx: lr.index, info: document.querySelector('#linkBarInfo').textContent, toast: window.__toast(),
      target: lr.target.label, preview: !!a.linkPreviewObj, bar: !document.querySelector('#linkBar').hidden };
  };
  window.__clickAlt = () => { const b = document.querySelector('#linkBarAlt'); if (!b || b.disabled) return false; b.click(); return true; };
  window.__previewPts = () => { const o = window.__app.linkPreviewObj; if (!o || !o.geometry) return 0;
    return o.geometry.attributes.position.count; };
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
        check('라이브 index.html?v=154 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v154 (웹 v154 · 앱 v1.0.65)',
              ver and ver['t'] == 'v154' and 'v154' in ver['title'] and '1.0.65' in ver['title'], str(ver))
        src = pg.evaluate("""async () => {
            const m = await (await fetch('./js/main.js?v=154')).text();
            const i = await (await fetch('./index.html?v=154')).text();
            return { m154: (m.match(/\\?v=154/g) || []).length,
              old: (m.match(/\\?v=153/g) || []).length,
              two: (m.match(/const margin = 0\\.002;/g) || []).length,
              oldMargin: (m.match(/const margin = 0\\.05;/g) || []).length,
              main: m.includes('res.avoidOf') && m.includes('피함') && m.includes('res.splice(1, 0, c)')
                && m.includes('if (!res.includes(shortest) && res.length < 8) res.push(shortest);')
                && m.includes('직선은 🔀 다른 길'),
              index: i.includes('>v154<') && i.includes('웹 v154 · 앱 v1.0.65') && i.includes('?v=154') && !i.includes('?v=153') };
        }""")
        check('라이브 스크립트 v154 — main.js ?v=154 12곳↑(구버전 0) · margin 0.002 ×2(0.05 0) · avoidOf·피함·직선 2번째·최단 유지 · index',
              src['m154'] >= 12 and src['old'] == 0 and src['two'] == 2 and src['oldMargin'] == 0 and src['main'] and src['index'],
              str(src))

        pg.evaluate(SETUP)
        pg.wait_for_timeout(150)

        # ① 근접 통과 → 직선 1순위 · 충돌 0
        pg.evaluate("() => window.__scene154('near')")
        pg.wait_for_timeout(250)
        pad = pg.evaluate("() => window.__obsPad()")
        check('라이브 상자 여유 패딩 0.002m — 배관·장비 (종전 0.05)',
              pad['pipePad'] is not None and abs(pad['pipePad'] - 0.002) < 0.0005
              and pad['eqPad'] is not None and abs(pad['eqPad'] - 0.002) < 0.0005, str(pad))
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(400)
        lr = pg.evaluate("() => window.__lrInfo()")
        okn = 'err' not in lr
        c0 = lr['cands'][0] if okn else {}
        check('라이브 근접(20/25/30mm) → 직선 [A,B] 1순위 (점 2 · 엘보 0 · straight · 충돌 0) · 미리보기 점 2개 · `피함`/`우회` 없음',
              okn and c0.get('n') == 2 and c0.get('el') == 0 and c0.get('straight') and c0.get('col') == 0
              and pg.evaluate("() => window.__previewPts()") == 2
              and '피함' not in lr['info'] and '우회' not in lr['toast'] and '우회' not in lr['info'],
              f"c0={c0} info={lr.get('info')!r} toast={lr.get('toast')!r}")

        # ② 실제 관통 → 우회 1순위 + 피한 부품 이름 + 🔀 다른 길 직선 후보
        pg.evaluate("() => window.__scene154('real')")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(400)
        lrb = pg.evaluate("() => window.__lrInfo()")
        okr = 'err' not in lrb
        cb = lrb['cands'][0] if okr else {}
        straights = [(i, cc) for i, cc in enumerate(lrb['cands']) if cc['straight']] if okr else []
        check('라이브 실제 관통(PL-160) → 1순위 우회로 (직선 아님 · 엘보 ≥ 2 · col 0) · 직선 후보 idx 1 · hits `PL-160 가로막는 배관`',
              okr and (not cb.get('straight')) and cb.get('el', 0) >= 2 and cb.get('col') == 0
              and len(straights) >= 1 and straights[0][0] == 1 and straights[0][1]['col'] >= 1
              and any('PL-160' in h for h in straights[0][1]['hits']),
              f"c0={cb} straight={straights[:1]}")
        check('라이브 #linkBarInfo `↪ PL-160 가로막는 배관 피함` · 토스트 `🚧 PL-160 … 걸려 우회 — 직선은 🔀 다른 길`',
              okr and '피함' in lrb['info'] and 'PL-160 가로막는 배관' in lrb['info'] and '80A' in lrb['info']
              and '🚧' in lrb['toast'] and 'PL-160' in lrb['toast'] and '우회' in lrb['toast'] and '다른 길' in lrb['toast'],
              f"info={lrb.get('info')!r} toast={lrb.get('toast')!r}")
        alt_ok = pg.evaluate("() => window.__clickAlt()")
        pg.wait_for_timeout(350)
        lr1 = pg.evaluate("() => window.__lrInfo()")
        c1 = lr1['cands'][lr1['idx']] if 'err' not in lr1 else {}
        check('라이브 `🔀 다른 길` 1회 → 직선 후보 (idx 1 · 점 2 · 엘보 0 · straight · col ≥ 1) · `⚠ 장애물`·`겹침` 안내',
              alt_ok and lr1['idx'] == 1 and c1.get('n') == 2 and c1.get('el') == 0 and c1.get('straight') and c1.get('col', 0) >= 1
              and '⚠ 장애물' in lr1['info'] and '겹침' in lr1['info'] and '피함' not in lr1['info']
              and pg.evaluate("() => window.__previewPts()") == 2,
              f"idx={lr1.get('idx')} c1={c1} info={lr1.get('info')!r}")

        # ③ 예시 도면 회귀 + 콘솔 0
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
        check('라이브 version.json — 1.0.65 / 67 / v154',
              vj_resp.status == 200 and vj['versionName'] == '1.0.65' and vj['versionCode'] == 67 and vj['webVersion'] == 'v154',
              f"{vj['versionName']} / {vj['versionCode']} / {vj['webVersion']}")
        dl_resp = p2.goto(f'{BASE}/download.html', wait_until='networkidle')
        dl_txt = p2.inner_text('body')
        check('라이브 download.html — v1.0.65 · easypipe-v1.0.65.apk 링크 · 1.0.64 없음',
              dl_resp.status == 200 and 'v1.0.65' in dl_txt and '1.0.64' not in dl_txt
              and p2.evaluate("() => { const a = document.getElementById('apkBtn'); return a ? a.getAttribute('href') : ''; }").endswith('easypipe-v1.0.65.apk'),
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
