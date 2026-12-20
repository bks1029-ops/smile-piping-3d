#!/usr/bin/env python3
"""이지배관 v145 라이브(GitHub Pages) 확인 — 버전 배지 v145 · 스팀트랩·MOV·니쁠·유니온 끼워넣기(접합면 틈 0 · 플랜지/나사 ·
다이어프램/전동) · 2D·BOM · 예시 도면 회귀 · version.json·download.html·APK/AAB 라이브 200 · 콘솔 에러 0."""
import json

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d'
URL = f'{BASE}/index.html?v=145'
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
  window.__live = {
    reset: (lenM) => { const st = window.__store; a.clearSelection && a.clearSelection();
      a.state.equipment = [];
      a.state.pipes = [st.makePipe({ name: 'LIVE', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: -lenM / 2, y: 0.8, z: 0 }, { x: lenM / 2, y: 0.8, z: 0 }] })];
      a.state.notes = []; a.rebuild(); a.select('pipe', a.state.pipes[0].id); },
    insert: (type, mode) => { const a2 = window.__app; try { a2.closeModal(); } catch (e) {} a2.openInsertPicker();
      const chips = [...document.querySelectorAll('#modalBody [data-ins]')].map((x) => x.dataset.ins);
      const b = document.querySelector(`#modalBody [data-ins="${type}"]`); if (!b) return { err: 'chip', chips };
      b.click(); const m = document.querySelector(`#modalBody [data-insmode="${mode}"]`); if (!m) return { err: 'mode' };
      m.click(); return { ok: true, chips }; },
    snap: () => { const st = window.__store; const eq = a.state.equipment[a.state.equipment.length - 1];
      const faces = eq ? st.equipConnectFaces(eq) : [];
      let gap = 1e9;
      faces.forEach((f) => { a.state.pipes.forEach((p) => { [p.points[0], p.points[p.points.length - 1]].forEach((q) => { gap = Math.min(gap, Math.hypot(q.x - f.tip.x, q.y - f.tip.y, q.z - f.tip.z)); }); }); });
      return { eq: eq ? { id: eq.id, type: eq.type, w: eq.w, h: eq.h, conn: eq.conn, bore: eq.bore, movStyle: eq.movStyle || null, actColor: eq.actColor || null } : null,
        pipes: a.state.pipes.length, gap, eqCount: a.state.equipment.length }; },
    setField: (field, value) => { a.renderProps(); const el = document.querySelector(`#propBody [data-f="${field}"]`);
      if (!el) return { err: 'field', fields: [...document.querySelectorAll('#propBody [data-f]')].map((x) => x.dataset.f) };
      el.value = value; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true }));
      const sp = a.getSelectedSpec(); return { ok: true, spec: sp ? { conn: sp.conn, movStyle: sp.movStyle, actColor: sp.actColor, w: sp.w } : null }; },
  };
  return true;
}
"""


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 900, 'height': 700}, device_scale_factor=2)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text[:200]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append('PERR ' + str(e)[:300]))
        resp = pg.goto(URL, wait_until='networkidle')
        check('라이브 index.html?v=145 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v145 (웹 v145 · 앱 v1.0.56)',
              ver and ver['t'] == 'v145' and 'v145' in ver['title'] and '1.0.56' in ver['title'], str(ver))
        src = pg.evaluate("""async () => {
            const m = await (await fetch('./js/main.js?v=145')).text();
            const s = await (await fetch('./js/store.js?v=145')).text();
            const b = await (await fetch('./js/builders.js?v=145')).text();
            const d = await (await fetch('./js/dxf.js?v=145')).text();
            return { main145: (m.match(/\\?v=145/g) || []).length, main144: (m.match(/\\?v=144/g) || []).length,
              ins: m.includes("type: 'steam_trap', label: '스팀트랩'") && m.includes("type: 'mov', label: 'MOV 밸브'") && m.includes("type: 'nipple', label: '니쁠 (장니플)'") && m.includes("type: 'union', label: '유니온 (소켓)'"),
              store: s.includes('export const STEAM_TRAP_LEN') && s.includes('export const MOV_LEN') && s.includes('export function movStyleOf'),
              bld: b.includes('function buildSteamTrap(spec)') && b.includes('function buildMovValve(spec)') && b.includes("if (style === 'motor')"),
              dxf: d.includes("steam_trap: 'ST', mov: 'MOV'") && d.includes("if (t === 'steam_trap')") && d.includes("if (t === 'mov')") };
        }""")
        check('라이브 스크립트 v145 — main.js ?v=145 12곳(?v=144 0) · 끼워넣기 4종 · store/builders/dxf 새 코드',
              src['main145'] >= 12 and src['main144'] == 0 and src['ins'] and src['store'] and src['bld'] and src['dxf'], str(src))

        pg.evaluate(SETUP)
        pg.evaluate("async () => { window.__store = await import('./js/store.js?v=145'); }")

        # ① 스팀트랩 trim — 접합면 틈 0 · 406mm · 플랜지 2 → 단조 전환
        pg.evaluate("() => window.__live.reset(4)")
        r = pg.evaluate("() => window.__live.insert('steam_trap', 'trim')")
        pg.wait_for_timeout(200)
        s = pg.evaluate("() => window.__live.snap()")
        check('라이브 끼워넣기 칩 4종(nipple·union·steam_trap·mov)',
              all(k in r.get('chips', []) for k in ('nipple', 'union', 'steam_trap', 'mov')), str(r.get('chips')))
        check('라이브 스팀트랩 100A trim — w 406mm · 배관 2 · 접합면 틈 0.000m',
              r.get('ok') and s['eq']['type'] == 'steam_trap' and abs(s['eq']['w'] - 0.406) < 0.0006 and s['pipes'] == 2 and s['gap'] < 0.0006,
              f"w={s['eq']['w']} pipes={s['pipes']} gap={s['gap']:.5f}")
        pg.evaluate("(id) => { window.__app.select('equipment', id); window.__app.renderProps(); }", s['eq']['id'])
        rr = pg.evaluate("() => window.__live.setField('conn', 'forged')")
        pg.wait_for_timeout(200)
        s2 = pg.evaluate("() => window.__live.snap()")
        check('라이브 스팀트랩 속성 — 연결 방식 "단조(나사)" 전환 유지 · 접합면 틈 0.000m',
              rr.get('ok') and rr['spec']['conn'] == 'forged' and s2['eq']['conn'] == 'forged' and s2['gap'] < 0.0006,
              str(rr.get('spec')) + f" gap={s2['gap']:.5f}")

        # ② MOV push — 292mm · 다이어프램 → 전동(적색)
        pg.evaluate("() => window.__live.reset(4)")
        r = pg.evaluate("() => window.__live.insert('mov', 'push')")
        pg.wait_for_timeout(200)
        s = pg.evaluate("() => window.__live.snap()")
        check('라이브 MOV 100A push — w 292mm · 다이어프램 기본 · 접합면 틈 0.000m',
              r.get('ok') and s['eq']['type'] == 'mov' and abs(s['eq']['w'] - 0.292) < 0.0006 and s['eq']['movStyle'] == 'diaphragm' and s['gap'] < 0.0006,
              f"w={s['eq']['w']} style={s['eq']['movStyle']} gap={s['gap']:.5f}")
        pg.evaluate("(id) => { window.__app.select('equipment', id); window.__app.renderProps(); }", s['eq']['id'])
        rr = pg.evaluate("() => window.__live.setField('movStyle', 'motor')")
        pg.wait_for_timeout(150)
        rc = pg.evaluate("() => window.__live.setField('actColor', '#c0392b')")
        pg.wait_for_timeout(150)
        s3 = pg.evaluate("() => window.__live.snap()")
        check('라이브 MOV 속성 — 구동 방식 "전동(모터)" · 구동기 색 적색(#c0392b) 전환',
              rr.get('ok') and rr['spec']['movStyle'] == 'motor' and rc.get('ok') and rc['spec']['actColor'] == '#c0392b'
              and s3['eq']['movStyle'] == 'motor' and s3['eq']['actColor'] == '#c0392b' and s3['gap'] < 0.0006,
              str([rr.get('spec'), rc.get('spec')]))

        # ③ 니쁠·유니온
        pg.evaluate("() => window.__live.reset(4)")
        r = pg.evaluate("() => window.__live.insert('nipple', 'trim')")
        pg.wait_for_timeout(150)
        s = pg.evaluate("() => window.__live.snap()")
        check('라이브 니쁠 끼워넣기 — 100mm · 접합면 틈 0.000m', r.get('ok') and abs(s['eq']['w'] - 0.10) < 0.0006 and s['gap'] < 0.0006,
              f"w={s['eq']['w']} gap={s['gap']:.5f}")
        pg.evaluate("() => window.__live.reset(4)")
        r = pg.evaluate("() => window.__live.insert('union', 'trim')")
        pg.wait_for_timeout(150)
        s = pg.evaluate("() => window.__live.snap()")
        check('라이브 유니온(소켓) 끼워넣기 — 206mm · 접합면 틈 0.000m', r.get('ok') and abs(s['eq']['w'] - 0.206) < 0.0006 and s['gap'] < 0.0006,
              f"w={s['eq']['w']} gap={s['gap']:.5f}")

        # ④ 끼워넣기 체인(니쁠·유니온·스팀트랩·MOV) → 2D 평면 부속 기호 · BOM 4종
        pg.evaluate("""() => { const a = window.__app; window.__live.reset(7);
            [['nipple', 'trim'], ['union', 'push'], ['steam_trap', 'trim'], ['mov', 'push']].forEach(([t, m]) => {
              const r = a.state.pipes[a.state.pipes.length - 1]; a.select('pipe', r.id); a.insertIntoPipe(t, null, m); }); }""")
        pg.wait_for_timeout(300)
        two = pg.evaluate("""() => { const a = window.__app; const bom = a.buildBom(); const names = bom.parts.map((p) => p.name);
            a.setMode('plan', true); a.toast('', { timeout: 1 }); a.twoD.setView('top'); a.twoD.draw(); const t = a.twoD;
            const prims = t.sheet ? t.sheet.prims : []; a.setMode('3d', true); a.toast('', { timeout: 1 });
            return { eq: a.state.equipment.length, names, n: prims.length, fit: prims.filter((p) => p.layer === 'FITTING').length }; }""")
        check('라이브 끼워넣기 체인 4종 → 2D 평면 부속 기호 · BOM(니쁠·유니온·스팀트랩·MOV)',
              two['eq'] == 4 and two['n'] > 30 and two['fit'] >= 10 and all(any(k in x for x in two['names']) for k in ('니쁠', '유니온', '스팀트랩', 'MOV 밸브')),
              f"eq={two['eq']} prims={two['n']} fitting={two['fit']} parts={two['names']}")

        # ⑤ 예시 도면 회귀
        pg.evaluate("() => window.__app.loadExample()")
        pg.wait_for_timeout(1100)
        ex = pg.evaluate("() => ({ mode: window.__app.mode, pipes: window.__app.state.pipes.length, eq: window.__app.state.equipment.length })")
        check('라이브 예시 도면 회귀 — 정상 로드', ex['pipes'] >= 2 and ex['eq'] >= 2, str(ex))
        check('라이브 콘솔·페이지 에러 0', not errs, str(errs[:2]))
        c.close()

        # ⑥ version.json · download.html · APK/AAB 라이브 HTTP
        c2 = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        p2 = c2.new_page()
        vj_resp = p2.goto(f'{BASE}/version.json', wait_until='networkidle')
        vj = json.loads(p2.inner_text('body'))
        check('라이브 version.json — 1.0.56 / 58 / v145', vj_resp.status == 200 and vj['versionName'] == '1.0.56' and vj['versionCode'] == 58 and vj['webVersion'] == 'v145',
              f"{vj['versionName']} / {vj['versionCode']} / {vj['webVersion']}")
        dl_resp = p2.goto(f'{BASE}/download.html', wait_until='networkidle')
        dl_txt = p2.inner_text('body')
        check('라이브 download.html — v1.0.56 · 9.7MB · easypipe-v1.0.56.apk 링크',
              dl_resp.status == 200 and 'v1.0.56' in dl_txt and '1.0.55' not in dl_txt,
              p2.evaluate("() => { const a = document.getElementById('apkBtn'); return a ? a.getAttribute('href') : null; }"))
        for path, size in [(vj['apk'], vj['apkBytes']), (vj['aab'], vj['aabBytes'])]:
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
