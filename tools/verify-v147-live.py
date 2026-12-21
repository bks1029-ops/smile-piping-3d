#!/usr/bin/env python3
"""이지배관 v147 라이브(GitHub Pages) 확인 — 버전 배지 v147 · 끼워넣기 목록(용접 소켓·니쁠만 · union 없음) ·
외벽 용접 소켓(미절단·외벽 밀착·비드/HAZ) · 외벽 니쁠(공전 45°) · 유니온 150A 1:1 · 예시 도면 회귀 ·
version.json·download.html·APK/AAB 라이브 200 · 콘솔 에러 0."""
import json

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d'
URL = f'{BASE}/index.html?v=147'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


SETUP = r"""
() => {
  const a = window.__app;
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.focusNewEquipment = () => false; a.afterDrawCamera = () => {}; a.followCursorIntoView = () => {}; a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  window.__toast = () => { const el = document.querySelector('#toastHost .toast'); return el ? el.textContent : ''; };
  window.__eq = () => a.state.equipment.map((e) => ({ type: e.type, name: e.name, x: e.x, y: e.y, z: e.z, w: e.w, h: e.h,
    bore: e.bore, mount: e.mount || null, normal: e.normal || null, wallR: e.wallR || null }));
  window.__meshInfo = () => {
    const out = { socket: null, nipple: null, union: null, beads: 0, haz: 0, threads: 0 };
    a.root.traverse((o) => {
      const u = o.userData || {};
      if (u.socket) out.socket = { ...u.socket };
      if (u.nipple) out.nipple = { ...u.nipple };
      if (u.union) out.union = { ...u.union };
      if (u.weldBead) out.beads += 1;
      if (u.heatZone) out.haz += 1;
      if (u.socketThread) out.threads += 1;
    });
    return out;
  };
  window.__freshPipe = () => { const st = window.__store;
    try { a.closeModal(); } catch (e) {}
    a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const p = st.makePipe({ name: '150A 헤더', bore: '150A', material: 'carbon', conn: 'none',
      points: [{ x: -2.5, y: 0.8, z: 0 }, { x: 2.5, y: 0.8, z: 0 }] });
    a.state.pipes.push(p); a.rebuild(); a.select('pipe', p.id);
    return p.id; };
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
        check('라이브 index.html?v=147 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v147 (웹 v147 · 앱 v1.0.58)',
              ver and ver['t'] == 'v147' and 'v147' in ver['title'] and '1.0.58' in ver['title'], str(ver))
        src = pg.evaluate("""async () => {
            const m = await (await fetch('./js/main.js?v=147')).text();
            const bd = await (await fetch('./js/builders.js?v=147')).text();
            const st = await (await fetch('./js/store.js?v=147')).text();
            const i = await (await fetch('./index.html?v=147')).text();
            return { m147: (m.match(/\\?v=147/g) || []).length, m146: (m.match(/\\?v=146/g) || []).length,
              main: m.includes('openWallWeldModal(') && m.includes('insertWallFittingOnPipe(') && m.includes('data-side="1"')
                && m.includes('🔩 외벽 용접 (배관에 꽂기)') && m.includes('용접 소켓 (외벽)') && m.includes('니쁠 (외벽)'),
              ig: (function () { const blk = m.slice(m.indexOf('const INSERT_GROUPS = ['), m.indexOf('const INSERT_MIN_SIDE')); return !blk.includes("type: 'union'") && !blk.includes("label: '유니온") && !blk.includes("label: '니쁠 (장니플)"); })(),
              builders: bd.includes('function buildSocket(') && bd.includes('function buildWallNipple(') && bd.includes('function weldRingGeo(')
                && bd.includes('const od = Math.max(0.012, boreOd(bore));'),
              store: st.includes('export function applySocketSize(') && st.includes('export function applyUnionSize(') && st.includes('export function isSideMounted('),
              index: i.includes('>v147<') && i.includes('웹 v147 · 앱 v1.0.58') };
        }""")
        check('라이브 스크립트 v147 — main.js ?v=147 12곳↑(?v=146 0) · 외벽 용접 모달·INSERT_GROUPS union 없음 · buildSocket·weldRingGeo·applyUnionSize',
              src['m147'] >= 12 and src['m146'] == 0 and src['main'] and src['ig'] and src['builders'] and src['store'] and src['index'],
              str(src))

        pg.evaluate(SETUP)
        pg.evaluate("async () => { window.__store = await import('./js/store.js?v=147'); }")
        pg.wait_for_timeout(150)

        # ① 끼워넣기 목록
        pg.evaluate("() => { try { window.__app.closeModal(); } catch (e) {} window.__freshPipe(); window.__app.openInsertPicker(); }")
        pg.wait_for_timeout(250)
        chips = pg.evaluate("""() => ({ chips: [...document.querySelectorAll('#modalBody [data-ins]')].map((x) => ({ t: x.dataset.ins, side: x.dataset.side || '', label: x.textContent.trim() })),
          text: document.querySelector('#modalBody').innerText })""")
        types = [x['t'] for x in chips['chips']]
        check('라이브 끼워넣기 — 용접 소켓 (외벽)·니쁠 (외벽) 두 항목 · union 없음 · 기존 피팅/밸브/계기 유지',
              any(x['t'] == 'socket' and x['side'] == '1' and '용접 소켓 (외벽)' in x['label'] for x in chips['chips'])
              and any(x['t'] == 'nipple' and x['side'] == '1' and '니쁠 (외벽)' in x['label'] for x in chips['chips'])
              and 'union' not in types and '유니온' not in chips['text']
              and all(l in [x['label'] for x in chips['chips']] for l in ['플랜지', '레듀샤', '플렉시블 조인트', '스팀트랩', 'MOV 밸브', '◐ 압력계 (게이지)', '🌡️ 온도계']),
              f"types={types}")

        # ② 외벽 용접 소켓
        pg.wait_for_timeout(300)
        pg.locator('#modalBody [data-ins="socket"]').click()
        pg.wait_for_timeout(200)
        modal = pg.evaluate("() => ({ title: document.querySelector('#modalTitle').textContent, at: document.querySelector('#wwAt').value, bore: document.querySelector('#wwBore').value })")
        pg.locator('#wwGo').click()
        pg.wait_for_timeout(350)
        sock = pg.evaluate("() => ({ eq: window.__eq(), pipes: window.__app.state.pipes.map((p) => p.points.length), toast: window.__toast(), mesh: window.__meshInfo() })")
        e0 = sock['eq'][0] if sock['eq'] else {}
        check('라이브 용접 소켓 꽂기 — 모달(2500mm·기본 25A) → 150A 외벽 위(y=0.883)·25A·side·미절단(1개 2점)',
              '용접 소켓 (외벽) 꽂기' in modal['title'] and modal['at'] == '2500' and modal['bore'] == '25A'
              and len(sock['eq']) == 1 and e0.get('type') == 'socket' and e0.get('bore') == '25A' and e0.get('mount') == 'side'
              and e0.get('normal') == [0, 1, 0] and abs(e0.get('y', 0) - 0.8826) < 0.0006
              and sock['pipes'] == [2] and '외벽에 용접으로 꽂았습니다' in sock['toast'],
              f"{modal} eq={e0} pipes={sock['pipes']}")
        m0 = sock['mesh']
        check('라이브 소켓 형상 — 두꺼운 몸통 · 암나사 7줄 · 용접 비드 3겹 + 열영향부 2겹 · pen>0',
              m0['socket'] and abs(m0['socket'].get('od', 0) - 0.044) < 0.001 and m0['socket'].get('threads', 0) >= 4
              and m0['beads'] == 3 and m0['haz'] == 2 and m0['threads'] == m0['socket'].get('threads')
              and m0['socket'].get('pen', 0) > 0 and m0['socket'].get('side') is True,
              f"socket={m0['socket']} beads={m0['beads']} haz={m0['haz']} threads={m0['threads']}")
        port = pg.evaluate("() => window.__store.equipPorts(window.__app.state.equipment[0])")
        check('라이브 소켓 바깥 끝 접속구 — tip (0, 0.926, 0) · 25A · fromHere 커서=끝',
              len(port) == 1 and abs(port[0]['tip']['y'] - 0.926) < 0.001 and port[0]['bore'] == '25A'
              and pg.evaluate("() => { const a = window.__app; a.select('equipment', a.state.equipment[0].id); a.fromHere(); return Math.abs(a.cmdCursor.y - 0.926) < 0.001 && a.cmdBore === '25A' && a.cmdAxis === 'y'; }"),
              str(port[0])[:160] if port else 'no port')

        # ③ 외벽 용접 니쁠(50A·앞) + 공전 45° + undo
        pg.evaluate("() => { window.__freshPipe(); window.__app.openInsertPicker(); }")
        pg.wait_for_timeout(200)
        pg.locator('#modalBody [data-ins="nipple"][data-side="1"]').click()
        pg.wait_for_timeout(200)
        pg.evaluate("() => { const b = document.querySelector('#wwBore'); b.value = '50A'; b.dispatchEvent(new Event('change')); for (const x of [...document.querySelectorAll('#modalBody [data-wdir]')]) { if (x.textContent.includes('앞')) { x.click(); break; } } }")
        pg.locator('#wwGo').click()
        pg.wait_for_timeout(350)
        nip = pg.evaluate("() => ({ eq: window.__eq(), mesh: window.__meshInfo(), toast: window.__toast() })")
        n0 = nip['eq'][0] if nip['eq'] else {}
        check('라이브 외벽 니쁠 꽂기 — 50A·앞 방향 → 외벽 밀착 (0, 0.8, 0.083)·normal [0,0,1] · 수나사 9줄·비드 3겹/HAZ 2겹',
              n0.get('type') == 'nipple' and n0.get('mount') == 'side' and n0.get('bore') == '50A' and n0.get('normal') == [0, 0, 1]
              and abs(n0.get('z', 0) - 0.0826) < 0.0006 and abs(n0.get('x', 9)) < 1e-6 and abs(n0.get('y', 0) - 0.8) < 0.0006
              and nip['mesh']['nipple'] and nip['mesh']['nipple'].get('wall') is True and nip['mesh']['nipple'].get('threads', 0) >= 4
              and nip['mesh']['beads'] == 3 and nip['mesh']['haz'] == 2
              and '니쁠 (외벽) 50A' in nip['toast'],
              f"eq={n0} nipples={nip['mesh']['nipple']}")
        pg.evaluate("() => { const a = window.__app; a.select('equipment', a.state.equipment[0].id); }")
        pg.wait_for_timeout(350)
        pg.evaluate("() => { const b = document.querySelector('#propBody [data-act=\"rot3\"][data-k=\"yaw\"][data-d=\"45\"]'); if (b) b.click(); }")
        pg.wait_for_timeout(350)
        orb = pg.evaluate("() => ({ eq: window.__eq()[0], toast: window.__toast() })")
        oe = orb['eq']
        check('라이브 공전 회전 ↻ 우 45° — normal [0,-0.707,0.707] · 위치 재계산(외벽 반지름 0.0826 유지) · 토스트',
              abs(oe['normal'][1] + 0.7071) < 0.002 and abs(oe['normal'][2] - 0.7071) < 0.002 and abs(oe['normal'][0]) < 0.002
              and abs(oe['z'] - 0.7071 * 0.0826) < 0.002 and abs(oe['y'] - (0.8 - 0.7071 * 0.0826)) < 0.002
              and '공전' in orb['toast'] and '0mm 유지' in orb['toast'],
              f"normal={oe['normal']} pos=({oe['x']},{oe['y']},{oe['z']})")
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        back = pg.evaluate("() => window.__eq()[0]")
        check('라이브 되돌리기 — 니쁠 normal [0,0,1] · 위치 (0, 0.8, 0.0826) 복원',
              back['normal'] == [0, 0, 1] and abs(back['z'] - 0.0826) < 0.0006, str(back)[:160])

        # ④ 유니온 150A 1:1 (데이터 호환)
        un = pg.evaluate("""() => { const a = window.__app, st = window.__store;
          window.__freshPipe(); a.insertIntoPipe('union', null, 'trim'); try { a.closeModal(); } catch (e) {} a.rebuild();
          const eq = a.state.equipment[0];
          return { eq: { type: eq.type, bore: eq.bore, w: eq.w, h: eq.h, d: eq.d }, mesh: window.__meshInfo().union,
            pipes: a.state.pipes.map((p) => ({ bore: p.bore, a: p.points[0].x, b: p.points[p.points.length - 1].x })) }; }""")
        ue = un['eq']
        check('라이브 유니온 150A — w 298·h 165.2·endR 0.0826(=boreOd/2) · 배관 양쪽 ±0.149 틈 0 · 150A 유지',
              ue['type'] == 'union' and abs(ue['w'] - 0.298) < 0.001 and abs(ue['h'] - 0.1652) < 1e-9
              and un['mesh'] and abs(un['mesh']['endR'] - 0.0826) < 1e-6
              and len(un['pipes']) == 2 and all(p['bore'] == '150A' for p in un['pipes'])
              and abs(un['pipes'][0]['b'] + 0.149) < 0.0006 and abs(un['pipes'][1]['a'] - 0.149) < 0.0006,
              f"{ue} mesh={un['mesh']} pipes={un['pipes']}")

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
        check('라이브 version.json — 1.0.58 / 60 / v147',
              vj_resp.status == 200 and vj['versionName'] == '1.0.58' and vj['versionCode'] == 60 and vj['webVersion'] == 'v147',
              f"{vj['versionName']} / {vj['versionCode']} / {vj['webVersion']}")
        dl_resp = p2.goto(f'{BASE}/download.html', wait_until='networkidle')
        dl_txt = p2.inner_text('body')
        check('라이브 download.html — v1.0.58 · easypipe-v1.0.58.apk 링크 · 1.0.57 없음',
              dl_resp.status == 200 and 'v1.0.58' in dl_txt and '1.0.57' not in dl_txt,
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
