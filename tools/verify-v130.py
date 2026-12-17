#!/usr/bin/env python3
"""이지배관 v130(v1.0.41) 검증 — 부속·장비도 배관과 **똑같은 색상 UI**(기본 + 7색 칩 + 직접 고르기).

사용자 제보 (2026-12-17 밤):
  · "파이프 기본 색상선택이랑 엘보 색상 선택이랑 왜 달라?"
  · "엘보 뿐만 아니라 밸브 장비 등 모두 배관 색상 선택이랑 똑같이 해줘"

  · ① 배관·부속·장비(EQUIP_TYPES 전 타입) 속성 창이 모두
       `🎨 색상 — 라인 구분` + [기본]+7색 칩 + 직접 고르기 로 뜬다(예전 `회전 · 색상` 없음)
  · ② 기본색이 파랑·빨강인 부속(버터플라이·Y스트레이너·펌프·헤더)도 [기본]이 켜지고 머리는 `재질색`
  · ③ 칩을 누르면 3D 색이 실제로 바뀌고(재질색·픽셀), [기본]을 누르면 재질색으로 돌아온다
  · ④ 밸브도 같은 칩으로 바뀐다
  · ⑤ 배관 색상 UI는 그대로(회귀)
  · ⑥ 직접 고르기(칩에 없는 색)도 부속에 먹는다
  · ⑦ 여러 개(배관+엘보+밸브)를 함께 골라도 같은 칩 · 한 번에 바뀐다
  · ⑧ 되돌리기(↩)로 색 변경 취소
  · ⑨ 390px 배치 — 칩 8개가 창 안에 한 줄로
  · ⑩ 데스크톱 1280px — 같은 UI
  · ⑪ 콘솔 오류 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v130.py
"""
import functools
import http.server
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8930
ROOT = '/workspace/projects/smile-piping-3d'
OUT = ROOT
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=130');
  const THREE = await import('three');
  a.__three = THREE;
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.__clear = () => {
    a.focusView = null;
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.lastDirV = null;
    a.undoStack = [];
    a.rebuild();
  };
  // 검증용 장면 — 왼쪽에 은색 배관, 오른쪽에 부속 하나 (스크린샷용)
  a.__sceneOne = (type) => {
    a.__clear();
    const S = a.__store;
    a.state.pipes.push(S.makePipe({ bore: '100A',
      points: [{ x: -2.2, y: 1.1, z: 0 }, { x: -0.6, y: 1.1, z: 0 }] }));
    const e = S.makeEquipment(type || 'elbow', { x: 0.9, y: 1.1, z: 0.2 });
    a.state.equipment.push(e);
    a.rebuild();
    a.camAnim = null;
    a.controls.target.set(0, 1.1, 0);
    a.camera.position.set(0.1, 1.9, 3.4);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
    return { pipe: a.state.pipes[0].id, equip: e.id, base: (S.EQUIP_TYPES[type || 'elbow'] || {}).color };
  };
  a.__spec = (kind, id) => {
    const s = kind === 'pipe' ? a.state.pipes.find((p) => p.id === id) : a.state.equipment.find((e) => e.id === id);
    return s ? { color: s.color === undefined ? null : s.color, type: s.type || 'pipe', kind: s.kind } : null;
  };
  a.__panel = () => {
    const body = document.getElementById('propBody');
    const secs = [...body.querySelectorAll('.prop-section')].map((e) => e.textContent.trim());
    const chips = [...body.querySelectorAll('.color-chip')].map((b) => ({
      col: b.dataset.col, on: b.classList.contains('on'), text: b.textContent.trim(),
    }));
    const now = body.querySelector('.color-now');
    const sel = a.getSelectedSpec();
    return {
      badge: document.getElementById('propBadge').textContent.trim(),
      open: !document.getElementById('props').hidden,
      selecting: sel ? (sel.type || 'pipe') : null,
      secs,
      chips,
      now: now ? now.textContent.trim() : null,
      colorInputs: body.querySelectorAll('input[type="color"]').length,
      direct: [...body.querySelectorAll('input[type="color"]')].some((i) => i.dataset.f === 'color' || i.dataset.pcol),
      hasColorSection: secs.some((s) => s.indexOf('🎨 색상 — 라인 구분') === 0),
      oldTurnColor: secs.some((s) => s.indexOf('회전 · 색상') === 0),
      multi: secs.some((s) => s.indexOf('🎨 고른') === 0),
      secIndex: secs.findIndex((s) => s.indexOf('🎨 색상 — 라인 구분') === 0),
    };
  };
  // 3D 재질에 실제로 들어간 색들
  a.__hexes = () => {
    const out = new Set();
    a.root.traverse((o) => {
      if (o.isMesh && o.material && o.material.color) out.add('#' + o.material.color.getHexString());
    });
    return [...out];
  };
  a.__pick = (kind, id) => { a.select(kind, id); return true; };
  a.__multi = (kind, id) => { a.toggleMulti(kind, id); return true; };
  a.__undo = () => { a.undo(); return true; };
  return true;
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def near(hexa, hexb, tol=14):
    """#rrggbb 둘이 채널마다 tol 이내인가(도장 재질은 살짝 밝아진다)."""
    if not hexa or not hexb:
        return False
    a = [int(hexa[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(hexb[i:i + 2], 16) for i in (1, 3, 5)]
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def has_near(hexes, target, tol=14):
    return any(near(h, target, tol) for h in hexes)


def mean_abs_diff(p1, p2, box=None):
    from PIL import Image, ImageChops
    a = Image.open(p1).convert('L')
    b = Image.open(p2).convert('L')
    if box:
        a = a.crop(box)
        b = b.crop(box)
    if a.size != b.size:
        return 255.0
    d = ImageChops.difference(a, b)
    px = list(d.getdata())
    return sum(px) / max(1, len(px))


def main():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{PORT}/index.html?v=130'

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'])
        errs = []

        def note_console(m, tag=''):
            if m.type != 'error':
                return
            txt = m.text
            if 'setPointerCapture' in txt or 'releasePointerCapture' in txt:
                return
            errs.append((tag + 'console.error: ' + txt)[:400])

        def note_error(e, tag=''):
            txt = str(e)
            if 'setPointerCapture' in txt or 'releasePointerCapture' in txt:
                return
            errs.append((tag + 'pageerror: ' + txt)[:400])

        def boot(width, height, mobile):
            pg = browser.new_page(viewport={'width': width, 'height': height}, device_scale_factor=1,
                                  is_mobile=mobile, has_touch=mobile)
            pg.on('pageerror', lambda e: note_error(e, f'[{width}px] '))
            pg.on('console', lambda m: note_console(m, f'[{width}px] '))
            pg.goto(url)
            pg.evaluate("() => { try { localStorage.setItem('smilePiping3d.companyAsked', '1');"
                        " localStorage.setItem('smilePiping3d.tutorialSeen', '1'); } catch (e) {} }")
            pg.reload()
            pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
            pg.wait_for_timeout(1600)
            pg.evaluate(SETUP)
            return pg

        def mk(pg):
            def scene(t):
                return pg.evaluate('(t) => window.__app.__sceneOne(t)', t)

            def pick(kind, ident):
                pg.evaluate('([k, id]) => window.__app.__pick(k, id)', [kind, ident])
                # 속성 창이 새로 열리면 350ms 동안 창 안 탭을 막는다(고스트 클릭 방지) — 사람처럼 기다린다
                pg.evaluate('() => { const a = window.__app; a.propsGuardUntil = 0; a.propsGhostUntil = 0; }')
                pg.evaluate(FRAME)
                pg.wait_for_timeout(90)

            def chip(col):
                pg.locator(f'.color-chip[data-col="{col}"]').click()
                pg.evaluate(FRAME)
                pg.wait_for_timeout(60)

            def panel():
                return pg.evaluate('() => window.__app.__panel()')

            def spec_of(kind, ident):
                return pg.evaluate('([k, id]) => window.__app.__spec(k, id)', [kind, ident])

            def hexes():
                return pg.evaluate('() => window.__app.__hexes()')

            return scene, pick, chip, panel, spec_of, hexes

        # ══════════════════════════════════════════════════════════════════
        # 모바일 390px — 전 타입 색상 UI 통일
        # ══════════════════════════════════════════════════════════════════
        page = boot(390, 844, True)
        scene, pick, chip, panel, spec_of, hexes = mk(page)
        types = page.evaluate('() => Object.keys(window.__app.__store.EQUIP_TYPES)')
        print(f'\n① 모바일 390px — 부속·장비 {len(types)}종 색상 UI 통일 검사')
        print('   ' + ', '.join(types))

        bad_ui, bad_default, bad_chip, bad_base, bad_pos = [], [], [], [], []
        for t in types:
            s = scene(t)
            pick('equipment', s['equip'])
            p = panel()
            sp = spec_of('equipment', s['equip'])
            # ①-1 UI 모양
            ui_ok = (p['open'] and p['hasColorSection'] and not p['oldTurnColor']
                     and len(p['chips']) == 8 and p['chips'][0]['text'] == '기본'
                     and p['colorInputs'] == 1 and p['direct'] and p['selecting'] == t)
            if not ui_ok:
                bad_ui.append((t, p['open'], p['selecting'], len(p['chips']), p['colorInputs'], p['oldTurnColor']))
            # ①-2 색상 칸이 창 위쪽(메모 바로 아래)에 — 스크롤 안 해도 보이게
            if not (0 <= p['secIndex'] <= 4):
                bad_pos.append((t, p['secIndex'], p['secs'][:6]))
            # ①-3 처음엔 [기본]이 켜지고 머리는 '재질색'
            def_ok = (p['chips'][0]['on'] and p['now'] == '재질색'
                      and all(not c['on'] for c in p['chips'][1:]))
            if not def_ok:
                bad_default.append((t, p['now'], [c['col'] for c in p['chips'] if c['on']], s['base'], sp['color']))
            # ①-4 파랑 칩 → spec.color = #3b82f6 · 머리·칩 표시
            chip('#3b82f6')
            p2 = panel()
            sp2 = spec_of('equipment', s['equip'])
            chips2 = {c['col']: c['on'] for c in p2['chips']}
            if not (sp2['color'] and sp2['color'].lower() == '#3b82f6' and chips2.get('#3b82f6')
                    and not chips2.get('') and p2['now'] == '#3b82f6'):
                bad_chip.append((t, sp2['color'], p2['now'], [c['col'] for c in p2['chips'] if c['on']]))
            # ①-5 [기본] → 재질색 복귀
            chip('')
            p3 = panel()
            sp3 = spec_of('equipment', s['equip'])
            base = (s['base'] or '').lower()
            if not (sp3['color'] and sp3['color'].lower() == base and p3['now'] == '재질색' and p3['chips'][0]['on']):
                bad_base.append((t, sp3['color'], base, p3['now'], [c['col'] for c in p3['chips'] if c['on']]))

        check('①-1 전 타입 속성 창이 🎨 색상 — 라인 구분 + [기본]+7색 칩 + 직접 고르기',
              not bad_ui, f'{len(types)}종 · 문제 {len(bad_ui)}건' + (f' · {bad_ui[:2]}' if bad_ui else ''))
        check('①-2 전 타입 색상 칸이 위쪽(메모 바로 아래)에 있어 바로 보임',
              not bad_pos, f'문제 {len(bad_pos)}건' + (f' · {bad_pos[:2]}' if bad_pos else ''))
        check('①-3 전 타입 처음 상태 = [기본] 켜짐 · 머리 "재질색"',
              not bad_default, f'문제 {len(bad_default)}건' + (f' · {bad_default[:3]}' if bad_default else ''))
        check('①-4 전 타입 파랑 칩 → #3b82f6 · 칩·머리 표시 맞음',
              not bad_chip, f'문제 {len(bad_chip)}건' + (f' · {bad_chip[:2]}' if bad_chip else ''))
        check('①-5 전 타입 [기본] → EQUIP_TYPES 재질색 복귀 · 칩·머리 표시 맞음',
              not bad_base, f'문제 {len(bad_base)}건' + (f' · {bad_base[:3]}' if bad_base else ''))

        # ── ② 기본색이 도장색(파랑·빨강)인 부속도 [기본]이 기본 ───────────────
        print('\n② 기본색이 파랑·빨강인 부속 — 버터플라이·Y스트레이너·펌프·헤더')
        rows = []
        for t in ('bfly', 'yvalve', 'pump', 'header'):
            s = scene(t)
            pick('equipment', s['equip'])
            p = panel()
            rows.append((t, s['base'], p['now'], [c['col'] for c in p['chips'] if c['on']]))
        check('②-1 파랑·빨강 기본색 부속도 머리 "재질색" · [기본] 켜짐',
              all(r[2] == '재질색' and r[3] == [''] for r in rows),
              ' · '.join(f'{r[0]}={r[1]}→{r[2]}' for r in rows))

        # ── ③ 3D 색이 실제로 바뀐다 (픽셀 · 재질색) ─────────────────────────
        print('\n③ 엘보 — 칩·기본으로 3D 색이 실제로 바뀌는지')
        s = scene('elbow')
        pick('equipment', s['equip'])
        page.wait_for_timeout(350)
        box = page.evaluate("""() => { const p = document.getElementById('props').getBoundingClientRect();
          return { x: 0, y: 0, w: Math.round(window.innerWidth), h: Math.max(0, Math.round(p.top)) }; }""")
        crop = (0, 0, box['w'], box['h'])   # 3D 영역만 — 속성 창의 글자 변화는 뺄다
        page.screenshot(path=f'{OUT}/_v130-elbow-base.png')
        hexes0 = hexes()
        chip('#3b82f6')
        page.wait_for_timeout(350)
        page.screenshot(path=f'{OUT}/preview-v130-elbow-color.png')
        hexes1 = hexes()
        diff1 = mean_abs_diff(f'{OUT}/_v130-elbow-base.png', f'{OUT}/preview-v130-elbow-color.png', crop)
        chip('')
        page.wait_for_timeout(350)
        page.screenshot(path=f'{OUT}/_v130-elbow-back.png')
        hexes2 = hexes()
        sp = spec_of('equipment', s['equip'])
        check('③-1 엘보 파랑 — 3D 재질에 #3b82f6 계열이 들어감', has_near(hexes1, '#3b82f6'),
              ' '.join(h for h in hexes1 if near(h, '#3b82f6')) or str(hexes1[:6]))
        check('③-2 엘보 파랑 — 3D 화면 픽셀이 실제로 바뀜', diff1 > 1.0, f'3D 평균차 {diff1:.2f}')
        check('③-3 엘보 [기본] — 재질색으로 돌아오고 3D에 파랑이 남지 않음',
              near(sp['color'] or '', s['base'] or '') and has_near(hexes2, s['base'])
              and not has_near(hexes2, '#3b82f6'),
              f'{sp["color"]} · 재질색 {s["base"]} · 3D 파랑 남음={has_near(hexes2, "#3b82f6")} · '
              f'3D 되돌림차 {mean_abs_diff(f"{OUT}/_v130-elbow-base.png", f"{OUT}/_v130-elbow-back.png", crop):.2f}')

        seen = []
        for col in ('#ef4444', '#eab308', '#22c55e'):
            chip(col)
            seen.append((col, has_near(hexes(), col)))
        chip('')
        check('③-4 빨강·노랑·초록 칩도 3D에 그대로', all(v for _, v in seen),
              ' · '.join(f'{c}={"O" if v else "X"}' for c, v in seen))

        # ── ④ 밸브 — 같은 칩으로 색이 바뀐다 ────────────────────────────────
        print('\n④ 밸브(게이트·버터플라이)도 같은 칩으로')
        for t in ('valve', 'bfly'):
            vs = scene(t)
            pick('equipment', vs['equip'])
            before = page.screenshot(path=f'{OUT}/_v130-{t}-base.png')
            chip('#ef4444')
            vh = hexes()
            v1 = spec_of('equipment', vs['equip'])
            shot = f'{OUT}/preview-v130-{t}-color.png'
            page.wait_for_timeout(150)
            page.screenshot(path=shot)
            chip('')
            v2 = spec_of('equipment', vs['equip'])
            check(f'④-{t} 빨강 → 3D 반영 · [기본] → 재질색',
                  v1['color'] == '#ef4444' and has_near(vh, '#ef4444')
                  and near(v2['color'] or '', vs['base'] or ''),
                  f'{v1["color"]} → {v2["color"]} (기본 {vs["base"]}) · '
                  f'화면차 {mean_abs_diff(f"{OUT}/_v130-{t}-base.png", shot):.2f}')

        # ── ⑤ 배관 — 예전과 똑같은지(회귀) ──────────────────────────────────
        print('\n⑤ 배관 선택 — 색상 UI 그대로인지(회귀)')
        s = scene('elbow')
        pick('pipe', s['pipe'])
        pp = panel()
        check('⑤-1 배관도 🎨 색상 — 라인 구분 + [기본]+7색 + 직접 고르기',
              pp['open'] and pp['hasColorSection'] and len(pp['chips']) == 8
              and pp['colorInputs'] == 1 and pp['direct'] and pp['selecting'] == 'pipe',
              f'칩 {len(pp["chips"])} · 직접 {pp["direct"]}')
        chip('#3b82f6')
        page.wait_for_timeout(200)
        page.screenshot(path=f'{OUT}/preview-v130-pipe-color.png')
        p1 = spec_of('pipe', s['pipe'])
        chip('')
        p2 = spec_of('pipe', s['pipe'])
        check('⑤-2 배관 파랑 → #3b82f6 · [기본] → 색 없음(재질색)',
              p1['color'] == '#3b82f6' and p2['color'] is None,
              f'{p1["color"]} → {p2["color"]}')

        # ── ⑥ 직접 고르기 — 칩에 없는 색 ─────────────────────────────────────
        print('\n⑥ 직접 고르기 — 칩에 없는 색(#123456)을 골랐을 때')
        s = scene('elbow')
        pick('equipment', s['equip'])
        page.evaluate("""() => {
          const inp = document.querySelector('#propBody input[data-f="color"]');
          inp.value = '#123456';
          inp.dispatchEvent(new Event('input', { bubbles: true }));
        }""")
        page.evaluate(FRAME)
        d1 = spec_of('equipment', s['equip'])
        p6 = panel()
        check('⑥-1 직접 고르기 → 부속 색 #123456 · 칩 모두 꺼짐 · 머리도 #123456(다시 그리지 않고)',
              d1['color'] == '#123456' and all(not c['on'] for c in p6['chips']) and p6['now'] == '#123456',
              f'{d1["color"]} · 머리 {p6["now"]} · 켜진 칩 {[c["col"] for c in p6["chips"] if c["on"]]}')

        # ── ⑦ 여러 개 — 배관 + 엘보 + 밸브 한 번에 ───────────────────────────
        print('\n⑦ 여러 개(배관+엘보+밸브) 함께 고르기')
        m = page.evaluate("""() => {
          const a = window.__app;
          const s = a.__sceneOne('elbow');
          const S = a.__store;
          const v = S.makeEquipment('valve', { bore: '100A', x: 1.6, y: 1.1, z: 0.9 });
          a.state.equipment.push(v); a.rebuild();
          a.__multi('pipe', s.pipe);
          a.__multi('equipment', s.equip);
          a.__multi('equipment', v.id);
          a.propsGuardUntil = 0; a.propsGhostUntil = 0;
          return { pipe: s.pipe, elbow: s.equip, valve: v.id };
        }""")
        page.evaluate(FRAME)
        page.wait_for_timeout(120)
        pm = panel()
        check('⑦-1 함께 고르면 🎨 고른 3개 색 한 번에 + [기본]+7색 + 직접 고르기',
              pm['multi'] and len(pm['chips']) == 8 and pm['colorInputs'] == 1 and pm['direct'],
              f'칩 {len(pm["chips"])} · 직접 {pm["direct"]} · {[x for x in pm["secs"] if x.startswith("🎨")]}')
        check('⑦-2 처음엔 셋 다 재질색 — [기본] 켜짐 · 머리 "재질색"',
              pm['chips'][0]['on'] and pm['now'] == '재질색',
              f'머리 {pm["now"]} · 켜진 칩 {[c["col"] for c in pm["chips"] if c["on"]]}')
        chip('#22c55e')
        allspec = page.evaluate("""(m) => ['pipe', 'elbow', 'valve'].map((k) =>
          window.__app.__spec(k === 'pipe' ? 'pipe' : 'equipment', m[k]))""", m)
        pm2 = panel()
        check('⑦-3 초록 한 번 → 배관·엘보·밸브 셋 다 #22c55e · 머리·칩 맞음',
              all(x['color'] == '#22c55e' for x in allspec) and pm2['now'] == '#22c55e'
              and any(c['on'] and c['col'] == '#22c55e' for c in pm2['chips']),
              ' · '.join(str(x['color']) for x in allspec))
        chip('')
        backspec = page.evaluate("""(m) => ['pipe', 'elbow', 'valve'].map((k) =>
          window.__app.__spec(k === 'pipe' ? 'pipe' : 'equipment', m[k]))""", m)
        check('⑦-4 [기본] → 배관은 색 없음 · 부속은 재질색',
              backspec[0]['color'] is None and backspec[1]['color'] and backspec[2]['color'],
              ' · '.join(str(x['color']) for x in backspec))

        # ── ⑧ 되돌리기 ─────────────────────────────────────────────────────
        print('\n⑧ 되돌리기 — 색 변경 취소')
        pick('equipment', m['valve'])
        chip('#a855f7')
        u1 = spec_of('equipment', m['valve'])
        page.evaluate('() => window.__app.__undo()')
        page.evaluate(FRAME)
        u2 = spec_of('equipment', m['valve'])
        check('⑧-1 색 바꾼 뒤 ↩ 되돌리기 → 원래 색으로', u1['color'] == '#a855f7' and u2['color'] != '#a855f7',
              f'{u1["color"]} → {u2["color"]}')

        # ── ⑨ 모바일 화면 배치 — 칩이 잘리지 않고 한 줄로 ────────────────────
        print('\n⑨ 390px 배치 — 색상 칸이 창 밖으로 넘치지 않는지')
        s = scene('elbow')
        pick('equipment', s['equip'])
        lay = page.evaluate("""() => {
          const body = document.getElementById('propBody');
          const panel = document.getElementById('props').getBoundingClientRect();
          body.scrollTop = 0;
          const chips = [...body.querySelectorAll('.color-chip')].map((c) => c.getBoundingClientRect());
          const sec = [...body.querySelectorAll('.prop-section')].find((e) => e.textContent.indexOf('🎨 색상') === 0);
          return {
            panel: { l: panel.left, r: panel.right, w: panel.width, t: panel.top, b: panel.bottom },
            rows: new Set(chips.map((r) => Math.round(r.top))).size,
            over: chips.filter((r) => r.left < panel.left - 0.5 || r.right > panel.right + 0.5).length,
            inView: chips.filter((r) => r.top >= panel.top - 0.5 && r.bottom <= panel.bottom + 0.5).length,
            chipRel: chips.length ? Math.round(chips[0].top - panel.top) : -1,
            secVisible: !!sec && sec.getBoundingClientRect().height > 0,
            vw: window.innerWidth,
          };
        }""")
        check('⑨-1 390px — 색 칩 8개가 창 안 한 줄로(넘침 없음) · 색상 칸이 창 높이 1.5배 안',
              lay['over'] == 0 and lay['rows'] == 1 and lay['secVisible'] and lay['vw'] == 390
              and 0 <= lay['chipRel'] <= lay['panel']['b'] - lay['panel']['t'],
              f'넘침 {lay["over"]} · 줄 {lay["rows"]} · 칸 위치 {lay["chipRel"]}px '
              f'(창 {lay["panel"]["b"] - lay["panel"]["t"]:.0f}px) · 바로 보임 {lay["inView"]}/8')
        page.evaluate('() => window.__app.focusSelectedInView()')
        page.evaluate(FRAME)

        page.close()

        # ══════════════════════════════════════════════════════════════════
        # 데스크톱 1280px — 같은 UI
        # ══════════════════════════════════════════════════════════════════
        print('\n⑩ 데스크톱 1280px — 배관·엘보·밸브·펌프·열교환기·탱크 색상 UI 같은지')
        dpage = boot(1280, 900, False)
        scene, pick, chip, panel, spec_of, hexes = mk(dpage)
        d_bad = []
        for t in ('elbow', 'valve', 'bfly', 'pump', 'hx', 'tank'):
            s2 = scene(t)
            pick('equipment', s2['equip'])
            p = panel()
            if not (p['open'] and p['hasColorSection'] and len(p['chips']) == 8 and p['colorInputs'] == 1
                    and p['direct'] and p['chips'][0]['on'] and p['now'] == '재질색' and p['selecting'] == t):
                d_bad.append((t, p['now'], len(p['chips']), p['selecting']))
        s2 = scene('elbow')
        pick('pipe', s2['pipe'])
        dp = panel()
        d_bad_pipe = not (dp['open'] and dp['hasColorSection'] and len(dp['chips']) == 8 and dp['colorInputs'] == 1)
        check('⑩-1 데스크톱에서도 부속·장비 색상 UI 동일', not d_bad, f'문제 {d_bad}')
        check('⑩-2 데스크톱 배관 색상 UI 그대로', not d_bad_pipe, f'칩 {len(dp["chips"])}')

        s2 = scene('elbow')
        pick('equipment', s2['equip'])
        chip('#3b82f6')
        page_w = dpage
        page_w.wait_for_timeout(250)
        page_w.screenshot(path=f'{OUT}/preview-v130-elbow-color-desktop.png')
        pick('pipe', s2['pipe'])
        page_w.wait_for_timeout(250)
        page_w.screenshot(path=f'{OUT}/preview-v130-pipe-color-desktop.png')
        dpage.close()

        check('⑪ 콘솔 오류 0 (모바일·데스크톱)', not errs, ' / '.join(errs[:3]))

    httpd.shutdown()
    ok = sum(1 for _, o, _ in results if o)
    print(f'\n결과 {ok}/{len(results)} PASS')
    if ok != len(results):
        print('실패:')
        for n, o, d in results:
            if not o:
                print('  FAIL ' + n + (f' — {d}' if d else ''))
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
