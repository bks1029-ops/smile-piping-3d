#!/usr/bin/env python3
"""이지배관 v156 라이브(GitHub Pages) 확인 — #appVer v156 · ?v=156 · v156 표식(pinchPivotTarget·multiTouchTapBlocked) ·
먼 배관에서 탭 없이 두 손가락 핀치 → 중심 밸브로 · 확대 · 핀치 뒤 300ms 탭 차단 · version.json·download.html·APK/AAB 200 · 콘솔 0."""
import importlib.util
import json
import os

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d'
URL = f'{BASE}/index.html?v=156'
HERE = os.path.dirname(os.path.abspath(__file__))
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


spec = importlib.util.spec_from_file_location('verify_v156', os.path.join(HERE, 'verify-v156.py'))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
SETUP = mod.SETUP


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
        check('라이브 index.html?v=156 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v156 (웹 v156 · 앱 v1.0.67)',
              ver and ver['t'] == 'v156' and 'v156' in ver['title'] and '1.0.67' in ver['title'], str(ver))
        src = pg.evaluate("""async () => {
            const m = await (await fetch('./js/main.js?v=156')).text();
            const i = await (await fetch('./index.html?v=156')).text();
            return { m156: (m.match(/\\?v=156/g) || []).length,
              old: (m.match(/\\?v=155/g) || []).length,
              main: m.includes('pinchPivotTarget(') && m.includes('multiTouchTapBlocked()') && m.includes('pinchPivotAnim')
                && m.includes('pinchGuardActive()') && m.includes('MULTI_TAP_GUARD_MS')
                && m.includes('this.pinchPivotTarget(m.x, m.y)') && m.includes("src === 'pinch'"),
              v155: m.includes('xzBlocked') && m.includes('res.avoidOf'),
              index: i.includes('>v156<') && i.includes('웹 v156 · 앱 v1.0.67') && i.includes('?v=156') && !i.includes('?v=155') };
        }""")
        check('라이브 스크립트 v156 — main.js ?v=156 12곳↑(구버전 0) · pinchPivotTarget·multiTouchTapBlocked·pinchGuardActive · index',
              src['m156'] >= 12 and src['old'] == 0 and src['main'] and src['index'] and src['v155'], str(src))

        pg.evaluate(SETUP)
        pg.wait_for_timeout(150)
        cdp = c.new_cdp_session(pg)

        def touch(kind, pts):
            cdp.send('Input.dispatchTouchEvent', {
                'type': kind,
                'touchPoints': [{'x': round(x, 1), 'y': round(y, 1), 'id': i, 'radiusX': 8, 'radiusY': 8, 'force': 1} for i, (x, y) in enumerate(pts)],
            })

        # ① 먼 배관에서 탭 없이 두 손가락 핀치
        pg.evaluate("() => window.__sceneFar()")
        pg.wait_for_timeout(300)
        st0 = pg.evaluate("() => window.__st()")
        scr = pg.evaluate("() => window.__valveScreen()")
        mx, my = scr['x'], scr['y']
        half = 24
        touch('touchStart', [(mx - half, my)])
        pg.wait_for_timeout(20)
        touch('touchStart', [(mx - half, my), (mx + half, my)])
        pg.wait_for_timeout(40)
        stA = pg.evaluate("() => window.__st()")
        for _ in range(12):
            stB = pg.evaluate("() => window.__st()")
            if not stB['anim']:
                break
            pg.wait_for_timeout(150)
        ang = pg.evaluate("([a, b]) => window.__angleBetween(a, b)", [st0['cam']['q'], stB['cam']['q']])
        check('라이브 핀치 시작 — 중심이 밸브 표면으로(0.3m 안) · 카메라 위치 불변 · 시선 회전 20° 미만',
              bool(stA['pivot']) and stB['targetValve'] < 0.3 and stB['cam']['d'] > 15 and 0.3 < ang < 20
              and max(abs(stB['cam']['p'][i] - st0['cam']['p'][i]) for i in range(3)) < 1e-6,
              f"pivot={stA['pivot']} targetValve={stB['targetValve']} angle={ang}°")
        for i in range(18):
            half += 6
            touch('touchMove', [(mx - half, my), (mx + half, my)])
            pg.wait_for_timeout(18)
        touch('touchEnd', [(mx + half, my)])
        pg.wait_for_timeout(20)
        touch('touchEnd', [])
        for _ in range(10):
            stC = pg.evaluate("() => window.__st()")
            if stC['ptr'] == 0:
                break
            pg.wait_for_timeout(100)
        check('라이브 핀치 18걸음 — 카메라→밸브 19.1m → 3m 안으로(막힘 없음) · `새 시작점으로` 오탭 0 · 커서 그대로',
              stC['distValve'] < 3.0 and '새 시작점으로' not in stC['toast'] and stC['cursor'] == st0['cursor'],
              f"distValve={stC['distValve']} d={stC['cam']['d']} toast={stC['toast'][:40]!r}")

        # ② 핀치 직후 300ms 탭 차단 (합성 시분기)
        pg.evaluate("() => window.__sceneFar()")
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__setCursor(2.4, 0.4, -3.1)")
        g = pg.evaluate("() => window.__guardSeq()")
        check('라이브 핀치 직후 — 한 손가락 탭 무시(커서 그대로) · 340ms 뒤 정상 탭',
              g['midBlocked'] and g['afterAllBlocked'] and g['cursorImmediate'] and '새 시작점으로' not in g['toastImmediate']
              and (not g['blockedAfter340']) and g['cursorAfter'] and '새 시작점으로 커서를 옮겼습니다' in g['toastAfter'],
              f"immediate={g['toastImmediate'][:40]!r} after={g['toastAfter'][:50]!r}")

        # ③ 예시 도면 회귀 + 콘솔 0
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
        check('라이브 version.json — 1.0.67 / 69 / v156',
              vj_resp.status == 200 and vj['versionName'] == '1.0.67' and vj['versionCode'] == 69 and vj['webVersion'] == 'v156',
              f"{vj['versionName']} / {vj['versionCode']} / {vj['webVersion']}")
        dl_resp = p2.goto(f'{BASE}/download.html', wait_until='networkidle')
        dl_txt = p2.inner_text('body')
        href = p2.evaluate("() => { const a = document.getElementById('apkBtn'); return a ? a.getAttribute('href') : ''; }")
        check('라이브 download.html — v1.0.67 · easypipe-v1.0.67.apk 링크 · 1.0.66 없음',
              dl_resp.status == 200 and 'v1.0.67' in dl_txt and '1.0.66' not in dl_txt
              and href.endswith('easypipe-v1.0.67.apk'), str(href))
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
