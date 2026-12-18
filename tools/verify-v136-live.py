#!/usr/bin/env python3
"""이지배관 v136 라이브(GitHub Pages) 확인 — 버전 배지 · 예시 도면 2D 10보기 치수 · 🧲 맞춤 버튼 · 흰 배경 컷."""
import os

from playwright.sync_api import sync_playwright

URL = 'https://bks1029-ops.github.io/smile-piping-3d/index.html?v=136'
ROOT = '/workspace/projects/smile-piping-3d'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 1280, 'height': 800}, device_scale_factor=1)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text[:200]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append(str(e)[:300]))
        resp = pg.goto(URL, wait_until='networkidle')
        check('라이브 index.html?v=136 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 버전 배지 v136 · 웹 v136 · 앱 v1.0.47',
              ver and ver['t'] == 'v136' and '웹 v136 · 앱 v1.0.47' in (ver.get('title') or ''), str(ver))

        pg.evaluate("""() => {
          const a = window.__app;
          try { a.closeModal(); a.setTutorial(false); a.setDrawerOpen(false); a.setPadOpen(false); } catch (e) {}
        }""")
        pg.evaluate("() => { const dw = document.querySelector('#drawer'); if (dw) { dw.hidden = false; dw.style.display = ''; } }")
        pg.wait_for_timeout(150)
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1400)
        pg.evaluate("() => { const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; } }")

        dims = pg.evaluate("""async () => {
          const a = window.__app;
          const dxf = await import('./js/dxf.js?v=136');
          const out = {};
          for (const mode of ['plan', 'pid']) {
            for (const view of ['top', 'front', 'side', 'iso-l', 'iso-r']) {
              const sheet = mode === 'pid'
                ? dxf.buildPid(a.state, { dimAll: true, selId: null, view })
                : dxf.buildPlan(a.state, { dimAll: true, selId: null, view });
              out[mode + ':' + view] = sheet.prims.filter((p) => p.k === 't' && p.layer === 'DIM').map((p) => p.s);
            }
          }
          return out;
        }""")
        all10 = all(('1,000' in v) and ('500' in v) for v in dims.values()) and len(dims) == 10
        check('라이브 — 예시 도면 2D·P&ID 10보기 모두 1,000 · 500 치수', all10,
              '10/10' if all10 else str({k: v for k, v in dims.items() if not ('1,000' in v and '500' in v)}))

        btn = pg.evaluate("""() => {
          const a = window.__app;
          const e = a.state.equipment.find((q) => q.type === 'valve');
          if (!e) return null;
          a.select('equipment', e.id); a.propsGuardUntil = 0; a.propsGhostUntil = 0;
          return true;
        }""")
        pg.wait_for_timeout(200)
        has_btn = pg.evaluate("() => !!document.querySelector('#props [data-act=\"alignsnap\"]')")
        check('라이브 — 속성 창 🧲 맞춤 버튼 있음', bool(btn) and has_btn)

        pg.evaluate("() => { const a = window.__app; a.setMode('plan'); }")
        pg.wait_for_timeout(500)
        cap = pg.evaluate("() => { const c = window.__app.twoD.capture({ white: true }); return { w: c.w, h: c.h }; }")
        check('라이브 — 흰 배경 컷 도면 경계 맞춤(≤2200px)', 600 <= cap['w'] <= 2200, str(cap))

        pg.evaluate("() => window.__app.openPrintPanel()")
        pg.wait_for_timeout(450)
        ov = pg.evaluate("""() => {
          const R = (sel) => { const el = document.querySelector(sel); const b = el.getBoundingClientRect(); return { l: b.left, t: b.top, r: b.right, b: b.bottom }; };
          const overlap = (a, b) => a.l < b.r - 0.5 && a.r > b.l + 0.5 && a.t < b.b - 0.5 && a.b > b.t + 0.5;
          const pp = R('#printPanel'), bar = R('#twoBar'), pad = R('#twoPad');
          return { bar: overlap(bar, pp), pad: overlap(pad, pp) };
        }""")
        check('라이브 — 인쇄 패널 열림 시 #twoBar·#twoPad 겹침 0', not ov['bar'] and not ov['pad'], str(ov))

        pg.screenshot(path=os.path.join(ROOT, 'preview-v136-live.png'))
        check('라이브 콘솔·페이지 에러 0', not errs, str(errs[:2]) if errs else '없음')
        b.close()
    npass = sum(1 for _, ok, _ in results if ok)
    print(f'\n=== v136 라이브 확인: {npass}/{len(results)} PASS ===')
    for name, ok, d in results:
        if not ok:
            print('  FAIL', name, d)


if __name__ == '__main__':
    main()
