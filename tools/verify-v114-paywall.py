#!/usr/bin/env python3
"""이지배관 v1.0.25 — 광고·구독 게이트 검증 (웹 + 네이티브 배선 정적 검사).

앱(v1.0.25)에서 인쇄·내보내기·공유를 누르면
 ① 무료 사용자      → 안내 창(광고 보고 무료 / 월 4,900원 구독 / 구독 복원)
 ② 광고 시청 완료   → 원래 작업 실행 + 30분 무료
 ③ 구독 중·무료 시간 → 창 없이 바로 실행
 ④ 웹 브라우저       → 예전처럼 막힘없이 실행
이 되는지 실제 웹앱에 가짜 네이티브 브리지(window.EasyPipe)를 꽂아 확인한다.

로컬:
  LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
    python3 tools/verify-v114-paywall.py
"""
import functools
import http.server
import json
import os
import re
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = '/workspace/projects/smile-piping-3d'
APP = os.path.join(ROOT, 'android-app')
KOTLIN = os.path.join(APP, 'app', 'src', 'main', 'java', 'com', 'smile', 'easypipe', 'MainActivity.kt')
MANIFEST = os.path.join(APP, 'app', 'src', 'main', 'AndroidManifest.xml')
GRADLE = os.path.join(APP, 'app', 'build.gradle.kts')
MONETIZE = os.path.join(ROOT, 'js', 'monetize.js')
MAINJS = os.path.join(ROOT, 'js', 'main.js')
PORT = 8793
results = []

REAL_REWARDED = 'ca-app-pub-9123903300166101/3970598117'
TEST_REWARDED = 'ca-app-pub-3940256099942544/5224354917'
REAL_APP_ID = 'ca-app-pub-9123903300166101~1214628170'
PRODUCT_ID = 'easypipe_ad_free_monthly'


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


def extract_shim():
    src = open(KOTLIN, encoding='utf-8').read()
    m = re.search(r'val js = """\n(.*?)\n\s*"""\.trimIndent\(\)', src, re.S)
    if not m:
        raise SystemExit('MainActivity.kt 에서 shim JS 를 찾지 못했습니다')
    return m.group(1)


class Quiet(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


# 가짜 네이티브 브리지 — getAdsState 로 상태를 주고, 광고·결제 응답을 흉내 낸다.
MOCK = '''() => {
  window.__calls = [];
  window.__adsState = { subscribed: false, adFreeUntil: 0, priceLabel: '월 4,900원', testMode: true, adReady: true };
  window.__respond = { reward: 'ok', purchase: 'ok', restore: 'ok' };
  window.__delay = 120;
  const later = (fn) => setTimeout(fn, window.__delay);
  window.EasyPipe = {
    getAdsState: function () { return JSON.stringify(window.__adsState); },
    showRewarded: function (id) {
      window.__calls.push({ fn: 'reward', id: id });
      if (window.__respond.reward === 'none') return;
      later(function () {
        if (window.__respond.reward === 'ok') {
          window.__adsState.adFreeUntil = Date.now() + 30 * 60 * 1000;
          window.EasyPipeAds.onReward(id, true, '광고 시청 완료');
        } else {
          window.EasyPipeAds.onReward(id, false, '지금은 광고가 준비되지 않았습니다.');
        }
      });
    },
    purchaseAdFree: function (id) {
      window.__calls.push({ fn: 'purchase', id: id });
      later(function () {
        if (window.__respond.purchase === 'ok') {
          window.__adsState.subscribed = true;
          window.EasyPipeAds.onPurchase(id, true, '구독이 시작되었습니다');
        } else {
          window.EasyPipeAds.onPurchase(id, false, '결제를 취소했습니다.');
        }
      });
    },
    restorePurchase: function (id) {
      window.__calls.push({ fn: 'restore', id: id });
      later(function () {
        if (window.__respond.restore === 'ok') {
          window.__adsState.subscribed = true;
          window.EasyPipeAds.onRestore(id, true, '구독을 확인했습니다');
        } else {
          window.EasyPipeAds.onRestore(id, false, '구독 내역이 없습니다.');
        }
      });
    },
    manageSubscription: function () { window.__calls.push({ fn: 'manage' }); },
    saveBase64: function (n, b, m) { window.__calls.push({ fn: 'save', n: n, m: m }); },
    printPage: function (l) { window.__calls.push({ fn: 'print', l: !!l }); },
    toast: function (t) { window.__calls.push({ fn: 'toast', t: t }); },
    startVoice: function () {}, requestMic: function () {},
  };
  return true;
}'''


def main():
    # ── 1. 정적 검사 — 네이티브 배선 ─────────────────────────
    kt = open(KOTLIN, encoding='utf-8').read()
    manifest = open(MANIFEST, encoding='utf-8').read()
    gradle = open(GRADLE, encoding='utf-8').read()
    monetize = open(MONETIZE, encoding='utf-8').read()
    mainjs = open(MAINJS, encoding='utf-8').read()

    check('S1. release AdMob 앱 ID = 이지배관(ca-app-pub-…~1214628170)',
          REAL_APP_ID in gradle and '${admobAppId}' in manifest,
          'build.gradle.kts manifestPlaceholders + 매니페스트 placeholder')
    check('S1. debug 는 Google 테스트 앱 ID 로 분기',
          'ca-app-pub-3940256099942544~3347511713' in gradle, '무효 트래픽 방지')
    check('S2. 보상형 광고 단위 — release 실제 ID / debug 테스트 ID 분리',
          REAL_REWARDED in kt and TEST_REWARDED in kt and 'BuildConfig.DEBUG' in kt,
          f'{REAL_REWARDED} / {TEST_REWARDED}')
    check('S3. Google Mobile Ads SDK·Billing Library 의존성',
          'com.google.android.gms:play-services-ads' in gradle and 'com.android.billingclient:billing' in gradle,
          'play-services-ads + billing')
    check('S3. com.android.vending.BILLING 권한',
          'com.android.vending.BILLING' in manifest, '')
    check('S3. MobileAds.initialize 호출', 'MobileAds.initialize(this)' in kt, '')
    check('S4. 구독 상품 ID 상수', PRODUCT_ID in kt, PRODUCT_ID)
    check('S4. 브리지 — getAdsState/showRewarded/purchaseAdFree/restorePurchase',
          all(f'fun {n}(' in kt for n in ['getAdsState', 'showRewarded', 'purchaseAdFree', 'restorePurchase']), '')
    check('S4. 웹 콜백 이름 — EasyPipeAds.onReward/onPurchase/onRestore',
          'EasyPipeAds' in kt and all(f'callJs("{n}"' in kt for n in ['onReward', 'onPurchase', 'onRestore']), '')
    check('S5. 보상 후 무료 시간(30분) 저장', 'FREE_PASS_MS' in kt and 'KEY_AD_FREE_UNTIL' in kt, '')
    check('S5. 정기결제 확인(acknowledge)·복원(queryPurchases) 구현',
          'acknowledgePurchase' in kt and 'queryPurchasesAsync' in kt, '')
    check('S6. 버전 versionCode 27 · versionName 1.0.26',
          'versionCode = 27' in gradle and 'versionName = "1.0.26"' in gradle, '')
    gated = len(re.findall(r'gateOutput\(', mainjs))
    check('S7. 웹 게이트가 부르는 출력 경로 9곳 이상', gated >= 9, f'gateOutput {gated}곳')
    check('S7. 브리지 없으면(웹 브라우저) 그대로 통과', 'if (!isNativeApp()) { run(); return; }' in monetize, '')
    check('S7. 구독·무료 시간이면 창 없이 통과', 'if (hasAccess()) { run(); return; }' in monetize, '')

    # ── 2. 웹 검증 — 실제 앱 화면에 가짜 브리지 ──────────────
    shim = extract_shim()
    handler = functools.partial(Handler, directory=ROOT)
    srv = Quiet(('127.0.0.1', PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    errs = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                                is_mobile=True, has_touch=True)
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto(f'http://127.0.0.1:{PORT}/?v=115', wait_until='networkidle')
        page.wait_for_function('window.__app && window.__app.state', timeout=30000)
        page.wait_for_timeout(700)
        if page.evaluate("() => !document.querySelector('#modalRoot').hidden"):
            page.evaluate("() => window.__app.closeModal()")

        def state(**kw):
            for k, v in kw.items():
                page.evaluate(f"(v) => {{ window.__adsState.{k} = v; }}", v)

        def paywall_visible():
            return page.evaluate("() => !document.querySelector('#modalRoot').hidden")

        def modal_title():
            return page.evaluate("() => (document.querySelector('#modalTitle') || {}).textContent || ''")

        def status_text():
            return page.evaluate(
                "() => { const s = document.querySelector('#empStatus'); return s && !s.hidden ? s.textContent : ''; }")

        def close_modal():
            if paywall_visible():
                page.evaluate("() => window.__app.closeModal()")

        # 2-0. 웹 브라우저(브리지 없음) — 막지 않는다
        page.evaluate("() => { window.__savedBridge = window.EasyPipe; delete window.EasyPipe; }")
        page.evaluate("() => window.__app.saveJson()")
        page.wait_for_timeout(300)
        check('0. 웹 브라우저(브리지 없음) — 안내 창 없이 그대로 저장', not paywall_visible(),
              '앱 미설치 웹앱은 막지 않는다')
        page.evaluate("() => { window.EasyPipe = window.__savedBridge; }")
        page.evaluate(MOCK)
        page.add_script_tag(content=shim)
        check('0. 가짜 브리지 준비 (getAdsState/showRewarded)',
              page.evaluate("() => !!(window.EasyPipe.getAdsState && window.EasyPipe.showRewarded)"), '')

        # 2-1. 무료 사용자 — JSON 저장 누르면 안내 창
        state(subscribed=False, adFreeUntil=0)
        page.evaluate("() => window.__calls.length = 0")
        page.evaluate("() => document.querySelector('#btnSave').click()")
        page.wait_for_function("() => !document.querySelector('#modalRoot').hidden", timeout=5000)
        page.wait_for_timeout(150)
        body = page.evaluate("() => document.querySelector('#modalBody').textContent")
        check('1. 무료 사용자가 [JSON 저장] → 안내 창이 뜬다', paywall_visible(), modal_title())
        check('1. 창에 [광고 보고 무료로 이용] 이 있다', '광고 보고 무료로 이용' in body, '')
        check('1. 창에 [광고 제거 구독 · 월 4,900원] 이 있다',
              '광고 제거 구독' in body and '월 4,900원' in body, '')
        check('1. 창에 [구독 복원] 이 있다', '복원' in body, '')
        check('1. 창이 떠 있는 동안 저장은 실행되지 않는다',
              page.evaluate("() => window.__calls.filter((c) => c.fn === 'save').length") == 0, '')

        # 2-2. 광고 보기 → 완료되면 원래 작업 실행 + 창 닫힘
        page.evaluate("() => { window.__respond.reward = 'ok'; document.querySelector('#empAd').click(); }")
        page.wait_for_function("() => window.__calls.some((c) => c.fn === 'reward')", timeout=5000)
        check('2. [광고 보기] → 네이티브 보상형 광고 요청(showRewarded)',
              page.evaluate("() => window.__calls.find((c) => c.fn === 'reward')") is not None, '')
        page.wait_for_function("() => window.__calls.some((c) => c.fn === 'save')", timeout=8000)
        saved = page.evaluate("() => window.__calls.find((c) => c.fn === 'save')")
        check('2. 광고 시청 완료 → JSON 저장이 실제로 실행된다',
              saved['m'] == 'application/json' and saved['n'].endswith('.json'), json.dumps(saved, ensure_ascii=False)[:90])
        check('2. 완료 뒤 안내 창이 닫힌다', not paywall_visible(), '')
        check('2. 무료 30분이 열렸다(adFreeUntil > now)',
              page.evaluate("() => window.__adsState.adFreeUntil > Date.now()"), '')

        # 2-3. 무료 시간 안 — 창 없이 바로 저장
        page.evaluate("() => window.__calls.length = 0")
        page.evaluate("() => document.querySelector('#btnSave').click()")
        page.wait_for_function("() => window.__calls.some((c) => c.fn === 'save')", timeout=8000)
        check('3. 무료 30분 안에서는 창 없이 바로 저장', not paywall_visible(), '')

        # 2-4. 광고 실패 — 창 유지 + 안내 문구, 작업 없음
        state(subscribed=False, adFreeUntil=0)
        page.evaluate("() => window.__calls.length = 0")
        page.evaluate("() => document.querySelector('#btnSave').click()")
        page.wait_for_function("() => !document.querySelector('#modalRoot').hidden", timeout=5000)
        page.evaluate("() => { window.__respond.reward = 'fail'; document.querySelector('#empAd').click(); }")
        page.wait_for_function("() => document.querySelector('#empStatus') && !document.querySelector('#empStatus').hidden", timeout=8000)
        check('4. 광고 실패 → 창이 그대로 남고 안내 문구가 뜬다', paywall_visible(), status_text())
        check('4. 광고 실패 시 저장은 실행되지 않는다',
              page.evaluate("() => window.__calls.filter((c) => c.fn === 'save').length") == 0, '')
        check('4. 다시 누를 수 있게 버튼이 풀린다',
              page.evaluate("() => !document.querySelector('#empAd').disabled"), '')

        # 2-5. 구독하기 → 성공하면 원래 작업 실행
        page.evaluate("() => { window.__respond.purchase = 'ok'; document.querySelector('#empSub').click(); }")
        page.wait_for_function("() => window.__calls.some((c) => c.fn === 'purchase')", timeout=5000)
        page.wait_for_function("() => window.__calls.some((c) => c.fn === 'save')", timeout=8000)
        check('5. [구독하기] → 네이티브 결제 요청(purchaseAdFree)', True, '')
        check('5. 구독 완료 → 원래 작업(저장) 실행 + 창 닫힘',
              not paywall_visible() and page.evaluate("() => window.__adsState.subscribed"), '')

        # 2-6. 구독자 — 창 없이 바로 내보내기
        page.evaluate("() => window.__calls.length = 0")
        page.evaluate("() => document.getElementById('dxfOutBtn').click()")
        page.wait_for_timeout(900)
        check('6. 구독 중이면 [DXF 내보내기]가 창 없이 실행', not paywall_visible(), '')

        # 2-7. 구독 복원 — 광고·결제 없이 구독 상태를 되살린다
        state(subscribed=False, adFreeUntil=0)
        page.evaluate("() => window.__calls.length = 0")
        page.evaluate("() => document.querySelector('#btnObj').click()")
        page.wait_for_function("() => !document.querySelector('#modalRoot').hidden", timeout=5000)
        page.evaluate("() => { window.__respond.restore = 'ok'; document.querySelector('#empRestore').click(); }")
        page.wait_for_function("() => window.__calls.some((c) => c.fn === 'restore')", timeout=5000)
        page.wait_for_function("() => window.__calls.some((c) => c.fn === 'save')", timeout=8000)
        check('7. [이미 구독 중이면 복원] → 구독 확인 뒤 내보내기 실행',
              page.evaluate("() => window.__adsState.subscribed") and not paywall_visible(), '')

        # 2-8. 인쇄 게이트 — 라벨·인쇄 실제 호출
        state(subscribed=False, adFreeUntil=0)
        page.evaluate("() => window.__calls.length = 0")
        page.evaluate("() => document.getElementById('ppPrint').click()")
        page.wait_for_function("() => !document.querySelector('#modalRoot').hidden", timeout=5000)
        page.wait_for_timeout(150)
        check('8. [도면 인쇄 · PDF 저장] → 같은 안내 창(제목에 인쇄·저장)',
              '인쇄' in modal_title() or '저장' in modal_title(), modal_title())
        page.evaluate("() => { window.__respond.reward = 'ok'; document.querySelector('#empAd').click(); }")
        page.wait_for_function("() => window.__calls.some((c) => c.fn === 'print')", timeout=12000)
        check('8. 광고 뒤 인쇄가 실제로 넘어간다(printPage)', True, '')

        # 2-9. 나머지 출력 경로도 모두 게이트를 지난다
        gated_ok = []
        for sel, name in [('#btnFusion', 'Fusion .py'), ('#btnObj', '.obj'), ('#ppQuickPng', 'PNG'),
                          ('#ppQuickPrint', '바로 인쇄'), ('#dxfOutBtn', 'DXF'), ('#dwgOutBtn', 'DWG')]:
            state(subscribed=False, adFreeUntil=0)
            page.evaluate("() => window.__calls.length = 0")
            page.evaluate(f"() => document.querySelector('{sel}').click()")
            page.wait_for_function("() => !document.querySelector('#modalRoot').hidden", timeout=5000)
            gated_ok.append(name)
            close_modal()
        check('9. 인쇄·내보내기 6개 경로 모두 안내 창을 거친다', len(gated_ok) == 6, ', '.join(gated_ok))

        check('10. 페이지 오류 0건', not errs, '; '.join(errs[:3]))
        page.close()
        browser.close()

    bad = [r for r in results if not r[1]]
    print('\n' + ('전체 통과' if not bad else f'실패 {len(bad)}건') + f' / {len(results)}항목')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
