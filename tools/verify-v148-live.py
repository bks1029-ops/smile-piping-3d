#!/usr/bin/env python3
"""이지배관 v148 라이브(GitHub Pages) 확인 — 버전 배지 v148 · 🎯 이쪽 보게 돌리기(대각 티 roll 90 · undo) ·
대각선 🔗 연결(0엘보 직관 0.0mm) · ➡️ 늘리기(push 200mm+210mm) · 속성창 스크롤 고정 · 예시 도면 회귀 ·
version.json·download.html·APK/AAB 라이브 200 · 콘솔 에러 0."""
import json

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d'
URL = f'{BASE}/index.html?v=148'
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
  window.__toast = () => { const el = document.querySelector('#toastHost .toast'); return el ? el.textContent : ''; };
  window.__camAt = (x, y, z, tx, ty, tz) => { const a = window.__app; a.camAnim = null;
    a.camera.position.set(x, y, z); a.controls.target.set(tx, ty, tz); a.controls.update(); a.markDirty && a.markDirty(); };
  window.__screenOf = (p) => { const r = a.renderer.domElement.getBoundingClientRect();
    const v = new window.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height }; };
  window.__tapAt = (p) => { const s = window.__screenOf(p); window.__app.handleCanvasTap({ clientX: s.x, clientY: s.y }); return s; };
  window.__d3 = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z);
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
    const T = d(e2, 0.55);
    const face = st.elbowDims('elbow', '50A').face;
    const Ec = { x: T.x + e2.x * face, y: T.y, z: T.z + e2.z * face };
    const el = st.makeEquipment('elbow', { name: 'EL-101 엘보', x: Ec.x, y: Ec.y, z: Ec.z, bore: '50A', inDir: [-e2.x, 0, -e2.z], outDir: [0, 1, 0], color: '#2f6fed' });
    a.state.equipment.push(el); a.rebuild();
    window.__T = T; window.__C = C; window.__u = u; window.__e2 = e2; window.__teeId = tee.id;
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
        check('라이브 index.html?v=148 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v148 (웹 v148 · 앱 v1.0.59)',
              ver and ver['t'] == 'v148' and 'v148' in ver['title'] and '1.0.59' in ver['title'], str(ver))
        src = pg.evaluate("""async () => {
            const m = await (await fetch('./js/main.js?v=148')).text();
            const bd = await (await fetch('./js/store.js?v=148')).text();
            const cs = await (await fetch('./css/style.css?v=148')).text();
            const i = await (await fetch('./index.html?v=148')).text();
            return { m148: (m.match(/\\?v=148/g) || []).length, m147: (m.match(/\\?v=147/g) || []).length,
              main: m.includes('togglePickAim(') && m.includes('turnTeeBranchTo(') && m.includes('turnSideFittingTo(')
                && m.includes('data-act="pickaim"') && m.includes('const dirUnit =') && m.includes('const hasToDir =')
                && m.includes('anyBend: true') && m.includes('const keepScroll = () =>')
                && m.includes('const need = push ? INSERT_MIN_SIDE * 2 : (span + INSERT_MIN_SIDE * 2);'),
              store: bd.includes('const bendV = Number(o.bend);') && bd.includes('spec.bend = Math.round(bendV * 10) / 10;'),
              css: cs.includes('#propBody { overflow-anchor: none; }'),
              index: i.includes('>v148<') && i.includes('웹 v148 · 앱 v1.0.59') };
        }""")
        check('라이브 스크립트 v148 — main.js ?v=148 12곳↑(?v=147 0) · pickaim/대각 후보/keepScroll/push need · store bend · css anchor · index',
              src['m148'] >= 12 and src['m147'] == 0 and src['main'] and src['store'] and src['css'] and src['index'],
              str(src))

        pg.evaluate(SETUP)
        pg.evaluate("async () => { window.__store = await import('./js/store.js?v=148'); }")
        pg.wait_for_timeout(150)

        # ① 🎯 이쪽 보게 돌리기 — 대각 티
        pg.evaluate("() => { window.__sceneDiag(); window.__camAt(1.6, 2.4, 2.4, 0.1, 0.9, 0.1); }")
        pg.wait_for_timeout(400)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__teeId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(250)
        has_btn = pg.evaluate("() => !!document.querySelector('#propBody [data-act=\"pickaim\"]')")
        pg.evaluate("() => document.querySelector('#propBody [data-act=\"pickaim\"]').click()")
        pg.wait_for_timeout(250)
        armed = pg.evaluate("() => ({ aim: window.__app.pickAimId, bar: !document.querySelector('#pickBar').hidden, info: document.querySelector('#pickBarInfo').textContent })")
        pg.evaluate("() => window.__tapAt(window.__T)")
        pg.wait_for_timeout(350)
        aim = pg.evaluate("""() => { const a = window.__app, st = window.__store, T = window.__T, C = window.__C;
          const tee = a.state.equipment.find((e) => e.type === 'tee'); const br = st.teePorts(tee).find((p) => p.nid === 'branch');
          const w = { x: T.x - C.x, y: T.y - C.y, z: T.z - C.z }; const wl = Math.hypot(w.x, w.y, w.z);
          return { roll: tee.roll == null ? null : tee.roll, dot: (br.axis.x * w.x + br.axis.y * w.y + br.axis.z * w.z) / wl,
            toast: window.__toast(), undo: a.undoStack.length }; }""")
        check('라이브 🎯 이쪽 보게 돌리기 — 버튼 · #pickBar · 엘보 끝 톡 → roll 90 · 분기 내적 ≥ 0.999 · 토스트·undo 1',
              has_btn and armed['aim'] and armed['bar'] and '이쪽 보게 돌리기' in armed['info']
              and aim['roll'] == 90 and aim['dot'] >= 0.999 and '바라보게' in aim['toast'] and '90°' in aim['toast']
              and aim['undo'] == 1, f"{armed} {aim}")
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        und = pg.evaluate("() => { const tee = window.__app.state.equipment.find((e) => e.type === 'tee'); return { roll: tee.roll == null ? null : tee.roll }; }")
        check('라이브 되돌리기 1회 → 티 roll 제거 복원', und['roll'] is None, str(und))

        # ② 대각선 🔗 연결(일직선 0엘보)
        pg.evaluate("() => { window.__sceneDiag(); const a = window.__app; const tee = a.state.equipment.find((e) => e.type === 'tee'); tee.roll = 90; a.rebuild(); window.__camAt(1.6, 2.4, 2.4, 0.1, 0.9, 0.1); }")
        pg.wait_for_timeout(400)
        pg.evaluate("() => { const a = window.__app; const tee = a.state.equipment.find((e) => e.type === 'tee'); a.select('equipment', tee.id); a.portContinue('branch'); a.setLinkMode(true); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__tapAt(window.__T)")
        pg.wait_for_timeout(350)
        rt = pg.evaluate("""() => { const a = window.__app; const st = a.linkRoute;
          if (!st) return { err: 'no linkRoute', toast: window.__toast() };
          const r = st.cands[st.index];
          return { n: r.points.length, el: (r.elbows || []).length, len: r.len, bar: !document.querySelector('#linkBar').hidden, info: document.querySelector('#linkBarInfo').textContent, preview: !!a.linkPreviewObj }; }""")
        check('라이브 대각 🔗 연결 미리보기 — 0엘보 직관(점 2개 · 0.46m) · linkBar · 점선',
              'err' not in rt and rt['n'] == 2 and rt['el'] == 0 and abs(rt['len'] - 0.4605) < 0.01
              and rt['bar'] and rt['preview'] and '50A' in rt['info'], str(rt))
        if 'err' not in rt:
            pg.evaluate("() => window.__app.commitLinkRoute()")
            pg.wait_for_timeout(350)
            cj = pg.evaluate("""() => { const a = window.__app, st = window.__store, d3 = window.__d3;
              const tee = a.state.equipment.find((e) => e.type === 'tee'); const br = st.teePorts(tee).find((p) => p.nid === 'branch');
              const el0 = a.state.equipment.find((e) => e.id !== window.__teeId && e.type === 'elbow');
              const np = a.state.pipes.filter((p) => p.name !== '에코라인');
              const ep0 = st.equipConnectFaces(el0)[0].tip; const last = np.length ? np[np.length - 1].points : [];
              return { np: np.length, gT: np.length ? d3(np[0].points[0], br.tip) : 9,
                gE: last.length ? d3(last[last.length - 1], ep0) : 9, toast: window.__toast() }; }""")
            check('라이브 대각 연결 확정 — 새 배관 1개 · 시작=티 분기 끝 0.0mm · 끝=엘보 입구 0.0mm · 토스트',
                  cj['np'] == 1 and cj['gT'] < 0.001 and cj['gE'] < 0.001 and '연결했습니다' in cj['toast'],
                  f"np={cj['np']} gT={cj['gT']:.5f} gE={cj['gE']:.5f} toast={cj['toast'][:50]}")

        # ③ ➡️ 늘리기(push) 200mm + 210mm 티
        pu = pg.evaluate("""() => { const a = window.__app, st = window.__store;
          try { a.closeModal(); } catch (e) {}
          a.cancelLinkRoute(); a.clearSelection(); a.setMode('3d', true);
          a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
          const p = st.makePipe({ name: '100A 배관', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: 0, y: 0.8, z: 0 }, { x: 0.2, y: 0.8, z: 0 }] });
          a.state.pipes.push(p); a.rebuild(); a.select('pipe', p.id);
          a.insertIntoPipe('tee', null, 'trim'); const tTrim = window.__toast();
          const mid = { eq: a.state.equipment.length, pipes: a.state.pipes.length };
          a.insertIntoPipe('tee', null, 'push'); const tPush = window.__toast();
          const fit = a.state.equipment[0]; const faces = st.equipConnectFaces(fit);
          const pipes = a.state.pipes.map((x) => ({ pts: x.points }));
          const lens = pipes.map((x) => st.pipeLength(x.pts));
          return { tTrim, mid, tPush, eq: a.state.equipment.map((e) => ({ type: e.type, w: e.w })), lens,
            jL: pipes.length === 2 ? window.__d3(pipes[0].pts[pipes[0].pts.length - 1], faces.find((f) => f.nid === 'runA').tip) : 9,
            jR: pipes.length === 2 ? window.__d3(pipes[1].pts[0], faces.find((f) => f.nid === 'runB').tip) : 9 }; }""")
        check('라이브 ➡️ 늘리기 — 200mm 배관 trim 거절(310mm) · push 성공(100+210+100=410mm · 틈 0.0mm · 전체 +210mm)',
              '배관이 짧습니다' in pu['tTrim'] and '310mm' in pu['tTrim'] and pu['mid']['eq'] == 0 and pu['mid']['pipes'] == 1
              and '끼우고 뒤를 밀었습니다' in pu['tPush'] and '전체 +210mm' in pu['tPush']
              and len(pu['eq']) == 1 and pu['eq'][0]['type'] == 'tee' and abs(pu['eq'][0]['w'] - 0.21) < 1e-6
              and abs(pu['lens'][0] - 0.1) < 0.001 and abs(pu['lens'][1] - 0.1) < 0.001
              and pu['jL'] < 0.001 and pu['jR'] < 0.001, f"{pu['tPush'][:60]} lens={pu['lens']} jL={pu['jL']:.5f} jR={pu['jR']:.5f}")

        # ④ 속성창 스크롤 고정
        pg.evaluate("""() => { const a = window.__app, st = window.__store;
          a.clearSelection(); a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
          const p = st.makePipe({ name: '150A 헤더', bore: '150A', points: [{ x: -1.2, y: 0.8, z: 0 }, { x: 1.2, y: 0.8, z: 0 }] });
          a.state.pipes.push(p);
          const sk = st.makeEquipment('socket', { name: 'SK-101 용접 소켓', x: 0, y: 0.8826, z: 0, bore: '25A', normal: [0, 1, 0], mount: 'side', wallR: 0.0826 });
          a.state.equipment.push(sk); a.rebuild(); a.select('equipment', sk.id);
          a.propsGuardUntil = 0; a.propsGhostUntil = 0;
        }""")
        pg.wait_for_timeout(400)
        sc0 = pg.evaluate("""() => { const b = document.querySelector('#propBody'); const btn = document.querySelector('#propBody [data-act="mv"][data-axis="x"][data-sign="-1"]');
          const br = btn.getBoundingClientRect(); const bod = b.getBoundingClientRect();
          b.scrollTop = b.scrollTop + (br.top - bod.top) - 40;
          return { st: b.scrollTop, anchor: getComputedStyle(b).overflowAnchor }; }""")
        pg.wait_for_timeout(150)
        base_st = pg.evaluate("() => document.querySelector('#propBody').scrollTop")
        vals = []
        for i in range(5):
            sign = '-1' if i % 2 == 0 else '1'
            sel = f'#propBody [data-act="mv"][data-axis="x"][data-sign="{sign}"]'
            rect = pg.evaluate("(s) => { const el = document.querySelector(s); const r = el.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }", sel)
            pg.mouse.click(rect['x'], rect['y'])
            pg.wait_for_timeout(200)
            vals.append(pg.evaluate("() => ({ st: document.querySelector('#propBody').scrollTop, x: window.__app.state.equipment[0].x })"))
        max_d = max(abs(v['st'] - base_st) for v in vals)
        check('라이브 속성창 스크롤 고정 — ←·→ 5회 클릭 scrollTop 변화 0px(±1px) · overflow-anchor none · 위치 이동',
              base_st > 100 and sc0['anchor'] == 'none' and max_d <= 1.0 and [round(v['x'], 2) for v in vals] == [-0.5, 0, -0.5, 0, -0.5],
              f"base={round(base_st,1)} maxΔ={max_d} xs={[v['x'] for v in vals]}")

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
        check('라이브 version.json — 1.0.59 / 61 / v148',
              vj_resp.status == 200 and vj['versionName'] == '1.0.59' and vj['versionCode'] == 61 and vj['webVersion'] == 'v148',
              f"{vj['versionName']} / {vj['versionCode']} / {vj['webVersion']}")
        dl_resp = p2.goto(f'{BASE}/download.html', wait_until='networkidle')
        dl_txt = p2.inner_text('body')
        check('라이브 download.html — v1.0.59 · easypipe-v1.0.59.apk 링크 · 1.0.58 없음',
              dl_resp.status == 200 and 'v1.0.59' in dl_txt and '1.0.58' not in dl_txt,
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
