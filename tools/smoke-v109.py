#!/usr/bin/env python3
"""v109 스모크 — 큰 장면(_scene-big.js)으로 P&ID 5보기 + 2D 평면 + DXF 내보내기.
   NaN 좌표·콘솔 오류 0, 기호 장면 5보기 캡처."""
import functools, http.server, json, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright

PORT = 8845
ROOT = '/workspace/projects/smile-piping-3d'
VER = sys.argv[1] if len(sys.argv) > 1 else '110'
OUT = f'/workspace/shots-v{VER}'
SCENE_BIG = open(os.path.join(ROOT, 'tools', '_scene-big.js')).read()
SCENE_SYM = open(os.path.join(ROOT, 'tools', '_scene-pid-sym.js')).read()
states = []


def check(name, ok, detail=''):
    states.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    os.makedirs(OUT, exist_ok=True)
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(900)
        page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
          window.__sceneBig = {SCENE_BIG};
          window.__sceneSym = {SCENE_SYM};
        }}""")
        info = page.evaluate("() => window.__sceneBig()")
        print('big scene', info)

        res = page.evaluate("""() => {
          const a = window.__app;
          const dxf = a.__dxf;
          const views = ['top', 'front', 'side', 'iso-l', 'iso-r'];
          const bad = [];
          const counts = {};
          views.forEach((v) => {
            const pid = dxf.buildPid(a.state, { dimAll: true, view: v });
            counts['pid-' + v] = pid.prims.length;
            pid.prims.forEach((p, i) => {
              const pts = p.k === 'l' ? [p.a, p.b] : p.k === 'c' || p.k === 'a' ? [p.c] : (p.pts || (p.k === 't' ? [p.p] : []));
              if (!pts || !pts.length) return;
              pts.forEach((q) => { if (!Number.isFinite(q[0]) || !Number.isFinite(q[1])) bad.push(v + ':' + i + ':' + p.k); });
            });
            const plan = dxf.buildPlan(a.state, { dimAll: true, view: v });
            counts['plan-' + v] = plan.prims.length;
          });
          // DXF 내보내기 — P&ID/평면 모두
          let dxfOk = 0;
          try {
            const s1 = dxf.toDXF(dxf.buildPid(a.state, { dimAll: true, view: 'top' }).prims, { title: 'PID' });
            const s2 = dxf.toDXF(dxf.buildPlan(a.state, { dimAll: true, view: 'top' }).prims, { title: 'PLAN' });
            dxfOk = (s1.length > 1000 && s1.includes('ENTITIES') ? 1 : 0) + (s2.length > 1000 && s2.includes('ENTITIES') ? 1 : 0);
          } catch (e) { bad.push('dxf:' + e); }
          return { bad: bad.slice(0, 8), badN: bad.length, counts, dxfOk };
        }""")
        print(json.dumps(res, ensure_ascii=False)[:800])
        check('큰 장면 P&ID·평면 5보기 NaN 좌표 0', res['badN'] == 0, str(res['bad']))
        check('큰 장면 DXF 내보내기 2건', res['dxfOk'] == 2, str(res['dxfOk']))

        for i, v in enumerate(['top', 'front', 'side', 'iso-l', 'iso-r']):
            page.evaluate("(v) => { const a=window.__app; a.setMode('pid', true); a.twoD.setView(v); a.twoD.showDims = true; a.twoD.fit(); a.toast('', {timeout:1}); }", v)
            page.wait_for_timeout(500)
            page.screenshot(path=f'{OUT}/10-big-pid-{v}.png')

        # 기호 장면 5보기
        page.evaluate("() => window.__sceneSym()")
        for i, v in enumerate(['top', 'front', 'side', 'iso-l', 'iso-r']):
            page.evaluate("(v) => { const a=window.__app; a.setMode('pid', true); a.twoD.setView(v); a.twoD.showDims = false; a.twoD.fit(); a.toast('', {timeout:1}); }", v)
            page.wait_for_timeout(500)
            page.screenshot(path=f'{OUT}/11-sym-pid-{v}.png')
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.twoD.showDims=false; a.twoD.fit(); }")
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/12-sym-plan-top.png')
        check('콘솔 오류 0', not errors, str(errors[:3]))
        browser.close()
    bad = [s for s in states if not s[1]]
    print(f"\n{len(states) - len(bad)}/{len(states)} PASS")
    if bad:
        sys.exit(1)


if __name__ == '__main__':
    main()
