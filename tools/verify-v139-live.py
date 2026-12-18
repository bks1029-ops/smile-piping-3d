#!/usr/bin/env python3
"""이지배관 v139 라이브(GitHub Pages) 확인 — 버전 배지 v139 · 📏 3D 치수 기본 '선택 배관만'(선택 없음 0개) ·
📏 치수 버튼 순환 · 📝 명령창 말풍선(선택 배관 spec.memo · 3안 지시선 태그) · 📐 CAD 뷰 · 모바일 ≡/속성 겹침 · 콘솔 에러 0."""
import os

from playwright.sync_api import sync_playwright

URL = 'https://bks1029-ops.github.io/smile-piping-3d/index.html?v=139'
ROOT = '/workspace/projects/smile-piping-3d'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


def wait_drawer(pg, want_open):
    pg.wait_for_function("""(want) => { const d = document.querySelector('#drawer');
          const r = d.getBoundingClientRect();
          const open = d.classList.contains('open');
          if (open !== want) return false;
          if (want) return r.top < window.innerHeight - 50 && r.bottom <= window.innerHeight + 1;
          return r.top >= window.innerHeight - 1; }""", arg=want_open, timeout=8000)


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 1536, 'height': 900}, device_scale_factor=1)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text[:200]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append(str(e)[:300]))
        resp = pg.goto(URL, wait_until='networkidle')
        check('라이브 index.html?v=139 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 버전 배지 v139 · 웹 v139 · 앱 v1.0.50',
              ver and ver['t'] == 'v139' and '웹 v139 · 앱 v1.0.50' in (ver.get('title') or ''), str(ver))
        pg.evaluate("""() => { const a = window.__app; try { a.closeModal(); a.setTutorial(false); a.setDrawerOpen(false); a.setPadOpen(false); } catch (e) {}
          try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.setItem('smilePiping3D.cadView','off'); } catch (e) {} }""")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(800)
        d0 = pg.evaluate("""() => { const a = window.__app; const b = document.querySelector('#btnDims');
          return { mode: a.dimMode, data: b.dataset.dimMode, pressed: b.getAttribute('aria-pressed'),
                   nodes: document.querySelectorAll('#dimLayer .dim-label').length }; }""")
        check("라이브 첫 진입 — 3D 치수 기본 'selected' · 버튼 data-dim-mode=selected · 라벨 0개",
              d0['mode'] == 'selected' and d0['data'] == 'selected' and d0['pressed'] == 'true' and d0['nodes'] == 0, str(d0))

        # 예시 도면 불러오기 — 선택 없음이면 라벨 0개
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1300)
        ex = pg.evaluate("""() => { const a = window.__app;
          return { pipes: a.state.pipes.map((p) => p.id), n: a.state.pipes.length,
                   nodes: document.querySelectorAll('#dimLayer .dim-label').length, mode: a.dimMode, sel: a.selection }; }""")
        check('라이브 예시 도면 — 선택 없음 → 치수 라벨 0개 (화면을 가리지 않음)',
              ex['n'] == 2 and ex['nodes'] == 0 and ex['mode'] == 'selected' and ex['sel'] is None, str(ex))
        # 배관 1개 선택 → 그 배관 라벨만
        pg.evaluate("(id) => { const a = window.__app; a.select('pipe', id); }", ex['pipes'][0])
        pg.wait_for_timeout(400)
        s1 = pg.evaluate("""() => { const a = window.__app;
          return { items: a.dimItems.map((i) => i.text), shown: [...document.querySelectorAll('#dimLayer .dim-label')].filter((e) => e.style.display !== 'none').map((e) => e.textContent) }; }""")
        check('라이브 배관 1개 선택 — 그 배관 라벨만("1,000mm (150A)")',
              s1['items'] == ['1,000mm (150A)'] and s1['shown'] == ['1,000mm (150A)'], str(s1))
        # 📏 치수 버튼 순환
        pg.locator('#btnDims').click()
        pg.wait_for_timeout(350)
        c1 = pg.evaluate("() => ({ mode: window.__app.dimMode, n: window.__app.dimItems.length, toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' })")
        pg.locator('#btnDims').click()
        pg.wait_for_timeout(350)
        c2 = pg.evaluate("() => ({ mode: window.__app.dimMode, n: window.__app.dimItems.length, toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' })")
        pg.locator('#btnDims').click()
        pg.wait_for_timeout(350)
        c3 = pg.evaluate("() => ({ mode: window.__app.dimMode, n: window.__app.dimItems.length, toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' })")
        check('📏 치수 버튼 순환 — 전체(2개·📏 전체 치수 표시) → 끔(0개·📏 치수 끔) → 선택 배관만(1개)',
              c1['mode'] == 'all' and c1['n'] == 2 and '📏 전체 치수 표시' in c1['toast']
              and c2['mode'] == 'off' and c2['n'] == 0 and '📏 치수 끔' in c2['toast']
              and c3['mode'] == 'selected' and c3['n'] == 1 and '📏 선택 배관만 치수 표시' in c3['toast'],
              f"{c1} / {c2} / {c3}")

        # 📝 명령창 말풍선 — 고른 배관에 spec.memo + 3안 지시선 태그
        pm = pg.evaluate("""() => { const a = window.__app; a.runCommandLine('말풍선 테스트');
          const p = a.state.pipes.find((q) => q.id === a.selection.id);
          const ml = [...document.querySelectorAll('#memoLayer .memo-label')].find((e) => !e.hidden);
          if (!ml) return { memo: p ? p.memo : null, ml: null };
          const box = ml.querySelector('.memo-txt'); const cs = getComputedStyle(box);
          const bf = getComputedStyle(ml, '::before'); const af = getComputedStyle(ml, '::after');
          return { memo: p ? p.memo : null, toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
                   text: ml.textContent, bg: cs.backgroundColor, color: cs.color, bb: cs.borderBottomColor,
                   dotW: bf.width, dotBg: bf.backgroundColor, ldW: af.width, ldBg: af.backgroundColor }; }""")
        check('라이브 명령창 "말풍선 테스트" (배관 선택) → spec.memo=테스트 · 3D 라벨 "테스트"(📝 없음) · 토스트',
              pm.get('memo') == '테스트' and pm.get('text') == '테스트' and '말풍선을 달았습니다' in (pm.get('toast') or ''),
              str(pm))
        check('라이브 말풍선 3안 태그 — 다크 rgba(15,23,42,0.92)·#f8fafc·아래 #f87171 · 빨간 점 7px · 사선 지시선 18px',
              pm.get('bg') == 'rgba(15, 23, 42, 0.92)' and pm.get('color') == 'rgb(248, 250, 252)'
              and pm.get('bb') == 'rgb(248, 113, 113)' and pm.get('dotW') == '7px'
              and pm.get('dotBg') == 'rgb(220, 38, 38)' and pm.get('ldW') == '18px'
              and pm.get('ldBg') == 'rgb(203, 213, 225)', str(pm))

        # 📐 CAD 뷰 — 흰 태그 + 밝은 바탕
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(800)
        cad = pg.evaluate("""() => { const a = window.__app; const ml = [...document.querySelectorAll('#memoLayer .memo-label')].find((e) => !e.hidden);
          const box = ml ? ml.querySelector('.memo-txt') : null; const cs = box ? getComputedStyle(box) : null;
          return { cad: a.cadView, bg: a.scene.background.getHexString(), body: document.body.classList.contains('cad-view'),
                   tagBg: cs ? cs.backgroundColor : null, tagColor: cs ? cs.color : null }; }""")
        check('라이브 📐 CAD 뷰 — 밝은 바탕 f4f6f9 · 말풍선 흰 태그 rgba(255,255,255,0.95)·#0f172a',
              cad['cad'] and cad['body'] and cad['bg'] == 'f4f6f9' and cad['tagBg'] == 'rgba(255, 255, 255, 0.95)'
              and cad['tagColor'] == 'rgb(15, 23, 42)', str(cad))
        pg.wait_for_timeout(400)
        pg.screenshot(path=os.path.join(ROOT, 'preview-v139-live.png'))
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(600)

        # 모바일 390×844 — ≡ 메뉴와 속성 시트가 겹치지 않는다
        pg.set_viewport_size({'width': 390, 'height': 844})
        pg.wait_for_timeout(500)
        pg.evaluate("() => { const a = window.__app; if (a.selection) a.renderProps(); }")
        pg.wait_for_timeout(500)
        m0 = pg.evaluate("() => ({ propsHidden: document.querySelector('#props').hidden, drawerOpen: document.querySelector('#drawer').classList.contains('open') })")
        pg.locator('#btnDrawer').click()
        wait_drawer(pg, True)
        pg.wait_for_timeout(150)
        m1 = pg.evaluate("""() => { const p = document.querySelector('#props'); const d = document.querySelector('#drawer'); const r = d.getBoundingClientRect();
          let ov = false; if (!p.hidden) { const a = p.getBoundingClientRect(); const w = Math.min(a.right, r.right) - Math.max(a.left, r.left); const h = Math.min(a.bottom, r.bottom) - Math.max(a.top, r.top); ov = Math.max(0, w) * Math.max(0, h) > 4; }
          return { propsHidden: p.hidden, drawerOpen: d.classList.contains('open'), drawerVisible: r.top < window.innerHeight - 50 && r.bottom <= window.innerHeight + 1, overlap: ov }; }""")
        pg.locator('#btnDrawer').click()
        wait_drawer(pg, False)
        check('라이브 모바일 390×844 — 속성 시트 열림 → ≡ 메뉴 클릭 → 속성 시트 닫힘 · 드로어만 보임 · 겹침 없음',
              (not m0['propsHidden']) and (not m0['drawerOpen']) and m1['propsHidden'] and m1['drawerOpen']
              and m1['drawerVisible'] and not m1['overlap'], f"{m0} → {m1}")

        check('라이브 콘솔·페이지 에러 0', not errs, str(errs[:2]) if errs else '없음')
        b.close()
    npass = sum(1 for _, ok, _ in results if ok)
    print(f'\n=== v139 라이브 확인: {npass}/{len(results)} PASS ===')
    for name, ok, d in results:
        if not ok:
            print('  FAIL', name, d)


if __name__ == '__main__':
    main()
