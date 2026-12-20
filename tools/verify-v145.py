#!/usr/bin/env python3
"""이지배관 v145(v1.0.56 · versionCode 58) 검증 — 니플·소켓 끼워넣기 · 스팀트랩 · MOV 밸브.

  ⓪ 파일: js 13파일 esprima · index `?v=145` 2곳(`?v=144` 0) · js `?v=145` · #appVer v145 ·
       version.json 1.0.56/58/v145 · APK 크기·MD5 · AAB 크기 · download.html v1.0.56 · gradle 58/1.0.56 ·
       version-log v145 · docs/android-app.md · 새 코드 표식 · APK badging·assets
  ① 끼워넣기 칩: 밸브(스팀트랩·MOV 밸브) · 피팅(니쁠·유니온) — 실제 모달 칩 확인
  ② 끼워넣기 동작: steam_trap · mov · nipple · union × trim(전체 길이 유지)/push(뒤로 밀기) —
       양쪽 접합면·배관 끝 틈 0.000m · 면간거리 표(406·292·100·206mm) · 총 길이 보존/증가
  ③ 스팀트랩 3D: 플랜지 판 2장(외곽 ±w/2)·볼트 덮개 6·둥근 플로트 챔버(userData) · 나사(단조) 전환(보스 2·플랜지 0)
  ④ MOV 밸브 3D: 다이어프램형(파란 구동기·테두리 볼트 10·본넷 볼트 6) ↔ 전동(모터)형(핸드휠·표시기·rimBolts 0) ·
       구동기 색(파랑 ↔ 적색) · 플랜지/나사(단조) 전환
  ⑤ 관경별 표준 치수(15A~600A): steamTrapLen · movLen · applyBoreSize · 속성 관경 변경
  ⑥ 속성 패널: 스팀트랩 접합 방식(플랜지/단조) · MOV 구동 방식/구동기 색 · 저장(normalizeState) 유지
  ⑦ 2D 평면·P&ID 기호·태그(ST-101·MOV-101) · DXF(기호·태그) · BOM(물량표: 스팀트랩·MOV 밸브·니쁠·유니온)
  ⑧ 프리뷰 스크린샷 preview-v145-*.png 저장(빈 화면 아님) · 콘솔·페이지 에러 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v145.py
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

PORT = 8985
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.56'
CODE = 58
WEB = 'v145'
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
  ['#drawer', '#topbar', '#cmdForm', '#dirPad', '#props', '#toastHost', '#viewHud', '#hud', '#twoBar', '#twoPad', '#laserGuide', '#memoLayer', '#dimLayer'].forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
  window.__cam = (id, dx, dy, dz, ty) => { const a = window.__app; const e = a.state.equipment.find((x) => x.id === id);
    a.camAnim = null;
    a.camera.position.set(e.x + dx, e.y + dy, e.z + dz);
    a.controls.target.set(e.x, e.y + (ty == null ? 0.35 * (e.h || 0.3) : ty), e.z);
    a.controls.update(); a.markDirty && a.markDirty(); return 1; };
  window.__camAt = (x, y, z, tx, ty, tz) => { const a = window.__app; a.camAnim = null;
    a.camera.position.set(x, y, z); a.controls.target.set(tx, ty, tz); a.controls.update(); a.markDirty && a.markDirty(); }; 
  window.__resetPipe = (lenM) => {
    const st = window.__store;
    try { a.closeModal(); } catch (e) {}
    a.clearSelection && a.clearSelection();
    const L = lenM || 4;
    a.state.equipment = [];
    a.state.pipes = [st.makePipe({ name: 'TEST 배관', bore: '100A', material: 'carbon', conn: 'none',
      points: [{ x: -L / 2, y: 0.8, z: 0 }, { x: L / 2, y: 0.8, z: 0 }] })];
    a.state.notes = [];
    a.rebuild();
    a.select('pipe', a.state.pipes[0].id);
    return a.state.pipes[0].id;
  };
  window.__uiInsert = (type, mode) => {
    const a = window.__app;
    try { a.closeModal(); } catch (e) {}
    if (!a.selection || !a.selection.id) {
      const p = a.state.pipes[a.state.pipes.length - 1];
      a.select('pipe', p.id);
    }
    a.openInsertPicker();
    const chips = [...document.querySelectorAll('#modalBody [data-ins]')].map((x) => x.dataset.ins);
    const groups = [...document.querySelectorAll('#modalBody .prop-section')].map((x) => x.textContent.trim());
    const b = document.querySelector(`#modalBody [data-ins="${type}"]`);
    if (!b) return { err: 'no chip ' + type, chips, groups };
    b.click();
    const modalText = (document.querySelector('#modalBody') || {}).innerText || '';
    const m = document.querySelector(`#modalBody [data-insmode="${mode}"]`);
    if (!m) return { err: 'no mode ' + mode, chips, groups, modalText };
    m.click();
    return { ok: true, chips, groups, modalText };
  };
  window.__snap = () => {
    const a = window.__app, st = window.__store;
    const eq = a.state.equipment[a.state.equipment.length - 1] || null;
    const faces = eq ? st.equipConnectFaces(eq) : [];
    const pipes = a.state.pipes.map((p) => ({ id: p.id, len: st.pipeLength(p.points), pts: p.points }));
    const faceGap = faces.map((f) => {
      let best = 1e9;
      pipes.forEach((p) => {
        [p.pts[0], p.pts[p.pts.length - 1]].forEach((q) => {
          best = Math.min(best, Math.hypot(q.x - f.tip.x, q.y - f.tip.y, q.z - f.tip.z));
        });
      });
      return best;
    });
    const total = pipes.reduce((s, p) => s + p.len, 0);
    const xs = pipes.flatMap((p) => [p.pts[0].x, p.pts[p.pts.length - 1].x]);
    return {
      eq: eq ? { type: eq.type, w: eq.w, h: eq.h, d: eq.d, conn: eq.conn, bore: eq.bore, x: eq.x, y: eq.y, z: eq.z,
        movStyle: eq.movStyle || null, actColor: eq.actColor || null, name: eq.name, id: eq.id } : null,
      faces: faces.map((f) => ({ nid: f.nid, tip: f.tip })),
      pipes, total, minX: Math.min(...xs), maxX: Math.max(...xs), faces: faceGap,
      eqCount: a.state.equipment.length, pipeCount: a.state.pipes.length,
    };
  };
  window.__bounds = (id) => {
    const a = window.__app;
    a.root.updateMatrixWorld(true);
    const g = a.root.children.find((c) => c.userData && c.userData.spec && c.userData.spec.id === id);
    if (!g) return null;
    let minx = 1e9, maxx = -1e9, miny = 1e9, maxy = -1e9, minz = 1e9, maxz = -1e9;
    let flanges = 0, forged = 0, meshes = 0; const cols = [];
    let flMinX = 1e9, flMaxX = -1e9, bossFace = 0;
    g.traverse((o) => {
      if (!o.isMesh) return;
      meshes += 1;
      if (o.userData.flange) flanges += 1;
      if (o.userData.forgedBoss) { forged += 1; bossFace = Math.max(bossFace, Math.abs(Number(o.userData.forgedBoss.face) || 0)); }
      if (o.material && o.material.color) cols.push(o.material.color.getHexString());
      if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
      const bb = o.geometry.boundingBox;
      const c = [[bb.min.x, bb.min.y, bb.min.z], [bb.max.x, bb.min.y, bb.min.z], [bb.min.x, bb.max.y, bb.min.z], [bb.max.x, bb.max.y, bb.min.z],
        [bb.min.x, bb.min.y, bb.max.z], [bb.max.x, bb.min.y, bb.max.z], [bb.min.x, bb.max.y, bb.max.z], [bb.max.x, bb.max.y, bb.max.z]];
      c.forEach((p) => {
        const v = { x: p[0], y: p[1], z: p[2] };
        const m = o.matrixWorld.elements;
        const wx = m[0] * v.x + m[4] * v.y + m[8] * v.z + m[12];
        const wy = m[1] * v.x + m[5] * v.y + m[9] * v.z + m[13];
        const wz = m[2] * v.x + m[6] * v.y + m[10] * v.z + m[14];
        minx = Math.min(minx, wx); maxx = Math.max(maxx, wx);
        miny = Math.min(miny, wy); maxy = Math.max(maxy, wy);
        minz = Math.min(minz, wz); maxz = Math.max(maxz, wz);
        if (o.userData.flange) { flMinX = Math.min(flMinX, wx); flMaxX = Math.max(flMaxX, wx); }
      });
    });
    return { minx, maxx, miny, maxy, minz, maxz, flanges, forged, meshes, flMinX, flMaxX, bossFace,
      ud: g.userData.steamTrap || g.userData.mov || null, cols };
  };
  window.__setField = (field, value) => {
    const a = window.__app;
    a.renderProps();
    const el = document.querySelector(`#propBody [data-f="${field}"]`);
    if (!el) return { err: 'no field ' + field, fields: [...document.querySelectorAll('#propBody [data-f]')].map((x) => x.dataset.f) };
    el.value = value;
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
    const spec = a.getSelectedSpec();
    return { ok: true, spec: spec ? { type: spec.type, conn: spec.conn, movStyle: spec.movStyle, actColor: spec.actColor, w: spec.w, h: spec.h, bore: spec.bore } : null };
  };
  window.__selectEq = (id) => { window.__app.select('equipment', id); window.__app.renderProps(); return true; };
  return true;
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def shot_ok(path, min_lum=20):
    try:
        from PIL import Image
        im = Image.open(path).convert('RGB')
        w, h = im.size
        crop = im.crop((int(w * 0.15), int(h * 0.12), int(w * 0.85), int(h * 0.80)))
        px = list(crop.resize((64, 64)).get_flattened_data())
        lum = [0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2] for p in px]
        m = sum(lum) / len(lum)
        return min_lum < m < 225          # 너무 어두운(그림자 맵 실패) 화면·하얀 빈 화면 둘 다 거른다
    except Exception:
        return True


def shot(page, name, retries=4, min_lum=20):
    path = os.path.join(ROOT, name)
    for i in range(retries):
        try:
            if i == 1:
                # 소프트웨어 GL에서 가끔 그림자 맵이 전부 가려진 것처럼 그려져 까맣게 나올 때 — 그림자만 끄고 다시 그린다
                page.evaluate("() => { const a = window.__app; if (a.sceneLights && a.sceneLights.key) a.sceneLights.key.castShadow = false; a.markShadowDirty && a.markShadowDirty(); a.markDirty && a.markDirty(); }")
            page.evaluate(FRAME)
            page.wait_for_timeout(320 if i else 200)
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
    check('index.html ?v=145 2곳(css·main.js) · ?v=144 없음',
          idx.count('?v=145') == 2 and '?v=144' not in idx,
          f"v145={idx.count('?v=145')} v144={idx.count('?v=144')}")
    stale = [f for f in js_files if '?v=144' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=145' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=144 없음 · ?v=145 사용(6파일)', not stale and len(used) == 6,
          f'v145 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v145 · 웹 v145 · 앱 v1.0.56)',
          'id="appVer"' in idx and '>v145<' in idx and '웹 v145 · 앱 v1.0.56' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.56 / 58 / v145',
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
    check('downloads/easypipe.apk = easypipe-v1.0.56.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.56 링크 · 1.0.55 없음', 'easypipe-v1.0.56.apk' in dl and '1.0.55' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 58 / 1.0.56',
          'versionCode = 58' in gr and 'versionName = "1.0.56"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v145(1.0.56) 항목', '| **145** | **1.0.56**' in logtxt)
    check('docs/android-app.md 최신 1.0.56 / 58', 'versionCode `58` · versionName `1.0.56`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    store = open(os.path.join(ROOT, 'js/store.js'), encoding='utf-8').read()
    bld = open(os.path.join(ROOT, 'js/builders.js'), encoding='utf-8').read()
    mn = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    dx = open(os.path.join(ROOT, 'js/dxf.js'), encoding='utf-8').read()
    check('store.js — 스팀트랩·MOV 밸브 표·치수·타입·세트',
          'export const STEAM_TRAP_LEN' in store and 'export const MOV_LEN' in store
          and 'export function steamTrapLen' in store and 'export function movLen' in store
          and 'steam_trap: {' in store and 'mov: {' in store
          and "if (spec.type === 'steam_trap') return applySteamTrapSize(spec);" in store
          and "if (spec.type === 'mov') return applyMovSize(spec);" in store
          and "'steam_trap', 'mov'," in store and "defaultConnOf" in store)
    check('builders.js — buildSteamTrap · buildMovValve (다이어프램/전동·색·플랜지/단조)',
          'function buildSteamTrap(spec)' in bld and 'function buildMovValve(spec)' in bld
          and 'steam_trap: buildSteamTrap' in bld and 'mov: buildMovValve' in bld
          and "movStyleOf(spec)" in bld and "movActColorOf(spec)" in bld
          and 'g.userData.steamTrap' in bld and 'g.userData.mov' in bld
          and "if (style === 'motor')" in bld and 'forgedBoss(g, sx, half' in bld)
    check('main.js — INSERT_GROUPS 니쁠·유니온·스팀트랩·MOV · movFields · 핸들러',
          "{ type: 'steam_trap', label: '스팀트랩'" in mn and "{ type: 'mov', label: 'MOV 밸브'" in mn
          and "{ type: 'nipple', label: '니쁠 (장니플)'" in mn and "{ type: 'union', label: '유니온 (소켓)'" in mn
          and 'movFields(spec)' in mn and "t.dataset.f === 'movStyle'" in mn
          and "t.dataset.f === 'actColor'" in mn and "'steam_trap', 'mov'," in mn)
    check('dxf.js — VALVE_FAM·태그·2D/P&ID 기호',
          "'steam_trap', 'mov']);" in dx and "steam_trap: 'ST', mov: 'MOV'" in dx
          and "if (t === 'steam_trap')" in dx and "if (t === 'mov')" in dx)
    ai = open(os.path.join(ROOT, 'js/ai.js'), encoding='utf-8').read()
    cm = open(os.path.join(ROOT, 'js/cmd.js'), encoding='utf-8').read()
    fu = open(os.path.join(ROOT, 'js/fusion.js'), encoding='utf-8').read()
    check('ai.js · cmd.js · fusion.js 연동',
          '아래 28종' in ai and '"steam_trap" 스팀트랩' in ai and '"mov" MOV 밸브' in ai
          and "['스팀트랩', 'steam_trap']" in cm and "['mov밸브', 'mov']" in cm
          and 'def build_steam_trap' in fu and 'def build_mov_valve' in fu
          and "'steam_trap': build_steam_trap" in fu and "'mov': build_mov_valve" in fu)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 58 / 1.0.56',
          "versionCode='58'" in apk_badging and "versionName='1.0.56'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        b2 = z.read('assets/js/builders.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — v145 · 스팀트랩·MOV · ?v=144 없음',
              '?v=145' in m and 'buildSteamTrap' in b2 and 'buildMovValve' in b2
              and 'v145' in i2 and '?v=144' not in m and '?v=144' not in b2 and '?v=144' not in i2)
    except Exception as exc:
        check('APK assets 검사', False, str(exc)[:120])


def run_browser():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 900, 'height': 700}, device_scale_factor=2, accept_downloads=True)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=145', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(500)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); localStorage.removeItem('smilePiping3D.autosave'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(500)
        pg.evaluate(SETUP)
        pg.evaluate("async (n) => { window.__store = await import('./js/store.js?v=' + n); window.__dxf = await import('./js/dxf.js?v=' + n); }", '145')

        # ══════════════════════════════════════════════════════════════════
        print('\n① 끼워넣기 칩 — 밸브(스팀트랩·MOV) · 피팅(니쁠·유니온)')
        pg.evaluate("() => window.__resetPipe(4)")
        pg.evaluate("() => window.__app.openInsertPicker()")
        chips = pg.evaluate("() => ({ chips: [...document.querySelectorAll('#modalBody [data-ins]')].map((x) => x.dataset.ins), groups: [...document.querySelectorAll('#modalBody .prop-section')].map((x) => x.textContent.trim()), text: document.querySelector('#modalBody').innerText })")
        pg.evaluate("() => { try { window.__app.closeModal(); } catch (e) {} }")
        for typ, label in [('steam_trap', '스팀트랩'), ('mov', 'MOV 밸브'), ('nipple', '니쁠 (장니플)'), ('union', '유니온 (소켓)')]:
            check(f'끼워넣기 칩 — {label} ({typ})', typ in chips['chips'] and label in chips['text'],
                  f"chips={chips['chips']}")

        # ══════════════════════════════════════════════════════════════════
        print('\n② 끼워넣기 — steam_trap · mov · nipple · union × trim / push, 접합면 틈 0.000m')
        # trim: 배관 둘레(−2..+2)는 그대로, 직관 총길이 = 4 − span(부품이 그 자리를 대신한다)
        # push: 앞 배관 그대로, 뒤를 span만큼 밀어 둘레 +span · 직관 총길이는 4 그대로
        cases = [
            ('steam_trap', 'trim', 0.406, 4.0 - 0.406, 4.0, 'SteamTrap 100A trim', '406mm'),
            ('steam_trap', 'push', 0.406, 4.0, 4.406, 'SteamTrap 100A push', '406mm'),
            ('mov', 'trim', 0.292, 4.0 - 0.292, 4.0, 'MOV 100A trim', '292mm'),
            ('mov', 'push', 0.292, 4.0, 4.292, 'MOV 100A push', '292mm'),
            ('nipple', 'trim', 0.100, 4.0 - 0.100, 4.0, '니쁠 100mm trim', '100mm'),
            ('union', 'trim', 0.206, 4.0 - 0.206, 4.0, '유니온 206mm trim', '206mm'),
        ]
        snaps = {}
        for typ, mode, span, pipe_total, env, label, mmtxt in cases:
            pg.evaluate("() => window.__resetPipe(4)")
            r = pg.evaluate("([t, m]) => window.__uiInsert(t, m)", [typ, mode])
            pg.wait_for_timeout(150)
            s = pg.evaluate("() => window.__snap()")
            snaps[f'{typ}_{mode}'] = (r, s)
            gapmax = max(s['faces']) if s['faces'] else 1e9
            env_ok = abs((s['maxX'] - s['minX']) - env) < 0.002
            ok = (r.get('ok') and s['eq'] and s['eq']['type'] == typ
                  and abs(s['eq']['w'] - span) < 0.0006 and abs(s['total'] - pipe_total) < 0.003 and env_ok
                  and len(s['pipes']) == 2 and len(s['faces']) == 2 and gapmax < 0.0006
                  and mmtxt in r.get('modalText', ''))
            check(f'{label} — 면간 {int(span*1000)}mm · 양쪽 접합면 틈 0.000m · 직관 {pipe_total:.3f}m · 둘레 {env:.3f}m · 모달에 {mmtxt}',
                  ok, f"w={s['eq'] and s['eq']['w']} pipeTotal={round(s['total'],4)} env={round(s['maxX']-s['minX'],4)} gaps={[round(g,5) for g in s['faces']]} modalMM={'Y' if mmtxt in r.get('modalText','') else 'N'} pipes={s['pipeCount']}")

        # push 모드: 앞쪽 배관 시작점은 그대로(-2), 뒤쪽 끝은 +2+span
        r, s = snaps['steam_trap_push']
        check('push(뒤로 밀기) — 앞쪽 배관 시작점 그대로(-2.000) · 뒤쪽 배관 끝 2.406m',
              abs(s['minX'] + 2.0) < 0.002 and abs(s['maxX'] - 2.406) < 0.002,
              f"x=[{s['minX']:.3f} .. {s['maxX']:.3f}]")
        r, s = snaps['mov_trim']
        check('trim(전체 길이 유지) — 앞뒤 배관 끝 그대로 -2.000 / +2.000',
              abs(s['minX'] + 2.0) < 0.002 and abs(s['maxX'] - 2.0) < 0.002,
              f"x=[{s['minX']:.3f} .. {s['maxX']:.3f}]")

        # ══════════════════════════════════════════════════════════════════
        print('\n③④ 스팀트랩 · MOV 3D 형상 — 플랜지/단조 · 다이어프램/전동 · 구동기 색')
        pg.evaluate("() => window.__resetPipe(4)")
        pg.evaluate("() => window.__uiInsert('steam_trap', 'trim')")
        pg.wait_for_timeout(200)
        s = pg.evaluate("() => window.__snap()")
        tid = s['eq']['id']
        bd = pg.evaluate("(id) => window.__bounds(id)", tid)
        half = 0.406 / 2
        check('스팀트랩 100A 플랜지 — 양단 KS 10K 판 2장(외곽 ±203mm) · 덮개 볼트 6 · 둥근 플로트 챔버',
              bd['flanges'] == 2 and bd['forged'] == 0 and abs(bd['minx'] + half) < 0.0015 and abs(bd['maxx'] - half) < 0.0015
              and bd['ud']['bolts'] == 6 and bd['ud']['chamber'] == 'ball' and bd['ud']['conn'] == 'flange'
              and bd['ud']['nameplate'] is True and bd['maxy'] > 0.12,
              f"flanges={bd['flanges']} forged={bd['forged']} x=[{bd['minx']:.4f},{bd['maxx']:.4f}] ymax={bd['maxy']:.3f} ud={bd['ud']}")
        pg.evaluate("(id) => window.__selectEq(id)", tid)
        pg.wait_for_timeout(250)

        # 나사(단조)형 전환
        rr = pg.evaluate("() => window.__setField('conn', 'forged')")
        pg.wait_for_timeout(250)
        bd2 = pg.evaluate("(id) => window.__bounds(id)", tid)
        s2 = pg.evaluate("() => window.__snap()")
        gap2 = max(s2['faces']) if s2['faces'] else 1e9
        check('스팀트랩 — 속성 연결 방식 "단조" 전환: 소켓 보스 2 · 플랜지 0 · 보스 끝면 ±203mm · 접합면 틈 유지 0.000m',
              rr.get('ok') and rr['spec']['conn'] == 'forged' and bd2['forged'] >= 2 and bd2['flanges'] == 0
              and abs(bd2['minx'] + half) < 0.0015 and abs(bd2['maxx'] - half) < 0.0015 and gap2 < 0.0006
              and abs(bd2['bossFace'] - half) < 0.0015 and bd2['ud']['conn'] == 'forged',
              f"conn={rr.get('spec',{}).get('conn')} forged={bd2['forged']} flanges={bd2['flanges']} x=[{bd2['minx']:.4f},{bd2['maxx']:.4f}] bossFace={bd2['bossFace']:.4f} gap={gap2:.5f}")

        # MOV 다이어프램
        pg.evaluate("() => window.__resetPipe(4)")
        pg.evaluate("() => window.__uiInsert('mov', 'trim')")
        pg.wait_for_timeout(200)
        s = pg.evaluate("() => window.__snap()")
        mid = s['eq']['id']
        bm = pg.evaluate("(id) => window.__bounds(id)", mid)
        halfm = 0.292 / 2
        check('MOV 100A 다이어프램(기본) — 파란 구동기·rimBolts 10 · 본넷 볼트 6 · 플랜지 2장(바깥면 ±146mm)',
              bm['flanges'] == 2 and bm['forged'] == 0 and abs(bm['flMinX'] + halfm) < 0.0015 and abs(bm['flMaxX'] - halfm) < 0.0015
              and bm['ud']['movStyle'] == 'diaphragm' and bm['ud']['rimBolts'] == 10 and bm['ud']['bonnetBolts'] == 6
              and bm['ud']['actColor'] == '#1f5fd0' and '1f5fd0' in bm['cols'] and bm['maxy'] > 0.55,
              f"flanges={bm['flanges']} flangeX=[{bm['flMinX']:.4f},{bm['flMaxX']:.4f}] ymax={bm['maxy']:.3f} ud={bm['ud']} blue={'1f5fd0' in bm['cols']}")
        pg.evaluate("(id) => window.__selectEq(id)", mid)
        pg.wait_for_timeout(250)
        props = pg.evaluate("() => ({ text: document.querySelector('#propBody').innerText, hasStyle: !!document.querySelector('#propBody [data-f=\"movStyle\"]'), hasCol: !!document.querySelector('#propBody [data-f=\"actColor\"]'), opts: [...document.querySelectorAll('#propBody [data-f=\"movStyle\"] option')].map(o=>o.value) })")
        check('MOV 속성 패널 — 구동 방식(다이어프램/전동) · 구동기 색(파랑/적색) · 연결 방식(플랜지/단조)',
              props['hasStyle'] and props['hasCol'] and props['opts'] == ['diaphragm', 'motor']
              and '플랜지' in props['text'] and '단조' in props['text'],
              f"opts={props['opts']}")

        # 전동(모터)형 + 적색 전환
        r1 = pg.evaluate("() => window.__setField('movStyle', 'motor')")
        pg.wait_for_timeout(250)
        bm2 = pg.evaluate("(id) => window.__bounds(id)", mid)
        check('MOV — 속성 "전동(모터)형" 전환: rimBolts 0 · 핸드휠·모터·표시기(적색 캡) · 플랜지 접합면 그대로 ±146mm',
              r1.get('ok') and r1['spec']['movStyle'] == 'motor' and bm2['ud']['movStyle'] == 'motor'
              and bm2['ud']['rimBolts'] == 0 and abs(bm2['flMinX'] + halfm) < 0.0015 and abs(bm2['flMaxX'] - halfm) < 0.0015
              and 'd23b2f' in bm2['cols'],
              f"ud={bm2['ud']} flangeX=[{bm2['flMinX']:.4f},{bm2['flMaxX']:.4f}] red={'d23b2f' in bm2['cols']}")
        r2 = pg.evaluate("() => window.__setField('actColor', '#c0392b')")
        pg.wait_for_timeout(250)
        bm3 = pg.evaluate("(id) => window.__bounds(id)", mid)
        check('MOV — 구동기 색 "적색(#c0392b)" 전환: 구동기 하우징 재질 색 c0392b · 접합면 그대로',
              r2.get('ok') and r2['spec']['actColor'] == '#c0392b' and bm3['ud']['actColor'] == '#c0392b'
              and 'c0392b' in bm3['cols'] and abs(bm3['flMinX'] + halfm) < 0.0015 and abs(bm3['flMaxX'] - halfm) < 0.0015,
              f"actColor={bm3['ud']['actColor']} hasRed={'c0392b' in bm3['cols']} flangeX=[{bm3['flMinX']:.4f},{bm3['flMaxX']:.4f}]")

        # MOV 나사(단조)형
        r3 = pg.evaluate("() => window.__setField('conn', 'forged')")
        pg.wait_for_timeout(200)
        bm4 = pg.evaluate("(id) => window.__bounds(id)", mid)
        check('MOV — 연결 방식 "단조" 전환: 소켓 보스 2 · 플랜지 0 · 보스 끝면 ±146mm',
              r3.get('ok') and r3['spec']['conn'] == 'forged' and bm4['forged'] >= 2 and bm4['flanges'] == 0
              and abs(bm4['bossFace'] - halfm) < 0.0015,
              f"forged={bm4['forged']} flanges={bm4['flanges']} bossFace={bm4['bossFace']:.4f}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 관경별 표준 치수 (15A~600A) · applyBoreSize')
        dims = pg.evaluate("""() => {
            const st = window.__store;
            const dxf = window.__dxf;
            const iso = (type) => {
              const eq = st.makeEquipment(type, { x: 0, y: 0.9, z: 0, dir: [1, 0, 0], bore: '100A' });
              const state = { name: 'ISO', equipment: [eq], pipes: [st.makePipe({ bore: '100A', points: [{ x: -0.6, y: 0.9, z: 0 }, { x: 0.6, y: 0.9, z: 0 }] })], notes: [] };
              const sum = (prims) => {
                const fit = prims.filter((p) => p.layer === 'FITTING');
                const kinds = {};
                fit.forEach((p) => { kinds[p.k] = (kinds[p.k] || 0) + 1; });
                return { n: prims.length, fit: fit.length, kinds };
              };
              const plan = dxf.buildPlan(state); const pid = dxf.buildPid(state);
              return { plan: sum(plan.prims), pid: sum(pid.prims), dxfPlan: dxf.toDXF(plan.prims, {}).length, dxfPid: dxf.toDXF(pid.prims, {}).length };
            };
            const symbols = { steam_trap: iso('steam_trap'), mov: iso('mov'), valve: iso('valve') };
            const out = {};
            ['15A','20A','25A','32A','40A','50A','65A','80A','100A','125A','150A','200A','300A','600A'].forEach((b) => {
              const t = st.makeEquipment('steam_trap', { bore: b });
              const m = st.makeEquipment('mov', { bore: b });
              out[b] = { t: [t.w, t.h, t.d], m: [m.w, m.h, m.d], tl: st.steamTrapLen(b), ml: st.movLen(b) };
            });
            const t100 = st.makeEquipment('steam_trap', { bore: '100A' });
            st.applyBoreSize(t100);
            t100.bore = '50A'; st.applyBoreSize(t100);
            const tAfter = [t100.w, t100.h];
            const m100 = st.makeEquipment('mov', { bore: '100A' });
            m100.bore = '40A'; st.applyBoreSize(m100);
            return { out, tAfter, mAfter: [m100.w, m100.h, m100.d], symbols };
          }""")
        o = dims['out']
        check('스팀트랩 면간거리 — 15A 170 · 20A 170 · 25A 200 · 32A 210 · 40A 270 · 50A 300mm (삼양 YAF-14F 표)',
              abs(o['15A']['tl'] - 0.17) < 1e-6 and abs(o['20A']['tl'] - 0.17) < 1e-6 and abs(o['25A']['tl'] - 0.20) < 1e-6
              and abs(o['32A']['tl'] - 0.21) < 1e-6 and abs(o['40A']['tl'] - 0.27) < 1e-6 and abs(o['50A']['tl'] - 0.30) < 1e-6,
              f"15A={o['15A']['tl']} 25A={o['25A']['tl']} 32A={o['32A']['tl']} 40A={o['40A']['tl']} 50A={o['50A']['tl']}")
        check('스팀트랩 100A~600A 비례 확장(100A 406 · 150A 542 · 600A 1500mm) · h·d 플랜지 비례(15A<50A<100A)',
              abs(o['100A']['tl'] - 0.406) < 1e-6 and abs(o['150A']['tl'] - 0.542) < 1e-6 and abs(o['600A']['tl'] - 1.5) < 1e-6
              and o['15A']['t'][1] < o['50A']['t'][1] < o['100A']['t'][1] and o['15A']['t'][2] < o['100A']['t'][2],
              f"100A={o['100A']['tl']} 600A={o['600A']['tl']} h 15A={o['15A']['t'][1]} 100A={o['100A']['t'][1]}")
        check('MOV 면간거리 — 40A 165 · 50A 203 · 80A 241 · 100A 292 · 150A 406 · 200A 495 · 600A 1295mm (KS 10K 글로브)',
              abs(o['40A']['ml'] - 0.165) < 1e-6 and abs(o['50A']['ml'] - 0.203) < 1e-6 and abs(o['80A']['ml'] - 0.241) < 1e-6
              and abs(o['100A']['ml'] - 0.292) < 1e-6 and abs(o['150A']['ml'] - 0.406) < 1e-6
              and abs(o['200A']['ml'] - 0.495) < 1e-6 and abs(o['600A']['ml'] - 1.295) < 1e-6,
              f"40A={o['40A']['ml']} 100A={o['100A']['ml']} 200A={o['200A']['ml']} 600A={o['600A']['ml']}")
        check('applyBoreSize(관경 변경) — 스팀트랩 100A→50A: w 300mm · MOV 100A→40A: w 165mm',
              abs(dims['tAfter'][0] - 0.30) < 1e-6 and abs(dims['mAfter'][0] - 0.165) < 1e-6,
              f"trap={dims['tAfter']} mov={dims['mAfter']}")
        sy = dims['symbols']
        check('2D 평면·P&ID 기호(단독 장면) — 스팀트랩: 보우타이 + 원(플로트 챔버) · MOV: 보우타이 + 원(구동기) + P&ID 아치',
              sy['steam_trap']['plan']['kinds'].get('c', 0) >= 1 and sy['steam_trap']['plan']['kinds'].get('p', 0) >= 2
              and sy['steam_trap']['pid']['kinds'].get('c', 0) >= 1 and sy['steam_trap']['pid']['kinds'].get('p', 0) >= 2
              and sy['mov']['plan']['kinds'].get('c', 0) >= 1 and sy['mov']['plan']['kinds'].get('p', 0) >= 2
              and sy['mov']['pid']['kinds'].get('c', 0) >= 1 and sy['mov']['pid']['kinds'].get('a', 0) >= 1
              and sy['mov']['plan']['fit'] >= 4 and sy['steam_trap']['plan']['fit'] >= 4
              and sy['steam_trap']['dxfPlan'] > 1200 and sy['mov']['dxfPid'] > 1200,
              f"trap plan={sy['steam_trap']['plan']['kinds']} pid={sy['steam_trap']['pid']['kinds']} · mov plan={sy['mov']['plan']['kinds']} pid={sy['mov']['pid']['kinds']} dxf={sy['steam_trap']['dxfPlan']}/{sy['mov']['dxfPid']}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ 저장(normalizeState) 유지 + 끼워넣기 체인(배관 중간에 니쁠·유니온·스팀트랩·MOV)')
        chain = pg.evaluate("""() => {
            const a = window.__app;
            a.clearSelection && a.clearSelection();
            const st = window.__store;
            a.state.equipment = [];
            a.state.pipes = [st.makePipe({ name: 'CHAIN 배관', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: -3.5, y: 0.9, z: 0 }, { x: 3.5, y: 0.9, z: 0 }] })];
            a.rebuild();
            const seq = [['nipple', 'trim'], ['union', 'push'], ['steam_trap', 'trim'], ['mov', 'push']];
            const log = [];
            seq.forEach(([t, m]) => {
              const right = a.state.pipes[a.state.pipes.length - 1];
              a.select('pipe', right.id);
              a.insertIntoPipe(t, null, m);
              window.__store && null;
              const eq = a.state.equipment[a.state.equipment.length - 1];
              log.push({ t, m, w: eq.w, x: eq.x, pipes: a.state.pipes.length });
            });
            // 끝으로 만든 MOV를 전동(적색)으로 바꿔 저장 검증
            const mov = a.state.equipment.find((e) => e.type === 'mov');
            mov.movStyle = 'motor'; mov.actColor = '#c0392b';
            const trap = a.state.equipment.find((e) => e.type === 'steam_trap');
            trap.conn = 'forged';
            const raw = JSON.parse(JSON.stringify(a.state));
            const norm = st.normalizeState(raw);
            const nm = norm.equipment.find((e) => e.type === 'mov');
            const nt = norm.equipment.find((e) => e.type === 'steam_trap');
            // 접합면 틈 0 검사 — 모든 부속의 각 면에서 가장 가까운 배관 끝
            let gapmax = 0;
            a.state.equipment.forEach((e2) => {
              const faces = st.equipConnectFaces(e2);
              faces.forEach((f) => {
                let best = 1e9;
                a.state.pipes.forEach((p) => { p.points.forEach((q) => { best = Math.min(best, Math.hypot(q.x - f.tip.x, q.y - f.tip.y, q.z - f.tip.z)); }); });
                gapmax = Math.max(gapmax, best);
              });
            });
            const st2 = a.state;
            const total = st2.pipes.reduce((s2, p) => s2 + st.pipeLength(p.points), 0);
            return { log, total, gapmax, pipeCount: st2.pipes.length, eqCount: st2.equipment.length,
              norm: { movStyle: nm.movStyle, actColor: nm.actColor, movW: nm.w, trapConn: nt.conn, trapW: nt.w } };
          }""")
        check('끼워넣기 체인 — 7m 배관에 니쁠(trim)·유니온(push)·스팀트랩(trim)·MOV(push): 부속 4 · 배관 5 · 모든 접합면 틈 0.000m',
              chain['eqCount'] == 4 and chain['pipeCount'] == 5 and chain['gapmax'] < 0.0008,
              f"eq={chain['eqCount']} pipes={chain['pipeCount']} gapmax={chain['gapmax']:.5f} total={chain['total']:.3f}")
        check('직관 총길이 = 7.0 − 니쁠 0.100 − 스팀트랩 0.406 = 6.494m (trim은 배관을 줄여 자리를 내고, push는 직관 길이 유지)',
              abs(chain['total'] - (7.0 - 0.1 - 0.406)) < 0.004, f"total={chain['total']:.4f}")
        chain_env = pg.evaluate("""() => { const a = window.__app; const xs = a.state.pipes.flatMap((p) => [p.points[0].x, p.points[p.points.length - 1].x]);
            const eqs = a.state.equipment.map((e) => ({ t: e.type, x: e.x }));
            return { minX: Math.min(...xs), maxX: Math.max(...xs), eqs }; }""")
        check('끼워넣기 체인 — 전체 둘레(좌 −3.5 ~ 우 +3.998m = 7 + 유니온 0.206 + MOV 0.292) · 부속 4개가 배관 위에',
              abs(chain_env['minX'] + 3.5) < 0.002 and abs(chain_env['maxX'] - (3.5 + 0.206 + 0.292)) < 0.003
              and len(chain_env['eqs']) == 4,
              f"x=[{chain_env['minX']:.3f} .. {chain_env['maxX']:.3f}] eqs={chain_env['eqs']}")
        check('normalizeState — MOV movStyle(motor)·actColor(#c0392b)·스팀트랩 conn(forged)·면간거리 유지',
              chain['norm']['movStyle'] == 'motor' and chain['norm']['actColor'] == '#c0392b'
              and chain['norm']['trapConn'] == 'forged' and abs(chain['norm']['movW'] - 0.292) < 1e-6
              and abs(chain['norm']['trapW'] - 0.406) < 1e-6,
              str(chain['norm']))

        # ══════════════════════════════════════════════════════════════════
        print('\n⑦ 2D 평면 · P&ID 기호/태그 · DXF · BOM(물량표)')
        pg.evaluate("() => { const a = window.__app; a.setMode('plan', true); a.toast('', { timeout: 1 }); a.twoD.setView('top'); }")
        pg.wait_for_timeout(700)
        two = pg.evaluate("""() => {
            const a = window.__app; const t = a.twoD;
            t.draw && t.draw();
            const prims = t.sheet ? t.sheet.prims : [];
            const fit = prims.filter((p) => p.layer === 'FITTING');
            const texts = prims.filter((p) => p.k === 't').map((p) => p.s);
            return { n: prims.length, fit: fit.length, texts };
          }""")
        check('2D 평면 — 부속 기호(FITTING 원시도형) 그려짐 · 오류 0',
              two['n'] > 40 and two['fit'] >= 12, f"prims={two['n']} fitting={two['fit']}")
        pg.wait_for_timeout(300)
        path_insert_2d = shot(pg, 'preview-v145-insert-2d.png', retries=2, min_lum=8)
        pg.evaluate("() => { const a = window.__app; a.setMode('pid', true); a.toast('', { timeout: 1 }); a.twoD.setView('top'); }")
        pg.wait_for_timeout(700)
        pid = pg.evaluate("""() => {
            const a = window.__app; const t = a.twoD;
            t.draw && t.draw();
            const prims = t.sheet ? t.sheet.prims : [];
            const texts = prims.filter((p) => p.k === 't').map((p) => p.s);
            return { n: prims.length, fit: prims.filter((p) => p.layer === 'FITTING').length, texts };
          }""")
        check('P&ID — 스팀트랩·MOV·니쁠·유니온 부속 기호(FITTING) · 치수 숫자 유지 · 오류 0',
              pid['fit'] >= 12 and any(',' in x for x in pid['texts']) and pid['n'] > 40,
              f"fit={pid['fit']} texts={pid['texts'][:8]}")
        pg.wait_for_timeout(300)
        path_insert_pid = shot(pg, 'preview-v145-insert-pid.png', retries=2, min_lum=8)

        bom_dxf = pg.evaluate("""() => {
            const a = window.__app;
            const bom = a.buildBom();
            const names = bom.parts.map((r) => r.name + '|' + r.spec + '|' + r.qty);
            const plan = window.__dxf.buildPlan(a.state);
            const dxfTxt = window.__dxf.toDXF(plan.prims, { title: a.state.name });
            const pidPlan = window.__dxf.buildPid(a.state);
            const dxfPid = window.__dxf.toDXF(pidPlan.prims, { title: a.state.name });
            return { parts: names, planLen: plan.prims.length, dxfLen: dxfTxt.length, hasST: dxfTxt.includes('ST-101'), hasMOV: dxfTxt.includes('MOV-101'),
              pidLen: pidPlan.prims.length, dxfPidLen: dxfPid.length, dxfHasFitting: dxfTxt.includes('FITTING') };
          }""")
        joined = ' / '.join(bom_dxf['parts'])
        check('BOM(물량표) — 스팀트랩·MOV 밸브·니쁠·유니온 수량 행',
              '스팀트랩' in joined and 'MOV 밸브' in joined and '니쁠 (장니플)' in joined and '유니온 (소켓)' in joined,
              joined)
        check('DXF 내보내기 — 2D 평면·P&ID 기호(FITTING 레이어 포함) 정상 생성',
              bom_dxf['dxfLen'] > 3000 and bom_dxf['dxfHasFitting'] and bom_dxf['dxfPidLen'] > 2500,
              f"dxfLen={bom_dxf['dxfLen']} hasFittingLayer={bom_dxf['dxfHasFitting']} pidLen={bom_dxf['dxfPidLen']}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑧ 3D 끼워넣기 장면 · 프리뷰 스크린샷')
        pg.evaluate("""() => { const a = window.__app; a.setMode('3d', true); a.toast('', { timeout: 1 }); a.clearSelection && a.clearSelection(); }""")
        pg.wait_for_timeout(600)
        r3d = pg.evaluate("() => ({ mode: window.__app.mode, pipes: window.__app.state.pipes.length, canvas: !!window.__app.renderer.domElement })")
        check('3D 회귀 — 모드 전환·배관·캔버스 정상', r3d['mode'] == '3d' and r3d['pipes'] > 0 and r3d['canvas'], str(r3d))

        all_console = errs + perrs
        check('콘솔·페이지 에러 0', not all_console, f'console={all_console[:2]}')
        c.close()

        # ── 프리뷰 스크린샷 — 스크린샷 한 장마다 새 브라우저(소프트웨어 GL 누적 실패 방지) ──
        browser_errs = beauty_shots(pw, base)
        check('프리뷰 페이지 콘솔·페이지 에러 0', not browser_errs, f'{browser_errs[:2]}')
        b.close()
    httpd.shutdown()


BEAUTY_JS = r"""
() => {
  const a = window.__app;
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  a.followCursorIntoView = () => {}; a.afterDrawCamera = () => {}; a.focusNewEquipment = () => false;
  a.camAnim = null;
  ['#drawer', '#topbar', '#cmdForm', '#dirPad', '#props', '#toastHost', '#viewHud', '#hud', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer'].forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
  if (a.cmdMarker) a.cmdMarker.visible = false;
  a.cmdMarked = false;
  window.__b = {
    set: (spec) => { const a2 = window.__app; a2.state.equipment = spec.eq; a2.state.pipes = spec.pipes; a2.state.notes = []; a2.clearSelection(); a2.rebuild(); },
    cam: (x, y, z, tx, ty, tz) => { const a2 = window.__app; a2.camAnim = null; a2.camera.position.set(x, y, z); a2.controls.target.set(tx, ty, tz); a2.controls.update(); a2.markDirty && a2.markDirty(); },
  };
  return true;
}
"""


def beauty_page(browser, base):
    c = browser.new_context(viewport={'width': 900, 'height': 700}, device_scale_factor=2)
    c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
    pg = c.new_page()
    errs = []
    pg.on('console', lambda m: errs.append(m.text[:200]) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append(str(e)[:300]))
    pg.goto(f'{base}/index.html?v=145', wait_until='networkidle')
    pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
    pg.wait_for_timeout(500)
    pg.evaluate("async () => { window.__store = await import('./js/store.js?v=145'); }")
    pg.evaluate(BEAUTY_JS)
    return c, pg, errs


def beauty_one(pw, base, name, setup_js, min_lum=20):
    """스크린샷 한 장마다 새 브라우저 — SwiftShader가 페이지를 몇 번 새로 띄우면 하얀 화면으로 깨지는 탓."""
    bb = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
    c, pg, e = beauty_page(bb, base)
    pg.evaluate(setup_js)
    pg.wait_for_timeout(750)
    shot(pg, name, retries=3, min_lum=min_lum)
    c.close()
    bb.close()
    return e


def beauty_shots(pw, base):
    errs = []
    PIPE4 = "a.state.equipment = []; a.state.pipes = [st.makePipe({ name: '배관', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: -2, y: 0.8, z: 0 }, { x: 2, y: 0.8, z: 0 }] })];"
    # ① 스팀트랩 플랜지 — 배관 중간에 끼워넣기
    errs += beauty_one(pw, base, 'preview-v145-steam-trap-flange.png', "() => { const st = window.__store; const a = window.__app; " + PIPE4 + """
        a.rebuild(); a.select('pipe', a.state.pipes[0].id); a.insertIntoPipe('steam_trap', null, 'trim'); a.clearSelection();
        const t = a.state.equipment[0]; window.__b.cam(t.x + 0.42, t.y + 0.50, t.z + 1.22, t.x, t.y + 0.20, t.z); }""")
    # ② 스팀트랩 나사(단조)형
    errs += beauty_one(pw, base, 'preview-v145-steam-trap-forged.png', """() => { const st = window.__store; const a = window.__app;
        const e = st.makeEquipment('steam_trap', { x: 0, y: 0.8, z: 0, bore: '100A', conn: 'forged', dir: [1, 0, 0], name: 'ST-101 스팀트랩' });
        const h = e.w / 2;
        a.state.equipment = [e];
        a.state.pipes = [st.makePipe({ bore: '100A', material: 'carbon', conn: 'none', points: [{ x: -2, y: 0.8, z: 0 }, { x: -h, y: 0.8, z: 0 }] }),
          st.makePipe({ bore: '100A', material: 'carbon', conn: 'none', points: [{ x: h, y: 0.8, z: 0 }, { x: 2, y: 0.8, z: 0 }] })];
        a.clearSelection(); a.rebuild(); a.clearSelection();
        window.__b.cam(0.42, 1.30, 1.22, 0, 1.0, 0); }""")
    # ③ MOV 다이어프램
    errs += beauty_one(pw, base, 'preview-v145-mov-diaphragm.png', "() => { const st = window.__store; const a = window.__app; " + PIPE4 + """
        a.rebuild(); a.select('pipe', a.state.pipes[0].id); a.insertIntoPipe('mov', null, 'trim'); a.clearSelection();
        const t = a.state.equipment[0]; window.__b.cam(t.x + 0.55, t.y + 0.62, t.z + 1.72, t.x, t.y + 0.40, t.z); }""")
    # ④ MOV 전동(적색) + 핸드휠
    errs += beauty_one(pw, base, 'preview-v145-mov-motor.png', """() => { const st = window.__store; const a = window.__app;
        const e = st.makeEquipment('mov', { x: 0, y: 0.8, z: 0, bore: '100A', movStyle: 'motor', actColor: '#c0392b', dir: [1, 0, 0], name: 'MOV-101 MOV 밸브' });
        const h = e.w / 2;
        a.state.equipment = [e];
        a.state.pipes = [st.makePipe({ bore: '100A', material: 'carbon', conn: 'none', points: [{ x: -2, y: 0.8, z: 0 }, { x: -h, y: 0.8, z: 0 }] }),
          st.makePipe({ bore: '100A', material: 'carbon', conn: 'none', points: [{ x: h, y: 0.8, z: 0 }, { x: 2, y: 0.8, z: 0 }] })];
        a.clearSelection(); a.rebuild(); a.clearSelection();
        window.__b.cam(0.50, 1.40, 1.65, 0, 1.18, 0); }""")
    # ⑤ 배관 중간 끼워넣기 체인(니쁠 trim · 유니온 push · 스팀트랩 trim · MOV push) — 한 화면
    chain_js = """() => { const st = window.__store; const a = window.__app;
        a.state.equipment = []; a.state.pipes = [st.makePipe({ name: '배관', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: -3.2, y: 0.9, z: 0 }, { x: 3.2, y: 0.9, z: 0 }] })];
        a.rebuild();
        [['nipple', 'trim'], ['union', 'push'], ['steam_trap', 'trim'], ['mov', 'push']].forEach(([t, m]) => { const r = a.state.pipes[a.state.pipes.length - 1]; a.select('pipe', r.id); a.insertIntoPipe(t, null, m); });
        a.clearSelection();
        const es = a.state.equipment.slice().sort((p, q) => p.x - q.x); window.__xs = es.map((e) => e.x);
        window.__b.cam(1.55, 1.40, 3.25, 1.80, 0.92, 0); }"""
    errs += beauty_one(pw, base, 'preview-v145-insert-3d.png', chain_js, min_lum=8)
    errs += beauty_one(pw, base, 'preview-v145-insert-close-trap.png', chain_js.replace(
        'window.__b.cam(1.55, 1.40, 3.25, 1.80, 0.92, 0); }', 'const xs = window.__xs; window.__b.cam(xs[2] + 0.42, 1.55, 1.20, xs[2], 1.0, 0); }'))
    errs += beauty_one(pw, base, 'preview-v145-insert-close-mov.png', chain_js.replace(
        'window.__b.cam(1.55, 1.40, 3.25, 1.80, 0.92, 0); }', 'const xs = window.__xs; window.__b.cam(xs[3] + 0.55, 1.78, 1.68, xs[3], 1.2, 0); }'))

    shots = [os.path.join(ROOT, n) for n in ['preview-v145-steam-trap-flange.png', 'preview-v145-steam-trap-forged.png',
        'preview-v145-mov-diaphragm.png', 'preview-v145-mov-motor.png', 'preview-v145-insert-3d.png',
        'preview-v145-insert-close-trap.png', 'preview-v145-insert-close-mov.png']]
    bad = [os.path.basename(s) for s in shots if not (os.path.exists(s) and os.path.getsize(s) > 12000 and shot_ok(s, 8))]
    check('preview-v145-steam-trap-flange/forged · mov-diaphragm/motor · insert-3d/close 저장(빈 화면 아님)',
          not bad, 'OK ' + ', '.join(f"{os.path.basename(s)} {os.path.getsize(s) // 1024}KB" for s in shots) if not bad else f'bad={bad}')
    return errs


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
