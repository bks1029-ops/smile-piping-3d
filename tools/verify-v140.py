#!/usr/bin/env python3
"""이지배관 v140(v1.0.51 · versionCode 53) 검증 — 2D·CAD 뷰 다듬기 배포.

  ⓪ 파일: js 13파일 esprima · index `?v=140` 2곳(`?v=139` 0) · js 6파일 `?v=140` · #appVer v140 ·
       version.json 1.0.51/53/v140 · APK 크기·MD5 · AAB 크기 · download.html v1.0.51 · gradle 53/1.0.51 ·
       version-log v140 · docs/android-app.md · 새 코드 표식(equipXZSize · sideSpot · recoverAfterPrint · collapseQ …)
  ① 📐 CAD 뷰 → 2D·P&ID 5보기 밝은 도면 바탕(#f4f6f9) + 어두운 선 · 2D 도구 바 `📐 CAD` 토글 · 다크 복귀 · 3D 버튼 동기화
  ② 컷 썸네일 = PNG 원본 축소본(비율·내용 일치) · PNG 하단 푸터 띠·축척기 안쪽 · 도면 위/아래 여백 균형
  ③ 📤 DXF 내보내기 — 실제 클릭 다운로드(2D 측면·P&ID) · 안내 토스트 · 실패 시 대체 안내 창 · A4 인쇄 후 복귀(recoverAfterPrint)
  ④ 정면·측면 직교 치수(축 먼저 `Z 500`·`X 1,000`) · 바닥선 띠 회피 · 측면 MASK 없음(펌프 원 호 연속) ·
       단면 기호 벌림 · safe rect(상단 토스트·하단 바) 10보기
  ⑤ 🧲 맞춤 먼 거리 판정 — 500mm 옮긴 뒤 "60mm 안에 …" · 원래 자리 "이미 … 맞아 있습니다" 유지 ·
       수직 이동 때 플랜지가 딸려오지 않음
  ⑥ #48293 장비 복제 — 큰 사각 탱크(2.4×1.8)·90° 회전 탱크·저장탱크·붙여넣기 모두 겹침 0 · 바로 옆(여유 0.4m)
  ⑦ 스크린샷 — preview-v140-2d-cad-light.png · preview-v140-2d-side.png · preview-v140-2d-front.png ·
       preview-v140-pid-side.png · preview-v140-print-cut.png · preview-v140-cad-dark-2d.png · preview-v140-dup-tank.png
  ⑧ 콘솔·페이지 에러 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v140.py
"""
import base64
import functools
import hashlib
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8991
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.51'
CODE = 53
WEB = 'v140'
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
async () => {
  const a = window.__app;
  const S = await import('./js/store.js?v=140');
  a.__store = S;
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  a.__clear = () => {
    a.focusView = null;
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.lastDirV = null;
    a.lastAdded = null; a.undoStack = [];
    a.magnetSnap = true;
    try { a.closeHandDim(); } catch (e) {}
    a.rebuild();
  };
  a.__look = (cx, cy, cz, tx, ty, tz) => {
    a.camAnim = null;
    a.camera.position.set(cx, cy, cz);
    a.controls.target.set(tx, ty, tz);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    if (a.renderer && a.scene) a.renderer.render(a.scene, a.camera);
  };
  a.__select = (id) => { a.select('equipment', id); a.propsGuardUntil = 0; a.propsGhostUntil = 0; return true; };
  a.__selectPipe = (id) => { a.select('pipe', id); a.propsGuardUntil = 0; a.propsGhostUntil = 0; return true; };
  a.__toast = () => (document.querySelector('#toastHost .toast') || {}).textContent || '';
  a.__state = () => ({
    toast: a.__toast(),
    mode: a.mode, cadView: !!a.cadView,
    pipes: a.state.pipes.map((p) => ({ id: p.id, name: p.name, points: p.points.map((q) => ({ ...q })) })),
    eq: a.state.equipment.map((e) => ({ id: e.id, name: e.name, type: e.type, x: e.x, y: e.y, z: e.z, w: e.w, d: e.d, h: e.h, rot: e.rot || 0 })),
  });
  a.__canvasStats = () => {
    const cv = document.querySelector('#canvas2d');
    const g = cv.getContext('2d');
    const w = cv.width, h = cv.height;
    const bg = Array.from(g.getImageData(4, 4, 1, 1).data).slice(0, 3);
    const im = g.getImageData(0, 0, w, h).data;
    let dark = 0, light = 0, n = 0;
    for (let y = 0; y < h; y += 4) for (let x = 0; x < w; x += 4) {
      const i = (y * w + x) * 4; const l = (im[i] + im[i + 1] + im[i + 2]) / 3; n += 1;
      if (l < 80) dark += 1;
      if (l > 150) light += 1;
    }
    return { bg, dark, light, n, dpr: window.devicePixelRatio || 1 };
  };
  a.__imgStats = (url) => new Promise((res) => {
    const im = new Image();
    im.onload = () => {
      const w = 360, h = Math.max(1, Math.round(w * im.naturalHeight / im.naturalWidth));
      const c = document.createElement('canvas'); c.width = w; c.height = h;
      const g = c.getContext('2d'); g.drawImage(im, 0, 0, w, h);
      const d = g.getImageData(0, 0, w, h).data;
      let s = 0, darkN = 0;
      for (let i = 0; i < d.length; i += 4) { const l = (d[i] + d[i + 1] + d[i + 2]) / 3; s += l; if (l < 128) darkN += 1; }
      res({ w: im.naturalWidth, h: im.naturalHeight, ww: w, hh: h, avgLum: s / (d.length / 4), dark: darkN });
    };
    im.onerror = () => res(null);
    im.src = url;
  });
  return true;
}
"""
FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def shot(page, name, full=False):
    path = os.path.join(ROOT, name)
    for i in range(6):
        try:
            page.evaluate(FRAME)
            page.wait_for_timeout(380 if i else 240)
            page.screenshot(path=path)
            if os.path.exists(path) and os.path.getsize(path) > 15000:
                return path
        except Exception as exc:
            print('   (스크린샷 재시도', name, str(exc)[:60], ')')
        page.wait_for_timeout(400)
    return path


def file_checks():
    print('\n⓪ 파일 — 버전 · 캐시 버스터 · esprima · APK/AAB · 원본')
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
    check('index.html ?v=140 2곳(css·main.js) · ?v=139 없음',
          idx.count('?v=140') == 2 and '?v=139' not in idx,
          f"v140={idx.count('?v=140')} v139={idx.count('?v=139')}")
    stale = [f for f in js_files if '?v=139' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=140' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=139 없음 · ?v=140 사용(6파일)', not stale and len(used) == 6,
          f'v140 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v140 · 웹 v140 · 앱 v1.0.51)',
          'id="appVer"' in idx and '>v140<' in idx and '웹 v140 · 앱 v1.0.51' in idx)
    check('index.html — 2D 도구 바에 #twoCadView 토글 버튼', 'id="twoCadView"' in idx and '📐<span class="two-long"> CAD</span>' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.51 / 53 / v140',
          vj.get('versionName') == VER and vj.get('versionCode') == CODE and vj.get('webVersion') == WEB,
          f"{vj.get('versionName')} / {vj.get('versionCode')} / {vj.get('webVersion')}")
    apk = os.path.join(ROOT, vj.get('apk', ''))
    aab = os.path.join(ROOT, vj.get('aab', ''))
    apk_ok = os.path.exists(apk) and os.path.getsize(apk) == vj.get('apkBytes')
    md5 = hashlib.md5(open(apk, 'rb').read()).hexdigest() if os.path.exists(apk) else ''
    check('APK 존재·크기·MD5 일치',
          apk_ok and md5 == vj.get('apkMd5'),
          f"{vj.get('apk')} {os.path.getsize(apk) if os.path.exists(apk) else 0:,}B · md5 {md5}")
    check('AAB 존재·크기 일치', os.path.exists(aab) and os.path.getsize(aab) == vj.get('aabBytes'),
          f"{os.path.getsize(aab) if os.path.exists(aab) else 0:,}B")
    check('downloads/easypipe.apk = easypipe-v1.0.51.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk'))
          and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.51 링크 · 1.0.50 없음', 'easypipe-v1.0.51.apk' in dl and '1.0.50' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 53 / 1.0.51',
          'versionCode = 53' in gr and 'versionName = "1.0.51"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v140(1.0.51) 항목', '| **140** | **1.0.51**' in logtxt)
    check('docs/android-app.md 최신 1.0.51 / 53', 'versionCode `53` · versionName `1.0.51`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    main = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    twod = open(os.path.join(ROOT, 'js/twod.js'), encoding='utf-8').read()
    dxf = open(os.path.join(ROOT, 'js/dxf.js'), encoding='utf-8').read()
    check('twod.js — CAD 팔레트(#f4f6f9) · draw() cad/dark 전환 · capture 테마 cad',
          "cad: {" in twod and "bg: '#f4f6f9'" in twod
          and "theme: this.app.cadView ? 'cad' : 'dark'" in twod
          and "white ? 'paper' : (this.app.cadView ? 'cad' : 'dark')" in twod)
    check('twod.js — usable() 상단 토스트 여백 · 하단 바 +16 · capture footer 띠(축척기 by=ty+30)',
          "toastHost.querySelectorAll('.toast')" in twod and 'vq.bottom - q.top + 16' in twod
          and 'const bx = m + 18, by = ty + 30;' in twod and 'ctx.lineTo(tx, ty);' in twod
          and 'const b = this.sheetBounds(sheet);' in twod)
    check('main.js — 2D CAD 토글(#twoCadView) · setCadView 2D 재그리기 · applyCadView 버튼 동기화',
          "on('#twoCadView', 'click', () => this.setCadView(!this.cadView))" in main
          and "if (this.twoD) { this.twoD.schedule(); }" in main
          and "const c2 = $('#twoCadView');" in main)
    check('main.js — 컷 썸네일 = PNG 원본 축소(makeThumb 공통) · canVecThumb 제거',
          'canVecThumb' not in main and "this.makeThumb(cap.url, cap.white).then((t) => {" in main
          and '썸네일 = 원본 PNG의 축소본' in main)
    check('main.js — DXF 내보내기 안전화(saveDxfFile · showDxfFallback · 토스트 먼저)',
          'saveDxfFile(name, txt)' in main and 'showDxfFallback(' in main
          and 'DXF Blob 내려받기 실패' in main and 'DXF 내보내기 실패' in main)
    check('main.js — A4 인쇄 복귀 보장(doPrint 재진입 가드 · recoverAfterPrint · beforeprint/afterprint)',
          "window.addEventListener('afterprint', () => this.recoverAfterPrint());" in main
          and "window.addEventListener('beforeprint'" in main and 'recoverAfterPrint()' in main
          and 'this.printing = true;' in main and 'this._printWatch = setTimeout' in main)
    check('main.js — 🧲 맞춤 먼 거리 판정(ALREADY=0.005 · d > ALREADY return) · 축 방향 부속만 따라옴(alongMove)',
          'const ALREADY = 0.005;' in main and 'if (d > ALREADY) return;' in main
          and 'const alongMove = faces.some(' in main and 'if (!alongMove) return null;' in main)
    check('main.js — #48293 장비 복제 겹침 해결(equipXZSize · sideSpot · duplicateSelected/pasteSpot 공통)',
          'equipXZSize(spec) {' in main and 'sideSpot(src, anchor)' in main
          and 'const spot = this.sideSpot(spec, spec);' in main
          and 'return this.sideSpot(src, anchor);' in main)
    check('dxf.js — 접힘 치수 나중에(collapseQ · pushCollapsedDim) · 바닥선 띠 회피 · 축 먼저(Z 500) · 펼친 기호 MASK 없음',
          'o.collapseQ = [];' in dxf and 'function pushCollapsedDim(' in dxf
          and 'if (floorView && box.y0 - 0.02 < 0.075' in dxf
          and 'const axH = 0.076;' in dxf and 'if (o.mask !== false && !o.anchor) {' in dxf
          and 'rMax * 2.8' in dxf)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 53 / 1.0.51',
          "versionCode='53'" in apk_badging and "versionName='1.0.51'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — main.js ?v=140 · twoCadView · index v140',
              '?v=140' in m and 'twoCadView' in m and 'v140' in i2 and '?v=139' not in m)
    except Exception as exc:
        check('APK assets 확인', False, str(exc)[:80])

    for nm in ['preview-v140-2d-cad-light.png', 'preview-v140-2d-side.png', 'preview-v140-2d-front.png',
               'preview-v140-pid-side.png', 'preview-v140-print-cut.png', 'preview-v140-cad-dark-2d.png',
               'preview-v140-dup-tank.png']:
        p = os.path.join(ROOT, nm)
        check(f'스크린샷 {nm} 존재', os.path.exists(p) and os.path.getsize(p) > 15000,
              f"{os.path.getsize(p) if os.path.exists(p) else 0:,}B")




def canvas_stats(pg):
    cs = None
    for _ in range(8):
        pg.evaluate(FRAME)
        cs = pg.evaluate('() => window.__app.__canvasStats()')
        if cs and cs.get('bg') != [0, 0, 0]:
            return cs
        pg.wait_for_timeout(220)
    return cs


def run_browser():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 1536, 'height': 900}, device_scale_factor=1, accept_downloads=True)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=140', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(900)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(800)
        pg.evaluate(SETUP)

        # 예시 도면
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1200)

        # ══════════════════════════════════════════════════════════════════
        print('\n① 📐 CAD 뷰 → 2D·P&ID 5보기 밝은 도면 바탕(#f4f6f9) · 다크 복귀 · 2D 토글')
        st0 = pg.evaluate("() => ({ cad: window.__app.cadView, body: document.body.classList.contains('cad-view') })")
        check('첫 진입 — CAD 뷰 꺼짐(cadView false)', st0['cad'] is False and st0['body'] is False, str(st0))
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(500)
        check('3D에서 📐 CAD 뷰 켜짐', pg.evaluate("() => window.__app.cadView") is True)

        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(500)
        two_btn = pg.evaluate("""() => { const b = document.querySelector('#twoCadView'); const r = b.getBoundingClientRect();
            return { vis: r.width > 4 && r.height > 4, cls: b.className, pressed: b.getAttribute('aria-pressed'),
              barHidden: document.querySelector('#twoBar').hidden }; }""")
        check('2D 도구 바에 📐 CAD 버튼 보임 · 켜짐 상태(active · aria-pressed true)',
              two_btn['vis'] and 'active' in two_btn['cls'] and two_btn['pressed'] == 'true' and not two_btn['barHidden'],
              str(two_btn))

        cad5, dark5 = [], []
        for view in ['top', 'front', 'side', 'iso-l', 'iso-r']:
            pg.locator(f'#twoViews [data-view="{view}"]').click()
            pg.wait_for_timeout(420)
            pg.evaluate(FRAME)
            cs = canvas_stats(pg)
            if not (cs['bg'] == [244, 246, 249] and cs['dark'] > 30):
                cad5.append(f'{view}={cs}')
        check('2D 평면 5보기 — 밝은 도면 바탕 #f4f6f9(244,246,249) + 어두운 선', not cad5,
              cad5[:2] if cad5 else '5/5 OK')

        pg.locator('#modeBar [data-mode="pid"]').click()
        pg.wait_for_timeout(450)
        dark5 = []
        for view in ['top', 'front', 'side', 'iso-l', 'iso-r']:
            pg.locator(f'#twoViews [data-view="{view}"]').click()
            pg.wait_for_timeout(420)
            pg.evaluate(FRAME)
            cs = canvas_stats(pg)
            if not (cs['bg'] == [244, 246, 249] and cs['dark'] > 30):
                dark5.append(f'{view}={cs}')
        check('P&ID 5보기 — 밝은 도면 바탕 #f4f6f9 + 어두운 선', not dark5,
              dark5[:2] if dark5 else '5/5 OK')

        # 2D 도구 바 📐 CAD 로 끄기 → 다크 복귀
        pg.locator('#twoCadView').click()
        pg.wait_for_timeout(420)
        pg.evaluate(FRAME)
        cs_off = canvas_stats(pg)
        off_st = pg.evaluate("() => ({ cad: window.__app.cadView, cls: document.querySelector('#twoCadView').className, body: document.body.classList.contains('cad-view') })")
        check('2D 도구 바 📐 CAD 로 끄면 — 다크 복귀(13,16,20 · 밝은 선) · 버튼 꺼짐',
              cs_off['bg'] == [13, 16, 20] and cs_off['light'] > 30 and off_st['cad'] is False
              and 'active' not in off_st['cls'] and off_st['body'] is False,
              f"bg={cs_off['bg']} light={cs_off['light']} st={off_st}")
        shot(pg, 'preview-v140-cad-dark-2d.png')

        # 다시 켜기(2D 버튼) → P&ID 측면에서도 밝은가 → 3D 버튼 동기화 → 3D에서 끄면 2D도 다크
        pg.locator('#twoCadView').click()
        pg.wait_for_timeout(400)
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(420)
        pg.locator('#twoViews [data-view="top"]').click()
        pg.wait_for_timeout(450)
        cs_on = canvas_stats(pg)
        check('2D 버튼으로 다시 켜기 — 밝은 바탕 복귀', cs_on['bg'] == [244, 246, 249] and cs_on['dark'] > 30, str(cs_on['bg']))
        shot(pg, 'preview-v140-2d-cad-light.png')
        pg.locator('#modeBar [data-mode="3d"]').click()
        pg.wait_for_timeout(450)
        sync3 = pg.evaluate("() => { const b = document.querySelector('#btnCadView'); return { cls: b.className, pressed: b.getAttribute('aria-pressed'), cad: window.__app.cadView }; }")
        check('3D 보기 바 📐 CAD 버튼 — 2D 토글과 동기화(active · aria-pressed true)',
              'active' in sync3['cls'] and sync3['pressed'] == 'true' and sync3['cad'] is True, str(sync3))
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(450)
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(450)
        cs_off2 = canvas_stats(pg)
        check('3D에서 CAD 뷰를 끄면 2D도 다크로 돌아옴', cs_off2['bg'] == [13, 16, 20], str(cs_off2['bg']))

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 정면·측면 직교 치수 · 바닥선 회피 · MASK 없는 펌프 호 · safe rect')
        PINFO = """() => {
          const t = window.__app.twoD; const s = t.sheet;
          const dim = s.prims.filter((p) => p.layer === 'DIM');
          const texts = dim.filter((p) => p.k === 't').map((p) => ({ s: p.s, p: p.p, h: p.h }));
          const bars = dim.filter((p) => p.k === 'l' && !p.thin).map((p) => ({ a: p.a, b: p.b }));
          const dashed = dim.filter((p) => p.k === 'l' && Array.isArray(p.dash)).length;
          const masks = s.prims.filter((p) => p.layer === 'MASK');
          const eqC = s.prims.filter((p) => p.layer === 'EQUIP' && p.k === 'c').map((p) => ({ c: p.c, r: p.r }));
          const fitC = s.prims.filter((p) => p.layer === 'FITTING' && p.k === 'c').map((p) => ({ c: p.c, r: p.r }));
          const pipes = s.prims.filter((p) => p.layer === 'PIPE');
          return { view: t.view, mode: t.mode, texts, bars, masks: masks.length, dashed, eqC, fitC, nPipe: pipes.length };
        }"""
        pg.locator('#twoViews [data-view="front"]').click()
        pg.wait_for_timeout(450)
        pg.evaluate(FRAME)
        fr = pg.evaluate(PINFO)
        zt = next((x for x in fr['texts'] if x['s'] == 'Z'), None)
        n500 = next((x for x in fr['texts'] if x['s'] == '500'), None)
        n1000 = next((x for x in fr['texts'] if x['s'] == '1,000'), None)
        # 접힘 500 Z 막대: 가로 0.36+ , 배관 높이(v=-0.4) 근처, 바닥선 띠(|v|<0.075) 밖
        cbar_f = [x for x in fr['bars'] if abs(x['a'][1] - x['b'][1]) < 1e-6 and abs(abs(x['b'][0] - x['a'][0]) - 0.4357) < 0.06]
        check('2D 정면 — 접힘 치수 `Z 500` 막대가 배관 높이(v≈-0.4)에 있고 바닥선 띠(|v|≤0.075) 밖',
              zt is not None and n500 is not None and n1000 is not None and len(cbar_f) >= 1
              and abs(cbar_f[0]['a'][1] + 0.4) < 0.02 and abs(cbar_f[0]['a'][1]) > 0.075,
              f"bars={fr['bars']} texts={[x['s'] for x in fr['texts']]}")
        check('2D 정면 — 축 글자 `Z` 를 숫자 `500` 앞에 적는다(가로 길이 치수와 구분) · 점선 지시선',
              zt is not None and n500 is not None and zt['p'][0] < n500['p'][0] and fr['dashed'] >= 1
              and zt['h'] >= 0.07,
              f"Z={zt} 500={n500} dashed={fr['dashed']}")
        # 바닥선 띠에 DIM 막대·숫자가 없는지
        band_hits = [x for x in fr['bars'] if (min(x['a'][1], x['b'][1]) < 0.06 and max(x['a'][1], x['b'][1]) > -0.06)]
        check('2D 정면 — 바닥선 띠(v=0 ± 0.06)에 걸리는 치수선 없음', not band_hits, str(band_hits))
        shot(pg, 'preview-v140-2d-front.png')

        pg.locator('#twoViews [data-view="side"]').click()
        pg.wait_for_timeout(450)
        pg.evaluate(FRAME)
        sd = pg.evaluate(PINFO)
        xt = next((x for x in sd['texts'] if x['s'] == 'X'), None)
        s1000 = next((x for x in sd['texts'] if x['s'] == '1,000'), None)
        s500 = next((x for x in sd['texts'] if x['s'] == '500'), None)
        cbar_s = [x for x in sd['bars'] if abs(x['a'][1] - x['b'][1]) < 1e-6 and abs(abs(x['b'][0] - x['a'][0]) - 0.5401) < 0.012]
        check('2D 측면 — 접힘 `X 1,000` 막대가 바닥선·펌프 위(상단, v≈-0.98)에 있음 · 바닥선 띠 밖',
              xt is not None and s1000 is not None and s500 is not None and len(cbar_s) >= 1
              and cbar_s[0]['a'][1] < -0.84 and abs(cbar_s[0]['a'][1]) > 0.075
              and xt['p'][0] < s1000['p'][0],
              f"xt={xt} s1000={s1000} s500={s500} cbar={cbar_s} bars={sd['bars']}")
        band_hits_s = [x for x in sd['bars'] if (min(x['a'][1], x['b'][1]) < 0.06 and max(x['a'][1], x['b'][1]) > -0.06)]
        check('2D 측면 — 바닥선 띠에 걸리는 치수선 없음', not band_hits_s, str(band_hits_s))
        # MASK 없음 → 펌프 원 호 연속(캔버스 픽셀)
        check('2D 측면 — 펼친 단면 기호 3개에 MASK 없음(0) · 펌프 원(R=0.216) 유지', sd['masks'] == 0
              and any(abs(c['r'] - 0.216) < 0.01 for c in sd['eqC']), f"masks={sd['masks']} eqC={sd['eqC']}")
        fitc = sorted([c for c in sd['fitC'] if abs(c['r'] - 0.0826) < 0.005], key=lambda c: c['c'][0])
        seps = []
        for i in range(1, len(fitc)):
            seps.append(round(fitc[i]['c'][0] - fitc[i - 1]['c'][0], 4))
        check('2D 측면 — 단면 기호 3개가 벌려져 서로 겹치지 않음(간격 > 2r=0.165)',
              len(fitc) == 3 and all(s > 0.166 for s in seps), f'seps={seps}')
        arc = pg.evaluate("""() => {
          const app = window.__app; const t = app.twoD; const s = t.sheet;
          const pump = s.prims.find((p) => p.layer === 'EQUIP' && p.k === 'c' && Math.abs(p.r - 0.216) < 0.01);
          if (!pump) return null;
          const cv = document.querySelector('#canvas2d'); const g = cv.getContext('2d');
          const dpr = t.dpr || 1;
          const c = t.toScreen(pump.c[0], pump.c[1]);
          const R = pump.r * t.cam.scale;
          let miss = []; const flags = [];
          for (let deg = 0; deg < 360; deg += 3) {
            const a = deg * Math.PI / 180; let hit = false;
            for (let dr = -2.5; dr <= 2.5; dr += 0.5) {
              const x = Math.round((c[0] + (R + dr) * Math.cos(a)) * dpr), y = Math.round((c[1] + (R + dr) * Math.sin(a)) * dpr);
              if (x < 0 || y < 0 || x >= cv.width || y >= cv.height) continue;
              const d = g.getImageData(x, y, 1, 1).data;
              if (d[2] > 150 && d[2] - d[0] > 25) { hit = true; break; }
            }
            flags.push(hit ? 0 : 1);
            if (!hit) miss.push(deg);
          }
          let run = 0, maxRun = 0; flags.concat(flags).forEach((f, i) => { if (i >= flags.length * 2) return; if (f) { run += 1; if (run > maxRun && run <= flags.length) maxRun = run; } else run = 0; });
          return { miss, R, maxRun: Math.min(maxRun, flags.filter((f) => f).length) };
        }""")
        check('2D 측면 캔버스 — 파란 펌프 원 호가 끊김 없이 그려짐(3° 간격 누락은 다른 선과의 교차점뿐 · 연속 누락 0)',
              arc is not None and arc['maxRun'] <= 1 and len(arc['miss']) <= 10,
              f"miss={arc['miss'][:12] if arc else None} run={arc['maxRun'] if arc else None} R={arc['R'] if arc else None}")
        shot(pg, 'preview-v140-2d-side.png')

        pg.locator('#modeBar [data-mode="pid"]').click()
        pg.wait_for_timeout(420)
        pg.locator('#twoViews [data-view="side"]').click()
        pg.wait_for_timeout(450)
        pg.evaluate(FRAME)
        ps = pg.evaluate(PINFO)
        pbar = [x for x in ps['bars'] if abs(x['a'][1] - x['b'][1]) < 1e-6 and abs(abs(x['b'][0] - x['a'][0]) - 0.54) < 0.08]
        check('P&ID 측면 — `X 1,000` 접힘 막대가 바닥선 띠 밖(상단) · MASK 0 · 바닥선에 안 걸림',
              len(pbar) >= 1 and pbar[0]['a'][1] < -0.84 and ps['masks'] == 0
              and not any(min(x['a'][1], x['b'][1]) < 0.06 and max(x['a'][1], x['b'][1]) > -0.06 for x in ps['bars']),
              f"bars={ps['bars']} masks={ps['masks']}")
        shot(pg, 'preview-v140-pid-side.png')

        # safe rect — 10보기: 보기 전환 토스트(상단 배너)가 도면·치수를 가리지 않는다
        SAFE = """() => {
          const t = window.__app.twoD; const s = t.sheet; const V = t.usable();
          const th = document.querySelector('#toastHost');
          const toast = [...th.querySelectorAll('.toast')].filter((el) => {
            const q = el.getBoundingClientRect(); const st = getComputedStyle(el);
            return st.display !== 'none' && q.height >= 12 && q.width >= 40; }).map((el) => el.getBoundingClientRect());
          const tb = toast.length ? Math.max(...toast.map((q) => q.bottom)) : null;
          const dims = s.prims.filter((p) => p.k === 't' && p.layer === 'DIM').map((p) => t.toScreen(p.p[0], p.p[1]));
          const bb = t.sheetBounds(s);
          const p0 = t.toScreen(bb.min[0], bb.min[1]), p1 = t.toScreen(bb.max[0], bb.max[1]);
          const box = { l: Math.min(p0[0], p1[0]), t: Math.min(p0[1], p1[1]), r: Math.max(p0[0], p1[0]), b: Math.max(p0[1], p1[1]) };
          const vq = document.getElementById('viewport').getBoundingClientRect();
          return { V, vt: vq.top, tb, nDim: dims.length, dimMinY: dims.length ? Math.min(...dims.map((d) => d[1])) : null, box };
        }"""
        safe_bad = []
        safe_seen = 0
        for mode in ['plan', 'pid']:
            pg.locator(f'#modeBar [data-mode="{mode}"]').click()
            pg.wait_for_timeout(400)
            for view in ['top', 'front', 'side', 'iso-l', 'iso-r']:
                pg.locator(f'#twoViews [data-view="{view}"]').click()
                pg.wait_for_timeout(330)
                pg.evaluate(FRAME)
                sf = pg.evaluate(SAFE)
                V = sf['V']
                if sf['tb'] is not None and sf['vt'] + V['y0'] >= sf['tb'] - 2:
                    safe_seen += 1
                bad = (sf['box']['t'] < V['y0'] - 3 or sf['box']['l'] < V['x0'] - 3
                       or sf['box']['r'] > V['x0'] + V['w'] + 3 or sf['box']['b'] > V['y0'] + V['h'] + 3)
                if sf['nDim']:
                    offd = [sf['dimMinY']] if sf['dimMinY'] < V['y0'] - 3 else []
                if bad:
                    safe_bad.append(f'{mode}:{view} V={V} box={sf["box"]} tb={sf["tb"]}')
        check('2D·P&ID 10보기 — 도면(글자 포함) 경계가 safe rect 안(상단 토스트·하단 바 여백 포함)',
              not safe_bad, safe_bad[:2] if safe_bad else '10/10 OK')
        check('보기 전환 토스트가 떠 있는 동안 usable() 위쪽 여백이 토스트 아래를 비운다(10보기 중 확인)',
              safe_seen >= 1, f'토스트 반영 {safe_seen}/10')

        # ══════════════════════════════════════════════════════════════════
        print('\n② 컷 썸네일 = PNG 원본 축소 · PNG 푸터·축척기 안쪽 · 여백 균형')
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(400)
        pg.locator('#twoViews [data-view="top"]').click()
        pg.wait_for_timeout(450)
        pg.locator('#btnExport').click()
        pg.wait_for_timeout(450)
        pg.locator('#ppAdd').click()
        pg.wait_for_timeout(1300)
        cut = pg.evaluate("""async () => {
          const a = window.__app; const c = a.cuts[0];
          if (!c) return null;
          const st = await a.__imgStats(c.thumb);
          const su = await a.__imgStats(c.url);
          const im = document.querySelector('#ppList img[data-id="' + c.id + '"]');
          return { id: c.id, w: c.w, h: c.h, bg: c.bg, urlHead: c.url.slice(0, 22), thumbHead: c.thumb.slice(0, 22),
            st, su, listSrcIsThumb: !!im && im.src === c.thumb, n: a.cuts.length };
        }""")
        check('컷 썸네일 — 저장 PNG 원본을 그대로 줄인 JPEG(360px) · 목록 img 도 그 썸네일',
              cut is not None and cut['urlHead'].startswith('data:image/png') and cut['thumbHead'].startswith('data:image/jpeg')
              and cut['st'] is not None and cut['st']['ww'] == 360 and cut['listSrcIsThumb'],
              str({k: cut[k] for k in ('w', 'h', 'bg', 'thumbHead')}) if cut else 'cut 없음')
        ar_u = cut['su']['w'] / cut['su']['h'] if cut and cut['su'] else 0
        ar_t = cut['st']['w'] / cut['st']['h'] if cut and cut['st'] else 0
        check('썸네일 비율 = PNG 원본 비율(가로세로 비 일치) · 흰 바탕(밝음)',
              cut is not None and abs(ar_u - ar_t) < 0.02 and cut['st']['avgLum'] >= 225 and cut['st']['dark'] > 50,
              f'비율 원본={ar_u:.3f} 썸네일={ar_t:.3f} avgLum={cut["st"]["avgLum"]:.0f} dark={cut["st"]["dark"]}')

        # PNG 파일로 저장해 픽셀 검사 + preview-v140-print-cut.png
        urls = pg.evaluate("() => { const c = window.__app.cuts[0]; return { url: c.url, thumb: c.thumb }; }")
        cut_png = os.path.join(ROOT, 'preview-v140-print-cut.png')
        open(cut_png, 'wb').write(base64.b64decode(urls['url'].split(',', 1)[1]))
        os.makedirs(os.path.join(ROOT, '.temp'), exist_ok=True)
        thumb_jpg = os.path.join(ROOT, '.temp', 'verify-v140-thumb.jpg')
        open(thumb_jpg, 'wb').write(base64.b64decode(urls['thumb'].split(',', 1)[1]))
        try:
            from PIL import Image

            def lum(p):
                r, g, b2 = p[:3]
                return 0.299 * r + 0.587 * g + 0.114 * b2

            im = Image.open(cut_png).convert('RGB')
            IW, IH = im.size
            sc = IW / 1064.0                     # device px / CSS px (capture sc=2 → CSS 폭 ≈ 1064)
            px = im.load()
            # 푸터 띠 윗선(ty CSS = h - 18 - 8 - 74) · 내부 아래 테두리(CSS h-22)
            hcss = IH / sc
            ty = (hcss - 18 - 8 - 74) * sc
            inner_bottom = (hcss - 22) * sc
            # 왼쪽 아래(축척기 영역)의 먹선: 띠 윗선~내부 테두리 사이에서 배경이 흰 간격이 있는지
            dark_rows = []
            for y in range(int(ty) - 2, int(inner_bottom) + 2):
                dk = 0
                for x in range(int(30 * sc), int(240 * sc), 2):
                    if lum(px[x, y]) < 140:
                        dk += 1
                if dk:
                    dark_rows.append(y)
            # 푸터 선(ty)과 내부 테두리(inner_bottom)는 무시 — 축척기 글자 아래~테두리 사이 흰 간격
            text_rows = [y for y in dark_rows if ty + 6 < y < inner_bottom - 6 and not (y > inner_bottom - 8)]
            gap = inner_bottom - (max(text_rows) if text_rows else ty)
            check('컷 PNG — 하단 푸터 띠(구분선 + 표제란·축척기) 안에 배치 · 축척기 글자가 테두리에 닿지 않음(간격 ≥ 12px)',
                  gap >= 12 * sc / 2 * 0.9 and len(text_rows) > 0,
                  f'H={IH} W={IW} ty={ty:.0f} innerBottom={inner_bottom:.0f} textBottom={max(text_rows) if text_rows else None} gap={gap:.0f}px')

            # 도면(위 영역) 위/아래 여백 균형 — 푸터 윗선 위쪽 잉크(프레임·띠 선 제외)
            def ink_rows(y0, y1, x0=30, x1=1000):
                rows = []
                for y in range(int(y0), int(y1)):
                    for x in range(int(x0 * sc / 2 * 2 / 2), int(x1 * sc), 3):
                        if x < IW and lum(px[x, y]) < 110:
                            rows.append(y)
                            break
                return rows
            frame_in_top = 22 * sc
            body_rows = [y for y in range(int(frame_in_top) + 6, int(ty) - 4)
                         if any(lum(px[x, y]) < 110 for x in range(int(30 * sc), int(IW - 160 * sc), 3))]
            if body_rows:
                top_gap = min(body_rows) - frame_in_top
                bot_gap = ty - max(body_rows)
                check('컷 PNG — 도면이 위로 쏠리지 않음(프레임 위 여백 ≈ 푸터 윗선까지 아래 여백, 차이 ≤ 40px)',
                      abs(top_gap - bot_gap) <= 40 * sc / 2,
                      f'topGap={top_gap:.0f} bottomGap={bot_gap:.0f} (sc={sc:.2f})')
            else:
                check('컷 PNG — 도면이 위로 쏠리지 않음(프레임 위 여백 ≈ 푸터 윗선까지 아래 여백, 차이 ≤ 40px)', False, '잉크 없음')

            # 썸네일 vs 원본 구조 일치(잉크 맵 코사인 유사도)
            th = Image.open(thumb_jpg).convert('RGB')
            a_small = im.resize((180, 64), Image.LANCZOS).convert('L')
            b_small = th.resize((180, 64), Image.LANCZOS).convert('L')
            va = [255 - v for v in a_small.getdata()]
            vb = [255 - v for v in b_small.getdata()]
            dot = sum(x * y for x, y in zip(va, vb))
            na = sum(x * x for x in va) ** 0.5
            nb = sum(y * y for y in vb) ** 0.5
            sim = dot / (na * nb) if na and nb else 0
            check('썸네일 — 원본 PNG와 같은 그림(잉크맵 유사도 ≥ 0.9)', sim >= 0.9, f'sim={sim:.3f}')
        except Exception as exc:
            check('컷 PNG 픽셀 검사', False, str(exc)[:120])

        # ══════════════════════════════════════════════════════════════════
        print('\n③ 📤 DXF 내보내기 · A4 인쇄 후 복귀')
        pg.evaluate("() => window.__app.closePrintPanel()")
        pg.wait_for_timeout(300)
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(420)
        pg.locator('#twoViews [data-view="side"]').click()
        pg.wait_for_timeout(420)
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        dxf_path = os.path.join(ROOT, '.temp', 'verify-v140-2d-side.dxf')
        dlinfo = {}
        try:
            with pg.expect_download(timeout=20000) as di:
                pg.locator('#dxfOutBtn').click()
            dl0 = di.value
            dl0.save_as(dxf_path)
            txt0 = open(dxf_path, encoding='utf-8', errors='ignore').read()
            dlinfo = {'name': dl0.suggested_filename, 'size': os.path.getsize(dxf_path),
                      'head': txt0[:24].replace('\n', '|'), 'ac1024': 'AC1024' in txt0, 'sections': txt0.count('SECTION'),
                      'toast': pg.evaluate("() => window.__app.__toast()")}
        except Exception as exc:
            dlinfo = {'err': str(exc)[:200]}
        check('📤 DXF 내보내기 클릭(2D 측면) — 실제 .dxf 내려받기 · 파일 내용 AC1024/SECTION · 안내 토스트',
              dlinfo.get('size', 0) > 3000 and dlinfo.get('ac1024') and dlinfo.get('sections', 0) >= 3
              and '2D측면' in dlinfo.get('name', '') and 'DXF 내보냄' in dlinfo.get('toast', ''),
              str(dlinfo))

        # P&ID 측면 → 파일 이름 PANDID
        pg.locator('#modeBar [data-mode="pid"]').click()
        pg.wait_for_timeout(420)
        pinfo = {}
        try:
            with pg.expect_download(timeout=20000) as di2:
                pg.locator('#dxfOutBtn').click()
            dl1 = di2.value
            pinfo = {'name': dl1.suggested_filename, 'size': os.path.getsize(dl1.path())}
        except Exception as exc:
            pinfo = {'err': str(exc)[:160]}
        check('📤 DXF 내보내기(P&ID 측면) — PANDID 파일명 · 다운로드', pinfo.get('size', 0) > 2000 and 'PANDID' in pinfo.get('name', ''), str(pinfo))

        # 내려받기 실패 환경 → 대체 안내 창(다시 시도 · 내용 복사)
        fb = pg.evaluate("""() => {
          const a = window.__app; const orig = a.saveDxfFile;
          a.saveDxfFile = () => false;
          a.dxfExport();
          a.saveDxfFile = orig;
          const m = document.querySelector('#modalRoot');
          const ta = document.getElementById('dxfFallbackText');
          const title = document.getElementById('modalTitle').textContent;
          const btns = [...document.querySelectorAll('#modalActions button')].map((b) => b.textContent.trim());
          return { open: m && !m.hidden, title, taLen: ta ? ta.value.length : 0, taHead: ta ? ta.value.slice(0, 14) : '', btns };
        }""")
        check('DXF 내려받기가 막힌 환경 — 📤 DXF 내려받기 안내 창(다시 시도 · 내용 복사) + DXF 앞부분',
              fb['open'] and 'DXF 내려받기 안내' in fb['title'] and fb['taLen'] > 500 and 'SECTION' in fb['taHead']
              and any('다시 시도' in x for x in fb['btns']) and any('복사' in x for x in fb['btns']), str(fb))
        pg.evaluate("() => window.__app.closeModal()")
        pg.wait_for_timeout(200)

        # A4 인쇄 — window.print 스텁 주입 후 클릭: 호출 1회 · 복귀 후 인쇄 패널·2D 버튼 정상
        pg.evaluate("""() => { window.__realPrint = window.print; window.__prints = 0;
          window.print = () => { window.__prints += 1; }; }""")
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(420)
        pg.locator('#btnExport').click()
        pg.wait_for_timeout(450)
        pg.locator('#ppPrint').click()
        pg.wait_for_timeout(700)
        pr = pg.evaluate("""() => ({ prints: window.__prints, printing: !!window.__app.printing,
          cls: document.body.classList.contains('printing'), toast: window.__app.__toast(),
          panelOpen: !document.querySelector('#printPanel').hidden, cuts: window.__app.cuts.length })""")
        check('🖨️ A4 도면 인쇄 / PDF 저장 — window.print 1회 호출 · 복귀 후 printing 플래그 해제 · 패널 유지',
              pr['prints'] == 1 and pr['printing'] is False and pr['cls'] is False and pr['panelOpen'] and pr['cuts'] >= 1
              and '인쇄' in pr['toast'], str(pr))
        # 복귀 후 버튼들 먹통 아님 — 패널 닫기 · 2D 보기 · CAD 토글 · 모드 전환
        ok_ui = {}
        try:
            pg.locator('#ppClose').click(timeout=3000)
            pg.wait_for_timeout(250)
            ok_ui['panelClosed'] = pg.evaluate("() => document.querySelector('#printPanel').hidden")
            pg.locator('#twoViews [data-view="front"]').click(timeout=3000)
            pg.wait_for_timeout(300)
            ok_ui['view'] = pg.evaluate("() => window.__app.twoD.view")
            pg.locator('#twoCadView').click(timeout=3000)
            pg.wait_for_timeout(350)
            ok_ui['cadOn'] = pg.evaluate("() => window.__app.cadView")
            pg.locator('#twoCadView').click(timeout=3000)
            pg.wait_for_timeout(300)
            pg.locator('#modeBar [data-mode="3d"]').click(timeout=3000)
            pg.wait_for_timeout(300)
            ok_ui['mode'] = pg.evaluate("() => window.__app.mode")
        except Exception as exc:
            ok_ui['err'] = str(exc)[:160]
        check('인쇄 복귀 후 — 인쇄 패널 닫기 · 2D 보기 전환 · CAD 토글 · 3D 모드 전환 모두 반응',
              ok_ui.get('panelClosed') is True and ok_ui.get('view') == 'front' and ok_ui.get('cadOn') is True
              and ok_ui.get('mode') == '3d', str(ok_ui))

        # 실제 window.print (헤드리스) — beforeprint/afterprint 로도 복구
        pg.evaluate("() => { window.print = window.__realPrint; }")
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(400)
        pg.locator('#btnExport').click()
        pg.wait_for_timeout(350)
        pg.evaluate("() => window.__app.doPrint()")
        pg.wait_for_timeout(600)
        real = pg.evaluate("() => ({ printing: !!window.__app.printing, cls: document.body.classList.contains('printing'), modal: !document.querySelector('#modalRoot').hidden })")
        try:
            pg.locator('#ppClose').click(timeout=3000)
            pg.wait_for_timeout(250)
            real['closed'] = pg.evaluate("() => document.querySelector('#printPanel').hidden")
        except Exception as exc:
            real['err'] = str(exc)[:120]
        check('window.print 실제 호출 후에도 복구(afterprint) — printing 해제 · 패널 닫힘 반응',
              real.get('printing') is False and real.get('cls') is False and real.get('closed') is True, str(real))

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 🧲 맞춤 — 먼 거리(500mm) 판정 · 이미 맞음 유지')
        pg.locator('#modeBar [data-mode="3d"]').click()
        pg.wait_for_timeout(420)
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1100)
        ids = pg.evaluate("""() => { const a = window.__app;
          const p = a.state.pipes.find((q) => (q.name || '').indexOf('PL-001') === 0) || a.state.pipes[0];
          const fl = a.state.equipment.find((e) => (e.name || '').indexOf('FL-101') === 0);
          return { pipe: p.id, flange: fl.id, pts: JSON.parse(JSON.stringify(p.points)) }; }""")
        pg.evaluate("(id) => window.__app.__selectPipe(id)", ids['pipe'])
        pg.wait_for_timeout(350)
        pg.locator('#propBody [data-act="alignsnap"]').click()
        pg.wait_for_timeout(300)
        t0 = pg.evaluate("() => window.__app.__toast()")
        check('원래 자리(접합면에 맞음) PL-001 🧲 맞춤 — "이미 … 맞아 있습니다 (0.0mm)" 유지',
              '이미' in t0 and '맞아 있습니다' in t0 and '60mm 안에' not in t0, t0[:90])

        # ↑ 500mm — 플랜지가 딸려오지 않고(수직 이동) 배관만 위로
        pg.locator('#propBody [data-act="mv"][data-axis="y"][data-sign="1"]').click()
        pg.wait_for_timeout(350)
        mv = pg.evaluate("""(ids) => { const a = window.__app;
          const p = a.state.pipes.find((q) => q.id === ids.pipe); const f = a.state.equipment.find((e) => e.id === ids.flange);
          return { pts: JSON.parse(JSON.stringify(p.points)), fy: f.y, toast: a.__toast() }; }""", ids)
        check('PL-001 ↑500mm — 배관 y 0.9 · 플랜지 FL-101 은 안 따라옴(y 0.4 그대로)',
              abs(mv['pts'][0]['y'] - 0.9) < 1e-6 and abs(mv['pts'][1]['y'] - 0.9) < 1e-6 and abs(mv['fy'] - 0.4) < 1e-6,
              f"pts={mv['pts']} flangeY={mv['fy']}")
        pg.locator('#propBody [data-act="alignsnap"]').click()
        pg.wait_for_timeout(300)
        a1 = pg.evaluate("""(ids) => { const a = window.__app; const p = a.state.pipes.find((q) => q.id === ids.pipe);
          return { toast: a.__toast(), pts: JSON.parse(JSON.stringify(p.points)) }; }""", ids)
        check('↑500mm 뒤 🧲 맞춤 — "60mm 안에 맞출 접합면·중심축이 없습니다" · "이미" 아님 · 좌표 그대로',
              '60mm 안에' in a1['toast'] and '이미' not in a1['toast'] and abs(a1['pts'][0]['y'] - 0.9) < 1e-6,
              a1['toast'][:90])

        # 앞 500 → 🧲 / 오른쪽 500 → 🧲
        pg.locator('#propBody [data-act="mv"][data-axis="z"][data-sign="1"]').click()
        pg.wait_for_timeout(320)
        pg.locator('#propBody [data-act="alignsnap"]').click()
        pg.wait_for_timeout(280)
        a2 = pg.evaluate("() => ({ toast: window.__app.__toast(), pts: JSON.parse(JSON.stringify(window.__app.state.pipes.find((q) => (q.name || '').indexOf('PL-001') === 0).points)) })")
        okz = ('60mm 안에' in a2['toast']) and ('이미' not in a2['toast']) and abs(a2['pts'][0]['z'] - 0.5) < 1e-6
        pg.locator('#propBody [data-act="mv"][data-axis="x"][data-sign="1"]').click()
        pg.wait_for_timeout(320)
        pg.locator('#propBody [data-act="alignsnap"]').click()
        pg.wait_for_timeout(280)
        a3 = pg.evaluate("() => ({ toast: window.__app.__toast(), pts: JSON.parse(JSON.stringify(window.__app.state.pipes.find((q) => (q.name || '').indexOf('PL-001') === 0).points)) })")
        okx = ('60mm 안에' in a3['toast']) and ('이미' not in a3['toast']) and abs(a3['pts'][0]['x'] + 1.039) < 1e-6 and abs(a3['pts'][0]['z'] - 0.5) < 1e-6
        check('앞 500mm·오른쪽 500mm 로 더 옮긴 뒤 🧲 맞춤 — 매번 "60mm 안에 …" 안내 · 좌표 유지',
              okz and okx, f"앞: {a2['toast'][:50]} z={a2['pts'][0]['z']} · →: {a3['toast'][:50]} x={a3['pts'][0]['x']}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ #48293 장비 복제 — 큰 사각 탱크·회전 탱크·저장탱크·붙여넣기 겹침 0')
        pg.evaluate("""() => { const a = window.__app; a.__clear();
          const S = a.__store;
          const t = S.makeEquipment('rtank', { name: 'RT-101', x: 0, y: 0, z: 0, bore: '150A' });
          a.state.equipment.push(t); a.rebuild(); a.__select(t.id); window.__rt1 = t.id; }""")
        pg.wait_for_timeout(400)
        pg.locator('#propBody [data-act="dup"]').click()
        pg.wait_for_timeout(450)
        d1 = pg.evaluate("""() => { const a = window.__app; const es = a.state.equipment;
          const o = es[0], c = es[1];
          const so = a.equipXZSize(o), sc = a.equipXZSize(c);
          return { n: es.length, o: { x: o.x, z: o.z, w: o.w, d: o.d }, c: { x: c.x, z: c.z, w: c.w, d: c.d },
            gapX: Math.abs(c.x - o.x) - (so.wx + sc.wx) / 2, gapZ: Math.abs(c.z - o.z) - (so.dz + sc.dz) / 2,
            toast: a.__toast() }; }""")
        check('#48293 사각 탱크(2.4×1.8) 복제 — 원본과 겹치지 않고 바로 옆(간격 0.4m)',
              d1['n'] == 2 and (d1['gapX'] >= 0.25 or d1['gapZ'] >= 0.25) and (d1['gapX'] <= 0.45 or d1['gapZ'] <= 0.45)
              and not (d1['gapX'] < 0 and d1['gapZ'] < 0),
              f"o={d1['o']} c={d1['c']} gapX={d1['gapX']:.3f} gapZ={d1['gapZ']:.3f}")
        # 복제본이 선택돼 있음 → 한 번 더 복제(3대 나란히, 서로 겹침 0)
        pg.locator('#propBody [data-act="dup"]').click()
        pg.wait_for_timeout(450)
        d2 = pg.evaluate("""() => { const a = window.__app; const es = a.state.equipment;
          let minGap = 9; for (let i = 0; i < es.length; i++) for (let j = i + 1; j < es.length; j++) {
            const A = a.equipXZSize(es[i]), B = a.equipXZSize(es[j]);
            const gx = Math.abs(es[i].x - es[j].x) - (A.wx + B.wx) / 2;
            const gz = Math.abs(es[i].z - es[j].z) - (A.dz + B.dz) / 2;
            minGap = Math.min(minGap, Math.max(gx, gz));
          }
          return { n: es.length, pts: es.map((e) => [e.x, e.z]), minGap }; }""")
        check('복제 2번(탱크 3대) — 모든 쌍 겹침 0(최소 간격 ≥ 0.3m) · 앞뒤로 나란히',
              d2['n'] == 3 and d2['minGap'] >= 0.3 and abs(d2['pts'][1][0]) < 1e-6 and d2['pts'][2][1] > d2['pts'][1][1],
              str(d2))

        # 90° 회전한 사각 탱크 · 큰 원통 저장탱크
        pg.evaluate("""() => { const a = window.__app; const S = a.__store;
          a.__clear();
          const t = S.makeEquipment('rtank', { name: 'RT-201', x: 0, y: 0, z: 0, rot: 90 });
          const s = S.makeEquipment('stank', { name: 'ST-101', x: 8, y: 0, z: 0 });
          a.state.equipment.push(t, s); a.rebuild(); a.__select(t.id); }""")
        pg.wait_for_timeout(400)
        pg.locator('#propBody [data-act="dup"]').click()
        pg.wait_for_timeout(420)
        pg.locator('#propBody [data-act="dup"]').click()
        pg.wait_for_timeout(420)
        # 저장탱크 복제 — 선택을 ST-101 로 바꿔 한 번 더
        pg.evaluate("""() => { const a = window.__app; const s = a.state.equipment.find((e) => e.type === 'stank'); a.__select(s.id); }""")
        pg.wait_for_timeout(350)
        pg.locator('#propBody [data-act="dup"]').click()
        pg.wait_for_timeout(420)
        r90 = pg.evaluate("""() => { const a = window.__app; const es = a.state.equipment;
          const t = es.find((e) => e.name === 'RT-201'), c1 = es.filter((e) => e.type === 'rtank')[1], c2 = es.filter((e) => e.type === 'rtank')[2];
          const s = es.find((e) => e.type === 'stank'); const sc = es.filter((e) => e.type === 'stank')[1];
          const A = a.equipXZSize(t), B = a.equipXZSize(c1), C = a.equipXZSize(c2), Sx = a.equipXZSize(s), Sy = a.equipXZSize(sc);
          return { size: A, gap1: Math.abs(c1.x - t.x) - (A.wx + B.wx) / 2, gap2: Math.abs(c2.x - c1.x) - (B.wx + C.wx) / 2,
            stankGap: Math.abs(sc.z - s.z) - (Sx.dz + Sy.dz) / 2, n: es.length }; }""")
        check('90° 회전 사각 탱크 — 회전 반영 폭(wx=1.8·dz=2.4)만큼 좌우로 · 저장탱크(2.0) 복제도 겹침 0',
              abs(r90['size']['wx'] - 1.8) < 1e-6 and abs(r90['size']['dz'] - 2.4) < 1e-6
              and r90['gap1'] >= 0.3 and r90['gap2'] >= 0.3 and r90['stankGap'] >= 0.3,
              f"size={r90['size']} gap1={r90['gap1']:.3f} gap2={r90['gap2']:.3f} stankGap={r90['stankGap']:.3f}")

        # 복사 → 붙여넣기(회전 탱크) 도 겹침 0
        paste = pg.evaluate("""() => { const a = window.__app;
          const t = a.state.equipment.find((e) => e.name === 'RT-201');
          a.__select(t.id); a.copySelected(); a.pasteClipboard();
          const es = a.state.equipment; const c = es[es.length - 1];
          let overlap = 0; const C = a.equipXZSize(c);
          es.forEach((e) => { if (e === c) return; const E = a.equipXZSize(e);
            if (Math.abs(e.x - c.x) < (C.wx + E.wx) / 2 - 1e-6 && Math.abs(e.z - c.z) < (C.dz + E.dz) / 2 - 1e-6) overlap += 1; });
          return { x: c.x, z: c.z, rot: c.rot, overlap, toast: a.__toast() }; }""")
        check('📌 붙여넣기(90° 회전 사각 탱크) — 기존 장비와 겹침 0', paste['overlap'] == 0 and abs(paste['rot'] - 90) < 1e-6,
              str(paste))

        # 스크린샷 — 큰 사각 탱크 복제 3대(CAD 뷰)
        pg.evaluate("""() => { const a = window.__app; const S = a.__store;
          a.__clear();
          const t = S.makeEquipment('rtank', { name: '물탱크', x: 0, y: 0, z: 0, bore: '150A' });
          a.state.equipment.push(t); a.rebuild(); a.__select(t.id);
          a.duplicateSelected(); a.duplicateSelected();
          a.clearSelection(); a.setCadView(true);
          a.__look(7.5, 5.2, 9.5, 0, 0.8, 2.2);
          a.refreshScene(); }""")
        pg.wait_for_timeout(900)
        shot(pg, 'preview-v140-dup-tank.png')
        dup3 = pg.evaluate("""() => { const a = window.__app; const es = a.state.equipment;
          let minGap = 9; for (let i = 0; i < es.length; i++) for (let j = i + 1; j < es.length; j++) {
            const A = a.equipXZSize(es[i]), B = a.equipXZSize(es[j]);
            minGap = Math.min(minGap, Math.max(Math.abs(es[i].x - es[j].x) - (A.wx + B.wx) / 2, Math.abs(es[i].z - es[j].z) - (A.dz + B.dz) / 2));
          }
          return { n: es.length, minGap }; }""")
        check('스크린샷 장면(물탱크 3대 복제) 겹침 0', dup3['n'] == 3 and dup3['minGap'] >= 0.3, str(dup3))

        pg.evaluate("() => { try { window.__app.setCadView(false); } catch (e) {} }")
        check('콘솔·페이지 에러 0', not errs and not perrs, f'console={errs[:2]} page={perrs[:2]}')
        b.close()


def main():
    import sys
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
