#!/usr/bin/env python3
"""이지배관 v115 — 검증용 스크린샷(shotted docs).

  · v115-a-camera-start / -close : 확대 전 → 배관 코앞(8cm)
  · v115-b-link-negative-preview  : 음수 좌표 잇기 미리보기(원점으로 튀지 않음)
  · v115-b-link-negative-done     : 잇기 확정 결과
  · v115-c-mobile-390             : 390×844 모바일
"""
import functools
import http.server
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8893
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v115'
os.makedirs(OUT, exist_ok=True)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def boot(pw, w=900, h=780):
    b = pw.chromium.launch()
    page = b.new_page(viewport={'width': w, 'height': h})
    page.goto(f'http://127.0.0.1:{PORT}/index.html?v=115', wait_until='networkidle')
    page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(700)
    page.evaluate("""async () => {
      const a = window.__app;
      a.__store = await import('./js/store.js?v=115');
      a.__three = await import('three');
      a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
      a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
      a.rebuild();
      try { a.setDrawerOpen(false); } catch (e) {}
      const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
      window.dispatchEvent(new Event('resize'));
      return true;
    }""")
    return b, page


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        # ── A. 확대 전 / 코앞
        b, page = boot(pw)
        page.evaluate("""async () => {
          const a = window.__app; const S = a.__store;
          // 50A 배관 + 엘보 + 32A 관 — 확대해서 부속을 볼 수 있게
          a.state.pipes.push(S.makePipe({ name: '냉수-1', bore: '50A', points: [{ x: -1.6, y: 1.0, z: -2.6 }, { x: 0.6, y: 1.0, z: -2.6 }] }));
          a.state.pipes.push(S.makePipe({ name: '냉수-2', bore: '50A', points: [{ x: 0.6, y: 1.0, z: -2.6 }, { x: 0.6, y: 1.0, z: -0.9 }] }));
          a.rebuild();
          a.setView('iso', true);
          a.camAnim = null;
          a.camera.position.set(0.2, 1.9, 2.2);
          a.controls.target.set(0.0, 1.05, -1.6);
          a.controls.update();
        }""")
        page.wait_for_timeout(700)
        page.screenshot(path=f'{OUT}/v115-a-camera-start.png')
        # 휠로 끝까지 확대 — 엘보 코앞
        box = page.evaluate("() => { const r=document.querySelector('#scene').getBoundingClientRect(); return {x:r.left+r.width/2, y:r.top+r.height/2, w:r.width, h:r.height}; }")
        page.mouse.move(box['x'] + box['w'] * 0.3, box['y'] - box['h'] * 0.25)
        # 확대한 상태(엘보 코앞 0.5m) — 부속이 또렷하게 보이는 거리
        page.evaluate("""() => { const a = window.__app; a.camAnim = null;
          a.camera.position.set(0.95, 1.28, -2.15); a.controls.target.set(0.6, 1.0, -2.6); a.controls.update(); }""")
        page.wait_for_timeout(500)
        print('near', page.evaluate("""() => { const a=window.__app; return {d:+a.camera.position.distanceTo(a.controls.target).toFixed(3), lost:a.renderer.getContext().isContextLost()}; }"""))
        page.screenshot(path=f'{OUT}/v115-a-camera-near.png')
        # 더 파고들어 배관 코앞(8cm)까지
        for i in range(220):
            page.mouse.wheel(0, -120)
            page.wait_for_timeout(18)
        page.wait_for_timeout(400)
        print('close', page.evaluate("""() => { const a=window.__app; return {d:+a.camera.position.distanceTo(a.controls.target).toFixed(3), lost:a.renderer.getContext().isContextLost()}; }"""))
        page.screenshot(path=f'{OUT}/v115-a-camera-close.png')
        b.close()

        # ── B. 음수 좌표 잇기
        b, page = boot(pw)
        s = page.evaluate("""async () => {
          const a = window.__app; const S = a.__store;
          const tee = S.makeEquipment('tee', { name: 'TE-1', x: -2.6, y: 0.9, z: -2.0, bore1: '50A', bore2: '50A', dir: [1, 0, 0], branch: 'up', conn: 'none' });
          a.state.equipment.push(tee);
          const tp = S.teePorts(tee).find((p) => p.nid === 'branch');
          const target = { x: -1.4, y: +((tp.tip.y + 0.62).toFixed(3)), z: -3.4 };
          a.state.pipes.push(S.makePipe({ name: '배관-B', bore: '50A', points: [{ x: -1.4, y: target.y, z: -4.4 }, { ...target }] }));
          a.rebuild();
          a.setCmdBore('50A');
          a.setCmdCursor({ ...tp.tip }, true);
          a.camAnim = null;
          a.camera.position.set(-1.0, 3.0, 1.6);
          a.controls.target.set(-2.0, 1.3, -2.8);
          a.controls.update();
          a.setLinkMode(true);
          return { target };
        }""")
        page.wait_for_timeout(500)
        page.evaluate("""(t) => { const a = window.__app; const r = a.renderer.domElement.getBoundingClientRect();
          const v = new a.__three.Vector3(t.x, t.y, t.z).project(a.camera);
          a.handleCanvasTap({ clientX: r.left + (v.x * 0.5 + 0.5) * r.width, clientY: r.top + (-v.y * 0.5 + 0.5) * r.height }); }""", s['target'])
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/v115-b-link-negative-preview.png')
        page.evaluate("() => window.__app.commitLinkRoute()")
        page.wait_for_timeout(600)
        page.screenshot(path=f'{OUT}/v115-b-link-negative-done.png')
        b.close()

        # ── C. 모바일
        b, page = boot(pw, 390, 844)
        page.evaluate("""async () => {
          const a = window.__app; const S = a.__store;
          a.state.pipes.push(S.makePipe({ name: '냉수', bore: '50A', points: [{ x: -1.4, y: 1.0, z: -2.4 }, { x: 0.9, y: 1.0, z: -2.4 }] }));
          a.state.pipes.push(S.makePipe({ name: '온수', bore: '50A', points: [{ x: -1.4, y: 1.0, z: -2.4 }, { x: -1.4, y: 1.0, z: -0.8 }] }));
          a.rebuild();
          a.camAnim = null;
          a.camera.position.set(0.1, 1.7, 1.2);
          a.controls.target.set(-0.3, 1.0, -1.7);
          a.controls.update();
        }""")
        page.wait_for_timeout(700)
        page.screenshot(path=f'{OUT}/v115-c-mobile-390.png')
        b.close()
    httpd.shutdown()
    print('saved', sorted(os.listdir(OUT)))


if __name__ == '__main__':
    main()
