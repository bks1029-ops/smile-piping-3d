// 이지배관 — 2D 도면 모델(평면 · P&ID) 과 DXF 불러오기·내보내기
// ─────────────────────────────────────────────────────────────────────────────
// 2D 화면(twod.js)과 DXF 파일이 **같은 그림**을 쓰도록 도면을 원시 도형(primitive) 목록으로 만든다.
//  · 단위는 미터(m) — 화면은 ×배율, DXF는 ×1000(mm)로 바꿔 쓴다.
//  · 좌표계: 평면은 (x, z) — 화면 x 오른쪽, z 아래(위에서 내려다본 도면). P&ID는 (u, y) — u는
//    배관이 가장 많이 뻗은 수평축, y는 높이. 그래서 P&ID의 세로 = 실제 높이(EL)다.
//  · 외부 라이브러리 없이 자체 구현한다(오프라인 동작). DXF는 ASCII R2010(AC1024) · UTF-8.
import {
  BORES, boreOd, EQUIP_TYPES, equipNozzles, equipConnectFaces, teeBranch,
} from './store.js?v=101';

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
/** 배관 이름 — 현장 도면처럼 `DW 100A` (이름이 없으면 관경만) */
export function pipeTag(pipe) {
  const nm = String((pipe && pipe.name) || '').trim();
  const bore = (pipe && pipe.bore) || '';
  if (!nm || nm === '배관' || nm === 'Pipe') return bore;
  return `${nm} ${bore}`.trim();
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

// ── 평면(2D 평면 시공 도면) ──────────────────────────────────────────────────
/**
 * @param state  store.js 상태
 * @param opt    { dimAll:boolean, selId:string, boreDefault:string }
 * @returns { prims, items, bounds, mode:'plan' }
 */
export function buildPlan(state, opt) {
  const o = opt || {};
  const sh = new Sheet();
  const eqs = (state.equipment || []);
  const pipes = (state.pipes || []);

  // ── 장비 · 부속 ─────────────────────────────────────────────────────────
  eqs.forEach((e) => {
    if (!e) return;
    const sel = e.id === o.selId;
    if (isFittingType(e.type)) planFitting(sh, e, sel);
    else planBody(sh, e, sel);
    sh.item({
      kind: 'equipment', id: e.id,
      p: [e.x, e.z],
      r: Math.max(0.16, Math.hypot((e.w || 0.3) / 2, (e.d || 0.3) / 2)),
    });
  });

  // ── 배관 ────────────────────────────────────────────────────────────────
  pipes.forEach((pipe, idx) => {
    const sel = pipe.id === o.selId;
    planPipe(sh, pipe, idx, sel, o);
    const pts = (pipe.points || []).map((q) => [q.x, q.z]);
    sh.item({ kind: 'pipe', id: pipe.id, pts });
  });

  return { prims: sh.prims, items: sh.items, bounds: sh.bounds(), mode: 'plan' };
}

function planPipe(sh, pipe, idx, sel, o) {
  const pts3 = (pipe.points || []).filter((q) => q && Number.isFinite(q.x));
  if (pts3.length < 2) return;
  const od = odOf(pipe.bore);
  const r = od / 2;
  const pts = pts3.map((q) => [q.x, q.z]);
  const segLen = [];
  let planLen = 0;
  for (let i = 1; i < pts.length; i += 1) {
    const L = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    segLen.push(L); planLen += L;
  }
  const layerW = LAYERS.PIPE;
  const tag = pipeTag(pipe);
  const y0 = pts3[0].y;

  // ① 평면에 길이가 거의 없는 배관 = 수직 라이저 — 점(원)으로 그리고 높이를 적는다.
  if (planLen < 0.02) {
    const c = pts[0];
    sh.c(layerW, c, r, { sel });
    sh.l(layerW, [c[0] - r * 1.6, c[1]], [c[0] + r * 1.6, c[1]], { sel });
    sh.l(layerW, [c[0], c[1] - r * 1.6], [c[0], c[1] + r * 1.6], { sel });
    const dy = pts3[pts3.length - 1].y - y0;
    sh.t(LAYERS.TEXT, [c[0] + r + 0.12, c[1] - 0.06],
      `${dy >= 0 ? '↑' : '↓'} ${fmtInt(Math.abs(dy) * 1000)} ${tag}`.trim(), 0.17, { sel });
    return;
  }

  // ② 중심선(가는 파선) + 외경 이중선
  sh.p(LAYERS.PIPE_C, pts, { dash: [0.22, 0.14], sel });
  sh.p(layerW, offsetPolyline(pts, r), { sel });
  sh.p(layerW, offsetPolyline(pts, -r), { sel });

  // ③ 수직으로 꺾이는 자리 = 라이저 — 작은 원 + 위/아래 화살표
  for (let i = 0; i < segLen.length; i += 1) {
    if (segLen[i] > 0.02) continue;
    const a = pts3[i], b = pts3[i + 1];
    const dy = b.y - a.y;
    if (Math.abs(dy) < 0.05) continue;
    const c = pts[i];
    sh.c(layerW, c, r, { sel });
    sh.t(LAYERS.TEXT, [c[0] + r + 0.10, c[1] - 0.02],
      `${dy >= 0 ? '↑' : '↓'}${fmtInt(Math.abs(dy) * 1000)}`, 0.14, { sel });
  }

  // ④ 관경·서비스 라벨 — 가장 긴 수평 구간 위에
  let li = 0;
  segLen.forEach((L, i) => { if (L > segLen[li]) li = i; });
  if (tag && segLen[li] > 0.05) {
    const a = pts[li], b = pts[li + 1];
    const mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    const ux = (b[0] - a[0]) / segLen[li], uy = (b[1] - a[1]) / segLen[li];
    const nx = -uy, ny = ux;
    const off = r + 0.13;
    let rot = 0;
    if (Math.abs(uy) > 0.5) rot = -90;
    const tp = Math.abs(uy) > 0.5
      ? [mid[0] + off * Math.sign(nx || 1), mid[1]]
      : [mid[0], mid[1] + off * (ny >= 0 ? 1 : -1) * 1.0 + 0.0];
    sh.t(LAYERS.TEXT, tp, tag, 0.19, { al: Math.abs(uy) > 0.5 ? 'r' : 'l', rot, sel });
  }

  // ⑤ EL / BOP 높이 라벨 — 시작점과 높이가 바뀌는 점
  const shown = new Set();
  const putElev = (i) => {
    const y = pts3[i].y;
    if (shown.has(i)) return;
    shown.add(i);
    const q = pts[i];
    const el = `EL ${fmtSigned(y)}`;
    const bop = `BOP FL${fmtSigned(y - r)}`;
    // 높이 라벨은 배관 **아래**에 — 치수선(위)과 겹치지 않게
    const bx = q[0] + (i === 0 ? -r - 0.10 : r + 0.10);
    const al = i === 0 ? 'r' : 'l';
    sh.t(LAYERS.TEXT, [bx, q[1] + r + 0.30], el, 0.16, { al, sel });
    sh.t(LAYERS.TEXT, [bx, q[1] + r + 0.49], bop, 0.16, { al, dim: true, sel });
  };
  putElev(0);
  for (let i = 1; i < pts3.length; i += 1) {
    if (Math.abs(pts3[i].y - pts3[i - 1].y) > 0.001) putElev(i);
  }

  // ⑥ 치수선(mm) — 선택한 배관은 늘, 전체 치수를 켜면 모든 배관
  const wantDim = o.dimAll || sel;
  if (wantDim) {
    const doff = 0.42 + (idx % 2) * 0.30;
    for (let i = 0; i < segLen.length; i += 1) {
      const L = segLen[i];
      if (L < 0.12) continue;
      const a = pts[i], b = pts[i + 1];
      const ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L;
      let nx = -uy, ny = ux;
      if (ny > 0) { nx = -nx; ny = -ny; }     // 치수선은 도면 위쪽(화면 -z)으로
      const a2 = [a[0] + nx * doff, a[1] + ny * doff];
      const b2 = [b[0] + nx * doff, b[1] + ny * doff];
      sh.l(LAYERS.DIM, a, a2, { thin: true });
      sh.l(LAYERS.DIM, b, b2, { thin: true });
      sh.l(LAYERS.DIM, a2, b2, {});
      // 치수선 끝 표시(45° 틱)
      const tk = 0.09;
      [[a2, 1], [b2, -1]].forEach(([q, s]) => {
        sh.l(LAYERS.DIM, [q[0] - tk * (ux + nx) * s * 0.7, q[1] - tk * (uy + ny) * s * 0.7],
          [q[0] + tk * (ux + nx) * s * 0.7, q[1] + tk * (uy + ny) * s * 0.7], { thin: true });
      });
      const mid = [(a2[0] + b2[0]) / 2, (a2[1] + b2[1]) / 2];
      sh.t(LAYERS.DIM, [mid[0], mid[1] - 0.10], fmtInt(L * 1000), 0.15,
        { al: 'c', sel, rot: Math.abs(uy) > 0.5 ? -90 : 0 });
    }
  }
}

// 장비(탱크·펌프·열교환기 등) 발자국 + 이름
function planBody(sh, e, sel) {
  const t = e.type;
  const w = Math.max(0.1, e.w || 0.4), d = Math.max(0.1, e.d || 0.4);
  const c = [e.x, e.z];
  const selL = LAYERS.EQUIP;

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
      sh.l(selL, [n.tip.x + (n.axis ? -n.axis.x * 0.12 : 0), n.tip.z + (n.axis ? -n.axis.z * 0.12 : 0)],
        [n.tip.x, n.tip.z], { thin: true, sel });
    });
  } catch (err) { /* 노즐 계산 실패는 무시 */ }

  // 이름표
  const name = String(e.name || typeLabel(t));
  sh.t(LAYERS.TEXT, [c[0], c[1] + Math.max(0.18, d * 0.18)], name, 0.17, { al: 'c', sel });
  sh.t(LAYERS.TEXT, [c[0], c[1] + Math.max(0.18, d * 0.18) + 0.20],
    `${typeLabel(t)} ${fmtInt(w * 1000)}×${fmtInt(d * 1000)}`, 0.13, { al: 'c', dim: true, sel });
}

// 부속·밸브·계기 — 평면 표준 심볼
function planFitting(sh, e, sel) {
  const t = e.type;
  const ax = [Math.cos((e.rot || 0) * Math.PI / 180), -Math.sin((e.rot || 0) * Math.PI / 180)];
  const az = [Math.sin((e.rot || 0) * Math.PI / 180), Math.cos((e.rot || 0) * Math.PI / 180)];
  const c = [e.x, e.z];
  const at = (a, b) => [c[0] + ax[0] * a + az[0] * b, c[1] + ax[1] * a + az[1] * b];
  const bore = e.bore1 || e.bore || '100A';
  const od = odOf(bore);
  const L = Math.max(0.05, (e.w || 0.2) / 2);
  const W = Math.max(0.03, Math.min((e.d || od) / 2, 0.22));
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
    if (br === 'front' || br === 'back') {
      const sgn = br === 'front' ? 1 : -1;
      sh.l(lay, at(0, 0), at(0, sgn * Math.max(0.12, W * 2)), { sel, thick: 1 });
    } else {
      sh.c(lay, c, od / 2, { sel });   // 위·아래 분기 = 라이저(원)
    }
  } else if (t === 'elbow' || t === 'elbow45') {
    // 두 다리 접합면을 잇는 둥근 모서리
    let faces = [];
    try { faces = equipConnectFaces(e); } catch (err) { faces = []; }
    if (faces.length >= 2) {
      const p0 = [faces[0].tip.x, faces[0].tip.z];
      const p1 = [faces[1].tip.x, faces[1].tip.z];
      const r = Math.hypot(p0[0] - c[0], p0[1] - c[1]);
      const a0 = Math.atan2(p0[1] - c[1], p0[0] - c[0]) * 180 / Math.PI;
      const a1 = Math.atan2(p1[1] - c[1], p1[0] - c[0]) * 180 / Math.PI;
      sh.a(lay, c, Math.max(0.02, r * 0.55), a0, a1, { sel });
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
    sh.t(LAYERS.TEXT, [c[0] + rr + 0.06, c[1] - rr - 0.20], tag, 0.15, { sel });
  } else {
    sh.c(lay, c, Math.max(0.03, W), { sel });
  }

  // 이름은 선택했을 때만 (도면이 글자로 덮이지 않게)
  if (sel) sh.t(LAYERS.TEXT, [c[0] + 0.1, c[1] + 0.16], e.name || typeLabel(t), 0.15, { sel });
}

// ── P&ID(계통도) ───────────────────────────────────────────────────────────
/**
 * 배관이 가장 많이 뻗은 수평축을 u로 잡고 높이(y)를 v로 쓴다.
 * 각 구간은 가로·세로로 곧게 펴서(직교) 잇고, 깊이(Z)만 가는 구간은 '끊김'으로 표시한다.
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

export function buildPid(state, opt) {
  const o = opt || {};
  const sh = new Sheet();
  const pipes = (state.pipes || []);
  const axis = pidAxis(state);          // 주 축
  const U = axis === 'x' ? (p) => p.x : (p) => p.z;
  const D = axis === 'x' ? (p) => p.z : (p) => p.x;   // 깊이
  const axisLabel = axis === 'x' ? 'X' : 'Z';

  // ① 배관 — 직교화한 계통선
  const drawn = [];
  pipes.forEach((pipe, idx) => {
    const pts3 = (pipe.points || []).filter((q) => q && Number.isFinite(q.x));
    if (pts3.length < 2) return;
    const sel = pipe.id === o.selId;
    // v = -높이 : 화면 좌표는 아래로 커지므로, EL이 높을수록 화면 위(작은 v)에 온다.
    const line = [];
    let u = U(pts3[0]);
    let v = -pts3[0].y;
    line.push([u, v]);
    const breaks = [];
    for (let i = 1; i < pts3.length; i += 1) {
      const du = U(pts3[i]) - U(pts3[i - 1]);
      const dv = pts3[i].y - pts3[i - 1].y;
      const dd = D(pts3[i]) - D(pts3[i - 1]);
      if (Math.abs(du) >= Math.abs(dv) && Math.abs(du) > 1e-4) {
        u += du;                                   // 가로
        line.push([u, v]);
      } else if (Math.abs(dv) > 1e-4) {
        v -= dv;                                   // 세로(높이)
        line.push([u, v]);
      } else if (Math.abs(dd) > 1e-4) {
        breaks.push([u, v, dd]);                   // 깊이만 — 계통도에서 끊김
      }
    }
    if (line.length < 2) {
      // 전부 깊이 방향 — 짧은 수평선으로 표시
      line.push([u + 0.4, v]);
    }
    sh.p(LAYERS.PIPE, line, { sel, thick: 1.4 });
    drawn.push({ pipe, line, idx, sel });

    // 라인 번호표(헥사곤) — 시작점
    const p0 = line[0];
    const tag = `L-${101 + idx}`;
    const rr = 0.20;
    const hex = [];
    for (let i = 0; i < 6; i += 1) {
      const a = Math.PI / 6 + (i * Math.PI) / 3;
      hex.push([p0[0] - 0.34 + Math.cos(a) * rr, p0[1] - 0.34 + Math.sin(a) * rr * 0.8]);
    }
    sh.p(LAYERS.TEXT, hex, { closed: true, thin: true, sel });
    sh.t(LAYERS.TEXT, [p0[0] - 0.34, p0[1] - 0.30], tag, 0.13, { al: 'c', sel });

    // 라벨(서비스·관경) — 가장 긴 가로 구간 위
    let best = -1, bestL = 0;
    for (let i = 1; i < line.length; i += 1) {
      const L = Math.hypot(line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1]);
      if (L > bestL) { bestL = L; best = i; }
    }
    if (best > 0) {
      const a = line[best - 1], b = line[best];
      const mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
      const vert = Math.abs(b[0] - a[0]) < 0.05;
      // 세로(상승관) 구간은 글자를 옆에 가로로 — 계통도에서 읽기 좋게
      sh.t(LAYERS.TEXT, [mid[0] + (vert ? 0.12 : 0), mid[1] - (vert ? 0 : 0.14)],
        pipeTag(pipe), 0.17, { al: vert ? 'l' : 'c', sel });
    }

    // 흐름 화살표 — 긴 구간 중간에
    for (let i = 1; i < line.length; i += 1) {
      const a = line[i - 1], b = line[i];
      const L = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (L < 0.55) continue;
      const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
      const ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L;
      const s = 0.11;
      sh.f(LAYERS.PIPE, [
        [mx + ux * s, my + uy * s],
        [mx - ux * s - uy * s * 0.7, my - uy * s + ux * s * 0.7],
        [mx - ux * s + uy * s * 0.7, my - uy * s - ux * s * 0.7],
      ], { sel });
    }

    // 끊김 표시(깊이 구간)
    breaks.forEach(([bu, bv, dd]) => {
      sh.l(LAYERS.PIPE, [bu - 0.06, bv - 0.10], [bu + 0.06, bv + 0.10], { thin: true, sel });
      sh.l(LAYERS.PIPE, [bu - 0.16, bv - 0.10], [bu - 0.04, bv + 0.10], { thin: true, sel });
      sh.t(LAYERS.TEXT, [bu + 0.10, bv - 0.05],
        `${axis === 'x' ? 'Z' : 'X'}${fmtSigned(dd)}`, 0.12, { dim: true, sel });
    });

    // 노즐이 물린 장비 쪽 접속 표시는 장비 심볼에서 그린다.
    const pts2 = line.map((q) => [q[0], q[1]]);
    sh.item({ kind: 'pipe', id: pipe.id, pts: pts2 });
  });

  // ② 장비 — 계통도 심볼
  (state.equipment || []).forEach((e) => {
    if (!e) return;
    const sel = e.id === o.selId;
    const u = U(e);
    if (VALVE_FAM.has(e.type) || INLINE_FAM.has(e.type) || INSTR_FAM.has(e.type)) {
      pidFitting(sh, e, [u, -e.y], sel, axis);
    } else {
      pidBody(sh, e, [u, -e.y], sel);
    }
    sh.item({ kind: 'equipment', id: e.id, p: [u, -e.y], r: 0.3 });
  });

  const b = sh.bounds();
  sh.t(LAYERS.TEXT, [b.min[0], b.min[1] - 0.9],
    `계통도 주축 ${axisLabel} · 높이 EL 기준`, 0.15, { dim: true });
  return { prims: sh.prims, items: sh.items, bounds: sh.bounds(), mode: 'pid', axis };
}

function pidBody(sh, e, p, sel) {
  const t = e.type;
  const lay = LAYERS.EQUIP;
  const w = Math.max(0.5, e.w || 1);
  const h = Math.max(0.5, e.h || 1);
  const c = p;                    // c[1] = 바닥 높이(화면 좌표). 위로 갈수록 작아진다.
  const name = String(e.name || typeLabel(t));
  if (t === 'tank' || t === 'stank' || t === 'rtank') {
    const hw = Math.min(Math.max(w, 0.6), 2.4) / 2;
    const hh = Math.min(Math.max(h, 0.6), 3.2);
    const top = c[1] - hh;
    sh.p(lay, [[c[0] - hw, c[1]], [c[0] - hw, top], [c[0] + hw, top], [c[0] + hw, c[1]]], { sel, thick: 1.2 });
    // 경판(둥근 지붕) — 타원을 10각형으로 그린다(DXF에서도 폴리라인으로 그대로 간다)
    const ry = Math.min(hw * 0.42, hh * 0.22);
    if (t !== 'rtank') {
      const dome = [];
      for (let i = 0; i <= 10; i += 1) {
        const th = Math.PI * (i / 10);
        dome.push([c[0] + hw * Math.cos(th), top - ry * Math.sin(th)]);
      }
      sh.p(lay, dome, { sel });
    }
    sh.l(lay, [c[0] - hw, c[1]], [c[0] + hw, c[1]], { sel });
    // 액위 표시(가는 선)
    sh.l(lay, [c[0] - hw, c[1] - hh * 0.55], [c[0] + hw, c[1] - hh * 0.55], { thin: true, sel, dim: true });
    sh.t(LAYERS.TEXT, [c[0], top - ry - 0.22], name, 0.16, { al: 'c', sel });
  } else if (t === 'pump' || t === 'vpump' || t === 'mpump') {
    const r = 0.34;
    sh.c(lay, [c[0], c[1] - r], r, { sel, thick: 1.2 });
    sh.l(lay, [c[0] - r * 1.4, c[1]], [c[0] + r * 1.4, c[1]], { sel });
    sh.t(LAYERS.TEXT, [c[0] + r + 0.10, c[1] - r + 0.06], String(e.short || 'P'), 0.14, { sel });
    sh.t(LAYERS.TEXT, [c[0], c[1] + 0.26], name, 0.15, { al: 'c', sel });
  } else if (t === 'hx') {
    const hw = Math.min(Math.max(w, 0.8), 2.6) / 2;
    const hh = Math.min(Math.max(h, 0.5), 1.4);
    const top = c[1] - hh;
    sh.p(lay, [[c[0] - hw, c[1]], [c[0] - hw, top], [c[0] + hw, top], [c[0] + hw, c[1]]], { sel, thick: 1.2 });
    sh.a(lay, [c[0] - hw, c[1] - hh / 2], hh / 2, 90, 270, { sel });
    sh.a(lay, [c[0] + hw, c[1] - hh / 2], hh / 2, 270, 450, { sel });
    const zig = [];
    for (let i = 0; i <= 8; i += 1) {
      zig.push([c[0] - hw + (2 * hw * i) / 8, c[1] - hh / 2 - (i % 2 ? hh * 0.28 : -hh * 0.28)]);
    }
    sh.p(lay, zig, { thin: true, sel });
    sh.t(LAYERS.TEXT, [c[0], top - 0.28], name, 0.16, { al: 'c', sel });
  } else if (t === 'header') {
    const hw = Math.min(Math.max(w, 0.6), 2.8) / 2;
    sh.l(lay, [c[0] - hw, c[1] - 0.22], [c[0] + hw, c[1] - 0.22], { sel, thick: 2 });
    for (let x = -hw + 0.2; x < hw; x += 0.4) {
      sh.l(lay, [c[0] + x, c[1] - 0.22], [c[0] + x, c[1] - 0.38], { thin: true, sel });
    }
    sh.t(LAYERS.TEXT, [c[0], c[1] - 0.56], name, 0.15, { al: 'c', sel });
  } else if (t === 'panel') {
    const hw = Math.min(Math.max(w, 0.5), 1.4) / 2;
    sh.p(lay, [[c[0] - hw, c[1]], [c[0] - hw, c[1] - 1.1], [c[0] + hw, c[1] - 1.1], [c[0] + hw, c[1]]], { sel });
    sh.l(lay, [c[0] - hw, c[1] - 0.8], [c[0] + hw, c[1] - 0.8], { thin: true, sel });
    sh.t(LAYERS.TEXT, [c[0], c[1] - 1.30], name, 0.14, { al: 'c', sel });
  } else {
    sh.c(lay, [c[0], c[1] - 0.3], 0.22, { sel });
    sh.t(LAYERS.TEXT, [c[0], c[1] - 0.62], name, 0.14, { al: 'c', sel });
  }
}

function pidFitting(sh, e, p, sel, axis) {
  const t = e.type;
  const lay = LAYERS.FITTING;
  const c = p;
  const L = Math.max(0.12, Math.min((e.w || 0.3) / 2, 0.30));
  const W = Math.max(0.09, Math.min((e.d || 0.2) / 2, 0.20));
  if (INSTR_FAM.has(t)) {
    const rr = 0.19;
    sh.c(lay, [c[0], c[1] - 0.44], rr, { sel });
    const tag = t === 'gauge' ? 'PI' : (t === 'thermometer' ? 'TI' : 'FI');
    sh.t(LAYERS.TEXT, [c[0], c[1] - 0.50], tag, 0.14, { al: 'c', sel });
    sh.l(lay, [c[0], c[1] - 0.25], [c[0], c[1]], { thin: true, sel });
    return;
  }
  if (VALVE_FAM.has(t)) {
    sh.p(lay, [[c[0] - L, c[1] - W], [c[0] - L, c[1] + W], [c[0], c[1]]], { closed: true, sel, thick: 1.1 });
    sh.p(lay, [[c[0] + L, c[1] - W], [c[0] + L, c[1] + W], [c[0], c[1]]], { closed: true, sel, thick: 1.1 });
    if (t === 'ball') sh.c(lay, c, W * 0.55, { sel });
    if (t === 'bfly') sh.l(lay, [c[0] - W, c[1] - W], [c[0] + W, c[1] + W], { sel });
    if (t === 'check') sh.l(lay, [c[0] + L * 0.3, c[1] - W], [c[0] + L * 0.3, c[1] + W], { sel });
    if (t === 'safety_valve') {
      const zig = [];
      for (let i = 0; i <= 6; i += 1) zig.push([c[0] + (i % 2 ? 0.06 : 0), c[1] - W - i * 0.06]);
      sh.p(lay, zig, { sel });
      sh.l(lay, [c[0] + W + 0.06, c[1] - W * 0.6], [c[0] + W + 0.30, c[1] - W * 0.6], { sel });
    }
    return;
  }
  if (t === 'tee') {
    sh.l(lay, [c[0] - L, c[1]], [c[0] + L, c[1]], { sel, thick: 1.1 });
    sh.l(lay, [c[0], c[1]], [c[0], c[1] - Math.max(0.20, W * 2)], { sel, thick: 1.1 });
    return;
  }
  if (t === 'reducer') {
    sh.p(lay, [[c[0] - L, c[1] - W], [c[0] - L, c[1] + W], [c[0] + L, c[1] + W * 0.55], [c[0] + L, c[1] - W * 0.55]],
      { closed: true, sel });
    return;
  }
  if (t === 'flange' || t === 'nipple' || t === 'union') {
    const half = t === 'nipple' ? 0.05 : 0.015;
    for (const sg of [-1, 1]) sh.l(lay, [c[0] + sg * half, c[1] - W], [c[0] + sg * half, c[1] + W], { sel });
    return;
  }
  if (t === 'bellows') {
    const zig = [];
    for (let i = 0; i <= 8; i += 1) zig.push([c[0] - L + (2 * L * i) / 8, c[1] + (i % 2 ? W : -W)]);
    sh.p(lay, zig, { sel });
    return;
  }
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
