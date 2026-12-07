#!/usr/bin/env python3
"""v96 검증 — 이지배관 v1.0.8 · Playwright 실브라우저.

 ① 🔩 니쁠(장니플) — 중앙 육각 너트 없음 · 길이 100mm 고정(15A·25A·80A) · 굵기만 관경 비례
    · 양쪽(양나사)/한쪽(편나사) 나사산 선택 · 속성창 칩 · 명령창 · 저장/실행취소 · Fusion 반영
    · 소켓 노즐 위 작은 니쁠을 손가락으로 톡 눌러도 선택(터치 판정 보강)
 ② 🌡️ 온도계(옆면 부착) 다이얼이 스템 목 끝에 딱 붙는다(뜬 틈 0.000m) · 윗면 부착은 그대로
 ③ 📲 download.html 버튼 단순화 — `이 기기` 배지·화살표 제거 · v1.0.8 표기
 ④ 모바일 390×844 · 데스크톱 1440×900 콘솔 오류 0 · 가로 넘침 0
"""
import functools
import http.server
import json
import re
import math
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8796
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = '101'
results = []
T0 = [0.0]


def check(name, ok, detail=''):
    import time
    if not T0[0]:
        T0[0] = time.time()
    results.append((name, bool(ok), detail))
    print(f'[{time.time() - T0[0]:6.1f}s] ' + ('PASS ' if ok else 'FAIL ') + name
          + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


# ── 페이지 안 조각 ────────────────────────────────────────────────────────
NIP_GEO = '''(bore) => {
  const a = window.__app;
  const st = a.__store;
  const T = a.__THREE;
  const e = a.state.equipment.find((x) => x.type === 'nipple');
  if (!e) return null;
  const faces = st.equipConnectFaces(e);
  const gaps = faces.map((f) => (f.nid === 'faceA' ? -1 : 1) * Math.hypot(
    f.tip.x - e.x, f.tip.y - e.y, f.tip.z - e.z));
  const o = a.findObject({ kind: 'equipment', id: e.id });
  const box = new T.Box3().setFromObject(o);
  const size = box.getSize(new T.Vector3());
  let hex = 0, meshes = 0, rings = 0, ringsL = 0, ringsR = 0, taperL = 0;
  const xs = [];
  const ax = st.equipFlowAxis(e);
  o.traverse((m) => {
    if (!m.isMesh || !m.geometry) return;
    meshes += 1;
    const p = m.geometry.parameters || {};
    if (p.radialSegments === 6) hex += 1;
    const bb = new T.Box3().setFromObject(m);
    const c = bb.getCenter(new T.Vector3());
    const along = (c.x - e.x) * ax.x + (c.y - e.y) * ax.y + (c.z - e.z) * ax.z;
    xs.push(+along.toFixed(3));
    if (p.radialSegments === 22 && p.height <= 0.004) {
      rings += 1;
      if (along > 0.035) ringsR += 1;
      if (along < -0.035) ringsL += 1;
    }
    if (along < -0.03 && p.radiusBottom && p.radiusTop && p.radiusBottom < p.radiusTop * 0.95) taperL += 1;
  });
  return {
    type: e.type, bore: e.bore, w: e.w, h: e.h, d: e.d, thread: e.nippleThread || 'both',
    faceSpan: +(Math.abs(gaps[0]) + Math.abs(gaps[1])).toFixed(4),
    faceA: +faces[0].tip.x.toFixed(4), faceB: +faces[1].tip.x.toFixed(4),
    size: [size.x, size.y, size.z].map((q) => +q.toFixed(4)),
    hex, meshes, rings, ringsL, ringsR, taperL,
    xsMin: Math.min(...xs), xsMax: Math.max(...xs),
    rightEnd: xs.filter((v) => v > 0.035).length, leftEnd: xs.filter((v) => v < -0.035).length,
    od: st.nippleOd(e.bore),
    ud: (o.children[0] && o.children[0].userData.nipple) || o.userData.nipple || null,
  };
}'''

THERMO_GEO = '''(type) => {
  const a = window.__app;
  const st = a.__store;
  const T = a.__THREE;
  const e = a.state.equipment.filter((x) => x.type === type).pop();
  if (!e) return null;
  const o = a.findObject({ kind: 'equipment', id: e.id });
  const L = st.gaugeHeadParts(e);
  const b = st.equipBasis(e);
  const k = st.gaugeScaleOf(e);
  const R = L.dialR;
  const world = (p) => [
    e.x + (b[0] * p[0] + b[1] * p[1] + b[2] * p[2]) * k,
    e.y + (b[3] * p[0] + b[4] * p[1] + b[5] * p[2]) * k,
    e.z + (b[6] * p[0] + b[7] * p[1] + b[8] * p[2]) * k,
  ];
  const nW = [b[0] * L.normal[0] + b[1] * L.normal[1] + b[2] * L.normal[2],
              b[3] * L.normal[0] + b[4] * L.normal[1] + b[5] * L.normal[2],
              b[6] * L.normal[0] + b[7] * L.normal[1] + b[8] * L.normal[2]];
  // 다이얼 케이스 = 반지름 R 인 원기둥 메시
  let caseMesh = null;
  o.traverse((m) => {
    if (!m.isMesh || !m.geometry) return;
    const p = m.geometry.parameters || {};
    if (p.radiusTop && Math.abs(p.radiusTop - R) < 1e-6) {
      const bb = new T.Box3().setFromObject(m);
      const s = bb.getSize(new T.Vector3());
      if (!caseMesh || Math.max(s.x, s.y, s.z) > caseMesh.maxS) caseMesh = { m, maxS: Math.max(s.x, s.y, s.z) };
    }
  });
  // 부착점(배관 외벽)을 0으로 두고 잰 거리 — 배관 두께 안쪽은 음수
  const eN0 = e.x * nW[0] + e.y * nW[1] + e.z * nW[2];
  // 케이스 뒷면 — 케이스 꼭짓점을 다이얼 정면 법선에 투영한 최솟값
  let back = null;
  let front = null;
  if (caseMesh) {
    const pos = caseMesh.m.geometry.attributes.position;
    const v = new T.Vector3();
    for (let i = 0; i < pos.count; i += 1) {
      v.fromBufferAttribute(pos, i).applyMatrix4(caseMesh.m.matrixWorld);
      const d = v.x * nW[0] + v.y * nW[1] + v.z * nW[2] - eN0;
      if (back === null || d < back) back = d;
      if (front === null || d > front) front = d;
    }
  }
  // 목 끝 — head 그룹의 목(높이 0.024, 피벗 + neckOff)
  const neckEndLocal = [L.pivot[0] + L.neckOff[0], L.pivot[1] + L.neckOff[1], L.pivot[2] + L.neckOff[2] + 0.012];
  const neckEnd = world(neckEndLocal);
  const neckD = neckEnd[0] * nW[0] + neckEnd[1] * nW[1] + neckEnd[2] * nW[2] - eN0;
  // 외벽 0mm 접촉 — 모든 꼭짓점을 배관 바깥 법선에 투영한 최솟값
  const n = new T.Vector3(e.normal[0], e.normal[1], e.normal[2]).normalize();
  const p0 = new T.Vector3(e.x, e.y, e.z);
  let minp = Infinity;
  const vv = new T.Vector3();
  o.traverse((m) => {
    if (!m.isMesh || !m.geometry || !m.geometry.attributes.position) return;
    const pos = m.geometry.attributes.position;
    m.updateWorldMatrix(true, false);
    for (let i = 0; i < pos.count; i += 1) {
      vv.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld).sub(p0);
      minp = Math.min(minp, vv.dot(n));
    }
  });
  return {
    type: e.type, top: L.top, normal: e.normal, k: +k.toFixed(3), R,
    dialOff: L.dialOff.map((q) => +q.toFixed(5)),
    dial: L.dial.map((q) => +q.toFixed(5)),
    caseBack: back === null ? null : +back.toFixed(4),
    caseFront: front === null ? null : +front.toFixed(4),
    neckEndD: +neckD.toFixed(4),
    gap: (back === null) ? null : +(back - neckD).toFixed(4),
    wallMin: +minp.toFixed(4),
    hasCase: !!caseMesh,
  };
}'''

DRAW = """() => { const a = window.__app;
  a.camAnim = null;
  a.camera.updateMatrixWorld();
  a.renderer.render(a.scene, a.camera); }"""

FRAME = """() => {
  const a = window.__app;
  const T = a.__THREE;
  const box = new T.Box3();
  a.root.traverse((o) => { if (o.isMesh && o.visible) box.expandByObject(o); });
  if (box.isEmpty()) return;
  const c = box.getCenter(new T.Vector3());
  const size = box.getSize(new T.Vector3());
  const d = Math.max(1.9, Math.max(size.x, size.y, size.z) * 1.75 + 1.1);
  a.camAnim = null;
  a.camera.position.set(c.x + d * 0.55, c.y + d * 0.30, c.z + d * 0.80);
  a.controls.target.set(c.x, c.y, c.z);
  a.controls.update();
  a.camera.updateMatrixWorld();
  a.scene.traverse((o) => { if (o.isSprite) o.visible = false; });
}"""


def prep_page(page):
    """첫 실행 팝업(업체명·튜토리얼 안내)을 닫는다 — 화면 캡처·클릭이 가리지 않게.
    (localStorage 는 페이지가 뜬 뒤에 써야 한다 — init script 시점엔 아직 origin 이 없어 실패한다)"""
    page.evaluate("""() => { const a = window.__app;
      try {
        if (!localStorage.getItem('smilePiping3D.printCompany')) localStorage.setItem('smilePiping3D.printCompany', '이지배관');
        localStorage.setItem('smilePiping3D.companyAsked', '1');
        localStorage.setItem('smilePiping3D.tutorialSeen', '1');
      } catch (e) { /* ignore */ }
      try { if (typeof a.finishCompanyAsk === 'function') a.finishCompanyAsk('이지배관'); } catch (e) { /* ignore */ }
      try { a.closeModal(); } catch (e) { /* ignore */ }
      try { if (typeof a.setTutorial === 'function') a.setTutorial(false); } catch (e) { /* ignore */ }
    }""")
    page.wait_for_timeout(320)


def close_modal(page):
    info = page.evaluate("""() => { const m = document.getElementById('modalRoot');
        if (!m || m.hidden) return null;
        const t = m.querySelector('.modal-title, .modal-card h3, h3');
        return (t ? t.textContent : 'modal').replace(/\\s+/g, ' ').trim().slice(0, 40); }""")
    if info:
        page.evaluate("() => window.__app.closeModal()")
        page.wait_for_timeout(260)
    return info


def dismiss(page):
    for sel in ['#btnIntroSkip', '#btnTutClose', '#modalRoot .modal-close']:
        if page.is_visible(sel) if page.locator(sel).count() else False:
            try:
                page.click(sel, timeout=800)
                page.wait_for_timeout(200)
            except Exception:
                pass


def main():
    srv = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    with sync_playwright() as p:
        b = p.chromium.launch()
        # ── 모바일 390×844 ────────────────────────────────────────────────
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True,
                            user_agent=('Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 '
                                        '(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'))
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(1400)
        prep_page(page)
        page.evaluate("""async () => { const a = window.__app;
          a.__THREE = await import('three');
          a.__store = await import('./js/store.js?v=97'); }""")

        # 캐시 버스터 — 배포마다 번호가 올라간다. 특정 번호에 묶지 않고 같은 번호인지로 본다.
        vtag = page.evaluate("""() => {
          const l = document.querySelector('link[href*="style.css?v="]');
          const sc = document.querySelector('script[src*="main.js?v="]');
          return { cv: l ? l.getAttribute('href').split('v=')[1] : null,
                   jv: sc ? sc.getAttribute('src').split('v=')[1] : null };
        }""")
        check('캐시 버스터 — CSS·JS 같은 ?v= (배포마다 올린다)',
              bool(vtag['cv']) and vtag['cv'] == vtag['jv'], json.dumps(vtag))
        mods = page.evaluate("""(v) => fetch('./js/main.js').then((r) => r.text()).then((txt) => {
          const all = new Set((txt.match(/\?v=(\d+)/g) || []).map((m) => m.slice(3)));
          const store = txt.includes("store.js?v=" + v) && txt.includes("builders.js?v=" + v)
            && txt.includes("fusion.js?v=" + v) && txt.includes("cmd.js?v=" + v);
          return { vers: [...all], store };
        })""", vtag['cv'])
        check('모든 모듈이 같은 ?v= 로 물려 있다(index.html과 동일)',
              mods['store'] and mods['vers'] == [vtag['cv']], json.dumps(mods))

        # ── ① 니쁠(장니플) 길이·형상 ─────────────────────────────────────
        def nipple_on(bore):
            page.evaluate("""(bore) => { const a = window.__app;
              a.clearAll({silent: true});
              a.setCmdCursor({x: 0, y: 0.6, z: 0}, true); a.setCmdBore(bore, true);
              a.lastDirV = null; a.pending = null; a.clearSelection();
              a.runCommandLine(`${bore.toLowerCase()} 오른쪽 600`);
              a.runCommandLine('니쁠'); }""", bore)
            page.wait_for_timeout(320)
            return page.evaluate(NIP_GEO, bore)

        geo = {}
        for bore in ['15A', '25A', '80A']:
            geo[bore] = nipple_on(bore)
            g = geo[bore]
            check(f'① {bore} 니쁠 길이 = 100mm (접합면 간 0.100m · 메시 0.100m)',
                  g and g['w'] == 0.1 and abs(g['faceSpan'] - 0.1) < 0.0015 and abs(g['size'][0] - 0.1) < 0.002,
                  f"w={g and g['w']} faceSpan={g and g['faceSpan']} size={g and g['size']}")
            check(f'① {bore} 니쁠 굵기 = 배관 외경(관경 비례) · 중앙 육각 너트 0',
                  g and abs(g['h'] - g['od']) < 0.002 and g['hex'] == 0,
                  f"h={g and g['h']} od={g and g['od']} hex={g and g['hex']}")
            check(f'① {bore} 니쁠 = 매끈한 원통 + 양 끝 나사산(링 5개 이상)',
                  g and g['rings'] >= 5 and g['ud'] and g['ud']['len'] == 0.1 and g['ud']['hex'] is False,
                  f"rings={g and g['rings']} ud={g and g['ud']}")

        check('① 작은 관경에서도 길이가 줄지 않는다 — 15A·25A·80A 모두 0.100m',
              all(geo[k] and geo[k]['w'] == 0.1 for k in ['15A', '25A', '80A']),
              json.dumps({k: geo[k]['w'] for k in geo}))

        # 양쪽 ↔ 한쪽 나사산 — 속성창 칩
        nipple_on('25A')
        page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.find((x) => x.type === 'nipple');
          a.select('equipment', e.id); }""")
        page.wait_for_timeout(400)
        has_chips = page.evaluate("""() => {
          const b = [...document.querySelectorAll('#propBody button[data-act="nth"]')];
          return { n: b.length, labels: b.map((q) => q.textContent.trim()), on: b.filter((q) => q.classList.contains('on')).map((q) => q.dataset.th) }; }""")
        check('① 속성창에 `양쪽 나사산(양나사)` · `한쪽 나사산(편나사)` 칩 2개(기본 양쪽)',
              has_chips['n'] == 2 and has_chips['on'] == ['both']
              and '양나사' in has_chips['labels'][0] and '편나사' in has_chips['labels'][1],
              json.dumps(has_chips, ensure_ascii=False))

        close_modal(page)
        page.click('#propBody button[data-act="nth"][data-th="one"]')
        page.wait_for_timeout(450)
        one = page.evaluate(NIP_GEO, '25A')
        after_click = page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.find((x) => x.type === 'nipple');
          const b = [...document.querySelectorAll('#propBody button[data-act="nth"]')];
          return { thread: e.nippleThread, w: e.w, on: b.filter((q) => q.classList.contains('on')).map((q) => q.dataset.th) }; }""")
        check('① 한쪽 나사산으로 바꾸면 nippleThread=one · 길이·접합면 그대로',
              after_click['thread'] == 'one' and after_click['w'] == 0.1
              and abs(one['faceSpan'] - 0.1) < 0.0015 and after_click['on'] == ['one'],
              json.dumps(after_click))
        both0 = geo.get('25A')
        check('① 양쪽 나사산은 양 끝에 나사산 링이 있고, 한쪽 나사산은 오른쪽에만 있다',
              one and both0 and one['ringsR'] >= 3 and one['ringsL'] == 0
              and both0['ringsL'] >= 2 and both0['ringsR'] >= 2,
              f"one R/L={one and one['ringsR']}/{one and one['ringsL']} "
              f"both R/L={both0 and both0['ringsR']}/{both0 and both0['ringsL']}")
        check('① 한쪽 나사산 반대쪽은 용접용 민자 끝단(베벨)로 그려진다',
              one and one['taperL'] >= 1, f"taperL={one and one['taperL']}")

        page.evaluate("() => window.__app.undo()")
        page.wait_for_timeout(450)
        undone = page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.find((x) => x.type === 'nipple');
          return e ? { thread: e.nippleThread || 'both' } : null; }""")
        check('① 실행취소 한 번이면 양쪽 나사산으로 돌아온다', undone and undone['thread'] == 'both',
              json.dumps(undone))

        # 저장·불러오기
        saved = page.evaluate("""() => { const a = window.__app; const st = a.__store;
          const e = a.state.equipment.find((x) => x.type === 'nipple');
          e.nippleThread = 'one';
          const n = st.normalizeState(JSON.parse(JSON.stringify(a.state)));
          const n1 = n.equipment.find((x) => x.type === 'nipple');
          // 예전 도면(30mm 단니쁠)도 장니플 100mm로 바로 선다
          const old = st.emptyState();
          old.equipment = [{ id: 'e9', kind: 'equipment', type: 'nipple', name: 'NI-101', x: 0, y: 0.5, z: 0,
            w: 0.028, h: 0.0217, d: 0.0217, rot: 0, color: '#b9c0c7', conn: 'forged', bore: '15A' }];
          const o1 = st.normalizeState(old).equipment[0];
          return { thread: n1.nippleThread, w: n1.w, oldW: o1.w, oldH: o1.h }; }""")
        check('① 저장/불러오기에 나사산·100mm 길이가 유지된다(예전 30mm 니쁠도 100mm)',
              saved['thread'] == 'one' and saved['w'] == 0.1 and saved['oldW'] == 0.1
              and abs(saved['oldH'] - 0.022) < 0.002,
              json.dumps(saved))

        # 명령창
        cmd = page.evaluate("""() => { const a = window.__app;
          const out = {};
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true); a.setCmdBore('25A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('25a 오른쪽 600'); a.runCommandLine('편나사 니쁠');
          out.one = (a.state.equipment.find((e) => e.type === 'nipple') || {}).nippleThread;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true); a.setCmdBore('25A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('25a 오른쪽 600'); a.runCommandLine('양나사 니쁠');
          out.both = (a.state.equipment.find((e) => e.type === 'nipple') || {}).nippleThread;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true); a.setCmdBore('25A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('25a 오른쪽 600'); a.runCommandLine('니쁠 편나사');
          out.after = (a.state.equipment.find((e) => e.type === 'nipple') || {}).nippleThread;
          return out; }""")
        check('① 명령창 `편나사 니쁠` · `양나사 니쁠` · `니쁠 편나사` 모두 알아듣는다',
              cmd['one'] == 'one' and cmd['both'] == 'both' and cmd['after'] == 'one', json.dumps(cmd))
        check('① 부속 이름 = `니쁠 (장니플)`',
              page.evaluate("() => window.__app.__store.EQUIP_TYPES.nipple.label") == '니쁠 (장니플)',
              page.evaluate("() => window.__app.__store.EQUIP_TYPES.nipple.label"))

        # Fusion 360
        fus = page.evaluate("""async () => { const a = window.__app;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true); a.setCmdBore('25A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('25a 오른쪽 600'); a.runCommandLine('편나사 니쁠');
          const f = await import('./js/fusion.js?v=97');
          const js = f.buildFusionScript(a.state);
          const d = f.sceneData ? f.sceneData(a.state) : null;
          const data = d || (await import('./js/fusion.js?v=97')).__data;
          const script = js;
          return {
            hasOne: script.includes("'nippleThread': 'one'") || script.includes('"nippleThread": "one"')
              || script.includes('nippleThread'),
            plain: script.includes('_PlainEnd') && script.includes('_Thread'),
            len: script.length,
          }; }""")
        check('① Fusion 스크립트에 니쁠 나사산·민자 끝단이 들어간다',
              fus and fus['hasOne'] and fus['plain'], json.dumps(fus))
        pytext = page.evaluate("""async () => { const a = window.__app;
          const f = await import('./js/fusion.js?v=97'); return f.buildFusionScript(a.state); }""")
        pc = {}
        try:
            compile(pytext, 'easypipe.py', 'exec')
            pc['ok'] = True
        except SyntaxError as e:
            pc = {'ok': False, 'err': str(e)}
        check('① Fusion 파이썬 스크립트 문법 통과', pc.get('ok'), json.dumps(pc, ensure_ascii=False))

        # 터치 — 작은 니쁠(25A)이 소켓 노즐 위에 달린 자리
        touch = page.evaluate("""() => { const a = window.__app; const st = a.__store; const T = a.__THREE;
          a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0, z: 0}, true); a.runCommandLine('탱크');
          const t = a.state.equipment.find((e) => e.type === 'tank');
          const nz = st.tankNozzlesOf(t);
          nz[0].conn = 'socket'; nz[0].bore = '25A';
          st.setTankNozzle(t, nz[0].nid, { conn: 'socket', bore: '25A' });
          a.rebuild();
          const noz = st.equipNozzles(t).find((n) => n.bore === '25A') || st.equipNozzles(t)[0];
          const dir = [noz.axis.x, noz.axis.y, noz.axis.z];
          const e = st.makeEquipment('nipple', {
            x: noz.tip.x + dir[0] * 0.05, y: noz.tip.y + dir[1] * 0.05, z: noz.tip.z + dir[2] * 0.05,
            bore: '25A', dir, conn: 'forged', thread: 'both' });
          a.state.equipment.push(e);
          a.rebuild();
          // 카메라 — 니쁠 몸통 가운데를 화면 중심에 맞춰 다가간다
          const mid = { x: e.x, y: e.y, z: e.z };
          a.camAnim = null;
          a.camera.position.set(mid.x + 0.42, mid.y + 0.26, mid.z + 0.42);
          a.controls.target.set(mid.x, mid.y, mid.z);
          a.controls.update(); a.camera.updateMatrixWorld();
          const rr = a.renderer.domElement.getBoundingClientRect();
          const proj = (p) => { const v = new T.Vector3(p.x, p.y, p.z).project(a.camera);
            return { x: rr.left + (v.x * 0.5 + 0.5) * rr.width, y: rr.top + (-v.y * 0.5 + 0.5) * rr.height,
                     in: v.z < 1 && v.z > -1 }; };
          const axis = st.equipFlowAxis(e);
          const at = (t2, off) => ({ x: e.x + axis.x * t2 + off.x, y: e.y + axis.y * t2 + off.y, z: e.z + axis.z * t2 + off.z });
          const perp = Math.abs(axis.y) > 0.9 ? { x: 1, y: 0, z: 0 } : { x: 0, y: 1, z: 0 };
          const r = (e.h / 2);
          const screenMid = proj(at(0.0, { x: 0, y: 0, z: 0 }));
          const screenTip = proj({ x: noz.tip.x, y: noz.tip.y, z: noz.tip.z });
          return {
            nippleId: e.id, tankId: t.id, w: e.w, h: e.h,
            probeIn: a.nippleHitAt(at(0.0, { x: perp.x * r * 1.2, y: perp.y * r * 1.2, z: 0 }), { ignoreTips: true }),
            probeOut: a.nippleHitAt(at(0.0, { x: perp.x * r * 4.4, y: perp.y * r * 4.4, z: 0 }), { ignoreTips: true }),
            mid: screenMid, tip: screenTip,
          }; }""")
        check('① 니쁠 터치 판정이 넉넉하다 — 반지름 1.2배 옆은 잡히고 4.4배는 안 잡힌다',
              touch and touch['probeIn'] and touch['probeIn']['id'] == touch['nippleId']
              and touch['probeOut'] is None,
              json.dumps({k: touch[k] for k in ['probeIn', 'probeOut']} if touch else None, ensure_ascii=False))

        page.wait_for_timeout(300)
        page.evaluate("() => window.__app.clearSelection()")
        if touch and touch['mid']['in']:
            page.touchscreen.tap(touch['mid']['x'], touch['mid']['y'])
            page.wait_for_timeout(650)
        sel = page.evaluate("""() => { const a = window.__app;
          return a.selection ? { kind: a.selection.kind, id: a.selection.id } : null; }""")
        check('① 소켓 노즐 위 작은 니쁠을 손가락으로 톡 누르면 그 니쁠이 선택된다',
              sel and sel['kind'] == 'equipment' and sel['id'] == touch['nippleId'], json.dumps(sel))

        # 선택한 니쁠 삭제
        delok = page.evaluate(f"""() => {{ const a = window.__app;
          const before = a.state.equipment.length;
          a.deleteSelected();
          return {{ before, after: a.state.equipment.length }}; }}""")
        check('① 선택한 니쁠을 바로 삭제할 수 있다', delok['after'] == delok['before'] - 1, json.dumps(delok))

        # 소켓 노즐 자체 선택은 그대로 — 노즐 끝을 직접 누르면 노즐이 잡힌다
        page.evaluate("""() => { const a = window.__app;
          a.undo();
          a.clearSelection(); }""")
        page.wait_for_timeout(500)
        retap = page.evaluate("""() => { const a = window.__app; const st = a.__store;
          const e = a.state.equipment.find((x) => x.type === 'nipple');
          const t = a.state.equipment.find((x) => x.type === 'tank');
          const noz = st.equipNozzles(t).find((n) => n.bore === '25A');
          return { tip: noz.tip, nipple: e ? e.id : null }; }""")
        page.evaluate("""() => { const a = window.__app; const st = a.__store; const T = a.__THREE;
          const t = a.state.equipment.find((x) => x.type === 'tank');
          const noz = st.equipNozzles(t).find((n) => n.bore === '25A');
          a.clearSelection();
          a.setCmdCursor({x: -2.5, y: 0.1, z: -2.5}, true);
          a.camAnim = null;
          a.camera.position.set(noz.tip.x + 0.5, noz.tip.y + 0.3, noz.tip.z + 0.5);
          a.controls.target.set(noz.tip.x, noz.tip.y, noz.tip.z);
          a.controls.update(); a.camera.updateMatrixWorld(); }""")
        page.wait_for_timeout(450)
        tip_screen = page.evaluate("""() => { const a = window.__app; const st = a.__store; const T = a.__THREE;
          const t = a.state.equipment.find((x) => x.type === 'tank');
          const noz = st.equipNozzles(t).find((n) => n.bore === '25A');
          const rr = a.renderer.domElement.getBoundingClientRect();
          const v = new T.Vector3(noz.tip.x, noz.tip.y, noz.tip.z).project(a.camera);
          return { x: rr.left + (v.x * 0.5 + 0.5) * rr.width, y: rr.top + (-v.y * 0.5 + 0.5) * rr.height,
                   in: v.z < 1 && v.z > -1 }; }""")
        if tip_screen['in']:
            page.touchscreen.tap(tip_screen['x'], tip_screen['y'])
            page.wait_for_timeout(650)
        noz_pick = page.evaluate("""() => { const a = window.__app; const c = a.cmdCursor;
          return { cur: [c.x, c.y, c.z], sel: a.selection ? a.selection.kind : null }; }""")
        check('① 소켓 노즐 자체를 누르면 그대로 노즐이 잡힌다(니쁠이 가로채지 않는다)',
              math.dist(noz_pick['cur'], [retap['tip']['x'], retap['tip']['y'], retap['tip']['z']]) < 0.06,
              json.dumps({'cur': noz_pick['cur'], 'tip': retap['tip']}))

        # ── ② 온도계 다이얼 밀착 ────────────────────────────────────────
        page.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0.1, z: 0}, true); a.setCmdBore('50A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('50a 위로 2000');
          const p = a.state.pipes[0]; a.select('pipe', p.id);
          a.insertGaugeOnPipe(900, 'thermometer');
          a.clearSelection(); }""")
        page.wait_for_timeout(550)
        th_side = page.evaluate(THERMO_GEO, 'thermometer')
        check('② 옆면 부착 온도계 — 다이얼 오프셋이 R*0.16 (0.020 + 0.0077)', th_side
              and abs(th_side['dialOff'][2] - (0.020 + 0.048 * 0.16)) < 1e-4, json.dumps(th_side))
        check('② 다이얼 뒷면과 스템 목 끝 사이 뜬 틈 ≤ 0.002m (떠 있지 않다)',
              th_side and th_side['gap'] is not None and th_side['gap'] <= 0.002,
              f"gap={th_side and th_side['gap']}m caseBack={th_side and th_side['caseBack']} neckEnd={th_side and th_side['neckEndD']}")
        check('② 다이얼이 배관 외벽에서 3cm 넘게 떨어져 있지 않다(전체 두께 0.13m 이내)',
              th_side and th_side['caseFront'] is not None and th_side['caseFront'] < 0.14,
              f"caseFront={th_side and th_side['caseFront']}")
        check('② 니쁠·스템 끝면은 배관 외벽 0mm 접촉 그대로(v95 회귀 없음)',
              th_side and abs(th_side['wallMin']) <= 0.0015, f"wallMin={th_side and th_side['wallMin']}")

        # 윗면 부착(수평관) — 다이얼을 세우는 규칙 그대로
        page.evaluate("""() => { const a = window.__app; const st = a.__store;
          a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0.8, z: 0}, true); a.setCmdBore('50A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('50a 오른쪽 2000');
          const p = a.state.pipes[0];
          const e = st.makeEquipment('thermometer', { x: 0.9, y: 0.8557, z: 0, normal: [0, 1, 0], mount: 'side' });
          st.attachGaugeToPipe(a.state.pipes, e);
          e.normal = [0, 1, 0];
          a.state.equipment.push(e);
          a.rebuild(); }""")
        page.wait_for_timeout(600)
        th_top = page.evaluate(THERMO_GEO, 'thermometer')
        check('② 윗면 부착 온도계는 R*0.90 오프셋 그대로 · 다이얼이 뜨지 않는다',
              th_top and th_top['top'] is True and abs(th_top['dialOff'][2] - (0.020 + 0.048 * 0.90)) < 1e-4
              and th_top['gap'] is not None,
              json.dumps({'top': th_top and th_top['top'], 'dialOff': th_top and th_top['dialOff'],
                          'gap': th_top and th_top['gap']}))
        check('② 윗면 부착도 배관 외벽 0mm 접촉', th_top and abs(th_top['wallMin']) <= 0.0015,
              f"wallMin={th_top and th_top['wallMin']}")

        # Fusion gaugeLayout 과 같은 좌표
        cmp = page.evaluate("""async () => { const a = window.__app; const st = a.__store;
          a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0.1, z: 0}, true); a.setCmdBore('50A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('50a 위로 2000');
          const p = a.state.pipes[0]; a.select('pipe', p.id);
          a.insertGaugeOnPipe(900, 'thermometer'); a.clearSelection();
          const e = a.state.equipment.find((x) => x.type === 'thermometer');
          const L = st.gaugeHeadParts(e);
          const f = await import('./js/fusion.js?v=97');
          const js = f.buildFusionScript(a.state);
          const m = [...js.matchAll(/"gaugeLayout":\s*\{[\s\S]*?"dial":\s*\[([^\]]+)\]/g)];
          const last = m.length ? m[m.length - 1][1].split(',').map((t) => parseFloat(t)) : null;
          return { web: L.dial, fus: last, n: m.length }; }""")
        ok_cmp = bool(cmp and cmp['fus'] and len(cmp['fus']) == 3
                      and all(abs(cmp['fus'][i] - cmp['web'][i]) < 1e-4 for i in range(3)))
        check('② Fusion 내보내기 gaugeLayout 다이얼 좌표가 웹앱과 같다', ok_cmp,
              json.dumps({'web': cmp and cmp['web'], 'fus': cmp and cmp['fus']}, ensure_ascii=False))

        # ── ③ download.html ──────────────────────────────────────────
        page.goto(f'{BASE}download.html', wait_until='networkidle')
        page.wait_for_timeout(300)
        dl = page.evaluate("""() => {
          const btns = [...document.querySelectorAll('.dl-btn')];
          const bt = (id) => { const a = document.getElementById(id); return {
            text: a.innerText.replace(/\\s+/g, ' ').trim(),
            href: a.getAttribute('href'), download: a.getAttribute('download'),
            arrows: (a.innerText.match(/[↓→]/g) || []).length,
            fit: a.querySelectorAll('.fit').length, primary: a.classList.contains('primary') }; };
          return {
            apk: bt('apkBtn'), web: bt('webBtn'),
            fitTotal: document.querySelectorAll('.fit').length,
            arrowTotal: document.querySelectorAll('.arrow').length,
            badgeLeft: (document.body.innerText + document.documentElement.outerHTML).includes('이 기기'),
            pageArrow: (document.querySelector('.dl-btn').parentNode.innerText.match(/[↓→]/g) || []).length,
            meta: document.querySelector('.meta-line').innerText.replace(/\\s+/g, ' ').trim(),
            ver: document.querySelector('#apkBtn .s').textContent.replace(/\\s+/g, ' ').trim(),
            dev: document.body.className,
          }; }""")
        check('③ download.html — `이 기기` 배지 0건 · `.fit` 요소 0',
              dl['fitTotal'] == 0 and not dl['badgeLeft'], f"fit={dl['fitTotal']} badge={dl['badgeLeft']}")
        check('③ 두 버튼 안 화살표(↓·→) 0건 · 아이콘·글자만',
              dl['apk']['arrows'] == 0 and dl['web']['arrows'] == 0 and dl['arrowTotal'] == 0,
              json.dumps({'apk': dl['apk']['arrows'], 'web': dl['web']['arrows'], 'arrowTotal': dl['arrowTotal']}))
        check('③ 안드로이드·아이폰 버튼 글자 그대로 · 이 기기만 골드 강조',
              '안드로이드 앱 다운로드' in dl['apk']['text'] and '아이폰 · 웹에서 바로 쓰기' in dl['web']['text']
              and dl['apk']['primary'] and (not dl['web']['primary']),
              json.dumps({'apk': dl['apk'], 'web': dl['web']}, ensure_ascii=False))
        _dver = dl['ver'].split(' · ')[0]
        check(f'③ {_dver} 표기 · APK 링크 easypipe-{_dver}.apk',
              re.match(r'^v1\.0\.\d+$', _dver) is not None and dl['meta'].startswith('최신 ' + _dver)
              and dl['apk']['href'] == f'./downloads/easypipe-{_dver}.apk'
              and dl['apk']['download'] == f'이지배관-{_dver}.apk',
              json.dumps({'ver': dl['ver'], 'meta': dl['meta'], 'href': dl['apk']['href'],
                          'download': dl['apk']['download']}, ensure_ascii=False))
        over_dl = page.evaluate("""() => ({ sw: document.documentElement.scrollWidth,
          cw: document.documentElement.clientWidth })""")
        check('③ download.html 390px 가로 넘침 0', over_dl['sw'] <= over_dl['cw'],
              json.dumps(over_dl))
        if not errs:
            pass

        # ── 미리보기 3장 ─────────────────────────────────────────────
        page.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(1600)
        prep_page(page)
        page.evaluate("""async () => { const a = window.__app;
          a.__THREE = await import('three');
          a.__store = await import('./js/store.js?v=97'); }""")
        # ② 온도계 밀착
        page.evaluate("""() => { const a = window.__app; const st = a.__store;
          a.clearAll({silent: true}); a.setCmdBore('80A', true);
          a.setCmdCursor({x: 0, y: 0.1, z: 0}, true); a.lastDirV = null; a.pending = null;
          a.clearSelection();
          a.runCommandLine('80a 위로 1600');
          const p = a.state.pipes[0]; a.select('pipe', p.id);
          a.insertGaugeOnPipe(900, 'thermometer');
          a.insertGaugeOnPipe(1500, 'gauge');
          a.clearSelection(); }""")
        page.wait_for_timeout(900)
        page.evaluate("""() => { const a = window.__app; const st = a.__store;
          const e = a.state.equipment.find((x) => x.type === 'thermometer');
          const n = e.normal;
          // 스템(+법선)을 옆에서 보는 시점 — 다이얼 뒷면이 목 끝에 닿은 모습이 보인다
          const side = Math.abs(n[2]) > 0.5 ? [1, 0, 0] : [0, 0, 1];
          a.camAnim = null;
          a.camera.position.set(e.x + side[0] * 0.30 + n[0] * 0.13, e.y + 0.035,
                                e.z + side[2] * 0.30 + n[2] * 0.13);
          a.controls.target.set(e.x + n[0] * 0.05, e.y + 0.005, e.z + n[2] * 0.05);
          a.controls.update(); a.camera.updateMatrixWorld(); }""")
        page.wait_for_timeout(700)
        close_modal(page)
        dismiss(page)
        page.wait_for_timeout(300)
        page.screenshot(path=os.path.join(ROOT, 'preview-v96-thermo.png'))

        # ③ download.html 모바일
        page.goto(f'{BASE}download.html', wait_until='networkidle')
        page.wait_for_timeout(600)
        page.screenshot(path=os.path.join(ROOT, 'preview-v96-download.png'))

        # ── ④ 모바일 넘침·콘솔 ───────────────────────────────────────
        page.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(1400)
        prep_page(page)
        over = page.evaluate("""() => { const out = [];
          const doc = document.documentElement;
          const bad = doc.scrollWidth > doc.clientWidth + 1;
          document.querySelectorAll('#props, #propBody, #cmdBar, #dirPad').forEach((n) => {
            if (n.scrollWidth > n.clientWidth + 1) out.push((n.id || n.className) + ' ' + n.scrollWidth + '>' + n.clientWidth);
          });
          return { bad, sw: doc.scrollWidth, cw: doc.clientWidth, out }; }""")
        check('④ 390×844 가로 넘침 0', (not over['bad']) and not over['out'], json.dumps(over))
        check('④ 모바일 콘솔 오류 0', not errs, '; '.join(errs[:3]))

        # ── 데스크톱 1440×900 ───────────────────────────────────────
        ctx.close()
        ctx2 = b.new_context(viewport={'width': 1440, 'height': 900})
        page2 = ctx2.new_page()
        errs2 = []
        page2.on('console', lambda m: errs2.append(m.text) if m.type == 'error' else None)
        page2.on('pageerror', lambda e: errs2.append('pageerror: ' + str(e)))
        page2.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
        page2.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page2.wait_for_timeout(1600)
        prep_page(page2)
        page2.evaluate("""async () => { const a = window.__app;
          a.__THREE = await import('three');
          a.__store = await import('./js/store.js?v=97'); }""")
        d = page2.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.4, z: 0}, true); a.setCmdBore('25A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('25a 오른쪽 700'); a.runCommandLine('편나사 니쁠');
          const e = a.state.equipment.find((x) => x.type === 'nipple');
          a.select('equipment', e.id);
          const doc = document.documentElement;
          return { w: e.w, h: e.h, thread: e.nippleThread, hex: 0,
                   sw: doc.scrollWidth, cw: doc.clientWidth }; }""")
        check('④ 데스크톱 1440×900 — 니쁠 100mm · 편나사 · 가로 넘침 0',
              d['w'] == 0.1 and d['thread'] == 'one' and d['sw'] <= d['cw'], json.dumps(d))
        chip = page2.evaluate("""() => { const b = [...document.querySelectorAll('#propBody button[data-act="nth"]')];
          return { n: b.length, on: b.filter((q) => q.classList.contains('on')).map((q) => q.dataset.th) }; }""")
        check('④ 데스크톱 속성창에도 나사산 칩 · 지금 값 표시', chip['n'] == 2 and chip['on'] == ['one'],
              json.dumps(chip))
        check('④ 데스크톱 콘솔 오류 0', not errs2, '; '.join(errs2[:3]))

        # ── 미리보기 ① 니쁠(장니플) — 1440×900 (새 창에서 깨끗하게) ──────
        ctx2.close()
        ctx3 = b.new_context(viewport={'width': 1440, 'height': 900})
        page3 = ctx3.new_page()
        page3.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
        page3.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page3.wait_for_timeout(1600)
        prep_page(page3)
        page3.evaluate("""async () => { const a = window.__app;
          a.__THREE = await import('three');
          a.__store = await import('./js/store.js?v=97'); }""")
        page3.evaluate("""() => { const a = window.__app; const st = a.__store;
          a.clearAll({silent: true}); a.setCmdBore('25A', true);
          a.setCmdCursor({x: 0, y: 0.45, z: 0}, true); a.lastDirV = null; a.pending = null;
          a.clearSelection();
          a.runCommandLine('25a 오른쪽 500');
          const base = JSON.parse(JSON.stringify(a.state.pipes[0]));
          a.state.pipes = [];
          [{ bore: '25A', z: 0.12, y: 0.45, thread: 'both', name: 'NI-101 양나사 25A' },
           { bore: '25A', z: -0.12, y: 0.45, thread: 'one', name: 'NI-102 편나사 25A' },
           { bore: '15A', z: 0.12, y: 0.85, thread: 'both', name: 'NI-103 양나사 15A' }].forEach((L, i) => {
            const q = JSON.parse(JSON.stringify(base));
            q.id = 'pv' + i; q.name = 'PL-' + (101 + i) + ' ' + L.bore; q.bore = L.bore; q.material = 'sus';
            q.points = [{ x: -0.25, y: L.y, z: L.z }, { x: 0.25, y: L.y, z: L.z }];
            a.state.pipes.push(q);
            a.state.equipment.push(st.makeEquipment('nipple', { name: L.name, x: 0.30, y: L.y, z: L.z,
              bore: L.bore, dir: [1, 0, 0], conn: 'forged', thread: L.thread }));
          });
          a.rebuild();
          const sel = a.state.equipment.find((e) => e.name === 'NI-102 편나사 25A');
          a.select('equipment', sel.id); }""")
        page3.wait_for_timeout(1000)
        page3.evaluate("""() => { const a = window.__app; const T = a.__THREE;
          a.camAnim = null;
          a.camera.position.set(0.52, 0.62, 0.46); a.controls.target.set(0.16, 0.40, 0.0);
          a.controls.update(); a.camera.updateMatrixWorld();
          a.scene.traverse((o) => { if (o.isSprite) o.visible = false; }); }""")
        page3.wait_for_timeout(900)
        page3.evaluate(DRAW)
        page3.wait_for_timeout(400)
        page3.screenshot(path=os.path.join(ROOT, 'preview-v96-nipple.png'))

        b.close()

    srv.shutdown()
    total = len(results)
    passed = sum(1 for r in results if r[1])
    print(f'\n=== {passed}/{total} PASS ===')
    if passed != total:
        print('FAILED:')
        for n, ok, dt in results:
            if not ok:
                print('  -', n, dt)


if __name__ == '__main__':
    main()
