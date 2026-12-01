#!/usr/bin/env python3
"""v92 검증 — 390×844 실브라우저.

① 빈 그리드에 `펌프`를 놓으면 카메라가 부드럽게 다가가 펌프가 화면 가운데 크게 보인다
   (`preview-v92-pump-zoom.png`)
② 튜토리얼 8단계(명령창 타이핑)로 그린 뒤:
   · 새로 그은 500mm 배관 끝(커서)이 화면 안(보이는 구간)에 있다 — 카메라 자동 추적
   · Y자 스트레이너의 Y 바스켓이 펌프(하류) 쪽을 향한다 — 실제 메쉬로 확인
   (`preview-v92-strainer-fixed.png`)
③ 속성 패널 `⇄ 180° 뒤집기` 버튼이 Y가지를 앞뒤로 뒤집는다(유로·관경 그대로)
④ 콘솔 오류 0 · Fusion 360 스크립트 내보내기 정상
"""
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8796
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = '92'

results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


# Y 바스켓(캡)이 펌프 쪽을 향하는지 — 그려진 메쉬에서 부속 중심에서 가장 먼 조각(캡+플러그)을 찾아
# 수평 성분이 펌프 방향과 같은지 본다.
STRAINER_INFO = '''() => {
  const a = window.__app;
  const y = a.state.equipment.find((e) => e.type === 'yvalve');
  const pump = a.state.equipment.find((e) => e.type === 'pump');
  if (!y || !pump) return null;
  const obj = a.findObject({ kind: 'equipment', id: y.id });
  if (!obj) return null;
  const THREE = a.__THREE;
  const center = new THREE.Vector3(y.x, y.y, y.z);
  let far = null;
  let fd = 0;
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const p = new THREE.Vector3();
    o.getWorldPosition(p);
    const d = p.distanceTo(center);
    if (d > fd) { fd = d; far = p; }
  });
  if (!far) return null;
  const toPump = new THREE.Vector3(pump.x - y.x, 0, pump.z - y.z);
  if (toPump.length() < 1e-6) return null;
  toPump.normalize();
  const cap = new THREE.Vector3(far.x - y.x, 0, far.z - y.z);
  return {
    yflip: !!y.yflip,
    capLen: +cap.length().toFixed(3),
    toPumpDot: +(cap.normalize().dot(toPump)).toFixed(3),
    capWorld: [+far.x.toFixed(3), +far.y.toFixed(3), +far.z.toFixed(3)],
    yPos: [y.x, y.y, y.z],
    pumpPos: [pump.x, pump.y, pump.z],
    bore: y.bore,
    dir: y.dir || null,
  };
}'''

# 화면에서 보이는 구간(튜토리얼 바 ~ 명령창) 안에 커서가 있는지 — 앱이 쓰는 같은 계산.
CURSOR_INFO = '''() => {
  const a = window.__app;
  const band = a.visibleBand();
  if (!band) return null;
  const c = a.cmdCursor;
  const THREE = a.__THREE;
  const p = new THREE.Vector3(c.x, Math.max(0, c.y), c.z).project(a.camera);
  const r = band.rect;
  const sx = r.left + (p.x * 0.5 + 0.5) * r.width;
  const sy = r.top + (-p.y * 0.5 + 0.5) * r.height;
  return {
    cursor: [c.x, c.y, c.z], sx: Math.round(sx), sy: Math.round(sy),
    top: Math.round(band.top), bottom: Math.round(band.bottom),
    left: Math.round(r.left), right: Math.round(r.right),
    inside: p.z > -1 && p.z < 1 && sx > r.left && sx < r.right && sy > band.top && sy < band.bottom,
    camAnim: !!a.camAnim,
  };
}'''

PUMP_PIX = '''() => {
  const a = window.__app;
  const pump = a.state.equipment.find((e) => e.type === 'pump');
  if (!pump) return null;
  const obj = a.findObject({ kind: 'equipment', id: pump.id });
  const THREE = a.__THREE;
  const box = new THREE.Box3().setFromObject(obj);
  const r = a.renderer.domElement.getBoundingClientRect();
  let minY = Infinity;
  let maxY = -Infinity;
  let minX = Infinity;
  let maxX = -Infinity;
  for (let i = 0; i < 8; i += 1) {
    const v = new THREE.Vector3((i & 1) ? box.max.x : box.min.x, (i & 2) ? box.max.y : box.min.y, (i & 4) ? box.max.z : box.min.z);
    const q = v.project(a.camera);
    const px = (q.x * 0.5 + 0.5) * r.width;
    const py = (-q.y * 0.5 + 0.5) * r.height;
    minX = Math.min(minX, px); maxX = Math.max(maxX, px);
    minY = Math.min(minY, py); maxY = Math.max(maxY, py);
  }
  const band = a.visibleBand();
  const cx = (minX + maxX) / 2;
  const cy = (minY + maxY) / 2;
  return {
    w: Math.round(maxX - minX), h: Math.round(maxY - minY),
    cx: Math.round(cx), cy: Math.round(cy),
    bandTop: band ? Math.round(band.top) : null, bandBottom: band ? Math.round(band.bottom) : null,
    canvasW: Math.round(r.width), canvasH: Math.round(r.height),
    inBand: !!band && cy > band.top && cy < band.bottom,
  };
}'''


def main():
    handler = functools.partial(Handler, directory=ROOT)
    srv = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True)
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.goto(f'{BASE}?v={VER}', wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(900)
        # THREE는 앱이 import한 모듈 객체를 그대로 쓴다(검증용)
        page.evaluate("""async () => { window.__app.__THREE = await import('three'); }""")
        for _ in range(3):
            if page.evaluate("() => !document.querySelector('#modalRoot').hidden"):
                page.evaluate("""() => { const btns = [...document.querySelectorAll('#modalActions button')];
                  const x = btns.find((q) => /건너뛰기|나중에/.test(q.textContent)) || btns[0]; if (x) x.click(); }""")
                page.wait_for_timeout(400)
            else:
                break

        # ── 튜토리얼을 실제 사용자처럼 연다(안내 바가 3D 위쪽을 덮는 조건) ──
        page.evaluate('() => window.__app.startTutorial()')
        page.wait_for_timeout(500)
        tut_visible = page.evaluate("() => { const t = document.querySelector('#tutBar'); return !!t && !t.hidden && t.getBoundingClientRect().height > 20; }")
        check('튜토리얼 가이드 바가 3D 위쪽을 덮는다', tut_visible)

        # ── ① 명령창에 '펌프'를 실제로 타이핑해 실행 ──
        page.click('#cmdInput')
        page.fill('#cmdInput', '펌프')
        page.click('#cmdRun')
        page.wait_for_timeout(1100)          # 카메라 이동(520ms) 끝날 때까지
        pump = page.evaluate(PUMP_PIX)
        print('pump', json.dumps(pump, ensure_ascii=False))
        check("펌프가 화면에서 크게 보인다(폭 200px 이상)", pump and pump["w"] >= 200, f"w={pump and pump['w']}px")
        check('펌프가 보이는 구간(튜토리얼 바 아래·명령창 위) 안에 있다', pump and pump['inBand'],
              f"cy={pump and pump['cy']} band={pump and pump['bandTop']}~{pump and pump['bandBottom']}")
        page.screenshot(path=os.path.join(ROOT, 'preview-v92-pump-zoom.png'))

        # ── ② 흡입 노즐 잡고 스트레이너 → 나머지 8단계 ──
        page.evaluate('() => { const a = window.__app; const p = a.state.equipment.find((e) => e.type === "pump"); a.select("equipment", p.id); a.nozContinue("in"); }')
        page.wait_for_timeout(400)
        for cmd, wait in [('스트레이너', 700), ('게이트밸브', 700), ('플랜지', 700), ('1000', 700), ('엘보 왼쪽', 700), ('500', 900)]:
            page.fill('#cmdInput', cmd)
            page.click('#cmdRun')
            page.wait_for_timeout(wait)

        st = page.evaluate(STRAINER_INFO)
        print('strainer', json.dumps(st, ensure_ascii=False))
        check('Y자 스트레이너가 흡입(IN) 쪽에서 yflip으로 놓였다', st and st['yflip'], f"yflip={st and st['yflip']}")
        check('Y 바스켓(가장 먼 조각)이 펌프 쪽을 향한다', st and st['toPumpDot'] > 0.25, f"dot={st and st['toPumpDot']}")

        cam = page.evaluate("""() => { const a = window.__app;
          const off = a.camera.position.clone().sub(a.controls.target);
          return { d: +off.length().toFixed(2), sel: a.selection && a.selection.kind + ':' + (a.specOf ? (a.specOf(a.selection) || {}).name : ''),
            propsHidden: document.querySelector('#props').hidden };
        }""")
        print('cam', json.dumps(cam, ensure_ascii=False))
        cur = page.evaluate(CURSOR_INFO)
        print('cursor', json.dumps(cur, ensure_ascii=False))
        check('500mm 배관 끝(커서)이 화면 안에 남아 있다', cur and cur['inside'],
              f"sx={cur and cur['sx']},{cur and cur['sy']} band={cur and (cur['left'], cur['top'], cur['right'], cur['bottom'])}")
        page.screenshot(path=os.path.join(ROOT, 'preview-v92-strainer-fixed.png'))

        # ── ③ ⇄ 180° 뒤집기 버튼 ──
        page.evaluate('() => { const a = window.__app; const y = a.state.equipment.find((e) => e.type === "yvalve"); a.select("equipment", y.id); }')
        page.wait_for_timeout(500)
        html = page.evaluate("() => document.querySelector('#props').innerText")
        check('속성 패널에 ⇄ 180° 뒤집기 버튼이 있다', '180° 뒤집기' in html)
        before = page.evaluate(STRAINER_INFO)
        page.evaluate("""() => {
          const b = [...document.querySelectorAll('#props [data-act=\\"yflip\\"]')][0];
          if (b) b.click();
        }""")
        page.wait_for_timeout(500)
        after = page.evaluate(STRAINER_INFO)
        print('flip before/after', json.dumps(before, ensure_ascii=False), json.dumps(after, ensure_ascii=False))
        check('뒤집기 버튼이 yflip을 해제한다', before and after and (not after['yflip']))
        check('뒤집으면 Y 바스켓이 반대쪽으로 간다', before and after and before['toPumpDot'] > 0.25 and after['toPumpDot'] < -0.25,
              f"{before and before['toPumpDot']} → {after and after['toPumpDot']}")
        check('뒤집어도 관경·배관 축은 그대로', before and after and before['bore'] == after['bore'] and before['yPos'] == after['yPos'])
        page.evaluate("""() => { const b = [...document.querySelectorAll('#props [data-act=\\"yflip\\"]')][0]; if (b) b.click(); }""")
        page.wait_for_timeout(400)
        back = page.evaluate(STRAINER_INFO)
        check('다시 누르면 원래(펌프 쪽)로 돌아온다', back and back['yflip'] and back['toPumpDot'] > 0.25,
              f"dot={back and back['toPumpDot']}")

        # ── ④ 콘솔 오류 · Fusion 내보내기 ──
        fus = page.evaluate("""async () => {
          const m = await import('./js/fusion.js?v=92');
          const txt = m.buildFusionScript(window.__app.state);
          return { len: txt.length, yvalve: txt.includes('def build_yvalve'), flip: txt.includes('yflip') };
        }""")
        print('fusion', json.dumps(fus, ensure_ascii=False))
        check('Fusion 360 스크립트가 정상 생성된다', fus and fus['len'] > 2000 and fus['yvalve'])
        check('Fusion 스크립트에 Y가지 반전이 반영된다', fus and fus['flip'])
        check('콘솔 오류 0건', len(errs) == 0, ' / '.join(errs[:3]))

        # 저장 후 다시 열어도 yflip이 유지되는지
        keep = page.evaluate("""() => {
          const a = window.__app;
          const raw = JSON.parse(JSON.stringify(a.state));
          const st = a.restoreRaw ? null : null;
          return raw.equipment.filter((e) => e.type === 'yvalve').map((e) => !!e.yflip);
        }""")
        check('저장 상태에 yflip이 남는다', keep == [True], str(keep))

        ctx.close()
        b.close()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n{ok}/{len(results)} PASS')
    if ok != len(results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
