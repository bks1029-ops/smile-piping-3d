#!/usr/bin/env python3
"""이지배관 v155(v1.0.66 · versionCode 68) 검증 — ↔️ 좌우 맞춤: 포트 점(엘보 입구 등)의 수평 좌표(X·Z)에 맞춤.

사용자 제보 2026-12-23 12:06 (`34906` 캡처 · 티 분기관 위 `↔️ 좌우 맞춤`):
  `"좌우맞춤했는데 안움직여"` · `"이미 엘보랑 일직선이래"`
  상대가 `EL-192 90° 엘보 입구` 처럼 가로(X) 포트면 tAxis 성분을 지우며 wx 가 0 이 돼버려
  `이미 EL-192 90° 엘보 입구와 일직선입니다 · 0.0mm` 만 뜨고 좌우로 안 움직였다.
① 포트 점 대상 ↔️ 좌우 맞춤 — tAxis 를 빼기 전 실제 수평 오프셋(rawX·rawZ)으로 그 점의 X·Z 에 맞춘다.
   · 수평 배관 위에 얹힌 부속(티 분기관 등)은 그 배관 축 방향으로만 미끄러져 배관을 벗어나지 않는다.
   · 배관(중심선) 대상은 기존대로(수직인 수평 축 하나를 0.0mm 로).
② 안내 토스트 — 안 움직일 때 `이미 … 일직선입니다 · 0.0mm` 대신 어느 축이 맞았는지 이름 표시
   (`좌우(X)·앞뒤(Z) 맞음`, `좌우(X) 이미 맞음 · 앞뒤(Z) +300mm 차이 — 얹힌 배관(X축) 위라 …`).
③ ↕️ 높이 맞춤 · 🎯 전체 일직선 회귀 유지.

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v155.py [--browser-only]
"""
import functools
import hashlib
import http.server
import json
import math
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8996
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.66'
CODE = 68
WEB = 'v155'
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
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
  hide(['#drawer', '#viewHud', '#hud', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#drawHud', '#handTip']);
  if (a.cmdMarker) a.cmdMarker.visible = false;
  window.__camAt = (x, y, z, tx, ty, tz) => { const a = window.__app; a.camAnim = null;
    a.camera.position.set(x, y, z); a.controls.target.set(tx, ty, tz); a.controls.update(); a.markDirty && a.markDirty(); };
  window.__screenOf = (p) => { const r = a.renderer.domElement.getBoundingClientRect();
    const v = new window.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height }; };
  window.__tapAt = (p) => { const s = window.__screenOf(p); window.__app.handleCanvasTap({ clientX: s.x, clientY: s.y }); return s; };
  window.__toast = () => { const els = document.querySelectorAll('#toastHost .toast'); return els.length ? els[els.length - 1].textContent : ''; };
  window.__clickProp = (sel) => { const el = document.querySelector('#propBody ' + sel); if (!el) return false; el.click(); return true; };
  window.__resetDraw = (opt) => {
    const o = opt || {};
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute && a.cancelLinkRoute(); a.clearSelection && a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    a.dirFrame = 'plan';
    a.cmdBore = o.bore || '80A'; a.cmdConn = 'none'; a.cmdMaterial = 'carbon';
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0;
    a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.diag45 = false;
    a.setCmdCursor({ x: 0, y: 0, z: 0 }, true);
    a.undoStack.length = 0;
    a.rebuild && a.rebuild();
  };
  // ── ① 재현 씬 — 수평 흑관(위) 위 티 분기관 ↔ 위쪽 가로 포트 EL-192 90° 엘보 입구 ──────────────
  //  EL-192: inDir [-1,0,0] → 입구 접합면(legA) 축이 −X(가로) · 출구(legB) 축은 +Z → 입구가 대상으로 뽑힌다.
  //  zOff 인자: 엘보를 Z 로 띄워 `얹힌 배관 축(X)은 이미 맞고 앞뒤(Z)만 어긋남` 케이스 재현.
  window.__sceneXZ = (zOff) => {
    const st = window.__store;
    window.__resetDraw({});
    const zE = zOff == null ? 0 : zOff;
    const P = st.makePipe({ name: 'PL-101 흑관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: -1.2, y: 0.30, z: 0 }, { x: 1.2, y: 0.30, z: 0 }] });
    const tee = st.makeEquipment('tee', { name: 'TE-121 티 분기관', bore: '80A', bore1: '80A', bore2: '80A',
      x: -0.40, y: 0.30, z: 0, branch: 'up', rot: 0 });
    const el = st.makeEquipment('elbow', { name: 'EL-192 90° 엘보', bore: '80A',
      x: 0.55, y: 1.10, z: zE, inDir: [-1, 0, 0], outDir: [0, 0, 1] });
    a.state.pipes.push(P); a.state.equipment.push(tee, el);
    a.rebuild();
    window.__teeId = tee.id; window.__elId = el.id; window.__pipeId = P.id;
    const faces = st.equipConnectFaces(el);
    const inlet = faces.find((f) => f.nid === 'legA');
    window.__inlet = { ...inlet.tip };
    window.__tapEl = { x: 0.55, y: 1.10, z: zE };
    window.__camAt(0.6, 1.8, 3.2, 0.05, 0.72, 0.05);
    return { tee: { x: tee.x, y: tee.y, z: tee.z }, el: { x: el.x, y: el.y, z: el.z },
      inlet: inlet.tip, inletAxis: inlet.axis, label: 'EL-192 90° 엘보 입구' };
  };
  window.__tee = () => { const e = a.state.equipment.find((x) => x.id === window.__teeId);
    return e ? { x: e.x, y: e.y, z: e.z } : null; };
  window.__selTee = () => { const a = window.__app; a.select('equipment', window.__teeId); a.propsGuardUntil = 0; a.propsGhostUntil = 0; };
  window.__xzInfo = () => { const a = window.__app; const t = window.__tee();
    const sup = t ? a.supportHorizontalAxisOf([{ spec: a.state.equipment.find((x) => x.id === window.__teeId) }]) : null;
    return { tee: t, sup, toast: window.__toast(), mode: !!a.pickAlignMode, bar: document.querySelector('#pickBar').hidden,
      undo: a.undoStack.length, lastMove: a.lastMove,
      dxInlet: t && window.__inlet ? +(t.x - window.__inlet.x).toFixed(5) : null,
      dzInlet: t && window.__inlet ? +(t.z - window.__inlet.z).toFixed(5) : null }; };
  window.__runXZ = () => { window.__selTee(); a.propsGuardUntil = 0; a.propsGhostUntil = 0;
    return window.__clickProp('button[data-act="pickalign"]'); };
  // ── ② 배관 중심선 대상(기존 동작) — v153 맞춤 씬과 같은 두 수평 배관 ─────────────────────────
  window.__scenePipe = () => {
    const st = window.__store;
    window.__resetDraw({});
    const P1 = st.makePipe({ name: 'PL-201 기준 배관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: -0.5, y: 1.2, z: 0 }, { x: 0.5, y: 1.2, z: 0 }] });
    const P2 = st.makePipe({ name: 'PL-202 옮길 배관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: -0.5, y: 1.0, z: 0.3 }, { x: 0.5, y: 1.0, z: 0.3 }] });
    a.state.pipes.push(P1, P2);
    a.rebuild();
    window.__p1 = P1.id; window.__p2 = P2.id;
    window.__tgt = { x: 0.1, y: 1.2, z: 0 };
    window.__camAt(0.1, 2.5, 2.2, 0.1, 1.1, 0.1);
    return { p1: P1.id, p2: P2.id };
  };
  window.__pipePts = (id) => { const p = a.state.pipes.find((x) => x.id === id); return p ? p.points.map((q) => ({ ...q })) : null; };
  window.__selPipe2 = () => { const a = window.__app; a.select('pipe', window.__p2); a.propsGuardUntil = 0; a.propsGhostUntil = 0; };
  // ── ⑤ 얹힌 배관 없음 — 수평 배관 밖(허공 y 0.75)에 선 밸브 ↔ EL-193 가로 포트 입구(−X) : X·Z 둘 다 그 점에 ──
  window.__sceneFree = () => {
    const st = window.__store;
    window.__resetDraw({});
    const P = st.makePipe({ name: 'PL-301 흑관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: -1.2, y: 0.30, z: 0 }, { x: 1.2, y: 0.30, z: 0 }] });
    const el2 = st.makeEquipment('elbow', { name: 'EL-193 90° 엘보', bore: '80A',
      x: 0.55, y: 1.10, z: 0.15, inDir: [-1, 0, 0], outDir: [0, 0, 1] });
    // 밸브는 배관 위가 아닌 허공(y 0.75 · z 0.15)에 — 얹힌 배관 없음
    const v = st.makeEquipment('valve', { name: 'GV-401 밸브', bore: '80A', x: -0.20, y: 0.75, z: 0.35, dir: [1, 0, 0] });
    a.state.pipes.push(P); a.state.equipment.push(el2, v);
    a.rebuild();
    window.__vId = v.id; window.__el2Id = el2.id;
    const f2 = st.equipConnectFaces(el2).find((f) => f.nid === 'legA');
    window.__inlet2 = { ...f2.tip };
    window.__tapEl2 = { x: 0.55, y: 1.10, z: 0.15 };
    window.__camAt(0.6, 1.8, 3.2, 0.05, 0.72, 0.05);
    return { v: v.id, el: el2.id, inlet: f2.tip, axis: f2.axis };
  };
  window.__selById = (id) => { const a = window.__app; a.select('equipment', id); a.propsGuardUntil = 0; a.propsGhostUntil = 0; };
  window.__eqOf = (id) => { const e = a.state.equipment.find((x) => x.id === id); return e ? { x: e.x, y: e.y, z: e.z } : null; };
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
    print('\n⓪ 파일 — 버전 · 캐시 버스터 · esprima · APK/AAB · v155 표식')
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
    check('index.html ?v=155 2곳(css·main.js) · ?v=154 없음',
          idx.count('?v=155') == 2 and '?v=154' not in idx,
          f"v155={idx.count('?v=155')} v154={idx.count('?v=154')}")
    stale = [f for f in js_files if '?v=154' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=155' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=154 없음 · ?v=155 사용(6파일)', not stale and len(used) == 6,
          f'v155 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v155 · 웹 v155 · 앱 v1.0.66)',
          'id="appVer"' in idx and '>v155<' in idx and '웹 v155 · 앱 v1.0.66' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.66 / 68 / v155',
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
    check('downloads/easypipe.apk = easypipe-v1.0.66.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.66 링크 · 1.0.65 없음', 'easypipe-v1.0.66.apk' in dl and '1.0.65' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 68 / 1.0.66',
          'versionCode = 68' in gr and 'versionName = "1.0.66"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v155(1.0.66) 항목', '| **155** | **1.0.66**' in logtxt)
    check('docs/android-app.md 최신 1.0.66 / 68', 'versionCode `68` · versionName `1.0.66`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    mn = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    check('main.js v155 표식 — rawX·rawZ 기준점(center) · xzBlocked · 좌우(X)·앞뒤(Z) 안내 · v154 표식 유지',
          'const anchorX = isPipeSrc ? src.pf.p.x' in mn and 'const rawX = tPoint.x - anchorX' in mn
          and 'xzBlocked' in mn and '좌우(X)' in mn and '앞뒤(Z)' in mn
          and mn.count('const margin = 0.002;') == 2 and 'res.avoidOf' in mn
          and 'if (axis === \'x\') dx = wx; else dz = wz;' in mn)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 68 / 1.0.66',
          "versionCode='68'" in apk_badging and "versionName='1.0.66'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — ?v=155 · v155 표식(xzBlocked·anchorX) · ?v=154 없음',
              '?v=155' in m and 'xzBlocked' in m and 'const anchorX = isPipeSrc' in m
              and 'v155' in i2 and '?v=154' not in m and '?v=154' not in i2)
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
        pg.goto(f'{base}/index.html?v=155', wait_until='networkidle')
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
        check('페이지 #appVer v155 (title 웹 v155 · 앱 v1.0.66)', ver['app'] == 'v155' and '웹 v155 · 앱 v1.0.66' in ver['title'], str(ver))

        # ══════════════════════════════════════════════════════════════════
        print('\n① 재현 — 수평 흑관 위 티 분기관 ↔ 위쪽 가로 포트 EL-192 90° 엘보 입구 · ↔️ 좌우 맞춤')
        s1 = pg.evaluate("() => window.__sceneXZ(0)")
        pg.wait_for_timeout(280)
        check('씬 — 티(x −0.40 · y 0.30 · z 0) 흑관 위 · EL-192 입구 접합면 = (−X 가로 포트 · x 0.436 · z 0)',
              abs(s1['inlet']['x'] - 0.436) < 0.001 and abs(s1['inlet']['z']) < 0.001
              and abs(s1['inletAxis']['x'] + 1) < 0.001,
              f"inlet={s1['inlet']} axis={s1['inletAxis']}")
        pre = pg.evaluate("() => window.__xzInfo()")
        check('맞추기 전 — 티 중심 X 와 엘보 입구 X 차이 836mm · 얹힌 배관 축 sup=x',
              pre['sup'] == 'x' and abs(pre['tee']['x'] + 0.40) < 0.001 and abs(pre['dxInlet'] + 0.836) < 0.002,
              f"tee={pre['tee']} sup={pre['sup']} dxInlet={pre['dxInlet']}")
        okb = pg.evaluate("() => window.__runXZ()")
        pg.wait_for_timeout(200)
        pb = pg.evaluate("() => ({ mode: !!window.__app.pickAlignMode, kind: window.__app.pickAlignKind, bar: document.querySelector('#pickBar').hidden })")
        check('`↔️ 좌우 맞춤` 칩(data-act=pickalign) → pickAlignKind xz · 안내 바 표시',
              okb and pb['mode'] and pb['kind'] == 'xz' and not pb['bar'], str(pb))
        pg.evaluate("() => window.__tapAt(window.__tapEl)")
        pg.wait_for_timeout(400)
        a1 = pg.evaluate("() => window.__xzInfo()")
        check('캔버스 탭 → 티 X −0.400 → 0.436 (ΔX +836mm) · Y 0.30 · Z 0 유지 (높이 유지)',
              abs(a1['tee']['x'] - 0.436) < 0.001 and abs(a1['tee']['y'] - 0.30) < 0.001
              and abs(a1['tee']['z']) < 0.001,
              f"tee={a1['tee']}")
        check('티 중심 = 엘보 입구와 같은 수직선상 — ΔX 0.000m · ΔZ 0.000m · 얹힌 배관(X) 위 유지(sup=x)',
              abs(a1['dxInlet']) < 0.0005 and abs(a1['dzInlet']) < 0.0005 and a1['sup'] == 'x',
              f"dxInlet={a1['dxInlet']} dzInlet={a1['dzInlet']} sup={a1['sup']}")
        check('토스트 `↔️ 좌우 맞춤` · `EL-192 90° 엘보 입구` · `0.0mm` · `ΔX +836mm` · 모드 해제 · 안내 바 숨김 · Undo +1',
              '좌우 맞춤' in a1['toast'] and 'EL-192 90° 엘보 입구' in a1['toast'] and '0.0mm' in a1['toast']
              and 'ΔX +836mm' in a1['toast'] and (not a1['mode']) and a1['bar'] and a1['undo'] == 1,
              f"toast={a1['toast']!r}")
        check('lastMove — `↔️ 좌우 맞춤 · EL-192 90° 엘보 입구 · 0.0mm (ΔX +836mm 이동)`',
              a1['lastMove'] == '↔️ 좌우 맞춤 · EL-192 90° 엘보 입구 · 0.0mm (ΔX +836mm 이동)', str(a1['lastMove']))
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        u1 = pg.evaluate("() => window.__tee()")
        check('되돌리기 → 티 x −0.400 원복', abs(u1['x'] + 0.40) < 0.001 and abs(u1['y'] - 0.30) < 0.001, str(u1))

        # ══════════════════════════════════════════════════════════════════
        print('\n② 이미 맞음 — 같은 자리에서 ↔️ 좌우 맞춤 다시 → 0.0mm · 어느 축이 맞았는지 이름 표시')
        pg.evaluate("() => { window.__runXZ(); window.__tapAt(window.__tapEl); }")
        pg.wait_for_timeout(350)
        pg.evaluate("() => window.__runXZ()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tapEl)")
        pg.wait_for_timeout(350)
        a2 = pg.evaluate("() => window.__xzInfo()")
        check('이미 좌우(X)·앞뒤(Z) 맞음 — 안 움직임(tee x 0.436 · undo 그대로 1) · 토스트에 `이미`·`EL-192 90° 엘보 입구`·`좌우(X)`·`앞뒤(Z)`·`맞음`·`0.0mm`',
              abs(a2['tee']['x'] - 0.436) < 0.001 and a2['undo'] == 1
              and '이미' in a2['toast'] and 'EL-192 90° 엘보 입구' in a2['toast']
              and '좌우(X)' in a2['toast'] and '앞뒤(Z)' in a2['toast']
              and '맞음' in a2['toast'] and '0.0mm' in a2['toast']
              and '일직선입니다 · 0.0mm' not in a2['toast'],
              f"toast={a2['toast']!r} undo={a2['undo']}")

        # ══════════════════════════════════════════════════════════════════
        print('\n③ 얹힌 배관 축(X)은 맞고 앞뒤(Z)만 어긋남 — 배관을 벗어나지 않게 X로만 이동 · 이유 안내')
        s3 = pg.evaluate("() => window.__sceneXZ(0.06)")
        pg.wait_for_timeout(280)
        pg.evaluate("() => window.__runXZ()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tapEl)")
        pg.wait_for_timeout(400)
        a3 = pg.evaluate("() => window.__xzInfo()")
        check('Z 로 띄운 엘보(z 0.06) → 티는 X 로만 836mm 이동 (X 0.436 · Z 0 유지 · 배관 위) · ΔX +836mm · ΔZ 없음',
              abs(a3['tee']['x'] - 0.436) < 0.001 and abs(a3['tee']['z']) < 0.001
              and 'ΔX +836mm' in a3['toast'] and 'ΔZ' not in a3['toast'] and a3['sup'] == 'x',
              f"tee={a3['tee']} toast={a3['toast']!r}")
        pg.evaluate("() => window.__runXZ()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tapEl)")
        pg.wait_for_timeout(350)
        a3b = pg.evaluate("() => window.__xzInfo()")
        check('다시 누름 — X 이미 맞음 · Z +60mm 차이 · `얹힌 배관(X축)` 안내 · 배관을 벗어나지 않게 안 움직임(Z 0 유지 · undo 1)',
              abs(a3b['tee']['x'] - 0.436) < 0.001 and abs(a3b['tee']['z']) < 0.001 and a3b['undo'] == 1
              and '좌우(X) 이미 맞음' in a3b['toast'] and '앞뒤(Z) +60mm 차이' in a3b['toast']
              and '얹힌 배관(X축)' in a3b['toast'],
              f"toast={a3b['toast']!r} tee={a3b['tee']}")

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 배관 중심선 대상(기존 동작) — ↔️ 좌우 맞춤 ΔZ −300mm · 다시 누르면 `앞뒤(Z)` 이름 안내')
        pg.evaluate("() => window.__scenePipe()")
        pg.wait_for_timeout(280)
        pg.evaluate("() => window.__selPipe2()")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign\"]')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tgt)")
        pg.wait_for_timeout(350)
        p1 = pg.evaluate("() => ({ pts: window.__pipePts(window.__p2), toast: window.__toast(), undo: window.__app.undoStack.length })")
        check('배관↔배관 ↔️ 좌우 맞춤 → Z 0.3 → 0 (ΔZ −300mm) · Y 1.0 · X −0.5 유지 · 토스트 `좌우 맞춤`·`ΔZ -300mm`',
              abs(p1['pts'][0]['z']) < 0.0005 and abs(p1['pts'][0]['y'] - 1.0) < 0.0005
              and abs(p1['pts'][0]['x'] + 0.5) < 0.0005 and '좌우 맞춤' in p1['toast']
              and 'ΔZ -300mm' in p1['toast'] and p1['undo'] == 1,
              f"pts0={p1['pts'][0]} toast={p1['toast'][:70]!r}")
        pg.evaluate("() => { window.__selPipe2(); window.__propsGuard = 0; }")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign\"]')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tgt)")
        pg.wait_for_timeout(350)
        p2 = pg.evaluate("() => ({ pts: window.__pipePts(window.__p2), toast: window.__toast(), undo: window.__app.undoStack.length })")
        check('이미 맞은 배관 중심선 — 안 움직임(undo 1) · 토스트 `일직선입니다`·`앞뒤(Z) 이미 맞음`·`0.0mm`',
              abs(p2['pts'][0]['z']) < 0.0005 and p2['undo'] == 1
              and '일직선입니다' in p2['toast'] and '앞뒤(Z) 이미 맞음' in p2['toast'] and '0.0mm' in p2['toast'],
              f"toast={p2['toast']!r}")
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        p3 = pg.evaluate("() => window.__pipePts(window.__p2)")
        check('배관 되돌리기 → z 0.3 복원', abs(p3[0]['z'] - 0.3) < 0.0005, str(p3[0]))

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 얹힌 배관 없는 장비 — EL-193 가로 포트 입구에 X·Z 둘 다 맞춤 (Y 유지)')
        s5 = pg.evaluate("() => window.__sceneFree()")
        pg.wait_for_timeout(280)
        pg.evaluate("() => window.__selById(window.__vId)")
        pg.wait_for_timeout(150)
        pg.evaluate("() => { window.__app.propsGuardUntil = 0; window.__app.propsGhostUntil = 0; }")
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign\"]')")
        pg.wait_for_timeout(200)
        # 대상: EL-193 (EL-192 와 같은 자리에 z 0.15 · inDir [-1,0,0]) 의 본체 — 입구 포트 점 기준
        pg.evaluate("() => window.__tapAt(window.__tapEl2)")
        pg.wait_for_timeout(380)
        v1 = pg.evaluate("() => ({ v: window.__eqOf(window.__vId), toast: window.__toast(), undo: window.__app.undoStack.length })")
        inl = s5['inlet']
        check('허공 밸브(no sup) ↔ EL-193 입구(−X 가로 포트) → 밸브 중심 X·Z 가 입구 점에 0.0mm · Y 0.75 유지 · X·Z 둘 다 이동',
              abs(v1['v']['x'] - inl['x']) < 0.001 and abs(v1['v']['z'] - inl['z']) < 0.001
              and abs(v1['v']['y'] - 0.75) < 0.001 and 'ΔX' in v1['toast'] and 'ΔZ' in v1['toast'],
              f"v={v1['v']} inlet={inl} toast={v1['toast'][:80]!r}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ ↕️ 높이 맞춤 · 🎯 전체 일직선 회귀 (v153)')
        pg.evaluate("() => window.__scenePipe()")
        pg.wait_for_timeout(280)
        pg.evaluate("() => window.__selPipe2()")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickaligny\"]')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tgt)")
        pg.wait_for_timeout(350)
        y1 = pg.evaluate("() => ({ pts: window.__pipePts(window.__p2), toast: window.__toast(), undo: window.__app.undoStack.length })")
        check('↕️ 높이 맞춤 → Y 1.0 → 1.2 (ΔY +200mm) · Z 0.3 유지 · 토스트 `ΔY +200mm`',
              abs(y1['pts'][0]['y'] - 1.2) < 0.0005 and abs(y1['pts'][0]['z'] - 0.3) < 0.0005
              and '높이 맞춤' in y1['toast'] and 'ΔY +200mm' in y1['toast'] and y1['undo'] == 1,
              f"pts0={y1['pts'][0]} toast={y1['toast'][:70]!r}")
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        pg.evaluate("() => { window.__selPipe2(); window.__app.propsGuardUntil = 0; window.__app.propsGhostUntil = 0; }")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign3d\"]')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tgt)")
        pg.wait_for_timeout(350)
        al = pg.evaluate("() => ({ pts: window.__pipePts(window.__p2), toast: window.__toast(), undo: window.__app.undoStack.length })")
        check('🎯 전체 일직선 → Y 1.2 · Z 0 한 번에 · `ΔY +200mm`·`ΔZ -300mm`·`0.0mm`',
              abs(al['pts'][0]['y'] - 1.2) < 0.0005 and abs(al['pts'][0]['z']) < 0.0005
              and abs(al['pts'][0]['x'] + 0.5) < 0.0005 and '전체 일직선' in al['toast']
              and 'ΔY +200mm' in al['toast'] and 'ΔZ -300mm' in al['toast'] and al['undo'] == 1,
              f"pts0={al['pts'][0]} toast={al['toast'][:90]!r}")
        pg.evaluate("() => window.__app.undo()")
        pg.wait_for_timeout(250)
        # 부속 ↔ 배관 전체 일직선 (v153 ③ 마지막) — 밸브 하나 추가해 회귀 확인
        pg.evaluate("""() => { const st = window.__store; const a = window.__app;
          const v = st.makeEquipment('valve', { name: 'GV-401 밸브', bore: '80A', x: 0, y: 0.95, z: 0.25 });
          a.state.equipment.push(v); a.rebuild(); window.__v401 = v.id; }""")
        pg.wait_for_timeout(200)
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__v401); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign3d\"]')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => { const a = window.__app; window.__tapAt(window.__tgt); }")
        pg.wait_for_timeout(350)
        v4 = pg.evaluate("() => { const e = window.__app.state.equipment.find((x) => x.id === window.__v401); return { x: e.x, y: e.y, z: e.z, toast: window.__toast() }; }")
        check('부속(80A 밸브) 🎯 전체 일직선 → 중심 y 1.2 · z 0 · x 0 · 토스트 `0.0mm`',
              abs(v4['y'] - 1.2) < 0.0005 and abs(v4['z']) < 0.0005 and abs(v4['x']) < 0.0005
              and '0.0mm' in v4['toast'], f"v={v4}")
        # 이미 맞은 전체 일직선 토스트 — 축 이름 포함
        pg.evaluate("() => { const a = window.__app; a.select('equipment', window.__v401); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }")
        pg.wait_for_timeout(150)
        pg.evaluate("() => window.__clickProp('button[data-act=\"pickalign3d\"]')")
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__tapAt(window.__tgt)")
        pg.wait_for_timeout(350)
        v5 = pg.evaluate("() => window.__toast()")
        check('이미 맞은 🎯 전체 일직선 → 토스트에 `높이(Y)`·`앞뒤(Z)`·`맞음`·`0.0mm` (어느 축이 맞았는지)',
              '전체 일직선입니다' in v5 and '높이(Y)' in v5 and '앞뒤(Z)' in v5 and '맞음' in v5 and '0.0mm' in v5,
              f"toast={v5!r}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑦ 프리뷰 스크린샷 — preview-v155-align-xz.png (맞춘 직후 · 토스트 표시)')
        pg.evaluate("() => window.__sceneXZ(0)")
        pg.wait_for_timeout(280)
        pg.evaluate("""() => { const a = window.__app;
          try { a.closeModal(); } catch (e) {}
          const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
          hide(['#topbar', '#cmdForm', '#dirPad', '#props', '#viewHud', '#drawer', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#pickBar', '#hud']);
          document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove()); }""")
        pg.evaluate("() => window.__runXZ()")
        pg.wait_for_timeout(200)
        # pickBar 은 이미 display:none 이지만 hidden 상태로 동작에는 지장 없음 — 탭은 3D 캔버스로 간다
        pg.evaluate("() => window.__tapAt(window.__tapEl)")
        pg.wait_for_timeout(380)
        # 스크린샷(소프트웨어 렌더)이 5초쯤 걸려 토스트 자동 닫힘(6초)에 걸리지 않게 타이머를 잠시 멈춘다
        pg.evaluate("() => { const a = window.__app; clearTimeout(a.toastTimer); clearTimeout(a.toastFadeTimer); }")
        pg.evaluate("() => { const a = window.__app; window.__camAt(0.5, 1.7, 2.9, 0.1, 0.68, 0.02); a.markDirty && a.markDirty(); }")
        pg.wait_for_timeout(300)
        pg.evaluate(FRAME)
        shot(pg, 'preview-v155-align-xz.png', retries=3, min_lum=8)
        pth = os.path.join(ROOT, 'preview-v155-align-xz.png')
        ss = pg.evaluate("() => ({ tee: window.__tee(), toast: window.__toast(), dx: window.__xzInfo().dxInlet })")
        check('preview-v155-align-xz.png — 저장 · 빈 화면 아님 · 티 x 0.436(입구와 0.0mm) · 토스트 `ΔX +836mm`',
              os.path.exists(pth) and os.path.getsize(pth) > 12000 and shot_ok(pth, 8)
              and abs(ss['tee']['x'] - 0.436) < 0.001 and abs(ss['dx']) < 0.0005
              and 'ΔX +836mm' in ss['toast'],
              f"{os.path.getsize(pth) // 1024 if os.path.exists(pth) else 0}KB · tee={ss['tee']} toast={ss['toast'][:60]!r}")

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
