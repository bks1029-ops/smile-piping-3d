#!/usr/bin/env python3
"""이지배관 v156(v1.0.67 · versionCode 69) 검증 — 두 손가락 핀치: 확대 중심 자동 이동 · 확대 보폭 · 핀치 직후 오작동 탭 차단.

사용자 영상 2건 실측(2026-12-27 20:27~20:28):
  영상 1 (`34972`, "확대가 왜이렇게 안되니 ㅜㅜ"): 원점(0, 1.2, -1.6) 에서 -20m 떨어진 배관을
   두 손가락으로 벌리면 0~5초는 커지다가 5~12초엔 밸브가 여전히 작은데도 확대가 확 느려졌다
   (카메라-중심 거리가 0.55m 로 줄어든 뒤 확대 보폭이 그 거리에 비례해 1.7%×0.55m 로 까딱거림).
   12~14초엔 화면이 훅 밀리며 `새 시작점으로 커서를 옮겼습니다` 토스트 — 핀치에서 늦게 떨어진
   한 손가락이 바닥 탭으로 오인됐다.
  영상 2 (`34973`, "여기를 찍으면 확대가 정상으로 되네"): 접합면 노즐 125A 를 톡 찍자
   pivotOnPoint 가 중심을 그 끝으로 옮겼고, 그 뒤 확대는 아주 시원하고 정확했다.

v156 수정:
  ① 핀치 시작(둘째 손가락이 닿는 순간) — 두 손가락 중간 좌표로 레이캐스트해 배관·부속·노즐·장비
     (빗나가면 32px 안 nearestPick → 그래도 없으면 바닥)를 잡아 controls.target 을 그 자리로
     150ms 동안 부드럽게 옮긴다(`pinchPivotTarget` · `pinchPivotAnim`). 카메라 위치는 제자리.
  ② 핀치 확대·축소 보폭 — 두 손가락은 거리 비례 보폭 그대로(먼 20~40m 에서도 3.5m 절대 상한 없음),
     핀치 중·직후(320ms)에는 panGain 최대 3배로 완화(`pinchGuardActive`).
  ③ 핀치(두 손가락 제스처) 중·손가락을 떼고 300ms 동안은 한 손가락 탭이 아니다(`multiTouchTapBlocked`
     · `_lastMultiTouchAt` · `MULTI_TAP_GUARD_MS` · `_pinchGesture`) — 바닥 `새 시작점으로 커서를 옮겼습니다`
     · 선택 해제 차단.

실제 터치(Chrome DevTools `Input.dispatchTouchEvent`)로 390×844 모바일 뷰포트에서 검증한다.

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v156.py [--browser-only]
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

PORT = 8996
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.67'
CODE = 69
WEB = 'v156'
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
  const stUrl = performance.getEntriesByType('resource').map((e) => e.name).find((n) => n.includes('/js/store.js')) || './js/store.js';
  window.__store = await import(stUrl);
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.focusNewEquipment = () => false; a.afterDrawCamera = () => {}; a.followCursorIntoView = () => {}; a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
  hide(['#drawer', '#viewHud', '#hud', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#drawHud', '#handTip']);
  if (a.cmdMarker) a.cmdMarker.visible = false;
  window.__toast = () => { const els = document.querySelectorAll('#toastHost .toast'); return els.length ? els[els.length - 1].textContent : ''; };
  window.__cam = () => { const c = a.camera, t = a.controls.target;
    return { p: [c.position.x, c.position.y, c.position.z], t: [t.x, t.y, t.z],
      d: +c.position.distanceTo(t).toFixed(4), q: [c.quaternion.x, c.quaternion.y, c.quaternion.z, c.quaternion.w] }; };
  window.__screenOf = (p) => { const r = a.renderer.domElement.getBoundingClientRect();
    const v = new window.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: +(r.left + (v.x * 0.5 + 0.5) * r.width).toFixed(1), y: +(r.top + (-v.y * 0.5 + 0.5) * r.height).toFixed(1), z: +v.z.toFixed(3) }; };
  window.__angleBetween = (q1, q2) => { const d = Math.abs(q1[0] * q2[0] + q1[1] * q2[1] + q1[2] * q2[2] + q1[3] * q2[3]);
    return +(2 * Math.acos(Math.min(1, d)) * 180 / Math.PI).toFixed(2); };
  // ── 먼 배관 구도 — 원점에서 -18~-20m, z +13.7m 부근 (사용자 영상의 커서 자리) ─────────────
  window.__sceneFar = () => {
    const st = window.__store;
    try { a.closeModal(); } catch (e) {}
    document.querySelectorAll('#toastHost .toast').forEach((el) => el.remove());
    a.clearSelection && a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const bx = -18.6, bz = 13.7;
    const P = []; const E = [];
    P.push(st.makePipe({ name: 'PL-101 100A', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: bx - 6, y: 0.4, z: bz }, { x: bx + 6, y: 0.4, z: bz }] }));
    P.push(st.makePipe({ name: 'PL-102 100A', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: bx - 6, y: 0.4, z: bz }, { x: bx - 6, y: 0.4, z: bz + 2.4 }, { x: bx + 1, y: 0.4, z: bz + 2.4 }] }));
    P.push(st.makePipe({ name: 'PL-103 50A', bore: '50A', material: 'carbon', conn: 'none', points: [{ x: bx - 2, y: 0.4, z: bz }, { x: bx - 2, y: 1.4, z: bz }, { x: bx + 1, y: 1.4, z: bz }] }));
    E.push(st.makeEquipment('valve', { name: 'GV-101 볼밸브', bore: '100A', x: bx - 2.5, y: 0.4, z: bz, dir: [1, 0, 0] }));
    E.push(st.makeEquipment('valve', { name: 'GV-102 볼밸브', bore: '50A', x: bx + 0.2, y: 1.4, z: bz, dir: [1, 0, 0] }));
    a.state.pipes.push(...P); a.state.equipment.push(...E);
    a.rebuild();
    window.__valve = { x: bx - 2.5, y: 0.4, z: bz };
    window.__pipeMid = { x: bx, y: 0.4, z: bz };
    window.__floorPt = { x: bx + 1, y: 0, z: bz + 3 };
    // 카메라는 모델을 내려다보고, 회전·확대 중심(target)은 배관이 아닌 허공(배관 위 0.8m)
    a.camAnim = null; a.pinchPivotAnim = null;
    a.camera.position.set(bx + 10, 8.5, bz + 17);
    a.controls.target.set(bx + 0.5, 1.2, bz - 0.5);
    a.controls.update(); a.markDirty && a.markDirty();
    window.__startCursor = { ...a.cmdCursor };
    return { pipes: P.length, eq: E.length, d0: +a.camera.position.distanceTo(a.controls.target).toFixed(3) };
  };
  window.__setCursor = (x, y, z) => { a.setCmdCursor({ x, y, z }, true); window.__startCursor = { ...a.cmdCursor }; };
  window.__st = () => { const c = a.camera; const t = a.controls.target;
    const v = new window.__three.Vector3(window.__valve.x, window.__valve.y, window.__valve.z);
    const p0 = a.state.pipes && a.state.pipes[0];
    return { cam: window.__cam(), distValve: +c.position.distanceTo(v).toFixed(3), targetValve: +t.distanceTo(v).toFixed(3),
      anim: !!a.pinchPivotAnim, pivot: a._pinchPivot ? { ...a._pinchPivot.point, dist: +a._pinchPivot.dist.toFixed(3) } : null,
      blocked: a.multiTouchTapBlocked(), guard: a.pinchGuardActive(), gesture: !!a._pinchGesture, ptr: a._ptr ? a._ptr.size : -1,
      cursor: { ...a.cmdCursor }, toast: window.__toast(), sel: a.selection ? a.selection.kind + ':' + a.selection.id : null,
      lastMulti: Math.round(performance.now() - (a._lastMultiTouchAt || 0)), guardMs: a.MULTI_TAP_GUARD_MS }; };
  window.__valveScreen = () => window.__screenOf(window.__valve);
  window.__floorScreen = () => window.__screenOf(window.__floorPt);
  window.__nozzle = () => {
    const st = window.__store;
    let f = null;
    a.state.equipment.forEach((e) => { if (f) return; const ns = st.equipNozzles(e); if (ns.length) f = { e, n: ns[0] }; });
    if (!f) return null;
    window.__nozEq = f.e.id; window.__nozTip = { x: f.n.tip.x, y: f.n.tip.y, z: f.n.tip.z };
    return { id: f.e.id, type: f.e.type, label: f.n.label || f.n.dir, bore: f.n.bore, tip: window.__nozTip, screen: window.__screenOf(window.__nozTip) };
  };
  window.__nozSt = () => { const c = a.camera; const t = a.controls.target;
    const v = new window.__three.Vector3(window.__nozTip.x, window.__nozTip.y, window.__nozTip.z);
    return { cam: window.__cam(), distNoz: +c.position.distanceTo(v).toFixed(3), targetNoz: +t.distanceTo(v).toFixed(3),
      sel: a.selection ? a.selection.kind + ':' + a.selection.id : null, toast: window.__toast(), anim: !!a.pinchPivotAnim }; };
  // 앱의 pointerup 처리들 뒤(같은 이벤트·다음 틱)에서 그 순간의 탭 차단 상태를 기록 — 실제 터치(CDP) 뒤 상태 확인용
  window.__upLog = [];
  { const cv = a.renderer.domElement;
    ['pointerup', 'pointercancel'].forEach((t) => cv.addEventListener(t, (e) => {
      // 앱의 버블 리스너들 뒤에 등록된 리스너 — 앱 처리 후 상태를 queueMicrotask 로 기록
      queueMicrotask(() => window.__upLog.push({ id: e.pointerId, blocked: a.multiTouchTapBlocked(), guard: a.pinchGuardActive(),
        ptr: a._ptr ? a._ptr.size : -1, dt: Math.round(performance.now() - (a._lastMultiTouchAt || 0)) }));
    })); }
  // 합성 PointerEvent 로 ‘핀치 → 한 손가락 늦게 떨어짐 → 300ms 안 한 손가락 탭’을 시분기를 정확히 재현
  window.__guardSeq = async () => {
    const cv = a.renderer.domElement;
    const r = cv.getBoundingClientRect();
    const x = Math.round(r.left + r.width * 0.5), y = Math.round(r.top + r.height * 0.72);
    const osc = cv.setPointerCapture, orc = cv.releasePointerCapture;
    cv.setPointerCapture = () => {}; cv.releasePointerCapture = () => {};
    const ev = (type, id, px, py) => new PointerEvent(type, { pointerId: id, pointerType: 'touch', isPrimary: id === 1,
      clientX: px, clientY: py, bubbles: true, cancelable: true, buttons: 1, pressure: 0.5 });
    const out = {};
    const c0 = { ...a.cmdCursor };
    document.querySelectorAll('#toastHost .toast').forEach((el) => el.remove());
    cv.dispatchEvent(ev('pointerdown', 11, x, y));
    cv.dispatchEvent(ev('pointerdown', 12, x + 40, y));
    cv.dispatchEvent(ev('pointermove', 12, x + 64, y));
    out.midBlocked = a.multiTouchTapBlocked();
    out.midGuard = a.pinchGuardActive();
    cv.dispatchEvent(ev('pointerup', 11, x, y));      // 가만히 있던 손가락 먼저 떨어짐
    out.afterFirstBlocked = a.multiTouchTapBlocked();
    cv.dispatchEvent(ev('pointercancel', 12, x + 64, y));
    out.afterAllBlocked = a.multiTouchTapBlocked();
    out.afterAllPtr = a._ptr ? a._ptr.size : -1;
    out.gesture = !!a._pinchGesture;
    // 바로 한 손가락 탭(300ms 가드 안) — 무시돼야 한다
    cv.dispatchEvent(ev('pointerdown', 13, x, y));
    cv.dispatchEvent(ev('pointerup', 13, x, y));
    out.toastImmediate = window.__toast();
    out.cursorImmediate = JSON.stringify(a.cmdCursor) === JSON.stringify(c0);
    // 300ms 뒤 — 가드 해제 후 한 손가락 탭은 정상
    await new Promise((res) => setTimeout(res, 340));
    out.blockedAfter340 = a.multiTouchTapBlocked();
    cv.dispatchEvent(ev('pointerdown', 14, x, y));
    cv.dispatchEvent(ev('pointerup', 14, x, y));
    out.toastAfter = window.__toast();
    out.cursorAfter = JSON.stringify(a.cmdCursor) !== JSON.stringify(c0);
    cv.setPointerCapture = osc; cv.releasePointerCapture = orc;
    return out;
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
    print('\n⓪ 파일 — 버전 · 캐시 버스터 · esprima · APK/AAB · v156 표식')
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
    check('index.html ?v=156 2곳(css·main.js) · ?v=155 없음',
          idx.count('?v=156') == 2 and '?v=155' not in idx,
          f"v156={idx.count('?v=156')} v155={idx.count('?v=155')}")
    stale = [f for f in js_files if '?v=155' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=156' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=155 없음 · ?v=156 사용(6파일)', not stale and len(used) == 6,
          f'v156 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v156 · 웹 v156 · 앱 v1.0.67)',
          'id="appVer"' in idx and '>v156<' in idx and '웹 v156 · 앱 v1.0.67' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.67 / 69 / v156',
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
    check('downloads/easypipe.apk = easypipe-v1.0.67.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.67 링크 · 1.0.66 없음', 'easypipe-v1.0.67.apk' in dl and '1.0.66' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 69 / 1.0.67',
          'versionCode = 69' in gr and 'versionName = "1.0.67"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v156(1.0.67) 항목', '| **156** | **1.0.67**' in logtxt)
    check('docs/android-app.md 최신 1.0.67 / 69', 'versionCode `69` · versionName `1.0.67`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    mn = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    check('main.js v156 표식 — pinchPivotTarget·pinchPivotAnim·multiTouchTapBlocked·pinchGuardActive·MULTI_TAP_GUARD_MS·_lastMultiTouchAt',
          'pinchPivotTarget(' in mn and 'pinchPivotAnim' in mn and 'multiTouchTapBlocked()' in mn
          and 'pinchGuardActive()' in mn and 'MULTI_TAP_GUARD_MS' in mn and '_lastMultiTouchAt' in mn
          and 'this.pinchPivotTarget(m.x, m.y)' in mn)
    check('main.js v155 표식 유지 — xzBlocked·anchorX·margin 0.002·avoidOf / v156 핀치 보폭(capIn·capOut)',
          'xzBlocked' in mn and 'const anchorX = isPipeSrc ? src.pf.p.x' in mn
          and mn.count('const margin = 0.002;') == 2 and 'res.avoidOf' in mn
          and "src === 'pinch'" in mn and 'const capIn' in mn and 'const capOut' in mn)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 69 / 1.0.67',
          "versionCode='69'" in apk_badging and "versionName='1.0.67'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — ?v=156 · v156 표식(pinchPivotTarget·multiTouchTapBlocked) · ?v=155 없음',
              '?v=156' in m and 'pinchPivotTarget' in m and 'multiTouchTapBlocked' in m
              and 'v156' in i2 and '?v=155' not in m and '?v=155' not in i2)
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
        pg.goto(f'{base}/index.html?v=156', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); localStorage.removeItem('smilePiping3D.autosave'); localStorage.removeItem('smilePiping3D.magnet'); localStorage.setItem('smilePiping3D.fitAuto','off'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        vp = pg.viewport_size
        check('뷰포트 390×844 모바일', vp['width'] == 390 and vp['height'] == 844, str(vp))
        pg.evaluate(SETUP)
        ver = pg.evaluate("() => ({ app: document.querySelector('#appVer').textContent, title: document.querySelector('#appVer').title })")
        check('페이지 #appVer v156 (title 웹 v156 · 앱 v1.0.67)', ver['app'] == 'v156' and '웹 v156 · 앱 v1.0.67' in ver['title'], str(ver))

        cdp = c.new_cdp_session(pg)

        def touch(kind, pts):
            cdp.send('Input.dispatchTouchEvent', {
                'type': kind,
                'touchPoints': [{'x': round(x, 1), 'y': round(y, 1), 'id': i, 'radiusX': 8, 'radiusY': 8, 'force': 1} for i, (x, y) in enumerate(pts)],
            })

        # ══════════════════════════════════════════════════════════════════
        print('\n① 먼 배관(원점에서 -20m) — 탭 없이 두 손가락 핀치 시작 → 중심이 손가락 밑 밸브로 부드럽게 이동(카메라 고정)')
        sc0 = pg.evaluate("() => window.__sceneFar()")
        pg.wait_for_timeout(300)
        st0 = pg.evaluate("() => window.__st()")
        scr = pg.evaluate("() => ({ v: window.__valveScreen(), f: window.__floorScreen() })")
        check('씬 — 배관 3 · 장비 2 (밸브 x −21.1 · y 0.4 · z 13.7) · 카메라-중심 21.2m(허공 중심) · 밸브가 화면 안',
              sc0['pipes'] == 3 and sc0['eq'] == 2 and abs(st0['cam']['d'] - 21.21) < 0.05
              and st0['distValve'] > 15 and 0 < scr['v']['x'] < 390 and 0 < scr['v']['y'] < 844,
              f"d0={st0['cam']['d']} distValve={st0['distValve']} valveScreen={scr['v']}")
        # 두 손가락 중간 = 밸브 화면 위치
        mx, my = scr['v']['x'], scr['v']['y']
        half = 24
        touch('touchStart', [(mx - half, my)])
        pg.wait_for_timeout(20)
        touch('touchStart', [(mx - half, my), (mx + half, my)])
        pg.wait_for_timeout(40)
        stA = pg.evaluate("() => window.__st()")
        pv = stA['pivot']
        pvDist = (((pv['x'] - (-21.1)) ** 2 + (pv['y'] - 0.4) ** 2 + (pv['z'] - 13.7) ** 2) ** 0.5) if pv else 99
        check('둘째 손가락이 닿는 순간 — 두 손가락 중간(밸브)으로 중심 이동 시작 · 카메라 위치 불변(제자리) · ptr 2 · 탭 차단',
              bool(pv) and pvDist < 0.4 and pv['dist'] > 15 and stA['ptr'] == 2 and stA['gesture'] and stA['blocked']
              and max(abs(stA['cam']['p'][i] - st0['cam']['p'][i]) for i in range(3)) < 1e-6,
              f"pivot={pv} pvDist={round(pvDist, 3)} ptr={stA['ptr']} pos={[round(x,3) for x in stA['cam']['p']]}")
        for _ in range(12):
            stB = pg.evaluate("() => window.__st()")
            if not stB['anim']:
                break
            pg.wait_for_timeout(150)
        ang = pg.evaluate("([a, b]) => window.__angleBetween(a, b)", [st0['cam']['q'], stB['cam']['q']])
        check('150ms 보간이 끝나면 — controls.target 이 밸브 표면에(밸브 중심에서 0.3m 안) · 카메라 위치 불변 · 카메라-중심 21m 대 유지(0.55m 로 무너지지 않음)',
              stB['targetValve'] < 0.3 and stB['cam']['d'] > 15
              and max(abs(stB['cam']['p'][i] - st0['cam']['p'][i]) for i in range(3)) < 1e-6,
              f"targetValve={stB['targetValve']} d={stB['cam']['d']} target={[round(x,2) for x in stB['cam']['t']]}")
        check('중심만 옮겨 시선 회전은 손가락 중간이 화면 가운데에서 벗어난 만큼(20° 미만) — 화면이 툭 튀지 않음',
              0.3 < ang < 20 and not stB['anim'], f'angle={ang}° anim={stB["anim"]}')

        print('\n② 핀치 이어서 벌리기 — 먼 배관도 노즐을 찍은 것처럼 시원하게(거리 비례 보폭 · 3.5m 상한 없음)')
        nup0 = pg.evaluate("() => (window.__upLog || []).length")
        trace = []
        for i in range(18):
            half += 6
            touch('touchMove', [(mx - half, my), (mx + half, my)])
            pg.wait_for_timeout(18)
            if i in (0, 5, 11, 17):
                trace.append(pg.evaluate("() => window.__st()"))
        touch('touchEnd', [(mx + half, my)])
        pg.wait_for_timeout(30)
        touch('touchEnd', [])
        pg.wait_for_timeout(260)
        stC = pg.evaluate("() => window.__st()")
        up = None
        for _ in range(12):
            l = pg.evaluate("() => (window.__upLog || []).slice()")
            up = l[-1] if len(l) > nup0 else None
            if up and up['ptr'] == 0:
                break
            pg.wait_for_timeout(80)
        stC = pg.evaluate("() => window.__st()")
        seq = [round(t['distValve'], 2) for t in trace] + [stC['distValve']]
        check('핀치 18걸음(반폭 24→132px, 약 0.4초) — 카메라→밸브 19.1m → 3m 안으로 당겨짐(막힘·정체 없음)',
              seq[0] > seq[1] > seq[2] > seq[3] and seq[-1] < 3.0,
              f'distValve {seq} · distTarget {stC["cam"]["d"]}')
        check('확대 중·직후 — 오작동 바닥 탭 없음(`새 시작점으로` 토스트 0) · 커서 그대로 · 선택 없음 · 탭 차단 유지',
              '새 시작점으로' not in stC['toast'] and stC['cursor'] == st0['cursor'] and stC['sel'] is None,
              f"toast={stC['toast'][:60]!r} cursor={stC['cursor']}")
        check('손가락을 모두 떼는 순간 — 탭 차단(blocked) · 이동 보정 완화(guard) · 핀치 상태 해제(ptr 0 · gesture false)',
              bool(up) and up['blocked'] and up['guard'] and up['ptr'] == 0 and up['dt'] < 120 and (not stC['gesture']) and stC['ptr'] == 0
              and stC['guardMs'] == 300,
              f"up={up} gesture={stC['gesture']} guardMs={stC['guardMs']} ptr={stC['ptr']}")

        # ══════════════════════════════════════════════════════════════════
        print('\n③ 핀치 직후 한 손가락이 늦게 떨어짐 — `새 시작점으로 커서를 옮겼습니다` · 선택 해제 차단')
        pg.evaluate("() => window.__sceneFar()")
        pg.wait_for_timeout(300)
        pg.evaluate("() => { const a = window.__app; a.selection = { kind: 'pipe', id: a.state.pipes[0].id }; window.__setCursor(2.4, 0.4, -3.1); }")
        scr = pg.evaluate("() => ({ v: window.__valveScreen(), f: window.__floorScreen() })")
        fx, fy = scr['f']['x'], scr['f']['y']
        st3a = pg.evaluate("() => window.__st()")
        # 가운데 손가락은 가만히, 오른손가락만 벌린다 → 왼쪽(가만히 있던) 손가락을 먼저 떼는 실제 재현
        touch('touchStart', [(fx, fy)])
        pg.wait_for_timeout(20)
        touch('touchStart', [(fx, fy), (fx + 40, fy)])
        for i in range(1, 4):
            touch('touchMove', [(fx, fy), (fx + 40 + i * 4, fy)])
            pg.wait_for_timeout(20)
        touch('touchEnd', [(fx, fy)])
        pg.wait_for_timeout(50)
        touch('touchEnd', [])
        pg.wait_for_timeout(120)
        st3b = pg.evaluate("() => window.__st()")
        check('핀치에서 늦게 떨어진 손가락 — 바닥 탭 아님 · `새 시작점으로` 토스트 0 · 커서 그대로 · 선택 유지 · 탭 차단',
              '새 시작점으로' not in st3b['toast'] and st3b['cursor'] == st3a['cursor']
              and st3b['sel'] is not None and st3b['blocked'] and st3b['ptr'] == 0,
              f"toast={st3b['toast'][:60]!r} cursor={st3b['cursor']} sel={st3b['sel']} blocked={st3b['blocked']}")
        pg.wait_for_timeout(420)
        st3c = pg.evaluate("() => window.__st()")
        check('300ms 가드가 지나면 해제(blocked false)', (not st3c['blocked']) and (not st3c['gesture']) and st3c['lastMulti'] >= 500,
              f"blocked={st3c['blocked']} lastMulti={st3c['lastMulti']}ms")
        # 가드가 끝난 뒤 같은 자리 한 손가락 탭 → 정상적으로 바닥 탭(새 시작점)
        f2 = pg.evaluate("() => window.__floorScreen()")
        touch('touchStart', [(f2['x'], f2['y'])])
        pg.wait_for_timeout(30)
        touch('touchEnd', [])
        pg.wait_for_timeout(180)
        st3d = pg.evaluate("() => window.__st()")
        check('가드 뒤 한 손가락 탭은 정상 — `새 시작점으로 커서를 옮겼습니다` 토스트 · 선택 해제',
              '새 시작점으로 커서를 옮겼습니다' in st3d['toast'] and st3d['sel'] is None and st3d['cursor'] != st3a['cursor'],
              f"toast={st3d['toast'][:70]!r} cursor={st3d['cursor']}")

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 핀치 직후 300ms 안의 한 손가락 탭도 막힌다 — 짧은 핀치 뒤 곧바로 한 손가락 톡(합성 PointerEvent 시분기 재현)')
        pg.evaluate("() => window.__sceneFar()")
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__setCursor(2.4, 0.4, -3.1)")
        g = pg.evaluate("() => window.__guardSeq()")
        check('두 손가락 중(blocked·guard true) → 한 손가락 먼저 떨어짐(blocked 유지) → 모두 떨어짐(ptr 0 · gesture false · blocked 유지)',
              g['midBlocked'] and g['midGuard'] and g['afterFirstBlocked'] and g['afterAllBlocked']
              and g['afterAllPtr'] == 0 and (not g['gesture']),
              str({k: g[k] for k in ('midBlocked', 'midGuard', 'afterFirstBlocked', 'afterAllBlocked', 'afterAllPtr', 'gesture')}))
        check('핀치 끝 직후(300ms 안) 한 손가락 탭 — 무시 · 커서 그대로 · `새 시작점으로` 토스트 0',
              g['cursorImmediate'] and '새 시작점으로' not in g['toastImmediate'],
              f"toast={g['toastImmediate'][:60]!r}")
        check('340ms 뒤 — 차단 해제(blocked false) · 한 손가락 탭 정상(커서 이동 토스트)',
              (not g['blockedAfter340']) and g['cursorAfter'] and '새 시작점으로 커서를 옮겼습니다' in g['toastAfter'],
              f"blocked340={g['blockedAfter340']} toast={g['toastAfter'][:60]!r}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 두 손가락 이동(팬) — 핀치 가드 중 panGain 완화 · 탭 차단은 같다')
        pg.evaluate("() => window.__sceneFar()")
        pg.wait_for_timeout(300)
        scr = pg.evaluate("() => window.__valveScreen()")
        pg.wait_for_timeout(350)
        st5a = pg.evaluate("() => window.__st()")
        mx, my = scr['x'], scr['y']
        touch('touchStart', [(mx - 40, my)])
        touch('touchStart', [(mx - 40, my), (mx + 40, my)])
        guard_mid = pg.evaluate("() => window.__app.pinchGuardActive()")
        for i in range(1, 6):
            touch('touchMove', [(mx - 40 + i * 8, my), (mx + 40 + i * 8, my)])
            pg.wait_for_timeout(20)
        touch('touchEnd', [(mx + 80, my)])
        touch('touchEnd', [])
        pg.wait_for_timeout(250)
        st5b = pg.evaluate("() => window.__st()")
        moved = ((st5b['cam']['t'][0] - st5a['cam']['t'][0]) ** 2 + (st5b['cam']['t'][2] - st5a['cam']['t'][2]) ** 2) ** 0.5
        check('두 손가락 나란히 40px 이동 — 중심이 따라 이동(팬 동작) · 거리 유지 · 핀치 중 panGain 완화(guard true)',
              guard_mid and moved > 0.05 and abs(st5b['cam']['d'] - st5a['cam']['d']) < 3 and st5b['ptr'] == 0,
              f'guard={guard_mid} moved={moved:.3f}m d {st5a["cam"]["d"]}→{st5b["cam"]["d"]}')

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ 노즐을 톡 찍은 뒤 확대(영상 2) — 예시 도면 장비 노즐 탭 → 그대로 시원하게 확대')
        pg.evaluate("() => { const a = window.__app; try { a.closeModal(); } catch (e) {} a.loadExample(); a.setMode('3d', true); }")
        pg.wait_for_timeout(500)
        for _ in range(15):
            if not pg.evaluate("() => !!window.__app.camAnim"):
                break
            pg.wait_for_timeout(200)
        pg.wait_for_timeout(350)
        nz = pg.evaluate("() => window.__nozzle()")
        check('예시 도면에 노즐 있는 장비(펌프·탱크·열교환기) 존재 · 노즐 끝이 화면 안',
              bool(nz) and 0 < nz['screen']['x'] < 390 and 0 < nz['screen']['y'] < 844,
              str({k: v for k, v in (nz or {}).items() if k != 'tip'}))
        # 노즐 끝을 한 손가락으로 톡 (실제 터치)
        touch('touchStart', [(nz['screen']['x'], nz['screen']['y'])])
        pg.wait_for_timeout(30)
        touch('touchEnd', [])
        pg.wait_for_timeout(320)
        n1 = pg.evaluate("() => window.__nozSt()")
        check('노즐 탭 → 그 장비가 선택되고 `이어 그립니다` 안내 · 확대 중심이 노즐 끝 근처로',
              n1['sel'] == 'equipment:' + nz['id'] and '이어 그립니다' in n1['toast'] and n1['targetNoz'] < 0.8,
              f"sel={n1['sel']} toast={n1['toast'][:60]!r} targetNoz={n1['targetNoz']}")
        # 노즐 화면 자리에서 두 손가락 핀치
        ns = pg.evaluate("() => window.__screenOf(window.__nozTip)")
        nx, ny = ns['x'], ns['y']
        touch('touchStart', [(nx - 22, ny)])
        pg.wait_for_timeout(20)
        touch('touchStart', [(nx - 22, ny), (nx + 22, ny)])
        pg.wait_for_timeout(220)
        nh = 22
        for i in range(14):
            nh += 6
            touch('touchMove', [(nx - nh, ny), (nx + nh, ny)])
            pg.wait_for_timeout(18)
        touch('touchEnd', [(nx + nh, ny)])
        touch('touchEnd', [])
        pg.wait_for_timeout(250)
        n2 = pg.evaluate("() => window.__nozSt()")
        check('노즐 탭 뒤 핀치 확대 — 카메라→노즐 거리가 크게 줄어든다(정상 작동 · 정체 없음)',
              n2['distNoz'] < max(1.5, n1['distNoz'] * 0.35) and n2['targetNoz'] < 0.9,
              f"distNoz {n1['distNoz']} → {n2['distNoz']} · targetNoz {n1['targetNoz']} → {n2['targetNoz']}")
        check('노즐 탭·핀치 뒤에도 옛 토스트(새 시작점) 없음 · 오류 없음', '새 시작점으로' not in n2['toast'], f"toast={n2['toast'][:60]!r}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑦ 프리뷰 스크린샷 — preview-v156-pinch.png (먼 배관을 핀치만으로 밸브 앞까지) · preview-v156-pinch-mid.png')
        pg.evaluate("() => window.__sceneFar()")
        pg.wait_for_timeout(300)
        pg.evaluate("() => { const a = window.__app; try { a.closeModal(); } catch (e) {} document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove()); }")
        scr = pg.evaluate("() => window.__valveScreen()")
        mx, my = scr['x'], scr['y']
        half = 24
        touch('touchStart', [(mx - half, my)])
        touch('touchStart', [(mx - half, my), (mx + half, my)])
        pg.wait_for_timeout(260)
        shot(pg, 'preview-v156-pinch-mid.png', retries=3, min_lum=8)
        for i in range(10):
            half += 6
            touch('touchMove', [(mx - half, my), (mx + half, my)])
            pg.wait_for_timeout(18)
        touch('touchEnd', [(mx + half, my)])
        touch('touchEnd', [])
        pg.wait_for_timeout(300)
        pg.evaluate("() => { const a = window.__app; a.markDirty && a.markDirty(); }")
        shot(pg, 'preview-v156-pinch.png', retries=3, min_lum=8)
        st7 = pg.evaluate("() => window.__st()")
        p1 = os.path.join(ROOT, 'preview-v156-pinch.png')
        p2 = os.path.join(ROOT, 'preview-v156-pinch-mid.png')
        check('preview-v156-pinch.png · preview-v156-pinch-mid.png — 저장 · 빈 화면 아님 · 밸브 3m 안으로 당겨짐',
              os.path.exists(p1) and os.path.getsize(p1) > 12000 and shot_ok(p1, 8)
              and os.path.exists(p2) and os.path.getsize(p2) > 12000 and shot_ok(p2, 8)
              and st7['distValve'] < 5.0,
              f"{os.path.getsize(p1) // 1024 if os.path.exists(p1) else 0}KB / {os.path.getsize(p2) // 1024 if os.path.exists(p2) else 0}KB · distValve={st7['distValve']}")

        # 예시 도면 회귀
        pg.evaluate("() => { const a = window.__app; try { a.closeModal(); } catch (e) {} a.loadExample(); a.setMode('3d', true); }")
        pg.wait_for_timeout(600)
        ex = pg.evaluate("() => ({ eq: window.__app.state.equipment.length, pipes: window.__app.state.pipes.length })")
        check('예시 도면 불러오기 회귀 — 장비·배관 생성 · 오류 0', ex['eq'] >= 3 and ex['pipes'] >= 2, str(ex))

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
