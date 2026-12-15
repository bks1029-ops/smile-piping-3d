#!/usr/bin/env python3
"""이지배관 v118 검증 — ① 플랜지 맞물림 경계선 ② 연결방식(단조) 고정 버그.

사용자 제보(2026-12-15):
  ① "플렌지 두장인데 하나처럼 보인다" · "밸브에 플렌지써도 플렌지가 딱붙어서 하나처럼 보여"
  ② `#44022`·`#44036` "다른 곳에 단조타입 밸브를 그리고 여기 엘보45도를 그리니까 단조타입으로 그려지네 /
     기본은 용접타입으로 그려져야지"

수정:
  ① `js/builders.js` `flangeMesh()` — 판 앞뒤 모서리 끝에 얇고 어두운 접합 경계 띠 2개
     (`edgeT = min(0.0022, max(0.0012, T*0.14))`, 반지름 `R*1.002`, openEnded 40각, `#1f252b`)
  ② `js/main.js` `aimAt()`·`aimAtNozzle()` — 단조가 아닌 배관·부속·플랜지 노즐로 옮기면
     `cmdConn` 을 기본 `none`(용접타입)으로 복귀

검증:
  ① 전수 — 예시 도면 + 여러 부속·배관·노즐 장면의 **모든 플랜지 판**에 띠가 정확히 2개씩,
     위치(T/2−edgeT/2)·자세·지오메트리(반지름·높이·40각·뚜껑없음)·재질(#1f252b)
  ② 치수 그대로 — 판 외경 = flangeOd(bore) 전수, 두께 = flangeTh(bore) 이하, 판 지오메트리 bbox ±R·±T/2
  ③ 두 장 맞닿음 — 렌더 픽셀에서 접합면 자리만 어두워지는지(ON/OFF 비교, 접합면 원 위 70% 이상)
  ④ 게이트밸브 + 단독 플랜지 — 같은 픽셀 검증
  ⑤ 레듀샤 + 플랜지 2장 + 배관 — 장면·픽셀
  ⑥ 단조 고정 버그 — 명령 `단조 볼밸브` 1개만 단조 / 단조 밸브에서 이어 그리면 단조 /
     일반 배관·플랜지 부속·플랜지 노즐로 옮기면 `none`(용접) + 조이스틱 표시 '선택안함'
  ⑦ 파일·버전 — v118 · 1.0.29 · versionCode 30 · js import ?v=118
  ⑧ 모바일 390×844 — 띠 개수·픽셀
  ⑨ 콘솔 오류 0

로컬:
  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v118.py
"""
import functools
import http.server
import json
import os
import re
import socketserver
import sys
import threading

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

PORT = 8896
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v118'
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
    a.rebuild();
  };
  // ── 플랜지 판·경계 띠 전수 감사
  a.__audit = () => {
    const plates = [], bands = [];
    a.scene.traverse((o) => {
      if (!o.isMesh) return;
      if (o.userData && o.userData.flange) plates.push(o);
      else if (o.userData && o.userData.flangeEdge) bands.push(o);
    });
    const qCyl = new T3.Quaternion().setFromAxisAngle(new T3.Vector3(1, 0, 0), Math.PI / 2);
    const res = {
      plates: plates.length, bands: bands.length, missing: [], posErr: 0, quatBad: 0,
      geoBad: [], matBad: [], edgeMin: 9, edgeMax: 0, byType: {},
    };
    plates.forEach((p) => {
      const ud = p.userData.flange;
      const R = +ud.R.toFixed(4), T = +ud.T.toFixed(4);
      const edgeT = Math.min(0.0022, Math.max(0.0012, T * 0.14));
      res.edgeMin = Math.min(res.edgeMin, edgeT);
      res.edgeMax = Math.max(res.edgeMax, edgeT);
      const dir = new T3.Vector3(0, 0, 1).applyQuaternion(p.quaternion).normalize();
      const qExp = p.quaternion.clone().multiply(qCyl);
      [1, -1].forEach((sg) => {
        const exp = p.position.clone().addScaledVector(dir, sg * (T / 2 - edgeT / 2));
        const band = bands.find((b) => b.parent === p.parent
          && b.position.distanceTo(exp) < 5e-4
          && Math.abs(b.userData.flangeEdge.R - R) < 6e-5);
        if (!band) { res.missing.push({ R, T, sg, bore: ud.bore }); return; }
        res.posErr = Math.max(res.posErr, band.position.distanceTo(exp));
        if (Math.abs(band.quaternion.dot(qExp)) < 0.9999) res.quatBad += 1;
        const g = band.geometry.parameters || {};
        const rExp = R * 1.002;
        if (Math.abs(g.radiusTop - rExp) > 1e-4 || Math.abs(g.radiusBottom - rExp) > 1e-4
          || Math.abs(g.height - edgeT) > 1e-9 || g.radialSegments !== 40
          || g.heightSegments !== 1 || g.openEnded !== true) res.geoBad.push({ R, T, g });
        const m = band.material;
        if (!m || m.color.getHexString() !== '1f252b'
          || Math.abs(m.roughness - 0.85) > 1e-9 || Math.abs(m.metalness - 0.1) > 1e-9) {
          res.matBad.push({ R, c: m && m.color && m.color.getHexString() });
        }
        if (band.visible !== true) res.missing.push({ hidden: true, R, T, sg });
      });
    });
    return res;
  };
  // ── 판 치수(지오메트리·store 표) 전수
  a.__dims = () => {
    const S = a.__store, out = [];
    a.scene.traverse((o) => {
      if (!o.isMesh || !o.userData || !o.userData.flange) return;
      const ud = o.userData.flange;
      const g = o.geometry;
      g.computeBoundingBox();
      const bb = g.boundingBox;
      out.push({
        bore: ud.bore,
        R: +ud.R.toFixed(6), T: +ud.T.toFixed(6),
        expR: ud.bore ? +(S.flangeOd(ud.bore) / 2).toFixed(6) : null,
        expT: ud.bore ? +S.flangeTh(ud.bore).toFixed(6) : null,
        bx: [+bb.min.x.toFixed(6), +bb.max.x.toFixed(6)],
        by: [+bb.min.y.toFixed(6), +bb.max.y.toFixed(6)],
        bz: [+bb.min.z.toFixed(6), +bb.max.z.toFixed(6)],
      });
    });
    return out;
  };
  a.__cam = (p, t) => {
    a.camAnim = null;
    a.camera.position.set(p[0], p[1], p[2]);
    a.controls.target.set(t[0], t[1], t[2]);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
  };
  a.__bands = (on) => { a.scene.traverse((o) => { if (o.userData && o.userData.flangeEdge) o.visible = on; }); };
  // 접합면 원(월드) → 화면 CSS 좌표(캔버스 rect 기준). 픽셀 환산은 Python 이 이미지 크기로 한다
  // (기기 DPR 과 스크린샷 배율이 다를 수 있다 — 모바일 DPR 3 vs 렌더러 2).
  a.__seamCircle = (cx, cy, cz, R, n) => {
    const r = a.renderer.domElement.getBoundingClientRect();
    const out = [];
    for (let i = 0; i < (n || 64); i += 1) {
      const ang = (Math.PI * 2 * i) / (n || 64);
      const v = new T3.Vector3(cx, cy + Math.cos(ang) * R, cz + Math.sin(ang) * R).project(a.camera);
      out.push([(v.x * 0.5 + 0.5) * r.width, (-v.y * 0.5 + 0.5) * r.height]);
    }
    return { pts: out, w: window.innerWidth, h: window.innerHeight, left: r.left, top: r.top, dpr: a.renderer.getPixelRatio() };
  };
  a.__conn = () => a.cmdConn;
  a.__padInfo = () => { const el = document.querySelector('#padInfo'); return el ? el.textContent : ''; };
  a.__lastEquip = () => a.state.equipment[a.state.equipment.length - 1] || null;
  a.__e2 = () => a.state.equipment.map((e) => ({ type: e.type, conn: e.conn, bore: e.bore, w: e.w, x: e.x, y: e.y, z: e.z }));
  // 45° 이어그리기 검사용 — 커서·모드·pending·연결방식을 완전히 초기화한다.
  a.__reset2 = () => {
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.diagMode = 'up';
    a.lastDirV = null; a.cmdCursor = { x: 0, y: 0.5, z: 0 };
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0; a.cmdBore = '100A';
    a.setCmdConn('none', true);
    a.rebuild();
  };
  a.__dump = () => ({
    pipes: a.state.pipes.map((p) => p.points.map((q) => [+q.x.toFixed(4), +q.y.toFixed(4), +q.z.toFixed(4)])),
    eq: a.state.equipment.map((e) => ({ t: e.type, conn: e.conn,
      at: [+(+e.x).toFixed(4), +(+e.y).toFixed(4), +(+e.z).toFixed(4)], out: e.outDir || null })),
    lastDirV: a.lastDirV, pending: a.pending, diag45: a.diag45, conn: a.cmdConn, pad: a.__padInfo(),
  });
  window.dispatchEvent(new Event('resize'));
  return { conn: a.cmdConn, pad: a.__padInfo() };
}
"""


def boot(pw, w=900, h=780, dpr=2):
    b = pw.chromium.launch()
    ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=dpr)
    page = ctx.new_page()
    page.goto(f'http://127.0.0.1:{PORT}/index.html?v=118', wait_until='networkidle')
    page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(700)
    info = page.evaluate(SETUP)
    return b, page, info


def seam_pixels(page, circle, tag, min_lum=300, wait=350):
    """밴드 ON/OFF 두 장을 찍어 '접합면 자리만' 어두워졌는지 픽셀로 잰다."""
    page.wait_for_timeout(wait)
    on_path, off_path = f'{OUT}/{tag}-on.png', f'{OUT}/{tag}-off.png'
    page.screenshot(path=on_path)
    page.evaluate('() => window.__app.__bands(false)')
    page.wait_for_timeout(250)
    page.screenshot(path=off_path)
    page.evaluate('() => window.__app.__bands(true)')
    on = np.asarray(Image.open(on_path).convert('L'), dtype=float)
    off = np.asarray(Image.open(off_path).convert('L'), dtype=float)
    h, w = on.shape
    mask = (off >= 110) & (on <= off * 0.75)
    cnt = int(mask.sum())
    if cnt == 0:
        return {'count': 0, 'near': 0.0, 'onMean': 0, 'offMean': 0, 'bbox': (0, 0, 0, 0)}
    ys, xs = np.nonzero(mask)
    # CSS 좌표 → 이미지 픽셀 (스크린샷 배율 = 이미지 폭 / 뷰포트 폭)
    img_h, img_w = on.shape
    sx = img_w / float(circle['w'])
    sy = img_h / float(circle['h'])
    pts = np.array([[ (p[0] + circle.get('left', 0)) * sx, (p[1] + circle.get('top', 0)) * sy ]
                    for p in circle['pts']], dtype=float)
    ext = max(pts[:, 0].max() - pts[:, 0].min(), pts[:, 1].max() - pts[:, 1].min())
    tol = max(30.0, 0.12 * ext)
    # 각 diff 픽셀에서 가장 가까운 접합면 원 위 점까지 거리(장치 px)
    d = np.sqrt(((xs[:, None] - pts[None, :, 0]) ** 2 + (ys[:, None] - pts[None, :, 1]) ** 2)).min(axis=1)
    return {
        'count': cnt,
        'near': float((d <= tol).mean()),
        'tol': round(tol, 1),
        'onMean': float(on[mask].mean()),
        'offMean': float(off[mask].mean()),
        'bbox': (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())),
        'dmed': float(np.median(d)),
        'centroid': (float(xs.mean()), float(ys.mean())),
        'circleC': (float(pts[:, 0].mean()), float(pts[:, 1].mean())),
    }


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errs = []

    with sync_playwright() as pw:
        b, page, info = boot(pw)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)

        # ── ① 예시 도면 전수 — 모든 판에 띠 2개
        print('\n# ① 공통 함수 — 예시 도면 전수(모든 플랜지 판에 앞뒤 경계 띠 2개)')
        page.evaluate('() => { window.__app.__clear(); window.__app.loadExample(); }')
        page.wait_for_timeout(500)
        ex = page.evaluate('() => window.__app.__audit()')
        print(f"  판 {ex['plates']}개 · 띠 {ex['bands']}개 · 판 두께별 띠폭 {ex['edgeMin']*1000:.2f}~{ex['edgeMax']*1000:.2f}mm")
        check('예시 도면 — 플랜지 판이 있다', ex['plates'] >= 2, str(ex['plates']))
        check('예시 도면 — 띠 = 판 × 2', ex['bands'] == ex['plates'] * 2, f"{ex['bands']} / {ex['plates']}")
        check('예시 도면 — 빠진 띠 0', len(ex['missing']) == 0, json.dumps(ex['missing'][:3], ensure_ascii=False))
        check('예시 도면 — 띠 자리 오차 0.2mm 이내', ex['posErr'] < 2e-4, f"{ex['posErr']*1000:.4f}mm")
        check('예시 도면 — 띠 자세(판 축에 수직) 일치', ex['quatBad'] == 0, str(ex['quatBad']))
        check('예시 도면 — 지오메트리(반지름 R×1.002·높이 edgeT·40각·뚜껑없음)',
              len(ex['geoBad']) == 0, json.dumps(ex['geoBad'][:2], ensure_ascii=False, default=str))
        check('예시 도면 — 재질 #1f252b · 거칠기 0.85 · 금속 0.1',
              len(ex['matBad']) == 0, json.dumps(ex['matBad'][:3], ensure_ascii=False))

        # ── ② 여러 부속·배관·노즐을 한 장면에 — 전수 + 치수 그대로
        print('\n# ② 부속·배관·노즐 전수 — 띠 2개씩 · 판 외경 flangeOd 그대로')
        page.evaluate("""() => { const a = window.__app; const S = a.__store;
          a.__clear();
          const add = (t, o) => a.state.equipment.push(S.makeEquipment(t, o));
          add('valve', { name: '게이트', bore: '50A', x: -2.4, y: 1.0, z: 0 });
          add('valve', { name: '게이트세로', bore: '80A', x: -1.6, y: 1.0, z: 0, axis: 'y' });
          add('bfly', { name: '버터플라이', bore: '100A', x: -0.8, y: 1.0, z: 0 });
          add('yvalve', { name: '와이밸브', bore: '80A', x: 0.0, y: 1.0, z: 0 });
          add('ball', { name: '볼', bore: '25A', x: 0.8, y: 1.0, z: 0 });
          add('check', { name: '체크', bore: '150A', x: 1.6, y: 1.0, z: 0 });
          add('bellows', { name: '벨로우즈', bore: '65A', x: 2.4, y: 1.0, z: 0 });
          add('flow', { name: '유량계', bore: '50A', x: 3.2, y: 1.0, z: 0 });
          add('flange', { name: '플랜지', bore: '200A', x: 4.0, y: 1.0, z: 0 });
          add('flange', { name: '플랜지세로', bore: '300A', x: 4.8, y: 1.0, z: 0, axis: 'y' });
          add('pump', { name: '펌프', x: -2.4, y: 0, z: -2.0 });
          add('vpump', { name: '입형펌프', x: -1.2, y: 0, z: -2.0 });
          add('mpump', { name: '다단펌프', x: 0.0, y: 0, z: -2.0 });
          add('header', { name: '헤더', x: 1.4, y: 0, z: -2.6 });
          add('tank', { name: '탱크', x: 3.4, y: 0, z: -2.4 });
          add('hx', { name: '열교환기', x: 5.0, y: 0, z: -2.6 });
          a.state.pipes.push(S.makePipe({ name: 'P-flange', bore: '100A', conn: 'flange',
            points: [{ x: -2.4, y: 2.2, z: 0 }, { x: 1.2, y: 2.2, z: 0 }] }));
          a.state.pipes.push(S.makePipe({ name: 'P-plain', bore: '50A',
            points: [{ x: -2.4, y: 2.6, z: 0 }, { x: 1.2, y: 2.6, z: 0 }] }));
          a.rebuild(); }""")
        page.wait_for_timeout(400)
        au = page.evaluate('() => window.__app.__audit()')
        dm = page.evaluate('() => window.__app.__dims()')
        print(f"  판 {au['plates']}개 · 띠 {au['bands']}개 · 띠폭 {au['edgeMin']*1000:.2f}~{au['edgeMax']*1000:.2f}mm")
        check('전수 — 플랜지 판 12개 이상', au['plates'] >= 12, str(au['plates']))
        check('전수 — 띠 = 판 × 2', au['bands'] == au['plates'] * 2, f"{au['bands']} / {au['plates']}")
        check('전수 — 빠진 띠 0', len(au['missing']) == 0, json.dumps(au['missing'][:3], ensure_ascii=False))
        check('전수 — 띠 자리 오차 0.2mm 이내', au['posErr'] < 2e-4, f"{au['posErr']*1000:.4f}mm")
        check('전수 — 지오메트리·재질 모두 규격대로',
              len(au['geoBad']) == 0 and len(au['matBad']) == 0,
              json.dumps((au['geoBad'][:2], au['matBad'][:2]), ensure_ascii=False, default=str))
        check('전수 — 띠폭은 1.2~2.2mm (판 두께 14~22mm 범위)',
              au['edgeMin'] >= 0.0012 - 1e-9 and au['edgeMax'] <= 0.0022 + 1e-9,
              f"{au['edgeMin']*1000:.2f} / {au['edgeMax']*1000:.2f}mm")
        badR = [d for d in dm if d['expR'] is not None and abs(d['R'] - d['expR']) > 1e-6]
        badT = [d for d in dm if d['expT'] is not None and d['T'] > d['expT'] + 1e-9]
        badBB = [d for d in dm if abs(d['bx'][0] + d['R']) > 1e-6 or abs(d['bx'][1] - d['R']) > 1e-6
                 or abs(d['by'][0] + d['R']) > 1e-6 or abs(d['by'][1] - d['R']) > 1e-6
                 or abs(d['bz'][0] + d['T'] / 2) > 1e-6 or abs(d['bz'][1] - d['T'] / 2) > 1e-6]
        check('치수 — 판 외경 R = flangeOd(bore)/2 (전수)', len(badR) == 0,
              json.dumps(badR[:3], ensure_ascii=False))
        check('치수 — 판 두께 ≤ flangeTh(bore) (전수)', len(badT) == 0,
              json.dumps(badT[:3], ensure_ascii=False))
        check('치수 — 판 지오메트리 bbox ±R · ±T/2 그대로', len(badBB) == 0,
              json.dumps(badBB[:3], ensure_ascii=False))
        bores = sorted({d['bore'] for d in dm if d['bore']})
        print('  관경:', ' '.join(bores))

        # ── ③ 두 장 맞닿음 픽셀
        print('\n# ③ 단독 플랜지 2장 맞닿음 — 접합면 자리만 어두워지는가(픽셀)')
        page.evaluate("""() => { const a = window.__app; const S = a.__store;
          a.__clear();
          const T = S.flangeTh('50A');
          a.state.equipment.push(S.makeEquipment('flange', { name: 'A', bore: '50A', x: -T / 2, y: 1.0, z: 0 }));
          a.state.equipment.push(S.makeEquipment('flange', { name: 'B', bore: '50A', x: T / 2, y: 1.0, z: 0 }));
          a.state.pipes.push(S.makePipe({ name: 'P1', bore: '50A', points: [{ x: -1.4, y: 1.0, z: 0 }, { x: -T, y: 1.0, z: 0 }] }));
          a.state.pipes.push(S.makePipe({ name: 'P2', bore: '50A', points: [{ x: T, y: 1.0, z: 0 }, { x: 1.4, y: 1.0, z: 0 }] }));
          a.rebuild();
          a.__cam([-0.16, 1.22, 0.62], [0, 1.0, 0]); }""")
        circle = page.evaluate("""() => { const S = window.__app.__store;
          return window.__app.__seamCircle(0, 1.0, 0, S.flangeOd('50A') / 2 * 1.002, 96); }""")
        r1 = seam_pixels(page, circle, 'v118-seam-two-flanges')
        print('  ', json.dumps(r1, ensure_ascii=False))
        check('두 장 — 띠를 켜면 접합면 자리가 어두워진다', r1['count'] >= 300, f"{r1['count']}px")
        check('두 장 — 어두운 픽셀의 85% 이상이 접합면 원 근처',
              r1['near'] >= 0.85, f"{r1['near']*100:.1f}% (허용 {r1.get('tol')}px · 중앙거리 {r1['dmed']:.1f}px)")
        check('두 장 — 판 테두리는 밝고 접합선만 어둡다(대비 1.8배 이상)',
              r1['offMean'] >= 1.8 * r1['onMean'], f"OFF {r1['offMean']:.0f} vs ON {r1['onMean']:.0f}")
        check('두 장 — 경계선이 위아래로 길게 이어진 선(높이 40px 이상)',
              (r1['bbox'][3] - r1['bbox'][1]) >= 40, str(r1['bbox']))

        # ── ④ 게이트밸브 + 단독 플랜지
        print('\n# ④ 게이트밸브 자기 플랜지 + 단독 플랜지 맞닿음 — 같은 픽셀 검증')
        joint = page.evaluate("""() => { const a = window.__app; const S = a.__store;
          a.__clear();
          const v = S.makeEquipment('valve', { name: '게이트밸브', bore: '50A', x: 0, y: 1.0, z: 0 });
          a.state.equipment.push(v);
          const T = S.flangeTh('50A');
          const half = Math.abs(v.w) / 2;
          a.state.equipment.push(S.makeEquipment('flange', { name: '플랜지', bore: '50A', x: half + T / 2, y: 1.0, z: 0 }));
          a.state.pipes.push(S.makePipe({ name: 'P1', bore: '50A', points: [{ x: -1.2, y: 1.0, z: 0 }, { x: -half, y: 1.0, z: 0 }] }));
          a.state.pipes.push(S.makePipe({ name: 'P2', bore: '50A', points: [{ x: half + T, y: 1.0, z: 0 }, { x: 1.2, y: 1.0, z: 0 }] }));
          a.rebuild();
          const jx = half + T / 2;
          a.__cam([jx - 0.14, 1.24, 0.66], [jx, 1.0, 0]);
          return { x: jx, half }; }""")
        # 밸브는 판이 양 끝에 두 장이다 — 두 접합면(밸브 왼쪽 면·오른쪽 맞댐 면) 모두 확인한다.
        cA = page.evaluate("""(half) => { const S = window.__app.__store;
          return window.__app.__seamCircle(half, 1.0, 0, S.flangeOd('50A') / 2 * 1.002, 96); }""",
                              joint['half'])
        cB = page.evaluate("""(half) => { const S = window.__app.__store;
          return window.__app.__seamCircle(-half, 1.0, 0, S.flangeOd('50A') / 2 * 1.002, 96); }""",
                              joint['half'])
        circle2 = {'pts': cA['pts'] + cB['pts'], 'w': cA['w'], 'h': cA['h'], 'dpr': cA['dpr']}
        r2 = seam_pixels(page, circle2, 'v118-seam-valve-flange')
        print('  ', json.dumps(r2, ensure_ascii=False))
        check('밸브+플랜지 — 접합면 자리가 어두워진다', r2['count'] >= 300, f"{r2['count']}px")
        check('밸브+플랜지 — 85% 이상이 접합면 원 근처', r2['near'] >= 0.85,
              f"{r2['near']*100:.1f}% (허용 {r2.get('tol')}px)")
        check('밸브+플랜지 — 판 테두리 밝고 접합선 어둡다(대비 1.8배 이상)',
              r2['offMean'] >= 1.8 * r2['onMean'], f"OFF {r2['offMean']:.0f} vs ON {r2['onMean']:.0f}")

        # ── ⑤ 레듀샤 + 플랜지 2장 + 배관
        print('\n# ⑤ 레듀샤 + 플랜지 2장 + 배관')
        red = page.evaluate("""() => { const a = window.__app; const S = a.__store;
          a.__clear();
          const r = S.makeEquipment('reducer', { name: '레듀샤', bore: '80A', bore2: '50A', x: 0, y: 1.0, z: 0 });
          a.state.equipment.push(r);
          const T = S.flangeTh('80A');
          const half = Math.abs(r.w) / 2;
          const jx = -(half + T / 2);
          a.state.equipment.push(S.makeEquipment('flange', { name: 'A', bore: '80A', x: jx + T / 2, y: 1.0, z: 0 }));
          a.state.equipment.push(S.makeEquipment('flange', { name: 'B', bore: '80A', x: jx - T / 2, y: 1.0, z: 0 }));
          a.state.pipes.push(S.makePipe({ name: 'P1', bore: '80A', points: [{ x: jx - T, y: 1.0, z: 0 }, { x: -1.7, y: 1.0, z: 0 }] }));
          a.state.pipes.push(S.makePipe({ name: 'P2', bore: '50A', points: [{ x: half, y: 1.0, z: 0 }, { x: 1.2, y: 1.0, z: 0 }] }));
          a.rebuild();
          a.__cam([jx + 0.02, 1.24, 0.66], [jx, 1.0, 0]);
          return { x: jx }; }""")
        au5 = page.evaluate('() => window.__app.__audit()')
        check('레듀샤 장면 — 판 2개 · 띠 4개', au5['plates'] == 2 and au5['bands'] == 4,
              f"{au5['plates']} / {au5['bands']}")
        circle3 = page.evaluate("""(jx) => { const S = window.__app.__store;
          return window.__app.__seamCircle(jx, 1.0, 0, S.flangeOd('80A') / 2 * 1.002, 96); }""", red['x'])
        r3 = seam_pixels(page, circle3, 'v118-seam-reducer')
        print('  ', json.dumps(r3, ensure_ascii=False))
        check('레듀샤 장면 — 접합면 자리가 어두워진다', r3['count'] >= 300 and r3['near'] >= 0.85,
              f"{r3['count']}px · {r3['near']*100:.1f}%")

        # ── ⑥ 45° 엘보에서 이어 그리기 — 엘보를 한 번 더 꺾지 않고 출구 방향으로 직진
        print('\n# ⑥ 45° 엘보 다음 배관 — 출구 방향(√½,√½,0) 그대로 50mm')

        def seg_info(dump):
            pts = dump['pipes'][-1]
            a0, b0 = pts[0], pts[-1]
            dv = [b0[i] - a0[i] for i in range(3)]
            ln = sum(x * x for x in dv) ** 0.5
            return [x / ln for x in dv], ln, a0, b0

        def types_of(dump):
            return [e['t'] for e in dump['eq']]

        C45 = 0.7071
        cases = [
            ('A 45° 엘보 → 길이만 50', """() => { const a = window.__app; a.__reset2();
              a.runCommandLine('100a 오른쪽 800');
              a.runCommandLine('45엘보');
              a.runCommandLine('50');
              return a.__dump(); }"""),
            ('B 45° 엘보 → 45° ON + ↑ → 50', """() => { const a = window.__app; a.__reset2();
              a.runCommandLine('100a 오른쪽 800');
              a.runCommandLine('45엘보');
              a.setDiagMode('up'); a.tapDir('y', 1);
              a.runCommandLine('50');
              return a.__dump(); }"""),
            ('C 게이트밸브 → 45° 엘보 → 45° ON + ↑ → 50', """() => { const a = window.__app; a.__reset2();
              a.runCommandLine('100a 오른쪽 800');
              a.runCommandLine('게이트밸브');
              a.runCommandLine('45엘보');
              a.setDiagMode('up'); a.tapDir('y', 1);
              a.runCommandLine('50');
              return a.__dump(); }"""),
            ('D 45° 엘보를 선택(aimAt) → 50', """() => { const a = window.__app; a.__reset2();
              a.runCommandLine('100a 오른쪽 800');
              a.runCommandLine('45엘보');
              a.aimAt(a.state.equipment[0]);
              a.runCommandLine('50');
              return a.__dump(); }"""),
        ]
        for tag, js in cases:
            d = page.evaluate(js)
            u, ln, p0, p1 = seg_info(d)
            el = [e for e in d['eq'] if e['t'] in ('elbow', 'elbow45')]
            n90 = sum(1 for e in el if e['t'] == 'elbow')
            n45 = sum(1 for e in el if e['t'] == 'elbow45')
            print(f"  {tag}: 마지막 배관 {ln*1000:.1f}mm 방향 ({u[0]:.3f}, {u[1]:.3f}, {u[2]:.3f}) · "
                  f"엘보45 {n45} · 엘보90 {n90} · 부속 {types_of(d)}")
            check(f'{tag} — 50mm 그대로', 0.045 <= ln <= 0.055, f'{ln*1000:.1f}mm')
            check(f'{tag} — 45° 엘보 출구 방향(√½,√½,0) 그대로',
                  abs(u[0] - C45) < 2e-3 and abs(u[1] - C45) < 2e-3 and abs(u[2]) < 2e-3,
                  f'({u[0]:.4f}, {u[1]:.4f}, {u[2]:.4f})')
            check(f'{tag} — 엘보가 하나 더 생기지 않는다', n45 == 1 and n90 == 0,
                  f'엘보45 {n45} · 엘보90 {n90}')

        # 45° OFF + ↑ — 진짜 90° 꺾임은 엘보가 한 개 더 앉는 게 맞다(수정이 정상 꺾임을 막지 않았는지)
        dE = page.evaluate("""() => { const a = window.__app; a.__reset2();
          a.runCommandLine('100a 오른쪽 800');
          a.runCommandLine('45엘보');
          a.setDiag45(false); a.tapDir('y', 1);
          a.runCommandLine('50');
          return a.__dump(); }""")
        uE, lnE, _, _ = seg_info(dE)
        n45E = sum(1 for e in dE['eq'] if e['t'] == 'elbow45')
        print(f"  45° OFF + ↑: 방향 ({uE[0]:.3f}, {uE[1]:.3f}, {uE[2]:.3f}) · 엘보45 {n45E}")
        check('45° OFF + ↑ — 위로 90° 꺾임은 그대로(엘보45가 하나 더 앉는다)',
              abs(uE[1] - 1.0) < 1e-3 and n45E == 2, f'({uE[0]:.3f}, {uE[1]:.3f}, {uE[2]:.3f}) · {n45E}개')

        page.evaluate('() => window.__app.__clear()')
        # ── ⑦ 연결방식 — 단조가 다음 일반 부속으로 번지지 않는가
        print('\n# ⑦ 연결방식 — 단조가 다음 일반 부속으로 번지지 않는가')
        s1 = page.evaluate("""() => { const a = window.__app;
          a.runCommandLine('100a 오른쪽 800');
          const before = a.cmdConn;
          a.runCommandLine('단조 볼밸브');
          return { before, after: a.cmdConn, valve: a.__lastEquip().conn,
                   pad: a.__padInfo(), eq: a.__e2().length }; }""")
        print('  ', json.dumps(s1, ensure_ascii=False))
        check("'단조 볼밸브' 1개만 단조 — 그 부속 conn = forged", s1['valve'] == 'forged', str(s1['valve']))
        check("'단조 볼밸브' 뒤에도 조이스틱 연결방식은 그대로(용접)", s1['after'] == 'none', str(s1['after']))

        s2 = page.evaluate("""() => { const a = window.__app;
          const valve = a.state.equipment.find((e) => e.type === 'ball');
          a.aimAt(valve);                     // 단조 밸브를 '이어 그리기' 자리로 (화면에서 톡 찍은 것과 같다)
          const onValve = a.cmdConn;
          const pipe = a.state.pipes[0];
          a.aimAt(pipe);                      // 다른 곳 — 일반 배관으로 이동
          const onPipe = a.cmdConn;
          return { onValve, onPipe, pad: a.__padInfo() }; }""")
        print('  ', json.dumps(s2, ensure_ascii=False))
        check('단조 밸브에서 이어 그리면 단조 유지', s2['onValve'] == 'forged', str(s2['onValve']))
        check('일반 배관으로 옮기면 기본(용접)으로 복귀', s2['onPipe'] == 'none', str(s2['onPipe']))
        check("조이스틱 표시도 '선택안함'으로 복귀", '선택안함' in s2['pad'], s2['pad'])

        s3 = page.evaluate("""() => { const a = window.__app;
          a.runCommandLine('45엘보 위로 400');
          const e = a.__lastEquip();
          const eqs = a.__e2();
          return { type: e.type, conn: e.conn, pad: a.__padInfo(), n: eqs.length }; }""")
        print('  ', json.dumps(s3, ensure_ascii=False))
        check('일반 자리에서 그린 45 엘보는 용접타입(conn none)',
              s3['type'] in ('elbow', 'elbow45') and s3['conn'] == 'none',
              f"{s3['type']} / {s3['conn']}")

        s4 = page.evaluate("""() => { const a = window.__app; const S = a.__store;
          a.__clear();
          const v = S.makeEquipment('valve', { name: '단조게이트', bore: '50A', x: 0, y: 1.0, z: 0, conn: 'forged' });
          a.state.equipment.push(v);
          const p = S.makeEquipment('flange', { name: '플랜지', bore: '50A', x: 0.6, y: 1.0, z: 0 });
          a.state.equipment.push(p);
          const pump = S.makeEquipment('pump', { name: '펌프', x: -1.6, y: 0, z: 0 });
          a.state.equipment.push(pump);
          a.rebuild();
          a.aimAt(v);
          const onForged = a.cmdConn;
          a.aimAt(p);
          const onFlange = a.cmdConn;
          a.aimAt(v);
          const again = a.cmdConn;
          a.aimAt(pump);                       // 펌프 노즐 = 플랜지 노즐
          const onNozzle = a.cmdConn;
          return { onForged, onFlange, again, onNozzle, pad: a.__padInfo() }; }""")
        print('  ', json.dumps(s4, ensure_ascii=False))
        check('단조 밸브 → 단조', s4['onForged'] == 'forged', str(s4['onForged']))
        check('플랜지 부속으로 옮기면 용접으로 복귀', s4['onFlange'] == 'none', str(s4['onFlange']))
        check('다시 단조 밸브로 가면 단조', s4['again'] == 'forged', str(s4['again']))
        check('플랜지(소켓 아님) 노즐로 옮기면 용접으로 복귀', s4['onNozzle'] == 'none', str(s4['onNozzle']))

        s5 = page.evaluate("""() => { const a = window.__app; const S = a.__store;
          a.__clear();
          a.runCommandLine('100a 오른쪽 800');
          a.runCommandLine('단조 볼밸브');
          a.runCommandLine('단조 엘보 위로 400');      // 명시적 단조 모드 — 그대로 단조여야 한다
          const e1 = a.__lastEquip().conn;
          const p2 = S.makePipe({ name: 'plain', bore: '100A', points: [{ x: -2, y: 2, z: 0 }, { x: -1, y: 2, z: 0 }] });
          a.state.pipes.push(p2); a.rebuild();
          a.aimAt(p2);
          const back = a.cmdConn;
          return { e1, back }; }""")
        print('  ', json.dumps(s5, ensure_ascii=False))
        check('명시적 "단조 엘보"는 단조로 그려진다', s5['e1'] == 'forged', str(s5['e1']))
        check('그 뒤 일반 배관으로 옮기면 용접으로 복귀', s5['back'] == 'none', str(s5['back']))

        # ── ⑧ 파일·버전
        #  v119 부터 — 이 절은 **version.json 을 정본**으로 본다(verify-download.py 와 같은 원칙).
        #  버전이 올라가도 이 과거 회귀가 그대로 돌게 하려는 것이고, 보는 것은
        #  "version.json·index.html·js 캐시버스터·download.html 이 서로 같은 버전을 가리키는가"다.
        print('\n# ⑧ 파일·버전 — version.json 정본과 index/js/download.html 일치')
        vj = json.loads(page.request.get(f'http://127.0.0.1:{PORT}/version.json').text())
        web = str(vj.get('webVersion'))
        num = web.lstrip('v')
        ver = str(vj.get('versionName'))
        print(f"  version.json — {web} · {ver} · versionCode {vj.get('versionCode')}")
        check('version.json — webVersion 표기(v숫자)', re.fullmatch(r'v\d+', web) is not None, web)
        check('version.json — versionCode 가 정수 30 이상',
              isinstance(vj.get('versionCode'), int) and vj['versionCode'] >= 30, str(vj.get('versionCode')))
        check('version.json — APK/AAB 경로가 versionName 과 일치',
              vj.get('apk') == f'downloads/easypipe-v{ver}.apk' and vj.get('aab') == f'downloads/easypipe-v{ver}.aab',
              f"{vj.get('apk')} · {vj.get('aab')}")
        idx = page.request.get(f'http://127.0.0.1:{PORT}/index.html').text()
        check(f'index.html — main.js?v={num}', f'js/main.js?v={num}' in idx, 'main.js')
        check(f'index.html — style.css?v={num}', f'css/style.css?v={num}' in idx, 'style.css')
        bad = []
        for f in ('main', 'builders', 'store', 'cmd', 'dxf', 'fusion', 'twod'):
            src = page.request.get(f'http://127.0.0.1:{PORT}/js/{f}.js').text()
            for v in set(re.findall(r'\?v=(\d+)', src)):
                if v != num:
                    bad.append(f'{f}.js → v{v}')
        check(f'js — 모든 모듈 import 캐시버스터 ?v={num}', not bad, json.dumps(bad[:5], ensure_ascii=False))
        dl = page.request.get(f'http://127.0.0.1:{PORT}/download.html').text()
        check(f'download.html — APK 직링크 easypipe-v{ver}.apk', f'easypipe-v{ver}.apk' in dl, 'APK 링크')
        check(f'download.html — 최신 v{ver} 표기', f'최신 v{ver}' in dl, '메타 줄')

        # ── ⑨ 모바일
        print('\n# ⑨ 모바일 390×844 — 같은 띠·같은 접합선')
        mctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=3, is_mobile=True, has_touch=True)
        mp = mctx.new_page()
        # 데스크탑 페이지를 닫고 모바일만 남긴다 — 백그라운드 탭은 rAF가 멈춰 캔버스가 안 그려진다.
        try:
            page.close()
            ctx.close()
        except Exception:
            pass
        mp.bring_to_front()
        mp.on('pageerror', lambda e: errs.append('mobile pageerror: ' + str(e)))
        mp.on('console', lambda m: errs.append('mobile console: ' + m.text) if m.type == 'error' else None)
        mp.goto(f'http://127.0.0.1:{PORT}/index.html?v=118', wait_until='networkidle')
        mp.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        mp.reload(wait_until='networkidle')
        mp.wait_for_timeout(1200)
        mp.evaluate(SETUP)
        mp.evaluate("""() => { const a = window.__app; const S = a.__store;
          a.__clear();
          const T = S.flangeTh('50A');
          a.state.equipment.push(S.makeEquipment('flange', { name: 'A', bore: '50A', x: -T / 2, y: 1.0, z: 0 }));
          a.state.equipment.push(S.makeEquipment('flange', { name: 'B', bore: '50A', x: T / 2, y: 1.0, z: 0 }));
          a.rebuild();
          a.__cam([-0.1, 1.2, 0.5], [0, 1.0, 0]); }""")
        mau = mp.evaluate('() => window.__app.__audit()')
        check('모바일 — 판 2 · 띠 4', mau['plates'] == 2 and mau['bands'] == 4, f"{mau['plates']} / {mau['bands']}")
        mcircle = mp.evaluate("""() => { const S = window.__app.__store;
          return window.__app.__seamCircle(0, 1.0, 0, S.flangeOd('50A') / 2 * 1.002, 96); }""")
        mr = seam_pixels(mp, mcircle, 'v118-seam-mobile', wait=900)
        print('  ', json.dumps(mr, ensure_ascii=False))
        check('모바일 — 접합면 자리가 어두워진다', mr['count'] >= 300 and mr['near'] >= 0.85,
              f"{mr['count']}px · {mr['near']*100:.1f}%")
        mp.screenshot(path=f'{OUT}/v118-mobile.png')

        # ── ⑩ 콘솔
        print('\n# ⑩ 콘솔 오류')
        real = [e for e in errs if 'favicon' not in e and 'Failed to load resource' not in e]
        check('콘솔 오류 0', len(real) == 0, '; '.join(real[:3]) if real else '없음')
        b.close()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n=== {ok}/{len(results)} PASS ===')
    for n, o, d in results:
        if not o:
            print('  FAIL ' + n + (f' — {d}' if d else ''))
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
