#!/usr/bin/env python3
"""v101 DXF 왕복 검증 — 실무형 공개 스타일 샘플 DXF(tools/fixtures/sample-piping-plane.dxf)를
앱에 불러와 (① 참조 도면 ② 배관 변환) 두 길로 잘 들어오는지, 한글·레이어·도형이 살아 있는지 확인한다.

샘플은 `tools/make-sample-dxf.py`(ezdxf)로 만든 **한국 현장식 위생배관 평면도**(12m×8m · mm):
탱크·펌프·열교환기 · 100A/150A 외경 이중선 · 보우타이 밸브 · 치수선 · `CW 100A`·`BOP FL+2700`·한글 표제.
"""
import functools
import http.server
import json
import os
import socketserver
import threading
import time

from playwright.sync_api import sync_playwright

PORT = 8803
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = '101'
FIXTURE = os.path.join(ROOT, 'tools', 'fixtures', 'sample-piping-plane.dxf')
results = []
T0 = [0.0]


def check(name, ok, detail=''):
    if not T0[0]:
        T0[0] = time.time()
    results.append((name, bool(ok), detail))
    print(f'[{time.time() - T0[0]:6.1f}s] ' + ('PASS ' if ok else 'FAIL ') + name
          + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=['--disable-http-cache'])
        ctx = browser.new_context(viewport={'width': 1440, 'height': 900})
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(1200)
        page.evaluate("""() => { const a = window.__app;
          try { localStorage.setItem('smilePiping3D.companyAsked','1'); localStorage.setItem('smilePiping3D.tutorialSeen','1'); } catch (e) {}
          try { a.finishCompanyAsk('이지배관'); } catch (e) {}
          try { a.closeModal(); } catch (e) {} }""")
        page.evaluate("() => window.__app.setMode('plan')")
        page.wait_for_timeout(500)

        # ── ① 파일만 해석 (모달 전) ─────────────────────────────────────
        page.set_input_files('#dxfFile', FIXTURE)
        page.wait_for_timeout(800)
        modal = page.evaluate("""() => { const m = document.getElementById('modalRoot');
          return { open: !m.hidden, body: document.getElementById('modalBody').textContent }; }""")
        check('① 샘플 DXF를 고르면 미리보기(도형 수·레이어)가 뜬다',
              modal['open'] and '도형' in modal['body'] and '레이어' in modal['body'],
              modal['body'][:160].replace('\n', ' '))

        page.click('#modalActions .btn:has-text("참조 도면으로")')
        page.wait_for_timeout(900)
        ref = page.evaluate("""() => { const a = window.__app, r = a.state.dxfRef;
          if (!r) return { ok: false };
          const sheet = a.twoD.buildSheet();
          const texts = sheet.prims.filter((p) => p.ref && p.k === 't').map((p) => p.s);
          const box = a.dxfRefBox(r.prims);
          return { ok: true, prims: r.prims.length, texts,
                   w: Math.round(box.max[0] - box.min[0]), h: Math.round(box.max[1] - box.min[1]),
                   refDraw: sheet.prims.filter((p) => p.ref).length }; }""")
        check('① 참조 도면 — 도형이 2D에 깔린다 (12m×8m 도면)',
              ref['ok'] and ref['prims'] > 30 and ref['refDraw'] == ref['prims']
              and 8 < ref['w'] < 16 and 5 < ref['h'] < 12,
              json.dumps({k: ref[k] for k in ('prims', 'refDraw', 'w', 'h')}, ensure_ascii=False))
        check('① 한글 글자가 깨지지 않고 그대로 (T-101 탱크 · 보일러실 위생배관 평면도)',
              any('T-101' in s and '탱크' in s for s in ref['texts'])
              and any('보일러실' in s for s in ref['texts']),
              json.dumps(ref['texts'][:8], ensure_ascii=False))
        check('① 관경·높이 문자도 살아 있다 (CW 100A · BOP FL+2700)',
              any('CW 100A' in s for s in ref['texts']) and any('BOP FL+2700' in s for s in ref['texts']),
              json.dumps(ref['texts'][:10], ensure_ascii=False))
        page.screenshot(path=os.path.join(ROOT, 'preview-v101-dxf-sample.png'))

        # 참조 도면 위에 스냅해서 그리기 — 참조선 끝점 근처를 끌면 그 점에 붙는다
        snap = page.evaluate("""() => { const a = window.__app, t = a.twoD;
          const cands = t.refSnapCandidates();
          if (!cands.length) return { n: 0 };
          const c = cands[0];
          t.snapOn = true; t.ortho = false;
          const s = t.toScreen(c.u, c.v);
          const g = t.snapPoint(s[0] + 3, s[1] + 3, null);
          return { n: cands.length, hit: Math.hypot(g.u - c.u, g.v - c.v) < 1e-6 }; }""")
        check('① 참조 도면 끝점에 스냅된다 (참조선 따라 그리기)',
              snap['n'] > 10 and snap['hit'], json.dumps(snap))

        # ── ② 배관으로 변환 ────────────────────────────────────────────
        before = page.evaluate("() => window.__app.state.pipes.length")
        page.set_input_files('#dxfFile', FIXTURE)
        page.wait_for_timeout(700)
        page.click('#modalActions .btn:has-text("배관으로")')
        page.wait_for_timeout(1000)
        conv = page.evaluate("""() => { const a = window.__app;
          const last = a.state.pipes.slice(-1)[0] || null;
          return { pipes: a.state.pipes.length,
                   elbows: a.state.equipment.filter((e) => e.type === 'elbow').length,
                   ys: last ? last.points.map((q) => q.y) : [] }; }""")
        check('② DXF 선을 배관으로 변환 — 배관이 여러 개 생긴다(최대 60)',
              conv['pipes'] - before >= 5, json.dumps({k: conv[k] for k in ('pipes', 'elbows')}))
        check('② 변환된 배관은 2D 그리기 높이(EL 1,500)에 놓인다',
              conv['ys'] and abs(conv['ys'][0] - 1.5) < 1e-6, json.dumps(conv['ys']))

        # ── ③ 내보내기 → 다시 불러오기(왕복) ──────────────────────────
        page.evaluate("() => { const a = window.__app; a.state.dxfRef = null; a.refreshScene(); }")
        rt = page.evaluate("""async () => { const a = window.__app;
          const dxf = await import('./js/dxf.js?v=101');
          const out = dxf.buildPlan(a.state, { dimAll: true });
          const txt = dxf.toDXF(out.prims, {});
          const back = dxf.parseDXF(txt);
          // 왕복 후 좌표가 mm 단위로 그대로인지 — 첫 LWPOLYLINE 의 첫 점
          const p0 = out.prims.find((p) => p.k === 'p');
          const b0 = back.prims.find((p) => p.k === 'p');
          return { src: out.prims.length, back: back.prims.length,
                   dxfLen: txt.length, ents: back.stats,
                   same: p0 && b0 ? (Math.abs(p0.pts[0][0] - b0.pts[0][0]) < 0.002
                     && Math.abs(p0.pts[0][1] - b0.pts[0][1]) < 0.002) : false }; }""")
        check('③ 내보낸 DXF를 다시 읽으면 도형 수·좌표가 그대로 (왕복 일치)',
              rt['back'] == rt['src'] and rt['same'] and rt['dxfLen'] > 3000,
              json.dumps({k: rt[k] for k in ('src', 'back', 'dxfLen', 'same')}))
        ovf = page.evaluate("() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth })")
        check('④ 콘솔 오류 0 · 가로 넘침 0', not errs and ovf['sw'] <= ovf['cw'],
              '; '.join(errs[:3]) + json.dumps(ovf))
        browser.close()
    passed = sum(1 for _, ok, _ in results if ok)
    print(f'\n=== {passed}/{len(results)} PASS ===')
    for n, d in [(n, d) for n, ok, d in results if not ok]:
        print('FAIL:', n, '—', d)
    raise SystemExit(0 if passed == len(results) else 1)


if __name__ == '__main__':
    main()
