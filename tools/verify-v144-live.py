#!/usr/bin/env python3
"""이지배관 v144 라이브(GitHub Pages) 확인 — 버전 배지 v144 · 2D·P&ID 정면 줌 연동 치수(멀리 0 · 확대 등장 · 선택 표시) ·
인쇄 캡처 유지(68개) · 예시 도면 회귀 · 콘솔 에러 0."""
import os

from playwright.sync_api import sync_playwright

URL = 'https://bks1029-ops.github.io/smile-piping-3d/index.html?v=144'
ROOT = '/workspace/projects/smile-piping-3d'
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
  a.focusNewEquipment = () => false; a.afterDrawCamera = () => {}; a.camAnim = null;
  window.__texts = []; window.__style = null;
  const proto = CanvasRenderingContext2D.prototype;
  if (!proto.__v144) {
    proto.__v144 = true;
    const of = proto.fillText, os = proto.stroke, ofl = proto.fill;
    const bump = (k) => { if (window.__style) window.__style[k] = (window.__style[k] || 0) + 1; };
    proto.fillText = function (s, x, y, ...r) { window.__texts.push(String(s)); bump('t:' + this.fillStyle); return of.call(this, s, x, y, ...r); };
    proto.stroke = function (...x) { bump('s:' + this.strokeStyle); return os.apply(this, x); };
    proto.fill = function (...x) { bump('f:' + this.fillStyle); return ofl.apply(this, x); };
  }
  window.__drawOnce = () => { const t = a.twoD; t._boxLog = []; window.__texts = []; t.draw(); return window.__texts.slice(); };
  window.__dimStyleDiff = () => {
    const t = a.twoD;
    const run = (show) => { const sv = t.showDims; t.showDims = show; window.__style = {}; t.draw(); const m = window.__style; window.__style = null; t.showDims = sv; return m; };
    const sum = (m) => (m['s:#7f8fa0'] || 0) + (m['f:#7f8fa0'] || 0) + (m['t:#7f8fa0'] || 0);
    const on = sum(run(true)); const off = sum(run(false)); t.draw();
    return on - off;
  };
  return true;
}
"""


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text[:200]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append('PERR ' + str(e)[:300]))
        resp = pg.goto(URL, wait_until='networkidle')
        check('라이브 index.html?v=144 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v144 (웹 v144 · 앱 v1.0.55)', ver and ver['t'] == 'v144' and 'v144' in ver['title'] and '1.0.55' in ver['title'], str(ver))
        src = pg.evaluate("""async () => {
            const a = await (await fetch('./js/twod.js?v=144')).text();
            const b = await (await fetch('./js/dxf.js?v=144')).text();
            const m = await (await fetch('./js/main.js?v=144')).text();
            return { twod: a.includes('DIM_SCALE_ON = 30') && a.includes('DIM_SPAN_MIN_PX = 58') && a.includes('const zoomDim = !!o.ui && !o.print && !o.cam;'),
                     dxf: b.includes('function nextDimMeta') && b.includes('dimLen'),
                     main144: (m.match(/\\?v=144/g) || []).length, mainOld: (m.match(/\\?v=143/g) || []).length };
        }""")
        check('라이브 twod.js v144 — DIM_SCALE_ON 30 · DIM_SPAN_MIN_PX 58 · zoomDim / dxf.js nextDimMeta',
              src['twod'] and src['dxf'] and src['main144'] >= 12 and src['mainOld'] == 0, str(src))

        pg.evaluate(SETUP)
        pg.evaluate("async () => { window.__app.__store = await import('./js/store.js?v=144'); }")
        pg.evaluate("() => window.__app.loadExample()")
        pg.wait_for_timeout(1300)
        pg.evaluate("""() => { const a = window.__app; a.setMode('plan', true); a.toast('', { timeout: 1 }); a.twoD.setView('front'); }""")
        pg.wait_for_timeout(450)
        pg.evaluate("() => { window.__app.twoD.fit(); }")
        pg.wait_for_timeout(500)
        ex = pg.evaluate("""() => { const t = window.__app.twoD; const d = window.__drawOnce(); t._fitS = t.cam.scale;
            const dimSet = new Set(t.sheet.prims.filter((p) => p.layer === 'DIM' && p.k === 't').map((p) => p.s));
            return { S: +t.cam.scale.toFixed(1), drawn: d.filter((s) => dimSet.has(s)) }; }""")
        check('라이브 예시 도면 2D 정면 맞춤 — 1,000 치수 표시(작은 도면 회귀 없음)',
              ex['S'] >= 30 and '1,000' in ex['drawn'], f"S={ex['S']} drawn={ex['drawn']}")

        big = open(os.path.join(ROOT, 'tools/_scene-big.js'), encoding='utf-8').read()
        binfo = pg.evaluate(big)
        pg.wait_for_timeout(500)
        check('라이브 50구간 big scene 로드(배관 49 · 54구간)', binfo.get('pipes', 0) >= 40, str(binfo))

        for mode, tag in [('plan', '2D'), ('pid', 'P&ID')]:
            pg.evaluate("""([m]) => { const a = window.__app; a.setMode(m, true); a.toast('', { timeout: 1 }); a.twoD.setView('front'); }""", [mode])
            pg.wait_for_timeout(450)
            pg.evaluate("() => { window.__app.twoD.fit(); window.__app.twoD._fitS = window.__app.twoD.cam.scale; window.__app.twoD.schedule(); }")
            pg.wait_for_timeout(450)
            far = pg.evaluate("""() => { const t = window.__app.twoD; const d = window.__drawOnce();
                const dimSet = new Set(t.sheet.prims.filter((p) => p.layer === 'DIM' && p.k === 't').map((p) => p.s));
                const diff = window.__dimStyleDiff();
                return { S: +t.cam.scale.toFixed(1), dimDrawn: d.filter((s) => dimSet.has(s)), diff }; }""")
            check(f'라이브 {tag} 정면 맞춤(멀리 · S={far["S"]}) — 일반 치수 0 · 치수 색 그리기 차 0',
                  far['S'] < 30 and len(far['dimDrawn']) == 0 and far['diff'] == 0,
                  f"S={far['S']} drawn={far['dimDrawn'][:3]} diff={far['diff']}")
            pg.evaluate("() => { const t = window.__app.twoD; t.cam.scale = t._fitS * 5; t.schedule(); }")
            pg.wait_for_timeout(450)
            nr = pg.evaluate("""() => { const t = window.__app.twoD; const d = window.__drawOnce();
                const dimSet = new Set(t.sheet.prims.filter((p) => p.layer === 'DIM' && p.k === 't').map((p) => p.s));
                const diff = window.__dimStyleDiff();
                const parts = []; t.draw();
                t._boxLog = []; t.draw(); const boxes = (t._boxLog || []).slice();
                let ov = 0;
                for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) { const A = boxes[i], B = boxes[j]; if (Math.abs(A.cx - B.cx) < (A.w + B.w) / 2 + 1.5 && Math.abs(A.cy - B.cy) < (A.h + B.h) / 2 + 1.5) ov++; }
                return { S: +t.cam.scale.toFixed(1), dimDrawn: d.filter((s) => dimSet.has(s)), diff, ov }; }""")
            check(f'라이브 {tag} 정면 x5(S={nr["S"]}) — 치수 등장 · OBB 겹침 0',
                  len(nr['dimDrawn']) >= 6 and nr['diff'] > 30 and nr['ov'] == 0,
                  f"drawn={len(nr['dimDrawn'])} diff={nr['diff']} ov={nr['ov']} sample={nr['dimDrawn'][:6]}")
        pg.evaluate("() => { const a = window.__app; a.select('pipe', a.state.pipes[0].id); }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => { const t = window.__app.twoD; t.fit(); t._fitS = t.cam.scale; t.schedule(); }")
        pg.wait_for_timeout(450)
        sel = pg.evaluate("""() => { const t = window.__app.twoD; const d = window.__drawOnce();
            const dimSet = new Set(t.sheet.prims.filter((p) => p.layer === 'DIM' && p.k === 't').map((p) => p.s));
            return { S: +t.cam.scale.toFixed(1), drawn: d.filter((s) => dimSet.has(s)) }; }""")
        check('라이브 P&ID 정면 맞춤 — 선택 배관(p.sel) 치수는 표시', sel['S'] < 30 and len(sel['drawn']) >= 1,
              f"S={sel['S']} drawn={sel['drawn']}")
        pg.evaluate("() => { window.__app.clearSelection(); }")
        pg.wait_for_timeout(200)
        cap = pg.evaluate("""() => { const t = window.__app.twoD; t.fit(); t.buildSheet();
            const arr = t.sheet.prims.filter((p) => p.layer === 'DIM' && p.k === 't').map((p) => p.s);
            const dimSet = new Set(arr);
            window.__texts = []; t.capture({ white: true }); const texts = window.__texts.slice();
            return { n: arr.length, drawn: texts.filter((s) => dimSet.has(s)).length }; }""")
        check('라이브 인쇄 캡처(white) — 화면 배율과 무관하게 모든 치수 숫자 유지(68개)',
              cap['n'] >= 60 and cap['drawn'] == cap['n'], f"dimTexts={cap['n']} drawn={cap['drawn']}")

        check('라이브 콘솔·페이지 에러 0', not errs, str(errs[:2]))
        b.close()

    n = sum(1 for r in results if r[1])
    print(f'\n=== {n}/{len(results)} PASS ===')
    fails = [r for r in results if not r[1]]
    for f in fails:
        print(' -', f[0], '::', f[2])


if __name__ == '__main__':
    main()
