// 이지배관 — 2D 도면 모델(평면 · P&ID) 과 DXF 불러오기·내보내기
// ─────────────────────────────────────────────────────────────────────────────
// 2D 화면(twod.js)과 DXF 파일이 **같은 그림**을 쓰도록 도면을 원시 도형(primitive) 목록으로 만든다.
//  · 단위는 미터(m) — 화면은 ×배율, DXF는 ×1000(mm)로 바꿔 쓴다.
//  · 좌표계: 평면은 (x, z) — 화면 x 오른쪽, z 아래(위에서 내려다본 도면). P&ID는 (u, y) — u는
//    배관이 가장 많이 뻗은 수평축, y는 높이. 그래서 P&ID의 세로 = 실제 높이(EL)다.
//  · 외부 라이브러리 없이 자체 구현한다(오프라인 동작). DXF는 ASCII R2010(AC1024) · UTF-8.
import {
  BORES, boreOd, EQUIP_TYPES, equipNozzles, equipConnectFaces, teeBranch,
} from './store.js?v=103';

// ── 레이어 ──────────────────────────────────────────────────────────────────
export const LAYERS = {
  PIPE: 'PIPE',           // 배관 외경 이중선
  PIPE_C: 'PIPE-CENTER',  // 배관 중심선
  FITTING: 'FITTING',     // 밸브·피팅·계기
  EQUIP: 'EQUIP',         // 장비
  DIM: 'DIM',             // 치수선
  TEXT: 'TEXT',           // 글자(관경·높이·이름)
  REF: 'DXF-REF',         // 불러온 DXF 참조 도면
};
export const LAYER_COLOR = {
  PIPE: '#c9d5e2', 'PIPE-CENTER': '#5b6b7d', FITTING: '#ffcf7a', EQUIP: '#8fb6e6',
  DIM: '#7f8fa0', TEXT: '#dbe6f2', 'DXF-REF': '#7c8b9c',
};
const DXF_LAYER_ACI = {
  PIPE: 7, 'PIPE-CENTER': 8, FITTING: 2, EQUIP: 5, DIM: 3, TEXT: 7, 'DXF-REF': 9,
};
const PAPER_LAYER_COLOR = {
  PIPE: '#16202a', 'PIPE-CENTER': '#5a6a79', FITTING: '#7a5200', EQUIP: '#1f4f8f',
  DIM: '#41505e', TEXT: '#101820', 'DXF-REF': '#9aa7b4',
};

// 종류별 묶음 — 2D 심볼·P&ID 배치를 정할 때 쓴다.
const VALVE_FAM = new Set(['valve', 'bfly', 'ball', 'check', 'yvalve', 'safety_valve']);
const INLINE_FAM = new Set(['bellows', 'flange', 'nipple', 'union', 'cap', 'reducer', 'tee', 'elbow', 'elbow45']);
const INSTR_FAM = new Set(['gauge', 'thermometer', 'flow']);
const BODY_FAM = new Set(['header', 'hx', 'tank', 'stank', 'rtank', 'pump', 'vpump', 'mpump', 'panel', 'support']);
export const isFittingType = (t) => VALVE_FAM.has(t) || INLINE_FAM.has(t) || INSTR_FAM.has(t);
const typeLabel = (t) => (EQUIP_TYPES[t] && EQUIP_TYPES[t].label) || t;

// ── 숫자·글자 ───────────────────────────────────────────────────────────────
const r3 = (v) => Math.round(v * 1000) / 1000;
export function fmtInt(mm) {
  return String(Math.round(mm)).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
}
/** 미터 → `+2,700` (mm, 부호 포함) */
export function fmtSigned(m) {
  const mm = Math.round(Number(m) * 1000);
  return (mm < 0 ? '-' : '+') + fmtInt(Math.abs(mm));
}
// ── 배관 이름 다듬기 (v102) ──────────────────────────────────────────────────
// 자동으로 붙는 이름(`PL-003 새 배관`)은 도면 라벨에서 뺀다 — 관경·높이만 남겨
// 도면이 글자로 덮이지 않게. 사용자가 직접 바꾼 고유 이름만 짧게 앞에 붙인다.
const DEFAULT_PIPE_NAME = /^(?:새\s*)?배관\s*\d*$/;                 // `배관` · `새 배관` · `새배관 2`
const AUTO_PIPE_TAG = /^(?:PL|P|L|LN|LINE)[-_ ]?\d{1,4}$/i;         // `PL-003` · `L 12` 처럼 자동 태그만 남은 것

/** 배관 고유 이름(자동 이름이면 빈 문자열) */
export function pipeDisplayName(pipe) {
  const nm = String((pipe && pipe.name) || '').trim();
  if (!nm) return '';
  if (DEFAULT_PIPE_NAME.test(nm)) return '';
  const cut = nm.replace(/\s*(?:새\s*)?배관\s*\d*$/, '').trim();   // `PL-003 새 배관` → `PL-003`
  if (!cut || DEFAULT_PIPE_NAME.test(cut) || AUTO_PIPE_TAG.test(cut)) return '';
  return cut.length > 14 ? `${cut.slice(0, 14)}…` : cut;
}

/** 배관 이름 — 현장 도면처럼 `DW 100A` (이름이 없으면 관경만) */
export function pipeTag(pipe) {
  const nm = pipeDisplayName(pipe);
  const bore = (pipe && pipe.bore) || '';
  return nm ? `${nm} ${bore}`.trim() : bore;
}

// ── 글자 겹침 방지 (v102) ────────────────────────────────────────────────────
/** 글자 폭 어림 — 한글 1.0em · 영숫자 0.58em · 공백 0.35em */
export function approxTextW(s, h) {
  let w = 0;
  for (const ch of Array.from(String(s == null ? '' : s))) {
    const c = ch.codePointAt(0);
    w += c < 128 ? (ch === ' ' ? 0.35 : 0.58) : 1.0;
  }
  return w * h;
}

/** 글자(회전·정렬 포함) 자리 — 모델 좌표의 AABB. 가로/세로 글자를 모두 같은 규칙으로 잰다. */
export function textBox(p, s, h, opt) {
  const o = opt || {};
  const W = approxTextW(s, h);
  const x0 = o.al === 'c' ? -W / 2 : (o.al === 'r' ? -W : 0);
  const local = [[x0, -h * 0.82], [x0 + W, -h * 0.82], [x0 + W, h * 0.24], [x0, h * 0.24]];
  const th = ((o.rot || 0) * Math.PI) / 180;
  const cs = Math.cos(th), sn = Math.sin(th);
  let bx0 = Infinity, by0 = Infinity, bx1 = -Infinity, by1 = -Infinity;
  local.forEach(([x, y]) => {
    const X = p[0] + x * cs - y * sn, Y = p[1] + x * sn + y * cs;
    if (X < bx0) bx0 = X; if (Y < by0) by0 = Y;
    if (X > bx1) bx1 = X; if (Y > by1) by1 = Y;
  });
  return { x0: bx0, y0: by0, x1: bx1, y1: by1, w: bx1 - bx0, h: by1 - by0 };
}

/** 이미 놓은 글자·심볼 자리를 기억해 겹치지 않는 자리를 찾는다. */
class Occ {
  constructor() { this.boxes = []; }

  hit(b, pad) {
    const p = pad == null ? 0.012 : pad;
    for (const q of this.boxes) {
      if (b.x0 < q.x1 + p && b.x1 > q.x0 - p && b.y0 < q.y1 + p && b.y1 > q.y0 - p) return true;
    }
    return false;
  }

  add(b) { this.boxes.push(b); return b; }

  rect(cx, cy, w, h) {
    return this.add({ x0: cx - w / 2, y0: cy - h / 2, x1: cx + w / 2, y1: cy + h / 2, w, h });
  }
}

/**
 * 글자를 겹치지 않는 자리에 놓는다 — 위·아래·옆으로 조금씩 비켜 보고, 자리가 없으면 생략한다.
 * (선택한 것은 늘 그린다. 치수 숫자는 자리를 더 넓게 찾는다.)
 * @returns boolean — 그렸는지
 */
function putText(sh, occ, layer, p, s, h, opt) {
  const o = Object.assign({}, opt || {});
  const box = textBox(p, s, h, o);
  if (o.sel || o.always) { sh.t(layer, p, s, h, o); occ.add(box); return true; }
  const step = h * 1.6;
  const wide = o.spread ? 5 : 3;
  const cands = [[0, 0]];
  for (let i = 1; i <= wide; i += 1) { cands.push([0, -step * i]); cands.push([0, step * i]); }
  cands.push([box.w * 0.55, 0], [-box.w * 0.55, 0]);
  for (let i = 1; i <= 2; i += 1) {
    cands.push([box.w * 0.55, -step * i], [-box.w * 0.55, -step * i]);
    cands.push([box.w * 0.55, step * i], [-box.w * 0.55, step * i]);
  }
  const list = (o.cands && o.cands.length) ? o.cands : cands;
  for (const [dx, dy] of list) {
    const q = [p[0] + dx, p[1] + dy];
    const b = textBox(q, s, h, o);
    if (!occ.hit(b)) {
      sh.t(layer, q, s, h, o);
      occ.add(b);
      return true;
    }
  }
  return false;
}
const odOf = (bore) => boreOd(BORES[bore] ? bore : '100A');

/** 도형 목록의 경계 — 참조 도면을 합친 뒤 화면 맞춤에 쓴다. */
export function boundsOf(prims) {
  const b = { min: [Infinity, Infinity], max: [-Infinity, -Infinity] };
  (prims || []).forEach((p) => {
    const pts = p.k === 'l' ? [p.a, p.b]
      : (p.k === 'p' || p.k === 'f') ? p.pts
        : (p.k === 'c' || p.k === 'a') ? [[p.c[0] - p.r, p.c[1] - p.r], [p.c[0] + p.r, p.c[1] + p.r]]
          : [p.p];
    (pts || []).forEach((q) => {
      if (!q || !Number.isFinite(q[0]) || !Number.isFinite(q[1])) return;
      b.min[0] = Math.min(b.min[0], q[0]); b.min[1] = Math.min(b.min[1], q[1]);
      b.max[0] = Math.max(b.max[0], q[0]); b.max[1] = Math.max(b.max[1], q[1]);
    });
  });
  if (!Number.isFinite(b.min[0])) return { min: [-1, -1], max: [1, 1] };
  return b;
}

// ── 원시 도형 모으기 ────────────────────────────────────────────────────────
class Sheet {
  constructor() {
    this.prims = [];
    this.items = [];
    this.min = [Infinity, Infinity];
    this.max = [-Infinity, -Infinity];
  }

  _grow(pts) {
    for (const q of pts) {
      if (!Number.isFinite(q[0]) || !Number.isFinite(q[1])) continue;
      if (q[0] < this.min[0]) this.min[0] = q[0];
      if (q[1] < this.min[1]) this.min[1] = q[1];
      if (q[0] > this.max[0]) this.max[0] = q[0];
      if (q[1] > this.max[1]) this.max[1] = q[1];
    }
  }

  l(layer, a, b, opt) {
    const p = { k: 'l', layer, a: [a[0], a[1]], b: [b[0], b[1]], ...(opt || {}) };
    this.prims.push(p); this._grow([p.a, p.b]); return p;
  }

  p(layer, pts, opt) {
    const q = pts.map((v) => [v[0], v[1]]);
    const p = { k: 'p', layer, pts: q, ...(opt || {}) };
    this.prims.push(p); this._grow(q); return p;
  }

  c(layer, c, r, opt) {
    const p = { k: 'c', layer, c: [c[0], c[1]], r, ...(opt || {}) };
    this.prims.push(p); this._grow([[c[0] - r, c[1] - r], [c[0] + r, c[1] + r]]); return p;
  }

  a(layer, c, r, a0, a1, opt) {
    const p = { k: 'a', layer, c: [c[0], c[1]], r, a0, a1, ...(opt || {}) };
    this.prims.push(p); this._grow([[c[0] - r, c[1] - r], [c[0] + r, c[1] + r]]); return p;
  }

  f(layer, pts, opt) {
    const q = pts.map((v) => [v[0], v[1]]);
    const p = { k: 'f', layer, pts: q, ...(opt || {}) };
    this.prims.push(p); this._grow(q); return p;
  }

  t(layer, p, s, h, opt) {
    const o = { k: 't', layer, p: [p[0], p[1]], s: String(s), h, al: 'l', rot: 0, ...(opt || {}) };
    this.prims.push(o);
    // 글자 폭·높이를 경계에 넣는다(대략) — 화면 맞춤이 글자를 잘라 먹지 않게
    const w = String(s).length * h * 0.62;
    const x0 = o.al === 'c' ? p[0] - w / 2 : (o.al === 'r' ? p[0] - w : p[0]);
    this._grow([[x0, p[1]], [x0 + w, p[1] + h]]);
    return o;
  }

  item(it) { this.items.push(it); return it; }

  bounds() {
    if (!Number.isFinite(this.min[0])) return { min: [-1, -1], max: [1, 1] };
    return { min: this.min.slice(), max: this.max.slice() };
  }
}

// 회전 사각형 — 평면의 장비 발자국(중심·가로·세로·회전)
function rectPts(cx, cy, w, h, rotDeg) {
  const t = (rotDeg || 0) * Math.PI / 180;
  const c = Math.cos(t), s = Math.sin(t);
  const hw = w / 2, hd = h / 2;
  // 로컬 X = (cos, -sin) · 로컬 Z = (sin, cos) — store.js rotYM 과 같은 규칙
  const ax = [c, -s], az = [s, c];
  const at = (a, b) => [cx + ax[0] * a + az[0] * b, cy + ax[1] * a + az[1] * b];
  return [at(-hw, -hd), at(hw, -hd), at(hw, hd), at(-hw, hd)];
}

// 안쪽/바깥쪽으로 평행 이동한 폴리라인 (이음매는 이등분선으로 이어 매끈하게)
export function offsetPolyline(pts, off) {
  const n = pts.length;
  if (n < 2) return pts.map((p) => p.slice());
  const out = [];
  for (let i = 0; i < n; i += 1) {
    const nrm = [];
    if (i > 0) {
      const dx = pts[i][0] - pts[i - 1][0], dy = pts[i][1] - pts[i - 1][1];
      const l = Math.hypot(dx, dy);
      if (l > 1e-9) nrm.push([-dy / l, dx / l]);
    }
    if (i < n - 1) {
      const dx = pts[i + 1][0] - pts[i][0], dy = pts[i + 1][1] - pts[i][1];
      const l = Math.hypot(dx, dy);
      if (l > 1e-9) nrm.push([-dy / l, dx / l]);
    }
    if (!nrm.length) { out.push(pts[i].slice()); continue; }
    let ax = 0, ay = 0;
    nrm.forEach((v) => { ax += v[0]; ay += v[1]; });
    const al = Math.hypot(ax, ay);
    if (al < 1e-6) { out.push(pts[i].slice()); continue; }
    ax /= al; ay /= al;
    // 모서리에서 너무 길게 튀지 않게 4배까지만 늘린다.
    const k = off / Math.max(0.25, Math.abs(ax * nrm[0][0] + ay * nrm[0][1]));
    out.push([pts[i][0] + ax * k, pts[i][1] + ay * k]);
  }
  return out;
}

// ── 2D 뷰(평면 · 정면 · 측면) ────────────────────────────────────────────────
//  같은 store 데이터를 세 방향에서 직교 투영한다. 화면 좌표는 (u, v) 이고 v 는 아래로 커진다.
//   · 평면(TOP)  : u = X, v = Z    — 위에서 내려다본 시공 평면도
//   · 정면(FRONT): u = X, v = -Y   — 높이(EL)가 위로 가는 정면도
//   · 측면(SIDE) : u = Z, v = -Y   — 깊이 방향에서 본 측면도
export const PLAN_VIEWS = {
  top: { key: 'top', label: '평면', uAx: 'X', vAx: 'Z' },
  front: { key: 'front', label: '정면', uAx: 'X', vAx: 'EL' },
  side: { key: 'side', label: '측면', uAx: 'Z', vAx: 'EL' },
};
export const normView = (v) => (PLAN_VIEWS[v] ? v : 'top');

/** 점(또는 벡터)을 2D 뷰 좌표로 투영한다. */
export function projectPoint(q, view) {
  if (view === 'front') return [q.x, -q.y];
  if (view === 'side') return [q.z, -q.y];
  return [q.x, q.z];
}

// ── CAD 글자 크기(m) — 화면에서는 6.5~11px 로 한 번 더 제한한다(twod.paintPrim) ──
const T_DIM = 0.075;    // 치수 숫자
const T_TAG = 0.095;    // 관경·서비스 이름
const T_ELEV = 0.072;   // EL / BOP
const T_SMALL = 0.068;  // 라이저·깊이 표시

// 점–선분 거리 / 선분–선분 거리 (치수선 놓을 자리 고르기)
function dPointSeg(p, a, b) {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const L2 = dx * dx + dy * dy;
  let t = L2 > 1e-9 ? ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2 : 0;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(p[0] - (a[0] + dx * t), p[1] - (a[1] + dy * t));
}
function dSegSeg(a, b, c, d) {
  return Math.min(dPointSeg(a, c, d), dPointSeg(b, c, d), dPointSeg(c, a, b), dPointSeg(d, a, b));
}

/** 치수선을 놓을 쪽(법선)과 거리 — 다른 배관과 가장 덜 부딪히는 자리 */
function dimPlace(a, b, others) {
  const L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
  const base = [-(b[1] - a[1]) / L, (b[0] - a[0]) / L];
  let best = null;
  for (const off of [0.15, 0.27, 0.39]) {
    for (const s of [1, -1]) {
      const n = [base[0] * s, base[1] * s];
      const a2 = [a[0] + n[0] * off, a[1] + n[1] * off];
      const b2 = [b[0] + n[0] * off, b[1] + n[1] * off];
      let hits = 0;
      for (const o of others) if (dSegSeg(a2, b2, o[0], o[1]) < 0.05) hits += 1;
      // 위쪽(작은 v)·왼쪽을 살짝 선호 — 도면 관례
      const score = hits * 100 + off * 10 - (n[1] < -0.2 ? 0.5 : 0) - (n[0] < -0.2 ? 0.2 : 0);
      if (!best || score < best.score) best = { n, off, score };
      if (hits === 0 && off === 0.15) return { n, off };
    }
  }
  return { n: best.n, off: best.off };
}

/** 채운 화살촉 — tip 에서 dir(안쪽) 방향으로 size 만큼 */
function dimArrow(sh, tip, dir, size, sel) {
  const L = Math.hypot(dir[0], dir[1]) || 1;
  const ux = dir[0] / L, uy = dir[1] / L;
  const bx = tip[0] + ux * size, by = tip[1] + uy * size;
  const hw = size * 0.3;
  sh.f(LAYERS.DIM, [tip, [bx - uy * hw, by + ux * hw], [bx + uy * hw, by - ux * hw]], { sel });
}

/**
 * CAD 치수선 — 파이프 양 끝에서 **바깥으로 보조선(extension line)** 을 빼고,
 * 그 바깥 치수선(|← 1,000 →|) 위에 작은 숫자를 적는다. 파이프 위에는 아무것도 얹지 않는다.
 */
function dimLine(sh, occ, a, b, opt) {
  const o = opt || {};
  const L = Math.hypot(b[0] - a[0], b[1] - a[1]);
  if (L < 0.05) return;
  const ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L;
  const place = o.n ? { n: o.n, off: o.off || 0.15 } : dimPlace(a, b, o.others || []);
  const n = place.n, off = place.off;
  const gap = 0.022;
  const a1 = [a[0] + n[0] * gap, a[1] + n[1] * gap];
  const b1 = [b[0] + n[0] * gap, b[1] + n[1] * gap];
  const a2 = [a[0] + n[0] * off, a[1] + n[1] * off];
  const b2 = [b[0] + n[0] * off, b[1] + n[1] * off];
  const ext = 0.032;
  sh.l(LAYERS.DIM, a1, [a2[0] + n[0] * ext, a2[1] + n[1] * ext], { thin: true, sel: o.sel });
  sh.l(LAYERS.DIM, b1, [b2[0] + n[0] * ext, b2[1] + n[1] * ext], { thin: true, sel: o.sel });
  sh.l(LAYERS.DIM, a2, b2, { sel: o.sel });
  const as = Math.min(0.045, L * 0.16);
  dimArrow(sh, a2, [ux, uy], as, o.sel);
  dimArrow(sh, b2, [-ux, -uy], as, o.sel);
  const txt = String(o.text == null ? fmtInt(L * 1000) : o.text);
  const h = o.h || T_DIM;
  if (!txt) return;
  const tw = approxTextW(txt, h);
  const rot = Math.abs(uy) > 0.5 ? -90 : 0;
  const rad = (rot * Math.PI) / 180;
  // 글자 몸통은 기준점에서 글자 위쪽(sin r, −cos r))으로 뻗는다 — 바깥(n) 쪽에 놓는다
  const gu = [Math.sin(rad), -Math.cos(rad)];
  const outside = gu[0] * n[0] + gu[1] * n[1] >= 0 ? 0.18 : 0.86;
  const mid = [(a2[0] + b2[0]) / 2, (a2[1] + b2[1]) / 2];
  let p;
  if (tw + 0.04 < L) {
    p = [mid[0] + n[0] * h * outside, mid[1] + n[1] * h * outside];
  } else {
    // 짧은 치수 — 화살표 바깥으로 숫자를 뺀다(선을 가리지 않게)
    p = [b2[0] + ux * (tw / 2 + 0.06) + n[0] * h * outside,
      b2[1] + uy * (tw / 2 + 0.06) + n[1] * h * outside];
  }
  putText(sh, occ, LAYERS.DIM, p, txt, h, { al: 'c', rot, sel: o.sel });
  // 치수선 자리도 글자 금지 구역으로 — 다른 라벨이 치수선을 가로지르지 않게
  occ.add({
    x0: Math.min(a2[0], b2[0]) - 0.012, y0: Math.min(a2[1], b2[1]) - 0.012,
    x1: Math.max(a2[0], b2[0]) + 0.012, y1: Math.max(a2[1], b2[1]) + 0.012, w: 0, h: 0,
  });
}

/**
 * 지시선 달린 작은 메모(EL·BOP·관경) — 배관 끝에서 네 방향으로 짧게 빼서
 * 다른 선·글자와 부딪히지 않는 자리에 놓는다(ISO 도면의 leader note).
 * @param from 연결점 [u,v]  @param lines 위에서 아래로 적을 줄들
 */
function noteAt(sh, occ, from, lines, h, opt) {
  const o = opt || {};
  const txts = (lines || []).filter((s) => String(s || '').trim());
  if (!txts.length) return false;
  const gap = h * 1.55;
  const dist0 = o.dist == null ? 0.12 : o.dist;
  const dirs = o.dirs || [[1, 0], [-1, 0], [0, 1], [0, -1]];
  for (const d of dirs) {
    const L = Math.hypot(d[0], d[1]) || 1;
    const ux = d[0] / L, uy = d[1] / L;
    for (const extra of [0, 0.14, 0.30, 0.50, 0.75]) {
      const dist = dist0 + extra;
      const ax = from[0] + ux * dist;
      const ay = from[1] + uy * dist;
      const al = ux < -0.3 ? 'r' : (ux > 0.3 ? 'l' : 'c');
      // 위로 올리는 메모는 **위에서부터** 쌓아야 심볼을 덮지 않는다
      const up = uy < -0.2;
      const at = (i) => (up ? ay - (txts.length - 1 - i) * gap : ay + i * gap);
      const boxes = txts.map((s, i) => textBox([ax, at(i)], s, h, { al }));
      if (boxes.some((b) => occ.hit(b))) continue;
      // 지시선이 다른 글자·치수선을 가로지르지 않는지도 본다
      let crossed = false;
      const endY = up ? at(0) + h * 0.25 : at(txts.length - 1) - h * 0.25;
      for (let k = 1; k <= 4; k += 1) {
        const t = k / 5;
        const px = from[0] + (ax - from[0]) * t;
        const py = from[1] + (endY - from[1]) * t;
        if (occ.hit({ x0: px - 0.012, y0: py - 0.012, x1: px + 0.012, y1: py + 0.012, w: 0.024, h: 0.024 })) {
          crossed = true; break;
        }
      }
      if (crossed) continue;
      const elbow = [ax - (al === 'l' ? 0.02 : al === 'r' ? -0.02 : 0), endY];
      sh.l(LAYERS.TEXT, from, elbow, { thin: true, dim: true, sel: o.sel });
      txts.forEach((s, i) => {
        sh.t(LAYERS.TEXT, [ax, at(i)], s, h, { al, sel: o.sel, dim: i > 0 || !!o.dim });
        occ.add(textBox([ax, at(i)], s, h, { al }));
      });
      return true;
    }
  }
  return false;
}

/** 이 뷰에서 화면 밖(깊이)으로만 가는 구간의 거리 표기 — `Z+1,000` · `X-500` · `↑1,000` */
function outOfPlane(a, b, view) {
  if (!a || !b) return '';
  const dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z;
  if (view === 'front') return Math.abs(dz) > 0.02 ? `Z${fmtSigned(dz)}` : '';
  if (view === 'side') return Math.abs(dx) > 0.02 ? `X${fmtSigned(dx)}` : '';
  return Math.abs(dy) > 0.02 ? `${dy > 0 ? '↑' : '↓'}${fmtInt(Math.abs(dy) * 1000)}` : '';
}

/** 끊김 표시(깊이 방향 구간) — 짧은 지그재그 */
function breakMark(sh, c, sel) {
  sh.p(LAYERS.PIPE, [[c[0] - 0.045, c[1] + 0.045], [c[0] + 0.012, c[1] + 0.014],
    [c[0] - 0.012, c[1] - 0.014], [c[0] + 0.045, c[1] - 0.045]], { thin: true, sel });
}

/**
 * 2D 평면 · 정면 · 측면 도면.
 * @param state  store.js 상태
 * @param opt    { dimAll:boolean, selId:string, view:'top'|'front'|'side' }
 * @returns { prims, items, bounds, mode:'plan', view }
 */
export function buildPlan(state, opt) {
  const o = opt || {};
  const view = normView(o.view);
  const P = (q) => projectPoint(q, view);
  const sh = new Sheet();
  const occ = new Occ();
  // 같은 높이(EL)는 도면에 한 번만 적는다 — 배관이 많아도 높이 라벨이 줄줄이 쌓이지 않게
  const elevSeen = new Set();
  const eqs = (state.equipment || []);
  const pipes = (state.pipes || []);

  // 배관을 먼저 투영해 둔다 — 치수선을 어느 쪽에 놓을지 견줄 때 쓴다.
  const lines = pipes.map((pipe) => {
    const pts3 = (pipe.points || []).filter((q) => q && Number.isFinite(q.x));
    const pts = pts3.map(P);
    const segs = [];
    for (let i = 1; i < pts.length; i += 1) segs.push([pts[i - 1], pts[i]]);
    return { pipe, pts3, pts, segs };
  });
  const allSegs = [];
  lines.forEach((ln) => ln.segs.forEach((s) => {
    if (Math.hypot(s[1][0] - s[0][0], s[1][1] - s[0][1]) > 0.05) allSegs.push(s);
  }));
  // 배관 자리도 글자 금지 구역으로 잡는다 — EL·BOP·관경·장비 이름이 배관 선을 가로지르지 않게.
  lines.forEach((ln) => {
    const pad = odOf(ln.pipe.bore) / 2 + 0.012;
    ln.segs.forEach(([a, b]) => {
      if (Math.hypot(b[0] - a[0], b[1] - a[1]) < 0.04) return;
      const x0 = Math.min(a[0], b[0]) - pad, x1 = Math.max(a[0], b[0]) + pad;
      const y0 = Math.min(a[1], b[1]) - pad, y1 = Math.max(a[1], b[1]) + pad;
      occ.add({ x0, y0, x1, y1, w: x1 - x0, h: y1 - y0 });
    });
  });

  // ── 장비 · 부속 ─────────────────────────────────────────────────────────
  // 장비 발자국도 글자 금지 구역으로 먼저 잡는다 — 이름·높이 라벨이 장비 도형을 가로지지 않게
  eqs.forEach((e) => {
    if (!e || isFittingType(e.type)) return;
    const c = P(e);
    const sx = view === 'side' ? Math.max(0.1, e.d || 0.4) : Math.max(0.1, e.w || 0.4);
    const sy = view === 'top' ? Math.max(0.1, e.d || 0.4) : Math.max(0.1, e.h || 0.4);
    occ.add({
      x0: c[0] - sx / 2, y0: c[1] - sy / 2, x1: c[0] + sx / 2, y1: c[1] + sy / 2,
      w: sx, h: sy,
    });
  });

  eqs.forEach((e) => {
    if (!e) return;
    const sel = e.id === o.selId;
    if (isFittingType(e.type)) planFitting(sh, occ, e, sel, view);
    else planBody(sh, occ, e, sel, view);
    sh.item({
      kind: 'equipment', id: e.id,
      p: P(e),
      r: Math.max(0.16, Math.hypot((e.w || 0.3) / 2, (e.d || 0.3) / 2)),
    });
  });

  // ── 배관 ────────────────────────────────────────────────────────────────
  lines.forEach((ln, idx) => {
    const sel = ln.pipe.id === o.selId;
    planPipe(sh, occ, ln, idx, sel, o, elevSeen, allSegs, view);
    sh.item({ kind: 'pipe', id: ln.pipe.id, pts: ln.pts });
  });

  return { prims: sh.prims, items: sh.items, bounds: sh.bounds(), mode: 'plan', view };
}

function planPipe(sh, occ, ln, idx, sel, o, elevSeen, allSegs, view) {
  const { pipe, pts3, pts } = ln;
  if (pts3.length < 2) return;
  const od = odOf(pipe.bore);
  const r = od / 2;
  const segLen = [];
  let planLen = 0;
  for (let i = 1; i < pts.length; i += 1) {
    const L = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    segLen.push(L); planLen += L;
  }
  const layerW = LAYERS.PIPE;
  const tag = pipeTag(pipe);

  // ① 이 뷰에서 길이가 거의 없는 배관 — 평면의 수직 라이저 / 정면·측면의 깊이 방향 배관
  if (planLen < 0.02) {
    const c = pts[0];
    if (view === 'top') {
      sh.c(layerW, c, r, { sel });
      sh.l(layerW, [c[0] - r * 1.5, c[1]], [c[0] + r * 1.5, c[1]], { sel });
      sh.l(layerW, [c[0], c[1] - r * 1.5], [c[0], c[1] + r * 1.5], { sel });
    } else {
      breakMark(sh, c, sel);
    }
    const d = outOfPlane(pts3[0], pts3[pts3.length - 1], view);
    const txt = [d, tag].filter(Boolean).join(' ');
    putText(sh, occ, LAYERS.TEXT, [c[0] + r + 0.08, c[1] - 0.05], txt || tag, T_SMALL, { sel });
    return;
  }

  // ② 중심선(가는 파선) + 외경 이중선
  sh.p(LAYERS.PIPE_C, pts, { dash: [0.22, 0.14], sel });
  sh.p(layerW, offsetPolyline(pts, r), { sel });
  sh.p(layerW, offsetPolyline(pts, -r), { sel });

  // ③ 화면 밖(깊이)으로만 가는 구간 — 라이저 원(평면) 또는 끊김 표시 + 거리
  for (let i = 0; i < segLen.length; i += 1) {
    if (segLen[i] > 0.02) continue;
    const c = pts[i];
    if (view === 'top') {
      const dy = pts3[i + 1].y - pts3[i].y;
      if (Math.abs(dy) < 0.05) continue;
      sh.c(layerW, c, r, { sel });
      putText(sh, occ, LAYERS.TEXT, [c[0] + r + 0.07, c[1] - 0.03],
        `${dy >= 0 ? '↑' : '↓'}${fmtInt(Math.abs(dy) * 1000)}`, T_SMALL, { sel });
    } else {
      const lbl = outOfPlane(pts3[i], pts3[i + 1], view);
      breakMark(sh, c, sel);
      if (lbl) putText(sh, occ, LAYERS.TEXT, [c[0] + 0.07, c[1] - 0.05], lbl, T_SMALL, { sel, dim: true });
    }
  }

  // ④ 치수선(mm) — 파이프에서 바깥으로 보조선을 빼고 그 바깥 치수선에 숫자를 적는다
  const wantDim = o.dimAll || sel;
  if (wantDim) {
    for (let i = 0; i < segLen.length; i += 1) {
      const L = segLen[i];
      if (L < 0.10) continue;
      const a = pts[i], b = pts[i + 1];
      const others = allSegs.filter((s) => !(s[0] === a && s[1] === b));
      dimLine(sh, occ, a, b, { others, sel, text: fmtInt(L * 1000) });
    }
  }

  // ⑤ 관경·서비스 라벨 — 가장 긴 구간 바깥에 **짧은 지시선**으로 뺀다
  let li = 0;
  segLen.forEach((L, i) => { if (L > segLen[li]) li = i; });
  if (tag && segLen[li] > 0.05) {
    const a = pts[li], b = pts[li + 1];
    const L = segLen[li];
    const mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    const others = allSegs.filter((s) => !(s[0] === a && s[1] === b));
    const dn = dimPlace(a, b, others).n;      // 치수선 쪽
    const n = [-dn[0], -dn[1]];               // 라벨은 반대쪽
    noteAt(sh, occ, [mid[0] + n[0] * r, mid[1] + n[1] * r], [tag], T_TAG,
      { dist: 0.10, dirs: [n, dn, [0, -1], [0, 1], [n[0], -0.7]], sel });
  }

  // ⑥ EL / BOP 높이 라벨 — 배관 끝 바깥에 지시선 하나로 두 줄
  const shown = new Set();
  const putElev = (i) => {
    const y = pts3[i].y;
    if (shown.has(i)) return;
    shown.add(i);
    // 다른 배관이 같은 높이를 이미 적었으면 생략(선택한 배관은 늘 적는다)
    const key = Math.round(y * 1000);
    if (!sel && elevSeen.has(key)) return;
    elevSeen.add(key);
    const q = pts[i];
    const side = i === 0 ? -1 : 1;
    const ok = noteAt(sh, occ, [q[0] + side * r, q[1] + r * 0.2],
      [`EL ${fmtSigned(y)}`, `BOP FL${fmtSigned(y - r)}`], T_ELEV,
      { dist: 0.14, dirs: [[side, -1], [side, 0], [side, 1], [0, -1], [0, 1]], sel });
    if (!ok) {
      // 자리가 없으면 예전처럼 비켜 놓기로라도 적는다(높이는 빠지면 안 된다)
      const bx = q[0] + side * (r + 0.06);
      const by = q[1] - r - 0.06;
      const al = side < 0 ? 'r' : 'l';
      putText(sh, occ, LAYERS.TEXT, [bx, by], `EL ${fmtSigned(y)}`, T_ELEV, { al, sel });
      putText(sh, occ, LAYERS.TEXT, [bx, by - 0.12], `BOP FL${fmtSigned(y - r)}`, T_ELEV, { al, sel, dim: true });
    }
  };
  putElev(0);
  for (let i = 1; i < pts3.length; i += 1) {
    if (Math.abs(pts3[i].y - pts3[i - 1].y) > 0.001) putElev(i);
  }
}

// 장비(탱크·펌프·열교환기 등) — 평면은 발자국, 정면·측면은 입면(세로 = 높이)
function planBody(sh, occ, e, sel, view) {
  const t = e.type;
  const v = normView(view);
  const w = Math.max(0.1, e.w || 0.4), d = Math.max(0.1, e.d || 0.4), ht = Math.max(0.1, e.h || 0.4);
  const c = projectPoint(e, v);
  const selL = LAYERS.EQUIP;
  const label = typeLabel(t);
  const nm = String(e.name || '').trim();

  // ── 정면 · 측면은 입면으로 그린다 ──
  if (v !== 'top') {
    const sx = Math.min(Math.max(v === 'side' ? d : w, 0.25), 3.6);
    const sy = Math.min(Math.max(ht, 0.25), 4.2);
    const hw = sx / 2;
    const top = c[1] - sy;
    if (t === 'support') {
      sh.l(selL, [c[0] - 0.15, c[1]], [c[0] + 0.15, c[1]], { sel });
      sh.l(selL, [c[0], c[1]], [c[0], c[1] - 0.20], { thin: true, sel });
    } else {
      sh.p(selL, [[c[0] - hw, c[1]], [c[0] - hw, top], [c[0] + hw, top], [c[0] + hw, c[1]]], { closed: true, sel });
      if (t === 'tank' || t === 'stank' || t === 'rtank') {
        sh.l(selL, [c[0] - hw, c[1] - sy * 0.55], [c[0] + hw, c[1] - sy * 0.55], { thin: true, sel, dim: true });
        if (t !== 'rtank') {
          const dome = [];
          const ry = Math.min(hw * 0.4, sy * 0.18);
          for (let i = 0; i <= 8; i += 1) {
            const th = Math.PI * (i / 8);
            dome.push([c[0] + hw * Math.cos(th), top - ry * Math.sin(th)]);
          }
          sh.p(selL, dome, { sel });
        }
      } else if (t === 'pump' || t === 'vpump' || t === 'mpump') {
        sh.c(selL, [c[0], c[1] - sy * 0.55], Math.max(0.06, Math.min(hw * 0.72, sy * 0.34)), { sel });
      } else if (t === 'hx') {
        const zig = [];
        for (let i = 0; i <= 6; i += 1) {
          zig.push([c[0] - hw + (2 * hw * i) / 6, c[1] - sy / 2 - (i % 2 ? sy * 0.16 : -sy * 0.16)]);
        }
        sh.p(selL, zig, { thin: true, sel });
      } else if (t === 'header') {
        sh.l(selL, [c[0] - hw, top], [c[0] + hw, top], { thick: 2, sel });
      } else if (t === 'panel') {
        sh.l(selL, [c[0] - hw, top + sy * 0.18], [c[0] + hw, top + sy * 0.18], { thin: true, sel });
      }
    }
    // 노즐 스텁 — 이 뷰의 앞뒤(깊이)로 뻗은 노즐은 짧은 표시선만
    try {
      equipNozzles(e).forEach((n) => {
        if (!n || !n.tip) return;
        const tip = projectPoint(n.tip, v);
        const ax = n.axis ? projectPoint(n.axis, v) : [0, 0];
        sh.l(selL, [tip[0] - ax[0] * 0.12, tip[1] - ax[1] * 0.12], tip, { thin: true, sel });
      });
    } catch (err) { /* 노즐 계산 실패는 무시 */ }
    const sizeTxt = `${label} ${fmtInt(sx * 1000)}×${fmtInt(sy * 1000)}`;
    if (!nm || nm === label) {
      putText(sh, occ, LAYERS.TEXT, [c[0], top - 0.05], sizeTxt, 0.095, { al: 'c', sel });
    } else {
      putText(sh, occ, LAYERS.TEXT, [c[0], top - 0.05], nm, 0.10, { al: 'c', sel });
      putText(sh, occ, LAYERS.TEXT, [c[0], top - 0.16], sizeTxt, 0.072, { al: 'c', sel, dim: true });
    }
    return;
  }

  // ── 평면(위에서 본 발자국) ──
  if (t === 'tank' || t === 'stank') {
    const r = Math.min(w, d) / 2;
    sh.c(selL, c, r, { sel });
    sh.c(selL, c, r * 0.62, { thin: true, sel });
    sh.l(selL, [c[0] - r, c[1]], [c[0] + r, c[1]], { thin: true, sel });
    sh.l(selL, [c[0], c[1] - r], [c[0], c[1] + r], { thin: true, sel });
  } else if (t === 'pump' || t === 'vpump' || t === 'mpump') {
    const rect = rectPts(c[0], c[1], w, d, e.rot);
    sh.p(selL, rect, { closed: true, sel });
    const rr = Math.min(w, d) * 0.34;
    sh.c(selL, c, rr, { sel });
    sh.l(selL, [c[0] - rr, c[1]], [c[0] + rr, c[1]], { thin: true, sel });
  } else if (t === 'hx') {
    const rect = rectPts(c[0], c[1], w, d, e.rot);
    sh.p(selL, rect, { closed: true, sel });
    // 관군(管群) 표시 — 길이 방향 가는 선 3줄
    const th = (e.rot || 0) * Math.PI / 180;
    const ax = [Math.cos(th), -Math.sin(th)];
    for (const k of [-0.25, 0, 0.25]) {
      const px = c[0] + Math.sin(th) * d * k, py = c[1] + Math.cos(th) * d * k;
      sh.l(selL, [px - ax[0] * w * 0.4, py - ax[1] * w * 0.4],
        [px + ax[0] * w * 0.4, py + ax[1] * w * 0.4], { thin: true, sel });
    }
  } else if (t === 'header') {
    const rect = rectPts(c[0], c[1], w, Math.max(d, 0.12), e.rot);
    sh.p(selL, rect, { closed: true, sel });
  } else if (t === 'panel') {
    const rect = rectPts(c[0], c[1], w, d, e.rot);
    sh.p(selL, rect, { closed: true, sel });
    sh.l(selL, [rect[0][0], rect[0][1]], [rect[2][0], rect[2][1]], { thin: true, sel });
  } else if (t === 'support') {
    sh.l(selL, [c[0] - 0.15, c[1]], [c[0] + 0.15, c[1]], { sel });
    sh.l(selL, [c[0], c[1] - 0.1], [c[0], c[1] + 0.1], { sel });
  }

  // 노즐 — 배관이 물리는 자리(작은 스텁)
  try {
    equipNozzles(e).forEach((n) => {
      if (!n || !n.tip) return;
      const tip = projectPoint(n.tip, 'top');
      const ax = n.axis ? projectPoint(n.axis, 'top') : [0, 0];
      sh.l(selL, [tip[0] - ax[0] * 0.12, tip[1] - ax[1] * 0.12], tip, { thin: true, sel });
    });
  } catch (err) { /* 노즐 계산 실패는 무시 */ }

  // 이름표 — 기본 이름이면 종류+크기 한 줄만(글자가 두 줄로 겹치지 않게)
  const sizeTxt = `${label} ${fmtInt(w * 1000)}×${fmtInt(d * 1000)}`;
  const y0 = c[1] + Math.max(0.16, d * 0.16);
  if (!nm || nm === label) {
    putText(sh, occ, LAYERS.TEXT, [c[0], y0], sizeTxt, 0.095, { al: 'c', sel });
  } else {
    putText(sh, occ, LAYERS.TEXT, [c[0], y0], nm, 0.10, { al: 'c', sel });
    putText(sh, occ, LAYERS.TEXT, [c[0], y0 + 0.15], sizeTxt, 0.072, { al: 'c', sel, dim: true });
  }
}

/** 부속의 유로 축을 이 뷰의 2D 축으로 투영한다(화면 밖이면 세로). */
function fittingAxis2D(e, view) {
  const v = normView(view);
  const t = (e.rot || 0) * Math.PI / 180;
  let a3 = { x: Math.cos(t), y: 0, z: -Math.sin(t) };
  if (e.dir && Math.hypot(e.dir.x, e.dir.y, e.dir.z) > 0.5) a3 = e.dir;
  const p = projectPoint(a3, v);
  const L = Math.hypot(p[0], p[1]);
  if (L < 0.2) return v === 'top' ? [1, 0] : [0, -1];
  return [p[0] / L, p[1] / L];
}

// 부속·밸브·계기 — 평면 표준 심볼 (정면·측면은 유로 축을 투영해 같은 심볼을 세운다)
function planFitting(sh, occ, e, sel, view) {
  const t = e.type;
  const v = normView(view);
  const A = fittingAxis2D(e, v);
  const ax = A;
  const az = [-A[1], A[0]];
  const c = projectPoint(e, v);
  const at = (a, b) => [c[0] + ax[0] * a + az[0] * b, c[1] + ax[1] * a + az[1] * b];
  const bore = e.bore1 || e.bore || '100A';
  const od = odOf(bore);
  // 도면 심볼은 실치수(면간거리)와 무관하게 작게 — CAD 심볼처럼
  const L = Math.max(0.05, Math.min((e.w || 0.2) / 2, 0.115));
  const W = Math.max(0.025, Math.min((e.d || od) / 2, 0.065));
  const lay = LAYERS.FITTING;

  if (VALVE_FAM.has(t)) {
    if (t === 'safety_valve') {
      // 안전·감압밸브 — 보울 + 스프링(지그재그) + 토출
      const rr = Math.max(0.05, W * 0.9);
      sh.c(lay, c, rr, { sel });
      const zig = [];
      for (let i = 0; i <= 6; i += 1) zig.push(at(0, rr + (i % 2 ? 0.05 : 0) + i * 0.03));
      sh.p(lay, zig, { sel });
      sh.l(lay, at(rr, 0), at(rr + 0.16, 0), { sel });
    } else {
      sh.p(lay, [at(-L, -W), at(-L, W), at(0, 0)], { closed: true, sel });
      sh.p(lay, [at(L, -W), at(L, W), at(0, 0)], { closed: true, sel });
      if (t === 'ball') sh.c(lay, c, W * 0.55, { sel });
      if (t === 'bfly') sh.l(lay, at(-W, -W), at(W, W), { sel });
      if (t === 'check') {
        sh.l(lay, at(L * 0.25, -W), at(L * 0.25, W), { sel });
        sh.p(lay, [at(-L * 0.1, -W * 0.5), at(L * 0.15, 0), at(-L * 0.1, W * 0.5)], { sel });
      }
      if (t === 'yvalve') {
        // Y자 스트레이너 — 45° 가지 + 메시
        sh.l(lay, at(-L, 0), at(L, 0), { sel });
        const b1 = at(0, 0), b2 = at(L * 0.75, -W * 2.2);
        sh.l(lay, b1, b2, { sel });
        for (let i = 1; i <= 3; i += 1) {
          const k = i / 4;
          const q = [b1[0] + (b2[0] - b1[0]) * k, b1[1] + (b2[1] - b1[1]) * k];
          sh.l(lay, [q[0] + ax[0] * W * 0.35, q[1] + ax[1] * W * 0.35],
            [q[0] - ax[0] * W * 0.35, q[1] - ax[1] * W * 0.35], { thin: true, sel });
        }
      }
    }
  } else if (t === 'reducer') {
    const r1 = odOf(e.bore1 || bore) / 2, r2 = odOf(e.bore2 || bore) / 2;
    sh.p(lay, [at(-L, -r1), at(-L, r1), at(L, r2), at(L, -r2)], { closed: true, sel });
  } else if (t === 'tee') {
    const br = teeBranch(e);
    sh.l(lay, at(-L, 0), at(L, 0), { sel, thick: 1 });
    // 분기 방향이 이 뷰의 평면 안이면 선, 화면 밖이면 라이저 원
    const inPlane = v === 'top' ? (br === 'front' || br === 'back') : (br === 'up' || br === 'down');
    if (inPlane) {
      const sgn = v === 'top' ? (br === 'front' ? 1 : -1) : (br === 'up' ? -1 : 1);
      sh.l(lay, at(0, 0), at(0, sgn * Math.max(0.12, W * 2)), { sel, thick: 1 });
    } else {
      sh.c(lay, c, od / 2, { sel });
    }
  } else if (t === 'elbow' || t === 'elbow45') {
    // 두 다리 접합면을 잇는 둥근 모서리 (투영)
    let faces = [];
    try { faces = equipConnectFaces(e); } catch (err) { faces = []; }
    if (faces.length >= 2) {
      const p0 = projectPoint(faces[0].tip, v);
      const p1 = projectPoint(faces[1].tip, v);
      const r0 = Math.hypot(p0[0] - c[0], p0[1] - c[1]);
      const r1b = Math.hypot(p1[0] - c[0], p1[1] - c[1]);
      const a0 = Math.atan2(p0[1] - c[1], p0[0] - c[0]) * 180 / Math.PI;
      const a1 = Math.atan2(p1[1] - c[1], p1[0] - c[0]) * 180 / Math.PI;
      if (Math.max(r0, r1b) > 0.03) sh.a(lay, c, Math.max(0.02, Math.min(r0, r1b) * 0.6), a0, a1, { sel });
      else sh.c(lay, c, od / 2, { sel });
    } else {
      sh.c(lay, c, od / 2, { sel });
    }
  } else if (t === 'cap') {
    sh.a(lay, at(-L + (e.w || 0.1), 0), Math.max(0.02, od / 2), 90, 270, { sel });
  } else if (t === 'flange' || t === 'nipple' || t === 'union') {
    const half = t === 'nipple' ? Math.max(0.03, (e.w || 0.1) / 2) : Math.max(0.008, (e.w || 0.05) / 2);
    for (const s of [-1, 1]) {
      sh.l(lay, at(s * half, -W), at(s * half, W), { sel, thick: t === 'nipple' ? 1.2 : 1 });
    }
    if (t === 'union') sh.l(lay, at(0, -W * 1.1), at(0, W * 1.1), { sel, thick: 1.2 });
  } else if (t === 'bellows') {
    const zig = [];
    const n = 8;
    for (let i = 0; i <= n; i += 1) {
      const a = -L + (2 * L * i) / n;
      zig.push(at(a, (i % 2 ? 1 : -1) * W * 0.8));
    }
    sh.p(lay, zig, { sel });
  } else if (INSTR_FAM.has(t)) {
    const rr = t === 'flow' ? Math.max(0.06, od) : Math.max(0.045, od * 0.55);
    sh.c(lay, c, rr, { sel });
    if (t === 'flow') {
      sh.p(lay, [at(-rr * 0.5, -rr * 0.45), at(rr * 0.5, 0), at(-rr * 0.5, rr * 0.45)], { sel });
    } else {
      sh.l(lay, at(0, -rr * 0.7), at(rr * 0.35, rr * 0.5), { thin: true, sel });
      sh.l(lay, [c[0] - rr * 1.3, c[1]], [c[0] - rr, c[1]], { thin: true, sel });
    }
    const tag = t === 'gauge' ? 'PG' : t === 'thermometer' ? 'TG' : 'FM';
    putText(sh, occ, LAYERS.TEXT, [c[0] + rr + 0.05, c[1] - rr - 0.13], tag, 0.075, { sel });
  } else {
    sh.c(lay, c, Math.max(0.03, W), { sel });
  }

  // 이름은 선택했을 때만 (도면이 글자로 덮이지 않게)
  if (sel) putText(sh, occ, LAYERS.TEXT, [c[0] + 0.08, c[1] + 0.13], e.name || typeLabel(t), 0.08, { sel });
}

// ── P&ID(계통도) — 흐름 순서로 편 계통도 (v103) ──────────────────────────────
//  3D 좌표를 그대로 정투영하면 깊이 방향 배관이 한 줄에 겹쳐 사각형 루프로 꼬인다.
//  그래서 배관 **연결 그래프**를 따라 흐름 순서대로 펴고, 가로 = 진행, 세로 = 높이(EL)로
//  일자·직교 계통도를 만든다(참고: 사용자가 보낸 `PIPING BYPASS LOOP` P&ID 도면).
//   · 끝점이 맞닿은 배관을 한 줄로 걷는다(직진을 먼저 고른다).
//   · 분기·별도 라인은 아래·위 레인으로 내려 겹치지 않게 놓는다.
//   · 밸브·계기는 자기 배관 위의 자리를 계통선으로 그대로 옮겨 앉히고,
//     태그는 심볼 **위 여백**에 두 줄(태그 + 종류/관경)로 작게 적는다.
const PID_T = { tag: 0.075, sub: 0.060, label: 0.078, sym: 0.085 };
const LANE_GAP = 0.85;

const segIsVert = (s) => Math.abs(s[1][0] - s[0][0]) < Math.abs(s[1][1] - s[0][1]);

/** 같은 줄에 겹쳐 읽을 수 없는 두 구간 — 'v' 세로줄이 같은 자리 · 'h' 가로줄이 같은 높이 */
function overlapKind(a, b) {
  if (segIsVert(a) !== segIsVert(b)) return null;
  if (segIsVert(a)) {
    if (Math.abs(a[0][0] - b[0][0]) > 0.16) return null;
    const a0 = Math.min(a[0][1], a[1][1]), a1 = Math.max(a[0][1], a[1][1]);
    const b0 = Math.min(b[0][1], b[1][1]), b1 = Math.max(b[0][1], b[1][1]);
    return Math.min(a1, b1) - Math.max(a0, b0) > 0.14 ? 'v' : null;
  }
  if (Math.abs(a[0][1] - b[0][1]) > 0.16) return null;
  const a0 = Math.min(a[0][0], a[1][0]), a1 = Math.max(a[0][0], a[1][0]);
  const b0 = Math.min(b[0][0], b[1][0]), b1 = Math.max(b[0][0], b[1][0]);
  return Math.min(a1, b1) - Math.max(a0, b0) > 0.14 ? 'h' : null;
}

const key3 = (q) => `${Math.round(q.x * 1000)},${Math.round(q.y * 1000)},${Math.round(q.z * 1000)}`;
const sub3 = (a, b) => ({ x: b.x - a.x, y: b.y - a.y, z: b.z - a.z });
const len3 = (v) => Math.hypot(v.x, v.y, v.z);
const pts3Of = (p) => (p.points || []).filter((q) => q && Number.isFinite(q.x));

/**
 * 배관 연결 그래프 → 흐름 순서 체인.
 * @returns [{ pts:[{x,y,z}...], segPipe:[배관 index...] }]
 */
export function developPid(state) {
  const pipes = (state && state.pipes) || [];
  const idxsAll = pipes.map((p, i) => i).filter((i) => pts3Of(pipes[i]).length >= 2);
  if (!idxsAll.length) return [];
  const pts3 = pipes.map(pts3Of);
  const nodes = new Map();
  idxsAll.forEach((i) => {
    const q = pts3[i];
    [0, q.length - 1].forEach((end) => {
      const k = key3(q[end]);
      if (!nodes.has(k)) nodes.set(k, { p: q[end], use: [] });
      nodes.get(k).use.push({ i, end: end === 0 ? 0 : 1 });
    });
  });
  const parent = pipes.map((_, i) => i);
  const find = (i) => (parent[i] === i ? i : (parent[i] = find(parent[i])));
  const uni = (a, b) => { const ra = find(a), rb = find(b); if (ra !== rb) parent[rb] = ra; };
  nodes.forEach((n) => { for (let k = 1; k < n.use.length; k += 1) uni(n.use[0].i, n.use[k].i); });
  const groups = new Map();
  idxsAll.forEach((i) => {
    const r = find(i);
    if (!groups.has(r)) groups.set(r, []);
    groups.get(r).push(i);
  });

  const chainsOf = (idxs) => {
    const set = new Set(idxs);
    const used = new Set();
    const out = [];
    const endKey = (i, end) => key3(pts3[i][end ? pts3[i].length - 1 : 0]);
    const deg = (k) => {
      const n = nodes.get(k);
      return n ? n.use.filter((u) => set.has(u.i)).length : 0;
    };
    const seeds = [];
    idxs.forEach((i) => [0, 1].forEach((end) => { if (deg(endKey(i, end)) === 1) seeds.push({ i, end }); }));

    const walk = (seed) => {
      const pts = [];
      const segPipe = [];
      let cur = seed;
      let dir = null;
      for (;;) {
        const i = cur.i;
        const q = pts3[i];
        const seq = cur.end === 1 ? q.slice().reverse() : q.slice();
        if (pts.length) seq.shift();          // 이음점은 한 번만 넣는다
        seq.forEach((p) => { if (pts.length) segPipe.push(i); pts.push(p); });
        used.add(i);
        if (pts.length >= 2) dir = sub3(pts[pts.length - 2], pts[pts.length - 1]);
        const k = key3(pts[pts.length - 1]);
        const cand = ((nodes.get(k) || {}).use || []).filter((u) => set.has(u.i) && !used.has(u.i));
        if (!cand.length) break;
        // 직진(진행 방향과 가장 나란한) 배관을 먼저 잇는다
        let pick = cand[0];
        let best = -2;
        cand.forEach((u) => {
          const jq = pts3[u.i];
          const a = u.end ? jq[jq.length - 2] : jq[1];
          const b = u.end ? jq[jq.length - 1] : jq[0];
          const v = sub3(b, a);
          const d = len3(dir) * len3(v);
          const dot = d > 1e-9 ? (dir.x * v.x + dir.y * v.y + dir.z * v.z) / d : 0;
          if (dot > best) { best = dot; pick = u; }
        });
        cur = pick;
      }
      return { pts, segPipe };
    };

    seeds.forEach((s) => { if (!used.has(s.i)) out.push(walk(s)); });
    idxs.forEach((i) => { if (!used.has(i)) out.push(walk({ i, end: 0 })); });
    return out;
  };

  const chains = [];
  groups.forEach((idxs) => chainsOf(idxs).forEach((c) => chains.push(c)));
  // 긴 체인을 위에 — 도면이 읽기 좋게
  chains.sort((a, b) => b.pts.length - a.pts.length);
  return chains;
}

/** 체인을 계통도 좌표로 편다 — 가로 = 진행(누적), 세로 = 높이(아래로 커지는 v) */
function pidLay(chain) {
  const pts = [[0, -chain.pts[0].y]];
  const segs = [];
  for (let i = 1; i < chain.pts.length; i += 1) {
    const a = chain.pts[i - 1], b = chain.pts[i];
    const H = Math.hypot(b.x - a.x, b.z - a.z);
    const dy = b.y - a.y;
    const prev = pts[pts.length - 1];
    let next;
    if (H > 1e-6 && H >= Math.abs(dy) * 0.9) next = [prev[0] + Math.max(H, 0.42), prev[1]];        // 진행(가로)
    else if (Math.abs(dy) > 1e-6) next = [prev[0], prev[1] - Math.sign(dy) * Math.max(Math.abs(dy), 0.30)];  // 높이(세로)
    else next = [prev[0] + 0.08, prev[1]];                                          // 길이 0 — 조금만
    pts.push(next);
    segs.push({ a3: a, b3: b, a2: prev, b2: next, pipe: chain.segPipe[i - 1] });
  }
  return { pts, segs };
}

/** 이미 놓은 라인과 겹치지 않는 레인 오프셋 */
function pickLaneOffset(segs, placed) {
  const cands = [];
  for (let i = 1; i <= 4; i += 1) cands.push([0, LANE_GAP * i], [0, -LANE_GAP * i]);
  for (let i = 1; i <= 2; i += 1) cands.push([LANE_GAP * i * 1.4, 0], [-LANE_GAP * i * 1.4, 0]);
  for (const d of cands) {
    let bad = false;
    for (const p of placed) {
      for (const s of p) {
        for (const t of segs) {
          if (overlapKind(s, [t.a2, t.b2])) { bad = true; break; }
        }
        if (bad) break;
      }
      if (bad) break;
    }
    if (!bad) return d;
  }
  return [0, 0];
}

/** 3D 점 → 이 배관 구간 위의 2D 계통선 자리 */
function projectOnDev(segs, p3) {
  let best = null;
  segs.forEach((s) => {
    const ab = sub3(s.a3, s.b3);
    const L2 = ab.x * ab.x + ab.y * ab.y + ab.z * ab.z;
    let t = L2 > 1e-9
      ? ((p3.x - s.a3.x) * ab.x + (p3.y - s.a3.y) * ab.y + (p3.z - s.a3.z) * ab.z) / L2 : 0;
    t = Math.max(0, Math.min(1, t));
    const q = { x: s.a3.x + ab.x * t, y: s.a3.y + ab.y * t, z: s.a3.z + ab.z * t };
    const d = Math.hypot(p3.x - q.x, p3.y - q.y, p3.z - q.z);
    if (!best || d < best.d) best = { s, t, d };
  });
  if (!best || best.d > 0.6) return null;
  const s = best.s;
  return [s.a2[0] + (s.b2[0] - s.a2[0]) * best.t, s.a2[1] + (s.b2[1] - s.a2[1]) * best.t];
}

/**
 * 배관 진행축(주 축) — 계통도 머리말 표시에만 쓴다(배치에는 쓰지 않는다).
 */
export function pidAxis(state) {
  let sx = 0, sz = 0;
  ((state && state.pipes) || []).forEach((p) => {
    const q = (p.points || []);
    for (let i = 1; i < q.length; i += 1) {
      sx += Math.abs(q[i].x - q[i - 1].x);
      sz += Math.abs(q[i].z - q[i - 1].z);
    }
  });
  return sz > sx ? 'z' : 'x';
}

/**
 * P&ID 계통도 — 흐름 순서 일자/직교 전개.
 * @returns { prims, items, bounds, mode:'pid', chains }
 */
export function buildPid(state, opt) {
  const o = opt || {};
  const sh = new Sheet();
  const occ = new Occ();
  const chains = developPid(state);
  const placed = [];
  const lineRecs = [];
  let lineNo = 0;
  let sysIdx = 0;
  const allSegs = [];

  // 분기 체인은 이미 놓일 라인(티)에서 시작하도록 방향을 맞춘다 — 흐름이 티에서 나가게
  const distPoly3 = (p, poly) => {
    let best = 9e9;
    for (let i = 1; i < poly.length; i += 1) {
      const a = poly[i - 1], b = poly[i];
      const ab = sub3(a, b);
      const L2 = ab.x * ab.x + ab.y * ab.y + ab.z * ab.z;
      let t = L2 > 1e-9 ? ((p.x - a.x) * ab.x + (p.y - a.y) * ab.y + (p.z - a.z) * ab.z) / L2 : 0;
      t = Math.max(0, Math.min(1, t));
      const q = { x: a.x + ab.x * t, y: a.y + ab.y * t, z: a.z + ab.z * t };
      best = Math.min(best, Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z));
    }
    return best;
  };
  const laid3 = [];
  chains.forEach((c, ci) => {
    if (ci > 0 && c.pts.length >= 2 && laid3.length) {
      const first = c.pts[0], last = c.pts[c.pts.length - 1];
      const onLast = laid3.some((pl) => distPoly3(last, pl) < 0.03);
      const onFirst = laid3.some((pl) => distPoly3(first, pl) < 0.03);
      if (onLast && !onFirst) {
        c.pts.reverse();
        c.segPipe.reverse();
      }
    }
    laid3.push(c.pts);
  });

  // 글자 크기는 계통도 폭에 맞춰 — 폰 화면에서도 읽히고 선을 가리지 않게
  const laid = chains.map((c) => pidLay(c));
  let uMax = 1;
  laid.forEach((l) => l.pts.forEach(([u]) => { uMax = Math.max(uMax, u); }));
  const K = Math.max(0.10, Math.min(0.22, uMax / 36));
  PID_T.tag = K;
  PID_T.sub = K * 0.82;
  PID_T.label = K * 1.02;

  laid.forEach((lay0, ci) => {
    const chain = chains[ci];
    const lay = lay0;
    if (lay.segs.length === 0) return;
    let du = [0, 0];
    let anchorPt = null;
    if (ci > 0) {
      // 분기·별도 라인 — 3D 시작점이 다른 라인 위(티)에 있으면 그 자리에서 바로 갈라진다
      anchorPt = projectOnDev(laid.slice(0, ci).flatMap((l) => l.segs), chain.pts[0]);
      if (anchorPt) du = [anchorPt[0] - lay.pts[0][0], anchorPt[1] - lay.pts[0][1]];
      else {
        // 따로 노는 계통(다른 라인과 안 이어짐) — 아래로 한 줄씩 내려 겹치지 않게
        du = pickLaneOffset(lay.segs, placed);
        du = [du[0], du[1] + sysIdx * 1.9];
        sysIdx += 1;
      }
    }
    lay.segs.forEach((s) => {
      s.a2 = [s.a2[0] + du[0], s.a2[1] + du[1]];
      s.b2 = [s.b2[0] + du[0], s.b2[1] + du[1]];
    });
    lay.pts = lay.pts.map(([u, v]) => [u + du[0], v + du[1]]);
    placed.push(lay.pts.map((q, i) => (i ? [lay.pts[i - 1], q] : null)).filter(Boolean));
    lineRecs.push({ pts: lay.pts, segs: lay.segs, chain, tag: `L-${101 + lineNo}` });
    lineNo += 1;

    // 계통선 — 굵게(도면처럼), 옮긴 라인은 원래 자리와 가는 지시선으로 잇는다
    const anchorPt2 = anchorPt;
    if (anchorPt2) {
      // 티에 그대로 붙는다 — 이미 맞닿아 있어 연결선이 필요 없다
    } else if (Math.abs(du[0]) + Math.abs(du[1]) > 0.02) {
      sh.l(LAYERS.PIPE, [lay.pts[0][0] - du[0], lay.pts[0][1] - du[1]], lay.pts[0], { thin: true, dim: true });
    }
    sh.p(LAYERS.PIPE, lay.pts, { thick: 3, sel: false });
  });

  const allSegs2 = [];
  lineRecs.forEach((r) => r.segs.forEach((s) => allSegs2.push(s)));
  allSegs.length = 0;
  allSegs2.forEach((s) => allSegs.push(s));
  const b0 = sh.bounds();

  // ── 라인 태그 · 관경 라벨 · 흐름 화살표 ────────────────────────────────
  lineRecs.forEach((r, ri) => {
    const { pts, segs, tag } = r;
    // 라인 번호 — 시작점 위 여백에 작은 헥사곤 + 지시선
    const p0 = pts[0];
    const hc = [p0[0] - 0.42, p0[1] + 0.34];
    const hex = [];
    for (let i = 0; i < 6; i += 1) {
      const a = Math.PI / 6 + (i * Math.PI) / 3;
      hex.push([hc[0] + Math.cos(a) * 0.19, hc[1] + Math.sin(a) * 0.13]);
    }
    sh.p(LAYERS.TEXT, hex, { closed: true, thin: true });
    putText(sh, occ, LAYERS.TEXT, [hc[0], hc[1] + 0.03], tag, PID_T.tag, { al: 'c' });
    sh.l(LAYERS.TEXT, [hc[0], hc[1] - 0.16], [p0[0] + 0.05, p0[1]], { thin: true, dim: true });

    // 관경/서비스 라벨 — 가장 긴 가로 구간의 **위 여백**에
    const byPipe = new Map();
    segs.forEach((s) => {
      const i = s.pipe;
      const L = Math.abs(s.b2[0] - s.a2[0]);
      const cur = byPipe.get(i);
      if (!cur || L > cur.L) byPipe.set(i, { s, L });
    });
    const seen = new Set();
    byPipe.forEach(({ s, L }, i) => {
      const label = pipeTag((state.pipes || [])[i] || {});
      if (!label || seen.has(label) || L < 0.12) return;
      seen.add(label);
      const k = Math.abs(s.b2[0] - s.a2[0]) > 0.9 ? 0.66 : 0.5;
      const mid = [s.a2[0] + (s.b2[0] - s.a2[0]) * k, s.a2[1] + (s.b2[1] - s.a2[1]) * k];
      putText(sh, occ, LAYERS.TEXT, [mid[0], mid[1] - 0.08], label, PID_T.label, { al: 'c' });
    });

    // 흐름 화살표 — 가로 구간 가운데에 작게
    segs.forEach((s) => {
      const dx = s.b2[0] - s.a2[0], dy = s.b2[1] - s.a2[1];
      const L = Math.hypot(dx, dy);
      if (L < 0.45 || Math.abs(dx) < Math.abs(dy)) return;
      const ux = dx / L, uy = dy / L;
      const mx = (s.a2[0] + s.b2[0]) / 2, my = (s.a2[1] + s.b2[1]) / 2;
      const a = 0.055;
      sh.f(LAYERS.PIPE, [
        [mx + ux * a, my + uy * a],
        [mx - ux * a - uy * a * 0.75, my - uy * a + ux * a * 0.75],
        [mx - ux * a + uy * a * 0.75, my - uy * a - ux * a * 0.75],
      ], {});
    });
  });

  // 입구 / 출구 — 첫 라인의 양 끝 (참고 도면처럼)
  if (lineRecs.length) {
    const r0 = lineRecs[0];
    const a = r0.pts[0], b = r0.pts[r0.pts.length - 1];
    putText(sh, occ, LAYERS.TEXT, [a[0] - 0.20, a[1] - 0.09], '입구', PID_T.label, { al: 'r', always: true });
    sh.l(LAYERS.PIPE, [a[0] - 0.16, a[1]], [a[0] - 0.02, a[1]], { thin: true });
    const ar = 0.05;
    sh.f(LAYERS.PIPE, [[a[0] - 0.01, a[1]], [a[0] - 0.08, a[1] - ar * 0.7], [a[0] - 0.08, a[1] + ar * 0.7]], {});
    putText(sh, occ, LAYERS.TEXT, [b[0] + 0.20, b[1] - 0.09], '출구', PID_T.label, { al: 'l', always: true });
    sh.l(LAYERS.PIPE, [b[0] + 0.02, b[1]], [b[0] + 0.16, b[1]], { thin: true });
    sh.f(LAYERS.PIPE, [[b[0] + 0.17, b[1]], [b[0] + 0.10, b[1] - ar * 0.7], [b[0] + 0.10, b[1] + ar * 0.7]], {});
  }

  // ── 장비 · 부속 ────────────────────────────────────────────────────────
  // 계통선 끝(체인 양 끝) — 장비가 물리는 자리
  const ends = [];
  lineRecs.forEach((r) => {
    const s0 = r.segs[0], s1 = r.segs[r.segs.length - 1];
    if (s0) ends.push({ p2: r.pts[0], p3: s0.a3, dir: [s0.a2[0] - s0.b2[0], s0.a2[1] - s0.b2[1]] });
    if (s1) ends.push({ p2: r.pts[r.pts.length - 1], p3: s1.b3, dir: [s1.b2[0] - s1.a2[0], s1.b2[1] - s1.a2[1]] });
  });
  let freeRow = 0;
  (state.equipment || []).forEach((e) => {
    if (!e) return;
    const sel = e.id === o.selId;
    const fit = isFittingType(e.type);
    let c = null;
    let attach = null;
    if (fit) {
      // 밸브·계기·인라인 부속 — 자기 배관 위 자리를 계통선으로 옮긴다
      c = projectOnDev(allSegs, { x: e.x, y: e.y, z: e.z });
    } else {
      // 장비 — 노즐이 계통선 끝에 물려 있으면 그 자리, 아니면 아래 여백
      let best = null;
      try {
        (equipNozzles(e) || []).forEach((n) => {
          if (!n || !n.tip) return;
          ends.forEach((en) => {
            const d = Math.hypot(n.tip.x - en.p3.x, n.tip.y - en.p3.y, n.tip.z - en.p3.z);
            if (!best || d < best.d) best = { d, en };
          });
        });
      } catch (err) { best = null; }
      if (best && best.d < 0.45) {
        const en = best.en;
        const L = Math.hypot(en.dir[0], en.dir[1]) || 1;
        const ux = en.dir[0] / L;
        const side = ux >= 0 ? 1 : -1;
        attach = en.p2;
        c = [en.p2[0] + side * 0.95, en.p2[1]];
      } else {
        c = [b0.min[0] + freeRow * 1.7, b0.max[1] + 0.95];
        freeRow += 1;
      }
    }
    if (fit) {
      if (!c) {
        c = [b0.min[0] + freeRow * 1.7, b0.max[1] + 0.95];
        freeRow += 1;
      }
      pidFitting(sh, occ, e, c, sel, null);
    } else {
      pidBody(sh, occ, e, c, sel, attach);
    }
    sh.item({ kind: 'equipment', id: e.id, p: c, r: 0.3 });
  });

  const b = sh.bounds();
  putText(sh, occ, LAYERS.TEXT, [b.min[0], b.min[1] - 0.42],
    `계통도 · 흐름 순서 전개 (${pidAxis(state) === 'x' ? 'X' : 'Z'} 진행 · 세로 = 높이 EL)`,
    PID_T.sub, { dim: true, always: true });
  return { prims: sh.prims, items: sh.items, bounds: sh.bounds(), mode: 'pid', chains: lineRecs.length };
}

/** 심볼 위 여백에 태그 두 줄 + 작은 지시선 (참고 P&ID 도면 스타일) */
function pidTag2(sh, occ, c, top, tag, sub, sel) {
  const t1 = String(tag || '').trim();
  const t2 = String(sub || '').trim();
  if (!t1 && !t2) return;
  const lines = t1 ? [t1, t2].filter(Boolean) : [t2];
  const ok = noteAt(sh, occ, [c[0], top], lines, PID_T.tag,
    { dist: 0.20, dirs: [[0, -1], [0.9, -0.8], [-0.9, -0.8], [0, 1]], sel });
  if (!ok && t1) putText(sh, occ, LAYERS.TEXT, [c[0], top - 0.18], t1, PID_T.tag, { al: 'c', sel });
}

function pidBody(sh, occ, e, p, sel, attach) {
  const t = e.type;
  const lay = LAYERS.EQUIP;
  const w = Math.max(0.5, e.w || 1);
  const h = Math.max(0.5, e.h || 1);
  const c = p;                    // c[1] = 바닥 높이(화면 좌표). 위로 갈수록 작아진다.
  const name = String(e.name || typeLabel(t));
  // 계통선 끝에서 비켜 놓았으면 가는 지시선으로 잇는다
  if (attach && Math.hypot(attach[0] - c[0], attach[1] - c[1]) > 0.05) {
    sh.l(lay, attach, [c[0], c[1]], { thin: true, dim: true });
  }
  if (t === 'tank' || t === 'stank' || t === 'rtank') {
    const hw = Math.min(Math.max(w, 0.6), 2.2) / 2;
    const hh = Math.min(Math.max(h, 0.6), 2.4);
    const top = c[1] - hh;
    sh.p(lay, [[c[0] - hw, c[1]], [c[0] - hw, top], [c[0] + hw, top], [c[0] + hw, c[1]]], { sel, thick: 2 });
    const ry = Math.min(hw * 0.4, hh * 0.2);
    if (t !== 'rtank') {
      const dome = [];
      for (let i = 0; i <= 10; i += 1) {
        const th = Math.PI * (i / 10);
        dome.push([c[0] + hw * Math.cos(th), top - ry * Math.sin(th)]);
      }
      sh.p(lay, dome, { sel });
    }
    sh.l(lay, [c[0] - hw, c[1] - hh * 0.55], [c[0] + hw, c[1] - hh * 0.55], { thin: true, dim: true });
    pidTag2(sh, occ, c, top - ry, name, `${fmtInt(w * 1000)}×${fmtInt(h * 1000)}`, sel);
    return;
  }
  if (t === 'pump' || t === 'vpump' || t === 'mpump') {
    const r = 0.26;
    sh.c(lay, [c[0], c[1] - r], r, { sel, thick: 2 });
    sh.l(lay, [c[0] - r * 1.5, c[1]], [c[0] + r * 1.5, c[1]], { sel });
    pidTag2(sh, occ, c, c[1] - r * 2 - 0.02, name, String(e.short || 'P'), sel);
    return;
  }
  if (t === 'hx') {
    const hw = Math.min(Math.max(w, 0.8), 2.4) / 2;
    const hh = Math.min(Math.max(h, 0.4), 1.1);
    const top = c[1] - hh;
    sh.p(lay, [[c[0] - hw, c[1]], [c[0] - hw, top], [c[0] + hw, top], [c[0] + hw, c[1]]], { sel, thick: 2 });
    const zig = [];
    for (let i = 0; i <= 8; i += 1) {
      zig.push([c[0] - hw + (2 * hw * i) / 8, c[1] - hh / 2 - (i % 2 ? hh * 0.26 : -hh * 0.26)]);
    }
    sh.p(lay, zig, { thin: true, sel });
    pidTag2(sh, occ, c, top, name, `${fmtInt(w * 1000)}×${fmtInt(h * 1000)}`, sel);
    return;
  }
  if (t === 'header') {
    const hw = Math.min(Math.max(w, 0.6), 2.6) / 2;
    sh.l(lay, [c[0] - hw, c[1] - 0.16], [c[0] + hw, c[1] - 0.16], { sel, thick: 4 });
    for (let x = -hw + 0.2; x < hw; x += 0.4) {
      sh.l(lay, [c[0] + x, c[1] - 0.16], [c[0] + x, c[1] - 0.28], { thin: true, sel });
    }
    pidTag2(sh, occ, c, c[1] - 0.34, name, '', sel);
    return;
  }
  if (t === 'panel') {
    const hw = Math.min(Math.max(w, 0.5), 1.2) / 2;
    sh.p(lay, [[c[0] - hw, c[1]], [c[0] - hw, c[1] - 0.9], [c[0] + hw, c[1] - 0.9], [c[0] + hw, c[1]]], { sel, thick: 2 });
    pidTag2(sh, occ, c, c[1] - 0.9, name, '', sel);
    return;
  }
  if (t === 'support') {
    sh.l(lay, [c[0] - 0.16, c[1]], [c[0] + 0.16, c[1]], { sel });
    sh.l(lay, [c[0], c[1]], [c[0], c[1] - 0.16], { thin: true, sel });
    return;
  }
  sh.c(lay, [c[0], c[1] - 0.24], 0.18, { sel });
  pidTag2(sh, occ, c, c[1] - 0.44, name, '', sel);
}

function pidFitting(sh, occ, e, p, sel, attach) {
  const t = e.type;
  const lay = LAYERS.FITTING;
  const c = p;
  const L = Math.max(0.10, Math.min((e.w || 0.3) / 2, 0.24));
  const W = Math.max(0.055, Math.min((e.d || 0.2) / 2, 0.13));
  if (attach && Math.hypot(attach[0] - c[0], attach[1] - c[1]) > 0.05) {
    sh.l(lay, attach, [c[0], c[1]], { thin: true, dim: true });
  }
  const bore = e.bore1 || e.bore || '';
  if (INSTR_FAM.has(t)) {
    const rr = 0.12;
    const bc = [c[0], c[1] - 0.38];
    sh.c(lay, bc, rr, { sel, thick: 1.6 });
    const tag = t === 'gauge' ? 'PI' : (t === 'thermometer' ? 'TI' : 'FI');
    sh.t(LAYERS.TEXT, [bc[0], bc[1] + 0.03], tag, PID_T.sub, { al: 'c', sel });
    sh.l(lay, [c[0], c[1] - 0.26], [c[0], c[1]], { thin: true, sel });
    putText(sh, occ, LAYERS.TEXT, [bc[0] + rr + 0.04, bc[1] - 0.02],
      `${e.name || tag} ${bore}`.trim(), PID_T.sub, { sel });
    return;
  }
  if (VALVE_FAM.has(t)) {
    // 나비(bowtie) 표준 심볼 — 두 삼각형이 가운데에서 만난다
    sh.p(lay, [[c[0] - L, c[1] - W], [c[0] - L, c[1] + W], [c[0], c[1]]], { closed: true, sel, thick: 1.6 });
    sh.p(lay, [[c[0] + L, c[1] - W], [c[0] + L, c[1] + W], [c[0], c[1]]], { closed: true, sel, thick: 1.6 });
    if (t === 'ball') sh.c(lay, c, W * 0.42, { sel });
    if (t === 'bfly') sh.l(lay, [c[0] - W, c[1] - W], [c[0] + W, c[1] + W], { sel });
    if (t === 'check') sh.l(lay, [c[0] + L * 0.32, c[1] - W], [c[0] + L * 0.32, c[1] + W], { sel });
    if (t === 'valve' || t === 'safety_valve') {
      // 게이트·제어밸브 — 스템 + 액추에이터(반원)
      sh.l(lay, [c[0], c[1] - W], [c[0], c[1] - 0.24], { thin: true, sel });
      sh.a(lay, [c[0], c[1] - 0.24], 0.09, 180, 360, { sel });
    }
    const sub = `${typeLabel(t)}${bore ? ` ${bore}` : ''}`;
    const lift = (t === 'valve' || t === 'safety_valve') ? 0.30 : 0.02;   // 액추에이터(반원) 위로
    pidTag2(sh, occ, c, c[1] - W - lift, String(e.name || '').trim(), sub.slice(0, 16), sel);
    return;
  }
  if (t === 'tee') {
    sh.l(lay, [c[0] - L, c[1]], [c[0] + L, c[1]], { sel, thick: 1.6 });
    sh.l(lay, [c[0], c[1]], [c[0], c[1] - Math.max(0.16, W * 2)], { sel, thick: 1.6 });
    return;
  }
  if (t === 'reducer') {
    // 사다리꼴 — 큰 쪽이 왼쪽(진행 방향)
    sh.p(lay, [[c[0] - L, c[1] - W], [c[0] - L, c[1] + W], [c[0] + L, c[1] + W * 0.55], [c[0] + L, c[1] - W * 0.55]],
      { closed: true, sel, thick: 1.4 });
    putText(sh, occ, LAYERS.TEXT, [c[0], c[1] - W - 0.07],
      `${e.bore1 || bore}×${e.bore2 || bore}`, PID_T.sub, { al: 'c', sel });
    return;
  }
  if (t === 'flange' || t === 'nipple' || t === 'union') {
    const half = t === 'nipple' ? 0.045 : 0.012;
    for (const sg of [-1, 1]) sh.l(lay, [c[0] + sg * half, c[1] - W], [c[0] + sg * half, c[1] + W], { sel });
    return;
  }
  if (t === 'bellows') {
    const zig = [];
    for (let i = 0; i <= 8; i += 1) zig.push([c[0] - L + (2 * L * i) / 8, c[1] + (i % 2 ? W : -W)]);
    sh.p(lay, zig, { sel });
    return;
  }
  if (t === 'cap') {
    sh.a(lay, [c[0] - 0.015, c[1]], Math.max(0.03, W), 90, 270, { sel });
    return;
  }
  sh.c(lay, c, Math.max(0.04, W * 0.6), { sel });
}

// ── DXF 내보내기 (ASCII · R2010 / AC1024) ───────────────────────────────────
const dxfNum = (v) => (Math.abs(v) < 1e-9 ? '0.0' : String(Math.round(v * 10000) / 10000));

// DXF 글자 안의 `\U+XXXX` 이스케이프(한글 등 비ASCII)를 실제 글자로 되돌린다.
function unescapeDxfText(s) {
  return String(s || '').replace(/\\U\+([0-9A-Fa-f]{4})/g, (m, h) => String.fromCharCode(parseInt(h, 16)))
    .replace(/\\P/g, ' ').replace(/%%d/g, '°').replace(/%%c/g, 'Ø');
}

function sanitizeDxfText(s) {
  // DXF TEXT 는 한 줄 — 줄바꿈·제어문자를 공백으로. 한글은 UTF-8 그대로(AC1021+ 규격).
  return String(s == null ? '' : s).replace(/[\r\n\t]+/g, ' ').replace(/[\u0000-\u001f]/g, '').slice(0, 250);
}

/**
 * 원시 도형 → DXF 문자열. 좌표는 mm 로 바꿔 쓴다.
 * @param prims buildPlan()/buildPid() 의 prims
 * @param meta  { title }
 */
export function toDXF(prims, meta) {
  const out = [];
  const g = (code, val) => { out.push(String(code)); out.push(String(val)); };
  const mm = (v) => v * 1000;

  const box = { min: [Infinity, Infinity], max: [-Infinity, -Infinity] };
  prims.forEach((p) => {
    const pts = p.k === 'p' || p.k === 'f' ? p.pts
      : p.k === 'l' ? [p.a, p.b]
        : p.k === 'c' || p.k === 'a' ? [[p.c[0] - p.r, p.c[1] - p.r], [p.c[0] + p.r, p.c[1] + p.r]]
          : p.k === 't' ? [p.p] : [];
    pts.forEach((q) => {
      if (!Number.isFinite(q[0]) || !Number.isFinite(q[1])) return;
      box.min[0] = Math.min(box.min[0], q[0]); box.min[1] = Math.min(box.min[1], q[1]);
      box.max[0] = Math.max(box.max[0], q[0]); box.max[1] = Math.max(box.max[1], q[1]);
    });
  });
  const has = Number.isFinite(box.min[0]);
  if (has) {
    const pad = 0.5;
    box.min[0] -= pad; box.min[1] -= pad; box.max[0] += pad; box.max[1] += pad;
  }

  // ── HEADER ──
  g(0, 'SECTION'); g(2, 'HEADER');
  g(9, '$ACADVER'); g(1, 'AC1024');                    // AutoCAD 2010
  g(9, '$DWGCODEPAGE'); g(3, 'UTF-8');
  g(9, '$INSUNITS'); g(70, 4);                         // 4 = millimeters
  g(9, '$MEASUREMENT'); g(70, 1);
  g(9, '$LTSCALE'); g(40, '1.0');
  if (has) {
    g(9, '$EXTMIN'); g(10, dxfNum(mm(box.min[0]))); g(20, dxfNum(mm(-box.max[1]))); g(30, '0.0');
    g(9, '$EXTMAX'); g(10, dxfNum(mm(box.max[0]))); g(20, dxfNum(mm(-box.min[1]))); g(30, '0.0');
  }
  g(0, 'ENDSEC');

  // ── TABLES (레이어 정의 — 없으면 CAD가 거부하는 경우가 있다) ──
  g(0, 'SECTION'); g(2, 'TABLES');
  g(0, 'TABLE'); g(2, 'LTYPE'); g(70, 1);
  g(0, 'LTYPE'); g(2, 'CONTINUOUS'); g(70, 0); g(3, 'Solid line'); g(72, 65); g(73, 0); g(40, '0.0');
  g(0, 'ENDTAB');
  const used = [];
  prims.forEach((p) => { if (p.layer && !used.includes(p.layer)) used.push(p.layer); });
  Object.keys(DXF_LAYER_ACI).forEach((n) => { if (!used.includes(n)) used.push(n); });
  g(0, 'TABLE'); g(2, 'LAYER'); g(70, used.length);
  used.forEach((name) => {
    g(0, 'LAYER'); g(2, name); g(70, 0);
    g(62, DXF_LAYER_ACI[name] || 7); g(6, 'CONTINUOUS');
  });
  g(0, 'ENDTAB');
  g(0, 'TABLE'); g(2, 'STYLE'); g(70, 1);
  g(0, 'STYLE'); g(2, 'STANDARD'); g(70, 0); g(40, '0.0'); g(41, '1.0'); g(50, '0.0');
  g(71, 0); g(42, '2.5'); g(3, 'txt'); g(4, '');
  g(0, 'ENDTAB');
  g(0, 'ENDSEC');

  // ── ENTITIES ──
  g(0, 'SECTION'); g(2, 'ENTITIES');
  prims.forEach((p) => {
    const layer = p.layer || LAYERS.TEXT;
    if (p.k === 'l') {
      const a = p.a, b = p.b;
      if (!a || !b) return;
      g(0, 'LINE'); g(8, layer); g(62, DXF_LAYER_ACI[layer] || 7);
      g(10, dxfNum(mm(a[0]))); g(20, dxfNum(mm(-a[1]))); g(30, '0.0');
      g(11, dxfNum(mm(b[0]))); g(21, dxfNum(mm(-b[1]))); g(31, '0.0');
    } else if (p.k === 'p') {
      if (!p.pts || p.pts.length < 2) return;
      g(0, 'LWPOLYLINE'); g(8, layer); g(62, DXF_LAYER_ACI[layer] || 7);
      g(90, p.pts.length); g(70, p.closed ? 1 : 0); g(43, '0.0');
      p.pts.forEach((q) => {
        g(10, dxfNum(mm(q[0]))); g(20, dxfNum(mm(-q[1])));
      });
    } else if (p.k === 'f') {
      if (!p.pts || p.pts.length < 3) return;
      // 채움 삼각형은 폐합 폴리라인으로 (가장 호환성이 좋다)
      g(0, 'LWPOLYLINE'); g(8, layer); g(62, DXF_LAYER_ACI[layer] || 7);
      g(90, p.pts.length); g(70, 1); g(43, '0.0');
      p.pts.forEach((q) => { g(10, dxfNum(mm(q[0]))); g(20, dxfNum(mm(-q[1]))); });
    } else if (p.k === 'c') {
      g(0, 'CIRCLE'); g(8, layer); g(62, DXF_LAYER_ACI[layer] || 7);
      g(10, dxfNum(mm(p.c[0]))); g(20, dxfNum(mm(-p.c[1]))); g(30, '0.0');
      g(40, dxfNum(mm(p.r)));
    } else if (p.k === 'a') {
      g(0, 'ARC'); g(8, layer); g(62, DXF_LAYER_ACI[layer] || 7);
      g(10, dxfNum(mm(p.c[0]))); g(20, dxfNum(mm(-p.c[1]))); g(30, '0.0');
      g(40, dxfNum(mm(p.r)));
      // 화면(y 아래) → DXF(y 위) 로 뒤집히므로 각도도 부호가 바뀐다.
      g(50, dxfNum(-p.a1)); g(51, dxfNum(-p.a0));
    } else if (p.k === 't') {
      const s = sanitizeDxfText(p.s);
      if (!s) return;
      g(0, 'TEXT'); g(8, layer); g(62, DXF_LAYER_ACI[layer] || 7);
      g(10, dxfNum(mm(p.p[0]))); g(20, dxfNum(mm(-p.p[1]))); g(30, '0.0');
      g(40, dxfNum(mm(Math.max(0.02, p.h || 0.15))));
      g(1, s);
      if (p.rot) g(50, dxfNum(p.rot));
      const al = p.al === 'c' ? 1 : (p.al === 'r' ? 2 : 0);
      if (al) {
        g(72, al);
        g(11, dxfNum(mm(p.p[0]))); g(21, dxfNum(mm(-p.p[1]))); g(31, '0.0');
      }
    }
  });
  g(0, 'ENDSEC');
  g(0, 'EOF');
  return out.join('\n') + '\n';
}

// ── DXF 불러오기 ────────────────────────────────────────────────────────────
/** 그룹코드/값 쌍으로 자른다. */
function pairs(text) {
  const lines = String(text || '').replace(/\r\n?/g, '\n').split('\n');
  const out = [];
  for (let i = 0; i + 1 < lines.length; i += 2) {
    const code = parseInt(lines[i].trim(), 10);
    if (!Number.isFinite(code)) { i -= 1; continue; }
    out.push([code, lines[i + 1]]);
  }
  return out;
}

function asciiDecode(txt) {
  // 예전 DXF(AC1015 이하)는 코드페이지(주로 cp949/EUC-KR)로 저장돼 한글이 깨진다.
  // 브라우저에서 읽은 문자열이 이미 유니코드면 그대로, 깨져 보이면(제어문자 다수) EUC-KR로 다시 읽는다.
  if (!/(\uFFFD|[\u0080-\u00ff]{3,})/.test(txt)) return txt;
  try {
    const buf = new Uint8Array(txt.length);
    for (let i = 0; i < txt.length; i += 1) buf[i] = txt.charCodeAt(i) & 0xff;
    return new TextDecoder('euc-kr').decode(buf);
  } catch (e) { return txt; }
}

/**
 * DXF 텍스트 → 참조 도면 도형(m 단위, 화면 좌표계 x·z)
 * @returns { prims, layers:[{name,count}], stats, bounds, truncated }
 */
export function parseDXF(text, opt) {
  const o = opt || {};
  const cap = o.maxEntities || 40000;
  const P = pairs(asciiDecode(String(text || '')));
  const sh = new Sheet();
  const layers = new Map();
  const stats = { line: 0, polyline: 0, circle: 0, arc: 0, text: 0, skipped: 0, entities: 0 };
  let truncated = false;
  const addLayer = (name) => {
    const n = name || '0';
    layers.set(n, (layers.get(n) || 0) + 1);
    return n;
  };
  // 섹션 추적
  let inEntities = false;
  let cur = null;            // {type, layer, pts:[], x,y}
  let pendingPoly = null;    // 구형 POLYLINE
  const flush = () => {
    if (!cur) return;
    const e = cur;
    cur = null;
    stats.entities += 1;
    if (stats.entities > cap) { truncated = true; return; }
    const lay = addLayer(e.layer);
    if (e.type === 'LINE') {
      stats.line += 1;
      sh.l(lay, [e.x1, -e.y1], [e.x2, -e.y2], { ref: true });
    } else if (e.type === 'LWPOLYLINE') {
      stats.polyline += 1;
      if (e.pts.length >= 2) sh.p(lay, e.pts.map((q) => [q[0], -q[1]]), { closed: !!e.closed, ref: true });
    } else if (e.type === 'CIRCLE') {
      stats.circle += 1;
      sh.c(lay, [e.cx, -e.cy], e.r, { ref: true });
    } else if (e.type === 'ARC') {
      stats.arc += 1;
      sh.a(lay, [e.cx, -e.cy], e.r, -e.a1, -e.a0, { ref: true });
    } else if (e.type === 'TEXT' || e.type === 'MTEXT') {
      stats.text += 1;
      const s = unescapeDxfText(String(e.text || '').replace(/\\[A-Za-z][^;]*;/g, '')).replace(/[{}]/g, '');
      if (s.trim()) sh.t(lay, [e.x1, -e.y1], s.trim(), Math.max(0.05, e.h || 0.2), { ref: true, al: 'l' });
    }
  };

  for (let i = 0; i < P.length; i += 1) {
    const [code, raw] = P[i];
    const val = String(raw == null ? '' : raw).trim();
    if (code === 0) {
      flush();
      const t = val.toUpperCase();
      if (t === 'SECTION') { inEntities = false; continue; }
      if (t === 'ENDSEC') { inEntities = false; continue; }
      if (t === 'EOF') break;
      if (t === 'VERTEX' && pendingPoly) {
        cur = { type: 'VERTEX', layer: pendingPoly.layer, pts: pendingPoly.pts };
        continue;
      }
      if (t === 'SEQEND' && pendingPoly) {
        // 구형 POLYLINE — VERTEX 를 모아 선으로 그린다
        if (pendingPoly.pts.length >= 2) {
          stats.polyline += 1;
          sh.p(addLayer(pendingPoly.layer), pendingPoly.pts.map((q) => [q[0], -q[1]]),
            { closed: !!pendingPoly.closed, ref: true });
        }
        pendingPoly = null;
        continue;
      }
      if (!inEntities) {
        // ENTITIES 섹션 안에서만 그린다 — BLOCKS·OBJECTS 는 건드리지 않는다.
        cur = null;
        continue;
      }
      if (t === 'LINE') cur = { type: 'LINE', layer: '0', x1: 0, y1: 0, x2: 0, y2: 0 };
      else if (t === 'LWPOLYLINE') cur = { type: 'LWPOLYLINE', layer: '0', pts: [], closed: false };
      else if (t === 'POLYLINE') { cur = { type: 'POLYLINE', layer: '0', pts: [], closed: false }; }
      else if (t === 'CIRCLE') cur = { type: 'CIRCLE', layer: '0', cx: 0, cy: 0, r: 0 };
      else if (t === 'ARC') cur = { type: 'ARC', layer: '0', cx: 0, cy: 0, r: 0, a0: 0, a1: 360 };
      else if (t === 'TEXT' || t === 'MTEXT') cur = { type: 'TEXT', layer: '0', x1: 0, y1: 0, h: 0.2, text: '' };
      else { cur = null; stats.skipped += 1; }
      continue;
    }
    if (code === 2 && val === 'ENTITIES') { inEntities = true; continue; }
    if (!cur) continue;
    switch (code) {
      case 8: cur.layer = val; break;
      case 10:
        if (cur.type === 'LWPOLYLINE') cur.pts.push([parseFloat(val) || 0, 0]);
        else if (cur.type === 'VERTEX') cur.pts.push([parseFloat(val) || 0, 0]);
        else if (cur.type === 'CIRCLE' || cur.type === 'ARC') cur.cx = parseFloat(val) || 0;
        else cur.x1 = parseFloat(val) || 0;
        break;
      case 20:
        if (cur.type === 'LWPOLYLINE') { const q = cur.pts[cur.pts.length - 1]; if (q) q[1] = parseFloat(val) || 0; }
        else if (cur.type === 'VERTEX') { const q = cur.pts[cur.pts.length - 1]; if (q) q[1] = parseFloat(val) || 0; }
        else if (cur.type === 'CIRCLE' || cur.type === 'ARC') cur.cy = parseFloat(val) || 0;
        else cur.y1 = parseFloat(val) || 0;
        break;
      case 11: cur.x2 = parseFloat(val) || 0; break;
      case 21: cur.y2 = parseFloat(val) || 0; break;
      case 40:
        if (cur.type === 'CIRCLE' || cur.type === 'ARC') cur.r = parseFloat(val) || 0;
        else cur.h = parseFloat(val) || 0.2;
        break;
      case 50: cur.a0 = parseFloat(val) || 0; break;
      case 51: cur.a1 = parseFloat(val) || 0; break;
      case 70: cur.closed = (parseInt(val, 10) & 1) === 1; break;
      case 1: case 3: cur.text = (cur.text || '') + val; break;
      default: break;
    }
    // 구형 POLYLINE — VERTEX 들은 다음 0(VERTEX)에서 쌓이고 SEQEND에서 완성된다.
    if (cur && cur.type === 'POLYLINE') pendingPoly = cur;
  }
  flush();
  // POLYLINE 마무리(pending)
  if (pendingPoly && pendingPoly.pts.length >= 2) {
    sh.p(addLayer(pendingPoly.layer), pendingPoly.pts.map((q) => [q[0] / 1000, -q[1] / 1000]), { ref: true });
  }
  // 좌표 단위: DXF는 mm — 여기서 m로 되돌린다.
  sh.prims.forEach((p) => {
    if (p.k === 'l') { p.a = [p.a[0] / 1000, p.a[1] / 1000]; p.b = [p.b[0] / 1000, p.b[1] / 1000]; }
    else if (p.k === 'p' || p.k === 'f') p.pts = p.pts.map((q) => [q[0] / 1000, q[1] / 1000]);
    else if (p.k === 'c' || p.k === 'a') { p.c = [p.c[0] / 1000, p.c[1] / 1000]; p.r /= 1000; }
    else if (p.k === 't') { p.p = [p.p[0] / 1000, p.p[1] / 1000]; p.h /= 1000; }
  });
  const b = { min: [Infinity, Infinity], max: [-Infinity, -Infinity] };
  sh.prims.forEach((p) => {
    const pts = p.k === 'l' ? [p.a, p.b] : (p.pts || (p.c ? [[p.c[0] - p.r, p.c[1] - p.r], [p.c[0] + p.r, p.c[1] + p.r]] : [p.p]));
    (pts || []).forEach((q) => {
      if (!q || !Number.isFinite(q[0])) return;
      b.min[0] = Math.min(b.min[0], q[0]); b.min[1] = Math.min(b.min[1], q[1]);
      b.max[0] = Math.max(b.max[0], q[0]); b.max[1] = Math.max(b.max[1], q[1]);
    });
  });
  return {
    prims: sh.prims,
    layers: Array.from(layers.entries()).map(([name, count]) => ({ name, count }))
      .sort((a, b2) => b2.count - a.count).slice(0, 40),
    stats, truncated,
    bounds: Number.isFinite(b.min[0]) ? b : { min: [0, 0], max: [1, 1] },
  };
}

/** 참조 DXF 도형을 상태의 위치·배율·회전·투명도로 옮긴다(원본은 그대로 둔다). */
export function refPrims(ref) {
  if (!ref || !Array.isArray(ref.prims) || !ref.prims.length) return [];
  const s = Number(ref.scale) || 1;
  const th = (Number(ref.rot) || 0) * Math.PI / 180;
  const cs = Math.cos(th), sn = Math.sin(th);
  const ox = Number(ref.x) || 0, oy = Number(ref.z) || 0;
  const bx = Number(ref.bx) || 0, by = Number(ref.bz) || 0;   // 기준점(도면 왼쪽 위)
  const T = (q) => {
    const x = (q[0] - bx) * s, y = (q[1] - by) * s;
    return [ox + x * cs - y * sn, oy + x * sn + y * cs];
  };
  return ref.prims.map((p) => {
    if (p.k === 'l') return { ...p, a: T(p.a), b: T(p.b), ref: true };
    if (p.k === 'p' || p.k === 'f') return { ...p, pts: p.pts.map(T), ref: true };
    if (p.k === 'c') return { ...p, c: T(p.c), r: p.r * s, ref: true };
    if (p.k === 'a') return { ...p, c: T(p.c), r: p.r * s, ref: true };
    if (p.k === 't') return { ...p, p: T(p.p), h: p.h * s, rot: (p.rot || 0) + (Number(ref.rot) || 0), ref: true };
    return p;
  });
}

/** 불러온 DXF 선을 배관으로 바꾼다 — 참조 도형 중 LINE/LWPOLYLINE 만. */
export function demoteToPipes(parsed, opt) {
  const o = opt || {};
  const elev = Number(o.y) || 1.5;
  const bore = o.bore || '100A';
  const out = [];
  (parsed.prims || []).forEach((p) => {
    if (out.length >= (o.max || 60)) return;
    if (p.k === 'p' && p.pts && p.pts.length >= 2) {
      out.push(p.pts.map((q) => ({ x: r3(q[0]), y: r3(elev), z: r3(q[1]) })));
    } else if (p.k === 'l') {
      out.push([{ x: r3(p.a[0]), y: r3(elev), z: r3(p.a[1]) }, { x: r3(p.b[0]), y: r3(elev), z: r3(p.b[1]) }]);
    }
  });
  return out.filter((pts) => {
    let L = 0;
    for (let i = 1; i < pts.length; i += 1) L += Math.hypot(pts[i].x - pts[i - 1].x, pts[i].z - pts[i - 1].z);
    return L > 0.05;    // 점·짧은 표시선은 배관으로 만들지 않는다
  }).map((pts) => ({ bore, pts }));
}

export const LAYER_TEXT_COLOR = { dark: LAYER_COLOR, paper: PAPER_LAYER_COLOR };
