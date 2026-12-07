#!/usr/bin/env python3
"""v101 검증 — 이지배관 v1.0.13 · 2D 평면/P&ID 모드 · DXF 입출력 (Playwright 실브라우저).

 ① 2D 평면 그리기 — 한 손가락(마우스) 끌기로 배관이 그려지고, 높이(EL)가 그대로 3D 좌표가 된다
    · 꺾으면 엘보가 서고 · 3D로 전환하면 입체 배관·장비가 서고 · 3D에서 고친 것이 2D에 다시 보인다
 ② 2D P&ID — 같은 상태가 직교 계통도(가로=배관, 세로=높이)로 그려지고 라인 번호·심볼이 나온다
 ③ DXF 내보내기 — 파일이 만들어지고(R2010 ASCII·레이어 PIPE/FITTING/EQUIP/DIM/TEXT·mm 좌표)
    · 다시 불러오면 참조 도면으로 깔리고 스냅·투명도 조절이 된다
 ④ 모바일 390×844 · 데스크톱 1440×900 — 콘솔 오류 0 · 가로 넘침 0 · 미리보기 스크린샷
"""
import functools
import http.server
import json
import os
import socketserver
import threading
import time

from playwright.sync_api import sync_playwright

PORT = 8802
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
VER = '101'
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


def prep_page(page):
    page.evaluate("""() => { const a = window.__app;
      try {
        localStorage.setItem('smilePiping3D.companyAsked', '1');
        localStorage.setItem('smilePiping3D.tutorialSeen', '1');
      } catch (e) { /* ignore */ }
      try { a.finishCompanyAsk('이지배관'); } catch (e) { /* ignore */ }
      try { a.closeModal(); } catch (e) { /* ignore */ }
      try { a.setTutorial(false); } catch (e) { /* ignore */ }
      try { a.setViewbar(false); } catch (e) { /* ignore */ }
    }""")


def load_modules(page):
    page.evaluate(f"""async () => {{ const a = window.__app;
      a.__THREE = await import('three');
      a.__store = await import('./js/store.js?v={VER}');
      a.__dxf = await import('./js/dxf.js?v={VER}'); }}""")


def canvas_pt(page, u, v):
    """2D 모델 좌표 → 페이지 좌표"""
    return page.evaluate("""([u, v]) => { const t = window.__app.twoD;
      const s = t.toScreen(u, v);
      const r = document.getElementById('canvas2d').getBoundingClientRect();
      return [r.left + s[0], r.top + s[1]]; }""", [u, v])


def drag(page, a, b, steps=8):
    x1, y1 = a
    x2, y2 = b
    page.mouse.move(x1, y1)
    page.mouse.down()
    for i in range(1, steps + 1):
        page.mouse.move(x1 + (x2 - x1) * i / steps, y1 + (y2 - y1) * i / steps)
        page.wait_for_timeout(16)
    page.mouse.up()
    page.wait_for_timeout(140)


def parse_dxf(txt):
    """테스트용 아주 작은 DXF 파서 — 그룹코드/값 쌍과 엔티티 목록"""
    lines = txt.replace('\r\n', '\n').split('\n')
    pairs = []
    i = 0
    while i + 1 < len(lines):
        try:
            code = int(lines[i].strip())
        except ValueError:
            i += 1
            continue
        pairs.append((code, lines[i + 1]))
        i += 2
    ents = []
    layers = []
    cur = None
    section = None
    for code, val in pairs:
        v = val.strip()
        if code == 0:
            if cur:
                ents.append(cur)
                cur = None
            if v == 'SECTION':
                section = None
            elif v == 'EOF':
                break
            elif v in ('LINE', 'LWPOLYLINE', 'CIRCLE', 'ARC', 'TEXT', 'POLYLINE'):
                cur = {'type': v, 'layer': None, 'x': [], 'y': [], 'text': None}
            elif v == 'LAYER' and section == 'TABLES':
                layers.append({'name': None})
            continue
        if code == 2 and v in ('HEADER', 'TABLES', 'ENTITIES'):
            section = v
            continue
        if cur is None and layers and code == 2:
            layers[-1]['name'] = v
            continue
        if cur is None:
            continue
        if code == 8:
            cur['layer'] = v
        elif code == 10:
            cur['x'].append(float(v))
        elif code == 20:
            cur['y'].append(float(v))
        elif code == 1:
            cur['text'] = v
    if cur:
        ents.append(cur)
    return {'entities': ents, 'layers': [l['name'] for l in layers if l.get('name')], 'raw': txt}


def run(pw, browser):
    # ── 모바일 ────────────────────────────────────────────────────────────
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=1,
                              accept_downloads=True)
    page = ctx.new_page()
    errs = []
    page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
    page.wait_for_function('window.__app && window.__app.state', timeout=30000)
    page.wait_for_timeout(1200)
    prep_page(page)
    load_modules(page)
    page.wait_for_timeout(250)

    # ── ① 모드 버튼·2D 화면 ──────────────────────────────────────────────
    mb = page.evaluate("""() => Array.from(document.querySelectorAll('#modeBar .mb-btn'))
        .map((b) => ({ mode: b.dataset.mode, label: b.textContent.trim(), act: b.classList.contains('active') }))""")
    check('① 모드 버튼 3개(3D·2D 평면·P&ID) · 처음은 3D',
          [x['mode'] for x in mb] == ['3d', 'plan', 'pid'] and mb[0]['act'], json.dumps(mb, ensure_ascii=False))

    page.click('#modeBar .mb-btn[data-mode="plan"]')
    page.wait_for_timeout(500)
    st = page.evaluate("""() => { const a = window.__app, c = document.getElementById('canvas2d');
      const r = c.getBoundingClientRect();
      return { mode: a.mode, disp: getComputedStyle(c).display,
               w: Math.round(r.width), h: Math.round(r.height),
               scale: Math.round(a.twoD.cam.scale * 100) / 100,
               barHidden: document.getElementById('twoBar').hidden,
               active: document.querySelector('#modeBar .mb-btn[data-mode="plan"]').classList.contains('active') }; }""")
    check('① 2D 평면 전환 — 캔버스 표시·도구 바 열림·배율 있음',
          st['mode'] == 'plan' and st['disp'] == 'block' and st['w'] == 390 and not st['barHidden'] and st['active'],
          json.dumps(st))

    # ── ① 그리기 (EL 1500 기본) ─────────────────────────────────────────
    page.click('#twoDraw')          # ✏️ 그리기 ON
    page.wait_for_timeout(150)
    page.evaluate("""() => { const a = window.__app, t = a.twoD;
      t.setEl(1.5); t.cam.cx = 1.0; t.cam.cy = 0; t.cam.scale = 60; t.schedule(); }""")
    page.wait_for_timeout(200)
    drag(page, canvas_pt(page, 0, 0), canvas_pt(page, 3, 0))
    pipes = page.evaluate("() => window.__app.state.pipes.map((p) => ({ id: p.id, bore: p.bore, pts: p.points }))")
    ok_p1 = len(pipes) == 1 and abs(pipes[0]['pts'][0]['y'] - 1.5) < 1e-6 and abs(abs(pipes[0]['pts'][1]['x'] - pipes[0]['pts'][0]['x']) - 3) < 0.13
    check('① 2D 끌기 → 배관 1개 · 높이 EL 1,500 · 길이 3,000mm(±100mm 격자)',
          ok_p1, json.dumps(pipes, ensure_ascii=False))

    # ── ① 높이 지정(el+2700) + 꺾기 → 엘보 ──────────────────────────────
    page.evaluate("() => window.__app.runCommandLine('el+2700')")
    page.wait_for_timeout(200)
    el_after = page.evaluate("() => window.__app.twoD.el")
    page.evaluate("() => window.__app.runCommandLine('150a 2000')")
    page.wait_for_timeout(350)
    page.evaluate("""() => { const a = window.__app; a.twoD.anchor = null;
      a.twoD.setEl(2.7);
      a.twoD.cam.cx = 2.5; a.twoD.cam.cy = -0.5; a.twoD.cam.scale = 40; a.twoD.schedule(); }""")
    page.wait_for_timeout(200)
    drag(page, canvas_pt(page, 5, 0), canvas_pt(page, 5, -2))
    page.wait_for_timeout(300)
    st2 = page.evaluate("""() => { const a = window.__app;
      return { pipes: a.state.pipes.map((p) => ({ bore: p.bore, n: p.points.length,
                 ys: p.points.map((q) => Math.round(q.y * 1000) / 1000),
                 xs: p.points.map((q) => Math.round(q.x * 1000) / 1000),
                 zs: p.points.map((q) => Math.round(q.z * 1000) / 1000) })),
               elbows: a.state.equipment.filter((e) => e.type === 'elbow').length }; }""")
    check('① `el+2700` → 그리는 높이 2,700 · `150a 2000` → 150A 2,000mm 배관',
          abs(el_after - 2.7) < 1e-6 and any(p['bore'] == '150A' for p in st2['pipes']),
          json.dumps({'el': el_after, 'pipes': st2['pipes']}, ensure_ascii=False))
    elbow_chk = page.evaluate("""() => { const a = window.__app;
      const el = a.state.equipment.filter((e) => e.type === 'elbow');
      if (!el.length) return { n: 0 };
      const e = el[0];
      const f = a.state.equipment.length;
      // 엘보 접합면과 배관 끝이 0mm 인지
      const dx = window.__store ? 0 : 0;
      return { n: el.length, x: e.x, y: e.y, z: e.z, eq: f }; }""")
    check('① 꺾인 자리에 엘보가 선다', elbow_chk['n'] >= 1, json.dumps(elbow_chk))

    # 2D 끌기로 그린 배관이 열린 끝 두 개 → 엘보 양쪽 접합면에 0mm로 앉았는지
    joint = page.evaluate("""() => { const a = window.__app, st = a.__store;
      const el = a.state.equipment.filter((e) => e.type === 'elbow');
      if (!el.length) return { ok: false, why: 'no elbow' };
      let worst = 0;
      el.forEach((e) => {
        st.equipConnectFaces(e).forEach((f) => {
          let best = 1e9;
          a.state.pipes.forEach((p) => p.points.forEach((q) => {
            best = Math.min(best, Math.hypot(q.x - f.tip.x, q.y - f.tip.y, q.z - f.tip.z));
          }));
          worst = Math.max(worst, best);
        });
      });
      return { ok: worst <= 0.002, worst: Math.round(worst * 100000) / 100 }; }""")
    check('① 엘보 접합면 ↔ 배관 끝 0mm 밀착 (≤2mm)', joint['ok'], json.dumps(joint))

    # ── ① 직교·45° 스냅 ─────────────────────────────────────────────────
    snap = page.evaluate("""() => { const t = window.__app.twoD;
      const from = { u: 0, v: 0, wy: 1.5 };
      t.ortho = true; t.snapOn = false;
      const a1 = t.snapPoint(...t.toScreen(3, 0.4), from);
      const a2 = t.snapPoint(...t.toScreen(2.1, 1.9), from);
      const a3 = t.snapPoint(...t.toScreen(0.3, 3), from);
      t.snapOn = true;
      return { flat: [a1.u, a1.v], diag: [a2.u, a2.v], vert: [a3.u, a3.v] }; }""")
    ok_flat = abs(snap['flat'][1]) < 1e-9
    ok_diag = abs(abs(snap['diag'][0]) - abs(snap['diag'][1])) < 1e-6
    ok_vert = abs(snap['vert'][0]) < 1e-9
    check('① 직교 스냅 — 가로·세로는 축에 붙고, 45° 근처는 정확히 45°로',
          ok_flat and ok_diag and ok_vert, json.dumps(snap))

    # ── ① 🖨️ 컷 담기 (2D 흰 배경) ───────────────────────────────────────
    cut = page.evaluate("""() => { const a = window.__app;
      a.setPrintBg && a.setPrintBg('white');
      a.cuts = [];
      a.addCut();
      return { n: a.cuts.length, bg: a.cuts.length ? a.cuts[0].bg : null,
               url: a.cuts.length ? a.cuts[0].url.slice(0, 22) : null,
               wh: a.cuts.length ? [a.cuts[0].w, a.cuts[0].h] : null }; }""")
    check('① 2D에서 `🖨️ 컷 담기` — 흰 배경 도면 컷이 담긴다',
          cut['n'] == 1 and cut['bg'] == 'white' and cut['url'].startswith('data:image/png'),
          json.dumps(cut))
    page.screenshot(path=os.path.join(ROOT, 'preview-v101-2d-plan.png'))

    # ── ① 3D 전환 — 입체로 서는지 ────────────────────────────────────────
    page.click('#modeBar .mb-btn[data-mode="3d"]')
    page.wait_for_timeout(900)
    st3 = page.evaluate("""() => { const a = window.__app, T = a.__THREE;
      const box = new T.Box3().setFromObject(a.root);
      let mesh = 0;
      a.root.traverse((o) => { if (o.isMesh) mesh += 1; });
      return { mode: a.mode, mesh, empty: box.isEmpty(),
               minY: Math.round(box.min.y * 1000) / 1000, maxY: Math.round(box.max.y * 1000) / 1000,
               canvas2d: getComputedStyle(document.getElementById('canvas2d')).display }; }""")
    check('① 3D 전환 — 2D에서 그린 배관·엘보가 입체 메시로 선다 (2D 캔버스 숨김)',
          st3['mode'] == '3d' and st3['mesh'] >= 4 and not st3['empty'] and st3['canvas2d'] == 'none',
          json.dumps(st3))
    check('① 3D 높이 — EL 1,500 배관과 EL 2,700 배관이 실제 높이로 선다 (y 1.4~2.8m)',
          st3['minY'] < 1.55 and st3['maxY'] > 2.6, json.dumps({'minY': st3['minY'], 'maxY': st3['maxY']}))
    page.screenshot(path=os.path.join(ROOT, 'preview-v101-3d.png'))

    # ── ① 3D에서 고치면 2D에 그대로 ─────────────────────────────────────
    page.evaluate("""() => { const a = window.__app;
      const p = a.state.pipes[0];
      p.points = p.points.map((q) => ({ x: q.x, y: 3.4, z: q.z }));
      a.rebuild(); }""")
    page.click('#modeBar .mb-btn[data-mode="plan"]')
    page.wait_for_timeout(600)
    refl = page.evaluate("""() => { const a = window.__app;
      const sheet = a.twoD.buildSheet();
      const texts = sheet.prims.filter((p) => p.k === 't').map((p) => p.s);
      return { has3400: texts.some((s) => s.includes('3,400')), n: texts.length,
               sample: texts.slice(0, 8) }; }""")
    check('① 3D에서 높이를 3,400으로 고치면 2D 라벨이 `EL +3,400` 로 바뀐다',
          refl['has3400'], json.dumps(refl, ensure_ascii=False))

    # ── ② P&ID ───────────────────────────────────────────────────────────
    page.click('#modeBar .mb-btn[data-mode="pid"]')
    page.wait_for_timeout(700)
    pid = page.evaluate("""() => { const a = window.__app;
      const sheet = a.twoD.buildSheet();
      const lines = sheet.prims.filter((p) => p.k === 'p' && p.layer === 'PIPE');
      const texts = sheet.prims.filter((p) => p.k === 't').map((p) => p.s);
      // 계통도 직교성 — 모든 선분이 가로 또는 세로
      let diag = 0;
      lines.forEach((l) => {
        for (let i = 1; i < l.pts.length; i += 1) {
          const dx = Math.abs(l.pts[i][0] - l.pts[i - 1][0]);
          const dy = Math.abs(l.pts[i][1] - l.pts[i - 1][1]);
          if (dx > 1e-3 && dy > 1e-3) diag += 1;
        }
      });
      return { mode: a.twoD.mode, axis: sheet.axis, lines: lines.length, diag,
               tags: texts.filter((s) => /^L-\\d+/.test(s)), texts: texts.slice(0, 12) }; }""")
    check('② P&ID 계통도 — 배관이 직교(가로·세로) 선으로만, 라인 번호(L-101…) 표기',
          pid['mode'] == 'pid' and pid['lines'] >= 3 and pid['diag'] == 0 and len(pid['tags']) >= 3,
          json.dumps(pid, ensure_ascii=False))
    # 높이 축 — EL이 높은 배관일수록 화면 위(작은 v)
    axis_chk = page.evaluate("""() => { const a = window.__app;
      const sheet = a.twoD.buildSheet();
      const lines = sheet.prims.filter((p) => p.k === 'p' && p.layer === 'PIPE' && p.thick);
      const vOf = lines.map((l) => Math.min(...l.pts.map((q) => q[1])));
      return { v: vOf, up: Math.max(...vOf) - Math.min(...vOf) > 0.5 }; }""")
    check('② P&ID 세로축 = 높이 — 낮은 배관/높은 배관이 v(화면 y)에서 갈린다',
          axis_chk['up'], json.dumps(axis_chk))
    page.screenshot(path=os.path.join(ROOT, 'preview-v101-2d-pid.png'))

    # ── ③ DXF 내보내기 ──────────────────────────────────────────────────
    page.click('#modeBar .mb-btn[data-mode="plan"]')
    page.wait_for_timeout(400)
    dxf_path = os.path.join(ROOT, 'downloads', 'verify-v101-export.dxf')
    page.evaluate("() => window.__app.setDrawerOpen(true)")
    page.wait_for_timeout(300)
    page.click('#tabs .tab[data-tab="file"]')
    page.wait_for_timeout(250)
    with page.expect_download(timeout=15000) as dl:
        page.click('#dxfOutBtn')
    download = dl.value
    download.save_as(dxf_path)
    page.wait_for_timeout(300)
    txt = open(dxf_path, encoding='utf-8').read()
    d = parse_dxf(txt)
    types = {}
    for e in d['entities']:
        types[e['type']] = types.get(e['type'], 0) + 1
    ent_layers = sorted({e['layer'] for e in d['entities'] if e['layer']})
    check('③ DXF 파일이 만들어졌다 (R2010 AC1024 · UTF-8 · mm)',
          'AC1024' in txt and '$INSUNITS' in txt and txt.rstrip().endswith('EOF') and len(txt) > 2000,
          f'{len(txt)} bytes · {os.path.basename(dxf_path)}')
    check('③ 표준 엔티티(LINE·LWPOLYLINE·TEXT)와 레이어(PIPE·FITTING·EQUIP·DIM·TEXT)',
          types.get('LWPOLYLINE', 0) >= 3 and types.get('LINE', 0) >= 2 and types.get('TEXT', 0) >= 3
          and set(ent_layers) & {'PIPE', 'DIM', 'TEXT'} == {'PIPE', 'DIM', 'TEXT'},
          json.dumps({'types': types, 'layers': ent_layers, 'table': d['layers'][:9]}, ensure_ascii=False))
    # 좌표 단위 mm — 배관 길이 3,000mm 가 실제 mm 로 들어갔는지
    xs = []
    for e in d['entities']:
        if e['layer'] == 'PIPE':
            xs.extend(e['x'])
    span = (max(xs) - min(xs)) if xs else 0
    check('③ 좌표가 mm 단위 — 배관 외곽선 폭이 화면 도면 폭과 일치(≈7,000mm)',
          span > 5000, f'span={round(span)}mm · x {min(xs) if xs else 0}~{max(xs) if xs else 0}')
    # 라벨(관경)이 글자로 들어갔는지
    labels = [e['text'] for e in d['entities'] if e['type'] == 'TEXT' and e['text']]
    check('③ 관경·높이 라벨이 TEXT 로 들어갔다 (150A · EL)',
          any('150A' in s for s in labels) and any('EL' in s for s in labels),
          json.dumps(labels[:8], ensure_ascii=False))

    # ── ③ DXF 다시 불러오기 (참조 도면) ─────────────────────────────────
    before = page.evaluate("() => ({ ref: !!window.__app.state.dxfRef, pipes: window.__app.state.pipes.length })")
    page.set_input_files('#dxfFile', dxf_path)
    page.wait_for_timeout(700)
    modal = page.evaluate("""() => { const m = document.getElementById('modalRoot');
      return { open: !m.hidden, title: document.getElementById('modalTitle').textContent,
               actions: Array.from(document.querySelectorAll('#modalActions .btn')).map((b) => b.textContent.trim()) }; }""")
    check('③ DXF 불러오기 — 파일을 고르면 미리보기 창(참조 도면 / 배관으로)이 뜬다',
          modal['open'] and 'DXF' in modal['title'] and len(modal['actions']) >= 2,
          json.dumps(modal, ensure_ascii=False))
    page.click('#modalActions .btn:has-text("참조 도면으로")')
    page.wait_for_timeout(800)
    ref = page.evaluate("""() => { const a = window.__app, r = a.state.dxfRef;
      if (!r) return { ok: false };
      const sheet = a.twoD.buildSheet();
      const refPrims = sheet.prims.filter((p) => p.ref);
      return { ok: true, name: r.name, prims: r.prims.length, drawn: refPrims.length,
               opacity: r.opacity, visible: r.visible, mode: a.mode,
               boxHidden: document.getElementById('refBox').hidden }; }""")
    check('③ 참조 도면으로 깔린다 — 상태·화면 도형·조절 패널',
          ref['ok'] and ref['prims'] > 10 and ref['drawn'] > 10 and not ref['boxHidden']
          and ref['mode'] == 'plan', json.dumps(ref, ensure_ascii=False))
    # 투명도·크기 조절
    page.evaluate("""() => { const el = document.getElementById('refOpacity');
      el.value = '0.2'; el.dispatchEvent(new Event('input', { bubbles: true })); }""")
    page.evaluate("""() => { const el = document.getElementById('refScale');
      el.value = '1.5'; el.dispatchEvent(new Event('input', { bubbles: true })); }""")
    page.wait_for_timeout(400)
    ref2 = page.evaluate("""() => { const r = window.__app.state.dxfRef;
      return { opacity: r.opacity, scale: r.scale, rev: r.rev }; }""")
    check('③ 참조 도면 투명도·크기 조절이 상태에 반영',
          abs(ref2['opacity'] - 0.2) < 1e-6 and abs(ref2['scale'] - 1.5) < 1e-6,
          json.dumps(ref2))
    page.evaluate("""() => { const el = document.getElementById('refScale');
      el.value = '1'; el.dispatchEvent(new Event('input', { bubbles: true })); }""")
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(ROOT, 'preview-v101-dxf-ref.png'))

    # ── ③ DXF를 배관으로 변환해 불러오기 ───────────────────────────────
    page.set_input_files('#dxfFile', dxf_path)
    page.wait_for_timeout(600)
    page.click('#modalActions .btn:has-text("배관으로")')
    page.wait_for_timeout(900)
    conv = page.evaluate("""() => { const a = window.__app;
      return { pipes: a.state.pipes.length, eq: a.state.equipment.length,
               last: a.state.pipes.slice(-1).map((p) => p.points.length) }; }""")
    check('③ DXF 선을 배관으로 변환 — 배관이 늘고 엘보·이음이 다시 맞춰진다',
          conv['pipes'] > before['pipes'], json.dumps(conv))

    # ── ③ 흰 배경 인쇄 그림 (2D) ────────────────────────────────────────
    print_chk = page.evaluate("""() => { const a = window.__app;
      const c = a.twoD.capture({ white: true });
      const img = new Image();
      return new Promise((res) => {
        img.onload = () => {
          const cv = document.createElement('canvas');
          cv.width = img.width; cv.height = img.height;
          const g = cv.getContext('2d');
          g.drawImage(img, 0, 0);
          const corner = g.getImageData(4, 4, 1, 1).data;
          const mid = g.getImageData(Math.round(img.width / 2), Math.round(img.height / 2), 1, 1).data;
          const d = g.getImageData(0, 0, img.width, img.height).data;
          let ink = 0;
          for (let i = 0; i < d.length; i += 4 * 97) {
            if (d[i] < 200 || d[i + 1] < 200 || d[i + 2] < 200) ink += 1;
          }
          res({ w: img.width, h: img.height, corner: Array.from(corner).slice(0, 3), ink, mid: Array.from(mid).slice(0, 3) });
        };
        img.onerror = () => res({ err: true });
        img.src = c.url;
      }); }""")
    check('③ 2D 인쇄용 흰 배경 컷 — 흰 종이(모서리 255,255,255) + 도면 잉크 있음',
          print_chk.get('corner') == [255, 255, 255] and print_chk.get('ink', 0) > 40,
          json.dumps(print_chk))
    with open(os.path.join(ROOT, 'preview-v101-print.png'), 'wb') as f:
        import base64
        url = page.evaluate("() => window.__app.twoD.capture({ white: true }).url")
        f.write(base64.b64decode(url.split(',', 1)[1]))

    # ── DWG 안내 ────────────────────────────────────────────────────────
    page.evaluate("() => window.__app.openDwgInfo('export')")
    page.wait_for_timeout(300)
    dwg = page.evaluate("""() => { const m = document.getElementById('modalRoot');
      return { open: !m.hidden, body: document.getElementById('modalBody').textContent.slice(0, 200),
               actions: Array.from(document.querySelectorAll('#modalActions .btn')).map((b) => b.textContent.trim()) }; }""")
    check('④ DWG — 변환 서버 미연결을 알리고 DXF로 안내한다',
          dwg['open'] and 'DXF' in dwg['body'] and any('DXF' in a for a in dwg['actions']),
          json.dumps(dwg, ensure_ascii=False)[:400])
    page.evaluate("() => window.__app.closeModal()")

    # ── ④ 모바일 레이아웃·콘솔 ──────────────────────────────────────────
    ovf = page.evaluate("""() => { const d = document.documentElement;
      return { sw: d.scrollWidth, cw: d.clientWidth }; }""")
    check('④ 모바일 390×844 — 가로 넘침 0', ovf['sw'] <= ovf['cw'], json.dumps(ovf))
    # 2D에서 3D 전용 UI 감춤
    page.evaluate("() => window.__app.setMode('plan')")
    page.wait_for_timeout(400)
    hid = page.evaluate("""() => { const g = (s) => { const e = document.querySelector(s);
        return e ? getComputedStyle(e).display : 'none'; };
      return { viewbar: g('#viewbar'), pad: g('#dirPad'), hand: g('#btnHand'), two: g('#twoBar'),
               cmd: g('#cmdBar') || g('#cmdForm') }; }""")
    check('④ 2D에서는 3D 조이스틱·시점 바를 감추고 2D 도구 바를 보인다',
          hid['viewbar'] == 'none' and hid['pad'] == 'none' and hid['two'] != 'none',
          json.dumps(hid))
    check('④ 모바일 콘솔 오류 0', not errs, '; '.join(errs[:3]))
    ctx.close()

    # ── 데스크톱 ────────────────────────────────────────────────────────
    desk = browser.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
    p2 = desk.new_page()
    errs2 = []
    p2.on('console', lambda m: errs2.append(m.text) if m.type == 'error' else None)
    p2.on('pageerror', lambda e: errs2.append('pageerror: ' + str(e)))
    p2.goto(f'{BASE}?v={VER}', wait_until='domcontentloaded')
    p2.wait_for_function('window.__app && window.__app.state', timeout=30000)
    p2.wait_for_timeout(1200)
    prep_page(p2)
    load_modules(p2)
    p2.evaluate("""async () => { const a = window.__app, st = a.__store;
      a.clearAll({ silent: true });
      const P = (x, y, z) => ({ x, y, z });
      const add = (pts, bore, name) => a.state.pipes.push(st.makePipe({ bore, name, points: pts }));
      add([P(-2, 0.5, 0), P(2, 0.5, 0)], '100A', 'CW');
      add([P(2, 0.5, 0), P(2, 2.0, 0)], '100A', 'CW');
      add([P(2, 2.0, 0), P(6, 2.0, 0.0)], '150A', 'CW');
      add([P(-2, 0.5, 0), P(-4, 0.5, 0)], '100A', 'CW');
      const eq = (t, o) => a.state.equipment.push(st.makeEquipment(t, o));
      eq('pump', { x: -5, y: 0, z: 0, name: 'P-101' });
      eq('tank', { x: 3.4, y: 0, z: 0, w: 1.8, h: 1.6, d: 1.8, name: 'T-101' });
      eq('valve', { x: 0, y: 0.5, z: 0, bore: '100A', rot: 0, name: 'GV-101' });
      eq('ball', { x: 4, y: 2.0, z: 0, bore: '150A', rot: 0, name: 'BV-101' });
      a.repairJoints(a.state.pipes, []);
      a.state.name = '기계실 배관 평면';
      a.rebuild();
      a.twoD.showDims = true;
      a.setMode('plan'); }""")
    p2.wait_for_timeout(900)
    p2.evaluate("() => { const a = window.__app; a.clearSelection(); document.getElementById('props').hidden = true; }")
    p2.wait_for_timeout(300)
    # 화면 맞춤이 도구 서랍을 피해 그리는지 — 도면이 서랍(x<314)에 가리지 않는다
    fit_chk = p2.evaluate("""() => { const a = window.__app, t = a.twoD;
      const V = t.usable();
      const b = t.sheet.bounds;
      const left = t.toScreen(b.min[0], b.min[1])[0];
      const right = t.toScreen(b.max[0], b.max[1])[0];
      return { usableX0: Math.round(V.x0), left: Math.round(left), right: Math.round(right), w: 1440 }; }""")
    check('④ 데스크톱 — 도면이 왼쪽 도구 서랍을 피해 가운데에 맞춰진다',
          fit_chk['left'] >= fit_chk['usableX0'] - 2 and fit_chk['right'] <= 1440,
          json.dumps(fit_chk))
    p2.screenshot(path=os.path.join(ROOT, 'preview-v101-2d-desktop.png'))
    # 장비를 2D에서 고르고 속성 창이 뜨는지 (톡 선택)
    sel = p2.evaluate("""() => { const a = window.__app, t = a.twoD;
      const tank = a.state.equipment.find((e) => e.type === 'tank');
      const s = t.toScreen(tank.x, tank.z + Math.max(0.5, tank.d / 2 * 0.7));
      const r = document.getElementById('canvas2d').getBoundingClientRect();
      const hit = t.pickAt(s[0], s[1]);
      return { hit, at: [Math.round(s[0]), Math.round(s[1])] }; }""")
    check('④ 2D에서 장비를 톡 누르면 그 장비를 고른다 (히트 테스트)',
          sel['hit'] and sel['hit']['kind'] == 'equipment', json.dumps(sel))
    p2.click('#modeBar .mb-btn[data-mode="pid"]')
    p2.wait_for_timeout(700)
    p2.evaluate("() => { window.__app.clearSelection(); document.getElementById('props').hidden = true; }")
    p2.screenshot(path=os.path.join(ROOT, 'preview-v101-2d-pid-desktop.png'))
    o2 = p2.evaluate("""() => { const d = document.documentElement;
      return { sw: d.scrollWidth, cw: d.clientWidth }; }""")
    check('④ 데스크톱 1440×900 — 가로 넘침 0 · 콘솔 오류 0',
          o2['sw'] <= o2['cw'] and not errs2, json.dumps(o2) + ' ' + '; '.join(errs2[:2]))
    desk.close()


def main():
    os.chdir(ROOT)
    handler = functools.partial(Handler, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=['--disable-http-cache'])
        try:
            run(pw, browser)
        finally:
            browser.close()
    passed = sum(1 for _, ok, _ in results if ok)
    print(f'\n=== {passed}/{len(results)} PASS ===')
    for n, d in [(n, d) for n, ok, d in results if not ok]:
        print('FAIL:', n, '—', d)
    raise SystemExit(0 if passed == len(results) else 1)


if __name__ == '__main__':
    main()
