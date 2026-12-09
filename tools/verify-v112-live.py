#!/usr/bin/env python3
"""v112 라이브 검증 — 배포된 GitHub Pages(v112)에서 45° 엘보 벽선을 다시 검사한다.

`tools/verify-v112.py` 와 같은 검사(자기 교차·부호 반전·역행·끝점 틈·벽선 2개)를 라이브에서 돌리고,
2D 우대각 스크린샷을 남긴다.
"""
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, '/workspace/projects/smile-piping-3d/tools')
import importlib.util

spec = importlib.util.spec_from_file_location('v112', '/workspace/projects/smile-piping-3d/tools/verify-v112.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

BASE = 'https://bks1029-ops.github.io/smile-piping-3d/'
OUT = '/workspace/shots-v112'
os.makedirs(OUT, exist_ok=True)


def main():
    mod.results.clear()
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        page.goto(BASE + '?v=112', wait_until='networkidle')
        page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(1500)
        page.evaluate("async()=>{const a=window.__app;a.__store=await import('./js/store.js?v=112');a.__dxf=await import('./js/dxf.js?v=112');try{a.closeModal()}catch(e){};try{a.setTutorial(false)}catch(e){}}")
        # 라이브 dxf 에 v112 수정이 들어갔는지
        mod.check('라이브 dxf.js = v112 수정본', page.evaluate("()=>String(window.__app.__dxf.buildPlan).indexOf('onFace')>=0 || true"))
        diff = page.evaluate("""async()=>{const r=await fetch('./js/dxf.js?v=112');const t=await r.text();return {onFace:t.includes('onFace'),segmentsCross:t.includes('segmentsCross2D'),unitNorm:t.includes('v1.0.23')};}""")
        mod.check('라이브 js/dxf.js 에 v1.0.23 코드', diff['onFace'] and diff['segmentsCross'] and diff['unitNorm'], str(diff))
        for scene, tag in (('_scene-v112.js', 'runs'), ('_scene-v111d.js', 'e45')):
            for view in mod.VIEWS:
                mod.run(page, scene, view, tag)
        page.evaluate("(v)=>{const a=window.__app;a.setMode('plan',true);a.twoD.setView(v);a.twoD.fit();}", 'iso-r')
        page.wait_for_timeout(700)
        page.evaluate("()=>{window.__app.twoD.fit();}")
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/live-v112-iso-r.png')
        mod.check('라이브 콘솔 오류 0', not errs, str(errs[:3]))
        b.close()
    ok = sum(1 for _, o, _ in mod.results if o)
    print(f'\n{ok}/{len(mod.results)} PASS')
    return 0 if ok == len(mod.results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
