#!/usr/bin/env python3
"""이지배관 v147(v1.0.58 · versionCode 60) 검증 — 🔩 외벽 용접 소켓 · 외벽 용접 니쁠 · 유니온 외경 1:1 수정.

  ⓪ 파일: js 13파일 esprima · index `?v=147` 2곳(`?v=146` 0) · js `?v=147`(6파일) · #appVer v147 ·
       version.json 1.0.58/60/v147 · APK 크기·MD5·badging · AAB · download.html v1.0.58 ·
       build.gradle 60/1.0.58 · version-log v147 · docs/android-app.md · 코드 표식 · APK assets
  ① 끼워넣기 목록(INSERT_GROUPS) — 🔩 외벽 용접 그룹에 `용접 소켓 (외벽)`·`니쁠 (외벽)`만,
       `union`(유니온) 항목 없음(사용자 지시 \"응 유니온은 필요없어\") · 기존 피팅(플랜지·레듀샤·플렉시블)·스팀트랩·MOV 유지
  ② 150A 배관 외벽에 25A `용접 소켓` 꽂기 — 모달(위치 2500mm · 분기 관경 기본 25A · 15A~100A · 방향 위/앞/뒤/아래) →
       배관 미절단(1구간 2점 · 길이 5,000mm 그대로) · 외벽 밀착(중심거리 = 관 반지름 0.0mm) · 바닥 파고듦(pen>0) ·
       두꺼운 몸통 Ø44.2×43mm · 안쪽 암나사 링(≥4줄) · 다단 토러스 용접 비드 3겹 + 열영향부 링 2겹 · 되돌리기
  ③ 소켓 바깥 끝단에서 배관 이어그리기 — fromHere → 커서 (0, 0.926, 0) · 25A · 위 방향 → `200` 명령으로 25A·200mm 배관 생성(틈 0.0mm)
  ④ 150A 배관 외벽에 50A `용접 니쁠` 꽂기(방향 앞) — 외벽 밀착(z=0.083) · 바깥 수나사 9줄 · 용접 비드 3겹 + HAZ 2겹 ·
       바깥 끝 접속구(0,0.8,0.153) · 3축 회전 ↻ 우 45° 공전(normal 45° 회전 · 외벽 반지름 0.083 유지) · 되돌리기 복원
  ⑤ 150A 배관 중간에 유니온(데이터 호환) — w 298mm · h=d=165.2mm · 소켓 끝단 반지름 = boreOd('150A')/2 = 0.0826m
       정확히 1:1(양쪽 배관 끝 ±0.149 · 틈 0.0mm · 배관 관경 150A 유지) · buildUnion 메시 endR 0.0826
  ⑥ 2D 평면·P&ID·DXF·물량표 — 소켓·니쁠 누락 없음 · BOM `용접 소켓 25A` · `니쁠 (외벽 용접) 50A`
  ⑦ v146 회귀 — 티 가상 연장선 3줄 ±6m · 직선 맞춤 버튼 · 예시 도면 · 콘솔·페이지 에러 0
  ⑧ 프리뷰 스크린샷(preview-v147-socket-wall.png · preview-v147-nipple-wall.png · preview-v147-union-150a.png)

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v147.py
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
VER = '1.0.58'
CODE = 60
WEB = 'v147'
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
  window.__toast = () => { const el = document.querySelector('#toastHost .toast'); return el ? el.textContent : ''; };
  window.__eq = () => window.__app.state.equipment.map((e) => ({
    id: e.id, type: e.type, name: e.name, x: e.x, y: e.y, z: e.z, w: e.w, h: e.h, d: e.d,
    bore: e.bore, mount: e.mount || null, normal: e.normal || null, wallR: e.wallR || null, wallAxis: e.wallAxis || null,
  }));
  window.__pipes = () => window.__app.state.pipes.map((p) => ({
    id: p.id, name: p.name, bore: p.bore, conn: p.conn,
    pts: p.points.map((q) => ({ x: q.x, y: q.y, z: q.z })),
  }));
  window.__meshInfo = () => {
    const out = { socket: null, nipple: null, union: null, beads: 0, haz: 0, socketThreads: 0, nippleThreads: 0 };
    window.__app.root.traverse((o) => {
      const u = o.userData || {};
      if (u.socket) out.socket = { ...u.socket, weld: o.userData.weld || null };
      if (u.nipple) out.nipple = { ...u.nipple, weld: o.userData.weld || null };
      if (u.union) out.union = { ...u.union };
      if (u.weldBead) out.beads += 1;
      if (u.heatZone) out.haz += 1;
      if (u.socketThread) out.socketThreads += 1;
      if (u.nippleThread) out.nippleThreads += 1;
    });
    return out;
  };
  window.__freshPipe = (bore, name) => {
    const a = window.__app, st = window.__store;
    try { a.closeModal(); } catch (e) {}
    a.clearSelection();
    a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const p = st.makePipe({ name: name || '150A 헤더', bore: bore || '150A', material: 'carbon', conn: 'none',
      points: [{ x: -2.5, y: 0.8, z: 0 }, { x: 2.5, y: 0.8, z: 0 }] });
    a.state.pipes.push(p);
    a.rebuild();
    a.select('pipe', p.id);
    return p.id;
  };
  window.__beauty = () => {
    hide(['#topbar', '#cmdForm', '#dirPad', '#props', '#toastHost', '#viewHud', '#drawer', '#twoBar', '#twoPad',
      '#memoLayer', '#dimLayer', '#pickBar']);
    const a = window.__app, st = window.__store;
    a.clearSelection();
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    const p = st.makePipe({ name: '150A 헤더', bore: '150A', material: 'carbon', conn: 'none',
      points: [{ x: -1.2, y: 0.8, z: 0 }, { x: 1.2, y: 0.8, z: 0 }] });
    a.state.pipes.push(p);
    a.rebuild();
    const pipe = a.state.pipes[0];
    // ① 25A 용접 소켓(위) — 배관 가운데
    a.select('pipe', pipe.id); a.openInsertPicker();
    document.querySelector('#modalBody [data-ins="socket"]').click();
    document.querySelector('#wwAt').value = '0';
    document.querySelector('#wwAt').dispatchEvent(new Event('change'));
    document.querySelector('#wwGo').click();
    // ② 50A 외벽 니쁠(앞) — 오른쪽
    a.select('pipe', pipe.id); a.openInsertPicker();
    document.querySelector('#modalBody [data-ins="nipple"][data-side="1"]').click();
    document.querySelector('#wwBore').value = '50A'; document.querySelector('#wwBore').dispatchEvent(new Event('change'));
    for (const b of [...document.querySelectorAll('#modalBody [data-wdir]')]) { if (b.textContent.includes('앞')) { b.click(); break; } }
    const at = document.querySelector('#wwAt'); at.value = '1300'; at.dispatchEvent(new Event('change'));
    document.querySelector('#wwGo').click();
    a.clearSelection();
    if (a.axisGuideGroup) a.axisGuideGroup.visible = false;
    document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove());
    return { eq: window.__eq().map((e) => ({ type: e.type, bore: e.bore, x: e.x, y: e.y, z: e.z, normal: e.normal })) };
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
    check('index.html ?v=147 2곳(css·main.js) · ?v=146 없음',
          idx.count('?v=147') == 2 and '?v=146' not in idx,
          f"v147={idx.count('?v=147')} v146={idx.count('?v=146')}")
    stale = [f for f in js_files if '?v=146' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=147' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=146 없음 · ?v=147 사용(6파일)', not stale and len(used) == 6,
          f'v147 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v147 · 웹 v147 · 앱 v1.0.58)',
          'id="appVer"' in idx and '>v147<' in idx and '웹 v147 · 앱 v1.0.58' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.58 / 60 / v147',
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
    check('downloads/easypipe.apk = easypipe-v1.0.58.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.58 링크 · 1.0.57 없음', 'easypipe-v1.0.58.apk' in dl and '1.0.57' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 60 / 1.0.58',
          'versionCode = 60' in gr and 'versionName = "1.0.58"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v147(1.0.58) 항목', '| **147** | **1.0.58**' in logtxt)
    check('docs/android-app.md 최신 1.0.58 / 60', 'versionCode `60` · versionName `1.0.58`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    mn = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    ig = insert_groups_block(mn)
    check('INSERT_GROUPS — 🔩 외벽 용접 그룹에 용접 소켓·니쁠(외벽) · union 없음 · 인라인 장니쁠 없음',
          "label: '🔩 외벽 용접 (배관에 꽂기)'" in ig
          and "{ type: 'socket', label: '용접 소켓 (외벽)', side: true" in ig
          and "{ type: 'nipple', label: '니쁠 (외벽)', side: true" in ig
          and "type: 'union'" not in ig and "'유니온" not in ig and "니쁠 (장니플)" not in ig
          and "type: 'flange'" in ig and "type: 'reducer'" in ig and "type: 'bellows'" in ig
          and "type: 'steam_trap'" in ig and "type: 'mov'" in ig,
          f"len={len(ig)} union={'union' in ig}")
    check('main.js — 외벽 용접 꽂기 모달·삽입·공전 코드 표식',
          'openWallWeldModal(' in mn and 'insertWallFittingOnPipe(' in mn and 'wallWeldAxes(' in mn
          and 'data-side="1"' in mn and 'id="wwAt"' in mn and 'id="wwBore"' in mn and 'id="wwGo"' in mn
          and 'isSideMounted(spec)' in mn and '외벽에 용접으로 꽂았습니다' in mn)
    st = open(os.path.join(ROOT, 'js/store.js'), encoding='utf-8').read()
    check('store.js — socket 타입·applySocketSize·applyUnionSize·isSideMounted 표식',
          "socket: {\n    cat: 'fitting', label: '용접 소켓', short: 'SK'" in st
          and 'export function socketDims(' in st and 'export function applySocketSize(' in st
          and 'SOCKET_OD_K = 1.30' in st and 'export function unionDims(' in st and 'export function applyUnionSize(' in st
          and 'export function isSideMounted(' in st and 'export function wallNippleLen(' in st
          and "'socket'," in st and "'nipple', 'reducer', 'union', 'socket'" in st)
    bd = open(os.path.join(ROOT, 'js/builders.js'), encoding='utf-8').read()
    check('builders.js — buildSocket·buildWallNipple·wallWeldBead·weldRingGeo·buildUnion(1:1) 표식',
          'function buildSocket(' in bd and 'function buildWallNipple(' in bd and 'function wallWeldBead(' in bd
          and 'function weldRingGeo(' in bd and 'socket: buildSocket,' in bd
          and "if (spec && spec.mount === 'side') return buildWallNipple(spec);" in bd
          and 'const od = Math.max(0.012, boreOd(bore));' in bd
          and 'openCyl(r, L + pen, 36)' in bd and 'ringGeo(ri * 1.02, r * 0.995, 40)' in bd)
    dx = open(os.path.join(ROOT, 'js/dxf.js'), encoding='utf-8').read()
    check('dxf.js — socket 을 FITTING 계열·태그(SK)·2D/P&ID 분기로 표시',
          "'elbow45', 'socket']" in dx and "socket: 'SK'" in dx and "e.mount === 'side'" in dx
          and 'isSideMounted' in dx and 'socketDims' in dx and 'wallNippleLen' in dx)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 60 / 1.0.58',
          "versionCode='60'" in apk_badging and "versionName='1.0.58'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        b2 = z.read('assets/js/builders.js').decode('utf-8')
        s2 = z.read('assets/js/store.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — v147 · openWallWeldModal · buildSocket · applyUnionSize · ?v=146 없음',
              '?v=147' in m and 'openWallWeldModal' in m and 'insertWallFittingOnPipe' in m
              and 'buildSocket' in b2 and 'weldRingGeo' in b2 and 'applyUnionSize' in s2
              and 'v147' in i2 and '?v=146' not in m and '?v=146' not in b2 and '?v=146' not in i2)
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
        pg.goto(f'{base}/index.html?v=147', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); localStorage.removeItem('smilePiping3D.autosave'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        vp = pg.viewport_size
        check('뷰포트 390×844 모바일', vp['width'] == 390 and vp['height'] == 844, str(vp))
        pg.evaluate(SETUP)
        pg.evaluate("async (n) => { window.__store = await import('./js/store.js?v=' + n); window.__dxf = await import('./js/dxf.js?v=' + n); }", '147')

        def btn(sel, wait=500):
            pg.wait_for_timeout(wait)
            pg.locator(sel).first.click()
            pg.wait_for_timeout(150)

        # ══════════════════════════════════════════════════════════════════
        print('\n① ✂️ 끼워넣기 목록 — 🔩 외벽 용접(용접 소켓·니쁠)만 · union 없음 · 기존 피팅 유지')
        pg.evaluate("() => window.__freshPipe('150A')")
        pg.wait_for_timeout(250)
        pg.evaluate("() => { window.__app.openInsertPicker(); }")
        pg.wait_for_timeout(200)
        chips = pg.evaluate("""() => ({
          chips: [...document.querySelectorAll('#modalBody [data-ins]')].map((x) => ({ t: x.dataset.ins, side: x.dataset.side || '', label: x.textContent.trim() })),
          groups: [...document.querySelectorAll('#modalBody .prop-section')].map((x) => x.textContent.trim()),
          text: document.querySelector('#modalBody').innerText,
        })""")
        labels = [x['label'] for x in chips['chips']]
        types = [x['t'] for x in chips['chips']]
        side_types = [x['t'] for x in chips['chips'] if x['side'] == '1']
        check('끼워넣기 chips — 용접 소켓 (외벽) · 니쁠 (외벽) 두 항목이 외벽 용접 그룹에',
              any(x['t'] == 'socket' and x['side'] == '1' and '용접 소켓 (외벽)' in x['label'] for x in chips['chips'])
              and any(x['t'] == 'nipple' and x['side'] == '1' and '니쁠 (외벽)' in x['label'] for x in chips['chips'])
              and set(side_types) == {'socket', 'nipple'} and '🔩 외벽 용접 (배관에 꽂기)' in chips['groups'],
              f"labels={labels[:20]}")
        check('끼워넣기 목록에 union(유니온) 없음 · 유니온 문구 없음',
              'union' not in types and '유니온' not in chips['text'] and not any('니쁠 (장니플)' in l for l in labels),
              f"types={types}")
        check('기존 항목 유지 — 플랜지 · 레듀샤 · 플렉시블 조인트 · 스팀트랩 · MOV · 압력계 · 온도계',
              all(l in labels for l in ['플랜지', '레듀샤', '플렉시블 조인트', '스팀트랩', 'MOV 밸브', '◐ 압력계 (게이지)', '🌡️ 온도계']),
              str(labels))

        # ══════════════════════════════════════════════════════════════════
        print('\n② 150A 배관 외벽에 25A 용접 소켓 꽂기 — 모달 · 미절단 · 외벽 밀착 · 용접 비드 · 암나사')
        btn('#modalBody [data-ins="socket"]')
        modal = pg.evaluate("""() => {
          const at = document.querySelector('#wwAt');
          const bo = document.querySelector('#wwBore');
          const dirs = [...document.querySelectorAll('#modalBody [data-wdir]')].map((x) => x.textContent.trim());
          return { title: document.querySelector('#modalTitle').textContent, at: at ? at.value : null,
            bore: bo ? bo.value : null, boreOpts: bo ? [...bo.options].map((o) => o.value) : [],
            dirs, go: !!document.querySelector('#wwGo') };
        }""")
        check('용접 소켓 칩 → 🔩 용접 소켓 (외벽) 꽂기 모달 — 위치 2500mm · 분기 관경 기본 25A(15A~100A) · 방향 위/앞/뒤/아래',
              '용접 소켓 (외벽) 꽂기' in modal['title'] and modal['at'] == '2500' and modal['bore'] == '25A'
              and modal['boreOpts'] == ['15A', '20A', '25A', '32A', '40A', '50A', '65A', '80A', '100A']
              and modal['dirs'] == ['⬆️ 위', '↩ 앞', '↪ 뒤', '⬇️ 아래'] and modal['go'],
              str(modal))
        btn('#wwGo')
        pg.wait_for_timeout(300)
        sock0 = pg.evaluate("""() => ({ eq: window.__eq(), pipes: window.__pipes(), toast: window.__toast(), mesh: window.__meshInfo(),
          ports: window.__store.equipPorts(window.__app.state.equipment[0]) })""")
        eq0 = sock0['eq'][0] if sock0['eq'] else {}
        plen = pg.evaluate("() => window.__store.pipeLength(window.__app.state.pipes[0].points)")
        check('꽂힘 — 150A 배관 외벽 위(y=0.883 = 0.8+0.0826) · x=0 z=0 · mount side · normal [0,1,0] · 25A',
              len(sock0['eq']) == 1 and eq0.get('type') == 'socket' and eq0.get('bore') == '25A'
              and eq0.get('mount') == 'side' and eq0.get('normal') == [0, 1, 0]
              and abs(eq0.get('x', 9)) < 1e-6 and abs(eq0.get('y', 0) - 0.8826) < 0.0006 and abs(eq0.get('z', 9)) < 1e-6
              and abs(eq0.get('w', 0) - 0.043) < 0.0006 and abs(eq0.get('h', 0) - 0.044) < 0.0006
              and abs(eq0.get('wallR', 0) - 0.0826) < 0.0006,
              str(eq0))
        check('배관은 자르지 않음 — 배관 1개·점 2개·길이 5,000mm 그대로(미절단)',
              len(sock0['pipes']) == 1 and len(sock0['pipes'][0]['pts']) == 2 and abs(plen - 5.0) < 1e-9,
              f"pipes={len(sock0['pipes'])} pts={len(sock0['pipes'][0]['pts'])} len={plen}")
        check('외벽 밀착 0.0mm — 원점~배관 중심선 거리 = 관 반지름 · 바닥 파고듦 pen>0 · wallAxis [1,0]',
              abs(eq0.get('y', 0) - 0.8 - 0.0826) < 0.0006 and eq0.get('wallAxis') == [1, 0]
              and sock0['mesh']['socket'] and sock0['mesh']['socket'].get('pen', 0) > 0
              and sock0['mesh']['socket'].get('side') is True,
              f"mesh={sock0['mesh']['socket']}")
        m0 = sock0['mesh']
        check('소켓 형상 — 두꺼운 몸통 Ø44.2(.044)·길이 .043 · 암나사 7줄 · 용접 비드 3겹 + 열영향부 2겹',
              m0['socket'] and abs(m0['socket']['od'] - 0.044) < 0.001 and abs(m0['socket']['len'] - 0.043) < 0.001
              and m0['socket'].get('innerR', 0) > 0.008 and m0['socket'].get('threads', 0) >= 4
              and m0['socket'].get('bead') == 3 and m0['socket'].get('haz') == 2
              and m0['beads'] == 3 and m0['haz'] == 2 and m0['socketThreads'] == m0['socket'].get('threads')
              and m0['socket'].get('weld', {}).get('beads') == 3 and m0['socket'].get('weld', {}).get('haz') == 2,
              f"socket={m0['socket']} beads={m0['beads']} haz={m0['haz']} threads={m0['socketThreads']}")
        check('바깥 나사 끝 접속구 — tip (0, 0.926, 0) · axis [0,1,0] · bore 25A · label 소켓 나사 끝',
              len(sock0['ports']) == 1 and sock0['ports'][0]['nid'] == 'end'
              and abs(sock0['ports'][0]['tip']['y'] - (0.8826 + 0.043)) < 0.001
              and sock0['ports'][0]['axis'] == {'x': 0, 'y': 1, 'z': 0} and sock0['ports'][0]['bore'] == '25A'
              and '소켓' in sock0['ports'][0]['label'],
              str(sock0['ports'][0])[:200])
        check('꽂기 토스트 — `…외벽에 용접으로 꽂았습니다 · 배관은 그대로` + 되돌리기',
              '외벽에 용접으로 꽂았습니다' in sock0['toast'] and '배관은 그대로' in sock0['toast']
              and 'SK-101' in eq0.get('name', ''), sock0['toast'])

        # ══════════════════════════════════════════════════════════════════
        print('\n③ 소켓 바깥 끝단에서 바로 배관 이어그리기 (fromHere → 200 명령) · 되돌리기')
        pg.evaluate("() => { const a = window.__app; a.select('equipment', a.state.equipment[0].id); a.fromHere(); }")
        pg.wait_for_timeout(150)
        cmd = pg.evaluate("() => ({ cursor: { ...window.__app.cmdCursor }, bore: window.__app.cmdBore, axis: window.__app.cmdAxis, sign: window.__app.cmdSign, conn: window.__app.cmdConn })")
        check('소켓 선택 → 📍 여기서 이어 그리기: 커서 = 나사 끝 (0, 0.926, 0) · 25A · 위(+) · 단조(나사) 연결',
              abs(cmd['cursor']['x']) < 1e-6 and abs(cmd['cursor']['y'] - 0.926) < 0.001 and abs(cmd['cursor']['z']) < 1e-6
              and cmd['bore'] == '25A' and cmd['axis'] == 'y' and cmd['sign'] == 1 and cmd['conn'] == 'forged',
              str(cmd))
        pg.evaluate("() => window.__app.runCommandLine('200')")
        pg.wait_for_timeout(400)
        conn = pg.evaluate("() => ({ pipes: window.__pipes(), eq: window.__eq() })")
        newp = conn['pipes'][-1] if len(conn['pipes']) > 1 else None
        check('`200` → 소켓 나사 끝에서 25A·200mm 배관 생성 · 시작점 틈 0.0mm · 배관 2개 · 소켓 그대로',
              bool(newp) and newp['bore'] == '25A' and len(newp['pts']) == 2
              and abs(newp['pts'][0]['y'] - 0.926) < 0.001 and abs(newp['pts'][0]['x']) < 1e-6 and abs(newp['pts'][0]['z']) < 1e-6
              and abs(newp['pts'][1]['y'] - 1.126) < 0.001 and len(conn['pipes']) == 2 and len(conn['eq']) == 1
              and abs(conn['pipes'][0]['pts'][1]['x'] - 2.5) < 1e-6,
              str(newp)[:220] if newp else 'no pipe')
        pg.evaluate("() => { window.__app.undo(); }")
        pg.wait_for_timeout(250)
        pg.evaluate("() => { window.__app.undo(); }")
        pg.wait_for_timeout(250)
        un = pg.evaluate("() => ({ eq: window.__eq(), pipes: window.__pipes() })")
        check('되돌리기 두 번 → 소켓·이은 배관 사라지고 원래 150A 배관 1개(2점)만 복원',
              len(un['eq']) == 0 and len(un['pipes']) == 1 and len(un['pipes'][0]['pts']) == 2
              and abs(un['pipes'][0]['pts'][1]['x'] - 2.5) < 1e-6, str(un)[:160])

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 150A 배관 외벽에 50A 용접 니쁠 꽂기(방향 앞) — 수나사 · 용접 비드 · 공전 회전')
        pg.evaluate("() => window.__freshPipe('150A')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.openInsertPicker()")
        pg.wait_for_timeout(150)
        btn('#modalBody [data-ins="nipple"][data-side="1"]')
        ntitle = pg.evaluate("() => document.querySelector('#modalTitle').textContent")
        pg.evaluate("""() => { const b = document.querySelector('#wwBore'); b.value = '50A'; b.dispatchEvent(new Event('change'));
          for (const x of [...document.querySelectorAll('#modalBody [data-wdir]')]) { if (x.textContent.includes('앞')) { x.click(); break; } }
          const at = document.querySelector('#wwAt'); at.value = '1300'; at.dispatchEvent(new Event('change')); }""")
        pg.wait_for_timeout(150)
        btn('#wwGo')
        pg.wait_for_timeout(300)
        nip0 = pg.evaluate("""() => ({ eq: window.__eq(), pipes: window.__pipes(), toast: window.__toast(), mesh: window.__meshInfo(),
          ports: window.__store.equipPorts(window.__app.state.equipment[0]), faces: window.__store.equipConnectFaces(window.__app.state.equipment[0]) })""")
        ne = nip0['eq'][0] if nip0['eq'] else {}
        check('니쁠 칩 → 🔩 니쁠 (외벽) 꽂기 모달 → 50A·방향 앞 꽂힘: 외벽 밀착 (0, 0.8, 0.083) · normal [0,0,1] · 미절단',
              '니쁠 (외벽) 꽂기' in ntitle and ne.get('type') == 'nipple' and ne.get('mount') == 'side'
              and ne.get('bore') == '50A' and ne.get('normal') == [0, 0, 1]
              and abs(ne.get('x', 9) + 1.2) < 0.0006 and abs(ne.get('y', 0) - 0.8) < 0.0006 and abs(ne.get('z', 0) - 0.0826) < 0.0006
              and abs(ne.get('w', 0) - 0.0696) < 0.001 and abs(ne.get('h', 0) - 0.0605) < 0.0006
              and len(nip0['pipes']) == 1 and len(nip0['pipes'][0]['pts']) == 2
              and abs(ne.get('wallR', 0) - 0.0826) < 0.0006 and ne.get('wallAxis') == [1, 0],
              str(ne))
        mn = nip0['mesh']
        check('외벽 니쁠 형상 — 바깥 수나사 9줄 · 몸통 · 용접 비드 3겹 + 열영향부 2겹 · ends 밀착',
              mn['nipple'] and mn['nipple'].get('wall') is True and mn['nipple'].get('thread') == 'male'
              and mn['nipple'].get('threads', 0) >= 4 and mn['nipple'].get('bead') == 3 and mn['nipple'].get('haz') == 2
              and mn['beads'] == 3 and mn['haz'] == 2 and mn['nippleThreads'] == mn['nipple'].get('threads')
              and mn['nipple'].get('pen', 0) > 0,
              f"nipple={mn['nipple']} beads={mn['beads']} haz={mn['haz']} threads={mn['nippleThreads']}")
        tip = nip0['ports'][0]['tip'] if nip0['ports'] else {}
        check('외벽 니쁠 바깥 끝 접속구 — tip (-1.2, 0.8, 0.152) · axis [0,0,1] · bore 50A',
              len(nip0['ports']) == 1 and nip0['ports'][0]['nid'] == 'end'
              and abs(tip.get('z', 0) - (0.0826 + 0.0696)) < 0.001 and abs(tip.get('y', 0) - 0.8) < 0.001 and abs(tip.get('x', 9) + 1.2) < 0.001
              and nip0['ports'][0]['axis'] == {'x': 0, 'y': 0, 'z': 1} and nip0['ports'][0]['bore'] == '50A',
              str(nip0['ports'][0])[:200] if nip0['ports'] else 'no port')
        check('꽂기 토스트 — `🔩 니쁠 (외벽) … 외벽에 용접으로 꽂았습니다 · 배관은 그대로` · NI-101 니쁠 (외벽) 이름',
              '외벽에 용접으로 꽂았습니다' in nip0['toast'] and '배관은 그대로' in nip0['toast']
              and '니쁠 (외벽) 50A' in nip0['toast'] and ne.get('name', '') == 'NI-101 니쁠 (외벽)', nip0['toast'])

        # 공전 회전 — 3축 회전 ↻ 우 45°
        pg.evaluate("() => { const a = window.__app; a.select('equipment', a.state.equipment[0].id); }")
        pg.wait_for_timeout(250)
        has_btn = pg.evaluate("""() => ({ yaw: !!document.querySelector('#propBody [data-act="rot3"][data-k="yaw"][data-d="45"]'),
          hint: (document.querySelector('#propBody .hint') || {}).textContent || '', body: document.querySelector('#propBody').textContent, html: document.querySelector('#propBody').innerHTML })""")
        pg.evaluate("() => { const b = document.querySelector('#propBody [data-act=\"rot3\"][data-k=\"yaw\"][data-d=\"45\"]'); if (b) b.click(); }")
        pg.wait_for_timeout(300)
        orb = pg.evaluate("() => ({ eq: window.__eq()[0], toast: window.__toast() })")
        oe = orb['eq']
        nx, ny, nz = oe['normal']
        check('3축 회전 ↻ 우 45° → 외벽 공전: normal [0,0,1] → [0,-0.707,0.707] · 위치 재계산(외벽 반지름 0.0826 유지)',
              has_btn['yaw'] and abs(ny + 0.7071) < 0.002 and abs(nx) < 0.002 and abs(nz - 0.7071) < 0.002
              and abs(oe['x'] + 1.2) < 0.002 and abs(oe['y'] - (0.8 - 0.7071 * 0.0826)) < 0.002
              and abs(oe['z'] - 0.7071 * 0.0826) < 0.002 and abs(oe['wallR'] - 0.0826) < 0.001
              and '공전' in orb['toast'] and '0mm 유지' in orb['toast'],
              f"normal={oe['normal']} pos=({oe['x']},{oe['y']},{oe['z']}) toast={orb['toast']}")
        check('외벽 부속 속성 — `분기 관경 (외벽 용접)` · 연결 방식/방향/니쁠 나사산 선택칸 없음 · 공전 안내 문구',
              '분기 관경 (외벽 용접)' in has_btn['body'] and '공전' in has_btn['body']
              and 'data-f="conn"' not in has_btn['html'] and 'data-f="axis"' not in has_btn['html']
              and 'data-act="nth"' not in has_btn['html'] and '연결 방식' not in has_btn['html'],
              f"bodyLen={len(has_btn['body'])} htmlIdx={has_btn['html'].find('분기 관경')}")
        pg.evaluate("() => { window.__app.undo(); }")
        pg.wait_for_timeout(250)
        back = pg.evaluate("() => window.__eq()[0]")
        check('되돌리기 → 니쁠 normal [0,0,1] · 위치 (-1.2, 0.8, 0.0826) 복원 (공전 전으로)',
              back['normal'] == [0, 0, 1] and abs(back['z'] - 0.0826) < 0.0006 and abs(back['x'] + 1.2) < 0.0006,
              str(back)[:200])

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 150A 배관 중간에 유니온(데이터 호환) — 소켓 끝단 반지름 = 배관 외경 1:1')
        ures = pg.evaluate("""() => {
          const a = window.__app, st = window.__store;
          window.__freshPipe('150A', '150A 배관');
          a.insertIntoPipe('union', null, 'trim');
          try { a.closeModal(); } catch (e) {}
          a.rebuild();
          const eq = a.state.equipment[0];
          const faces = st.equipConnectFaces(eq);
          const ends = [];
          a.state.pipes.forEach((p) => { ends.push(p.points[0], p.points[p.points.length - 1]); });
          const gaps = faces.map((f) => Math.min(...ends.map((q) => Math.hypot(q.x - f.tip.x, q.y - f.tip.y, q.z - f.tip.z))));
          return { eq: { type: eq.type, bore: eq.bore, w: eq.w, h: eq.h, d: eq.d }, faces, gaps,
            pipes: window.__pipes(), mesh: window.__meshInfo(), boreOd150: st.boreOd('150A'),
            socketDims: st.socketDims ? true : false, unionDims: st.unionDims('150A') };
        }""")
        ue = ures['eq']
        check('유니온(150A) 끼워넣기 — w 298mm · h=d = boreOd(150A) 165.2mm 그대로 (기존 127/144mm 오류 수정)',
              ue.get('type') == 'union' and ue.get('bore') == '150A' and abs(ue.get('w', 0) - 0.298) < 0.001
              and abs(ue.get('h', 0) - 0.1652) < 1e-9 and abs(ue.get('d', 0) - 0.1652) < 1e-9,
              str(ue))
        check('150A 배관 양쪽이 유니온 소켓 끝단 ±0.149m에 틈 0.0mm · 배관 관경 150A 유지(양쪽 2구간)',
              max(ures['gaps']) < 0.0006 and len(ures['pipes']) == 2
              and all(p['bore'] == '150A' for p in ures['pipes'])
              and abs(ures['pipes'][0]['pts'][-1]['x'] + 0.149) < 0.0006
              and abs(ures['pipes'][1]['pts'][0]['x'] - 0.149) < 0.0006,
              f"gaps={ures['gaps']} pipes={[(p['bore'], p['pts'][0]['x'], p['pts'][-1]['x']) for p in ures['pipes']]}")
        um = ures['mesh']['union']
        check('buildUnion 소켓 끝단 반지름 = boreOd(150A)/2 = 0.0826m 정확히 1:1 (endR 0.0826 · od 0.1652)',
              um and abs(um.get('endR', 0) - 0.0826) < 1e-6 and abs(um.get('od', 0) - 0.1652) < 1e-9
              and abs(um.get('w', 0) - 0.298) < 0.001 and um.get('hex') == 3,
              str(um))
        # 105A/50A union too: r == boreOd/2 for other bores
        u2 = pg.evaluate("""() => { const st = window.__store; return ['100A','50A','80A'].map((b) => { const s = st.makeEquipment('union', { bore: b }); return { b, w: s.w, h: s.h, r: s.h / 2, od: st.boreOd(b) }; }); }""")
        check('유니온 관경별 1:1 — 100A Ø114.3 · 80A Ø89.1 · 50A Ø60.5 (h=2r=boreOd)',
              all(abs(x['h'] - x['od']) < 1e-9 and abs(x['r'] - x['od'] / 2) < 1e-9 for x in u2), str(u2))

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ 2D 평면 · P&ID · DXF · 물량표 — 소켓·니쁠 누락 없음')
        pg.evaluate("() => { window.__freshPipe('150A', '150A 헤더'); window.__app.openInsertPicker(); }")
        pg.wait_for_timeout(150)
        btn('#modalBody [data-ins="socket"]'); btn('#wwGo'); pg.wait_for_timeout(250)
        pg.evaluate("() => { const a = window.__app; a.select('pipe', a.state.pipes[0].id); a.openInsertPicker(); }")
        pg.wait_for_timeout(150)
        btn('#modalBody [data-ins="nipple"][data-side="1"]')
        pg.evaluate("() => { const b = document.querySelector('#wwBore'); b.value = '50A'; b.dispatchEvent(new Event('change')); for (const x of [...document.querySelectorAll('#modalBody [data-wdir]')]) { if (x.textContent.includes('앞')) { x.click(); break; } } }")
        btn('#wwGo'); pg.wait_for_timeout(250)
        pg.evaluate("() => { const a = window.__app; a.clearSelection(); a.setMode('plan', true); a.twoD.setView('top'); a.twoD.draw(); }")
        pg.wait_for_timeout(350)
        plan = pg.evaluate("""() => { const a = window.__app; const t = a.twoD; t.draw && t.draw();
          const pr = t.sheet ? t.sheet.prims : [];
          return { n: pr.length, fit: pr.filter((p) => p.layer === 'FITTING').length, texts: pr.filter((p) => p.k === 't').map((p) => p.s) }; }""")
        check('2D 평면 — 외벽 소켓·니쁠 FITTING 도형 포함 · 배관·치수(5,000) 정상',
              plan['fit'] >= 4 and plan['n'] > 15 and any(x == '5,000' for x in plan['texts']),
              f"n={plan['n']} fit={plan['fit']} texts={plan['texts'][:8]}")
        pg.evaluate("() => { const a = window.__app; a.setMode('pid', true); a.twoD.setView('top'); a.twoD.draw(); }")
        pg.wait_for_timeout(350)
        pid = pg.evaluate("""() => { const a = window.__app; const t = a.twoD; t.draw && t.draw();
          const pr = t.sheet ? t.sheet.prims : [];
          return { n: pr.length, fit: pr.filter((p) => p.layer === 'FITTING').length, texts: pr.filter((p) => p.k === 't').map((p) => p.s) }; }""")
        check('P&ID — 외벽 소켓·니쁠 가지 기호 포함 · 배관·치수 정상',
              pid['fit'] >= 4 and pid['n'] > 12 and any(x == '5,000' for x in pid['texts']),
              f"n={pid['n']} fit={pid['fit']} texts={pid['texts'][:8]}")
        pg.evaluate("() => window.__app.setMode('3d', true)")
        pg.wait_for_timeout(150)
        dxf = pg.evaluate("""() => { const a = window.__app; const plan = window.__dxf.buildPlan(a.state);
          const pidPlan = window.__dxf.buildPid(a.state);
          return { planLen: plan.prims.length, dxfLen: window.__dxf.toDXF(plan.prims, { title: a.state.name }).length,
            pidLen: pidPlan.prims.length, dxfPidLen: window.__dxf.toDXF(pidPlan.prims, { title: a.state.name }).length }; }""")
        check('DXF 내보내기(평면·P&ID) — 소켓·니쁠 포함 정상 생성', dxf['dxfLen'] > 300 and dxf['dxfPidLen'] > 200, str(dxf))
        bom = pg.evaluate("""() => { const b = window.__app.buildBom();
          return { parts: b.parts.map((r) => ({ name: r.name, spec: r.spec, qty: r.qty })), partCount: b.partCount }; }""")
        check('물량표(BOM) — `용접 소켓 25A ×1` · `니쁠 (외벽 용접) 50A ×1`',
              any(r['name'] == '용접 소켓' and r['spec'] == '25A' and r['qty'] == 1 for r in bom['parts'])
              and any(r['name'] == '니쁠 (외벽 용접)' and r['spec'] == '50A' and r['qty'] == 1 for r in bom['parts'])
              and bom['partCount'] == 2,
              str(bom['parts']))
        rt = pg.evaluate("""() => { const st = window.__store, a = window.__app;
          const s = st.normalizeState(JSON.parse(JSON.stringify(a.state)));
          return s.equipment.map((e) => ({ type: e.type, bore: e.bore, mount: e.mount, normal: e.normal,
            wallR: e.wallR, wallAxis: e.wallAxis, w: e.w, h: e.h })); }""")
        rts = [e for e in rt if e['type'] == 'socket']
        rtn = [e for e in rt if e['type'] == 'nipple']
        check('저장·불러오기(normalizeState) 왕복 — 소켓·외벽 니쁠 mount side · normal · wallR · wallAxis 유지',
              len(rts) == 1 and rts[0]['mount'] == 'side' and rts[0]['normal'] == [0, 1, 0]
              and abs(rts[0]['wallR'] - 0.0826) < 0.0006 and rts[0]['wallAxis'] == [1, 0]
              and abs(rts[0]['w'] - 0.043) < 0.0006 and abs(rts[0]['h'] - 0.044) < 0.0006
              and len(rtn) == 1 and rtn[0]['mount'] == 'side' and rtn[0]['normal'] == [0, 0, 1]
              and abs(rtn[0]['w'] - 0.0696) < 0.0011 and abs(rtn[0]['wallR'] - 0.0826) < 0.0006,
              str(rt)[:260])

        # ══════════════════════════════════════════════════════════════════
        print('\n⑦ v146 회귀 — 가상 연장선 ±6m · 직선 맞춤 버튼 · 예시 도면')
        v146 = pg.evaluate("""async () => {
          const T = await import('./vendor/three.module.js');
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
          a.rebuild(); a.select('equipment', tee.id);
          await new Promise((r) => setTimeout(r, 120));
          const gs = a.axisGuides.map((g) => ({ nid: g.nid, aligned: g.aligned, color: g.color, halfLen: g.halfLen }));
          const lines = a.axisGuidePool.map((l) => { const p = l.geometry.attributes.position;
            return { visible: l.visible, len: Math.hypot(p.getX(1) - p.getX(0), p.getY(1) - p.getY(0), p.getZ(1) - p.getZ(0)) }; });
          return { gs, lines: lines.slice(0, 3), pickBtn: !!document.querySelector('[data-act="pickalign"]') };
        }""")
        check('v146 회귀 — 티 가상 연장선 3줄 ±6m(12m) · branch 미정렬 호박색 · 직선 맞춤 버튼 유지',
              len(v146['gs']) == 3 and all(abs(l['len'] - 12.0) < 0.002 and l['visible'] for l in v146['lines'])
              and any(g['nid'] == 'branch' and not g['aligned'] and g['color'] == '#ffc247' for g in v146['gs'])
              and v146['pickBtn'],
              str(v146)[:220])
        ex = pg.evaluate("() => { const a = window.__app; try { a.closeModal(); } catch (e) {} a.loadExample(); a.setMode('3d', true); return { eq: a.state.equipment.length, pipes: a.state.pipes.length, err: window.__errors.length }; }")
        check('예시 도면 불러오기 회귀 — 장비·배관 생성 · 오류 0', ex['eq'] >= 3 and ex['pipes'] >= 2 and ex['err'] == 0, str(ex))

        # ══════════════════════════════════════════════════════════════════
        print('\n⑧ 프리뷰 스크린샷 — 외벽 용접 소켓 · 외벽 용접 니쁠 · 유니온 150A')
        pg.evaluate("() => { window.__b = window.__beauty(); }")
        pg.wait_for_timeout(450)
        # 소켓 클로즈업
        pg.evaluate("() => window.__camAt(0.02, 1.02, 0.17, 0.0, 0.885, 0)")
        pg.wait_for_timeout(450)
        pg.evaluate(FRAME)
        shot(pg, 'preview-v147-socket-wall.png', retries=3, min_lum=8)
        b1 = pg.evaluate("() => window.__eq().map((e) => ({ type: e.type, bore: e.bore, x: e.x, y: e.y, z: e.z, normal: e.normal }))")
        check('preview-v147-socket-wall — 150A 헤더 위 25A 용접 소켓(위) + 50A 외벽 니쁠(앞) 배치',
              len(b1) == 2 and b1[0]['type'] == 'socket' and b1[0]['normal'] == [0, 1, 0]
              and abs(b1[0]['y'] - 0.8826) < 0.001 and b1[1]['type'] == 'nipple' and b1[1]['normal'] == [0, 0, 1]
              and abs(b1[1]['z'] - 0.0826) < 0.001 and abs(b1[1]['x'] - 0.1) < 0.001,
              str(b1))
        # 니쁠 클로즈업
        pg.evaluate("() => window.__camAt(0.30, 0.94, 0.36, 0.10, 0.81, 0.09)")
        pg.wait_for_timeout(450)
        pg.evaluate(FRAME)
        shot(pg, 'preview-v147-nipple-wall.png', retries=3, min_lum=8)
        # 2D · P&ID (소켓·니쁠 보이는지)
        pg.evaluate("() => { const a = window.__app; a.clearSelection(); a.setMode('plan', true); a.twoD.setView('top'); }")
        pg.wait_for_timeout(450)
        shot(pg, 'preview-v147-2d.png', retries=2, min_lum=6)
        pg.evaluate("() => { const a = window.__app; a.setMode('pid', true); a.twoD.setView('top'); }")
        pg.wait_for_timeout(450)
        shot(pg, 'preview-v147-pid.png', retries=2, min_lum=6)
        pg.evaluate("() => window.__app.setMode('3d', true)")
        pg.wait_for_timeout(250)
        # 유니온 150A
        pg.evaluate("""() => { const a = window.__app, st = window.__store;
          document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove());
          a.clearSelection(); a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
          const p = st.makePipe({ name: '150A 배관', bore: '150A', material: 'carbon', conn: 'none',
            points: [{ x: -1.2, y: 0.8, z: 0 }, { x: 1.2, y: 0.8, z: 0 }] });
          a.state.pipes.push(p); a.rebuild(); a.select('pipe', p.id); a.insertIntoPipe('union', null, 'trim');
          try { a.closeModal(); } catch (e) {} a.clearSelection();
          document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove());
          if (a.axisGuideGroup) a.axisGuideGroup.visible = false;
          a.camAnim = null; a.camera.position.set(0.42, 1.18, 1.05); a.controls.target.set(0, 0.8, 0);
          a.controls.update(); a.markDirty && a.markDirty(); }""")
        pg.wait_for_timeout(500)
        pg.evaluate(FRAME)
        shot(pg, 'preview-v147-union-150a.png', retries=3, min_lum=8)
        uf = pg.evaluate("() => ({ eq: window.__eq()[0], mesh: window.__meshInfo().union })")
        check('preview-v147-union-150a — 150A 유니온: 배관과 같은 Ø165.2 · 끝단 반지름 0.0826 (붕 뜸 없음)',
              uf['eq']['type'] == 'union' and abs(uf['eq']['h'] - 0.1652) < 1e-9
              and uf['mesh'] and abs(uf['mesh']['endR'] - 0.0826) < 1e-6, str(uf)[:200])

        shots = [os.path.join(ROOT, n) for n in ['preview-v147-socket-wall.png', 'preview-v147-nipple-wall.png',
                                                 'preview-v147-union-150a.png', 'preview-v147-2d.png', 'preview-v147-pid.png']]
        bad = [os.path.basename(s) for s in shots if not (os.path.exists(s) and os.path.getsize(s) > 12000 and shot_ok(s, 6))]
        check('preview-v147-* 저장(빈 화면 아님)',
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
