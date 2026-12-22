#!/usr/bin/env python3
"""이지배관 v154(v1.0.65 · versionCode 67) 검증 — 실제 간섭만 우회(과민 50mm 마진 제거) · 우회 이유 표시 · 직선 후보 보장.

사용자 제보 2026-12-22 10:54·10:57 (사진 34884·34886·34888·34890):
  `"걸리는게 없는데 왜 자꾸 뭘 피해가는거야"` · `"가까워도 실제 걸리는게 아니면 우회하지않게 해줘"`
  ① `linkObstacles`·`routeCollision` margin 0.05(50mm) → 0.002(2mm): 5~49mm 여유로 스쳐 지나는 근접 배관·장비를
     충돌로 보지 않는다(실제 외경 합이 겹칠 때만 충돌).
  ② 직선(또는 더 짧은 직교) 후보가 실제로 걸려 우회로가 1순위가 되면 `#linkBarInfo` 에 `↪ PL-160 … 피함` +
     짧은 토스트로 어떤 부품을 피했는지 표시. 충돌 없이 곧게 가면 표시하지 않음.
  ③ 실제 간섭으로 우회로가 1순위여도 직선 [A,B] 후보는 '🔀 다른 길' 바로 다음(2번째)에 남아 한 번에 돌려볼 수 있다.

  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v154.py [--browser-only]
"""
import functools
import hashlib
import http.server
import json
import math
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

PORT = 8998
ROOT = '/workspace/projects/smile-piping-3d'
VER = '1.0.65'
CODE = 67
WEB = 'v154'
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
  window.__three = await import('./vendor/three.module.js');
  const stUrl = performance.getEntriesByType('resource').map((e) => e.name).find((n) => n.includes('/js/store.js')) || './js/store.js';
  window.__store = await import(stUrl);
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  a.propsGuardUntil = 0; a.propsGhostUntil = 0;
  const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
  hide(['#drawer', '#viewHud', '#hud', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#drawHud', '#handTip']);
  if (a.cmdMarker) a.cmdMarker.visible = false;
  window.__camAt = (x, y, z, tx, ty, tz) => { const a = window.__app; a.camAnim = null;
    a.camera.position.set(x, y, z); a.controls.target.set(tx, ty, tz); a.controls.update(); a.markDirty && a.markDirty(); };
  window.__screenOf = (p) => { const r = a.renderer.domElement.getBoundingClientRect();
    const v = new window.__three.Vector3(p.x, p.y, p.z).project(a.camera);
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height }; };
  window.__tapAt = (p) => { const s = window.__screenOf(p); window.__app.handleCanvasTap({ clientX: s.x, clientY: s.y }); return s; };
  window.__toast = () => { const els = document.querySelectorAll('#toastHost .toast'); return els.length ? els[els.length - 1].textContent : ''; };
  window.__d3 = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z);
  window.__resetDraw = (opt) => {
    const o = opt || {};
    try { a.closeModal(); } catch (e) {}
    a.cancelLinkRoute && a.cancelLinkRoute(); a.clearSelection && a.clearSelection(); a.setMode('3d', true);
    a.state.equipment = []; a.state.pipes = []; a.state.notes = [];
    a.dirFrame = 'plan';
    a.cmdBore = o.bore || '80A'; a.cmdConn = 'none'; a.cmdMaterial = 'carbon';
    a.cmdAxis = 'x'; a.cmdSign = 1; a.cmdRot = 0;
    a.lastDirV = null; a.pending = null; a.fitAuto = false;
    a.diag45 = false;
    a.setCmdCursor({ x: 0, y: 0, z: 0 }, true);
    a.undoStack.length = 0;
    a.rebuild && a.rebuild();
  };
  // ── v154 씬 — 80A 배관 끝(A) ↔ TE-123 티 분기구(B) 맞은편 (v153 ⑤ 씬 + 근접/관통 배관) ──────────
  //  mode 'near' : 직선 경로 위 25mm · 옆 30mm · 위(수직 끝) 20mm — 모두 50mm 마진 안쪽, 실제 미접촉
  //  mode 'real' : 직선 경로 한가운데를 80A 수직 배관이 실제로 관통
  window.__scene154 = (mode) => {
    const st = window.__store;
    window.__resetDraw({});
    const OD = 0.0891;   // 80A 외경
    const P1 = st.makePipe({ name: 'PL-101 80A 배관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: -1.2, y: 1.0, z: 0 }, { x: 0, y: 1.0, z: 0 }] });
    const v0w = st.makeEquipment('valve', { bore: '80A', axis: 'y', x: 0, y: 1.0, z: 0 }).w;
    const valve = st.makeEquipment('valve', { name: 'GV-101 게이트밸브', bore: '80A', axis: 'y', x: 0, y: 1.0 + v0w / 2, z: 0 });
    const vf = st.equipConnectFaces(valve);
    const vTop = vf.find((f) => f.axis.y > 0.5);
    const P2 = st.makePipe({ name: 'PL-102 상부 배관', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: vTop.tip.x, y: vTop.tip.y, z: vTop.tip.z }, { x: vTop.tip.x, y: vTop.tip.y + 0.5, z: vTop.tip.z }] });
    let tee = null, br = null;
    for (const brn of ['front', 'back']) {
      const t = st.makeEquipment('tee', { name: 'TE-123 티 분기관', bore: '80A', bore1: '80A', bore2: '80A', x: 1.5, y: 1.0, z: 0, rot: 90, branch: brn });
      const b = st.teePorts(t).find((p) => p.nid === 'branch');
      if (b.axis.x < -0.5) { tee = t; br = b; break; }
    }
    const tp = st.teePorts(tee);
    const runA = tp.find((p) => p.nid === 'runA'), runB = tp.find((p) => p.nid === 'runB');
    const R1 = st.makePipe({ name: 'PL-103', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: runA.tip.x, y: runA.tip.y, z: runA.tip.z }, { x: runA.tip.x, y: runA.tip.y, z: runA.tip.z + 0.7 }] });
    const R2 = st.makePipe({ name: 'PL-104', bore: '80A', material: 'carbon', conn: 'none',
      points: [{ x: runB.tip.x, y: runB.tip.y, z: runB.tip.z }, { x: runB.tip.x, y: runB.tip.y, z: runB.tip.z - 0.7 }] });
    const pump = st.makeEquipment('pump', { name: 'P-101 펌프', x: 1.5, y: 0, z: 0.7, rot: 0 });
    a.state.pipes.push(P1, P2, R1, R2);
    a.state.equipment.push(valve, tee, pump);
    const near = [];
    if (mode === 'near') {
      // 위로 25mm 평행, 옆(+Z)으로 30mm 평행, 위에서 끝이 20mm 위에 멈추는 수직 배관
      near.push(st.makePipe({ name: 'PL-150 근접 상부 배관', bore: '80A', material: 'carbon', conn: 'none',
        points: [{ x: 0.55, y: 1.0 + OD + 0.025, z: 0 }, { x: 1.15, y: 1.0 + OD + 0.025, z: 0 }] }));
      near.push(st.makePipe({ name: 'PL-151 근접 옆 배관', bore: '80A', material: 'carbon', conn: 'none',
        points: [{ x: 0.2, y: 1.0, z: OD + 0.030 }, { x: 1.1, y: 1.0, z: OD + 0.030 }] }));
      near.push(st.makePipe({ name: 'PL-152 근접 수직 배관', bore: '80A', material: 'carbon', conn: 'none',
        points: [{ x: 0.35, y: 1.0 + OD + 0.020, z: 0 }, { x: 0.35, y: 1.9, z: 0 }] }));
      a.state.pipes.push(...near);
    } else if (mode === 'real') {
      const block = st.makePipe({ name: 'PL-160 가로막는 배관', bore: '80A', material: 'carbon', conn: 'none',
        points: [{ x: 0.7, y: 0.4, z: 0 }, { x: 0.7, y: 1.6, z: 0 }] });
      a.state.pipes.push(block);
    }
    a.rebuild();
    a.clearSelection();
    window.__A = { x: 0, y: 1.0, z: 0 };
    window.__B = { ...br.tip };
    window.__camAt(0.9, 2.2, 2.6, 0.7, 1.02, 0);
    a.setCmdCursor({ ...window.__A }, true);
    a.cmdBore = '80A';
    a.setLinkMode(true);
    a.linkRoute = null;
    window.__nearIds = near.map((p) => p.id);
    return { A: window.__A, B: window.__B, OD };
  };
  // 근접 배관들과 직선 [A,B] 사이 실제 표면 여유(mm) — 20~35mm 이고 50mm 마진 안쪽인지 확인용
  window.__nearGaps = () => {
    const a = window.__app;
    const A = window.__A, B = window.__B;
    const dx = B.x - A.x, dy = B.y - A.y, dz = B.z - A.z;
    const L2 = dx * dx + dy * dy + dz * dz;
    const segDist = (p, q, s0, s1) => {
      const d1 = { x: q.x - p.x, y: q.y - p.y, z: q.z - p.z };
      const d2 = { x: s1.x - s0.x, y: s1.y - s0.y, z: s1.z - s0.z };
      const r = { x: p.x - s0.x, y: p.y - s0.y, z: p.z - s0.z };
      const aa = d1.x * d1.x + d1.y * d1.y + d1.z * d1.z;
      const ee = d2.x * d2.x + d2.y * d2.y + d2.z * d2.z;
      const ff = d2.x * r.x + d2.y * r.y + d2.z * r.z;
      let s, t;
      if (aa <= 1e-12 && ee <= 1e-12) return Math.hypot(r.x, r.y, r.z);
      if (aa <= 1e-12) { s = 0; t = Math.max(0, Math.min(1, ff / ee)); }
      else {
        const c = d1.x * r.x + d1.y * r.y + d1.z * r.z;
        if (ee <= 1e-12) { t = 0; s = Math.max(0, Math.min(1, -c / aa)); }
        else {
          const b2 = d1.x * d2.x + d1.y * d2.y + d1.z * d2.z;
          const den = aa * ee - b2 * b2;
          s = den !== 0 ? Math.max(0, Math.min(1, (b2 * ff - c * ee) / den)) : 0;
          t = (b2 * s + ff) / ee;
          if (t < 0) { t = 0; s = Math.max(0, Math.min(1, -c / aa)); }
          else if (t > 1) { t = 1; s = Math.max(0, Math.min(1, (b2 - c) / aa)); }
        }
      }
      const cx = p.x + d1.x * s, cy = p.y + d1.y * s, cz = p.z + d1.z * s;
      const ex = s0.x + d2.x * t, ey = s0.y + d2.y * t, ez = s0.z + d2.z * t;
      return Math.hypot(cx - ex, cy - ey, cz - ez);
    };
    return (window.__nearIds || []).map((id) => {
      const p = a.state.pipes.find((x) => x.id === id);
      if (!p) return { name: '?', gapMm: -1 };
      let d = Infinity;
      for (let i = 0; i < p.points.length - 1; i += 1) d = Math.min(d, segDist(A, B, p.points[i], p.points[i + 1]));
      return { name: p.name, gapMm: +((d - 0.0891) * 1000).toFixed(1), centerMm: +(d * 1000).toFixed(1) };
    });
  };
  // 장애물 상자의 여유 패딩(m) — margin 0.002 인지 확인용
  window.__obsPad = () => {
    const a = window.__app;
    const obs = a.linkObstacles('80A');
    const p = obs.find((o) => o.kind === 'pipe' && /PL-150/.test(o.name || ''))
      || obs.find((o) => o.kind === 'pipe');
    const e = obs.find((o) => o.kind === 'equipment');
    const pipePad = p ? +((p.box.max.y - Math.max(...p.segs.map((s) => Math.max(s[0].y, s[1].y))) - p.r - 0.04455)).toFixed(5) : null;
    const eqPad = e && e.rawBox ? +(e.rawBox.min.x - e.box.min.x - 0.04455).toFixed(5) : null;
    return { pipePad, eqPad, nObs: obs.length };
  };
  window.__lrInfo = () => {
    const a = window.__app; const lr = a.linkRoute;
    if (!lr) return { err: 'no linkRoute', toast: window.__toast() };
    const cands = lr.cands.map((c) => ({ n: c.points.length, el: (c.elbows || []).length, len: +(c.len || 0).toFixed(3),
      score: +(c.score || 0).toFixed(2), straight: !!c.straight, col: c.colCount || 0,
      hits: (c.colHits || []).map((h) => h.name), legBad: c.legBad || 0,
      p0: c.points[0] ? { x: +c.points[0].x.toFixed(3), y: +c.points[0].y.toFixed(3), z: +c.points[0].z.toFixed(3) } : null,
      p1: c.points[c.points.length - 1] ? { x: +c.points[c.points.length - 1].x.toFixed(3), y: +c.points[c.points.length - 1].y.toFixed(3), z: +c.points[c.points.length - 1].z.toFixed(3) } : null,
      pts: c.points.map((q) => ({ x: +q.x.toFixed(3), y: +q.y.toFixed(3), z: +q.z.toFixed(3) })) }));
    const infoEl = document.querySelector('#linkBarInfo');
    return { fromDir: lr.fromDir, toDir: lr.toDir, from: lr.from, target: lr.target.label, bore: lr.bore,
      cands, idx: lr.index, info: infoEl.textContent, title: infoEl.title,
      barHidden: document.querySelector('#linkBar').hidden,
      altDisabled: document.querySelector('#linkBarAlt').disabled,
      preview: !!a.linkPreviewObj, toast: window.__toast(), avoid: lr.avoid || null };
  };
  window.__clickAlt = () => { const b = document.querySelector('#linkBarAlt'); if (!b) return false; b.click(); return true; };
  window.__previewPts = () => { const o = window.__app.linkPreviewObj; if (!o || !o.geometry) return [];
    const arr = o.geometry.attributes.position.array; const out = [];
    for (let i = 0; i < arr.length; i += 3) out.push({ x: +arr[i].toFixed(3), y: +arr[i + 1].toFixed(3), z: +arr[i + 2].toFixed(3) });
    return out; };
}
"""

FRAME = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))"


def shot_ok(path, min_lum=8):
    try:
        from PIL import Image
        im = Image.open(path).convert('RGB')
        w, h = im.size
        crop = im.crop((int(w * 0.12), int(h * 0.10), int(w * 0.88), int(h * 0.82)))
        px = list(crop.resize((64, 64)).get_flattened_data())
        lum = [0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2] for p in px]
        m = sum(lum) / len(lum)
        return min_lum < m < 225
    except Exception:
        return True


def shot(page, name, retries=4, min_lum=8):
    path = os.path.join(ROOT, name)
    for i in range(retries):
        try:
            if i == 1:
                page.evaluate("() => { const a = window.__app; if (a.sceneLights && a.sceneLights.key) a.sceneLights.key.castShadow = false; a.markShadowDirty && a.markShadowDirty(); a.markDirty && a.markDirty(); }")
            page.evaluate(FRAME)
            page.wait_for_timeout(320 if i else 220)
            page.evaluate("() => { const a = window.__app; a.markDirty && a.markDirty(); }")
            page.wait_for_timeout(260)
            page.screenshot(path=path)
            if os.path.exists(path) and os.path.getsize(path) > 12000 and shot_ok(path, min_lum):
                return path
            print('   (스크린샷 빈 화면/어두움 — 다시', name, ')')
        except Exception as exc:
            print('   (스크린샷 재시도', name, str(exc)[:70], ')')
        page.wait_for_timeout(420)
    return path


def file_checks():
    print('\n⓪ 파일 — 버전 · 캐시 버스터 · esprima · APK/AAB · v154 표식')
    js_files = sorted(f for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
    try:
        import esprima
        bad = []
        for f in js_files:
            try:
                esprima.parseModule(open(os.path.join(ROOT, 'js', f), encoding='utf-8').read())
            except Exception as exc:
                bad.append(f + ':' + str(exc)[:60])
        check(f'js/*.js {len(js_files)}파일 esprima 구문 검사', len(js_files) == 13 and not bad,
              str(bad[:2]) if bad else f'{len(js_files)}개 OK')
    except ImportError:
        check('esprima 구문 검사', False, 'python esprima 없음')

    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    check('index.html ?v=154 2곳(css·main.js) · ?v=153 없음',
          idx.count('?v=154') == 2 and '?v=153' not in idx,
          f"v154={idx.count('?v=154')} v153={idx.count('?v=153')}")
    stale = [f for f in js_files if '?v=153' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    used = [f for f in js_files if '?v=154' in open(os.path.join(ROOT, 'js', f), encoding='utf-8').read()]
    check('js/*.js ?v=153 없음 · ?v=154 사용(6파일)', not stale and len(used) == 6,
          f'v154 {len(used)}개 · 구버전 {stale}')
    check('index.html 작은 버전 표기(#appVer · v154 · 웹 v154 · 앱 v1.0.65)',
          'id="appVer"' in idx and '>v154<' in idx and '웹 v154 · 앱 v1.0.65' in idx)

    vj = json.load(open(os.path.join(ROOT, 'version.json'), encoding='utf-8'))
    check('version.json 1.0.65 / 67 / v154',
          vj.get('versionName') == VER and vj.get('versionCode') == CODE and vj.get('webVersion') == WEB,
          f"{vj.get('versionName')} / {vj.get('versionCode')} / {vj.get('webVersion')}")
    apk = os.path.join(ROOT, vj.get('apk', ''))
    aab = os.path.join(ROOT, vj.get('aab', ''))
    apk_ok = os.path.exists(apk) and os.path.getsize(apk) == vj.get('apkBytes')
    md5 = hashlib.md5(open(apk, 'rb').read()).hexdigest() if os.path.exists(apk) else ''
    check('APK 존재·크기·MD5 일치', apk_ok and md5 == vj.get('apkMd5'),
          f"{vj.get('apk')} {os.path.getsize(apk) if os.path.exists(apk) else 0:,}B · md5 {md5}")
    check('AAB 존재·크기 일치', os.path.exists(aab) and os.path.getsize(aab) == vj.get('aabBytes'),
          f"{os.path.getsize(aab) if os.path.exists(aab) else 0:,}B")
    check('downloads/easypipe.apk = easypipe-v1.0.65.apk',
          os.path.exists(os.path.join(ROOT, 'downloads/easypipe.apk')) and os.path.exists(apk)
          and hashlib.md5(open(os.path.join(ROOT, 'downloads/easypipe.apk'), 'rb').read()).hexdigest() == vj.get('apkMd5'))

    dl = open(os.path.join(ROOT, 'download.html'), encoding='utf-8').read()
    check('download.html v1.0.65 링크 · 1.0.64 없음', 'easypipe-v1.0.65.apk' in dl and '1.0.64' not in dl)
    gr = open(os.path.join(ROOT, 'android-app/app/build.gradle.kts'), encoding='utf-8').read()
    check('build.gradle.kts versionCode 67 / 1.0.65',
          'versionCode = 67' in gr and 'versionName = "1.0.65"' in gr)
    logtxt = open(os.path.join(ROOT, 'docs/version-log.md'), encoding='utf-8').read()
    check('version-log v154(1.0.65) 항목', '| **154** | **1.0.65**' in logtxt)
    check('docs/android-app.md 최신 1.0.65 / 67', 'versionCode `67` · versionName `1.0.65`' in open(
        os.path.join(ROOT, 'docs/android-app.md'), encoding='utf-8').read())

    mn = open(os.path.join(ROOT, 'js/main.js'), encoding='utf-8').read()
    check('main.js v154 표식 — margin 0.002 ×2 · avoidOf · 피함 · 직선 2번째 유지 · 최단 후보 유지',
          mn.count('const margin = 0.002;') == 2 and 'res.avoidOf' in mn and '피함' in mn
          and 'res.splice(1, 0, c)' in mn and 'if (!res.includes(shortest) && res.length < 8) res.push(shortest);' in mn
          and mn.count('const margin = 0.05;') == 0)

    apk_badging = ''
    try:
        import subprocess
        a2 = '/workspace/.cache/android-build/sdk/build-tools/36.0.0/aapt2'
        if os.path.exists(a2):
            apk_badging = subprocess.run([a2, 'dump', 'badging', apk], capture_output=True, text=True).stdout[:200]
    except Exception:
        pass
    check('APK badging versionCode 67 / 1.0.65',
          "versionCode='67'" in apk_badging and "versionName='1.0.65'" in apk_badging,
          apk_badging.splitlines()[0][:90] if apk_badging else 'aapt2 없음')
    try:
        import zipfile
        z = zipfile.ZipFile(apk)
        m = z.read('assets/js/main.js').decode('utf-8')
        i2 = z.read('assets/index.html').decode('utf-8')
        check('APK assets — ?v=154 · v154 표식(avoidOf·0.002) · ?v=153 없음',
              '?v=154' in m and 'res.avoidOf' in m and 'const margin = 0.002;' in m
              and 'v154' in i2 and '?v=153' not in m and '?v=153' not in i2)
    except Exception as exc:
        check('APK assets 검사', False, str(exc)[:120])


def run_browser():
    handler = functools.partial(H, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{PORT}'

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                          has_touch=True, is_mobile=True, accept_downloads=True)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.fitAuto','off');}catch(e){}")
        pg = c.new_page()
        errs, perrs = [], []
        pg.on('console', lambda m: errs.append(m.text[:300]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: perrs.append(str(e)[:300]))
        pg.goto(f'{base}/index.html?v=154', wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        pg.evaluate("() => { try { localStorage.removeItem('smilePiping3D.dimsMode'); localStorage.removeItem('smilePiping3D.dimsAll'); localStorage.removeItem('smilePiping3D.cadView'); localStorage.removeItem('easypipe_dev_ad_free_v1'); localStorage.removeItem('smilePiping3D.autosave'); localStorage.removeItem('smilePiping3D.magnet'); localStorage.setItem('smilePiping3D.fitAuto','off'); } catch (e) {} }")
        pg.reload(wait_until='networkidle')
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(700)
        vp = pg.viewport_size
        check('뷰포트 390×844 모바일', vp['width'] == 390 and vp['height'] == 844, str(vp))
        pg.evaluate(SETUP)
        ver = pg.evaluate("() => ({ app: document.querySelector('#appVer').textContent, title: document.querySelector('#appVer').title })")
        check('페이지 #appVer v154 (title 웹 v154 · 앱 v1.0.65)', ver['app'] == 'v154' and '웹 v154 · 앱 v1.0.65' in ver['title'], str(ver))

        # ══════════════════════════════════════════════════════════════════
        print('\n① 과민 마진 제거 — 장애물 상자 여유 패딩 2mm (종전 50mm)')
        s0 = pg.evaluate("() => window.__scene154('near')")
        pg.wait_for_timeout(250)
        pad = pg.evaluate("() => window.__obsPad()")
        check('linkObstacles 80A — 배관 상자 패딩 == 0.002m (2mm) · 장비 상자 패딩 == 0.002m (종전 0.05)',
              pad['pipePad'] is not None and abs(pad['pipePad'] - 0.002) < 0.0005
              and pad['eqPad'] is not None and abs(pad['eqPad'] - 0.002) < 0.0005,
              f"pipePad={pad['pipePad']} eqPad={pad['eqPad']} nObs={pad['nObs']}")
        src = pg.evaluate("""async () => {
          const m = await (await fetch('./js/main.js?v=154')).text();
          return { two: (m.match(/const margin = 0\\.002;/g) || []).length,
            old: (m.match(/const margin = 0\\.05;/g) || []).length,
            avoid: m.includes('res.avoidOf'), ham: m.includes('피함') };
        }""")
        check('main.js — routeCollision·linkObstacles 둘 다 margin 0.002 · 종전 0.05 잔존 0 · avoidOf·`피함`',
              src['two'] == 2 and src['old'] == 0 and src['avoid'] and src['ham'], str(src))

        # ══════════════════════════════════════════════════════════════════
        print('\n② 근접 통과(20~35mm 여유, 실제 미접촉) — 충돌 0 · 우회 없이 직선 0엘보 1순위 · 피함 표시 없음')
        gaps = pg.evaluate("() => window.__nearGaps()")
        check('근접 배관 3개 실제 표면 여유 — 20~35mm (50mm 마진 안쪽 · 실제 미접촉 · 20/25/30mm)',
              len(gaps) == 3 and all(19.5 <= g['gapMm'] <= 35.5 for g in gaps)
              and sorted(g['gapMm'] for g in gaps)[0] >= 19.5,
              str(gaps))
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(400)
        lr = pg.evaluate("() => window.__lrInfo()")
        okn = 'err' not in lr
        if okn:
            c0 = lr['cands'][0]
            dAB = math.hypot(lr['from']['x'] - s0['B']['x'], lr['from']['y'] - s0['B']['y'], lr['from']['z'] - s0['B']['z'])
            check('1순위 = 직선 [A,B] (점 2개 · 엘보 0개 · straight) · 충돌 0 (colCount 0) · 길이 == A↔B',
                  lr['idx'] == 0 and c0['n'] == 2 and c0['el'] == 0 and c0['straight'] and c0['col'] == 0
                  and abs(c0['len'] - dAB) < 0.003,
                  f"c0={ {k: c0[k] for k in ['n','el','len','straight','col']} } dAB={dAB:.3f}")
            check('우회로 없음 — 1순위가 ㄷ자·U자 우회(via Y·Z·X)가 아니다 · 미리보기 점 2개(직선) · 후보 전체에서 직선이 1순위',
                  lr['preview'] and len(lr['cands']) >= 1
                  and all(not (c['n'] >= 4 or c['el'] >= 2) for c in lr['cands'][:1])
                  and len(pg.evaluate("() => window.__previewPts()")) == 2,
                  f"nCands={len(lr['cands'])} previewPts={len(pg.evaluate('() => window.__previewPts()'))}")
            check('#linkBarInfo — `피함`·`우회` 없음 (곧게 가면 우회 이유 표시 안 함) · 토스트도 `우회` 없음',
                  '피함' not in lr['info'] and '우회' not in lr['info'] and 'PL-150' not in lr['info']
                  and '우회' not in lr['toast'] and '🚧' not in lr['toast'],
                  f"info={lr['info']!r} toast={lr['toast']!r}")
            check('linkBarInfo — 엘보 표기 없음 · `1.41m` · 80A · TE-123 · 미리보기 바 표시',
                  '엘보' not in lr['info'] and '1.41m' in lr['info'] and '80A' in lr['info']
                  and 'TE-123' in lr['target'] and not lr['barHidden'],
                  f"info={lr['info']!r} target={lr['target']}")
            # 확정 → 직관 1개 · 엘보 0
            pipes0 = pg.evaluate("() => window.__app.state.pipes.length")
            eq0 = pg.evaluate("() => window.__app.state.equipment.length")
            pg.evaluate("() => window.__app.commitLinkRoute()")
            pg.wait_for_timeout(450)
            cj = pg.evaluate("""() => { const a = window.__app;
              const nw = a.state.pipes[a.state.pipes.length - 1];
              return { pipes: a.state.pipes.length, eq: a.state.equipment.length, npts: nw.points.length, bore: nw.bore,
                gA: window.__d3(nw.points[0], window.__A), gB: window.__d3(nw.points[nw.points.length - 1], window.__B),
                toast: window.__toast() }; }""")
            check('확정 → 새 직관 1개(점 2개 · 80A) · 엘보 추가 0 · 양끝 0.000m · 토스트에 우회/겹침 없음',
                  cj['pipes'] == pipes0 + 1 and cj['eq'] == eq0 and cj['npts'] == 2 and cj['bore'] == '80A'
                  and cj['gA'] < 0.001 and cj['gB'] < 0.001 and '엘보' not in cj['toast']
                  and '겹칩' not in cj['toast'] and '우회' not in cj['toast'],
                  f"pipes={cj['pipes']}/{pipes0} eq={cj['eq']}/{eq0} gA={cj['gA']:.5f} gB={cj['gB']:.5f} toast={cj['toast'][:70]}")
        else:
            check('근접 씬 미리보기', False, str(lr)[:200])

        # ══════════════════════════════════════════════════════════════════
        print('\n③ 실제 관통(PL-160 가로막는 배관) — 우회로 1순위 · 피한 부품 이름 표시 · 🔀 다른 길로 직선 후보 선택')
        s1 = pg.evaluate("() => window.__scene154('real')")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(400)
        lrb = pg.evaluate("() => window.__lrInfo()")
        okr = 'err' not in lrb
        if okr:
            c0 = lrb['cands'][0]
            straights = [(i, c) for i, c in enumerate(lrb['cands']) if c['straight']]
            check('1순위 = 충돌 없는 우회로 (직선 아님 · 엘보 ≥ 2 · col 0 · 길이 > 직선)',
                  lrb['idx'] == 0 and (not c0['straight']) and c0['el'] >= 2 and c0['col'] == 0
                  and c0['len'] > 1.5,
                  f"c0={ {k: c0[k] for k in ['n','el','len','straight','col']} }")
            check('직선 [A,B] 후보 — 후보 목록에 남아 있고(탈락 0) · col ≥ 1 · 걸린 부품 이름 = `PL-160 가로막는 배관`',
                  len(straights) >= 1 and straights[0][1]['col'] >= 1
                  and any('PL-160' in h for h in straights[0][1]['hits']),
                  f"straightIdx={[i for i, _ in straights]} hits={straights[0][1]['hits'] if straights else None} nCands={len(lrb['cands'])}")
            check('직선 후보는 🔀 다른 길 바로 다음(인덱스 1)에 배치 — 한 번에 돌려볼 수 있다',
                  len(straights) >= 1 and straights[0][0] == 1,
                  f"straightIdx={straights[0][0] if straights else None}")
            check('#linkBarInfo — `↪ PL-160 가로막는 배관 피함` 표시 · `80A` · 미리보기 바 표시',
                  '피함' in lrb['info'] and 'PL-160 가로막는 배관' in lrb['info'] and '80A' in lrb['info']
                  and not lrb['barHidden'] and lrb['preview'],
                  f"info={lrb['info']!r}")
            check('짧은 토스트 — `🚧 PL-160 가로막는 배관` 걸려 우회 · `🔀 다른 길` 안내',
                  '🚧' in lrb['toast'] and 'PL-160' in lrb['toast'] and '우회' in lrb['toast'] and '다른 길' in lrb['toast'],
                  f"toast={lrb['toast']!r}")
            check('우회로 미리보기 — 점 ≥ 4개(꺾임 있음) · 직선 아님', len(pg.evaluate("() => window.__previewPts()")) >= 4,
                  f"previewPts={len(pg.evaluate('() => window.__previewPts()'))}")
            # 🔀 다른 길 클릭 → 직선 후보(겹침 경고) 선택
            alt_ok = pg.evaluate("() => window.__clickAlt()")
            pg.wait_for_timeout(350)
            lr1 = pg.evaluate("() => window.__lrInfo()")
            c1 = lr1['cands'][lr1['idx']]
            check('`🔀 다른 길` 1회 클릭 → 직선 후보 선택 (idx 1 · 점 2개 · 엘보 0 · straight · col ≥ 1) · 미리보기 점 2개',
                  alt_ok and lr1['idx'] == 1 and c1['n'] == 2 and c1['el'] == 0 and c1['straight'] and c1['col'] >= 1
                  and len(pg.evaluate("() => window.__previewPts()")) == 2,
                  f"idx={lr1['idx']} cand={ {k: c1[k] for k in ['n','el','straight','col']} }")
            check('직선 선택 시 안내 — `⚠ 장애물`·`겹침` 표시 · `피함` 은 사라짐(겹침 경고로 대체) · `2/N길`',
                  '⚠ 장애물' in lr1['info'] and '겹침' in lr1['info'] and '피함' not in lr1['info']
                  and f"2/{len(lr1['cands'])}길" in lr1['info'] and not lr1['altDisabled'],
                  f"info={lr1['info']!r}")
            # 한 바퀴 더 돌면 다시 우회로로 돌아온다
            for _ in range(len(lr1['cands']) - 1):
                pg.evaluate("() => window.__clickAlt()")
                pg.wait_for_timeout(80)
            pg.wait_for_timeout(250)
            lr2 = pg.evaluate("() => window.__lrInfo()")
            check('`🔀 다른 길` 한 바퀴 순환 → 1순위 우회로로 복귀 (idx 0 · 피함 표시 복귀)',
                  lr2['idx'] == 0 and '피함' in lr2['info'],
                  f"idx={lr2['idx']} info={lr2['info'][:80]!r}")
        else:
            check('실제 관통 씬 미리보기', False, str(lrb)[:200])

        # ══════════════════════════════════════════════════════════════════
        print('\n④ 프리뷰 스크린샷 — preview-v154-near-straight.png · preview-v154-real-detour.png')
        pg.evaluate("""() => { const a = window.__app;
          try { a.closeModal(); } catch (e) {}
          a.clearSelection(); a.setMode('3d', true);
          const hide = (sels) => sels.forEach((s) => { const el = document.querySelector(s); if (el) el.style.display = 'none'; });
          hide(['#topbar', '#cmdForm', '#dirPad', '#props', '#toastHost', '#viewHud', '#drawer', '#twoBar', '#twoPad', '#memoLayer', '#dimLayer', '#pickBar']);
          if (a.axisGuideGroup) a.axisGuideGroup.visible = false;
          if (a.cmdMarker) a.cmdMarker.visible = false;
          document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove()); }""")
        # (1) 근접 통과 — 직선
        pg.evaluate("() => window.__scene154('near')")
        pg.wait_for_timeout(250)
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(400)
        pg.evaluate("() => { const a = window.__app; window.__camAt(1.2, 3.3, 4.6, 0.75, 1.0, 0); a.markDirty && a.markDirty(); }")
        pg.wait_for_timeout(350)
        pg.evaluate(FRAME)
        shot(pg, 'preview-v154-near-straight.png', retries=3, min_lum=8)
        pth1 = os.path.join(ROOT, 'preview-v154-near-straight.png')
        ssn = pg.evaluate("() => ({ info: document.querySelector('#linkBarInfo').textContent, pts: window.__previewPts().length, bar: !document.querySelector('#linkBar').hidden })")
        check('preview-v154-near-straight.png — 저장 · 빈 화면 아님 · 직선 미리보기(점 2개) · linkBar 표시',
              os.path.exists(pth1) and os.path.getsize(pth1) > 12000 and shot_ok(pth1, 8)
              and ssn['pts'] == 2 and ssn['bar'] and '피함' not in ssn['info'],
              f"{os.path.getsize(pth1) // 1024 if os.path.exists(pth1) else 0}KB · info={ssn['info'][:70]!r}")
        # (2) 실제 관통 — 우회 + 부품명 (토스트도 함께 보이게 toastHost 를 되살린다)
        pg.evaluate("() => window.__scene154('real')")
        pg.wait_for_timeout(250)
        pg.evaluate("() => { const t = document.querySelector('#toastHost'); if (t) t.style.display = ''; document.querySelectorAll('#toastHost .toast').forEach((e) => e.remove()); }")
        pg.evaluate("() => window.__tapAt(window.__B)")
        pg.wait_for_timeout(350)
        pg.evaluate("() => { const a = window.__app; window.__camAt(1.2, 3.3, 4.6, 0.75, 1.0, 0); a.markDirty && a.markDirty(); }")
        pg.wait_for_timeout(250)
        pg.evaluate(FRAME)
        shot(pg, 'preview-v154-real-detour.png', retries=3, min_lum=8)
        pth2 = os.path.join(ROOT, 'preview-v154-real-detour.png')
        ssr = pg.evaluate("() => ({ info: document.querySelector('#linkBarInfo').textContent, pts: window.__previewPts().length, bar: !document.querySelector('#linkBar').hidden, toast: window.__toast() })")
        check('preview-v154-real-detour.png — 저장 · 빈 화면 아님 · 우회 미리보기(점 ≥ 4) · linkBar `PL-160 … 피함`',
              os.path.exists(pth2) and os.path.getsize(pth2) > 12000 and shot_ok(pth2, 8)
              and ssr['pts'] >= 4 and ssr['bar'] and '피함' in ssr['info'] and 'PL-160' in ssr['info'],
              f"{os.path.getsize(pth2) // 1024 if os.path.exists(pth2) else 0}KB · info={ssr['info'][:80]!r} toast={ssr['toast'][:40]!r}")

        # 예시 도면 회귀
        pg.evaluate("() => { const a = window.__app; try { a.closeModal(); } catch (e) {} a.loadExample(); a.setMode('3d', true); }")
        pg.wait_for_timeout(600)
        ex = pg.evaluate("() => ({ eq: window.__app.state.equipment.length, pipes: window.__app.state.pipes.length })")
        check('예시 도면 불러오기 회귀 — 장비·배관 생성 · 오류 0', ex['eq'] >= 3 and ex['pipes'] >= 2, str(ex))

        check('콘솔·페이지 에러 0', not errs and not perrs, f'console={errs[:3]} page={perrs[:3]}')
        b.close()
        return errs, perrs


def main():
    if '--browser-only' not in sys.argv:
        file_checks()
    run_browser()
    n_pass = sum(1 for r in results if r[1])
    print(f'\n=== {n_pass}/{len(results)} PASS ===')
    fails = [r for r in results if not r[1]]
    if fails:
        print('FAIL:')
        for name, ok, detail in fails:
            print(' -', name, '::', detail)


if __name__ == '__main__':
    main()
