#!/usr/bin/env python3
"""이지배관 v133(v1.0.44 · versionCode 46) 검증 — 6개 항목 실제 UI + 스크린샷.

① 스윙 체크밸브 모양 (사진 34648 — 플랜지형 주물 스윙 체크밸브: 둥근 보울 + 2단 볼트 커버 + 힌지 플러그)
② 자동 잇기 — 깔끔한 1~2엘보 정면 진입 우선(B_pre 183mm 우회 제거) · 짧은 오프셋 엘보 겹침 방지 ·
   커서 자기 자리 제외(5cm 미만 접속구) · 열교환기 몸통 관통 충돌 검사
③ 배관 위치 이동 시 맞닿은 배관(직선 이음 · 엘보+배관) 자동 신축 + 부속 이동 시 수직 배관 안 비뚤림
④ 방향 패드(#dirPad) bottom 기준 — 폴드/넓은 화면(820×720) ↔ 좁은 화면(390×844) 전환
⑤ 2D·P&ID 펌프-배관 연결 간격 (예시 도면: 2D 평면/정면 노즐 base→tip, P&ID 노즐 연결선)
⑥ 장비 노즐 연결 타입 '용접'(weld) — 드롭다운 선택 · 3D 직관 스텁 · equipPorts seat 아님

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v133.py
"""
import functools
import hashlib
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8941
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.44'
CODE = 46
WEB = 'v133'
results = []
shots = {}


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


# ── 공통 SETUP ───────────────────────────────────────────────────────────────
SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=133');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  a.__clear = () => {
    a.cancelLinkRoute();
    a.focusView = null;
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.lastDirV = null;
    a.cmdCursor = { x: 0, y: 0.5, z: 0 };
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0; a.cmdBore = '100A';
    a.cmdMaterial = 'carbon'; a.dirFrame = 'plan';
    a.undoStack = [];
    try { a.setLinkMode(false); } catch (e) {}
    a.setCmdConn('none', true);
    a.rebuild();
  };
  a.__rootOf = (id) => a.root.children.find((o) => o.userData && o.userData.spec && o.userData.spec.id === id);
  a.__sceneOne = (type, opt) => {
    a.__clear();
    const S = a.__store;
    const o = opt || {};
    const e = S.makeEquipment(type, { x: 0, y: 1.0, z: 0, ...(o.patch || {}) });
    if (o.color) e.color = o.color;
    a.state.equipment.push(e);
    a.rebuild();
    a.camAnim = null;
    const root = a.__rootOf(e.id);
    const box = new a.__three.Box3().setFromObject(root);
    const c = box.getCenter(new a.__three.Vector3());
    const sz = box.getSize(new a.__three.Vector3());
    const d = Math.max(sz.x, sz.y, sz.z, 0.18) * 2.15;
    a.controls.target.copy(c);
    a.camera.position.set(c.x + d * 0.58, c.y + d * 0.40, c.z + d * 0.80);
    a.camera.lookAt(c);
    a.controls.update();
    const upW = new a.__three.Vector3(0, 1, 0).applyQuaternion(a.camera.quaternion).multiplyScalar(-0.17 * d);
    a.camera.position.add(upW);
    a.controls.target.add(upW);
    a.controls.update();
    return { equip: e.id, type, base: (S.EQUIP_TYPES[type] || {}).color };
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
  a.__meshList = (id) => {
    const root = a.__rootOf(id);
    if (!root) return null;
    const out = [];
    const v = new a.__three.Vector3();
    root.updateMatrixWorld(true);
    root.traverse((o) => {
      if (!o.isMesh || !o.material || !o.material.color) return;
      o.getWorldPosition(v);
      out.push({
        hex: '#' + o.material.color.getHexString(),
        m: Math.round(Number(o.material.metalness || 0) * 1000) / 1000,
        r: Math.round(Number(o.material.roughness || 0) * 1000) / 1000,
        flange: !!o.userData.flange,
        pos: [+v.x.toFixed(3), +v.y.toFixed(3), +v.z.toFixed(3)],
      });
    });
    return out;
  };
  // 그 장비 루트의 '노즐 묶음'(nozzleGroup) 메쉬만 — 노즐 모양(플랜지/소켓/용접) 확인용
  a.__nozMeshes = (id) => {
    const root = a.__rootOf(id);
    if (!root) return null;
    const out = [];
    const v = new a.__three.Vector3();
    root.updateMatrixWorld(true);
    root.traverse((o) => {
      if (!o.isMesh || !o.material || !o.material.color) return;
      let g = o, isNoz = false;
      while (g && g !== root) { if (g.userData && g.userData.nozzleGroup) { isNoz = true; break; } g = g.parent; }
      if (!isNoz) return;
      o.getWorldPosition(v);
      out.push({
        hex: '#' + o.material.color.getHexString(), flange: !!o.userData.flange,
        pos: [+v.x.toFixed(3), +v.y.toFixed(3), +v.z.toFixed(3)],
        geo: o.geometry ? o.geometry.type : '',
      });
    });
    return out;
  };
  a.__spec = (id) => {
    const s = a.state.equipment.find((e) => e.id === id);
    return s ? { color: s.color === undefined ? null : s.color, type: s.type } : null;
  };
  a.__panel = () => {
    const body = document.getElementById('propBody');
    const chips = [...body.querySelectorAll('.color-chip')].map((b) => ({
      col: b.dataset.col, on: b.classList.contains('on'), text: b.textContent.trim(),
    }));
    const now = body.querySelector('.color-now');
    const sel = a.getSelectedSpec();
    return { open: !document.getElementById('props').hidden, selecting: sel ? (sel.type || 'pipe') : null,
      chips, now: now ? now.textContent.trim() : null };
  };
  a.__pick = (kind, id) => { a.select(kind, id); return true; };
  a.__route = () => {
    const st = a.linkRoute;
    if (!st) return { err: 'no route', toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' };
    const r = st.cands[st.index];
    return {
      points: r.points.map((p) => [+p.x.toFixed(4), +p.y.toFixed(4), +p.z.toFixed(4)]),
      elbows: (r.elbows || []).map((e) => ({ at: [+e.at.x.toFixed(4), +e.at.y.toFixed(4), +e.at.z.toFixed(4)], type: e.type,
        inDir: e.inDir.map((v) => +v.toFixed(3)), outDir: e.outDir.map((v) => +v.toFixed(3)) })),
      nElbows: (r.elbows || []).length,
      len: +r.len.toFixed(3), colCount: r.colCount || 0, legBad: r.legBad || 0,
      pre: !!r.pre, lastSeg: +(r.lastSeg || 0).toFixed(3), al: r.al == null ? null : +r.al.toFixed(3),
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
  a.__tap = (p) => {
    const scr = a.__screenOf(p);
    a.handleCanvasTap({ clientX: scr.x, clientY: scr.y });
    return scr;
  };
  return true;
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def shot(page, name):
    path = os.path.join(ROOT, name)
    try:
        page.evaluate(FRAME)
        page.wait_for_timeout(250)
        page.screenshot(path=path)
        shots[name] = path
    except Exception as exc:
        print('   (스크린샷 실패', name, str(exc)[:60], ')')


def near_hex(a, b, tol=14):
    if not isinstance(a, str) or not isinstance(b, str):
        return False
    a = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def main():
    print('\n⓪ 파일 — 버전 · 캐시 버스터 · APK/AAB')
    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html ?v=133 (css·main.js 2곳) · ?v=132 없음',
          idx.count('?v=133') == 2 and '?v=132' not in idx, f"v133={idx.count('?v=133')}")
    js_files = [f for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js')]
    stale = [f for f in js_files if '?v=132' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=132 없음 · ?v=133 사용', not stale, str(stale) if stale else f'{len(js_files)} files')
    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.44 / v133 / 46',
          vj.get('versionName') == VER and vj.get('webVersion') == WEB and vj.get('versionCode') == CODE,
          f"{vj.get('versionName')} / {vj.get('webVersion')} / {vj.get('versionCode')}")
    apk = os.path.join(ROOT, vj.get('apk', ''))
    aab = os.path.join(ROOT, vj.get('aab', ''))
    check('APK 존재·크기·MD5 일치',
          os.path.exists(apk) and os.path.getsize(apk) == vj.get('apkBytes')
          and hashlib.md5(open(apk, 'rb').read()).hexdigest() == vj.get('apkMd5'),
          f"{vj.get('apk')} {os.path.getsize(apk) if os.path.exists(apk) else 0}B")
    check('AAB 존재·크기 일치', os.path.exists(aab) and os.path.getsize(aab) == vj.get('aabBytes'),
          f"{os.path.getsize(aab) if os.path.exists(aab) else 0}B")
    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.44 링크 · 1.0.43 없음', 'easypipe-v1.0.44.apk' in dl and '1.0.43' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 46 / 1.0.44', 'versionCode = 46' in gr and 'versionName = "1.0.44"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v133(1.0.44) 항목', '1.0.44' in logtxt and '133' in logtxt)

    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        # SwiftShader 는 한 브라우저 프로세스에서 WebGL 컨텍스트를 몇 번 새로 만들다 보면 한도에 걸린다
        # (A WebGL context could not be created). 섹션마다 새 브라우저 프로세스를 열어 깨끗하게 시작한다.
        state = {'b': None, 'errs': [], 'perrs': []}
        all_errs, all_perrs = [], []

        def fresh_session(w=1100, h=820):
            if state['b'] is not None:
                all_errs.extend(state['errs'])
                all_perrs.extend(state['perrs'])
                try:
                    state['b'].close()
                except Exception:
                    pass
            b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
            c = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2)
            c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
            pg = c.new_page()
            errs, perrs = [], []
            pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
            pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
            pg.goto(f'{base}/index.html?v=133', wait_until='networkidle')
            pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
            pg.wait_for_timeout(900)
            pg.evaluate(SETUP)
            state.update({'b': b, 'errs': errs, 'perrs': perrs})
            return pg

        PART = int(os.environ.get('VERIFY_PART', '0'))

        def final_checks():
            all_errs.extend(state['errs'])
            all_perrs.extend(state['perrs'])
            ce = [e for e in all_errs if 'setPointerCapture' not in e and 'releasePointerCapture' not in e]
            pe = [e for e in all_perrs if 'setPointerCapture' not in e and 'releasePointerCapture' not in e]
            check('콘솔 에러 0', len(ce) == 0, str(ce[:3]) if ce else '없음')
            check('페이지 에러 0', len(pe) == 0, str(pe[:3]) if pe else '없음')
            try:
                state['b'].close()
            except Exception:
                pass

        if PART in (0, 1):
            page = fresh_session()

            # ══════════════════════════════════════════════════════════════════
            print('\n① 스윙 체크밸브 모양 — 기본/파랑 · 치수·접합면 · 메쉬')
            s = page.evaluate("() => window.__app.__sceneOne('check', { patch: { bore: '100A' } })")
            cid = s['equip']
            spec0 = page.evaluate("""(id) => { const a = window.__app, S = a.__store, e = a.state.equipment.find(x => x.id === id);
              const faces = S.equipConnectFaces(e); const fp = S.flangedPorts(e);
              return { w: e.w, h: e.h, d: e.d, label: S.EQUIP_TYPES.check.label, faces: faces.map(f => ({ nid: f.nid, tip: [+f.tip.x.toFixed(4), +f.tip.y.toFixed(4), +f.tip.z.toFixed(4)], axis: [+f.axis.x.toFixed(3), +f.axis.y.toFixed(3), +f.axis.z.toFixed(3)] })),
                ports: fp.map(f => [+f.tip.x.toFixed(4), +f.tip.y.toFixed(4), +f.tip.z.toFixed(4)]), center: [e.x, e.y, e.z] }; }""", cid)
            page.wait_for_timeout(200)
            shot(page, 'preview-v133-check-default.png')
            m0 = page.evaluate('(id) => window.__app.__meshList(id)', cid)
            fl0 = [m for m in m0 if m['flange']]
            check('체크밸브 기본 치수 100A — w 0.26 · h 0.26 · d 0.24 · 라벨 스윙',
                  abs(spec0['w'] - 0.26) < 1e-6 and abs(spec0['h'] - 0.26) < 1e-6 and abs(spec0['d'] - 0.24) < 1e-6 and '스윙' in spec0['label'],
                  f"{spec0['w']}/{spec0['h']}/{spec0['d']} · {spec0['label']}")
            fx = sorted(f['tip'][0] for f in spec0['faces'])
            check('접합면 ±w/2 — equipConnectFaces·flangedPorts 모두 x=±0.13',
                  len(spec0['faces']) == 2 and abs(fx[0] + 0.13) < 1e-3 and abs(fx[1] - 0.13) < 1e-3
                  and all(abs(abs(p[0]) - 0.13) < 1e-3 and abs(p[1] - 1.0) < 1e-3 for p in spec0['ports']),
                  f"faces x={fx} · ports={spec0['ports']}")
            check('플랜지 판 2장 — 바깥면이 접합면(±w/2)과 일치',
                  len(fl0) == 2 and all(abs(abs(m['pos'][0]) - (0.13 - 0.01)) < 0.004 for m in fl0),
                  f"flange={len(fl0)} pos={[m['pos'] for m in fl0]}")
            # 형상 특징 메쉬 — 보울(구)·2단 커버(원통 2장+)·볼트(육각 6개)·힌지 플러그
            geom = page.evaluate("""(id) => { const root = window.__app.__rootOf(id); const out = [];
              root.traverse((o) => { if (!o.isMesh) return; const g = o.geometry; if (!g) return;
                out.push({ type: g.type, params: g.parameters || {}, pos: [+o.position.x.toFixed(3), +o.position.y.toFixed(3), +o.position.z.toFixed(3)], h: +(g.parameters && g.parameters.height || 0).toFixed(3) }); });
              return out; }""", cid)
            sph = [g for g in geom if g['type'] == 'SphereGeometry']
            hexes = [g for g in geom if g['type'] == 'CylinderGeometry' and g['params'].get('radialSegments') == 6]
            covers = [g for g in geom if g['type'] == 'CylinderGeometry' and (g['params'].get('radialSegments') or 0) >= 30]
            check('스윙 체크밸브 형상 — 둥근 보울(구) + 2단 원형 커버 + 육각 볼트 6개 + 힌지 플러그',
                  len(sph) >= 1 and len(covers) >= 2 and len(hexes) >= 6 and len(m0) >= 14,
                  f"볼(구) {len(sph)} · 원형 커버 {len(covers)} · 육각 볼트 {len(hexes)} · 전체 메쉬 {len(m0)}")
            # 파랑 칩 → 몸통·커버·플랜지 모두 파랑(도장 재질), 작은 금속 포인트(볼트)만 남음
            page.evaluate("(id) => { const a = window.__app; a.__pick('equipment', id); a.propsGuardUntil = 0; a.propsGhostUntil = 0; }", cid)
            page.wait_for_timeout(120)
            page.locator('.color-chip[data-col="#3b82f6"]').first.click()
            page.wait_for_timeout(250)
            page.evaluate(FRAME)
            shot(page, 'preview-v133-check-blue.png')
            m1 = page.evaluate('(id) => window.__app.__meshList(id)', cid)
            fl1 = [m for m in m1 if m['flange']]
            base_left = [m for m in m1 if near_hex(m['hex'], '#b9bfc6', 14)]
            blue = [m for m in m1 if near_hex(m['hex'], '#3b82f6', 14)]
            steel_pts = [m for m in m1 if m['hex'] == '#9aa3ab']
            check('파랑 — 플랜지 2장 모두 #3b82f6 · 도장 재질(금속성 0.02)',
                  len(fl1) == 2 and all(near_hex(m['hex'], '#3b82f6') for m in fl1) and all(m['m'] <= 0.05 for m in fl1),
                  f"fl={[(m['hex'], m['m']) for m in fl1]}")
            check('파랑 — 몸통·커버까지 모두 파랑(원래 재질색 남음 0) · 볼트 강재 포인트 유지',
                  len(blue) >= 8 and not base_left and len(steel_pts) >= 6,
                  f"파랑 {len(blue)}/{len(m1)} · 남은 재질색 {len(base_left)} · 강재 볼트 {len(steel_pts)}")
            page.locator('.color-chip').first.click()   # [기본]
            page.wait_for_timeout(200)
            m2 = page.evaluate('(id) => window.__app.__meshList(id)', cid)
            check('[기본] 복귀 — 무도장 금속(플랜지 #9aa3ab)',
                  len([m for m in m2 if m['flange'] and m['hex'] == '#9aa3ab']) == 2,
                  str([m['hex'] for m in m2 if m['flange']]))

            # ══════════════════════════════════════════════════════════════════
            print('\n② 자동 잇기 — 실제 캔버스 탭(🔗 잇기) 시나리오')
            # ── ②-1 깔끔한 1엘보 정면 진입 (B_pre 183mm 우회가 아니라 1엘보 직진 꺾임)
            r1 = page.evaluate("""async () => {
              const a = window.__app; const S = a.__store;
              a.__clear();
              const hx = S.makeEquipment('hx', { x: 0, y: 0, z: 0 });
              a.state.equipment.push(hx); a.rebuild();
              const nTop = S.equipNozzles(hx).find(n => n.dir === 'up');
              const A = { x: nTop.tip.x - 0.6, y: nTop.tip.y + 0.35, z: nTop.tip.z };
              a.setCmdBore('100A');
              a.setCmdCursor({ ...A }, true);
              a.__look(A.x + 1.4, A.y + 1.6, 3.0, A.x + 0.4, A.y - 0.15, A.z);
              a.setLinkMode(true);
              return { hxId: hx.id, tip: nTop.tip, A };
            }""")
            page.wait_for_timeout(250)
            page.evaluate('(p) => window.__app.__tap(p)', r1['tip'])
            page.wait_for_timeout(300)
            rt1 = page.evaluate('() => window.__app.__route()')
            shot(page, 'preview-v133-link-clean.png')
            check('깔끔한 1엘보 정면 진입 — 미리보기 뜸(자기 자리 아님)',
                  'err' not in rt1 and rt1.get('barShown'), rt1.get('err', rt1.get('info', '')))
            if 'err' not in rt1:
                check('1순위 후보 — 1엘보 · legBad 0 · 충돌 0 · B_pre 우회 아님 · 정면(al=1)',
                      rt1['nElbows'] == 1 and rt1['legBad'] == 0 and rt1['colCount'] == 0 and not rt1['pre']
                      and rt1['al'] is not None and rt1['al'] > 0.99 and rt1['lastSeg'] >= 0.12,
                      f"elbows={rt1['nElbows']} legBad={rt1['legBad']} col={rt1['colCount']} pre={rt1['pre']} lastSeg={rt1['lastSeg']} pts={rt1['points']}")
                k1 = page.evaluate('() => window.__app.__commit()')
                page.wait_for_timeout(300)
                shot(page, 'preview-v133-link-clean-committed.png')
                check('확정 — 엘보 1개 · 배관이 엘보 접합면에 0mm',
                      k1.get('nElbows') == 1 and k1.get('nPipes', 0) >= 2 and abs(k1['elbows'][0]['x'] - rt1['points'][1][0]) < 0.002,
                      f"pipes={k1.get('nPipes')} elbows={k1.get('nElbows')} toast={k1.get('toast', '')[:60]}")
                if k1.get('elbows'):
                    eb = k1['elbows'][0]
                    dotv = sum(a0 * b0 for a0, b0 in zip(eb['inDir'], eb['outDir']))
                    check('엘보 방향 일관 — inDir·outDir 수직(90°)', abs(dotv) < 0.01, f"dot={dotv:.4f}")

            # ── ②-2 가까운 접속구 (커서 자기 자리는 후보에서 제외 · 5cm 미만도 연결)
            r2 = page.evaluate("""async () => {
              const a = window.__app; const S = a.__store;
              a.__clear();
              // 커서(A)가 엘보 출구 면 위 — 바로 3cm 위에 다른 배관 끝(B)이 있음
              const el = S.makeEquipment('elbow', { name: 'EL-101', x: 0.6, y: 0.6, z: 0, bore: '100A',
                inDir: [-1, 0, 0], outDir: [0, 1, 0], rot: a.rotForDir({ x: 0, y: 1, z: 0 }, 0) });
              const faces = S.equipConnectFaces(el);
              const top = faces.find(f => Math.abs(f.axis.y) > 0.9);
              const A = { ...top.tip };
              const B = { x: A.x, y: A.y + 0.03, z: A.z };     // 3cm 위 — 서로 다른 접속구(다른 배관 끝)
              const p2 = S.makePipe({ name: 'PL-NEAR', bore: '100A', material: 'carbon', points: [{ ...B }, { x: B.x, y: B.y + 0.7, z: B.z }] });
              a.state.equipment.push(el); a.state.pipes.push(p2); a.rebuild();
              a.setCmdBore('100A');
              a.setCmdCursor({ ...A }, true);
              a.__look(A.x + 1.2, A.y + 0.9, 2.4, A.x, A.y + 0.3, A.z);
              a.setLinkMode(true);
              return { A, B, elbowFaces: faces.map(f => f.tip), pipeId: p2.id };
            }""")
            page.wait_for_timeout(200)
            page.evaluate('(p) => window.__app.__tap(p)', r2['B'])
            page.wait_for_timeout(300)
            rt2 = page.evaluate('() => window.__app.__route()')
            shot(page, 'preview-v133-link-near.png')
            check('가까운 접속구 — 커서 자기 자리(엘보 면) 대신 3cm 위 배관 끝이 잡힘',
                  'err' not in rt2 and abs(rt2['target']['p'][1] - r2['B']['y']) < 0.002
                  and '이미 그 자리에' not in rt2.get('toast', ''),
                  f"target={rt2.get('target')} toast={rt2.get('toast', '')[:50]}")
            if 'err' not in rt2 and 'points' in rt2:
                span2 = ((rt2['points'][-1][1] - rt2['points'][0][1]) ** 2 + (rt2['points'][-1][0] - rt2['points'][0][0]) ** 2) ** 0.5
                check('5cm 미만 — 두 접속구 직관 연결 후보(거리 < 0.05 · 1순위 정면)',
                      span2 < 0.05 and rt2['nElbows'] == 0 and rt2['colCount'] == 0,
                      f"span={span2:.3f} elbows={rt2['nElbows']} pts={rt2['points']}")
                k2 = page.evaluate('() => window.__app.__commit()')
                page.wait_for_timeout(200)
                check('5cm 미만 확정 — 짧은 직관 1개 생성',
                      k2.get('nPipes') == 1 and k2.get('nElbows') == 0, f"pipes={k2.get('nPipes')} el={k2.get('nElbows')} {k2.get('toast','')[:60]}")

            # ── ②-3 짧은 오프셋 구간 — 엘보 겹침(legBad) 없는 길 우선
            r3 = page.evaluate("""() => {
              const a = window.__app; const S = a.__store;
              a.__clear();
              const A = { x: 0, y: 1.0, z: 0 }, B = { x: 0.05, y: 1.06, z: 0 };
              a.state.pipes.push(S.makePipe({ name: 'PL-A', bore: '100A', material: 'carbon', points: [{ x: -0.7, y: 1.0, z: 0 }, { ...A }] }));
              a.state.pipes.push(S.makePipe({ name: 'PL-B', bore: '100A', material: 'carbon', points: [{ ...B }, { x: 0.9, y: 1.06, z: 0 }] }));
              a.rebuild();
              a.setCmdBore('100A'); a.setCmdCursor({ ...A }, true);
              a.__look(0.3, 2.2, 3.0, 0.05, 1.0, 0);
              a.setLinkMode(true);
              const cs = a.linkRoutes(A, B, { fromDir: { x: 1, y: 0, z: 0 }, toDir: { x: 1, y: 0, z: 0 }, bore: '100A' });
              return { A, B, top: { legBad: cs[0].legBad, el: cs[0].elbows.length, col: cs[0].colCount, pts: cs[0].points.map(p => [+p.x.toFixed(3), +p.y.toFixed(3), +p.z.toFixed(3)]) } };
            }""")
            page.wait_for_timeout(200)
            page.evaluate('(p) => window.__app.__tap(p)', r3['B'])
            page.wait_for_timeout(300)
            rt3 = page.evaluate('() => window.__app.__route()')
            shot(page, 'preview-v133-link-short-offset.png')
            check('짧은 오프셋(3·6cm) — 1순위가 엘보 겹침 없는 우회(legBad 0)',
                  ('err' not in rt3) and rt3['legBad'] == 0 and rt3['colCount'] == 0,
                  f"legBad={rt3.get('legBad')} el={rt3.get('nElbows')} pts={rt3.get('points')}")
            if 'err' not in rt3:
                k3 = page.evaluate('() => window.__app.__commit()')
                page.wait_for_timeout(250)
                # 확정된 엘보들 서로 겹치지 않는지 — 구간 길이 ≥ 양끝 엘보 face 합
                ov = page.evaluate("""() => { const a = window.__app, S = a.__store;
                  const els = a.state.equipment.filter(e => e.type === 'elbow' || e.type === 'elbow45');
                  const segs = []; a.state.pipes.forEach(p => { for (let i = 1; i < p.points.length; i++) segs.push([p.points[i-1], p.points[i]]); });
                  let bad = 0;
                  for (let i = 0; i < els.length; i++) for (let j = i + 1; j < els.length; j++) {
                    const d = Math.hypot(els[i].x - els[j].x, els[i].y - els[j].y, els[i].z - els[j].z);
                    const need = S.elbowDims(els[i].type, els[i].bore).face + S.elbowDims(els[j].type, els[j].bore).face;
                    // 한 직관 구간의 양 끝 엘보쌍만: 두 엘보를 잇는 배관이 있는지
                    const linked = a.state.pipes.some(p => { const q = p.points; return (Math.hypot(q[0].x-els[i].x,q[0].y-els[i].y,q[0].z-els[i].z)<0.31 && Math.hypot(q[q.length-1].x-els[j].x, q[q.length-1].y-els[j].y, q[q.length-1].z-els[j].z)<0.31) || (Math.hypot(q[0].x-els[j].x,q[0].y-els[j].y,q[0].z-els[j].z)<0.31 && Math.hypot(q[q.length-1].x-els[i].x, q[q.length-1].y-els[i].y, q[q.length-1].z-els[i].z)<0.31); });
                    if (linked && d < need - 0.001) bad += 1;
                  }
                  return { n: els.length, bad }; }""")
                check('짧은 오프셋 확정 — 엘보끼리 겹쳐 박힌 쌍 0', ov['bad'] == 0, str(ov))
                shot(page, 'preview-v133-link-short-offset-committed.png')

            # ── ②-4 열교환기 몸통 관통 — 충돌로 잡고 몸통 밖으로 도는 길 우선
            r4 = page.evaluate("""async () => {
              const a = window.__app; const S = a.__store;
              a.__clear();
              const hx = S.makeEquipment('hx', { x: 0, y: 0, z: 0 });
              a.state.equipment.push(hx);
              const nTop = S.equipNozzles(hx).find(n => n.dir === 'up');
              const B = { x: 0.9, y: 0.55, z: 1.2 };
              // B에서 +Z로 뻗는 150A 배관 — B로 들어가려면 -Z 방향(배관 속으로)으로 진입
              a.state.pipes.push(S.makePipe({ name: 'PL-TARGET', bore: '150A', material: 'carbon', points: [{ ...B }, { x: B.x, y: B.y, z: B.z + 0.9 }] }));
              a.rebuild();
              const obs = a.linkObstacles('100A');
              const through = { points: [nTop.tip, { x: 0.9, y: 1.55, z: 0 }, { x: 0.9, y: 0.55, z: 0 }, { x: 0.9, y: 0.55, z: 0.8 }] };
              const colHit = a.routeCollision([], '100A', nTop.tip, B, obs, { points: through.points });
              a.setCmdBore('100A'); a.setCmdCursor({ ...nTop.tip }, true);
              a.__look(1.6, 2.3, 3.4, 0.3, 0.9, 0.3);
              a.setLinkMode(true);
              const cs = a.linkRoutes(nTop.tip, B, { fromDir: { x: 0, y: 1, z: 0 }, toDir: { x: 0, y: 0, z: -1 }, bore: '100A' });
              return { B, tip: nTop.tip, colHit: colHit.count, top: { col: cs[0].colCount, legBad: cs[0].legBad, el: cs[0].elbows.length, pts: cs[0].points.map(p => [+p.x.toFixed(3), +p.y.toFixed(3), +p.z.toFixed(3)]) } };
            }""")
            page.wait_for_timeout(200)
            page.evaluate('(p) => window.__app.__tap(p)', r4['B'])
            page.wait_for_timeout(350)
            rt4 = page.evaluate('() => window.__app.__route()')
            shot(page, 'preview-v133-link-hx-avoid.png')
            check('열교환기 몸통을 뚫는 경로 — routeCollision 이 충돌로 잡음(면제 아님)',
                  r4['colHit'] >= 1, f"통과 경로 충돌 수 = {r4['colHit']}")
            B4 = [r4['B']['x'], r4['B']['y'], r4['B']['z']]
            check('1순위 후보 — 열교환기 몸통을 피해 밖으로 도는 충돌 0 경로',
                  'err' not in rt4 and rt4['colCount'] == 0 and rt4['legBad'] == 0
                  and all(abs(x - y) < 1e-4 for x, y in zip(rt4['target']['p'], B4)),
                  f"col={rt4.get('colCount')} legBad={rt4.get('legBad')} el={rt4.get('nElbows')} pts={rt4.get('points')}")
            if 'err' not in rt4:
                k4 = page.evaluate('() => window.__app.__commit()')
                page.wait_for_timeout(250)
                shot(page, 'preview-v133-link-hx-avoid-committed.png')
                check('열교환기 회피 확정 — 충돌 없음 토스트', k4.get('nPipes', 0) >= 1 and '겹칩니다' not in k4.get('toast', ''),
                      k4.get('toast', '')[:80])


        if PART in (0, 2):
            page = fresh_session()
            print('\n③ 배관 이동 시 자동 신축 (+ 부속 이동 시 수직 배관 안 비뚤림)')
            st3 = page.evaluate("""async () => {
              const a = window.__app; const S = a.__store;
              a.__clear();
              // 수직 배관 P (y 0.4~1.4) — 그 위에 엘보(입구 -Y? 아래에서 올라와 +X로 꺾임) + 수평 배관 R
              // 엘보: legA=입구(아래쪽 다리, inDir = -Y 방향 = 아래로 뻗은 다리), legB = +X (outDir)
              const P = S.makePipe({ name: 'PL-V', bore: '100A', material: 'carbon', points: [{ x: 0, y: 0.4, z: 0 }, { x: 0, y: 1.4, z: 0 }] });
              a.state.pipes.push(P);
              a.rebuild();
              // 엘보를 P 꼭대기(1.4)에 legA 접합면이 앉도록 — elbow face = 0.1524
              const f = S.elbowDims('elbow', '100A').face;
              const el = S.makeEquipment('elbow', { name: 'EL-201', x: 0, y: 1.4 + f, z: 0, bore: '100A',
                inDir: [0, -1, 0], outDir: [1, 0, 0], rot: a.rotForDir({ x: 1, y: 0, z: 0 }, 0) });
              a.state.equipment.push(el);
              a.rebuild();
              const faces = S.equipConnectFaces(el);
              const legB = faces.find(x => x.nid === 'legB');
              // 수평 배관 R — 엘보 출구 면에서 +X로 1.6m
              const R = S.makePipe({ name: 'PL-H', bore: '100A', material: 'carbon', points: [{ ...legB.tip }, { x: legB.tip.x + 1.6, y: legB.tip.y, z: legB.tip.z }] });
              a.state.pipes.push(R);
              a.rebuild();
              a.select('pipe', P.id);
              a.autoHideAlign3D = () => {}; a.hideAlign3D = () => {};
              const lenOf = (spec) => { let L = 0; const q = spec.points; for (let i = 1; i < q.length; i++) L += Math.hypot(q[i].x - q[i-1].x, q[i].y - q[i-1].y, q[i].z - q[i-1].z); return L; };
              const before = { P: lenOf(P), R: lenOf(R), P0: [...P.points.map(q => ({ ...q }))], R0: [...R.points.map(q => ({ ...q }))], el: { x: el.x, y: el.y, z: el.z } };
              a.moveSelectedStep('x', 1, 0.2);     // 수직 배관 P를 +X(수평 배관 R의 축) 로 0.2m
              const after = { P: lenOf(P), R: lenOf(R), Ppts: P.points.map(q => [+q.x.toFixed(4), +q.y.toFixed(4), +q.z.toFixed(4)]), Rpts: R.points.map(q => [+q.x.toFixed(4), +q.y.toFixed(4), +q.z.toFixed(4)]), el: { x: +el.x.toFixed(4), y: +el.y.toFixed(4), z: +el.z.toFixed(4) }, toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' };
              const faces2 = S.equipConnectFaces(el);
              const legA2 = faces2.find(x => x.nid === 'legA'), legB2 = faces2.find(x => x.nid === 'legB');
              const joint = Math.min(Math.hypot(legB2.tip.x - R.points[0].x, legB2.tip.y - R.points[0].y, legB2.tip.z - R.points[0].z),
                                     Math.hypot(legA2.tip.x - P.points[1].x, legA2.tip.y - P.points[1].y, legA2.tip.z - P.points[1].z));
              // 화면을 이 상태(수직 배관 +X 0.2m 이동 · 수평 배관 0.2m 짧아짐)에 맞춰 둔다
              a.clearSelection(); a.setDrawerOpen(false);
              a.__look(1.6, 2.3, 3.4, 0.5, 1.0, 0);
              a.refreshHighlight(); a.updateStats();
              return { ids: { P: P.id, R: R.id, el: el.id }, before, after, joint };
            }""")
            page.wait_for_timeout(200)
            shot(page, 'preview-v133-stretch-pipe.png')
            st3b_c = page.evaluate("""(ids) => {
              const a = window.__app; const S = a.__store;
              const P = a.state.pipes.find(p => p.id === ids.P), R = a.state.pipes.find(p => p.id === ids.R), el = a.state.equipment.find(e => e.id === ids.el);
              const lenOf = (spec) => { let L = 0; const q = spec.points; for (let i = 1; i < q.length; i++) L += Math.hypot(q[i].x - q[i-1].x, q[i].y - q[i-1].y, q[i].z - q[i-1].z); return L; };
              a.select('pipe', P.id); a.hideAlign3D = () => {}; a.hideAlignGuides = () => {}; a.showAlign3D = () => {}; a.alignDragSnap = () => null;
              a.moveSelectedStep('x', -1, 0.35);
              const after2 = { R: lenOf(R), elx: +el.x.toFixed(4) };
              a.moveSelectedStep('x', 1, 3.0);
              return { after2, after3: { R: lenOf(R), toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' } };
            }""", st3['ids'])
            st3.update(st3b_c)
            page.wait_for_timeout(150)
            check('배관 P(+X 0.2m) 이동 — 앞 엘보·수평 배관이 따라와 R 길이 0.2m 줄고 P 길이 그대로',
                  abs((st3["before"]["R"] - st3["after"]["R"]) - 0.2) < 0.002 and abs(st3["after"]["P"] - st3["before"]["P"]) < 0.002,
                  f"R {st3['before']['R']:.3f}→{st3['after']['R']:.3f} · P {st3['before']['P']:.3f}→{st3['after']['P']:.3f}")
            check('배관 P·엘보·수평 배관 0mm 접합 유지 (엘보도 +X 0.2m 따라옴)',
                  st3['joint'] < 0.002 and abs(st3['after']['el']['x'] - st3['before']['el']['x'] - 0.2) < 0.002,
                  f"joint={st3['joint']:.4f} el.x {st3['before']['el']['x']}→{st3['after']['el']['x']}")
            check('수평 배관이 사선으로 비뚤어지지 않음 (y 일정)',
                  all(abs(p[1] - st3['before']['R0'][0]['y']) < 1e-6 for p in st3['after']['Rpts']),
                  str(st3['after']['Rpts']))
            check('반대 방향(-X 0.35m) — 수평 배관 다시 길어짐(+0.35) · 엘보 따라옴',
                  abs((st3['after2']['R'] - st3['after']['R']) - 0.35) < 0.002 and abs(st3['after2']['elx'] - (st3['after']['el']['x'] - 0.35)) < 0.002,
                  f"R {st3['after']['R']:.3f}→{st3['after2']['R']:.3f}")
            check('최소 50mm 하한 — 더 못 줄고 멈춤(토스트 50mm)',
                  st3['after3']['R'] >= 0.0499 and '50mm' in st3['after3']['toast'],
                  f"R={st3['after3']['R']:.4f} · {st3['after3']['toast'][:60]}")

            # ③-b 부속(엘보)을 수평 축으로 이동 — 수직 배관 끝이 옆으로 끌려 사선이 되지 않는다
            st3b = page.evaluate("""async () => {
              const a = window.__app; const S = a.__store;
              a.__clear();
              const f = S.elbowDims('elbow', '100A').face;
              const el = S.makeEquipment('elbow', { name: 'EL-301', x: 0, y: 1.0, z: 0, bore: '100A',
                inDir: [0, -1, 0], outDir: [1, 0, 0], rot: a.rotForDir({ x: 1, y: 0, z: 0 }, 0) });
              a.state.equipment.push(el); a.rebuild();
              const faces = S.equipConnectFaces(el);
              const legA = faces.find(x => x.nid === 'legA'), legB = faces.find(x => x.nid === 'legB');
              const V = S.makePipe({ name: 'PL-V', bore: '100A', material: 'carbon', points: [{ x: legA.tip.x, y: legA.tip.y - 0.8, z: legA.tip.z }, { ...legA.tip }] });
              const H = S.makePipe({ name: 'PL-H', bore: '100A', material: 'carbon', points: [{ ...legB.tip }, { x: legB.tip.x + 1.2, y: legB.tip.y, z: legB.tip.z }] });
              a.state.pipes.push(V, H); a.rebuild();
              a.select('equipment', el.id);
              a.hideAlign3D = () => {};
              const V0 = V.points.map(q => ({ ...q })), H0 = H.points.map(q => ({ ...q }));
              a.moveSelectedStep('x', 1, 0.15);
              return { V0, V: V.points.map(q => [+q.x.toFixed(4), +q.y.toFixed(4), +q.z.toFixed(4)]),
                       H0: H0.map(q => [+q.x.toFixed(4), +q.y.toFixed(4)]), H: H.points.map(q => [+q.x.toFixed(4), +q.y.toFixed(4), +q.z.toFixed(4)]),
                       el: { x: +el.x.toFixed(4), y: +el.y.toFixed(4) }, toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' };
            }""")
            page.wait_for_timeout(150)
            vv = st3b['V']
            dv = [abs(vv[i][0] - vv[i - 1][0]) for i in range(1, len(vv))]
            dhz = [abs(vv[i][2] - vv[i - 1][2]) for i in range(1, len(vv))]
            check('부속(엘보) +X 이동 — 수직 배관은 그대로(사선 0: 끝점 x 변화 0)',
                  all(d < 1e-6 for d in dv) and all(d < 1e-6 for d in dhz)
                  and abs(vv[0][0] - st3b['V0'][0]['x']) < 1e-6 and abs(vv[-1][0] - st3b['V0'][-1]['x']) < 1e-6,
                  f"V {st3b['V0']} → {vv}")
            check('부속(엘보) +X 이동 — 수평 배관은 나란해서 따라와 0.15m 짧아짐',
                  abs((st3b['H'][0][0] - st3b['H0'][0][0]) - 0.15) < 0.002 or abs((st3b['H'][1][0] - st3b['H0'][1][0]) - 0.15) < 0.002,
                  f"H {st3b['H0']} → {st3b['H']} · el.x={st3b['el']['x']}")

            # ③-c 드래그 이동으로도 배관 자동 신축
            st3c = page.evaluate("""async () => {
              const a = window.__app; const S = a.__store;
              a.__clear();
              const f = S.elbowDims('elbow', '100A').face;
              const P = S.makePipe({ name: 'PL-V', bore: '100A', material: 'carbon', points: [{ x: 0, y: 0.4, z: 0 }, { x: 0, y: 1.4, z: 0 }] });
              a.state.pipes.push(P); a.rebuild();
              const el = S.makeEquipment('elbow', { name: 'EL-401', x: 0, y: 1.4 + f, z: 0, bore: '100A',
                inDir: [0, -1, 0], outDir: [1, 0, 0], rot: a.rotForDir({ x: 1, y: 0, z: 0 }, 0) });
              a.state.equipment.push(el); a.rebuild();
              const legB = S.equipConnectFaces(el).find(x => x.nid === 'legB');
              const R = S.makePipe({ name: 'PL-H', bore: '100A', material: 'carbon', points: [{ ...legB.tip }, { x: legB.tip.x + 1.6, y: legB.tip.y, z: legB.tip.z }] });
              a.state.pipes.push(R); a.rebuild();
              a.select('pipe', P.id);
              a.hideAlign3D = () => {};
              async function frame() { await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 30)))); }
              const lenOf = (spec) => { let L = 0; const q = spec.points; for (let i = 1; i < q.length; i++) L += Math.hypot(q[i].x - q[i-1].x, q[i].y - q[i-1].y, q[i].z - q[i-1].z); return L; };
              // 가짜 포인터 이벤트 — 바닥(y=0) 지점을 그대로 grab
              const mk = (clientX, clientY) => ({ clientX, clientY, pointerId: 1, button: 0, preventDefault() {}, stopPropagation() {} });
              a.groundPointAt = () => ({ x: 0.25, y: 0, z: 0.0 });    // grab
              const okStart = a.moveDragStart(mk(500, 400));
              a.groundPointAt = () => ({ x: 0.45, y: 0, z: 0.0 });    // +X 0.2m
              a.moveDragMove(mk(540, 400));
              await frame();
              const mid = { R: lenOf(R), used: a.moveDragState && a.moveDragState.pipeFlex && a.moveDragState.pipeFlex.used ? a.moveDragState.pipeFlex.used.used : null };
              a.moveDragEnd();
              await frame();
              return { okStart, mid, R: lenOf(R), Rpts: R.points.map(q => [+q.x.toFixed(4), +q.y.toFixed(4), +q.z.toFixed(4)]), Ppts: P.points.map(q => [+q.x.toFixed(4), +q.y.toFixed(4), +q.z.toFixed(4)]),
                       toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' };
            }""")
            page.wait_for_timeout(150)
            check('드래그(+X 0.2m) — 수평 배관 R 이 따라와 0.2m 줄고 0mm 유지',
                  abs((1.6 - 0.2) - st3c['R']) < 0.01 and abs(st3c['Ppts'][0][0] - 0.2) < 0.01,
                  f"R={st3c['R']:.3f} P={st3c['Ppts']} toast={st3c.get('toast','')[:60]}")

            # ══════════════════════════════════════════════════════════════════
            print('\n④ 방향 패드(#dirPad) — bottom 기준 · 화면 크기 전환')
            padr = page.evaluate("""() => {
              const a = window.__app; const pad = document.getElementById('dirPad');
              if (a.mode !== '3d') { a.setMode && a.setMode('3d'); }
              a.setDrawerOpen(false);
              a.clearSelection();
              a.setPadOpen(true);
              try { a.resetPadPos(true); } catch (e) {}
              const r = pad.getBoundingClientRect();
              return { hidden: pad.hidden, display: getComputedStyle(pad).display, bottomGap: Math.round(window.innerHeight - r.bottom), gapToCmd: Math.round(document.getElementById('cmdForm').getBoundingClientRect().top - r.bottom) };
            }""")
            page.wait_for_timeout(150)
            check('기본 자리 — 아래쪽 기준으로 붙어 있음(bottom 여백 있음 · 명령창 위)',
                  padr['display'] != 'none' and padr['bottomGap'] > 20 and padr['gapToCmd'] >= 0,
                  str(padr))
            # 실제 포인터로 패드 머리(#padHead)를 끌어 옮긴다 — 저장은 bottom 값으로
            head_box = page.locator('#padHead').bounding_box()
            cx, cy = head_box['x'] + 40, head_box['y'] + head_box['height'] / 2
            page.mouse.move(cx, cy)
            page.mouse.down()
            page.mouse.move(cx + 55, cy - 95, steps=8)
            page.mouse.up()
            page.wait_for_timeout(200)
            dragp = page.evaluate("""() => {
              const a = window.__app; const pad = document.getElementById('dirPad'); const host = pad.parentElement;
              const hr = host.getBoundingClientRect(); const r = pad.getBoundingClientRect();
              const saved = JSON.parse(localStorage.getItem(a.padPosKey()) || 'null');
              return { saved, key: a.padPosKey(), fromHostBottom: Math.round(hr.bottom - r.bottom), fromHostLeft: Math.round(r.left - hr.left),
                       style: { left: pad.style.left, bottom: pad.style.bottom, top: pad.style.top } };
            }""")
            check('실제 드래그로 옮긴 자리 저장 — top 아니라 bottom 값(px)으로 저장 · 화면 좌표와 일치',
                  dragp['saved'] and 'bottom' in dragp['saved'] and 'top' not in dragp['saved']
                  and abs(dragp['saved']['bottom'] - dragp['fromHostBottom']) <= 1
                  and abs(dragp['saved']['left'] - dragp['fromHostLeft']) <= 1
                  and dragp['style']['top'] == 'auto',
                  f"saved={dragp['saved']} hostBottom={dragp['fromHostBottom']} hostLeft={dragp['fromHostLeft']} style={dragp['style']}")
            # 820×720 (폴드 펼친 느낌) ↔ 390×844 (접은 화면) — 드래그로 옮긴 자리도 bottom 기준 유지
            page.set_viewport_size({'width': 820, 'height': 720})
            page.wait_for_timeout(350)
            g1 = page.evaluate("""() => { const pad = document.getElementById('dirPad'); const r = pad.getBoundingClientRect();
              const cmd = document.getElementById('cmdForm').getBoundingClientRect();
              return { bottomGap: Math.round(window.innerHeight - r.bottom), topGap: Math.round(r.top), innerH: window.innerHeight, aboveCmd: Math.round(cmd.top - r.bottom) }; }""")
            page.set_viewport_size({'width': 390, 'height': 844})
            page.wait_for_timeout(400)
            g2 = page.evaluate("""() => { const pad = document.getElementById('dirPad'); const r = pad.getBoundingClientRect();
              const cmd = document.getElementById('cmdForm').getBoundingClientRect();
              return { bottomGap: Math.round(window.innerHeight - r.bottom), topGap: Math.round(r.top), innerH: window.innerHeight, aboveCmd: Math.round(cmd.top - r.bottom),
                       style: { left: pad.style.left, bottom: pad.style.bottom, top: pad.style.top }, inView: r.top >= 0 && r.bottom <= window.innerHeight }; }""")
            shot(page, 'preview-v133-pad-390.png')
            page.set_viewport_size({'width': 820, 'height': 720})
            page.wait_for_timeout(400)
            g3 = page.evaluate("""() => { const pad = document.getElementById('dirPad'); const r = pad.getBoundingClientRect();
              const cmd = document.getElementById('cmdForm').getBoundingClientRect();
              return { bottomGap: Math.round(window.innerHeight - r.bottom), topGap: Math.round(r.top), innerH: window.innerHeight, aboveCmd: Math.round(cmd.top - r.bottom), inView: r.top >= 0 && r.bottom <= window.innerHeight }; }""")
            shot(page, 'preview-v133-pad-820.png')
            check('820×720 ↔ 390×844 전환 — 아래쪽 여백 유지(폴드 펼쳐도 위로 붕 뜨지 않음)',
                  abs(g1['bottomGap'] - g2['bottomGap']) <= 12 and abs(g3['bottomGap'] - g2['bottomGap']) <= 12
                  and g1['aboveCmd'] >= 0 and g2['aboveCmd'] >= 0 and g3['aboveCmd'] >= 0 and g2['inView'] and g3['inView'],
                  f"820x720 bottom={g1['bottomGap']} · 390x844 bottom={g2['bottomGap']} · back 820x720 bottom={g3['bottomGap']}")
            # 구버전 { left, top } 저장값은 무시 — 옛 키에 남은 값도, 새 키(v2)에 bottom 없이 top 만 있는 값도
            page.set_viewport_size({'width': 390, 'height': 844})
            page.wait_for_timeout(200)
            leg = page.evaluate("""async () => {
              const a = window.__app; const pad = document.getElementById('dirPad'); const host = pad.parentElement;
              a.resetPadPos(true);
              localStorage.setItem('smilePiping3D.padPos', JSON.stringify({ left: 6, top: 40 }));
              localStorage.setItem('smilePiping3D.padPos.v2', JSON.stringify({ left: 6, top: 40 }));   // bottom 없는 구형식
              localStorage.setItem('smilePiping3D.padPos.wide', JSON.stringify({ left: 328, top: 30 }));
              a.restorePadPos();
              await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
              const hr = host.getBoundingClientRect(); const r = pad.getBoundingClientRect();
              const cssBottom = parseFloat(getComputedStyle(pad).bottom);
              return { inline: { left: pad.style.left, top: pad.style.top, bottom: pad.style.bottom },
                       fromHostBottom: Math.round(hr.bottom - r.bottom), cssBottom: Math.round(cssBottom),
                       legacy: localStorage.getItem('smilePiping3D.padPos'), legacyWide: localStorage.getItem('smilePiping3D.padPos.wide'),
                       topGap: Math.round(r.top) };
            }""")
            shot(page, 'preview-v133-pad-390-default.png')
            check('구버전 {left, top} 저장값(옛 키·bottom 없는 v2)은 무시 → 기본 아래쪽 자리 복귀 · 옛 키 삭제',
                  leg['inline']['left'] == '' and abs(leg['fromHostBottom'] - leg['cssBottom']) <= 2
                  and leg['legacy'] is None and leg['legacyWide'] is None,
                  f"inline={leg['inline']} hostBottom={leg['fromHostBottom']} cssBottom={leg['cssBottom']} top={leg['topGap']}")
            page.set_viewport_size({'width': 1100, 'height': 820})
            page.wait_for_timeout(200)
            page.evaluate("() => { const a = window.__app; a.resetPadPos(true); }")


        if PART in (0, 3):
            page = fresh_session()
            print('\n⑤ 2D·P&ID 펌프 연결 간격 — 🎓 예시 도면 불러오기(실제 버튼)')
            page.evaluate("() => { window.__app.setPadOpen(false); const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = ''; dw.hidden = false; } }")
            page.wait_for_timeout(150)
            page.locator('#tabs [data-tab="file"]').click()
            page.wait_for_timeout(200)
            page.locator('#btnExample').click()
            page.wait_for_timeout(1600)
            page.evaluate("() => { const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; } }")
            page.wait_for_timeout(100)
            ex = page.evaluate("""() => { const a = window.__app, S = a.__store;
              const pump = a.state.equipment.find(e => e.type === 'pump');
              const nz = S.equipNozzles(pump);
              return { pump: { x: pump.x, y: pump.y, z: pump.z, w: pump.w, pumpType: pump.pumpType }, nz: nz.map(n => ({ dir: n.dir, tip: n.tip, base: n.base })) }; }""")
            page.locator('#modeBar [data-mode="plan"]').click()
            page.wait_for_timeout(900)
            page.locator('#twoViews [data-view="top"]').click()
            page.wait_for_timeout(700)
            shot(page, 'preview-v133-2d-top.png')
            pl = page.evaluate("""() => { const a = window.__app, two = a.twoD; const sh = two.buildSheet();
              return { prims: sh.prims.map(p => ({ k: p.k, layer: p.layer, a: p.a, b: p.b, c: p.c, r: p.r, pts: p.pts })) }; }""")
            eq_lines = [p for p in pl['prims'] if p['layer'] == 'EQUIP' and p['k'] == 'l']
            in_tip = [n for n in ex['nz'] if n['dir'] == 'in'][0]
            has_base_line = any(
                (l['a'] and abs(l['a'][0] - in_tip['base']['x']) < 0.01 and abs(l['a'][1] - in_tip['base']['z']) < 0.01)
                and (abs(l['b'][0] - in_tip['tip']['x']) < 0.01 and abs(l['b'][1] - in_tip['tip']['z']) < 0.01)
                for l in eq_lines)
            # 배관/부속 선·벽선(선분)이 노즐 끝(tip)에 닿는지 — 점→선분 최단 거리
            def seg_dist(pt, a, b):
                vx, vy = b[0] - a[0], b[1] - a[1]
                L2 = vx * vx + vy * vy
                t = 0 if L2 == 0 else max(0, min(1, ((pt[0] - a[0]) * vx + (pt[1] - a[1]) * vy) / L2))
                qx, qy = a[0] + vx * t, a[1] + vy * t
                return ((pt[0] - qx) ** 2 + (pt[1] - qy) ** 2) ** 0.5

            tip2 = [in_tip['tip']['x'], in_tip['tip']['z']]
            # 2D 평면 배관은 벽선 두 줄(상·하, 반폭 rw)로 그린다 — 노즐 끝(tip) 과 **같은 축 자리(x)** 에서
            # 벽선이 끝나면(반폭 안) 틈 없이 닿은 것. 벽선 끝점·벽선 조각 모두에서 본다.
            wall_pts = []
            for p in pl['prims']:
                if p['layer'] not in ('PIPE', 'FITTING'):
                    continue
                if p['k'] == 'l' and p['a'] and p['b']:
                    wall_pts.extend([p['a'], p['b']])
                if p['k'] == 'p' and p['pts']:
                    wall_pts.extend(p['pts'])
            reaches = [q for q in wall_pts if abs(q[0] - tip2[0]) <= 0.001 and abs(q[1] - tip2[1]) <= 0.125]
            gap2dx = min(abs(q[0] - tip2[0]) for q in wall_pts if abs(q[1] - tip2[1]) <= 0.125) if wall_pts else 9
            check('2D 평면 — 노즐 선이 펌프 외벽(base)에서 노즐 끝(tip)까지 이어짐',
                  has_base_line, f"line base={in_tip['base']} → tip={in_tip['tip']}")
            check('2D 평면 — 배관 벽선이 노즐 끝(tip)과 같은 자리에서 끝남(축 방향 틈 < 1mm)',
                  len(reaches) >= 2 and gap2dx < 0.001,
                  f"벽선 끝점 {reaches[:3]} · 축 방향 최소차 {gap2dx:.4f}m")
            page.locator('#twoViews [data-view="front"]').click()
            page.wait_for_timeout(700)
            shot(page, 'preview-v133-2d-front.png')
            pf = page.evaluate("""() => { const a = window.__app, two = a.twoD; const sh = two.buildSheet();
              return { prims: sh.prims.map(p => ({ k: p.k, layer: p.layer, a: p.a, b: p.b, c: p.c, r: p.r, pts: p.pts })) }; }""")
            eq_lines_f = [p for p in pf['prims'] if p['layer'] == 'EQUIP' and p['k'] == 'l']
            # 정면 뷰는 화면 좌표(아래로 +)라 world y 가 부호 반대
            has_base_front = any(l['a'] and abs(l['a'][1] + in_tip['base']['y']) < 0.01 and abs(l['b'][1] + in_tip['tip']['y']) < 0.01
                                 and abs(l['b'][0] - in_tip['tip']['x']) < 0.01 for l in eq_lines_f)
            check('2D 정면 — 노즐 선이 외벽(base)에서 노즐 끝(tip)까지 이어짐(펌프 상자와 틈 없음)',
                  has_base_front, f"base y={in_tip['base']['y']} → tip y={in_tip['tip']['y']}")
            page.locator('#modeBar [data-mode="pid"]').click()
            page.wait_for_timeout(900)
            page.locator('#twoViews [data-view="top"]').click()
            page.wait_for_timeout(700)
            shot(page, 'preview-v133-pid-top.png')
            pp = page.evaluate("""() => { const a = window.__app, two = a.twoD; const sh = two.buildSheet();
              return { prims: sh.prims.map(p => ({ k: p.k, layer: p.layer, a: p.a, b: p.b, c: p.c, r: p.r, pts: p.pts })) }; }""")
            # P&ID: 펌프 원 왼쪽 경계 ~ 노즐 끝을 잇는 선이 있는지
            pump = ex['pump']
            c = [pump['x'] - 0.26, pump['z']]
            R = 0.268 * (pump['w'] / 1.15)
            edge_x = c[0] - R
            pid_lines = [p for p in pp['prims'] if p['layer'] == 'PIPE' and p['k'] == 'l']
            has_pid_conn = any(
                (abs(l['a'][0] - edge_x) < 0.01 and abs(l['a'][1] - c[1]) < 0.01 and abs(l['b'][0] - in_tip['tip']['x']) < 0.01 and abs(l['b'][1] - in_tip['tip']['z']) < 0.01)
                or (abs(l['b'][0] - edge_x) < 0.01 and abs(l['b'][1] - c[1]) < 0.01 and abs(l['a'][0] - in_tip['tip']['x']) < 0.01 and abs(l['a'][1] - in_tip['tip']['z']) < 0.01)
                for l in pid_lines)
            check('P&ID 평면 — 펌프 원 경계에서 노즐 끝(밸브·스트레이너 물린 자리)까지 연결선',
                  has_pid_conn, f"edge x={edge_x:.3f} → tip x={in_tip['tip']['x']} · pipe lines={[(l['a'], l['b']) for l in pid_lines][:4]}")
            page.locator('#twoViews [data-view="front"]').click()
            page.wait_for_timeout(600)
            shot(page, 'preview-v133-pid-front.png')
            page.locator('#modeBar [data-mode="3d"]').click()
            page.wait_for_timeout(500)

            # ══════════════════════════════════════════════════════════════════
            print('\n⑥ 장비 노즐 연결 타입 — 용접(weld)')
            w1 = page.evaluate("""async () => {
              const a = window.__app; const S = a.__store;
              a.__clear();
              const hx = S.makeEquipment('hx', { x: 0, y: 0, z: 0 });
              a.state.equipment.push(hx); a.rebuild();
              a.select('equipment', hx.id); a.propsGuardUntil = 0; a.propsGhostUntil = 0;
              a.renderProps();
              const sel = document.querySelector('select[data-noz-conn]');
              const opts = sel ? [...sel.options].map(o => ({ v: o.value, t: o.textContent.trim() })) : [];
              const nz = S.equipNozzles(hx).find(n => n.dir === 'up');
              a.__look(nz.tip.x + 0.7, nz.tip.y + 0.45, 1.15, nz.tip.x, nz.tip.y - 0.12, 0);
              return { hxId: hx.id, nid: sel ? sel.dataset.nozConn : null, opts, tip: nz.tip, nzCount: a.__nozMeshes(hx.id).length,
                       typ: S.NOZZLE_CONN_LABELS.weld || null,
                       seatBefore: (S.equipPorts(hx).find(p => p.dir === 'up') || {}).seat || null };
            }""")
            page.wait_for_timeout(200)
            check('노즐 연결 드롭다운 — 플랜지 · 소켓(니쁠) · 용접 3가지',
                  [o['v'] for o in w1['opts']] == ['flange', 'socket', 'weld'] and w1['opts'][2]['t'] == '용접' and w1['typ'] == '용접',
                  str(w1['opts']))
            check('플랜지 노즐 seat=flange (기존 유지) · 기본 노즐 메쉬에 플랜지 있음',
                  w1['seatBefore'] == 'flange' and any(m['flange'] for m in page.evaluate('(id) => window.__app.__nozMeshes(id)', w1['hxId'])),
                  f"seat={w1['seatBefore']}")
            shot(page, 'preview-v133-nozzle-flange.png')
            # 실제 UI 로 '용접' 선택
            page.select_option(f'select[data-noz-conn="{w1["nid"]}"]', 'weld')
            page.wait_for_timeout(300)
            w2 = page.evaluate("""(hxId) => { const a = window.__app, S = a.__store;
              const hx = a.state.equipment.find(e => e.id === hxId);
              const port = S.equipPorts(hx).find(p => p.dir === 'up') || {};
              const nz = S.equipNozzles(hx).find(n => n.dir === 'up');
              return { conns: (hx.nozList || []).map(n => n.conn), portSeat: port.seat, portConn: port.conn,
                       tip: nz.tip, base: nz.base, r: nz.r, nozMeshes: a.__nozMeshes(hxId) }; }""", w1['hxId'])
            # w2 nozMeshes: 용접 노즐은 플랜지 0, 몸통과 같은 외경의 직관 스텁(반지름 r) + 얇은 비드
            nz_tip = w2['tip']
            near_tip = [m for m in w2['nozMeshes'] if abs(m['pos'][0] - nz_tip['x']) < 0.08 and abs(m['pos'][1] - nz_tip['y']) < 0.08]
            check('UI 로 용접 선택 — nozList conn = weld',
                  'weld' in w2['conns'], str(w2['conns']))
            check('용접 노즐 — equipPorts seat 없음(플랜지 아님) · conn weld',
                  w2['portSeat'] in (None, '') or w2['portSeat'] is None, f"seat={w2['portSeat']} conn={w2['portConn']}")
            # 노즐 플랜지 제거 — 용접으로 바꾼 위 노즐 자리(x≈-0.522)에는 플랜지가 없고, 다른(아래 50A) 노즐 플랜지 1장만 남는다
            allfl = page.evaluate("(id) => window.__app.__nozMeshes(id).filter(m => m.flange).map(m => m.pos)", w1['hxId'])
            top_fl = [p for p in allfl if abs(p[0] - nz_tip['x']) < 0.05 and p[1] > 1.2]
            check('용접 노즐 — 위 노즐 플랜지 판 제거(그 자리 플랜지 0장 · 다른 아래 노즐 1장은 유지) · 직관 스텁 메쉬',
                  len(top_fl) == 0 and len(allfl) == 1 and len(near_tip) >= 1 and all(not m['flange'] for m in near_tip),
                  f"노즐 묶음 플랜지 {allfl} · 팁 주변 메쉬 {[(m['geo'], m['flange']) for m in near_tip][:5]}")
            # 실제 3D 스텁 — 노즐 축 위 원통 메쉬들의 반지름·중심 높이(메쉬는 scale.y 로 길이를 늘인 cyl(r,1))
            rad_ok = page.evaluate("""(hxId) => { const a = window.__app; const root = a.__rootOf(hxId); const out = [];
              root.updateMatrixWorld(true);
              root.traverse((o) => { if (!o.isMesh || !o.geometry) return; let g = o, isNoz = false; while (g && g !== root) { if (g.userData && g.userData.nozzleGroup) { isNoz = true; break; } g = g.parent; }
                if (!isNoz) return; const v = new a.__three.Vector3(); o.getWorldPosition(v);
                if (Math.abs(v.x + 0.522) < 0.03 && v.y > 1.15) out.push({ r: +(o.geometry.parameters && o.geometry.parameters.radiusTop || 0).toFixed(4), y: +v.y.toFixed(3), sy: +(o.scale.y).toFixed(4), hex: '#' + o.material.color.getHexString(), fl: !!o.userData.flange }); });
              return out; }""", w1['hxId'])
            stub = [x for x in rad_ok if abs(x['r'] - w2['r']) < 0.002 and abs(x['y'] - (w2['base']['y'] + w2['tip']['y']) / 2) < 0.01]
            bead = [x for x in rad_ok if w2['r'] * 1.05 < x['r'] <= w2['r'] * 1.2 and abs(x['y'] - w2['tip']['y']) < 0.02]
            check('용접 노즐 스텁 — 배관 외경 반지름(nz.r=0.057) 원통 + 끝단 비드(살짝 굵은 얇은 링)',
                  len(stub) >= 1 and len(bead) >= 1, str(rad_ok))
            page.wait_for_timeout(150)
            shot(page, 'preview-v133-nozzle-weld.png')


        final_checks()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n결과 {ok}/{len(results)} PASS')
    if ok != len(results):
        print('실패:')
        for n, o, d in results:
            if not o:
                print('  FAIL ' + n + (f' — {d}' if d else ''))
    print('\n스크린샷:')
    for k, v in shots.items():
        print('  ' + k + ' → ' + v)
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
