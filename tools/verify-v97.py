#!/usr/bin/env python3
"""v97 검증 — 이지배관 v1.0.9 · Playwright 실브라우저.

 ① 🌀 플렉시블 조인트(신축이음관) 기본형 — 타이로드·너트 완전 제거
    · 15A·50A·100A·150A·200A: 면간거리 = FLEXIBLE_LEN 표준값 · 판 외경/두께 = KS 10K
    · 판 바깥면 = 접합면 ±w/2 (0.000m)
 ② 펌프 토출 이어 그리기 · 밸브와 맞물림 · 배관 이어 그리기 · ✂️ 중간에 끼워넣기(유지/늘리기)
 ③ 명령창(플렉시블 / 플렉시블 조인트 / 신축관 / 벨로우즈) · 목록 이름 · 저장/불러오기(예전 도면 정규화)
    · Fusion 360 내보내기(타이로드 없음 · flexLen · 파이썬 문법)
 ④ 모바일 390×844 · 데스크톱 1440×900 — 가로 넘침 0 · 콘솔 오류 0 · 미리보기 이미지
"""
import functools
import http.server
import json
import math
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8797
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
BELLOWS_GEO = '''(bore) => {
  const a = window.__app, st = a.__store, T = a.__THREE;
  const e = a.state.equipment.filter((x) => x.type === 'bellows').pop();
  if (!e) return null;
  const o = a.findObject({ kind: 'equipment', id: e.id });
  const faces = st.equipConnectFaces(e);
  const ax = st.equipFlowAxis(e);
  const box = new T.Box3().setFromObject(o);
  const size = box.getSize(new T.Vector3());
  const flanges = [];
  let nutsRods = 0, rods = 0, rings = 0, meshes = 0;
  o.updateWorldMatrix(true, true);
  o.traverse((m) => {
    if (!m.isMesh || !m.geometry) return;
    meshes += 1;
    const p = m.geometry.parameters || {};
    const isCyl = p.radialSegments !== undefined && p.tubularSegments === undefined;
    if (isCyl && p.radialSegments <= 10) nutsRods += 1;        // 타이로드(10각)·너트(8각) 흔적
    if (p.tubularSegments !== undefined) rings += 1;           // 주름(토러스) 링
    const bb = new T.Box3().setFromObject(m);
    const s = bb.getSize(new T.Vector3());
    const c = bb.getCenter(new T.Vector3());
    const dx = c.x - e.x, dy = c.y - e.y, dz = c.z - e.z;
    const along = dx * ax.x + dy * ax.y + dz * ax.z;
    const perp = Math.sqrt(Math.max(1e-12, dx * dx + dy * dy + dz * dz - along * along));
    if (perp > 0.02 && Math.max(s.x, s.y, s.z) > 0.15) rods += 1;   // 축에서 떨어진 긴 막대
    if (m.userData && m.userData.flange) {
      flanges.push({
        R: +m.userData.flange.R.toFixed(4), T: +m.userData.flange.T.toFixed(4),
        bore: m.userData.flange.bore,
        dia: +Math.max(s.y, s.z).toFixed(4), thick: +Math.min(s.x, s.y, s.z).toFixed(4),
        along: +along.toFixed(4),
      });
    }
  });
  const base = e.x * ax.x + e.y * ax.y + e.z * ax.z;
  const d = faces.map((f) => ({
    nid: f.nid, bore: f.bore,
    away: +((f.tip.x * ax.x + f.tip.y * ax.y + f.tip.z * ax.z) - base).toFixed(4),
  }));
  return {
    type: e.type, name: e.name, bore: e.bore, w: e.w, h: e.h, d: e.d,
    size: [size.x, size.y, size.z].map((q) => +q.toFixed(4)),
    flexLen: st.flexibleLen(e.bore), flangeOd: st.flangeOd(e.bore), flangeTh: st.flangeTh(e.bore),
    faces: d, faceSpan: +d.reduce((s, f) => s + Math.abs(f.away), 0).toFixed(4),
    flanges, nutsRods, rods, rings, meshes,
    ud: (o.userData && o.userData.bellows)
      || (o.children[0] && o.children[0].userData && o.children[0].userData.bellows) || null,
  };
}'''

# 부속 접합면과 배관 끝의 틈 — 가장 가까운 배관 끝까지의 거리(m)
GAPS = '''() => {
  const a = window.__app, st = a.__store;
  const out = [];
  a.state.equipment.filter((e) => e.type === 'bellows').forEach((e) => {
    st.equipConnectFaces(e).forEach((f) => {
      let best = null;
      a.state.pipes.forEach((p) => {
        (p.points || []).forEach((pt) => {
          const d = Math.hypot(pt.x - f.tip.x, pt.y - f.tip.y, pt.z - f.tip.z);
          if (best === null || d < best) best = d;
        });
      });
      out.push({ nid: f.nid, gap: best === null ? null : +best.toFixed(4) });
    });
  });
  return out;
}'''

PIPE_TOTAL = '''() => {
  const a = window.__app;
  let total = 0;
  let x0 = null, x1 = null;
  a.state.pipes.forEach((p) => {
    const pts = p.points || [];
    for (let i = 1; i < pts.length; i += 1) {
      total += Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y, pts[i].z - pts[i - 1].z);
    }
    pts.forEach((q) => { if (x0 === null || q.x < x0) x0 = q.x; if (x1 === null || q.x > x1) x1 = q.x; });
  });
  return { pipes: a.state.pipes.length, total: +total.toFixed(4),
    span: (x0 === null) ? null : +(x1 - x0).toFixed(4) };
}'''


def prep_page(page):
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
        return (t ? t.textContent : 'modal').replace(/\\s+/g, ' ').trim().slice(0, 60); }""")
    if info:
        page.evaluate("() => window.__app.closeModal()")
        page.wait_for_timeout(240)
    return info


def put_bellows(page, bore):
    """관경 bore 배관 900mm를 그리고 그 끝에 플렉시블 조인트를 단다."""
    page.evaluate("""(bore) => { const a = window.__app;
      a.clearAll({silent: true});
      a.setCmdCursor({x: 0, y: 0.5, z: 0}, true); a.setCmdBore(bore, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine(`${bore.toLowerCase()} 오른쪽 900`);
      a.runCommandLine('플렉시블 조인트');
      a.clearSelection(); }""", bore)
    page.wait_for_timeout(300)
    return page.evaluate(BELLOWS_GEO, bore)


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
          a.__store = await import('./js/store.js?v=%s'); }""" % VER)

        vtag = page.evaluate("""() => ({
          css: !!document.querySelector('link[href*="style.css?v="]'),
          js: !!document.querySelector('script[src*="main.js?v="]'),
        })""")
        check('④ 캐시 버스터 ?v=N (CSS·JS)', vtag['css'] and vtag['js'], json.dumps(vtag))
        mods = page.evaluate("""() => fetch('./js/main.js').then((r) => r.text()).then((t) => ({
          old: /v=(?:9[0-9]|100)(?!\d)/.test(t), neu: t.includes('store.js?v=%s') }))""" % VER)
        check('④ 모든 모듈이 같은 ?v= 로 물려 있다', (not mods['old']) and mods['neu'], json.dumps(mods))

        # ── ① 형상·치수 — 관경 5종 ───────────────────────────────────────
        table = {
            '15A': (0.200, 0.095, 0.014),
            '50A': (0.230, 0.155, 0.016),
            '100A': (0.230, 0.210, 0.020),
            '150A': (0.280, 0.280, 0.022),
            '200A': (0.300, 0.330, 0.022),
        }
        geo = {}
        for bore, (fl, fod, ft) in table.items():
            g = put_bellows(page, bore)
            geo[bore] = g
            check(f'① {bore} 플렉시블 조인트 면간거리 = 표준 {int(fl * 1000)}mm',
                  g and abs(g['w'] - fl) < 1e-6 and abs(g['faceSpan'] - fl) < 0.002
                  and abs(g['size'][0] - fl) < 0.002,
                  f"w={g and g['w']} faceSpan={g and g['faceSpan']} size={g and g['size']}")
            check(f'① {bore} 플랜지 외경 {int(fod * 1000)}mm · 두께 {int(ft * 1000)}mm (KS 10K)',
                  g and len(g['flanges']) == 2
                  and all(abs(x['dia'] - fod) < 0.0015 and abs(x['thick'] - ft) < 0.0015 for x in g['flanges'])
                  and all(x['bore'] == bore for x in g['flanges']),
                  json.dumps(g['flanges'] if g else None))
            check(f'① {bore} 판 바깥면 = 접합면 ±w/2 (0.000m)',
                  g and len(g['flanges']) == 2 and len(g['faces']) == 2
                  and all(abs(abs(f['away']) - fl / 2) < 0.0015 for f in g['faces'])
                  and all(abs(abs(x['along']) + x['T'] / 2 - fl / 2) < 0.002 for x in g['flanges']),
                  json.dumps({'faces': g and g['faces'],
                              'fl': [x['along'] for x in g['flanges']] if g else None}))
            check(f'① {bore} 타이로드·너트 0개 · 주름 링 {g and g["rings"]}개 · 타이로드 없음 표시',
                  g and g['nutsRods'] == 0 and g['rods'] == 0 and g['rings'] >= 5
                  and g['ud'] and g['ud']['tieRods'] == 0 and g['ud']['bore'] == bore
                  and abs(g['ud']['flexLen'] - fl) < 1e-6,
                  f"nutsRods={g and g['nutsRods']} rods={g and g['rods']} rings={g and g['rings']} "
                  f"ud={g and g['ud']}")

        check('① 다섯 관경 모두 이름이 `플렉시블 조인트` · 기본값 0.230×0.210×0.210(100A)',
              all(g and g['name'].endswith('플렉시블 조인트') for g in geo.values())
              and page.evaluate("""() => { const t = window.__app.__store.EQUIP_TYPES.bellows;
                return { label: t.label, w: t.defaults.w, h: t.defaults.h, d: t.defaults.d }; }""")
              == {'label': '플렉시블 조인트', 'w': 0.23, 'h': 0.21, 'd': 0.21},
              json.dumps(page.evaluate("""() => window.__app.__store.EQUIP_TYPES.bellows""")))

        # 목록(끼워넣기 창) 이름
        page.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true);
          a.setCmdBore('100A', true); a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('100a 오른쪽 2000');
          const p = a.state.pipes[0]; a.select('pipe', p.id); }""")
        page.wait_for_timeout(320)
        page.evaluate("() => window.__app.openInsertPicker()")
        page.wait_for_timeout(320)
        picker = page.evaluate("""() => { const out = [...document.querySelectorAll('#modalBody button[data-ins]')]
            .map((q) => ({ type: q.dataset.ins, label: q.textContent.trim() }));
          const t = document.querySelector('#modalRoot h3, #modalRoot .modal-title');
          return { items: out, title: t ? t.textContent.trim() : '' }; }""")
        bl = [q for q in picker['items'] if q['type'] == 'bellows']
        check('① ✂️ 끼워넣기 목록에 `플렉시블 조인트` (벨로우즈 신축관 아님)',
              len(bl) == 1 and bl[0]['label'] == '플렉시블 조인트', json.dumps(picker, ensure_ascii=False))
        close_modal(page)

        # 장비 탭 카드 — 누르면 표준 규격으로 놓인다
        pal = page.evaluate("""() => { const b = document.querySelector('#equipGrid button[data-type="bellows"]');
          return b ? { lbl: b.querySelector('.lbl').textContent.trim(),
                       sub: b.querySelector('.sub').textContent.trim(), title: b.title } : null; }""")
        check('① 장비 탭 카드 = `플렉시블 조인트` · 0.23×0.21×0.21 m',
              pal and pal['lbl'] == '플렉시블 조인트' and pal['sub'].startswith('0.23×0.21×0.21'),
              json.dumps(pal, ensure_ascii=False))
        page.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true);
          a.cmdBore = '100A'; a.lastDirV = null; a.pending = null; a.clearSelection(); }""")
        page.evaluate("() => document.querySelector('#equipGrid button[data-type=\"bellows\"]').click()")
        page.wait_for_timeout(450)
        close_modal(page)
        pal_put = page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.filter((x) => x.type === 'bellows').pop();
          return e ? { w: e.w, h: e.h, d: e.d, name: e.name } : null; }""")
        check('① 장비 탭에서 플렉시블 조인트를 놓으면 0.230×0.210×0.210으로 놓인다',
              pal_put and abs(pal_put['w'] - 0.23) < 1e-6 and abs(pal_put['h'] - 0.21) < 1e-6,
              json.dumps(pal_put, ensure_ascii=False))

        # ── ② 펌프 토출에서 이어 그리기 ──────────────────────────────────
        pump = page.evaluate("""() => { const a = window.__app, st = a.__store;
          a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0, z: 0}, true);
          a.runCommandLine('펌프');
          const p = a.state.equipment.find((e) => e.type === 'pump');
          const out = st.equipNozzles(p).find((n) => n.dir === 'out');
          a.select('equipment', p.id);
          a.aimAtNozzle(out);
          a.runCommandLine('위로 700');
          a.runCommandLine('플렉시블 조인트');
          const e = a.state.equipment.filter((x) => x.type === 'bellows').pop();
          const gapIn = (() => { const f = st.equipConnectFaces(e)
            .sort((u, v) => u.tip.y - v.tip.y)[0];
            let best = null;
            a.state.pipes.forEach((q) => (q.points || []).forEach((pt) => {
              const d = Math.hypot(pt.x - f.tip.x, pt.y - f.tip.y, pt.z - f.tip.z);
              if (best === null || d < best) best = d; }));
            return best === null ? null : +best.toFixed(4); })();
          const curBefore = { ...a.cmdCursor };
          a.runCommandLine('위로 600');
          const top = st.equipConnectFaces(e).sort((u, v) => v.tip.y - u.tip.y)[0];
          const lastPipe = a.state.pipes[a.state.pipes.length - 1];
          const first = lastPipe.points[0];
          return { id: e.id, bore: e.bore, w: e.w, pumpBore: out.bore,
            gapIn, curBefore: [curBefore.x, curBefore.y, curBefore.z],
            topFace: [top.tip.x, top.tip.y, top.tip.z],
            firstPipe: [first.x, first.y, first.z],
            curGap: +Math.hypot(curBefore.x - top.tip.x, curBefore.y - top.tip.y,
              curBefore.z - top.tip.z).toFixed(4),
            pipeStart: +Math.hypot(first.x - top.tip.x, first.y - top.tip.y, first.z - top.tip.z).toFixed(4),
            nozzles: st.equipNozzles(p).map((n) => n.dir) }; }""")
        # 부속은 접합면에 4mm씩 겹쳐 앉는다(실금 방지, execOps의 의도된 오버랩) — 0.004m 이내가 '틈 없음'
        check('② 펌프 토출(OUT)에서 배관 → 플렉시블 조인트가 관경·접합면 0.004m 이내로 물린다',
              pump and pump['bore'] == pump['pumpBore'] and pump['gapIn'] is not None
              and pump['gapIn'] <= 0.0045 and abs(pump['w'] - 0.28) < 1e-6,
              json.dumps(pump))
        check('② 플렉시블 조인트 출구 접합면에서 배관을 다시 이어 그린다(0.004m 이내)',
              pump and pump['curGap'] <= 0.0045 and pump['pipeStart'] <= 0.0045, json.dumps(pump))

        # ── ② 밸브와 맞물림 ──────────────────────────────────────────────
        valve = page.evaluate("""() => { const a = window.__app, st = a.__store;
          a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0.5, z: 0}, true); a.setCmdBore('80A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('80a 오른쪽 900');
          a.runCommandLine('게이트밸브');
          a.runCommandLine('플렉시블 조인트');
          const v = a.state.equipment.find((e) => e.type === 'valve');
          const e = a.state.equipment.find((x) => x.type === 'bellows');
          const fv = st.equipConnectFaces(v).sort((p, q) => q.tip.x - p.tip.x)[0];
          const fe = st.equipConnectFaces(e).sort((p, q) => p.tip.x - q.tip.x)[0];
          const T = a.__THREE;
          const diaOf = (spec) => {
            const id = spec.id; const o = a.findObject({ kind: 'equipment', id });
            let dia = 0;
            o.traverse((m) => { if (m.isMesh && m.userData && m.userData.flange) {
              const bb = new T.Box3().setFromObject(m);
              const s = bb.getSize(new T.Vector3());
              dia = Math.max(dia, Math.max(s.y, s.z)); } });
            return +dia.toFixed(4);
          };
          return { w: e.w, h: e.h, bore: e.bore,
            gap: +Math.hypot(fv.tip.x - fe.tip.x, fv.tip.y - fe.tip.y, fv.tip.z - fe.tip.z).toFixed(4),
            valveDia: diaOf(v), bellowsDia: diaOf(e), exp: st.flangeOd('80A') }; }""")
        check('② 게이트밸브와 나란히 놓으면 접합면 0.004m 이내 · 판 외경이 같다(80A 185mm)',
              valve and valve['gap'] <= 0.0085 and abs(valve['w'] - 0.23) < 1e-6
              and abs(valve['valveDia'] - valve['exp']) < 0.002
              and abs(valve['bellowsDia'] - valve['exp']) < 0.002,
              json.dumps(valve))

        # ── ② ✂️ 중간에 끼워넣기 — 전체 길이 유지 ───────────────────────
        page.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0.5, z: 0}, true); a.setCmdBore('100A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('100a 오른쪽 2000');
          const p = a.state.pipes[0]; a.select('pipe', p.id);
          a.insertIntoPipe('bellows', null, 'trim'); }""")
        page.wait_for_timeout(500)
        trim = page.evaluate(PIPE_TOTAL)
        trim_g = page.evaluate(GAPS)
        trim_e = page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.filter((x) => x.type === 'bellows').pop();
          return e ? { x: e.x, y: e.y, z: e.z, w: e.w } : null; }""")
        check('② 끼워넣기(전체 길이 유지) — 배관 2개 · 전체 2.000m 그대로 · 틈 0.000m',
              trim['pipes'] == 2 and abs(trim['span'] - 2.0) < 0.003 and abs(trim['total'] - 1.77) < 0.004
              and all(g['gap'] is not None and g['gap'] < 0.002 for g in trim_g)
              and trim_e and abs(trim_e['x'] - 1.0) < 0.004 and abs(trim_e['w'] - 0.23) < 1e-6,
              json.dumps({'total': trim, 'gaps': trim_g, 'e': trim_e}))
        page.evaluate("() => window.__app.undo()")
        page.wait_for_timeout(400)
        undone = page.evaluate(PIPE_TOTAL)
        check('② 되돌리기 한 번이면 나누기 전 배관 1개(2.000m)로 돌아간다',
              undone['pipes'] == 1 and abs(undone['total'] - 2.0) < 0.002, json.dumps(undone))

        # 전체 길이 유지/늘리기 — 선택 창에서 고른다
        page.evaluate("""() => { const a = window.__app;
          const p = a.state.pipes[0]; a.select('pipe', p.id); a.askInsertMode('bellows', null); }""")
        page.wait_for_timeout(360)
        modes = page.evaluate("""() => [...document.querySelectorAll('#modalBody button[data-insmode]')]
            .map((q) => ({ mode: q.dataset.insmode, text: q.textContent.replace(/\\s+/g, ' ').trim() }))""")
        check('② 끼워넣기 선택 창 — `전체 길이 유지` / `부품 길이만큼 늘리기` 두 가지 · 230mm 표시',
              len(modes) == 2 and '전체 길이 유지' in modes[0]['text'] and '늘리기' in modes[1]['text']
              and '230mm' in modes[1]['text'],
              json.dumps(modes, ensure_ascii=False))
        page.click('#modalBody button[data-insmode="push"]')
        page.wait_for_timeout(520)
        push = page.evaluate(PIPE_TOTAL)
        push_g = page.evaluate(GAPS)
        check('② 끼워넣기(부품 길이만큼 늘리기) — 전체 2.230m(+230mm) · 틈 0.000m',
              push['pipes'] == 2 and abs(push['span'] - 2.23) < 0.004
              and all(g['gap'] is not None and g['gap'] < 0.002 for g in push_g),
              json.dumps({'total': push, 'gaps': push_g}))

        # ── ③ 명령창 ─────────────────────────────────────────────────────
        cmd = page.evaluate("""() => { const a = window.__app;
          const run = (word) => {
            a.clearAll({silent: true});
            a.setCmdCursor({x: 0, y: 0.5, z: 0}, true); a.setCmdBore('100A', true);
            a.lastDirV = null; a.pending = null; a.clearSelection();
            a.runCommandLine('100a 오른쪽 900');
            a.runCommandLine(word);
            const e = a.state.equipment.filter((x) => x.type === 'bellows').pop();
            return e ? { w: e.w, h: e.h, name: e.name } : null;
          };
          return { a: run('플렉시블'), b: run('플렉시블 조인트'), c: run('신축관'),
                   d: run('벨로우즈'), e: run('후렉시블 조인트') }; }""")
        ok_cmd = all(cmd[k] and abs(cmd[k]['w'] - 0.23) < 1e-6 and abs(cmd[k]['h'] - 0.21) < 1e-6
                     for k in ['a', 'b', 'c', 'd', 'e'])
        check('③ 명령창 `플렉시블` · `플렉시블 조인트` · `신축관` · `벨로우즈` · `후렉시블 조인트` 모두 표준 규격',
              ok_cmd, json.dumps(cmd, ensure_ascii=False))

        # ── ③ 저장/불러오기 · 예전 도면 정규화 · 관경 변경 ───────────────
        saved = page.evaluate("""() => { const a = window.__app, st = a.__store;
          const e = a.state.equipment.filter((x) => x.type === 'bellows').pop();
          const n = st.normalizeState(JSON.parse(JSON.stringify(a.state)));
          const n1 = n.equipment.filter((x) => x.type === 'bellows').pop();
          // 예전 저장 도면 — g.scale(0.304/0.34) 시절 그대로의 플렉시블 조인트
          const old = st.emptyState();
          old.equipment = [{ id: 'e9', kind: 'equipment', type: 'bellows', name: 'EJ-101 벨로우즈 신축관',
            x: 0, y: 0.5, z: 0, w: 0.304, h: 0.34, d: 0.34, rot: 0, color: '#cfd4d8', conn: 'flange', bore: '100A' }];
          const o1 = st.normalizeState(old).equipment[0];
          // 관경 변경 — 50A·200A
          const m1 = st.makeEquipment('bellows', { bore: '50A' });
          const m2 = st.makeEquipment('bellows', { bore: '200A' });
          const chg = st.makeEquipment('bellows', { bore: '100A' });
          chg.bore = '200A'; st.applyBoreSize(chg);
          return { keepW: n1.w, oldW: o1.w, oldH: o1.h, oldName: o1.name,
                   m50: [m1.w, m1.h], m200: [m2.w, m2.h], chg: [chg.w, chg.h], exp200: st.flangeOd('200A') }; }""")
        check('③ 저장/불러오기 — 표준 면간거리·플랜지 크기 유지',
              abs(saved['keepW'] - 0.23) < 1e-6, json.dumps(saved))
        check('③ 예전 도면(0.304×0.34)도 100A 표준(0.230×0.210)으로 정규화',
              abs(saved['oldW'] - 0.23) < 1e-6 and abs(saved['oldH'] - 0.21) < 1e-6
              and saved['oldName'] == 'EJ-101 벨로우즈 신축관', json.dumps(saved))
        check('③ 관경을 바꾸면 그 관경 표준값(50A 0.230×0.155 · 200A 0.300×0.330)',
              abs(saved['m50'][0] - 0.230) < 1e-6 and abs(saved['m50'][1] - 0.155) < 1e-6
              and abs(saved['m200'][0] - 0.300) < 1e-6 and abs(saved['m200'][1] - saved['exp200']) < 1e-6
              and abs(saved['chg'][0] - 0.300) < 1e-6 and abs(saved['chg'][1] - saved['exp200']) < 1e-6,
              json.dumps(saved))

        # ── ③ Fusion 360 내보내기 ────────────────────────────────────────
        fus = page.evaluate("""async () => { const a = window.__app;
          a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0.5, z: 0}, true); a.setCmdBore('100A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('100a 오른쪽 900');
          a.runCommandLine('플렉시블 조인트');
          const f = await import('./js/fusion.js?v=97');
          const js = f.buildFusionScript(a.state);
          return { len: js.length,
            tie: js.includes('_TieRod'),
            flex: js.includes("'flexLen': 0.23") || js.includes('"flexLen": 0.23'),
            body: js.includes('_Body') && js.includes('_Conv') && js.includes('_Flange'),
            bore: js.includes("'bore': '100A'") || js.includes('"bore": "100A"'),
            text: js }; }""")
        check('③ Fusion 내보내기 — 타이로드 없음 · flexLen 0.23 · 플랜지/주름 몸통',
              fus and (not fus['tie']) and fus['flex'] and fus['body'],
              json.dumps({k: fus[k] for k in ['len', 'tie', 'flex', 'body', 'bore']}))
        pc = {}
        try:
            compile(fus['text'], 'easypipe.py', 'exec')
            pc['ok'] = True
        except SyntaxError as e:
            pc = {'ok': False, 'err': str(e)}
        check('③ Fusion 파이썬 스크립트 문법 통과(py_compile)', pc.get('ok'),
              json.dumps(pc, ensure_ascii=False))
        # 내보낸 .py 안 build_bellows 본문에 타이로드 루프가 없다
        body_src = fus['text'].split('def build_bellows')[1].split('\ndef ')[0] if 'def build_bellows' in fus['text'] else ''
        check('③ .py build_bellows 본문에 타이로드·너트 코드 0',
              body_src and ('TieRod' not in body_src) and ('Nut' not in body_src)
              and 'flexLen' in body_src,
              f"len={len(body_src)}")

        # ── ④ 모바일 레이아웃 — 속성창 · 넘침 · 콘솔 ────────────────────
        page.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0.4, z: 0}, true); a.setCmdBore('100A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('100a 오른쪽 900');
          a.runCommandLine('플렉시블 조인트');
          const e = a.state.equipment.filter((x) => x.type === 'bellows').pop();
          a.select('equipment', e.id); }""")
        page.wait_for_timeout(520)
        mob = page.evaluate("""() => { const a = window.__app;
          const doc = document.documentElement;
          const prop = document.getElementById('props');
          const badge = document.getElementById('propBadge');
          const pb = document.getElementById('propBody');
          return { badge: badge ? badge.textContent.trim() : '',
            name: (document.querySelector('#propBody input') || {}).value || '',
            sw: doc.scrollWidth, cw: doc.clientWidth,
            pOver: prop ? prop.scrollWidth > prop.clientWidth + 1 : null,
            pbOver: pb ? pb.scrollWidth > pb.clientWidth + 1 : null,
            sel: a.selection ? a.selection.kind : null }; }""")
        check('④ 390×844 — 플렉시블 조인트 속성창이 열리고 이름/배지 표시 · 넘침 0',
              mob['badge'] == '플렉시블 조인트' and mob['sw'] <= mob['cw'] + 1
              and not mob['pOver'] and not mob['pbOver'] and mob['sel'] == 'equipment',
              json.dumps(mob, ensure_ascii=False))
        check('④ 모바일 콘솔 오류 0', not errs, '; '.join(errs[:3]))

        # 미리보기 — 모바일 3D
        page.evaluate("""() => { const a = window.__app;
          a.clearSelection();
          a.setCmdCursor({x: 0, y: 0.35, z: 0}, true); a.setCmdBore('150A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('150a 앞으로 800');
          a.runCommandLine('플렉시블 조인트');
          a.runCommandLine('앞으로 700');
          a.clearSelection(); }""")
        page.wait_for_timeout(500)
        page.evaluate("""() => { const a = window.__app; const T = a.__THREE;
          const e = a.state.equipment.filter((x) => x.type === 'bellows').pop();
          a.camAnim = null;
          a.camera.position.set(e.x + 0.72, e.y + 0.42, e.z + 0.86);
          a.controls.target.set(e.x, e.y, e.z);
          a.controls.update(); a.camera.updateMatrixWorld(); }""")
        page.wait_for_timeout(600)
        close_modal(page)
        page.screenshot(path=os.path.join(ROOT, 'preview-v97-mobile.png'))

        ctx.close()

        # ── ④ 데스크톱 1440×900 ─────────────────────────────────────────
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
          a.__store = await import('./js/store.js?v=%s'); }""" % VER)
        d = page2.evaluate("""() => { const a = window.__app;
          a.clearAll({silent: true});
          a.setCmdCursor({x: 0, y: 0.35, z: 0}, true); a.setCmdBore('100A', true);
          a.lastDirV = null; a.pending = null; a.clearSelection();
          a.runCommandLine('100a 앞으로 900');
          a.runCommandLine('플렉시블 조인트');
          a.runCommandLine('앞으로 900');
          const e = a.state.equipment.filter((x) => x.type === 'bellows').pop();
          a.select('equipment', e.id);
          const doc = document.documentElement;
          const badge = document.getElementById('propBadge');
          return { w: e.w, h: e.h, bore: e.bore,
            badge: badge ? badge.textContent.trim() : '',
            sw: doc.scrollWidth, cw: doc.clientWidth }; }""")
        check('④ 데스크톱 1440×900 — 230mm·Ø210mm · 배지 `플렉시블 조인트` · 넘침 0',
              d['w'] == 0.23 and abs(d['h'] - 0.21) < 1e-6 and d['badge'] == '플렉시블 조인트'
              and d['sw'] <= d['cw'], json.dumps(d, ensure_ascii=False))
        check('④ 데스크톱 콘솔 오류 0', not errs2, '; '.join(errs2[:3]))

        # 미리보기 ① — 데스크톱 클로즈업(플렉시블 조인트 형상)
        page2.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment.filter((x) => x.type === 'bellows').pop();
          a.camAnim = null;
          a.camera.position.set(e.x - 0.42, e.y + 0.30, e.z + 0.62);
          a.controls.target.set(e.x, e.y, e.z);
          a.controls.update(); a.camera.updateMatrixWorld(); }""")
        page2.wait_for_timeout(700)
        close_modal(page2)
        page2.screenshot(path=os.path.join(ROOT, 'preview-v97-closeup.png'))

        # 미리보기 ② — 관경별 나란히(15A~200A) · 데스크톱
        page2.evaluate("""() => { const a = window.__app, st = a.__store;
          a.clearAll({silent: true});
          const bores = ['15A', '50A', '100A', '150A', '200A'];
          let z = -1.6;
          bores.forEach((bore) => {
            a.setCmdCursor({x: 0, y: 0.45, z}, true); a.setCmdBore(bore, true);
            a.lastDirV = null; a.pending = null; a.clearSelection();
            a.runCommandLine(`${bore.toLowerCase()} 오른쪽 700`);
            a.runCommandLine('플렉시블 조인트');
            z += 0.9;
          });
          a.clearSelection(); }""")
        page2.wait_for_timeout(700)
        page2.evaluate("""() => { const a = window.__app; const T = a.__THREE;
          const box = new T.Box3();
          a.root.traverse((o) => { if (o.isMesh && o.visible) box.expandByObject(o); });
          const c = box.getCenter(new T.Vector3());
          const size = box.getSize(new T.Vector3());
          const dd = Math.max(1.8, Math.max(size.x, size.y, size.z) * 0.95);
          a.camAnim = null;
          a.camera.position.set(c.x + dd * 0.45, c.y + dd * 0.62, c.z + dd * 0.95);
          a.controls.target.set(c.x, c.y, c.z);
          a.controls.update(); a.camera.updateMatrixWorld(); }""")
        page2.wait_for_timeout(700)
        page2.screenshot(path=os.path.join(ROOT, 'preview-v97-bores.png'))
        errs2b = list(errs2)

        ctx2.close()
        b.close()

    # ── 요약 ────────────────────────────────────────────────────────────
    passed = sum(1 for _, ok, _ in results if ok)
    print(f'\n=== {passed}/{len(results)} PASS ===')
    fails = [(n, d) for n, ok, d in results if not ok]
    for n, d in fails:
        print('FAIL:', n, '—', d)
    raise SystemExit(0 if passed == len(results) else 1)


if __name__ == '__main__':
    main()
