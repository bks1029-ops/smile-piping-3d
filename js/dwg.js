// 이지배관 — DWG 변환 서버(LibreDWG) 연결
// ─────────────────────────────────────────────────────────────────────────────
// DWG는 AutoCAD의 닫힌(바이너리) 형식이라 앱 안에서 직접 읽고 쓸 수 없다. 도쿄 서버에 띄운
// 변환 API(`/convert/dwg-to-dxf`, `/convert/dxf-to-dwg`)가 대신 바꿔 준다.
//  · 서버 주소는 기본값을 쓰고, 설정에서 바꾸면 localStorage 에 남는다.
//  · 서버가 없거나 꺼져 있으면 조용히 실패하고 화면은 DXF 안내로 넘어간다(앱이 멈추지 않게).
export const DEFAULT_API = 'https://129-203-161-246.nip.io';
const KEY = 'smilePiping3d.dwgApi';

export function apiBase() {
  try {
    const v = localStorage.getItem(KEY);
    return String(v || DEFAULT_API).replace(/\/+$/, '');
  } catch (e) { return DEFAULT_API; }
}

export function setApiBase(v) {
  try {
    if (v) localStorage.setItem(KEY, String(v).replace(/\/+$/, ''));
    else localStorage.removeItem(KEY);
  } catch (e) { /* ignore */ }
}

function netError(e) {
  const m = String((e && e.message) || e || '');
  if (/abort/i.test(m)) return '변환 서버가 시간 안에 응답하지 않았습니다';
  if (/Failed to fetch|NetworkError|load failed|ERR_/i.test(m)) {
    return '변환 서버에 연결하지 못했습니다 — 인터넷 연결을 확인해 주세요';
  }
  return m || '변환하지 못했습니다';
}

/** 서버 상태 — { ok, engine, dwg2dxf, dxf2dwg, ... } */
export async function health(opt) {
  const o = opt || {};
  const base = (o.base || apiBase()).replace(/\/+$/, '');
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), o.timeoutMs || 6000);
  try {
    const r = await fetch(`${base}/health`, { signal: ctrl.signal, cache: 'no-store' });
    if (!r.ok) return { ok: false, error: `서버 응답 ${r.status}`, base };
    const j = await r.json();
    return { base, ...j, ok: !!j.ok };
  } catch (e) {
    return { ok: false, error: netError(e), base };
  } finally {
    clearTimeout(timer);
  }
}

/**
 * 파일을 서버에서 변환한다.
 * @param {File} file            .dwg 또는 .dxf
 * @param {'dwg2dxf'|'dxf2dwg'} kind
 * @returns {Promise<{blob:Blob, name:string, ms:number}>}
 */
export async function convert(file, kind, opt) {
  const o = opt || {};
  const base = (o.base || apiBase()).replace(/\/+$/, '');
  const dir = kind === 'dxf2dwg' ? 'dxf-to-dwg' : 'dwg-to-dxf';
  const fd = new FormData();
  fd.append('file', file, file.name || (kind === 'dxf2dwg' ? 'drawing.dxf' : 'drawing.dwg'));
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), o.timeoutMs || 90000);
  let r;
  try {
    r = await fetch(`${base}/convert/${dir}`, { method: 'POST', body: fd, signal: ctrl.signal });
  } catch (e) {
    throw new Error(netError(e));
  } finally {
    clearTimeout(timer);
  }
  if (!r.ok) {
    let msg = '';
    try { const j = await r.json(); msg = j && (j.error || j.detail); } catch (e) { /* ignore */ }
    throw new Error(msg || `변환 서버 오류 ${r.status}`);
  }
  const blob = await r.blob();
  const cd = r.headers.get('Content-Disposition') || '';
  // 한글 파일명은 RFC 5987(filename*=UTF-8''…)로 온다 — 그걸 먼저 읽고, 없으면 filename="…"
  const star = /filename\*=UTF-8''([^;]+)/i.exec(cd);
  const plain = /filename="([^"]+)"/.exec(cd);
  let name = '';
  if (star) { try { name = decodeURIComponent(star[1].trim()); } catch (e) { name = ''; } }
  if (!name && plain) name = plain[1];
  const fallback = String(file.name || 'drawing').replace(/\.(dwg|dxf)$/i, '') + (kind === 'dxf2dwg' ? '.dwg' : '.dxf');
  return { blob, name: name || fallback, ms: Number(r.headers.get('X-Convert-Ms') || 0) };
}
