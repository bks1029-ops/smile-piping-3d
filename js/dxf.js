// 이지배관 — 2D 도면 모델(평면 · P&ID) 과 DXF 불러오기·내보내기
// ─────────────────────────────────────────────────────────────────────────────
// 2D 화면(twod.js)과 DXF 파일이 **같은 그림**을 쓰도록 도면을 원시 도형(primitive) 목록으로 만든다.
//  · 단위는 미터(m) — 화면은 ×배율, DXF는 ×1000(mm)로 바꿔 쓴다.
//  · 좌표계: 평면은 (x, z) — 화면 x 오른쪽, z 아래(위에서 내려다본 도면). P&ID는 (u, y) — u는
//    배관이 가장 많이 뻗은 수평축, y는 높이. 그래서 P&ID의 세로 = 실제 높이(EL)다.
//  · 외부 라이브러리 없이 자체 구현한다(오프라인 동작). DXF는 ASCII R2010(AC1024) · UTF-8.
import {
  BORES, boreOd, EQUIP_TYPES, equipNozzles, equipConnectFaces, teeBranch,
  equipPorts, equipFlowAxis, elbowDims, tankDims, TANK_NOZ_TYPES, equipBasis,
  pumpTypeOf, hxBody, isSideMounted, socketDims, wallNippleLen,
} from './store.js?v=158';

// ── 레이어 ──────────────────────────────────────────────────────────────────
export const LAYERS = {
  MASK: 'MASK',           // v136 — 겹친 선을 가리는 배경색 판(단면 기호 펼침 뒤)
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
const VALVE_FAM = new Set(['valve', 'bfly', 'ball', 'check', 'yvalve', 'safety_valve', 'steam_trap', 'mov']);
const INLINE_FAM = new Set(['bellows', 'flange', 'nipple', 'union', 'cap', 'reducer', 'tee', 'elbow', 'elbow45', 'socket']);
const INSTR_FAM = new Set(['gauge', 'thermometer', 'flow']);
const BODY_FAM = new Set(['header', 'hx', 'tank', 'stank', 'rtank', 'pump', 'vpump', 'mpump', 'panel', 'support', 'rack']);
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

/** 배관 고유 이름(자동 이름이면 빈 문자열) — v104부터 `PL-004 새 배관 (우측)` 도 자동으로 본다 */
export function pipeDisplayName(pipe) {
  let nm = String((pipe && pipe.name) || '').trim();
  if (!nm) return '';
  nm = nm.replace(/\s*[(\[（][^)\]）]*[)\]）]\s*$/g, '').trim();      // `… (우측)`
  nm = nm.replace(/\s*(?:새\s*)?배관\s*\d*$/, '').trim();            // `PL-003 새 배관` → `PL-003`
  if (!nm || DEFAULT_PIPE_NAME.test(nm) || AUTO_PIPE_TAG.test(nm)) return '';   // 자동 이름은 도면에 쓰지 않는다
  // `PL-004 스팀 메인` 처럼 자동 접두어 + 사용자가 붙인 이름이면 접두어만 뗀다
  const m = nm.match(/^(?:PL|P|L|LN|LINE)[-_ ]?\d{1,4}\s+(.+)$/i);
  const out = (m ? m[1] : nm).trim();
  if (!out || DEFAULT_PIPE_NAME.test(out) || AUTO_PIPE_TAG.test(out)) return '';
  return out.length > 12 ? `${out.slice(0, 12)}…` : out;
}

/** 배관 이름 — 사용자가 붙인 이름만 (없으면 빈 문자열: 도면은 관경·치수로 충분하다) */
export function pipeTag(pipe) {
  const nm = pipeDisplayName(pipe);
  const bore = (pipe && pipe.bore) || '';
  return nm ? `${nm} ${bore}`.trim() : bore;
}

// ── 장비 태그 (v104) ─────────────────────────────────────────────────────────
// 도면에는 긴 한글 설명(`원심펌프 1,250×600`·`YV-104 Y자 스트레이너 (경사형)`)을 쓰지 않는다.
// 이름에 들어 있는 짧은 영문 태그(`PUMP-101`·`RT-101`·`BV-01`)만 뽑아 쓴다.
const EQUIP_TAG_RE = /^([A-Za-z]{1,6}[-_ ]?\d{1,4}[A-Za-z]?)(?![0-9])/;
const TYPE_TAG = {
  header: 'HDR', hx: 'E', pump: 'P', vpump: 'P', mpump: 'P', tank: 'T', stank: 'TK', rtank: 'T',
  panel: 'MCC', valve: 'GV', bfly: 'BF', ball: 'BV', check: 'CV', yvalve: 'YV', safety_valve: 'PSV',
  steam_trap: 'ST', mov: 'MOV',
  bellows: 'FJ', reducer: 'RD', tee: 'TE', flange: 'FL', elbow: 'EL', elbow45: 'E45', nipple: 'NI',
  cap: 'CAP', union: 'UN', flow: 'FI', gauge: 'PI', thermometer: 'TI', support: 'SUP', rack: 'RK',
  socket: 'SK',
};

/** 이름에서 짧은 태그만 (없으면 '') — `PUMP-101 원심펌프` → `PUMP-101` */
export function equipTag(e) {
  if (!e) return '';
  const label = typeLabel(e.type);
  let nm = String(e.name || '').trim();
  if (!nm || nm === label) return '';
  nm = nm.replace(/\s*[(\[（][^)\]）]*[)\]）]\s*$/g, '').trim();
  if (!nm || nm === label) return '';
  const m = nm.match(EQUIP_TAG_RE);
  if (m) return m[1].replace(/\s+/g, '-').toUpperCase();
  return nm.length > 10 ? `${nm.slice(0, 10)}…` : nm;
}

/** P&ID용 짧은 태그 — 이름에 태그가 없으면 종류별로 `GV-101` 처럼 번호를 매긴다 */
export function pidTagOf(e, seq) {
  const own = equipTag(e);
  if (own) return own;
  const pre = TYPE_TAG[e && e.type] || '';
  if (!pre) return '';
  const n = (seq && seq.get(e.type)) || 101;
  return `${pre}-${n}`;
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
function rotBasis(rotDeg) {
  const t = (rotDeg || 0) * Math.PI / 180;
  const c = Math.cos(t), s = Math.sin(t);
  // 로컬 X = (cos, -sin) · 로컬 Z = (sin, cos) — store.js rotYM 과 같은 규칙(3D와 동일 자세)
  return { ax: [c, -s], az: [s, c] };
}

// ── 장비 발자국 자세 (v107) ────────────────────────────────────────────────
// 3D(builders.js buildEquipment)와 노즐(store.js equipNozzles)은 **equipBasis()** 한 함수로 자세를 정한다.
// 2D 평면·P&ID도 같은 함수를 써야 좌·우 회전(yaw)·진행 방향(dir)·축 회전(roll)이 3D와 일치한다.
// (v106까지는 rot 만 봤기 때문에, yaw 로 돌린 펌프가 3D에서는 가로인데 P&ID에서는 세로로 그려졌다 —
//  2026-12-08 사용자 제보 `33999` P&ID ↔ `34001` 3D)
//  · 행 우선 3×3 · world = M · local → 로컬 X = (M[0], M[3], M[6]), 로컬 Z = (M[2], M[5], M[8])
//  · 위·아래(pitch)로 눕혀 수평 투영이 짧아지면 방향만 받고(길이 정규화), 유로가 세로면 로컬 Z로 각도를 잡는다.
//  · 투영이 완전히 사라지면(수직 자세) 예전처럼 rot 만 쓴다.
export function planBasisOf(e) {
  const fallback = () => rotBasis(e && e.rot);
  if (!e || typeof e !== 'object') return fallback();
  let M;
  try { M = equipBasis(e); } catch (err) { return fallback(); }
  if (!Array.isArray(M) || M.length < 9) return fallback();
  const ax = [M[0], M[6]];                 // 로컬 +X(몸통 길이·유로)가 향하는 (x, z)
  const az = [M[2], M[8]];                 // 로컬 +Z(앞·흡입)가 향하는 (x, z)
  const la = Math.hypot(ax[0], ax[1]);
  const lz = Math.hypot(az[0], az[1]);
  if (la < 1e-4 && lz < 1e-4) return fallback();
  let t = la >= 1e-4 ? Math.atan2(-ax[1], ax[0]) : Math.atan2(az[0], az[1]);
  let b = rotBasis((t * 180) / Math.PI);
  // 로컬 Z 투영이 반대를 보면(축 회전 roll 180 등) Z 쪽 각도로 다시 잡는다.
  if (lz >= 1e-4 && b.az[0] * az[0] + b.az[1] * az[1] < 0) {
    t = Math.atan2(az[0], az[1]);
    b = rotBasis((t * 180) / Math.PI);
  }
  return b;
}

function rectPts(cx, cy, w, h, rotDeg) {
  const { ax, az } = rotBasis(rotDeg);
  const hw = w / 2, hd = h / 2;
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
//  v104 — 등각(대각) 보기 두 가지를 더한다: 좌대각은 왼쪽 위에서, 우대각은 오른쪽 위에서 본 ISO.
export const PLAN_VIEWS = {
  top: { key: 'top', label: '평면', uAx: 'X', vAx: 'Z' },
  front: { key: 'front', label: '정면', uAx: 'X', vAx: 'EL' },
  side: { key: 'side', label: '측면', uAx: 'Z', vAx: 'EL' },
  'iso-l': { key: 'iso-l', label: '좌대각', uAx: 'X·Z', vAx: 'EL' },
  'iso-r': { key: 'iso-r', label: '우대각', uAx: 'X·Z', vAx: 'EL' },
};
export const isIsoView = (v) => v === 'iso-l' || v === 'iso-r';

// 등각 투영 — 화면 오른쪽 = (x − z), 화면 위 = 2y − (x + z). 좌대각은 좌우를 뒤집는다.
const ISO_U = Math.SQRT1_2;                 // 0.7071
const ISO_V = 1 / Math.sqrt(6);             // 0.4082
function isoProject(q, side) {
  return [((q.x - q.z) * ISO_U) * side, (q.x + q.z) * ISO_V - q.y * 2 * ISO_V];
}
export const normView = (v) => (PLAN_VIEWS[v] ? v : 'top');

/** 두 3D 점의 거리(m) — 2D 투영만 보고 엉뚱한 접합면에 붙이지 않도록 3D 로 먼저 견준다. */
function dist3(a, b) {
  if (!a || !b) return Infinity;
  return Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z);
}

/** 점(또는 벡터)을 2D 뷰 좌표로 투영한다. */
export function projectPoint(q, view) {
  if (view === 'front') return [q.x, -q.y];
  if (view === 'side') return [q.z, -q.y];
  if (view === 'iso-l') return isoProject(q, -1);
  if (view === 'iso-r') return isoProject(q, 1);
  return [q.x, q.z];
}

// ── CAD 글자 크기(m) — 화면에서는 6.5~11px 로 한 번 더 제한한다(twod.paintPrim) ──
// v104 — 도면에는 **기호와 길이 치수만** 남긴다(사용자 지시: "밸브 펌프 탱크 등등 글자 다 빼").
//  장비·밸브 이름, 영문/한글 태그, 크기 문자열은 2D·P&ID 어디에도 쓰지 않는다.
const SHOW_TAGS = false;

const T_DIM = 0.09;     // 치수 숫자 (v132: 현장 인쇄 가독성)
const T_TAG = 0.095;    // 관경·서비스 이름
const T_ELEV = 0.072;   // EL / BOP
const T_SMALL = 0.068;  // 라이저·깊이 표시

// ── v158 — 2D 도면 개선 1~4번 (제미나이 초안 + 뮤즈 검토) ─────────────────────
// ② 깊이 방향 배관 치수 차단 — 배관 방향과 투영 평면의 각도가 75° 이상(투영 길이 < 실제 길이 26%)이면
//   정면·측면 직교 뷰에서 선형 치수선을 만들지 않고 `깊이 L=...` 지시 주석으로 대신한다.
const DEPTH_BLOCK_RATIO = Math.cos((75 * Math.PI) / 180);   // 0.2588 — 투영 길이 / 실제 길이
const isDepthBlockedView = (view) => view === 'front' || view === 'side';
const depthViewRatio = (r) => (r && r.L3 > 0.05 && r.L >= 0 ? r.L / r.L3 : 1);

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

/** v144 — 치수 한 벌(치수선·보조선·화살촉·숫자)에 같은 dimId 와 화면 길이(dimLen, m)를 붙인다.
 *  twod.js 화면 렌더가 배율(px/m)과 dimLen 으로 "긴 치수부터 확대할수록 나타나게" 거르는 데 쓴다. */
function nextDimMeta(sh, lenM) {
  sh.dimSeq = (sh.dimSeq || 0) + 1;
  return { dimId: sh.dimSeq, dimLen: lenM };
}

/** 채운 화살촉 — tip 에서 dir(안쪽) 방향으로 size 만큼 */
function dimArrow(sh, tip, dir, size, sel, meta) {
  const L = Math.hypot(dir[0], dir[1]) || 1;
  const ux = dir[0] / L, uy = dir[1] / L;
  const bx = tip[0] + ux * size, by = tip[1] + uy * size;
  const hw = size * 0.3;
  sh.f(LAYERS.DIM, [tip, [bx - uy * hw, by + ux * hw], [bx + uy * hw, by - ux * hw]], { sel, ...(meta || {}) });
}

// ── v158 — 대각(좌·우대각) 뷰 보조선 3D 주축 정렬 + 끝눈금 이등분 틱 (뮤즈 검토 3번 · 문서 4번) ──
/** 2D 단위벡터 */
function isoUnit2(q) {
  const l = Math.hypot(q[0], q[1]);
  return l > 1e-6 ? [q[0] / l, q[1] / l] : null;
}
/** 보조선 후보: 배관의 3D 직교 주축(1순위·2순위)의 2D 투영 단위벡터 — 치수선과 20° 미만은 뺀다 */
function isoExtensionCands(axis3, view, u) {
  if (!axis3) return null;
  const lav = Math.hypot(axis3.x, axis3.y, axis3.z);
  if (!(lav > 1e-6)) return null;
  const ax = Math.abs(axis3.x) / lav, ay = Math.abs(axis3.y) / lav, az = Math.abs(axis3.z) / lav;
  const m = Math.max(ax, ay, az);
  const dom = m < 0.92 ? null : (ax === m ? 'x' : ay === m ? 'y' : 'z');   // 직교 주축 배관만(방향 벡터 정규화 후)
  if (!dom) return null;
  const PX = isoUnit2(projectPoint({ x: 1, y: 0, z: 0 }, view));
  const PY = isoUnit2(projectPoint({ x: 0, y: 1, z: 0 }, view));
  const PZ = isoUnit2(projectPoint({ x: 0, y: 0, z: 1 }, view));
  // 문서 4-1 표 — X축 배관: Y축 투영(1순위)·Z축(2순위) / Y축(수직): X축·Z축 / Z축: X축·Y축
  const order = dom === 'x' ? [PY, PZ] : dom === 'y' ? [PX, PZ] : [PX, PY];
  const out = [];
  order.forEach((e) => {
    if (!e) return;
    if (Math.abs(u[0] * e[1] - u[1] * e[0]) < 0.35) return;              // 사잇각 20° 미만 — 납작
    if (!out.some((q) => Math.abs(q[0] * e[0] + q[1] * e[1]) > 0.97)) out.push(e);
  });
  return out.length ? out : null;
}
/** 보조선 방향 선택 — ±e1·±e2 네 방향 중 다른 배관과 덜 부딪히고(외곽·위쪽 가점) 가까운 오프셋부터 */
function dimPlaceIso(a, b, u, cands, others) {
  let best = null;
  for (const e of cands) {
    for (const s of [1, -1]) {
      const n = [e[0] * s, e[1] * s];
      if (Math.abs(u[0] * n[1] - u[1] * n[0]) < 0.35) continue;
      for (const off of [0.15, 0.27, 0.39]) {
        const a2 = [a[0] + n[0] * off, a[1] + n[1] * off];
        const b2 = [b[0] + n[0] * off, b[1] + n[1] * off];
        let hits = 0;
        for (const o of others) if (dSegSeg(a2, b2, o[0], o[1]) < 0.05) hits += 1;
        const score = hits * 100 + off * 10 - (n[1] < -0.2 ? 0.5 : 0) - (n[0] < -0.2 ? 0.2 : 0);
        if (!best || score < best.score) best = { n, off, score, iso: true };
        if (hits === 0 && off === 0.15) return { n, off, iso: true };
      }
    }
  }
  return best;
}
/** 끝눈금 이등분 사선 틱 방향 — norm(u+e)·norm(u−e) 중 치수선 u 와의 각도가 45~90°에 더 가까운 쪽 */
function isoBisectorTick(u, e) {
  const t1 = isoUnit2([u[0] + e[0], u[1] + e[1]]);
  const t2 = isoUnit2([u[0] - e[0], u[1] - e[1]]);
  if (!t1) return t2 || [-u[1], u[0]];
  if (!t2) return t1;
  const d1 = Math.abs(t1[0] * u[0] + t1[1] * u[1]);
  const d2 = Math.abs(t2[0] * u[0] + t2[1] * u[1]);
  return d1 <= d2 ? t1 : t2;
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
  // v158 — 대각 뷰: 보조선을 화면 직교가 아니라 3D 주축의 투영 벡터(e)를 따라 뽑는다(뮤즈 검토 3번).
  const isoCands = (o.view === 'iso-l' || o.view === 'iso-r') ? isoExtensionCands(o.axis3, o.view, [ux, uy]) : null;
  let place = null;
  if (o.n) place = { n: o.n, off: o.off || 0.15 };
  else if (isoCands) place = dimPlaceIso(a, b, [ux, uy], isoCands, o.others || []);
  if (!place) place = dimPlace(a, b, o.others || []);
  if (o.offMin && place.off < o.offMin) place = { n: place.n, off: o.offMin };
  const n = place.n, off = place.off;
  const isoAxis = !!(isoCands && place && place.iso);
  const gap = 0.022;
  const a1 = [a[0] + n[0] * gap, a[1] + n[1] * gap];
  const b1 = [b[0] + n[0] * gap, b[1] + n[1] * gap];
  const a2 = [a[0] + n[0] * off, a[1] + n[1] * off];
  const b2 = [b[0] + n[0] * off, b[1] + n[1] * off];
  const ext = 0.032;
  const dg = nextDimMeta(sh, L);              // v144 — 줌 연동 표시용 메타(치수 한 벌 공통)
  sh.l(LAYERS.DIM, a1, [a2[0] + n[0] * ext, a2[1] + n[1] * ext], { thin: true, sel: o.sel, ...dg });
  sh.l(LAYERS.DIM, b1, [b2[0] + n[0] * ext, b2[1] + n[1] * ext], { thin: true, sel: o.sel, ...dg });
  sh.l(LAYERS.DIM, a2, b2, { sel: o.sel, ...dg });
  if (isoAxis) {
    // v158 — 끝눈금: 화살촉 대신 치수선 u·보조선 e 의 이등분 사선 틱(길이 0.08~0.12m · 살짝 굵게)
    const bis = isoBisectorTick([ux, uy], n);
    const half = Math.min(0.06, Math.max(0.04, L * 0.12));
    [a2, b2].forEach((q) => {
      sh.l(LAYERS.DIM, [q[0] - bis[0] * half, q[1] - bis[1] * half],
        [q[0] + bis[0] * half, q[1] + bis[1] * half], { thick: 1, sel: o.sel, ...dg });
    });
  } else {
    const as = Math.min(0.045, L * 0.16);
    dimArrow(sh, a2, [ux, uy], as, o.sel, dg);
    dimArrow(sh, b2, [-ux, -uy], as, o.sel, dg);
  }
  const txt = String(o.text == null ? fmtInt(L * 1000) : o.text);
  const h = o.h || T_DIM;
  if (!txt) return;
  const tw = approxTextW(txt, h);
  const rot = 0; // v132: 치수 숫자는 어느 보기에서도 수평 고정 — 대각·수직 치수 가독성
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
  // v1.0.21 — 치수 숫자는 어느 뷰에서도 **반드시** 그린다. 겹치면 법선(n) 방향으로
  //  조금씩 비켜 보고, 그래도 자리가 없으면 원래 자리에 그대로 쓴다(치수선만 남고 숫자가
  //  빠지는 일이 없게 — 사용자 `34126`).
  const wrote = putText(sh, occ, LAYERS.DIM, p, txt, h, {
    al: 'c', rot, sel: o.sel, ...dg,
    cands: [
      [0, 0],
      [n[0] * h * 1.1, n[1] * h * 1.1], [-n[0] * h * 1.1, -n[1] * h * 1.1],
      [n[0] * h * 2.0, n[1] * h * 2.0], [-n[0] * h * 2.0, -n[1] * h * 2.0],
      [ux * tw * 0.6, uy * tw * 0.6], [-ux * tw * 0.6, -uy * tw * 0.6],
    ],
  });
  if (!wrote) sh.t(LAYERS.DIM, p, txt, h, { al: 'c', rot, sel: o.sel, ...dg });
  // 치수선 자리도 글자 금지 구역으로 — 다른 라벨이 치수선을 가로지르지 않게
  //  · v1.0.21 — 대각(좌·우대각) 뷰의 치수선은 축 정렬 사각형(AABB)이 화면을 넓게 덮어
  //    뒤에 그리는 다른 치수의 숫자가 통째로 생략됐다(사용자 `34126`).
  //    대각선이면 선을 따라 작은 상자만 찍는다.
  const diagonal = Math.abs(ux) > 0.1 && Math.abs(uy) > 0.1;
  if (diagonal) {
    const nSeg = Math.max(1, Math.ceil(L / 0.25));
    for (let i = 1; i < nSeg; i += 1) {
      const t = i / nSeg;
      const q = [a2[0] + (b2[0] - a2[0]) * t, a2[1] + (b2[1] - a2[1]) * t];
      occ.add({ x0: q[0] - 0.016, y0: q[1] - 0.016, x1: q[0] + 0.016, y1: q[1] + 0.016, w: 0.032, h: 0.032 });
    }
  } else {
    occ.add({
      x0: Math.min(a2[0], b2[0]) - 0.012, y0: Math.min(a2[1], b2[1]) - 0.012,
      x1: Math.max(a2[0], b2[0]) + 0.012, y1: Math.max(a2[1], b2[1]) + 0.012, w: 0, h: 0,
    });
  }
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
 * v158 — 깊이 방향 배관 길이 지시 주석 `깊이 L=1,200` (뮤즈 검토 2번).
 *  정면·측면 직교 뷰에서 투영 평면과의 각도가 75° 이상(투영 길이 < 실제 길이 26%)인 배관은
 *  화면에서 접힌 선이 되므로 선형 치수선(양끝 화살촉 막대)을 긋지 않고,
 *  점선 지시선 + `깊이 L=...` 글자로 대신한다 — 깊이 값임을 글자로 바로 읽게.
 */
function depthLeaderNote(sh, occ, c, r, sel, view) {
  const L3 = r && r.L3 ? r.L3 : 0;
  const mm = Math.round(L3 * 1000);
  if (!(mm >= 120)) return false;
  const txt = `깊이 L=${fmtInt(mm)}`;
  const h = T_DIM;
  const tw = approxTextW(txt, h);
  const dg = nextDimMeta(sh, Math.max(0.30, tw + 0.12));   // 줌 연동 — 화면에서 멀면 다른 치수처럼 보류
  const cands = [
    [0.24, -0.14, 'l'], [-0.24, -0.14, 'r'], [0.24, 0.20, 'l'], [-0.24, 0.20, 'r'],
    [0.38, -0.30, 'l'], [-0.38, -0.30, 'r'], [0.38, 0.30, 'l'], [-0.38, 0.30, 'r'],
    [0.52, 0.02, 'l'], [-0.52, 0.02, 'r'], [0.62, -0.2, 'l'], [-0.62, -0.2, 'r'],
    [0.62, 0.24, 'l'], [-0.62, 0.24, 'r'], [0.86, -0.3, 'l'], [-0.86, -0.3, 'r'],
    [0.86, 0.3, 'l'], [-0.86, 0.3, 'r'], [1.1, 0, 'l'], [-1.1, 0, 'r'],
  ];
  const drawAt = (ax, ay, al) => {
    const ey = ay - h * 0.30;
    sh.l(LAYERS.DIM, c, [ax, ey], { thin: true, sel, dash: [0.035, 0.03], ...dg });
    sh.c(LAYERS.DIM, c, 0.013, { thin: true, sel, ...dg });
    sh.t(LAYERS.DIM, [ax, ay], txt, h, { al, sel, ...dg });
  };
  for (const [dx, dy, al] of cands) {
    const ax = c[0] + dx, ay = c[1] + dy;
    const tb = textBox([ax, ay], txt, h, { al });
    const box = { x0: tb.x0 - 0.02, y0: tb.y0 - 0.02, x1: tb.x1 + 0.02, y1: tb.y1 + 0.02, w: tb.w, h: tb.h };
    if (occ.hit(box)) continue;
    drawAt(ax, ay, al);
    occ.add(box);
    return true;
  }
  drawAt(c[0] + cands[0][0], c[1] + cands[0][1], cands[0][2]);
  return true;
}

/** v158 — 펌프 흡입·토출(S/D) 표기 (뮤즈 검토 4번 · 문서 3-3) — 노즐 끝 바깥에 작은 글자 */
function nozzleSDMarks(sh, occ, e, view, sel) {
  let nz = [];
  try { nz = equipNozzles(e) || []; } catch (err) { nz = []; }
  nz.forEach((n) => {
    if (!n || !n.tip) return;
    if (n.dir !== 'in' && n.dir !== 'out') return;
    const t = projectPoint(n.tip, view);
    const b = projectPoint(n.base || n.tip, view);
    if (!Number.isFinite(t[0]) || !Number.isFinite(t[1])) return;
    const dx = t[0] - b[0], dy = t[1] - b[1];
    const l = Math.hypot(dx, dy);
    const ch = n.dir === 'in' ? 'S' : 'D';
    const hh = 0.075;
    const p0 = l > 0.02 ? [t[0] + (dx / l) * 0.085, t[1] + (dy / l) * 0.085] : [t[0] + 0.085, t[1] - 0.085];
    const cands = [[0, 0], [0, -hh * 1.6], [0, hh * 1.6], [hh * 1.5, 0], [-hh * 1.5, 0],
      [hh * 1.5, -hh * 1.6], [-hh * 1.5, -hh * 1.6], [hh * 1.5, hh * 1.6], [-hh * 1.5, hh * 1.6]];
    const wrote = putText(sh, occ, LAYERS.TEXT, p0, ch, hh, { al: 'c', sel, cands });
    if (!wrote) sh.t(LAYERS.TEXT, p0, ch, hh, { al: 'c', sel });
  });
}

/**
 * v136 — 이 보기에서 깊이(화면 밖) 방향으로만 가는 배관 구간의 길이 치수.
 *  정면(FRONT)에서 Z 방향·측면(SIDE)에서 X 방향·평면(TOP)에서 높이(Y) 방향 배관은 한 점으로 접혀
 *  끊김 표시(또는 라이저 원)만 남는다. 그래서 정면에서 `500` 이, 측면에서 `1,000` 이 그 보기에서만
 *  빠지고 다른 보기와 달리 치수가 일관되게 보이지 않았다(뮤즈 v135 재검증).
 *  90° 방향을 바꾸지 않고 접힌 배관의 실제 3D 길이를 다른 치수와 같은 DIM 레이어 숫자로 적고,
 *  깊이 축(X·Z·↑)을 작게 옆에 붙인다.
 * v137 — 뮤즈 v136 재검증: "측면은 치수선 없이 라벨만 도면 위쪽에 떠 보였다" → 다른 치수와 같은
 *  **치수선**(양 끝 화살촉 · 보조 틱 · 위에 숫자) 막대를 끊김 표시 옆에 두고, 끊김 표시에서
 *  막대까지 얇은 지시선으로 잇는다. 자리는 겹치지 않는 가까운 곳부터 고른다.
 */
function collapsedPipeDim(sh, occ, c, a3, b3, sel, opt) {
  if (!a3 || !b3) return false;
  const o = opt || {};
  const L3 = Math.hypot(b3.x - a3.x, b3.y - a3.y, b3.z - a3.z);
  const mm = Math.round(L3 * 1000);
  if (!(mm >= 120)) return false;              // v132: 120mm 미만 스텁만 생략
  const v = normView(o.view);
  // v158 — 정면·측면의 깊이 방향(각도 75° 이상 · 투영 길이 < 실제 길이 26%)은 선형 치수선 대신
  //  `깊이 L=...` 지시 주석으로(뮤즈 검토 2번). 평면의 수직 라이저(↑)는 예전 막대 그대로.
  if (isDepthBlockedView(v)) return depthLeaderNote(sh, occ, c, { L3, L: 0 }, sel, v);
  const axTxt = v === 'front' ? 'Z' : v === 'side' ? 'X' : '↑';
  const txt = fmtInt(mm);
  const h = T_DIM;
  const axH = 0.076;                             // v140 — 축 글자를 숫자에 가깝게 키워 `Z 500`처럼 축을 먼저 읽게
  const tw = approxTextW(txt, h);
  const aw = approxTextW(axTxt, axH);
  const labelW = aw + 0.035 + tw;
  const bw = Math.max(0.36, labelW + 0.20);      // 치수선 막대 길이(m)
  const as = Math.min(0.045, bw * 0.14);          // 화살촉 크기
  // 치수선 막대 중심(c 기준 dx, dy) 후보 — 가까운 곳부터. dy < 0 은 화면 위쪽.
  // v140 — 같은 높이 좌우(도면 옆 빈 자리) 후보를 더 두고, 바닥선 띠에 걸리는 자리는 건너뛴다.
  const cands = [
    [0, 0.32], [0.42, 0], [-0.42, 0], [0, -0.30],
    [0.42, 0.32], [-0.42, 0.32], [0.42, -0.30], [-0.42, -0.30],
    [0.62, 0], [-0.62, 0], [0.95, 0], [-0.95, 0],
    [0, 0.60], [0, -0.58],
    [0.62, 0.56], [-0.62, 0.56], [0.62, -0.52], [-0.62, -0.52],
    [0, 0.86], [0, -0.84], [0.92, 0], [-0.92, 0],
    [0.92, 0.5], [-0.92, 0.5], [0.92, -0.5], [-0.92, -0.5],
    [1.2, 0.3], [-1.2, 0.3], [1.2, -0.3], [-1.2, -0.3],
  ];
  const floorView = (v === 'front' || v === 'side');   // 바닥선(v=0)이 있는 입면 보기
  const dg = nextDimMeta(sh, bw);            // v144 — 접힘 치수 막대 한 벌(줌 연동: 막대 화면 길이 = bw×배율)
  const drawAt = (cx, cy) => {
    const half = bw / 2;
    // ① 치수선(가로 막대) + 양 끝 화살촉 + 보조 틱 — 다른 치수선(dimLine)과 같은 모양
    sh.l(LAYERS.DIM, [cx - half, cy], [cx + half, cy], { sel, ...dg });
    dimArrow(sh, [cx - half, cy], [1, 0], as, sel, dg);
    dimArrow(sh, [cx + half, cy], [-1, 0], as, sel, dg);
    sh.l(LAYERS.DIM, [cx - half, cy - 0.042], [cx - half, cy + 0.042], { thin: true, sel, ...dg });
    sh.l(LAYERS.DIM, [cx + half, cy - 0.042], [cx + half, cy + 0.042], { thin: true, sel, ...dg });
    // ② 끊김 표시 → 막대(가까운 자리) 지시선 + 기준점 동그라미 (v140 — 점선 지시선: 보기 밖 깊이 치수임을 표시)
    const ex = Math.max(cx - half, Math.min(cx + half, c[0]));
    const near = [ex, cy];
    sh.l(LAYERS.DIM, [c[0], c[1]], near, { thin: true, sel, dash: [0.035, 0.03], ...dg });
    sh.c(LAYERS.DIM, [c[0], c[1]], 0.013, { thin: true, sel, ...dg });
    // ③ 축 글자 + 숫자 — v140: `Z 500` · `X 1,000` 처럼 축을 먼저 적어 가로 길이 치수와 헷갈리지 않게
    const x0 = cx - labelW / 2;
    sh.t(LAYERS.DIM, [x0, cy - 0.035], axTxt, axH, { al: 'l', sel, ...dg });
    sh.t(LAYERS.DIM, [x0 + aw + 0.035, cy - 0.035], txt, h, { al: 'l', sel, ...dg });
  };
  const boxAt = (cx, cy) => ({
    x0: cx - bw / 2 - 0.02, x1: cx + bw / 2 + 0.02,
    y0: cy - h - 0.075, y1: cy + 0.055, w: bw + 0.04, h: h + 0.13,
  });
  for (const [dx, dy] of cands) {
    const cx = c[0] + dx, cy = c[1] + dy;
    const box = boxAt(cx, cy);
    if (occ.hit(box)) continue;
    // v140 — 입면(정면·측면)의 바닥선(FL 0) 띠 위에는 놓지 않는다 — 예전에는 500 Z · 1,000 X 막대가
    //  바닥선·펌프 받침에 걸려 가로 치수처럼 보였다.
    if (floorView && box.y0 - 0.02 < 0.075 && box.y1 + 0.02 > -0.075) continue;
    drawAt(cx, cy);
    occ.add(box);
    return true;
  }
  // 자리가 없어도 치수 숫자는 빠뜨리지 않는다
  drawAt(c[0] + cands[0][0], c[1] + cands[0][1]);
  return true;
}

/** v140 — 접힘 치수는 바툼쪽 치수선·숫자를 다 그린 뒤에 그려 자리를 피한다(옵에 대기열이 있으면 모아 둔다). */
function pushCollapsedDim(o, sh, occ, c, a3, b3, sel, view) {
  if (o && Array.isArray(o.collapseQ)) { o.collapseQ.push({ c, a3, b3, sel, view }); return; }
  collapsedPipeDim(sh, occ, c, a3, b3, sel, { view });
}

/**
 * 2D 평면 · 정면 · 측면 도면.
 * @param state  store.js 상태
 * @param opt    { dimAll:boolean, selId:string, view:'top'|'front'|'side' }
 * @returns { prims, items, bounds, mode:'plan', view }
 */
export function buildPlan(state, opt) {
  const o = Object.assign({}, opt || {});
  o.collapseQ = [];                              // v140 — 접힘 치수는 바툼 치수선을 그린 뒤에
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
    return { pipe, pts3, pts, p3: pts3, segs };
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
    if (view === 'top') {
      occ.add({
        x0: c[0] - sx / 2, y0: c[1] - sy / 2, x1: c[0] + sx / 2, y1: c[1] + sy / 2,
        w: sx, h: sy,
      });
      return;
    }
    // v137 — 정면·측면 입면은 바닥(c[1])에서 위로 sy 만큼 솟는다 — 예전처럼 c 중심으로 잡으면
    //  위쪽 반(펌프 원호·모터)이 빈 곳으로, 바닥 아래가 장비로 잘못 잡혀 치수·라벨이 펌프 위에 얹혔다.
    let y0 = c[1] - sy;
    let x0 = c[0] - sx / 2, x1 = c[0] + sx / 2;
    if (e.type === 'pump' || e.type === 'vpump' || e.type === 'mpump') {
      // 원심펌프 입면의 동그란 케이싱(planBody)도 피한다 — 치수선이 펌프 원을 가로지르지 않게
      const rc = Math.max(0.06, Math.min((sx / 2) * 0.72, sy * 0.34));
      const cyc = c[1] - sy * 0.55;
      y0 = Math.min(y0, cyc - rc);
      x0 = Math.min(x0, c[0] - rc); x1 = Math.max(x1, c[0] + rc);
    }
    occ.add({ x0, y0, x1, y1: c[1], w: x1 - x0, h: c[1] - y0 });
  });

  // v136 — 정면·측면에서 깊이 방향으로 겹쳐 접히는 부속 단면 기호를 펼칠 자리
  const secOff = sectionStackOffsets(eqs, view);
  // 펼친 단면 기호 자리도 글자 금지 구역으로 — 치수 숫자가 기호 위에 얹히지 않게
  secOff.forEach((so, id) => {
    const e = eqs.find((q) => q && q.id === id);
    if (!e) return;
    const r = Math.max(0.03, odOf(e.bore1 || e.bore || '100A') / 2) * 1.12;   // v137 — 가리기 판 줄어든 만큼
    const cx = so.anchor[0] + so.dx, cy = so.anchor[1] + so.dy;
    occ.add({ x0: cx - r, y0: cy - r, x1: cx + r, y1: cy + r, w: 2 * r, h: 2 * r });
  });
  eqs.forEach((e) => {
    if (!e) return;
    const sel = e.id === o.selId;
    if (isFittingType(e.type)) planFitting(sh, occ, e, sel, view, allSegs, { secOff });
    else planBody(sh, occ, e, sel, view);
    sh.item({
      kind: 'equipment', id: e.id,
      p: P(e),
      r: Math.max(0.16, Math.hypot((e.w || 0.3) / 2, (e.d || 0.3) / 2)),
    });
  });

  // v158 — 측면 입면 장비 태그(P-101 · T-101 · E-101 …) + 흡입/토출(S/D) + 펌프 원호 끊김 보정 (뮤즈 검토 4번 · 문서 3-3)
  if (view === 'side') {
    const tagSeqPl = new Map();
    eqs.forEach((e) => {
      if (!e || isFittingType(e.type) || e.type === 'support' || e.type === 'rack') return;
      tagSeqPl.set(e.type, (tagSeqPl.get(e.type) || 100) + 1);
      const tag = pidTagOf(e, tagSeqPl);
      if (!tag) return;
      const c0 = projectPoint(e, view);
      const sx = Math.min(Math.max(e.d || 0.4, 0.25), 3.6);
      const hh = PID_TAG_H;
      const p0 = [c0[0] + sx / 2 + 0.06, c0[1] - 0.02];
      const cands = [
        [0, 0], [0, -hh * 1.7], [0, hh * 1.7], [0, -hh * 3.4], [0, hh * 3.4],
        [hh * 1.4, 0], [-hh * 1.4, 0], [hh * 3.2, -hh * 1.7], [hh * 3.2, hh * 1.7],
        [0, -hh * 5.1], [0, hh * 5.1],
      ];
      const wrote = putText(sh, occ, LAYERS.TEXT, p0, tag, hh, { al: 'l', sel: e.id === o.selId, cands });
      if (!wrote) sh.t(LAYERS.TEXT, p0, tag, hh, { al: 'l', sel: e.id === o.selId });
    });
  }
  if (view === 'front' || view === 'side') {
    // 펌프 케이싱 원호 — 뒤에 그린 단면 기호의 가리기 판(MASK)이 원호를 끊지 않도록 장비 뒤에 한 번 더 긋는다
    eqs.forEach((e) => {
      if (!e || isFittingType(e.type)) return;
      if (!(e.type === 'pump' || e.type === 'vpump' || e.type === 'mpump')) return;
      const sx = Math.min(Math.max(view === 'side' ? (e.d || 0.4) : (e.w || 0.4), 0.25), 3.6);
      const sy = Math.min(Math.max(e.h || 0.4, 0.25), 4.2);
      const c0 = projectPoint(e, view);
      const rc = Math.max(0.06, Math.min((sx / 2) * 0.72, sy * 0.34));
      sh.c(LAYERS.EQUIP, [c0[0], c0[1] - sy * 0.55], rc, { sel: e.id === o.selId });
    });
  }
  if (view === 'side') {
    eqs.forEach((e) => {
      if (!e || !(e.type === 'pump' || e.type === 'vpump' || e.type === 'mpump')) return;
      nozzleSDMarks(sh, occ, e, view, e.id === o.selId);
    });
  }

  // ── 배관 ───────────────────────────────────────────────────────────────
  // v108 — 부속 접합면·노즐 자리를 모아 둔다(배관 끝 틈 메우기용)
  const gapTargets = [];
  eqs.forEach((e) => {
    if (!e) return;
    try {
      const list = isFittingType(e.type) ? (equipConnectFaces(e) || []) : (equipNozzles(e) || []);
      list.forEach((f) => {
        const tip = f && (f.tip || f.p);
        if (tip) gapTargets.push({ p: projectPoint(tip, view), p3: tip, e, nid: f && f.nid });
      });
    } catch (err) { /* 무시 */ }
  });
  // v1.0.21 — 엘보 접합면(2D) — 배관 끝을 여기에 맞춰 자른다
  const facesEl = elbowFaces2D(eqs, view);
  const blockers2D = fittingFaces2D(eqs, view);
  lines.forEach((ln, idx) => {
    const sel = ln.pipe.id === o.selId;
    const drawn = planPipe(sh, occ, ln, idx, sel, o, elevSeen, allSegs, view, gapTargets, facesEl, blockers2D);
    sh.item({ kind: 'pipe', id: ln.pipe.id, pts: drawn || ln.pts });
  });

  // ④′ 치수선 — 일직선으로 이어진 배관(같은 배관의 연속 구간·다른 배관의 맞대기)은
  //   **총 기장 1개**만 (사용자 2026-12-09: "두개합쳐서 일직선이면 총 기장만 나와야지").
  const depthQ = [];
  if (o.dimAll || o.selId) {
    pipeDimRuns(lines, eqs, view).forEach((r) => {
      const sel = !!o.selId && r.pids.includes(o.selId);
      if (!(o.dimAll || sel)) return;
      if ((r.L3 || r.L) < 0.12) return;        // v132: 500 구간도 치수 (120mm 미만 스텁만 제외)
      // v158 — 깊이 방향(각도 75° 이상 · 투영 길이 < 실제 길이 26%)은 직교 뷰에서 선형 치수선 대신 `깊이 L=` 지시 주석
      if (isDepthBlockedView(view) && depthViewRatio(r) < DEPTH_BLOCK_RATIO) {
        depthQ.push({ c: [(r.a[0] + r.b[0]) / 2, (r.a[1] + r.b[1]) / 2], r, sel });
        return;
      }
      const others = allSegs.filter((sg) => Math.hypot(sg[0][0] - r.a[0], sg[0][1] - r.a[1]) > 0.002
        || Math.hypot(sg[1][0] - r.b[0], sg[1][1] - r.b[1]) > 0.002);
      const d3 = (r.a3 && r.b3) ? { x: r.b3.x - r.a3.x, y: r.b3.y - r.a3.y, z: r.b3.z - r.a3.z } : null;
      dimLine(sh, occ, r.a, r.b, { others, sel, text: fmtInt((r.L3 || r.L) * 1000), view, axis3: d3 });
    });
  }
  depthQ.forEach((q) => depthLeaderNote(sh, occ, q.c, q.r, q.sel, view));
  // v140 — 접힘(깊이 방향) 치수 막대는 바툼 치수선·숫자 자리를 피해 이제 막대를 놓는다.
  o.collapseQ.forEach((q) => collapsedPipeDim(sh, occ, q.c, q.a3, q.b3, q.sel, { view: q.view }));

  return { prims: sh.prims, items: sh.items, bounds: sh.bounds(), mode: 'plan', view };
}

/**
 * 2D 배관 끝 틈 메우기 (v108) — 접합면·노즐에서 12cm 안에 떨어진 배관 끝을 **이중선**으로 잇는다.
 *  · AI 배치·손으로 옮긴 배관은 끝점이 접합면에서 몇 cm 어긋나기 쉽다 — 평면에서는 바로 배관이 끊겨 보인다.
 *  · 배관이 뻻어 온 방향(마지막 구간)과 같은 쪽에 있는 접합면만 잇는다(엉뚱한 선 금지).
 */
function planCloseGaps(sh, pts, rw, targets, sel, p3) {
  if (!targets || !targets.length || !pts || pts.length < 2) return;
  const ends = [[0, 1], [pts.length - 1, pts.length - 2]];
  ends.forEach(([i, j]) => {
    const q = pts[i], r = pts[j];
    const end3 = p3 && p3[i] ? p3[i] : null;
    if (!q || !r) return;
    const dx = q[0] - r[0], dy = q[1] - r[1];
    const L = Math.hypot(dx, dy);
    if (L < 0.02) return;
    const ux = dx / L, uy = dy / L;
    // v1.0.22 — 배관 끝이 이미 어떤 부속의 면에 앉아 있으면 그 부속의 **다른 면**으로는 잇지 않는다
    //  (레듀샤 몸통을 관경 이중선이 관통해 기호 위에 엉뚱한 선이 생기던 원인 — 사용자 `34137`)
    const mated = new Set();
    targets.forEach((o) => {
      if (o && o.e && Math.hypot(o.p[0] - q[0], o.p[1] - q[1]) <= 0.006) mated.add(o.e);
    });
    let best = null;
    targets.forEach((o) => {
      const t = o.p;
      if (o.e && mated.has(o.e)) return;
      const d = Math.hypot(t[0] - q[0], t[1] - q[1]);
      if (d < 0.004 || d > 0.12) return;
      // v122 — 3D 로 멀리 떨어진 노즐·접합면으로는 잇지 않는다(다른 높이 배관을 이어 버린다)
      if (end3 && o.p3 && dist3(end3, o.p3) > 0.12) return;
      const dot = ((t[0] - q[0]) * ux + (t[1] - q[1]) * uy) / d;
      if (dot < 0.55) return;
      if (!best || d < best.d) best = { d, t };
    });
    if (!best) return;
    pipeWalls(sh, q, best.t, rw, sel);
    sh.l(LAYERS.PIPE_C, q, best.t, { lt: 'center', dash: [0.30, 0.06, 0.06, 0.06], sel, thin: true });
  });
}

/**
 * v1.0.21 — 배관 끝을 엘보 접합면으로 정확히 자르거나 맞춘다(2D 그리기용).
 *  · 배관 끝이 엘보 **속으로 들어가 있거나**(직관이 엘보를 뚫고 지나감) 몇 cm 떨어져 있으면,
 *    배관 방향과 같은 쪽에 있는 엘보 접합면(`f.tip`)으로 끝점을 옮긴다.
 *    → 배관 이중선·중심선이 엘보 호 끝점과 정확히 만난다(사용자 `34116`·`34118`).
 *  · 모델(점 좌표)은 건드리지 않는다 — 도면에 그리는 자리만 다듬는다.
 * @param pts    투영된 배관 점 목록
 * @param faces  [{ p:[x,y], a:[ux,uy] }] 엘보 접합면과 그 면의 법선(2D)
 */
function segDist2D(p, s0, s1) {
  const dx = s1[0] - s0[0], dy = s1[1] - s0[1];
  const L2 = dx * dx + dy * dy;
  let t = L2 > 1e-12 ? ((p[0] - s0[0]) * dx + (p[1] - s0[1]) * dy) / L2 : 0;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(p[0] - (s0[0] + dx * t), p[1] - (s0[1] + dy * t));
}

/** 두 선분이 (끝점이 아니라) 가운데에서 서로 교차하는가 — 벽선 자기 교차(꼬임) 검출용 (v1.0.23) */
function segmentsCross2D(a0, a1, b0, b1) {
  const cr = (o, p, q) => (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0]);
  const d1 = cr(b0, b1, a0), d2 = cr(b0, b1, a1);
  const d3 = cr(a0, a1, b0), d4 = cr(a0, a1, b1);
  const eps = 1e-12;
  if (Math.abs(d1) <= eps || Math.abs(d2) <= eps || Math.abs(d3) <= eps || Math.abs(d4) <= eps) return false;
  return ((d1 > 0) !== (d2 > 0)) && ((d3 > 0) !== (d4 > 0));
}

function trimPipeEndsToFaces(pts, faces, blockers, opt) {
  const o = opt || {};
  if (!faces || !faces.length || !pts || pts.length < 2) return pts;
  const p3 = o.p3 || null;                 // v122 — 배관 점의 3D 좌표(정본)
  const bPts = (blockers && blockers.pts) || [];
  const bSpans = (blockers && blockers.spans) || [];
  const out = pts.map((q) => [q[0], q[1]]);
  const ends = [[0, 1], [out.length - 1, out.length - 2]];
  ends.forEach(([i, j]) => {
    const q = out[i], r = out[j];
    if (!q || !r) return;
    const dx = q[0] - r[0], dy = q[1] - r[1];
    const L = Math.hypot(dx, dy);
    if (L < 0.02) return;
    const ux = dx / L, uy = dy / L;
    // 배관 끝이 **다른 부속 몸통 안**(레듀샤·밸브 등 두 접합면 사이)에 있으면 그대로 둔다
    //  — 엘보 면까지 끌어당기면 레듀샤를 뚫고 지나간다(사용자 2026-12-09 캡처).
    if (bSpans.some((sp) => segDist2D(q, sp[0], sp[1]) < 0.012)) return;
    const end3 = p3 && p3[i] ? p3[i] : null;
    let best = null;
    // v1.0.23 (사용자 `34146`) — 가까운 면을 고를 때 **배관 축 방향 거리**를 기준으로 한다.
    //  예전에는 '0.5mm 안이면 이미 그 면'으로 건너뛰고 다음으로 가까운 면을 찾아, 배관 끝이 제 접합면에
    //  닿아 있는 45° 엘보에서 반대편 출구 면(투영상 방향이 비슷하다)으로 배관을 끌어당겼다 — 배관이 엘보를
    //  관통하고 벽선이 X자로 엇갈렸다. 이제 제 면이 2mm 안이면 손대지 않고, 면이 여럿이면 축 방향으로
    //  가장 가까운 면(앞이든 뒤든 = 늘이기·줄이기) 하나만 쓴다.
    let onFace = false;
    faces.forEach((f) => {
      const fx = f.p[0] - q[0], fy = f.p[1] - q[1];
      const d = Math.hypot(fx, fy);
      // 2mm — 스토어가 접합면을 1mm 단위로 반올림해 배관 끝과 미세하게 어꺷나도 '이미 그 면'으로 본다
      if (d < 0.002) {
        // v122 — 2D 로 겹쳐 보여도 3D 로는 다른 높이의 엘보일 수 있다(다단 배관·대각 보기).
        //  진짜 물린 면(3D 거리 허용치 안)일 때만 '이미 그 면'으로 본다.
        if (!end3 || dist3(end3, f.p3) <= (f.tol3 || 0.06)) onFace = true;
        return;
      }
      if (d > 0.15) return;                               // 너무 멀다
      const along = fx * ux + fy * uy;                    // 배관 축 방향 거리(음수 = 배관이 면을 지나침)
      const lat = Math.abs(fx * uy - fy * ux);            // 축에서 비껴난 거리
      if (lat > 0.05) return;                             // 배관 축에서 너무 비껴난 면은 이 끝의 면이 아니다
      if (Math.abs(ux * f.a[0] + uy * f.a[1]) < 0.85) return;   // 배관이 뻗어 온 방향과 다른 면
      // v122 — **3D 거리로 먼저** 진짜 이어지는 엘보인지 본다. 2D 화면에서 가깝다고 붙이면
      //  높이가 다른 배관 끝이 다른 층 엘보로 끌려가 도면이 휘고 끊긴다(사용자 `34442`·`34444`).
      //  엘보 몸통(접합면 ±face) 안에 들어와 있는 관통도 같은 허용치로 본다.
      if (end3 && dist3(end3, f.p3) > (f.tol3 || 0.06)) return;
      // 배관 끝과 엘보 면 **사이에 다른 부속**(레듀샤·니쁠·밸브·티…)이 끼어 있으면 자르지 않는다
      //  — 3D에서 레듀샤를 덮어 버리던 문제를 2D 도면에서 되풀이하지 않기 위해서.
      const ul = [fx / d, fy / d];
      const blocked = bPts.some((b) => {
        const bx = b[0] - q[0], by = b[1] - q[1];
        const bd = Math.hypot(bx, by);
        if (bd < 0.003 || bd >= d - 0.003) return false;
        return (bx * ul[0] + by * ul[1]) / bd > 0.9;
      });
      if (blocked) return;
      if (!best || Math.abs(along) < Math.abs(best.along)) {
        best = { d, p: f.p, along, tol3: f.tol3 || 0.06, p3: f.p3 };
      }
    });
    if (onFace || !best) return;
    if (o.axial) {
      // v1.0.22 — P&ID 단선: 끝점을 **배관 방향으로만** 옮긴다(접합면이 놓인 축 방향 거리).
      //  옆으로 끌어당기면 마지막 짧은 구간만 비뚤어져 수직관이 지렁이처럼 꺾여 보인다(사용자 `34133`).
      const t = (best.p[0] - q[0]) * ux + (best.p[1] - q[1]) * uy;
      out[i] = [q[0] + ux * t, q[1] + uy * t];
      return;
    }
    // 면 자리로 — 방향은 그대로라 직선이 꽤이지 않는다
    out[i] = [best.p[0], best.p[1]];
  });
  return out;
}

/**
 * 엘보가 아닌 부속(레듀샤·니쁠·밸브·플랜지·티…)의 접합면을 2D 로 — 배관 끝 자르기를 막는 자리.
 *  · pts   : 접합면 점들 (배관 끝과 엘보 면 **사이**에 끼었는지 본다)
 *  · spans : 같은 부속의 두 접합면을 잇는 선 (배관 끝이 **부속 몸통 안**에 있는지 본다)
 */
function fittingFaces2D(eqs, view) {
  const pts = [];
  const spans = [];
  (eqs || []).forEach((e) => {
    if (!e || !isFittingType(e.type) || e.type === 'elbow' || e.type === 'elbow45') return;
    let faces = [];
    try { faces = equipConnectFaces(e) || []; } catch (err) { faces = []; }
    const ps = [];
    faces.forEach((f) => {
      if (!f || !f.tip) return;
      const p = projectPoint(f.tip, view);
      if (!Number.isFinite(p[0]) || !Number.isFinite(p[1])) return;
      pts.push(p);
      ps.push(p);
    });
    for (let i = 0; i < ps.length; i += 1) {
      for (let j = i + 1; j < ps.length; j += 1) {
        if (Math.hypot(ps[i][0] - ps[j][0], ps[i][1] - ps[j][1]) > 0.004) spans.push([ps[i], ps[j]]);
      }
    }
  });
  return { pts, spans };
}

/** 엘보·45° 엘보의 접합면을 2D 투영 + 면의 법선으로 모은다 */
//  v122 — 각 면에 **3D 접합면(tip)**과 **허용 거리(tol3)**를 같이 담는다.
//  2D 화면 좌표만으로 가까운 면을 고르면, 높이가 달라 3D 로는 1m 떨어진 다른 층 배관의
//  엘보에 배관 끝이 끌려가 도면이 엉뚱하게 휘었다(사용자 2026-12-16 `34442`·`34444`).
//  이제 trimPipeEndsToFaces·pidElbowJoins 가 3D 거리를 먼저 보고 진짜 물린 면만 쓴다.
function elbowFaces2D(eqs, view) {
  const out = [];
  (eqs || []).forEach((e) => {
    if (!e || (e.type !== 'elbow' && e.type !== 'elbow45')) return;
    let faces = [];
    try { faces = equipConnectFaces(e) || []; } catch (err) { faces = []; }
    // 엘보 몸통은 중심에서 접합면(face)만큼 떨어진 곳까지다 — 배관 끝이 그 안에 들어와 있으면
    // (관통) 까딱 맞아도 '물린 것'으로 본다. 관경이 클수록 허용치도 커진다.
    let faceLen = 0;
    try { faceLen = elbowDims(e.type, e.bore).face || 0; } catch (err) { faceLen = 0; }
    const tol3 = Math.max(0.06, faceLen * 1.25);
    faces.forEach((f) => {
      if (!f || !f.tip) return;
      const p = projectPoint(f.tip, view);
      const a = f.axis ? projectPoint(f.axis, view) : null;
      if (!a) return;
      const al = Math.hypot(a[0], a[1]);
      if (al < 0.2) return;                  // 이 보기에서 축이 화면 밖(수직) — 기준이 될 수 없다
      if (!Number.isFinite(p[0]) || !Number.isFinite(p[1])) return;
      out.push({ p, a: [a[0] / al, a[1] / al], p3: f.tip, tol3 });
    });
  });
  return out;
}

/**
 * v1.0.22 — P&ID에서 엘보를 **두 배관 중심선의 교차 꼭짓점 1점**으로 잇는다.
 *  · 예전: 배관 끝 → 엘보 접합면 → 엘보 중심(V자)을 따로 그려, 접합면과 꼭짓점이 겹치며
 *    모서리에 삼각형·마름모 선이 생겼다(사용자 `34133`·`34135`).
 *  · 지금: 각 접합면에 가장 가까운 배관 끝을 찾아, 두 배관의 끝선이 만나는 점까지
 *    배관을 **곧게** 늘이거나 줄인다 — 배관 방향이 바뀌지 않으므로 수직관이 흐물흐물하지 않는다.
 *  · 짝을 못 찾은 엘보는 예전처럼 기호를 그린다(pidFittingSym).
 * @returns {{ joints:[{ln, idx, to}], done:Set }}
 */
function pidElbowJoins(lines, eqs, view) {
  const ends = [];
  (lines || []).forEach((ln) => {
    const pts = ln.pts || [];
    if (pts.length < 2) return;
    [[0, 1], [pts.length - 1, pts.length - 2]].forEach(([i, j]) => {
      const q = pts[i], r = pts[j];
      const L = Math.hypot(q[0] - r[0], q[1] - r[1]);
      if (L < 0.02) return;
      ends.push({
        ln, idx: i, p: q, u: [(q[0] - r[0]) / L, (q[1] - r[1]) / L], used: false,
        p3: (ln.p3 && ln.p3[i]) || null,     // v122 — 3D 끝점(진짜 물린 엘보인지 먼저 본다)
      });
    });
  });
  const joints = [];
  const done = new Set();
  (eqs || []).forEach((e) => {
    if (!e || (e.type !== 'elbow' && e.type !== 'elbow45')) return;
    let faces = [];
    try { faces = equipConnectFaces(e) || []; } catch (err) { faces = []; }
    const fp = faces.filter((f) => f && f.tip)
      .map((f) => ({ p2: projectPoint(f.tip, view), p3: f.tip }))
      .filter((f) => Number.isFinite(f.p2[0]) && Number.isFinite(f.p2[1]));
    if (fp.length < 2) return;
    // 엘보 몸통(중심 ±face) 안에 든 배관 끝은 물린 것으로 본다 — 관경이 클수록 허용치가 크다
    let faceLen = 0;
    try { faceLen = elbowDims(e.type, e.bore).face || 0; } catch (err) { faceLen = 0; }
    const tol3 = Math.max(0.06, faceLen * 1.25);
    // 각 접합면에 가장 가까운 배관 끝(아직 안 쓰인 것) — 2D 로만 고르면 높이가 다른
    // 배관 끝이 끌려와 수직관이 지렁이처럼 꺽인다(사용자 `34444`). 3D 거리도 같이 본다.
    const pick = fp.map((face) => {
      let best = null;
      ends.forEach((en) => {
        if (en.used) return;
        const dx = face.p2[0] - en.p[0], dy = face.p2[1] - en.p[1];
        const d = Math.hypot(dx, dy);
        if (d > 0.30) return;
        if (d > 0.002 && (dx * en.u[0] + dy * en.u[1]) / d < -0.2) return;   // 배관이 반대로 뻗음
        if (en.p3 && dist3(en.p3, face.p3) > tol3) return;                  // v122 — 3D 로 멀면 다른 엘보
        if (!best || d < best.d) best = { d, en };
      });
      return best ? best.en : null;
    });
    const e0 = pick[0], e1 = pick[1];
    if (!e0 || !e1 || e0 === e1) return;
    const den = e0.u[0] * e1.u[1] - e0.u[1] * e1.u[0];
    if (Math.abs(den) < 0.2) return;                        // 거의 나란한 두 배관 — 기호로
    const dx = e1.p[0] - e0.p[0], dy = e1.p[1] - e0.p[1];
    const s0 = (dx * e1.u[1] - dy * e1.u[0]) / den;         // e0 쪽 진행 거리
    const s1 = (dx * e0.u[1] - dy * e0.u[0]) / den;         // e1 쪽 진행 거리
    if (!Number.isFinite(s0) || !Number.isFinite(s1)) return;
    if (Math.abs(s0) > 0.45 || Math.abs(s1) > 0.45) return; // 너무 멀리 있는 교점은 다른 엘보 자리
    const X = [e0.p[0] + e0.u[0] * s0, e0.p[1] + e0.u[1] * s0];
    if (fp.some((f) => Math.hypot(f.p2[0] - X[0], f.p2[1] - X[1]) > 0.45)) return;
    joints.push({ ln: e0.ln, idx: e0.idx, to: X }, { ln: e1.ln, idx: e1.idx, to: X });
    e0.used = true; e1.used = true;
    if (e.id) done.add(e.id);
  });
  return { joints, done };
}

function planPipe(sh, occ, ln, idx, sel, o, elevSeen, allSegs, view, targets, facesEl, blockers2D) {
  const { pipe, pts3, pts } = ln;
  if (pts3.length < 2) return null;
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
    // v136 — 접혀서 점으로 보이는 배관도 3D 길이 치수는 남긴다(모든 보기에서 구간 치수 일관).
    pushCollapsedDim(o, sh, occ, c, pts3[0], pts3[pts3.length - 1], sel, view);
    const d = outOfPlane(pts3[0], pts3[pts3.length - 1], view);
    // v104 — 글자로 도면을 덮지 않는다: 라이저는 원 표시만, 깊이 거리는 표시하지 않는다
    if (sel && d && tag) putText(sh, occ, LAYERS.TEXT, [c[0] + r + 0.08, c[1] - 0.05], tag, T_SMALL, { sel });
    return pts;
  }

  // ② 중심선(가는 파선) + 외경 이중선
  // v1.0.21 — 엘보에 물린 끝은 접합면 자리로 정확히 자른다(관통·엇갈림 방지)
  // v122 — 3D 좌표(pts3)를 같이 넘긴다: 화면에서만 가까운 엉뚱한 엘보로 끝을 끌어당기지 않게
  const drawn = trimPipeEndsToFaces(pts, facesEl, blockers2D, { p3: pts3 });
  // v127 — 아주 짧은 구간(25cm 미만)의 중심선은 점선 몇 토막만 남아 밀집 구간을 지저분하게 만든다: 벽선만.
  if (planLen >= 0.25) sh.p(LAYERS.PIPE_C, drawn, { lt: 'center', dash: [0.30, 0.06, 0.06, 0.06], sel, thin: true });
  sh.p(layerW, offsetPolyline(drawn, r), { sel });
  sh.p(layerW, offsetPolyline(drawn, -r), { sel });

  // ③ 화면 밖(깊이)으로만 가는 구간 — 라이저 원(평면) 또는 끊김 표시
  for (let i = 0; i < segLen.length; i += 1) {
    if (segLen[i] > 0.02) continue;
    const c = pts[i];
    if (view === 'top') {
      const dy = pts3[i + 1].y - pts3[i].y;
      if (Math.abs(dy) < 0.05) continue;
      sh.c(layerW, c, r, { sel });
      sh.l(layerW, [c[0] - r * 1.6, c[1]], [c[0] + r * 1.6, c[1]], { thin: true, sel });
      sh.l(layerW, [c[0], c[1] - r * 1.6], [c[0], c[1] + r * 1.6], { thin: true, sel });
      pushCollapsedDim(o, sh, occ, c, pts3[i], pts3[i + 1], sel, view);   // v136 — 라이저 높이 치수
    } else {
      if (Math.abs(pts3[i + 1].z - pts3[i].z) + Math.abs(pts3[i + 1].x - pts3[i].x) < 0.05) continue;
      breakMark(sh, c, sel);
      pushCollapsedDim(o, sh, occ, c, pts3[i], pts3[i + 1], sel, view);   // v136 — 깊이 구간 길이 치수
    }
  }

  // ④ 치수선(mm) — 일직선으로 이어진 배관은 **총 기장 1개**로 합쳐 buildPlan 에서 그린다(v1.0.21)

  // ⑤ 이름표 없음 — 도면에는 기호와 길이 치수만 남긴다(v104)
  // ⑥ v108 — 배관 끝이 접합면·노즐에서 살짝 떨어진 틈을 **이중선으로** 메운다
  planCloseGaps(sh, drawn, r, targets, sel, pts3);
  return drawn;
}

// 장비(탱크·펌프·열교환기 등) — 평면은 발자국, 정면·측면은 입면(세로 = 높이)
function planBody(sh, occ, e, sel, view) {
  const t = e.type;
  const v = normView(view);
  const w = Math.max(0.1, e.w || 0.4), d = Math.max(0.1, e.d || 0.4), ht = Math.max(0.1, e.h || 0.4);
  const c = projectPoint(e, v);
  const selL = LAYERS.EQUIP;

  // ── 대각(등각) 보기 — 발자국을 높이만큼 세운 등각 상자로 그린다 ──
  if (isIsoView(v)) {
    planBodyIso(sh, occ, e, sel, v);
    return;
  }

  // ── 정면 · 측면은 입면으로 그린다 ──
  if (v !== 'top') {
    const sx = Math.min(Math.max(v === 'side' ? d : w, 0.25), 3.6);
    const sy = Math.min(Math.max(ht, 0.25), 4.2);
    const hw = sx / 2;
    const top = c[1] - sy;
    if (t === 'rack') {
      // v138 — H볌 파이프 랙 입면: 기둥 2 + 위 가로대(상·하 플랜지 두 줄)
      const colH2 = sy * 0.86;
      [-1, 1].forEach((s) => {
        const x = c[0] + s * (hw * 0.82);
        sh.l(selL, [x, c[1]], [x, c[1] - colH2], { sel });
        sh.l(selL, [x - 0.03, c[1]], [x + 0.03, c[1]], { thin: true, sel });
      });
      sh.l(selL, [c[0] - hw, c[1] - colH2], [c[0] + hw, c[1] - colH2], { sel });
      sh.l(selL, [c[0] - hw, c[1] - colH2 + 0.045], [c[0] + hw, c[1] - colH2 + 0.045], { thin: true, sel });
    } else if (t === 'support') {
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
    // 노즐 — v134: 외경 두 줄 + 중심선 + 끝 플랜지 틱 (drawNozzle2D)
    try { equipNozzles(e).forEach((n) => drawNozzle2D(sh, e, n, v, sel)); } catch (err) { /* 노즐 계산 실패는 무시 */ }
    // v104 — 크기·이름·태그 모두 쓰지 않는다(기호만)
    return;
  }

  // ── 평면(위에서 본 발자국) ──
  // 장비 로컬 좌표(+X = 몸통 길이 방향, +Z = 앞)를 3D와 **같은 자세**(equipBasis)로 돌려 그린다.
  const rb = planBasisOf(e);
  const LP = (lx, lz) => [c[0] + rb.ax[0] * lx + rb.az[0] * lz, c[1] + rb.ax[1] * lx + rb.az[1] * lz];
  const rectOf = (x0, z0, x1, z1) => sh.p(selL, [LP(x0, z0), LP(x1, z0), LP(x1, z1), LP(x0, z1)], { closed: true, sel });

  if (t === 'tank' || t === 'stank') {
    const r = Math.min(w, d) / 2;
    sh.c(selL, c, r, { sel });
    sh.c(selL, c, r * 0.62, { thin: true, sel });
    sh.l(selL, [c[0] - r, c[1]], [c[0] + r, c[1]], { thin: true, sel });
    sh.l(selL, [c[0], c[1] - r], [c[0], c[1] + r], { thin: true, sel });
    if (t === 'stank') {
      // 대형 저장탱크 — 사다리(뒤쪽)와 지지다리 4개를 작게
      [-1, 1].forEach((sx) => [-1, 1].forEach((sz) => {
        sh.p(selL, [LP(sx * r * 0.7 - 0.05, sz * r * 0.7 - 0.05), LP(sx * r * 0.7 + 0.05, sz * r * 0.7 - 0.05),
          LP(sx * r * 0.7 + 0.05, sz * r * 0.7 + 0.05), LP(sx * r * 0.7 - 0.05, sz * r * 0.7 + 0.05)], { closed: true, thin: true, sel });
      }));
    }
  } else if (t === 'rtank') {
    // 사각 탱크 — v104에서 평면도에 전혀 그려지지 않던 것을 바로잡는다.
    const G = tankDims(e);
    const hx = Math.min(G.halfX, w / 2), hz = Math.min(G.halfZ, d / 2);
    rectOf(-hx, -hz, hx, hz);
    // 안쪽 벽면(살짝 들어간 선) + 보강 리브
    const t2 = Math.min(hx, hz) * 0.045;
    rectOf(-hx + t2, -hz + t2, hx - t2, hz - t2);
    sh.l(selL, LP(-hx * 0.62, -hz), LP(-hx * 0.62, hz), { thin: true, sel });
    sh.l(selL, LP(hx * 0.62, -hz), LP(hx * 0.62, hz), { thin: true, sel });
    // 맨홀 — 3D 뚜껑의 맨홀 자리(로컬 0.21w, 0.19d)
    const mh = LP(w * 0.1 - 0.1, d * 0.19);
    sh.c(selL, mh, Math.max(0.08, Math.min(hx, hz) * 0.16), { thin: true, sel });
  } else if (t === 'pump') {
    // 원심펌프 — 모양(pumpType)에 맞춰 3D 와 같은 방향으로 그린다 (v122).
    const pt = pumpTypeOf(e);
    if (pt === 'vertical') {
      // 입형 다단 인라인 — 발포판 사각 + 헤드·모터 원(위에서 보면 동심원) + 좌우 일직선 노즐
      const sw = w / 0.44, sd = d / 0.44;
      rectOf(-0.15 * sw, -0.15 * sd, 0.15 * sw, 0.15 * sd);            // 바닥 발판
      sh.c(selL, c, Math.max(0.07, 0.118 * sw), { sel, thick: 2 });    // 헤드/슬리브
      sh.c(selL, c, Math.max(0.05, 0.100 * sw), { thin: true, sel });  // 모터
    } else if (pt === 'horizontal') {
      // 횡형 엔드석션 — 베이스 + 앞(-X) 볼류트 + 뒤(+X) 모터. 앞 흡입·위 토출.
      const sw = w / 1.15, sd = d / 0.6;
      rectOf(-0.55 * sw, -0.20 * sd, 1.06 * sw, 0.20 * sd);            // 베이스 프레임
      const cc = LP(-0.26 * sw, 0);                                     // 볼류트(앞)
      sh.c(selL, cc, Math.max(0.09, 0.24 * sw), { sel, thick: 2 });
      rectOf(0.34 * sw, -0.17 * sd, 0.95 * sw, 0.17 * sd);             // 모터(사각)
      sh.l(selL, LP(0.02 * sw, -0.10 * sd), LP(0.34 * sw, -0.10 * sd), { thin: true, sel });  // 커플링 가드
      sh.l(selL, LP(0.02 * sw, 0.10 * sd), LP(0.34 * sw, 0.10 * sd), { thin: true, sel });
    } else {
      // 기존(측면 모터) — 로컬 +X = 모터 쪽(축), +Z = 흡입.
      const sw = w / 1.15, sd = d / 0.6;
      rectOf(-0.55 * sw, -0.26 * sd, 1.06 * sw, 0.26 * sd);          // 베이스 프레임
      const cc = LP(0.12 * sw, 0);                                    // 볼류트 케이싱
      sh.c(selL, cc, Math.max(0.08, 0.2 * sd), { sel, thick: 2 });
      rectOf(0.6 * sw, -0.17 * sd, 1.02 * sw, 0.17 * sd);             // 모터(사각)
      sh.l(selL, LP(0.36 * sw, 0), LP(0.6 * sw, 0), { thin: true, sel });   // 커플링
    }
  } else if (t === 'vpump') {
    rectOf(-0.25, -0.25, 0.25, 0.25);
    sh.c(selL, c, Math.max(0.09, Math.min(w, d) * 0.34), { sel, thick: 2 });
    sh.c(selL, c, Math.max(0.04, Math.min(w, d) * 0.12), { thin: true, sel });
  } else if (t === 'mpump') {
    const sw = w / 0.62, sd = d / 0.52;
    rectOf(-0.28 * sw, -0.23 * sd, 0.28 * sw, 0.23 * sd);
    sh.c(selL, c, Math.max(0.08, 0.105 * sw), { sel, thick: 2 });    // 다단 스테이지
    sh.c(selL, c, Math.max(0.04, 0.095 * sw), { thin: true, sel });  // 모터
  } else if (t === 'hx') {
    rectOf(-w / 2, -d / 2, w / 2, d / 2);
    // 관군(管群) 표시 — 길이 방향 가는 선 3줄 + 양끝 경판
    for (const k of [-0.26, 0, 0.26]) {
      sh.l(selL, LP(-w * 0.42, d * k), LP(w * 0.42, d * k), { thin: true, sel });
    }
    sh.l(selL, LP(-w * 0.46, -d / 2), LP(-w * 0.46, d / 2), { thin: true, sel });
    sh.l(selL, LP(w * 0.46, -d / 2), LP(w * 0.46, d / 2), { thin: true, sel });
  } else if (t === 'header') {
    rectOf(-w / 2, -Math.max(d, 0.12) / 2, w / 2, Math.max(d, 0.12) / 2);
  } else if (t === 'panel') {
    rectOf(-w / 2, -d / 2, w / 2, d / 2);
    sh.l(selL, LP(w * 0.1, -d / 2), LP(w * 0.1, d / 2), { thin: true, sel });
  } else if (t === 'rack') {
    // v138 — H볌 파이프 랙 평면: 양쪽 기둥 자리(사각) + 가로대 두 줄(Z 앞뒤)
    [-1, 1].forEach((sx) => {
      const cx2 = sx * (w / 2 - 0.07), hw2 = Math.max(0.06, d * 0.08);
      sh.p(selL, [LP(cx2 - hw2, -hw2), LP(cx2 + hw2, -hw2), LP(cx2 + hw2, hw2), LP(cx2 - hw2, hw2)], { closed: true, sel });
    });
    const bw2 = Math.min(0.09, d * 0.12);
    sh.l(selL, LP(-w / 2, -bw2), LP(w / 2, -bw2), { sel });
    sh.l(selL, LP(-w / 2, bw2), LP(w / 2, bw2), { sel });
  } else if (t === 'support') {
    sh.l(selL, [c[0] - 0.15, c[1]], [c[0] + 0.15, c[1]], { sel });
    sh.l(selL, [c[0], c[1] - 0.1], [c[0], c[1] + 0.1], { sel });
  }

  // 노즐 — 배관이 물리는 자리. v134: 외경 두 줄 + 중심선 + 끝 플랜지 틱 (drawNozzle2D)
  //  수직 노즐은 평면에서 작은 단면 원.
  try { equipNozzles(e).forEach((n) => drawNozzle2D(sh, e, n, 'top', sel)); } catch (err) { /* 노즐 계산 실패는 무시 */ }

  // v104 — 이름표 없음(기호만)
}

// ── 등각(대각) 보기의 장비 — 발자국 링을 높이만큼 세운다 ─────────────────────
function isoRingPts(cx, cz, rx, rz, basis, seg) {
  const { ax, az } = (basis && basis.ax && basis.az) ? basis : rotBasis(basis || 0);
  const out = [];
  if (seg) {
    for (let i = 0; i < seg; i += 1) {
      const a = (i / seg) * Math.PI * 2;
      const lx = Math.cos(a) * rx, lz = Math.sin(a) * rz;
      out.push([cx + ax[0] * lx + az[0] * lz, cz + ax[1] * lx + az[1] * lz]);
    }
  } else {
    [[-rx, -rz], [rx, -rz], [rx, rz], [-rx, rz]].forEach(([lx, lz]) => {
      out.push([cx + ax[0] * lx + az[0] * lz, cz + ax[1] * lx + az[1] * lz]);
    });
  }
  return out;
}

function isoBox(sh, ring, y0, y1, view, sel, opt) {
  const o = opt || {};
  const lay = LAYERS.EQUIP;
  const lo = ring.map(([x, z]) => projectPoint({ x, y: y0, z }, view));
  const hi = ring.map(([x, z]) => projectPoint({ x, y: y1, z }, view));
  // v132: 아래(뒷면) 링은 숨은선 — 등각에서 내부선이 전부 실선으로 겹치던 문제
  sh.p(lay, lo, { closed: true, sel, thin: true, lt: 'hidden', dash: [0.08, 0.05] });
  sh.p(lay, hi, { closed: true, sel, ...(o.topThin ? { thin: true } : { thick: 2 }) });
  const n = ring.length;
  const step = n <= 4 ? 1 : Math.round(n / 4);
  for (let i = 0; i < n; i += step) sh.l(lay, lo[i], hi[i], { thin: true, sel });
}

// ── v127 2D 등각(대각) 장비 선화 도우미 ─────────────────────────────────────
//  사용자 지적(2026-12-17): "펌프랑 열교환기 모양 못알아보겠다" — 예전에는 단순 상자(isoBox) 2~3개뿐이라
//  등각 2D 에서 무슨 장비인지 읽히지 않았다. 이제 3D build* 와 같은 치수(로컬 좌표)로 부품을 하나씩 그린다.

/** 로컬 좌표(장비 축) → 월드 3D. 3D 빌더의 g.scale(sx,sy,sz) 와 같은 배율을 곱한다. */
function isoLocalMap(e, pb, sx, sy, sz) {
  const y0 = e.y || 0;
  return (lx, ly, lz) => ({
    x: e.x + pb.ax[0] * lx * sx + pb.az[0] * lz * sz,
    y: y0 + ly * sy,
    z: e.z + pb.ax[1] * lx * sx + pb.az[1] * lz * sz,
  });
}

/** 로컬 좌표 원기둥 — 두 끝 원(투영 타원) + 실루엣 모선 2줄 */
function isoCylLocal(sh, W, view, a, b, r, sel, opt) {
  const o = opt || {};
  const lay = LAYERS.EQUIP;
  const ax = b[0] - a[0], ay = b[1] - a[1], az = b[2] - a[2];
  const la = Math.hypot(ax, ay, az) || 1;
  const lx = ax / la, ly = ay / la, lz = az / la;
  let u, v;
  if (Math.abs(lx) > 0.9) { u = [0, 1, 0]; v = [0, 0, 1]; }
  else if (Math.abs(ly) > 0.9) { u = [1, 0, 0]; v = [0, 0, 1]; }
  else { u = [1, 0, 0]; v = [0, 1, 0]; }
  const n = o.seg || 14;
  const ringAt = (P) => {
    const out = [];
    for (let i = 0; i < n; i += 1) {
      const th = (i / n) * Math.PI * 2;
      const cu = Math.cos(th) * r, sv = Math.sin(th) * r;
      out.push(projectPoint(W(P[0] + u[0] * cu + v[0] * sv, P[1] + u[1] * cu + v[1] * sv, P[2] + u[2] * cu + v[2] * sv), view));
    }
    return out;
  };
  const r0 = ringAt(a), r1 = ringAt(b);
  sh.p(lay, r0, { closed: true, thin: true, sel });
  sh.p(lay, r1, { closed: true, sel, ...(o.endThick ? { thick: 2 } : (o.endThin ? { thin: true } : {})) });
  const c0 = projectPoint(W(a[0], a[1], a[2]), view);
  const c1 = projectPoint(W(b[0], b[1], b[2]), view);
  const ex = c1[0] - c0[0], ey = c1[1] - c0[1];
  const el = Math.hypot(ex, ey);
  if (el > 0.004) {
    const px = -ey / el, py = ex / el;
    const pick = (ring, c) => {
      let iM = 0, im = 0, vM = -Infinity, vm = Infinity;
      ring.forEach((q, i) => {
        const dd = (q[0] - c[0]) * px + (q[1] - c[1]) * py;
        if (dd > vM) { vM = dd; iM = i; }
        if (dd < vm) { vm = dd; im = i; }
      });
      return [iM, im];
    };
    const [aM, am] = pick(r0, c0);
    const [bM, bm] = pick(r1, c1);
    sh.l(lay, r0[aM], r1[bM], { sel });
    sh.l(lay, r0[am], r1[bm], { sel });
  }
}

/** 로컬 좌표 원(고리) — 축에 수직인 원 하나 (모터 냉각핀·플랜지 링·단별 링) */
function isoRingLocal(sh, W, view, kind, c3, r, sel, opt) {
  const o = opt || {};
  const lay = LAYERS.EQUIP;
  const n = o.seg || 16;
  const pts = [];
  for (let i = 0; i < n; i += 1) {
    const th = (i / n) * Math.PI * 2;
    const ca = Math.cos(th) * r, sa = Math.sin(th) * r;
    let q;
    if (kind === 'x') q = W(c3[0], c3[1] + ca, c3[2] + sa);
    else if (kind === 'y') q = W(c3[0] + ca, c3[1], c3[2] + sa);
    else q = W(c3[0] + ca, c3[1] + sa, c3[2]);
    pts.push(projectPoint(q, view));
  }
  sh.p(lay, pts, { closed: true, thin: !o.thick, sel, ...(o.thick ? { thick: 2 } : {}) });
}

/**
 * 2D 등각 장비 — 종류별 실루엣 선화.
 *  로컬 좌표는 builders.js 의 3D build*(spec) 와 같다(스케일 sx·sy·sz 를 곱해 월드로).
 *  그린 것이 있으면 true, 이 함수가 다루지 않는 종류면 false.
 */
function isoEquipDetailed(sh, e, sel, view, pb) {
  const w = Math.max(0.1, e.w || 0.4), d = Math.max(0.1, e.d || 0.4), ht = Math.max(0.1, e.h || 0.4);
  const lay = LAYERS.EQUIP;
  const mkBox = (W, x0, x1, yy0, yy1, z0, z1) => {
    const rg = [[x0, z0], [x1, z0], [x1, z1], [x0, z1]].map(([lx, lz]) => {
      const q = W(lx, yy0, lz); return [q.x, q.z];
    });
    isoBox(sh, rg, W(0, yy0, 0).y, W(0, yy1, 0).y, view, sel, { topThin: true });
  };
  const mkLine = (W, a, b, opt) => sh.l(lay,
    projectPoint(W(a[0], a[1], a[2]), view), projectPoint(W(b[0], b[1], b[2]), view),
    Object.assign({ sel }, opt || {}));
  const mkCyl = (W, a, b, r, opt) => isoCylLocal(sh, W, view, a, b, r, sel, opt);
  const mkRing = (W, kind, c3, r, opt) => isoRingLocal(sh, W, view, kind, c3, r, sel, opt);

  // ── 펌프: 횡형 엔드석션 (KSB 에타놈형) ─────────────────────────────────
  if (e.type === 'pump' && pumpTypeOf(e) === 'horizontal') {
    const sx = w / 1.15, sy = ht / 0.85, sz = d / 0.6;
    const W = isoLocalMap(e, pb, sx, sy, sz);
    // ① 공용 베이스 프레임 + 채널 날개 · 가로 보강 리브 · 앙카판
    mkBox(W, -0.56, 1.06, 0, 0.10, -0.23, 0.23);
    [-0.175, 0.175].forEach((zz) => mkLine(W, [-0.54, 0.10, zz], [1.04, 0.10, zz], { thin: true }));
    [-0.44, 0.25, 0.95].forEach((xx) => mkLine(W, [xx, 0.10, -0.22], [xx, 0.10, 0.22], { thin: true }));
    // ② 볼류트 케이싱(앞 -X) + 앞 뚜껑 링 + 흡입 보스 + 토출 목·플랜지
    mkCyl(W, [-0.39, 0.40, 0], [-0.13, 0.40, 0], 0.24, { endThick: true, seg: 16 });
    mkCyl(W, [-0.415, 0.40, 0], [-0.38, 0.40, 0], 0.255, { endThin: true, seg: 16 });
    mkCyl(W, [-0.475, 0.40, 0], [-0.40, 0.40, 0], 0.15, { endThin: true, seg: 14 });
    mkCyl(W, [-0.26, 0.62, 0], [-0.26, 0.745, 0], 0.10, { endThin: true, seg: 14 });
    mkRing(W, 'y', [-0.26, 0.745, 0], 0.105, { seg: 14 });
    mkBox(W, -0.39, -0.13, 0.10, 0.22, -0.15, 0.15);
    // ③ 베어링 브래킷 · 축 · 커플링 가드
    mkCyl(W, [-0.155, 0.40, 0], [0.045, 0.40, 0], 0.095, { seg: 14 });
    mkCyl(W, [0.045, 0.40, 0], [0.16, 0.40, 0], 0.032, { endThin: true, seg: 10 });
    mkBox(W, 0.09, 0.29, 0.305, 0.495, -0.10, 0.10);
    // ④ 뒤쪽 수평 모터 — 몸통 + 냉각 핀 + 팬 커버 + 단자함 + 모터 발
    mkCyl(W, [0.315, 0.48, 0], [0.365, 0.48, 0], 0.17, { endThin: true, seg: 16 });
    mkCyl(W, [0.365, 0.48, 0], [0.885, 0.48, 0], 0.165, { endThick: true, seg: 16 });
    [0.45, 0.54, 0.63, 0.72, 0.81].forEach((xx) => mkRing(W, 'x', [xx, 0.48, 0], 0.172, { seg: 16 }));
    mkCyl(W, [0.885, 0.48, 0], [0.945, 0.48, 0], 0.158, { endThin: true, seg: 16 });
    mkCyl(W, [0.945, 0.48, 0], [0.968, 0.48, 0], 0.10, { endThin: true, seg: 12 });
    mkBox(W, 0.50, 0.70, 0.645, 0.765, -0.08, 0.08);          // 단자함
    mkBox(W, 0.52, 0.68, 0.765, 0.778, -0.06, 0.06);
    mkBox(W, 0.26, 0.36, 0.10, 0.26, -0.09, 0.09);            // 모터 발
    mkBox(W, 0.86, 0.96, 0.10, 0.26, -0.09, 0.09);
    return true;
  }

  // ── 펌프: 입형 인라인(다단 슬리브 + 상부 모터) ─────────────────────────
  if (e.type === 'pump' && pumpTypeOf(e) === 'vertical') {
    const sx = w / 0.44, sy = ht / 1.12, sz = d / 0.44;
    const W = isoLocalMap(e, pb, sx, sy, sz);
    // ① 바닥 발판 · ② 하부 주물 헤드 + 좌우 노즐 보스
    mkBox(W, -0.15, 0.15, 0, 0.028, -0.15, 0.15);
    mkCyl(W, [0, 0.03, 0], [0, 0.21, 0], 0.11, { endThin: true, seg: 16 });
    mkRing(W, 'y', [0, 0.195, 0], 0.115, { seg: 16 });
    mkCyl(W, [-0.145, 0.17, 0], [-0.045, 0.17, 0], 0.072, { endThin: true, seg: 12 });
    mkCyl(W, [0.045, 0.17, 0], [0.145, 0.17, 0], 0.072, { endThin: true, seg: 12 });
    // ③ 스테인리스 다단 슬리브 + 단별 링 + 타이로드
    mkCyl(W, [0, 0.21, 0], [0, 0.60, 0], 0.088, { seg: 16 });
    [0.30, 0.40, 0.50].forEach((yy) => mkRing(W, 'y', [0, yy, 0], 0.092, { seg: 16 }));
    [45, 135, 225, 315].forEach((deg) => {
      const a = (deg * Math.PI) / 180;
      mkLine(W, [Math.cos(a) * 0.094, 0.21, Math.sin(a) * 0.094],
        [Math.cos(a) * 0.094, 0.60, Math.sin(a) * 0.094], { thin: true });
    });
    // ④ 모터 스툴 · 커플링 · ⑤ 상부 모터(냉각 핀 · 팬 카울 · 단자함)
    mkCyl(W, [0, 0.60, 0], [0, 0.675, 0], 0.075, { endThin: true, seg: 14 });
    mkCyl(W, [0, 0.64, 0], [0, 0.70, 0], 0.032, { endThin: true, seg: 10 });
    mkCyl(W, [0, 0.705, 0], [0, 1.065, 0], 0.098, { endThick: true, seg: 16 });
    [0.75, 0.80, 0.85, 0.90, 0.95, 1.00].forEach((yy) => mkRing(W, 'y', [0, yy, 0], 0.102, { seg: 16 }));
    mkCyl(W, [0, 1.065, 0], [0, 1.11, 0], 0.102, { endThin: true, seg: 16 });
    mkCyl(W, [0, 1.11, 0], [0, 1.14, 0], 0.062, { endThin: true, seg: 12 });
    mkBox(W, -0.0425, 0.0425, 0.845, 0.92, 0.082, 0.142);
    return true;
  }

  // ── 펌프: 기존 측면 모터 ────────────────────────────────────────────────
  if (e.type === 'pump') {
    const sx = w / 1.15, sy = ht / 0.85, sz = d / 0.6;
    const W = isoLocalMap(e, pb, sx, sy, sz);
    mkBox(W, -0.52, 0.56, 0, 0.10, -0.25, 0.25);
    [-0.25, 0.25].forEach((zz) => mkLine(W, [-0.50, 0.10, zz], [0.54, 0.10, zz], { thin: true }));
    mkCyl(W, [0.12, 0.42, -0.15], [0.12, 0.42, 0.15], 0.24, { endThick: true, seg: 16 });        // 볼류트(축 Z)
    mkCyl(W, [0.12, 0.42, 0.145], [0.12, 0.42, 0.195], 0.26, { endThin: true, seg: 16 });        // 앞 뚜껑 링
    mkBox(W, -0.01, 0.25, 0.10, 0.30, -0.13, 0.13);                                              // 펌프 지지대
    mkCyl(W, [0.26, 0.42, 0], [0.48, 0.42, 0], 0.09, { endThin: true, seg: 14 });                 // 베어링 브래킷
    mkCyl(W, [0.43, 0.42, 0], [0.61, 0.42, 0], 0.075, { endThin: true, seg: 12 });                // 커플링 가드
    mkCyl(W, [0.58, 0.42, 0], [0.62, 0.42, 0], 0.19, { endThin: true, seg: 16 });                 // 모터 앞 플랜지
    mkCyl(W, [0.60, 0.42, 0], [1.00, 0.42, 0], 0.165, { endThick: true, seg: 16 });               // 모터 몸통
    [0.68, 0.76, 0.84, 0.92].forEach((xx) => mkRing(W, 'x', [xx, 0.42, 0], 0.172, { seg: 16 }));   // 냉각 핀
    mkCyl(W, [0.985, 0.42, 0], [1.055, 0.42, 0], 0.152, { endThin: true, seg: 16 });              // 뒤 팬 커버
    mkBox(W, 0.71, 0.89, 0.54, 0.66, -0.08, 0.08);                                               // 단자함
    mkBox(W, 0.655, 0.705, 0.20, 0.32, -0.15, 0.15);
    mkBox(W, 0.905, 0.955, 0.20, 0.32, -0.15, 0.15);
    return true;
  }

  // ── 입형 인라인 펌프(vpump) ────────────────────────────────────────────
  if (e.type === 'vpump') {
    const sx = w / 0.42, sy = ht / 0.85, sz = d / 0.42;
    const W = isoLocalMap(e, pb, sx, sy, sz);
    mkBox(W, -0.25, 0.25, 0, 0.04, -0.25, 0.25);
    mkBox(W, -0.17, 0.17, 0.04, 0.10, -0.17, 0.17);
    mkCyl(W, [0, 0.10, 0], [0, 0.132, 0], 0.155, { endThin: true, seg: 16 });      // 아래 플랜지
    mkCyl(W, [0, 0.132, 0], [0, 0.18, 0], 0.10, { endThin: true, seg: 14 });
    mkCyl(W, [0, 0.18, 0], [0, 0.38, 0], 0.15, { endThick: true, seg: 16 });       // 볼류트
    mkRing(W, 'y', [0, 0.28, 0], 0.152, { seg: 16 });
    mkCyl(W, [0, 0.38, 0], [0, 0.412, 0], 0.155, { endThin: true, seg: 16 });      // 위 플랜지
    mkCyl(W, [0, 0.412, 0], [0, 0.50, 0], 0.11, { endThin: true, seg: 14 });       // 모터 브래킷
    mkCyl(W, [0, 0.50, 0], [0, 0.75, 0], 0.115, { endThick: true, seg: 16 });      // 모터
    [0.53, 0.561, 0.592, 0.623, 0.654, 0.685, 0.716].forEach((yy) => mkRing(W, 'y', [0, yy, 0], 0.121, { seg: 16 }));
    mkCyl(W, [0, 0.75, 0], [0, 0.785, 0], 0.10, { endThin: true, seg: 14 });       // 상단 캡
    mkBox(W, -0.07, 0.05, 0.60, 0.70, 0.085, 0.165);                               // 단자함
    return true;
  }

  // ── 입형 다단 부스터 펌프(mpump) ───────────────────────────────────────
  if (e.type === 'mpump') {
    const sx = w / 0.62, sy = ht / 1.15, sz = d / 0.52;
    const W = isoLocalMap(e, pb, sx, sy, sz);
    // ① 받침 프레임 — 각관 다리 4 + 위 사각 링 + 발판
    mkBox(W, -0.28, 0.28, 0.20, 0.24, -0.23, 0.23);
    [[-0.26, -0.21], [0.26, -0.21], [-0.26, 0.21], [0.26, 0.21]].forEach(([xx, zz]) => {
      mkLine(W, [xx, 0, zz], [xx, 0.20, zz], { thin: true });
      mkLine(W, [xx - 0.05, 0.006, zz - 0.05], [xx + 0.05, 0.006, zz - 0.05], { thin: true });
      mkLine(W, [xx + 0.05, 0.006, zz - 0.05], [xx + 0.05, 0.006, zz + 0.05], { thin: true });
      mkLine(W, [xx + 0.05, 0.006, zz + 0.05], [xx - 0.05, 0.006, zz + 0.05], { thin: true });
      mkLine(W, [xx - 0.05, 0.006, zz + 0.05], [xx - 0.05, 0.006, zz - 0.05], { thin: true });
    });
    mkBox(W, -0.12, 0.12, 0.24, 0.272, -0.12, 0.12);                                      // 펌프 받침 판
    // ② 다단 스테이지 + 단별 링 + 타이로드
    mkCyl(W, [0, 0.272, 0], [0, 0.38, 0], 0.105, { endThin: true, seg: 16 });
    mkCyl(W, [0, 0.375, 0], [0, 0.635, 0], 0.095, { endThin: true, seg: 16 });
    [0.40, 0.45, 0.50, 0.55, 0.60].forEach((yy) => mkRing(W, 'y', [0, yy, 0], 0.101, { seg: 16 }));
    [45, 135, 225, 315].forEach((deg) => {
      const a = (deg * Math.PI) / 180;
      mkLine(W, [Math.cos(a) * 0.108, 0.31, Math.sin(a) * 0.108],
        [Math.cos(a) * 0.108, 0.615, Math.sin(a) * 0.108], { thin: true });
    });
    mkCyl(W, [0, 0.61, 0], [0, 0.665, 0], 0.10, { endThin: true, seg: 16 });
    // ③ 커플링 브래킷 · 모터(냉각 핀) · 팬 카울 · 단자함
    mkCyl(W, [0, 0.665, 0], [0, 0.72, 0], 0.075, { endThin: true, seg: 14 });
    mkCyl(W, [0, 0.72, 0], [0, 1.08, 0], 0.095, { endThick: true, seg: 16 });
    [0.76, 0.80, 0.84, 0.88, 0.92, 0.96, 1.00, 1.04].forEach((yy) => mkRing(W, 'y', [0, yy, 0], 0.099, { seg: 16 }));
    mkCyl(W, [0, 1.08, 0], [0, 1.14, 0], 0.088, { endThin: true, seg: 14 });
    mkCyl(W, [0, 1.14, 0], [0, 1.165, 0], 0.07, { endThin: true, seg: 12 });
    mkBox(W, -0.05, 0.05, 0.82, 0.90, 0.075, 0.145);
    return true;
  }

  // ── 열교환기: 판형 열교환기 실루엣 ─────────────────────────────────────
  //  앞뒤 두꺼운 고정/이동 프레임 판 + 그 사이 촘촘한 전열판 + 상·하 가이드 바 + 받침 발.
  if (e.type === 'hx') {
    const B = hxBody(e);
    const xL = -w / 2, xR = w / 2;
    const zf = d / 2;
    const yB = Math.max(0.08, Math.min(B.leg * 0.45, 0.30));   // 프레임 판 아래 = 받침 발 높이
    const yT = Math.max(yB + 0.4, B.leg + B.dia);              // 프레임 판 위
    const W = isoLocalMap(e, pb, 1, 1, 1);
    const tF = Math.max(0.05, Math.min(0.16, w * 0.034));      // 고정 프레임 두께
    const tM = tF * 0.72;                                      // 이동 프레임 두께
    // ① 받침 발(앞뒤 4개) + 바닥 스키드
    [-1, 1].forEach((sx2) => {
      const xa = sx2 < 0 ? xL - 0.02 : xR - tM - 0.02;
      const xb = sx2 < 0 ? xL + tF + 0.02 : xR + 0.02;
      [-1, 1].forEach((sz2) => {
        mkBox(W, xa, xb, 0, yB, sz2 * zf * 0.62, sz2 * (zf + 0.05));
      });
    });
    [-0.36, 0.36].forEach((k) => mkBox(W, xL - 0.02, xR + 0.02, 0, 0.05, d * k - 0.035, d * k + 0.035));
    // ② 고정 프레임 판(왼쪽) · 이동 프레임 판(오른쪽) — 두꺼운 판
    mkBox(W, xL, xL + tF, yB, yT, -zf, zf);
    mkBox(W, xR - tM, xR, yB, yT, -zf, zf);
    // ③ 그 사이 전열판 여러 장 — 앞면에 촘촘한 세로 판 윤곽 + 가운데 세로 주름(지그재그)
    const x0 = xL + tF + 0.05, x1 = xR - tM - 0.05;
    const nP = 9;
    const dz = zf * 0.90;
    const yb = yB + 0.03, yt = yT - 0.03;
    mkLine(W, [x0, yb, dz], [x1, yb, dz], { thin: true });          // 판 묶음 앞면 아래
    mkLine(W, [x0, yt, dz], [x1, yt, dz], { thin: true });          // 판 묶음 앞면 위
    mkLine(W, [x0, yb, dz], [x1, yb, -dz], { thin: true });         // 아래 깊이
    mkLine(W, [x0, yt, dz], [x1, yt, -dz], { thin: true });         // 위 깊이
    for (let i = 0; i <= nP; i += 1) {
      const xx = x0 + ((x1 - x0) * i) / nP;
      mkLine(W, [xx, yb, dz], [xx, yt, dz], { thin: true });        // 전열판 세로 윤곽
    }
    const zz = [];
    for (let i = 0; i <= nP * 2; i += 1) {
      const xx = x0 + ((x1 - x0) * i) / (nP * 2);
      const yy = i % 2 ? yb + (yt - yb) * 0.30 : yb + (yt - yb) * 0.70;
      zz.push(projectPoint(W(xx, yy, dz), view));
    }
    sh.p(lay, zz, { thin: true, sel });                            // 세로 주름(코루게이션)
    // ④ 상·하 가이드 바
    mkBox(W, xL + tF * 0.5, xR - tM * 0.5, yT - 0.03, yT + 0.05, -0.045, 0.045);
    mkBox(W, xL + tF * 0.5, xR - tM * 0.5, yB - 0.04, yB + 0.02, -0.045, 0.045);
    return true;
  }
  return false;
}

function planBodyIso(sh, occ, e, sel, view) {
  const t = e.type;
  const w = Math.max(0.1, e.w || 0.4), d = Math.max(0.1, e.d || 0.4), ht = Math.max(0.1, e.h || 0.4);
  const y0 = e.y || 0;
  // 발자국 자세·중심 — 평면과 같은 basis(equipBasis)로 로컬 좌표를 월드 (x, z)로 옮긴다.
  const pb = planBasisOf(e);
  const at = (lx, lz) => [e.x + pb.ax[0] * lx + pb.az[0] * lz, e.z + pb.ax[1] * lx + pb.az[1] * lz];
  if (t === 'rack') {
    // v138 — 등각: 양쪽 기둥 두 기둥 + 위 가로대
    [-1, 1].forEach((sx) => {
      const px = e.x + pb.ax[0] * sx * (w / 2 - 0.07), pz = e.z + pb.ax[1] * sx * (w / 2 - 0.07);
      isoBox(sh, isoRingPts(px, pz, 0.07, 0.07, pb, 0), y0, y0 + ht * 0.86, view, sel);
    });
    isoBox(sh, isoRingPts(e.x, e.z, w / 2, Math.max(0.08, d * 0.1), pb, 0), y0 + ht * 0.86, y0 + ht, view, sel);
    return;
  }
  if (t === 'support') {
    const p = projectPoint(e, view);
    sh.l(LAYERS.EQUIP, [p[0] - 0.15, p[1]], [p[0] + 0.15, p[1]], { sel });
    sh.l(LAYERS.EQUIP, [p[0], p[1]], [p[0], p[1] - 0.2], { thin: true, sel });
    return;
  }
  // v127 — 펌프 5종(횡형·입형·측면·vpump·mpump)과 열교환기는 실제 장비 선화로(단순 상자 대신)
  const detailed = (t === 'pump' || t === 'vpump' || t === 'mpump' || t === 'hx')
    && isoEquipDetailed(sh, e, sel, view, pb);
  if (!detailed) {
    if (t === 'tank' || t === 'stank') {
      const r = Math.min(w, d) / 2;
      isoBox(sh, isoRingPts(e.x, e.z, r, r, pb, 16), y0, y0 + ht, view, sel);
    } else if (t === 'rtank') {
      const G = tankDims(e);
      isoBox(sh, isoRingPts(e.x, e.z, Math.min(G.halfX, w / 2), Math.min(G.halfZ, d / 2), pb, 0), y0, y0 + ht, view, sel);
    } else if (t === 'header') {
      isoBox(sh, isoRingPts(e.x, e.z, w / 2, Math.max(d, 0.12) / 2, pb, 0), y0, y0 + ht, view, sel);
    } else {
      isoBox(sh, isoRingPts(e.x, e.z, w / 2, d / 2, pb, 0), y0, y0 + ht, view, sel);
    }
  }
  // 노즐 — v134: 등각에서도 외경 두 줄 + 중심선 + 끝 플랜지 틱 (drawNozzle2D)
  try { equipNozzles(e).forEach((n) => drawNozzle2D(sh, e, n, view, sel)); } catch (err) { /* 노즐 계산 실패는 무시 */ }
}

/** 부속의 유로 축을 이 뷰의 2D 축으로 투영한다(화면 밖이면 세로). */
function fittingAxis2D(e, view) {
  const v = normView(view);
  let a3;
  try { a3 = equipFlowAxis(e); } catch (err) { a3 = { x: 1, y: 0, z: 0 }; }
  const p = projectPoint(a3, v);
  const L = Math.hypot(p[0], p[1]);
  if (L < 0.2) return v === 'top' ? [1, 0] : [0, -1];
  return [p[0] / L, p[1] / L];
}

/** 유로축의 투영 길이(0~1) — 0에 가까우면 이 보기에서 깊이 방향으로 뻗은 부속이다. */
function fittingProjK(e, view) {
  let a3;
  try { a3 = equipFlowAxis(e); } catch (err) { return 1; }
  const p = projectPoint(a3, normView(view));
  return Math.hypot(p[0], p[1]);
}

/** 부속이 이 뷰에서 배관 유로와 거의 같은 방향인가(화면 밖으로 뻗으면 false) */
function fittingInPlane(e, view) {
  let a3;
  try { a3 = equipFlowAxis(e); } catch (err) { return false; }
  const p = projectPoint(a3, normView(view));
  return Math.hypot(p[0], p[1]) > 0.5;
}

/**
 * v104 — 2D에서 부속을 **배관 중심선 위에** 올려 앉힌다.
 * 3D 좌표가 배관에서 조금 벗어나 있거나(AI 배치) 몸통이 비켜 있으면, 화면에서 보는
 * 관점으로 가장 가까운 배관 중심선에 스냅하고 유로 축도 그 배관 방향으로 맞춘다.
 * 배관과 다른 방향으로 달린 부속(계기·수직관 밸브 등)은 건드리지 않는다.
 */
function snapToPipe2D(c, A, segs) {
  if (!segs || !segs.length) return null;
  let best = null;
  for (const s of segs) {
    const a = s[0], b = s[1];
    const dx = b[0] - a[0], dy = b[1] - a[1];
    const L2 = dx * dx + dy * dy;
    if (L2 < 0.0025) continue;                 // 50mm 미만 구간은 기준으로 쓰지 않는다
    const L = Math.sqrt(L2);
    let t = ((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / L2;
    t = Math.max(0, Math.min(1, t));
    const px = a[0] + dx * t, py = a[1] + dy * t;
    const d = Math.hypot(c[0] - px, c[1] - py);
    if (d > 0.3) continue;
    const ux = dx / L, uy = dy / L;
    const dot = A[0] * ux + A[1] * uy;
    if (Math.abs(dot) < 0.72) continue;        // 유로가 그 배관과 다른 방향이면 붙이지 않는다
    if (!best || d < best.d) best = { d, c: [px, py], u: [ux, uy], dot };
  }
  if (!best) return null;
  return { c: best.c, a: best.dot < 0 ? [-best.u[0], -best.u[1]] : best.u, moved: best.d };
}

/** 원호를 점들로 나눈다 — 두 접합점을 잇는 **짧은 쪽** 호 */
function arcPts(c, p0, p1, R) {
  const a0 = Math.atan2(p0[1] - c[1], p0[0] - c[0]);
  const a1 = Math.atan2(p1[1] - c[1], p1[0] - c[0]);
  let d = a1 - a0;
  while (d > Math.PI) d -= Math.PI * 2;
  while (d < -Math.PI) d += Math.PI * 2;
  const n = Math.max(3, Math.min(16, Math.ceil(Math.abs(d) / (Math.PI / 12))));
  const pts = [];
  for (let i = 0; i <= n; i += 1) {
    const a = a0 + d * (i / n);
    pts.push([c[0] + Math.cos(a) * R, c[1] + Math.sin(a) * R]);
  }
  return { pts, sweep: d, a0, n };
}

/** 같은 각도·같은 분할의 **동심원 호** — 벽 호의 끝점이 배관 벽 끝점과 정확히 맞는다 */
function arcAt(c, a0, sweep, R, n) {
  const pts = [];
  for (let i = 0; i <= n; i += 1) {
    const a = a0 + sweep * (i / n);
    pts.push([c[0] + Math.cos(a) * R, c[1] + Math.sin(a) * R]);
  }
  return pts;
}

// 부속·밸브·계기 — 평면 표준 심볼 (정면·측면은 유로 축을 투영해 같은 심볼을 세운다)
// v106 — P&ID(단선)에서는 opt.bridge 로 **접합면 ↔ 심볼 사이의 틈**을 배관 선으로 메운다.
/**
 * 부속 심볼이 유로 축 방향으로 뻗는 반길이(m) — 접합면(±w/2)보다 짧으면 그 틈을 배관 선으로 잇는다.
 * (P&ID 단선에서 밸브 앞뒤가 끊겨 보이던 원인. 같은 식을 검증 도구도 쓴다.)
 */
export function pidFittingExtent(e, L, W, tType) {
  const t = tType || (e && e.type);
  if (L != null) {
    if (t === 'flange' || t === 'nipple' || t === 'union') return Math.max(0.008, (e.w || 0.05) / 2);
    if (t === 'cap') return Math.max(0.02, (e.w || 0.1) / 2);
    return L;
  }
  const base = Math.max(0.05, Math.min((e.w || 0.2) / 2, 0.115));
  return pidFittingExtent(e, base, W, t);
}

// ── v134 2D 노즐 외곽선 ────────────────────────────────────────────────
//  예전에는 base→tip 얇은 선 한 줄뿐이라, 평면·정면·대각에서 배관 외곽선(두 줄)이 밸브·펌프
//  앞에서 끊기고 노즐만 중심선처럼 붕 떴다(뮤즈 v133 재검증). 이제 배관과 같은 외경 두 줄(±r)을
//  장비 몸통(base)에서 노즐 끝(tip)까지 긋는다 — 배관 벽선이 끝나는 노즐 끝(tip)에서 정확히 만나
//  펌프 외곽/케이싱 경계까지 끊김 없이 이어진다. 중심선(가는 점선)과 노즐 끝 플랜지 틱도 함께.
function drawNozzle2D(sh, e, n, view, sel) {
  if (!n || !n.tip) return;
  const v = normView(view);
  const tip = projectPoint(n.tip, v);
  const base = projectPoint(n.base || n.tip, v);
  const ax = n.axis ? projectPoint(n.axis, v) : [0, 0];
  const dx = tip[0] - base[0], dy = tip[1] - base[1];
  const L = Math.hypot(dx, dy);
  const r = Math.max(0.012, Number(n.r) || 0.03);
  if (L > 0.02) {
    const ux = dx / L, uy = dy / L;
    const px = -uy, py = ux;
    // ① 노즐 외경 두 줄 — 몸통(base, 몸통 외곽 안쪽)에서 노즐 끝(tip)까지
    sh.l(LAYERS.PIPE, [base[0] + px * r, base[1] + py * r], [tip[0] + px * r, tip[1] + py * r], { sel });
    sh.l(LAYERS.PIPE, [base[0] - px * r, base[1] - py * r], [tip[0] - px * r, tip[1] - py * r], { sel });
    // ② 중심선 — 가는 점선
    sh.l(LAYERS.PIPE_C, base, tip, { sel, thin: true, lt: 'center', dash: [0.30, 0.06, 0.06, 0.06] });
    // ③ 노즐 끝 플랜지 — 배관·밸브 플랜지와 맞닿는 수직 틱(용접 노즐은 플랜지 없음)
    if (n.conn !== 'weld') {
      const fr = Math.max(r * 1.5, Math.min(0.09, r * 1.95));
      sh.l(LAYERS.EQUIP, [tip[0] + px * fr, tip[1] + py * fr], [tip[0] - px * fr, tip[1] - py * fr], { sel, thin: true });
    }
    // ④ 기존 중심 얇은 선 유지(base→tip)
    sh.l(LAYERS.EQUIP, base, tip, { thin: true, sel });
    return;
  }
  // 이 보기에서 깊이 방향(점) — 위·아래 노즐은 평면에서 작은 단면 원, 그 밖에는 짧은 표시선(0길이 선 금지)
  const al = Math.hypot(ax[0], ax[1]);
  if (v === 'top') sh.c(LAYERS.EQUIP, tip, 0.028, { thin: true, sel });
  else if (al > 0.05) sh.l(LAYERS.EQUIP, [tip[0] - (ax[0] / al) * 0.12, tip[1] - (ax[1] / al) * 0.12], tip, { thin: true, sel });
}

// ── v136 깊이 방향 부속 단면 기호 펼침 ──────────────────────────────────────
// 측면·정면에서 유로가 깊이 방향이면 여러 밸브·스트레이너·플랜지가 한 점에 접혀
// 단면 기호가 서로(그리고 펌프 같은 장비 원과) 겹쳐 읽기 어렵다(뮤즈 v135 재검증).
// 같은 자리(5cm 안)에 2개 이상 겹친 부속은 깊이 순서대로 왼쪽으로 나란히 펼치고,
// 각 기호에서 실제 배관 축(anchor)까지 얇은 점선 지시선을 긋는다.
function sectionStackOffsets(eqs, view) {
  const v = normView(view);
  const items = [];
  (eqs || []).forEach((e) => {
    if (!e || !isFittingType(e.type)) return;
    if (INSTR_FAM.has(e.type) || e.type === 'elbow' || e.type === 'elbow45' || e.type === 'tee' || e.type === 'support' || e.type === 'cap') return;
    let k = 1;
    try { k = fittingProjK(e, v); } catch (err) { k = 1; }
    if (!(k < 0.35)) return;
    const c = projectPoint(e, v);
    const dep = v === 'front' ? (Number(e.z) || 0) : v === 'side' ? (Number(e.x) || 0) : (Number(e.y) || 0);
    items.push({ e, c, dep });
  });
  const out = new Map();
  const groups = [];
  items.forEach((it) => {
    const g = groups.find((G) => Math.hypot(G[0].c[0] - it.c[0], G[0].c[1] - it.c[1]) < 0.05);
    if (g) g.push(it); else groups.push([it]);
  });
  groups.forEach((g) => {
    if (g.length < 2) return;
    g.sort((a, b) => a.dep - b.dep);        // 깊이 먼 것부터 왼쪽으로
    const rMax = Math.max(...g.map((it) => odOf(it.e.bore1 || it.e.bore || '100A') / 2));
    const step = Math.max(0.17, rMax * 2.8);   // v140 — 2.6 → 2.8: 기호 힌트(스템·Y자 다리·링)가 이웃 기호와 붙지 않게
    g.forEach((it, i) => {
      out.set(it.e.id, { dx: -(i + 0.45) * step, dy: 0, step, idx: i, n: g.length, anchor: it.c });
    });
  });
  return out;
}

// ── v134 깊이 방향 부속의 단면 기호 ────────────────────────────────────────
//  측면(또는 정면에서 깊이 방향) 부속은 배관 단면 원으로 그린다. 예전에는 밸브·Y스트레이너·
//  플랜지가 모두 **금색 동심원 하나**로 겹쳐 구분되지 않았다(뮤즈 v133 재검증).
//  이제 종류별 힌트로 구분한다 — 게이트밸브: 위로 뻗은 스템 + 핸들바(T자) · Y스트레이너:
//  45° 아래로 뻗은 Y자 드레인 다리 + 캡 판 + 메시 · 볼: 안쪽 원 + 레버 · 체크: 플래퍼 ·
//  버터플라이: 대각 디스크 · 플랜지·니쁠·유니온: 안쪽 링.
//  중심 십자선은 없앤다 — 배관 중심선·외곽선과 겹쳐 기호와 배관이 서로 묻히던 원인.
function drawSectionFitting(sh, e, c, rr, sel, opt) {
  const o = opt || {};
  const lay = LAYERS.FITTING;
  const t = e.type;
  const r = Math.max(0.02, rr);
  const L = (a, b, op) => sh.l(lay, a, b, Object.assign({ sel }, op || {}));
  // ① v136 — 다른 기호·장비 원 위에 왔을 때도 읽히게, 기호 뒤를 배경색 원으로 덮고(가리기)
  //    펼쳐진 기호면 실제 배관 축(anchor)까지 얇은 점선 지시선을 긋는다.
  if (o.anchor) {
    const an = o.anchor;
    const dxa = an[0] - c[0], dya = an[1] - c[1];
    const La = Math.hypot(dxa, dya) || 1;
    const ux = dxa / La, uy = dya / La;
    const sx = c[0] + ux * r * 1.35, sy = c[1] + uy * r * 1.35;
    sh.l(LAYERS.FITTING, [sx, sy], an, { sel, thin: true, dash: [0.035, 0.03] });
    sh.c(LAYERS.FITTING, an, 0.013, { sel, thin: true });
  }
  if (o.mask !== false && !o.anchor) {
    const mp = [];
    const k = 22;
    // v137 — 가리기 판을 기호 외곽 원(r) 바로 안쪽까지만. 예전 1.55r 판은 이웃한 펌프 외곽 원 호가
    //  지나가는 자리까지 덮어 파란 호가 끊겨 보였다(뮤즈 v136 재검증: 2D 측면 펌프 왼쪽 아래 호).
    // v140 — 페짐(깊이) 기호처럼 옆으로 펠쳐 놓은 기호(o.anchor)는 서로 겹치지 않으니 MASK를 깔다.
    //  펌프 외곽 원 호가 플랜지 이중원 안쪽에서 끊겨 보이던 문제(뮤즈 v139 재검증)를 없앤다.
    const mr = r * 1.05;
    for (let i = 0; i < k; i += 1) {
      const a = (i / k) * Math.PI * 2;
      mp.push([c[0] + Math.cos(a) * mr, c[1] + Math.sin(a) * mr]);
    }
    sh.f(LAYERS.MASK, mp, {});
  }
  // ① 외곽 원 — 배관 외경 단면
  sh.c(lay, c, r, { sel, thick: o.thick == null ? 1 : o.thick });
  if (t === 'valve') {
    // 게이트밸브 — 스템(수직) + 핸들바(T자)
    const hy = c[1] - r * 1.95;
    L([c[0], c[1] - r], [c[0], hy], { thin: true });
    L([c[0] - r * 0.85, hy], [c[0] + r * 0.85, hy], { thin: true });
    L([c[0] - r * 0.45, hy], [c[0] - r * 0.45, hy + r * 0.26], { thin: true });
    L([c[0] + r * 0.45, hy], [c[0] + r * 0.45, hy + r * 0.26], { thin: true });
  } else if (t === 'ball') {
    // 볼밸브 — 안쪽 원(볼) + 위쪽 레버
    sh.c(lay, c, r * 0.42, { sel, thin: true });
    L([c[0], c[1] - r * 0.42], [c[0], c[1] - r * 0.98], { thin: true });
    L([c[0], c[1] - r * 0.98], [c[0] + r * 0.95, c[1] - r * 0.98], { thin: true });
  } else if (t === 'check') {
    // 체크밸브 — 안쪽 원 + 오른쪽 수직 플래퍼
    sh.c(lay, c, r * 0.42, { sel, thin: true });
    L([c[0] + r * 0.42, c[1] - r * 0.62], [c[0] + r * 0.42, c[1] + r * 0.62], { thin: true });
  } else if (t === 'bfly') {
    // 버터플라이 — 안쪽 원 + 대각 디스크
    sh.c(lay, c, r * 0.42, { sel, thin: true });
    const d = Math.SQRT1_2 * r * 0.78;
    L([c[0] - d, c[1] + d], [c[0] + d, c[1] - d], { thin: true });
  } else if (t === 'yvalve') {
    // Y스트레이너 — 45° 아래로 뻗은 드레인 다리 + 끝 캡 판 + 메시 2줄
    const d = Math.SQRT1_2, px = -d, py = d;
    const a0 = [c[0] + d * r * 0.45, c[1] + d * r * 0.45];
    const a1 = [c[0] + d * r * 2.15, c[1] + d * r * 2.15];
    L(a0, a1, { thin: true });
    L([a1[0] + px * r * 0.62, a1[1] + py * r * 0.62], [a1[0] - px * r * 0.62, a1[1] - py * r * 0.62], { thin: true });
    [0.5, 0.72].forEach((k) => {
      const q = [a0[0] + (a1[0] - a0[0]) * k, a0[1] + (a1[1] - a0[1]) * k];
      L([q[0] + px * r * 0.3, q[1] + py * r * 0.3], [q[0] - px * r * 0.3, q[1] - py * r * 0.3], { thin: true });
    });
  } else if (t === 'safety_valve') {
    // 안전밸브 — 위로 스프링 지그재그
    const top = c[1] - r;
    L([c[0], top], [c[0], top - r * 0.3], { thin: true });
    const zig = [];
    for (let i = 0; i <= 5; i += 1) zig.push([c[0] + (i % 2 ? 1 : -1) * r * 0.42, top - r * 0.3 - i * r * 0.3]);
    sh.p(lay, zig, { sel, thin: true });
    L([c[0], top - r * 0.3 - 5 * r * 0.3], [c[0], top - r * 2.1], { thin: true });
  } else if (t === 'steam_trap') {
    // 스팀트랩 — 위로 목 + 둥근 플로트 챔버(공), 덮개 볼트 판 두 줄
    L([c[0], c[1] - r], [c[0], c[1] - r * 1.5], { thin: true });
    sh.c(lay, [c[0], c[1] - r * 2.15], r * 0.72, { sel, thin: true });
    L([c[0] - r * 0.95, c[1] - r * 0.55], [c[0] + r * 0.95, c[1] - r * 0.55], { thin: true });
  } else if (t === 'mov') {
    // MOV 밸브 — 긴 스템 + 위 다이어프램 구동기(둥근 돔 + 테두리 볼트 판)
    L([c[0], c[1] - r], [c[0], c[1] - r * 2.0], { thin: true });
    sh.c(lay, [c[0], c[1] - r * 2.75], r * 1.05, { sel, thin: true });
    L([c[0] - r * 1.05, c[1] - r * 2.15], [c[0] + r * 1.05, c[1] - r * 2.15], { thin: true });
  } else if (t === 'flange' || t === 'nipple' || t === 'union') {
    // 플랜지·니쁠·유니온 — 판 바깥 링을 조금 큰 원으로(배관 외경 원보다 플랜지 외경이 크다)
    sh.c(lay, c, r * 1.16, { sel, thin: true });
    if (t === 'nipple' && e.mount === 'side') sh.c(lay, c, r * 0.72, { sel, thin: true });
  } else if (t === 'socket') {
    // v147 용접 소켓(외벽) — 소켓 외경 원 + 암나사 내경 원 + 나사 이빨 표시
    sh.c(lay, c, r * 1.24, { sel, thin: true });
    sh.c(lay, c, r * 0.76, { sel, thin: true });
    for (let i = 0; i < 4; i += 1) {
      const a = Math.PI / 4 + i * Math.PI / 2;
      L([c[0] + Math.cos(a) * r * 0.76, c[1] + Math.sin(a) * r * 0.76],
        [c[0] + Math.cos(a) * r * 1.24, c[1] + Math.sin(a) * r * 1.24], { thin: true });
    }
  }
}

// ── 2D 평면 부속 — 배관과 같은 이중선으로 (v108) ──────────────
// 사용자 제보(2026-12-08 `34008`·`34010`): ① 티가 노란 1줄 + 원(구형 기호)이라 배관 외곽선이
// 티 자리에서 끊겼다 ② 엘보는 한쪽 다리가 수직일 때 `min(R0,R1)` 로 호를 그려 중심선과 어긋났다
// ③ 밸브 앞뒤 틈은 P&ID에만 메워 2D 평면에는 그대로 남았다.
// 이제 세 부속 모두 **실제 접합면(equipConnectFaces)** 을 투영해 배관과 같은 PIPE 이중선 +
// PIPE-C 중심선으로 잇는다 — 도면에서 부속은 배관의 연속으로 보여야 한다.

/** 이음매 없이 잇는 두 평행 벽선(반폭 rw) */
function pipeWalls(sh, a, b, rw, sel) {
  if (Math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-4) return;
  sh.p(LAYERS.PIPE, offsetPolyline([a, b], rw), { sel });
  sh.p(LAYERS.PIPE, offsetPolyline([a, b], -rw), { sel });
}

/**
 * 2D 평면 티 — 본관(직진 A·B)과 분기지관을 **배관과 같은 이중선**으로.
 *  · 본관은 두 직진 접합면 사이를 중심선 + 이중선으로 끊김 없이 통과시킨다.
 *  · 분기가 화면 밖(수직 라이저)이면 본관 벽선을 끊지 않고 그 위에 라이저 원(od/2)만.
 *  · 성공하면 true, 접합면이 없으면 false(호출자가 예전 기호를 그린다).
 */
function planTee(sh, e, cIn, view, sel) {
  let faces = [];
  try { faces = equipConnectFaces(e) || []; } catch (err) { faces = []; }
  const fa = faces.find((f) => f && f.nid === 'runA');
  const fb = faces.find((f) => f && f.nid === 'runB');
  const fc = faces.find((f) => f && f.nid === 'branch');
  if (!fa || !fb || !fa.tip || !fb.tip) return false;
  const r1 = odOf((fa && fa.bore) || e.bore1 || e.bore || '100A') / 2;
  const r2 = odOf((fc && fc.bore) || e.bore2 || e.bore1 || e.bore || '100A') / 2;
  const p0 = projectPoint(fa.tip, view);
  const p1 = projectPoint(fb.tip, view);
  const runL = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]);
  // 중심은 **두 직진 접합면의 한가운데** — 화면 스냅으로 옮겨진 c 가 아니라 실제 티 몸통 자리
  const c = runL > 1e-6 ? [(p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2] : cIn;

  if (runL > 0.012) {
    // ① 본관 — 중심선 + 이중선. 티 몸통도 배관 벽선 그대로 지나간다(끊김 0)
    if (runL >= 0.12) sh.p(LAYERS.PIPE_C, [p0, p1], { lt: 'center', dash: [0.30, 0.06, 0.06, 0.06], sel, thin: true });
    pipeWalls(sh, p0, p1, r1, sel);
  } else {
    // 본관이 화면 밖(수직 라이저) — 단면 원만
    sh.c(LAYERS.PIPE, c, r1, { sel });
  }

  // ② 분기지관
  const pb = fc && fc.tip ? projectPoint(fc.tip, view) : null;
  const bl = pb ? Math.hypot(pb[0] - c[0], pb[1] - c[1]) : 0;
  if (bl > Math.max(0.02, r2 * 0.6)) {
    const ub = [(pb[0] - c[0]) / bl, (pb[1] - c[1]) / bl];
    // 분기 벽선은 본관 **바깥 벽**(z = c ± r1)에서 시작한다 — 본관 내부까지 파고들지 않게
    const u = runL > 1e-6 ? [(p1[0] - p0[0]) / runL, (p1[1] - p0[1]) / runL] : [1, 0];
    const nb = Math.abs(ub[0] * -u[1] + ub[1] * u[0]);     // 분기 방향의 본관 수직 성분
    const d0 = nb > 0.2 ? r1 / nb : r1;
    const st = [c[0] + ub[0] * d0, c[1] + ub[1] * d0];
    if (bl >= 0.12) sh.p(LAYERS.PIPE_C, [c, pb], { lt: 'center', dash: [0.30, 0.06, 0.06, 0.06], sel, thin: true });
    pipeWalls(sh, st, pb, r2, sel);
  } else if (runL > 0.012) {
    // 화면 밖(수직) 분기 — 본관 벽선은 통과시키고 그 위에 라이저 원(od/2)
    sh.c(LAYERS.PIPE, c, r2, { sel });
    sh.l(LAYERS.PIPE_C, [c[0] - r2 * 1.15, c[1]], [c[0] + r2 * 1.15, c[1]], { thin: true, sel });
    sh.l(LAYERS.PIPE_C, [c[0], c[1] - r2 * 1.15], [c[0], c[1] + r2 * 1.15], { thin: true, sel });
  }
  return true;
}

/**
 * 2D 엘보 — 두 접합면에 **접하는 호**를 그린다 (v108).
 *  · 예전: 호를 엘보의 3D 위치(두 다리 중심선 교점)에 중심을 두고 그려, 호 끝의 접선이 다리와
 *    수직이 되어 배관과 어긋나 보였다(사용자 `34010`). 아래한 `R=min(R0,R1)` 은 수직 다리에서 더 나빠졌다.
 *  · 지금: 두 접합면에 수직인 평면이 만나는 **3D 호 중심**을 구해, 중심선·바깥벽·안쪽벽을
 *    동심원으로 그린다 — 호 끝이 배관 벽 끝에 정확히 닿고 접선이 다리와 일치한다.
 *  · 한쪽 다리가 화면 버임(수직)이거나 두 반지름이 크게 다르면 다리별 이중선 + 관절/라이저 원.
 */
function planElbow(sh, e, c, view, od, sel) {
  const rw = od / 2;
  let faces = [];
  try { faces = equipConnectFaces(e) || []; } catch (err) { faces = []; }
  const legs = () => {
    faces.forEach((f) => {
      if (!f || !f.tip) return;
      const p = projectPoint(f.tip, view);
      const R = Math.hypot(p[0] - c[0], p[1] - c[1]);
      if (R < Math.max(0.01, rw * 0.5)) return;
      if (R >= 0.12) sh.p(LAYERS.PIPE_C, [c, p], { lt: 'center', dash: [0.30, 0.06, 0.06, 0.06], sel, thin: true });
      pipeWalls(sh, c, p, rw, sel);
    });
    sh.c(LAYERS.PIPE, c, rw, { sel });
  };
  if (faces.length < 2 || !faces[0].tip || !faces[1].tip) {
    sh.c(LAYERS.PIPE, c, rw, { sel });
    return;
  }
  const f0 = faces[0], f1 = faces[1];
  // 호 중심(3D): 각 접합면에서 다리 방향에 수직인 평면위의 점 — 두 면이 서로 만나는 곳
  let q3 = null;
  try {
    const n0 = f0.axis, n1 = f1.axis;
    if (n0 && n1) {
      const l0 = Math.hypot(n0.x, n0.y, n0.z) || 1;
      const l1 = Math.hypot(n1.x, n1.y, n1.z) || 1;
      const u0 = { x: n0.x / l0, y: n0.y / l0, z: n0.z / l0 };
      const u1 = { x: n1.x / l1, y: n1.y / l1, z: n1.z / l1 };
      const dx = f1.tip.x - f0.tip.x, dy = f1.tip.y - f0.tip.y, dz = f1.tip.z - f0.tip.z;
      const cc = u0.x * u1.x + u0.y * u1.y + u0.z * u1.z;
      const den = 1 - cc * cc;
      if (den > 0.05) {
        const dd = dx * u1.x + dy * u1.y + dz * u1.z;
        const beta = dd / den;
        const alpha = -cc * beta;
        q3 = {
          x: f0.tip.x + u0.x * alpha + u1.x * beta,
          // v1.0.21 — y 를 0 으로 클램프하지 않는다: 바닥 가까이서 아래로 꺾인 엘보의
          //  호 중심이 0 으로 찌그러지며 정면·측면에서 호가 배관과 어긋났다(사용자 `34118`).
          y: f0.tip.y + u0.y * alpha + u1.y * beta,
          z: f0.tip.z + u0.z * alpha + u1.z * beta,
        };
      }
    }
  } catch (err) { q3 = null; }
  if (q3) {
    // v1.0.22 — 호를 **3D로** 샘플링해 뷰마다 투영한다(사용자 `34137`·`34139`·`34143`).
    //  · 평면·정면·측면에서는 정투영이라 지금까지의 2D 정원 호와 같은 결과지만,
    //    좌대각·우대각(등각)에서는 3D 원호가 **타원**으로 보여야 배관 벽선(2D 수직 ±rw)과
    //    끊기지 않고 벽이 바깥으로 튀지 않는다. 45° 엘보도 반경비 검사 없이 같은 호로 그린다.
    const p0 = projectPoint(f0.tip, view);
    const p1 = projectPoint(f1.tip, view);
    const v0 = { x: f0.tip.x - q3.x, y: f0.tip.y - q3.y, z: f0.tip.z - q3.z };
    const v1 = { x: f1.tip.x - q3.x, y: f1.tip.y - q3.y, z: f1.tip.z - q3.z };
    const r0 = Math.hypot(v0.x, v0.y, v0.z);
    const r1 = Math.hypot(v1.x, v1.y, v1.z);
    const R = (r0 + r1) / 2;
    if (r0 > 0.02 && r1 > 0.02 && Math.abs(r0 - r1) <= Math.max(0.012, R * 0.25)) {
      const u0 = { x: v0.x / r0, y: v0.y / r0, z: v0.z / r0 };
      const u1 = { x: v1.x / r1, y: v1.y / r1, z: v1.z / r1 };
      const cs = Math.max(-1, Math.min(1, u0.x * u1.x + u0.y * u1.y + u0.z * u1.z));
      const ang = Math.acos(cs);
      if (ang > 0.08 && ang < Math.PI * 0.95) {
        // u0·u1 이 정확히 직교하지 않아도(투영 오차·45° 엘보) 매끈하게 — u1 을 u0 에 직교화
        let w = { x: u1.x - u0.x * cs, y: u1.y - u0.y * cs, z: u1.z - u0.z * cs };
        const wl = Math.hypot(w.x, w.y, w.z);
        if (wl > 1e-6) {
          w = { x: w.x / wl, y: w.y / wl, z: w.z / wl };
          const n = Math.max(8, Math.min(28, Math.ceil(ang / (Math.PI / 36))));
          const cPts = [];
          for (let i = 0; i <= n; i += 1) {
            const th = (ang * i) / n;
            const ct = Math.cos(th), st = Math.sin(th);
            cPts.push(projectPoint({
              x: q3.x + R * (u0.x * ct + w.x * st),
              y: q3.y + R * (u0.y * ct + w.y * st),
              z: q3.z + R * (u0.z * ct + w.z * st),
            }, view));
          }
          // 투영된 호의 길이·벽 오프셋이 무너지지 않는지(호가 화면 밖으로 눌린 경우) 확인
          let plen = 0;
          for (let i = 1; i < cPts.length; i += 1) plen += Math.hypot(cPts[i][0] - cPts[i - 1][0], cPts[i][1] - cPts[i - 1][1]);
          const chord = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]);
          let dev = 0;                                  // 현(직선)에서 벗어난 최대 거리
          for (const q of cPts) {
            if (chord > 1e-6) dev = Math.max(dev, segDist2D(q, p0, p1));
            else dev = Math.max(dev, Math.hypot(q[0] - p0[0], q[1] - p0[1]));
          }
          if (plen > 0.02 && plen < chord * 3.2 + 0.05) {
            // 화면과 나란히 서서 직선으로 보이는 경우만 직관처럼 — 호의 짧은 현 대비 처짐으로 판단한다
            //  (예전 `dev < rw*0.3` 은 45° 엘보·작은 관경을 직선으로 뭉개 버렸다 — 사용자 `34143`)
            if (dev < Math.max(0.0015, chord * 0.02)) {
              // 엘보가 화면과 나란히 서서 직선으로 보이는 경우 — 직관과 같이 곧은 이중선
              if (chord >= 0.12) sh.p(LAYERS.PIPE_C, [p0, p1], { lt: 'center', dash: [0.30, 0.06, 0.06, 0.06], sel, thin: true });
              pipeWalls(sh, p0, p1, rw, sel);
              return;
            }
            // 중심선은 3D 호 그대로, 벽선은 **2D 수직 법선 ±rw**로 오프셋 — 직관 벽선과 정확히 맞물린다
            const qp = projectPoint(q3, view);
            let minR = Infinity;
            for (const q of cPts) minR = Math.min(minR, Math.hypot(q[0] - qp[0], q[1] - qp[1]));
            // 호 양 끝은 접합면 자리 그대로 — 직관 벽선과 같은 점에서 시작한다
            if (Math.hypot(cPts[0][0] - p0[0], cPts[0][1] - p0[1]) < 0.006) cPts[0] = [p0[0], p0[1]];
            if (Math.hypot(cPts[cPts.length - 1][0] - p1[0], cPts[cPts.length - 1][1] - p1[1]) < 0.006) cPts[cPts.length - 1] = [p1[0], p1[1]];
            // ── v1.0.23 (사용자 `34146`) — 45° 엘보 벽선 X자 꼬임·수염 ────────────────────
            //  · 접합면 벽점(w0·w1)은 직관 벽선과 **같은 법선 규칙**(-dy,dx)으로 정확히 잡고, 유로 축
            //    (f.axis)의 투영으로 방향만 맞춘다. 예전 fixEnd 는 arr 의(뒤집힌) 점과 거리를 비교해
            //    좌/우를 골라, 호가 눌린 45° 에서 벽선 끝이 반대편에 붙어 엇갈렸다.
            //  · 호 벽선은 점별 **단위 법선** ±rw. 예전 offsetPolyline 은 모서리 miter 를 최대 4×rw 까지
            //    늘려, 눌린 45° 호에서 벽선이 배관 밖으로 삐져나온 수염이 됐다.
            //  · 투영 반지름이 관 반지름 이하(내접)이거나, 벽선이 중심선 진행과 반대로 가거나, 스스로
            //    교차하면 꼬인 점을 버리고 접합면 벽점 두 개를 잇는 **miter 1점**(없으면 직선)으로 마감한다.
            const nPts = cPts.length;
            const dirAt = (i) => {
              const a = cPts[Math.max(0, i - 1)], b = cPts[Math.min(nPts - 1, i + 1)];
              const dx = b[0] - a[0], dy = b[1] - a[1];
              const l = Math.hypot(dx, dy) || 1;
              return [dx / l, dy / l];
            };
            const off = (sgn) => {
              // 접합면 벽점 — offsetPolyline 과 같은 법선 규칙, 방향만 유로 축에 맞춘다
              const face = (i, f) => {
                let [tx, ty] = dirAt(i);
                let ax = null;
                try { ax = f && f.axis ? projectPoint(f.axis, view) : null; } catch (err) { ax = null; }
                if (ax) {
                  const al = Math.hypot(ax[0], ax[1]);
                  if (al > 0.2) {
                    const ux = ax[0] / al, uy = ax[1] / al;
                    if (ux * tx + uy * ty < 0) { tx = -ux; ty = -uy; } else { tx = ux; ty = uy; }
                  }
                }
                const c0 = cPts[i];
                return [c0[0] - ty * sgn * rw, c0[1] + tx * sgn * rw];
              };
              const w0 = face(0, f0);
              const w1 = face(nPts - 1, f1);
              // 꼬임 대신 꼭짓점 1점 — 두 접합면 벽점에서 각 다리 벽선 방향으로 연장한 교차점
              const miter = () => {
                const d0 = dirAt(0);                                  // 시작 접합면 → 엘보 안쪽
                const e1 = dirAt(nPts - 1);
                const d1 = [-e1[0], -e1[1]];                          // 끝 접합면 → 엘보 안쪽
                const den = d0[0] * d1[1] - d0[1] * d1[0];
                if (Math.abs(den) < 1e-3) return [w0, w1];
                const bx = w1[0] - w0[0], by = w1[1] - w0[1];
                const tt = (bx * d1[1] - by * d1[0]) / den;
                const uu = (bx * d0[1] - by * d0[0]) / den;
                if (!(tt > 0 && uu > 0) || tt > rw * 2.5 || uu > rw * 2.5) return [w0, w1];
                return [w0, [w0[0] + d0[0] * tt, w0[1] + d0[1] * tt], w1];
              };
              // 이 오프셋이 호 중심(qp) 쪽(안쪽 벽)인가 — 호 중간점의 법선 방향으로 판단
              let inward = false;
              {
                const mid = Math.min(nPts - 1, Math.max(0, Math.floor(nPts / 2)));
                const [tx, ty] = dirAt(mid);
                const vx = qp[0] - cPts[mid][0], vy = qp[1] - cPts[mid][1];
                inward = ((-ty) * vx + tx * vy) * sgn > 0;
              }
              // 내접 — 투영 반지름이 관 반지름 이하라 안쪽 벽선이 반드시 뒤집힌다
              if (inward && minR <= rw * 1.02) return miter();
              // v127 — 등각(좌대각·우대각)도 호를 따라 부드러운 벽선으로 그린다.
              //  예전(v122)에는 등각에서 곧바로 miter() 로 가, 타원 호(중심선) 안에 뾰족한 V자 벽선이 겹쳐
              //  "중복 호"처럼 뭉개졌다(사용자 2026-12-17 첫 캡처). 아래의 역행 점 제거·자기 교차 검사로
              //  꼬이면 그때만 miter 로 돌아간다.
              const raw = [];
              for (let i = 0; i < nPts; i += 1) {
                const [tx, ty] = dirAt(i);
                raw.push([cPts[i][0] - ty * sgn * rw, cPts[i][1] + tx * sgn * rw]);
              }
              raw[0] = w0;
              raw[nPts - 1] = w1;
              // 역행 점 제거 — 벽선 선분이 중심선 진행과 반대로 가면 꼬인 것(반전점)
              const keep = [raw[0]];
              for (let i = 1; i < nPts - 1; i += 1) {
                const pv = keep[keep.length - 1];
                const dx = raw[i][0] - pv[0], dy = raw[i][1] - pv[1];
                const dl = Math.hypot(dx, dy);
                if (dl < 1e-6) continue;
                const [cx, cy] = dirAt(i);
                if ((dx * cx + dy * cy) / dl <= 0.05) continue;
                keep.push(raw[i]);
              }
              keep.push(raw[nPts - 1]);
              // 끝 구간도 앞으로 가는가 · 스스로 교차하지 않는가
              let ok = keep.length >= 2;
              if (ok) {
                const a = keep[keep.length - 2], b = keep[keep.length - 1];
                const dx = b[0] - a[0], dy = b[1] - a[1];
                const dl = Math.hypot(dx, dy);
                const [cx, cy] = dirAt(nPts - 1);
                ok = dl > 1e-6 && (dx * cx + dy * cy) / dl > 0.05;
              }
              for (let i = 1; ok && i < keep.length; i += 1) {
                for (let j = i + 2; j < keep.length; j += 1) {
                  if (i === 1 && j === keep.length - 1) continue;
                  if (segmentsCross2D(keep[i - 1], keep[i], keep[j - 1], keep[j])) { ok = false; break; }
                }
              }
              return ok ? keep : miter();
            };
            if (plen >= 0.12) sh.p(LAYERS.PIPE_C, cPts, { lt: 'center', dash: [0.30, 0.06, 0.06, 0.06], sel, thin: true });
            sh.p(LAYERS.PIPE, off(1), { sel });
            sh.p(LAYERS.PIPE, off(-1), { sel });
            return;
          }
        }
      }
    }
  }
  legs();
}

/**
 * 2D 평면(이중선) 부속의 접합면 → 심볼 가장자리 틈을 배관 벽 + 중심선으로 메운다 (v108).
 *  · v106의 `bridgeFitting`은 P&ID(단선)용 1줄 — 평면은 배관 반폭(od/2) 두 벽선 + 중심선.
 *  · 심볼 안쪽은 덮지 않는다(심볼 반길이 `ext` 바깥만) — 기호가 배관에 묻히지 않게.
 */
function bridgeFittingPlan(sh, e, c, A, ext, view, sel, rw) {
  const t = e.type;
  if (INSTR_FAM.has(t) || t === 'safety_valve') return;      // 계기·안전밸브는 배관 위 표시
  if (t === 'tee' || t === 'elbow' || t === 'elbow45' || t === 'cap') return;   // 자체 이중선
  let faces = [];
  try { faces = equipConnectFaces(e) || []; } catch (err) { faces = []; }
  if (faces.length < 2) return;
  faces.forEach((f) => {
    if (!f || !f.tip) return;
    const p = projectPoint(f.tip, view);
    const rx = p[0] - c[0], ry = p[1] - c[1];
    const s = rx * A[0] + ry * A[1];                        // 유로 축 방향 거리
    const off = Math.abs(rx * A[1] - ry * A[0]);             // 축에서 벗어난 거리
    if (!Number.isFinite(s)) return;
    if (off > Math.max(0.02, rw * 0.6)) return;              // 배관에서 비켜 난 부속 — 보이는 틈이 없다
    if (Math.abs(s) <= ext + 0.004) return;                  // 심볼이 이미 접합면에 닿는다
    const fw = odOf(f.bore || e.bore || e.bore1 || '100A') / 2;
    const sg = s < 0 ? -1 : 1;
    const a = [c[0] + A[0] * ext * sg, c[1] + A[1] * ext * sg];
    // v127 — 심볼 가장자리 ↔ 접합면 틈은 **벽선만** 잇는다(중심선 조각이 밸브 기호 위를 가로질러
    //  뭉개지던 것 제거).
    pipeWalls(sh, a, p, fw, sel);
  });
}

function planFitting(sh, occ, e, sel, view, segs2d, opt) {
  const o = opt || {};
  const t = e.type;
  const v = normView(view);
  let A = fittingAxis2D(e, v);
  let c = projectPoint(e, v);
  // 도면 표시용 스냅 — 부속을 배관 중심선 위로(유로 방향이 같은 때만)
  if (!INSTR_FAM.has(t) && t !== 'elbow' && t !== 'elbow45' && fittingInPlane(e, v)) {
    const sn = snapToPipe2D(c, A, segs2d);
    if (sn) {
      // v108 — **수직 방향으로만** 배관 위에 올린다. 축 방향까지 스냅하면 인라인 부속이
      // 배관 끝(=접합면)으로 끌려가 기호가 반길이만큼 비켜 앉는다(밸브 앞뒤 틈 오측정).
      const dx = sn.c[0] - c[0], dy = sn.c[1] - c[1];
      const along = dx * A[0] + dy * A[1];
      c = [sn.c[0] - A[0] * along, sn.c[1] - A[1] * along];
      A = sn.a;
    }
  }
  const ax = A;
  const az = [-A[1], A[0]];
  const at = (a, b) => [c[0] + ax[0] * a + az[0] * b, c[1] + ax[1] * a + az[1] * b];
  const bore = e.bore1 || e.bore || '100A';
  const od = odOf(bore);
  // 도면 심볼은 실치수(면간거리)와 무관하게 작게 — CAD 심볼처럼
  // v127 — 큰 관경(150A 이상)에서 기호 높이가 배관 이중선(±od/2) 안에 묻히던 것을 키웠다.
  //  (길이 L 은 예전 그대로 — 늘리면 접합면과 벽선이 벌어진다)
  const L = Math.max(0.05, Math.min((e.w || 0.2) / 2, 0.115));
  const W = Math.max(0.03, Math.min(Math.max((e.d || od) / 2, od * 0.85), 0.11));
  const lay = LAYERS.FITTING;
  // v134: 유로가 이 보기에서 깊이 방향이면 종류별 힌트가 있는 단면 기호(drawSectionFitting)로 —
  //  측면에서 게이트밸브(스템·핸들바)와 Y스트레이너(Y자 드레인 다리)가 구분된다.
  if (fittingProjK(e, v) < 0.35 && !INSTR_FAM.has(t) && t !== 'elbow' && t !== 'elbow45' && t !== 'tee') {
    const so = o.secOff && o.secOff.get(e.id);
    const cc = so ? [c[0] + so.dx, c[1] + so.dy] : c;
    drawSectionFitting(sh, e, cc, Math.max(0.03, od / 2), sel, so ? { anchor: c, stack: so } : undefined);
    return;
  }
  // v147 — 외벽 용접 소켓·니쁠: 배관 외벽 접합점(c)에서 바깥 법선(A) 방향으로 길이만큼 뻘는다
  if ((t === 'socket' || t === 'nipple') && e.mount === 'side') {
    const Lw = Math.max(0.03, Number(e.w) || (t === 'socket' ? socketDims(bore).len : wallNippleLen(bore)));
    const rw = Math.max(0.012, (Number(e.h) || od) / 2);
    sh.l(lay, at(0, -rw * 1.28), at(0, rw * 1.28), { sel, thick: 1 });          // 용접 자리(콜라)
    sh.l(lay, at(0, -rw), at(Lw, -rw), { sel });                                 // 몸통 벽선
    sh.l(lay, at(0, rw), at(Lw, rw), { sel });
    sh.l(lay, at(Lw, -rw), at(Lw, rw), { sel, thick: 1 });                       // 끝단
    sh.l(lay, at(0, 0), at(Lw, 0), { sel, thin: true, lt: 'center', dash: [0.06, 0.04] });
    if (t === 'socket') {
      // 암나사 구멍(끝단 절반) + 나사산 틱
      sh.l(lay, at(Lw * 0.42, -rw * 0.58), at(Lw, -rw * 0.58), { sel, thin: true });
      sh.l(lay, at(Lw * 0.42, rw * 0.58), at(Lw, rw * 0.58), { sel, thin: true });
      for (let i = 0; i < 3; i += 1) {
        const x = Lw * (0.55 + 0.15 * i);
        sh.l(lay, at(x, -rw * 0.58), at(x, rw * 0.58), { sel, thin: true });
      }
    } else {
      // 바깥 수나사(끝단 쪽) 틱
      for (let i = 0; i < 4; i += 1) {
        const x = Lw * (0.55 + 0.12 * i);
        sh.l(lay, at(x, -rw), at(x, rw), { sel, thin: true });
      }
    }
    return;
  }
  // 심볼이 유로 축으로 뻗는 반길이 — 접합면(±w/2)보다 짧으면 그 틈을 선으로 잇는다.
  const ext = pidFittingExtent(e, L, W, t);
  if (o.bridge) bridgeFitting(sh, e, c, ax, ext, v, sel);
  // v108 — 2D 평면은 이중선이다: 심볼 가장자리 ↔ 접합면 틈을 **배관 벽 + 중심선**으로 메운다
  else bridgeFittingPlan(sh, e, c, ax, ext, v, sel, od / 2);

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
      // v145 — 스팀트랩: 보우타이 + 위쪽 둥근 플로트 챔버 · MOV: 보우타이 + 긴 스템 + 넓은 구동기 원
      if (t === 'steam_trap') {
        sh.l(lay, at(0, 0), at(0, W * 1.5), { sel });
        sh.c(lay, at(0, W * 2.25), W * 0.72, { sel });
        sh.l(lay, at(-W * 0.95, W * 0.55), at(W * 0.95, W * 0.55), { thin: true, sel });
      }
      if (t === 'mov') {
        sh.l(lay, at(0, 0), at(0, W * 1.8), { sel });
        sh.c(lay, at(0, W * 2.65), W * 1.05, { sel });
        sh.l(lay, at(-W * 1.05, W * 1.95), at(W * 1.05, W * 1.95), { thin: true, sel });
      }
    }
  } else if (t === 'reducer') {
    const r1 = odOf(e.bore1 || bore) / 2, r2 = odOf(e.bore2 || bore) / 2;
    sh.p(lay, [at(-L, -r1), at(-L, r1), at(L, r2), at(L, -r2)], { closed: true, sel });
  } else if (t === 'tee') {
    // v108 — 실제 3개 접합면(본관 A·B, 분기)을 투영해 배관과 **같은 이중선**으로 잇는다.
    if (!planTee(sh, e, c, v, sel, at, L)) {
      const br = teeBranch(e);
      sh.l(lay, at(-L, 0), at(L, 0), { sel, thick: 1 });
      const inPlane = v === 'top' ? (br === 'front' || br === 'back') : (br === 'up' || br === 'down');
      if (inPlane) {
        const sgn = v === 'top' ? (br === 'front' ? 1 : -1) : (br === 'up' ? -1 : 1);
        sh.l(lay, at(0, 0), at(0, sgn * Math.max(0.12, W * 2)), { sel, thick: 1 });
      } else {
        sh.c(lay, c, od / 2, { sel });
      }
    }
  } else if (t === 'elbow' || t === 'elbow45') {
    // v108 — 두 다리가 모두 평면 안이고 길이가 같을 때만 이중선 호,
    //  한쪽이 수직이거나 길이가 크게 다르면 다리별 이중선 + 관절/라이저 원(사용자 `34010`).
    planElbow(sh, e, c, v, od, sel);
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
    if (sel) putText(sh, occ, LAYERS.TEXT, [c[0] + rr + 0.05, c[1] - rr - 0.13], tag, 0.075, { sel });
  } else {
    sh.c(lay, c, Math.max(0.03, W), { sel });
  }

  // 이름표 없음 — 도면에는 기호만(v104)
}

// ── P&ID — 2D 평면 그대로의 **단선 + 기호** (v105 → v106) ──────────────────────
// 사용자 지시(2026-12-08): "2d를 그냥 선으로 바꾸고 기호만 넣으면 되는데 이게 뭐야",
//  "이렇게 선이랑 기호 장비만 그리면 되는데", "Iso는 두꺼운 관으로 p&id만 선으로 그리고".
// v106 추가 지시(같은 날 캡처 `33984`·`33986`): **"펌프 방향 또 왜이래 / 그리고 배관도 안 이어져 있고 /
//  치수는 어디갔어 / 방향키랑 정면 측면은 왜 없고"** →
//  ① 밸브·레듀샤·플랜지·노즐 접합면까지 배관 선을 빈틈없이 잇는다(단선에서 드러난 틈).
//  ② 펌프는 2D 평면과 **같은 코드(planBody)** 로 그려 흡입·토출·회전 방향을 100% 맞춘다.
//  ③ 바깥 길이 치수(CAD 스타일)를 되살린다 — 글자는 치수 숫자뿐.
//  ④ 평면뿐 아니라 **정면·측면·좌대각·우대각** 보기도 같은 규칙으로 그린다.
//  · 좌표는 2D 평면과 같은 정투영(기본 가로 X · 세로 Z)이고, 보기를 바꾸면 같은 투영 규칙을 따른다.
//  · 배관은 외경 이중선·중심선 없이 **1줄 실선**, 장비는 얇은 외곽선 + 내부 기호.
//  · 배관명·관경·EL/BOP·장비 태그·흐름 화살표는 여전히 쓰지 않는다.
const PID_LINE = 0.05;         // 라이저(위·아래로만 선 배관) 표시 원 반지름

/** 배관 진행축(주 축) — 예전 계통도 머리말용. P&ID는 이제 2D 평면 좌표를 쓰므로 배치에 쓰지 않는다. */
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

/** 3D 점 → P&ID 좌표 — 2D 평면과 같은 정투영(기본: 가로 X · 세로 Z) */
const pidP = (q, view) => projectPoint(q, view || 'top');

/**
 * 부속 양쪽 접합면과 심볼 사이의 틈을 배관 선으로 메운다 (v106).
 *  · 밸브 심볼은 CAD 기호라 면간거리(±w/2)보다 짧다(±0.115m 한계) — 단선에서는 그 틈이
 *    배관이 끊어진 것처럼 보였다(사용자 `33986`: 밸브 앞뒤·위아래가 떠 있음).
 *  · 접합면에서 심볼 가장자리까지만 잇는다 — 심볼 위로 선이 지나가지는 않는다.
 */
function bridgeFitting(sh, e, c, A, ext, view, sel) {
  if (INSTR_FAM.has(e.type) || e.type === 'safety_valve') return;   // 계기·안전밸브는 배관 위 표시
  let faces = [];
  try { faces = equipConnectFaces(e) || []; } catch (err) { faces = []; }
  if (!faces.length) return;
  faces.forEach((f) => {
    if (!f || !f.tip) return;
    const p = projectPoint(f.tip, view);
    const rx = p[0] - c[0], ry = p[1] - c[1];
    const s = rx * A[0] + ry * A[1];                           // 유로 축 방향 거리
    const perp = Math.abs(rx * A[1] - ry * A[0]);              // 축에서 벗어난 거리
    if (!Number.isFinite(s)) return;
    if (perp > 0.02) return;                                   // 배관에서 비켜 난 부속 — 보이는 틈이 없다
    if (Math.abs(s) <= ext + 0.004) return;                    // 심볼이 이미 접합면에 닿는다
    const sg = s < 0 ? -1 : 1;
    sh.l(LAYERS.PIPE, [c[0] + A[0] * ext * sg, c[1] + A[1] * ext * sg], p, { sel });
  });
}

/**
 * v1.0.21 — 길이 치수는 **일직선으로 이어진 배관을 하나로 합쳐 총 기장 1개**로 뽑는다.
 *  사용자(2026-12-09): "배관을 두개합쳐서 일직선이면 총 기장만 나와야지 이어붙인곳 치수가 나오면 안돼"
 *  · 합치는 조건: 방향차 1° 이내 · 같은 관경 · 그 이음매에 부속(엘보·티·레듀셔·밸브·플랜지 등)이나
 *    다른 배관의 분기가 없다.
 *  · 합치는 두 경우: ① 한 배관 폴리라인의 연속 구간 ② 서로 다른 두 배관의 끝점(3cm 이내) 맞대기
 * @returns [{ a, b, u, L, bore, pids }]
 */
function pipeDimRuns(lines, eqs, view) {
  const TOL = 0.03;
  const ANG = 1 * Math.PI / 180;
  const sameDir = (u, v) => Math.abs(Math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])) < ANG;
  // 부속·노즐의 접합면 자리 — 여기서는 이어 붙이지 않는다
  const blocks = [];
  (eqs || []).forEach((e) => {
    if (!e) return;
    let list = [];
    try { list = isFittingType(e.type) ? (equipConnectFaces(e) || []) : (equipNozzles(e) || []); } catch (err) { list = []; }
    list.forEach((f) => {
      const t = f && (f.tip || f.p);
      if (!t) return;
      const p = projectPoint(t, view);
      if (Number.isFinite(p[0]) && Number.isFinite(p[1])) blocks.push(p);
    });
  });
  const nearBlock = (p) => blocks.some((q) => Math.hypot(q[0] - p[0], q[1] - p[1]) <= TOL);
  const thirdAt = (p, ids) => (lines || []).some((ln) => {
    if (ids.includes(ln.pipe.id)) return false;
    return ln.pts.some((q) => Math.hypot(q[0] - p[0], q[1] - p[1]) <= TOL);
  });

  // ── ① 배관 하나 안에서 연속 일직선 합치기
  const runs = [];
  (lines || []).forEach((ln) => {
    const pts = ln.pts || [];
    const p3 = ln.p3 || null;             // v122 — 같은 자리의 3D 점(치수는 3D 실제 길이로 적는다)
    let cur = null;
    for (let i = 1; i < pts.length; i += 1) {
      const a = pts[i - 1], b = pts[i];
      const L = Math.hypot(b[0] - a[0], b[1] - a[1]);
      const a3 = p3 && p3[i - 1] ? p3[i - 1] : null;
      const b3 = p3 && p3[i] ? p3[i] : null;
      if (L < 0.02) { cur = null; continue; }
      const u = [(b[0] - a[0]) / L, (b[1] - a[1]) / L];
      if (cur) {
        const joint = cur.b;
        const broken = nearBlock(joint) || thirdAt(joint, [ln.pipe.id]);
        if (sameDir(cur.u, u) && !broken) {
          cur.b = b;
          cur.b3 = b3;
          cur.L = Math.hypot(cur.b[0] - cur.a[0], cur.b[1] - cur.a[1]);
          continue;
        }
        runs.push(cur);
      }
      cur = { a, b, u, L, bore: ln.pipe.bore, pids: [ln.pipe.id], a3, b3 };
    }
    if (cur) runs.push(cur);
  });

  // ── ② 서로 다른 배관이 일직선으로 맞대어 있으면 합치기
  let go = true;
  while (go) {
    go = false;
    outer: for (let i = 0; i < runs.length; i += 1) {
      for (let j = 0; j < runs.length; j += 1) {
        if (i === j) continue;
        const A = runs[i], B = runs[j];
        if (A.bore !== B.bore) continue;
        if (Math.hypot(A.b[0] - B.a[0], A.b[1] - B.a[1]) > TOL) continue;
        if (!sameDir(A.u, B.u)) continue;
        if (nearBlock(A.b)) continue;                       // 밸브·플랜지·티 등이 끼어 있으면 그대로
        if (thirdAt(A.b, A.pids.concat(B.pids))) continue;  // 세 번째 배관이 분기
        const merged = {
          a: A.a, b: B.b, u: A.u, bore: A.bore,
          L: Math.hypot(B.b[0] - A.a[0], B.b[1] - A.a[1]),
          pids: A.pids.concat(B.pids),
          a3: A.a3, b3: B.b3,
        };
        runs[i] = merged;
        runs.splice(j, 1);
        go = true;
        break outer;
      }
    }
  }
  // v122 — 치수 숫자는 **3D 실제 길이**로 적는다. 대각(ISO) 보기에서는 수직관 1,000mm 가
  //  화면에서 816mm 로 줄어 보이는데, 그 값을 치수로 적으면 현장에서 잘못 잰다(사용자 `34442`).
  runs.forEach((r) => {
    r.L3 = (r.a3 && r.b3) ? Math.hypot(r.b3.x - r.a3.x, r.b3.y - r.a3.y, r.b3.z - r.a3.z) : r.L;
    if (!Number.isFinite(r.L3) || r.L3 <= 0) r.L3 = r.L;
  });
  return runs;
}

/**
 * 배관 끝이 접합면·노즐에서 살짝 떨어진 경우 그 틈을 잇는다 (v106).
 *  · AI 배치·손으로 옮긴 배관은 끝점이 접합면에서 몇 cm 어긋나기 쉽다 — 단선에서는 바로 끊김.
 *  · 12cm 안에서, 배관이 뻗어 온 방향과 같은 쪽에 있는 접합면/노즐만 잇는다(엉뚱한 선 금지).
 */
function pidCloseGaps(sh, lines, eqs, view, selId) {
  const targets = [];          // { p: 투영 좌표, p3: 3D 접합점, e: 그 면의 부속(장비는 null) }
  const push = (tip, e) => {
    if (!tip) return;
    const p = projectPoint(tip, view);
    if (Number.isFinite(p[0]) && Number.isFinite(p[1])) targets.push({ p, p3: tip, e: e || null });
  };
  eqs.forEach((e) => {
    if (!e) return;
    // v1.0.22 — **장비 노즐만** 잇는다. 부속은 자기 기호가 배관 끝까지 곧게 메우므로
    //  여기서 접합면으로 사선을 그으면 수직관이 꺾여 보인다(사용자 `34133`).
    if (isFittingType(e.type)) return;
    try { (equipNozzles(e) || []).forEach((n) => push(n && (n.tip || n.p), e)); } catch (err) { /* 무시 */ }
  });
  if (!targets.length) return;
  lines.forEach((ln) => {
    if (!ln.opts || ln.planLen < 0.02) return;
    const ends = [[0, 1], [ln.pts.length - 1, ln.pts.length - 2]];
    ends.forEach(([i, j]) => {
      const q = ln.pts[i];
      const r = ln.pts[j];
      const end3 = (ln.p3 && ln.p3[i]) || null;
      if (!q || !r) return;
      const dx = q[0] - r[0], dy = q[1] - r[1];
      const L = Math.hypot(dx, dy);
      if (L < 0.02) return;
      const ux = dx / L, uy = dy / L;
      // 배관 끝이 이미 어떤 부속의 면에 앉아 있으면, 그 부속의 **다른 면**으로는 잇지 않는다
      //  (레듀샤·밸브 폭만큼 선이 기호를 가로질러 관통하던 원인 — 사용자 2026-12-09)
      const mated = new Set();
      targets.forEach((o) => {
        if (o.e && Math.hypot(o.p[0] - q[0], o.p[1] - q[1]) <= 0.006) mated.add(o.e);
      });
      let best = null;
      targets.forEach((o) => {
        const t = o.p;
        if (o.e && mated.has(o.e)) return;
        const d = Math.hypot(t[0] - q[0], t[1] - q[1]);
        if (d < 0.004 || d > 0.12) return;
        // v122 — P&ID도 3D 거리를 본다: 화면에서만 가까운 다른 높이의 노즐로 선을 이으면
        //  수직관이 비뚤어지고 엉뚱한 곳에 붙는다(사용자 `34444`).
        if (end3 && o.p3 && dist3(end3, o.p3) > 0.12) return;
        const dot = ((t[0] - q[0]) * ux + (t[1] - q[1]) * uy) / d;  // 배관이 뻗어 온 방향
        if (dot < 0.55) return;
        if (!best || d < best.d) best = { d, t };
      });
      if (best) sh.l(LAYERS.PIPE, q, best.t, { sel: ln.sel });
    });
  });
}

/**
 * P&ID — **2D 평면과 같은 자리**에 단선 + 기호만.
 * @param state store.js 상태
 * @param opt   { selId:string, view:'top'|'front'|'side'|'iso-l'|'iso-r', dimAll:boolean }
 * @returns { prims, items, bounds, mode:'pid', view }
 */
export function buildPid(state, opt) {
  const o = Object.assign({}, opt || {});
  o.collapseQ = [];                              // v140 — 접힘 치수는 바툼 치수선을 그린 뒤에
  const view = normView(o.view);
  const P = (q) => projectPoint(q, view);
  const sh = new Sheet();
  const occ = new Occ();
  const eqs = (state.equipment || []);
  const pipes = (state.pipes || []);
  const segs2d = [];                 // 부속을 배관 위에 앉힐 때 쓰는 단선 구간

  // ── 배관 투영 — 위에서 보면 같은 자리에 겹치는 점(수직 라이저)은 하나로 접는다 ──
  const lines = pipes.map((pipe) => {
    const q3 = (pipe.points || []).filter((q) => q && Number.isFinite(q.x));
    const pts = [];
    const p3 = [];              // v122 — pts[i] 에 대응하는 3D 점(접합면을 3D 거리로 먼저 견준다)
    q3.forEach((q) => {
      const p = P(q);
      const last = pts[pts.length - 1];
      if (last && Math.hypot(p[0] - last[0], p[1] - last[1]) < 0.002) return;
      pts.push(p);
      p3.push(q);
    });
    let planLen = 0;
    for (let i = 1; i < pts.length; i += 1) {
      planLen += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    }
    return { pipe, pts, pts0: pts.map((q) => [q[0], q[1]]), q3, p3, planLen, sel: pipe.id === o.selId, opts: pts.length >= 2 };
  });

  // 치수선을 어느 쪽에 놓을지 견줄 때 쓰는 전체 배관 구간
  const allSegs = [];
  lines.forEach((ln) => {
    for (let i = 1; i < ln.pts.length; i += 1) {
      const a = ln.pts[i - 1], b = ln.pts[i];
      if (Math.hypot(b[0] - a[0], b[1] - a[1]) > 0.05) allSegs.push([a, b]);
    }
  });
  // 배관 자리도 글자 금지 구역으로 — 치수 숫자가 배관 선 위에 얹히지 않게
  lines.forEach((ln) => {
    ln.pts.forEach((a, i) => {
      if (!i) return;
      const b = ln.pts[i - 1];
      if (Math.hypot(b[0] - a[0], b[1] - a[1]) < 0.04) return;
      const pad = 0.028;
      occ.add({
        x0: Math.min(a[0], b[0]) - pad, y0: Math.min(a[1], b[1]) - pad,
        x1: Math.max(a[0], b[0]) + pad, y1: Math.max(a[1], b[1]) + pad,
        w: 0, h: 0,
      });
    });
  });

  // ── ① 배관 — 단선(1줄) ─────────────────────────────────────────────────
  // v1.0.21 — 엘보 접합면(2D) — 배관 끝을 여기에 맞춰 자른다(엘보 관통 방지)
  const facesEl = elbowFaces2D(eqs, view);
  const blockers2D = fittingFaces2D(eqs, view);
  // v1.0.22 — 엘보는 **두 배관 중심선이 만나는 교차 꼭짓점 1점**에서 꺾이게 한다.
  //  (사용자 `34133`: 배관 끝 ↔ 엘보 접합면 ↔ 엘보 꼭짓점이 겹쳐 모서리에 삼각형·마름모 선이 생기고
  //   수직관이 흐물흐물 꺾여 보였다. P&ID는 단선이므로 접합면을 그리지 않고 선끼리 만난다.)
  const joins = pidElbowJoins(lines, eqs, view);
  const jointFix = new Map();          // `${pipeId}:${idx}` → 교차 꼭짓점 (자르기보다 나중에 덮어쓴다)
  joins.joints.forEach(({ ln, idx, to }) => {
    ln.pts[idx] = [to[0], to[1]];
    jointFix.set(ln.pipe.id + ':' + idx, to);
  });
  const pipeEnds = [];              // P&ID 단선 배관 끝 — 부속 기호가 자기 틈을 곧게 메울 때 쓴다
  lines.forEach((ln) => {
    const sel = ln.sel;
    if (!ln.pts.length) return;
    if (ln.pts.length < 2 || ln.planLen < 0.02) {
      // 이 보기에서 길이가 없는 배관 — 평면은 라이저 원, 정면·측면은 끊김 표시
      const c0 = ln.pts[0];
      if (view === 'top') sh.c(LAYERS.PIPE, c0, PID_LINE, { thin: true, sel });
      else breakMark(sh, c0, sel);
      // v136 — 접힌 배관도 3D 길이 치수를 남긴다(정면의 500·측면의 1,000 누락 방지).
      const q3 = ln.q3 || [];
      if (q3.length >= 2) pushCollapsedDim(o, sh, occ, c0, q3[0], q3[q3.length - 1], sel, view);
      sh.item({ kind: 'pipe', id: ln.pipe.id, pts: [c0] });
      return;
    }
    // v1.0.21 — 엘보에 물린 끝은 접합면 자리로 자른다(P&ID도 관통·엇갈림 없이)
    // v122 — 3D 좌표(p3)를 넘겨, 화면에서만 가까운 다른 높이의 엘보로는 끝을 옮기지 않는다
    const drawnP = trimPipeEndsToFaces(ln.pts, facesEl, blockers2D, { axial: true, p3: ln.p3 });
    const lastI = drawnP.length - 1;
    [0, lastI].forEach((i) => {               // 엘보 꼭짓점은 자르기보다 우선한다
      const fix = jointFix.get(ln.pipe.id + ':' + i);
      if (fix) drawnP[i] = [fix[0], fix[1]];
    });
    sh.p(LAYERS.PIPE, drawnP, { sel });
    const last = drawnP.length - 1;
    const endDir = (i, j) => {
      const q = drawnP[i], r = drawnP[j];
      const L = Math.hypot(q[0] - r[0], q[1] - r[1]);
      return L > 0.005 ? [(q[0] - r[0]) / L, (q[1] - r[1]) / L] : null;
    };
    if (endDir(0, 1)) pipeEnds.push({ p: drawnP[0], u: endDir(0, 1), pid: ln.pipe.id });
    if (endDir(last, last - 1)) pipeEnds.push({ p: drawnP[last], u: endDir(last, last - 1), pid: ln.pipe.id });
    for (let i = 1; i < ln.pts.length; i += 1) {
      const a = ln.pts[i - 1], b = ln.pts[i];
      if (Math.hypot(b[0] - a[0], b[1] - a[1]) > 0.05) segs2d.push([drawnP[i - 1], drawnP[i]]);
      else if (view !== 'top') breakMark(sh, a, sel);        // 화면 밖(깊이)으로 꺾이는 구간
      else if (Math.abs(ln.q3[i].y - ln.q3[i - 1].y) > 0.05) {
        sh.c(LAYERS.PIPE, a, PID_LINE, { thin: true, sel });  // 위·아래로 선 라이저
      }
    }
    sh.item({ kind: 'pipe', id: ln.pipe.id, pts: drawnP });
  });

  // ── ② 장비 · 부속 기호 ─────────────────────────────────────────────────
  // 장비 도형 자리도 글자 금지 구역으로 먼저 잡는다 — 치수 숫자가 장비 도형을 가로지르지 않게
  // (v127 — 심볼 중심을 몸통 가운데 pidMid3 로 옮겼다: 예전에는 바닥 원점이라 우대각에서 어긋났다)
  eqs.forEach((e) => {
    if (!e) return;
    if (isFittingType(e.type)) return;
    const c = P(pidMid3(e));
    const sx = view === 'side' ? Math.max(0.1, e.d || 0.4) : Math.max(0.1, e.w || 0.4);
    const sy = view === 'top' ? Math.max(0.1, e.d || 0.4) : Math.max(0.1, e.h || 0.4);
    const sc = isIsoView(view) ? 1.15 : 1;
    occ.add({
      x0: c[0] - (sx * sc) / 2, y0: c[1] - (sy * sc) / 2,
      x1: c[0] + (sx * sc) / 2, y1: c[1] + (sy * sc) / 2, w: sx, h: sy,
    });
  });

  // v127 — 배관이 실제로 물린 노즐만 연결선을 그린다(안 물린 기본 노즐이 막대기처럼 튀어나오지 않게)
  const endTips = [];
  pipes.forEach((pl) => {
    const q = (pl.points || []).filter((pt) => pt && Number.isFinite(pt.x));
    if (q.length >= 2) endTips.push(q[0], q[q.length - 1]);
  });
  // v133 — 배관이 노즐 끝에 **부속(밸브·스트레이너·플랜지 등)을 거쳐** 붙어 있는 경우도 '물린 노즐'이다.
  //  전에는 배관 끝만 봐서, 노즐에 밸브·스트레이너가 바로 물린 예시 도면에서 노즐 연결선이 그려지지 않아
  //  배관과 펌프 윤곽 사이가 떠 보였다(뮤즈 재검증 지적).
  const attachTips = [];
  eqs.forEach((e) => {
    if (!e || !isFittingType(e.type)) return;
    try {
      (equipConnectFaces(e) || []).forEach((f) => {
        if (f && f.tip && Number.isFinite(f.tip.x)) attachTips.push(f.tip);
      });
    } catch (err) { /* 무시 */ }
  });
  const nozzleUsed = (n) => !!n && !!n.tip && (endTips.some((q) => dist3(n.tip, q) <= 0.16)
    || attachTips.some((q) => dist3(n.tip, q) <= 0.05));
  // v127 — 장비마다 짧은 태그(P-101 · E-101 …)를 붙인다. 이름에 태그가 없으면 종류별 번호(101~).
  const tagSeq = new Map();
  const tagList = [];
  const tagHook = (t) => { tagList.push(t); };
  // v136 — 겹쳐 접히는 깊이 방향 부속 단면 기호 펼침
  const secOff = sectionStackOffsets(eqs, view);
  secOff.forEach((so, id) => {
    const e = eqs.find((q) => q && q.id === id);
    if (!e) return;
    const r = Math.max(0.032, Math.min(0.07, odOf(e.bore1 || e.bore || '100A') / 2)) * 1.12;   // v137
    const cx = so.anchor[0] + so.dx * 1.15, cy = so.anchor[1] + so.dy;
    occ.add({ x0: cx - r, y0: cy - r, x1: cx + r, y1: cy + r, w: 2 * r, h: 2 * r });
  });
  eqs.forEach((e) => {
    if (!e) return;
    const sel = e.id === o.selId;
    const primStart = sh.prims.length;
    if (isFittingType(e.type)) {
      pidFittingSym(sh, occ, e, sel, segs2d, view, pipeEnds, joins.done, secOff);
    } else {
      let tag = '';
      if (e.type !== 'support') {
        tagSeq.set(e.type, (tagSeq.get(e.type) || 100) + 1);
        tag = pidTagOf(e, tagSeq);
      }
      pidBodySym(sh, occ, e, sel, view, tag, nozzleUsed, tagHook);
    }
    // v127 — 방금 그린 기호의 실제 경계를 글자 금지 구역으로 (태그가 밸브 기호 위에 얹히지 않게)
    {
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (let i = primStart; i < sh.prims.length; i += 1) {
        const pr = sh.prims[i];
        const pts = pr.k === 'l' ? [pr.a, pr.b] : (pr.pts || (pr.c ? [[pr.c[0] - pr.r, pr.c[1] - pr.r], [pr.c[0] + pr.r, pr.c[1] + pr.r]] : []));
        pts.forEach((q) => {
          if (!Number.isFinite(q[0]) || !Number.isFinite(q[1])) return;
          x0 = Math.min(x0, q[0]); x1 = Math.max(x1, q[0]);
          y0 = Math.min(y0, q[1]); y1 = Math.max(y1, q[1]);
        });
      }
      if (Number.isFinite(x0)) {
        const pad = 0.012;
        occ.add({ x0: x0 - pad, y0: y0 - pad, x1: x1 + pad, y1: y1 + pad, w: x1 - x0, h: y1 - y0 });
      }
    }
    sh.item({
      kind: 'equipment', id: e.id,
      p: P(pidMid3(e)),
      r: Math.max(0.16, Math.hypot((e.w || 0.3) / 2, (e.d || 0.3) / 2)),
    });
  });

  // v158 — 펌프 원호 끊김 보정(뮤즈 검토 4번): 뒤에 그린 단면 기호의 가리기 판(MASK)에 원호가 가리지 않도록
  //  장비를 다 그린 뒤 펌프 케이싱 원을 다시 긋는다. 측면은 흡입·토출(S/D) 표기도 함께.
  eqs.forEach((e) => {
    if (!e || isFittingType(e.type)) return;
    if (!(e.type === 'pump' || e.type === 'vpump' || e.type === 'mpump')) return;
    const c0 = P(pidMid3(e));
    sh.c(LAYERS.EQUIP, c0, pidPumpRadius(e, e.type), { sel: e.id === o.selId, thick: 2 });
  });
  if (view === 'side') {
    eqs.forEach((e) => {
      if (!e || !(e.type === 'pump' || e.type === 'vpump' || e.type === 'mpump')) return;
      nozzleSDMarks(sh, occ, e, view, e.id === o.selId);
    });
  }

  // ── ②′ 장비 태그 — 기호·배관·치수 자리를 피해 마지막에 놓는다 ────────────────
  tagList.forEach((t) => {
    const h = PID_TAG_H;
    const cands = [
      [0, 0], [0, h * 1.7], [0, -h * 1.7], [0, h * 3.4], [0, -h * 3.4],
      [h * 1.4, 0], [-h * 1.4, 0], [h * 1.4, h * 1.7], [-h * 1.4, h * 1.7],
      [0, h * 5.2], [0, -h * 5.2], [h * 2.2, -h * 1.7], [-h * 2.2, -h * 1.7],
    ];
    const wrote = putText(sh, occ, LAYERS.TEXT, t.p, t.tag, h, { al: t.al, sel: t.sel, cands });
    if (!wrote) sh.t(LAYERS.TEXT, t.p, t.tag, h, { al: t.al, sel: t.sel });
  });

  // ── ③ 배관 끝 ↔ 접합면·노즐의 작은 틈 메우기 ────────────────────────────
  pidCloseGaps(sh, lines, eqs, view, o.selId);

  // ── ④ 바깥 길이 치수 — 2D 평면과 같은 CAD 스타일 ─────────────────────────
  //  v1.0.21 — 일직선으로 이어진 배관은 **총 기장 1개**로 합쳐 그린다(계획과 같은 규칙).
  //  v137 — 치수선 끝점은 이 보기에 그려지는 선의 끝과 맞춘다(뮤즈 v136 재검증: P&ID 정면 양 끝 틱이
  //   배관 시작/끝과 안 맞음). P&ID는 엘보에 물린 배관 끝을 두 배관 중심선의 만남점(엘보 중심)까지
  //   늘이거나 줄여 그리므로(pidElbowJoins·엘보 기호), 깊이 방향으로 접쳐 그 조정이 안 된 뷰에서도
  //   엘보에 물린 배관 끝은 엘보 중심(projected)으로 본다.
  if (o.dimAll || o.selId) {
    const elbowTips = [];
    eqs.forEach((e) => {
      if (!e || (e.type !== 'elbow' && e.type !== 'elbow45')) return;
      let faceLen = 0;
      try { faceLen = elbowDims(e.type, e.bore).face || 0; } catch (err) { faceLen = 0; }
      const tol3 = Math.max(0.06, faceLen * 1.25);
      try {
        (equipConnectFaces(e) || []).forEach((f) => {
          if (f && f.tip) elbowTips.push({ tip: f.tip, c: projectPoint(e, view), tol3 });
        });
      } catch (err) { /* 무시 */ }
    });
    const dimLines = lines.map((ln) => {
      const pts = (ln.pts0 || ln.pts).map((q) => [q[0], q[1]]);
      const p3 = ln.p3 || [];
      if (pts.length >= 2 && elbowTips.length) {
        [0, pts.length - 1].forEach((i) => {
          const tip3 = p3[i];
          if (!tip3) return;
          let best = null;
          elbowTips.forEach((et) => {
            const d = dist3(tip3, et.tip);
            if (d <= et.tol3 && (!best || d < best.d)) best = { d, et };
          });
          if (best) pts[i] = [best.et.c[0], best.et.c[1]];     // 엘보상점(꼭지점)까지 그린 선의 끝
        });
      }
      return { ...ln, pts };
    });
    const depthQ = [];
    pipeDimRuns(dimLines, eqs, view).forEach((r) => {
      const sel = !!o.selId && r.pids.includes(o.selId);
      if (!(o.dimAll || sel)) return;
      if ((r.L3 || r.L) < 0.12) return;        // v132: 짧은 구간 치수 포함
      // v158 — 깊이 방향(각도 75° 이상)은 직교 뷰에서 선형 치수선 대신 `깊이 L=` 지시 주석
      if (isDepthBlockedView(view) && depthViewRatio(r) < DEPTH_BLOCK_RATIO) {
        depthQ.push({ c: [(r.a[0] + r.b[0]) / 2, (r.a[1] + r.b[1]) / 2], r, sel });
        return;
      }
      const others = allSegs.filter((sg) => Math.hypot(sg[0][0] - r.a[0], sg[0][1] - r.a[1]) > 0.002
        || Math.hypot(sg[1][0] - r.b[0], sg[1][1] - r.b[1]) > 0.002);
      const d3 = (r.a3 && r.b3) ? { x: r.b3.x - r.a3.x, y: r.b3.y - r.a3.y, z: r.b3.z - r.a3.z } : null;
      dimLine(sh, occ, r.a, r.b, { others, sel, text: fmtInt((r.L3 || r.L) * 1000), view, axis3: d3 });
    });
    depthQ.forEach((q) => depthLeaderNote(sh, occ, q.c, q.r, q.sel, view));
  }
  // v140 — 접힘(깊이 방향) 치수 막대는 바툼 치수선·숫자 자리를 피해 이제 막대를 놓는다.
  o.collapseQ.forEach((q) => collapsedPipeDim(sh, occ, q.c, q.a3, q.b3, q.sel, { view: q.view }));

  return { prims: sh.prims, items: sh.items, bounds: sh.bounds(), mode: 'pid', view };
}

// ── v127 P&ID 장비 표준 심볼 ─────────────────────────────────────────────────
//  사용자 지적(2026-12-17): "2d랑 p&id는 이게 최선이야?" · "펌프랑 열교환기 모양 못알아보겠다"
//   · 예전 pidBodySym 은 `if (v !== 'top' || pumpLike) planBody(...)` 로 넘어가, P&ID 우대각·정면·측면에서
//     3D 와이어프레임 상자(isoBox)를 그대로 그렸고, 평면에서도 펌프는 3D 발자국 그림을 썼다.
//   · 이제 **어느 뷰에서도 같은 계통도 기호**만 그린다 — 원심펌프(원 + 토출 삼각형 + 받침선),
//     열교환기(쉘 윤곽 + 지그재그 코일 + 양끝 관판), 탱크·사각탱크·헤더·제어반(표준 기호) + 짧은 태그(P-101·E-101…).
//   · 노즐은 실제 배관 끝점(노즐 tip) 자리까지 배관 선으로 이어 심볼과 배관이 자연스럽게 붙는다.
const PID_TAG_H = 0.082;

/** v158 — P&ID 펌프 심볼 원 반지름(뮤즈 검토 4번 — 원호 다시 긋기에도 같은 값을 쓴다) */
function pidPumpRadius(e, t) {
  const w = Math.max(0.1, e.w || 0.4);
  const pt = t === 'pump' ? pumpTypeOf(e) : t;
  const clipR = (x) => Math.max(0.15, Math.min(x, 2.2));
  if (pt === 'horizontal' || pt === 'side') return clipR(0.268 * (w / 1.15));
  if (pt === 'vertical') return clipR(0.165 * (w / 0.44));
  if (pt === 'vpump') return clipR(0.18 * (w / 0.42));
  return clipR(0.165 * (w / 0.62));
}

/** P&ID 심볼 중심(3D) — 장비 몸통 가운데(평면에서는 모델 원점과 같다) */
function pidMid3(e) {
  const t = e.type;
  const w = Math.max(0.1, e.w || 0.4), h = Math.max(0.1, e.h || 0.4);
  const y0 = e.y || 0;
  if (t === 'pump') {
    const pt = pumpTypeOf(e);
    const sx = w / 1.15, sy = h / 0.85;
    if (pt === 'vertical') return { x: e.x, y: y0 + h * 0.30, z: e.z };
    if (pt === 'horizontal') return { x: e.x - 0.26 * sx, y: y0 + 0.40 * sy, z: e.z };
    return { x: e.x + 0.12 * sx, y: y0 + 0.42 * sy, z: e.z };
  }
  if (t === 'vpump') return { x: e.x, y: y0 + h * 0.36, z: e.z };
  if (t === 'mpump') return { x: e.x, y: y0 + h * 0.40, z: e.z };
  if (t === 'hx') {
    let cy = h * 0.5;
    try { cy = hxBody(e).cy; } catch (err) { cy = h * 0.5; }
    return { x: e.x, y: y0 + cy, z: e.z };
  }
  return { x: e.x, y: y0 + h * 0.5, z: e.z };
}

/** P&ID 심볼의 2D 축 — 평면에서는 장비 자세(planBasisOf), 나머지 뷰에서는 화면 축 그대로 */
function pidSymBasis(e, v) {
  if (v === 'top') return planBasisOf(e);
  return { ax: [1, 0], az: [0, 1] };
}

/** 원형 심볼 경계 → 노즐 끝(tip) 연결. tip 이 심볼 밖일 때만 경계점을 돌려준다 */
function circleEdgeFn(c, R) {
  return (tip) => {
    const dx = tip[0] - c[0], dy = tip[1] - c[1];
    const dd = Math.hypot(dx, dy);
    if (dd <= R + 0.010) return null;
    return [c[0] + (dx / dd) * R, c[1] + (dy / dd) * R];
  };
}

/** 사각(회전 가능) 심볼 경계 → 노즐 끝(tip) 연결 */
function rectEdgeFn(c, hw, hh, basis) {
  const { ax, az } = basis;
  return (tip) => {
    const dx = tip[0] - c[0], dy = tip[1] - c[1];
    const a = dx * ax[0] + dy * ax[1], b = dx * az[0] + dy * az[1];
    const m = Math.max(Math.abs(a) / hw, Math.abs(b) / hh);
    if (!(m > 1.02)) return null;
    const aa = a / m, bb = b / m;
    return [c[0] + ax[0] * aa + az[0] * bb, c[1] + ax[1] * aa + az[1] * bb];
  };
}

/** 노즐 연결선 — 심볼 경계에서 실제 노즐 끝(배관이 시작·끝나는 자리)까지 배관 선으로 */
function pidSymConnect(sh, e, edge, view, usedFn) {
  try {
    (equipNozzles(e) || []).forEach((n) => {
      if (!n || !n.tip) return;
      if (usedFn && !usedFn(n)) return;          // 배관이 물리지 않은 노즐은 표시하지 않는다
      const tip = projectPoint(n.tip, view);
      if (!Number.isFinite(tip[0]) || !Number.isFinite(tip[1])) return;
      const q = edge && edge(tip);
      if (!q) return;
      if (Math.hypot(tip[0] - q[0], tip[1] - q[1]) < 0.012) return;
      sh.l(LAYERS.PIPE, q, tip, {});
      // 노즐 끝 플랜지 — 배관 방향에 수직인 짧은 틱(용접 노즐은 플랜지가 없으므로 틱을 긋지 않는다)
      const ax = n.conn === 'weld' ? null : (n.axis ? projectPoint(n.axis, view) : null);
      if (ax) {
        const al = Math.hypot(ax[0], ax[1]);
        if (al > 0.2) {
          const ux = ax[0] / al, uy = ax[1] / al;
          const fw = Math.max(0.024, Math.min(0.06, (n.r || 0.03) * 1.35));
          sh.l(LAYERS.EQUIP, [tip[0] - uy * fw, tip[1] + ux * fw], [tip[0] + uy * fw, tip[1] - ux * fw], { thin: true });
        }
      }
    });
  } catch (err) { /* 노즐 계산 실패는 무시 */ }
}

/** 짧은 태그(P-101 · E-101 …) — 심볼 옆에 겹치지 않게 놓는다 */
function pidTagAt(sh, occ, c, tag, al, opt) {
  if (!tag) return;
  const o = opt || {};
  if (o.hook) { o.hook({ p: c, tag, al, sel: !!o.sel }); return; }
  const h = o.h || PID_TAG_H;
  const cands = [
    [0, 0], [0, h * 1.7], [0, -h * 1.7], [0, h * 3.4], [0, -h * 3.4],
    [h * 1.2, 0], [-h * 1.2, 0], [0, h * 5.1], [0, -h * 5.1],
  ];
  const ok = putText(sh, occ, LAYERS.TEXT, c, tag, h, { al, sel: o.sel, cands });
  if (!ok) sh.t(LAYERS.TEXT, c, tag, h, { al, sel: o.sel });
}

/**
 * 장비 기호 — **어느 뷰(평면·정면·측면·좌/우대각)에서도 같은 P&ID 표준 계통도 심볼**.
 *  · 펌프류: 원 + 내부 토출 삼각형 + 하단 베이스 받침선 (+ 축 방향 보조 표기: 횡형 ─ · 입형 │ · 다단 ═)
 *  · 열교환기: 둥근 쉘 윤곽 + 양끝 관판 + 내부 지그재그 코일
 *  · 탱크·사각탱크·헤더·제어반: 표준 기호, 모두 짧은 태그.
 */
function pidBodySym(sh, occ, e, sel, view, tag, usedFn, tagHook) {
  const v = normView(view);
  const t = e.type;
  const lay = LAYERS.EQUIP;
  const w = Math.max(0.1, e.w || 0.4), d = Math.max(0.1, e.d || 0.4), h = Math.max(0.1, e.h || 0.4);
  const c = projectPoint(pidMid3(e), v);
  const basis = pidSymBasis(e, v);

  // ── 원심펌프류 (pump · vpump · mpump) ──────────────────────────────────
  if (t === 'pump' || t === 'vpump' || t === 'mpump') {
    const pt = t === 'pump' ? pumpTypeOf(e) : t;
    const R = pidPumpRadius(e, t);
    // 토출 방향 — out 노즐(없으면 위)
    let u = null;
    try {
      const nz = equipNozzles(e) || [];
      const out = nz.find((n) => n.dir === 'out') || nz[0];
      if (out && out.tip) {
        const tp = projectPoint(out.tip, v);
        const dx = tp[0] - c[0], dy = tp[1] - c[1], dl = Math.hypot(dx, dy);
        if (dl > R * 0.6) u = [dx / dl, dy / dl];
      }
    } catch (err) { u = null; }
    if (!u) u = [0, -1];
    const pp = [-u[1], u[0]];
    // ① 원(케이싱)
    sh.c(lay, c, R, { sel, thick: 2 });
    // ② 내부 토출 삼각형 — 토출 방향으로 뻗는 삼각형
    const apex = [c[0] + u[0] * R * 0.84, c[1] + u[1] * R * 0.84];
    const b0 = [c[0] + u[0] * R * 0.30 + pp[0] * R * 0.36, c[1] + u[1] * R * 0.30 + pp[1] * R * 0.36];
    const b1 = [c[0] + u[0] * R * 0.30 - pp[0] * R * 0.36, c[1] + u[1] * R * 0.30 - pp[1] * R * 0.36];
    sh.p(lay, [b0, apex, b1], { closed: true, thin: true, sel });
    // ③ 하단 베이스 받침선 + 받침 다리
    const by = c[1] + R * 1.28;
    sh.l(lay, [c[0] - R * 1.25, by], [c[0] + R * 1.25, by], { sel, thick: 2 });
    [-0.55, 0.55].forEach((k) => {
      const x = c[0] + k * R;
      const yy = c[1] + Math.sqrt(Math.max(0, 1 - k * k)) * R;
      sh.l(lay, [x, yy], [x, by], { thin: true, sel });
    });
    // ④ 모양 구분 보조 표기 — 축 방향(횡형 ─ · 입형 │ · 다단 ═), 평면의 입형은 중심 허브 원
    let sh2 = null;
    if (pt === 'horizontal' || pt === 'side') {
      let M = null; try { M = equipBasis(e); } catch (err) { M = null; }
      const v3 = (M && M.length >= 9) ? { x: M[0], y: M[3], z: M[6] } : { x: 1, y: 0, z: 0 };
      const a = projectPoint(v3, v);
      const l = Math.hypot(a[0], a[1]);
      sh2 = l > 0.25 ? [a[0] / l, a[1] / l] : null;
    } else {
      const a = projectPoint({ x: 0, y: 1, z: 0 }, v);
      const l = Math.hypot(a[0], a[1]);
      sh2 = l > 0.25 ? [a[0] / l, a[1] / l] : null;
    }
    if (sh2) {
      const q = [-sh2[1], sh2[0]];
      if (pt === 'mpump') {
        [-0.18, 0.18].forEach((k) => {
          const o0 = [c[0] + q[0] * R * k, c[1] + q[1] * R * k];
          sh.l(lay, [o0[0] - sh2[0] * R * 0.42, o0[1] - sh2[1] * R * 0.42],
            [o0[0] + sh2[0] * R * 0.42, o0[1] + sh2[1] * R * 0.42], { thin: true, sel });
        });
      } else {
        // 토출 반대쪽(원 뒤편)에 짧게 — 토출 삼각형과 겹치지 않게
        const o0 = [c[0] - u[0] * R * 0.42, c[1] - u[1] * R * 0.42];
        sh.l(lay, [o0[0] - sh2[0] * R * 0.36, o0[1] - sh2[1] * R * 0.36],
          [o0[0] + sh2[0] * R * 0.36, o0[1] + sh2[1] * R * 0.36], { thin: true, sel });
      }
    } else {
      sh.c(lay, c, Math.max(0.028, R * 0.15), { thin: true, sel });
      if (pt === 'mpump' || pt === 'vpump') sh.c(lay, c, Math.max(0.05, R * 0.30), { thin: true, sel });
    }
    // ⑤ 노즐 연결 + ⑥ 태그
    pidSymConnect(sh, e, circleEdgeFn(c, R), v, usedFn);
    pidTagAt(sh, occ, [c[0] + R * 1.36, c[1] + R * 0.42], tag, 'l', { sel, hook: tagHook });
    occ.add({
      x0: c[0] - R * 1.3, y0: c[1] - R * 1.3, x1: c[0] + R * 1.3, y1: c[1] + R * 1.45, w: R * 2.6, h: R * 2.75,
    });
    return;
  }

  // ── 열교환기 ───────────────────────────────────────────────────────────
  if (t === 'hx') {
    const L = Math.max(w * 0.88, 0.8);
    const Hs = Math.max(Math.min(Math.max(h, d), w * 0.42) * 0.86, 0.3);
    const hw = L / 2, hh = Hs / 2;
    const at = (a, b) => [c[0] + basis.ax[0] * a + basis.az[0] * b, c[1] + basis.ax[1] * a + basis.az[1] * b];
    const rEnd = Math.min(hh, hw * 0.45);
    // ① 쉘 윤곽 — 양 끝 둥근 캡슐
    const nA = 8;
    const shell = [];
    for (let i = 0; i <= nA; i += 1) {
      const th = -Math.PI / 2 + (Math.PI * i) / nA;
      shell.push(at(hw - rEnd + Math.cos(th) * rEnd, Math.sin(th) * rEnd));
    }
    for (let i = 0; i <= nA; i += 1) {
      const th = Math.PI / 2 + (Math.PI * i) / nA;
      shell.push(at(-hw + rEnd + Math.cos(th) * rEnd, Math.sin(th) * rEnd));
    }
    sh.p(lay, shell, { closed: true, sel, thick: 2 });
    // ② 양끝 관판(채널 경계)
    const xs = Math.max(0.05, hw - rEnd);
    sh.l(lay, at(-xs, -hh), at(-xs, hh), { thin: true, sel });
    sh.l(lay, at(xs, -hh), at(xs, hh), { thin: true, sel });
    // ③ 내부 지그재그 열교환 코일
    const zx0 = -xs * 0.86, zx1 = xs * 0.86;
    if (zx1 - zx0 > 0.12) {
      const amp = hh * 0.58;
      const nZ = 10;
      const zig = [at(-xs, 0)];
      for (let i = 0; i < nZ; i += 1) {
        const a = zx0 + ((zx1 - zx0) * (i + 0.5)) / nZ;
        zig.push(at(a, (i % 2 ? 1 : -1) * amp));
      }
      zig.push(at(xs, 0));
      sh.p(lay, zig, { thin: true, sel });
    }
    // ④ 채널 경판 보조 호 — 양끝 반원 살짝 안쪽
    sh.a(lay, at(-xs, 0), hh * 0.92, 90, 270, { thin: true, sel });
    sh.a(lay, at(xs, 0), hh * 0.92, -90, 90, { thin: true, sel });
    // ⑤ 노즐 연결 + ⑥ 태그
    pidSymConnect(sh, e, rectEdgeFn(c, hw, hh, basis), v, usedFn);
    pidTagAt(sh, occ, [c[0], c[1] + hh + 0.095], tag, 'c', { sel, hook: tagHook });
    const ex = Math.max(hw, hh);
    occ.add({ x0: c[0] - ex, y0: c[1] - ex, x1: c[0] + ex, y1: c[1] + ex + 0.09, w: ex * 2, h: ex * 2 });
    return;
  }

  // ── 원통 탱크 · 대형 저장탱크 ─────────────────────────────────────────
  if (t === 'tank' || t === 'stank') {
    const r = Math.max(0.16, Math.min(w, d) / 2);
    sh.c(lay, c, r, { sel, thick: 2 });
    if (t === 'stank') sh.c(lay, c, r * 0.84, { thin: true, sel });
    pidSymConnect(sh, e, circleEdgeFn(c, r), v, usedFn);
    pidTagAt(sh, occ, [c[0] + r * 0.95, c[1] + r * 0.9], tag, 'l', { sel, hook: tagHook });
    occ.add({ x0: c[0] - r, y0: c[1] - r, x1: c[0] + r, y1: c[1] + r, w: r * 2, h: r * 2 });
    return;
  }

  // ── 사각 탱크(수조) ─────────────────────────────────────────────────────
  if (t === 'rtank') {
    const hw = w / 2, hh = d / 2;
    const at = (a, b) => [c[0] + basis.ax[0] * a + basis.az[0] * b, c[1] + basis.ax[1] * a + basis.az[1] * b];
    const rect = (x0, z0, x1, z1, op) => sh.p(lay, [at(x0, z0), at(x1, z0), at(x1, z1), at(x0, z1)],
      { closed: true, sel, ...(op || {}) });
    rect(-hw, -hh, hw, hh, { thick: 2 });
    const inw = Math.min(hw, hh) * 0.10;
    rect(-hw + inw, -hh + inw, hw - inw, hh - inw, { thin: true });
    // 맨홀 — 안쪽 모서리 근처 작은 원
    sh.c(lay, at(hw * 0.55, -hh * 0.55), Math.max(0.04, Math.min(hw, hh) * 0.13), { thin: true, sel });
    pidSymConnect(sh, e, rectEdgeFn(c, hw, hh, basis), v, usedFn);
    pidTagAt(sh, occ, [c[0], c[1] + hh + 0.085], tag, 'c', { sel, hook: tagHook });
    occ.add({ x0: c[0] - hw, y0: c[1] - hh, x1: c[0] + hw, y1: c[1] + hh + 0.09, w: hw * 2, h: hh * 2 });
    return;
  }

  // ── 헤더(분배기) ────────────────────────────────────────────────────────
  if (t === 'header') {
    const L = Math.max(w, 0.5), th = Math.max(Math.min(h, d), Math.min(d, 0.4), 0.14);
    const hw = L / 2, hh = Math.max(0.07, th / 2);
    const at = (a, b) => [c[0] + basis.ax[0] * a + basis.az[0] * b, c[1] + basis.ax[1] * a + basis.az[1] * b];
    const rEnd = Math.min(hh, hw * 0.45);
    const nA = 6;
    const cap = [];
    for (let i = 0; i <= nA; i += 1) {
      const th2 = -Math.PI / 2 + (Math.PI * i) / nA;
      cap.push(at(hw - rEnd + Math.cos(th2) * rEnd, Math.sin(th2) * rEnd));
    }
    for (let i = 0; i <= nA; i += 1) {
      const th2 = Math.PI / 2 + (Math.PI * i) / nA;
      cap.push(at(-hw + rEnd + Math.cos(th2) * rEnd, Math.sin(th2) * rEnd));
    }
    sh.p(lay, cap, { closed: true, sel, thick: 2 });
    // 가운데 축선 — 가는 점선 대신 얇은 실선
    sh.l(lay, at(-hw + rEnd * 0.4, 0), at(hw - rEnd * 0.4, 0), { thin: true, sel });
    pidSymConnect(sh, e, rectEdgeFn(c, hw, hh, basis), v, usedFn);
    pidTagAt(sh, occ, [c[0], c[1] + hh + 0.085], tag, 'c', { sel, hook: tagHook });
    occ.add({ x0: c[0] - hw, y0: c[1] - hh, x1: c[0] + hw, y1: c[1] + hh + 0.09, w: hw * 2, h: hh * 2 });
    return;
  }

  // ── 제어반 ──────────────────────────────────────────────────────────────
  if (t === 'panel') {
    const hw = Math.max(w, 0.4) / 2, hh = Math.max(d, 0.25) / 2;
    const at = (a, b) => [c[0] + basis.ax[0] * a + basis.az[0] * b, c[1] + basis.ax[1] * a + basis.az[1] * b];
    sh.p(lay, [at(-hw, -hh), at(hw, -hh), at(hw, hh), at(-hw, hh)], { closed: true, sel, thick: 2 });
    sh.l(lay, at(0, -hh), at(0, hh), { thin: true, sel });
    pidSymConnect(sh, e, rectEdgeFn(c, hw, hh, basis), v, usedFn);
    pidTagAt(sh, occ, [c[0], c[1] + hh + 0.085], tag, 'c', { sel, hook: tagHook });
    occ.add({ x0: c[0] - hw, y0: c[1] - hh, x1: c[0] + hw, y1: c[1] + hh + 0.09, w: hw * 2, h: hh * 2 });
    return;
  }

  if (t === 'rack') {
    // v138 — P&ID: 2기둥 + 가로대 기호(적은 기호만, 글자 없음)
    const hw = Math.max(w * 0.28, 0.1), hh = Math.max(0.05, d * 0.1);
    const at = (a, b) => [c[0] + basis.ax[0] * a + basis.az[0] * b, c[1] + basis.ax[1] * a + basis.az[1] * b];
    [-1, 1].forEach((sx) => sh.l(lay, at(sx * hw, -hh), at(sx * hw, hh), { thin: true, sel }));
    sh.l(lay, at(-hw, -hh), at(hw, -hh), { thin: true, sel });
    sh.l(lay, at(-hw, hh), at(hw, hh), { thin: true, sel });
    return;
  }

  if (t === 'support') {
    sh.l(lay, [c[0] - 0.12, c[1]], [c[0] + 0.12, c[1]], { thin: true, sel });
    sh.l(lay, [c[0], c[1] - 0.1], [c[0], c[1] + 0.1], { thin: true, sel });
    return;
  }

  // 그 밖의 장비 — 원 하나 + 태그
  const r = Math.max(0.12, Math.min(w, d) / 2);
  sh.c(lay, c, r, { sel, thick: 2 });
  pidSymConnect(sh, e, circleEdgeFn(c, r), v, usedFn);
  pidTagAt(sh, occ, [c[0] + r * 0.95, c[1] + r * 0.9], tag, 'l', { sel, hook: tagHook });
  occ.add({ x0: c[0] - r, y0: c[1] - r, x1: c[0] + r, y1: c[1] + r, w: r * 2, h: r * 2 });
}

/**
 * 부속 기호 — 밸브·레듀샤·플랜지·계기는 배관 위 제자리에 표준 심볼만.
 * 엘보·티는 꺾임·분기 그 자체이므로 접합면까지 단선을 이어 주고 심볼은 더 그리지 않는다.
 */
function pidFittingSym(sh, occ, e, sel, segs2d, view, pipeEnds, joined, secOff) {
  const v = normView(view);
  const t = e.type;
  if (t === 'elbow' || t === 'elbow45' || t === 'tee' || t === 'support') {
    const c = pidP(e, v);
    if (t === 'support') {
      sh.l(LAYERS.EQUIP, [c[0] - 0.12, c[1]], [c[0] + 0.12, c[1]], { thin: true, sel });
      return;
    }
    // v1.0.22 — 두 배관 중심선이 교차 꼭짓점에서 이미 만났으면 덧그릴 것이 없다
    if (t !== 'tee' && joined && joined.has(e.id)) return;
    let faces = [];
    try { faces = equipConnectFaces(e) || []; } catch (err) { faces = []; }
    if (faces.length < 2) return;
    // 접합면 → 중심 → 접합면: 배관 사이를 1줄 선으로 이어 끊김 없이 만든다.
    const join = [c];
    faces.forEach((f) => {
      if (!f || !f.tip) return;
      const q = projectPoint(f.tip, v);
      if (Math.hypot(q[0] - c[0], q[1] - c[1]) > 0.008) join.push(q);
    });
    if (faces.length === 2 && join.length === 3) {
      const a = join[1], b = join[2];
      // 두 접합면이 서로 마주 보면(직선) 그대로, 꺾이면 꼭짓점을 두어 V자로 잇는다.
      sh.l(LAYERS.PIPE, a, c, { sel });
      sh.l(LAYERS.PIPE, c, b, { sel });
    } else {
      join.slice(1).forEach((q) => sh.l(LAYERS.PIPE, c, q, { sel }));
    }
    return;
  }
  // 밸브·레듀샤·플랜지·니쁠·계기 — P&ID 표준 기호(블로그 배관·P&ID 표) + 접합면까지 틈 메우기
  pidFittingStd(sh, e, sel, v, segs2d, pipeEnds, secOff);
}

// ── P&ID 표준 부속 기호 (v1.0.21) ───────────────────────────────────────────
// 사용자 지시(2026-12-09): P&ID 기호를 블로그 「배관 · P&ID 기호 표」대로.
//   · 레듀샤 = **동심 삼각형** (큰 쪽 수직선 → 작은 쪽 꼭짓점, 안쪽에 배관 선 관통 없음)
//   · 게이트 ▷|◁ · 볼 ▷○◁ · 체크 ▷◀(한쪽 채움) · 버터플라이 |●| · Y 스트레이너 = 보우타이 + Y가지
//   · 플랜지 || · 니쁠·유니온 | | | · 캡 ⊐ · 계기 ○ + PI/TI/FI
// 2D 평면·정면·측면의 도형(planFitting)은 v108 그대로 두고 **P&ID에서만** 이 기호를 쓴다.
function pidFittingStd(sh, e, sel, view, segs2d, pipeEnds, secOff) {
  const v = view;
  const t = e.type;
  let A = fittingAxis2D(e, v);
  let c = projectPoint(e, v);
  // 배관 중심선 위로 **수직 방향으로만** 올린다 (v108 규칙 그대로)
  if (!INSTR_FAM.has(t) && fittingInPlane(e, v) && segs2d && segs2d.length) {
    const sn = snapToPipe2D(c, A, segs2d);
    if (sn) {
      const dx = sn.c[0] - c[0], dy = sn.c[1] - c[1];
      const s0 = dx * A[0] + dy * A[1];
      c = [sn.c[0] - A[0] * s0, sn.c[1] - A[1] * s0];
      A = sn.a;
    }
  }
  const az = [-A[1], A[0]];
  const at = (a, b) => [c[0] + A[0] * a + az[0] * b, c[1] + A[1] * a + az[1] * b];
  const along = (p) => (p[0] - c[0]) * A[0] + (p[1] - c[1]) * A[1];
  const latOf = (p) => Math.abs((p[0] - c[0]) * A[1] - (p[1] - c[1]) * A[0]);
  const pipeL = (a, b) => sh.l(LAYERS.PIPE, a, b, { sel });
  const fitL = (a, b, o) => sh.l(LAYERS.FITTING, a, b, Object.assign({ sel }, o || {}));
  const fitP = (pts, o) => sh.p(LAYERS.FITTING, pts, Object.assign({ closed: true, sel }, o || {}));

  // ── 접합면 — 유로 축과 나란히 놓인 앞뒤 두 면 ────────────────────────────
  let fs = [];
  try { fs = equipConnectFaces(e) || []; } catch (err) { fs = []; }
  const faces = fs.filter((f) => f && f.tip).map((f) => ({ nid: f.nid, p: projectPoint(f.tip, v) }))
    .filter((f) => Number.isFinite(f.p[0]) && latOf(f.p) < 0.08);
  let fA = null, fB = null;
  faces.forEach((f) => {
    const s = along(f.p);
    if (s < -0.002) { if (!fA || s < along(fA.p)) fA = f; }
    else if (s > 0.002) { if (!fB || s > along(fB.p)) fB = f; }
  });
  const halfW = (fA && fB) ? Math.abs(along(fB.p) - along(fA.p)) / 2 : Math.max(0.05, (e.w || 0.2) / 2);
  // 기호 반길이 — 접합면 사이보다 길게 그리지 않는다(밸브가 배관을 덮지 않게)
  const L = Math.min(Math.max(halfW, 0.045), 0.115);
  const bore = e.bore || e.bore1 || '100A';
  const od = odOf(bore);
  // 기호 반높이 — 배관 외경을 따르되 도면에서 읽히는 크기로 묶는다
  const W = Math.min(Math.max(Math.min((e.d || od) / 2, od * 0.62), 0.028), 0.062);
  // v134: 깊이 방향 부속은 2D와 같은 단면 기호(drawSectionFitting)로 — 게이트밸브 스템·핸들바,
  //  Y스트레이너 Y자 다리 힌트로 구분(측면 P&ID).
  if (fittingProjK(e, v) < 0.35 && !INSTR_FAM.has(t) && t !== 'tee') {
    const so = secOff && secOff.get(e.id);
    const cc = so ? [c[0] + so.dx * 1.15, c[1] + so.dy] : c;
    drawSectionFitting(sh, e, cc, Math.max(0.032, Math.min(0.07, od / 2)), sel,
      so ? { thick: 1, anchor: c, stack: so } : { thick: 1 });
    return;
  }

  // 접합면 ↔ 기호 가장자리의 빈틈만 배관 선으로 잇는다 (기호 내부는 비운다)
  //  v1.0.22 — 접합면으로 **사선**을 그리면 수직관 끝이 꺾여 보인다(사용자 `34133`).
  //  같은 쪽에 있는 **배관 끝**까지 배관 중심선 위에서 **곧게** 잇는다.
  const pipeEndNear = (sg) => {
    let best = null;
    (pipeEnds || []).forEach((p) => {
      const dx = p.p[0] - c[0], dy = p.p[1] - c[1];
      const ex = dx * A[0] + dy * A[1];
      const lat = Math.abs(dx * A[1] - dy * A[0]);
      if (lat > 0.04) return;                          // 배관 선에서 비켜 난 것
      if (ex * sg <= 0.002) return;                    // 반대쪽
      if (best && Math.abs(ex) >= Math.abs(best.ex)) return;
      best = { ex, p: p.p };
    });
    return best;
  };
  // sEdge 위치(부호 포함)에서 배관 끝까지 곧게 잇는다
  const joinEnd = (sEdge, sg) => {
    const en = pipeEndNear(sg);
    if (!en) return;
    if (Math.abs(en.ex) <= Math.abs(sEdge) + 0.004) return;   // 배관이 이미 기호에 닿거나 덮음
    pipeL(at(sEdge, 0), en.p);
  };
  const bridge = (ext) => {
    [fA, fB].forEach((f) => {
      if (!f) return;
      const s = along(f.p);
      if (Math.abs(s) <= ext + 0.006) return;
      const sg = s < 0 ? -1 : 1;
      const en = pipeEndNear(sg);
      if (en) {
        if (Math.abs(en.ex) > ext + 0.004) pipeL(at(sg * ext, 0), en.p);
        return;
      }
      pipeL(at(sg * ext, 0), at(s, 0));                // 배관 끝을 못 찾으면 접합면 축 자리까지
    });
  };
  const circlePts = (cc, r, n) => {
    const out = [];
    const k = n || 20;
    for (let i = 0; i < k; i += 1) {
      const a = (i / k) * Math.PI * 2;
      out.push([cc[0] + Math.cos(a) * r, cc[1] + Math.sin(a) * r]);
    }
    return out;
  };

  // ── v147 외벽 용접 소켓·니쁠 — P&ID 단선: 배관 중심선에서 바깥으로 분기되는 짧은 가지 기호 ──
  if ((t === 'socket' || t === 'nipple') && e.mount === 'side') {
    const Lw = Math.max(0.03, Number(e.w) || (t === 'socket' ? socketDims(bore).len : wallNippleLen(bore)));
    // 배관 중심선에 바닥을 앉힌다 — 접합점(c)에서 가장 가까운 단선 위 점
    let base = c;
    if (segs2d && segs2d.length) {
      let best = null;
      for (const s of segs2d) {
        const dx = s[1][0] - s[0][0], dy = s[1][1] - s[0][1];
        const L2 = dx * dx + dy * dy;
        if (L2 < 0.0004) continue;
        let k = ((c[0] - s[0][0]) * dx + (c[1] - s[0][1]) * dy) / L2;
        k = Math.max(0, Math.min(1, k));
        const px = s[0][0] + dx * k, py = s[0][1] + dy * k;
        const dd = Math.hypot(c[0] - px, c[1] - py);
        if (dd < 0.45 && (!best || dd < best.d)) best = { d: dd, p: [px, py] };
      }
      if (best) base = best.p;
    }
    const bAt = (a, b) => [base[0] + A[0] * a + az[0] * b, base[1] + A[1] * a + az[1] * b];
    const H = Math.max(W, 0.038);
    fitL(bAt(0, -H * 1.25), bAt(0, H * 1.25));      // 용접 자리(바닥 링)
    fitL(bAt(0, -H), bAt(Lw, -H));                   // 몸통 두 벽
    fitL(bAt(0, H), bAt(Lw, H));
    fitL(bAt(Lw, -H), bAt(Lw, H));                   // 바깥 끝 면
    if (t === 'socket') fitL(bAt(Lw * 0.62, -H), bAt(Lw * 0.62, H), { thin: true });   // 암나사 구멍
    else {
      fitL(bAt(Lw * 0.55, -H), bAt(Lw * 0.55, H), { thin: true });                    // 수나사 구간
      fitL(bAt(Lw * 0.78, -H), bAt(Lw * 0.78, H), { thin: true });
    }
    return;
  }

  // ── 레듀샤 — 동심 삼각형 ──────────────────────────────────────────────
  //  **큰 관 쪽이 밑변(수직선), 작은 관 쪽이 꼭짓점** — 실제 외경을 비교해 정한다(v1.0.22).
  //   예전에는 `nidA === 'faceA'` 만 보고 정해, 확장(50A→100A) 레듀샤가 거꾸로 그려졌다(사용자 `34133`).
  if (t === 'reducer') {
    const b1 = BORES[e.bore1] ? e.bore1 : bore;
    const b2 = BORES[e.bore2] ? e.bore2 : (BORES[e.bore] ? e.bore : b1);
    const od1 = odOf(b1), od2 = odOf(b2);
    const byNid = (nid) => (fA && fA.nid === nid) ? fA : ((fB && fB.nid === nid) ? fB : null);
    let big = null, small = null;
    if (fA && fB) {
      const aBig = od1 >= od2;                       // bore1(faceA) 쪽이 큰가
      big = byNid(aBig ? 'faceA' : 'faceB');
      small = byNid(aBig ? 'faceB' : 'faceA');
    } else {
      // 한 면만 보이는 경우 — 예전 규칙(faceA 를 밑변으로)
      const nidA = (fA && fA.nid) || '', nidB = (fB && fB.nid) || '';
      big = nidA === 'faceA' ? fA : (nidB === 'faceA' ? fB : fA);
      small = big === fA ? fB : fA;
    }
    if (!big && !small) return;
    const rB = Math.min(Math.max(Math.max(od1, od2) / 2, 0.024), Math.min(0.075, Math.max(0.03, halfW * 1.1)));
    const sBig = big ? along(big.p) : -Math.max(0.03, halfW);
    const sSmall = small ? along(small.p) : Math.max(0.03, halfW);
    if (Math.abs(sSmall - sBig) < 0.004) return;
    fitL(at(sBig, -rB), at(sBig, rB));                       // 큰 쪽 수직선(목)
    fitL(at(sBig, -rB), at(sSmall, 0));                      // 위 → 꼭짓점
    fitL(at(sBig, rB), at(sSmall, 0));                       // 아래 → 꼭짓점
    // 큰·작은 쪽 배관까지 중심선 위에서 곧게 (사선 금지)
    joinEnd(sBig, sBig < 0 ? -1 : 1);
    joinEnd(sSmall, sSmall < 0 ? -1 : 1);
    return;
  }

  // ── 밸브류 ──────────────────────────────────────────────────────────
  if (t === 'valve' || t === 'ball' || t === 'check' || t === 'bfly' || t === 'yvalve') {
    if (t === 'bfly') {
      // 블로그의 |●| — 배관을 가운데 수직선까지 잇고, 찬 원(워퍼)을 얹는다
      bridge(Math.max(W * 0.42, 0.015));
      fitL(at(0, -W), at(0, W));
      sh.f(LAYERS.FITTING, circlePts(c, W * 0.42, 16), { sel });
      return;
    }
    bridge(L);
    // 보우타이 ▷◁ — 두 삼각형, 내부는 비운다
    fitP([at(-L, -W), at(-L, W), at(0, 0)]);
    fitP([at(L, -W), at(L, W), at(0, 0)]);
    if (t === 'valve') fitL(at(0, -W), at(0, W));                  // 게이트 ▷|◁
    if (t === 'ball') sh.c(LAYERS.FITTING, c, W * 0.42, { thin: true, sel });   // 볼 ▷○◁
    if (t === 'check') sh.f(LAYERS.FITTING, [at(-L, -W), at(-L, W), at(0, 0)], { sel });  // ▷◀ — 들어오는 쪽 찬 삼각형
    if (t === 'yvalve') {
      // Y 스트레이너 — 보우타이 + 45° 가지 + 메시 3줄
      const b0 = at(L * 0.05, 0);
      const b1 = at(-L * 0.75, -W * 2.1);
      fitL(b0, b1);
      for (let i = 1; i <= 3; i += 1) {
        const k = i / 4;
        const q = [b0[0] + (b1[0] - b0[0]) * k, b0[1] + (b1[1] - b0[1]) * k];
        fitL([q[0] + A[0] * W * 0.38, q[1] + A[1] * W * 0.38],
          [q[0] - A[0] * W * 0.38, q[1] - A[1] * W * 0.38], { thin: true });
      }
    }
    return;
  }

  // ── 스팀트랩 — 보우타이 + 위쪽 둥근 플로트 챔버(공) (v145) ──────────────
  if (t === 'steam_trap') {
    bridge(L);
    fitP([at(-L, -W), at(-L, W), at(0, 0)]);
    fitP([at(L, -W), at(L, W), at(0, 0)]);
    fitL(at(0, 0), at(0, W * 1.45));
    sh.c(LAYERS.FITTING, at(0, W * 2.15), W * 0.68, { sel });
    return;
  }

  // ── MOV 밸브 — 보우타이 + 긴 스템 + 다이어프램 구동기(원 + 테두리 판) (v145) ──
  if (t === 'mov') {
    bridge(L);
    fitP([at(-L, -W), at(-L, W), at(0, 0)]);
    fitP([at(L, -W), at(L, W), at(0, 0)]);
    fitL(at(0, 0), at(0, W * 1.70));
    sh.c(LAYERS.FITTING, at(0, W * 2.55), W * 1.0, { sel });
    fitL(at(-W * 1.0, W * 1.55), at(W * 1.0, W * 1.55));
    // 다이어프램 상·하 셸 구분 아치
    sh.a(LAYERS.FITTING, at(0, W * 2.55), W * 0.55, 180, 360, { thin: true, sel });
    return;
  }

  // ── 안전·감압밸브 — 보우타이 + 스프링(지그재그) ────────────────────────
  if (t === 'safety_valve') {
    bridge(L);
    fitP([at(-L, -W), at(-L, W), at(0, 0)]);
    fitP([at(L, -W), at(L, W), at(0, 0)]);
    const zig = [at(0, W * 1.05)];
    for (let i = 0; i <= 6; i += 1) {
      zig.push(at((i % 2 ? 1 : -1) * W * 0.42, W * 1.05 + (i + 1) * W * 0.42));
    }
    sh.p(LAYERS.FITTING, zig, { sel });
    return;
  }

  // ── 플랜지 · 니쁠 · 유니온 — 결합방식 기호 ─────────────────────────────
  if (t === 'flange' || t === 'nipple' || t === 'union') {
    const H = Math.max(W, 0.04);
    const ticks = [];
    if (fA) ticks.push(along(fA.p));
    if (fB) ticks.push(along(fB.p));
    if (!ticks.length) ticks.push(-halfW, halfW);
    ticks.forEach((s) => fitL(at(s, -H), at(s, H)));      // || — 양쪽 접합면 링
    if (t === 'union') fitL(at(0, -H * 1.05), at(0, H * 1.05));   // 유니온 — 가운데 링 하나 더
    // 부속 몸통은 배관의 연속 — 두 링 사이를 가는 선으로 잇는다
    if (ticks.length >= 2) {
      const s0 = Math.min(...ticks), s1 = Math.max(...ticks);
      if (s1 - s0 > 0.004) pipeL(at(s0, 0), at(s1, 0));
    }
    return;
  }

  // ── 캡 — 나사박음식 캡/플러그 ⊐ (막힌 끝에서 배관 쪽으로 열린 괄호) ──────
  if (t === 'cap') {
    const H = Math.max(W, od / 2, 0.03);
    const sIn = fA ? along(fA.p) : -halfW;
    const sEnd = fB ? along(fB.p) : halfW;
    const sg = (sEnd === sIn) ? 1 : Math.sign(sEnd - sIn);
    const leg = Math.min(Math.abs(sEnd - sIn) * 0.7, Math.max(0.024, H * 0.85));
    fitL(at(sEnd, -H), at(sEnd, H));                      // 막힌 끝
    fitL(at(sEnd, -H), at(sEnd - sg * leg, -H));          // 위 다리
    fitL(at(sEnd, H), at(sEnd - sg * leg, H));            // 아래 다리
    // 입구(배관 쪽)에서 막힌 끝까지 — 배관 끝과 캡이 끊겨 보이지 않게 잇는다
    if (fA) pipeL(at(sIn, 0), at(sEnd, 0));
    return;
  }

  // ── 플렉시블 조인트 — 주름(지그재그) ──────────────────────────────────
  if (t === 'bellows') {
    bridge(L);
    const zig = [];
    const n = 8;
    for (let i = 0; i <= n; i += 1) {
      const a = -L + (2 * L * i) / n;
      const b = (i === 0 || i === n) ? 0 : (i % 2 ? 1 : -1) * W * 0.9;   // 양 끝은 축에 붙인다
      zig.push(at(a, b));
    }
    sh.p(LAYERS.FITTING, zig, { sel });
    return;
  }

  // ── 계기 — ○ 안에 PI / TI / FI ─────────────────────────────────────
  if (INSTR_FAM.has(t)) {
    const rI = Math.min(Math.max(od * 0.5, 0.042), 0.062);
    const tag = t === 'gauge' ? 'PI' : t === 'thermometer' ? 'TI' : 'FI';
    if (t === 'flow') bridge(rI);                        // 유량계는 배관 사이에 앉는다
    sh.c(LAYERS.FITTING, c, rI, { sel });
    sh.t(LAYERS.TEXT, [c[0], c[1] + rI * 0.42], tag, Math.min(0.11, rI * 1.05), { sel, al: 'c' });
    return;
  }

  // 그 밖의 부속 — 작은 원(예전과 같은 표시)
  bridge(L);
  sh.c(LAYERS.FITTING, c, Math.max(0.03, W), { sel });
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
  // v136 — 가리기 판(MASK)은 화면·인쇄 전용 장식이라 DXF 도형에서는 뺀다.
  prims = (prims || []).filter((p) => p && p.layer !== LAYERS.MASK);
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
  // v132: 중심선·숨은선 선종류를 DXF에도 정의 — 예전엔 CONTINUOUS뿐이라 중심선이 실선으로 나갔다.
  //  패턴값은 mm 단위(도면 단위). CENTER는 긴선-짧은선 일점쇄선.
  g(0, 'TABLE'); g(2, 'LTYPE'); g(70, 3);
  g(0, 'LTYPE'); g(2, 'CONTINUOUS'); g(70, 0); g(3, 'Solid line'); g(72, 65); g(73, 0); g(40, '0.0');
  g(0, 'LTYPE'); g(2, 'CENTER'); g(70, 0); g(3, 'Center ____ _ ____ _ ____'); g(72, 65); g(73, 4); g(40, '50.0');
  g(49, '31.75'); g(49, '-6.35'); g(49, '6.35'); g(49, '-6.35');
  g(0, 'LTYPE'); g(2, 'HIDDEN'); g(70, 0); g(3, 'Hidden __ __ __ __'); g(72, 65); g(73, 2); g(40, '9.525');
  g(49, '6.35'); g(49, '-3.175');
  g(0, 'ENDTAB');
  const used = [];
  prims.forEach((p) => { if (p.layer && !used.includes(p.layer)) used.push(p.layer); });
  Object.keys(DXF_LAYER_ACI).forEach((n) => { if (!used.includes(n)) used.push(n); });
  g(0, 'TABLE'); g(2, 'LAYER'); g(70, used.length);
  const DXF_LAYER_WT = { PIPE: 35, 'PIPE-CENTER': 13, FITTING: 25, EQUIP: 35, DIM: 13, TEXT: 18, 'DXF-REF': 13 };
  used.forEach((name) => {
    g(0, 'LAYER'); g(2, name); g(70, 0);
    g(62, DXF_LAYER_ACI[name] || 7);
    g(6, name === 'PIPE-CENTER' ? 'CENTER' : 'CONTINUOUS');
    g(370, DXF_LAYER_WT[name] || 18); // 선굵기(1/100mm) — CAD에서 굵기 위계 유지
  });
  g(0, 'ENDTAB');
  g(0, 'TABLE'); g(2, 'STYLE'); g(70, 1);
  g(0, 'STYLE'); g(2, 'STANDARD'); g(70, 0); g(40, '0.0'); g(41, '1.0'); g(50, '0.0');
  g(71, 0); g(42, '2.5'); g(3, 'txt'); g(4, '');
  g(0, 'ENDTAB');
  g(0, 'ENDSEC');

  // ── ENTITIES ──
  g(0, 'SECTION'); g(2, 'ENTITIES');
  const entHead = (p, layer) => {
    g(8, layer); g(62, DXF_LAYER_ACI[layer] || 7);
    if (p.lt === 'center') g(6, 'CENTER');
    else if (p.lt === 'hidden') g(6, 'HIDDEN');
    const wt = p.thin ? 13 : (p.thick >= 2 ? 50 : (p.thick ? 35 : null));
    if (wt) g(370, wt);
  };
  prims.forEach((p) => {
    const layer = p.layer || LAYERS.TEXT;
    if (p.k === 'l') {
      const a = p.a, b = p.b;
      if (!a || !b) return;
      g(0, 'LINE'); entHead(p, layer);
      g(10, dxfNum(mm(a[0]))); g(20, dxfNum(mm(-a[1]))); g(30, '0.0');
      g(11, dxfNum(mm(b[0]))); g(21, dxfNum(mm(-b[1]))); g(31, '0.0');
    } else if (p.k === 'p') {
      if (!p.pts || p.pts.length < 2) return;
      g(0, 'LWPOLYLINE'); entHead(p, layer);
      g(90, p.pts.length); g(70, p.closed ? 1 : 0); g(43, '0.0');
      p.pts.forEach((q) => {
        g(10, dxfNum(mm(q[0]))); g(20, dxfNum(mm(-q[1])));
      });
    } else if (p.k === 'f') {
      if (!p.pts || p.pts.length < 3) return;
      // v132: 채움(화살촉 등)은 SOLID로 — 예전 폐합 폴리라인은 CAD에서 빈 삼각형으로 보였다.
      if (p.pts.length === 3 || p.pts.length === 4) {
        const q = p.pts;
        const q4 = q.length === 4 ? q[3] : q[2];
        g(0, 'SOLID'); entHead(p, layer);
        g(10, dxfNum(mm(q[0][0]))); g(20, dxfNum(mm(-q[0][1]))); g(30, '0.0');
        g(11, dxfNum(mm(q[1][0]))); g(21, dxfNum(mm(-q[1][1]))); g(31, '0.0');
        g(12, dxfNum(mm(q[2][0]))); g(22, dxfNum(mm(-q[2][1]))); g(32, '0.0');
        g(13, dxfNum(mm(q4[0]))); g(23, dxfNum(mm(-q4[1]))); g(33, '0.0');
      } else {
        g(0, 'LWPOLYLINE'); entHead(p, layer);
        g(90, p.pts.length); g(70, 1); g(43, '0.0');
        p.pts.forEach((qq) => { g(10, dxfNum(mm(qq[0]))); g(20, dxfNum(mm(-qq[1]))); });
      }
    } else if (p.k === 'c') {
      g(0, 'CIRCLE'); entHead(p, layer);
      g(10, dxfNum(mm(p.c[0]))); g(20, dxfNum(mm(-p.c[1]))); g(30, '0.0');
      g(40, dxfNum(mm(p.r)));
    } else if (p.k === 'a') {
      g(0, 'ARC'); entHead(p, layer);
      g(10, dxfNum(mm(p.c[0]))); g(20, dxfNum(mm(-p.c[1]))); g(30, '0.0');
      g(40, dxfNum(mm(p.r)));
      // 화면(y 아래) → DXF(y 위) 로 뒤집히므로 각도도 부호가 바뀐다.
      g(50, dxfNum(-p.a1)); g(51, dxfNum(-p.a0));
    } else if (p.k === 't') {
      const s = sanitizeDxfText(p.s);
      if (!s) return;
      g(0, 'TEXT'); entHead(p, layer);
      g(10, dxfNum(mm(p.p[0]))); g(20, dxfNum(mm(-p.p[1]))); g(30, '0.0');
      g(40, dxfNum(mm(Math.max(0.02, p.h || 0.15))));
      g(1, s);
      if (p.rot) g(50, dxfNum(-p.rot)); // y축 뒤집힘에 맞춰 회전 부호 반전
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
