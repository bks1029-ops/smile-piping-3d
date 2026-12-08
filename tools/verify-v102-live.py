#!/usr/bin/env python3
"""v102 라이브 확인 — https://bks1029-ops.github.io/smile-piping-3d/ 에 실제로 올라간 것만 본다.

 ① index.html·js/* 가 ?v=102 로 200 · dwg.js 존재
 ② 라이브 화면에서 사용자 장면(열교환기 3,000×3,000 + 7본 + 밸브·PG·TG) 2D/P&ID 글자 겹침 0
 ③ download.html 이 v1.0.14 APK 를 가리키고 파일이 200 · version.json 값 일치
 ④ DWG API(https://129-203-161-246.nip.io) /health 가 HTTPS 로 200
"""
import json
import urllib.request
import ssl

from playwright.sync_api import sync_playwright

ROOT = '/workspace/projects/smile-piping-3d'
BASE = 'https://bks1029-ops.github.io/smile-piping-3d/'
API = 'https://129-203-161-246.nip.io'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': 'easypipe-verify/102', 'Cache-Control': 'no-cache'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


SCENE = """
() => {
  const a = window.__app;
  const store = a.__store;
  const hx = store.makeEquipment('hx', { x: 3.0, y: 0, z: 3.0, w: 3.0, d: 3.0, h: 0.75, name: '열교환기' });
  const mk = (bore, name, pts) => store.makePipe({ bore, name, points: pts });
  const y = 1.5;
  a.state.pipes = [
    mk('80A', 'PL-003 새 배관', [{ x: 1.5, y, z: 3.0 }, { x: 4.2, y, z: 3.0 }]),
    mk('80A', 'PL-003 새 배관', [{ x: 1.5, y, z: 3.2 }, { x: 4.2, y, z: 3.2 }]),
    mk('150A', 'PL-002 새 배관', [{ x: 1.5, y: y + 0.4, z: 3.4 }, { x: 4.2, y: y + 0.4, z: 3.4 }]),
    mk('50A', 'PL-006 새 배관', [{ x: 3.0, y: 1.5, z: 2.6 }, { x: 3.0, y: 3.2, z: 2.6 }]),
    mk('50A', 'PL-006 새 배관', [{ x: 3.05, y: 1.5, z: 2.65 }, { x: 3.05, y: 2.8, z: 2.65 }]),
    mk('80A', 'PL-004 새 배관', [{ x: 1.2, y: 1.9, z: 1.6 }, { x: 4.6, y: 1.9, z: 1.6 }]),
    mk('100A', '냉각수 공급', [{ x: 1.2, y: 2.3, z: 1.2 }, { x: 4.6, y: 2.3, z: 1.2 }]),
  ];
  a.state.equipment = [hx,
    store.makeEquipment('ball', { bore: '80A', x: 2.0, y, z: 3.0 }),
    store.makeEquipment('valve', { bore: '80A', x: 3.6, y, z: 3.0 }),
    store.makeEquipment('gauge', { bore: '80A', x: 2.6, y, z: 3.0 }),
    store.makeEquipment('gauge', { bore: '80A', x: 2.6, y, z: 3.2 }),
    store.makeEquipment('thermometer', { bore: '150A', x: 4.0, y: y + 0.4, z: 3.4 }),
  ];
  a.state.name = '열교환기 배관 평면도';
  a.rebuild();
  return a.state.pipes.length;
}
"""

OVERLAP = """
(mode) => {
  const a = window.__app;
  a.setMode(mode, true);
  const t = a.twoD;
  t._boxLog = []; t.draw();
  const boxes = t._boxLog.slice(); t._boxLog = null;
  const V = (b) => ({ b, u: [Math.cos(b.ang), Math.sin(b.ang)], v: [-Math.sin(b.ang), Math.cos(b.ang)] });
  const hit = (A, B) => {
    const dx = B.b.cx - A.b.cx, dy = B.b.cy - A.b.cy;
    for (const [nx, ny] of [A.u, A.v, B.u, B.v]) {
      const ra = Math.abs(A.b.w / 2 * (A.u[0] * nx + A.u[1] * ny)) + Math.abs(A.b.h / 2 * (A.v[0] * nx + A.v[1] * ny));
      const rb = Math.abs(B.b.w / 2 * (B.u[0] * nx + B.u[1] * ny)) + Math.abs(B.b.h / 2 * (B.v[0] * nx + B.v[1] * ny));
      if (Math.abs(dx * nx + dy * ny) >= ra + rb - 1) return false;
    }
    return true;
  };
  const O = boxes.map(V);
  let n = 0;
  for (let i = 0; i < O.length; i += 1) for (let j = i + 1; j < O.length; j += 1) if (hit(O[i], O[j])) n += 1;
  return { n, texts: boxes.map((b) => b.s), count: boxes.length };
}
"""


def main():
    # ① 파일
    st, html = get(f'{BASE}index.html')
    check('라이브 index.html 200 · ?v=102', st == 200 and 'js/main.js?v=102' in html.decode('utf-8', 'replace'), f'{st} · {len(html)}B')
    for f, must in [('js/twod.js', 'textObb'), ('js/dxf.js', 'pipeDisplayName'), ('js/dxf.js', 'LANE_PITCH'),
                    ('js/dwg.js', '129-203-161-246.nip.io'), ('js/main.js', 'dwgExport')]:
        st2, body = get(f'{BASE}{f}?v=102')
        ok = st2 == 200 and must in body.decode('utf-8', 'replace')
        check(f'라이브 {f} 200 · {must}', ok, f'{st2} · {len(body)}B')

    # ③ 다운로드 페이지·버전
    st3, dl = get(f'{BASE}download.html')
    dlt = dl.decode('utf-8', 'replace')
    check('download.html v1.0.14', st3 == 200 and 'easypipe-v1.0.14.apk' in dlt and '최신 v1.0.14' in dlt and '스마일산업' not in dlt,
          f'{st3} · {len(dl)}B')
    st4, apk = get(f'{BASE}downloads/easypipe-v1.0.14.apk', timeout=90)
    check('APK 200 · 5,707,927B', st4 == 200 and len(apk) == 5707975, f'{st4} · {len(apk)}B')
    st5, vj = get(f'{BASE}version.json')
    v = json.loads(vj)
    check('version.json 1.0.14 / 15 / v102', v['versionName'] == '1.0.14' and v['versionCode'] == 15 and v['webVersion'] == 'v102',
          json.dumps({k: v[k] for k in ('versionName', 'versionCode', 'webVersion')}, ensure_ascii=False))

    # ④ 변환 API
    try:
        ctx = ssl.create_default_context()
        req = urllib.request.Request(f'{API}/health', headers={'User-Agent': 'easypipe-verify/102'})
        with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
            h = json.loads(r.read())
        check('DWG API HTTPS /health', r.status == 200, json.dumps(h, ensure_ascii=False))
        check('DWG 변환기 준비(dwg2dxf·dxf2dwg)', bool(h.get('dwg2dxf')) and bool(h.get('dxf2dwg')), json.dumps(h, ensure_ascii=False))
    except Exception as e:
        check('DWG API HTTPS /health', False, str(e)[:120])

    # ② 라이브 화면
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto(f'{BASE}index.html?v=102', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
            localStorage.setItem('smilePiping3D.mode', 'plan');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(900)
        page.evaluate("""async () => { const a = window.__app;
          a.__store = await import('./js/store.js?v=102');
          try { a.closeModal(); } catch (e) {}
          try { a.setTutorial(false); } catch (e) {}
          try { a.setViewbar(false); } catch (e) {}
        }""")
        n = page.evaluate(SCENE)
        check('라이브 시나리오 구성', n == 7, f'배관 {n}본')
        page.evaluate("() => { window.__app.setMode('plan', true); window.__app.twoD.fit(); }")
        page.wait_for_timeout(500)
        plan = page.evaluate(OVERLAP, 'plan')
        check('라이브 2D 글자 겹침 0', plan['n'] == 0, f"글자 {plan['count']}개 · 겹침 {plan['n']}쌍")
        check('라이브 2D — 새 배관 이름 없음', not [t for t in plan['texts'] if '새 배관' in t],
              str([t for t in plan['texts'] if '새 배관' in t][:3]))
        page.screenshot(path=f'{ROOT}/preview-v102-live-2d.png')
        pid = page.evaluate(OVERLAP, 'pid')
        check('라이브 P&ID 글자 겹침 0', pid['n'] == 0, f"글자 {pid['count']}개 · 겹침 {pid['n']}쌍")
        page.screenshot(path=f'{ROOT}/preview-v102-live-pid.png')
        over = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check('라이브 390px 가로 넘침 0', over <= 0, f'{over}px')
        check('라이브 콘솔 오류 0', not errs, str(errs[:3]))
        b.close()

    ok = sum(1 for r in results if r[1])
    print(f'\n{ok}/{len(results)} PASS')
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
