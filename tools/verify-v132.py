#!/usr/bin/env python3
"""이지배관 v132(v1.0.43) 검증 — 2D·P&ID·DXF 패치(뮤즈 작성) 적용 확인.

로컬 정적 서버를 띄워 실제 앱을 열고 **🎓 예시 도면 불러오기** 버튼으로 도면을 만든 뒤
2D 5보기 · P&ID 5보기 · 인쇄(흰 배경) 미리보기 · DXF 내보내기를 실제 화면/파일로 확인한다.

  · 파일: ?v=132 캐시 버스터, version.json v1.0.43 / v132 / versionCode 45, APK·AAB
  · 2D·P&ID 5보기(평면·정면·측면·좌대각·우대각) 스크린샷 preview-v132-*.png
    - 도면 하단이 #twoBar 에 가리지 않는지(usable 영역 안에 들어오는지)
    - 중심선 lt:'center' 일점쇄선(dash 0.30/0.06/0.06/0.06)
    - 대각 보기 깊이 링 숨은선 lt:'hidden'(dash 0.08/0.05)
    - 깊이 방향 부속이 정면·측면에서 단면 원+십자로 (보우타이 삼각형 0)
    - 치수 숫자 rot=0 수평 · 500mm(짧은 구간) 치수 표시 · 500 글자가 배관과 떨어진 거리
  · 인쇄(흰 배경) 미리보기: 2D 흰 배경 캡처에 격자 색 0 · 흰 종이 · 표제란 흰 배경
  · DXF: LTYPE CENTER/HIDDEN, 레이어 선굵기(370), CENTER/HIDDEN 엔티티, SOLID 화살촉,
    TEXT 회전 부호 반전(-rot)
  · 콘솔 에러·페이지 에러 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v132.py
"""
import base64
import functools
import hashlib
import http.server
import json
import os
import re
import socketserver
import threading

from PIL import Image
from playwright.sync_api import sync_playwright

PORT = 8932
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.43'
CODE = 45
WEB = 'v132'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


INSPECT = r"""
() => {
  const a = window.__app, two = a.twoD;
  const sheet = two.buildSheet();
  const pr = sheet.prims || [];
  const b = sheet.bounds;
  const V = two.usable();
  const cv = document.getElementById('canvas2d');
  const cr = cv.getBoundingClientRect();
  const tl = two.toScreen(b.min[0], b.min[1]);
  const br = two.toScreen(b.max[0], b.max[1]);
  const sTop = cr.top + Math.min(tl[1], br[1]);
  const sBot = cr.top + Math.max(tl[1], br[1]);
  const sL = cr.left + Math.min(tl[0], br[0]);
  const sR = cr.left + Math.max(tl[0], br[0]);
  const bar = document.getElementById('twoBar');
  const barRect = (bar && !bar.hidden && getComputedStyle(bar).display !== 'none') ? bar.getBoundingClientRect() : null;
  const barVis = !!barRect && barRect.height > 0;
  // 캔버스에 실제로 그림이 있는지 — 배경(어두움)보다 밝은 픽셀 비율
  const ctx = cv.getContext('2d');
  const W = cv.width, H = cv.height;
  const img = ctx.getImageData(0, 0, W, H).data;
  let lit = 0, tot = 0;
  for (let y = 0; y < H; y += 8) for (let x = 0; x < W; x += 8) {
    const i = (y * W + x) * 4;
    tot += 1;
    const lum = img[i] * 0.299 + img[i + 1] * 0.587 + img[i + 2] * 0.114;
    if (lum > 70) lit += 1;
  }
  const dimT = pr.filter((p) => p.k === 't' && p.layer === 'DIM');
  const pipeSegs = [];
  pr.filter((p) => p.layer === 'PIPE' && (p.k === 'l' || p.k === 'p')).forEach((p) => {
    const pts = p.k === 'l' ? [p.a, p.b] : (p.pts || []);
    for (let i = 1; i < pts.length; i += 1) pipeSegs.push([pts[i - 1], pts[i]]);
  });
  const segDist = (pt, q0, q1) => {
    const dx = q1[0] - q0[0], dy = q1[1] - q0[1];
    const L2 = dx * dx + dy * dy;
    let t = L2 ? ((pt[0] - q0[0]) * dx + (pt[1] - q0[1]) * dy) / L2 : 0;
    t = Math.max(0, Math.min(1, t));
    return Math.hypot(pt[0] - (q0[0] + dx * t), pt[1] - (q0[1] + dy * t));
  };
  const t500 = dimT.find((t) => t.s === '500');
  let d500 = null;
  if (t500) {
    let best = 1e9;
    pipeSegs.forEach(([q0, q1]) => { best = Math.min(best, segDist(t500.p, q0, q1)); });
    d500 = +best.toFixed(3);
  }
  return {
    mode: a.mode, view: two.view, n: pr.length,
    canvas: { w: Math.round(cr.width), h: Math.round(cr.height), dpr: +(cv.width / Math.max(1, cr.width)).toFixed(2) },
    litRatio: +(lit / Math.max(1, tot)).toFixed(4),
    bounds: { l: Math.round(sL), r: Math.round(sR), t: Math.round(sTop), b: Math.round(sBot) },
    canvasRect: { l: Math.round(cr.left), r: Math.round(cr.right), t: Math.round(cr.top), b: Math.round(cr.bottom) },
    usable: { x0: Math.round(V.x0), y0: Math.round(V.y0), w: Math.round(V.w), h: Math.round(V.h) },
    bar: { vis: barVis, top: barVis ? Math.round(barRect.top) : null, h: barVis ? Math.round(barRect.height) : 0 },
    dims: dimT.map((t) => t.s),
    dimRot: [...new Set(dimT.map((t) => t.rot || 0))],
    center: pr.filter((p) => p.lt === 'center').length,
    hidden: pr.filter((p) => p.lt === 'hidden').length,
    hiddenLayers: [...new Set(pr.filter((p) => p.lt === 'hidden').map((p) => p.layer))],
    dashCenter: [...new Set(pr.filter((p) => p.lt === 'center').map((p) => JSON.stringify(p.dash)))],
    dashHidden: [...new Set(pr.filter((p) => p.lt === 'hidden').map((p) => JSON.stringify(p.dash)))],
    fitCircles: pr.filter((p) => p.k === 'c' && p.layer === 'FITTING').length,
    fitTris: pr.filter((p) => p.k === 'p' && p.closed && p.pts && p.pts.length === 3 && p.layer === 'FITTING').length,
    fitCircleInfo: pr.filter((p) => p.k === 'c' && p.layer === 'FITTING').map((p) => ({ r: +p.r.toFixed(3), thick: p.thick || null })),
    d500,
  };
}
"""


def dxf_pairs(txt):
    lines = txt.replace('\r', '').split('\n')
    out = []
    for i in range(0, len(lines) - 1, 2):
        out.append((lines[i].strip(), lines[i + 1].strip()))
    return out


def dxf_table_entries(pairs, table_name):
    """TABLES 안의 특정 TABLE(예: LAYER) 항목들을 dict 리스트로."""
    in_tables = False
    cur_table = None
    entries = []
    cur = None
    expect_table = None
    for code, val in pairs:
        if code == '0' and val == 'SECTION':
            continue
        if code == '2' and val == 'TABLES':
            in_tables = True
            continue
        if in_tables and code == '0' and val == 'TABLE':
            cur_table = None
            expect_table = True
            continue
        if expect_table and code == '2':
            cur_table = val
            expect_table = False
            continue
        if in_tables and code == '0' and val == 'ENDTAB':
            cur_table = None
            cur = None
            continue
        if in_tables and code == '0' and val == 'ENDSEC':
            break
        if cur_table == table_name:
            if code == '0':
                cur = {code: val}
                entries.append(cur)
            elif cur is not None:
                cur.setdefault(code, val)
    return entries


def dxf_entities(pairs):
    ents = []
    in_ent = False
    cur = None
    for i, (code, val) in enumerate(pairs):
        if code == '2' and val == 'ENTITIES':
            in_ent = True
            continue
        if not in_ent:
            continue
        if code == '0' and val == 'ENDSEC':
            break
        if code == '0':
            cur = {'type': val, 'g': []}
            ents.append(cur)
        elif cur is not None:
            cur['g'].append((code, val))
    return ents


def ent_get(e, code):
    for c, v in e['g']:
        if c == code:
            return v
    return None


def run():
    # ──────────────────────────────────────────────────────────────
    print('\n⓪ 파일 — 버전 · 캐시 버스터 · APK/AAB')
    # ──
    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html css ?v=132', 'css/style.css?v=132' in idx)
    check('index.html main.js ?v=132', './js/main.js?v=132' in idx)
    check('index.html ?v=131 없음', '?v=131' not in idx)
    js_files = [f for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js')]
    stale = []
    for f in js_files:
        s = open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()
        if '?v=131' in s:
            stale.append(f)
    check('js/*.js ?v=131 없음', not stale, f'남은 파일: {stale}' if stale else f'{len(js_files)}개 파일')
    withv = []
    for f in ['main.js', 'twod.js', 'dxf.js', 'builders.js', 'cmd.js', 'fusion.js']:
        s = open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()
        withv.append(('?v=132' in s) if f != 'dxf.js' or True else False)
    check('js 모듈 import ?v=132', all(withv))

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json v1.0.43 / v132 / 45',
          vj.get('versionName') == VER and vj.get('webVersion') == WEB and vj.get('versionCode') == CODE,
          f"{vj.get('versionName')} / {vj.get('webVersion')} / {vj.get('versionCode')}")
    apk_path = os.path.join(ROOT, vj.get('apk', ''))
    aab_path = os.path.join(ROOT, vj.get('aab', ''))
    check('APK 파일 존재 + 크기 일치', os.path.exists(apk_path) and os.path.getsize(apk_path) == vj.get('apkBytes'),
          f"{vj.get('apk')} · {os.path.getsize(apk_path) if os.path.exists(apk_path) else 0} bytes")
    md5 = hashlib.md5(open(apk_path, 'rb').read()).hexdigest() if os.path.exists(apk_path) else ''
    check('APK md5 일치', md5 == vj.get('apkMd5'), md5)
    check('AAB 파일 존재 + 크기 일치', os.path.exists(aab_path) and os.path.getsize(aab_path) == vj.get('aabBytes'),
          f"{vj.get('aab')} · {os.path.getsize(aab_path) if os.path.exists(aab_path) else 0} bytes")
    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.43 링크', f'easypipe-v{VER}.apk' in dl and f'v{VER}' in dl and '1.0.42' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle versionCode 45 / versionName 1.0.43',
          'versionCode = 45' in gr and 'versionName = "1.0.43"' in gr)
    log = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v132 항목', '| **132** | **1.0.43**' in log)

    # ──────────────────────────────────────────────────────────────
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'
    shots = {}

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 1100, 'height': 820}, device_scale_factor=2, accept_downloads=True)
        page = ctx.new_page()
        errs, perrs = [], []
        page.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        page.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        page.goto(f'{base}/index.html?v=132', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(700)

        print('\n① 🎓 예시 도면 불러오기 — 실제 버튼 클릭')
        page.locator('#tabs [data-tab="file"]').click()
        page.wait_for_timeout(200)
        page.locator('#btnExample').click()
        page.wait_for_timeout(1800)
        st = page.evaluate("""() => { const a = window.__app; return {
          name: a.state.name, pipes: a.state.pipes.length, eq: a.state.equipment.length,
          eqTypes: a.state.equipment.map((e) => e.type),
          toast: (document.querySelector('.toast') || {}).textContent || '' }; }""")
        check('예시 도면 불러오기 — 배관 2 · 장비 5',
              st['pipes'] == 2 and st['eq'] == 5 and '예시' in st['name'],
              f"{st['name']} · 배관 {st['pipes']} · 장비 {st['eq']} · {st['eqTypes']}")
        check('예시 안내 토스트', '튜토리얼 예시 도면' in st['toast'])

        # 2D 5보기 ─────────────────────────────────────────────────
        print('\n② 2D 5보기 — 버튼 클릭으로 전환·스크린샷')
        page.locator('#modeBar [data-mode="plan"]').click()
        page.wait_for_timeout(900)
        views = [('top', '평면'), ('front', '정면'), ('side', '측면'), ('iso-l', '좌대각'), ('iso-r', '우대각')]
        plan = {}
        for v, label in views:
            page.locator(f'#twoViews [data-view="{v}"]').click()
            page.wait_for_timeout(700)
            info = page.evaluate(INSPECT)
            plan[v] = info
            path = os.path.join(ROOT, f'preview-v132-2d-{v}.png')
            page.screenshot(path=path)
            shots[f'2d-{v}'] = path
            check(f'2D {label} 모드/보기', info['mode'] == 'plan' and info['view'] == v,
                  f"mode={info['mode']} view={info['view']} prims={info['n']}")
            check(f'2D {label} 캔버스에 그림 있음', info['litRatio'] > 0.002,
                  f"lit={info['litRatio']:.3f} ({info['canvas']['w']}×{info['canvas']['h']})")
            # 도면이 usable 영역 안 + #twoBar 에 가리지 않음
            u = info['usable']
            cl = info['canvasRect']['l'] + u['x0']
            ct = info['canvasRect']['t'] + u['y0']
            cb = ct + u['h']
            cr_ = cl + u['w']
            inside = (info['bounds']['l'] >= cl - 2 and info['bounds']['t'] >= ct - 2
                      and info['bounds']['r'] <= cr_ + 2 and info['bounds']['b'] <= cb + 2)
            check(f'2D {label} 도면이 usable 안', inside,
                  f"bounds={info['bounds']} usable=({cl},{ct})~({cr_},{cb})")
            if info['bar']['vis']:
                check(f'2D {label} #twoBar 안 가림', info['bounds']['b'] <= info['bar']['top'],
                      f"도면 아래 {info['bounds']['b']} ≤ 바 위 {info['bar']['top']}")
            check(f'2D {label} 중심선 일점쇄선', info['center'] > 0 and info['dashCenter'] == ['[0.3,0.06,0.06,0.06]'],
                  f"center={info['center']} dash={info['dashCenter']}")
            check(f'2D {label} 치수 숫자 수평(rot=0)', bool(info['dims']) and info['dimRot'] == [0],
                  f"dims={info['dims']} rot={info['dimRot']}")
            if v in ('iso-l', 'iso-r'):
                check(f'2D {label} 깊이 링 숨은선', info['hidden'] > 0 and info['dashHidden'] == ['[0.08,0.05]']
                      and 'EQUIP' in info['hiddenLayers'],
                      f"hidden={info['hidden']} layers={info['hiddenLayers']} dash={info['dashHidden']}")
        check('2D 평면 — 500mm 치수 표시', '500' in plan['top']['dims'] and '1,000' in plan['top']['dims'],
              str(plan['top']['dims']))
        check('2D 정면 — 500(깊이)은 빠지고 1,000', '1,000' in plan['front']['dims'] and '500' not in plan['front']['dims'],
              str(plan['front']['dims']))
        check('2D 측면 — 500mm 치수 표시', '500' in plan['side']['dims'], str(plan['side']['dims']))
        check('2D 측면 — 깊이 방향 부속 단면 원(보우타이 0)',
              plan['side']['fitCircles'] >= 4 and plan['side']['fitTris'] == 0,
              f"원 {plan['side']['fitCircles']} · 삼각형 {plan['side']['fitTris']}")
        check('2D 평면 — 보우타이 삼각형은 그대로',
              plan['top']['fitTris'] >= 4, f"삼각형 {plan['top']['fitTris']}")
        d500p = plan['top']['d500']
        check('2D 평면 — 500 숫자가 배관 밖에 놓임', d500p is not None and d500p >= 0.2,
              f'배관 중심선까지 {d500p}m')
        check('2D 대각 — 500 치수 표시', '500' in plan['iso-r']['dims'] and '1,000' in plan['iso-r']['dims'],
              str(plan['iso-r']['dims']))

        # P&ID 5보기 ───────────────────────────────────────────────
        print('\n③ P&ID 5보기 — 버튼 클릭으로 전환·스크린샷')
        page.locator('#modeBar [data-mode="pid"]').click()
        page.wait_for_timeout(900)
        pid = {}
        for v, label in views:
            page.locator(f'#twoViews [data-view="{v}"]').click()
            page.wait_for_timeout(700)
            info = page.evaluate(INSPECT)
            pid[v] = info
            path = os.path.join(ROOT, f'preview-v132-pid-{v}.png')
            page.screenshot(path=path)
            shots[f'pid-{v}'] = path
            check(f'P&ID {label} 모드/보기', info['mode'] == 'pid' and info['view'] == v,
                  f"mode={info['mode']} view={info['view']} prims={info['n']}")
            check(f'P&ID {label} 캔버스에 그림 있음', info['litRatio'] > 0.002, f"lit={info['litRatio']:.3f}")
            u = info['usable']
            cl = info['canvasRect']['l'] + u['x0']
            ct = info['canvasRect']['t'] + u['y0']
            cb = ct + u['h']
            cr_ = cl + u['w']
            inside = (info['bounds']['l'] >= cl - 2 and info['bounds']['t'] >= ct - 2
                      and info['bounds']['r'] <= cr_ + 2 and info['bounds']['b'] <= cb + 2)
            check(f'P&ID {label} 도면이 usable 안', inside,
                  f"bounds={info['bounds']} usable=({cl},{ct})~({cr_},{cb})")
            if info['bar']['vis']:
                check(f'P&ID {label} #twoBar 안 가림', info['bounds']['b'] <= info['bar']['top'],
                      f"도면 아래 {info['bounds']['b']} ≤ 바 위 {info['bar']['top']}")
            check(f'P&ID {label} 치수 숫자 수평(rot=0)', bool(info['dims']) and info['dimRot'] == [0],
                  f"dims={info['dims']} rot={info['dimRot']}")
        check('P&ID 평면 — 500mm 치수 표시', '500' in pid['top']['dims'] and '1,000' in pid['top']['dims'],
              str(pid['top']['dims']))
        check('P&ID 측면 — 500mm 치수 표시', '500' in pid['side']['dims'], str(pid['side']['dims']))
        check('P&ID 측면 — 깊이 방향 부속 단면 원(겹침 해소)',
              pid['side']['fitCircles'] >= 4 and pid['side']['fitTris'] == 0,
              f"원 {pid['side']['fitCircles']} · 삼각형 {pid['side']['fitTris']}")
        check('P&ID 평면 — 1,000 치수', '1,000' in pid['top']['dims'])
        d500pid = pid['top']['d500']
        check('P&ID 평면 — 500 숫자가 배관 밖에 놓임', d500pid is not None and d500pid >= 0.2,
              f'배관 중심선까지 {d500pid}m')

        # 인쇄(흰 배경) 미리보기 ─────────────────────────────────────
        print('\n④ 인쇄(흰 배경) 미리보기 — 패널에서 담기 → 캡처 PNG')
        page.locator('#modeBar [data-mode="plan"]').click()
        page.wait_for_timeout(600)
        page.locator('#twoViews [data-view="top"]').click()
        page.wait_for_timeout(600)
        page.locator('#tabs [data-tab="file"]').click()
        page.wait_for_timeout(200)
        page.locator('#btnPrintSheet').click()
        page.wait_for_timeout(400)
        page.locator('#ppBgWhite').click()
        page.wait_for_timeout(200)
        page.locator('#ppAdd').click()
        page.wait_for_timeout(700)
        cut = page.evaluate("""() => { const a = window.__app; const c = a.cuts[a.cuts.length - 1];
          return c ? { url: c.url, w: c.w, h: c.h, bg: c.bg } : null; }""")
        check('인쇄 패널 — 흰 배경 컷 담김', cut is not None and cut['bg'] == 'white' and cut['url'].startswith('data:image/png'),
              f"cuts={page.evaluate('()=>window.__app.cuts.length')} · {cut['w']}×{cut['h']}" if cut else '없음')
        panel_path = os.path.join(ROOT, 'preview-v132-print-panel.png')
        page.screenshot(path=panel_path)
        shots['print-panel'] = panel_path
        white_path = os.path.join(ROOT, 'preview-v132-print-white.png')
        if cut:
            raw = base64.b64decode(cut['url'].split(',', 1)[1])
            open(white_path, 'wb').write(raw)
            shots['print-white'] = white_path
            im = Image.open(white_path).convert('RGB')
            w, h = im.size
            px = im.load()
            corners = [px[3, 3], px[w - 4, 3], px[3, h - 4], px[w - 4, h - 4]]
            check('인쇄 흰 배경 — 모서리 흰색', all(min(c) >= 248 for c in corners), str(corners))
            # 격자 색(#eef2f6·#dfe6ee·#c9d4e0)이 남았는지 — 인쇄에는 격자 없음
            grid_rgb = {(238, 242, 246), (223, 230, 238), (201, 212, 224)}
            data = im.getdata()
            grid = sum(1 for c in data if c in grid_rgb)
            ink = sum(1 for c in data if (c[0] * 0.299 + c[1] * 0.587 + c[2] * 0.114) < 180)
            total = w * h
            check('인쇄 흰 배경 — 격자 색 0', grid / total < 0.00005, f'격자 픽셀 {grid} / {total}')
            check('인쇄 흰 배경 — 도면 잉크 있음', ink / total > 0.003, f'잉크 {ink / total * 100:.2f}%')
            # 표제란(아래 오른쪽) — 흰 바탕 + 테두리/글씨
            m = 18
            tw_, th_ = min(300, w * 0.42), 74
            tx, ty = w - m - 8 - tw_, h - m - 8 - th_
            tb = im.crop((int(tx), int(ty), int(tx + tw_), int(ty + th_)))
            tbd = list(tb.getdata())
            tb_ink = sum(1 for c in tbd if (c[0] * 0.299 + c[1] * 0.587 + c[2] * 0.114) < 180)
            tb_white = sum(1 for c in tbd if min(c) >= 246)
            check('인쇄 표제란 — 흰 배경 채움 + 글씨/테두리',
                  tb_white / len(tbd) > 0.5 and tb_ink > 200,
                  f'흰 비율 {tb_white / len(tbd) * 100:.1f}% · 먹 {tb_ink}px')
            # 표제란 뒤로 도면 선이 비치지 않는지 — 표제란 안쪽(테두리 바로 안) 픽셀이 흰색
            inner = [px[int(tx) + 3, int(ty) + 3], px[int(tx + tw_) - 4, int(ty) + 3]]
            check('인쇄 표제란 — 안쪽 흰 채움', all(min(c) >= 246 for c in inner), str(inner))
        page.locator('#ppClose').click()
        page.wait_for_timeout(300)

        # DXF 내보내기 ─────────────────────────────────────────────
        print('\n⑤ DXF 내보내기 — 실제 버튼 클릭으로 파일 받아 검사')
        page.locator('#modeBar [data-mode="plan"]').click()
        page.wait_for_timeout(500)
        page.locator('#twoViews [data-view="iso-r"]').click()
        page.wait_for_timeout(600)
        if not page.locator('#dxfOutBtn').is_visible():
            page.evaluate("()=>window.__app.setDrawerOpen(true)")
            page.wait_for_timeout(300)
        # drawertab 이 파일 탭인지 확인
        try:
            page.locator('#tabs [data-tab="file"]').click()
            page.wait_for_timeout(200)
        except Exception:
            pass
        dxf_plan_path = os.path.join(ROOT, '.temp', 'verify-v132-plan-iso-r.dxf')
        os.makedirs(os.path.dirname(dxf_plan_path), exist_ok=True)
        with page.expect_download(timeout=20000) as dl_info:
            page.locator('#dxfOutBtn').click()
        d_plan = dl_info.value
        d_plan.save_as(dxf_plan_path)
        txt_plan = open(dxf_plan_path, encoding='utf-8').read()
        check('DXF(2D 우대각) 내려받기', os.path.getsize(dxf_plan_path) > 3000, f'{os.path.getsize(dxf_plan_path)} bytes')
        pairs_plan = dxf_pairs(txt_plan)
        lts_plan = dxf_table_entries(pairs_plan, 'LTYPE')
        lt_names_plan = [e.get('2') for e in lts_plan]
        check('DXF LTYPE 표 — CONTINUOUS·CENTER·HIDDEN',
              lt_names_plan == ['CONTINUOUS', 'CENTER', 'HIDDEN'], str(lt_names_plan))
        lw_plan = dxf_table_entries(pairs_plan, 'LAYER')
        layer_map = {e.get('2'): e for e in lw_plan}
        check('DXF 레이어 PIPE-CENTER = CENTER',
              layer_map.get('PIPE-CENTER', {}).get('6') == 'CENTER',
              str(layer_map.get('PIPE-CENTER')))
        check('DXF 레이어 선굵기(370) — PIPE 35 · PIPE-CENTER 13 · FITTING 25',
              layer_map.get('PIPE', {}).get('370') == '35' and layer_map.get('PIPE-CENTER', {}).get('370') == '13'
              and layer_map.get('FITTING', {}).get('370') == '25',
              f"PIPE={layer_map.get('PIPE', {}).get('370')} CENTER={layer_map.get('PIPE-CENTER', {}).get('370')} "
              f"FITTING={layer_map.get('FITTING', {}).get('370')}")
        ents_plan = dxf_entities(pairs_plan)
        types = [e['type'] for e in ents_plan]
        center_ents = [e for e in ents_plan if ent_get(e, '6') == 'CENTER']
        hidden_ents = [e for e in ents_plan if ent_get(e, '6') == 'HIDDEN']
        solid_ents = [e for e in ents_plan if e['type'] == 'SOLID']
        wt_ents = [e for e in ents_plan if ent_get(e, '370') is not None]
        check('DXF CENTER 선종류 엔티티', len(center_ents) > 0, f'{len(center_ents)}개')
        check('DXF HIDDEN 선종류 엔티티(대각 숨은선)', len(hidden_ents) > 0
              and all(e['type'] in ('LWPOLYLINE', 'LINE') for e in hidden_ents), f'{len(hidden_ents)}개')
        check('DXF SOLID 화살촉', len(solid_ents) > 0, f'{len(solid_ents)}개')
        check('DXF 엔티티 선굵기(370)', len(wt_ents) > 0, f'{len(wt_ents)}개')

        # P&ID 평면도 DXF
        page.locator('#modeBar [data-mode="pid"]').click()
        page.wait_for_timeout(600)
        page.locator('#twoViews [data-view="top"]').click()
        page.wait_for_timeout(600)
        dxf_pid_path = os.path.join(ROOT, '.temp', 'verify-v132-pid-top.dxf')
        with page.expect_download(timeout=20000) as dl_info2:
            page.locator('#dxfOutBtn').click()
        d_pid = dl_info2.value
        d_pid.save_as(dxf_pid_path)
        txt_pid = open(dxf_pid_path, encoding='utf-8').read()
        check('DXF(P&ID 평면) 내려받기', os.path.getsize(dxf_pid_path) > 2000, f'{os.path.getsize(dxf_pid_path)} bytes')
        pairs_pid = dxf_pairs(txt_pid)
        ents_pid = dxf_entities(pairs_pid)
        check('DXF(P&ID) SOLID + CENTER/HIDDEN LTYPE 정의',
              any(e['type'] == 'SOLID' for e in ents_pid)
              and [e.get('2') for e in dxf_table_entries(pairs_pid, 'LTYPE')] == ['CONTINUOUS', 'CENTER', 'HIDDEN'])

        # 단위 확인 — TEXT 회전 부호 반전, lt/hidden, SOLID
        unit_txt = page.evaluate("""async () => {
          const dxf = await import('./js/dxf.js?v=132');
          return dxf.toDXF([
            { k: 't', layer: 'TEXT', p: [0, 0], s: 'ROT30', h: 0.1, rot: 30, al: 'l' },
            { k: 'l', layer: 'PIPE-CENTER', a: [0, 0], b: [1, 0], thin: true, lt: 'center', dash: [0.30, 0.06, 0.06, 0.06] },
            { k: 'p', layer: 'EQUIP', pts: [[0, 0], [1, 0], [1, 1], [0, 1]], closed: true, thin: true, lt: 'hidden', dash: [0.08, 0.05] },
            { k: 'f', layer: 'DIM', pts: [[0, 0], [0.1, 0], [0, 0.05]] },
          ], { title: 'unit' });
        }""")
        upairs = dxf_pairs(unit_txt)
        uents = dxf_entities(upairs)
        t_rot = [e for e in uents if e['type'] == 'TEXT' and ent_get(e, '1') == 'ROT30']
        check('DXF TEXT 회전 부호 반전(30° → -30°)',
              len(t_rot) == 1 and ent_get(t_rot[0], '50') == '-30',
              f"50={ent_get(t_rot[0], '50') if t_rot else None}")
        u_center = [e for e in uents if ent_get(e, '6') == 'CENTER']
        u_hidden = [e for e in uents if ent_get(e, '6') == 'HIDDEN']
        check('DXF 단위 — LINE CENTER / LWPOLYLINE HIDDEN / SOLID',
              len(u_center) == 1 and len(u_hidden) == 1 and any(e['type'] == 'SOLID' for e in uents),
              f"CENTER={len(u_center)} HIDDEN={len(u_hidden)} SOLID={sum(1 for e in uents if e['type']=='SOLID')}")
        check('DXF 단위 — 선굵기 코드 370', any(ent_get(e, '370') == '13' for e in u_center),
              f"CENTER 370={ent_get(u_center[0], '370') if u_center else None}")

        print('\n⑥ 콘솔·페이지 에러')
        check('콘솔 에러 0', len(errs) == 0, str(errs[:3]) if errs else '없음')
        check('페이지 에러 0', len(perrs) == 0, str(perrs[:3]) if perrs else '없음')
        b.close()

        # 모바일 390×844 — 빠른 회귀 확인 ───────────────────────────
        print('\n⑦ 모바일 390×844 — 예시 도면 2D 평면 · #twoBar 여백')
        b2 = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx2 = b2.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, device_scale_factor=3)
        pg = ctx2.new_page()
        e2, p2 = [], []
        pg.on('console', lambda m: e2.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: p2.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=132', wait_until='networkidle')
        pg.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        pg.reload(wait_until='networkidle')
        pg.wait_for_timeout(700)
        pg.evaluate("()=>window.__app.setDrawerOpen(true)")
        pg.wait_for_timeout(300)
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1600)
        pg.evaluate("()=>window.__app.setDrawerOpen(false)")
        pg.wait_for_timeout(300)
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(900)
        pg.locator('#twoViews [data-view="top"]').click()
        pg.wait_for_timeout(700)
        minfo = pg.evaluate(INSPECT)
        mpath = os.path.join(ROOT, 'preview-v132-2d-mobile.png')
        pg.screenshot(path=mpath)
        shots['2d-mobile'] = mpath
        check('모바일 2D 평면 캔버스에 그림', minfo['litRatio'] > 0.002, f"lit={minfo['litRatio']:.3f} mode={minfo['mode']} view={minfo['view']}")
        if minfo['bar']['vis']:
            check('모바일 #twoBar 안 가림', minfo['bounds']['b'] <= minfo['bar']['top'],
                  f"도면 아래 {minfo['bounds']['b']} ≤ 바 위 {minfo['bar']['top']}")
        check('모바일 콘솔·페이지 에러 0', not e2 and not p2, str((e2 + p2)[:2]) if (e2 or p2) else '없음')
        b2.close()

    ok = sum(1 for _, okk, _ in results if okk)
    print(f'\n결과 {ok}/{len(results)} PASS')
    if ok != len(results):
        print('실패:')
        for n, okk, d in results:
            if not okk:
                print('  FAIL ' + n + (f' — {d}' if d else ''))
    print('스크린샷:')
    for k, v in shots.items():
        print('  ' + k + ' → ' + v)
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(run())
