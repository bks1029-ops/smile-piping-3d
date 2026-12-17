#!/usr/bin/env python3
"""v129 — 라이브 390px 에서 배관을 골랐을 때: 속성 시트가 명령창 위에 앉아 [↩ 되돌리기]·[🗑️]가 보이는지."""
import os

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/?v=129'
OUT = '/workspace/shots-v129'
os.makedirs(OUT, exist_ok=True)

with sync_playwright() as pw:
    b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
    p = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
    p.goto(LIVE, wait_until='networkidle')
    p.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
    p.reload(wait_until='networkidle')
    p.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=30000)
    p.wait_for_timeout(1200)
    p.evaluate("""async () => {
      const a = window.__app; const S = await import('./js/store.js?v=129');
      try { a.closeModal(); } catch (e) {}
      try { a.setTutorial(false); } catch (e) {}
      a.state.pipes.push(S.makePipe({ bore: '50A', points: [{x:-2,y:1,z:0},{x:0,y:1,z:0}] }));
      a.state.pipes.push(S.makePipe({ bore: '50A', points: [{x:0,y:1,z:0},{x:0,y:1,z:2}] }));
      a.rebuild();
      a.camera.position.set(0, 2.6, 5.4); a.controls.target.set(0, 1, 0);
      a.camera.lookAt(a.controls.target); a.controls.update();
      a.select('pipe', a.state.pipes[0].id);
    }""")
    p.wait_for_timeout(900)
    info = p.evaluate("""() => {
      const pr = document.getElementById('props').getBoundingClientRect();
      const bar = document.getElementById('cmdForm').getBoundingClientRect();
      const u = document.getElementById('cmdClear').getBoundingClientRect();
      const at = document.elementFromPoint(u.left + u.width / 2, u.top + u.height / 2);
      return { props: [+pr.top.toFixed(0), +pr.bottom.toFixed(0)], bar: [+bar.top.toFixed(0), +bar.bottom.toFixed(0)],
               overlap: pr.bottom > bar.top, hit: at ? (at.id || at.className) : null };
    }""")
    print(info)
    p.screenshot(path=f'{OUT}/v129-live-06-props-sheet.png')
    b.close()
