#!/usr/bin/env python3
"""이지배관 v150(v1.0.61 · versionCode 63) 검증 — 내 시점 기준 진짜 화면 방향 그리기.

  ⓪ 파일: js 13파일 esprima · index `?v=150` 2곳(`?v=149` 0) · js `?v=150`(6파일) · #appVer v150 ·
       version.json 1.0.61/63/v150 · APK 크기·MD5·badging · AAB · download.html v1.0.61 ·
       build.gradle 63/1.0.61 · version-log v150 · docs/android-app.md · 코드 표식 · APK assets
  ① 등각(45° 대각선) 시점 + 내 시점 기준 — `50a 오른 500` 방향 = 카메라 실제 screenRight (dot ≥ 0.999) · 길이 0.50m
  ② 이어서 `앞 500` — 실제 screenFwd (dot ≥ 0.999) · 90° 엘보 1개 · 양끝 0.0mm
  ③ 도면 축 기준 전환 — `오른 500` → 도면 +X [1,0,0] · `앞 500` → +Z [0,0,1]
  ④ 안내 문구 — setDirFrame 토스트 · CMD_HELP · 사용 방법
  ⑤ 영상 34854 재현 — 45° 엘보(대각선 출구) 끝에서 `50a 오른 500` → 90° 엘보 1개(45° 엘보 2개 아님) · 0.0mm
  ⑥ 비스듬한 시점(방위 20°) — X축 배관 끝에서 `오른 500` → 임의 각도(≈70°) 회전 엘보 1개 · bend 70 · 0.0mm
  ⑦ 조이스틱 — → 두 번 누르기(tapDir→padDraw) · 방향 고른 뒤 `500` → 화면 실제 오른쪽 벡터
  ⑧ v149 회귀 — 엘보 🎯 이쪽 보게 돌리기(90° 유지·0.000m·내적 ≥ 0.999) · 직선 🔗 연결 1순위(0엘보·0.0mm)
  ⑨ 프리뷰 스크린샷(preview-v150-screen-dir.png) — 화면 오른 → 앞 → 왼 → 뒤 사각 경로(90° 엘보 3 · 0.0mm)
  ⑩ 콘솔·페이지 에러 0
  (별도: `python3 tools/verify-v149.py --browser-only` 회귀 25/25)

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v150.py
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

PORT = 8994
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.61'
CODE = 63
WEB = 'v150'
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
  // 카메라의 실제 수평 전방·우측 (스냅 없음) — 화면 기준 기대 벡터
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
    a.lastDirV = null; a.pending = null;
    a.setCmdCursor({ x: 0, y: 0, z: 0 }, true);
    a.setView('iso', true);
    a.rebuild && a.rebuild();
  };
  window.__sceneElbow = (opt) => {
    const o = opt || {};
    const a = window.__app, st = window.__store;
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute(); a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const th = 25 * Math.PI / 180;
    const w = { x: Math.cos(th), y: 0, z: Math.sin(th) };
    const b = { x: -Math.sin(th), y: 0, z: Math.cos(th) };
    const etype = o.elbow45 ? 'elbow45' : 'elbow';
    const face = st.elbowDims(etype, '50A').face;
    const M = st.teeDims('100A', '50A').M;
    const yE = 1.4 + face;
    const yT = yE - (o.drop == null ? 0.30 : o.drop);
    const E = { x: 0, y: yE, z: 0 };
    const Ctee = { x: E.x - b.x * 1.35, y: yT, z: E.z - b.z * 1.35 };
    const vp = st.makePipe({ name: '50A 세로관', bore: '50A', material: 'carbon', conn: 'none',
      points: [{ x: 0, y: 0.4, z: 0 }, { x: 0, y: 1.4, z: 0 }] });
    const ep = st.makePipe({ name: '에코라인', bore: '100A', material: 'carbon', conn: 'none',
      points: [{ x: Ctee.x - w.x * 1.5, y: yT, z: Ctee.z - w.z * 1.5 }, { x: Ctee.x + w.x * 1.5, y: yT, z: Ctee.z + w.z * 1.5 }] });
    const tee = st.makeEquipment('tee', { name: 'TE-124 티 분기', x: Ctee.x, y: yT, z: Ctee.z, bore: '100A', bore2: '50A',
      dir: [w.x, w.y, w.z], branch: 'up' });
    tee.roll = 90;
    const el = st.makeEquipment(etype, { name: o.elbow45 ? 'EL-102 45° 엘보' : 'EL-101 엘보', x: E.x, y: E.y, z: E.z, bore: '50A',
      inDir: [0, -1, 0], outDir: [1, 0, 0], color: '#2f6fed' });
    a.state.pipes.push(vp, ep); a.state.equipment.push(tee, el);
    a.rebuild();
    const br = st.teePorts(tee).find((p) => p.nid === 'branch');
    window.__E = E; window.__b = b; window.__w = w; window.__B = br.tip; window.__teeId = tee.id; window.__elId = el.id;
    window.__topPipe = { x: 0, y: 1.4, z: 0 }; window.__face = face; window.__M = M; window.__yT = yT;
    window.__elType = etype;
    return { E, b, w, B: br.tip, br: { nid: br.nid, axis: br.axis, tip: br.tip }, face, M, yT, yE, teeId: tee.id, elId: el.id,
      Ctee, elPorts: st.equipConnectFaces(el).map((x) => ({ nid: x.nid, tip: x.tip, axis: x.axis })) };
  };
  // 영상 34854 재현 — 45° 엘보의 대각선 출구(legB) 끝에 커서, 등각 시점, 내 시점 기준
  window.__sceneVideo45 = () => {
    const a = window.__app, st = window.__store;
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute(); a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const s = Math.SQRT1_2, face = st.elbowDims('elbow45', '50A').face;
    const p1 = st.makePipe({ name: '대각관', bore: '50A', material: 'carbon', conn: 'none',
      points: [{ x: -0.8, y: 1, z: 0 }, { x: 0, y: 1, z: 0 }] });
    const el = st.makeEquipment('elbow45', { name: '45-101 45° 엘보', x: face, y: 1, z: 0, bore: '50A',
      inDir: [-1, 0, 0], outDir: [s, 0, s] });
    a.state.pipes.push(p1); a.state.equipment.push(el); a.rebuild();
    const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
    a.dirFrame = 'me'; a.highlightPad && a.highlightPad();
    a.cmdBore = '50A'; a.cmdConn = 'none'; a.lastDirV = null; a.pending = null;
    a.setCmdCursor(legB.tip, true);
    a.setView('iso', true);
    window.__vidElId = el.id; window.__vidLegB = legB.tip;
    return { legB: legB.tip, face };
  };
  // 비스듬한 시점(방위 deg) — X축 배관 끝에 커서, 내 시점 기준
  window.__sceneAz = (deg) => {
    const a = window.__app, st = window.__store;
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute(); a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const p2 = st.makePipe({ name: 'X관', bore: '50A', material: 'carbon', conn: 'none',
      points: [{ x: -0.5, y: 1, z: 0 }, { x: 0, y: 1, z: 0 }] });
    a.state.pipes.push(p2); a.rebuild();
    a.dirFrame = 'me'; a.highlightPad && a.highlightPad();
    a.cmdBore = '50A'; a.cmdConn = 'none'; a.lastDirV = null; a.pending = null;
    a.setCmdCursor({ x: 0, y: 1, z: 0 }, true);
    const th = deg * Math.PI / 180;
    const f = new window.__three.Vector3(-Math.cos(th), -0.55, -Math.sin(th)).normalize();
    a.camAnim = null;
    a.camera.position.set(-f.x * 4, 1 - f.y * 4, -f.z * 4); a.controls.target.set(0, 1, 0); a.controls.update();
    a.markDirty && a.markDirty();
    return { axes: st.elbowDims('elbow', '50A').face, pipeId: p2.id };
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
    check('index.html ?v=150 2곳(css·main.js) · ?v=149 없음',
          idx.count('?v=150') == 2 and '?v=149' not in idx,
          f"v150={idx.count('?v=150')} v149={idx.count('?v=149')}")
    stale = [f for f in js_files if '?v=149' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=150' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=149 없음 · ?v=150 사용(6파일)', not stale and len(used) == 6,
          f'v150 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v150 · 웹 v150 · 앱 v1.0.61)',
          'id="appVer"' in idx and '>v150<' in idx and '웹 v150 · 앱 v1.0.61' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.61 / 63 / v150',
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
    check('downloads/easypipe.apk = easypipe-v1.0.61.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.61 링크 · 1.0.60 없음', 'easypipe-v1.0.61.apk' in dl and '1.0.60' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 63 / 1.0.61',
          'versionCode = 63' in gr and 'versionName = "1.0.61"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v150(1.0.61) 항목', '| **150** | **1.0.61**' in logtxt)
    check('docs/android-app.md 최신 1.0.61 / 63', 'versionCode `63` · versionName `1.0.61`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    mn = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    check('main.js — 내 시점 실제 벡터 표식 (viewVectors · dirToWorldVec · 90° 스냅 없음)',
          'viewVectors() {' in mn and 'dirToWorldVec(axis, sign) {' in mn
          and 'const t = axis === \'z\' ? v.fwd : v.right;' in mn
          and 'right: { x: r3(-f.z), y: 0, z: r3(f.x) },' in mn
          and 'if (this.dirFrame !== \'me\') {' in mn)
    check('main.js — 임의 각도 회전 엘보 표식 (bendDeg · makeEquipment bend · 45° 엘보 둘로 꼬임 방지)',
          'const bend = Math.round((180 - legs) * 10) / 10;' in mn
          and 'const bendDeg = arbitrary ? bend : null;' in mn
          and '...(bendDeg != null ? { bend: bendDeg } : {}),' in mn
          and 'elbowDims(type, bore, bendDeg || undefined)' in mn
          and 'const outLeg = bendDeg != null' in mn)
    check('main.js — 안내 문구 (내 시점: 좌·우·앞·뒤 그대로(대각선 포함) / 도면 축: X·Z 90° 격자 고정)',
          '내 시점 기준 — 지금 보는 화면의 좌·우·앞·뒤 그대로(대각선 포함)로 나갑니다.' in mn
          and '도면 축 기준 — 도면 X·Z 90° 격자에 고정으로 나갑니다.' in mn
          and '지금 보는 화면의 좌·우·앞·뒤 그대로(대각선 포함, 등각 시점에서도 화면 방향 그대로)' in mn)
    check('main.js — v149 표식 유지 (turnElbowTo · straight · aimEligible · pickaim)',
          'turnElbowTo(' in mn and 'data-act="pickaim"' in mn
          and 'const straight = !!(info && info.straight);' in mn
          and 'const aimEligible = spec.type === \'tee\' || isSideMounted(spec) || elbowLike;' in mn)
    cm = open(os.path.join(ROOT, 'js/cmd.js'), encoding='utf-8').read()
    check('cmd.js CMD_HELP — 내 시점/도면 축 문구 갱신',
          '지금 보는 화면의 좌·우·앞·뒤 그대로(대각선 포함)' in cm and '도면 X·Z 90° 격자 고정' in cm)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 63 / 1.0.61',
          "versionCode='63'" in apk_badging and "versionName='1.0.61'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — ?v=150 · viewVectors · dirToWorldVec · bendDeg · ?v=149 없음',
              '?v=150' in m and 'viewVectors(' in m and 'dirToWorldVec(' in m and 'bendDeg' in m
              and 'v150' in i2 and '?v=149' not in m and '?v=149' not in i2)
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
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=150', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); localStorage.removeItem('smilePiping3D.autosave'); localStorage.removeItem('smilePiping3D.magnet'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        vp = pg.viewport_size
        check('뷰포트 390×844 모바일', vp['width'] == 390 and vp['height'] == 844, str(vp))
        pg.evaluate(SETUP)
        pg.evaluate("async (n) => { window.__store = await import('./js/store.js?v=' + n); window.__cmd = await import('./js/cmd.js?v=' + n); }", '150')

        # ══════════════════════════════════════════════════════════════════
        print('\n① 등각 시점 + 내 시점 기준 — `50a 오른 500` = 화면 실제 오른쪽 벡터 (dot ≥ 0.999 · 0.50m)')
        s1 = pg.evaluate("""() => { window.__resetDraw({ frame: 'me' });
          const a = window.__app; const sv = window.__screenVecs();
          const cam = a.camera.getWorldDirection(new window.__three.Vector3());
          return { sv, cam: [cam.x, cam.y, cam.z], basis: a.viewBasis(), view: a.viewVectors(), dirFrame: a.dirFrame }; }""")
        check('등각 시점 — 카메라 실제 right 벡터가 도면 축과 비스듬(|x|·|z| > 0.05) · viewBasis 스냅과 다름',
              abs(s1['sv']['right']['x']) > 0.05 and abs(s1['sv']['right']['z']) > 0.05
              and (abs(s1['sv']['right']['x']) < 0.999 or abs(s1['sv']['right']['z']) < 0.999),
              f"right=({s1['sv']['right']['x']:.4f}, {s1['sv']['right']['z']:.4f}) basis={s1['basis']}")
        pg.evaluate("() => { window.__app.lastRawCommand = ''; window.__app.runCommandLine('50a 오른 500'); }")
        pg.wait_for_timeout(200)
        t1 = pg.evaluate("""() => { const a = window.__app; const sv = window.__screenVecs();
          const ps = a.state.pipes.map((p) => ({ n: p.name, pts: p.points.map((q) => ({ ...q })) }));
          const p = ps[ps.length - 1]; const q0 = p.pts[0], q1 = p.pts[p.pts.length - 1];
          const d = { x: q1.x - q0.x, y: q1.y - q0.y, z: q1.z - q0.z }; const L = Math.hypot(d.x, d.y, d.z);
          const dot = (d.x * sv.right.x + d.z * sv.right.z) / L;
          return { nPipes: ps.length, pts: p.pts, d, L, dot, y: q0.y, eq: a.state.equipment.length,
            dirFrame: a.dirFrame, cursor: a.cmdCursor, toast: window.__toast() }; }""")
        check('`50a 오른 500` — 배관 1개 · 길이 0.50m · 방향이 화면 실제 오른쪽 벡터와 일치(dot ≥ 0.999) · 수평',
              t1['nPipes'] == 1 and abs(t1['L'] - 0.5) < 0.001 and t1['dot'] >= 0.999
              and abs(t1['d']['y']) < 1e-6 and t1['eq'] == 0 and abs(t1['y']) < 1e-6,
              f"L={t1['L']:.4f} dot={t1['dot']:.6f} d=({t1['d']['x']:.4f},{t1['d']['y']:.4f},{t1['d']['z']:.4f})")
        check('시작점 = 커서(0, 0, 0) · 도면 X/Z 축([1,0,0]·[0,0,1])이 아님',
              abs(t1['pts'][0]['x']) < 1e-6 and abs(t1['pts'][0]['z']) < 1e-6
              and abs(abs(t1['d']['x']) - 1) > 0.05 and abs(abs(t1['d']['z']) - 1) > 0.05,
              f"p0={t1['pts'][0]}")

        # ══════════════════════════════════════════════════════════════════
        print('\n② 이어서 `앞 500` — 화면 실제 앞 벡터 (dot ≥ 0.999) · 90° 엘보 1개 · 양끝 0.0mm')
        pg.evaluate("() => window.__app.runCommandLine('앞 500')")
        pg.wait_for_timeout(250)
        t2 = pg.evaluate("""() => { const a = window.__app, st = window.__store; const sv = window.__screenVecs();
          const ps = a.state.pipes.map((p) => p.points.map((q) => ({ ...q })));
          const p2 = ps[ps.length - 1]; const q0 = p2[0], q1 = p2[p2.length - 1];
          const d = { x: q1.x - q0.x, y: q1.y - q0.y, z: q1.z - q0.z }; const L = Math.hypot(d.x, d.y, d.z);
          const dot = (d.x * sv.fwd.x + d.z * sv.fwd.z) / L;
          const el = a.state.equipment.find((e) => e.type === 'elbow' || e.type === 'elbow45');
          const faces = el ? st.equipConnectFaces(el) : [];
          const legA = faces.find((f) => f.nid === 'legA'), legB = faces.find((f) => f.nid === 'legB');
          const end1 = ps[0][ps[0].length - 1];
          return { nPipes: ps.length, L, dot, y: q0.y, eq: a.state.equipment.map((e) => ({ t: e.type, bend: e.bend == null ? null : e.bend, inDir: e.inDir, outDir: e.outDir })),
            gapIn: legA ? window.__d3(legA.tip, end1) : -1, gapOut: legB ? window.__d3(legB.tip, q0) : -1,
            legBaxis: legB ? legB.axis : null, toast: window.__toast(), pending: a.pending }; }""")
        check('`앞 500` — 새 배관 0.50m · 방향이 화면 실제 앞(screenFwd) 벡터와 일치(dot ≥ 0.999)',
              t2['nPipes'] == 2 and abs(t2['L'] - 0.5) < 0.001 and t2['dot'] >= 0.999 and abs(t2['y']) < 1e-6,
              f"L={t2['L']:.4f} dot={t2['dot']:.6f}")
        check('90° 엘보 1개(elbow · bend 없음) · 입구·출구 접합면 틈 0.0mm · 출구가 screenFwd 를 봄',
              len(t2['eq']) == 1 and t2['eq'][0]['t'] == 'elbow' and t2['eq'][0]['bend'] is None
              and t2['gapIn'] < 0.0005 and t2['gapOut'] < 0.0005
              and abs(t2['legBaxis']['x'] - s1['sv']['fwd']['x']) < 0.002
              and abs(t2['legBaxis']['z'] - s1['sv']['fwd']['z']) < 0.002,
              f"eq={t2['eq']} gapIn={t2['gapIn']:.5f} gapOut={t2['gapOut']:.5f}")
        check('토스트 — 90° 엘보 · 50A', '엘보' in t2['toast'] and '50A' in t2['toast'], t2['toast'][:110])

        # ══════════════════════════════════════════════════════════════════
        print('\n③ 도면 축 기준 전환 — `오른 500` → 도면 +X [1,0,0] · `앞 500` → +Z [0,0,1]')
        t3 = pg.evaluate("""() => { window.__resetDraw({ frame: 'me' });
          const a = window.__app; a.setDirFrame('plan');
          const toastPlan = window.__toast();
          a.setCmdCursor({ x: 0, y: 0, z: 0 }, true); a.lastDirV = null;
          a.runCommandLine('50a 오른 500');
          const p1 = a.state.pipes[a.state.pipes.length - 1].points;
          const d1 = { x: p1[1].x - p1[0].x, y: p1[1].y - p1[0].y, z: p1[1].z - p1[0].z };
          a.runCommandLine('앞 500');
          const p2 = a.state.pipes[a.state.pipes.length - 1].points;
          const d2 = { x: p2[1].x - p2[0].x, y: p2[1].y - p2[0].y, z: p2[1].z - p2[0].z };
          const el = a.state.equipment.find((e) => e.type === 'elbow' || e.type === 'elbow45');
          return { toastPlan, d1, d2, dirFrame: a.dirFrame, nPipes: a.state.pipes.length,
            eq: a.state.equipment.map((e) => ({ t: e.type, bend: e.bend == null ? null : e.bend })) }; }""")
        check('도면 축 기준 — `오른 500` = (+0.5, 0, 0) 도면 +X 축 그대로',
              abs(t3['d1']['x'] - 0.5) < 1e-6 and abs(t3['d1']['y']) < 1e-6 and abs(t3['d1']['z']) < 1e-6,
              str(t3['d1']))
        check('도면 축 기준 — `앞 500` = (0, 0, +0.5) 도면 +Z 축 · 90° 엘보 1개',
              abs(t3['d2']['x']) < 1e-6 and abs(t3['d2']['y']) < 1e-6 and abs(t3['d2']['z'] - 0.5) < 1e-6
              and t3['nPipes'] == 2 and len(t3['eq']) == 1 and t3['eq'][0]['t'] == 'elbow',
              f"d2={t3['d2']} eq={t3['eq']}")
        check('setDirFrame 토스트(도면 축) — `도면 X·Z 90° 격자` 안내', 'X·Z 90° 격자' in t3['toastPlan'], t3['toastPlan'])

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 안내 문구 — setDirFrame(내 시점) 토스트 · CMD_HELP · 사용 방법')
        t4 = pg.evaluate("""() => { const a = window.__app; a.setDirFrame('me'); const t = window.__toast();
          return { toast: t, help: window.__cmd.CMD_HELP, frame: a.dirFrame,
            btn: document.querySelector('#btnFrame').textContent.trim(),
            title: document.querySelector('#btnFrame').title }; }""")
        check('setDirFrame(내 시점) 토스트 — `좌·우·앞·뒤 그대로(대각선 포함)`',
              '내 시점 기준' in t4['toast'] and '좌·우·앞·뒤 그대로(대각선 포함)' in t4['toast'] and t4['frame'] == 'me',
              t4['toast'])
        check('CMD_HELP — 내 시점: 좌·우·앞·뒤 그대로(대각선 포함) / 도면 축: 도면 X·Z 90° 격자 고정',
              '지금 보는 화면의 좌·우·앞·뒤 그대로(대각선 포함)' in t4['help']
              and '도면 X·Z 90° 격자 고정' in t4['help'])
        check('#btnFrame — `내 시점 기준` · 제목에 대각선 포함·격자 고정 안내',
              t4['btn'] == '내 시점 기준' and '대각선 포함' in t4['title'] and '90° 격자 고정' in t4['title'],
              t4['title'][:90])

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 영상 34854 재현 — 45° 엘보(대각선 출구) 끝에서 `50a 오른 500` → 90° 엘보 1개 · 0.0mm')
        v0 = pg.evaluate("() => window.__sceneVideo45()")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__app.runCommandLine('50a 오른 500')")
        pg.wait_for_timeout(250)
        t5 = pg.evaluate("""() => { const a = window.__app, st = window.__store; const sv = window.__screenVecs();
          const ps = a.state.pipes.map((p) => p.points.map((q) => ({ ...q })));
          const pNew = ps[ps.length - 1]; const q0 = pNew[0], q1 = pNew[pNew.length - 1];
          const d = { x: q1.x - q0.x, y: q1.y - q0.y, z: q1.z - q0.z }; const L = Math.hypot(d.x, d.y, d.z);
          const dot = (d.x * sv.right.x + d.z * sv.right.z) / L;
          const eq = a.state.equipment.map((e) => ({ t: e.type, bend: e.bend == null ? null : e.bend, outDir: e.outDir }));
          const newEl = a.state.equipment[a.state.equipment.length - 1];
          const faces = st.equipConnectFaces(newEl);
          const legA = faces.find((f) => f.nid === 'legA'), legB = faces.find((f) => f.nid === 'legB');
          return { eq, L, dot, gapIn: legA ? window.__d3(legA.tip, window.__vidLegB) : -1,
            gapOut: legB ? window.__d3(legB.tip, q0) : -1, toast: window.__toast(), nPipes: ps.length }; }""")
        n_new = sum(1 for e in t5['eq'] if e['t'] in ('elbow', 'elbow45')) - 1
        check('영상 재현 — 새 엘보 1개(90° elbow · bend 없음) · 45° 엘보 2개로 꼬이지 않음',
              t5['nPipes'] == 2 and n_new == 1 and t5['eq'][-1]['t'] == 'elbow' and t5['eq'][-1]['bend'] is None,
              f"eq={t5['eq']}")
        check('새 배관 0.50m · 화면 실제 오른쪽 방향(dot ≥ 0.999) · 양끝 접합면 틈 0.0mm',
              abs(t5['L'] - 0.5) < 0.001 and t5['dot'] >= 0.999
              and t5['gapIn'] < 0.0005 and t5['gapOut'] < 0.0005,
              f"L={t5['L']:.4f} dot={t5['dot']:.6f} gapIn={t5['gapIn']:.5f} gapOut={t5['gapOut']:.5f}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ 비스듬한 시점(방위 20°) — X축 배관 끝에서 `오른 500` → 임의 각도(≈70°) 회전 엘보 · 0.0mm')
        pg.evaluate("() => window.__sceneAz(20)")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__app.runCommandLine('오른 500')")
        pg.wait_for_timeout(250)
        t6 = pg.evaluate("""() => { const a = window.__app, st = window.__store; const sv = window.__screenVecs();
          const ps = a.state.pipes.map((p) => p.points.map((q) => ({ ...q })));
          const pOld = ps[0], pNew = ps[ps.length - 1];
          const q0 = pNew[0], q1 = pNew[pNew.length - 1];
          const d = { x: q1.x - q0.x, y: q1.y - q0.y, z: q1.z - q0.z }; const L = Math.hypot(d.x, d.y, d.z);
          const dot = (d.x * sv.right.x + d.z * sv.right.z) / L;
          const el = a.state.equipment[0];
          const faces = el ? st.equipConnectFaces(el) : [];
          const legA = faces.find((f) => f.nid === 'legA'), legB = faces.find((f) => f.nid === 'legB');
          const endOld = pOld[pOld.length - 1];
          return { sv, d, L, dot, eq: a.state.equipment.map((e) => ({ t: e.type, bend: e.bend == null ? null : e.bend, name: e.name, inDir: e.inDir, outDir: e.outDir })),
            gapIn: legA ? window.__d3(legA.tip, endOld) : -1, gapOut: legB ? window.__d3(legB.tip, q0) : -1,
            toast: window.__toast(), bendFaces: el ? st.elbowDims(el.type, el.bore, el.bend || undefined).face : 0 }; }""")
        exp_bend = None
        try:
            import math
            dx = 1.0 * t6['sv']['right']['x'] + 0.0
            # X축(+1,0,0)과 화면 오른쪽 벡터의 사잇각
            exp_bend = round(math.degrees(math.acos(max(-1, min(1, t6['sv']['right']['x'])))), 1)
        except Exception:
            pass
        check('비스듬한 시점 — 새 배관 방향 = 화면 실제 오른쪽(dot ≥ 0.999) · 길이 0.50m',
              abs(t6['L'] - 0.5) < 0.001 and t6['dot'] >= 0.999, f"L={t6['L']:.4f} dot={t6['dot']:.6f}")
        check('임의 각도 회전 엘보 1개(elbow · bend ≈ 70° · ±1°) · 이름에 각도 표시 · 양끝 0.0mm',
              len(t6['eq']) == 1 and t6['eq'][0]['t'] == 'elbow' and t6['eq'][0]['bend'] is not None
              and abs(t6['eq'][0]['bend'] - exp_bend) <= 1.0 and '° 엘보' in t6['eq'][0]['name']
              and t6['gapIn'] < 0.0005 and t6['gapOut'] < 0.0005,
              f"eq={t6['eq']} exp_bend={exp_bend} gapIn={t6['gapIn']:.5f} gapOut={t6['gapOut']:.5f}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑦ 조이스틱 — → 두 번 누르기(tapDir→padDraw) · 방향 고른 뒤 `500` → 화면 실제 오른쪽')
        t7 = pg.evaluate("""() => { window.__resetDraw({ frame: 'me' });
          const a = window.__app; const sv = window.__screenVecs();
          a.tapDir('x', 1); const pend1 = a.pending ? { ...a.pending } : null;
          a.tapDir('x', 1);   // 같은 방향 다시 → 바로 그리기(padLen 1000mm)
          const ps1 = a.state.pipes.map((p) => p.points.map((q) => ({ ...q })));
          const p1 = ps1[0]; const d1 = { x: p1[1].x - p1[0].x, y: p1[1].y - p1[0].y, z: p1[1].z - p1[0].z };
          const L1 = Math.hypot(d1.x, d1.y, d1.z); const dot1 = (d1.x * sv.right.x + d1.z * sv.right.z) / L1;
          // 이어서 방향 고르고 길이만 입력 → padDraw(500)
          a.tapDir('z', 1); a.runCommandLine('500');
          const ps2 = a.state.pipes.map((p) => p.points.map((q) => ({ ...q })));
          const p2 = ps2[ps2.length - 1]; const d2 = { x: p2[1].x - p2[0].x, y: p2[1].y - p2[0].y, z: p2[1].z - p2[0].z };
          const L2 = Math.hypot(d2.x, d2.y, d2.z); const dot2 = (d2.x * sv.fwd.x + d2.z * sv.fwd.z) / L2;
          return { pend1, nPipes: ps2.length, L1, dot1, L2, dot2,
            eq: a.state.equipment.map((e) => ({ t: e.type, bend: e.bend == null ? null : e.bend })) }; }""")
        check('tapDir(→) 두 번 — 1.00m · 화면 실제 오른쪽(dot ≥ 0.999)',
              t7['pend1'] and t7['pend1'].get('axis') == 'x' and t7['pend1'].get('sign') == 1
              and abs(t7['L1'] - 1.0) < 0.001 and t7['dot1'] >= 0.999,
              f"L1={t7['L1']:.4f} dot1={t7['dot1']:.6f}")
        check('방향(앞) 고른 뒤 `500` — padDraw 0.50m · 화면 실제 앞(dot ≥ 0.999) · 90° 엘보 1개',
              t7['nPipes'] == 2 and abs(t7['L2'] - 0.5) < 0.001 and t7['dot2'] >= 0.999
              and len(t7['eq']) == 1 and t7['eq'][0]['t'] == 'elbow',
              f"L2={t7['L2']:.4f} dot2={t7['dot2']:.6f} eq={t7['eq']}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑧ v149 회귀 — 엘보 🎯 이쪽 보게 돌리기(90° 유지·0.000m·내적 ≥ 0.999) · 직선 🔗 연결 1순위')
        sc = pg.evaluate("() => window.__sceneElbow()")
        pg.evaluate("() => window.__camAt(2.9, 2.8, 2.4, 0.18, 1.25, -0.45)")
        pg.wait_for_timeout(350)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__elId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(250)
        has_pick = pg.evaluate("() => !!document.querySelector('#propBody [data-act=\"pickaim\"]')")
        um0 = pg.evaluate("() => window.__app.undoStack.length")
        pg.evaluate("() => document.querySelector('#propBody [data-act=\"pickaim\"]').click()")
        pg.wait_for_timeout(220)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(350)
        r1 = pg.evaluate("""() => { const a = window.__app, st = window.__store, E = window.__E, B = window.__B;
          const el = a.state.equipment.find((e) => e.id === window.__elId);
          const faces = st.equipConnectFaces(el);
          const legA = faces.find((f) => f.nid === 'legA'), legB = faces.find((f) => f.nid === 'legB');
          const w = { x: B.x - E.x, z: B.z - E.z }; const whl = Math.hypot(w.x, w.z);
          const bh = { x: legB.axis.x, z: legB.axis.z }; const bhl = Math.hypot(bh.x, bh.z);
          return { bend: st.elbowBendOf(el), bendRaw: el.bend == null ? null : el.bend,
            gapIn: window.__d3(legA.tip, window.__topPipe),
            dotH: (bh.x * w.x + bh.z * w.z) / (bhl * whl), pipes: a.state.pipes.length, eq: a.state.equipment.length,
            undo: a.undoStack.length, um0: 0, toast: window.__toast() }; }""")
        check('엘보 🎯 이쪽 보게 돌리기 — 버튼 노출 · 꺾임 90° 그대로(bend 없음) · 입구 틈 0.000m · 출구 내적 ≥ 0.999 · Undo +1 · 자동 배관 0',
              has_pick and r1['bend'] == 90 and r1['bendRaw'] is None and r1['gapIn'] < 0.0005
              and r1['dotH'] >= 0.999 and r1['pipes'] == 2 and r1['eq'] == 2 and r1['undo'] == um0 + 1
              and '바라보게' in r1['toast'],
              f"bend={r1['bend']} gapIn={r1['gapIn']:.5f} dotH={r1['dotH']:.6f} undo={r1['undo']}/{um0}")
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(220)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__elId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(180)
        pg.evaluate("() => document.querySelector('#propBody [data-act=\"pickaim\"]').click()")
        pg.wait_for_timeout(180)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(320)
        pg.evaluate("() => window.__camAt(2.9, 2.8, 2.4, 0.18, 1.25, -0.45)")
        pg.wait_for_timeout(250)
        pg.evaluate("""() => { const a = window.__app; const el = a.state.equipment.find((e) => e.id === window.__elId);
          a.select('equipment', el.id); a.portContinue('legB'); a.setLinkMode(true); }""")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(320)
        lr = pg.evaluate("""() => { const a = window.__app; const lr = a.linkRoute;
          if (!lr) return { err: 'no linkRoute', toast: window.__toast() };
          const r = lr.cands[lr.index];
          const el = a.state.equipment.find((e) => e.id === window.__elId);
          const legB = window.__store.equipConnectFaces(el).find((f) => f.nid === 'legB');
          const dAB = { x: window.__B.x - legB.tip.x, y: window.__B.y - legB.tip.y, z: window.__B.z - legB.tip.z };
          return { idx: lr.index, n: r.points.length, elbows: (r.elbows || []).length, len: r.len,
            straight: !!r.straight, dAB: Math.hypot(dAB.x, dAB.y, dAB.z),
            info: document.querySelector('#linkBarInfo').textContent }; }""")
        ok_lr = 'err' not in lr
        check('🔗 연결 1순위 — [A, B] 직선(점 2개 · 엘보 0개 · straight) · len = dAB · linkBar 에 `엘보` 없음',
              ok_lr and lr['idx'] == 0 and lr['n'] == 2 and lr['elbows'] == 0 and lr['straight']
              and abs(lr['len'] - lr['dAB']) < 0.002 and '엘보' not in lr['info'],
              str({k: lr.get(k) for k in ['idx', 'n', 'elbows', 'len', 'dAB', 'info', 'err']})[:200] if ok_lr else str(lr)[:160])
        p0c = pg.evaluate("() => ({ p: window.__app.state.pipes.length, e: window.__app.state.equipment.length })")
        pg.evaluate("() => window.__app.commitLinkRoute()")
        pg.wait_for_timeout(350)
        cj = pg.evaluate("""() => { const a = window.__app, st = window.__store;
          const el = a.state.equipment.find((e) => e.id === window.__elId);
          const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
          const tee = a.state.equipment.find((e) => e.id === window.__teeId);
          const br = st.teePorts(tee).find((p) => p.nid === 'branch');
          const np = a.state.pipes.filter((p) => p.name !== '50A 세로관' && p.name !== '에코라인');
          const pipe = np[np.length - 1];
          return { newPipes: np.length, pipes: a.state.pipes.length, eq: a.state.equipment.length,
            npts: pipe ? pipe.points.length : 0, bore: pipe ? pipe.bore : null,
            gA: pipe ? window.__d3(pipe.points[0], legB.tip) : 9,
            gB: pipe ? window.__d3(pipe.points[pipe.points.length - 1], br.tip) : 9,
            toast: window.__toast(), link: a.linkRoute }; }""")
        check('🔗 연결 확정 — 새 배관 1개(50A 직관) · 엘보 추가 0 · 양끝 0.0mm · linkRoute 해제',
              cj['newPipes'] == 1 and cj['pipes'] == p0c['p'] + 1 and cj['eq'] == p0c['e']
              and cj['npts'] == 2 and cj['bore'] == '50A' and cj['gA'] < 0.001 and cj['gB'] < 0.001
              and '연결했습니다' in cj['toast'] and cj['link'] is None,
              f"newPipes={cj['newPipes']} eq={cj['eq']}/{p0c['e']} gA={cj['gA']:.5f} gB={cj['gB']:.5f}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑨ 프리뷰 — 화면 오른 → 앞 → 왼 → 뒤 사각 경로(90° 엘보 3 · 0.0mm) + preview-v150-screen-dir.png')
        pg.evaluate("""() => { window.__resetDraw({ frame: 'me' });
          const a = window.__app;
          a.runCommandLine('50a 오른 800'); a.runCommandLine('앞 800');
          a.runCommandLine('왼 800'); a.runCommandLine('뒤 800'); }""")
        pg.wait_for_timeout(350)
        sq = pg.evaluate("""() => { const a = window.__app, st = window.__store; const sv = window.__screenVecs();
          const ps = a.state.pipes.map((p) => p.points.map((q) => ({ ...q })));
          const segs = ps.map((p) => { const d = { x: p[p.length - 1].x - p[0].x, y: p[p.length - 1].y - p[0].y, z: p[p.length - 1].z - p[0].z };
            const L = Math.hypot(d.x, d.y, d.z); return { d, L }; });
          const dots = segs.map((s) => {
            const o = { right: sv.right, fwd: sv.fwd, left: { x: -sv.right.x, z: -sv.right.z }, back: { x: -sv.fwd.x, z: -sv.fwd.z } };
            let best = -9; for (const k in o) best = Math.max(best, (s.d.x * o[k].x + s.d.z * o[k].z) / s.L);
            return best;
          });
          const eq = a.state.equipment.map((e) => ({ t: e.type, bend: e.bend == null ? null : e.bend, x: e.x, y: e.y, z: e.z }));
          const gaps = [];
          for (const e of a.state.equipment) {
            const fs = st.equipConnectFaces(e);
            fs.forEach((f) => { let best = 9;
              a.state.pipes.forEach((p) => { p.points.forEach((q) => { best = Math.min(best, window.__d3(f.tip, q)); }); });
              gaps.push(best); });
          }
          return { nPipes: ps.length, len: segs.map((s) => +s.L.toFixed(3)), dots, eq, gaps,
            closed: window.__d3(ps[ps.length - 1][ps[ps.length - 1].length - 1], ps[0][0]) }; }""")
        check('사각 경로 — 배관 4개 각 0.80m · 각 구간이 화면 좌·우·앞·뒤 실제 벡터와 일치(dot ≥ 0.999)',
              sq['nPipes'] == 4 and all(abs(L - 0.8) < 0.001 for L in sq['len'])
              and all(d >= 0.999 for d in sq['dots']),
              f"len={sq['len']} dots={[round(d, 5) for d in sq['dots']]} closed={sq['closed']:.5f}")
        check('90° 엘보 3개(bend 없음) · 모든 접합면이 배관 끝에 0.0mm(최대 틈 < 0.5mm)',
              len(sq['eq']) == 3 and all(e['t'] == 'elbow' and e['bend'] is None for e in sq['eq'])
              and max(sq['gaps']) < 0.0005,
              f"eq={[e['t'] for e in sq['eq']]} maxGap={max(sq['gaps']):.5f}")
        pg.evaluate("""() => { const a = window.__app;
          try { a.closeModal(); } catch (e) {}
          a.clearSelection(); a.setMode('3d', true);
          const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
          hide(['#topbar', '#cmdForm', '#dirPad', '#props', '#toastHost', '#viewHud', '#drawer', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#pickBar', '#linkBar']);
          if (a.axisGuideGroup) a.axisGuideGroup.visible = false;
          if (a.cmdMarker) a.cmdMarker.visible = false;
          document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove());
          window.__camAt(1.64, 1.15, 1.13, 0.0, 0.05, -0.56); }""")
        pg.wait_for_timeout(500)
        pg.evaluate(FRAME)
        shot(pg, 'preview-v150-screen-dir.png', retries=3, min_lum=8)
        pth = os.path.join(ROOT, 'preview-v150-screen-dir.png')
        ss = pg.evaluate("""() => ({ cam: window.__app.camera.position.toArray().map((v) => +v.toFixed(2)),
          pipes: window.__app.state.pipes.length, els: window.__app.state.equipment.length, err: (window.__errors || []).length })""")
        check('preview-v150-screen-dir.png — 저장 · 빈 화면 아님 · 배관 4 · 엘보 3',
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
