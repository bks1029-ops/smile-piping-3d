"""v1.0.25 안내 창 미리보기 — 390×844에서 무료 사용자가 [JSON 저장]을 눌렀을 때의 화면."""
import functools, http.server, socketserver, threading
from playwright.sync_api import sync_playwright

ROOT = '/workspace/projects/smile-piping-3d'
PORT = 8794
MOCK = '''() => {
  window.__calls = [];
  window.__adsState = { subscribed: false, adFreeUntil: 0, priceLabel: '월 4,900원', testMode: true, adReady: true };
  window.EasyPipe = {
    getAdsState: function () { return JSON.stringify(window.__adsState); },
    showRewarded: function () {}, purchaseAdFree: function () {}, restorePurchase: function () {},
    saveBase64: function () {}, printPage: function () {}, toast: function () {},
    startVoice: function () {}, requestMic: function () {},
  };
  return true;
}'''

class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True

class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

functools.partial(Handler, directory=ROOT)
srv = Quiet(('127.0.0.1', PORT), functools.partial(Handler, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page.goto(f'http://127.0.0.1:{PORT}/?v=114', wait_until='networkidle')
    page.wait_for_function('window.__app && window.__app.state', timeout=30000)
    page.wait_for_timeout(700)
    if page.evaluate("() => !document.querySelector('#modalRoot').hidden"):
        page.evaluate("() => window.__app.closeModal()")
    page.evaluate(MOCK)
    page.evaluate("() => document.querySelector('#btnSave').click()")
    page.wait_for_function("() => !document.querySelector('#modalRoot').hidden", timeout=5000)
    page.wait_for_timeout(400)
    page.screenshot(path=f'{ROOT}/easypipe-v1025-paywall.png')
    print('saved', f'{ROOT}/easypipe-v1025-paywall.png')
    b.close()
