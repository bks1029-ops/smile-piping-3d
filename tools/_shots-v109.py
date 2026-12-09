#!/usr/bin/env python3
"""최종 확인용 캡처 — P&ID 기호 접속 시트 + 재현 장면 3D/P&ID (검증 산출물만 만든다)."""
import functools, http.server, json, os, socketserver, threading
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont

PORT = 8846
ROOT = '/workspace/projects/smile-piping-3d'
VER = '109'
OUT = '/workspace/shots-v109'
TMP = '/workspace/shots-v109/_tiles'
SCENE = open(os.path.join(ROOT, 'tools', '_scene-pid-sym.js')).read()


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()


LABEL = {
    'valve': '게이트밸브  |', 'ball': '볼밸브  ○', 'bfly': '버터플라이  |●|',
    'check': '체크밸브  ▷◀', 'yvalve': 'Y 스트레이너', 'reducer': '레듀샤  ▷',
    'flange': '플랜지  ||', 'nipple': '니쁠  |—|', 'union': '유니온  |||',
    'bellows': '플렉시블(주름)', 'cap': '캡  ⊐', 'flow': '유량계  ○ FI',
    'gauge': '압력계  ○ PI', 'thermometer': '온도계  ○ TI', 'safety_valve': '안전밸브 + 스프링',
}


def main():
    os.makedirs(TMP, exist_ok=True)
    os.chdir(ROOT)
    httpd = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page.goto(f'http://127.0.0.1:{PORT}/index.html?v={VER}', wait_until='networkidle')
        page.evaluate("""() => { localStorage.setItem('smilePiping3D.companyAsked','1'); localStorage.setItem('smilePiping3D.tutorialSeen','1'); }""")
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(900)
        page.evaluate(f"""async () => {{
          const a = window.__app;
          a.__store = await import('./js/store.js?v={VER}');
          a.__dxf = await import('./js/dxf.js?v={VER}');
          try {{ a.closeModal(); }} catch (e) {{}}
          try {{ a.setTutorial(false); }} catch (e) {{}}
        }}""")
        rows = page.evaluate(SCENE)
        print(json.dumps(rows, ensure_ascii=False)[:200])
        page.evaluate("() => { const a=window.__app; a.setMode('pid', true); a.twoD.showDims=false; a.toast('', {timeout:1}); }")
        page.wait_for_timeout(500)
        eqs = page.evaluate("() => window.__app.state.equipment.map((e) => ({ type: e.type, name: e.name, x: e.x, z: e.z }))")
        tiles = []
        for e in eqs:
            page.evaluate("""(e) => { const t = window.__app.twoD; t.cam.cx = e.x; t.cam.cy = e.z; t.cam.scale = 430; t.schedule(); }""", e)
            page.wait_for_timeout(200)
            path = f'{TMP}/sym-{e["name"]}.png'
            page.screenshot(path=path, clip={'x': 0, 'y': 0, 'width': 390, 'height': 620})
            tiles.append((e['type'], path))
        cols = 4
        cw, ch, pad = 250 * 2, 170 * 2, 10
        rows_n = (len(tiles) + cols - 1) // cols
        sheet = Image.new('RGB', (cols * (cw + pad) + pad, rows_n * (ch + pad + 30) + pad), (12, 16, 21))
        dr = ImageDraw.Draw(sheet)
        try:
            font = ImageFont.truetype('/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf', 24)
        except Exception:
            font = ImageFont.load_default()
        for k, (t, path) in enumerate(tiles):
            im = Image.open(path).convert('RGB')
            px = im.load()
            x0, y0, x1, y1 = im.width, im.height, 0, 0
            for yy in range(150, im.height):
                for xx in range(0, im.width, 2):
                    r0, g0, b0 = px[xx, yy]
                    if r0 > 190 and g0 > 130 and b0 < 170:      # 기호 = 골드(FITTING)
                        x0, y0 = min(x0, xx), min(y0, yy)
                        x1, y1 = max(x1, xx), max(y1, yy)
            if x1 > x0 and y1 > y0:
                pad0 = 40
                im = im.crop((max(0, x0 - pad0), max(0, y0 - pad0), min(im.width, x1 + pad0), min(im.height, y1 + pad0)))
            im.thumbnail((cw - 20, ch - 20), Image.LANCZOS)
            r, cc = divmod(k, cols)
            x = pad + cc * (cw + pad)
            y = pad + r * (ch + pad + 30)
            sheet.paste(im, (x + (cw - im.width) // 2, y + (ch - im.height) // 2))
            dr.text((x + 6, y + ch + 4), LABEL.get(t, t), fill=(226, 232, 240), font=font)
        sheet.save(f'{OUT}/20-pid-symbol-sheet.png')
        print('sheet', sheet.size)

        page.evaluate("""() => {
          const a = window.__app;
          try { a.setMode('3d', true); } catch (e) {}
          a.clearAll({ silent: true }); a.state.equipment = []; a.state.pipes = [];
          a.setFitAuto(false, true); a.setCmdBore('100A');
          a.setCmdCursor({ x: 0, y: 0.5, z: 0 }, true);
          a.runCommandLine('150a 왼쪽 1000');
          a.runCommandLine('150x100 레듀샤');
          a.pending = a.dirPending('y', 1);
          a.runCommandLine('500');
          try { a.toast('', { timeout: 1 }); } catch (e) {}
        }""")
        page.wait_for_timeout(400)
        for nm in ('iso', 'front'):
            page.evaluate("(nm) => { const a=window.__app; try{a.setMode('3d',true);}catch(e){} a.setView(nm, true); }", nm)
            page.wait_for_timeout(550)
            page.screenshot(path=f'{OUT}/21-repro-3d-{nm}.png')
        page.evaluate("() => { const a=window.__app; a.setMode('pid', true); a.twoD.showDims=true; a.twoD.fit(); a.toast('',{timeout:1}); }")
        page.wait_for_timeout(600)
        page.screenshot(path=f'{OUT}/22-repro-pid.png')
        page.evaluate("""() => { const a=window.__app; const t=a.twoD;
          const rd=a.state.equipment.find((e)=>e.type==='reducer');
          t.cam.cx = rd.x + 0.06; t.cam.cy = rd.z; t.cam.scale = 760; t.schedule(); }""")
        page.wait_for_timeout(400)
        page.screenshot(path=f'{OUT}/23-repro-pid-zoom.png', clip={'x': 0, 'y': 60, 'width': 390, 'height': 520})
        b.close()


if __name__ == '__main__':
    main()
