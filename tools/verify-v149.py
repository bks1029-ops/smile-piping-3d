#!/usr/bin/env python3
"""이지배관 v149(v1.0.60 · versionCode 62) 검증 — 엘보 자동조준 제거 · 🎯 이쪽 보게 돌리기(엘보) · 직선 🔗 연결 1순위.

  ⓪ 파일: js 13파일 esprima · index `?v=149` 2곳(`?v=148` 0) · js `?v=149`(6파일) · #appVer v149 ·
       version.json 1.0.60/62/v149 · APK 크기·MD5·badging · AAB · download.html v1.0.60 ·
       build.gradle 62/1.0.60 · version-log v149 · docs/android-app.md · 코드 표식 · APK assets
  ① 엘보 자동조준 제거 — 90° 엘보를 고르면 예전 `🎯 자동 조준 — 상대 배관 끝 찍기`(data-act="aim") 버튼과
       힌트가 **사라졌고**, 3축 회전 아래 `🎯 이쪽 보게 돌리기`(data-act="pickaim") 버튼이 노출되며
       main.js 에 구버전 자동조준 진입점(aimPick·armAimElbow·tryAimAt·aimElbowAt·data-act="aim")이 0개
  ② 🎯 이쪽 보게 돌리기(90° 엘보) — 수직 50A 배관 위 90° 엘보 → 버튼 → #pickBar(엘보 출구 안내) →
       3D에서 대각선 에코라인 100A 위 티 분기(30cm 아래)를 톡 → 엘보 꺾임 90° 그대로(bend 없음) ·
       입구 배관 접합면 틈 0.000m · 입구 축(legA) 둘레 강체 회전(중심 제자리) ·
       출구 수평 투영이 찍은 티 분기 방향을 정확히 바라봄(내적 ≥ 0.999) · 배관 자동 생성 없음 ·
       토스트(각도·꺾임 90° 그대로·되돌리기) · Undo 1회 복원
  ②b 🔗 연결 직선 1순위 — 위 엘보에서 🔗 연결 → 탭한 티 분기까지 후보 1순위가 [A, B] 직선(점 2개 · 엘보 0개 ·
       straight) · 미리보기 점선 · 원래 cos 0.85~0.998(높이차 30cm 경사)인 완화 직선 조건 ·
       확정 → 새 배관 1개(50A) · 엘보 추가 0개 · 양끝 0.0mm · 토스트에 '엘보' 없음
  ②c 45° 엘보(elbow45) — 같은 버튼으로 방향을 맞추면 꺾임 45° 그대로 · 입구 접합면 0.000m ·
       출구 수평 투영 내적 ≥ 0.999
  ③ 기존 회귀 — tee(대각 에코라인 roll 90 · undo) · 외벽 25A 용접 소켓 공전([0,0,1] · 0.0826 · undo)
  ④ 프리뷰 스크린샷(preview-v149-elbow-aim.png) — 엘보 → 티 분기 직선 연결 장면
  ⑤ 콘솔·페이지 에러 0
  (별도: `python3 tools/verify-v148.py --browser-only` 회귀 0)

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v149.py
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

PORT = 8993
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.60'
CODE = 62
WEB = 'v149'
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
  window.__eq = () => window.__app.state.equipment.map((e) => ({
    id: e.id, type: e.type, name: e.name, x: e.x, y: e.y, z: e.z, w: e.w, h: e.h, d: e.d,
    bore: e.bore, mount: e.mount || null, normal: e.normal || null, wallR: e.wallR || null,
    roll: e.roll == null ? null : e.roll, bend: e.bend == null ? null : e.bend,
    inDir: e.inDir || null, outDir: e.outDir || null,
  }));
  window.__pipes = () => window.__app.state.pipes.map((p) => ({
    id: p.id, name: p.name, bore: p.bore, conn: p.conn,
    pts: p.points.map((q) => ({ x: q.x, y: q.y, z: q.z })),
  }));
  // v149 — 수직 50A 배관 위 90°(또는 45°) 엘보 + 30cm 아래 대각선 25° 에코라인 100A 위 티 분기(roll 90, 분기 축 b)
  //  · 엘보 입구(legA)는 세로 배관 꼭대기(0,1.4,0)에 붙어 있고, 출구는 처음에 +X 를 본다(티는 −b 방향 1.35m · 분기 축 b 는 엘보 쪽).
  //  · 티 분기 끝 B 는 엘보 중심보다 30cm 아래 → A→B 가 살짝 경사(cos ≈ 0.969)라 v148 엄격 직선(0.998)엔 안 걸린다.
  window.__sceneElbow = (opt) => {
    const o = opt || {};
    const a = window.__app, st = window.__store;
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute(); a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const th = 25 * Math.PI / 180;
    const w = { x: Math.cos(th), y: 0, z: Math.sin(th) };      // 에코라인 진행 방향
    const b = { x: -Math.sin(th), y: 0, z: Math.cos(th) };     // roll 90 티 분기 축 (티 → 엘보 쪽)
    const etype = o.elbow45 ? 'elbow45' : 'elbow';
    const face = st.elbowDims(etype, '50A').face;
    const M = st.teeDims('100A', '50A').M;
    const yE = 1.4 + face;
    const yT = yE - (o.drop == null ? 0.30 : o.drop);
    const E = { x: 0, y: yE, z: 0 };
    const Ctee = { x: E.x - b.x * 1.35, y: yT, z: E.z - b.z * 1.35 };   // 티 분기 축 b 가 엘보 쪽(+b)을 향한다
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
  // v148 회귀용 — 대각선 30° 에코라인 100A + TE-124 티(100A×50A) + 50A 엘보
  window.__sceneDiag = () => {
    const a = window.__app, st = window.__store;
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute(); a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const th30 = 30 * Math.PI / 180;
    const u = { x: Math.cos(th30), y: 0, z: Math.sin(th30) };
    const e2 = { x: -Math.sin(th30), y: 0, z: Math.cos(th30) };
    const C = { x: 0, y: 0.8, z: 0 };
    const d = (v, s) => ({ x: C.x + v.x * s, y: C.y + v.y * s, z: C.z + v.z * s });
    const p = st.makePipe({ name: '에코라인', bore: '100A', material: 'carbon', conn: 'none', points: [d(u, -1.4), d(u, 1.4)] });
    const tee = st.makeEquipment('tee', { name: 'TE-124 티 분기', x: C.x, y: C.y, z: C.z, bore: '100A', bore2: '50A',
      dir: [u.x, u.y, u.z], branch: 'up' });
    a.state.pipes.push(p); a.state.equipment.push(tee);
    const face = st.elbowDims('elbow', '50A').face;
    const T = d(e2, 0.55);
    const Ec = { x: T.x + e2.x * face, y: T.y, z: T.z + e2.z * face };
    const el = st.makeEquipment('elbow', { name: 'EL-101 엘보', x: Ec.x, y: Ec.y, z: Ec.z, bore: '50A',
      inDir: [-e2.x, 0, -e2.z], outDir: [0, 1, 0], color: '#2f6fed' });
    a.state.equipment.push(el);
    a.rebuild();
    window.__T = T; window.__u = u; window.__e2 = e2; window.__C = C; window.__teeId = tee.id; window.__elId = el.id;
    return { T, teeId: tee.id };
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
    check('index.html ?v=149 2곳(css·main.js) · ?v=148 없음',
          idx.count('?v=149') == 2 and '?v=148' not in idx,
          f"v149={idx.count('?v=149')} v148={idx.count('?v=148')}")
    stale = [f for f in js_files if '?v=148' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=149' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=148 없음 · ?v=149 사용(6파일)', not stale and len(used) == 6,
          f'v149 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v149 · 웹 v149 · 앱 v1.0.60)',
          'id="appVer"' in idx and '>v149<' in idx and '웹 v149 · 앱 v1.0.60' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.60 / 62 / v149',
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
    check('downloads/easypipe.apk = easypipe-v1.0.60.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.60 링크 · 1.0.59 없음', 'easypipe-v1.0.60.apk' in dl and '1.0.59' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 62 / 1.0.60',
          'versionCode = 62' in gr and 'versionName = "1.0.60"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v149(1.0.60) 항목', '| **149** | **1.0.60**' in logtxt)
    check('docs/android-app.md 최신 1.0.60 / 62', 'versionCode `62` · versionName `1.0.60`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    mn = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    check('main.js — 엘보 자동조준 제거 (data-act="aim" · aimPick · armAimElbow · tryAimAt · aimElbowAt · 🎯 자동 조준 0개)',
          'data-act="aim"' not in mn and 'aimPick' not in mn and 'armAimElbow' not in mn
          and 'tryAimAt' not in mn and 'aimElbowAt' not in mn and '🎯 자동 조준' not in mn
          and '자동 조준 — 상대 배관 끝 찍기' not in mn)
    check('main.js — 엘보 🎯 이쪽 보게 돌리기 표식 (aimEligible elbowLike · turnElbowTo · spec.inDir/outDir 회전 · bend 유지)',
          "const aimEligible = spec.type === 'tee' || isSideMounted(spec) || elbowLike;" in mn
          and 'turnElbowTo(spec, target, label)' in mn
          and 'else if (spec.type === \'elbow\' || spec.type === \'elbow45\') this.turnElbowTo(spec, target, label);' in mn
          and 'spec.inDir = [r3(u.x), r3(u.y), r3(u.z)];' in mn
          and 'const kept = this.reseatFitting(spec, anchor);' in mn
          and 'const synced = eb ? this.syncCursorToElbow(spec, eb) : false;' in mn
          and '꺾임 ${bend}° 그대로' in mn)
    check('main.js — 직선 🔗 연결 1순위 표식 (straight · cos ≥ 0.85 · hDot ≥ 0.99 · score +0.9)',
          'const straight = !!(info && info.straight);' in mn
          and 'if (straight) score += 0.9;' in mn
          and 'const loose = !strict && cF >= 0.85 && cT >= 0.85 && hOk;' in mn
          and 'else if (loose) pushRoute([], 0.55, { absorb: true, rawPts: [{ ...A }, { ...B }], anyBend: true, straight: true });' in mn
          and 'hDot(hAB, hF) >= 0.99' in mn and 'absorbed: absorb, jog45: !!(info && info.jog45), straight,' in mn)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 62 / 1.0.60',
          "versionCode='62'" in apk_badging and "versionName='1.0.60'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — ?v=149 · turnElbowTo · straight · 자동조준 0 · ?v=148 없음',
              '?v=149' in m and 'turnElbowTo(' in m and 'info.straight' in m
              and 'data-act="aim"' not in m and 'aimPick' not in m
              and 'v149' in i2 and '?v=148' not in m and '?v=148' not in i2)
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
        pg.goto(f'{base}/index.html?v=149', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); localStorage.removeItem('smilePiping3D.autosave'); localStorage.removeItem('smilePiping3D.magnet'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        vp = pg.viewport_size
        check('뷰포트 390×844 모바일', vp['width'] == 390 and vp['height'] == 844, str(vp))
        pg.evaluate(SETUP)
        pg.evaluate("async (n) => { window.__store = await import('./js/store.js?v=' + n); }", '149')

        # ══════════════════════════════════════════════════════════════════
        print('\n① 엘보 자동조준 제거 — 90° 엘보 속성창: 자동 조준 사라짐 · 이쪽 보게 돌리기 노출')
        sc = pg.evaluate("() => window.__sceneElbow()")
        pg.evaluate("() => window.__camAt(2.9, 2.8, 2.4, 0.18, 1.25, -0.45)")
        pg.wait_for_timeout(350)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__elId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(250)
        prop = pg.evaluate("""() => {
          const body = document.querySelector('#propBody');
          const txt = body ? body.innerText : '';
          const aim = body ? body.querySelector('[data-act="aim"]') : null;
          const pk = body ? body.querySelector('[data-act="pickaim"]') : null;
          return { hasAim: !!aim, hasTextAuto: txt.includes('자동 조준'), hasPick: !!pk,
            pickText: pk ? pk.textContent.trim() : '', pickTitle: pk ? pk.title : '',
            iRot: txt.indexOf('3축 회전'), iPick: pk ? txt.indexOf('이쪽 보게 돌리기') : -1,
            iAngle: txt.indexOf('각도 직접 입력'), selType: window.__app.getSelectedSpec() ? window.__app.getSelectedSpec().type : null,
            btnAfterRot3: !!(pk && body.querySelector('.prop-section') && txt.indexOf('3축 회전') >= 0 && txt.indexOf('이쪽 보게 돌리기') > txt.indexOf('3축 회전') && txt.indexOf('이쪽 보게 돌리기') < txt.indexOf('각도 직접 입력 (도)')) };
        }""")
        check('90° 엘보 속성창 — `🎯 자동 조준 — 상대 배관 끝 찍기`(data-act="aim") 없음 · 힌트 문구 없음',
              (not prop['hasAim']) and (not prop['hasTextAuto']) and prop['selType'] == 'elbow', str(prop)[:200])
        check('3축 회전 아래 `🎯 이쪽 보게 돌리기`(data-act="pickaim") 노출 · 엘보용 제목(입구 배관 축·꺾임 각도)',
              prop['hasPick'] and '🎯 이쪽 보게 돌리기' in prop['pickText'] and prop['btnAfterRot3']
              and ('입구 배관 축' in prop['pickTitle'] and '꺾임' in prop['pickTitle']),
              f"text={prop['pickText']} title={prop['pickTitle'][:70]}")

        # ══════════════════════════════════════════════════════════════════
        print('\n② 🎯 이쪽 보게 돌리기(90° 엘보) — 수직 50A 배관 위 엘보 → 대각선 티 분기(30cm 아래) 톡')
        um0 = pg.evaluate("() => window.__app.undoStack ? window.__app.undoStack.length : -1")
        pg.evaluate("() => document.querySelector('#propBody [data-act=\"pickaim\"]').click()")
        pg.wait_for_timeout(250)
        armed = pg.evaluate("""() => ({ aim: window.__app.pickAimId, elId: window.__elId,
          barHidden: document.querySelector('#pickBar').hidden, info: document.querySelector('#pickBarInfo').textContent,
          on: document.querySelector('#propBody [data-act="pickaim"]').classList.contains('on'),
          hint: (document.querySelector('#propBody .pick-aim-hint') || {}).textContent || '', toast: window.__toast() })""")
        check('버튼 클릭 → #pickBar 열림(엘보 출구 안내) · pickAimId = 엘보 · 버튼 켜짐 · 힌트 · 토스트',
              armed['aim'] == armed['elId'] and not armed['barHidden'] and '이쪽 보게 돌리기' in armed['info']
              and '엘보 출구' in armed['info'] and armed['on'] and '엘보의 출구' in armed['hint']
              and '이쪽 보게 돌리기' in armed['toast'] and '꺾임 각도 유지' in armed['toast'],
              str(armed))
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(350)
        t1 = pg.evaluate("""() => { const a = window.__app, st = window.__store, E = window.__E, B = window.__B;
          const el = a.state.equipment.find((e) => e.id === window.__elId);
          const faces = st.equipConnectFaces(el);
          const legA = faces.find((f) => f.nid === 'legA'), legB = faces.find((f) => f.nid === 'legB');
          const w = { x: B.x - E.x, y: B.y - E.y, z: B.z - E.z };
          const wh = { x: w.x, z: w.z }; const whl = Math.hypot(wh.x, wh.z);
          const bh = { x: legB.axis.x, z: legB.axis.z }; const bhl = Math.hypot(bh.x, bh.z);
          const dotH = (bh.x * wh.x + bh.z * wh.z) / (bhl * whl);
          return { type: el.type, bendRaw: el.bend == null ? null : el.bend, bend: st.elbowBendOf(el),
            inDir: el.inDir, outDir: el.outDir, yaw: el.yaw == null ? null : el.yaw, pitch: el.pitch == null ? null : el.pitch,
            roll: el.roll == null ? null : el.roll, x: el.x, y: el.y, z: el.z, E, face: window.__face,
            legA: { tip: legA.tip, axis: legA.axis }, legB: { tip: legB.tip, axis: legB.axis },
            gapIn: window.__d3(legA.tip, window.__topPipe), dotH,
            outY: Math.abs(legB.axis.y), outLen: Math.hypot(legB.axis.x, legB.axis.y, legB.axis.z),
            pipes: a.state.pipes.length, eq: a.state.equipment.length, undo: a.undoStack.length, um0: null,
            toast: window.__toast(), pickAimId: a.pickAimId, barHidden: document.querySelector('#pickBar').hidden,
            b: window.__b };
        }""")
        t1['um0'] = um0
        exp_out = (-sc['b']['x'], 0.0, -sc['b']['z'])
        check('엘보 꺾임 90° 그대로(bend 없음) · 입구 배관 접합면 틈 0.000m · 중심(E) 제자리',
              t1['bend'] == 90 and t1['bendRaw'] is None and t1['gapIn'] < 0.0005
              and abs(t1['x'] - sc['E']['x']) < 1e-4 and abs(t1['y'] - sc['E']['y']) < 1e-4 and abs(t1['z'] - sc['E']['z']) < 1e-4,
              f"bend={t1['bend']} raw={t1['bendRaw']} gapIn={t1['gapIn']:.5f} E=({t1['x']},{t1['y']},{t1['z']})")
        check('입구 축(legA) 유지 [0,-1,0] · 출구가 수평으로 -b(티 분기 방향)를 봄 · 내적 ≥ 0.999',
              abs(t1['legA']['axis']['x']) < 0.002 and abs(t1['legA']['axis']['y'] + 1) < 0.002 and abs(t1['legA']['axis']['z']) < 0.002
              and t1['outY'] < 0.002 and abs(t1['legB']['axis']['x'] - exp_out[0]) < 0.002 and abs(t1['legB']['axis']['z'] - exp_out[2]) < 0.002
              and t1['dotH'] >= 0.999 and abs(t1['dotH'] - 1) < 1e-3,
              f"legB={t1['legB']['axis']} dotH={t1['dotH']:.6f} exp=({exp_out[0]:.4f},{exp_out[2]:.4f})")
        check('출구 끝이 티 분기를 향함(수평 투영 내적 ≥ 0.999) · yaw/pitch/roll 비움 · 배관 자동 생성 0(배관 2개 그대로)',
              t1['yaw'] is None and t1['pitch'] is None and t1['roll'] is None
              and t1['pipes'] == 2 and t1['eq'] == 2
              and t1['dotH'] >= 0.999,
              f"pipes={t1['pipes']} eq={t1['eq']} yaw={t1['yaw']}")
        check('토스트(각도 · 꺾임 90° 그대로 · 되돌리기) + 모드 해제 · Undo 1회 쌓임',
              '바라보게' in t1['toast'] and '°' in t1['toast'] and '꺾임 90° 그대로' in t1['toast']
              and '되돌리기' in t1['toast'] and t1['pickAimId'] is None and t1['barHidden']
              and t1['undo'] == um0 + 1,
              f"toast={t1['toast'][:80]} undo={t1['undo']}/{um0}")
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        u1 = pg.evaluate("""() => { const a = window.__app, st = window.__store;
          const el = a.state.equipment.find((e) => e.id === window.__elId);
          const lf = st.equipConnectFaces(el); const legB = lf.find((f) => f.nid === 'legB');
          return { outDir: el.outDir, bend: st.elbowBendOf(el), legB: legB.axis, gapIn: window.__d3(lf.find((f) => f.nid === 'legA').tip, window.__topPipe),
            x: el.x, y: el.y, z: el.z }; }""")
        check('되돌리기 1회 → 엘보 출구 [1,0,0] 원래 자세 복원 · 꺾임 90° · 입구 틈 0.000m',
              u1['outDir'] == [1, 0, 0] and abs(u1['legB']['x'] - 1) < 0.002 and abs(u1['legB']['y']) < 0.002 and abs(u1['legB']['z']) < 0.002
              and u1['bend'] == 90 and u1['gapIn'] < 0.0005,
              str(u1)[:200])
        # 다시 조준 (연결 검증용)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__elId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => document.querySelector('#propBody [data-act=\"pickaim\"]').click()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(350)
        re1 = pg.evaluate("""() => { const a = window.__app, st = window.__store;
          const el = a.state.equipment.find((e) => e.id === window.__elId);
          const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
          return { outDir: el.outDir, legBB: legB, gapIn: window.__d3(st.equipConnectFaces(el).find((f) => f.nid === 'legA').tip, window.__topPipe) }; }""")
        check('다시 조준 → 같은 자세([-sin25,0,cos25] 반대 = (-b)) · 입구 접합면 0.000m',
              abs(re1['legBB']['axis']['x'] - exp_out[0]) < 0.002 and abs(re1['legBB']['axis']['z'] - exp_out[2]) < 0.002
              and re1['gapIn'] < 0.0005, str(re1['legBB']['axis'])[:120])

        # ══════════════════════════════════════════════════════════════════
        print('\n②b 🔗 연결 직선 1순위 — 조준한 엘보 출구 → 티 분기: [A, B] 0엘보 직관 후보가 1순위')
        pg.evaluate("() => window.__camAt(2.9, 2.8, 2.4, 0.18, 1.25, -0.45)")
        pg.wait_for_timeout(300)
        pg.evaluate("""() => { const a = window.__app; const el = a.state.equipment.find((e) => e.id === window.__elId);
          a.select('equipment', el.id); a.portContinue('legB'); a.setLinkMode(true); }""")
        pg.wait_for_timeout(300)
        cur0 = pg.evaluate("() => ({ cur: { ...window.__app.cmdCursor }, link: window.__app.linkMode })")
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(350)
        lr = pg.evaluate("""() => { const a = window.__app, st = window.__store; const lr = a.linkRoute;
          if (!lr) return { err: 'no linkRoute', toast: window.__toast() };
          const el = a.state.equipment.find((e) => e.id === window.__elId);
          const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
          const cands = lr.cands.map((c) => ({ n: c.points.length, el: (c.elbows || []).length, len: c.len, score: +(c.score || 0).toFixed(3),
            al: c.al == null ? null : +(c.al).toFixed(4), straight: !!c.straight, col: c.colCount || 0, legBad: c.legBad || 0,
            p0: c.points[0], p1: c.points[c.points.length - 1] }));
          const r = lr.cands[lr.index];
          const dAB = { x: window.__B.x - legB.tip.x, y: window.__B.y - legB.tip.y, z: window.__B.z - legB.tip.z };
          const dl = Math.hypot(dAB.x, dAB.y, dAB.z);
          const uAB = { x: dAB.x / dl, y: dAB.y / dl, z: dAB.z / dl };
          const dotF = uAB.x * lr.fromDir.x + uAB.y * lr.fromDir.y + uAB.z * lr.fromDir.z;
          const dotT = uAB.x * lr.toDir.x + uAB.y * lr.toDir.y + uAB.z * lr.toDir.z;
          return { cands, idx: lr.index, n: r.points.length, elbows: (r.elbows || []).length, len: r.len, straight: !!r.straight,
            pts: r.points, A: legB.tip, B: window.__B, from: lr.from, fromDir: lr.fromDir, toDir: lr.toDir, dAB: dl, dotF, dotT,
            barHidden: document.querySelector('#linkBar').hidden, info: document.querySelector('#linkBarInfo').textContent,
            preview: !!a.linkPreviewObj, bore: lr.bore, col: r.colCount || 0 };
        }""")
        ok_lr = 'err' not in lr
        check('🔗 연결 미리보기 — 1순위 후보가 [A, B] 직선(점 2개 · 엘보 0개 · straight) · 미리보기 점선 · linkBar',
              ok_lr and lr['idx'] == 0 and lr['n'] == 2 and lr['elbows'] == 0 and lr['straight']
              and abs(lr['len'] - lr['dAB']) < 0.002 and lr['col'] == 0
              and abs(lr['pts'][0]['x'] - lr['A']['x']) < 0.001 and abs(lr['pts'][1]['y'] - lr['B']['y']) < 0.001
              and lr['preview'] and not lr['barHidden'] and '50A' in lr['info'],
              str({k: lr.get(k) for k in ['idx', 'n', 'elbows', 'len', 'dAB', 'col', 'info', 'err']})[:260] if ok_lr else str(lr)[:200])
        if ok_lr:
            check('완화 직선 조건 — A→B 가 출발·도착 방향과 cos 0.85~0.998(높이차 0.30m 경사) · 꺾이는 2엘보 후보도 있으나 1순위 아님',
                  0.85 <= lr['dotF'] < 0.998 and 0.85 <= lr['dotT'] < 0.998
                  and any(c['el'] >= 2 for c in lr['cands'][1:])
                  and lr['cands'][0]['straight'] and lr['cands'][0]['el'] == 0,
                  f"dotF={lr['dotF']:.4f} dotT={lr['dotT']:.4f} cands={[(c['el'], c['straight'], c['len']) for c in lr['cands']]}")
            check('linkBar 문구 — 엘보 없음(직선) · `엘보 N개` 없음',
                  '엘보' not in lr['info'], lr['info'])
            pipes0 = pg.evaluate("() => window.__app.state.pipes.length")
            eq0 = pg.evaluate("() => window.__app.state.equipment.length")
            pg.evaluate("() => window.__app.commitLinkRoute()")
            pg.wait_for_timeout(400)
            cj = pg.evaluate("""() => { const a = window.__app, st = window.__store;
              const el = a.state.equipment.find((e) => e.id === window.__elId);
              const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
              const tee = a.state.equipment.find((e) => e.id === window.__teeId);
              const br = st.teePorts(tee).find((p) => p.nid === 'branch');
              const np = a.state.pipes.filter((p) => p.name !== '50A 세로관' && p.name !== '에코라인');
              const pipe = np[np.length - 1];
              return { newPipes: np.length, pipes: a.state.pipes.length, eq: a.state.equipment.length,
                npName: pipe ? pipe.name : null, bore: pipe ? pipe.bore : null, npts: pipe ? pipe.points.length : 0,
                pts: pipe ? pipe.points.map((q) => ({ x: q.x, y: q.y, z: q.z })) : [],
                gA: pipe ? window.__d3(pipe.points[0], legB.tip) : 9,
                gB: pipe ? window.__d3(pipe.points[pipe.points.length - 1], br.tip) : 9,
                len: pipe ? st.pipeLength(pipe.points) : 0, legBtip: legB.tip, brTip: br.tip,
                toast: window.__toast(), link: a.linkRoute, barHidden: document.querySelector('#linkBar').hidden,
                newEl: a.state.equipment.length }; }""")
            check('확정 → 새 배관 1개(50A 직관 점 2개) · 엘보 추가 0개 · 시작=엘보 출구 0.0mm · 끝=티 분기 0.0mm',
                  cj['newPipes'] == 1 and cj['pipes'] == pipes0 + 1 and cj['eq'] == eq0 and cj['newEl'] == eq0
                  and cj['bore'] == '50A' and cj['npts'] == 2 and cj['gA'] < 0.001 and cj['gB'] < 0.001
                  and abs(cj['len'] - lr['dAB']) < 0.002,
                  f"newPipes={cj['newPipes']} eq={cj['eq']}/{eq0} npts={cj['npts']} gA={cj['gA']:.5f} gB={cj['gB']:.5f} len={cj['len']:.4f}")
            check('토스트 `연결했습니다`(엘보 언급 없음) · linkRoute 해제 · linkBar 닫힘',
                  '연결했습니다' in cj['toast'] and '엘보' not in cj['toast'] and cj['link'] is None and cj['barHidden'],
                  f"toast={cj['toast'][:80]}")

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 프리뷰 스크린샷 — 엘보 → 티 분기 직선 연결(preview-v149-elbow-aim.png)')
        pg.evaluate("""() => { const a = window.__app;
          try { a.closeModal(); } catch (e) {}
          a.clearSelection(); a.setMode('3d', true);
          const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
          hide(['#topbar', '#cmdForm', '#dirPad', '#props', '#toastHost', '#viewHud', '#drawer', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#pickBar', '#linkBar']);
          if (a.axisGuideGroup) a.axisGuideGroup.visible = false;
          document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove());
          window.__camAt(4.05, 3.65, 1.25, 0.27, 1.32, -0.57); }""")
        pg.wait_for_timeout(500)
        pg.evaluate(FRAME)
        shot(pg, 'preview-v149-elbow-aim.png', retries=3, min_lum=8)
        ss = pg.evaluate("""() => { const a = window.__app, st = window.__store;
          const el = a.state.equipment.find((e) => e.id === window.__elId);
          const tee = a.state.equipment.find((e) => e.id === window.__teeId);
          const np = a.state.pipes.filter((p) => p.name !== '50A 세로관' && p.name !== '에코라인');
          const legB = st.equipConnectFaces(el).find((f) => f.nid === 'legB');
          const br = st.teePorts(tee).find((p) => p.nid === 'branch');
          return { cam: a.camera.position.toArray().map((v) => +v.toFixed(2)), tgt: a.controls.target.toArray().map((v) => +v.toFixed(2)), els: a.state.equipment.filter((e) => e.type === 'elbow').length, np: np.length,
            gapA: np.length ? window.__d3(np[0].points[0], legB.tip) : 9, gapB: np.length ? window.__d3(np[np.length - 1].points[np[np.length - 1].points.length - 1], br.tip) : 9,
            err: (window.__errors || []).length }; }""")
        pth = os.path.join(ROOT, 'preview-v149-elbow-aim.png')
        check('preview-v149-elbow-aim — 엘보 1개(추가 0) · 직선 배관 1개 · 양끝 0.0mm · 파일 저장(빈 화면 아님)',
              ss['els'] == 1 and ss['np'] == 1 and ss['gapA'] < 0.001 and ss['gapB'] < 0.001
              and os.path.exists(pth) and os.path.getsize(pth) > 12000 and shot_ok(pth, 6),
              f"{ss} · {os.path.getsize(pth) // 1024 if os.path.exists(pth) else 0}KB")

        # ══════════════════════════════════════════════════════════════════
        print('\n②c 45° 엘보(elbow45) — 같은 버튼으로 조준 · 꺾임 45° 그대로 · 입구 접합면 0.000m')
        pg.evaluate("""() => { const a = window.__app;
          const show = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = ''; });
          show(['#props']);
          window.__sceneElbow({ elbow45: true }); window.__camAt(2.9, 2.8, 2.4, 0.18, 1.25, -0.45);
          a.select('equipment', window.__elId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }""")
        pg.wait_for_timeout(350)
        e45 = pg.evaluate("""() => { const a = window.__app;
          const body = document.querySelector('#propBody');
          const pk = body ? body.querySelector('[data-act="pickaim"]') : null;
          return { hasPick: !!pk, hasAim: !!(body && body.querySelector('[data-act="aim"]')), type: a.getSelectedSpec() ? a.getSelectedSpec().type : null }; }""")
        check('45° 엘보 속성창에도 `🎯 이쪽 보게 돌리기` 노출 · 자동 조준 없음',
              e45['hasPick'] and not e45['hasAim'] and e45['type'] == 'elbow45', str(e45))
        pg.evaluate("() => document.querySelector('#propBody [data-act=\"pickaim\"]').click()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(350)
        a45 = pg.evaluate("""() => { const a = window.__app, st = window.__store, E = window.__E, B = window.__B;
          const el = a.state.equipment.find((e) => e.id === window.__elId);
          const faces = st.equipConnectFaces(el);
          const legA = faces.find((f) => f.nid === 'legA'), legB = faces.find((f) => f.nid === 'legB');
          const w = { x: B.x - E.x, z: B.z - E.z }; const whl = Math.hypot(w.x, w.z);
          const bh = { x: legB.axis.x, z: legB.axis.z }; const bhl = Math.hypot(bh.x, bh.z);
          return { bend: st.elbowBendOf(el), bendRaw: el.bend == null ? null : el.bend,
            inDir: el.inDir, outDir: el.outDir, gapIn: window.__d3(legA.tip, window.__topPipe),
            dotH: (bh.x * w.x + bh.z * w.z) / (bhl * whl), legB: legB.axis, toast: window.__toast(),
            pipes: a.state.pipes.length, eq: a.state.equipment.length }; }""")
        check('45° 엘보 조준 — 꺾임 45° 그대로 · 입구 접합면 0.000m · 출구 수평 투영 내적 ≥ 0.999 · 자동 배관 0',
              a45['bend'] == 45 and a45['bendRaw'] is None and a45['gapIn'] < 0.0005 and a45['dotH'] >= 0.999
              and a45['pipes'] == 2 and a45['eq'] == 2 and '바라보게' in a45['toast'],
              f"bend={a45['bend']} gapIn={a45['gapIn']:.5f} dotH={a45['dotH']:.6f} legB={a45['legB']}")

        # ══════════════════════════════════════════════════════════════════
        print('\n③ 기존 회귀 — tee(대각 에코라인 roll 90) · 외벽 25A 용접 소켓 공전')
        pg.evaluate("() => { window.__sceneDiag(); window.__camAt(1.6, 2.4, 2.4, 0.1, 0.9, 0.1); }")
        pg.wait_for_timeout(400)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__teeId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(250)
        tee0 = pg.evaluate("() => { const b = document.querySelector('#propBody [data-act=\"pickaim\"]'); return { ok: !!b, text: b ? b.textContent.trim() : '', title: b ? b.title : '' }; }")
        check('티 속성창 `🎯 이쪽 보게 돌리기` 유지(제목: 본관 축 둘레)',
              tee0['ok'] and '🎯 이쪽 보게 돌리기' in tee0['text'] and '본관 축' in tee0['title'], str(tee0)[:160])
        umt = pg.evaluate("() => window.__app.undoStack.length")
        pg.evaluate("() => document.querySelector('#propBody [data-act=\"pickaim\"]').click()")
        pg.wait_for_timeout(220)
        pg.evaluate("() => window.__tapAt(window.__T)")
        pg.wait_for_timeout(350)
        tt = pg.evaluate("""() => { const a = window.__app, st = window.__store, T = window.__T, C = window.__C;
          const tee = a.state.equipment.find((e) => e.type === 'tee');
          const br = st.teePorts(tee).find((p) => p.nid === 'branch');
          const w = { x: T.x - C.x, y: T.y - C.y, z: T.z - C.z }; const wl = Math.hypot(w.x, w.y, w.z);
          return { roll: tee.roll == null ? null : tee.roll, axis: br.axis,
            dot: (br.axis.x * w.x + br.axis.y * w.y + br.axis.z * w.z) / wl, toast: window.__toast(),
            undo: a.undoStack.length, e2: window.__e2 }; }""")
        check('티 이쪽 보게 돌리기 회귀 — 분기 → 엘보 내적 ≥ 0.999 · roll 90 · e2 방향 · undo +1',
              tt['dot'] >= 0.999 and tt['roll'] == 90 and abs(tt['axis']['x'] - tt['e2']['x']) < 0.002
              and abs(tt['axis']['y']) < 0.002 and abs(tt['axis']['z'] - tt['e2']['z']) < 0.002
              and tt['undo'] == umt + 1 and '바라보게' in tt['toast'],
              f"dot={tt['dot']:.6f} roll={tt['roll']} axis={tt['axis']}")
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(220)
        tu = pg.evaluate("() => { const tee = window.__app.state.equipment.find((e) => e.type === 'tee'); return { roll: tee.roll == null ? null : tee.roll }; }")
        check('티 되돌리기 1회 → roll 제거', tu['roll'] is None, str(tu))

        pg.evaluate("""() => { const a = window.__app, st = window.__store;
          try { a.closeModal(); } catch (e) {}
          a.cancelLinkRoute(); a.clearSelection(); a.setMode('3d', true);
          a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
          const p = st.makePipe({ name: '150A 헤더', bore: '150A', points: [{ x: -1.2, y: 0.8, z: 0 }, { x: 1.2, y: 0.8, z: 0 }] });
          a.state.pipes.push(p);
          const sk = st.makeEquipment('socket', { name: 'SK-101 용접 소켓', x: 0, y: 0.8826, z: 0, bore: '25A', normal: [0, 1, 0], mount: 'side', wallR: 0.0826 });
          a.state.equipment.push(sk);
          const tp = st.makePipe({ name: '앞쪽 대상', bore: '50A', color: '#2f6fed', points: [{ x: 0, y: 0.8, z: 0.6 }, { x: 0.5, y: 0.8, z: 0.6 }] });
          a.state.pipes.push(tp); a.rebuild();
          window.__skId = sk.id; window.__skTarget = { x: 0, y: 0.8, z: 0.6 };
          a.select('equipment', sk.id); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }""")
        pg.evaluate("() => window.__camAt(1.9, 1.9, 2.0, 0.0, 0.86, 0.1)")
        pg.wait_for_timeout(350)
        has_sk = pg.evaluate("() => !!document.querySelector('#propBody [data-act=\"pickaim\"]')")
        pg.evaluate("() => document.querySelector('#propBody [data-act=\"pickaim\"]').click()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__skTarget)")
        pg.wait_for_timeout(350)
        sk1 = pg.evaluate("""() => { const a = window.__app; const sk = a.state.equipment[0];
          return { normal: sk.normal, x: sk.x, y: sk.y, z: sk.z, wallR: sk.wallR, toast: window.__toast(), undo: a.undoStack.length }; }""")
        check('외벽 소켓 이쪽 보게 돌리기 회귀 — normal [0,0,1] 공전 · 외벽 밀착(z=0.0826) · y=0.8 유지',
              has_sk and sk1['normal'] == [0, 0, 1] and abs(sk1['y'] - 0.8) < 0.002 and abs(sk1['x']) < 0.002
              and abs(sk1['z'] - 0.0826) < 0.001 and abs(sk1['wallR'] - 0.0826) < 0.001
              and '공전' in sk1['toast'] and '바라보게' in sk1['toast'], str(sk1)[:200])
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        sk2 = pg.evaluate("() => { const sk = window.__app.state.equipment[0]; return { normal: sk.normal, y: sk.y, z: sk.z }; }")
        check('외벽 소켓 되돌리기 1회 → normal [0,1,0] · (0, 0.8826, 0) 복원',
              sk2['normal'] == [0, 1, 0] and abs(sk2['y'] - 0.8826) < 0.001 and abs(sk2['z']) < 0.002, str(sk2))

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
