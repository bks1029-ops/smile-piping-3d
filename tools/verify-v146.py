#!/usr/bin/env python3
"""이지배관 v146(v1.0.57 · versionCode 59) 검증 — 🎯 직선 맞춤 · 📏 가상 연장선.

  ⓪ 파일: js 13파일 esprima · index `?v=146` 2곳(`?v=145` 0) · js `?v=146`(6파일) · #appVer v146 ·
       version.json 1.0.57/59/v146 · APK 크기·MD5·badging · AAB · download.html v1.0.57 ·
       build.gradle 59/1.0.57 · version-log v146 · docs/android-app.md · 새 코드 표식 · APK assets
  ① 📏 가상 연장선 — 티 선택 시 3포트(runA·runB·branch) ±6m 점선 · 지지 배관(runA/B) 초록 강조 ·
       branch 미정렬 호박색 · scene 직속 그룹(root 재구성과 무관)
  ② 🎯 직선 맞춤 모드 — 버튼(`data-act="pickalign"`) · 모드 강조(.on) · 안내 바(#pickBar) · 토스트 ·
       다시 누르기·ESC·빈 바닥 탭 취소
  ③ 사진 시나리오(390×844 실브라우저 · 실제 캔버스 탭) — 가로 배관 위 티 + 위쪽 세로 배관:
       세로 배관 탭 → 티 X 0.000m 정렬 · Y·Z 유지 · 모드 자동 해제 · 토스트(`일직선 맞춤 · 0.0mm`) ·
       가상선 초록(#4ade80) 전환(alignedWith 세로 배관 중심선)
  ④ 되돌리기 — undo 시 티 X 0.500m 복원
  ⑤ 보폭 이동(→/←) 중 가상선 실시간 갱신 — 500mm 이동 시 branch 호박색·정렬 시 초록
  ⑥ 드래그 이동 중 가상선 실시간 추적 — 끄는 동안 guide 점이 티 좌표를 따라가고 강조 해제
  ⑦ 배관↔배관 일직선 — Z 0.250 → 0.000m · Y 유지 · 두 끝 가상선 윗 배관 중심선과 초록
  ⑧ 부속↔부속 일직선 — 티 분기 ↔ 세로 게이트밸브 접합면 축: X 0.500 → 0.000m · branch 초록
  ⑨ 선택 해제·2D·P&ID에서 가상선 숨김 · 3D 복귀 시 다시 표시
  ⑩ 2D 평면·P&ID 회귀 · DXF · v145 회귀(스팀트랩 끼워넣기) · 예시 도면
  ⑪ 프리뷰 스크린샷(preview-v146-*.png) · 콘솔·페이지 에러 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v146.py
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

PORT = 8986
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.57'
CODE = 59
WEB = 'v146'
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
  const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
  hide(['#drawer', '#toastHost', '#viewHud', '#hud', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#drawHud', '#handTip']);
  if (a.cmdMarker) a.cmdMarker.visible = false;
  window.__camAt = (x, y, z, tx, ty, tz) => { const a = window.__app; a.camAnim = null;
    a.camera.position.set(x, y, z); a.controls.target.set(tx, ty, tz); a.controls.update(); a.markDirty && a.markDirty(); };
  window.__screen = async (x, y, z) => {
    const T = await import('./vendor/three.module.js');
    const a = window.__app;
    a.camera.updateMatrixWorld(); a.camera.updateProjectionMatrix();
    const v = new T.Vector3(x, y, z).project(a.camera);
    const r = a.renderer.domElement.getBoundingClientRect();
    const sx = r.left + (v.x * 0.5 + 0.5) * r.width, sy = r.top + (-v.y * 0.5 + 0.5) * r.height;
    const el = document.elementFromPoint(sx, sy);
    return { x: sx, y: sy, vz: v.z, onCanvas: el === a.renderer.domElement,
      inRect: sx >= r.left && sx <= r.right && sy >= r.top && sy <= r.bottom };
  };
  // 후보 월드 좌표 중 캔버스에 보이고(UI에 안 가림) 화면 안에 들어오는 첫 점
  window.__pickScreen = async (cands) => {
    for (const c of cands) {
      const s = await window.__screen(c[0], c[1], c[2]);
      if (s.onCanvas && s.inRect && Math.abs(s.vz) < 1) return s;
    }
    return null;
  };
  window.__emptyFloor = async () => {
    const T = await import('./vendor/three.module.js');
    const a = window.__app;
    a.camera.updateMatrixWorld(); a.camera.updateProjectionMatrix();
    const r = a.renderer.domElement.getBoundingClientRect();
    for (const z of [-8, -7, -6, -5, 5, 6, 7, 8, -4, 4]) for (const x of [-3, -2, -1, 0, 1, 2, 3]) {
      const v = new T.Vector3(x, 0, z).project(a.camera);
      if (Math.abs(v.x) > 0.95 || Math.abs(v.y) > 0.95) continue;
      const sx = r.left + (v.x * 0.5 + 0.5) * r.width, sy = r.top + (-v.y * 0.5 + 0.5) * r.height;
      if (document.elementFromPoint(sx, sy) === a.renderer.domElement) {
        // 바닥에 장비·배관이 없는 자리인지 — 그 점에서 픽이 없어야 한다
        const ev = { clientX: sx, clientY: sy };
        const hit = a.firstPickHit(a.raycastAt(ev));
        if (!hit && !a.nearestPick(ev, 32)) return { x: sx, y: sy, wx: x, wz: z };
      }
    }
    return null;
  };
  window.__guides = () => window.__app.axisGuides.map((g) => ({
    index: g.index, nid: g.nid, kind: g.kind, label: g.label, specName: g.specName,
    aligned: g.aligned, with: g.alignedWith, color: g.color, opacity: g.opacity,
    point: g.point, axis: g.axis, halfLen: g.halfLen,
  }));
  window.__guideLines = () => window.__app.axisGuidePool.map((l, i) => {
    const p = l.geometry.attributes.position;
    const a0 = { x: p.getX(0), y: p.getY(0), z: p.getZ(0) }, b0 = { x: p.getX(1), y: p.getY(1), z: p.getZ(1) };
    return { i, visible: l.visible, len: Math.hypot(b0.x - a0.x, b0.y - a0.y, b0.z - a0.z),
      a: a0, b: b0, color: '#' + l.material.color.getHexString(), opacity: l.material.opacity,
      dash: !!l.material.isLineDashedMaterial, inScene: !!l.parent && l.parent.parent === window.__app.scene };
  });
  window.__eq = () => window.__app.state.equipment.map((e) => ({ id: e.id, type: e.type, name: e.name, x: e.x, y: e.y, z: e.z }));
  window.__pipes = () => window.__app.state.pipes.map((p) => ({ id: p.id, name: p.name, pts: p.points.map((q) => ({ x: q.x, y: q.y, z: q.z })) }));
  window.__toast = () => { const el = document.querySelector('#toastHost .toast'); return el ? el.textContent : ''; };
  window.__photoScene = () => {
    const a = window.__app, st = window.__store;
    try { a.closeModal(); } catch (e) {}
    a.clearSelection();
    a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const hp = st.makePipe({ name: '가로 배관', bore: '100A', material: 'carbon', conn: 'none',
      points: [{ x: -3, y: 0.8, z: 0 }, { x: 3, y: 0.8, z: 0 }] });
    const vp = st.makePipe({ name: '세로 배관', bore: '100A', material: 'carbon', conn: 'none',
      points: [{ x: 0, y: 2.6, z: 0 }, { x: 0, y: 5.2, z: 0 }] });
    const tee = st.makeEquipment('tee', { name: '티 분기관', x: 0.5, y: 0.8, z: 0, bore: '100A', branch: 'up' });
    a.state.pipes.push(hp, vp); a.state.equipment.push(tee);
    a.rebuild();
    a.select('equipment', tee.id);
    return { tee: tee.id, hp: hp.id, vp: vp.id };
  };
  window.__pipePipeScene = () => {
    const a = window.__app, st = window.__store;
    try { a.closeModal(); } catch (e) {}
    a.clearSelection();
    a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const p1 = st.makePipe({ name: '아래 배관', bore: '100A', material: 'carbon', conn: 'none',
      points: [{ x: -1.5, y: 0.8, z: 0.25 }, { x: 1.5, y: 0.8, z: 0.25 }] });
    const p2 = st.makePipe({ name: '윗 배관', bore: '100A', material: 'carbon', conn: 'none',
      points: [{ x: -2.5, y: 0.8, z: 0 }, { x: 2.5, y: 0.8, z: 0 }] });
    a.state.pipes.push(p1, p2); a.rebuild(); a.select('pipe', p1.id);
    return { src: p1.id, dst: p2.id };
  };
  window.__fitFitScene = () => {
    const a = window.__app, st = window.__store;
    try { a.closeModal(); } catch (e) {}
    a.clearSelection();
    a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const hp = st.makePipe({ name: '가로 배관', bore: '100A', material: 'carbon', conn: 'none',
      points: [{ x: -3, y: 0.8, z: 0 }, { x: 3, y: 0.8, z: 0 }] });
    const tee = st.makeEquipment('tee', { name: '티 분기관', x: 0.5, y: 0.8, z: 0, bore: '100A', branch: 'up' });
    const v = st.makeEquipment('valve', { name: '게이트 밸브', x: 0, y: 2.5, z: 0, bore: '100A', dir: [0, 1, 0] });
    a.state.pipes.push(hp); a.state.equipment.push(tee, v); a.rebuild(); a.select('equipment', tee.id);
    return { tee: tee.id, valve: v.id };
  };
  window.__beauty = () => {
    // 미리보기용 — 조작 크롬을 숨기고 3D 장면만 크게 보여 준다
    hide(['#topbar', '#cmdForm', '#dirPad', '#props', '#toastHost', '#viewHud', '#drawer', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#pickBar']);
    const a = window.__app, st = window.__store;
    a.clearSelection();
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const hp = st.makePipe({ name: '가로 배관', bore: '100A', material: 'carbon', conn: 'none',
      points: [{ x: -2.2, y: 0.8, z: 0 }, { x: 2.2, y: 0.8, z: 0 }] });
    const vp = st.makePipe({ name: '세로 배관', bore: '100A', material: 'carbon', conn: 'none',
      points: [{ x: 0, y: 2.4, z: 0 }, { x: 0, y: 5.4, z: 0 }] });
    const tee = st.makeEquipment('tee', { name: '티 분기관', x: 0.5, y: 0.8, z: 0, bore: '100A', branch: 'up' });
    a.state.pipes.push(hp, vp); a.state.equipment.push(tee);
    a.rebuild();
    a.select('equipment', tee.id);
    window.__camAt(4.6, 3.6, 9.4, 0.0, 2.35, 0);
    return { tee: tee.id, vp: vp.id };
  };
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def shot_ok(path, min_lum=20):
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


def shot(page, name, retries=4, min_lum=12):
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
    check('index.html ?v=146 2곳(css·main.js) · ?v=145 없음',
          idx.count('?v=146') == 2 and '?v=145' not in idx,
          f"v146={idx.count('?v=146')} v145={idx.count('?v=145')}")
    stale = [f for f in js_files if '?v=145' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=146' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=145 없음 · ?v=146 사용(6파일)', not stale and len(used) == 6,
          f'v146 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v146 · 웹 v146 · 앱 v1.0.57)',
          'id="appVer"' in idx and '>v146<' in idx and '웹 v146 · 앱 v1.0.57' in idx)
    check('index.html 🎯 직선 맞춤 대상 선택 바(#pickBar · #pickBarCancel)', 'id="pickBar"' in idx and 'id="pickBarCancel"' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.57 / 59 / v146',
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
    check('downloads/easypipe.apk = easypipe-v1.0.57.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.57 링크 · 1.0.56 없음', 'easypipe-v1.0.57.apk' in dl and '1.0.56' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 59 / 1.0.57',
          'versionCode = 59' in gr and 'versionName = "1.0.57"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v146(1.0.57) 항목', '| **146** | **1.0.57**' in logtxt)
    check('docs/android-app.md 최신 1.0.57 / 59', 'versionCode `59` · versionName `1.0.57`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    mn = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    check('main.js — 🎯 직선 맞춤·📏 가상 연장선 코드 표식',
          'data-act="pickalign"' in mn and '🎯 직선 맞춤' in mn and 'togglePickAlign()' in mn
          and 'startPickAlign()' in mn and 'cancelPickAlign(' in mn and 'tryPickAlignAt(ev)' in mn
          and 'alignSelectedToTarget(items, targetSpec)' in mn and "pushUndo('🎯 직선 맞춤')" in mn
          and 'chooseAlignAxis(' in mn and 'supportHorizontalAxisOf(' in mn and 'axisPortsOf(' in mn
          and 'if (this.pickAlignMode) { this.tryPickAlignAt(ev); return; }' in mn)
    check('main.js — 가상 연장선 상수·생성·색 전환(#4ade80 · ±6m · 5mm)',
          'const GUIDE_HALF_LEN = 6.0' in mn and 'const GUIDE_ALIGN_TOL = 0.005' in mn
          and 'const GUIDE_ALIGNED_COLOR = 0x4ade80' in mn and 'updateAxisGuides()' in mn
          and 'setupAxisGuides()' in mn and 'LineDashedMaterial' in mn
          and 'this.updateAxisGuides();' in mn and 'axisGuides' in mn)
    check('main.js — 가상선 숨김 연결(선택 해제·2D·캡처 제외)',
          'if (!this.selection) { this.updateAxisGuides(); return; }' in mn
          and 'if (this.axisGuideGroup) this.axisGuideGroup.visible = false;' in mn
          and "if (m !== '3d' && this.pickAlignMode) this.cancelPickAlign(true);" in mn
          and 'this.updateAxisGuides();        // v146' in mn)
    css = open(os.path.join(ROOT, 'css/style.css'), encoding='utf-8').read()
    check('style.css — .pick-bar 직선 맞춤 안내 바', '.pick-bar' in css and '#d89b2a' in css)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 59 / 1.0.57',
          "versionCode='59'" in apk_badging and "versionName='1.0.57'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        c2 = z.read('assets/css/style.css').decode('utf-8')
        check('APK assets — v146 · pickAlignMode · updateAxisGuides · pickBar · ?v=145 없음',
              '?v=146' in m and 'updateAxisGuides' in m and 'tryPickAlignAt' in m
              and 'v146' in i2 and 'pickBar' in i2 and '.pick-bar' in c2
              and '?v=145' not in m and '?v=145' not in i2)
    except Exception as exc:
        check('APK assets 검사', False, str(exc)[:120])


def run_browser():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        # 390×844 모바일 실브라우저 (기기 픽셀비 2 · 손가락 탭)
        c = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                          has_touch=True, is_mobile=True, accept_downloads=True)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=146', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); localStorage.removeItem('smilePiping3D.autosave'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        vp = pg.viewport_size
        check('뷰포트 390×844 모바일', vp['width'] == 390 and vp['height'] == 844, str(vp))
        pg.evaluate(SETUP)
        pg.evaluate("async (n) => { window.__store = await import('./js/store.js?v=' + n); window.__dxf = await import('./js/dxf.js?v=' + n); }", '146')

        def btn(name_sel, wait=1050):
            pg.wait_for_timeout(wait)
            pg.locator(name_sel).first.click()
            pg.wait_for_timeout(160)

        def click_world(cands):
            sc = pg.evaluate("async (cs) => await window.__pickScreen(cs)", cands)
            if not sc:
                return None
            pg.mouse.click(sc['x'], sc['y'])
            pg.wait_for_timeout(260)
            return sc

        # ══════════════════════════════════════════════════════════════════
        print('\n① 📏 가상 연장선 — 티 선택 시 3포트 ±6m 가이드선 · 정렬된 축은 초록')
        ids = pg.evaluate("() => window.__photoScene()")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__camAt(3.5, 4.2, 7.5, 0.2, 1.8, 0)")
        pg.wait_for_timeout(200)
        g1 = pg.evaluate("() => window.__guides()")
        lines1 = pg.evaluate("() => window.__guideLines()")
        by_nid = {g['nid']: g for g in g1}
        check('티(분기관) 선택 → 가상 연장선 3줄(직진 A·B·분기) 표시',
              len(g1) == 3 and set(by_nid) == {'runA', 'runB', 'branch'}
              and all(l['visible'] for l in lines1[:3]) and len(lines1) >= 3,
              f"guides={[g['nid'] for g in g1]} lines={len(lines1)}")
        check('가상 연장선 길이 ±6m(총 12m) · 점선(LineDashedMaterial) · scene 직속 그룹',
              all(abs(l['len'] - 12.0) < 0.002 for l in lines1[:3]) and all(l['dash'] for l in lines1[:3])
              and all(l['inScene'] for l in lines1[:3]) and all(g['halfLen'] == 6 for g in g1),
              f"len={[round(l['len'],3) for l in lines1[:3]]} dash={[l['dash'] for l in lines1[:3]]}")
        br0 = by_nid['branch']
        check('branch(분기) 가이드 — 세로 배관과 500mm 어긋나 미정렬(호박색 #ffc247 · opacity 0.55)',
              (not br0['aligned']) and br0['with'] is None and br0['color'] == '#ffc247'
              and abs(br0['opacity'] - 0.55) < 0.01 and abs(br0['point']['x'] - 0.5) < 0.001
              and abs(br0['axis']['y'] - 1.0) < 0.001,
              f"aligned={br0['aligned']} color={br0['color']} p={br0['point']}")
        check('직진 A·B 가이드 — 얹힌 가로 배관 중심선과 이미 일직선(초록 #4ade80 · opacity 0.95)',
              by_nid['runA']['aligned'] and by_nid['runA']['color'] == '#4ade80'
              and by_nid['runA']['with'] == '가로 배관 중심선'
              and by_nid['runB']['aligned'] and by_nid['runB']['color'] == '#4ade80'
              and abs(by_nid['runA']['opacity'] - 0.95) < 0.01,
              f"with={by_nid['runA']['with']} runA={by_nid['runA']['color']} runB={by_nid['runB']['color']}")
        check('가이드선은 root(픽 대상) 밖 scene 직속 — 3D 선택을 가로채지 않음',
              pg.evaluate("() => { const a = window.__app; let inside = false; a.root.traverse((o) => { if (o.userData && o.userData.axisGuide) inside = true; }); return !inside && !!a.axisGuideGroup && a.axisGuideGroup.parent === a.scene; }"))

        # ══════════════════════════════════════════════════════════════════
        print('\n② 🎯 직선 맞춤 모드 — 버튼 · 강조(.on) · 안내 바 · 취소(버튼/ESC/빈 바닥)')
        has_btn = pg.evaluate("() => { const b = document.querySelector('[data-act=\"pickalign\"]'); return b ? { text: b.textContent.trim(), title: b.title, inMove: !!b.closest('.move-steps') } : null; }")
        check('위치 이동 패널에 🎯 직선 맞춤 버튼(data-act="pickalign") · 🧲 맞춤 옆',
              bool(has_btn) and '직선 맞춤' in has_btn['text'] and has_btn['inMove'], str(has_btn)[:120])

        btn('[data-act="pickalign"]')
        st1 = pg.evaluate("() => ({ mode: window.__app.pickAlignMode, bar: !document.querySelector('#pickBar').hidden, barText: document.querySelector('#pickBarInfo').textContent, btn: document.querySelector('[data-act=\"pickalign\"]').className, pressed: document.querySelector('[data-act=\"pickalign\"]').getAttribute('aria-pressed'), hint: (document.querySelector('.pick-align-hint')||{}).textContent || '', toast: window.__toast() })")
        check('🎯 직선 맞춤 누름 → 대상 선택 모드(버튼 .on · aria-pressed · 안내 바 · 안내 문구)',
              st1['mode'] and st1['bar'] and '맞출 배관이나 부속을' in st1['barText']
              and 'on' in st1['btn'] and st1['pressed'] == 'true' and '맞출 배관·부속' in st1['hint']
              and '맞출 배관이나 부속을' in st1['toast'],
              f"mode={st1['mode']} bar={st1['bar']} btn={st1['btn']} toast={st1['toast'][:40]}")
        pg.screenshot(path=os.path.join(ROOT, 'preview-v146-pick-mode.png'))
        # ESC 취소
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(200)
        esc = pg.evaluate("() => ({ mode: window.__app.pickAlignMode, bar: !document.querySelector('#pickBar').hidden, toast: window.__toast(), sel: !!window.__app.selection })")
        check('ESC → 직선 맞춤 취소(모드 해제 · 안내 바 숨김 · 선택 유지)',
              (not esc['mode']) and (not esc['bar']) and '취소' in esc['toast'] and esc['sel'], str(esc)[:140])
        # 다시 눌러 취소
        btn('[data-act="pickalign"]')
        btn('[data-act="pickalign"]', 500)
        tg = pg.evaluate("() => ({ mode: window.__app.pickAlignMode, bar: !document.querySelector('#pickBar').hidden, toast: window.__toast() })")
        check('🎯 직선 맞춤 다시 누름 → 취소(토글)', (not tg['mode']) and (not tg['bar']) and '취소' in tg['toast'], str(tg)[:120])
        # 빈 바닥 탭 취소
        btn('[data-act="pickalign"]')
        ep = pg.evaluate("() => window.__emptyFloor()")
        if ep:
            pg.mouse.click(ep['x'], ep['y'])
            pg.wait_for_timeout(260)
        em = pg.evaluate("() => ({ mode: window.__app.pickAlignMode, bar: !document.querySelector('#pickBar').hidden, toast: window.__toast(), sel: !!window.__app.selection })")
        check('빈 바닥 탭 → 직선 맞춤 취소(선택 유지)', bool(ep) and (not em['mode']) and (not em['bar']) and em['sel'] and '취소' in em['toast'], f"pt={ep} {str(em)[:110]}")

        # ══════════════════════════════════════════════════════════════════
        print('\n③④ 사진 시나리오 — 가로 배관 위 티 + 위쪽 세로 배관 · 실제 캔버스 탭 · 되돌리기')
        pg.evaluate("() => window.__photoScene()")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__camAt(3.5, 4.2, 7.5, 0.2, 1.8, 0)")
        pg.wait_for_timeout(200)
        t0 = pg.evaluate("() => window.__eq()[0]")
        btn('[data-act="pickalign"]')
        hit = click_world([[0, 3.6, 0], [0, 3.2, 0], [0, 4.2, 0], [0, 4.6, 0]])
        t1 = pg.evaluate("() => window.__eq()[0]")
        g2 = pg.evaluate("() => window.__guides()")
        b2 = {g['nid']: g for g in g2}['branch'] if any(g['nid'] == 'branch' for g in g2) else None
        tm = pg.evaluate("() => ({ mode: window.__app.pickAlignMode, bar: !document.querySelector('#pickBar').hidden, toast: window.__toast(), lastMove: window.__app.lastMove })")
        check('세로 배관 탭(실제 캔버스 클릭) → 티 X 0.500 → 0.000m 정렬 · Y 0.8 · Z 0 유지',
              bool(hit) and abs(t1['x'] - 0.0) < 0.0005 and abs(t1['y'] - t0['y']) < 0.0005
              and abs(t1['z'] - t0['z']) < 0.0005 and abs(t0['x'] - 0.5) < 0.0005,
              f"before={t0['x']},{t0['y']},{t0['z']} after={t1['x']},{t1['y']},{t1['z']}")
        check('완료 후 모드 자동 해제 · 안내 바 숨김 · 토스트 `🎯 …와 일직선 맞춤 · 0.0mm (X -500mm 이동)`',
              (not tm['mode']) and (not tm['bar']) and '일직선 맞춤' in tm['toast'] and '0.0mm' in tm['toast']
              and '세로 배관 중심선' in tm['toast'] and 'X -500mm' in tm['toast']
              and '직선 맞춤' in (tm['lastMove'] or ''),
              f"toast={tm['toast']} lastMove={tm['lastMove']}")
        check('정렬 후 branch 가상선 초록(#4ade80 · opacity 0.95) · alignedWith 세로 배관 중심선',
              bool(b2) and b2['aligned'] and b2['color'] == '#4ade80' and abs(b2['opacity'] - 0.95) < 0.01
              and b2['with'] == '세로 배관 중심선' and abs(b2['point']['x'] - 0.0) < 0.0005
              and abs(b2['point']['z'] - 0.0) < 0.0005,
              str(b2)[:200] if b2 else 'no branch guide')
        gl_after = pg.evaluate("() => window.__guideLines()")
        if b2:
            ln = gl_after[b2['index']]
            check('정렬 후 branch 가이드선 3D 좌표도 x=0 · ±6m(12m) 유지',
                  abs(ln['a']['x']) < 0.0005 and abs(ln['b']['x']) < 0.0005 and abs(ln['len'] - 12.0) < 0.002
                  and ln['color'] == '#4ade80',
                  f"a=({ln['a']['x']:.3f},{ln['a']['y']:.3f},{ln['a']['z']:.3f}) b=({ln['b']['x']:.3f},{ln['b']['y']:.3f},{ln['b']['z']:.3f}) len={ln['len']:.3f}")
        # 되돌리기
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        t2 = pg.evaluate("() => window.__eq()[0]")
        g3 = pg.evaluate("() => window.__guides()")
        lines3 = pg.evaluate("() => window.__guideLines()")
        check('되돌리기(undo) → 티 X 0.500m 복원 · Y·Z 그대로',
              abs(t2['x'] - 0.5) < 0.0005 and abs(t2['y'] - 0.8) < 0.0005 and abs(t2['z'] - 0.0) < 0.0005,
              f"x={t2['x']} y={t2['y']} z={t2['z']}")
        check('undo로 선택이 풀리면 가상선 숨김(메타 0 · 선 visible 0)',
              len(g3) == 0 and all(not l['visible'] for l in lines3), f"guides={len(g3)} lines={len(lines3)}")
        # 다시 선택하면 정렬 전(호박색)으로 복귀
        pg.evaluate("() => window.__app.select('equipment', window.__app.state.equipment[0].id)")
        pg.wait_for_timeout(200)
        g4 = pg.evaluate("() => window.__guides()")
        b4 = {g['nid']: g for g in g4}['branch']
        check('되돌린 뒤 티를 다시 고르면 branch 가상선 다시 미정렬(호박색)', (not b4['aligned']) and b4['color'] == '#ffc247', str(b4)[:120])

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 보폭 이동(→/←) 중 가상선 실시간 갱신 · ⑥ 드래그 추적')
        # 정렬 먼저 — 다시 고르면 카메라가 고른 것 기준으로 옮겨가므로 카메라를 다시 잡는다
        pg.evaluate("() => window.__app.select('equipment', window.__app.state.equipment[0].id)")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__camAt(3.5, 4.2, 7.5, 0.2, 1.8, 0)")
        pg.wait_for_timeout(250)
        btn('[data-act="pickalign"]')
        click_world([[0, 3.6, 0], [0, 3.2, 0], [0, 4.2, 0]])
        a5 = pg.evaluate("() => window.__eq()[0]")
        check('다시 정렬(세로 배관 탭) → 티 X 0.000m', abs(a5['x']) < 0.0005, f"x={a5['x']}")
        btn('[data-act="mv"][data-axis="x"][data-sign="1"]', 700)
        m1 = pg.evaluate("() => ({ eq: window.__eq()[0], g: window.__guides().map((g) => ({ nid: g.nid, al: g.aligned, c: g.color })) })")
        btn('[data-act="mv"][data-axis="x"][data-sign="-1"]', 500)
        m2 = pg.evaluate("() => ({ eq: window.__eq()[0], g: window.__guides().map((g) => ({ nid: g.nid, al: g.aligned, c: g.color })) })")
        bm1 = [g for g in m1['g'] if g['nid'] == 'branch'][0]
        bm2 = [g for g in m2['g'] if g['nid'] == 'branch'][0]
        check('→ 500mm 이동 → 티 X 0.500m · branch 가상선 즉시 호박색(aligned false)',
              abs(a5['x']) < 0.0005 and abs(m1['eq']['x'] - 0.5) < 0.0005 and (not bm1['al']) and bm1['c'] == '#ffc247',
              f"x={m1['eq']['x']} branch={bm1}")
        check('← 500mm 복귀 → 티 X 0.000m · branch 가상선 즉시 초록(aligned true)',
              abs(m2['eq']['x']) < 0.0005 and bm2['al'] and bm2['c'] == '#4ade80', f"x={m2['eq']['x']} branch={bm2}")

        # 드래그 — 조작 크롬(속성 창)을 잠시 숨겨 티가 보이는 자리에서 실제 드래그
        pg.evaluate("() => { const a = window.__app; a.moveDrag = true; a.renderer.domElement.classList.add('move-drag'); document.querySelector('#props').style.display = 'none'; }")
        pg.evaluate("() => window.__camAt(3.0, 5.2, 8.0, 0.0, 1.0, 0)")
        pg.wait_for_timeout(220)
        gs = pg.evaluate("async () => await window.__pickScreen([[0, 0.85, 0], [0.1, 0.85, 0], [-0.1, 0.85, 0]])")
        if gs:
            pg.mouse.move(gs['x'], gs['y'])
            pg.mouse.down()
            pg.mouse.move(gs['x'] + 42, gs['y'] + 4, steps=6)
            pg.wait_for_timeout(200)
            mid = pg.evaluate("() => { const e = window.__eq()[0]; const g = window.__guides().filter((x) => x.nid === 'branch')[0]; return { x: e.x, z: e.z, md: !!window.__app.moveDragState, moved: window.__app.moveDragState && window.__app.moveDragState.moved, g: g ? { x: g.point.x, z: g.point.z, al: g.aligned, c: g.color } : null }; }")
            pg.mouse.up()
            pg.wait_for_timeout(220)
            end = pg.evaluate("() => ({ e: window.__eq()[0], g: window.__guides().filter((x) => x.nid === 'branch')[0] })")
        else:
            mid, end = {}, {}
        check('드래그 중(손 떼기 전) branch 가상선 점이 티 좌표를 실시간 추적 · 강조 해제(호박색)',
              bool(gs) and mid.get('md') and mid.get('moved') and abs(mid['x'] - 0.0) > 0.05
              and abs(mid['g']['x'] - mid['x']) < 0.002 and abs(mid['g']['z'] - mid['z']) < 0.002
              and (not mid['g']['al']) and mid['g']['c'] == '#ffc247',
              f"mid={mid}")
        check('드래그 종료 후에도 가상선이 옮긴 자리에서 미정렬 유지 · Y 높이 그대로',
              bool(end) and abs(end['g']['point']['x'] - end['e']['x']) < 0.002 and abs(end['e']['y'] - 0.8) < 0.0005
              and (not end['g']['aligned']),
              f"end={end['e']['x'] if end else None},{end['e']['y'] if end else None} gx={end['g']['point']['x'] if end else None}")
        pg.evaluate("() => { const a = window.__app; a.moveDrag = false; a.renderer.domElement.classList.remove('move-drag'); document.querySelector('#props').style.display = ''; }")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑦ 배관↔배관 일직선 맞춤 — Z 0.250 → 0.000m · Y 유지 · 두 끝 가이드 초록')
        pp = pg.evaluate("() => window.__pipePipeScene()")
        pg.wait_for_timeout(220)
        pg.evaluate("() => window.__camAt(0.5, 4.5, 6.5, 0.0, 0.8, 0.1)")
        pg.wait_for_timeout(200)
        gpp0 = pg.evaluate("() => window.__guides()")
        check('배관 선택 시 가상 연장선 2줄(시작·끝) · 윗 배관과 250mm 어긋나 미정렬',
              len(gpp0) == 2 and all(not g['aligned'] for g in gpp0) and all(g['kind'] == 'pipeEnd' for g in gpp0),
              str([(g['nid'], g['aligned']) for g in gpp0]))
        btn('[data-act="pickalign"]')
        hp2 = click_world([[1.2, 0.8, 0.0], [1.6, 0.8, 0.0], [0.8, 0.8, 0.0]])
        pp1 = pg.evaluate("() => ({ pipes: window.__pipes(), guides: window.__guides(), toast: window.__toast(), mode: window.__app.pickAlignMode })")
        src = [p for p in pp1['pipes'] if p['id'] == pp['src']][0]
        check('윗 배관 탭 → source Z 0.250 → 0.000m · Y 0.8 유지 · X 그대로',
              bool(hp2) and abs(src['pts'][0]['z']) < 0.0005 and abs(src['pts'][1]['z']) < 0.0005
              and abs(src['pts'][0]['y'] - 0.8) < 0.0005 and abs(src['pts'][0]['x'] + 1.5) < 0.0005
              and abs(src['pts'][1]['x'] - 1.5) < 0.0005,
              str(src['pts']))
        check('배관↔배관 완료 — 토스트 `윗 배관 중심선와 일직선 맞춤 · 0.0mm (Z -250mm 이동)` · 두 끝 가이드 초록',
              '윗 배관 중심선' in pp1['toast'] and '일직선 맞춤' in pp1['toast'] and '0.0mm' in pp1['toast']
              and 'Z -250mm' in pp1['toast'] and all(g['aligned'] and g['color'] == '#4ade80' and g['with'] == '윗 배관 중심선' for g in pp1['guides'])
              and (not pp1['mode']),
              f"toast={pp1['toast']} guides={[(g['aligned'], g['with']) for g in pp1['guides']]}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑧ 부속↔부속 일직선 맞춤 — 티 분기 ↔ 세로 게이트밸브 접합면 축')
        ff = pg.evaluate("() => window.__fitFitScene()")
        pg.wait_for_timeout(220)
        pg.evaluate("() => window.__camAt(2.5, 4.2, 6.8, 0.2, 1.8, 0)")
        pg.wait_for_timeout(200)
        gf0 = pg.evaluate("() => window.__guides()")
        check('부속 선택 — 티 3포트 가상선 · branch 미정렬(호박색)', len(gf0) == 3 and any(g['nid'] == 'branch' and not g['aligned'] for g in gf0), str([(g['nid'], g['aligned']) for g in gf0]))
        btn('[data-act="pickalign"]')
        hv = click_world([[0, 2.6, 0], [0, 2.45, 0], [0, 2.75, 0], [0.12, 2.95, 0]])
        ff1 = pg.evaluate("() => ({ eq: window.__eq(), guides: window.__guides(), toast: window.__toast(), mode: window.__app.pickAlignMode })")
        tee1 = [e for e in ff1['eq'] if e['id'] == ff['tee']][0]
        br = [g for g in ff1['guides'] if g['nid'] == 'branch'][0]
        check('세로 게이트밸브 탭 → 티 X 0.500 → 0.000m · Y 0.8 · Z 0 유지',
              bool(hv) and abs(tee1['x']) < 0.0005 and abs(tee1['y'] - 0.8) < 0.0005 and abs(tee1['z']) < 0.0005,
              f"tee={tee1}")
        check('부속↔부속 완료 — branch 가상선 초록 · alignedWith `게이트 밸브 접합면` · 토스트 일직선',
              br['aligned'] and br['color'] == '#4ade80' and br['with'] == '게이트 밸브 접합면'
              and '일직선 맞춤' in ff1['toast'] and '0.0mm' in ff1['toast'] and 'X -500mm' in ff1['toast']
              and (not ff1['mode']),
              f"with={br['with']} toast={ff1['toast']}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑨⑩ 가상선 숨김 · 2D·P&ID 회귀 · DXF · v145 회귀 · 예시 도면')
        pg.evaluate("() => window.__photoScene()")
        pg.wait_for_timeout(220)
        pg.evaluate("() => window.__camAt(3.5, 4.2, 7.5, 0.2, 1.8, 0)")
        pg.wait_for_timeout(200)
        # 2D 평면
        pg.evaluate("() => { const a = window.__app; a.setMode('plan', true); a.twoD.setView('top'); }")
        pg.wait_for_timeout(450)
        plan = pg.evaluate("""() => {
          const a = window.__app; const t = a.twoD; t.draw && t.draw();
          const prims = t.sheet ? t.sheet.prims : [];
          const texts = prims.filter((p) => p.k === 't').map((p) => p.s);
          return { n: prims.length, fit: prims.filter((p) => p.layer === 'FITTING').length,
            texts, guides: window.__app.axisGuides.length, vis: window.__app.axisGuidePool.filter((l) => l.visible).length };
        }""")
        check('2D 평면 모드 — 가상 연장선 숨김 · 배관·티 평면 원시도형 정상(회귀 0)',
              plan['guides'] == 0 and plan['vis'] == 0 and plan['n'] > 15
              and any(x == '6,000' for x in plan['texts']) and any(x == '2,600' for x in plan['texts']),
              f"guides={plan['guides']} vis={plan['vis']} prims={plan['n']} texts={plan['texts'][:6]}")
        shot(pg, 'preview-v146-2d.png', retries=2, min_lum=6)
        # P&ID
        pg.evaluate("() => { const a = window.__app; a.setMode('pid', true); a.twoD.setView('top'); }")
        pg.wait_for_timeout(450)
        pid = pg.evaluate("""() => {
          const a = window.__app; const t = a.twoD; t.draw && t.draw();
          const prims = t.sheet ? t.sheet.prims : [];
          const texts = prims.filter((p) => p.k === 't').map((p) => p.s);
          return { n: prims.length, fit: prims.filter((p) => p.layer === 'FITTING').length,
            texts, guides: window.__app.axisGuides.length, vis: window.__app.axisGuidePool.filter((l) => l.visible).length };
        }""")
        check('P&ID 모드 — 가상 연장선 숨김 · 티·배관 기호·치수 숫자 정상(회귀 0)',
              pid['guides'] == 0 and pid['vis'] == 0 and pid['n'] > 10
              and any(x == '6,000' for x in pid['texts']) and any(x == '2,600' for x in pid['texts']),
              f"guides={pid['guides']} prims={pid['n']} texts={pid['texts'][:6]}")
        shot(pg, 'preview-v146-pid.png', retries=2, min_lum=6)
        # DXF
        dxf = pg.evaluate("""() => {
          const a = window.__app;\n          const plan = window.__dxf.buildPlan(a.state);\n          const pidPlan = window.__dxf.buildPid(a.state);\n          return { planLen: plan.prims.length, dxfLen: window.__dxf.toDXF(plan.prims, { title: a.state.name }).length,\n            pidLen: pidPlan.prims.length, dxfPidLen: window.__dxf.toDXF(pidPlan.prims, { title: a.state.name }).length };\n        }""")
        check('DXF 내보내기(평면·P&ID) 정상 생성', dxf['dxfLen'] > 300 and dxf['dxfPidLen'] > 200, str(dxf))
        # 3D 복귀 시 가상선 다시 표시
        pg.evaluate("() => window.__app.setMode('3d', true)")
        pg.wait_for_timeout(300)
        back = pg.evaluate("() => ({ g: window.__guides(), vis: window.__app.axisGuidePool.filter((l) => l.visible).length })")
        check('3D 복귀 → 가상 연장선 다시 표시(3줄)',
              len(back['g']) == 3 and back['vis'] == 3, f"guides={len(back['g'])} vis={back['vis']}")
        # 선택 해제 → 숨김
        pg.evaluate("() => window.__app.clearSelection()")
        pg.wait_for_timeout(200)
        cl = pg.evaluate("() => ({ g: window.__app.axisGuides.length, vis: window.__app.axisGuidePool.filter((l) => l.visible).length, stored: !!window.__app.selection })")
        check('선택 해제(clearSelection) → 가상 연장선 완전히 숨김', cl['g'] == 0 and cl['vis'] == 0 and not cl['stored'], str(cl))

        # v145 회귀 — 끼워넣기(스팀트랩 trim) + 예시 도면
        v145 = pg.evaluate("""() => {
          const a = window.__app, st = window.__store;
          try { a.closeModal(); } catch (e) {}
          a.clearSelection();
          a.state.equipment = []; a.state.notes = [];
          a.state.pipes = [st.makePipe({ name: 'TEST 배관', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: -2, y: 0.8, z: 0 }, { x: 2, y: 0.8, z: 0 }] })];
          a.rebuild(); a.select('pipe', a.state.pipes[0].id);
          a.openInsertPicker();
          const chips = [...document.querySelectorAll('#modalBody [data-ins]')].map((x) => x.dataset.ins);
          const b = document.querySelector('#modalBody [data-ins="steam_trap"]');
          if (b) b.click();
          const m = document.querySelector('#modalBody [data-insmode="trim"]');
          if (m) m.click();
          try { a.closeModal(); } catch (e) {}
          // v145 끼워넣기 체인 — MOV push까지
          const last = a.state.pipes[a.state.pipes.length - 1];
          if (last) { a.select('pipe', last.id); a.insertIntoPipe('mov', null, 'push'); }
          try { a.closeModal(); } catch (e) {}
          const eq = a.state.equipment[0];
          const faces = eq ? st.equipConnectFaces(eq) : [];
          const ends = [];
          a.state.pipes.forEach((p) => { ends.push(p.points[0], p.points[p.points.length - 1]); });
          const gaps = faces.map((f) => Math.min(...ends.map((q) => Math.hypot(q.x - f.tip.x, q.y - f.tip.y, q.z - f.tip.z))));
          const total = a.state.pipes.reduce((s, p) => s + st.pipeLength(p.points), 0);
          return { chips, type: eq && eq.type, w: eq && eq.w, gapmax: gaps.length ? Math.max(...gaps) : 9, total, pipes: a.state.pipes.length, eqCount: a.state.equipment.length };
        }""")
        check('v145 회귀 — 끼워넣기 칩(스팀트랩·MOV·니쁠·유니온) · 스팀트랩 100A trim 406mm · MOV push · 접합면 틈 0.000m',
              all(c in v145['chips'] for c in ['steam_trap', 'mov', 'nipple', 'union'])
              and v145['type'] == 'steam_trap' and abs(v145['w'] - 0.406) < 0.0006
              and v145['gapmax'] < 0.0006 and abs(v145['total'] - 3.594) < 0.003 and v145['pipes'] == 3
              and v145['eqCount'] == 2,
              str(v145)[:220])
        # v145 2D 평면·P&ID 회귀 — 스팀트랩·MOV 부속 기호(FITTING 원시도형)
        pg.evaluate("() => { const a = window.__app; a.setMode('plan', true); a.twoD.setView('top'); }")
        pg.wait_for_timeout(500)
        v145_2d = pg.evaluate("""() => { const a = window.__app; const t = a.twoD; t.draw && t.draw();
          const pr = t.sheet ? t.sheet.prims : []; return { n: pr.length, fit: pr.filter((p) => p.layer === 'FITTING').length,
            texts: pr.filter((p) => p.k === 't').map((p) => p.s) }; }""")
        pg.evaluate("() => { const a = window.__app; a.setMode('pid', true); a.twoD.setView('top'); }")
        pg.wait_for_timeout(500)
        v145_pid = pg.evaluate("""() => { const a = window.__app; const t = a.twoD; t.draw && t.draw();
          const pr = t.sheet ? t.sheet.prims : []; return { n: pr.length, fit: pr.filter((p) => p.layer === 'FITTING').length,
            texts: pr.filter((p) => p.k === 't').map((p) => p.s) }; }""")
        check('v145 2D 평면·P&ID 회귀 — 스팀트랩·MOV 부속 기호(FITTING) · 치수 숫자 유지',
              v145_2d['fit'] >= 4 and v145_2d['n'] > 15 and v145_pid['fit'] >= 4 and v145_pid['n'] > 15
              and any(',' in x for x in v145_2d['texts']) and any(',' in x for x in v145_pid['texts']),
              f"plan n={v145_2d['n']} fit={v145_2d['fit']} · pid n={v145_pid['n']} fit={v145_pid['fit']}")
        pg.evaluate("() => window.__app.setMode('3d', true)")
        pg.wait_for_timeout(200)
        ex = pg.evaluate("""() => { const a = window.__app; try { a.closeModal(); } catch (e) {} a.loadExample(); a.setMode('3d', true); return { eq: a.state.equipment.length, pipes: a.state.pipes.length, err: window.__errors.length }; }""")
        check('예시 도면 불러오기 회귀 — 장비·배관 생성 · 오류 0', ex['eq'] >= 3 and ex['pipes'] >= 2 and ex['err'] == 0, str(ex))

        # ══════════════════════════════════════════════════════════════════
        print('\n⑪ 프리뷰 스크린샷 — 기준선(정렬 전) · 정렬 후')
        pg.evaluate("() => { const r = window.__beauty(); window.__bIds = r; }")
        pg.wait_for_timeout(500)
        pg.evaluate(FRAME)
        pg.wait_for_timeout(400)
        shot(pg, 'preview-v146-guideline.png', retries=3, min_lum=8)
        gb = pg.evaluate("() => window.__guides()")
        check('preview-v146-guideline — 정렬 전 티 선택: branch 호박색 · runA/B 초록',
              any(g['nid'] == 'branch' and not g['aligned'] and g['color'] == '#ffc247' for g in gb)
              and any(g['nid'] == 'runA' and g['aligned'] and g['color'] == '#4ade80' for g in gb),
              str([(g['nid'], g['aligned'], g['color']) for g in gb]))
        # 정렬 후 — 사진 시나리오와 같은 경로(직선 맞춤 버튼 → 세로 배관 탭)를 쓴다
        pg.evaluate("() => { const a = window.__app; a.startPickAlign(); }")
        sc_b = pg.evaluate("async () => await window.__pickScreen([[0, 3.6, 0], [0, 3.2, 0], [0, 4.0, 0]])")
        if sc_b:
            pg.mouse.click(sc_b['x'], sc_b['y'])
            pg.wait_for_timeout(300)
        pg.evaluate(FRAME)
        pg.wait_for_timeout(400)
        shot(pg, 'preview-v146-align-after.png', retries=3, min_lum=8)
        ga = pg.evaluate("() => ({ eq: window.__eq()[0], guides: window.__guides() })")
        check('preview-v146-align-after — 정렬 후 branch 초록 · 티 X 0.000m',
              abs(ga['eq']['x']) < 0.0005 and any(g['nid'] == 'branch' and g['aligned'] and g['color'] == '#4ade80' for g in ga['guides']),
              f"tee={ga['eq']} branch={[g for g in ga['guides'] if g['nid'] == 'branch']}")

        shots = [os.path.join(ROOT, n) for n in ['preview-v146-guideline.png', 'preview-v146-align-after.png',
                                                 'preview-v146-pick-mode.png', 'preview-v146-2d.png', 'preview-v146-pid.png']]
        bad = [os.path.basename(s) for s in shots if not (os.path.exists(s) and os.path.getsize(s) > 12000 and shot_ok(s, 6))]
        check('preview-v146-* 저장(빈 화면 아님)',
              not bad, 'OK ' + ', '.join(f"{os.path.basename(s)} {os.path.getsize(s) // 1024}KB" for s in shots) if not bad else f'bad={bad}')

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
