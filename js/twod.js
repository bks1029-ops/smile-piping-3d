// 이지배관 — 2D 평면 · 2D P&ID 화면
// ─────────────────────────────────────────────────────────────────────────────
// 3D와 **같은 store 상태**를 직교(정투영) 화면에 그린다. 2D에서 그린 배관·부속·장비는
// 그대로 3D 모델이 되고, 3D에서 고친 것도 다음 프레임에 그대로 나타난다.
//  · 화면 테마(어두움)와 인쇄 테마(흰 종이)를 같은 그리기 코드로 그린다.
//  · 카메라는 (중심 u·v, 배율 px/m) 뿐 — 확대해도 원근 왜곡이 없고 초점이 튀지 않는다.
//  · 손가락: 한 손가락 = 그리기(또는 이동·선택), 두 손가락 = 확대·이동(항상).
import { makePipe } from './store.js?v=158';
import { parseCommand } from './cmd.js?v=158';
import {
  buildPlan, buildPid, refPrims, boundsOf, LAYERS, fmtInt, fmtSigned, pipeTag,
  PLAN_VIEWS, projectPoint, normView, isIsoView, textBox,
} from './dxf.js?v=158';

const FONT = '"Noto Sans KR", "Malgun Gothic", "Apple SD Gothic Neo", system-ui, sans-serif';
const ACCENT = '#ffb340';

const THEME = {
  dark: {
    bg: '#0d1014', grid: '#18212a', grid5: '#243040', axis: '#33475c',
    pipe: '#c9d5e2', center: '#5b6b7d', fill: 'rgba(201,213,226,0.05)',
    fitting: '#ffcf7a', equip: '#8fb6e6', dim: '#7f8fa0', text: '#dbe6f2',
    ref: '#7c8b9c', sel: ACCENT, frame: '#3a4a5c', chrome: '#b9c6d4',
    ui: 'rgba(13,16,20,0.72)',
  },
  paper: {
    bg: '#ffffff', grid: '#eef2f6', grid5: '#dfe6ee', axis: '#c9d4e0',
    pipe: '#10161d', center: '#44535f', fill: 'rgba(22,32,42,0.04)',
    fitting: '#6e4800', equip: '#17457e', dim: '#26333f', text: '#0b1118',
    ref: '#7e8b98', sel: '#b26b00', frame: '#1b2530', chrome: '#1b2530',
    ui: 'rgba(255,255,255,0.86)',
  },
  // v140 — 📐 CAD 뷰(3D 밝은 도면 바탕 #f4f6f9)를 2D·P&ID 5보기에도 같은 톤으로.
  //  흰 종이(paper)와 같은 어두운 선 팔레트이되 바탕만 3D CAD 뷰와 같은 #f4f6f9.
  cad: {
    bg: '#f4f6f9', grid: '#e4e9ef', grid5: '#d3dbe4', axis: '#bcc9d6',
    pipe: '#111820', center: '#4f5f6e', fill: 'rgba(17,24,32,0.05)',
    fitting: '#6b4200', equip: '#12407a', dim: '#23303c', text: '#0b1118',
    ref: '#6f7c8a', sel: '#b26b00', frame: '#1b2530', chrome: '#1b2530',
    ui: 'rgba(255,255,255,0.86)',
  },
};

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const hyp = (dx, dy) => Math.hypot(dx, dy);

// ── v144 — 화면 줌 연동 치수 표시 ────────────────────────────────────────────
//  사용자 제보(2026-12-20): "2d, p&id 치수때문에 라인이 안보여 / 확대를 하면 치수가
//  나타나던지 이건 다 가려져서 아닌거같아" — 축소 화면에서 글자 크기가 최소 8px로
//  고정돼(모델 0.09m×18px/m=1.6px) 치수 숫자가 배관 라인을 통째로 덮었다.
//   · 화면 렌더(!print · 캡처 아님)에서만: 배율 S(px/m)가 DIM_SCALE_ON 미만이면
//     선택한 배관(p.sel) 치수만 남기고 일반 치수(LAYERS.DIM 선·화살촉·숫자)는 숨긴다.
//   · 그 위에서도 치수선의 화면 길이(dimLen×S)가 DIM_SPAN_MIN_PX 미만인 짧은 치수는
//     더 확대해야 나타난다 — 긴 치수부터 차례로 보이고, 충분히 확대하면 거의 모두 보인다.
//   · 인쇄·흰 배경 컷·썸네일(o.print · o.cam)에서는 예전처럼 모든 치수를 그린다.
const DIM_SCALE_ON = 30;        // px/m — 이 배율 이상에서 일반 치수 등장
const DIM_SPAN_MIN_PX = 58;     // 치수선 화면 길이(px) 하한 — 짧은 치수는 더 확대해야

// ── v158 — 치수 글자 크기 표준화 (뮤즈 검토 1번 · 문서 2번) ─────────────────
//  · 모바일 화면: fit 10.5px → 근접 13px. 줌 배율 Z(맞춤=1)로 완만하게
//    `clamp(10.5 + 1.25·log2 Z, 10.0, 13.0)` — 단계 점프 없이 부드럽게 커지고 상한 고정.
//  · A4 인쇄: 화면 줌과 무관하게 물리 mm 고정 — 기본 2.4mm, 하한 1.8mm(축글자·보조표기).
//    (인쇄 캔버스 CSS px ↔ A4 인쇄 mm 환산은 capture() 의 mmPerPx 로 넘긴다.)
const DIM_TEXT_H = 0.09;        // dxf.js T_DIM — 치수 숫자 기본 모델 높이(m)
function screenDimPx(zoomZ) {
  return clamp(10.5 + 1.25 * Math.log2(Math.max(1, zoomZ || 1)), 10.0, 13.0);
}

// ── 글자 상자(OBB) — 회전한 세로 글자까지 실제 모양대로 잰다 (v102) ──────────────
/** 화면 좌표 글자 상자 — 정렬·회전을 반영한 네 꼭짓점의 OBB */
function textObb(q, w, px, al, ang) {
  const x0 = al === 'c' ? -w / 2 : (al === 'r' ? -w : 0);
  const local = [[x0, -px * 0.82], [x0 + w, -px * 0.82], [x0 + w, px * 0.24], [x0, px * 0.24]];
  const c = Math.cos(ang), s = Math.sin(ang);
  const pts = local.map(([x, y]) => [q[0] + x * c - y * s, q[1] + x * s + y * c]);
  const cx = (pts[0][0] + pts[2][0]) / 2;
  const cy = (pts[0][1] + pts[2][1]) / 2;
  return { cx, cy, w, h: px, ang };
}

/** 두 회전 상자가 겹치는지(SAT) — 여유 2px */
function obbHit(a, b) {
  const pad = 2;
  const au = [Math.cos(a.ang), Math.sin(a.ang)], av = [-Math.sin(a.ang), Math.cos(a.ang)];
  const bu = [Math.cos(b.ang), Math.sin(b.ang)], bv = [-Math.sin(b.ang), Math.cos(b.ang)];
  const dx = b.cx - a.cx, dy = b.cy - a.cy;
  for (const [nx, ny] of [au, av, bu, bv]) {
    const ra = Math.abs((a.w / 2) * (au[0] * nx + au[1] * ny)) + Math.abs((a.h / 2) * (av[0] * nx + av[1] * ny));
    const rb = Math.abs((b.w / 2) * (bu[0] * nx + bu[1] * ny)) + Math.abs((b.h / 2) * (bv[0] * nx + bv[1] * ny));
    if (Math.abs(dx * nx + dy * ny) >= ra + rb + pad) return false;
  }
  return true;
}

function distSeg(px, py, ax, ay, bx, by) {
  const dx = bx - ax, dy = by - ay;
  const L2 = dx * dx + dy * dy;
  let t = L2 > 1e-9 ? ((px - ax) * dx + (py - ay) * dy) / L2 : 0;
  t = clamp(t, 0, 1);
  return hyp(px - (ax + dx * t), py - (ay + dy * t));
}

export class TwoD {
  constructor(app) {
    this.app = app;
    this.mode = 'plan';                  // 'plan' | 'pid'
    this.view = 'top';                   // plan 안의 투영 방향: 'top' | 'front' | 'side' (v103)
    this.canvas = null;
    this.dpr = 1;
    this.cams = {
      top: { cx: 0, cy: 0, scale: 55 }, front: { cx: 0, cy: 0, scale: 55 },
      side: { cx: 0, cy: 0, scale: 55 }, pid: { cx: 0, cy: 0, scale: 55 },
    };
    this.step = 1.0;                     // 2D 조이스틱 한 번 톡 = 이 길이(m)
    this.drawMode = false;               // ✏️ 그리기 / 🖐 이동
    this.ortho = true;                   // 직교 스냅
    this.snapOn = true;                  // 기존 배관 끝·장비·격자에 붙기
    this.showDims = true;                // 치수선(mm) 표시
    this.el = 1.5;                       // 이번에 그릴 배관 중심 높이 EL(m)
    this.depth = 0;                      // P&ID에서 그릴 때의 깊이(Z 또는 X, m)
    this.anchor = null;                  // 이어 그리기 시작점 {u,v,wy}
    this.gesture = null;
    this.pointers = new Map();
    this.pinch = null;
    this.sheet = null;
    this.snapHit = null;
    this.preview = null;
    this.dirty = true;
    this.raf = 0;
    this.imgCache = new Map();
    this.attached = false;
    this.axis = 'x';
    this.refSnapPts = null;
  }

  // ── 준비 ────────────────────────────────────────────────────────────────
  attach() {
    if (this.attached) return;
    const vp = document.getElementById('viewport');
    if (!vp) return;
    const cv = document.createElement('canvas');
    cv.id = 'canvas2d';
    cv.className = 'canvas2d';
    cv.setAttribute('aria-label', '2D 배관 도면');
    const scene = document.getElementById('scene');
    if (scene && scene.nextSibling) vp.insertBefore(cv, scene.nextSibling);
    else vp.appendChild(cv);
    this.canvas = cv;
    this.ctx = cv.getContext('2d');
    this.attached = true;
    this.bind();
    this.resize();
  }

  size() {
    if (!this.canvas) return { w: 1, h: 1 };
    const r = this.canvas.getBoundingClientRect();
    return { w: Math.max(1, r.width), h: Math.max(1, r.height) };
  }

  /** 지금 보고 있는 뷰의 카메라 — 평면·정면·측면·대각·P&ID가 각자 확대 위치를 기억한다 */
  get camKey() { return this.mode === 'pid' ? `pid:${this.view}` : this.view; }

  get cam() {
    if (!this.cams[this.camKey]) this.cams[this.camKey] = { cx: 0, cy: 0, scale: 55 };
    return this.cams[this.camKey];
  }

  /** 이 뷰에서 화면 밖(깊이)으로 놓는 좌표 — 정면은 Z, 측면은 X */
  get depthDefault() { return this.depth || 0; }

  /** 도면이 보이는 실제 영역(safe rect) — 화면에 떠 있는 도구 서랍·속성 창·인쇄 패널·하단 도구 바를
   *  빼고 남은 자리. 그리기 좌표와 맞춤(fit)이 모두 이 영역을 기준으로 한다.
   *  v137 — 모바일 바텀시트(화면을 가로로 꽉 채우는 서랍·속성 창)는 아래 여백으로, 인쇄 패널·집중 보기 바도
   *   패널로 잡는다(뮤즈 v136 재검증: 2D 평면 맞춤 시 도면 왼쪽 끝이 왼쪽 패널 아래로 들어감). */
  usable() {
    const { w, h } = this.size();
    let l = 0, t = 0, r = 0, b = 0;
    const vp = document.getElementById('viewport');
    if (!vp) return { x0: 0, y0: 0, w, h };
    const vq = vp.getBoundingClientRect();
    const vis = (el) => {
      if (!el) return null;
      const st = getComputedStyle(el);
      if (st.display === 'none' || st.visibility === 'hidden' || el.hidden) return null;
      const q = el.getBoundingClientRect();
      if (q.width < 40 || q.height < 40) return null;
      // 화면 밖으로 밀려 있는 패널(모바일에서 접힌 서랍 등)은 빼지 않는다
      if (q.bottom <= vq.top + 2 || q.top >= vq.bottom - 2 || q.right <= vq.left + 2 || q.left >= vq.right - 2) return null;
      return q;
    };
    const take = (el) => {
      const q = vis(el);
      if (!q) return;
      // 화면을 가로로 꽉 채우는 아래 시트(모바일 서랍·속성 창) — 아래 여백으로
      const fullW = q.left <= vq.left + 6 && q.right >= vq.right - 6;
      if (fullW) { b = Math.max(b, vq.bottom - q.top + 10); return; }
      if (q.left - vq.left < w * 0.45) l = Math.max(l, q.right - vq.left + 10);
      else if (vq.right - q.right < w * 0.45) r = Math.max(r, vq.right - q.left + 10);
      else if (q.top - vq.top < h * 0.25) t = Math.max(t, q.bottom - vq.top + 10);
    };
    take(document.getElementById('drawer'));
    take(document.getElementById('props'));
    take(document.getElementById('printPanel'));
    take(document.getElementById('focusBar'));
    // v141 — 상단 안내 배너(토스트) 자리는 **언제나** 비워 둔다 — 보기 전환 안내가 떠 있는
    //  순간에만 비우면, 배너가 뜨는 순간 맞춤(fit)이 그 높이를 못 보고 그려서 우대각에서
    //  500 치수선·연장선 끝이 배너 뒤로 들어가는 일이 생긴다(뮤즈 v140 재검증).
    //  배너가 사라져도 자리가 그대로라 도면이 위로 튀지 않는다.
    const BANNER_ZONE = 46;                  // 토스트Host top 10 + 토스트 높이 25.5 + 여유
    t = Math.max(t, BANNER_ZONE);
    // 상단 안내 배너(토스트)가 떠 있으면 그 아래 + 치수선 여유까지 위쪽 여백으로 잡는다.
    //  v141 — 토스트가 막 생겨 들어오는 애니메이션 중에는 계산된 opacity가 0이라 예전 필터에 걸렸다.
    //  이제 페이드아웃(인라인 opacity=0)만 빼고, 화면에 있는 토스트는 바로 반영한다.
    const toastHost = document.getElementById('toastHost');
    if (toastHost) {
      const live = Array.from(toastHost.querySelectorAll('.toast')).filter((el) => {
        const st = getComputedStyle(el);
        if (st.display === 'none' || st.visibility === 'hidden') return false;
        if (el.style && el.style.opacity === '0') return false;   // 사라지는 중(페이드아웃)
        const q = el.getBoundingClientRect();
        return q.width >= 40 && q.height >= 12 && q.bottom > vq.top + 2 && q.top < vq.bottom - 2;
      });
      if (live.length) {
        const qs = live.map((el) => el.getBoundingClientRect());
        const bt = Math.min(...qs.map((q) => q.top)) - vq.top;
        const bb = Math.max(...qs.map((q) => q.bottom)) - vq.top;
        if (bt < h * 0.3) t = Math.max(t, bb + 16);
      }
    }
    // 하단 도구 바(#twoBar · 2D 조이스틱 #twoPad · 키보드 바) — 화면 아래쪽이면 아래 여백으로
    ['twoBar', 'twoPad', 'kbDirBar'].forEach((id) => {
      const q = vis(document.getElementById(id));
      if (!q) return;
      if (q.top - vq.top > h * 0.45) b = Math.max(b, vq.bottom - q.top + 16);
      else t = Math.max(t, q.bottom - vq.top + 12);
    });
    return { x0: l, y0: t, w: Math.max(80, w - l - r), h: Math.max(80, h - t - b) };
  }

  resize() {
    if (!this.canvas) return;
    const { w, h } = this.size();
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    this.dpr = dpr;
    this.canvas.width = Math.round(w * dpr);
    this.canvas.height = Math.round(h * dpr);
    if (this._fitPending && this.app.mode !== '3d') { this.fit(); return; }
    this.schedule();
  }

  setMode(mode) {
    const m = mode === 'pid' ? 'pid' : 'plan';
    if (this.mode === m) return;
    this.mode = m;
    this.anchor = null;
    this.preview = null;
    this.schedule();
  }

  /** 2D 평면 · 정면 · 측면 전환 (v103) */
  setView(view) {
    const v = normView(view);
    if (this.view === v) return;
    this.view = v;
    this.anchor = null;
    this.anchor3 = null;
    this.preview = null;
    this.schedule();
    this.app.updateTwoBar();
  }

  schedule() {
    this.dirty = true;
    // 3D 화면이면 그리지 않는다 — 2D로 돌아올 때 한 번 그린다(배터리·CPU).
    if (this.app.mode === '3d') return;
    if (this.raf) return;
    this.raf = requestAnimationFrame(() => {
      this.raf = 0;
      if (this.dirty) this.draw();
    });
  }

  // ── 좌표 ────────────────────────────────────────────────────────────────
  toScreen(u, v) {
    const V = this.usable();
    const c = this.cam;
    return [V.x0 + V.w / 2 + (u - c.cx) * c.scale, V.y0 + V.h / 2 + (v - c.cy) * c.scale];
  }

  toModel(px, py) {
    const V = this.usable();
    const c = this.cam;
    return [c.cx + (px - V.x0 - V.w / 2) / c.scale, c.cy + (py - V.y0 - V.h / 2) / c.scale];
  }

  /** 2D 모델 좌표 → 3D 월드(m) — P&ID도 2D 평면과 **같은 규칙**을 쓴다(v106) */
  toWorld(p) {
    const out = this.view === 'top' ? this.el : this.depthDefault;
    const wy = p.wy == null ? out : p.wy;
    if (this.view === 'front') return { x: p.u, y: -p.v, z: wy };   // u = X, v = -Y
    if (this.view === 'side') return { x: wy, y: -p.v, z: p.u };    // u = Z, v = -Y
    return { x: p.u, y: wy, z: p.v };                               // u = X, v = Z
  }

  /** 3D 월드 → 2D 모델 좌표 (wy = 이 뷰의 화면 밖 좌표) */
  fromWorld(q, wy) {
    if (this.view === 'front') return { u: q.x, v: -q.y, wy: wy == null ? q.z : wy };
    if (this.view === 'side') return { u: q.z, v: -q.y, wy: wy == null ? q.x : wy };
    return { u: q.x, v: q.z, wy: wy == null ? q.y : wy };
  }

  // ── 그리기 ──────────────────────────────────────────────────────────────
  buildSheet() {
    const app = this.app;
    const st = app.state;
    const sel = app.selection && app.selection.kind ? app.selection.id : null;
    const o = { selId: sel, dimAll: !!this.showDims, view: this.view };
    let sheet;
    if (this.mode === 'pid') {
      sheet = buildPid(st, o);
    } else {
      sheet = buildPlan(st, o);
    }
    // 참조 DXF 도면 — 뒤에 깔린다(변환 결과는 rev 가 바뀔 때만 다시 만든다)
    const ref = st.dxfRef;
    if (ref && ref.visible && ref.prims && ref.prims.length) {
      const key = ref.rev || 0;
      let rp = null;
      if (this._refCache && this._refCache.key === key) rp = this._refCache.prims;
      else {
        rp = refPrims(ref);
        this._refCache = { key, prims: rp };
        this.refSnapPts = null;
      }
      const prims = rp.concat(sheet.prims);
      sheet = { ...sheet, prims, bounds: boundsOf(prims) };
    }
    this.sheet = sheet;
    return sheet;
  }

  draw() {
    this.dirty = false;
    if (!this.ctx || !this.canvas) return;
    const { w, h } = this.size();
    const ctx = this.ctx;
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    const sheet = this.buildSheet();
    // v140 — CAD 뷰가 켜져 있으면 2D·P&ID 5보기도 밝은 도면 바탕 + 어두운 선으로.
    //  CAD 뷰를 끄면(다크 복귀) 예전 2D 다크 화면 그대로 돌아온다.
    this.paint(ctx, w, h, { theme: this.app.cadView ? 'cad' : 'dark', sheet, ui: true });
  }

  paint(ctx, w, h, o) {
    const T = THEME[o.theme] || THEME.dark;
    const sheet = o.sheet || this.buildSheet();
    const cam = o.cam || this.cam;            // v134 — 썸네일은 도면 경계에 맞춘 임시 카메라를 넘긴다
    const S = cam.scale;
    const V = o.usable || this.usable();
    const lwMul = o.lineMul || 1;             // v134 — 작은 썸네일에서도 선이 살아남도록 굵기 배수
    const X = (u) => V.x0 + V.w / 2 + (u - cam.cx) * S;
    const Y = (v) => V.y0 + V.h / 2 + (v - cam.cy) * S;
    const PT = (q) => [X(q[0]), Y(q[1])];
    // v158 — 글자 크기 기준: 화면은 줌 배율 Z(맞춤=1), A4 인쇄는 물리 mm 환산(mmPerPx)
    let zoomZ = o.zoomZ;
    if (zoomZ == null) {
      const fs = o.ui ? this.fitScaleOf(sheet, V) : null;
      zoomZ = fs ? S / fs : 1;
    }
    const textScale = { zoomZ, mmPerPx: o.print ? (o.printMm || 0) : 0, cam: !!o.cam };

    ctx.save();
    ctx.fillStyle = T.bg;
    ctx.fillRect(0, 0, w, h);
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';

    if (!o.print) this.paintGrid(ctx, w, h, T, X, Y, S); // v132: 인쇄 도면에 격자 없음
    if (!o.cam && this.mode !== 'pid' && this.view === 'top') this.paintFloorPlan(ctx, T, S, X, Y);
    if (!o.cam && this.mode !== 'pid' && this.view !== 'top') this.paintFloorLine(ctx, T, X, Y, S, V);

    // ── 원시 도형 ──
    const used = [];
    // v144 — 화면에서만 줌 연동 치수 표시(인쇄·컷·썸네일은 예전 그대로 전부 그린다)
    const zoomDim = !!o.ui && !o.print && !o.cam;
    sheet.prims.forEach((p) => this.paintPrim(ctx, p, T, PT, S, used, !!o.print, lwMul, zoomDim, textScale));

    // ── 화면 전용 표시(스냅·미리보기·기준선) ──
    if (o.ui) {
      this.paintRiserLabels(ctx, T, PT);
      this.paintAnchor(ctx, T, PT, S);
      this.paintPreview(ctx, T, PT, S);
      this.paintSnapMark(ctx, T, PT);
    }
    ctx.restore();
  }

  paintGrid(ctx, w, h, T, X, Y, S) {
    // 화면 간격이 14px 이상이 되도록 단계(0.5·1·2·5·10·20·50m)를 고른다
    const steps = [0.25, 0.5, 1, 2, 5, 10, 20, 50, 100];
    let step = steps[steps.length - 1];
    for (const s of steps) { if (s * S >= 14) { step = s; break; } }
    const u0 = this.cam.cx - (w / 2) / S, u1 = this.cam.cx + (w / 2) / S;
    const v0 = this.cam.cy - (h / 2) / S, v1 = this.cam.cy + (h / 2) / S;
    ctx.save();
    ctx.lineWidth = 1;
    for (let u = Math.floor(u0 / step) * step; u <= u1; u += step) {
      const major = Math.abs(u / (step * 5) - Math.round(u / (step * 5))) < 1e-6;
      ctx.strokeStyle = major ? T.grid5 : T.grid;
      const x = Math.round(X(u)) + 0.5;
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
    }
    for (let v = Math.floor(v0 / step) * step; v <= v1; v += step) {
      const major = Math.abs(v / (step * 5) - Math.round(v / (step * 5))) < 1e-6;
      ctx.strokeStyle = major ? T.grid5 : T.grid;
      const y = Math.round(Y(v)) + 0.5;
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
    }
    // 원점 축
    ctx.strokeStyle = T.axis;
    ctx.lineWidth = 1.4;
    const ox = Math.round(X(0)) + 0.5, oy = Math.round(Y(0)) + 0.5;
    ctx.beginPath(); ctx.moveTo(ox, 0); ctx.lineTo(ox, h); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, oy); ctx.lineTo(w, oy); ctx.stroke();
    ctx.restore();
  }

  /** 정면·측면 — 바닥(EL 0) 기준선을 조금 진하게 그어 준다 */
  paintFloorLine(ctx, T, X, Y, S, V) {
    const { w } = this.size();
    const y = Math.round(Y(0)) + 0.5;
    ctx.save();
    ctx.strokeStyle = T.axis;
    ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
    ctx.fillStyle = T.dim;
    ctx.font = `500 9px ${FONT}`;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    // v140 — 왼쪽 도구 패널 뒤로 숨던 `FL 0` 꼬리표를 가시 영역(V) 안쪽에 적는다.
    const lx = V ? Math.round(V.x0 + 8) : 6;
    ctx.fillText('FL 0', lx, y - 8);
    ctx.restore();
  }

  paintFloorPlan(ctx, T, S, X, Y) {
    const p = this.app.state.floorPlan;
    if (!p || !p.src || !p.visible) return;
    let img = this.imgCache.get(p.src);
    if (!img) {
      img = new Image();
      img.onload = () => this.schedule();
      img.src = p.src;
      this.imgCache.set(p.src, img);
    }
    if (!img.complete || !img.naturalWidth) return;
    const wm = p.width || 12;
    const hm = wm / (p.aspect || 1);
    ctx.save();
    ctx.globalAlpha = clamp(p.opacity == null ? 0.55 : p.opacity, 0.02, 1) * 0.9;
    ctx.translate(X(p.x || 0), Y(p.z || 0));
    ctx.rotate(((p.rot || 0) * Math.PI) / 180);
    ctx.drawImage(img, (-wm / 2) * S, (-hm / 2) * S, wm * S, hm * S);
    ctx.restore();
  }

  paintPrim(ctx, p, T, PT, S, used, print, lwMul, zoomDim, ts) {
    // v144 — 화면 줌 연동 치수: 멀리선 선택 배관(p.sel) 치수만, 확대할수록 긴 치수부터 나타난다.
    if (zoomDim && p.layer === LAYERS.DIM && !p.sel) {
      if (S < DIM_SCALE_ON) return;
      if (p.dimLen != null && p.dimLen * S < DIM_SPAN_MIN_PX) return;
    }
    const byLayer = {
      [LAYERS.MASK]: T.bg,                           // v136 — 단면 기호 펼침 뒤 가리기 판(배경색)
      [LAYERS.PIPE]: T.pipe,
      [LAYERS.PIPE_C]: T.center,
      [LAYERS.FITTING]: T.fitting,
      [LAYERS.EQUIP]: T.equip,
      [LAYERS.DIM]: T.dim,
      [LAYERS.TEXT]: T.text,
    };
    const color = p.sel ? T.sel : (p.ref ? T.ref : (p.dim ? T.dim : (byLayer[p.layer] || T.text)));
    // v132: 굵기 위계 — 장비 외곽(thick 2) > 배관·부속(thick 1) > 일반 > 치수 > 중심·보조선(thin).
    //  인쇄에서는 한 단계씩 굵게(축소 인쇄에서도 선이 살아남게).
    const base = (p.ref ? 0.9
      : p.thick >= 2 ? (print ? 3.4 : 2.6)
        : p.thick ? (print ? 2.6 : 2.0)
          : p.thin ? (print ? 1.15 : 1.0)
            : p.layer === LAYERS.DIM ? (print ? 1.3 : 1.1)
              : (print ? 2.0 : 1.6)) * (lwMul || 1);
    ctx.save();
    ctx.strokeStyle = color;
    ctx.fillStyle = color;
    ctx.lineWidth = base * (p.sel ? 1.35 : 1);
    if (p.dash) {
      // 종이 공간 선종류 — 전체 맞춤으로 배율이 작아져도 패턴이 뭉개지지 않게 px 하한
      ctx.setLineDash(p.dash.map((d, i) => Math.max(d * S, i === 0 ? (print ? 13 : 11) : 3)));
    }
    if (p.k === 'l') {
      const a = PT(p.a), b = PT(p.b);
      ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
    } else if (p.k === 'p') {
      if (!p.pts.length) return;
      ctx.beginPath();
      p.pts.forEach((q, i) => {
        const s = PT(q);
        if (i) ctx.lineTo(s[0], s[1]); else ctx.moveTo(s[0], s[1]);
      });
      if (p.closed) ctx.closePath();
      ctx.stroke();
      if (p.fill) { ctx.fillStyle = p.fill; ctx.fill(); }
    } else if (p.k === 'f') {
      if (!p.pts.length) return;
      ctx.beginPath();
      p.pts.forEach((q, i) => {
        const s = PT(q);
        if (i) ctx.lineTo(s[0], s[1]); else ctx.moveTo(s[0], s[1]);
      });
      ctx.closePath();
      ctx.fill();
    } else if (p.k === 'c') {
      const c = PT(p.c);
      const r = Math.max(0.6, p.r * S);
      ctx.beginPath(); ctx.arc(c[0], c[1], r, 0, Math.PI * 2); ctx.stroke();
    } else if (p.k === 'a') {
      const c = PT(p.c);
      const r = Math.max(0.6, p.r * S);
      const a0 = (p.a0 * Math.PI) / 180, a1 = (p.a1 * Math.PI) / 180;
      ctx.beginPath();
      ctx.arc(c[0], c[1], r, a0, a1, a1 < a0);
      ctx.stroke();
    } else if (p.k === 't') {
      if (!p.s) return;
      // v158 — 치수 글자 크기 표준화 (뮤즈 검토 1번)
      //  · 화면: fit 10.5px ~ 근접 13px (줌 배율 Z(맞춤=1) 로그 보간 · 상한 13px 고정)
      //  · A4 인쇄(흰 종이): 물리 mm 기준 — 기본 2.4mm, 하한 1.8mm
      //  · 컷·썸네일 캔버스: 예전 클램프 유지
      const ts2 = ts || {};
      const hT = p.h || 0.16;
      const ratio = clamp(hT / DIM_TEXT_H, 0.7, 1.25);   // 치수 숫자(T_DIM) 기준 상대 크기
      let px;
      if (print) {
        if (ts2.mmPerPx > 0) {
          // 기본 2.4mm(비례) · 하한 1.8mm · 상한은 모델 글자 높이×배율(다단 축소 컷에서 도면 밖으로 넘치지 않게)
          const targetPx = (2.4 * ratio) / ts2.mmPerPx;
          const capPx = Math.max(hT * S, 0.5);
          const floorPx = Math.min(1.8 / ts2.mmPerPx, capPx);
          px = Math.min(Math.max(targetPx, floorPx), capPx);
        } else px = Math.max(11, Math.min(15, hT * S));
      } else if (ts2.cam) {
        px = Math.max(8, Math.min(12.5, hT * S));
      } else {
        px = clamp(screenDimPx(ts2.zoomZ) * ratio, 9.0, 13.0);
      }
      ctx.font = `${p.sel ? 700 : 500} ${px}px ${FONT}`;
      const wpx = ctx.measureText(p.s).width;
      const ang = ((p.rot || 0) * Math.PI) / 180;
      const q0 = PT(p.p);
      let q = q0;
      if (used) {
        // 세로(회전) 글자까지 실제 모양(OBB)으로 보고, 겹치면 비켜 놓거나 생략한다.
        let box = textObb(q0, wpx, px, p.al, ang);
        if (!p.sel && !p.ref) {
          const step = px + 3;
          // v144 — 화면의 일반 치수 숫자는 제자리([0,0])만 본다: 비켜 놓으면 치수선에서
          //  떨어져 다른 배관 위에 얹히기 쉽다. 자리가 막혀 있으면 과감히 생략한다.
          const onlyHere = zoomDim && p.layer === LAYERS.DIM;
          const cands = onlyHere ? [[0, 0]] : [[0, 0], [0, -step], [0, step], [0, -step * 2], [0, step * 2],
            [wpx * 0.5 + 8, 0], [-wpx * 0.5 - 8, 0], [0, -step * 3], [0, step * 3],
            [0, -step * 4], [0, step * 4], [wpx + 10, -step], [-wpx - 10, -step]];
          let found = false;
          for (const [dx, dy] of cands) {
            const qq = [q0[0] + dx, q0[1] + dy];
            const bb = textObb(qq, wpx, px, p.al, ang);
            if (!used.some((u) => obbHit(bb, u))) { box = bb; q = qq; found = true; break; }
          }
          // v144 — 배관이 많이 겹치는 축소 화면에서 치수 숫자가 라인을 덮지 않도록:
          //  선택한 배관(p.sel)이 아니면 일반 치수 숫자도 겹칠 때 생략한다(인쇄는 예전처럼 모두).
          if (!found) {
            if (p.layer !== LAYERS.DIM) return;
            if (zoomDim && !p.sel) return;
          }
        }
        used.push(box);
        // 검증용 — 화면에 실제로 그린 글자 상자를 남긴다(겹침 자동 검사)
        if (this._boxLog) this._boxLog.push({ ...box, s: p.s });
      }
      ctx.textAlign = p.al === 'c' ? 'center' : (p.al === 'r' ? 'right' : 'left');
      ctx.textBaseline = 'alphabetic';
      ctx.save();
      ctx.translate(q[0], q[1]);
      if (p.rot) ctx.rotate((p.rot * Math.PI) / 180);
      // 어두운 배경에서 글자가 배관 선에 묻히지 않게 얇은 테두리를 준다
      ctx.lineWidth = print ? 2 : 3;
      ctx.strokeStyle = T.bg;
      ctx.globalAlpha = print ? 0.55 : 0.72;
      ctx.strokeText(p.s, 0, 0);
      ctx.globalAlpha = 1;
      ctx.fillText(p.s, 0, 0);
      ctx.restore();
    }
    ctx.restore();
  }

  paintRiserLabels() { /* 높이 라벨은 도면 원시 도형에 이미 들어 있다 */ }

  paintAnchor(ctx, T, PT, S) {
    const a = this.anchor;
    if (!a) return;
    const p = PT([a.u, a.v]);
    ctx.save();
    ctx.strokeStyle = T.sel;
    ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.arc(p[0], p[1], 4.5, 0, Math.PI * 2); ctx.stroke();
    ctx.setLineDash([4, 4]);
    ctx.globalAlpha = 0.5;
    ctx.beginPath(); ctx.moveTo(p[0] - 14, p[1]); ctx.lineTo(p[0] + 14, p[1]); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(p[0], p[1] - 14); ctx.lineTo(p[0], p[1] + 14); ctx.stroke();
    ctx.restore();
  }

  paintPreview(ctx, T, PT, S) {
    const pv = this.preview;
    if (!pv || !pv.b) return;
    const a = PT([pv.a.u, pv.a.v]);
    const b = PT([pv.b.u, pv.b.v]);
    const L = hyp(pv.b.u - pv.a.u, pv.b.v - pv.a.v);
    ctx.save();
    ctx.strokeStyle = T.sel;
    ctx.lineWidth = Math.max(3, 0.09 * S);
    ctx.globalAlpha = 0.55;
    ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
    ctx.globalAlpha = 1;
    ctx.setLineDash([5, 4]);
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
    ctx.setLineDash([]);
    // 길이(mm) + 높이
    const mm = Math.round(L * 1000);
    const label = `${fmtInt(mm)} mm`;
    ctx.font = `700 12px ${FONT}`;
    const tw = ctx.measureText(label).width + 14;
    const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2 - 18;
    ctx.fillStyle = 'rgba(12,16,20,0.9)';
    ctx.strokeStyle = T.sel;
    ctx.lineWidth = 1;
    const rx = clamp(mx - tw / 2, 4, this.size().w - tw - 4);
    const ry = clamp(my - 16, 4, this.size().h - 22);
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(rx, ry, tw, 20, 6); else ctx.rect(rx, ry, tw, 20);
    ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#ffe9c2';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, rx + tw / 2, ry + 10.5);
    // 두 끝 표시
    ctx.fillStyle = T.sel;
    [a, b].forEach((q) => { ctx.beginPath(); ctx.arc(q[0], q[1], 3, 0, Math.PI * 2); ctx.fill(); });
    ctx.restore();
  }

  paintSnapMark(ctx, T, PT) {
    const s = this.snapHit;
    if (!s) return;
    const p = PT([s.u, s.v]);
    const { w, h } = this.size();
    ctx.save();
    // 정렬선 — 스냅한 자리를 화면 끝까지 가는 얇은 점선으로만 보여 준다(움직이지 않는다).
    ctx.strokeStyle = T.sel;
    ctx.globalAlpha = 0.28;
    ctx.lineWidth = 1;
    ctx.setLineDash([3, 5]);
    ctx.beginPath(); ctx.moveTo(0, p[1]); ctx.lineTo(w, p[1]); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(p[0], 0); ctx.lineTo(p[0], h); ctx.stroke();
    ctx.setLineDash([]);
    ctx.globalAlpha = 1;
    ctx.lineWidth = 1.6;
    if (s.kind === 'end' || s.kind === 'nozzle') {
      ctx.strokeRect(p[0] - 5, p[1] - 5, 10, 10);
    } else {
      ctx.beginPath(); ctx.arc(p[0], p[1], 5, 0, Math.PI * 2); ctx.stroke();
    }
    ctx.restore();
  }

  // ── 스냅 ────────────────────────────────────────────────────────────────
  snapCandidates() {
    const st = this.app.state;
    const out = [];
    const push = (q, wy, label, kind) => {
      const m = this.fromWorld(q, wy);
      out.push({ u: m.u, v: m.v, wy: m.wy, label, kind: kind || 'end' });
    };
    (st.pipes || []).forEach((p) => {
      const pts = p.points || [];
      if (!pts.length) return;
      [pts[0], pts[pts.length - 1]].forEach((q, i) => {
        if (i === 1 && pts.length === 1) return;
        push(q, q.y, `${pipeTag(p)} ${i ? '끝' : '시작'}`);
      });
    });
    (st.equipment || []).forEach((e) => {
      push({ x: e.x, y: e.y, z: e.z }, e.y, e.name || '장비');
    });
    return out;
  }

  refSnapCandidates() {
    const ref = this.app.state.dxfRef;
    if (!ref || !ref.visible || !ref.prims || !ref.prims.length) return [];
    if (this.refSnapPts && this.refSnapPts.rev === (ref.rev || 0)) return this.refSnapPts.pts;
    const pts = [];
    const rp = (this._refCache && this._refCache.key === (ref.rev || 0)) ? this._refCache.prims : refPrims(ref);
    rp.forEach((p) => {
      if (pts.length > 1500) return;
      const add = (q) => pts.push({ u: q[0], v: q[1], label: 'DXF 참조', kind: 'ref' });
      if (p.k === 'l') { add(p.a); add(p.b); }
      else if (p.k === 'p') { p.pts.forEach(add); }
      else if (p.k === 'c') { add([p.c[0] + p.r, p.c[1]]); }
    });
    this.refSnapPts = { rev: ref.rev || 0, pts };
    return pts;
  }

  snapPoint(px, py, from) {
    const tol = 14;
    let best = null;
    if (this.snapOn) {
      const cands = this.snapCandidates().concat(this.refSnapCandidates());
      cands.forEach((c) => {
        const s = this.toScreen(c.u, c.v);
        const d = hyp(s[0] - px, s[1] - py);
        if (d <= tol && (!best || d < best.d)) best = { ...c, d };
      });
    }
    let m = this.toModel(px, py);
    let snapped = false;
    if (best) { m = [best.u, best.v]; snapped = true; }
    else {
      // 격자 100mm
      m = [Math.round(m[0] * 10) / 10, Math.round(m[1] * 10) / 10];
    }
    const pt = { u: m[0], v: m[1], wy: best ? best.wy : undefined };
    // 직교 — 시작점이 있으면 가로/세로로 붙이고, 45°에 가까우면 정확히 45°로 맞춘다.
    if (this.ortho && from && !best) {
      const du = pt.u - from.u, dv = pt.v - from.v;
      const a = Math.atan2(Math.abs(dv), Math.abs(du)) * 180 / Math.PI;
      if (Math.abs(a - 45) <= 6) {
        const m = (Math.abs(du) + Math.abs(dv)) / 2;
        pt.u = from.u + Math.sign(du || 1) * m;
        pt.v = from.v + Math.sign(dv || 1) * m;
      } else if (a < 45) {
        pt.v = from.v;
      } else {
        pt.u = from.u;
      }
    }
    this.snapHit = snapped ? best : (this.ortho && from ? { u: pt.u, v: pt.v, kind: 'ortho' } : null);
    return pt;
  }

  // ── 히트 테스트 ─────────────────────────────────────────────────────────
  pickAt(px, py) {
    const sheet = this.sheet || this.buildSheet();
    let best = null;
    sheet.items.forEach((it) => {
      if (it.kind === 'pipe') {
        for (let i = 1; i < it.pts.length; i += 1) {
          const a = this.toScreen(it.pts[i - 1][0], it.pts[i - 1][1]);
          const b = this.toScreen(it.pts[i][0], it.pts[i][1]);
          const d = distSeg(px, py, a[0], a[1], b[0], b[1]);
          if (d <= 12 && (!best || d < best.d)) best = { kind: 'pipe', id: it.id, d };
        }
        if (it.pts.length === 1) {
          const a = this.toScreen(it.pts[0][0], it.pts[0][1]);
          const d = hyp(a[0] - px, a[1] - py);
          if (d <= 12 && (!best || d < best.d)) best = { kind: 'pipe', id: it.id, d };
        }
      }
    });
    if (best) return best;
    sheet.items.forEach((it) => {
      if (it.kind !== 'equipment') return;
      const c = this.toScreen(it.p[0], it.p[1]);
      const r = Math.max(14, it.r * this.cam.scale * 0.9);
      const d = hyp(c[0] - px, c[1] - py) - r;
      if (d <= 0 && (!best || d < best.d)) best = { kind: 'equipment', id: it.id, d };
    });
    return best;
  }

  endCatcherAt(px, py) {
    const app = this.app;
    const sel = app.selection;
    if (!sel || sel.kind !== 'pipe') return null;
    const pipe = (app.state.pipes || []).find((p) => p.id === sel.id);
    if (!pipe || !pipe.points || pipe.points.length < 2) return null;
    const idxs = [0, pipe.points.length - 1];
    for (const i of idxs) {
      const q = pipe.points[i];
      const m = this.fromWorld(q, q.y);
      const s = this.toScreen(m.u, m.v);
      if (hyp(s[0] - px, s[1] - py) <= 16) return { pipeId: pipe.id, index: i };
    }
    return null;
  }

  // ── 포인터 ──────────────────────────────────────────────────────────────
  bind() {
    const cv = this.canvas;
    const pos = (ev) => {
      const r = cv.getBoundingClientRect();
      return [ev.clientX - r.left, ev.clientY - r.top];
    };
    cv.addEventListener('pointerdown', (ev) => {
      ev.preventDefault();
      cv.focus({ preventScroll: true });
      try { cv.setPointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
      this.pointers.set(ev.pointerId, pos(ev));
      if (this.pointers.size === 2) {
        const [a, b] = Array.from(this.pointers.values());
        this.pinch = {
          d0: hyp(a[0] - b[0], a[1] - b[1]),
          mid: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2],
          scale0: this.cam.scale,
          cam0: { cx: this.cam.cx, cy: this.cam.cy },
        };
        this.gesture = { type: 'pinch' };
        this.preview = null;
        this.schedule();
        return;
      }
      if (this.pointers.size > 2) return;
      const [px, py] = pos(ev);
      if (this.drawMode) {
        const st = this.snapPoint(px, py, this.anchor);
        this.gesture = { type: 'draw', start: st, px0: px, py0: py, moved: false };
        this.preview = { a: st, b: st };
      } else {
        const end = this.endCatcherAt(px, py);
        if (end) {
          this.app.pushUndo('2D 끝점 이동');
          this.gesture = { type: 'enddrag', ...end, px0: px, py0: py, moved: false };
        } else {
          this.gesture = { type: 'pan', px0: px, py0: py, cam0: { cx: this.cam.cx, cy: this.cam.cy }, moved: false };
        }
      }
      this.schedule();
    }, { passive: false });

    cv.addEventListener('pointermove', (ev) => {
      if (!this.pointers.has(ev.pointerId)) {
        // 지나가는 손가락 — 스냅 표시만
        if (!this.drawMode) return;
        const [px, py] = pos(ev);
        this.snapPoint(px, py, this.anchor || this.gesture && this.gesture.start);
        this.schedule();
        return;
      }
      this.pointers.set(ev.pointerId, pos(ev));
      const g = this.gesture;
      if (!g) return;
      const [px, py] = pos(ev);
      if (g.type === 'pinch') {
        const pts = Array.from(this.pointers.values());
        if (pts.length < 2 || !this.pinch) return;
        const [a, b] = pts;
        const d = Math.max(6, hyp(a[0] - b[0], a[1] - b[1]));
        const mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
        const k = d / Math.max(1, this.pinch.d0);
        const sc = clamp(this.pinch.scale0 * k, 4, 900);
        const V = this.usable();
        // 처음 잡은 지점의 모델 좌표가 손가락 아래 그대로 있게
        const mu = this.pinch.cam0.cx + (this.pinch.mid[0] - V.x0 - V.w / 2) / this.pinch.scale0;
        const mv = this.pinch.cam0.cy + (this.pinch.mid[1] - V.y0 - V.h / 2) / this.pinch.scale0;
        this.cam.scale = sc;
        this.cam.cx = mu - (mid[0] - V.x0 - V.w / 2) / sc;
        this.cam.cy = mv - (mid[1] - V.y0 - V.h / 2) / sc;
        this.schedule();
        return;
      }
      if (g.type === 'pan') {
        const dx = px - g.px0, dy = py - g.py0;
        if (Math.abs(dx) + Math.abs(dy) > 6) g.moved = true;
        this.cam.cx = g.cam0.cx - dx / this.cam.scale;
        this.cam.cy = g.cam0.cy - dy / this.cam.scale;
        this.schedule();
        return;
      }
      if (g.type === 'draw') {
        const st = this.snapPoint(px, py, g.start);
        this.preview = { a: g.start, b: st };
        if (hyp(px - g.px0, py - g.py0) > 8) g.moved = true;
        this.schedule();
        return;
      }
      if (g.type === 'enddrag') {
        const pipe = (this.app.state.pipes || []).find((p) => p.id === g.pipeId);
        if (!pipe) return;
        const other = pipe.points[g.index === 0 ? 1 : pipe.points.length - 2];
        const from = other ? this.fromWorld(other, other.y) : null;
        const st = this.snapPoint(px, py, from);
        const wpt = this.toWorld(st);
        pipe.points[g.index] = {
          x: Math.round(wpt.x * 1000) / 1000,
          y: Math.round(wpt.y * 1000) / 1000,
          z: Math.round(wpt.z * 1000) / 1000,
        };
        if (hyp(px - g.px0, py - g.py0) > 4) g.moved = true;
        this.app.refreshScene();
        return;
      }
    }, { passive: false });

    const finish = (ev) => {
      const had = this.pointers.delete(ev.pointerId);
      const g = this.gesture;
      if (g && g.type === 'pinch') {
        if (this.pointers.size < 2) { this.pinch = null; this.gesture = null; }
        return;
      }
      if (!had || !g) return;
      const [px, py] = pos(ev);
      this.gesture = null;
      if (g.type === 'pan' && !g.moved) {
        const hit = this.pickAt(px, py);
        if (hit) this.app.select(hit.kind, hit.id);
        else this.app.clearSelection();
        this.schedule();
        return;
      }
      if (g.type === 'enddrag') {
        this.app.repairJoints([], []);
        this.app.rebuild();
        this.schedule();
        return;
      }
      if (g.type === 'draw') {
        const end = this.snapPoint(px, py, g.start);
        if (!g.moved) {
          // 톡 = 시작점 찍기(이어 그리기)
          this.anchor = { u: end.u, v: end.v, wy: end.wy };
          this.preview = null;
          this.app.toast('여기서부터 그립니다 — 끌어서 배관을 그으세요', { timeout: 1400 });
          this.schedule();
          return;
        }
        this.commitSegment(g.start, end);
        this.preview = null;
      }
      this.schedule();
    };
    cv.addEventListener('pointerup', finish);
    cv.addEventListener('pointercancel', finish);

    cv.addEventListener('wheel', (ev) => {
      ev.preventDefault();
      const [px, py] = pos(ev);
      const f = Math.exp(-ev.deltaY * 0.0015);
      this.zoomAt(px, py, f);
    }, { passive: false });
  }

  zoomAt(px, py, f) {
    const V = this.usable();
    const before = this.toModel(px, py);
    this.cam.scale = clamp(this.cam.scale * f, 4, 900);
    const c = this.cam;
    c.cx = before[0] - (px - V.x0 - V.w / 2) / c.scale;
    c.cy = before[1] - (py - V.y0 - V.h / 2) / c.scale;
    this.schedule();
  }

  // ── 그리기 동작 ──────────────────────────────────────────────────────────
  commitSegment(a, b) {
    const app = this.app;
    const L = hyp(b.u - a.u, b.v - a.v);
    if (L < 0.04) return false;
    const dflt = this.view === 'top' ? this.el : this.depthDefault;
    const p0 = this.toWorld({ ...a, wy: a.wy == null ? dflt : a.wy });
    const p1 = this.toWorld({ ...b, wy: b.wy == null ? dflt : b.wy });
    const pipe = makePipe({
      bore: app.cmdBore,
      material: app.cmdMaterial,
      conn: app.cmdConn,
      points: [p0, p1],
    });
    if (this.mode === 'plan') pipe.name = '배관';
    app.commitCmd([pipe], [], []);
    // 이어 그리기 — 끝점을 다음 시작점으로
    const wy = this.view === 'top' ? p1.y : (this.view === 'front' ? p1.z : p1.x);
    this.anchor = { u: b.u, v: b.v, wy };
    return true;
  }

  /** 2D 조이스틱 한 번 톡 — 지금 보는 뷰의 축 방향으로 한 구간을 긋는다 (v103 · P&ID도 v106부터) */
  padTap(dirU, dirV) {
    const step = Math.max(0.05, Number(this.step) || 1);
    // 대각(등각) 보기 — 화면 오른쪽 = (X−Z) 대각선, 화면 위/아래 = 높이(Y). 3D에 바로 그린다.
    if (isIsoView(this.view)) {
      const app = this.app;
      const sgn = this.view === 'iso-r' ? 1 : -1;
      const a3 = this.anchor3 || this.lastPipeEnd3() || { x: 0, y: this.el, z: 0 };
      const d3 = dirV !== 0
        ? { x: 0, y: -dirV * step, z: 0 }
        : { x: sgn * dirU * step * Math.SQRT1_2, y: 0, z: -sgn * dirU * step * Math.SQRT1_2 };
      const p1 = {
        x: Math.round((a3.x + d3.x) * 1000) / 1000,
        y: Math.max(0, Math.round((a3.y + d3.y) * 1000) / 1000),
        z: Math.round((a3.z + d3.z) * 1000) / 1000,
      };
      const pipe = makePipe({ bore: app.cmdBore, material: app.cmdMaterial, conn: app.cmdConn, points: [a3, p1] });
      app.commitCmd([pipe], [], []);
      this.anchor3 = p1;
      this.anchor = this.fromWorld(p1);
      this.schedule();
      return true;
    }
    const a = this.anchor || this.defaultStart();
    const b = { u: Math.round((a.u + dirU * step) * 1000) / 1000, v: Math.round((a.v + dirV * step) * 1000) / 1000, wy: a.wy };
    const ok = this.commitSegment(a, b);
    this.schedule();
    return ok;
  }

  /** 마지막 배관의 3D 끝점 (대각 보기 조이스틱용) */
  lastPipeEnd3() {
    const pipes = (this.app.state.pipes || []);
    for (let i = pipes.length - 1; i >= 0; i -= 1) {
      const q = pipes[i].points || [];
      const last = q[q.length - 1];
      if (last && Number.isFinite(last.x)) return { x: last.x, y: last.y, z: last.z };
    }
    return null;
  }

  /** 이어 그릴 시작점 — 마지막 배관 끝, 없으면 화면 가운데 */
  defaultStart() {
    const pipes = (this.app.state.pipes || []);
    for (let i = pipes.length - 1; i >= 0; i -= 1) {
      const q = pipes[i].points || [];
      const last = q[q.length - 1];
      if (last && Number.isFinite(last.x)) {
        const m = this.fromWorld(last, undefined);
        return { u: m.u, v: m.v, wy: m.wy };
      }
    }
    const V = this.usable();
    const p = this.toModel(V.x0 + V.w / 2, V.y0 + V.h / 2);
    const wy = this.view === 'top' ? this.el : this.depthDefault;
    return { u: Math.round(p[0] * 10) / 10, v: Math.round(p[1] * 10) / 10, wy };
  }

  setDrawMode(on) {
    this.drawMode = !!on;
    if (!this.drawMode) { this.preview = null; this.gesture = null; }
    this.schedule();
    this.app.updateTwoBar();
  }

  setEl(m) {
    this.el = Number(m) || 0;
    // 이어 그리는 중이면 시작점의 높이도 함께 옮긴다 — `el+2700` 다음에 그은 배관이 2,700에 서게.
    if (this.anchor && this.mode === 'plan' && this.view === 'top') this.anchor = { ...this.anchor, wy: this.el };
    this.app.updateTwoBar();
    this.app.toast(`높이 EL ${fmtSigned(this.el)}` + (this.mode === 'plan' ? ' — 이어 그리는 배관이 이 높이에 놀립니다' : ''), { timeout: 1600 });
    this.schedule();
  }

  /** v158 — 맞춤(fit)이 놓는 배율 — 화면 글자 크기 줌 배율 Z = 현재 배율 / 맞춤 배율 의 기준 */
  fitScaleOf(sheet, V) {
    try {
      if (!sheet || !sheet.items || !sheet.items.length) return null;
      const b = this.sheetBounds(sheet);
      const bw = Math.max(0.5, b.max[0] - b.min[0]);
      const bh = Math.max(0.5, b.max[1] - b.min[1]);
      const pad = clamp(Math.min(V.w, V.h) * 0.085, 12, 34);
      let sc = Math.min((V.w - pad * 2) / bw, (V.h - pad * 2) / bh);
      if (!Number.isFinite(sc) || sc <= 0) return null;
      return clamp(sc, 6, 400);
    } catch (e) { return null; }
  }

  /** v158 — A4 인쇄 상자(mm) — 방향·한 장 컷 수에 따른 그림 상자 크기(여백 12·13mm · .ps-img padding) */
  printBoxMm() {
    const a = this.app || {};
    const portrait = a.ppOrient === 'portrait';
    const per = [1, 2, 4].includes(Number(a.ppPerPage)) ? Number(a.ppPerPage) : 1;
    if (per === 1) return portrait ? { w: 181, h: 245 } : { w: 268, h: 155 };
    if (per === 2) return portrait ? { w: 181, h: 125 } : { w: 131, h: 155 };
    return portrait ? { w: 87, h: 116 } : { w: 131, h: 73 };
  }

  fit() {
    const { w, h } = this.size();
    // 아직 화면에 나오지 않아 크기를 잴 수 없으면 다음 프레임으로 미룬다.
    if (w < 40 || h < 40) { this._fitPending = true; return; }
    this._fitPending = false;
    const sheet = this.buildSheet();
    const V = this.usable();                       // v137 — 패널을 뺀 가시 영역(safe rect)
    // 빈 도면 — 너무 확대된 격자 대신 6m 정도가 보이는 기본 화면으로 연다.
    if (!sheet.items || !sheet.items.length) {
      this.cam.scale = clamp(Math.min(V.w / 7.5, V.h / 5.5), 20, 110);
      this.cam.cx = 0;
      this.cam.cy = 0;
      this.schedule();
      return;
    }
    // v137 — 글자 상자까지 넣은 실제 도면 경계로 맞춘다(치수 숫자가 가시 영역 밖으로 잘리지 않게)
    const b = this.sheetBounds(sheet);
    const bw = Math.max(0.5, b.max[0] - b.min[0]);
    const bh = Math.max(0.5, b.max[1] - b.min[1]);
    const pad = clamp(Math.min(V.w, V.h) * 0.085, 12, 34);
    let sc = Math.min((V.w - pad * 2) / bw, (V.h - pad * 2) / bh);
    if (!Number.isFinite(sc) || sc <= 0) sc = 55;
    this.cam.scale = clamp(sc, 6, 400);
    // 도면 경계의 한가운데를 가시 영역(V)의 한가운데에 앉힌다 — paint 의 X()/Y() 가 V 를 기준으로 그린다.
    this.cam.cx = (b.min[0] + b.max[0]) / 2;
    this.cam.cy = (b.min[1] + b.max[1]) / 2;
    this.schedule();
  }

  /** v137 — 글자(textBox)까지 포함한 도면 경계. */
  sheetBounds(sheet) {
    const b = { min: [Infinity, Infinity], max: [-Infinity, -Infinity] };
    const add = (x, y) => {
      if (!Number.isFinite(x) || !Number.isFinite(y)) return;
      if (x < b.min[0]) b.min[0] = x; if (y < b.min[1]) b.min[1] = y;
      if (x > b.max[0]) b.max[0] = x; if (y > b.max[1]) b.max[1] = y;
    };
    (sheet.prims || []).forEach((p) => {
      if (p.k === 'l') { add(p.a[0], p.a[1]); add(p.b[0], p.b[1]); }
      else if (p.k === 'p' || p.k === 'f') (p.pts || []).forEach((q) => add(q[0], q[1]));
      else if (p.k === 'c' || p.k === 'a') { add(p.c[0] - p.r, p.c[1] - p.r); add(p.c[0] + p.r, p.c[1] + p.r); }
      else if (p.k === 't' && p.s) {
        const tb = textBox(p.p, p.s, p.h || 0.16, { al: p.al, rot: p.rot || 0 });
        add(tb.x0, tb.y0); add(tb.x1, tb.y1);
      }
    });
    if (!Number.isFinite(b.min[0])) return sheet.bounds || { min: [-1, -1], max: [1, 1] };
    return b;
  }

  /** 화면 중심(또는 지난번 톡) 자리 — 장비를 놓을 위치 */
  targetWorld() {
    const a = this.anchor;
    if (a) return this.toWorld(a);
    const V = this.usable();
    const m = this.toModel(V.x0 + V.w / 2, V.y0 + V.h / 2);
    return { x: m[0], y: this.el, z: m[1] };
  }

  // ── 명령줄 (2D) ─────────────────────────────────────────────────────────
  runCommand(raw) {
    const app = this.app;
    const text = String(raw || '').trim();
    // 높이 지정 — `el+2700` · `높이 2700` · `EL 2.7m`
    const mEl = text.match(/^(?:el|e\.l\.?|높이|고도)\s*([+\-]?)\s*(\d+(?:\.\d+)?)\s*(mm|m)?$/i);
    if (mEl) {
      const v = parseFloat(mEl[2]) * (mEl[3] === 'm' ? 1000 : 1);
      this.setEl((mEl[1] === '-' ? -v : v) / 1000);
      return true;
    }
    if (!text) return false;
    const { ops, unknown } = parseCommand(text);
    if (!ops.length) {
      if (typeof app.naturalCommand === 'function') { app.naturalCommand(text, unknown); return true; }
      app.toast('명령을 알아듣지 못했습니다', { type: 'err' });
      return false;
    }
    if (unknown.length) app.toast(`일부만 알아들었습니다 · ${unknown.join(' ')}`, { type: 'err' });

    let cur = this.anchor ? { ...this.anchor }
      : (() => {
        const { w, h } = this.size();
        const p = this.toModel(w / 2, h / 2);
        return { u: p[0], v: p[1], wy: this.view === 'top' ? this.el : undefined };
      })();
    let drew = false;

    ops.forEach((o) => {
      if (o.op === 'bore') { app.setCmdBore(o.bore, true); return; }
      if (o.op === 'material') { app.cmdMaterial = o.material; app.updatePadInfo(); return; }
      if (o.op === 'conn') { app.setCmdConn(o.conn, true); return; }
      if (o.op === 'nippleThread') { app.cmdNippleThread = o.thread === 'one' ? 'one' : 'both'; return; }
      if (o.op === 'undo') { app.undo(); return; }
      if (o.op === 'newpipe') { this.anchor = null; return; }
      if (o.op === 'reset') { app.clearAll(); this.anchor = null; return; }
      if (o.op === 'delete') { app.deleteSelected(); return; }
      if (o.op === 'help') { app.openCmdHelp(); return; }
      if (o.op === 'equip') {
        const w = this.targetWorld();
        const spec = app.addEquipmentAt ? app.addEquipmentAt(o.type, w) : null;
        if (!spec) app.addEquipment(o.type, { x: w.x, z: w.z });
        return;
      }
      if (o.op === 'seg') {
        const L = o.meters;
        let next = { ...cur };
        if (o.axis === 'y') {
          // 라이저(수직) — 같은 자리에서 높이만 바뀐다
          const y = (cur.wy == null ? this.el : cur.wy) + o.sign * L;
          next = { ...cur, wy: Math.max(0, y) };
        } else {
          const dir = o.axis === 'x' ? [o.sign, 0]
            : o.axis === 'z' ? [0, o.sign]
              : (this.anchorDir() || [1, 0]);
          next = { u: cur.u + dir[0] * L, v: cur.v + dir[1] * L, wy: cur.wy == null ? (this.view === 'top' ? this.el : undefined) : cur.wy };
        }
        this.commitSegment(cur, next);
        drew = true;
        cur = { ...next, wy: next.wy };
        this.anchor = { ...next };
        return;
      }
      if (o.op === 'diag') {
        const L = o.meters / Math.SQRT2;
        const vert = o.vert || 1;
        const next = this.mode === 'pid'
          ? { u: cur.u + L, v: cur.v + vert * L, wy: undefined }
          : { u: cur.u + L, v: cur.v + L, wy: cur.wy };
        this.commitSegment(cur, next);
        drew = true;
        cur = { ...next };
        this.anchor = { path: null, ...next };
        return;
      }
      if (o.op === 'offset45') {
        app.toast('45° 오프셋 계산은 3D 화면에서 그립니다 — 2D에서는 `45도 1000`처럼 그리세요', { type: 'err', timeout: 2400 });
      }
    });
    if (!drew && this.anchor == null) this.anchor = null;
    this.schedule();
    return true;
  }

  anchorDir() {
    const app = this.app;
    return app.lastTwoDir || null;
  }

  // ── 인쇄용 그림 ─────────────────────────────────────────────────────────
  // v136 — 화면 뷰포트 비율(3072×1374 등)을 그대로 저장해 도면이 왼쪽에 치우치고 오른쪽 빈 여백이
  //  넓었다(뮤즈 v135 재검증). 이제 도면 경계(바운딩 박스)에 사방 같은 여백을 두고, 흰 배경이면
  //  아래 표제란 자리만큼 띠를 둔 크기로 다시 그려 — 내용과 표제란에 딱 맞는 컷 PNG 를 만든다.
  capture(o) {
    const opt = o || {};
    const sc = opt.scale || 2;
    const white = !!opt.white;
    const sheet = this.buildSheet();
    const b = this.sheetBounds(sheet);               // v140 — 글자 상자까지 포함(가장자리 라벨 잘림 방지)
    const bw = Math.max(0.4, b.max[0] - b.min[0]);
    const bh = Math.max(0.4, b.max[1] - b.min[1]);
    const pad = 64;                                      // 출력 픽셀 여백(프레임 18 CSS px 바깥)
    const S0 = Math.max(90, Math.min(2000 / bw, 1150 / bh));     // 출력 픽셀 / m — 긴 변 2000px 기준
    const D_w = Math.round(bw * S0);
    const D_h = Math.round(bh * S0);
    let cvW, cvH, ox, oy;
    if (white) {
      // v141 — 도면이 위로 쏙아진다는 지적(뮤즈 v140 재검증: 도면은 위쪽, 아래는 표제란 띠로 비어 보임)을
      //  고쳐, 흰 배경 컷은 도면 상자를 **켜진 프레임 안에서 상하 가운데**에 놓는다.
      //  위 여백 = 아래 여백(프레임 안쪽 기준)이 같고, 표제란 띠(74 CSS px)는 아래 여백 안에 들어간다.
      const inner = (18 + 4) * sc;                 // 프레임 안쪽 선까지(px) — paintSheetFrame 의 m=18·+4 와 같다
      const footBand = 74 * sc + 8 * sc + 12 * sc;    // 표제란 띠 + 아래 간격 + 도면↔띠 여유
      const M = Math.max(pad, Math.round(footBand));  // 위·아래 대칭 여백(px, 프레임 안쪽 기준)
      cvW = Math.max(640, D_w + pad * 2);
      cvH = Math.max(420, D_h + (inner + M) * 2);
      ox = pad;
      oy = inner + M;
    } else {
      cvW = Math.max(640, D_w + pad * 2);
      cvH = Math.max(420, D_h + pad * 2);
      ox = pad;
      oy = pad;
    }
    const cv = document.createElement('canvas');
    cv.width = cvW;
    cv.height = cvH;
    const ctx = cv.getContext('2d');
    ctx.setTransform(sc, 0, 0, sc, 0, 0);
    const w = cvW / sc, h = cvH / sc;                    // CSS 픽셀 단위 도면 크기
    const cam = {
      scale: S0 / sc,
      cx: (b.min[0] + b.max[0]) / 2,
      cy: (b.min[1] + b.max[1]) / 2,
    };
    const usable = {
      x0: ox / sc, y0: oy / sc,
      w: (cvW - ox * 2) / sc, h: (cvH - oy * 2) / sc,
    };
    this.paint(ctx, w, h, {
      // v140 — CAD 뷰가 켜져 있으면 흰 배경 대신 밝은 도면 바탕(#f4f6f9) 팔레트
      theme: white ? 'paper' : (this.app.cadView ? 'cad' : 'dark'),
      sheet,
      ui: false,
      print: white,
      cam,
      usable,
      // v158 — 흰 종이 인쇄는 A4 물리 mm 기준으로 글자 크기를 고정한다
      printMm: white ? Math.min(this.printBoxMm().w / (cvW / sc), this.printBoxMm().h / (cvH / sc)) : 0,
      zoomZ: 1,
    });
    if (white) this.paintSheetFrame(ctx, w, h, THEME.paper, { ...opt, cam });
    return { url: cv.toDataURL('image/png'), w: cv.width, h: cv.height, white };
  }

  /**
   * v134 — 컷 썸네일(2D 평면·P&ID). 같은 도면(sheet)을 **도면 경계에 맞춰** 작은 캔버스에
   *  다시 그린다 — 2200px PNG 를 그대로 줄이면 가는 선이 사라져 썸네일이 빈 종이처럼 보였다.
   *  흰 배경(인쇄용)이면 저장되는 PNG 원본과 **같은 paper 팔레트·인쇄용 굵기**에 배수(lowMul)만 더한다.
   * @param opt { white:boolean, w:number, h:number }
   */
  captureThumb(o) {
    const opt = o || {};
    const W = Math.max(120, Math.round(opt.w || 360));
    const H = Math.max(90, Math.round(opt.h || Math.round(W * 0.68)));
    const cv = document.createElement('canvas');
    cv.width = W; cv.height = H;
    const ctx = cv.getContext('2d');
    const sheet = this.buildSheet();
    const b = sheet.bounds;
    const bw = Math.max(0.4, b.max[0] - b.min[0]);
    const bh = Math.max(0.4, b.max[1] - b.min[1]);
    const pad = Math.max(10, Math.min(W, H) * 0.09);
    let sc = Math.min((W - pad * 2) / bw, (H - pad * 2) / bh);
    if (!Number.isFinite(sc) || sc <= 0) sc = 30;
    const cam = { scale: sc, cx: (b.min[0] + b.max[0]) / 2, cy: (b.min[1] + b.max[1]) / 2 };
    const white = !!opt.white;
    this.paint(ctx, W, H, {
      theme: white ? 'paper' : 'dark',
      sheet,
      ui: false,
      print: white,
      cam,
      usable: { x0: 0, y0: 0, w: W, h: H },
      lineMul: opt.lineMul || 1.55,
    });
    return { url: cv.toDataURL('image/png'), w: W, h: H, white };
  }

  paintSheetFrame(ctx, w, h, T, o) {
    const app = this.app;
    const m = 18;
    const frameCam = (o && o.cam) || this.cam;   // v136 — 컷 저장은 도면에 맞춘 임시 시점의 배율

    ctx.save();
    ctx.strokeStyle = T.frame;
    ctx.lineWidth = 1.6;
    ctx.strokeRect(m, m, w - m * 2, h - m * 2);
    ctx.lineWidth = 0.8;
    ctx.strokeRect(m + 4, m + 4, w - m * 2 - 8, h - m * 2 - 8);

    // 표제란 · 푸터 띠 (아래) — v140: 축척기와 표제란을 프레임 하단의 한 줄 띠 안에 나란히 둔다.
    //  예전에는 축척기 숫자가 프레임 하단 테두리에 닿아 잘렸고, 도면 아래가 빈 종이처럼 보였다.
    const tw = Math.min(300, w * 0.42), th = 74;
    const tx = w - m - 8 - tw, ty = h - m - 8 - th;
    // 푸터 띠 윗선 — 프레임 안쪽 왼쪽에서 표제란 왼쪽까지. 도면(위)과 푸터(아래)를 나눈다.
    ctx.strokeStyle = T.frame;
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(m + 4, ty); ctx.lineTo(tx, ty);
    ctx.stroke();

    // 축척기 — 푸터 띠 왼쪽 안(테두리·띠 선에 닿지 않게). 글자 아래끝이 프레임 하단보다 30px 위.
    const S = frameCam.scale;
    let barM = 1;
    [0.5, 1, 2, 5, 10, 20].forEach((cand) => { if (cand * S <= 140) barM = cand; });
    const bx = m + 18, by = ty + 30;
    ctx.strokeStyle = T.chrome;
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let i = 0; i <= 4; i += 1) {
      const x = bx + (barM * S * i) / 4;
      ctx.moveTo(x, by - (i % 2 ? 0 : 5));
      ctx.lineTo(x, by + (i % 2 ? 0 : 5));
    }
    ctx.moveTo(bx, by); ctx.lineTo(bx + barM * S, by);
    ctx.stroke();
    ctx.fillStyle = T.chrome;
    ctx.font = `500 9px ${FONT}`;
    ctx.textAlign = 'left';
    ctx.fillText(`0`, bx - 2, by + 15);
    ctx.fillText(`${barM} m`, bx + barM * S - 6, by + 15);

    // 표제란 (아래 오른쪽)
    ctx.fillStyle = T.bg; // 도면 선이 표제란 밑으로 비치지 않게
    ctx.fillRect(tx, ty, tw, th);
    ctx.strokeStyle = T.frame;
    ctx.lineWidth = 1.2;
    ctx.strokeRect(tx, ty, tw, th);
    ctx.beginPath();
    ctx.moveTo(tx, ty + 22); ctx.lineTo(tx + tw, ty + 22);
    ctx.moveTo(tx, ty + 48); ctx.lineTo(tx + tw, ty + 48);
    ctx.moveTo(tx + tw * 0.62, ty + 48); ctx.lineTo(tx + tw * 0.62, ty + th);
    ctx.stroke();
    const company = (() => {
      try { return localStorage.getItem('smilePiping3D.company') || '이지배관'; } catch (e) { return '이지배관'; }
    })();
    ctx.fillStyle = T.chrome;
    ctx.textBaseline = 'middle';
    ctx.font = `700 12px ${FONT}`;
    ctx.textAlign = 'left';
    ctx.fillText(company, tx + 8, ty + 11);
    ctx.font = `600 11px ${FONT}`;
    const viewLabel = this.mode === 'pid'
      ? (this.view === 'front' ? 'P&ID 정면' : this.view === 'side' ? 'P&ID 측면'
        : this.view === 'iso-l' ? 'P&ID 좌대각' : this.view === 'iso-r' ? 'P&ID 우대각' : 'P&ID 계통도')
      : (this.view === 'front' ? '2D 정면도' : this.view === 'side' ? '2D 측면도'
        : this.view === 'iso-l' ? '2D 좌대각' : this.view === 'iso-r' ? '2D 우대각' : '2D 평면도');
    ctx.fillText(`${app.state.name || '배관 도면'} · ${viewLabel}`, tx + 8, ty + 35);
    const d = new Date();
    const ds = `${d.getFullYear()}.${String(d.getMonth() + 1).padStart(2, '0')}.${String(d.getDate()).padStart(2, '0')}`;
    ctx.font = `500 10px ${FONT}`;
    ctx.fillText(ds, tx + 8, ty + 60);
    // 축척 1:n (96dpi 기준) — v132: 표준값으로 반올림하지 않고 실제 배율을 적는다(표기와 그림 일치)
    const denom = Math.max(1, Math.round(1000 / Math.max(1, S * 0.2646)));
    ctx.fillText(`SCALE 1:${denom}`, tx + tw * 0.62 + 8, ty + 60);
    ctx.fillText(`A4 · mm`, tx + tw * 0.62 + 8, ty + 36);
    ctx.restore();
  }
}
