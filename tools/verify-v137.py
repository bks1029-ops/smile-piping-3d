#!/usr/bin/env python3
"""이지배관 v137(v1.0.48 · versionCode 50) 검증.

  ⓪ 파일: js 13파일 esprima · index `?v=137` 2곳(`?v=136` 0) · js 6파일 `?v=137` · #appVer v137 ·
       version.json 1.0.48/50/v137 · APK 크기·MD5 · AAB 크기 · download.html v1.0.48 · gradle 50/1.0.48 ·
       version-log v137 · docs/android-app.md · 새 코드 표식(isMajorEquipSpec · alreadyAlignedTarget · sheetBounds · collapsedPipeDim)
  ① 실사용 예시 도면 경로 — 3D 예시 도면 버튼 & **2D 모드에서 예시 도면 불러오기** 모두 같은 도면(1,000 X · 500 Z 직각, 1,500 합계 아님) ·
       2D·P&ID 10보기 UI 전환 모두 DIM `1,000`·`500` 분리 + 화면 안(usable) 위치
  ② 치수선 모양 — 접힘 치수(collapsedPipeDim)가 치수선 막대(화살촉 2·틱 2·지시선)로 표시 · 일반 치수 오프셋 0.15(예전 0.27) ·
       P&ID 정면 1,000 치수 틱이 그려진 선 끝(-2.768·-1.539)과 일치 · P&ID top/side 도 일치 · 2D 평면 치수 그대로
  ③ 2D 맞춤 safe rect — 1536×743(왼쪽 도구 패널 열림)·1280·1024·900 × 2D/P&ID 10보기: 도면(글자 포함) 경계가
       서랍·속성·인쇄 패널·#twoBar·#twoPad 와 겹침 0 · 인쇄 패널·속성 패널 열고 맞춤도 겹침 0 · 모바일 390×844
  ④ 2D 측면 펌프 원 호 — MASK 판이 기호 외곽 원 안쪽(1.05r)만 덮어 펌프 외곽 원(R=0.216) 호와 교차 0 · 스크린샷
  ⑤ 🧲 맞춤 — 이미 0.0mm로 맞은 밸브: "이미 접합면에 맞아 있습니다 (0.0mm)" · 대상 없음: "60mm 안에 …" · 5mm 어긋:
       "맞췄어요 · 0.0mm" · 스크린샷(preview-v137-align-toast.png)
  ⑥ 👁️ 이 배관만 보기(isolate) — 큰 장비(펌프·탱크·열교환기…)는 보이고 터치됨 · 다른 배관·소형 부속은 숨김 ·
       배너 `(장비 포함)` · 전체 보기 복귀 · 스크린샷(preview-v137-isolate-equip.png)
  ⑦ 콘솔·페이지 에러 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v137.py
"""
import functools
import hashlib
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8981
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.48'
CODE = 50
WEB = 'v137'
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
  const S = await import('./js/store.js?v=137');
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
    a.undoStack = [];
    a.magnetSnap = true;
    a.rebuild();
  };
  a.__state = () => {
    return {
      eq: a.state.equipment.map((e) => ({ id: e.id, type: e.type, name: e.name, x: e.x, y: e.y, z: e.z })),
      pipes: a.state.pipes.map((p) => ({ id: p.id, name: p.name, pts: p.points.map((q) => ({ x: q.x, y: q.y, z: q.z })) })),
      toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
      mode: a.mode,
    };
  };
  a.__select = (id) => { a.select('equipment', id); a.propsGuardUntil = 0; a.propsGhostUntil = 0; return true; };
  a.__selectPipe = (id) => { a.select('pipe', id); a.propsGuardUntil = 0; a.propsGhostUntil = 0; return true; };
  a.__look = (cx, cy, cz, tx, ty, tz) => {
    a.camAnim = null;
    a.camera.position.set(cx, cy, cz);
    a.controls.target.set(tx, ty, tz);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    if (a.renderer && a.scene) a.renderer.render(a.scene, a.camera);
  };
  // 수직 50A 배관 기둥 — v136 장면 그대로(게이트밸브·스윙체크밸브)
  a.__sceneStack = (vx, cx) => {
    a.__clear();
    const z = 2.0, X = 1.0;
    const p1 = S.makePipe({ name: 'PL-LOW', bore: '50A', material: 'carbon', color: '#8b5cf6',
      points: [{ x: X, y: 0.0, z }, { x: X, y: 0.5, z }] });
    a.state.pipes.push(p1);
    const v = S.makeEquipment('valve', { name: 'GV-101 게이트밸브', x: X + vx, y: 0.57, z, bore: '50A', dir: [0, 1, 0] });
    a.state.equipment.push(v);
    const p2 = S.makePipe({ name: 'PL-MID', bore: '50A', material: 'carbon', color: '#8b5cf6',
      points: [{ x: X, y: 0.64, z }, { x: X, y: 0.89, z }] });
    a.state.pipes.push(p2);
    const c = S.makeEquipment('check', { name: 'CV-101 스윙체크밸브', x: X + cx, y: 0.959, z, bore: '50A', dir: [0, 1, 0] });
    a.state.equipment.push(c);
    const p3 = S.makePipe({ name: 'PL-TOP', bore: '50A', material: 'carbon', color: '#8b5cf6',
      points: [{ x: X, y: 1.028, z }, { x: X, y: 1.4, z }] });
    a.state.pipes.push(p3);
    a.rebuild();
    return { valve: v.id, check: c.id, p1: p1.id, p2: p2.id, p3: p3.id };
  };
  // 👁️ 이 배관만 보기(isolate) 장면 — 펌프에 물린 한 가닥 + 멀리 떨어진 다른 배관·밸브 + 큰 장비(탱크·열교환기)
  a.__sceneIsolate = () => {
    a.__clear();
    const pump = S.makeEquipment('pump', { name: 'PUMP-101', x: 0, y: 0, z: 0, bore: '50A' });
    const tank = S.makeEquipment('tank', { name: 'TK-101', x: 6.0, y: 0, z: 1.0, bore: '50A' });
    const hx = S.makeEquipment('hx', { name: 'HX-101', x: 0.0, y: 0, z: 4.5, bore: '50A', hxType: 'shell' });
    const valve1 = S.makeEquipment('valve', { name: 'GV-101', x: -1.2, y: 0.5, z: 0, bore: '50A', dir: [1, 0, 0] });
    const valve2 = S.makeEquipment('valve', { name: 'GV-202', x: 3.0, y: 0.5, z: 3.0, bore: '50A', dir: [1, 0, 0] });
    const pA = S.makePipe({ name: 'PL-A 메인', bore: '50A', material: 'carbon', color: '#8b5cf6',
      points: [{ x: -0.6, y: 0.5, z: 0 }, { x: -2.5, y: 0.5, z: 0 }] });
    const pB = S.makePipe({ name: 'PL-B 다른라인', bore: '50A', material: 'carbon', color: '#3b82f6',
      points: [{ x: 2.5, y: 0.5, z: 3.0 }, { x: 4.5, y: 0.5, z: 3.0 }] });
    a.state.equipment.push(pump, tank, hx, valve1, valve2);
    a.state.pipes.push(pA, pB);
    a.rebuild();
    return { pump: pump.id, tank: tank.id, hx: hx.id, valve1: valve1.id, valve2: valve2.id, pA: pA.id, pB: pB.id };
  };
  // 지금 화면에 보이는(visible) 3D 오브젝트 — root.children 의 visible 기준
  a.__vis = () => {
    const out = { eq: [], pipes: [], hiddenEq: [], hiddenPipes: [] };
    a.root.children.forEach((ch) => {
      const pk = ch.userData && ch.userData.pick; if (!pk) return;
      if (pk.kind === 'equipment') (ch.visible ? out.eq : out.hiddenEq).push(pk.id);
      else (ch.visible ? out.pipes : out.hiddenPipes).push(pk.id);
    });
    return out;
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
            page.wait_for_timeout(400 if i else 260)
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
    check('index.html ?v=137 2곳(css·main.js) · ?v=136 없음',
          idx.count('?v=137') == 2 and '?v=136' not in idx,
          f"v137={idx.count('?v=137')} v136={idx.count('?v=136')}")
    stale = [f for f in js_files if '?v=136' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=137' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=136 없음 · ?v=137 사용(6파일)', not stale and len(used) == 6,
          f'v137 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v137 · 앱 v1.0.48)',
          'id="appVer"' in idx and '>v137<' in idx and '웹 v137 · 앱 v1.0.48' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.48 / 50 / v137',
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
    check('downloads/easypipe.apk = easypipe-v1.0.48.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk'))
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.48 링크 · 1.0.47 없음', 'easypipe-v1.0.48.apk' in dl and '1.0.47' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 50 / 1.0.48',
          'versionCode = 50' in gr and 'versionName = "1.0.48"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v137(1.0.48) 항목', '| **137** | **1.0.48**' in logtxt)
    check('docs/android-app.md 최신 1.0.48 / 50', 'versionCode `50` · versionName `1.0.48`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    main = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    dxf = open(os.path.join(ROOT, 'js/dxf.js'), encoding='utf-8').read()
    twod = open(os.path.join(ROOT, 'js/twod.js'), encoding='utf-8').read()
    check('main.js — isMajorEquipSpec · alreadyAlignedTarget · snapSelectedToNearest · loadExample 3D 경로',
          all(k in main for k in ['isMajorEquipSpec(e)', 'alreadyAlignedTarget(items)', 'snapSelectedToNearest()',
                                  'const prevMode = this.mode;']))
    check('main.js — isolate 큰 장비 유지(applyFocusView·focusSpecVisible) · 배너 (장비 포함)',
          all(k in main for k in ["f.mode === 'isolate' && this.isMajorEquipSpec(e)", "f.mode === 'isolate' && this.isMajorEquipSpec(e)", "(장비 포함)"]))
    check('dxf.js — collapsedPipeDim 치수선 막대(dimArrow) · 엘보 중심 치수 끝점(elbowTips) · MASK 1.05r',
          all(k in dxf for k in ['const bw = Math.max(0.36, labelW + 0.20)', 'dimArrow(sh, [cx - half, cy], [1, 0], as, sel)',
                                 'elbowTips', 'const mr = r * 1.05;']))
    check('twod.js — 안전 영역 usable(take·fullW) · sheetBounds · textBox import',
          all(k in twod for k in ['const take = (el) => {', 'fullW', 'sheetBounds(sheet)', 'textBox,']))
    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 50 / 1.0.48',
          "versionCode='50'" in apk_badging and "versionName='1.0.48'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — main.js ?v=137 · isMajorEquipSpec · index v137',
              '?v=137' in m and 'isMajorEquipSpec' in m and 'v137' in i2)
    except Exception as exc:
        check('APK assets 확인', False, str(exc)[:80])


def run_browser():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 1536, 'height': 743}, device_scale_factor=1)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=137', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(900)
        pg.evaluate(SETUP)

        DIMINFO = """() => {
          const t = window.__app.twoD; const s = t.sheet; const V = t.usable();
          const dims = s ? s.prims.filter((p) => p.k === 't' && p.layer === 'DIM') : [];
          return { view: t.view, mode: t.mode, showDims: t.showDims,
            dims: dims.map((p) => p.s),
            onScreen: dims.map((p) => { const q = t.toScreen(p.p[0], p.p[1]); return { s: p.s, x: q[0], y: q[1] }; }),
            V, w: t.size().w, h: t.size().h };
        }"""

        # ══════════════════════════════════════════════════════════════════
        print('\n① 실사용 예시 도면 — 3D 버튼 vs 2D 모드에서 불러오기 · 10보기 치수')
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1200)
        ex3 = pg.evaluate("() => { const a = window.__app; return { pipes: a.state.pipes.map((p) => p.points.map((q) => [q.x, q.y, q.z])), eq: a.state.equipment.map((e) => e.type) }; }")
        p1, p2 = ex3['pipes'][0], ex3['pipes'][1]
        l1 = abs(p1[1][0] - p1[0][0]); l2 = abs(p2[1][2] - p2[0][2])
        check('3D 예시 도면: 배관 2개 — 1,000(X) · 500(Z) 직각 체인 · 장비 5종',
              len(ex3['pipes']) == 2 and abs(l1 - 1.0) < 1e-6 and abs(l2 - 0.5) < 1e-6
              and sorted(ex3['eq']) == sorted(['pump', 'yvalve', 'valve', 'flange', 'elbow']),
              f'len1={l1:.3f} len2={l2:.3f} eq={ex3["eq"]}')

        # 2D 모드로 간 뒤 예시 도면 다시 불러오기 — 예전에는 2D 경로로 가 1,000+500=1,500 일직선이었다
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(500)
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1500)
        ex2d = pg.evaluate("() => { const a = window.__app; return { mode: a.mode, pipes: a.state.pipes.map((p) => p.points.map((q) => [q.x, q.y, q.z])), eq: a.state.equipment.map((e) => e.type) }; }")
        q1, q2 = ex2d['pipes'][0], ex2d['pipes'][1]
        m1 = abs(q1[1][0] - q1[0][0]); m2 = abs(q2[1][2] - q2[0][2])
        check('2D 모드에서 예시 도면 불러오기 → 3D 경로와 같은 직각 도면(1,000 X · 500 Z · 1,500 합침 없음)',
              len(ex2d['pipes']) == 2 and abs(m1 - 1.0) < 1e-6 and abs(m2 - 0.5) < 1e-6
              and sorted(ex2d['eq']) == sorted(['pump', 'yvalve', 'valve', 'flange', 'elbow']),
              f'mode={ex2d["mode"]} len1={m1:.3f} len2={m2:.3f} eq={ex2d["eq"]}')
        check('2D 모드에서 불러온 뒤 보던 2D 화면 유지', ex2d['mode'] == 'plan', ex2d['mode'])
        pg.wait_for_timeout(600)

        # 2D·P&ID 10보기 UI 전환
        all10 = {}
        dimok = []
        onok = []
        for mode in ['plan', 'pid']:
            pg.locator(f'#modeBar [data-mode="{mode}"]').click()
            pg.wait_for_timeout(450)
            for view in ['top', 'front', 'side', 'iso-l', 'iso-r']:
                pg.locator(f'#twoViews [data-view="{view}"]').click()
                pg.wait_for_timeout(380)
                pg.evaluate(FRAME)
                d = pg.evaluate(DIMINFO)
                all10[f'{mode}:{view}'] = d['dims']
                hasboth = any(s == '1,000' for s in d['dims']) and any(s == '500' for s in d['dims'])
                no15 = not any(s == '1,500' for s in d['dims'])
                if not (hasboth and no15):
                    dimok.append(f"{mode}:{view}={d['dims']}")
                # 화면에 그린 글자 자리가 가시 영역(usable) 안
                V = d['V']
                badpos = [o for o in d['onScreen']
                          if not (V['x0'] - 1 <= o['x'] <= V['x0'] + V['w'] + 1 and V['y0'] - 1 <= o['y'] <= V['y0'] + V['h'] + 1)]
                if badpos:
                    onok.append(f"{mode}:{view}={badpos}")
        check('2D·P&ID 10보기 모두 DIM `1,000`·`500` 분리(1,500 합계 없음) — UI 버튼 클릭 경로',
              len(dimok) == 0, '; '.join(dimok[:3]) if dimok else json.dumps(all10))
        check('10보기 DIM 글자가 모두 가시 영역(usable) 안', len(onok) == 0, '; '.join(onok[:3]))

        # ══════════════════════════════════════════════════════════════════
        print('\n② 치수선 모양 — 접힘 치수 막대 · 치수선 오프셋 0.15 · P&ID 정면 틱')
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(300)
        pg.locator('#twoViews [data-view="side"]').click()
        pg.wait_for_timeout(450)
        pg.evaluate(FRAME)
        cd = pg.evaluate("""() => {
          const t = window.__app.twoD; const s = t.sheet;
          const dim = s.prims.filter((p) => p.layer === 'DIM');
          const lines = dim.filter((p) => p.k === 'l');
          const bars = lines.filter((p) => !p.thin);
          const arrows = dim.filter((p) => p.k === 'f');
          const texts = dim.filter((p) => p.k === 't').map((p) => p.s);
          const circles = dim.filter((p) => p.k === 'c');
          return { nL: lines.length, bars: bars.map((p) => ({ a: p.a, b: p.b })), arrows: arrows.length,
            ticks: lines.filter((p) => p.thin).length, texts, circles: circles.length };
        }""")
        # 접힘 치수(1,000 X) 막대: 가로(length 0.36+) + 화살촉 2 + 틱 2 + 지시선 + 기준 원
        cbar = [x for x in cd['bars'] if abs(x['b'][0] - x['a'][0]) > 0.3 and abs(x['b'][1] - x['a'][1]) < 1e-6]
        check('2D 측면 접힘 치수(1,000 X) — 치수선 막대(가로) + 화살촉·틱·지시선이 있는 DIM 도형',
              len(cbar) >= 1 and cd['arrows'] >= 2 and cd['circles'] >= 1 and '1,000' in cd['texts'] and 'X' in cd['texts'],
              f"bars={cd['bars']} arrows={cd['arrows']} texts={cd['texts']} circles={cd['circles']}")
        # 일반 치수 500 오프셋 = 0.15 (파이프 중심선 v=-0.4 → 치수선 v=-0.25)
        d500 = [x for x in cd['bars'] if abs(x['b'][0] - x['a'][0]) > 0.3 and abs(x['b'][1] - x['a'][1]) < 1e-6 and abs(x['a'][1] + 0.25) < 0.002]
        check('2D 측면 500 치수선이 배관에서 0.15m(예전 0.27 → 가깝게)', len(d500) >= 1,
              str(cd['bars']))

        # iso-l 500 치수선 오프셋 0.15 (파이프 중심선에서 수직 거리)
        pg.locator('#twoViews [data-view="iso-l"]').click()
        pg.wait_for_timeout(400)
        iso = pg.evaluate("""async () => {
          const a = window.__app; const dxf = await import('./js/dxf.js?v=137');
          const sh = dxf.buildPlan(a.state, { selId: null, dimAll: true, view: 'iso-l' });
          const bars = sh.prims.filter((p) => p.layer === 'DIM' && p.k === 'l' && !p.thin);
          const pipe2 = a.state.pipes[1].points.map((q) => dxf.projectPoint(q, 'iso-l'));
          const d = (p, a2, b2) => { const dx = b2[0]-a2[0], dy = b2[1]-a2[1]; const L2 = dx*dx+dy*dy;
            let t = ((p[0]-a2[0])*dx + (p[1]-a2[1])*dy)/L2; t = Math.max(0, Math.min(1, t));
            return Math.hypot(p[0]-(a2[0]+dx*t), p[1]-(a2[1]+dy*t)); };
          return bars.map((b) => ({ a: b.a, b: b.b, off: Math.round(d(b.a, pipe2[0], pipe2[1]) * 1000) / 1000 }));
        }""")
        offs = sorted(round(x['off'], 2) for x in iso)
        check('2D 좌대각 500 치수선 오프셋 0.15m (예전 0.27)', 0.15 in offs and 0.27 not in offs, str(offs))

        # P&ID 정면 — 1,000 치수 틱이 그려진 선의 끝과 일치 (-2.768 ~ -1.539)
        pg.locator('#modeBar [data-mode="pid"]').click()
        pg.wait_for_timeout(400)
        pg.locator('#twoViews [data-view="front"]').click()
        pg.wait_for_timeout(400)
        pf = pg.evaluate("""() => { const t = window.__app.twoD; const s = t.sheet;
          const bars = s.prims.filter((p) => p.layer === 'DIM' && p.k === 'l' && !p.thin);
          const ticks = s.prims.filter((p) => p.layer === 'DIM' && p.k === 'l' && p.thin);
          const pipe = s.prims.filter((p) => p.layer === 'PIPE');
          const xs = [];
          pipe.forEach((p) => { if (p.k === 'l') { xs.push(p.a[0]); xs.push(p.b[0]); } if (p.k === 'p') p.pts.forEach((q) => xs.push(q[0])); });
          return { bars: bars.map((b) => ({ a: b.a, b: b.b })), ticks: ticks.map((b) => ({ a: b.a, b: b.b })),
            pipeMinX: Math.min(...xs), pipeMaxX: Math.max(...xs) };
        }""")
        d1000 = [x for x in pf['bars'] if abs(x['a'][1] - x['b'][1]) < 1e-6 and abs(abs(x['b'][0] - x['a'][0]) - 1.229) < 0.01]
        tickxs = sorted(set(round(x['a'][0], 3) for x in pf['ticks']))
        check('P&ID 정면 1,000 치수 틱 = 그려진 선 끝(-2.768 엘보 중심 · -1.539 플랜지)',
              len(d1000) >= 1 and abs(pf['pipeMinX'] - (-2.768)) < 0.005 and -1.539 in tickxs and -2.768 in tickxs
              and abs(d1000[0]['a'][0] - (-2.768)) < 0.005 or abs(d1000[0]['b'][0] - (-2.768)) < 0.005,
              f"bars={pf['bars']} ticks={tickxs} pipeX=[{pf['pipeMinX']:.3f},{pf['pipeMaxX']:.3f}]")
        # P&ID 평면 — 1,000 = 엘보 중심(-2.768) ~ -1.539, 500 = 0 ~ 0.729
        pg.locator('#twoViews [data-view="top"]').click()
        pg.wait_for_timeout(400)
        pt = pg.evaluate("""() => { const t = window.__app.twoD; const s = t.sheet;
          const bars = s.prims.filter((p) => p.layer === 'DIM' && p.k === 'l' && !p.thin);
          return bars.map((b) => ({ a: b.a.map((v) => Math.round(v*1000)/1000), b: b.b.map((v) => Math.round(v*1000)/1000) })); }""")
        ok1000 = any(abs(max(abs(x['a'][0]), abs(x['b'][0])) - 2.768) < 0.005 and abs(min(abs(x['a'][0]), abs(x['b'][0])) - 1.539) < 0.005 for x in pt if abs(x['a'][1]-x['b'][1]) < 1e-6 and abs(x['a'][0]-x['b'][0]) > 1.0)
        ok500 = any(abs(min(x['a'][1], x['b'][1])) < 0.005 and abs(max(x['a'][1], x['b'][1]) - 0.729) < 0.005 for x in pt if abs(x['a'][0]-x['b'][0]) < 1e-6 and abs(x['a'][1]-x['b'][1]) > 0.5)
        check('P&ID 평면 1,000(-2.768~-1.539)·500(0~0.729) 치수선이 그려진 선 끝과 일치', ok1000 and ok500, str(pt))
        # 2D 평면(plan) 치수는 그대로 — 1,000 = [-1.539, -2.539], 500 = [0.229, 0.729]
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(350)
        pl = pg.evaluate("""() => { const t = window.__app.twoD; const s = t.sheet;
          const bars = s.prims.filter((p) => p.layer === 'DIM' && p.k === 'l' && !p.thin);
          return bars.map((b) => ({ a: b.a.map((v) => Math.round(v*1000)/1000), b: b.b.map((v) => Math.round(v*1000)/1000) })); }""")
        okpl1 = any(abs(min(x['a'][0], x['b'][0]) + 2.539) < 0.005 and abs(max(x['a'][0], x['b'][0]) + 1.539) < 0.005 for x in pl if abs(x['a'][1]-x['b'][1]) < 1e-6 and abs(x['a'][0]-x['b'][0]) > 1.0)
        okpl2 = any(abs(min(x['a'][1], x['b'][1]) - 0.229) < 0.005 and abs(max(x['a'][1], x['b'][1]) - 0.729) < 0.005 for x in pl if abs(x['a'][0]-x['b'][0]) < 1e-6 and abs(x['a'][1]-x['b'][1]) > 0.4)
        check('2D 평면 치수선 그대로 — 1,000(-1.539~-2.539) · 500(0.229~0.729)', okpl1 and okpl2, str(pl))

        # ══════════════════════════════════════════════════════════════════
        print('\n③ 2D 맞춤(fit) safe rect — 왼쪽 패널·하단 바·인쇄·속성 패널 무겹침')
        MEASURE = """() => {
          const t = window.__app.twoD; const s = t.sheet;
          const pt = (u, v) => t.toScreen(u, v);
          const bb = t.sheetBounds(s);
          const p0 = pt(bb.min[0], bb.min[1]), p1 = pt(bb.max[0], bb.max[1]);
          const box = { l: Math.round(Math.min(p0[0], p1[0])), t: Math.round(Math.min(p0[1], p1[1])), r: Math.round(Math.max(p0[0], p1[0])), b: Math.round(Math.max(p0[1], p1[1])) };
          const R = (id) => { const el = document.getElementById(id); if (!el) return null;
            const st = getComputedStyle(el); const q = el.getBoundingClientRect();
            if (st.display === 'none' || st.visibility === 'hidden' || el.hidden || q.width < 2) return null;
            if (q.bottom <= 2 || q.top >= window.innerHeight - 2) return null;
            return { l: Math.round(q.left), t: Math.round(q.top), r: Math.round(q.right), b: Math.round(q.bottom) }; };
          const ov = (a, c) => a && c && a.l < c.r - 0.5 && a.r > c.l + 0.5 && a.t < c.b - 0.5 && a.b > c.t + 0.5;
          const panels = { drawer: R('drawer'), props: R('props'), printPanel: R('printPanel'), twoBar: R('twoBar'), twoPad: R('twoPad') };
          const hits = {};
          for (const k in panels) if (panels[k]) hits[k] = ov(box, panels[k]);
          return { box, V: t.usable(), hits };
        }"""
        badfit = []
        for (vw, vh) in [(1536, 743), (1280, 800), (1024, 768), (900, 700)]:
            pg.set_viewport_size({'width': vw, 'height': vh})
            pg.wait_for_timeout(300)
            for mode in ['plan', 'pid']:
                pg.locator(f'#modeBar [data-mode="{mode}"]').click()
                pg.wait_for_timeout(380)
                for view in ['top', 'front', 'side', 'iso-l', 'iso-r']:
                    pg.locator(f'#twoViews [data-view="{view}"]').click()
                    pg.wait_for_timeout(300)
                    pg.evaluate(FRAME)
                    m = pg.evaluate(MEASURE)
                    hitk = [k for k, v in m['hits'].items() if v]
                    if hitk:
                        badfit.append(f'{vw}x{vh} {mode}:{view} {hitk} box={m["box"]}')
        check('1536·1280·1024·900 × 2D/P&ID 10보기 맞춤 — 도면 경계가 서랍·하단 바와 겹침 0 (40조합)',
              not badfit, badfit[:3] if badfit else '40/40 OK')

        # 1536×743 — 왼쪽 도구 패널 보인 상태(뮤즈 환경)에서 2D 평면 화면 + 스크린샷
        pg.set_viewport_size({'width': 1536, 'height': 743})
        pg.wait_for_timeout(350)
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(420)
        pg.locator('#twoViews [data-view="top"]').click()
        pg.wait_for_timeout(420)
        pg.evaluate(FRAME)
        mtop = pg.evaluate(MEASURE)
        check('1536×743 — 2D 평면 왼쪽 도구 패널(r=314) vs 도면 왼쪽 경계 — 겹침 0 · 가시 영역 안',
              not any(mtop['hits'].values()) and mtop['box']['l'] >= max(0, 314),
              f"box={mtop['box']} hits={mtop['hits']}")
        shot(pg, 'preview-v137-2d-plan.png')

        # 인쇄 패널 열고 맞춤 · 속성 패널 열고 맞춤
        pg.evaluate("() => window.__app.openPrintPanel()")
        pg.wait_for_timeout(450)
        pg.evaluate("() => window.__app.twoD.fit()")
        pg.wait_for_timeout(300)
        pg.evaluate(FRAME)
        mpp = pg.evaluate(MEASURE)
        check('인쇄 패널 열고 맞춤 → 인쇄 패널과 겹침 0', not any(mpp['hits'].values()), f"hits={mpp['hits']} box={mpp['box']}")
        pg.evaluate("() => window.__app.closePrintPanel()")
        pg.wait_for_timeout(300)
        pid0 = pg.evaluate("() => window.__app.state.pipes[0].id")
        pg.evaluate("(id) => window.__app.select('pipe', id)", pid0)
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__app.twoD.fit()")
        pg.wait_for_timeout(300)
        pg.evaluate(FRAME)
        mpr = pg.evaluate(MEASURE)
        check('속성 패널 열고 맞춤 → 속성 패널과 겹침 0', not any(mpr['hits'].values()), f"hits={mpr['hits']} box={mpr['box']}")
        pg.evaluate("() => window.__app.clearSelection()")
        pg.wait_for_timeout(200)

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 2D 측면 펌프 원 호 — MASK 판이 기호 외곽 원 안쪽(1.05r)만 덮는다')
        pg.locator('#twoViews [data-view="side"]').click()
        pg.wait_for_timeout(450)
        pg.evaluate(FRAME)
        mk = pg.evaluate("""async () => {
          const a = window.__app; const dxf = await import('./js/dxf.js?v=137');
          const sh = dxf.buildPlan(a.state, { selId: null, dimAll: true, view: 'side' });
          const masks = sh.prims.filter((p) => p.layer === 'MASK').map((p) => {
            const xs = p.pts.map((q) => q[0]), ys = p.pts.map((q) => q[1]);
            const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2;
            const rr = Math.max(...p.pts.map((q) => Math.hypot(q[0] - cx, q[1] - cy)));
            return { cx, cy, rr };
          });
          const fitCirc = sh.prims.filter((p) => p.layer === 'FITTING' && p.k === 'c').map((p) => ({ c: p.c, r: p.r }));
          const eqCirc = sh.prims.filter((p) => p.layer === 'EQUIP' && p.k === 'c').map((p) => ({ c: p.c, r: p.r }));
          return { masks, fitCirc, eqCirc };
        }""")
        pump = mk['eqCirc'][0] if mk['eqCirc'] else None
        arc_hits = []
        if pump:
            for m in mk['masks']:
                d = ((m['cx'] - pump['c'][0]) ** 2 + (m['cy'] - pump['c'][1]) ** 2) ** 0.5
                # MASK 원이 펌프 외곽 원 호(R)와 교차하는가 — |d - R| < rr 이면 호가 가려진다
                if abs(d - pump['r']) < m['rr'] - 1e-4:
                    arc_hits.append(round(abs(d - pump['r']), 4))
        maxrr = max((m['rr'] for m in mk['masks']), default=0)
        check('MASK 판 3개 · 기호 외곽 원(r) 안쪽까지만(≤1.06r) · 펌프 외곽 원(R=0.216) 호와 교차 0',
              len(mk['masks']) >= 3 and pump is not None and abs(pump['r'] - 0.216) < 0.02
              and maxrr < max(x['r'] for x in mk['fitCirc']) * 1.08 and not arc_hits,
              f"masks={len(mk['masks'])} maxrr={maxrr:.4f} pumpR={pump['r'] if pump else None} arc_hits={arc_hits}")
        shot(pg, 'preview-v137-2d-side.png')

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 🧲 맞춤 — 이미 맞은 상태 안내 구분')
        pg.locator('#modeBar [data-mode="3d"]').click()
        pg.wait_for_timeout(500)
        pg.evaluate("() => { const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = ''; dw.hidden = false; } }")
        pg.wait_for_timeout(150)
        sc = pg.evaluate('() => window.__app.__sceneStack(0.0, 0.0)')
        pg.evaluate('(id) => window.__app.__select(id)', sc['valve'])
        pg.wait_for_timeout(250)
        pg.locator('#props [data-act="alignsnap"]').click()
        pg.wait_for_timeout(250)
        st = pg.evaluate('() => window.__app.__state()')
        v = [e for e in st['eq'] if e['id'] == sc['valve']][0]
        check('이미 0.0mm로 맞은 게이트밸브 🧲 맞춤 → "이미 … 맞아 있습니다 (0.0mm)" · 60mm 안내 아님 · 위치 그대로',
              ('이미' in st['toast']) and ('맞아 있습니다' in st['toast']) and ('0.0mm' in st['toast'])
              and ('60mm 안에' not in st['toast']) and abs(v['x'] - 1.0) < 1e-9,
              f"toast={st['toast'][:70]} x={v['x']}")
        shot(pg, 'preview-v137-align-toast.png')

        # 대상 없음 — 멀리 떨어진 밸브
        pg.evaluate("""() => { const a = window.__app; const S = a.__store; a.__clear();
          const v = S.makeEquipment('valve', { name: 'GV-999', x: 9.0, y: 0.57, z: 9.0, bore: '50A', dir: [0, 1, 0] });
          a.state.equipment.push(v); a.rebuild(); a.__select(v.id); window.__v999 = v.id; }""")
        pg.wait_for_timeout(200)
        pg.locator('#props [data-act="alignsnap"]').click()
        pg.wait_for_timeout(200)
        st2 = pg.evaluate('() => window.__app.__state()')
        check('60mm 안에 맞출 대상이 없으면 → "60mm 안에 맞출 접합면·중심축이 없습니다"',
              '60mm 안에' in st2['toast'] and '이미' not in st2['toast'], st2['toast'][:70])

        # 5mm 어긋난 밸브 — 맞춤 동작 유지
        sc = pg.evaluate('() => window.__app.__sceneStack(0.005, 0.0)')
        pg.evaluate('(id) => window.__app.__select(id)', sc['valve'])
        pg.wait_for_timeout(200)
        pg.locator('#props [data-act="alignsnap"]').click()
        pg.wait_for_timeout(250)
        st3 = pg.evaluate('() => window.__app.__state()')
        v3 = [e for e in st3['eq'] if e['id'] == sc['valve']][0]
        check('5mm 어긋난 밸브 🧲 맞춤 → "맞췄어요 · 0.0mm" · x=1.000 (기존 동작 유지)',
              abs(v3['x'] - 1.0) < 1e-9 and '맞췄어요' in st3['toast'] and '0.0mm' in st3['toast'],
              f"x={v3['x']} toast={st3['toast'][:60]}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ 👁️ 이 배관만 보기 — 큰 장비(펌프·탱크·열교환기)는 보이고 다른 배관·소형 부속은 숨김')
        ids = pg.evaluate('() => window.__app.__sceneIsolate()')
        pg.evaluate('(id) => window.__app.__selectPipe(id)', ids['pA'])
        pg.wait_for_timeout(250)
        btn = pg.evaluate("() => { const b = document.querySelector('#propBody [data-act=\"focusisolate\"]'); return b ? b.textContent.trim() : null; }")
        check('속성 창에 [👁️ 이 배관만 보기] 버튼', btn == '👁️ 이 배관만 보기', str(btn))
        pg.locator('#propBody [data-act="focusisolate"]').click()
        pg.wait_for_timeout(350)
        iso1 = pg.evaluate("""() => { const a = window.__app; const v = a.__vis();
          const vis = (id) => a.focusSpecVisible('equipment', id);
          return { mode: a.focusView && a.focusView.mode, n: a.focusVisibleSpecCount(), v,
            visPump: vis(a.__ids ? a.__ids.pump : null),
            info: document.querySelector('#focusInfo') ? document.querySelector('#focusInfo').textContent : '',
            barHidden: document.querySelector('#focusBar').hidden }; }""")
        # ids 를 페이지에 넣어 다시 조회
        iso1 = pg.evaluate("""(ids) => { const a = window.__app; const v = a.__vis();
          const vis = (id) => a.focusSpecVisible('equipment', id);
          return { mode: a.focusView && a.focusView.mode, n: a.focusVisibleSpecCount(), v,
            visPump: vis(ids.pump), visTank: vis(ids.tank), visHx: vis(ids.hx),
            visValve1: vis(ids.valve1), visValve2: vis(ids.valve2),
            visPipeB: a.focusSpecVisible('pipe', ids.pB),
            info: document.querySelector('#focusInfo') ? document.querySelector('#focusInfo').textContent : '',
            barHidden: document.querySelector('#focusBar').hidden }; }""", ids)
        v = iso1['v']
        check('이 배관만 보기 — 큰 장비 3종(펌프·탱크·열교환기) 화면 표시 + focusSpecVisible true',
              all(x in v['eq'] for x in [ids['pump'], ids['tank'], ids['hx']])
              and iso1['visPump'] and iso1['visTank'] and iso1['visHx'],
              f"eq={v['eq']} hiddenEq={v['hiddenEq']} vis={iso1['visPump'], iso1['visTank'], iso1['visHx']}")
        check('이 배관만 보기 — 다른 배관(PL-B)은 숨김 · 이 가닥 소형 부속(GV-101)은 보임 · 멀리 있는 부속(GV-202)은 숨김',
              ids['pB'] in v['hiddenPipes'] and not iso1['visPipeB']
              and ids['valve1'] in v['eq'] and ids['valve2'] in v['hiddenEq'] and not iso1['visValve2'],
              f"pipes={v['pipes']} hiddenPipes={v['hiddenPipes']} hiddenEq={v['hiddenEq']}")
        check('배너 문구 — "이어진 한 가닥 (장비 포함)" · 보이는 개수에 큰 장비 포함',
              ('(장비 포함)' in iso1['info']) and ('이어진 한 가닥' in iso1['info']) and iso1['n'] >= 4 and not iso1['barHidden'],
              f"info={iso1['info']} n={iso1['n']}")

        # 큰 장비 터치(광선 픽) — 이 배관만 보기 중에도 펌프가 잡힌다
        hit = pg.evaluate("""(ids) => {
          const a = window.__app; const T = a.__three || null;
          const e = a.state.equipment.find((q) => q.id === ids.pump);
          // 첫 픽 대상에 펌프 노즐·몸통이 들어 있는지(focusSpecVisible 경유)
          let ok = false;
          try { ok = a.focusSpecVisible('equipment', e.id); } catch (err) {}
          // 3D 오브젝트의 raycast 대상(visible) 인지
          let vis = false;
          a.root.children.forEach((ch) => { const pk = ch.userData && ch.userData.pick; if (pk && pk.kind === 'equipment' && pk.id === e.id) vis = ch.visible; });
          return { ok, vis };
        }""", ids)
        check('이 배관만 보기 중 펌프 — 터치 픽 대상(visible·focusSpecVisible) 유지', hit['ok'] and hit['vis'], str(hit))

        # 스크린샷 — 펌프·탱크·열교환기 + 이 가닥만
        pg.evaluate("""() => { const a = window.__app; a.__look(4.2, 3.4, 9.5, 1.5, 0.7, 2.2); }""")
        pg.wait_for_timeout(200)
        pg.evaluate("() => { const a = window.__app; a.renderer.render(a.scene, a.camera); }")
        shot(pg, 'preview-v137-isolate-equip.png')

        # 전체 보기 복귀
        pg.evaluate("() => window.__app.clearFocusView(true)")
        pg.wait_for_timeout(200)
        back = pg.evaluate("() => { const a = window.__app; return { f: a.focusView, all: a.root.children.every((c) => c.visible), bar: document.querySelector('#focusBar').hidden }; }")
        check('전체 보기 복귀 — 모든 오브젝트 다시 보임 · focusView null · 배너 숨김',
              back['f'] is None and back['all'] and back['bar'], str(back))

        # ══════════════════════════════════════════════════════════════════
        print('\n⑦ 콘솔·페이지 에러')
        ce = [e for e in errs if 'setPointerCapture' not in e and 'releasePointerCapture' not in e]
        pe = [e for e in perrs if 'setPointerCapture' not in e and 'releasePointerCapture' not in e]
        check('콘솔 에러 0', len(ce) == 0, str(ce[:3]) if ce else '없음')
        check('페이지 에러 0', len(pe) == 0, str(pe[:3]) if pe else '없음')
        try:
            b.close()
        except Exception:
            pass


def main():
    file_checks()
    run_browser()
    npass = sum(1 for _, ok, _ in results if ok)
    print(f'\n=== v137 검증 결과: {npass}/{len(results)} PASS ===')
    if npass != len(results):
        print('FAIL 항목:')
        for name, ok, detail in results:
            if not ok:
                print('  -', name, '—', detail)


if __name__ == '__main__':
    main()
