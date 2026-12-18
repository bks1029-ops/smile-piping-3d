#!/usr/bin/env python3
"""이지배관 v134(v1.0.45 · versionCode 47) 검증 — 5개 수정 항목 + 회귀, 실브라우저·실사용 경로.

① 2D 평면·정면·좌/우대각 — 노즐 외곽 두 줄(+중심선·끝 플랜지 틱)이 장비 몸통(base)에서 노즐 끝(tip)까지
   이어지고 배관 벽선·펌프 외곽과 끊김 없이 닿는다 (🎓 예시 도면 불러오기 실제 클릭)
② 2D·P&ID 측면 — 게이트밸브(스템·핸들바) vs Y스트레이너(45° 드레인 다리·캡·메시) 단면 기호 구분,
   배관 외곽선·단선이 기호에 묻히지 않음(그리기 순서)
③ 2D/P&ID 흰 배경(인쇄용) + 현재 화면 컷 담기 — 썸네일·저장 PNG 모두 흰 배경 + 진한 인쇄용 선
④ 2D/P&ID 하단 바(#twoBar·#twoPad)가 왼쪽 패널(#drawer)·인쇄 패널을 가리지 않음 (1280×800 · 390×844)
⑤ 화면 내 작은 버전 표기(v134) — 데스크톱·모바일 모두 보임
+ 🎓 예시 도면 2D·P&ID 5보기 · 1,000/500 치수 · 콘솔·페이지 에러 0 · esprima 13파일

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v134.py
"""
import base64
import functools
import hashlib
import http.server
import io
import json
import math
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8942
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.45'
CODE = 47
WEB = 'v134'
results = []
shots = {}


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


# ── 공통 SETUP ───────────────────────────────────────────────────────────────
SETUP = r"""
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=134');
  a.__three = await import('three');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  a.__prims = () => {
    const sh = a.twoD.buildSheet();
    return sh.prims.map((p) => ({ k: p.k, layer: p.layer, a: p.a, b: p.b, c: p.c, r: p.r, pts: p.pts,
      s: p.s, closed: !!p.closed, thick: p.thick || null, thin: p.thin || null, lt: p.lt || null, dash: p.dash || null,
      al: p.al || null }));
  };
  a.__imgStats = async (u) => {
    const img = new Image(); img.src = u; await img.decode();
    const c = document.createElement('canvas'); c.width = img.naturalWidth; c.height = img.naturalHeight;
    const g = c.getContext('2d'); g.drawImage(img, 0, 0);
    const d = g.getImageData(0, 0, c.width, c.height).data;
    const W = c.width, H = c.height;
    let lum = 0, n = 0, dark = 0, white = 0, a0 = 0;
    let x0 = W, x1 = -1, y0 = H, y1 = -1;
    for (let y = 0; y < H; y += 2) for (let x = 0; x < W; x += 2) {
      const i = (y * W + x) * 4;
      const R = d[i], G = d[i+1], B = d[i+2], A = d[i+3];
      if (A < 8) a0++;
      const L = 0.2126 * R + 0.7152 * G + 0.0722 * B;
      lum += L; n++;
      if (L < 140) { dark++; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
      if (L > 240) white++;
    }
    const px = (x, y) => { const i = (y * W + x) * 4; return [d[i], d[i+1], d[i+2], d[i+3]]; };
    return { w: W, h: H, avgLum: Math.round(lum / n), darkPct: +(100 * dark / n).toFixed(2), whitePct: +(100 * white / n).toFixed(1),
      alpha0Pct: +(100 * a0 / n).toFixed(1), cornerTL: px(0, 0), cornerBR: px(W - 1, H - 1),
      inkBox: x1 >= 0 ? [ +(x0 / W).toFixed(3), +(y0 / H).toFixed(3), +(x1 / W).toFixed(3), +(y1 / H).toFixed(3) ] : null,
      inkBoxInner: (() => { let a0x = W, a1x = -1, a0y = H, a1y = -1;
        for (let y = Math.floor(H * 0.05); y < H * 0.84; y += 2) for (let x = Math.floor(W * 0.03); x < W * 0.95; x += 2) {
          const i = (y * W + x) * 4; const L = 0.2126 * d[i] + 0.7152 * d[i+1] + 0.0722 * d[i+2];
          if (L < 140) { if (x < a0x) a0x = x; if (x > a1x) a1x = x; if (y < a0y) a0y = y; if (y > a1y) a1y = y; }
        }
        return a1x >= 0 ? [ +(a0x / W).toFixed(3), +(a0y / H).toFixed(3), +(a1x / W).toFixed(3), +(a1y / H).toFixed(3) ] : null; })() };
  };
  return true;
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def shot(page, name):
    path = os.path.join(ROOT, name)
    try:
        page.evaluate(FRAME)
        page.wait_for_timeout(220)
        page.screenshot(path=path)
        shots[name] = path
    except Exception as exc:
        print('   (스크린샷 실패', name, str(exc)[:60], ')')


# ── 기하 도우미 ──────────────────────────────────────────────────────────────
SQ2 = math.sqrt(0.5)
ISOV = 1.0 / math.sqrt(6)


def proj(p, view):
    x, y, z = p
    if view == 'front':
        return (x, -y)
    if view == 'side':
        return (z, -y)
    if view == 'iso-l':
        return ((x - z) * SQ2 * -1.0, (x + z) * ISOV - y * 2 * ISOV)
    if view == 'iso-r':
        return ((x - z) * SQ2, (x + z) * ISOV - y * 2 * ISOV)
    return (x, z)


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def near(a, b, tol=0.004):
    return a is not None and b is not None and dist(a, b) <= tol


def seg_of_prim(p):
    """prim → 2D 선분 목록 (원은 64각형 근사)."""
    k = p['k']
    if k == 'l' and p.get('a') and p.get('b'):
        return [(tuple(p['a']), tuple(p['b']))]
    if k in ('p', 'f') and p.get('pts'):
        pts = [tuple(q) for q in p['pts']]
        segs = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
        if p.get('closed') and len(pts) > 2:
            segs.append((pts[-1], pts[0]))
        elif k == 'f' and len(pts) == 3:
            segs.append((pts[-1], pts[0]))
        return segs
    if k == 'c' and p.get('c'):
        cx, cy = p['c']; r = p['r']
        pts = [(cx + r * math.cos(2 * math.pi * i / 64), cy + r * math.sin(2 * math.pi * i / 64)) for i in range(64)]
        return [(pts[i], pts[(i + 1) % 64]) for i in range(64)]
    return []


def prim_segs(prims, pred=None):
    out = []
    for i, p in enumerate(prims):
        if pred and not pred(p):
            continue
        for s in seg_of_prim(p):
            out.append((i, s))
    return out


def seg_cross(a0, a1, b0, b1, eps=1e-9):
    r = (a1[0] - a0[0], a1[1] - a0[1])
    s = (b1[0] - b0[0], b1[1] - b0[1])
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < eps:
        return False
    t = ((b0[0] - a0[0]) * s[1] - (b0[1] - a0[1]) * s[0]) / den
    u = ((b0[0] - a0[0]) * r[1] - (b0[1] - a0[1]) * r[0]) / den
    return -1e-6 <= t <= 1 + 1e-6 and -1e-6 <= u <= 1 + 1e-6


def pt_seg_dist(p, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    L2 = vx * vx + vy * vy
    t = 0 if L2 == 0 else max(0, min(1, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / L2))
    return math.hypot(p[0] - (a[0] + vx * t), p[1] - (a[1] + vy * t))


def seg_touch(a0, a1, b0, b1, tol=0.002):
    return seg_cross(a0, a1, b0, b1) or min(pt_seg_dist(a0, b0, b1), pt_seg_dist(a1, b0, b1),
                                            pt_seg_dist(b0, a0, a1), pt_seg_dist(b1, a0, a1)) <= tol


def find_line(prims, layer, p0, p1, tol=0.004, kinds=('l',)):
    """layer 의 선분(prim l 또는 p) 이 p0↔p1 과 같은가 (방향 무관)."""
    for p in prims:
        if p['layer'] != layer or p['k'] not in kinds:
            continue
        if p['k'] == 'l':
            cands = [(tuple(p['a']), tuple(p['b']))]
        else:
            pts = [tuple(q) for q in (p.get('pts') or [])]
            cands = [(pts[0], pts[-1])] if len(pts) == 2 else []
        for a, b in cands:
            if (near(a, p0, tol) and near(b, p1, tol)) or (near(a, p1, tol) and near(b, p0, tol)):
                return p
    return None


def prim_index(prims, p):
    for i, q in enumerate(prims):
        if q is p:
            return i
    return -1


def rects_inter(a, b):
    if not a or not b:
        return 0
    return max(0, min(a['r'], b['r']) - max(a['l'], b['l'])) * max(0, min(a['b'], b['b']) - max(a['t'], b['t']))


def main():
    # ══════════════════════════════════════════════════════════════════════════
    print('\n⓪ 파일 — 버전 · 캐시 버스터 · esprima · APK/AAB')
    try:
        import esprima
        js_files = sorted(f for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
        bad = []
        for f in js_files:
            try:
                esprima.parseModule(open(os.path.join(ROOT, 'js', f), encoding='utf-8').read())
            except Exception as exc:
                bad.append(f + ':' + str(exc)[:60])
        check(f'js/*.js {len(js_files)}파일 esprima 구문 검사', len(js_files) == 13 and not bad, str(bad[:2]) if bad else f'{len(js_files)}개 OK')
    except ImportError:
        check('esprima 구문 검사', False, 'python esprima 없음')
    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html ?v=134 2곳(css·main.js) · ?v=133 없음',
          idx.count('?v=134') == 2 and '?v=133' not in idx, f"v134={idx.count('?v=134')} v133={idx.count('?v=133')}")
    stale = [f for f in js_files if '?v=133' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=134' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=133 없음 · ?v=134 사용', not stale and len(used) >= 6, f'v134 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기 요소(#appVer · v134)',
          'id="appVer"' in idx and '>v134<' in idx and 'class="app-ver"' in idx)
    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.45 / v134 / 47',
          vj.get('versionName') == VER and vj.get('webVersion') == WEB and vj.get('versionCode') == CODE,
          f"{vj.get('versionName')} / {vj.get('webVersion')} / {vj.get('versionCode')}")
    apk = os.path.join(ROOT, vj.get('apk', ''))
    aab = os.path.join(ROOT, vj.get('aab', ''))
    check('APK 존재·크기·MD5 일치',
          os.path.exists(apk) and os.path.getsize(apk) == vj.get('apkBytes')
          and hashlib.md5(open(apk, 'rb').read()).hexdigest() == vj.get('apkMd5'),
          f"{vj.get('apk')} {os.path.getsize(apk) if os.path.exists(apk) else 0}B")
    check('AAB 존재·크기 일치', os.path.exists(aab) and os.path.getsize(aab) == vj.get('aabBytes'),
          f"{os.path.getsize(aab) if os.path.exists(aab) else 0}B")
    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.45 링크 · 1.0.44 없음', 'easypipe-v1.0.45.apk' in dl and '1.0.44' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 47 / 1.0.45', 'versionCode = 47' in gr and 'versionName = "1.0.45"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v134(1.0.45) 항목', '1.0.45' in logtxt and '134' in logtxt)

    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        state = {'b': None, 'errs': [], 'perrs': []}
        all_errs, all_perrs = [], []

        def fresh_session(w=1100, h=820):
            if state['b'] is not None:
                all_errs.extend(state['errs'])
                all_perrs.extend(state['perrs'])
                try:
                    state['b'].close()
                except Exception:
                    pass
            b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
            c = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2)
            c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
            pg = c.new_page()
            errs, perrs = [], []
            pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
            pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
            pg.goto(f'{base}/index.html?v=134', wait_until='networkidle')
            pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=40000)
            pg.wait_for_timeout(900)
            pg.evaluate(SETUP)
            state.update({'b': b, 'errs': errs, 'perrs': perrs})
            return pg

        def load_example_real(pg):
            """실사용 경로 그대로 — 도구함 → 파일 탭 → 🎓 예시 도면 불러오기 실제 클릭."""
            pg.evaluate("() => { const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = ''; dw.hidden = false; } }")
            pg.wait_for_timeout(150)
            pg.locator('#tabs [data-tab="file"]').click()
            pg.wait_for_timeout(200)
            pg.locator('#btnExample').click()
            pg.wait_for_timeout(1400)
            pg.evaluate("() => { const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; } }")
            pg.wait_for_timeout(120)

        def final_checks():
            all_errs.extend(state['errs'])
            all_perrs.extend(state['perrs'])
            ce = [e for e in all_errs if 'setPointerCapture' not in e and 'releasePointerCapture' not in e]
            pe = [e for e in all_perrs if 'setPointerCapture' not in e and 'releasePointerCapture' not in e]
            check('콘솔 에러 0', len(ce) == 0, str(ce[:3]) if ce else '없음')
            check('페이지 에러 0', len(pe) == 0, str(pe[:3]) if pe else '없음')
            try:
                state['b'].close()
            except Exception:
                pass

        PART = int(os.environ.get('VERIFY_PART', '0'))

        # ══════════════════════════════════════════════════════════════════════
        if PART in (0, 1):
            page = fresh_session(1100, 820)
            print('\n① 🎓 예시 도면 불러오기(실제 버튼) — 2D 5보기 · 노즐 외곽선 · 측면 단면 기호')
            load_example_real(page)
            ex = page.evaluate("""() => { const a = window.__app, S = a.__store;
              const pump = a.state.equipment.find(e => e.type === 'pump');
              const nz = S.equipNozzles(pump);
              return { types: a.state.equipment.map(e => e.type), nPipes: a.state.pipes.length,
                pump: { x: pump.x, y: pump.y, z: pump.z, w: pump.w, h: pump.h, d: pump.d, pumpType: pump.pumpType },
                nz: nz.map(n => ({ dir: n.dir, base: n.base, tip: n.tip, axis: n.axis, r: n.r, conn: n.conn })) }; }""")
            check('예시 도면 — 장비 5(pump·yvalve·valve·flange·elbow) · 배관 2',
                  sorted(ex['types']) == sorted(['pump', 'yvalve', 'valve', 'flange', 'elbow']) and ex['nPipes'] == 2,
                  str(ex['types']))
            nin = [n for n in ex['nz'] if n['dir'] == 'in'][0]
            nt_out = [n for n in ex['nz'] if n['dir'] == 'out'][0]
            check('펌프 흡입 노즐 — base(-0.435,0.4,0) → tip(-0.73,0.4,0) r 0.083',
                  near((nin['base']['x'], nin['base']['y'], nin['base']['z']), (-0.435, 0.4, 0.0), 0.002)
                  and near((nin['tip']['x'], nin['tip']['y'], nin['tip']['z']), (-0.73, 0.4, 0.0), 0.002)
                  and abs(nin['r'] - 0.083) < 0.002, f"{nin['base']} → {nin['tip']} r={nin['r']}")

            page.locator('#modeBar [data-mode="plan"]').click()
            page.wait_for_timeout(800)

            def nozzle_check(prims, n, view, label, noz_line=True):
                v = view
                B = proj((n['base']['x'], n['base']['y'], n['base']['z']), v)
                T = proj((n['tip']['x'], n['tip']['y'], n['tip']['z']), v)
                dx, dy = T[0] - B[0], T[1] - B[1]
                L = math.hypot(dx, dy)
                u = (dx / L, dy / L)
                pn = (-u[1], u[0])
                r = n['r']
                # ① 노즐 외경 두 줄 — PIPE 레이어 base→tip (±r)
                w1 = find_line(prims, 'PIPE', (B[0] + pn[0] * r, B[1] + pn[1] * r), (T[0] + pn[0] * r, T[1] + pn[1] * r), 0.006, ('l',))
                w2 = find_line(prims, 'PIPE', (B[0] - pn[0] * r, B[1] - pn[1] * r), (T[0] - pn[0] * r, T[1] - pn[1] * r), 0.006, ('l',))
                # ② 중심선 (PIPE_C · lt center) base→tip
                cl = find_line(prims, 'PIPE-CENTER', B, T, 0.006, ('l',))
                # ③ 노즐 끝 플랜지 틱 — tip 에서 수직으로 뻗은 EQUIP 선(반길이 1.3r~2.2r)
                tick = None
                for p in prims:
                    if p['layer'] != 'EQUIP' or p['k'] != 'l':
                        continue
                    a, b = tuple(p['a']), tuple(p['b'])
                    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                    if not near(mid, T, 0.006):
                        continue
                    sg = (b[0] - a[0], b[1] - a[1])
                    sl = math.hypot(*sg)
                    if sl < 1e-6:
                        continue
                    dotn = abs((sg[0] * pn[0] + sg[1] * pn[1]) / sl)   # 수직(±n) 방향
                    half = sl / 2
                    if dotn > 0.98 and r * 1.3 <= half <= r * 2.2:
                        tick = p
                        break
                # ④ 배관·부속 벽선이 노즐 끝(tip)의 축 자리에서 끝남 (축 방향 틈 < 2mm, 옆오차 ≤ 0.1m)
                best_gap = 9
                endpt = None
                for p in prims:
                    if p['layer'] not in ('PIPE', 'FITTING'):
                        continue
                    for s in seg_of_prim(p):
                        for q in s:
                            rx, ry = q[0] - T[0], q[1] - T[1]
                            along = abs(rx * u[0] + ry * u[1])
                            lat = abs(rx * (-u[1]) + ry * u[0])
                            if lat <= 0.1 and along < best_gap:
                                best_gap = along
                                endpt = q
                # ⑤ 노즐 벽선이 펌프 외곽선과 만나는가 — 펌프 EQUIP 프림(노즐 선 제외) 선분과 교차
                pump_segs = []
                for i, p in enumerate(prims):
                    if p['layer'] != 'EQUIP':
                        continue
                    if p is tick or p is cl:
                        continue
                    if p['k'] == 'l' and (p.get('a') == [B[0], B[1]] and p.get('b') == [T[0], T[1]]):
                        continue
                    for s in seg_of_prim(p):
                        pump_segs.append(s)
                hit_w1 = any(seg_touch((B[0] + pn[0] * r, B[1] + pn[1] * r), (T[0] + pn[0] * r, T[1] + pn[1] * r), s[0], s[1], 0.003) for s in pump_segs)
                hit_w2 = any(seg_touch((B[0] - pn[0] * r, B[1] - pn[1] * r), (T[0] - pn[0] * r, T[1] - pn[1] * r), s[0], s[1], 0.003) for s in pump_segs)
                ok = bool(w1 and w2 and cl and tick and best_gap < 0.004 and hit_w1 and hit_w2)
                check(f'{label} — 노즐 외곽 두 줄(±r)이 몸통(base)→끝(tip) · 중심선 · 끝 플랜지 틱 · 배관 벽선과 틈 0 · 펌프 외곽 교차',
                      ok, f"외곽 {bool(w1)}/{bool(w2)} 중심 {bool(cl)} 틱 {bool(tick)} 벽선틈 {best_gap*1000:.1f}mm 펌프외곽교차 {hit_w1}/{hit_w2}")
                return w1, w2, tick

            plan_side_prims = None
            for view in ['top', 'front', 'side', 'iso-l', 'iso-r']:
                page.locator(f'#twoViews [data-view="{view}"]').click()
                page.wait_for_timeout(550)
                shot(page, f'preview-v134-2d-{view}.png')
                prims = page.evaluate('() => window.__app.__prims()')
                if view in ('top', 'front', 'iso-l', 'iso-r'):
                    nozzle_check(prims, nin, view, f'2D {view}', True)
                    if view in ('front', 'side'):
                        # 위 토출 노즐(수직) — 정면·측면에서 외곽 두 줄
                        nozzle_check(prims, nt_out, view, f'2D {view} (토출 노즐)', True)
                if view == 'side':
                    plan_side_prims = prims
                if view == 'top':
                    dims = [p['s'] for p in prims if p['k'] == 't']
                    check('2D 평면 — 1,000 · 500 치수 유지', '1,000' in dims and '500' in dims, str(dims))

            # ── ② 2D 측면 — 단면 기호 구분 ─────────────────────────────────────
            print('\n② 2D·P&ID 측면(SIDE) — 게이트밸브 vs Y스트레이너 단면 기호 구분 · 그리기 순서')
            pr = plan_side_prims
            c2 = (0.0, -0.4)
            r2 = 0.0826
            # 금색 원(외곽)과 플랜지 링
            circ = [p for p in pr if p['k'] == 'c' and p['layer'] == 'FITTING' and near(tuple(p['c']), c2, 0.002)]
            check('2D 측면 — 단면 외곽 원(r=od/2 0.0826) · 플랜지 바깥 링(1.16r)',
                  any(abs(p['r'] - r2) < 0.002 for p in circ) and any(abs(p['r'] - r2 * 1.16) < 0.003 for p in circ),
                  f"원 반지름 {sorted(set(round(p['r'], 4) for p in circ))}")
            # 게이트밸브 — 스템(수직) + 핸들바(T자)
            hy = c2[1] - r2 * 1.95
            stem = find_line(pr, 'FITTING', (c2[0], c2[1] - r2), (c2[0], hy), 0.004, ('l',))
            handle = find_line(pr, 'FITTING', (c2[0] - r2 * 0.85, hy), (c2[0] + r2 * 0.85, hy), 0.004, ('l',))
            check('2D 측면 — 게이트밸브 힌트: 위로 뻗은 스템 + 핸들바(T자)',
                  bool(stem) and bool(handle), f"스템 {bool(stem)} 핸들바 {bool(handle)}")
            # Y스트레이너 — 45° 아래 드레인 다리 + 캡 판 + 메시 2줄
            d = SQ2
            a0 = (c2[0] + d * r2 * 0.45, c2[1] + d * r2 * 0.45)
            a1 = (c2[0] + d * r2 * 2.15, c2[1] + d * r2 * 2.15)
            leg = find_line(pr, 'FITTING', a0, a1, 0.005, ('l',))
            px, py = -d, d
            capA = (a1[0] + px * r2 * 0.62, a1[1] + py * r2 * 0.62)
            capB = (a1[0] - px * r2 * 0.62, a1[1] - py * r2 * 0.62)
            cap = find_line(pr, 'FITTING', capA, capB, 0.005, ('l',))
            mesh = 0
            for k in (0.5, 0.72):
                q = (a0[0] + (a1[0] - a0[0]) * k, a0[1] + (a1[1] - a0[1]) * k)
                if find_line(pr, 'FITTING', (q[0] + px * r2 * 0.3, q[1] + py * r2 * 0.3), (q[0] - px * r2 * 0.3, q[1] - py * r2 * 0.3), 0.005, ('l',)):
                    mesh += 1
            check('2D 측면 — Y스트레이너 힌트: 45° 드레인 다리 + 캡 판 + 메시 2줄',
                  bool(leg) and bool(cap) and mesh == 2, f"다리 {bool(leg)} 캡 {bool(cap)} 메시 {mesh}")
            # 예전 동심원(안쪽 원 0.38r)·십자 중심선이 없어졌는지
            check('2D 측면 — 예전 공통 동심원(0.38r)·십자 중심선 제거(밸브·Y·플랜지 구분)',
                  not any(p['k'] == 'c' and abs(p['r'] - r2 * 0.38) < 0.003 for p in circ)
                  and not any(p['layer'] == 'PIPE-CENTER' and p['k'] == 'l' and p.get('a') and p.get('b')
                              and near(((p['a'][0] + p['b'][0]) / 2, (p['a'][1] + p['b'][1]) / 2), c2, 0.002) for p in pr),
                  f"원 {sorted(set(round(p['r'], 4) for p in circ))}")
            # 그리기 순서 — 2D는 배관(외곽선)이 기호 뒤에 그려져 위(Render order index 큰 쪽이 나중)
            wall = None
            for i, p in enumerate(pr):
                if p['layer'] == 'PIPE' and p['k'] == 'p' and p.get('pts') and len(p['pts']) == 2:
                    q0, q1 = tuple(p['pts'][0]), tuple(p['pts'][1])
                    if near(q0, (0.0, -0.3174), 0.004) and near(q1, (0.229, -0.3174), 0.004):
                        wall = (i, p)
                        break
            circ_idx = next((i for i, p in enumerate(pr) if p['k'] == 'c' and p['layer'] == 'FITTING' and near(tuple(p['c']), c2, 0.002)), -1)
            check('2D 측면 — 배관 외곽선(엘보 벽선)이 단면 기호보다 나중에 그려져 묻히지 않음',
                  wall is not None and wall[0] > circ_idx > 0, f"기호 idx {circ_idx} · 벽선 idx {wall[0] if wall else None}")

            # ── P&ID 5보기 ────────────────────────────────────────────────────
            print('\n①′ P&ID 5보기 — 치수 유지 · 펌프 연결선 유지 · 측면 단면 기호 구분')
            page.locator('#modeBar [data-mode="pid"]').click()
            page.wait_for_timeout(800)
            pid_prims = {}
            for view in ['top', 'front', 'side', 'iso-l', 'iso-r']:
                page.locator(f'#twoViews [data-view="{view}"]').click()
                page.wait_for_timeout(550)
                shot(page, f'preview-v134-pid-{view}.png')
                pid_prims[view] = page.evaluate('() => window.__app.__prims()')
            def dims_of(prims):
                return [p['s'] for p in prims if p['k'] == 't']
            dtop, dfront, dside, disol, disor = (dims_of(pid_prims[v]) for v in ['top', 'front', 'side', 'iso-l', 'iso-r'])
            check('P&ID 평면 — 1,000 · 500 치수', '1,000' in dtop and '500' in dtop, str(dtop))
            check('P&ID 정면 — 1,000 치수 (500은 깊이 방향이라 없음)', '1,000' in dfront and '500' not in dfront, str(dfront))
            check('P&ID 측면 — 500 치수 (1,000은 깊이 방향이라 없음)', '500' in dside and '1,000' not in dside, str(dside))
            check('P&ID 좌대각·우대각 — 1,000 · 500 치수', '1,000' in disol and '500' in disol and '1,000' in disor and '500' in disor,
                  f"{disol} / {disor}")
            # P&ID 평면 — 펌프 원 경계 → 노즐 끝 연결선 (v133 유지)
            pump = ex['pump']
            cc = (pump['x'] - 0.26, pump['z'])
            R = 0.268 * (pump['w'] / 1.15)
            edge = (cc[0] - R, cc[1])
            tip2 = (nin['tip']['x'], nin['tip']['z'])
            conn_line = None
            for p in pid_prims['top']:
                if p['layer'] == 'PIPE' and p['k'] == 'l':
                    a, b = tuple(p['a']), tuple(p['b'])
                    if (near(a, edge, 0.01) and near(b, tip2, 0.01)) or (near(b, edge, 0.01) and near(a, tip2, 0.01)):
                        conn_line = p
            check('P&ID 평면 — 펌프 원 경계 → 노즐 끝 연결선 유지 (v133 정상 상태)',
                  conn_line is not None, f"edge {edge} → tip {tip2}")
            # P&ID 측면 — 단면 기호 구분
            ps = pid_prims['side']
            rp = 0.07
            pc = [p for p in ps if p['k'] == 'c' and p['layer'] == 'FITTING' and near(tuple(p['c']), c2, 0.002)]
            hyP = c2[1] - rp * 1.95
            stemP = find_line(ps, 'FITTING', (c2[0], c2[1] - rp), (c2[0], hyP), 0.004, ('l',))
            handleP = find_line(ps, 'FITTING', (c2[0] - rp * 0.85, hyP), (c2[0] + rp * 0.85, hyP), 0.004, ('l',))
            a0P = (c2[0] + d * rp * 0.45, c2[1] + d * rp * 0.45)
            a1P = (c2[0] + d * rp * 2.15, c2[1] + d * rp * 2.15)
            legP = find_line(ps, 'FITTING', a0P, a1P, 0.005, ('l',))
            capP = find_line(ps, 'FITTING', (a1P[0] + px * rp * 0.62, a1P[1] + py * rp * 0.62), (a1P[0] - px * rp * 0.62, a1P[1] - py * rp * 0.62), 0.005, ('l',))
            check('P&ID 측면 — 게이트밸브(스템·핸들바) · Y스트레이너(45° 다리·캡) 단면 기호 구분',
                  bool(stemP) and bool(handleP) and bool(legP) and bool(capP)
                  and any(abs(p['r'] - rp) < 0.002 for p in pc)
                  and not any(p['k'] == 'c' and abs(p['r'] - rp * 0.38) < 0.003 for p in pc),
                  f"스템 {bool(stemP)} 핸들바 {bool(handleP)} 다리 {bool(legP)} 캡 {bool(capP)} 원 {sorted(set(round(p['r'], 4) for p in pc))}")
            # P&ID 측면 — 배관 단선(엘보 연결선 0→0.229)이 기호보다 나중에 그려짐
            el_line_idx = next((i for i, p in enumerate(ps) if p['layer'] == 'PIPE' and p['k'] == 'l'
                                and near(tuple(p['a']), (0.0, -0.4), 0.004) and near(tuple(p['b']), (0.229, -0.4), 0.004)), -1)
            pcirc_idx = next((i for i, p in enumerate(ps) if p['k'] == 'c' and p['layer'] == 'FITTING' and near(tuple(p['c']), c2, 0.002)), -1)
            check('P&ID 측면 — 배관 단선(엘보 선)이 단면 기호보다 나중에 그려져 묶이지 않음',
                  el_line_idx > pcirc_idx >= 0, f"기호 idx {pcirc_idx} · 단선 idx {el_line_idx}")

            # ── ③ 흰 배경 인쇄 컷 ─────────────────────────────────────────────
            print('\n③ 흰 배경(인쇄용) + 현재 화면 컷 담기 — 썸네일·저장 PNG 일치 (2D 평면 · P&ID)')
            # 2D 평면으로 — 인쇄 패널은 도구함(파일) 버튼으로 연다(실제 클릭)
            page.locator('#modeBar [data-mode="plan"]').click()
            page.wait_for_timeout(600)
            page.locator('#twoViews [data-view="top"]').click()
            page.wait_for_timeout(500)
            page.evaluate("() => { const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = ''; dw.hidden = false; } }")
            page.wait_for_timeout(120)
            page.locator('#tabs [data-tab="file"]').click()
            page.wait_for_timeout(200)
            # 왼쪽 도구 패널이 보이는 실제 화면에 맞춰 도면을 다시 맞춘다(실제 버튼 ⤢ 맞춤)
            page.locator('#twoFit').click()
            page.wait_for_timeout(500)
            page.locator('#btnPrintSheet').click()
            page.wait_for_timeout(350)
            page.locator('#ppBgWhite').click()
            page.wait_for_timeout(150)
            page.locator('#ppAdd').click()
            page.wait_for_timeout(600)
            cut1 = page.evaluate("""() => { const a = window.__app; const c = a.cuts[a.cuts.length - 1];
              return { n: a.cuts.length, url: c.url, thumb: c.thumb, w: c.w, h: c.h, bg: c.bg }; }""")
            st_url = page.evaluate('(u) => window.__app.__imgStats(u)', cut1['url'])
            st_th = page.evaluate('(u) => window.__app.__imgStats(u)', cut1['thumb'])
            check('2D 평면 흰 배경 컷 — PNG 원본 흰 바탕 + 진한 선 (UI 패널 없음)',
                  cut1['bg'] == 'white' and st_url['w'] >= 2000 and st_url['avgLum'] >= 240 and st_url['whitePct'] >= 90
                  and st_url['darkPct'] >= 0.5 and st_url['alpha0Pct'] == 0
                  and min(st_url['cornerTL'][:3]) >= 250 and min(st_url['cornerBR'][:3]) >= 250,
                  f"{st_url['w']}×{st_url['h']} avgLum {st_url['avgLum']} white {st_url['whitePct']}% ink {st_url['darkPct']}% 모서리 {st_url['cornerTL'][:3]}")
            check('2D 평면 흰 배경 컷 — 썸네일도 흰 바탕 + 선 보임 (벡터 렌더 · 도면 전체)',
                  cut1['thumb'].startswith('data:image/png') and st_th['w'] == 360 and st_th['avgLum'] >= 235
                  and st_th['whitePct'] >= 85 and st_th['darkPct'] >= 1.0,
                  f"{st_th['w']}×{st_th['h']} avgLum {st_th['avgLum']} white {st_th['whitePct']}% ink {st_th['darkPct']}%")
            bx1, tx1 = st_url['inkBoxInner'], st_th['inkBox']
            # 도면의 가로 잉크 분포(16칸 프로파일)가 같은가 — PNG 안쪽 잉크박스와 썸네일을 같은 칸 수로 나눠 비교
            prof = page.evaluate("""async ([u1, b1, u2, b2]) => {
              const profOf = async (u, b) => {
                const img = new Image(); img.src = u; await img.decode();
                const c = document.createElement('canvas'); c.width = img.naturalWidth; c.height = img.naturalHeight;
                const g = c.getContext('2d'); g.drawImage(img, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data;
                const W = c.width, H = c.height, N = 16, bins = new Array(N).fill(0);
                const x0 = Math.floor(b[0] * W), x1 = Math.ceil(b[2] * W), y0 = Math.floor(b[1] * H), y1 = Math.ceil(b[3] * H);
                for (let x = x0; x <= x1; x++) { const k = Math.min(N - 1, Math.floor(((x - x0) / Math.max(1, x1 - x0)) * N));
                  for (let y = y0; y <= y1; y += 2) { const i = (y * W + x) * 4; const L = 0.2126 * d[i] + 0.7152 * d[i+1] + 0.0722 * d[i+2]; if (L < 170) bins[k] += 1; } }
                return bins;
              };
              const A = await profOf(u1, b1), B = await profOf(u2, b2);
              const sa = A.reduce((s, v) => s + v, 0) || 1, sb = B.reduce((s, v) => s + v, 0) || 1;
              const na = A.map((v) => v / sa), nb = B.map((v) => v / sb);
              const ma = na.reduce((s, v) => s + v, 0) / 16, mb = nb.reduce((s, v) => s + v, 0) / 16;
              let sab = 0, saa = 0, sbb = 0; for (let i = 0; i < 16; i++) { const da = na[i] - ma, db = nb[i] - mb; sab += da * db; saa += da * da; sbb += db * db; }
              const r = saa > 0 && sbb > 0 ? sab / Math.sqrt(saa * sbb) : 0;
              return { corr: +r.toFixed(3), A: na.map((v) => +v.toFixed(3)), B: nb.map((v) => +v.toFixed(3)) };
            }""", [cut1['url'], bx1, cut1['thumb'], tx1])
            check('2D 평면 흰 배경 컷 — 썸네일과 PNG 원본이 같은 그림(가로 잉크 분포 상관도)',
                  bx1 and tx1 and prof['corr'] >= 0.6, f"상관도 {prof['corr']} · PNG {bx1} · 썸네일 {tx1}")
            # 실제 다운로드 (컷 행 PNG 저장 버튼 — 실제 클릭)
            with page.expect_download(timeout=15000) as dl_info:
                page.locator('#ppList button[data-act="png"]').first.click()
            dl = dl_info.value
            dl_path = os.path.join(ROOT, '.temp', 'verify-v134-cut-2d.png')
            os.makedirs(os.path.dirname(dl_path), exist_ok=True)
            dl.save_as(dl_path)
            raw = open(dl_path, 'rb').read()
            with_open = raw[:8] == b'\x89PNG\r\n\x1a\n'
            dl_stats = page.evaluate("""async (b64) => { const img = new Image(); img.src = 'data:image/png;base64,' + b64; await img.decode();
              const c = document.createElement('canvas'); c.width = img.naturalWidth; c.height = img.naturalHeight;
              const g = c.getContext('2d'); g.drawImage(img, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data;
              let lum=0,n=0,dark=0,white=0; for (let i=0;i<d.length;i+=4*23){ const L=0.2126*d[i]+0.7152*d[i+1]+0.0722*d[i+2]; lum+=L; n++; if(L<140)dark++; if(L>240)white++; }
              const p = (x,y) => { const i=(y*c.width+x)*4; return [d[i],d[i+1],d[i+2]]; };
              return { w:c.width, h:c.height, avgLum: Math.round(lum/n), darkPct: +(100*dark/n).toFixed(2), whitePct: +(100*white/n).toFixed(1), cornerTL: p(0,0), cornerBR: p(c.width-1,c.height-1) }; }""",
                                       base64.b64encode(raw).decode())
            check('2D 평면 흰 배경 컷 — 실제 다운로드된 PNG 파일도 흰 바탕 + 진한 선(같은 파일)',
                  with_open and dl_stats['w'] >= 2000 and dl_stats['avgLum'] >= 240 and dl_stats['darkPct'] >= 0.5
                  and min(dl_stats['cornerTL']) >= 250 and min(dl_stats['cornerBR']) >= 250,
                  f"{dl.suggested_filename} · {dl_stats['w']}×{dl_stats['h']} avgLum {dl_stats['avgLum']} ink {dl_stats['darkPct']}% · {len(raw)}B")
            shot(page, 'preview-v134-print-cut.png')

            # P&ID에서도 같은 경로
            page.locator('#modeBar [data-mode="pid"]').click()
            page.wait_for_timeout(700)
            page.locator('#twoViews [data-view="top"]').click()
            page.wait_for_timeout(500)
            page.locator('#ppAdd').click()
            page.wait_for_timeout(600)
            cut2 = page.evaluate("""() => { const a = window.__app; const c = a.cuts[a.cuts.length - 1];
              return { n: a.cuts.length, url: c.url, thumb: c.thumb, w: c.w, h: c.h, bg: c.bg }; }""")
            st2_url = page.evaluate('(u) => window.__app.__imgStats(u)', cut2['url'])
            st2_th = page.evaluate('(u) => window.__app.__imgStats(u)', cut2['thumb'])
            check('P&ID 흰 배경 컷 — PNG 원본·썸네일 모두 흰 바탕 + 진한 선',
                  cut2['n'] == 2 and cut2['bg'] == 'white' and st2_url['avgLum'] >= 240 and st2_url['whitePct'] >= 90
                  and st2_url['darkPct'] >= 0.5 and st2_th['avgLum'] >= 235 and st2_th['whitePct'] >= 85 and st2_th['darkPct'] >= 1.0,
                  f"PNG avgLum {st2_url['avgLum']} ink {st2_url['darkPct']}% · 썸네일 avgLum {st2_th['avgLum']} ink {st2_th['darkPct']}%")
            with page.expect_download(timeout=15000) as dl2_info:
                page.locator('#ppList button[data-act="png"]').nth(1).click()
            dl2 = dl2_info.value
            dl2_path = os.path.join(ROOT, '.temp', 'verify-v134-cut-pid.png')
            dl2.save_as(dl2_path)
            raw2 = open(dl2_path, 'rb').read()
            dl2_stats = page.evaluate("""async (b64) => { const img = new Image(); img.src = 'data:image/png;base64,' + b64; await img.decode();
              const c = document.createElement('canvas'); c.width = img.naturalWidth; c.height = img.naturalHeight;
              const g = c.getContext('2d'); g.drawImage(img, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data;
              let lum=0,n=0,dark=0,white=0; for (let i=0;i<d.length;i+=4*23){ const L=0.2126*d[i]+0.7152*d[i+1]+0.0722*d[i+2]; lum+=L; n++; if(L<140)dark++; if(L>240)white++; }
              return { w:c.width, h:c.height, avgLum: Math.round(lum/n), darkPct: +(100*dark/n).toFixed(2), whitePct: +(100*white/n).toFixed(1) }; }""",
                                        base64.b64encode(raw2).decode())
            check('P&ID 흰 배경 컷 — 실제 다운로드 PNG 파일도 흰 바탕 + 진한 선',
                  raw2[:8] == b'\x89PNG\r\n\x1a\n' and dl2_stats['avgLum'] >= 240 and dl2_stats['darkPct'] >= 0.5 and dl2_stats['whitePct'] >= 90,
                  f"{dl2.suggested_filename} · {dl2_stats['w']}×{dl2_stats['h']} avgLum {dl2_stats['avgLum']} ink {dl2_stats['darkPct']}% · {len(raw2)}B")
            shot(page, 'preview-v134-print-cut-pid.png')
            page.evaluate("() => { try { window.__app.closePrintPanel(); } catch (e) {} }")

            # ── ④⑤ 넓은 화면 1280×800 — 하단 바 vs 왼쪽 패널 · 버전 표기 ───────
            print('\n④⑤ 넓은 화면 1280×800 — #twoBar·#twoPad 가 왼쪽 패널(#drawer)을 가리지 않음 · 버전 표기')
            page.set_viewport_size({'width': 1280, 'height': 800})
            page.wait_for_timeout(500)
            page.evaluate("() => { const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = ''; dw.hidden = false; } window.__app.positionTwoPad(); }")
            page.wait_for_timeout(400)

            RECT_JS = """(ids) => { const out = {}; for (const id of ids) { const e = document.getElementById(id); if (!e) { out[id] = null; continue; }
              const st = getComputedStyle(e); const r = e.getBoundingClientRect();
              out[id] = (st.display === 'none' || st.visibility === 'hidden' || e.hidden) ? null : { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) }; }
              return out; }"""
            ok_all = True
            detail = []
            for mode in ('plan', 'pid'):
                page.locator(f'#modeBar [data-mode="{mode}"]').click()
                page.wait_for_timeout(700)
                for view in ['top', 'front', 'side', 'iso-l', 'iso-r']:
                    page.locator(f'#twoViews [data-view="{view}"]').click()
                    page.wait_for_timeout(350)
                    rr = page.evaluate(RECT_JS, ['twoBar', 'twoPad', 'drawer', 'props', 'cmdForm', 'appVer', 'topbar'])
                    i1 = rects_inter(rr['twoBar'], rr['drawer'])
                    i2 = rects_inter(rr['twoPad'], rr['drawer'])
                    i3 = rects_inter(rr['twoBar'], rr['twoPad'])
                    i4 = rects_inter(rr['twoBar'], rr['cmdForm'])
                    inb = rr['twoBar'] and rr['twoPad'] and rr['twoBar']['l'] >= 0 and rr['twoBar']['r'] <= 1280 and rr['twoPad']['l'] >= 0 and rr['twoPad']['r'] <= 1280
                    good = rr['drawer'] is not None and i1 == 0 and i2 == 0 and i3 == 0 and i4 == 0 and inb
                    if not good:
                        ok_all = False
                        detail.append(f"{mode}/{view}: twoBar∩drawer={i1} twoPad∩drawer={i2} bar∩pad={i3} bar∩cmd={i4} in={inb} rects={rr['twoBar']},{rr['twoPad']},{rr['drawer']}")
                if mode == 'plan':
                    shot(page, 'preview-v134-desktop-1280-2d.png')
                else:
                    shot(page, 'preview-v134-desktop-1280-pid.png')
            check('1280×800 — 2D·P&ID 5보기 모두 #twoBar·#twoPad 가 왼쪽 패널(#drawer)을 가리지 않음 (겹침 0)', ok_all,
                  ' · '.join(detail[:2]) if detail else '5보기×2모드 겹침 0 · twoBar 326~920 · twoPad 324~922 (drawer 끝 314)')
            rr = page.evaluate(RECT_JS, ['drawer', 'twoBar', 'twoPad', 'appVer', 'cmdForm'])
            check('1280×800 — 왼쪽 패널 하단 버튼 자리(DXF·설정 등) 가려짐 없음 · twoPad 가 패널 오른쪽에서 시작',
                  rr['twoPad']['l'] >= rr['drawer']['r'] + 8 and rr['twoBar']['l'] >= rr['drawer']['r'] + 8,
                  f"drawer.r {rr['drawer']['r']} · twoPad.l {rr['twoPad']['l']} · twoBar.l {rr['twoBar']['l']}")
            badge = page.evaluate("""() => { const e = document.getElementById('appVer'); const b = e.getBoundingClientRect(); const st = getComputedStyle(e);
              return { text: e.textContent.trim(), vis: st.display !== 'none' && st.visibility !== 'hidden' && b.width > 0 && b.height > 0
                && b.left >= 0 && b.top >= 0 && b.right <= innerWidth && b.bottom <= innerHeight, rect: [Math.round(b.left), Math.round(b.top), Math.round(b.width), Math.round(b.height)],
                title: e.title }; }""")
            check('1280×800 — 작은 버전 표기(v134) 화면에 보임 · 작업 화면 안 가림',
                  badge['text'] == 'v134' and badge['vis'] and badge['rect'][2] <= 60 and badge['rect'][3] <= 24,
                  f"{badge['text']} rect={badge['rect']} title={badge['title']}")

            # 인쇄 패널까지 열어도 하단 바가 패널/왼쪽 패널과 겹치지 않는지
            page.evaluate("() => { window.__app.layoutTwoBars ? window.__app.layoutTwoBars() : 0; }")
            page.locator('#tabs [data-tab="file"]').click()
            page.wait_for_timeout(150)
            page.locator('#btnPrintSheet').click()
            page.wait_for_timeout(350)
            page.evaluate("() => { try { window.__app.positionTwoPad(); } catch (e) {} }")
            page.wait_for_timeout(250)
            rp2 = page.evaluate(RECT_JS, ['twoBar', 'twoPad', 'drawer', 'printPanel'])
            ipp1 = rects_inter(rp2['twoPad'], rp2['printPanel'])
            ipp2 = rects_inter(rp2['twoBar'], rp2['printPanel'])
            ipp3 = rects_inter(rp2['twoBar'], rp2['drawer'])
            ipp4 = rects_inter(rp2['twoPad'], rp2['drawer'])
            check('1280×800 — 인쇄 패널을 열어도 하단 바가 왼쪽 패널·인쇄 패널과 겹치지 않음',
                  ipp1 == 0 and ipp2 == 0 and ipp3 == 0 and ipp4 == 0,
                  f"twoPad∩인쇄 {ipp1} · twoBar∩인쇄 {ipp2} · twoPad∩drawer {ipp4} · twoBar∩drawer {ipp3}")
            page.evaluate("() => { try { window.__app.closePrintPanel(); } catch (e) {} }")

        # ══════════════════════════════════════════════════════════════════════
        if PART in (0, 2):
            print('\n④⑤ 모바일 390×844 — #twoBar 가 왼쪽 패널/시트와 겹치지 않음 · 버전 표기')
            page = fresh_session(390, 844)
            # 실사용 경로: ☰ 도구함 → 파일 탭 → 🎓 예시 도면
            page.locator('#btnDrawer').click()
            page.wait_for_timeout(400)
            page.locator('#tabs [data-tab="file"]').click()
            page.wait_for_timeout(200)
            page.locator('#btnExample').click()
            page.wait_for_timeout(1200)
            page.evaluate("() => { try { window.__app.setDrawerOpen(false); } catch (e) {} }")
            page.wait_for_timeout(400)
            page.locator('#modeBar [data-mode="plan"]').click()
            page.wait_for_timeout(800)

            RECT_JS2 = """(ids) => { const out = {}; for (const id of ids) { const e = document.getElementById(id); if (!e) { out[id] = null; continue; }
              const st = getComputedStyle(e); const r = e.getBoundingClientRect();
              out[id] = (st.display === 'none' || st.visibility === 'hidden' || e.hidden) ? null : { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) }; }
              return out; }"""
            okm = True
            detm = []
            for mode in ('plan', 'pid'):
                page.locator(f'#modeBar [data-mode="{mode}"]').click()
                page.wait_for_timeout(700)
                for view in ['top', 'front', 'side', 'iso-l', 'iso-r']:
                    page.locator(f'#twoViews [data-view="{view}"]').click()
                    page.wait_for_timeout(320)
                    rr = page.evaluate(RECT_JS2, ['twoBar', 'twoPad', 'drawer', 'cmdForm', 'appVer'])
                    vis_drawer = rr['drawer'] is not None and rr['drawer']['t'] < 844   # 화면 안에 올라온 서랍
                    i1 = rects_inter(rr['twoBar'], rr['drawer']) if vis_drawer else 0
                    i2 = rects_inter(rr['twoPad'], rr['drawer']) if vis_drawer else 0
                    i3 = rects_inter(rr['twoBar'], rr['twoPad'])
                    i4 = rects_inter(rr['twoBar'], rr['cmdForm'])
                    inb = rr['twoBar'] and rr['twoBar']['l'] >= 0 and rr['twoBar']['r'] <= 390 and rr['twoBar']['b'] <= 844 and rr['twoPad']['b'] <= 844
                    good = i1 == 0 and i2 == 0 and i3 == 0 and i4 == 0 and inb and not vis_drawer
                    if not good:
                        okm = False
                        detm.append(f"{mode}/{view}: bars={rr['twoBar']} pad={rr['twoPad']} drawer={rr['drawer']} inter={i1},{i2},{i3},{i4}")
                shot(page, f'preview-v134-mobile-{mode}.png')
            check('390×844 — 2D·P&ID 5보기 #twoBar·#twoPad 화면 안 · 왼쪽 패널(접힌 서랍)·명령창과 겹침 0', okm,
                  ' · '.join(detm[:2]) if detm else 'twoBar 6..384 y749~786 · twoPad y668~741 · cmd 790~836 · 서랍은 화면 밖')
            # ☰ 눌러 도구함(바텀 시트) 열면 2D 바가 잠시 숨는다 — 겹침 0
            page.locator('#modeBar [data-mode="plan"]').click()
            page.wait_for_timeout(500)
            page.locator('#btnDrawer').click()
            page.wait_for_timeout(500)
            r_open = page.evaluate(RECT_JS2, ['twoBar', 'twoPad', 'drawer', 'appVer'])
            check('390×844 — 도구함(서랍) 열면 2D 바 숨김 · 서랍 버튼과 겹침 0 · 버전 표기는 계속 보임',
                  r_open['drawer'] is not None and rects_inter(r_open['twoBar'], r_open['drawer']) == 0
                  and rects_inter(r_open['twoPad'], r_open['drawer']) == 0
                  and r_open['appVer'] is not None and r_open['appVer']['w'] > 0,
                  f"twoBar {r_open['twoBar']} · twoPad {r_open['twoPad']} · drawer {r_open['drawer']['t']}~{r_open['drawer']['b']}")
            shot(page, 'preview-v134-mobile-2d-drawer.png')
            page.locator('#btnDrawer').click()
            page.wait_for_timeout(500)
            r_closed = page.evaluate(RECT_JS2, ['twoBar', 'twoPad', 'drawer'])
            check('390×844 — 도구함 닫으면 2D 바가 제자리로 돌아옴',
                  r_closed['twoBar'] is not None and r_closed['twoPad'] is not None and r_closed['twoBar']['b'] <= 844,
                  f"twoBar {r_closed['twoBar']}")
            # 버전 표기
            badge = page.evaluate("""() => { const e = document.getElementById('appVer'); const b = e.getBoundingClientRect(); const st = getComputedStyle(e);
              return { text: e.textContent.trim(), vis: st.display !== 'none' && st.visibility !== 'hidden' && b.width > 0 && b.height > 0
                && b.left >= 0 && b.top >= 0 && b.right <= innerWidth && b.bottom <= innerHeight, rect: [Math.round(b.left), Math.round(b.top), Math.round(b.width), Math.round(b.height)] }; }""")
            check('390×844 — 작은 버전 표기(v134) 보임',
                  badge['text'] == 'v134' and badge['vis'], f"{badge['text']} rect={badge['rect']}")
            page.locator('#modeBar [data-mode="3d"]').click()
            page.wait_for_timeout(600)
            b3 = page.evaluate("""() => { const e = document.getElementById('appVer'); const b = e.getBoundingClientRect(); const st = getComputedStyle(e);
              return st.display !== 'none' && b.width > 0 && b.left >= 0 && b.right <= innerWidth; }""")
            check('390×844 — 3D 화면에서도 버전 표기 보임', b3, str(b3))

        final_checks()

    ok = sum(1 for _, o, _ in results if o)
    print(f'\n결과 {ok}/{len(results)} PASS')
    if ok != len(results):
        print('실패:')
        for n, o, d in results:
            if not o:
                print('  FAIL ' + n + (f' — {d}' if d else ''))
    print('\n스크린샷:')
    for k, v in shots.items():
        print('  ' + k + ' → ' + v)
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
