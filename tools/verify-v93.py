#!/usr/bin/env python3
"""v93 검증 — 이지배관 v1.0.5 (9가지) · Playwright 실브라우저.

 ① 📐 피팅값 자동계산 기본값 OFF (첫 실행·초기화, 저장값이 'on'일 때만 ON)
 ② 🎓 튜토리얼 3·5·6·7·8단계 — 씬 어딘가에 있으면 ✓가 아니라 **실제 접합면에 이어 붙었을 때만** ✓
 ③ ◜ 조이스틱 45° ON + 명령창 `엘보` → 45° 엘보(위·아래·수평 반영), `90도 엘보`는 90°
 ④ ✂️ 배관 속성창 세 버튼(📍·🔁·✂️)이 모바일에서 잘리지 않는다
 ⑤ ◐ `중간에 끼워넣기`에 압력계 — 배관을 자르지 않고 외벽에 니쁠로 부착
 ⑥ 🎯 노즐 선택 시 화면 중심이 장비 몸통이 아니라 그 노즐 끝
 ⑦ 🔩 배관이 물린 노즐도 개별 선택 + 노즐 연결 타입 플랜지/소켓(니쁠)
 ⑧ ⊗ 150A 등 버터플라이 몸체가 플랜지 판보다 작다(볼트원 안쪽) + ◎ 겹친 플랜지 단독 선택
 ⑨ ✂️ 끼워넣기 — 전체 길이 유지(줄이기) / 부품 길이만큼 늘리기(뒤로 밀기) 선택, 실행취소 1회
"""
import functools
import http.server
import json
import os
import re
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8797
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = '95'
LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
results = []
T0 = [0.0]


def check(name, ok, detail=''):
    import time
    if not T0[0]:
        T0[0] = time.time()
    results.append((name, bool(ok), detail))
    print(f'[{time.time() - T0[0]:6.1f}s] ' + ('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


# ── 페이지 안에서 쓰는 조각들 ───────────────────────────────────────────
STEP_MARKS = '''() => {
  const a = window.__app;
  const out = [];
  for (let i = 0; i < 8; i += 1) {
    a.tutorialGo(i);
    const m = document.querySelector('#tutMark');
    out.push(!!m && !m.hidden);
  }
  return out;
}'''

ELBOW_INFO = '''() => {
  const a = window.__app;
  const e = a.state.equipment.filter((x) => x.type === 'elbow' || x.type === 'elbow45').pop();
  return e ? { type: e.type, outDir: e.outDir, inDir: e.inDir } : null;
}'''

PIPE_ACTIONS = '''() => {
  const p = document.querySelector('#props');
  const pr = p.getBoundingClientRect();
  const btns = [...p.querySelectorAll('.pipe-actions .btn')].map((b) => {
    const r = b.getBoundingClientRect();
    return { text: b.textContent.trim(), left: Math.round(r.left), right: Math.round(r.right),
             top: Math.round(r.top), h: Math.round(r.height) };
  });
  const body = document.querySelector('#propBody');
  return { left: Math.round(pr.left), right: Math.round(pr.right),
           sw: p.scrollWidth, cw: p.clientWidth,
           bodySw: body.scrollWidth, bodyCw: body.clientWidth,
           winW: window.innerWidth, btns };
}'''

NOZ_SCREEN = '''(which) => {
  const a = window.__app;
  const hx = a.state.equipment.find((e) => e.type === 'hx');
  if (!hx) return null;
  const list = a.__equipNozzles ? a.__equipNozzles(hx) : null;
  const nz = (list || []).find((n) => n.dir === which);
  if (!nz) return null;
  const THREE = a.__THREE;
  const r = a.renderer.domElement.getBoundingClientRect();
  const v = new THREE.Vector3(nz.tip.x, nz.tip.y, nz.tip.z).project(a.camera);
  return {
    x: r.left + (v.x * 0.5 + 0.5) * r.width,
    y: r.top + (-v.y * 0.5 + 0.5) * r.height,
    tip: [nz.tip.x, nz.tip.y, nz.tip.z], nid: nz.nid,
  };
}'''

NOZ_VIEW = '''(nid) => {
  const a = window.__app;
  const hx = a.state.equipment.find((e) => e.type === 'hx');
  if (!hx) return null;
  const THREE = a.__THREE;
  const list = a.__equipNozzles ? a.__equipNozzles(hx) : [];
  const nz = list.find((n) => n.nid === nid) || list[0];
  const band = a.visibleBand();
  const r = a.renderer.domElement.getBoundingClientRect();
  const v = new THREE.Vector3(nz.tip.x, nz.tip.y, nz.tip.z).project(a.camera);
  const sx = r.left + (v.x * 0.5 + 0.5) * r.width;
  const sy = r.top + (-v.y * 0.5 + 0.5) * r.height;
  const c = a.cmdCursor;
  return {
    sx: Math.round(sx), sy: Math.round(sy),
    bandTop: band ? Math.round(band.top) : null, bandBottom: band ? Math.round(band.bottom) : null,
    inCanvas: sx > r.left && sx < r.right && sy > r.top && sy < r.bottom,
    inBand: !!band && sy > band.top + 8 && sy < band.bottom - 8,
    cursorDist: Math.hypot(c.x - nz.tip.x, c.y - nz.tip.y, c.z - nz.tip.z),
    propsHidden: document.querySelector('#props').hidden,
    camAnim: !!a.camAnim,
  };
}'''

NOZ_MESH = '''() => {
  const a = window.__app;
  const hx = a.state.equipment.find((e) => e.type === 'hx');
  const THREE = a.__THREE;
  const nz = a.__equipNozzles(hx)[0];
  const obj = a.findObject({ kind: 'equipment', id: hx.id });
    const axis = new THREE.Vector3(nz.axis.x, nz.axis.y, nz.axis.z);
  axis.normalize();
  const base = new THREE.Vector3(nz.base.x, nz.base.y, nz.base.z);
  let plates = 0;       // 끝면에 앉은 플랜지 판
  let tipParts = 0;     // 끝면에 앉은 부품(판·보스·칼라)
  let plateR = 0;
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const box = new THREE.Box3().setFromObject(o);
    const c = box.getCenter(new THREE.Vector3());
    const v = c.clone().sub(base);
    const along = v.dot(axis);
    if (along < nz.len - 0.08 || along > nz.len + 0.03) return;
    if (v.addScaledVector(axis, -along).length() > 0.02) return;
    tipParts += 1;
    if (o.userData && o.userData.flange) { plates += 1; plateR = +(o.userData.flange.R || 0).toFixed(3); }
  });
  return { plates, tipParts, plateR, conn: nz.conn || 'flange', len: nz.len, r: nz.r };
}'''

BF_INFO = '''(bore) => {
  const a = window.__app;
  const e = a.state.equipment.find((x) => x.type === 'bfly');
  if (!e) return null;
  const obj = a.findObject({ kind: 'equipment', id: e.id });
  const THREE = a.__THREE;
  let bodyR = 0;
  let plateR = 0;
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const box = new THREE.Box3().setFromObject(o);
    const c = box.getCenter(new THREE.Vector3());
    if (!(box.min.y < e.y && box.max.y > e.y && box.min.z < e.z && box.max.z > e.z)) return;
    if (box.max.x - box.min.x < 0.002) return;
    const r = Math.max(Math.abs(box.max.y - e.y), Math.abs(box.min.y - e.y),
      Math.abs(box.max.z - e.z), Math.abs(box.min.z - e.z));
    if (Math.abs(c.x - e.x) < 0.02) bodyR = Math.max(bodyR, r);
    else plateR = Math.max(plateR, r);
  });
  return { bore: e.bore, w: +e.w.toFixed(3), d: +e.d.toFixed(3),
           bodyR: +bodyR.toFixed(3), plateR: +plateR.toFixed(3) };
}'''

FL_PICK_JS = '''() => {
  const a = window.__app;
  const fl = a.state.equipment.find((e) => e.type === 'flange');
  const v = a.state.equipment.find((e) => e.type === 'valve');
  const THREE = a.__THREE;
  const r = a.renderer.domElement.getBoundingClientRect();
  // 플랜지 판 안쪽(볼트 구멍을 피한 반경 70mm) — 밸브 판과 겹친 그 자리
  const p = new THREE.Vector3(fl.x, fl.y + 0.10, fl.z).project(a.camera);
  return { flId: fl.id, valveId: v.id,
    x: r.left + (p.x * 0.5 + 0.5) * r.width, y: r.top + (-p.y * 0.5 + 0.5) * r.height };
}'''

INSERT_CHOICE = '''() => {
  const m = document.querySelector('#modalBody');
  return {
    open: !document.querySelector('#modalRoot').hidden,
    modes: [...document.querySelectorAll('#modalBody [data-insmode]')].map((b) => b.dataset.insmode),
    gaugeChip: !!document.querySelector('#modalBody [data-ins="gauge"]'),
    text: m ? m.innerText.slice(0, 400) : '',
  };
}'''

SCENE = '''() => {
  const a = window.__app;
  const len = (p) => {
    let s = 0;
    for (let i = 1; i < p.points.length; i += 1) {
      s += Math.hypot(p.points[i].x - p.points[i-1].x, p.points[i].y - p.points[i-1].y, p.points[i].z - p.points[i-1].z);
    }
    return s;
  };
  return {
    pipes: a.state.pipes.map((p) => ({ id: p.id, len: +len(p).toFixed(3), n: p.points.length,
      a: [p.points[0].x, p.points[0].y, p.points[0].z], b: [p.points[p.points.length-1].x, p.points[p.points.length-1].y, p.points[p.points.length-1].z] })),
    equip: a.state.equipment.map((e) => ({ id: e.id, type: e.type, x: +e.x.toFixed(3), y: +e.y.toFixed(3), z: +e.z.toFixed(3) })),
  };
}'''


def dismiss(page, rounds=3):
    for _ in range(rounds):
        if page.evaluate("() => !document.querySelector('#modalRoot').hidden"):
            page.evaluate("""() => { const btns = [...document.querySelectorAll('#modalActions button')];
              const x = btns.find((q) => /건너뛰기|나중에/.test(q.textContent)) || btns[0]; if (x) x.click(); }""")
            page.wait_for_timeout(300)
        else:
            return


def run(page, cmd, wait=200):
    """명령 실행 — '실행' 버튼과 같은 경로(runCommandLine)로 빠르게."""
    page.evaluate("(c) => window.__app.runCommandLine(c)", cmd)
    page.wait_for_timeout(wait)


def type_run(page, cmd, wait=400):
    """실제로 명령창에 타이핑하고 [실행]을 누른다 (UI 경로 확인용)."""
    page.fill('#cmdInput', cmd)
    page.click('#cmdRun')
    page.wait_for_timeout(wait)


def fresh(page):
    page.evaluate("""() => { const a = window.__app; a.clearAll({silent: true});
      a.setCmdCursor({x: 0, y: 0.6, z: 0}, true); a.setCmdBore('100A', true); }""")
    page.wait_for_timeout(250)


def zoom(page, x, y, z, d=3.0):
    """카메라를 그 점 가까이로 — 사용자가 확대해 보고 만지는 상황을 만든다."""
    page.evaluate("""(p) => {
      const a = window.__app;
      a.camera.position.set(p.x + p.d * 0.55, p.y + p.d * 0.45, p.z + p.d * 0.7);
      a.controls.target.set(p.x, p.y, p.z);
      a.controls.update();
      a.camera.updateMatrixWorld();
    }""", {'x': x, 'y': y, 'z': z, 'd': d})
    page.wait_for_timeout(300)


def main():
    handler = functools.partial(Handler, directory=ROOT)
    srv = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    with sync_playwright() as p:
        b = p.chromium.launch()
        # ── 모바일 390×844 ─────────────────────────────────────────────
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True)
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(900)
        page.evaluate("""async () => {
          const a = window.__app;
          a.__THREE = await import('three');
          const st = await import('./js/store.js?v=95');
          a.__equipNozzles = st.equipNozzles;
        }""")
        dismiss(page)

        # ── 캐시 버스터 ────────────────────────────────────────────────
        # 캐시 버스터 — 특정 번호에 묶지 않고 "CSS·JS가 같은 번호"인지로 본다(배포마다 올라간다).
        vtag = page.evaluate("""() => {
          const l = document.querySelector('link[href*="style.css?v="]');
          const sc = document.querySelector('script[src*="main.js?v="]');
          return { cv: l ? l.getAttribute('href').split('v=')[1] : null,
                   jv: sc ? sc.getAttribute('src').split('v=')[1] : null };
        }""")
        check('캐시 버스터 — CSS·JS 같은 ?v=', bool(vtag['cv']) and vtag['cv'] == vtag['jv'], json.dumps(vtag))

        # ── ① fitAuto 기본 OFF ────────────────────────────────────────
        fa = page.evaluate("""() => ({ on: window.__app.fitAuto,
          ls: localStorage.getItem('smilePiping3D.fitAuto'),
          btn: (document.querySelector('#btnFitAuto') || {}).textContent || '',
          sw: (document.querySelector('#fitAutoSwitch') || {}).checked })""")
        check('① 첫 실행 — 피팅값 자동계산 기본 OFF', fa['on'] is False and fa['ls'] is None,
              json.dumps(fa, ensure_ascii=False))
        check('① 버튼·스위치도 OFF로 표시', 'OFF' in fa['btn'] and fa['sw'] is False, fa['btn'])
        page.screenshot(path=os.path.join(ROOT, 'preview-v93-fitauto.png'))
        page.evaluate("() => window.__app.setFitAuto(true, true)")
        page.wait_for_timeout(200)
        on_ls = page.evaluate("() => localStorage.getItem('smilePiping3D.fitAuto')")
        page.reload(wait_until='domcontentloaded')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(700)
        page.evaluate("""async () => { const a = window.__app;
          a.__THREE = await import('three');
          const st = await import('./js/store.js?v=95'); a.__equipNozzles = st.equipNozzles; }""")
        dismiss(page)
        kept = page.evaluate("() => window.__app.fitAuto")
        page.evaluate("() => window.__app.setFitAuto(false, true)")
        page.wait_for_timeout(150)
        page.reload(wait_until='domcontentloaded')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(700)
        page.evaluate("""async () => { const a = window.__app;
          a.__THREE = await import('three');
          const st = await import('./js/store.js?v=95'); a.__equipNozzles = st.equipNozzles; }""")
        dismiss(page)
        off_kept = page.evaluate("() => window.__app.fitAuto")
        check('① 사용자가 켠 값(on)은 기억한다', on_ls == 'on' and kept is True, f'ls={on_ls} kept={kept}')
        check('① 다시 끄면(off) 새로 열어도 OFF', off_kept is False, f'off={off_kept}')
        # 새도면(초기화)해도 OFF 유지
        page.evaluate("() => window.__app.clearAll({ silent: true })")
        page.wait_for_timeout(200)
        check('① 새 도면(초기화) 뒤에도 OFF', page.evaluate("() => window.__app.fitAuto") is False)

        # ── ② 튜토리얼 — 실제 연결 검사 ───────────────────────────────
        page.evaluate('() => window.__app.startTutorial()')
        page.wait_for_timeout(300)
        fresh(page)
        type_run(page, '펌프', 700)
        # (부정) 흡입 노즐과 무관한 곳에 스트레이너
        page.evaluate("() => { const a = window.__app; a.setCmdCursor({x: 3.5, y: 0.6, z: 3.5}, true); a.lastDirV = null; }")
        page.wait_for_timeout(200)
        run(page, '스트레이너', 600)
        neg3 = page.evaluate("""() => { const a = window.__app; a.tutorialGo(2);
          const m = document.querySelector('#tutMark'); return !!m && !m.hidden; }""")
        check('② 스트레이너가 흡입 노즐에 안 붙었으면 3단계 ✓ 아님', neg3 is False)
        # 노즐을 잡으면 2단계 ✓
        page.evaluate("""() => { const a = window.__app;
          const p = a.state.equipment.find((e) => e.type === 'pump');
          a.select('equipment', p.id); a.nozContinue('in'); }""")
        page.wait_for_timeout(400)
        ok2 = page.evaluate("""() => { const a = window.__app; a.tutorialGo(1);
          const m = document.querySelector('#tutMark'); return !!m && !m.hidden; }""")
        check('② 흡입(IN) 노즐을 잡으면 2단계 ✓', ok2 is True)
        # (부정) 밸브·플랜지·1000·엘보·500을 엉뚱한 곳에
        page.evaluate("() => { const a = window.__app; a.setCmdCursor({x: -4, y: 2.2, z: -4}, true); a.lastDirV = null; }")
        page.wait_for_timeout(200)
        for cmd in ['게이트밸브', '플랜지', '1000', '엘보 왼쪽', '500']:
            run(page, cmd, 380)
        neg = page.evaluate("""() => { const a = window.__app; const out = [];
          for (const i of [4, 5, 6, 7]) { a.tutorialGo(i);
            const m = document.querySelector('#tutMark'); out.push(!!m && !m.hidden); }
          return out; }""")
        check('② 1000·엘보·500이 엉뚱한 곳에 있으면 5·6·7·8단계 ✓ 아님', not any(neg), str(neg))
        # (긍정) 올바른 순서로 8단계
        fresh(page)
        run(page, '펌프', 600)
        page.evaluate("""() => { const a = window.__app;
          const p = a.state.equipment.find((e) => e.type === 'pump');
          a.select('equipment', p.id); a.nozContinue('in'); }""")
        page.wait_for_timeout(350)
        for cmd, wait in [('스트레이너', 450), ('게이트밸브', 300), ('플랜지', 300),
                          ('1000', 300), ('엘보 왼쪽', 350), ('500', 400)]:
            run(page, cmd, wait)
        # 4단계 — 스트레이너를 골라 3축 회전 ⟳ +45°
        page.evaluate("""() => { const a = window.__app;
          const y = a.state.equipment.find((e) => e.type === 'yvalve');
          a.select('equipment', y.id); }""")
        page.wait_for_timeout(500)
        dbg = page.evaluate("""() => { const a = window.__app; const s = a.getSelectedSpec();
          return { sel: s && s.type, hidden: document.querySelector('#props').hidden,
            n: document.querySelectorAll('#props [data-act=\"rot3\"]').length }; }""")
        print('dbg-before-rot', json.dumps(dbg, ensure_ascii=False))
        page.evaluate("""() => { const b = document.querySelector('#props [data-act=\"rot3\"][data-k=\"roll\"][data-d=\"45\"]'); if (b) b.click(); }""")
        page.wait_for_timeout(450)
        dbg2 = page.evaluate("""() => { const a = window.__app;
          const y = a.state.equipment.find((e) => e.type === 'yvalve');
          return { roll: y.roll, yaw: y.yaw, pitch: y.pitch }; }""")
        print('dbg-after-rot', json.dumps(dbg2, ensure_ascii=False))
        marks = page.evaluate(STEP_MARKS)
        print('steps', marks)
        check('② 올바른 순서로 그리면 3~8단계 모두 ✓', all(marks[2:]), str(marks))
        check('② 1단계(펌프) ✓', marks[0] is True)
        page.evaluate('() => window.__app.tutorialGo(7)')
        page.wait_for_timeout(200)
        page.screenshot(path=os.path.join(ROOT, 'preview-v93-tutorial.png'))
        # 자동 시연
        fresh(page)
        page.evaluate('() => { const a = window.__app; a.startTutorial(); }')
        page.wait_for_timeout(300)
        page.evaluate('() => window.__app.tutorialDemo()')
        page.wait_for_timeout(12000)
        demo_marks = page.evaluate(STEP_MARKS)
        print('demo steps', demo_marks)
        check('② 자동 시연 — 1·3~8단계 통과', all(demo_marks[i] for i in [0, 2, 3, 4, 5, 6, 7]), str(demo_marks))
        demo_scene = page.evaluate(SCENE)
        check('② 자동 시연 결과 — 펌프·스트레이너·밸브·플랜지·엘보 + 배관 2개',
              len(demo_scene['pipes']) == 2
              and sorted(x['type'] for x in demo_scene['equip']) == ['elbow', 'flange', 'pump', 'valve', 'yvalve'],
              json.dumps([x['type'] for x in demo_scene['equip']]))
        page.evaluate('() => window.__app.closeTutorial()')

        # ── ③ 45° 조이스틱 + 명령창 '엘보' ────────────────────────────
        for mode, expect in [('up', [0.707, 0.707, 0.0]), ('down', [0.707, -0.707, 0.0]), ('xz', [0.707, 0.0, 0.707])]:
            fresh(page)
            page.evaluate(f'() => window.__app.setDiagMode("{mode}")')
            run(page, '오른쪽 1000', 300)
            page.evaluate(f'() => window.__app.setDiagMode("{mode}")')
            run(page, '엘보', 420)
            info = page.evaluate(ELBOW_INFO)
            ok = info and info['type'] == 'elbow45' and all(
                abs((info['outDir'][i] or 0) - expect[i]) < 0.06 for i in range(3))
            check(f'③ 45°({mode}) 모드에서 `엘보` → 45° 엘보 · 방향 {expect}', ok, json.dumps(info, ensure_ascii=False))
            if mode == 'up':
                page.screenshot(path=os.path.join(ROOT, 'preview-v93-elbow45.png'))
        # 45° 조이스틱 + 조이스틱 방향(오른쪽) 고른 뒤 엘보
        #  v128(2026-12-17 사용자 제보 `34597`) — 45° 모드에서 **수평 방향(←·→·앞·뒤)을 고르고**
        #  45° 엘보를 놓으면 위로 들리지 않고 **바닥면 45°** 로 꺾인다(예전엔 늘 위로 솟았다).
        fresh(page)
        page.evaluate("""() => { const a = window.__app; a.setDiagMode('up');
          a.pending = a.dirPending('x', 1); a.highlightPad(); }""")
        run(page, '오른쪽 1000', 300)
        page.evaluate("""() => { const a = window.__app; a.setDiagMode('up');
          a.pending = a.dirPending('x', 1); a.highlightPad(); }""")
        run(page, '엘보', 420)
        info = page.evaluate(ELBOW_INFO)
        ok = (info and info['type'] == 'elbow45' and abs(info['outDir'][1] or 0) < 0.02
              and abs(abs(info['outDir'][0] or 0) - 0.707) < 0.02
              and abs(abs(info['outDir'][2] or 0) - 0.707) < 0.02)
        check('③ 조이스틱 수평 45° — 위로 들리지 않고 바닥면 45°', ok,
              json.dumps(info, ensure_ascii=False))
        # 45° 모드에서도 '90도 엘보'는 90°
        fresh(page)
        page.evaluate("() => window.__app.setDiagMode('up')")
        run(page, '오른쪽 1000', 300)
        run(page, '90도 엘보', 420)
        info = page.evaluate(ELBOW_INFO)
        check('③ 45° 모드에서 `90도 엘보`는 90° 엘보', info and info['type'] == 'elbow', json.dumps(info, ensure_ascii=False))
        # 45° 꺼짐 — '엘보'는 90°
        fresh(page)
        page.evaluate("() => window.__app.setDiag45(false)")
        run(page, '오른쪽 1000', 300)
        run(page, '엘보', 420)
        info = page.evaluate(ELBOW_INFO)
        check('③ 45° 꺼짐 — `엘보`는 90°', info and info['type'] == 'elbow', json.dumps(info, ensure_ascii=False))

        # ── ④ 배관 속성창 세 버튼 잘림 ───────────────────────────────
        fresh(page)
        run(page, '앞으로 2000', 350)
        page.evaluate("() => { const a = window.__app; a.select('pipe', a.state.pipes[0].id); }")
        page.wait_for_timeout(500)
        pa = page.evaluate(PIPE_ACTIONS)
        print('pipe actions', json.dumps(pa, ensure_ascii=False))
        check('④ 세 버튼이 모두 있다', len(pa['btns']) == 3 and all(b['text'] for b in pa['btns']),
              json.dumps([b['text'] for b in pa['btns']], ensure_ascii=False))
        check('④ 버튼이 창 밖으로 잘리지 않는다', all(b['right'] <= pa['right'] + 1 and b['left'] >= pa['left'] - 1 for b in pa['btns']),
              json.dumps([[b['left'], b['right']] for b in pa['btns']]) + f" panel={pa['left']}~{pa['right']}")
        check('④ 속성창 가로 넘침 0', pa['sw'] <= pa['cw'] + 1 and pa['bodySw'] <= pa['bodyCw'] + 1,
              f"sw={pa['sw']} cw={pa['cw']} bodySw={pa['bodySw']} bodyCw={pa['bodyCw']}")
        check('④ 두 줄로 접혀 세 버튼이 모두 보인다(높이 20px 이상)',
              len({b['top'] for b in pa['btns']}) >= 2 and all(b['h'] >= 20 for b in pa['btns']),
              str(sorted({b['top'] for b in pa['btns']})))
        page.screenshot(path=os.path.join(ROOT, 'preview-v93-pipe-actions.png'))

        # ── ⑤ 게이지 끼워넣기 ─────────────────────────────────────────
        page.evaluate("() => { const b = document.querySelector('#props [data-act=\"insert\"]'); if (b) b.click(); }")
        page.wait_for_timeout(450)
        ins = page.evaluate(INSERT_CHOICE)
        check('⑤ 끼워넣기 목록에 ◐ 압력계(게이지)가 있다', ins['gaugeChip'], ins['text'][:80])
        page.evaluate("() => { const b = document.querySelector('#modalBody [data-ins=\"gauge\"]'); if (b) b.click(); }")
        page.wait_for_timeout(600)
        g = page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.find((x) => x.type === 'gauge');
          const p = a.state.pipes[0];
          return { gauge: e ? { x: e.x, y: e.y, z: e.z, normal: e.normal, mount: e.mount } : null,
            pipes: a.state.pipes.map((q) => q.points.length), count: a.state.pipes.length,
            pipeA: [p.points[0].x, p.points[0].y, p.points[0].z],
            pipeB: [p.points[p.points.length-1].x, p.points[p.points.length-1].y, p.points[p.points.length-1].z] }; }""")
        print('gauge', json.dumps(g, ensure_ascii=False))
        check('⑤ 게이지가 달렸다', g['gauge'] is not None)
        check('⑤ 배관은 자르지 않았다(배관 1개·점 2개 그대로)', g['count'] == 1 and g['pipes'] == [2],
              f"count={g['count']} pts={g['pipes']}")
        check('⑤ 배관 외벽 위에 직각으로 붙었다(니쁠 position)',
              g['gauge'] and abs(g['gauge']['y'] - (g['pipeA'][1] + 0.0572)) < 0.02 and g['gauge']['normal'] == [0, 1, 0]
              and abs(g['gauge']['x']) < 0.02 and abs(g['gauge']['z'] - (g['pipeB'][2] / 2)) < 0.02,
              json.dumps(g['gauge']))
        page.screenshot(path=os.path.join(ROOT, 'preview-v93-gauge.png'))
        page.evaluate("() => window.__app.undo()")
        page.wait_for_timeout(400)
        after_undo = page.evaluate("""() => { const a = window.__app;
          return { gauges: a.state.equipment.filter((x) => x.type === 'gauge').length, pipes: a.state.pipes.length }; }""")
        check('⑤ 실행취소 한 번이면 게이지만 사라진다', after_undo['gauges'] == 0 and after_undo['pipes'] == 1,
              json.dumps(after_undo))

        # ── ⑥ 노즐 선택 시 그 점을 화면 중심으로 ─────────────────────
        fresh(page)
        run(page, '열교환기', 500)
        if page.evaluate("() => !document.querySelector('#modalRoot').hidden"):
            page.evaluate("() => { const b = document.querySelector('#modalBody [data-hx]'); if (b) b.click(); }")
            page.wait_for_timeout(700)
        hx0 = page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.find((x) => x.type === 'hx');
          return e ? { id: e.id, noz: e.nozList } : null; }""")
        check('⑥ 열교환기가 놓였다', hx0 is not None, json.dumps(hx0, ensure_ascii=False)[:120])
        page.wait_for_timeout(600)
        page.evaluate("() => window.__app.clearSelection()")
        page.wait_for_timeout(600)
        down = page.evaluate(NOZ_SCREEN, 'down')
        print('down nozzle screen', json.dumps(down, ensure_ascii=False))
        if down:
            page.touchscreen.tap(down['x'], down['y'])
            page.wait_for_timeout(1200)
        view = page.evaluate(NOZ_VIEW, down['nid'] if down else 'n1')
        print('view', json.dumps(view, ensure_ascii=False))
        check('⑥ 노즐을 누르면 그 노즐 끝이 커서가 된다', view['cursorDist'] < 0.05, f"dist={view['cursorDist']}")
        check('⑥ 노즐이 보이는 3D 영역 안에 들어온다(장비 몸통 중심 아님)', view['inBand'],
              f"sy={view['sy']} band={view['bandTop']}~{view['bandBottom']}")
        page.screenshot(path=os.path.join(ROOT, 'preview-v93-nozzle-focus.png'))

        # ── ⑦ 배관이 물린 노즐도 개별 선택 + 소켓 타입 ────────────────
        page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.find((x) => x.type === 'hx');
          a.select('equipment', e.id);
          const n = a.__equipNozzles(e).find((x) => x.dir === 'up');
          a.nozContinue(n.nid); }""")
        page.wait_for_timeout(300)
        run(page, '1000', 500)
        page.wait_for_timeout(300)
        page.evaluate("() => window.__app.clearSelection()")
        page.wait_for_timeout(500)
        # v94 — 카메라는 '그린 끝점'만 따라가고 장비 전체로 줌아웃하지 않는다(사용자 요청).
        #  그래서 노즐을 누르기 전에 사용자처럼 그 장비로 다가간다.
        hxpos0 = page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.find((x) => x.type === 'hx');
          return { x: e.x, y: e.y + e.h / 2, z: e.z }; }""")
        zoom(page, hxpos0['x'], hxpos0['y'], hxpos0['z'], 4.2)
        up = page.evaluate(NOZ_SCREEN, 'up')
        if up:
            page.touchscreen.tap(up['x'], up['y'])
            page.wait_for_timeout(1100)
        view2 = page.evaluate(NOZ_VIEW, up['nid'] if up else 'n1')
        print('up view', json.dumps(view2, ensure_ascii=False))
        check('⑦ 배관이 물린 노즐도 그 노즐로 잡힌다', view2['cursorDist'] < 0.05, f"dist={view2['cursorDist']}")
        # 소켓 타입 — 배관이 물리지 않은 새 열교환기에서 (노즐 모양만 본다)
        fresh(page)
        run(page, '열교환기', 400)
        if page.evaluate("() => !document.querySelector('#modalRoot').hidden"):
            page.evaluate("() => { const b = document.querySelector('#modalBody [data-hx]'); if (b) b.click(); }")
            page.wait_for_timeout(700)
        hxpos2 = page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.find((x) => x.type === 'hx');
          return { id: e.id, x: e.x, y: e.y + e.h / 2, z: e.z }; }""")
        page.evaluate("(id) => window.__app.select('equipment', id)", hxpos2['id'])
        page.wait_for_timeout(500)
        zoom(page, hxpos2['x'], hxpos2['y'], hxpos2['z'], 4.0)
        has_conn = page.evaluate("() => !!document.querySelector('#props [data-noz-conn]')")
        check('⑦ 노즐 카드에 연결(플랜지/소켓) 선택이 있다', has_conn)
        flange_mesh = page.evaluate(NOZ_MESH)
        nid = page.evaluate("() => { const s = document.querySelector('#props [data-noz-conn]'); return s ? s.dataset.nozConn : null; }")
        if nid:
            page.select_option(f'#props [data-noz-conn="{nid}"]', 'socket')
            page.wait_for_timeout(600)
        sock = page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.find((x) => x.type === 'hx');
          return e.nozList[0].conn; }""")
        check('⑦ 연결을 소켓(니쁠)으로 바꾸면 데이터에 남는다', sock == 'socket', str(sock))
        socket_mesh = page.evaluate(NOZ_MESH)
        print('nozzle mesh', json.dumps([flange_mesh, socket_mesh], ensure_ascii=False))
        check('⑦ 소켓이면 플랜지 판 없이 보스만 그려진다',
              flange_mesh['plates'] == 1 and socket_mesh['plates'] == 0
              and flange_mesh['tipParts'] >= 1 and socket_mesh['tipParts'] >= 1,
              json.dumps([flange_mesh, socket_mesh], ensure_ascii=False))
        page.screenshot(path=os.path.join(ROOT, 'preview-v93-socket.png'))
        fus = page.evaluate("""async () => {
          const m = await import('./js/fusion.js?v=95');
          return m.buildFusionScript(window.__app.state);
        }""")
        check('⑦ Fusion 360 스크립트에 소켓 노즐이 반영된다', '_NozSocket_' in fus, f'len={len(fus)}')
        if nid:
            page.evaluate("(id) => window.__app.select('equipment', id)", hxpos2['id'])
            page.wait_for_timeout(400)
            page.select_option(f'#props [data-noz-conn="{nid}"]', 'flange')
            page.wait_for_timeout(500)
        back_conn = page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.find((x) => x.type === 'hx');
          return e.nozList[0].conn; }""")
        check('⑦ 플랜지로 되돌릴 수 있다', back_conn == 'flange', str(back_conn))

        # ── ⑧ 버터플라이 크기(80A·100A·150A·200A) ────────────────────
        bf_rows = []
        for bore, plate in [('80A', 0.0925), ('100A', 0.105), ('150A', 0.14), ('200A', 0.165)]:
            fresh(page)
            run(page, f'{bore} 오른쪽 500', 260)
            run(page, f'{bore} 버터플라이밸브', 520)
            row = page.evaluate(BF_INFO, bore)
            if row:
                row['plateExp'] = plate
                bf_rows.append(row)
        print('bfly', json.dumps(bf_rows, ensure_ascii=False))
        check('⑧ 네 관경 모두 웨이퍼 몸체가 플랜지 판보다 작다',
              len(bf_rows) == 4 and all(r['bodyR'] <= r['plateExp'] - 0.008 for r in bf_rows),
              json.dumps([[r['bore'], r['bodyR'], r['plateExp']] for r in bf_rows]))
        check('⑧ 150A 몸체 = 볼트원(PCD) 안쪽 240mm',
              len(bf_rows) == 4 and abs(bf_rows[2]['bodyR'] - 0.12) < 0.01, json.dumps(bf_rows[2] if len(bf_rows) > 2 else None))
        page.screenshot(path=os.path.join(ROOT, 'preview-v93-bfly150.png'))
        fus2 = page.evaluate("""async () => {
          const m = await import('./js/fusion.js?v=95');
          return m.buildFusionScript(window.__app.state);
        }""")
        check('⑧ Fusion 스크립트 — 200A 버터플라이 데이터에 웨이퍼 몸체 290mm(볼트원)가 실린다',
              '"type": "bfly"' in fus2 and '"d": 0.29' in fus2, f'len={len(fus2)}')
        check('⑧ Fusion 스크립트 — 웨이퍼 반경 rw 식으로 몸체를 그린다',
              'rw = min(wafer / 2.0, R * 0.97)' in fus2)
        py_ok = True
        py_err = ''
        try:
            compile(fus2, '<fusion>', 'exec')
        except SyntaxError as e:
            py_ok = False
            py_err = str(e)
        check('⑧ Fusion 스크립트 파이썬 문법 정상', py_ok, py_err)

        # ── ⑧ ◎ 겹쳐 끼인 플랜지 단독 선택 ───────────────────────────
        fresh(page)
        run(page, '앞으로 2000', 300)
        run(page, '게이트밸브', 420)
        run(page, '플랜지', 400)
        fl_pick = page.evaluate(FL_PICK_JS)
        page.evaluate("() => window.__app.clearSelection()")
        page.wait_for_timeout(400)
        flpos = page.evaluate("""() => { const a = window.__app;
          const fl = a.state.equipment.find((e) => e.type === 'flange');
          return { x: fl.x, y: fl.y, z: fl.z }; }""")
        zoom(page, flpos['x'], flpos['y'], flpos['z'], 1.6)
        fl_pick = page.evaluate(FL_PICK_JS)
        page.touchscreen.tap(fl_pick['x'], fl_pick['y'])
        page.wait_for_timeout(700)
        sel = page.evaluate("() => window.__app.selection && window.__app.selection.id")
        check('⑧ 겹친 플랜지를 터치하면 그 플랜지가 선택된다', sel == fl_pick['flId'],
              f"sel={sel} flange={fl_pick['flId']} valve={fl_pick['valveId']}")
        # 밸브 몸통을 누르면 밸브가 선택된다(오탐 없음)
        page.evaluate("() => window.__app.clearSelection()")
        page.wait_for_timeout(400)
        body_pt = page.evaluate("""() => { const a = window.__app;
          const v = a.state.equipment.find((e) => e.type === 'valve');
          const THREE = a.__THREE;
          const r = a.renderer.domElement.getBoundingClientRect();
          const p = new THREE.Vector3(v.x, v.y + 0.16, v.z).project(a.camera);
          return { x: r.left + (p.x * 0.5 + 0.5) * r.width, y: r.top + (-p.y * 0.5 + 0.5) * r.height }; }""")
        page.touchscreen.tap(body_pt['x'], body_pt['y'])
        page.wait_for_timeout(600)
        sel2 = page.evaluate("() => window.__app.selection && window.__app.selection.id")
        check('⑧ 밸브 몸통을 누르면 밸브가 선택된다', sel2 == fl_pick['valveId'], f"sel={sel2}")
        # 속성 패널의 '끼인 플랜지' 바로 고르기
        neighbor = page.evaluate("""() => { const a = window.__app;
          const v = a.state.equipment.find((e) => e.type === 'valve');
          a.select('equipment', v.id);
          const b = document.querySelector('#props [data-act="pickfl"]');
          return { has: !!b, text: b ? b.textContent.trim() : '' }; }""")
        check('⑧ 밸브 속성창에 끼인 플랜지 바로 고르기 버튼', neighbor['has'], neighbor['text'])
        if neighbor['has']:
            page.evaluate("() => { const b = document.querySelector('#props [data-act=\"pickfl\"]'); if (b) b.click(); }")
            page.wait_for_timeout(500)
            sel3 = page.evaluate("() => { const a = window.__app; const s = a.getSelectedSpec(); return s && s.type; }")
            check('⑧ 그 버튼으로 플랜지가 선택된다', sel3 == 'flange', str(sel3))

        # ── ⑨ 끼워넣기 — 유지 / 늘리기 ───────────────────────────────
        fresh(page)
        run(page, '앞으로 2000', 320)
        run(page, '게이트밸브', 420)
        run(page, '플랜지', 400)
        base = page.evaluate(SCENE)
        page.evaluate("() => { const a = window.__app; a.select('pipe', a.state.pipes[0].id); a.openInsertPicker(); }")
        page.wait_for_timeout(400)
        page.evaluate("() => { const b = document.querySelector('#modalBody [data-ins=\"valve\"]'); if (b) b.click(); }")
        page.wait_for_timeout(450)
        choice = page.evaluate(INSERT_CHOICE)
        print('choice', json.dumps(choice, ensure_ascii=False)[:300])
        check('⑨ 밸브를 고르면 묻지 않고 넣지 않고 선택 창이 뜬다',
              choice['open'] and sorted(choice['modes']) == ['push', 'trim'], str(choice['modes']))
        page.screenshot(path=os.path.join(ROOT, 'preview-v93-insert-mode.png'))
        # 유지
        page.evaluate("() => { const b = document.querySelector('#modalBody [data-insmode=\"trim\"]'); if (b) b.click(); }")
        page.wait_for_timeout(600)
        trim = page.evaluate(SCENE)
        trim_total = sum(p['len'] for p in trim['pipes']) + 0.264
        check('⑨ [전체 길이 유지] 배관+부품 총 길이가 그대로(2.0m)', abs(trim_total - 2.0) < 0.01, f'{trim_total:.3f}')
        base_down = [e for e in base['equip'] if e['type'] in ('valve', 'flange')]
        same_pos = all(any(abs(e['z'] - d['z']) < 0.001 for e in trim['equip']) for d in base_down)
        check('⑨ [전체 길이 유지] 뒤쪽 밸브·플랜지는 그 자리 그대로', same_pos,
              json.dumps([[d['type'], d['z']] for d in base_down]))
        page.evaluate("() => window.__app.undo()")
        page.wait_for_timeout(450)
        back = page.evaluate(SCENE)
        check('⑨ [전체 길이 유지] 실행취소 1회로 원래대로',
              len(back['pipes']) == 1 and abs(back['pipes'][0]['len'] - 2.0) < 0.01
              and len(back['equip']) == len(base['equip']), json.dumps([len(back['pipes']), len(back['equip'])]))
        # 늘리기
        page.evaluate("() => { const a = window.__app; a.select('pipe', a.state.pipes[0].id); a.openInsertPicker(); }")
        page.wait_for_timeout(400)
        page.evaluate("() => { const b = document.querySelector('#modalBody [data-ins=\"valve\"]'); if (b) b.click(); }")
        page.wait_for_timeout(450)
        page.evaluate("() => { const b = document.querySelector('#modalBody [data-insmode=\"push\"]'); if (b) b.click(); }")
        page.wait_for_timeout(700)
        pushed = page.evaluate(SCENE)
        push_total = sum(p['len'] for p in pushed['pipes']) + 0.264
        new_valve = [e for e in pushed['equip'] if e['type'] == 'valve' and abs(e['z'] + 1.132) < 0.02]
        moved = [e for e in pushed['equip'] if e['type'] == 'valve' and abs(e['z'] + 2.392) < 0.02]
        moved_fl = [e for e in pushed['equip'] if e['type'] == 'flange' and abs(e['z'] + 2.527) < 0.02]
        print('push', json.dumps(pushed, ensure_ascii=False))
        check('⑨ [늘리기] 배관 총 길이가 부품 길이만큼 늘어난다(2.264m)', abs(push_total - 2.264) < 0.01, f'{push_total:.3f}')
        check('⑨ [늘리기] 뒤쪽 밸브·플랜지가 264mm 밀린다', bool(new_valve) and bool(moved) and bool(moved_fl),
              json.dumps([[e['type'], e['z']] for e in pushed['equip']]))
        page.screenshot(path=os.path.join(ROOT, 'preview-v93-insert-push.png'))
        page.evaluate("() => window.__app.undo()")
        page.wait_for_timeout(450)
        back2 = page.evaluate(SCENE)
        check('⑨ [늘리기] 실행취소 1회로 원래대로',
              len(back2['pipes']) == 1 and abs(back2['pipes'][0]['len'] - 2.0) < 0.01
              and sorted([round(e['z'], 3) for e in back2['equip']]) == sorted([round(e['z'], 3) for e in base['equip']]),
              json.dumps([[len(back2['pipes']), [e['z'] for e in back2['equip']]]]))

        # ── 콘솔 오류 · 모바일 넘침 ─────────────────────────────────
        overflow = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check('모바일 가로 넘침 0', overflow <= 0, f'{overflow}px')
        check('콘솔 오류 0건 (모바일)', len(errs) == 0, ' / '.join(errs[:3]))
        ctx.close()

        # ── 데스크톱 1440×900 ────────────────────────────────────────
        ctx2 = b.new_context(viewport={'width': 1440, 'height': 900})
        pg = ctx2.new_page()
        errs2 = []
        pg.on('console', lambda m: errs2.append(m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs2.append('pageerror: ' + str(e)))
        pg.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
        pg.wait_for_function('window.__app && window.__app.state', timeout=30000)
        pg.wait_for_timeout(900)
        pg.evaluate("""async () => { const a = window.__app;
          a.__THREE = await import('three');
          const st = await import('./js/store.js?v=95'); a.__equipNozzles = st.equipNosles || st.equipNozzles; }""")
        dismiss(pg)
        fa = pg.evaluate("() => window.__app.fitAuto")
        check('① 데스크톱도 피팅값 자동계산 기본 OFF', fa is False)
        pg.evaluate("() => { const a = window.__app; a.clearAll({silent: true}); a.setCmdCursor({x:0,y:0.6,z:0}, true); }")
        pg.fill('#cmdInput', '앞으로 2000')
        pg.click('#cmdRun')
        pg.wait_for_timeout(400)
        pg.evaluate("() => { const a = window.__app; a.select('pipe', a.state.pipes[0].id); }")
        pg.wait_for_timeout(500)
        pa2 = pg.evaluate(PIPE_ACTIONS)
        check('④ 데스크톱 — 세 버튼 한 줄에 모두 보인다',
              len(pa2['btns']) == 3 and all(b['right'] <= pa2['right'] + 1 for b in pa2['btns']),
              str([b['text'] for b in pa2['btns']]))
        pg.screenshot(path=os.path.join(ROOT, 'preview-v93-desktop.png'))
        check('콘솔 오류 0건 (데스크톱)', len(errs2) == 0, ' / '.join(errs2[:3]))
        ctx2.close()

        # ── 라이브 (GitHub Pages) — 올린 그대로 도는지 ──────────────
        #  배포 전에는 SKIP_LIVE=1 로 건너뛴다(푸시 뒤 전체 실행).
        if os.environ.get('SKIP_LIVE') == '1':
            b.close()
            ok = sum(1 for _, o, _ in results if o)
            print(f'\n{ok}/{len(results)} PASS (라이브 생략)')
            if ok != len(results):
                raise SystemExit(1)
            return
        ctx3 = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        live = ctx3.new_page()
        errs3 = []
        live.on('console', lambda m: errs3.append(m.text) if m.type == 'error' else None)
        live.on('pageerror', lambda e: errs3.append('pageerror: ' + str(e)))
        resp = live.goto(LIVE + '?v=95', wait_until='domcontentloaded', timeout=45000)
        live.wait_for_function('window.__app && window.__app.state', timeout=45000)
        live.wait_for_timeout(1000)
        dismiss(live)
        live_fa = live.evaluate("() => window.__app.fitAuto")
        check('라이브 — 피팅값 자동계산 기본 OFF', live_fa is False, str(live_fa))
        live.evaluate("""() => { const a = window.__app; a.clearAll({silent: true});
          a.setCmdCursor({x:0,y:0.6,z:0}, true); a.setCmdBore('100A', true); }""")
        live.wait_for_timeout(250)
        live.evaluate("(c) => window.__app.runCommandLine(c)", '150a 오른쪽 500')
        live.wait_for_timeout(300)
        live.evaluate("(c) => window.__app.runCommandLine(c)", '150a 버터플라이밸브')
        live.wait_for_timeout(500)
        live.evaluate("(async () => { window.__app.__THREE = await import('three'); })()")
        live.wait_for_timeout(300)
        bl = live.evaluate(BF_INFO, '150A')
        check('라이브 — 150A 버터플라이 몸체가 판(280mm)보다 작다',
              bool(bl) and bl['bodyR'] <= 0.14 - 0.008, json.dumps(bl))
        live.evaluate("() => { const a = window.__app; a.select('pipe', a.state.pipes[0].id); a.openInsertPicker(); }")
        live.wait_for_timeout(500)
        lv = live.evaluate(INSERT_CHOICE)
        check('라이브 — 끼워넣기 목록에 압력계(게이지)가 있다', lv['gaugeChip'] and lv['open'] is True,
              str(lv['gaugeChip']))
        live.screenshot(path=os.path.join(ROOT, 'preview-v93-live.png'))
        check('라이브 — HTTP 200 · 콘솔 오류 0', bool(resp) and resp.status == 200 and len(errs3) == 0,
              f"{getattr(resp, 'status', None)} / {' / '.join(errs3[:3])}")
        ctx3.close()
        b.close()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    if ok != len(results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
