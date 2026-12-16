#!/usr/bin/env python3
"""이지배관 v121 검증 — 배관 집중 보기(부분 수정): 라인 격리 · 주변만 보기 · 고른 것만 보기.

사용자 요청(2026-12-16):
  "한배관을 선택해서 이 배관만 수정하고싶을때 다른배관들은 안보이게 … 배관이 길면 보이는 부분을
   선택할 수 있으면 좋겠어 … 부분 수정을 하고싶으면 그 부분만 선택해서 다른부분은 안보이고
   수정할 부분만 집중해서 수정할 수 있게"

검증:
  ① 👁️ 이 배관만 보기 — 이어진 한 가닥(연결 판정 10mm)만 보이고, 다른 라인은 3D 에서 숨김 +
     레이캐스트·터치 픽에서 제외(숨긴 배관을 찍어도 안 골라짐). state·목록은 그대로.
  ② 🔍 주변만 보기 — 선택(밸브) 중심 연결 그래프 ±2칸만. 배너 [-1칸] [+1칸] 으로 0칸..전체.
     긴 다단 배관(8구간 폴리라인)은 탭한 구간 중심으로 일부 구간만 보이고 나머지 구간은 숨김·픽 제외.
  ③ ☑️ 여러 개 선택 → 👁️ 고른 것만 보기 — 고른 것들만 남고 나머지(같은 라인 앞뒤 포함)는 숨김.
  ④ 집중 보기 중 새로 그린 배관·새 부속은 자동으로 보이는 목록에 더해진다(사라지지 않음).
  ⑤ 전체 보기 — 숨겼던 배관·장비가 모두 다시 보이고 3D 탭으로 고를 수 있다.
  ⑥ 저장/불러오기·Undo 와 충돌 없음 · 2D 모드에서는 배너 숨김.
  ⑦ 파일·버전 — v121 · 1.0.32 · versionCode 34 · ?v=121 · download.html · APK/AAB
  ⑧ 모바일 390×844 — 배너·버튼이 넘치거나 겹치지 않음
  ⑨ 콘솔 오류 0

로컬:
  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v121.py
"""
import functools
import http.server
import json
import os
import re
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8897
ROOT = '/workspace/projects/smile-piping-3d'
OUT = '/workspace/shots-v121'
os.makedirs(OUT, exist_ok=True)
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=121');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }
  a.__clear = () => {
    a.focusView = null;
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.pending = null; a.diag45 = false; a.diagMode = 'up';
    a.lastDirV = null; a.cmdCursor = { x: 0, y: 0.5, z: 0 };
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0; a.cmdBore = '100A';
    a.setCmdConn('none', true);
    a.rebuild();
  };
  a.__cam = (p, t) => {
    a.camAnim = null;
    a.camera.position.set(p[0], p[1], p[2]);
    a.controls.target.set(t[0], t[1], t[2]);
    a.camera.lookAt(a.controls.target);
    a.controls.update();
  };
  a.__proj = (pt) => {
    const v = new a.__three.Vector3(pt.x, pt.y, pt.z).project(a.camera);
    const r = a.renderer.domElement.getBoundingClientRect();
    const x = r.left + (v.x * 0.5 + 0.5) * r.width;
    const y = r.top + (-v.y * 0.5 + 0.5) * r.height;
    const el = document.elementFromPoint(x, y);
    return { x, y, z: v.z, canvas: !!el && el.id === 'scene', top: el ? (el.id || el.className || el.tagName) : null };
  };
  // 카메라에서 그 점으로 광선을 쏴 firstPickHit(숨긴 것은 빠짐) 결과를 본다
  a.__hitAt = (pt) => {
    const T = a.__three;
    const rc = new T.Raycaster();
    const cam = a.camera.position.clone();
    const dir = new T.Vector3(pt.x - cam.x, pt.y - cam.y, pt.z - cam.z).normalize();
    rc.set(cam, dir); rc.near = 0; rc.far = 400;
    const hit = a.firstPickHit(rc);
    return hit ? { kind: hit.kind, id: hit.id } : null;
  };
  // 지금 화면에 보이는(또는 숨은) 배관·장비 목록 — root.children 의 visible 기준
  a.__vis = () => {
    const out = { eq: [], pipes: [], hiddenEq: [], hiddenPipes: [], segs: {} };
    a.root.children.forEach((ch) => {
      const pk = ch.userData && ch.userData.pick; if (!pk) return;
      if (pk.kind === 'equipment') (ch.visible ? out.eq : out.hiddenEq).push(pk.id);
      else {
        if (ch.visible) {
          out.pipes.push(pk.id);
          const sv = [];
          ch.children.forEach((o) => { if (typeof o.userData.seg === 'number' && o.visible) sv.push(o.userData.seg); });
          out.segs[pk.id] = sv;
        } else out.hiddenPipes.push(pk.id);
      }
    });
    return out;
  };
  // 시나리오: ①긴 체인 라인(밸브 포함) ②독립 라인 A ③독립 직관 C ④긴 다단 배관 1개(폴리라인 8구간)
  a.__build = () => {
    a.__clear();
    a.cmdBore = '50A'; a.cmdMaterial = 'carbon'; a.setCmdConn('none', true);
    a.cmdCursor = { x: 0, y: 0.5, z: 0 }; a.lastDirV = null;
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0;
    a.runCommandLine('50a 오른쪽으로 2000 앞으로 1500 오른쪽으로 2000 게이트밸브 50a 앞으로 1500 오른쪽으로 2000');
    a.cmdCursor = { x: -2, y: 0.5, z: 5 }; a.lastDirV = null;
    a.runCommandLine('50a 오른쪽으로 1800 앞으로 1000');
    a.cmdCursor = { x: -2, y: 0.5, z: -4 }; a.lastDirV = null;
    a.runCommandLine('50a 오른쪽으로 2600');
    const pts = [];
    for (let i = 0; i <= 8; i += 1) pts.push({ x: i, y: 1.0, z: -7 + (i % 2) * 0.6 });
    const poly = a.__store.makePipe({ name: '긴 다단 배관', bore: '50A', points: pts });
    a.state.pipes.push(poly);
    a.camAnim = null;
    a.rebuild();
    a.camAnim = null;
    const pipes = a.state.pipes, eq = a.state.equipment;
    const valve = eq.find((e) => e.type === 'valve');
    return {
      chainPipes: pipes.slice(0, 5).map((p) => p.id),
      chainEq: eq.slice(0, 5).map((e) => e.id),
      lineAPipes: pipes.slice(5, 7).map((p) => p.id),
      lineAEq: eq.slice(5, 6).map((e) => e.id),
      lineCPipe: pipes[7].id,
      polyPipe: poly.id,
      valveId: valve ? valve.id : null,
      valvePos: valve ? { x: valve.x, y: valve.y, z: valve.z } : null,
      totalPipes: pipes.length, totalEq: eq.length,
    };
  };
  a.__mid = (spec) => ({ x: (spec.points[0].x + spec.points[spec.points.length - 1].x) / 2,
    y: (spec.points[0].y + spec.points[spec.points.length - 1].y) / 2,
    z: (spec.points[0].z + spec.points[spec.points.length - 1].z) / 2 });
  window.dispatchEvent(new Event('resize'));
  return true;
}
"""


def boot(pw, w=1100, h=800, dpr=1, mobile=False):
    b = pw.chromium.launch()
    if mobile:
        ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=3,
                            is_mobile=True, has_touch=True)
    else:
        ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=dpr)
    page = ctx.new_page()
    page.set_default_timeout(6000)
    errs = []
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    page.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
    page.goto(f'http://127.0.0.1:{PORT}/index.html?v=121', wait_until='networkidle')
    page.evaluate("()=>{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}")
    page.reload(wait_until='networkidle')
    page.wait_for_timeout(700)
    page.evaluate(SETUP)
    return b, page, errs


def tap_world(page, pt, w=1100, h=800):
    """화면 가운데로 카메라를 옮긴 뒤 그 3D 점을 실제 마우스로 톡 누른다."""
    page.evaluate("""(pt) => { const a = window.__app;
      a.__cam([pt.x, pt.y + 5, pt.z + 0.01], [pt.x, pt.y, pt.z]); }""", pt)
    page.wait_for_timeout(120)
    sp = page.evaluate("(pt) => window.__app.__proj(pt)", pt)
    assert sp['canvas'], f'3D 점이 UI에 가려져 있음: {sp}'
    page.mouse.click(sp['x'], sp['y'])
    page.wait_for_timeout(220)
    return sp


def main():
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b, page, errs = boot(pw)
        sc = page.evaluate("() => window.__app.__build()")
        chain = sc['chainPipes'] + sc['chainEq']
        others = sc['lineAPipes'] + sc['lineAEq'] + [sc['lineCPipe'], sc['polyPipe']]
        print(f"  시나리오: 체인 {len(sc['chainPipes'])}배관+{len(sc['chainEq'])}부속 · 독립 라인A {len(sc['lineAPipes'])}+{len(sc['lineAEq'])} · 라인C 1 · 폴리라인 1")

        # ── ① 이 배관만 보기 (라인 격리)
        print('\n# ① 👁️ 이 배관만 보기 (라인 격리)')
        p0 = page.evaluate("(id) => window.__app.state.pipes.find(p => p.id === id)", sc['chainPipes'][0])
        sp = tap_world(page, page.evaluate("(p) => window.__app.__mid(p)", p0))
        sel = page.evaluate("() => window.__app.selection")
        check('체인 첫 배관을 3D 탭으로 선택', sel and sel['kind'] == 'pipe' and sel['id'] == sc['chainPipes'][0], str(sel))
        acts = page.evaluate("() => [...document.querySelectorAll('#propBody [data-act]')].map(b => b.dataset.act)")
        check('속성 창에 [👁️ 이 배관만 보기]·[🔍 주변만 보기] 버튼', 'focusisolate' in acts and 'focusnear' in acts, str(acts[:6]))
        page.click('#propBody [data-act="focusisolate"]')
        page.wait_for_timeout(350)
        st = page.evaluate("""() => { const a = window.__app; return { f: a.focusView && { mode: a.focusView.mode, n: a.focusVisibleSpecCount() },
            vis: a.__vis(), info: document.querySelector('#focusInfo').textContent, barHidden: document.querySelector('#focusBar').hidden,
            minusHidden: document.querySelector('#focusMinus').hidden, plusHidden: document.querySelector('#focusPlus').hidden,
            nPipes: a.state.pipes.length, nEq: a.state.equipment.length,
            pipeList: document.querySelectorAll('#pipeList li').length, eqList: document.querySelectorAll('#eqList li').length }; }""")
        shown_eq = set(st['vis']['eq']); shown_pipes = set(st['vis']['pipes'])
        hidden_eq = set(st['vis']['hiddenEq']); hidden_pipes = set(st['vis']['hiddenPipes'])
        check('집중 보기 mode=isolate', st['f'] and st['f']['mode'] == 'isolate', str(st['f']))
        check('이어진 한 가닥(체인 10개)만 보임', shown_eq == set(sc['chainEq']) and shown_pipes == set(sc['chainPipes']),
              f"eq {len(shown_eq)} · pipes {len(shown_pipes)}")
        check('다른 라인(라인A·C·폴리라인)은 3D 에서 숨김', hidden_eq == set(sc['lineAEq']) and hidden_pipes == set(sc['lineAPipes'] + [sc['lineCPipe'], sc['polyPipe']]),
              f"hidden eq {len(hidden_eq)} · pipes {len(hidden_pipes)}")
        check('배너 표시 — N개만 보는 중(±칸 버튼 숨김)', (not st['barHidden']) and ('10개만 보는 중' in st['info']) and st['minusHidden'] and st['plusHidden'], st['info'])
        check('state·목록에는 그대로 유지(삭제 아님)', st['nPipes'] == sc['totalPipes'] and st['nEq'] == sc['totalEq'] and st['pipeList'] == sc['totalPipes'] and st['eqList'] == sc['totalEq'],
              f"pipes {st['nPipes']} eq {st['nEq']} list {st['pipeList']}/{st['eqList']}")

        # 레이캐스트 제외 — 카메라를 위에서 내려다보게 두고 숨긴 라인A·보이는 체인에 광선
        hit = page.evaluate("""(ids) => { const a = window.__app;
          const lp = a.state.pipes.find(p => p.id === ids.lineA);
          const cp = a.state.pipes.find(p => p.id === ids.chain);
          a.__cam([1.0, 14, 0.01], [1.0, 0.5, 0]);
          const lm = a.__mid(lp), cm = a.__mid(cp);
          return { hidden: a.__hitAt(lm), visible: a.__hitAt(cm), lm, cm }; }""",
                           {'lineA': sc['lineAPipes'][0], 'chain': sc['chainPipes'][0]})
        check('레이캐스트: 숨긴 라인A는 안 맞음', hit['hidden'] is None, str(hit['hidden']))
        check('레이캐스트: 보이는 체인 배관은 맞음', hit['visible'] and hit['visible']['id'] == sc['chainPipes'][0], str(hit['visible']))

        # 실제 마우스 탭으로 숨긴 배관을 찍어도 안 골라짐
        page.evaluate("() => { window.__app.clearSelection(); }")
        page.wait_for_timeout(150)
        sp_hidden = page.evaluate("""(ids) => { const a = window.__app;
          const lp = a.state.pipes.find(p => p.id === ids.lineA);
          const m = a.__mid(lp);
          a.__projCache = m;
          return a.__proj(m); }""", {'lineA': sc['lineAPipes'][0]})
        if sp_hidden['canvas']:
            page.mouse.click(sp_hidden['x'], sp_hidden['y'])
            page.wait_for_timeout(220)
        sel_after = page.evaluate("() => window.__app.selection")
        check('숨긴 라인A 자리를 탭해도 선택되지 않음', not (sel_after and sel_after['kind'] == 'pipe' and sel_after['id'] == sc['lineAPipes'][0]), str(sel_after))
        # 다시 체인 첫 배관을 탭 → 이번엔 보이므로 선택됨
        lp0 = page.evaluate("(id) => window.__app.state.pipes.find(p => p.id === id)", sc['chainPipes'][0])
        tap_world(page, page.evaluate("(p) => window.__app.__mid(p)", lp0))
        sel_chain = page.evaluate("() => window.__app.selection")
        check('보이는 체인 배관은 탭으로 선택됨', sel_chain and sel_chain['id'] == sc['chainPipes'][0], str(sel_chain))
        page.evaluate("""() => { const a = window.__app;
          a.camAnim = null; a.setView('iso', true); a.camAnim = null; }""")
        page.wait_for_timeout(450)
        page.screenshot(path=f'{OUT}/v121-01-isolate.png')

        # ── ② 주변만 보기 (±2칸) · ±1칸 조절
        print('\n# ② 🔍 주변만 보기 (±2칸) · [-1칸] [+1칸]')
        page.click('#focusClear')
        page.wait_for_timeout(300)
        cleared = page.evaluate("() => ({ f: window.__app.focusView, all: window.__app.root.children.every(c => c.visible), bar: document.querySelector('#focusBar').hidden })")
        check('전체 보기 → focus 해제·모두 보임·배너 숨김', cleared['f'] is None and cleared['all'] and cleared['bar'], str(cleared))
        # 속성 창이 열려 있으면 첫 탭은 창 닫기이므로(기존 동작) 비우고 새 대상를 탭한다
        page.evaluate("() => window.__app.clearSelection()")
        page.wait_for_timeout(150)

        vp = sc['valvePos']
        spv = tap_world(page, {'x': vp['x'], 'y': vp['y'] + 0.12, 'z': vp['z']})
        selv = page.evaluate("() => window.__app.selection")
        check('체인 밸브를 3D 탭으로 선택', selv and selv['kind'] == 'equipment' and selv['id'] == sc['valveId'], str(selv))
        page.click('#propBody [data-act="focusnear"]')
        page.wait_for_timeout(400)
        st2 = page.evaluate("""() => { const a = window.__app; return { f: a.focusView && { mode: a.focusView.mode, hops: a.focusView.hops, n: a.focusVisibleSpecCount() },
          vis: a.__vis(), info: document.querySelector('#focusInfo').textContent,
          minusHidden: document.querySelector('#focusMinus').hidden, plusHidden: document.querySelector('#focusPlus').hidden,
          minusDisabled: document.querySelector('#focusMinus').disabled }; }""")
        # 밸브(0) → 양옆 파이프(1) → 양옆 엘보·파이프(2): 모두 5개
        exp5_eq = {sc['chainEq'][1], sc['chainEq'][2], sc['chainEq'][3]}   # elbow2, valve, elbow3
        exp5_pipes = {sc['chainPipes'][2], sc['chainPipes'][3]}
        shown2_eq = set(st2['vis']['eq']); shown2_pipes = set(st2['vis']['pipes'])
        check('주변만 보기 mode=near · hops=2', st2['f'] and st2['f']['mode'] == 'near' and st2['f']['hops'] == 2, str(st2['f']))
        check('±2칸 — 밸브(0)·양옆 엘보(1..2)·양옆 배관 = 5개만', shown2_eq == exp5_eq and shown2_pipes == exp5_pipes,
              f"eq {len(shown2_eq)} pipes {len(shown2_pipes)}")
        check('다른 라인·먼 체인은 숨김', set(st2['vis']['hiddenEq']).issuperset(set(sc['lineAEq'])) and sc['polyPipe'] in st2['vis']['hiddenPipes'],
              f"hidden pipes {len(st2['vis']['hiddenPipes'])}")
        check('배너 — 5개만 보는 중 · 주변 ±2칸 · ±칸 버튼 보임', (not st2['minusHidden']) and (not st2['plusHidden']) and '5개만 보는 중' in st2['info'] and '±2칸' in st2['info'], st2['info'])
        page.screenshot(path=f'{OUT}/v121-02-near2.png')

        page.click('#focusPlus')
        page.wait_for_timeout(300)
        p1 = page.evaluate("() => ({ hops: window.__app.focusView && window.__app.focusView.hops, n: window.__app.focusVisibleSpecCount(), info: document.querySelector('#focusInfo').textContent })")
        check('[+1칸] → ±3칸 · 7개', p1['hops'] == 3 and p1['n'] == 7 and '±3칸' in p1['info'], str(p1))
        page.screenshot(path=f'{OUT}/v121-03-near3.png')
        page.click('#focusPlus')
        page.wait_for_timeout(300)
        p2 = page.evaluate("() => ({ hops: window.__app.focusView && window.__app.focusView.hops, n: window.__app.focusVisibleSpecCount() })")
        check('[+1칸] → ±4칸 · 9개', p2['hops'] == 4 and p2['n'] == 9, str(p2))
        page.click('#focusMinus'); page.wait_for_timeout(150)
        page.click('#focusMinus'); page.wait_for_timeout(300)
        m2 = page.evaluate("() => ({ hops: window.__app.focusView && window.__app.focusView.hops, n: window.__app.focusVisibleSpecCount() })")
        check('[-1칸]×2 → ±2칸 · 5개', m2['hops'] == 2 and m2['n'] == 5, str(m2))
        page.click('#focusMinus'); page.wait_for_timeout(250)
        m1 = page.evaluate("() => ({ hops: window.__app.focusView && window.__app.focusView.hops, n: window.__app.focusVisibleSpecCount() })")
        check('[-1칸] → ±1칸 · 3개(밸브+양옆 엘보)', m1['hops'] == 1 and m1['n'] == 3, str(m1))
        page.screenshot(path=f'{OUT}/v121-04-near1.png')
        page.click('#focusMinus'); page.wait_for_timeout(250)
        m0 = page.evaluate("() => ({ hops: window.__app.focusView && window.__app.focusView.hops, n: window.__app.focusVisibleSpecCount(), dis: document.querySelector('#focusMinus').disabled })")
        check('[-1칸] → ±0칸 · 1개(밸브만) · −1칸 비활성', m0['hops'] == 0 and m0['n'] == 1 and m0['dis'], str(m0))
        page.click('#focusPlus'); page.wait_for_timeout(200)
        page.click('#focusPlus'); page.wait_for_timeout(250)
        b2 = page.evaluate("() => ({ hops: window.__app.focusView && window.__app.focusView.hops, n: window.__app.focusVisibleSpecCount() })")
        check('[+1칸]×2 → 다시 ±2칸 · 5개', b2['hops'] == 2 and b2['n'] == 5, str(b2))
        # 최대까지 — 전체가 다 보이면 focus 해제(전체 보기)
        for _ in range(4):
            page.click('#focusPlus')
            page.wait_for_timeout(220)
        mx = page.evaluate("() => ({ f: window.__app.focusView, all: window.__app.root.children.every(c => c.visible), bar: document.querySelector('#focusBar').hidden })")
        check('최대 [+1칸] → 전체 보기로 복귀(모두 보임·배너 숨김)', mx['f'] is None and mx['all'] and mx['bar'], str(mx))

        # ── ②-b 긴 다단 배관(폴리라인 8구간) — 탭한 구간 중심 일부만 보기
        print('\n# ②-b 긴 다단 배관 — 탭한 구간 중심으로 부분만 보기')
        page.evaluate("() => window.__app.clearSelection()")
        page.wait_for_timeout(150)
        polypipe = page.evaluate("(id) => window.__app.state.pipes.find(p => p.id === id)", sc['polyPipe'])
        seg4 = {'x': (polypipe['points'][4]['x'] + polypipe['points'][5]['x']) / 2,
                'y': polypipe['points'][4]['y'],
                'z': (polypipe['points'][4]['z'] + polypipe['points'][5]['z']) / 2}
        tap_world(page, seg4)
        selp = page.evaluate("() => ({ sel: window.__app.selection, tap: window.__app.selTap && window.__app.selTap.point })")
        check('폴리라인 4번 구간을 3D 탭으로 선택(탭 자리 기록)', selp['sel'] and selp['sel']['id'] == sc['polyPipe'] and selp['tap'] is not None, str(selp['sel']))
        page.click('#propBody [data-act="focusnear"]')
        page.wait_for_timeout(350)
        stp = page.evaluate("() => { const a = window.__app; return { hops: a.focusView && a.focusView.hops, seeds: a.focusView && a.focusView.seeds, vis: a.__vis(), n: a.focusVisibleSpecCount(), info: document.querySelector('#focusInfo').textContent }; }")
        segs = stp['vis']['segs'].get(sc['polyPipe'], [])
        check('탭한 구간(4)이 중심 시드', stp['seeds'] == [f"p:{sc['polyPipe']}:4"], str(stp['seeds']))
        check('±2칸 — 2..6번 구간(5개)만 보이고 0,1,7번은 숨김', sorted(segs) == [2, 3, 4, 5, 6], str(segs))
        check('폴리라인 외 다른 라인 모두 숨김', len(stp['vis']['hiddenPipes']) == sc['totalPipes'] - 1 and len(stp['vis']['hiddenEq']) == sc['totalEq'],
              f"hidden pipes {len(stp['vis']['hiddenPipes'])} eq {len(stp['vis']['hiddenEq'])}")
        # 숨긴 구간(0~1: x 0..2)으로 광선 → 안 맞음, 보이는 구간(4: x 4..5)은 맞음
        hs = page.evaluate("""(ids) => { const a = window.__app;
          const p = a.state.pipes.find(q => q.id === ids.poly);
          a.__cam([4, 12, -7 + 0.01], [4, 1, -7]);
          return { hid: a.__hitAt({ x: 0.5, y: 1, z: p.points[0].z }),
                   vis: a.__hitAt({ x: (p.points[4].x + p.points[5].x) / 2, y: 1, z: p.points[4].z + (p.points[5].z - p.points[4].z) / 2 }) }; }""",
                          {'poly': sc['polyPipe']})
        check('긴 배관: 숨긴 구간은 레이캐스트 안 맞음 · 보이는 구간은 맞음', hs['hid'] is None and hs['vis'] and hs['vis']['id'] == sc['polyPipe'], str(hs))
        page.evaluate("""() => { const a = window.__app; a.camAnim = null; a.setView('iso', true); a.camAnim = null; }""")
        page.wait_for_timeout(450)
        page.screenshot(path=f'{OUT}/v121-05-polyline-part.png')

        # ── ③ 여러 개 선택 → 고른 것만 보기
        print('\n# ③ ☑️ 여러 개 선택 → 👁️ 고른 것만 보기')
        page.click('#focusClear')
        page.wait_for_timeout(250)
        page.evaluate("() => window.__app.clearSelection()")
        page.wait_for_timeout(150)
        lp0 = page.evaluate("(id) => window.__app.state.pipes.find(p => p.id === id)", sc['chainPipes'][0])
        tap_world(page, page.evaluate("(p) => window.__app.__mid(p)", lp0))
        page.click('#propBody [data-act="multitoggle"]')
        page.wait_for_timeout(200)
        tap_world(page, {'x': vp['x'], 'y': vp['y'] + 0.12, 'z': vp['z']})
        # 폴리라인의 보이는... 전체 보기 상태이므로 3번 구간을 톡
        seg3 = {'x': (polypipe['points'][3]['x'] + polypipe['points'][4]['x']) / 2,
                'y': polypipe['points'][3]['y'],
                'z': (polypipe['points'][3]['z'] + polypipe['points'][4]['z']) / 2}
        tap_world(page, seg3)
        nsel = page.evaluate("() => ({ n: window.__app.selectionList().length, list: window.__app.selectionList(), multi: window.__app.multiSel.length })")
        check('3개를 톡톡 골라 다중 선택됨', nsel['n'] == 3 and nsel['multi'] == 2, str(nsel['n']))
        acts3 = page.evaluate("() => [...new Set([...document.querySelectorAll('#propBody [data-act]')].map(b => b.dataset.act))]")
        check('[👁️ 고른 것만 보기] 버튼 보임', 'focuspicked' in acts3, str([a for a in acts3 if a.startswith('focus')]))
        page.click('#propBody [data-act="focuspicked"]')
        page.wait_for_timeout(400)
        st3 = page.evaluate("""() => { const a = window.__app; return { mode: a.focusView && a.focusView.mode, vis: a.__vis(), n: a.focusVisibleSpecCount(),
          info: document.querySelector('#focusInfo').textContent, minusHidden: document.querySelector('#focusMinus').hidden, plusHidden: document.querySelector('#focusPlus').hidden }; }""")
        want_pipes = {sc['chainPipes'][0], sc['polyPipe']}
        want_eq = {sc['valveId']}
        check('mode=picked · 고른 3개(체인 첫 배관·밸브·폴리라인)만 보임',
              st3['mode'] == 'picked' and set(st3['vis']['pipes']) == want_pipes and set(st3['vis']['eq']) == want_eq,
              f"pipes {st3['vis']['pipes']} eq {st3['vis']['eq']}")
        check('같은 라인 바로 옆 배관·엘보도 숨김', sc['chainPipes'][1] in st3['vis']['hiddenPipes'] and sc['chainEq'][0] in st3['vis']['hiddenEq'], '')
        check('배너 — 3개만 보는 중 · 고른 것만 · ±칸 버튼 숨김', '3개만 보는 중' in st3['info'] and '고른 것만' in st3['info'] and st3['minusHidden'] and st3['plusHidden'], st3['info'])
        page.screenshot(path=f'{OUT}/v121-06-picked.png')

        # ── ④ 집중 보기 중 새 배관·새 부속 자동 표시
        print('\n# ④ 집중 보기 중 새로 그린 배관·부속 자동 표시')
        add = page.evaluate("""() => { const a = window.__app;
          a.cmdCursor = { x: 6, y: 0.5, z: 6 }; a.lastDirV = null;
          a.runCommandLine('50a 오른쪽으로 1200');
          const np = a.state.pipes[a.state.pipes.length - 1];
          const ch = a.root.children.find(c => c.userData.pick && c.userData.pick.id === np.id);
          const pipeExtra = [...a.focusView.extra];
          a.addEquipment('valve');
          const nv = a.state.equipment[a.state.equipment.length - 1];
          const chv = a.root.children.find(c => c.userData.pick && c.userData.pick.id === nv.id);
          return { newPipe: np.id, pipeVisible: !!ch && ch.visible, newValve: nv.id, valveVisible: !!chv && chv.visible,
            pipeExtra, extra: [...a.focusView.extra], n: a.focusVisibleSpecCount(), info: document.querySelector('#focusInfo').textContent,
            vis: a.__vis() }; }""")
        check('집중 보기 중 새 배관이 자동으로 보이는 목록(extra)에 추가·표시', add['pipeVisible'] and f"p:{add['newPipe']}:0" in add['pipeExtra'], str(add['pipeExtra'][:4]))
        check('집중 보기 중 새 부속도 자동 표시', add['valveVisible'] and f"e:{add['newValve']}" in add['extra'], str(add['extra'][:4]))
        hid_n = len(add['vis']['hiddenPipes']) + len(add['vis']['hiddenEq'])
        check('배너 개수 증가(기존 숨김은 그대로 12개)', add['n'] == 5 and hid_n == 12, f"n={add['n']} hidden={hid_n}")
        page.screenshot(path=f'{OUT}/v121-07-newpipe.png')

        # Undo 해도 충돌 없음 (방금 추가한 밸브 되돌리기)
        page.evaluate("() => window.__app.undo()")
        page.wait_for_timeout(250)
        und = page.evaluate("""() => { const a = window.__app; return { errs: window.__errors.length,
          f: a.focusView && a.focusView.mode, n: a.focusVisibleSpecCount(),
          hasAny: a.root.children.every(c => !!c.userData.pick) }; }""")
        check('집중 보기 중 Undo — 오류 없음·집중 상태 유지', und['errs'] == 0 and und['f'] == 'picked' and und['n'] == 4, str(und))

        # ── ⑤ 전체 보기 복귀 — 모두 다시 보이고 3D 탭 가능
        print('\n# ⑤ 전체 보기 복귀')
        page.click('#focusClear')
        page.wait_for_timeout(300)
        cl = page.evaluate("""() => { const a = window.__app; return { f: a.focusView, all: a.root.children.every(c => c.visible), nPipes: a.state.pipes.length, nEq: a.state.equipment.length,
          allMesh: (() => { let ok = true; a.root.traverse(o => { if (o !== a.root && o.visible === false) ok = false; }); return ok; })(),
          bar: document.querySelector('#focusBar').hidden, vpClass: document.querySelector('#viewport').classList.contains('focus-on'),
          vis: a.__vis() }; }""")
        check('전체 보기 — focus 해제 · 모든 배관·장비·구간 보임 · 배너/클래스 해제', cl['f'] is None and cl['all'] and cl['allMesh'] and cl['bar'] and (not cl['vpClass']),
              f"pipes {len(cl['vis']['pipes'])} eq {len(cl['vis']['eq'])}")
        check('모든 배관·장비가 보임(누락 0)', len(cl['vis']['pipes']) == cl['nPipes'] and len(cl['vis']['eq']) == cl['nEq'] and cl['nPipes'] == sc['totalPipes'] + 1, f"{len(cl['vis']['pipes'])}/{cl['nPipes']} · {len(cl['vis']['eq'])}/{cl['nEq']}")
        page.evaluate("() => { window.__app.clearSelection(); }")
        page.wait_for_timeout(150)
        la = page.evaluate("(id) => window.__app.state.pipes.find(p => p.id === id)", sc['lineAPipes'][0])
        tap_world(page, page.evaluate("(p) => window.__app.__mid(p)", la))
        sl = page.evaluate("() => window.__app.selection")
        check('전체 보기 후 숨겼던 라인A 배관을 3D 탭으로 선택 가능', sl and sl['id'] == sc['lineAPipes'][0], str(sl))

        # ── ⑥ 저장·불러오기·2D 모드 충돌 없음
        print('\n# ⑥ 저장/불러오기·2D 모드 충돌 없음')
        page.evaluate("(id) => window.__app.select('pipe', id)", sc['chainPipes'][1])
        page.click('#propBody [data-act="focusnear"]')
        page.wait_for_timeout(300)
        pre = page.evaluate("() => ({ f: window.__app.focusView && window.__app.focusView.mode, json: JSON.stringify(window.__app.state).length })")
        page.evaluate("() => { window.__app.setMode('plan'); }")
        page.wait_for_timeout(300)
        m2d = page.evaluate("() => getComputedStyle(document.querySelector('#focusBar')).display")
        check('2D 모드에서는 집중 보기 배너 숨김(2D 는 전체 도면)', m2d == 'none', m2d)
        page.screenshot(path=f'{OUT}/v121-08-2d.png')
        page.evaluate("() => { window.__app.setMode('3d'); }")
        page.wait_for_timeout(250)
        vis3 = page.evaluate("() => ({ hidden: document.querySelector('#focusBar').hidden, bar: getComputedStyle(document.querySelector('#focusBar')).display, f: window.__app.focusView && window.__app.focusView.mode })")
        check('3D 로 돌아오면 집중 보기 상태 그대로', (not vis3['hidden']) and vis3['bar'] != 'none' and vis3['f'] == 'near', str(vis3))
        page.click('#focusClear')
        page.wait_for_timeout(250)
        # JSON 저장/불러오기 경로(내보내기 함수)가 집중 보기와 무관하게 동작
        js = page.evaluate("""() => { const a = window.__app;
          const before = a.state.pipes.length;
          const clone = JSON.parse(JSON.stringify(a.state));
          a.focusView = null; a.state = a.__store.normalizeState(clone); a.selection = null; a.rebuild();
          return { before, after: a.state.pipes.length, eq: a.state.equipment.length, bar: document.querySelector('#focusBar').hidden }; }""")
        check('state 직렬화·복원(저장/불러오기) 정상 — 배관 수 유지', js['before'] == js['after'] and js['eq'] == sc['totalEq'] and js['bar'], str(js))

        # ── ⑦ 파일·버전
        print('\n# ⑦ 파일·버전 — v121 · 1.0.32 · versionCode 34')
        vj = json.loads(page.request.get(f'http://127.0.0.1:{PORT}/version.json').text())
        check('version.json — webVersion v121', vj.get('webVersion') == 'v121', str(vj.get('webVersion')))
        check('version.json — versionName 1.0.32', vj.get('versionName') == '1.0.32', str(vj.get('versionName')))
        check('version.json — versionCode 34', vj.get('versionCode') == 34, str(vj.get('versionCode')))
        check('version.json — APK/AAB 경로 v1.0.32',
              vj.get('apk') == 'downloads/easypipe-v1.0.32.apk' and vj.get('aab') == 'downloads/easypipe-v1.0.32.aab',
              f"{vj.get('apk')} · {vj.get('aab')}")
        check('version.json — apkBytes·md5 있음',
              isinstance(vj.get('apkBytes'), int) and len(str(vj.get('apkMd5'))) == 32,
              f"{vj.get('apkBytes')} B · {vj.get('apkMd5')}")
        apk_path = os.path.join(ROOT, vj.get('apk', ''))
        aab_path = os.path.join(ROOT, vj.get('aab', ''))
        check('APK·AAB 파일 존재 + 크기 일치',
              os.path.exists(apk_path) and os.path.exists(aab_path) and os.path.getsize(apk_path) == vj.get('apkBytes')
              and os.path.getsize(aab_path) == vj.get('aabBytes'),
              f"apk {os.path.getsize(apk_path) if os.path.exists(apk_path) else 0} · aab {os.path.getsize(aab_path) if os.path.exists(aab_path) else 0}")
        idx = page.request.get(f'http://127.0.0.1:{PORT}/index.html').text()
        check('index.html — main.js?v=121', 'js/main.js?v=121' in idx, 'main.js')
        check('index.html — style.css?v=121', 'css/style.css?v=121' in idx, 'style.css')
        check('index.html — #focusBar 상태 바 마크업', 'id="focusBar"' in idx and 'id="focusMinus"' in idx and 'id="focusPlus"' in idx and 'id="focusClear"' in idx, 'focus bar')
        bad = []
        for f in ('main', 'builders', 'store', 'cmd', 'dxf', 'fusion', 'twod'):
            src = page.request.get(f'http://127.0.0.1:{PORT}/js/{f}.js').text()
            for v in set(re.findall(r'\?v=(\d+)', src)):
                if v != '121':
                    bad.append(f'{f}.js → v{v}')
        check('js — 모든 모듈 import 캐시버스터 ?v=121', not bad, json.dumps(bad[:5], ensure_ascii=False))
        dl = page.request.get(f'http://127.0.0.1:{PORT}/download.html').text()
        check('download.html — APK 직링크 easypipe-v1.0.32.apk', 'easypipe-v1.0.32.apk' in dl, 'APK 링크')
        check('download.html — 최신 v1.0.32 표기', '최신 v1.0.32' in dl, '메타 줄')
        gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
        check('build.gradle.kts — versionCode 34 · versionName 1.0.32', 'versionCode = 34' in gr and 'versionName = "1.0.32"' in gr, 'gradle')
        boot_js = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
        check('main.js — v121 집중 보기 코드 존재', 'startFocusView(mode)' in boot_js and 'raycastVisible(rc)' in boot_js and 'setFocusHops(delta)' in boot_js, 'js')
        bld = open(os.path.join(ROOT, 'js/builders.js'), encoding='utf-8').read()
        check('builders.js — 배관 구간(seg) 태그', 'userData.seg = segIdx' in bld and 'userData.segs = [i - 1, i]' in bld, 'builders')

        # 실패가 없는지 (여기까지 콘솔)
        real = [e for e in errs if 'favicon' not in e and 'Failed to load resource' not in e]
        check('데스크톱 콘솔 오류 0', len(real) == 0, '; '.join(real[:3]) if real else '없음')
        try:
            page.close()
            page.context.close()
        except Exception:
            pass

        # ── ⑧ 모바일 390×844
        print('\n# ⑧ 모바일 390×844 — 배너·버튼 배치')
        b2, mp, merrs = boot(pw, w=390, h=844, mobile=True)
        msc = mp.evaluate("() => window.__app.__build()")
        mvp = msc['valvePos']
        mp.evaluate("""(id) => { const a = window.__app; a.select('equipment', id); }""", msc['valveId'])
        mp.click('#propBody [data-act="focusnear"]')
        mp.wait_for_timeout(450)
        geom = mp.evaluate("""() => { const a = window.__app;
          const bar = document.querySelector('#focusBar'); const r = bar.getBoundingClientRect();
          const btns = ['#focusMinus', '#focusPlus', '#focusClear'].map(s => { const e = document.querySelector(s); const b = e.getBoundingClientRect(); return { id: s, l: Math.round(b.left), r: Math.round(b.right), w: Math.round(b.width), h: Math.round(b.height), vis: !e.hidden && b.width > 0 }; });
          const info = document.querySelector('#focusInfo').getBoundingClientRect();
          const vh = document.querySelector('#viewHud').getBoundingClientRect();
          const vp = document.querySelector('#viewport');
          const fbtns = [...document.querySelectorAll('#propBody [data-act^="focus"]')].map(e => { const b = e.getBoundingClientRect(); return { act: e.dataset.act, l: Math.round(b.left), r: Math.round(b.right), t: Math.round(b.top), h: Math.round(b.height) }; });
          return { bar: { l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom), h: Math.round(r.height) },
            btns, info: { l: Math.round(info.left), r: Math.round(info.right), t: Math.round(info.top) }, vhTop: Math.round(vh.top),
            vw: window.innerWidth, overflowX: vp.scrollWidth - vp.clientWidth, infoText: document.querySelector('#focusInfo').textContent,
            fbtns, props: (() => { const p = document.querySelector('#props'); const b = p.getBoundingClientRect(); return { l: Math.round(b.left), r: Math.round(b.right), w: Math.round(b.width) }; })() }; }""")
        check('모바일 — 배너가 화면 안(0..390)에 들어옴', geom['bar']['l'] >= 0 and geom['bar']['r'] <= geom['vw'], str(geom['bar']))
        check('모바일 — 배너 버튼 3개 모두 보임·겹침 없음(폭 ≥ 34px)',
              all(x['vis'] and x['w'] >= 34 for x in geom['btns']) and len({x['l'] // 10 for x in geom['btns']}) == 3, str(geom['btns']))
        check('모바일 — 배너가 상단 개수 칩(#viewHud)을 가리지 않음', geom['bar']['b'] <= geom['vhTop'], f"bar bottom {geom['bar']['b']} · viewHud top {geom['vhTop']}")
        check('모바일 — 속성 시트 안 집중 보기 버튼이 시트 폭 안에 있음', geom['fbtns'] and all(x['l'] >= 0 and x['r'] <= 390 for x in geom['fbtns']), str(geom['fbtns']))
        check('모바일 — 가로 넘침 없음', geom['overflowX'] <= 0, f"overflowX {geom['overflowX']}")
        mp.screenshot(path=f'{OUT}/v121-09-mobile-near.png')
        # 모바일 — 이 배관만 보기 화면
        mp.click('#focusClear')
        mp.wait_for_timeout(250)
        mp.evaluate("""(id) => { const a = window.__app; a.select('pipe', id); }""", msc['chainPipes'][0])
        mp.click('#propBody [data-act="focusisolate"]')
        mp.wait_for_timeout(350)
        mp.evaluate("() => { const a = window.__app; a.camAnim = null; a.setView('iso', true); a.camAnim = null; }")
        mp.wait_for_timeout(450)
        mst = mp.evaluate("() => ({ f: window.__app.focusView && window.__app.focusView.mode, vis: window.__app.__vis(), info: document.querySelector('#focusInfo').textContent })")
        check('모바일 — 이 배관만 보기 동작(체인 10개만)', mst['f'] == 'isolate' and len(mst['vis']['pipes']) == 5 and len(mst['vis']['eq']) == 5, str(mst['info']))
        mp.screenshot(path=f'{OUT}/v121-10-mobile-isolate.png')
        realm = [e for e in merrs if 'favicon' not in e and 'Failed to load resource' not in e]
        check('모바일 콘솔 오류 0', len(realm) == 0, '; '.join(realm[:3]) if realm else '없음')
        try:
            mp.close()
            mp.context.close()
        except Exception:
            pass
        b.close()
        b2.close()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n=== {ok}/{len(results)} PASS ===')
    for n, o, d in results:
        if not o:
            print('  FAIL ' + n + (f' — {d}' if d else ''))
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
