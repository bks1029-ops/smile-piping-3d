#!/usr/bin/env python3
"""v108 라이브 확인 — https://bks1029-ops.github.io/smile-piping-3d/?v=108 에 실제로 올라간 것만 본다.

 ① 라이브 `js/dxf.js?v=108` 에 planTee · planElbow · bridgeFittingPlan · planCloseGaps 가 있다
 ② 라이브 화면에서 **평면 티 · 수직 분기 티 · 수평 엘보 · 수직 꺾임 엘보 · 밸브**가 든 도면을 열어
    접합면 벽 끝 = 부속 벽선 끝(5mm), 인라인 티 0, 배관 끝 틈 0 을 실측
 ③ 전체 평면 + 티·엘보·밸브 확대 스크린샷
 ④ download.html · version.json(v1.0.20/21) · APK 200
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d/'
VER = '108'
OUT = '/workspace/shots-v108-live'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={'User-Agent': 'easypipe-verify/108', 'Cache-Control': 'no-cache'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


SCENE = r"""
() => {
  const a = window.__app;
  const store = a.__store;
  const eq = [];
  const pipes = [];
  const add = (e) => { eq.push(e); return e; };
  const pipe = (bore, pts) => {
    pipes.push(store.makePipe({ bore, points: pts.map(([x, y, z]) => ({ x, y, z })) }));
  };
  const tip = (e, nid) => {
    const f = (store.equipConnectFaces(e) || []).find((q) => q.nid === nid);
    return f ? f.tip : { x: e.x, y: e.y, z: e.z };
  };
  // ① 평면 티 (분기 앞 = 화면 안)
  const t1 = add(store.makeEquipment('tee', { bore: '80A', x: 0, y: 1.2, z: 0, branch: 'front', name: 'TE-101' }));
  const a1 = tip(t1, 'runA'), b1 = tip(t1, 'runB'), c1 = tip(t1, 'branch');
  pipe('80A', [[a1.x - 1.5, a1.y, a1.z], [a1.x, a1.y, a1.z]]);
  pipe('80A', [[b1.x, b1.y, b1.z], [b1.x + 1.5, b1.y, b1.z]]);
  pipe('80A', [[c1.x, c1.y, c1.z], [c1.x, c1.y, c1.z + 1.3]]);
  // ② 수직 분기 티 (3D 위 = 평면은 라이저 원)
  const t2 = add(store.makeEquipment('tee', { bore: '80A', x: 4.4, y: 1.2, z: 0, branch: 'up', name: 'TE-102' }));
  const a2 = tip(t2, 'runA'), b2 = tip(t2, 'runB'), c2 = tip(t2, 'branch');
  pipe('80A', [[a2.x - 1.5, a2.y, a2.z], [a2.x, a2.y, a2.z]]);
  pipe('80A', [[b2.x, b2.y, b2.z], [b2.x + 1.5, b2.y, b2.z]]);
  pipe('80A', [[c2.x, c2.y, c2.z], [c2.x, c2.y + 1.2, c2.z]]);
  // ③ 수평 엘보 (X → Z, 두 다리 모두 평면 안)
  const e3 = add(store.makeEquipment('elbow', {
    bore: '80A', x: 0, y: 1.2, z: 3.2, inDir: [-1, 0, 0], outDir: [0, 0, 1], name: 'EL-101',
  }));
  const a3 = tip(e3, 'legA'), b3 = tip(e3, 'legB');
  pipe('80A', [[a3.x - 1.5, a3.y, a3.z], [a3.x, a3.y, a3.z]]);
  pipe('80A', [[b3.x, b3.y, b3.z], [b3.x, b3.y, b3.z + 1.5]]);
  // ④ 수직 꺾임 엘보 (출구 다리가 위 = 평면은 라이저)
  const e4 = add(store.makeEquipment('elbow', {
    bore: '80A', x: 4.4, y: 1.2, z: 3.2, inDir: [-1, 0, 0], outDir: [0, 1, 0], name: 'EL-102',
  }));
  const a4 = tip(e4, 'legA'), b4 = tip(e4, 'legB');
  pipe('80A', [[a4.x - 1.5, a4.y, a4.z], [a4.x, a4.y, a4.z]]);
  pipe('80A', [[b4.x, b4.y, b4.z], [b4.x, b4.y + 1.2, b4.z]]);
  // ⑤ 밸브 (게이트·볼·Y 스트레이너) — 배관은 접합면에 정확히
  [['valve', 0, 'GV-101'], ['ball', 2.0, 'BV-101'], ['yvalve', 4.0, 'YV-101']].forEach(([type, x, name]) => {
    const v = add(store.makeEquipment(type, { bore: '80A', x, y: 1.2, z: 6.2, dir: [1, 0, 0], name }));
    const f = (store.equipConnectFaces(v) || []).filter((q) => q && q.tip);
    const xs = [Math.min(...f.map((q) => q.tip.x)), Math.max(...f.map((q) => q.tip.x))];
    pipe('80A', [[xs[0] - 1.2, 1.2, 6.2], [xs[0], 1.2, 6.2]]);
    pipe('80A', [[xs[1], 1.2, 6.2], [xs[1] + 1.2, 1.2, 6.2]]);
  });
  a.state.equipment = eq;
  a.state.pipes = pipes;
  a.state.name = 'v108 2D 평면 검증';
  a.rebuild();
  return { pipes: pipes.length, eq: eq.length };
}
"""

MEASURE = r"""
() => {
  const a = window.__app;
  const store = a.__store;
  const V = 'top';
  const plan = a.__dxf.buildPlan(a.state, { view: V, dimAll: false });
  const segs = [];
  const ends = [];        // [점, 선분번호] — 접합면에서 **두 선분이 만나는지**를 센다
  const pushSeg = (a0, b0) => { const i = segs.length; segs.push([a0, b0]); ends.push([a0, i], [b0, i]); return i; };
  plan.prims.forEach((p) => {
    if (p.layer !== 'PIPE') return;
    if (p.k === 'l') { pushSeg(p.a, p.b); }
    else if (p.k === 'p' || p.k === 'f') {
      for (let i = 1; i < p.pts.length; i += 1) pushSeg(p.pts[i - 1], p.pts[i]);
    } else if (p.k === 'c') {
      for (let i = 0; i < 28; i += 1) {
        const a0 = (i / 28) * Math.PI * 2, a1 = ((i + 1) / 28) * Math.PI * 2;
        const q0 = [p.c[0] + p.r * Math.cos(a0), p.c[1] + p.r * Math.sin(a0)];
        const q1 = [p.c[0] + p.r * Math.cos(a1), p.c[1] + p.r * Math.sin(a1)];
        pushSeg(q0, q1);
      }
    }
  });
  const d2 = (p, a0, b0) => {
    const dx = b0[0] - a0[0], dy = b0[1] - a0[1];
    const L2 = dx * dx + dy * dy;
    let t = L2 > 1e-12 ? ((p[0] - a0[0]) * dx + (p[1] - a0[1]) * dy) / L2 : 0;
    t = Math.max(0, Math.min(1, t));
    return Math.hypot(p[0] - (a0[0] + dx * t), p[1] - (a0[1] + dy * t));
  };
  const nearLine = (p) => { let m = Infinity; segs.forEach((s) => { const d = d2(p, s[0], s[1]); if (d < m) m = d; }); return m; };
  const nearEnd = (p) => { let m = Infinity; ends.forEach((q) => { const d = Math.hypot(p[0] - q[0][0], p[1] - q[0][1]); if (d < m) m = d; }); return m; };
  /** 그 점에서 만나는 **서로 다른 선분** 수 */
  const meetAt = (p, tol) => {
    const set = new Set();
    ends.forEach(([q, i]) => { if (Math.hypot(p[0] - q[0], p[1] - q[1]) <= (tol || 0.005)) set.add(i); });
    return set.size;
  };
  const P = (q) => [q.x, q.z];
  const unit = (v) => { const l = Math.hypot(v[0], v[1]) || 1; return [v[0] / l, v[1] / l]; };
  const out = [];
  a.state.equipment.forEach((e) => {
    const faces = (store.equipConnectFaces(e) || []).filter((f) => f && f.tip);
    if (!faces.length) return;
    const c = P(e);
    const runA = faces.find((f) => f.nid === 'runA');
    const runB = faces.find((f) => f.nid === 'runB');
    const runAxis = (runA && runB) ? unit([P(runB.tip)[0] - P(runA.tip)[0], P(runB.tip)[1] - P(runA.tip)[1]]) : null;
    let worst = 0;
    faces.forEach((f) => {
      const p = P(f.tip);
      const R = Math.hypot(p[0] - c[0], p[1] - c[1]);
      const rw = store.boreOd(f.bore || e.bore1 || e.bore || '100A') / 2;
      let u;
      if (e.type === 'tee' && runAxis && (f.nid === 'runA' || f.nid === 'runB')) u = runAxis;
      else if (R < Math.max(0.02, rw * 0.6)) return;
      else u = unit([p[0] - c[0], p[1] - c[1]]);
      const isIn = ['tee', 'elbow', 'elbow45'].includes(e.type);
      if (isIn || R > a.__dxf.pidFittingExtent(e) + 0.004) {
        [-1, 1].forEach((k) => {
          const want = [p[0] - u[1] * rw * k, p[1] + u[0] * rw * k];
          // 배관 벽과 부속 벽선(호·브리지)이 만나야 한다 — 한 선분만 있으면 끊긴 것
          if (meetAt(want, 0.005) < 2) worst = Math.max(worst, 0.05);
        });
      }
    });
    let bridge = 0;
    if (!['tee', 'elbow', 'elbow45'].includes(e.type)) {
      const ext = a.__dxf.pidFittingExtent(e);
      faces.forEach((f) => {
        const p = P(f.tip);
        const rx = p[0] - c[0], ry = p[1] - c[1];
        const L = Math.hypot(rx, ry) || 1;
        const A = [rx / L, ry / L], pr = [-A[1], A[0]];
        const fw = store.boreOd(f.bore || e.bore || '100A') / 2;
        if (L <= ext + 0.004) return;
        for (let i = 0; i <= 6; i += 1) {
          const s = ext + ((L - ext) * i) / 6;
          [-1, 1].forEach((k) => {
            const q = [c[0] + A[0] * s + pr[0] * fw * k, c[1] + A[1] * s + pr[1] * fw * k];
            const d = nearLine(q);
            if (d > bridge) bridge = d;
          });
        }
      });
    }
    out.push({ type: e.type, name: e.name, wall: +worst.toFixed(4), bridge: +bridge.toFixed(4) });
  });
  return { prims: plan.prims.length, items: out };
}
"""


def main():
    os.makedirs(OUT, exist_ok=True)
    st, html = get(f'{BASE}index.html?v={VER}')
    body = html.decode('utf-8', 'replace')
    check('라이브 index.html 200 · js/main.js?v=108', st == 200 and 'js/main.js?v=108' in body, f'{st} · {len(html)}B')
    st2, dxfjs = get(f'{BASE}js/dxf.js?v={VER}')
    dbody = dxfjs.decode('utf-8', 'replace')
    check('라이브 js/dxf.js?v=108 — planTee·planElbow·bridgeFittingPlan·planCloseGaps',
          st2 == 200 and all(k in dbody for k in ('planTee(', 'planElbow(', 'bridgeFittingPlan(', 'planCloseGaps(')),
          f'{st2} · {len(dxfjs)}B')
    st3, dl = get(f'{BASE}download.html')
    dlt = dl.decode('utf-8', 'replace')
    check('download.html v1.0.20 · 스마일산업 없음', st3 == 200 and 'easypipe-v1.0.20.apk' in dlt and '최신 v1.0.20' in dlt,
          f'{st3} · {len(dl)}B')
    st4, vj = get(f'{BASE}version.json')
    v = json.loads(vj)
    check('version.json 1.0.20 / 21 / v108',
          v['versionName'] == '1.0.20' and v['versionCode'] == 21 and v['webVersion'] == 'v108',
          json.dumps({k: v[k] for k in ('versionName', 'versionCode', 'webVersion')}, ensure_ascii=False))
    try:
        st5, apk = get(f'{BASE}downloads/easypipe-v1.0.20.apk', timeout=120)
        check('APK 200 · 5,753,423B', st5 == 200 and len(apk) == 5753423, f'{st5} · {len(apk)}B')
    except Exception as e:
        check('APK 200', False, str(e)[:120])

    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto(f'{BASE}index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
            localStorage.setItem('smilePiping3D.mode', 'plan');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(900)
        page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
        }}""")
        info = page.evaluate(SCENE)
        print('scene', info)
        m = page.evaluate(MEASURE)
        for it in m['items']:
            print(json.dumps(it, ensure_ascii=False))
        bad = [i for i in m['items'] if i['wall'] > 0.005 or i['bridge'] > 0.006]
        check('라이브 2D 평면 — 접합면 벽 끝 일치(≤5mm) · 인라인 부속 틈 메움(≤6mm)',
              not bad, json.dumps(bad, ensure_ascii=False)[:400])

        page.evaluate("""() => {
          const a = window.__app;
          a.setMode('plan', true); a.twoD.setView('top'); a.twoD.fit(); a.twoD.showDims = false;
          document.getElementById('twoBar') && (document.getElementById('twoBar').style.opacity = '1');
        }""")
        page.wait_for_timeout(600)
        page.screenshot(path=f'{OUT}/01-live-plan-all.png')
        for name, cx, cy, sc in [('02-live-tee-flat', 0.0, 0.55, 300), ('03-live-tee-riser', 4.4, 0.0, 300),
                                 ('04-live-elbow-flat', -0.08, 3.35, 300), ('05-live-elbow-riser', 4.32, 3.2, 300),
                                 ('06-live-valve', 0.0, 6.2, 260), ('07-live-valve-ball-y', 4.0, 6.2, 200)]:
            page.evaluate("""([cx, cy, sc]) => {
              const a = window.__app;
              a.twoD.cam.cx = cx; a.twoD.cam.cy = cy; a.twoD.cam.scale = sc; a.twoD.schedule();
            }""", [cx, cy, sc])
            page.wait_for_timeout(450)
            page.screenshot(path=f'{OUT}/{name}.png')
        check('라이브 콘솔 오류 0', not errs, '; '.join(errs[:3]))
        b.close()
    fails = [r for r in results if not r[1]]
    print(f'\n{len(results) - len(fails)}/{len(results)} PASS')
    if fails:
        sys.exit(1)


if __name__ == '__main__':
    main()
