#!/usr/bin/env python3
"""v100 라이브 확인 — GitHub Pages에 올라간 실제 사이트를 연다.

  ① 페이지 ?v=100 · store.js에 facePorts/FACE_PORT_TYPES · main.js에 finePick 확장
  ② 라이브에서 150A 배관+캡 → 15A 편나사 니쁠 → 15A 단조 티를 세우고 `좌 45°` —
     티의 runA 면이 니쁠 윗면에 0mm로 남는다(캡으로 내려가지 않는다)
  ③ download.html v1.0.12 · APK 200 · 크기/MD5 로컬과 일치 · '스마일산업' 0
"""
import hashlib
import json
import os
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = '/workspace/projects/smile-piping-3d'
SITE = 'https://bks1029-ops.github.io/smile-piping-3d'
VER = '100'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


BUILD = r'''() => {
  const a = window.__app, st = a.__store, T = a.__THREE;
  a.clearAll({silent: true});
  const pipe = st.makePipe({ bore: '150A', points: [{x: 0, y: 0, z: 0}, {x: 0, y: 1.0, z: 0}] });
  a.state.pipes.push(pipe); a.rebuild();
  a.cmdCursor = { x: 0, y: 1.0, z: 0 }; a.lastDirV = { x: 0, y: 1, z: 0 };
  a.cmdAxis = 'y'; a.cmdSign = 1; a.setCmdBore('150A', true);
  a.addFittingAtCursor('cap');
  a.runCommandLine('15a 편나사 니쁠');
  const nip = a.state.equipment.filter((e) => e.type === 'nipple').pop();
  const nb = new T.Box3().setFromObject(a.findObject({ kind: 'equipment', id: nip.id }));
  const C = st.teeDims('15A', '15A').C;
  const tee = st.makeEquipment('tee', { bore: '15A', bore1: '15A', bore2: '15A', conn: 'forged',
    x: 0, y: nb.max.y + C, z: 0, dir: [0, 1, 0] });
  a.state.equipment.push(tee); a.rebuild();
  const ports = st.equipPorts(nip).map((n) => n.nid);
  a.select('equipment', tee.id);
  return { nipTop: +nb.max.y.toFixed(4), teeY: +tee.y.toFixed(4), nipPorts: ports };
}'''

MEASURE = r'''() => {
  const a = window.__app, st = a.__store, T = a.__THREE;
  const nip = a.state.equipment.find((e) => e.type === 'nipple');
  const tee = a.state.equipment.find((e) => e.type === 'tee');
  const nb = new T.Box3().setFromObject(a.findObject({ kind: 'equipment', id: nip.id }));
  const faces = st.equipConnectFaces(tee);
  const near = faces.map((f) => ({ nid: f.nid,
    d: +Math.hypot(f.tip.x, f.tip.y - nb.max.y, f.tip.z).toFixed(4) }))
    .sort((p, q) => p.d - q.d)[0];
  return { rot: { yaw: tee.yaw || 0 }, teeY: +tee.y.toFixed(4), nipTop: +nb.max.y.toFixed(4), near };
}'''


def http(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.status, r.read()


def main():
    # ① 정적 파일
    st, body = http(f'{SITE}/js/store.js?v={VER}')
    txt = body.decode('utf-8', 'ignore')
    check('① 라이브 js/store.js?v=100 — 200 · facePorts/FACE_PORT_TYPES 포함',
          st == 200 and 'export function facePorts' in txt and 'FACE_PORT_TYPES' in txt, f'{st} {len(body)}B')
    st2, body2 = http(f'{SITE}/js/main.js?v={VER}')
    t2 = body2.decode('utf-8', 'ignore')
    check('① 라이브 js/main.js?v=100 — 200 · 니쁠 몸통 탭 규칙·자유단 이어그리기 포함',
          st2 == 200 and "FACE_PORT_TYPES.has(e.type)" in t2 and "mId === 'faceA' ? 'faceB'" in t2,
          f'{st2} {len(body2)}B')

    # ③ APK·download.html
    st3, apk = http(f'{SITE}/downloads/easypipe-v1.0.12.apk')
    md5 = hashlib.md5(apk).hexdigest()
    local = os.path.join(ROOT, 'downloads', 'easypipe-v1.0.12.apk')
    lmd5 = hashlib.md5(open(local, 'rb').read()).hexdigest()
    check('③ 라이브 APK v1.0.12 — 200 · 크기·MD5 로컬과 일치',
          st3 == 200 and len(apk) == os.path.getsize(local) and md5 == lmd5,
          f'{st3} {len(apk)}B md5={md5}')
    st4, dl = http(f'{SITE}/download.html')
    d = dl.decode('utf-8', 'ignore')
    check('③ 라이브 download.html — v1.0.12 링크·표기 · 스마일산업 0',
          st4 == 200 and 'easypipe-v1.0.12.apk' in d and '최신 v1.0.12' in d and '스마일산업' not in d,
          f'{st4}')

    # ② 라이브 동작 — 니쁠 위 티 회전
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True)
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.goto(f'{SITE}/?v={VER}', wait_until='domcontentloaded')
        page.wait_for_function('window.__app && window.__app.state', timeout=40000)
        page.wait_for_timeout(1800)
        page.evaluate("""() => { const a = window.__app;
          try { localStorage.setItem('smilePiping3D.companyAsked', '1');
                localStorage.setItem('smilePiping3D.tutorialSeen', '1'); } catch (e) {}
          try { a.finishCompanyAsk('이지배관'); } catch (e) {}
          try { a.closeModal(); } catch (e) {}
          try { a.setTutorial(false); } catch (e) {} }""")
        page.wait_for_timeout(400)
        page.evaluate("""async () => { const a = window.__app;
          a.__THREE = await import('three');
          a.__store = await import('./js/store.js?v=100'); }""")
        info = page.evaluate(BUILD)
        m0 = page.evaluate(MEASURE)
        got = None
        for _ in range(3):
            page.evaluate("""() => { const b = document.querySelector('#props [data-act="rot3"][data-k="yaw"][data-d="-45"]');
              if (!b) return false;
              b.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true, pointerType: 'touch' }));
              b.click(); return true; }""")
            page.wait_for_timeout(320)
            got = page.evaluate(MEASURE)
            if got['rot']['yaw'] != 0:
                break
        check('② 라이브 — 니쁠 접속구 faceA·faceB 등록', info['nipPorts'] == ['faceA', 'faceB'],
              json.dumps(info))
        check('② 라이브 — 회전 전 티 runA = 니쁠 윗면 0mm', m0['near']['d'] <= 0.0015,
              json.dumps(m0))
        check('② 라이브 — `좌 45°` 뒤에도 니쁠 윗면 0mm(캡으로 내려가지 않음)',
              got['rot']['yaw'] == -45 and got['near']['d'] <= 0.0015
              and abs(got['teeY'] - m0['teeY']) < 0.02,
              json.dumps(got))
        check('② 라이브 콘솔 오류 0', not errs, '; '.join(errs[:2]))
        b.close()

    passed = sum(1 for _, ok, _ in results if ok)
    print(f'\n=== {passed}/{len(results)} PASS ===')
    for n, okk, d in results:
        if not okk:
            print('FAIL:', n, '—', d)
    raise SystemExit(0 if passed == len(results) else 1)


if __name__ == '__main__':
    main()
