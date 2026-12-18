#!/usr/bin/env python3
"""이지배관 v138(v1.0.49 · versionCode 51) 검증 — 📐 CAD 보기 모드 & 플랜트 3D 부속 디테일.

  ⓪ 파일: js 13파일 esprima · index `?v=138` 2곳(`?v=137` 0) · js 6파일 `?v=138` · #appVer v138 ·
       version.json 1.0.49/51/v138 · APK 크기·MD5 · AAB 크기 · download.html v1.0.49 · gradle 51/1.0.49 ·
       version-log v138 · docs/android-app.md · 새 코드 표식(setCadView · addCadEdges · addFlangeBoltRing · buildPipeRack)
  ① 📐 CAD 보기 모드 토글 — 밝은 바탕(#f4f6f9) · 밝은 격자 · 외곽선(EdgesGeometry 32°) · 조명/노출 ·
       치수 라벨 가독성(body.cad-view) · 끄면 기존 다크(0d1014) 그대로 · localStorage 저장·새로고침 유지
  ② 🔩 부속 CAD 디테일 — 플랜지 볼트·너트 링(100A 8·50A 4 · 공유 지오메트리 InstancedMesh) ·
       벨로우즈 타이로드(100A 4·50A 2) + 너트 · 압력계 눈금판 텍스처·바늘·니들밸브 핸들 ·
       Y 스트레이너 보닛(캡) 볼트 · 게이트밸브 보닛 볼트 6 · 체크밸브 · 버터플라이 레버·볼트 ·
       끄면 디테일 0(기존 메시 그대로)
  ③ 🏗️ H빔 파이프 랙 — EQUIP_TYPES.rack · 장비 패널 버튼 추가(바닥 y=0) · H빔 기둥 2+가로대+U볼트 2조 ·
       명령 '파이프랙' · 2D·P&ID·DXF·Fusion 내보내기 오류 0
  ④ 회귀 — 자석 스냅 · 15mm 미세 맞춤 · 🧲 맞춤 안내 · 👁️ 이 배관만 보기(큰 장비 유지) ·
       예시 도면 · 2D·P&ID 10보기 · DXF
  ⑤ 스크린샷 — preview-v138-cad-view.png · preview-v138-detail-close.png · preview-v138-dark-toggle.png
  ⑥ 콘솔·페이지 에러 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v138.py
"""
import functools
import hashlib
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8982
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.49'
CODE = 51
WEB = 'v138'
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
  const S = await import('./js/store.js?v=138');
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
  // v138 — 플랜트 3D 풍 쇼케이스: H빔 랙 위 100A 노란 라인(플랜지·벨로우즈·게이트밸브·압력계·Y스트레이너)
  //        + 아래 50A 파란 라인(볼밸브·버터플라이·체크밸브)
  a.__show = () => {
    a.__clear();
    const y1 = 1.70, z1 = 0;
    const p1 = S.makePipe({ name: 'PL-100', bore: '100A', material: 'carbon', color: '#dcc23e',
      points: [{ x: -1.1, y: y1, z: z1 }, { x: 1.1, y: y1, z: z1 }] });
    a.state.pipes.push(p1);
    const rack = S.makeEquipment('rack', { name: 'RK-101', x: 0, y: 0, z: z1, w: 2.4, h: 1.6, d: 0.9 });
    a.state.equipment.push(rack);
    const fl = S.makeEquipment('flange', { name: 'FL-101', x: -0.62, y: y1, z: z1, bore: '100A', dir: [1, 0, 0] });
    a.state.equipment.push(fl);
    const bellows = S.makeEquipment('bellows', { name: 'FJ-101', x: -0.34, y: y1, z: z1, bore: '100A', dir: [1, 0, 0] });
    a.state.equipment.push(bellows);
    const gv = S.makeEquipment('valve', { name: 'GV-101', x: 0.02, y: y1, z: z1, bore: '100A', dir: [1, 0, 0] });
    a.state.equipment.push(gv);
    const gauge = S.makeEquipment('gauge', { name: 'PG-101', x: 0.42, y: y1, z: z1, bore: '100A' });
    S.attachGaugeToPipe(a.state.pipes, gauge);
    a.state.equipment.push(gauge);
    const yv = S.makeEquipment('yvalve', { name: 'YV-101', x: 0.74, y: y1, z: z1, bore: '100A', dir: [1, 0, 0] });
    a.state.equipment.push(yv);
    const y2 = 0.8, z2 = 1.2;
    const p2 = S.makePipe({ name: 'PL-50', bore: '50A', material: 'carbon', color: '#3b82f6',
      points: [{ x: -1.0, y: y2, z: z2 }, { x: 1.0, y: y2, z: z2 }] });
    a.state.pipes.push(p2);
    const bv = S.makeEquipment('ball', { name: 'BV-101', x: -0.5, y: y2, z: z2, bore: '50A', dir: [1, 0, 0] });
    const bf = S.makeEquipment('bfly', { name: 'BF-101', x: -0.15, y: y2, z: z2, bore: '50A', dir: [1, 0, 0] });
    const cv = S.makeEquipment('check', { name: 'CV-101', x: 0.2, y: y2, z: z2, bore: '50A', dir: [1, 0, 0] });
    a.state.equipment.push(bv, bf, cv);
    a.rebuild();
    return { rack: rack.id, flange: fl.id, bellows: bellows.id, valve: gv.id, gauge: gauge.id,
      yvalve: yv.id, ball: bv.id, bfly: bf.id, check: cv.id, p1: p1.id, p2: p2.id };
  };
  // 장비별 서브트리 통계 — 메시·InstancedMesh·볼트 링·디테일 수
  a.__eqStats = (id) => {
    const ch = a.root.children.find((c) => c.userData && c.userData.pick && c.userData.pick.kind === 'equipment' && c.userData.pick.id === id);
    if (!ch) return null;
    const out = { meshes: 0, edges: 0, inst: 0, boltRings: [], detail: 0, dial: null, lever: null,
      bonnet: null, bellows: null, rack: null, geos: [], env: null };
    ch.traverse((o) => {
      if (o.isInstancedMesh) {
        out.inst += 1;
        if (o.userData.flangeBolts) out.boltRings.push(o.userData.flangeBolts);
        out.geos.push(o.geometry.uuid);
      } else if (o.isMesh) {
        out.meshes += 1;
        if (out.env === null && o.material && 'envMapIntensity' in o.material) out.env = o.material.envMapIntensity;
      }
      if (o.isLineSegments && o.userData.cadEdge) out.edges += 1;
      if (o.userData && o.userData.cadDetail) out.detail += 1;
      if (o.userData && o.userData.cadDial) out.dial = o.userData.cadDial;
    });
    const spec = a.state.equipment.find((e) => e.id === id);
    const root = ch;
    if (root.userData.cadLever !== undefined) out.lever = root.userData.cadLever;
    if (root.userData.cadBonnetBolts !== undefined) out.bonnet = root.userData.cadBonnetBolts;
    // 빌더가 붙인 userData.bellows / rack 은 장비 그룹(첫 자식)에 있다
    ch.traverse((o) => {
      if (o.userData && o.userData.bellows && !out.bellows) out.bellows = o.userData.bellows;
      if (o.userData && o.userData.rack && !out.rack) out.rack = o.userData.rack;
    });
    out.type = spec ? spec.type : null;
    return out;
  };
  a.__gaugeInfo = (id) => {
    const ch = a.root.children.find((c) => c.userData && c.userData.pick && c.userData.pick.kind === 'equipment' && c.userData.pick.id === id);
    let dialTex = false, needle = false, redNeedle = false, circle = 0;
    ch.traverse((o) => {
      if (o.isMesh && o.geometry && o.geometry.type === 'CircleGeometry') {
        circle += 1;
        if (o.material && o.material.map) dialTex = true;
      }
      if (o.isMesh && o.material && o.material.color && o.material.color.getHexString() === 'b3261e') redNeedle = true;
      if (o.isGroup && o.userData && o.userData.cadDial) needle = !!o.userData.cadDial.needle;
    });
    return { dialTex, needle, redNeedle, circle };
  };
  a.__cadStats = () => {
    let meshes = 0, edges = 0, inst = 0, bolts = 0, details = 0;
    const geos = new Set();
    a.root.traverse((o) => {
      if (o.isInstancedMesh) { inst += 1; geos.add(o.geometry.uuid); if (o.userData.flangeBolts) bolts += o.userData.flangeBolts.n; }
      else if (o.isMesh) meshes += 1;
      if (o.isLineSegments && o.userData.cadEdge) edges += 1;
      if (o.userData && o.userData.cadDetail) details += 1;
    });
    let envs = [];
    a.root.traverse((o) => { if (o.isMesh && o.material && 'envMapIntensity' in o.material && envs.length < 5) envs.push(o.material.envMapIntensity); });
    return { meshes, edges, inst, bolts, details, instGeos: geos.size, envs,
      cad: a.cadView, bg: a.scene.background ? a.scene.background.getHexString() : null,
      fog: a.scene.fog ? a.scene.fog.color.getHexString() : null,
      exposure: a.renderer.toneMappingExposure, ambient: a.ambLight ? a.ambLight.intensity : null,
      hemi: a.sceneLights && a.sceneLights.hemi ? a.sceneLights.hemi.intensity : null,
      key: a.sceneLights && a.sceneLights.key ? a.sceneLights.key.intensity : null,
      bodyCad: document.body.classList.contains('cad-view'),
      lightGrid: a.groundMat.map === a.gridTexLight, darkGrid: a.groundMat.map === a.gridTexDark,
      stored: localStorage.getItem('smilePiping3D.cadView'),
      btnPressed: document.querySelector('#btnCadView').getAttribute('aria-pressed'),
      btnActive: document.querySelector('#btnCadView').classList.contains('active'),
      toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' };
  };
  // v137 회귀용 장면 — 수직 50A 배관 기둥(게이트밸브·스윙체크밸브)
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
  // v137 회귀용 — 👁️ 이 배관만 보기(isolate) 장면(큰 장비 펌프·탱크·열교환기 포함)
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
    check('index.html ?v=138 2곳(css·main.js) · ?v=137 없음',
          idx.count('?v=138') == 2 and '?v=137' not in idx,
          f"v138={idx.count('?v=138')} v137={idx.count('?v=137')}")
    stale = [f for f in js_files if '?v=137' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=138' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=137 없음 · ?v=138 사용(6파일)', not stale and len(used) == 6,
          f'v138 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v138 · 앱 v1.0.49)',
          'id="appVer"' in idx and '>v138<' in idx and '웹 v138 · 앱 v1.0.49' in idx)
    check('index.html — 📐 CAD 뷰 버튼(#btnCadView)', 'id="btnCadView"' in idx and '📐' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.49 / 51 / v138',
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
    check('downloads/easypipe.apk = easypipe-v1.0.49.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk'))
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.49 링크 · 1.0.48 없음', 'easypipe-v1.0.49.apk' in dl and '1.0.48' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 51 / 1.0.49',
          'versionCode = 51' in gr and 'versionName = "1.0.49"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v138(1.0.49) 항목', '| **138** | **1.0.49**' in logtxt)
    check('docs/android-app.md 최신 1.0.49 / 51', 'versionCode `51` · versionName `1.0.49`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    main = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    bld = open(os.path.join(ROOT, 'js/builders.js'), encoding='utf-8').read()
    sto = open(os.path.join(ROOT, 'js/store.js'), encoding='utf-8').read()
    dxf = open(os.path.join(ROOT, 'js/dxf.js'), encoding='utf-8').read()
    css = open(os.path.join(ROOT, 'css/style.css'), encoding='utf-8').read()
    check('main.js — setupCadView · setCadView · applyCadView · addCadEdges · EdgesGeometry 32°',
          all(k in main for k in ['setupCadView()', 'setCadView(on)', 'applyCadView()', 'addCadEdges(root)',
                                  'new THREE.EdgesGeometry(geo, 32)', "localStorage.setItem('smilePiping3D.cadView'"]))
    check('builders.js — setCadDetail · addFlangeBoltRing · dialFaceMaterial · buildPipeRack · 타이로드',
          all(k in bld for k in ['export function setCadDetail(on)', 'function addFlangeBoltRing(', 'function dialFaceMaterial()',
                                 'function buildPipeRack(spec)', 'tieRods: tieRodN', 'InstancedMesh(geo, mat, pts.length)']))
    check('store.js — EQUIP_TYPES.rack (H빔 파이프 랙) · dxf TYPE_TAG rack · css body.cad-view',
          "rack: {" in sto and "label: 'H빔 파이프 랙'" in sto and "rack: 'RK'" in dxf and 'body.cad-view .dim-label' in css)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 51 / 1.0.49',
          "versionCode='51'" in apk_badging and "versionName='1.0.49'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — main.js ?v=138 · setCadView · index v138', '?v=138' in m and 'setCadView' in m and 'v138' in i2)
    except Exception as exc:
        check('APK assets 확인', False, str(exc)[:80])

    png = os.path.join(ROOT, 'preview-v138-cad-view.png')
    try:
        from PIL import Image
        im = Image.open(png).convert('RGB')
        w, h = im.size
        px = im.getpixel((int(w * 0.62), int(h * 0.2)))
        lum = sum(px) / 3
        check('preview-v138-cad-view.png 밝은 CAD 바탕(가장자리 밝음)', os.path.exists(png) and lum > 200, f'lum={lum:.0f} px={px}')
        dk = os.path.join(ROOT, 'preview-v138-dark-toggle.png')
        im2 = Image.open(dk).convert('RGB')
        px2 = im2.getpixel((int(w * 0.62), int(h * 0.2)))
        lum2 = sum(px2) / 3
        check('preview-v138-dark-toggle.png 다크 바탕 복귀(어두움)', lum2 < 80, f'lum={lum2:.0f} px={px2}')
    except Exception as exc:
        check('스크린샷 픽셀 확인', False, str(exc)[:80])


def run_browser():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 1536, 'height': 900}, device_scale_factor=1)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=138', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(900)
        pg.evaluate(SETUP)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.cadView'); } catch (e) {} }")

        # ══════════════════════════════════════════════════════════════════
        print('\n① 📐 CAD 보기 모드 토글 — 다크 → CAD → 다크 · localStorage')
        ids = pg.evaluate('() => window.__app.__show()')
        pg.evaluate("() => window.__app.__look(2.45, 2.25, 4.35, 0.0, 1.25, 0.35)")
        pg.wait_for_timeout(300)
        d0 = pg.evaluate('() => window.__app.__cadStats()')
        check('처음(기본 다크): cad false · bg 0d1014 · 어두운 격자 · 외곽선 0 · 디테일 0 · 버튼 꺼짐',
              (not d0['cad']) and d0['bg'] == '0d1014' and d0['fog'] == '0d1014' and d0['darkGrid']
              and d0['edges'] == 0 and d0['inst'] == 0 and d0['details'] == 0
              and d0['btnPressed'] == 'false' and not d0['bodyCad']
              and abs(d0['exposure'] - 1.05) < 1e-6 and d0['ambient'] == 0,
              f"bg={d0['bg']} edges={d0['edges']} inst={d0['inst']} exp={d0['exposure']}")
        # 장비별 다크 메시 수(비교용)
        dark_eq = {k: pg.evaluate('(id) => window.__app.__eqStats(id)', ids[k])
                   for k in ['flange', 'bellows', 'valve', 'gauge', 'yvalve', 'ball', 'bfly', 'check', 'rack']}

        shot(pg, 'preview-v138-dark-toggle.png')

        # 실제 버튼 클릭으로 CAD 켜기
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(700)
        pg.evaluate("() => window.__app.__look(2.45, 2.25, 4.35, 0.0, 1.25, 0.35)")
        pg.wait_for_timeout(250)
        d1 = pg.evaluate('() => window.__app.__cadStats()')
        check('📐 CAD 뷰 켜짐: cad true · body.cad-view · bg f4f6f9 · 밝은 격자 · 노출 1.0 · 환경광 0.5 · 반구광 1.15',
              d1['cad'] and d1['bodyCad'] and d1['bg'] == 'f4f6f9' and d1['fog'] == 'f4f6f9' and d1['lightGrid']
              and abs(d1['exposure'] - 1.0) < 1e-6 and abs(d1['ambient'] - 0.5) < 1e-6
              and abs(d1['hemi'] - 1.15) < 1e-6 and abs(d1['key'] - 1.55) < 1e-6,
              f"bg={d1['bg']} exp={d1['exposure']} amb={d1['ambient']} hemi={d1['hemi']} key={d1['key']}")
        check('📐 외곽선(EdgesGeometry) — 모든 메시에 LineSegments(cadEdge) · 디테일 메시·InstancedMesh 생성',
              d1['edges'] > 150 and d1['edges'] <= d1['meshes'] and d1['inst'] > 0 and d1['details'] > 0
              and all(e == 0.55 for e in d1['envs']),
              f"meshes={d1['meshes']} edges={d1['edges']} inst={d1['inst']} bolts={d1['bolts']} details={d1['details']}")
        check('📐 버튼 켜짐 표시 · aria-pressed true · localStorage on · 안내 문구 · 공유 지오메트리 재사용',
              d1['btnPressed'] == 'true' and d1['btnActive'] and d1['stored'] == 'on'
              and 'CAD 뷰 켜짐' in d1['toast'] and 0 < d1['instGeos'] < d1['inst'],
              f"stored={d1['stored']} instGeos={d1['instGeos']}/{d1['inst']} toast={d1['toast'][:40]}")

        # 밝은 바탕에서 치수 라벨 가독성 — 선택 배관 라벨의 계산된 색
        pg.evaluate('(id) => window.__app.__selectPipe(id)', ids['p1'])
        pg.wait_for_timeout(350)
        lbl = pg.evaluate("""() => { const el = document.querySelector('#dimLayer .dim-label');
          if (!el) return null; const st = getComputedStyle(el);
          return { text: el.textContent, color: st.color, bg: st.backgroundColor, border: st.borderTopColor }; }""")
        check('📐 밝은 바탕 치수 라벨 가독성 — 흰 카드에 진한 글자(body.cad-view .dim-label)',
              lbl is not None and lbl['color'] == 'rgb(16, 32, 46)' and 'rgba(255, 255, 255' in lbl['bg'],
              str(lbl))
        onl = pg.evaluate("""() => { const el = document.querySelector('#viewHud'); const st = getComputedStyle(el);
          return { color: st.color, bg: st.backgroundColor }; }""")
        check('📐 밝은 바탕 배지(#viewHud)도 밝은 카드에 진한 글자', onl['color'] == 'rgb(27, 39, 51)', str(onl))

        # 스크린샷 1 — 밝은 CAD 뷰 전체(선택 해제·안내 문구가 사라진 뒤)
        pg.evaluate("() => window.__app.clearSelection()")
        pg.evaluate("() => window.__app.__look(2.45, 2.25, 4.35, 0.0, 1.25, 0.35)")
        pg.wait_for_timeout(3600)
        shot(pg, 'preview-v138-cad-view.png')

        # ══════════════════════════════════════════════════════════════════
        print('\n② 🔩 부속 CAD 디테일 — 플랜지 볼트·벨로우즈 타이로드·압력계·보닛 볼트·버터플라이')
        cad_eq = {k: pg.evaluate('(id) => window.__app.__eqStats(id)', ids[k])
                  for k in ['flange', 'bellows', 'valve', 'gauge', 'yvalve', 'ball', 'bfly', 'check', 'rack']}
        fl = cad_eq['flange']
        check('플랜지 볼트·너트 링(100A) — InstancedMesh 1개 · PCD 볼트 8개 · 육각 머리',
              fl['inst'] == 1 and len(fl['boltRings']) == 1 and fl['boltRings'][0]['n'] == 8
              and fl['boltRings'][0]['hexR'] > 0.004,
              f"rings={fl['boltRings']} darkMeshes={dark_eq['flange']['meshes']} cadMeshes={fl['meshes']}")
        bv_rings = cad_eq['ball']['boltRings']
        check('50A 볼밸브 양단 플랜지 볼트 4개씩(2링) · 메시에도 50A 기준',
              len(bv_rings) == 2 and all(r['n'] == 4 for r in bv_rings), str(bv_rings))
        bel = cad_eq['bellows']['bellows']
        check('벨로우즈(100A) 타이로드 4개 + 너트 · CAD 끄면 0',
              bel and bel['tieRods'] == 4 and dark_eq['bellows']['bellows']['tieRods'] == 0
              and cad_eq['bellows']['meshes'] > dark_eq['bellows']['meshes'] + 8,
              f"cad tieRods={bel['tieRods'] if bel else None} meshes {dark_eq['bellows']['meshes']}→{cad_eq['bellows']['meshes']}")
        # 50A 벨로우즈는 타이로드 2개
        b50 = pg.evaluate("""() => { const a = window.__app; const S = a.__store; a.__clear();
          const b = S.makeEquipment('bellows', { name: 'FJ-50', x: 0, y: 1, z: 0, bore: '50A', dir: [1,0,0] });
          a.state.equipment.push(b); a.rebuild();
          const st = a.__eqStats(b.id); a.__show(); return st.bellows; }""")
        check('벨로우즈(50A) 타이로드 2개 (관경별 2~4)', b50 and b50['tieRods'] == 2, str(b50))
        ids = pg.evaluate('() => window.__app.__show()')
        pg.wait_for_timeout(300)
        gi = pg.evaluate('(id) => window.__app.__gaugeInfo(id)', ids['gauge'])
        check('압력계 다이얼 — 눈금판 캔버스 텍스처(map) + 빨간 바늘 + 니들밸브 핸들 메시',
              gi['dialTex'] and gi['needle'] and gi['redNeedle'] and gi['circle'] >= 1
              and cad_eq['gauge']['meshes'] > dark_eq['gauge']['meshes'] + 4,
              f"{gi} meshes {dark_eq['gauge']['meshes']}→{cad_eq['gauge']['meshes']}")
        yv = cad_eq['yvalve']
        yv_cap = [r for r in yv['boltRings'] if r['n'] == 4]
        check('Y 스트레이너 — 양단 볼트 링(8) + 보닛(캡) 볼트 링 4개',
              len(yv['boltRings']) == 3 and sum(1 for r in yv['boltRings'] if r['n'] == 8) == 2 and len(yv_cap) == 1,
              str(yv['boltRings']))
        check('게이트밸브 보닛 볼트 6개(메시 +5 이상) · 체크밸브 스윙(이미 6볼트 + 끝단 볼트 링 2)',
              cad_eq['valve']['bonnet'] == 6 and dark_eq['valve']['bonnet'] == 0
              and cad_eq['valve']['meshes'] >= dark_eq['valve']['meshes'] + 5
              and len(cad_eq['check']['boltRings']) == 2,
              f"bonnet {dark_eq['valve']['bonnet']}→{cad_eq['valve']['bonnet']} valvemeshes {dark_eq['valve']['meshes']}→{cad_eq['valve']['meshes']} checkRings={len(cad_eq['check']['boltRings'])}")
        check('버터플라이밸브 — 수동 레버 핸들 + 기어박스 볼트 4개(cadLever true · 메시 +5)',
              cad_eq['bfly']['lever'] is True and dark_eq['bfly']['lever'] is False
              and cad_eq['bfly']['meshes'] >= dark_eq['bfly']['meshes'] + 5,
              f"meshes {dark_eq['bfly']['meshes']}→{cad_eq['bfly']['meshes']} lever={cad_eq['bfly']['lever']}")

        # 디테일 클로즈업 스크린샷
        pg.evaluate("() => window.__app.__look(1.30, 2.12, 1.42, -0.08, 1.72, 0.02)")
        pg.wait_for_timeout(300)
        shot(pg, 'preview-v138-detail-close.png')

        # ══════════════════════════════════════════════════════════════════
        print('\n③ CAD 끄기 — 기존 다크 화면 그대로 복귀 · 새로고침 유지')
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(700)
        pg.evaluate("() => window.__app.__look(2.45, 2.25, 4.35, 0.0, 1.25, 0.35)")
        pg.wait_for_timeout(250)
        d2 = pg.evaluate('() => window.__app.__cadStats()')
        off_eq = pg.evaluate('(id) => window.__app.__eqStats(id)', ids['bellows'])
        check('CAD 뷰 끄기 → 다크 복귀: bg 0d1014 · 어두운 격자 · 외곽선 0 · 디테일 0 · 노출 1.05 · 환경광 0',
              (not d2['cad']) and (not d2['bodyCad']) and d2['bg'] == '0d1014' and d2['fog'] == '0d1014'
              and d2['darkGrid'] and d2['edges'] == 0 and d2['inst'] == 0 and d2['details'] == 0
              and abs(d2['exposure'] - 1.05) < 1e-6 and d2['ambient'] == 0
              and d2['btnPressed'] == 'false' and not d2['btnActive'] and d2['stored'] == 'off'
              and all(e == 1.0 for e in d2['envs']),
              f"bg={d2['bg']} edges={d2['edges']} inst={d2['inst']} envs={d2['envs']} stored={d2['stored']}")
        check('끄면 디테일 메시도 사라짐 — 벨로우즈 타이로드 0 · 메시 수 처음과 동일',
              off_eq['bellows']['tieRods'] == 0 and off_eq['meshes'] == dark_eq['bellows']['meshes'],
              f"meshes {dark_eq['bellows']['meshes']}→{off_eq['meshes']}")
        shot(pg, 'preview-v138-dark-toggle.png')

        # 켜둔 채 새로고침 → 유지
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(500)
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(800)
        re = pg.evaluate("() => ({ cad: window.__app.cadView, body: document.body.classList.contains('cad-view'), bg: window.__app.scene.background.getHexString(), btn: document.querySelector('#btnCadView').getAttribute('aria-pressed'), stored: localStorage.getItem('smilePiping3D.cadView') })")
        check('CAD 뷰 새로고침 유지 — localStorage on → 처음부터 CAD · body.cad-view · bg f4f6f9 · 버튼 켜짐',
              re['cad'] and re['body'] and re['bg'] == 'f4f6f9' and re['btn'] == 'true' and re['stored'] == 'on', str(re))
        # 다시 끄고 다크에서 회귀 검사
        pg.evaluate(SETUP)
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(500)
        pg.evaluate("() => { try { localStorage.setItem('smilePiping3D.cadView','off'); } catch (e) {} }")

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 🏗️ H빔 파이프 랙 — 패널 버튼 · 명령 · 2D/P&ID/DXF/Fusion')
        pg.evaluate('() => { window.__app.__clear(); try { window.__app.setDrawerOpen(true); } catch (e) {} }')
        pg.wait_for_timeout(300)
        pg.locator('#tabs [data-tab="equip"]').click()
        pg.wait_for_timeout(200)
        btn = pg.locator('.equip-btn[data-type="rack"]')
        check('장비 패널 [피팅 · 서포트]에 H빔 파이프 랙 버튼(라벨 H빔 파이프 랙)', btn.count() == 1 and 'H빔 파이프 랙' in btn.first.inner_text(),
              btn.first.inner_text().replace('\n', ' ')[:80] if btn.count() else 'none')
        btn.first.click()
        pg.wait_for_timeout(600)
        rk = pg.evaluate("""() => { const a = window.__app; const e = a.state.equipment.find((q) => q.type === 'rack');
          if (!e) return null; const st = a.__eqStats(e.id);
          return { y: e.y, w: e.w, h: e.h, d: e.d, color: e.color, meshes: st.meshes, rack: st.rack }; }""")
        check('랙 추가 — 바닥 y=0 · 기본 2.4×1.6×0.9 · H빔 기둥 2+가로대+U볼트 2조(클램프 r≈0.069) · 메시 25+',
              rk and rk['y'] == 0 and abs(rk['w'] - 2.4) < 1e-9 and abs(rk['h'] - 1.6) < 1e-9
              and abs(rk['d'] - 0.9) < 1e-9 and rk['rack'] and rk['rack']['uBolts'] == 2
              and abs(rk['rack']['clampR'] - 0.06915) < 0.002 and rk['meshes'] >= 25,
              str(rk))
        # 랙 위에 50A 배관을 올렸을 때 클램프 반지름이 관경을 따름
        rk50 = pg.evaluate("""() => { const a = window.__app; const S = a.__store; a.__clear();
          const r = S.makeEquipment('rack', { x: 0, y: 0, z: 0, bore: '50A' }); r.bore = '50A';
          a.state.equipment.push(r); a.rebuild();
          return a.__eqStats(r.id).rack; }""")
        check('랙 U볼트 클램프 반지름이 관경 따름 — 50A 클램프 r≈0.042', abs(rk50['clampR'] - (0.0605 / 2 + 0.012)) < 0.001, str(rk50))
        # 명령 '파이프랙'
        cmdres = pg.evaluate("""() => { const a = window.__app; a.__clear();
          a.cmdMarked = false; a.runCommandLine('파이프랙');
          const e = a.state.equipment[a.state.equipment.length - 1];
          return { type: e ? e.type : null, toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' }; }""")
        check("명령창 '파이프랙' → rack 추가", cmdres['type'] == 'rack', str(cmdres))

        # 2D·P&ID·DXF·Fusion — 쇼케이스(랙 포함)로 검사
        pg.evaluate('() => window.__app.__show()')
        pg.wait_for_timeout(300)
        for mode in ['plan', 'pid']:
            pg.locator(f'#modeBar [data-mode="{mode}"]').click()
            pg.wait_for_timeout(350)
            errs_before = len(perrs)
            for view in ['top', 'front', 'side', 'iso-l', 'iso-r']:
                pg.locator(f'#twoViews [data-view="{view}"]').click()
                pg.wait_for_timeout(160)
            ok = pg.evaluate("""() => { const t = window.__app.twoD; return !!t.sheet && t.sheet.prims.length > 0; }""")
            check(f'{mode.upper()} 5보기 — 랙 포함 장면 오류 0 · 도면 prims 있음', ok and len(perrs) == errs_before,
                  f'perrs={perrs[errs_before:]}')
        exp = pg.evaluate("""async () => {
          const a = window.__app;
          const dxf = await import('./js/dxf.js?v=138');
          const fus = await import('./js/fusion.js?v=138');
          const out = {};
          try {
            const sh = dxf.buildPlan(a.state, { selId: null, dimAll: true, view: 'top' });
            out.planPrims = sh.prims.length;
            // 랙을 잠시 빼고 다시 그려 랙이 그린 2D 도형 수를 잰다
            const ri = a.state.equipment.findIndex((e) => e.type === 'rack');
            const rkSaved = a.state.equipment.splice(ri, 1)[0];
            const shNo = dxf.buildPlan(a.state, { selId: null, dimAll: true, view: 'top' });
            a.state.equipment.splice(ri, 0, rkSaved);
            out.rackPrimDelta = sh.prims.length - shNo.prims.length;
            const dstr = dxf.toDXF(sh.prims, { title: 'v138' });
            out.dxfLen = dstr.length;
            out.dxfHasRack = /RK|rack|RACK/i.test(dstr);
            const pid = dxf.buildPid(a.state, { selId: null, view: 'top' });
            out.pidPrims = pid.prims.length;
            const pidStr = dxf.toDXF(pid.prims, { title: 'v138-pid' });
            out.pidLen = pidStr.length;
          } catch (e) { out.dxfErr = String(e).slice(0, 120); }
          try {
            const py = fus.buildFusionScript(a.state);
            out.fusLen = py.length;
            out.fusRack = py.includes('def build_rack') && /'rack': build_rack/.test(py);
          } catch (e) { out.fusErr = String(e).slice(0, 120); }
          return out;
        }""")
        check('DXF·Fusion 내보내기 — 랙 포함 장면 오류 0 · 2D에 랙 도형(기둥·가로대) · Fusion build_rack 포함',
              not exp.get('dxfErr') and not exp.get('fusErr') and exp.get('planPrims', 0) > 50
              and exp.get('dxfLen', 0) > 3000 and exp.get('pidPrims', 0) > 30 and exp.get('fusRack')
              and exp.get('rackPrimDelta', 0) > 0,
              str({'k': list(exp.keys()), 'err': (exp.get('dxfErr'), exp.get('fusErr')), 'fusRack': exp.get('fusRack'), 'rackPrimDelta': exp.get('rackPrimDelta'), 'dxfLen': exp.get('dxfLen')}))
        pg.locator('#modeBar [data-mode="3d"]').click()
        pg.wait_for_timeout(350)

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 회귀 — 자석 스냅 · 15mm 미세 맞춤 · 🧲 맞춤 · 👁️ 이 배관만 보기 · 예시 도면')
        sc = pg.evaluate('() => window.__app.__sceneStack(0.005, 0.0)')
        pg.evaluate('(id) => window.__app.__select(id)', sc['valve'])
        pg.evaluate("() => window.__app.moveSelectedStep('x', 1, 0.001)")
        pg.wait_for_timeout(150)
        st = pg.evaluate('() => window.__app.__state()')
        v = [e for e in st['eq'] if e['id'] == sc['valve']][0]
        check('자석 스냅 — 5mm 어긋 밸브 +1mm X 이동 → 배관 끝에 0.0mm로 붙음(x=1.000 · 토스트 🧲)',
              abs(v['x'] - 1.0) < 1e-9 and '0.0mm' in st['toast'] and '🧲' in st['toast'],
              f"x={v['x']} · {st['toast'][:60]}")

        sc = pg.evaluate('() => window.__app.__sceneStack(0.0, 0.0)')
        pg.evaluate("""(id) => { const a = window.__app; const e = a.state.equipment.find((q) => q.id === id); e.y += 0.040; a.rebuild(); a.__select(id); }""", sc['valve'])
        pg.evaluate("() => window.__app.moveSelectedStep('y', -1, 0.01)")
        pg.wait_for_timeout(150)
        st = pg.evaluate('() => window.__app.__state()')
        v = [e for e in st['eq'] if e['id'] == sc['valve']][0]
        check('60mm 자석 — 40mm 뜬 밸브 −10mm 이동 → 접합면 0.0mm(y=0.57)',
              abs(v['y'] - 0.57) < 1e-9 and '🧲' in st['toast'], f"y={v['y']} · {st['toast'][:50]}")

        res = pg.evaluate("""(id) => {
          const a = window.__app; const e = a.state.equipment.find((q) => q.id === id);
          e.x = 1.020; e.y = 0.57; a.rebuild();
          const r = a.microAlignSnap([e], { force: true, tol: 0.015, axial: 0.15 });
          return { r: r ? r.kind : null, x: e.x };
        }""", sc['valve'])
        check('15mm 미세 맞춤 — 옆 20mm(>15mm) 어긋은 끌지 않음(null · 1.020 그대로)', res['r'] is None and abs(res['x'] - 1.02) < 1e-9, str(res))
        sc = pg.evaluate('() => window.__app.__sceneStack(0.0, 0.0)')
        res = pg.evaluate("""(id) => {
          const a = window.__app; const e = a.state.equipment.find((q) => q.id === id);
          e.x = 1.005; e.y = 0.57 + 0.025; a.rebuild();
          const r = a.microAlignSnap([e], { force: true, tol: 0.015, axial: 0.15 });
          return { r: r ? { kind: r.kind, delta: r.delta } : null, x: e.x, y: e.y };
        }""", sc['valve'])
        check('15mm 미세 맞춤 — 옆 5mm·축 25mm → 중심축만 맞춤(x=1.000 · y 유지)',
              res['r'] and res['r']['kind'] == 'axis' and abs(res['x'] - 1.0) < 1e-9 and abs(res['y'] - 0.595) < 1e-9, str(res))

        pg.evaluate('(id) => window.__app.__select(id)', sc['valve'])
        pg.wait_for_timeout(200)
        pg.locator('#props [data-act="alignsnap"]').click()
        pg.wait_for_timeout(250)
        st = pg.evaluate('() => window.__app.__state()')
        check('🧲 맞춤 — 이미 0.0mm로 맞은 밸브 → "이미 … 맞아 있습니다 (0.0mm)" 안내 유지',
              '이미' in st['toast'] and '맞아 있습니다' in st['toast'] and '0.0mm' in st['toast'], st['toast'][:70])

        ids2 = pg.evaluate('() => window.__app.__sceneIsolate()')
        pg.evaluate('(id) => window.__app.__selectPipe(id)', ids2['pA'])
        pg.wait_for_timeout(250)
        pg.locator('#propBody [data-act="focusisolate"]').click()
        pg.wait_for_timeout(350)
        iso1 = pg.evaluate("""(ids) => { const a = window.__app; const v = a.__vis();
          const vis = (id) => a.focusSpecVisible('equipment', id);
          return { mode: a.focusView && a.focusView.mode, n: a.focusVisibleSpecCount(), v,
            visPump: vis(ids.pump), visTank: vis(ids.tank), visHx: vis(ids.hx),
            visValve2: vis(ids.valve2), visPipeB: a.focusSpecVisible('pipe', ids.pB),
            info: document.querySelector('#focusInfo') ? document.querySelector('#focusInfo').textContent : '' }; }""", ids2)
        check('👁️ 이 배관만 보기 — 큰 장비 3종 유지 · 다른 배관·멀리 있는 밸브 숨김 · 배너 (장비 포함)',
              iso1['visPump'] and iso1['visTank'] and iso1['visHx'] and not iso1['visValve2']
              and not iso1['visPipeB'] and ids2['pB'] in iso1['v']['hiddenPipes']
              and '(장비 포함)' in iso1['info'] and ids2['pump'] in iso1['v']['eq'],
              f"eq={len(iso1['v']['eq'])} hiddenPipes={iso1['v']['hiddenPipes']} info={iso1['info']}")
        pg.evaluate("() => window.__app.clearFocusView()")
        pg.wait_for_timeout(200)

        # 예시 도면 — 1,000(X)·500(Z) 직각 유지
        pg.evaluate('() => { try { window.__app.setDrawerOpen(true); } catch (e) {} }')
        pg.wait_for_timeout(200)
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1200)
        ex = pg.evaluate("() => { const a = window.__app; return { pipes: a.state.pipes.map((p) => p.points.map((q) => [q.x, q.y, q.z])), eq: a.state.equipment.map((e) => e.type) }; }")
        p1, p2 = ex['pipes'][0], ex['pipes'][1]
        l1 = abs(p1[1][0] - p1[0][0]); l2 = abs(p2[1][2] - p2[0][2])
        check('예시 도면 — 배관 2개 1,000(X)·500(Z) 직각 체인 · 장비 5종', len(ex['pipes']) == 2
              and abs(l1 - 1.0) < 1e-6 and abs(l2 - 0.5) < 1e-6
              and sorted(ex['eq']) == sorted(['pump', 'yvalve', 'valve', 'flange', 'elbow']),
              f'len1={l1:.3f} len2={l2:.3f} eq={ex["eq"]}')

        # 모바일 390×844 — 접힌 보기 바에서도 📐 CAD 버튼이 보이고 누를 수 있다
        pg.evaluate("() => { try { window.__app.setDrawerOpen(false); window.__app.clearSelection(); } catch (e) {} }")
        pg.set_viewport_size({'width': 390, 'height': 844})
        pg.wait_for_timeout(500)
        mob = pg.evaluate("""() => { const b = document.getElementById('btnCadView'); const r = b.getBoundingClientRect();
          const c = document.getElementById('cmdForm').getBoundingClientRect();
          const st = getComputedStyle(b);
          return { vis: st.display !== 'none' && r.width > 10 && r.height > 10, r: { l: r.left, t: r.top, r: r.right, b: r.bottom },
            inView: r.left >= 0 && r.right <= window.innerWidth && r.top >= 0 && r.bottom <= window.innerHeight,
            cmd: { t: c.top } }; }""")
        check('모바일 390×844 — 접힌 보기 바에 📐 CAD 버튼 보임 · 화면 안 · 명령창과 안 겹침',
              mob['vis'] and mob['inView'] and mob['r']['b'] <= mob['cmd']['t'] + 1,
              str(mob))
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(500)
        mcad = pg.evaluate("() => ({ cad: window.__app.cadView, body: document.body.classList.contains('cad-view') })")
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(400)
        check('모바일에서 📐 CAD 버튼 탭 → 켜짐/꺼짐 정상', mcad['cad'] and mcad['body'] and not pg.evaluate('() => window.__app.cadView'), str(mcad))
        pg.set_viewport_size({'width': 1536, 'height': 900})
        pg.wait_for_timeout(350)

        check('콘솔·페이지 에러 0', not errs and not perrs, f'console={errs[:2]} page={perrs[:2]}')
        b.close()


def main():
    for i, (name, ok, detail) in enumerate(results):
        pass
    n_pass = sum(1 for r in results if r[1])
    print(f'\n=== {n_pass}/{len(results)} PASS ===')


if __name__ == '__main__':
    import sys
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
