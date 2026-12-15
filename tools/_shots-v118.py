#!/usr/bin/env python3
"""이지배관 v118 — 플랜지 접합 경계선 확인용 스크린샷(작업용).

  · v118-a-two-flanges   : 단독 플랜지 2장 맞닿음 + 양쪽 배관 (경계선 ON / OFF)
  · v118-b-valve-flange  : 게이트밸브 자기 플랜지 + 단독 플랜지 맞닿음 (ON / OFF)
  · v118-c-reducer       : 레듀샤 + 플랜지 2장 + 배관 (ON / OFF)
"""
import functools
import http.server
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8898
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v118'
os.makedirs(OUT, exist_ok=True)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


BOOT = """async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  window.dispatchEvent(new Event('resize'));
  return true;
}"""


def boot(pw, w=900, h=780):
    b = pw.chromium.launch()
    ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2)
    page = ctx.new_page()
    page.goto(f'http://127.0.0.1:{PORT}/index.html?v=118', wait_until='networkidle')
    page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(700)
    page.evaluate(BOOT)
    return b, page


def clear(page):
    page.evaluate("""() => { const a = window.__app;
      a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
      a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null; }""")


def cam(page, pos, tgt):
    page.evaluate("""(o) => { const a = window.__app; a.camAnim = null;
      a.camera.position.set(o.p[0], o.p[1], o.p[2]);
      a.controls.target.set(o.t[0], o.t[1], o.t[2]);
      a.camera.lookAt(a.controls.target); a.controls.update(); }""",
                  {'p': pos, 't': tgt})


def bands(page, show):
    page.evaluate("""(on) => { const a = window.__app;
      a.scene.traverse((o) => { if (o.userData && o.userData.flangeEdge) o.visible = on; }); }""", show)


def shot(page, name):
    page.wait_for_timeout(400)
    page.screenshot(path=f'{OUT}/{name}-on.png')
    bands(page, False)
    page.wait_for_timeout(250)
    page.screenshot(path=f'{OUT}/{name}-off.png')
    bands(page, True)


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b, page = boot(pw)

        # ── A. 단독 플랜지 2장 맞닿음 (50A) + 양쪽 배관
        clear(page)
        page.evaluate("""() => { const a = window.__app; const S = a.__store;
          const T = S.flangeTh('50A');
          a.state.equipment.push(S.makeEquipment('flange', { name: '플랜지A', bore: '50A', x: -T / 2, y: 1.0, z: 0 }));
          a.state.equipment.push(S.makeEquipment('flange', { name: '플랜지B', bore: '50A', x: T / 2, y: 1.0, z: 0 }));
          a.state.pipes.push(S.makePipe({ name: 'P1', bore: '50A',
            points: [{ x: -1.4, y: 1.0, z: 0 }, { x: -T, y: 1.0, z: 0 }] }));
          a.state.pipes.push(S.makePipe({ name: 'P2', bore: '50A',
            points: [{ x: T, y: 1.0, z: 0 }, { x: 1.4, y: 1.0, z: 0 }] }));
          a.rebuild(); }""")
        cam(page, [-0.16, 1.22, 0.62], [0, 1.0, 0])
        shot(page, 'v118-a-two-flanges')

        # ── B. 게이트밸브 + 단독 플랜지 맞닿음
        clear(page)
        joint = page.evaluate("""() => { const a = window.__app; const S = a.__store;
          const v = S.makeEquipment('valve', { name: '게이트밸브', bore: '50A', x: 0, y: 1.0, z: 0 });
          a.state.equipment.push(v);
          const T = S.flangeTh('50A');
          const half = Math.abs(v.w) / 2;
          a.state.equipment.push(S.makeEquipment('flange', { name: '플랜지', bore: '50A', x: half + T / 2, y: 1.0, z: 0 }));
          a.state.pipes.push(S.makePipe({ name: 'P1', bore: '50A',
            points: [{ x: -1.2, y: 1.0, z: 0 }, { x: -half, y: 1.0, z: 0 }] }));
          a.state.pipes.push(S.makePipe({ name: 'P2', bore: '50A',
            points: [{ x: half + T, y: 1.0, z: 0 }, { x: 1.2, y: 1.0, z: 0 }] }));
          a.rebuild();
          return { x: half + T / 2, w: v.w, T }; }""")
        jx = joint['x']
        print('valve-flange joint', joint)
        cam(page, [jx - 0.22, 1.30, 0.82], [jx - 0.02, 1.0, 0])
        shot(page, 'v118-b-valve-flange')

        # ── C. 레듀샤 + 플랜지 2장 + 배관
        clear(page)
        info = page.evaluate("""() => { const a = window.__app; const S = a.__store;
          const r = S.makeEquipment('reducer', { name: '레듀샤', bore: '80A', bore2: '50A', x: 0, y: 1.0, z: 0 });
          a.state.equipment.push(r);
          const T = S.flangeTh('80A');
          const half = Math.abs(r.w) / 2;
          const fx = -(half + T);            // 플랜지A 중심 (판 두 장이 x=-(half+T/2) 에서 맞닿음)
          a.state.equipment.push(S.makeEquipment('flange', { name: '플랜지A', bore: '80A', x: fx + T / 2, y: 1.0, z: 0 }));
          a.state.equipment.push(S.makeEquipment('flange', { name: '플랜지B', bore: '80A', x: fx - T / 2, y: 1.0, z: 0 }));
          a.state.pipes.push(S.makePipe({ name: 'P1', bore: '80A',
            points: [{ x: fx - T, y: 1.0, z: 0 }, { x: -1.7, y: 1.0, z: 0 }] }));
          a.state.pipes.push(S.makePipe({ name: 'P2', bore: '50A',
            points: [{ x: half, y: 1.0, z: 0 }, { x: 1.2, y: 1.0, z: 0 }] }));
          a.rebuild();
          return { w: r.w, T, fx }; }""")
        print('reducer', info)
        cam(page, [info['fx'] + 0.06, 1.30, 0.84], [info['fx'], 1.0, 0])
        shot(page, 'v118-c-reducer')

        # ── D. 45° 엘보 → 길이만 50 — 출구 방향으로 직진(엘보 추가 없음)
        page.evaluate("""() => { const a = window.__app;
          a.__reset2 && a.__reset2();
          a.state.equipment.length = 0; a.state.pipes.length = 0;
          a.pending = null; a.diag45 = false; a.lastDirV = null;
          a.cmdCursor = { x: -0.6, y: 0.6, z: 0 }; a.cmdAxis = 'x'; a.cmdSign = 1;
          a.rebuild();
          a.runCommandLine('80a 오른쪽 600');
          a.runCommandLine('45엘보');
          a.runCommandLine('50');
          a.setConn ? 0 : 0; }""")
        page.evaluate("""() => { const a = window.__app;
          const e = a.state.equipment[0];
          a.camAnim = null;
          a.camera.position.set(-0.55, 1.35, 1.05);
          a.controls.target.set(0.05, 0.72, 0);
          a.camera.lookAt(a.controls.target); a.controls.update(); }""")
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/v118-d-elbow45-continue.png')

        # 장면 B·C 를 한 번에 보는 전체 컷(문서용)
        cam(page, [-0.15, 1.75, 2.1], [-0.1, 1.0, 0])
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/v118-c-reducer-wide-on.png')

        stat = page.evaluate("""() => { const a = window.__app;
          const o = { flanges: 0, edges: 0, byBore: {} };
          a.scene.traverse((m) => {
            if (m.userData && m.userData.flange) { o.flanges += 1;
              const b = m.userData.flange.bore || '?'; o.byBore[b] = (o.byBore[b] || 0) + 1; }
            if (m.userData && m.userData.flangeEdge) o.edges += 1;
          });
          return o; }""")
        print(stat)
        b.close()


if __name__ == '__main__':
    main()
