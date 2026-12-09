#!/usr/bin/env python3
"""v111 라이브 검증 — 배포된 GitHub Pages에서 P&ID·2D 대각 화면 확인."""
import json
import os

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d/'
OUT = '/workspace/shots-v111'
os.makedirs(OUT, exist_ok=True)


def main():
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(BASE + '?v=111', wait_until='networkidle')
        page.evaluate("""()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(1500)
        page.evaluate("""async()=>{const a=window.__app;a.__store=await import('./js/store.js?v=111');a.__dxf=await import('./js/dxf.js?v=111');try{a.closeModal()}catch(e){};try{a.setTutorial(false)}catch(e){}}""")
        info = page.evaluate(open('/workspace/projects/smile-piping-3d/tools/_scene-v111.js').read())
        print('scene', info)
        for mode in ('pid', 'plan'):
            page.evaluate("(m)=>{const a=window.__app;a.setMode(m,true);a.twoD.setView('iso-r');a.twoD.fit();}", mode)
            page.wait_for_timeout(700)
            page.evaluate("()=>{const a=window.__app;a.twoD.fit();}")
            page.wait_for_timeout(400)
            page.screenshot(path=f'{OUT}/live-{mode}-iso-r.png')
            print('shot', mode)
        ver = page.evaluate("() => Array.from(document.querySelectorAll('script')).map(s => s.src).filter(s => s.includes('main.js'))[0] || ''")
        print('script src', ver)
        print('errors', errs[:5])
        b.close()


if __name__ == '__main__':
    main()
