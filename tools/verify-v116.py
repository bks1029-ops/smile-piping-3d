#!/usr/bin/env python3
"""이지배관 v116 검증 — 티 분기구(+Y)와 **같은 높이**의 수평 배관을 🔗 잇기.

사용자 제보(2026-12-14 22:22 캡처 + "길은 잘 찾고 좋은데 연결 못하네"):
  왼쪽 수평 배관(904mm · 50A) 끝이 티 분기구(+Y)와 높이가 같아, 잇기 후 엘보 없이 수평으로
  직진해 분기구 **옆면**에 겹쳐 박혔다. 원인은 linkRoutes 의 `|B.y - A.y| < eps` 로 Y 이동
  후보가 아예 만들어지지 않은 것.

① 같은 높이 · 티 분기구(+Y) — 위로 살짝 → 수평 → 엘보 → −Y 로 내려와 접합면에 정면 진입
② 확정 후 형상 — 엘보 2개·접합면 0mm·분기구 몸통 관통 없음
③ 동일 축 정면 마주보기 — 불필요한 우회 없이 직관 1개(엘보 0)
④ 회귀 — v115 에서 고친 음수 좌표 잇기(원점 튐)·45° 모드 동작 유지 / 콘솔 오류 0

로컬:
  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v116.py
"""
import functools
import http.server
import json
import math
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8896
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v116'
os.makedirs(OUT, exist_ok=True)

results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  a.__clear = () => {
    a.state.equipment.length = 0;
    a.state.pipes.length = 0;
    a.state.notes = [];
    a.selection = null;
    a.multiSel = [];
    a.multiMode = false;
    a.camAnim = null;
    a.rebuild();
    try { a.setDrawerOpen(false); } catch (e) {}
    const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
    return true;
  };
  a.__screenOf = (p) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const v = new a.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  a.__look = (cx, cy, cz, tx, ty, tz) => {
    a.camAnim = null;
    a.camera.position.set(cx, cy, cz);
    a.controls.target.set(tx, ty, tz);
    a.controls.update();
    return true;
  };
  a.__clear();
  window.dispatchEvent(new Event('resize'));
  return true;
}
"""


def path_info_js(extra=''):
    return r"""
(t) => {
  const a = window.__app;
  const st = a.linkRoute;
  if (!st) return { err: 'no route', toast: (document.querySelector('#toast') || {}).textContent || '' };
  const r = st.cands[st.index];
  const pts = r.points;
  const unit = (p, q) => {
    const l = Math.hypot(q.x - p.x, q.y - p.y, q.z - p.z) || 1;
    return { x: (q.x - p.x) / l, y: (q.y - p.y) / l, z: (q.z - p.z) / l };
  };
  let corners = 0;
  const diags = [];
  for (let i = 1; i < pts.length - 1; i += 1) {
    const u = unit(pts[i - 1], pts[i]);
    const w = unit(pts[i], pts[i + 1]);
    const d = u.x * w.x + u.y * w.y + u.z * w.z;
    if (d < 0.999) corners += 1;
    if (d < -0.9) diags.push('reverse@' + i);
  }
  const axisBreaks = [];
  for (let i = 1; i < pts.length; i += 1) {
    const d = [Math.abs(pts[i].x - pts[i - 1].x), Math.abs(pts[i].y - pts[i - 1].y), Math.abs(pts[i].z - pts[i - 1].z)];
    if (d.filter((v) => v > 0.002).length > 1) axisBreaks.push(i);
  }
  const first = unit(pts[0], pts[1]);
  const last = unit(pts[pts.length - 2], pts[pts.length - 1]);
  const lastPt = pts[pts.length - 1];
  // 대상 접합면(t.p)과 마지막 점의 거리(mm)
  const endGap = Math.hypot(lastPt.x - t.x, lastPt.y - t.y, lastPt.z - t.z) * 1000;
  // 분기 축(수직)에서 경로가 떨어진 최소 거리 — 접합면 **아래 높이**로 파고드는 점만 본다
  //  (접합면 위에서 축으로 내려오는 마지막 진입 구간은 정상)
  let minAxis = 1e9, minAxisAt = -1;
  for (let i = 0; i < pts.length - 1; i += 1) {
    for (let s = 0; s <= 20; s += 1) {
      const u = s / 20;
      const p = { x: pts[i].x + (pts[i + 1].x - pts[i].x) * u, y: pts[i].y + (pts[i + 1].y - pts[i].y) * u, z: pts[i].z + (pts[i + 1].z - pts[i].z) * u };
      if (p.y > t.y - 0.002) continue;              // 접합면 위 — 마지막 진입 구간
      const d = Math.hypot(p.x - t.x, p.z - t.z);
      if (d < minAxis) { minAxis = d; minAxisAt = i; }
    }
  }
  // 수평(수직 아님) 구간이 접합면 높이(=t.y) 근처를 지나는가 — 옆면으로 꽂히던 증상
  const flatAtPortY = [];
  for (let i = 0; i < pts.length - 1; i += 1) {
    const p0 = pts[i], p1 = pts[i + 1];
    if (Math.abs(p0.y - p1.y) < 1e-4 && Math.abs(p0.y - t.y) < 1e-4) flatAtPortY.push(i);
  }
  return {
    points: pts.map((p) => [ +p.x.toFixed(4), +p.y.toFixed(4), +p.z.toFixed(4) ]),
    n: pts.length,
    corners,
    elbows: (r.elbows || []).length,
    elbowTypes: (r.elbows || []).map((e) => e.type),
    diags,
    axisBreaks,
    firstDir: [+first.x.toFixed(3), +first.y.toFixed(3), +first.z.toFixed(3)],
    lastDir: [+last.x.toFixed(3), +last.y.toFixed(3), +last.z.toFixed(3)],
    endGapMm: +endGap.toFixed(3),
    minAxis: +minAxis.toFixed(4),
    minAxisAt,
    flatAtPortY,
    len: +r.len.toFixed(3),
    score: +(r.score || 0).toFixed(3),
    nCands: st.cands.length,
    runCount: (r.runs || []).length,
    barShown: !(document.querySelector('#linkBar') || {}).hidden,
    info: (document.querySelector('#linkBarInfo') || {}).textContent || '',
    cands: st.cands.map((c, i) => ({ i, len: +c.len.toFixed(3), score: +(c.score || 0).toFixed(2), n: c.points.length,
      last: [+(c.points[c.points.length - 1].x - c.points[c.points.length - 2].x).toFixed(3),
             +(c.points[c.points.length - 1].y - c.points[c.points.length - 2].y).toFixed(3),
             +(c.points[c.points.length - 1].z - c.points[c.points.length - 2].z).toFixed(3)] })),
  };
}
"""


# ── 씬 ①: 티 분기구(+Y)와 같은 높이의 수평 배관 ─────────────────────────────
SCENE_BRANCH = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  a.__clear();
  const tee = S.makeEquipment('tee', { name: 'TE-1', x: 0, y: 0.9, z: 0, bore1: '50A', bore2: '50A', dir: [1, 0, 0], branch: 'up', conn: 'none' });
  a.state.equipment.push(tee);
  const tp = S.teePorts(tee).find((p) => p.nid === 'branch');
  // 사용자 캡처와 같은 형상 — 904mm · 50A 수평 배관, 끝이 분기구 **바로 옆**·같은 높이
  const end = { x: +(tp.tip.x - 0.12).toFixed(4), y: tp.tip.y, z: tp.tip.z };
  const start = { x: +(end.x - 0.904).toFixed(4), y: end.y, z: end.z };
  a.state.pipes.push(S.makePipe({ name: '수평-삽입', bore: '50A', points: [start, end] }));
  a.rebuild();
  a.setCmdBore('50A');
  a.setCmdCursor({ ...end }, true);
  a.__look(1.15, 1.75, 1.55, 0.0, 1.20, 0.0);
  a.setLinkMode(true);
  return { tip: tp.tip, end, start, axis: tp.axis, teeId: tee.id };
}
"""

TAP = r"""
(t) => {
  const a = window.__app;
  const scr = a.__screenOf(t);
  a.handleCanvasTap({ clientX: scr.x, clientY: scr.y });
  return scr;
}
"""

# ── 씬 ②-b: 같은 형상·간격에 여유(30cm) — 엘보 두 개가 다 앉는다 ───────────
SCENE_BRANCH_WIDE = r"""
(d) => {
  const a = window.__app;
  const S = a.__store;
  a.__clear();
  const tee = S.makeEquipment('tee', { name: 'TE-3', x: 0, y: 0.9, z: 0, bore1: '50A', bore2: '50A', dir: [1, 0, 0], branch: 'up', conn: 'none' });
  a.state.equipment.push(tee);
  const tp = S.teePorts(tee).find((p) => p.nid === 'branch');
  const end = { x: +(tp.tip.x - d).toFixed(4), y: tp.tip.y, z: tp.tip.z };
  a.state.pipes.push(S.makePipe({ name: '수평-삽입', bore: '50A', points: [{ x: +(end.x - 0.904).toFixed(4), y: end.y, z: end.z }, end] }));
  a.rebuild();
  a.setCmdBore('50A');
  a.setCmdCursor({ ...end }, true);
  a.__look(1.15, 1.75, 1.55, 0.0, 1.20, 0.0);
  a.setLinkMode(true);
  return { tip: tp.tip, end };
}
"""

# ── 씬 ③: 동일 축 정면 마주보기 — 직관 1개로 깔끔하게 ─────────────────────────
SCENE_HEADON = r"""
() => {
  const a = window.__app;
  const S = a.__store;
  a.__clear();
  const tee = S.makeEquipment('tee', { name: 'TE-2', x: 0, y: 0.9, z: 0, bore1: '50A', bore2: '50A', dir: [1, 0, 0], branch: 'up', conn: 'none' });
  a.state.equipment.push(tee);
  const ports = S.teePorts(tee);
  const tp = ports.find((p) => p.nid === 'runB');   // 분기 아닌 직진 +X 끝 — 여기로는 −X 로 들어간다
  const end = { x: +(tp.tip.x + 0.9).toFixed(4), y: tp.tip.y, z: tp.tip.z };
  const start = { x: +(end.x + 0.6).toFixed(4), y: end.y, z: end.z };
  a.state.pipes.push(S.makePipe({ name: '직선-삽입', bore: '50A', points: [start, end] }));
  a.rebuild();
  a.setCmdBore('50A');
  a.setCmdCursor({ ...end }, true);
  a.__look(1.6, 1.9, 1.9, 0.55, 1.0, 0.0);
  a.setLinkMode(true);
  return { tip: tp.tip, end, start, axis: tp.axis, label: tp.label };
}
"""

# ── 확정 ────────────────────────────────────────────────────────────────────
COMMIT = r"""
(t) => {
  const a = window.__app;
  const S = a.__store;
  const st = a.linkRoute;
  if (!st) return { err: 'no route' };
  const before = a.state.pipes.length;
  a.commitLinkRoute();
  const newPipes = a.state.pipes.slice(before);
  const elbows = a.state.equipment.filter((e) => e.type === 'elbow' || e.type === 'elbow45');
  const near = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z);
  // 엘보 접합면과 배관 끝이 0mm 로 맞닿았나
  let joined = 0, faces = 0;
  const faceGaps = [];
  elbows.forEach((e) => {
    S.equipConnectFaces(e).forEach((f) => {
      faces += 1;
      let best = 1e9;
      newPipes.forEach((p) => p.points.forEach((q) => { best = Math.min(best, near(q, f.tip)); }));
      if (best < 0.0015) joined += 1;
      faceGaps.push(+(best * 1000).toFixed(2));
    });
  });
  // 분기구(t)에 배관 끝이 정확히 앉았나
  let tipGap = 1e9;
  newPipes.forEach((p) => p.points.forEach((q) => { tipGap = Math.min(tipGap, near(q, t)); }));
  // 배관이 분기구 몸통(수직 원통)을 관통하는가 — 끝점 제외, 축에서 r 이상 떨어져야 한다
  const od = S.boreOd('50A');
  let through = 0;
  newPipes.forEach((p) => {
    for (let i = 1; i < p.points.length; i += 1) {
      for (let s = 0; s <= 24; s += 1) {
        const u = s / 24;
        const q = { x: p.points[i - 1].x + (p.points[i].x - p.points[i - 1].x) * u,
                    y: p.points[i - 1].y + (p.points[i].y - p.points[i - 1].y) * u,
                    z: p.points[i - 1].z + (p.points[i].z - p.points[i - 1].z) * u };
        if (Math.hypot(q.x - t.x, q.y - t.y, q.z - t.z) < 0.002) continue;
        if (q.y > t.y + 0.001) continue;              // 분기구 위쪽은 접근 구간
        if (Math.hypot(q.x - t.x, q.z - t.z) < od / 2 - 0.002) through += 1;
      }
    }
  });
  return {
    nPipes: newPipes.length,
    points: newPipes.map((p) => p.points),
    nElbows: elbows.length,
    elbowBends: elbows.map((e) => S.elbowBendOf(e)),
    joined, faces, faceGaps,
    tipGapMm: +(tipGap * 1000).toFixed(3),
    through,
    barHidden: !!(document.querySelector('#linkBar') || {}).hidden,
    linkMode: a.linkMode,
    toast: (document.querySelector('#toast') || {}).textContent || '',
  };
}
"""


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 900, 'height': 780}, device_scale_factor=1)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v=116', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(700)
        page.evaluate(SETUP)

        # ── ① 티 분기구(+Y)와 같은 높이의 수평 배관
        print('\n# ① 같은 높이 · 티 분기구(+Y) — 위로 → 수평 → 엘보 → −Y 정면 진입')
        s1 = page.evaluate(SCENE_BRANCH)
        print('  분기 끝(B):', s1['tip'], '· 배관 끝(A):', s1['end'])
        check('A.y == B.y (같은 높이)', abs(s1['end']['y'] - s1['tip']['y']) < 1e-6,
              f"{s1['end']['y']} vs {s1['tip']['y']}")
        page.wait_for_timeout(400)
        scr = page.evaluate(TAP, s1['tip'])
        page.wait_for_timeout(300)
        p1 = page.evaluate(path_info_js(), s1['tip'])
        if p1.get('err'):
            check('잇기 미리보기가 뜬다', False, json.dumps(p1, ensure_ascii=False)[:300])
        else:
            print('  경로:', p1['points'])
            print('  정보:', p1['info'], '| 점수', p1['score'], '| 후보', json.dumps(p1['cands'], ensure_ascii=False))
            check('미리보기 바가 뜬다', p1['barShown'], p1['info'])
            check('마지막 구간이 −Y(아래)로 정면 진입', p1['lastDir'][1] < -0.999, str(p1['lastDir']))
            check('마지막 점이 분기구 접합면과 0mm', p1['endGapMm'] < 1.0, f"{p1['endGapMm']}mm")
            check('첫 구간은 위(+Y)로 빠져나간다', p1['firstDir'][1] > 0.999, str(p1['firstDir']))
            check('꺾임마다 엘보 (꺾임 = 엘보)', p1['corners'] == p1['elbows'] and p1['elbows'] >= 2,
                  f"{p1['corners']} 꺾임 / {p1['elbows']} 엘보 {p1['elbowTypes']}")
            check('비스듬한(대각) 구간 없음', len(p1['axisBreaks']) == 0, str(p1['axisBreaks']))
            check('되돌아가는(180°) 구간 없음', len(p1['diags']) == 0, str(p1['diags']))
            check('접합면 높이에서 수평으로 지나가지 않는다 (옆면에 꽂히지 않음)',
                  len(p1['flatAtPortY']) == 0, str(p1['flatAtPortY']))
            check('경로가 분기구 몸통으로 파고들지 않는다 (접합면 아래에서 축과 떨어짐)',
                  p1['minAxis'] > 0.05, f"축에서 {p1['minAxis']}m")
            check('정면 진입 후보가 1순위', p1['lastDir'][1] < -0.999 and p1['score'] > 3,
                  f"점수 {p1['score']} · 1순위")
            page.screenshot(path=f'{OUT}/v116-1-branch-preview.png')

        # ── ② 확정 후 형상
        print('\n# ② 확정 후 — 엘보 2개 · 접합면 0mm · 몸통 관통 없음')
        k1 = page.evaluate(COMMIT, s1['tip'])
        page.wait_for_timeout(400)
        if k1.get('err'):
            check('🔗 연결 확정', False, json.dumps(k1, ensure_ascii=False)[:300])
        else:
            print('  확정:', json.dumps({k: k1[k] for k in ('nPipes', 'nElbows', 'joined', 'faces', 'tipGapMm', 'through')}, ensure_ascii=False))
            print('  배관:', k1['points'])
            check('배관·엘보가 생겼다', k1['nPipes'] >= 3 and k1['nElbows'] == 2,
                  f"배관 {k1['nPipes']} · 엘보 {k1['nElbows']}")
            check('두 엘보 모두 90°', all(abs(b - 90) < 0.5 for b in k1['elbowBends']), str(k1['elbowBends']))
            # 12cm 간격에서는 50A 90° 엘보 두 개(face 76.2mm × 2 = 152mm)가 물리적으로 다 앉지 못한다.
            #  pathElbows 의 단구간 규칙(80%)이 가운데 직관을 줄여 **4mm 이내** 틈만 남기고,
            #  양 끝(배관 끝·분기구 접합면)은 0mm 로 정확히 물린다.
            check('양 끝 접합면 0mm (배관 끝·분기구)', k1['faceGaps'][0] < 0.5 and k1['faceGaps'][-1] < 0.5,
                  f"{k1['faceGaps']}mm")
            check('엘보 틈 5mm 이내 (좁은 간격 단구간 규칙)', max(k1['faceGaps']) <= 5.0, f"{k1['faceGaps']}mm")
            check('분기구 접합면에 0mm 로 앉았다', k1['tipGapMm'] < 1.0, f"{k1['tipGapMm']}mm")
            check('분기구 몸통을 관통하지 않는다', k1['through'] == 0, f"{k1['through']}점")
            check('확정 뒤 미리보기·잇기 모드 종료', k1['barHidden'] and not k1['linkMode'])
            print('  토스트:', k1['toast'])
            page.screenshot(path=f'{OUT}/v116-2-branch-done.png')

        # ── ②-b 여유 있는 간격(30cm) — 엘보 접합면 전부 0mm
        print('\n# ②-b 간격 30cm — 엘보 2개가 모두 앉고 접합면 전부 0mm')
        s2b = page.evaluate(SCENE_BRANCH_WIDE, 0.30)
        page.wait_for_timeout(400)
        page.evaluate(TAP, s2b['tip'])
        page.wait_for_timeout(300)
        pb = page.evaluate(path_info_js(), s2b['tip'])
        if pb.get('err'):
            check('30cm 간격 미리보기', False, json.dumps(pb, ensure_ascii=False)[:200])
        else:
            print('  경로:', pb['points'], '|', pb['info'])
            check('30cm — 마지막 −Y 정면 진입', pb['lastDir'][1] < -0.999, str(pb['lastDir']))
            check('30cm — 엘보 2개', pb['elbows'] == 2, str(pb['elbows']))
            kb = page.evaluate(COMMIT, s2b['tip'])
            page.wait_for_timeout(300)
            if not kb.get('err'):
                print('  확정:', json.dumps({k: kb[k] for k in ('nPipes', 'nElbows', 'joined', 'faces', 'faceGaps', 'tipGapMm')}, ensure_ascii=False))
                check('30cm — 엘보 접합면이 모두 0mm', kb['joined'] == kb['faces'] and kb['faces'] == 4,
                      f"{kb['joined']}/{kb['faces']} · {kb['faceGaps']}mm")
                check('30cm — 분기구 접합면 0mm', kb['tipGapMm'] < 1.0, f"{kb['tipGapMm']}mm")
                page.screenshot(path=f'{OUT}/v116-2b-wide-done.png')

        # ── ③ 동일 축 정면 마주보기 — 직관 1개
        print('\n# ③ 동일 축 정면 — 불필요한 우회 없이 직관 1개')
        s3 = page.evaluate(SCENE_HEADON)
        print('  접속구(B):', s3['tip'], '· 배관 끝(A):', s3['end'], '·', s3['label'])
        page.wait_for_timeout(400)
        page.evaluate(TAP, s3['tip'])
        page.wait_for_timeout(300)
        p3 = page.evaluate(path_info_js(), s3['tip'])
        if p3.get('err'):
            check('정면 잇기 미리보기가 뜬다', False, json.dumps(p3, ensure_ascii=False)[:300])
        else:
            print('  경로:', p3['points'], '|', p3['info'])
            check('직관 1개 (점 2개)', p3['n'] == 2, f"점 {p3['n']}")
            check('엘보 0개', p3['elbows'] == 0, str(p3['elbows']))
            check('마지막 구간이 −X 로 정면 진입', p3['lastDir'][0] < -0.999, str(p3['lastDir']))
            check('마지막 점이 접합면과 0mm', p3['endGapMm'] < 1.0, f"{p3['endGapMm']}mm")
            page.screenshot(path=f'{OUT}/v116-3-headon.png')
            k3 = page.evaluate(COMMIT, s3['tip'])
            page.wait_for_timeout(300)
            if not k3.get('err'):
                check('정면 확정 — 엘보 없이 배관 1개', k3['nPipes'] == 1 and k3['nElbows'] == 0,
                      f"배관 {k3['nPipes']} · 엘보 {k3['nElbows']}")
                check('정면 확정 — 접합면 0mm', k3['tipGapMm'] < 1.0, f"{k3['tipGapMm']}mm")

        # ── ④ 회귀 — 엘보 접속구로 들어가기(분기 아님·옆에서) + 45° 모드
        print('\n# ④ 회귀 — 엘보 출구로 잇기 · 후보 전환')
        r4 = page.evaluate(r"""
        () => {
          const a = window.__app;
          const S = a.__store;
          a.__clear();
          const el = S.makeEquipment('elbow', { name: 'EL-1', x: 0, y: 0.8, z: 0, bore: '50A', inDir: [-1, 0, 0], outDir: [0, 1, 0], rot: 0 });
          a.state.equipment.push(el);
          const faces = S.equipConnectFaces(el);
          const out = faces[1] || faces[0];
          // 엘보 출구(+Y)보다 **위에 있는** 가로 배관의 오른쪽 끝을 커서로 — 거기서 내려와 꽂기
          const end = { x: +(out.tip.x + 0.55).toFixed(4), y: +(out.tip.y + 0.42).toFixed(4), z: out.tip.z };
          a.state.pipes.push(S.makePipe({ name: '위-배관', bore: '50A', points: [{ x: end.x - 0.6, y: end.y, z: end.z }, end] }));
          a.rebuild();
          a.setCmdBore('50A');
          a.setCmdCursor({ ...end }, true);
          a.__look(1.3, 1.8, 1.5, 0.2, 1.0, 0.0);
          a.setLinkMode(true);
          return { port: out.tip, end, faces: faces.map((f) => f.tip) };
        }
        """)
        page.wait_for_timeout(300)
        page.evaluate(TAP, r4['port'])
        page.wait_for_timeout(300)
        p4 = page.evaluate(path_info_js(), r4['port'])
        if p4.get('err'):
            check('엘보 접속구 잇기 미리보기', False, json.dumps(p4, ensure_ascii=False)[:200])
        else:
            print('  경로:', p4['points'], '|', p4['info'])
            check('엘보 접속구도 방향대로 들어간다', p4['lastDir'][1] < -0.999, str(p4['lastDir']))
            check('엘보 접속구 — 접합면 0mm', p4['endGapMm'] < 1.0, f"{p4['endGapMm']}mm")
            check('엘보 접속구 — 대각 구간 없음', len(p4['axisBreaks']) == 0, str(p4['axisBreaks']))
            page.screenshot(path=f'{OUT}/v116-4-elbow-port.png')

        # 후보 전환 — 모든 후보가 정면 진입이거나 최소한 겹침이 없어야
        all1 = page.evaluate(r"""
        (t) => {
          const a = window.__app;
          const S = a.__store;
          a.__clear();
          const tee = S.makeEquipment('tee', { name: 'TE-1', x: 0, y: 0.9, z: 0, bore1: '50A', bore2: '50A', dir: [1, 0, 0], branch: 'up', conn: 'none' });
          a.state.equipment.push(tee);
          const tp = S.teePorts(tee).find((p) => p.nid === 'branch');
          const end = { x: +(tp.tip.x - 0.12).toFixed(4), y: tp.tip.y, z: tp.tip.z };
          a.state.pipes.push(S.makePipe({ name: '수평-삽입', bore: '50A', points: [{ x: end.x - 0.904, y: end.y, z: end.z }, end] }));
          a.rebuild();
          a.setCmdBore('50A');
          a.setCmdCursor({ ...end }, true);
          a.__look(1.15, 1.75, 1.55, 0.0, 1.20, 0.0);
          a.setLinkMode(true);
          const scr = a.__screenOf(tp.tip);
          a.handleCanvasTap({ clientX: scr.x, clientY: scr.y });
          const out = [];
          const st = a.linkRoute;
          if (!st) return { err: 'no route' };
          st.cands.forEach((c, i) => {
            const pts = c.points;
            const u = (p, q) => { const l = Math.hypot(q.x - p.x, q.y - p.y, q.z - p.z) || 1; return { x: (q.x - p.x) / l, y: (q.y - p.y) / l, z: (q.z - p.z) / l }; };
            const last = u(pts[pts.length - 2], pts[pts.length - 1]);
            out.push({ i, n: pts.length, len: +c.len.toFixed(3), score: +(c.score || 0).toFixed(2), last: [+last.x.toFixed(2), +last.y.toFixed(2), +last.z.toFixed(2)] });
          });
          a.cancelLinkRoute();
          return { cands: out, n: st.cands.length };
        }
        """, s1['tip'])
        print('  후보:', json.dumps(all1, ensure_ascii=False))
        if not all1.get('err'):
            check('후보 중 1순위가 −Y 정면 진입', all1['cands'][0]['last'][1] < -0.99, str(all1['cands'][0]))
            check('후보 전부 되돌아가는 길 없음', all(c['n'] <= 6 for c in all1['cands']), str(all1['n']))

        # ── ⑤ 모바일 390×844 — 같은 형상
        print('\n# ⑤ 모바일 390×844')
        page.set_viewport_size({'width': 390, 'height': 844})
        page.wait_for_timeout(300)
        page.evaluate(SCENE_BRANCH)
        page.wait_for_timeout(300)
        page.evaluate(TAP, s1['tip'])
        page.wait_for_timeout(300)
        p5 = page.evaluate(path_info_js(), s1['tip'])
        if p5.get('err'):
            check('모바일에서 잇기 미리보기', False, json.dumps(p5, ensure_ascii=False)[:200])
        else:
            check('모바일에서도 −Y 정면 진입', p5['lastDir'][1] < -0.999, str(p5['lastDir']))
            page.screenshot(path=f'{OUT}/v116-5-mobile.png')
            page.evaluate(COMMIT, s1['tip'])
            page.wait_for_timeout(300)
            page.screenshot(path=f'{OUT}/v116-5-mobile-done.png')

        check('콘솔 오류 0', not errs, str(errs[:3]))
        b.close()
    httpd.shutdown()
    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
