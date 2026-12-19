#!/usr/bin/env python3
"""이지배관 v143 라이브(GitHub Pages) 확인 — 버전 배지 v143 · 그림자 맵 정지(autoUpdate=false·회전 중 그림자 패스 0) ·
근접 휠 확대 raycastVisible 0·raycastNearest 중심 1발 · 정지 1.2초 render 0(절전) · 예시 도면 로드 · 콘솔 에러 0."""
import os

from playwright.sync_api import sync_playwright

URL = 'https://bks1029-ops.github.io/smile-piping-3d/index.html?v=143'
ROOT = '/workspace/projects/smile-piping-3d'
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('  PASS ' if ok else '  FAIL ') + name + (f' — {detail}' if detail else ''))


SETUP = r"""
() => {
  const a = window.__app;
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  a.followCursorIntoView = () => {};
  a.afterDrawCamera = () => {};
  a.focusNewEquipment = () => false;
  a.camAnim = null;
  window.__c = { r: 0, rv: 0, rn: 0, sa: 0, sh: 0, d: 0, m: 0 };
  const wrap = (n, k) => { const o = a[n].bind(a); a[n] = function (...x) { window.__c[k] += 1; return o(...x); }; };
  wrap('raycastVisible', 'rv'); wrap('raycastNearest', 'rn'); wrap('surfaceAhead', 'sa');
  wrap('updateDims', 'd'); wrap('updateMemos', 'm');
  const orr = a.renderer.render.bind(a.renderer);
  a.renderer.render = function (...x) { window.__c.r += 1; return orr(...x); };
  const sm = a.renderer.shadowMap; const osr = sm.render.bind(sm);
  sm.render = function (...x) { if (sm.enabled !== false && (sm.autoUpdate !== false || sm.needsUpdate !== false)) window.__c.sh += 1; return osr(...x); };
  window.__resetC = () => { for (const k in window.__c) window.__c[k] = 0; };
  window.__bench = (opts) => new Promise((resolve) => {
    const el = a.renderer.domElement;
    const osc = el.setPointerCapture, orc = el.releasePointerCapture;
    el.setPointerCapture = () => {}; el.releasePointerCapture = () => {};
    const rect = el.getBoundingClientRect(); const cx = rect.left + rect.width / 2, cy = rect.top + rect.height / 2;
    const mk = (t, x, y, e) => new PointerEvent(t, Object.assign({ pointerId: 1, pointerType: 'mouse', isPrimary: true, bubbles: true, cancelable: true, clientX: x, clientY: y, button: 0, buttons: 1 }, e || {}));
    window.__resetC();
    const total = opts.frames || 14; const fr = []; let last = 0, i = 0;
    if (opts.mode !== 'wheel') el.dispatchEvent(mk('pointerdown', cx, cy));
    const step = (t) => {
      if (last) fr.push(t - last); last = t;
      if (i >= total) {
        if (opts.mode !== 'wheel') el.dispatchEvent(mk('pointerup', cx, cy, { buttons: 0 }));
        el.setPointerCapture = osc; el.releasePointerCapture = orc;
        const f = fr.slice(3).sort((x, y) => x - y);
        resolve({ n: f.length, avg: +(f.reduce((q, v) => q + v, 0) / (f.length || 1)).toFixed(1), max: +(f[f.length - 1] || 0).toFixed(1), counts: { ...window.__c }, dist: +a.camera.position.distanceTo(a.controls.target).toFixed(3) });
        return;
      }
      i += 1;
      if (opts.mode === 'wheel') el.dispatchEvent(new WheelEvent('wheel', { deltaY: -100, clientX: cx, clientY: cy, bubbles: true, cancelable: true }));
      else el.dispatchEvent(mk('pointermove', cx + Math.round(80 * Math.sin(i * 0.35)), cy + Math.round(20 * Math.sin(i * 0.21))));
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });
  return true;
}
"""

NEAR = r"""
(r) => {
  const a = window.__app;
  const p = a.state.pipes[0]; const p0 = p.points[0], p1 = p.points[1];
  const mid = { x: (p0.x + p1.x) / 2, y: (p0.y + p1.y) / 2, z: (p0.z + p1.z) / 2 };
  const dx = p1.x - p0.x, dy = p1.y - p0.y, dz = p1.z - p0.z; const L = Math.hypot(dx, dy, dz) || 1;
  let nx = -(dz / L), ny = 0.35, nz = (dx / L); const nl = Math.hypot(nx, ny, nz) || 1; nx /= nl; ny /= nl; nz /= nl;
  a.controls.target.set(mid.x, mid.y, mid.z);
  a.camera.position.set(mid.x + nx * r, Math.max(0.15, mid.y + ny * r), mid.z + nz * r);
  a.controls.update(); a.markDirty();
  return true;
}
"""


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        c = b.new_context(viewport={'width': 1024, 'height': 640}, device_scale_factor=1)
        c.add_init_script("try{localStorage.setItem('smilePiping3D.companyAsked','1');localStorage.setItem('smilePiping3D.tutorialSeen','1');}catch(e){}")
        pg = c.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text[:200]) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append('PERR ' + str(e)[:300]))
        resp = pg.goto(URL, wait_until='networkidle')
        check('라이브 index.html?v=143 HTTP 200', resp.status == 200, str(resp.status))
        pg.wait_for_function('() => !!(window.__app && window.__app.renderer)', timeout=60000)
        pg.wait_for_timeout(900)
        ver = pg.evaluate("() => { const e = document.querySelector('#appVer'); return e ? { t: e.textContent.trim(), title: e.title } : null; }")
        check('라이브 #appVer v143 (웹 v143 · 앱 v1.0.54)', ver and ver['t'] == 'v143' and 'v143' in ver['title'] and '1.0.54' in ver['title'], str(ver))
        sh = pg.evaluate("() => ({ auto: window.__app.renderer.shadowMap.autoUpdate, ver: window.__app.__ver || null })")
        check('라이브 main.js v143 — shadowMap.autoUpdate=false', sh['auto'] is False, str(sh))

        pg.evaluate(SETUP)
        pg.evaluate("() => window.__app.loadExample()")
        pg.wait_for_timeout(1300)
        check('예시 도면 로드 — 그림자 맵 1회 후 needsUpdate=false',
              pg.evaluate("() => ({ needs: window.__app.renderer.shadowMap.needsUpdate, sh: window.__c.sh })")['needs'] is False,
              str(pg.evaluate("() => window.__c.sh")))

        pg.evaluate(NEAR, 0.30)
        pg.wait_for_timeout(300)
        rot = pg.evaluate("() => window.__bench({mode: 'rotate', frames: 14})")
        check('라이브 근접 드래그 회전 — 그림자 패스 0회 · 렌더 지속', rot['counts']['sh'] == 0 and rot['counts']['r'] >= 10,
              f"sh={rot['counts']['sh']} r={rot['counts']['r']} avg={rot['avg']}ms max={rot['max']}ms")

        pg.evaluate(NEAR, 0.60)
        pg.wait_for_timeout(300)
        wh = pg.evaluate("() => window.__bench({mode: 'wheel', frames: 16})")
        check('라이브 근접 연속 휠 확대 — raycastVisible 0회 · raycastNearest ≤ surfaceAhead×5',
              wh['counts']['rv'] == 0 and wh['counts']['sa'] > 0 and wh['counts']['rn'] <= wh['counts']['sa'] * 5,
              f"sa={wh['counts']['sa']} rn={wh['counts']['rn']} rv={wh['counts']['rv']} dist={wh['dist']}")

        pg.evaluate("() => window.__app.setView('iso', true)")
        # 소프트웨어 렌더(느린 프레임)에서는 감쇠 관성이 프레임 수 기준으로 오래 걸린다 — 잠들 때까지 기다린다
        slept = False
        try:
            pg.wait_for_function('() => window.__app._loopOn === false', timeout=30000)
            slept = True
        except Exception:
            pass
        pg.evaluate("() => window.__resetC()")
        pg.wait_for_timeout(1200)
        idle = pg.evaluate("() => ({ ...window.__c, loop: !!window.__app._loopOn })")
        check('잠든 뒤 1초 — render·updateDims·updateMemos 0회 (On-Demand 절전 유지)',
              slept and idle['r'] == 0 and idle['d'] == 0 and idle['m'] == 0 and idle['loop'] is False, str(idle))

        check('라이브 콘솔·페이지 에러 0', not errs, str(errs[:2]))
        b.close()

    n = sum(1 for r in results if r[1])
    print(f'\n=== {n}/{len(results)} PASS ===')
    fails = [r for r in results if not r[1]]
    for f in fails:
        print(' -', f[0], '::', f[2])


if __name__ == '__main__':
    main()
