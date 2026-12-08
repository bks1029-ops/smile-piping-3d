#!/usr/bin/env python3
"""v103 검증 — 이지배관 2D 평면·정면·측면 CAD 치수 · 4방향 조이스틱 · P&ID 흐름 전개.

사용자 피드백(2026-12-08):
  · "길이랑 크기 숫자가 너무 커 / 치수가 파이프 바쪽으로 그려져야 하는거 아니야? 캐드 도면 참고해서"
  · "평면도만 볼수 있는거야? 그리고 방향키 조이스틱이 없네?"
  · "이게 맞아? 난 이해가 안되는데" (P&ID 가 사각형으로 꼬임)

검사:
 ① 2D 평면: 글자 겹침 0 · 글자 ≤ 11px · 치수선이 배관 바깥(보조선 + 치수선 + 화살촉)
 ② 정면/측면 전환: 같은 데이터가 X-EL / Z-EL 로 투영되고, 깊이 구간은 끊김 표시
 ③ 2D 4방향 조이스틱: 뷰마다 축이 맞는 방향으로 배관이 그려진다(EL/Z 변화 포함)
 ④ P&ID: 흐름 순서 일자 전개(u 단조 증가) · 사각형 루프 없음 · 태그/심볼 겹침 0
 ⑤ UI 겹침 0px(조이스틱·2D 바·명령창) · 가로 넘침 0 · 콘솔 오류 0 · DWG/DXF 버튼
"""
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8804
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = '103'
SHOTS = []
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


# 사용자 장면 — ㄷ자 + 수직 배관(50A, 1000mm), 캡처와 같은 모양
SCENE_A = """
() => {
  const a = window.__app;
  const store = a.__store;
  const mk = (bore, pts, name) => store.makePipe({ bore, name, points: pts });
  a.state.pipes = [
    mk('50A', [{x:0,y:1.5,z:0},{x:1,y:1.5,z:0}], '배관'),
    mk('50A', [{x:1,y:1.5,z:0},{x:1,y:1.5,z:1}], '배관'),
    mk('50A', [{x:1,y:1.5,z:1},{x:1,y:2.5,z:1}], '배관'),
    mk('50A', [{x:1,y:2.5,z:1},{x:0,y:2.5,z:1}], '배관'),
  ];
  a.state.equipment = [];
  a.state.name = 'ㄷ자 시험 배관';
  a.rebuild();
  return a.state.pipes.length;
}
"""

# P&ID 장면 — 탱크 → 밸브 → 레듀샤 → 밸브 → 탱크 + 계기 + 분기
SCENE_B = """
() => {
  const a = window.__app;
  const store = a.__store;
  const tanks = [
    store.makeEquipment('tank', { x: 0, y: 0, z: 0, w: 1.2, d: 1.2, h: 1.6, name: 'T-101' }),
    store.makeEquipment('tank', { x: 6, y: 0, z: 0, w: 1.2, d: 1.2, h: 1.6, name: 'T-102' }),
  ];
  const y = 1.2;
  const pipes = [
    store.makePipe({ bore: '100A', points: [{x:0.6,y,z:0},{x:2.0,y,z:0}] }),
    store.makePipe({ bore: '100A', points: [{x:2.0,y,z:0},{x:3.4,y,z:0}] }),
    store.makePipe({ bore: '100A', points: [{x:3.4,y,z:0},{x:5.4,y,z:0}] }),
    // 위로 솟는 라이저 + 다시 수평(분기 흐름)
    store.makePipe({ bore: '50A', points: [{x:3.4,y,z:0},{x:3.4,y:2.2,z:0}] }),
    store.makePipe({ bore: '50A', points: [{x:3.4,y:2.2,z:0},{x:3.4,y:2.2,z:1.6}] }),
  ];
  const eqs = [
    store.makeEquipment('ball', { bore: '100A', x: 1.0, y, z: 0 }),
    store.makeEquipment('reducer', { bore1: '100A', bore2: '80A', x: 2.6, y, z: 0 }),
    store.makeEquipment('valve', { bore: '80A', x: 4.2, y, z: 0 }),
    store.makeEquipment('gauge', { bore: '100A', x: 1.6, y, z: 0 }),
  ];
  a.state.pipes = pipes;
  a.state.equipment = tanks.concat(eqs);
  a.state.name = 'P&ID 시험 계통';
  a.rebuild();
  return { pipes: pipes.length, eq: a.state.equipment.length };
}
"""

OVERLAP = """
(mode) => {
  const a = window.__app;
  a.setMode(mode, true);
  const t = a.twoD;
  t._boxLog = [];
  t.draw();
  const boxes = t._boxLog.slice();
  t._boxLog = null;
  const obb = (b) => {
    const u = [Math.cos(b.ang), Math.sin(b.ang)], v = [-Math.sin(b.ang), Math.cos(b.ang)];
    return { b, u, v };
  };
  const hit = (A, B, pad) => {
    const dx = B.b.cx - A.b.cx, dy = B.b.cy - A.b.cy;
    for (const [nx, ny] of [A.u, A.v, B.u, B.v]) {
      const ra = Math.abs(A.b.w / 2 * (A.u[0] * nx + A.u[1] * ny)) + Math.abs(A.b.h / 2 * (A.v[0] * nx + A.v[1] * ny));
      const rb = Math.abs(B.b.w / 2 * (B.u[0] * nx + B.u[1] * ny)) + Math.abs(B.b.h / 2 * (B.v[0] * nx + B.v[1] * ny));
      if (Math.abs(dx * nx + dy * ny) >= ra + rb - (pad || 1)) return false;
    }
    return true;
  };
  const O = boxes.map(obb);
  const pairs = [];
  for (let i = 0; i < O.length; i += 1) {
    for (let j = i + 1; j < O.length; j += 1) {
      if (hit(O[i], O[j], 1)) pairs.push([boxes[i].s, boxes[j].s]);
    }
  }
  return {
    count: boxes.length,
    overlaps: pairs.slice(0, 10),
    overlapN: pairs.length,
    texts: boxes.map((b) => b.s),
    maxPx: Math.round(Math.max(0, ...boxes.map((b) => b.h)) * 10) / 10,
  };
}
"""

GEO = """
(view) => {
  const a = window.__app;
  const s = a.__dxf.buildPlan(a.state, { dimAll: true, view });
  const pts = (p) => (p.k === 'l' ? [p.a, p.b] : p.pts || [p.p]);
  let dimTexts = [], dimLines = [], pipeLines = [], texts = [], arrows = 0;
  s.prims.forEach((p) => {
    if (p.k === 't') {
      texts.push(p.s);
      if (p.layer === 'DIM') dimTexts.push({ s: p.s, p: p.p, rot: p.rot });
    }
    if (p.k === 'l' && p.layer === 'DIM') dimLines.push([p.a, p.b]);
    if (p.k === 'f' && p.layer === 'DIM') arrows += 1;
    if (p.k !== 'l' && p.k !== 'p') return;
    if (p.layer === 'PIPE') pipeLines.push(pts(p));
  });
  return { dimTexts, dimLines: dimLines.length, pipeLines, texts, arrows };
}
"""


def d_point_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0 if L2 < 1e-12 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return ((p[0] - (a[0] + dx * t)) ** 2 + (p[1] - (a[1] + dy * t)) ** 2) ** 0.5


def min_dist_to_pipes(pt, pipe_lines):
    best = 9e9
    for poly in pipe_lines:
        for i in range(1, len(poly)):
            best = min(best, d_point_seg(pt, poly[i - 1], poly[i]))
    return best


def main():
    os.chdir(ROOT)
    handler = functools.partial(Handler, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(f'{BASE}index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
            localStorage.setItem('smilePiping3D.mode', 'plan');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(900)
        page.evaluate("""async () => {
          const a = window.__app;
          a.__store = await import('./js/store.js?v=103');
          a.__dxf = await import('./js/dxf.js?v=103');
          try { a.closeModal(); } catch (e) {}
          try { a.setTutorial(false); } catch (e) {}
          try { a.setViewbar(false); } catch (e) {}
        }""")

        # ══ ① 사용자 장면 · 2D 평면 ═════════════════════════════════════════
        n = page.evaluate(SCENE_A)
        check('장면 A(ㄷ자+라이저 50A) 구성', n == 4, f'배관 {n}')
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.twoD.showDims = true; a.twoD.fit(); }")
        page.wait_for_timeout(450)
        top = page.evaluate(OVERLAP, 'plan')
        check('2D 평면 글자 겹침 0', top['overlapN'] == 0, f"글자 {top['count']}개 · 겹침 {top['overlapN']}쌍 {top['overlaps'][:4]}")
        check('2D 글자 크기 ≤ 11px (작고 단정)', top['maxPx'] <= 11.1, f"최대 {top['maxPx']}px")
        geo = page.evaluate(GEO, 'top')
        check('치수선·보조선·화살촉 있음', geo['dimLines'] >= 9 and geo['arrows'] >= 6,
              f"치수 레이어 선 {geo['dimLines']}개 · 화살촉 {geo['arrows']}개")
        dim_txt = [d for d in geo['dimTexts'] if d['s'] == '1,000']
        check('치수 숫자 3개(1,000 ×3)', len(dim_txt) == 3, str([d['s'] for d in geo['dimTexts']]))
        far = [(d['s'], round(min_dist_to_pipes(d['p'], geo['pipeLines']), 3)) for d in dim_txt]
        check('치수 숫자가 배관 바깥(≥0.10m)', all(x[1] >= 0.10 for x in far), str(far))
        check('관경 라벨 50A 있음', sum(1 for t in geo['texts'] if t == '50A') >= 2,
              str(sorted({t for t in geo['texts'] if t.endswith('A')})))
        check('EL/BOP 라벨 있음', any(t.startswith('EL +') for t in geo['texts']) and any('BOP' in t for t in geo['texts']),
              str([t for t in geo['texts'] if t.startswith('EL') or 'BOP' in t]))
        p1 = f'{ROOT}/preview-v103-2d-top.png'
        page.screenshot(path=p1)
        SHOTS.append(p1)

        # ══ ② 정면 · 측면 ═══════════════════════════════════════════════════
        page.evaluate("() => { const a=window.__app; a.twoD.setView('front'); a.twoD.fit(); }")
        page.wait_for_timeout(400)
        fr = page.evaluate(OVERLAP, 'plan')
        check('2D 정면 글자 겹침 0', fr['overlapN'] == 0, f"겹침 {fr['overlapN']}쌍 {fr['overlaps'][:4]}")
        gf = page.evaluate(GEO, 'front')
        check('정면 = X·높이 투영 (라이저 1,000 세로)', '1,000' in [d['s'] for d in gf['dimTexts']],
              str([(d['s'], d['rot']) for d in gf['dimTexts']]))
        check('정면에 깊이 구간 표시(Z±)', any(t.startswith('Z') for t in gf['texts']), str([t for t in gf['texts'] if t.startswith('Z')]))
        p2 = f'{ROOT}/preview-v103-2d-front.png'
        page.screenshot(path=p2)
        SHOTS.append(p2)
        page.evaluate("() => { const a=window.__app; a.twoD.setView('side'); a.twoD.fit(); }")
        page.wait_for_timeout(400)
        sd = page.evaluate(OVERLAP, 'plan')
        check('2D 측면 글자 겹침 0', sd['overlapN'] == 0, f"겹침 {sd['overlapN']}쌍 {sd['overlaps'][:4]}")
        gs = page.evaluate(GEO, 'side')
        check('측면에 X± 깊이 표시', any(t.startswith('X') for t in gs['texts']), str([t for t in gs['texts'] if t.startswith('X')]))
        p3 = f'{ROOT}/preview-v103-2d-side.png'
        page.screenshot(path=p3)
        SHOTS.append(p3)

        # ══ ③ 2D 4방향 조이스틱 ══════════════════════════════════════════════
        tap = """
        (args) => {
          const a = window.__app;
          a.setMode('plan', true);
          a.twoD.setView(args.view);
          const before = a.state.pipes.length;
          const last = a.state.pipes[a.state.pipes.length - 1];
          const end = last.points[last.points.length - 1];
          a.twoD.anchor = a.twoD.fromWorld(end, undefined);
          const btn = document.querySelector(`#twoPad [data-tpdir="${args.dir}"]`);
          btn.click();
          const np = a.state.pipes[a.state.pipes.length - 1];
          const p0 = np.points[0], p1 = np.points[np.points.length - 1];
          return { grew: a.state.pipes.length === before + 1, end, p0, p1, step: a.twoD.step };
        }
        """
        # 이음 자리에는 엘보가 서면서 시작점이 엘보 면만큼 당겨진다 — 끝점이 이어 그은 자리인지로 본다.
        def moved(r, dx=0, dy=0, dz=0):
            e, p1 = r['end'], r['p1']
            return (abs(p1['x'] - e['x'] - dx) < 0.02 and abs(p1['y'] - e['y'] - dy) < 0.02
                    and abs(p1['z'] - e['z'] - dz) < 0.02)

        page.evaluate("() => { const a=window.__app; a.twoD.step = 1; a.twoD.setView('top'); }")
        r = page.evaluate(tap, {'view': 'top', 'dir': '1:0'})
        check('평면 →  : X +1,000', r['grew'] and moved(r, dx=1.0), json.dumps(r['end']) + ' → ' + json.dumps(r['p1']))
        r = page.evaluate(tap, {'view': 'top', 'dir': '0:1'})
        check('평면 ↓  : Z +1,000 (높이 그대로)', r['grew'] and moved(r, dz=1.0), json.dumps(r['p1']))
        r = page.evaluate(tap, {'view': 'front', 'dir': '0:-1'})
        check('정면 ↑  : 높이(Y) +1,000', r['grew'] and moved(r, dy=1.0), json.dumps(r['end']) + ' → ' + json.dumps(r['p1']))
        r = page.evaluate(tap, {'view': 'front', 'dir': '1:0'})
        check('정면 →  : X +1,000 (높이 그대로)', r['grew'] and moved(r, dx=1.0), json.dumps(r['p1']))
        r = page.evaluate(tap, {'view': 'side', 'dir': '0:1'})
        check('측면 ↓  : 높이(Y) -1,000', r['grew'] and moved(r, dy=-1.0), json.dumps(r['end']) + ' → ' + json.dumps(r['p1']))
        r = page.evaluate(tap, {'view': 'side', 'dir': '-1:0'})
        check('측면 ←  : Z -1,000 (높이 그대로)', r['grew'] and moved(r, dz=-1.0), json.dumps(r['p1']))
        check('조이스틱 버튼 4개 + 길이 칩', page.evaluate("() => document.querySelectorAll('#twoPad [data-tpdir]').length") == 4,
              str(page.evaluate("() => [...document.querySelectorAll('#twoPad [data-tpdir]')].map(b=>b.dataset.tpdir)")))
        check('보기 방향 버튼 3개(평면·정면·측면)', page.evaluate("() => document.querySelectorAll('#twoViews [data-view]').length") == 3)

        # ══ ④ P&ID ══════════════════════════════════════════════════════════
        page.evaluate(SCENE_B)
        page.evaluate("() => { const a=window.__app; a.setMode('pid', true); a.twoD.fit(); }")
        page.wait_for_timeout(500)
        pid = page.evaluate(OVERLAP, 'pid')
        check('P&ID 글자 겹침 0', pid['overlapN'] == 0, f"글자 {pid['count']}개 · 겹침 {pid['overlapN']}쌍 {pid['overlaps'][:5]}")
        check('P&ID 글자 크기 ≤ 11px', pid['maxPx'] <= 11.1, f"{pid['maxPx']}px")
        pidgeo = page.evaluate("""() => {
          const a = window.__app;
          const s = a.__dxf.buildPid(a.state, {});
          const chains = [];
          a.__dxf.developPid(a.state).forEach((c) => chains.push(c.pts.length));
          const lines = s.prims.filter((p) => p.k === 'p' && p.layer === 'PIPE' && p.pts && p.pts.length >= 2);
          const info = lines.map((p) => {
            let mono = true, back = 0, vert = 0;
            for (let i = 1; i < p.pts.length; i += 1) {
              const dx = p.pts[i][0] - p.pts[i - 1][0];
              const dy = p.pts[i][1] - p.pts[i - 1][1];
              if (dx < -1e-6) { mono = false; back += 1; }
              if (Math.abs(dx) < 0.02 && Math.abs(dy) > 0.2) vert += 1;
            }
            const xs = p.pts.map((q) => q[0]);
            return { n: p.pts.length, mono, back, vert, len: Math.max(...xs) - Math.min(...xs) };
          });
          return { chains, lines: info, count: lines.length };
        }""")
        check('P&ID 흐름 순서 일자 전개(왼→오른쪽 단조)', pidgeo['count'] >= 1 and all(l['mono'] for l in pidgeo['lines']),
              json.dumps(pidgeo['lines'])[:220])
        check('P&ID 세로(높이) 구간 있음', sum(l['vert'] for l in pidgeo['lines']) >= 1, json.dumps(pidgeo['lines'])[:200])
        check('P&ID 라인 번호 L-101…', any(t.startswith('L-') for t in pid['texts']), str([t for t in pid['texts'] if t.startswith('L-')]))
        check('P&ID 밸브·레듀샤·계기 태그', sum(1 for t in pid['texts'] if t in ('PI', 'TI', 'FI')) >= 1
              and any('밸브' in t or 'Ball' in t for t in pid['texts']), str(pid['texts'])[:240])
        check('P&ID 입구/출구 표시', '입구' in pid['texts'] and '출구' in pid['texts'], str(pid['texts'])[:120])
        p4 = f'{ROOT}/preview-v103-2d-pid.png'
        page.screenshot(path=p4)
        SHOTS.append(p4)

        # ══ ⑤ UI 겹침·넘침·버튼 ══════════════════════════════════════════════
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.twoD.fit(); }")
        page.wait_for_timeout(400)
        rects = page.evaluate("""() => {
          const r = (s) => { const e = document.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect();
            return { x: b.x, y: b.y, w: b.width, h: b.height, vis: !!(b.width && b.height) }; };
          return { pad: r('#twoPad'), bar: r('#twoBar'), cmd: r('#cmdForm') };
        }""")
        def overlap(a, b):
            if not a or not b or not a['vis'] or not b['vis']:
                return 0
            dx = min(a['x'] + a['w'], b['x'] + b['w']) - max(a['x'], b['x'])
            dy = min(a['y'] + a['h'], b['y'] + b['h']) - max(a['y'], b['y'])
            return max(0, dx) * max(0, dy)
        check('조이스틱 ↔ 2D 도구 바 겹침 0', overlap(rects['pad'], rects['bar']) == 0, json.dumps(rects))
        check('조이스틱 ↔ 명령창 겹침 0', overlap(rects['pad'], rects['cmd']) == 0, '')
        check('2D 바 ↔ 명령창 겹침 0', overlap(rects['bar'], rects['cmd']) == 0, '')
        check('조이스틱 화면 안', rects['pad']['x'] >= 0 and rects['pad']['y'] >= 0, json.dumps(rects['pad']))
        over = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check('390px 가로 넘침 0', over <= 0, f'{over}px')
        btns = page.evaluate("""() => ({ dxf: !!document.querySelector('#dxfOutBtn'), dwg: !!document.querySelector('#dwgOutBtn'),
          dxfIn: !!document.querySelector('#dxfInBtn'), dwgIn: !!document.querySelector('#dwgInBtn') })""")
        check('DXF/DWG 입출력 버튼 4개', all(btns.values()), json.dumps(btns))
        d = page.evaluate("""() => {
          const a = window.__app;
          const s = a.__dxf.buildPlan(a.state, { dimAll: true, view: 'top' });
          const txt = a.__dxf.toDXF(s.prims, { title: 'v103' });
          return { len: txt.length, head: txt.slice(0, 40), acad: txt.includes('AC1024') };
        }""")
        check('DXF 내보내기(AC1024)', d['acad'] and d['len'] > 500, f"{d['len']}B")
        check('콘솔 오류 0', not errors, str(errors[:3]))

        # ══ ⑥ 데스크톱 ══════════════════════════════════════════════════════
        page.set_viewport_size({'width': 1440, 'height': 900})
        page.evaluate("() => { const a=window.__app; a.twoD.fit(); }")
        page.wait_for_timeout(400)
        wide = page.evaluate(OVERLAP, 'plan')
        check('데스크톱 2D 겹침 0', wide['overlapN'] == 0, f"겹침 {wide['overlapN']}쌍")
        pw2 = f'{ROOT}/preview-v103-2d-desktop.png'
        page.screenshot(path=pw2)
        SHOTS.append(pw2)
        wid = page.evaluate(OVERLAP, 'pid')
        check('데스크톱 P&ID 겹침 0', wid['overlapN'] == 0, f"겹침 {wid['overlapN']}쌍")
        pp = f'{ROOT}/preview-v103-pid-desktop.png'
        page.screenshot(path=pp)
        SHOTS.append(pp)
        browser.close()
    httpd.shutdown()

    ok = sum(1 for r in results if r[1])
    print(f'\n{ok}/{len(results)} PASS')
    print('미리보기: ' + ', '.join(SHOTS))
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
