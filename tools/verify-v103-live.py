#!/usr/bin/env python3
"""v103 라이브 확인 — GitHub Pages 의 실제 화면에서 2D 평면·정면·측면 · 조이스틱 · P&ID 를 확인한다."""
import json
from playwright.sync_api import sync_playwright

BASE = 'https://bks1029-ops.github.io/smile-piping-3d/'
SHOTS = []
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


SCENE = """
() => {
  const a = window.__app;
  const store = a.__store;
  const mk = (bore, pts) => store.makePipe({ bore, points: pts });
  a.state.pipes = [
    mk('50A', [{x:0,y:1.5,z:0},{x:1,y:1.5,z:0}]),
    mk('50A', [{x:1,y:1.5,z:0},{x:1,y:1.5,z:1}]),
    mk('50A', [{x:1,y:1.5,z:1},{x:1,y:2.5,z:1}]),
    mk('50A', [{x:1,y:2.5,z:1},{x:0,y:2.5,z:1}]),
    mk('100A', [{x:2.4,y:1.2,z:0},{x:3.8,y:1.2,z:0}]),
    mk('100A', [{x:3.8,y:1.2,z:0},{x:5.0,y:1.2,z:0}]),
  ];
  a.state.equipment = [
    store.makeEquipment('ball', { bore: '100A', x: 2.9, y: 1.2, z: 0 }),
    store.makeEquipment('valve', { bore: '100A', x: 4.4, y: 1.2, z: 0 }),
    store.makeEquipment('gauge', { bore: '100A', x: 3.3, y: 1.2, z: 0 }),
  ];
  a.state.name = 'ㄷ자 + 계통 시험';
  a.rebuild();
  return { pipes: a.state.pipes.length, eq: a.state.equipment.length };
}
"""

errs = []
with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
    p.on('pageerror', lambda e: errs.append(str(e)))
    p.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    p.goto(f'{BASE}index.html?v=103', wait_until='networkidle')
    p.wait_for_timeout(1200)
    p.evaluate("""() => { try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');localStorage.setItem('smilePiping3D.mode','plan');}catch(e){} }""")
    p.reload(wait_until='networkidle')
    p.wait_for_timeout(1200)
    p.evaluate("""async () => { const a = window.__app; a.__store = await import('./js/store.js?v=103'); a.__dxf = await import('./js/dxf.js?v=103');
      try{a.closeModal();}catch(e){} try{a.setTutorial(false);}catch(e){} try{a.setViewbar(false);}catch(e){} }""")
    info = p.evaluate(SCENE)
    check('라이브 장면 구성', info['pipes'] == 6, json.dumps(info))

    for v, name in (('top', '평면'), ('front', '정면'), ('side', '측면')):
        p.evaluate("""(v) => { const a=window.__app; a.setMode('plan', true); a.twoD.setView(v); a.twoD.showDims = true; a.twoD.fit(); }""", v)
        p.wait_for_timeout(500)
        texts = p.evaluate("""() => { const a=window.__app; const t=a.twoD; t._boxLog=[]; t.draw();
            const b=t._boxLog.slice(); t._boxLog=null; return b; }""")
        ov = p.evaluate("""() => {
          const a=window.__app; const t=a.twoD; t._boxLog=[]; t.draw();
          const boxes=t._boxLog.slice(); t._boxLog=null;
          const obb=(b)=>({b,u:[Math.cos(b.ang),Math.sin(b.ang)],v:[-Math.sin(b.ang),Math.cos(b.ang)]});
          const hit=(A,B)=>{const dx=B.b.cx-A.b.cx,dy=B.b.cy-A.b.cy;
            for(const [nx,ny] of [A.u,A.v,B.u,B.v]){
              const ra=Math.abs(A.b.w/2*(A.u[0]*nx+A.u[1]*ny))+Math.abs(A.b.h/2*(A.v[0]*nx+A.v[1]*ny));
              const rb=Math.abs(B.b.w/2*(B.u[0]*nx+B.u[1]*ny))+Math.abs(B.b.h/2*(B.v[0]*nx+B.v[1]*ny));
              if(Math.abs(dx*nx+dy*ny)>=ra+rb-1) return false;} return true;};
          const O=boxes.map(obb); let n=0;
          for(let i=0;i<O.length;i++) for(let j=i+1;j<O.length;j++) if(hit(O[i],O[j])) n++;
          return { n, count: boxes.length, maxPx: Math.max(...boxes.map(x=>x.h)) };
        }""")
        check(f'라이브 2D {name} 글자 겹침 0', ov['n'] == 0, f"{ov['count']}개 · 겹침 {ov['n']} · 최대 {round(ov['maxPx'],1)}px")
        shot = f'/workspace/projects/smile-piping-3d/live-v103-{v}.png'
        p.screenshot(path=shot)
        SHOTS.append(shot)

    p.evaluate("() => { const a=window.__app; a.setMode('pid', true); a.twoD.fit(); }")
    p.wait_for_timeout(600)
    pid = p.evaluate("""() => {
      const a=window.__app; const t=a.twoD; t._boxLog=[]; t.draw();
      const boxes=t._boxLog.slice(); t._boxLog=null;
      const obb=(b)=>({b,u:[Math.cos(b.ang),Math.sin(b.ang)],v:[-Math.sin(b.ang),Math.cos(b.ang)]});
      const hit=(A,B)=>{const dx=B.b.cx-A.b.cx,dy=B.b.cy-A.b.cy;
        for(const [nx,ny] of [A.u,A.v,B.u,B.v]){
          const ra=Math.abs(A.b.w/2*(A.u[0]*nx+A.u[1]*ny))+Math.abs(A.b.h/2*(A.v[0]*nx+A.v[1]*ny));
          const rb=Math.abs(B.b.w/2*(B.u[0]*nx+B.u[1]*ny))+Math.abs(B.b.h/2*(B.v[0]*nx+B.v[1]*ny));
          if(Math.abs(dx*nx+dy*ny)>=ra+rb-1) return false;} return true;};
      const O=boxes.map(obb); let n=0;
      for(let i=0;i<O.length;i++) for(let j=i+1;j<O.length;j++) if(hit(O[i],O[j])) n++;
      return { n, count: boxes.length, texts: boxes.map(b=>b.s) };
    }""")
    check('라이브 P&ID 글자 겹침 0', pid['n'] == 0, f"{pid['count']}개 · 겹침 {pid['n']}")
    check('라이브 P&ID 라인 태그·입출구', any(t.startswith('L-') for t in pid['texts']) and '입구' in pid['texts'],
          str(pid['texts'])[:160])
    shot = '/workspace/projects/smile-piping-3d/live-v103-pid.png'
    p.screenshot(path=shot)
    SHOTS.append(shot)

    # 조이스틱 동작(라이브)
    p.evaluate("() => { const a=window.__app; a.setMode('plan', true); a.twoD.setView('top'); a.twoD.step = 1; }")
    before = p.evaluate("() => window.__app.state.pipes.length")
    p.click('#twoPad [data-tpdir="1:0"]')
    p.wait_for_timeout(300)
    after = p.evaluate("() => window.__app.state.pipes.length")
    check('라이브 조이스틱 톡 → 배관 1본 추가', after == before + 1, f'{before} → {after}')
    over = p.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
    check('라이브 가로 넘침 0', over <= 0, f'{over}px')
    dl = p.request.get(f'{BASE}download.html').text()
    check('라이브 download.html v1.0.15 표기', 'v1.0.15' in dl and 'easypipe-v1.0.15.apk' in dl, '')
    check('라이브 콘솔 오류 0', not errs, str(errs[:3]))
    b.close()

ok = sum(1 for r in results if r[1])
print(f'\n{ok}/{len(results)} PASS')
print('미리보기: ' + ', '.join(SHOTS))
raise SystemExit(0 if ok == len(results) else 1)
