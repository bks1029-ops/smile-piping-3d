#!/usr/bin/env python3
"""v104 라이브 확인 — GitHub Pages(v104)에서 대형 장면을 3D·2D·P&ID로 찍고 검사한다."""
import json
import os
from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d/'
OUT = '/workspace/shots-v104-live'
ROOT = '/workspace/projects/smile-piping-3d'


def main():
    os.makedirs(OUT, exist_ok=True)
    SCENE = open(os.path.join(ROOT, 'tools/_scene-big.js')).read()
    errs = []
    results = []

    def check(name, ok, detail=''):
        results.append((name, bool(ok)))
        print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.goto(f'{BASE}index.html?v=104', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
            localStorage.setItem('smilePiping3D.mode', '3d');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(1200)
        page.evaluate("""async () => {
          const a = window.__app;
          a.__store = await import('./js/store.js?v=104');
          a.__dxf = await import('./js/dxf.js?v=104');
          try { a.closeModal(); } catch (e) {}
          try { a.setTutorial(false); } catch (e) {}
        }""")
        info = page.evaluate(SCENE)
        check('라이브 — 대형 장면 구성', info['pipes'] >= 40 and info['valves'] == 15, json.dumps(info))
        page.wait_for_timeout(600)
        page.evaluate("() => { const a=window.__app; a.setMode('3d', true); try{a.setView('top');}catch(e){} a.toast('', {timeout:1}); }")
        page.wait_for_timeout(900)
        page.screenshot(path=f'{OUT}/01-3d.png')
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(800)
        page.evaluate("() => { window.__app.twoD.fit(); }")
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/02-plan.png')
        plan = page.evaluate("""() => {
          const a = window.__app; const dxf = a.__dxf;
          const s = dxf.buildPlan(a.state, { dimAll: true, view: 'top' });
          const closed = s.prims.filter((p) => p.k === 'p' && p.closed && p.pts.length === 4).length;
          const texts = s.prims.filter((p) => p.k === 't').map((p) => p.s);
          const bad = texts.filter((t) => !/^[\\d,]+$/.test(t));
          return { closed, texts: texts.length, bad };
        }""")
        check('라이브 2D — 사각형(탱크) 그려짐 · 글자는 치수 숫자뿐', plan['closed'] >= 3 and not plan['bad'],
              json.dumps(plan, ensure_ascii=False)[:200])
        page.evaluate("() => { const a=window.__app; a.twoD.setView('iso-l'); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(500)
        page.evaluate("() => { window.__app.twoD.fit(); }")
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/03-iso-l.png')
        page.evaluate("() => { const a=window.__app; a.twoD.setView('iso-r'); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(500)
        page.evaluate("() => { window.__app.twoD.fit(); }")
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/04-iso-r.png')
        page.evaluate("() => { const a=window.__app; a.setMode('pid', true); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(900)
        page.screenshot(path=f'{OUT}/05-pid.png')
        pid = page.evaluate("""() => {
          const a = window.__app; const dxf = a.__dxf;
          const chains = dxf.developPid(a.state).length;
          const s = dxf.buildPid(a.state, {});
          const texts = s.prims.filter((p) => p.k === 't').length;
          const b = s.bounds;
          return { chains, texts, w: +(b.max[0] - b.min[0]).toFixed(1), h: +(b.max[1] - b.min[1]).toFixed(1),
                   scale: +a.twoD.cam.scale.toFixed(1) };
        }""")
        check('라이브 P&ID — 글자 0 · 계통 20 · 펼쳐짐', pid['texts'] == 0 and pid['chains'] < info['pipes'] and pid['w'] >= 5,
              json.dumps(pid))
        ui = page.evaluate("""() => {
          const r = (id) => { const e = document.getElementById(id); const b = e.getBoundingClientRect(); return { y: Math.round(b.y), h: Math.round(b.height) }; };
          const views = [...document.querySelectorAll('#twoViews [data-view]')].map((b) => b.dataset.view);
          return { views, pad: r('twoPad'), bar: r('twoBar'), cmd: r('cmdForm'),
                   overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth };
        }""")
        check('라이브 UI — 보기 5종 · 2줄 바 · 겹침 0 · 넘침 0',
              ui['views'] == ['top', 'front', 'side', 'iso-l', 'iso-r']
              and ui['pad']['y'] + ui['pad']['h'] <= ui['bar']['y'] and ui['bar']['y'] + ui['bar']['h'] <= ui['cmd']['y']
              and ui['overflow'] <= 0, json.dumps(ui, ensure_ascii=False))
        check('라이브 콘솔 오류 0', not errs, str(errs[:3]))
        browser.close()
    ok = sum(1 for r in results if r[1])
    print(f'\n{ok}/{len(results)} PASS · 스크린샷 {OUT}')
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
