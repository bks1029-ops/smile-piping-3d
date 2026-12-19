#!/usr/bin/env python3
"""이지배관 v142(v1.0.53 · versionCode 55) 검증 — 말풍선 축소·숨김 · 확대 속도 · On-Demand 렌더링(배터리 절전).

  ⓪ 파일: js 13파일 esprima · index `?v=142` 2곳(`?v=141` 0) · js 6파일 `?v=142` · #appVer v142 ·
       version.json 1.0.53/55/v142 · APK 크기·MD5 · AAB 크기 · download.html v1.0.53 · gradle 55/1.0.53 ·
       version-log v142 · docs/android-app.md · 새 코드 표식(memoScaleAt · MEMO_HIDE_DIST · MEMO_MIN_SCALE ·
       Math.min(3.5, Math.max(0.6, prev * 0.25)) · markDirty · sleep3d · tick3d · IDLE_GRACE_MS · controls change) ·
       APK badging·assets
  ① 3D 말풍선(#48854) — 가까이(≈2.5m) 보이고 · 멀어지면(≈12m) 치수 라벨(최소 0.42)과 달리 0.42 아래로
       배관과 함께 계속 줄고 · 더 멀면(≈19m) 숨겨지고(hidden·display none) · 다시 확대하면 나타난다 ·
       배관 말풍선도 같이 · 비교 스크린샷 preview-v142-memo-near.png · preview-v142-memo-mid.png · preview-v142-memo-far.png
  ② 멀리서 확대 속도(#48865) — 30m에서 휠 한 칸에 ≈2.5m(예전 0.6m 상한) · 40m에서 ≈3.3m(최대 3.5m) ·
       코앞 1.2m에서는 한 칸 ≈0.10m 로 정밀 유지 · 확대 중 anchorOrbitTarget 에 막히지 않음
  ③ On-Demand 3D 렌더링(#48900) — 정지 상태 1.2초간 renderer.render·updateDims·updateMemos 호출 0 ·
       잠든 뒤 휠 · 드래그 회전 · 보기 버튼(camAnim) · 선택 · 명령 실행 · 모드 전환 · CAD 뷰 · 리사이즈 ·
       captureView(컷 담기) 에서 바로 깨어나 렌더 · 다시 잠든다 · 2D 모드에서는 3D render 0
  ④ 콘솔·페이지 에러 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v142.py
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
VER = '1.0.53'
CODE = 55
WEB = 'v142'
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
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  a.__toast = () => (document.querySelector('#toastHost .toast') || {}).textContent || '';
  // v142 — 렌더·오버레이 호출 카운터(On-Demand 실측)
  window.__cnt = { r: 0, m: 0, d: 0 };
  window.__lastR = 0;
  const orig = a.renderer.render.bind(a.renderer);
  a.renderer.render = function (...args) { window.__cnt.r += 1; window.__lastR = performance.now(); return orig(...args); };
  const om = a.updateMemos.bind(a);
  a.updateMemos = function () { window.__cnt.m += 1; return om(); };
  const od = a.updateDims.bind(a);
  a.updateDims = function () { window.__cnt.d += 1; return od(); };
  a.__resetCnt = () => { window.__cnt.r = 0; window.__cnt.m = 0; window.__cnt.d = 0; };
  a.__cntNow = () => ({ r: window.__cnt.r, m: window.__cnt.m, d: window.__cnt.d, loop: !!a._loopOn });
  a.__clear = () => {
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.focusView = null; a.rebuild();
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
            page.wait_for_timeout(380 if i else 240)
            page.screenshot(path=path)
            if os.path.exists(path) and os.path.getsize(path) > 15000:
                return path
        except Exception as exc:
            print('   (스크린샷 재시도', name, str(exc)[:60], ')')
        page.wait_for_timeout(400)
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
    check('index.html ?v=142 2곳(css·main.js) · ?v=141 없음',
          idx.count('?v=142') == 2 and '?v=141' not in idx,
          f"v142={idx.count('?v=142')} v141={idx.count('?v=141')}")
    stale = [f for f in js_files if '?v=141' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=142' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=141 없음 · ?v=142 사용(6파일)', not stale and len(used) == 6,
          f'v142 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v142 · 웹 v142 · 앱 v1.0.53)',
          'id="appVer"' in idx and '>v142<' in idx and '웹 v142 · 앱 v1.0.53' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.53 / 55 / v142',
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
    check('downloads/easypipe.apk = easypipe-v1.0.53.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.53 링크 · 1.0.52 없음', 'easypipe-v1.0.53.apk' in dl and '1.0.52' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 55 / 1.0.53',
          'versionCode = 55' in gr and 'versionName = "1.0.53"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v142(1.0.53) 항목', '| **142** | **1.0.53**' in logtxt)
    check('docs/android-app.md 최신 1.0.53 / 55', 'versionCode `55` · versionName `1.0.53`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    main = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()

    check('main.js — 말풍선 배율 분리(memoScaleAt · MEMO_MIN_SCALE 0.22 · 0.42 최소값은 치수 라벨에만 유지)',
          'memoScaleAt(x, y, z) {' in main and 'this.MEMO_MIN_SCALE || 0.22' in main
          and 'const sc = this.memoScaleAt(a.x, a.y, a.z);' in main
          and 'Math.max(0.42, 5 / Math.max(d, 0.5))' in main
          and 'const sc = this.labelScaleAt(it.x, it.y, it.z);' in main)
    check('main.js — 멀리 축소하면 말풍선 숨김(MEMO_HIDE_DIST 17 · hidden=true)',
          'this.MEMO_HIDE_DIST = 17;' in main
          and 'if (cd > (this.MEMO_HIDE_DIST || 17)) { el.hidden = true; return; }' in main)
    check('main.js — 확대 상한 0.6m 고정 제거 · 거리 비례(Math.min(3.5, Math.max(0.6, prev * 0.25)))',
          'Math.min(3.5, Math.max(0.6, prev * 0.25))' in main
          and 'const want = Math.min(Math.max(step, minStep), 0.6);' not in main)
    check('main.js — On-Demand 렌더링(markDirty · sleep3d · tick3d · IDLE_GRACE_MS 400 · 안정화 1000ms)',
          'markDirty() {' in main and 'sleep3d() {' in main and 'tick3d() {' in main
          and 'this.renderer.setAnimationLoop(this._tick);' in main
          and 'this.renderer.setAnimationLoop(null);' in main
          and 'this.IDLE_GRACE_MS = 400;' in main and 'this._stableUntil = performance.now() + 1000;' in main
          and 'this.controls.addEventListener(\'change\', () => this.markDirty());' in main
          and "el.addEventListener('wheel', (e) => {\n      this.markDirty();" in main
          and "el.addEventListener('pointermove', (e) => {\n      this.markDirty();" in main)
    check('main.js — 화면이 바뀌는 진입점에서 깨우기(refreshScene·refreshDims·refreshMemos·refreshHighlight·resize·setMode·setView·집중 보기 · 문서 UI 이벤트)',
          main.count('this.markDirty();') >= 12
          and "['pointerdown', 'pointerup', 'click', 'input', 'change', 'keydown'].forEach((type) => {" in main
          and 'if (document.visibilityState === \'visible\') this.markDirty();' in main)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 55 / 1.0.53',
          "versionCode='55'" in apk_badging and "versionName='1.0.53'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — v142 · memoScaleAt · markDirty · tick3d',
              '?v=142' in m and 'memoScaleAt' in m and 'markDirty' in m and 'tick3d' in m
              and 'v142' in i2 and '?v=141' not in m and '?v=141' not in i2)
    except Exception as exc:
        check('APK assets 검사', False, str(exc)[:120])


def memo_state(pg):
    return pg.evaluate("""() => { const a = window.__app;
        const notes = (a.state.notes || []);
        const note = notes[notes.length - 1];
        const el = note ? a.memoNodes.get('note:' + note.id) : null;
        const pipeEl = a.memoNodes.get('pipe:' + a.state.pipes[0].id);
        const a0 = note ? a.memoAnchorOf('note', note) : null;
        const cd = a0 ? Math.hypot(a0.x - a.camera.position.x, a0.y - a.camera.position.y, a0.z - a.camera.position.z) : 0;
        const parse = (e) => {
          if (!e) return null;
          const m = /scale\\(([0-9.]+)\\)/.exec(e.style.transform || '');
          const cs = getComputedStyle(e);
          return { hidden: e.hidden, display: cs.display, vis: cs.visibility, scale: m ? parseFloat(m[1]) : null,
                   w: Math.round(e.getBoundingClientRect().width), origin: cs.transformOrigin };
        };
        return { cd: Math.round(cd * 100) / 100, note: parse(el), pipe: parse(pipeEl),
                 memoScale: a0 ? Math.round(a.memoScaleAt(a0.x, a0.y, a0.z) * 1000) / 1000 : null,
                 dimScale: a0 ? Math.round(a.labelScaleAt(a0.x, a0.y, a0.z) * 1000) / 1000 : null,
                 dist: Math.round(a.camera.position.distanceTo(a.controls.target) * 100) / 100 }; }""")


def set_cam_dist(pg, d):
    """controls.target 기준 거리 d(m)로 카메라를 옮긴다(방향 유지 · controls.update → change 이벤트로 깨어남)."""
    pg.evaluate("""(d) => { const a = window.__app;
        const t = a.controls.target; const dir = a.camera.position.clone().sub(t).normalize();
        a.camera.position.copy(t).addScaledVector(dir, d); a.controls.update(); }""", d)
    pg.wait_for_timeout(260)


def run_browser():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 1536, 'height': 900}, device_scale_factor=1, accept_downloads=True)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=142', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(500)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(600)
        pg.evaluate(SETUP)

        # ══════════════════════════════════════════════════════════════════
        print('\n① 3D 말풍선 — 가까이 보이고 · 멀어지면 배관과 함께 줄고 · 더 멀면 숨김 (#48854)')
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1300)
        # 말풍선: 예시 도면에 독립 메모 + 배관 메모 하나
        mk = pg.evaluate("""() => { const a = window.__app;
            a.runCommandLine('말풍선: 냉수 공급');
            a.state.pipes[0].memo = '토출 라인';
            a.refreshMemos();
            a.updateMemos();
            return { notes: (a.state.notes || []).length, nodes: a.memoNodes.size,
                     keys: [...a.memoNodes.keys()] }; }""")
        check('예시 도면에 말풍선 2개(독립 메모 + 배관 메모) — memoNodes 2개', mk['notes'] == 1 and mk['nodes'] == 2, str(mk))

        # 가까이 — 앵커에서 ~2.4m
        pg.evaluate("""() => { const a = window.__app; const n = a.state.notes[a.state.notes.length - 1];
            const a0 = a.memoAnchorOf('note', n);
            const dir = a.camera.position.clone().sub(a.controls.target).normalize();
            a.camera.position.set(a0.x + dir.x * 2.4, Math.max(0.9, a0.y + dir.y * 2.4), a0.z + dir.z * 2.4);
            a.controls.target.set(a0.x, Math.max(0.4, a0.y - 0.15), a0.z);
            a.controls.update(); }""")
        pg.wait_for_timeout(400)
        near = memo_state(pg)
        check('가까이(앵커 ~2.4m) — 말풍선 보임(hidden=false · display≠none) · 크기 ≈1.1(최대)',
              near['note'] and near['note']['hidden'] is False and near['note']['display'] != 'none'
              and 1.0 <= near['note']['scale'] <= 1.1 and near['cd'] < 4,
              f"cd={near['cd']} note={near['note']} dimScale={near['dimScale']}")
        shot(pg, 'preview-v142-memo-near.png')

        # 중간(멀리) — 앵커가 ~13~14m · 예전 0.42 최소값에 걸리지 않고 더 줄어든다
        pg.evaluate("""() => { const a = window.__app; const n = a.state.notes[a.state.notes.length - 1];
            const t = new a.camera.position.constructor(0, 0.6, 0); const a0 = a.memoAnchorOf('note', n);
            const dir = new a.camera.position.constructor(0.92, 0.62, 0.95).normalize();
            a.controls.target.set(t.x, t.y, t.z);
            a.camera.position.set(t.x + dir.x * 15, t.y + dir.y * 15, t.z + dir.z * 15);
            a.controls.update(); a.setDimMode('all'); }""")
        pg.wait_for_timeout(450)
        mid = memo_state(pg)
        dims_on = pg.evaluate("""() => window.__app.dimNodes.map((el) => ({ disp: el.style.display, sc: /scale\\(([0-9.]+)\\)/.exec(el.style.transform || '') })).map((d) => ({ disp: d.disp, sc: d.sc ? parseFloat(d.sc[1]) : null }))""")
        check('멀리(앵커 ~14m) — 말풍선은 아직 보이지만 0.42 아래로 계속 작아진다(memoScaleAt < 0.42)',
              mid['note'] and mid['note']['hidden'] is False and mid['note']['scale'] < 0.42 and mid['memoScale'] < 0.42,
              f"cd={mid['cd']} note={mid['note']} memoScaleAt={mid['memoScale']}")
        check('같은 거리에서 치수 라벨은 기존 최소 0.42 유지(labelScaleAt) · dimNodes 표시',
              mid['dimScale'] == 0.42 and len(dims_on) >= 2 and all(d['disp'] != 'none' for d in dims_on)
              and all(d['sc'] == 0.42 for d in dims_on),
              f"dimScale={mid['dimScale']} dims={dims_on}")
        shot(pg, 'preview-v142-memo-mid.png')

        # 멀리 — 앵커 > 17m → 숨김
        pg.evaluate("""() => { const a = window.__app;
            const t = new a.camera.position.constructor(0, 0.6, 0);
            const dir = new a.camera.position.constructor(0.92, 0.62, 0.95).normalize();
            a.controls.target.set(t.x, t.y, t.z);
            a.camera.position.set(t.x + dir.x * 22, t.y + dir.y * 22, t.z + dir.z * 22);
            a.controls.update(); }""")
        pg.wait_for_timeout(450)
        far = memo_state(pg)
        dims_far = pg.evaluate("""() => window.__app.dimNodes.map((el) => ({ disp: el.style.display }))""")
        check('멀리 축소(앵커 ~20m > 17m) — 말풍선 2개 모두 숨김(hidden · display none)',
              far['note'] and far['note']['hidden'] is True and far['note']['display'] == 'none'
              and far['pipe'] and far['pipe']['hidden'] is True and far['cd'] > 17,
              f"cd={far['cd']} note={far['note']} pipe={far['pipe']}")
        check('멀리서도 치수 라벨은 그대로 표시(기존 가독성 유지 · 표시 중 dimNodes ' +
              f"{len(dims_far)}개)", len(dims_far) >= 2 and all(d['disp'] != 'none' for d in dims_far), str(dims_far))
        shot(pg, 'preview-v142-memo-far.png')

        # 다시 확대 — 앵커 ~2.4m → 나타난다
        pg.evaluate("""() => { const a = window.__app; const n = a.state.notes[a.state.notes.length - 1];
            const a0 = a.memoAnchorOf('note', n);
            const dir = a.camera.position.clone().sub(a.controls.target).normalize();
            a.camera.position.set(a0.x + dir.x * 2.4, Math.max(0.9, a0.y + dir.y * 2.4), a0.z + dir.z * 2.4);
            a.controls.target.set(a0.x, Math.max(0.4, a0.y - 0.15), a0.z);
            a.controls.update(); }""")
        pg.wait_for_timeout(400)
        back = memo_state(pg)
        check('다시 확대(앵커 ~2.4m) — 숨겼던 말풍선이 다시 나타난다(hidden=false)',
              back['note'] and back['note']['hidden'] is False and back['note']['display'] != 'none'
              and back['note']['scale'] >= 1.0 and back['cd'] < 4,
              f"cd={back['cd']} note={back['note']}")
        # 치수 모드 원래대로
        pg.evaluate("() => { window.__app.setDimMode('selected'); }")

        # ══════════════════════════════════════════════════════════════════
        print('\n② 멀리서 다시 확대할 때 속도 — 0.6m 상한 제거 (#48865)')
        pg.evaluate("""() => { const a = window.__app; a.setView('iso', true);
            const t = a.controls.target; const dir = a.camera.position.clone().sub(t).normalize();
            a.camera.position.copy(t).addScaledVector(dir, 30); a.controls.update(); }""")
        pg.wait_for_timeout(700)
        pg.mouse.move(760, 450)
        d0 = pg.evaluate("() => window.__app.camera.position.distanceTo(window.__app.controls.target)")
        pg.mouse.wheel(0, -100)
        pg.wait_for_timeout(260)
        d1 = pg.evaluate("() => window.__app.camera.position.distanceTo(window.__app.controls.target)")
        step30 = d0 - d1
        check('30m에서 휠 한 칸 확대 — ≈2.5m 다가간다(예전 0.6m 상한이면 0.6m)',
              step30 >= 2.0 and step30 <= 3.6 and abs(step30 / d0 - 0.0835) < 0.03,
              f'{d0:.2f} → {d1:.2f} (Δ{step30:.2f}m · {step30 / d0 * 100:.1f}%)')

        # 40m
        pg.evaluate("""() => { const a = window.__app; const t = a.controls.target; const dir = a.camera.position.clone().sub(t).normalize();
            a.camera.position.copy(t).addScaledVector(dir, 40); a.controls.update(); }""")
        pg.wait_for_timeout(600)
        e0 = pg.evaluate("() => window.__app.camera.position.distanceTo(window.__app.controls.target)")
        pg.mouse.wheel(0, -100)
        pg.wait_for_timeout(260)
        e1 = pg.evaluate("() => window.__app.camera.position.distanceTo(window.__app.controls.target)")
        step40 = e0 - e1
        check('40m에서 휠 한 칸 — ≈3.3m(최대 3.5m 상한 안) 로 시원하게 다가간다',
              step40 >= 3.0 and step40 <= 3.55, f'{e0:.2f} → {e1:.2f} (Δ{step40:.2f}m)')

        # 연속 휠 2칸 — 가속 유지
        pg.mouse.wheel(0, -100)
        pg.wait_for_timeout(200)
        pg.mouse.wheel(0, -100)
        pg.wait_for_timeout(260)
        e2 = pg.evaluate("() => window.__app.camera.position.distanceTo(window.__app.controls.target)")
        check('이어서 휠 2칸 더 — 거리 비례로 계속 크게 줄어든다(두 칸 ≈ 16% ≥ 5m)',
              (e1 - e2) >= 5.0 and abs((e1 - e2) / e1 - 0.16) < 0.05,
              f'{e1:.2f} → {e2:.2f} (Δ{e1 - e2:.2f}m · {(e1 - e2) / e1 * 100:.1f}%)')

        # 코앞에서는 정밀 — 1.2m 한 칸 ≈ 0.10m
        pg.evaluate("""() => { const a = window.__app; const t = a.controls.target; const dir = a.camera.position.clone().sub(t).normalize();
            a.camera.position.copy(t).addScaledVector(dir, 1.2); a.controls.update(); }""")
        pg.wait_for_timeout(600)
        n0 = pg.evaluate("() => window.__app.camera.position.distanceTo(window.__app.controls.target)")
        pg.mouse.wheel(0, -100)
        pg.wait_for_timeout(260)
        n1 = pg.evaluate("() => window.__app.camera.position.distanceTo(window.__app.controls.target)")
        stepn = n0 - n1
        check('코앞 1.2m에서는 한 칸 ≈0.10m(거리 비례 8.4%) — 정밀 확대 유지(0.2m 미만)',
              0.05 <= stepn <= 0.2, f'{n0:.2f} → {n1:.2f} (Δ{stepn:.3f}m)')

        # 확대 중 anchorOrbitTarget 이 멀리서 끼어들지 않는다 — 한 칸 뒤 거리 감소가 약속(2.5m)과 같다
        pg.evaluate("""() => { const a = window.__app; const t = a.controls.target; const dir = a.camera.position.clone().sub(t).normalize();
            a.camera.position.copy(t).addScaledVector(dir, 34); a.controls.update(); }""")
        pg.wait_for_timeout(600)
        f0 = pg.evaluate("() => window.__app.camera.position.distanceTo(window.__app.controls.target)")
        pg.mouse.wheel(0, -100)
        pg.wait_for_timeout(260)
        f1 = pg.evaluate("() => window.__app.camera.position.distanceTo(window.__app.controls.target)")
        check('34m에서도 한 칸 ≈2.8m(거리 비례 그대로) — 멀리서 anchorOrbitTarget 이 속도를 꺾지 않는다',
              (f0 - f1) >= 2.3 and abs((f0 - f1) / f0 - 0.0835) < 0.03,
              f'{f0:.2f} → {f1:.2f} (Δ{f0 - f1:.2f}m · {(f0 - f1) / f0 * 100:.1f}%)')

        # ══════════════════════════════════════════════════════════════════
        print('\n③ On-Demand 3D 렌더링 — 정지 상태에서 GPU·CPU 쉼 · 조작·수정에서 즉시 재개 (#48900)')
        pg.evaluate("() => { const a = window.__app; a.setView('iso', true); }")
        pg.wait_for_timeout(1500)
        s0 = pg.evaluate("() => { const a = window.__app; a.__resetCnt(); return a.__cntNow(); }")
        pg.wait_for_timeout(1200)
        s1 = pg.evaluate("() => window.__app.__cntNow()")
        check('정지 상태 1.2초 — renderer.render·updateDims·updateMemos 호출 0 · 루프 꺼짐(_loopOn=false)',
              s1['r'] == 0 and s1['m'] == 0 and s1['d'] == 0 and s1['loop'] is False,
              f'before={{loop:{s0["loop"]}}} after={s1}')

        # ① 휠
        pg.evaluate("() => window.__app.__resetCnt()")
        pg.mouse.move(760, 450)
        pg.mouse.wheel(0, -100)
        pg.wait_for_timeout(250)
        w = pg.evaluate("() => window.__app.__cntNow()")
        check('잠든 뒤 휠 — 즉시 깨어 렌더(1프레임도 누락 없이 0.25초 안 render 2회 이상)', w['r'] >= 2 and w['loop'] is True, str(w))
        pg.wait_for_timeout(1400)
        w2 = pg.evaluate("() => { const a = window.__app; a.__resetCnt(); return a.__cntNow(); }")
        pg.wait_for_timeout(700)
        w3 = pg.evaluate("() => window.__app.__cntNow()")
        check('휠 조작이 끝나면 다시 잠든다(유예 뒤 호출 0 · 루프 꺼짐)', w3['r'] == 0 and w3['loop'] is False, f'{w2} → {w3}')

        # ② 드래그 회전
        pg.evaluate("() => window.__app.__resetCnt()")
        pg.mouse.move(760, 450)
        pg.mouse.down()
        pg.mouse.move(880, 470, steps=8)
        pg.mouse.up()
        pg.wait_for_timeout(300)
        dr = pg.evaluate("() => window.__app.__cntNow()")
        check('잠든 뒤 캔버스 드래그 회전 — 즉시 렌더·오버레이 갱신', dr['r'] >= 2 and dr['d'] >= 2, str(dr))
        pg.wait_for_timeout(1500)

        # ③ 보기 버튼(camAnim)
        pg.evaluate("() => window.__app.__resetCnt()")
        pg.locator('#viewbar button[data-view="top"]').click()
        pg.wait_for_function('() => !window.__app.camAnim', timeout=6000)
        pg.wait_for_timeout(250)
        vb = pg.evaluate("() => ({ ...window.__app.__cntNow(), anim: !!window.__app.camAnim, view: window.__app.camera.position.toArray() })")
        check('보기 버튼(위에서 보기) — camAnim 진행 중 렌더 계속(≥3회) · 애니메이션이 끝날 때까지 루프가 깨어 있었다',
              vb['r'] >= 3 and vb['anim'] is False, str({k: vb[k] for k in ['r', 'm', 'd', 'loop', 'anim']}))
        pg.locator('#viewbar button[data-view="iso"]').click()
        pg.wait_for_timeout(1400)

        # ④ 선택
        pg.evaluate("() => window.__app.__resetCnt()")
        res = pg.evaluate("""() => { const a = window.__app; window.__t0 = performance.now();
            a.select('pipe', a.state.pipes[0].id);
            return { loop: !!a._loopOn, dirty: !!a._dirty }; }""")
        caught = True
        try:
            pg.wait_for_function('() => window.__lastR >= window.__t0', timeout=4000)
        except Exception:
            caught = False
        pg.wait_for_timeout(80)
        se = pg.evaluate("() => ({ ...window.__app.__cntNow(), lat: Math.round(window.__lastR - window.__t0) })")
        check('잠든 뒤 선택(강조 상자·치수 라벨 변경) — 그 자리에서 루프 켜짐(_loopOn=true) · 다음 프레임 render',
              res['loop'] is True and caught and se['r'] >= 1, f'{res} → {se}')
        pg.evaluate("() => window.__app.clearSelection()")
        pg.wait_for_timeout(1400)

        # ⑤ 명령 실행(실제 버튼 클릭 · 도면에 배관 추가 → rebuild)
        n_before = pg.evaluate("() => window.__app.state.pipes.length")
        pg.evaluate("() => window.__app.__resetCnt()")
        pg.locator('#cmdInput').click()
        pg.fill('#cmdInput', '50a 오른 1000')
        pg.locator('#cmdRun').click()
        pg.wait_for_timeout(350)
        cm = pg.evaluate("() => ({ ...window.__app.__cntNow(), n: window.__app.state.pipes.length })")
        check('잠든 뒤 명령 실행(#cmdRun 클릭 → 배관 추가·rebuild) — 즉시 렌더 · 배관 1개 늘어남',
              cm['n'] == n_before + 1 and cm['r'] >= 2, f'pipes {n_before}→{cm["n"]} {cm}')
        pg.wait_for_timeout(1400)

        # ⑥ 모드 전환(2D 에서는 3D render 0 · 3D 로 돌아오면 즉시 렌더)
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(900)
        pg.evaluate("() => window.__app.__resetCnt()")
        pg.wait_for_timeout(500)
        m2 = pg.evaluate("() => window.__app.__cntNow()")
        pg.evaluate("() => window.__app.__resetCnt()")
        pg.locator('#modeBar [data-mode="3d"]').click()
        pg.wait_for_timeout(500)
        m3 = pg.evaluate("() => window.__app.__cntNow()")
        check('2D 모드에서는 3D render 호출 0 · 3D로 돌아오면 즉시 렌더(≥2회)',
              m2['r'] == 0 and m3['r'] >= 2, f'2D={m2} · 3D={m3}')
        pg.wait_for_timeout(1300)

        # ⑦ CAD 뷰 토글
        pg.evaluate("() => window.__app.__resetCnt()")
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(450)
        cv = pg.evaluate("() => ({ ...window.__app.__cntNow(), cad: window.__app.cadView, bg: window.__app.scene.background.getHexString() })")
        check('잠든 뒤 📐 CAD 뷰 토글 — 즉시 렌더 · 배경 밝은 도면(f4f6f9)',
              cv['r'] >= 2 and cv['cad'] is True and cv['bg'] == 'f4f6f9', str({k: cv[k] for k in ['r', 'cad', 'bg']}))
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(1300)

        # ⑧ 리사이즈
        pg.evaluate("() => window.__app.__resetCnt()")
        pg.set_viewport_size({'width': 1400, 'height': 820})
        pg.wait_for_timeout(450)
        rz = pg.evaluate("() => window.__app.__cntNow()")
        check('잠든 뒤 창 크기 변경(resize) — 즉시 렌더', rz['r'] >= 1, str(rz))
        pg.set_viewport_size({'width': 1536, 'height': 900})
        pg.wait_for_timeout(1400)

        # ⑨ captureView(컷 담기·인쇄) — 잠든 상태에서도 바로 render 후 PNG
        pg.wait_for_timeout(500)
        pg.evaluate("() => window.__app.__resetCnt()")
        cap = pg.evaluate("""() => { const c = window.__app.captureView({ white: false, dims: false });
            return { url: (c.url || '').slice(0, 22), w: c.w, h: c.h, cnt: window.__app.__cntNow() }; }""")
        check('잠든 상태에서도 captureView 는 그 자리에서 render 후 PNG 반환(렌더 2회 이상)',
              cap['url'] == 'data:image/png;base64,' and cap['w'] > 0 and cap['cnt']['r'] >= 2, str(cap))

        # ⑩ 첫 로드 안정화 구간 — 새로고침 직후 1초 안에 렌더가 돈다
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        early = pg.evaluate("""() => { const a = window.__app; window.__r0 = 0;
            const orig = a.renderer.render.bind(a.renderer); a.renderer.render = function (...x) { window.__r0 += 1; return orig(...x); };
            return { stable: a._stableUntil > performance.now() }; }""")
        pg.wait_for_timeout(500)
        early2 = pg.evaluate("() => ({ r: window.__r0, on: window.__app._loopOn })")
        # 소프트웨어 렌더링(SwiftShader)은 한 프레임이 느릴 수 있어 0.4초 안 2회 이상으로 본다
        check('첫 로드 직후 안정화 구간(약 1초) — 렌더 루프 가동(render ≥2회) · _stableUntil 설정',
              early['stable'] is True and early2['r'] >= 2 and early2['on'] is True, f'{early} → {early2}')
        pg.wait_for_timeout(1800)
        e_reset = pg.evaluate("() => { window.__r0 = 0; return { on: window.__app._loopOn }; }")
        pg.wait_for_timeout(800)
        e_idle = pg.evaluate("() => ({ r: window.__r0, on: window.__app._loopOn })")
        check('안정화 구간이 지나면 저절로 잠든다(추가 호출 0)', e_idle['r'] == 0 and e_idle['on'] is False, f'{e_reset} → {e_idle}')

        # 스크린샷 확인
        shots = ['preview-v142-memo-near.png', 'preview-v142-memo-mid.png', 'preview-v142-memo-far.png']
        missing = [s for s in shots if not (os.path.exists(os.path.join(ROOT, s)) and os.path.getsize(os.path.join(ROOT, s)) > 5000)]
        check('비교 스크린샷 3장 저장 확인(가까이·중간·멀리)', not missing, str(missing) if missing else ', '.join(shots))

        check('콘솔·페이지 에러 0', not errs and not perrs, f'console={errs[:2]} page={perrs[:2]}')
        b.close()


def main():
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


if __name__ == '__main__':
    main()
