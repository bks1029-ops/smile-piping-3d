#!/usr/bin/env python3
"""v95 라이브(GitHub Pages) 확인 — 푸시한 그대로 도는지.

  · 라이브 HTTP 200 · 콘솔 오류 0 · 캐시 버스터 ?v=95
  · 계기 실물 크기(다이얼 Ø96mm) · 니쁠 0mm 접촉 · 헤드 회전 버튼/동작
  · 단조밸브(A105) 흑철 몸통 · 안전밸브 토출 접합면 = 보울 중심
"""
import json
from playwright.sync_api import sync_playwright

LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/'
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
    r = pg.goto(LIVE + '?v=95', wait_until='domcontentloaded', timeout=45000)
    pg.wait_for_function('window.__app && window.__app.state', timeout=45000)
    pg.wait_for_timeout(1200)
    pg.evaluate("async () => { const a=window.__app; a.__THREE=await import('three');"
                " a.__store=await import('./js/store.js?v=95'); }")
    for _ in range(3):
        if pg.evaluate("() => !document.querySelector('#modalRoot').hidden"):
            pg.evaluate("""() => { const btns=[...document.querySelectorAll('#modalActions button')];
              const x=btns.find(q=>/건너뛰기|나중에/.test(q.textContent))||btns[0]; if(x)x.click(); }""")
            pg.wait_for_timeout(250)
    check('라이브 HTTP 200', bool(r) and r.status == 200, str(getattr(r, 'status', None)))
    v = pg.evaluate("() => ({ css: !!document.querySelector('link[href*=\"style.css?v=95\"]'),"
                    " js: !!document.querySelector('script[src*=\"main.js?v=95\"]') })")
    check('라이브 캐시 버스터 ?v=95', v['css'] and v['js'], json.dumps(v))

    gg = pg.evaluate("""() => { const a=window.__app; const T=a.__THREE;
      a.clearAll({silent:true}); a.setCmdCursor({x:0,y:0.1,z:0},true); a.setCmdBore('150A',true);
      a.lastDirV=null; a.pending=null;
      a.runCommandLine('150a 위로 2000'); const p=a.state.pipes[0]; a.select('pipe', p.id);
      a.insertGaugeOnPipe(1000,'gauge'); a.clearSelection();
      const e=a.state.equipment.find(x=>x.type==='gauge'); const o=a.findObject({kind:'equipment', id:e.id});
      const n=new T.Vector3(e.normal[0],e.normal[1],e.normal[2]).normalize();
      const p0=new T.Vector3(e.x,e.y,e.z); const v=new T.Vector3();
      let minp=Infinity, dia=0;
      o.traverse((m)=>{ if(!m.isMesh) return;
        if(/CylinderGeometry/.test(m.geometry.type)){
          const b=new T.Box3().setFromObject(m); const s=b.getSize(new T.Vector3());
          dia=Math.max(dia, s.x, s.y, s.z);
        }
        const pos=m.geometry.attributes.position; if(!pos) return; m.updateWorldMatrix(true,false);
        for(let i=0;i<pos.count;i+=1){ v.fromBufferAttribute(pos,i).applyMatrix4(m.matrixWorld).sub(p0);
          const d=v.dot(n); if(d<minp) minp=d; } });
      return { dia:+dia.toFixed(4), min:+minp.toFixed(4), w:e.w, h:e.h }; }""")
    check('라이브 — 계기 다이얼 Ø96mm · 니쁠 0mm 접촉', abs(gg['dia'] - 0.096) <= 0.012 and abs(gg['min']) <= 0.0015,
          json.dumps(gg))

    hr = pg.evaluate("""() => { const a=window.__app; const st=a.__store;
      const e=a.state.equipment.find(x=>x.type==='gauge');
      e.x=0.0825; e.y=1.0; e.z=0; e.normal=[1,0,0]; e.headRot=-90; a.rebuild();
      a.select('equipment', e.id);
      const n=document.querySelectorAll('#propBody [data-act=\"grot\"]').length;
      const L=st.gaugeHeadParts(e); const b=st.equipBasis(e);
      const nw=[b[0]*L.normal[0]+b[1]*L.normal[1]+b[2]*L.normal[2],
                b[3]*L.normal[0]+b[4]*L.normal[1]+b[5]*L.normal[2],
                b[6]*L.normal[0]+b[7]*L.normal[1]+b[8]*L.normal[2]];
      return { chips:n, dial:L.dial.map(q=>+q.toFixed(3)), headRot:L.headRot,
               normalW:nw.map(q=>+q.toFixed(3)) }; }""")
    # 우측면(+X) 부착 다이얼을 -90° 돌리면 정면(+Z)을 본다 → 월드 법선 (0,0,1)
    check('라이브 — 헤드 회전 버튼 · -90° 로 다이얼이 정면을 본다',
          hr['chips'] >= 4 and hr['headRot'] == -90 and abs(hr['normalW'][2] - 1) < 0.01, json.dumps(hr))

    sv = pg.evaluate("""() => { const a=window.__app; const st=a.__store;
      a.clearAll({silent:true}); a.setCmdCursor({x:0,y:0.1,z:0},true); a.setCmdBore('50A',true);
      a.lastDirV=null; a.pending=null;
      a.runCommandLine('50a 위로 500'); a.runCommandLine('안전밸브'); a.clearSelection();
      const e=a.state.equipment.find(x=>x.type==='safety_valve');
      const S=st.safetyDims(e);
      const fs=st.equipConnectFaces(e); const out=fs.find(f=>f.nid==='outlet');
      a.setCmdCursor({x:out.tip.x,y:out.tip.y,z:out.tip.z},true);
      a.lastDirV={x:out.axis.x,y:out.axis.y,z:out.axis.z};
      a.runCommandLine('50a 오른쪽 700');
      const q=a.state.pipes[a.state.pipes.length-1].points;
      return { yb:S.yb, expY:+(e.y+S.yb).toFixed(3), tipY:out.tip.y,
               gap:+Math.hypot(q[0].x-out.tip.x,q[0].y-out.tip.y,q[0].z-out.tip.z).toFixed(4) }; }""")
    check('라이브 — 안전밸브 토출 접합면 = 보울 중심 · 0.000m 이어 그리기',
          abs(sv['tipY'] - sv['expY']) <= 0.002 and sv['gap'] < 0.003, json.dumps(sv))

    fg = pg.evaluate("""() => { const a=window.__app; const T=a.__THREE;
      a.clearAll({silent:true}); a.setCmdCursor({x:0,y:0.6,z:0},true); a.setCmdBore('80A',true);
      a.lastDirV=null; a.pending=null;
      a.runCommandLine('80a 오른쪽 400'); a.runCommandLine('게이트밸브');
      const e=a.state.equipment.find(x=>x.type==='valve'); e.conn='forged'; a.rebuild();
      const o=a.findObject({kind:'equipment', id:e.id});
      o.updateWorldMatrix(true, true);
      let dark=0, flanges=0, boss=0;
      o.traverse((m)=>{ if(!m.isMesh) return;
        const c=m.material&&m.material.color?m.material.color.getHexString():'';
        if(c==='33383f') dark+=1;
        if(m.userData&&m.userData.flange) flanges+=1;
        if(m.userData&&m.userData.forgedBoss){ const bb=new T.Box3().setFromObject(m);
          boss=Math.max(boss, Math.abs(bb.max.x-e.x), Math.abs(bb.min.x-e.x)); } });
      return { dark, flanges, boss:+boss.toFixed(4), half:+(e.w/2).toFixed(4), ex:+e.x.toFixed(3) }; }""")
    check('라이브 — 단조밸브 흑철 몸통 · 판 0장 · 보스 끝면 = w/2',
          fg['dark'] >= 3 and fg['flanges'] == 0 and abs(fg['boss'] - fg['half']) <= 0.002, json.dumps(fg))
    print('   (단조밸브 상세)', json.dumps(fg))

    check('라이브 — 콘솔 오류 0', len(errs) == 0, ' / '.join(errs[:3]))
    pg.screenshot(path='/workspace/projects/smile-piping-3d/preview-v95-live.png')
    b.close()

ok = sum(1 for _, o in res if o)
print(f'\n{ok}/{len(res)} PASS')
