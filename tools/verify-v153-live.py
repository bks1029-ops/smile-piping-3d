#!/usr/bin/env python3
"""이지배관 v153 라이브(GitHub Pages) 확인 — #appVer v153 · ?v=153 · v153 코드 표식 ·
수직 체크밸브 좌·우 45° 제자리 회전(접합면 0.000m) · 맞춤 3종(높이/좌우/전체 일직선 → 초록 가이드) ·
직선 🔗 연결 1순위 · 엘보 단면 28각 · version.json·download.html·APK/AAB 라이브 200 · 콘솔 에러 0."""
import json

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d'
URL = f'{BASE}/index.html?v=153'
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
  window.__clickProp = (sel) => { const el = document.querySelector('#propBody ' + sel); if (!el) return false; el.click(); return true; };
  window.__sceneCheckVert = () => {
    const st = window.__store;
    window.__resetDraw();
    const valve = st.makeEquipment('check', { name: 'CV-101 체크밸브 (스윙)', bore: '80A', axis: 'y', x: 0, y: 0.6 + st.makeEquipment('check', { bore: '80A', axis: 'y', x: 0, y: 0.6, z: 0 }).w / 2, z: 0 });
    const faces = st.equipConnectFaces(valve);
    const fA = faces.find((f) => f.axis.y < -0.5), fB = faces.find((f) => f.axis.y > 0.5);
    const pBot = st.makePipe({ name: 'PL-101 하부 배관', bore: '80A', material: 'carbon', conn: 'none', points: [{ x: 0, y: 0.0, z: 0 }, { x: fA.tip.x, y: fA.tip.y, z: fA.tip.z }] });
    const pTop = st.makePipe({ name: 'PL-102 상부 배관', bore: '80A', material: 'carbon', conn: 'none', points: [{ x: fB.tip.x, y: fB.tip.y, z: fB.tip.z }, { x: fB.tip.x, y: fB.tip.y + 0.6, z: fB.tip.z }] });
    a.state.pipes.push(pBot, pTop); a.state.equipment.push(valve);
    a.rebuild();
    window.__valveId = valve.id; window.__fA = { ...fA.tip }; window.__fB = { ...fB.tip };
    window.__camAt(1.7, 1.75, 1.9, 0, 0.95, 0);
    return { mated: a.matedFaceCount(valve) };
  };
  window.__capture = (id) => {
    const st = window.__store;
    const el = a.state.equipment.find((e) => e.id === id);
    const fs = st.equipConnectFaces(el);
    const fA = fs.find((f) => f.nid === 'faceA') || fs[0], fB = fs.find((f) => f.nid === 'faceB') || fs[1];
    return { yaw: el.yaw == null ? 0 : el.yaw, fA: fA.tip, fB: fB.tip, flow: st.equipFlowAxis(el),
      gapA: window.__d3(fA.tip, window.__fA), gapB: window.__d3(fB.tip, window.__fB), toast: window.__toast() };
  };
  window.__sceneAlign = () => {
    const st = window.__store;
    window.__resetDraw();
    const P1 = st.makePipe({ name: 'PL-201 기준 배관', bore: '80A', material: 'carbon', conn: 'none', points: [{ x: -0.5, y: 1.2, z: 0 }, { x: 0.5, y: 1.2, z: 0 }] });
    const P2 = st.makePipe({ name: 'PL-202 옮길 배관', bore: '80A', material: 'carbon', conn: 'none', points: [{ x: -0.5, y: 1.0, z: 0.3 }, { x: 0.5, y: 1.0, z: 0.3 }] });
    a.state.pipes.push(P1, P2); a.rebuild();
    window.__p2 = P2.id; window.__tgt = { x: 0.1, y: 1.2, z: 0 };
    window.__camAt(0.1, 2.5, 2.2, 0.1, 1.1, 0.1);
    return { p2: P2.id };
  };
  window.__sceneLink = () => {
    const st = window.__store;
    window.__resetDraw();
    const P1 = st.makePipe({ name: 'PL-101 80A 배관', bore: '80A', material: 'carbon', conn: 'none', points: [{ x: -1.2, y: 1.0, z: 0 }, { x: 0, y: 1.0, z: 0 }] });
    const v0w = st.makeEquipment('valve', { bore: '80A', axis: 'y', x: 0, y: 1.0, z: 0 }).w;
    const valve = st.makeEquipment('valve', { name: 'GV-101 게이트밸브', bore: '80A', axis: 'y', x: 0, y: 1.0 + v0w / 2, z: 0 });
    const vf = st.equipConnectFaces(valve); const vTop = vf.find((f) => f.axis.y > 0.5);
    const P2 = st.makePipe({ name: 'PL-102 상부 배관', bore: '80A', material: 'carbon', conn: 'none', points: [{ x: vTop.tip.x, y: vTop.tip.y, z: vTop.tip.z }, { x: vTop.tip.x, y: vTop.tip.y + 0.5, z: vTop.tip.z }] });
    let tee = null, br = null;
    for (const brn of ['front', 'back']) {
      const t = st.makeEquipment('tee', { name: 'TE-122 티 분기관', bore: '80A', bore1: '80A', bore2: '80A', x: 1.5, y: 1.0, z: 0, rot: 90, branch: brn });
      const b = st.teePorts(t).find((p) => p.nid === 'branch');
      if (b.axis.x < -0.5) { tee = t; br = b; break; }
    }
    const tp = st.teePorts(tee);
    const runA = tp.find((p) => p.nid === 'runA'), runB = tp.find((p) => p.nid === 'runB');
    const R1 = st.makePipe({ name: 'PL-103', bore: '80A', material: 'carbon', conn: 'none', points: [{ x: runA.tip.x, y: runA.tip.y, z: runA.tip.z }, { x: runA.tip.x, y: runA.tip.y, z: runA.tip.z + 0.7 }] });
    const R2 = st.makePipe({ name: 'PL-104', bore: '80A', material: 'carbon', conn: 'none', points: [{ x: runB.tip.x, y: runB.tip.y, z: runB.tip.z }, { x: runB.tip.x, y: runB.tip.y, z: runB.tip.z - 0.7 }] });
    const pump = st.makeEquipment('pump', { name: 'P-101 펌프', x: 1.5, y: 0, z: 0.7, rot: 0 });
    a.state.pipes.push(P1, P2, R1, R2); a.state.equipment.push(valve, tee, pump);
    a.rebuild(); a.clearSelection();
    window.__A = { x: 0, y: 1.0, z: 0 }; window.__B = { ...br.tip };
    window.__camAt(0.9, 2.4, 2.6, 0.7, 1.0, 0);
    a.setCmdCursor({ ...window.__A }, true); a.cmdBore = '80A'; a.setLinkMode(true);
    return { A: window.__A, B: window.__B };
  };
  window.__lrInfo = () => {
    const a = window.__app; const lr = a.linkRoute;
    if (!lr) return { err: 'no linkRoute', toast: window.__toast() };
    const c = lr.cands[0];
    return { fromDir: lr.fromDir, toDir: lr.toDir, n: c.points.length, el: (c.elbows || []).length, straight: !!c.straight,
      col: c.colCount || 0, len: c.len, dAB: window.__d3(lr.from, lr.target.p), info: document.querySelector('#linkBarInfo').textContent,
      target: lr.target.label, nCands: lr.cands.length };
  };
  window.__sceneTeeElbow = () => {
    const st = window.__store;
    window.__resetDraw();
    const tee = st.makeEquipment('tee', { name: 'TE-101 티', x: 0, y: 1, z: 0, bore1: '80A', bore2: '80A', rot: 90, branch: 'up' });
    const br = st.teePorts(tee).find((p) => p.nid === 'branch');
    const F = st.elbowDims('elbow', '80A').face;
    const el = st.makeEquipment('elbow', { name: 'EL-101 엘보', x: br.tip.x, y: br.tip.y + F, z: br.tip.z, bore: '80A', inDir: [1, 0, 0], outDir: [0, -1, 0] });
    const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
    a.state.equipment.push(tee, el);
    a.rebuild();
    const tor = [];
    a.root.traverse((o) => { if (o.isMesh && o.geometry && o.geometry.type === 'TorusGeometry') tor.push(o.geometry.parameters.radialSegments); });
    return { gapB: window.__d3(br.tip, legB.tip), torus: tor };
  };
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
        check('라이브 index.html?v=153 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v153 (웹 v153 · 앱 v1.0.64)',
              ver and ver['t'] == 'v153' and 'v153' in ver['title'] and '1.0.64' in ver['title'], str(ver))
        src = pg.evaluate("""async () => {
            const m = await (await fetch('./js/main.js?v=153')).text();
            const bd = await (await fetch('./js/builders.js?v=153')).text();
            const i = await (await fetch('./index.html?v=153')).text();
            return { m153: (m.match(/\\?v=153/g) || []).length,
              old: (m.match(/\\?v=152/g) || []).length,
              main: m.includes('data-act="pickaligny"') && m.includes('data-act="pickalign3d"')
                && m.includes('spinInPlace') && m.includes('straightSkip') && m.includes('skippedBends')
                && m.includes('outDirAtCursor(p, toward)')
                && m.includes('최소 50mm 한계 — 더 못 움직임 (같이 선택해서 이동)')
                && m.includes('pool.forEach((c) => { if (c.straight && !res.includes(c)) res.push(c); });'),
              build: bd.includes('TorusGeometry(R, r, PIPE_SEG, 30, Math.PI / 2)') && bd.includes('TorusGeometry(R, r, PIPE_SEG, 26, A)')
                && !bd.includes('TorusGeometry(R, r, 14'),
              index: i.includes('>v153<') && i.includes('웹 v153 · 앱 v1.0.64') && i.includes('?v=153') && !i.includes('?v=152') };
        }""")
        check('라이브 스크립트 v153 — main.js ?v=153 12곳↑(구버전 0) · v153 표식 · builders 엘보 28각 · index',
              src['m153'] >= 12 and src['old'] == 0 and src['main'] and src['build'] and src['index'], str(src))

        pg.evaluate(SETUP)
        pg.wait_for_timeout(150)

        # ① 수직 체크밸브 좌·우 45° 제자리 회전 — 접합면 0.000m
        s1 = pg.evaluate("() => window.__sceneCheckVert()")
        pg.wait_for_timeout(250)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__valveId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__clickProp('button[data-act=\"rot3\"][data-k=\"yaw\"][data-d=\"45\"]')")
        pg.wait_for_timeout(300)
        r1 = pg.evaluate("() => window.__capture(window.__valveId)")
        check('라이브 수직 체크밸브(양쪽 물림) `↻ 우 45°` — yaw 45° · flow 세로 유지 · 양쪽 접합면 0.000m · 토스트 `접합면 0.0mm 유지`',
              s1['mated'] == 2 and r1['yaw'] == 45 and abs(r1['flow']['y'] - 1) < 1e-3
              and r1['gapA'] < 0.0005 and r1['gapB'] < 0.0005 and '접합면 0.0mm 유지' in r1['toast'] and '물려' not in r1['toast'],
              f"mated={s1['mated']} yaw={r1['yaw']} gaps={r1['gapA']:.6f}/{r1['gapB']:.6f} toast={r1['toast'][:60]}")

        # ② 맞춤 3종 — 🎯 전체 일직선 → 초록 가이드 + Undo / ↕️ 높이 맞춤
        pg.evaluate("() => window.__sceneAlign()")
        pg.wait_for_timeout(250)
        pg.evaluate("() => { const a = window.__app; a.select('pipe', window.__p2); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(200)
        chips = pg.evaluate("""() => { const q = (s) => !!document.querySelector('#propBody ' + s);
          return { y: q('button[data-act="pickaligny"]'), xz: q('button[data-act="pickalign"]'), all: q('button[data-act="pickalign3d"]') }; }""")
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign3d\"]')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tgt)")
        pg.wait_for_timeout(350)
        a3 = pg.evaluate("""() => { const a = window.__app; const p = a.state.pipes.find((x) => x.id === window.__p2);
          return { pts: p.points.map((q) => ({ ...q })), toast: window.__toast(), undo: a.undoStack.length,
            guides: (a.axisGuides || []).map((g) => ({ aligned: g.aligned, color: g.color })) }; }""")
        check('라이브 맞춤 3종 칩(↕️·↔️·🎯) · 🎯 전체 일직선 → (y 1.2 · z 0) · `ΔY +200mm`·`ΔZ -300mm` · 가상 연장선 초록',
              chips['y'] and chips['xz'] and chips['all'] and abs(a3['pts'][0]['y'] - 1.2) < 0.0005 and abs(a3['pts'][0]['z']) < 0.0005
              and '전체 일직선' in a3['toast'] and 'ΔY +200mm' in a3['toast'] and 'ΔZ -300mm' in a3['toast']
              and any(g['aligned'] and g['color'] == '#4ade80' for g in a3['guides']) and a3['undo'] == 1,
              f"pts0={a3['pts'][0]} toast={a3['toast'][:70]} guides={a3['guides'][:1]}")

        # ③ 직선 🔗 연결 1순위 (사진 34874 재현)
        pg.evaluate("() => window.__sceneLink()")
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(400)
        lr = pg.evaluate("() => window.__lrInfo()")
        check('라이브 80A 배관 끝↔TE-122 티 분기 — 출발 방향 +X(밸브 면 법선 아님) · 1순위 직선 [A,B](점 2 · 엘보 0 · straight · 충돌 0)',
              'err' not in lr and lr['fromDir']['x'] > 0.99 and abs(lr['fromDir']['y']) < 0.01
              and lr['n'] == 2 and lr['el'] == 0 and lr['straight'] and lr['col'] == 0
              and abs(lr['len'] - lr['dAB']) < 0.002 and '엘보' not in lr['info'] and 'TE-122' in lr['target'],
              str(lr)[:260])

        # ④ 티↔엘보 0.000m · 엘보 단면 28각
        te = pg.evaluate("() => window.__sceneTeeElbow()")
        check('라이브 티↔엘보 0.000m · 엘보 토러스 단면 28각(PIPE_SEG)', te['gapB'] < 1e-5 and len(te['torus']) >= 1 and all(t == 28 for t in te['torus']),
              str(te))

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
        check('라이브 version.json — 1.0.64 / 66 / v153',
              vj_resp.status == 200 and vj['versionName'] == '1.0.64' and vj['versionCode'] == 66 and vj['webVersion'] == 'v153',
              f"{vj['versionName']} / {vj['versionCode']} / {vj['webVersion']}")
        dl_resp = p2.goto(f'{BASE}/download.html', wait_until='networkidle')
        dl_txt = p2.inner_text('body')
        check('라이브 download.html — v1.0.64 · easypipe-v1.0.64.apk 링크 · 1.0.63 없음',
              dl_resp.status == 200 and 'v1.0.64' in dl_txt and '1.0.63' not in dl_txt,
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
