#!/usr/bin/env python3
"""이지배관 v157(v1.0.68 · versionCode 70) 검증 — 🧮 오프셋 계산기 (45° 엘보 절단길이 · 각도 구하기).

사용자 요청(2026-12-28): "이거를 이지배관에서 쉽게 계산할수있게 계산기를 만들수 있어?
  가로 세로 치수 넣으면 기본은 45도를 많이 사용하니까 45도 엘보 사용했을때 파이프 절단길이를
  구해주는 계산기인데 각도를 구하는 계산 기능도 할 수 있게" → 승인 "좋다 업데이트 해줘".

v157 구현:
  ① 진입 — 모바일 ☰ 도구 서랍 맨 위 `🧮 오프셋 계산기` · 데스크톱(≥1280px) 상단 바 ⚙ 옆 버튼
     (861~1279px 좁은 넓은 화면은 사이드바 맨 위 버튼) → 3D 장면·선택을 건드리지 않는 자체 모달(#offsetCalcRoot,
     모바일은 하단 시트). 닫기 ✕ · 배경 탭 · ESC · 뒤로가기(popstate).
  ② 표준 치수 — store.js ELBOW_FACE(90° LR 중심~끝 = R) · ELBOW45_FACE(45° LR 테이크오프) 15A~600A 20종,
     기본 100A. LR(1.5D) ↔ SR(1.0D) 전환(SR R = LR×2/3, 45°/임의 각 = R×tan(각도/2)).
  ③ 탭 1 `45° 엘보`(기본) — 세로/가로 중 하나만: 중심~중심 = 입력×√2. 둘 다 & 차이>0.5mm: 짧은 쪽×√2 +
     남는 직관 |가로−세로| 안내. 절단 = 중심~중심 − 엘보×2 − 루트 갭×2.
  ④ 탭 2 `각도 구하기` — 빗변=√(가로²+세로²) · 각도=atan2(세로,가로) · 엘보 1개=R×tan(각도/2) ·
     절단 = 빗변 − 엘보×2 − 루트 갭×2. 0 이하·0°/90°·음수 안내.
  ⑤ 동적 직각삼각형 SVG 도해(가로·세로·빗변·각도·양쪽 엘보·✂ 절단·남는 직관) · 최종 절단길이 큼직하게 +
     현장 반올림 · 📋 결과 복사(클립보드 한 줄 요약).

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v157.py [--browser-only]
"""
import functools
import hashlib
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8997
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.68'
CODE = 70
WEB = 'v157'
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
  window.__store = await import(performance.getEntriesByType('resource').map((e) => e.name).find((n) => n.includes('/js/store.js')) || './js/store.js');
  window.__calc = await import(performance.getEntriesByType('resource').map((e) => e.name).find((n) => n.includes('/js/offset-calc.js')) || './js/offset-calc.js');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { if (a.offsetCalc && a.offsetCalc.isOpen()) a.offsetCalc.close(true); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.focusNewEquipment = () => false; a.afterDrawCamera = () => {}; a.followCursorIntoView = () => {}; a.camAnim = null;
  const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
  hide(['#viewHud', '#hud', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#drawHud', '#handTip']);
  if (a.cmdMarker) a.cmdMarker.visible = false;
  window.__cam = () => { const c = a.camera, t = a.controls.target;
    return { p: [c.position.x, c.position.y, c.position.z], t: [t.x, t.y, t.z], d: +c.position.distanceTo(t).toFixed(4) }; };
  window.__sceneSnap = () => ({
    cam: window.__cam(),
    selection: a.selection ? a.selection.kind + ':' + a.selection.id : null,
    pipes: a.state.pipes.length, eq: a.state.equipment.length,
    cursor: JSON.stringify(a.cmdCursor),
    mode: a.mode,
  });
  // 알려진 장면 — 배관 2 · 장비 1 · 첫 배관 선택(계산기 열고 닫아도 그대로인지 비교용)
  window.__prepScene = () => {
    const st = window.__store;
    try { a.closeModal(); } catch (e) {}
    if (a.offsetCalc && a.offsetCalc.isOpen()) a.offsetCalc.close(true);
    a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const p1 = st.makePipe({ name: 'PL-101 100A', bore: '100A', material: 'carbon', conn: 'none',
      points: [{ x: -2, y: 0.5, z: 0 }, { x: 2, y: 0.5, z: 0 }] });
    const p2 = st.makePipe({ name: 'PL-102 50A', bore: '50A', material: 'carbon', conn: 'none',
      points: [{ x: 2, y: 0.5, z: 0 }, { x: 2, y: 1.5, z: 0 }, { x: 4, y: 1.5, z: 0 }] });
    a.state.pipes.push(p1, p2);
    a.state.equipment.push(st.makeEquipment('valve', { name: 'GV-101', bore: '100A', x: -1, y: 0.5, z: 0, dir: [1, 0, 0] }));
    a.rebuild();
    a.selection = { kind: 'pipe', id: p1.id };
    a.refreshHighlight && a.refreshHighlight();
    a.camera.position.set(5.5, 3.5, 6.5);
    a.controls.target.set(0.5, 0.6, 0); a.controls.update(); a.markDirty && a.markDirty();
    return window.__sceneSnap();
  };
  window.__calcState = () => {
    const c = a.offsetCalc; const root = document.querySelector('#offsetCalcRoot');
    const card = root.querySelector('.occ-card'); const rc = card.getBoundingClientRect();
    const svg = root.querySelector('#occDiagram svg');
    const sr = svg ? svg.getBoundingClientRect() : null;
    const clipped = svg ? [...svg.querySelectorAll('text')].filter((t) => { const r = t.getBoundingClientRect();
      return r.left < sr.left - 1 || r.right > sr.right + 1 || r.top < sr.top - 1 || r.bottom > sr.bottom + 1; }).map((t) => t.textContent) : [];
    const m = c ? c.model : null;
    return {
      open: !!(c && c.isOpen()) && !root.hidden,
      tab: c ? c.tab : null,
      sr: c ? c.sr : null,
      bore: c ? c.bore : null,
      model: m ? { mode: m.mode, bore: m.bore, sr: m.sr, valid: !!m.valid, tooShort: !!m.tooShort, error: m.error || '', warn: m.warn || '',
        R: m.R, elbow: m.elbow, cut: m.cut, center: m.center, hyp: m.hyp, angleDeg: m.angleDeg, angleInt: m.angleInt, elbowInt: m.elbowInt,
        extra: m.extra || 0, extraAxis: m.extraAxis || null, gap: m.gap, leg: m.leg, auto: m.auto || null } : null,
      resultText: root.querySelector('#occResult').innerText.replace(/\s+/g, ' ').trim(),
      resultHasBad: !!root.querySelector('.occ-big.bad'),
      resultHasWarn: !!root.querySelector('.occ-warn'),
      resultHasGuide: !!root.querySelector('.occ-guide'),
      copyDisabled: root.querySelector('#occCopy').disabled,
      copyBtnText: root.querySelector('#occCopy').textContent.trim(),
      copyMsg: root.querySelector('#occCopyMsg').textContent.trim(),
      copyText: m ? window.__calc.copyText(m) : '',
      svgTexts: svg ? [...svg.querySelectorAll('text')].map((t) => t.textContent) : [],
      svgClipped: clipped,
      svgHasElbows: svg ? svg.querySelectorAll('line[stroke="#ffb347"]').length : 0,
      svgHasCut: svg ? svg.querySelectorAll('line[stroke="#4ce4a4"]').length : 0,
      svgHasRedCut: svg ? svg.querySelectorAll('line[stroke="#ff6b6b"]').length : 0,
      card: { t: Math.round(rc.top), b: Math.round(rc.bottom), l: Math.round(rc.left), r: Math.round(rc.right), w: Math.round(rc.width), h: Math.round(rc.height) },
      cardOverflow: [...card.querySelectorAll('*')].filter((e) => { const b = e.getBoundingClientRect();
        return b.width > 0 && (b.right > innerWidth + 0.5 || b.left < -0.5); }).map((e) => e.id || e.className || e.tagName).slice(0, 6),
      drawerOpen: document.querySelector('#drawer').classList.contains('open'),
      activeTab: (root.querySelector('.occ-tab.active') || {}).id || '',
      lrActive: root.querySelector('#occLr').classList.contains('active'),
      srActive: root.querySelector('#occSr').classList.contains('active'),
      pane45Hidden: root.querySelector('#occPane45').hidden,
      paneAngleHidden: root.querySelector('#occPaneAngle').hidden,
      boreOptions: root.querySelectorAll('#occBore option').length,
      boreValue: root.querySelector('#occBore').value,
      headerText: root.querySelector('.occ-head').innerText.replace(/\s+/g, ' ').trim(),
    };
  };
  return true;
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def shot_ok(path, min_lum=8):
    try:
        from PIL import Image
        im = Image.open(path).convert('RGB')
        w, h = im.size
        crop = im.crop((int(w * 0.10), int(h * 0.10), int(w * 0.90), int(h * 0.82)))
        px = list(crop.resize((64, 64)).getdata())
        lum = [0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2] for p in px]
        m = sum(lum) / len(lum)
        return min_lum < m < 225
    except Exception:
        return True


def shot(page, name, retries=3):
    path = os.path.join(ROOT, name)
    for i in range(retries):
        try:
            page.evaluate(FRAME)
            page.wait_for_timeout(260)
            page.screenshot(path=path)
            if os.path.exists(path) and os.path.getsize(path) > 12000 and shot_ok(path, 8):
                return path
        except Exception as exc:
            print('   (스크린샷 재시도', name, str(exc)[:70], ')')
        page.wait_for_timeout(360)
    return path


def file_checks():
    print('\n⓪ 파일 — 버전 · 캐시 버스터 · esprima · 계산기 모듈 · APK/AAB · v157 표식')
    js_files = sorted(f for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
    try:
        import esprima
        bad = []
        for f in js_files:
            try:
                esprima.parseModule(open(os.path.join(ROOT, 'js', f), encoding='utf-8').read())
            except Exception as exc:
                bad.append(f + ':' + str(exc)[:60])
        check(f'js/*.js {len(js_files)}파일(offset-calc 포함) esprima 구문 검사', len(js_files) == 14 and 'offset-calc.js' in js_files and not bad,
              str(bad[:2]) if bad else f'{len(js_files)}개 OK')
    except ImportError:
        check('esprima 구문 검사', False, 'python esprima 없음')

    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html ?v=157 2곳(css·main.js) · ?v=156 없음',
          idx.count('?v=157') == 2 and '?v=156' not in idx,
          f"v157={idx.count('?v=157')} v156={idx.count('?v=156')}")
    stale = [f for f in js_files if '?v=156' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=157' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=156 없음 · ?v=157 사용(7파일: main·offset-calc·builders·cmd·dxf·fusion·twod)',
          not stale and len(used) == 7 and 'offset-calc.js' in used,
          f'v157 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v157 · 웹 v157 · 앱 v1.0.68)',
          'id="appVer"' in idx and '>v157<' in idx and '웹 v157 · 앱 v1.0.68' in idx)
    check('index.html 진입 버튼 — 상단 #btnOffsetCalc(⚙ 앞) · 서랍 #btnOffsetCalcDrawer · 🧮 오프셋 계산기',
          'id="btnOffsetCalc"' in idx and 'id="btnOffsetCalcDrawer"' in idx and idx.count('🧮 오프셋 계산기') >= 2
          and idx.index('id="btnOffsetCalc"') < idx.index('id="btnSettings"')
          and idx.index('id="btnOffsetCalcDrawer"') < idx.index('class="tabs"'))

    oc = open(os.path.join(ROOT, 'js/offset-calc.js'), encoding='utf-8').read()
    check('offset-calc.js — store.js?v=157 에서 ELBOW_FACE·ELBOW45_FACE·BORE_KEYS import',
          "from './store.js?v=157'" in oc and 'ELBOW_FACE' in oc and 'ELBOW45_FACE' in oc and 'BORE_KEYS' in oc)
    check('offset-calc.js — calc45 · calcAngle · copyText · buildDiagram · OffsetCalc export',
          all(s in oc for s in ['export function calc45', 'export function calcAngle', 'export function copyText',
                                'export function buildDiagram', 'export class OffsetCalc']))
    check('offset-calc.js — 스마일산업 0 · 45°·각도 구하기·루트 갭·결과 복사 문구',
          '스마일산업' not in oc and '45° 엘보' in oc and '각도 구하기' in oc and '루트 갭' in oc and '결과 복사' in oc)

    mn = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    check('main.js v157 연결 — OffsetCalc import · setupOffsetCalc() · ESC 닫기 · anyOverlayOpen/onPopState 포함',
          "import { OffsetCalc } from './offset-calc.js?v=157'" in mn and 'this.setupOffsetCalc();' in mn
          and 'setupOffsetCalc() {' in mn and 'this.offsetCalc.isOpen()) { this.offsetCalc.close(); return; }' in mn
          and 'const calc = this.offsetCalc && this.offsetCalc.isOpen();' in mn
          and 'this.offsetCalc.close(true);' in mn)
    check('main.js v156 표식 유지 — pinchPivotTarget·multiTouchTapBlocked·pinchGuardActive·MULTI_TAP_GUARD_MS',
          'pinchPivotTarget(' in mn and 'multiTouchTapBlocked()' in mn and 'pinchGuardActive()' in mn
          and 'MULTI_TAP_GUARD_MS' in mn and '_lastMultiTouchAt' in mn)

    css = open(os.path.join(ROOT, 'css/style.css'), encoding='utf-8').read()
    check('style.css — .occ-* 모달·모바일 하단 시트 · .drawer-calc · .calc-top(≥1280px)',
          '.occ-root' in css and '.occ-card' in css and '.occ-svg' in css and '.drawer-calc' in css
          and 'min-width: 1280px' in css and 'max-width: 860px' in css)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.68 / 70 / v157',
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
    check('downloads/easypipe.apk = easypipe-v1.0.68.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.68 링크 · 1.0.67 없음 · 스마일산업 0',
          'easypipe-v1.0.68.apk' in dl and '1.0.67' not in dl and '스마일산업' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 70 / 1.0.68',
          'versionCode = 70' in gr and 'versionName = "1.0.68"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v157(1.0.68) 항목', '| **157** | **1.0.68**' in logtxt)
    check('docs/android-app.md 최신 1.0.68 / 70',
          'versionCode `70` · versionName `1.0.68`' in open(os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 70 / 1.0.68',
          "versionCode='70'" in apk_badging and "versionName='1.0.68'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        oc2 = z.read('assets/js/offset-calc.js').decode('utf-8')
        check('APK assets — ?v=157 · offset-calc.js(calc45·ELBOW45_FACE) · index v157 · ?v=156 없음',
              '?v=157' in m and 'offset-calc.js?v=157' in m and 'calc45' in oc2 and 'ELBOW45_FACE' in oc2
              and 'v157' in i2 and 'btnOffsetCalc' in i2 and '?v=156' not in m and '?v=156' not in i2 and '?v=156' not in oc2)
    except Exception as exc:
        check('APK assets 검사', False, str(exc)[:120])


def run_browser():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                          has_touch=True, is_mobile=True, accept_downloads=True)
        c.grant_permissions(['clipboard-read', 'clipboard-write'], origin=base)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.fitAuto','off');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=157', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(600)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.setItem('smilePiping3D.fitAuto','off'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(600)
        vp = pg.viewport_size
        check('뷰포트 390×844 모바일', vp['width'] == 390 and vp['height'] == 844, str(vp))
        pg.evaluate(SETUP)

        # ── ① 버전 배지 · 모바일 상단 바 넘침 없음 · 서랍 진입 버튼 ──
        print('\n① 모바일 390×844 — 상단 바 넘침 0 · ☰ 도구 서랍 맨 위 🧮 오프셋 계산기 버튼')
        ver = pg.evaluate("() => ({ app: document.querySelector('#appVer').textContent, title: document.querySelector('#appVer').title })")
        check('페이지 #appVer v157 (title 이지배관 웹 v157 · 앱 v1.0.68)',
              ver['app'] == 'v157' and '웹 v157 · 앱 v1.0.68' in ver['title'], str(ver))
        bar = pg.evaluate("""() => {
          const tb = document.querySelector('#topbar'); const r = tb.getBoundingClientRect();
          const over = [...tb.querySelectorAll('*')].filter((e) => { if (e.closest('.viewbar')) return false; const b = e.getBoundingClientRect();
            return b.width > 0 && getComputedStyle(e).display !== 'none' && (b.right > innerWidth + 0.5 || b.left < -0.5 || b.bottom > r.bottom + 0.5); })
            .map((e) => e.id || e.className || e.tagName).slice(0, 6);
          const ct = document.querySelector('#btnOffsetCalc');
          const dc = document.querySelector('#btnOffsetCalcDrawer');
          return { scrollW: tb.scrollWidth, clientW: tb.clientWidth, h: Math.round(r.height), over,
            topBtnDisplay: getComputedStyle(ct).display, drawerBtnExists: !!dc };
        }""")
        check('모바일 상단 바 넘침 0(치수 390) · 상단 계산기 버튼은 모바일에서 숨김(서랍 버튼 사용)',
              bar['scrollW'] <= bar['clientW'] and not bar['over'] and bar['h'] <= 53 and bar['topBtnDisplay'] == 'none' and bar['drawerBtnExists'],
              str(bar))
        pg.evaluate("() => window.__prepScene()")
        pg.wait_for_timeout(250)
        before = pg.evaluate("() => window.__sceneSnap()")
        pg.click('#btnDrawer')
        pg.wait_for_timeout(420)
        dr = pg.evaluate("""() => { const d = document.querySelector('#drawer'); const b = document.querySelector('#btnOffsetCalcDrawer');
          const r = b.getBoundingClientRect(); const dr = d.getBoundingClientRect();
          return { open: d.classList.contains('open'), drawerTop: Math.round(dr.top), text: b.textContent.trim(),
            l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom),
            visible: r.top >= 0 && r.bottom <= innerHeight && r.left >= 0 && r.right <= innerWidth && r.height >= 30 }; }""")
        check('☰ 도구 서랍 열림 — 맨 위 `🧮 오프셋 계산기` 버튼이 화면 안에 보임(높이 ≥30px)',
              dr['open'] and dr['visible'] and '🧮 오프셋 계산기' in dr['text'],
              f"text={dr['text']!r} rect={[dr['l'], dr['t'], dr['r'], dr['b']]}")
        shot(pg, 'preview-v157-drawer.png')
        pg.click('#btnOffsetCalcDrawer')
        pg.wait_for_timeout(400)
        st = pg.evaluate("() => window.__calcState()")
        check('계산기 열림 — 하단 시트(폭 390 전체·아래 끝 844·둥근 위 모서리) · 도구 서랍은 닫힘 · 가로 넘침 0',
              st['open'] and not st['drawerOpen'] and st['card']['l'] == 0 and st['card']['r'] == 390
              and abs(st['card']['b'] - 844) <= 1 and st['card']['w'] == 390 and not st['cardOverflow'],
              f"card={st['card']} overflow={st['cardOverflow']}")
        check('기본 상태 — 탭 `45° 엘보` 활성 · `각도 구하기` 숨김 · 구경 100A(15A~600A 20종) · LR 활성 · 빈 결과 안내 · 복사 비활성',
              st['tab'] == '45' and st['activeTab'] == 'occTab45' and st['pane45Hidden'] is False and st['paneAngleHidden'] is True
              and st['boreOptions'] == 20 and st['boreValue'] == '100A' and st['lrActive'] and not st['srActive']
              and st['resultHasGuide'] and st['copyDisabled'] and st['model'] is not None and st['model']['valid'] is False,
              f"tab={st['tab']} opts={st['boreOptions']} bore={st['boreValue']} guide={st['resultHasGuide']} copyDisabled={st['copyDisabled']}")

        # ── ② 탭 1: 45° 엘보 ──
        print('\n② 탭 1 `45° 엘보` — 세로 600 → 중심 848.5 · 엘보 63.5 · 절단 721.5 · 갭 2 → 717.5 · 가로 800 + 세로 600 → 남는 직관 200.0')
        pg.fill('#occV45', '600')
        pg.wait_for_timeout(200)
        s1 = pg.evaluate("() => window.__calcState()")
        m1 = s1['model']
        check('100A/LR · 세로 600(가로 비움) — 중심 848.528mm · 엘보 63.5mm · 절단 721.528mm · 유효 · 복사 활성',
              abs(m1['center'] - 600 * 2 ** 0.5) < 1e-6 and abs(m1['elbow'] - 63.5) < 1e-9
              and abs(m1['cut'] - (600 * 2 ** 0.5 - 127.0)) < 1e-6 and m1['valid'] and m1['auto'] == 'fromV'
              and not s1['copyDisabled'],
              f"center={m1['center']:.4f} elbow={m1['elbow']} cut={m1['cut']:.4f}")
        check('결과 표시 — 최종 절단길이 721.5mm(현장 반올림 722mm) · 중심~중심 848.5mm · 엘보 63.5mm · 가로 자동 안내',
              '721.5' in s1['resultText'] and '현장 반올림 722mm' in s1['resultText'] and '848.5' in s1['resultText']
              and '63.5' in s1['resultText'] and '세로와 같은 600mm로 계산' in s1['resultText'],
              s1['resultText'][:120])
        copy1 = s1['copyText']
        check('복사 문구(예시 그대로) — `[100A · 45° LR] 세로 600 → 중심 848.5mm · 엘보 63.5×2 · 절단 721.5mm`',
              copy1 == '[100A · 45° LR] 세로 600 → 중심 848.5mm · 엘보 63.5×2 · 절단 721.5mm', copy1)
        check('SVG 도해 — 가로 600(자동)·세로 600·중심~중심 848.5·✂ 절단 721.5·엘보 63.5(양쪽 2선)·45° · 글자 잘림 0',
              any('가로 600 (자동)' == t for t in s1['svgTexts']) and '세로 600' in s1['svgTexts']
              and '중심~중심 848.5' in s1['svgTexts'] and '✂ 절단 721.5' in s1['svgTexts']
              and s1['svgTexts'].count('엘보 63.5') == 2 and '45°' in s1['svgTexts']
              and s1['svgHasElbows'] == 2 and s1['svgHasCut'] == 1 and not s1['svgClipped'],
              f"texts={s1['svgTexts']} clipped={s1['svgClipped']}")
        shot(pg, 'preview-v157-calc45.png')

        # 루트 갭 2
        pg.fill('#occGap45', '2')
        pg.wait_for_timeout(200)
        s2 = pg.evaluate("() => window.__calcState()")
        check('루트 갭 2mm(양쪽 2곳 차감) — 절단 717.528mm → 717.5mm · 현장 반올림 718mm · 복사 문구에 `갭 2×2`',
              abs(s2['model']['cut'] - (600 * 2 ** 0.5 - 127.0 - 4.0)) < 1e-6 and '717.5' in s2['resultText']
              and '718mm' in s2['resultText'] and '갭 2×2' in s2['copyText'] and '절단 717.5mm' in s2['copyText'],
              f"cut={s2['model']['cut']:.4f} copy={s2['copyText']}")
        pg.fill('#occGap45', '0')

        # 가로 800 + 세로 600
        pg.fill('#occH45', '800')
        pg.wait_for_timeout(200)
        s3 = pg.evaluate("() => window.__calcState()")
        m3 = s3['model']
        check('가로 800 + 세로 600 — 짧은 쪽 600 기준 45° 대각선 848.5mm · 남는 직관 200.0mm · 절단 721.5mm',
              abs(m3['center'] - 600 * 2 ** 0.5) < 1e-6 and abs(m3['extra'] - 200.0) < 1e-9 and m3['extraAxis'] == 'h'
              and abs(m3['cut'] - (600 * 2 ** 0.5 - 127.0)) < 1e-6 and '남는 직관 200.0mm' in s3['resultText']
              and '848.5' in s3['resultText'] and '721.5' in s3['resultText'] and '가로가 세로보다 200.0mm' in s3['resultText'],
              f"center={m3['center']:.4f} extra={m3['extra']} cut={m3['cut']:.4f}")
        check('SVG 도해(남는 직관) — `직관 200`·`가로 800`·`세로 600`·양쪽 엘보·✂ 절단 · 글자 잘림 0',
              '직관 200' in s3['svgTexts'] and '가로 800' in s3['svgTexts'] and '세로 600' in s3['svgTexts']
              and s3['svgTexts'].count('엘보 63.5') == 2 and not s3['svgClipped'],
              f"texts={s3['svgTexts']} clipped={s3['svgClipped']}")

        # 200A · LR 기준값
        pg.select_option('#occBore', '200A')
        pg.wait_for_timeout(200)
        s4 = pg.evaluate("() => window.__calcState()")
        m4 = s4['model']
        check('200A/LR — 엘보 반경 R 304.8mm · 45° 테이크오프 127.0mm · 결과 `기준 200A · 롱 1.5D (LR) · R 304.8mm`',
              abs(m4['R'] - 304.8) < 1e-9 and abs(m4['elbow'] - 127.0) < 1e-9
              and '200A · 롱 1.5D (LR) · R 304.8mm' in s4['resultText'] and '127.0' in s4['resultText'],
              f"R={m4['R']} elbow={m4['elbow']}")
        check('200A — 남는 직관 다를 때 절단 848.5 − 254.0 = 594.5mm',
              abs(m4['cut'] - (600 * 2 ** 0.5 - 254.0)) < 1e-6 and '594.5' in s4['resultText'],
              f"cut={m4['cut']:.4f}")

        # SR(1.0D) 전환
        pg.click('#occSr')
        pg.wait_for_timeout(200)
        s5 = pg.evaluate("() => window.__calcState()")
        m5 = s5['model']
        exp_sr_R = 304.8 * 2 / 3   # 203.2
        exp_sr_t45 = exp_sr_R * (2 ** 0.5 - 1)
        check('숏 엘보 SR(1.0D) 전환 — 200A R 203.2mm(LR×2/3) · 45° 테이크오프 R×tan22.5° 84.2mm · 결과 `숏 1.0D (SR)`',
              s5['sr'] is True and s5['srActive'] and not s5['lrActive']
              and abs(m5['R'] - exp_sr_R) < 1e-9 and abs(m5['elbow'] - exp_sr_t45) < 1e-9
              and '숏 1.0D (SR)' in s5['resultText'],
              f"R={m5['R']} elbow={m5['elbow']:.4f}")
        pg.click('#occLr')
        pg.select_option('#occBore', '100A')
        pg.wait_for_timeout(200)

        # ── ③ 탭 2: 각도 구하기 ──
        print('\n③ 탭 2 `각도 구하기` — 가로 800 · 세로 600 → 빗변 1000.0 · 각도 36.9°(약 37°) · 엘보 50.8(37° 51.0) · 절단 898.4')
        pg.click('#occTabAngle')
        pg.wait_for_timeout(200)
        s6 = pg.evaluate("() => window.__calcState()")
        check('탭 전환 — `각도 구하기` 활성 · 입력칸 가로/세로/갭 · 안내(둘 다 넣어 주세요) · 탭 1 값 유지(숨김)',
              s6['tab'] == 'angle' and s6['activeTab'] == 'occTabAngle' and s6['pane45Hidden'] and not s6['paneAngleHidden']
              and s6['resultHasGuide'] and s6['copyDisabled'] and '둘 다 넣어 주세요' in s6['resultText'],
              f"tab={s6['tab']} result={s6['resultText'][:60]}")
        pg.fill('#occHAngle', '800')
        pg.fill('#occVAngle', '600')
        pg.wait_for_timeout(220)
        s7 = pg.evaluate("() => window.__calcState()")
        m7 = s7['model']
        check('100A/LR · 800×600 — 빗변 1000.000mm · 각도 36.870°(정수 37°) · 엘보 1개 50.800mm(37° 기준 50.992) · 절단 898.400mm',
              abs(m7['hyp'] - 1000.0) < 1e-9 and abs(m7['angleDeg'] - 36.8698976) < 1e-4 and m7['angleInt'] == 37
              and abs(m7['elbow'] - 50.8) < 1e-6 and abs(m7['elbowInt'] - 50.9923) < 1e-3
              and abs(m7['cut'] - 898.4) < 1e-6 and m7['valid'],
              f"hyp={m7['hyp']:.3f} angle={m7['angleDeg']:.4f} elbow={m7['elbow']:.4f} elbowInt={m7['elbowInt']:.4f} cut={m7['cut']:.4f}")
        check('결과 표시 — 898.4mm(현장 반올림 898mm) · 각도 36.9°(약 37°) · 엘보 50.8mm(약 37° 기준 51.0mm) · 빗변 1000.0mm',
              '898.4' in s7['resultText'] and '898mm' in s7['resultText'] and '36.9°' in s7['resultText']
              and '약 37°' in s7['resultText'] and '50.8 mm' in s7['resultText'] and '51.0 mm' in s7['resultText']
              and '1000.0 mm' in s7['resultText'],
              s7['resultText'][:140])
        copy7 = s7['copyText']
        check('복사 문구 — `[100A · LR] 가로 800 · 세로 600 → 빗변 1000.0mm · 각도 36.9°(약 37°) · 엘보 50.8×2 · 절단 898.4mm`',
              copy7 == '[100A · LR] 가로 800 · 세로 600 → 빗변 1000.0mm · 각도 36.9°(약 37°) · 엘보 50.8×2 · 절단 898.4mm', copy7)
        check('SVG 도해(각도) — `빗변 1000.0`·`✂ 절단 898.4`·`36.9°`·`(약 37°)`·엘보 50.8 양쪽 2선·가로 800·세로 600 · 글자 잘림 0',
              '빗변 1000.0' in s7['svgTexts'] and '✂ 절단 898.4' in s7['svgTexts'] and '36.9°' in s7['svgTexts']
              and '(약 37°)' in s7['svgTexts'] and s7['svgTexts'].count('엘보 50.8') == 2 and '가로 800' in s7['svgTexts']
              and '세로 600' in s7['svgTexts'] and s7['svgHasElbows'] == 2 and s7['svgHasCut'] == 1 and not s7['svgClipped'],
              f"texts={s7['svgTexts']} clipped={s7['svgClipped']}")
        shot(pg, 'preview-v157-angle.png')

        # ── ④ 복사 버튼 동작 ──
        print('\n④ 📋 결과 복사 — 클립보드 한 줄 요약 · 완료 문구 표시')
        pg.evaluate("() => navigator.clipboard.writeText('')")
        pg.click('#occCopy')
        pg.wait_for_timeout(280)
        s8 = pg.evaluate("() => window.__calcState()")
        clip = pg.evaluate("() => navigator.clipboard.readText()")
        check('복사 클릭 — 클립보드 내용 = 한 줄 요약 · 버튼 `✓ 복사됨` · 상태 문구 `✓ 클립보드에 복사됨`',
              clip == copy7 and '복사됨' in s8['copyBtnText'] and '클립보드에 복사됨' in s8['copyMsg'],
              f"clip={clip!r} btn={s8['copyBtnText']!r} msg={s8['copyMsg']!r}")
        pg.wait_for_timeout(2200)
        s9 = pg.evaluate("() => window.__calcState()")
        check('2초 뒤 버튼 원래 문구 `📋 결과 복사`로 돌아온다',
              s9['copyBtnText'] == '📋 결과 복사' and not s9['copyMsg'], f"btn={s9['copyBtnText']!r}")

        # ── ⑤ SR · 각도 / 0 이하 경고 / 잘못된 입력 ──
        print('\n⑤ 경고·안내 — SR 각도 · 너무 짧은 거리(절단 ≤ 0) · 0/빈칸 입력 · 복사 차단')
        pg.click('#occSr')
        pg.wait_for_timeout(200)
        s10 = pg.evaluate("() => window.__calcState()")
        check('SR(100A) · 800×600 — R 101.6mm · 엘보 33.9mm · 절단 932.3mm · 결과 `숏 1.0D (SR)`',
              abs(s10['model']['R'] - 101.6) < 1e-9 and abs(s10['model']['elbow'] - 33.9) < 0.05
              and '932.3' in s10['resultText'] and '숏 1.0D (SR)' in s10['resultText'],
              f"R={s10['model']['R']} elbow={s10['model']['elbow']:.4f} cut={s10['model']['cut']:.3f}")
        pg.click('#occLr')
        pg.fill('#occHAngle', '80')
        pg.fill('#occVAngle', '80')
        pg.wait_for_timeout(200)
        s11 = pg.evaluate("() => window.__calcState()")
        check('너무 짧은 거리(80×80 → 빗변 113.1mm < 엘보 2개 126.3mm) — 절단 −13.1mm 경고 표시 · 빨간 결과 · 복사 비활성',
              s11['model']['valid'] is False and s11['model']['tooShort'] is True and s11['resultHasWarn']
              and s11['resultHasBad'] and s11['copyDisabled'] and '거리가 너무 짧습니다' in s11['resultText']
              and '−' not in s11['resultText'][:0] and '-13.1' in s11['resultText'],
              f"cut={s11['model']['cut']:.3f} warn={s11['model']['warn'][:60]}")
        check('SVG 도해(절단 불가) — `✂ 절단 불가`·빨간 점선(초록 절단선 0)',
              any('✂ 절단 불가' in t for t in s11['svgTexts']) and s11['svgHasRedCut'] == 1 and s11['svgHasCut'] == 0,
              str(s11['svgTexts']))
        pg.fill('#occHAngle', '0')
        pg.wait_for_timeout(200)
        s12 = pg.evaluate("() => window.__calcState()")
        check('가로 0(각도 0°) — `가로(수평거리)는 0보다 큰 숫자로…` 안내 · 결과 없음 · 복사 비활성',
              s12['resultHasGuide'] and '0보다 큰 숫자' in s12['resultText'] and s12['copyDisabled']
              and not s12['resultHasWarn'] and 'svg' not in s12['resultText'],
              s12['resultText'][:80])
        pg.fill('#occHAngle', '-10')
        pg.fill('#occVAngle', '600')
        pg.wait_for_timeout(200)
        s13 = pg.evaluate("() => window.__calcState()")
        check('음수 입력 — `0보다 큰 숫자로…` 안내 · 복사 비활성',
              s13['resultHasGuide'] and '0보다 큰 숫자' in s13['resultText'] and s13['copyDisabled'], s13['resultText'][:80])
        pg.click('#occTab45')
        pg.fill('#occH45', '')
        pg.fill('#occV45', '50')
        pg.fill('#occGap45', '0')
        pg.wait_for_timeout(200)
        s14 = pg.evaluate("() => window.__calcState()")
        check('탭 1 · 세로 50mm → 절단 −56.3mm — 경고 · 빨간 결과 · 복사 비활성',
              s14['model']['tooShort'] and s14['resultHasWarn'] and s14['resultHasBad'] and s14['copyDisabled']
              and '-56.3' in s14['resultText'] and '거리가 너무 짧습니다' in s14['resultText'],
              f"cut={s14['model']['cut']:.3f}")
        pg.fill('#occGap45', '-1')
        pg.wait_for_timeout(200)
        s15 = pg.evaluate("() => window.__calcState()")
        check('루트 갭 음수 — `루트 갭은 0 이상의 숫자로…` 안내 · 복사 비활성',
              s15['resultHasGuide'] and '루트 갭은 0 이상' in s15['resultText'] and s15['copyDisabled'], s15['resultText'][:70])
        pg.fill('#occGap45', '0')
        pg.fill('#occV45', '')
        pg.wait_for_timeout(200)
        s16 = pg.evaluate("() => window.__calcState()")
        check('빈 입력 — `세로(높이차) 또는 가로(수평거리) 중 하나만 넣어도 계산합니다.` 안내 · 도해 자리 안내 · 복사 비활성',
              s16['resultHasGuide'] and '하나만 넣어도' in s16['resultText'] and s16['copyDisabled']
              and '치수를 넣으면' in pg.inner_text('#occDiagram'),
              s16['resultText'][:80])

        # ── ⑥ 닫기(✕·배경·ESC·뒤로가기) · 3D 장면·선택 불변 ──
        print('\n⑥ 닫기(✕ · 배경 탭 · ESC · 뒤로가기) — 3D 장면·선택·커서는 그대로')
        pg.fill('#occV45', '600')
        pg.wait_for_timeout(150)
        pg.click('#occClose')
        pg.wait_for_timeout(200)
        a1 = pg.evaluate("() => window.__calcState()")
        after1 = pg.evaluate("() => window.__sceneSnap()")
        check('✕ 닫기 버튼 — 닫힘 · 3D 장면 불변 — 배관 2 · 장비 1 · 선택 유지 · 카메라 위치·중심 그대로',
              not a1['open'] and after1['pipes'] == before['pipes'] == 2 and after1['eq'] == before['eq'] == 1
              and after1['selection'] == before['selection'] and after1['mode'] == before['mode']
              and max(abs(after1['cam']['p'][i] - before['cam']['p'][i]) for i in range(3)) < 1e-6
              and max(abs(after1['cam']['t'][i] - before['cam']['t'][i]) for i in range(3)) < 1e-6,
              f"before={before['selection']} after={after1['selection']} cam={after1['cam']}")
        # 배경 탭
        pg.click('#btnDrawer')
        pg.wait_for_timeout(400)
        pg.click('#btnOffsetCalcDrawer')
        pg.wait_for_timeout(350)
        pg.mouse.click(195, 18)
        pg.wait_for_timeout(250)
        a2 = pg.evaluate("() => window.__calcState()")
        check('배경 탭 — 계산기 닫힘', not a2['open'], str(a2['open']))
        # ESC
        pg.click('#btnDrawer')
        pg.wait_for_timeout(400)
        pg.click('#btnOffsetCalcDrawer')
        pg.wait_for_timeout(350)
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(250)
        a3 = pg.evaluate("() => window.__calcState()")
        check('ESC — 계산기 닫힘(3D 선택은 그대로)', not a3['open'] and pg.evaluate("() => window.__sceneSnap().selection") == before['selection'], '')
        # 뒤로가기(popstate) — 열면 히스토리 항목을 하나 깔고 뒤로가기가 계산기만 닫는다
        pg.click('#btnDrawer')
        pg.wait_for_timeout(400)
        pg.click('#btnOffsetCalcDrawer')
        pg.wait_for_timeout(350)
        hist0 = pg.evaluate("() => history.length")
        pg.evaluate("() => history.back()")
        pg.wait_for_timeout(500)
        a4 = pg.evaluate("() => ({ open: window.__app.offsetCalc.isOpen(), url: location.href })")
        check('뒤로가기 — 계산기만 닫히고 페이지 유지 · 3D 선택 유지',
              (not a4['open']) and 'index.html' in a4['url'] and pg.evaluate("() => window.__sceneSnap().selection") == before['selection'],
              f"open={a4['open']} hist={hist0}→{pg.evaluate('() => history.length')}")

        # ── ⑦ 예시 도면 회귀 ──
        print('\n⑦ 회귀 — 예시 도면 불러오기 · 기존 v156 핀치/탭 차단 상태')
        pg.evaluate("() => { const a = window.__app; try { a.closeModal(); } catch (e) {} a.loadExample(); a.setMode('3d', true); }")
        pg.wait_for_timeout(700)
        ex = pg.evaluate("() => ({ eq: window.__app.state.equipment.length, pipes: window.__app.state.pipes.length })")
        check('예시 도면 불러오기 회귀 — 장비·배관 생성 · 오류 0', ex['eq'] >= 3 and ex['pipes'] >= 2, str(ex))
        pinch = pg.evaluate("""() => { const a = window.__app; return {
            hasPivot: typeof a.pinchPivotTarget === 'function', hasBlock: typeof a.multiTouchTapBlocked === 'function',
            hasGuard: typeof a.pinchGuardActive === 'function', guardMs: a.MULTI_TAP_GUARD_MS }; }""")
        check('v156 핀치 핵심 코드 유지 — pinchPivotTarget · multiTouchTapBlocked · pinchGuardActive · 300ms',
              pinch['hasPivot'] and pinch['hasBlock'] and pinch['hasGuard'] and pinch['guardMs'] == 300, str(pinch))

        check('모바일 콘솔·페이지 에러 0', not errs and not perrs, f'console={errs[:3]} page={perrs[:3]}')
        c.close()

        # ── ⑧ 데스크톱 1280×900 — 상단 바 ⚙ 옆 버튼 · 가운데 모달 ──
        print('\n⑧ 데스크톱 1280×900 — 상단 바 ⚙ 옆 `🧮 오프셋 계산기` · 상단 바 넘침 0 · 가운데 모달')
        c2 = b.new_context(viewport={'width': 1280, 'height': 900})
        c2.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        p2 = c2.new_page()
        errs2 = []
        p2.on('console', lambda m: errs2.append(m.text[:200]) if m.type == 'error' else None)
        p2.on('pageerror', lambda e: errs2.append('PERR ' + str(e)[:200]))
        p2.goto(f'{base}/index.html?v=157', wait_until='networkidle')
        p2.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        p2.wait_for_timeout(600)
        p2.evaluate(SETUP)
        d0 = p2.evaluate("""() => { const tb = document.querySelector('#topbar');
          const ct = document.querySelector('#btnOffsetCalc'); const dc = document.querySelector('#btnOffsetCalcDrawer');
          const r = ct.getBoundingClientRect(); const st = document.querySelector('#btnSettings').getBoundingClientRect();
          return { calcDisp: getComputedStyle(ct).display, drawerDisp: getComputedStyle(dc).display,
            scrollW: tb.scrollWidth, clientW: tb.clientWidth, text: ct.textContent.trim(),
            calcRect: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)], settingsLeft: Math.round(st.left),
            over: Math.round(document.querySelector('.top-actions').getBoundingClientRect().right - innerWidth) }; }""")
        check('데스크톱 상단 바 — `🧮 오프셋 계산기` 버튼 보임(⚙ 바로 왼쪽) · 서랍 버튼 숨김 · 넘침 0',
              d0['calcDisp'] != 'none' and d0['drawerDisp'] == 'none' and d0['scrollW'] <= d0['clientW']
              and '🧮 오프셋 계산기' in d0['text'] and d0['calcRect'][2] <= d0['settingsLeft'] and d0['over'] <= 0,
              str(d0))
        p2.click('#btnOffsetCalc')
        p2.wait_for_timeout(350)
        d1 = p2.evaluate("() => window.__calcState()")
        check('데스크톱 모달 — 가운데(좌우 여백 > 0 · 위아래 여백 > 0) · 폭 520 · 가로 넘침 0',
              d1['open'] and d1['card']['l'] > 0 and d1['card']['r'] < 1280 and d1['card']['t'] > 0
              and d1['card']['w'] == 520 and not d1['cardOverflow'], str(d1['card']))
        p2.fill('#occV45', '600')
        p2.fill('#occH45', '800')
        p2.wait_for_timeout(200)
        shot(p2, 'preview-v157-desktop.png')
        d2 = p2.evaluate("() => window.__calcState()")
        check('데스크톱 결과 — 721.5mm · 도해 글자 잘림 0 · 콘솔 0',
              '721.5' in d2['resultText'] and not d2['svgClipped'] and not errs2,
              f"clipped={d2['svgClipped']} errs={errs2[:2]}")
        p2.keyboard.press('Escape')
        p2.wait_for_timeout(200)
        check('데스크톱 ESC — 닫힘', not p2.evaluate("() => window.__app.offsetCalc.isOpen()"), '')
        c2.close()

        # ── ⑨ 좁은 넓은 화면 1024 — 사이드바 버튼 · 상단 바 넘침 0 ──
        print('\n⑨ 1024×768(좁은 넓은 화면) — 사이드바 맨 위 버튼 · 상단 바 넘침 0')
        c3 = b.new_context(viewport={'width': 1024, 'height': 768})
        c3.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        p3 = c3.new_page()
        p3.goto(f'{base}/index.html?v=157', wait_until='networkidle')
        p3.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        p3.wait_for_timeout(500)
        d3 = p3.evaluate("""() => { const tb = document.querySelector('#topbar'); const ct = document.querySelector('#btnOffsetCalc');
          const dc = document.querySelector('#btnOffsetCalcDrawer'); const r = dc.getBoundingClientRect();
          return { scrollW: tb.scrollWidth, clientW: tb.clientWidth, calcDisp: getComputedStyle(ct).display,
            drawerDisp: getComputedStyle(dc).display, rect: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)] }; }""")
        check('1024 — 상단 버튼 숨김 · 사이드바 버튼 보임(보이는 영역 안) · 상단 바 넘침 0',
              d3['scrollW'] <= d3['clientW'] and d3['calcDisp'] == 'none' and d3['drawerDisp'] == 'flex'
              and d3['rect'][1] > 0 and d3['rect'][1] < 768 and d3['rect'][0] >= 0 and d3['rect'][2] <= 1024, str(d3))
        p3.click('#btnOffsetCalcDrawer')
        p3.wait_for_timeout(300)
        check('1024 — 사이드바 버튼으로 계산기 열림', p3.evaluate("() => window.__app.offsetCalc.isOpen()"), '')
        c3.close()
        b.close()
    httpd.shutdown()
    return errs, perrs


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
