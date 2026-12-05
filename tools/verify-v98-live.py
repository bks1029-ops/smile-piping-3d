#!/usr/bin/env python3
"""v98 라이브(GitHub Pages) 확인 — 푸시한 그대로 도는지.

  · 라이브 HTTP 200 · 콘솔 오류 0 · 캐시 버스터 ?v=98
  · 입형 다단 부스터 펌프(mpump) — 노즐 IN/OUT · 메시 · 회전
  · 명령 `150a 1000` 조이스틱 방향 · 빈 시작점 엘보 0 · 티 기본 일반 용접 · 계기 공전 0mm
  · download.html v1.0.10 · APK 200 · 로컬 파일과 MD5 일치
"""
import hashlib
import json
import os
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
LOCAL_APK = '/workspace/projects/smile-piping-3d/downloads/easypipe-v1.0.10.apk'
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
    r = pg.goto(LIVE + '?v=98', wait_until='domcontentloaded', timeout=45000)
    pg.wait_for_function('window.__app && window.__app.state', timeout=45000)
    pg.wait_for_timeout(1500)
    pg.evaluate("""async () => { const a = window.__app;
      try { localStorage.setItem('smilePiping3D.companyAsked', '1');
        localStorage.setItem('smilePiping3D.printCompany', '이지배관');
        localStorage.setItem('smilePiping3D.tutorialSeen', '1'); } catch (e) {}
      a.__THREE = await import('three');
      a.__store = await import('./js/store.js?v=98');
      try { a.finishCompanyAsk('이지배관'); } catch (e) {}
      try { a.closeModal(); } catch (e) {}
      try { if (typeof a.setTutorial === 'function') a.setTutorial(false); } catch (e) {} }""")
    pg.wait_for_timeout(400)
    check('라이브 HTTP 200', bool(r) and r.status == 200, str(getattr(r, 'status', None)))
    v = pg.evaluate("""() => {
      const l = document.querySelector('link[href*="style.css?v="]');
      const sc = document.querySelector('script[src*="main.js?v="]');
      return { css: l ? l.getAttribute('href') : '', js: sc ? sc.getAttribute('src') : '' }; }""")
    check('캐시 버스터 ?v=98', 'v=98' in v['css'] and 'v=98' in v['js'], json.dumps(v))

    # ── 입형 다단 부스터 펌프 ────────────────────────────────────────
    pump = pg.evaluate("""() => { const a = window.__app, st = a.__store, T = a.__THREE;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0, z: 0}, true);
      a.lastDirV = null; a.pending = null; a.clearSelection();
      a.runCommandLine('다단펌프');
      const e = a.state.equipment.find((x) => x.type === 'mpump');
      if (!e) return null;
      const o = a.findObject({ kind: 'equipment', id: e.id });
      const box = new T.Box3().setFromObject(o);
      const size = box.getSize(new T.Vector3());
      let meshes = 0; o.traverse((m) => { if (m.isMesh) meshes += 1; });
      return { name: e.name, size: [size.x, size.y, size.z].map((q) => +q.toFixed(3)), meshes,
        noz: st.equipNozzles(e).map((n) => n.dir + ':' + n.bore),
        tips: st.equipNozzles(e).map((n) => +n.tip.x.toFixed(3)),
        label: st.EQUIP_TYPES.mpump.label }; }""")
    check('라이브 — mpump `입형 다단 부스터 펌프` · 0.70×1.16×0.52 · 노즐 IN/OUT 100A',
          pump and pump['label'] == '입형 다단 부스터 펌프'
          and abs(pump['size'][1] - 1.158) < 0.02 and pump['meshes'] >= 40
          and pump['noz'] == ['in:100A', 'out:100A']
          and abs(pump['tips'][0] + 0.349) < 0.004 and abs(pump['tips'][1] - 0.349) < 0.004,
          json.dumps(pump, ensure_ascii=False))

    pump2 = pg.evaluate("""() => { const a = window.__app, st = a.__store;
      const e = a.state.equipment.find((x) => x.type === 'mpump');
      a.select('equipment', e.id);
      const pts = [];
      a.select('equipment', e.id);
      a.__store; a.cmdRot = 0;
      e.yaw = 45; a.refreshScene();
      const n = st.equipNozzles(e).find((q) => q.dir === 'in');
      return { ax: [n.axis.x, n.axis.y, n.axis.z].map((q) => +q.toFixed(3)) }; }""")
    check('라이브 — 3축 회전 시 노즐도 몸체와 함께 돈다',
          abs(pump2['ax'][0] + 0.707) < 0.03, json.dumps(pump2))

    # ── 명령 `150a 1000` + 방향 · 빈 시작점 ──────────────────────────
    cmd = pg.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.4, z: 0}, true);
      a.lastDirV = null; a.pending = a.dirPending('y', 1);
      a.runCommandLine('150a 1000');
      const p1 = a.state.pipes[a.state.pipes.length - 1];
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.4, z: 0}, true);
      a.lastDirV = null; a.pending = null;
      a.runCommandLine('100a 오른쪽 1000');
      a.setCmdCursor({x: 5, y: 0.4, z: 0}, true);
      a.runCommandLine('위로 1000');
      const p2 = a.state.pipes[a.state.pipes.length - 1];
      return { a: { bore: p1.bore, dy: +(p1.points[1].y - p1.points[0].y).toFixed(3),
        dx: +(p1.points[1].x - p1.points[0].x).toFixed(3) },
        b: { eq: a.state.equipment.length, x: p2.points[0].x, y: p2.points[0].y } }; }""")
    check('라이브 — ↑ + `150a 1000` → 위로 1.0m 150A · 빈 시작점 `위로 1000` → 엘보 0',
          cmd['a']['bore'] == '150A' and abs(cmd['a']['dy'] - 1.0) < 1e-6
          and abs(cmd['a']['dx']) < 1e-6 and cmd['b']['eq'] == 0
          and abs(cmd['b']['y'] - 0.4) < 1e-6,
          json.dumps(cmd, ensure_ascii=False))

    # ── 티 기본 일반 용접 ────────────────────────────────────────────
    tee = pg.evaluate("""() => { const a = window.__app;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true);
      a.lastDirV = null; a.pending = null;
      a.runCommandLine('100a 오른쪽 2000'); a.runCommandLine('티');
      const t = a.state.equipment.find((e) => e.type === 'tee');
      const o = a.findObject({ kind: 'equipment', id: t.id });
      let meshes = 0; o.traverse((m) => { if (m.isMesh) meshes += 1; });
      return { conn: t.conn, meshes }; }""")
    check('라이브 — 티 기본 = 일반 용접(플랜지 판 0장)', tee['conn'] == 'none' and tee['meshes'] == 3,
          json.dumps(tee))

    # ── 계기 공전 ────────────────────────────────────────────────────
    gauge = pg.evaluate("""() => { const a = window.__app, st = a.__store;
      a.clearAll({silent: true}); a.setCmdCursor({x: 0, y: 0.5, z: 0}, true);
      a.lastDirV = null; a.pending = null;
      a.runCommandLine('100a 오른쪽 2000');
      const g = st.makeEquipment('gauge', { bore: '100A', name: 'PG-1' });
      a.state.equipment.push(g); a.rebuild();
      st.attachGaugeToPipe(a.state.pipes, g);
      st.orbitGaugeOnPipe(a.state.pipes, g, 45);
      const hit = st.nearestPipeHit(a.state.pipes, g);
      const rr = st.pipeOuterRadius(hit.pipe);
      return { wall: +(Math.hypot(g.x - hit.px, g.y - hit.py, g.z - hit.pz) - rr).toFixed(4),
        normal: g.normal }; }""")
    check('라이브 — 계기 45° 공전 후에도 배관 외벽 0mm',
          abs(gauge['wall']) <= 0.0015 and abs(abs(gauge['normal'][2]) - 0.707) < 0.03,
          json.dumps(gauge, ensure_ascii=False))
    check('라이브 콘솔 오류 0', not errs, '; '.join(errs[:3]))
    ctx.close()
    b.close()

# ── download.html · APK ────────────────────────────────────────────────
try:
    html = urllib.request.urlopen(LIVE + 'download.html', timeout=30).read().decode('utf-8', 'replace')
    check('라이브 download.html — v1.0.10 · APK 링크 · 스마일산업 0',
          'v1.0.10' in html and 'easypipe-v1.0.10.apk' in html and '스마일산업' not in html,
          f"v1.0.10={html.count('v1.0.10')} 스마일산업={html.count('스마일산업')}")
    data = urllib.request.urlopen(LIVE + 'downloads/easypipe-v1.0.10.apk', timeout=90).read()
    local = open(LOCAL_APK, 'rb').read()
    h1 = hashlib.md5(data).hexdigest()
    h2 = hashlib.md5(local).hexdigest()
    check('라이브 APK 200 · 크기·MD5가 로컬과 같다', len(data) == len(local) and h1 == h2,
          f'{len(data)} bytes · {h1}')
except Exception as ex:  # noqa: BLE001
    check('라이브 download.html · APK', False, str(ex))

passed = sum(1 for _, ok in res if ok)
print(f'\n=== {passed}/{len(res)} PASS ===')
raise SystemExit(0 if passed == len(res) else 1)
