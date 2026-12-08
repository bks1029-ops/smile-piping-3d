#!/usr/bin/env python3
"""v105 라이브 확인 — GitHub Pages 에 올라간 이지배관(v105 · 앱 v1.0.17)을 실제로 열어 검사한다.

 ① 라이브 index가 ?v=105 자산을 부르고 오류 없이 뜨는가
 ② 라이브 P&ID가 2D 평면과 같은 자리에 단선+기호(글자 0)로 그려지는가
 ③ 라이브 version.json · download.html · APK 파일이 v1.0.17인가
 ④ APK 를 실제로 내려받아 크기·MD5 가 version.json 과 같은가
"""
import functools
import hashlib
import http.server
import json
import os
import re
import socketserver
import threading

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d/'
OUT = '/workspace/shots-v105-live'
ROOT = '/workspace/projects/smile-piping-3d'
VER = '105'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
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
    # 로컬 파일(favicon 등) 요청이 섞여도 검사에 지장 없게 작은 서버 하나 띄워 둔다
    httpd = Quiet(('127.0.0.1', 0), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    SCENE = open(os.path.join(ROOT, 'tools/_scene-big.js')).read()
    errs = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page = ctx.new_page()
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.goto(f'{BASE}index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""() => { try {
            localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1');
            localStorage.setItem('smilePiping3D.mode', '3d');
          } catch (e) {} }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(1200)
        ver = page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
          const s = document.querySelector('script[type=module]');
          const links = [...document.querySelectorAll('link[rel=stylesheet]')].map((l) => l.getAttribute('href'));
          return {{ script: s && s.getAttribute('src'), links }};
        }}""")
        check('라이브 — index가 ?v=105 자산을 부른다',
              'v=105' in (ver['script'] or '') and all('v=105' in h for h in ver['links']), json.dumps(ver))

        info = page.evaluate(SCENE)
        check('라이브 — 대형 장면 구성', info['pipes'] >= 40 and info['valves'] == 15, json.dumps(info))
        page.wait_for_timeout(500)
        page.evaluate("() => { const a=window.__app; a.setMode('3d', true); try{a.setView('iso');}catch(e){} a.toast('', {timeout:1}); }")
        page.wait_for_timeout(900)
        page.screenshot(path=f'{OUT}/01-3d.png')
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(700)
        page.evaluate("() => { window.__app.twoD.fit(); }")
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/02-plan.png')
        page.evaluate("() => { const a=window.__app; a.setMode('pid', true); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(900)
        page.evaluate("() => { window.__app.twoD.fit(); }")
        page.wait_for_timeout(500)
        page.screenshot(path=f'{OUT}/03-pid.png')
        pid = page.evaluate("""() => {
          const a = window.__app; const dxf = a.__dxf;
          const s = dxf.buildPid(a.state, {});
          const plan = dxf.buildPlan(a.state, { view: 'top' });
          const thick = s.prims.filter((p) => p.thick).length;
          const center = s.prims.filter((p) => p.layer === 'PIPE-CENTER').length;
          const texts = s.prims.filter((p) => p.k === 't').length;
          const fills = s.prims.filter((p) => p.k === 'f').length;
          const b1 = s.bounds, b2 = plan.bounds;
          const c1 = [(b1.min[0] + b1.max[0]) / 2, (b1.min[1] + b1.max[1]) / 2];
          const c2 = [(b2.min[0] + b2.max[0]) / 2, (b2.min[1] + b2.max[1]) / 2];
          return { thick, center, texts, fills, prims: s.prims.length,
                   dc: [Math.abs(c1[0] - c2[0]), Math.abs(c1[1] - c2[1])] };
        }""")
        check('라이브 P&ID — 단선·기호만(두꺼운 관·중심선·글자·화살표 0)',
              pid['thick'] == 0 and pid['center'] == 0 and pid['texts'] == 0 and pid['fills'] == 0 and pid['prims'] > 100,
              json.dumps(pid, ensure_ascii=False))
        check('라이브 P&ID — 2D 평면과 같은 자리', max(pid['dc']) < 0.1, json.dumps(pid['dc']))

        # ── 다운로드 페이지 · version.json · APK ─────────────────────────
        verj = json.loads(ctx.request.get(f'{BASE}version.json').text())
        check('라이브 version.json = 1.0.17 / 18 / v105',
              verj['versionName'] == '1.0.17' and verj['versionCode'] == 18 and verj['webVersion'] == 'v105',
              json.dumps({k: verj[k] for k in ('versionName', 'versionCode', 'webVersion')}, ensure_ascii=False))

        page.goto(f'{BASE}download.html', wait_until='networkidle')
        page.wait_for_timeout(600)
        dl = page.evaluate("""() => {
          const a = document.querySelector('a[download]');
          return { href: a && a.getAttribute('href'), dl: a && a.getAttribute('download'),
                   text: document.body.innerText.slice(0, 400) };
        }""")
        page.screenshot(path=f'{OUT}/04-download.png')
        check('라이브 download.html — v1.0.17 APK 링크·표기',
              'v1.0.17' in (dl['href'] or '') and '1.0.17' in (dl['dl'] or '') and 'v1.0.17' in dl['text'],
              f"{dl['href']} · {dl['dl']}")

        apk_url = f'{BASE}downloads/easypipe-v1.0.17.apk'
        resp = ctx.request.get(apk_url)
        body = resp.body()
        md5 = hashlib.md5(body).hexdigest()
        check('라이브 APK 내려받기 — 크기·MD5가 version.json과 같다',
              resp.status == 200 and len(body) == verj['apkBytes'] and md5 == verj['apkMd5'],
              f"{resp.status} · {len(body):,}B (약속 {verj['apkBytes']:,}) · md5 {md5[:12]}")

        check('라이브 콘솔 오류 0', not errs, str(errs[:3]))
        browser.close()
    httpd.shutdown()
    ok = sum(1 for r in results if r[1])
    print(f'\n{ok}/{len(results)} PASS')
    print('스크린샷: ' + OUT)
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
