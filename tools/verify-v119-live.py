#!/usr/bin/env python3
"""이지배관 v119 라이브 확인 — 배포된 GitHub Pages 에서 45° 티·부속 자리 수정이 실제로 도는지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=119

  · version.json 이 v1.0.30 / v119 / versionCode 32 / APK 경로를 가리키는지
  · 라이브 index.html 이 `main.js?v=119`·`style.css?v=119` 로 부르고, main.js 에 `dvDir` 수정이 있는지
  · 라이브에서 45° 엘보 → `50` → `티` : 티 입구 접합면이 배관 끝에 맞물리고(겹침 ≤5mm · 옆 ≤1mm)
    중심축이 45° 인지 · 티 뒤 `300` 이 45° 로 이어지고 엘보가 더 앉지 않는지
  · 라이브 90° · 수직은 예전 자리 그대로인지
  · APK·AAB 다운로드 URL HTTP 200 · APK 크기 = version.json apkBytes

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v119-live.py
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
OUT = '/workspace/shots-v119'
os.makedirs(OUT, exist_ok=True)
results = []
C45 = 0.70710678


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=119');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  const S = a.__store;
  const V = (o) => [+o.x.toFixed(5), +o.y.toFixed(5), +o.z.toFixed(5)];
  a.__clear = () => {
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.diagMode = 'up';
    a.lastDirV = null; a.cmdCursor = { x: 0, y: 0.5, z: 0 };
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0; a.cmdBore = '100A';
    a.setCmdConn('none', true);
    a.rebuild();
  };
  a.__fit = (eqIdx, inPipeIdx, outPipeIdx) => {
    const e = a.state.equipment[eqIdx];
    const ports = S.equipPorts(e);
    const pipes = a.state.pipes;
    const P = pipes[inPipeIdx].points;
    const end = P[P.length - 1], prev = P[P.length - 2];
    let u = [end.x - prev.x, end.y - prev.y, end.z - prev.z];
    const ul = Math.hypot(...u) || 1;
    u = u.map((v) => v / ul);
    let ent = null;
    ports.forEach((p) => {
      const along = (p.tip.x - end.x) * u[0] + (p.tip.y - end.y) * u[1] + (p.tip.z - end.z) * u[2];
      if (!ent || along < ent.along) ent = { along, p };
    });
    const d = [ent.p.tip.x - end.x, ent.p.tip.y - end.y, ent.p.tip.z - end.z];
    const along = d[0] * u[0] + d[1] * u[1] + d[2] * u[2];
    const perp = [d[0] - along * u[0], d[1] - along * u[1], d[2] - along * u[2]];
    const dv = Array.isArray(e.dir) ? e.dir.map((v) => +v.toFixed(5)) : null;
    const out = {
      type: e.type, w: e.w, dir: dv, center: V({ x: e.x, y: e.y, z: e.z }),
      pipeEnd: V(end), pipeDir: u.map((v) => +v.toFixed(5)),
      entranceNid: ent.p.nid, overlap: +(-along).toFixed(6), perp: +Math.hypot(...perp).toFixed(6),
      types: a.state.equipment.map((q) => q.type),
    };
    if (outPipeIdx != null && pipes[outPipeIdx]) {
      const O = pipes[outPipeIdx].points;
      const st = O[0], nx = O[1] || O[0];
      let ou = [nx.x - st.x, nx.y - st.y, nx.z - st.z];
      const ol = Math.hypot(...ou) || 1;
      ou = ou.map((v) => v / ol);
      let exit = null;
      ports.forEach((p) => {
        const along2 = (p.tip.x - st.x) * ou[0] + (p.tip.y - st.y) * ou[1] + (p.tip.z - st.z) * ou[2];
        if (!exit || along2 > exit.along) exit = { along: along2, p };
      });
      out.exitNid = exit.p.nid;
      out.exitGap = +Math.hypot(exit.p.tip.x - st.x, exit.p.tip.y - st.y, exit.p.tip.z - st.z).toFixed(6);
      out.outPipeDir = ou.map((v) => +v.toFixed(5));
    }
    return out;
  };
  a.__cam = (p, t) => {
    a.camAnim = null;
    a.camera.position.set(p[0], p[1], p[2]);
    a.controls.target.set(t[0], t[1], t[2]);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
  };
  window.dispatchEvent(new Event('resize'));
  return { mainSrc: (document.querySelector('script[src*="main.js"]') || {}).src,
           css: (document.querySelector('link[href*="style.css"]') || {}).href };
}
"""


def main():
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={'width': 900, 'height': 780}, device_scale_factor=2)
        page = ctx.new_page()
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(LIVE + '?v=119', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(1200)
        s = page.evaluate(SETUP)
        print('  ', json.dumps(s, ensure_ascii=False))
        check('라이브 index.html 이 main.js?v=119 로 부름', 'v=119' in (s['mainSrc'] or ''), str(s['mainSrc']))
        check('라이브 style.css?v=119', 'v=119' in (s['css'] or ''), str(s['css']))

        msrc = page.request.get(LIVE + 'js/main.js?v=119').text()
        check('라이브 main.js — dvDir(진행 벡터로 전진) 수정 포함', 'dvDir' in msrc and 'spec.dir' in msrc,
              f'{len(msrc)}자')

        # ① 라이브 45° 엘보 → 50 → 티
        d = page.evaluate("""() => { const a = window.__app; a.__clear();
          a.runCommandLine('100a 오른쪽 800');
          a.runCommandLine('45엘보');
          a.runCommandLine('50');
          const pi = a.state.pipes.length - 1;
          a.runCommandLine('티');
          const f = a.__fit(a.state.equipment.length - 1, pi, null);
          const e = a.state.equipment[a.state.equipment.length - 1];
          a.__cam([e.x - 0.42, e.y + 0.34, 0.62], [e.x - 0.02, e.y - 0.02, 0]);
          return f; }""")
        print('  라이브 티:', json.dumps({k: d[k] for k in ('w', 'dir', 'entranceNid', 'overlap', 'perp', 'types')},
                                    ensure_ascii=False))
        check('라이브 — 티 입구(runA) 겹침 ≤5mm', d['overlap'] <= 0.005, f"{d['overlap']*1000:.1f}mm")
        check('라이브 — 티가 옆으로 비껴 앉지 않는다(≤1mm)', d['perp'] <= 0.001, f"{d['perp']*1000:.2f}mm")
        check('라이브 — 티 입구 = runA 접합면', d['entranceNid'] == 'runA', d['entranceNid'])
        check('라이브 — 티 중심축 45°', d['dir'] is not None and abs(d['dir'][0] - C45) < 2e-3
              and abs(d['dir'][1] - C45) < 2e-3, str(d['dir']))
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/v119-live-tee-45deg.png')

        # ② 라이브 — 티 뒤 이어 그리기
        d2 = page.evaluate("""() => { const a = window.__app; a.__clear();
          a.runCommandLine('100a 오른쪽 800');
          a.runCommandLine('45엘보');
          a.runCommandLine('50');
          a.runCommandLine('티');
          a.runCommandLine('300');
          return a.__fit(1, 1, a.state.pipes.length - 1); }""")
        print('  라이브 이어 그리기:', json.dumps({k: d2.get(k) for k in ('outPipeDir', 'exitNid', 'exitGap', 'types')},
                                          ensure_ascii=False))
        check('라이브 — 티 뒤 배관도 45°', abs(d2['outPipeDir'][0] - C45) < 3e-3 and abs(d2['outPipeDir'][1] - C45) < 3e-3,
              str(d2['outPipeDir']))
        check('라이브 — 뒤 배관이 출구 접합면에 맞물린다(≤5mm)', d2['exitGap'] <= 0.005,
              f"{d2['exitGap']*1000:.1f}mm · {d2['exitNid']}")
        check('라이브 — 엘보가 더 앉지 않는다', d2['types'].count('elbow45') == 1, str(d2['types']))

        # ③ 라이브 — 90°·수직은 그대로
        for tag, cmds in (('90° x축 티', ['100a 오른쪽 800', '티']), ('수직 y축 티', ['100a 위로 800', '티'])):
            d3 = page.evaluate("""(cmds) => { const a = window.__app; a.__clear();
              cmds.forEach((c) => a.runCommandLine(c));
              return a.__fit(a.state.equipment.length - 1, a.state.pipes.length - 1, null); }""", cmds)
            print(f"  라이브 {tag}: 중심 {d3['center']} · 겹침 {d3['overlap']*1000:.1f}mm · 옆 {d3['perp']*1000:.2f}mm")
            check(f'라이브 — {tag} 겹침 4mm·옆 0 그대로',
                  abs(d3['overlap'] - 0.004) <= 0.0012 and d3['perp'] <= 0.001,
                  f"{d3['overlap']*1000:.1f}mm / {d3['perp']*1000:.2f}mm")

        real = [e for e in errs if 'favicon' not in e and 'Failed to load resource' not in e]
        check('라이브 콘솔 오류 0', len(real) == 0, '; '.join(real[:3]) if real else '없음')
        b.close()

    with urllib.request.urlopen(LIVE + 'version.json', timeout=20) as fh:
        v = json.load(fh)
    check('라이브 version.json versionName 1.0.30', v.get('versionName') == '1.0.30', str(v.get('versionName')))
    check('라이브 version.json webVersion v119', v.get('webVersion') == 'v119', str(v.get('webVersion')))
    check('라이브 version.json versionCode 32', v.get('versionCode') == 32, str(v.get('versionCode')))
    check('라이브 version.json APK 경로', v.get('apk') == 'downloads/easypipe-v1.0.30.apk', str(v.get('apk')))

    for path in ('', 'download.html', 'downloads/easypipe-v1.0.30.apk', 'downloads/easypipe-v1.0.30.aab',
                 'version.json', 'js/main.js?v=119'):
        url = LIVE + path
        try:
            req = urllib.request.Request(url, method='HEAD')
            with urllib.request.urlopen(req, timeout=25) as r:
                code, size = r.status, int(r.headers.get('Content-Length') or 0)
        except Exception as e:
            code, size = 0, 0
            print('   ', url, 'ERR', e)
        check(f'HTTP 200 — /{path or "index"}', code == 200, f'{code} · {size}B')
        if path.endswith('.apk'):
            check('APK 크기 = version.json apkBytes', size == v.get('apkBytes'), f'{size} vs {v.get("apkBytes")}')

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    for n, o, d in results:
        if not o:
            print('  FAIL ' + n + (f' — {d}' if d else ''))
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
