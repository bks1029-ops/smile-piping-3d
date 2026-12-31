#!/usr/bin/env python3
"""이지배관 v158 라이브(GitHub Pages) 확인 — #appVer v158 · ?v=158 · dxf/twod v158 표식 ·
라이브 예시 도면 2D·P&ID: 치수 글자 px(fit 10.5 · ×4 13.0) · `깊이 L=` 주석 · 대각 이등분 틱 · 측면 태그/S·D ·
A4 인쇄 물리 2.4mm · version.json 1.0.69/71/v158 · download.html v1.0.69 · APK/AAB 200 · 콘솔 0.
"""
import importlib.util
import json
import os

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d'
URL = f'{BASE}/index.html?v=158'
HERE = os.path.dirname(os.path.abspath(__file__))
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


spec = importlib.util.spec_from_file_location('verify_v158', os.path.join(HERE, 'verify-v158.py'))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
SETUP = mod.SETUP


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
        check('라이브 index.html?v=158 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v158 (웹 v158 · 앱 v1.0.69)',
              ver and ver['t'] == 'v158' and '웹 v158' in ver['title'] and '1.0.69' in ver['title'], str(ver))
        src = pg.evaluate("""async () => {
            const m = await (await fetch('./js/main.js?v=158')).text();
            const i = await (await fetch('./index.html?v=158')).text();
            const dx = await (await fetch('./js/dxf.js?v=158')).text();
            const tw = await (await fetch('./js/twod.js?v=158')).text();
            return { m158: (m.match(/\\?v=158/g) || []).length, old: (m.match(/\\?v=157/g) || []).length,
              main: m.includes('./dxf.js?v=158') && m.includes('./twod.js?v=158') && m.includes('./offset-calc.js?v=158'),
              dxf: dx.includes('DEPTH_BLOCK_RATIO') && dx.includes('isoExtensionCands') && dx.includes('depthLeaderNote')
                && dx.includes('nozzleSDMarks') && dx.includes('pidPumpRadius') && dx.includes('isoBisectorTick') && !dx.includes('스마일산업'),
              twod: tw.includes('screenDimPx') && tw.includes('printBoxMm') && tw.includes('mmPerPx') && tw.includes('fitScaleOf'),
              index: i.includes('>v158<') && i.includes('웹 v158 · 앱 v1.0.69') && (i.match(/\\?v=158/g) || []).length === 2 && !i.includes('?v=157') };
        }""")
        check('라이브 스크립트 v158 — main.js ?v=158 12곳+(구버전 0) · dxf/twod v158 표식 · index 버전',
              src['m158'] >= 12 and src['old'] == 0 and src['main'] and src['dxf'] and src['twod'] and src['index'], str(src))

        pg.evaluate(SETUP)
        pg.evaluate("async () => { window.__store = await import(performance.getEntriesByType('resource').map((e) => e.name).find((n) => n.includes('/js/store.js')) || './js/store.js?v=158'); }")
        pg.evaluate("() => { window.__app.loadExample(); }")
        pg.wait_for_timeout(900)
        pg.evaluate(SETUP)

        # ① 치수 글자 px — 화면
        pg.evaluate("() => window.__view('plan', 'front')")
        pg.wait_for_timeout(200)
        m = pg.evaluate("() => window.__measure([1, 4])")
        f = [round(t['px'], 2) for t in m['1'] if (t['s'].replace(',', '').isdigit() or t['s'].startswith('깊이'))]
        x4 = [round(t['px'], 2) for t in m['4'] if (t['s'].replace(',', '').isdigit() or t['s'].startswith('깊이'))]
        check('라이브 2D 정면 — fit 치수 10.5px · ×4 13.0px 상한 고정', f and x4 and all(abs(p - 10.5) < 0.05 for p in f) and all(abs(p - 13.0) < 0.05 for p in x4),
              f'fit={sorted(set(f))} x4={sorted(set(x4))}')

        # ② 깊이 배관 치수 차단
        sf = pg.evaluate("() => window.__sheet()")
        ft = [p['s'] for p in sf['prims'] if p['k'] == 't']
        check('라이브 2D 정면 — `깊이 L=500` 주석 · 단독 `500` 선형 치수 없음', '깊이 L=500' in ft and '500' not in ft, str(ft))
        pg.evaluate("() => window.__view('plan', 'side')")
        pg.wait_for_timeout(200)
        ss = pg.evaluate("() => window.__sheet()")
        st = [p['s'] for p in ss['prims'] if p['k'] == 't']
        check('라이브 2D 측면 — `깊이 L=1,000` 주석 · 500 정상 치수 · PUMP-101 · S · D',
              '깊이 L=1,000' in st and '1,000' not in st and '500' in st and 'PUMP-101' in st and 'S' in st and 'D' in st, str(st))
        pg.evaluate("() => window.__view('pid', 'side')")
        pg.wait_for_timeout(200)
        ps = pg.evaluate("() => window.__sheet()")
        pt = [p['s'] for p in ps['prims'] if p['k'] == 't']
        check('라이브 P&ID 측면 — `깊이 L=1,000` · PUMP-101 · S · D', '깊이 L=1,000' in pt and 'PUMP-101' in pt and 'S' in pt and 'D' in pt, str(pt))
        pm = [p['i'] for p in ps['prims'] if p['k'] == 'f' and p['layer'] == 'MASK']
        pc2 = [p['i'] for p in ps['prims'] if p['k'] == 'c' and p['layer'] == 'EQUIP' and p['r'] and p['r'] >= 0.15]
        check('라이브 P&ID 측면 — 펌프 원호 다시 긋기가 MASK 뒤', bool(pc2) and (not pm or max(pc2) > max(pm)), '')

        # ③ 대각 보조선·틱
        pg.evaluate("() => window.__view('pid', 'iso-r')")
        pg.wait_for_timeout(200)
        si = pg.evaluate("() => window.__sheet()")
        prims = si['prims']
        tp = [p for p in prims if p['k'] == 't' and p['s'] == '1,000']
        ok = False
        detail = ''
        if tp:
            fam = [p for p in prims if p['dimId'] == tp[0]['dimId']]
            exts = [p for p in fam if p['k'] == 'l' and p['thin']]
            ticks = [p for p in fam if p['k'] == 'l' and p['thick'] >= 1]
            arrows = [p for p in fam if p['k'] == 'f']
            if exts and ticks and not arrows:
                d = [exts[0]['b'][0] - exts[0]['a'][0], exts[0]['b'][1] - exts[0]['a'][1]]
                import math
                ang = abs(math.degrees(math.atan2(abs(d[1]), abs(d[0]))))  # 수직(Y투영) 기대 = 90°
                ok = abs(ang - 90) < 1.5 and len(ticks) == 2
                detail = f'ext angle={ang:.1f}° ticks={len(ticks)} arrows={len(arrows)}'
        check('라이브 P&ID 우대각 — 1,000 보조선 수직(Y축 투영) · 이등분 틱 2 · 화살촉 0', ok, detail)

        # ④ A4 인쇄 물리 mm
        pg.evaluate("() => window.__view('plan', 'front')")
        pg.wait_for_timeout(200)
        r = pg.evaluate("() => window.__printMeasure('landscape', 1)")
        dims = r['dims']
        check('라이브 A4 가로 1컷 — 치수 글자 2.4mm', dims and all(abs(d['mm'] - 2.4) < 0.02 for d in dims),
              str([(d['s'], round(d['mm'], 2)) for d in dims][:4]))

        check('라이브 콘솔·페이지 에러 0', not errs, str(errs[:2]))
        c.close()

        # version.json · download.html · 자산
        c3 = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        p3 = c3.new_page()
        vj_resp = p3.goto(f'{BASE}/version.json', wait_until='networkidle')
        vj = json.loads(p3.inner_text('body'))
        check('라이브 version.json — 1.0.69 / 71 / v158',
              vj_resp.status == 200 and vj['versionName'] == '1.0.69' and vj['versionCode'] == 71 and vj['webVersion'] == 'v158',
              f"{vj['versionName']} / {vj['versionCode']} / {vj['webVersion']}")
        dl_resp = p3.goto(f'{BASE}/download.html', wait_until='networkidle')
        dl_txt = p3.inner_text('body')
        href = p3.evaluate("() => { const a = document.getElementById('apkBtn'); return a ? a.getAttribute('href') : ''; }")
        check('라이브 download.html — v1.0.69 · easypipe-v1.0.69.apk 링크 · 1.0.68 없음 · 스마일산업 0',
              dl_resp.status == 200 and 'v1.0.69' in dl_txt and '1.0.68' not in dl_txt
              and '스마일산업' not in dl_txt and href.endswith('easypipe-v1.0.69.apk'), str(href))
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
