#!/usr/bin/env python3
"""이지배관 v151 라이브(GitHub Pages) 확인 — 버전 배지 v151 · 미세 각도 배관 명령 시 불필요한 엘보 차단 ·
엘보 출구 10°·18° 어긋 `50a 오른 100` → 엘보 추가 0 · 직관 끝 15° 어긋 `오른 500` → 엘보 0 ·
큰 꺾임 90°·70°(bend 70)·45°(elbow45) 엘보 1개 · v150·v149 회귀 · 예시 도면 ·
version.json·download.html·APK/AAB 라이브 200 · 콘솔 에러 0."""
import json

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d'
URL = f'{BASE}/index.html?v=151'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


SETUP = r"""
async () => {
  const a = window.__app;
  window.__three = await import('./vendor/three.module.js');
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
  window.__screenVecs = () => {
    const f = a.camera.getWorldDirection(new window.__three.Vector3()); f.y = 0; f.normalize();
    return { fwd: { x: f.x, y: 0, z: f.z }, right: { x: -f.z, y: 0, z: f.x } };
  };
  window.__camRight = (beta, target) => {
    const b = beta * Math.PI / 180;
    const f = new window.__three.Vector3(-Math.sin(b), -0.55, -Math.cos(b)).normalize();
    a.camAnim = null;
    a.camera.position.set(target.x - f.x * 4, target.y - f.y * 4, target.z - f.z * 4);
    a.controls.target.set(target.x, target.y, target.z);
    a.controls.update();
    a.markDirty && a.markDirty();
  };
  window.__resetDraw = (opt) => {
    const o = opt || {};
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute && a.cancelLinkRoute(); a.clearSelection && a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    a.dirFrame = o.frame === 'plan' ? 'plan' : 'me'; a.highlightPad && a.highlightPad();
    a.cmdBore = o.bore || '50A'; a.cmdConn = 'none'; a.cmdMaterial = 'carbon';
    a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.setCmdCursor({ x: 0, y: 0, z: 0 }, true);
    a.setView('iso', true);
    a.rebuild && a.rebuild();
  };
  window.__sceneElbowExit = () => {
    const st = window.__store;
    window.__resetDraw({ frame: 'me' });
    const face = st.elbowDims('elbow', '50A').face;
    const E = { x: 0, y: 1.4 + face, z: 0 };
    const vp = st.makePipe({ name: '50A 세로관', bore: '50A', material: 'carbon', conn: 'none',
      points: [{ x: 0, y: 0.4, z: 0 }, { x: 0, y: 1.4, z: 0 }] });
    const el = st.makeEquipment('elbow', { name: 'EL-101 엘보', x: E.x, y: E.y, z: E.z, bore: '50A',
      inDir: [0, -1, 0], outDir: [1, 0, 0], color: '#2f6fed' });
    a.state.pipes.push(vp); a.state.equipment.push(el);
    a.rebuild();
    const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
    a.dirFrame = 'me'; a.highlightPad && a.highlightPad();
    a.cmdBore = '50A'; a.cmdConn = 'none'; a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.setCmdCursor(legB.tip, true);
    window.__elId = el.id; window.__elB = legB.tip; window.__elFace = face;
    return { E, legB: legB.tip, face, eq: a.state.equipment.length, pipes: a.state.pipes.length };
  };
  window.__scenePipeEnd = () => {
    const st = window.__store;
    window.__resetDraw({ frame: 'me' });
    const p2 = st.makePipe({ name: 'X관', bore: '50A', material: 'carbon', conn: 'none',
      points: [{ x: -0.5, y: 1, z: 0 }, { x: 0, y: 1, z: 0 }] });
    a.state.pipes.push(p2); a.rebuild();
    a.dirFrame = 'me'; a.highlightPad && a.highlightPad();
    a.cmdBore = '50A'; a.cmdConn = 'none'; a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.setCmdCursor({ x: 0, y: 1, z: 0 }, true);
    return { pipeId: p2.id, tip: { x: 0, y: 1, z: 0 } };
  };
  window.__sceneVideo45 = () => {
    const st = window.__store;
    window.__resetDraw({ frame: 'me' });
    const s = Math.SQRT1_2, face = st.elbowDims('elbow45', '50A').face;
    const p1 = st.makePipe({ name: '대각관', bore: '50A', material: 'carbon', conn: 'none',
      points: [{ x: -0.8, y: 1, z: 0 }, { x: 0, y: 1, z: 0 }] });
    const el = st.makeEquipment('elbow45', { name: '45-101 45° 엘보', x: face, y: 1, z: 0, bore: '50A',
      inDir: [-1, 0, 0], outDir: [s, 0, s] });
    a.state.pipes.push(p1); a.state.equipment.push(el); a.rebuild();
    const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
    a.dirFrame = 'me'; a.highlightPad && a.highlightPad();
    a.cmdBore = '50A'; a.cmdConn = 'none'; a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.setCmdCursor(legB.tip, true);
    a.setView('iso', true);
    window.__vidElId = el.id; window.__vidLegB = legB.tip;
    return { legB: legB.tip, face };
  };
  window.__sceneElbow = () => {
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute(); a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const st = window.__store;
    const th = 25 * Math.PI / 180;
    const w = { x: Math.cos(th), y: 0, z: Math.sin(th) };
    const b = { x: -Math.sin(th), y: 0, z: Math.cos(th) };
    const face = st.elbowDims('elbow', '50A').face;
    const yE = 1.4 + face, yT = yE - 0.30, E = { x: 0, y: yE, z: 0 };
    const Ctee = { x: E.x - b.x * 1.35, y: yT, z: E.z - b.z * 1.35 };
    const vp = st.makePipe({ name: '50A 세로관', bore: '50A', material: 'carbon', conn: 'none', points: [{ x: 0, y: 0.4, z: 0 }, { x: 0, y: 1.4, z: 0 }] });
    const ep = st.makePipe({ name: '에코라인', bore: '100A', material: 'carbon', conn: 'none',
      points: [{ x: Ctee.x - w.x * 1.5, y: yT, z: Ctee.z - w.z * 1.5 }, { x: Ctee.x + w.x * 1.5, y: yT, z: Ctee.z + w.z * 1.5 }] });
    const tee = st.makeEquipment('tee', { name: 'TE-124 티 분기', x: Ctee.x, y: yT, z: Ctee.z, bore: '100A', bore2: '50A', dir: [w.x, w.y, w.z], branch: 'up' });
    tee.roll = 90;
    const el = st.makeEquipment('elbow', { name: 'EL-101 엘보', x: E.x, y: E.y, z: E.z, bore: '50A', inDir: [0, -1, 0], outDir: [1, 0, 0], color: '#2f6fed' });
    a.state.pipes.push(vp, ep); a.state.equipment.push(tee, el);
    a.rebuild();
    const br = st.teePorts(tee).find((p) => p.nid === 'branch');
    window.__E = E; window.__B = br.tip; window.__teeId = tee.id; window.__elId = el.id; window.__topPipe = { x: 0, y: 1.4, z: 0 };
    return { E, B: br.tip, teeId: tee.id, elId: el.id };
  };
  window.__last = (refTip) => {
    const st = window.__store;
    const sv = window.__screenVecs();
    const ps = a.state.pipes.map((p) => p.points.map((q) => ({ ...q })));
    const pNew = ps[ps.length - 1];
    const q0 = pNew[0], q1 = pNew[pNew.length - 1];
    const d = { x: q1.x - q0.x, y: q1.y - q0.y, z: q1.z - q0.z };
    const L = Math.hypot(d.x, d.y, d.z);
    const dotR = (d.x * sv.right.x + d.z * sv.right.z) / L;
    const dotF = (d.x * sv.fwd.x + d.z * sv.fwd.z) / L;
    const eqs = a.state.equipment.map((e) => {
      const fs = st.equipConnectFaces(e);
      const legA = fs.find((f) => f.nid === 'legA'), legB = fs.find((f) => f.nid === 'legB');
      return { id: e.id, t: e.type, bend: e.bend == null ? null : e.bend, name: e.name,
        legA: legA ? legA.tip : null, legB: legB ? legB.tip : null };
    });
    return { nPipes: ps.length, pts: pNew, d, L, dotR, dotF, sv, eq: eqs,
      gapTip: refTip ? window.__d3(q0, refTip) : null,
      gapStart: window.__d3(q0, { x: 0, y: 1, z: 0 }),
      toast: window.__toast() };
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
        check('라이브 index.html?v=151 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v151 (웹 v151 · 앱 v1.0.62)',
              ver and ver['t'] == 'v151' and 'v151' in ver['title'] and '1.0.62' in ver['title'], str(ver))
        src = pg.evaluate("""async () => {
            const m = await (await fetch('./js/main.js?v=151')).text();
            const cs = await (await fetch('./css/style.css?v=151')).text();
            const i = await (await fetch('./index.html?v=151')).text();
            return { m151: (m.match(/\\?v=151/g) || []).length, m150: (m.match(/\\?v=150/g) || []).length,
              main: m.includes('if (bend < 25) { wantElbow = null; return { face: 0, fixed: false }; }')
                && m.includes('((bend >= 25 && bend < 175) ? \\'elbow\\' : null)')
                && m.includes('const arbitrary = Math.abs(bend - stdBend) > 5 && bend >= 25 && bend < 175;')
                && m.includes('v151 — 25° 미만의 미세한 방향 차이')
                && m.includes('viewVectors() {') && m.includes('dirToWorldVec(axis, sign) {')
                && m.includes('const bendDeg = arbitrary ? bend : null;')
                && m.includes('turnElbowTo(') && m.includes('const straight = !!(info && info.straight);')
                && m.includes('data-act="pickaim"'),
              css: cs.includes('.pick-aim-hint'),
              index: i.includes('>v151<') && i.includes('웹 v151 · 앱 v1.0.62') && i.includes('?v=151') && !i.includes('?v=150') };
        }""")
        check('라이브 스크립트 v151 — main.js ?v=151 12곳↑(?v=150 0) · bend < 25 코드 · v150/v149 표식 · index',
              src['m151'] >= 12 and src['m150'] == 0 and src['main'] and src['css'] and src['index'], str(src))

        pg.evaluate(SETUP)
        pg.evaluate("async () => { window.__store = await import('./js/store.js?v=151'); }")
        pg.wait_for_timeout(150)

        # ① 90° 엘보 출구 + 10° 어긋 — `50a 오른 100` → 엘보 추가 0
        s1 = pg.evaluate("() => { const s = window.__sceneElbowExit(); window.__camRight(10, s.legB); return s; }")
        pg.wait_for_timeout(180)
        beta1 = pg.evaluate("() => { const sv = window.__screenVecs(); return Math.acos(Math.max(-1, Math.min(1, sv.right.x))) * 180 / Math.PI; }")
        pg.evaluate("() => window.__app.runCommandLine('50a 오른 100')")
        pg.wait_for_timeout(220)
        d1 = pg.evaluate("() => window.__last(window.__elB)")
        check('라이브 엘보 출구 + 10° 어긋 `50a 오른 100` — 엘보 추가 0 · 배관 1개 0.100m · 화면 실제 오른쪽(dot ≥ 0.999) · 시작점 0.000m',
              abs(beta1 - 10) < 0.5 and len(d1['eq']) == 1 and d1['eq'][0]['t'] == 'elbow' and d1['eq'][0]['bend'] is None
              and d1['nPipes'] == 2 and abs(d1['L'] - 0.1) < 0.001 and d1['dotR'] >= 0.999
              and abs(d1['d']['y']) < 1e-6 and d1['gapTip'] < 0.0005 and '엘보' not in d1['toast'],
              f"eq={[(e['t'], e['bend']) for e in d1['eq']]} L={d1['L']:.4f} dotR={d1['dotR']:.6f} gap={d1['gapTip']:.5f} toast=\"{d1['toast'][:60]}\"")

        # ② 90° 엘보 출구 + 18° 어긋
        pg.evaluate("() => { const s = window.__sceneElbowExit(); window.__camRight(18, s.legB); }")
        pg.wait_for_timeout(180)
        pg.evaluate("() => window.__app.runCommandLine('50a 오른 100')")
        pg.wait_for_timeout(220)
        d2 = pg.evaluate("() => window.__last(window.__elB)")
        check('라이브 엘보 출구 + 18° 어긋 `50a 오른 100` — 엘보 추가 0 · 배관 0.100m · 0.000m',
              len(d2['eq']) == 1 and d2['nPipes'] == 2 and abs(d2['L'] - 0.1) < 0.001
              and d2['dotR'] >= 0.999 and d2['gapTip'] < 0.0005,
              f"eq={len(d2['eq'])} L={d2['L']:.4f} dotR={d2['dotR']:.6f} gap={d2['gapTip']:.5f}")

        # ③ 직관 끝 + 15° 어긋 — `오른 500` → 엘보 0
        pg.evaluate("() => { const s = window.__scenePipeEnd(); window.__camRight(15, s.tip); }")
        pg.wait_for_timeout(180)
        pg.evaluate("() => window.__app.runCommandLine('오른 500')")
        pg.wait_for_timeout(220)
        d3 = pg.evaluate("() => window.__last({ x: 0, y: 1, z: 0 })")
        check('라이브 직관 끝 + 15° 어긋 `오른 500` — 엘보 0 · 배관 0.500m · dot ≥ 0.999 · 0.000m',
              len(d3['eq']) == 0 and d3['nPipes'] == 2 and abs(d3['L'] - 0.5) < 0.001
              and d3['dotR'] >= 0.999 and d3['gapStart'] < 0.0005 and '엘보' not in d3['toast'],
              f"eq={len(d3['eq'])} L={d3['L']:.4f} dotR={d3['dotR']:.6f} gap={d3['gapStart']:.5f}")

        # ④ 큰 꺾임 — 70° (방위 20°) 임의 각도 회전 엘보
        pg.evaluate("() => { const s = window.__scenePipeEnd(); window.__camRight(70, s.tip); }")
        pg.wait_for_timeout(180)
        pg.evaluate("() => window.__app.runCommandLine('오른 500')")
        pg.wait_for_timeout(220)
        d4 = pg.evaluate("() => window.__last({ x: 0, y: 1, z: 0 })")
        e4 = d4['eq'][0] if d4['eq'] else {}
        check('라이브 70° 꺾임 — 임의 각도 회전 엘보 1개(bend ≈ 70° · `° 엘보`) · 0.500m · 0.000m',
              len(d4['eq']) == 1 and e4.get('t') == 'elbow' and e4.get('bend') is not None
              and abs(e4['bend'] - 70) <= 1.0 and '° 엘보' in (e4.get('name') or '')
              and abs(d4['L'] - 0.5) < 0.001 and d4['dotR'] >= 0.999,
              f"eq={[(e['t'], e['bend'], e['name']) for e in d4['eq']]} L={d4['L']:.4f}")

        # ⑤ 큰 꺾임 — 90° · 45°
        pg.evaluate("() => { const s = window.__scenePipeEnd(); window.__camRight(90, s.tip); }")
        pg.wait_for_timeout(180)
        pg.evaluate("() => window.__app.runCommandLine('오른 500')")
        pg.wait_for_timeout(220)
        d5 = pg.evaluate("() => window.__last({ x: 0, y: 1, z: 0 })")
        check('라이브 90° 꺾임 — 90° 엘보 1개(bend 없음) · 0.500m',
              len(d5['eq']) == 1 and d5['eq'][0]['t'] == 'elbow' and d5['eq'][0]['bend'] is None
              and abs(d5['L'] - 0.5) < 0.001 and d5['dotR'] >= 0.999,
              f"eq={[(e['t'], e['bend']) for e in d5['eq']]} L={d5['L']:.4f}")
        pg.evaluate("() => { const s = window.__scenePipeEnd(); window.__camRight(45, s.tip); }")
        pg.wait_for_timeout(180)
        pg.evaluate("() => window.__app.runCommandLine('오른 500')")
        pg.wait_for_timeout(220)
        d6 = pg.evaluate("() => window.__last({ x: 0, y: 1, z: 0 })")
        check('라이브 45° 꺾임 — 45° 엘보 1개(elbow45) · 0.500m',
              len(d6['eq']) == 1 and d6['eq'][0]['t'] == 'elbow45' and abs(d6['L'] - 0.5) < 0.001
              and d6['dotR'] >= 0.999,
              f"eq={[(e['t'], e['bend']) for e in d6['eq']]} L={d6['L']:.4f}")

        # ⑥ v150 회귀 — 등각 + 내 시점 기준 오른 500 → 앞 500 → 90° 엘보 · 45° 엘보 재현
        pg.evaluate("() => window.__resetDraw({ frame: 'me' })")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__app.runCommandLine('50a 오른 500')")
        pg.wait_for_timeout(200)
        r1 = pg.evaluate("() => window.__last()")
        pg.evaluate("() => window.__app.runCommandLine('앞 500')")
        pg.wait_for_timeout(220)
        r2 = pg.evaluate("() => window.__last()")
        check('라이브 v150 회귀 — 등각 `50a 오른 500` → 화면 실제 오른쪽 · `앞 500` → 90° 엘보 1개 · 0.0mm',
              abs(r1['L'] - 0.5) < 0.001 and r1['dotR'] >= 0.999 and len(r1['eq']) == 0
              and r2['dotF'] >= 0.999 and len(r2['eq']) == 1 and r2['eq'][0]['t'] == 'elbow'
              and r2['eq'][0]['bend'] is None and abs(r2['L'] - 0.5) < 0.001,
              f"r1={r1['L']:.4f}/{r1['dotR']:.6f} r2={r2['L']:.4f}/{r2['dotF']:.6f} eq={[(e['t'], e['bend']) for e in r2['eq']]}")
        pg.evaluate("() => window.__sceneVideo45()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('50a 오른 500')")
        pg.wait_for_timeout(250)
        v5 = pg.evaluate("() => window.__last(window.__vidLegB)")
        v_in = pg.evaluate("() => window.__d3(window.__last().eq[1].legA, window.__vidLegB)")
        v_out = pg.evaluate("() => { const t = window.__last(); return window.__d3(t.eq[1].legB, t.pts[0]); }")
        check('라이브 v150 회귀 — 45° 엘보 대각선 출구 → 90° 엘보 1개 · 0.50m · 양끝 0.0mm',
              v5['nPipes'] == 2 and len(v5['eq']) == 2 and v5['eq'][-1]['t'] == 'elbow' and v5['eq'][-1]['bend'] is None
              and abs(v5['L'] - 0.5) < 0.001 and v5['dotR'] >= 0.999 and v_in < 0.0005 and v_out < 0.0005,
              f"eq={[(e['t'], e['bend']) for e in v5['eq']]} L={v5['L']:.4f} dotR={v5['dotR']:.6f} gaps={v_in:.5f}/{v_out:.5f}")

        # ⑦ v149 회귀 — 엘보 🎯 이쪽 보게 돌리기 + 직선 🔗 연결 1순위
        pg.evaluate("() => { window.__sceneElbow(); window.__camAt(2.9, 2.8, 2.4, 0.18, 1.25, -0.45); }")
        pg.wait_for_timeout(400)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__elId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(250)
        has_pick = pg.evaluate("() => !!document.querySelector('#propBody [data-act=\\\"pickaim\\\"]')")
        um0 = pg.evaluate("() => window.__app.undoStack.length")
        pg.evaluate("() => document.querySelector('#propBody [data-act=\\\"pickaim\\\"]').click()")
        pg.wait_for_timeout(220)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(350)
        el1 = pg.evaluate("""() => { const a = window.__app, st = window.__store, E = window.__E, B = window.__B;
          const el = a.state.equipment.find((e) => e.id === window.__elId);
          const faces = st.equipConnectFaces(el);
          const legA = faces.find((f) => f.nid === 'legA'), legB = faces.find((f) => f.nid === 'legB');
          const w = { x: B.x - E.x, z: B.z - E.z }; const whl = Math.hypot(w.x, w.z);
          const bh = { x: legB.axis.x, z: legB.axis.z }; const bhl = Math.hypot(bh.x, bh.z);
          return { bend: st.elbowBendOf(el), bendRaw: el.bend == null ? null : el.bend,
            gapIn: window.__d3(legA.tip, window.__topPipe), dotH: (bh.x * w.x + bh.z * w.z) / (bhl * whl),
            pipes: a.state.pipes.length, toast: window.__toast(), undo: a.undoStack.length }; }""")
        check('라이브 v149 회귀 🎯 이쪽 보게 돌리기(엘보) — 꺾임 90° 그대로 · 0.000m · 내적 ≥ 0.999 · undo +1',
              has_pick and el1['bend'] == 90 and el1['bendRaw'] is None and el1['gapIn'] < 0.0005 and el1['dotH'] >= 0.999
              and el1['pipes'] == 2 and el1['undo'] == um0 + 1 and '바라보게' in el1['toast'],
              f"bend={el1['bend']} gapIn={el1['gapIn']:.5f} dotH={el1['dotH']:.6f} undo={el1['undo']}/{um0}")
        pg.evaluate("""() => { const a = window.__app; const el = a.state.equipment.find((e) => e.id === window.__elId);
          a.select('equipment', el.id); a.portContinue('legB'); a.setLinkMode(true); }""")
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(350)
        lr = pg.evaluate("""() => { const a = window.__app, st = window.__store; const lr = a.linkRoute;
          if (!lr) return { err: 'no linkRoute', toast: window.__toast() };
          const r = lr.cands[lr.index]; const el = a.state.equipment.find((e) => e.id === window.__elId);
          const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
          return { n: r.points.length, el: (r.elbows || []).length, straight: !!r.straight, len: r.len,
            dAB: window.__d3(legB.tip, window.__B), info: document.querySelector('#linkBarInfo').textContent }; }""")
        check('라이브 v149 회귀 🔗 연결 1순위 — [A, B] 직선(점 2개 · 엘보 0개 · straight) · len = dAB · `엘보` 표시 없음',
              'err' not in lr and lr['n'] == 2 and lr['el'] == 0 and lr['straight']
              and abs(lr['len'] - lr['dAB']) < 0.002 and '엘보' not in lr['info'],
              str(lr)[:200])
        eq0 = pg.evaluate("() => window.__app.state.equipment.length")
        if 'err' not in lr:
            pg.evaluate("() => window.__app.commitLinkRoute()")
            pg.wait_for_timeout(400)
            cj = pg.evaluate("""() => { const a = window.__app, st = window.__store;
              const el = a.state.equipment.find((e) => e.id === window.__elId);
              const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
              const tee = a.state.equipment.find((e) => e.id === window.__teeId);
              const br = st.teePorts(tee).find((p) => p.nid === 'branch');
              const np = a.state.pipes.filter((p) => p.name !== '50A 세로관' && p.name !== '에코라인');
              const pipe = np[np.length - 1];
              return { np: np.length, eq: a.state.equipment.length, npts: pipe ? pipe.points.length : 0,
                gA: pipe ? window.__d3(pipe.points[0], legB.tip) : 9,
                gB: pipe ? window.__d3(pipe.points[pipe.points.length - 1], br.tip) : 9, toast: window.__toast() }; }""")
            check('라이브 v149 회귀 직선 연결 확정 — 새 배관 1개 · 엘보 추가 0 · 양끝 0.0mm · 토스트',
                  cj['np'] == 1 and cj['eq'] == eq0 and cj['npts'] == 2 and cj['gA'] < 0.001 and cj['gB'] < 0.001
                  and '연결했습니다' in cj['toast'] and '엘보' not in cj['toast'],
                  f"np={cj['np']} eq={cj['eq']}/{eq0} gA={cj['gA']:.5f} gB={cj['gB']:.5f}")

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
        check('라이브 version.json — 1.0.62 / 64 / v151',
              vj_resp.status == 200 and vj['versionName'] == '1.0.62' and vj['versionCode'] == 64 and vj['webVersion'] == 'v151',
              f"{vj['versionName']} / {vj['versionCode']} / {vj['webVersion']}")
        dl_resp = p2.goto(f'{BASE}/download.html', wait_until='networkidle')
        dl_txt = p2.inner_text('body')
        check('라이브 download.html — v1.0.62 · easypipe-v1.0.62.apk 링크 · 1.0.61 없음',
              dl_resp.status == 200 and 'v1.0.62' in dl_txt and '1.0.61' not in dl_txt,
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
