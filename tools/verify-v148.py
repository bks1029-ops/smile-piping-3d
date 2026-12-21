#!/usr/bin/env python3
"""이지배관 v148(v1.0.59 · versionCode 61) 검증 — 🎯 이쪽 보게 돌리기 · 대각선 🔗 연결 · ➡️ 늘리기 길이 수정 · 속성창 스크롤 고정.

  ⓪ 파일: js 13파일 esprima · index `?v=148` 2곳(`?v=147` 0) · js `?v=148`(6파일) · #appVer v148 ·
       version.json 1.0.59/61/v148 · APK 크기·MD5·badging · AAB · download.html v1.0.59 ·
       build.gradle 61/1.0.59 · version-log v148 · docs/android-app.md · 코드 표식 · APK assets
  ① 🎯 이쪽 보게 돌리기(티) — 대각선 30° 에코라인 100A 위 TE-124 티(50A 분기)에 `data-act="pickaim"` 버튼 →
       #pickBar 열림 · 3D에서 엘보 끝 톡 → 분기 포트가 그 끝을 정확히 바라봄(내적 ≥ 0.999, roll 90°) · 토스트 각도 ·
       되돌리기 1회 복원(roll 제거 · 분기 위 [0,1,0])
  ①b 🎯 이쪽 보게 돌리기(외벽 소켓) — 150A 헤더 위 25A 용접 소켓(위) → 앞(+Z) 대상 톡 → normal [0,0,1] 공전 ·
       외벽 밀착 유지(z=0.0826) · 되돌리기 복원([0,1,0] · y=0.8826)
  ②a 대각선 🔗 연결(일직선) — 티 분기(대각 30°, roll 90) ↔ 50A 엘보 입구 끝 → 미리보기(점선) · 후보 0엘보 직관 ·
       [🔗 연결] 확정 → 새 배관 시작=분기 끝 · 끝=엘보 면 0.0mm · 토스트
  ②b 대각선 🔗 연결(꺾임 65°) — 티 분기 ↔ 다른 각도의 50A 엘보 끝 → 후보에 65° 회전 엘보(임의 각도) ·
       확정 → 새 배관 2개 + bend≈65 엘보 1개 · 모든 접합 0.0mm(티 분기·엘보 양끝·도착 엘보 면)
  ③ ➡️ 부품 길이만큼 늘리기(push) 길이 검사 — 200mm 100A 배관 + 면간 210mm 티 분기관:
       trim 정상 거절(310mm 이상 필요, 상태 그대로) · push 성공(앞 100mm · 뒤 100mm ≥ 50mm · 틀 0.0mm ·
       전체 +210mm) · 되돌리기 1회 복원 · 긴 배관(1000mm) trim 회귀 정상
  ④ 속성창 스크롤 고정 — propBody를 아래로 스크롤해 ←·→ 버튼이 보이게 한 뒤 ←·→ 5회 연속 실제 클릭 →
       propBody.scrollTop 변화 0px(±1px) · overflow-anchor none · 위치는 실제로 이동
  ⑤ v147 회귀 — 150A 배관 외벽 25A 용접 소켓 꽂기(미절단 · y=0.8826 · side) · 끼워넣기 목록(union 없음) ·
       v146 직선 맞춤 버튼 · 가상 연장선 ±6m · 예시 도면 · 콘솔·페이지 에러 0
  ⑥ 프리뷰 스크린샷(preview-v148-aim-link.png · preview-v148-push-short.png)

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v148.py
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

PORT = 8992
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.59'
CODE = 61
WEB = 'v148'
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
  window.__toast = () => { const el = document.querySelector('#toastHost .toast'); return el ? el.textContent : ''; };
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
  window.__d3 = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z);
  // 대각선 30° 에코라인 100A + TE-124 티(100A×50A, dir 30°) + 50A 엘보(입구 면 = T, 엘보가 티 반대쪽을 봄)
  window.__sceneDiag = (opt) => {
    const o = opt || {};
    const a = window.__app, st = window.__store;
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute(); a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const th30 = 30 * Math.PI / 180;
    const u = { x: Math.cos(th30), y: 0, z: Math.sin(th30) };            // 에코라인 진행 방향
    const e2 = { x: -Math.sin(th30), y: 0, z: Math.cos(th30) };          // u × 위 — 티 분기가 향할 수평 대각 방향
    const C = { x: 0, y: 0.8, z: 0 };
    const d = (v, s) => ({ x: C.x + v.x * s, y: C.y + v.y * s, z: C.z + v.z * s });
    const p = st.makePipe({ name: '에코라인', bore: '100A', material: 'carbon', conn: 'none',
      points: [d(u, -1.4), d(u, 1.4)] });
    const tee = st.makeEquipment('tee', { name: 'TE-124 티 분기', x: C.x, y: C.y, z: C.z, bore: '100A', bore2: '50A',
      dir: [u.x, u.y, u.z], branch: 'up' });
    a.state.pipes.push(p); a.state.equipment.push(tee);
    const face = st.elbowDims('elbow', '50A').face;
    let T, el = null;
    if (o.bendDeg) {
      // 꺾임 각도: 분기 방향(e2)에서 bend 만큼 위로 꺾여 들어오는 엘보 — 직선이 C + e2 에서 만난다
      const th = o.bendDeg * Math.PI / 180;
      const t = { x: e2.x * Math.cos(th), y: Math.sin(th), z: e2.z * Math.cos(th) };
      const Cb = d(e2, 0.6);
      T = { x: Cb.x + t.x * 0.4, y: Cb.y + t.y * 0.4, z: Cb.z + t.z * 0.4 };
      const Ec = { x: T.x + t.x * face, y: T.y + t.y * face, z: T.z + t.z * face };
      el = st.makeEquipment('elbow', { name: 'EL-102 엘보', x: Ec.x, y: Ec.y, z: Ec.z, bore: '50A',
        inDir: [-t.x, -t.y, -t.z], outDir: [0, 1, 0], color: '#2f6fed' });
      a.state.equipment.push(el);
      window.__tDir = t;
    } else {
      T = d(e2, 0.55);
      const Ec = { x: T.x + e2.x * face, y: T.y, z: T.z + e2.z * face };
      el = st.makeEquipment('elbow', { name: 'EL-101 엘보', x: Ec.x, y: Ec.y, z: Ec.z, bore: '50A',
        inDir: [-e2.x, 0, -e2.z], outDir: [0, 1, 0], color: '#2f6fed' });
      a.state.equipment.push(el);
    }
    a.rebuild();
    window.__T = T; window.__u = u; window.__e2 = e2; window.__C = C;
    window.__teeId = tee.id; window.__elId = el.id;
    return { T, u, e2, C, face, teeId: tee.id, elId: el.id,
      br: st.teePorts(tee).find((x) => x.nid === 'branch'),
      elPorts: st.equipConnectFaces(el).map((x) => ({ nid: x.nid, tip: x.tip, axis: x.axis })) };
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


def insert_groups_block(src):
    i = src.find('const INSERT_GROUPS = [')
    if i < 0:
        return ''
    j = src.find('\n];', i)
    return src[i:j + 3] if j > 0 else ''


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
    check('index.html ?v=148 2곳(css·main.js) · ?v=147 없음',
          idx.count('?v=148') == 2 and '?v=147' not in idx,
          f"v148={idx.count('?v=148')} v147={idx.count('?v=147')}")
    stale = [f for f in js_files if '?v=147' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=148' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=147 없음 · ?v=148 사용(6파일)', not stale and len(used) == 6,
          f'v148 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v148 · 웹 v148 · 앱 v1.0.59)',
          'id="appVer"' in idx and '>v148<' in idx and '웹 v148 · 앱 v1.0.59' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.59 / 61 / v148',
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
    check('downloads/easypipe.apk = easypipe-v1.0.59.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.59 링크 · 1.0.58 없음', 'easypipe-v1.0.59.apk' in dl and '1.0.58' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 61 / 1.0.59',
          'versionCode = 61' in gr and 'versionName = "1.0.59"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v148(1.0.59) 항목', '| **148** | **1.0.59**' in logtxt)
    check('docs/android-app.md 최신 1.0.59 / 61', 'versionCode `61` · versionName `1.0.59`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    mn = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    check('main.js — 🎯 이쪽 보게 돌리기 표식 (pickaim 버튼 · togglePickAim · tryPickAimAt · turnTeeBranchTo · turnSideFittingTo)',
          'data-act="pickaim"' in mn and 'togglePickAim(' in mn and 'tryPickAimAt(' in mn
          and 'turnTeeBranchTo(' in mn and 'turnSideFittingTo(' in mn and 'pickAimBar(' in mn
          and '🎯 이쪽 보게 돌리기' in mn and 'skipEquipId' in mn and 'pickAimId' in mn)
    check('main.js — 대각선 🔗 연결 표식 (dirUnit · diagFrom · diagTo · anyBend · hasToDir · bend 전달)',
          'const dirUnit =' in mn and 'const diagFrom =' in mn and 'const diagTo =' in mn
          and 'anyBend: true' in mn and 'const hasToDir =' in mn and 'bend: eb.bend' in mn
          and 'const anyBend = !!(opts && opts.anyBend);' in mn and 'emitStub(' in mn)
    check('main.js — 늘리기(push) 길이 검사 수정 표식',
          'const need = push ? INSERT_MIN_SIDE * 2 : (span + INSERT_MIN_SIDE * 2);' in mn
          and 'const s = push\n      ? Math.min(Math.max(want, seg.acc + INSERT_MIN_SIDE), seg.acc + seg.L - INSERT_MIN_SIDE)' in mn
          and '를 늘려 넣기에는 배관이 짧습니다' in mn)
    check('main.js — 속성창 스크롤 고정 표식 (prevScroll · keepScroll · rAF 복원)',
          'const prevScroll = (!wasHidden && body) ? body.scrollTop : null;' in mn
          and 'const keepScroll = () =>' in mn and 'keepScroll();' in mn
          and 'body.scrollTop = prevScroll;' in mn
          and mn.count('requestAnimationFrame(() => { if ($(\'#propBody\') === body) body.scrollTop = prevScroll; });') == 1)
    st = open(os.path.join(ROOT, 'js/store.js'), encoding='utf-8').read()
    check('store.js — makeEquipment 임의 각도 엘보 bend 지원 표식',
          'const bendV = Number(o.bend);' in st and 'const anyBend = Number.isFinite(bendV)' in st
          and 'spec.bend = Math.round(bendV * 10) / 10;' in st)
    cs = open(os.path.join(ROOT, 'css/style.css'), encoding='utf-8').read()
    check('style.css — overflow-anchor: none 표식 (#propBody · .mv-readout)',
          '#propBody { overflow-anchor: none; }' in cs and '.mv-readout, .pick-align-hint, .pick-aim-hint { overflow-anchor: none; }' in cs)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 61 / 1.0.59',
          "versionCode='61'" in apk_badging and "versionName='1.0.59'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        s2 = z.read('assets/js/store.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — v148 · togglePickAim · turnTeeBranchTo · keepScroll · ?v=147 없음',
              '?v=148' in m and 'togglePickAim' in m and 'turnTeeBranchTo' in m and 'keepScroll' in m
              and 'anyBend' in m and 'const bendV = Number(o.bend);' in s2 and 'v148' in i2
              and '?v=147' not in m and '?v=147' not in i2)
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
        pg.goto(f'{base}/index.html?v=148', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); localStorage.removeItem('smilePiping3D.autosave'); localStorage.removeItem('smilePiping3D.magnet'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        vp = pg.viewport_size
        check('뷰포트 390×844 모바일', vp['width'] == 390 and vp['height'] == 844, str(vp))
        pg.evaluate(SETUP)
        pg.evaluate("async (n) => { window.__store = await import('./js/store.js?v=' + n); }", '148')

        # ══════════════════════════════════════════════════════════════════
        print('\n① 🎯 이쪽 보게 돌리기 — 대각선 에코라인 위 TE-124 티 → 엘보 입구 끝')
        diag = pg.evaluate("() => window.__sceneDiag()")
        pg.evaluate("() => window.__camAt(1.6, 2.4, 2.4, 0.1, 0.9, 0.1)")
        pg.wait_for_timeout(350)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__teeId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(250)
        btn0 = pg.evaluate("""() => { const b = document.querySelector('#propBody [data-act="pickaim"]');
          return { ok: !!b, text: b ? b.textContent.trim() : '', title: b ? b.title : '',
            pipeHasIt: !!document.querySelector('#propBody [data-act="pickaim"]') }; }""")
        check('티 속성창에 `🎯 이쪽 보게 돌리기` 버튼 (data-act="pickaim")',
              btn0['ok'] and '🎯 이쪽 보게 돌리기' in btn0['text'] and '분기' in btn0['title'], str(btn0)[:160])
        um0 = pg.evaluate("() => window.__app.undoStack ? window.__app.undoStack.length : -1")
        pg.evaluate("() => document.querySelector('#propBody [data-act=\"pickaim\"]').click()")
        pg.wait_for_timeout(250)
        armed = pg.evaluate("""() => ({ aim: window.__app.pickAimId, barHidden: document.querySelector('#pickBar').hidden,
          info: document.querySelector('#pickBarInfo').textContent, on: document.querySelector('#propBody [data-act="pickaim"]').classList.contains('on'),
          hint: (document.querySelector('#propBody .pick-aim-hint') || {}).textContent || '', toast: window.__toast() })""")
        check('버튼 클릭 → #pickBar 열림(안내 문구) · pickAimId = 티 · 버튼 켜짐 · 힌트 표시',
              armed['aim'] == diag['teeId'] and not armed['barHidden'] and '이쪽 보게 돌리기' in armed['info']
              and armed['on'] and '톡 누르세요' in armed['hint'] and '이쪽 보게 돌리기' in armed['toast'],
              str(armed)[:220])
        scr = pg.evaluate("() => window.__screenOf(window.__T)")
        pg.evaluate("(s) => window.__app.handleCanvasTap({ clientX: s.x, clientY: s.y })", scr)
        pg.wait_for_timeout(350)
        t1 = pg.evaluate("""() => { const a = window.__app, st = window.__store, T = window.__T, C = window.__C;
          const tee = a.state.equipment.find((e) => e.type === 'tee');
          const br = st.teePorts(tee).find((p) => p.nid === 'branch');
          const want = { x: T.x - C.x, y: T.y - C.y, z: T.z - C.z };
          const wl = Math.hypot(want.x, want.y, want.z);
          const dot = (br.axis.x * want.x + br.axis.y * want.y + br.axis.z * want.z) / wl;
          return { roll: tee.roll == null ? null : tee.roll, axis: br.axis, tip: br.tip, dot,
            toast: window.__toast(), pickAimId: a.pickAimId, barHidden: document.querySelector('#pickBar').hidden,
            undo: a.undoStack.length, want, e2: window.__e2 }; }""")
        check('분기 포트가 엘보 입구 끝을 정확히 바라봄 — 내적 ≥ 0.999 · roll 90° · 분기 축 = e2(-0.5, 0, 0.866)',
              t1['dot'] >= 0.999 and abs(t1['dot'] - 1) < 1e-3 and t1['roll'] == 90
              and abs(t1['axis']['x'] - t1['e2']['x']) < 0.002 and abs(t1['axis']['y']) < 0.002
              and abs(t1['axis']['z'] - t1['e2']['z']) < 0.002,
              f"dot={t1['dot']:.6f} roll={t1['roll']} axis={t1['axis']}")
        check('토스트 각도 안내 + 모드 해제 · 되돌리기 1회 쌓임',
              '바라보게' in t1['toast'] and '90°' in t1['toast'] and '되돌리기' in t1['toast']
              and t1['pickAimId'] is None and t1['barHidden'] and t1['undo'] == um0 + 1,
              f"toast={t1['toast'][:70]} undo={t1['undo']}/{um0}")
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        u1 = pg.evaluate("""() => { const a = window.__app, st = window.__store;
          const tee = a.state.equipment.find((e) => e.type === 'tee');
          return { roll: tee.roll == null ? null : tee.roll, axis: st.teePorts(tee).find((p) => p.nid === 'branch').axis }; }""")
        check('되돌리기 1회 → roll 제거 · 분기 위([0,1,0]) 복원',
              u1['roll'] is None and abs(u1['axis']['x']) < 0.002 and abs(u1['axis']['y'] - 1) < 0.002 and abs(u1['axis']['z']) < 0.002,
              str(u1))
        pg.evaluate("() => { const a = window.__app; const tee = a.state.equipment.find((e) => e.type === 'tee'); tee.roll = 90; a.rebuild(); a.select('equipment', tee.id); }")
        pg.wait_for_timeout(150)

        # ══════════════════════════════════════════════════════════════════
        print('\n①b 🎯 이쪽 보게 돌리기 — 150A 헤더 위 25A 용접 소켓(위) → 앞(+Z) 대상')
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
          a.select('equipment', sk.id); a.propsGuardUntil = 0; a.propsGhostUntil = 0;
        }""")
        pg.evaluate("() => window.__camAt(1.9, 1.9, 2.0, 0.0, 0.86, 0.1)")
        pg.wait_for_timeout(350)
        has_sk_btn = pg.evaluate("() => !!document.querySelector('#propBody [data-act=\"pickaim\"]')")
        pg.evaluate("() => document.querySelector('#propBody [data-act=\"pickaim\"]').click()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__skTarget)")
        pg.wait_for_timeout(350)
        sk1 = pg.evaluate("""() => { const a = window.__app; const sk = a.state.equipment[0];
          return { has: true, normal: sk.normal, x: sk.x, y: sk.y, z: sk.z, wallR: sk.wallR,
            toast: window.__toast(), undo: a.undoStack.length }; }""")
        check('외벽 소켓에도 같은 버튼 · 앞(+Z) 대상 톡 → normal [0,0,1] 공전 · 외벽 밀착(z=0.0826) 유지',
              has_sk_btn and sk1['normal'] == [0, 0, 1] and abs(sk1['normal'][0]) < 0.002
              and abs(sk1['y'] - 0.8) < 0.002 and abs(sk1['x']) < 0.002 and abs(sk1['z'] - 0.0826) < 0.001
              and abs(sk1['wallR'] - 0.0826) < 0.001 and '공전' in sk1['toast'] and '바라보게' in sk1['toast'],
              str(sk1)[:220])
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        sk2 = pg.evaluate("() => { const sk = window.__app.state.equipment[0]; return { normal: sk.normal, y: sk.y, z: sk.z }; }")
        check('되돌리기 1회 → 소켓 normal [0,1,0] · 자리 (0, 0.8826, 0) 복원',
              sk2['normal'] == [0, 1, 0] and abs(sk2['y'] - 0.8826) < 0.001 and abs(sk2['z']) < 0.002, str(sk2))

        # ══════════════════════════════════════════════════════════════════
        print('\n②a 대각선 🔗 연결(일직선) — 티 분기(대각 30°·roll 90) ↔ 50A 엘보 입구 끝')
        pg.evaluate("() => { window.__sceneDiag(); const a = window.__app; const tee = a.state.equipment.find((e) => e.type === 'tee'); tee.roll = 90; a.rebuild(); window.__camAt(1.6, 2.4, 2.4, 0.1, 0.9, 0.1); }")
        pg.wait_for_timeout(400)
        lk0 = pg.evaluate("""() => { const a = window.__app; const tee = a.state.equipment.find((e) => e.type === 'tee');
          a.select('equipment', tee.id); a.portContinue('branch'); a.setLinkMode(true);
          return { cur: { ...a.cmdCursor }, bore: a.cmdBore, fromDir: a.outDirAtCursor(a.cmdCursor), link: a.linkMode }; }""")
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__tapAt(window.__T)")
        pg.wait_for_timeout(350)
        r2 = pg.evaluate("""() => { const a = window.__app; const st = a.linkRoute;
          if (!st) return { err: 'no linkRoute', toast: window.__toast() };
          const r = st.cands[st.index];
          const u = (p, q) => { const l = Math.hypot(q.x - p.x, q.y - p.y, q.z - p.z) || 1; return { x: (q.x - p.x) / l, y: (q.y - p.y) / l, z: (q.z - p.z) / l }; };
          const last = u(r.points[r.points.length - 2], r.points[r.points.length - 1]);
          const first = u(r.points[0], r.points[1]);
          const dotT = last.x * st.toDir.x + last.y * st.toDir.y + last.z * st.toDir.z;
          const dotF = first.x * st.fromDir.x + first.y * st.fromDir.y + first.z * st.fromDir.z;
          return { ncands: st.cands.length, n: r.points.length, elbows: (r.elbows || []).length, runs: (r.runs || []).length,
            len: r.len, dotT, dotF, pts: r.points, fromDir: st.fromDir, toDir: st.toDir, bore: st.bore,
            info: document.querySelector('#linkBarInfo').textContent, barHidden: document.querySelector('#linkBar').hidden,
            preview: !!a.linkPreviewObj, cands: st.cands.map((c) => ({ el: (c.elbows || []).length, n: c.points.length, score: +(c.score || 0).toFixed(2), bends: (c.elbows || []).map((e) => e.bend) })) }; }""")
        m0 = pg.evaluate("() => window.__app.state.pipes.length")
        e0 = pg.evaluate("() => window.__app.state.equipment.length")
        check('대각 fromDir/toDir → 미리보기 점선 · linkBar · 후보 0엘보 직관(점 2개) · 첫 구간·마지막 구간 방향 일치',
              'err' not in r2 and r2['preview'] and not r2['barHidden'] and '50A' in r2['info']
              and r2['n'] == 2 and r2['elbows'] == 0 and r2['runs'] == 1
              and r2['dotT'] >= 0.999 and r2['dotF'] >= 0.999 and abs(r2['len'] - 0.4605) < 0.01,
              str(r2)[:260])
        if 'err' not in r2:
            pg.evaluate("() => window.__app.commitLinkRoute()")
            pg.wait_for_timeout(350)
            c2 = pg.evaluate("""() => { const a = window.__app, st = window.__store, d3 = window.__d3;
              const tee = a.state.equipment.find((e) => e.type === 'tee');
              const br = st.teePorts(tee).find((p) => p.nid === 'branch');
              const el = a.state.equipment.find((e) => e.type === 'elbow' && e.id !== window.__elId);
              const el0 = a.state.equipment.find((e) => e.id === window.__elId);
              const np = a.state.pipes.filter((p) => p.name !== '에코라인');
              const ep0 = st.equipConnectFaces(el0)[0].tip;
              const last = np.length ? np[np.length - 1].points : [];
              return { newPipes: np.length, newEq: a.state.equipment.length - 2, bend: el ? (el.bend == null ? null : el.bend) : 'no-elbow',
                gTee: np.length ? d3(np[0].points[0], br.tip) : 9,
                gEnd: last.length ? d3(last[last.length - 1], ep0) : 9,
                toast: window.__toast(), barHidden: document.querySelector('#linkBar').hidden, link: a.linkRoute }; }""")
            check('확정 → 0엘보 직관 1개(대각 50A) · 시작=티 분기 끝 0.0mm · 끝=엘보 입구 면 0.0mm · 엘보 추가 없음',
                  c2['newPipes'] == 1 and c2['newEq'] == 0 and c2['bend'] == 'no-elbow'
                  and c2['gTee'] < 0.001 and c2['gEnd'] < 0.001 and '연결했습니다' in c2['toast']
                  and c2['barHidden'] and c2['link'] is None,
                  f"pipes={c2['newPipes']} eq={c2['newEq']} gTee={c2['gTee']:.5f} gEnd={c2['gEnd']:.5f} toast={c2['toast'][:60]}")

        # ══════════════════════════════════════════════════════════════════
        print('\n②b 대각선 🔗 연결(꺾임 65°) — 티 분기 ↔ 다른 각도의 50A 엘보 끝 → 65° 회전 엘보')
        pg.evaluate("() => { window.__sceneDiag({ bendDeg: 65 }); const a = window.__app; const tee = a.state.equipment.find((e) => e.type === 'tee'); tee.roll = 90; a.rebuild(); window.__camAt(1.6, 2.4, 2.4, 0.1, 0.9, 0.1); }")
        pg.wait_for_timeout(400)
        pg.evaluate("""() => { const a = window.__app; const tee = a.state.equipment.find((e) => e.type === 'tee');
          a.select('equipment', tee.id); a.portContinue('branch'); a.setLinkMode(true); }""")
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__tapAt(window.__T)")
        pg.wait_for_timeout(350)
        r3 = pg.evaluate("""() => { const a = window.__app; const st = a.linkRoute;
          if (!st) return { err: 'no linkRoute', toast: window.__toast() };
          const r = st.cands[st.index];
          const u = (p, q) => { const l = Math.hypot(q.x - p.x, q.y - p.y, q.z - p.z) || 1; return { x: (q.x - p.x) / l, y: (q.y - p.y) / l, z: (q.z - p.z) / l }; };
          const last = u(r.points[r.points.length - 2], r.points[r.points.length - 1]);
          const first = u(r.points[0], r.points[1]);
          const dotT = last.x * st.toDir.x + last.y * st.toDir.y + last.z * st.toDir.z;
          const dotF = first.x * st.fromDir.x + first.y * st.fromDir.y + first.z * st.fromDir.z;
          return { ncands: st.cands.length, n: r.points.length, elbows: (r.elbows || []).length,
            bends: (r.elbows || []).map((e) => ({ type: e.type, bend: e.bend, face: e.face, at: e.at })),
            runs: (r.runs || []).length, len: r.len, dotT, dotF, pts: r.points, preview: !!a.linkPreviewObj,
            cands: st.cands.map((c) => ({ el: (c.elbows || []).length, n: c.points.length, score: +(c.score || 0).toFixed(2), bends: (c.elbows || []).map((e) => Math.round(e.bend * 10) / 10) })) }; }""")
        check('비스듬한 꺾임(65°) → 후보에 임의 각도 회전 엘보(bend≈65 · type elbow) · 첫·마지막 구간 방향 일치',
              'err' not in r3 and r3['preview'] and r3['elbows'] >= 1 and r3['n'] >= 3
              and r3['dotT'] >= 0.999 and r3['dotF'] >= 0.999
              and any(abs(e['bend'] - 65) <= 1.0 and e['type'] == 'elbow' for e in r3['bends'])
              and max(abs(e['bend'] - 65) for e in r3['bends']) <= 1.0,
              str(r3)[:300])
        if 'err' not in r3:
            pg.evaluate("() => window.__app.commitLinkRoute()")
            pg.wait_for_timeout(400)
            c3 = pg.evaluate("""() => { const a = window.__app, st = window.__store, d3 = window.__d3;
              const tee = a.state.equipment.find((e) => e.type === 'tee');
              const br = st.teePorts(tee).find((p) => p.nid === 'branch');
              const el0 = a.state.equipment.find((e) => e.id === window.__elId);
              const els = a.state.equipment.filter((e) => e.type === 'elbow' && e.id !== window.__elId);
              const np = a.state.pipes.filter((p) => p.name !== '에코라인');
              const ends = (p) => [p.points[0], p.points[p.points.length - 1]];
              let gaps = [];
              // 티 분기 끝 ↔ 새 배관 끝
              let gT = 9; np.forEach((p) => ends(p).forEach((q) => { gT = Math.min(gT, d3(q, br.tip)); })); gaps.push(gT);
              // 새 엘보 양쪽 면 ↔ 새 배관 끝 / 도착 엘보 입구
              els.forEach((e) => st.equipConnectFaces(e).forEach((f) => { let mn = 9;
                np.forEach((p) => ends(p).forEach((q) => { mn = Math.min(mn, d3(q, f.tip)); }));
                st.equipConnectFaces(el0).forEach((f0) => { mn = Math.min(mn, d3(f0.tip, f.tip)); });
                gaps.push(mn); }));
              let gE = 9; np.forEach((p) => ends(p).forEach((q) => st.equipConnectFaces(el0).forEach((f0) => { gE = Math.min(gE, d3(q, f0.tip)); }))); gaps.push(gE);
              return { newPipes: np.length, newEls: els.map((e) => ({ name: e.name, bend: e.bend, w: e.w, inDir: e.inDir, outDir: e.outDir })),
                gaps, maxGap: Math.max(...gaps), toast: window.__toast(),
                pipes: np.map((p) => ({ name: p.name, pts: p.points, bore: p.bore })), barHidden: document.querySelector('#linkBar').hidden }; }""")
            check('확정 → 새 배관 2개 · 65° 회전 엘보 1개(bend≈65 · 이름 `65° 엘보`) · 모든 접합 0.0mm(최대 틈 < 0.002m)',
                  c3['newPipes'] == 2 and len(c3['newEls']) == 1 and abs(c3['newEls'][0]['bend'] - 65) <= 1.0
                  and '65° 엘보' in c3['newEls'][0]['name'] and c3['maxGap'] < 0.002
                  and '연결했습니다' in c3['toast'] and '엘보 1개' in c3['toast'] and c3['barHidden'],
                  f"pipes={c3['newPipes']} els={c3['newEls']} gaps={[round(g,5) for g in c3['gaps']]} toast={c3['toast'][:70]}")

        # ══════════════════════════════════════════════════════════════════
        print('\n③ ➡️ 부품 길이만큼 늘리기(push) 길이 검사 — 200mm 100A 배관 + 면간 210mm 티 분기관')
        r4 = pg.evaluate("""() => { const a = window.__app, st = window.__store;
          try { a.closeModal(); } catch (e) {}
          a.cancelLinkRoute(); a.clearSelection(); a.setMode('3d', true);
          a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
          const p = st.makePipe({ name: '100A 배관', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: 0, y: 0.8, z: 0 }, { x: 0.2, y: 0.8, z: 0 }] });
          a.state.pipes.push(p); a.rebuild(); a.select('pipe', p.id);
          a.insertIntoPipe('tee', null, 'trim');
          const tTrim = window.__toast();
          const afterTrim = { eq: a.state.equipment.length, pipes: a.state.pipes.length, len: st.pipeLength(a.state.pipes[0].points) };
          a.insertIntoPipe('tee', null, 'push');
          const tPush = window.__toast();
          const fit = a.state.equipment[0];
          const faces = st.equipConnectFaces(fit);
          const pipes = a.state.pipes.map((x) => ({ id: x.id, name: x.name, pts: x.points }));
          const d3 = window.__d3;
          const len = (pts) => st.pipeLength(pts);
          return { tTrim, afterTrim, tPush, eq: a.state.equipment.map((e) => ({ type: e.type, w: e.w, x: e.x, y: e.y, z: e.z })),
            faces: faces.map((f) => ({ nid: f.nid, tip: f.tip })), pipes,
            lens: pipes.map((x) => len(x.pts)),
            jL: faces.length ? d3(pipes[0].pts[pipes[0].pts.length - 1], faces.find((f) => f.nid === 'runA').tip) : 9,
            jR: faces.length ? d3(pipes[1].pts[0], faces.find((f) => f.nid === 'runB').tip) : 9,
            undo: a.undoStack.length, sel: a.selection }; }""")
        check('trim 모드 — 200mm 배관에서 정상 거절(`310mm 이상이어야` · 상태 그대로 1구간 200mm)',
              '배관이 짧습니다' in r4['tTrim'] and '310mm' in r4['tTrim'] and r4['afterTrim']['eq'] == 0
              and r4['afterTrim']['pipes'] == 1 and abs(r4['afterTrim']['len'] - 0.2) < 1e-6,
              str(r4['tTrim'])[:90])
        check('push 모드 — 면간 210mm 티 성공 · 앞 100mm + 뒤 100mm(둘 다 ≥ 50mm) · 틈 runA/runB 0.0mm · 전체 +210mm',
              '끼우고 뒤를 밀었습니다' in r4['tPush'] and '전체 +210mm' in r4['tPush']
              and len(r4['eq']) == 1 and r4['eq'][0]['type'] == 'tee' and abs(r4['eq'][0]['w'] - 0.21) < 1e-6
              and len(r4['pipes']) == 2 and len(r4['faces']) == 3
              and abs(r4['lens'][0] - 0.1) < 0.001 and abs(r4['lens'][1] - 0.1) < 0.001
              and r4['lens'][0] >= 0.05 and r4['lens'][1] >= 0.05
              and r4['jL'] < 0.001 and r4['jR'] < 0.001,
              f"toast={r4['tPush'][:60]} lens={[round(x,4) for x in r4['lens']]} jL={r4['jL']:.5f} jR={r4['jR']:.5f} faces={r4['faces']}")
        # 되돌리기 1회 → 원래 200mm 배관 1개
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        r4b = pg.evaluate("""() => { const a = window.__app, st = window.__store;
          return { eq: a.state.equipment.length, pipes: a.state.pipes.length, len: a.state.pipes.length ? st.pipeLength(a.state.pipes[0].points) : 0 }; }""")
        check('되돌리기 1회 → 200mm 배관 1개·티 없음 복원',
              r4b['eq'] == 0 and r4b['pipes'] == 1 and abs(r4b['len'] - 0.2) < 1e-6, str(r4b))
        # 긴 배관 trim 회귀
        r4c = pg.evaluate("""() => { const a = window.__app, st = window.__store;
          a.clearSelection(); a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
          const p = st.makePipe({ name: '100A 배관', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: 0, y: 0.8, z: 0 }, { x: 1.0, y: 0.8, z: 0 }] });
          a.state.pipes.push(p); a.rebuild(); a.select('pipe', p.id);
          a.insertIntoPipe('tee', null, 'trim');
          const fit = a.state.equipment[0]; const faces = st.equipConnectFaces(fit);
          const pipes = a.state.pipes.map((x) => ({ pts: x.points })); const d3 = window.__d3;
          return { toast: window.__toast(), eq: a.state.equipment.length, n: pipes.length,
            lens: pipes.map((x) => st.pipeLength(x.pts)),
            gL: pipes.length === 2 ? d3(pipes[0].pts[pipes[0].pts.length - 1], faces.find((f) => f.nid === 'runA').tip) : 9,
            gR: pipes.length === 2 ? d3(pipes[1].pts[0], faces.find((f) => f.nid === 'runB').tip) : 9 }; }""")
        check('회귀 — 1000mm 배관 trim 모드: 앞 395mm + 뒤 395mm + 티 210mm = 1000mm 그대로 · 틈 0.0mm',
              r4c['eq'] == 1 and r4c['n'] == 2 and abs(r4c['lens'][0] - 0.395) < 0.001 and abs(r4c['lens'][1] - 0.395) < 0.001
              and r4c['gL'] < 0.001 and r4c['gR'] < 0.001 and '끼워넣었습니다' in r4c['toast'],
              f"lens={[round(x,4) for x in r4c['lens']]} gL={r4c['gL']:.5f} gR={r4c['gR']:.5f}")

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 속성창 스크롤 고정 — propBody 스크롤 후 ←·→ 5회 실제 클릭')
        pg.evaluate("""() => { const a = window.__app, st = window.__store;
          try { a.closeModal(); } catch (e) {}
          a.cancelLinkRoute(); a.clearSelection(); a.setMode('3d', true);
          a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
          const p = st.makePipe({ name: '150A 헤더', bore: '150A', points: [{ x: -1.2, y: 0.8, z: 0 }, { x: 1.2, y: 0.8, z: 0 }] });
          a.state.pipes.push(p);
          const sk = st.makeEquipment('socket', { name: 'SK-101 용접 소켓', x: 0, y: 0.8826, z: 0, bore: '25A', normal: [0, 1, 0], mount: 'side', wallR: 0.0826 });
          a.state.equipment.push(sk); a.rebuild(); a.select('equipment', sk.id);
          a.propsGuardUntil = 0; a.propsGhostUntil = 0;
        }""")
        pg.wait_for_timeout(400)
        s0 = pg.evaluate("""() => { const b = document.querySelector('#propBody');
          const bst = getComputedStyle(b).overflowAnchor;
          const btn = document.querySelector('#propBody [data-act="mv"][data-axis="x"][data-sign="-1"]');
          const br = btn.getBoundingClientRect(); const bod = b.getBoundingClientRect();
          b.scrollTop = b.scrollTop + (br.top - bod.top) - 40;
          return { sh: b.scrollHeight, ch: b.clientHeight, st: b.scrollTop, anchor: bst,
            mv: getComputedStyle(document.querySelector('#propBody .mv-readout')).overflowAnchor }; }""")
        pg.wait_for_timeout(150)
        s0b = pg.evaluate("() => document.querySelector('#propBody').scrollTop")
        check('propBody 스크롤 가능 · overflow-anchor none(#propBody·.mv-readout)',
              s0['sh'] > s0['ch'] + 100 and s0['st'] > 100 and s0['anchor'] == 'none' and s0['mv'] == 'none',
              f"sh={s0['sh']} ch={s0['ch']} st={round(s0['st'])} anchor={s0['anchor']}/{s0['mv']}")
        steps = []
        for i in range(5):
            sign = '-1' if i % 2 == 0 else '1'
            sel = f'#propBody [data-act="mv"][data-axis="x"][data-sign="{sign}"]'
            rect = pg.evaluate("(s) => { const el = document.querySelector(s); if (!el) return null; const r = el.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2, inView: r.top > 0 && r.bottom < innerHeight }; }", sel)
            pg.mouse.click(rect['x'], rect['y'])
            pg.wait_for_timeout(200)
            stv = pg.evaluate("() => ({ st: document.querySelector('#propBody').scrollTop, x: window.__app.state.equipment[0].x, toast: window.__toast() })")
            steps.append({ 'i': i, 'y': round(rect['y'], 1), 'inView': rect['inView'], 'st': round(stv['st'], 1), 'd': round(stv['st'] - s0b, 1), 'x': round(stv['x'], 3), 't': stv['toast'][:26] })
        max_d = max(abs(s['d']) for s in steps)
        moved = all((steps[i]['x'] != steps[i - 1]['x']) for i in range(1, 5))
        check('←·→ 5회 연속 실제 클릭 → propBody.scrollTop 변화 0px(±1px 이내) · 위치는 실제로 이동',
              max_d <= 1.0 and all(s['inView'] for s in steps) and moved
              and all('위치 이동' in s['t'] for s in steps)
              and [s['x'] for s in steps] == [-0.5, 0, -0.5, 0, -0.5],
              f"scroll0={round(s0b,1)} maxΔ={max_d} steps={[(s['st'], s['x']) for s in steps]}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ v147 회귀 — 외벽 용접 소켓 · 끼워넣기 목록 · v146 직선 맞춤·가상 연장선 · 예시 도면')
        pg.evaluate("""() => { const a = window.__app, st = window.__store;
          try { a.closeModal(); } catch (e) {}
          a.clearSelection(); a.setMode('3d', true);
          a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
          const p = st.makePipe({ name: '150A 헤더', bore: '150A', material: 'carbon', conn: 'none', points: [{ x: -2.5, y: 0.8, z: 0 }, { x: 2.5, y: 0.8, z: 0 }] });
          a.state.pipes.push(p); a.rebuild(); a.select('pipe', p.id);
        }""")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__app.openInsertPicker()")
        pg.wait_for_timeout(250)
        chips = pg.evaluate("""() => ({ chips: [...document.querySelectorAll('#modalBody [data-ins]')].map((x) => ({ t: x.dataset.ins, side: x.dataset.side || '', label: x.textContent.trim() })),
          text: document.querySelector('#modalBody').innerText })""")
        types = [x['t'] for x in chips['chips']]
        check('끼워넣기 목록 회귀 — 용접 소켓 (외벽)·니쁠 (외벽) · union 없음 · 플랜지·레듀샤·스팀트랩·MOV·계기 유지',
              any(x['t'] == 'socket' and x['side'] == '1' for x in chips['chips'])
              and any(x['t'] == 'nipple' and x['side'] == '1' for x in chips['chips'])
              and 'union' not in types and '유니온' not in chips['text']
              and all(l in [x['label'] for x in chips['chips']] for l in ['플랜지', '레듀샤', '플렉시블 조인트', '스팀트랩', 'MOV 밸브', '◐ 압력계 (게이지)', '🌡️ 온도계']),
              f"types={types}")
        pg.locator('#modalBody [data-ins="socket"]').first.click()
        pg.wait_for_timeout(200)
        modal = pg.evaluate("() => ({ title: document.querySelector('#modalTitle').textContent, at: document.querySelector('#wwAt').value, bore: document.querySelector('#wwBore').value })")
        pg.locator('#wwGo').first.click()
        pg.wait_for_timeout(300)
        v147a = pg.evaluate("""() => { const a = window.__app, st = window.__store; const e = a.state.equipment[0]; const p = a.state.pipes[0];
          return { title: '', eq: e ? { type: e.type, bore: e.bore, mount: e.mount, normal: e.normal, y: e.y, w: e.w, h: e.h } : null,
            pipes: a.state.pipes.length, pts: p ? p.points.length : 0, len: p ? st.pipeLength(p.points) : 0, toast: window.__toast() }; }""")
        check('v147 회귀 — 150A 배관 외벽 25A 용접 소켓 꽂기: y=0.8826 · side · normal [0,1,0] · 미절단 5000mm',
              '용접 소켓 (외벽) 꽂기' in modal['title'] and modal['at'] == '2500' and modal['bore'] == '25A'
              and v147a['eq'] and v147a['eq']['type'] == 'socket' and v147a['eq']['mount'] == 'side'
              and v147a['eq']['normal'] == [0, 1, 0] and abs(v147a['eq']['y'] - 0.8826) < 0.001
              and v147a['pipes'] == 1 and v147a['pts'] == 2 and abs(v147a['len'] - 5.0) < 0.001
              and '외벽에 용접으로 꽂았습니다' in v147a['toast'],
              f"eq={v147a['eq']} pipes={v147a['pipes']} len={v147a['len']}")
        v146 = pg.evaluate("""async () => {
          const a = window.__app, st = window.__store;
          try { a.closeModal(); } catch (e) {}
          a.clearSelection(); a.setMode('3d', true);
          a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
          const hp = st.makePipe({ name: '가로 배관', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: -3, y: 0.8, z: 0 }, { x: 3, y: 0.8, z: 0 }] });
          const vp = st.makePipe({ name: '세로 배관', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: 0, y: 2.6, z: 0 }, { x: 0, y: 5.2, z: 0 }] });
          const tee = st.makeEquipment('tee', { name: '티 분기관', x: 0.5, y: 0.8, z: 0, bore: '100A', branch: 'up' });
          a.state.pipes.push(hp, vp); a.state.equipment.push(tee);
          a.rebuild(); a.select('equipment', tee.id);
          await new Promise((r) => setTimeout(r, 120));
          const gs = a.axisGuides.map((g) => ({ nid: g.nid, aligned: g.aligned, color: g.color }));
          const lines = a.axisGuidePool.map((l) => { const p = l.geometry.attributes.position;
            return { visible: l.visible, len: Math.hypot(p.getX(1) - p.getX(0), p.getY(1) - p.getY(0), p.getZ(1) - p.getZ(0)) }; });
          return { gs, lines: lines.slice(0, 3), pickBtn: !!document.querySelector('[data-act="pickalign"]'),
            aimBtn: !!document.querySelector('[data-act="pickaim"]') };
        }""")
        check('v146 회귀 — 티 가상 연장선 3줄 ±6m(12m) · branch 미정렬 호박색 · 직선 맞춤 버튼 유지 · 티에 새 버튼 공존',
              len(v146['gs']) == 3 and all(abs(l['len'] - 12.0) < 0.002 and l['visible'] for l in v146['lines'])
              and any(g['nid'] == 'branch' and not g['aligned'] and g['color'] == '#ffc247' for g in v146['gs'])
              and v146['pickBtn'] and v146['aimBtn'], str(v146)[:220])
        ex = pg.evaluate("() => { const a = window.__app; try { a.closeModal(); } catch (e) {} a.loadExample(); a.setMode('3d', true); return { eq: a.state.equipment.length, pipes: a.state.pipes.length, err: (window.__errors || []).length }; }")
        check('예시 도면 불러오기 회귀 — 장비·배관 생성 · 오류 0', ex['eq'] >= 3 and ex['pipes'] >= 2 and ex['err'] == 0, str(ex))

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ 프리뷰 스크린샷 — 대각 티 회전·연결 / 200mm 배관에 210mm 티 늘려 끼우기')
        pg.evaluate("""() => { const a = window.__app;
          try { a.closeModal(); } catch (e) {}
          window.__sceneDiag({ bendDeg: 65 });
          const tee = a.state.equipment.find((e) => e.type === 'tee'); tee.roll = 90; tee.color = '#8b95a1';
          a.rebuild(); a.clearSelection(); a.setMode('3d', true);
          a.select('equipment', tee.id); a.portContinue('branch'); a.setLinkMode(true);
        }""")
        pg.evaluate("() => window.__camAt(1.6, 2.4, 2.4, 0.1, 0.9, 0.1)")
        pg.wait_for_timeout(400)
        pg.evaluate("() => window.__tapAt(window.__T)")
        pg.wait_for_timeout(300)
        pg.evaluate("""() => { const a = window.__app; if (a.linkRoute) a.commitLinkRoute(); a.clearSelection(); a.setMode('3d', true); }""")
        pg.wait_for_timeout(300)
        pg.evaluate("""() => { const a = window.__app;
          const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
          hide(['#topbar', '#cmdForm', '#dirPad', '#props', '#toastHost', '#viewHud', '#drawer', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#pickBar', '#linkBar']);
          if (a.axisGuideGroup) a.axisGuideGroup.visible = false;
          document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove());
          window.__camAt(1.75, 2.05, 2.15, 0.12, 0.86, 0.2); }""")
        pg.wait_for_timeout(500)
        pg.evaluate(FRAME)
        shot(pg, 'preview-v148-aim-link.png', retries=3, min_lum=8)
        al = pg.evaluate("""() => { const a = window.__app, st = window.__store; const tee = a.state.equipment.find((e) => e.type === 'tee');
          const br = st.teePorts(tee).find((p) => p.nid === 'branch'); const e2 = window.__e2;
          const dotE = br.axis.x * e2.x + br.axis.y * e2.y + br.axis.z * e2.z;
          return { roll: tee.roll, dotE,
            np: a.state.pipes.filter((p) => p.name !== '에코라인').length,
            els: a.state.equipment.filter((e) => e.type === 'elbow' && e.bend).map((e) => ({ bend: e.bend, name: e.name })) }; }""")
        check('preview-v148-aim-link — 대각 티 roll 90(분기 = 수평 대각 방향 e2 · 내적 ≥ 0.999) + 65° 회전 엘보로 연결된 대각 배관',
              al['roll'] == 90 and al['dotE'] >= 0.999 and al['np'] == 2 and len(al['els']) == 1
              and abs(al['els'][0]['bend'] - 65) <= 1.0, str(al))
        # push-short 장면
        pg.evaluate("""() => { const a = window.__app, st = window.__store;
          a.clearSelection(); a.setMode('3d', true);
          a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
          const p = st.makePipe({ name: '100A 배관', bore: '100A', material: 'carbon', conn: 'none', points: [{ x: 0, y: 0.8, z: 0 }, { x: 0.2, y: 0.8, z: 0 }] });
          a.state.pipes.push(p); a.rebuild(); a.select('pipe', p.id);
          a.insertIntoPipe('tee', null, 'push');
          a.clearSelection();
          document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove());
          window.__camAt(0.2, 1.35, 1.05, 0.2, 0.85, 0); }""")
        pg.wait_for_timeout(500)
        pg.evaluate(FRAME)
        shot(pg, 'preview-v148-push-short.png', retries=3, min_lum=8)
        ps = pg.evaluate("""() => { const a = window.__app, st = window.__store; const fit = a.state.equipment[0];
          const pipes = a.state.pipes; const faces = fit ? st.equipConnectFaces(fit) : [];
          return { eq: a.state.equipment.map((e) => ({ type: e.type, w: e.w })), lens: pipes.map((x) => st.pipeLength(x.points)),
            faces: faces.length, jL: pipes.length === 2 ? window.__d3(pipes[0].points[1], faces.find((f) => f.nid === 'runA').tip) : 9,
            jR: pipes.length === 2 ? window.__d3(pipes[1].points[0], faces.find((f) => f.nid === 'runB').tip) : 9 }; }""")
        check('preview-v148-push-short — 200mm 배관에 210mm 티 push 성공(100+210+100=410mm · 틈 0.0mm)',
              len(ps['eq']) == 1 and ps['eq'][0]['type'] == 'tee' and abs(ps['eq'][0]['w'] - 0.21) < 1e-6
              and len(ps['lens']) == 2 and abs(ps['lens'][0] - 0.1) < 0.001 and abs(ps['lens'][1] - 0.1) < 0.001
              and ps['jL'] < 0.001 and ps['jR'] < 0.001, str(ps)[:200])

        shots = [os.path.join(ROOT, n) for n in ['preview-v148-aim-link.png', 'preview-v148-push-short.png']]
        bad = [os.path.basename(s) for s in shots if not (os.path.exists(s) and os.path.getsize(s) > 12000 and shot_ok(s, 6))]
        check('preview-v148-* 저장(빈 화면 아님)',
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
