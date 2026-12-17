#!/usr/bin/env python3
"""이지배관 v131(v1.0.42) 검증 — 밸브·부속·장비 **플랜지·노즐까지 몸통 색으로 통일**.

사용자 제보(2026-12-18 아침): 웨이퍼 체크밸브(CV-101)를 파랑(#3b82f6)으로 바꿨더니
가운데 몸통만 파래지고 **양쪽 플랜지가 은색/검정색으로 남아** "이건 왜 색상이 부분만 바뀌지?"

  · ① 파일: version.json 1.0.42 / 44 / v131 · index·js ?v=131 · gradle 44/1.0.42 · download.html 1.0.42
  · ② 도장 대상 부속(PAINT_FITTING_TYPES 16종) — 파랑 칩 → **플랜지 판(양단·캡·노즐)까지 모두 #3b82f6
       + 도장 재질(금속성 0.02)** · 몸통도 파랑 · [기본] → 원래 재질(기준 색 구성표) 그대로 복귀
  · ③ 체크밸브·볼밸브·유량계·벨로우즈 4종 집중 — 플랜지 2장(또는 캡) 메쉬 수·색·재질, 빨강도 확인, 스크린샷
  · ④ 장비(펌프·입형펌프·헤더·열교환기·탱크 3종·다단펌프) — 색 칩 → **노즐 목·플랜지도 몸통 색** · [기본] → 원래대로
  · ⑤ 무도장 기본은 은색 금속 유지(금속성 ≥ 0.7, 색 = 기준 그대로) · 작은 금속 포인트(스템·볼트) 유지 확인
  · ⑥ 콘솔 오류 0

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/verify-v131.py
"""
import functools
import hashlib
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8931
ROOT = '/workspace/projects/smile-piping-3d'
OUT = ROOT
os.makedirs(os.path.join(ROOT, '.temp'), exist_ok=True)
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
  a.__store = await import('./js/store.js?v=131');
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
  a.__rootOf = (id) => a.root.children.find((o) => o.userData && o.userData.spec && o.userData.spec.id === id);
  // 부속·장비 하나만 놓고 카메라를 그 물체에 맞춘다(모바일 속성 시트 위쪽 빈 화면 가운데로).
  a.__sceneOne = (type, opt) => {
    a.__clear();
    const S = a.__store;
    const o = opt || {};
    const e = S.makeEquipment(type, { x: 0, y: 1.0, z: 0, ...(o.patch || {}) });
    if (o.color) e.color = o.color;
    a.state.equipment.push(e);
    a.rebuild();
    a.camAnim = null;
    const root = a.__rootOf(e.id);
    const box = new THREE.Box3().setFromObject(root);
    const c = box.getCenter(new THREE.Vector3());
    const sz = box.getSize(new THREE.Vector3());
    const d = Math.max(sz.x, sz.y, sz.z, 0.18) * 2.15;
    a.controls.target.copy(c);
    a.camera.position.set(c.x + d * 0.58, c.y + d * 0.40, c.z + d * 0.80);
    a.camera.lookAt(c);
    a.controls.update();
    // 물체가 화면 위쪽(시트에 가리지 않는 곳)에 오도록 카메라·중심을 아래로 살짝 내린다
    const upW = new THREE.Vector3(0, 1, 0).applyQuaternion(a.camera.quaternion).multiplyScalar(-0.17 * d);
    a.camera.position.add(upW);
    a.controls.target.add(upW);
    a.controls.update();
    return { equip: e.id, base: (S.EQUIP_TYPES[type] || {}).color, type };
  };
  a.__spec = (id) => {
    const s = a.state.equipment.find((e) => e.id === id);
    return s ? { color: s.color === undefined ? null : s.color, type: s.type } : null;
  };
  // 그 부속/장비 루트의 모든 3D 메쉬 재질 — 색·금속성·플랜지 판 여부(userData.flange)
  a.__meshList = (id) => {
    const root = a.__rootOf(id);
    if (!root) return null;
    const out = [];
    root.traverse((o) => {
      if (!o.isMesh || !o.material || !o.material.color) return;
      out.push({
        hex: '#' + o.material.color.getHexString(),
        r: Math.round(Number(o.material.roughness || 0) * 1000) / 1000,
        m: Math.round(Number(o.material.metalness || 0) * 1000) / 1000,
        flange: !!o.userData.flange,
        edge: !!o.userData.flangeEdge,
      });
    });
    return out;
  };
  a.__panel = () => {
    const body = document.getElementById('propBody');
    const chips = [...body.querySelectorAll('.color-chip')].map((b) => ({
      col: b.dataset.col, on: b.classList.contains('on'), text: b.textContent.trim(),
    }));
    const now = body.querySelector('.color-now');
    const sel = a.getSelectedSpec();
    return {
      open: !document.getElementById('props').hidden,
      selecting: sel ? (sel.type || 'pipe') : null,
      chips,
      now: now ? now.textContent.trim() : null,
    };
  };
  a.__pick = (kind, id) => { a.select(kind, id); return true; };
  return true;
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def shot_ok(path):
    """3D 영역(시트 위)에 물체가 실제로 그려졌는지 — 빈 검은 화면이면 False."""
    try:
        from PIL import Image, ImageStat
        im = Image.open(path).convert('L').crop((20, 120, 370, 430))
        st = ImageStat.Stat(im)
        return st.stddev[0] > 6.0
    except Exception:
        return os.path.exists(path) and os.path.getsize(path) > 15000


def shot(page, path):
    """스크린샷 — SwiftShader가 가끔 한 번에 못 찍거나 빈 캔버스를 찍으면 잠시 뒤 다시 시도."""
    for i in range(5):
        try:
            page.evaluate(FRAME)
            page.wait_for_timeout(260)
            page.screenshot(path=path)
            if shot_ok(path):
                return True
            print('   (스크린샷 빈 화면 — 다시 시도', i + 1, ')')
        except Exception as exc:
            print('   (스크린샷 재시도', i + 1, str(exc)[:60], ')')
        page.wait_for_timeout(450)
    return False


def is_hex(s):
    return isinstance(s, str) and len(s) == 7 and s[0] == '#'


def near(hexa, hexb, tol=14):
    if not is_hex(hexa) or not is_hex(hexb):
        return False
    a = [int(hexa[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(hexb[i:i + 2], 16) for i in (1, 3, 5)]
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def multiset(lst):
    from collections import Counter
    return Counter(lst)


def file_checks():
    print('\n⓪ 파일 — 버전·캐시 버스터·빌드 표기')
    ver = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json — 1.0.42 / versionCode 44 / v131 / 2026-12-18',
          ver.get('versionName') == '1.0.42' and ver.get('versionCode') == 44
          and ver.get('webVersion') == 'v131' and ver.get('released') == '2026-12-18',
          f"{ver.get('versionName')} / {ver.get('versionCode')} / {ver.get('webVersion')}")
    check('version.json — APK·AAB 경로가 v1.0.42', ver.get('apk') == 'downloads/easypipe-v1.0.42.apk'
          and ver.get('aab') == 'downloads/easypipe-v1.0.42.aab', f"{ver.get('apk')} · {ver.get('aab')}")

    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html — ?v=131 (style.css·main.js) · ?v=130 없음',
          idx.count('?v=131') == 2 and '?v=130' not in idx, f"v131 {idx.count('?v=131')}")

    jsbad = []
    for f in sorted(os.listdir(os.path.join(ROOT, 'js'))):
        if not f.endswith('.js'):
            continue
        s = open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()
        if '?v=130' in s:
            jsbad.append(f + ':130')
        if '?v=131' in s:
            jsbad.append((-1, f)) if False else None
    jsall = ''.join(open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()
                    for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
    check('js 모듈 import 전부 ?v=131 · ?v=130 없음', '?v=131' in jsall and '?v=130' not in jsall,
          ','.join(jsbad) or 'OK')

    gradle = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts — versionCode 44 / versionName "1.0.42"',
          'versionCode = 44' in gradle and 'versionName = "1.0.42"' in gradle, '')

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html — easypipe-v1.0.42.apk · v1.0.41 없음',
          'easypipe-v1.0.42.apk' in dl and 'v1.0.41' not in dl and '1.0.41' not in dl, '')

    builders = open(os.path.join(ROOT, 'js/builders.js'), encoding='utf-8').read()
    marks = ['function facePaintMat(spec, bodyMat, steel)',
             'equipFlangeSide(g, spec, sx, { defW: 0.234, defH: 0.34, defD: 0.24, bodyEnd: 0.1, mat: facePaintMat(spec, bodyMat, steel) })',
             'equipFlangeSide(g, spec, sx, { defW: 0.108, defH: 0.26, defD: 0.22, bodyEnd: 0.03, neckR: 0.1, mat: facePaintMat(spec, bodyMat, steel) })',
             'equipFlangeSide(g, spec, sx, { defW: 0.24, defH: 0.42, defD: 0.24, bodyEnd: 0.09, neckR: 0.06, mat: facePaintMat(spec, bodyMat, steel) })',
             'R, (od / 2) * 1.03, T, facePaintMat(spec, bodyMat, steel), bore);',
             'flangeMesh(g, c, dir, flangeOd(n.bore) / 2, n.r * 1.03, T, paintedNoz ? bodyMat : ring, n.bore);']
    check('builders.js — 체크·볼·유량계·벨로우즈·안전밸브·Y·유니온·장비 노즐 통일 코드',
          all(m in builders for m in marks), ','.join(m[:34] for m in marks if m not in builders) or '6/6')

    apk = os.path.join(ROOT, ver.get('apk', ''))
    aab = os.path.join(ROOT, ver.get('aab', ''))
    apk_ok = os.path.exists(apk) and os.path.getsize(apk) == ver.get('apkBytes')
    md5 = hashlib.md5(open(apk, 'rb').read()).hexdigest() if os.path.exists(apk) else ''
    check('APK 있음 · 크기 = version.json apkBytes · MD5 일치',
          apk_ok and md5 == ver.get('apkMd5'),
          f"{os.path.getsize(apk) if os.path.exists(apk) else 0:,}B / {ver.get('apkBytes'):,}B · md5 {md5}")
    check('AAB 있음 · 크기 = aabBytes',
          os.path.exists(aab) and os.path.getsize(aab) == ver.get('aabBytes'),
          f"{os.path.getsize(aab) if os.path.exists(aab) else 0:,}B")


def main():
    file_checks()

    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{PORT}/index.html?v=131'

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

        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=1,
                                is_mobile=True, has_touch=True)
        page.on('pageerror', lambda e: note_error(e))
        page.on('console', lambda m: note_console(m))
        page.goto(url)
        page.evaluate("() => { try { localStorage.setItem('smilePiping3d.companyAsked', '1');"
                      " localStorage.setItem('smilePiping3d.tutorialSeen', '1'); } catch (e) {} }")
        page.reload()
        page.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
        page.wait_for_timeout(1600)
        page.evaluate(SETUP)
        page.evaluate('() => { window.__app.propsGuardUntil = 0; window.__app.propsGhostUntil = 0; }')

        def scene(t, patch=None):
            return page.evaluate('([t, p]) => window.__app.__sceneOne(t, p)', [t, patch])

        def pick(id_):
            page.evaluate('(id) => window.__app.__pick("equipment", id)', id_)
            page.evaluate('() => { const a = window.__app; a.propsGuardUntil = 0; a.propsGhostUntil = 0; }')
            page.evaluate(FRAME)
            page.wait_for_timeout(90)

        def chip(col):
            page.locator(f'.color-chip[data-col="{col}"]').click()
            page.evaluate(FRAME)
            page.wait_for_timeout(80)

        def meshes(id_):
            return page.evaluate('(id) => window.__app.__meshList(id)', id_) or []

        def spec_of(id_):
            return page.evaluate('(id) => window.__app.__spec(id)', id_)

        def panel():
            return page.evaluate('() => window.__app.__panel()')

        # ══════════════════════════════════════════════════════════════════
        # ① 도장 대상 부속 16종 — 파랑으로 바꾸면 플랜지까지 전부 파랑
        # ══════════════════════════════════════════════════════════════════
        print('\n① 도장 대상 부속(PAINT_FITTING_TYPES 16종) — 파랑 칩 → 플랜지까지 모두 #3b82f6')
        types = page.evaluate('() => [...window.__app.__store.PAINT_FITTING_TYPES ?? []]') \
            if False else ['elbow', 'elbow45', 'tee', 'reducer', 'nipple', 'cap', 'union', 'flange', 'flow',
                           'valve', 'bfly', 'yvalve', 'ball', 'check', 'safety_valve', 'bellows']
        types = page.evaluate("""async () => {
          const m = await import('./js/builders.js?v=131');
          return [...m.PAINT_FITTING_TYPES];
        }""")
        print('   ' + ', '.join(types))
        blue = '#3b82f6'
        bad_flange, bad_body, bad_back, bad_spec, bad_finish, rows = [], [], [], [], [], []
        for t in types:
            s = scene(t)
            pick(s['equip'])
            p0 = panel()
            base_list = meshes(s['equip'])
            base_hexes = [m['hex'] for m in base_list]
            base_flanges = [m for m in base_list if m['flange']]
            base_color = (s['base'] or '').lower()
            # 기본 상태: [기본] 칩 켜짐 · 머리 "재질색"
            chip(blue)
            p1 = panel()
            sp1 = spec_of(s['equip'])
            after = meshes(s['equip'])
            fl_after = [m for m in after if m['flange']]
            blue_all = [m for m in after if near(m['hex'], blue)]
            # 몸통(원래 base 색이던 메쉬)은 파랑으로 바뀐다 — 파랑으로 바꾼 뒤 원래 재질색이 남는 메쉬 0개
            base_left = [m['hex'] for m in after if near(m['hex'], base_color)]
            if sp1['color'] != blue or p1['now'] != blue or not any(c['on'] and c['col'] == blue for c in p1['chips']):
                bad_spec.append((t, sp1['color'], p1['now']))
            if fl_after:
                # 플랜지 판 — 전부 파랑 · 도장 재질(금속성 0.02)
                non_blue = [m for m in fl_after if not near(m['hex'], blue)]
                if non_blue:
                    bad_flange.append((t, len(fl_after), non_blue[:3]))
                non_paint = [m for m in fl_after if m['m'] > 0.1]
                if non_paint:
                    bad_finish.append((t, non_paint[:3]))
            # 몸통 메쉬도 전부 파랑 — 원래 재질색(base)과 파랑이 둘 다 아니면 미처리
            if base_left:
                bad_body.append((t, 'base left', sorted(set(base_left))[:4], len(base_left)))
            if not blue_all:
                bad_body.append((t, 'no blue mesh'))
            for m in after:
                if m['flange']:
                    continue
                if near(m['hex'], base_color):
                    bad_body.append((t, 'base body mesh', m['hex']))
                    break
            # .유니온처럼 플랜지 판은 없지만 강재 소켓 끝단이 몸통 색으로 바뀌는 부속
            if not fl_after and base_flanges == []:
                steel0 = sum(1 for h in base_hexes if h == '#9aa3ab')
                steel1 = sum(1 for m in after if m['hex'] == '#9aa3ab')
                if steel0 and steel1 != 0:
                    bad_flange.append((t, 'steel socket left', steel0, steel1))
            rows.append((t, len(base_flanges), len(fl_after), len(blue_all), len(base_list)))
            # [기본] → 기준 색 구성표 그대로
            chip('')
            p2 = panel()
            sp2 = spec_of(s['equip'])
            back = meshes(s['equip'])
            back_hexes = [m['hex'] for m in back]
            if sp2['color'] and sp2['color'].lower() != base_color:
                bad_back.append((t, 'spec', sp2['color'], base_color))
            elif multiset(back_hexes) != multiset(base_hexes):
                a = multiset(back_hexes) - multiset(base_hexes)
                b = multiset(base_hexes) - multiset(back_hexes)
                bad_back.append((t, 'meshes', dict(a), dict(b)))
            elif p2['now'] != '재질색' or not p2['chips'][0]['on']:
                bad_back.append((t, 'panel', p2['now']))

        check(f'①-1 도장 부속 {len(types)}종 — 파랑 칩 → 양단 플랜지·캡·소켓 끝까지 전부 #3b82f6',
              not bad_flange, f'문제 {len(bad_flange)}건' + (f' · {bad_flange[:3]}' if bad_flange else ''))
        check('①-2 도장 부속 — 파랑 칩 뒤 원래 재질색(#base) 메쉬 없음(몸통 전부 칠해짐)',
              not bad_body, f'문제 {len(bad_body)}건' + (f' · {bad_body[:3]}' if bad_body else ''))
        check('①-3 도장 부속 — 플랜지 재질도 도장 마감(금속성 0.02 · 직관과 같은 톤)',
              not bad_finish, f'문제 {len(bad_finish)}건' + (f' · {bad_finish[:3]}' if bad_finish else ''))
        check('①-4 색 칩 상태 — spec.color=#3b82f6 · 칩 켜짐 · 머리 #3b82f6',
              not bad_spec, f'문제 {len(bad_spec)}건' + (f' · {bad_spec[:3]}' if bad_spec else ''))
        check('①-5 [기본] → 재질색 복귀 · 3D 메쉬 색 구성표가 기준과 완전히 같음',
              not bad_back, f'문제 {len(bad_back)}건' + (f' · {bad_back[:3]}' if bad_back else ''))
        print('   부속별 (종류, 기준 플랜지 수, 도장 플랜지 수, 파랑 메쉬, 전체 메쉬):')
        for r in rows:
            print('     ', r)

        # ══════════════════════════════════════════════════════════════════
        # ② 체크밸브·볼밸브·유량계·벨로우즈 — 집중 검사 + 색상별 3D + 스크린샷
        # ══════════════════════════════════════════════════════════════════
        print('\n② 체크밸브·볼밸브·유량계·벨로우즈 — 플랜지 색상 집중 검사 · 스크린샷')
        focus = [('check', blue, 'preview-v131-check-blue.png', '#3b82f6'),
                 ('ball', '#ef4444', 'preview-v131-ball-red.png', '#ef4444'),
                 ('flow', blue, 'preview-v131-flow-blue.png', '#3b82f6'),
                 ('bellows', '#22c55e', 'preview-v131-bellows-green.png', '#22c55e')]
        for t, col, fname, label in focus:
            s = scene(t)
            pick(s['equip'])
            page.wait_for_timeout(250)
            shot(page, f'{OUT}/.temp/_v131-{t}-base.png')
            base = meshes(s['equip'])
            n_base_fl = sum(1 for m in base if m['flange'])
            base_fl_cols = sorted(set(m['hex'] for m in base if m['flange']))
            base_fl_metal = [m['m'] for m in base if m['flange']]
            chip(col)
            page.wait_for_timeout(250)
            shot(page, f'{OUT}/{fname}')
            after = meshes(s['equip'])
            # 그 부속 루트만의 재질 색 — 파랑/빨강 말고 다른 밝은 회색(플랜지 잔색)이 없어야 한다
            fl = [m for m in after if m['flange']]
            all_hex = sorted(set(m['hex'] for m in after))
            # 남는 강재색(#9aa3ab 등)은 스템·볼트 같은 작은 금속 포인트 — 플랜지 판에는 없어야 한다
            steel_pts = [h for h in all_hex if h in ('#9aa3ab', '#8f979f', '#6f7880', '#8b939b', '#cfd4d6')]
            steel_fl = [m['hex'] for m in fl if m['hex'] in ('#9aa3ab', '#8f979f', '#6f7880', '#8b939b', '#cfd4d6')]
            ok = (len(fl) >= 2 and all(near(m['hex'], label) for m in fl)
                  and all(m['m'] <= 0.1 for m in fl) and not steel_fl)
            check(f'②-{t} {col} → 플랜지 {len(fl)}장 모두 {label} · 도장 재질(금속성 0.02)',
                  ok, f'플랜지 색 {[m["hex"] for m in fl]} · 금속성 {[m["m"] for m in fl]} · '
                      f'스템 등 강재 포인트 {steel_pts} · 전체색 {all_hex}')
            # [기본] → 기준 플랜지 색·재질 그대로(무도장 은색 금속 유지)
            chip('')
            page.wait_for_timeout(200)
            back = meshes(s['equip'])
            fl_back = [m for m in back if m['flange']]
            back_ok = (sorted(set(m['hex'] for m in fl_back)) == base_fl_cols
                       and [m['m'] for m in fl_back] == base_fl_metal
                       and all(m['m'] >= 0.7 for m in fl_back))
            check(f'②-{t} [기본] → 플랜지 원래 재질색({",".join(base_fl_cols)})·금속 유지',
                  back_ok, f'복귀 {sorted(set(m["hex"] for m in fl_back))} · 기준 {base_fl_cols} · '
                          f'금속성 {[m["m"] for m in fl_back][:4]}')
            check(f'②-{t} 스크린샷 저장 {fname}',
                  os.path.exists(f'{OUT}/{fname}') and os.path.getsize(f'{OUT}/{fname}') > 15000,
                  f'{os.path.getsize(f"{OUT}/{fname}") if os.path.exists(f"{OUT}/{fname}") else 0:,}B')

        # ══════════════════════════════════════════════════════════════════
        # ③ 다른 부속도 빨강·초록 확인 (체크밸브 빨강 · 게이트밸브 초록 · 안전밸브 파랑)
        # ══════════════════════════════════════════════════════════════════
        print('\n③ 추가 색상 — 체크밸브 빨강 · 게이트밸브 초록 · 안전밸브 파랑 · Y 스트레이너 초록')
        extra_bad = []
        for t, col in (('check', '#ef4444'), ('valve', '#22c55e'), ('safety_valve', blue), ('yvalve', '#22c55e')):
            s = scene(t)
            pick(s['equip'])
            chip(col)
            page.wait_for_timeout(200)
            fl = [m for m in meshes(s['equip']) if m['flange']]
            if not fl or not all(near(m['hex'], col) for m in fl):
                extra_bad.append((t, col, [m['hex'] for m in fl]))
            if t == 'safety_valve':
                shot(page, f'{OUT}/preview-v131-safety-valve-blue.png')
            chip('')
        check('③-1 추가 색도 플랜지까지 전부 그 색으로', not extra_bad, str(extra_bad))

        # ══════════════════════════════════════════════════════════════════
        # ④ 장비 — 노즐 목·플랜지도 몸통 색으로
        # ══════════════════════════════════════════════════════════════════
        print('\n④ 장비 8종 — 색 칩 → 노즐 플랜지까지 몸통 색 · [기본] → 원래대로')
        eq_types = ['pump', 'mpump', 'header', 'hx', 'tank', 'stank', 'rtank', 'vpump']
        ebad = []
        for t in eq_types:
            s = scene(t)
            pick(s['equip'])
            base = meshes(s['equip'])
            base_fl = [m['hex'] for m in base if m['flange']]
            chip(blue)
            page.wait_for_timeout(150)
            if t == 'pump':
                shot(page, f'{OUT}/preview-v131-pump-blue.png')
            if t == 'header':
                shot(page, f'{OUT}/preview-v131-header-blue.png')
            if t == 'vpump':
                shot(page, f'{OUT}/preview-v131-vpump-blue.png')
            after = meshes(s['equip'])
            fl = [m for m in after if m['flange']]
            if not fl:
                ebad.append((t, 'no flange meshes', len(base)))
                chip('')
                continue
            if not all(near(m['hex'], blue) for m in fl):
                ebad.append((t, 'flange', sorted(set(m['hex'] for m in fl))))
            chip('')
            back = meshes(s['equip'])
            if [m['hex'] for m in back if m['flange']] != base_fl:
                ebad.append((t, 'back', [m['hex'] for m in back if m['flange']][:4], base_fl[:4]))
        check(f'④-1 장비 {len(eq_types)}종 — 파랑 칩 → 노즐·플랜지 전부 #3b82f6 · [기본] → 기준 그대로',
              not ebad, f'문제 {len(ebad)}건' + (f' · {ebad[:4]}' if ebad else ''))

        # ══════════════════════════════════════════════════════════════════
        # ⑤ 무도장 기본은 은색 금속 유지 · 작은 금속 포인트(스템·볼트) 유지
        # ══════════════════════════════════════════════════════════════════
        print('\n⑤ 무도장 기본 재질 — 은색 금속 유지 · 스템/볼트 같은 작은 금속 포인트 유지')
        metal_bad = []
        for t in ('check', 'ball', 'flow', 'bellows', 'valve', 'safety_valve'):
            s = scene(t)
            ms = meshes(s['equip'])
            fl = [m for m in ms if m['flange']]
            if fl and not all(m['m'] >= 0.7 for m in fl):
                metal_bad.append((t, [m['m'] for m in fl][:3]))
            # 작은 금속 포인트(스템·볼트)가 날아가지 않았는지 — 금속성 ≥ 0.7 인 메쉬가 최소 1개
            if not any(m['m'] >= 0.7 for m in ms):
                metal_bad.append((t, 'no metal point'))
        check('⑤-1 무도장 기본 6종 — 플랜지 금속성 ≥ 0.7 유지 · 작은 금속 포인트(스템·볼트) 유지',
              not metal_bad, str(metal_bad[:4]))
        # 기본색 자체가 도장색인 버터플라이(파랑)·Y스트레이너(빨강)는 기본 상태도 플랜지까지 같은 도장 재질
        dp_bad = []
        for t in ('bfly', 'yvalve'):
            s0 = scene(t)
            fl0 = [m for m in meshes(s0['equip']) if m['flange']]
            base0 = (s0['base'] or '').lower()
            if not fl0 or not all(near(m['hex'], base0) and m['m'] <= 0.1 for m in fl0):
                dp_bad.append((t, base0, [(m['hex'], m['m']) for m in fl0]))
        check('⑤-2 기본 도장색 부속(버터플라이·Y스트레이너) — 기본 상태도 플랜지까지 몸통 색',
              not dp_bad, str(dp_bad[:2]))
        # 체크밸브 기본 재질: 몸통(금속)과 플랜지(강재) 둘 다 은색 계열
        s = scene('check')
        ms = meshes(s['equip'])
        fl = [m for m in ms if m['flange']]
        check('⑤-3 체크밸브 [기본] — 플랜지 2장 모두 은색 강재(#9aa3ab) · 금속 0.85',
              len(fl) == 2 and all(m['hex'] == '#9aa3ab' and m['m'] >= 0.8 for m in fl),
              str([(m['hex'], m['m']) for m in fl]))

        # ⑥ 콘솔 오류
        check('⑥ 콘솔 오류 0', not errs, ' / '.join(errs[:3]))

        page.close()
        browser.close()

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
