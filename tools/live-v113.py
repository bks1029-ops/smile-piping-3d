#!/usr/bin/env python3
"""v113 라이브 확인 — 배포된 https://bks1029-ops.github.io/smile-piping-3d/ 에서 실제로 도는지."""
from playwright.sync_api import sync_playwright

URL = 'https://bks1029-ops.github.io/smile-piping-3d/index.html?v=113'
OUT = '/workspace/shots-v113'


def main():
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={'width': 900, 'height': 760}, device_scale_factor=2)
        p.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        p.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        p.goto(URL, wait_until='networkidle')
        p.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        p.reload(wait_until='networkidle')
        p.wait_for_timeout(800)
        p.evaluate("()=>{try{window.__app.closeModal()}catch(e){};try{window.__app.setTutorial(false)}catch(e){}}")
        for c in ['80a 오른쪽 1200', '80x50 레듀샤', '위로 700', '엘보써서 오른쪽 900']:
            p.evaluate("(t)=>{try{window.__app.runCommandLine(t)}catch(e){}}", c)
            p.wait_for_timeout(220)
        info = p.evaluate("""()=>{
          const a=window.__app; let seams=0;
          a.root.traverse(o=>{ if(o.isMesh&&o.userData&&o.userData.weldSeam) seams++; });
          return {pipes:a.state.pipes.length, eq:a.state.equipment.map(e=>e.type), seams, ver:(document.querySelector('script[src*="main.js"]')||{}).src};
        }""")
        print('라이브:', info)
        p.evaluate("()=>{const a=window.__app;a.camAnim=null;a.controls.minDistance=0.05;a.camera.position.set(1.2,1.35,0.9);a.controls.target.set(1.0,0.9,0);a.controls.update();}")
        p.wait_for_timeout(500)
        p.screenshot(path=f'{OUT}/live-v113.png')
        print('오류:', errs[:4])
        b.close()


if __name__ == '__main__':
    main()
