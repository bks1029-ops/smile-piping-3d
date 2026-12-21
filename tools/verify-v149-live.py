#!/usr/bin/env python3
"""이지배관 v149 라이브(GitHub Pages) 확인 — 버전 배지 v149 · 엘보 자동조준 제거 · 🎯 이쪽 보게 돌리기(엘보) ·
직선 🔗 연결 1순위(0엘보 0.0mm) · 티 aim 회귀 · 예시 도면 회귀 · version.json·download.html·APK/AAB 라이브 200 · 콘솔 에러 0."""
import json

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d'
URL = f'{BASE}/index.html?v=149'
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
  window.__sceneElbow = () => {
    const a = window.__app, st = window.__store;
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute(); a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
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
  window.__sceneDiag = () => {
    const a = window.__app, st = window.__store;
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute(); a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const th30 = 30 * Math.PI / 180;
    const u = { x: Math.cos(th30), y: 0, z: Math.sin(th30) };
    const e2 = { x: -Math.sin(th30), y: 0, z: Math.cos(th30) };
    const C = { x: 0, y: 0.8, z: 0 };
    const d = (v, s) => ({ x: C.x + v.x * s, y: C.y + v.y * s, z: C.z + v.z * s });
    const p = st.makePipe({ name: '에코라인', bore: '100A', material: 'carbon', conn: 'none', points: [d(u, -1.4), d(u, 1.4)] });
    const tee = st.makeEquipment('tee', { name: 'TE-124 티 분기', x: 0, y: 0.8, z: 0, bore: '100A', bore2: '50A', dir: [u.x, u.y, u.z], branch: 'up' });
    a.state.pipes.push(p); a.state.equipment.push(tee);
    const face = st.elbowDims('elbow', '50A').face;
    const T = d(e2, 0.55);
    const Ec = { x: T.x + e2.x * face, y: T.y, z: T.z + e2.z * face };
    const el = st.makeEquipment('elbow', { name: 'EL-101 엘보', x: Ec.x, y: Ec.y, z: Ec.z, bore: '50A', inDir: [-e2.x, 0, -e2.z], outDir: [0, 1, 0], color: '#2f6fed' });
    a.state.equipment.push(el); a.rebuild();
    window.__T = T; window.__C = C; window.__e2 = e2; window.__teeId = tee.id;
    return { T, teeId: tee.id };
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
        check('라이브 index.html?v=149 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v149 (웹 v149 · 앱 v1.0.60)',
              ver and ver['t'] == 'v149' and 'v149' in ver['title'] and '1.0.60' in ver['title'], str(ver))
        src = pg.evaluate("""async () => {
            const m = await (await fetch('./js/main.js?v=149')).text();
            const cs = await (await fetch('./css/style.css?v=149')).text();
            const i = await (await fetch('./index.html?v=149')).text();
            return { m149: (m.match(/\\?v=149/g) || []).length, m148: (m.match(/\\?v=148/g) || []).length,
              main: m.includes('turnElbowTo(') && m.includes('const straight = !!(info && info.straight);')
                && m.includes('const loose = !strict && cF >= 0.85 && cT >= 0.85 && hOk;')
                && m.includes("const aimEligible = spec.type === 'tee' || isSideMounted(spec) || elbowLike;")
                && m.includes('if (straight) score += 0.9;') && m.includes('data-act="pickaim"')
                && !m.includes('data-act="aim"') && !m.includes('aimPick') && !m.includes('armAimElbow')
                && !m.includes('tryAimAt') && !m.includes('aimElbowAt') && !m.includes('🎯 자동 조준'),
              css: cs.includes('.pick-aim-hint'),
              index: i.includes('>v149<') && i.includes('웹 v149 · 앱 v1.0.60') };
        }""")
        check('라이브 스크립트 v149 — main.js ?v=149 12곳↑(?v=148 0) · turnElbowTo/straight/aimEligible · 자동조준 0 · index',
              src['m149'] >= 12 and src['m148'] == 0 and src['main'] and src['css'] and src['index'], str(src))

        pg.evaluate(SETUP)
        pg.evaluate("async () => { window.__store = await import('./js/store.js?v=149'); }")
        pg.wait_for_timeout(150)

        # ① 엘보 자동조준 제거 + 🎯 이쪽 보게 돌리기(엘보)
        pg.evaluate("() => { window.__sceneElbow(); window.__camAt(2.9, 2.8, 2.4, 0.18, 1.25, -0.45); }")
        pg.wait_for_timeout(400)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__elId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(250)
        prop = pg.evaluate("""() => { const body = document.querySelector('#propBody'); const txt = body ? body.innerText : '';
          return { aim: !!body.querySelector('[data-act="aim"]'), auto: txt.includes('자동 조준'), pick: !!body.querySelector('[data-act="pickaim"]'),
            pickText: body.querySelector('[data-act="pickaim"]') ? body.querySelector('[data-act="pickaim"]').textContent.trim() : '' }; }""")
        check('라이브 90° 엘보 속성창 — 자동 조준(data-act="aim") 없음 · `🎯 이쪽 보게 돌리기`(pickaim) 노출',
              (not prop['aim']) and (not prop['auto']) and prop['pick'] and '🎯 이쪽 보게 돌리기' in prop['pickText'], str(prop))
        um0 = pg.evaluate("() => window.__app.undoStack.length")
        pg.evaluate("() => document.querySelector('#propBody [data-act=\"pickaim\"]').click()")
        pg.wait_for_timeout(220)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(350)
        el1 = pg.evaluate("""() => { const a = window.__app, st = window.__store, E = window.__E, B = window.__B;
          const el = a.state.equipment.find((e) => e.id === window.__elId);
          const faces = st.equipConnectFaces(el);
          const legA = faces.find((f) => f.nid === 'legA'), legB = faces.find((f) => f.nid === 'legB');
          const w = { x: B.x - E.x, z: B.z - E.z }; const whl = Math.hypot(w.x, w.z);
          const bh = { x: legB.axis.x, z: legB.axis.z }; const bhl = Math.hypot(bh.x, bh.z);
          return { bend: st.elbowBendOf(el), bendRaw: el.bend == null ? null : el.bend, inDir: el.inDir, outDir: el.outDir,
            gapIn: window.__d3(legA.tip, window.__topPipe), dotH: (bh.x * w.x + bh.z * w.z) / (bhl * whl), legB: legB.axis,
            pipes: a.state.pipes.length, toast: window.__toast(), undo: a.undoStack.length }; }""")
        check('라이브 🎯 이쪽 보게 돌리기(엘보) — 꺾임 90° 그대로 · 입구 접합면 0.000m · 출구 수평 투영 내적 ≥ 0.999 · 배관 자동 생성 0 · undo +1',
              el1['bend'] == 90 and el1['bendRaw'] is None and el1['gapIn'] < 0.0005 and el1['dotH'] >= 0.999
              and el1['pipes'] == 2 and el1['undo'] == um0 + 1 and '바라보게' in el1['toast'] and '꺾임 90° 그대로' in el1['toast'],
              f"bend={el1['bend']} gapIn={el1['gapIn']:.5f} dotH={el1['dotH']:.6f} legB={el1['legB']} undo={el1['undo']}/{um0}")

        # ② 🔗 연결 직선 1순위
        pg.evaluate("""() => { const a = window.__app; const el = a.state.equipment.find((e) => e.id === window.__elId);
          a.select('equipment', el.id); a.portContinue('legB'); a.setLinkMode(true); }""")
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(350)
        lr = pg.evaluate("""() => { const a = window.__app, st = window.__store; const lr = a.linkRoute;
          if (!lr) return { err: 'no linkRoute', toast: window.__toast() };
          const r = lr.cands[lr.index]; const el = a.state.equipment.find((e) => e.id === window.__elId);
          const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
          const dAB = window.__d3(legB.tip, window.__B);
          return { n: r.points.length, el: (r.elbows || []).length, straight: !!r.straight, len: r.len, dAB, col: r.colCount || 0,
            ncands: lr.cands.length, cands: lr.cands.map((c) => ({ el: (c.elbows || []).length, s: !!c.straight })),
            bar: !document.querySelector('#linkBar').hidden, info: document.querySelector('#linkBarInfo').textContent,
            preview: !!a.linkPreviewObj }; }""")
        check('라이브 🔗 연결 1순위 — [A, B] 직선(점 2개 · 엘보 0개 · straight) · 점선 · linkBar(엘보 표시 없음)',
              'err' not in lr and lr['n'] == 2 and lr['el'] == 0 and lr['straight'] and abs(lr['len'] - lr['dAB']) < 0.002
              and lr['col'] == 0 and lr['bar'] and lr['preview'] and '50A' in lr['info'] and '엘보' not in lr['info']
              and any(c['el'] >= 2 for c in lr['cands'][1:]),
              str(lr)[:260])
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
              return { np: np.length, eq: a.state.equipment.length, bore: pipe ? pipe.bore : null, npts: pipe ? pipe.points.length : 0,
                gA: pipe ? window.__d3(pipe.points[0], legB.tip) : 9, gB: pipe ? window.__d3(pipe.points[pipe.points.length - 1], br.tip) : 9,
                len: pipe ? st.pipeLength(pipe.points) : 0, toast: window.__toast() }; }""")
            check('라이브 직선 연결 확정 — 새 배관 1개(50A 점 2개) · 엘보 추가 0 · 양끝 0.0mm · 토스트(엘보 없음)',
                  cj['np'] == 1 and cj['eq'] == eq0 and cj['bore'] == '50A' and cj['npts'] == 2
                  and cj['gA'] < 0.001 and cj['gB'] < 0.001 and abs(cj['len'] - lr['dAB']) < 0.002
                  and '연결했습니다' in cj['toast'] and '엘보' not in cj['toast'],
                  f"np={cj['np']} eq={cj['eq']}/{eq0} gA={cj['gA']:.5f} gB={cj['gB']:.5f} toast={cj['toast'][:50]}")

        # ③ 티 🎯 이쪽 보게 돌리기 회귀
        pg.evaluate("() => { window.__sceneDiag(); window.__camAt(1.6, 2.4, 2.4, 0.1, 0.9, 0.1); }")
        pg.wait_for_timeout(400)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__teeId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(250)
        has_btn = pg.evaluate("() => !!document.querySelector('#propBody [data-act=\"pickaim\"]')")
        pg.evaluate("() => document.querySelector('#propBody [data-act=\"pickaim\"]').click()")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__tapAt(window.__T)")
        pg.wait_for_timeout(350)
        aim = pg.evaluate("""() => { const a = window.__app, st = window.__store, T = window.__T, C = window.__C;
          const tee = a.state.equipment.find((e) => e.type === 'tee'); const br = st.teePorts(tee).find((p) => p.nid === 'branch');
          const w = { x: T.x - C.x, y: T.y - C.y, z: T.z - C.z }; const wl = Math.hypot(w.x, w.y, w.z);
          return { roll: tee.roll == null ? null : tee.roll, dot: (br.axis.x * w.x + br.axis.y * w.y + br.axis.z * w.z) / wl,
            toast: window.__toast() }; }""")
        check('라이브 티 회귀 — 🎯 이쪽 보게 돌리기 · roll 90 · 분기 내적 ≥ 0.999 · 토스트',
              has_btn and aim['roll'] == 90 and aim['dot'] >= 0.999 and '바라보게' in aim['toast'], str(aim))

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
        check('라이브 version.json — 1.0.60 / 62 / v149',
              vj_resp.status == 200 and vj['versionName'] == '1.0.60' and vj['versionCode'] == 62 and vj['webVersion'] == 'v149',
              f"{vj['versionName']} / {vj['versionCode']} / {vj['webVersion']}")
        dl_resp = p2.goto(f'{BASE}/download.html', wait_until='networkidle')
        dl_txt = p2.inner_text('body')
        check('라이브 download.html — v1.0.60 · easypipe-v1.0.60.apk 링크 · 1.0.59 없음',
              dl_resp.status == 200 and 'v1.0.60' in dl_txt and '1.0.59' not in dl_txt,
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
