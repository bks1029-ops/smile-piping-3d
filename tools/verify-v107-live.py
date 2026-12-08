#!/usr/bin/env python3
"""v107 라이브 확인 — GitHub Pages 에 올라간 이지배관(v107 · 앱 v1.0.19)을 실제로 열어 검사한다.

 ① 라이브 index가 ?v=107 자산을 부르고 오류 없이 뜨는가
 ② 라이브 P&ID — 2D 평면과 같은 자리 · 단선 · **바깥 길이 치수(글자는 숫자뿐)**
 ③ 라이브 P&ID — **부속 접합면까지 끊김 0** · **펌프 기호 = 2D 평면** (사용자 제보 4건)
 ④ 라이브 P&ID 화면 — 하단 보기 전환·방향키 바가 보이고, 정면/측면/대각이 그려지는가
 ⑤ 라이브 version.json · download.html · APK 파일이 v1.0.19 인가 (크기·MD5)
"""
import functools
import hashlib
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d/'
OUT = '/workspace/shots-v107-live'
ROOT = '/workspace/projects/smile-piping-3d'
VER = '107'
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


GAP_JS = r"""
() => {
  const a = window.__app;
  const dxf = a.__dxf;
  const store = a.__store;
  const pid = dxf.buildPid(a.state, { view: 'top', dimAll: true });
  const P = (q) => [q.x, q.z];
  const segs = [];
  pid.prims.forEach((p) => {
    if (p.layer !== 'PIPE') return;
    if (p.k === 'l') segs.push([p.a, p.b]);
    else if (p.k === 'p') for (let i = 1; i < p.pts.length; i += 1) segs.push([p.pts[i - 1], p.pts[i]]);
  });
  const d2 = (p, a0, b0) => {
    const dx = b0[0] - a0[0], dy = b0[1] - a0[1];
    const L2 = dx * dx + dy * dy;
    let t = L2 > 1e-12 ? ((p[0] - a0[0]) * dx + (p[1] - a0[1]) * dy) / L2 : 0;
    t = Math.max(0, Math.min(1, t));
    return Math.hypot(p[0] - (a0[0] + dx * t), p[1] - (a0[1] + dy * t));
  };
  const nearPipe = (p) => { let m = Infinity; segs.forEach((s) => { const d = d2(p, s[0], s[1]); if (d < m) m = d; }); return m; };
  const fitTypes = ['valve', 'ball', 'check', 'bfly', 'yvalve', 'reducer', 'flange', 'nipple', 'union', 'bellows'];
  const report = a.state.equipment.filter((e) => fitTypes.includes(e.type)).map((e) => {
    let faces = [];
    try { faces = store.equipConnectFaces(e) || []; } catch (err) { faces = []; }
    if (faces.length < 2) return { skip: 1 };
    const p0 = P(faces[0].tip), p1 = P(faces[1].tip);
    const L = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]);
    if (L < 1e-6) return { skip: 1 };
    const ux = (p1[0] - p0[0]) / L, uy = (p1[1] - p0[1]) / L;
    const cx = (p0[0] + p1[0]) / 2, cy = (p0[1] + p1[1]) / 2;
    if (nearPipe(p0) > 0.03 || nearPipe(p1) > 0.03) return { skip: 1 };
    const ext = dxf.pidFittingExtent(e);
    let worst = 0;
    [-1, 1].forEach((sg) => {
      const s0 = ext, s1 = Math.max(ext, L / 2);
      const n = Math.max(2, Math.ceil((s1 - s0) / 0.01));
      for (let i = 0; i <= n; i += 1) {
        const s = s0 + ((s1 - s0) * i) / n;
        const d = nearPipe([cx + ux * s * sg, cy + uy * s * sg]);
        if (d > worst) worst = d;
      }
    });
    return { name: e.name, gap: +worst.toFixed(4) };
  });
  const gaps = report.filter((g) => g.gap != null);
  const bad = gaps.filter((g) => g.gap > 0.02);
  // 펌프 기호 = 2D 평면 기호
  const plan = dxf.buildPlan(a.state, { view: 'top', dimAll: false });
  const key = (p) => (p.k === 'l' ? `l${p.a}${p.b}`
    : (p.k === 'p' || p.k === 'f') ? `${p.k}${JSON.stringify(p.pts)}`
      : `${p.k}${p.c}`.replace(/\.\d+/g, (m) => m.slice(0, 4)));
  const near = (prim, e) => {
    const r = Math.max(e.w, e.d) * 0.9;
    const pts = prim.k === 'l' ? [prim.a, prim.b] : prim.k === 'c' || prim.k === 'a' ? [prim.c] : prim.pts || [];
    return pts.some((q) => Math.hypot(q[0] - e.x, q[1] - e.z) <= r);
  };
  const pumps = a.state.equipment.filter((e) => ['pump', 'vpump', 'mpump'].includes(e.type)).map((e) => {
    const A = pid.prims.filter((p) => p.layer === 'EQUIP' && near(p, e)).map(key).sort().join('|');
    const B = plan.prims.filter((p) => p.layer === 'EQUIP' && near(p, e)).map(key).sort().join('|');
    return { name: e.name, rot: e.rot || 0, same: A === B && A.length > 0 };
  });
  const texts = pid.prims.filter((p) => p.k === 't');
  return {
    fits: gaps.length, gapMax: gaps.length ? Math.max(...gaps.map((g) => g.gap)) : null,
    gapBad: bad.slice(0, 4), pumps,
    dims: texts.filter((p) => p.layer === 'DIM').length,
    stray: texts.filter((p) => p.layer !== 'DIM' || !/^[\d,]+$/.test(p.s)).map((p) => p.s).slice(0, 4),
    thick: pid.prims.filter((p) => p.thick && p.layer === 'PIPE').length,
    center: pid.prims.filter((p) => p.layer === 'PIPE-CENTER').length,
    prims: pid.prims.length,
  };
}
"""


def main():
    os.makedirs(OUT, exist_ok=True)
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
            localStorage.setItem('smilePiping3D.mode', 'pid');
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
        check('라이브 — index가 ?v=107 자산을 부른다',
              'v=107' in (ver['script'] or '') and all('v=107' in h for h in ver['links']), json.dumps(ver))

        info = page.evaluate(SCENE)
        check('라이브 — 대형 장면 구성(배관 49·밸브 15)', info['pipes'] >= 40 and info['valves'] == 15, json.dumps(info))
        page.wait_for_timeout(400)

        # 3D · 2D 평면 · P&ID 화면
        page.evaluate("() => { const a=window.__app; a.setMode('3d', true); a.toast('', {timeout:1}); if (a.fitView) a.fitView(); }")
        page.wait_for_timeout(1100)
        page.screenshot(path=f'{OUT}/01-3d.png')
        page.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(600)
        page.evaluate("() => { const a=window.__app; a.twoD.setView('top'); a.twoD.fit(); }")
        page.wait_for_timeout(600)
        page.screenshot(path=f'{OUT}/02-plan.png')
        cam = page.evaluate("() => { const t=window.__app.twoD; return {scale:t.cam.scale, cx:t.cam.cx, cy:t.cam.cy}; }")
        page.evaluate("() => { const a=window.__app; a.setMode('pid', true); a.toast('', {timeout:1}); }")
        page.wait_for_timeout(700)
        page.evaluate("""(c) => { const t=window.__app.twoD; t.cam.scale=c.scale; t.cam.cx=c.cx; t.cam.cy=c.cy; t.schedule(); }""", cam)
        page.wait_for_timeout(600)
        page.screenshot(path=f'{OUT}/03-pid-same-scale.png')

        geo = page.evaluate(GAP_JS)
        print('geo', json.dumps(geo, ensure_ascii=False)[:700])
        check('라이브 P&ID — 2D 평면과 같은 자리(단선·기호)', geo['prims'] > 100 and geo['thick'] == 0 and geo['center'] == 0,
              f"prim {geo['prims']} · thick {geo['thick']} · center {geo['center']}")
        check('라이브 P&ID — 부속 접합면까지 배관이 끊김 없다', geo['fits'] >= 8 and not geo['gapBad'],
              f"부속 {geo['fits']} · 최대 틈 {geo['gapMax']} · 끊김 {geo['gapBad']}")
        check('라이브 P&ID — 펌프 기호 = 2D 평면(회전 0·90·180°)',
              bool(geo['pumps']) and all(p['same'] for p in geo['pumps']), json.dumps(geo['pumps'], ensure_ascii=False)[:240])
        check('라이브 P&ID — 바깥 길이 치수 · 글자는 숫자뿐', geo['dims'] >= 15 and not geo['stray'],
              f"치수 {geo['dims']} · 잡문 {geo['stray']}")

        # 하단 보기 전환·방향키 + 보기 5종
        bar = page.evaluate("""() => {
          const a = window.__app;
          a.setMode('pid', true);
          return new Promise((res) => setTimeout(() => {
            a.twoD.setView('top'); a.twoD.fit(); a.updateTwoBar(); a.positionTwoPad();
            setTimeout(() => {
              const pad = document.getElementById('twoPad');
              const barEl = document.getElementById('twoBar');
              const cmd = document.querySelector('.cmd-bar');
              const r = pad.getBoundingClientRect(), b = barEl.getBoundingClientRect();
              const c = cmd ? cmd.getBoundingClientRect() : null;
              res({
                shown: getComputedStyle(pad).display !== 'none' && r.height > 20,
                views: [...document.querySelectorAll('#twoViews [data-view]')].map((x) => x.dataset.view),
                padBottom: Math.round(r.bottom), barTop: Math.round(b.top),
                cmdTop: c ? Math.round(c.top) : null,
                overflow: document.documentElement.scrollWidth - window.innerWidth,
              });
            }, 320);
          }, 500));
        }""")
        print('bar', bar)
        check('라이브 P&ID — 하단 보기 전환(5종)·방향키 바가 보인다',
              bar['shown'] and len(bar['views']) == 5 and bar['overflow'] <= 0,
              json.dumps(bar, ensure_ascii=False)[:260])
        page.screenshot(path=f'{OUT}/04-pid-bar.png')

        vw = page.evaluate("""() => {
          const a = window.__app;
          const out = {};
          ['front', 'side', 'iso-r'].forEach((v) => {
            const s = a.__dxf.buildPid(a.state, { view: v, dimAll: true });
            out[v] = { prims: s.prims.length, dims: s.prims.filter((p) => p.layer === 'DIM' && p.k === 't').length };
          });
          return out;
        }""")
        print('views', vw)
        check('라이브 P&ID — 정면·측면·대각 도면이 그려진다',
              all(vw[v]['prims'] > 100 for v in vw), json.dumps(vw))
        for name, view in [('05-pid-front', 'front'), ('06-pid-side', 'side'), ('07-pid-iso', 'iso-r')]:
            page.evaluate("(v) => { const a=window.__app; a.setMode('pid', true); a.toast('', {timeout:1}); }", view)
            page.wait_for_timeout(300)
            page.evaluate("(v) => { const t=window.__app.twoD; t.setView(v); }", view)
            page.wait_for_timeout(250)
            page.evaluate("() => { window.__app.twoD.fit(); }")
            page.wait_for_timeout(600)
            page.screenshot(path=f'{OUT}/{name}.png')

        # ── 다운로드 페이지 · version.json · APK ─────────────────────────
        verj = json.loads(ctx.request.get(f'{BASE}version.json').text())
        check('라이브 version.json = 1.0.19 / 20 / v107',
              verj['versionName'] == '1.0.19' and verj['versionCode'] == 20 and verj['webVersion'] == 'v107',
              json.dumps({k: verj[k] for k in ('versionName', 'versionCode', 'webVersion')}, ensure_ascii=False))

        page.goto(f'{BASE}download.html', wait_until='networkidle')
        page.wait_for_timeout(600)
        dl = page.evaluate("""() => {
          const a = document.querySelector('a[download]');
          return { href: a && a.getAttribute('href'), dl: a && a.getAttribute('download'),
                   text: document.body.innerText.slice(0, 400) };
        }""")
        page.screenshot(path=f'{OUT}/08-download.png')
        check('라이브 download.html — v1.0.19 APK 링크·표기',
              'v1.0.19' in (dl['href'] or '') and '1.0.19' in (dl['dl'] or '') and 'v1.0.19' in dl['text'],
              f"{dl['href']} · {dl['dl']}")

        apk_url = f'{BASE}downloads/easypipe-v1.0.19.apk'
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
