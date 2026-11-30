#!/usr/bin/env python3
"""v91 진단 — 명령창 한 줄로 튜토리얼 8단계가 되는지 현재 상태를 본다(수정 전/후 공용)."""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8791
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = sys.argv[1] if len(sys.argv) > 1 else '90'


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


INFO = '''() => {
  const a = window.__app;
  const eq = a.state.equipment.map((e) => ({ type: e.type, name: e.name, x: +e.x.toFixed(3), y: +e.y.toFixed(3),
    z: +e.z.toFixed(3), rot: e.rot, roll: e.roll || 0, w: e.w, dir: e.dir || null, inDir: e.inDir || null,
    outDir: e.outDir || null, bore: e.bore }));
  const pipes = a.state.pipes.map((p) => ({ bore: p.bore, pts: p.points.map((q) => [+q.x.toFixed(3), +q.y.toFixed(3), +q.z.toFixed(3)]),
    mm: Math.round(p.points.slice(1).reduce((s, q, i) => s + Math.hypot(q.x - p.points[i].x, q.y - p.points[i].y, q.z - p.points[i].z), 0) * 1000) }));
  return { eq, pipes, cursor: a.cmdCursor, axis: a.cmdAxis, sign: a.cmdSign, rot: a.cmdRot, bore: a.cmdBore,
    lastDirV: a.lastDirV, toast: (document.querySelector('#toast') || {}).textContent };
}'''


def show(tag, page):
    d = page.evaluate(INFO)
    print(f'--- {tag}')
    print(json.dumps(d, ensure_ascii=False))


def run(page, cmd):
    page.evaluate('(c) => window.__app.runCommandLine(c)', cmd)
    page.wait_for_timeout(450)


def main():
    handler = functools.partial(Handler, directory=ROOT)
    srv = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.goto(f'{BASE}?v={VER}', wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(900)
        # 업체명 팝업 → 건너뛰기, 이어서 나오는 안내 팝업(있으면) 닫기
        for _ in range(3):
            if page.evaluate("() => !document.querySelector('#modalRoot').hidden"):
                page.evaluate("""() => { const btns = [...document.querySelectorAll('#modalActions button')];
                  const b = btns.find((x) => /건너뛰기|나중에/.test(x.textContent)) || btns[0]; if (b) b.click(); }""")
                page.wait_for_timeout(500)
            else:
                break
        page.evaluate('() => window.__app.closeTutorial()')
        page.wait_for_timeout(200)
        show('start', page)

        run(page, '펌프')
        show('1 펌프', page)

        page.evaluate('() => { const a = window.__app; const p = a.state.equipment.find((e) => e.type === "pump"); a.select("equipment", p.id); a.nozContinue("in"); }')
        page.wait_for_timeout(400)
        show('2 흡입', page)

        run(page, '스트레이너')
        show('3 스트레이너', page)

        page.evaluate('() => { const a = window.__app; const y = a.state.equipment.find((e) => e.type === "yvalve"); a.tutorialRotate("yvalve"); }')
        page.wait_for_timeout(400)
        show('4 45도 회전', page)

        run(page, '게이트밸브')
        show('5a 게이트밸브', page)
        run(page, '플랜지')
        show('5b 플랜지', page)
        run(page, '1000')
        show('6 1000', page)
        run(page, '엘보 왼쪽')
        show('7 엘보 왼쪽', page)
        run(page, '500')
        show('8 500', page)
        page.evaluate("() => { window.__app.clearSelection(); window.__app.setView('iso', true); }")
        page.wait_for_timeout(600)
        print('errs', errs[:5])
        page.screenshot(path=os.path.join(ROOT, 'preview-v91-diag.png'))
        ctx.close()
        b.close()


if __name__ == '__main__':
    main()
