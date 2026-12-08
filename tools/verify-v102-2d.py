#!/usr/bin/env python3
"""v102 검증 — 2D 평면 · P&ID 겹침/가독성 (Playwright 실브라우저, 390×844).

사용자가 2026-12-08 07:50에 보낸 화면 그대로 재현한다:
  열교환기(3,000×3,000) + 다중 배관(50A/80A/150A) + 밸브·PG·TG,
  자동 이름(`PL-003 새 배관`)이 붙은 채로 2D 평면·P&ID 에서 글자와 심볼이 겹치는 장면.

 ① 2D 평면: 글자·치수·장비명이 한 쌍도 겹치지 않는다(회전 글자까지 OBB 로 검사)
 ② `새 배관` 기본 이름은 도면에 찍히지 않고 관경·높이만 남는다
 ③ P&ID: 라인별 레인 오프셋으로 세로줄이 갈라지고, PI·밸브·L-10x 태그가 겹치지 않는다
 ④ 라벨 중복 없음 · 콘솔 오류 0 · 가로 넘침 0 · 미리보기 스크린샷
"""
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8803
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = '102'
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


SCENE = """
() => {
  const a = window.__app;
  const store = a.__store;
  // 열교환기 3,000×3,000 (평면 발자국 3×0.75 → d 를 3.0 으로)
  const hx = store.makeEquipment('hx', { x: 3.0, y: 0, z: 3.0, w: 3.0, d: 3.0, h: 0.75, name: '열교환기' });
  const mk = (bore, name, pts) => store.makePipe({ bore, name, points: pts });
  const y = 1.5;
  // 같은 평면선을 따라 깊이만 다른 배관 3본(사용자 화면의 PL-003/PL-002 중복 원인)
  const pipes = [
    mk('80A', 'PL-003 새 배관', [{ x: 1.5, y, z: 3.0 }, { x: 4.2, y, z: 3.0 }]),
    mk('80A', 'PL-003 새 배관', [{ x: 1.5, y, z: 3.2 }, { x: 4.2, y, z: 3.2 }]),
    mk('150A', 'PL-002 새 배관', [{ x: 1.5, y: y + 0.4, z: 3.4 }, { x: 4.2, y: y + 0.4, z: 3.4 }]),
    // 수직 라이저 — 같은 자리에서 위로 꺾인다
    mk('50A', 'PL-006 새 배관', [{ x: 3.0, y: 1.5, z: 2.6 }, { x: 3.0, y: 3.2, z: 2.6 }]),
    mk('50A', 'PL-006 새 배관', [{ x: 3.05, y: 1.5, z: 2.65 }, { x: 3.05, y: 2.8, z: 2.65 }]),
    mk('80A', 'PL-004 새 배관', [{ x: 1.2, y: 1.9, z: 1.6 }, { x: 4.6, y: 1.9, z: 1.6 }]),
    // 사용자가 직접 이름을 바꾼 배관 — 이름이 보여야 한다
    mk('100A', '냉각수 공급', [{ x: 1.2, y: 2.3, z: 1.2 }, { x: 4.6, y: 2.3, z: 1.2 }]),
  ];
  const eqs = [
    store.makeEquipment('ball', { bore: '80A', x: 2.0, y, z: 3.0 }),
    store.makeEquipment('valve', { bore: '80A', x: 3.6, y, z: 3.0 }),
    store.makeEquipment('gauge', { bore: '80A', x: 2.6, y, z: 3.0 }),
    store.makeEquipment('gauge', { bore: '80A', x: 2.6, y, z: 3.2 }),
    store.makeEquipment('thermometer', { bore: '150A', x: 4.0, y: y + 0.4, z: 3.4 }),
    store.makeEquipment('gauge', { bore: '50A', x: 3.0, y: 2.4, z: 2.6 }),
  ];
  a.state.pipes = pipes;
  a.state.equipment = [hx].concat(eqs);
  a.state.name = '열교환기 배관 평면도';
  a.rebuild();
  if (a.twoD) a.twoD.showDims = true;
  return { pipes: a.state.pipes.length, eq: a.state.equipment.length };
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
  const texts = boxes.map((b) => b.s);
  return { mode, count: boxes.length, overlaps: pairs.slice(0, 12), overlapN: pairs.length, texts };
}
"""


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
          a.__store = await import('./js/store.js?v=102');
          a.__dxf = await import('./js/dxf.js?v=102');
          try { a.closeModal(); } catch (e) {}
          try { a.setTutorial(false); } catch (e) {}
          try { a.setViewbar(false); } catch (e) {}
        }""")
        info = page.evaluate(SCENE)
        check('시나리오 구성', info['pipes'] == 7 and info['eq'] == 7, json.dumps(info))

        # ── ① 2D 평면 ──
        page.evaluate("() => { window.__app.setMode('plan', true); window.__app.twoD.fit(); }")
        page.wait_for_timeout(500)
        plan = page.evaluate(OVERLAP, 'plan')
        check('2D 평면 글자 겹침 0', plan['overlapN'] == 0,
              f"글자 {plan['count']}개 · 겹침 {plan['overlapN']}쌍 {plan['overlaps'][:4]}")
        bad_names = [t for t in plan['texts'] if '새 배관' in t]
        check('기본 이름(새 배관) 생략', not bad_names, str(bad_names[:5]))
        check('사용자 이름 유지(냉각수 공급 100A)', any('냉각수' in t for t in plan['texts']),
              str([t for t in plan['texts'] if '냉각수' in t][:3]))
        check('관경 라벨 있음(80A/150A/50A)',
              sum(1 for t in plan['texts'] if t in ('80A', '150A', '50A')) >= 2,
              str(sorted({t for t in plan['texts'] if t.endswith('A')})[:8]))
        p1 = f'{ROOT}/preview-v102-2d-plan.png'
        page.screenshot(path=p1)
        SHOTS.append(p1)

        # ── ② P&ID ──
        pid = page.evaluate(OVERLAP, 'pid')
        check('P&ID 글자 겹침 0', pid['overlapN'] == 0,
              f"글자 {pid['count']}개 · 겹침 {pid['overlapN']}쌍 {pid['overlaps'][:4]}")
        tags = [t for t in pid['texts'] if t.startswith('L-')]
        check('라인 태그 L-101.. 있음', len(tags) >= 7, str(tags))
        dup = {}
        for t in pid['texts']:
            dup[t] = dup.get(t, 0) + 1
        repeated = [k for k, v in dup.items() if v > 1 and k not in ('80A', '50A', '150A', 'PI', 'TI', 'FI')]
        check('P&ID 라벨 중복 없음', not repeated, str(repeated[:5]))
        lanes = page.evaluate("""() => {
          const a = window.__app;
          const s = a.__dxf.buildPid(a.state, {});
          const us = {};
          s.prims.forEach((p) => {
            if (p.k !== 'p' || !p.pts || p.pts.length < 2) return;
            for (let i = 1; i < p.pts.length; i += 1) {
              const dx = Math.abs(p.pts[i][0] - p.pts[i - 1][0]);
              const dy = Math.abs(p.pts[i][1] - p.pts[i - 1][1]);
              if (dx < 0.05 && dy > 0.2) us[p.pts[i][0].toFixed(2)] = 1;
            }
          });
          return Object.keys(us).length;
        }""")
        check('P&ID 세로줄이 레인으로 갈라짐(2줄 이상)', lanes >= 2, f'세로 u 위치 {lanes}개')
        p2 = f'{ROOT}/preview-v102-2d-pid.png'
        page.screenshot(path=p2)
        SHOTS.append(p2)

        # ── ③ 넓은 화면 ──
        page.set_viewport_size({'width': 1440, 'height': 900})
        page.wait_for_timeout(200)
        page.evaluate("() => { window.__app.twoD.fit(); }")
        page.wait_for_timeout(400)
        wide_plan = page.evaluate(OVERLAP, 'plan')
        check('데스크톱 2D 겹침 0', wide_plan['overlapN'] == 0, f"겹침 {wide_plan['overlapN']}쌍")
        p3 = f'{ROOT}/preview-v102-2d-desktop.png'
        page.screenshot(path=p3)
        SHOTS.append(p3)
        wide_pid = page.evaluate(OVERLAP, 'pid')
        check('데스크톱 P&ID 겹침 0', wide_pid['overlapN'] == 0, f"겹침 {wide_pid['overlapN']}쌍")
        p4 = f'{ROOT}/preview-v102-pid-desktop.png'
        page.screenshot(path=p4)
        SHOTS.append(p4)

        # ── ④ 넘침·콘솔 ──
        page.set_viewport_size({'width': 390, 'height': 844})
        page.wait_for_timeout(200)
        over = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check('390px 가로 넘침 0', over <= 0, f'{over}px')
        check('콘솔 오류 0', not errors, str(errors[:3]))
        browser.close()
    httpd.shutdown()

    ok = sum(1 for r in results if r[1])
    print(f'\n{ok}/{len(results)} PASS')
    print('미리보기: ' + ', '.join(SHOTS))
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
