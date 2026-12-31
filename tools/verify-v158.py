#!/usr/bin/env python3
"""이지배관 v158 검증 — 2D 도면 개선 1~4번 (제미나이 초안 + 뮤즈 검토 반영).

박기성님 승인(2026-12-31): "이지배관 2D 도면 개선안 1~4번 한 번에 업데이트하고 뮤즈한테 재검증 요청해줘."
반영(1~4번만 · 5번 숨은선·교차 끊김 제외):
  ① 치수 글자 크기 표준화 — 화면 clamp(10.5 + 1.25·log2 Z, 10.0, 13.0) (fit 10.5 → 근접 13px 고정)
     · A4 인쇄는 물리 mm 고정(기본 2.4mm, 하한 1.8mm) — capture() 가 A4 상자(mm)로 mmPerPx 를 넘긴다.
  ② 깊이 방향 배관 치수 차단 — 배관과 투영 평면 각도 75° 이상(투영 길이 < 실제 26%)이면
     정면·측면 직교 뷰에서 선형 치수선 대신 `깊이 L=...` 지시 주석 (2D·P&ID 공통).
  ③ 대각(좌·우대각) 뷰 보조선 3D 주축 정렬 + 끝눈금 이등분 사선 틱 (외곽 자동 배치 점수제는 2단계 보류).
  ④ 측면 뷰 장비 태그(P-101…) · 펌프 흡입/토출(S/D) 표기 + 펌프 원호 끊김 보정(장비 뒤 원호 다시 긋기).

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v158.py [--browser-only]
"""
import base64
import functools
import http.server
import json
import math
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8998
ROOT = '/workspace/projects/smile-piping-3d'
WEB = 'v158'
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


SETUP = r"""
() => {
  const a = window.__app;
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  try { if (a.twoD) a.twoD.setDrawMode(false); } catch (e) {}
  const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
  hide(['#viewHud', '#hud', '#memoLayer', '#dimLayer', '#drawHud', '#handTip']);
  // 글자 px 계측 훅 — draw() 중 canvas fillText 의 font px 를 모은다
  window.__texts = []; window.__rec = false;
  const proto = CanvasRenderingContext2D.prototype;
  if (!proto.__v158hooked) {
    const orig = proto.fillText;
    proto.fillText = function (s, x, y) {
      if (window.__rec) window.__texts.push({ s: String(s), px: parseFloat((this.font.match(/([0-9.]+)px/) || [0, 0])[1]) });
      return orig.apply(this, arguments);
    };
    proto.__v158hooked = true;
  }
  window.__view = (mode, view) => {
    a.toast('', { timeout: 1 });
    a.setMode(mode, true);
    a.twoD.setView(view);
    a.twoD.fit();
  };
  window.__sheet = () => {
    const t = a.twoD; const sh = t.buildSheet();
    const prims = sh.prims.map((p, i) => ({
      i, k: p.k, layer: p.layer, thick: p.thick || 0, thin: !!p.thin,
      a: p.a || null, b: p.b || null, c: p.c || null, r: p.r || null,
      p: p.p || null, s: p.s || null, al: p.al || null, h: p.h || null,
      rot: p.rot || 0, dimId: p.dimId || null, dimLen: p.dimLen || null, sel: !!p.sel,
    }));
    return { prims, scale: t.cam.scale, fitScale: t.fitScaleOf(sh, t.usable()) };
  };
  window.__measure = (muls) => {
    const t = a.twoD; const sh = t.buildSheet();
    const fz = t.fitScaleOf(sh, t.usable()) || t.cam.scale;
    const out = {};
    for (const m of muls) {
      t.cam.scale = fz * m;
      window.__texts = []; window.__rec = true;
      t.dirty = true; t.draw();
      window.__rec = false;
      out[m] = window.__texts.slice();
    }
    t.fit();
    return out;
  };
  window.__printMeasure = (orient, per) => {
    const t = a.twoD;
    a.ppOrient = orient; a.ppPerPage = per;
    window.__texts = []; window.__rec = true;
    const c = t.capture({ white: true });
    window.__rec = false;
    const box = t.printBoxMm(); const wCss = c.w / 2, hCss = c.h / 2;
    const mmPerPx = Math.min(box.w / wCss, box.h / hCss);
    const all = window.__texts.filter((q) => /^[0-9][0-9,]{2,}$/.test(q.s) || q.s.startsWith('깊이')).map((q) => ({ s: q.s, px: q.px, mm: q.px * mmPerPx }));
    const dims = all;
    return { dims, allMin: Math.min(...all.map((q) => q.mm)), allMax: Math.max(...all.map((q) => q.mm)), mmPerPx, w: c.w, h: c.h };
  };
  window.__printSheetMeasure = (orient, per) => new Promise(async (resolve) => {
    const t = a.twoD;
    a.ppOrient = orient; a.ppPerPage = per; a.ppBg = 'white';
    a.cuts = [];
    a.addCut();
    await a.buildPrintSheet(a.cuts, { perPage: per, bom: false });
    const host = document.getElementById('printSheet');
    host.style.display = 'block'; host.style.position = 'absolute'; host.style.left = '0'; host.style.top = '0';
    host.style.width = orient === 'portrait' ? '184mm' : '271mm';
    if (orient === 'portrait') host.classList.add('ps-port'); else host.classList.remove('ps-port');
    await new Promise((r) => setTimeout(r, 60));
    const img = host.querySelector('.ps-img img');
    const box = img.getBoundingClientRect();
    const contentScale = Math.min(box.width / img.naturalWidth, box.height / img.naturalHeight);
    const mmPerCanvasPx = contentScale * (25.4 / 96);
    window.__texts = []; window.__rec = true;
    const c = t.capture({ white: true });
    window.__rec = false;
    const dims = window.__texts.filter((q) => /^[0-9][0-9,]{2,}$/.test(q.s) || q.s.startsWith('깊이'))
      .map((q) => ({ s: q.s, px: +q.px.toFixed(2), mm: +(q.px * mmPerCanvasPx * 2).toFixed(2) }));
    host.style.display = ''; host.style.position = ''; host.style.left = ''; host.style.top = ''; host.style.width = '';
    resolve({ box: [Math.round(box.width), Math.round(box.height)], nat: [img.naturalWidth, img.naturalHeight], canvas: [c.w, c.h], mmPerCanvasPx, dims });
  });
  window.__angled = () => {
    const st = window.__store;
    const s = st.emptyState(); s.name = '깊이 각도 시험';
    s.pipes.push(st.makePipe({ bore: '50A', points: [{ x: 0, y: 1.5, z: 0 }, { x: 0.2, y: 1.5, z: 1.0 }] }));     // 78.7° → 차단
    s.pipes.push(st.makePipe({ bore: '50A', points: [{ x: 3, y: 1.5, z: 0 }, { x: 3.577, y: 1.5, z: 1.0 }] }));   // 60° → 정상
    a.state = st.normalizeState(s);
    a.selection = null; a.multiSel = [];
    a.rebuild();
    return a.state.pipes.length;
  };
  window.__pumpMaskScene = () => {
    const st = window.__store;
    const s = st.emptyState(); s.name = '펌프 원호·마스크 시험';
    const pump = st.makeEquipment('pump', { x: 0, y: 0, z: 0 });
    s.equipment.push(pump);
    // 측면 뷰 펌프 케이싱 원 중심(높이 0.55·sy) 자리에 깊이 방향(축 X) 게이트밸브 하나 — 단면 기호 MASK 가 원호 위에 온다
    const sy = Math.min(Math.max(pump.h || 0.4, 0.25), 4.2);
    s.equipment.push(st.makeEquipment('valve', { x: 0, y: sy * 0.55, z: 0, bore: '50A' }));
    a.state = st.normalizeState(s);
    a.selection = null; a.multiSel = [];
    a.rebuild();
    return a.state.equipment.length;
  };
  return true;
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def shot_ok(path):
    try:
        from PIL import Image
        im = Image.open(path).convert('RGB')
        w, h = im.size
        crop = im.crop((0, int(h * 0.12), w, int(h * 0.72)))
        px = list(crop.resize((80, 80)).getdata())
        lum = [0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2] for p in px]
        m = sum(lum) / len(lum)
        var = sum((v - m) ** 2 for v in lum) / len(lum)
        return var ** 0.5 > 2.0
    except Exception:
        return True


def shot(page, name):
    path = os.path.join(ROOT, name)
    for i in range(6):
        try:
            if i:
                page.evaluate("() => { const a = window.__app; if (a && a.twoD) { a.twoD.schedule(); } }")
                page.wait_for_timeout(250)
            page.evaluate(FRAME)
            page.wait_for_timeout(200 if i else 140)
            page.screenshot(path=path)
            if os.path.exists(path) and os.path.getsize(path) > 12000 and shot_ok(path):
                return path
        except Exception as exc:
            print('   (스크린샷 재시도', name, str(exc)[:60], ')')
        page.wait_for_timeout(250)
    return path


def file_checks():
    print('\n⓪ 파일 — 버전 · 캐시 버스터 · esprima · 새 코드 표식')
    js_files = sorted(f for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
    try:
        import esprima
        bad = []
        for f in js_files:
            try:
                esprima.parseModule(open(os.path.join(ROOT, 'js', f), encoding='utf-8').read())
            except Exception as exc:
                bad.append(f + ':' + str(exc)[:60])
        check(f'js/*.js {len(js_files)}파일 esprima 구문 검사', len(js_files) == 14 and not bad, str(bad[:2]) if bad else f'{len(js_files)}개 OK')
    except ImportError:
        check('esprima 구문 검사', False, 'python esprima 없음')

    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html ?v=158 2곳(css·main.js) · ?v=157 없음',
          idx.count('?v=158') == 2 and '?v=157' not in idx,
          f"v158={idx.count('?v=158')} v157={idx.count('?v=157')}")
    stale = [f for f in js_files if '?v=157' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=158' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=157 없음 · ?v=158 사용(7파일)', not stale and len(used) == 7,
          f'v158 {len(used)}개 · 구버전 {stale}')
    check('index.html 버전 표기(#appVer · v158 · 웹 v158 · 앱 v1.0.69)', 'id="appVer"' in idx and '>v158<' in idx and '웹 v158 · 앱 v1.0.69' in idx, '')

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.69 / 71 / v158', vj.get('versionName') == '1.0.69' and vj.get('versionCode') == 71 and vj.get('webVersion') == WEB,
          f"{vj.get('versionName')} / {vj.get('versionCode')} / {vj.get('webVersion')}")
    apk = os.path.join(ROOT, vj.get('apk', ''))
    aab = os.path.join(ROOT, vj.get('aab', ''))
    import hashlib
    md5 = hashlib.md5(open(apk, 'rb').read()).hexdigest() if os.path.exists(apk) else ''
    check('APK·AAB 존재 · 크기 · MD5 일치', os.path.exists(apk) and os.path.getsize(apk) == vj.get('apkBytes') and md5 == vj.get('apkMd5')
          and os.path.exists(aab) and os.path.getsize(aab) == vj.get('aabBytes'),
          f"apk={vj.get('apk')} {vj.get('apkBytes')}B md5={md5[:8]} aab={vj.get('aabBytes')}B")

    dxf = open(os.path.join(ROOT, 'js', 'dxf.js'), encoding='utf-8').read()
    two = open(os.path.join(ROOT, 'js', 'twod.js'), encoding='utf-8').read()
    marks = ['DEPTH_BLOCK_RATIO', 'isoExtensionCands', 'dimPlaceIso', 'isoBisectorTick', 'depthLeaderNote',
             'nozzleSDMarks', 'pidPumpRadius', 'isDepthBlockedView', 'depthViewRatio']
    check('dxf.js v158 표식 9종', all(m in dxf for m in marks), str([m for m in marks if m not in dxf]))
    tmarks = ['screenDimPx', 'printBoxMm', 'mmPerPx', 'DIM_TEXT_H', 'fitScaleOf']
    check('twod.js v158 표식 5종', all(m in two for m in tmarks), str([m for m in tmarks if m not in two]))
    check('금지 — 스마일산업 문구 없음(앱 화면)', '스마일산업' not in idx, '')


def ang_deg(a, b):
    la = math.hypot(*a); lb = math.hypot(*b)
    if la < 1e-9 or lb < 1e-9:
        return 0
    return math.degrees(math.acos(max(-1, min(1, (a[0] * b[0] + a[1] * b[1]) / (la * lb)))))


def run_browser():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=158', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(400)
        pg.evaluate("() => { try { for (const k of Object.keys(localStorage)) { if (k.startsWith('smilePiping3D') || k.startsWith('easypipe')) localStorage.removeItem(k); } } catch(e){} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(500)
        pg.evaluate("async () => { window.__app.__s = await import(performance.getEntriesByType('resource').map((e) => e.name).find((n) => n.includes('/js/store.js')) || './js/store.js?v=158'); }")
        pg.evaluate("() => { window.__store = window.__app.__s; }")
        pg.evaluate(SETUP)
        pg.evaluate("() => { window.__app.loadExample(); }")
        pg.wait_for_timeout(900)
        pg.evaluate(SETUP)

        badge = pg.evaluate("() => document.getElementById('appVer').textContent.trim()")
        check('버전 배지 v158', badge == 'v158', badge)

        # ════════════════════════════════════════════════════════════
        print('\n① 치수 글자 크기 표준화 — 화면 clamp(10.5 + 1.25·log2 Z, 10.0, 13.0) · 10보기')
        views = ['top', 'front', 'side', 'iso-l', 'iso-r']
        all_fit, all_x2, all_x4, all_x8 = [], [], [], []
        px_ok = True
        px_detail = []
        for mode in ['plan', 'pid']:
            for v in views:
                pg.evaluate("([m, v]) => window.__view(m, v)", [mode, v])
                pg.wait_for_timeout(150)
                m = pg.evaluate("() => window.__measure([1, 2, 4, 8])")
                def dimpx(lst):
                    return [round(t['px'], 2) for t in lst if (t['s'].replace(',', '').isdigit() or t['s'].startswith('깊이'))]
                f, x2, x4, x8 = dimpx(m['1']), dimpx(m['2']), dimpx(m['4']), dimpx(m['8'])
                all_fit += f; all_x2 += x2; all_x4 += x4; all_x8 += x8
                ok = f and x2 and x4 and x8 and all(abs(p - 10.5) < 0.05 for p in f) and all(abs(p - 11.75) < 0.05 for p in x2) \
                    and all(abs(p - 13.0) < 0.05 for p in x4) and all(abs(p - 13.0) < 0.05 for p in x8)
                if not ok:
                    px_ok = False
                    px_detail.append(f'{mode}/{v}: fit={set(f)} x2={set(x2)} x4={set(x4)} x8={set(x8)}')
        check('10보기 — fit 10.5px · ×2 11.75px · ×4 13.0px · ×8 13.0px (상한 고정)', px_ok,
              '; '.join(px_detail[:3]) if px_detail else f'fit {sorted(set(all_fit))} · x2 {sorted(set(all_x2))} · x4 {sorted(set(all_x4))}')
        check('치수 글자 px 범위 — 화면은 10.0 ~ 13.0 만', min(all_fit + all_x2 + all_x4 + all_x8) >= 10.0
              and max(all_fit + all_x2 + all_x4 + all_x8) <= 13.0,
              f'{min(all_fit + all_x2 + all_x4 + all_x8)}~{max(all_fit + all_x2 + all_x4 + all_x8)}')
        # 글자 크기 px 직접 눈 검수용 스크린샷 — fit 과 ×4
        pg.evaluate("() => window.__view('plan', 'front')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => { const t = window.__app.twoD; const sh = t.sheet || t.buildSheet(); const fz = t.fitScaleOf(sh, t.usable()); t.cam.scale = fz * 4; t.schedule(); t.draw(); }")
        pg.wait_for_timeout(250)
        shot(pg, 'preview-v158-plan-front-x4.png')
        pg.evaluate("() => window.__view('plan', 'front')")

        # ════════════════════════════════════════════════════════════
        print('\n② 깊이 방향 배관 치수 차단 — 정면·측면 75° 이상(투영 < 실제 26%) → `깊이 L=` 지시 주석')
        for mode in ['plan', 'pid']:
            pg.evaluate("([m]) => window.__view(m, 'front')", [mode])
            pg.wait_for_timeout(120)
            sf = pg.evaluate("() => window.__sheet()")
            tf = [p for p in sf['prims'] if p['k'] == 't']
            front_txt = [p['s'] for p in tf]
            check(f'[{mode}] 정면 — `깊이 L=500` 주석 존재 · O단독 `500` 선형 치수 없음',
                  '깊이 L=500' in front_txt and '500' not in front_txt, str(front_txt))
            note = [p for p in tf if p['s'] == '깊이 L=500'][0]
            check(f'[{mode}] 정면 깊이 주석 — DIM 레이어 · dimId 있음 · 화살촉(k=f) 0',
                  note['layer'] == 'DIM' and note['dimId'] and
                  sum(1 for p in sf['prims'] if p['dimId'] == note['dimId'] and p['k'] == 'f') == 0,
                  f"layer={note['layer']} dimId={note['dimId']}")

            pg.evaluate("([m]) => window.__view(m, 'side')", [mode])
            pg.wait_for_timeout(120)
            ss = pg.evaluate("() => window.__sheet()")
            ts = [p for p in ss['prims'] if p['k'] == 't']
            side_txt = [p['s'] for p in ts]
            check(f'[{mode}] 측면 — `깊이 L=1,000` 주석 존재 · O단독 `1,000` 선형 치수 없음 · 500 은 정상 치수',
                  '깊이 L=1,000' in side_txt and '1,000' not in side_txt and '500' in side_txt, str(side_txt))

            pg.evaluate("([m]) => window.__view(m, 'top')", [mode])
            pg.wait_for_timeout(120)
            st = pg.evaluate("() => window.__sheet()")
            top_txt = [p['s'] for p in st['prims'] if p['k'] == 't']
            check(f'[{mode}] 평면 — 깊이 주석 없음 · 1,000·500 정상 치수 유지',
                  not any(s.startswith('깊이') for s in top_txt) and '1,000' in top_txt and '500' in top_txt, str(top_txt))

        # 경계 각도 시험 — 78.7°(차단) vs 60°(정상)
        n = pg.evaluate("() => window.__angled()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__view('plan', 'front')")
        pg.wait_for_timeout(150)
        sa = pg.evaluate("() => window.__sheet()")
        at = [p['s'] for p in sa['prims'] if p['k'] == 't']
        check('경계 각도(정면) — 78.7° 배관 → `깊이 L=1,020` 주석 · 60° 배관 → 선형 치수 1,155',
              n == 2 and '깊이 L=1,020' in at and '1,155' in at and '1,020' not in at, str(at))
        pg.evaluate("() => window.__view('plan', 'top')")
        pg.wait_for_timeout(150)
        sb = pg.evaluate("() => window.__sheet()")
        bt = [p['s'] for p in sb['prims'] if p['k'] == 't']
        check('경계 각도(평면) — 두 배관 모두 정상 선형 치수 1,020 · 1,155',
              '1,020' in bt and '1,155' in bt and not any(s.startswith('깊이') for s in bt), str(bt))
        # 경계 각도 시험 장면 스크린샷 후 예시 도면 복원
        pg.evaluate("() => { const t = window.__app.twoD; t.fit(); t.schedule(); t.draw(); }")
        pg.wait_for_timeout(200)
        shot(pg, 'preview-v158-depth-angle.png')
        pg.evaluate("() => window.__app.loadExample()")
        pg.wait_for_timeout(800)
        pg.evaluate(SETUP)

        # ════════════════════════════════════════════════════════════
        print('\n③ 대각 뷰 보조선 3D 주축 정렬 + 끝눈금 이등분 틱')
        # 예시 도면: 1,000 = X축 배관 → 보조선은 Y축 투영(등각 화면 수직) 방향
        #            500   = Z축 배관 → 보조선은 X축 투영(우대각 +30° 대각선) 방향
        PX = {'iso-r': [math.sqrt(0.75), 0.5], 'iso-l': [-math.sqrt(0.75), 0.5]}
        PY = [0.0, -1.0]
        for mode in ['plan', 'pid']:
            for v in ['iso-l', 'iso-r']:
                pg.evaluate("([m, v]) => window.__view(m, v)", [mode, v])
                pg.wait_for_timeout(120)
                s = pg.evaluate("() => window.__sheet()")
                prims = s['prims']
                txts = {p['s']: p for p in prims if p['k'] == 't' and p['s'] in ('1,000', '500')}
                ok_all = True
                detail = []
                for label, exp_e in [('1,000', PY), ('500', PX[v])]:
                    tp = txts.get(label)
                    if not tp:
                        ok_all = False; detail.append(f'{label} 없음'); continue
                    did = tp['dimId']
                    fam = [p for p in prims if p['dimId'] == did]
                    exts = [p for p in fam if p['k'] == 'l' and p['thin']]
                    arrows = [p for p in fam if p['k'] == 'f']
                    ticks = [p for p in fam if p['k'] == 'l' and p['thick'] >= 1]
                    # 배관 방향 u (치수선 a2→b2: thin 도 아니고 thick 도 아닌 DIM 선)
                    bars = [p for p in fam if p['k'] == 'l' and not p['thin'] and p['thick'] == 0]
                    if not bars or len(exts) != 2 or arrows or len(ticks) != 2:
                        ok_all = False
                        detail.append(f'{label}: bars={len(bars)} exts={len(exts)} arrows={len(arrows)} ticks={len(ticks)}')
                        continue
                    bar = bars[0]
                    u = [bar['b'][0] - bar['a'][0], bar['b'][1] - bar['a'][1]]
                    e_dir = [exts[0]['b'][0] - exts[0]['a'][0], exts[0]['b'][1] - exts[0]['a'][1]]
                    for e in exts:
                        d = [e['b'][0] - e['a'][0], e['b'][1] - e['a'][1]]
                        ang = ang_deg(d, exp_e)
                        if min(ang, 180 - ang) > 1.5:
                            ok_all = False; detail.append(f'{label} 보조선 각도 {ang:.1f}° (기대 {exp_e})')
                    # 이등분 틱: norm(u+e)·norm(u−e) 중 치수선 u 와 각도가 45~90°에 더 가까운 쪽(각도 ≥ 45°)
                    el = math.hypot(*e_dir)
                    en = [e_dir[0] / el, e_dir[1] / el] if el > 1e-9 else [0, 0]
                    ul = math.hypot(*u)
                    un = [u[0] / ul, u[1] / ul]
                    bis1 = [un[0] + en[0], un[1] + en[1]]
                    bis2 = [un[0] - en[0], un[1] - en[1]]
                    for tk in ticks:
                        d = [tk['b'][0] - tk['a'][0], tk['b'][1] - tk['a'][1]]
                        au = ang_deg(d, u)
                        if not (45 <= au <= 90.5):
                            ok_all = False; detail.append(f'{label} 틱-치수선 각 {au:.1f}° (45~90° 기대)')
                        ab = min(ang_deg(d, bis1), ang_deg(d, bis2), 180 - ang_deg(d, bis1), 180 - ang_deg(d, bis2))
                        if ab > 2.5:
                            ok_all = False; detail.append(f'{label} 틱이 u·e 이등분 방향 아님(차이 {ab:.1f}°)')
                check(f'[{mode} {v}] 보조선 3D 주축 정렬 · 화살촉 0 · 이등분 사선 틱 2 (1,000→Y투영 · 500→X투영)',
                      ok_all, '; '.join(detail[:4]) if detail else 'OK')

        # ════════════════════════════════════════════════════════════
        print('\n④ 측면 심볼 태그 · 흡입/토출(S/D) · 펌프 원호 끊김 보정')
        pg.evaluate("() => window.__view('plan', 'side')")
        pg.wait_for_timeout(120)
        sp = pg.evaluate("() => window.__sheet()")
        prims = sp['prims']
        texts = [p for p in prims if p['k'] == 't']
        tset = [p['s'] for p in texts]
        check('[2D 측면] 장비 태그 PUMP-101 · 흡입 S · 토출 D 표기', 'PUMP-101' in tset and 'S' in tset and 'D' in tset, str(tset))
        mask_idx = [p['i'] for p in prims if p['k'] == 'f' and p['layer'] == 'MASK']
        fit_idx = [p['i'] for p in prims if p['layer'] == 'FITTING']
        pump_circ = [p['i'] for p in prims if p['k'] == 'c' and p['layer'] == 'EQUIP' and p['r'] and p['r'] >= 0.06]
        check('[2D 측면] 펌프 원호 다시 긋기 — 마지막 펌프 원이 모든 부속 단면 기호(·MASK) 뒤에 있다',
              bool(pump_circ) and (not fit_idx or max(pump_circ) > max(fit_idx)) and (not mask_idx or max(pump_circ) > max(mask_idx)),
              f'mask max={max(mask_idx) if mask_idx else None} fitting max={max(fit_idx) if fit_idx else None} pump circle max={max(pump_circ) if pump_circ else None}')
        # MASK 가 실제로 펌프 원 위에 오는 장면 — 원호 다시 긋기가 MASK 뒤인지 직접 확인
        n_pm = pg.evaluate("() => window.__pumpMaskScene()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__view('plan', 'side')")
        pg.wait_for_timeout(150)
        spm = pg.evaluate("() => window.__sheet()")
        m2 = [p['i'] for p in spm['prims'] if p['k'] == 'f' and p['layer'] == 'MASK']
        c2 = [p['i'] for p in spm['prims'] if p['k'] == 'c' and p['layer'] == 'EQUIP' and p['r'] and p['r'] >= 0.06]
        check('펌프 원호·MASK 시험 장면 — MASK 존재 · 펌프 원 다시 긋기가 MASK 보다 뒤',
              n_pm == 2 and bool(m2) and bool(c2) and max(c2) > max(m2),
              f'eq={n_pm} mask={m2[:3]} pump circles={c2[:5]}')
        pg.evaluate("() => { const t = window.__app.twoD; t.fit(); t.schedule(); t.draw(); }")
        pg.wait_for_timeout(200)
        shot(pg, 'preview-v158-pump-arc-mask.png')
        pg.evaluate("() => window.__app.loadExample()")
        pg.wait_for_timeout(700)
        pg.evaluate(SETUP)
        # 선택한 펌프의 원호 반지름 = planBody 와 같은 값
        pg.evaluate("() => window.__view('plan', 'front')")
        pg.wait_for_timeout(120)
        sf = pg.evaluate("() => window.__sheet()")
        ft = [p['s'] for p in sf['prims'] if p['k'] == 't']
        check('[2D 정면] S/D·태그는 측면 전용 — 정면에는 없음(기존 그대로)', 'PUMP-101' not in ft and 'S' not in ft and 'D' not in ft, str(ft))
        pg.evaluate("() => window.__view('pid', 'side')")
        pg.wait_for_timeout(120)
        ps = pg.evaluate("() => window.__sheet()")
        ptxt = [p['s'] for p in ps['prims'] if p['k'] == 't']
        check('[P&ID 측면] 태그 PUMP-101 유지 · S · D 표기', 'PUMP-101' in ptxt and 'S' in ptxt and 'D' in ptxt, str(ptxt))
        pm = [p['i'] for p in ps['prims'] if p['k'] == 'f' and p['layer'] == 'MASK']
        pc2 = [p['i'] for p in ps['prims'] if p['k'] == 'c' and p['layer'] == 'EQUIP' and p['r'] and p['r'] >= 0.15]
        check('[P&ID 측면] 펌프 원호 다시 긋기 — 마지막 펌프 원이 MASK 뒤', bool(pc2) and (not pm or max(pc2) > max(pm)),
              f'mask max={max(pm) if pm else None} pump max={max(pc2) if pc2 else None}')

        # ════════════════════════════════════════════════════════════
        print('\n⑤ A4 인쇄 — 물리 mm 기준(기본 2.4mm · 하한 1.8mm)')
        pg.evaluate("() => window.__view('plan', 'front')")
        pg.wait_for_timeout(150)
        for orient in ['landscape', 'portrait']:
            for per in [1, 2, 4]:
                r = pg.evaluate("([o, p]) => window.__printMeasure(o, p)", [orient, per])
                dims = r['dims']
                mm_vals = sorted(set(round(d['mm'], 2) for d in dims))
                # 기본 2.4mm · 기하 상한(모델 높이×배율)에 걸리면 하한 1.8mm 까지만 축소
                mm_ok = dims and all(1.79 <= d['mm'] <= 3.2 for d in dims) and all(abs(d['mm'] - 2.4) < 0.02 or 1.79 <= d['mm'] < 2.4 for d in dims)
                check(f'A4 {orient} {per}컷 — 치수 글자 {mm_vals}mm · 기본 2.4mm · 하한 ≥1.8mm',
                      mm_ok and r['allMin'] >= 1.8 - 0.01,
                      f"dims={[ (d['s'], round(d['mm'],2)) for d in dims][:4]} allMin={r['allMin']:.2f} allMax={r['allMax']:.2f}")
        # 실제 인쇄 시트 레이아웃(object-fit contain) 기준 실측
        for orient, per in [('landscape', 1), ('portrait', 1), ('landscape', 4), ('portrait', 4)]:
            r = pg.evaluate("([o, p]) => window.__printSheetMeasure(o, p)", [orient, per])
            vals = sorted(set(round(d['mm'], 2) for d in r['dims']))
            mm_ok = r['dims'] and all(1.79 <= d['mm'] <= 3.2 for d in r['dims']) and any(abs(d['mm'] - 2.4) < 0.08 or 1.79 <= d['mm'] < 2.4 for d in r['dims'])
            check(f'인쇄 시트 실측 {orient} {per}컷 — 치수 {vals}mm (1.8~3.2mm)',
                  mm_ok, f"img={r['box']} canvas={r['canvas']} dims={[(d['s'], round(d['mm'],2)) for d in r['dims']][:3]}")
        pg.evaluate("() => { window.__app.cuts = []; window.__app.ppOrient = 'landscape'; window.__app.ppPerPage = 1; }")

        # ════════════════════════════════════════════════════════════
        print('\n⑥ 스크린샷 — 예시 도면 2D 5보기 + P&ID 5보기 (390×844 모바일)')
        pg.evaluate("() => window.__app.loadExample()")
        pg.wait_for_timeout(800)
        pg.evaluate(SETUP)
        for mode in ['plan', 'pid']:
            for v in views:
                pg.evaluate("([m, v]) => window.__view(m, v)", [mode, v])
                pg.wait_for_timeout(220)
                pg.evaluate(SETUP)
                pg.evaluate("() => window.__app.twoD.fit()")
                pg.wait_for_timeout(260)
                shot(pg, f'preview-v158-{mode}-{v}.png')
                check(f'screenshot preview-v158-{mode}-{v}.png 저장', os.path.exists(os.path.join(ROOT, f'preview-v158-{mode}-{v}.png')), '')

        # 흰 배경 인쇄 캡처 PNG 1장 저장(눈 검수용)
        pg.evaluate("() => window.__view('plan', 'front')")
        pg.wait_for_timeout(200)
        url = pg.evaluate("() => window.__app.twoD.capture({ white: true }).url")
        if url.startswith('data:image/png;base64,'):
            with open(os.path.join(ROOT, 'preview-v158-print-front.png'), 'wb') as fh:
                fh.write(base64.b64decode(url.split(',', 1)[1]))
        check('preview-v158-print-front.png 저장', os.path.exists(os.path.join(ROOT, 'preview-v158-print-front.png')), '')

        # ════════════════════════════════════════════════════════════
        print('\n⑦ 회귀 — 예시 도면 · 3D 상태 · v157 오프셋 계산기 · 콘솔 0')
        pg.evaluate("() => window.__app.loadExample()")
        pg.wait_for_timeout(700)
        ex = pg.evaluate("() => ({ eq: window.__app.state.equipment.length, pipes: window.__app.state.pipes.length, calc: typeof window.__app.offsetCalc })")
        check('예시 도면 회귀 — 장비·배관 생성 · offsetCalc 유지', ex['eq'] >= 3 and ex['pipes'] >= 2 and ex['calc'] == 'object', str(ex))
        pg.evaluate("() => window.__app.setMode('3d', true)")
        pg.wait_for_timeout(300)
        n3 = pg.evaluate("() => ({ pipes: window.__app.state.pipes.length, eq: window.__app.state.equipment.length })")
        check('3D 모드 복귀 — 상태 유지', n3['pipes'] == ex['pipes'] and n3['eq'] == ex['eq'], str(n3))
        check('모바일 콘솔·페이지 에러 0', not errs and not perrs, f'console={errs[:3]} page={perrs[:3]}')
        c.close()
        b.close()
    httpd.shutdown()


def main():
    if '--browser-only' not in sys.argv:
        file_checks()
    run_browser()
    n_pass = sum(1 for r in results if r[1])
    print(f'\n=== {n_pass}/{len(results)} PASS ===')
    fails = [r for r in results if not r[1]]
    if fails:
        print('FAIL:')
        for name, ok, detail in fails:
            print(' -', name, '::', detail)


if __name__ == '__main__':
    main()
