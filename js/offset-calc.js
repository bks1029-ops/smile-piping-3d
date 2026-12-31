// 이지배관 — 🧮 오프셋 계산기 (v157)
//
// 현장에서 45° 엘보 오프셋(가로·세로 치수 → 파이프 절단길이)과
// 임의 각도 엘보(가로·세로 → 엘보 각도·절단길이)를 바로 계산한다.
// 표준 치수는 store.js 의 KS B 1522 / ASME B16.9 표(ELBOW_FACE · ELBOW45_FACE)를 그대로 쓴다.
//  · LR(롱 1.5D): R = ELBOW_FACE[bore]×1000 (mm) · 45° 테이크오프 = ELBOW45_FACE[bore]×1000
//  · SR(숏 1.0D): R = LR × 2/3 · 45°/임의 각 테이크오프 = R × tan(각도/2)
// 계산기 모달은 3D 장면·선택 상태를 건드리지 않는다(자체 오버레이 #offsetCalcRoot).
import { BORE_KEYS, ELBOW_FACE, ELBOW45_FACE } from './store.js?v=158';

export const DEFAULT_BORE = '100A';
export const TAN_225 = Math.tan(Math.PI / 8); // tan(45°/2) = √2 − 1

const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
const num = (v, d) => (Number.isFinite(v) ? v : d);

// 소수 1자리 고정 표시 (현장 표기: 848.5 · 1000.0)
export function fmt1(v) {
  if (!Number.isFinite(v)) return '—';
  const r = Math.round((v + (v >= 0 ? 1e-9 : -1e-9)) * 10) / 10;
  return (Object.is(r, -0) ? 0 : r).toFixed(1);
}
// 현장용 정수 반올림 (721.5 → 722)
export function fmtInt(v) {
  if (!Number.isFinite(v)) return '—';
  const r = Math.round(v + (v >= 0 ? 1e-9 : -1e-9));
  return String(Object.is(r, -0) ? 0 : r);
}
// 입력값·정수 표시 — 불필요한 .0 없이
export function fmtNum(v) {
  if (!Number.isFinite(v)) return '—';
  const r = Math.round(v * 100) / 100;
  return Math.abs(r - Math.round(r)) < 1e-9 ? String(Math.round(r)) : String(r);
}

export function isCalcBore(bore) {
  return typeof bore === 'string' && has(ELBOW_FACE, bore) && has(ELBOW45_FACE, bore);
}

// 90° LR 엘보 중심~끝 = 곡률반경 R (mm). SR(1.0D)은 표 값의 2/3 로 환산(15A~25A 소구경도 같은 환산).
export function elbowRadiusMm(bore, sr) {
  const b = isCalcBore(bore) ? bore : DEFAULT_BORE;
  const rLr = ELBOW_FACE[b] * 1000;
  return sr ? rLr * (2 / 3) : rLr;
}

// 45° 엘보 테이크오프(중심~끝, mm)
//  · LR: 표 그대로 — 100A 63.5mm · 200A 127.0mm
//  · SR: R × tan(45°/2)
export function takeoff45Mm(bore, sr) {
  const b = isCalcBore(bore) ? bore : DEFAULT_BORE;
  if (!sr) return ELBOW45_FACE[b] * 1000;
  return elbowRadiusMm(b, true) * TAN_225;
}

function parseNum(raw) {
  if (raw === null || raw === undefined) return null;
  const s = String(raw).trim();
  if (s === '') return null;
  const n = Number(s);
  return Number.isFinite(n) ? n : NaN;
}

// ── 탭 1: 45° 엘보 ───────────────────────────────────────────────────────
//  · 세로 또는 가로 중 하나만: 중심~중심 = 입력값 × √2
//  · 둘 다 입력: |가로−세로| > 0.5mm 이면 짧은 쪽 × √2 가 45° 대각선,
//    긴 쪽과의 차이는 남는 직관 구간(extra)으로 안내. (0.5mm 안이면 같은 값으로 본다)
//  · 최종 절단길이 = 중심~중심 − 엘보 45° 테이크오프×2 − 루트 갭×2
export function calc45(opts) {
  const o = opts || {};
  const sr = !!o.sr;
  const bore = isCalcBore(o.bore) ? o.bore : DEFAULT_BORE;
  const R = elbowRadiusMm(bore, sr);
  const elbow = takeoff45Mm(bore, sr);
  const base = {
    mode: '45', bore, sr, R, elbow, gap: 0, valid: false, empty: false, tooShort: false, error: '', warn: '',
  };

  const gapRaw = parseNum(o.gap);
  if (gapRaw !== null && (Number.isNaN(gapRaw) || gapRaw < 0)) {
    return Object.assign(base, { error: '루트 갭은 0 이상의 숫자로 넣어 주세요.' });
  }
  const gap = gapRaw === null ? 0 : gapRaw;
  base.gap = gap;

  const vr = parseNum(o.vertical);
  const hr = parseNum(o.horizontal);
  if (vr !== null && (Number.isNaN(vr) || vr <= 0)) {
    return Object.assign(base, { error: '세로(높이차)는 0보다 큰 숫자로 넣어 주세요.' });
  }
  if (hr !== null && (Number.isNaN(hr) || hr <= 0)) {
    return Object.assign(base, { error: '가로(수평거리)는 0보다 큰 숫자로 넣어 주세요.' });
  }
  if (vr === null && hr === null) {
    return Object.assign(base, { empty: true, error: '세로(높이차) 또는 가로(수평거리) 중 하나만 넣어도 계산합니다.' });
  }

  let leg;
  let extra = 0;
  let extraAxis = null;
  let auto;
  if (vr !== null && hr !== null) {
    const diff = Math.abs(hr - vr);
    if (diff > 0.5) {
      leg = Math.min(hr, vr);
      extra = diff;
      extraAxis = hr > vr ? 'h' : 'v';
    } else {
      leg = (hr + vr) / 2;
    }
    auto = 'both';
  } else if (vr !== null) {
    leg = vr;
    auto = 'fromV';
  } else {
    leg = hr;
    auto = 'fromH';
  }

  const center = leg * Math.SQRT2;
  const cut = center - 2 * elbow - 2 * gap;
  const out = Object.assign(base, {
    leg, h: hr, v: vr, center, cut, extra, extraAxis, auto,
    angleDeg: 45, angleInt: 45, elbowRef: elbow, elbowRefInt: null,
    valid: cut > 0, tooShort: cut <= 0,
  });
  if (cut <= 0) {
    out.warn = `거리가 너무 짧습니다 — 중심~중심 ${fmt1(center)}mm 에서 45° 엘보 2개(${fmt1(elbow * 2)}mm)`
      + (gap > 0 ? ` + 루트 갭 2곳(${fmt1(gap * 2)}mm)` : '')
      + `를 빼면 절단 ${fmt1(cut)}mm 입니다.`;
  }
  return out;
}

// ── 탭 2: 각도 구하기 (임의 각도 엘보) ──────────────────────────────────
//  · 빗변(중심~중심) = √(가로² + 세로²)
//  · 엘보 각도 = atan2(세로, 가로) [도] — 소수 1자리 + 정수 반올림(약 N°) 병기
//  · 엘보 1개 길이 = R × tan(각도 / 2)  (정수 반올림 각도 기준 값도 참고로 병기)
//  · 최종 절단길이 = 빗변 − 엘보×2 − 루트 갭×2
export function calcAngle(opts) {
  const o = opts || {};
  const sr = !!o.sr;
  const bore = isCalcBore(o.bore) ? o.bore : DEFAULT_BORE;
  const R = elbowRadiusMm(bore, sr);
  const base = {
    mode: 'angle', bore, sr, R, gap: 0, valid: false, empty: false, tooShort: false, error: '', warn: '',
  };

  const gapRaw = parseNum(o.gap);
  if (gapRaw !== null && (Number.isNaN(gapRaw) || gapRaw < 0)) {
    return Object.assign(base, { error: '루트 갭은 0 이상의 숫자로 넣어 주세요.' });
  }
  const gap = gapRaw === null ? 0 : gapRaw;
  base.gap = gap;

  const hr = parseNum(o.horizontal);
  const vr = parseNum(o.vertical);
  if (hr === null || vr === null) {
    return Object.assign(base, { empty: true, error: '가로(수평거리)와 세로(높이차)를 둘 다 넣어 주세요.' });
  }
  if (Number.isNaN(hr) || hr <= 0) {
    return Object.assign(base, { error: '가로(수평거리)는 0보다 큰 숫자로 넣어 주세요. (0이면 각도 0°)' });
  }
  if (Number.isNaN(vr) || vr <= 0) {
    return Object.assign(base, { error: '세로(높이차)는 0보다 큰 숫자로 넣어 주세요. (0이면 각도 0°)' });
  }

  const h = hr;
  const v = vr;
  const hyp = Math.hypot(h, v);
  const angleDeg = Math.atan2(v, h) * 180 / Math.PI; // 0° < 각도 < 90°
  if (!(angleDeg >= 0.05 && angleDeg <= 89.95)) {
    return Object.assign(base, { empty: true, error: '각도가 0° 또는 90°에 너무 가깝습니다 — 가로·세로를 다시 확인해 주세요.' });
  }
  const angleInt = Math.min(90, Math.max(1, Math.round(angleDeg)));
  const elbow = R * Math.tan(angleDeg * Math.PI / 360);
  const elbowInt = R * Math.tan(angleInt * Math.PI / 360);
  const cut = hyp - 2 * elbow - 2 * gap;
  const out = Object.assign(base, {
    h, v, hyp, angleDeg, angleInt, elbow, elbowInt, cut,
    valid: cut > 0, tooShort: cut <= 0,
  });
  if (cut <= 0) {
    out.warn = `거리가 너무 짧습니다 — 빗변 ${fmt1(hyp)}mm 에서 ${fmt1(angleDeg)}° 엘보 2개(${fmt1(elbow * 2)}mm)`
      + (gap > 0 ? ` + 루트 갭 2곳(${fmt1(gap * 2)}mm)` : '')
      + `를 빼면 절단 ${fmt1(cut)}mm 입니다.`;
  }
  return out;
}

// 결과 한 줄 복사 문구
//  예) [100A · 45° LR] 세로 600 → 중심 848.5mm · 엘보 63.5×2 · 절단 721.5mm
export function copyText(r) {
  if (!r || !r.valid) return '';
  const spec = r.sr ? 'SR' : 'LR';
  const g = r.gap > 0 ? ` · 갭 ${fmtNum(r.gap)}×2` : '';
  if (r.mode === '45') {
    let dims;
    if (r.auto === 'fromV') dims = `세로 ${fmtNum(r.v)}`;
    else if (r.auto === 'fromH') dims = `가로 ${fmtNum(r.h)}`;
    else dims = `가로 ${fmtNum(r.h)} · 세로 ${fmtNum(r.v)}`;
    const ex = r.extra > 0 ? ` · 남는 직관 ${fmt1(r.extra)}mm` : '';
    return `[${r.bore} · 45° ${spec}] ${dims} → 중심 ${fmt1(r.center)}mm${ex} · 엘보 ${fmt1(r.elbow)}×2${g} · 절단 ${fmt1(r.cut)}mm`;
  }
  return `[${r.bore} · ${spec}] 가로 ${fmtNum(r.h)} · 세로 ${fmtNum(r.v)} → 빗변 ${fmt1(r.hyp)}mm`
    + ` · 각도 ${fmt1(r.angleDeg)}°(약 ${r.angleInt}°) · 엘보 ${fmt1(r.elbow)}×2${g} · 절단 ${fmt1(r.cut)}mm`;
}

function esc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

// ── 동적 직각삼각형 SVG 도해 ─────────────────────────────────────────────
// 가로·세로·빗변·각도(°)·양쪽 엘보(주황)·✂ 절단 구간(초록)을 한눈에.
const D_W = 380;
const D_H = 270;
const D_L = 34;
const D_R = 280;
const D_T = 48;
const D_B = 208;
const r1 = (v) => Math.round(v * 10) / 10;

export function buildDiagram(r) {
  if (!r || (r.error && !r.tooShort)) {
    return '<div class="occ-diag-empty">치수를 넣으면 여기에 도해가 그려집니다</div>';
  }
  const is45 = r.mode === '45';
  const totalW = is45 ? r.leg + (r.extraAxis === 'h' ? r.extra : 0) : r.h;
  const totalH = is45 ? r.leg + (r.extraAxis === 'v' ? r.extra : 0) : r.v;
  const sxMm = is45 && r.extraAxis === 'h' ? r.extra : 0;
  const exMm = is45 ? sxMm + r.leg : r.h;
  const eyMm = is45 ? r.leg : r.v;
  const hypMm = is45 ? r.center : r.hyp;
  const angle = is45 ? 45 : r.angleDeg;

  const scale = Math.min((D_R - D_L) / totalW, (D_B - D_T) / totalH);
  const shapeW = totalW * scale;
  const shapeH = totalH * scale;
  const ox = D_L + ((D_R - D_L) - shapeW) / 2;
  const oyTop = D_T + ((D_B - D_T) - shapeH) / 2;
  const yBottom = oyTop + shapeH;
  const PX = (x) => ox + x * scale;
  const PY = (y) => yBottom - y * scale;

  const O = { x: PX(0), y: PY(0) };
  const D = { x: PX(totalW), y: PY(0) };
  const TOP = { x: PX(totalW), y: PY(totalH) };
  const S = { x: PX(sxMm), y: PY(0) };
  const E = { x: PX(exMm), y: PY(eyMm) };

  const dx = E.x - S.x;
  const dy = E.y - S.y;
  const lenPx = Math.hypot(dx, dy) || 1;
  const ux = dx / lenPx;
  const uy = dy / lenPx;
  const nx = uy;   // 바깥(대각선 위쪽·왼쪽) 법선
  const ny = -ux;

  const tPx = Math.min(r.elbow * (lenPx / hypMm), lenPx * 0.42);
  const e1a = { x: S.x, y: S.y };
  const e1b = { x: S.x + ux * tPx, y: S.y + uy * tPx };
  const e2a = { x: E.x - ux * tPx, y: E.y - uy * tPx };
  const e2b = { x: E.x, y: E.y };
  const cutLen = lenPx - 2 * tPx;

  const rArc = Math.max(10, Math.min(24, lenPx * 0.2, Math.max(12, (D.x - S.x) * 0.45)));
  const arcEnd = { x: S.x + ux * rArc, y: S.y + uy * rArc };
  const halfRad = (angle * Math.PI / 180) / 2;
  const angTxtR = rArc + 15;
  const angTx = S.x + Math.cos(halfRad) * angTxtR;
  const angTy = S.y - Math.sin(halfRad) * angTxtR;

  const halo = 'stroke="#141a21" stroke-width="3.5" paint-order="stroke" stroke-linejoin="round"';

  const parts = [];
  parts.push(`<svg class="occ-svg" viewBox="0 0 ${D_W} ${D_H}" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false">`);

  // ① 가로·세로 안내 점선
  parts.push(`<line x1="${r1(O.x)}" y1="${r1(O.y)}" x2="${r1(D.x)}" y2="${r1(D.y)}" stroke="#3a4858" stroke-width="1.2" stroke-dasharray="4 4"/>`);
  parts.push(`<line x1="${r1(D.x)}" y1="${r1(D.y)}" x2="${r1(TOP.x)}" y2="${r1(TOP.y)}" stroke="#3a4858" stroke-width="1.2" stroke-dasharray="4 4"/>`);

  // ② 남는 직관 (45°에서 가로·세로가 다를 때)
  if (is45 && r.extraAxis === 'h' && r.extra > 0) {
    parts.push(`<line x1="${r1(O.x)}" y1="${r1(O.y)}" x2="${r1(S.x)}" y2="${r1(S.y)}" stroke="#93a7bb" stroke-width="5" stroke-linecap="round"/>`);
  }
  if (is45 && r.extraAxis === 'v' && r.extra > 0) {
    parts.push(`<line x1="${r1(E.x)}" y1="${r1(E.y)}" x2="${r1(TOP.x)}" y2="${r1(TOP.y)}" stroke="#93a7bb" stroke-width="5" stroke-linecap="round"/>`);
  }

  // ③ 대각선 기준선 · 절단 구간(초록) · 양쪽 엘보(주황)
  parts.push(`<line x1="${r1(S.x)}" y1="${r1(S.y)}" x2="${r1(E.x)}" y2="${r1(E.y)}" stroke="#4b5c70" stroke-width="3" stroke-linecap="round"/>`);
  if (r.valid && cutLen > 1) {
    parts.push(`<line x1="${r1(e1b.x)}" y1="${r1(e1b.y)}" x2="${r1(e2a.x)}" y2="${r1(e2a.y)}" stroke="#4ce4a4" stroke-width="6" stroke-linecap="round"/>`);
  } else {
    parts.push(`<line x1="${r1(S.x)}" y1="${r1(S.y)}" x2="${r1(E.x)}" y2="${r1(E.y)}" stroke="#ff6b6b" stroke-width="3" stroke-dasharray="5 4" stroke-linecap="round"/>`);
  }
  parts.push(`<line x1="${r1(e1a.x)}" y1="${r1(e1a.y)}" x2="${r1(e1b.x)}" y2="${r1(e1b.y)}" stroke="#ffb347" stroke-width="9" stroke-linecap="round"/>`);
  parts.push(`<line x1="${r1(e2a.x)}" y1="${r1(e2a.y)}" x2="${r1(e2b.x)}" y2="${r1(e2b.y)}" stroke="#ffb347" stroke-width="9" stroke-linecap="round"/>`);

  // ④ 각도 호
  parts.push(`<path d="M ${r1(S.x + rArc)} ${r1(S.y)} A ${r1(rArc)} ${r1(rArc)} 0 0 0 ${r1(arcEnd.x)} ${r1(arcEnd.y)}" fill="none" stroke="#ffd28a" stroke-width="1.6"/>`);

  // ⑤ 글자 — 가로(아래)·세로(오른쪽)
  const hAuto = is45 && r.auto === 'fromV';
  const vAuto = is45 && r.auto === 'fromH';
  const hTxt = `가로 ${fmtNum(totalW)}${hAuto ? ' (자동)' : ''}`;
  const vTxt = `세로 ${fmtNum(totalH)}${vAuto ? ' (자동)' : ''}`;
  parts.push(`<text x="${r1((O.x + D.x) / 2)}" y="${r1(O.y + 20)}" text-anchor="middle" font-size="12" font-weight="600" fill="#c9d6e3" ${halo}>${esc(hTxt)}</text>`);
  parts.push(`<text x="${r1(D.x + 8)}" y="${r1((D.y + TOP.y) / 2 + 4)}" text-anchor="start" font-size="12" font-weight="600" fill="#c9d6e3" ${halo}>${esc(vTxt)}</text>`);

  // ⑥ 남는 직관 라벨 — 옆의 엘보 라벨과 겹치지 않게 바깥쪽(직관 구간의 바깥 끝)으로 민다
  const hasH = is45 && r.extraAxis === 'h' && r.extra > 0;
  const hasV = is45 && r.extraAxis === 'v' && r.extra > 0;
  if (hasH) {
    const ex1 = O.x + (S.x - O.x) * 0.32;
    parts.push(`<text x="${r1(ex1)}" y="${r1(O.y - 9)}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#ffd28a" ${halo}>직관 ${fmtNum(r.extra)}</text>`);
  } else if (hasV) {
    parts.push(`<text x="${r1(TOP.x - 8)}" y="${r1((E.y + TOP.y) / 2 + 4)}" text-anchor="end" font-size="10.5" font-weight="700" fill="#ffd28a" ${halo}>직관 ${fmtNum(r.extra)}</text>`);
  }

  // ⑦ 빗변(중심~중심) · ✂ 절단 라벨 — 대각선 바깥쪽에 두 줄
  const midX = (S.x + E.x) / 2;
  const midY = (S.y + E.y) / 2;
  const lpx = midX + nx * 22;
  const lpy = midY + ny * 22;
  const hypTxt = is45 ? `중심~중심 ${fmt1(r.center)}` : `빗변 ${fmt1(r.hyp)}`;
  const cutTxt = r.valid ? `✂ 절단 ${fmt1(r.cut)}` : `✂ 절단 불가 (${fmt1(r.cut)})`;
  parts.push(`<text x="${r1(lpx)}" y="${r1(lpy - 3)}" text-anchor="middle" font-size="12.5" font-weight="700" fill="#dbe6f1" ${halo}>${esc(hypTxt)}</text>`);
  parts.push(`<text x="${r1(lpx)}" y="${r1(lpy + 13)}" text-anchor="middle" font-size="13" font-weight="800" fill="${r.valid ? '#4ce4a4' : '#ff8080'}" ${halo}>${esc(cutTxt)}</text>`);

  // ⑧ 양쪽 엘보 라벨 — 직관 구간이 있으면 그 라벨과 겹치지 않게 대각선 안쪽으로 살짝 민다
  const eTxt = `엘보 ${fmt1(r.elbow)}`;
  const s1 = hasH ? 16 : 0;
  const s2 = hasV ? -16 : 0;
  const e1x = (e1a.x + e1b.x) / 2 + ux * s1 + nx * 16;
  const e1y = (e1a.y + e1b.y) / 2 + uy * s1 + ny * 16;
  const e2x = (e2a.x + e2b.x) / 2 + ux * s2 + nx * 16;
  const e2y = (e2a.y + e2b.y) / 2 + uy * s2 + ny * 16;
  parts.push(`<text x="${r1(e1x)}" y="${r1(e1y)}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#ffb347" ${halo}>${esc(eTxt)}</text>`);
  parts.push(`<text x="${r1(e2x)}" y="${r1(e2y)}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#ffb347" ${halo}>${esc(eTxt)}</text>`);

  // ⑨ 각도 글자
  if (is45) {
    parts.push(`<text x="${r1(angTx)}" y="${r1(angTy + 4)}" text-anchor="middle" font-size="12" font-weight="800" fill="#ffd28a" ${halo}>45°</text>`);
  } else {
    const aText = `${fmt1(r.angleDeg)}°`;
    const aSub = `약 ${r.angleInt}°`;
    parts.push(`<text x="${r1(angTx)}" y="${r1(angTy + 2)}" text-anchor="middle" font-size="12.5" font-weight="800" fill="#ffd28a" ${halo}>${esc(aText)}</text>`);
    parts.push(`<text x="${r1(angTx)}" y="${r1(angTy + 15)}" text-anchor="middle" font-size="10" font-weight="600" fill="#e8c98a" ${halo}>(${esc(aSub)})</text>`);
  }

  parts.push('</svg>');
  return parts.join('');
}

// ── 계산기 모달 UI ───────────────────────────────────────────────────────
const TEMPLATE = (boreOptions) => `
  <div class="occ-backdrop" data-occ-close="1"></div>
  <section class="occ-card" role="dialog" aria-modal="true" aria-labelledby="occTitle" tabindex="-1">
    <header class="occ-head">
      <div class="occ-title-wrap">
        <b class="occ-title" id="occTitle">🧮 오프셋 계산기</b>
        <span class="occ-sub">45° 엘보 절단길이 · 각도 구하기</span>
      </div>
      <button type="button" class="occ-x" id="occClose" aria-label="계산기 닫기" title="닫기 (ESC)">✕</button>
    </header>
    <div class="occ-body">
      <div class="occ-tabs" role="tablist" aria-label="계산 방식">
        <button type="button" class="occ-tab active" id="occTab45" role="tab" aria-selected="true" aria-controls="occPane45" data-occ-tab="45">45° 엘보</button>
        <button type="button" class="occ-tab" id="occTabAngle" role="tab" aria-selected="false" aria-controls="occPaneAngle" data-occ-tab="angle">각도 구하기</button>
      </div>
      <div class="occ-opts">
        <label class="occ-opt">구경
          <select id="occBore" aria-label="관경">${boreOptions}</select>
        </label>
        <div class="occ-opt occ-opt-elbow">엘보 반경
          <div class="occ-seg" role="group" aria-label="엘보 반경 (롱·숏)">
            <button type="button" class="occ-seg-btn active" id="occLr" data-occ-sr="0" aria-pressed="true" title="롱 엘보 1.5D (LR) — KS B 1522 표">롱 1.5D (LR)</button>
            <button type="button" class="occ-seg-btn" id="occSr" data-occ-sr="1" aria-pressed="false" title="숏 엘보 1.0D (SR) — 반경 = LR × 2/3">숏 1.0D (SR)</button>
          </div>
        </div>
      </div>

      <div class="occ-pane" id="occPane45" role="tabpanel" aria-labelledby="occTab45">
        <div class="occ-inputs">
          <label class="occ-field">세로 <i>(높이차)</i>
            <span class="occ-in"><input id="occV45" type="number" inputmode="decimal" step="10" min="0" placeholder="예 600" autocomplete="off"><span>mm</span></span>
          </label>
          <label class="occ-field">가로 <i>(수평거리)</i>
            <span class="occ-in"><input id="occH45" type="number" inputmode="decimal" step="10" min="0" placeholder="비우면 같게" autocomplete="off"><span>mm</span></span>
          </label>
          <label class="occ-field">루트 갭 <i>(2곳)</i>
            <span class="occ-in"><input id="occGap45" type="number" inputmode="decimal" step="0.5" min="0" value="0" autocomplete="off"><span>mm</span></span>
          </label>
        </div>
        <p class="occ-hint" id="occHint45">하나만 넣어도 45° 대각선(×√2)으로 계산합니다. 둘 다 넣으면 짧은 쪽이 45° 대각선, 긴 쪽과의 차이는 남는 직관으로 표시합니다.</p>
      </div>

      <div class="occ-pane" id="occPaneAngle" role="tabpanel" aria-labelledby="occTabAngle" hidden>
        <div class="occ-inputs">
          <label class="occ-field">가로 <i>(수평거리)</i>
            <span class="occ-in"><input id="occHAngle" type="number" inputmode="decimal" step="10" min="0" placeholder="예 800" autocomplete="off"><span>mm</span></span>
          </label>
          <label class="occ-field">세로 <i>(높이차)</i>
            <span class="occ-in"><input id="occVAngle" type="number" inputmode="decimal" step="10" min="0" placeholder="예 600" autocomplete="off"><span>mm</span></span>
          </label>
          <label class="occ-field">루트 갭 <i>(2곳)</i>
            <span class="occ-in"><input id="occGapAngle" type="number" inputmode="decimal" step="0.5" min="0" value="0" autocomplete="off"><span>mm</span></span>
          </label>
        </div>
        <p class="occ-hint" id="occHintAngle">빗변 = √(가로²+세로²) · 엘보 각도 = atan2(세로, 가로) · 엘보 1개 = R×tan(각도/2) — 그 각도 엘보 2개를 뺀 절단길이를 계산합니다.</p>
      </div>

      <div class="occ-diagram" id="occDiagram" aria-hidden="true"></div>
      <div class="occ-result" id="occResult"></div>
      <div class="occ-actions">
        <button type="button" class="btn accent occ-copy" id="occCopy" disabled>📋 결과 복사</button>
        <span class="occ-copy-msg" id="occCopyMsg" role="status" aria-live="polite"></span>
      </div>
      <p class="occ-note">표준 치수 KS B 1522 / ASME B16.9 (15A~600A) · 루트 갭은 양쪽 2곳에서 뺍니다. · 숏 엘보(SR)는 LR 반경 × 2/3 환산(15A~25A 포함).</p>
    </div>
  </section>`;

export class OffsetCalc {
  constructor(opts) {
    const o = opts || {};
    this.app = o.app || null;
    this.tab = '45';
    this.bore = DEFAULT_BORE;
    this.sr = false;
    this.openFlag = false;
    this.model = null;
    this.el = {};
    this.copyTimer = 0;
  }

  setup() {
    this.inject();
    this.bind();
    this.refresh();
  }

  inject() {
    let root = document.getElementById('offsetCalcRoot');
    if (!root) {
      root = document.createElement('div');
      root.id = 'offsetCalcRoot';
      root.className = 'occ-root';
      root.hidden = true;
      const opts = BORE_KEYS.map((b) => `<option value="${b}"${b === this.bore ? ' selected' : ''}>${b}</option>`).join('');
      root.innerHTML = TEMPLATE(opts);
      document.body.appendChild(root);
    }
    this.el.root = root;
    this.el.card = root.querySelector('.occ-card');
    this.el.close = root.querySelector('#occClose');
    this.el.tab45 = root.querySelector('#occTab45');
    this.el.tabAngle = root.querySelector('#occTabAngle');
    this.el.pane45 = root.querySelector('#occPane45');
    this.el.paneAngle = root.querySelector('#occPaneAngle');
    this.el.bore = root.querySelector('#occBore');
    this.el.lr = root.querySelector('#occLr');
    this.el.sr = root.querySelector('#occSr');
    this.el.v45 = root.querySelector('#occV45');
    this.el.h45 = root.querySelector('#occH45');
    this.el.gap45 = root.querySelector('#occGap45');
    this.el.hAngle = root.querySelector('#occHAngle');
    this.el.vAngle = root.querySelector('#occVAngle');
    this.el.gapAngle = root.querySelector('#occGapAngle');
    this.el.diagram = root.querySelector('#occDiagram');
    this.el.result = root.querySelector('#occResult');
    this.el.copy = root.querySelector('#occCopy');
    this.el.copyMsg = root.querySelector('#occCopyMsg');
  }

  bind() {
    const e = this.el;
    const openers = [document.getElementById('btnOffsetCalc'), document.getElementById('btnOffsetCalcDrawer')];
    openers.forEach((b) => {
      if (b) b.addEventListener('click', () => this.open());
    });
    if (e.close) e.close.addEventListener('click', () => this.close());
    if (e.root) {
      e.root.addEventListener('click', (ev) => {
        const t = ev.target;
        if (t && t.getAttribute && t.getAttribute('data-occ-close') === '1') this.close();
      });
    }
    [e.tab45, e.tabAngle].forEach((b) => {
      if (b) b.addEventListener('click', () => this.setTab(b.getAttribute('data-occ-tab')));
    });
    [e.lr, e.sr].forEach((b) => {
      if (b) b.addEventListener('click', () => this.setSr(b.getAttribute('data-occ-sr') === '1'));
    });
    if (e.bore) e.bore.addEventListener('change', () => { this.bore = e.bore.value; this.refresh(); });
    [e.v45, e.h45, e.gap45, e.hAngle, e.vAngle, e.gapAngle].forEach((inp) => {
      if (inp) inp.addEventListener('input', () => this.refresh());
    });
    if (e.copy) e.copy.addEventListener('click', () => this.copyResult());
  }

  isOpen() { return !!this.openFlag; }

  setTab(tab) {
    this.tab = tab === 'angle' ? 'angle' : '45';
    this.refresh();
  }

  setSr(sr) {
    this.sr = !!sr;
    this.refresh();
  }

  open() {
    const e = this.el;
    if (!e.root) return;
    const app = this.app;
    // 먼저 계산기를 '열림' 상태로 만들어 둔다 — 아래에서 다른 오버레이(설정 모달·모바일 도구 서랍)를 닫을 때
    // releaseOverlayEntry 가 '열린 창이 없다'고 착각해 뒤로가기 히스토리 항목을 거두지 않게(뒤로가기로 계산기가 닫히게).
    // 3D 장면·선택은 그대로 둔다.
    e.root.hidden = false;
    this.openFlag = true;
    document.body.classList.add('occ-open');
    this.refresh();
    const mr = document.getElementById('modalRoot');
    if (mr && !mr.hidden && app && app.closeModal) app.closeModal();
    const dr = document.getElementById('drawer');
    if (dr && dr.classList.contains('open') && app && app.setDrawerOpen) app.setDrawerOpen(false);
    if (app && app.syncOverlayEntry) app.syncOverlayEntry();
    try { if (e.tab45 && this.tab === '45') e.tab45.focus({ preventScroll: true }); else if (e.tabAngle) e.tabAngle.focus({ preventScroll: true }); } catch (err) { /* ignore */ }
  }

  // fromPop: 휴대폰·브라우저 뒤로가기(popstate)에서 불릴 때는 히스토리 항목을 다시 건드리지 않는다.
  close(fromPop) {
    const e = this.el;
    if (!e.root || e.root.hidden) return;
    e.root.hidden = true;
    this.openFlag = false;
    document.body.classList.remove('occ-open');
    if (!fromPop && this.app && this.app.releaseOverlayEntry) this.app.releaseOverlayEntry();
  }

  currentModel() {
    const e = this.el;
    const bore = e.bore ? (e.bore.value || DEFAULT_BORE) : DEFAULT_BORE;
    if (this.tab === '45') {
      return calc45({ bore, vertical: e.v45.value, horizontal: e.h45.value, gap: e.gap45.value, sr: this.sr });
    }
    return calcAngle({ bore, horizontal: e.hAngle.value, vertical: e.vAngle.value, gap: e.gapAngle.value, sr: this.sr });
  }

  refresh() {
    const e = this.el;
    if (!e.root) return;
    const is45 = this.tab === '45';
    if (e.pane45) e.pane45.hidden = !is45;
    if (e.paneAngle) e.paneAngle.hidden = is45;
    [e.tab45, e.tabAngle].forEach((b) => {
      if (!b) return;
      const on = (b.getAttribute('data-occ-tab') === '45') === is45;
      b.classList.toggle('active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    [e.lr, e.sr].forEach((b) => {
      if (!b) return;
      const on = (b.getAttribute('data-occ-sr') === '1') === this.sr;
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    const r = this.currentModel();
    this.model = r;
    if (e.diagram) e.diagram.innerHTML = buildDiagram(r);
    if (e.result) e.result.innerHTML = this.resultHtml(r);
    const canCopy = !!(r && r.valid);
    if (e.copy) {
      e.copy.disabled = !canCopy;
      if (!canCopy) e.copy.textContent = '📋 결과 복사';
    }
    if (!canCopy && e.copyMsg) {
      e.copyMsg.textContent = '';
      e.copyMsg.classList.remove('ok', 'err');
    }
  }

  resultHtml(r) {
    if (!r) return '';
    if (r.error && !r.tooShort) {
      const cls = r.empty ? 'occ-guide' : 'occ-guide err';
      const icon = r.empty ? '🧮' : '⚠️';
      return `<div class="${cls}"><span class="occ-guide-ico">${icon}</span><span>${esc(r.error)}</span></div>`;
    }
    const specTxt = `${r.bore} · ${r.sr ? '숏 1.0D (SR)' : '롱 1.5D (LR)'} · R ${fmt1(r.R)}mm`;
    const big = `
      <div class="occ-big${r.valid ? '' : ' bad'}">
        <div class="occ-big-lbl">최종 절단길이 <span class="occ-big-int">현장 반올림 <b>${fmtInt(r.cut)}</b>mm</span></div>
        <div class="occ-big-row"><span class="occ-big-num">${fmt1(r.cut)}</span><span class="occ-big-unit">mm</span></div>
      </div>`;
    const warn = r.warn ? `<div class="occ-warn" role="alert">⚠️ ${esc(r.warn)}</div>` : '';

    if (r.mode === '45') {
      let extra = '';
      if (r.auto === 'fromV') {
        extra += `<div class="occ-auto">가로(수평거리) 비움 → 45°이므로 세로와 같은 <b>${fmtNum(r.v)}</b>mm로 계산</div>`;
      } else if (r.auto === 'fromH') {
        extra += `<div class="occ-auto">세로(높이차) 비움 → 45°이므로 가로와 같은 <b>${fmtNum(r.h)}</b>mm로 계산</div>`;
      }
      if (r.extra > 0) {
        const longer = r.extraAxis === 'h' ? '가로' : '세로';
        const shorter = r.extraAxis === 'h' ? '세로' : '가로';
        extra += `<div class="occ-extra">↔ 남는 직관 <b>${fmt1(r.extra)}</b>mm — ${longer}가 ${shorter}보다 ${fmt1(r.extra)}mm 길어, 45° 대각선은 짧은 쪽 <b>${fmtNum(r.leg)}</b>mm 기준입니다</div>`;
      }
      const pills = `
        <div class="occ-pills">
          <span class="occ-pill">45°</span>
          <span class="occ-pill">중심~중심 <b>${fmt1(r.center)}</b>mm</span>
          <span class="occ-pill">엘보 <b>${fmt1(r.elbow)}</b>×2</span>
        </div>`;
      const rows = `
        <div class="occ-rows">
          <div class="occ-row"><span>중심~중심 (45° 대각선)</span><b>${fmt1(r.center)} mm</b></div>
          <div class="occ-row"><span>45° 엘보 1개 ${r.sr ? '(R×tan22.5°)' : '(표)'}</span><b>${fmt1(r.elbow)} mm</b></div>
          <div class="occ-row"><span>엘보 2개 합</span><b>${fmt1(r.elbow * 2)} mm</b></div>
          <div class="occ-row"><span>루트 갭 2곳</span><b>${fmt1(r.gap * 2)} mm</b>${r.gap > 0 ? `<i>(${fmtNum(r.gap)}×2)</i>` : ''}</div>
          <div class="occ-row spec"><span>기준</span><b>${esc(specTxt)}</b></div>
        </div>`;
      return big + extra + pills + warn + rows;
    }

    const pills = `
      <div class="occ-pills">
        <span class="occ-pill">각도 <b>${fmt1(r.angleDeg)}°</b><i>약 ${r.angleInt}°</i></span>
        <span class="occ-pill">빗변 <b>${fmt1(r.hyp)}</b>mm</span>
        <span class="occ-pill">엘보 <b>${fmt1(r.elbow)}</b>×2</span>
      </div>`;
    const rows = `
      <div class="occ-rows">
        <div class="occ-row"><span>빗변 (중심~중심)</span><b>${fmt1(r.hyp)} mm</b></div>
        <div class="occ-row"><span>엘보 각도 atan2(세로, 가로)</span><b>${fmt1(r.angleDeg)}° <i>(약 ${r.angleInt}°)</i></b></div>
        <div class="occ-row"><span>엘보 1개 R×tan(각도/2)</span><b>${fmt1(r.elbow)} mm <i>(약 ${r.angleInt}° 기준 ${fmt1(r.elbowInt)} mm)</i></b></div>
        <div class="occ-row"><span>엘보 2개 합</span><b>${fmt1(r.elbow * 2)} mm</b></div>
        <div class="occ-row"><span>루트 갭 2곳</span><b>${fmt1(r.gap * 2)} mm</b>${r.gap > 0 ? `<i>(${fmtNum(r.gap)}×2)</i>` : ''}</div>
        <div class="occ-row spec"><span>기준</span><b>${esc(specTxt)}</b></div>
      </div>`;
    return big + pills + warn + rows;
  }

  fallbackCopy(text) {
    try {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.left = '-9999px';
      ta.style.top = '0';
      document.body.appendChild(ta);
      ta.select();
      ta.setSelectionRange(0, ta.value.length);
      const ok = document.execCommand('copy');
      ta.remove();
      return !!ok;
    } catch (err) {
      return false;
    }
  }

  copyResult() {
    const r = this.model;
    if (!r || !r.valid) return false;
    const text = copyText(r);
    const done = (ok) => {
      const msg = this.el.copyMsg;
      const btn = this.el.copy;
      if (ok) {
        this.lastCopy = text;
        if (msg) { msg.textContent = '✓ 클립보드에 복사됨'; msg.classList.add('ok'); msg.classList.remove('err'); }
        if (btn) btn.textContent = '✓ 복사됨';
        if (this.copyTimer) clearTimeout(this.copyTimer);
        this.copyTimer = setTimeout(() => {
          if (btn) btn.textContent = '📋 결과 복사';
          if (msg) { msg.textContent = ''; msg.classList.remove('ok'); }
        }, 2000);
      } else if (msg) {
        msg.textContent = '복사 실패 — 결과를 길게 눌러 복사해 주세요';
        msg.classList.add('err');
        msg.classList.remove('ok');
      }
      return ok;
    };
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        return navigator.clipboard.writeText(text).then(() => done(true)).catch(() => done(this.fallbackCopy(text)));
      }
    } catch (err) { /* fallback */ }
    return done(this.fallbackCopy(text));
  }
}
