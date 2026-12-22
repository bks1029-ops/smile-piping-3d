#!/usr/bin/env python3
"""이지배관 v152 라이브(GitHub Pages) 확인 — 버전 배지 v152 · v150/151 롤백(v149 직교 스냅 복원) ·
내 시점 기준 카메라 15°·25° 비스듬 → `50a 오른 100` 90° X·Z 축 스냅(엘보 0·0.000m) ·
45° 경사·45° 수평 대각선 → 45° 엘보 자동 1개 · 90° → 90° 엘보 자동 1개 ·
v149 🎯 이쪽 보게 돌리기·직선 🔗 연결 회귀 · 예시 도면 · version.json·download.html·APK/AAB 라이브 200 · 콘솔 에러 0."""
import json

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d'
URL = f'{BASE}/index.html?v=152'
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
  window.__camAz = (azDeg, target) => {
    const az = azDeg * Math.PI / 180; const a = window.__app; a.camAnim = null;
    a.camera.position.set(target.x + Math.sin(az) * 3.2, target.y + 2.0, target.z + Math.cos(az) * 3.2);
    a.controls.target.set(target.x, target.y, target.z); a.controls.update(); a.markDirty && a.markDirty();
  };
  window.__screenOf = (p) => { const r = a.renderer.domElement.getBoundingClientRect();
    const v = new window.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height }; };
  window.__tapAt = (p) => { const s = window.__screenOf(p); window.__app.handleCanvasTap({ clientX: s.x, clientY: s.y }); return s; };
  window.__d3 = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z);
  window.__screenVecs = () => {
    const f = a.camera.getWorldDirection(new window.__three.Vector3()); f.y = 0; f.normalize();
    return { fwd: { x: f.x, y: 0, z: f.z }, right: { x: -f.z, y: 0, z: f.x } };
  };
  window.__resetDraw = (opt) => {
    const o = opt || {};
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute && a.cancelLinkRoute(); a.clearSelection && a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    a.dirFrame = o.frame === 'plan' ? 'plan' : 'me'; a.highlightPad && a.highlightPad();
    a.cmdBore = o.bore || '50A'; a.cmdConn = 'none'; a.cmdMaterial = 'carbon';
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0;
    a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.diag45 = false; a.diagMode = 'up';
    a.setCmdCursor({ x: 0, y: 0, z: 0 }, true);
    a.setView('iso', true);
    a.rebuild && a.rebuild();
  };
  window.__sceneFlangeEnd = () => {
    const st = window.__store;
    window.__resetDraw({ frame: 'me' });
    const p = st.makePipe({ name: '50A 헤더', bore: '50A', material: 'carbon', conn: 'none',
      points: [{ x: -0.7, y: 1, z: 0 }, { x: 0, y: 1, z: 0 }] });
    const w = st.flangeTh('50A');
    const fl = st.makeEquipment('flange', { name: 'FL-101 플랜지', bore: '50A', x: w / 2, y: 1, z: 0 });
    a.state.pipes.push(p); a.state.equipment.push(fl); a.rebuild();
    const fB = st.equipConnectFaces(fl).find((f) => f.axis.x > 0.9);
    a.cmdBore = '50A'; a.cmdConn = 'none'; a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0;
    a.setCmdCursor(fB.tip, true);
    window.__endTip = fB.tip; window.__flId = fl.id;
    return { tip: fB.tip, w, pipes: a.state.pipes.length, eq: a.state.equipment.length };
  };
  window.__scenePipeEnd = (dir) => {
    const st = window.__store;
    window.__resetDraw({ frame: 'me' });
    const mz = dir === '-z';
    const pts = mz ? [{ x: 0, y: 1, z: 0.7 }, { x: 0, y: 1, z: 0 }] : [{ x: -0.7, y: 1, z: 0 }, { x: 0, y: 1, z: 0 }];
    const p = st.makePipe({ name: mz ? 'Z관' : 'X관', bore: '50A', material: 'carbon', conn: 'none', points: pts });
    a.state.pipes.push(p); a.rebuild();
    a.cmdBore = '50A'; a.cmdConn = 'none'; a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.cmdAxis = mz ? 'z' : 'x'; a.cmdSign = mz ? -1 : 1; a.cmdRot = mz ? 270 : 0;
    a.setCmdCursor({ x: 0, y: 1, z: 0 }, true);
    window.__endTip = { x: 0, y: 1, z: 0 };
    return { tip: { x: 0, y: 1, z: 0 }, pipes: a.state.pipes.length };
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
    const L = Math.hypot(d.x, d.y, d.z) || 1e-9;
    const dotR = (d.x * sv.right.x + d.z * sv.right.z) / L;
    const dotF = (d.x * sv.fwd.x + d.z * sv.fwd.z) / L;
    const eqs = a.state.equipment.map((e) => {
      const fs = st.equipConnectFaces(e);
      const legA = fs.find((f) => f.nid === 'legA'), legB = fs.find((f) => f.nid === 'legB');
      return { id: e.id, t: e.type, bendRaw: e.bend == null ? null : e.bend, bend: st.elbowBendOf(e), name: e.name,
        legA: legA ? legA.tip : null, legB: legB ? legB.tip : null };
    });
    return { nPipes: ps.length, pts: pNew, d, L, dotR, dotF, sv, eq: eqs, basis: a.viewBasis(),
      gapTip: refTip ? window.__d3(q0, refTip) : null,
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
        check('라이브 index.html?v=152 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v152 (웹 v152 · 앱 v1.0.63)',
              ver and ver['t'] == 'v152' and 'v152' in ver['title'] and '1.0.63' in ver['title'], str(ver))
        src = pg.evaluate("""async () => {
            const m = await (await fetch('./js/main.js?v=152')).text();
            const cs = await (await fetch('./css/style.css?v=152')).text();
            const i = await (await fetch('./index.html?v=152')).text();
            return { m152: (m.match(/\\?v=152/g) || []).length,
              old: (m.match(/\\?v=15[01]/g) || []).length,
              main: m.includes('const fwd = Math.abs(f.x) >= Math.abs(f.z)')
                && m.includes('dirToWorld(axis, sign) {')
                && !m.includes('viewVectors()') && !m.includes('dirToWorldVec')
                && !m.includes('bendDeg') && !m.includes('bend < 25')
                && m.includes("const auto = (legs > 120 && legs < 150) ? 'elbow45' : ((legs > 80 && legs < 100) ? 'elbow' : null);")
                && m.includes('if (!auto && legs > 30 && legs < 60) {')
                && m.includes('turnElbowTo(') && m.includes('const straight = !!(info && info.straight);')
                && m.includes('data-act="pickaim"')
                && m.includes('내 시점 기준 — 지금 보는 화면의 좌·우·앞·뒤로 나갑니다.'),
              css: cs.includes('.pick-aim-hint'),
              index: i.includes('>v152<') && i.includes('웹 v152 · 앱 v1.0.63') && i.includes('?v=152')
                && !i.includes('?v=151') && i.includes('내 시점(지금 보는 화면) ↔ 도면 축(X·Z 고정)') };
        }""")
        check('라이브 스크립트 v152 — main.js ?v=152 12곳↑(구버전 0) · viewBasis 스냅·cornerJoin v149 복원 · v150/151 코드 0 · v149 기능 · index',
              src['m152'] >= 12 and src['old'] == 0 and src['main'] and src['css'] and src['index'], str(src))

        pg.evaluate(SETUP)
        pg.evaluate("async () => { window.__store = await import('./js/store.js?v=152'); }")
        pg.wait_for_timeout(150)

        # ① 25° 틀어진 시점 + 플랜지 끝 — `50a 오른 100` → +X 스냅 · 엘보 0 · 0.000m
        pg.evaluate("() => { const s = window.__sceneFlangeEnd(); window.__camAz(25, s.tip); }")
        pg.wait_for_timeout(200)
        v1 = pg.evaluate("() => window.__app.viewBasis()")
        pg.evaluate("() => window.__app.runCommandLine('50a 오른 100')")
        pg.wait_for_timeout(220)
        d1 = pg.evaluate("() => window.__last(window.__endTip)")
        check('라이브 25° 틀어진 시점 viewBasis — right +X 스냅 · 화면 오른쪽은 +X 에서 25°(dotR < 0.93)',
              v1['right'] == {'axis': 'x', 'sign': 1} and d1['dotR'] < 0.93,
              f"basis={v1} dotR={d1['dotR']:.4f}")
        check('라이브 25° 플랜지 끝 `50a 오른 100` — +X 로 곧게 0.100m · 엘보 0(플랜지 1개) · 시작점 0.000m',
              abs(d1['d']['x'] - 0.1) < 1e-4 and abs(d1['d']['z']) < 1e-5 and abs(d1['d']['y']) < 1e-5
              and abs(d1['L'] - 0.1) < 0.001 and len(d1['eq']) == 1 and d1['eq'][0]['t'] == 'flange'
              and d1['gapTip'] < 0.0005 and '엘보' not in d1['toast'],
              f"d=({d1['d']['x']:.4f},{d1['d']['z']:.4f}) L={d1['L']:.4f} eq={[e['t'] for e in d1['eq']]} gap={d1['gapTip']:.5f}")

        # ② 15° 틀어진 시점 + 배관 끝 — `50a 오른 100` → +X · 엘보 0
        pg.evaluate("() => { const s = window.__scenePipeEnd('+x'); window.__camAz(15, s.tip); }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('50a 오른 100')")
        pg.wait_for_timeout(220)
        d2 = pg.evaluate("() => window.__last(window.__endTip)")
        check('라이브 15° 배관 끝 `50a 오른 100` — +X 로 곧게 0.100m · 엘보 0 · 시작점 0.000m',
              abs(d2['d']['x'] - 0.1) < 1e-4 and abs(d2['d']['z']) < 1e-5 and abs(d2['d']['y']) < 1e-5
              and abs(d2['L'] - 0.1) < 0.001 and len(d2['eq']) == 0 and d2['gapTip'] < 0.0005,
              f"d=({d2['d']['x']:.4f},{d2['d']['z']:.4f}) L={d2['L']:.4f} eq={len(d2['eq'])} gap={d2['gapTip']:.5f}")

        # ③ 45° 경사 — 45° 엘보 자동 1개
        pg.evaluate("() => { window.__scenePipeEnd('+x'); window.__app.setView('iso', true); }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('45도 위 500')")
        pg.wait_for_timeout(250)
        d3 = pg.evaluate("() => window.__last(window.__endTip)")
        e3 = d3['eq'][0] if d3['eq'] else {}
        g3a = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legA, window.__endTip); }") if d3['eq'] else -1
        g3b = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legB, t.pts[0]); }") if d3['eq'] else -1
        check('라이브 `45도 위 500` — 45° 엘보(elbow45) 자동 1개 · 0.500m 대각선 · 양끝 0.000m',
              len(d3['eq']) == 1 and e3.get('t') == 'elbow45' and e3.get('bend') == 45
              and abs(d3['L'] - 0.5) < 0.001 and abs(d3['d']['x'] - 0.3536) < 0.002 and abs(d3['d']['y'] - 0.3536) < 0.002
              and g3a < 0.0005 and g3b < 0.0005 and '45° 엘보' in d3['toast'],
              f"eq={[(e['t'], e['bend'], e['name']) for e in d3['eq']]} d=({d3['d']['x']:.4f},{d3['d']['y']:.4f}) L={d3['L']:.4f} gaps={g3a:.5f}/{g3b:.5f}")

        # ④ 45° 수평 대각선 (조이스틱 45° 수평 · → · 500) — 45° 엘보 자동 1개
        pg.evaluate("() => { window.__scenePipeEnd('+x'); window.__app.setView('iso', true); const a = window.__app; a.setDiagMode('xz'); a.tapDir('x', 1); }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('500')")
        pg.wait_for_timeout(250)
        d4 = pg.evaluate("() => window.__last(window.__endTip)")
        e4 = d4['eq'][0] if d4['eq'] else {}
        g4a = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legA, window.__endTip); }") if d4['eq'] else -1
        g4b = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legB, t.pts[0]); }") if d4['eq'] else -1
        check('라이브 45° 수평 대각선 — 45° 엘보(elbow45) 자동 1개 · 0.500m (√½,0,−√½) · 양끝 0.000m',
              len(d4['eq']) == 1 and e4.get('t') == 'elbow45' and abs(d4['L'] - 0.5) < 0.001
              and abs(d4['d']['x'] - 0.3536) < 0.002 and abs(d4['d']['z'] + 0.3536) < 0.002
              and g4a < 0.0005 and g4b < 0.0005,
              f"eq={[(e['t'], e['bend']) for e in d4['eq']]} d=({d4['d']['x']:.4f},{d4['d']['z']:.4f}) L={d4['L']:.4f} gaps={g4a:.5f}/{g4b:.5f}")

        # ⑤ 90° — 90° 엘보 자동 1개
        pg.evaluate("() => { window.__scenePipeEnd('+x'); window.__app.setView('iso', true); }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('앞 500')")
        pg.wait_for_timeout(250)
        d5 = pg.evaluate("() => window.__last(window.__endTip)")
        e5 = d5['eq'][0] if d5['eq'] else {}
        g5a = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legA, window.__endTip); }") if d5['eq'] else -1
        g5b = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legB, t.pts[0]); }") if d5['eq'] else -1
        check('라이브 `앞 500` — 90° 엘보(elbow) 자동 1개 · −Z 0.500m · 양끝 0.000m · 토스트 엘보(45° 아님)',
              len(d5['eq']) == 1 and e5.get('t') == 'elbow' and e5.get('bend') == 90
              and abs(d5['L'] - 0.5) < 0.001 and abs(d5['d']['z'] + 0.5) < 0.001
              and g5a < 0.0005 and g5b < 0.0005 and '엘보' in d5['toast'] and '45° 엘보' not in d5['toast'],
              f"eq={[(e['t'], e['bend'], e['name']) for e in d5['eq']]} d=({d5['d']['x']:.4f},{d5['d']['z']:.4f}) L={d5['L']:.4f} gaps={g5a:.5f}/{g5b:.5f}")

        # ⑥ v149 회귀 — 엘보 🎯 이쪽 보게 돌리기 + 직선 🔗 연결 1순위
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
        check('라이브 version.json — 1.0.63 / 65 / v152',
              vj_resp.status == 200 and vj['versionName'] == '1.0.63' and vj['versionCode'] == 65 and vj['webVersion'] == 'v152',
              f"{vj['versionName']} / {vj['versionCode']} / {vj['webVersion']}")
        dl_resp = p2.goto(f'{BASE}/download.html', wait_until='networkidle')
        dl_txt = p2.inner_text('body')
        check('라이브 download.html — v1.0.63 · easypipe-v1.0.63.apk 링크 · 1.0.62 없음',
              dl_resp.status == 200 and 'v1.0.63' in dl_txt and '1.0.62' not in dl_txt,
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
