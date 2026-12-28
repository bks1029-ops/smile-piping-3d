#!/usr/bin/env python3
"""이지배관 v157 라이브(GitHub Pages) 확인 — #appVer v157 · ?v=157 · offset-calc.js?v=157 ·
모바일 ☰ → 🧮 오프셋 계산기 하단 시트 → 45° 세로 600 → 721.5mm · 각도 800×600 → 898.4mm · 도해 · 클립보드 복사 ·
데스크톱 1280 상단 버튼 · version.json 1.0.68/70/v157 · download.html v1.0.68 · APK/AAB 200 · 콘솔 0.
"""
import importlib.util
import json
import os

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d'
URL = f'{BASE}/index.html?v=157'
HERE = os.path.dirname(os.path.abspath(__file__))
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


spec = importlib.util.spec_from_file_location('verify_v157', os.path.join(HERE, 'verify-v157.py'))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
SETUP = mod.SETUP


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, has_touch=True, is_mobile=True)
        c.grant_permissions(['clipboard-read', 'clipboard-write'], origin='https://bks1029-ops.github.io')
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.fitAuto','off');}catch(e){}")
        pg = c.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text[:200]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append('PERR ' + str(e)[:300]))
        resp = pg.goto(URL, wait_until='networkidle')
        check('라이브 index.html?v=157 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v157 (웹 v157 · 앱 v1.0.68)',
              ver and ver['t'] == 'v157' and 'v157' in ver['title'] and '1.0.68' in ver['title'], str(ver))
        src = pg.evaluate("""async () => {
            const m = await (await fetch('./js/main.js?v=157')).text();
            const i = await (await fetch('./index.html?v=157')).text();
            const oc = await (await fetch('./js/offset-calc.js?v=157')).text();
            const css = await (await fetch('./css/style.css?v=157')).text();
            return { m157: (m.match(/\\?v=157/g) || []).length, old: (m.match(/\\?v=156/g) || []).length,
              main: m.includes('OffsetCalc') && m.includes('./offset-calc.js?v=157') && m.includes('setupOffsetCalc()')
                && m.includes('pinchPivotTarget(') && m.includes('multiTouchTapBlocked()'),
              oc: oc.includes('export function calc45') && oc.includes('export function calcAngle') && oc.includes('ELBOW45_FACE')
                && oc.includes('buildDiagram') && !oc.includes('스마일산업') && oc.includes('./store.js?v=157'),
              index: i.includes('>v157<') && i.includes('웹 v157 · 앱 v1.0.68') && i.includes('?v=157') && !i.includes('?v=156')
                && i.includes('btnOffsetCalc') && i.includes('btnOffsetCalcDrawer'),
              css: css.includes('.occ-root') && css.includes('.drawer-calc') && css.includes('min-width: 1280px') };
        }""")
        check('라이브 스크립트 v157 — main.js ?v=157 13곳(구버전 0) · offset-calc.js?v=157 계산 함수 · index 버튼·버전 · style.css .occ-*',
              src['m157'] >= 12 and src['old'] == 0 and src['main'] and src['oc'] and src['index'] and src['css'], str(src))

        pg.evaluate(SETUP)
        pg.wait_for_timeout(150)
        # 상단 바 넘침 0 · 도구 서랍 → 계산기 → 45° 600
        bar = pg.evaluate("() => { const tb = document.querySelector('#topbar'); return { sw: tb.scrollWidth, cw: tb.clientWidth, h: Math.round(tb.getBoundingClientRect().height), top: getComputedStyle(document.querySelector('#btnOffsetCalc')).display }; }")
        check('라이브 모바일 상단 바 넘침 0 · 상단 계산기 버튼 숨김(서랍 버튼 사용)',
              bar['sw'] <= bar['cw'] and bar['h'] <= 53 and bar['top'] == 'none', str(bar))
        pg.click('#btnDrawer')
        pg.wait_for_timeout(420)
        pg.click('#btnOffsetCalcDrawer')
        pg.wait_for_timeout(420)
        s0 = pg.evaluate("() => window.__calcState()")
        check('라이브 ☰ 도구 서랍 → 🧮 오프셋 계산기 — 하단 시트 열림 · 45° 엘보 기본 · 100A · LR · 20구경',
              s0['open'] and s0['tab'] == '45' and s0['boreValue'] == '100A' and s0['boreOptions'] == 20
              and s0['lrActive'] and s0['card']['w'] == 390 and abs(s0['card']['b'] - 844) <= 1 and not s0['drawerOpen'],
              f"card={s0['card']} tab={s0['tab']} bore={s0['boreValue']}")
        pg.fill('#occV45', '600')
        pg.wait_for_timeout(220)
        s1 = pg.evaluate("() => window.__calcState()")
        check('라이브 45° · 100A · 세로 600 — 중심 848.5 · 엘보 63.5×2 · 절단 721.5mm(현장 722) · 도해(양쪽 엘보·✂ 절단)',
              abs(s1['model']['center'] - 848.5281) < 1e-3 and abs(s1['model']['cut'] - 721.5281) < 1e-3
              and '721.5' in s1['resultText'] and '848.5' in s1['resultText'] and '63.5' in s1['resultText']
              and '722mm' in s1['resultText'] and s1['svgHasElbows'] == 2 and s1['svgHasCut'] == 1 and not s1['svgClipped']
              and s1['copyText'] == '[100A · 45° LR] 세로 600 → 중심 848.5mm · 엘보 63.5×2 · 절단 721.5mm',
              f"cut={s1['model']['cut']:.3f} copy={s1['copyText']}")
        pg.fill('#occH45', '800')
        pg.wait_for_timeout(200)
        s2 = pg.evaluate("() => window.__calcState()")
        check('라이브 가로 800 + 세로 600 — 45° 대각선 848.5 + 남는 직관 200.0 · 절단 721.5',
              abs(s2['model']['extra'] - 200) < 1e-6 and '남는 직관 200.0mm' in s2['resultText'] and '직관 200' in s2['svgTexts'],
              s2['resultText'][:90])
        pg.click('#occTabAngle')
        pg.wait_for_timeout(150)
        pg.fill('#occHAngle', '800')
        pg.fill('#occVAngle', '600')
        pg.wait_for_timeout(220)
        s3 = pg.evaluate("() => window.__calcState()")
        check('라이브 각도 구하기 · 100A · 800×600 — 빗변 1000.0 · 각도 36.9°(약 37°) · 엘보 50.8(51.0) · 절단 898.4mm',
              abs(s3['model']['hyp'] - 1000) < 1e-6 and abs(s3['model']['angleDeg'] - 36.8699) < 1e-3 and s3['model']['angleInt'] == 37
              and abs(s3['model']['elbow'] - 50.8) < 1e-3 and abs(s3['model']['elbowInt'] - 50.9923) < 1e-3
              and abs(s3['model']['cut'] - 898.4) < 1e-6 and '898.4' in s3['resultText'] and '36.9°' in s3['resultText']
              and '약 37°' in s3['resultText'] and '51.0 mm' in s3['resultText'] and not s3['svgClipped'],
              f"angle={s3['model']['angleDeg']:.4f} elbow={s3['model']['elbow']:.4f} cut={s3['model']['cut']:.3f}")
        pg.click('#occCopy')
        pg.wait_for_timeout(280)
        clip = pg.evaluate("() => navigator.clipboard.readText()")
        s4 = pg.evaluate("() => window.__calcState()")
        check('라이브 📋 결과 복사 — 클립보드 = 한 줄 요약 · `✓ 복사됨` · `✓ 클립보드에 복사됨`',
              clip == '[100A · LR] 가로 800 · 세로 600 → 빗변 1000.0mm · 각도 36.9°(약 37°) · 엘보 50.8×2 · 절단 898.4mm'
              and '복사됨' in s4['copyBtnText'] and '클립보드에 복사됨' in s4['copyMsg'],
              f"clip={clip!r} btn={s4['copyBtnText']!r}")
        pg.fill('#occHAngle', '80')
        pg.fill('#occVAngle', '80')
        pg.wait_for_timeout(200)
        s5 = pg.evaluate("() => window.__calcState()")
        check('라이브 너무 짧은 거리(80×80) — 절단 −13.1 경고·빨간 결과·복사 비활성',
              (not s5['model']['valid']) and s5['resultHasWarn'] and s5['resultHasBad'] and s5['copyDisabled']
              and '거리가 너무 짧습니다' in s5['resultText'],
              s5['resultText'][:80])
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(250)
        check('라이브 ESC — 계산기 닫힘', not pg.evaluate("() => window.__app.offsetCalc.isOpen()"), '')
        pg.evaluate("() => { const a = window.__app; a.loadExample(); a.setMode('3d', true); }")
        pg.wait_for_timeout(900)
        ex = pg.evaluate("() => ({ pipes: window.__app.state.pipes.length, eq: window.__app.state.equipment.length })")
        check('라이브 예시 도면 회귀 — 정상 로드', ex['pipes'] >= 2 and ex['eq'] >= 2, str(ex))
        check('라이브 콘솔·페이지 에러 0', not errs, str(errs[:2]))
        c.close()

        # 데스크톱 1280 — 상단 바 ⚙ 옆 버튼
        c2 = b.new_context(viewport={'width': 1280, 'height': 900})
        c2.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        p2 = c2.new_page()
        errs2 = []
        p2.on('console', lambda m: errs2.append(m.text[:200]) if m.type == 'error' else None)
        p2.on('pageerror', lambda e: errs2.append('PERR ' + str(e)[:200]))
        p2.goto(URL, wait_until='networkidle')
        p2.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        p2.wait_for_timeout(600)
        d0 = p2.evaluate("""() => { const tb = document.querySelector('#topbar'); const ct = document.querySelector('#btnOffsetCalc');
          const dc = document.querySelector('#btnOffsetCalcDrawer'); const st = document.querySelector('#btnSettings').getBoundingClientRect();
          const r = ct.getBoundingClientRect();
          return { sw: tb.scrollWidth, cw: tb.clientWidth, text: ct.textContent.trim(), disp: getComputedStyle(ct).display,
            drawer: getComputedStyle(dc).display, right: Math.round(r.right), setLeft: Math.round(st.left), left: Math.round(r.left) }; }""")
        check('라이브 데스크톱 1280 — 상단 바 ⚙ 왼쪽 `🧮 오프셋 계산기` 버튼 · 넘침 0 · 서랍 버튼 숨김',
              d0['disp'] != 'none' and d0['drawer'] == 'none' and d0['sw'] <= d0['cw'] and '🧮 오프셋 계산기' in d0['text']
              and d0['left'] > 0 and d0['right'] <= d0['setLeft'], str(d0))
        p2.evaluate(SETUP)
        p2.wait_for_timeout(150)
        p2.click('#btnOffsetCalc')
        p2.wait_for_timeout(300)
        p2.fill('#occV45', '600')
        p2.wait_for_timeout(200)
        d1 = p2.evaluate("() => window.__calcState()")
        check('라이브 데스크톱 모달 — 가운데 520px 카드 · 45° 세로 600 → 721.5mm · 콘솔 0',
              d1['open'] and d1['card']['w'] == 520 and d1['card']['l'] > 0 and d1['card']['r'] < 1280
              and '721.5' in d1['resultText'] and not errs2, f"card={d1['card']} errs={errs2[:2]}")
        c2.close()

        c3 = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        p3 = c3.new_page()
        vj_resp = p3.goto(f'{BASE}/version.json', wait_until='networkidle')
        vj = json.loads(p3.inner_text('body'))
        check('라이브 version.json — 1.0.68 / 70 / v157',
              vj_resp.status == 200 and vj['versionName'] == '1.0.68' and vj['versionCode'] == 70 and vj['webVersion'] == 'v157',
              f"{vj['versionName']} / {vj['versionCode']} / {vj['webVersion']}")
        dl_resp = p3.goto(f'{BASE}/download.html', wait_until='networkidle')
        dl_txt = p3.inner_text('body')
        href = p3.evaluate("() => { const a = document.getElementById('apkBtn'); return a ? a.getAttribute('href') : ''; }")
        check('라이브 download.html — v1.0.68 · easypipe-v1.0.68.apk 링크 · 1.0.67 없음 · 스마일산업 0',
              dl_resp.status == 200 and 'v1.0.68' in dl_txt and '1.0.67' not in dl_txt
              and '스마일산업' not in dl_txt and href.endswith('easypipe-v1.0.68.apk'), str(href))
        for path, size in [(vj['apk'], vj['apkBytes']), (vj['aab'], vj['aabBytes']), ('downloads/easypipe.apk', vj['apkBytes'])]:
            rr = p3.request.get(f'{BASE}/{path}')
            body_len = len(rr.body())
            check(f'라이브 {path} HTTP 200 · {size:,}B', rr.status == 200 and body_len == size, f'{rr.status} {body_len:,}B')
        c3.close()
        b.close()

    n = sum(1 for r in results if r[1])
    print(f'\n=== {n}/{len(results)} PASS ===')
    for f in [r for r in results if not r[1]]:
        print(' -', f[0], '::', f[2])


if __name__ == '__main__':
    main()
