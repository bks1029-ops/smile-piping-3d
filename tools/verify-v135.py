#!/usr/bin/env python3
"""이지배관 v135(v1.0.46 · versionCode 48) 검증 — Y자 스트레이너 기본색 은색·회색 변경.

  · ⓪ 파일: js 13파일 esprima · index `?v=135` 2곳(`?v=134` 0) · js `?v=135` · #appVer v135 ·
       version.json 1.0.46/48/v135 · APK 크기·MD5 · AAB 크기 · download.html v1.0.46 ·
       gradle 48/1.0.46 · version-log v135 · store.js yvalve #b9bfc6(#c0392b 없음) · ai.js '보통 빨강' 제거
  · ① Y자 스트레이너 배치 — 기본색 #b9bfc6 · equipLineColor null · [기본] 칩 켜짐 · 머리 '재질색' ·
       3D 메쉬 은색·회색 금속(#b9bfc6 금속성 0.62) · 빨강(#c0392b) 메쉬 0 · 스크린샷 눈 확인
  · ② 파랑(#3b82f6) 칩 → 몸통·볼트 캡 판까지 파랑 도장(금속성 0.02) · [파랑] 칩 켜짐 · 스크린샷
  · ③ [기본] 칩 → 은색·회색 금속으로 복귀(#b9bfc6) · 파랑 0 · [기본] 칩 켜짐 · 스크린샷
  · ④ 파란 펌프·파란 배관에 붙은 Y자 스트레이너 — 새 배치 기본색 #b9bfc6 · equipLineColor null ·
       [기본] 칩 켜짐 · 파랑 칩→[기본] 복귀 시 파랑이 아니라 은색 복귀
  · ⑤ 🎓 예시 도면 불러오기(실제 버튼 클릭) — Y자 스트레이너 기본색 #b9bfc6 · 빨강 0 · 2D 전환 에러 0
  · ⑥ 사진 34670 재현 — 150A 펌프 2라인: 엘보 출구 → 티 분기구(3·3cm 어긋) 자동 잇기 → 1순위가
       엘보 0개 한 줄 직관(미세 오차 흡수 · 0.90m · legBad 0 · 충돌 0) · 미리보기/확정 스크린샷
     · 정확히 일직선(0·0cm)은 1후보 직선(회귀) · 중간 어긋남(20·10cm)은 45° 엘보 2개 오프셋(0.99m)
  · ⑦ 콘솔·페이지 에러 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v135.py
"""
import functools
import hashlib
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8943
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.46'
CODE = 48
WEB = 'v135'
BLUE = '#3b82f6'
SILVER = '#b9bfc6'
RED_OLD = '#c0392b'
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
  a.__store = await import('./js/store.js?v=135');
  const THREE = await import('three');
  a.__three = THREE;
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
    a.rebuild();
  };
  a.__rootOf = (id) => a.root.children.find((o) => o.userData && o.userData.spec && o.userData.spec.id === id);
  a.__sceneOne = (type, opt) => {
    a.__clear();
    const S = a.__store;
    const o = opt || {};
    const e = S.makeEquipment(type, { x: 0, y: 0.86, z: 0, ...(o.patch || {}) });
    if (o.color) e.color = o.color;
    if (o.bore) e.bore = o.bore;
    a.state.equipment.push(e);
    a.rebuild();
    a.camAnim = null;
    const root = a.__rootOf(e.id);
    const box = new THREE.Box3().setFromObject(root);
    const c = box.getCenter(new THREE.Vector3());
    const sz = box.getSize(new THREE.Vector3());
    const d = Math.max(sz.x, sz.y, sz.z, 0.18) * 2.35;
    a.controls.target.copy(c);
    a.camera.position.set(c.x + d * 0.55, c.y + d * 0.38, c.z + d * 0.78);
    a.camera.lookAt(c);
    a.controls.update();
    return { equip: e.id, base: (S.EQUIP_TYPES[type] || {}).color, type };
  };
  a.__spec = (id) => {
    const s = a.state.equipment.find((e) => e.id === id);
    if (!s) return null;
    return {
      color: s.color === undefined ? null : s.color, type: s.type,
      line: (() => { try { return a.equipLineColor(s); } catch (e) { return 'ERR'; } })(),
      finish: (() => { const r = a.__rootOf(id); return r && r.userData ? (r.userData.finish || (r.children[0] && r.children[0].userData.finish) || null) : null; })(),
    };
  };
  a.__meshList = (id) => {
    const root = a.__rootOf(id);
    if (!root) return null;
    const out = [];
    root.traverse((o) => {
      if (!o.isMesh || !o.material || !o.material.color) return;
      out.push({
        hex: '#' + o.material.color.getHexString(),
        r: Math.round(Number(o.material.roughness || 0) * 1000) / 1000,
        m: Math.round(Number(o.material.metalness || 0) * 1000) / 1000,
        flange: !!o.userData.flange,
      });
    });
    return out;
  };
  a.__panel = () => {
    const body = document.getElementById('propBody');
    const chips = [...body.querySelectorAll('.color-chip')].map((b) => ({
      col: b.dataset.col, on: b.classList.contains('on'), text: b.textContent.trim(),
    }));
    const now = body.querySelector('.color-now');
    const sel = a.getSelectedSpec();
    return {
      open: !document.getElementById('props').hidden,
      selecting: sel ? (sel.type || 'pipe') : null,
      chips, now: now ? now.textContent.trim() : null,
    };
  };
  a.__pick = (kind, id) => { a.select(kind, id); a.propsGuardUntil = 0; a.propsGhostUntil = 0; return true; };
  // 튜토리얼 3단계와 같은 실제 명령 경로: 파란 펌프 + 펌프 흡입 쪽 Y자 스트레이너
  a.__pumpStrainer = () => {
    a.__clear();
    a.runCommandLine('펌프');
    a.runCommandLine('스트레이너');
    a.camAnim = null;
    const pump = a.state.equipment.find((e) => e.type === 'pump');
    const yv = a.state.equipment.find((e) => e.type === 'yvalve');
    return {
      pump: pump ? pump.id : null, pumpColor: pump ? pump.color : null,
      yv: yv ? yv.id : null, yvColor: yv ? yv.color : null,
      n: a.state.equipment.length, pipes: a.state.pipes.length,
    };
  };
  a.__look = (cx, cy, cz, tx, ty, tz) => {
    a.camAnim = null;
    a.camera.position.set(cx, cy, cz);
    a.controls.target.set(tx, ty, tz);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    if (a.renderer && a.scene) a.renderer.render(a.scene, a.camera);
  };
  a.__screenOf = (p) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const v = new a.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  a.__tap = (p) => {
    const scr = a.__screenOf(p);
    a.handleCanvasTap({ clientX: scr.x, clientY: scr.y });
    return scr;
  };
  a.__route = () => {
    const st = a.linkRoute;
    if (!st) return { err: 'no route', toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' };
    const r = st.cands[st.index];
    return {
      points: r.points.map((p) => [+p.x.toFixed(4), +p.y.toFixed(4), +p.z.toFixed(4)]),
      elbows: (r.elbows || []).map((e) => ({ at: [+e.at.x.toFixed(4), +e.at.y.toFixed(4), +e.at.z.toFixed(4)], type: e.type,
        bend: e.bend == null ? null : +e.bend.toFixed(1), inDir: e.inDir.map((v) => +v.toFixed(3)), outDir: e.outDir.map((v) => +v.toFixed(3)) })),
      nElbows: (r.elbows || []).length,
      len: +r.len.toFixed(3), colCount: r.colCount || 0, legBad: r.legBad || 0,
      pre: !!r.pre, absorbed: !!r.absorbed, jog45: !!r.jog45,
      lastSeg: +(r.lastSeg || 0).toFixed(3), al: r.al == null ? null : +r.al.toFixed(3),
      from: [+st.from.x.toFixed(4), +st.from.y.toFixed(4), +st.from.z.toFixed(4)],
      target: { label: st.target.label, p: [+st.target.p.x.toFixed(4), +st.target.p.y.toFixed(4), +st.target.p.z.toFixed(4)] },
      bore: st.bore, nCands: st.cands.length,
      toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
      barShown: !(document.querySelector('#linkBar') || {}).hidden,
      info: (document.querySelector('#linkBarInfo') || {}).textContent || '',
    };
  };
  a.__commit = () => {
    const beforeP = new Set(a.state.pipes.map((p) => p.id));
    const beforeE = new Set(a.state.equipment.map((e) => e.id));
    if (!a.linkRoute) return { err: 'no route' };
    a.commitLinkRoute();
    const np = a.state.pipes.filter((p) => !beforeP.has(p.id));
    const ne = a.state.equipment.filter((e) => !beforeE.has(e.id));
    return {
      nPipes: np.length, nElbows: ne.length,
      pipes: np.map((p) => ({ bore: p.bore, pts: p.points.map((q) => [+q.x.toFixed(4), +q.y.toFixed(4), +q.z.toFixed(4)]) })),
      elbows: ne.map((e) => ({ type: e.type, bore: e.bore, x: +e.x.toFixed(4), y: +e.y.toFixed(4), z: +e.z.toFixed(4),
        inDir: e.inDir, outDir: e.outDir })),
      toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
    };
  };
  // 사진 34670 재현 — 150A 펌프 2라인: 왼쪽 라인 90° 엘보 출구 → 오른쪽 라인 티 분기구
  //  좌표가 dx·dy 만큼 어긋난 두 접속구가 gap 만큼 떨어져 마주 본다.
  a.__linkScene = (opt) => {
    const S = a.__store;
    const o = opt || {};
    const dx = o.dx == null ? 0.03 : o.dx;
    const dy = o.dy == null ? 0.03 : o.dy;
    const gap = o.gap == null ? 0.9 : o.gap;
    a.__clear();
    const Y = 1.0;
    const el = S.makeEquipment('elbow', { x: 0, y: Y, z: 0, bore: '150A', inDir: [-1, 0, 0], outDir: [0, 0, 1], rot: a.rotForDir({ x: 0, y: 0, z: 1 }, 0) });
    a.state.equipment.push(el);
    const ef = S.equipConnectFaces(el);
    const faIn = ef.find((f) => f.axis && f.axis.x < -0.9);
    const faOut = ef.find((f) => f.axis && f.axis.z > 0.9);
    const A = { ...faOut.tip };
    const td = S.teeDims('150A', '150A');
    const xR = A.x + dx, yR = A.y + dy, zR = A.z + gap + td.M;
    const tee = S.makeEquipment('tee', { x: xR, y: yR, z: zR, bore: '150A', bore1: '150A', bore2: '150A', branch: 'back' });
    a.state.equipment.push(tee);
    const tf = S.equipConnectFaces(tee);
    const fb = tf.find((f) => f.nid === 'branch');
    const B = { ...fb.tip };
    a.state.pipes.push(S.makePipe({ name: 'PL-150A-1', bore: '150A', material: 'carbon', points: [{ x: -1.8, y: Y, z: 0 }, { ...faIn.tip }] }));
    a.state.pipes.push(S.makePipe({ name: 'PL-150A-2', bore: '150A', material: 'carbon', points: [{ x: -1.8, y: yR, z: zR }, { x: xR - td.C, y: yR, z: zR }] }));
    a.state.pipes.push(S.makePipe({ name: 'PL-150A-3', bore: '150A', material: 'carbon', points: [{ x: xR + td.C, y: yR, z: zR }, { x: 0.9, y: yR, z: zR }] }));
    a.state.equipment.push(S.makeEquipment('valve', { x: -1.0, y: Y, z: 0, bore: '150A' }));
    a.state.equipment.push(S.makeEquipment('valve', { x: -0.9, y: yR, z: zR, bore: '150A' }));
    a.state.equipment.push(S.makeEquipment('pump', { x: 1.2, y: 0, z: 0, pumpType: 'side' }));
    a.state.equipment.push(S.makeEquipment('pump', { x: 1.2, y: 0, z: zR, pumpType: 'side' }));
    a.rebuild();
    a.camAnim = null;
    const zm = (A.z + B.z) / 2;
    a.__look(2.0, 2.4, zm + 1.9, A.x, 1.0, zm);
    a.setCmdBore('150A');
    a.setCmdCursor({ ...A }, true);
    a.lastDirV = { x: 0, y: 0, z: 1 };
    a.setLinkMode(true);
    a.__lastB = { ...B };
    return { A, B, dx, dy, gap, elbowId: el.id, teeId: tee.id, zR, yR, xR };
  };
  return true;
}
"""
FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def shot(page, name, region=None):
    path = os.path.join(ROOT, name)
    for i in range(6):
        try:
            page.evaluate(FRAME)
            page.wait_for_timeout(400 if i else 260)
            if region:
                page.screenshot(path=path, clip=region)
            else:
                page.screenshot(path=path)
            if os.path.exists(path) and os.path.getsize(path) > 15000:
                try:
                    from PIL import Image, ImageStat
                    im = Image.open(path).convert('L')
                    if 'link' in name or 'example' in name:
                        w, h = im.size
                        st = ImageStat.Stat(im.crop((int(w * 0.2), int(h * 0.15), int(w * 0.8), int(h * 0.75))))
                        if st.stddev[0] < 4.0:
                            print('   (빈 3D 화면 — 다시 찍기', name, i + 1, ')')
                            page.wait_for_timeout(600)
                            continue
                except Exception:
                    pass
                return path
        except Exception as exc:
            print('   (스크린샷 재시도', name, str(exc)[:60], ')')
        page.wait_for_timeout(400)
    return path


def is_hex(s):
    return isinstance(s, str) and len(s) == 7 and s[0] == '#'


def near(hexa, hexb, tol=14):
    if not is_hex(hexa) or not is_hex(hexb):
        return False
    a = [int(hexa[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(hexb[i:i + 2], 16) for i in (1, 3, 5)]
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def pixel_stats(path, box):
    """3D 영역 픽셀 — 빨간 픽셀(도장 빨강)·파란 픽셀·회색 픽셀 비율."""
    try:
        from PIL import Image
        im = Image.open(path).convert('RGB').crop(box)
        px = list(im.getdata())
        n = len(px)
        red = sum(1 for (r, g, b) in px if r >= 120 and g <= 105 and b <= 105 and r - g >= 60)
        blu = sum(1 for (r, g, b) in px if b > 110 and b > r + 45 and b > g + 20)
        gray = sum(1 for (r, g, b) in px if max(r, g, b) - min(r, g, b) <= 22 and 110 <= (r + g + b) / 3 <= 235)
        return {'red': red, 'blue': blu, 'gray': gray, 'n': n}
    except Exception as exc:
        print('   (픽셀 통계 실패', str(exc)[:60], ')')
        return None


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
    check('index.html ?v=135 2곳(css·main.js) · ?v=134 없음',
          idx.count('?v=135') == 2 and '?v=134' not in idx,
          f"v135={idx.count('?v=135')} v134={idx.count('?v=134')}")
    stale = [f for f in js_files if '?v=134' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=135' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=134 없음 · ?v=135 사용(6파일)', not stale and len(used) == 6,
          f'v135 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v135 · 앱 v1.0.46)',
          'id="appVer"' in idx and '>v135<' in idx and '웹 v135 · 앱 v1.0.46' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.46 / 48 / v135',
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
    check('downloads/easypipe.apk = easypipe-v1.0.46.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk'))
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.46 링크 · 1.0.45 없음', 'easypipe-v1.0.46.apk' in dl and '1.0.45' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 48 / 1.0.46',
          'versionCode = 48' in gr and 'versionName = "1.0.46"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v135(1.0.46) 항목', 'v135' in logtxt or ('| **135**' in logtxt and '1.0.46' in logtxt))

    store = open(os.path.join(ROOT, 'js/store.js'), encoding='utf-8').read()
    yblock = store[store.find('yvalve: {'):store.find('yvalve: {') + 220]
    check('store.js EQUIP_TYPES.yvalve.color = #b9bfc6 · #c0392b 없음',
          f"color: '{SILVER}'" in yblock and RED_OLD not in yblock, yblock.splitlines()[1].strip() if yblock else '')
    ai = open(os.path.join(ROOT, 'js/ai.js'), encoding='utf-8').read()
    check('ai.js yvalve 설명 은색·회색 · "보통 빨강" 제거',
          '보통 빨강' not in ai and '스트레이너(기본 은색·회색 금속)' in ai)
    bld = open(os.path.join(ROOT, 'js/builders.js'), encoding='utf-8').read()
    check('builders.js — 빨간 Y스트레이너 주석 제거 · buildYValve facePaintMat 유지',
          '빨간 Y스트레이너' not in bld and 'function buildYValve(spec)' in bld
          and 'facePaintMat(spec, bodyMat, steel));' in bld[bld.find('function buildYValve'):bld.find('function buildYValve') + 3200])
    apk_badging = ''
    try:
        import subprocess
        env = dict(os.environ)
        env['JAVA_HOME'] = '/workspace/.cache/android-build/jdk-17.0.21.1+2'
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 48 / 1.0.46',
          "versionCode='48'" in apk_badging and "versionName='1.0.46'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')


def run_browser():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 1280, 'height': 800}, device_scale_factor=1)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=135', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(900)
        pg.evaluate(SETUP)

        def pick(id_):
            pg.evaluate('(id) => window.__app.__pick("equipment", id)', id_)
            pg.evaluate(FRAME)
            pg.wait_for_timeout(120)

        def chip(col):
            pg.locator(f'.color-chip[data-col="{col}"]').click()
            pg.evaluate(FRAME)
            pg.wait_for_timeout(120)

        # ══════════════════════════════════════════════════════════════════
        print('\n① Y자 스트레이너 기본 배치 — 은색·회색(#b9bfc6) · [기본] 칩 켜짐')
        info = pg.evaluate('() => window.__app.__sceneOne("yvalve", { bore: "100A" })')
        eid = info['equip']
        pg.evaluate('() => window.__app.setView("iso")')
        pg.wait_for_timeout(150)
        pick(eid)
        sp = pg.evaluate('(id) => window.__app.__spec(id)', eid)
        pn = pg.evaluate('() => window.__app.__panel()')
        ms = pg.evaluate('(id) => window.__app.__meshList(id)', eid) or []
        check('EQUIP_TYPES.yvalve 기본색 #b9bfc6', (info.get('base') or '').lower() == SILVER, str(info.get('base')))
        check('배치된 yvalve spec.color #b9bfc6', (sp.get('color') or '').lower() == SILVER, str(sp.get('color')))
        check('equipLineColor(yvalve) = null (재질색 인식)', sp.get('line') is None, str(sp.get('line')))
        check('속성 패널 — 머리 "재질색" · [기본] 칩 켜짐 · 다른 칩 꺼짐',
              pn['now'] == '재질색' and any(c['on'] and c['col'] == '' for c in pn['chips'])
              and not any(c['on'] and c['col'] for c in pn['chips']),
              f"now={pn['now']} on={[c['col'] for c in pn['chips'] if c['on']]}")
        hexes = sorted(set(m['hex'] for m in ms))
        body_m = [m for m in ms if near(m['hex'], SILVER, 4) and m['m'] >= 0.5]
        red_m = [m for m in ms if near(m['hex'], '#c0392b', 30) or (lambda rr, gg, bb: rr > 110 and rr > gg + 45 and rr > bb + 45)(int(m['hex'][1:3], 16), int(m['hex'][3:5], 16), int(m['hex'][5:7], 16))]
        paint_m = [m for m in ms if m['m'] <= 0.05 and m['r'] >= 0.8 and m['hex'] in ('#b9bfc6', '#9aa3ab') or (m['m'] <= 0.02 and near(m['hex'], SILVER, 4))]
        check('3D 메쉬 — 몸통 은색 금속 #b9bfc6(금속성 0.62 · 거칠기 0.42)', len(body_m) >= 1,
              f'{len(body_m)}개 / 전체 {len(ms)}개 · 색 {hexes}')
        check('빨간(#c0392b) 메쉬 0 · 몸통이 도장 재질(금속성 0.02)로 그려진 메쉬 0', not red_m and not paint_m,
              f'red={len(red_m)} paint={len(paint_m)} · 상세 {sorted(set((m["hex"], m["m"]) for m in ms))}')
        check('userData.finish — painted false · color #b9bfc6',
              (sp.get('finish') or {}).get('painted') is False and (sp.get('finish') or {}).get('color') == SILVER,
              str(sp.get('finish')))
        shot(pg, 'preview-v135-yvalve-default.png')
        st = pixel_stats(os.path.join(ROOT, 'preview-v135-yvalve-default.png'), (420, 120, 940, 620))
        check('기본 스크린샷 픽셀 — 도장 빨강 0 · 회색 금속 보임', st and st['red'] == 0 and st['gray'] > 1000,
              str(st))

        # ══════════════════════════════════════════════════════════════════
        print('\n② 파랑(#3b82f6) 도장 → 몸통·캡 판 파랑 · [파랑] 칩 켜짐')
        chip(BLUE)
        sp2 = pg.evaluate('(id) => window.__app.__spec(id)', eid)
        pn2 = pg.evaluate('() => window.__app.__panel()')
        ms2 = pg.evaluate('(id) => window.__app.__meshList(id)', eid) or []
        blue_all = [m for m in ms2 if near(m['hex'], BLUE, 4)]
        blue_paint = [m for m in blue_all if m['m'] <= 0.1 and abs(m['r'] - 0.86) <= 0.02]
        fl_blue = [m for m in blue_all if m['flange']]
        fl_not_blue = [m for m in ms2 if m['flange'] and not near(m['hex'], BLUE, 4)]
        silver_left = [m for m in ms2 if near(m['hex'], SILVER, 4)]
        check('spec.color #3b82f6 · equipLineColor #3b82f6',
              (sp2.get('color') or '').lower() == BLUE and (sp2.get('line') or '').lower() == BLUE,
              f"{sp2.get('color')} / {sp2.get('line')}")
        check('패널 — 머리 #3b82f6 · [파랑] 칩 켜짐 · [기본] 꺼짐',
              (pn2['now'] or '').lower() == BLUE
              and any(c['on'] and c['col'] == BLUE for c in pn2['chips'])
              and not any(c['on'] and c['col'] == '' for c in pn2['chips']),
              f"now={pn2['now']}")
        check('파랑 도장 메쉬(금속성 0.02 · 거칠기 0.86) · 캡 판이면 파랑', len(blue_paint) >= 1,
              f'파랑 {len(blue_all)}개(도장 {len(blue_paint)} · 캡 판 {len(fl_blue)})')
        check('파랑 후 남은 은색 몸통 0 · 캡 판 중 비파랑 0', not silver_left and not fl_not_blue,
              f'silver={len(silver_left)} flangeNonBlue={len(fl_not_blue)}')
        check('userData.finish — painted true · #3b82f6',
              (sp2.get('finish') or {}).get('painted') is True and (sp2.get('finish') or {}).get('color') == BLUE,
              str(sp2.get('finish')))
        shot(pg, 'preview-v135-yvalve-blue.png')
        st2 = pixel_stats(os.path.join(ROOT, 'preview-v135-yvalve-blue.png'), (420, 120, 940, 620))
        check('파랑 스크린샷 픽셀 — 파랑 픽셀 보임 · 빨강 0', st2 and st2['blue'] > 1000 and st2['red'] == 0,
              str(st2))

        # ══════════════════════════════════════════════════════════════════
        print('\n③ [기본] 칩 → 은색·회색 금속(#b9bfc6) 복귀')
        chip('')
        sp3 = pg.evaluate('(id) => window.__app.__spec(id)', eid)
        pn3 = pg.evaluate('() => window.__app.__panel()')
        ms3 = pg.evaluate('(id) => window.__app.__meshList(id)', eid) or []
        blue_left = [m for m in ms3 if near(m['hex'], BLUE, 4)]
        silver3 = [m for m in ms3 if near(m['hex'], SILVER, 4) and m['m'] >= 0.5]
        check('spec.color #b9bfc6 · equipLineColor null',
              (sp3.get('color') or '').lower() == SILVER and sp3.get('line') is None,
              f"{sp3.get('color')} / {sp3.get('line')}")
        check('패널 — 머리 "재질색" · [기본] 칩 켜짐 · [파랑] 꺼짐',
              pn3['now'] == '재질색' and any(c['on'] and c['col'] == '' for c in pn3['chips'])
              and not any(c['on'] and c['col'] == BLUE for c in pn3['chips']),
              f"now={pn3['now']}")
        check('복귀 후 파랑 0 · 은색 금속 메쉬 복원', not blue_left and len(silver3) >= 1,
              f'blue={len(blue_left)} silver={len(silver3)}')
        check('userData.finish — painted false 복귀', (sp3.get('finish') or {}).get('painted') is False,
              str(sp3.get('finish')))
        shot(pg, 'preview-v135-yvalve-restored.png')
        st3 = pixel_stats(os.path.join(ROOT, 'preview-v135-yvalve-restored.png'), (420, 120, 940, 620))
        check('복귀 스크린샷 픽셀 — 파랑 0 · 빨강 0 · 회색 복원',
              st3 and st3['blue'] == 0 and st3['red'] == 0 and st3['gray'] > 1000, str(st3))

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 파란 펌프·파란 배관에 붙은 Y자 스트레이너 — 새 배치 [기본] 유지 · 복귀')
        ps = pg.evaluate('() => window.__app.__pumpStrainer()')
        yid = ps.get('yv')
        check('튜토리얼 명령 경로 — 펌프(파랑 #1f4f9b) + Y자 스트레이너 배치',
              bool(ps.get('pump')) and bool(yid) and (ps.get('pumpColor') or '').lower() == '#1f4f9b'
              and (ps.get('yvColor') or '').lower() == SILVER,
              f"pump={ps.get('pumpColor')} yvalve={ps.get('yvColor')} n={ps.get('n')} pipes={ps.get('pipes')}")
        if yid:
            # 파란 배관(수색 #3b82f6)을 흡입 쪽에 붙여 둔 상태로 만든다
            pg.evaluate("""(yid) => {
              const a = window.__app;
              const y = a.state.equipment.find((e) => e.id === yid);
              if (!y) return;
              const p = { id: 'pblue', kind: 'pipe', name: '파랑 배관', bore: '50A', material: 'carbon', color: '#3b82f6',
                points: [{ x: y.x - 0.9, y: y.y, z: y.z }, { x: y.x - (y.w || 0.2) / 2, y: y.y, z: y.z }] };
              a.state.pipes.push(p);
              a.rebuild();
            }""", yid)
            pg.evaluate(FRAME)
            pg.wait_for_timeout(200)
            pick(yid)
            sp4 = pg.evaluate('(id) => window.__app.__spec(id)', yid)
            pn4 = pg.evaluate('() => window.__app.__panel()')
            near_col = pg.evaluate("""(yid) => {
              const a = window.__app;
              const y = a.state.equipment.find((e) => e.id === yid);
              const ports = a.__store.equipConnectFaces(y) || [];
              const q = ports[0] && ports[0].tip;
              return q ? a.pipeColorNear({ x: q.x, y: q.y, z: q.z }, 0.05) : null;
            }""", yid)
            check('파란 배관이 붙어 있음(pipeColorNear = #3b82f6)', (near_col or '').lower() == BLUE, str(near_col))
            check('새 배치 — 기본색 #b9bfc6 · equipLineColor null · [기본] 칩 켜짐',
                  (sp4.get('color') or '').lower() == SILVER and sp4.get('line') is None
                  and pn4['now'] == '재질색' and any(c['on'] and c['col'] == '' for c in pn4['chips']),
                  f"color={sp4.get('color')} line={sp4.get('line')} now={pn4['now']}")
            ms4 = pg.evaluate('(id) => window.__app.__meshList(id)', yid) or []
            check('파란 배관 옆에서도 몸통은 은색 금속(파랑 0)',
                  any(near(m['hex'], SILVER, 4) and m['m'] >= 0.5 for m in ms4)
                  and not any(near(m['hex'], BLUE, 4) for m in ms4),
                  f"색 {sorted(set(m['hex'] for m in ms4))}")
            shot(pg, 'preview-v135-yvalve-bluepipe-default.png')
            chip(BLUE)
            pn4b = pg.evaluate('() => window.__app.__panel()')
            sp4b = pg.evaluate('(id) => window.__app.__spec(id)', yid)
            chip('')
            sp4c = pg.evaluate('(id) => window.__app.__spec(id)', yid)
            pn4c = pg.evaluate('() => window.__app.__panel()')
            check('파랑 칩 → #3b82f6 → [기본] → #b9bfc6 은색 복귀(파랑 아님)',
                  (sp4b.get('color') or '').lower() == BLUE and (sp4c.get('color') or '').lower() == SILVER
                  and sp4c.get('line') is None and pn4c['now'] == '재질색'
                  and any(c['on'] and c['col'] == '' for c in pn4c['chips']),
                  f"{sp4b.get('color')} → {sp4c.get('color')} / now={pn4c['now']}")
            shot(pg, 'preview-v135-yvalve-bluepipe-restored.png')

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 🎓 예시 도면 불러오기(실제 버튼 클릭) — Y자 스트레이너 기본색 등 회귀')
        pg.evaluate("() => { const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = ''; dw.hidden = false; } }")
        pg.wait_for_timeout(150)
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1500)
        pg.evaluate("() => { const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; } }")
        pg.evaluate(FRAME)
        ex = pg.evaluate("""() => {
          const a = window.__app;
          const S = a.__store;
          const eq = a.state.equipment.map((e) => ({ type: e.type, id: e.id, color: e.color, line: a.equipLineColor(e) }));
          const y = eq.find((x) => x.type === 'yvalve');
          return {
            n: eq.length, pipes: a.state.pipes.length, types: eq.map((x) => x.type),
            yv: y || null,
            yvFinish: y ? (a.__rootOf(y.id) && a.__rootOf(y.id).userData.finish) : null,
            yvMesh: y ? a.__meshList(y.id) : null,
          };
        }""")
        yv = ex.get('yv') or {}
        yms = ex.get('yvMesh') or []
        check('예시 도면 장비 5 · 배관 2 · yvalve 포함',
              ex['n'] == 5 and ex['pipes'] == 2 and 'yvalve' in ex['types'], f"{ex['types']} / 배관 {ex['pipes']}")
        check('예시 도면 Y자 스트레이너 #b9bfc6 · equipLineColor null · painted false',
              (yv.get('color') or '').lower() == SILVER and yv.get('line') is None
              and (ex.get('yvFinish') or {}).get('painted') is False,
              f"color={yv.get('color')} line={yv.get('line')} finish={ex.get('yvFinish')}")
        check('예시 도면 Y자 스트레이너 메쉬 빨강 0 · 은색 금속 있음',
              not any(near(m['hex'], '#c0392b', 30) for m in yms)
              and any(near(m['hex'], SILVER, 4) and m['m'] >= 0.5 for m in yms),
              f"색 {sorted(set(m['hex'] for m in yms))}")
        shot(pg, 'preview-v135-example.png')

        # 2D 전환 회귀(이 예시 도면으로)
        try:
            pg.evaluate("() => { window.__app.setMode('plan'); }")
            pg.evaluate(FRAME)
            pg.wait_for_timeout(500)
            mode2 = pg.evaluate('() => window.__app.mode')
            check('예시 도면 2D 평면 전환 에러 없음', mode2 == 'plan', str(mode2))
            shot(pg, 'preview-v135-example-2d.png')
            pg.evaluate("() => { const a = window.__app; if (a.setMode) a.setMode('3d'); }")
            pg.wait_for_timeout(200)
        except Exception as exc:
            check('예시 도면 2D 전환 에러 없음', False, str(exc)[:100])

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ 사진 34670 재현 — 150A 펌프 2라인: 엘보 출구 → 티 분기구(몇 cm 어긋남) 직선 잇기')
        ls = pg.evaluate('() => window.__app.__linkScene({ dx: 0.03, dy: 0.03, gap: 0.9 })')
        pg.wait_for_timeout(250)
        pg.evaluate('(p) => window.__app.__tap(p)', ls['B'])
        pg.wait_for_timeout(400)
        rt = pg.evaluate('() => window.__app.__route()')
        check('150A 엘보 출구 → 티 분기구 — 미리보기 뜸',
              'points' in rt and rt.get('barShown') and rt.get('bore') == '150A',
              rt.get('err', rt.get('info', ''))[:90])
        if 'points' in rt:
            dAB = sum((rt['points'][-1][i] - rt['points'][0][i]) ** 2 for i in range(3)) ** 0.5
            check('1순위 — 엘보 0개 · 한 줄 직관(미세 오차 흡수) · legBad 0 · 충돌 0',
                  rt['nElbows'] == 0 and abs(rt['len'] - dAB) < 0.002 and rt['legBad'] == 0
                  and rt['colCount'] == 0 and len(rt['points']) == 2 and rt['absorbed'],
                  f"el={rt['nElbows']} len={rt['len']} abs={rt['absorbed']} legBad={rt['legBad']} col={rt['colCount']} pts={rt['points']}")
            check('미리보기 바 문구 — "엘보" 없음 · 150A · 0.9m',
                  '엘보' not in rt['info'] and '150A' in rt['info'] and '0.9m' in rt['info'], rt['info'])
            print('   후보 전체:', rt['nCands'], '길')
            shot(pg, 'preview-v135-link-straight.png')
            ck = pg.evaluate('() => window.__app.__commit()')
            pg.wait_for_timeout(350)
            ok_pipe = (ck.get('nPipes') == 1 and (ck.get('pipes') or [{}])[0].get('bore') == '150A')
            check('확정 — 배관 1개(150A) · 엘보 0개', ok_pipe and ck.get('nElbows') == 0,
                  f"pipes={ck.get('nPipes')} elbows={ck.get('nElbows')} {ck.get('toast', '')[:50]}")
            shot(pg, 'preview-v135-link-straight-committed.png')

        # ── ⑥-2 정확히 일직선(dx=dy=0)은 예전처럼 엘보 0개 직선 그대로 (회귀)
        ls0 = pg.evaluate('() => window.__app.__linkScene({ dx: 0, dy: 0, gap: 0.9 })')
        pg.wait_for_timeout(250)
        pg.evaluate('(p) => window.__app.__tap(p)', ls0['B'])
        pg.wait_for_timeout(350)
        rt0 = pg.evaluate('() => window.__app.__route()')
        check('회귀 — 정확히 일직선(0·0cm)은 엘보 0개 직선 1개',
              'points' in rt0 and rt0['nElbows'] == 0 and rt0['len'] >= 0.899 and rt0['nCands'] == 1
              and rt0['colCount'] == 0,
              f"el={rt0.get('nElbows')} len={rt0.get('len')} cands={rt0.get('nCands')} pts={rt0.get('points')}")
        pg.evaluate('() => window.__app.cancelLinkRoute()')

        # ── ⑥-3 중간 오프셋(20cm·10cm) — 45° 엘보 2개 오프셋 · legBad 0
        ls2 = pg.evaluate('() => window.__app.__linkScene({ dx: 0.2, dy: 0.1, gap: 0.9 })')
        pg.wait_for_timeout(250)
        pg.evaluate('(p) => window.__app.__tap(p)', ls2['B'])
        pg.wait_for_timeout(400)
        rt2 = pg.evaluate('() => window.__app.__route()')
        check('중간 오프셋(20·10cm) — 45° 엘보 2개 오프셋 경로(짧음 · legBad 0 · 충돌 0)',
              'points' in rt2 and rt2['nElbows'] == 2 and rt2['legBad'] == 0 and rt2['colCount'] == 0
              and all(e['type'] == 'elbow45' for e in rt2['elbows']) and rt2['len'] < 1.05 and rt2['jog45'],
              f"el={rt2.get('nElbows')} types={[e['type'] for e in rt2.get('elbows', [])]} len={rt2.get('len')} legBad={rt2.get('legBad')} col={rt2.get('colCount')} pts={rt2.get('points')}")
        shot(pg, 'preview-v135-link-jog45.png')
        if 'points' in rt2:
            ck2 = pg.evaluate('() => window.__app.__commit()')
            pg.wait_for_timeout(300)
            check('45° 오프셋 확정 — 45° 엘보 2개 · 배관 3개(입구 직관·대각관·출구 직관)',
                  ck2.get('nElbows') == 2 and all(e['type'] == 'elbow45' for e in ck2.get('elbows', [])) and ck2.get('nPipes') == 3,
                  f"pipes={ck2.get('nPipes')} elbows={[(e['type'], e['bore']) for e in ck2.get('elbows', [])]}")
            shot(pg, 'preview-v135-link-jog45-committed.png')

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
    print(f'\n=== v135 검증 결과: {npass}/{len(results)} PASS ===')
    if npass != len(results):
        print('FAIL 항목:')
        for name, ok, detail in results:
            if not ok:
                print('  -', name, '—', detail)


if __name__ == '__main__':
    main()
