#!/usr/bin/env python3
"""이지배관 v151(v1.0.62 · versionCode 64) 검증 — 미세 각도 배관 명령 시 불필요한 엘보 차단.

사용자 지적(2026-12-21 `34856`): 90° 엘보 출구에서 카메라가 5~20° 어긋난 채
`50a 오른 100` 을 치면 원치 않는 10° 짜리 엘보가 자동으로 끼어 배관이 꺾였다
(`"엘보가 붙으면 안돼 / 배관을 그린다고 명령했는데 왜 마음대로 엘보를 그려"`).

  ⓪ 파일: js 13파일 esprima · index `?v=151` 2곳(`?v=150` 0) · js `?v=151`(6파일) · #appVer v151 ·
       version.json 1.0.62/64/v151 · APK 크기·MD5·badging · AAB · download.html v1.0.62 ·
       build.gradle 64/1.0.62 · version-log v151 · docs/android-app.md · 코드 표식(v151) · v150 표식 유지 · APK assets
  ① 90° 엘보 출구 + 카메라 10° 어긋 — `50a 오른 100` → 엘보 추가 0 · 배관 1개 0.100m · 화면 실제 오른쪽(dot ≥ 0.999) · 시작점 = 엘보 출구 0.000m
  ② 90° 엘보 출구 + 카메라 18° 어긋 — `50a 오른 100` → 엘보 추가 0 · 배관 1개 0.100m
  ③ 직관 끝 + 카메라 15° 어긋 — `오른 500` → 엘보 추가 0 · 배관 1개 0.500m · 0.000m
  ④ 큰 꺾임은 기존처럼 엘보 1개 — 90°(`elbow`) · 70°(임의 각도 `bend` 70) · 45°(`elbow45`) · 양끝 0.000m
  ⑤ v150 핵심 회귀 — 등각 시점 `50a 오른 500` = screenRight · `앞 500` → 90° 엘보 1개 · 45° 엘보 대각선 출구 재현 → 90° 엘보 1개
  ⑥ 프리뷰 스크린샷(preview-v151-no-extra-elbow.png) — 엘보 출구 10° 어긋 직관(엘보 추가 0) + 이어 90° 꺾임 엘보 1개
  ⑦ 예시 도면 회귀 · 콘솔·페이지 에러 0
  (별도 회귀: `verify-v150.py --browser-only` · `verify-v149.py --browser-only`)

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v151.py
"""
import functools
import hashlib
import http.server
import json
import math
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8995
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.62'
CODE = 64
WEB = 'v151'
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
  window.__three = await import('./vendor/three.module.js');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
  hide(['#drawer', '#toastHost', '#viewHud', '#hud', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#drawHud', '#handTip']);
  if (a.cmdMarker) a.cmdMarker.visible = false;
  window.__camAt = (x, y, z, tx, ty, tz) => { const a = window.__app; a.camAnim = null;
    a.camera.position.set(x, y, z); a.controls.target.set(tx, ty, tz); a.controls.update(); a.markDirty && a.markDirty(); };
  window.__screenOf = (p) => { const r = a.renderer.domElement.getBoundingClientRect();
    const v = new window.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height }; };
  window.__tapAt = (p) => { const s = window.__screenOf(p); window.__app.handleCanvasTap({ clientX: s.x, clientY: s.y }); return s; };
  window.__toast = () => { const els = document.querySelectorAll('#toastHost .toast'); return els.length ? els[els.length - 1].textContent : ''; };
  window.__d3 = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z);
  window.__screenVecs = () => {
    const f = a.camera.getWorldDirection(new window.__three.Vector3()); f.y = 0; f.normalize();
    return { fwd: { x: f.x, y: 0, z: f.z }, right: { x: -f.z, y: 0, z: f.x } };
  };
  // 카메라의 화면 오른쪽(수평)이 +X 에서 beta° 틀어지게 카메라를 놓는다.
  //  beta>0 → right = (cos beta, 0, −sin beta) → +X 배관 끝에서의 방향 전환 사잇각(bend) = beta.
  window.__camRight = (beta, target) => {
    const b = beta * Math.PI / 180;
    const f = new window.__three.Vector3(-Math.sin(b), -0.55, -Math.cos(b)).normalize();
    a.camAnim = null;
    a.camera.position.set(target.x - f.x * 4, target.y - f.y * 4, target.z - f.z * 4);
    a.controls.target.set(target.x, target.y, target.z);
    a.controls.update();
    a.markDirty && a.markDirty();
  };
  window.__resetDraw = (opt) => {
    const o = opt || {};
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute && a.cancelLinkRoute(); a.clearSelection && a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    a.dirFrame = o.frame === 'plan' ? 'plan' : 'me';
    a.highlightPad && a.highlightPad();
    a.cmdBore = o.bore || '50A'; a.cmdConn = 'none'; a.cmdMaterial = 'carbon';
    a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.setCmdCursor({ x: 0, y: 0, z: 0 }, true);
    a.setView('iso', true);
    a.rebuild && a.rebuild();
  };
  // 90° 엘보 출구 씬 — 세로 50A 배관 위에 90° 엘보(inDir 아래→outDir +X), 커서 = 엘보 출구(legB) 끝.
  window.__sceneElbowExit = () => {
    const st = window.__store;
    window.__resetDraw({ frame: 'me' });
    const face = st.elbowDims('elbow', '50A').face;
    const E = { x: 0, y: 1.4 + face, z: 0 };
    const vp = st.makePipe({ name: '50A 세로관', bore: '50A', material: 'carbon', conn: 'none',
      points: [{ x: 0, y: 0.4, z: 0 }, { x: 0, y: 1.4, z: 0 }] });
    const el = st.makeEquipment('elbow', { name: 'EL-101 엘보', x: E.x, y: E.y, z: E.z, bore: '50A',
      inDir: [0, -1, 0], outDir: [1, 0, 0], color: '#2f6fed' });
    a.state.pipes.push(vp); a.state.equipment.push(el);
    a.rebuild();
    const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
    a.dirFrame = 'me'; a.highlightPad && a.highlightPad();
    a.cmdBore = '50A'; a.cmdConn = 'none'; a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.setCmdCursor(legB.tip, true);
    window.__elId = el.id; window.__elB = legB.tip; window.__elFace = face;
    return { E, legB: legB.tip, face, eq: a.state.equipment.length, pipes: a.state.pipes.length };
  };
  // 직관 끝 씬 — X축 50A 배관(−0.5→0), 커서 = (0,1,0).
  window.__scenePipeEnd = () => {
    const st = window.__store;
    window.__resetDraw({ frame: 'me' });
    const p2 = st.makePipe({ name: 'X관', bore: '50A', material: 'carbon', conn: 'none',
      points: [{ x: -0.5, y: 1, z: 0 }, { x: 0, y: 1, z: 0 }] });
    a.state.pipes.push(p2); a.rebuild();
    a.dirFrame = 'me'; a.highlightPad && a.highlightPad();
    a.cmdBore = '50A'; a.cmdConn = 'none'; a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.setCmdCursor({ x: 0, y: 1, z: 0 }, true);
    return { pipeId: p2.id, tip: { x: 0, y: 1, z: 0 } };
  };
  // 영상 34854 재현 — 45° 엘보의 대각선 출구(legB) 끝에 커서, 등각 시점, 내 시점 기준.
  window.__sceneVideo45 = () => {
    const st = window.__store;
    window.__resetDraw({ frame: 'me' });
    const s = Math.SQRT1_2, face = st.elbowDims('elbow45', '50A').face;
    const p1 = st.makePipe({ name: '대각관', bore: '50A', material: 'carbon', conn: 'none',
      points: [{ x: -0.8, y: 1, z: 0 }, { x: 0, y: 1, z: 0 }] });
    const el = st.makeEquipment('elbow45', { name: '45-101 45° 엘보', x: face, y: 1, z: 0, bore: '50A',
      inDir: [-1, 0, 0], outDir: [s, 0, s] });
    a.state.pipes.push(p1); a.state.equipment.push(el); a.rebuild();
    const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
    a.dirFrame = 'me'; a.highlightPad && a.highlightPad();
    a.cmdBore = '50A'; a.cmdConn = 'none'; a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.setCmdCursor(legB.tip, true);
    a.setView('iso', true);
    window.__vidElId = el.id; window.__vidLegB = legB.tip;
    return { legB: legB.tip, face };
  };
  // 마지막 배관 — 방향·길이·시작점·엘보 목록을 돌려준다.
  window.__last = (refTip) => {
    const st = window.__store;
    const sv = window.__screenVecs();
    const ps = a.state.pipes.map((p) => p.points.map((q) => ({ ...q })));
    const pNew = ps[ps.length - 1];
    const q0 = pNew[0], q1 = pNew[pNew.length - 1];
    const d = { x: q1.x - q0.x, y: q1.y - q0.y, z: q1.z - q0.z };
    const L = Math.hypot(d.x, d.y, d.z);
    const dotR = (d.x * sv.right.x + d.z * sv.right.z) / L;
    const dotF = (d.x * sv.fwd.x + d.z * sv.fwd.z) / L;
    const eqs = a.state.equipment.map((e) => {
      const fs = st.equipConnectFaces(e);
      const legA = fs.find((f) => f.nid === 'legA'), legB = fs.find((f) => f.nid === 'legB');
      return { id: e.id, t: e.type, bend: e.bend == null ? null : e.bend, name: e.name,
        x: e.x, y: e.y, z: e.z,
        legA: legA ? legA.tip : null, legB: legB ? legB.tip : null };
    });
    return { nPipes: ps.length, pts: pNew, d, L, dotR, dotF, sv, eq: eqs,
      gapTip: refTip ? window.__d3(q0, refTip) : null,
      gapStart: window.__d3(q0, { x: 0, y: 1, z: 0 }),
      cursor: { ...a.cmdCursor }, toast: window.__toast() };
  };
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def shot_ok(path, min_lum=8):
    try:
        from PIL import Image
        im = Image.open(path).convert('RGB')
        w, h = im.size
        crop = im.crop((int(w * 0.12), int(h * 0.10), int(w * 0.88), int(h * 0.82)))
        px = list(crop.resize((64, 64)).get_flattened_data())
        lum = [0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2] for p in px]
        m = sum(lum) / len(lum)
        return min_lum < m < 225
    except Exception:
        return True


def shot(page, name, retries=4, min_lum=8):
    path = os.path.join(ROOT, name)
    for i in range(retries):
        try:
            if i == 1:
                page.evaluate("() => { const a = window.__app; if (a.sceneLights && a.sceneLights.key) a.sceneLights.key.castShadow = false; a.markShadowDirty && a.markShadowDirty(); a.markDirty && a.markDirty(); }")
            page.evaluate(FRAME)
            page.wait_for_timeout(320 if i else 220)
            page.evaluate("() => { const a = window.__app; a.markDirty && a.markDirty(); }")
            page.wait_for_timeout(260)
            page.screenshot(path=path)
            if os.path.exists(path) and os.path.getsize(path) > 12000 and shot_ok(path, min_lum):
                return path
            print('   (스크린샷 빈 화면/어두움 — 다시', name, ')')
        except Exception as exc:
            print('   (스크린샷 재시도', name, str(exc)[:70], ')')
        page.wait_for_timeout(420)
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
    check('index.html ?v=151 2곳(css·main.js) · ?v=150 없음',
          idx.count('?v=151') == 2 and '?v=150' not in idx,
          f"v151={idx.count('?v=151')} v150={idx.count('?v=150')}")
    stale = [f for f in js_files if '?v=150' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=151' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=150 없음 · ?v=151 사용(6파일)', not stale and len(used) == 6,
          f'v151 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v151 · 웹 v151 · 앱 v1.0.62)',
          'id="appVer"' in idx and '>v151<' in idx and '웹 v151 · 앱 v1.0.62' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.62 / 64 / v151',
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
    check('downloads/easypipe.apk = easypipe-v1.0.62.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.62 링크 · 1.0.61 없음', 'easypipe-v1.0.62.apk' in dl and '1.0.61' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 64 / 1.0.62',
          'versionCode = 64' in gr and 'versionName = "1.0.62"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v151(1.0.62) 항목', '| **151** | **1.0.62**' in logtxt)
    check('docs/android-app.md 최신 1.0.62 / 64', 'versionCode `64` · versionName `1.0.62`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    mn = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    check('main.js — v151 표식 (bend < 25 → 엘보 없음 · auto/arbitrary bend >= 25)',
          'if (bend < 25) { wantElbow = null; return { face: 0, fixed: false }; }' in mn
          and '((bend >= 25 && bend < 175) ? \'elbow\' : null)' in mn
          and 'const arbitrary = Math.abs(bend - stdBend) > 5 && bend >= 25 && bend < 175;' in mn
          and 'v151 — 25° 미만의 미세한 방향 차이' in mn)
    check('main.js — v150 표식 유지 (viewVectors · dirToWorldVec · bendDeg)',
          'viewVectors() {' in mn and 'dirToWorldVec(axis, sign) {' in mn
          and 'const bendDeg = arbitrary ? bend : null;' in mn
          and 'if (bend <= 5)' not in mn)
    check('main.js — v149 표식 유지 (turnElbowTo · straight · aimEligible · pickaim)',
          'turnElbowTo(' in mn and 'data-act="pickaim"' in mn
          and 'const straight = !!(info && info.straight);' in mn
          and 'const aimEligible = spec.type === \'tee\' || isSideMounted(spec) || elbowLike;' in mn)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 64 / 1.0.62',
          "versionCode='64'" in apk_badging and "versionName='1.0.62'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — ?v=151 · bend < 25 · ?v=150 없음',
              '?v=151' in m and 'if (bend < 25)' in m and 'bend >= 25 && bend < 175' in m
              and 'v151' in i2 and '?v=150' not in m and '?v=150' not in i2)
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
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.fitAuto','off');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=151', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); localStorage.removeItem('smilePiping3D.autosave'); localStorage.removeItem('smilePiping3D.magnet'); localStorage.setItem('smilePiping3D.fitAuto','off'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        vp = pg.viewport_size
        check('뷰포트 390×844 모바일', vp['width'] == 390 and vp['height'] == 844, str(vp))
        pg.evaluate(SETUP)
        pg.evaluate("async (n) => { window.__store = await import('./js/store.js?v=' + n); window.__cmd = await import('./js/cmd.js?v=' + n); }", '151')

        # ══════════════════════════════════════════════════════════════════
        print('\n① 90° 엘보 출구 + 카메라 10° 어긋 — `50a 오른 100` → 엘보 추가 0 · 배관 1개 0.100m')
        s1 = pg.evaluate("() => { const s = window.__sceneElbowExit(); window.__camRight(10, s.legB); return s; }")
        pg.wait_for_timeout(200)
        sv1 = pg.evaluate("() => window.__screenVecs()")
        beta1 = pg.evaluate("() => { const sv = window.__screenVecs(); return Math.acos(Math.max(-1, Math.min(1, sv.right.x))) * 180 / Math.PI; }")
        pg.evaluate("() => { window.__app.lastRawCommand = ''; window.__app.runCommandLine('50a 오른 100'); }")
        pg.wait_for_timeout(220)
        t1 = pg.evaluate("() => window.__last(window.__elB)")
        check('셋업 — 엘보 출구 셋업(bend ≈ 10°) · 장비 1개(엘보) · 배관 1개 · 화면 오른쪽 +X에서 10°',
              abs(beta1 - 10) < 0.5 and s1['eq'] == 1 and s1['pipes'] == 1,
              f'beta={beta1:.2f}° eq={s1["eq"]} pipes={s1["pipes"]}')
        check('`50a 오른 100` — 엘보 추가 0(장비 1개 그대로) · 새 배관 1개(총 2)만',
              len(t1['eq']) == 1 and t1['eq'][0]['t'] == 'elbow' and t1['eq'][0]['bend'] is None and t1['nPipes'] == 2,
              f"eq={[(e['t'], e['bend']) for e in t1['eq']]} pipes={t1['nPipes']}")
        check('새 배관 0.100m · 화면 실제 오른쪽 방향(dot ≥ 0.999) · 수평 · 시작점 = 엘보 출구 0.000m',
              abs(t1['L'] - 0.1) < 0.001 and t1['dotR'] >= 0.999 and abs(t1['d']['y']) < 1e-6
              and t1['gapTip'] < 0.0005,
              f"L={t1['L']:.4f} dotR={t1['dotR']:.6f} gapTip={t1['gapTip']:.5f}")
        bend1 = pg.evaluate("() => { const t = window.__last(window.__elB); return Math.acos(Math.max(-1, Math.min(1, t.d.x / t.L))) * 180 / Math.PI; }")
        check('방향 전환각 ≈ 10°(미세) — 토스트에 엘보 없음', abs(bend1 - 10) < 0.8 and '엘보' not in t1['toast'],
              f'bend={bend1:.2f}° toast="{t1["toast"][:90]}"')

        # ══════════════════════════════════════════════════════════════════
        print('\n② 90° 엘보 출구 + 카메라 18° 어긋 — `50a 오른 100` → 엘보 추가 0 · 배관 1개 0.100m')
        s2 = pg.evaluate("() => { const s = window.__sceneElbowExit(); window.__camRight(18, s.legB); return s; }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('50a 오른 100')")
        pg.wait_for_timeout(220)
        t2 = pg.evaluate("() => window.__last(window.__elB)")
        bend2 = pg.evaluate("() => { const t = window.__last(window.__elB); return Math.acos(Math.max(-1, Math.min(1, t.d.x / t.L))) * 180 / Math.PI; }")
        check('`50a 오른 100` (18°) — 엘보 추가 0 · 배관 1개 0.100m · dot ≥ 0.999 · 시작점 0.000m',
              len(t2['eq']) == 1 and t2['eq'][0]['t'] == 'elbow' and t2['eq'][0]['bend'] is None
              and t2['nPipes'] == 2 and abs(t2['L'] - 0.1) < 0.001 and t2['dotR'] >= 0.999
              and abs(t2['d']['y']) < 1e-6 and t2['gapTip'] < 0.0005,
              f"eq={[(e['t'], e['bend']) for e in t2['eq']]} L={t2['L']:.4f} dotR={t2['dotR']:.6f} gapTip={t2['gapTip']:.5f}")
        check('방향 전환각 ≈ 18°(미세) — 토스트에 엘보 없음', abs(bend2 - 18) < 0.8 and '엘보' not in t2['toast'],
              f'bend={bend2:.2f}° toast="{t2["toast"][:90]}"')
        # 커서가 옮겨간 새 배관 끝에서 다시 10° 어긋 배관 → 여전히 엘보 0 (연속 미세 각도)
        s2b = pg.evaluate("() => { const a = window.__app; window.__camRight(10, { ...a.cmdCursor }); return { ...a.cmdCursor }; }")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__app.runCommandLine('50a 오른 100')")
        pg.wait_for_timeout(220)
        t2b = pg.evaluate("() => window.__last(window.__elB)")
        check('이어서 한 번 더 `50a 오른 100` — 여전히 엘보 추가 0 · 배관 0.100m 추가',
              len(t2b['eq']) == 1 and t2b['nPipes'] == 3 and abs(t2b['L'] - 0.1) < 0.001 and t2b['dotR'] >= 0.999,
              f"eq={len(t2b['eq'])} pipes={t2b['nPipes']} L={t2b['L']:.4f}")

        # ══════════════════════════════════════════════════════════════════
        print('\n③ 직관 끝 + 카메라 15° 어긋 — `오른 500` → 엘보 추가 0 · 배관 0.500m')
        s3 = pg.evaluate("() => { const s = window.__scenePipeEnd(); window.__camRight(15, s.tip); return s; }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('오른 500')")
        pg.wait_for_timeout(220)
        t3 = pg.evaluate("() => window.__last({ x: 0, y: 1, z: 0 })")
        bend3 = pg.evaluate("() => { const t = window.__last({ x: 0, y: 1, z: 0 }); return Math.acos(Math.max(-1, Math.min(1, t.d.x / t.L))) * 180 / Math.PI; }")
        check('직관 끝 15° — 엘보 0(장비 0개) · 새 배관 0.500m · dot ≥ 0.999 · 시작점 0.000m',
              len(t3['eq']) == 0 and t3['nPipes'] == 2 and abs(t3['L'] - 0.5) < 0.001
              and t3['dotR'] >= 0.999 and abs(t3['d']['y']) < 1e-6 and t3['gapStart'] < 0.0005,
              f"eq={len(t3['eq'])} L={t3['L']:.4f} dotR={t3['dotR']:.6f} gap={t3['gapStart']:.5f}")
        check('방향 전환각 ≈ 15°(미세) — 토스트에 엘보 없음', abs(bend3 - 15) < 0.8 and '엘보' not in t3['toast'],
              f'bend={bend3:.2f}° toast="{t3["toast"][:90]}"')

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 큰 꺾임은 기존처럼 엘보 1개 — 90° · 70° · 45°')
        # 90°
        a0 = pg.evaluate("() => { const s = window.__scenePipeEnd(); window.__camRight(90, s.tip); return s; }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('오른 500')")
        pg.wait_for_timeout(220)
        t4a = pg.evaluate("() => window.__last({ x: 0, y: 1, z: 0 })")
        e90 = t4a['eq'][0] if t4a['eq'] else None
        gA = pg.evaluate("() => window.__d3(window.__last({x:0,y:1,z:0}).eq[0].legA, { x: 0, y: 1, z: 0 })") if e90 else -1
        gB = pg.evaluate("() => { const t = window.__last({x:0,y:1,z:0}); return window.__d3(t.eq[0].legB, t.pts[0]); }") if e90 else -1
        check('90° (`오른 500`, beta 90°) — 90° 엘보 1개(bend 없음) · 새 배관 0.500m · 양끝 0.000m',
              len(t4a['eq']) == 1 and e90['t'] == 'elbow' and e90['bend'] is None and t4a['nPipes'] == 2
              and abs(t4a['L'] - 0.5) < 0.001 and t4a['dotR'] >= 0.999 and gA < 0.0005 and gB < 0.0005,
              f"eq={[(e['t'], e['bend']) for e in t4a['eq']]} L={t4a['L']:.4f} gA={gA:.5f} gB={gB:.5f}")
        # 70°
        pg.evaluate("() => { const s = window.__scenePipeEnd(); window.__camRight(70, s.tip); }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('오른 500')")
        pg.wait_for_timeout(220)
        t4b = pg.evaluate("() => window.__last({ x: 0, y: 1, z: 0 })")
        gA2 = pg.evaluate("() => window.__d3(window.__last({x:0,y:1,z:0}).eq[0].legA, { x: 0, y: 1, z: 0 })") if t4b['eq'] else -1
        gB2 = pg.evaluate("() => { const t = window.__last({x:0,y:1,z:0}); return window.__d3(t.eq[0].legB, t.pts[0]); }") if t4b['eq'] else -1
        eb = t4b['eq'][0] if t4b['eq'] else {}
        check('70° (`오른 500`, beta 70°) — 임의 각도 회전 엘보 1개(bend ≈ 70° · 이름 `° 엘보`) · 0.500m · 양끝 0.000m',
              len(t4b['eq']) == 1 and eb.get('t') == 'elbow' and eb.get('bend') is not None
              and abs(eb['bend'] - 70) <= 1.0 and '° 엘보' in (eb.get('name') or '')
              and abs(t4b['L'] - 0.5) < 0.001 and t4b['dotR'] >= 0.999 and gA2 < 0.0005 and gB2 < 0.0005,
              f"eq={[(e['t'], e['bend'], e['name']) for e in t4b['eq']]} L={t4b['L']:.4f} gA={gA2:.5f} gB={gB2:.5f}")
        # 45°
        pg.evaluate("() => { const s = window.__scenePipeEnd(); window.__camRight(45, s.tip); }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('오른 500')")
        pg.wait_for_timeout(220)
        t4c = pg.evaluate("() => window.__last({ x: 0, y: 1, z: 0 })")
        gA3 = pg.evaluate("() => window.__d3(window.__last({x:0,y:1,z:0}).eq[0].legA, { x: 0, y: 1, z: 0 })") if t4c['eq'] else -1
        gB3 = pg.evaluate("() => { const t = window.__last({x:0,y:1,z:0}); return window.__d3(t.eq[0].legB, t.pts[0]); }") if t4c['eq'] else -1
        ec = t4c['eq'][0] if t4c['eq'] else {}
        check('45° (`오른 500`, beta 45°) — 45° 엘보 1개(elbow45) · 0.500m · dot ≥ 0.999 · 양끝 0.000m',
              len(t4c['eq']) == 1 and ec.get('t') == 'elbow45' and abs(t4c['L'] - 0.5) < 0.001
              and t4c['dotR'] >= 0.999 and gA3 < 0.0005 and gB3 < 0.0005,
              f"eq={[(e['t'], e['bend']) for e in t4c['eq']]} L={t4c['L']:.4f} gA={gA3:.5f} gB={gB3:.5f}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ v150 핵심 회귀 — 등각 시점 내 시점 `오른 500` → `앞 500` · 45° 엘보 대각선 출구 재현')
        r0 = pg.evaluate("() => { window.__resetDraw({ frame: 'me' }); const a = window.__app; const sv = window.__screenVecs(); return { sv, basis: a.viewBasis() }; }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('50a 오른 500')")
        pg.wait_for_timeout(220)
        r1 = pg.evaluate("() => window.__last()")
        check('등각 시점 `50a 오른 500` — 화면 실제 오른쪽 벡터와 일치(dot ≥ 0.999) · 0.500m · 엘보 0',
              abs(r1['L'] - 0.5) < 0.001 and r1['dotR'] >= 0.999 and len(r1['eq']) == 0,
              f"L={r1['L']:.4f} dotR={r1['dotR']:.6f} eq={len(r1['eq'])}")
        pg.evaluate("() => window.__app.runCommandLine('앞 500')")
        pg.wait_for_timeout(220)
        r2 = pg.evaluate("() => window.__last()")
        check('이어서 `앞 500` — 화면 실제 앞 벡터와 일치(dot ≥ 0.999) · 90° 엘보 1개 · 0.500m',
              r2['dotF'] >= 0.999 and abs(r2['L'] - 0.5) < 0.001 and len(r2['eq']) == 1
              and r2['eq'][0]['t'] == 'elbow' and r2['eq'][0]['bend'] is None
              and r2['nPipes'] == 2,
              f"L={r2['L']:.4f} dotF={r2['dotF']:.6f} eq={[(e['t'], e['bend']) for e in r2['eq']]}")
        v0 = pg.evaluate("() => window.__sceneVideo45()")
        pg.wait_for_timeout(220)
        pg.evaluate("() => window.__app.runCommandLine('50a 오른 500')")
        pg.wait_for_timeout(220)
        v5 = pg.evaluate("() => window.__last(window.__vidLegB)")
        n_new = sum(1 for e in v5['eq'] if e['t'] in ('elbow', 'elbow45')) - 1
        v_in = pg.evaluate("() => window.__d3(window.__last().eq[1].legA, window.__vidLegB)")
        v_out = pg.evaluate("() => { const t = window.__last(); return window.__d3(t.eq[1].legB, t.pts[0]); }")
        check('영상 34854 재현(45° 엘보 대각선 출구) — 새 엘보 1개(90°) · 0.500m · dot ≥ 0.999 · 양끝 0.000m',
              v5['nPipes'] == 2 and n_new == 1 and v5['eq'][-1]['t'] == 'elbow' and v5['eq'][-1]['bend'] is None
              and abs(v5['L'] - 0.5) < 0.001 and v5['dotR'] >= 0.999 and v_in < 0.0005 and v_out < 0.0005,
              f"eq={[(e['t'], e['bend']) for e in v5['eq']]} L={v5['L']:.4f} dotR={v5['dotR']:.6f} gapIn={v_in:.5f} gapOut={v_out:.5f}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ 프리뷰 — 엘보 출구 10° 어긋 직관(엘보 추가 0) + 이어 90° 꺾임 엘보 1개 · preview-v151-no-extra-elbow.png')
        pg.evaluate("""() => { const s = window.__sceneElbowExit(); window.__camRight(10, s.legB);
          const a = window.__app;
          a.runCommandLine('50a 오른 100');
          a.runCommandLine('앞 500'); }""")
        pg.wait_for_timeout(300)
        pv = pg.evaluate("""() => { const a = window.__app;
          const eq = a.state.equipment.map((e) => ({ t: e.type, bend: e.bend == null ? null : e.bend }));
          const ps = a.state.pipes.map((p) => p.points.map((q) => ({ ...q })));
          return { pipes: ps.length, eq, lens: ps.slice(1).map((p) => +window.__d3(p[0], p[p.length - 1]).toFixed(4)) }; }""")
        check('프리뷰 씬 — 배관 3개(세로관 · 0.100m · 0.500m) · 엘보 2개(기존 90° + 새 90° · 미세 엘보 0)',
              pv['pipes'] == 3 and len(pv['eq']) == 2
              and all(e['t'] == 'elbow' and e['bend'] is None for e in pv['eq'])
              and abs(pv['lens'][0] - 0.1) < 0.001 and abs(pv['lens'][1] - 0.5) < 0.001,
              f"pipes={pv['pipes']} eq={pv['eq']} lens={pv['lens']}")
        pg.evaluate("""() => { const a = window.__app;
          try { a.closeModal(); } catch (e) {}
          a.clearSelection(); a.setMode('3d', true);
          const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
          hide(['#topbar', '#cmdForm', '#dirPad', '#props', '#toastHost', '#viewHud', '#drawer', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#pickBar', '#linkBar']);
          if (a.axisGuideGroup) a.axisGuideGroup.visible = false;
          if (a.cmdMarker) a.cmdMarker.visible = false;
          document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove());
          window.__camAt(2.05, 2.15, 1.95, 0.05, 1.44, -0.22); }""")
        pg.wait_for_timeout(500)
        pg.evaluate(FRAME)
        shot(pg, 'preview-v151-no-extra-elbow.png', retries=3, min_lum=8)
        pth = os.path.join(ROOT, 'preview-v151-no-extra-elbow.png')
        ss = pg.evaluate("() => ({ cam: window.__app.camera.position.toArray().map((v) => +v.toFixed(2)), pipes: window.__app.state.pipes.length, els: window.__app.state.equipment.length, err: (window.__errors || []).length })")
        check('preview-v151-no-extra-elbow.png — 저장 · 빈 화면 아님 · 배관 3 · 엘보 2',
              os.path.exists(pth) and os.path.getsize(pth) > 12000 and shot_ok(pth, 6)
              and ss['pipes'] == 3 and ss['els'] == 2,
              f"{ss} · {os.path.getsize(pth) // 1024 if os.path.exists(pth) else 0}KB")

        # 예시 도면 회귀
        pg.evaluate("() => { const a = window.__app; try { a.closeModal(); } catch (e) {} a.loadExample(); a.setMode('3d', true); }")
        pg.wait_for_timeout(600)
        ex = pg.evaluate("() => ({ eq: window.__app.state.equipment.length, pipes: window.__app.state.pipes.length, err: (window.__errors || []).length })")
        check('예시 도면 불러오기 회귀 — 장비·배관 생성 · 오류 0', ex['eq'] >= 3 and ex['pipes'] >= 2 and ex['err'] == 0, str(ex))

        check('콘솔·페이지 에러 0', not errs and not perrs, f'console={errs[:3]} page={perrs[:3]}')
        b.close()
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
