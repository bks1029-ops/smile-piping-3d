#!/usr/bin/env python3
"""이지배관 v152(v1.0.63 · versionCode 65) 검증 — v150·v151 롤백: v149 직교 스냅·45°/90° 자동 엘보 복원.

사용자 지시(2026-12-22 `34861`): `"화면틀어져도 배관이 이렇게 그려지면 안돼지 전으로 다시 돌려줘
45도 각도를 썼을 경우 자동으로 엘보가 붙는걸 말한건데 잘못알아들은거 같네"`
 → v150·v151 의 「내 시점 기준 = 화면의 실제(대각선) 방향 그리기 · 임의 각도 회전 엘보 · 미세 각도 차단」을
   v149(`d6318d02`) 기준으로 완전히 되돌리고 버전만 올린다(v152 · 앱 v1.0.63 · versionCode 65).

  ⓪ 파일: js 13파일 esprima · index `?v=152` 2곳(`?v=151` 0) · js `?v=152`(6파일) · #appVer v152 · 웹 v152 · 앱 v1.0.63 ·
       version.json 1.0.63/65/v152 · APK 크기·MD5·badging(65/1.0.63) · AAB · download.html v1.0.63 ·
       build.gradle 65/1.0.63 · version-log v152 · docs/android-app.md · main.js v149 표식 복원 · v150/151 표식 0 · APK assets
  ① 내 시점 기준 + 카메라 15°·25° 비스듬 — 플랜지/배관 끝에서 `50a 오른 100` →
       가장 가까운 90° X·Z 축으로 스냅(곧게 축 방향) · 불필요한 작은 엘보 0개 · 시작점 0.000m · 0.100m
       (화면 실제 오른쪽 벡터와는 15°·25° 차이 → 화면 대각선으로 그리지 않는다)
  ② 45° 방향 — `45도 위 500`(45° 경사) · 45° 수평 대각선(조이스틱 45° 수평) · `오프셋 500` →
       45° 엘보(elbow45) 자동 1개 · 양끝 0.000m · 0.500m
  ③ 90° 꺾임 — `앞 500`(명령) · 조이스틱 앞 + `500` → 90° 엘보(elbow) 자동 1개 · 양끝 0.000m · 0.500m
  ④ 프리뷰 스크린샷(preview-v152-rollback-ortho.png) — 비스듬한 시점에서도 플랜지 끝 직관이 축 그대로 곧게 + 90°·45° 엘보
  ⑤ 예시 도면 회귀 · 콘솔·페이지 에러 0
  (별도 회귀: `verify-v149.py --browser-only` · `verify-v148.py --browser-only` · `verify-download.py`)

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v152.py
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

PORT = 8996
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.63'
CODE = 65
WEB = 'v152'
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
  // 카메라를 target 둘레 방위 az°(남=+Z 에서 시계방향)에 세운다 — 수평 시선 방향 = (−sin az, 0, −cos az).
  window.__camAz = (azDeg, target) => {
    const az = azDeg * Math.PI / 180;
    const a = window.__app; a.camAnim = null;
    a.camera.position.set(target.x + Math.sin(az) * 3.2, target.y + 2.0, target.z + Math.cos(az) * 3.2);
    a.controls.target.set(target.x, target.y, target.z);
    a.controls.update();
    a.markDirty && a.markDirty();
  };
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
  window.__resetDraw = (opt) => {
    const o = opt || {};
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute && a.cancelLinkRoute(); a.clearSelection && a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    a.dirFrame = o.frame === 'plan' ? 'plan' : 'me';
    a.highlightPad && a.highlightPad();
    a.cmdBore = o.bore || '50A'; a.cmdConn = 'none'; a.cmdMaterial = 'carbon';
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0;
    a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.diag45 = false; a.diagMode = 'up';
    a.setCmdCursor({ x: 0, y: 0, z: 0 }, true);
    a.setView('iso', true);
    a.rebuild && a.rebuild();
  };
  // 플랜지 끝 씬 — 50A 배관(−0.7→0) + 50A 플랜지(바깥 접합면 tip). 커서 = 플랜지 바깥 접합면.
  window.__sceneFlangeEnd = () => {
    const st = window.__store;
    window.__resetDraw({ frame: 'me' });
    const p = st.makePipe({ name: '50A 헤더', bore: '50A', material: 'carbon', conn: 'none',
      points: [{ x: -0.7, y: 1, z: 0 }, { x: 0, y: 1, z: 0 }] });
    const w = st.flangeTh('50A');
    const fl = st.makeEquipment('flange', { name: 'FL-101 플랜지', bore: '50A', x: w / 2, y: 1, z: 0 });
    a.state.pipes.push(p); a.state.equipment.push(fl);
    a.rebuild();
    const faces = st.equipConnectFaces(fl);
    const fB = faces.find((f) => f.axis.x > 0.9);
    a.cmdBore = '50A'; a.cmdConn = 'none'; a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0;
    a.setCmdCursor(fB.tip, true);
    window.__endTip = fB.tip; window.__flId = fl.id;
    return { tip: fB.tip, w, pipes: a.state.pipes.length, eq: a.state.equipment.length };
  };
  // 배관 끝 씬 — dir '-z' 면 Z축 배관(0.7→0, −Z 로 끝남), 기본은 X축 배관(−0.7→0, +X 로 끝남). 커서 = (0,1,0).
  window.__scenePipeEnd = (dir) => {
    const st = window.__store;
    window.__resetDraw({ frame: 'me' });
    const mz = dir === '-z';
    const pts = mz ? [{ x: 0, y: 1, z: 0.7 }, { x: 0, y: 1, z: 0 }] : [{ x: -0.7, y: 1, z: 0 }, { x: 0, y: 1, z: 0 }];
    const p = st.makePipe({ name: mz ? 'Z관' : 'X관', bore: '50A', material: 'carbon', conn: 'none', points: pts });
    a.state.pipes.push(p); a.rebuild();
    a.cmdBore = '50A'; a.cmdConn = 'none'; a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.cmdAxis = mz ? 'z' : 'x'; a.cmdSign = mz ? -1 : 1; a.cmdRot = mz ? 270 : 0;
    a.setCmdCursor({ x: 0, y: 1, z: 0 }, true);
    window.__endTip = { x: 0, y: 1, z: 0 };
    return { tip: { x: 0, y: 1, z: 0 }, pipes: a.state.pipes.length };
  };
  // 마지막 배관 — 방향·길이·시작점·엘보 목록을 돌려준다.
  window.__last = (refTip) => {
    const st = window.__store;
    const sv = window.__screenVecs();
    const ps = a.state.pipes.map((p) => p.points.map((q) => ({ ...q })));
    const pNew = ps[ps.length - 1];
    const q0 = pNew[0], q1 = pNew[pNew.length - 1];
    const d = { x: q1.x - q0.x, y: q1.y - q0.y, z: q1.z - q0.z };
    const L = Math.hypot(d.x, d.y, d.z) || 1e-9;
    const dotR = (d.x * sv.right.x + d.z * sv.right.z) / L;
    const dotF = (d.x * sv.fwd.x + d.z * sv.fwd.z) / L;
    const eqs = a.state.equipment.map((e) => {
      const fs = st.equipConnectFaces(e);
      const legA = fs.find((f) => f.nid === 'legA'), legB = fs.find((f) => f.nid === 'legB');
      return { id: e.id, t: e.type, bendRaw: e.bend == null ? null : e.bend, bend: st.elbowBendOf(e), name: e.name,
        x: e.x, y: e.y, z: e.z,
        legA: legA ? legA.tip : null, legB: legB ? legB.tip : null };
    });
    return { nPipes: ps.length, pts: pNew, d, L, dotR, dotF, sv, eq: eqs, basis: a.viewBasis(),
      gapTip: refTip ? window.__d3(q0, refTip) : null,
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
    print('\n⓪ 파일 — 버전 · 캐시 버스터 · esprima · APK/AAB · v149 롤백 표식')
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
    check('index.html ?v=152 2곳(css·main.js) · ?v=151 없음',
          idx.count('?v=152') == 2 and '?v=151' not in idx and '?v=150' not in idx,
          f"v152={idx.count('?v=152')} v151={idx.count('?v=151')} v150={idx.count('?v=150')}")
    stale = [f for f in js_files if ('?v=151' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()
                                     or '?v=150' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read())]
    used = [f for f in js_files if '?v=152' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js v150·v151 없음 · ?v=152 사용(6파일)', not stale and len(used) == 6,
          f'v152 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v152 · 웹 v152 · 앱 v1.0.63)',
          'id="appVer"' in idx and '>v152<' in idx and '웹 v152 · 앱 v1.0.63' in idx)
    check('index.html #btnFrame 제목 v149 복원(지금 보는 화면 · X·Z 고정)',
          'title="방향 기준: 내 시점(지금 보는 화면) ↔ 도면 축(X·Z 고정)"' in idx
          and '대각선 포함' not in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.63 / 65 / v152',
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
    check('downloads/easypipe.apk = easypipe-v1.0.63.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.63 링크 · 1.0.62 없음', 'easypipe-v1.0.63.apk' in dl and '1.0.62' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 65 / 1.0.63',
          'versionCode = 65' in gr and 'versionName = "1.0.63"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v152(1.0.63) 항목', '| **152** | **1.0.63**' in logtxt)
    check('docs/android-app.md 최신 1.0.63 / 65', 'versionCode `65` · versionName `1.0.63`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    mn = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    check('main.js — v149 직교 스냅 복원 (viewBasis 스냅 · dirToWorld · 대각선 스냅 없음)',
          'const fwd = Math.abs(f.x) >= Math.abs(f.z)' in mn
          and 'dirToWorld(axis, sign) {' in mn
          and 'viewVectors()' not in mn and 'dirToWorldVec' not in mn)
    check('main.js — v150/151 코드 제거 (임의 각도 회전 엘보 · bendDeg · bend < 25 차단 0)',
          'bendDeg' not in mn and 'const arbitrary' not in mn and 'bend < 25' not in mn
          and 'elbowDims(type, bore, bendDeg' not in mn and 'v150' not in mn and 'v151' not in mn)
    check('main.js — cornerJoin v149 복원 (legs 120~150 → elbow45 · 80~100 → elbow · 30~60 안내)',
          "const auto = (legs > 120 && legs < 150) ? 'elbow45' : ((legs > 80 && legs < 100) ? 'elbow' : null);" in mn
          and 'if (!auto && legs > 30 && legs < 60) {' in mn
          and "const type = auto || wantElbow;" in mn
          and 'const dims = elbowDims(type, bore);' in mn)
    check('main.js — v149 기능 유지 (turnElbowTo · pickaim · straight · aimEligible)',
          'turnElbowTo(' in mn and 'data-act="pickaim"' in mn
          and 'const straight = !!(info && info.straight);' in mn
          and "const aimEligible = spec.type === 'tee' || isSideMounted(spec) || elbowLike;" in mn)
    check('main.js — 안내 문구 v149 복원 (setDirFrame 토스트 · 사용 방법)',
          "'내 시점 기준 — 지금 보는 화면의 좌·우·앞·뒤로 나갑니다.'" in mn
          and "'도면 축 기준 — 도면의 X·Z 축(고정)으로 나갑니다.'" in mn
          and '지금 보는 화면의 좌·우·앞·뒤 그대로(대각선 포함' not in mn)
    cm = open(os.path.join(ROOT, 'js/cmd.js'), encoding='utf-8').read()
    check('cmd.js CMD_HELP 방향 안내 v149 복원',
          '[내 시점 기준]</code>은 화면에서 보는 좌·우·앞·뒤, <code>[도면 축 기준]</code>은 고정 X·Z 축' in cm
          and '대각선 포함' not in cm)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 65 / 1.0.63',
          "versionCode='65'" in apk_badging and "versionName='1.0.63'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — ?v=152 · viewBasis 스냅 복원 · bendDeg/viewVectors 없음 · ?v=151 없음',
              '?v=152' in m and 'const fwd = Math.abs(f.x) >= Math.abs(f.z)' in m
              and 'viewVectors()' not in m and 'bendDeg' not in m and 'bend < 25' not in m
              and 'v152' in i2 and '?v=151' not in m and '?v=151' not in i2)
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
        pg.goto(f'{base}/index.html?v=152', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); localStorage.removeItem('smilePiping3D.autosave'); localStorage.removeItem('smilePiping3D.magnet'); localStorage.setItem('smilePiping3D.fitAuto','off'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        vp = pg.viewport_size
        check('뷰포트 390×844 모바일', vp['width'] == 390 and vp['height'] == 844, str(vp))
        pg.evaluate(SETUP)
        pg.evaluate("async (n) => { window.__store = await import('./js/store.js?v=' + n); }", '152')

        # ══════════════════════════════════════════════════════════════════
        print('\n① 내 시점 기준 + 카메라 15°·25° 비스듬 — 플랜지/배관 끝 `50a 오른 100` → 90° 축 스냅 · 엘보 0')
        # 15° — 플랜지 끝
        s1 = pg.evaluate("() => { const s = window.__sceneFlangeEnd(); window.__camAz(15, s.tip); return s; }")
        pg.wait_for_timeout(200)
        v1 = pg.evaluate("() => ({ basis: window.__app.viewBasis(), sv: window.__screenVecs() })")
        pg.evaluate("() => window.__app.runCommandLine('50a 오른 100')")
        pg.wait_for_timeout(220)
        t1 = pg.evaluate("() => window.__last(window.__endTip)")
        off1 = math.degrees(math.acos(max(-1, min(1, t1['dotR']))))
        check('15° 틀어진 시점 — viewBasis right 가 가장 가까운 90° 축 +X 로 스냅(x:+1) · 화면 오른쪽은 +X 에서 15°',
              v1['basis']['right'] == {'axis': 'x', 'sign': 1} and abs(off1 - 15) < 0.6,
              f"basis={v1['basis']} off={off1:.2f}°")
        check('`50a 오른 100` (15°) — 새 배관 +X 로 곧게(dx 0.100 · dz 0.000 · dy 0.000) · 0.100m · 시작점 플랜지 끝 0.000m',
              abs(t1['d']['x'] - 0.1) < 1e-4 and abs(t1['d']['z']) < 1e-5 and abs(t1['d']['y']) < 1e-5
              and abs(t1['L'] - 0.1) < 0.001 and t1['gapTip'] < 0.0005 and t1['nPipes'] == 2,
              f"d=({t1['d']['x']:.4f},{t1['d']['y']:.4f},{t1['d']['z']:.4f}) L={t1['L']:.4f} gap={t1['gapTip']:.5f} pipes={t1['nPipes']}")
        check('불필요한 작은 엘보 0개 — 장비 1개(플랜지) 그대로 · 토스트에 엘보 없음 · 화면 대각선(dot ≈ cos15)으로 그리지 않음',
              len(t1['eq']) == 1 and t1['eq'][0]['t'] == 'flange' and '엘보' not in t1['toast'] and t1['dotR'] < 0.98,
              f"eq={[e['t'] for e in t1['eq']]} dotR={t1['dotR']:.4f} toast={t1['toast'][:70]}")

        # 25° — 플랜지 끝
        pg.evaluate("() => { const s = window.__sceneFlangeEnd(); window.__camAz(25, s.tip); }")
        pg.wait_for_timeout(200)
        v2 = pg.evaluate("() => ({ basis: window.__app.viewBasis(), sv: window.__screenVecs() })")
        pg.evaluate("() => window.__app.runCommandLine('50a 오른 100')")
        pg.wait_for_timeout(220)
        t2 = pg.evaluate("() => window.__last(window.__endTip)")
        off2 = math.degrees(math.acos(max(-1, min(1, t2['dotR']))))
        check('25° 틀어진 시점 — viewBasis right +X 스냅 · 화면 오른쪽은 +X 에서 25°',
              v2['basis']['right'] == {'axis': 'x', 'sign': 1} and abs(off2 - 25) < 0.6,
              f"basis={v2['basis']} off={off2:.2f}°")
        check('`50a 오른 100` (25°) — +X 로 곧게 0.100m · 시작점 0.000m · 엘보 0(장비 플랜지 1개) · dotR < 0.93',
              abs(t2['d']['x'] - 0.1) < 1e-4 and abs(t2['d']['z']) < 1e-5 and abs(t2['d']['y']) < 1e-5
              and abs(t2['L'] - 0.1) < 0.001 and t2['gapTip'] < 0.0005 and len(t2['eq']) == 1
              and t2['eq'][0]['t'] == 'flange' and '엘보' not in t2['toast'] and t2['dotR'] < 0.93,
              f"d=({t2['d']['x']:.4f},{t2['d']['y']:.4f},{t2['d']['z']:.4f}) L={t2['L']:.4f} gap={t2['gapTip']:.5f} eq={[e['t'] for e in t2['eq']]} dotR={t2['dotR']:.4f}")

        # 15° — 배관 끝(플랜지 없음)
        pg.evaluate("() => { const s = window.__scenePipeEnd('+x'); window.__camAz(15, s.tip); }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('50a 오른 100')")
        pg.wait_for_timeout(220)
        t3 = pg.evaluate("() => window.__last(window.__endTip)")
        check('배관 끝 + 15° (`50a 오른 100`) — +X 로 곧게 0.100m · 엘보 0(장비 0개) · 시작점 0.000m',
              abs(t3['d']['x'] - 0.1) < 1e-4 and abs(t3['d']['z']) < 1e-5 and abs(t3['d']['y']) < 1e-5
              and abs(t3['L'] - 0.1) < 0.001 and len(t3['eq']) == 0 and t3['gapTip'] < 0.0005
              and '엘보' not in t3['toast'],
              f"d=({t3['d']['x']:.4f},{t3['d']['z']:.4f}) L={t3['L']:.4f} eq={len(t3['eq'])} gap={t3['gapTip']:.5f}")

        # 15°·25° — Z축(−Z) 스냅: 방위 105°·115°
        for az, tag in [(105, '15°'), (115, '25°')]:
            pg.evaluate("() => { const s = window.__scenePipeEnd('-z'); window.__camAz(105, s.tip); }" if az == 105
                        else "() => { const s = window.__scenePipeEnd('-z'); window.__camAz(115, s.tip); }")
            pg.wait_for_timeout(200)
            vv = pg.evaluate("() => window.__app.viewBasis()")
            pg.evaluate("() => window.__app.runCommandLine('50a 오른 100')")
            pg.wait_for_timeout(220)
            tz = pg.evaluate("() => window.__last(window.__endTip)")
            offz = math.degrees(math.acos(max(-1, min(1, tz['dotR']))))
            check(f'방위 {az}°({tag} 틀어짐) — right 가 −Z 축으로 스냅(z:−1) · `50a 오른 100` → −Z 로 곧게 0.100m · 엘보 0 · 0.000m',
                  vv['right'] == {'axis': 'z', 'sign': -1} and abs(offz - (az - 90)) < 0.6
                  and abs(tz['d']['z'] + 0.1) < 1e-4 and abs(tz['d']['x']) < 1e-5 and abs(tz['d']['y']) < 1e-5
                  and abs(tz['L'] - 0.1) < 0.001 and len(tz['eq']) == 0 and tz['gapTip'] < 0.0005,
                  f"basis={vv} off={offz:.2f}° d=({tz['d']['x']:.4f},{tz['d']['z']:.4f}) eq={len(tz['eq'])} gap={tz['gapTip']:.5f}")

        # ══════════════════════════════════════════════════════════════════
        print('\n② 45° 방향으로 꺾어 그리기 — 45° 엘보 자동 1개')
        # 2a 45° 경사 명령 `45도 위 500` — iso(내 시점: 앞=−Z, 오른=+X) + X축 배관 끝
        pg.evaluate("() => { window.__scenePipeEnd('+x'); window.__app.setView('iso', true); }")
        pg.wait_for_timeout(200)
        b0 = pg.evaluate("() => window.__app.viewBasis()")
        pg.evaluate("() => window.__app.runCommandLine('45도 위 500')")
        pg.wait_for_timeout(250)
        e1 = pg.evaluate("() => window.__last(window.__endTip)")
        eq1 = e1['eq'][0] if e1['eq'] else None
        g1A = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legA, window.__endTip); }") if eq1 else -1
        g1B = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legB, t.pts[0]); }") if eq1 else -1
        c45 = math.sqrt(0.5)
        check('셋업 — iso 내 시점 기본 축 right +X · fwd −Z',
              b0['right'] == {'axis': 'x', 'sign': 1} and b0['fwd'] == {'axis': 'z', 'sign': -1}, str(b0))
        check('`45도 위 500` — 45° 엘보(elbow45) 자동 1개 · 꺾임 45° · 새 배관 0.500m 대각선(√½,√½,0)',
              len(e1['eq']) == 1 and eq1['t'] == 'elbow45' and eq1['bend'] == 45
              and '45° 엘보' in (eq1['name'] or '')
              and abs(e1['L'] - 0.5) < 0.001 and abs(e1['d']['x'] - c45 * 0.5) < 0.002
              and abs(e1['d']['y'] - c45 * 0.5) < 0.002 and abs(e1['d']['z']) < 0.002,
              f"eq={[(e['t'], e['bend'], e['name']) for e in e1['eq']]} d=({e1['d']['x']:.4f},{e1['d']['y']:.4f},{e1['d']['z']:.4f}) L={e1['L']:.4f}")
        check('45° 경사 — 엘보 입구 = 배관 끝 0.000m · 출구 = 새 배관 시작 0.000m · 토스트 45° 엘보',
              eq1 is not None and g1A < 0.0005 and g1B < 0.0005 and '45° 엘보' in e1['toast'],
              f"gapIn={g1A:.5f} gapOut={g1B:.5f} toast={e1['toast'][:80]}")

        # 2b 45° 수평 대각선 — 조이스틱 45° 수평 + 오른 → `500`
        pg.evaluate("() => { window.__scenePipeEnd('+x'); window.__app.setView('iso', true); const a = window.__app; a.setDiagMode('xz'); a.tapDir('x', 1); }")
        pg.wait_for_timeout(200)
        pd = pg.evaluate("() => ({ ...window.__app.pending })")
        pg.evaluate("() => window.__app.runCommandLine('500')")
        pg.wait_for_timeout(250)
        e2 = pg.evaluate("() => window.__last(window.__endTip)")
        eq2 = e2['eq'][0] if e2['eq'] else None
        g2A = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legA, window.__endTip); }") if eq2 else -1
        g2B = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legB, t.pts[0]); }") if eq2 else -1
        check('45° 수평 대각선(조이스틱 45° 수평 · → · 500) — 45° 엘보(elbow45) 자동 1개 · 새 배관 0.500m (√½,0,−√½)',
              pd.get('op') == 'diagxz' and len(e2['eq']) == 1 and eq2['t'] == 'elbow45' and eq2['bend'] == 45
              and abs(e2['L'] - 0.5) < 0.001
              and abs(e2['d']['x'] - c45 * 0.5) < 0.002 and abs(e2['d']['z'] + c45 * 0.5) < 0.002
              and abs(e2['d']['y']) < 1e-5,
              f"pending={pd} eq={[(e['t'], e['bend']) for e in e2['eq']]} d=({e2['d']['x']:.4f},{e2['d']['y']:.4f},{e2['d']['z']:.4f}) L={e2['L']:.4f}")
        check('45° 수평 대각선 — 양끝 0.000m · 토스트 45° 엘보',
              eq2 is not None and g2A < 0.0005 and g2B < 0.0005 and '45° 엘보' in e2['toast'],
              f"gapIn={g2A:.5f} gapOut={g2B:.5f} toast={e2['toast'][:80]}")

        # 2c 45° 오프셋 명령 `오프셋 500`
        pg.evaluate("() => { window.__scenePipeEnd('+x'); window.__app.setView('iso', true); }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('오프셋 500')")
        pg.wait_for_timeout(250)
        e3 = pg.evaluate("() => window.__last(window.__endTip)")
        eq3 = e3['eq'][0] if e3['eq'] else None
        g3A = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legA, window.__endTip); }") if eq3 else -1
        g3B = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legB, t.pts[0]); }") if eq3 else -1
        check('`오프셋 500` (45° 오프셋) — 45° 엘보(elbow45) 자동 1개 · 빗변 0.707m · 양끝 0.000m',
              len(e3['eq']) == 1 and eq3['t'] == 'elbow45' and abs(e3['L'] - 0.5 * math.sqrt(2)) < 0.002
              and g3A < 0.0005 and g3B < 0.0005 and '45° 엘보' in e3['toast'],
              f"eq={[(e['t'], e['bend']) for e in e3['eq']]} L={e3['L']:.4f} gapIn={g3A:.5f} gapOut={g3B:.5f}")

        # ══════════════════════════════════════════════════════════════════
        print('\n③ 90° 로 꺾어 그리기 — 90° 엘보 자동 1개')
        # 3a 명령 `앞 500`
        pg.evaluate("() => { window.__scenePipeEnd('+x'); window.__app.setView('iso', true); }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('앞 500')")
        pg.wait_for_timeout(250)
        n1 = pg.evaluate("() => window.__last(window.__endTip)")
        nq1 = n1['eq'][0] if n1['eq'] else None
        g4A = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legA, window.__endTip); }") if nq1 else -1
        g4B = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legB, t.pts[0]); }") if nq1 else -1
        check('`앞 500` (내 시점 앞 = −Z) — 90° 엘보(elbow) 자동 1개 · bend 90 · 새 배관 −Z 0.500m',
              len(n1['eq']) == 1 and nq1['t'] == 'elbow' and nq1['bend'] == 90
              and abs(n1['L'] - 0.5) < 0.001 and abs(n1['d']['z'] + 0.5) < 0.001
              and abs(n1['d']['x']) < 1e-5 and abs(n1['d']['y']) < 1e-5,
              f"eq={[(e['t'], e['bend'], e['name']) for e in n1['eq']]} d=({n1['d']['x']:.4f},{n1['d']['y']:.4f},{n1['d']['z']:.4f}) L={n1['L']:.4f}")
        check('90° 엘보 — 양끝 0.000m · 토스트에 엘보(45° 아님)',
              nq1 is not None and g4A < 0.0005 and g4B < 0.0005 and '엘보' in n1['toast'] and '45° 엘보' not in n1['toast'],
              f"gapIn={g4A:.5f} gapOut={g4B:.5f} toast={n1['toast'][:80]}")

        # 3b 조이스틱 90° — 앞 방향 + `500`
        pg.evaluate("() => { window.__scenePipeEnd('+x'); window.__app.setView('iso', true); window.__app.tapDir('z', 1); }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.runCommandLine('500')")
        pg.wait_for_timeout(250)
        n2 = pg.evaluate("() => window.__last(window.__endTip)")
        nq2 = n2['eq'][0] if n2['eq'] else None
        g5A = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legA, window.__endTip); }") if nq2 else -1
        g5B = pg.evaluate("() => { const t = window.__last(window.__endTip); return window.__d3(t.eq[0].legB, t.pts[0]); }") if nq2 else -1
        check('조이스틱 앞 + `500` — 90° 엘보(elbow) 자동 1개 · −Z 0.500m · 양끝 0.000m',
              len(n2['eq']) == 1 and nq2['t'] == 'elbow' and nq2['bend'] == 90
              and abs(n2['L'] - 0.5) < 0.001 and abs(n2['d']['z'] + 0.5) < 0.001
              and g5A < 0.0005 and g5B < 0.0005,
              f"eq={[(e['t'], e['bend']) for e in n2['eq']]} d=({n2['d']['x']:.4f},{n2['d']['z']:.4f}) L={n2['L']:.4f} gaps={g5A:.5f}/{g5B:.5f}")

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 프리뷰 — 비스듬한 시점(25°)에서도 플랜지 끝 직관이 축 그대로 + 90°·45° 엘보 · preview-v152-rollback-ortho.png')
        pg.evaluate("""() => { const s = window.__sceneFlangeEnd(); window.__camAz(25, s.tip);
          const a = window.__app;
          a.runCommandLine('50a 오른 600');
          a.runCommandLine('앞 300');
          a.runCommandLine('45도 위 300'); }""")
        pg.wait_for_timeout(300)
        pv = pg.evaluate("""() => { const a = window.__app;
          const eq = a.state.equipment.map((e) => ({ t: e.type, bend: e.bend == null ? null : e.bend }));
          const ps = a.state.pipes.map((p) => p.points.map((q) => ({ ...q })));
          return { pipes: ps.length, eq, lens: ps.slice(1).map((p) => +window.__d3(p[0], p[p.length - 1]).toFixed(4)),
            p1: ps[1] ? [ps[1][0], ps[1][ps[1].length - 1]] : null, p2: ps[2] ? [ps[2][0], ps[2][ps[2].length - 1]] : null }; }""")
        check('프리뷰 씬 — 배관 4개(헤더 · 0.600 · 0.300 · 0.300) · 장비 3개(플랜지 · 90° 엘보 · 45° 엘보)',
              pv['pipes'] == 4 and len(pv['eq']) == 3
              and pv['eq'][1]['t'] == 'elbow' and pv['eq'][2]['t'] == 'elbow45'
              and abs(pv['lens'][0] - 0.6) < 0.001 and abs(pv['lens'][1] - 0.3) < 0.001 and abs(pv['lens'][2] - 0.3) < 0.001,
              f"pipes={pv['pipes']} eq={pv['eq']} lens={pv['lens']}")
        check('프리뷰 — 25° 틀어진 시점에서도 플랜지 끝 배관은 +X 축 그대로 곧게(0.600m)',
              pv['p1'] and abs((pv['p1'][1]['x'] - pv['p1'][0]['x']) - 0.6) < 0.002
              and abs(pv['p1'][1]['z'] - pv['p1'][0]['z']) < 1e-4 and abs(pv['p1'][1]['y'] - pv['p1'][0]['y']) < 1e-4,
              str(pv['p1'])[:160])
        pg.evaluate("""() => { const a = window.__app;
          try { a.closeModal(); } catch (e) {}
          a.clearSelection(); a.setMode('3d', true);
          const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
          hide(['#topbar', '#cmdForm', '#dirPad', '#props', '#toastHost', '#viewHud', '#drawer', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#pickBar', '#linkBar']);
          if (a.axisGuideGroup) a.axisGuideGroup.visible = false;
          if (a.cmdMarker) a.cmdMarker.visible = false;
          document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove());
          window.__camAt(2.8, 2.55, 2.8, -0.02, 0.95, -0.32); }""")
        pg.wait_for_timeout(500)
        pg.evaluate(FRAME)
        shot(pg, 'preview-v152-rollback-ortho.png', retries=3, min_lum=8)
        pth = os.path.join(ROOT, 'preview-v152-rollback-ortho.png')
        ss = pg.evaluate("() => ({ cam: window.__app.camera.position.toArray().map((v) => +v.toFixed(2)), pipes: window.__app.state.pipes.length, els: window.__app.state.equipment.length, err: (window.__errors || []).length })")
        check('preview-v152-rollback-ortho.png — 저장 · 빈 화면 아님 · 배관 4 · 장비 3',
              os.path.exists(pth) and os.path.getsize(pth) > 12000 and shot_ok(pth, 6)
              and ss['pipes'] == 4 and ss['els'] == 3,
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
