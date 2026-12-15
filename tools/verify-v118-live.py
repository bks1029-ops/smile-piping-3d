#!/usr/bin/env python3
"""이지배관 v118 라이브 확인 — 배포된 GitHub Pages 에서 세 가지 수정이 실제로 도는지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=118

  · version.json 이 v1.0.29 / v118 / versionCode 30 / APK 경로를 가리키는지
  · 라이브 웹앱에 ① 플랜지 접합 경계 띠(flangeEdge) ② 단조 복귀 ③ 45° 직진이 들어갔는지
  · 라이브에서 판 2장에 띠 2개씩 붙고, 픽셀로 접합선이 실제로 어두워지는지
  · 라이브에서 45° 엘보 → `50` 이 출구 방향 그대로 50mm 인지
  · 라이브에서 단조 볼밸브 → 일반 배관으로 옮기면 cmdConn none 인지
  · APK 다운로드 URL HTTP 200 · 크기 = version.json apkBytes

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v118-live.py
"""
import json
import os
import sys
import urllib.request

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
OUT = '/workspace/shots-v118'
os.makedirs(OUT, exist_ok=True)
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=118');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  const T3 = a.__three;
  a.__clear = () => {
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.lastDirV = null; a.cmdCursor = { x: 0, y: 0.5, z: 0 };
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0; a.setCmdConn('none', true);
    a.rebuild();
  };
  a.__audit = () => {
    const plates = [], bands = [];
    a.scene.traverse((o) => {
      if (!o.isMesh) return;
      if (o.userData && o.userData.flange) plates.push(o);
      else if (o.userData && o.userData.flangeEdge) bands.push(o);
    });
    return { plates: plates.length, bands: bands.length,
             edgeSample: plates.length ? plates[0].userData.flange : null,
             bandGeo: bands.length ? (bands[0].geometry.parameters || null) : null,
             bandColor: bands.length && bands[0].material && bands[0].material.color
               ? bands[0].material.color.getHexString() : null };
  };
  a.__cam = (p, t) => {
    a.camAnim = null;
    a.camera.position.set(p[0], p[1], p[2]);
    a.controls.target.set(t[0], t[1], t[2]);
    a.camera.lookAt(a.controls.target); a.controls.update();
  };
  a.__bands = (on) => { a.scene.traverse((o) => { if (o.userData && o.userData.flangeEdge) o.visible = on; }); };
  a.__seamCircle = (cx, cy, cz, R, n) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const out = [];
    for (let i = 0; i < (n || 64); i += 1) {
      const ang = (Math.PI * 2 * i) / (n || 64);
      const v = new T3.Vector3(cx, cy + Math.cos(ang) * R, cz + Math.sin(ang) * R).project(a.camera);
      out.push([(v.x * 0.5 + 0.5) * r.width, (-v.y * 0.5 + 0.5) * r.height]);
    }
    return { pts: out, w: window.innerWidth, h: window.innerHeight, left: r.left, top: r.top };
  };
  a.__dump = () => ({
    pipes: a.state.pipes.map((p) => p.points.map((q) => [+q.x.toFixed(4), +q.y.toFixed(4), +q.z.toFixed(4)])),
    eq: a.state.equipment.map((e) => ({ t: e.type, conn: e.conn })),
    conn: a.cmdConn, pad: a.__padInfo(),
  });
  a.__padInfo = () => { const el = document.querySelector('#padInfo'); return el ? el.textContent : ''; };
  a.__lastEquip = () => a.state.equipment[a.state.equipment.length - 1] || null;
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
        page.goto(LIVE + '?v=118', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(1200)
        s = page.evaluate(SETUP)
        print('  ', json.dumps(s, ensure_ascii=False))
        check('라이브 index.html 이 main.js?v=118 로 부름', 'v=118' in (s['mainSrc'] or ''), str(s['mainSrc']))
        check('라이브 style.css?v=118', 'v=118' in (s['css'] or ''), str(s['css']))

        # 라이브 소스에 수정이 들어갔는지
        src = page.request.get(LIVE + 'js/builders.js?v=118').text()
        msrc = page.request.get(LIVE + 'js/main.js?v=118').text()
        check('라이브 builders.js — flangeEdge 접합 띠', 'flangeEdge' in src and 'R * 1.002' in src, 'flangeEdge')
        check('라이브 main.js — 단조 복귀(용접타입)', '단조를 풀고 기본(용접타입)으로 되돌린다' in msrc, 'cmdConn reset')
        check('라이브 main.js — 45° 같은 방향이면 꺾지 않음', '이미 같은 방향이면 꺾지 않는다' in msrc, 'outward45')
        check('라이브 main.js — 엘보 outDir 이어받기', 'spec.outDir.length === 3' in msrc, 'aimAt outDir')

        # ① 라이브 장면 — 판 2장에 띠 2개씩 + 픽셀
        page.evaluate("""() => { const a = window.__app; const S = a.__store;
          a.__clear();
          const T = S.flangeTh('50A');
          a.state.equipment.push(S.makeEquipment('flange', { name: 'A', bore: '50A', x: -T / 2, y: 1.0, z: 0 }));
          a.state.equipment.push(S.makeEquipment('flange', { name: 'B', bore: '50A', x: T / 2, y: 1.0, z: 0 }));
          a.state.pipes.push(S.makePipe({ name: 'P1', bore: '50A', points: [{ x: -1.4, y: 1.0, z: 0 }, { x: -T, y: 1.0, z: 0 }] }));
          a.state.pipes.push(S.makePipe({ name: 'P2', bore: '50A', points: [{ x: T, y: 1.0, z: 0 }, { x: 1.4, y: 1.0, z: 0 }] }));
          a.rebuild();
          a.__cam([-0.16, 1.22, 0.62], [0, 1.0, 0]); }""")
        au = page.evaluate('() => window.__app.__audit()')
        print('  판', au['plates'], '띠', au['bands'], '띠 지오', json.dumps(au['bandGeo'], ensure_ascii=False))
        check('라이브 — 판 2 · 띠 4', au['plates'] == 2 and au['bands'] == 4, f"{au['plates']} / {au['bands']}")
        check('라이브 — 띠 지오메트리 40각·뚜껑없음·높이 2.2mm',
              au['bandGeo'] and au['bandGeo'].get('radialSegments') == 40
              and au['bandGeo'].get('openEnded') is True
              and abs(au['bandGeo'].get('height', 0) - 0.0022) < 1e-9,
              json.dumps(au['bandGeo'], ensure_ascii=False))
        check('라이브 — 띠 재질 #1f252b', au['bandColor'] == '1f252b', str(au['bandColor']))
        check('라이브 — 판 외경은 그대로(50A 155mm)',
              au['edgeSample'] and abs(au['edgeSample']['R'] * 2 - 0.155) < 1e-6,
              json.dumps(au['edgeSample'], ensure_ascii=False))

        circle = page.evaluate("""() => { const S = window.__app.__store;
          return window.__app.__seamCircle(0, 1.0, 0, S.flangeOd('50A') / 2 * 1.002, 96); }""")
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/v118-live-on.png')
        page.evaluate('() => window.__app.__bands(false)')
        page.wait_for_timeout(300)
        page.screenshot(path=f'{OUT}/v118-live-off.png')
        page.evaluate('() => window.__app.__bands(true)')
        on = np.asarray(Image.open(f'{OUT}/v118-live-on.png').convert('L'), dtype=float)
        off = np.asarray(Image.open(f'{OUT}/v118-live-off.png').convert('L'), dtype=float)
        mask = (off >= 110) & (on <= off * 0.75)
        cnt = int(mask.sum())
        onm = float(on[mask].mean()) if cnt else 0.0
        offm = float(off[mask].mean()) if cnt else 0.0
        print(f'  라이브 픽셀 — {cnt}px · 밝기 OFF {offm:.0f} → ON {onm:.0f}')
        check('라이브 — 접합면 자리가 실제로 어두워진다', cnt >= 300, f'{cnt}px')
        check('라이브 — 판 테두리는 밝고 접합선만 어둡다(대비 1.8배 이상)',
              offm >= 1.8 * onm, f'OFF {offm:.0f} vs ON {onm:.0f}')

        # ② 라이브 45° 엘보 → 50
        d = page.evaluate("""() => { const a = window.__app; a.__clear();
          a.runCommandLine('100a 오른쪽 800');
          a.runCommandLine('45엘보');
          a.setDiagMode('up'); a.tapDir('y', 1);
          a.runCommandLine('50');
          return a.__dump(); }""")
        p0, p1 = d['pipes'][-1][0], d['pipes'][-1][-1]
        dv = [p1[i] - p0[i] for i in range(3)]
        ln = sum(x * x for x in dv) ** 0.5
        u = [x / ln for x in dv]
        n45 = sum(1 for e in d['eq'] if e['t'] == 'elbow45')
        n90 = sum(1 for e in d['eq'] if e['t'] == 'elbow')
        print(f"  라이브 45° → {ln*1000:.1f}mm 방향 ({u[0]:.3f}, {u[1]:.3f}, {u[2]:.3f}) · 엘보45 {n45} · 엘보90 {n90}")
        check('라이브 — 45° 엘보 → 50mm', 0.045 <= ln <= 0.055, f'{ln*1000:.1f}mm')
        check('라이브 — 출구 방향(√½,√½,0) 그대로', abs(u[0] - 0.7071) < 2e-3 and abs(u[1] - 0.7071) < 2e-3,
              f'({u[0]:.4f}, {u[1]:.4f}, {u[2]:.4f})')
        check('라이브 — 엘보가 하나 더 생기지 않는다', n45 == 1 and n90 == 0, f'{n45} / {n90}')

        # ③ 라이브 단조 복귀
        f = page.evaluate("""() => { const a = window.__app; a.__clear();
          a.runCommandLine('100a 오른쪽 800');
          a.runCommandLine('단조 볼밸브');
          const v = a.state.equipment.find((e) => e.type === 'ball');
          a.aimAt(v);
          const onValve = a.cmdConn;
          a.aimAt(a.state.pipes[0]);
          const onPipe = a.cmdConn;
          a.runCommandLine('45엘보 위로 400');
          return { onValve, onPipe, pad: a.__padInfo(), elbow: a.__lastEquip().type,
                   elbowConn: a.__lastEquip().conn, valve: v ? v.conn : null }; }""")
        print('  ', json.dumps(f, ensure_ascii=False))
        check('라이브 — 단조 밸브 conn forged', f['valve'] == 'forged', str(f['valve']))
        check('라이브 — 단조 밸브에서 이어 그리면 단조', f['onValve'] == 'forged', str(f['onValve']))
        check('라이브 — 일반 배관으로 옮기면 용접 복귀', f['onPipe'] == 'none', str(f['onPipe']))
        check('라이브 — 그 자리 엘보는 용접(conn none)', f['elbowConn'] == 'none', f"{f['elbow']} / {f['elbowConn']}")
        check('라이브 — 조이스틱 표시 선택안함', '선택안함' in (f['pad'] or ''), str(f['pad']))

        page.screenshot(path=f'{OUT}/v118-live-scene.png')
        real = [e for e in errs if 'favicon' not in e and 'Failed to load resource' not in e]
        check('라이브 콘솔 오류 0', len(real) == 0, '; '.join(real[:3]) if real else '없음')
        b.close()

    with urllib.request.urlopen(LIVE + 'version.json', timeout=20) as fh:
        v = json.load(fh)
    check('라이브 version.json versionName 1.0.29', v.get('versionName') == '1.0.29', str(v.get('versionName')))
    check('라이브 version.json webVersion v118', v.get('webVersion') == 'v118', str(v.get('webVersion')))
    check('라이브 version.json versionCode 30', v.get('versionCode') == 30, str(v.get('versionCode')))
    check('라이브 version.json APK 경로', v.get('apk') == 'downloads/easypipe-v1.0.29.apk', str(v.get('apk')))

    # 배포 파일 HTTP 200
    for path in ('', 'download.html', 'downloads/easypipe-v1.0.29.apk', 'downloads/easypipe-v1.0.29.aab',
                 'version.json', 'js/builders.js?v=118'):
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
