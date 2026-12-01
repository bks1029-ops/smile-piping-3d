#!/usr/bin/env python3
"""v95 검증 — 이지배관 v1.0.7 (5가지) · Playwright 실브라우저.

 ① ⏲️ 압력계·온도계 전체 크기 축소 — 다이얼 Ø96mm(실물 75~100mm), 관경과 무관
 ② 🔩 니쁠·스템 끝면이 배관 외벽에 **0mm 접촉** — 벽 안으로 파고들지 않는다
 ③ 🔄 헤드(다이얼) 회전 — 속성창 버튼, 다이얼만 회전, 저장·불러오기·실행취소·Fusion 반영
 ④ 🖤 단조밸브(A105) 형상 — 흑철 몸통·두꺼운 소켓 보스(접합면 = ±w/2)·4볼트 본넷·요크·핸드휠
 ⑤ 🔧 안전·감압밸브 토출 포트 높이 — 토출 플랜지 중심(yb)에서 0.000m로 배관이 나간다
"""
import functools
import http.server
import json
import math
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8795
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = '95'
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


# ── 페이지 안에서 쓰는 조각들 ────────────────────────────────────────────
GAUGE_GEO = '''(type) => {
  const a = window.__app;
  const st = a.__store;
  const T = a.__THREE;
  const e = a.state.equipment.filter((x) => x.type === type).pop();
  if (!e) return null;
  const o = a.findObject({ kind: 'equipment', id: e.id });
  // 다이얼(가장 큰 원판) — 원기둥 지오메트리 중 반지름 최대
  let dial = null;
  o.traverse((m) => {
    if (!m.isMesh) return;
    const g = m.geometry;
    if (!g || !/CylinderGeometry/.test(g.type)) return;
    const r = (g.parameters || {}).radiusTop || 0;
    const b = new T.Box3().setFromObject(m);
    const c = b.getCenter(new T.Vector3());
    const s = b.getSize(new T.Vector3());
    if (!dial || r > dial.r) dial = { r, c: [c.x, c.y, c.z], size: [s.x, s.y, s.z] };
  });
  // 외벽 접촉 — 모든 꼭짓점을 배관 바깥 법선에 투영한 최솟값
  const n = new T.Vector3(e.normal[0], e.normal[1], e.normal[2]).normalize();
  const p0 = new T.Vector3(e.x, e.y, e.z);
  const v = new T.Vector3();
  let minp = Infinity, maxp = -Infinity, verts = 0;
  o.traverse((m) => {
    if (!m.isMesh || !m.geometry || !m.geometry.attributes.position) return;
    const pos = m.geometry.attributes.position;
    m.updateWorldMatrix(true, false);
    for (let i = 0; i < pos.count; i += 1) {
      v.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld).sub(p0);
      const d = v.dot(n);
      if (d < minp) minp = d;
      if (d > maxp) maxp = d;
      verts += 1;
    }
  });
  // 공유 좌표 계산(store.js gaugeHeadParts) — Fusion과 같은 값
  const L = st.gaugeHeadParts(e);
  const b = st.equipBasis(e);
  const k = st.gaugeScaleOf(e);
  const world = (p) => [
    e.x + (b[0] * p[0] + b[1] * p[1] + b[2] * p[2]) * k,
    e.y + (b[3] * p[0] + b[4] * p[1] + b[5] * p[2]) * k,
    e.z + (b[6] * p[0] + b[7] * p[1] + b[8] * p[2]) * k,
  ];
  const nWorld = (p) => [
    b[0] * p[0] + b[1] * p[1] + b[2] * p[2],
    b[3] * p[0] + b[4] * p[1] + b[5] * p[2],
    b[6] * p[0] + b[7] * p[1] + b[8] * p[2],
  ];
  const box = new T.Box3().setFromObject(o);
  const size = box.getSize(new T.Vector3());
  return {
    type: e.type, spec: { w: e.w, h: e.h, d: e.d, headRot: e.headRot || 0 },
    normal: e.normal, mount: [e.x, e.y, e.z],
    contactMin: +minp.toFixed(4), contactMax: +maxp.toFixed(4), verts,
    dialDia: dial ? +(Math.max(dial.size[0], dial.size[1], dial.size[2])).toFixed(4) : null,
    dialC: dial ? dial.c.map((q) => +q.toFixed(4)) : null,
    dialCPlan: L.dial.map((q) => +q.toFixed(4)),
    dialCWorld: world(L.dial).map((q) => +q.toFixed(4)),
    dialNWorld: nWorld(L.normal).map((q) => +q.toFixed(4)),
    scale: +k.toFixed(3),
    bbox: [size.x, size.y, size.z].map((q) => +q.toFixed(3)),
    ud: { nipple: o.userData.nipple || null, gauge: o.userData.gauge || null },
  };
}'''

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

FORGED_GEO = '''() => {
  const a = window.__app;
  const T = a.__THREE;
  const e = a.state.equipment.find((x) => x.type === 'valve');
  const o = a.findObject({ kind: 'equipment', id: e.id });
  const box = new T.Box3().setFromObject(o);
  const size = box.getSize(new T.Vector3());
  const mats = new Set();
  let flanges = 0, boxes = 0, cyls = 0, torus = 0, dark = 0;
  let bossMax = 0, bossFaces = [];
  o.traverse((m) => {
    if (!m.isMesh) return;
    const g = m.geometry || {};
    if (/TorusGeometry/.test(g.type)) torus += 1;
    if (/BoxGeometry/.test(g.type)) boxes += 1;
    if (/CylinderGeometry/.test(g.type)) cyls += 1;
    if (m.userData && m.userData.flange) flanges += 1;
    if (m.userData && m.userData.forgedBoss) {
      bossFaces.push(+m.userData.forgedBoss.face.toFixed(4));
      const bb = new T.Box3().setFromObject(m);
      bossMax = Math.max(bossMax, Math.abs(bb.max.x - e.x), Math.abs(bb.min.x - e.x));
    }
    const c = m.material && m.material.color ? m.material.color.getHexString() : '';
    mats.add(c);
    if (c === '33383f') dark += 1;
  });
  // 양 끝 보스 바깥면 = 접합면(±w/2)
  const st = a.__store;
  const faces = st.equipConnectFaces(e);
  return {
    w: e.w, size: [size.x, size.y, size.z].map((q) => +q.toFixed(3)),
    flanges, boxes, cyls, torus, dark, mats: [...mats].slice(0, 8),
    bossMax: +bossMax.toFixed(4), bossFaces, ex: e.x,
    faces: faces.map((f) => ({ nid: f.nid, x: +f.tip.x.toFixed(4) })),
    conn: e.conn,
  };
}'''

FUSION_INFO = '''async () => {
  const a = window.__app;
  const f = await import('./js/fusion.js?v=95');
  const st = a.__store;
  const py = f.buildFusionScript(a.state);
  const m = py.match(/SCENE_JSON = r\'\'\'([\\s\\S]*?)\'\'\'/);
  let scene = null;
  try { scene = JSON.parse(m[1]); } catch (err) { scene = null; }
  const gauges = (scene && scene.equipment || []).filter((e) => e.type === 'gauge' || e.type === 'thermometer')
    .map((e) => ({ type: e.type, headRot: e.gaugeLayout ? e.gaugeLayout.headRot : null,
                   dial: e.gaugeLayout ? e.gaugeLayout.dial : null,
                   normal: e.gaugeLayout ? e.gaugeLayout.normal : null,
                   k: e.gaugeLayout ? e.gaugeLayout.k : null }));
  // 웹앱 쪽 같은 값
  const web = a.state.equipment.filter((e) => e.type === 'gauge' || e.type === 'thermometer').map((e) => {
    const L = st.gaugeHeadParts(e);
    return { type: e.type, headRot: L.headRot, dial: L.dial, normal: L.normal, k: st.gaugeScaleOf(e) };
  });
  return { len: py.length, scene: !!scene, gauges, web,
           hasGaugeP: py.includes('_gauge_p'), hasWell: py.includes('_Well'), headRot: py.includes('headRot') };
}'''


def dismiss(page, rounds=3):
    for _ in range(rounds):
        if page.evaluate("() => !document.querySelector('#modalRoot').hidden"):
            page.evaluate("""() => { const btns = [...document.querySelectorAll('#modalActions button')];
              const x = btns.find((q) => /건너뛰기|나중에/.test(q.textContent)) || btns[0]; if (x) x.click(); }""")
            page.wait_for_timeout(280)
        else:
            return


def run(page, cmd, wait=260):
    page.evaluate("(c) => window.__app.runCommandLine(c)", cmd)
    page.wait_for_timeout(wait)


def vert_pipe(page, bore='150A', cursor=None):
    c = cursor or {'x': 0, 'y': 0.1, 'z': 0}
    page.evaluate("""(o) => { const a = window.__app; a.clearAll({silent: true});
      a.setCmdCursor(o.c, true); a.setCmdBore(o.bore, true); a.lastDirV = null; a.pending = null;
      a.clearSelection(); a.runCommandLine(o.cmd); }""",
                  {'c': c, 'bore': bore, 'cmd': f'{bore.lower()} 위로 2000'})
    page.wait_for_timeout(300)


def main():
    srv = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    with sync_playwright() as p:
        b = p.chromium.launch()
        # ── 모바일 390×844 ───────────────────────────────────────────────
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True)
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(900)
        page.evaluate("""async () => { const a = window.__app;
          a.__THREE = await import('three');
          a.__store = await import('./js/store.js?v=95'); }""")
        dismiss(page)

        # 캐시 버스터 — 배포마다 번호가 올라간다. 특정 번호에 묶지 않고
        # ① CSS·JS가 같은 번호 ② 모든 모듈 import가 그 같은 번호인지로 본다.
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
          return { vers: [...all], store, head: txt.includes('nippleHitAt') || txt.includes('gaugeHeadParts') };
        })""", vtag['cv'])
        check('모든 모듈이 같은 ?v= 로 물려 있다(index.html과 동일)',
              mods['store'] and mods['head'] and mods['vers'] == [vtag['cv']], json.dumps(mods))

        # ── ① 계기 크기 ────────────────────────────────────────────────
        dflt = page.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.3, z: 0}, true);
          a.runCommandLine('압력계');
          const g = a.state.equipment.find((e) => e.type === 'gauge');
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.3, z: 0}, true);
          a.runCommandLine('온도계');
          const t = a.state.equipment.find((e) => e.type === 'thermometer');
          return { g: [g.w, g.h, g.d], t: [t.w, t.h, t.d] }; }""")
        check('① 압력계·온도계 기본 크기 = 0.10 × 0.17 × 0.10 m',
              dflt['g'] == [0.1, 0.17, 0.1] and dflt['t'] == [0.1, 0.17, 0.1], json.dumps(dflt))

        vert_pipe(page, '150A')
        page.evaluate("""() => { const a = window.__app; const p = a.state.pipes[0];
          a.select('pipe', p.id); a.insertGaugeOnPipe(1000, 'gauge'); a.clearSelection(); }""")
        page.wait_for_timeout(450)
        g150 = page.evaluate(GAUGE_GEO, 'gauge')
        check('① 150A 배관 압력계 — 다이얼 지름 96mm(±12mm)',
              g150 and g150['dialDia'] is not None and abs(g150['dialDia'] - 0.096) <= 0.012,
              f"dialDia={g150 and g150['dialDia']} bbox={g150 and g150['bbox']}")
        check('① 압력계 전체 높이 20cm 미만 · 가로 14cm 미만 (예전 24cm → 축소)',
              g150 and g150['bbox'][1] < 0.20 and g150['bbox'][0] < 0.14,
              f"bbox={g150 and g150['bbox']}")

        vert_pipe(page, '50A')
        page.evaluate("""() => { const a = window.__app; const p = a.state.pipes[0];
          a.select('pipe', p.id); a.insertGaugeOnPipe(1000, 'gauge'); a.clearSelection(); }""")
        page.wait_for_timeout(450)
        g50 = page.evaluate(GAUGE_GEO, 'gauge')
        check('① 관경이 달라도 계기 크기는 그대로(50A 다이얼 96mm ± 6mm)',
              g50 and g50['dialDia'] is not None and abs(g50['dialDia'] - 0.096) <= 0.006,
              f"dialDia={g50 and g50['dialDia']}")

        # 예전 도면(가로 0.2 · 높이 0.24 · 폭 0.06) 불러오기 → 실물 비율로 줄어든다
        old = page.evaluate("""() => { const a = window.__app; const st = a.__store;
          const s = st.emptyState();
          s.pipes = [{ id: 'p1', name: 'PL-1', kind: 'pipe', bore: '150A', material: 'carbon',
                       conn: 'none', points: [{x: 0, y: 0, z: 0}, {x: 0, y: 2, z: 0}] }];
          s.equipment = [{ id: 'e1', kind: 'equipment', type: 'gauge', name: 'PG', x: 0.083, y: 1, z: 0,
                           w: 0.2, h: 0.24, d: 0.06, rot: 0, color: '#e2e8ee', conn: 'forged',
                           normal: [1, 0, 0], mount: 'side' }];
          const n = st.normalizeState(s);
          return { w: n.equipment[0].w, h: n.equipment[0].h, d: n.equipment[0].d }; }""")
        check('① 예전 도면의 과대 계기(0.2×0.24)가 실물 크기로 줄어든다',
              old['w'] <= 0.115 and old['h'] <= 0.205 and old['d'] <= 0.115, json.dumps(old))

        # ── ② 니쁠·스템 끝면 0mm 접촉 ────────────────────────────────
        vert_pipe(page, '150A')
        page.evaluate("""() => { const a = window.__app; const p = a.state.pipes[0];
          a.select('pipe', p.id); a.insertGaugeOnPipe(1000, 'gauge'); a.clearSelection(); }""")
        page.wait_for_timeout(400)
        gA = page.evaluate(GAUGE_GEO, 'gauge')
        check('② 압력계 니쁠 끝면이 배관 외벽에 0mm 접촉 (파고들지 않음)',
              gA and abs(gA['contactMin']) <= 0.0015, f"min={gA and gA['contactMin']} m")
        check('② 니쁠은 벽 바깥으로만 뻗는다(음수 없음) · 0mm 규약',
              gA and gA['ud']['nipple'] and gA['ud']['nipple']['pen'] == 0
              and gA['contactMin'] >= -0.0015,
              json.dumps(gA['ud']['nipple'] if gA else None))
        page.evaluate("""() => { const a = window.__app; const p = a.state.pipes[0];
          a.select('pipe', p.id); a.insertGaugeOnPipe(1600, 'thermometer'); a.clearSelection(); }""")
        page.wait_for_timeout(400)
        tA = page.evaluate(GAUGE_GEO, 'thermometer')
        check('② 온도계 스템 끝면이 배관 외벽에 0mm 접촉',
              tA and abs(tA['contactMin']) <= 0.0015, f"min={tA and tA['contactMin']} m")
        check('② 온도계 다이얼 지름 96mm(±12mm) · 전체 높이 20cm 미만',
              tA and abs(tA['dialDia'] - 0.096) <= 0.012 and tA['bbox'][1] < 0.20,
              f"dial={tA and tA['dialDia']} bbox={tA and tA['bbox']}")

        # 수평 배관(윗면 부착)도 0mm
        page.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.6, z: 0}, true); a.setCmdBore('100A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('100a 오른쪽 2000');
          const p = a.state.pipes[0]; a.select('pipe', p.id); a.insertGaugeOnPipe(1000, 'gauge');
          a.clearSelection(); }""")
        page.wait_for_timeout(450)
        gTop = page.evaluate(GAUGE_GEO, 'gauge')
        check('② 수평관 윗면 부착도 니쁠 끝면 0mm 접촉',
              gTop and abs(gTop['contactMin']) <= 0.0015 and gTop['normal'][1] > 0.9,
              f"min={gTop and gTop['contactMin']} normal={gTop and gTop['normal']}")

        # ── ③ 헤드(다이얼) 회전 ─────────────────────────────────────
        vert_pipe(page, '150A')
        page.evaluate("""() => { const a = window.__app; const p = a.state.pipes[0];
          a.select('pipe', p.id); a.insertGaugeOnPipe(1000, 'gauge');
          const g = a.state.equipment.find((e) => e.type === 'gauge');
          g.x = 0.0825; g.y = 1.0; g.z = 0; g.normal = [1, 0, 0];   // 우측면 부착
          a.rebuild(); a.select('equipment', g.id); }""")
        page.wait_for_timeout(500)
        chips = page.evaluate("""() => {
          const btns = [...document.querySelectorAll('#propBody [data-act="grot"]')];
          return { n: btns.length, labels: btns.map((b) => b.textContent.trim()),
                   title: (document.querySelector('#propBody') || {}).innerText }; }""")
        check('③ 속성창에 헤드(다이얼) 회전 버튼이 있다', chips['n'] >= 3
              and any('-45' in x for x in chips['labels']) and any('+90' in x for x in chips['labels']),
              json.dumps(chips['labels'], ensure_ascii=False))
        base = page.evaluate(GAUGE_GEO, 'gauge')
        # +90° 버튼 클릭
        clicked = page.evaluate("""() => {
          const b = [...document.querySelectorAll('#propBody [data-act="grot"]')].find((x) => x.textContent.includes('+90'));
          if (!b) return false; b.click(); return true; }""")
        page.wait_for_timeout(500)
        rot = page.evaluate(GAUGE_GEO, 'gauge')
        dot = sum(base['dialNWorld'][i] * rot['dialNWorld'][i] for i in range(3))
        check('③ [+90°] 를 누르면 다이얼 정면이 90° 돈다(정면·법선 내적 0)',
              clicked and abs(rot['spec']['headRot'] - 90) < 1e-6 and abs(dot) < 0.02,
              f"headRot={rot['spec']['headRot']} dot={dot:.3f} n={base['dialNWorld']}→{rot['dialNWorld']}")
        moved = math.dist(rot['dialCWorld'], base['dialCWorld'])
        check('③ 회전해도 다이얼 중심(피벗)은 제자리 — 니쁠·스템 접촉 그대로',
              moved < 0.004 and abs(rot['contactMin']) <= 0.0015,
              f"move={moved:.4f} m contact={rot['contactMin']}")
        check('③ 그린 다이얼이 store.js 공유 좌표(gaugeHeadParts)와 일치(3mm)',
              math.dist(rot['dialC'], rot['dialCWorld']) < 0.003,
              f"mesh={rot['dialC']} calc={rot['dialCWorld']}")
        # 저장 → 불러오기
        keep = page.evaluate("""() => { const a = window.__app; const st = a.__store;
          const json = JSON.stringify({ name: 't', equipment: a.state.equipment, pipes: a.state.pipes });
          const n = st.normalizeState(JSON.parse(json));
          const g = n.equipment.find((e) => e.type === 'gauge');
          return { headRot: g.headRot || 0, w: g.w }; }""")
        check('③ 저장·불러오기에도 헤드 회전 각도가 남는다', keep['headRot'] == 90, json.dumps(keep))
        # 실행취소
        page.evaluate("() => window.__app.undo()")
        page.wait_for_timeout(400)
        und = page.evaluate(GAUGE_GEO, 'gauge')
        check('③ 실행취소 1회면 다이얼이 원래 각도로 돌아온다',
              abs((und['spec']['headRot'] or 0)) < 1e-6, f"headRot={und['spec']['headRot']}")
        # 다시 90° 로 두고 Fusion 확인
        page.evaluate("""() => { const a = window.__app;
          const g = a.state.equipment.find((e) => e.type === 'gauge'); g.headRot = 90; a.rebuild(); }""")
        page.wait_for_timeout(350)
        fus = page.evaluate(FUSION_INFO)
        gjs = [x for x in fus['gauges'] if x['type'] == 'gauge']
        wjs = [x for x in fus['web'] if x['type'] == 'gauge']
        ok_f = bool(gjs and wjs) and abs((gjs[0]['headRot'] or 0) - 90) < 1e-6
        d_ok = bool(gjs and wjs) and math.dist(gjs[0]['dial'], wjs[0]['dial']) < 1e-4
        check('③ Fusion 내보내기에 헤드 회전·다이얼 좌표가 같은 값으로 들어간다',
              ok_f and d_ok and fus['hasGaugeP'], json.dumps({'fus': gjs[:1], 'web': wjs[:1]}, ensure_ascii=False)[:200])
        # 생성된 파이썬 문법
        pytext = page.evaluate("""async () => { const a = window.__app;
          const f = await import('./js/fusion.js?v=95'); return f.buildFusionScript(a.state); }""")
        pcompile = {}
        try:
            compile(pytext, 'easypipe.py', 'exec')
            pcompile['ok'] = True
        except SyntaxError as e:
            pcompile = {'ok': False, 'err': str(e)}
        check('③ Fusion 파이썬 스크립트 문법 통과', pcompile.get('ok'), json.dumps(pcompile, ensure_ascii=False))

        # ── ④ 단조밸브(A105) 형상 ────────────────────────────────────
        page.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.6, z: 0}, true); a.setCmdBore('80A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('80a 오른쪽 400');
          a.runCommandLine('게이트밸브'); }""")
        page.wait_for_timeout(500)
        forged = page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.find((x) => x.type === 'valve');
          e.conn = 'forged'; a.rebuild();
          return { conn: e.conn, w: e.w }; }""")
        page.wait_for_timeout(400)
        fg = page.evaluate(FORGED_GEO)
        check('④ 단조(conn=forged) 밸브 — 진한 흑철/단조색 몸통(#33383f)',
              fg and fg['dark'] >= 3 and fg['conn'] == 'forged',
              f"dark={fg and fg['dark']} mats={fg and fg['mats']}")
        check('④ 양 끝 소켓 보스 바깥면 = 접합면(±w/2) — 접합면과 실제 메시가 0mm',
              fg and abs(fg['bossMax'] - fg['w'] / 2) <= 0.002
              and abs(fg['faces'][0]['x'] - fg['ex'] + fg['w'] / 2) < 0.002
              and abs(fg['faces'][1]['x'] - fg['ex'] - fg['w'] / 2) < 0.002,
              f"bossMax={fg and fg['bossMax']} w/2={(fg or {}).get('w', 0) / 2 if fg else 0} faces={fg and fg['faces']}")
        check('④ 플랜지 판 없이 소켓 보스(판 0장) · 4볼트 본넷 · 요크·핸드휠(토러스)',
              fg and fg['flanges'] == 0 and fg['boxes'] >= 4 and fg['cyls'] >= 8 and fg['torus'] >= 1,
              f"flanges={fg and fg['flanges']} boxes={fg and fg['boxes']} cyls={fg and fg['cyls']} torus={fg and fg['torus']}")
        ball = page.evaluate("""() => { const a = window.__app;
          a.runCommandLine('볼밸브');
          const e = a.state.equipment.find((x) => x.type === 'ball');
          if (!e) return null; e.conn = 'forged'; a.rebuild();
          const T = a.__THREE;
          const o = a.findObject({ kind: 'equipment', id: e.id });
          const box = new T.Box3().setFromObject(o);
          let lever = 0, dark = 0, bossMax = 0;
          o.traverse((m) => {
            if (!m.isMesh) return;
            const c = m.material && m.material.color ? m.material.color.getHexString() : '';
            if (c === 'c0392b') lever += 1;
            if (c === '33383f') dark += 1;
            if (m.userData && m.userData.forgedBoss) {
              const bb = new T.Box3().setFromObject(m);
              bossMax = Math.max(bossMax, Math.abs(bb.max.x - e.x), Math.abs(bb.min.x - e.x));
            }
          });
          const s = box.getSize(new T.Vector3());
          return { w: e.w, sizeX: s.x, lever, dark, bossMax: +bossMax.toFixed(4) }; }""")
        check('④ 단조 볼밸브는 실물처럼 레버 · 소켓 보스(접합면 ±w/2) · 흑철 몸통',
              ball and ball['lever'] >= 1 and ball['dark'] >= 3
              and abs(ball['bossMax'] - ball['w'] / 2) <= 0.002,
              json.dumps(ball))

        # ── ⑤ 안전·감압밸브 토출 포트 ────────────────────────────────
        page.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.1, z: 0}, true); a.setCmdBore('50A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('50a 위로 500');
          a.runCommandLine('안전밸브');
          a.clearSelection(); }""")
        page.wait_for_timeout(550)
        outinfo = page.evaluate("""() => { const a = window.__app; const st = a.__store;
          const e = a.state.equipment.find((x) => x.type === 'safety_valve');
          const S = st.safetyDims(e);
          const out = st.equipConnectFaces(e).find((f) => f.nid === 'outlet');
          const inn = st.equipConnectFaces(e).find((f) => f.nid === 'inlet');
          return { yb: S.yb, yOut: S.xOut, tip: out.tip, inTip: inn.tip,
                   e: [e.x, e.y, e.z], yBot: S.yBot }; }""")
        exp_y = round(outinfo['e'][1] + outinfo['yb'], 3)
        check('⑤ 토출 접합면 높이 = 보울 중심(yb) — 밸브 중심(y=0)이 아니다',
              abs(outinfo['tip']['y'] - exp_y) <= 0.002 and abs(outinfo['tip']['y'] - outinfo['e'][1]) > 0.02,
              f"tip.y={outinfo['tip']['y']} 기대={exp_y} 밸브중심={outinfo['e'][1]}")
        check('⑤ 아래 입구 접합면 높이 = yBot(플랜지 바깥면)',
              abs(outinfo['inTip']['y'] - round(outinfo['e'][1] + outinfo['yBot'], 3)) <= 0.002,
              f"in={outinfo['inTip']['y']} yBot={outinfo['yBot']}")
        page.evaluate("""() => { const a = window.__app; const st = a.__store;
          const e = a.state.equipment.find((x) => x.type === 'safety_valve');
          const out = st.equipConnectFaces(e).find((f) => f.nid === 'outlet');
          a.setCmdCursor({x: out.tip.x, y: out.tip.y, z: out.tip.z}, true);
          a.lastDirV = { x: out.axis.x, y: out.axis.y, z: out.axis.z };
          a.runCommandLine('50a 오른쪽 700'); }""")
        page.wait_for_timeout(500)
        from_out = page.evaluate("""() => { const a = window.__app; const st = a.__store;
          const e = a.state.equipment.find((x) => x.type === 'safety_valve');
          const out = st.equipConnectFaces(e).find((f) => f.nid === 'outlet');
          const p = a.state.pipes[a.state.pipes.length - 1]; const q = p.points;
          const L = Math.hypot(q[1].x - q[0].x, q[1].y - q[0].y, q[1].z - q[0].z) || 1;
          const u = { x: (q[1].x - q[0].x) / L, y: (q[1].y - q[0].y) / L, z: (q[1].z - q[0].z) / L };
          return { gap: +Math.hypot(q[0].x - out.tip.x, q[0].y - out.tip.y, q[0].z - out.tip.z).toFixed(4),
                   dot: +(u.x * out.axis.x + u.y * out.axis.y + u.z * out.axis.z).toFixed(3), len: +L.toFixed(3),
                   dx: +(q[0].x - out.tip.x).toFixed(4), dy: +(q[0].y - out.tip.y).toFixed(4),
                   dz: +(q[0].z - out.tip.z).toFixed(4) }; }""")
        check('⑤ 토출에서 이어 그린 50A 배관 — 토출 면에서 0.000m · 축 방향',
              from_out['gap'] < 0.003 and from_out['dot'] > 0.999, json.dumps(from_out))

        # ── ⑥ 3D에서 토출 플랜지 터치 → 그 면이 커서 ─────────────────
        page.evaluate("""() => { const a = window.__app; const st = a.__store;
          const e = a.state.equipment.find((x) => x.type === 'safety_valve');
          a.undo(); a.clearSelection();
          a.camera.position.set(e.x + 0.55, e.y + 0.33, e.z + 0.7);
          a.controls.target.set(e.x, e.y, e.z); a.controls.update(); a.camera.updateMatrixWorld(); }""")
        page.wait_for_timeout(450)
        tap = page.evaluate("""() => { const a = window.__app; const st = a.__store;
          const e = a.state.equipment.find((x) => x.type === 'safety_valve');
          const out = st.equipConnectFaces(e).find((f) => f.nid === 'outlet');
          const T = a.__THREE; const rr = a.renderer.domElement.getBoundingClientRect();
          const v = new T.Vector3(out.tip.x, out.tip.y, out.tip.z).project(a.camera);
          return { x: rr.left + (v.x * 0.5 + 0.5) * rr.width, y: rr.top + (-v.y * 0.5 + 0.5) * rr.height,
                   tip: out.tip, inCanvas: v.z < 1 && v.z > -1 }; }""")
        page.evaluate("() => { const a = window.__app; a.clearSelection(); a.setCmdCursor({x: -1.5, y: 0.2, z: -1.5}, true); }")
        page.wait_for_timeout(300)
        if tap['inCanvas']:
            page.touchscreen.tap(tap['x'], tap['y'])
            page.wait_for_timeout(700)
        after_tap = page.evaluate("""() => { const a = window.__app; const c = a.cmdCursor;
          return [c.x, c.y, c.z]; }""")
        check('⑥ 3D에서 토출 플랜지를 톡 누르면 그 면이 커서가 된다',
              math.dist(after_tap, [tap['tip']['x'], tap['tip']['y'], tap['tip']['z']]) < 0.05,
              f"dist={math.dist(after_tap, [tap['tip']['x'], tap['tip']['y'], tap['tip']['z']]):.3f} tapped={tap['inCanvas']}")

        # ── ⑦ 모바일 넘침·콘솔 오류 ─────────────────────────────────
        over = page.evaluate("""() => { const out = [];
          const doc = document.documentElement;
          const bad = doc.scrollWidth > doc.clientWidth + 1;
          document.querySelectorAll('#props, #propBody, #cmdBar, #dirPad').forEach((n) => {
            if (n.scrollWidth > n.clientWidth + 1) out.push((n.id || n.className) + ' ' + n.scrollWidth + '>' + n.clientWidth);
          });
          return { bad, sw: doc.scrollWidth, cw: doc.clientWidth, out }; }""")
        check('⑦ 390×844 가로 넘침 0', (not over['bad']) and not over['out'], json.dumps(over))
        check('⑦ 콘솔 오류 0', not errs, '; '.join(errs[:3]))

        # ── 미리보기 ────────────────────────────────────────────────
        page.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0.1, z: 0}, true); a.setCmdBore('150A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('150a 위로 2000');
          const p = a.state.pipes[0]; a.select('pipe', p.id);
          a.insertGaugeOnPipe(1500, 'gauge');
          a.select('pipe', p.id); a.insertGaugeOnPipe(700, 'thermometer');
          a.clearSelection();
          const g = a.state.equipment.find((e) => e.type === 'gauge');
          const t = a.state.equipment.find((e) => e.type === 'thermometer');
          [{ src: t, y: 0.55, deg: 0 }, { src: t, y: 0.85, deg: -90 },
           { src: g, y: 1.45, deg: 0 }, { src: g, y: 1.75, deg: -90 }].forEach((r, i) => {
            const c = JSON.parse(JSON.stringify(r.src));
            c.id = 'gx' + i; c.x = 0.0825; c.y = r.y; c.z = 0; c.normal = [1, 0, 0];
            delete c.headRot; if (r.deg) c.headRot = r.deg;   // -90° = 배관 우측면 부착을 정면으로
            a.state.equipment.push(c);
          });
          a.rebuild(); }""")
        # 카메라는 rebuild 뒤에 따로 잡는다 — rebuild 직후의 자동 추적(카메라 애니메이션)이
        # 같은 evaluate 안에서 잡은 시점을 덮어쓰기 때문.
        page.wait_for_timeout(800)
        page.evaluate(FRAME)
        page.wait_for_timeout(700)
        page.evaluate(FRAME)
        page.wait_for_timeout(400)
        page.screenshot(path=os.path.join(ROOT, 'preview-v95-gauge-thermo.png'))

        # 데스크톱에서도 콘솔 오류 0
        ctx2 = b.new_context(viewport={'width': 1440, 'height': 900})
        page2 = ctx2.new_page()
        errs2 = []
        page2.on('console', lambda m: errs2.append(m.text) if m.type == 'error' else None)
        page2.on('pageerror', lambda e: errs2.append('pageerror: ' + str(e)))
        page2.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
        page2.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page2.wait_for_timeout(1200)
        check('캐시 버스터 ?v=95 (데스크톱) · 콘솔 오류 0', not errs2, '; '.join(errs2[:3]))

        b.close()
    total = len(results)
    passed = sum(1 for r in results if r[1])
    print(f'\n=== {passed}/{total} PASS ===')
    if passed != total:
        print('FAILED:')
        for n, ok, d in results:
            if not ok:
                print('  -', n, d)


if __name__ == '__main__':
    main()
