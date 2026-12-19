// 이지배관 — 광고 게이트 (v120 · 앱 v1.0.31)
//
// 인쇄(PDF 저장) · 파일 내보내기(PNG·JSON·.py·.obj·DXF·DWG) · 공유는 앱에서
// AdMob 보상형 광고 1편을 끝까지 보면 30분 동안 무료로 쓴다.
// (v120·앱 v1.0.31부터 광고 제거 월정액 구독은 없다 — 무료 + 보상형 광고 전용)
//
// **네이티브 앱에서만 동작한다** — 안드로이드 앱이 넣어 주는 window.EasyPipe 브리지가
// 있을 때만 게이트를 세우고, 브라우저로 여는 웹앱은 예전처럼 막힘없이 그대로 쓴다.
//
// 네이티브 쪽(MainActivity.kt)과 주고받는 것:
//   EasyPipe.getAdsState()            → {adFreeUntil, testMode, adReady} JSON (동기)
//   EasyPipe.showRewarded(id)         → EasyPipeAds.onReward(id, 성공, 안내문)

const FREE_PASS_MINUTES = 30;
const BRIDGE_TIMEOUT_MS = 25000;      // 광고 로드 응답을 기다리는 시간
// v141 — 숨김 개발자 모드(대표님 전용 · 버전 배지 5연속 탭) 광고 면제 기억 키.
//  화면에는 아무 표시도 내지 않는다 — 값이 '1'이면 앱(네이티브)에서도 광고 창을 띄우지 않는다.
export const DEV_AD_FREE_KEY = 'easypipe_dev_ad_free_v1';

/** 숨김 개발자 모드(광고 면제)가 켜져 있는지 */
export function isDevAdFree() {
  try { return localStorage.getItem(DEV_AD_FREE_KEY) === '1'; } catch (e) { return false; }
}

let state = { adFreeUntil: 0, testMode: false, adReady: false };
let seq = 0;
const pending = new Map();
let stylesInjected = false;

/** 안드로이드 앱(광고 브리지가 있는 환경)인지 */
export function isNativeApp() {
  return !!(window.EasyPipe && typeof window.EasyPipe.getAdsState === 'function');
}

/** 지금 앱이 알려 주는 무료 이용 상태를 읽는다. */
export function adsState() {
  if (!isNativeApp()) {
    return { adFreeUntil: 0, testMode: false, adReady: false };
  }
  try {
    const j = JSON.parse(window.EasyPipe.getAdsState() || '{}');
    state = {
      adFreeUntil: Number(j.adFreeUntil) || 0,
      testMode: !!j.testMode,
      adReady: !!j.adReady,
    };
  } catch (e) {
    // 상태를 못 읽으면 막는 쪽으로 둔다 — 인쇄·저장은 앱에서 광고로 연다.
    state = { adFreeUntil: 0, testMode: false, adReady: false };
  }
  return state;
}

function hasAccess() {
  // v141 — 개발자 모드(광고 면제)면 앱에서도 광고 창 없이 바로 실행한다.
  if (isDevAdFree()) return true;
  const s = adsState();
  return Number(s.adFreeUntil) > Date.now();
}

/** 웹 게이트가 네이티브 응답을 받는 자리 — MainActivity.callJs() 가 여기를 부른다. */
window.EasyPipeAds = {
  onReward(callbackId, ok, message) { settle(callbackId, ok, message); },
};

function settle(callbackId, ok, message) {
  const done = pending.get(callbackId);
  if (!done) return;
  pending.delete(callbackId);
  done(!!ok, message || '');
}

/** 네이티브 브리지 한 번 호출 → 콜백(Promise)으로 정리. */
function callBridge(method, timeoutMs = BRIDGE_TIMEOUT_MS) {
  return new Promise((resolve) => {
    const b = window.EasyPipe;
    if (!b || typeof b[method] !== 'function') {
      resolve({ ok: false, message: '이 앱 버전에서는 이용할 수 없습니다. 앱을 업데이트해 주세요.' });
      return;
    }
    const id = `${method}-${++seq}`;
    const timer = setTimeout(() => {
      pending.delete(id);
      resolve({ ok: false, message: '응답이 없습니다. 잠시 후 다시 시도해 주세요.' });
    }, timeoutMs);
    pending.set(id, (ok, message) => {
      clearTimeout(timer);
      resolve({ ok, message });
    });
    try {
      b[method](id);
    } catch (e) {
      clearTimeout(timer);
      pending.delete(id);
      resolve({ ok: false, message: '앱과 연결하지 못했습니다.' });
    }
  });
}

/**
 * 인쇄·내보내기·공유 앞에 서는 게이트.
 * 앱이 아니거나, 광고로 연 무료 시간이면 그대로 실행한다.
 * @param {string} label  무엇을 하려는지 (예: '도면 인쇄 · PDF 저장')
 * @param {Function} run  실제 작업
 */
export function gateOutput(label, run) {
  if (typeof run !== 'function') return;
  if (!isNativeApp()) { run(); return; }
  if (hasAccess()) { run(); return; }
  openRewardGate(label, run);
}

// ── 안내 창 ────────────────────────────────────────────────
function openRewardGate(label, run) {
  const app = window.__app;
  if (!app || typeof app.openModal !== 'function') return;
  injectStyles();
  const what = label || '인쇄 · 저장';
  const body = `
    <p class="emp-lead"><b>${what}</b> 기능은 광고 한 편을 보면 무료로 이용할 수 있습니다.</p>
    <div class="emp-card">
      <div class="emp-row">
        <div class="emp-txt">
          <b>광고 보고 무료로 이용</b>
          <span>보상형 광고 1편을 끝까지 보면 ${FREE_PASS_MINUTES}분 동안 인쇄·저장·공유를 광고 없이 씁니다.</span>
        </div>
        <button type="button" class="btn accent emp-go" id="empAd">광고 보기</button>
      </div>
    </div>
    <p class="emp-status" id="empStatus" hidden></p>
    <p class="hint emp-note">광고는 Google AdMob으로 게재되며, 광고를 보지 않고 “다음에”를 누르면 광고는 요청되지 않습니다.</p>`;

  app.openModal({ title: '인쇄 · 저장 이용', body, actions: [{ label: '다음에', cls: 'ghost' }] });

  const $ = (id) => document.getElementById(id);
  // 모달을 다시 그리면 이전 노드가 사라진다 — 지금 화면의 노드만 다룬다.
  const adBtn = $('empAd');
  const status = $('empStatus');
  if (!status) return;

  const setBusy = (on) => {
    if (adBtn) adBtn.disabled = !!on;
  };
  const setStatus = (text, kind) => {
    if (!status) return;
    status.hidden = !text;
    status.className = 'emp-status' + (kind ? ' ' + kind : '');
    status.textContent = text || '';
  };
  const finish = (message) => {
    try { app.closeModal(); } catch (e) { /* 이미 닫힘 */ }
    if (message && typeof app.toast === 'function') app.toast(message);
    // 광고 창이 완전히 닫힌 뒤에 원래 작업(인쇄·저장)을 실행한다.
    setTimeout(() => { try { run(); } catch (e) { /* 원래 작업이 직접 안내한다 */ } }, 350);
  };

  if (adBtn) adBtn.addEventListener('click', async () => {
    setBusy(true);
    setStatus('광고를 불러오는 중입니다…', 'busy');
    const res = await callBridge('showRewarded');
    if (res.ok) {
      finish('광고 시청 완료 — ' + FREE_PASS_MINUTES + '분 동안 광고 없이 이용할 수 있습니다.');
      return;
    }
    setBusy(false);
    setStatus(res.message || '광고를 띄우지 못했습니다. 잠시 후 다시 시도해 주세요.', 'err');
  });
}

function injectStyles() {
  if (stylesInjected || document.getElementById('empStyles')) return;
  stylesInjected = true;
  const css = `
    .emp-lead { margin: 0 0 10px; font-size: 13px; line-height: 1.6; color: var(--text-2, #c7cfda); }
    .emp-lead b { color: var(--text, #eef2f7); }
    .emp-card { display: flex; flex-direction: column; gap: 8px; margin: 2px 0 8px; }
    .emp-row {
      display: flex; align-items: center; gap: 10px;
      padding: 11px 12px; border-radius: 12px;
      border: 1px solid rgba(245, 166, 35, 0.35); background: rgba(245, 166, 35, 0.07);
    }
    .emp-txt { flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
    .emp-txt b { font-size: 13px; color: var(--text, #eef2f7); }
    .emp-txt span { font-size: 11.5px; line-height: 1.5; color: var(--muted, #93a0b1); }
    .emp-row .btn { flex: 0 0 auto; white-space: nowrap; }
    .emp-status {
      margin: 6px 0 0; padding: 8px 10px; border-radius: 9px; font-size: 12px; line-height: 1.5;
      background: rgba(255, 255, 255, 0.06); color: var(--text, #eef2f7);
    }
    .emp-status.busy { color: var(--accent, #f5a623); }
    .emp-status.err { background: rgba(255, 90, 90, 0.12); color: #ffb1b1; }
    .emp-note { margin: 6px 0 0; }
    .emp-row .btn:disabled { opacity: .45; }
    @media (max-width: 430px) {
      .emp-row { flex-wrap: wrap; }
      .emp-row .btn { width: 100%; }
    }`;
  const el = document.createElement('style');
  el.id = 'empStyles';
  el.textContent = css;
  document.head.appendChild(el);
}
