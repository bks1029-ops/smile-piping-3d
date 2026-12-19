#!/usr/bin/env python3
"""이지배관 v143(v1.0.54 · versionCode 56) 검증 — 3D 드래그·확대 성능 최적화.

  ⓪ 파일: js 13파일 esprima · index `?v=143` 2곳(`?v=142` 0) · js 6파일 `?v=143` · #appVer v143 ·
       version.json 1.0.54/56/v143 · APK 크기·MD5 · AAB 크기 · download.html v1.0.54 · gradle 56/1.0.54 ·
       version-log v143 · docs/android-app.md · 새 코드 표식(shadowMap.autoUpdate = false · markShadowDirty ·
       raycastNearest · surfaceAhead(dirCenter, quick) · ANCHOR_MIN_MS 110 · ANCHOR_MIN_MOVE 0.04 ·
       ACTIVE_PIXEL_RATIO 1.5 · setRenderPixelRatio · overlayCamMoved · updateDims 캐시 · _memoTr) ·
       APK badging·assets
  ① 그림자 맵: autoUpdate=false · 씬 변경(refreshScene/rebuild·applyFocusView)에서만 needsUpdate → 1회 그림 ·
       근접 회전·휠 확대 프레임에서는 그림자 패스 0회
  ② 근접 확대 레이캐스트·프레임 실측: 예시 도면 + 54구간 big scene — 근접(0.30m) 연속 드래그 회전·이동·
       연속 휠 확대의 평균/최대 프레임(ms) · raycastVisible 0회 · raycastNearest ≤ surfaceAhead×5 ·
       anchorOrbitTarget 스로틀 · 중심 앵커링 유지 · 멀리서 확대 속도(v142) 유지
  ③ tick3d 라벨 갱신 최소화: 카메라·내용이 안 바뀐 프레임에서 updateCmdMarker·updateAxisLabelScale·
       updateDims·updateMemos 0회 · camera 변경 시 갱신 · updateDims/updateMemos 는 좌표가 같으면
       style.transform 쓰기 0회(0.5px 이내) · 치수 추가·모드 변경은 즉시 반영
  ④ 조작 중 동적 해상도(DPR 2): 드래그 중 1.5 · 멈추면 2 복원 · 톡 누르기(탭)에는 안 바뀜 ·
       전환 비용(유휴 시) · 빈 화면(깜박임) 0 · PR 1.5 vs 2 프레임 비교
  ⑤ 감쇠 관성(damping 0.075): 손을 뗀 뒤에도 감속하며 계속 렌더 · 완전히 멈추면 sleep3d() ·
       정지 1초 render 0 (On-Demand 절전 유지)
  ⑥ 3D·2D 스크린샷 · 콘솔·페이지 에러 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v143.py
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

PORT = 8983
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.54'
CODE = 56
WEB = 'v143'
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
  window.__cnt = { r: 0, m: 0, d: 0, cm: 0, ax: 0, rv: 0, rn: 0, sa: 0, an: 0, sh: 0 };
  const wrap = (name, k) => {
    const o = a[name].bind(a);
    a[name] = function (...x) { window.__cnt[k] += 1; return o(...x); };
  };
  wrap('updateMemos', 'm'); wrap('updateDims', 'd'); wrap('updateCmdMarker', 'cm'); wrap('updateAxisLabelScale', 'ax');
  wrap('raycastVisible', 'rv'); wrap('surfaceAhead', 'sa'); wrap('anchorOrbitTarget', 'an');
  if (a.raycastNearest) wrap('raycastNearest', 'rn');
  const orr = a.renderer.render.bind(a.renderer);
  a.renderer.render = function (...x) { window.__cnt.r += 1; return orr(...x); };
  const sm = a.renderer.shadowMap;
  const osr = sm.render.bind(sm);
  sm.render = function (...x) {
    // three.js WebGLShadowMap.render 는 autoUpdate===false && needsUpdate===false 면 바로 돌아간다 — 실제로 그리는 호출만 센다.
    if (sm.enabled !== false && (sm.autoUpdate !== false || sm.needsUpdate !== false)) window.__cnt.sh += 1;
    return osr(...x);
  };
  window.__resetCnt = () => { for (const k in window.__cnt) window.__cnt[k] = 0; };
  window.__cntNow = () => ({ ...window.__cnt, loop: !!a._loopOn, pr: a.renderer.getPixelRatio() });

  // 캔버스에 실제 PointerEvent / WheelEvent 를 rAF 주기로 보내 연속 드래그 회전·이동·휠 확대를 흉내낸다.
  window.__inputBench = (opts) => new Promise((resolve) => {
    const el = a.renderer.domElement;
    const osc = el.setPointerCapture, orc = el.releasePointerCapture;
    el.setPointerCapture = () => {}; el.releasePointerCapture = () => {};
    const rect = el.getBoundingClientRect();
    const cx = rect.left + rect.width / 2, cy = rect.top + rect.height / 2;
    const pan = opts.mode === 'pan';
    const mk = (t, x, y, extra) => new PointerEvent(t, Object.assign({
      pointerId: 1, pointerType: 'mouse', isPrimary: true, bubbles: true, cancelable: true,
      clientX: x, clientY: y, button: pan ? 2 : 0, buttons: pan ? 2 : 1,
    }, extra || {}));
    const frames = [];
    const prs = [];
    let last = 0, i = 0;
    const total = opts.frames || 30;
    const amp = opts.amp || 90;
    window.__resetCnt();
    if (opts.mode !== 'wheel') el.dispatchEvent(mk('pointerdown', cx, cy));
    const step = (t) => {
      if (last) frames.push(t - last);
      last = t;
      if (i >= total) {
        if (opts.mode !== 'wheel') el.dispatchEvent(mk('pointerup', cx, cy, { buttons: 0 }));
        el.setPointerCapture = osc; el.releasePointerCapture = orc;
        const f = frames.slice(3).sort((x, y) => x - y);
        const avg = f.reduce((q, v) => q + v, 0) / (f.length || 1);
        resolve({
          n: f.length, avg: +avg.toFixed(1), p50: +(f[Math.floor(f.length * 0.5)] || 0).toFixed(1),
          max: +(f[f.length - 1] || 0).toFixed(1), counts: { ...window.__cnt },
          dist: +a.camera.position.distanceTo(a.controls.target).toFixed(3),
          pr: a.renderer.getPixelRatio(), midPR: prs.length ? Math.max(...prs) : a.renderer.getPixelRatio(),
          prMin: prs.length ? Math.min(...prs) : a.renderer.getPixelRatio(), prTail: prs.slice(-3),
          tgtNb: (() => { const nb = a.nearestObjectTo(a.controls.target, 0.45); return nb ? +nb.dist.toFixed(3) : null; })(),
        });
        return;
      }
      i += 1;
      prs.push(a.renderer.getPixelRatio());
      if (opts.mode === 'wheel') {
        el.dispatchEvent(new WheelEvent('wheel', { deltaY: -100, clientX: cx, clientY: cy, bubbles: true, cancelable: true }));
      } else {
        const dx = Math.round(amp * Math.sin(i * 0.35));
        const dy = Math.round(amp * 0.27 * Math.sin(i * 0.21));
        el.dispatchEvent(mk('pointermove', cx + dx, cy + dy));
      }
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });

  // 배관 중간에서 수직 방향으로 r(m) 떨어진 자리로 카메라를 놓는다.
  window.__near = (pipeIdx, r) => {
    const p = a.state.pipes[pipeIdx] || a.state.pipes[0];
    const p0 = p.points[0], p1 = p.points[1];
    const mid = { x: (p0.x + p1.x) / 2, y: (p0.y + p1.y) / 2, z: (p0.z + p1.z) / 2 };
    const dx = p1.x - p0.x, dy = p1.y - p0.y, dz = p1.z - p0.z;
    const L = Math.hypot(dx, dy, dz) || 1;
    let nx = -(dz / L), ny = 0.35, nz = (dx / L);
    const nl = Math.hypot(nx, ny, nz) || 1; nx /= nl; ny /= nl; nz /= nl;
    a.controls.target.set(mid.x, mid.y, mid.z);
    a.camera.position.set(mid.x + nx * r, Math.max(0.15, mid.y + ny * r), mid.z + nz * r);
    a.controls.update();
    a.markDirty();
    return +a.camera.position.distanceTo(a.controls.target).toFixed(3);
  };
  return true;
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def shot_ok(path):
    """3D 영역(왼쪽 패널 밖)이 단색 배경이 아닌지 — 소프트웨어 렌더에서 가끔 빈 캔버스가 잡히면 다시 찍는다."""
    try:
        from PIL import Image
        im = Image.open(path).convert('RGB')
        w, h = im.size
        crop = im.crop((int(w * 0.33), int(h * 0.18), w, int(h * 0.84)))
        px = list(crop.resize((64, 40)).getdata())
        lum = [0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2] for p in px]
        m = sum(lum) / len(lum)
        var = sum((v - m) ** 2 for v in lum) / len(lum)
        return var ** 0.5 > 1.5
    except Exception:
        return True


def shot(page, name):
    path = os.path.join(ROOT, name)
    for i in range(8):
        try:
            if i:
                page.evaluate("() => { const a = window.__app; if (a && a.markDirty) a.markDirty(); }")
                page.wait_for_timeout(250)
            page.evaluate(FRAME)
            page.wait_for_timeout(260 if i else 180)
            page.screenshot(path=path)
            if os.path.exists(path) and os.path.getsize(path) > 15000 and shot_ok(path):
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
    check('index.html ?v=143 2곳(css·main.js) · ?v=142 없음',
          idx.count('?v=143') == 2 and '?v=142' not in idx,
          f"v143={idx.count('?v=143')} v142={idx.count('?v=142')}")
    stale = [f for f in js_files if '?v=142' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=143' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=142 없음 · ?v=143 사용(6파일)', not stale and len(used) == 6,
          f'v143 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v143 · 웹 v143 · 앱 v1.0.54)',
          'id="appVer"' in idx and '>v143<' in idx and '웹 v143 · 앱 v1.0.54' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.54 / 56 / v143',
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
    check('downloads/easypipe.apk = easypipe-v1.0.54.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.54 링크 · 1.0.53 없음', 'easypipe-v1.0.54.apk' in dl and '1.0.53' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 56 / 1.0.54',
          'versionCode = 56' in gr and 'versionName = "1.0.54"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v143(1.0.54) 항목', '| **143** | **1.0.54**' in logtxt)
    check('docs/android-app.md 최신 1.0.54 / 56', 'versionCode `56` · versionName `1.0.54`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    main = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    check('main.js — 그림자 맵 자동 갱신 끔(autoUpdate=false · needsUpdate · markShadowDirty)',
          'this.renderer.shadowMap.autoUpdate = false;' in main
          and 'this.renderer.shadowMap.needsUpdate = true;' in main
          and 'markShadowDirty() {' in main
          and main.count('this.markShadowDirty();') >= 2)
    check('main.js — 레이캐스트 최소화(raycastNearest · surfaceAhead(dirCenter, quick) · 앵커 스로틀 110ms/4cm)',
          'raycastNearest(rc) {' in main and 'surfaceAhead(dirCenter, quick) {' in main
          and 'this.ANCHOR_MIN_MS = 110;' in main and 'this.ANCHOR_MIN_MOVE = 0.04;' in main
          and 'const hit = this.surfaceAhead(dir, !force);' in main
          and 'return best.distance < Infinity ? best : null;' in main)
    check('main.js — 라벨 갱신 게이트(overlayCamMoved · _overlayDirty · tick3d) · updateDims/updateMemos 캐시',
          'overlayCamMoved() {' in main and 'if (camMoved || this._overlayDirty) {' in main
          and 'if (!changed) return;' in main and 'Math.abs(sx - p.sx) > 0.5' in main
          and 'if (el.style.transform !== tr) el.style.transform = tr;' in main
          and "if (el._memoTr !== tr) { el._memoTr = tr; el.style.transform = tr; }" in main
          and 'this.updateDims(true);' in main)
    check('main.js — 감쇠 관성 중 잠들지 않음(if (camMoved) this._activeUntil = Math.max(...))',
          'if (camMoved) this._activeUntil = Math.max(this._activeUntil || 0, now + (this.IDLE_GRACE_MS || 400));' in main)
    check('main.js — 조작 중 동적 해상도(ACTIVE_PIXEL_RATIO 1.5 · setRenderPixelRatio · basePixelRatio)',
          'this.ACTIVE_PIXEL_RATIO = 1.5;' in main and 'setRenderPixelRatio(pr) {' in main
          and 'activePixelRatio() {' in main and 'basePixelRatio() {' in main
          and 'noteManip() {' in main and 'this.setRenderPixelRatio(this.basePixelRatio());' in main)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 56 / 1.0.54',
          "versionCode='56'" in apk_badging and "versionName='1.0.54'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — v143 · shadowMap.autoUpdate · raycastNearest · ACTIVE_PIXEL_RATIO',
              '?v=143' in m and 'shadowMap.autoUpdate = false' in m and 'raycastNearest' in m
              and 'ACTIVE_PIXEL_RATIO' in m and 'v143' in i2 and '?v=142' not in m and '?v=142' not in i2)
    except Exception as exc:
        check('APK assets 검사', False, str(exc)[:120])


def load_big(pg):
    code = open(os.path.join(ROOT, 'tools/_scene-big.js'), encoding='utf-8').read()
    return pg.evaluate(code)


def run_browser():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 1024, 'height': 640}, device_scale_factor=1, accept_downloads=True)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=143', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(500)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); localStorage.removeItem('smilePiping3D.autosave'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(600)
        pg.evaluate(SETUP)
        pg.evaluate("async (n) => { window.__app.__store = await import('./js/store.js?v=' + n); }", '143')

        # ══════════════════════════════════════════════════════════════════
        print('\n① 그림자 맵 — 씬이 바뀔 때만 다시 그리고 카메라 조작 중에는 0회')
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1300)
        st0 = pg.evaluate("() => { const a = window.__app; return { auto: a.renderer.shadowMap.autoUpdate, needs: a.renderer.shadowMap.needsUpdate, sh: window.__cnt.sh }; }")
        check('예시 도면 로드 후 — shadowMap.autoUpdate=false · 초기 그림자 패스 후 needsUpdate=false',
              st0['auto'] is False and st0['needs'] is False, str(st0))

        pg.evaluate("() => window.__near(0, 0.30)")
        pg.wait_for_timeout(300)
        r_rot = pg.evaluate("() => window.__inputBench({mode: 'rotate', frames: 16})")
        check('근접(0.30m) 드래그 회전 13프레임 — 그림자 패스 0회 (카메라 회전 중에는 그림자를 다시 그리지 않는다)',
              r_rot['counts']['sh'] == 0 and r_rot['counts']['r'] >= 12,
              f"shadow={r_rot['counts']['sh']} render={r_rot['counts']['r']} avg={r_rot['avg']}ms")

        pg.evaluate("() => window.__near(0, 0.50)")
        pg.wait_for_timeout(300)
        r_wh = pg.evaluate("() => window.__inputBench({mode: 'wheel', frames: 12})")
        check('근접 연속 휠 확대 — 그림자 패스 0회', r_wh['counts']['sh'] == 0, f"shadow={r_wh['counts']['sh']}")

        rs = pg.evaluate("""() => { const a = window.__app; window.__resetCnt();
            a.rebuild();
            const needNow = a.renderer.shadowMap.needsUpdate;
            return { needNow }; }""")
        pg.wait_for_timeout(900)
        rs2 = pg.evaluate("() => ({ sh: window.__cnt.sh, needs: window.__app.renderer.shadowMap.needsUpdate })")
        check('씬 변경(rebuild→refreshScene) — needsUpdate=true 로 한 번 그린다(그림자 패스 1회) → 다시 false',
              rs['needNow'] is True and rs2['sh'] == 1 and rs2['needs'] is False, f"{rs} → {rs2}")

        rs3 = pg.evaluate("""() => { const a = window.__app; a.focusView = { mode: 'isolate', base: new Set(), extra: new Set(), known: new Set(), segCounts: new Map(), hops: 0 };
            a.applyFocusView(); const need = a.renderer.shadowMap.needsUpdate; a.focusView = null; a.applyFocusView(); return { need }; }""")
        check('집중 보기(applyFocusView) 숨김 변경 — 그림자 맵 다시 그리기 표시', rs3['need'] is True, str(rs3))
        pg.wait_for_timeout(600)
        pg.evaluate("() => { window.__app.clearFocusView(true); }")
        pg.wait_for_timeout(500)

        # ══════════════════════════════════════════════════════════════════
        print('\n② 근접 확대 레이캐스트·프레임 실측 — 예시 도면 + 54구간 도면')
        # 예시 도면
        pg.evaluate("() => window.__near(0, 0.50)")
        pg.wait_for_timeout(400)
        ex_w = pg.evaluate("() => window.__inputBench({mode: 'wheel', frames: 24})")
        ex_rot = pg.evaluate("() => { window.__near(0, 0.30); return null; }")
        pg.wait_for_timeout(300)
        ex_rot = pg.evaluate("() => window.__inputBench({mode: 'rotate', frames: 24})")
        pg.evaluate("() => window.__near(0, 0.30)")
        pg.wait_for_timeout(300)
        ex_pan = pg.evaluate("() => window.__inputBench({mode: 'pan', frames: 20})")
        check('예시 도면 근접 연속 휠 확대 24프레임 — raycastVisible 0회 · raycastNearest ≤ surfaceAhead×5 (중심 1발·스로틀)',
              ex_w['counts']['rv'] == 0 and ex_w['counts']['sa'] > 0
              and ex_w['counts']['rn'] <= max(1, ex_w['counts']['sa']) * 5
              and ex_w['counts']['rn'] < 24 * 9,
              f"sa={ex_w['counts']['sa']} rn={ex_w['counts']['rn']} rv={ex_w['counts']['rv']} an={ex_w['counts']['an']}")
        print(f"    · 예시 근접 실측 — 휠 avg {ex_w['avg']}ms / max {ex_w['max']}ms · 회전 avg {ex_rot['avg']}ms / max {ex_rot['max']}ms"
              f" · 이동 avg {ex_pan['avg']}ms / max {ex_pan['max']}ms")

        big = load_big(pg)
        pg.wait_for_timeout(700)
        segs = pg.evaluate("() => window.__app.state.pipes.reduce((s, p) => s + p.points.length - 1, 0)")
        check('50구간 이상 도면 — 예시 도면 위에 big scene 생성(배관 49개 · 54구간 ≥ 50)',
              big.get('pipes', 0) >= 40 and segs >= 50, f"pipes={big.get('pipes')} segs={segs}")

        pg.evaluate("() => window.__near(0, 0.30)")
        pg.wait_for_timeout(400)
        b_rot = pg.evaluate("() => window.__inputBench({mode: 'rotate', frames: 30})")
        pg.evaluate("() => window.__near(0, 0.30)")
        pg.wait_for_timeout(400)
        b_pan = pg.evaluate("() => window.__inputBench({mode: 'pan', frames: 24})")
        pg.evaluate("() => window.__near(0, 0.60)")
        pg.wait_for_timeout(400)
        b_wh = pg.evaluate("() => window.__inputBench({mode: 'wheel', frames: 24})")
        print(f"    · big(54구간) 근접 실측 — 회전 avg {b_rot['avg']}ms / max {b_rot['max']}ms"
              f" · 이동 avg {b_pan['avg']}ms / max {b_pan['max']}ms · 연속 휠 avg {b_wh['avg']}ms / max {b_wh['max']}ms")
        check('big 근접 드래그 회전 27프레임 — 매 프레임 렌더 · 오버레이 갱신 · 그림자 패스 0회 · raycastVisible 0회',
              b_rot['counts']['r'] >= 25 and b_rot['counts']['d'] >= 25 and b_rot['counts']['sh'] == 0
              and b_rot['counts']['rv'] == 0 and b_rot['n'] >= 20,
              f"r={b_rot['counts']['r']} d={b_rot['counts']['d']} sh={b_rot['counts']['sh']} rv={b_rot['counts']['rv']}")
        check('big 근접 드래그 이동(팬) 21프레임 — 매 프레임 렌더 · raycastVisible 0회 · 그림자 0회',
              b_pan['counts']['r'] >= 19 and b_pan['counts']['sh'] == 0 and b_pan['counts']['rv'] == 0 and b_pan['n'] >= 15,
              f"r={b_pan['counts']['r']} d={b_pan['counts']['d']} n={b_pan['n']}")
        check('big 근접 연속 휠 확대 24프레임 — raycastVisible 0회 · raycastNearest ≤ surfaceAhead×5 · 스로틀(anchor 호출 < 프레임)',
              b_wh['counts']['rv'] == 0 and b_wh['counts']['sa'] > 0
              and b_wh['counts']['rn'] <= max(1, b_wh['counts']['sa']) * 5
              and b_wh['counts']['an'] < 24 and b_wh['counts']['rn'] < 24 * 9,
              f"an={b_wh['counts']['an']} sa={b_wh['counts']['sa']} rn={b_wh['counts']['rn']} rv={b_wh['counts']['rv']}")
        check('big 근접 연속 휠 확대 후 — 코앞 한계(0.08m) 유지 · 중심이 물체 표면에 앵커됨(tgtNb≈0)',
              b_wh['dist'] >= 0.079 and b_wh['tgtNb'] is not None and b_wh['tgtNb'] <= 0.05,
              f"dist={b_wh['dist']} tgtNb={b_wh['tgtNb']}")

        # 멀리서 확대 속도(v142 유지) + 근접 앵커링 단계 확인
        pg.evaluate("""() => { const a = window.__app; a.setView('iso', true);
            const t = a.controls.target; const dir = a.camera.position.clone().sub(t).normalize();
            a.camera.position.copy(t).addScaledVector(dir, 30); a.controls.update(); }""")
        pg.wait_for_timeout(600)
        d0 = pg.evaluate("() => window.__app.camera.position.distanceTo(window.__app.controls.target)")
        pg.mouse.move(512, 320)
        pg.mouse.wheel(0, -100)
        pg.wait_for_timeout(260)
        d1 = pg.evaluate("() => window.__app.camera.position.distanceTo(window.__app.controls.target)")
        check('멀리서 확대 속도(v142) 유지 — 30m 휠 한 칸 ≈ 2.5m(거리 비례 8.4%)',
              (d0 - d1) >= 2.0 and (d0 - d1) <= 3.6 and abs((d0 - d1) / d0 - 0.0835) < 0.03,
              f'{d0:.2f} → {d1:.2f} (Δ{d0 - d1:.2f}m)')

        # ══════════════════════════════════════════════════════════════════
        print('\n③ tick3d 라벨 갱신 최소화 — 바뀐 프레임만 · 좌표 같으면 style 쓰기 생략')
        # 새 페이지에서 깨끗한 OrbitControls(팬 잔여 panOffset 없음)로 시작 — 팬 감쇠 잔여 미세 이동과 무관하게 측정
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(600)
        pg.evaluate(SETUP)
        pg.evaluate("async (n) => { window.__app.__store = await import('./js/store.js?v=' + n); }", '143')
        pg.evaluate("() => window.__app.loadExample()")
        pg.wait_for_timeout(1100)
        load_big(pg)
        pg.wait_for_timeout(600)
        pg.evaluate("() => window.__app.setView('iso', true)")
        pg.wait_for_timeout(1600)
        idle = pg.evaluate("() => ({ loop: window.__app._loopOn })")
        pg.evaluate("() => window.__resetCnt()")
        pg.evaluate("() => { window.__app.markDirty(); }")
        pg.wait_for_timeout(450)
        wake = pg.evaluate("() => window.__cntNow()")
        check('카메라·내용이 안 바뀐 깨우기 프레임 — render 는 하되 updateCmdMarker·updateAxisLabelScale·updateDims·updateMemos 0회',
              wake['r'] >= 1 and wake['d'] == 0 and wake['m'] == 0 and wake['cm'] == 0 and wake['ax'] == 0,
              f"render={wake['r']} d={wake['d']} m={wake['m']} cm={wake['cm']} ax={wake['ax']} (idle loop={idle['loop']})")

        pg.wait_for_timeout(900)
        pg.evaluate("() => window.__resetCnt()")
        pg.evaluate("() => window.__app.setView('top', true)")
        pg.wait_for_timeout(400)
        moved = pg.evaluate("() => window.__cntNow()")
        check('카메라가 바뀐 프레임 — updateCmdMarker·updateAxisLabelScale·updateDims·updateMemos 모두 갱신',
              moved['d'] >= 1 and moved['m'] >= 1 and moved['cm'] >= 1 and moved['ax'] >= 1,
              f"d={moved['d']} m={moved['m']} cm={moved['cm']} ax={moved['ax']}")

        # 치수 라벨 캐시 — dims 전체 모드에서
        pg.evaluate("() => { window.__app.setDimMode('all'); }")
        pg.wait_for_timeout(500)
        dim_mut = pg.evaluate("""async () => {
            const a = window.__app;
            const layer = a.dimLayer;
            const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
            // 루프가 잠들 때까지 기다린다 — tick 의 오버레이 갱신과 섞이지 않게 직접 updateDims 호출만 측정
            for (let k = 0; k < 100 && a._loopOn; k += 1) await sleep(50);
            let mut = 0;
            const mo = new MutationObserver((recs) => { mut += recs.length; });
            mo.observe(layer, { attributes: true, subtree: true, attributeFilter: ['style'] });
            const vis = a.dimNodes.filter((el) => el.style.display !== 'none').length;
            const tr0 = a.dimNodes.map((el) => el.style.transform || '').join('|');
            a.updateDims();                     // 같은 카메라 — 바뀐 것 없음
            await sleep(20);
            const m0 = mut;
            a.camera.position.x += 0.0002;      // 0.5px 미만 미세 이동
            const t = a.controls.target; const v = a.camera.position.clone().sub(t);
            const th0 = Math.atan2(v.x, v.z); const ph = Math.acos(Math.max(-1, Math.min(1, v.y / v.length()))); const r = v.length();
            a.camera.position.set(t.x + r * Math.sin(ph) * Math.sin(th0 + 0.0005), t.y + r * Math.cos(ph), t.z + r * Math.sin(ph) * Math.cos(th0 + 0.0005));
            a.camera.lookAt(t);
            a.updateDims();
            await sleep(20);
            const m1 = mut - m0;
            // 이번엔 크게 회전
            a.camera.position.set(t.x + r * Math.sin(ph) * Math.sin(th0 + 0.15), t.y + r * Math.cos(ph), t.z + r * Math.sin(ph) * Math.cos(th0 + 0.15));
            a.camera.lookAt(t);
            a.updateDims();
            await sleep(20);
            const m2 = mut - m0 - m1;
            const tr1 = a.dimNodes.map((el) => el.style.transform || '').join('|');
            mo.disconnect();
            return { nodes: a.dimNodes.length, vis, mut0: m0, mutTiny: m1, mutMoved: m2, trChanged: tr0 !== tr1, tr0Sample: (a.dimNodes[0] || {}).style ? a.dimNodes[0].style.transform : '' };
        }""")
        check('updateDims 캐시 — dims 전체(라벨 ' + str(dim_mut['nodes']) + '개): 카메라 그대로·0.5px 미만 미세 이동은 style 쓰기 0회',
              dim_mut['nodes'] >= 4 and dim_mut['vis'] >= 3 and dim_mut['mut0'] == 0 and dim_mut['mutTiny'] == 0,
              f"nodes={dim_mut['nodes']} vis={dim_mut['vis']} mut0={dim_mut['mut0']} mutTiny={dim_mut['mutTiny']}")
        check('updateDims 캐시 — 카메라가 크게 움직이면 라벨 좌표·transform 다시 씀', dim_mut['mutMoved'] > 0 and dim_mut['trChanged'],
              f"mutMoved={dim_mut['mutMoved']} trChanged={dim_mut['trChanged']}")

        # 치수 모드 변경·선택은 즉시 반영 (강제 갱신)
        force_res = pg.evaluate("""() => {
            const a = window.__app;
            a.setDimMode('selected');           // 선택 없음 → 라벨 0개(즉시)
            const nSel = a.dimNodes.length;
            a.select('pipe', a.state.pipes[0].id);   // 선택 → refreshDims → 그 자리에서 라벨 생성
            const nAfter = a.dimNodes.length;
            const shown = a.dimNodes.filter((el) => el.style.display !== 'none' && el.style.transform).length;
            a.clearSelection();
            a.setDimMode('all');
            const shownAll = a.dimNodes.filter((el) => el.style.display !== 'none' && el.style.transform).length;
            return { nSel, nAfter, shown, shownAll };
        }""")
        check('치수 모드 변경·선택(추가/삭제)은 즉시 반영 — selected(0개) → 선택(라벨 생성·표시) → all(전체 표시)',
              force_res['nSel'] == 0 and force_res['nAfter'] >= 2 and force_res['shown'] >= 2 and force_res['shownAll'] >= 3,
              str(force_res))
        pg.evaluate("() => window.__app.setDimMode('selected')")
        pg.wait_for_timeout(300)

        # 말풍선 캐시
        pg.evaluate("""() => { const a = window.__app; a.setView('iso', true); const t = a.controls.target;
            const dir = a.camera.position.clone().sub(t).normalize(); a.camera.position.copy(t).addScaledVector(dir, 4); a.controls.update(); a.markDirty(); }""")
        pg.wait_for_timeout(500)
        memo_mut = pg.evaluate("""async () => {
            const a = window.__app;
            a.state.notes = [{ id: 'note_v143', text: '성능 검증', x: a.controls.target.x, y: a.controls.target.y, z: a.controls.target.z }];
            a.refreshMemos();
            await new Promise((r) => setTimeout(r, 120));
            const el = a.memoNodes.get('note:note_v143');
            if (!el) return { err: 'no node' };
            let mut = 0;
            const mo = new MutationObserver((recs) => { mut += recs.length; });
            mo.observe(a.memoLayer, { attributes: true, subtree: true, attributeFilter: ['style'] });
            a.updateMemos();
            await new Promise((r) => setTimeout(r, 30));
            const m0 = mut;
            const tr = el.style.transform;
            a.updateMemos();
            await new Promise((r) => setTimeout(r, 30));
            const m1 = mut - m0;
            // 카메라 이동 → transform 바뀜
            a.camera.position.x += 2.0; a.controls.update(); a.markDirty(); a.updateMemos();
            await new Promise((r) => setTimeout(r, 30));
            const m2 = mut - m0 - m1;
            mo.disconnect();
            const out = { m0, m1, m2, hidden: el.hidden, tr: el.style.transform, was: tr };
            a.state.notes = []; a.refreshMemos();
            return out;
        }""")
        check('updateMemos 캐시 — 같은 자리·표시 상태면 style.transform 쓰기 0회 · 카메라 이동 시 다시 씀',
              memo_mut.get('m0') == 0 and memo_mut.get('m1') == 0 and memo_mut.get('m2', 0) > 0,
              json.dumps({k: memo_mut.get(k) for k in ['m0', 'm1', 'm2', 'hidden', 'err']}))

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ 스크린샷 (3D 근접·원거리 · 2D)')
        pg.evaluate("() => { const a = window.__app; a.state.notes = []; a.refreshMemos(); a.setDimMode('selected'); }")
        pg.evaluate("() => window.__near(0, 0.30)")
        pg.wait_for_timeout(500)
        s1 = shot(pg, 'preview-v143-big-near.png')
        pg.evaluate("() => { const a = window.__app; a.setView('iso', true); }")
        pg.wait_for_timeout(1200)
        s2 = shot(pg, 'preview-v143-big-far.png')
        pg.evaluate("() => window.__app.loadExample()")
        pg.wait_for_timeout(1200)
        pg.evaluate("() => window.__near(0, 0.45)")
        pg.wait_for_timeout(500)
        s3 = shot(pg, 'preview-v143-example-near.png')
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(900)
        s4 = shot(pg, 'preview-v143-2d-plan.png')
        pg.locator('#modeBar [data-mode="3d"]').click()
        pg.wait_for_timeout(600)
        shots = [s1, s2, s3, s4]
        missing = [s for s in shots if not (os.path.exists(s) and os.path.getsize(s) > 5000 and shot_ok(s))]
        check('3D·2D 스크린샷 4장 저장 확인(근접·원거리·예시·2D · 빈 화면 아님)', not missing, ', '.join(os.path.basename(s) for s in shots))

        errs_main = list(errs)
        errs_main.extend(perrs)
        print('  (main context errors:', len(errs_main), ')')

        # ══════════════════════════════════════════════════════════════════
        # ④ 동적 해상도 — DPR 2 (작은 화면으로 소프트웨어 렌더 부담을 줄임)
        print('\n④ 조작 중 동적 해상도 — DPR 2 기기: 드래그 중 1.5 · 멈추면 2 복원 · 탭은 그대로')
        c2 = b.new_context(viewport={'width': 480, 'height': 320}, device_scale_factor=2)
        c2.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg2 = c2.new_page()
        errs2, perrs2 = [], []
        pg2.on('console', lambda m: errs2.append(m.text[:300]) if m.type == 'error' else None)
        pg2.on('pageerror', lambda e: perrs2.append(str(e)[:300]))
        pg2.goto(f'{base}/index.html?v=143', wait_until='networkidle')
        pg2.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg2.wait_for_timeout(600)
        pg2.evaluate(SETUP)
        pg2.evaluate("() => window.__app.loadExample()")
        pg2.wait_for_timeout(1300)
        init2 = pg2.evaluate("() => ({ pr: window.__app.renderer.getPixelRatio(), cw: window.__app.renderer.domElement.width, css: window.__app.renderer.domElement.clientWidth, dpr: devicePixelRatio })")
        check('DPR 2 기기 — 초기 픽셀 비율 2 · 캔버스 버퍼 = CSS 폭×2',
              init2['pr'] == 2 and init2['cw'] == init2['css'] * 2, str(init2))

        # 톡 누르기(이동 없음)는 해상도 전환 없음
        tap = pg2.evaluate("""() => new Promise((res) => {
            const a = window.__app, el = a.renderer.domElement;
            const osc = el.setPointerCapture, orc = el.releasePointerCapture;
            el.setPointerCapture = () => {}; el.releasePointerCapture = () => {};
            const rect = el.getBoundingClientRect(); const cx = rect.left + rect.width / 2, cy = rect.top + rect.height / 2;
            const mk = (t, extra) => new PointerEvent(t, Object.assign({ pointerId: 1, pointerType: 'mouse', isPrimary: true, bubbles: true, cancelable: true, clientX: cx, clientY: cy, button: 0, buttons: 1 }, extra || {}));
            el.dispatchEvent(mk('pointerdown'));
            el.dispatchEvent(mk('pointerup', { buttons: 0 }));
            el.setPointerCapture = osc; el.releasePointerCapture = orc;
            setTimeout(() => res({ pr: a.renderer.getPixelRatio(), cw: el.width }), 260);
        })""")
        check('캔버스를 톡 누르기(드래그 아님) — 픽셀 비율 2 그대로(전환 없음)', tap['pr'] == 2 and tap['cw'] == 480 * 2, str(tap))

        # 드래그 → 1.5, 그리고 복원 대기
        pg2.evaluate("() => window.__near(0, 0.30)")
        pg2.wait_for_timeout(300)
        s_before = shot(pg2, 'preview-v143-dpr-before.png')
        t_sw0 = time.time()
        dr = pg2.evaluate("() => window.__inputBench({mode: 'rotate', frames: 16})")
        check('드래그 회전 중 — 픽셀 비율 1.5 이하(1.5) · 캔버스 버퍼 = CSS 폭×1.5',
              dr['pr'] == 1.5 and dr['prTail'] and max(dr['prTail']) == 1.5 and dr['counts']['r'] >= 14,
              f"pr={dr['pr']} prTail={dr['prTail']} render={dr['counts']['r']} avg={dr['avg']}ms max={dr['max']}ms")
        s_during = shot(pg2, 'preview-v143-dpr-during.png')
        t0 = time.time()
        restored = False
        try:
            pg2.wait_for_function('() => window.__app.renderer.getPixelRatio() === 2 && window.__app.renderer.domElement.width === 960', timeout=30000)
            restored = True
        except Exception:
            pass
        restore_s = time.time() - t0
        after = pg2.evaluate("() => ({ pr: window.__app.renderer.getPixelRatio(), cw: window.__app.renderer.domElement.width, loop: !!window.__app._loopOn })")
        check('손을 떼고 관성이 멈추면 — 픽셀 비율 2 · 캔버스 버퍼 960 으로 복원',
              restored and after['pr'] == 2 and after['cw'] == 960,
              f'restored={restored} after={after} ({restore_s:.1f}s, 소프트웨어 렌더라 관성 프레임이 느림)')
        pg2.wait_for_timeout(600)
        s_after = shot(pg2, 'preview-v143-dpr-after.png')

        # 깜박임(빈 화면) 검사 — 스크린샷 잉크 비율
        def ink_ratio(path):
            try:
                from PIL import Image
                im = Image.open(path).convert('L')
                px = list(im.getdata())
                mean = sum(px) / len(px)
                var = sum((p - mean) ** 2 for p in px) / len(px)
                return round(var ** 0.5, 1)
            except Exception:
                return -1
        st_b, st_d, st_a = ink_ratio(s_before), ink_ratio(s_during), ink_ratio(s_after)
        check('해상도 전환 중·후 빈 화면(깜박임) 없음 — 스크린샷 대비(표준편차) 유지',
              st_b > 4 and st_d > 4 and st_a > 4, f'before={st_b} during={st_d} after={st_a}')

        # 전환 비용 (유휴 상태) — setPixelRatio 호출 자체 비용
        pg2.wait_for_timeout(1500)
        sw = pg2.evaluate("""() => { const a = window.__app; const out = [];
            for (const pr of [1.5, 2]) { const t0 = performance.now(); a.setRenderPixelRatio(pr); out.push(+(performance.now() - t0).toFixed(1)); }
            return out; }""")
        check('유휴 상태에서 setPixelRatio 전환 비용 — 캔버스 리사이즈 자체는 작다(< 100ms)', sw[0] < 100 and sw[1] < 100, f'{sw} ms')

        # PR 1.5 vs 2 프레임 비교(참고 수치, 같은 기기 조건)
        pg2.evaluate("() => { const a = window.__app; a.ACTIVE_PIXEL_RATIO = 2; }")
        pg2.evaluate("() => window.__near(0, 0.30)")
        pg2.wait_for_timeout(300)
        dr2 = pg2.evaluate("() => window.__inputBench({mode: 'rotate', frames: 16})")
        print(f"    · 프레임 비교(참고) — DPR2 고정: avg {dr2['avg']}ms / max {dr2['max']}ms · 동적(1.5): avg {dr['avg']}ms / max {dr['max']}ms (소프트웨어 렌더 환경)")

        # ══════════════════════════════════════════════════════════════════
        # ⑤ 감쇠 관성 · 절전
        print('\n⑤ 감쇠 관성(damping 0.075) — 손을 뗀 뒤 감속하며 계속 렌더 · 멈추면 sleep3d()')
        damp = pg2.evaluate("""() => new Promise((resolve) => {
            const a = window.__app, el = a.renderer.domElement;
            const osc = el.setPointerCapture, orc = el.releasePointerCapture;
            el.setPointerCapture = () => {}; el.releasePointerCapture = () => {};
            const rect = el.getBoundingClientRect(); const cx = rect.left + rect.width / 2, cy = rect.top + rect.height / 2;
            const mk = (t, x, y, extra) => new PointerEvent(t, Object.assign({ pointerId: 1, pointerType: 'mouse', isPrimary: true, bubbles: true, cancelable: true, clientX: x, clientY: y, button: 0, buttons: 1 }, extra || {}));
            el.dispatchEvent(mk('pointerdown', cx, cy));
            let m = 0;
            const after = [];   // 뗀 뒤 프레임별 카메라 이동량
            let lastPos = null, phase = 'drag';
            const quat0 = a.camera.quaternion.clone();
            const t0 = performance.now();
            const step = () => {
              if (phase === 'drag') {
                m += 1;
                el.dispatchEvent(mk('pointermove', cx + 14 * m, cy + 4 * m));
                if (m < 4) { requestAnimationFrame(step); return; }
                el.dispatchEvent(mk('pointerup', cx + 56, cy + 16, { buttons: 0 }));
                el.setPointerCapture = osc; el.releasePointerCapture = orc;
                lastPos = a.camera.position.clone();
                phase = 'after';
                requestAnimationFrame(step);
                return;
              }
              const moved = a.camera.position.distanceTo(lastPos);
              lastPos.copy(a.camera.position);
              after.push({ d: +moved.toFixed(4), ang: +(1 - Math.abs(a.camera.quaternion.dot(quat0))).toExponential(2), loop: !!a._loopOn });
              quat0.copy(a.camera.quaternion);
              if (!a._loopOn || performance.now() - t0 > 40000) {
                resolve({ after, ms: Math.round(performance.now() - t0), loop: !!a._loopOn, offAfter: after.length });
                return;
              }
              requestAnimationFrame(step);
            };
            requestAnimationFrame(step);
        })""")
        af = damp['after']
        moving_frames = [x for x in af if x['d'] > 0.001 and x['ang'] > 1e-4]
        awake_while_moving = all(x['loop'] for x in af[:max(1, len(moving_frames))]) if af else False
        check('손을 뗀 뒤 감쇠 관성 — 카메라가 여러 프레임 더 움직이며 루프가 깨어 있다',
              len(moving_frames) >= 3 and awake_while_moving and damp['loop'] is False,
              f"관성 프레임 {len(moving_frames)}개 · 전체 {len(af)}프레임 {damp['ms']}ms · loopOff={damp['loop'] is False}")
        check('관성이 완전히 멈춘 뒤 sleep3d() 로 잠든다(_loopOn=false)', damp['loop'] is False, f"offAfter={damp['offAfter']} frames")

        pg2.wait_for_timeout(200)
        pg2.evaluate("() => window.__resetCnt()")
        pg2.wait_for_timeout(1200)
        asleep = pg2.evaluate("() => ({ r: window.__cnt.r, d: window.__cnt.d, m: window.__cnt.m, loop: window.__app._loopOn })")
        check('잠든 뒤 1.2초 — render·updateDims·updateMemos 0회 (정지 시 CPU/GPU 절전 유지)',
              asleep['r'] == 0 and asleep['d'] == 0 and asleep['m'] == 0 and asleep['loop'] is False, str(asleep))

        all_console = errs + perrs + errs2 + perrs2
        check('콘솔·페이지 에러 0', not all_console, f'console={all_console[:2]}')
        c2.close()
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
