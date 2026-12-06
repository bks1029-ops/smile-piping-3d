#!/usr/bin/env python3
"""v99 라이브(GitHub Pages) 확인 — 푸시한 그대로 도는지.

  · 라이브 HTTP 200 · 콘솔 오류 0 · 캐시 버스터 ?v=99
  · 엔드캡 CAP_DIMS 150A 0.089m · 메시 끝면 ±w/2 · 배관 끝·캡 위 니쁠 0mm
  · 단조 티 15A T자(4번째 다리 없음) · 접합면 돌출 0mm
  · 줌아웃 티 몸통 탭 → 설정창
  · download.html v1.0.11 · APK 200 · 로컬 파일과 MD5 일치
"""
import hashlib
import json
import urllib.request

from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
LOCAL_APK = '/workspace/projects/smile-piping-3d/downloads/easypipe-v1.0.11.apk'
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
    r = pg.goto(LIVE + '?v=99', wait_until='domcontentloaded', timeout=45000)
    pg.wait_for_function('window.__app && window.__app.state', timeout=45000)
    pg.wait_for_timeout(1500)
    pg.evaluate("""async () => { const a = window.__app;
      try { localStorage.setItem('smilePiping3D.companyAsked', '1');
        localStorage.setItem('smilePiping3D.printCompany', '이지배관');
        localStorage.setItem('smilePiping3D.tutorialSeen', '1'); } catch (e) {}
      a.__THREE = await import('three');
      a.__store = await import('./js/store.js?v=99');
      try { a.finishCompanyAsk('이지배관'); } catch (e) {}
      try { a.closeModal(); } catch (e) {}
      try { if (typeof a.setTutorial === 'function') a.setTutorial(false); } catch (e) {} }""")
    pg.wait_for_timeout(400)
    check('라이브 HTTP 200', bool(r) and r.status == 200, str(getattr(r, 'status', None)))
    v = pg.evaluate("""() => {
      const l = document.querySelector('link[href*="style.css?v="]');
      const sc = document.querySelector('script[src*="main.js?v="]');
      return { css: l ? l.getAttribute('href') : '', js: sc ? sc.getAttribute('src') : '' }; }""")
    check('캐시 버스터 ?v=99', 'v=99' in v['css'] and 'v=99' in v['js'], json.dumps(v))

    # ── 엔드캡 ───────────────────────────────────────────────────────
    cap = pg.evaluate("""() => {
      const a = window.__app, st = a.__store, T = a.__THREE;
      a.clearAll({silent: true});
      const pipe = st.makePipe({bore:'150A', points:[{x:0,y:0,z:0},{x:0,y:0.5,z:0}]});
      a.state.pipes.push(pipe); a.rebuild();
      a.cmdCursor={x:0,y:0.5,z:0}; a.lastDirV={x:0,y:1,z:0}; a.cmdAxis='y'; a.cmdSign=1; a.cmdBore='150A';
      a.addFittingAtCursor('cap');
      a.lastDirV={x:0,y:1,z:0};
      a.addFittingAtCursor('nipple');
      const c = a.state.equipment.find((e)=>e.type==='cap');
      const n = a.state.equipment.find((e)=>e.type==='nipple');
      const bb=(s)=>new T.Box3().setFromObject(a.findObject({kind:'equipment',id:s.id}));
      const cb=bb(c), nb=bb(n);
      return { dims: st.capDims('150A'), w: c.w, h: c.h,
        capMin: +cb.min.y.toFixed(4), capMax: +cb.max.y.toFixed(4),
        nipMin: +nb.min.y.toFixed(4), nipBore: n.bore,
        gapPipe: +(cb.min.y - 0.5).toFixed(4), gapNip: +(nb.min.y - cb.max.y).toFixed(4) };
    }""")
    check('라이브 — capDims(150A) = 길이 0.089 · 외경 0.165',
          abs(cap['dims']['E'] - 0.089) < 1e-6 and abs(cap['dims']['od'] - 0.165) < 1e-6,
          json.dumps(cap['dims']))
    check('라이브 — 캡 0.089×0.165 · 배관 끝 0mm · 캡 위 니쁠 0mm',
          abs(cap['w'] - 0.089) < 1e-6 and abs(cap['h'] - 0.165) < 1e-6
          and abs(cap['gapPipe']) <= 0.001 and abs(cap['gapNip']) <= 0.0015,
          json.dumps(cap))

    # ── 단조 티 ──────────────────────────────────────────────────────
    tee = pg.evaluate("""() => {
      const a = window.__app, st = a.__store, T = a.__THREE;
      a.clearAll({silent: true});
      const e = st.makeEquipment('tee', {bore:'15A', bore1:'15A', bore2:'15A', conn:'forged',
        x:0, y:0.5, z:0, rot:90, branch:'up'});
      a.state.equipment.push(e); a.rebuild();
      const o = a.findObject({kind:'equipment', id:e.id});
      o.updateWorldMatrix(true, true);
      const v=new T.Vector3(); const bb=new T.Box3();
      let meshes=0, hex=0;
      o.traverse((m)=>{ if(!m.isMesh||!m.geometry.attributes.position) return; meshes+=1;
        const pr=m.geometry.parameters||{}; if(pr.radialSegments===6) hex+=1;
        const pos=m.geometry.attributes.position;
        for(let i=0;i<pos.count;i+=1){ v.fromBufferAttribute(pos,i); v.applyMatrix4(m.matrixWorld);
          o.worldToLocal(v); bb.expandByPoint(v); } });
      const ports=st.teePorts(e);
      const out=ports.map((n)=>{ let worst=-1e9; o.traverse((m)=>{
        if(!m.isMesh||!m.geometry.attributes||!m.geometry.attributes.position) return;
        const pos=m.geometry.attributes.position;
        for(let i=0;i<pos.count;i+=1){ v.fromBufferAttribute(pos,i); v.applyMatrix4(m.matrixWorld);
          const d=(v.x-n.tip.x)*n.axis.x+(v.y-n.tip.y)*n.axis.y+(v.z-n.tip.z)*n.axis.z;
          if(d>worst) worst=d; } }); return +worst.toFixed(4); });
      return { w:e.w, meshes, hex, min:[bb.min.x,bb.min.y,bb.min.z].map(q=>+q.toFixed(4)),
        max:[bb.max.x,bb.max.y,bb.max.z].map(q=>+q.toFixed(4)), out };
    }""")
    r1 = 0.01085
    check('라이브 — 단조 티 15A T자(4번째 다리 없음) · 육각 0 · 메시 12',
          tee['hex'] == 0 and tee['meshes'] == 12
          and tee['min'][1] >= -(r1 * 2.0) and abs(tee['min'][2]) <= r1 * 1.6,
          json.dumps(tee))
    check('라이브 — 티 각 포트 접합면 밖 돌출 ≤ 1mm',
          all(abs(o) <= 0.001 for o in tee['out']), json.dumps(tee['out']))

    # ── 줌아웃 티 몸통 탭 → 설정창 ─────────────────────────────────
    pg.evaluate("""() => { const a = window.__app, st = a.__store;
      a.clearAll({silent: true});
      const t = st.makeEquipment('tee', {bore:'15A', bore1:'15A', bore2:'15A', conn:'forged',
        x:0, y:0.5, z:0, rot:0, branch:'up'});
      a.state.equipment.push(t); a.rebuild(); a.clearSelection();
      const p=document.getElementById('props'); if(p) p.hidden=true;
      a.setDrawerOpen(false);
      a.camAnim=null;
      a.camera.position.set(6.2,5.2,6.2); a.controls.target.set(0,0.5,0);
      a.controls.update(); a.camera.updateMatrixWorld(); }""")
    pg.wait_for_timeout(500)
    pt = pg.evaluate("""() => { const a=window.__app, T=a.__THREE;
      const r=a.renderer.domElement.getBoundingClientRect();
      const v=new T.Vector3(0,0.5,0).project(a.camera);
      return { x:r.left+(v.x*0.5+0.5)*r.width, y:r.top+(-v.y*0.5+0.5)*r.height }; }""")
    pg.touchscreen.tap(pt['x'], pt['y'])
    pg.wait_for_timeout(700)
    tap = pg.evaluate("""() => { const a=window.__app;
      const p=document.getElementById('props');
      const sel=a.selection && a.state.equipment.find((e)=>e.id===a.selection.id);
      return { props: p && !p.hidden, type: sel && sel.type,
        badge: (document.getElementById('propBadge')||{}).textContent,
        toasts: Array.from(document.querySelectorAll('#toastHost > *')).map((n)=>n.textContent) }; }""")
    check('라이브 — 줌아웃 15A 티 몸통 탭 → 설정창 열림(포트로 안 샘)',
          tap['props'] and tap['type'] == 'tee'
          and not any('이어 그립니다' in t for t in tap['toasts']),
          json.dumps(tap, ensure_ascii=False))
    check('라이브 콘솔 오류 0', not errs, '; '.join(errs[:3]))
    ctx.close()
    b.close()

# ── download.html · APK ───────────────────────────────────────────────
dl = urllib.request.urlopen(LIVE + 'download.html', timeout=30)
html = dl.read().decode('utf-8')
check('라이브 download.html 200 · v1.0.11 표기',
      dl.status == 200 and 'easypipe-v1.0.11.apk' in html and '최신 v1.0.11' in html,
      f'{dl.status}')
apk_url = LIVE + 'downloads/easypipe-v1.0.11.apk'
remote = urllib.request.urlopen(apk_url, timeout=60).read()
local = open(LOCAL_APK, 'rb').read()
md5r = hashlib.md5(remote).hexdigest()
md5l = hashlib.md5(local).hexdigest()
check('라이브 APK 200 · 크기·MD5 로컬 일치',
      len(remote) == len(local) and md5r == md5l, f'{len(remote)} bytes MD5 {md5r}')

passed = sum(1 for _, ok in res if ok)
print(f'\n=== {passed}/{len(res)} PASS ===')
raise SystemExit(0 if passed == len(res) else 1)
