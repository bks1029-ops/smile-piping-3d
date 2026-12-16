#!/usr/bin/env python3
"""이지배관 v124 라이브 확인 — 배포된 GitHub Pages 에서 v124 기능이 실제로 도는지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=124

  · version.json = v1.0.35 / v124 / versionCode 37 · APK·AAB 경로·크기
  · 라이브 index.html 이 main.js?v=124 로 부르는지 · main.js 안에 v124 코드가 있는지
  · 라이브에서 ① 파란 엘보 끝 자동 잇기 → 새 배관·엘보 파랑 이어받기 ② 꺾임 모서리 뒤 배관을 피해 우회(충돌 0)
  · APK·AAB 다운로드 HTTP 200 · APK 크기 = version.json apkBytes · download.html 문구

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v124-live.py
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
APK_URL = LIVE + 'downloads/easypipe-v1.0.35.apk'
AAB_URL = LIVE + 'downloads/easypipe-v1.0.35.aab'
OUT = '/workspace/shots-v124'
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
  a.__store = await import('./js/store.js?v=124');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  a.__screenOf = (p) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const v = new a.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  };
  a.__clear = () => {
    a.cancelLinkRoute();
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.lastDirV = null;
    a.cmdCursor = { x: 0, y: 0.5, z: 0 }; a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0; a.cmdBore = '80A';
    a.cmdMaterial = 'carbon'; a.dirFrame = 'plan';
    a.setCmdConn('none', true);
    a.rebuild();
  };
  a.__look = (cx, cy, cz, tx, ty, tz) => {
    a.camAnim = null;
    a.camera.position.set(cx, cy, cz);
    a.controls.target.set(tx, ty, tz);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    a._orbitD = a.camera.position.distanceTo(a.controls.target);
  };

  // ① 파란 엘보 끝에서 잇기 — 색 이어받기
  a.__runElbow = () => {
    const S = a.__store;
    a.__clear();
    const src = S.makePipe({ name: 'SRC-80A', bore: '80A', color: '#1f5fd0',
      points: [{ x: 0.2, y: 0.6, z: 0 }, { x: 1.086, y: 0.6, z: 0 }] });
    const el = S.makeEquipment('elbow', { name: 'EL-101', x: 1.2, y: 0.6, z: 0, bore: '80A',
      inDir: [-1, 0, 0], outDir: [0, 1, 0], rot: a.rotForDir({ x: 0, y: 1, z: 0 }, 0), color: '#1f5fd0' });
    const dst = S.makePipe({ name: 'DST-80A', bore: '80A',
      points: [{ x: 2.4, y: 1.4, z: 0 }, { x: 3.0, y: 1.4, z: 0 }] });
    a.state.pipes.push(src, dst); a.state.equipment.push(el);
    a.rebuild();
    const up = S.equipConnectFaces(el).find((f) => Math.abs(f.axis.y) > 0.9);
    a.setCmdBore('80A');
    a.setCmdCursor({ ...up.tip }, true);
    a.__look(2.3, 2.3, 3.4, 1.4, 1.0, 0.0);
    a.setLinkMode(true);
    const scr = a.__screenOf({ x: 2.4, y: 1.4, z: 0 });
    a.handleCanvasTap({ clientX: scr.x, clientY: scr.y });
    const st = a.linkRoute;
    if (!st) return { err: 'no route', toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' };
    const r = st.cands[st.index];
    const color = st.color || null;
    const col = r.colCount || 0;
    const before = new Set(a.state.pipes.map((p) => p.id));
    const beforeEq = new Set(a.state.equipment.map((e) => e.id));
    a.commitLinkRoute();
    return {
      color, col, elbows: (r.elbows || []).length, len: +r.len.toFixed(2),
      newPipeColors: a.state.pipes.filter((p) => !before.has(p.id)).map((p) => p.color || null),
      newElbowColors: a.state.equipment.filter((e) => !beforeEq.has(e.id)).map((e) => e.color || null),
      toast: (document.querySelector('#toastHost .toast') || {}).textContent || '',
    };
  };

  // ② 꺾임 모서리 뒤 배관 — 엘보 모서리까지 피해 우회
  a.__runCorner = () => {
    const S = a.__store;
    a.__clear();
    const src = S.makePipe({ name: 'SRC-80A', bore: '80A',
      points: [{ x: -0.6, y: 0.6, z: 0 }, { x: 0.0, y: 0.6, z: 0 }] });
    const behind = S.makePipe({ name: 'BACK-80A', bore: '80A',
      points: [{ x: 2.185, y: 0.565, z: -0.8 }, { x: 2.185, y: 0.565, z: 0.8 }] });
    const dst = S.makePipe({ name: 'DST-80A', bore: '80A',
      points: [{ x: 2.4, y: 1.4, z: 0 }, { x: 3.0, y: 1.4, z: 0 }] });
    a.state.pipes.push(src, behind, dst);
    a.rebuild();
    a.setCmdBore('80A');
    a.setCmdCursor({ x: 0, y: 0.6, z: 0 }, true);
    a.__look(2.2, 1.6, 2.6, 1.4, 0.9, 0.0);
    a.setLinkMode(true);
    const scr = a.__screenOf({ x: 2.4, y: 1.4, z: 0 });
    a.handleCanvasTap({ clientX: scr.x, clientY: scr.y });
    const st = a.linkRoute;
    if (!st) return { err: 'no route', toast: (document.querySelector('#toastHost .toast') || {}).textContent || '' };
    const r = st.cands[st.index];
    const beforeEq = new Set(a.state.equipment.map((e) => e.id));
    const out = {
      col: r.colCount || 0, elbows: (r.elbows || []).length,
      pts: r.points.map((p) => [+p.x.toFixed(3), +p.y.toFixed(3), +p.z.toFixed(3)]),
    };
    a.commitLinkRoute();
    // 새 엘보 모서리에서 뒤쪽 배관(중심선)까지 실측 거리 − 반지름 합
    const bp = behind.points;
    const R = S.boreOd('80A') / 2;
    let minGap = Infinity;
    a.state.equipment.filter((e) => !beforeEq.has(e.id)).forEach((e) => {
      let d = Infinity;
      for (let i = 1; i < bp.length; i += 1) {
        const a0 = bp[i - 1], b0 = bp[i];
        const dx = b0.x - a0.x, dy = b0.y - a0.y, dz = b0.z - a0.z;
        const l2 = dx * dx + dy * dy + dz * dz || 1;
        let t = ((e.x - a0.x) * dx + (e.y - a0.y) * dy + (e.z - a0.z) * dz) / l2;
        t = Math.max(0, Math.min(1, t));
        const q = { x: a0.x + dx * t, y: a0.y + dy * t, z: a0.z + dz * t };
        d = Math.min(d, Math.hypot(e.x - q.x, e.y - q.y, e.z - q.z));
      }
      minGap = Math.min(minGap, d - R - R);
    });
    out.minElbowGap = minGap === Infinity ? null : +minGap.toFixed(4);
    return out;
  };
  return true;
}
"""


def main():
    st, body = http(LIVE + 'version.json')
    ver = json.loads(body.decode('utf-8')) if st == 200 else {}
    check('라이브 version.json — 1.0.35 / v124 / versionCode 37',
          ver.get('versionName') == '1.0.35' and ver.get('webVersion') == 'v124' and ver.get('versionCode') == 37,
          str(ver))
    st, body = http(LIVE + 'index.html')
    html = body.decode('utf-8', 'ignore')
    check('라이브 index.html — main.js?v=124', 'main.js?v=124' in html and '?v=123' not in html, str(st))
    st, body = http(LIVE + 'js/main.js?v=124')
    js = body.decode('utf-8', 'ignore')
    check('라이브 main.js — v124 코드(equipLineColor · 경로 전체 충돌 · 두 단 우회)',
          'equipLineColor' in js and 'v124 — 직관 구간' in js and 'emitLadder' in js,
          f'{len(js):,}B')
    st, body = http(APK_URL)
    check('APK 다운로드 HTTP 200 + 크기 일치', st == 200 and len(body) == ver.get('apkBytes'), f'{st} {len(body):,}B')
    st, body = http(AAB_URL, 'HEAD')
    check('AAB 다운로드 HTTP 200', st == 200, str(st))
    st, body = http(LIVE + 'download.html')
    dl = body.decode('utf-8', 'ignore')
    check('라이브 download.html — v1.0.35 · easypipe-v1.0.35.apk',
          'easypipe-v1.0.35.apk' in dl and 'v1.0.34' not in dl, str(st))

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 1000, 'height': 800})
        page = ctx.new_page()
        page.set_default_timeout(15000)
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.goto(LIVE + '?v=124', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.dirFrame','plan');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(900)
        page.evaluate(SETUP)
        r1 = page.evaluate("() => window.__app.__runElbow()")
        if r1.get('err'):
            check('라이브 — 파란 엘보 끝 잇기 실행', False, json.dumps(r1, ensure_ascii=False)[:300])
        else:
            print('  엘보 씬:', json.dumps({k: r1[k] for k in ('color', 'col', 'newPipeColors', 'newElbowColors', 'toast')}, ensure_ascii=False))
            check('라이브 — 파란 엘보 끝에서 색 이어받음 (#1f5fd0)',
                  r1['color'] == '#1f5fd0' and r1['newPipeColors'] and all(c == '#1f5fd0' for c in r1['newPipeColors'])
                  and r1['newElbowColors'] and all(c == '#1f5fd0' for c in r1['newElbowColors']),
                  json.dumps([r1['color'], r1['newPipeColors'], r1['newElbowColors']], ensure_ascii=False))
            check('라이브 — 접속부 오탐 없음 (충돌 0)', r1['col'] == 0, str(r1['col']))
        page.screenshot(path=f'{OUT}/v124-live-elbow.png')
        r2 = page.evaluate("() => window.__app.__runCorner()")
        if r2.get('err'):
            check('라이브 — 꺾임 모서리 씬 실행', False, json.dumps(r2, ensure_ascii=False)[:300])
        else:
            print('  모서리 씬:', json.dumps(r2, ensure_ascii=False))
            check('라이브 — 꺾임 모서리 뒤 배관을 피해 우회 (충돌 0)', r2['col'] == 0, str(r2['col']))
            check('라이브 — 새 엘보 모서리가 뒤쪽 배관을 파고들지 않는다 (실측 간격 ≥ 0)',
                  r2['minElbowGap'] is not None and r2['minElbowGap'] >= -1e-3, str(r2.get('minElbowGap')))
        page.screenshot(path=f'{OUT}/v124-live-corner.png')
        check('라이브 콘솔 오류 0', len(errs) == 0, str(errs[:3]))
        b.close()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n=== {ok}/{len(results)} PASS')
    for n, o, d in results:
        if not o:
            print('  FAIL:', n, '—', d)
    sys.exit(0 if ok == len(results) else 1)


if __name__ == '__main__':
    main()
