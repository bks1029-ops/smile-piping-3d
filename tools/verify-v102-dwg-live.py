#!/usr/bin/env python3
"""v102 라이브 DWG 왕복 — GitHub Pages(HTTPS) 화면에서 실제 변환 서버까지 그대로 부른다.

 ① 라이브 index.html 이 https://129-203-161-246.nip.io 를 기본 주소로 쓰는지
 ② 실제 .dwg 를 골라 → 서버 변환 → 미리보기(도형 수) → 참조 도면으로 깔기
 ③ 2D 도면을 DWG 로 내보내 파일이 내려오는지
 ④ 두 방향 모두 콘솔 오류 0 (CORS·Mixed Content 통과)
"""
import os
import sys

from playwright.sync_api import sync_playwright

ROOT = '/workspace/projects/smile-piping-3d'
BASE = 'https://bks1029-ops.github.io/smile-piping-3d/'
DWG = f'{ROOT}/tools/fixtures/server-roundtrip.dwg'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


def main():
    if not os.path.exists(DWG):
        print('서버 왕복 산출물이 없습니다 — tools/verify-v102-server.py 를 먼저 실행하세요')
        return 2
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto(f'{BASE}index.html?v=102', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
            localStorage.setItem('smilePiping3D.mode', 'plan');
            localStorage.removeItem('smilePiping3d.dwgApi');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(800)
        base = page.evaluate("""async () => { const d = await import('./js/dwg.js?v=102'); return d.apiBase(); }""")
        check('라이브 기본 서버 주소', base == 'https://129-203-161-246.nip.io', base)
        page.evaluate("""() => { const a = window.__app;
          try { a.closeModal(); } catch (e) {}
          try { a.setTutorial(false); } catch (e) {}
          try { a.setViewbar(false); } catch (e) {}
          a.dwgImportPick(); }""")
        page.set_input_files('#dwgFile', DWG)
        page.wait_for_timeout(9000)
        title = page.evaluate("() => (document.querySelector('#modalTitle') || {}).textContent || ''")
        body = page.evaluate("() => (document.querySelector('#modalBody') || {}).textContent || ''")
        check('DWG → DXF 미리보기(실서버)', 'DWG' in title and 'DXF' in title, title[:60])
        check('미리보기에 도형 수', '도형' in body and any(ch.isdigit() for ch in body), body[:90].replace('\n', ' '))
        shot = f'{ROOT}/preview-v102-dwg-live.png'
        page.screenshot(path=shot)
        page.evaluate("""() => { const btns = [...document.querySelectorAll('#modalActions button')];
          const x = btns.find((b) => b.textContent.includes('참조 도면으로')); if (x) x.click(); }""")
        page.wait_for_timeout(1200)
        ref = page.evaluate("() => { const r = window.__app.state.dxfRef; return r ? r.prims.length : 0; }")
        check('참조 도면으로 깔림', ref > 10, f'도형 {ref}개')

        # DWG 내보내기(2D 도면 → DXF → 서버 → DWG)
        page.evaluate("""async () => { const a = window.__app;
          const s = await import('./js/store.js?v=102');
          a.state.pipes.push(s.makePipe({ bore: '80A', points: [{x:1,y:1.5,z:1},{x:4,y:1.5,z:1}] }));
          a.rebuild(); }""")
        page.wait_for_timeout(400)
        # 내려받기 이벤트는 사용자 제스처 없이 프로그램으로 누르면 브라우저가 막을 수 있어,
        # 앱이 실제로 서버에서 DWG 를 받아 왔는지(알림 문구 + 변환 결과)로 확인한다.
        page.evaluate("() => { window.__app.dwgExport(); }")
        toast = ''
        for _ in range(12):
            page.wait_for_timeout(400)
            t = page.evaluate("() => (document.querySelector('#toastHost .toast') || {}).textContent || ''")
            if t:
                toast = t
            if 'DWG 내보냄' in t:
                break
        check('DWG 내보내기 — 서버에서 DWG 받아옴', 'DWG 내보냄' in toast, toast[:90])
        conv = page.evaluate("""async () => { const a = window.__app;
          const d = await import('./js/dwg.js?v=102');
          const { toDXF, buildPlan } = await import('./js/dxf.js?v=102');
          const sheet = buildPlan(a.state, { selId: null, dimAll: true });
          const f = new File([toDXF(sheet.prims, { title: 't' })], 'x.dxf', { type: 'application/dxf' });
          try { const o = await d.convert(f, 'dxf2dwg'); const h = new Uint8Array(await o.blob.slice(0, 6).arrayBuffer());
            return { ok: true, size: o.blob.size, head: String.fromCharCode(...h) }; }
          catch (e) { return { ok: false, err: String(e && e.message || e) }; } }""")
        check('DWG 결과 헤더 AC10xx', conv.get('ok') and conv.get('head', '').startswith('AC10'), str(conv))
        real = [e for e in errs if 'favicon' not in e.lower()]
        check('콘솔 오류 0', not real, str(real[:3]))
        b.close()
    ok = sum(1 for r in results if r[1])
    print(f'\n{ok}/{len(results)} PASS')
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
