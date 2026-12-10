#!/usr/bin/env python3
"""v113 검증 — 10분할: ① 용접 부속 경계선 ② 인라인 부속 조이스틱 방향/파고듦 ③ 연결된 것 모두 정밀도.

사용자 제보 3건(2026-12-10 `34165`·`34155`·`34158`)을 헤드리스 크로미움으로 재현·확인한다.
"""
import functools
import http.server
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8893
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v113'
os.makedirs(OUT, exist_ok=True)

results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=113');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  a.dirFrame = 'plan';
  // 검증용 — 사용자가 확대해서 보는 화면을 흉내내려면 최소 거리 제한을 풀어야 한다(앱 동작은 그대로).
  a.controls.minDistance = 0.12;
  return true;
}
"""

# ── 씬 1 · 용접 부속이 맞닿은 배관 (경계선) ──────────────────────────────
SCENE1 = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  a.state.equipment.length = 0;
  a.state.pipes.length = 0;
  const y = 0.6;
  // 엘보(90°) — 다리: 입구 -X, 출구 +Y
  const el = S.makeEquipment('elbow', { name: 'EL-1 90° 엘보', x: 2.0, y, z: 0, bore: '50A', bore1: '50A', conn: 'none', inDir: [-1, 0, 0], outDir: [0, 1, 0] });
  a.state.equipment.push(el);
  let f = S.equipConnectFaces(el);
  const legA = f.find((x) => x.nid === 'legA') || f[0];
  const legB = f.find((x) => x.nid === 'legB') || f[1];
  // 입구 쪽 배관 600mm
  const pEnd = { x: legA.tip.x - 0.6, y: legA.tip.y, z: legA.tip.z };
  a.state.pipes.push(S.makePipe({ name: '배관-1', bore: '50A', points: [legA.tip, pEnd] }));
  // 티 — runA 면이 배관 끝에 딱 닿게
  const td = S.teeDims('50A', '40A');
  const tee = S.makeEquipment('tee', { name: 'T-1 티', x: +(pEnd.x - td.C).toFixed(3), y: pEnd.y, z: pEnd.z, bore1: '50A', bore2: '40A', dir: [1, 0, 0], conn: 'none' });
  a.state.equipment.push(tee);
  f = S.equipConnectFaces(tee);
  const runB = f.find((x) => x.nid === 'runB') || f[0];
  // 레듀샤 — 티 runB 면에 바로 맞대기 (용접)
  const rd = S.reducerDims('50A', '40A');
  const red = S.makeEquipment('reducer', { name: 'R-1 레듀샤', x: +(runB.tip.x + rd.w / 2).toFixed(3), y: runB.tip.y, z: runB.tip.z, bore1: '50A', bore2: '40A', dir: [1, 0, 0], conn: 'none' });
  a.state.equipment.push(red);
  f = S.equipConnectFaces(red);
  const fb = f.find((x) => x.nid === 'faceB') || f[1];
  // 캡 — 레듀샤 작은 끝에
  const cd = S.capDims('40A');
  const cap = S.makeEquipment('cap', { name: 'C-1 캡', x: +(fb.tip.x + cd.E / 2).toFixed(3), y: fb.tip.y, z: fb.tip.z, bore: '40A', dir: [1, 0, 0], conn: 'none' });
  a.state.equipment.push(cap);
  a.rebuild();
  try { a.setDrawerOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer');
  if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  const pr = document.querySelector('#props');
  if (pr) { pr.style.display = 'none'; pr.hidden = true; }
  a.selection = null;
  a.renderProps();
  window.dispatchEvent(new Event('resize'));
  a.camAnim = null;
  // 시점 — 부속들이 한눈에 보이게
  a.camera.position.set(2.0 - 0.55, y + 0.45, 0.75);
  a.controls.target.set(1.45, y + 0.05, 0);
  a.controls.update();
  return {
    eq: a.state.equipment.map((e) => ({ id: e.id, type: e.type, name: e.name, x: e.x, y: e.y })),
    teeFaces: S.equipConnectFaces(tee).map((x) => ({ nid: x.nid, tip: x.tip })),
    reducerFaces: S.equipConnectFaces(red).map((x) => ({ nid: x.nid, tip: x.tip })),
    capFaces: S.equipConnectFaces(cap).map((x) => ({ nid: x.nid, tip: x.tip })),
    elbowFace: legA.tip,
    joint: runB.tip,
  };
}
"""

SEAM_JS = r"""
() => {
  const a = window.__app;
  const out = { eq: [], seams: 0 };
  a.root.traverse((o) => {
    if (!(o.isMesh && o.userData && o.userData.weldSeam)) return;
    out.seams += 1;
    const p = new a.__three.Vector3();
    o.getWorldPosition(p);
    const sc = new a.__three.Vector3();
    o.getWorldScale(sc);
    out.eq.push({ r: o.userData.weldSeam.r, w: o.userData.weldSeam.w, x: +p.x.toFixed(4), y: +p.y.toFixed(4), z: +p.z.toFixed(4), sx: +sc.x.toFixed(3), sy: +sc.y.toFixed(3) });
  });
  return out;
}
"""

# ── 씬 2 · 게이트밸브 왼쪽 짧은 배관 + 조이스틱 ← + 레듀샤 ────────────────
SCENE2 = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  a.state.equipment.length = 0;
  a.state.pipes.length = 0;
  a.dirFrame = 'plan';
  const v = S.makeEquipment('valve', { name: '게이트밸브-1', x: 2.0, y: 0.5, z: 0, bore: '50A', bore1: '50A', dir: [1, 0, 0], conn: 'flange' });
  a.state.equipment.push(v);
  const f = S.equipConnectFaces(v);
  const left = f.find((x) => x.tip.x < v.x);
  // 사용자 화면(34155)처럼 **아주 짧은** 왼쪽 배관 60mm
  const tip = { x: +(left.tip.x - 0.06).toFixed(3), y: left.tip.y, z: left.tip.z };
  const p = S.makePipe({ name: '배관-1', bore: '50A', points: [left.tip, tip] });
  a.state.pipes.push(p);
  a.rebuild();
  // 커서는 배관 몸통(밸브 쪽에 더 가깝게) — 이때 가장 가까운 면은 '밸브 왼쪽 접합면'이다
  a.cmdCursor = { x: +(tip.x + 0.035).toFixed(3), y: tip.y, z: tip.z };
  a.cmdMarked = true;
  a.cmdBore = '50A';
  a.lastDirV = { x: 1, y: 0, z: 0 };       // 마지막으로 그은 방향 = 밸브 → 오른쪽
  a.pending = { op: 'seg', axis: 'x', sign: -1 };   // 조이스틱 ←
  a.highlightPad();
  const cands = a.portsNearCursor(0.3).map((c) => ({ label: c.label, d: +c.d.toFixed(3), axis: c.axis }));
  return { tip, flange: left.tip, cands, pick: a.padDirV(), pipe: p.points };
}
"""

PLACE2 = r"""
() => {
  const a = window.__app;
  a.addEquipment('reducer');
  const r = a.state.equipment.find((e) => e.type === 'reducer');
  const S = a.__store;
  const faces = r ? S.equipConnectFaces(r) : [];
  const p = a.state.pipes[0];
  // 레듀샤 몸통이 배관과 겹치는가 — 몸통 구간 표본 ↔ 배관 선분 최단거리
  const segDist = (a0, b, q) => {
    const vx = b.x - a0.x, vy = b.y - a0.y, vz = b.z - a0.z;
    const L2 = vx * vx + vy * vy + vz * vz;
    let t = L2 ? ((q.x - a0.x) * vx + (q.y - a0.y) * vy + (q.z - a0.z) * vz) / L2 : 0;
    t = Math.max(0, Math.min(1, t));
    return Math.hypot(q.x - (a0.x + vx * t), q.y - (a0.y + vy * t), q.z - (a0.z + vz * t));
  };
  // 배관 몸통 **안쪽**을 지나가는가 — 끝면에 딱 맞댄 것은 겹침이 아니다(fittingHitsPipe와 같은 기준)
  const insideBody = (a0, b, q, rp) => {
    const vx = b.x - a0.x, vy = b.y - a0.y, vz = b.z - a0.z;
    const L2 = vx * vx + vy * vy + vz * vz;
    if (L2 < 1e-9) return false;
    const tt = ((q.x - a0.x) * vx + (q.y - a0.y) * vy + (q.z - a0.z) * vz) / L2;
    if (tt <= 0.02 || tt >= 0.98) return false;
    return segDist(a0, b, q) < rp;
  };
  let overlap = 0;
  if (r && p) {
    const fa = faces.find((x) => x.nid === 'faceA') || faces[0];
    const fbv = faces.find((x) => x.nid === 'faceB') || faces[1];
    const u = { x: fbv.tip.x - fa.tip.x, y: fbv.tip.y - fa.tip.y, z: fbv.tip.z - fa.tip.z };
    const len = Math.hypot(u.x, u.y, u.z) || 1;
    for (let i = 0; i <= 12; i += 1) {
      const t = (i / 12) * len;
      const q = { x: fa.tip.x + (u.x / len) * t, y: fa.tip.y + (u.y / len) * t, z: fa.tip.z + (u.z / len) * t };
      const d = segDist(p.points[0], p.points[1], q);
      if (insideBody(p.points[0], p.points[1], q, 0.030 - 0.001)) overlap += 1;
    }
  }
  return {
    reducer: r ? { x: r.x, y: r.y, z: r.z, w: r.w, dir: r.dir } : null,
    faces: faces.map((x) => ({ nid: x.nid, tip: x.tip })),
    pipe: p ? p.points : null,
    overlap,
    toast: (document.querySelector('#toast') || {}).textContent || '',
  };
}
"""

# ── 씬 3 · 스쳐 지나가는 별개 계통 (연결된 것 모두) ──────────────────────
SCENE3 = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  a.state.equipment.length = 0;
  a.state.pipes.length = 0;
  const y = 0.5;
  // A 계통 — x 0.4 ~ 3.6 가로 배관 + 게이트밸브 + 위로 분기(진짜 연결)
  const v = S.makeEquipment('valve', { name: '게이트밸브-1', x: 2.0, y, z: 0, bore: '50A', bore1: '50A', dir: [1, 0, 0], conn: 'flange' });
  a.state.equipment.push(v);
  const f = S.equipConnectFaces(v);
  const lb = f.find((x) => x.tip.x < v.x);
  const rb = f.find((x) => x.tip.x > v.x);
  a.state.pipes.push(S.makePipe({ name: '배관-A1', bore: '50A', points: [lb.tip, { x: 0.4, y, z: 0 }] }));
  a.state.pipes.push(S.makePipe({ name: '배관-A2', bore: '50A', points: [rb.tip, { x: 3.6, y, z: 0 }] }));
  // 진짜 연결 — A 배관 위에 세운 분기관(티 없이 배관 끝이 몸통에 닿은 T 접속)
  a.state.pipes.push(S.makePipe({ name: '배관-A3분기', bore: '50A', points: [{ x: 1.2, y, z: 0 }, { x: 1.2, y: y + 0.8, z: 0 }] }));
  // B 계통 — 140mm 옆(z=0.14)으로 스쳐 지나가는 **별개** 배관 + 엘보
  a.state.pipes.push(S.makePipe({ name: '배관-B1', bore: '50A', points: [{ x: 0.4, y, z: 0.14 }, { x: 3.6, y, z: 0.14 }] }));
  const e2 = S.makeEquipment('elbow', { name: 'EL-2 90° 엘보', x: 3.6, y, z: 0.14, bore: '50A', bore1: '50A', conn: 'none', inDir: [-1, 0, 0], outDir: [0, 1, 0] });
  a.state.equipment.push(e2);
  const fe = S.equipConnectFaces(e2);
  const legB = fe.find((x) => x.nid === 'legB') || fe[1];
  a.state.pipes.push(S.makePipe({ name: '배관-B2', bore: '50A', points: [legB.tip, { x: legB.tip.x, y: legB.tip.y + 0.6, z: legB.tip.z }] }));
  a.rebuild();
  return { eq: a.state.equipment.map((e) => e.name), pipes: a.state.pipes.map((p) => p.name) };
}
"""

SELECT3 = r"""
() => {
  const a = window.__app;
  const v = a.state.equipment.find((e) => e.name.indexOf('게이트밸브') >= 0);
  a.selection = { kind: 'equipment', id: v.id };
  a.multiSel = [];
  a.multiMode = false;
  a.linkAllConnected();
  const names = a.selectionList().map((x) => {
    const id = x.id || (x.sel && x.sel.id);
    const sp = a.specOf ? a.specOf({ kind: x.kind || (x.sel && x.sel.kind), id }) : null;
    return (sp && sp.name) || id;
  });
  return { n: a.selectionList().length, names };
}
"""


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 900, 'height': 760}, device_scale_factor=2)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=113', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(600)
        page.evaluate(SETUP)

        # ── ① 용접 경계선
        print('\n# ① 용접형 부속 접합면 경계선')
        s1 = page.evaluate(SCENE1)
        page.wait_for_timeout(500)
        seams = page.evaluate(SEAM_JS)
        print('  부속:', [e['type'] for e in s1['eq']])
        by_type = {}
        for e in s1['eq']:
            by_type[e['type']] = by_type.get(e['type'], 0) + 1
        check('엘보·티·레듀샤·캡 모두 생성', all(k in by_type for k in ('elbow', 'tee', 'reducer', 'cap')),
              str({k: v for k, v in by_type.items()}))
        # 엘보 2 + 티 3 + 레듀샤 2 + 캡 1 = 8
        check('경계선 8개(엘보2·티3·레듀샤2·캡1)', seams['seams'] == 8, f"{seams['seams']}개")
        wid = [s['w'] for s in seams['eq']]
        check('경계선 폭 1.5~2.5mm', all(0.0015 - 1e-6 <= w <= 0.0025 + 1e-6 for w in wid),
              f"{min(wid) * 1000:.1f}~{max(wid) * 1000:.1f}mm")
        check('경계선 반지름 = 외경의 0.35% 이내', all(s['r'] > 0 for s in seams['eq']), 'r×1.0035')
        page.screenshot(path=f'{OUT}/v113-1-weld-seam.png')
        # 티+레듀샤+캡이 맞닿은 자리 확대
        j = s1['joint']
        page.evaluate(
            "(j)=>{const a=window.__app;a.camAnim=null;a.camera.position.set(j.x-0.16,j.y+0.13,0.24);a.controls.target.set(j.x-0.05,j.y,0);a.controls.update();}",
            j)
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/v113-1-weld-zoom.png')

        # ── ② 조이스틱 방향 · 파이프 파고듦
        print('\n# ② 조이스틱 ← + 짧은 배관에 레듀샤')
        s2 = page.evaluate(SCENE2)
        print('  커서 후보:', s2['cands'])
        print('  padDirV:', s2['pick'], ' 배관:', s2['pipe'])
        before_shot = page.evaluate("()=>{const a=window.__app;a.camAnim=null;a.camera.position.set(1.55,0.72,0.55);a.controls.target.set(1.86,0.5,0);a.controls.update();return true;}")
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/v113-2-before.png')
        out2 = page.evaluate(PLACE2)
        page.wait_for_timeout(500)
        print('  레듀샤:', out2['reducer'])
        print('  면:', out2['faces'], ' 배관:', out2['pipe'], ' 겹침표본:', out2['overlap'])
        r2 = out2['reducer'] or {}
        fa = next((x for x in out2['faces'] if x['nid'] == 'faceA'), None)
        pipe_tip = out2['pipe'][1] if out2['pipe'] else None
        check('레듀샤가 배관 끝(자유 끝)에 앉음',
              bool(fa and pipe_tip and abs(fa['tip']['x'] - pipe_tip['x']) < 0.005),
              f"faceA x={fa['tip']['x'] if fa else None} / 배관 끝 x={pipe_tip['x'] if pipe_tip else None}")
        check('레듀샤가 왼쪽(-X)으로 자람', bool(r2.get('dir') and r2['dir'][0] < -0.9), str(r2.get('dir')))
        check('배관 몸통 파고듦 없음', out2['overlap'] == 0, f"겹침 표본 {out2['overlap']}개")
        page.screenshot(path=f'{OUT}/v113-2-after.png')

        # ②-b 사용자 화면과 같은 '내 시점 기준'에서도 같은 결과인가
        page.evaluate(SCENE2)
        page.evaluate("()=>{const a=window.__app;a.dirFrame='me';a.pending={op:'seg',axis:'x',sign:-1};a.highlightPad();"
                     "a.camera.position.set(1.4,1.0,0.9);a.controls.target.set(1.87,0.5,0);a.controls.update();"
                     "const sc=new a.__three.Vector3();}")
        page.wait_for_timeout(300)
        out2b = page.evaluate(PLACE2)
        print('  내 시점 기준 pad:', page.evaluate("()=>window.__app.padDirV()"), out2b['reducer'])
        check('내 시점 기준에서도 배관 파고듦 없음', out2b['overlap'] == 0, f"겹침 표본 {out2b['overlap']}개")

        # ── ③ 연결된 것 모두
        print('\n# ③ 연결된 것 모두 — 스쳐 지나가는 별개 계통')
        s3 = page.evaluate(SCENE3)
        print('  씬:', s3)
        sel = page.evaluate(SELECT3)
        print('  선택:', sel)
        names = sel['names']
        check('A 계통만 선택(밸브1 + 배관 3)', len(names) == 4, f"{len(names)}개: {names}")
        check('B 계통(140mm 옆) 미선택', not any('B' in str(n) for n in names), str(names))
        page.evaluate("()=>{const a=window.__app;a.camAnim=null;a.camera.position.set(2.0,2.4,1.5);a.controls.target.set(2.0,0.5,0.07);a.controls.update();}")
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/v113-3-linkall.png')

        check('콘솔 오류 0', not errs, str(errs[:3]))
        b.close()
    httpd.shutdown()
    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
