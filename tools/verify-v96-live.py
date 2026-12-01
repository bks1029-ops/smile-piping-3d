#!/usr/bin/env python3
"""v96 라이브(GitHub Pages) 확인 — 푸시한 그대로 도는지.

  · 라이브 HTTP 200 · 콘솔 오류 0 · 캐시 버스터 ?v=96
  · 니쁠(장니플) 100mm · 중앙 육각 너트 0 · 양나사/편나사 전환(속성창 칩)
  · 온도계(옆면 부착) 다이얼 뒷면이 목 끝에 붙는다(뜬 틈 ≤ 0.002m)
  · download.html v1.0.8 · `이 기기` 배지 0 · 버튼 화살표 0 · APK 200 · 파일 해시 일치
"""
import hashlib
import json
import os

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
LOCAL_APK = '/workspace/projects/smile-piping-3d/downloads/easypipe-v1.0.8.apk'
res = []


def check(n, ok, d=''):
    res.append((n, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + n + (f' — {d}' if d else ''))


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    r = pg.goto(LIVE + '?v=96', wait_until='domcontentloaded', timeout=45000)
    pg.wait_for_function('window.__app && window.__app.state', timeout=45000)
    pg.wait_for_timeout(1400)
    pg.evaluate("""async () => { const a = window.__app;
      try { localStorage.setItem('smilePiping3D.companyAsked', '1');
        localStorage.setItem('smilePiping3D.printCompany', '이지배관');
        localStorage.setItem('smilePiping3D.tutorialSeen', '1'); } catch (e) {}
      a.__THREE = await import('three');
      a.__store = await import('./js/store.js?v=96');
      try { a.finishCompanyAsk('이지배관'); } catch (e) {}
      try { a.closeModal(); } catch (e) {} }""")
    pg.wait_for_timeout(400)
    check('라이브 HTTP 200', bool(r) and r.status == 200, str(getattr(r, 'status', None)))
    v = pg.evaluate("""() => {
      const l = document.querySelector('link[href*="style.css?v="]');
      const sc = document.querySelector('script[src*="main.js?v="]');
      return { cv: l && l.getAttribute('href').split('v=')[1], jv: sc && sc.getAttribute('src').split('v=')[1] }; }""")
    check('라이브 캐시 버스터 ?v=96', v['cv'] == '96' and v['jv'] == '96', json.dumps(v))

    nip = pg.evaluate("""() => { const a = window.__app; const st = a.__store; const T = a.__THREE;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true); a.setCmdBore('25A', true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine('25a 오른쪽 600'); a.runCommandLine('편나사 니쁠');
      const e = a.state.equipment.find((x) => x.type === 'nipple');
      const faces = st.equipConnectFaces(e);
      const o = a.findObject({ kind: 'equipment', id: e.id });
      const box = new T.Box3().setFromObject(o); const s = box.getSize(new T.Vector3());
      let hex = 0;
      o.traverse((m) => { if (m.isMesh && (m.geometry.parameters || {}).radialSegments === 6) hex += 1; });
      a.select('equipment', e.id);
      const chips = [...document.querySelectorAll('#propBody button[data-act="nth"]')].map((q) => q.dataset.th);
      return { w: e.w, h: e.h, thread: e.nippleThread, size: +s.x.toFixed(4), hex,
               span: +Math.abs(Math.hypot(faces[0].tip.x - e.x, faces[0].tip.y - e.y, faces[0].tip.z - e.z)
                 + Math.hypot(faces[1].tip.x - e.x, faces[1].tip.y - e.y, faces[1].tip.z - e.z)).toFixed(4),
               chips, label: st.EQUIP_TYPES.nipple.label }; }""")
    check('라이브 — 니쁠(장니플) 100mm · 육각 너트 0 · 편나사 · 속성창 칩 2개',
          nip['w'] == 0.1 and abs(nip['size'] - 0.1) < 0.002 and abs(nip['span'] - 0.1) < 0.0015
          and nip['hex'] == 0 and nip['thread'] == 'one' and nip['chips'] == ['both', 'one']
          and nip['label'] == '니쁠 (장니플)',
          json.dumps(nip, ensure_ascii=False))

    th = pg.evaluate("""() => { const a = window.__app; const st = a.__store; const T = a.__THREE;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.1, z: 0}, true); a.setCmdBore('50A', true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine('50a 위로 2000');
      const p = a.state.pipes[0]; a.select('pipe', p.id);
      a.insertGaugeOnPipe(900, 'thermometer'); a.clearSelection();
      const e = a.state.equipment.find((x) => x.type === 'thermometer');
      const L = st.gaugeHeadParts(e); const b = st.equipBasis(e); const k = st.gaugeScaleOf(e);
      const nW = [b[0] * L.normal[0] + b[1] * L.normal[1] + b[2] * L.normal[2],
                  b[3] * L.normal[0] + b[4] * L.normal[1] + b[5] * L.normal[2],
                  b[6] * L.normal[0] + b[7] * L.normal[1] + b[8] * L.normal[2]];
      const eN = e.x * nW[0] + e.y * nW[1] + e.z * nW[2];
      const world = (q) => [e.x + (b[0] * q[0] + b[1] * q[1] + b[2] * q[2]) * k,
                            e.y + (b[3] * q[0] + b[4] * q[1] + b[5] * q[2]) * k,
                            e.z + (b[6] * q[0] + b[7] * q[1] + b[8] * q[2]) * k];
      const o = a.findObject({ kind: 'equipment', id: e.id });
      let back = null;
      o.traverse((m) => {
        if (!m.isMesh) return;
        const pp = m.geometry.parameters || {};
        if (!(pp.radiusTop && Math.abs(pp.radiusTop - L.dialR) < 1e-6)) return;
        const pos = m.geometry.attributes.position; const v = new T.Vector3();
        for (let i = 0; i < pos.count; i += 1) {
          v.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld);
          const d = v.x * nW[0] + v.y * nW[1] + v.z * nW[2] - eN;
          if (back === null || d < back) back = d;
        }
      });
      const ne = world([L.pivot[0] + L.neckOff[0], L.pivot[1] + L.neckOff[1], L.pivot[2] + L.neckOff[2] + 0.012]);
      const neckD = ne[0] * nW[0] + ne[1] * nW[1] + ne[2] * nW[2] - eN;
      return { dialOff: L.dialOff[2], back, neckD, gap: back === null ? null : +(back - neckD).toFixed(4) }; }""")
    check('라이브 — 온도계 다이얼 뒷면이 목 끝에 붙는다(뜬 틈 ≤ 0.002m)',
          th['gap'] is not None and th['gap'] <= 0.002 and abs(th['dialOff'] - (0.020 + 0.048 * 0.16)) < 1e-4,
          json.dumps(th))

    dl = pg.goto(LIVE + 'download.html', wait_until='networkidle', timeout=45000)
    pg.wait_for_timeout(400)
    info = pg.evaluate("""() => {
      const a = document.getElementById('apkBtn');
      return { status: true, text: a.innerText.replace(/\\s+/g, ' ').trim(),
               href: a.getAttribute('href'), download: a.getAttribute('download'),
               fit: document.querySelectorAll('.fit').length,
               arrows: document.querySelectorAll('.arrow').length,
               btnArrows: [...document.querySelectorAll('.dl-btn')].map((e) => (e.innerText.match(/[↓→]/g) || []).length),
               fitText: (document.body.innerText + document.documentElement.outerHTML).includes('이 기기'),
               meta: document.querySelector('.meta-line').innerText.replace(/\\s+/g, ' ').trim() }; }""")
    check('라이브 download.html 200 · v1.0.8 · APK 링크',
          bool(dl) and dl.status == 200 and 'v1.0.8' in info['text'] and info['meta'].startswith('최신 v1.0.8')
          and info['href'] == './downloads/easypipe-v1.0.8.apk' and info['download'] == '이지배관-v1.0.8.apk',
          json.dumps({'text': info['text'], 'href': info['href'], 'meta': info['meta']}, ensure_ascii=False))
    check('라이브 download.html — 이 기기 배지 0 · 화살표 0',
          info['fit'] == 0 and info['arrows'] == 0 and sum(info['btnArrows']) == 0 and not info['fitText'],
          json.dumps({k: info[k] for k in ['fit', 'arrows', 'btnArrows', 'fitText']}))
    check('라이브 콘솔 오류 0', not errs, '; '.join(errs[:3]))
    b.close()

# ── APK 실제 파일 ─────────────────────────────────────────────────────────
import urllib.request
req = urllib.request.Request(LIVE + 'downloads/easypipe-v1.0.8.apk', method='HEAD')
with urllib.request.urlopen(req, timeout=60) as resp:
    live_len = int(resp.headers.get('content-length') or 0)
    ctype = resp.headers.get('content-type')
local_len = os.path.getsize(LOCAL_APK) if os.path.isfile(LOCAL_APK) else 0
check('라이브 APK HTTP 200 · 크기 일치', live_len > 0 and live_len == local_len,
      f'live={live_len} local={local_len} type={ctype}')
with urllib.request.urlopen(LIVE + 'downloads/easypipe-v1.0.8.apk', timeout=120) as resp:
    data = resp.read()
h1 = hashlib.md5(data).hexdigest()
h2 = hashlib.md5(open(LOCAL_APK, 'rb').read()).hexdigest() if local_len else ''
check('라이브 APK MD5 = 로컬 APK MD5', h1 == h2 and bool(h2), f'{h1} / {h2}')

print(f'\n=== {sum(1 for r in res if r[1])}/{len(res)} PASS ===')
