#!/usr/bin/env python3
"""v94 라이브(GitHub Pages) 확인 — 푸시한 그대로 도는지.

  · 라이브 HTTP 200 · 콘솔 오류 0
  · 45° 서브 바 없음 · 압력계/온도계 분리
  · 엘보 선택 시 커서 = 출구 면 · 안전밸브 아래/토출 두 포트 · 압력계 세운 다이얼
"""
import json, os
from playwright.sync_api import sync_playwright
LIVE='https://bks1029-ops.github.io/smile-piping-3d/'
res=[]
def check(n,ok,d=''):
    res.append((n,bool(ok))); print(('PASS ' if ok else 'FAIL ')+n+(f' — {d}' if d else ''))
with sync_playwright() as p:
    b=p.chromium.launch()
    ctx=b.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True)
    pg=ctx.new_page(); errs=[]
    pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: '+str(e)))
    r=pg.goto(LIVE+'?v=94', wait_until='domcontentloaded', timeout=45000)
    pg.wait_for_function('window.__app && window.__app.state', timeout=45000)
    pg.wait_for_timeout(1200)
    pg.evaluate("async () => { const a=window.__app; a.__THREE=await import('three'); a.__store=await import('./js/store.js?v=94'); }")
    for _ in range(3):
        if pg.evaluate("() => !document.querySelector('#modalRoot').hidden"):
            pg.evaluate("""() => { const btns=[...document.querySelectorAll('#modalActions button')]; const x=btns.find(q=>/건너뛰기|나중에/.test(q.textContent))||btns[0]; if(x)x.click(); }""")
            pg.wait_for_timeout(250)
    check('라이브 HTTP 200', bool(r) and r.status==200, str(getattr(r,'status',None)))
    check('라이브 — 45° 서브 바 없음', pg.evaluate("() => !document.querySelector('#padDiagRow')"))
    check('라이브 — 압력계·온도계 분리', pg.evaluate("""() => { const g=document.querySelector('#equipGrid [data-type="gauge"]'); const t=document.querySelector('#equipGrid [data-type="thermometer"]'); return !!g && !!t; }"""))
    info = pg.evaluate("""() => { const a=window.__app;
      a.clearAll({silent:true}); a.setCmdCursor({x:0,y:0.5,z:0},true); a.lastDirV=null; a.pending=null;
      a.runCommandLine('100a 오른쪽 1000'); a.runCommandLine('위로 1000');
      const e=a.state.equipment.find(x=>x.type==='elbow'); a.select('equipment', e.id);
      const f=a.__store.equipConnectFaces(e).find(x=>x.nid==='legB');
      const c=a.cmdCursor;
      return { d:+Math.hypot(c.x-f.tip.x,c.y-f.tip.y,c.z-f.tip.z).toFixed(4), last:[a.lastDirV.x,a.lastDirV.y,a.lastDirV.z], out:e.outDir }; }""")
    check('라이브 — 엘보 선택 시 커서 = 출구 면', info['d'] < 0.002 and info['last']==info['out'], json.dumps(info))
    sv = pg.evaluate("""() => { const a=window.__app; const st=a.__store;
      a.clearAll({silent:true}); a.setCmdCursor({x:0,y:0,z:0},true); a.setCmdBore('50A',true); a.lastDirV=null; a.pending=null;
      a.runCommandLine('50a 위로 800'); a.addFittingAtCursor('safety_valve');
      const e=a.state.equipment.find(x=>x.type==='safety_valve');
      const fs=st.equipConnectFaces(e);
      return { n:fs.length, nids:fs.map(f=>f.nid), labels:fs.map(f=>f.label), yGap:+Math.abs(fs.find(f=>f.nid==='inlet').tip.y-(e.y-e.h/2)).toFixed(4) }; }""")
    check('라이브 — 안전밸브 아래·토출 두 포트', sv['n']==2 and sv['nids']==['inlet','outlet'] and sv['yGap']<0.002, json.dumps(sv, ensure_ascii=False))
    g = pg.evaluate("""() => { const a=window.__app;
      a.clearAll({silent:true}); a.setCmdCursor({x:0,y:0.2,z:0},true); a.lastDirV=null; a.pending=null;
      a.runCommandLine('100a 위로 2000'); const p=a.state.pipes[0]; a.select('pipe', p.id); a.insertGaugeOnPipe(1000,'gauge');
      const e=a.state.equipment.find(x=>x.type==='gauge'); const o=a.findObject({kind:'equipment', id:e.id});
      return { type:e.type, topMount: o.userData.pressure ? o.userData.pressure.topMount : null }; }""")
    check('라이브 — 압력계(수직관) 세운 다이얼', g['type']=='gauge' and g['topMount'] is False, json.dumps(g))
    check('라이브 — 콘솔 오류 0', len(errs)==0, ' / '.join(errs[:3]))
    pg.screenshot(path='/workspace/projects/smile-piping-3d/preview-v94-live.png')
    b.close()
ok=sum(1 for _,o in res if o)
print(f'\n{ok}/{len(res)} PASS')
