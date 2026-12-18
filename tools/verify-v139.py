#!/usr/bin/env python3
"""이지배관 v139(v1.0.50 · versionCode 52) 검증 — 📏 3D 치수 3단계 모드 (평소엔 고른 배관만).

  ⓪ 파일: js 13파일 esprima · index `?v=139` 2곳(`?v=138` 0) · js 6파일 `?v=139` · #appVer v139 ·
       version.json 1.0.50/52/v139 · APK 크기·MD5 · AAB 크기 · download.html v1.0.50 · gradle 52/1.0.50 ·
       version-log v139 · docs/android-app.md · 새 코드 표식(loadDimMode · cycleDimMode · setDimMode · dimsFocusPipeIds)
  ① 기본 진입 + 예시 도면 + 선택 없음 — 치수 라벨 0개(화면을 가리지 않음) · CAD 뷰에서도 0개
  ② 배관 1개 선택 — 그 배관의 치수 라벨만 · 장비 선택 = 0개 · 선택 해제 = 0개 ·
       명령으로 배관을 그린 직후(선택 없음)에도 0개 (구버전 '마지막 배관' 폴백 제거)
  ③ 여러 개 선택(multiMode) — 고른 배관들만 라벨
  ④ 📏 치수 버튼 순환 — 선택 배관만 → 전체 → 끔 → 선택 배관만 (토스트 · 버튼 표시 · localStorage)
  ⑤ 저장 이력 · 구버전 값(dimsAll) 이행 — 없음/'on'/'true' → selected · 'off' → off · 새 키 우선 · 새로고침 유지
  ⑥ 2D·P&ID 치수 회귀 없음 — 3D 모드(끔)와 무관하게 2D `📏 치수`(#twoDims)·치수선 그대로
  ⑦ 📐 CAD 뷰 토글 회귀 없음 — 밝은 바탕·라벨 가독성·끄면 다크 복귀 · 3D 치수 모드 유지
  ⑧ 손 그리기(그리는 중) — 방금 그린 배관의 치수 라벨 표시 · 끄면 0개
  ⑨ 📝 명령창 말풍선 — 선택 있으면 그 대상(spec.memo) · 없으면 커서(state.notes) · 모달/바로 달기/undo
  ⑩ 모바일 390×844 — 📏 치수 버튼 탭 순환 · ≡ 메뉴와 속성 시트가 겹치지 않음(#48057)
  ⑪ 축소하면 말풍선·치수 라벨도 작아짐 — 원근 배율 scale(0.42~1.1) · transform-origin(#48069)
  ⑫ 말풍선 디자인 — 3안 · 도면 지시선 태그(빨간 기준점 · 사선 지시선 · 직각 태그 박스 · #48126)
  ⑬ 스크린샷 — preview-v139-no-select.png · preview-v139-selected-only.png · preview-v139-cad-no-select.png · preview-v139-memo-callout.png
  ⑭ 콘솔·페이지 에러 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v139.py
"""
import functools
import hashlib
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8983
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.50'
CODE = 52
WEB = 'v139'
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
  const S = await import('./js/store.js?v=139');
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
    a.lastAdded = null;
    a.undoStack = [];
    a.magnetSnap = true;
    try { a.closeHandDim(); } catch (e) {}
    a.rebuild();
  };
  // v139 — 3배관 장면(여러 개 선택용): A(2m 100A) · B(1.5m 50A) · C(1m 80A)
  a.__scene3 = () => {
    a.__clear();
    const S2 = a.__store;
    const pA = S2.makePipe({ name: 'PL-A', bore: '100A', material: 'carbon',
      points: [{ x: 0, y: 0.5, z: 0 }, { x: 2, y: 0.5, z: 0 }] });
    const pB = S2.makePipe({ name: 'PL-B', bore: '50A', material: 'carbon',
      points: [{ x: 0, y: 0.5, z: 1 }, { x: 1.5, y: 0.5, z: 1 }] });
    const pC = S2.makePipe({ name: 'PL-C', bore: '80A', material: 'carbon',
      points: [{ x: 0, y: 0.5, z: 2 }, { x: 1, y: 0.5, z: 2 }] });
    a.state.pipes.push(pA, pB, pC);
    const v = S2.makeEquipment('valve', { name: 'GV-101', x: 1.0, y: 0.5, z: 0, bore: '100A', dir: [1, 0, 0] });
    a.state.equipment.push(v);
    a.lastAdded = { kind: 'pipe', id: pC.id };
    a.rebuild();
    return { A: pA.id, B: pB.id, C: pC.id, valve: v.id };
  };
  a.__dims = () => {
    const nodes = [...document.querySelectorAll('#dimLayer .dim-label')];
    return {
      mode: a.dimMode,
      stored: (() => { try { return localStorage.getItem('smilePiping3D.dimsMode'); } catch (e) { return null; } })(),
      legacy: (() => { try { return localStorage.getItem('smilePiping3D.dimsAll'); } catch (e) { return null; } })(),
      btn: (() => { const b = document.querySelector('#btnDims'); if (!b) return null;
        return { pressed: b.getAttribute('aria-pressed'), active: b.classList.contains('active'),
          data: b.dataset.dimMode || null, title: b.title, hidden: b.offsetParent === null }; })(),
      items: a.dimItems.map((it) => ({ pipeId: it.pipeId, index: it.index, text: it.text, key: it.key })),
      itemsVisible: a.dimItems.filter((it, i) => nodes[i] && nodes[i].style.display !== 'none').length,
      nodes: nodes.length,
      labels: nodes.map((n) => ({ t: n.textContent, d: n.style.display, key: n.dataset.key })),
      shown: nodes.filter((n) => n.style.display !== 'none').map((n) => n.textContent),
      toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
      selection: a.selection, multiSel: (a.multiSel || []).length, multiMode: a.multiMode,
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


def wait_drawer(pg, want_open):
    """모바일 바텀시트(#drawer) 전환(0.26s)이 끝날 때까지 기다린다 — 헤드리스에서는 전환이 늦게 끝난다."""
    pg.wait_for_function("""(want) => { const d = document.querySelector('#drawer');
          const r = d.getBoundingClientRect();
          const open = d.classList.contains('open');
          if (open !== want) return false;
          if (want) return r.top < window.innerHeight - 50 && r.bottom <= window.innerHeight + 1;
          return r.top >= window.innerHeight - 1; }""", arg=want_open, timeout=8000)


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
    check('index.html ?v=139 2곳(css·main.js) · ?v=138 없음',
          idx.count('?v=139') == 2 and '?v=138' not in idx,
          f"v139={idx.count('?v=139')} v138={idx.count('?v=138')}")
    stale = [f for f in js_files if '?v=138' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=139' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=138 없음 · ?v=139 사용(6파일)', not stale and len(used) == 6,
          f'v139 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v139 · 앱 v1.0.50)',
          'id="appVer"' in idx and '>v139<' in idx and '웹 v139 · 앱 v1.0.50' in idx)
    check('index.html — 📏 치수 버튼 초기 상태(data-dim-mode="selected" · 선택한 배관만)',
          'id="btnDims"' in idx and 'data-dim-mode="selected"' in idx and '선택한 배관만 치수 표시' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.50 / 52 / v139',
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
    check('downloads/easypipe.apk = easypipe-v1.0.50.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk'))
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.50 링크 · 1.0.49 없음', 'easypipe-v1.0.50.apk' in dl and '1.0.49' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 52 / 1.0.50',
          'versionCode = 52' in gr and 'versionName = "1.0.50"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v139(1.0.50) 항목', '| **139** | **1.0.50**' in logtxt)
    check('docs/android-app.md 최신 1.0.50 / 52', 'versionCode `52` · versionName `1.0.50`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    main = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    check('main.js — dimMode 3단계(loadDimMode · cycleDimMode · setDimMode · dimsFocusPipeIds) · 토스트 문구',
          all(k in main for k in ['loadDimMode()', 'cycleDimMode()', 'setDimMode(mode)', 'dimsFocusPipeIds()',
                                  "localStorage.setItem('smilePiping3D.dimsMode'",
                                  "'📏 전체 치수 표시'", "'📏 치수 끔'", "'📏 선택 배관만 치수 표시'"])
          and 'this.dimsAll' not in main and 'dimsFocusPipeId(' not in main.replace('dimsFocusPipeIds(', ''))
    check('main.js — 구버전 dimsAll 마이그레이션(off는 존중 · 그 밖은 selected)',
          "legacy === 'off'" in main and "return 'selected';" in main)
    check('main.js — 📝 명령창 말풍선(runNoteCommand · applyMemoToSpecs · openMemoModal) · 선택 대상 spec.memo · 없으면 state.notes',
          all(k in main for k in ['runNoteCommand(text)', 'applyMemoToSpecs(picked, text)', 'openMemoModal(picked)',
                                  'this.selectedSpecs()', 'spec.memo = body', "toast('📝 메모를 달았습니다')",
                                  '에 말풍선 달기', '말풍선|메모|주석'])
          and 'if (text && this.runNoteCommand(text)) return;' in main)
    cmdjs = open(os.path.join(ROOT, 'js/cmd.js'), encoding='utf-8').read()
    check('cmd.js 도움말에 말풍선 명령 안내', '말풍선 냉수 공급' in cmdjs and '말풍선' in cmdjs)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 52 / 1.0.50',
          "versionCode='52'" in apk_badging and "versionName='1.0.50'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — main.js ?v=139 · dimMode · index v139',
              '?v=139' in m and 'dimMode' in m and 'v139' in i2 and '?v=138' not in m)
    except Exception as exc:
        check('APK assets 확인', False, str(exc)[:80])

    check('main.js — 원근 배율 labelScaleAt(5/d · 0.42~1.1) · 말풍선 꼬리용 memo-txt span',
          'labelScaleAt(x, y, z)' in main and 'scale(${sc.toFixed(2)})' in main
          and "tx.className = 'memo-txt'" in main
          and 'this.labelScaleAt(a.x, a.y, a.z)' in main and 'this.labelScaleAt(it.x, it.y, it.z)' in main)
    check('main.js — 모바일 바텀시트: ≡ 서랍 열면 속성 시트 닫기(closePropsSheet) · 속성 열리면 서랍 닫기(#48057)',
          "if (on && this.isMobileLayout()) this.closePropsSheet();" in main
          and 'closePropsSheet()' in main
          and "if (dr && dr.classList.contains('open')) this.setDrawerOpen(false);" in main)
    css = open(os.path.join(ROOT, 'css/style.css'), encoding='utf-8').read()
    check('css/style.css — 3안 도면 지시선 태그(기준점 ::before 7px 빨간 원 · 사선 :after -45deg · 태그 rgba(15,23,42,0.92)/#f87171 · CAD 흰 태그/#dc2626 · origin 0 100%)',
          'transform-origin: 0 100%' in css and '.memo-label::before' in css and '.memo-label::after' in css
          and 'rgba(15, 23, 42, 0.92)' in css and '#f87171' in css and '#94a3b8' in css
          and 'body.cad-view .memo-label .memo-txt' in css and '#dc2626' in css and '#1e293b' in css
          and 'rotate(-45deg)' in css and 'backdrop-filter: blur(6px)' in css
          and '.memo-label.stem::before' not in css)
    for nm in ['preview-v139-no-select.png', 'preview-v139-selected-only.png', 'preview-v139-cad-no-select.png',
               'preview-v139-memo-callout.png']:
        p = os.path.join(ROOT, nm)
        check(f'스크린샷 {nm} 존재', os.path.exists(p) and os.path.getsize(p) > 15000,
              f"{os.path.getsize(p) if os.path.exists(p) else 0:,}B")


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
        pg.goto(f'{base}/index.html?v=139', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(900)
        # 저장 이력 없는 첫 실행과 같게 — 치수 관련 localStorage 모두 비우고 새로고침
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pg.wait_for_timeout(800)
        pg.evaluate(SETUP)

        # ══════════════════════════════════════════════════════════════════
        print('\n① 기본 진입 + 예시 도면 + 선택 없음 — 치수 라벨 0개')
        d0 = pg.evaluate('() => window.__app.__dims()')
        check('첫 진입(저장 이력 없음) 기본 모드 = selected · 버튼 켜짐 · 라벨 0개',
              d0['mode'] == 'selected' and d0['btn']['pressed'] == 'true' and d0['btn']['active']
              and d0['btn']['data'] == 'selected' and '선택한 배관만 치수 표시' in d0['btn']['title']
              and d0['nodes'] == 0 and d0['stored'] is None,
              f"mode={d0['mode']} btn={d0['btn']} nodes={d0['nodes']} stored={d0['stored']}")

        # 실제 UI 경로 — ☰ 파일 탭 → 🎓 예시 도면 불러오기
        pg.evaluate("() => { try { window.__app.setDrawerOpen(true); } catch (e) {} }")
        pg.wait_for_timeout(200)
        pg.locator('#tabs [data-tab="file"]').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnExample').click()
        pg.wait_for_timeout(1200)
        ex = pg.evaluate("""() => { const a = window.__app;
          return { pipes: a.state.pipes.map((p) => ({ id: p.id, n: p.points.length, bore: p.bore })),
                   eq: a.state.equipment.map((e) => ({ id: e.id, type: e.type })),
                   selection: a.selection, lastAdded: a.lastAdded, dims: a.__dims() }; }""")
        p1 = ex['pipes'][0]; p2 = ex['pipes'][1]
        check('예시 도면 불러오기 — 배관 2개(1,000 X · 500 Z) · 장비 5종 · 선택 없음(lastAdded는 있음)',
              len(ex['pipes']) == 2 and len(ex['eq']) == 5 and ex['selection'] is None
              and ex['lastAdded'] and ex['lastAdded']['kind'] == 'pipe',
              f"pipes={[(p['bore'], p['n']) for p in ex['pipes']]} eq={[e['type'] for e in ex['eq']]} lastAdded={ex['lastAdded']}")
        check('선택 없음 상태 — 3D 치수 라벨 0개(dimItems 0 · 라벨 노드 0) · 마지막 배관 폴백 없음',
              ex['dims']['mode'] == 'selected' and len(ex['dims']['items']) == 0 and ex['dims']['nodes'] == 0,
              f"items={len(ex['dims']['items'])} nodes={ex['dims']['nodes']}")
        pg.evaluate("() => { try { window.__app.setDrawerOpen(false); } catch (e) {} }")
        pg.wait_for_timeout(3600)   # 토스트가 사라진 뒤
        shot(pg, 'preview-v139-no-select.png')

        # 사용자 스크린샷과 같은 CAD 뷰에서도 선택 없음 = 라벨 0개
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(700)
        cad0 = pg.evaluate("() => ({ cad: window.__app.cadView, bg: window.__app.scene.background.getHexString(), dims: window.__app.__dims() })")
        check('📐 CAD 뷰 켜짐 + 선택 없음 — 밝은 바탕(f4f6f9) · 치수 라벨 0개 (사용자 사진 34726 상황)',
              cad0['cad'] and cad0['bg'] == 'f4f6f9' and cad0['dims']['nodes'] == 0 and cad0['dims']['mode'] == 'selected',
              f"cad={cad0['cad']} bg={cad0['bg']} nodes={cad0['dims']['nodes']} mode={cad0['dims']['mode']}")
        pg.wait_for_timeout(600)
        shot(pg, 'preview-v139-cad-no-select.png')

        # ══════════════════════════════════════════════════════════════════
        print('\n② 배관 1개 선택 — 그 배관의 치수 라벨만')
        pg.evaluate('(id) => window.__app.__selectPipe(id)', p1['id'])
        pg.wait_for_timeout(400)
        s1 = pg.evaluate('() => window.__app.__dims()')
        check('배관 1(1,000mm 150A) 선택 — 그 배관 라벨 1개만 · "1,000mm (150A)" · 다른 배관 라벨 없음',
              len(s1['items']) == 1 and s1['shown'] == ['1,000mm (150A)']
              and all(it['pipeId'] == p1['id'] for it in s1['items']),
              f"shown={s1['shown']} items={[(i['pipeId'][-4:], i['text']) for i in s1['items']]}")
        # 밝은 CAD 바탕에서 라벨 가독성(회귀 확인)
        lbl = pg.evaluate("""() => { const el = document.querySelector('#dimLayer .dim-label');
          if (!el) return null; const st = getComputedStyle(el);
          return { text: el.textContent, color: st.color, bg: st.backgroundColor }; }""")
        check('📐 CAD 뷰 + 선택 배관 라벨 — 흰 카드에 진한 글자(body.cad-view .dim-label)',
              lbl is not None and lbl['color'] == 'rgb(16, 32, 46)' and 'rgba(255, 255, 255' in lbl['bg'], str(lbl))
        pg.wait_for_timeout(300)
        shot(pg, 'preview-v139-selected-only.png')
        # CAD 뷰 끄기 복귀
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(650)
        cad1 = pg.evaluate("() => ({ cad: window.__app.cadView, bg: window.__app.scene.background.getHexString(), mode: window.__app.dimMode, shown: window.__app.__dims()['shown'] })")
        check('📐 CAD 뷰 끄기 → 다크(0d1014) 복귀 · 3D 치수 모드·선택 라벨 유지',
              (not cad1['cad']) and cad1['bg'] == '0d1014' and cad1['mode'] == 'selected'
              and cad1['shown'] == ['1,000mm (150A)'], str(cad1))

        # 다른 배관 선택 — 이번엔 그 배관 라벨만
        pg.evaluate('(id) => window.__app.__selectPipe(id)', p2['id'])
        pg.wait_for_timeout(350)
        s2 = pg.evaluate('() => window.__app.__dims()')
        check('배관 2(500mm 150A) 선택 — 라벨 1개만 · "500mm (150A)" · 배관 1 라벨 사라짐',
              len(s2['items']) == 1 and s2['shown'] == ['500mm (150A)'] and s2['items'][0]['pipeId'] == p2['id'],
              f"shown={s2['shown']} pipe={s2['items'][0]['pipeId'][-4:] if s2['items'] else None}")

        # 장비(펌프) 선택 → 배관 라벨 0개
        pump = [e for e in ex['eq'] if e['type'] == 'pump'][0]
        pg.evaluate('(id) => window.__app.__select(id)', pump['id'])
        pg.wait_for_timeout(350)
        se = pg.evaluate('() => window.__app.__dims()')
        check('장비(펌프) 선택 — 배관 치수 라벨 0개 (장비에는 치수 라벨 없음)',
              len(se['items']) == 0 and se['nodes'] == 0, f"items={len(se['items'])} nodes={se['nodes']}")

        # 선택 해제 → 0개
        pg.evaluate("() => window.__app.clearSelection()")
        pg.wait_for_timeout(300)
        sc = pg.evaluate('() => window.__app.__dims()')
        check('선택 해제 → 치수 라벨 0개', len(sc['items']) == 0 and sc['nodes'] == 0,
              f"items={len(sc['items'])} nodes={sc['nodes']}")

        # 명령으로 배관을 새로 그린 직후(선택은 비어 있음) — 구버전 '방금 그린/마지막 배관' 폴백이면 보였을 라벨이 0개
        pg.evaluate("() => { window.__app.__clear(); }")
        pg.wait_for_timeout(200)
        dr = pg.evaluate("""() => { const a = window.__app;
          a.cmdMarked = false; a.cmdCursor = { x: 0, y: 0.5, z: 0 };
          a.runCommandLine('50a 오른 1000');
          return { pipes: a.state.pipes.length, lastAdded: a.lastAdded, selection: a.selection, dims: a.__dims() }; }""")
        check('명령으로 새 배관을 그린 직후(선택 없음) — 라벨 0개 (마지막 배관 폴백 제거)',
              dr['pipes'] == 1 and dr['selection'] is None and dr['lastAdded'] and dr['lastAdded']['kind'] == 'pipe'
              and len(dr['dims']['items']) == 0 and dr['dims']['nodes'] == 0,
              f"pipes={dr['pipes']} sel={dr['selection']} items={len(dr['dims']['items'])}")
        newp = pg.evaluate("() => window.__app.state.pipes[0].id")
        pg.evaluate('(id) => window.__app.__selectPipe(id)', newp)
        pg.wait_for_timeout(300)
        dnew = pg.evaluate('() => window.__app.__dims()')
        check('방금 그린 배관을 선택하면 — 그 배관의 치수 라벨 표시("1,000mm (50A)")',
              len(dnew['items']) == 1 and dnew['shown'] == ['1,000mm (50A)'], str(dnew['shown']))

        # ══════════════════════════════════════════════════════════════════
        print('\n③ ☑️ 여러 개 선택 — 고른 배관들만 라벨')
        ids3 = pg.evaluate('() => window.__app.__scene3()')
        pg.wait_for_timeout(250)
        d3 = pg.evaluate('() => window.__app.__dims()')
        check('3배관 장면(선택 없음, lastAdded=C) — 라벨 0개', d3['nodes'] == 0 and len(d3['items']) == 0,
              f"nodes={d3['nodes']} items={len(d3['items'])}")
        pg.evaluate("(id) => { const a = window.__app; a.select('pipe', id); a.multiMode = true; }", ids3['A'])
        pg.evaluate("(id) => window.__app.toggleMulti('pipe', id)", ids3['B'])
        pg.wait_for_timeout(350)
        dm = pg.evaluate('() => window.__app.__dims()')
        check('여러 개 선택(A+B) — A(2,000mm 100A)·B(1,500mm 50A) 라벨만 · C 없음',
              dm['multiMode'] and len(dm['items']) == 2
              and sorted(dm['shown']) == sorted(['2,000mm (100A)', '1,500mm (50A)'])
              and all(it['pipeId'] in (ids3['A'], ids3['B']) for it in dm['items']),
              f"shown={dm['shown']} multi={dm['multiMode']}")
        # 고른 것에 장비(밸브)까지 더해도 배관 라벨은 그대로 A·B만
        pg.evaluate("(id) => window.__app.toggleMulti('equipment', id)", ids3['valve'])
        pg.wait_for_timeout(300)
        dm2 = pg.evaluate('() => window.__app.__dims()')
        check('여러 개 선택(A+B+밸브) — 배관 라벨은 A·B만(장비는 라벨 없음)',
              len(dm2['items']) == 2 and all(it['pipeId'] in (ids3['A'], ids3['B']) for it in dm2['items']),
              f"shown={dm2['shown']} n={len(dm2['items'])}")
        # 다시 하나 빼기 → A만
        pg.evaluate("(id) => window.__app.toggleMulti('pipe', id)", ids3['B'])
        pg.wait_for_timeout(300)
        dm3 = pg.evaluate('() => window.__app.__dims()')
        check('여러 개 선택에서 B를 빼면 — A 라벨만 남음(refreshDims 연결)',
              len(dm3['items']) == 1 and dm3['shown'] == ['2,000mm (100A)'], f"shown={dm3['shown']}")
        pg.evaluate("() => { window.__app.clearSelection(); }")
        pg.wait_for_timeout(250)

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 📏 치수 버튼 순환 — 선택 배관만 → 전체 → 끔 → 선택 배관만')
        # 다시 3배관 장면, A 선택 상태에서 버튼 클릭
        pg.evaluate("(id) => window.__app.__selectPipe(id)", ids3['A'])
        pg.wait_for_timeout(300)
        c0 = pg.evaluate('() => window.__app.__dims()')
        pg.locator('#btnDims').click()
        pg.wait_for_timeout(400)
        c1 = pg.evaluate('() => window.__app.__dims()')
        check('클릭 1 — selected → all · 토스트 "📏 전체 치수 표시" · 라벨 3개(전체) · 저장 all',
              c0['mode'] == 'selected' and c1['mode'] == 'all' and '📏 전체 치수 표시' in c1['toast']
              and len(c1['shown']) == 3 and c1['stored'] == 'all' and c1['btn']['pressed'] == 'true'
              and c1['btn']['data'] == 'all',
              f"mode={c1['mode']} toast={c1['toast'][:30]} shown={c1['shown']} stored={c1['stored']}")
        check('전체 모드 — 3배관(2,000 100A · 1,500 50A · 1,000 80A) 라벨 모두',
              sorted(c1['shown']) == sorted(['2,000mm (100A)', '1,500mm (50A)', '1,000mm (80A)']),
              str(c1['shown']))
        pg.locator('#btnDims').click()
        pg.wait_for_timeout(400)
        c2 = pg.evaluate('() => window.__app.__dims()')
        check('클릭 2 — all → off · 토스트 "📏 치수 끔" · 라벨 0개 · 버튼 꺼짐(aria-pressed false) · 저장 off',
              c2['mode'] == 'off' and '📏 치수 끔' in c2['toast'] and len(c2['items']) == 0 and c2['nodes'] == 0
              and c2['stored'] == 'off' and c2['btn']['pressed'] == 'false' and not c2['btn']['active']
              and c2['btn']['data'] == 'off',
              f"mode={c2['mode']} toast={c2['toast'][:30]} nodes={c2['nodes']} stored={c2['stored']}")
        pg.locator('#btnDims').click()
        pg.wait_for_timeout(400)
        c3 = pg.evaluate('() => window.__app.__dims()')
        check('클릭 3 — off → selected · 토스트 "📏 선택 배관만 치수 표시" · 선택한 A 라벨만 · 저장 selected',
              c3['mode'] == 'selected' and '📏 선택 배관만 치수 표시' in c3['toast']
              and c3['shown'] == ['2,000mm (100A)'] and c3['stored'] == 'selected'
              and c3['btn']['pressed'] == 'true',
              f"mode={c3['mode']} toast={c3['toast'][:30]} shown={c3['shown']} stored={c3['stored']}")
        # 전체 모드에서 선택 해제해도 전체 라벨 유지
        pg.locator('#btnDims').click()
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__app.clearSelection()")
        pg.wait_for_timeout(300)
        c4 = pg.evaluate('() => window.__app.__dims()')
        check('all 모드에서 선택을 해제해도 전체 라벨 3개 유지', c4['mode'] == 'all' and len(c4['shown']) == 3, str(c4['shown']))
        pg.locator('#btnDims').click()   # all → off
        pg.wait_for_timeout(250)
        pg.locator('#btnDims').click()   # off → selected
        pg.wait_for_timeout(250)

        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ localStorage 기억 · 구버전 dimsAll 이행')

        def reload_mode():
            pg.reload(wait_until='networkidle')
            pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
            pg.wait_for_timeout(700)
            pg.evaluate(SETUP)
            return pg.evaluate('() => window.__app.__dims()')

        # 새 키 'all' 유지
        pg.evaluate("() => localStorage.setItem('smilePiping3D.dimsMode', 'all')")
        r = reload_mode()
        check("저장 dimsMode='all' 새로고침 → all 유지 · 라벨 표시(장면 초기화 후 0개지만 모드·버튼 유지)",
              r['mode'] == 'all' and r['btn']['data'] == 'all' and r['btn']['pressed'] == 'true', f"mode={r['mode']} stored={r['stored']}")
        pg.evaluate("() => localStorage.setItem('smilePiping3D.dimsMode', 'off')")
        r = reload_mode()
        check("저장 dimsMode='off' 새로고침 → off 유지 · 버튼 꺼짐", r['mode'] == 'off' and r['btn']['pressed'] == 'false',
              f"mode={r['mode']} pressed={r['btn']['pressed']}")
        # 구버전: dimsAll 'off' 명시 → off 존중
        pg.evaluate("() => { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.setItem('smilePiping3D.dimsAll', 'off'); }")
        r = reload_mode()
        check("구버전 dimsAll='off' 명시 저장 → off 존중(새로고침 뒤 off)", r['mode'] == 'off' and r['btn']['pressed'] == 'false',
              f"mode={r['mode']} legacy={r['legacy']}")
        # 구버전: dimsAll 'on' → 새 기본 selected
        pg.evaluate("() => { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.setItem('smilePiping3D.dimsAll', 'on'); }")
        r = reload_mode()
        check("구버전 dimsAll='on' → 새 기본 selected로 시작", r['mode'] == 'selected', f"mode={r['mode']} legacy={r['legacy']}")
        # 구버전: 'true' 값 → selected
        pg.evaluate("() => { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.setItem('smilePiping3D.dimsAll', 'true'); }")
        r = reload_mode()
        check("구버전 dimsAll='true' 기본값 → 새 기본 selected로 시작", r['mode'] == 'selected', f"mode={r['mode']}")
        # 이력 없음 → selected
        pg.evaluate("() => { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); }")
        r = reload_mode()
        check('저장 이력 없음 → 새 기본 selected', r['mode'] == 'selected' and r['stored'] is None, f"mode={r['mode']}")
        # 새 키가 구버전 값보다 우선
        pg.evaluate("() => { localStorage.setItem('smilePiping3D.dimsMode', 'selected'); localStorage.setItem('smilePiping3D.dimsAll', 'off'); }")
        r = reload_mode()
        check("새 키 dimsMode='selected'가 구버전 dimsAll='off'보다 우선", r['mode'] == 'selected', f"mode={r['mode']}")
        # 기억된 selected 로 예시 도면 — 선택 없음 0개
        pg.evaluate("() => window.__app.__scene3()")
        pg.wait_for_timeout(250)
        rsel = pg.evaluate('() => window.__app.__dims()')
        check('selected 모드 새로고침 뒤 3배관 장면(선택 없음) — 라벨 0개', rsel['nodes'] == 0 and len(rsel['items']) == 0,
              f"nodes={rsel['nodes']}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑥ 2D·P&ID 치수 회귀 없음 — 3D 모드(끔)와 무관하게 2D 치수선 그대로')
        # 3D 치수를 'off'로 두고 2D로 전환
        pg.evaluate("() => window.__app.setDimMode('off')")
        pg.wait_for_timeout(250)
        pg.locator('#modeBar [data-mode="plan"]').click()
        pg.wait_for_timeout(500)
        two0 = pg.evaluate("""() => { const a = window.__app; const s = a.twoD;
          return { mode: a.mode, showDims: s.showDims, view: s.view,
                   dimLayerDisp: getComputedStyle(document.querySelector('#dimLayer')).display,
                   btnDimsVis: (() => { const b = document.querySelector('#btnDims'); const r = b.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(b).display !== 'none'; })(),
                   sheetPrims: s.sheet ? s.sheet.prims.length : 0 }; }""")
        check('3D 치수 off 상태에서 2D 평면 전환 — 3D 라벨 레이어 숨김 · 3D 치수 버튼 숨김 · 2D 치수선은 켜짐',
              two0['mode'] == 'plan' and two0['showDims'] and two0['dimLayerDisp'] == 'none'
              and not two0['btnDimsVis'] and two0['sheetPrims'] > 0, str(two0))
        dim2 = pg.evaluate("""() => { const a = window.__app; const s = a.twoD;
          s.showDims = true; s.buildSheet(); const on = s.sheet.prims.length;
          const texts = s.sheet.prims.filter((p) => p.k === 't').map((p) => String(p.s));
          const txtOn = texts.some((t) => t.replace(/,/g, '').includes('2000'));
          s.showDims = false; s.buildSheet(); const off = s.sheet.prims.length;
          // showDims 끄면 치수 글자(2,000·1,500)도 사라졌는지
          const textsOff = s.sheet.prims.filter((p) => p.k === 't').map((p) => String(p.s));
          s.showDims = true; s.buildSheet();
          return { on, off, delta: on - off, txtOn, nText: texts.length, texts: texts.slice(0, 8), textsOff }; }""")
        check('2D 평면 — 치수선 켜짐/꺼짐에 따라 도면 도형 차이(치수선 유지) · 2,000 치수 글자',
              dim2['delta'] > 0 and dim2['txtOn'] and any('2,000' in t for t in dim2['texts']), str(dim2)[:400])
        # 2D 도구 바의 📏 치수(#twoDims) 버튼도 그대로 토글
        pg.locator('#twoDims').click()
        pg.wait_for_timeout(300)
        t1 = pg.evaluate("() => ({ show: window.__app.twoD.showDims, toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' })")
        pg.locator('#twoDims').click()
        pg.wait_for_timeout(300)
        t2 = pg.evaluate("() => ({ show: window.__app.twoD.showDims, toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' })")
        check('#twoDims 버튼 — 끔("치수선 숨김") → 켬("📏 치수선 표시") 그대로 동작',
              (not t1['show']) and '치수선 숨김' in t1['toast'] and t2['show'] and '📏 치수선 표시' in t2['toast'],
              f"{t1} / {t2}")
        # P&ID도 치수선 유지
        pg.locator('#modeBar [data-mode="pid"]').click()
        pg.wait_for_timeout(450)
        pid2 = pg.evaluate("""() => { const s = window.__app.twoD;
          s.showDims = true; s.buildSheet(); const on = s.sheet.prims.length;
          s.showDims = false; s.buildSheet(); const off = s.sheet.prims.length;
          s.showDims = true; s.buildSheet(); return { on, off, delta: on - off, mode: s.mode }; }""")
        check('P&ID — 치수선 켜짐/꺼짐 도형 차이 유지', pid2['mode'] == 'pid' and pid2['delta'] > 0, str(pid2))
        # 3D로 돌아오면 3D 치수 모드(off) 그대로 · 라벨 0개
        pg.locator('#modeBar [data-mode="3d"]').click()
        pg.wait_for_timeout(450)
        back = pg.evaluate('() => window.__app.__dims()')
        check('3D 복귀 — 3D 치수 off 유지 · 라벨 0개 · 2D에서 건드린 twoD.showDims와 별개',
              back['mode'] == 'off' and back['nodes'] == 0, f"mode={back['mode']} nodes={back['nodes']}")
        # 다시 selected로 — 2D 치수선 상태는 유지(showDims true)
        pg.evaluate("() => window.__app.setDimMode('selected')")
        pg.wait_for_timeout(200)

        # ══════════════════════════════════════════════════════════════════
        print('\n⑦ 📐 CAD 뷰 토글 회귀 · 3D 치수 모드 유지')
        pg.evaluate("() => localStorage.setItem('smilePiping3D.cadView', 'off')")
        pg.evaluate("() => { const a = window.__app; if (a.cadView) a.setCadView(false); }")
        pg.wait_for_timeout(300)
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(600)
        cadA = pg.evaluate("""() => { const a = window.__app; let edges = 0;
          a.root.traverse((o) => { if (o.isLineSegments && o.userData.cadEdge) edges += 1; });
          return { cad: a.cadView, body: document.body.classList.contains('cad-view'), bg: a.scene.background.getHexString(), edges }; }""")
        check('📐 CAD 뷰 켜짐 — 밝은 바탕 f4f6f9 · body.cad-view · 외곽선 생성', cadA['cad'] and cadA['body']
              and cadA['bg'] == 'f4f6f9' and cadA['edges'] > 20, str(cadA))
        pg.locator('#btnCadView').click()
        pg.wait_for_timeout(600)
        cadB = pg.evaluate("() => ({ cad: window.__app.cadView, bg: window.__app.scene.background.getHexString(), mode: window.__app.dimMode })")
        check('📐 CAD 뷰 끄기 — 다크(0d1014) 복귀 · 치수 모드 그대로(selected)', (not cadB['cad'])
              and cadB['bg'] == '0d1014' and cadB['mode'] == 'selected', str(cadB))

        # ══════════════════════════════════════════════════════════════════
        print('\n⑧ 손 그리기(그리는 중) — 방금 그린 배관의 치수 라벨')
        pg.evaluate("() => window.__app.__scene3()")
        pg.wait_for_timeout(250)
        hand = pg.evaluate("""() => { const a = window.__app;
          a.setHandMode(true);
          a.handAnchor = { x: 0, y: 0.5, z: 3 };
          a.commitHand({ v: { x: 1, y: 0, z: 0 } }, 1000);
          a.updateDims();
          const mid = a.__dims();
          const la = a.lastAdded;
          const hd = document.querySelector('#handDim') ? !document.querySelector('#handDim').hidden : null;
          a.closeHandDim();
          a.refreshDims();
          const after = a.__dims();
          return { pipe: la && la.kind === 'pipe' ? la.id : null, hasPipe: a.state.pipes.some((p) => p.id === (la && la.id)),
                   mid: { items: mid['items'].length, shown: mid['shown'], nodes: mid['nodes'] },
                   handDimOpen: hd, after: { items: after['items'].length, shown: after['shown'] } }; }""")
        check('손 그리기로 새 배관을 그리는 중 — 그 배관의 치수 라벨이 dimItems에 잡힘(손 치수 창이 연 동안은 라벨 대신 mm 창)',
              hand['pipe'] is not None and hand['hasPipe'] and hand['mid']['items'] == 1 and hand['mid']['nodes'] == 1
              and hand['mid']['shown'] == [] and hand['handDimOpen'] is True,
              str(hand))
        check('손 치수 창을 닫으면 방금 그린 배관의 라벨 표시("1,000mm (50A)")',
              hand['after']['shown'] == ['1,000mm (50A)'], str(hand['after']))
        offh = pg.evaluate("""() => { const a = window.__app; a.setHandMode(false); a.refreshDims(); return a.__dims(); }""")
        check('손 그리기를 끄면(선택 없음) — 라벨 0개 (방금 그린 배관 폴백 없음)',
              len(offh['items']) == 0 and offh['nodes'] == 0, f"items={len(offh['items'])} nodes={offh['nodes']}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑨ 📝 명령창 말풍선 — 선택 있으면 그 대상(spec.memo) · 없으면 커서(state.notes)')
        # (a) 선택 없음 — '말풍선'만 → openNewNote() 창
        pg.evaluate("() => { window.__app.__clear(); }")
        pg.wait_for_timeout(200)
        nl0 = pg.evaluate("""() => { const a = window.__app;
          a.cmdCursor = { x: 0, y: 0.5, z: 0 };
          a.runCommandLine('말풍선');
          const m = document.querySelector('#modalRoot');
          return { modal: !m.hidden, title: document.querySelector('#modalTitle').textContent,
                   hasInput: !!document.querySelector('#noteText'), notes: (a.state.notes || []).length }; }""")
        check("선택 없음 + '말풍선' → 메모 달기 창(openNewNote 모달 · 📝 메모 달기 · 입력칸) · 아직 메모 0",
              nl0['modal'] and nl0['title'] == '📝 메모 달기' and nl0['hasInput'] and nl0['notes'] == 0, str(nl0))
        # 창에 내용을 넣고 달기 → 커서 자리에 독립 말풍선이 생긴다
        pg.fill('#noteText', '냉수 공급')
        pg.locator('#modalActions .btn.accent').click()
        pg.wait_for_timeout(300)
        nl1 = pg.evaluate("""() => { const a = window.__app; const n = (a.state.notes || [])[a.state.notes.length - 1];
          return { notes: (a.state.notes || []).length, n, toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
                   memoEl: [...document.querySelectorAll('#memoLayer .memo-label')].map((e) => e.textContent) }; }""")
        check('창에 "냉수 공급" 넣고 달기 → 커서(0, 0.5, 0) 자리에 독립 말풍선 · 토스트',
              nl1['notes'] == 1 and nl1['n'] and nl1['n']['text'] == '냉수 공급'
              and abs(nl1['n']['x']) < 1e-9 and abs(nl1['n']['y'] - 0.5) < 1e-9 and abs(nl1['n']['z']) < 1e-9
              and '📝 메모를 달았습니다' in nl1['toast'] and '냉수 공급' in nl1['memoEl']
              and all('📝' not in m for m in nl1['memoEl']),   # v139 — 이모지 없이 글자만
              f"n={nl1['n']} toast={nl1['toast'][:30]} memos={nl1['memoEl']}")
        # '메모 철거 예정' · '말풍선: 밸브 교체' · '주석 점검 필요' — 창 없이 커서 자리에 바로
        nn = pg.evaluate("""() => { const a = window.__app;
          a.cmdCursor = { x: 1.5, y: 0.8, z: 2.5 };
          a.runCommandLine('메모 철거 예정');
          const t1 = (document.querySelector('#toastHost .toast') || {}).textContent || '';
          const undoLabel = a.undoStack.length ? a.undoStack[a.undoStack.length - 1].label : null;
          a.cmdCursor = { x: 0.5, y: 0.5, z: 0 };
          a.runCommandLine('말풍선: 밸브 교체');
          a.runCommandLine('주석 점검 필요');
          return { notes: (a.state.notes || []).map((n) => ({ t: n.text, x: n.x, y: n.y, z: n.z })), toast1: t1, undoLabel,
                   modalOpen: !document.querySelector('#modalRoot').hidden,
                   memoEls: [...document.querySelectorAll('#memoLayer .memo-label')].map((e) => e.textContent) }; }""")
        check("선택 없음 + '메모 철거 예정' → 커서 자리(1.5, 0.8, 2.5)에 창 없이 바로 · undo '📝 메모 달기' · 토스트",
              nn['notes'][1]['t'] == '철거 예정' and abs(nn['notes'][1]['x'] - 1.5) < 1e-9
              and abs(nn['notes'][1]['y'] - 0.8) < 1e-9 and abs(nn['notes'][1]['z'] - 2.5) < 1e-9
              and nn['toast1'] == '📝 메모를 달았습니다' and nn['undoLabel'] == '📝 메모 달기' and not nn['modalOpen'],
              f"notes={nn['notes']} toast={nn['toast1'][:30]} undo={nn['undoLabel']} modal={nn['modalOpen']}")
        check("'말풍선: 밸브 교체' 쉼표/콜론 · '주석 점검 필요' → 내용만 각각 말풍선(총 4개)",
              [n['t'] for n in nn['notes']] == ['냉수 공급', '철거 예정', '밸브 교체', '점검 필요']
              and all(m in nn['memoEls'] for m in ['냉수 공급', '철거 예정', '밸브 교체', '점검 필요'])
              and all('📝' not in m for m in nn['memoEls']),
              str([n['t'] for n in nn['notes']]))
        # undo → 마지막 독립 말풍선이 사라진다
        un = pg.evaluate("""() => { const a = window.__app; a.undo();
          return { notes: (a.state.notes || []).map((n) => n.text), toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' }; }""")
        check('되돌리기 → 방금 단 독립 말풍선 취소(3개로 복귀 · "되돌렸습니다 · 📝 메모 달기")',
              un['notes'] == ['냉수 공급', '철거 예정', '밸브 교체'] and '📝 메모 달기' in un['toast'], str(un))

        # (b) 선택한 배관 + '말풍선 테스트' → 그 배관의 spec.memo에 저장 · 3D 화면 그 배관 위 📝 테스트
        ids3 = pg.evaluate('() => window.__app.__scene3()')
        pg.evaluate("(id) => window.__app.__selectPipe(id)", ids3['A'])
        pg.wait_for_timeout(300)
        pm = pg.evaluate("""() => { const a = window.__app;
          a.cmdCursor = { x: 4, y: 0.5, z: 4 };   // 커서는 관과 먼 자리 — 커서가 아니라 '고른 배관'에 달려야 한다
          a.__look(1.0, 2.2, 4.0, 1.0, 0.5, 0.5);
          a.runCommandLine('말풍선 테스트');
          const p = a.state.pipes.find((q) => q.id === a.selection.id);
          const lab = document.querySelector('#memoLayer .memo-label.note, #memoLayer .memo-label');
          const labs = [...document.querySelectorAll('#memoLayer .memo-label')].map((e) => ({ key: e.dataset.key, t: e.textContent, hidden: e.hidden, tr: e.style.transform }));
          const labA = labs.find((l) => l.key.startsWith('pipe:'));
          return { memo: p ? p.memo : null, notes: (a.state.notes || []).map((n) => n.text), labs,
                   toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
                   undoLabel: a.undoStack.length ? a.undoStack[a.undoStack.length - 1].label : null,
                   propMemo: (() => { const el = document.querySelector('#propBody [data-f="memo"], #props [data-f="memo"]'); return el ? el.value : null; })() }; }""")
        check("'말풍선 테스트' (배관 선택) → 커서가 아닌 그 배관 spec.memo='테스트' · state.notes 늘지 않음",
              pm['memo'] == '테스트' and pm['notes'] == []   # __scene3 이 새 장면이라 이전 독립 메모는 비워졌다
              and pm['toast'] == '📝 PL-A에 말풍선을 달았습니다' and pm['undoLabel'] == '📝 메모',
              f"memo={pm['memo']} toast={pm['toast']} undo={pm['undoLabel']} notes={len(pm['notes'])}")
        labA = [l for l in pm['labs'] if l['key'].startswith('pipe:')]
        check('3D 화면 — 고른 배관 위 📝 테스트 말풍선 라벨이 보임(hidden false · 화면 안)',
              len(labA) == 1 and labA[0]['t'] == '테스트' and labA[0]['hidden'] is False and 'translate' in labA[0]['tr'],
              str(labA))
        check('속성 창 메모 칸에도 새 말풍선 내용이 반영(renderProps)', pm['propMemo'] == '테스트', str(pm['propMemo']))
        # undo → 배관 말풍선 취소
        un2 = pg.evaluate("""(id) => { const a = window.__app; a.undo();
          const p = a.state.pipes.find((q) => q.id === id);
          return { memo: p ? (p.memo || '') : null, labs: [...document.querySelectorAll('#memoLayer .memo-label')].map((e) => e.textContent) }; }""", ids3['A'])
        check("되돌리기 → 배관 말풍선 취소(spec.memo 비고 테스트 라벨 사라짐)",
              un2['memo'] == '' and '테스트' not in un2['labs'], str(un2))

        # (c) 선택한 부속(밸브) + '말풍선'만 → "📝 <이름>에 말풍선 달기" 모달(기존 memo 미리 채움)
        pg.evaluate("(id) => window.__app.__select(id)", ids3['valve'])
        pg.wait_for_timeout(250)
        mv0 = pg.evaluate("""() => { const a = window.__app;
          const v = a.state.equipment.find((e) => e.id === a.selection.id);
          v.memo = '밸브 점검';
          a.refreshMemos();
          a.runCommandLine('말풍선');
          const m = document.querySelector('#modalRoot');
          const el = document.querySelector('#noteText');
          return { modal: !m.hidden, title: document.querySelector('#modalTitle').textContent,
                   value: el ? el.value : null, notes: (a.state.notes || []).length }; }""")
        check("부속 선택 + '말풍선' → '📝 GV-101에 말풍선 달기' 모달 · 기존 memo('밸브 점검') 미리 채움",
              mv0['modal'] and mv0['title'] == '📝 GV-101에 말풍선 달기' and mv0['value'] == '밸브 점검'
              and mv0['notes'] == 0, str(mv0))
        pg.fill('#noteText', '밸브 교체')
        pg.locator('#modalActions .btn.accent').click()
        pg.wait_for_timeout(300)
        mv1 = pg.evaluate("""() => { const a = window.__app; const v = a.state.equipment.find((e) => e.id === a.selection.id);
          const labs = [...document.querySelectorAll('#memoLayer .memo-label')].map((e) => ({ key: e.dataset.key, t: e.textContent, hidden: e.hidden }));
          return { memo: v.memo, toast: (document.querySelector('#toastHost .toast') || {}).textContent || '', labs,
                   modal: !document.querySelector('#modalRoot').hidden }; }""")
        lv = [l for l in mv1['labs'] if l['key'].startswith('equipment:')]
        check("모달에 '밸브 교체' 달기 → 밸브 spec.memo 갱신 · 📝 밸브 교체 말풍선 · 토스트 · 모달 닫힘",
              mv1['memo'] == '밸브 교체' and mv1['toast'] == '📝 GV-101에 말풍선을 달았습니다'
              and len(lv) == 1 and lv[0]['t'] == '밸브 교체' and lv[0]['hidden'] is False and not mv1['modal'],
              f"memo={mv1['memo']} toast={mv1['toast']} labs={lv} modal={mv1['modal']}")

        # (d) ☑️ 여러 개 선택 — 고른 대상 모두에 같은 말풍선
        pg.evaluate("(id) => { const a = window.__app; a.select('pipe', id); a.multiMode = true; }", ids3['A'])
        pg.evaluate("(id) => window.__app.toggleMulti('pipe', id)", ids3['B'])
        pg.wait_for_timeout(300)
        mm = pg.evaluate("""() => { const a = window.__app; a.runCommandLine('말풍선 공통 메모');
          const get = (id) => a.state.pipes.find((p) => p.id === id).memo || '';
          const sel = a.selectionList().filter((s) => s.kind === 'pipe').map((s) => s.id);
          return { memos: sel.map(get), nsel: sel.length, toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
                   notes: (a.state.notes || []).length }; }""")
        check("여러 개 선택(A+B) + '말풍선 공통 메모' → 고른 배관 모두 spec.memo='공통 메모' · 토스트 '…등 2개…'",
              mm['nsel'] == 2 and mm['memos'] == ['공통 메모', '공통 메모'] and '등 2개에 말풍선을 달았습니다' in mm['toast']
              and mm['notes'] == 0, str(mm))
        pg.evaluate("() => window.__app.clearSelection()")
        pg.wait_for_timeout(250)
        # 선택을 비운 뒤에는 다시 독립 말풍선(커서)으로
        nb = pg.evaluate("""() => { const a = window.__app; a.cmdCursor = { x: 0.3, y: 0.5, z: 0.3 };
          a.runCommandLine('말풍선 새 메모');
          return { notes: (a.state.notes || []).map((n) => n.text), memos: a.state.pipes.map((p) => p.memo || '') }; }""")
        check('선택 해제 뒤 "말풍선 새 메모" → 다시 커서 자리 독립 말풍선(배관 memo는 그대로)',
              nb['notes'][-1] == '새 메모' and nb['memos'] == ['공통 메모', '공통 메모', ''], str(nb))

        # ══════════════════════════════════════════════════════════════════
        print('\n⑩ 모바일 390×844 — 📏 치수 버튼 탭 순환 · ≡ 메뉴와 속성 시트가 겹치지 않음(#48057)')
        pg.evaluate("() => { const a = window.__app; a.clearSelection(); a.setDrawerOpen(false); a.setViewbar(true); }")
        pg.set_viewport_size({'width': 390, 'height': 844})
        pg.wait_for_timeout(500)
        mob = pg.evaluate("""() => { const b = document.querySelector('#btnDims'); const r = b.getBoundingClientRect();
          return { open: document.querySelector('#viewbar').classList.contains('open'),
                   vis: getComputedStyle(b).display !== 'none' && r.width > 10 && r.height > 10,
                   inView: r.left >= 0 && r.right <= window.innerWidth && r.top >= 0 && r.bottom <= window.innerHeight,
                   r: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)] }; }""")
        check('모바일 — 보기 바 펼침 · 📏 치수 버튼 보임 · 화면 안',
              mob['open'] and mob['vis'] and mob['inView'], str(mob))
        m0 = pg.evaluate("() => window.__app.dimMode")
        pg.locator('#btnDims').click()
        pg.wait_for_timeout(400)
        m1 = pg.evaluate("() => ({ mode: window.__app.dimMode, toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' })")
        check('모바일에서 📏 치수 버튼 탭 → 다음 모드로 순환 · 토스트', m0 == 'selected' and m1['mode'] == 'all'
              and '📏 전체 치수 표시' in m1['toast'], f"{m0} → {m1}")
        # 되돌리기(selected까지)
        pg.locator('#btnDims').click()
        pg.wait_for_timeout(200)
        pg.locator('#btnDims').click()
        pg.wait_for_timeout(200)
        pg.evaluate("() => window.__app.setViewbar(false)")
        pg.wait_for_timeout(200)

        # 경계 도우미 — 두 요소의 사각형이 겹치는지(보이는 요소만)
        OVERLAP_JS = """() => { const box = (sel) => { const e = document.querySelector(sel);
            if (!e || e.hidden) return null; const r = e.getBoundingClientRect();
            const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden') return null;
            if (r.width < 2 || r.height < 2) return null; return { l: r.left, t: r.top, r: r.right, b: r.bottom }; };
          const p = box('#props'), d = box('#drawer');
          let ov = false, area = 0;
          if (p && d) { const w = Math.min(p.r, d.r) - Math.max(p.l, d.l); const h = Math.min(p.b, d.b) - Math.max(p.t, d.t);
            area = Math.max(0, w) * Math.max(0, h); ov = area > 4; }
          const dr = document.querySelector('#drawer');
          return { props: p, drawer: d, overlap: ov, area: Math.round(area),
                   propsHidden: document.querySelector('#props').hidden,
                   drawerOpen: dr.classList.contains('open'),
                   drawerTransform: getComputedStyle(dr).transform, inner: window.innerWidth, innerH: window.innerHeight }; }"""

        # ① 배관 선택 → 속성 시트 열림(드로어는 닫힘)
        idsm = pg.evaluate('() => window.__app.__scene3()')
        pg.evaluate("(id) => window.__app.__selectPipe(id)", idsm['A'])
        pg.wait_for_timeout(450)
        s0 = pg.evaluate(OVERLAP_JS)
        check('모바일 — 배관 선택 → 속성 시트(#props) 열림 · ≡ 드로어 닫힘 · 겹침 없음',
              s0['props'] is not None and not s0['propsHidden'] and not s0['drawerOpen'] and not s0['overlap'], str(s0))
        # ② 속성 시트가 열린 채 ≡ 메뉴(#btnDrawer) 클릭 → 속성 시트가 닫히고 드로어만 깔끔히
        pg.locator('#btnDrawer').click()
        wait_drawer(pg, True)
        pg.wait_for_timeout(150)
        s1 = pg.evaluate(OVERLAP_JS)
        check('속성 창 열린 상태에서 ≡ 메뉴 클릭 → 속성 시트 자동 닫힘(hidden) · 드로어만 보임 · 겹침 0(면적 0)',
              s1['drawerOpen'] and s1['drawer'] is not None and s1['props'] is None and s1['propsHidden']
              and not s1['overlap'] and s1['area'] == 0, str(s1))
        check('드로어가 화면 아래 바텀시트로 펼쳐져 보임(transform translateY(0) · 높이 > 100px) · 선택은 유지',
              s1['drawer'] is not None and (s1['drawer']['b'] - s1['drawer']['t']) > 100
              and s1['drawer']['b'] <= s1['innerH'] + 1 and 'matrix' in s1['drawerTransform']
              and pg.evaluate('() => !!window.__app.selection'), str(s1['drawer']))
        # ③ 드로어 안 배관 목록에서 다른 배관을 고르면 → 드로어 닫히고 속성 시트 열림(겹침 없음)
        pg.locator('#tabs [data-tab="pipe"]').click()
        pg.wait_for_timeout(250)
        pg.locator('#pipeList li').nth(1).click()
        wait_drawer(pg, False)
        pg.wait_for_timeout(150)
        s2 = pg.evaluate(OVERLAP_JS)
        selid = pg.evaluate('() => window.__app.selection && window.__app.selection.id')
        check('드로어 목록에서 배관 선택 → 드로어 자동 닫힘 · 속성 시트만 열림 · 겹침 없음(고른 배관 = B)',
              selid == idsm['B'] and (not s2['drawerOpen']) and s2['props'] is not None and not s2['overlap'],
              f"sel={selid} {s2}")
        # ④ 다시 ≡ 메뉴 열고 → 3D에서 다른 배관을 고르면 드로어가 닫힌다
        pg.locator('#btnDrawer').click()
        wait_drawer(pg, True)
        pg.wait_for_timeout(150)
        s3 = pg.evaluate(OVERLAP_JS)
        pg.evaluate("(id) => window.__app.__selectPipe(id)", idsm['C'])
        wait_drawer(pg, False)
        pg.wait_for_timeout(150)
        s4 = pg.evaluate(OVERLAP_JS)
        check('≡ 메뉴 열림(속성 닫힘) → 3D에서 다른 배관 선택 → 드로어 자동 닫힘 · 속성 시트만 열림 · 겹침 없음',
              s3['drawerOpen'] and not s3['overlap'] and (not s4['drawerOpen']) and s4['props'] is not None
              and not s4['overlap'], f"before={ {k: s3[k] for k in ('drawerOpen', 'overlap')} } after={ {k: s4[k] for k in ('drawerOpen', 'overlap', 'propsHidden')} }")
        # ⑤ 드로어가 열려 있는 상태에서 속성 창이 열리는 경로(renderProps 직접) → 드로어 자동 닫힘
        pg.locator('#btnDrawer').click()
        wait_drawer(pg, True)
        pg.wait_for_timeout(150)
        s5a = pg.evaluate(OVERLAP_JS)
        pg.evaluate("() => { window.__app.renderProps(); }")
        wait_drawer(pg, False)
        pg.wait_for_timeout(150)
        s5 = pg.evaluate(OVERLAP_JS)
        check('드로어 열림 → 속성 창이 열리면(renderProps) 드로어 자동 닫힘 · 겹침 없음',
              s5a['drawerOpen'] and (not s5['drawerOpen']) and s5['props'] is not None and not s5['overlap'],
              f"{ {k: s5[k] for k in ('drawerOpen', 'propsHidden', 'overlap')} }")
        pg.evaluate("() => window.__app.clearSelection()")
        pg.wait_for_timeout(250)

        # 데스크톱(1536)에서는 좌측 도구 서랍과 우측 속성 패널이 각자 자리 — 서랍을 열어도 속성이 유지된다
        pg.set_viewport_size({'width': 1536, 'height': 900})
        pg.wait_for_timeout(400)
        pg.evaluate("(id) => window.__app.__selectPipe(id)", idsm['A'])
        pg.wait_for_timeout(400)
        pg.evaluate("() => window.__app.setDrawerOpen(true)")
        pg.wait_for_timeout(300)
        dk = pg.evaluate(OVERLAP_JS)
        check('데스크톱 1536 — 서랍을 열어도 속성 패널 유지 · 좌·우 패널 서로 안 겹침(모바일 전용 규칙)',
              (not dk['propsHidden']) and dk['props'] is not None and (not dk['overlap']), str(dk))
        pg.evaluate("() => { window.__app.setDrawerOpen(false); window.__app.clearSelection(); }")
        pg.wait_for_timeout(250)

        # ══════════════════════════════════════════════════════════════════
        print('\n⑪ 축소하면 말풍선·치수 라벨도 작아짐 — 원근 배율(#48069)')
        idsm = pg.evaluate('() => window.__app.__scene3()')
        pg.evaluate("(id) => { const a = window.__app; a.__selectPipe(id); a.runCommandLine('말풍선 스케일 확인'); }", idsm['A'])
        pg.wait_for_timeout(400)

        def read_scales(cx, cy, cz, tx, ty, tz):
            return pg.evaluate("""([cx, cy, cz, tx, ty, tz]) => { const a = window.__app;
              a.__look(cx, cy, cz, tx, ty, tz);
              a.updateMemos(); a.updateDims();
              const parse = (tr) => { const m = /scale\(([0-9.]+)\)/.exec(tr || ''); return m ? Number(m[1]) : null; };
              const ml = [...document.querySelectorAll('#memoLayer .memo-label')].filter((e) => !e.hidden)[0];
              const dl = [...document.querySelectorAll('#dimLayer .dim-label')].find((e) => e.style.display !== 'none');
              const cs = ml ? getComputedStyle(ml) : null;
              const origin = cs ? cs.transformOrigin.split(' ').map((q) => parseFloat(q)) : null;
              const dcs = dl ? getComputedStyle(dl) : null;
              const dorigin = dcs ? dcs.transformOrigin.split(' ').map((q) => parseFloat(q)) : null;
              const mt = ml ? ml.style.transform : null;
              const tm = mt ? /translate\(([-0-9.]+)px, ([-0-9.]+)px\)/.exec(mt) : null;
              const mr = ml ? ml.getBoundingClientRect() : null;
              const lr = document.querySelector('#memoLayer').getBoundingClientRect();
              const box = ml ? ml.querySelector('.memo-txt') : null;
              const br = box ? box.getBoundingClientRect() : null;
              return { mScale: ml ? parse(mt) : null, dScale: dl ? parse(dl.style.transform) : null,
                       mTr: mt, dTr: dl ? dl.style.transform : null,
                       mOrigin: origin, mSize: ml ? [ml.offsetWidth, ml.offsetHeight] : null,
                       dOrigin: dorigin, dSize: dl ? [dl.offsetWidth, dl.offsetHeight] : null,
                       mText: ml ? ml.textContent : null, dText: dl ? dl.textContent : null,
                       mAnchor: tm ? [Number(tm[1]), Number(tm[2])] : null,
                       mRect: mr ? [mr.left, mr.top, mr.right, mr.bottom] : null,
                       layer: [lr.left, lr.top],
                       mRel: mr ? [mr.left - lr.left, mr.bottom - lr.top] : null,
                       boxRect: br ? [br.left, br.top, br.right, br.bottom] : null }; }""", [cx, cy, cz, tx, ty, tz])

        near = read_scales(1.0, 0.8, 2.0, 1.0, 0.5, 0.0)      # d ≈ 2m → 1.10
        mid = read_scales(1.0, 0.5, 5.0, 1.0, 0.5, 0.0)       # d ≈ 5m → 1.00
        far = read_scales(1.0, 0.8, 16.0, 1.0, 0.5, 0.0)      # d ≈ 16m → 0.42 (하한)
        check('가까이(≈2m) — 말풍선·치수 라벨 scale 1.10(상한) · translate 기준점 유지',
              near['mScale'] == 1.1 and near['dScale'] == 1.1
              and 'translate(0px, -100%)' in near['mTr'] and 'translate(-50%, -50%)' in near['dTr'],
              f"memo={near['mScale']} dim={near['dScale']} mTr={near['mTr']}")
        check('5m 기준 거리 — scale ≈ 1.00 (치수 라벨은 관 옆 0.26m 비켜 있어 ≈0.95)',
              mid['mScale'] is not None and abs(mid['mScale'] - 1.0) <= 0.03
              and mid['dScale'] is not None and 0.88 <= mid['dScale'] <= 1.05,
              f"memo={mid['mScale']} dim={mid['dScale']}")
        check('줌아웃(≈16m) — 말풍선·치수 라벨 scale 0.42(하한)로 작아짐 · 라벨은 그대로 보임',
              far['mScale'] == 0.42 and far['dScale'] == 0.42 and far['mScale'] < near['mScale']
              and far['dScale'] < near['dScale'] and far['mText'] == '스케일 확인' and far['dText'] == '2,000mm (100A)',
              f"memo={far['mScale']} dim={far['dScale']} mText={far['mText']} dText={far['dText']}")
        check('transform-origin — 말풍선 3안은 기준점(왼쪽 아래 = 0, 높이)·치수 라벨은 가운데',
              near['mOrigin'] and near['mSize'] and abs(near['mOrigin'][0]) < 1.5
              and abs(near['mOrigin'][1] - near['mSize'][1]) < 1.5
              and near['dOrigin'] and near['dSize'] and abs(near['dOrigin'][0] - near['dSize'][0] / 2) < 1.5
              and abs(near['dOrigin'][1] - near['dSize'][1] / 2) < 1.5,
              f"memo origin={near['mOrigin']} size={near['mSize']} · dim origin={near['dOrigin']} size={near['dSize']}")
        # 기준점 꽂힘 — scale(1.1)에서도 wrapper 왼쪽 아래 모서리가 투영 좌표 그대로다
        check('빨간 기준점이 3D 좌표에 정확히 꽂힘 — wrapper 왼쪽 아래 모서리 = 레이어 기준 투영 좌표 · 태그 박스는 오른쪽 위로 비켜 있음',
              near['mAnchor'] and near['mRel'] and near['boxRect']
              and abs(near['mRel'][0] - near['mAnchor'][0]) < 1.5 and abs(near['mRel'][1] - near['mAnchor'][1]) < 1.5
              and near['boxRect'][0] > near['mRect'][0] + 5 and near['boxRect'][3] < near['mRect'][3] - 5,
              f"anchor={near.get('mAnchor')} rel={[round(q,1) for q in (near.get('mRel') or [])]} box={[round(q,1) for q in (near.get('boxRect') or [])]}")

        # ══════════════════════════════════════════════════════════════════
        print('\n⑫ 말풍선 디자인 — 3안 · 도면 지시선 태그(빨간 기준점 + 사선 지시선 + 직각 태그 박스 · #48126)')
        # 디자인 촬영은 새 페이지(새 WebGL 컨텍스트)에서 — 긴 검증 뒤 헤드리스 소프트웨어 렌더러가
        #  캔버스를 일부만 다시 그리는 현상(테스트 환경 한정)을 피한다.
        pg.close()
        #  긴 검증으로 브라우저의 소프트웨어 GL 자원이 눌려 스크린샷이 실패하므로, 디자인 촬영만 새 브라우저로 한다.
        b2 = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c2 = b2.new_context(viewport={'width': 1536, 'height': 900}, device_scale_factor=1)
        c2.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.cadView','off');localStorage.setItem('smilePiping3D.dimsMode','selected');}catch(e){}")
        pd = c2.new_page()
        pd.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pd.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pd.goto(f'{base}/index.html?v=139', wait_until='networkidle')
        pd.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        pd.wait_for_timeout(900)
        pd.evaluate(SETUP)
        idsd = pd.evaluate('() => window.__app.__scene3()')
        pd.evaluate("(id) => { const a = window.__app; a.__selectPipe(id); a.runCommandLine('말풍선 스케일 확인'); a.__look(1.0, 1.6, 3.6, 1.0, 0.5, 0.0); }", idsd['A'])
        pd.wait_for_timeout(500)
        sty = pd.evaluate("""() => { const ml = [...document.querySelectorAll('#memoLayer .memo-label')].find((e) => !e.hidden);
          if (!ml) return null; const box = ml.querySelector('.memo-txt'); const cs = getComputedStyle(box);
          const wcs = getComputedStyle(ml); const bf = getComputedStyle(ml, '::before'); const af = getComputedStyle(ml, '::after');
          return { text: ml.textContent, boxText: box ? box.textContent : null,
                   color: cs.color, bg: cs.backgroundColor, bt: cs.borderTopColor, btw: cs.borderTopWidth,
                   bb: cs.borderBottomColor, bbw: cs.borderBottomWidth,
                   fs: cs.fontSize, fw: cs.fontWeight, pad: cs.padding, rad: cs.borderRadius,
                   bfBlur: cs.backdropFilter || cs.webkitBackdropFilter,
                   origin: wcs.transformOrigin, wrapperTf: ml.style.transform,
                   ptContent: bf.content, ptW: bf.width, ptH: bf.height, ptRad: bf.borderRadius, ptBg: bf.backgroundColor,
                   ptBorder: bf.borderTopColor, ptBw: bf.borderTopWidth, ptTf: bf.transform,
                   ldContent: af.content, ldW: af.width, ldH: af.height, ldBg: af.backgroundColor, ldTf: af.transform }; }""")
        check('기본(다크) — 이모지 없이 글자만 · 태그 rgba(15,23,42,0.92) · 테두리 #94a3b8(1px) · 아래 포인트 선 #f87171(2px) · 글자 #f8fafc',
              sty and sty['text'] == '스케일 확인' and sty['boxText'] == '스케일 확인' and '📝' not in sty['text']
              and sty['color'] == 'rgb(248, 250, 252)' and sty['bg'] == 'rgba(15, 23, 42, 0.92)'
              and sty['bt'] == 'rgb(148, 163, 184)' and sty['btw'] == '1px'
              and sty['bb'] == 'rgb(248, 113, 113)' and sty['bbw'] == '2px', str(sty))
        check('직각 태그 박스 — 11.5px 굵기 600 · 패딩 4px 9px · 모서리 6px · blur(6px)',
              sty and sty['fs'] == '11.5px' and sty['fw'] == '600' and sty['pad'] == '4px 9px'
              and sty['rad'] == '6px' and 'blur(6px)' in (sty['bfBlur'] or ''), str(sty))
        check('빨간 기준점(::before) — 7px 원 · 흰 테두리(CSS 1.5px · DPR1에선 1px) · #dc2626 · 중심을 기준점에 translate(-50%, 50%)',
              sty and sty['ptContent'] not in ('none', 'normal', None) and sty['ptW'] == '7px' and sty['ptH'] == '7px'
              and sty['ptRad'] == '50%' and sty['ptBg'] == 'rgb(220, 38, 38)'
              and sty['ptBorder'] == 'rgb(255, 255, 255)' and sty['ptBw'] in ('1px', '1.5px')
              and 'matrix(1, 0, 0, 1, -4.5, 4.5)' in (sty['ptTf'] or '')
              and 'border: 1.5px solid #fff' in open(os.path.join(ROOT, 'css/style.css'), encoding='utf-8').read(), str(sty))
        check('사선 지시선(::after) — 18×1.5px · #cbd5e1 · rotate(-45deg)(matrix 0.707107/-0.707107)',
              sty and sty['ldContent'] not in ('none', 'normal', None) and sty['ldW'] == '18px' and sty['ldH'] == '1.5px'
              and sty['ldBg'] == 'rgb(203, 213, 225)'
              and '0.707107' in (sty['ldTf'] or '') and '-0.707107' in (sty['ldTf'] or ''), str(sty))
        pd.evaluate("() => { window.__app.updateMemos(); window.__app.updateDims(); }")
        pd.wait_for_timeout(350)
        pd.screenshot(path=os.path.join(ROOT, 'preview-v139-memo-dark.png'))
        # 📐 CAD 뷰 — 흰 태그 + 짙은 글자/테두리 + 빨간 포인트 선 · 지시선 #1e293b
        pd.locator('#btnCadView').click()
        pd.wait_for_timeout(650)
        pd.evaluate("() => { const a = window.__app; a.__look(1.0, 1.6, 3.6, 1.0, 0.5, 0.0); a.updateMemos(); a.updateDims(); }")
        pd.wait_for_timeout(350)
        stc = pd.evaluate("""() => { const ml = [...document.querySelectorAll('#memoLayer .memo-label')].find((e) => !e.hidden);
          if (!ml) return null; const box = ml.querySelector('.memo-txt'); const cs = getComputedStyle(box);
          const bf = getComputedStyle(ml, '::before'); const af = getComputedStyle(ml, '::after');
          return { color: cs.color, bg: cs.backgroundColor, bt: cs.borderTopColor, btw: cs.borderTopWidth,
                   bb: cs.borderBottomColor, bbw: cs.borderBottomWidth, shadow: cs.boxShadow,
                   ldBg: af.backgroundColor, ptBg: bf.backgroundColor, ptBorder: bf.borderTopColor,
                   bodyCad: document.body.classList.contains('cad-view') }; }""")
        check('📐 CAD 뷰 — 태그 rgba(255,255,255,0.95) · 테두리 #334155(1px) · 아래 포인트 선 #dc2626(2px) · 글자 #0f172a · 지시선 #1e293b',
              stc and stc['bodyCad'] and stc['color'] == 'rgb(15, 23, 42)' and stc['bg'] == 'rgba(255, 255, 255, 0.95)'
              and stc['bt'] == 'rgb(51, 65, 85)' and stc['btw'] == '1px'
              and stc['bb'] == 'rgb(220, 38, 38)' and stc['bbw'] == '2px'
              and stc['ldBg'] == 'rgb(30, 41, 59)' and stc['ptBg'] == 'rgb(220, 38, 38)' and stc['ptBorder'] == 'rgb(255, 255, 255)',
              str(stc))
        pd.wait_for_timeout(300)
        shot(pd, 'preview-v139-memo-callout.png')
        # 헤드리스 WebGL 이 가끔 캔버스를 검게 캡처하면 한 번 더 그려 다시 찍는다 — 밝은 CAD 바탕 확인
        try:
            from PIL import Image as _Im

            def _lum(pth):
                # 화면 오른쪽 가운데(도면 영역) 여러 점의 평균 — 상단 흰 띠만 보고 넘기지 않게
                im = _Im.open(pth).convert('RGB')
                ww, hh = im.size
                pts = [(0.70, 0.30), (0.70, 0.50), (0.70, 0.70), (0.55, 0.45), (0.55, 0.65)]
                return sum(sum(im.getpixel((int(ww * a), int(hh * b2)))) / 3 for a, b2 in pts) / len(pts)
        except Exception:
            _lum = None
        for _try in range(6):
            pth = os.path.join(ROOT, 'preview-v139-memo-callout.png')
            if _lum is None or (os.path.exists(pth) and _lum(pth) > 150):
                break
            pd.evaluate("() => { const a = window.__app; a.__look(1.0, 1.6, 3.6, 1.0, 0.5, 0.0); if (a.renderer && a.scene) a.renderer.render(a.scene, a.camera); a.updateMemos(); a.updateDims(); window.dispatchEvent(new Event('resize')); }")
            pd.wait_for_timeout(1200)
            shot(pd, 'preview-v139-memo-callout.png')
            pd.wait_for_timeout(500)
        calLum = _lum(os.path.join(ROOT, 'preview-v139-memo-callout.png')) if _lum else None
        check('preview-v139-memo-callout.png — 밝은 CAD 바탕(도면 영역 평균 > 150 · 검은 화면이 아님)에 지시선 태그가 떠 있음',
              calLum is None or calLum > 150, f'lum={calLum:.0f}' if calLum is not None else 'n/a')
        pd.locator('#btnCadView').click()
        pd.wait_for_timeout(600)
        pd.evaluate("() => { const a = window.__app; a.clearSelection(); }")
        pd.wait_for_timeout(250)
        c2.close()
        b2.close()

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
