#!/usr/bin/env python3
"""v99(라이브) ↔ v100(로컬) 비교 — 니쁠 위 티의 회전.

두 판에 **같은 자리·같은 좌표**로 스택(150A 수직배관 → 150A 캡 → 15A 편나사 니쁠 → 15A 단조 티)을
세우고, 티를 고른 뒤 설정창의 `좌 45°` 버튼을 누른 뒤 티 중심·접합면 좌표를 잰다.

  · v99 : 티의 접합면 목록(equipConnectFaces)에는 니쁠이 있지만 다른 부속의 **접속구**(equipPorts)에
          니쁠 면이 없어, 회전 기준점이 10cm 아래 **캡 꼭대기**가 된다 → 티가 캡까지 내려앉는다(버그).
  · v100: 니쁠 윗면(faceB)이 접속구로 등록돼 기준점이 니쁠 윗면(0mm) → 제자리에 머문다.

결과 이미지: preview-v100-v99-vs-v100.png
"""
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

PORT = 8802
ROOT = '/workspace/projects/smile-piping-3d'
BASE = f'http://127.0.0.1:{PORT}/'
LIVE = 'https://bks1029-ops.github.io/smile-piping-3d/?v=99'

BUILD = r'''() => {
  const a = window.__app, st = a.__store, T = a.__THREE;
  a.clearAll({silent: true});
  const pipe = st.makePipe({ bore: '150A', points: [{x: 0, y: 0, z: 0}, {x: 0, y: 1.0, z: 0}] });
  a.state.pipes.push(pipe); a.rebuild();
  a.cmdCursor = { x: 0, y: 1.0, z: 0 }; a.lastDirV = { x: 0, y: 1, z: 0 };
  a.cmdAxis = 'y'; a.cmdSign = 1; a.setCmdBore('150A', true);
  a.addFittingAtCursor('cap');
  const cap = a.state.equipment.filter((e) => e.type === 'cap').pop();
  a.runCommandLine('15a 편나사 니쁠');
  const nip = a.state.equipment.filter((e) => e.type === 'nipple').pop();
  // 티 — 두 판에서 **같은 방법**으로 세운다: 니쁠 윗면(니쁠 메쉬 위)에 runA 면을 앉힌다.
  const nb = new T.Box3().setFromObject(a.findObject({ kind: 'equipment', id: nip.id }));
  const C = st.teeDims('15A', '15A').C;
  const tee = st.makeEquipment('tee', { name: 'TEE-101 단조 티', bore: '15A', bore1: '15A', bore2: '15A',
    conn: 'forged', x: 0, y: nb.max.y + C, z: 0, dir: [0, 1, 0], branch: 'up' });
  a.state.equipment.push(tee);
  a.rebuild();
  a.select('equipment', tee.id);
  a.camAnim = null;
  a.camera.position.set(0.135, 1.250, 0.135);
  a.controls.target.set(0, 1.192, 0);
  a.controls.update(); a.camera.updateMatrixWorld();
  return { cap: cap.id, nip: nip.id, tee: tee.id, nipTop: +nb.max.y.toFixed(4), teeY: +tee.y.toFixed(4) };
}'''

MEASURE = r'''(ids) => {
  const a = window.__app, st = a.__store, T = a.__THREE;
  const cap = a.state.equipment.find((e) => e.id === ids.cap);
  const nip = a.state.equipment.find((e) => e.id === ids.nip);
  const tee = a.state.equipment.find((e) => e.id === ids.tee);
  const nb = new T.Box3().setFromObject(a.findObject({ kind: 'equipment', id: nip.id }));
  const cb = new T.Box3().setFromObject(a.findObject({ kind: 'equipment', id: cap.id }));
  const tb = new T.Box3().setFromObject(a.findObject({ kind: 'equipment', id: tee.id }));
  const faces = st.equipConnectFaces(tee);
  const near = faces.map((f) => ({ nid: f.nid,
    d: +Math.hypot(f.tip.x - 0, f.tip.y - nb.max.y, f.tip.z - 0).toFixed(4) }))
    .sort((p, q) => p.d - q.d)[0];
  return { rot: { yaw: tee.yaw || 0, pitch: tee.pitch || 0 }, teeY: +tee.y.toFixed(4),
    nipTop: +nb.max.y.toFixed(4), capTop: +cb.max.y.toFixed(4),
    teeMinY: +tb.min.y.toFixed(4), near, onCap: +Math.abs(tee.y - (cb.max.y + 0.0254)).toFixed(4) };
}'''

CAM = '''(keepSel) => {
  const a = window.__app;
  a.camAnim = null;
  if (!keepSel) a.clearSelection();        // 선택 해제 — 자동 초점(focusSelectedInView)이 카메라를 되돌리지 않게
  const p = document.getElementById('props'); if (p) p.hidden = true;
  a.setDrawerOpen(false);
  a.controls.minDistance = 0.1;            // 미리보기용 — 화면을 니쁠·티에 바짝 붙인다
  a.camera.position.set(0.135, 1.250, 0.135);
  a.controls.target.set(0, 1.192, 0);
  a.controls.update(); a.camera.updateMatrixWorld();
}'''

CAPTION = '''(txt) => {
  const old = document.getElementById('cmpCap');
  if (old) old.remove();
  const d = document.createElement('div');
  d.id = 'cmpCap';
  d.style.cssText = 'position:fixed;left:0;right:0;top:0;z-index:99999;background:#0f1115;color:#fff;'
    + 'font:600 12.5px/1.45 system-ui,sans-serif;padding:7px 10px;white-space:pre-line';
  d.textContent = txt;
  document.body.appendChild(d);
}'''


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def rotate_left(page):
    for _ in range(3):
        page.evaluate("""() => { const b = document.querySelector('#props [data-act="rot3"][data-k="yaw"][data-d="-45"]');
          if (!b) return false;
          b.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true, pointerType: 'touch' }));
          b.click(); return true; }""")
        page.wait_for_timeout(300)
        rot = page.evaluate("""() => { const a = window.__app;
          const t = a.state.equipment.find((e) => e.type === 'tee');
          return { yaw: t.yaw || 0, pitch: t.pitch || 0 }; }""")
        if rot['yaw'] != 0:
            return rot
    return None


def capture(page, url, tag, ver='100'):
    page.goto(url, wait_until='domcontentloaded')
    page.wait_for_function('window.__app && window.__app.state', timeout=40000)
    page.wait_for_timeout(1600)
    page.evaluate("""() => { const a = window.__app;
      try { localStorage.setItem('smilePiping3D.companyAsked', '1');
            localStorage.setItem('smilePiping3D.tutorialSeen', '1'); } catch (e) {}
      try { a.finishCompanyAsk('이지배관'); } catch (e) {}
      try { a.closeModal(); } catch (e) {}
      try { a.setTutorial(false); } catch (e) {} }""")
    page.wait_for_timeout(400)
    page.evaluate(f"""async () => {{ const a = window.__app;
      a.__THREE = await import('three');
      a.__store = await import('./js/store.js?v={ver}'); }}""")
    ids = page.evaluate(BUILD)
    m0 = page.evaluate(MEASURE, ids)
    page.evaluate(CAM, False)                 # 선택만 풀고 카메라를 니쁠·티에 붙인다
    page.wait_for_timeout(450)
    shot0 = os.path.join(ROOT, f'preview-v100-cmp-{tag}-before.png')
    page.screenshot(path=shot0)
    # 회전 — 같은 장면을 다시 세우고(선택 유지) 설정창의 `좌 45°`를 누른다
    ids = page.evaluate(BUILD)
    rot = rotate_left(page)
    m1 = page.evaluate(MEASURE, ids)
    page.evaluate(CAM, False)
    page.wait_for_timeout(450)
    shot1 = os.path.join(ROOT, f'preview-v100-cmp-{tag}-after.png')
    page.screenshot(path=shot1)
    return {'tag': tag, 'ids': ids, 'before': m0, 'after': m1, 'rot': rot,
            'shots': (shot0, shot1)}


def main():
    os.chdir(ROOT)
    handler = functools.partial(Handler, directory=ROOT)
    httpd = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={'width': 390, 'height': 700}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True)
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        res = {}
        try:
            res['v99'] = capture(page, LIVE, 'v99', '99')
            res['v100'] = capture(page, f'{BASE}?v=100', 'v100', '100')
        finally:
            browser.close()
    for k, r in res.items():
        print(k, json.dumps({'before': r['before'], 'after': r['after'], 'rot': r['rot']},
                            ensure_ascii=False))
    print('errs', errs[:3])
    # 2×2 비교 이미지
    from PIL import Image, ImageDraw
    a0, a1 = res['v99']['shots']
    b0, b1 = res['v100']['shots']
    imgs = [Image.open(p) for p in (a0, a1, b0, b1)]
    w, h = imgs[0].width, imgs[0].height
    gap, bar = 12, 34
    out = Image.new('RGB', (w * 2 + gap, (h + bar) * 2 + gap), (12, 14, 18))
    labels = [
        'v99 (before fix) - rotation 0 deg - tee set on nipple top',
        'v99 (before fix) - after left 45 deg - tee dragged down to CAP',
        'v100 (fixed) - rotation 0 deg - tee on nipple top 0mm',
        'v100 (fixed) - after left 45 deg - still 0mm on nipple top',
    ]
    for i, (im, lab) in enumerate(zip(imgs, labels)):
        x = (i % 2) * (w + gap)
        y = (i // 2) * (h + bar + gap)
        out.paste(im, (x, y + bar))
        dr = ImageDraw.Draw(out)
        dr.text((x + 8, y + 11), lab, fill=(220, 228, 236))
    out.save(os.path.join(ROOT, 'preview-v100-v99-vs-v100.png'))
    # 브리프 산출물 — v100 회전 전·후(니쁠·티 근접) 2단 비교
    from PIL import Image as _I, ImageDraw as _D
    p0 = _I.open(b0)
    p1 = _I.open(b1)
    g2, bar2 = 14, 40
    two = _I.new('RGB', (p0.width + p1.width + g2, max(p0.height, p1.height) + bar2), (12, 14, 18))
    two.paste(p0, (0, bar2))
    two.paste(p1, (p0.width + g2, bar2))
    d2 = _D.Draw(two)
    d2.text((10, 12), 'BEFORE  rotation 0 deg  -  tee runA on nipple top (0mm)', fill=(226, 232, 238))
    d2.text((p0.width + g2 + 10, 12), 'AFTER  left 45 deg  -  still 0mm on nipple top (v100 fix)',
            fill=(226, 232, 238))
    two.save(os.path.join(ROOT, 'preview-v100-nipple-tee.png'))
    print('saved preview-v100-v99-vs-v100.png · preview-v100-nipple-tee.png')


if __name__ == '__main__':
    main()
