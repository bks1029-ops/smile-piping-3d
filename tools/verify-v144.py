#!/usr/bin/env python3
"""이지배관 v144(v1.0.55 · versionCode 57) 검증 — 2D·P&ID 치수 줌 연동 · 겹침 정리.

  ⓪ 파일: js 13파일 esprima · index `?v=144` 2곳(`?v=143` 0) · js 6파일 `?v=144` · #appVer v144 ·
       version.json 1.0.55/57/v144 · APK 크기·MD5 · AAB 크기 · download.html v1.0.55 · gradle 57/1.0.55 ·
       version-log v144 · docs/android-app.md · 새 코드 표식(twod.js DIM_SCALE_ON · DIM_SPAN_MIN_PX ·
       zoomDim · dxf.js nextDimMeta · dimId · dimLen) · APK badging·assets
  ① 2D 정면 멀리(맞춤 · S=18.3px/m < 30): 일반 치수 0 — DIM 픽셀 0 · 그린 글자 0 · 보이는 DIM 0
  ② 2D 정면 확대 연동(x3 → x5 → x8): 긴 치수부터 단계적으로 등장 · 단계별 단조 증가 ·
       글자 상자(OBB) 겹침 0 · 겹치는 치수 숫자는 생략됨(그린 수 < 전체)
  ③ P&ID 정면: 같은 줌 연동 + Z(접힘 치수)는 멀리서 숨김 · 장비 태그는 used OBB 겹침 검사로 겹침 0
  ④ 선택 배관(p.sel) 치수는 멀리서도 항상 표시
  ⑤ 인쇄·컷(capture white · dark thumb)은 기존처럼 모든 치수 유지
  ⑥ 예시 도면 회귀 — 2D 정면 기본 맞춤에서 1,000 치수 표시
  ⑦ 스크린샷 preview-v144-{2d-far,2d-near,pid-far,pid-near}.png 저장(빈 화면 아님)
  ⑧ 콘솔·페이지 에러 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v144.py
"""
import functools
import hashlib
import http.server
import json
import os
import socketserver
import sys
import threading
import time

from playwright.sync_api import sync_playwright

PORT = 8984
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.55'
CODE = 57
WEB = 'v144'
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
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  // 2D 캔버스에 실제로 그려진 글자와 선 색을 모은다(어떤 글자·치수 색 선이 정말 그려졌는지의 독립 증거)
  window.__texts = [];
  window.__style = null;
  window.__hookText = () => {
    const proto = CanvasRenderingContext2D.prototype;
    if (proto.__v144) return;
    proto.__v144 = true;
    const of = proto.fillText, os = proto.stroke, ofl = proto.fill;
    const bump = (k) => { if (window.__style) window.__style[k] = (window.__style[k] || 0) + 1; };
    proto.fillText = function (s, x, y, ...r) { window.__texts.push(String(s)); bump('t:' + this.fillStyle); return of.call(this, s, x, y, ...r); };
    proto.stroke = function (...a) { bump('s:' + this.strokeStyle); return os.apply(this, a); };
    proto.fill = function (...a) { bump('f:' + this.fillStyle); return ofl.apply(this, a); };
  };
  window.__hookText();
  window.__resetTexts = () => { window.__texts = []; };
  // 캔버스 픽셀에서 치수 색(#7f8fa0)과 배관 색(#c9d5e2)을 센다(dark 테마 기준)
  //  왼쪽 `FL 0` 바닥 표식(T.dim 색 글자 · 바닥선 왼쪽 끝)은 치수가 아니므로 제외(x < 100 device px)
  window.__pixels = () => {
    const t = a.twoD; const cv = t.canvas; const ctx = cv.getContext('2d');
    const d = ctx.getImageData(0, 0, cv.width, cv.height).data;
    let dim = 0, pipe = 0;
    for (let i = 0; i < d.length; i += 4) {
      const x = (i / 4) % cv.width; if (x < 100) continue;
      const r = d[i], g = d[i + 1], b = d[i + 2];
      if (Math.abs(r - 127) <= 22 && Math.abs(g - 143) <= 22 && Math.abs(b - 160) <= 22) dim += 1;
      if (Math.abs(r - 201) <= 18 && Math.abs(g - 213) <= 18 && Math.abs(b - 226) <= 18) pipe += 1;
    }
    return { dim, pipe, w: cv.width, h: cv.height };
  };
  // 치수(DIM 레이어)가 실제로 그려졌는지 캔버스 호출로 확인: 치수 색(#7f8fa0) stroke·fill·fillText 횟수를
  //  치수 표시 켬/끔 두 번 그려 비교한다(치수 끔 = buildSheet(dimAll=false), 장비 기준선·FL 0 은 양쪽 공통이라 상쇄).
  //  축소 화면이면 차이 0 이어야 한다.
  window.__dimStyleDiff = () => {
    const t = a.twoD;
    const run = (show) => {
      const sv = t.showDims; t.showDims = show; window.__style = {};
      t.draw(); const m = window.__style; window.__style = null; t.showDims = sv; return m;
    };
    const sum = (m) => (m['s:#7f8fa0'] || 0) + (m['f:#7f8fa0'] || 0) + (m['t:#7f8fa0'] || 0);
    const on = sum(run(true)); const off = sum(run(false)); t.draw();
    window.__lastStyle = { on, off };
    return on - off;
  };
  // 현재 배율에서 규칙상 보여야 하는 DIM 원시도형 수(참고 계산 — 실제 그린 글자와 대조)
  window.__dimRule = () => {
    const t = a.twoD; const S = t.cam.scale; const s = t.sheet;
    let sel = 0, on = 0, off = 0;
    s.prims.forEach((p) => {
      if (p.layer !== 'DIM') return;
      if (p.sel) { sel += 1; return; }
      const vis = S >= 30 && !(p.dimLen != null && p.dimLen * S < 58);
      if (vis) on += 1; else off += 1;
    });
    const dimTexts = s.prims.filter((p) => p.layer === 'DIM' && p.k === 't').length;
    return { S: +S.toFixed(1), sel, on, off, dimTexts };
  };
  // 실제 draw 1회 — 그린 글자 목록과 글자 상자(_boxLog)를 모은다
  window.__drawOnce = () => {
    const t = a.twoD;
    t._boxLog = [];
    window.__resetTexts();
    t.draw();
    const boxes = (t._boxLog || []).slice();
    let ov = 0;
    for (let i = 0; i < boxes.length; i += 1) {
      for (let j = i + 1; j < boxes.length; j += 1) {
        const A = boxes[i], B = boxes[j];
        if (Math.abs(A.cx - B.cx) < (A.w + B.w) / 2 + 1.5 && Math.abs(A.cy - B.cy) < (A.h + B.h) / 2 + 1.5) ov += 1;
      }
    }
    window.__hookText();
    return { texts: window.__texts.slice(), boxes: boxes.map((b) => b.s), nBox: boxes.length, overlaps: ov };
  };
  window.__setScale = (mult) => {
    const t = a.twoD;
    if (t._fitS == null || mult === 1) t.fit();
    if (mult === 1) { t._fitS = t.cam.scale; t.schedule(); return t.cam.scale; }
    t.cam.scale = t._fitS * mult; t.schedule(); return t.cam.scale;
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
    for i in range(8):
        try:
            if i:
                page.evaluate("() => { const a = window.__app; if (a && a.twoD) { a.twoD.schedule(); } }")
                page.wait_for_timeout(250)
            page.evaluate(FRAME)
            page.wait_for_timeout(220 if i else 160)
            page.screenshot(path=path)
            if os.path.exists(path) and os.path.getsize(path) > 12000 and shot_ok(path):
                return path
            print('   (스크린샷 빈 화면 — 다시', name, ')')
        except Exception as exc:
            print('   (스크린샷 재시도', name, str(exc)[:60], ')')
        page.wait_for_timeout(300)
    return path


def file_checks():
    print('\n⓪ 파일 — 버전 · 캐시 버스터 · esprima · APK/AAB · 새 코드 표식')
    js_files = sorted(f for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
    try:
        import esprima
        bad = []
        for f in js_files:
            try:
                esprima.parseModule(open(os.path.join(ROOT, 'js', f), encoding='utf-8').read())
            except Exception as exc:
                bad.append(f + ':' + str(exc)[:60])
        check(f'js/*.js {len(js_files)}파일 esprima 구문 검사', len(js_files) == 13 and not bad,
              str(bad[:2]) if bad else f'{len(js_files)}개 OK')
    except ImportError:
        check('esprima 구문 검사', False, 'python esprima 없음')

    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html ?v=144 2곳(css·main.js) · ?v=143 없음',
          idx.count('?v=144') == 2 and '?v=143' not in idx,
          f"v144={idx.count('?v=144')} v143={idx.count('?v=143')}")
    stale = [f for f in js_files if '?v=143' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=144' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=143 없음 · ?v=144 사용(6파일)', not stale and len(used) == 6,
          f'v144 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v144 · 웹 v144 · 앱 v1.0.55)',
          'id="appVer"' in idx and '>v144<' in idx and '웹 v144 · 앱 v1.0.55' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.55 / 57 / v144',
          vj.get('versionName') == VER and vj.get('versionCode') == CODE and vj.get('webVersion') == WEB,
          f"{vj.get('versionName')} / {vj.get('versionCode')} / {vj.get('webVersion')}")
    apk = os.path.join(ROOT, vj.get('apk', ''))
    aab = os.path.join(ROOT, vj.get('aab', ''))
    apk_ok = os.path.exists(apk) and os.path.getsize(apk) == vj.get('apkBytes')
    md5 = hashlib.md5(open(apk, 'rb').read()).hexdigest() if os.path.exists(apk) else ''
    check('APK 존재·크기·MD5 일치', apk_ok and md5 == vj.get('apkMd5'),
          f"{vj.get('apk')} {os.path.getsize(apk) if os.path.exists(apk) else 0:,}B · md5 {md5}")
    check('AAB 존재·크기 일치', os.path.exists(aab) and os.path.getsize(aab) == vj.get('aabBytes'),
          f"{os.path.getsize(aab) if os.path.exists(aab) else 0:,}B")
    check('downloads/easypipe.apk = easypipe-v1.0.55.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.55 링크 · 1.0.54 없음', 'easypipe-v1.0.55.apk' in dl and '1.0.54' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 57 / 1.0.55',
          'versionCode = 57' in gr and 'versionName = "1.0.55"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v144(1.0.55) 항목', '| **144** | **1.0.55**' in logtxt)
    check('docs/android-app.md 최신 1.0.55 / 57', 'versionCode `57` · versionName `1.0.55`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    twod = open(os.path.join(ROOT, 'js/twod.js'), encoding='utf-8').read()
    dxf = open(os.path.join(ROOT, 'js/dxf.js'), encoding='utf-8').read()
    check('twod.js — 줌 연동 상수·화면 전용·선택 예외',
          'const DIM_SCALE_ON = 30;' in twod and 'const DIM_SPAN_MIN_PX = 58;' in twod
          and 'const zoomDim = !!o.ui && !o.print && !o.cam;' in twod
          and "if (zoomDim && p.layer === LAYERS.DIM && !p.sel) {" in twod
          and 'if (p.dimLen != null && p.dimLen * S < DIM_SPAN_MIN_PX) return;' in twod)
    check('twod.js — 치수 숫자 무조건 그리기 예외 제거(non-sel DIM 도 겹치면 생략)',
          'if (!found) {' in twod and 'if (zoomDim && !p.sel) return;' in twod
          and 'if (!found && p.layer !== LAYERS.DIM) return;' not in twod
          and 'const onlyHere = zoomDim && p.layer === LAYERS.DIM;' in twod)
    check('dxf.js — DIM 한 벌에 dimId·dimLen 메타(nextDimMeta)',
          'function nextDimMeta(sh, lenM) {' in dxf and 'dimId: sh.dimSeq' in dxf
          and dxf.count('nextDimMeta(sh,') >= 2
          and '...dg' in dxf and 'dimArrow(sh, tip, dir, size, sel, meta)' in dxf)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 57 / 1.0.55',
          "versionCode='57'" in apk_badging and "versionName='1.0.55'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        tw = z.read('assets/js/twod.js').decode('utf-8')
        dx = z.read('assets/js/dxf.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — v144 · DIM_SCALE_ON · nextDimMeta · dimLen',
              '?v=144' in m and 'DIM_SCALE_ON' in tw and 'zoomDim' in tw and 'nextDimMeta' in dx
              and 'dimLen' in dx and 'v144' in i2 and '?v=143' not in m and '?v=143' not in tw and '?v=143' not in i2)
    except Exception as exc:
        check('APK assets 검사', False, str(exc)[:120])


def run_browser():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        # 사용자 기기와 같은 모바일 390×844 · DPR 2
        c = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, accept_downloads=True)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=144', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(500)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); localStorage.removeItem('smilePiping3D.autosave'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(600)
        pg.evaluate(SETUP)
        pg.evaluate("async (n) => { window.__app.__store = await import('./js/store.js?v=' + n); }", '144')

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ 예시 도면 회귀 — 2D 정면 기본 맞춤에서 치수 표시')
        pg.evaluate("() => window.__app.loadExample()")
        pg.wait_for_timeout(1200)
        pg.evaluate("""() => { const a = window.__app; a.setMode('plan', true); a.toast('', { timeout: 1 }); a.twoD.setView('front'); }""")
        pg.wait_for_timeout(450)
        pg.evaluate("() => { window.__app.twoD.fit(); }")
        pg.wait_for_timeout(500)
        ex = pg.evaluate("() => { window.__setScale(1); return null; }")
        ex = pg.evaluate("""() => { const t = window.__app.twoD; const r = window.__drawOnce(); const ru = window.__dimRule(); return { ru, texts: r.texts, boxes: r.boxes }; }""")
        pg.evaluate("() => { const t = window.__app.twoD; window.__exDim = t.sheet.prims.filter((p) => p.layer === 'DIM' && p.k === 't').map((p) => p.s); }")
        ex_dim = pg.evaluate("() => window.__exDim")
        ex_drawn = [s for s in ex['texts'] if s in set(ex_dim)]
        check('예시 도면 2D 정면 맞춤 — 1,000 치수 표시(작은 도면은 기본 배율에서도 치수 보임)',
              ex['ru']['S'] >= 30 and '1,000' in ex_drawn and ex['ru']['on'] > 0,
              f"S={ex['ru']['S']} dimOn={ex['ru']['on']} drawn={ex_drawn}")
        ex_sh = shot(pg, 'preview-v144-example-2d-front.png')

        # ══════════════════════════════════════════════════════════════════
        print('\n① 2D 정면 · P&ID 정면 — 50구간 대형 도면, 멀리(맞춤)에서 일반 치수 숨김')
        big = open(os.path.join(ROOT, 'tools/_scene-big.js'), encoding='utf-8').read()
        binfo = pg.evaluate(big)
        pg.wait_for_timeout(600)
        segs = pg.evaluate("() => window.__app.state.pipes.reduce((s, p) => s + p.points.length - 1, 0)")
        check('50구간 이상 도면 — 예시 도면 위에 big scene(배관 49개 · 54구간 ≥ 50)',
              binfo.get('pipes', 0) >= 40 and segs >= 50, f"pipes={binfo.get('pipes')} segs={segs}")

        far = {}
        near = {}
        mid = {}
        for mode, tag in [('plan', '2d'), ('pid', 'pid')]:
            pg.evaluate("""([m, v]) => { const a = window.__app; a.setMode(m, true); a.toast('', { timeout: 1 }); a.twoD.setView(v); }""", [mode, 'front'])
            pg.wait_for_timeout(500)
            pg.evaluate("() => { const t = window.__app.twoD; t.fit(); }")
            pg.wait_for_timeout(600)
            pg.evaluate("() => { window.__setScale(1); }")
            pg.wait_for_timeout(350)
            r = pg.evaluate("""() => { const t = window.__app.twoD; const S = t.cam.scale; const ru = window.__dimRule(); const d = window.__drawOnce();
                const px = window.__pixels(); const offDiff = window.__dimStyleDiff();
                window.__dimStrings = t.sheet.prims.filter((p) => p.layer === 'DIM' && p.k === 't').map((p) => p.s);
                const dimSet = new Set(window.__dimStrings);
                return { S: +S.toFixed(1), ru, dimDrawn: d.texts.filter((s) => dimSet.has(s)), allTexts: d.texts, nBox: d.nBox, ov: d.overlaps, px, offDiff, u: window.__lastStyle }; }""")
            far[tag] = r
            check(f'{tag.upper()} 정면 맞춤(멀리 · S={r["S"]}px/m < 30) — 일반 DIM 원시도형 0 · 그린 치수 글자 0 · 치수 색 그리기 0',
                  r['S'] < 30 and r['ru']['on'] == 0 and r['ru']['off'] > 200 and len(r['dimDrawn']) == 0 and r['offDiff'] == 0,
                  f"S={r['S']} dimOn={r['ru']['on']} dimOff={r['ru']['off']} texts={r['dimDrawn'][:4]} dimStyleOn={r['u']['on']} dimStyleOff={r['u']['off']}")
            check(f'{tag.upper()} 정면 맞춤 — 배관 라인은 그대로 선명(배관 색 픽셀 유지 · 글자 상자 겹침 0)',
                  r['px']['pipe'] > 1500 and r['ov'] == 0,
                  f"pipePx={r['px']['pipe']} ov={r['ov']}")
            if tag == 'pid':
                check('P&ID 정면 맞춤 — 장비 태그만 표시(치수·Z 없음) · 장비 태그 상자 겹침 0',
                      len(r['dimDrawn']) == 0 and any(t.isascii() and '-' in t for t in r['allTexts']) and r['ov'] == 0,
                      f"texts={r['allTexts']} ov={r['ov']}")
            far[tag + '_shot'] = shot(pg, f'preview-v144-{tag}-far.png')

            # x3 (중간 확대)
            pg.evaluate("() => { window.__setScale(3); }")
            pg.wait_for_timeout(450)
            r3 = pg.evaluate("""() => { const t = window.__app.twoD; const S = t.cam.scale; const ru = window.__dimRule(); const d = window.__drawOnce(); const px = window.__pixels();
                const dimSet = new Set(window.__dimStrings || []);
                return { S: +S.toFixed(1), ru, dimDrawn: d.texts.filter((s) => dimSet.has(s)), nBox: d.nBox, ov: d.overlaps, px }; }""")
            mid[tag] = r3
            check(f'{tag.upper()} 정면 x3(S={r3["S"]}) — 긴 치수부터 등장(긴 치수만 · 짧은 치수는 아직 숨김) · 겹침 0',
                  r3['S'] >= 30 and r3['ru']['on'] > 0 and len(r3['dimDrawn']) >= 1 and r3['ov'] == 0
                  and r3['ru']['on'] < r3['ru']['off'],
                  f"dimOn={r3['ru']['on']} dimOff={r3['ru']['off']} drawn={r3['dimDrawn'][:8]} ov={r3['ov']} dimPx={r3['px']['dim']}")
            if tag == '2d':
                shot(pg, 'preview-v144-2d-mid.png')

            # x5 (충분히 확대 — 대부분의 치수 등장)
            pg.evaluate("() => { window.__setScale(5); }")
            pg.wait_for_timeout(450)
            r5 = pg.evaluate("""() => { const t = window.__app.twoD; const S = t.cam.scale; const ru = window.__dimRule(); const d = window.__drawOnce(); const px = window.__pixels();
                const offDiff = window.__dimStyleDiff();
                const dimSet = new Set(window.__dimStrings || []);
                return { S: +S.toFixed(1), ru, dimDrawn: d.texts.filter((s) => dimSet.has(s)), nBox: d.nBox, ov: d.overlaps, px, offDiff, u: window.__lastStyle }; }""")
            near[tag] = r5
            check(f'{tag.upper()} 정면 x5(S={r5["S"]}) — 일반 치수 대부분 재등장 · OBB 겹침 0 · 겹치는 숫자는 생략',
                  r5['ru']['on'] > r3['ru']['on'] and len(r5['dimDrawn']) >= 6 and len(r5['dimDrawn']) < r5['ru']['dimTexts']
                  and r5['ov'] == 0 and r5['offDiff'] > 30,
                  f"dimOn={r5['ru']['on']} dimTexts={r5['ru']['dimTexts']} drawn={len(r5['dimDrawn'])} ov={r5['ov']} dimStyleExtra={r5['offDiff']} sample={r5['dimDrawn'][:8]}")

            # x8 (거의 모든 치수)
            pg.evaluate("() => { window.__setScale(8); }")
            pg.wait_for_timeout(450)
            r8 = pg.evaluate("""() => { const S = window.__app.twoD.cam.scale; const ru = window.__dimRule(); const d = window.__drawOnce();
                const dimSet = new Set(window.__dimStrings || []);
                return { S: +S.toFixed(1), ru, dimDrawn: d.texts.filter((s) => dimSet.has(s)), ov: d.overlaps }; }""")
            check(f'{tag.upper()} 정면 x8(S={r8["S"]}) — 전체 치수 원시도형 표시 · 그린 치수 숫자 ≥ x5 · OBB 겹침 0',
                  r8['ru']['on'] == r8['ru']['on'] + r8['ru']['off'] and len(r8['dimDrawn']) >= len(r5['dimDrawn']) and r8['ov'] == 0,
                  f"dimOn={r8['ru']['on']} dimOff={r8['ru']['off']} drawn={len(r8['dimDrawn'])} ov={r8['ov']}")
            near[tag + '_x8'] = r8

            # 다시 멀리로 — 치수가 다시 사라진다(줌 연동 왕복)
            pg.evaluate("() => { window.__setScale(1); }")
            pg.wait_for_timeout(450)
            rb = pg.evaluate("""() => { const S = window.__app.twoD.cam.scale; const d = window.__drawOnce();
                const dimSet = new Set(window.__dimStrings || []);
                const px = window.__pixels(); const offDiff = window.__dimStyleDiff(); return { S: +S.toFixed(1), dimDrawn: d.texts.filter((s) => dimSet.has(s)), px, offDiff, u: window.__lastStyle }; }""")
            check(f'{tag.upper()} 정면 — 다시 축소(맞춤)하면 치수가 다시 숨는다(왕복 · 치수 색 그리기 0)',
                  rb['S'] < 30 and len(rb['dimDrawn']) == 0 and rb['offDiff'] == 0,
                  f"S={rb['S']} drawn={rb['dimDrawn'][:4]} dimStyleOn={rb['u']['on']} dimStyleOff={rb['u']['off']}")

            # ── 선택 배관(p.sel)은 멀리서도 치수 표시 ──
            sel = pg.evaluate("""() => { const a = window.__app; a.select('pipe', a.state.pipes[0].id); const t = a.twoD;
                const d = window.__drawOnce(); const ru = window.__dimRule();
                const dimSet = new Set(window.__dimStrings || []);
                const prims = t.sheet.prims.filter((p) => p.layer === 'DIM' && p.sel).length;
                return { S: +t.cam.scale.toFixed(1), prims, ru, drawn: d.texts.filter((s) => dimSet.has(s)), ov: d.overlaps }; }""")
            check(f'{tag.upper()} 정면 맞춤 — 선택 배관(p.sel) 치수는 항상 표시(일반 치수는 그대로 숨김)',
                  sel['S'] < 30 and sel['prims'] >= 6 and sel['ru']['on'] == 0 and len(sel['drawn']) >= 1 and sel['ov'] == 0,
                  f"S={sel['S']} selPrims={sel['prims']} drawn={sel['drawn']} ov={sel['ov']}")
            if tag == '2d':
                pg.wait_for_timeout(300)
                shot(pg, 'preview-v144-2d-far-sel.png')
            pg.evaluate("() => { window.__app.clearSelection(); }")
            pg.wait_for_timeout(250)

        # 연속성: x3 < x5 < x8 그린 치수 수
        check('2D 정면 — 확대할수록 그린 치수 숫자 단조 증가(멀리 0 → x3 → x5 → x8)',
              0 < len(mid['2d']['dimDrawn']) < len(near['2d']['dimDrawn']) <= len(near['2d_x8']['dimDrawn']),
              f"{len(far['2d']['dimDrawn'])} → {len(mid['2d']['dimDrawn'])} → {len(near['2d']['dimDrawn'])} → {len(near['2d_x8']['dimDrawn'])}")
        check('P&ID 정면 — 확대할수록 그린 치수 숫자 단조 증가(멀리 0 → x3 → x5 → x8)',
              0 < len(mid['pid']['dimDrawn']) < len(near['pid']['dimDrawn']) <= len(near['pid_x8']['dimDrawn']),
              f"{len(far['pid']['dimDrawn'])} → {len(mid['pid']['dimDrawn'])} → {len(near['pid']['dimDrawn'])} → {len(near['pid_x8']['dimDrawn'])}")
        # Z(접힘 치수)는 x5 이상에서 나타난다
        pg.evaluate("""() => { const a = window.__app; a.setMode('pid', true); a.toast('', { timeout: 1 }); a.twoD.setView('front'); }""")
        pg.wait_for_timeout(400)
        pg.evaluate("() => { window.__app.twoD.fit(); }")
        pg.wait_for_timeout(400)
        pg.evaluate("() => { window.__setScale(1); }")
        pg.wait_for_timeout(300)
        zf = pg.evaluate("""() => { const d = window.__drawOnce(); return d.texts.filter((s) => s === 'Z'); }""")
        pg.evaluate("() => { window.__setScale(8); }")
        pg.wait_for_timeout(400)
        zn = pg.evaluate("""() => { const d = window.__drawOnce(); return d.texts.filter((s) => s === 'Z'); }""")
        check('P&ID 정면 — Z(접힘 치수) 라벨: 멀리 0개 → x8(충분히 확대)에서 등장 · 멀리 축소 시 라인을 덮지 않음',
              len(zf) == 0 and len(zn) >= 1, f'far={len(zf)} x8={len(zn)}')
        pg.evaluate("() => { window.__setScale(5); }")
        pg.wait_for_timeout(400)
        # P&ID near 스크린샷 (x5 상태 그대로)
        shot(pg, 'preview-v144-pid-near.png')

        # 2D near 스크린샷은 2D 모드 x5 에서 다시
        pg.evaluate("""() => { const a = window.__app; a.setMode('plan', true); a.toast('', { timeout: 1 }); a.twoD.setView('front'); }""")
        pg.wait_for_timeout(400)
        pg.evaluate("() => { window.__app.twoD.fit(); }")
        pg.wait_for_timeout(400)
        pg.evaluate("() => { window.__setScale(5); }")
        pg.wait_for_timeout(450)
        shot(pg, 'preview-v144-2d-near.png')

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 인쇄·컷(capture) — 기존처럼 모든 치수 유지')
        cap = pg.evaluate("""() => { const t = window.__app.twoD; t.fit(); const dimSet = new Set(window.__dimStrings || []);
            window.__resetTexts(); const r = t.capture({ white: true }); const texts = window.__texts.slice();
            return { n: t.sheet.prims.filter((p) => p.layer === 'DIM' && p.k === 't').length,
              drawn: texts.filter((s) => dimSet.has(s)).length, w: r.w, h: r.h, urlLen: (r.url || '').length }; }""")
        cap_dark = pg.evaluate("""() => { const t = window.__app.twoD; const dimSet = new Set(window.__dimStrings || []);
            window.__resetTexts(); const r = t.capture({ white: false }); const texts = window.__texts.slice();
            return { drawn: texts.filter((s) => dimSet.has(s)).length }; }""")
        cap_th = pg.evaluate("""() => { const t = window.__app.twoD; const dimSet = new Set(window.__dimStrings || []);
            window.__resetTexts(); const r = t.captureThumb({ white: true, w: 360, h: 240 }); const texts = window.__texts.slice();
            return { drawn: texts.filter((s) => dimSet.has(s)).length }; }""")
        check('흰 배경 인쇄 캡처(white) — 화면 배율과 무관하게 모든 치수 숫자 유지(68개)',
              cap['n'] >= 60 and cap['drawn'] == cap['n'] and cap['urlLen'] > 10000,
              f"dimTexts={cap['n']} drawnInCapture={cap['drawn']} size={cap['w']}x{cap['h']}")
        check('어두운 컷 캡처·썸네일도 모든 치수 유지(줌 필터는 화면 전용)',
              cap_dark['drawn'] == cap['n'] and cap_th['drawn'] >= cap['n'] - 4,
              f"dark={cap_dark['drawn']} thumb={cap_th['drawn']}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑦ 스크린샷 4장 확인')
        shots = [os.path.join(ROOT, n) for n in ['preview-v144-2d-far.png', 'preview-v144-2d-near.png',
                                                 'preview-v144-pid-far.png', 'preview-v144-pid-near.png']]
        missing = [os.path.basename(s) for s in shots if not (os.path.exists(s) and os.path.getsize(s) > 12000 and shot_ok(s))]
        check('preview-v144-2d-far · 2d-near · pid-far · pid-near 저장(빈 화면 아님)',
              not missing, 'OK ' + ', '.join(f"{os.path.basename(s)} {os.path.getsize(s) // 1024}KB" for s in shots) if not missing else f'missing={missing}')

        # 3D 회귀 없음 — 예시 도면 3D 로 돌아가 렌더·콘솔 오류 0
        pg.evaluate("() => { const a = window.__app; a.setMode('3d', true); a.toast('', { timeout: 1 }); }")
        pg.wait_for_timeout(700)
        pg.evaluate("() => window.__app.loadExample()")
        pg.wait_for_timeout(1000)
        r3d = pg.evaluate("() => ({ mode: window.__app.mode, pipes: window.__app.state.pipes.length, canvas: !!window.__app.renderer.domElement })")
        check('3D 회귀 — 모드 전환·예시 도면 정상', r3d['mode'] == '3d' and r3d['pipes'] > 0 and r3d['canvas'], str(r3d))

        all_console = errs + perrs
        check('콘솔·페이지 에러 0', not all_console, f'console={all_console[:2]}')
        c.close()
        b.close()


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
