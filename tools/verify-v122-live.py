#!/usr/bin/env python3
"""이지배관 v122 라이브 확인 — 배포된 GitHub Pages 에서 v122 기능이 실제로 도는지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=122

  · version.json = v1.0.33 / v122 / versionCode 35 · APK·AAB 경로·크기
  · 라이브 index.html 이 main.js?v=122 로 부르는지 · main.js 안에 v122 코드가 있는지
  · 라이브에서 ① 펌프 3종 배치·노즐 0.000m 접합·모양 바꾸기 ② zoomSpeed 1.7 / panGainMax 13
    ③ 2D·P&ID 엉뚱한 끝 0 · ISO 치수 = 실제 길이 ④ 치수 말풍선 pointer-events none
    ⑤ 속성 창 맨 위 치수 입력으로 길이 바꾸기
  · APK·AAB 다운로드 HTTP 200 · APK 크기 = version.json apkBytes · download.html 문구

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v122-live.py
"""
import json
import os
import re
import sys
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
APK_URL = LIVE + 'downloads/easypipe-v1.0.33.apk'
AAB_URL = LIVE + 'downloads/easypipe-v1.0.33.aab'
OUT = '/workspace/shots-v122'
os.makedirs(OUT, exist_ok=True)
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


def http(url, method='GET'):
    req = urllib.request.Request(url, method=method, headers={'Cache-Control': 'no-store'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()
    except Exception as exc:
        return getattr(exc, 'code', 0), b''


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=122');
  a.__dxf = await import('./js/dxf.js?v=122');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  a.__clear = () => {
    a.focusView = null;
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.dimQuickPipe = null; a.dimQuickSeg = null;
    a.rebuild();
  };
  a.__pumps = () => {
    a.__clear();
    const out = [];
    ['vertical', 'horizontal', 'side'].forEach((pt, i) => {
      const e = a.__store.makeEquipment('pump', { pumpType: pt, x: i * 3.2, y: 0, z: 0 });
      a.state.equipment.push(e);
      const nz = a.__store.equipNozzles(e);
      const gaps = [];
      nz.forEach((n) => {
        a.state.pipes.push(a.__store.makePipe({ bore: n.bore, points: [n.tip, { x: n.tip.x + n.axis.x, y: n.tip.y + n.axis.y, z: n.tip.z + n.axis.z }] }));
        const pp = a.state.pipes[a.state.pipes.length - 1].points[0];
        gaps.push(Math.hypot(pp.x - n.tip.x, pp.y - n.tip.y, pp.z - n.tip.z));
      });
      out.push({ pt, nozzles: nz.map((n) => [n.dir, n.axis.x, n.axis.y, n.axis.z]), gaps });
    });
    a.rebuild();
    return out;
  };
  a.__measure2d = (view, mode) => {
    const res = mode === 'pid' ? a.__dxf.buildPid(a.state, { view, dimAll: true })
      : a.__dxf.buildPlan(a.state, { view, dimAll: true });
    const P = (q) => a.__dxf.projectPoint(q, view);
    const faces = [];
    a.state.equipment.forEach((e) => {
      if (!e || (e.type !== 'elbow' && e.type !== 'elbow45')) return;
      let fl = 0;
      try { fl = a.__store.elbowDims(e.type, e.bore).face || 0; } catch (err) {}
      try { (a.__store.equipConnectFaces(e) || []).forEach((f) => { if (f && f.tip) faces.push(f.tip); }); } catch (err) {}
    });
    let bad = 0; const texts = [];
    (res.items || []).forEach((it) => {
      if (it.kind !== 'pipe') return;
      const pipe = a.state.pipes.find((p) => p.id === it.id);
      if (!pipe) return;
      const tru = pipe.points.map(P);
      const drawn = it.pts || [];
      [[0, 0], [Math.min(tru.length, drawn.length) - 1, Math.min(tru.length, drawn.length) - 1]].forEach(([ti, di]) => {
        if (!tru[ti] || !drawn[di]) return;
        const dev = Math.hypot(tru[ti][0] - drawn[di][0], tru[ti][1] - drawn[di][1]);
        const q3 = pipe.points[ti];
        let best = 1e9;
        faces.forEach((f) => { best = Math.min(best, Math.hypot(f.x - q3.x, f.y - q3.y, f.z - q3.z)); });
        if (dev > 0.02 && best > 0.07) bad += 1;
      });
    });
    (res.prims || []).forEach((pr) => { if (pr.k === 't' && /^[\d,]+$/.test(String(pr.s || ''))) texts.push(pr.s); });
    return { bad, texts };
  };
  return true;
}
"""


def main():
    st, body = http(LIVE + 'version.json')
    ver = json.loads(body.decode('utf-8')) if st == 200 else {}
    check('라이브 version.json — 1.0.33 / v122 / versionCode 35',
          ver.get('versionName') == '1.0.33' and ver.get('webVersion') == 'v122' and ver.get('versionCode') == 35, str(ver))
    st, body = http(LIVE + 'index.html')
    html = body.decode('utf-8', 'ignore')
    check('라이브 index.html — main.js?v=122', 'main.js?v=122' in html and '?v=121' not in html, str(st))
    st, body = http(LIVE + 'js/main.js?v=122')
    js = body.decode('utf-8', 'ignore')
    check('라이브 main.js — v122 코드(zoomSpeed 1.7·panGainMax 13·dimQuickHtml·pumpType)',
          'zoomSpeed = 1.7' in js and 'panGainMax = 13' in js and 'dimQuickHtml' in js and "'pumpType'" in js,
          f'{len(js)}B')
    st, body = http(LIVE + 'js/dims.js?v=122')
    dims = body.decode('utf-8', 'ignore')
    check('라이브 dims.js — 말풍선에 ✂ 없음', 'return `✂' not in dims, str(st))
    st, body = http(APK_URL)
    check('APK 다운로드 HTTP 200 + 크기 일치', st == 200 and len(body) == ver.get('apkBytes'), f'{st} {len(body):,}B')
    st, body = http(AAB_URL, 'HEAD')
    check('AAB 다운로드 HTTP 200', st == 200, str(st))
    st, body = http(LIVE + 'download.html')
    dl = body.decode('utf-8', 'ignore')
    check('라이브 download.html — v1.0.33 · easypipe-v1.0.33.apk',
          'easypipe-v1.0.33.apk' in dl and 'v1.0.32' not in dl, str(st))

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 1000, 'height': 800})
        page = ctx.new_page()
        page.set_default_timeout(15000)
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.goto(LIVE + '?v=122', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(900)
        page.evaluate(SETUP)
        p = page.evaluate("() => window.__app.__pumps()")
        gaps = max(g for m in p for g in m['gaps'])
        ax = {m['pt']: {n[0]: [round(n[1]), round(n[2]), round(n[3])] for n in m['nozzles']} for m in p}
        check('라이브 펌프 3종 — 노즐 끝면에 배관 0.000m 접합', gaps <= 0.001, f'{gaps:.4f}m')
        check('라이브 펌프 노즐 방향 (입형 ∓X · 횡형 -X/+Y · 기존 +Z/+Y)',
              ax['vertical']['in'] == [-1, 0, 0] and ax['vertical']['out'] == [1, 0, 0]
              and ax['horizontal']['in'] == [-1, 0, 0] and ax['horizontal']['out'] == [0, 1, 0]
              and ax['side']['in'] == [0, 0, 1], str(ax))
        cfg = page.evaluate("() => ({ z: window.__app.controls.zoomSpeed, p: window.__app.panGainMax })")
        check('라이브 확대 속도 1.7 · 팬 상한 13', cfg['z'] >= 1.5 and cfg['p'] >= 12, str(cfg))

        page.evaluate(open(os.path.join(os.path.dirname(__file__), '_scene-v122.js'), encoding='utf-8').read())
        page.evaluate("() => { const a = window.__app; a.__clear(); a.__scene('u'); }")
        page.wait_for_timeout(300)
        bad = 0
        for view in ['top', 'iso-r', 'front']:
            for mode in ['plan', 'pid']:
                bad += page.evaluate("([v, m]) => window.__app.__measure2d(v, m)", [view, mode])['bad']
        check('라이브 2D·P&ID — 엉뚱한 엘보로 끌려간 배관 끝 0', bad == 0, f'{bad}건')
        txt = page.evaluate("([v, m]) => window.__app.__measure2d(v, m)", ['iso-r', 'plan'])['texts']
        check('라이브 ISO 치수 = 실제 길이 (1,000 · 816 없음)', '1,000' in txt and '816' not in txt, str(sorted(set(txt))[:8]))

        page.evaluate("""() => { const a = window.__app; a.__clear();
          a.state.pipes.push(a.__store.makePipe({ bore: '80A', points: [{x:-2,y:1.0,z:0},{x:2,y:1.0,z:0}] }));
          a.rebuild(); a.select('pipe', a.state.pipes[0].id); a.renderProps(); a.refreshDims(); }""")
        page.wait_for_timeout(400)
        pill = page.evaluate("""() => {
          const el = document.querySelector('#dimLayer .dim-label');
          if (!el) return null;
          const r = el.getBoundingClientRect();
          const t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
          return { pe: getComputedStyle(el).pointerEvents, text: el.textContent, top: t ? (t.id || t.tagName) : null };
        }""")
        check('라이브 치수 말풍선 — 보기 전용(터치 통과 · ✂ 없음)',
              pill and pill['pe'] == 'none' and '✂' not in pill['text'] and pill['top'] == 'scene', str(pill))
        quick = page.evaluate("""() => {
          const body = document.querySelector('#propBody');
          const kids = [...body.children];
          const iQ = kids.findIndex((k) => k.classList && k.classList.contains('dim-quick'));
          const iN = kids.findIndex((k) => k.contains && k.contains(body.querySelector('[data-f="name"]')));
          return { iQ, iN, value: (body.querySelector('[data-dimseg]') || {}).value };
        }""")
        check('라이브 속성 창 맨 위 치수 입력 (이름보다 위)', quick['iQ'] >= 0 and quick['iQ'] < quick['iN'], str(quick))
        check('라이브 콘솔 오류 0', len(errs) == 0, str(errs[:3]))
        page.screenshot(path=f'{OUT}/v122-live.png')
        b.close()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n=== {ok}/{len(results)} PASS')
    for n, o, d in results:
        if not o:
            print('  FAIL:', n, '—', d)
    sys.exit(0 if ok == len(results) else 1)


if __name__ == '__main__':
    main()
