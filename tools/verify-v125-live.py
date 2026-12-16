#!/usr/bin/env python3
"""이지배관 v125 라이브 확인 — 배포된 GitHub Pages 에서 배관·부속 도장 색감 통일이 실제로 도는지.

  https://bks1029-ops.github.io/smile-piping-3d/?v=125

  · version.json = v1.0.36 / v125 / versionCode 38 · APK·AAB 경로·크기
  · 라이브 index.html 이 main.js?v=125 로 부르는지 · builders.js 안에 도장색 판정이 있는지
  · 라이브에서 파란 라인(직관·엘보·티·밸브·레듀샤·플랜지·캡·니쁠)이 모두 0.86/0.02 도장 재질인지,
    색을 고르지 않은 은색 밸브는 금속(0.35/0.9) 그대로인지
  · APK·AAB 다운로드 HTTP 200 · APK 크기 = version.json apkBytes · download.html 문구

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v125-live.py
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
APK_URL = LIVE + 'downloads/easypipe-v1.0.36.apk'
AAB_URL = LIVE + 'downloads/easypipe-v1.0.36.aab'
OUT = '/workspace/shots-v125'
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
  a.__store = await import('./js/store.js?v=125');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  a.__obj = (id) => a.findObject({ kind: 'equipment', id });
  // 부속 그룹에서 그 부속 색과 같은 몸통 재질들의 마감(r/m)을 모은다
  a.__finish = (id) => {
    const spec = a.state.equipment.find((e) => e.id === id);
    const want = String((spec && spec.color) || '').toLowerCase();
    const seen = new Map();
    let finish = null;
    const visit = (o) => {
      if (!o) return;
      if (o.userData && o.userData.finish && !finish) finish = o.userData.finish;
      if (o.isMesh && o.material) {
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach((m) => {
          const hex = m.color ? '#' + m.color.getHexString() : '';
          if (hex === want) seen.set(`${m.roughness}|${m.metalness}`, { hex, r: +m.roughness.toFixed(3), m: +m.metalness.toFixed(3) });
        });
      }
      (o.children || []).forEach(visit);
    };
    visit(a.__obj(id));
    return { type: spec && spec.type, color: want, finish, body: [...seen.values()] };
  };
  a.__pipeMat = (id) => {
    const obj = a.findObject({ kind: 'pipe', id });
    let out = null;
    const visit = (o) => {
      if (!o || out) return;
      if (o.isMesh && o.geometry && o.geometry.type === 'CylinderGeometry') {
        const m = o.material;
        out = { hex: '#' + m.color.getHexString(), r: +m.roughness.toFixed(3), m: +m.metalness.toFixed(3) };
      }
      (o.children || []).forEach(visit);
    };
    visit(obj);
    return out;
  };
  a.__look = (cx, cy, cz, tx, ty, tz) => {
    a.camAnim = null;
    a.camera.position.set(cx, cy, cz);
    a.controls.target.set(tx, ty, tz);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    a._orbitD = a.camera.position.distanceTo(a.controls.target);
  };
  // 파란 라인 한 줄 — 직관 + 엘보·티·밸브·레듀샤·플랜지·캡·니쁠, 그리고 무도장 은색 밸브
  a.__runBlue = () => {
    const S = a.__store;
    a.cancelLinkRoute();
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false;
    const BLUE = '#1f5fd0';
    const H = 0.6;
    const eq = a.state.equipment, pp = a.state.pipes;
    const ed = S.elbowDims('elbow', '80A');
    const face = ed.R + ed.Ls;
    const el = S.makeEquipment('elbow', { name: 'EL-1', x: -face, y: H, z: 0, bore: '80A',
      inDir: [0, -1, 0], outDir: [1, 0, 0], color: BLUE });
    pp.push(S.makePipe({ name: 'UP', bore: '80A', material: 'carbon', color: BLUE,
      points: [{ x: -face, y: H - face, z: 0 }, { x: -face, y: 0, z: 0 }] }));
    pp.push(S.makePipe({ name: 'A', bore: '80A', material: 'carbon', color: BLUE,
      points: [{ x: 0, y: H, z: 0 }, { x: 1.0, y: H, z: 0 }] }));
    const td = S.teeDims('80A', '80A');
    const tee = S.makeEquipment('tee', { name: 'TE-1', x: 1.0 + td.L / 2, y: H, z: 0,
      bore: '80A', bore1: '80A', bore2: '80A', color: BLUE });
    let x = 1.0 + td.L;
    pp.push(S.makePipe({ name: 'B', bore: '80A', material: 'carbon', color: BLUE,
      points: [{ x, y: H, z: 0 }, { x: x + 0.9, y: H, z: 0 }] }));
    x += 0.9;
    const valve = S.makeEquipment('valve', { name: 'GV-1', x: x + 0.132, y: H, z: 0, bore: '80A', color: BLUE });
    x = valve.x + valve.w / 2;
    const rd = S.reducerDims('80A', '50A');
    const red = S.makeEquipment('reducer', { name: 'RD-1', x: x + rd.H / 2, y: H, z: 0,
      bore: '80A', bore1: '80A', bore2: '50A', color: BLUE });
    x += rd.H;
    pp.push(S.makePipe({ name: 'C', bore: '50A', material: 'carbon', color: BLUE,
      points: [{ x, y: H, z: 0 }, { x: x + 0.5, y: H, z: 0 }] }));
    x += 0.5;
    const fl = S.makeEquipment('flange', { name: 'FL-1', x: x + S.flangeTh('50A') / 2, y: H, z: 0, bore: '50A', color: BLUE });
    x += S.flangeTh('50A');
    const cap = S.makeEquipment('cap', { name: 'CP-1', x: x + S.capDims('50A').E / 2, y: H, z: 0, bore: '50A', color: BLUE });
    const nip = S.makeEquipment('nipple', { name: 'NI-1', x: tee.x, y: H + td.M + 0.05, z: 0,
      bore: '80A', axis: 'y', color: BLUE });
    const silver = S.makeEquipment('valve', { name: 'GV-S', x: tee.x, y: H + td.M + 0.30, z: 0,
      bore: '80A', axis: 'y' });
    eq.push(el, tee, valve, red, fl, cap, nip, silver);
    a.rebuild();
    a.__look(-0.2, 1.4, 3.4, 1.35, 0.85, 0);
    return {
      blue: BLUE,
      pipeId: pp[1].id,
      ids: [el.id, tee.id, valve.id, red.id, fl.id, cap.id, nip.id],
      silverId: silver.id,
      defaults: {
        elbowDefault: a.__builders ? a.__builders.isPaintedFitting({ type: 'elbow', color: '#c9d0d6' }) : null,
      },
    };
  };
  return true;
}
"""


def main():
    st, body = http(LIVE + 'version.json')
    ver = json.loads(body.decode('utf-8')) if st == 200 else {}
    check('라이브 version.json — 1.0.36 / v125 / versionCode 38',
          ver.get('versionName') == '1.0.36' and ver.get('webVersion') == 'v125' and ver.get('versionCode') == 38,
          str(ver))
    st, body = http(LIVE + 'index.html')
    html = body.decode('utf-8', 'ignore')
    check('라이브 index.html — main.js?v=125', 'main.js?v=125' in html and '?v=124' not in html, str(st))
    st, body = http(LIVE + 'js/builders.js?v=125')
    js = body.decode('utf-8', 'ignore')
    check('라이브 builders.js — 도장색 판정(isPaintedFitting · 0.86/0.02)',
          'isPaintedFitting' in js and 'PAINT_ROUGHNESS' in js and 'PAINT_METALNESS' in js
          and 'isPaintedFitting(spec)' in js, f'{len(js):,}B')
    st, body = http(APK_URL)
    check('APK 다운로드 HTTP 200 + 크기 일치', st == 200 and len(body) == ver.get('apkBytes'), f'{st} {len(body):,}B')
    st, body = http(AAB_URL, 'HEAD')
    check('AAB 다운로드 HTTP 200', st == 200, str(st))
    st, body = http(LIVE + 'download.html')
    dl = body.decode('utf-8', 'ignore')
    check('라이브 download.html — easypipe-v1.0.36.apk', 'easypipe-v1.0.36.apk' in dl and 'v1.0.35' not in dl, str(st))

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = b.new_context(viewport={'width': 1000, 'height': 800})
        page = ctx.new_page()
        page.set_default_timeout(15000)
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.goto(LIVE + '?v=125', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.dirFrame','plan');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(900)
        page.evaluate(SETUP)
        s = page.evaluate("() => window.__app.__runBlue()")
        page.wait_for_timeout(600)
        page.screenshot(path=f'{OUT}/v125-live-blue-line.png')
        pm = page.evaluate("(id) => window.__app.__pipeMat(id)", s['pipeId'])
        fins = page.evaluate("(ids) => ids.map((id) => window.__app.__finish(id))", s['ids'])
        print('  배관:', pm)
        print('  부속:', json.dumps([{'t': f['type'], 'body': f['body'], 'p': (f['finish'] or {}).get('painted')} for f in fins], ensure_ascii=False))
        check('라이브 — 배관 직관 0.86 / 0.02 도장 재질',
              pm and abs(pm['r'] - 0.86) < 1e-3 and abs(pm['m'] - 0.02) < 1e-3, str(pm))
        bad = [{'t': f['type'], 'body': f['body']} for f in fins
               if not (f['body'] and all(abs(q['r'] - 0.86) < 1e-3 and abs(q['m'] - 0.02) < 1e-3
                                         and q['hex'] == s['blue'] for q in f['body']))]
        check('라이브 — 엘보·티·밸브·레듀샤·플랜지·캡·니쁠 모두 배관과 같은 도장색', not bad,
              json.dumps(bad[:3], ensure_ascii=False))
        bad2 = [f['type'] for f in fins if not (f['finish'] or {}).get('painted')]
        check('라이브 — 부속 7종 finish.painted = true', not bad2, str(bad2))
        sv = page.evaluate("(id) => window.__app.__finish(id)", s['silverId'])
        check('라이브 — 무도장 은색 밸브는 금속 유지 (metalness ≥ 0.7)',
              bool(sv['body']) and all(q['m'] >= 0.7 for q in sv['body']), json.dumps(sv['body'], ensure_ascii=False))
        page.evaluate("() => { const a = window.__app; a.__look(0.9, 1.15, 1.25, 0.85, 0.95, 0); }")
        page.wait_for_timeout(300)
        page.screenshot(path=f'{OUT}/v125-live-closeup.png')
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
