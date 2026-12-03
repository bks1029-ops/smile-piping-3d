#!/usr/bin/env python3
"""v97 라이브(GitHub Pages) 확인 — 푸시한 그대로 도는지.

  · 라이브 HTTP 200 · 콘솔 오류 0 · 캐시 버스터 ?v=97
  · 플렉시블 조인트 100A/15A/200A — 표준 면간거리 · KS 10K 플랜지 · 타이로드 0
  · download.html v1.0.9 · APK 200 · 로컬 파일과 해시 일치
"""
import hashlib
import json
import os
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
LOCAL_APK = '/workspace/projects/smile-piping-3d/downloads/easypipe-v1.0.9.apk'
res = []


def check(n, ok, d=''):
    res.append((n, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + n + (f' — {d}' if d else ''))


GEO = '''(bore) => {
  const a = window.__app, st = a.__store, T = a.__THREE;
  a.clearAll({silent: true});
  a.setCmdCursor({x: 0, y: 0.5, z: 0}, true); a.setCmdBore(bore, true);
  a.lastDirV = null; a.pending = null; a.clearSelection();
  a.runCommandLine(`${bore.toLowerCase()} 오른쪽 900`);
  a.runCommandLine('플렉시블 조인트');
  const e = a.state.equipment.filter((x) => x.type === 'bellows').pop();
  if (!e) return null;
  const o = a.findObject({ kind: 'equipment', id: e.id });
  const faces = st.equipConnectFaces(e);
  const fl = [];
  let rods = 0, rings = 0;
  o.updateWorldMatrix(true, true);
  o.traverse((m) => {
    if (!m.isMesh || !m.geometry) return;
    const p = m.geometry.parameters || {};
    if (p.radialSegments !== undefined && p.tubularSegments === undefined && p.radialSegments <= 10) rods += 1;
    if (p.tubularSegments !== undefined) rings += 1;
    if (m.userData && m.userData.flange) {
      const bb = new T.Box3().setFromObject(m);
      const s = bb.getSize(new T.Vector3());
      fl.push({ dia: +Math.max(s.y, s.z).toFixed(4), thick: +Math.min(s.x, s.y, s.z).toFixed(4) });
    }
  });
  return { name: e.name, bore: e.bore, w: e.w, h: e.h,
    faceSpan: +Math.abs(Math.hypot(faces[0].tip.x - e.x, faces[0].tip.y - e.y, faces[0].tip.z - e.z)
      + Math.hypot(faces[1].tip.x - e.x, faces[1].tip.y - e.y, faces[1].tip.z - e.z)).toFixed(4),
    flanges: fl, rods, rings,
    flexLen: st.flexibleLen(e.bore), flangeOd: st.flangeOd(e.bore), flangeTh: st.flangeTh(e.bore),
    label: st.EQUIP_TYPES.bellows.label };
}'''

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    r = pg.goto(LIVE + '?v=97', wait_until='domcontentloaded', timeout=45000)
    pg.wait_for_function('window.__app && window.__app.state', timeout=45000)
    pg.wait_for_timeout(1400)
    pg.evaluate("""async () => { const a = window.__app;
      try { localStorage.setItem('smilePiping3D.companyAsked', '1');
        localStorage.setItem('smilePiping3D.printCompany', '이지배관');
        localStorage.setItem('smilePiping3D.tutorialSeen', '1'); } catch (e) {}
      a.__THREE = await import('three');
      a.__store = await import('./js/store.js?v=97');
      try { a.finishCompanyAsk('이지배관'); } catch (e) {}
      try { a.closeModal(); } catch (e) {} }""")
    pg.wait_for_timeout(400)
    check('라이브 HTTP 200', bool(r) and r.status == 200, str(getattr(r, 'status', None)))
    v = pg.evaluate("""() => {
      const l = document.querySelector('link[href*="style.css?v="]');
      const sc = document.querySelector('script[src*="main.js?v="]');
      return { cv: l && l.getAttribute('href').split('v=')[1], jv: sc && sc.getAttribute('src').split('v=')[1] }; }""")
    check('라이브 캐시 버스터 ?v=97', v['cv'] == '97' and v['jv'] == '97', json.dumps(v))

    table = {'15A': (0.200, 0.095, 0.014), '100A': (0.230, 0.210, 0.020), '200A': (0.300, 0.330, 0.022)}
    for bore, (fl, fod, ft) in table.items():
        g = pg.evaluate(GEO, bore)
        check(f'라이브 — {bore} 플렉시블 조인트 면간 {int(fl * 1000)}mm · 판 Ø{int(fod * 1000)}×{int(ft * 1000)}mm · 타이로드 0',
              g and abs(g['faceSpan'] - fl) < 0.002 and abs(g['w'] - fl) < 1e-6
              and len(g['flanges']) == 2
              and all(abs(x['dia'] - fod) < 0.0015 and abs(x['thick'] - ft) < 0.0015 for x in g['flanges'])
              and g['rods'] == 0 and g['rings'] >= 5 and g['label'] == '플렉시블 조인트'
              and g['name'].endswith('플렉시블 조인트'),
              json.dumps(g, ensure_ascii=False))

    dl = pg.goto(LIVE + 'download.html', wait_until='networkidle', timeout=45000)
    pg.wait_for_timeout(400)
    info = pg.evaluate("""() => {
      const a = document.getElementById('apkBtn');
      return { text: a.innerText.replace(/\\s+/g, ' ').trim(),
               href: a.getAttribute('href'), download: a.getAttribute('download'),
               fit: document.querySelectorAll('.fit').length,
               arrows: document.querySelectorAll('.arrow').length,
               meta: document.querySelector('.meta-line').innerText.replace(/\\s+/g, ' ').trim() }; }""")
    check('라이브 download.html 200 · v1.0.9 · APK 링크',
          bool(dl) and dl.status == 200 and 'v1.0.9' in info['text'] and info['meta'].startswith('최신 v1.0.9')
          and info['href'] == './downloads/easypipe-v1.0.9.apk' and info['download'] == '이지배관-v1.0.9.apk',
          json.dumps({'text': info['text'], 'href': info['href'], 'meta': info['meta']}, ensure_ascii=False))
    check('라이브 download.html — 배지·화살표 0(단순 버튼 유지)', info['fit'] == 0 and info['arrows'] == 0,
          json.dumps({k: info[k] for k in ['fit', 'arrows']}))
    check('라이브 콘솔 오류 0', not errs, '; '.join(errs[:3]))
    b.close()

# ── APK 실제 파일 ─────────────────────────────────────────────────────────
req = urllib.request.Request(LIVE + 'downloads/easypipe-v1.0.9.apk', method='HEAD')
with urllib.request.urlopen(req, timeout=60) as resp:
    live_len = int(resp.headers.get('content-length') or 0)
    ctype = resp.headers.get('content-type')
local_len = os.path.getsize(LOCAL_APK) if os.path.isfile(LOCAL_APK) else 0
check('라이브 APK HTTP 200 · 크기 일치', live_len > 0 and live_len == local_len,
      f'live={live_len} local={local_len} type={ctype}')
with urllib.request.urlopen(LIVE + 'downloads/easypipe-v1.0.9.apk', timeout=120) as resp:
    data = resp.read()
h1 = hashlib.md5(data).hexdigest()
h2 = hashlib.md5(open(LOCAL_APK, 'rb').read()).hexdigest() if local_len else ''
check('라이브 APK MD5 = 로컬 APK MD5', h1 == h2 and bool(h2), f'{h1[:12]}… / {h2[:12]}…')

print(f'\n=== {sum(1 for r in res if r[1])}/{len(res)} PASS ===')
