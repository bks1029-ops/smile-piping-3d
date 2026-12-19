#!/usr/bin/env python3
"""이지배관 v141(v1.0.52 · versionCode 54) 검증 — 개발자 모드·인쇄 복귀·치수·2D 배너·컷 중앙.

  ⓪ 파일: js 13파일 esprima · index `?v=141` 2곳(`?v=140` 0) · js 6파일 `?v=141` · #appVer v141 ·
       version.json 1.0.52/54/v141 · APK 크기·MD5 · AAB 크기 · download.html v1.0.52 · gradle 54/1.0.52 ·
       version-log v141 · docs/android-app.md · 새 코드 표식(DEV_AD_FREE_KEY · setupDevMode · markPrintReturned ·
       BANNER_ZONE · oy = inner + M · boxAt …) · MainActivity 인쇄 복귀 훅 · APK badging·assets
  ① 🔓 숨김 개발자 모드 — #appVer 히트 가능(pointer-events·touch-action·user-select) · 4번은 아무 일 없음 ·
       5번 연속(2.5초) → localStorage '1' + 토스트 '개발자 모드: 광고 면제 켜짐' · 새로고침 후 유지 ·
       네이티브 브리지에서 gateOutput 즉시 실행(광고 창 없음) · 끄면 광고 창 다시 뜸 · 천천히 5번(2.5초 밖)은 무시 ·
       5번으로 끄기 → '개발자 모드: 광고 면제 꺼짐' · 화면에 힌트 없음
  ② 3D 치수 '전체' 등각 — 예시 도면에서 1,000mm·500mm 라벨 둘 다 보이고 서로 겹치지 않음(뷰포트 안)
  ③ 2D/P&ID 우대각 상단 배너 — 방금 뜬 토스트가 있어도 fit·usable 이 배너 아래를 비우고,
       500 치수선·연장선·라벨이 모두 배너 아래(가림 0) · 토스트가 사라진 뒤 다시 그려도 배너 자리(46px) 유지
  ④ 흰 배경 컷 PNG 중앙 정렬 — 프레임 안에서 상·하 여백 균형(도면 중심 ≈ 프레임 중심) · 표제란 띠와 안 겹침 ·
       컷 썸네일 = PNG 원본 축소본(비율·픽셀 유사)
  ⑤ 🖨 A4 인쇄 후 복귀 — afterprint 없는 스텁 · beforeprint만 · 던지는 스텁 · 멈춘 플래그+포인터다운 ·
       실제 window.print 모두에서 복귀 후 버튼 정상 동작
  ⑥ 💾 저장 이름 모달 — JSON · OBJ · Fusion(.py) · DXF · 지금 화면 PNG · 컷 PNG · 담은 컷 모두 PNG(접두어-1.png…) ·
       DWG(변환 후 저장) · 확장자 자동 보충(빼고 써도 붙고, 이미 있으면 중복 안 함) · 취소하면 저장 안 함
  ⑦ 스크린샷 — preview-v141-dim-all-iso.png · preview-v141-2d-isor-banner.png · preview-v141-pid-isor-banner.png ·
       preview-v141-cut-white.png · preview-v141-print-recovered.png · preview-v141-dev-toast.png · preview-v141-save-name.png
  ⑧ 콘솔·페이지 에러 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v141.py
"""
import base64
import functools
import hashlib
import http.server
import io
import json
import os
import re
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8981
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.52'
CODE = 54
WEB = 'v141'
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
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  a.__toast = () => (document.querySelector('#toastHost .toast') || {}).textContent || '';
  if (!window.__realPrint) window.__realPrint = window.print;
  a.__clear = () => {
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.focusView = null; a.rebuild();
  };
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
    check('index.html ?v=141 2곳(css·main.js) · ?v=140 없음',
          idx.count('?v=141') == 2 and '?v=140' not in idx,
          f"v141={idx.count('?v=141')} v140={idx.count('?v=140')}")
    stale = [f for f in js_files if '?v=140' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=141' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=140 없음 · ?v=141 사용(6파일)', not stale and len(used) == 6,
          f'v141 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v141 · 웹 v141 · 앱 v1.0.52)',
          'id="appVer"' in idx and '>v141<' in idx and '웹 v141 · 앱 v1.0.52' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.52 / 54 / v141',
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
    check('downloads/easypipe.apk = easypipe-v1.0.52.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.52 링크 · 1.0.51 없음', 'easypipe-v1.0.52.apk' in dl and '1.0.51' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 54 / 1.0.52',
          'versionCode = 54' in gr and 'versionName = "1.0.52"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v141(1.0.52) 항목', '| **141** | **1.0.52**' in logtxt)
    check('docs/android-app.md 최신 1.0.52 / 54', 'versionCode `54` · versionName `1.0.52`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    main = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    twod = open(os.path.join(ROOT, 'js/twod.js'), encoding='utf-8').read()
    mon = open(os.path.join(ROOT, 'js/monetize.js'), encoding='utf-8').read()
    css = open(os.path.join(ROOT, 'css/style.css'), encoding='utf-8').read()
    kt = open(os.path.join(ROOT, 'android-app/app/src/main/java/com/smile/easypipe/MainActivity.kt'), encoding='utf-8').read()

    check('monetize.js — 개발자 모드 키(easypipe_dev_ad_free_v1) · isDevAdFree · hasAccess 면제',
          "DEV_AD_FREE_KEY = 'easypipe_dev_ad_free_v1'" in mon and 'export function isDevAdFree()' in mon
          and 'if (isDevAdFree()) return true;' in mon and 'isDevAdFree' in main)
    check('main.js — setupDevMode(2500ms·5연속·토스트 문구) · init 에서 호출',
          'setupDevMode() {' in main and 'const WINDOW_MS = 2500;' in main and 'const TAPS = 5;' in main
          and "'개발자 모드: 광고 면제 켜짐'" in main and "'개발자 모드: 광고 면제 꺼짐'" in main
          and 'this.setupPrint();\n    this.setupDevMode();' in main)
    check('css — .app-ver 를 누를 수 있게(pointer-events:none 제거 · touch-action:manipulation · user-select:none)',
          '.app-ver {' in css and 'touch-action: manipulation;' in css and 'cursor: default;' in css
          and 'pointer-events: none;\n  user-select: none;\n}' not in css)
    check('main.js — 인쇄 복귀 경로 다각화(afterprint · beforeprint+markPrintReturned · focus · visibilitychange · pointerdown/keydown · 폴링)',
          "window.addEventListener('afterprint', () => this.recoverAfterPrint('afterprint'));" in main
          and "window.addEventListener('focus', () => this.recoverAfterPrint('focus'));" in main
          and "if (document.visibilityState === 'visible') this.recoverAfterPrint('visible');" in main
          and "document.addEventListener('pointerdown', () => this.recoverAfterPrint('pointer'), true);" in main
          and "document.addEventListener('keydown', () => this.recoverAfterPrint('key'), true);" in main
          and 'markPrintReturned() {' in main and 'this._printPoll = setInterval(' in main
          and 'this._printWatch = setTimeout(() => this.recoverAfterPrint(\'watch\'), 120000);' in main
          and 'recoverAfterPrint(/* reason */) {' in main)
    check('main.js — 인쇄 준비 양보(setTimeout 0) · 복귀 때 printSheet 재생성 제거(주석) · 멈춘 플래그 먼저 해제',
          "printAllCuts() {\n    return new Promise((resolve) => setTimeout(resolve, 0)).then(() => {" in main
          and 'if (this._printReturnedAt) {\n        this.recoverAfterPrint(\'retry\');' in main
          and 'WebView PrintManager 가' in main)
    check('main.js — updateDims 라벨 충돌 회피(가까운 빈 자리로 비켜 — boxAt · cands)',
          'const boxAt = (qx, qy) => {' in main and 'const cands = [];' in main
          and 'if (!dc && !dr) continue;' in main and 'let box = boxAt(px, py);' in main)
    check('twod.js — usable: 토스트 진입 애니메이션 무시(el.style.opacity) · 상단 배너 자리 46px · 여유 16px',
          'const BANNER_ZONE = 46;' in twod and 't = Math.max(t, BANNER_ZONE);' in twod
          and "if (el.style && el.style.opacity === '0') return false;" in twod
          and 'if (bt < h * 0.3) t = Math.max(t, bb + 16);' in twod)
    check('twod.js — capture 흰 배경 상하 중앙(inner = (18 + 4) * sc · M · oy = inner + M · cvH = D_h + (inner + M) * 2)',
          'const inner = (18 + 4) * sc;' in twod and 'const M = Math.max(pad, Math.round(footBand));' in twod
          and 'oy = inner + M;' in twod and 'cvH = Math.max(420, D_h + (inner + M) * 2);' in twod
          and 'x0: ox / sc, y0: oy / sc,' in twod)
    check('main.js — 저장 이름 모달(askSaveName · sanitizeBaseName · withExt · downloadAllCuts) · 각 저장/내보내기에서 호출',
          'askSaveName(o) {' in main and 'sanitizeBaseName(name) {' in main and 'withExt(name, ext) {' in main
          and 'downloadAllCuts() {' in main and 'id="fileNameIn"' in main
          and main.count('this.askSaveName({') >= 8
          and "on('#ppSaveAll', 'click', () => gateOutput('컷 모두 PNG 저장', () => this.downloadAllCuts()));" in main)
    check('index.html — 컷 목록에 모두 PNG 저장 버튼(#ppSaveAll)',
          'id="ppSaveAll"' in idx and '모두 PNG 저장' in idx)
    check('MainActivity.kt — PrintDocumentAdapter.onFinish · onResume → recoverAfterPrint(\'native\')',
          'import android.print.PrintDocumentAdapter' in kt and 'override fun onFinish()' in kt
          and "private fun notifyPrintRecover()" in kt and "recoverAfterPrint('native')" in kt
          and 'override fun onResume()' in kt and 'printPending' in kt)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 54 / 1.0.52',
          "versionCode='54'" in apk_badging and "versionName='1.0.52'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        mo = z.read('assets/js/monetize.js').decode('utf-8')
        tw = z.read('assets/js/twod.js').decode('utf-8')
        check('APK assets — v141 · setupDevMode · markPrintReturned · 개발자 키 · BANNER_ZONE',
              '?v=141' in m and 'setupDevMode' in m and 'markPrintReturned' in m and 'v141' in i2
              and '?v=140' not in m and 'easypipe_dev_ad_free_v1' in mo and 'BANNER_ZONE' in tw)
    except Exception as exc:
        check('APK assets 검사', False, str(exc)[:120])


def png_center_stats(path):
    """흰 배경 컷 PNG — 프레임/표제란 띠를 찾아 도면 상자의 상·하 여백을 잰다."""
    from PIL import Image
    im = Image.open(path).convert('L')
    w, h = im.size
    px = im.load()
    rows = [sum(1 for x in range(w) if px[x, y] < 100) for y in range(h)]
    longrows = [y for y in range(h) if rows[y] > w * 0.7]
    top_cluster = [y for y in longrows if y < h * 0.2]
    bot_cluster = [y for y in longrows if y > h * 0.8]
    if len(top_cluster) < 2 or len(bot_cluster) < 2:
        return None
    inner_top = max(top_cluster)           # 프레임 안쪽 선(바깥 2줄 + 안쪽 2줄)
    inner_bot = min(bot_cluster)
    foot = [y for y in longrows if inner_top + 50 < y < inner_bot - 50]
    f0 = foot[0] if foot else inner_bot
    xs, ys = [], []
    for y in range(inner_top + 8, f0 - 6):
        for x in range(60, w - 60):
            if px[x, y] < 150:
                xs.append(x); ys.append(y)
    if not xs:
        return None
    return {
        'w': w, 'h': h, 'inner_top': inner_top, 'inner_bot': inner_bot, 'foot_line': f0,
        'bx0': min(xs), 'by0': min(ys), 'bx1': max(xs), 'by1': max(ys),
        'top_margin': min(ys) - inner_top,
        'bottom_margin': inner_bot - max(ys),
        'gap_to_foot': f0 - max(ys),
        'center_off': round((min(ys) + max(ys)) / 2 - (inner_top + inner_bot) / 2, 1),
    }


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
        dls = []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.on('download', lambda d: dls.append(d.suggested_filename))
        pg.goto(f'{base}/index.html?v=141', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(800)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(700)
        pg.evaluate(SETUP)

        # ══════════════════════════════════════════════════════════════════
        print('\n① 🔓 숨김 개발자 모드 — 버전 배지 5연속 탭 · 광고 면제')
        info = pg.evaluate("""() => { const b = document.querySelector('#appVer'); const r = b.getBoundingClientRect();
            const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
            const st = getComputedStyle(b);
            return { text: b.textContent.trim(), title: b.title, hit: el ? (el.id || el.tagName) : null,
                     pe: st.pointerEvents, ta: st.touchAction, us: st.userSelect || st.webkitUserSelect,
                     cursor: st.cursor, visibleHint: document.body.innerText.indexOf('개발자') >= 0 }; }""")
        check('버전 배지 #appVer — v141 · 누를 수 있음(포인터 통과 · manipulation · 선택 금지) · 화면에 힌트 없음',
              info['text'] == 'v141' and 'v141' in info['title'] and info['hit'] == 'appVer'
              and info['pe'] != 'none' and info['ta'] == 'manipulation' and info['us'] == 'none'
              and info['cursor'] == 'default' and not info['visibleHint'], str(info))

        for _ in range(4):
            pg.locator('#appVer').click()
            pg.wait_for_timeout(70)
        st4 = pg.evaluate("() => ({ ls: localStorage.getItem('easypipe_dev_ad_free_v1'), toast: window.__app.__toast() })")
        check('4번 탭까지는 아무 일도 없다(localStorage 비어 있음 · 토스트 없음)',
              st4['ls'] is None and '개발자' not in (st4['toast'] or ''), str(st4))
        pg.locator('#appVer').click()
        pg.wait_for_timeout(220)
        st5 = pg.evaluate("() => ({ ls: localStorage.getItem('easypipe_dev_ad_free_v1'), toast: window.__app.__toast() })")
        check('5번째 탭 → 개발자 모드 켜짐(localStorage=1 · 토스트 "개발자 모드: 광고 면제 켜짐")',
              st5['ls'] == '1' and st5['toast'] == '개발자 모드: 광고 면제 켜짐', str(st5))
        shot(pg, 'preview-v141-dev-toast.png')

        # 새로고침 뒤에도 유지
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(600)
        pg.evaluate(SETUP)
        check('새로고침(앱 재실행) 뒤에도 개발자 모드 유지(localStorage=1)',
              pg.evaluate("() => localStorage.getItem('easypipe_dev_ad_free_v1')") == '1')

        # 네이티브 브리지 모의 — 켜짐이면 gateOutput 즉시 실행(광고 창 없음)
        g1 = pg.evaluate("""async () => {
            window.EasyPipe = { getAdsState: () => JSON.stringify({ adFreeUntil: 0, testMode: false, adReady: true }), showRewarded: () => {} };
            const m = await import('./js/monetize.js?v=141');
            let ran = 0; m.gateOutput('테스트', () => { ran += 1; });
            await new Promise((r) => setTimeout(r, 120));
            const out = { ran, modal: !document.querySelector('#modalRoot').hidden, title: (document.querySelector('#modalTitle') || {}).textContent };
            return out; }""")
        check('네이티브 앱 + 개발자 모드 켜짐 → gateOutput 이 광고 창 없이 바로 실행',
              g1['ran'] == 1 and g1['modal'] is False, str(g1))
        # 끄면 다시 광고 창
        pg.evaluate("() => localStorage.removeItem('easypipe_dev_ad_free_v1')")
        g2 = pg.evaluate("""async () => {
            const m = await import('./js/monetize.js?v=141');
            let ran = 0; m.gateOutput('테스트', () => { ran += 1; });
            await new Promise((r) => setTimeout(r, 150));
            const out = { ran, modal: !document.querySelector('#modalRoot').hidden, title: (document.querySelector('#modalTitle') || {}).textContent };
            try { window.__app.closeModal(); } catch (e) {}
            return out; }""")
        check('개발자 모드 꺼짐 + 네이티브 앱 → 다시 「인쇄 · 저장 이용」 광고 창',
              g2['ran'] == 0 and g2['modal'] is True and '인쇄 · 저장 이용' in (g2['title'] or ''), str(g2))
        pg.evaluate("() => { delete window.EasyPipe; }")
        pg.wait_for_timeout(150)

        # 천천히 5번(2.5초 밖) → 무시
        for _ in range(5):
            pg.locator('#appVer').click()
            pg.wait_for_timeout(800)
        slow = pg.evaluate("() => localStorage.getItem('easypipe_dev_ad_free_v1')")
        check('2.5초 밖에서 천천히 5번 탭은 무시(켜지지 않음)', slow is None, f'ls={slow}')

        # 다시 5연속 → 켜짐 → 또 5연속 → 꺼짐
        for _ in range(5):
            pg.locator('#appVer').click()
            pg.wait_for_timeout(60)
        pg.wait_for_timeout(200)
        on2 = pg.evaluate("() => ({ ls: localStorage.getItem('easypipe_dev_ad_free_v1'), toast: window.__app.__toast() })")
        for _ in range(5):
            pg.locator('#appVer').click()
            pg.wait_for_timeout(60)
        pg.wait_for_timeout(200)
        off2 = pg.evaluate("() => ({ ls: localStorage.getItem('easypipe_dev_ad_free_v1'), toast: window.__app.__toast() })")
        check('다시 5연속 → 켜짐, 또 5연속 → 꺼짐(localStorage 삭제 · 토스트 "개발자 모드: 광고 면제 꺼짐")',
              on2['ls'] == '1' and off2['ls'] is None and off2['toast'] == '개발자 모드: 광고 면제 꺼짐',
              f'on={on2} off={off2}')

        # ══════════════════════════════════════════════════════════════════
        print('\n② 3D 치수 "전체" — 등각에서 1,000·500 라벨 모두 표시(겹침 회피)')
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1300)
        pg.locator('#btnDims').click()           # selected → all
        pg.wait_for_timeout(500)
        dm = pg.evaluate("""() => { const a = window.__app;
            const w = a.dimLayer.clientWidth, h = a.dimLayer.clientHeight;
            const nodes = a.dimNodes.map((el) => { const q = el.getBoundingClientRect(); return { text: el.textContent, disp: el.style.display, l: q.left, top: q.top, r: q.right, b: q.bottom }; });
            const lr = a.dimLayer.getBoundingClientRect();
            return { mode: a.dimMode, toast: a.__toast(), n: a.dimItems.length, nodes, layer: [lr.left, lr.top, lr.width, lr.height] }; }""")
        nodes = dm['nodes']
        inside = all(n['disp'] != 'none' and n['l'] >= dm['layer'][0] + 2 and n['r'] <= dm['layer'][0] + dm['layer'][2] - 2
                     and n['top'] >= dm['layer'][1] + 2 and n['b'] <= dm['layer'][1] + dm['layer'][3] - 2 for n in nodes)
        overlap = False
        if len(nodes) == 2:
            a0, b0 = nodes[0], nodes[1]
            overlap = not (a0['r'] <= b0['l'] or b0['r'] <= a0['l'] or a0['b'] <= b0['top'] or b0['b'] <= a0['top'])
        texts = sorted(n['text'] for n in nodes)
        check('등각(iso) — 치수 모드 "전체"(setDimMode all 토스트) · 예시 도면 라벨 2개',
              dm['mode'] == 'all' and dm['n'] == 2 and '전체 치수' in (dm['toast'] or ''),
              f"mode={dm['mode']} n={dm['n']} toast={dm['toast']}")
        check('등각(iso) — 라벨 2개(1,000mm (150A) · 500mm (150A)) 모두 표시 · 겹침 없음 · 뷰포트 안',
              dm['n'] == 2 and len(nodes) == 2 and all(n['disp'] != 'none' for n in nodes)
              and any('1,000mm' in n['text'] for n in nodes)
              and any('500mm' in n['text'] for n in nodes) and not overlap and inside,
              f"n={dm['n']} texts={texts} overlap={overlap} inside={inside}")
        shot(pg, 'preview-v141-dim-all-iso.png')

        # 위에서 보기에서도 둘 다
        pg.locator('#viewbar button[data-view="top"]').click()
        pg.wait_for_timeout(1100)
        topn = pg.evaluate("""() => window.__app.dimNodes.map((el) => ({ text: el.textContent, disp: el.style.display }))""")
        pg.locator('#viewbar button[data-view="iso"]').click()
        pg.wait_for_timeout(900)
        check('위에서 보기에서도 1,000·500 라벨 둘 다 표시',
              len(topn) == 2 and all(n['disp'] != 'none' for n in topn), str(topn))

        # ══════════════════════════════════════════════════════════════════
        print('\n③ 2D/P&ID 우대각 — 상단 배너(토스트)가 새로 떠도 500 치수선·연장선이 가리지 않는다')
        og = None
        for mode in ['plan', 'pid']:
            pg.locator(f'#modeBar [data-mode="{mode}"]').click()
            pg.wait_for_timeout(450)
            pg.wait_for_timeout(3600)            # 토스트가 사라질 때까지
            pg.evaluate("""() => { const t = window.__app.twoD; if (!t.__fitWrapped) { const o = t.fit.bind(t); t.__fitWrapped = true;
                window.__fitlog = []; t.fit = function() { const V = t.usable(); window.__fitlog.push({ y0: V.y0, h: V.h }); return o(); }; } window.__fitlog = []; }""")
            pg.locator('#twoViews [data-view="iso-r"]').click()
            pg.wait_for_timeout(240)
            og = pg.evaluate("""() => { const a = window.__app; const t = a.twoD; const V = t.usable(); const s = t.sheet; const cv = document.querySelector('#canvas2d').getBoundingClientRect();
                const vq = document.getElementById('viewport').getBoundingClientRect();
                const th = document.querySelector('#toastHost .toast'); const tr = th ? th.getBoundingClientRect() : null;
                const bb = t.sheetBounds(s); const p0 = t.toScreen(bb.min[0], bb.min[1]), p1 = t.toScreen(bb.max[0], bb.max[1]);
                const dimPts = [];
                s.prims.forEach((p) => { if (p.layer !== 'DIM') return;
                  if (p.k === 'l') { dimPts.push([p.a[0], p.a[1]], [p.b[0], p.b[1]]); }
                  else if (p.k === 't') dimPts.push(p.p);
                  else if (p.k === 'p' || p.k === 'f') (p.pts || []).forEach((q) => dimPts.push(q));
                });
                const dimY = dimPts.map((q) => t.toScreen(q[0], q[1])[1] + cv.top);
                const dim5 = s.prims.filter((p) => p.k === 't' && p.layer === 'DIM' && String(p.s).indexOf('500') >= 0)
                  .map((p) => t.toScreen(p.p[0], p.p[1])[1] + cv.top);
                return { toast: th ? th.textContent : '', toastBot: tr ? tr.bottom : null, toastTop: tr ? tr.top : null,
                  vTop: vq.top, V, fitlog: window.__fitlog,
                  boxTop: p0[1] + cv.top, boxBot: p1[1] + cv.top,
                  dimMin: dimPts.length ? Math.min(...dimY) : null, nDimPts: dimPts.length,
                  dim5: dim5 }; }""")
            ok = (og['toast'] and '우대각' in og['toast'] and og['toastBot'] is not None
                  and og['V']['y0'] >= og['toastBot'] - og['vTop'] + 14
                  and og['fitlog'] and og['fitlog'][-1]['y0'] >= og['toastBot'] - og['vTop'] + 12
                  and og['boxTop'] >= og['toastBot'] + 8 and og['nDimPts'] > 0 and og['dimMin'] >= og['toastBot'] + 8)
            check(f'{mode.upper()} 우대각 — 방금 뜬 배너 아래로 fit 여백 확보 · 도면/500 치수선·연장선 모두 배너 아래(가림 0)',
                  ok, f"toastBot={og['toastBot']} V.y0={og['V']['y0']:.1f} fitY0={og['fitlog'][-1]['y0'] if og['fitlog'] else None} "
                      f"boxTop={og['boxTop']:.1f} dimMin={og['dimMin'] if og['dimMin'] is None else round(og['dimMin'],1)}")
            shot(pg, f'preview-v141-{mode}-isor-banner.png')
            # 토스트가 사라진 뒤 다시 그려도 배너 자리(46px)가 비어 있다
            pg.wait_for_timeout(3600)
            pg.evaluate("() => { window.__app.twoD.schedule(); }")
            pg.wait_for_timeout(300)
            after = pg.evaluate("""() => { const t = window.__app.twoD; const cv = document.querySelector('#canvas2d').getBoundingClientRect(); const vq = document.getElementById('viewport').getBoundingClientRect();
                const V = t.usable(); const bb = t.sheetBounds(t.sheet); const p0 = t.toScreen(bb.min[0], bb.min[1]);
                return { y0: V.y0, boxTop: p0[1] + cv.top, vTop: vq.top }; }""")
            check(f'{mode.upper()} 우대각 — 토스트가 사라진 뒤 다시 그려도 상단 배너 자리({og["toastBot"] - og["vTop"]:.0f}px+)를 비움',
                  after['y0'] >= 44 and after['boxTop'] >= after['vTop'] + 44 + 10,
                  f"V.y0={after['y0']:.1f} boxTop={after['boxTop']:.1f} vTop={after['vTop']:.0f}")

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 흰 배경 컷 PNG — 프레임 안 상하 중앙 정렬 · 썸네일=PNG 원본')
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(400)
        pg.locator('#twoViews [data-view="top"]').click()
        pg.wait_for_timeout(3900)                 # 토스트 사라질 때까지
        pg.evaluate("() => window.__app.twoD.fit()")
        pg.wait_for_timeout(500)
        pg.locator('#btnExport').click()
        pg.wait_for_timeout(400)
        # 담기 버튼으로 흰 배경 컷 1장(첫 캡처는 환경에 따라 수 초)
        pg.locator('#ppAdd').click(timeout=60000)
        pg.wait_for_function("() => window.__app.cuts.length >= 1", timeout=40000)
        pg.wait_for_function("() => { const c = window.__app.cuts[0]; return !!(c && c.thumb && c.thumb !== c.url); }", timeout=30000)
        pg.wait_for_timeout(200)
        cutinfo = pg.evaluate("""() => { const a = window.__app; const c = a.cuts[a.cuts.length - 1];
            return { w: c.w, h: c.h, bg: c.bg, url: c.url, thumb: c.thumb, title: c.title }; }""")
        png_path = os.path.join(ROOT, 'preview-v141-cut-white.png')
        open(png_path, 'wb').write(base64.b64decode(cutinfo['url'].split(',', 1)[1]))
        thumb_path = os.path.join(ROOT, '.temp', 'verify-v141-cut-thumb.jpg')
        os.makedirs(os.path.join(ROOT, '.temp'), exist_ok=True)
        open(thumb_path, 'wb').write(base64.b64decode(cutinfo['thumb'].split(',', 1)[1]))

        try:
            from PIL import Image
            cs = png_center_stats(png_path)
            im = Image.open(png_path)
            th = Image.open(thumb_path)
            ratio_png = im.size[0] / im.size[1]
            ratio_thumb = th.size[0] / th.size[1]
            # 같은 PNG 를 PIL 로 같은 너비(360)로 줄여 썸네일과 비교(픽셀 유사)
            small = im.convert('L').resize((360, max(1, round(360 * im.size[1] / im.size[0]))))
            tl = th.convert('L').resize(small.size)
            # 구조 일치: 흰 배경 썸네일은 선을 진하게(곱하기 2회) 만든 축소본이라 픽셀 동일은 아니고
            #  같은 그림인지를 잉크맵 코사인 유사도(v140 방식)로 본다.
            a_small = im.resize((180, 64), Image.LANCZOS).convert('L')
            b_small = th.resize((180, 64), Image.LANCZOS).convert('L')
            va = [255 - v for v in a_small.getdata()]
            vb = [255 - v for v in b_small.getdata()]
            dot = sum(x * y for x, y in zip(va, vb))
            na = sum(x * x for x in va) ** 0.5
            nb = sum(y * y for y in vb) ** 0.5
            ink_sim = dot / (na * nb) if na and nb else 0
            okc = (cs is not None and abs(cs['top_margin'] - cs['bottom_margin']) <= max(24, cs['h'] * 0.04)
                   and abs(cs['center_off']) <= max(16, cs['h'] * 0.025)
                   and cs['gap_to_foot'] >= 16 and cs['by1'] < cs['foot_line'] - 10)
            check('흰 배경 컷 PNG(dims 표시 후) — 프레임 안에서 도면 상·하 여백 균형(중앙 정렬) · 표제란 띠와 안 겹침',
                  okc and cutinfo['bg'] == 'white',
                  f"size={im.size} top={cs['top_margin']} bottom={cs['bottom_margin']} centerOff={cs['center_off']} gapFoot={cs['gap_to_foot']}" if cs else 'frame not found')
            check('컷 썸네일 = PNG 원본 축소본 — 비율 일치 · 같은 그림(잉크맵 코사인 유사도 ≥ 0.9)',
                  abs(ratio_png - ratio_thumb) <= 0.02 and ink_sim >= 0.9,
                  f'ratio png={ratio_png:.3f} thumb={ratio_thumb:.3f} · inkSim={ink_sim:.3f}')
        except Exception as exc:
            check('PNG 중앙 정렬·썸네일 분석', False, str(exc)[:150])

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 🖨 A4 인쇄 후 복귀 — afterprint 없는 환경에서도 버튼 정상')
        # A: afterprint 를 보내지 않는 window.print 스텁(헤드리스/WebView 유사)
        pg.evaluate("""() => { window.__prints = 0; window.print = () => { window.__prints += 1; }; }""")
        pg.locator('#ppPrint').click(timeout=30000)
        pg.wait_for_function("() => window.__prints >= 1", timeout=8000)
        pg.wait_for_timeout(350)
        prA = pg.evaluate("""() => ({ prints: window.__prints, printing: !!window.__app.printing, cls: document.body.classList.contains('printing'),
            toast: window.__app.__toast(), cuts: window.__app.cuts.length, panel: !document.querySelector('#printPanel').hidden })""")
        check('A. afterprint 없는 window.print — 1회 호출 · 반환 직후 복귀(printing 해제 · 클래스 제거) · 안내 토스트 · 패널 유지',
              prA['prints'] == 1 and prA['printing'] is False and prA['cls'] is False and prA['panel'] is True
              and '인쇄' in prA['toast'] and prA['cuts'] >= 1, str(prA))
        ok_ui = {}
        try:
            pg.locator('#ppClose').click(timeout=3000)
            pg.wait_for_timeout(250)
            ok_ui['panelClosed'] = pg.evaluate("() => document.querySelector('#printPanel').hidden")
            pg.locator('#twoViews [data-view="front"]').click(timeout=3000)
            pg.wait_for_timeout(300)
            ok_ui['view'] = pg.evaluate("() => window.__app.twoD.view")
            pg.locator('#modeBar [data-mode="3d"]').click(timeout=3000)
            pg.wait_for_timeout(300)
            ok_ui['mode'] = pg.evaluate("() => window.__app.mode")
        except Exception as exc:
            ok_ui['err'] = str(exc)[:160]
        check('A. 복귀 직후 버튼 정상 — 인쇄 패널 닫기 · 2D 보기 전환 · 3D 모드 전환',
              ok_ui.get('panelClosed') is True and ok_ui.get('view') == 'front' and ok_ui.get('mode') == '3d', str(ok_ui))
        shot(pg, 'preview-v141-print-recovered.png')

        # B: beforeprint 만 오고 afterprint 가 없는 스텁 → 1.2초 폴링으로 복귀
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(400)
        pg.evaluate("""() => { window.__prints = 0; window.print = () => { window.__prints += 1; window.dispatchEvent(new Event('beforeprint')); }; }""")
        pg.locator('#btnExport').click()
        pg.wait_for_timeout(350)
        pg.locator('#ppPrint').click(timeout=20000)
        pg.wait_for_timeout(1650)
        prB = pg.evaluate("() => ({ prints: window.__prints, printing: !!window.__app.printing, cls: document.body.classList.contains('printing') })")
        check('B. beforeprint 만 오는 환경(afterprint 없음) — 폴링 안전 타이머로 1.6초 안에 복귀',
              prB['prints'] == 1 and prB['printing'] is False and prB['cls'] is False, str(prB))

        # C: window.print 가 던지는 환경
        pg.evaluate("() => { window.print = () => { throw new Error('blocked'); }; }")
        pg.locator('#ppPrint').click(timeout=20000)
        pg.wait_for_timeout(400)
        prC = pg.evaluate("() => ({ printing: !!window.__app.printing, cls: document.body.classList.contains('printing'), toast: window.__app.__toast() })")
        check('C. window.print 가 예외를 던져도 복귀 + 안내 토스트',
              prC['printing'] is False and prC['cls'] is False and '인쇄 창을 열지 못했습니다' in prC['toast'], str(prC))

        # D: 멈춘 인쇄 플래그 — 다음 탭(pointerdown)이 먼저 풀고 버튼이 먹힌다
        pg.evaluate("() => { const a = window.__app; a.printing = true; a._printReturnedAt = 0; document.body.classList.add('printing'); }")
        pg.locator('#ppClose').click(timeout=3000)
        pg.wait_for_timeout(250)
        prD = pg.evaluate("() => ({ printing: !!window.__app.printing, cls: document.body.classList.contains('printing'), panelClosed: document.querySelector('#printPanel').hidden })")
        check('D. 인쇄 플래그가 남아 있어도 다음 조작(pointerdown)에서 먼저 복구되고 버튼이 동작',
              prD['printing'] is False and prD['cls'] is False and prD['panelClosed'] is True, str(prD))

        # E: 실제 window.print (헤드리스 — beforeprint/afterprint 즉시) 뒤에도 복귀
        pg.evaluate("() => { window.print = window.__realPrint; }")   # 다시 네이티브 print
        pg.locator('#btnExport').click()
        pg.wait_for_timeout(350)
        pg.locator('#ppPrint').click(timeout=20000)
        pg.wait_for_timeout(700)
        prE = pg.evaluate("() => ({ printing: !!window.__app.printing, cls: document.body.classList.contains('printing') })")
        try:
            pg.locator('#ppClose').click(timeout=3000)
            pg.wait_for_timeout(250)
            prE['closed'] = pg.evaluate("() => document.querySelector('#printPanel').hidden")
        except Exception as exc:
            prE['err'] = str(exc)[:100]
        check('E. 실제 window.print 호출 뒤에도 복귀 — printing 해제 · 패널 닫힘 반응',
              prE.get('printing') is False and prE.get('cls') is False and prE.get('closed') is True, str(prE))

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ 💾 저장 이름 모달 — 저장/내보내기 직전에 이름을 묻고, 바꾼 이름으로 내려받는다')
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(250)

        # JSON 저장 — 모달 기본 이름 · 바꾼 이름 · 확장자 자동 보충 · 중복 방지 · 취소
        pg.locator('#btnSave').click()
        pg.wait_for_timeout(320)
        jm = pg.evaluate("""() => ({ open: !document.querySelector('#modalRoot').hidden, title: document.querySelector('#modalTitle').textContent,
            val: (document.querySelector('#fileNameIn') || {}).value, full: (document.querySelector('#fileNameFull') || {}).textContent,
            btns: [...document.querySelectorAll('#modalActions button')].map((b) => b.textContent.trim()) })""")
        check('💾 JSON 저장 — 이름 입력 모달(기본 이름 미리 채움 · 저장 이름 .json 미리보기 · 취소/저장)',
              jm['open'] and 'JSON 저장' in jm['title'] and re.match(r'^smile-piping-\d{8}-\d{4}$', jm['val'] or '')
              and (jm['full'] or '').endswith('.json') and jm['btns'] == ['취소', '저장'], str(jm))
        shot(pg, 'preview-v141-save-name.png')
        pg.fill('#fileNameIn', '기흥 현장 도면')
        pg.wait_for_timeout(120)
        check('이름을 고치면 미리보기에 확장자가 붙는다(.json)', pg.evaluate("() => document.querySelector('#fileNameFull').textContent") == '기흥 현장 도면.json')
        try:
            with pg.expect_download(timeout=10000) as di:
                pg.locator('#modalActions button', has_text='저장').click()
            d = di.value
            body = open(d.path(), encoding='utf-8').read()
            parsed = json.loads(body)
            check('JSON 저장 — 바꾼 이름 그대로 내려받기(기흥 현장 도면.json) · 내용은 도면 JSON · 안내 토스트',
                  d.suggested_filename == '기흥 현장 도면.json' and isinstance(parsed.get('pipes'), list) and len(parsed['pipes']) >= 1
                  and 'JSON 파일을 저장했습니다' in pg.evaluate("() => window.__app.__toast()")
                  and pg.evaluate("() => document.querySelector('#modalRoot').hidden") is True,
                  f"{d.suggested_filename} · pipes={len(parsed.get('pipes', []))}")
        except Exception as exc:
            check('JSON 저장 — 바꾼 이름 그대로 내려받기', False, str(exc)[:160])

        # 확장자가 이미 있으면 중복으로 붙이지 않는다
        pg.locator('#btnSave').click()
        pg.wait_for_timeout(250)
        pg.fill('#fileNameIn', '계획.v2.JSON')
        try:
            with pg.expect_download(timeout=10000) as di2:
                pg.locator('#modalActions button', has_text='저장').click()
            check('확장자를 이미 붙여 써도 중복으로 붙지 않는다(계획.v2.JSON → 계획.v2.json)',
                  di2.value.suggested_filename == '계획.v2.json', di2.value.suggested_filename)
        except Exception as exc:
            check('확장자 중복 방지', False, str(exc)[:160])

        # 취소 — 저장하지 않는다
        n_before = len(dls)
        pg.locator('#btnSave').click()
        pg.wait_for_timeout(250)
        pg.locator('#modalActions button', has_text='취소').click()
        pg.wait_for_timeout(500)
        check('취소를 누르면 저장하지 않는다(모달 닫힘 · 다운로드 없음)',
              pg.evaluate("() => document.querySelector('#modalRoot').hidden") is True and len(dls) == n_before,
              f'downloads={dls[n_before:]}')

        # OBJ
        pg.locator('#btnObj').click()
        pg.wait_for_timeout(300)
        om = pg.evaluate("() => ({ title: document.querySelector('#modalTitle').textContent, val: document.querySelector('#fileNameIn').value })")
        pg.fill('#fileNameIn', '현장 모델')
        try:
            with pg.expect_download(timeout=20000) as di3:
                pg.locator('#modalActions button', has_text='저장').click()
            check('3D 모델(.obj) — 이름 모달 뒤 바꾼 이름으로 저장(현장 모델.obj)',
                  'obj' in om['title'] and om['val'].startswith('smile-piping-') and di3.value.suggested_filename == '현장 모델.obj',
                  f"{om} → {di3.value.suggested_filename}")
        except Exception as exc:
            check('3D 모델(.obj) 이름 모달 저장', False, str(exc)[:160])

        # Fusion 360 (.py) — 저장 뒤 안내 창
        pg.locator('#btnFusion').click()
        pg.wait_for_timeout(300)
        fm = pg.evaluate("() => ({ title: document.querySelector('#modalTitle').textContent, val: document.querySelector('#fileNameIn').value })")
        pg.fill('#fileNameIn', '현장 스크립트')
        try:
            with pg.expect_download(timeout=10000) as di4:
                pg.locator('#modalActions button', has_text='저장').click()
            pg.wait_for_timeout(350)
            after = pg.evaluate("() => ({ open: !document.querySelector('#modalRoot').hidden, title: document.querySelector('#modalTitle').textContent, body: document.querySelector('#modalBody').innerText })")
            check('Fusion(.py) — 이름 모달 → 바꾼 이름 저장(현장 스크립트.py) → "저장됨" 안내 창에 파일명 표시',
                  'Fusion' in fm['title'] and di4.value.suggested_filename == '현장 스크립트.py'
                  and after['open'] and '저장됨' in after['title'] and '현장 스크립트.py' in after['body'],
                  f"{di4.value.suggested_filename} · {after['title']}")
        except Exception as exc:
            check('Fusion(.py) 이름 모달 저장', False, str(exc)[:160])
        pg.evaluate("() => window.__app.closeModal()")
        pg.wait_for_timeout(150)

        # DXF
        pg.locator('#dxfOutBtn').click()
        pg.wait_for_timeout(320)
        dm2 = pg.evaluate("() => ({ title: document.querySelector('#modalTitle').textContent, val: document.querySelector('#fileNameIn').value })")
        pg.fill('#fileNameIn', '기흥 도면 DXF')
        try:
            with pg.expect_download(timeout=15000) as di5:
                pg.locator('#modalActions button', has_text='저장').click()
            dxf_path = os.path.join(ROOT, '.temp', 'verify-v141-save.dxf')
            os.makedirs(os.path.join(ROOT, '.temp'), exist_ok=True)
            di5.value.save_as(dxf_path)
            txt = open(dxf_path, encoding='utf-8', errors='ignore').read()
            check('DXF 내보내기 — 이름 모달(기본 이름은 도면 이름 기반) → 바꾼 이름 저장 · 내용 AC1024 · 안내 토스트',
                  'DXF' in dm2['title'] and di5.value.suggested_filename == '기흥 도면 DXF.dxf'
                  and os.path.getsize(dxf_path) > 1000 and 'AC1024' in txt
                  and 'DXF 내보냄' in pg.evaluate("() => window.__app.__toast()"),
                  f"{dm2} → {di5.value.suggested_filename} {os.path.getsize(dxf_path)}B")
        except Exception as exc:
            check('DXF 내보내기 이름 모달 저장', False, str(exc)[:160])

        # 지금 화면 PNG · 컷 PNG · 담은 컷 모두 PNG(접두어-1.png, 접두어-2.png)
        pg.locator('#btnExport').click()
        pg.wait_for_timeout(400)
        pg.locator('#ppQuickPng').click()
        pg.wait_for_timeout(300)
        qm = pg.evaluate("() => ({ title: document.querySelector('#modalTitle').textContent, val: document.querySelector('#fileNameIn').value })")
        pg.fill('#fileNameIn', '현장 전경')
        try:
            with pg.expect_download(timeout=40000) as di6:
                pg.locator('#modalActions button', has_text='저장').click()
            check('지금 화면 PNG — 이름 모달 뒤 바꾼 이름으로 저장(현장 전경.png)',
                  'PNG' in qm['title'] and qm['val'].startswith('smile-piping-view-') and di6.value.suggested_filename == '현장 전경.png',
                  f"{qm} → {di6.value.suggested_filename}")
        except Exception as exc:
            check('지금 화면 PNG 이름 모달 저장', False, str(exc)[:160])

        # 컷 목록의 PNG 저장
        pg.locator('#ppList button[data-act="png"]').first.click()
        pg.wait_for_timeout(300)
        cm = pg.evaluate("() => ({ title: document.querySelector('#modalTitle').textContent, val: document.querySelector('#fileNameIn').value })")
        pg.fill('#fileNameIn', '컷 이미지')
        try:
            with pg.expect_download(timeout=15000) as di7:
                pg.locator('#modalActions button', has_text='저장').click()
            check('컷 PNG 저장 — 이름 모달(기본 smile-piping-cut1-…) → 바꾼 이름으로 저장(컷 이미지.png)',
                  'PNG' in cm['title'] and 'cut1' in cm['val'] and di7.value.suggested_filename == '컷 이미지.png',
                  f"{cm} → {di7.value.suggested_filename}")
        except Exception as exc:
            check('컷 PNG 저장 이름 모달', False, str(exc)[:160])

        # 담은 컷 모두 PNG — 한 번만 접두어를 묻고 접두어-1.png, 접두어-2.png
        if pg.evaluate("() => window.__app.cuts.length") < 2:
            pg.locator('#ppAdd').click(timeout=60000)
            pg.wait_for_function("() => window.__app.cuts.length >= 2", timeout=40000)
            pg.wait_for_timeout(500)
        dls.clear()
        pg.locator('#ppSaveAll').click()
        pg.wait_for_timeout(300)
        am = pg.evaluate("() => ({ title: document.querySelector('#modalTitle').textContent, val: document.querySelector('#fileNameIn').value })")
        pg.fill('#fileNameIn', '현장컷')
        pg.locator('#modalActions button', has_text='모두 저장').click()
        for _ in range(30):
            pg.wait_for_timeout(200)
            if '현장컷-1.png' in dls and '현장컷-2.png' in dls:
                break
        check('담은 컷 모두 PNG — 접두어 1회만 묻고 현장컷-1.png · 현장컷-2.png 로 저장',
              '모두 PNG' in am['title'] and am['val'].startswith('이지배관-컷-') and '현장컷-1.png' in dls and '현장컷-2.png' in dls,
              f"{am['val']} → {dls}")

        # DWG — 이름 모달 → (모의 응답) 변환 후 저장도 바꾼 이름으로
        pg.evaluate("""() => { const of = window.fetch; window.__of = of;
            window.fetch = async (u, o) => { if (String(u).includes('/convert/dxf-to-dwg')) {
              return new Response(new Blob([new Uint8Array([1, 2, 3, 4])]), { status: 200, headers: { 'Content-Type': 'application/octet-stream' } }); }
              return of(u, o); }; }""")
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(250)
        pg.locator('#dwgOutBtn').click()
        pg.wait_for_timeout(320)
        wm = pg.evaluate("() => ({ title: document.querySelector('#modalTitle').textContent, val: document.querySelector('#fileNameIn').value })")
        pg.fill('#fileNameIn', '기흥 도면 DWG')
        try:
            with pg.expect_download(timeout=15000) as di8:
                pg.locator('#modalActions button', has_text='변환 후 저장').click()
            check('DWG 내보내기 — 이름 모달(.dwg) → 변환 뒤 바꾼 이름으로 저장(기흥 도면 DWG.dwg)',
                  'DWG' in wm['title'] and wm['val'].startswith('튜토리얼-예시-도면-') and di8.value.suggested_filename == '기흥 도면 DWG.dwg',
                  f"{wm} → {di8.value.suggested_filename}")
        except Exception as exc:
            check('DWG 내보내기 이름 모달 저장', False, str(exc)[:160])
        pg.evaluate("() => { if (window.__of) window.fetch = window.__of; }")

        # 스크린샷 목록 확인
        shots = ['preview-v141-dev-toast.png', 'preview-v141-dim-all-iso.png',
                 'preview-v141-plan-isor-banner.png', 'preview-v141-pid-isor-banner.png',
                 'preview-v141-cut-white.png', 'preview-v141-print-recovered.png', 'preview-v141-save-name.png']
        missing = [s for s in shots if not (os.path.exists(os.path.join(ROOT, s)) and os.path.getsize(os.path.join(ROOT, s)) > 5000)]
        check('스크린샷 6장 저장 확인', not missing, str(missing) if missing else ', '.join(shots))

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
