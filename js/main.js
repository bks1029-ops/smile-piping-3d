// 이지배관 — 메인 앱
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import {
  BORES, BORE_KEYS, MATERIALS, EQUIP_TYPES, EQUIP_CATEGORIES, typesByCategory, makeEquipment, makePipe,
  emptyState, normalizeState, pipeLength, fittingNaturalWidth, elbowDims, elbowBendOf, dirBasis, uid,
  teeDims, reducerDims,
  CONN_MODES, CONN_TYPES, connOf, isBoreSized, applyBoreSize, SIZE_REF_BORE, boreOd, boreScale,
  aiResultToScene, aiTypeOf, isVerticalCapable, AXIS_LABELS, attachGaugeToPipe,
  equipNozzles, nozzlesOf, nozzleBore, setNozzle, nozzleDirsOf, NOZZLE_LABELS, NOZZLE_SIZES, NOZZLE_NONE,
  hxNozzlesOf, hxBody, hxNozzleLabel, setHxNozzle, addHxNozzle, removeHxNozzle, applyHxPreset,
  HX_AT, HX_AT_LABELS, HX_NOZ_DIRS, HX_NOZ_DIR_LABELS, HX_PRESETS,
  HX_TYPES, HX_TYPE_LABELS, HX_TYPE_DESC, hxTypeOf,
  PUMP_TYPES, PUMP_TYPE_LABELS, PUMP_TYPE_DESC, PUMP_DEFAULT_TYPE, PUMP_DEFAULT_SIZE, pumpTypeOf,
  TANK_NOZ_TYPES, TANK_NOZ_FACES, TANK_NOZ_FACE_LABELS, TANK_TYPE_LABELS, TANK_HPOS, TANK_PRESETS,
  tankDims, tankNozzlesOf, tankNozzleLabel, setTankNozzle, addTankNozzle, removeTankNozzle,
  applyTankPreset, tankWallFit, tankHeightSpan, tankLatScale, tankDepthScale,
  equipPorts, teePorts, flangedPorts, FACE_PORT_TYPES, TEE_BRANCHES, TEE_BRANCH_LABELS, TEE_PORT_LABELS,
  HANDLE_TYPES, handleRotOf, norm180, equipConnectFaces, equipBasis, equipFlowAxis,
  NOZZLE_CONN_LABELS, nozzleConnOf, flangeOd, flangeTh, butterflyWaferOd, FLANGE_MATE_TYPES,
  GAUGE_TYPES, NIPPLE_LEN, NIPPLE_THREADS, NIPPLE_THREAD_LABELS, nippleThreadOf,
  orbitGaugeOnPipe, nearestPipeHit, WELD_CONN_TYPES, defaultConnOf,
  isSideMounted, isWallType, wallNippleLen, socketDims,
  MOV_STYLES, MOV_STYLE_LABELS, MOV_ACT_COLORS, MOV_ACT_DEFAULT, movStyleOf, movActColorOf,
  steamTrapLen, movLen,
} from './store.js?v=158';
import { buildScene, setCadDetail } from './builders.js?v=158';
import { buildFusionScript, downloadText, timestampName } from './fusion.js?v=158';
import { buildOBJ } from './obj.js?v=158';
import { analyzeImages, planCommand, DEFAULT_MODEL, MODEL_OPTIONS, LEGACY_MODELS } from './ai.js?v=158';
import { parseCommand, CMD_HELP } from './cmd.js?v=158';
import { buildDimItems } from './dims.js?v=158';
import { buildAiImageParts } from './zoom.js?v=158';
import { TwoD } from './twod.js?v=158';
import { toDXF, parseDXF, demoteToPipes, buildPlan, buildPid, fmtSigned } from './dxf.js?v=158';
import { convert as dwgConvert, health as dwgHealth, apiBase as dwgApiBase } from './dwg.js?v=158';
// v114 — 광고 게이트(앱 전용). 브라우저에서는 그대로 통과한다.
import { gateOutput, isDevAdFree, DEV_AD_FREE_KEY } from './monetize.js?v=158';
// v157 — 🧮 오프셋 계산기 (45° 엘보 절단길이 · 각도 구하기) — 3D 장면·선택을 건드리지 않는 자체 모달
import { OffsetCalc } from './offset-calc.js?v=158';

// 콘솔 오류 감시 (검증용)
window.__errors = window.__errors || [];
window.addEventListener('error', (e) => window.__errors.push('error: ' + (e.message || e.error)));
window.addEventListener('unhandledrejection', (e) => {
  window.__errors.push('promise: ' + ((e.reason && e.reason.message) || e.reason));
});

const STORAGE_KEY = 'smilePiping3D.v1';
const KEY_API = 'smilePiping3D.geminiKey';
const KEY_MODEL = 'smilePiping3D.geminiModel';
const KEY_MODEL_MIGRATED = 'smilePiping3D.geminiModelMigrated';

const $ = (s, r) => (r || document).querySelector(s);
const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
const fmt = (n) => String(Math.round(Number(n) * 100) / 100);
// 부속 크기는 25A에서 0.07m까지 작아진다 — 소수 셋째 자리까지 보여 준다.
const fmtSize = (n) => String(Math.round(Number(n) * 1000) / 1000);
// 밸브·피팅은 작은 값도 다루므로 입력칸 눈금·하한을 낮춘다.
const sizeStep = (spec) => (isBoreSized(spec && spec.type) ? 0.005 : 0.1);
const sizeMin = (spec) => (isBoreSized(spec && spec.type) ? 0.01 : 0.1);
const r3 = (n) => Math.round(Number(n) * 1000) / 1000;
// 이어 그릴 때 입력한 길이에서 값을 빼는 부속 — 티·레듀샤(중심선 기준).
const FIT_DEDUCT_TYPES = new Set(['tee', 'reducer']);
// v133 — 본체 장비(노즐이 있는 장비)는 임의 잇기 충돌 검사에서 통째로 면제하지 않는다.
//  (열교환기·펌프·탱크 몸통을 뚫고 내려가는 길이 '충돌 0'으로 1순위가 되던 문제 — 사용자 `46937`·`47089`)
const BODY_EQ_TYPES = new Set(['header', 'hx', 'pump', 'vpump', 'mpump', 'tank', 'stank', 'rtank', 'panel']);
// 접합면 좌표 키 (mm 단위) — 같은 면을 한 번 붙은 뒤 다시 끌려가지 않게 구분한다 (v74).
const magnetKey = (p) => `${Math.round(Number(p.x) * 1000)}|${Math.round(Number(p.y) * 1000)}|${Math.round(Number(p.z) * 1000)}`;
// 두 점 사이 단위벡터 (a → b)
const unit2 = (a, b) => {
  const l = Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z) || 1;
  return { x: (b.x - a.x) / l, y: (b.y - a.y) / l, z: (b.z - a.z) / l };
};
const esc = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

const VIEW_NAMES = ['iso', 'top', 'front', 'reset'];

// 🎨 배관 색상 구분 프리셋 (v114, 제보 `#43171`)
//  "배관을 여러개 같이그리니까 확대하면 다 똑같아서 햇갈리네 색상을 선택적으로 바꿔서 구분을 할수있게"
//  현장에서 바로 알아보는 계통 색으로 고른다 — [기본]은 재질색(spec.color 삭제).
const COLOR_PRESETS = [
  { col: '', label: '기본', name: '재질색', dot: '#8a939c' },
  { col: '#3b82f6', label: '파랑', name: '냉수', dot: '#3b82f6' },
  { col: '#ef4444', label: '빨강', name: '온수', dot: '#ef4444' },
  { col: '#eab308', label: '노랑', name: '스팀·가스', dot: '#eab308' },
  { col: '#22c55e', label: '초록', name: '드레인', dot: '#22c55e' },
  { col: '#38bdf8', label: '하늘', name: '에어', dot: '#38bdf8' },
  { col: '#f97316', label: '주황', name: '오일', dot: '#f97316' },
  { col: '#a855f7', label: '보라', name: '기타', dot: '#a855f7' },
];

// 손 그리기가 고를 수 있는 6개 3D 축 — 화면에 투영한 방향이 끄는 방향과 가장 가까운 것을 쓴다.
const AXES6 = [
  { axis: 'x', sign: 1, v: { x: 1, y: 0, z: 0 }, label: 'X+' },
  { axis: 'x', sign: -1, v: { x: -1, y: 0, z: 0 }, label: 'X−' },
  { axis: 'z', sign: 1, v: { x: 0, y: 0, z: 1 }, label: 'Z+' },
  { axis: 'z', sign: -1, v: { x: 0, y: 0, z: -1 }, label: 'Z−' },
  { axis: 'y', sign: 1, v: { x: 0, y: 1, z: 0 }, label: 'Y+' },
  { axis: 'y', sign: -1, v: { x: 0, y: -1, z: 0 }, label: 'Y−' },
];

// 45° 대각선 12방향 — XY·XZ·YZ 세 평면에 각각 네 방향씩.
// 45° 모드(조이스틱 `45°`)에서는 6직각과 함께 이 방향들도 화면 투영으로 견주어 고른다.
const AXES45 = (() => {
  const s = Math.SQRT1_2;
  const out = [];
  [['x', 'y'], ['x', 'z'], ['y', 'z']].forEach((pair) => {
    [-1, 1].forEach((p) => {
      [-1, 1].forEach((q) => {
        const v = { x: 0, y: 0, z: 0 };
        v[pair[0]] = p * s;
        v[pair[1]] = q * s;
        // 이어 그리기·커서에 넘길 대표 축은 두 성분 중 큰 쪽(같으면 앞선 축)
        const axis = Math.abs(v[pair[0]]) >= Math.abs(v[pair[1]]) ? pair[0] : pair[1];
        out.push({ axis, sign: v[axis] < 0 ? -1 : 1, v, label: '45°', diag: true });
      });
    });
  });
  return out;
})();
const AXES_ALL = AXES6.concat(AXES45);   // 45° 모드에서 고를 수 있는 모든 방향
const HAND_UP = { x: 0, y: 1, z: 0 };   // 원기둥 미리보기의 기본 축
const HAND_MIN_MM = 300;                // 최소 구간 길이
const HAND_STEP_MM = 100;               // 100mm 단위 반올림
const HAND_SNAP_PX = 40;                // 손끝이 기존 배관(끝·몸통)·커서에 붙는 화면 거리
const HAND_RING_Z = new THREE.Vector3(0, 0, 1);   // 토러스 기본 축(링 면의 법선)
// 옮긴 배관 끝 자석 (v74) — 이 거리 안에 접합면이 있으면 미세 틈 없이 0.000m로 붙인다.
const MOVE_SNAP_DIST = 0.06;            // 60mm — 정말 가까이 댔을 때만 붙는다(2026-11-27 축소)
// 📏 가상 연장선 (v146) — 고른 배관·부속의 포트·배관 끝 중심축을 따라 ±6m 뻗는 레이저 가이드선.
const GUIDE_HALF_LEN = 6.0;             // ±6m
const GUIDE_ALIGN_TOL = 0.005;          // 5mm — 다른 중심선·포트와 이 거리 안이면 일직선(강조)
const GUIDE_ALIGN_DOT = 0.999;          // 방향이 이만큼 나란해야(약 2.5° 안) 일직선으로 본다
const GUIDE_COLOR = 0xffc247;           // 기본 가상 연장선 — 호박색 반투명 점선
const GUIDE_ALIGNED_COLOR = 0x4ade80;   // 일직선 강조 — 밝은 초록(#4ade80)
// 탱크 벽면 자동 노즐 맞춤 (v72) — 배관 끝이 이 거리 안에서 벽을 향해 들어오면 노즐이 따라간다.
const TANK_FIT_DIST = 0.35;             // 외벽에서 0.35m 안
const TANK_FIT_DOT = 0.7;               // 진행 방향이 벽 바깥 법선의 **반대**와 이만큼 나란해야(벽으로 45° 이내)
const TANK_NOZ_MERGE = 0.35;            // 같은 벽면의 기존 노즐을 옮겨 쓸 최대 거리(높이·가로 m)

// 배관을 끊고 그 자리에 앉는 부속(인라인) — 실제 길이(spec.w)만큼 커서가 전진한다.
const INLINE_TYPES = new Set([
  'valve', 'bfly', 'yvalve', 'ball', 'check', 'bellows', 'tee', 'reducer', 'flange',
  'nipple', 'elbow45', 'cap', 'union', 'flow', 'steam_trap', 'mov',
]);
// v128 — 앞 배관의 도장 색을 그대로 이어받는 부속. 피팅(엘보·티·레듀샤·플랜지·캡·니쁠·유니온…)과
// 일반 밸브(게이트·볼·체크·안전)는 배관과 같은 라인 색으로 칠해 준다.
//  · 파란 버터플라이(`bfly`)처럼 **기본색 자체가 뜻을 가진 특수 밸브**와 장비·계기는 건드리지 않는다
//    (색을 덮으면 현장에서 보는 구분이 사라진다). Y 스트레이너(`yvalve`)는 v135부터 기본이 은색·회색 금속이라
//    여기 넣지 않는다 — 색 있는 배관에 붙여도 기본은 재질색이고 [기본]을 누르면 그 은색으로 돌아간다.
const PAINT_INHERIT_TYPES = new Set([
  'elbow', 'elbow45', 'tee', 'reducer', 'flange', 'cap', 'nipple', 'union', 'bellows',
  'valve', 'ball', 'check', 'safety_valve',
]);
const ON_FLOOR_TYPES = new Set(['header', 'hx', 'pump', 'vpump', 'mpump', 'tank', 'stank', 'rtank', 'panel', 'support', 'rack']);
// 새로 놓을 때 카메라가 다가갈 '큰 장비' — 빈 그리드에 놓으면 점처럼 작아 보이는 것들(v92).
const BIG_EQUIP_TYPES = new Set(['header', 'hx', 'pump', 'vpump', 'mpump', 'tank', 'stank', 'rtank', 'panel']);

// ✂️ 배관 중간에 끼워넣을 수 있는 부속·밸브 (v75) — 타입 키는 EQUIP_TYPES의 키와 같다.
const INSERT_GROUPS = [
  {
    label: '티 (T)',
    items: [{ type: 'tee', label: '90° 티 · 이경 티', hint: '속성 패널에서 분기 관경을 바꾸면 이경 티가 됩니다' }],
  },
  {
    label: '밸브',
    items: [
      { type: 'valve', label: '게이트밸브' },
      { type: 'ball', label: '볼밸브' },
      { type: 'bfly', label: '버터플라이밸브' },
      { type: 'check', label: '체크밸브' },
      { type: 'yvalve', label: 'Y스트레이너' },
      { type: 'safety_valve', label: '안전·감압밸브' },
      // v145 — 스팀트랩(삼양 YAF-14F/S 스타일) · MOV 밸브(다이어프램/전동)
      { type: 'steam_trap', label: '스팀트랩', hint: '흑철 몸통 + 볼트 덮개 + 둥근 플로트 챔버 — 속성에서 플랜지/나사(단조)를 바꿉니다' },
      { type: 'mov', label: 'MOV 밸브', hint: '파란 다이어프램 구동기 + 스텐 글로브 바디 — 속성에서 다이어프램/전동(모터)을 바꿉니다' },
    ],
  },
  {
    label: '피팅',
    items: [
      { type: 'flange', label: '플랜지' },
      { type: 'reducer', label: '레듀샤', hint: '본관에서 한 단계 작은 관경으로 줄입니다' },
      { type: 'bellows', label: '플렉시블 조인트' },
      // v147 — 사용자 지시 "응 유니온은 필요없어": 유니온·인라인 장니쁠은 끼워넣기 목록에서 빼고
      //  아래 '외벽 용접'의 용접 소켓·니쁠만 둔다.
    ],
  },
  {
    // v147 — 외벽 용접 분기: 배관을 자르지 않고 외벽에 수직으로 꽂는다(위치·분기 관경·방향 선택).
    //  사용자 최종 지시: "니쁠이나 소켓을 넣으면 사진처럼 주변에 용접한것처럼 이쁘게 붙게 만들어줘" · "응 유니온은 필요없어"
    label: '🔩 외벽 용접 (배관에 꽂기)',
    items: [
      { type: 'socket', label: '용접 소켓 (외벽)', side: true, hint: '배관·헤더 외벽에 수직으로 용접하는 두꺼운 암나사(PT) 소켓 + 주변 용접 비드 — 배관은 그대로' },
      { type: 'nipple', label: '니쁠 (외벽)', side: true, hint: '배관 외벽에 수직으로 용접하는 바깥 수나사 니쁠 + 두툼한 용접 비드 — 배관은 그대로' },
    ],
  },
  {
    //  계기 — 배관을 자르지 않고 외벽에 다는 부속 (v93 · 압력계/온도계 분리 v94).
    //  시공 마지막에 압력계·온도계를 달 때 쓴다.
    label: '계기',
    items: [
      { type: 'gauge', label: '◐ 압력계 (게이지)', hint: '니쁠 + 90° 엘보로 위로 꺾어 미니 볼밸브를 달고 다이얼을 세웁니다. 배관은 그대로' },
      { type: 'thermometer', label: '🌡️ 온도계', hint: '써모웰이 배관 속으로 들어가므로 외벽에 직각 스템 + 원형 다이얼로 답니다' },
    ],
  },
];
// 끼워넣은 뒤 양쪽 배관이 남겨야 하는 최소 길이(m) — 이보다 짧아지면 부속이 멈춘다.
const INSERT_MIN_SIDE = 0.05;

function isQuotaError(e) {
  if (!e) return false;
  if (e.name === 'QuotaExceededError' || e.name === 'NS_ERROR_DOM_QUOTA_REACHED') return true;
  if (e.code === 22 || e.code === 1014) return true;
  return /quota|exceed/i.test(String(e.message || e));
}

// ── 🎓 단계별 튜토리얼 (v90 → v91) ─────────────────────────────────────────
// 사용자가 보낸 화면(2026-11-30 `32656`)의 순서 그대로 8단계 —
//   펌프 → 흡입(IN) 노즐 → Y자 스트레이너 → 스트레이너 방향 회전 → 게이트밸브·플랜지 →
//   배관 1000mm → 엘보(왼쪽) → 배관 500mm.
// v91 — 안내를 **명령창(채팅창)에 글씨 쓰기** 중심으로 바꿨다. 현장에서 버튼을 찾아 헤매지 않고
//   `펌프` · `스트레이너` · `게이트밸브` · `플랜지` · `1000` · `엘보 왼쪽` · `500` 만 치면 그려진다.
//  · done(a) — 그 단계를 실제로 했는지 (가이드 바의 ✓ 표시)
//  · demo(a) — [자동 시연]이 대신 하는 동작 (안내문과 **같은 명령**을 부른다)
//  · target  — 지금 눌러야 할 곳을 깜빡여 준다
const tutPipes = (a) => (a.state && a.state.pipes) || [];
const tutHas = (a, type) => ((a.state && a.state.equipment) || []).some((e) => e && e.type === type);
// 그 길이(mm)의 직관이 있는지 — 1000mm는 꺾임에서 엘보값을 빼고 그리므로 범위로 본다.
const tutSeg = (a, min, max) => tutPipes(a).some((p) => {
  const pts = p.points || [];
  for (let i = 1; i < pts.length; i += 1) {
    const L = Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y, pts[i].z - pts[i - 1].z);
    if (L >= min && (max == null || L <= max)) return true;
  }
  return false;
});

// ── 단계별 '실제로 이어졌는가' 검사 도구 (v93) ─────────────────────────────
// 예전에는 씬 **어딘가에** 그 부속·길이만 있으면 ✓ 였다. 이제는 앞 단계 부품의 **실제
// 접합면**에 이어 붙었을 때만 통과한다 — 흡입 노즐 → 스트레이너 → 게이트밸브 → 플랜지 →
// 1000mm 직관 → 왼쪽 엘보 → 500mm 직관.
const TUT_TOL = 0.03;   // 접합면 0.0mm 판정 여유 (그리기 여유 4~8mm + 반올림)
const tutEq = (a, type) => ((a.state && a.state.equipment) || []).filter((e) => e && e.type === type);
const tutNear = (p, q, tol) => !!p && !!q
  && Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z) <= (tol == null ? TUT_TOL : tol);
const tutFaces = (e) => {
  try { return equipConnectFaces(e) || []; } catch (err) { return []; }
};
// 두 점이 직접(0.03m) 또는 **배관 한 개(1홉)** 로 이어져 있는가
const tutLinked = (a, p, q, tol) => {
  if (tutNear(p, q, tol)) return true;
  return tutPipes(a).some((pp) => {
    const pts = (pp && pp.points) || [];
    if (pts.length < 2) return false;
    const s = pts[0];
    const e = pts[pts.length - 1];
    if (Math.hypot(e.x - s.x, e.y - s.y, e.z - s.z) < 0.01) return false;
    return (tutNear(s, p, tol) && tutNear(e, q, tol)) || (tutNear(s, q, tol) && tutNear(e, p, tol));
  });
};
// 두 부속이 (직접 또는 1홉 배관으로) 이어져 있는가
const tutJoined = (a, x, y, tol) => tutFaces(x).some((f) => tutFaces(y).some((g) => tutLinked(a, f.tip, g.tip, tol)));
// 배관의 한 끝이 그 부속의 접합면에 앉았는가
const tutPipeAt = (a, pipe, spec, tol) => {
  const pts = (pipe && pipe.points) || [];
  if (pts.length < 2) return false;
  const ends = [pts[0], pts[pts.length - 1]];
  return tutFaces(spec).some((f) => ends.some((q) => tutNear(q, f.tip, tol)));
};
// 그 길이 범위의 **구간**을 가진 배관들
const tutSegPipes = (a, min, max) => tutPipes(a).filter((p) => {
  const pts = (p && p.points) || [];
  for (let i = 1; i < pts.length; i += 1) {
    const L = Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y, pts[i].z - pts[i - 1].z);
    if (L >= min && (max == null || L <= max)) return true;
  }
  return false;
});

// 펌프 흡입(IN) 노즐 끝에서 접합면·배관을 따라 이어진 것들만 모은다 (v93).
//  이 집합에 든 스트레이너·밸브·플랜지·직관·엘보라야 "앞 단계에 이어 붙였다"고 본다 —
//  따로 떨어진 데서 똑같은 체인을 그려 놓은 것은 ✓가 아니다.
const tutPumpChain = (a) => {
  const pump = tutEq(a, 'pump')[0];
  if (!pump) return null;
  const noz = equipNozzles(pump).find((x) => x.dir === 'in');
  if (!noz) return null;
  const anchors = [{ x: noz.tip.x, y: noz.tip.y, z: noz.tip.z }];
  const eq = new Set();
  const pipes = new Set();
  const near = (q) => anchors.some((p) => tutNear(p, q));
  let grew = true;
  let guard = 0;
  while (grew && guard < 30) {
    grew = false;
    guard += 1;
    ((a.state && a.state.equipment) || []).forEach((e) => {
      if (!e || e.id === pump.id || eq.has(e.id)) return;
      const faces = tutFaces(e);
      if (!faces.length || !faces.some((f) => near(f.tip))) return;
      eq.add(e.id);
      grew = true;
      faces.forEach((f) => anchors.push({ x: f.tip.x, y: f.tip.y, z: f.tip.z }));
    });
    tutPipes(a).forEach((p) => {
      if (pipes.has(p.id)) return;
      const pts = (p && p.points) || [];
      if (pts.length < 2) return;
      const ends = [pts[0], pts[pts.length - 1]];
      if (!ends.some((q) => near(q))) return;
      pipes.add(p.id);
      grew = true;
      ends.forEach((q) => anchors.push({ x: q.x, y: q.y, z: q.z }));
    });
  }
  return { eq, pipes, noz };
};
const tutInChain = (a, spec) => {
  const ch = tutPumpChain(a);
  return !!ch && ch.eq.has(spec.id);
};

const TUTORIAL_STEPS = [
  {
    title: '펌프 놓기',
    text: '아래 <b>명령창</b>에 <b>펌프</b>라고 쓰고 <b>실행</b>을 누르세요. 3D 화면 가운데에 원심펌프가 놓입니다.',
    target: '#cmdForm',
    done: (a) => tutHas(a, 'pump'),
    demo: (a) => a.runCommandLine('펌프'),
  },
  {
    title: '흡입(IN) 노즐 잡기',
    text: '3D에서 펌프의 <b>흡입(IN) 노즐 끝</b>을 톡 누르세요. (펌프를 눌러 속성창의 <b>📍 흡입</b>을 눌러도 됩니다) 그 자리에서 배관이 시작됩니다.',
    target: '#viewport',
    done: (a) => {
      const p = ((a.state && a.state.equipment) || []).find((e) => e && e.type === 'pump');
      if (!p) return false;
      const n = equipNozzles(p).find((x) => x.dir === 'in');
      const c = a.cmdCursor;
      if (!n || !c) return false;
      return Math.hypot(c.x - n.tip.x, c.y - n.tip.y, c.z - n.tip.z) < 0.08;
    },
    demo: (a) => {
      const p = ((a.state && a.state.equipment) || []).find((e) => e && e.type === 'pump');
      if (!p) return;
      a.select('equipment', p.id);
      a.nozContinue('in');
    },
  },
  {
    title: 'Y자 스트레이너 붙이기',
    text: '명령창에 <b>스트레이너</b>(또는 <b>y스트레이너</b>)를 쓰고 실행하세요. 흡입 노즐 끝에 바로 붙고, Y가지가 <b>펌프 쪽</b>을 향해 자동으로 놓입니다. 커서는 스트레이너 출구로 넘어갑니다.',
    target: '#cmdForm',
    done: (a) => {
      // 흡입(IN) 노즐 끝(또는 1홉 배관)에서 이어진 체인에 스트레이너가 들어 있어야 한다 (v93)
      const y = tutEq(a, 'yvalve').filter((e) => tutInChain(a, e));
      return y.length > 0;
    },
    demo: (a) => a.runCommandLine('스트레이너'),
  },
  {
    title: '스트레이너 방향 돌리기',
    text: '3D에서 <b>스트레이너를 톡 눌러</b> 고른 뒤, 속성창 <b>3축 회전</b>의 <b>⟳ +45°</b>를 누르면 Y가지(스크린실)가 배관 축 둘레로 45° 돌아갑니다. 정비 뚜껑이 아래·앞쪽 등 손대기 좋은 쪽을 보게 맞춰 보세요. (<b>⇄ 180° 뒤집기</b>는 유로는 그대로 두고 Y가지만 앞뒤로 돌립니다)',
    target: '#props',
    done: (a) => ((a.state && a.state.equipment) || []).some((e) => e && e.type === 'yvalve'
      && (Number(e.roll) || Number(e.yaw) || Number(e.pitch))),
    demo: (a) => a.tutorialRotate('yvalve'),
  },
  {
    title: '게이트밸브 · 플랜지',
    text: '명령창에 <b>게이트밸브</b>를 실행하고, 이어서 <b>플랜지</b>를 실행하세요. 배관 끝에 차례로 붙습니다.',
    target: '#cmdForm',
    done: (a) => {
      // 흡입 노즐 → 스트레이너 → 밸브 → 플랜지가 **한 줄로** 이어져야 한다 (v93)
      const y = tutEq(a, 'yvalve').filter((e) => tutInChain(a, e));
      const v = tutEq(a, 'valve').filter((e) => tutInChain(a, e));
      const fl = tutEq(a, 'flange').filter((e) => tutInChain(a, e));
      if (!y.length || !v.length || !fl.length) return false;
      return y.some((yy) => v.some((vv) => tutJoined(a, yy, vv)))
        && v.some((vv) => fl.some((ff) => tutJoined(a, vv, ff)));
    },
    demo: (a) => { a.runCommandLine('게이트밸브'); a.runCommandLine('플랜지'); },
  },
  {
    title: '배관 1000mm 그리기',
    text: '명령창에 <b>1000</b>을 치고 <b>실행</b> — 밸브 끝에서 1m 직관이 그려집니다. (숫자는 mm입니다)',
    target: '#cmdForm',
    done: (a) => {
      // 1000mm 구간이 **체인의 플랜지 끝에서 시작**해야 한다 (v93)
      const fl = tutEq(a, 'flange').filter((e) => tutInChain(a, e));
      const segs = tutSegPipes(a, 0.9, 1.1).filter((p) => tutPumpChain(a) && tutPumpChain(a).pipes.has(p.id));
      if (!fl.length || !segs.length) return false;
      return segs.some((p) => fl.some((f) => tutPipeAt(a, p, f)));
    },
    demo: (a) => a.runCommandLine('1000'),
  },
  {
    title: '엘보로 왼쪽 꺾기',
    text: '명령창에 <b>엘보 왼쪽</b>을 치고 실행하면 왼쪽으로 90° 꺾입니다. (조이스틱 <b>←</b>를 누른 뒤 장비 탭의 <b>90° 엘보</b>를 눌러도 돼요)',
    target: '#cmdForm',
    done: (a) => {
      // 1000mm 배관 **끝**에 앉아 화면 왼쪽으로 꺾여야 한다 (v93)
      const els = tutEq(a, 'elbow').filter((e) => tutInChain(a, e));
      const segs = tutSegPipes(a, 0.9, 1.1).filter((p) => tutPumpChain(a) && tutPumpChain(a).pipes.has(p.id));
      if (!els.length || !segs.length) return false;
      const R = a.screenRight ? a.screenRight() : { x: 1, y: 0, z: 0 };
      return els.some((e) => {
        const faces = tutFaces(e);
        if (faces.length < 2) return false;
        return segs.some((p) => {
          const pts = (p && p.points) || [];
          if (pts.length < 2) return false;
          for (const at of [0, pts.length - 1]) {
            const q = pts[at];
            const nb = pts[at === 0 ? 1 : pts.length - 2];
            const L = Math.hypot(nb.x - q.x, nb.y - q.y, nb.z - q.z);
            if (L < 1e-6) continue;
            // 관 몸통 쪽 방향 — 입구 면의 axis 가 이 방향을 향한다
            const u = { x: (nb.x - q.x) / L, y: (nb.y - q.y) / L, z: (nb.z - q.z) / L };
            const inlet = faces.find((f) => tutNear(q, f.tip)
              && f.axis.x * u.x + f.axis.y * u.y + f.axis.z * u.z > 0.7);
            if (!inlet) continue;
            const out = faces.find((f) => f !== inlet);
            if (!out) continue;
            const toLeft = out.axis.x * R.x + out.axis.z * R.z;   // 화면 오른쪽 성분
            if (Math.abs(out.axis.y) < 0.2 && toLeft < -0.3) return true;
          }
          return false;
        });
      });
    },
    demo: (a) => a.runCommandLine('엘보 왼쪽'),
  },
  {
    title: '배관 500mm 그리기',
    text: '명령창에 <b>500</b>을 치고 실행하면 완성! 펌프 → 스트레이너 → 게이트밸브 → 플랜지 → 1m → 엘보 → 500mm.<br>💡 <b>오른쪽 위 ≡ → 장비 탭에서 버튼으로 직접 고를 수도 있어요!</b>',
    target: '#cmdForm',
    done: (a) => {
      // 500mm 직관이 **체인 안의 엘보 출구에서 시작**해야 한다 (v93)
      const els = tutEq(a, 'elbow').filter((e) => tutInChain(a, e));
      const segs = tutSegPipes(a, 0.4, 0.6).filter((p) => tutPumpChain(a) && tutPumpChain(a).pipes.has(p.id));
      if (!els.length || !segs.length) return false;
      return segs.some((p) => els.some((e) => tutPipeAt(a, p, e)));
    },
    demo: (a) => a.runCommandLine('500'),
  },
];

// ── 🔗 잇기 장애물 회피 기하 (v123) ──────────────────────────────────────────
// 두 선분(3D) 사이 최단 거리 — 기존 배관(원통)과 후보 경로의 교차·관통을 잰다.
function segSegDist(p1, q1, p2, q2) {
  const d1x = q1.x - p1.x, d1y = q1.y - p1.y, d1z = q1.z - p1.z;
  const d2x = q2.x - p2.x, d2y = q2.y - p2.y, d2z = q2.z - p2.z;
  const rx = p1.x - p2.x, ry = p1.y - p2.y, rz = p1.z - p2.z;
  const a = d1x * d1x + d1y * d1y + d1z * d1z;
  const e = d2x * d2x + d2y * d2y + d2z * d2z;
  const f = d2x * rx + d2y * ry + d2z * rz;
  const EPS = 1e-12;
  const clamp01 = (v) => (v < 0 ? 0 : (v > 1 ? 1 : v));
  let s = 0, t = 0;
  if (a <= EPS && e <= EPS) return Math.hypot(rx, ry, rz);
  if (a <= EPS) {
    s = 0; t = clamp01(f / e);
  } else {
    const c = d1x * rx + d1y * ry + d1z * rz;
    if (e <= EPS) {
      t = 0; s = clamp01(-c / a);
    } else {
      const b = d1x * d2x + d1y * d2y + d1z * d2z;
      const denom = a * e - b * b;
      s = denom > EPS ? clamp01((b * f - c * e) / denom) : 0;
      t = (b * s + f) / e;
      if (t < 0) { t = 0; s = clamp01(-c / a); }
      else if (t > 1) { t = 1; s = clamp01((b - c) / a); }
    }
  }
  const c1x = p1.x + d1x * s, c1y = p1.y + d1y * s, c1z = p1.z + d1z * s;
  const c2x = p2.x + d2x * t, c2y = p2.y + d2y * t, c2z = p2.z + d2z * t;
  return Math.hypot(c1x - c2x, c1y - c2y, c1z - c2z);
}

// 점 → AABB 최소 거리 제곱
function pointBoxDist2(p, mn, mx) {
  const dx = p.x < mn.x ? mn.x - p.x : (p.x > mx.x ? p.x - mx.x : 0);
  const dy = p.y < mn.y ? mn.y - p.y : (p.y > mx.y ? p.y - mx.y : 0);
  const dz = p.z < mn.z ? mn.z - p.z : (p.z > mx.z ? p.z - mx.z : 0);
  return dx * dx + dy * dy + dz * dz;
}

// 선분 → AABB 최소 거리 (볼록 함수라 삼분 탐색으로 정확히 잡는다)
function segBoxDist(p0, p1, mn, mx) {
  const dx = p1.x - p0.x, dy = p1.y - p0.y, dz = p1.z - p0.z;
  const f = (u) => pointBoxDist2({ x: p0.x + dx * u, y: p0.y + dy * u, z: p0.z + dz * u }, mn, mx);
  let lo = 0, hi = 1;
  for (let i = 0; i < 28; i += 1) {
    const m1 = lo + (hi - lo) / 3, m2 = hi - (hi - lo) / 3;
    if (f(m1) < f(m2)) hi = m2; else lo = m1;
  }
  return Math.sqrt(f((lo + hi) / 2));
}

// 선분 a→b 중 원형 구역(zones: [{c, r}]) 바깥으로 남는 조각들 — 출발·도착 접속부는 제외한다.
function outsideZones(a, b, zones) {
  const dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z;
  const A2 = dx * dx + dy * dy + dz * dz;
  if (A2 < 1e-12) return [[a, b]];
  const cut = [];
  (zones || []).forEach((z) => {
    const fx = a.x - z.c.x, fy = a.y - z.c.y, fz = a.z - z.c.z;
    const B2 = 2 * (fx * dx + fy * dy + fz * dz);
    const C2 = fx * fx + fy * fy + fz * fz - z.r * z.r;
    const disc = B2 * B2 - 4 * A2 * C2;
    if (disc <= 0) return;
    const sq = Math.sqrt(disc);
    const t1 = Math.max(0, (-B2 - sq) / (2 * A2));
    const t2 = Math.min(1, (-B2 + sq) / (2 * A2));
    if (t2 > t1 + 1e-6) cut.push([t1, t2]);
  });
  if (!cut.length) return [[a, b]];
  cut.sort((p, q) => p[0] - q[0]);
  const merged = [];
  cut.forEach((iv) => {
    const last = merged[merged.length - 1];
    if (last && iv[0] <= last[1] + 1e-9) last[1] = Math.max(last[1], iv[1]);
    else merged.push([iv[0], iv[1]]);
  });
  const at = (t) => ({ x: a.x + dx * t, y: a.y + dy * t, z: a.z + dz * t });
  const out = [];
  let t = 0;
  merged.forEach((iv) => {
    if (iv[0] > t + 1e-6) out.push([at(t), at(iv[0])]);
    t = Math.max(t, iv[1]);
  });
  if (t < 1 - 1e-6) out.push([at(t), b]);
  return out;
}

class App {
  constructor() {
    // v90 — 첫 화면은 **빈 그리드**에서 시작한다. 예전에 자동으로 깔리던 샘플 도면은 없앴다.
    const restored = this.restore();
    this.freshStart = !restored;      // 저장된 도면이 없는 새 기기 — 튜토리얼을 한 번 안내한다
    this.state = restored || emptyState();
    this.selection = null;
    this.drawMode = false;
    this.draft = [];
    this.draftHeight = 1.5;
    this.undoStack = [];
    this.camAnim = null;
    this.lastFocusAt = 0;      // 마지막으로 장비에 다가간 시각 — 속성 시트 중심 이동과 겹치지 않게
    this.saveTimer = null;
    this.rebuildTimer = 0;
    this.planSrc = null;
    this.planTexture = null;
    this.pendingAi = false;
    this.aiPhotos = [];   // AI 분석 창에 첨부한 사진들(최대 6장)
    this.handGroundPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);  // 바닥(y=0) 기준면
    this.aiRunning = false;
    this.wakeLock = null;
    // 한 줄 명령 상태 — 커서(마지막 끝점)와 직전 관경·재질을 이어 쓴다.
    this.cmdCursor = { x: 0, y: 0.5, z: 0 };
    this.cmdBore = '50A';
    this.cmdMaterial = 'carbon';
    // 연결 방식 — 선택안함(기본) / 플랜지 / 단조형(소켓웰드·나사식). 이후 배관·부속에 적용된다.
    this.cmdConn = 'none';
    // 니쁠 나사산 — 양쪽('both', 기본) / 한쪽('one'). 이후에 놓는 니쁠에 적용된다(v96).
    this.cmdNippleThread = 'both';
    // 피팅값 자동계산 — 켜면 꺾임에서 엘보값을 빼고 직관을 그린다(중심선 기준).
    // 끄면 엘보 다음 직관을 입력한 길이 그대로 그린다.
    // v93 — 기본은 **OFF**(사용자 요청 2026-12-01). 저장값이 명시적으로 'on'/'true'일 때만 켜진다.
    this.fitAuto = false;
    try {
      const fa = localStorage.getItem('smilePiping3D.fitAuto');
      this.fitAuto = fa === 'on' || fa === 'true';
    } catch (e) { /* ignore */ }
    this.cmdRot = 0;
    this.cmdAxis = 'x';
    this.cmdSign = 1;
    this.cmdMarked = false;
    // 🔗 잇기 — 켠 상태에서 접속구를 탭하면 커서에서 그 자리까지 바로 연결한다
    this.linkMode = false;
    // v149 — 예전 엘보 자동 조준 진입점은 사용자 지시("엘보 자동조준기능은 빼고 이쪽보게 돌리기를 넣어줘")로 제거. 엘보는 🎯 이쪽 보게 돌리기로 돌린다.
    this.pickAlignMode = false;   // 🎯 직선 맞춤 — 3D에서 맞출 상대를 톡 누르는 중 (v146)
    this.pickAlignKind = 'xz';    // v153 — 'xz' ↔️ 좌우 맞춤 · 'y' ↕️ 높이 맞춤 · 'all' 🎯 전체 일직선
    this.pickAimId = null;        // 🎯 이쪽 보게 돌리기 — 3D에서 분기가 바라볼 대상을 톡 누르는 중인 부속 id (v148)
    this.axisGuides = [];         // 📏 선택한 배관·부속의 가상 연장선 메타 (v146)
    this.axisGuideGroup = null;   // 가상 연장선 그룹 (scene 직속 · root 재구성과 무관)
    this.axisGuidePool = [];      // 다시 쓰는 Line 풀
    this.linkRoute = null;        // 🔗 잇기 미리보기 상태 (v114)
    this.handSnap = null;
    // 위치 이동 — 방향 버튼 단위(mm)와 드래그 이동 모드
    this.moveStep = 500;
    this.moveDrag = false;
    this.moveDragState = null;
    // ☑️ 여러 개 선택 (v73) — 주 선택(this.selection)에 함께 고른 것들을 더해 같이 옮긴다.
    this.multiSel = [];
    this.multiMode = false;
    // 👁️ 집중 보기 (v121) — 다른 배관·장비를 잠시 숨기고 고른 것(또는 주변)만 보며 수정한다.
    //  null 이면 전체 보기. { mode:'isolate'|'near'|'picked', hops, seeds, dist, allMax,
    //   base:Set(단위), extra:Set(집중 중 새로 생긴·고른 단위), known:Set(항목), segCounts:Map(배관→구간 수) }
    this.focusView = null;
    this.selTap = null;      // 3D에서 탭해 고른 자리 { kind, id, point } — 주변만 보기의 중심 구간

    this.helpers = [];   // 고른 것마다 하나씩 두는 주황 상자(BoxHelper)
    this.lastMove = null; // 마지막 이동 안내 — "50mm · X +0.05m" 같은 한 줄
    // 🧲 자석 (v74, 기본 켜짐) — 옮긴 배관 끝·부속 접합면이 15cm 안에 오면 0.000m로 붙인다.
    let magSaved = null;
    try { magSaved = localStorage.getItem('smilePiping3D.magnet'); } catch (e) { /* ignore */ }
    this.magnetSnap = magSaved !== 'off';
    // 📋 복사한 장비·배관 (v72) — [📌 붙여넣기]가 이 사양으로 옆에 하나 더 세운다.
    this.clipboard = null;
    this.padOpen = false;
    this.viewbarOpen = false;   // 모바일 보기 바 펼침 상태(기본은 '등각' 1개로 접힘)
    // 📐 CAD 보기 모드 (v138) — 밝은 도면 바탕 + 외곽선 + 부속 디테일. 끄면 기존 다크 3D 그대로.
    this.cadView = false;
    // 방향 기준: 'me' = 지금 보는 화면 기준(기본), 'plan' = 도면 축 기준
    this.dirFrame = 'me';
    this.lastDirV = null;   // 직전에 그린 구간의 진행 방향(단위 벡터) — 명령을 건너 이어서 꺾임을 본다
    this.pending = null;    // 콤팩트 조이스틱에서 고른 방향(길이만 치면 그 방향으로 그린다)
    this.diag45 = false;    // 조이스틱 45° 경사 모드
    // 45° 경사를 어느 평면으로 그릴지 (v85) — 'up' 위 45° · 'down' 아래 45° · 'xz' 수평 45°
    this.diagMode = 'up';
    this.padLen = 1000;     // 조이스틱에서 마지막으로 쓴 길이(mm)
    this.listening = false;
    this.recognition = null;
    // 휴대폰 뒤로가기로 페이지가 나가지 않고 열린 창만 닫히게 하는 상태
    this.overlayEntry = false;
    this.suppressPop = 0;
    this.inPopState = false;
    // ✏️ 손 그리기 — 한 손가락 드래그가 카메라 회전 대신 배관 그리기가 된다.
    this.handMode = false;
    this.focusKey = null;   // 속성 시트 초점을 마지막으로 맞춘 선택(같은 선택은 다시 옮기지 않는다)
    this.focusAt = null;    // 노즐 끝·배관 끝 — 고른 그 점을 화면 가운데로 (v93)
    this.handAnchor = null;      // 이번 구간을 시작하는 점 {x,y,z}
    this.handDown = null;        // 지금 누르고 있는 손가락
    this.handTap = null;         // 두 점 찍기 — 첫 점을 찍어 둔 상태 ({ point })
    this.handPreview = null;     // 화면에 보이는 미리보기 { axis, sign, mm, from, to }
    this.handContinued = false;  // 이번 시작점이 기존 배관 끝에서 이어진 것인지
    this.handDirV = null;        // 이어 그릴 때 그 자리로 들어오는 진행 방향
    this.handTouches = new Set();// 지금 화면에 닿아 있는 손가락(포인터) 번호
    this.handDimItem = null;     // 방금 그은 구간의 치수 창이 가리키는 구간 { pipeId, index }
    this.lastPointerType = null; // 마지막으로 캔버스를 누른 입력 종류('touch'·'mouse'·'pen')
    // 모바일 고스트 클릭(Ghost Click) 방어 — 3D에서 장비를 톡 누르면 그 pointerup에서 속성 창이
    // 그 자리에 열리고, 모바일 브라우저가 같은 좌표에 뒤이어 보내는 click이 새로 열린 입력칸에
    // 그대로 꽂혀 키보드가 올라오던 문제(v64까지). 창을 연 직후 짧게 창 안 입력을 잠근다.
    this.propsGuardUntil = 0;
    this.propsGuardTimer = 0;
    this.propsGuardRaf = 0;
    this.propsGhostUntil = 0;     // 뒤늦게 오는 호환 클릭(최대 시한)
    this.propsRealDownAt = 0;     // 속성 창 안을 손·마우스로 실제 누른 시각
    this.propsLastKeyAt = 0;      // 마지막 키 입력 시각(키보드 이동으로 잡힌 초점은 막지 않는다)
    this.fromCanvasTap = false;   // 지금 처리 중인 탭이 3D 캔버스에서 시작됐는지
    // 배관을 어느 끝에서 이어 그릴지 — 사용자가 🔁로 고른 끝(배관 id 별, v76)
    this.pipeEndPrefs = this.pipeEndPrefs || {};
    // 🎓 단계별 튜토리얼 (v90) — 가이드 바 상태
    this.tutOpen = false;
    this.tutStep = 0;
    this.tutSig = null;
    this.tutTimer = 0;
    this.tutBusy = false;
    this.tutDeferred = false;
  }

  // ── 초기화 ───────────────────────────────────────────────
  init() {
    this.setupRenderer();
    this.setupScene();
    this.setupFloorPlan();
    this.setupDraft();
    this.setupCmdCursor();
    this.setupDims();
    this.setupCadView();
    this.setupMemos();
    this.setupHand();
    this.setupHandDim();
    this.setupPrint();
    this.setupDevMode();
    this.setupTwoD();
    this.setupOffset45();
    this.setupOffsetCalc();
    this.setupZoomGuard();
    this.setupKeyboardView();
    this.setupKbDirBar();
    this.setupVoice();
    this.bindUI();
    this.bindPad();
    this.bindSceneEvents();
    this.rebuild();
    this.resize();
    this.loop();

    // 방향 기준은 지난번에 고른 값을 그대로 (기본: 내 시점 기준), 조이스틱은 기본으로 보이게
    let savedFrame = null;
    try { savedFrame = localStorage.getItem('smilePiping3D.dirFrame'); } catch (e) { /* ignore */ }
    this.setDirFrame(savedFrame === 'plan' ? 'plan' : 'me', true);
    this.setPadOpen(true);
    this.setViewbar(false);   // 모바일 보기 바는 '등각' 1개로 접힌 상태로 시작
    this.applyFitAuto();      // 📐 피팅값 자동계산 버튼·스위치를 저장값에 맞춘다
    this.updatePadInfo();
    this.updateMicUi();

    const v = new URLSearchParams(location.search).get('view');
    if (v && VIEW_NAMES.includes(v)) this.setView(v, true);
    else this.setView('iso', true);

    window.addEventListener('resize', () => this.resize());
    if (window.ResizeObserver) {
      this.ro = new ResizeObserver(() => this.resize());
      this.ro.observe($('#viewport'));
    }
    window.addEventListener('keydown', (e) => this.onKey(e));
    window.addEventListener('popstate', () => this.onPopState());
    // v142 — On-Demand 렌더: 화면이 바뀔 수 있는 UI 조작(버튼·입력·키·포인터)에서 잠든 3D 루프를 깨운다.
    ['pointerdown', 'pointerup', 'click', 'input', 'change', 'keydown'].forEach((type) => {
      document.addEventListener(type, () => this.markDirty(), true);
    });
    // 화면이 꺼지거나 다른 앱으로 갔다 오면 wake lock이 풀리므로, 분석 중이면 다시 잡는다.
    document.addEventListener('visibilitychange', () => {
      // 앱을 내리거나 다른 앱으로 가는 순간 — 아직 대기 중인 저장을 바로 기록한다(v81).
      if (document.visibilityState === 'hidden') this.flushPendingSave();
      if (document.visibilityState === 'visible') this.markDirty();   // v142 — 돌아오면 한 프레임 다시 그린다
      if (this.aiRunning && document.visibilityState === 'visible') this.acquireWakeLock();
    });
    // 탭을 닫거나 뒤로 가도 마지막 이동이 사라지지 않게 (v81)
    window.addEventListener('pagehide', () => this.flushPendingSave());
    window.addEventListener('beforeunload', () => this.flushPendingSave());

    // 첫 실행 — 업체명을 아직 정하지 않았으면 한 번만 묻는다(v88). 인쇄·저장에 바로 쓰인다.
    const asked = this.maybeAskCompany();
    // 저장된 도면이 없는 새 기기면 튜토리얼을 한 번 안내한다(v90). 업체명 팝업을 먼저 묻고,
    // 그 답을 받은 뒤(아래 finishCompanyAsk) 안내 팝업 → 가이드 바 순서로 이어진다(v91).
    this.tutDeferred = !asked && this.freshStart && !this.tutorialSeen();
    if (this.tutDeferred) { this.tutDeferred = false; this.openTutorialIntro(); }
  }

  restore() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      const st = normalizeState(JSON.parse(raw));
      // v90 — 예전에는 첫 화면에 샘플 현장(발전소 계통) 도면이 자동으로 깔렸고, 그대로 자동 저장됐다.
      // 그렇게 저장된 기기는 한 번 비워서 깨끗한 그리드로 연다. 사용자가 그린 도면은 이름이 달라
      // 건드리지 않고, 비우기 전 내용은 `smilePiping3D.v1.backup`에 그대로 남긴다.
      if (/^샘플 현장/.test(String(st.name || ''))) {
        try { localStorage.setItem(STORAGE_KEY + '.backup', raw); } catch (e) { /* ignore */ }
        try { localStorage.removeItem(STORAGE_KEY); } catch (e) { /* ignore */ }
        return null;
      }
      return st;
    } catch (e) { /* ignore */ }
    return null;
  }

  setupRenderer() {
    const canvas = $('#scene');
    // 🖨️ 컷 담기는 renderer.render() 직후 **같은 작업 안에서** 캔버스를 읽는다.
    // (preserveDrawingBuffer 는 켜지 않는다 — 저사양 폰·소프트웨어 렌더링에서 WebGL 프로그램/메모리가
    //  모자라 렌더가 깨지는 사례가 있어, 기본값으로 두고 한 프레임을 그린 즉시 읽는 방식만 쓴다.)
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    this._pixelRatio = Math.min(2, window.devicePixelRatio || 1);
    this.renderer.setPixelRatio(this._pixelRatio);
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    // v143 — 그림자 맵을 매 프레임 다시 그리지 않는다: 4096·2048 그림자 패스가 카메라를 돌릴 때마다
    //  씬 전체를 한 번 더 그려 프레임을 잡아먹었다. 씬 구조·장비·배관·바닥·조명이 실제로 바뀔 때
    //  (refreshScene · applyFocusView → markShadowDirty)만 needsUpdate 로 한 번 그린다.
    this.renderer.shadowMap.autoUpdate = false;
    this.renderer.shadowMap.needsUpdate = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.raycaster = new THREE.Raycaster();
    // 픽 판정용 두 번째 광선 — handleCanvasTap 의 ray(this.raycaster)를 건드리지 않고
    // 노즐·접합면이 실제로 보이는지 따로 확인한다(v80).
    this.pickRay = new THREE.Raycaster();
  }

  setupScene() {
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x0d1014);
    // v75 — 멀리서 볼 때 도면이 너무 빨리 어둡게 묻히지 않게 안개 거리를 넓혔다(30~62 → 70~140).
    this.scene.fog = new THREE.Fog(0x0d1014, 70, 140);

    // v1.0.21 — near 0.1 → 0.01(m). 카메라가 엘보·배관 **바로 앞 10cm 안쪽**을 지날 때
    //  near 평면에 앞면이 잘려 반달처럼 속이 뚫려 보였다(사용자 2026-12-09 "이거 왜 끊어져 보여?").
    //  far 가 400이라 24-bit 깊이 정밀도도 널널해 가까이 붙어도 z-파이팅이 없다.
    this.camera = new THREE.PerspectiveCamera(48, 1, 0.01, 400);
    this.camera.position.set(12, 9.5, 13);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.target.set(0, 1.2, -1.6);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.075;
    // v115 — 최소 확대 거리 1.2m → 0.08m(80mm).
    //  사용자 제보(#43252·#43267): "처음에는 화면 이동이 잘 되다가 조금 지나면 이동이 느려지고
    //  확대도 줄어드는데" · "이게 확대 다 된거야. 동작 리셋하면 다시 되다가 또 느려져".
    //  회전 중심(controls.target)이 허공에 남은 채 1.2m에 닿으면 확대가 **완전히 멈추고**
    //  화면 이동은 카메라-중심 거리에 비례해 같이 느려졌다. 이제 배관 코앞 8cm까지 확대된다
    //  (near 0.01 · far 400 이라 8cm에서도 앞면이 잘리지 않는다).
    this.controls.minDistance = 0.08;
    this.controls.maxDistance = 80;
    this.controls.maxPolarAngle = Math.PI * 0.495;
    this.controls.screenSpacePanning = true;
    // v122 — 확대 속도 0.9 → 1.7 (사용자 2026-12-16 영상: "영상 보면 확대하는 속도 보이지?
    //  이렇게 느려질 때가 많아"). 휠 한 칸 8.4%(예전 4.5%)·핀치 두 손가락 1.5배 벌리면 2배
    //  확대 — 1m 에서 0.15m 까지 29칸 → 21칸.
    this.controls.zoomSpeed = 1.7;
    // v117 — 두 손가락 화면 이동(Pan) 기본 속도 1.0 → 1.6.
    //  사용자 제보(2026-12-15): "좌우 위아래는 팍팍 잘 돌아가는데 조금 확대하고 화면을 다른쪽으로
    //  움직이려고 두손가락으로 밀면 너무 느리게 움직여서 한참 밀어야 돼".
    //  기본 panSpeed 가 회전(rotateSpeed 1.0)보다 낮지 않은데도, 확대할수록 카메라-중심 거리에
    //  비례해 줄어드는 체감 속도가 문제였다 → 기본값을 올리고 아래 panGain 보정을 넓힌다.
    this.controls.panSpeed = 1.6;
    // v115 — 가까이 붙었을 때 중심을 물체 표면으로 옮기고(stepOrbit) 이동 속도를 보정하는 기준값.
    //  v117 — 보정 시작 0.5m → 2.0m(조금만 확대해도 바로), 최대 2배 → 4.5배.
    this.nearTargetDist = 0.55;   // 이보다 가까워지면 중심을 화면 가운데 물체 표면으로 당긴다
    this.panGainRef = 2.0;        // 이 거리보다 가까우면 화면 이동을 손가락에 맞춰 보정(최대 panGainMax 배)
    // v129 — 보정 상한 13 → 25. 상한값을 '코앞 한계(orbitMinD 0.08m)에서의 배율'로 맞춰,
    //  거리와 상관없이 기준 거리(2m)의 보폭 그대로 손가락을 따라오게 했다.
    //  예전 13배는 15cm 아래로 들어가면 상한에 막혀 두 손가락으로 밀어도 화면이 찔끔찔끔 움직였다
    //  (사용자 2026-12-17 영상: "화면 확대 또 느려지는거 보여?" · "이거좀 자연스럽게 확대되고 편하게 못고쳐?").
    this.panGainMax = 25;
    // v129 — 확대·축소 보폭과 코앞 파고들기 (사용자 2026-12-17 영상)
    //  · orbitMinStep — 아무리 가까워도 한 번의 확대·축소에 최소 이만큼(1.5cm)은 움직인다.
    //    예전에는 카메라-중심 거리에 비례해서 줄어 8cm 앞에서는 한 칸이 0.7cm 였다.
    //  · orbitFlyStep — 코앞 한계(0.08m)에서 더 확대하면 카메라·중심이 함께 앞으로 이만큼(2cm)
    //    나아가 앞쪽 배관을 지나 안쪽으로 파고든다(예전에는 0.08m 에서 확대가 완전히 멈췄다).
    //  · orbitSettleDist — 확대가 멈춘 뒤 중심을 시선 앞 이 거리(0.8m) 안 표면에 다시 앉힌다
    //    (화면은 그대로, 회전이 눈앞 물체 기준으로 자연스럽게 돌아간다).
    this.orbitMinD = 0.08;
    this.orbitMinStep = 0.015;        // 휠 한 칸이 코앞에서도 1.5cm 는 움직이게
    this.orbitMinStepTouch = 0.001;   // 두 손가락(프레임마다 촘촘)은 1mm 만 — 떨림을 확대로 키우지 않는다
    // v156 — 두 손가락(핀치) 제스처 뒤 300ms 동안은 한 손가락 탭으로 보지 않는다(오작동 바닥 탭 차단).
    //  · _pinchGesture — 두 손가락이 닿아 있던 제스처(한 손가락이 남아 있는 동안에도 true)
    //  · _lastMultiTouchAt — 마지막 멀티터치 순간 · _pinchGuardUntil — 핀치 중·직후 panGain 완화 구간 끝
    //  · pinchPivotAnim — 핀치 시작 때 중심만 부드럽게 옮기는 150ms 보간(카메라 위치는 그대로)
    this.MULTI_TAP_GUARD_MS = 300;
    this._lastMultiTouchAt = 0;
    this._pinchGesture = false;
    this._pinchGuardUntil = 0;
    this.pinchPivotAnim = null;
    this.orbitFlyStep = 0.02;
    this.orbitSettleDist = 0.8;
    this.orbitPPrev = this.camera.position.clone();   // v129 — 프레임 끝 카메라 자리(확대 판단용)
    this.controls.update();
    this.watchZoomIntent();       // v129 — 코앞에서 '더 확대하려는 손짓'을 따로 센다
    // v142 — On-Demand 3D 렌더링 (`#48900`) — 상태값과 깨우기 훅
    // v143 — OrbitControls 'change' 는 팬(panOffset) 감쇠의 아주 작은 잔여 이동에도 매 update 마다 불린다
    //  (target 을 완전히 0 이 아니게 계속 미세 이동) → 화면이 실제로 바꿀 만큼(1mm 이상) 움직였을 때만 깨운다.
    this.controls.addEventListener('change', () => { if (this.overlayCamMoved()) this.markDirty(); });
    this._dirty = true;
    this._loopOn = false;
    this._tick = null;
    this._activeUntil = 0;
    this._stableUntil = 0;
    this._sleepTimer = 0;
    this.IDLE_GRACE_MS = 400;      // 마지막 움직임 뒤 이만큼 조용하면 렌더 루프 정지
    this.MEMO_MIN_SCALE = 0.22;    // v142 — 말풍선 최소 배율(배관과 함께 계속 작아진다)
    this.MEMO_HIDE_DIST = 17;      // v142 — 카메라–말풍선 앵커 거리(m)가 이보다 멀면 말풍선 숨김
    // v143 — 프레임 비용 최적화 상태값
    //  (조작 중 동적 해상도는 실제로 드래그가 움직이기 시작할 때 켜진다 — 톡 누르기(선택)에는 안 바뀌게)
    this.ACTIVE_PIXEL_RATIO = 1.5; // 조작 중 픽셀 비율 상한(기기 DPR 상한 2 보다 낮게)
    this.MANIP_IDLE_MS = 160;      // 마지막 조작 입력 뒤 이만큼 조용하면 원래 해상도로 복원
    this._manipUntil = 0;
    this._manipActive = false;
    this.ANCHOR_MIN_MS = 110;      // v143 — 근접 확대 앵커링 스로틀(시간)
    this.ANCHOR_MIN_MOVE = 0.04;   // v143 — 근접 확대 앵커링 스로틀(카메라 이동 거리 m)
    this._overlayDirty = true;     // 라벨·커서 등 화면 겹침 레이어 갱신 필요 표시
    this._ovCam = null;            // 직전 라벨 갱신 때의 카메라 상태(위치·타겟·회전)

    // 환경광 (금속 재질 반사)
    try {
      const pmrem = new THREE.PMREMGenerator(this.renderer);
      const envScene = new RoomEnvironment();
      this.envRT = pmrem.fromScene(envScene, 0.05);
      this.scene.environment = this.envRT.texture;
      envScene.dispose();
      pmrem.dispose();
    } catch (e) {
      console.warn('환경맵 생성 실패', e);
    }

    this.scene.add(new THREE.HemisphereLight(0xbcd4ff, 0x2a3038, 0.55));

    const key = new THREE.DirectionalLight(0xffffff, 2.2);
    key.position.set(13, 19, 10);
    key.castShadow = true;
    const shadowSize = Math.min(4096, window.innerWidth > 900 ? 4096 : 2048);
    key.shadow.mapSize.set(shadowSize, shadowSize);
    const sc = key.shadow.camera;
    sc.left = -62; sc.right = 62; sc.top = 62; sc.bottom = -62; sc.near = 1; sc.far = 150;
    sc.updateProjectionMatrix();
    key.shadow.bias = -0.0006;
    key.shadow.normalBias = 0.06;
    this.scene.add(key);

    const fill = new THREE.DirectionalLight(0x8fb6ff, 0.6);
    fill.position.set(-14, 10, -12);
    this.scene.add(fill);

    const rim = new THREE.DirectionalLight(0xffd9a0, 0.3);
    rim.position.set(2, 8, 16);
    this.scene.add(rim);
    // v138 — 조명 손잡이를 들고 있는다(CAD 보기 모드에서 밝은 바탕용으로 잠시 바꿔 끼운다)
    this.sceneLights = {
      hemi: this.scene.children.find((o) => o.isHemisphereLight),
      key, fill, rim,
    };
    this.ambLight = new THREE.AmbientLight(0xffffff, 0);
    this.scene.add(this.ambLight);

    // 바닥 (1m 격자 · 5m 강조선을 텍스처로 그려 거리에서 자연스럽게 사라지게)
    // 인쇄용 흰 배경(v81)에서는 같은 격자를 밝은 회색으로 그린 텍스처로 잠깐 바꿔 끼운다.
    this.groundMat = new THREE.MeshStandardMaterial({ map: this.makeGridTexture(), roughness: 0.95, metalness: 0.02 });
    this.ground = new THREE.Mesh(new THREE.PlaneGeometry(150, 150), this.groundMat);
    this.ground.rotation.x = -Math.PI / 2;
    this.ground.position.y = -0.012;
    this.ground.receiveShadow = true;
    this.scene.add(this.ground);

    // 축
    const axisLine = (a, b, color) => {
      const g = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(...a), new THREE.Vector3(...b)]);
      const m = new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.55 });
      return new THREE.Line(g, m);
    };
    this.scene.add(axisLine([0, 0.004, 0], [2.4, 0.004, 0], 0xd9534f));
    this.scene.add(axisLine([0, 0.004, 0], [0, 2.4, 0], 0x3fb950));
    this.scene.add(axisLine([0, 0.004, 0], [0, 0.004, 2.4], 0x3b82f6));
    const lx = this.makeLabel('X', '#ff8f8a'); lx.position.set(2.7, 0.22, 0); this.scene.add(lx);
    const ly = this.makeLabel('Y', '#8ff0a4'); ly.position.set(0, 2.7, 0); this.scene.add(ly);
    const lz = this.makeLabel('Z', '#8fb6ff'); lz.position.set(0, 0.22, 2.7); this.scene.add(lz);
    // 축 글자(X·Y·Z)는 확대해도 화면에서 작은 크기로 유지한다 — 배관을 덮지 않게(v103)
    this.axisLabels = [lx, ly, lz];
  }

  makeGridTexture(opts) {
    const o = opts || {};
    const S = 512;
    const c = document.createElement('canvas');
    c.width = S; c.height = S;
    const g = c.getContext('2d');
    g.fillStyle = o.back || '#151b21';
    g.fillRect(0, 0, S, S);
    const step = S / 5;
    g.strokeStyle = o.line || '#232d37';
    g.lineWidth = 2;
    for (let i = 1; i < 5; i += 1) {
      const p = Math.round(i * step) + 0.5;
      g.beginPath(); g.moveTo(p, 0); g.lineTo(p, S); g.stroke();
      g.beginPath(); g.moveTo(0, p); g.lineTo(S, p); g.stroke();
    }
    g.strokeStyle = o.strong || '#36434f';
    g.lineWidth = 4;
    g.beginPath(); g.moveTo(2, 0); g.lineTo(2, S); g.stroke();
    g.beginPath(); g.moveTo(0, 2); g.lineTo(S, 2); g.stroke();
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(30, 30);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = Math.min(8, this.renderer.capabilities.getMaxAnisotropy());
    return tex;
  }

  // ── 📐 CAD 보기 모드 (v138) ─────────────────────────────────────────────
  // AutoCAD Plant 3D 화면처럼 밝은 도면 바탕 + 검은 외곽선 + 부속 디테일(볼트·타이로드·눈금)로 본다.
  // 상단 보기 바 [📐 CAD 뷰] 로 언제든 기존 다크 3D 화면과 즉시 전환(설정은 localStorage에 기억).
  setupCadView() {
    let saved = null;
    try { saved = localStorage.getItem('smilePiping3D.cadView'); } catch (e) { /* ignore */ }
    this.cadView = saved === 'on';
    this.gridTexDark = this.groundMat.map;
    // 밝은 바탕에 어울리는 연한 회색 격자(1m · 5m 강조선)
    this.gridTexLight = this.makeGridTexture({ back: '#f4f6f9', line: '#d7dde4', strong: '#b8c2cc' });
    this._cadEdgeGeoCache = new Map();
    this._cadEdgeMat = new THREE.LineBasicMaterial({ color: 0x111820, transparent: true, opacity: 1.0 });
    const btn = $('#btnCadView');
    if (btn) btn.addEventListener('click', () => this.setCadView(!this.cadView));
    this.applyCadView();
  }

  // CAD 보기 모드 켜기/끄기 — 저장하고 장면을 다시 그린다(디테일 메시·외곽선 유무가 달라진다).
  setCadView(on) {
    this.cadView = !!on;
    try { localStorage.setItem('smilePiping3D.cadView', this.cadView ? 'on' : 'off'); } catch (e) { /* ignore */ }
    this.applyCadView();
    this.refreshScene();
    // v140 — 2D·P&ID 5보기도 같은 밝은 도면 바탕(#f4f6f9)으로 곧바로 다시 그린다(끄면 다크 복귀).
    if (this.twoD) { this.twoD.schedule(); }
    this.updateTwoBar();
    this.toast(this.cadView
      ? (this.mode !== '3d' ? '📐 CAD 뷰 켜짐 — 2D 도면도 밝은 도면 바탕 · 어두운 선으로'
        : '📐 CAD 뷰 켜짐 — 밝은 도면 바탕 · 외곽선 · 부속 디테일')
      : (this.mode !== '3d' ? '🌙 기본 2D 뷰로 되돌림 (다크)' : '🌙 기본 3D 뷰로 되돌림 (다크)'));
  }

  // 색·조명·버튼 표시를 CAD/다크 모드에 맞춘다. 끄면 처음 값 그대로 되돌린다.
  applyCadView() {
    const on = !!this.cadView;
    document.body.classList.toggle('cad-view', on);
    const btn = $('#btnCadView');
    if (btn) {
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.title = on
        ? 'CAD 뷰 켜짐 — 누르면 기존 다크 화면으로 되돌립니다'
        : 'CAD 뷰 — 밝은 도면 바탕 · 외곽선 · 부속 디테일(볼트·타이로드·눈금)로 보기';
    }
    // v140 — 2D 도구 바의 📐 CAD 버튼도 같은 상태를 보여 준다.
    const c2 = $('#twoCadView');
    if (c2) {
      c2.classList.toggle('active', on);
      c2.setAttribute('aria-pressed', on ? 'true' : 'false');
      c2.title = on ? 'CAD 뷰 켜짐 — 누르면 2D 다크 화면으로 되돌립니다'
        : 'CAD 뷰 — 2D·P&ID 보기5보기를 밝은 도면 바탕(#f4f6f9)으로 보기';
    }
    if (this.scene) {
      this.scene.background = new THREE.Color(on ? 0xf4f6f9 : 0x0d1014);
      this.scene.fog = new THREE.Fog(on ? 0xf4f6f9 : 0x0d1014, on ? 90 : 70, on ? 200 : 140);
    }
    if (this.groundMat) {
      this.groundMat.map = on ? this.gridTexLight : this.gridTexDark;
      this.groundMat.needsUpdate = true;
    }
    const L = this.sceneLights;
    if (L) {
      if (L.hemi) {
        L.hemi.intensity = on ? 1.15 : 0.55;
        L.hemi.color.set(on ? 0xffffff : 0xbcd4ff);
        L.hemi.groundColor.set(on ? 0xe6ebf0 : 0x2a3038);
      }
      if (L.key) L.key.intensity = on ? 1.55 : 2.2;
      if (L.fill) L.fill.intensity = on ? 0.5 : 0.6;
      if (L.rim) L.rim.intensity = on ? 0.22 : 0.3;
    }
    if (this.ambLight) this.ambLight.intensity = on ? 0.5 : 0;
    if (this.renderer) this.renderer.toneMappingExposure = on ? 1.0 : 1.05;
    // 부속 디테일 스위치 — 다음 buildScene 부터 디테일 메시를 넣거나(켬) 빼거나(끔) 한다.
    setCadDetail(on);
  }

  // 장면 루트의 모든 메시에 가는 검은 외곽선(EdgesGeometry · 임계각 32°)을 입힌다.
  //  · 지오메트리는 공유 캐시(G)라 같음 → EdgesGeometry 도 지오메트리 uuid 별로 한 번만 계산한다.
  //  · InstancedMesh(플랜지 볼트)는 작은 부품이라 건너뛴다. 레이캐스트(선택 픽)에는 잡히지 않게 한다.
  addCadEdges(root) {
    if (!root) return 0;
    const cache = this._cadEdgeGeoCache || (this._cadEdgeGeoCache = new Map());
    const mat = this._cadEdgeMat || (this._cadEdgeMat = new THREE.LineBasicMaterial({ color: 0x111820, transparent: true, opacity: 1.0 }));
    const meshes = [];
    root.traverse((o) => {
      if (o.isMesh && !o.isInstancedMesh && o.geometry) meshes.push(o);
    });
    let added = 0;
    meshes.forEach((m) => {
      const geo = m.geometry;
      let eg = cache.get(geo.uuid);
      if (eg === undefined) {
        try { eg = new THREE.EdgesGeometry(geo, 32); } catch (e) { eg = null; }
        cache.set(geo.uuid, eg);
      }
      if (!eg || !eg.attributes || !eg.attributes.position || eg.attributes.position.count === 0) return;
      const ln = new THREE.LineSegments(eg, mat);
      ln.userData.cadEdge = true;
      ln.raycast = () => {};
      ln.castShadow = false;
      ln.receiveShadow = false;
      m.add(ln);
      added += 1;
    });
    return added;
  }

  makeLabel(text, color) {
    return this.makeText(text, color, 1);
  }

  /** 축 글자(X·Y·Z)를 화면에서 늘 18px 정도로 — 확대해도 배관을 덮지 않는다 (v103) */
  updateAxisLabelScale() {
    const list = this.axisLabels;
    if (!list || !list.length) return;
    const h = (this.renderer && this.renderer.domElement && this.renderer.domElement.clientHeight) || 844;
    const fov = ((this.camera && this.camera.fov) || 45) * Math.PI / 180;
    const k = (2 * Math.tan(fov / 2)) / h;      // 거리 1m 당 화면 비율
    list.forEach((sp) => {
      const d = this.camera.position.distanceTo(sp.position);
      const want = 18 * k * d;                  // 화면 18px
      sp.scale.setScalar(Math.max(0.03, Math.min(0.9, want)));
      sp.visible = d > 0.5;
    });
  }

  makeText(text, color, scale) {
    const c = document.createElement('canvas');
    c.width = 128; c.height = 128;
    const g = c.getContext('2d');
    g.clearRect(0, 0, 128, 128);
    g.font = 'bold 68px system-ui, sans-serif';
    g.fillStyle = color;
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillText(text, 64, 68);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 2;
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false }));
    sprite.scale.set(0.7 * scale, 0.7 * scale, 1);
    return sprite;
  }

  setupFloorPlan() {
    this.planMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(1, 1),
      new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.55, depthWrite: false, side: THREE.DoubleSide }),
    );
    this.planMesh.rotation.x = -Math.PI / 2;
    this.planMesh.position.y = 0.008;
    this.planMesh.visible = false;
    this.planMesh.renderOrder = -1;
    this.scene.add(this.planMesh);
  }

  setupDraft() {
    this.draftGroup = new THREE.Group();
    this.scene.add(this.draftGroup);
    this.draftMat = new THREE.MeshBasicMaterial({ color: 0xffc23d });
    this.draftLineMat = new THREE.LineBasicMaterial({ color: 0xffc23d, transparent: true, opacity: 0.9 });
  }

  // ── ✏️ 손 그리기 ────────────────────────────────────────
  // 화면을 끌면 그 방향에 가장 가까운 3D 축(6개)으로 스냅해 배관을 바로 긋는다.
  // 시작점은 기존 배관 끝·커서 근처를 누르면 거기서 이어지고, 아니면 누른 바닥 자리다.
  setupHand() {
    this.handPreviewGroup = new THREE.Group();
    this.handPreviewGroup.visible = false;
    this.scene.add(this.handPreviewGroup);

    // 점 표시 — 예전에는 반지름 7.5cm 불투명 공이라 손 그리기 중에 배관 끝·엘보 면을 통째로 가렸다.
    // (2026-11-26 `32087` "손그리기는 아직도 시야 가린다") 지금은 반지름 1.2cm 점만 찍는다.
    const dot = (color) => {
      const m = new THREE.Mesh(
        new THREE.SphereGeometry(0.012, 10, 8),
        new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.9, depthTest: false, depthWrite: false }),
      );
      m.renderOrder = 997;
      return m;
    };
    this.handMesh = new THREE.Mesh(
      new THREE.CylinderGeometry(1, 1, 1, 20, 1, false),
      new THREE.MeshBasicMaterial({ color: 0x5ce1a2, transparent: true, opacity: 0.32, depthWrite: false }),
    );
    this.handMesh.renderOrder = 900;
    this.handPreviewGroup.add(this.handMesh);
    this.handEnd = dot(0x5ce1a2);
    this.handPreviewGroup.add(this.handEnd);
    // 자석 스냅 표시 — 붙을 자리에 청록 링을 띄운다(붙으면 커서 끝도 그 자리로).
    this.handSnapRing = new THREE.Mesh(
      new THREE.TorusGeometry(0.1, 0.014, 8, 28),
      new THREE.MeshBasicMaterial({ color: 0x6fe3ff, transparent: true, opacity: 0.95, depthTest: false }),
    );
    this.handSnapRing.renderOrder = 998;
    this.handSnapRing.visible = false;
    this.handPreviewGroup.add(this.handSnapRing);

    // 이어 그릴 시작점 표시 — 작은 중심점 + 배관 외경에 맞춘 얇은 속빈 링.
    // 링 안쪽은 뚫려 있어 그 자리의 배관 끝·엘보 면이 그대로 보인다.
    this.handAnchorDot = new THREE.Group();
    this.handAnchorCore = dot(0x9dffd0);
    this.handAnchorDot.add(this.handAnchorCore);
    const od = (BORES[this.cmdBore] || BORES['50A']).od;
    this.handAnchorRing = new THREE.Mesh(
      new THREE.TorusGeometry(1, Math.max(0.04, Math.min(0.16, 0.006 / od)), 6, 36),
      new THREE.MeshBasicMaterial({ color: 0x9dffd0, transparent: true, opacity: 0.75, depthTest: false, depthWrite: false }),
    );
    this.handAnchorRing.renderOrder = 996;
    this.handAnchorDot.add(this.handAnchorRing);
    this.handAnchorDot.visible = false;
    this.scene.add(this.handAnchorDot);

    this.handUp = new THREE.Vector3(HAND_UP.x, HAND_UP.y, HAND_UP.z);
    this.handAxisVec = new THREE.Vector3();
    this.handFrom = new THREE.Vector3();
    this.handTo = new THREE.Vector3();

    const canvas = this.renderer.domElement;
    canvas.addEventListener('pointerdown', (e) => this.handPointerDown(e));
    canvas.addEventListener('pointermove', (e) => this.handPointerMove(e));
    canvas.addEventListener('pointerup', (e) => this.handPointerUp(e));
    canvas.addEventListener('pointercancel', (e) => this.handPointerCancel(e));
  }

  // 방금 그은 구간의 치수(mm) 입력 창 — 캔버스 위 작은 팝업.
  // 바깥(3D 캔버스)을 톡 누르면 그대로 닫혀 다음 선 긋기가 이어진다.
  setupHandDim() {
    const form = $('#handDim');
    const input = $('#handDimInput');
    if (!form || !input) return;
    form.addEventListener('submit', (ev) => { ev.preventDefault(); this.applyHandDim(); });
    // 누르면 기존 숫자가 통째로 선택돼 바로 숫자만 칠 수 있다.
    input.addEventListener('focus', () => { try { input.select(); } catch (e) { /* ignore */ } });
    input.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') { ev.preventDefault(); this.closeHandDim(); }
    });
    // 휴대폰 키보드가 올라오거나 화면을 확대해 보이는 영역이 줄면,
    // 숫자칸이 키보드에 가려지지 않게 보이는 자리로 다시 밀어 넣는다.
    const vv = window.visualViewport;
    if (vv) {
      const keep = () => { if (this.handDimItem) this.positionHandDim(); };
      vv.addEventListener('resize', keep);
      vv.addEventListener('scroll', keep);
    }
    window.addEventListener('scroll', () => { if (this.handDimItem) this.positionHandDim(); }, { passive: true });
  }

  // ── 화면 확대 방지 ──────────────────────────────────────
  // 휴대폰에서 두 손가락으로 화면 전체를 확대하면 속성(설정) 창까지 같이 커져 화면 밖으로 잘린다.
  // 확대·이동은 3D 화면(카메라)에서만 되게 하고, 브라우저가 그래도 확대해 버린 경우에는
  // 속성 창·서랍을 지금 눈에 보이는 영역 안으로 다시 앉혀 잘리지 않게 한다.
  setupZoomGuard() {
    // iOS Safari: 페이지 핀치 확대·회전 제스처 자체를 막는다 (meta를 무시하는 경우 대비).
    ['gesturestart', 'gesturechange', 'gestureend'].forEach((type) => {
      document.addEventListener(type, (ev) => { ev.preventDefault(); }, { passive: false });
    });
    // 3D 화면 바깥(패널·툴바)에서 시작한 두 손가락 움직임은 페이지 확대에 쓰지 않는다.
    document.addEventListener('touchmove', (ev) => {
      if (ev.touches && ev.touches.length > 1) {
        const t = ev.target;
        if (!(t && t.closest && t.closest('#viewport'))) ev.preventDefault();
      }
    }, { passive: false });
    // 입력칸을 두 번 톡톡 — 더블탭 확대가 남는 브라우저에서도 페이지가 커지지 않게.
    document.addEventListener('dblclick', (ev) => {
      const t = ev.target;
      if (t && t.closest && t.closest('input, textarea, select')) return;
      ev.preventDefault();
    }, { passive: false });
    const fit = () => this.fitPanelsToView();
    const vv = window.visualViewport;
    if (vv) {
      vv.addEventListener('resize', fit);
      vv.addEventListener('scroll', fit);
    }
    window.addEventListener('resize', fit);
  }

  // ── 모바일 키보드가 올라올 때의 3D 시야 ──────────────────────────────
  // 명령창에 초점이 가고 휴대폰 키보드가 올라오면 보이는 영역(visualViewport)이 줄어든다.
  //  · 앱 높이를 그 보이는 영역으로 줄인다 — 3D 캔버스가 상단바 아래~명령창 위로 다시 맞춰진다.
  //  · 키보드가 떠 있는 동안만 조이스틱·보기 바·개수 첨을 숨겨 3D 시야를 넓힌다(내려가면 원복).
  //  · 작업 커서가 남은 화면의 한가운데 오도록 카메라 표적을 부드럽게 옮긴다.
  setupKeyboardView() {
    const input = $('#cmdInput');
    const dim = $('#handDimInput');
    if (!input) return;
    this.kbInset = 0;
    this.kbForced = null;      // 검증·테스트용 가상 인셋(px) — 실제 키보드와 같은 경로를 탄다
    const measure = () => {
      if (this.kbForced != null) return Math.max(0, Math.round(this.kbForced));
      const vv = window.visualViewport;
      const raw = vv ? Math.max(0, window.innerHeight - vv.height) : 0;
      return Math.round(raw);
    };
    this.applyKeyboardInset = (px) => {
      const mobile = window.matchMedia('(max-width: 860px)').matches;
      const act = document.activeElement;
      const typing = act === input || (dim && act === dim) || this.cmdFocused || this.kbForced != null;
      const raw = measure();
      // 90px 넘게 줄었고 입력칸에 초점이 있을 때만 키보드로 본다 (주소창 접힘과 구분)
      const inset = (mobile && typing && raw > 90) ? raw : 0;
      if (inset === this.kbInset) return inset;
      this.kbInset = inset;
      document.documentElement.style.setProperty('--kb-inset', `${inset}px`);
      document.body.classList.toggle('kb-open', inset > 0);
      // 키보드가 올라와도 페이지가 위로 밀려 3D가 잘리지 않게 위치를 고정한다.
      if (inset) window.scrollTo(0, 0);
      this.resize();
      if (inset) this.centerCursor();
      return inset;
    };
    this.isKeyboardOpen = () => this.kbInset > 0;
    // 작업 커서를 지금 보이는 3D 화면의 한가운데로 — 카메라 방향·거리는 그대로 두고 표적만 옮긴다.
    this.centerCursor = (dur) => {
      const c = this.cmdCursor;
      if (!c || !this.controls || !this.camera) return;
      const t1 = new THREE.Vector3(c.x, c.y, c.z);
      const off = new THREE.Vector3().subVectors(this.camera.position, this.controls.target);
      const p1 = t1.clone().add(off);
      if (this.controls.target.distanceTo(t1) < 1e-4) return;
      this.camAnim = {
        p0: this.camera.position.clone(), p1,
        t0: this.controls.target.clone(), t1,
        start: performance.now(), dur: dur == null ? 320 : dur,
      };
    };
    input.addEventListener('focus', () => {
      this.cmdFocused = true;
      // 키보드가 올라오는 데는 잠시 걸린다 — 60ms·300ms 두 번 확인한다.
      setTimeout(() => this.applyKeyboardInset(), 60);
      setTimeout(() => this.applyKeyboardInset(), 300);
    });
    input.addEventListener('blur', () => {
      this.cmdFocused = false;
      setTimeout(() => this.applyKeyboardInset(), 40);
    });
    const vv = window.visualViewport;
    if (vv) {
      vv.addEventListener('resize', () => this.applyKeyboardInset());
      vv.addEventListener('scroll', () => { if (this.kbInset) window.scrollTo(0, 0); });
    }
    window.addEventListener('resize', () => this.applyKeyboardInset());
    window.addEventListener('orientationchange', () => setTimeout(() => this.applyKeyboardInset(), 200));
  }

  // ── 키보드가 올라온 동안 명령창 바로 위 1줄 방향 버튼 (v76) ──────────────
  // 사용자(2026-11-27 09:54): "키보드 올라와 있을 때 방향 바꾸려면 매번 키보드를 내렸다 다시 열어야 한다"
  //  · ←→앞뒤↑↓ 를 누르면 관경(cmdBore)은 그대로 두고 방향만 바뀐다.
  //  · 버튼을 눌러도 입력칸 초점(모바일 키보드)이 그대로 남아, 숫자만 넣고 [실행]을 계속 누를 수 있다.
  setupKbDirBar() {
    const bar = $('#kbDirBar');
    if (!bar) return;
    $$('[data-kbdir]', bar).forEach((b) => {
      const [axis, s] = b.dataset.kbdir.split(':');
      // 초점을 뺏지 않는다 — pointerdown의 기본 동작(초점 이동)만 막고 click은 그대로 둔다.
      b.addEventListener('pointerdown', (e) => {
        if (document.activeElement === $('#cmdInput')) e.preventDefault();
      });
      b.addEventListener('click', (e) => {
        e.preventDefault();
        this.tapDir(axis, Number(s));
        // 방향만 바꾸고 키보드는 그대로 — 숫자를 이어 넣을 수 있게 초점을 다시 준다.
        this.focusCmdInput();
        this.updateKbDirBar();
      });
    });
    // 45° 상태 칩 — 90° ↔ 45° 단순 토글 (v94 · 조이스틱 45° 버튼과 같은 동작).
    //  (키보드가 올라오면 조이스틱은 숨는다 — 그때도 45° 상태를 보고 바꿀 수 있어야 한다)
    const chip45 = $('#kbDiag45');
    if (chip45) {
      chip45.addEventListener('pointerdown', (e) => {
        if (document.activeElement === $('#cmdInput')) e.preventDefault();
      });
      chip45.addEventListener('click', (e) => {
        e.preventDefault();
        this.setDiag45(!this.diag45);
        this.focusCmdInput();
        this.updateKbDirBar();
      });
    }
    this.updateKbDirBar();
  }

  // 1줄 방향 바의 관경·45° 상태·선택 방향 표시를 지금 상태에 맞춘다.
  updateKbDirBar() {
    const bar = $('#kbDirBar');
    if (!bar) return;
    const bore = $('#kbDirBore');
    if (bore) bore.textContent = this.cmdBore || '50A';
    const chip = $('#kbDiag45');
    if (chip) {
      // v94 — 45° 는 위 45° 하나만 쓴다(수평 대각은 기존 회전 기능으로 처리).
      const label = !this.diag45 ? '90°' : '45°';
      chip.textContent = label;
      chip.classList.toggle('active', !!this.diag45);
      chip.setAttribute('aria-pressed', this.diag45 ? 'true' : 'false');
    }
    const sel = this.pending;
    $$('[data-kbdir]', bar).forEach((b) => {
      const [axis, s] = b.dataset.kbdir.split(':');
      const on = !!sel && (sel.op === 'diag' && sel.axis == null
        ? axis === 'y' && Number(s) === (sel.vert < 0 ? -1 : 1)
        : sel.axis === axis && (sel.sign < 0 ? -1 : 1) === Number(s));
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  // ── 선택한 것이 속성 시트에 가리지 않게 ────────────────────────────────
  // 모바일 속성 시트(화면 아래 40dvh)가 열리면, 방금 고른 부속·배관이 시트 뒤로 숨어
  // 회전을 눌러도 돌아가는 게 보이지 않던 문제(2026-11-25 `31583` 캡처).
  //  · 시트 위에 남은 3D 영역의 한가운데로 **카메라와 표적을 함께 옮긴다**(방향·거리 그대로).
  //  · 같은 선택이 유지되는 동안(회전 버튼을 여러 번 눌러도)은 다시 옮기지 않는다 — 화면이 흔들리지 않게.
  // 고른 대상에서 '지금 이어 그릴 자리'를 찾는다 (v93) — 노즐 끝·배관 끝(커서가 놓인 끝).
  //  있으면 focusSelectedInView()가 장비 본체 중심 대신 그 점을 화면 가운데에 잡는다.
  focusPointFor() {
    if (this.focusAt) return this.focusAt;
    const spec = this.getSelectedSpec();
    const c = this.cmdCursor;
    if (!spec || !c) return null;
    const near = (q) => q && Math.hypot(q.x - c.x, q.y - c.y, q.z - c.z) < 0.05;
    if (Array.isArray(spec.points)) {
      const pts = spec.points;
      if (pts.length < 2) return null;
      const pref = this.pipePrefEnd(spec);
      const cand = pref === 'start' ? [pts[0]] : [pts[pts.length - 1]];
      return near(cand[0]) ? cand[0] : null;
    }
    if (!spec.type) return null;
    const n = equipNozzles(spec).find((x) => near(x.tip));
    return n ? n.tip : null;
  }

  focusSelectedInView(dur) {
    if (!this.camera || !this.controls || !this.renderer) return;
    if (window.innerWidth > 860) return;            // 넓은 화면은 옆 패널이라 가리지 않는다
    const props = $('#props');
    if (!props || props.hidden) return;
    const sel = this.selection;
    if (!sel) return;
    const key = `${sel.kind}:${sel.id}`;
    if (this.focusKey === key) return;
    const cRect = this.renderer.domElement.getBoundingClientRect();
    const sRect = props.getBoundingClientRect();
    if (!cRect.height) return;
    const top = Math.max(cRect.top, 0);
    const bottom = Math.min(sRect.top || cRect.bottom, cRect.bottom);
    const bandH = bottom - top;
    if (bandH < 120) return;                       // 남은 3D 자리가 너무 좁으면 그대로 둔다
    // 대상의 세계 중심 — 실제 메시 묶음의 경계 상자 중심(배관은 선 전체의 가운데)
    // v93 — 노즐·배관 끝을 골랐으면 **그 점**을 화면에 잡는다(장비 본체 중심이면 큰 장비의
    //  노즐이 화면 끝으로 밀렸다 — 사용자 `32700`·`32702`).
    const focusPt = this.focusPointFor();
    let center = null;
    if (focusPt) center = new THREE.Vector3(focusPt.x, focusPt.y, focusPt.z);
    const obj = center ? null : this.findObject(sel);
    if (obj) {
      const box = new THREE.Box3().setFromObject(obj);
      if (!box.isEmpty()) center = box.getCenter(new THREE.Vector3());
    }
    if (!center) {
      const spec = this.getSelectedSpec();
      if (!spec) return;
      if (Array.isArray(spec.points) && spec.points.length) {
        const n = spec.points.length;
        center = new THREE.Vector3(
          spec.points.reduce((a, p) => a + p.x, 0) / n,
          spec.points.reduce((a, p) => a + p.y, 0) / n,
          spec.points.reduce((a, p) => a + p.z, 0) / n,
        );
      } else {
        center = new THREE.Vector3(spec.x || 0, (spec.y || 0) + (spec.h || 0.3) * 0.5, spec.z || 0);
      }
    }
    this.focusKey = key;
    const proj = center.clone().project(this.camera);
    if (proj.z > 1 || proj.z < -1) return;
    const sy = cRect.top + (-proj.y * 0.5 + 0.5) * cRect.height;
    const want = (top + bottom) / 2;
    const bandMidOk = Math.abs(sy - want) < bandH * 0.18;
    // 이미 시트 위 3D 영역 한가운데에 또렷하게 보이면 카메라를 건드리지 않는다 (v1.0.21)
    //  — 긴 배관의 끝점을 탭했을 때 화면이 배관 가운데로 튀지 않게.
    const inBand = sy > top + 24 && sy < bottom - 24;
    // ① 표적을 대상으로 옮긴다 — 보는 방향(각도)은 그대로.
    const off = new THREE.Vector3().subVectors(this.camera.position, this.controls.target);
    const dir = off.clone().normalize();
    const dist0 = off.length();
    const tanHalf = Math.tan((this.camera.fov * Math.PI / 180) / 2);
    // ② 대상이 화면에서 너무 작으면(멀리서 고른 경우) 적당히 당겨 온다 — 돌아가는 게 보이게.
    let radius = 0.3;
    if (obj) {
      const sp = new THREE.Box3().setFromObject(obj).getBoundingSphere(new THREE.Sphere());
      if (sp.radius > 0.02) radius = sp.radius;
    } else if (focusPt) {
      radius = 0.6;   // 노즐·배관 끝 하나 — 그 점과 배관 굵기가 보일 만큼만
    }
    const sizePx = (2 * radius / (2 * dist0 * tanHalf)) * cRect.height;
    let dist = dist0;
    if (sizePx < 120) dist = Math.min(dist0, Math.max(1.2, radius * 4.2));
    if (inBand && sizePx >= 90) return;               // 이미 잘 보인다 — 카메라를 옮기지 않는다
    if (bandMidOk && dist === dist0) return;          // 이미 시야 안에 또렷하게 보인다 — 그대로
    const t1 = center.clone();
    const p1 = center.clone().addScaledVector(dir, dist);
    // ③ 남은 3D 영역(시트 위) 한가운데로 화면에서 올린다 — 캔버스 중심과의 차이만큼만.
    const visibleH = 2 * dist * tanHalf;
    const wpp = visibleH / cRect.height;
    const canvasMid = cRect.top + cRect.height / 2;
    const shift = Math.max(-visibleH * 0.4, Math.min(visibleH * 0.4, (canvasMid - want) * wpp));
    const up = new THREE.Vector3(0, 1, 0).applyQuaternion(this.camera.quaternion);
    p1.addScaledVector(up, -shift);
    t1.addScaledVector(up, -shift);
    // 지면(0m) 아래로 내려가지 않게 — 카메라가 바닥 밑에서 지면을 보는 일을 막는다.
    if (p1.y < 0.8) {
      const lift = 0.8 - p1.y;
      p1.y += lift;
      t1.y += lift;
    }
    this.camAnim = {
      p0: this.camera.position.clone(), p1,
      t0: this.controls.target.clone(), t1,
      start: performance.now(), dur: dur == null ? 380 : dur,
    };
  }

  // 확대된 채로 들어온 경우(브라우저 '강제 확대'·접근성 설정, 예전 캐시)에도 속성 창·서랍이
  // 화면 밖으로 잘리지 않게, 지금 보이는 영역(visualViewport) 크기로 줄여 그 안에 붙인다.
  // 확대가 풀리면(scale 1) 인라인 값을 지워 원래 CSS 배치로 되돌린다.
  fitPanelsToView() {
    const vv = window.visualViewport;
    const mobile = window.matchMedia('(max-width: 860px)').matches;
    const zoomed = !!(vv && vv.scale > 1.01) && mobile;
    [$('#props'), $('#drawer')].forEach((el) => {
      if (!el) return;
      const shown = !el.hidden && (el.id !== 'drawer' || el.classList.contains('open'));
      if (!zoomed || !shown) {
        ['left', 'right', 'top', 'bottom', 'width', 'max-height'].forEach((k) => el.style.removeProperty(k));
        return;
      }
      const vw = Math.max(160, Math.round(vv.width));
      const vh = Math.max(220, Math.round(vv.height));
      const maxH = Math.round(vh * 0.92);
      el.style.left = `${Math.round(vv.offsetLeft)}px`;
      el.style.right = 'auto';
      el.style.width = `${vw}px`;
      el.style.maxHeight = `${maxH}px`;
      el.style.bottom = 'auto';
      const h = Math.min(el.offsetHeight || Math.round(vh * 0.6), maxH);
      el.style.top = `${Math.round(vv.offsetTop + vh - h)}px`;
    });
  }

  setHandMode(on, quiet) {
    const next = !!on;
    this.handMode = next;
    this.invalidateOverlay();   // v143 — 손 그리기 중에는 주황 커서를 숨긴다
    this.closeHandDim();
    this.handDown = null;
    this.handTap = null;
    this.handTouches.clear();
    this.clearHandPreview();
    const vp = $('#viewport');
    if (vp) vp.classList.toggle('hand-mode', next);
    const btn = $('#btnHand');
    if (btn) {
      btn.classList.toggle('active', next);
      btn.setAttribute('aria-pressed', next ? 'true' : 'false');
    }
    const badge = $('#handBadge');
    if (badge) badge.hidden = !next;
    this.updateHandBadge();
    if (next) {
      if (this.drawMode) this.setDrawMode(false);
      this.clearSelection();
      this.setDrawerOpen(false);
      // 한 손가락 드래그는 그리기 — 카메라 회전만 잠시 끄고, 두 손가락 확대·이동과 오른쪽 버튼 팬은 그대로 둔다.
      this.controls.enableRotate = false;
      this.handAnchor = this.cmdMarked ? { ...this.cmdCursor } : null;
      this.handContinued = !!this.handAnchor;
      this.handDirV = this.handContinued && this.lastDirV ? { ...this.lastDirV } : null;
      this.showHandAnchor();
      if (!quiet) {
        this.toast('✏️ 손 그리기 — 화면을 끌면 그 방향으로 배관이 그려집니다. 두 점을 톡톡 눌러도 됩니다.');
      }
    } else {
      this.controls.enableRotate = true;
      this.handAnchor = null;
      this.handContinued = false;
      this.handDirV = null;
      this.showHandAnchor();
      if (!quiet) this.toast('손 그리기를 껐습니다 — 한 손가락으로 화면을 돌릴 수 있습니다.');
    }
  }

  // 손 그리기 배지에 지금 방향 모드(90° / 45°)를 함께 보여 준다.
  updateHandBadge() {
    const chip = $('#handBadge45');
    if (chip) chip.hidden = !this.diag45;
  }

  // 시작점 표시 — 손 그리기 중에만 보인다. 작은 점 + 배관 외경 크기의 얇은 링.
  showHandAnchor() {
    if (!this.handAnchorDot) return;
    const a = this.handAnchor;
    this.handAnchorDot.visible = !!(this.handMode && a);
    if (!a) return;
    this.handAnchorDot.position.set(a.x, a.y, a.z);
    // 링은 지금 관경 외경에 맞추고, 이어 그리는 방향(배관 축)에 수직으로 둔다 —
    // 링 가운데 구멍으로 배관 끝·엘보 접합면이 그대로 보인다.
    const od = (BORES[this.cmdBore] || BORES['50A']).od;
    if (this.handAnchorRing) this.handAnchorRing.scale.setScalar(Math.max(0.02, od / 2));
    const d = this.handDirV || this.lastDirV;
    if (d && Math.hypot(d.x, d.y, d.z) > 1e-6) {
      this.handRingAxis = this.handRingAxis || new THREE.Vector3();
      this.handRingAxis.set(d.x, d.y, d.z).normalize();
      this.handAnchorRing.quaternion.setFromUnitVectors(HAND_RING_Z, this.handRingAxis);
    } else if (this.camera) {
      this.handAnchorRing.quaternion.copy(this.camera.quaternion);
    }
  }

  // canvas 안 좌표(px)로 옮긴다.
  projectToScreen(p, rect) {
    const v = this.handFrom.set(p.x, p.y, p.z).project(this.camera);
    if (v.z > 1 || v.z < -1) return null;
    return { x: (v.x * 0.5 + 0.5) * rect.width, y: (-v.y * 0.5 + 0.5) * rect.height };
  }

  // 시작점에서 월드 1m만큼 간 축이 화면에서 향하는 방향과 길이(px).
  axisScreen(a, t, rect) {
    const p0 = this.projectToScreen(a, rect);
    const p1 = this.projectToScreen({ x: a.x + t.v.x, y: a.y + t.v.y, z: a.z + t.v.z }, rect);
    if (!p0 || !p1) return null;
    const dx = p1.x - p0.x;
    const dy = p1.y - p0.y;
    const len = Math.hypot(dx, dy);
    // 화면에서 거의 점으로 보이는 축(정면에서 본 Y 등)은 고르지 않는다.
    if (len < 14) return null;
    return { ux: dx / len, uy: dy / len, pxPerM: len };
  }

  // 손가락 자리(px) → { 축, 방향, 길이(mm) }. 방향을 아직 못 고르면 pick: null.
  handMeasure(cx, cy) {
    const a = this.handAnchor;
    const rect = this.renderer.domElement.getBoundingClientRect();
    if (!a || !rect.width || !rect.height) return null;
    const s0 = this.projectToScreen(a, rect);
    if (!s0) return null;
    const dx = (cx - rect.left) - s0.x;
    const dy = (cy - rect.top) - s0.y;
    const dl = Math.hypot(dx, dy);
    let best = null;
    // 45° 모드면 6직각에 12개 대각선까지 후보에 넣고, 화면에서 끄는 방향과 가장 가까운 것을 고른다.
    const cands = this.diag45 ? AXES_ALL : AXES6;
    cands.forEach((t) => {
      // 바닥에 붙은 시작점에서 아래로 가는 대각선은 바닥에 눌려 45°가 되지 못한다 — 후보에서 뺀다.
      if (t.diag && t.v.y < 0 && a.y < 0.2) return;
      const pr = this.axisScreen(a, t, rect);
      if (!pr) return;
      const dot = dl > 0.5 ? (dx / dl) * pr.ux + (dy / dl) * pr.uy : -1;
      if (!best || dot > best.dot) {
        best = { axis: t.axis, sign: t.sign, label: t.label, diag: !!t.diag, v: t.v, ...pr, dot };
      }
    });
    if (!best || dl < 8 || best.dot < 0.25) return { s0, pick: null, mm: 0 };
    const along = dx * best.ux + dy * best.uy;
    let mm = Math.round((along / best.pxPerM) * 1000 / HAND_STEP_MM) * HAND_STEP_MM;
    mm = Math.max(HAND_MIN_MM, Math.min(60000, mm));
    return { s0, pick: best, mm };
  }

  updateHandPreview(cx, cy) {
    const a = this.handAnchor;
    const m = a ? this.handMeasure(cx, cy) : null;
    if (!m || !m.pick) { this.clearHandPreview(); return; }
    const len = m.mm / 1000;
    const d = m.pick;
    const from = this.handFrom.set(a.x, a.y, a.z);
    // 방향 벡터 그대로 길이를 뻗는다 — 90° 축이든 45° 대각선이든 같은 식이다.
    let to = this.handTo.set(
      a.x + d.v.x * len,
      Math.max(0, a.y + d.v.y * len),
      a.z + d.v.z * len,
    );
    // 자석 스냅 — 끝점이 기존 배관 끝·노즐·티 포트 가까이 오면 그 자리에 착 붙는다.
    // 손가락을 스냅 범위 밖으로 조금 떼면 바로 풀려 자유 길이로 그린다.
    const snap = this.handSnapAt(to);
    this.handSnap = snap ? snap.anchor : null;
    let alignTxt = '';
    if (snap) {
      to = this.handTo.set(snap.anchor.p.x, snap.anchor.p.y, snap.anchor.p.z);
      this.handSnapRing.position.copy(to);
      if (this.camera) this.handSnapRing.quaternion.copy(this.camera.quaternion);
      this.handSnapRing.visible = true;
      this.hideAlign3D();
    } else {
      this.handSnapRing.visible = false;
      // 3축 정렬 가이드 (v76) — 끝점이 기존 배관 끝·엘보 중심·노즐 끝과 거리/높이/길이가
      // 30mm 안으로 맞으면 그 좌표로 딱 붙이고, 밝은 점선과 `정렬` 배지를 띄운다.
      const probe = d.diag ? null
        : this.align3DProbe({ x: to.x, y: to.y, z: to.z }, { axis: d.axis, tol: 0.03 });
      if (probe) {
        // 축을 따라 그리는 중이면 **길이(mm)** 를 맞춰 다시 뻗는다 — 화면·숫자가 함께 바뀐다.
        const av = d.axis === 'x' ? d.v.x : d.axis === 'y' ? d.v.y : d.v.z;
        const len2 = (probe.p[d.axis] - a[d.axis]) * (av < 0 ? -1 : 1);
        if (len2 >= HAND_MIN_MM / 1000) {
          to = this.handTo.set(
            a.x + d.v.x * len2,
            Math.max(0, a.y + d.v.y * len2),
            a.z + d.v.z * len2,
          );
          m.mm = Math.round(len2 * 1000);
        }
        this.showAlign3D({ x: to.x, y: to.y, z: to.z }, probe);
        alignTxt = this.alignAxesText(probe.hits);
      } else {
        this.hideAlign3D();
      }
    }
    const segLen = Math.max(0.001, from.distanceTo(to));
    const segDir = this.handAxisVec.copy(to).sub(from).normalize();
    // 미리보기는 지금 관경의 바깥지름으로 굵게 그린다.
    const od = (BORES[this.cmdBore] || BORES['50A']).od;
    this.handMesh.position.set((from.x + to.x) / 2, (from.y + to.y) / 2, (from.z + to.z) / 2);
    this.handMesh.scale.set(Math.max(0.02, od / 2), segLen, Math.max(0.02, od / 2));
    this.handMesh.quaternion.setFromUnitVectors(this.handUp, segDir);
    this.handEnd.position.copy(to);
    this.handPreviewGroup.visible = true;
    this.handPreview = {
      axis: d.axis, sign: d.sign, diag: !!d.diag, dir: { x: d.v.x, y: d.v.y, z: d.v.z }, mm: m.mm,
      from: { x: from.x, y: from.y, z: from.z },
      to: { x: to.x, y: to.y, z: to.z },
      snap: snap ? snap.anchor : null,
    };

    // 끌고 있는 손가락 옆에 축·길이(mm)를 보여 준다.
    const el = $('#handTip');
    if (el) {
      const rect = this.renderer.domElement.getBoundingClientRect();
      const glyph = Math.abs(d.ux) >= Math.abs(d.uy) ? (d.ux > 0 ? '→' : '←') : (d.uy < 0 ? '↑' : '↓');
      el.textContent = snap
        ? `🧲 ${snap.anchor.label} ${snap.anchor.bore || ''}에 붙음`
        : (alignTxt
          ? `정렬 ${alignTxt} · ${d.label} ${glyph} ${m.mm.toLocaleString('ko-KR')}mm`
          : `${d.label} ${glyph} ${m.mm.toLocaleString('ko-KR')}mm`);
      const vw = rect.width || 1;
      el.style.left = Math.max(38, Math.min(vw - 38, Math.round(cx - rect.left))) + 'px';
      el.style.top = Math.max(18, Math.round(cy - rect.top - 30)) + 'px';
      el.hidden = false;
    }
  }

  clearHandPreview() {
    this.handPreview = null;
    this.handSnap = null;
    if (this.handSnapRing) this.handSnapRing.visible = false;
    if (this.handPreviewGroup) this.handPreviewGroup.visible = false;
    this.hideAlign3D();
    const el = $('#handTip');
    if (el) el.hidden = true;
  }

  // 접합면 하나의 관경 — 면이 자기 관경(n.bore)을 들고 있으면 그것, 없으면 부속 관경.
  //  티는 직진(bore1)·분기(bore2), 레듀샤는 A면(bore1)·B면(bore2)로 면마다 다르다.
  faceBore(spec, n) {
    if (!spec) return null;
    if (n && BORES[n.bore]) return n.bore;
    const pick = (...list) => list.find((b) => BORES[b]) || null;
    if (spec.type === 'tee') {
      return n && n.nid === 'branch'
        ? pick(spec.bore2, spec.bore1, spec.bore)
        : pick(spec.bore1, spec.bore, spec.bore2);
    }
    if (spec.type === 'reducer') {
      return n && n.nid === 'faceA'
        ? pick(spec.bore1, spec.bore, spec.bore2)
        : pick(spec.bore2, spec.bore, spec.bore1);
    }
    return pick(spec.bore, spec.bore1, spec.bore2);
  }

  // 누른 자리 근처의 기존 배관 위 점 — 끝점뿐 아니라 배관 몸통(티 분기 자리)까지
  // 화면 거리로 찾는다. AI가 뽑은 배관은 y > 0 높이에 떠 있으므로 찾은 3D 좌표(y 포함)를
  // 그대로 handAnchor로 쓴다 — 그 높이 그대로 손 그리기가 이어진다.
  // dir은 그 점으로 들어오는 진행 방향 — 이어 그을 때 엘보 방향을 맞추는 데 쓴다.
  nearestPipeSnap(ev, radiusPx) {
    const rect = this.renderer.domElement.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    const px = ev.clientX - rect.left;
    const py = ev.clientY - rect.top;
    const v = new THREE.Vector3();
    let best = null;
    let bestD = radiusPx;
    const screenOf = (p) => {
      v.set(p.x, p.y, p.z).project(this.camera);
      if (v.z > 1 || v.z < -1) return null;
      return { x: (v.x * 0.5 + 0.5) * rect.width, y: (-v.y * 0.5 + 0.5) * rect.height };
    };
    const take = (d, p, dir, kind, extra) => {
      if (!(d < bestD)) return;
      bestD = d;
      best = {
        x: r3(p.x), y: r3(p.y), z: r3(p.z), dir: dir || null, kind: kind || 'vertex',
        ...(extra || {}),
      };
    };
    const unit = (a, b) => {
      const l = Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z) || 1;
      return { x: (b.x - a.x) / l, y: (b.y - a.y) / l, z: (b.z - a.z) / l };
    };
    const testPoint = (p, dir, kind, extra) => {
      const s = screenOf(p);
      if (!s) return;
      take(Math.hypot(s.x - px, s.y - py), p, dir, kind, extra);
    };

    // 장비 노즐 끝 — 플랜지 접합면을 먼저 본다. 배관 끝과 같은 자리면 노즐이 이긴다
    // (노즐 관경을 그대로 이어받아야 하므로). 높이(Y)도 노즐 끝 높이 그대로 스냅된다.
    this.state.equipment.forEach((e) => {
      equipNozzles(e).forEach((n) => {
        const s = screenOf(n.tip);
        if (!s) return;
        take(Math.hypot(s.x - px, s.y - py), n.tip, n.axis, 'nozzle', {
          bore: n.bore, nozzleDir: n.dir, equipId: e.id, equipName: e.name,
        });
      });
      // 플랜지 부속·밸브·스트레이너의 플랜지 접합면 — 배관 끝과 똑같이 이 자리에서
      // 손 그리기가 시작·연결된다. (2026-11-26 사용자: "손 그리기는 배관에는 잘 이어져
      // 플렌지는 똑같이 안 이어지고") 예전에는 이 면이 스냅 후보에 없어 손끝이 몇 cm
      // 떨어진 자리에서 배관이 시작됐다.
      flangedPorts(e).forEach((n) => {
        const s = screenOf(n.tip);
        if (!s) return;
        take(Math.hypot(s.x - px, s.y - py), n.tip, n.axis, 'flange', {
          bore: n.bore, equipId: e.id, equipName: e.name, portNid: n.nid, seat: 'flange',
        });
      });
      // 엘보·티·레듀샤·니쁠 같은 용접 접합면 — 배관 끝과 똑같은 자리에서 그 관경을 이어받는다.
      // (v74 — 예전에는 이 면이 후보에 없어, 100A 엘보·티 끝에서 이어 그리면 기본값 50A로 가늘어졌다)
      equipConnectFaces(e).forEach((n) => {
        const s = screenOf(n.tip);
        if (!s) return;
        take(Math.hypot(s.x - px, s.y - py), n.tip, n.axis, 'port', {
          bore: this.faceBore(e, n), equipId: e.id, equipName: e.name, portNid: n.nid,
        });
      });
    });
    this.state.pipes.forEach((pipe) => {
      const pts = pipe.points || [];
      if (pts.length < 2) return;
      // 꼭짓점(배관 끝·중간 엘보) — 점을 먼저 보므로 같은 거리면 꼭짓점이 이긴다.
      for (let i = 0; i < pts.length; i += 1) {
        const prev = pts[i - 1];
        const next = pts[i + 1];
        // 시작점은 그 배관에서 나가는 방향의 반대(밖에서 들어오는 방향), 나머지는 들어오는 방향.
        const dir = prev ? unit(prev, pts[i]) : (next ? unit(next, pts[i]) : null);
        // 관경을 함께 넘긴다 — 이 점에서 이어 그리면 그 배관 관경을 그대로 물려받는다 (v74).
        testPoint(pts[i], dir, 'end', { bore: pipe.bore, label: pipe.name });
      }
      // 선분 몸통 — 화면에서 선분 위 가장 가까운 점의 비율(t)을 3D 점으로 되돌린다.
      for (let i = 0; i < pts.length - 1; i += 1) {
        const a = pts[i];
        const b = pts[i + 1];
        const sa = screenOf(a);
        const sb = screenOf(b);
        if (!sa || !sb) continue;
        const vx = sb.x - sa.x;
        const vy = sb.y - sa.y;
        const l2 = vx * vx + vy * vy;
        let t = l2 > 1e-6 ? ((px - sa.x) * vx + (py - sa.y) * vy) / l2 : 0;
        t = Math.max(0, Math.min(1, t));
        const d = Math.hypot(sa.x + vx * t - px, sa.y + vy * t - py);
        take(d, {
          x: a.x + (b.x - a.x) * t,
          y: a.y + (b.y - a.y) * t,
          z: a.z + (b.z - a.z) * t,
        }, unit(a, b), 'body', { bore: pipe.bore, label: pipe.name });
      }
    });
    if (this.cmdMarked) {
      const s = screenOf(this.cmdCursor);
      if (s) take(Math.hypot(s.x - px, s.y - py), this.cmdCursor, this.lastDirV ? { ...this.lastDirV } : null);
    }
    return best;
  }

  // 옛 이름 — 다른 곳에서 부르던 곳이 있어 그대로 둔다(이제 몸통까지 찾는다).
  nearestEndpointScreen(ev, radiusPx) {
    return this.nearestPipeSnap(ev, radiusPx);
  }

  // 자석 스냅 — 손 그리기 끝점(to)이 기존 접속구 가까이 오면 그 자리에 붙인다.
  // 화면 26px(3D 0.3m 이내) 안이면 붙고, 손가락이 그 밖으로 나가면 곧바로 풀린다.
  handSnapAt(to) {
    const rect = this.renderer.domElement.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    const s0 = this.projectToScreen(this.handAnchor || to, rect);
    const s1 = this.projectToScreen(to, rect);
    if (!s1) return null;
    const v = new THREE.Vector3();
    let best = null;
    const take = (p, label, bore, dir, extra) => {
      if (Math.hypot(p.x - to.x, p.y - to.y, p.z - to.z) > 0.3) return;
      if (this.handAnchor && Math.hypot(p.x - this.handAnchor.x, p.y - this.handAnchor.y, p.z - this.handAnchor.z) < 0.05) return;
      v.set(p.x, p.y, p.z).project(this.camera);
      if (v.z > 1 || v.z < -1) return;
      const sx = (v.x * 0.5 + 0.5) * rect.width;
      const sy = (-v.y * 0.5 + 0.5) * rect.height;
      const d = Math.hypot(sx - s1.x, sy - s1.y);
      if (d > 26 || (best && d >= best.d)) return;
      best = { anchor: { p: { x: p.x, y: p.y, z: p.z }, label, bore: bore || null, dir: dir || null, ...(extra || {}) }, d };
    };
    this.state.equipment.forEach((e) => {
      equipPorts(e).forEach((n) => take(n.tip, `${e.name} ${n.label || ''}`.trim(), n.bore, n.axis, {
        seat: n.seat || null, portAxis: n.axis, equipId: e.id, portNid: n.nid || null,
      }));
      // 엘보·레듀샤·티 용접 접합면도 자석 대상 — 그 면의 관경을 그대로 물려받는다 (v74).
      equipConnectFaces(e).forEach((n) => take(
        n.tip, `${e.name} ${TEE_PORT_LABELS[n.nid] || '접합면'}`.trim(), this.faceBore(e, n), n.axis,
        { equipId: e.id, portNid: n.nid || null },
      ));
    });
    this.state.pipes.forEach((pipe) => {
      const pts = pipe.points || [];
      if (!pts.length) return;
      take(pts[0], `${pipe.name} 시작`, pipe.bore, null);
      take(pts[pts.length - 1], `${pipe.name} 끝`, pipe.bore, null);
    });
    if (this.cmdMarked) take(this.cmdCursor, '커서', this.cmdBore, null);
    void s0;
    return best;
  }

  // 플랜지 접합면에 배관을 딱 체결시킨다 — 90°(또는 45°)로 꺾여 들어가면 그 꺾임에
  // 엘보를 세우고 배관을 엘보 접합면에서 끊는다. 그러면 부속 플랜지 ↔ 맞물림 플랜지가
  // 맞물린 두 장으로 보이고, 배관 끝은 용접 비드만 된다.
  //  (2026-11-25 `31578` "자동으로 엘보 쓰고 플렌지 써주면 좋겠는데")
  seatAtFlangePort(from, snap) {
    const p = snap.p;
    const a = snap.portAxis || { x: 0, y: 0, z: 1 };
    const bore = BORES[snap.bore] ? snap.bore : this.cmdBore;
    const v = { x: p.x - from.x, y: p.y - from.y, z: p.z - from.z };
    const L = Math.hypot(v.x, v.y, v.z);
    if (L < 0.05) return { path: [{ ...from }, { ...p }], elbow: null };
    const u = { x: v.x / L, y: v.y / L, z: v.z / L };
    const da = u.x * a.x + u.y * a.y + u.z * a.z;   // 진행 방향 · 바깥 법선
    // 배관이 바깥에서 접합면 축을 따라 곧장 들어오면 엘보 없이 면에 붙인다.
    if (da < -0.9) return { path: [{ ...from }, { ...p }], elbow: null };
    // 법선 반대(부속 안쪽에서 바깥으로)로 가는 배관이면 이 면이 아니다 — 그냥 직교 경로.
    if (da > 0.9) return { path: this.orthoPath(from, p), elbow: null };
    // 꺽임 각도에 맞는 엘보 — 90°면 엘보, 45°면 45° 엘보.
    const bend = Math.acos(Math.max(-1, Math.min(1, da))) * 180 / Math.PI;
    const type = (bend > 30 && bend < 60) ? 'elbow45' : 'elbow';
    const face = elbowDims(type, bore).face;
    // 엘보는 부속 밖에 서서 바깥 다리 끝면이 정확히 접합면 p에 앉는다.
    const corner = { x: p.x + a.x * face, y: Math.max(0, p.y + a.y * face), z: p.z + a.z * face };
    const path = this.orthoPath(from, corner);
    if (path.length < 2) return { path: this.orthoPath(from, p), elbow: null };
    const last = path[path.length - 1];
    const prev = path[path.length - 2];
    const sg = { x: last.x - prev.x, y: last.y - prev.y, z: last.z - prev.z };
    const sgLen = Math.hypot(sg.x, sg.y, sg.z);
    if (sgLen < 1e-4) return { path: this.orthoPath(from, p), elbow: null };
    const d = { x: sg.x / sgLen, y: sg.y / sgLen, z: sg.z / sgLen };
    // 마지막 구간이 이미 접합면 축과 나란하면 엘보 없이 면까지 붙인다.
    if (d.x * a.x + d.y * a.y + d.z * a.z < -0.9) return { path: [...path, { ...p }], elbow: null };
    // 배관 끝을 엘보 접합면(face)만큼 당겨 엘보 자리를 남긴다.
    if (sgLen < face + 0.02) return { path: [...path, { ...p }], elbow: null };
    const cut = {
      x: r3(last.x - d.x * face),
      y: Math.max(0, r3(last.y - d.y * face)),
      z: r3(last.z - d.z * face),
    };
    return {
      path: path.slice(0, -1).concat([cut]),
      elbow: {
        at: corner,
        type,
        bore,
        inDir: [-d.x, -d.y, -d.z],
        outDir: [-a.x, -a.y, -a.z],
      },
    };
  }

  // 자석으로 붙은 자리까지 배관을 만든다 — 직선으로 닿으면 직선, 아니면 90° 꺾임 경로.
  commitHandSnap() {
    const snap = this.handSnap;
    const a = this.handAnchor;
    if (!snap || !a) return null;
    const from = { x: a.x, y: a.y, z: a.z };
    const d = Math.hypot(snap.p.x - from.x, snap.p.y - from.y, snap.p.z - from.z);
    if (d < 0.05) { this.clearHandPreview(); return null; }
    // 플랜지 접합면이면 축 방향으로 꺾어 앉힌다 (엘보 + 맞물림 플랜지).
    const seated = snap.seat === 'flange' ? this.seatAtFlangePort(from, snap) : null;
    const path = seated ? seated.path : this.orthoPath(from, snap.p);
    const bore = BORES[snap.bore] ? snap.bore : this.cmdBore;
    this.pushUndo('🧲 자석 연결');
    const pipe = makePipe({
      name: this.nextPipeName(), bore, material: this.cmdMaterial, conn: this.cmdConn, points: path,
    });
    this.state.pipes.push(pipe);
    // 꺾여 들어갔으면 그 꺾임에 엘보를 세운다 — 배관 끝은 엘보 접합면에서 끊긴다.
    let elbow = null;
    if (seated && seated.elbow) {
      const e = seated.elbow;
      elbow = makeEquipment(e.type, {
        name: `EL-${100 + this.state.equipment.filter((q) => q.type === e.type).length + 1} 엘보`,
        x: e.at.x, y: e.at.y, z: e.at.z, bore: e.bore,
        inDir: e.inDir, outDir: e.outDir,
        rot: this.rotForDir({ x: e.outDir[0], y: e.outDir[1], z: e.outDir[2] }, this.cmdRot),
      });
      this.state.equipment.push(elbow);
    }
    this.lastAdded = { kind: 'pipe', id: pipe.id };
    const prev = path[path.length - 2] || from;
    const last = path[path.length - 1];
    const dx = last.x - prev.x;
    const dy = last.y - prev.y;
    const dz = last.z - prev.z;
    const l = Math.hypot(dx, dy, dz) || 1;
    this.lastDirV = { x: dx / l, y: dy / l, z: dz / l };
    this.handAnchor = { ...snap.p };
    this.handContinued = true;
    this.handDirV = { ...this.lastDirV };
    this.clearHandPreview();
    this.setCmdBore(bore, true);
    this.setCmdCursor(snap.p, true);
    this.rebuild();
    this.showHandAnchor();
    // v92 — 자석으로 붙인 끝점도 화면 밖으로 나가지 않게 카메라가 따라간다.
    this.followCursorIntoView();
    this.toast(elbow
      ? `🧲 ${snap.label} ${bore}에 엘보로 체결했습니다 · ${fmt(d)}m`
      : `🧲 ${snap.label} ${bore}에 붙여 연결했습니다 · ${fmt(d)}m`, {
      action: '되돌리기', onAction: () => this.undo(),
    });
    return pipe;
  }

  // 손 모드에서 누른 자리 → 바닥 위의 점
  handGroundPoint(ev) {
    const ray = this.raycastAt(ev);
    const hits = ray.intersectObject(this.ground, false);
    if (hits.length) return hits[0].point;
    // 바닥 메쉬 밖(지평선 너머)을 눌러도 그리기가 끊기지 않게 y=0 평면과 만나는 점을 쓴다.
    const p = ray.ray.intersectPlane(this.handGroundPlane, new THREE.Vector3());
    return p || null;
  }

  handPointerDown(e) {
    if (!this.handMode) return;
    // 데스크톱 오른쪽·가운데 버튼은 카메라 조작(이동·확대)에 남겨 둔다.
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    // 서랍이 열려 있으면 이 터치는 창을 닫는 데만 쓴다 — 창이 도면을 가린 채 그려지지 않게.
    if (this.closeCoveringPanel()) return;
    this.lastPointerType = e.pointerType || null;
    // 방금 그은 구간의 치수 창이 떠 있으면, 캔버스를 톡 누르는 순간 조용히 닫고 그대로 다음 선을 긋는다.
    if (this.handDimItem) this.closeHandDim();
    this.handTouches.add(e.pointerId);
    if (this.handTouches.size > 1) {
      // 두 손가락 = 확대·이동 — 그리기를 접고 카메라(OrbitControls)에 맡긴다.
      this.handDown = null;
      this.clearHandPreview();
      return;
    }
    if (this.handTap && this.handTap.point) {
      // 두 점 찍기의 둘째 점 — 찍어 둔 시작점에서 잰다.
      this.handAnchor = { ...this.handTap.point };
      this.handContinued = true;
    } else {
      // 기존 배관이 손끝 가까이 있으면 그 위 점(끝·몸통, 높이 그대로)에서 이어 긋는다.
      // 높이 떠 있는 AI 배관은 그 아래 바닥을 눌렀을 때 화면 거리가 멀어 스냅되지 않도록,
      // 바닥 점을 구하기 전에 먼저 배관 위 점을 찾는다.
      const near = this.nearestPipeSnap(e, HAND_SNAP_PX);
      const p = near ? null : this.handGroundPoint(e);
      if (near) {
        this.handAnchor = { x: near.x, y: near.y, z: near.z };
        this.handDirV = near.dir ? { ...near.dir } : null;
        this.handContinued = true;
        // 스냅한 점이 배관 몸통이면 그 자리에 티 분기가 생긴다 — 짧게 알려 준다.
        if (near.kind === 'body' && this.lastPointerType === 'touch') {
          this.toast(`배관 몸통 ${near.y.toFixed(2)}m 높이에 붙였습니다.`);
        }
        // 스냅한 자리가 이미 있는 배관·부속·노즐이면 **그 관경을 그대로 이어받는다**.
        // (v74 — 예전에는 노즐·플랜지만 이어받고 배관 끝·엘보·티·밸브는 무시해서,
        //  100A 배관 끝에서 이어 그리면 기본값 50A로 가늘어졌다. 2026-11-26 `32083` 캡처)
        if (near.bore && BORES[near.bore]) {
          this.setCmdBore(near.bore, true);
          const nm = near.kind === 'flange'
            ? `${near.equipName || '부속'} 플랜지 면`
            : near.kind === 'nozzle'
              ? `${near.equipName || '장비'} ${NOZZLE_LABELS[near.nozzleDir] || ''} 노즐`
              : near.kind === 'port'
                ? `${near.equipName || '부속'} 접합면`
                : `${near.label || '배관'} ${near.kind === 'body' ? '몸통' : '끝'}`;
          this.toast(`${nm} ${near.bore} · 단면 높이 ${near.y.toFixed(2)}m에서 이어 그립니다.`);
        }
        this.setCmdCursor(this.handAnchor, true);
      } else if (p) {
        this.handAnchor = { x: r3(p.x), y: Math.max(0, r3(p.y)), z: r3(p.z) };
        this.handDirV = null;
        this.handContinued = false;
      } else {
        return;
      }
    }
    this.handDown = { id: e.pointerId, x: e.clientX, y: e.clientY, moved: false };
    try { this.renderer.domElement.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
    this.showHandAnchor();
  }

  // 3D 도면을 가리고 있는 창(모바일 도구 서랍·속성 창)을 닫는다. 닫았으면 true.
  closeCoveringPanel() {
    const drawer = $('#drawer');
    if (drawer && drawer.classList.contains('open')) {
      this.setDrawerOpen(false);
      return true;
    }
    const props = $('#props');
    if (props && !props.hidden) {
      this.clearSelection();
      return true;
    }
    return false;
  }

  handPointerMove(e) {
    if (!this.handMode) return;
    const d = this.handDown;
    if (!d || e.pointerId !== d.id) return;
    if (!d.moved && Math.hypot(e.clientX - d.x, e.clientY - d.y) > 6) d.moved = true;
    if (d.moved) this.updateHandPreview(e.clientX, e.clientY);
  }

  handPointerUp(e) {
    this.handTouches.delete(e.pointerId);
    if (!this.handMode) return;
    const d = this.handDown;
    if (!d || e.pointerId !== d.id) return;
    this.handDown = null;
    try { this.renderer.domElement.releasePointerCapture(e.pointerId); } catch (err) { /* ignore */ }
    if (d.moved) {
      // 자석에 붙어 있으면 그 자리까지 바로 연결한다.
      if (this.handSnap) { this.commitHandSnap(); return; }
      // 끌어서 그리기 — 손을 뗀 자리에서 확정한다.
      const m = this.handMeasure(e.clientX, e.clientY);
      if (!m || !m.pick) {
        this.clearHandPreview();
        this.toast('방향을 잡지 못했습니다. 조금 더 길게 끌어 주세요.', { type: 'err' });
        return;
      }
      this.commitHand(m.pick, m.mm);
      return;
    }
    // 두 점 찍기
    if (this.handTap && this.handTap.point) {
      const m = this.handMeasure(e.clientX, e.clientY);
      if (m && m.pick) {
        this.commitHand(m.pick, m.mm);
        return;
      }
      this.clearHandPreview();
      this.toast('끝점을 시작점에서 조금 더 멀리 찍어 주세요.', { type: 'err' });
      return;
    }
    if (!this.handAnchor) return;
    this.handTap = { point: { ...this.handAnchor } };
    this.clearHandPreview();
    this.showHandAnchor();
    this.toast('시작점을 찍었습니다. 끝점을 누르거나, 여기서 끌어 그리세요.');
  }

  handPointerCancel(e) {
    this.handTouches.delete(e.pointerId);
    if (this.handDown && e.pointerId === this.handDown.id) this.handDown = null;
    this.clearHandPreview();
  }

  // 잰 구간을 실제 배관으로 만든다 — 관경·재질·연결방식은 지금 커서 설정을 그대로 쓰고,
  // 방향이 꺾이면 execOps가 기존 배관 끝을 당기고 그 자리에 엘보를 앉힌다.
  commitHand(pick, mm) {
    const a = this.handAnchor;
    if (!a || !pick) return null;
    const meters = Math.max(HAND_MIN_MM, Math.round(mm / HAND_STEP_MM) * HAND_STEP_MM) / 1000;
    this.handTap = null;
    this.clearHandPreview();
    this.setCmdCursor({ x: a.x, y: Math.max(0, a.y), z: a.z }, true);
    // 새로 시작한 자리면 직전 방향을 지워, 엉뚱한 엘보가 붙지 않게 한다.
    this.lastDirV = this.handContinued && this.handDirV ? { ...this.handDirV } : null;
    // 축이든 45° 대각선이든 고른 방향 벡터를 그대로 넘긴다 (execOps가 3D 방향으로 받는다).
    const dirV = pick.v
      ? { x: pick.v.x, y: pick.v.y, z: pick.v.z }
      : { x: pick.axis === 'x' ? pick.sign : 0, y: pick.axis === 'y' ? pick.sign : 0, z: pick.axis === 'z' ? pick.sign : 0 };
    const res = this.execOps([{ op: 'seg', dir: dirV, meters, world: true }], { source: 'hand' });
    if (res && res.cursor) {
      this.handAnchor = { ...res.cursor };
      this.handContinued = true;
      this.handDirV = dirV;
    } else {
      this.handContinued = false;
      this.handDirV = null;
    }
    this.showHandAnchor();
    // 그은 직후 — 바로 그 배관 위에 치수(mm) 창을 띄워 숫자만 고쳐 바로 넣을 수 있게 한다.
    if (res && res.cursor) this.openHandDimAfterCommit();
    return res;
  }

  // ── 방금 그은 구간의 치수 창 ────────────────────────────
  openHandDimAfterCommit() {
    const added = this.lastAdded;
    let pipe = added && added.kind === 'pipe' ? this.state.pipes.find((p) => p.id === added.id) : null;
    if (!pipe) pipe = this.state.pipes[this.state.pipes.length - 1];
    if (!pipe || !pipe.points || pipe.points.length < 2) return;
    const index = pipe.points.length - 1;
    const a = pipe.points[index - 1];
    const b = pipe.points[index];
    if (!a || !b) return;
    const mm = Math.round(Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z) * 1000);
    this.showHandDim({ pipeId: pipe.id, index }, mm);
  }

  showHandDim(item, mm) {
    const form = $('#handDim');
    const input = $('#handDimInput');
    if (!form || !input) return;
    this.handDimItem = item;
    this.invalidateOverlay();   // v143 — 숨길 치수 라벨·치수 창 위치를 바로 다시 계산
    input.value = String(mm);
    form.hidden = false;
    this.positionHandDim();
    // 마우스·팬으로 그렸을 때는 바로 숫자를 칠 수 있게 입력칸에 초점을 준다.
    // 터치에서는 키보드가 올라와 다음 선 긋기를 막으므로 초점을 주지 않는다 — 칸을 누르면 전체가 선택된다.
    if (this.lastPointerType && this.lastPointerType !== 'touch') {
      try { input.focus(); input.select(); } catch (e) { /* ignore */ }
    }
  }

  closeHandDim() {
    this.handDimItem = null;
    this.invalidateOverlay();   // v143 — 숨겼던 치수 라벨을 다시 보여 준다
    const form = $('#handDim');
    if (form) form.hidden = true;
  }

  // 치수 창을 그 구간 중점(살짝 위)에 붙인다 — 화면을 돌리거나 크기가 바뀌어도 따라간다.
  // 조이스틱·명령창·보기 바가 있는 쪽은 피해서 위/아래 중 빈 쪽에 붙는다.
  positionHandDim() {
    const form = $('#handDim');
    const it = this.handDimItem;
    if (!form || form.hidden || !it) return;
    const pipe = this.state.pipes.find((p) => p.id === it.pipeId);
    if (!pipe) { this.closeHandDim(); return; }
    const a = pipe.points[it.index - 1];
    const b = pipe.points[it.index];
    if (!a || !b) { this.closeHandDim(); return; }
    const rect = this.renderer.domElement.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const s = this.projectToScreen({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, z: (a.z + b.z) / 2 }, rect);
    if (!s) return;
    const w = form.offsetWidth || 176;
    const h = form.offsetHeight || 36;
    // 지금 눈에 보이는 영역 — 휴대폰 키보드가 올라오면 visualViewport가 줄어든다.
    // 캔버스 로컬 좌표(치수 창이 놓이는 좌표계)로 환산해 그 안에만 앉힌다.
    const vv = window.visualViewport;
    const viewL = vv ? Math.max(0, vv.offsetLeft - rect.left) : 0;
    const viewT = vv ? Math.max(0, vv.offsetTop - rect.top) : 0;
    const viewR = vv ? Math.min(rect.width, vv.offsetLeft + vv.width - rect.left) : rect.width;
    const viewB = vv ? Math.min(rect.height, vv.offsetTop + vv.height - rect.top) : rect.height;
    const pad = 6;
    const x = Math.max(viewL + w / 2 + pad, Math.min(viewR - w / 2 - pad, s.x));
    const x0 = x - w / 2;
    const x1 = x + w / 2;
    // 조이스틱·명령창·보기 바·손 그리기 배지와 겹치는지 — 겹치는 자리는 피한다.
    const hits = (top) => ['#dirPad', '#cmdForm', '#viewbar', '#handBadge'].some((sel) => {
      const el = $(sel);
      if (!el || el.hidden) return false;
      const br = el.getBoundingClientRect();
      if (!br.width || !br.height) return false;
      const l = br.left - rect.left;
      const t = br.top - rect.top;
      return x0 < l + br.width && x1 > l && top < t + br.height && top + h > t;
    });
    const fits = (top) => top >= viewT + pad && top + h <= viewB - pad;
    const above = s.y - 14 - h;   // 배관 위 (상자 아래변이 배관에서 14px 위)
    const below = s.y + 24;       // 배관 아래
    let top = above;
    if (!fits(above) || hits(above)) {
      if (fits(below) && !hits(below)) top = below;
      else top = Math.max(viewT + pad, Math.min(viewB - h - pad, above));
    }
    form.style.left = `${Math.round(x)}px`;
    form.style.top = `${Math.round(top + h)}px`;   // CSS가 translate(-50%, -100%)라 아래변 기준
    form.classList.toggle('below', top === below);   // 배관 아래에 붙었으면 꼬리 방향을 뒤집는다
  }

  // 치수 창에 넣은 mm를 적용 — 배관 길이와 시작점(초록 마커)이 함께 움직인다.
  applyHandDim() {
    const it = this.handDimItem;
    const input = $('#handDimInput');
    if (!it || !input) { this.closeHandDim(); return; }
    const r = this.resizeSegment(it.pipeId, it.index, parseFloat(input.value));
    if (!r.ok) {
      this.toast(r.reason === 'range'
        ? '길이는 50 ~ 100000mm 사이 숫자로 넣어 주세요.'
        : '길이를 잴 수 없는 구간입니다.', { type: 'err' });
      return;
    }
    if (r.changed && r.end) {
      // 다음 선이 어긋나지 않게 시작점도 새 끝점으로 옮긴다.
      this.handAnchor = { x: r.end.x, y: r.end.y, z: r.end.z };
      this.handContinued = true;
      this.setCmdCursor(this.handAnchor, true);
      this.showHandAnchor();
    }
    this.closeHandDim();
    if (r.changed) this.toast(`치수 ${r.oldMm} → ${r.newMm}mm${r.fit ? ` · ${r.fit}` : ''}`);
  }

  // ── 씬 갱신 ──────────────────────────────────────────────
  rebuild() {
    this.refreshScene();
    this.renderProps();
    // 🎓 튜토리얼이 떠 있으면 지금 동작으로 단계가 ✓ 로 바뀌었는지 바로 반영한다(700ms 대기 없이).
    if (this.tutOpen) { this.tutSig = null; this.renderTutorial(); }
  }

  // ── 배관 치수 라벨 ───────────────────────────────────────
  // 각 배관 구간 중점 옆에 "1000mm (50A)"를 3D 좌표 → 화면 투영으로 얹는다.
  // v139 — 3단계 치수 모드: 'selected'(기본) · 'all' · 'off'.
  //  · 'selected' — **고른 배관만** 치수를 보여 준다. 아무것도 고르지 않았거나 선택을 비우면
  //    라벨이 0개라 화면을 가리지 않는다(사용자 2026-12-19 `#47989` "치수가 떠있어서 화면이 가린다" → 2번 선택).
  //    방금 그린 배관을 골라 둔 상태거나 손 그리기로 그리는 중이면 그 배관의 치수는 보인다.
  //  · 'all' — 예전처럼 모든 배관 치수.
  //  · 'off' — 3D 치수 라벨 완전히 끔.
  //  (2D 평면·P&ID의 치수선은 이 모드와 무관하게 `twoD.showDims`/`#twoDims`가 따로 다룬다.)
  setupDims() {
    this.dimLayer = $('#dimLayer');
    this.dimNodes = [];
    this.dimItems = [];
    this.dimV = new THREE.Vector3();
    this.dimMode = this.loadDimMode();   // 'selected' | 'all' | 'off'
    this.applyDimToggle();
    // v122 — 말풍선은 **보기 전용**이다: 탭 이벤트를 받지 않고(pointer-events:none) 3D 픽으로 통과한다.
    //  예전에는 라벨을 탭하면 '치수 수정' 창이 열려, 몰려 있는 배관을 터치할 때 자꾸 그 창만 떴다
    //  (사용자 선택: "말풍선은 보기만 하고, 치수 수정은 속성 창에서만 하기").
    //  치수 수정은 속성 창 맨 위의 입력칸(_dimQuickHtml)과 하단 직관 절단 목록에서 한다.
  }

  // 저장된 3D 치수 모드 — 새 키 `smilePiping3D.dimsMode`('selected'|'all'|'off')를 읽는다.
  //  · 저장 이력이 없거나 구버전 `smilePiping3D.dimsAll` 값이 'on'이었으면 새 기본값 'selected'.
  //  · 구버전에서 사용자가 명시적으로 'off'를 저장해 둔 경우만 그대로 존중한다.
  loadDimMode() {
    let saved = null;
    let legacy = null;
    try {
      saved = localStorage.getItem('smilePiping3D.dimsMode');
      legacy = localStorage.getItem('smilePiping3D.dimsAll');
    } catch (e) { /* ignore */ }
    if (saved === 'selected' || saved === 'all' || saved === 'off') return saved;
    if (legacy === 'off') return 'off';
    return 'selected';
  }

  // 📏 치수 버튼 — 선택 배관만 → 전체 → 끔 → 선택 배관만 순환.
  cycleDimMode() {
    const order = ['selected', 'all', 'off'];
    const i = order.indexOf(this.dimMode);
    this.setDimMode(order[(i + 1) % order.length]);
  }

  setDimMode(mode) {
    const order = ['selected', 'all', 'off'];
    this.dimMode = order.includes(mode) ? mode : 'selected';
    try { localStorage.setItem('smilePiping3D.dimsMode', this.dimMode); } catch (e) { /* ignore */ }
    this.applyDimToggle();
    this.refreshDims();
    this.toast(this.dimMode === 'all' ? '📏 전체 치수 표시'
      : this.dimMode === 'off' ? '📏 치수 끔' : '📏 선택 배관만 치수 표시');
  }

  applyDimToggle() {
    const btn = $('#btnDims');
    if (btn) {
      const on = this.dimMode !== 'off';
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.dataset.dimMode = this.dimMode;
      btn.title = this.dimMode === 'all'
        ? '📏 전체 치수 표시 — 누르면 치수 끔'
        : this.dimMode === 'off'
          ? '📏 치수 꺼짐 — 누르면 선택한 배관만 표시'
          : '📏 선택한 배관만 치수 표시 — 누르면 전체 치수 표시';
    }
    // 치수 레이어는 언제나 살아 있다 (모드를 바꾸면 라벨을 다시 그린다).
    if (this.dimLayer) this.dimLayer.hidden = false;
  }

  // 'selected' 모드에서 지금 치수를 보여 줄 배관 — 고른 배관(주 선택 + ☑️ 여러 개 선택)만.
  //  · 아무것도 고르지 않았으면 빈 집합 → 라벨 0개(화면을 가리지 않는다).
  //  · 손 그리기로 새 배관을 그리는 중에는 방금 그린 배관(lastAdded)의 치수를 이어 보여 준다.
  //  (구버전 '선택 없음 → 방금 그린 배관 → 마지막 배관' 폴백은 없앴다 — 그 라벨이 화면을 가렸다.)
  dimsFocusPipeIds() {
    const ids = new Set();
    const has = (id) => !!id && this.state.pipes.some((p) => p.id === id);
    (this.selectionList() || []).forEach((sel) => {
      if (sel && sel.kind === 'pipe' && has(sel.id)) ids.add(sel.id);
    });
    if (!ids.size && this.handMode && this.lastAdded && this.lastAdded.kind === 'pipe' && has(this.lastAdded.id)) {
      ids.add(this.lastAdded.id);
    }
    return ids;
  }

  refreshDims() {
    this.markDirty();               // v142 — 치수 라벨이 바뀌면 잠든 3D 루프를 깨운다
    this.invalidateOverlay();       // v143 — 치수 항목·문구가 바뀌었으니 라벨 겹침을 다시 계산
    const all = buildDimItems(this.state);
    const mode = this.dimMode || 'selected';
    // v121 — 집중 보기 중에는 보이는 구간의 치수만 단다 (숨긴 배관·구간의 라벨이 허공에 뜨지 않게)
    const vis = (it) => {
      const f = this.focusView;
      if (!f) return true;
      const k = `p:${it.pipeId}:${Math.max(0, it.index - 1)}`;
      return f.base.has(k) || f.extra.has(k);
    };
    // v139 — 모드별로 보여 줄 구간: 전체 / 끔(0개) / 고른 배관만.
    let keep;
    if (mode === 'all') keep = () => true;
    else if (mode === 'off') keep = () => false;
    else {
      const focus = this.dimsFocusPipeIds();
      keep = (it) => focus.has(it.pipeId);
    }
    this.dimItems = all.filter(keep).filter(vis);
    this.dimOrder = null; // 라벨 배치 순서(긴 구간 우선)를 다시 계산한다.
    if (!this.dimItems.length) {
      this.clearDimNodes();
      return;
    }
    while (this.dimNodes.length > this.dimItems.length) {
      const n = this.dimNodes.pop();
      n.remove();
    }
    while (this.dimNodes.length < this.dimItems.length) {
      const el = document.createElement('span');
      el.className = 'dim-label';
      this.dimLayer.appendChild(el);
      this.dimNodes.push(el);
    }
    this.dimItems.forEach((it, i) => {
      const el = this.dimNodes[i];
      el.textContent = it.text;
      el.dataset.key = it.key;
      el.title = '';                       // v122 — 보기 전용(누를 수 없다)
    });
    // v143 — 치수 추가·삭제·모드 변경은 겹침 캐시를 무시하고 곧바로 다시 배치한다.
    this.updateDims(true);
  }

  clearDimNodes() {
    this.dimNodes.forEach((n) => n.remove());
    this.dimNodes = [];
    this._dimPrev = null;
  }

  // v139 — 치수 라벨의 원근 배율: 카메라가 멀어지면 같이 작아진다.
  //  기준 거리 5m에서 1.0 · 가까우면 최대 1.1 · 아주 멀어도 최소 0.42(읽을 수 있게).
  //  (v142 — 말풍선은 memoScaleAt 으로 분리: 치수 라벨 가독성은 그대로 두고 말풍선만 더 줄인다)
  labelScaleAt(x, y, z) {
    const c = this.camera.position;
    const d = Math.hypot(x - c.x, y - c.y, z - c.z);
    return Math.min(1.1, Math.max(0.42, 5 / Math.max(d, 0.5)));
  }

  // v142 — 3D 말풍선 원근 배율 (`#48854`) — "축소하면 말풍선은 커지고 배관만 작아져"
  //  · 치수 라벨(최소 0.42)과 달리 0.42 에서 멈추지 않고 배관과 함께 계속 줄어든다(최소 MEMO_MIN_SCALE).
  //  · 카메라–앵커 거리가 MEMO_HIDE_DIST 를 넘으면 아예 숨긴다(전체 조망을 가리지 않게).
  //    가까이 확대해 들어오면 그 자리 말풍선이 다시 나타난다.
  memoScaleAt(x, y, z) {
    const c = this.camera.position;
    const d = Math.hypot(x - c.x, y - c.y, z - c.z);
    return Math.min(1.1, Math.max(this.MEMO_MIN_SCALE || 0.22, 5 / Math.max(d, 0.5)));
  }

  // v143 — 치수 라벨 갱신 최적화:
  //  · 먼저 모든 라벨의 순수 투영 좌표를 재어 직전 갱신과 견준다(0.5px · 배율 0.01 이내면 같은 그림).
  //  · 바뀐 것이 없으면 겹침 재탐색(±4×±3칸 후보 정렬)과 style.transform 쓰기를 통째로 건너뛴다.
  //  · 치수 추가·삭제·모드 변경·손 치수 창 변경(force=true)은 캐시를 무시하고 즉시 다시 배치한다.
  updateDims(force) {
    if (!this.dimNodes.length || !this.dimLayer) return;
    const w = this.dimLayer.clientWidth || 1;
    const h = this.dimLayer.clientHeight || 1;
    const v = this.dimV;
    const nItems = this.dimItems.length;
    const prev = this._dimPrev || (this._dimPrev = { items: [], count: -1, w: 0, h: 0, hd: '' });
    const hdKey = this.handDimItem ? `${this.handDimItem.pipeId}:${this.handDimItem.index}` : '';
    let changed = !!force || prev.count !== nItems || prev.w !== w || prev.h !== h || prev.hd !== hdKey;
    if (!changed) {
      for (let i = 0; i < nItems; i += 1) {
        const it = this.dimItems[i];
        const p = prev.items[i];
        v.set(it.x, it.y, it.z).project(this.camera);
        const behind = v.z > 1;
        if (!p || p.behind !== behind) { changed = true; break; }
        const sx = ((v.x + 1) / 2) * w;
        const sy = ((1 - v.y) / 2) * h;
        const sc = this.labelScaleAt(it.x, it.y, it.z);
        if (Math.abs(sx - p.sx) > 0.5 || Math.abs(sy - p.sy) > 0.5 || Math.abs(sc - p.sc) > 0.01) {
          changed = true; break;
        }
      }
    }
    if (!changed) return;
    prev.count = nItems; prev.w = w; prev.h = h; prev.hd = hdKey;
    // 겹치면 읽기 어려우니 긴 구간부터 자리를 잡고, 이미 잡힌 라벨과 겹치는 것은 가까운 빈 자리로 비켜 놓는다.
    const cells = new Set();
    const cw = 34;
    const chh = 17;
    const perChar = w <= 880 ? 5.6 : 6.2;
    const order = this.dimOrder || (this.dimOrder = []);
    if (order.length !== this.dimItems.length) {
      order.length = 0;
      for (let i = 0; i < this.dimItems.length; i += 1) order.push(i);
      order.sort((a, b) => (this.dimItems[b].len || 0) - (this.dimItems[a].len || 0));
    }
    for (let n = 0; n < order.length; n += 1) {
      const i = order[n];
      const it = this.dimItems[i];
      const el = this.dimNodes[i];
      v.set(it.x, it.y, it.z).project(this.camera);
      const behind = v.z > 1;
      const sx = ((v.x + 1) / 2) * w;
      const sy = ((1 - v.y) / 2) * h;
      const sc = this.labelScaleAt(it.x, it.y, it.z);   // v139 — 줌아웃하면 치수 라벨도 같이 작아진다
      let p = prev.items[i];
      if (!p) p = prev.items[i] = { sx: 0, sy: 0, sc: 0, behind: false };
      p.sx = sx; p.sy = sy; p.sc = sc; p.behind = behind;
      // 방금 그은 구간의 치수 창이 떠 있으면 그 라벨은 숨긴다 — 같은 자리에 겹친다.
      const hd = this.handDimItem;
      if (hd && hd.pipeId === it.pipeId && hd.index === it.index) {
        if (el.style.display !== 'none') el.style.display = 'none';
        continue;
      }
      if (behind || v.x < -1.2 || v.x > 1.2 || v.y < -1.2 || v.y > 1.2) {
        if (el.style.display !== 'none') el.style.display = 'none';
        continue;
      }
      const bw = Math.max(40, el.textContent.length * perChar + 12);
      const bh = 16;
      // v141 — 자리가 겹치면 곧바로 숨기지 않고 가까운 빈 자리로 살짝 비켜 놓는다.
      //  등각(iso) 시점에서 1,000·500 처럼 이어지는 두 구간의 라벨이 화면에서 겹쳐
      //  짧은 구간(500) 라벨이 통째로 사라지던 문제(뮤즈 v140 재검증).
      const boxAt = (qx, qy) => {
        const c0 = Math.round((qx - bw / 2) / cw);
        const c1 = Math.round((qx + bw / 2) / cw);
        const r0 = Math.round((qy - bh / 2) / chh);
        const r1 = Math.round((qy + bh / 2) / chh);
        for (let cx = c0; cx <= c1; cx += 1) {
          for (let ry = r0; ry <= r1; ry += 1) {
            if (cells.has(cx + ':' + ry)) return null;
          }
        }
        return { c0, c1, r0, r1 };
      };
      let px = sx;
      let py = sy;
      let box = boxAt(px, py);
      if (!box) {
        const cands = [];
        for (let dr = -3; dr <= 3; dr += 1) {
          for (let dc = -4; dc <= 4; dc += 1) {
            if (!dc && !dr) continue;
            const dx = dc * cw;
            const dy = dr * chh;
            cands.push({ dx, dy, d: dx * dx + dy * dy });
          }
        }
        cands.sort((a, b) => a.d - b.d);
        for (let k = 0; k < cands.length; k += 1) {
          const nx = sx + cands[k].dx;
          const ny = sy + cands[k].dy;
          if (nx < bw / 2 || nx > w - bw / 2 || ny < bh / 2 || ny > h - bh / 2) continue;
          const bx = boxAt(nx, ny);
          if (bx) { px = nx; py = ny; box = bx; break; }
        }
      }
      if (!box) {
        if (el.style.display !== 'none') el.style.display = 'none';
        continue;
      }
      for (let cx = box.c0; cx <= box.c1; cx += 1) {
        for (let ry = box.r0; ry <= box.r1; ry += 1) cells.add(cx + ':' + ry);
      }
      if (el.style.display === 'none') el.style.display = '';
      const tr = `translate(-50%, -50%) translate(${px.toFixed(1)}px, ${py.toFixed(1)}px) scale(${sc.toFixed(2)})`;
      if (el.style.transform !== tr) el.style.transform = tr;   // v143 — 같은 문자열이면 style 쓰기 생략
    }
  }

  // ── (v122) 예전 '치수 라벨 탭 → 길이(mm)' 창 ─────────────────────
  //  이제 3D 치수 말풍선은 **보기 전용**(터치 통과)이라 이 창은 열리지 않는다.
  //  치수 수정은 속성 창 맨 위 `dimQuickHtml()` 입력칸과 하단 직관 절단 목록에서 한다.
  //  (다른 곳에서 부르지 않지만, 되살릴 때를 위해 로직은 남겨 둔다)
  openDimEditor(item) {
    const pipe = this.state.pipes.find((p) => p.id === item.pipeId);
    if (!pipe || !pipe.points[item.index] || !pipe.points[item.index - 1]) return;
    const a = pipe.points[item.index - 1];
    const b = pipe.points[item.index];
    const mm = Math.round(Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z) * 1000);
    this.openModal({
      title: '치수 수정',
      body: `
        <p class="hint">${esc(pipe.name)} · ${item.index}번째 구간 · ${esc(pipe.bore)}</p>
        <label class="field">길이(mm)
          <input type="number" id="dimMm" step="10" min="50" inputmode="numeric" value="${mm}">
        </label>
        <p class="hint">숫자를 바꾸면 그 구간 끝과 뒤로 이어진 배관·장비도 함께 움직입니다.</p>`,
      actions: [
        { label: '적용', cls: 'accent', keep: true, onClick: () => this.applyDimLength(item) },
        { label: '닫기' },
      ],
    });
    const input = $('#dimMm');
    if (input) {
      input.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter') { ev.preventDefault(); this.applyDimLength(item); }
      });
      input.focus();
      input.select();
    }
  }

  applyDimLength(item) {
    const input = $('#dimMm');
    if (!input) return;
    const r = this.resizeSegment(item.pipeId, item.index, parseFloat(input.value));
    if (!r.ok) {
      this.toast(r.reason === 'range'
        ? '길이는 50 ~ 100000mm 사이 숫자로 넣어 주세요.'
        : '길이를 잴 수 없는 구간입니다.', { type: 'err' });
      if (r.reason === 'range') input.focus();
      return;
    }
    this.closeModal();
    if (r.changed) this.toast(`치수 수정 · ${r.oldMm} → ${r.newMm}mm${r.fit ? ` · ${r.fit}` : ''}`);
  }

  // 배관 한 구간의 길이(mm)를 바꿈다 — 그 구간 끝과 뒤로 이어진 배관·장비까지 연쇄로 함께 옮긴다.
  // 치수 라벨 수정 창과 손 그리기 치수 창이 같이 쓴다.
  // 돌려주는 값: { ok, changed, oldMm, newMm, end } — end는 구간 끝(꼭짓점)의 새 좌표.
  resizeSegment(pipeId, index, mm) {
    const pipe = this.state.pipes.find((p) => p.id === pipeId);
    if (!pipe) return { ok: false, reason: 'no-pipe' };
    const i = Number(index);
    const a = pipe.points[i - 1];
    const b = pipe.points[i];
    if (!a || !b) return { ok: false, reason: 'no-seg' };
    if (!Number.isFinite(mm) || mm < 50 || mm > 100000) return { ok: false, reason: 'range' };
    const vx = b.x - a.x, vy = b.y - a.y, vz = b.z - a.z;
    const len = Math.hypot(vx, vy, vz);
    if (len < 1e-4) return { ok: false, reason: 'zero' };
    const oldMm = Math.round(len * 1000);
    const u0 = { x: vx / len, y: vy / len, z: vz / len };
    // ✨ 3축 정렬 — 새 끝점이 다른 배관 끝·엘보 중심·노즐과 길이 방향으로 30mm 안이면
    // 그 자표에 딱 맞는 길이로 바꾸고 점선·`정렬` 배지를 띄운다 (v76 사용자: "길이 맞추기가 되는지 알기 어렵다").
    const snapL = this.alignSnapLength(a, u0, mm, new Set([pipe.id]));
    const mmUse = snapL ? snapL.mm : mm;
    const newMm = Math.round(mmUse);
    const delta = mmUse / 1000 - len;
    if (Math.abs(delta) < 0.0005) {
      // 이미 같은 길이 — 맞물린 자리만 빨리 보여 주고 끝낸다.
      if (snapL) { this.showAlign3D(snapL.p, snapL.probe); this.autoHideAlign3D(2000); }
      return { ok: true, changed: false, oldMm, newMm, end: { x: b.x, y: b.y, z: b.z } };
    }
    const u = u0;

    this.pushUndo(`치수 수정 ${oldMm}→${newMm}mm`);
    // 옮겨야 할 것들의 '원래 좌표 → 새 좌표' 쌍. 이어진 배관·부속은 여기 붙여 연쇄로 따라 옮긴다.
    const step = (p) => ({ x: r3(p.x + u.x * delta), y: Math.max(0, r3(p.y + u.y * delta)), z: r3(p.z + u.z * delta) });
    const pairOf = (p) => ({ from: { x: p.x, y: p.y, z: p.z }, to: step(p) });
    const pairs = pipe.points.slice(i).map(pairOf);
    for (let j = i; j < pipe.points.length; j += 1) pipe.points[j] = step(pipe.points[j]);

    // 이 자리에서 이어지는 다른 배관은 통째로 옮기고, 그 자리에 앉은 부속도 같이 옮긴다.
    // 엘보는 접합면(관경에 따라 50A 0.107m ~ 200A 0.38m)만큼 떨어져 앉으므로 그만큼을 같은 자리로 본다.
    const TOL = Math.max(0.13, Math.round(elbowDims('elbow', pipe.bore).face * 1250) / 1000);
    const near = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z) < TOL;
    const movedPipes = new Set([pipe.id]);
    const movedEq = new Set();
    for (let k = 0; k < pairs.length && k < 400; k += 1) {
      const pr = pairs[k];
      const dx = pr.to.x - pr.from.x;
      const dy = pr.to.y - pr.from.y;
      const dz = pr.to.z - pr.from.z;
      if (!dx && !dy && !dz) continue;
      this.state.pipes.forEach((q) => {
        if (movedPipes.has(q.id)) return;
        if (!q.points.some((p) => near(p, pr.from))) return;
        movedPipes.add(q.id);
        q.points.forEach((p) => {
          const to = { x: r3(p.x + dx), y: Math.max(0, r3(p.y + dy)), z: r3(p.z + dz) };
          pairs.push({ from: { x: p.x, y: p.y, z: p.z }, to });
          p.x = to.x; p.y = to.y; p.z = to.z;
        });
      });
      this.state.equipment.forEach((e) => {
        if (movedEq.has(e.id) || !near(e, pr.from)) return;
        movedEq.add(e.id);
        const to = { x: r3(e.x + dx), y: Math.max(0, r3(e.y + dy)), z: r3(e.z + dz) };
        pairs.push({ from: { x: e.x, y: e.y, z: e.z }, to });
        e.x = to.x; e.y = to.y; e.z = to.z;
      });
    }

    // v72 — 끝점이 탱크 벽면 가까이 오면 그 높이·자리에 노즐을 맞춘다.
    const fit = this.autoFitTankNozzle(pipe, i);
    this.rebuild();
    if (snapL) {
      this.showAlign3D(snapL.p, snapL.probe);
      this.autoHideAlign3D(2000);
    }
    const end = pipe.points[i];
    return {
      ok: true, changed: true, oldMm, newMm,
      fit: fit ? fit.text : null,
      end: end ? { x: end.x, y: end.y, z: end.z } : null,
    };
  }

  refreshScene() {
    if (this.root) this.scene.remove(this.root);
    this.root = buildScene(this.state);
    this.scene.add(this.root);
    // v138 — CAD 보기 모드: 외곽선(EdgesGeometry)을 입히고 금속 반사(환경맵)를 줄여 매트하고 선명하게.
    // 끄면(다크) 반사를 원래값(1.0)으로 되돌리고 외곽선 없이 예전 그대로 둔다.
    if (this.cadView) {
      this.root.traverse((o) => {
        if (o.isMesh && o.material && 'envMapIntensity' in o.material) o.material.envMapIntensity = 0.55;
      });
      this.addCadEdges(this.root);
    } else {
      this.root.traverse((o) => {
        if (o.isMesh && o.material && 'envMapIntensity' in o.material) o.material.envMapIntensity = 1.0;
      });
    }
    this._pickBoxes = null;      // v115 — 회전 중심 붙임용 경계 상자 캐시 무효
    this.markShadowDirty();      // v143 — 배관·장비·바닥 구조가 바뀌었으니 그림자 맵도 한 번 다시 그린다
    this.invalidateOverlay();    // v143 — 씬이 바뀌면 라벨·커서 겹침 레이어를 다시 계산
    this.applyFocusView();       // v121 — 집중 보기(숨김) 상태를 새 장면에 반영
    this.applyPlan();
    this.refreshHighlight();
    this.renderLists();
    this.updateStats();
    this.refreshDims();
    this.refreshMemos();
    if (this.twoD) this.twoD.schedule();
    this.scheduleSave();
    this.markDirty();               // v142 — 장면이 바뀌면 잠든 3D 루프를 깨운다
  }

  applyPlan() {
    const p = this.state.floorPlan;
    if (!p.src) {
      this.planMesh.visible = false;
      return;
    }
    if (this.planSrc !== p.src) {
      this.planSrc = p.src;
      const tex = new THREE.TextureLoader().load(p.src);
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.anisotropy = Math.min(8, this.renderer.capabilities.getMaxAnisotropy());
      this.planTexture = tex;
      this.planMesh.material.map = tex;
      this.planMesh.material.needsUpdate = true;
      this.markDirty();             // v142 — 바닥 도면 이미지가 다 불어와도 한 번 더 그린다
    }
    const w = p.width;
    const h = w / (p.aspect || 1);
    this.planMesh.scale.set(w, h, 1);
    this.planMesh.position.set(p.x, 0.008, p.z);
    this.planMesh.rotation.set(-Math.PI / 2, 0, THREE.MathUtils.degToRad(p.rot));
    this.planMesh.material.opacity = p.opacity;
    this.planMesh.visible = !!p.visible;
  }

  // 보이는 메시만으로 경계 상자 — 집중 보기로 일부 구간이 숨은 배관의 강조 상자가 숨은 부분까지
  // 감싸지 않게 한다 (v121). 보이지 않는 자식은 내려가지 않는다.
  visibleBox(obj) {
    const box = new THREE.Box3();
    if (!obj) return box;
    const visit = (o) => {
      if (!o || o.visible === false) return;
      if (o.isMesh && o.geometry) {
        const geo = o.geometry;
        if (!geo.boundingBox) geo.computeBoundingBox();
        if (geo.boundingBox) box.union(geo.boundingBox.clone().applyMatrix4(o.matrixWorld));
      }
      const ch = o.children || [];
      for (let i = 0; i < ch.length; i += 1) visit(ch[i]);
    };
    visit(obj);
    return box;
  }

  refreshHighlight() {
    this.markDirty();               // v142 — 선택 강조 상자 변경 → 잠든 3D 루프를 깨운다
    this.invalidateOverlay();       // v143 — 선택·집중 보기가 바뀌면 라벨 표시도 다시 계산
    // 고른 것마다 주황 상자 하나 — 여러 개를 골랐으면 모두 표시된다(v73).
    const vp = $('#viewport');
    if (vp) vp.classList.toggle('multi-select', !!this.multiMode);
    (this.helpers || []).forEach((h) => {
      this.scene.remove(h);
      h.geometry.dispose();
      h.material.dispose();
    });
    this.helpers = [];
    this.helper = null;
    if (!this.selection) { this.updateAxisGuides(); return; }
    if (this.root) this.root.updateMatrixWorld(true);
    const sels = this.selectionList();
    let lost = false;
    sels.forEach((sel) => {
      const obj = this.findObject(sel);
      if (!obj) {
        if (this.selection && sel.kind === this.selection.kind && sel.id === this.selection.id) lost = true;
        return;
      }
      // v121 — 보이는 부분만의 상자(집중 보기로 일부 구간이 숨은 배관은 그 구간만 감싼다)
      const box = this.visibleBox(obj);
      if (box.isEmpty()) return;
      const h = new THREE.Box3Helper(box, 0xf5a623);
      h.material.depthTest = false;
      h.material.transparent = true;
      h.material.opacity = 0.95;
      h.renderOrder = 999;
      this.scene.add(h);
      this.helpers.push(h);
      if (!this.helper) this.helper = h;
    });
    if (lost) { this.selection = null; this.multiSel = []; this.multiMode = false; }
    // 지워진 것이 함께 선택에 남아 있으면 정리한다.
    this.multiSel = (this.multiSel || []).filter((s) => !!this.specOf(s));
    // v146 — 선택이 바뀔 때마다 가상 연장선(±6m)과 일직선 강조 색을 다시 그린다.
    this.updateAxisGuides();
  }

  findObject(sel) {
    if (!this.root || !sel) return null;
    let found = null;
    this.root.traverse((o) => {
      if (found || !o.userData || !o.userData.pick) return;
      if (o.userData.pick.kind === sel.kind && o.userData.pick.id === sel.id) found = o;
    });
    return found;
  }

  getSelectedSpec() {
    if (!this.selection) return null;
    const list = this.selection.kind === 'pipe' ? this.state.pipes : this.state.equipment;
    return list.find((s) => s.id === this.selection.id) || null;
  }

  // ── 여러 개 선택 (v73) ──────────────────────────────────────────────────
  // 주 선택(this.selection) + 함께 고른 것(this.multiSel)을 한 목록으로 다룬다.
  // 목록의 첫째가 속성 창에 열리는 '주 선택'이고, 나머지는 함께 움직이는 것들이다.
  selectionList() {
    const out = [];
    const seen = new Set();
    const push = (sel) => {
      if (!sel) return;
      const k = `${sel.kind}:${sel.id}`;
      if (seen.has(k)) return;
      seen.add(k);
      out.push(sel);
    };
    push(this.selection);
    (this.multiSel || []).forEach(push);
    return out;
  }

  specOf(sel) {
    if (!sel) return null;
    const list = sel.kind === 'pipe' ? this.state.pipes : this.state.equipment;
    return list.find((s) => s.id === sel.id) || null;
  }

  // 지금 고른 것들의 {{ sel, spec }} — 이미 지워진 것은 조용히 뺀다.
  selectedSpecs() {
    return this.selectionList()
      .map((sel) => {
        const spec = this.specOf(sel);
        return spec ? { sel, spec } : null;
      })
      .filter(Boolean);
  }

  // 3D에서 톡 누를 때마다 그 자리를 선택에 더하거나 뺀다 (☑️ 여러 개 선택이 켜져 있을 때).
  toggleMulti(kind, id) {
    const key = `${kind}:${id}`;
    const extraIdx = (this.multiSel || []).findIndex((s) => `${s.kind}:${s.id}` === key);
    if (this.selection && `${this.selection.kind}:${this.selection.id}` === key) {
      // 주 선택을 다시 누르면 뺀다 — 남은 것 중 첫째가 새 주 선택이 된다.
      if (!this.multiSel.length) {
        this.multiMode = false;
        this.clearSelection();
        return;
      }
      this.selection = this.multiSel.shift();
    } else if (extraIdx >= 0) {
      this.multiSel.splice(extraIdx, 1);
    } else if (!this.selection) {
      this.selection = { kind, id };
      this.multiMode = true;
    } else {
      this.multiSel.push({ kind, id });
    }
    this.multiMode = this.selectionList().length > 1;
    this.refreshHighlight();
    this.ensureVisibleInFocus(kind, id);   // 집중 보기 중 숨겨진 것도 목록에서 골랐으면 보이게 (v121)
    this.refreshDims();                     // v139 — 고른 배관의 치수만 맞춰 다시 그린다
    this.renderProps();
    this.renderLists();
    const n = this.selectionList().length;
    const last = this.multiSel.length ? this.multiSel[this.multiSel.length - 1] : this.selection;
    const spec = this.specOf(last);
    this.toast(n > 1
      ? `☑️ ${n}개 선택${spec ? ' · ' + spec.name : ''} — 3D에서 톡톡 누르면 늘고 줄어듭니다`
      : `하나만 선택됨${spec ? ' · ' + spec.name : ''}`);
  }

  // 🔗 연결된 것 모두 — 고른 것에 접합면·노즐 끝·배관 끝(또는 배관 몸통)이 닿아 있는 것들을 줄줄이 함께 고른다.
  // 펌프에 붙은 밸브 + 배관 + 엘보 한 줄, 헤더 위에 인라인으로 앉은 밸브까지 한 번에 잡는다.
  linkAllConnected() {
    const seeds = this.selectedSpecs();
    if (!seeds.length) { this.toast('먼저 하나 고르세요.', { type: 'err' }); return; }
    // 접합 판정 — connNode·connTouch (v113 정밀 10mm, v121 집중 보기와 공용)
    const all = [
      ...this.state.equipment.map((s) => ({ kind: 'equipment', spec: s, node: this.connNode(s) })),
      ...this.state.pipes.map((s) => ({ kind: 'pipe', spec: s, node: this.connNode(s) })),
    ];
    const chosen = new Set(seeds.map(({ sel }) => `${sel.kind}:${sel.id}`));
    const LIMIT = 80;
    let grew = true;
    while (grew && chosen.size < LIMIT) {
      grew = false;
      const front = all.filter((x) => chosen.has(`${x.kind}:${x.spec.id}`));
      all.forEach((cand) => {
        const k = `${cand.kind}:${cand.spec.id}`;
        if (chosen.has(k) || chosen.size >= LIMIT) return;
        if (front.some((f) => this.connTouch(f.node, cand.node))) {
          chosen.add(k);
          grew = true;
        }
      });
    }
    const first = this.selection;
    const firstKey = first ? `${first.kind}:${first.id}` : null;
    this.multiSel = [...chosen]
      .filter((k) => k !== firstKey)
      .map((k) => {
        const cut = k.indexOf(':');
        return { kind: k.slice(0, cut), id: k.slice(cut + 1) };
      })
      .filter((s) => this.specOf(s));
    this.multiMode = this.selectionList().length > 1;
    this.refreshHighlight();
    this.refreshDims();                     // v139 — 고른 배관의 치수만 맞춰 다시 그린다
    this.renderProps();
    this.renderLists();
    const n = this.selectionList().length;
    this.toast(n > 1
      ? `🔗 연결된 것 ${n}개를 함께 골랐습니다 — [↔️ 같이 이동]으로 통째로 옮기세요`
      : '이어진 것이 더 없습니다 — 고른 것 하나만 선택돼 있습니다');
  }

  // ── 연결 판정 (v113 정밀 10mm) — linkAllConnected 와 집중 보기(v121)가 함께 쓴다 ──
  //  · 예전 TOL 0.2(200mm)는 **모든 점↔배관 몸통**까지 허용해, 200mm 안으로 스처 지나가는
  //    별개 계통까지 '연결'로 잡았다(2026-12-10 사용자 캡처 `34158` — 옆 배관까지 49개 선택).
  //  · 이제 ① 끝점(접합면·노즐 끝·배관 끝)끼리 10mm ② 끝점이 다른 배관 **몸통**에 닿는
  //    T 분기·정말 접속한 자리 10mm ③ 장비 몸통 중심도 10mm만 인정한다.
  //    배관 몸통 끼리 스처 지나가는 것(X자 교차)·중간점은 연결이 아니다.
  //  · v114 — 70mm는 50A 배관 외경(60.5mm)보다도 큰 거리였다. 끝을 20~40mm 앞에서
  //    멈춰 둔 '아직 연결 안 한 틈'까지 연결로 잡아, 별개 계통 57개가 통째로 선택됐다
  //    (2026-12-14 사용자 캡처 `#43142` — "연결 안돼있는데 또 연결된것 모두 선택하니까 다 선택되네").
  //    실제로 접속한 자리는 끝점 좌표가 0~2mm 안에 겹친다 — 10mm만 인정한다.
  //  · v121 — 집중 보기가 '배관 구간'마다 같은 판정을 쓰도록 connNode·segDist·connTouch 로 꺼내 두었다.
  connNode(spec) {
    if (Array.isArray(spec.points)) {
      const pts = spec.points.map((p) => ({ x: p.x, y: p.y, z: p.z }));
      const segs = [];
      for (let i = 1; i < pts.length; i += 1) segs.push([pts[i - 1], pts[i]]);
      return { joints: pts.length > 1 ? [pts[0], pts[pts.length - 1]] : pts, bodies: [], segs };
    }
    const joints = [];
    equipPorts(spec).forEach((n) => joints.push({ x: n.tip.x, y: n.tip.y, z: n.tip.z }));
    equipConnectFaces(spec).forEach((f) => joints.push({ x: f.tip.x, y: f.tip.y, z: f.tip.z }));
    const bodies = [{ x: Number(spec.x) || 0, y: Number(spec.y) || 0, z: Number(spec.z) || 0 }];
    return { joints, bodies, segs: [] };
  }

  segDist(a, b, p) {
    const vx = b.x - a.x;
    const vy = b.y - a.y;
    const vz = b.z - a.z;
    const L2 = vx * vx + vy * vy + vz * vz;
    let t = L2 ? ((p.x - a.x) * vx + (p.y - a.y) * vy + (p.z - a.z) * vz) / L2 : 0;
    t = Math.max(0, Math.min(1, t));
    return Math.hypot(p.x - (a.x + vx * t), p.y - (a.y + vy * t), p.z - (a.z + vz * t));
  }

  // 두 대상이 붙어 있는가 — 끝점↔끝점, 끝점↔배관 몸통, 장비 몸통↔끝점 (모두 방향 무관)
  connTouch(A, B) {
    const TOL_PT = 0.010;
    const TOL_SEG = 0.010;
    const TOL_BODY = 0.010;
    for (const a of A.joints) {
      for (const b of B.joints) if (Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z) <= TOL_PT) return true;
      for (const [s0, s1] of B.segs) if (this.segDist(s0, s1, a) <= TOL_SEG) return true;
    }
    for (const b of B.joints) {
      for (const [s0, s1] of A.segs) if (this.segDist(s0, s1, b) <= TOL_SEG) return true;
    }
    for (const a of A.bodies) {
      for (const b of B.joints) if (Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z) <= TOL_BODY) return true;
    }
    for (const b of B.bodies) {
      for (const a of A.joints) if (Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z) <= TOL_BODY) return true;
    }
    return false;
  }

  // ── 👁️ 집중 보기 (v121) — 배관 집중 보기 · 부분 수정 ────────────────────
  //  · isolate — 고른 것에 이어진 한 가닥만 남긴다 ([👁️ 이 배관만 보기])
  //  · near    — 고른 곳(탭한 구간·부속)에서 연결 그래프 ±N칸(기본 2칸)만 남긴다 ([🔍 주변만 보기])
  //  · picked  — ☑️ 여러 개 선택으로 고른 것들만 남긴다 ([👁️ 고른 것만 보기])
  //  보이는 단위는 장비 1개 = 1단위, 배관은 구간(점 i-1 → i)마다 1단위다.
  //  숨긴 것은 그리기(visible)와 레이캐스트·터치 픽 양쪽에서 빠진다. state·목록은 그대로 남는다.

  // 지금 장면의 모든 집중 보기 단위 — 배관 구간의 연결 판정도 connTouch 와 같은 10mm 규칙
  focusUnits() {
    const units = [];
    this.state.equipment.forEach((e) => {
      units.push({ key: `e:${e.id}`, kind: 'equipment', id: e.id, seg: null, spec: e, node: this.connNode(e) });
    });
    this.state.pipes.forEach((p) => {
      const pts = p.points || [];
      for (let s = 0; s < pts.length - 1; s += 1) {
        const A = { x: pts[s].x, y: pts[s].y, z: pts[s].z };
        const B = { x: pts[s + 1].x, y: pts[s + 1].y, z: pts[s + 1].z };
        units.push({
          key: `p:${p.id}:${s}`, kind: 'pipe', id: p.id, seg: s, spec: p,
          node: { joints: [A, B], bodies: [], segs: [[A, B]] },
        });
      }
    });
    return units;
  }

  // 단위끼리의 연결 그래프와 시드에서의 칸(hop) 거리
  //  반환: dist(단위키 → 칸), allMax(전체가 다 보이게 되는 칸 수 — 안 이어진 다른 라인까지 포함)
  focusGraph(units, seedKeys) {
    const adj = new Map();
    units.forEach((u) => adj.set(u.key, []));
    for (let i = 0; i < units.length; i += 1) {
      for (let j = i + 1; j < units.length; j += 1) {
        if (this.connTouch(units[i].node, units[j].node)) {
          adj.get(units[i].key).push(units[j].key);
          adj.get(units[j].key).push(units[i].key);
        }
      }
    }
    const dist = new Map();
    let frontier = [];
    seedKeys.forEach((k) => { if (adj.has(k) && !dist.has(k)) { dist.set(k, 0); frontier.push(k); } });
    let d = 0;
    while (frontier.length) {
      const next = [];
      frontier.forEach((k) => adj.get(k).forEach((nb) => {
        if (!dist.has(nb)) { dist.set(nb, d + 1); next.push(nb); }
      }));
      frontier = next;
      d += 1;
    }
    let maxDist = 0;
    dist.forEach((v) => { if (v > maxDist) maxDist = v; });
    const allMax = dist.size >= units.length ? maxDist : maxDist + 1;
    return { adj, dist, maxDist, allMax };
  }

  // 고른 것(주 선택 + 함께 선택)을 집중 보기 단위로 — 배관은 전체 구간,
  // 탭한 자리(selTap)가 있으면 그 자리에 가장 가까운 구간이 중심이 된다(긴 배관 부분 보기).
  focusSeedKeys(units, tapCenter) {
    const has = new Set(units.map((u) => u.key));
    const out = new Set();
    this.selectedSpecs().forEach(({ sel, spec }) => {
      if (sel.kind === 'equipment') { out.add(`e:${spec.id}`); return; }
      const pts = spec.points || [];
      const nSeg = Math.max(0, pts.length - 1);
      let center = -1;
      const tap = this.selTap;
      if (tapCenter && tap && tap.kind === 'pipe' && tap.id === spec.id && tap.point) {
        let bestD = Infinity;
        for (let s = 0; s < nSeg; s += 1) {
          const dd = this.segDist(pts[s], pts[s + 1], tap.point);
          if (dd < bestD) { bestD = dd; center = s; }
        }
      }
      if (center >= 0) { out.add(`p:${spec.id}:${center}`); return; }
      for (let s = 0; s < nSeg; s += 1) out.add(`p:${spec.id}:${s}`);
    });
    return [...out].filter((k) => has.has(k));
  }

  // 집중 보기 시작 — mode: 'isolate' | 'near' | 'picked'
  startFocusView(mode) {
    if (!this.selectedSpecs().length) { this.toast('먼저 수정할 배관·부속을 하나 고르세요.', { type: 'err' }); return; }
    const units = this.focusUnits();
    if (!units.length) return;
    const f = {
      mode,
      hops: mode === 'near' ? 2 : null,
      seeds: [], dist: null, allMax: 0,
      base: new Set(), extra: new Set(),
      known: new Set(), segCounts: new Map(),
    };
    if (mode === 'picked') {
      this.selectedSpecs().forEach(({ sel, spec }) => {
        if (sel.kind === 'equipment') { f.base.add(`e:${spec.id}`); return; }
        const nSeg = Math.max(0, (spec.points || []).length - 1);
        for (let s = 0; s < nSeg; s += 1) f.base.add(`p:${spec.id}:${s}`);
      });
    } else {
      const seeds = this.focusSeedKeys(units, mode === 'near');
      f.seeds = seeds;
      const g = this.focusGraph(units, seeds);
      f.dist = g.dist;
      f.allMax = g.allMax;
      if (mode === 'isolate') {
        g.dist.forEach((_, k) => f.base.add(k));
      } else {
        g.dist.forEach((d, k) => { if (d <= f.hops) f.base.add(k); });
        if (f.allMax <= f.hops) {
          // 주변 ±2칸 안에 이미 전부가 들어왔다 — 숨길 게 없으니 전체 보기 그대로 둔다
          this.focusView = null;
          this.applyFocusView();
          this.refreshFocusExtras();
          this.toast('주변에 숨길 다른 배관이 없습니다 — 전체가 보입니다.');
          return;
        }
      }
    }
    this.state.pipes.forEach((p) => {
      f.known.add(`pipe:${p.id}`);
      f.segCounts.set(p.id, Math.max(0, (p.points || []).length - 1));
    });
    this.state.equipment.forEach((e) => f.known.add(`equipment:${e.id}`));
    this.focusView = f;
    this.applyFocusView();
    this.refreshFocusExtras();
    const n = this.focusVisibleSpecCount();
    if (mode === 'isolate') this.toast(`👁️ 이어진 한 가닥만 보는 중 — ${n}개 (나머지 배관·부속은 숨김 · 큰 장비는 표시)`);
    else if (mode === 'near') this.toast(`🔍 주변 ±${f.hops}칸만 보는 중 — ${n}개 (위 배너에서 −1칸/+1칸)`);
    else this.toast(`👁️ 고른 것만 보는 중 — ${n}개`);
  }

  // 집중 보기로 바뀐 화면(강조 상자·치수 라벨·메모·2D)을 다시 그린다.
  refreshFocusExtras() {
    if (!this.focusView) return;
    this.refreshHighlight();
    this.refreshDims();
    this.refreshMemos();
    if (this.twoD) this.twoD.schedule();
  }

  // 집중 보기 중 항목이 하나도 안 보이면(목록에서 고른 경우 등) 보이게 더한다.
  ensureVisibleInFocus(kind, id) {
    const f = this.focusView;
    if (!f || !kind || !id) return;
    if (this.focusSpecVisible(kind, id)) return;
    if (kind === 'equipment') {
      if (!this.state.equipment.some((e) => e.id === id)) return;
      f.extra.add(`e:${id}`);
    } else {
      const p = this.state.pipes.find((q) => q.id === id);
      if (!p) return;
      const nSeg = Math.max(0, (p.points || []).length - 1);
      for (let s = 0; s < nSeg; s += 1) f.extra.add(`p:${id}:${s}`);
    }
    this.applyFocusView();
    this.refreshFocusExtras();
  }

  // v137 — 큰 장비(설비) — EQUIP_TYPES 의 cat==='equip' (펌프·열교환기·탱크·헤더·제어반 등).
  //  밸브·피팅·계기(cat valve·fitting·instr)는 소형 부속으로 본다.
  //  👁️ 이 배관만 보기(isolate) 중에도 큰 장비는 숨기지 않아 위치·노즐을 보며 배관을 이을 수 있다.
  isMajorEquipSpec(e) {
    if (!e) return false;
    const t = EQUIP_TYPES[e.type];
    return !!(t && t.cat === 'equip');
  }

  // 이 항목이 지금 보이는가 — 집중 보기가 아니면 늘 보인다. 배관은 한 구간이라도 보이면 true.
  focusSpecVisible(kind, id) {
    const f = this.focusView;
    if (!f) return true;
    const shown = (k) => f.base.has(k) || f.extra.has(k);
    if (kind === 'equipment') {
      if (shown(`e:${id}`)) return true;
      if (f.mode === 'isolate') {
        const e = (this.state.equipment || []).find((q) => q.id === id);
        if (this.isMajorEquipSpec(e)) return true;     // v137 — 큰 장비는 그대로 보인다
      }
      return false;
    }
    const p = this.state.pipes.find((q) => q.id === id);
    if (!p) return false;
    const nSeg = Math.max(0, (p.points || []).length - 1);
    for (let s = 0; s < nSeg; s += 1) if (shown(`p:${id}:${s}`)) return true;
    return false;
  }

  // 화면에 보이는 배관·장비 항목 수 — 배관은 한 구간이라도 보이면 1개로 센다
  focusVisibleSpecCount() {
    const f = this.focusView;
    if (!f) return this.state.equipment.length + this.state.pipes.length;
    const shown = (k) => f.base.has(k) || f.extra.has(k);
    const kept = (e) => f.mode === 'isolate' && this.isMajorEquipSpec(e);
    let n = 0;
    this.state.equipment.forEach((e) => { if (shown(`e:${e.id}`) || kept(e)) n += 1; });
    this.state.pipes.forEach((p) => {
      const nSeg = Math.max(0, (p.points || []).length - 1);
      for (let s = 0; s < nSeg; s += 1) if (shown(`p:${p.id}:${s}`)) { n += 1; break; }
    });
    return n;
  }

  // 보관 중인 집중 보기 단위를 3D 에 반영한다 — 3D 그리기(visible)와 픽(raycastVisible)이 같은 표시를 본다.
  //  · 없어진 단위는 거른다  · 새로 생긴 배관·장비·구간은 보이게 더한다(수정 중 갑자기 사라지지 않게)
  applyFocusView() {
    this.markDirty();               // v142 — 집중 보기로 보임/숨김 변경 → 잠든 3D 루프를 깨운다
    this.markShadowDirty();         // v143 — 숨긴 배관·장비는 그림자 맵에서도 빠져야 한다
    this.invalidateOverlay();
    const root = this.root;
    if (!root) return;
    const f = this.focusView;
    if (!f) {
      root.children.forEach((ch) => {
        ch.visible = true;
        ch.traverse((o) => { if (o !== ch) o.visible = true; });
      });
      this._pickBoxes = null;
      this.updateFocusBar();
      return;
    }
    const units = this.focusUnits();
    const valid = new Set(units.map((u) => u.key));
    [...f.base].forEach((k) => { if (!valid.has(k)) f.base.delete(k); });
    [...f.extra].forEach((k) => { if (!valid.has(k)) f.extra.delete(k); });
    const shown = (k) => f.base.has(k) || f.extra.has(k);
    const known = new Set();
    this.state.equipment.forEach((e) => {
      const sk = `equipment:${e.id}`;
      known.add(sk);
      if (!f.known.has(sk)) f.extra.add(`e:${e.id}`);
    });
    this.state.pipes.forEach((p) => {
      const sk = `pipe:${p.id}`;
      known.add(sk);
      const nSeg = Math.max(0, (p.points || []).length - 1);
      let vis = false;
      for (let s = 0; s < nSeg; s += 1) if (shown(`p:${p.id}:${s}`)) { vis = true; break; }
      if (!f.known.has(sk)) {
        for (let s = 0; s < nSeg; s += 1) f.extra.add(`p:${p.id}:${s}`);   // 새로 그린·들어온 배관
      } else if (vis) {
        const prev = f.segCounts.get(p.id);
        if (typeof prev === 'number' && nSeg > prev) {
          for (let s = prev; s < nSeg; s += 1) f.extra.add(`p:${p.id}:${s}`);   // 수정·분할로 늘어난 구간
        }
      }
    });
    f.known = known;
    f.segCounts = new Map();
    this.state.pipes.forEach((p) => f.segCounts.set(p.id, Math.max(0, (p.points || []).length - 1)));

    root.children.forEach((ch) => {
      const pick = ch.userData && ch.userData.pick;
      if (!pick) { ch.visible = true; return; }
      if (pick.kind === 'equipment') {
        // v137 — 👁️ 이 배관만 보기(isolate) 중에도 큰 장비(펌프·탱크·열교환기…)는 그대로 보이고 터치도 된다
        const e = (this.state.equipment || []).find((q) => q.id === pick.id);
        const v = shown(`e:${pick.id}`) || (f.mode === 'isolate' && this.isMajorEquipSpec(e));
        ch.visible = v;
        if (v) ch.traverse((o) => { if (o !== ch) o.visible = true; });
        return;
      }
      // 배관 — 구간(seg)마다 보이기/숨기기. 꼭짓점 구(segs)는 둘 중 하나라도 보이면 보인다.
      const pipe = this.state.pipes.find((p) => p.id === pick.id);
      const nSeg = pipe ? Math.max(1, (pipe.points || []).length - 1) : 1;
      const segVis = [];
      let any = false;
      for (let s = 0; s < nSeg; s += 1) { const v = shown(`p:${pick.id}:${s}`); segVis.push(v); if (v) any = true; }
      ch.visible = any;
      if (!any) return;
      ch.traverse((o) => {
        if (o === ch) return;
        if (typeof o.userData.seg === 'number') o.visible = !!segVis[o.userData.seg];
        else if (Array.isArray(o.userData.segs)) o.visible = o.userData.segs.some((s) => !!segVis[s]);
        else o.visible = true;
      });
    });
    this._pickBoxes = null;
    this.updateFocusBar();
  }

  updateFocusBar() {
    const bar = $('#focusBar');
    const f = this.focusView;
    const vp = $('#viewport');
    if (vp) vp.classList.toggle('focus-on', !!f);
    if (!bar) return;
    if (!f) { bar.hidden = true; return; }
    bar.hidden = false;
    const info = $('#focusInfo');
    if (info) {
      const tag = f.mode === 'near' ? `주변 ±${f.hops}칸`
        : (f.mode === 'isolate' ? '이어진 한 가닥' : '고른 것만');
      // v137 — 이 배관만 보기에서도 큰 장비를 남겨 두므로 배너에 알려 준다
      const kept = f.mode === 'isolate' && (this.state.equipment || []).some((e) => this.isMajorEquipSpec(e));
      info.textContent = `👁️ ${this.focusVisibleSpecCount()}개만 보는 중 · ${tag}${kept ? ' (장비 포함)' : ''}`;
    }
    const near = f.mode === 'near';
    const minus = $('#focusMinus');
    if (minus) { minus.hidden = !near; minus.disabled = near && f.hops <= 0; }
    const plus = $('#focusPlus');
    if (plus) plus.hidden = !near;
  }

  // 상단 배너의 [-1칸] [+1칸] — 보이는 범위를 한 칸 줄이거나 늘린다 (최소 0칸, 최대 전체)
  setFocusHops(delta) {
    const f = this.focusView;
    if (!f || f.mode !== 'near' || !f.dist) return;
    const next = Math.max(0, Math.min(f.allMax, (f.hops || 0) + delta));
    if (next >= f.allMax) { this.clearFocusView(); return; }
    if (next === f.hops) return;
    f.hops = next;
    f.base = new Set();
    f.dist.forEach((d, k) => { if (d <= next) f.base.add(k); });
    this.applyFocusView();
    this.refreshFocusExtras();
    this.toast(`🔍 주변 ±${f.hops}칸 — ${this.focusVisibleSpecCount()}개만 보는 중`);
  }

  // [전체 보기] — 숨겼던 배관·장비를 모두 다시 보이고 선택·터치 가능하게 되돌린다
  clearFocusView(quiet) {
    const had = !!this.focusView;
    this.focusView = null;
    this.applyFocusView();
    if (had) this.refreshFocusExtras();
    if (had && !quiet) this.toast('👁 전체 보기 — 숨겼던 배관·장비를 모두 보여 줍니다.');
  }

  select(kind, id, tapAt) {
    // v146 — 🎯 직선 맞춤 대상 선택 중에 다른 것을 고르면 그 모드를 끝낸다.
    if (this.pickAlignMode) {
      this.pickAlignMode = false;
      const pb = $('#pickBar');
      if (pb) pb.hidden = true;
    }
    if (this.pickAimId) { this.pickAimId = null; const pb = $('#pickBar'); if (pb) pb.hidden = true; }
    this.selection = { kind, id };
    this.multiSel = [];
    this.multiMode = false;
    // v122 — 새로 고르면 속성 창 맨 위 치수 입력은 그 배관의 **탭한 구간**으로 다시 잡는다
    if (this.dimQuickPipe !== id) { this.dimQuickPipe = id; this.dimQuickSeg = null; }
    // 3D에서 탭한 자리 — 집중 보기(주변만 보기)의 중심 구간을 정하는 데 쓴다 (v121)
    this.selTap = (tapAt && Number.isFinite(tapAt.x))
      ? { kind, id, point: { x: tapAt.x, y: tapAt.y, z: tapAt.z } } : null;
    if (this.twoD) this.twoD.schedule();
    this.focusAt = null;          // 새로 고른 것은 그 대상 기준으로 — 이전 노즐 자리를 버린다(v93)
    // 속성 창이 열리면 명령창 키보드는 내린다 — 모바일에서 키보드가 3D 시야를 가리지 않게.
    this.blurCmdInput();
    this.refreshHighlight();
    // 집중 보기 중에 숨겨진 것을 목록에서 골랐으면 보이게 더한다 (v121)
    this.ensureVisibleInFocus(kind, id);
    // ── 이어 그릴 자리를 먼저 잡는다 (v1.0.21) ─────────────────────────────
    //  예전에는 속성 창을 먼저 그렸다 — 그 안의 카메라 맞춤(focusSelectedInView)이
    //  아직 옮기기 전 커서를 보고 '배관 가운데'를 기준으로 잡아, 긴 배관의 끝점을 탭하면
    //  화면이 배관 한가운데로 튀었다(사용자 2026-12-09 "다시 끝점으로 옮겨가야 하는 번거로움").
    //  이제 커서를 먼저 끝점에 잡은 뒤 창을 그린다 → 카메라도 그 끝점을 기준으로 본다.
    const spec = this.getSelectedSpec();
    if (spec) {
      // 3D에서 탭한 자리에 가까운 **그 끝**을 이어 그릴 자리로 — 반대쪽 끝으로 잡히지 않게.
      if (Array.isArray(spec.points) && spec.points.length >= 2 && tapAt
        && Number.isFinite(tapAt.x)) {
        const p0 = spec.points[0];
        const p1 = spec.points[spec.points.length - 1];
        const d0 = Math.hypot(p0.x - tapAt.x, p0.y - tapAt.y, p0.z - tapAt.z);
        const d1 = Math.hypot(p1.x - tapAt.x, p1.y - tapAt.y, p1.z - tapAt.z);
        this.pipeEndPrefs = this.pipeEndPrefs || {};
        this.pipeEndPrefs[spec.id] = d0 <= d1 ? 'start' : 'end';
      }
      this.aimAt(spec);
    }
    this.renderProps();
    this.renderLists();
    this.refreshDims();      // 이 배관의 치수 라벨만 바로 보이게
    if (window.innerWidth <= 860) this.setDrawerOpen(false);
    // 3D 탭으로 연 창이면(창이 이미 열려 있던 경우 포함) 뒤따르는 고스트 클릭을 잠근다.
    if (this.fromCanvasTap) this.guardPropsFromGhostTap();
  }

  clearSelection() {
    if (this.pickAlignMode) {
      this.pickAlignMode = false;
      const pb = $('#pickBar');
      if (pb) pb.hidden = true;
    }
    if (this.pickAimId) { this.pickAimId = null; const pb = $('#pickBar'); if (pb) pb.hidden = true; }
    this.selection = null;
    this.multiSel = [];
    this.multiMode = false;
    this.selTap = null;
    if (this.twoD) this.twoD.schedule();
    this.focusKey = null;
    this.focusAt = null;
    this.moveDrag = false;
    this.moveDragState = null;
    if (this.renderer) {
      this.renderer.domElement.classList.remove('move-drag');
      const vp = $('#viewport');
      if (vp) vp.classList.remove('move-drag');
    }
    this.refreshHighlight();
    this.renderProps();
    this.renderLists();
    this.refreshDims();
  }

  // rot(도) → 그리기 방향. cmdRotFor()와 같은 규칙을 쓴다.
  headingFromRot(rot) {
    const r = ((Math.round(Number(rot) || 0) % 360) + 360) % 360;
    if (r === 90) return { axis: 'z', sign: 1 };
    if (r === 180) return { axis: 'x', sign: -1 };
    if (r === 270) return { axis: 'z', sign: -1 };
    return { axis: 'x', sign: 1 };
  }

  // 이어 그리기를 시작할 노즐 — 펌프는 토출(OUT) 먼저(없으면 흡입 IN),
  // 나머지 장비는 equipNozzles() 순서(위→아래→왼쪽→오른쪽)의 첫 번째 활성 노즐.
  // 노즐 없는 부속·장비면 null.
  equipAimNozzle(spec) {
    if (!spec) return null;
    // 엘보 — 두 다리 중 **열린 끝면(출구, spec.outDir)** 에 커서를 놓는다 (v94).
    //  예전에는 equipPorts에 엘보 면이 없어 equipExit가 엘보 중심(spec.x, spec.y+h, spec.z)을
    //  돌려줬다 — 노란 커서가 엘보 한가운데 찍히고 aimAt도 outDir를 읽지 않아
    //  이어 그린 배관이 엘보를 파고들었다(사용자 `32725`~`32731`).
    if (spec.type === 'elbow' || spec.type === 'elbow45') {
      const faces = equipConnectFaces(spec);
      if (!faces.length) return null;
      const outV = Array.isArray(spec.outDir) ? spec.outDir.map(Number) : null;
      if (outV && Math.hypot(outV[0] || 0, outV[1] || 0, outV[2] || 0) > 1e-6) {
        const l = Math.hypot(outV[0], outV[1], outV[2]) || 1;
        const u = { x: outV[0] / l, y: outV[1] / l, z: outV[2] / l };
        let pick = null;
        faces.forEach((f) => {
          const dot = f.axis.x * u.x + f.axis.y * u.y + f.axis.z * u.z;
          if (!pick || dot > pick.dot) pick = { f, dot };
        });
        if (pick && pick.dot > 0.5) return pick.f;
      }
      return faces.find((f) => f.nid === 'legB') || faces[0];
    }
    // 안전·감압밸브 — 위 캡이 아니라 **옆 토출 플랜지**에서 이어 그린다(v94).
    if (spec.type === 'safety_valve') {
      const faces = equipConnectFaces(spec);
      return faces.find((f) => f.nid === 'outlet') || faces[0] || null;
    }
    const list = equipPorts(spec);
    if (!list.length) return null;
    if (spec.type === 'pump' || spec.type === 'mpump') {
      return list.find((n) => n.dir === 'out') || list.find((n) => n.dir === 'in') || list[0];
    }
    // 티는 흐름이 나가는 쪽(직진 B)에서 이어 그린다 — 들어온 쪽(A)은 이미 배관이 물려 있다.
    if (spec.type === 'tee') return list.find((n) => n.nid === 'runB') || list[0];
    // 캡은 돔 꼭대기(faceB)가 새 배관·니쁠이 나가는 면이다 — 입구(faceA)는 이미 배관이 물려 있다.
    if (spec.type === 'cap') return list.find((n) => n.nid === 'faceB') || list[0];
    // 니쁠·레듀샤·유니온 — 물려 있지 않은 쪽(자유단)에서 이어 그린다(v100).
    //  캡 위 니쁠을 고르면 아래(입구, 캡 속)가 아니라 **위(출구)**로 커서가 간다.
    //  레듀샤는 나가는 쪽(faceB = bore2)이 기본이다.
    if (FACE_PORT_TYPES.has(spec.type)) {
      const mated = this.matePoint(spec);
      const mId = mated && mated.face ? mated.face.nid : null;
      const want = mId === 'faceA' ? 'faceB' : (mId === 'faceB' ? 'faceA' : 'faceB');
      return list.find((n) => n.nid === want) || list[0];
    }
    // 플랜지 접합면만 있는 부속(밸브·신축관·유량계·플랜지)은 흐름이 나가는 쪽(+유로 축) 면에서 이어 그린다.
    const seat = list.filter((n) => n.seat);
    if (seat.length) return seat.find((n) => n.nid === 'faceB') || seat[0];
    return list[0];
  }

  // 이어 그릴 관경 — 레듀샤는 나가는 쪽(bore2), 나머지 부속은 관경(bore1 → bore).
  // (v74 — 예전에는 spec.bore만 있는 밸브·엘보에서 관경을 못 찾아 기본 50A로 이어 그려졌다)
  aimBoreOf(spec) {
    if (!spec) return this.cmdBore;
    const pick = (...list) => list.find((b) => BORES[b]) || null;
    if (Array.isArray(spec.points)) return pick(spec.bore, spec.bore1) || this.cmdBore;
    if (spec.type === 'reducer') return pick(spec.bore2, spec.bore, spec.bore1) || this.cmdBore;
    return pick(spec.bore1, spec.bore, spec.bore2) || this.cmdBore;
  }

  // 지금 넣을 부속·배관의 관경 — ① 고른 배관·부속의 관경 ② 현재 명령 관경(cmdBore).
  // (v76 사용자: "티 뿐만 아니라 모든게 다 현재 그리고 있는 사이즈에 맞게 넣어줘야 해")
  //  예전에는 팔레트로 넣은 티·레듀샤가 늘 표 기본값 100A로 들어가, 80A 배관에 100A 티가 박혔다.
  inheritedBore(fallback) {
    const fb = BORES[fallback] ? fallback : (BORES[this.cmdBore] ? this.cmdBore : '100A');
    const spec = this.getSelectedSpec();
    if (spec) {
      if (Array.isArray(spec.points)) {
        if (BORES[spec.bore]) return spec.bore;
      } else {
        const pick = (...list) => list.find((b) => BORES[b]) || null;
        const b = spec.type === 'reducer'
          ? pick(spec.bore2, spec.bore, spec.bore1)
          : pick(spec.bore1, spec.bore, spec.bore2);
        if (b) return b;
      }
    }
    return fb;
  }

  // 노즐 하나를 이어 그리는 자리로 삼는다 — 커서를 끝(플랜지 면)에, 방향은 노즐이 뻗는 쪽으로,
  // 관경은 그 노즐 관경으로. nozContinue(📍 위/아래/…·IN/OUT)와 aimAt(선택·📍 여기서)이 함께 쓴다.
  aimAtNozzle(n) {
    if (!n) return null;
    this.pending = null;          // 골라 둔 조이스틱 방향을 놓는다 — 이 면의 축으로 이어 그린다(v94)
    // 노즐이 뻗는 바깥 방향을 그대로 이어 그리는 방향으로 삼는다(수직 노즐이면 위로).
    const ax = Math.abs(n.axis.y) > Math.max(Math.abs(n.axis.x), Math.abs(n.axis.z)) ? 'y'
      : (Math.abs(n.axis.x) >= Math.abs(n.axis.z) ? 'x' : 'z');
    const sgn = (ax === 'x' ? n.axis.x : ax === 'z' ? n.axis.z : n.axis.y) < 0 ? -1 : 1;
    this.cmdAxis = ax;
    this.cmdSign = sgn;
    this.cmdRot = this.cmdRotFor(ax, sgn);
    this.lastDirV = { x: n.axis.x, y: n.axis.y, z: n.axis.z };
    this.setCmdBore(n.bore, true);
    // 소켓(니쁠) 노즐에서 이어 그리면 연결 방식도 **단조(소켓/나사)** 로 이어받는다 (v94).
    // 예전에는 조이스틱이 '플랜지'로 남아 소켓 노즐에 플랜지형 볼밸브가 달렸다(사용자 `32735`).
    // 반대로 **플랜지 노즐**로 옮겨 오면 — 앞서 단조 부속에서 단조로 잠겨 있었더라도 — 기본
    // '선택안함(용접타입)'으로 되돌린다 (v118). 안 그러면 단조 밸브를 그린 뒤 다른 곳 노즐에
    // 이어 그리는 엘보·배관까지 소켓 보스(단조형)로 나온다(사용자 `44022`·`44036`
    // "다른 곳에 단조타입 밸브를 그리고 여기 엘보45도를 그리니까 단조타입으로 그려지네").
    if (n.conn === 'socket') {
      if (connOf({ conn: this.cmdConn }) !== 'forged') this.setCmdConn('forged', true);
    } else if (connOf({ conn: this.cmdConn }) === 'forged') {
      this.setCmdConn('none', true);
    }
    this.setCmdCursor({ x: n.tip.x, y: Math.max(0, n.tip.y), z: n.tip.z }, true);
    return n;
  }

  // 부속의 출구 — 인라인 부속은 배관이 이어지는 자리,
  // 노즐이 있는 장비(펌프·열교환기·헤더·탱크)는 실제 노즐 끝(플랜지 면), 나머지 설비는 윗면 중심.
  equipExit(spec) {
    const n = this.equipAimNozzle(spec);
    if (n) return { x: n.tip.x, y: Math.max(0, n.tip.y), z: n.tip.z };
    const len = INLINE_TYPES.has(spec.type) ? (spec.w || 0) : 0;
    if (!len) return { x: spec.x, y: r3((spec.y || 0) + (spec.h || 0)), z: spec.z };
    const d = Array.isArray(spec.dir) ? spec.dir : (spec.axis === 'y' ? [0, 1, 0] : null);
    const dl = d ? Math.hypot(d[0], d[1], d[2]) : 0;
    if (dl > 1e-6) {
      const half = len / 2;
      return {
        x: r3(spec.x + (d[0] / dl) * half),
        y: Math.max(0, r3((spec.y || 0) + (d[1] / dl) * half)),
        z: r3(spec.z + (d[2] / dl) * half),
      };
    }
    const h = this.headingFromRot(spec.rot);
    const d2 = len / 2;
    return {
      x: r3(spec.x + (h.axis === 'x' ? h.sign * d2 : 0)),
      y: Math.max(0, r3(spec.y || 0)),
      z: r3(spec.z + (h.axis === 'z' ? h.sign * d2 : 0)),
    };
  }

  // 선택한 것을 "이어 그릴 자리"로 삼는다 — 커서·방향·관경·재질까지.
  // end: 배관의 어느 끝에서 이어 그릴지('start' | 'end'). 없으면 열린 끝을 우선한다(v76).
  aimAt(spec, end) {
    if (!spec) return;
    // 이어 그릴 자리·방향을 여기서 정했으니 조이스틱에 골라 둔 방향은 놓는다 —
    //  남아 있으면 `500` 같은 숫자 명령이 그 방향으로 그려 엘보·토출 면에서 딴 데로 간다(v94).
    this.pending = null;
    // 단조 부속(니쁠·유니온)이나 conn:'forged' 부속에서 이어 그리면 조이스틱 연결 방식도
    // 단조(소켓/나사)로 이어받는다 (v94 — 소켓 끝에 플랜지형 밸브가 달리지 않게).
    if (!Array.isArray(spec.points) && spec.type) {
      const single = spec.type === 'nipple' || spec.type === 'union';
      if ((single || spec.conn === 'forged') && connOf({ conn: this.cmdConn }) !== 'forged') {
        this.setCmdConn('forged', true);
      } else if (!single && spec.conn !== 'forged' && connOf({ conn: this.cmdConn }) === 'forged') {
        // 플랜지·용접 부속에서 이어 그리면 단조를 풀고 기본(용접타입)으로 되돌린다 (v118).
        this.setCmdConn('none', true);
      }
    }
    if (Array.isArray(spec.points) && spec.points.length) {
      const pts = spec.points;
      const side = end === 'start' || end === 'end' ? end : this.pipePrefEnd(spec);
      const i = side === 'start' ? 0 : pts.length - 1;
      const p = pts[i];
      const q = pts.length > 1 ? pts[i === 0 ? 1 : pts.length - 2] : { x: p.x + 1, y: p.y, z: p.z };
      const dx = p.x - q.x, dy = p.y - q.y, dz = p.z - q.z;
      const ax = Math.abs(dx) >= Math.abs(dy) && Math.abs(dx) >= Math.abs(dz) ? 'x'
        : (Math.abs(dz) >= Math.abs(dy) ? 'z' : 'y');
      const delta = ax === 'x' ? dx : ax === 'z' ? dz : dy;
      this.cmdAxis = ax;
      this.cmdSign = delta < 0 ? -1 : 1;
      this.cmdRot = this.cmdRotFor(this.cmdAxis, this.cmdSign);
      const dlen = Math.hypot(dx, dy, dz) || 1;
      this.lastDirV = { x: dx / dlen, y: dy / dlen, z: dz / dlen };
      // 배관은 그 배관 관경을 그대로 이어받는다 — 조이스틱·명령·📍 여기서 모두 같은 값.
      this.setCmdBore(this.aimBoreOf(spec), true);
      if (MATERIALS[spec.material]) this.cmdMaterial = spec.material;
      // 단조가 아닌 배관(기본·플랜지)으로 옮겨 오면 단조를 풀고 기본(용접타입)으로 되돌린다 (v118).
      if (spec.conn !== 'forged' && connOf({ conn: this.cmdConn }) === 'forged') this.setCmdConn('none', true);
      this.setCmdCursor({ x: p.x, y: p.y, z: p.z }, true);
      return;
    }
    // 노즐이 있는 장비 — 허공의 본체 윗면이 아니라 실제 노즐 끝에 커서를 붙인다.
    const noz = this.equipAimNozzle(spec);
    if (noz) { this.aimAtNozzle(noz); return; }
    const h = this.headingFromRot(spec.rot);
    // 45°·임의 각 엘보는 출구 다리 방향(outDir)이 실제로 이어 그릴 방향이다 (v118).
    // 예전에는 dir이 없어 rot 기준 90° 축으로 붙여, 45° 엘보에서 이어 그리면 엘보를
    // 한 번 더 꺾어 다른 방향으로 나갔다(사용자 `44055`·`44078`).
    const dv = Array.isArray(spec.dir) ? spec.dir
      : (Array.isArray(spec.outDir) && spec.outDir.length === 3 ? spec.outDir
        : (spec.axis === 'y' ? [0, 1, 0] : null));
    if (dv && Math.hypot(dv[0], dv[1], dv[2]) > 1e-6) {
      // 배관 축 방향을 그대로 이어받는다 — 수직·경사 배관 끝에서도 같은 방향으로 계속 간다.
      const l = Math.hypot(dv[0], dv[1], dv[2]);
      const u = { x: dv[0] / l, y: dv[1] / l, z: dv[2] / l };
      this.cmdAxis = Math.abs(u.x) >= Math.abs(u.y) && Math.abs(u.x) >= Math.abs(u.z) ? 'x'
        : (Math.abs(u.z) >= Math.abs(u.y) ? 'z' : 'y');
      this.cmdSign = (this.cmdAxis === 'x' ? u.x : this.cmdAxis === 'z' ? u.z : u.y) < 0 ? -1 : 1;
      this.cmdRot = this.cmdRotFor(this.cmdAxis, this.cmdSign);
      this.lastDirV = u;
    } else {
      this.cmdAxis = h.axis;
      this.cmdSign = h.sign;
      this.cmdRot = this.cmdRotFor(h.axis, h.sign);
      this.lastDirV = h.axis === 'x' ? { x: h.sign, y: 0, z: 0 }
        : h.axis === 'z' ? { x: 0, y: 0, z: h.sign } : { x: 0, y: h.sign, z: 0 };
    }
    // 관경 — 레듀샤는 나가는 쪽(bore2), 티·밸브·엘보·피팅은 자기 관경(bore1 → bore).
    // setCmdBore()로 넣어 조이스틱 하단 관경 표시까지 같이 맞춘다 (v74).
    this.setCmdBore(this.aimBoreOf(spec), true);
    this.setCmdCursor(this.equipExit(spec), true);
  }

  // ── 배관 양끝 이어그리기 (v76) ──────────────────────────────────────
  // 사용자(2026-11-27 09:57): "배관 50A 고르면 엘보 붙은 쪽만 잡하고 반대쪽 열린 끝에서는 안 된다"
  //  · 끝점이 엘보·밸브·티·노즐·플랜지·다른 배관 끝과 3cm 안에 붙어 있으면 '닫힌 끝', 아니면 '열린 끝'.
  pipeEndAttached(pipe, end) {
    const pts = pipe && pipe.points ? pipe.points : [];
    if (pts.length < 2) return false;
    const p = end === 'start' ? pts[0] : pts[pts.length - 1];
    if (!p) return false;
    const TOL = 0.03;
    const near = (q) => !!q && Math.hypot(q.x - p.x, q.y - p.y, q.z - p.z) < TOL;
    for (let k = 0; k < this.state.pipes.length; k += 1) {
      const o = this.state.pipes[k];
      if (!o || o.id === pipe.id) continue;
      const q = o.points || [];
      if (q.length < 2) continue;
      if (near(q[0]) || near(q[q.length - 1])) return true;
    }
    for (let k = 0; k < this.state.equipment.length; k += 1) {
      const e = this.state.equipment[k];
      if (!e) continue;
      if (equipConnectFaces(e).some((n) => near(n && n.tip))) return true;
      if (equipNozzles(e).some((n) => near(n && n.tip))) return true;
    }
    return false;
  }

  // 이 배관에서 이어 그릴 끝 — ① 한쪽만 열려 있으면 그 열린 끝 ②둘 다 열렸거나 둘 다 닫혔으면
  // 사용자가 🔁로 고른 끝(없으면 끝점).
  pipePrefEnd(pipe) {
    if (!pipe) return 'end';
    const sOpen = !this.pipeEndAttached(pipe, 'start');
    const eOpen = !this.pipeEndAttached(pipe, 'end');
    if (sOpen !== eOpen) return sOpen ? 'start' : 'end';
    const saved = this.pipeEndPrefs && this.pipeEndPrefs[pipe.id];
    return saved === 'start' ? 'start' : 'end';
  }

  togglePipeEnd() {
    const spec = this.getSelectedSpec();
    if (!spec || !Array.isArray(spec.points)) return;
    this.pipeEndPrefs = this.pipeEndPrefs || {};
    const cur = this.pipePrefEnd(spec);
    const next = cur === 'start' ? 'end' : 'start';
    this.pipeEndPrefs[spec.id] = next;
    this.aimAt(spec, next);
    this.renderProps();
    this.showEndPick(spec, next);
    const c = this.cmdCursor;
    this.toast(`📍 ${next === 'start' ? '시작점' : '끝점'} 쪽으로 바꿈 · 커서 (${fmt(c.x)}, ${fmt(c.y)}, ${fmt(c.z)})m`);
  }

  // 지금 이어 그릴 끝에 미리보기 링을 하나 띄운다 — 양쪽 다 열렸을 때 어느 쪽인지 보이게.
  showEndPick(pipe, end) {
    if (!pipe || !pipe.points || pipe.points.length < 2) return;
    if (!this.endPickRing) {
      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(1, 0.05, 8, 32),
        new THREE.MeshBasicMaterial({ color: 0x4ce4a4, transparent: true, opacity: 0.9, depthTest: false, depthWrite: false }),
      );
      ring.renderOrder = 997;
      this.endPickRing = ring;
      this.scene.add(ring);
    }
    const pts = pipe.points;
    const p = end === 'start' ? pts[0] : pts[pts.length - 1];
    const q = pts[end === 'start' ? 1 : pts.length - 2] || p;
    const od = (BORES[pipe.bore] || BORES['50A']).od;
    this.endPickRing.position.set(p.x, p.y, p.z);
    this.endPickRing.scale.setScalar(od * 0.85);
    // 링을 배관 축에 수직으로 세우다 — 배관 끝을 딱 감싸는 모양이 된다.
    const dx = p.x - q.x, dy = p.y - q.y, dz = p.z - q.z;
    const L = Math.hypot(dx, dy, dz);
    if (L > 1e-6) {
      this.endPickRing.quaternion.setFromUnitVectors(
        this.endPickUp || (this.endPickUp = new THREE.Vector3(0, 0, 1)),
        new THREE.Vector3(dx / L, dy / L, dz / L),
      );
    }
    this.endPickRing.visible = true;
  }

  hideEndPick() {
    if (this.endPickRing) this.endPickRing.visible = false;
  }

  // 연결 명령("벨브에 붙여줘", "오른쪽 배관이랑 이어줘")이 붙을 대상 찾기
  resolveConnect(op, cursor) {
    const wantPipe = op.target === 'pipe';
    const VALVE_TYPES = new Set(['valve', 'bfly', 'yvalve', 'ball', 'check', 'steam_trap', 'mov']);
    const dirOk = (dx, dy, dz) => {
      if (!op.axis) return true;
      const v = op.axis === 'x' ? dx : op.axis === 'y' ? dy : dz;
      return v * (op.sign || 1) > 0.02;
    };
    const dist = (p) => Math.hypot(p.x - cursor.x, p.y - cursor.y, p.z - cursor.z);
    let best = null;
    const consider = (p, label, bore, extra) => {
      const dx = p.x - cursor.x, dy = p.y - cursor.y, dz = p.z - cursor.z;
      const d = Math.hypot(dx, dy, dz);
      if (d < 0.02) return;
      if (!dirOk(dx, dy, dz)) return;
      if (!best || d < best.d) best = { d, p: { x: p.x, y: p.y, z: p.z }, label, bore: bore || null, ...(extra || {}) };
    };

    if (wantPipe) {
      this.state.pipes.forEach((p) => {
        const pts = p.points || [];
        if (!pts.length) return;
        consider(pts[0], p.name, null, { color: p.color || null, pipeId: p.id });
        consider(pts[pts.length - 1], p.name, null, { color: p.color || null, pipeId: p.id });
      });
    } else {
      this.state.equipment.forEach((e) => {
        if (op.type && !(op.type === 'valve' ? VALVE_TYPES.has(e.type) : e.type === op.type)) return;
        // 노즐이 있는 장비는 노즐 끝만 연결 후보 — 그 노즐 관경을 그대로 이어받는다.
        // (노즐이 없을 때만 본체 출구를 후보로 둔다)
        const noz = equipPorts(e);
        if (!noz.length) consider(this.equipExit(e), e.name);
        noz.forEach((n) => consider(n.tip, `${e.name} ${n.label || NOZZLE_LABELS[n.dir] || ''}`, n.bore,
          n.seat ? { seat: n.seat, portAxis: n.axis } : null));
      });
    }
    return best;
  }

  // 두 점을 잇는 직교 경로 (수평 → 수직). 이미 맞으면 직선 한 구간.
  orthoPath(a, b) {
    const eps = 0.02;
    const pts = [{ x: a.x, y: a.y, z: a.z }];
    if (Math.abs(b.x - a.x) > eps) pts.push({ x: b.x, y: a.y, z: a.z });
    if (Math.abs(b.z - a.z) > eps) pts.push({ x: b.x, y: a.y, z: b.z });
    if (Math.abs(b.y - a.y) > eps || pts.length === 1) pts.push({ x: b.x, y: b.y, z: b.z });
    // 같은 점이 붙어 있으면 정리
    const out = [pts[0]];
    for (let i = 1; i < pts.length; i += 1) {
      const p = pts[i], q = out[out.length - 1];
      if (Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z) > 1e-4) out.push(p);
    }
    return out;
  }

  // ── 45° 자동 잇기 경로 (v85) ──────────────────────────────
  // 두 점을 **정확한 45°**로 잇는다 — 45° 모드에서 🔗 잇기·`연결` 명령이 쓴다.
  //  · 높이차(dy)와 수평차(dh)가 있으면 m = min(|dy|, dh)만큼 45° 대각선을 넣고, 남는 수평은
  //    앞 직관, 남는 높이는 뒤 직관으로 이어 **양쪽 꺾임이 정확히 45°**가 된다
  //    (|dy| ≈ dh면 45° 대각선 한 구간으로 바로 잇는다).
  //  · 같은 높이에서 수평 2축(dx·dz)이 다르면 긴 축으로 먼저 간 뒤 바닥면 45°로 잇는다.
  //  · 플랜지·노즐(seat === 'flange')이면 포트 축으로 짧게 나온 스텁을 먼저 만들고 45°로 꺾어 들어간다
  //    — 그래야 배관이 접합면을 비스듬히 뚫지 않는다.
  // 반환: { points 꼭짓점들, runs 엘보 자리를 비운 직관 구간, elbows 세울 엘보 }
  diag45Path(a, b, opts) {
    const o = opts || {};
    const bore = BORES[o.bore] ? o.bore : this.cmdBore;
    const A = { x: r3(a.x), y: Math.max(0, r3(a.y)), z: r3(a.z) };
    const T = { x: r3(b.x), y: Math.max(0, r3(b.y)), z: r3(b.z) };
    const dist = Math.hypot(T.x - A.x, T.y - A.y, T.z - A.z);
    // ① 포트 축(플랜지·노즐)은 축으로 짧게 나온 스텁 + 엘보로 따로 잇는다
    if (o.portAxis && dist > 0.08) {
      const port = this.diag45PortPath(A, T, o.portAxis, bore);
      if (port) return port;
    }
    // ② A → T 중간 꼭짓점 (정확한 45° 구간)
    const pts = [A].concat(this.diag45Mid(A, T));
    // 겹친 점 정리
    const P = [pts[0]];
    for (let i = 1; i < pts.length; i += 1) {
      const q = P[P.length - 1];
      if (Math.hypot(pts[i].x - q.x, pts[i].y - q.y, pts[i].z - q.z) > 1e-4) P.push(pts[i]);
    }
    if (P.length < 2) return { points: P, runs: [], elbows: [] };
    const pe = this.pathElbows(P, bore);
    return { points: P, runs: pe.runs, elbows: pe.elbows };
  }

  // 경로 꼭짓점의 꺾임(45°·90°)에 엘보를 세우고, 직관 구간을 엘보 face만큼 비운다 (v85).
  //  · 45° 꺾임 → 45° 엘보, 90° 꺾임 → 엘보. 그 밖의 각도는 건너뛰는다.
  pathElbows(path, bore, opts) {
    const P = [];
    (path || []).forEach((q) => {
      const p0 = P[P.length - 1];
      if (!p0 || Math.hypot(q.x - p0.x, q.y - p0.y, q.z - p0.z) > 1e-4) {
        P.push({ x: r3(q.x), y: Math.max(0, r3(q.y)), z: r3(q.z) });
      }
    });
    if (P.length < 2) return { runs: [], elbows: [] };
    // v148 — anyBend: 대각(비스듬한) 연결 길에서 45°·90°가 아닌 꺾임도 임의 각도 회전 엘보로 세운다.
    const anyBend = !!(opts && opts.anyBend);
    const bends = [];
    for (let i = 1; i < P.length - 1; i += 1) {
      const u = unit2(P[i - 1], P[i]);
      const w = unit2(P[i], P[i + 1]);
      const dot = u.x * w.x + u.y * w.y + u.z * w.z;
      const bend = THREE.MathUtils.radToDeg(Math.acos(Math.max(-1, Math.min(1, dot))));
      let type = (bend > 30 && bend < 60) ? 'elbow45' : ((bend > 80 && bend < 100) ? 'elbow' : null);
      let bg = bend;
      if (!type && anyBend && bend > 4 && bend < 176) {
        type = 'elbow';                     // 임의 각도 회전 엘보 (elbowBendOf / buildElbowAny · v114)
        bg = Math.round(bend * 10) / 10;
      }
      bends[i] = type
        ? { type, u, w, face: elbowDims(type, bore, type === 'elbow' ? bg : undefined).face, bend: bg }
        : null;
    }
    // v153 — 꼭짓점 양쪽 다리 중 하나라도 엘보 face보다 짧으면 엘보 다리 끝이 이웃 접합면(티·배관 끝)을
    //  파고들어 z-fighting 톱니가 생긴다(사진 34876). 그런 꼭짓점은 엘보를 세우지 않고 직관이 꼭짓점에서
    //  만나게 둔다 — 0.000m 접합 · 파고듦 없음.
    let skippedBends = 0;
    for (let i = 1; i < P.length - 1; i += 1) {
      const bn = bends[i];
      if (!bn) continue;
      const Lin = Math.hypot(P[i].x - P[i - 1].x, P[i].y - P[i - 1].y, P[i].z - P[i - 1].z);
      const Lout = Math.hypot(P[i + 1].x - P[i].x, P[i + 1].y - P[i].y, P[i + 1].z - P[i].z);
      if (Lin < bn.face - 1e-4 || Lout < bn.face - 1e-4) {
        bn.face = 0;            // 엘보 자리를 비우지 않는다 — 직관이 꼭짓점까지 닿는다
        bn.skip = true;
        skippedBends += 1;
      }
    }
    const runs = [];
    for (let k = 0; k < P.length - 1; k += 1) {
      const len = Math.hypot(P[k + 1].x - P[k].x, P[k + 1].y - P[k].y, P[k + 1].z - P[k].z);
      if (len < 1e-4) continue;
      const u = unit2(P[k], P[k + 1]);
      let a0 = bends[k] ? bends[k].face : 0;
      let a1 = bends[k + 1] ? bends[k + 1].face : 0;
      // 짧은 구간에서 두 엘보값이 길이를 다 먹으면 80%까지만 남기고 비례해 줄인다
      if (a0 + a1 > len * 0.8) {
        const t = (len * 0.8) / (a0 + a1 || 1);
        a0 *= t;
        a1 *= t;
      }
      if (len - a0 - a1 < 0.002) continue;
      runs.push([
        { x: r3(P[k].x + u.x * a0), y: Math.max(0, r3(P[k].y + u.y * a0)), z: r3(P[k].z + u.z * a0) },
        { x: r3(P[k + 1].x - u.x * a1), y: Math.max(0, r3(P[k + 1].y - u.y * a1)), z: r3(P[k + 1].z - u.z * a1) },
      ]);
    }
    const elbows = [];
    for (let i = 1; i < P.length - 1; i += 1) {
      const bn = bends[i];
      if (!bn || bn.skip) continue;
      elbows.push({
        at: { x: P[i].x, y: P[i].y, z: P[i].z },
        type: bn.type, bore, face: bn.face, bend: bn.bend,
        inDir: [-bn.u.x, -bn.u.y, -bn.u.z],
        outDir: [bn.w.x, bn.w.y, bn.w.z],
      });
    }
    return { runs, elbows, skipped: skippedBends };
  }

  // 플랜지·노즐(포트)로 45°로 꺾어 들어가는 경로 (v85).
  //  · 포트 축 바깥으로 엘보 face만큼 나온 모서리까지 45° 경사로 잇고, 그 모서리에 엘보를 세운다.
  //    엘보의 다른 다리 끝면이 정확히 포트 접합면에 앉아 배관이 플랜지를 뚫지 않는다.
  //  · 들어오는 각도가 45°면 45° 엘보, 90°면 90° 엘보, 그 밖이면 예전 방식(seatAtFlangePort)으로.
  diag45PortPath(A, T, portAxis, bore) {
    const ax = portAxis;
    const l = Math.hypot(ax.x || 0, ax.y || 0, ax.z || 0) || 1;
    const u = { x: (ax.x || 0) / l, y: (ax.y || 0) / l, z: (ax.z || 0) / l };
    const f45 = elbowDims('elbow45', bore).face;
    const f90 = elbowDims('elbow', bore).face;
    const C45 = { x: r3(T.x + u.x * f45), y: Math.max(0, r3(T.y + u.y * f45)), z: r3(T.z + u.z * f45) };
    const runsOf = (path) => {
      const out = [];
      for (let i = 1; i < path.length; i += 1) {
        const p0 = path[i - 1];
        const p1 = path[i];
        if (Math.hypot(p1.x - p0.x, p1.y - p0.y, p1.z - p0.z) < 1e-4) continue;
        out.push([{ ...p0 }, { ...p1 }]);
      }
      return out;
    };
    const trimEnd = (run, f, d) => {
      const len = Math.hypot(run[1].x - run[0].x, run[1].y - run[0].y, run[1].z - run[0].z);
      if (!(len > f + 0.02)) return false;
      run[1] = {
        x: r3(run[1].x - d.x * f),
        y: Math.max(0, r3(run[1].y - d.y * f)),
        z: r3(run[1].z - d.z * f),
      };
      return true;
    };
    const c = Math.SQRT1_2;
    const deg = (dot) => THREE.MathUtils.radToDeg(Math.acos(Math.max(-1, Math.min(1, dot))));
    const typeFor = (bend) => ((bend > 30 && bend < 60) ? 'elbow45' : ((bend > 80 && bend < 100) ? 'elbow' : null));

    // ① 45°를 두 번 꺾어 들어가기 — 포트 축과 나란한 직관 → 45° → 대각선 → 45° → 포트 축 스텁.
    //    수직면(위·아래)과 수평면(옆) 네 후보 중 꺾임이 45°(없으면 90°)로 떨어지는 것을 고른다.
    const cands = [];
    [-1, 1].forEach((sy) => {
      const d = { x: -u.x * c, y: sy * c, z: -u.z * c };
      const s2 = (C45.y - A.y) / d.y;      // Q가 A 높이에 오도록
      if (s2 > 2 * f45) cands.push({ d, s: s2 });
    });
    const hx = A.x - C45.x;
    const hz = A.z - C45.z;
    const hl = Math.hypot(hx, hz);
    if (hl > 0.05) {
      const ax2 = hx / hl;
      const az2 = hz / hl;
      const dotA = ax2 * u.x + az2 * u.z;
      const pl = Math.hypot(ax2 - u.x * dotA, az2 - u.z * dotA);
      if (pl > 1e-3) {
        const px = (ax2 - u.x * dotA) / pl;
        const pz = (az2 - u.z * dotA) / pl;
        [-1, 1].forEach((sp) => {
          const d = { x: -u.x * c + px * c * sp, y: 0, z: -u.z * c + pz * c * sp };
          const dp = d.x * px + d.z * pz;
          const s2 = ((C45.x - A.x) * px + (C45.z - A.z) * pz) / (dp || 1);
          if (s2 > 2 * f45) cands.push({ d, s: s2 });
        });
      }
    }
    let planBest = null;
    cands.forEach((cd) => {
      const qy = C45.y - cd.d.y * cd.s;
      if (qy < -1e-6) return;                 // 바닥 아래로 내려가는 후보는 쓰지 않는다
      const Q = {
        x: r3(C45.x - cd.d.x * cd.s),
        y: Math.max(0, r3(qy)),
        z: r3(C45.z - cd.d.z * cd.s),
      };
      const dp = this.diag45Path(A, Q, {});
      if (!dp.runs.length || dp.points.length < 2) return;
      const P = dp.points;
      const uIn = unit2(P[P.length - 2], P[P.length - 1]);
      const bend = deg(uIn.x * cd.d.x + uIn.y * cd.d.y + uIn.z * cd.d.z);
      const type = typeFor(bend);
      if (!type) return;
      const face = elbowDims(type, bore).face;
      const score = (type === 'elbow45' ? 0 : 100) + cd.s * 0.05;
      if (planBest && planBest.score <= score) return;
      planBest = { cd, Q, dp, uIn, type, face, bend, score };
    });
    if (planBest) {
      const runs = planBest.dp.runs.map((r) => [{ ...r[0] }, { ...r[1] }]);
      const lastRun = runs[runs.length - 1];
      if (trimEnd(lastRun, planBest.face, planBest.uIn)) {
        const a0 = {
          x: r3(planBest.Q.x + planBest.cd.d.x * planBest.face),
          y: Math.max(0, r3(planBest.Q.y + planBest.cd.d.y * planBest.face)),
          z: r3(planBest.Q.z + planBest.cd.d.z * planBest.face),
        };
        const a1 = {
          x: r3(C45.x - planBest.cd.d.x * f45),
          y: Math.max(0, r3(C45.y - planBest.cd.d.y * f45)),
          z: r3(C45.z - planBest.cd.d.z * f45),
        };
        if (Math.hypot(a1.x - a0.x, a1.y - a0.y, a1.z - a0.z) > 0.002) runs.push([a0, a1]);
        return {
          points: planBest.dp.points.concat([C45]),
          runs,
          elbows: planBest.dp.elbows.concat([
            {
              at: planBest.Q, type: planBest.type, bore, face: planBest.face, bend: planBest.bend,
              inDir: [-planBest.uIn.x, -planBest.uIn.y, -planBest.uIn.z],
              outDir: [planBest.cd.d.x, planBest.cd.d.y, planBest.cd.d.z],
            },
            {
              at: C45, type: 'elbow45', bore, face: f45, bend: 45,
              inDir: [-planBest.cd.d.x, -planBest.cd.d.y, -planBest.cd.d.z],
              outDir: [-u.x, -u.y, -u.z],
            },
          ]),
        };
      }
    }

    // ② 포트 축으로 곧게 들어오는 경우 — 들어오는 각도가 45°면 45° 엘보, 90°면 90° 엘보
    const plan = [[f45, 'elbow45', 30, 60], [f90, 'elbow', 80, 100]];
    for (let k = 0; k < plan.length; k += 1) {
      const f = plan[k][0];
      const type = plan[k][1];
      const lo = plan[k][2];
      const hi = plan[k][3];
      const C = { x: r3(T.x + u.x * f), y: Math.max(0, r3(T.y + u.y * f)), z: r3(T.z + u.z * f) };
      const dp = this.diag45Path(A, C, {});
      const P = dp.points;
      if (P.length < 2 || !dp.runs.length) continue;
      const d = unit2(P[P.length - 2], P[P.length - 1]);
      const bend = deg(-(d.x * u.x + d.y * u.y + d.z * u.z));
      if (!(bend > lo && bend < hi)) continue;
      const runs = dp.runs.map((r) => [{ ...r[0] }, { ...r[1] }]);
      const lastRun = runs[runs.length - 1];
      const len = Math.hypot(lastRun[1].x - lastRun[0].x, lastRun[1].y - lastRun[0].y, lastRun[1].z - lastRun[0].z);
      if (len > f + 0.02) {
        trimEnd(lastRun, f, d);
      } else if (runs.length > 1) {
        runs.pop();
      } else {
        continue;
      }
      return {
        points: P,
        runs,
        elbows: dp.elbows.concat([{
          at: C, type, bore, face: f, bend,
          inDir: [-d.x, -d.y, -d.z], outDir: [-u.x, -u.y, -u.z],
        }]),
      };
    }
    // ③ 그 밖의 각도 — 예전 방식(90° 엘보 + 직교 경로)으로 물린다
    const seated = this.seatAtFlangePort(A, { p: T, portAxis: u, bore });
    const path = (seated && seated.path) ? seated.path : this.orthoPath(A, T);
    if (seated && seated.elbow) {
      return {
        points: path,
        runs: runsOf(path),
        elbows: [{
          at: seated.elbow.at, type: seated.elbow.type, bore: seated.elbow.bore,
          inDir: seated.elbow.inDir, outDir: seated.elbow.outDir,
        }],
      };
    }
    // 직교 경로의 90° 꼮임에도 엘보를 세운다 (엘보 없는 꼭짓점이 남지 않게)
    const pe = this.pathElbows(path, bore);
    return { points: path, runs: pe.runs, elbows: pe.elbows };
  }

  // A → B 중간 꼭짓점 — 45° 구간을 넣어 만든다 (diag45Path 전용)
  diag45Mid(A, B) {
    const eps = 0.02;
    const dx = B.x - A.x;
    const dy = B.y - A.y;
    const dz = B.z - A.z;
    const dh = Math.hypot(dx, dz);
    const ady = Math.abs(dy);
    const sy = dy < 0 ? -1 : 1;
    const out = [];
    // 수직만 다르면 45°를 넣을 자리가 없다 — 그냥 수직 직관
    if (dh < eps) {
      if (ady > eps) out.push({ ...B });
      return out;
    }
    // 같은 높이 — 바닥면 45°: 긴 축으로 먼저 간 뒤 두 축을 같이 먹는 대각선
    if (ady < eps) {
      const ax = Math.abs(dx);
      const az = Math.abs(dz);
      if (ax < eps || az < eps) { out.push({ ...B }); return out; }
      const m = Math.min(ax, az);
      const pre = ax >= az
        ? { x: A.x + (dx >= 0 ? 1 : -1) * (ax - m), y: A.y, z: A.z }
        : { x: A.x, y: A.y, z: A.z + (dz >= 0 ? 1 : -1) * (az - m) };
      out.push(pre);
      out.push({ ...B });
      return out;
    }
    // 높이차 + 수평차 — m만큼 45° 대각선, 남는 수평·높이는 양쪽 직관으로
    let m = Math.min(ady, dh);
    if (sy < 0) m = Math.min(m, Math.max(0, A.y));   // 바닥을 뚫지 않게
    const remH = dh - m;
    const remV = ady - m;
    const ux = dx / dh;
    const uz = dz / dh;
    if (remH > eps) out.push({ x: A.x + ux * remH, y: A.y, z: A.z + uz * remH });
    out.push({ x: A.x + ux * (remH + m), y: A.y + sy * m, z: A.z + uz * (remH + m) });
    if (remV > eps) out.push({ ...B });
    return out;
  }

  fromHere(end) {
    const spec = this.getSelectedSpec();
    if (!spec) return;
    const noz = this.equipAimNozzle(spec);
    // 노즐이 있는 장비인데 켜둔 노즐이 없으면 어디서 시작할지 알려 준다.
    if (!noz && nozzleDirsOf(spec.type).length) {
      this.toast('켜둔 노즐이 없습니다. 속성 패널의 노즐(관경)에서 이어 그릴 방향을 먼저 고르세요.', { type: 'err' });
      return;
    }
    const isPipe = Array.isArray(spec.points) && spec.points.length > 1;
    const side = isPipe ? (end === 'start' || end === 'end' ? end : this.pipePrefEnd(spec)) : null;
    this.aimAt(spec, side || undefined);
    this.clearSelection();
    const c = this.cmdCursor;
    if (noz) {
      this.toast(`📍 ${noz.label || NOZZLE_LABELS[noz.dir]} 노즐 ${noz.bore} 끝에서 이어 그립니다 · 커서 (${fmt(c.x)}, ${fmt(c.y)}, ${fmt(c.z)})m`);
      return;
    }
    if (isPipe) {
      this.toast(`📍 ${side === 'start' ? '시작점' : '끝점'}에서 이어 그립니다 · ${spec.bore} · 커서 (${fmt(c.x)}, ${fmt(c.y)}, ${fmt(c.z)})m`);
      return;
    }
    this.toast(`📍 여기서 이어 그립니다 · ${this.cmdBore} · 커서 (${fmt(c.x)}, ${fmt(c.y)}, ${fmt(c.z)})m`);
  }

  // 장비 노즐 끝에서 이어 그리기 — 커서를 노즐 플랜지 면에 놓고 노즐 관경을 물려준다.
  // (손 그리기 스냅과 같은 좌표를 쓴다 — 두 길이 같은 자리에서 시작한다)
  // key = 노즐 id(nid) 또는 방향 — 열교환기는 같은 방향에 여러 개가 있을 수 있어 id로 먼저 찾는다.
  nozContinue(key) {
    const spec = this.getSelectedSpec();
    if (!spec || !key) return;
    const list = equipNozzles(spec);
    const n = list.find((x) => x.nid === key) || list.find((x) => x.dir === key);
    if (!n) { this.toast('그 자리에는 노즐이 없습니다. 노즐을 먼저 추가하세요.', { type: 'err' }); return; }
    this.aimAtNozzle(n);
    this.clearSelection();
    this.toast(`📍 ${n.label || NOZZLE_LABELS[n.dir]} 노즐 ${n.bore}에서 이어 그립니다 · 커서 (${fmt(n.tip.x)}, ${fmt(n.tip.y)}, ${fmt(n.tip.z)})m`);
  }

  // ── 탱크 벽면에 배관 끝을 대면 노즐을 그 높이·자리에 맞춘다 (v72) ──────────
  // 사용자: "배관을 가까이 가져다 놓으면 그 높이나 위치에 맞게 자동으로 변경해줘".
  // 배관 끝이 탱크 외벽 TANK_FIT_DIST 안에 와서 그 벽을 향해 들어오면
  //  ① 같은 벽면에 이미 있는 노즐 중 가장 가까운 것을 그 높이·가로로 옮기고
  //  ② 그 노즐에 다른 배관이 이미 물려 있으면 떼지 않고 그 자리에 새 노즐을 뽑아
  //  ③ 맞춘 노즐의 플랜지 면(tip)에 배관 끝을 앉힌다 — 0mm로 맞물린다.
  // 벽과 나란히 지나가는 배관은 건드리지 않는다(자동으로 망가지는 일이 없게).
  nozzleInUse(noz, exceptPipeId) {
    if (!noz) return false;
    const T = 0.08;
    return this.state.pipes.some((pp) => pp && pp.id !== exceptPipeId && (pp.points || []).some(
      (pt) => Math.hypot(pt.x - noz.tip.x, pt.y - noz.tip.y, pt.z - noz.tip.z) < T,
    ));
  }

  autoFitTankNozzle(pipe, index) {
    if (!pipe || !Array.isArray(pipe.points)) return null;
    const i = Number(index);
    const p = pipe.points[i];
    const other = pipe.points[i === 0 ? 1 : i - 1];
    if (!p || !other) return null;
    const dx = p.x - other.x;
    const dy = p.y - other.y;
    const dz = p.z - other.z;
    const L = Math.hypot(dx, dy, dz);
    if (L < 0.05) return null;
    const dir = { x: dx / L, y: dy / L, z: dz / L };
    // 가장 가까운 벽면 하나를 고른다 — 여러 탱크 사이면 더 가까운 쪽.
    let best = null;
    this.state.equipment.forEach((e) => {
      if (!TANK_NOZ_TYPES.has(e.type)) return;
      const fit = tankWallFit(e, p, TANK_FIT_DIST);
      if (!fit) return;
      // v73 — 윗면·바닥면은 높이만 가까우면 탱크에서 멀리 떨어진 자리도 '맞음'이 됐다.
      // (헤더 배관을 50mm 옮겼더니 1.2m 떨어진 드럼 위로 끝점이 튀어 버림) 실제로 그 탱크
      // 몸체 앞·열(0.4m)일 때만 맞춘다.
      if (!this.tankNearPoint(e, p, fit)) return;
      const dot = dir.x * fit.axis.x + dir.y * fit.axis.y + dir.z * fit.axis.z;
      // 노즐 축은 탱크 바깥을 향한다 — 배관은 그 반대로(벽을 향해) 들어와야 한다.
      if (dot > -TANK_FIT_DOT) return;
      const score = fit.dist + (1 - dot) * 0.05;
      if (!best || score < best.score) best = { e, fit, score };
    });
    if (!best) return null;
    const e = best.e;
    const fit = best.fit;
    const list = tankNozzlesOf(e);
    const span = tankHeightSpan(e);
    // ① 이 배관을 따라다니는 노즐이 이미 있으면 그것을 옮긴다 — 같은 배관을 다시
    //    옮길 때마다 노즐이 하나씩 늘어나지 않게(사용자가 점 좌표를 고치는 동안에도).
    let target = list.find((n) => n.pipe === pipe.id) || null;
    if (target) {
      const lv = equipNozzles(e).find((x) => x.nid === target.nid);
      if (lv && this.nozzleInUse(lv, pipe.id)) target = null;
    }
    // ② 없으면 같은 벽면에서 가장 가까운 노즐 — 높이·가로를 m로 환산해 거리를 잰다.
    if (!target) {
      let pick = null;
      let pickD = Infinity;
      list.forEach((n) => {
        if (n.face !== fit.face) return;
        const dh = (n.h - fit.h) * span;
        const du = (n.u - fit.u) * tankLatScale(e, n.face);
        const dv = (n.v - fit.v) * tankDepthScale(e);
        const d = Math.hypot(dh, du, dv);
        if (d < pickD) { pickD = d; pick = n; }
      });
      target = pick && pickD <= TANK_NOZ_MERGE ? pick : null;
      if (target) {
        const liveT = equipNozzles(e).find((n) => n.nid === target.nid);
        if (liveT && this.nozzleInUse(liveT, pipe.id)) target = null;
      }
    }
    const moved = !!target;
    const n = target
      ? setTankNozzle(e, target.nid, { face: fit.face, h: fit.h, u: fit.u, v: fit.v, pipe: pipe.id })
      : addTankNozzle(e, {
        face: fit.face, h: fit.h, u: fit.u, v: fit.v, pipe: pipe.id,
        bore: BORES[pipe.bore] ? pipe.bore : this.cmdBore,
      });
    if (!n) return null;
    const live = equipNozzles(e).find((x) => x.nid === n.nid);
    if (!live) return null;
    // 맞춘 노즐의 플랜지 면에 배관 끝을 앉힌다 — 배관은 벽 쪽으로 몇 cm 늘어난다.
    pipe.points[i] = { x: live.tip.x, y: Math.max(0, live.tip.y), z: live.tip.z };
    const hyd = TANK_TYPE_LABELS[e.type] || '탱크';
    const faceL = TANK_NOZ_FACE_LABELS[fit.face];
    return {
      spec: e,
      nozzle: n,
      face: fit.face,
      moved,
      bore: n.bore,
      y: live.tip.y,
      text: moved
        ? `📍 ${hyd} ${faceL} 노즐을 배관 높이(${fmt(live.tip.y)}m)에 맞췄어요`
        : `📍 ${hyd} ${faceL}에 새 노즐(${n.bore})을 뽑아 배관 높이(${fmt(live.tip.y)}m)에 맞췄어요`,
    };
  }

  // 탱크 벽면 맞춤의 전제 — 그 탱크 몸체 가로 위치가 점에서 0.4m 안인가.
  // (tankWallFit의 윗면·바닥면은 가로 거리를 안 따져서 멀리서도 맞음이 될 수 있다)
  tankNearPoint(tank, p, fit) {
    const f = fit || tankWallFit(tank, p, TANK_FIT_DIST);
    if (!f || !f.local) return false;
    let G;
    try { G = tankDims(tank); } catch (err) { return true; }
    if (!G) return true;
    const lx = f.local.x;
    const lz = f.local.z;
    const hd = G.box
      ? Math.hypot(Math.max(0, Math.abs(lx) - G.halfX), Math.max(0, Math.abs(lz) - G.halfZ))
      : Math.max(0, Math.hypot(lx, lz) - G.R);
    return hd <= 0.4;
  }

  // ── 정렬 안내선 (이동할 때 나란히 맞추기) ───────────────────────────────
  // 다른 장비의 중심 X·Z(또는 노즐 축)에서 150mm 안으로 들어오면 그 축에 딱 붙이고,
  // 바닥에 밝은 점선(하늘색)을 띄워 '나란히 정렬됐다'는 걸 눈으로 확인하게 한다.
  // 이동 중인 장비 아래에는 주황 십자선을 비춘다. (2026-11-26 사용자 요청: 배관은 각이 중요)
  setupAlignGuides() {
    if (this.alignGroup) return;
    const g = new THREE.Group();
    g.renderOrder = 5;
    const mk = (color, opacity) => {
      const geo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]);
      const mat = new THREE.LineDashedMaterial({
        color, dashSize: 0.16, gapSize: 0.1, transparent: true, opacity, depthTest: false,
      });
      const line = new THREE.Line(geo, mat);
      line.renderOrder = 7;
      line.visible = false;
      line.frustumCulled = false;
      g.add(line);
      return line;
    };
    this.alignX = mk(0x7fe3ff, 0.95);   // X축 정렬 — Z 방향으로 길게
    this.alignZ = mk(0x7fe3ff, 0.95);   // Z축 정렬 — X 방향으로 길게
    this.crossX = mk(0xf5a623, 0.75);   // 이동 중인 장비 아래 십자선
    this.crossZ = mk(0xf5a623, 0.75);
    this.alignGroup = g;
    this.scene.add(g);
  }

  setGuideLine(line, a, b) {
    if (!line) return;
    const pos = line.geometry.attributes.position;
    pos.setXYZ(0, a.x, a.y, a.z);
    pos.setXYZ(1, b.x, b.y, b.z);
    pos.needsUpdate = true;
    line.geometry.computeBoundingSphere();
    line.computeLineDistances();
    line.visible = true;
  }

  // 150mm 안에서 가장 가까운 다른 장비의 X·Z에 스냅 — 없으면 그대로.
  alignSnapFor(spec, x, z) {
    const RANGE = 0.15;
    let sx = x;
    let sz = z;
    let hitX = null;
    let hitZ = null;
    let bx = RANGE;
    let bz = RANGE;
    this.state.equipment.forEach((e) => {
      if (!e || !spec || e.id === spec.id) return;
      if (!ON_FLOOR_TYPES.has(e.type)) return;   // 바닥에 놓인 장비끼리 나란히
      const dx = Math.abs(e.x - x);
      if (dx <= bx) { bx = dx; sx = e.x; hitX = e; }
      const dz = Math.abs(e.z - z);
      if (dz <= bz) { bz = dz; sz = e.z; hitZ = e; }
    });
    return { x: sx, z: sz, hitX, hitZ };
  }

  // ── 접합면 자석 스냅 — 드래그로 끌어다 놓으면 근처 접합면에 0mm로 붙는다 ──────
  // 2026-11-25 `31599` 캡처: "방향 틀고 드래그 해서 붙이려고 해도 안붙어"
  //  · 내 접합면(플랜지 면·노즐 끝·티 포트·엘보 두 끝) 중 가장 가까운 짝을 찾아
  //    그 면끼리 정확히 포갠다(x·y·z 모두 이동 — 바닥 드래그에서도 높이가 맞춰진다).
  //  · 마주 보는 면(축이 반대)을 우선하고, 거리 0.25m 안만 후보로 본다.
  portSnapFor(spec, nx, ny, nz) {
    const RANGE = 0.25;
    const mine = this.equipPortsOf(spec);
    if (!mine.length) return null;
    const dx = nx - (Number(spec.x) || 0);
    const dy = ny - (Number(spec.y) || 0);
    const dz = nz - (Number(spec.z) || 0);
    const cands = [];
    this.state.equipment.forEach((e) => {
      if (!e || e.id === spec.id) return;
      this.equipPortsOf(e).forEach((p) => cands.push(p));
    });
    this.state.pipes.forEach((pp) => {
      const pts = pp.points || [];
      if (pts.length < 2) return;
      const a = pts[0];
      const b = pts[1];
      const z0 = pts[pts.length - 2];
      const z1 = pts[pts.length - 1];
      const l1 = Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z) || 1;
      const l2 = Math.hypot(z1.x - z0.x, z1.y - z0.y, z1.z - z0.z) || 1;
      cands.push({ tip: a, axis: { x: (a.x - b.x) / l1, y: (a.y - b.y) / l1, z: (a.z - b.z) / l1 }, label: `${pp.name || '배관'} 시작` });
      cands.push({ tip: z1, axis: { x: (z1.x - z0.x) / l2, y: (z1.y - z0.y) / l2, z: (z1.z - z0.z) / l2 }, label: `${pp.name || '배관'} 끝` });
    });
    if (!cands.length) return null;
    let best = null;
    mine.forEach((m) => {
      const tip = { x: m.tip.x + dx, y: m.tip.y + dy, z: m.tip.z + dz };
      cands.forEach((c) => {
        const d = Math.hypot(tip.x - c.tip.x, tip.y - c.tip.y, tip.z - c.tip.z);
        if (d > RANGE) return;
        const ma = m.axis || { x: 0, y: 0, z: 0 };
        const ca = c.axis || { x: 0, y: 0, z: 0 };
        const dot = ma.x * ca.x + ma.y * ca.y + ma.z * ca.z;
        // 마주 보고 있을 때(축이 반대)를 우선 — 거리만 보면 옆면 위로 붙는 일이 생긴다.
        const score = d + (dot > -0.3 ? 0.08 : 0);
        if (!best || score < best.score) {
          best = {
            score, d, dot, label: c.label || '',
            x: r3(nx + (c.tip.x - tip.x)),
            y: Math.max(0, r3(ny + (c.tip.y - tip.y))),
            z: r3(nz + (c.tip.z - tip.z)),
          };
        }
      });
    });
    return best;
  }

  // 부속의 접합면 목록 — 티는 세 포트, 엘보는 두 다리 끝면, 나머지는 equipPorts(플랜지 면·노즐).
  equipPortsOf(spec) {
    if (!spec || !spec.type) return [];
    // v1.0.21 — 엘보 면도 equipPorts가 준다(예전에는 여기서 따로 붙였는데 이제 중복이다).
    return equipPorts(spec).map((n) => ({ tip: n.tip, axis: n.axis, label: n.label || '' }));
  }

  showAlignGuides(x, z, snap) {
    this.setupAlignGuides();
    const y = 0.02;
    this.setGuideLine(this.crossX, { x: x - 1.1, y, z }, { x: x + 1.1, y, z });
    this.setGuideLine(this.crossZ, { x, y, z: z - 1.1 }, { x, y, z: z + 1.1 });
    if (snap && snap.hitX) {
      const z0 = Math.min(snap.hitX.z, z) - 0.9;
      const z1 = Math.max(snap.hitX.z, z) + 0.9;
      this.setGuideLine(this.alignX, { x: snap.x, y: y + 0.002, z: z0 }, { x: snap.x, y: y + 0.002, z: z1 });
    } else if (this.alignX) this.alignX.visible = false;
    if (snap && snap.hitZ) {
      const x0 = Math.min(snap.hitZ.x, x) - 0.9;
      const x1 = Math.max(snap.hitZ.x, x) + 0.9;
      this.setGuideLine(this.alignZ, { x: x0, y: y + 0.002, z: snap.z }, { x: x1, y: y + 0.002, z: snap.z });
    } else if (this.alignZ) this.alignZ.visible = false;
  }

  hideAlignGuides(delay) {
    if (this.alignTimer) clearTimeout(this.alignTimer);
    const off = () => {
      [this.alignX, this.alignZ, this.crossX, this.crossZ].forEach((l) => { if (l) l.visible = false; });
    };
    if (delay) this.alignTimer = setTimeout(off, delay);
    else off();
  }

  // ── 3축 정렬 가이드 (v76) ──────────────────────────────────────────────
  // 사용자(2026-11-27): "위 배관 끝과 아래 배관 끝의 길이·거리·높이를 맞출 때 정렬 여부를
  // 한눈에 볼 수 있게" — 손그리기 끝점·옮긴 배관 끝·부속 중심이 기존 배관 끝·엘보 중심·
  // 노즐 끝·장비 중심과 X(거리)·Y(높이)·Z(길이) 중 하나라도 25mm 안으로 오면,
  // 그 좌표를 정확히 스냅하고 두 점을 잇는 **밝은 점선**과 `정렬` 표시를 띄운다.
  setupAlign3D() {
    if (this.align3DGroup) return;
    const g = new THREE.Group();
    g.renderOrder = 6;
    const mk = (color, opacity) => {
      const geo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]);
      const mat = new THREE.LineDashedMaterial({
        color, dashSize: 0.07, gapSize: 0.05, transparent: true, opacity, depthTest: false,
      });
      const line = new THREE.Line(geo, mat);
      line.renderOrder = 8;
      line.visible = false;
      line.frustumCulled = false;
      g.add(line);
      return line;
    };
    // X·Y·Z 세 축에 하나씩 — 밝은 하늘색 점선
    this.align3DLines = [mk(0xc8f4ff, 1), mk(0xc8f4ff, 1), mk(0xc8f4ff, 1)];
    this.align3DGroup = g;
    this.scene.add(g);
  }

  // 정렬 기준점 — 배관 양 끝, 장비 중심, 장비 노즐 끝, 부속 접합면(엘보 두 끝·티 3포트·밸브 면).
  alignRefPoints(exclude) {
    const out = [];
    const ex = exclude instanceof Set ? exclude : new Set(exclude || []);
    (this.state.pipes || []).forEach((p) => {
      const q = p.points || [];
      if (q.length < 2) return;
      if (ex.has(p.id)) return;
      out.push({ p: q[0], label: `${p.name} 시작` });
      out.push({ p: q[q.length - 1], label: `${p.name} 끝` });
    });
    (this.state.equipment || []).forEach((e) => {
      if (ex.has(e.id)) return;
      const c = { x: Number(e.x) || 0, y: Number(e.y) || 0, z: Number(e.z) || 0 };
      out.push({ p: c, label: `${e.name} 중심` });
      equipNozzles(e).forEach((n) => { if (n && n.tip) out.push({ p: n.tip, label: `${e.name} 노즐` }); });
      equipConnectFaces(e).forEach((n) => { if (n && n.tip) out.push({ p: n.tip, label: `${e.name} 접합면` }); });
    });
    return out;
  }

  // p에서 정렬되는 기준점을 찾는다.
  //  · axis — 한 축으로 그리는/늘이는 중이면 그 축만 맞춘다(그 축의 좌표만 바뀌므로).
  //    이때 그 축 말고 다른 축 하나가 1.2m 안에 있으면 된다 — 높이나 거리가 다른
  //    두 나란한 배관의 끝 길이를 맞추는 것이 바로 이 경우다.
  //  · axis를 주지 않으면 X·Y·Z 셋을 모두 본다(이동).
  align3DProbe(p, opts) {
    const o = opts || {};
    const tol = o.tol == null ? 0.025 : o.tol;
    const refs = o.refs || this.alignRefPoints(o.exclude);
    if (!refs.length) return null;
    const ALL = ['x', 'y', 'z'];
    const axes = ALL.indexOf(o.axis) >= 0 ? [o.axis] : ALL;
    const hits = [];
    const same = (r) => Math.hypot(r.p.x - p.x, r.p.y - p.y, r.p.z - p.z) < 0.02;
    axes.forEach((ax) => {
      const others = ALL.filter((a) => a !== ax);
      let best = null;
      refs.forEach((r) => {
        if (same(r)) return;
        const d = Math.abs(r.p[ax] - p[ax]);
        if (d > tol || d < 0.001) return;
        if (!others.some((a) => Math.abs(r.p[a] - p[a]) <= 1.2)) return;
        if (!best || d < best.d) best = { axis: ax, d, ref: r };
      });
      if (best) hits.push(best);
    });
    if (!hits.length) return null;
    const q = { x: p.x, y: p.y, z: p.z };
    hits.forEach((h) => { q[h.axis] = h.ref.p[h.axis]; });
    return { p: q, hits, dist: Math.max(...hits.map((h) => h.d)) };
  }

  alignAxesText(hits) {
    return (hits || []).map((h) => (h.axis === 'x' ? '거리 X' : h.axis === 'y' ? '높이 Y' : '길이 Z')).join(' · ');
  }

  // 점선과 `정렬` 배지를 띄운다 — from은 지금 잡고 있는 점, probe는 align3DProbe 결과.
  showAlign3D(from, probe) {
    this.setupAlign3D();
    const lines = this.align3DLines || [];
    lines.forEach((l) => { l.visible = false; });
    const el = $('#alignBadge');
    if (!probe || !probe.hits || !probe.hits.length) {
      if (el) el.hidden = true;
      this.alignBadgeAt = null;
      return;
    }
    // 새로 띄우는 중이면 예전 자동 숨김 타이머를 끈다 — 드래그하는 동안 꺼지지 않게 (v77).
    if (this.alignHideTimer) { clearTimeout(this.alignHideTimer); this.alignHideTimer = 0; }
    probe.hits.slice(0, 3).forEach((h, i) => {
      const line = lines[i];
      // h.from이 있으면 그 점에서 긋는다 — 여러 끝점이 서로 다른 기준에 맞을 때 (v77).
      if (line) this.setGuideLine(line, h.from || from, h.ref.p);
    });
    if (el) {
      el.textContent = `정렬 · ${this.alignAxesText(probe.hits)}`;
      el.hidden = false;
      this.alignBadgeAt = { x: probe.p.x, y: probe.p.y, z: probe.p.z };
      this.invalidateOverlay();   // v143 — 정렬 배지 자리 갱신
      this.placeAlignBadge();
    }
  }

  placeAlignBadge() {
    const el = $('#alignBadge');
    const p = this.alignBadgeAt;
    if (!el || !p || el.hidden) return;
    const rect = this.renderer.domElement.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const v = this.alignBadgeV || (this.alignBadgeV = new THREE.Vector3());
    v.set(p.x, p.y, p.z).project(this.camera);
    if (v.z > 1 || v.z < -1) { el.hidden = true; return; }
    const sx = (v.x * 0.5 + 0.5) * rect.width;
    const sy = (-v.y * 0.5 + 0.5) * rect.height;
    el.style.left = `${Math.round(sx)}px`;
    el.style.top = `${Math.round(sy - 14)}px`;
  }

  hideAlign3D() {
    (this.align3DLines || []).forEach((l) => { l.visible = false; });
    const el = $('#alignBadge');
    if (el) el.hidden = true;
    this.alignBadgeAt = null;
    if (this.alignHideTimer) { clearTimeout(this.alignHideTimer); this.alignHideTimer = 0; }
  }

  // 이동·길이조절 뒤에는 잠시만 보여 준다 — 점선·배지가 계속 3D 시야에 남지 않게.
  autoHideAlign3D(ms) {
    if (this.alignHideTimer) clearTimeout(this.alignHideTimer);
    this.alignHideTimer = setTimeout(() => {
      this.alignHideTimer = 0;
      this.hideAlign3D();
    }, ms || 1800);
  }

  // 길이 조절(치수 창)용 — 새로 넣은 mm로 뻗은 끝점이 다른 배관 끝·엘보 중심·노즐과
  // 30mm 안에서 길이 방향(X·Y·Z 중 하나)이 맞으면 그 좌표의 길이로 딱 맞춘다(v76).
  // 돌려주는 값: { mm, probe, p } — p는 맞춘 뒤의 끝점 좌표.
  alignSnapLength(a, u, mm, exclude) {
    if (!a || !u || !(mm > 0)) return null;
    const ax = Math.abs(u.x) >= Math.abs(u.y) && Math.abs(u.x) >= Math.abs(u.z) ? 'x'
      : (Math.abs(u.z) >= Math.abs(u.y) ? 'z' : 'y');
    const L = mm / 1000;
    const p2 = { x: a.x + u.x * L, y: a.y + u.y * L, z: a.z + u.z * L };
    const probe = this.align3DProbe(p2, { axis: ax, tol: 0.03, exclude });
    if (!probe) return null;
    const h = probe.hits[0];
    const len = (h.ref.p[ax] - a[ax]) * (u[ax] < 0 ? -1 : 1);
    const mm2 = Math.round(len * 1000);
    if (!(mm2 >= 50 && mm2 <= 100000)) return null;
    return { mm: mm2, probe, p: { x: a.x + u.x * (len), y: a.y + u.y * (len), z: a.z + u.z * (len) } };
  }

  // 버튼 이동(10·50·100·500·1000mm) 뒤 — 누른 보폭 **그대로** 둔 채, 옮긴 끝이 다른 기준점과
  // 15mm 안으로 맞았는지만 밝은 점선과 `정렬` 배지로 알려 준다.
  // (v77 — 2026-11-27 사용자 "다른곳에 정렬하더니 배관을 가져가버리네": 예전 alignSnapMoved는
  //  ±30mm 안이면 X·Y·Z 어느 축이든 좌표를 끌어당겨, +10mm를 눌렀는데 배관이 다른 자리로
  //  튀었다. 이제 버튼 이동은 절대 좌표를 바꾸지 않는다 — 보여 주기만 한다.)
  alignShowMoved(items, tolMm) {
    const list = items || [];
    if (!list.length) return null;
    const tol = (tolMm == null ? 15 : tolMm) / 1000;
    const moving = new Set(list.map((it) => (it.spec || it).id));
    const refs = this.alignRefPoints(moving);
    if (!refs.length) return null;
    const pts = [];
    list.forEach((it) => {
      const spec = it.spec || it;
      if (!spec) return;
      if (Array.isArray(spec.points) && spec.points.length >= 2) {
        pts.push(spec.points[0], spec.points[spec.points.length - 1]);
        return;
      }
      pts.push({ x: Number(spec.x) || 0, y: Number(spec.y) || 0, z: Number(spec.z) || 0 });
      equipPorts(spec).forEach((n) => { if (n && n.tip) pts.push(n.tip); });
    });
    const hits = [];
    const seen = new Set();
    pts.forEach((q) => {
      if (!q) return;
      const probe = this.align3DProbe(q, { refs, tol });
      if (!probe) return;
      probe.hits.forEach((h) => {
        const key = `${h.axis}:${h.ref.label}:${h.ref.p.x.toFixed(2)}:${h.ref.p.y.toFixed(2)}:${h.ref.p.z.toFixed(2)}`;
        if (seen.has(key)) return;
        seen.add(key);
        hits.push({ ...h, from: { x: q.x, y: q.y, z: q.z } });
      });
    });
    if (!hits.length) return null;
    hits.sort((a, b) => a.d - b.d);
    const top = hits.slice(0, 3);
    const best = top[0];
    return {
      from: { x: best.from.x, y: best.from.y, z: best.from.z },
      probe: { p: { x: best.from.x, y: best.from.y, z: best.from.z }, hits: top, dist: best.d },
      txt: this.alignAxesText(top),
    };
  }

  // ── ✨ 드래그 중 3축 정렬 (v77) ────────────────────────────────────────
  // 사용자(2026-11-27): "드래그 할때 떠야 그 위치를 잡지" / "정렬선만 표시 해주고" —
  // 배관·여러 개를 손가락으로 끌고 있는 동안, 옮기는 배관의 양 끝(부속·장비는 중심·노즐 끝)이
  // 다른 배관 끝·엘보 중심·노즐과 X(거리)·Z(길이) 45mm 안으로 오면 밝은 점선과 `정렬` 배지를
  // 실시간으로 띄운다. 바닥 드래그는 높이가 바뀌지 않으므로 X·Z만 본다.
  // 좌표는 끌어가지 않는다(snap:false로 부른다) — 움직이는 도중에 배관을 가져가면 안 된다.
  //  · 돌려주는 값 { dx, dz, from, probe } — dx·dz는 고른 것 전부에 똑같이 더할 보정.
  //  · snap:false면 좌표는 건드리지 않고 "거의 맞음"만 알려 준다(신축 드래그처럼 축에 묶인 이동).
  //  · 보정은 축별 허용치(tol, 기본 45mm)를 넘지 않고, 두 축을 합쳐도 80mm를 넘지 않는다 —
  //    손가락 밑에서 배관이 다른 곳으로 확 튀지 않게 (2026-11-27 "배관을 가져가버리네").
  alignDragSnap(items, movingIds, opts) {
    const o = opts || {};
    const list = items || [];
    if (!list.length || !this.scene) return null;
    const tol = o.tol == null ? 0.045 : o.tol;
    const snap = o.snap !== false;
    const refs = this.alignRefPoints(movingIds);
    if (!refs.length) return null;
    const pts = [];
    list.forEach((it) => {
      const spec = it.spec || it;
      if (!spec) return;
      if (Array.isArray(spec.points) && spec.points.length >= 2) {
        pts.push(spec.points[0], spec.points[spec.points.length - 1]);
        return;
      }
      // 장비·부속 — 중심과 접합면(노즐 끝) 둘 다 본다.
      pts.push({ x: Number(spec.x) || 0, y: Number(spec.y) || 0, z: Number(spec.z) || 0 });
      equipPorts(spec).forEach((n) => { if (n && n.tip) pts.push(n.tip); });
    });
    if (!pts.length) return null;
    const best = { x: null, z: null };
    pts.forEach((q) => {
      const probe = this.align3DProbe(q, { refs, tol });
      if (!probe) return;
      probe.hits.forEach((h) => {
        if (h.axis !== 'x' && h.axis !== 'z') return;   // 높이 Y는 드래그로 바꿀 수 없다
        if (!best[h.axis] || h.d < best[h.axis].h.d) best[h.axis] = { h, q };
      });
    });
    if (!best.x && !best.z) return null;
    const hits = [];
    const dx = snap && best.x ? r3(best.x.h.ref.p.x - best.x.q.x) : 0;
    const dz = snap && best.z ? r3(best.z.h.ref.p.z - best.z.q.z) : 0;
    // 두 축 보정을 합쳐도 80mm를 넘지 않는다 — 손가락에서 멀리 튀는 스냅은 하지 않는다.
    if (Math.hypot(dx, dz) > 0.08) return null;
    if (best.x) {
      const q = best.x.q;
      hits.push({ ...best.x.h, from: { x: snap ? best.x.h.ref.p.x : q.x, y: q.y, z: q.z } });
    }
    if (best.z) {
      const q = best.z.q;
      hits.push({ ...best.z.h, from: { x: q.x, y: q.y, z: snap ? best.z.h.ref.p.z : q.z } });
    }
    const anchor = (best.x || best.z).q;
    const p = { x: r3(anchor.x + dx), y: anchor.y, z: r3(anchor.z + dz) };
    return { dx, dz, from: p, probe: { p, hits, dist: Math.max(...hits.map((h) => h.d)) } };
  }

  // ── 🧲 옮긴 배관 끝 자석 (v74) ────────────────────────────────────────
  // 배관을 방향 버튼·드래그로 옮겼 때 끝점이 기존 접합면(엘보 두 끝·밸브·스트레이너·플랜지 면·
  // 티 3포트·장비 노즐·다른 배관 끝) 15cm 안에 오면, 2~3cm 틈을 남기지 않고 정확히 0.000m로 붙인다.
  // (2026-11-26 `32085` "자동으로 안붙네" — 게이트밸브 위 엘보 입구 바로 앞에서 톱이 남았다)
  //  · 고른 것이 여러 개면 모두 같은 Δ만큼 함께 밀어 서로 자리를 지킨다.
  //  · 🧲 자석을 꺼 두면 아무것도 하지 않는다.
  // v136 — 스펙의 '접촉 자리' 목록: 배관은 양 끝(바깥으로 뻗는 방향 축과 함께),
  //  부속·장비는 equpConnectFaces 접합면(없으면 노즐 끝). 자석 스냅·미세 맞춤이 같이 쓴다.
  specAnchorPoints(spec) {
    if (!spec) return [];
    if (Array.isArray(spec.points)) {
      const pts = spec.points || [];
      if (pts.length < 2) return [];
      const unit = (q, o) => {
        const dx = q.x - o.x, dy = q.y - o.y, dz = q.z - o.z;
        const l = Math.hypot(dx, dy, dz) || 1;
        return { x: dx / l, y: dy / l, z: dz / l };
      };
      const a = pts[0], b = pts[pts.length - 1];
      return [
        { p: a, axis: unit(a, pts[1]), label: `${spec.name || '배관'} 시작`, idx: 0 },
        { p: b, axis: unit(b, pts[pts.length - 2]), label: `${spec.name || '배관'} 끝`, idx: pts.length - 1 },
      ];
    }
    const out = [];
    try {
      equipConnectFaces(spec).forEach((n) => {
        if (!n || !n.tip) return;
        out.push({ p: n.tip, axis: n.axis || null, nid: n.nid,
          label: `${spec.name || '부속'} ${n.label || (n.nid === 'legA' ? '입구' : n.nid === 'legB' ? '출구' : TEE_PORT_LABELS[n.nid] || '접합면')}` });
      });
    } catch (err) { /* ignore */ }
    if (!out.length) {
      try {
        equipNozzles(spec).forEach((n) => {
          if (n && n.tip) out.push({ p: n.tip, axis: n.axis || null, dir: n.dir,
            label: `${spec.name || '장비'} ${NOZZLE_LABELS[n.dir] || ''} 노즐`.trim() });
        });
      } catch (err) { /* ignore */ }
    }
    return out;
  }

  // v136 — 맞출 상대(다른 배관 끝·부속 접합면·장비 노즐)와 그 축. 옮기는 것(excludeIds)은 뺀다.
  alignTargets3D(excludeIds) {
    const ex = excludeIds instanceof Set ? excludeIds : new Set(excludeIds || []);
    const out = [];
    (this.state.equipment || []).forEach((e) => {
      if (!e || ex.has(e.id)) return;
      try {
        equipConnectFaces(e).forEach((n) => {
          if (n && n.tip) out.push({ p: n.tip, axis: n.axis || null, id: e.id,
            label: `${e.name || '부속'} ${n.label || (n.nid === 'legA' ? '입구' : n.nid === 'legB' ? '출구' : TEE_PORT_LABELS[n.nid] || '접합면')}` });
        });
      } catch (err) { /* ignore */ }
      try {
        equipNozzles(e).forEach((n) => {
          if (n && n.tip) out.push({ p: n.tip, axis: n.axis || null, id: e.id,
            label: `${e.name || '장비'} ${NOZZLE_LABELS[n.dir] || ''} 노즐`.trim() });
        });
      } catch (err) { /* ignore */ }
    });
    (this.state.pipes || []).forEach((p) => {
      if (!p || ex.has(p.id)) return;
      const pts = p.points || [];
      if (pts.length < 2) return;
      const unit = (q, o) => {
        const dx = q.x - o.x, dy = q.y - o.y, dz = q.z - o.z;
        const l = Math.hypot(dx, dy, dz) || 1;
        return { x: dx / l, y: dy / l, z: dz / l };
      };
      const a = pts[0], b = pts[pts.length - 1];
      out.push({ p: a, axis: unit(a, pts[1]), id: p.id, label: `${p.name || '배관'} 시작` });
      out.push({ p: b, axis: unit(b, pts[pts.length - 2]), id: p.id, label: `${p.name || '배관'} 끝` });
    });
    return out;
  }

  // v136 — 1~15mm(또는 opts.tol) 미세 어긋남 자동 중심 맞춤.
  //  · 마주 보는 접합면이 1~15mm 안으로 어긋나 있으면 그 틈을 닫아 0.0mm로 붙인다.
  //  · 같은 축(수직선 X·Z 등)의 옆 어긋남만 1~15mm이고 축 방향으로 인접(≤0.15m)하면
  //    옆 좌표만 0.0mm로 맞춰 중심축을 일치시킨다(축 방향 틈은 그대로 둔다).
  //  · 15mm를 넘는 의도적 이격은 건드리지 않는다. 🧲 자석이 꺼져 있으면 아무것도 안 한다(force 예외).
  microAlignSnap(items, opts) {
    const o = opts || {};
    if (!this.magnetSnap && !o.force) return null;
    const list = items || [];
    if (!list.length) return null;
    const tol = o.tol == null ? 0.015 : o.tol;
    const min = 0.0005;
    const axialMax = o.axial == null ? 0.15 : o.axial;
    const moving = new Set(list.map((it) => (it.spec || it).id));
    const targets = this.alignTargets3D(moving);
    if (!targets.length) return null;
    const skip = o.skipKeys || null;
    let best = null;
    list.forEach((it) => {
      const spec = it.spec || it;
      this.specAnchorPoints(spec).forEach((mp) => {
        if (!mp || !mp.p) return;
        targets.forEach((t) => {
          if (!t || !t.p) return;
          if (skip && skip.has(magnetKey(t.p))) return;
          const dx = t.p.x - mp.p.x, dy = t.p.y - mp.p.y, dz = t.p.z - mp.p.z;
          const d = Math.hypot(dx, dy, dz);
          let cand = null;
          if (!mp.axis || !t.axis) {
            // 축이 없는 상대 — 1~15mm 틈이면 그대로 붙인다
            if (d > min && d <= tol) cand = { kind: 'face', score: d, delta: { x: dx, y: dy, z: dz }, port: t, spec, from: { x: mp.p.x, y: mp.p.y, z: mp.p.z } };
          } else {
            const dot = mp.axis.x * t.axis.x + mp.axis.y * t.axis.y + mp.axis.z * t.axis.z;
            if (Math.abs(dot) > 0.7) {
              // 같은 줄(마주 보기 또는 나란함) — 축에 수직인 옆 어긋남(lat)과 축 방향 거리(along)
              const ax = t.axis;
              const along = dx * ax.x + dy * ax.y + dz * ax.z;
              const lx = dx - ax.x * along, ly = dy - ax.y * along, lz = dz - ax.z * along;
              const lat = Math.hypot(lx, ly, lz);
              const facing = dot < -0.7;
              // gap > 0: 두 면이 떨어진 틈 · gap < 0: 끼워넣은 겹침(ov 4mm 설계) — 겹침은 건드리지 않는다
              const gap = facing ? -along : 0;
              if (lat > min && lat <= tol && Math.abs(along) <= axialMax) {
                if (facing && gap > min && gap <= tol) {
                  // 마주 보고 있고 틈도 15mm 안 — 틈과 옆 어긋남을 한 번에 0.0mm로
                  cand = { kind: 'face', score: d, delta: { x: dx, y: dy, z: dz }, port: t, spec, from: { x: mp.p.x, y: mp.p.y, z: mp.p.z } };
                } else {
                  // 옆 어긋남만 0.0mm로 맞춰 중심축을 일치시킨다(축 방향 틈은 그대로).
                  //  축 방향으로 멀수록 살짝 뒷순위 — 바로 닿은 배관 끝을 먼저 본다.
                  cand = { kind: 'axis', score: lat + Math.abs(along) * 0.05, delta: { x: lx, y: ly, z: lz }, port: t, spec, from: { x: mp.p.x, y: mp.p.y, z: mp.p.z } };
                }
              }
              // 중심축이 이미 같은 앞뒤 틈(틈·겹침)만은 끌지 않는다 — 배관은 원래 4mm 겹치게 놓이고,
              //  플랜지 틈새에서 다음 부속 면이 15mm 안에 있는 경우가 흔하다(예시 도면 1,000→1,011 오류).
            }
          }
          if (cand && (!best || cand.score < best.score)) best = cand;
        });
      });
    });
    if (!best) return null;
    const dl = { x: r3(best.delta.x), y: r3(best.delta.y), z: r3(best.delta.z) };
    if (!dl.x && !dl.y && !dl.z) return null;
    list.forEach((it) => {
      const spec = it.spec || it;
      if (Array.isArray(spec.points)) {
        spec.points.forEach((q) => {
          q.x = r3(q.x + dl.x);
          q.y = Math.max(0, r3(q.y + dl.y));
          q.z = r3(q.z + dl.z);
        });
        return;
      }
      spec.x = r3((Number(spec.x) || 0) + dl.x);
      spec.y = Math.max(0, r3((Number(spec.y) || 0) + dl.y));
      spec.z = r3((Number(spec.z) || 0) + dl.z);
    });
    return { ...best, delta: dl };
  }

  // v136 — 이동 전에 이미 맞춰져 있던 상대(틈 0·중심축 일치)의 키 — 보폭 이동으로 그 자리를
  //  떠날 때 다시 끌려 돌아가지 않게 건너뛴다(기존 preContact 와 같은 역할).
  microAlignSkipKeys(items) {
    const keys = new Set();
    const list = items || [];
    if (!list.length) return keys;
    const moving = new Set(list.map((it) => (it.spec || it).id));
    const targets = this.alignTargets3D(moving);
    if (!targets.length) return keys;
    list.forEach((it) => {
      const spec = it.spec || it;
      this.specAnchorPoints(spec).forEach((mp) => {
        if (!mp || !mp.p) return;
        targets.forEach((t) => {
          const dx = t.p.x - mp.p.x, dy = t.p.y - mp.p.y, dz = t.p.z - mp.p.z;
          const d = Math.hypot(dx, dy, dz);
          if (d < 0.0005) { keys.add(magnetKey(t.p)); return; }
          if (!mp.axis || !t.axis) return;
          const dot = mp.axis.x * t.axis.x + mp.axis.y * t.axis.y + mp.axis.z * t.axis.z;
          if (Math.abs(dot) <= 0.7) return;
          const ax = t.axis;
          const along = dx * ax.x + dy * ax.y + dz * ax.z;
          const lat = Math.hypot(dx - ax.x * along, dy - ax.y * along, dz - ax.z * along);
          if (lat < 0.0005 && Math.abs(along) <= 0.15) keys.add(magnetKey(t.p));
        });
      });
    });
    return keys;
  }

  // ── 🧲 맞춤 (v136) — 이미 어긋난 배관·부속을 한 번에 0.0mm로 ──────────────────
  //  고른 것의 접합면·배관 끝에서 가장 가까운 상대 접합면·노즐·배관 끝(60mm 안)을 찾아
  //  마주 보는 면이면 그 틈을 닫고, 같은 축이면 옆 어긋남(X·Z)을 0.0mm로 맞춘다.
  //  🧲 자석이 꺼져 있어도 사용자가 버튼을 눌렀으면 동작한다. 60mm 안에 없으면 안내만 한다.
  // v137 — 이미 접합면 또는 같은 축(중심축)에 0.5mm 안으로 맞아 있는지 — 60mm 안에 맞출 대상이
  //  아예 없는 경우와 구분하려고 shares: microAlignSnap 과 같은 기준(대상 3D 좌표·축)으로 살핀다.
  // v140 — 축 일치도 **실제 거리(0~5mm)** 만 이미 맞음으로 본다 — 예전엔 같은 직선 위에 있기만 하면
  //  축 방향으로 150mm 떨어져 있어도 "이미 중심축에 맞아 있습니다 (0.0mm)"가 떠서, 배관을 500mm
  //  옮긴 뒤에도 그 안내가 나왔다(묘즈 v139 재검증). 이제 d ≤ 5mm 만 이미 맞음이고 그 밖은 "60mm 안에 …".
  alreadyAlignedTarget(items) {
    const list = items || [];
    if (!list.length) return null;
    const moving = new Set(list.map((it) => (it.spec || it).id));
    const targets = this.alignTargets3D(moving);
    if (!targets.length) return null;
    let face = null, axis = null;
    const ALREADY = 0.005;                  // 이미 맞음으로 보는 최대 거리 5mm
    list.forEach((it) => {
      const spec = it.spec || it;
      this.specAnchorPoints(spec).forEach((mp) => {
        if (!mp || !mp.p) return;
        targets.forEach((t) => {
          if (!t || !t.p) return;
          const dx = t.p.x - mp.p.x, dy = t.p.y - mp.p.y, dz = t.p.z - mp.p.z;
          const d = Math.hypot(dx, dy, dz);
          if (d <= 0.0005 && !face) face = t;
          if (!mp.axis || !t.axis) return;
          if (d > ALREADY) return;            // v140 — 5mm 밖은 이미 맞음이 아니다
          const dot = mp.axis.x * t.axis.x + mp.axis.y * t.axis.y + mp.axis.z * t.axis.z;
          if (Math.abs(dot) <= 0.7) return;
          const ax = t.axis;
          const along = dx * ax.x + dy * ax.y + dz * ax.z;
          const lat = Math.hypot(dx - ax.x * along, dy - ax.y * along, dz - ax.z * along);
          if (lat <= 0.0005 && Math.abs(along) <= ALREADY && !axis) axis = t;
        });
      });
    });
    return face ? { kind: 'face', port: face } : (axis ? { kind: 'axis', port: axis } : null);
  }

  snapSelectedToNearest() {
    const items = this.selectedSpecs();
    if (!items.length) { this.toast('맞출 배관·부속을 먼저 고르세요.', { type: 'err' }); return; }
    this.pushUndo('🧲 맞춤');
    const res = this.microAlignSnap(items, { force: true, tol: 0.06, axial: 0.30 });
    if (!res) {
      this.undoStack.pop();
      // v137 — 이미 0.5mm 안으로 맞아 있으면 "대상 없음"이 아니라 "이미 맞음"으로 안내
      const done = this.alreadyAlignedTarget(items);
      if (done) {
        const kd = done.kind === 'axis' ? '중심축' : '접합면';
        const where = done.port && done.port.label ? ` (${done.port.label})` : '';
        this.toast(`이미 ${kd}에 맞아 있습니다 (0.0mm)${where}`, { type: 'ok', timeout: 2600 });
        return;
      }
      this.toast('60mm 안에 맞출 접합면·중심축이 없습니다 — 더 가까이 옮긴 뒤 눌러 주세요.', { type: 'err' });
      return;
    }
    this.rebuild();
    const dmm = Math.round(res.score * 1000 * 10) / 10;
    const kind = res.kind === 'axis' ? '중심축' : '접합면';
    this.lastMove = `🧲 ${res.port.label} ${kind} 맞춤 · 0.0mm`;
    this.toast(`🧲 ${res.port.label} ${kind}에 맞췄어요 · 0.0mm${res.kind === 'face' && dmm ? ` (${dmm}mm 틈 닫음)` : ''}`,
      { type: 'ok', action: '되돌리기', onAction: () => this.undo() });
  }

  // ── 🎯 직선 맞춤 (v146) ────────────────────────────────────────────────
  //  고른 배관·부속(들)을 3D에서 **다른 배관·부속을 톡 눌러** 그 중심선·포트 축에 0.0mm 일직선으로 맞춘다.
  //  사용자 제보(v145 사진 34821): 아래 가로 배관 위 티 분기관을 위쪽 세로 배관과 일직선으로 맞추려는데
  //  기존 🧲 맞춤은 60mm 안에서만 동작해 감으로 맞춰야 했다.
  //  · 어긋난 수평 축(X 또는 Z) 하나만 옮긴다 — 얹힌 가로 배관 축·높이(Y)는 건드리지 않는다.
  //  · 다시 누르거나 ESC·빈 곳 탭으로 취소한다.
  // v153 — 3종 맞춤: 'xz' ↔️ 좌우 맞춤 · 'y' ↕️ 높이 맞춤 · 'all' 🎯 전체 일직선.
  togglePickAlign(kind) {
    const k = kind === 'y' ? 'y' : (kind === 'all' ? 'all' : 'xz');
    if (this.pickAlignMode && this.pickAlignKind === k) { this.cancelPickAlign(); return; }
    this.startPickAlign(k);
  }

  startPickAlign(kind) {
    const k = kind === 'y' ? 'y' : (kind === 'all' ? 'all' : 'xz');
    const items = this.selectedSpecs();
    if (!items.length) { this.toast('맞출 배관·부속을 먼저 고르세요.', { type: 'err' }); return; }
    if (this.mode !== '3d') { this.toast('🎯 직선 맞춤은 3D 모드에서 씁니다.', { type: 'err' }); return; }
    this.pickAimId = null;
    this.pickAlignKind = k;
    this.pickAlignMode = true;
    const label = k === 'y' ? '↕️ 높이 맞춤' : (k === 'all' ? '🎯 전체 일직선' : '↔️ 좌우 맞춤');
    const bar = $('#pickBar');
    if (bar) bar.hidden = false;
    const pinfo = $('#pickBarInfo');
    if (pinfo) pinfo.textContent = `${label} — 3D에서 맞출 배관·부속을 톡 누르세요 · 다시 누르면 취소`;
    this.renderProps();
    this.toast(`${label} — 3D에서 맞출 배관이나 부속을 톡 누르세요. (다시 누르거나 ESC·빈 곳을 누르면 취소)`);
    this.markDirty();
  }

  cancelPickAlign(quiet) {
    if (!this.pickAlignMode) return;
    this.pickAlignMode = false;
    const bar = $('#pickBar');
    if (bar) bar.hidden = true;
    this.renderProps();
    if (!quiet) this.toast('🎯 직선 맞춤을 취소했습니다.');
    this.markDirty();
  }

  // ── 🎯 이쪽 보게 돌리기 (v148 · v149 엘보 추가) ──────────────────────────
  //  사용자 제보(사진 34843): 대각선 에코라인 100A 배관 위 TE-124 티 분기와 파란 50A 엘보 끝을
  //  연결하려는데 정확한 회전 각도를 몰라 연결이 안 됐다.
  //  · 티 — 분기 포트가 3D에서 톡 누른 대상(엘보 끝·배관 끝·부속 포트)을 바라보도록
  //    본관 축(spec.dir = 티 로컬 +X = roll 이 도는 축) 둘레로 roll 각도를 계산해 돌린다.
  //  · 외벽 용접 소켓·니쁠·계기 — 배관 중심축 둘레로 공전(orbitGaugeOnPipe)시켜 normal 이 대상을 보게 한다.
  //  · v149 엘보(elbow·elbow45) — 입구 배관 축(legA) 둘레로 출구(legB)만 돌려 대상을 바라보게 한다.
  //    꺾임 각도(bend)와 입구 접합면은 그대로다(사용자 지시: "엘보 자동조준기능은 빼고 이쪽보게 돌리기를 넣어줘").
  //  · 실행취소 1회로 원래 각도로 돌아간다.
  pickAimBar(show, text) {
    const bar = $('#pickBar');
    if (bar) bar.hidden = !show;
    const info = $('#pickBarInfo');
    if (info) info.textContent = text || '🎯 맞출 배관이나 부속을 톡 누르세요 · 다시 누르면 취소';
  }

  togglePickAim(spec) {
    const isElbow = !!spec && (spec.type === 'elbow' || spec.type === 'elbow45');
    if (!spec || !(spec.type === 'tee' || isSideMounted(spec) || isElbow)) return;
    if (this.pickAimId === spec.id) { this.cancelPickAim(); return; }
    if (this.mode !== '3d') { this.toast('🎯 이쪽 보게 돌리기는 3D 모드에서 씁니다.', { type: 'err' }); return; }
    if (this.pickAlignMode) { this.pickAlignMode = false; }
    this.pickAimId = spec.id;
    this.pickAimBar(true, isElbow
      ? '🎯 이쪽 보게 돌리기 — 엘보 출구가 바라볼 대상(티 분기·배관 끝·부속 포트)을 3D에서 톡 누르세요 · 다시 누르면 취소'
      : '🎯 이쪽 보게 돌리기 — 바라볼 대상(엘보·배관 끝·부속 포트)을 3D에서 톡 누르세요 · 다시 누르면 취소');
    this.renderProps();
    this.toast(isElbow
      ? '🎯 이쪽 보게 돌리기 — 엘보 출구가 바라볼 대상(티 분기·배관 끝·접속구)을 3D에서 톡 누르세요. (입구는 붙은 자리 그대로 · 꺾임 각도 유지)'
      : '🎯 이쪽 보게 돌리기 — 분기가 바라볼 대상(엘보 끝·배관 끝·접속구)을 3D에서 톡 누르세요.');
    this.markDirty();
  }

  cancelPickAim(quiet) {
    if (!this.pickAimId) return;
    this.pickAimId = null;
    this.pickAimBar(false);
    this.renderProps();
    if (!quiet) this.toast('🎯 이쪽 보게 돌리기를 취소했습니다.');
    this.markDirty();
  }

  // 대상 선택 모드에서 3D 탭 — 가장 가까운 접속구·포트(없으면 레이캐스트로 맞은 표면)를 대상으로 잡는다.
  tryPickAimAt(ev) {
    const spec = this.state.equipment.find((e) => e.id === this.pickAimId);
    if (!spec) { this.pickAimId = null; this.pickAimBar(false); return true; }
    let target = null;
    let label = '';
    const t = this.connectTargetAt(ev, 44, { skipEquipId: spec.id });
    if (t && t.p) { target = t.p; label = t.label || '대상'; }
    if (!target) {
      const ray = this.raycastAt(ev);
      const hit = this.firstPickHit(ray);
      if (hit && hit.point) {
        if (hit.kind === 'equipment' && hit.id === spec.id) {
          this.toast('🎯 향할 대상(다른 엘보 끝·배관 끝·접속구)을 톡 누르세요 — 자기 자신은 제외됩니다.', { type: 'err' });
          return true;
        }
        target = { x: hit.point.x, y: hit.point.y, z: hit.point.z };
        const nm = hit.kind === 'pipe'
          ? (this.state.pipes.find((p) => p.id === hit.id) || {}).name
          : (this.state.equipment.find((e) => e.id === hit.id) || {}).name;
        label = nm || '대상';
      }
    }
    if (!target) { this.cancelPickAim(); return true; }       // 빈 곳을 톡 → 취소
    if (spec.type === 'tee') this.turnTeeBranchTo(spec, target, label);
    else if (spec.type === 'elbow' || spec.type === 'elbow45') this.turnElbowTo(spec, target, label);
    else this.turnSideFittingTo(spec, target, label);
    return true;
  }

  // v149 — 엘보의 출구(legB)가 target 을 바라보도록, 입구 배관 축 u(= legA 축) 둘레로 엘보를 강체 회전한다.
  //  · 회전축이 입구 접합면 중심을 지나므로 입구 접합면(legA tip)과 중심 C 는 제자리 그대로다.
  //  · 꺾임 각도(bend, 90°·45°·임의)는 절대 바꾸지 않는다 — legB 는 u 에 대해 일정한 원뿔 각도
  //    (u·legB = -cos bend)를 유지한 채 수직 평면 위에서만 돈다. 그래서 target 방향의 수직 평면 투영을
  //    출구 투영이 가장 정면으로 바라보는 회전각 delta 를 계산해 inDir·outDir 를 돌린다(자세 = elbowBasis).
  //  · 실행취소 1회로 원래 각도로 돌아간다.
  turnElbowTo(spec, target, label) {
    const clearMode = () => { this.pickAimId = null; this.pickAimBar(false); };
    const faces = equipConnectFaces(spec);
    const legA = faces.find((f) => f.nid === 'legA');
    const legB = faces.find((f) => f.nid === 'legB');
    if (!legA || !legB) {
      clearMode(); this.renderProps();
      this.toast('엘보의 입구·출구 방향을 찾지 못했습니다.', { type: 'err' });
      return;
    }
    const u = { x: legA.axis.x, y: legA.axis.y, z: legA.axis.z };
    const C = { x: Number(spec.x) || 0, y: Number(spec.y) || 0, z: Number(spec.z) || 0 };
    const w = { x: target.x - C.x, y: target.y - C.y, z: target.z - C.z };
    const wl = Math.hypot(w.x, w.y, w.z);
    // 입구 배관 축 u 에 수직인 평면으로 target 방향·현재 출구 방향을 투영
    const wAlong = w.x * u.x + w.y * u.y + w.z * u.z;
    const wp = { x: w.x - u.x * wAlong, y: w.y - u.y * wAlong, z: w.z - u.z * wAlong };
    const wpl = Math.hypot(wp.x, wp.y, wp.z);
    const b = { x: legB.axis.x, y: legB.axis.y, z: legB.axis.z };
    const bAlong = b.x * u.x + b.y * u.y + b.z * u.z;
    const bp = { x: b.x - u.x * bAlong, y: b.y - u.y * bAlong, z: b.z - u.z * bAlong };
    const bpl = Math.hypot(bp.x, bp.y, bp.z);
    if (wl < 0.02 || wpl < Math.max(0.005, wl * 0.05) || bpl < 0.02) {
      clearMode(); this.renderProps();
      this.toast('🎯 대상이 입구 배관 축 위에 있어 돌릴 방향을 정할 수 없습니다 — 옆으로 떨어진 대상(티 분기·배관 끝)을 톡 누르세요.', { type: 'err' });
      return;
    }
    // 축 u 오른손 양수 회전각 — bp 를 wp 에 포갤 때의 delta
    const cross = { x: bp.y * wp.z - bp.z * wp.y, y: bp.z * wp.x - bp.x * wp.z, z: bp.x * wp.y - bp.y * wp.x };
    const sinA = (u.x * cross.x + u.y * cross.y + u.z * cross.z) / (bpl * wpl);
    const cosA = (bp.x * wp.x + bp.y * wp.y + bp.z * wp.z) / (bpl * wpl);
    const deltaDeg = Math.atan2(sinA, cosA) * 180 / Math.PI;
    clearMode();
    if (Math.abs(deltaDeg) < 0.05) {
      this.renderProps(); this.markDirty();
      this.toast(`🎯 이미 ${label}을(를) 바라보고 있습니다 · 0.0°`, { type: 'ok' });
      return;
    }
    this.pushUndo('🎯 이쪽 보게 돌리기');
    // 회전 전 엘보 출구 자리 — 돌린 뒤 커서를 새 출구로 옮긴다(syncCursorToElbow)
    const eb = this.elbowFacesFor(spec);
    // 입구 접합면 앵커 — 회전축이 이 점을 지나므로 제자리여야 한다.
    const anchor = { nid: 'legA', point: { x: legA.tip.x, y: legA.tip.y, z: legA.tip.z }, ax: { x: -u.x, y: -u.y, z: -u.z } };
    const th = deltaDeg * Math.PI / 180;
    const c = Math.cos(th), s = Math.sin(th);
    const rotU = (v) => {
      const d = v.x * u.x + v.y * u.y + v.z * u.z;
      const cx = u.y * v.z - u.z * v.y, cy = u.z * v.x - u.x * v.z, cz = u.x * v.y - u.y * v.x;
      return {
        x: v.x * c + cx * s + u.x * d * (1 - c),
        y: v.y * c + cy * s + u.y * d * (1 - c),
        z: v.z * c + cz * s + u.z * d * (1 - c),
      };
    };
    const nB = rotU(b);
    // inDir·outDir 를 u 둘레로 강체 회전하고, 덧씌워 둔 yaw·pitch·roll 은 여기에 흡수해 비운다.
    //  → equipBasis(elbowBasis(inDir, outDir)) 가 정확히 R(u, delta) 만큼 돌아간 자세와 같다. bend 는 손대지 않는다.
    spec.inDir = [r3(u.x), r3(u.y), r3(u.z)];
    spec.outDir = [r3(nB.x), r3(nB.y), r3(nB.z)];
    delete spec.yaw; delete spec.pitch; delete spec.roll;
    // 입구 접합면 틈 0.000m 유지 + 커서를 새 출구로
    const kept = this.reseatFitting(spec, anchor);
    const synced = eb ? this.syncCursorToElbow(spec, eb) : false;
    this.rebuild();
    this.markDirty();
    const degTxt = Math.round(Math.abs(deltaDeg) * 10) / 10;
    const bend = elbowBendOf(spec);
    this.lastMove = `🎯 ${label} 방향으로 ${degTxt}° 회전`;
    this.toast(`🎯 ${spec.name} — ${label}을(를) 바라보게 ${degTxt}° 돌렸습니다 · 꺾임 ${bend}° 그대로 · 입구 접합면 ${kept ? '제자리' : '0.0mm'}`,
      { type: 'ok', action: '되돌리기', onAction: () => this.undo() });
  }

  // 티 분기 포트가 target 을 바라보도록 본관 축(roll 회전축) 둘레로 돌린다.
  turnTeeBranchTo(spec, target, label) {
    const ports = teePorts(spec);
    const br = ports.find((p) => p.nid === 'branch');
    const run = ports.find((p) => p.nid === 'runB') || ports.find((p) => p.nid === 'runA');
    if (!br || !run) {
      this.pickAimId = null; this.pickAimBar(false); this.renderProps();
      this.toast('티 분기 방향을 찾지 못했습니다.', { type: 'err' });
      return;
    }
    // 회전축 u = 본관(직진) 포트 방향 = 티 로컬 +X = roll 이 도는 축 (teeRollBasis 와 같은 순서)
    const u = run.axis;
    const C = { x: Number(spec.x) || 0, y: Number(spec.y) || 0, z: Number(spec.z) || 0 };
    const w = { x: target.x - C.x, y: target.y - C.y, z: target.z - C.z };
    const wl = Math.hypot(w.x, w.y, w.z);
    const along = w.x * u.x + w.y * u.y + w.z * u.z;
    const d = { x: w.x - u.x * along, y: w.y - u.y * along, z: w.z - u.z * along };
    const dl = Math.hypot(d.x, d.y, d.z);
    if (wl < 0.02 || dl < Math.max(0.005, wl * 0.05)) {
      this.pickAimId = null; this.pickAimBar(false); this.renderProps();
      this.toast('🎯 대상이 배관 축 바로 위에 있어 돌릴 방향을 정할 수 없습니다 — 옆으로 떨어진 대상(엘보 끝·배관 끝)을 톡 누르세요.', { type: 'err' });
      return;
    }
    const b = br.axis;
    const cross = { x: b.y * d.z - b.z * d.y, y: b.z * d.x - b.x * d.z, z: b.x * d.y - b.y * d.x };
    const sinA = (u.x * cross.x + u.y * cross.y + u.z * cross.z) / dl;
    const cosA = (b.x * d.x + b.y * d.y + b.z * d.z) / dl;
    const deltaDeg = Math.atan2(sinA, cosA) * 180 / Math.PI;   // 현재 분기 방향 → 대상 방향 (축 +u 오른손)
    const cur = Number(spec.roll) || 0;
    let next = ((cur + deltaDeg) % 360 + 360) % 360;
    if (next > 180) next -= 360;
    next = Math.round(next * 10) / 10;
    this.pickAimId = null;
    this.pickAimBar(false);
    if (Math.abs(deltaDeg) < 0.05) {
      this.renderProps();
      this.markDirty();
      this.toast(`🎯 이미 ${label}을(를) 바라보고 있습니다 · 0.0°`, { type: 'ok' });
      return;
    }
    this.pushUndo('🎯 이쪽 보게 돌리기');
    if (Math.abs(next) < 0.05) delete spec.roll; else spec.roll = next;
    this.rebuild();
    this.markDirty();
    const degTxt = Math.round(Math.abs(deltaDeg) * 10) / 10;
    this.lastMove = `🎯 ${label} 방향으로 ${degTxt}° 회전`;
    this.toast(`🎯 ${spec.name} — ${label}을(를) 바라보게 ${degTxt}° 돌렸습니다`,
      { type: 'ok', action: '되돌리기', onAction: () => this.undo() });
  }

  // 외벽 용접 소켓·니쁠·계기의 바깥 방향(normal)이 target 을 바라보도록 배관 중심축 둘레로 공전시킨다.
  turnSideFittingTo(spec, target, label) {
    const hit = nearestPipeHit(this.state.pipes, spec);
    const clearMode = () => { this.pickAimId = null; this.pickAimBar(false); };
    if (!hit || hit.dist > 0.9) {
      clearMode(); this.renderProps();
      this.toast('배관에 붙은 외벽 부속·계기만 돌릴 수 있습니다 — 붙일 배관을 찾지 못했습니다.', { type: 'err' });
      return;
    }
    const u = hit.dir;
    const P = { x: hit.px, y: hit.py, z: hit.pz };
    const w = { x: target.x - P.x, y: target.y - P.y, z: target.z - P.z };
    const wl = Math.hypot(w.x, w.y, w.z);
    const along = w.x * u.x + w.y * u.y + w.z * u.z;
    const d = { x: w.x - u.x * along, y: w.y - u.y * along, z: w.z - u.z * along };
    const dl = Math.hypot(d.x, d.y, d.z);
    const n0 = Array.isArray(spec.normal) ? spec.normal : [0, 1, 0];
    const nl = Math.hypot(n0[0], n0[1], n0[2]) || 1;
    const n = { x: n0[0] / nl, y: n0[1] / nl, z: n0[2] / nl };
    // normal 을 관 축에 수직인 평면으로 투영(수치 안전)
    const na = n.x * u.x + n.y * u.y + n.z * u.z;
    const np = { x: n.x - u.x * na, y: n.y - u.y * na, z: n.z - u.z * na };
    const npl = Math.hypot(np.x, np.y, np.z) || 1;
    np.x /= npl; np.y /= npl; np.z /= npl;
    if (wl < 0.02 || dl < Math.max(0.005, wl * 0.05)) {
      clearMode(); this.renderProps();
      this.toast('🎯 대상이 배관 축 바로 위에 있어 돌릴 방향을 정할 수 없습니다 — 옆으로 떨어진 대상(엘보 끝·배관 끝)을 톡 누르세요.', { type: 'err' });
      return;
    }
    const cross = { x: np.y * d.z - np.z * d.y, y: np.z * d.x - np.x * d.z, z: np.x * d.y - np.y * d.x };
    const sinA = (u.x * cross.x + u.y * cross.y + u.z * cross.z) / dl;
    const cosA = (np.x * d.x + np.y * d.y + np.z * d.z) / dl;
    const deltaDeg = Math.atan2(sinA, cosA) * 180 / Math.PI;
    clearMode();
    if (Math.abs(deltaDeg) < 0.05) {
      this.renderProps(); this.markDirty();
      this.toast(`🎯 이미 ${label}을(를) 바라보고 있습니다 · 0.0°`, { type: 'ok' });
      return;
    }
    this.pushUndo('🎯 이쪽 보게 돌리기');
    // orbitGaugeOnPipe 는 normal 을 관 축 둘레로 deg(오른손) 만큼 돌리고 위치·wallAxis 를 다시 잡는다.
    const moved = orbitGaugeOnPipe(this.state.pipes, spec, deltaDeg);
    if (!moved) {
      this.undoStack.pop();
      this.renderProps();
      this.toast('배관에 붙은 외벽 부속·계기만 돌릴 수 있습니다 — 붙일 배관을 찾지 못했습니다.', { type: 'err' });
      return;
    }
    delete spec.yaw; delete spec.pitch;
    this.rebuild();
    this.markDirty();
    const degTxt = Math.round(Math.abs(deltaDeg) * 10) / 10;
    this.lastMove = `🎯 ${label} 방향으로 ${degTxt}° 공전`;
    this.toast(`🎯 ${spec.name} — ${label}을(를) 바라보게 ${degTxt}° 공전 · 외벽 0mm 유지`,
      { type: 'ok', action: '되돌리기', onAction: () => this.undo() });
  }

  // 고른 대상(배관 끝·부속/장비의 접속구)을 축 하나(point + axis)로 펼친 목록 —
  // 가상 연장선과 직선 맞춤이 함께 쓴다. 배관은 양 끝에서 바깥으로 뻗는 진행 방향.
  axisPortsOf(spec) {
    if (!spec) return [];
    if (Array.isArray(spec.points)) {
      const pts = spec.points || [];
      if (pts.length < 2) return [];
      const nm = spec.name || '배관';
      return [
        { kind: 'pipeEnd', nid: 'start', p: { x: pts[0].x, y: pts[0].y, z: pts[0].z }, axis: unit2(pts[1], pts[0]), label: `${nm} 시작` },
        { kind: 'pipeEnd', nid: 'end', p: { x: pts[pts.length - 1].x, y: pts[pts.length - 1].y, z: pts[pts.length - 1].z }, axis: unit2(pts[pts.length - 2], pts[pts.length - 1]), label: `${nm} 끝` },
      ];
    }
    let ports = [];
    try { ports = equipPorts(spec) || []; } catch (err) { ports = []; }
    const out = [];
    ports.forEach((n) => {
      if (!n || !n.tip || !n.axis) return;
      const ax = n.axis;
      const ax0 = Number(ax.x) || 0, ay0 = Number(ax.y) || 0, az0 = Number(ax.z) || 0;
      const l = Math.hypot(ax0, ay0, az0);
      if (!(l > 1e-6)) return;
      const axis = { x: ax0 / l, y: ay0 / l, z: az0 / l };
      const p = { x: n.tip.x, y: n.tip.y, z: n.tip.z };
      const pLabel = n.label || TEE_PORT_LABELS[n.nid] || NOZZLE_LABELS[n.dir] || '';
      const label = `${spec.name || '부속'}${pLabel ? ' ' + pLabel : ''}`;
      const nid = n.nid || n.dir || `port${out.length + 1}`;
      // 같은 자리·같은 축의 중복(노즐+플랜지 등)은 한 줄로
      if (out.some((o) => Math.hypot(o.p.x - p.x, o.p.y - p.y, o.p.z - p.z) < 0.002
        && Math.abs(o.axis.x * axis.x + o.axis.y * axis.y + o.axis.z * axis.z) > 0.999)) return;
      out.push({ kind: 'port', nid, p, axis, label });
    });
    return out;
  }

  // 고른 것들의 대표 중심(월드 좌표) — 가장 가까운 배관 세그먼트·포트를 고르는 기준.
  specsCenter(items) {
    let x = 0, y = 0, z = 0, n = 0;
    (items || []).forEach(({ spec }) => {
      if (!spec) return;
      if (Array.isArray(spec.points) && spec.points.length) {
        spec.points.forEach((q) => { x += q.x; y += q.y; z += q.z; n += 1; });
        return;
      }
      x += Number(spec.x) || 0;
      y += (Number(spec.y) || 0) + Math.min(0.4, (Number(spec.h) || 0.3) * 0.5);
      z += Number(spec.z) || 0;
      n += 1;
    });
    if (!n) return { x: 0, y: 0, z: 0 };
    return { x: x / n, y: y / n, z: z / n };
  }

  nearestPipeSegment(pipe, pt) {
    const pts = (pipe && pipe.points) || [];
    let best = null;
    for (let i = 1; i < pts.length; i += 1) {
      const a = pts[i - 1], b = pts[i];
      const dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z;
      const len = Math.hypot(dx, dy, dz);
      if (len < 1e-6) continue;
      let t = ((pt.x - a.x) * dx + (pt.y - a.y) * dy + (pt.z - a.z) * dz) / (len * len);
      t = Math.max(0, Math.min(1, t));
      const d = Math.hypot(pt.x - (a.x + dx * t), pt.y - (a.y + dy * t), pt.z - (a.z + dz * t));
      if (!best || d < best.d) {
        best = { d, a: { x: a.x, y: a.y, z: a.z }, b: { x: b.x, y: b.y, z: b.z },
          dir: { x: dx / len, y: dy / len, z: dz / len }, len, index: i - 1 };
      }
    }
    return best;
  }

  pointLineDist(p, a, u) {
    const wx = p.x - a.x, wy = p.y - a.y, wz = p.z - a.z;
    const along = wx * u.x + wy * u.y + wz * u.z;
    return Math.hypot(wx - u.x * along, wy - u.y * along, wz - u.z * along);
  }

  // 얹힌 가로 배관 축 — 부속(특히 티)이 올라가 있는 가로 배관의 진행 축('x'|'z', 없으면 null).
  // 세로(Y) 대상에 맞출 때 이 축으로 미끄러지듯 옮겨야 얹힌 배관을 벗어나지 않는다.
  supportHorizontalAxisOf(items) {
    const list = items || [];
    for (const it of list) {
      const spec = it && (it.spec || it);
      if (!spec || Array.isArray(spec.points)) continue;
      const c = { x: Number(spec.x) || 0, y: Number(spec.y) || 0, z: Number(spec.z) || 0 };
      const tips = this.axisPortsOf(spec).map((pf) => pf.p);
      for (const p of (this.state.pipes || [])) {
        const pts = p.points || [];
        for (let i = 1; i < pts.length; i += 1) {
          const a = pts[i - 1], b = pts[i];
          const dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z;
          const l = Math.hypot(dx, dy, dz);
          if (l < 1e-6) continue;
          if (Math.abs(dy) / l > 0.5) continue;             // 가로 배관만
          const ux = dx / l, uz = dz / l;
          const rx = c.x - a.x, rz = c.z - a.z;
          const along = rx * ux + rz * uz;
          const perp = Math.abs(rx * uz - rz * ux);
          let on = perp <= 0.015 && Math.abs(c.y - a.y) <= 0.02 && along >= -0.05 && along <= l + 0.05;
          if (!on) {
            on = tips.some((tp) => {
              const tx = tp.x - a.x, tz = tp.z - a.z;
              const ta = tx * ux + tz * uz;
              return Math.abs(tx * uz - tz * ux) <= 0.02 && Math.abs(tp.y - a.y) <= 0.02 && ta >= -0.05 && ta <= l + 0.05;
            });
          }
          if (on) return Math.abs(ux) >= Math.abs(uz) ? 'x' : 'z';
        }
      }
    }
    return null;
  }

  // 어긋난 수평 축 하나 고르기 — 가로 축 상대면 그 진행 방향에 수직인 축, 세로 축이면 얹힌 배관 축 우선.
  chooseAlignAxis(items, tAxis, wx, wz) {
    if (tAxis) {
      const ax = Math.abs(tAxis.x), ay = Math.abs(tAxis.y), az = Math.abs(tAxis.z);
      if (!(ay >= ax && ay >= az)) return ax >= az ? 'z' : 'x';   // X 방향 → Z, Z 방향 → X
    }
    const sup = this.supportHorizontalAxisOf(items);
    if (sup) {
      const offSup = sup === 'x' ? wx : wz;
      if (Math.abs(offSup) > 0.0005) return sup;
    }
    return Math.abs(wx) >= Math.abs(wz) ? 'x' : 'z';
  }

  // 대상 선택 모드에서 3D 탭 — 맞출 상대(다른 배관·부속·장비)를 찾아 직선 맞춤을 실행한다.
  tryPickAlignAt(ev) {
    if (!this.root) return true;
    const ray = this.raycastAt(ev);
    let hit = this.firstPickHit(ray);
    if (!hit) { const near = this.nearestPick(ev, 32); if (near) hit = near; }
    const items = this.selectedSpecs();
    if (!items.length) { this.cancelPickAlign(true); return true; }
    if (!hit) { this.cancelPickAlign(); return true; }       // 빈 곳을 톡 → 취소
    if (items.some(({ sel }) => sel.kind === hit.kind && sel.id === hit.id)) {
      this.toast('🎯 맞출 상대는 지금 고른 것과 다른 배관·부속을 톡 누르세요.', { type: 'err' });
      return true;
    }
    const targetSpec = hit.kind === 'pipe'
      ? (this.state.pipes || []).find((p) => p.id === hit.id)
      : (this.state.equipment || []).find((e) => e.id === hit.id);
    if (!targetSpec) { this.cancelPickAlign(); return true; }
    this.alignSelectedToTarget(items, targetSpec, this.pickAlignKind || 'xz');
    return true;
  }

  // 🎯 맞춤 실행 (v153 — 3종 · v155 ↔️ 좌우 맞춤 개선) — 탭한 대상에 고른 것들을 0.0mm로.
  //  · 'xz'  ↔️ 좌우 맞춤 : 높이(Y)는 그대로 두고 수평(X·Z)을 맞춘다.
  //        - 대상이 배관(중심선)이면: 기존대로 축 성분을 뺀 wx·wz 중 수직인 수평 축 하나를 0.0mm 로.
  //        - 대상이 부속·엘보·티·밸브·장비의 포트 점이면: 그 점의 수평 좌표(X·Z)에 고른 것을 맞춘다(v155).
  //          상대 포트가 가로(X)여도 X 이동이 살아 있다 — 수평 배관 위에 얹힌 부속은 그 배관 축 방향으로만
  //          미끄러져 배관을 벗어나지 않는다(2026-12-23 `"좌우맞춤했는데 안움직여"` · `"이미 엘보랑 일직선이래"`).
  //  · 'y'   ↕️ 높이 맞춤 : 높이(Y)만 대상 중심 높이에 맞춘다 — X·Z는 그대로.
  //  · 'all' 🎯 전체 일직선 : 높이(Y) + 수평(X·Z) 어긋난 축을 한 번에 → 가상 연장선이 초록색(#4ade80).
  alignSelectedToTarget(items, targetSpec, kind) {
    const k = kind === 'y' ? 'y' : (kind === 'all' ? 'all' : 'xz');
    const ref = this.specsCenter(items);
    let tPoint = null, tAxis = null, tLabel = '', tCenterY = null;
    if (Array.isArray(targetSpec.points)) {
      const seg = this.nearestPipeSegment(targetSpec, ref);
      if (!seg) { this.toast('맞출 배관의 중심선을 찾지 못했습니다.', { type: 'err' }); return; }
      tPoint = seg.a; tAxis = seg.dir; tLabel = `${targetSpec.name || '배관'} 중심선`;
      tCenterY = (seg.a.y + seg.b.y) / 2;
    } else {
      const ports = this.axisPortsOf(targetSpec);
      if (ports.length) {
        let tp = null;
        ports.forEach((pf) => {
          const d = this.pointLineDist(ref, pf.p, pf.axis);
          if (!tp || d < tp.d) tp = { pf, d };
        });
        tPoint = tp.pf.p; tAxis = tp.pf.axis; tLabel = tp.pf.label;
      } else {
        tPoint = { x: Number(targetSpec.x) || 0, y: Number(targetSpec.y) || 0, z: Number(targetSpec.z) || 0 };
        tLabel = targetSpec.name || '부속';
      }
      tCenterY = this.specsCenter([{ spec: targetSpec }]).y;
    }
    // 맞출 원천 — 고른 것들의 배관 끝·포트 중 대상 축과 가장 나란한(같은 방향) 것.
    const srcPorts = [];
    items.forEach(({ spec }) => {
      const ports = this.axisPortsOf(spec);
      if (ports.length) ports.forEach((pf) => srcPorts.push({ pf, spec }));
      else {
        const c = this.specsCenter([{ spec }]);
        srcPorts.push({ pf: { kind: 'center', nid: 'center', p: c, axis: null, label: spec.name || '부속' }, spec });
      }
    });
    let src = null;
    srcPorts.forEach((rec) => {
      const pf = rec.pf;
      let score;
      if (tAxis && pf.axis) {
        const dot = Math.abs(pf.axis.x * tAxis.x + pf.axis.y * tAxis.y + pf.axis.z * tAxis.z);
        score = (1 - dot) * 100 + this.pointLineDist(pf.p, tPoint, tAxis);
      } else {
        score = Math.hypot(pf.p.x - tPoint.x, pf.p.y - tPoint.y, pf.p.z - tPoint.z);
      }
      if (!src || score < src.score) src = { pf, spec: rec.spec, score };
    });
    if (!src) { this.toast('맞출 배관·부속을 찾지 못했습니다.', { type: 'err' }); return; }
    let wx = tPoint.x - src.pf.p.x, wy = tPoint.y - src.pf.p.y, wz = tPoint.z - src.pf.p.z;
    if (tAxis) {
      const along = wx * tAxis.x + wy * tAxis.y + wz * tAxis.z;
      wx -= tAxis.x * along; wy -= tAxis.y * along; wz -= tAxis.z * along;
    }
    const srcCenterY = ref.y;
    const verticalAxis = !!(tAxis && Math.abs(tAxis.y) >= 0.5);
    const centerY = tCenterY != null ? tCenterY : tPoint.y;
    // ── v155 — 포트 점 대상의 ↔️ 좌우 맞춤 기준 ─────────────────────────────────────
    //  rawX·rawZ: tAxis 성분을 빼기 **전**의 실제 수평 오프셋. 기준점은 배관이면 고른 포트 끝(src.pf.p),
    //  부속·장비면 몸체 중심(x·z) — 티 분기관처럼 수평 배관 위에 얹힌 부속의 중심이 대상 포트 점 바로 아래·위에 온다.
    //  (src.pf.p 로 두면 티의 직진 포트 끝이 기준이 돼 중심이 티 길이 절반만큼 어긋난다.)
    const targetIsPipe = Array.isArray(targetSpec.points);
    const isPipeSrc = Array.isArray(src.spec.points);
    const anchorX = isPipeSrc ? src.pf.p.x : (Number(src.spec.x) || 0);
    const anchorZ = isPipeSrc ? src.pf.p.z : (Number(src.spec.z) || 0);
    const rawX = tPoint.x - anchorX, rawZ = tPoint.z - anchorZ;
    const supXZ = targetIsPipe ? null : this.supportHorizontalAxisOf(items);
    let xzBlocked = null;     // 얹힌 배관 축은 이미 맞고 다른 수평 축만 어긋남 → 배관을 벗어나지 않게 두고 안내만
    let dx = 0, dy = 0, dz = 0;
    if (k === 'xz') {
      if (targetIsPipe) {
        const axis = this.chooseAlignAxis(items, tAxis, wx, wz);
        if (axis === 'x') dx = wx; else dz = wz;
      } else if (supXZ) {
        // 수평 배관 위에 얹힌 부속 — 그 배관 축 방향으로만 미끄러져 배관을 벗어나지 않는다.
        const offSup = supXZ === 'x' ? rawX : rawZ;
        const otherAxis = supXZ === 'x' ? 'z' : 'x';
        const offOther = otherAxis === 'x' ? rawX : rawZ;
        if (Math.abs(offSup) > 0.0005) {
          if (supXZ === 'x') dx = rawX; else dz = rawZ;
        } else {
          xzBlocked = { sup: supXZ, other: otherAxis, off: Math.abs(offOther) > 0.0005 ? offOther : 0 };
        }
      } else {
        // 얹힌 배관 없음 — 어긋난 수평 축(X·Z)을 그 포트 점에 맞춘다.
        if (Math.abs(rawX) > 0.0005) dx = rawX;
        if (Math.abs(rawZ) > 0.0005) dz = rawZ;
      }
    } else if (k === 'y') {
      dy = (verticalAxis || !tAxis) ? (centerY - srcCenterY) : wy;
    } else if (!tAxis) {
      dx = wx; dy = centerY - srcCenterY; dz = wz;
    } else if (verticalAxis) {
      dx = wx; dz = wz; dy = centerY - srcCenterY;
    } else {
      const axis = this.chooseAlignAxis(items, tAxis, wx, wz);
      if (axis === 'x') { dx = wx; dy = wy; } else { dz = wz; dy = wy; }
    }
    const mmX = Math.round(dx * 1000), mmY = Math.round(dy * 1000), mmZ = Math.round(dz * 1000);
    if (!mmX && !mmY && !mmZ) {
      this.pickAlignMode = false;
      const bar = $('#pickBar');
      if (bar) bar.hidden = true;
      this.renderProps();
      this.markDirty();
      // v155 — 왜 안 움직였는지 바로 알 수 있게 어느 축이 이미 맞는지 이름을 붙여 알린다.
      const AX = { x: '좌우(X)', z: '앞뒤(Z)' };
      let doneTxt;
      let tail = ' · 0.0mm';
      if (k === 'y') {
        doneTxt = `이미 높이(Y)가 ${tLabel}와 맞습니다`;
      } else if (k === 'all') {
        const axTxt = (!tAxis || verticalAxis) ? `${AX.x}·${AX.z}`
          : AX[this.chooseAlignAxis(items, tAxis, wx, wz)];
        doneTxt = `이미 ${tLabel}와 전체 일직선입니다 · 높이(Y)·${axTxt} 맞음`;
      } else if (targetIsPipe) {
        doneTxt = `이미 ${tLabel}와 일직선입니다 · ${AX[this.chooseAlignAxis(items, tAxis, wx, wz)]} 이미 맞음`;
      } else if (xzBlocked && xzBlocked.off) {
        const om = Math.round(xzBlocked.off * 1000);
        doneTxt = `↔️ ${AX[xzBlocked.sup]} 이미 맞음 · ${AX[xzBlocked.other]} ${om >= 0 ? '+' : ''}${om}mm 차이 — 얹힌 배관(${xzBlocked.sup.toUpperCase()}축) 위라 그 축으로만 이동합니다`;
        tail = '';
      } else {
        doneTxt = `이미 ${tLabel}와 ${AX.x}·${AX.z} 맞음`;
      }
      this.toast(`${doneTxt}${tail}`, { type: 'ok' });
      return;
    }
    const head = k === 'y' ? '↕️ 높이 맞춤' : (k === 'all' ? '🎯 전체 일직선' : '↔️ 좌우 맞춤');
    this.pushUndo(head);
    const ddx = r3(dx), ddy = r3(dy), ddz = r3(dz);
    items.forEach(({ spec }) => {
      if (Array.isArray(spec.points)) {
        spec.points.forEach((q) => {
          q.x = r3(q.x + ddx);
          q.y = Math.max(0, r3(q.y + ddy));
          q.z = r3(q.z + ddz);
        });
        return;
      }
      spec.x = r3((Number(spec.x) || 0) + ddx);
      spec.y = Math.max(0, r3((Number(spec.y) || 0) + ddy));
      spec.z = r3((Number(spec.z) || 0) + ddz);
    });
    const parts = [];
    if (mmX) parts.push(`ΔX ${mmX >= 0 ? '+' : ''}${mmX}mm`);
    if (mmY) parts.push(`ΔY ${mmY >= 0 ? '+' : ''}${mmY}mm`);
    if (mmZ) parts.push(`ΔZ ${mmZ >= 0 ? '+' : ''}${mmZ}mm`);
    const movedTxt = parts.join(' · ');
    this.pickAlignMode = false;
    const bar = $('#pickBar');
    if (bar) bar.hidden = true;
    this.rebuild();
    this.lastMove = `${head} · ${tLabel} · 0.0mm (${movedTxt} 이동)`;
    this.toast(`${head} — ${tLabel} 0.0mm (${movedTxt} 이동)`, {
      type: 'ok', action: '되돌리기', onAction: () => this.undo(),
    });
  }

  // ── 📏 가상 연장선 (v146) — 고른 배관·부속의 포트 중심축·배관 끝 진행 방향을 따라 ±6m 뻗는
  //  레이저 가이드선. 다른 배관 중심선·부속 포트와 5mm 안 일직선이면 밝은 초록(#4ade80)으로 강조한다.
  //  · scene 직속 그룹이라 refreshScene(root 재구성)과 무관하게 남고, 선택을 풀면 숨긴다.
  //  · 3D 탭 픽(raycastVisible)은 root 만 훑으므로 이 선이 선택을 가로채지 않는다.
  setupAxisGuides() {
    if (this.axisGuideGroup) return;
    const g = new THREE.Group();
    g.name = 'axisGuides';
    g.renderOrder = 6;
    this.axisGuideGroup = g;
    this.axisGuidePool = [];
    this.axisGuides = [];
    this.scene.add(g);
  }

  axisGuideLine(i) {
    const pool = this.axisGuidePool;
    if (pool[i]) return pool[i];
    const geo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]);
    const mat = new THREE.LineDashedMaterial({
      color: GUIDE_COLOR, dashSize: 0.18, gapSize: 0.10, transparent: true, opacity: 0.55, depthTest: false,
    });
    const line = new THREE.Line(geo, mat);
    line.renderOrder = 7;
    line.visible = false;
    line.frustumCulled = false;
    line.userData.axisGuide = true;
    this.axisGuideGroup.add(line);
    pool[i] = line;
    return line;
  }

  setAxisGuideLine(line, a, b) {
    const pos = line.geometry.attributes.position;
    pos.setXYZ(0, a.x, a.y, a.z);
    pos.setXYZ(1, b.x, b.y, b.z);
    pos.needsUpdate = true;
    line.geometry.computeBoundingSphere();
    line.computeLineDistances();
    line.visible = true;
  }

  updateAxisGuides() {
    if (!this.axisGuideGroup) this.setupAxisGuides();
    const pool = this.axisGuidePool;
    for (let i = 0; i < pool.length; i += 1) pool[i].visible = false;
    const metas = [];
    if (!this.selection || this.mode !== '3d') { this.axisGuides = metas; return; }
    const items = this.selectedSpecs();
    if (!items.length) { this.axisGuides = metas; return; }
    // 비교 대상 — 다른 배관의 구간 중심선과 다른 부속·장비의 포트 축
    const others = [];
    (this.state.pipes || []).forEach((p) => {
      if (!this.focusSpecVisible('pipe', p.id)) return;
      const pts = p.points || [];
      for (let i = 1; i < pts.length; i += 1) {
        const a = pts[i - 1], b = pts[i];
        const l = Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z);
        if (l < 1e-6) continue;
        others.push({ kind: 'pipe', id: p.id, label: `${p.name || '배관'} 중심선`, point: a,
          axis: { x: (b.x - a.x) / l, y: (b.y - a.y) / l, z: (b.z - a.z) / l } });
      }
    });
    (this.state.equipment || []).forEach((e) => {
      if (!this.focusSpecVisible('equipment', e.id)) return;
      this.axisPortsOf(e).forEach((pf) => {
        others.push({ kind: 'equipment', id: e.id, label: pf.label, point: pf.p, axis: pf.axis });
      });
    });
    let idx = 0;
    items.forEach(({ sel, spec }) => {
      this.axisPortsOf(spec).forEach((pf) => {
        let match = null;
        others.forEach((o) => {
          if (o.kind === sel.kind && o.id === spec.id) return;
          const dot = Math.abs(pf.axis.x * o.axis.x + pf.axis.y * o.axis.y + pf.axis.z * o.axis.z);
          if (dot < GUIDE_ALIGN_DOT) return;
          const perp = this.pointLineDist(o.point, pf.p, pf.axis);
          if (perp <= GUIDE_ALIGN_TOL && (!match || perp < match.perp)) match = { o, perp };
        });
        const line = this.axisGuideLine(idx);
        const a = { x: pf.p.x - pf.axis.x * GUIDE_HALF_LEN, y: pf.p.y - pf.axis.y * GUIDE_HALF_LEN, z: pf.p.z - pf.axis.z * GUIDE_HALF_LEN };
        const b = { x: pf.p.x + pf.axis.x * GUIDE_HALF_LEN, y: pf.p.y + pf.axis.y * GUIDE_HALF_LEN, z: pf.p.z + pf.axis.z * GUIDE_HALF_LEN };
        this.setAxisGuideLine(line, a, b);
        const aligned = !!match;
        line.material.color.setHex(aligned ? GUIDE_ALIGNED_COLOR : GUIDE_COLOR);
        line.material.opacity = aligned ? 0.95 : 0.55;
        line.material.needsUpdate = true;
        metas.push({
          index: idx, specId: spec.id, specKind: sel.kind, specName: spec.name || '',
          kind: pf.kind, nid: pf.nid, label: pf.label,
          point: { x: pf.p.x, y: pf.p.y, z: pf.p.z }, axis: { x: pf.axis.x, y: pf.axis.y, z: pf.axis.z },
          halfLen: GUIDE_HALF_LEN, aligned, alignedWith: match ? match.o.label : null,
          color: '#' + line.material.color.getHexString(), opacity: line.material.opacity,
        });
        idx += 1;
      });
    });
    this.axisGuides = metas;
  }

  moveMagnetSnap(items, skipKeys) {
    if (!this.magnetSnap) return null;
    const list = items || [];
    if (!list.length) return null;
    const moving = new Set(list.map((it) => (it.spec || it).id));
    const cands = [];
    const add = (p, label, axis) => {
      if (p) cands.push({ tip: p, label, axis: axis || null });
    };
    this.state.equipment.forEach((e) => {
      if (moving.has(e.id)) return;
      equipConnectFaces(e).forEach((n) => add(n.tip, `${e.name || '부속'} ${n.label || (n.nid === 'legA' ? '입구' : n.nid === 'legB' ? '출구' : TEE_PORT_LABELS[n.nid] || '접합면')}`, n.axis));
      equipNozzles(e).forEach((n) => add(n.tip, `${e.name || '장비'} ${NOZZLE_LABELS[n.dir] || ''} 노즐`.trim(), n.axis));
    });
    this.state.pipes.forEach((p) => {
      if (moving.has(p.id)) return;
      const pts = p.points || [];
      if (pts.length < 2) return;
      const u0 = (() => { const dx = pts[0].x - pts[1].x, dy = pts[0].y - pts[1].y, dz = pts[0].z - pts[1].z; const l = Math.hypot(dx, dy, dz) || 1; return { x: dx / l, y: dy / l, z: dz / l }; })();
      const q = pts[pts.length - 1], q2 = pts[pts.length - 2];
      const u1 = (() => { const dx = q.x - q2.x, dy = q.y - q2.y, dz = q.z - q2.z; const l = Math.hypot(dx, dy, dz) || 1; return { x: dx / l, y: dy / l, z: dz / l }; })();
      add(pts[0], `${p.name || '배관'} 시작`, u0);
      add(pts[pts.length - 1], `${p.name || '배관'} 끝`, u1);
    });
    if (!cands.length) return null;
    let best = null;
    list.forEach((it) => {
      const spec = it.spec || it;
      // v136 — 배관은 양 끝, 부속·밸브·엘보·티는 각 접합면(없으면 노즐)이 후보.
      this.specAnchorPoints(spec).forEach((mp) => {
        if (!mp || !mp.p) return;
        cands.forEach((c) => {
          const d = Math.hypot(mp.p.x - c.tip.x, mp.p.y - c.tip.y, mp.p.z - c.tip.z);
          if (d > MOVE_SNAP_DIST) return;
          // 방금 붙어 있던 면은 건너뛴다 — 한 번 붙은 뒤 보폭 이동을 계속해도
          // 그 자리로 계속 끌려 돌아가지 않게 (v74).
          if (skipKeys && skipKeys.has(magnetKey(c.tip))) return;
          // 마주 보는 면(축이 반대)을 우선 — 옆면에 붙는 일을 줄인다.
          let score = d;
          if (mp.axis && c.axis) {
            const dot = mp.axis.x * c.axis.x + mp.axis.y * c.axis.y + mp.axis.z * c.axis.z;
            if (dot > -0.3) score = d + 0.02;
          }
          if (!best || score < best.score) {
            best = { d, score, spec, index: mp.idx, port: c, from: { x: mp.p.x, y: mp.p.y, z: mp.p.z } };
          }
        });
      });
    });
    if (!best) return null;
    const delta = {
      x: r3(best.port.tip.x - best.from.x),
      y: r3(best.port.tip.y - best.from.y),
      z: r3(best.port.tip.z - best.from.z),
    };
    // 모양은 그대로, 자리만 그 Δ만큼 — 끝점이 접합면에 정확히 앉는다(0.000m).
    list.forEach((it) => {
      const spec = it.spec || it;
      if (Array.isArray(spec.points)) {
        spec.points.forEach((q) => {
          q.x = r3(q.x + delta.x);
          q.y = Math.max(0, r3(q.y + delta.y));
          q.z = r3(q.z + delta.z);
        });
        return;
      }
      spec.x = r3((Number(spec.x) || 0) + delta.x);
      spec.y = Math.max(0, r3((Number(spec.y) || 0) + delta.y));
      spec.z = r3((Number(spec.z) || 0) + delta.z);
    });
    return { ...best, delta };
  }

  // 지금 배관 끝이 정확히 얹혀 있는 접합면 키 — 보폭 이동에서 같은 면으로 계속 끌려가지 않게.
  //  v136 — 부속·밸브도 자기 접합면(접촉 자리)이 닿아 있는 상대 면을 기억한다.
  magnetContactKeys(items) {
    const keys = new Set();
    const list = items || [];
    const ends = [];
    list.forEach((it) => {
      const spec = it.spec || it;
      if (Array.isArray(spec.points)) {
        const pts = spec.points || [];
        if (pts.length < 2) return;
        ends.push(pts[0], pts[pts.length - 1]);
        return;
      }
      try { equipConnectFaces(spec).forEach((n) => { if (n && n.tip) ends.push(n.tip); }); } catch (err) { /* ignore */ }
    });
    if (!ends.length) return keys;
    const tips = [];
    this.state.equipment.forEach((e) => {
      equipConnectFaces(e).forEach((n) => { if (n.tip) tips.push(n.tip); });
      equipNozzles(e).forEach((n) => { if (n.tip) tips.push(n.tip); });
    });
    this.state.pipes.forEach((p) => {
      const pts = p.points || [];
      if (pts.length < 2) return;
      tips.push(pts[0], pts[pts.length - 1]);
    });
    ends.forEach((pt) => {
      tips.forEach((t) => {
        if (Math.hypot(pt.x - t.x, pt.y - t.y, pt.z - t.z) < 0.002) keys.add(magnetKey(t));
      });
    });
    return keys;
  }

  setMagnetSnap(on, quiet) {
    this.magnetSnap = !!on;
    try { localStorage.setItem('smilePiping3D.magnet', this.magnetSnap ? 'on' : 'off'); } catch (e) { /* ignore */ }
    this.renderProps();
    if (!quiet) {
      this.toast(this.magnetSnap
        ? '🧲 자석 켜짐 — 옮긴 배관·부속의 접합면이 60mm 안에 오면 0.0mm로 붙고, 15mm 안 미세 어긋남은 자동으로 중심을 맞춥니다.'
        : '🧲 자석 꺼짐 — 옮긴 자리에 그대로 둡니다.');
    }
  }

  // ── 🔗 이어붙이기 (v74) ──────────────────────────────────────────────
  // 고른 **정확히 2개**의 접속구(배관 양 끝점·엘보 양 끝면·티 3포트·밸브/플랜지 양 면·장비 노즐 끝)
  // 중 가장 가까운 짝을 찾아 0.000m로 딱 붙인다.
  //  · 배관 + 무엇이든: 배관의 그 끝점을 상대 접속구 좌표로 옮긴다(곧게 이어지면 축 연장,
  //    어긋나 있으면 90° 꺾임 + 엘보를 세워 자연스럽게 잇는다).
  //  · 부속/장비 + 부속/장비: 두 번째를 (pA − pB)만큼 통째로 밀어 면을 맞닫는다.
  joinSelectedPair() {
    const items = this.selectedSpecs();
    if (items.length !== 2) {
      this.toast('두 개를 골라야 이어 붙일 수 있습니다.', { type: 'err' });
      return;
    }
    const a = items[0].spec;
    const b = items[1].spec;
    const endsOf = (spec) => {
      if (Array.isArray(spec.points)) {
        const pts = spec.points;
        if (pts.length < 2) return [];
        return [
          { isPipe: true, spec, idx: 0, tip: pts[0], other: pts[1] },
          { isPipe: true, spec, idx: pts.length - 1, tip: pts[pts.length - 1], other: pts[pts.length - 2] },
        ];
      }
      return this.equipPortsOf(spec).map((n) => ({ isPipe: false, spec, tip: n.tip, axis: n.axis, label: n.label }));
    };
    const ea = endsOf(a);
    const eb = endsOf(b);
    if (!ea.length || !eb.length) {
      this.toast('이어 붙일 접속구를 찾지 못했습니다.', { type: 'err' });
      return;
    }
    let best = null;
    ea.forEach((x) => eb.forEach((y) => {
      const d = Math.hypot(x.tip.x - y.tip.x, x.tip.y - y.tip.y, x.tip.z - y.tip.z);
      if (!best || d < best.d) best = { d, x, y };
    }));
    if (!best) return;
    this.pushUndo('🔗 이어붙이기');
    const aPipe = Array.isArray(a.points);
    const bPipe = Array.isArray(b.points);
    if (aPipe && bPipe) {
      // 배관 + 배관 — 가까운 틈(0.5m 이내)이고 거의 같은 축이면 그 끝만 늘려/줄여 잇고,
      // 멀거나 방향이 어긋나 있으면 두 번째 배관을 통째로 밀어 끝점끼리 0.000m로 맞닫는다.
      const near = best.d <= 0.5 && (this.endAligned(best.x, best.y.tip) || this.endAligned(best.y, best.x.tip));
      if (near) {
        if (best.d > 1e-4) this.joinPipeEndTo(best.x, { x: best.y.tip.x, y: best.y.tip.y, z: best.y.tip.z });
      } else {
        this.moveSpecBy(b, best.x.tip.x - best.y.tip.x, best.x.tip.y - best.y.tip.y, best.x.tip.z - best.y.tip.z);
      }
    } else if (aPipe) {
      const t = { x: r3(best.y.tip.x), y: Math.max(0, r3(best.y.tip.y)), z: r3(best.y.tip.z) };
      this.joinPipeEndTo(best.x, t);
    } else if (bPipe) {
      const t = { x: r3(best.x.tip.x), y: Math.max(0, r3(best.x.tip.y)), z: r3(best.x.tip.z) };
      this.joinPipeEndTo(best.y, t);
    } else {
      // 둘 다 배관이 아니면 B를 통째로 밀어 두 면을 포갠다.
      this.moveSpecBy(b, best.x.tip.x - best.y.tip.x, best.x.tip.y - best.y.tip.y, best.x.tip.z - best.y.tip.z);
    }
    this.rebuild();
    const nm = `${a.name} ↔ ${b.name}`;
    this.toast(`🔗 두 개를 이어 붙였어요 · ${nm} · 0.0mm`, {
      action: '되돌리기', onAction: () => this.undo(),
    });
  }

  // 배관 끝이 target 쪽으로 거의 곧게 뻗어 있는가 — 끝점만 늘리면 직선이 유지되는지.
  endAligned(end, target) {
    const a = unit2(end.tip, end.other);
    const b = unit2(end.tip, target);
    return Math.abs(a.x * b.x + a.y * b.y + a.z * b.z) > 0.98;
  }

  // 바로 옆에 끼워진 플랜지 — 속성에서 바로 고를 수 있게 (v93). 밸브·배관 사이에 낀
  // 얇은 플랜지는 3D에서 판을 눌러도 밸브 자기 플랜지에 가려 선택되기 어렵다.
  nearFlangeRow(spec) {
    if (!spec || !spec.type || !FLANGE_MATE_TYPES.has(spec.type)) return '';
    const list = this.adjacentFlanges(spec);
    if (!list.length) return '';
    return `
        <div class="prop-section">끼인 플랜지</div>
        <div class="noz-presets">
          ${list.map((f) => `<button class="noz-chip" data-act="pickfl" data-id="${esc(f.id)}"
            title="이 플랜지를 바로 선택합니다">◎ ${esc(f.name)}</button>`).join('')}
        </div>
        <p class="hint">밸브에 물린 판과 겹친 플랜지입니다 — 3D에서 다른 곳을 눌러도 위 버튼으로 바로 고를 수 있습니다.</p>`;
  }

  adjacentFlanges(spec) {
    const faces = equipConnectFaces(spec);
    if (!faces.length) return [];
    const tol = Math.max(0.05, Math.abs(Number(spec.w) || 0) / 2 + 0.05);
    const out = [];
    this.state.equipment.forEach((e) => {
      if (!e || e.type !== 'flange' || e.id === spec.id) return;
      const hit = faces.some((f) => Math.hypot(f.tip.x - (e.x || 0), f.tip.y - (e.y || 0), f.tip.z - (e.z || 0)) <= tol);
      if (hit && !out.some((o) => o.id === e.id)) out.push({ id: e.id, name: e.name || '플랜지' });
    });
    return out;
  }

  // ── 니쁠 터치 판정 — 손가락으로 톡 눌러도 잘 잡히게 넉넉한 원통 (v96) ──────────
  // 15A·25A 장니플은 지름 22~34mm라 레이캐스트가 비켜 가기 쉽고, 소켓 노즐 위에 달린
  // 니쁠은 노즐·배관이 레이를 먼저 맞아 선택이 안 됐다(사용자 `32761`·`32763`).
  //  · 맞은 점이 니쁠 축에서 **반지름 + 12mm** 안이고 길이 방향 ±(L/2+10mm) 안이면 그 니쁠을 고른다.
  //  · 소켓 노즐 자체를 누를 때(노즐 끝 25mm 안)는 노즐 선택이 먼저 가져가도록 건너뛴다.
  nippleHitAt(p, opts) {
    if (!p) return null;
    const skipTips = !(opts && opts.ignoreTips);
    const tips = skipTips ? this.nozzleTips() : [];
    let best = null;
    this.state.equipment.forEach((e) => {
      if (!e || e.type !== 'nipple') return;
      const a = equipFlowAxis(e);
      const v = { x: p.x - (e.x || 0), y: p.y - (e.y || 0), z: p.z - (e.z || 0) };
      const along = v.x * a.x + v.y * a.y + v.z * a.z;
      const L = Math.abs(Number(e.w) || NIPPLE_LEN);
      if (Math.abs(along) > L / 2 + 0.010) return;
      const radial = Math.hypot(v.x - a.x * along, v.y - a.y * along, v.z - a.z * along);
      const lip = Math.max(0.009, (Number(e.h) || 0.05) / 2 * 1.6) + 0.008;
      if (radial > lip) return;
      if (skipTips && tips.some((t) => Math.hypot(t.x - p.x, t.y - p.y, t.z - p.z) < 0.025)) return;
      const d = Math.hypot(v.x, v.y, v.z);
      if (!best || d < best.d) best = { id: e.id, d };
    });
    return best;
  }

  // 모든 장비 노즐의 끝점(월드) — 니쁠 터치 판정이 노즐 끝을 양보할 때 쓴다.
  nozzleTips() {
    const out = [];
    this.state.equipment.forEach((e) => {
      equipNozzles(e).forEach((n) => { if (n.tip) out.push(n.tip); });
    });
    return out;
  }

  // 겹쳐 끼인 얇은 플랜지 찾기 (v93) — 맞은 점이 **따로 놓인 플랜지의 판 원판 안**이면
  // 그 플랜지를 고른다. 밸브·배관 사이에 끼운 플랜지는 밸브 자기 판과 같은 자리라
  // 레이가 밸브 판을 먼저 맞아, 판을 눌러도 플랜지가 잡히지 않았다(사용자 제보).
  flangeHitAt(p) {
    if (!p) return null;
    let best = null;
    this.state.equipment.forEach((e) => {
      if (!e || e.type !== 'flange') return;
      const bore = BORES[e.bore] ? e.bore : '100A';
      const a = equipFlowAxis(e);
      const v = { x: p.x - (e.x || 0), y: p.y - (e.y || 0), z: p.z - (e.z || 0) };
      const along = v.x * a.x + v.y * a.y + v.z * a.z;
      const radial = Math.hypot(v.x - a.x * along, v.y - a.y * along, v.z - a.z * along);
      const T = flangeTh(bore);
      const R = flangeOd(bore) / 2;
      if (Math.abs(along) <= T / 2 + 0.008 && radial <= R + 0.008) {
        const d = Math.hypot(v.x, v.y, v.z);
        if (!best || d < best.d) best = { id: e.id, d };
      }
    });
    return best;
  }

  // ── ✂️ 배관 중간에 끼워넣기 (v75) ──────────────────────────────────────
  // 배관을 고른 채 부속·밸브를 넣으면 그 배관을 가운데(또는 지정 지점)에서 둘로 나누고,
  // 고른 부속을 같은 관경·같은 축으로 가운데에 앉힌다 — 양쪽 배관 끝이 접합면에 0.000m로 닿는다.
  // 실행취소 한 번이면 나뉘기 전 배관 1개로 그대로 돌아간다.
  openInsertPicker() {
    const spec = this.getSelectedSpec();
    if (!spec || !Array.isArray(spec.points)) {
      this.toast('먼저 끼워넣을 배관을 고르세요.', { type: 'err' });
      return;
    }
    const total = pipeLength(spec.points);
    const mid = Math.round(total * 500);   // 가운데(mm)
    const chips = INSERT_GROUPS.map((g) => `
        <div class="prop-section">${g.label}</div>
        <div class="noz-presets">
          ${g.items.map((it) => `<button class="noz-chip" data-ins="${it.type}"${it.side ? ' data-side="1"' : ''}
            title="${esc(it.hint || '')}">${esc(it.label)}</button>`).join('')}
        </div>`).join('');
    this.openModal({
      title: '✂️ 배관 중간에 끼워넣기',
      body: `
        <p class="hint">${esc(spec.name)} · ${esc(spec.bore)} · ${fmt(total)}m 배관을 둘로 나누고,
          고른 부속·밸브를 <b>같은 관경·같은 축</b>으로 끼워 넣습니다(양쪽 틈 0.0mm).</p>
        <label class="field">자를 위치 — 시작점에서 몇 mm
          <input type="number" id="insAt" min="0" step="50" placeholder="${mid}">
        </label>
        <p class="hint">비워 두면 가운데(${mid}mm)에서 자릅니다. 양쪽 배관은 50mm 이상 남습니다.<br>
          ◐ <b>압력계(게이지)</b>·🔩 <b>외벽 용접(소켓·니쁠)</b>은 배관을 자르지 않고 그 자리 <b>외벽</b>에만 직각으로 꽂힙니다.</p>
        ${chips}
        <p class="hint">넣은 뒤 <b>↔️ 위치 이동</b>·<b>✋ 드래그 이동</b>으로 배관 축 방향으로 옮기면
          양쪽 배관 길이가 자동으로 늘고 줄어 틈이 생기지 않습니다.</p>`,
      actions: [{ label: '취소', cls: 'ghost' }],
    });
    const root = $('#modalBody');
    if (root) {
      root.querySelectorAll('[data-ins]').forEach((b) => b.addEventListener('click', () => {
        const at = Number($('#insAt').value);
        const mm = Number.isFinite(at) && at > 0 ? at : null;
        const type = b.dataset.ins;
        const side = b.dataset.side === '1' || type === 'socket';
        this.closeModal();
        // v147 — 용접 소켓·외벽 니쁠: 배관을 자르지 않고 외벽에 수직으로 꽂는 모달(위치·분기 관경·방향)
        if (side && (type === 'socket' || type === 'nipple')) { this.openWallWeldModal(type, mm); return; }
        // 계기는 배관을 자르지 않고 외벽에 달기만 한다 (v93)
        if (GAUGE_TYPES.has(type)) { this.insertGaugeOnPipe(mm, type); return; }
        // 길이를 차지하는 부품은 **어떻게 넣을지** 먼저 고른다 (v93)
        this.askInsertMode(type, mm);
      }));
    }
  }

  // 길이를 차지하는 부품을 끼워넣기 전 — 전체 길이 유지(배관 줄이기) / 부품 길이만큼 늘리기(뒤로 밀기).
  // (압력계처럼 축 방향 길이가 없는 계기는 이 창을 거치지 않고 바로 달린다)
  askInsertMode(type, atMm) {
    const t = EQUIP_TYPES[type];
    const pipe = this.getSelectedSpec();
    if (!t || !pipe) return;
    const bore = BORES[pipe.bore] ? pipe.bore : '100A';
    const bi = BORE_KEYS.indexOf(bore);
    const smallBore = BORE_KEYS[Math.max(0, bi - 1)] || bore;
    const probe = makeEquipment(type, {
      name: t.label, x: 0, y: 0, z: 0, bore, bore1: bore,
      bore2: type === 'reducer' ? smallBore : bore, conn: 'flange', dir: [1, 0, 0],
    });
    const mm = Math.round(Math.abs(Number(probe.w) || 0) * 1000);
    this.openModal({
      title: `✂️ ${t.label} — 어떻게 넣을까요?`,
      body: `
        <p class="hint">이 부품은 배관 방향으로 <b>${mm}mm</b>를 차지합니다. 둘 중에 고르세요.</p>
        <div class="hx-type-list">
          <button class="hx-type" data-insmode="trim">
            <b>📐 전체 길이 유지 (배관 줄이기)</b>
            <span>배관 총 길이는 그대로 두고, 끼운 부품 길이(${mm}mm)만큼 앞뒤 배관을 줄여 대체합니다.</span>
          </button>
          <button class="hx-type" data-insmode="push">
            <b>➡️ 부품 길이만큼 늘리기 (뒤쪽 밀기)</b>
            <span>앞쪽 배관·장비는 그대로 두고, 뒤쪽 배관과 거기에 이어진 부속·장비를 ${mm}mm 밀어 전체 길이를 늘립니다.</span>
          </button>
        </div>
        <p class="hint">어느 쪽이든 <b>되돌리기 한 번</b>이면 넣기 전으로 돌아갑니다.</p>`,
      actions: [{ label: '취소', cls: 'ghost' }],
    });
    const root = $('#modalBody');
    if (!root) return;
    root.querySelectorAll('[data-insmode]').forEach((b) => b.addEventListener('click', () => {
      const mode = b.dataset.insmode === 'push' ? 'push' : 'trim';
      this.closeModal();
      this.insertIntoPipe(type, atMm, mode);
    }));
  }

  // 배관 하나를 둘로 나누고 그 가운데에 부속을 앉힌다 — atMm은 시작점에서 잰 자를 위치(mm).
  insertIntoPipe(type, atMm, mode) {
    const pipe = this.getSelectedSpec();
    const t = EQUIP_TYPES[type];
    if (!pipe || !Array.isArray(pipe.points) || pipe.points.length < 2 || !t) return;
    // mode: 'trim'(기본) = 전체 길이 유지(배관 줄이기) · 'push' = 부품 길이만큼 뒤로 밀기 (v93)
    const push = mode === 'push';
    const pts = pipe.points;
    const total = pipeLength(pts);
    const bore = BORES[pipe.bore] ? pipe.bore : '100A';
    // 레듀샤는 본관 관경에서 한 단계 작은 관경으로 줄인다(이경 티는 속성 패널에서 분기 관경을 고른다).
    const bi = BORE_KEYS.indexOf(bore);
    const smallBore = BORE_KEYS[Math.max(0, bi - 1)] || bore;
    const bore2 = type === 'reducer' ? smallBore : bore;
    // 부속을 먼저 만들어 면간 폭(span)을 잰다 — 배관·부속이 같은 표를 쓰므로 그 폭이 곧 접합면 사이 거리다.
    const same = this.state.equipment.filter((e) => e.type === type).length;
    const fit = makeEquipment(type, {
      name: `${t.short}-${100 + same + 1} ${t.label}`,
      x: 0, y: 0, z: 0, bore, bore1: bore, bore2, conn: 'flange', dir: [1, 0, 0],
    });
    const span = Math.abs(Number(fit.w) || 0);
    const half = span / 2;
    // v148 — 늘리기(push)는 뒤쪽 배관을 span만큼 밀어 전체 길이를 늘리므로 기존 구간에 필요한 길이는
    //  양끝 최소 여유(INSERT_MIN_SIDE×2 = 100mm)뿐이다. 전체 길이 유지(trim)는 span + 100mm가 필요하다.
    const need = push ? INSERT_MIN_SIDE * 2 : (span + INSERT_MIN_SIDE * 2);
    // 자를 변(segment)을 고른다 — 지정 지점이 있는 변을 우선하고, 그 변이 부속보다 짧으면
    // 부속이 들어가는 가장 가까운 변을 고른다. 접합면이 꺾임점 밖으로 나가지 않게 하려는 것이다.
    const segs = [];
    let accAll = 0;
    for (let i = 0; i < pts.length - 1; i += 1) {
      const a0 = pts[i];
      const b0 = pts[i + 1];
      const L0 = Math.hypot(b0.x - a0.x, b0.y - a0.y, b0.z - a0.z);
      segs.push({ i, a: a0, b: b0, L: L0, acc: accAll });
      accAll += L0;
    }
    const longest = segs.reduce((m, g) => Math.max(m, g.L), 0);
    if (longest < need - 1e-9) {
      this.toast(push
        ? `${t.label}(면간 ${Math.round(span * 1000)}mm)를 늘려 넣기에는 배관이 짧습니다 — 한 구간이 ${Math.round(need * 1000)}mm 이상이어야 합니다.`
        : `${t.label}(면간 ${Math.round(span * 1000)}mm)를 넣기에는 배관이 짧습니다 — 한 구간이 ${Math.round(need * 1000)}mm 이상이어야 합니다.`, { type: 'err' });
      return;
    }
    // 자를 자리 — 지정 지점(없으면 가운데), 양쪽에 최소 50mm가 남게만 밀어 준다.
    const want = atMm != null && atMm > 0 ? atMm / 1000 : total / 2;
    const room = segs.filter((g) => g.L >= need - 1e-9);
    const here = room.find((g) => want >= g.acc - 1e-9 && want <= g.acc + g.L + 1e-9);
    const seg = here || room.slice().sort((p, q) =>
      Math.abs(p.acc + p.L / 2 - want) - Math.abs(q.acc + q.L / 2 - want))[0];
    // v148 — 자를 자리: 늘리기(push)는 양끝 50mm만 남기면 되고(부품은 그 앞에서 span만큼 늘어남),
    //  전체 길이 유지(trim)는 부품 반폭(half)+50mm씩 안쪽에서 잘라야 한다.
    const s = push
      ? Math.min(Math.max(want, seg.acc + INSERT_MIN_SIDE), seg.acc + seg.L - INSERT_MIN_SIDE)
      : Math.min(Math.max(want, seg.acc + half + INSERT_MIN_SIDE), seg.acc + seg.L - half - INSERT_MIN_SIDE);
    const tt = Math.min(1, Math.max(0, (s - seg.acc) / (seg.L || 1)));
    const a = seg.a;
    const b = seg.b;
    const L = seg.L || 1;
    const ax = { x: (b.x - a.x) / L, y: (b.y - a.y) / L, z: (b.z - a.z) / L };
    const c = { x: a.x + (b.x - a.x) * tt, y: a.y + (b.y - a.y) * tt, z: a.z + (b.z - a.z) * tt };
    const at = (v) => ({ x: r3(c.x + ax.x * v), y: Math.max(0, r3(c.y + ax.y * v)), z: r3(c.z + ax.z * v) });
    // 부속을 먼저 제자리에 앉힌 뒤, **부속이 실제로 내놓는 접합면 좌표**를 그대로 받아
    // 배관 끝을 맞춘다 — 경사진 배관에서도 0.001m 반올림 틈이 생기지 않는다.
    //  · trim — 부속 중심 = 자른 자리 (양쪽 배관이 half씩 줄어 전체 길이 그대로)
    //  · push — 부속 중심 = 자른 자리 + half (앞 배관은 그대로, 뒤가 span만큼 밀린다)
    const centerPt = push ? at(half) : { x: c.x, y: c.y, z: c.z };
    fit.x = r3(centerPt.x);
    fit.y = Math.max(0, r3(centerPt.y));
    fit.z = r3(centerPt.z);
    fit.dir = [r3(ax.x), r3(ax.y), r3(ax.z)];
    // 안전·감압밸브는 세로로 서는 부속(입구 아래·토출 옆)이라 배관 축 양끝 면이 없다 —
    // 끼워넣을 때는 예전처럼 자른 자리 중심에 두고 배관을 w/2씩 비운다(v94).
    const faces0 = type === 'safety_valve' ? [] : equipConnectFaces(fit);
    const dotAx = (f) => f.axis.x * ax.x + f.axis.y * ax.y + f.axis.z * ax.z;
    const faceL = faces0.filter((f) => dotAx(f) < 0).sort((p2, q2) => dotAx(p2) - dotAx(q2))[0];
    const faceR = faces0.filter((f) => dotAx(f) > 0).sort((p2, q2) => dotAx(q2) - dotAx(p2))[0];
    const leftEnd = faceL ? { ...faceL.tip } : at(-half);     // 왼쪽 배관이 끝나는 접합면
    const rightEnd = faceR ? { ...faceR.tip } : at(half);     // 오른쪽 배관이 시작하는 접합면
    const near = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z) < 1e-6;
    const segIdx = seg.i;
    // 왼쪽 배관 — 자른 점 앞까지 + 왼쪽 접합면에서 끝
    const leftPts = [];
    for (let k = 0; k <= segIdx; k += 1) {
      if (tt <= 1e-9 && k === segIdx) break;   // 자른 자리가 꼭짓점 위면 그 점은 오른쪽 배관이 갖는다
      leftPts.push({ ...pts[k] });
    }
    if (!leftPts.length || !near(leftPts[leftPts.length - 1], leftEnd)) leftPts.push({ ...leftEnd });
    // 오른쪽 배관 — 오른쪽 접합면에서 시작해 나머지 점으로
    const rightPts = [{ ...rightEnd }];
    if (push) {
      // 나머지 점들은 **모양 그대로** 부품 길이(span)만큼 진행 방향으로 밀어 옮긴다
      const dx = r3(ax.x * span);
      const dy = r3(ax.y * span);
      const dz = r3(ax.z * span);
      for (let k = segIdx + 1; k < pts.length; k += 1) {
        const q = { x: r3(pts[k].x + dx), y: Math.max(0, r3(pts[k].y + dy)), z: r3(pts[k].z + dz) };
        if (near(rightPts[rightPts.length - 1], q)) continue;
        rightPts.push(q);
      }
    } else {
      for (let k = (tt >= 1 - 1e-9 ? segIdx + 2 : segIdx + 1); k < pts.length; k += 1) {
        if (near(rightPts[rightPts.length - 1], pts[k])) continue;
        rightPts.push({ ...pts[k] });
      }
    }
    if (leftPts.length < 2 || rightPts.length < 2) {
      this.toast('그 자리에서는 배관을 나눌 수 없습니다 — 다른 위치(mm)를 넣어 보세요.', { type: 'err' });
      return;
    }
    this.pushUndo(`${t.label} 중간 끼워넣기`);
    // 늘리기 모드 — 앞 배관·장비는 그대로 두고, 뒤쪽 배관에 매달린 후속 부속·장비도 같은 만큼 민다.
    //  (한 번의 실행취소로 전부 원래대로 돌아간다 — pushUndo 스냅샷 한 장)
    let pushed = 0;
    if (push) {
      const dx = ax.x * span;
      const dy = ax.y * span;
      const dz = ax.z * span;
      const tail = pts.slice(segIdx + 1).map((q) => ({ x: q.x, y: q.y, z: q.z }));
      const chain = this.chainBeyond(pipe, tail, new Set([pipe.id, fit.id]));
      chain.forEach((sp) => {
        const list = sp.kind === 'equipment' ? this.state.equipment : this.state.pipes;
        const item = list.find((q) => q.id === sp.id);
        if (!item) return;
        if (Array.isArray(item.points)) {
          item.points = item.points.map((q) => ({
            x: r3(q.x + dx), y: Math.max(0, r3(q.y + dy)), z: r3(q.z + dz),
          }));
        } else {
          item.x = r3((Number(item.x) || 0) + dx);
          item.y = Math.max(0, r3((Number(item.y) || 0) + dy));
          item.z = r3((Number(item.z) || 0) + dz);
        }
        pushed += 1;
      });
    }
    pipe.points = leftPts;
    // 레듀샤는 뒤쪽 배관 관경도 줄인다 — 큰 관경에서 작은 관경으로 넘어가는 부속이다.
    const right = makePipe({
      name: `${pipe.name} (우측)`,
      bore: type === 'reducer' ? smallBore : pipe.bore,
      material: pipe.material,
      conn: pipe.conn,
      points: rightPts,
      ...(pipe.color ? { color: pipe.color } : {}),
    });
    this.state.pipes.push(right);
    this.state.equipment.push(fit);
    // 레듀샤를 끼워 넣으면 **작은 쪽(faceB) 뒤에 이어진 밸브·부속·배관**도 같은 관경으로 맞춘다 (v114).
    //  (우측 배관은 위에서 이미 smallBore — 그 뒤에 물린 밸브가 125A로 남아 플랜지가 크게 그려지던 것)
    if (type === 'reducer' && BORES[bore2]) {
      this.syncChainBore(fit, 'faceB', bore2);
      this.setCmdBore(bore2, true);
    } else if (BORES[bore]) {
      // 이어 그리기·조이스틱도 같은 사이즈로 이어지게 현재 관경을 맞춰 둔다 (v76).
      this.setCmdBore(bore, true);
    }
    this.lastAdded = { kind: 'equipment', id: fit.id };
    this.selection = { kind: 'equipment', id: fit.id };
    this.multiSel = [];
    this.multiMode = false;
    this.rebuild();
    const l1 = pipeLength(leftPts);
    const l2 = pipeLength(rightPts);
    if (push) {
      this.toast(`✂️ ${t.label} ${Math.round(span * 1000)}mm를 끼우고 뒤를 밀었습니다 · 좌 ${fmt(l1)}m + 우 ${fmt(l2)}m · 전체 +${Math.round(span * 1000)}mm`
        + (pushed ? ` · 이어진 것 ${pushed}개 함께 이동` : ''),
        { action: '되돌리기', onAction: () => this.undo() });
    } else {
      this.toast(`✂️ ${t.label}을(를) ${pipe.name} 중간에 끼워넣었습니다 · 좌 ${fmt(l1)}m + 우 ${fmt(l2)}m · 틈 0.0mm`,
        { action: '되돌리기', onAction: () => this.undo() });
    }
  }

  // 배관의 한쪽 구간 뒤에 매달린 부속·장비 모음 — `중간에 끼워넣기 · 뒤로 밀기`가 함께 옮길 것들(v93).
  //  tailPts: 기준 배관에서 자른 점 이후의 점들. 그 점에 접합면이 닿은 부속부터 이어진 것들을 줄줄이 따라간다.
  chainBeyond(pipe, tailPts, excludeIds) {
    const tol = 0.06;
    const skip = excludeIds || new Set();
    const anchors = (tailPts || []).map((q) => ({ x: q.x, y: q.y, z: q.z }));
    const out = [];
    const seen = new Set();
    let grew = anchors.length > 0;
    let guard = 0;
    const nearAnchor = (q) => anchors.some((a) => Math.hypot(q.x - a.x, q.y - a.y, q.z - a.z) <= tol);
    while (grew && guard < 40) {
      grew = false;
      guard += 1;
      this.state.equipment.forEach((e) => {
        if (!e || e.id === pipe.id || skip.has(e.id) || seen.has(e.id)) return;
        const faces = equipConnectFaces(e);
        const pts = faces.length ? faces.map((f) => f.tip) : [{ x: Number(e.x) || 0, y: Number(e.y) || 0, z: Number(e.z) || 0 }];
        if (!pts.some((q) => nearAnchor(q))) return;
        seen.add(e.id);
        out.push({ kind: 'equipment', id: e.id });
        pts.forEach((q) => anchors.push({ x: q.x, y: q.y, z: q.z }));
        grew = true;
      });
      this.state.pipes.forEach((p) => {
        if (!p || p === pipe || skip.has(p.id) || seen.has(p.id)) return;
        const pts = p.points || [];
        if (pts.length < 2) return;
        const ends = [pts[0], pts[pts.length - 1]];
        if (!ends.some((q) => nearAnchor(q))) return;
        seen.add(p.id);
        out.push({ kind: 'pipe', id: p.id });
        ends.forEach((q) => anchors.push({ x: q.x, y: q.y, z: q.z }));
        grew = true;
      });
    }
    return out;
  }

  // 배관을 **자르지 않고** 외벽에 계기(압력계)를 달다 (v93).
  //  · 사용자: "시공 마지막에 게이지를 다는 경우가 많아 중간에 끼워넣기에 압력계도"
  //  · 지정 위치(mm)나 가운데의 배관 외벽에 니쁠로 직각으로 붙는다(store.js attachGaugeToPipe).
  //  · 배관 점·길이는 그대로이고, 실행취소 한 번이면 계기만 사라진다.
  // ── 🔩 외벽 용접 꽂기 (용접 소켓 · 외벽 니쁠, v147) ────────────────────────
  // 사용자 최종 지시: "니쁠이나 소켓을 넣으면 사진처럼 주변에 용접한것처럼 이쁘게 붙게 만들어줘"
  //  · 배관을 자르지 않고(압력계와 같은길) 위치(mm)·분기 관경(15A~100A)·방향(위/앞/뒤 …)을 고른 뒤
  //    배관 외벽에 수직으로 꽂는다. 바깥 나사 끝이 그대로 접속구가 되어 배관·밸브·압력계를 이어 그릴 수 있다.
  wallWeldAxes(pipe, atMm) {
    const pts = (pipe && pipe.points) || [];
    const total = pipeLength(pts);
    const want = atMm != null && atMm > 0 ? Math.min(total, atMm / 1000) : total / 2;
    let acc = 0;
    let dir = { x: 1, y: 0, z: 0 };
    for (let i = 1; i < pts.length; i += 1) {
      const a = pts[i - 1], b = pts[i];
      const L = Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z);
      if (L < 1e-6) continue;
      if (want <= acc + L + 1e-9 || i === pts.length - 1) {
        dir = { x: (b.x - a.x) / L, y: (b.y - a.y) / L, z: (b.z - a.z) / L };
        break;
      }
      acc += L;
    }
    const cands = [
      { key: 'up', v: [0, 1, 0], label: '⬆️ 위' },
      { key: 'front', v: [0, 0, 1], label: '↩ 앞' },
      { key: 'back', v: [0, 0, -1], label: '↪ 뒤' },
      { key: 'down', v: [0, -1, 0], label: '⬇️ 아래' },
      { key: 'right', v: [1, 0, 0], label: '➡️ 오른쪽' },
      { key: 'left', v: [-1, 0, 0], label: '⬅️ 왼쪽' },
    ];
    return cands.filter((c) => Math.abs(c.v[0] * dir.x + c.v[1] * dir.y + c.v[2] * dir.z) < 0.55);
  }

  openWallWeldModal(type, atMm) {
    const pipe = this.getSelectedSpec();
    const t = EQUIP_TYPES[type];
    if (!pipe || !Array.isArray(pipe.points) || pipe.points.length < 2 || !t) return;
    const label = type === 'nipple' ? '니쁠 (외벽)' : '용접 소켓 (외벽)';
    const total = pipeLength(pipe.points);
    const mid = Math.round(atMm != null && atMm > 0 ? Math.min(total * 1000, atMm) : total * 500);
    const mainBore = BORES[pipe.bore] ? pipe.bore : '100A';
    const sizes = BORE_KEYS.slice(0, BORE_KEYS.indexOf('100A') + 1);
    const mainIdx = BORE_KEYS.indexOf(mainBore);
    // 기본 분기 관경 — 주관보다 작은 25A (주관이 25A 이하면 주관 그대로)
    const defBore = mainIdx > BORE_KEYS.indexOf('25A') ? '25A' : (sizes.includes(mainBore) ? mainBore : '25A');
    const boreOpts = sizes.map((b) => `<option value="${b}"${b === defBore ? ' selected' : ''}>${b} (${BORES[b].mm}mm)</option>`).join('');
    const axes0 = this.wallWeldAxes(pipe, mid);
    const chip = (a, on) => `<button type="button" class="noz-chip${on ? ' on' : ''}" data-wdir="${a.key}" data-v="${a.v.join(',')}">${a.label}</button>`;
    this.openModal({
      title: `🔩 ${label} 꽂기`,
      body: `
        <p class="hint">${esc(pipe.name)} · ${esc(pipe.bore)} · ${fmt(total)}m 배관을 <b>자르지 않고</b> 외벽에 수직으로 용접해서 꽂습니다.
          꽂은 ${esc(label)}의 바깥 나사 끝에서 바로 배관·밸브·압력계를 이어 그릴 수 있습니다.</p>
        <label class="field">꽂을 위치 — 시작점에서 몇 mm
          <input type="number" id="wwAt" min="0" max="${Math.round(total * 1000)}" step="50" value="${mid}">
        </label>
        <p class="hint">비워 두면 가운데(${mid}mm)에 꽂힙니다. 배관·다른 부속은 그대로입니다.</p>
        <label class="field">분기 관경 (꽂는 소켓·니쁠의 관경)
          <select id="wwBore">${boreOpts}</select>
        </label>
        <div class="prop-section">꽂는 방향 (배관 축에 수직)</div>
        <div class="noz-presets" id="wwDirs">
          ${axes0.map((a, i) => chip(a, i === 0)).join('')}
        </div>
        <p class="hint">나중에 3D에서 꽂힌 소켓·니쁠을 고르면 <b>3축 회전</b>으로 배관 둘레를 따라 공전시킬 수 있습니다.</p>
        <div class="prop-actions noz-actions">
          <button type="button" class="btn small accent" id="wwGo">🔩 ${esc(label)} 꽂기</button>
        </div>`,
      actions: [{ label: '취소', cls: 'ghost' }],
    });
    const root = $('#modalBody');
    if (!root) return;
    let picked = axes0[0] || { key: 'up', v: [0, 1, 0], label: '⬆️ 위' };
    const bindDirs = () => {
      root.querySelectorAll('[data-wdir]').forEach((b) => b.addEventListener('click', () => {
        const vv = String(b.dataset.v || '').split(',').map(Number);
        if (vv.length !== 3 || vv.some((n) => !Number.isFinite(n))) return;
        picked = { key: b.dataset.wdir, v: vv };
        root.querySelectorAll('[data-wdir]').forEach((x) => x.classList.toggle('on', x === b));
      }));
    };
    bindDirs();
    const atIn = $('#wwAt');
    if (atIn) {
      atIn.addEventListener('change', () => {
        const atv = Number(atIn.value);
        const axes = this.wallWeldAxes(pipe, Number.isFinite(atv) && atv > 0 ? atv : null);
        if (!axes.length) return;
        if (!axes.some((a) => picked && a.key === picked.key)) picked = axes[0];
        $('#wwDirs').innerHTML = axes.map((a) => chip(a, picked && a.key === picked.key)).join('');
        bindDirs();
      });
    }
    const go = $('#wwGo');
    if (go) go.addEventListener('click', () => {
      const atv = parseFloat(atIn ? atIn.value : '');
      const mm = Number.isFinite(atv) && atv > 0 ? atv : null;
      const bore = $('#wwBore') ? $('#wwBore').value : defBore;
      const nv = (picked && picked.v) || [0, 1, 0];
      this.closeModal();
      this.insertWallFittingOnPipe(type, mm, bore, nv);
    });
  }

  // 배관을 자르지 않고 외벽에 수직으로 socket/nipple을 꽂는다 — 위치·분기 관경·방향.
  insertWallFittingOnPipe(type, atMm, branchBore, normal) {
    const pipe = this.getSelectedSpec();
    const t = EQUIP_TYPES[type];
    if (!pipe || !Array.isArray(pipe.points) || pipe.points.length < 2 || !t) return;
    const pts = pipe.points;
    const total = pipeLength(pts);
    const want = atMm != null && atMm > 0 ? Math.min(total, atMm / 1000) : total / 2;
    let acc = 0;
    let seg = null;
    for (let i = 1; i < pts.length; i += 1) {
      const a = pts[i - 1], b = pts[i];
      const L = Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z);
      if (L > 1e-6 && want <= acc + L + 1e-9) { seg = { a, b, L, acc }; break; }
      acc += L;
    }
    if (!seg) return;
    const tt = Math.min(1, Math.max(0, (want - seg.acc) / seg.L));
    const c = {
      x: r3(seg.a.x + (seg.b.x - seg.a.x) * tt),
      y: Math.max(0, r3(seg.a.y + (seg.b.y - seg.a.y) * tt)),
      z: r3(seg.a.z + (seg.b.z - seg.a.z) * tt),
    };
    const bore = BORES[branchBore] ? branchBore : '25A';
    const same = this.state.equipment.filter((e) => e.type === type).length;
    const label = type === 'nipple' ? '니쁠 (외벽)' : '용접 소켓 (외벽)';
    const spec = makeEquipment(type, {
      name: `${t.short}-${100 + same + 1} ${type === 'nipple' ? '니쁠 (외벽)' : t.label}`,
      x: c.x, y: c.y, z: c.z,
      bore, conn: 'forged', mount: 'side', normal,
    });
    this.pushUndo(type === 'socket' ? '🔩 용접 소켓 꽂기' : '🔩 외벽 니쁠 꽂기');
    const ok = attachGaugeToPipe(this.state.pipes, spec, normal);
    this.state.equipment.push(spec);
    this.selection = { kind: 'equipment', id: spec.id };
    this.multiSel = [];
    this.multiMode = false;
    this.lastAdded = { kind: 'equipment', id: spec.id };
    this.rebuild();
    const at = Math.round((seg.acc + seg.L * tt) * 1000);
    if (ok) {
      this.toast(`🔩 ${label} ${bore}을(를) ${pipe.name} ${at}mm 자리 외벽에 용접으로 꽂았습니다 · 배관은 그대로`,
        { action: '되돌리기', onAction: () => this.undo() });
    } else {
      this.toast('꽂을 배관을 찾지 못했습니다 — 배관을 고른 뒤 다시 시도해 주세요.', { type: 'err' });
    }
  }

  insertGaugeOnPipe(atMm, type) {
    const pipe = this.getSelectedSpec();
    if (!pipe || !Array.isArray(pipe.points) || pipe.points.length < 2) return;
    const pts = pipe.points;
    const total = pipeLength(pts);
    const bore = BORES[pipe.bore] ? pipe.bore : '100A';
    const want = atMm != null && atMm > 0 ? Math.min(total, atMm / 1000) : total / 2;
    // 자를 자리가 속한 구간(꼭짓점을 넘기지 않는다)
    let acc = 0;
    let seg = null;
    for (let i = 1; i < pts.length; i += 1) {
      const a = pts[i - 1];
      const b = pts[i];
      const L = Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z);
      if (L > 1e-6 && want <= acc + L + 1e-9) { seg = { a, b, L, acc }; break; }
      acc += L;
    }
    if (!seg) return;
    const tt = Math.min(1, Math.max(0, (want - seg.acc) / seg.L));
    const c = {
      x: r3(seg.a.x + (seg.b.x - seg.a.x) * tt),
      y: Math.max(0, r3(seg.a.y + (seg.b.y - seg.a.y) * tt)),
      z: r3(seg.a.z + (seg.b.z - seg.a.z) * tt),
    };
    const gType = GAUGE_TYPES.has(type) ? type : 'gauge';
    const t = EQUIP_TYPES[gType];
    const same = this.state.equipment.filter((e) => e.type === gType).length;
    const spec = makeEquipment(gType, {
      name: `${t.short}-${100 + same + 1} ${t.label}`,
      x: c.x, y: Math.max(0.02, c.y), z: c.z,
      bore, conn: 'forged',
    });
    this.pushUndo(gType === 'thermometer' ? '🌡️ 온도계 달기' : '◐ 압력계 달기');
    // 관 중심에 둔 계기를 가장 가까운 배관 외벽으로 직각으로 붙인다
    const ok = attachGaugeToPipe(this.state.pipes, spec);
    this.state.equipment.push(spec);
    this.selection = { kind: 'equipment', id: spec.id };
    this.multiSel = [];
    this.multiMode = false;
    this.lastAdded = { kind: 'equipment', id: spec.id };
    this.rebuild();
    const at = Math.round((seg.acc + seg.L * tt) * 1000);
    if (ok) {
      this.toast(`${gType === 'thermometer' ? '🌡️' : '◐'} ${t.label}을(를) ${pipe.name} ${at}mm 자리 외벽에 달았습니다 · 배관은 그대로`,
        { action: '되돌리기', onAction: () => this.undo() });
    } else {
      this.toast('계기를 배관 외벽에 붙이지 못했습니다 — 배관을 고른 뒤 다시 시도해 주세요.', { type: 'err' });
    }
  }

  // ── 끼워넣은 부속·밸브를 옮기면 양쪽 배관 길이가 따라온다 (v75) ──────────────
  // 부속의 접합면에 0.000m로 마주 닿은 배관 끝을 찾는다 — 그 끝들이 부속을 따라 움직인다.
  stretchPartners(spec) {
    if (!spec || Array.isArray(spec.points) || !spec.type) return [];
    const faces = equipConnectFaces(spec);
    if (!faces.length) return [];
    const tol = 0.004;
    const out = [];
    this.state.pipes.forEach((pipe) => {
      const q = pipe.points || [];
      if (q.length < 2) return;
      [0, q.length - 1].forEach((idx) => {
        if (out.some((o) => o.pipe === pipe && o.idx === idx)) return;
        const p = q[idx];
        const nb = idx === 0 ? q[1] : q[q.length - 2];
        const l = Math.hypot(nb.x - p.x, nb.y - p.y, nb.z - p.z);
        if (l < 1e-6) return;
        const u = { x: (nb.x - p.x) / l, y: (nb.y - p.y) / l, z: (nb.z - p.z) / l };
        const f = faces.find((fc) => {
          if (Math.hypot(p.x - fc.tip.x, p.y - fc.tip.y, p.z - fc.tip.z) > tol) return false;
          // 배관이 그 면에서 바깥으로 나가야(=면과 마주 봐야) 0mm로 맞닿은 것이다.
          return u.x * fc.axis.x + u.y * fc.axis.y + u.z * fc.axis.z > 0.9;
        });
        if (f) out.push({ pipe, idx, face: f, axis: { ...f.axis } });
      });
    });
    return out;
  }

  // 부속을 축 a 위로 d(m)만큼 옮기고, 양쪽 배관 끝을 같은 만큼 데려간다.
  //  · 한쪽 배관은 d만큼 길어지고 반대쪽은 d만큼 짧아진다 — 틈은 그대로 0.000m.
  //  · 끝에서 이어진 구간이 50mm보다 짧아지려 하면 그 자리에서 멈춘다(배관이 뒤집히지 않게).
  //  · 길이는 '끝점→이웃점' 구간으로 잰다 — 배관 총길이는 0을 지나면 다시 늘어나서 부족하다.
  // parts: [{ pipe, idx, pts0 }] (pts0 = 옮기기 전 점들), base = 부속의 처음 자리.
  stretchApply(parts, spec, a, base, d) {
    const MIN = INSERT_MIN_SIDE;
    let lo = -Infinity;
    let hi = Infinity;
    parts.forEach((pt) => {
      const q = pt.pts0;
      const idx = pt.idx;
      const nb = idx === 0 ? q[1] : q[q.length - 2];
      const e = q[idx];
      const s0 = Math.hypot(e.x - nb.x, e.y - nb.y, e.z - nb.z);
      if (!(s0 > 1e-6)) return;
      const ux = (nb.x - e.x) / s0;
      const uy = (nb.y - e.y) / s0;
      const uz = (nb.z - e.z) / s0;
      // d만큼 옮기면 이 구간 길이 = s0 − d·rate — 50mm 아래로는 못 간다.
      // v133 — 이동 축과 나란한(|rate|≈1) 배관만 늘고 준다. 수직 배관 끝을 옆으로 끌면
      //  마지막 구간이 사선으로 비뚤어졌다 — 나란하지 않은 배관은 건드리지 않는다.
      const rate = a.x * ux + a.y * uy + a.z * uz;
      if (Math.abs(rate) < 0.98) return;
      const bound = (s0 - MIN) / rate;
      if (rate > 0) hi = Math.min(hi, bound);
      else lo = Math.max(lo, bound);
    });
    let used = d;
    let clamped = false;
    if (used > hi) { used = hi; clamped = true; }
    if (used < lo) { used = lo; clamped = true; }
    if (!Number.isFinite(used)) used = 0;
    if (Math.abs(used) < 1e-6) used = 0;
    clamped = clamped && Math.abs(used - d) > 1e-6;
    parts.forEach((pt) => {
      const q = pt.pipe.points;
      pt.pts0.forEach((p, i) => { q[i] = { ...p }; });
      if (q.length > pt.pts0.length) q.length = pt.pts0.length;
      const e = pt.pts0[pt.idx];
      const nb = pt.idx === 0 ? pt.pts0[1] : pt.pts0[pt.pts0.length - 2];
      const s0 = Math.hypot(e.x - nb.x, e.y - nb.y, e.z - nb.z) || 1;
      const rate = a.x * (nb.x - e.x) / s0 + a.y * (nb.y - e.y) / s0 + a.z * (nb.z - e.z) / s0;
      if (Math.abs(rate) < 0.98) return;   // 수직 배관은 그대로 — 사선으로 끌리지 않는다
      q[pt.idx] = {
        x: r3(e.x + a.x * used),
        y: Math.max(0, r3(e.y + a.y * used)),
        z: r3(e.z + a.z * used),
      };
    });
    spec.x = r3(base.x + a.x * used);
    spec.y = Math.max(0, r3(base.y + a.y * used));
    spec.z = r3(base.z + a.z * used);
    return { used, clamped };
  }

  // 방향 버튼(↔️ 위치 이동) 한 번 — 배관 축 방향이면 양쪽 배관 길이가 자동으로 늘고 준다.
  // 축과 다른 방향(옆으로 빼기)이면 null을 돌려 평소 이동으로 넘긴다.
  stretchMove(spec, dx, dy, dz) {
    const found = this.stretchPartners(spec);
    if (!found.length) return null;
    const len = Math.hypot(dx, dy, dz);
    if (len < 1e-9) return null;
    const u = { x: dx / len, y: dy / len, z: dz / len };
    // 배관 유로 축과 나란한 접합면이 하나라도 있어야 '축 방향 이동'이다.
    // 이동 축과 나란한 면에 물린 배관만 신축 대상으로 삼는다(수직 배관은 끌지 않는다)
    const par = found.filter((pt) => Math.abs(pt.axis.x * u.x + pt.axis.y * u.y + pt.axis.z * u.z) > 0.98);
    if (!par.length) return null;
    const parts = par.map((pt) => ({
      pipe: pt.pipe, idx: pt.idx, pts0: pt.pipe.points.map((q) => ({ ...q })),
    }));
    const base = { x: Number(spec.x) || 0, y: Number(spec.y) || 0, z: Number(spec.z) || 0 };
    const r = this.stretchApply(parts, spec, u, base, len);
    const report = parts.map((pt) => ({
      name: pt.pipe.name,
      from: pipeLength(pt.pts0),
      to: pipeLength(pt.pipe.points),
    }));
    return { used: r.used, clamped: r.clamped, report, blocked: !r.used };
  }

  // ── v133 — 배관 하나를 옮길 때 맞닿은 배관·부속 자동 신축 ─────────────────────
  //  · 배관 P를 이동 축 u 로 옮기면, P의 시작·끝에 0mm로 맞닿은 ① 다른 배관 끝(직선 이음)
  //    ② 엘보·밸브 같은 부속(그리고 그 부속의 다른 접속구에 물린 배관)이 **이동 축과 나란하면**
  //    그 끝도 같이 따라와 길이가 늘거나 준다(0mm 접합 유지 · 배관 최소 50mm).
  //  · 나란하지 않은 배관은 끌지 않아 수직 배관이 사선으로 비뚤어지지 않는다.
  //  · 부속이 다른 장비(노즐)에 물려 함께 움직일 수 없으면 그 부속 쪽은 건드리지 않는다.
  pipeEndGeo(pipe, idx) {
    const q = (pipe && pipe.points) || [];
    if (q.length < 2) return null;
    const p = q[idx];
    const nb = idx === 0 ? q[1] : q[q.length - 2];
    const l = Math.hypot(nb.x - p.x, nb.y - p.y, nb.z - p.z);
    if (l < 1e-6) return null;
    return { x: (nb.x - p.x) / l, y: (nb.y - p.y) / l, z: (nb.z - p.z) / l, len: l };
  }

  // 배관 P의 양 끝에 맞닿은 것 중 이동 축 u 로 함께 따라올 수 있는 것들의 계획.
  //  반환 { parts: [{pipe, idx, pts0, s0, rate}], movers: [{spec, x0, y0, z0}] } — 없으면 null.
  collectPipeStretch(pipeSpec, u) {
    if (!pipeSpec || !Array.isArray(pipeSpec.points) || pipeSpec.points.length < 2) return null;
    const tol = 0.006;
    const near = (a, b) => !!a && !!b && Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z) <= tol;
    const parts = [];
    const movers = [];
    const seenP = new Set();
    const seenE = new Set();
    const addPart = (q, idx) => {
      const key = `${q.id}:${idx}`;
      if (seenP.has(key)) return true;
      const d = this.pipeEndGeo(q, idx);
      if (!d) return false;
      const rate = u.x * d.x + u.y * d.y + u.z * d.z;
      if (Math.abs(rate) < 0.98) return false;
      seenP.add(key);
      parts.push({ pipe: q, idx, pts0: q.points.map((pt) => ({ ...pt })), s0: d.len, rate });
      return true;
    };
    const planEq = (eq, seen) => {
      if (seen.has(eq.id)) return { parts: [], movers: [] };
      seen.add(eq.id);
      let faces = [];
      try { faces = equipConnectFaces(eq) || []; } catch (e) { faces = []; }
      if (!faces.length) return null;
      // v140 — 배관을 축 방향이 아닌 곳(위·앞·뒤 등)으로 옮길 땐 접합 부속이 따라오면 안 된다.
      //  (예: 평면 배관을 위로 500mm 옮겼을 때 플랜지가 같이 딸려가 "이미 중심축에 맞아 있습니다"가
      //  반복되던 묘즈 v139 재검증) — 부속도 안쪽 유로 축이 이동 방향 u 와 나란할 때만 따라온다.
      const alongMove = faces.some((f) => f && f.axis && Math.abs(f.axis.x * u.x + f.axis.y * u.y + f.axis.z * u.z) > 0.98);
      if (!alongMove) return null;
      const my = { parts: [], movers: [] };
      for (const f of faces) {
        if (!f || !f.tip) continue;
        // 이 면에 다른 장비(노즐)가 닿아 있으면 부속을 옮길 수 없다
        for (const e2 of this.state.equipment) {
          if (!e2 || e2.id === eq.id || !e2.type || !BODY_EQ_TYPES.has(e2.type)) continue;
          let tips = [];
          try { tips = [...equipNozzles(e2).map((n) => n.tip), ...equipPorts(e2).map((n) => n.tip)]; } catch (e) { tips = []; }
          if (tips.some((tp) => near(tp, f.tip))) return null;
        }
        // 이 면에 맞닿은 배관 끝 — 나란할 때만 따라온다
        let bad = false;
        for (const q of this.state.pipes) {
          if (!q || q.id === pipeSpec.id) continue;
          const qp = q.points || [];
          if (qp.length < 2) continue;
          [[0, qp[0]], [qp.length - 1, qp[qp.length - 1]]].forEach(([idx, pt]) => {
            if (bad || !near(pt, f.tip)) return;
            const d = this.pipeEndGeo(q, idx);
            if (!d) return;
            const rate = u.x * d.x + u.y * d.y + u.z * d.z;
            if (Math.abs(rate) < 0.98) { bad = true; return; }
            my.parts.push({ pipe: q, idx, pts0: q.points.map((pt2) => ({ ...pt2 })), s0: d.len, rate });
          });
          if (bad) return null;
        }
        // 이 면에 맞닿은 다른 부속 — 재귀
        for (const e2 of this.state.equipment) {
          if (!e2 || !e2.type || e2.id === eq.id || BODY_EQ_TYPES.has(e2.type)) continue;
          let f2 = [];
          try { f2 = equipConnectFaces(e2) || []; } catch (e) { f2 = []; }
          if (!f2.some((x) => x && x.tip && near(x.tip, f.tip))) continue;
          const sub = planEq(e2, seen);
          if (!sub) return null;
          my.parts.push(...sub.parts);
          my.movers.push(...sub.movers);
        }
      }
      my.movers.push({ spec: eq, x0: Number(eq.x) || 0, y0: Number(eq.y) || 0, z0: Number(eq.z) || 0 });
      return my;
    };
    const fromEnd = (idx) => {
      const q = pipeSpec.points || [];
      if (q.length < 2) return;
      const E = q[idx];
      const dP = this.pipeEndGeo(pipeSpec, idx);
      if (!dP) return;
      // ① 다른 배관 끝이 그대로 맞닿은 직선 이음
      this.state.pipes.forEach((q2) => {
        if (!q2 || q2.id === pipeSpec.id) return;
        const qp = q2.points || [];
        if (qp.length < 2) return;
        if (near(qp[0], E)) addPart(q2, 0);
        if (near(qp[qp.length - 1], E)) addPart(q2, qp.length - 1);
      });
      // ② 부속이 맞닿음 — 그 면의 바깥 축이 배관으로 향하면 물린 것
      this.state.equipment.forEach((eq) => {
        if (!eq || !eq.type || seenE.has(eq.id) || BODY_EQ_TYPES.has(eq.type)) return;
        let faces = [];
        try { faces = equipConnectFaces(eq) || []; } catch (e) { faces = []; }
        const f = faces.find((fc) => fc && fc.tip && near(fc.tip, E)
          && (fc.axis.x * dP.x + fc.axis.y * dP.y + fc.axis.z * dP.z) > 0.9);
        if (!f) return;
        const seen = new Set();
        const sub = planEq(eq, seen);
        if (!sub) return;
        seen.forEach((id) => seenE.add(id));
        sub.parts.forEach((pt) => {
          const key = `${pt.pipe.id}:${pt.idx}`;
          if (seenP.has(key)) return;
          seenP.add(key);
          parts.push(pt);
        });
        sub.movers.forEach((mv) => { if (!movers.some((m) => m.spec.id === mv.spec.id)) movers.push(mv); });
      });
    };
    fromEnd(0);
    fromEnd(pipeSpec.points.length - 1);
    if (!parts.length && !movers.length) return null;
    return { parts, movers };
  }

  // 계획을 이행 — u 방향으로 used 만큼: 따라오는 배관 끝 + 부속 이동. 50mm 하한은 lo·hi 로 자른다.
  //  (배관 P 본체의 이동은 호출한 쪽이 한다 — used 를 돌려준다)
  pipeStretchRun(plan, u, d) {
    const MIN = INSERT_MIN_SIDE;
    let lo = -Infinity;
    let hi = Infinity;
    plan.parts.forEach((pt) => {
      const bound = (pt.s0 - MIN) / pt.rate;
      if (pt.rate > 0) hi = Math.min(hi, bound);
      else lo = Math.max(lo, bound);
    });
    let used = d;
    let clamped = false;
    if (used > hi) { used = hi; clamped = true; }
    if (used < lo) { used = lo; clamped = true; }
    if (!Number.isFinite(used)) used = 0;
    if (Math.abs(used) < 1e-9) used = 0;
    clamped = clamped && Math.abs(used - d) > 1e-6;
    plan.parts.forEach((pt) => {
      const q = pt.pipe.points;
      pt.pts0.forEach((p, i) => { q[i] = { ...p }; });
      if (q.length > pt.pts0.length) q.length = pt.pts0.length;
      const e = pt.pts0[pt.idx];
      q[pt.idx] = {
        x: r3(e.x + u.x * used),
        y: Math.max(0, r3(e.y + u.y * used)),
        z: r3(e.z + u.z * used),
      };
    });
    plan.movers.forEach((mv) => {
      mv.spec.x = r3(mv.x0 + u.x * used);
      mv.spec.y = Math.max(0, r3(mv.y0 + u.y * used));
      mv.spec.z = r3(mv.z0 + u.z * used);
    });
    return { used, clamped };
  }

  // 방향 버튼 — 배관 한 개를 옮길 때 맞닿은 배관·부속 자동 신축. 축과 나란한 연결이 없으면 null.
  pipeStretchMove(pipeSpec, dx, dy, dz) {
    if (!pipeSpec || !Array.isArray(pipeSpec.points)) return null;
    const len = Math.hypot(dx, dy, dz);
    if (len < 1e-9) return null;
    const u = { x: dx / len, y: dy / len, z: dz / len };
    const plan = this.collectPipeStretch(pipeSpec, u);
    if (!plan) return null;
    const pts0 = pipeSpec.points.map((q) => ({ ...q }));
    const r = this.pipeStretchRun(plan, u, len);
    pipeSpec.points.forEach((q, i) => {
      const o = pts0[i];
      q.x = r3(o.x + u.x * r.used);
      q.y = Math.max(0, r3(o.y + u.y * r.used));
      q.z = r3(o.z + u.z * r.used);
    });
    const report = plan.parts.map((pt) => ({
      name: pt.pipe.name,
      from: pipeLength(pt.pts0),
      to: pipeLength(pt.pipe.points),
    }));
    return { used: r.used, clamped: r.clamped, report, blocked: !r.used };
  }

  // 장비·부속·배관을 통째로 Δ만큼 옮긴다 — 모양은 그대로.
  moveSpecBy(spec, dx, dy, dz) {
    if (!spec) return;
    if (Array.isArray(spec.points)) {
      spec.points.forEach((q) => {
        q.x = r3(q.x + dx);
        q.y = Math.max(0, r3(q.y + dy));
        q.z = r3(q.z + dz);
      });
      return;
    }
    spec.x = r3((Number(spec.x) || 0) + dx);
    spec.y = Math.max(0, r3((Number(spec.y) || 0) + dy));
    spec.z = r3((Number(spec.z) || 0) + dz);
  }

  // 배관의 한 끝(end)을 target 좌표에 정확히 앉힌다 — 0.000m 이음.
  joinPipeEndTo(end, target) {
    const spec = end.spec;
    const pts = spec.points;
    const other = end.other;
    const dSeg = Math.hypot(target.x - other.x, target.y - other.y, target.z - other.z);
    const dTip = Math.hypot(target.x - end.tip.x, target.y - end.tip.y, target.z - end.tip.z);
    if (dTip < 1e-4) return;
    const uTip = { x: (target.x - end.tip.x) / dTip, y: (target.y - end.tip.y) / dTip, z: (target.z - end.tip.z) / dTip };
    const lOther = Math.hypot(other.x - end.tip.x, other.y - end.tip.y, other.z - end.tip.z) || 1;
    const uOther = { x: (other.x - end.tip.x) / lOther, y: (other.y - end.tip.y) / lOther, z: (other.z - end.tip.z) / lOther };
    const dot = uTip.x * uOther.x + uTip.y * uOther.y + uTip.z * uOther.z;
    // 거의 같은 축이거나 남는 길이가 너무 짧으면 끝점만 옮긴다 — 직선 연장·단축.
    if ((Math.abs(dot) > 0.98 && dSeg > 0.05) || dSeg < 0.1) {
      pts[end.idx] = { x: target.x, y: target.y, z: target.z };
      return;
    }
    // 어긋나 있으면 그 앞 점에서 target까지 90° 경로로 잇고, 꺾인 자리에 엘보를 세운다.
    const path = this.orthoPath(other, target);
    if (path.length < 2) { pts[end.idx] = { x: target.x, y: target.y, z: target.z }; return; }
    const insert = path.slice(1);
    if (end.idx === pts.length - 1) pts.splice(pts.length - 1, 1, ...insert);
    else pts.splice(0, 1, ...insert.slice().reverse());
    // 꺾임마다 엘보 — 배관 사이 각진 모서리가 빈 채로 보이지 않게.
    const bore = BORES[spec.bore] ? spec.bore : this.cmdBore;
    for (let i = 1; i < path.length - 1; i += 1) {
      const cur = path[i];
      const inV = unit2(cur, path[i - 1]);
      const outV = unit2(cur, path[i + 1]);
      const same = this.state.equipment.filter((q) => q.type === 'elbow').length;
      this.state.equipment.push(makeEquipment('elbow', {
        name: `EL-${100 + same + 1} 엘보`,
        x: cur.x, y: cur.y, z: cur.z, bore,
        inDir: [inV.x, inV.y, inV.z], outDir: [outV.x, outV.y, outV.z],
        rot: this.rotForDir({ x: outV.x, y: outV.y, z: outV.z }, this.cmdRot),
      }));
    }
  }

  // ── 선택한 것 위치 이동 (v73) ───────────────────────────────────────────
  // 방향 버튼(←/→/앞/뒤/↑/↓)으로 단위(10·50·100·500·1000mm)만큼 옮긴다.
  //  · 배관도 옮긴다 — 모든 점(points)을 같은 Δ만큼 통째로.
  //  · 여러 개를 골랐으면(☑️) 고른 것 전부에 똑같은 Δ(dx, dy, dz)를 준다.
  // '드래그 이동'을 켜면 3D 바닥에서 손가락으로 끌어 옮긴다. 실행취소(↩) 한 번이면 되돌아온다.
  moveSelectedStep(axis, sign, meters) {
    const items = this.selectedSpecs();
    if (!items.length) return;
    const multi = items.length > 1;
    // 옮기기 전에 이미 딱 붙어 있던 면 — 그 면으로 보폭 이동이 끌려 돌아가지 않게 기억한다.
    const preContact = this.magnetContactKeys(items);
    // v136 — 이미 0.0mm로 맞춰져 있던 중심축도 기억한다(그 자리를 떠나는 이동을 되돌리지 않게).
    const preFine = this.microAlignSkipKeys(items);
    this.pushUndo(multi ? `${items.length}개 같이 이동` : '위치 이동');
    const dx = axis === 'x' ? sign * meters : 0;
    const dy = axis === 'y' ? sign * meters : 0;
    const dz = axis === 'z' ? sign * meters : 0;
    // ✂️ 끼워넣은 부속·밸브 — 배관 축 방향 이동이면 양쪽 배관 끝이 따라와 길이가 자동으로 늘고 준다 (v75).
    //  v133 — 배관 자체를 옮길 때도 그 배관에 맞닿은(직선 이음 · 엘보+배관) 이웃 배관이 이동 축과 나란하면
    //  같이 따라와 길이가 자동으로 늘고 준다(0mm 접합 유지 · 최소 50mm).
    if (!multi) {
      const one = items[0].spec;
      const st = Array.isArray(one.points)
        ? this.pipeStretchMove(one, dx, dy, dz)
        : this.stretchMove(one, dx, dy, dz);
      if (st) {
        this.hideAlignGuides(0);
        this.rebuild();
        const n = Math.round(meters * 1000);
        // v153 — 50mm 한계에 걸렸을 때는 모바일 390px에서도 안 잘리게 짧고 분명한 안내만 띄운다(사진 34869).
        if (st.blocked) {
          this.undoStack.pop();   // 아무것도 안 움직였으면 되돌릴 것도 남기지 않는다
          this.toast('↔️ 최소 50mm 한계 — 더 못 움직임 (같이 선택해서 이동)', { type: 'err' });
          return;
        }
        if (st.clamped) {
          const movedMm = Math.round(Math.abs(st.used || 0) * 1000);
          this.lastMove = `${n}mm 요청 · ${movedMm}mm만 이동 · 최소 50mm 한계`;
          this.toast(`↔️ 최소 50mm 한계 — ${movedMm}mm만 이동 (같이 선택해서 이동)`,
            { type: 'err', action: '되돌리기', onAction: () => this.undo() });
          return;
        }
        const txt = st.report.map((r) => {
          const dmm = Math.round((r.to - r.from) * 1000);
          return `${r.name} ${fmt(r.from)}→${fmt(r.to)}m (${dmm >= 0 ? '+' : ''}${dmm}mm)`;
        }).join(' · ');
        this.lastMove = `${n}mm · 자동 신축`;
        this.toast(`↔️ ${one.name} 이동 — ${txt} · 틈 0.0mm`,
          { type: 'ok', action: '되돌리기', onAction: () => this.undo() });
        return;
      }
    }
    this.applyMoveDelta(items, dx, dy, dz);
    const spec = items[0].spec;
    // ✨ 정렬 표시 (v77) — 옮긴 배관 끝·부속 중심이 다른 배관 끝·엘보 중심·노즐과 X·Y·Z 중
    // 하나가 15mm 안으로 맞으면 밝은 점선과 `정렬` 배지만 띄운다. 누른 보폭 그대로 두고 좌표는
    // 절대 끌어가지 않는다(2026-11-27 사용자: "다른곳에 정렬하더니 배관을 가져가버리네").
    const al = this.alignShowMoved(items, 15);
    let axisHit = false;
    // 장비는 바닥 십자 안내선만 — 다른 장비와 150mm 안이면 그 축을 보여 준다(좌표는 안 바꿈).
    if (!multi && !Array.isArray(spec.points)) {
      const snap = this.alignSnapFor(spec, spec.x, spec.z);
      axisHit = (axis === 'x' && snap.hitX) || (axis === 'z' && snap.hitZ);
      if (axis !== 'y') this.showAlignGuides(spec.x, spec.z, snap);
      this.hideAlignGuides(axisHit ? 1400 : 600);
    } else {
      this.hideAlignGuides(0);
    }
    // 옮긴 배관 끝이 탱크 벽면 가까이 오면 그 자리에 노즐을 맞춘다 (v72 기능 유지).
    const fits = this.autoFitMovedPipes(items);
    // 🧲 배관 끝·부속 접합면이 엘보·밸브·티·노즐·배관 끝 접합면 60mm 안이면 0.0mm로 붙인다 (v74 · v136 부속까지).
    const mag = fits.length ? null : this.moveMagnetSnap(items, preContact);
    // v136 — 1~15mm 미세 어긋남(같은 축 옆 어긋남·마주 보는 면)은 자동으로 중심을 맞춘다.
    const fine = (fits.length || mag) ? null : this.microAlignSnap(items, { skipKeys: preFine });
    this.rebuild();
    const n = Math.round(meters * 1000);
    const dTxt = `${axis === 'x' ? 'X' : axis === 'z' ? 'Z' : '높이'} ${sign > 0 ? '+' : '-'}${n}mm`;
    this.lastMove = `${n}mm · ${dTxt}`;
    let where = '';
    if (!Array.isArray(spec.points)) where = ` → (${fmt(spec.x)}, ${fmt(spec.y)}, ${fmt(spec.z)})m`;
    else if (spec.points.length) {
      const a = spec.points[0];
      const b = spec.points[spec.points.length - 1];
      where = ` → (${fmt(a.x)}, ${fmt(a.y)}, ${fmt(a.z)})~(${fmt(b.x)}, ${fmt(b.y)}, ${fmt(b.z)})m`;
    }
    if (fits.length) { this.toast(fits[0], { type: 'ok' }); return; }
    if (mag) {
      this.lastMove = `${n}mm · ${dTxt} · 🧲 ${mag.port.label}`;
      this.toast(`🧲 ${mag.port.label}에 붙었어요 · 0.0mm`, {
        action: '되돌리기', onAction: () => this.undo(),
      });
      return;
    }
    if (fine) {
      this.lastMove = `${n}mm · ${dTxt} · 🧲 ${fine.port.label} ${fine.kind === 'axis' ? '중심축' : ''}맞춤`.trim();
      this.toast(`🧲 ${fine.port.label} ${fine.kind === 'axis' ? '중심축' : '접합면'}에 맞췄어요 · 0.0mm`, {
        action: '되돌리기', onAction: () => this.undo(),
      });
      return;
    }
    if (al) {
      this.showAlign3D(al.from, al.probe);
      this.autoHideAlign3D(2000);
    }
    this.toast(`${multi ? `${items.length}개 같이 이동` : '위치 이동'} · ${dTxt}${where}${al ? ` · 정렬선 ${al.txt}` : ''}`);
  }

  // 이동 본체 — 고른 것 전부에 같은 Δ를 준다. 배관은 점 전체를, 장비는 중심을 옮긴다.
  // 커서가 그 장비 노즐에 붙어 있었으면 커서도 같이 따라간다(노즐 좌표는 spec에서 다시 계산된다).
  applyMoveDelta(items, dx, dy, dz) {
    if (!dx && !dy && !dz) return;
    let cursorMoved = false;
    items.forEach(({ spec }) => {
      if (Array.isArray(spec.points)) {
        spec.points.forEach((p) => {
          p.x = r3(p.x + dx);
          p.y = Math.max(0, r3(p.y + dy));
          p.z = r3(p.z + dz);
        });
        return;
      }
      const oldTips = equipPorts(spec).map((n) => ({ ...n.tip }));
      const nearNoz = oldTips.some((t) => Math.hypot(t.x - this.cmdCursor.x, t.y - this.cmdCursor.y, t.z - this.cmdCursor.z) < 0.02);
      spec.x = r3((spec.x || 0) + dx);
      spec.y = Math.max(0, r3((spec.y || 0) + dy));
      spec.z = r3((spec.z || 0) + dz);
      if (nearNoz) cursorMoved = true;
    });
    if (cursorMoved) {
      this.setCmdCursor({
        x: this.cmdCursor.x + dx,
        y: Math.max(0, this.cmdCursor.y + dy),
        z: this.cmdCursor.z + dz,
      }, this.cmdMarked);
    }
  }

  // 옮긴 배관의 양 끝이 탱크 벽면 가까이 오면 그 자리에 노즐을 맞춘다 (v72).
  autoFitMovedPipes(items) {
    const texts = [];
    items.forEach(({ spec }) => {
      if (!Array.isArray(spec.points) || spec.points.length < 2) return;
      [0, spec.points.length - 1].forEach((i) => {
        const fit = this.autoFitTankNozzle(spec, i);
        if (fit && fit.text) texts.push(fit.text);
      });
    });
    return texts;
  }

  // 드래그 이동 시작/진행/끝 — 손가락이 바닥(수평면 y=0)을 가리키는 점을 따라간다.
  // 고른 것이 여러 개면 전부 같은 Δ(dx, 0, dz)만큼 함께 움직이고, 배관도 점 전체가 따라온다.
  moveDragStart(ev) {
    const items = this.selectedSpecs();
    if (!items.length) return false;
    const p = this.groundPointAt(ev);
    if (!p) return false;
    this.moveDragState = {
      id: ev.pointerId,
      grab: p,
      moved: false,
      // 처음부터 딱 붙어 있던 면은 자석이 다시 잡아끌지 않게 기억한다 (v74).
      contact: this.magnetContactKeys(items),
      single: items.length === 1 ? items[0].spec : null,
      items: items.map(({ sel, spec }) => ({
        sel,
        spec,
        x0: Array.isArray(spec.points) ? null : Number(spec.x) || 0,
        z0: Array.isArray(spec.points) ? null : Number(spec.z) || 0,
        pts: Array.isArray(spec.points) ? spec.points.map((q) => ({ ...q })) : null,
        group: this.findObject(sel),
      })),
    };
    this.controls.enabled = false;
    // ✂️ 두 배관 사이에 앉은 부속 — 배관 축 방향으로 끌면 양쪽 배관 길이가 따라온다 (v75).
    if (items.length === 1 && !Array.isArray(items[0].spec.points)) {
      const spec1 = items[0].spec;
      const parts = this.stretchPartners(spec1);
      const fa = equipFlowAxis(spec1);
      const pick = parts.find((pt) => Math.abs(pt.axis.x * fa.x + pt.axis.y * fa.y + pt.axis.z * fa.z) > 0.99);
      const hl = pick ? Math.hypot(pick.axis.x, pick.axis.z) : 0;
      // 바닥 드래그는 수평 이동이라, 수평으로 놓인 배관 축에만 신축이 걸린다.
      if (pick && hl > 0.5) {
        this.moveDragState.stretch = {
          spec: spec1,
          a: { x: pick.axis.x / hl, y: 0, z: pick.axis.z / hl },
          base: {
            x: Number(spec1.x) || 0,
            y: Number(spec1.y) || 0,
            z: Number(spec1.z) || 0,
          },
          parts: parts.map((pt) => ({
            pipe: pt.pipe, idx: pt.idx, pts0: pt.pipe.points.map((q) => ({ ...q })),
          })),
          on: null,     // 끄는 방향을 보고 처음 한 번 정한다
          used: null,
        };
      }
    }
    // v133 — 배관 한 개 드래그: 끄는 축과 나란한 이웃 배관·부속을 자동 신축(auto stretch)한다.
    if (items.length === 1 && Array.isArray(items[0].spec.points) && items[0].spec.points.length >= 2) {
      const p0 = items[0].spec;
      this.moveDragState.pipeFlex = {
        spec: p0,
        pts0: p0.points.map((q) => ({ ...q })),
        pipes0: this.state.pipes.map((pp) => ({ pipe: pp, pts: (pp.points || []).map((q) => ({ ...q })) })),
        eq0: this.state.equipment.map((e) => ({ spec: e, x: Number(e.x) || 0, y: Number(e.y) || 0, z: Number(e.z) || 0 })),
        on: null, used: null,
      };
    }
    return true;
  }

  groundPointAt(ev) {
    if (!this.renderer) return null;
    const ray = this.raycastAt(ev);
    const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
    const hit = new THREE.Vector3();
    return ray.ray.intersectPlane(plane, hit) ? hit : null;
  }

  moveDragMove(ev) {
    const st = this.moveDragState;
    if (!st || (st.id != null && ev.pointerId !== st.id)) return;
    const p = this.groundPointAt(ev);
    if (!p) return;
    const rawDx = p.x - st.grab.x;
    const rawDz = p.z - st.grab.z;
    if (!st.moved && Math.hypot(rawDx, rawDz) > 0.01) {
      st.moved = true;
      this.pushUndo(st.items.length > 1 ? `${st.items.length}개 같이 드래그 이동` : '드래그 이동');
    }
    if (!st.moved) return;
    const spec = st.single;
    // v133 — 배관 한 개를 주로 한 축으로 끌면, 그 축에 나란히 물린 이웃 배관·부속이 따라와 길이가 늘고 준다.
    if (spec && Array.isArray(spec.points)) {
      const pf = st.pipeFlex;
      if (pf) {
        const raw = Math.hypot(rawDx, rawDz);
        if (pf.on === null && raw > 0.02) {
          pf.on = Math.abs(rawDx) >= 2 * Math.abs(rawDz) ? 'x'
            : (Math.abs(rawDz) >= 2 * Math.abs(rawDx) ? 'z' : 'free');
        }
        if (pf.on === 'x' || pf.on === 'z') {
          // 매 프레임 원본에서 다시 계산한다 — 되돌렸다가 축 방향으로만 옮기고 신축한다.
          pf.pipes0.forEach((rec) => {
            rec.pts.forEach((q, i) => { rec.pipe.points[i] = { ...q }; });
            if (rec.pipe.points.length > rec.pts.length) rec.pipe.points.length = rec.pts.length;
          });
          pf.eq0.forEach((rec) => { rec.spec.x = rec.x; rec.spec.y = rec.y; rec.spec.z = rec.z; });
          const d = pf.on === 'x' ? rawDx : rawDz;
          if (Math.abs(d) < 1e-6) { pf.used = null; this.refreshScene(); return; }
          const sg = d < 0 ? -1 : 1;
          const u = pf.on === 'x' ? { x: sg, y: 0, z: 0 } : { x: 0, y: 0, z: sg };
          const plan = this.collectPipeStretch(pf.spec, u);
          if (plan) {
            const r = this.pipeStretchRun(plan, u, Math.abs(d));
            pf.spec.points.forEach((q, i) => {
              const o = pf.pts0[i];
              q.x = r3(o.x + u.x * r.used);
              q.y = o.y;
              q.z = r3(o.z + u.z * r.used);
            });
            pf.used = { used: sg * r.used, clamped: r.clamped, parts: plan.parts };
            st.align3d = null;
            this.hideAlign3D();
            this.hideAlignGuides(0);
            this.refreshScene();
            return;
          }
          // 이 축으로 따라올 연결이 없으면 아래 보통 이동으로 — 원상복구된 상태 그대로 진행한다
        }
      }
    }
    if (spec && !Array.isArray(spec.points)) {
      // ✂️ 배관 축을 따라 끌면 두 배관의 길이가 자동으로 늘고 준다 — 틈 0.000m 유지 (v75).
      const sg = st.stretch;
      if (sg) {
        const raw = Math.hypot(rawDx, rawDz);
        if (sg.on == null && raw > 0.02) {
          sg.on = Math.abs(rawDx * sg.a.x + rawDz * sg.a.z) / raw > 0.7;
        }
        if (sg.on) {
          const r = this.stretchApply(sg.parts, sg.spec, sg.a, sg.base, rawDx * sg.a.x + rawDz * sg.a.z);
          sg.used = r;
          this.hideAlignGuides(0);
          // ✨ 드래그 정렬 (v77) — 신축 중인 부속도 다른 배관 끝·엘보·노즐과 X·Z가 거의 맞으면
          // 밝은 점선·`정렬` 배지로 알려 준다. 자리는 배관 축에 묶여 있으니 옮기지 않고 알려만 준다.
          const al = this.alignDragSnap([{ spec: sg.spec }], new Set([sg.spec.id]),
            { tol: 0.03, snap: false });
          st.align3d = al;
          if (al) this.showAlign3D(al.from, al.probe);
          else this.hideAlign3D();
          // 배관 길이가 눈에 보이게 — 장면만 다시 그린다(속성 창은 그대로).
          this.refreshScene();
          return;
        }
      }
      // 하나만 고른 장비·부속 — 기존처럼 접합면 자석 → 축 정렬.
      let nx = r3(st.items[0].x0 + rawDx);
      let nz = r3(st.items[0].z0 + rawDz);
      // 먼저 접합면 자석 — 근처(0.25m) 접합면이 있으면 그 자리에 0mm로 붙인다.
      const ps = this.portSnapFor(spec, nx, spec.y, nz);
      if (ps) {
        st.portSnap = ps;
        spec.x = ps.x;
        spec.y = ps.y;
        spec.z = ps.z;
        st.align3d = null;
        this.hideAlign3D();          // 접합면 자석이 우선 — 정렬 배지는 끈다
        if (st.items[0].group) st.items[0].group.position.set(spec.x, spec.y, spec.z);
        this.refreshHighlight();
        this.updateDims();
        return;
      }
      st.portSnap = null;
      // 다른 장비와 150mm 안이면 바닥 십자 안내선만 보여 준다 — 좌표는 손가락 그대로 (v77).
      const snap = this.alignSnapFor(spec, nx, nz);
      spec.x = nx;
      spec.z = nz;
      // ✨ 드래그 정렬 (v77) — 좌표는 그대로 두고, 다른 배관 끝·엘보 중심·노즐과 X·Z가
      // 45mm 안이면 밝은 점선과 `정렬` 배지만 띄운다.
      const al = this.alignDragSnap(st.items, new Set([spec.id]), { snap: false });
      st.align3d = al;
      if (al) this.showAlign3D(al.from, al.probe);
      else this.hideAlign3D();
      this.showAlignGuides(nx, nz, snap);
      // 가볍게 따라오게 — 무리한 전체 재구성 없이 그 그룹만 옮긴다.
      if (st.items[0].group) st.items[0].group.position.set(spec.x, spec.y, spec.z);
      this.refreshHighlight();
      this.updateDims();
      return;
    }
    // 배관 · 여러 개 — 고른 것 전부에 같은 Δ(모양은 그대로, 자리만).
    st.portSnap = null;
    this.hideAlignGuides(0);
    st.items.forEach((it) => {
      if (it.pts) {
        it.spec.points.forEach((q, i) => {
          const o = it.pts[i] || q;
          q.x = r3(o.x + rawDx);
          q.y = o.y;
          q.z = r3(o.z + rawDz);
        });
        // 배관 점은 월드 좌표라, 그룹을 같은 Δ만큼만 밀어 화면이 따라오게 한다.
        if (it.group) it.group.position.set(rawDx, 0, rawDz);
        return;
      }
      it.spec.x = r3(it.x0 + rawDx);
      it.spec.z = r3(it.z0 + rawDz);
      if (it.group) it.group.position.set(it.spec.x, it.spec.y, it.spec.z);
    });
    // 🧲 배관 끝이 엘보·밸브·티·노즐·배관 끝 15cm 안이면 0.000m로 붙인다 (v74).
    st.pipeSnap = this.moveMagnetSnap(st.items, st.contact);
    if (st.pipeSnap) {
      const mg = st.pipeSnap.delta;
      st.align3d = null;
      this.hideAlign3D();          // 접합면 자석이 우선 — 정렬 배지는 끈다
      st.items.forEach((it) => {
        if (!it.group) return;
        if (it.pts) it.group.position.set(rawDx + mg.x, mg.y, rawDz + mg.z);
        else it.group.position.set(it.spec.x, it.spec.y, it.spec.z);
      });
    } else {
      // ✨ 드래그 정렬 (v77) — 옮기는 배관 양 끝이 다른 배관 끝·엘보 중심·노즐과 X·Z가
      // 45mm 안이면 밝은 점선과 `정렬` 배지만 띄운다. 좌표는 손가락 위치 그대로 둔다
      // (2026-11-27 사용자: "움직이고 있는데 가져가면 안되지 정렬선만 표시 해주고").
      const al = this.alignDragSnap(st.items, new Set(st.items.map((it) => it.spec.id)),
        { snap: false });
      st.align3d = al;
      if (al) this.showAlign3D(al.from, al.probe);
      else this.hideAlign3D();
    }
    this.refreshHighlight();
    this.updateDims();
  }

  moveDragEnd() {
    const st = this.moveDragState;
    if (!st) return;
    this.moveDragState = null;
    this.controls.enabled = true;
    this.hideAlignGuides(1200);
    // ✨ 드래그 정렬 (v77) — 손을 뗀 뒤에는 1.2초만 남겨 두고 사라진다(맞은 게 없었으면 바로 끈다).
    if (st.align3d) this.autoHideAlign3D(1200);
    else this.hideAlign3D();
    if (!st.moved) return;
    // v133 — 배관 드래그 자동 신축
    if (st.pipeFlex && st.pipeFlex.used && Math.abs(st.pipeFlex.used.used) > 1e-9) {
      const used = st.pipeFlex.used;
      const rep = used.parts.map((pt) => {
        const dmm = Math.round((pipeLength(pt.pipe.points) - pipeLength(pt.pts0)) * 1000);
        return `${pt.pipe.name} ${fmt(pipeLength(pt.pts0))}→${fmt(pipeLength(pt.pipe.points))}m (${dmm >= 0 ? '+' : ''}${dmm}mm)`;
      }).join(' · ');
      this.rebuild();
      this.lastMove = '드래그 · 자동 신축';
      this.toast(`↔️ 자동 신축 — ${rep || '연결 배관'} · 틈 0.0mm${used.clamped ? ' (배관 최소 50mm에서 멈춤)' : ''}`,
        { type: used.clamped ? 'err' : 'ok', action: '되돌리기', onAction: () => this.undo() });
      return;
    }
    // ✂️ 자동 신축 드래그 — 부속과 양쪽 배관이 함께 움직였다.
    if (st.stretch && st.stretch.used) {
      const rep = st.stretch.parts.map((pt) => {
        const dmm = Math.round((pipeLength(pt.pipe.points) - pipeLength(pt.pts0)) * 1000);
        return `${pt.pipe.name} ${fmt(pipeLength(pt.pts0))}→${fmt(pipeLength(pt.pipe.points))}m (${dmm >= 0 ? '+' : ''}${dmm}mm)`;
      }).join(' · ');
      const cl = st.stretch.used.clamped;
      this.rebuild();
      this.lastMove = `드래그 · 자동 신축`;
      this.toast(`↔️ 자동 신축 — ${rep} · 틈 0.0mm${cl ? ' (배관 최소 50mm에서 멈춤)' : ''}`,
        { type: cl ? 'err' : 'ok', action: '되돌리기', onAction: () => this.undo() });
      return;
    }
    const fits = this.autoFitMovedPipes(st.items.map((it) => ({ spec: it.spec })));
    this.rebuild();
    const spec = this.getSelectedSpec();
    if (fits.length) {
      this.toast(fits[0], { action: '되돌리기', onAction: () => this.undo() });
      return;
    }
    if (st.portSnap && spec) {
      this.toast(`접합면에 붙였습니다 · (${fmt(spec.x)}, ${fmt(spec.y)}, ${fmt(spec.z)})m`, {
        action: '되돌리기', onAction: () => this.undo(),
      });
      return;
    }
    if (st.pipeSnap) {
      this.lastMove = `드래그 이동 · 🧲 ${st.pipeSnap.port.label}`;
      this.toast(`🧲 ${st.pipeSnap.port.label}에 붙었어요 · 0.0mm`, {
        action: '되돌리기', onAction: () => this.undo(),
      });
      return;
    }
    // v136 — 드래그를 놓은 자리에서 1~15mm 미세 어긋남이면 중심축·접합면을 0.0mm로 맞춘다.
    const fine = this.microAlignSnap(st.items, { skipKeys: st.contact });
    if (fine) {
      this.rebuild();
      const kind = fine.kind === 'axis' ? '중심축' : '접합면';
      this.lastMove = `드래그 이동 · 🧲 ${fine.port.label} ${kind} 맞춤`;
      this.toast(`🧲 ${fine.port.label} ${kind}에 맞췄어요 · 0.0mm`, {
        action: '되돌리기', onAction: () => this.undo(),
      });
      return;
    }
    const n = st.items.length;
    const one = spec && !Array.isArray(spec.points)
      ? `(${fmt(spec.x)}, ${fmt(spec.y)}, ${fmt(spec.z)})m` : '';
    this.lastMove = n > 1 ? `${n}개 같이 드래그 이동` : '드래그 이동';
    this.toast(n > 1 ? `${n}개 같이 이동 완료${one ? ' · ' + one : ''}` : `위치 이동${one ? ' → ' + one : ''}`, {
      action: '되돌리기', onAction: () => this.undo(),
    });
  }

  // 접속구·접합면 끝에서 이어 그리기 — 그 자리·방향·관경으로 커서를 옮긴다.
  //  · 티 : 직진 A·직진 B·분기 3포트
  //  · 그 밖의 2포트 부속(엘보·밸브·스트레이너·레듀샤·플랜지·플렉시블 조인트·유량계…) : 앞·뒤 양쪽 면
  //    (2026-11-26 사용자: "엘보 이어그리기 양쪽 다 되야하는데 한쪽만 되고" → "엘보 뿐만 아니라 모두 다")
  portContinue(key) {
    const spec = this.getSelectedSpec();
    if (!spec || !key) return;
    const ports = spec.type === 'tee' ? teePorts(spec) : equipConnectFaces(spec);
    const p = ports.find((x) => x.nid === key);
    if (!p) return;
    const meta = this.portList(spec).find((x) => x.nid === key) || {};
    // 그 접합면의 관경 — 엘보·밸브는 부속 관경, 레듀샤·티는 면별 관경 (v74).
    const bore = this.faceBore(spec, { ...p, bore: meta.bore || p.bore }) || this.cmdBore;
    this.aimAtNozzle({ ...p, bore });
    this.clearSelection();
    const label = spec.type === 'tee' ? TEE_PORT_LABELS[key] : (meta.dirName || '접합면');
    this.toast(`📍 ${label} ${bore} 끝에서 이어 그립니다 · 커서 (${fmt(p.tip.x)}, ${fmt(p.tip.y)}, ${fmt(p.tip.z)})m`);
  }

  // ── 🔗 잇기 — 커서에서 탭한 접속구까지 배관을 바로 연결 ─────────────────
  setLinkMode(on) {
    this.linkMode = !!on;
    const b = $('#cmdLink');
    if (b) {
      b.classList.toggle('on', this.linkMode);
      b.setAttribute('aria-pressed', this.linkMode ? 'true' : 'false');
    }
    if (this.linkMode) {
      this.toast('🔗 잇기 — 커서에서 이을 접속구(티·노즐·배관 끝)를 3D에서 탭하세요. 경로를 점선으로 먼저 보여 주고 [🔗 연결]로 확정합니다.');
    } else if (on === false) {
      this.clearLinkPreview();
      this.linkRoute = null;
      this.toast('잇기를 껐습니다.');
    }
  }

  // 탭한 자리 근처의 접속구 — 장비·티 포트(노즐), 배관 양 끝. bore는 이어 그릴 관경.
  //  v133 — opts.exclude(점) 를 주면 그 점에서 excludeTol(기본 2cm) 안의 자기 자리 후보는 뺀다:
  //   🔗 잇기에서 지금 커서가 서 있는 곳 자신이 후보로 잡혀 바로 옆·위의 다른 접속구를 누를 수 없던 문제(`47011`).
  connectTargetAt(ev, radiusPx, opts) {
    const rect = this.renderer.domElement.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    const px = ev.clientX - rect.left;
    const py = ev.clientY - rect.top;
    const v = new THREE.Vector3();
    const o = opts || {};
    const ex = o.exclude || null;
    const exTol = o.excludeTol == null ? 0.02 : o.excludeTol;
    let best = null;
    const take = (p, label, bore, extra) => {
      if (ex && Math.hypot(p.x - ex.x, p.y - ex.y, p.z - ex.z) <= exTol) return;
      v.set(p.x, p.y, p.z).project(this.camera);
      if (v.z > 1 || v.z < -1) return;
      const sx = (v.x * 0.5 + 0.5) * rect.width;
      const sy = (-v.y * 0.5 + 0.5) * rect.height;
      const d = Math.hypot(sx - px, sy - py);
      if (d > radiusPx || (best && d >= best.d)) return;
      best = { p: { x: p.x, y: p.y, z: p.z }, label, bore, d, ...(extra || {}) };
    };
    this.state.equipment.forEach((e) => {
      if (o.skipEquipId && e.id === o.skipEquipId) return;
      equipPorts(e).forEach((n) => {
        // 플랜지·노즐은 면의 바깥 방향도 넘긴다 — 45° 잇기가 그 축으로 꺾어 들어간다 (v85).
        take(n.tip, `${e.name} ${n.label || NOZZLE_LABELS[n.dir] || ''}`.trim(), n.bore,
          n.seat ? { seat: n.seat, portAxis: n.axis, axis: n.axis } : { axis: n.axis });
      });
      // 엘보·레듀샤 같은 용접 접합면도 대상 — 그 면의 관경을 물려준다 (v74)
      //  v124 — 부속에 입힌 색도 함께 넘긴다(파란 엘보에 잇기 → 새 배관·엘보도 파랑)
      equipConnectFaces(e).forEach((n) => {
        take(n.tip, `${e.name} ${TEE_PORT_LABELS[n.nid] || '접합면'}`.trim(), this.faceBore(e, n),
          { axis: n.axis, color: this.equipLineColor(e), equipId: e.id, portNid: n.nid });
      });
    });
    this.state.pipes.forEach((p) => {
      const pts = p.points || [];
      if (!pts.length) return;
      const dirAt = (i) => {
        const nb = pts[i === 0 ? 1 : pts.length - 2];
        if (!nb) return null;
        const dx = pts[i].x - nb.x;
        const dy = pts[i].y - nb.y;
        const dz = pts[i].z - nb.z;
        const l = Math.hypot(dx, dy, dz) || 1;
        return { x: dx / l, y: dy / l, z: dz / l };
      };
      // v123 — 배관 색(color)도 함께 넘긴다 — 자동 잇기로 새 배관을 만들 때 색을 이어받는다.
      take(pts[0], `${p.name} 시작`, p.bore, { axis: dirAt(0), color: p.color || null, pipeId: p.id });
      take(pts[pts.length - 1], `${p.name} 끝`, p.bore, { axis: dirAt(pts.length - 1), color: p.color || null, pipeId: p.id });
    });
    return best;
  }

  // 커서 자리에서 배관이 나가야 하는 방향 — 그 점에 붙은 접속면의 바깥 법선,
  // 없으면 지금 그리기 방향(조이스틱·명령)을 쓴다 (v114).
  // v153 — toward(대상 점)를 주면 그 점에 몰린 접속 방향들 중 **대상 쪽을 가장 잘 향하는 방향**을 고른다.
  //  (배관 끝에 밸브가 맞물려 있으면 배관 끝 방향·밸브 면 법선이 같은 점에 모인다 — 사진 34874.
  //   대상이 배관 연장선 위에 있으면 수직인 밸브 면 법선이 아니라 배관 끝 방향을 써야 직선 후보가 나온다.)
  outDirAtCursor(p, toward) {
    const near = 0.03;
    const cands = [];
    const dist = (q) => Math.hypot(q.x - p.x, q.y - p.y, q.z - p.z);
    this.state.equipment.forEach((e) => {
      equipPorts(e).forEach((n) => {
        const d = dist(n.tip);
        if (d <= near && n.axis) cands.push({ d, ax: n.axis });
      });
      equipConnectFaces(e).forEach((n) => {
        const d = dist(n.tip);
        if (d <= near && n.axis) cands.push({ d, ax: n.axis });
      });
    });
    this.state.pipes.forEach((pl) => {
      const pts = pl.points || [];
      if (pts.length < 2) return;
      [0, pts.length - 1].forEach((i) => {
        const d = dist(pts[i]);
        if (d > near) return;
        const nb = pts[i === 0 ? 1 : pts.length - 2];
        const dx = pts[i].x - nb.x;
        const dy = pts[i].y - nb.y;
        const dz = pts[i].z - nb.z;
        const l = Math.hypot(dx, dy, dz) || 1;
        cands.push({ d, ax: { x: dx / l, y: dy / l, z: dz / l } });
      });
    });
    if (cands.length) {
      let best = cands[0];
      if (toward) {
        const tx = toward.x - p.x, ty = toward.y - p.y, tz = toward.z - p.z;
        const tl = Math.hypot(tx, ty, tz) || 1;
        let bestScore = -Infinity;
        cands.forEach((c) => {
          const dot = (c.ax.x * tx + c.ax.y * ty + c.ax.z * tz) / tl;
          const score = dot - c.d * 2;
          if (score > bestScore) { bestScore = score; best = c; }
        });
      } else {
        cands.forEach((c) => { if (c.d < best.d) best = c; });
      }
      if (best && best.ax) return { x: best.ax.x, y: best.ax.y, z: best.ax.z };
    }
    if (this.lastDirV) return { ...this.lastDirV };
    const ax = this.cmdAxis || 'x';
    const sg = this.cmdSign || 1;
    return { x: ax === 'x' ? sg : 0, y: ax === 'y' ? sg : 0, z: ax === 'z' ? sg : 0 };
  }

  // ── 🔗 잇기 정석 경로 (v114) ──────────────────────────────────────────────
  // 사용자 제보 `#43059`·`#43080`·`#43096`:
  //  "자동연결하면 이렇게 그려주네 직선만 가능한거야?" · "잇기할때 엘보가 들어가는건 당연한거고
  //   이어준 길을 봐봐 누가봐도 저 길이 잘못되지 않았어?"
  //  · 예전 orthoPath는 **X → Z → Y 고정 순서**로만 꺾어, 배관이 옆으로 삐져나갔다 돌아오는
  //    꼬임 경로가 나왔고, 꺾임마다 엘보도 안 들어가 직관만 뾰족하게 꺾였다.
  //  · 이제는 ① 시작 접속구의 **나가는 방향**(fromDir)으로 먼저 빠져나가고
  //    ② 남은 두 축의 순서를 모두 시도해 ③ 도착 접속구의 **들어오는 방향**(toDir)과
  //    가장 잘 맞물리고 꺾임이 적은 길을 고른다. 후보는 '🔀 다른 길'로 돌려 볼 수 있다.
  //  · 모든 꺾임에 엘보(90°·45°)를 세우고 직관을 엘보 면만큼 비운다(pathElbows).
  linkRoutes(from, to, opts) {
    const o = opts || {};
    const bore = BORES[o.bore] ? o.bore : this.cmdBore;
    const stub = Math.max(0.03, elbowDims('elbow', bore).face);    // 엘보 하나가 앉을 최소 길이
    const eps = 0.02;
    const A = { x: r3(from.x), y: Math.max(0, r3(from.y)), z: r3(from.z) };
    const B = { x: r3(to.x), y: Math.max(0, r3(to.y)), z: r3(to.z) };
    const axisOf = (v) => {
      if (!v) return null;
      const a = [Math.abs(v.x || 0), Math.abs(v.y || 0), Math.abs(v.z || 0)];
      const m = Math.max(a[0], a[1], a[2]);
      if (m < 0.98) return null;
      const i = a.indexOf(m);
      const s = [v.x || 0, v.y || 0, v.z || 0][i] >= 0 ? 1 : -1;
      return { ax: ['x', 'y', 'z'][i], sg: s };
    };
    const startA = axisOf(o.fromDir);
    const endA = axisOf(o.toDir);
    const out = [];
    const seen = new Set();
    // v123 — 이번 잇기에서 피해야 할 기존 배관·장비 목록 (새 배관 외경 + 여유 50mm 로 부풀린 상자·선분)
    const obstacles = this.linkObstacles(bore);
    const axisVec = (mv) => ({
      x: mv.axis === 'x' ? mv.sg : 0, y: mv.axis === 'y' ? mv.sg : 0, z: mv.axis === 'z' ? mv.sg : 0,
    });
    const dot = (u, v) => u.x * ((v && v.x) || 0) + u.y * ((v && v.y) || 0) + u.z * ((v && v.z) || 0);
    const unitOf = (p, q) => {
      const dx = q.x - p.x;
      const dy = q.y - p.y;
      const dz = q.z - p.z;
      const l = Math.hypot(dx, dy, dz) || 1;
      return { x: dx / l, y: dy / l, z: dz / l };
    };
    // v116 — 도착 접속구에 방향이 있는 경우(티 분기구·엘보·노즐·플랜지·배관 끝)는 **마지막 진입
    //  구간이 반드시 그 방향(endA = o.toDir)으로** 들어가야 한다. 사용자 제보(2026-12-14 22:22 캡처
    //  + "길은 잘 찾고 좋은데 연결 못하네"): 티 분기구(+Y)와 **같은 높이**의 수평 배관 끝을 이으면
    //  |B.y - A.y| < eps 라 Y 이동 후보가 아예 만들어지지 않아, 수평으로 직진해 분기구 **옆면**에
    //  겹쳐 박혔다. 포트 바깥쪽(−endA)으로 진입 여유만큼 떨어진 사전 진입점 B_pre 를 두고
    //  B_pre → B 를 정확히 endA 로 들어가는 후보를 함께 만든다.
    //  · 여유는 엘보 두 개가 겹치지 않을 길이(face × 2.2, 최소 12cm) — 두 엘보가 앉을 자리를 남긴다.
    const endVec = endA ? { x: endA.ax === 'x' ? endA.sg : 0, y: endA.ax === 'y' ? endA.sg : 0, z: endA.ax === 'z' ? endA.sg : 0 } : null;
    // v133 — 정면 진입 여유(엘보 하나가 앉을 만큼 + 약간의 직관). 예전 2.2×face(100A 335mm)는 필요할 때도
    //  183mm 짜리 우회를 만들어 „정면으로 바로 꺾어 들어가는 1~2엘보 길”을 밀어냈다(`47077`·`47082`).
    const entryLen = Math.max(stub * 1.5, 0.08);
    const Bpre = endA ? {
      x: r3(B.x - endVec.x * entryLen),
      y: r3(B.y - endVec.y * entryLen),
      z: r3(B.z - endVec.z * entryLen),
    } : null;
    // 사전 진입점이 바닥(y < 0) 아래로 내려가야 하는 경우(아래를 향한 포트로 아래에서 올라가기)는
    //  만들지 않는다 — 바닥을 뚫는 경로가 된다.
    const preOk = !!(Bpre && Bpre.y >= -1e-6);
    const pushRoute = (moves, bias, info) => {
      const pre = !!(info && info.pre);
      // v135 — 미세 오차 흡수(직선) 후보는 좌표 오차를 그대로 안고 한 줄로 이으므로,
      //  방향 판정(al)·점수를 정면 진입과 똑같이 대해 준다(absorbed 표시).
      const absorb = !!(info && info.absorb);
      // v149 — 직선 1순위 후보([A, B] 0엘보). 방향이 cos ≥ 0.85 안이면 정면 진입과 똑같이 대해 준다.
      const straight = !!(info && info.straight);
      let pts;
      if (info && Array.isArray(info.rawPts) && info.rawPts.length >= 2) {
        pts = info.rawPts.map((q) => ({ ...q }));
      } else {
      pts = [{ ...A }];
      let cur = { ...A };
      moves.forEach((mv) => {
        if (!(Math.abs(mv.len) > 1e-4)) return;
        const nx = { ...cur };
        // v115 — 예전에는 x·z 까지 Math.max(0, ...) 로 0에 붙었다. 음수 좌표(−X·−Z)에 있는
        //  배관을 이으면 중간 점이 전부 원점(0,0)으로 끌려가 점선이 화면 가운데 축 삼각대까지
        //  날아가며 삼각형을 그렸다(사용자 #43287 "이게 뭐야?" · #43308 "다른길 눌러도 이러네").
        //  이제 **바닥(y)만** 0 아래로 내려가지 않게 하고 x·z 는 음수를 그대로 쓴다.
        const raw = nx[mv.axis] + mv.sg * Math.abs(mv.len);
        nx[mv.axis] = r3(mv.axis === 'y' ? Math.max(0, raw) : raw);
        if (Math.hypot(nx.x - cur.x, nx.y - cur.y, nx.z - cur.z) < 1e-4) return;
        cur = nx;
        pts.push({ ...cur });
      });
      const last = pts[pts.length - 1];
      if (Math.hypot(last.x - B.x, last.y - B.y, last.z - B.z) > 0.002) pts.push({ ...B });
      }
      if (pts.length < 2) return;
      // v116 — 같은 방향으로 이어지는 중간 점은 하나로 합친다. 진입 여유 구간이 앞 이동과 같은
      //  축·방향이면 꺾임 없는 점이 남아 배관이 두 토막 나고 엘보 판정이 흔들린다.
      const P = [pts[0]];
      for (let i = 1; i < pts.length - 1; i += 1) {
        const u = unitOf(pts[i - 1], pts[i]);
        const w = unitOf(pts[i], pts[i + 1]);
        if (u.x * w.x + u.y * w.y + u.z * w.z > 0.9999) continue;
        P.push(pts[i]);
      }
      P.push(pts[pts.length - 1]);
      if (P.length < 2) return;
      // 같은 축으로 되돌아가는(180°) 후보는 버린다 — 배관이 제 몸통을 덮어 그리는 길이다.
      for (let i = 1; i < P.length - 1; i += 1) {
        const u = unitOf(P[i - 1], P[i]);
        const w = unitOf(P[i], P[i + 1]);
        if (u.x * w.x + u.y * w.y + u.z * w.z < -0.9) return;
      }
      const key = P.map((p) => `${p.x.toFixed(3)},${p.y.toFixed(3)},${p.z.toFixed(3)}`).join('|');
      const prev = out.find((c) => c.key === key);
      if (prev) {
        // v153 — 같은 경로([A, B] 한 줄)가 순수 L·U자 후보로 먼저 만들어져 있어도,
        //  이번이 직선 후보(straight)면 직선으로 다시 채운다(직선 보너스 · 접속부 제외 · 상시 유지).
        if (!(info && info.straight) || prev.straight) return;
        const at = out.indexOf(prev);
        if (at >= 0) out.splice(at, 1);
      }
      seen.add(key);
      const pe = this.pathElbows(P, bore, (info && info.anyBend) ? { anyBend: true } : null);
      // v133 — 구간 길이가 양끝 엘보 face 합보다 짧으면 엘보 두 개가 겹쳐 박힌다(짧은 오프셋 구간, `47088`).
      //  그런 구간 수(legBad)를 세어 점수·순위에서 뒤로 밀고, 깨끗한 우회 후보가 있으면 그쪽을 고른다.
      const bendFace = new Map();
      (pe.elbows || []).forEach((eb) => {
        bendFace.set(`${eb.at.x.toFixed(3)},${eb.at.y.toFixed(3)},${eb.at.z.toFixed(3)}`, eb.face || stub);
      });
      const faceAt = (q) => bendFace.get(`${q.x.toFixed(3)},${q.y.toFixed(3)},${q.z.toFixed(3)}`) || 0;
      let legBad = pe.skipped || 0;
      let lastSeg = 0;
      for (let i = 1; i < P.length; i += 1) {
        const L = Math.hypot(P[i].x - P[i - 1].x, P[i].y - P[i - 1].y, P[i].z - P[i - 1].z);
        if (i === P.length - 1) lastSeg = L;
        const need = faceAt(P[i - 1]) + faceAt(P[i]);
        if (need > 0 && L < need - 0.001) legBad += 1;
      }
      let len = 0;
      for (let i = 1; i < P.length; i += 1) {
        len += Math.hypot(P[i].x - P[i - 1].x, P[i].y - P[i - 1].y, P[i].z - P[i - 1].z);
      }
      // 점수 — 도착 방향이 대상 면 법선과 같은 쪽일수록, 꺾임이 적을수록, 짧을수록 좋다.
      // v123 — 기존 배관·장비를 관통하는지도 잰다
      // v124 — 직관 구간(pe.runs)뿐 아니라 **경로 전체(P)** 를 재 꺾이는 엘보 모서리까지 본다
      const col = this.routeCollision(pe.runs, bore, A, B, obstacles, { points: P, straight });
      let score = 0;
      const dirv = unitOf(P[P.length - 2], P[P.length - 1]);
      let al = null;
      if (endA) {
        // v116 — 마지막 진입 구간이 접속구 방향(endA)과 **정확히 같아야** 한다. 옆면·등 뒤로
        //  꽂히는 길(수직·반대)은 크게 깎아, 정면 진입 후보가 항상 1순위가 되게 한다.
        //  v149 — 직선(straight) 후보는 al = 1 로 두어 정면 진입과 같은 급으로 평가한다.
        al = (absorb || straight) ? 1 : dot(dirv, o.toDir);
        score += (absorb || straight) ? 5 : (al > 0.999 ? 5 : (al < -0.999 ? -20 : -8));
        // 진입 구간이 엘보 하나 앉을 길이도 안 되면(20mm 진입 등) 방향만 맞는 척하는 길이다 —
        //  위로 올라갔다가 내려오는 정식 진입(B_pre 경유)을 고르게 한다.
        if (!absorb && !straight && al > 0.999 && lastSeg < stub - 1e-6) score -= 6;
      } else if (o.toDir) {
        // v148 — 대각(비스듬한) 방향으로 들어가는 후보도 정면 진입과 같은 기준으로 점수를 준다:
        //  마지막 구간이 toDir 과 정확히 같으면 크게 가점 → ranked() 의 정면 진입 후보로 잡힌다.
        al = straight ? 1 : dot(dirv, o.toDir);
        score += straight ? 5 : (al > 0.999 ? 5 : (al < -0.999 ? -20 : -8));
        if (!straight && al > 0.999 && lastSeg < stub - 1e-6) score -= 6;
      }
      // v133 — 엘보가 겹치는 짧은 구간이 있는 후보는 크게 깎는다(깨끗한 후보가 우선).
      if (legBad) score -= 18 * legBad;
      if (moves.length) {
        // 시작 포트가 열린 쪽으로 먼저 나가는 길을 우선한다 — 단, 그 축으로 **대상 쪽으로
        //  실제 나아갈 때만**. 차이가 없는 축으로 짧게 나갔다 되돌아오는 꼬불이를 막는다(v115).
        const mv0 = moves[0];
        if (startA) {
          const dAx = B[mv0.axis] - A[mv0.axis];
          const progresses = Math.abs(dAx) > eps && Math.sign(dAx) === mv0.sg;
          if (progresses) score += 2 * dot(axisVec(mv0), o.fromDir);
        }
      }
      score -= 0.35 * pe.elbows.length;
      score -= 0.02 * len;        // 방향·꺾임이 같으면 짧은 길 — 불필요하게 돌아가지 않게
      if (bias) score += bias;
      // v149 — 방향을 맞춘 엘보→티처럼 직선 [A, B] 0엘보 후보는 꺾이는 우회보다 항상 먼저(1순위).
      if (straight) score += 0.9;
      // 겹치는 장애물이 있으면 크게 깎는다 — 충돌 없는 후보가 점수와 무관하게 앞에 온다.
      if (col.count) score -= 45 * col.count + 6 * col.overlap;
      out.push({
        points: P, runs: pe.runs, elbows: pe.elbows, len, score, al, pre, lastSeg, legBad, key,
        colCount: col.count, colOverlap: col.overlap, colHits: col.hits,
        absorbed: absorb, jog45: !!(info && info.jog45), straight,
      });
    };
    // 대상 T 까지의 직교 후보를 만든다.
    //  · T = B (도착 접속구 그 자리) — 예전 그대로의 L·U자 후보
    //  · T = B_pre (포트 바깥쪽 진입점) + tail(정확히 endA 로 B 까지) — 정면 진입 후보 (v116)
    const all = ['x', 'y', 'z'];
    const ORDERS = [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]];
    const emit = (T, tail) => {
      // ① 첫 이동 — 시작 접속구가 열린 방향으로 빠져나간다(대상이 그 축 위에 있으면 끝까지).
      const dT = { x: T.x - A.x, y: T.y - A.y, z: T.z - A.z };
      const first = startA ? {
        axis: startA.ax,
        sg: startA.sg,
        len: (Math.sign(dT[startA.ax]) === startA.sg && Math.abs(dT[startA.ax]) > eps)
          ? Math.abs(dT[startA.ax]) : stub,
      } : null;
      // ② 남은 축들 — 순서를 모두 시도한다.
      const rest = all.filter((a) => !first || a !== first.axis);
      const perms = rest.length === 2 ? [[rest[0], rest[1]], [rest[1], rest[0]]]
        : [[rest[0], rest[1], rest[2]], [rest[0], rest[2], rest[1]], [rest[1], rest[0], rest[2]],
          [rest[1], rest[2], rest[0]], [rest[2], rest[0], rest[1]], [rest[2], rest[1], rest[0]]];
      perms.forEach((order) => {
        const moves = [];
        const cur = { ...A };
        if (first) {
          moves.push(first);
          cur[first.axis] = r3(cur[first.axis] + first.sg * first.len);
        }
        order.forEach((ax) => {
          const rem = T[ax] - cur[ax];
          if (Math.abs(rem) < eps) return;
          moves.push({ axis: ax, sg: Math.sign(rem), len: Math.abs(rem) });
          cur[ax] = T[ax];
        });
        // 첫 이동이 대상 반대쪽으로 나간 경우(시작 포트가 대상을 등지고 있어 어쩔 수 없이
        // 빠져나간 경우) — 남은 그 축 차이를 마지막에 되돌아와 맞춘다. 이게 빠지면 마지막
        // 점 보정이 **비스듬한 구간**을 만들어 배관이 엇나간다.
        if (first) {
          const rem = T[first.axis] - cur[first.axis];
          if (Math.abs(rem) >= eps) {
            moves.push({ axis: first.axis, sg: Math.sign(rem), len: Math.abs(rem) });
            cur[first.axis] = T[first.axis];
          }
        }
        if (tail) moves.push(tail);
        pushRoute(moves, 0, { pre: !!tail });
      });
      // ③ 포트 방향을 강제하지 않는 **직관적인 L·U자** — 실제로 차이가 있는 축만 움직인다.
      //  (차이가 없는 축으로 짧게 나갔다 오는 꼬불이 없이 두 점 사이를 바로 잇는다)
      ORDERS.forEach((idx) => {
        const moves = [];
        const cur = { ...A };
        idx.forEach((i) => {
          const ax = all[i];
          const rem = T[ax] - cur[ax];
          if (Math.abs(rem) < eps) return;
          moves.push({ axis: ax, sg: Math.sign(rem), len: Math.abs(rem) });
          cur[ax] = T[ax];
        });
        if (!moves.length && !tail) return;
        if (tail) moves.push(tail);
        pushRoute(moves, 0, { pre: !!tail });
      });
    };
    emit(B, null);
    // ④ 정면 진입 — 사전 진입점 B_pre 를 거쳐 B_pre → B 를 정확히 endA 방향으로 들어간다 (v116).
    if (preOk) emit(Bpre, { axis: endA.ax, sg: endA.sg, len: entryLen });
    // ⑤ v135 — 미세 오차 흡수(직선 · 45° 오프셋).
    //  사용자 제보 `#47407`(사진 34670, 150A 펌프 2라인) — 왼쪽 엘보 출구에서 오른쪽 티 분기구로
    //  잇는데 두 접속구가 서로 마주 보며 0.9m 떨어져 있고 좌표만 몇 cm 어긋나 있었다.
    //  · 그 몇 cm 를 축에 맞추려면 2~3엘보 짧은 꺾임이 필요한데, 구간 길이가 엘보 face(150A 229mm)
    //    보다 짧아 legBad 2가 되고, legBad 1인 padLv(55cm) 바깥 ㄷ자 우회(엘보 4개 · 2.0m)에 밀렸다.
    //  · 이제 ① 어긋남이 작으면(각도 ≤ 6° · 수직 어긋남 ≤ absorbTol) 그 오차를 안고 한 줄 직관
    //    (엘보 0개)으로 잇는 후보를 더한다. ② 그보다 크면 45° 엘보 2개 + 대각관으로 비키는
    //    짧은 오프셋 후보(45°)를 더한다 — 55cm ㄷ자 우회는 정말 필요할 때만 남는다.
    if (startA && endA) {
      const fv = axisVec({ axis: startA.ax, sg: startA.sg });
      const tv = axisVec({ axis: endA.ax, sg: endA.sg });
      const facing = dot(fv, tv) > 0.999;              // 두 접속구가 서로 마주 봄(평행·같은 진입 방향)
      const dv0 = unitOf(A, B);
      const dist0 = Math.hypot(B.x - A.x, B.y - A.y, B.z - A.z);
      if (facing && dist0 > 2 * stub) {
        const cosF = dot(dv0, fv);
        const cosT = dot(dv0, tv);
        const cosTol = Math.cos(12 * Math.PI / 180);   // 12° — 이 안이면 "직선"으로 봐도 되는 미세 오차
        const absorbTol = Math.min(0.18, Math.max(0.06, stub * 0.75));  // 150A 0.171m · 100A 0.114m · 50A 0.06m
        const latF = dist0 * Math.sqrt(Math.max(0, 1 - cosF * cosF));
        const latT = dist0 * Math.sqrt(Math.max(0, 1 - cosT * cosT));
        if (cosF >= cosTol && cosT >= cosTol && latF <= absorbTol && latT <= absorbTol) {
          // ① 미세 오차 흡수 직선 — A→B 한 줄(엘보 0개)
          pushRoute([], 0.3, { absorb: true });
        } else {
          // ② 45° 오프셋 — 축 방향(Δu)과 옆 방향(p)으로 나눠 45° 엘보 2개로 비킨다.
          const f45 = elbowDims('elbow45', bore).face;
          const au = (B.x - A.x) * fv.x + (B.y - A.y) * fv.y + (B.z - A.z) * fv.z;
          const wx = (B.x - A.x) - fv.x * au, wy = (B.y - A.y) - fv.y * au, wz = (B.z - A.z) - fv.z * au;
          const p = Math.hypot(wx, wy, wz);
          const Ld = p * Math.SQRT2;                      // 45° 대각관 길이(옆 이동 p)
          const room = au - p;                            // 대각관이 축 방향으로 먹는 p 를 뺀 나머지
          if (p > 1e-3 && Ld >= 2 * f45 - 1e-4 && room >= 2 * f45 + 0.02) {
            const vx = wx / p, vy = wy / p, vz = wz / p;
            const c45 = Math.SQRT1_2;
            const dg = { x: fv.x * c45 + vx * c45, y: fv.y * c45 + vy * c45, z: fv.z * c45 + vz * c45 };
            const a0 = Math.max(f45 + 0.005, room * 0.5);
            const P1 = { x: r3(A.x + fv.x * a0), y: r3(A.y + fv.y * a0), z: r3(A.z + fv.z * a0) };
            const P2 = { x: r3(P1.x + dg.x * Ld), y: r3(P1.y + dg.y * Ld), z: r3(P1.z + dg.z * Ld) };
            const agar = room - a0;
            if (P1.y >= -1e-6 && P2.y >= -1e-6 && agar >= f45 - 1e-4) {
              pushRoute([], -0.05, { rawPts: [A, P1, P2, B], jog45: true });
            }
          }
        }
      }
    }
    // ⑥ v148 — 비스듬한(대각선) 각도 연결.
    //  사용자 제보(사진 34843): 대각선 에코라인 배관 위 티 분기·대각선 엘보 끝을 🔗 연결하려는데
    //  axisOf() 가 직교 축(X/Y/Z, m>=0.98)만 정면 진입으로 쳐서, 대각선 방향을 무시한 직교 L·U자 길만 생겼다.
    //  · fromDir(출발 방향) 또는 toDir(도착 진입 방향)이 직교 축이 아니면, 그 실제 방향으로
    //    나가고 들어오는 후보를 더한다 — 일직선이면 0엘보 직관, 꺾이면 꺾임점에 회전 엘보(임의 각도).
    const dirUnit = (v) => {
      if (!v) return null;
      const l = Math.hypot(v.x || 0, v.y || 0, v.z || 0);
      if (!(l > 1e-6)) return null;
      return { x: (v.x || 0) / l, y: (v.y || 0) / l, z: (v.z || 0) / l };
    };
    const fd = dirUnit(o.fromDir);
    const td = dirUnit(o.toDir);
    const diagFrom = !!fd && !startA;
    const diagTo = !!td && !endA;
    // 출발·도착 방향 — 대각이면 그 벡터, 직교 축이면 축 벡터(두 방향이 섞인 경우까지 함께 처리)
    const exDir = fd || (startA ? axisVec(startA) : null);
    const arDir = td || (endA ? axisVec(endA) : null);
    // ① 직선 1순위 (v148 엄격 일직선 · v149 완화 일직선).
    //  사용자 지시(사진 34851): "각도를 맞추면 이렇게 꺽어서 연결되는게 아니라 직선으로 가서 연결되야해".
    //  · 🎯 이쪽 보게 돌리기로 엘보 출구를 티 분기 쪽에 맞추면 fromDir·toDir 은 다 같은 수평 대각 방향인데,
    //    높이차 때문에 A→B 가 살짝 경사(cos 0.85~0.998)라 엘보 0개 직선이 아니라 2엘보 우회가 뽑혔다.
    //  · 이제 나가는 방향·들어오는 방향과 A→B 가 양쪽 다 cos ≥ 0.85(약 32° 이내)이고 수평 투영 방향이
    //    일치(cos ≥ 0.99)하면, 높이차(경사)가 있어도 꺾지 않고 [A, B] 직관 하나를 1순위 후보로 낸다.
    {
      const dvAB = { x: B.x - A.x, y: B.y - A.y, z: B.z - A.z };
      const dAB = Math.hypot(dvAB.x, dvAB.y, dvAB.z);
      if (dAB > 0.02 && (exDir || arDir)) {
        const uAB = { x: dvAB.x / dAB, y: dvAB.y / dAB, z: dvAB.z / dAB };
        const cF = exDir ? dot(uAB, exDir) : 1;
        const cT = arDir ? dot(uAB, arDir) : 1;
        const strict = cF > 0.998 && cT > 0.998;
        const hUnit = (v) => {
          if (!v) return null;
          const l = Math.hypot(v.x || 0, v.z || 0);
          return l > 1e-6 ? { x: v.x / l, z: v.z / l } : null;
        };
        const hAB = hUnit(uAB), hF = hUnit(exDir), hT = hUnit(arDir);
        const hDot = (p, q) => ((p && q) ? p.x * q.x + p.z * q.z : 1);
        const hOk = !!(hAB && (!hF || hDot(hAB, hF) >= 0.99) && (!hT || hDot(hAB, hT) >= 0.99));
        const loose = !strict && cF >= 0.85 && cT >= 0.85 && hOk;
        if (strict) pushRoute([], 0.45, { absorb: true, rawPts: [{ ...A }, { ...B }], anyBend: true, straight: true });
        else if (loose) pushRoute([], 0.55, { absorb: true, rawPts: [{ ...A }, { ...B }], anyBend: true, straight: true });
      }
    }
    if (diagFrom || diagTo) {
      // ② 한 번 꺾임 — A 에서 exDir 로 뻗는 직선과 B 로 arDir 로 들어오는 직선이 만나는 점 C
      //    (A→C 는 exDir, C→B 는 arDir) — 각도가 45°·90°면 표준 엘보, 아니면 임의 각도 회전 엘보.
      if (exDir && arDir) {
        const w0 = { x: A.x - B.x, y: A.y - B.y, z: A.z - B.z };
        const bd = dot(exDir, arDir);
        const denom = 1 - bd * bd;
        if (denom > 1e-4) {
          const d0 = dot(exDir, w0);
          const e0 = dot(arDir, w0);
          const sP = (bd * e0 - d0) / denom;
          const uP = (bd * d0 - e0) / denom;
          if (sP > 0.005 && uP > 0.005) {
            const C = { x: r3(A.x + exDir.x * sP), y: Math.max(0, r3(A.y + exDir.y * sP)), z: r3(A.z + exDir.z * sP) };
            const mis = Math.hypot((B.x - arDir.x * uP) - C.x, (B.y - arDir.y * uP) - C.y, (B.z - arDir.z * uP) - C.z);
            const l1 = Math.hypot(C.x - A.x, C.y - A.y, C.z - A.z);
            const l2 = Math.hypot(B.x - C.x, B.y - C.y, B.z - C.z);
            if (mis < 0.003 && l1 > 0.01 && l2 > 0.01) {
              pushRoute([], 0.35, { rawPts: [{ ...A }, C, { ...B }], anyBend: true });
            }
          }
        }
      }
      // ③ 두 번 꺾임(스텁) — A 에서 exDir 로 sA 만큼 나온 뒤 B - arDir·sB 로 곧장, 그 다음 arDir 로 들어간다.
      //    두 직선이 서로 엇갈리는(꼬인) 3D 대각에서도 항상 길이 생긴다 — 꺾임마다 임의 각도 엘보.
      const stubD = Math.max(stub * 1.5, 0.12);
      const emitStub = (sA, sB, bias) => {
        const pts = [{ ...A }];
        if (exDir) pts.push({ x: r3(A.x + exDir.x * sA), y: Math.max(0, r3(A.y + exDir.y * sA)), z: r3(A.z + exDir.z * sA) });
        if (arDir) pts.push({ x: r3(B.x - arDir.x * sB), y: Math.max(0, r3(B.y - arDir.y * sB)), z: r3(B.z - arDir.z * sB) });
        pts.push({ ...B });
        const clean = [pts[0]];
        for (let i = 1; i < pts.length; i += 1) {
          const q = pts[i];
          const p0 = clean[clean.length - 1];
          if (Math.hypot(q.x - p0.x, q.y - p0.y, q.z - p0.z) > 0.004) clean.push(q);
        }
        if (clean.length >= 2) pushRoute([], bias, { rawPts: clean, anyBend: true });
      };
      emitStub(stubD, stubD, 0.05);
      emitStub(stubD * 2.5, stubD * 2.5, -0.02);
    }
    // v123 — 장애물 우회 후보(직교 U자·계단 경로)를 만들고, 충돌 없는 후보를 먼저 고른다.
    const cmpCand = (p, q) => {
      // v153 — 직선 [A, B](충돌 없음)는 ㄷ자 우회로보다 항상 먼저(1순위).
      const sp = (p.straight && !p.colCount) ? 0 : 1;
      const sq = (q.straight && !q.colCount) ? 0 : 1;
      if (sp !== sq) return sp - sq;
      const cp = p.colCount ? 1 : 0, cq = q.colCount ? 1 : 0;
      if (cp !== cq) return cp - cq;                         // 충돌 없는 길이 항상 먼저
      if (cp) {
        // 모두 걸렸으면 충돌 횟수 → 겹침 길이가 작은 길
        if (p.colCount !== q.colCount) return p.colCount - q.colCount;
        if (Math.abs(p.colOverlap - q.colOverlap) > 1e-3) return p.colOverlap - q.colOverlap;
      }
      // v133 — 엘보가 겹쳐 박히는 짧은 구간(legBad)이 적은 길을 먼저
      if ((p.legBad || 0) !== (q.legBad || 0)) return (p.legBad || 0) - (q.legBad || 0);
      return q.score - p.score || p.len - q.len;
    };
    // v133 — B_pre 우회(꺾임 2개+) 없이 이미 배관에서 곧게 나와 정면 축으로 바로 들어가는
    //  깔끔한 1~2엘보 길. 이런 길이 있으면 불필요한 183mm 우회보다 항상 먼저 고른다(`47077`·`47082`).
    const isCleanDirect = (c) => !!c && !c.pre && c.al !== null && c.al > 0.999
      && c.lastSeg >= stub * 0.8 && !c.legBad && !(c.colCount > 0) && (c.elbows || []).length <= 2;
    // 정면 진입 후보가 하나라도 있으면 그것만 남긴다 — 옆면으로 꽂히는 길을 '🔀 다른 길'로
    //  골라 다시 같은 문제를 만드는 일을 막는다 (정면 진입이 아예 불가능한 형상이면 그대로 둔다).
    const hasToDir = !!(endA || (o.toDir && Math.hypot(o.toDir.x || 0, o.toDir.y || 0, o.toDir.z || 0) > 1e-6));
    const ranked = () => {
      const aligned = hasToDir ? out.filter((c) => c.al !== null && c.al > 0.99) : [];
      const pool = aligned.length ? aligned : out;
      pool.sort((p, q) => {
        const cpp = isCleanDirect(p) ? 0 : 1, cqq = isCleanDirect(q) ? 0 : 1;
        if (cpp !== cqq) return cpp - cqq;
        return cmpCand(p, q);
      });
      return pool;
    };
    // 우회 평면(±X·±Y·±Z)을 지나며 목표 T(B 또는 B_pre)로 돌아오는 직교 후보.
    const emitVia = (viaAx, L, T, tail, bias) => {
      const base = [];
      let cur = { ...A };
      const add = (arr, ax, sg, len) => {
        if (!(len > 1e-4)) return;
        arr.push({ axis: ax, sg, len });
        cur = { ...cur, [ax]: r3(cur[ax] + sg * len) };
      };
      if (startA) {
        // 시작 접속구가 열린 쪽으로 빠져나간다 — 우회 축과 같은 축이면 곧바로 우회 평면까지.
        if (startA.ax === viaAx && Math.sign(L - A[viaAx]) === startA.sg && Math.abs(L - A[viaAx]) > eps) {
          add(base, viaAx, startA.sg, Math.abs(L - A[viaAx]));
        } else {
          add(base, startA.ax, startA.sg, stub);
        }
      }
      const remVia = L - cur[viaAx];
      add(base, viaAx, Math.sign(remVia) || 1, Math.abs(remVia));
      const others = all.filter((a) => a !== viaAx);
      [[others[0], others[1]], [others[1], others[0]]].forEach(([o1, o2]) => {
        const movesTo = (seq) => {
          const mv = base.slice();
          let c = { ...cur };
          const step = (ax) => {
            const rem = T[ax] - c[ax];
            if (Math.abs(rem) < eps) return;
            mv.push({ axis: ax, sg: Math.sign(rem), len: Math.abs(rem) });
            c = { ...c, [ax]: T[ax] };
          };
          seq.forEach(step);
          return mv;
        };
        // ① 두 축을 모두 맞춘 뒤 우회 축으로 복귀 (깔끔한 U자)
        const a = movesTo([o1, o2, viaAx]);
        if (tail) a.push({ ...tail });
        pushRoute(a, bias, { pre: !!tail });
        // ② 한 축만 맞추고 먼저 복귀한 뒤 나머지 축 (계단형 우회)
        const b = movesTo([o1, viaAx, o2]);
        if (tail) b.push({ ...tail });
        pushRoute(b, bias, { pre: !!tail });
      });
    };
    // v124 — 우회를 3차까지 돌린다. 엘보 모서리까지 재면 1차 우회(가장 얕은 높이)가 다시
    //  다른 배관·엘보에 걸리는 일이 생기므로, 걸린 장애물이 나올 때마다 그 상자 밖 높이·방향을
    //  더 넓게 탐색해 **모든 장애물을 피하는 길**이 나오게 한다.
    const triedLevels = new Set();
    // v124 — 두 단 우회. 메인 배관 **위를 또 다른 배관이 덮고 있으면** 한 축만 비켜서는
    //  (높이만 올라가는) 길이 윗 배관에 걸린다. 걸린 장애물들의 y 윗면·x·z 옆면을 짝지어
    //  "옆으로 비켜 → 위로 올라 → 건너간다" 식의 두 단 우회로도 만든다.
    const emitLadder = (ax1, L1, ax2, L2, T, tail, bias) => {
      const base = [];
      let cur = { ...A };
      const add = (ax, sg, len) => {
        if (!(len > 1e-4)) return;
        base.push({ axis: ax, sg, len });
        cur = { ...cur, [ax]: r3(cur[ax] + sg * len) };
      };
      if (startA) add(startA.ax, startA.sg, stub);
      [[ax1, L1], [ax2, L2]].forEach(([ax, L]) => {
        const rem = L - cur[ax];
        if (Math.abs(rem) > 1e-4) add(ax, Math.sign(rem), Math.abs(rem));
      });
      const ax3 = all.filter((q) => q !== ax1 && q !== ax2)[0];
      const orders = [[ax1, ax2, ax3], [ax2, ax1, ax3], [ax1, ax3, ax2], [ax2, ax3, ax1]];
      orders.forEach((seq) => {
        const mv = base.slice();
        let c = { ...cur };
        seq.forEach((ax) => {
          const rem = T[ax] - c[ax];
          if (Math.abs(rem) < eps) return;
          mv.push({ axis: ax, sg: Math.sign(rem), len: Math.abs(rem) });
          c = { ...c, [ax]: T[ax] };
        });
        if (tail) mv.push({ ...tail });
        pushRoute(mv, bias, { pre: !!tail });
      });
    };
    for (let round = 0; round < 3; round += 1) {
      const pool0 = ranked();
      const top = pool0[0];
      if (!top) break;
      // 아직 충돌이 남은 후보들의 장애물을 모은다. 1순위가 이미 뚫려 있어도 **다른 후보가 걸린
      //  장애물**의 우회 높이·방향을 한 번 더 넓게 본다 — 그러면 짧고 깔끔한 우회로가 뒤늦게
      //  나와도 후보에 올라 점수로 고를 수 있다 (v124).
      const src = (top.colCount ? pool0.slice(0, 4) : pool0.filter((c) => c.colCount).slice(0, 4));
      if (!src.length) break;
      const blk = [];
      const seenIds = new Set();
      src.forEach((c) => {
        (c.colHits || []).forEach((h) => {
          if (!seenIds.has(h.id)) { seenIds.add(h.id); blk.push(h); }
        });
      });
      let added = 0;
      // 두 단 우회 재료 — 이번 라운드에 걸린 장애물들의 위(+Y) 윗면과 x·z 옆면
      const yLevels = [];
      const hLevels = [];
      blk.forEach((h) => {
        if (!h.box) return;
        const yL = r3(h.box.max.y + 0.01);
        if (yL > 0.02 && !yLevels.includes(yL)) yLevels.push(yL);
        ['x', 'z'].forEach((ax) => {
          [-1, 1].forEach((sg) => {
            const L = r3((sg > 0 ? h.box.max[ax] : h.box.min[ax]) + sg * 0.01);
            const lo = Math.min(A[ax], B[ax]), hi = Math.max(A[ax], B[ax]);
            if (sg > 0 ? L <= lo + 1e-4 : L >= hi - 1e-4) return;
            if (!hLevels.some((q) => q.ax === ax && Math.abs(q.L - L) < 1e-4)) hLevels.push({ ax, L });
          });
        });
      });
      let ladderCount = 0;
      yLevels.forEach((Ly) => {
        hLevels.forEach(({ ax: axH, L: Lh }) => {
          if (ladderCount >= 32) return;
          const key = `L:${axH}:${Lh.toFixed(3)}:y:${Ly.toFixed(3)}`;
          if (triedLevels.has(key)) return;
          triedLevels.add(key);
          ladderCount += 1;
          const before = out.length;
          emitLadder(axH, Lh, 'y', Ly, B, null, 0.15);
          if (preOk) emitLadder(axH, Lh, 'y', Ly, Bpre, { axis: endA.ax, sg: endA.sg, len: entryLen }, 0.15);
          if (out.length > before) added += out.length - before;
        });
      });
      blk.forEach((h) => {
        if (!h.box) return;
        all.forEach((ax) => {
          [-1, 1].forEach((sg) => {
            const edge = sg > 0 ? h.box.max[ax] : h.box.min[ax];
            const L = r3(edge + sg * 0.01);         // 상자 바깥으로 1cm 더 — 여유 간격 확보
            if (ax === 'y' && L < 0.02) return;      // 바닥 아래로는 우회하지 않는다
            const lo = Math.min(A[ax], B[ax]), hi = Math.max(A[ax], B[ax]);
            if (sg > 0 ? L <= lo + 1e-4 : L >= hi - 1e-4) return;
            const key = `${ax}:${sg}:${L.toFixed(3)}`;
            if (triedLevels.has(key)) return;
            triedLevels.add(key);
            // 위(+Y)로 넘는 길을 살짝 우선하고, 아래로 지나는 길은 살짝 뒤로.
            const bias = ax === 'y' ? (sg > 0 ? 0.2 : -0.25) : 0;
            const before = out.length;
            emitVia(ax, L, B, null, bias);
            if (preOk) emitVia(ax, L, Bpre, { axis: endA.ax, sg: endA.sg, len: entryLen }, bias);
            if (out.length > before) added += out.length - before;
          });
        });
      });
      if (!added) break;
    }
    // v133 — 짧은 오프셋 구간 때문에 엘보가 겹쳐 박히는 길(legBad)밖에 없으면, A·B 범위 밖으로
    //  한 단 더 비켜 도는 우회 평면을 만들어 구간 길이가 엘보 face 합보다 긴 깨끗한 길을 찾아 본다.
    {
      const topNow = ranked()[0];
      if (topNow && topNow.legBad > 0) {
        const padLv = Math.max(stub * 2.4, 0.34);
        all.forEach((ax) => {
          [-1, 1].forEach((sg) => {
            const hi = Math.max(A[ax], B[ax]);
            const lo = Math.min(A[ax], B[ax]);
            const L = r3(sg > 0 ? hi + padLv : lo - padLv);
            if (ax === 'y' && L < 0.02) return;
            const bias2 = ax === 'y' ? (sg > 0 ? 0.1 : -0.2) : 0;
            emitVia(ax, L, B, null, bias2);
            if (preOk) emitVia(ax, L, Bpre, { axis: endA.ax, sg: endA.sg, len: entryLen }, bias2);
          });
        });
      }
    }
    const pool = ranked();
    const res = pool.slice(0, 6);
    // v153 — 직선 [A, B] 후보는 6개 제한 밖으로 잘려도 '🔀 다른 길'에서 항상 볼 수 있게 남긴다.
    // v154 — 실제 간섭으로 우회로가 1순위가 되어도 직선 후보를 바로 다음(2번째)에 둬 🔀 한 번으로 볼 수 있게 한다.
    pool.forEach((c) => {
      if (c.straight && !res.includes(c)) {
        if (res.length >= 2) res.splice(1, 0, c); else res.push(c);
      }
    });
    // v154 — 최단(직선에 가까운) 후보도 '🔀 다른 길'에서 아예 탈락하지 않게 남긴다.
    if (pool.length) {
      let shortest = pool[0];
      pool.forEach((c) => { if (c.len < shortest.len - 1e-6) shortest = c; });
      if (!res.includes(shortest) && res.length < 8) res.push(shortest);
    }
    // v154 — 우회 이유: 지금 후보(r)가 충돌 없이 가는 우회로인데, 더 짧은/직선 후보가 **실제로** 걸린
    //  배관·장비가 있으면 그 이름(hits[0].name)을 돌려준다. 곧게(직선·충돌 0) 갔으면 null.
    res.avoidOf = (r) => {
      if (!r || r.colCount > 0 || r.straight) return null;
      const shorter = pool.filter((c) => c !== r && (c.colCount || 0) > 0 && c.colHits && c.colHits.length
        && (c.len < r.len - 0.02 || (!!c.straight && !r.straight)));
      if (!shorter.length) return null;
      const src = shorter.find((c) => c.straight) || shorter.reduce((m, c) => (c.len < m.len ? c : m), shorter[0]);
      const names = [];
      src.colHits.forEach((h) => { if (h && h.name && !names.includes(h.name)) names.push(h.name); });
      if (!names.length) return null;
      return { name: names[0], names, count: src.colCount || src.colHits.length, straight: !!src.straight, len: src.len };
    };
    return res;
  }

  // ── 🔗 잇기 장애물 회피 (v123) ───────────────────────────────────────────
  // 기존 배관·장비를 새 배관 외경 + 여유만큼 부풀린 상자·선분으로 돌려준다.
  // v154 — 여유(margin)를 50mm 에서 실제 간섭 판정 수준(2mm)으로 줄였다. 5~49mm 여유로 스쳐 지나가는
  //  근접 배관·장비까지 '충돌'로 잡아 멀쩡한 직선을 밀어내고 ㄷ자 우회로를 1순위로 올리던 문제(34884·34888).
  linkObstacles(bore) {
    const newBore = BORES[bore] ? bore : this.cmdBore;
    const newMat = MATERIALS[this.cmdMaterial] || MATERIALS.carbon;
    const newR = boreOd(newBore) / 2 + (newMat.jacket || 0);
    const margin = 0.002;
    const out = [];
    this.state.pipes.forEach((p) => {
      const pts = (p.points || []).filter((q) => q && Number.isFinite(q.x) && Number.isFinite(q.y) && Number.isFinite(q.z));
      if (pts.length < 2) return;
      const mat = MATERIALS[p.material] || MATERIALS.carbon;
      const r = boreOd(p.bore) / 2 + (mat.jacket || 0);
      const segs = [];
      const mn = { x: Infinity, y: Infinity, z: Infinity };
      const mx = { x: -Infinity, y: -Infinity, z: -Infinity };
      for (let i = 0; i < pts.length - 1; i += 1) {
        const a = pts[i], b = pts[i + 1];
        if (Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z) < 1e-4) continue;
        segs.push([a, b]);
        [a, b].forEach((q) => {
          mn.x = Math.min(mn.x, q.x); mn.y = Math.min(mn.y, q.y); mn.z = Math.min(mn.z, q.z);
          mx.x = Math.max(mx.x, q.x); mx.y = Math.max(mx.y, q.y); mx.z = Math.max(mx.z, q.z);
        });
      }
      if (!segs.length) return;
      const pad = r + newR + margin;
      out.push({
        id: p.id, kind: 'pipe', name: p.name || '배관', segs, r,
        box: {
          min: { x: mn.x - pad, y: mn.y - pad, z: mn.z - pad },
          max: { x: mx.x + pad, y: mx.y + pad, z: mx.z + pad },
        },
      });
    });
    if (this.root) {
      try { this.root.updateMatrixWorld(true); } catch (e) { /* ignore */ }
    }
    this.state.equipment.forEach((e) => {
      let mn = null, mx = null;
      const obj = this.findObject({ kind: 'equipment', id: e.id });
      if (obj) {
        // 집중 보기로 숨긴 것이어도 물리적으로는 그 자리에 있으므로 보이는 것만 보지 않고 모두 잰다.
        const b3 = new THREE.Box3();
        const visit = (o) => {
          if (!o) return;
          if (o.userData && o.userData.nozzleGroup) return;   // v133 — 노즐 돌출부는 본체 상자에서 뺀다
          if (o.isMesh && o.geometry) {
            const g = o.geometry;
            if (!g.boundingBox) g.computeBoundingBox();
            if (g.boundingBox) b3.union(g.boundingBox.clone().applyMatrix4(o.matrixWorld));
          }
          const ch = o.children || [];
          for (let i = 0; i < ch.length; i += 1) visit(ch[i]);
        };
        visit(obj);
        if (!b3.isEmpty()) {
          mn = { x: b3.min.x, y: b3.min.y, z: b3.min.z };
          mx = { x: b3.max.x, y: b3.max.y, z: b3.max.z };
        }
      }
      if (!mn) {
        // 메시가 없을 때(숨김 등) — 치수로 근사한 상자
        const w = Number(e.w) || 0.3, h = Number(e.h) || 0.3, d = Number(e.d) || 0.3;
        const hx = Math.max(w, d) / 2, hz = Math.max(w, d) / 2;
        const ex = Number(e.x) || 0, ey = Number(e.y) || 0, ez = Number(e.z) || 0;
        mn = { x: ex - hx, y: ey - h / 2, z: ez - hz };
        mx = { x: ex + hx, y: ey + h / 2, z: ez + hz };
      }
      const pad = newR + margin;
      // v133 — 본체 장비는 노즐 통로(노즐 축 바로 밖 직진 스텁)만 면제하기 위해 노즐 정보를 함께 넘긴다
      let nozList = null;
      if (BODY_EQ_TYPES.has(e.type)) {
        try {
          nozList = equipNozzles(e).filter((n) => n && n.tip && n.axis).map((n) => ({
            tip: n.tip, axis: n.axis, r: Number(n.r) || 0.03, len: Number(n.len) || 0.1,
          }));
        } catch (err) { nozList = null; }
      }
      out.push({
        id: e.id, kind: 'equipment', name: e.name || e.type, type: e.type, nozzles: nozList,
        // v133 — rawBox(실제 몸통 상자)도 남긴다. 히트 판정은 box(부풀린 상자)로 거른 뒤 rawBox 에
        //  대고 재야 여유가 배관과 같은 한 겹(newR+margin)이 된다 — 전에는 두 겹(2×pad)으로
        //  재서, 장비를 피해 상자 밖으로 돌아가는 우회로(상자+1cm)마저 충돌로 잡혔다.
        rawBox: { min: { x: mn.x, y: mn.y, z: mn.z }, max: { x: mx.x, y: mx.y, z: mx.z } },
        box: {
          min: { x: mn.x - pad, y: mn.y - pad, z: mn.z - pad },
          max: { x: mx.x + pad, y: mx.y + pad, z: mx.z + pad },
        },
      });
    });
    return out;
  }

  // 후보 경로가 기존 배관·장비와 겹치는지 잰다.
  //  · v124 — 엘보 자리를 비운 직관 구간(runs)만 재던 것을 **경로 전체(points)** 로 넓혀, 우회로가
  //    꺾이는 자리에 서는 **엘보 모서리**까지 장애물과 겹치지 않는지 본다 (사용자 제보: 우회로의
  //    엘보가 뒤쪽 검은 배관·은색 엘보에 겹쳐 박혔다 — runs 는 꺾임마다 엘보 face(80A 114mm)만큼
  //    비워 두므로 정작 엘보가 앉는 자리는 아무도 재지 않았다).
  //  · 출발점 A·도착점 B 주변은 **그 자리에 실제로 맞물려 연결되는 대상(배관·부속)** 만 빼고 검사한다.
  //    예전에는 반경(약 230mm) 안의 장애물을 통째로 빼 버려, 접속구 바로 옆을 지나가는 다른 배관을
  //    그대로 관통하는 길이 '충돌 0'으로 뽑혔다.
  //  · 반환: { count: 걸린 장애물 수, overlap: 겹친 길이 합(m), hits: [{ id, kind, name, box, overlap }] }
  //  · extra: { points } — 경로 꼭짓점 전체(없으면 예전처럼 runs 만 검사한다).
  routeCollision(runs, bore, A, B, obstacles, extra) {
    const ex = extra || {};
    const newBore = BORES[bore] ? bore : this.cmdBore;
    const newMat = MATERIALS[this.cmdMaterial] || MATERIALS.carbon;
    const newR = boreOd(newBore) / 2 + (newMat.jacket || 0);
    // v154 — 충돌 판정 여유를 50mm → 2mm 로 축소: 실제 외경 합(ob.r + newR)이 겹칠 때만 충돌.
    const margin = 0.002;
    const face = elbowDims('elbow', newBore).face;
    // 접속부 면제 반경은 종전 그대로(50mm 여유 시절과 같은 크기) — 근처 부속 오탐 방지
    const zone = Math.max(face, 0.05) + newR + 0.05 + 0.02;
    const zones = [A, B];
    const zoneOf = (p) => {
      let k = -1;
      zones.forEach((z, i) => {
        if (!z) return;
        if (Math.hypot(p.x - z.x, p.y - z.y, p.z - z.z) <= zone) k = i;
      });
      return k;
    };
    // 접속부에서 뺄 대상 — 접속구에 **닿아 있는** 배관·부속만. (지나가는 배관은 닿지 않으므로 검사한다)
    const tol = 0.03;
    const touch = (ob, p) => {
      if (!ob || !p) return false;
      if (ob.kind === 'pipe') {
        for (let i = 0; i < ob.segs.length; i += 1) {
          if (segSegDist(p, p, ob.segs[i][0], ob.segs[i][1]) <= ob.r + tol) return true;
        }
        return false;
      }
      return Math.sqrt(pointBoxDist2(p, ob.box.min, ob.box.max)) <= tol;
    };
    const exemptA = new Set();
    const exemptB = new Set();
    // v133 — 본체 장비(노즐 있는 hx·pump·tank…)는 접속부라도 통째 면제하지 않는다.
    //  접속한 부속·노즐에 닿았다고 그 장비 상자를 빼 버리면, 접속부 반경 안에서 열교환기 몸통을
    //  뚫고 내려가는 길이 충돌 0이 되어 1순위로 뽑혔다(`46937`·`47089`).
    //  대신 그 장비의 **노즐 축 바로 밖 직진 통로**만 면제한다(노즐 끝에서 곧게 나가거나 들어오는 스텁).
    const isBodyOb = (ob) => ob && ob.kind === 'equipment' && BODY_EQ_TYPES.has(ob.type);
    const corridors = [];   // { obId, tip, axis, r }
    obstacles.forEach((ob) => {
      if (isBodyOb(ob)) {
        (ob.nozzles || []).forEach((n) => {
          if (A && Math.hypot(n.tip.x - A.x, n.tip.y - A.y, n.tip.z - A.z) <= tol + 0.03) {
            corridors.push({ obId: ob.id, tip: n.tip, axis: n.axis, r: n.r });
          }
          if (B && Math.hypot(n.tip.x - B.x, n.tip.y - B.y, n.tip.z - B.z) <= tol + 0.03) {
            corridors.push({ obId: ob.id, tip: n.tip, axis: n.axis, r: n.r });
          }
        });
        return;
      }
      if (touch(ob, A)) exemptA.add(ob.id);
      if (touch(ob, B)) exemptB.add(ob.id);
    });
    const bodyObs = obstacles.filter(isBodyOb).map((ob) => ob.id);
    const inCorridor = (obId, p) => corridors.some((c) => {
      if (c.obId !== obId) return false;
      const vx = p.x - c.tip.x, vy = p.y - c.tip.y, vz = p.z - c.tip.z;
      const a = vx * c.axis.x + vy * c.axis.y + vz * c.axis.z;
      if (a < -0.02) return false;                     // 노즐 안쪽·몸통 쪽으로 들어가면 충돌
      const rx = vx - c.axis.x * a, ry = vy - c.axis.y * a, rz = vz - c.axis.z * a;
      return Math.hypot(rx, ry, rz) <= newR + 0.05 + Math.max(c.r, 0.03) + 0.01;
    });
    // 엘보·티·밸브·레듀샤 끝에서 잇기 시작하면 그 부속의 **다른 쪽 접속구에 물린 배관·부속**도
    //  접속부의 일부다 — 새 엘보가 그 바로 옆에 서므로 오탐으로 우회로를 만들지 않게 함께 뺀다.
    this.state.equipment.forEach((e) => {
      const ports = [];
      equipPorts(e).forEach((n) => { if (n && n.tip) ports.push(n.tip); });
      equipConnectFaces(e).forEach((n) => { if (n && n.tip) ports.push(n.tip); });
      if (!ports.length) return;
      const dist = (c, q) => Math.hypot(q.x - c.x, q.y - c.y, q.z - c.z);
      const dA = A ? Math.min(...ports.map((q) => dist(A, q))) : Infinity;
      const dB = B ? Math.min(...ports.map((q) => dist(B, q))) : Infinity;
      if (dA > tol && dB > tol) return;
      const set = dA <= tol ? exemptA : exemptB;
      ports.forEach((q) => {
        obstacles.forEach((ob) => { if (!isBodyOb(ob) && touch(ob, q)) set.add(ob.id); });
      });
    });
    // v153 — 직선 [A, B] 후보는 A·B 에 **맞닿은** 부속·배관(밸브 몸통·플랜지·배관 끝)을 경로 전체에서 뺀다.
    //  지금은 접속부 반경(zone) 안에서만 빼 주어, A 에 붙은 밸브 몸통 옆을 곧게 지나가는 직선이
    //  zone 밖에서 그 밸브와 '충돌'로 잡혀 ㄷ자 우회로에 밀렸다(사진 34874).
    let straightSkip = null;
    if (ex.straight) {
      straightSkip = new Set();
      const strictTouch = (ob, q) => {
        if (!ob || !q) return false;
        if (ob.kind === 'pipe') {
          for (let i = 0; i < ob.segs.length; i += 1) {
            if (segSegDist(q, q, ob.segs[i][0], ob.segs[i][1]) <= ob.r + 0.02) return true;
          }
          return false;
        }
        const rb = ob.rawBox || ob.box;
        return Math.sqrt(pointBoxDist2(q, rb.min, rb.max)) <= 0.02;
      };
      obstacles.forEach((ob) => { if (strictTouch(ob, A) || strictTouch(ob, B)) straightSkip.add(ob.id); });
    }
    // 검사할 선분 — 경로 전체(꺾임 모서리까지). points 가 없으면 예전처럼 직관 구간만 쓴다.
    const path = (ex.points || []).filter((q) => q && Number.isFinite(q.x) && Number.isFinite(q.y) && Number.isFinite(q.z));
    const segs = [];
    if (path.length >= 2) {
      for (let i = 1; i < path.length; i += 1) {
        const a = path[i - 1], b = path[i];
        if (Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z) > 0.002) segs.push([a, b]);
      }
    } else {
      (runs || []).forEach((r) => {
        if (!r || !r[0] || !r[1]) return;
        if (Math.hypot(r[1].x - r[0].x, r[1].y - r[0].y, r[1].z - r[0].z) > 0.01) segs.push([r[0], r[1]]);
      });
    }
    if (!segs.length) return { count: 0, overlap: 0, hits: [] };
    // 선분마다 20mm 간격으로 점을 찍는다 — 그 점이 출발·도착 접속부 반경 안이면 그 끝의 접속 대상만 뺀다.
    const probes = [];
    segs.forEach((s) => {
      const len = Math.hypot(s[1].x - s[0].x, s[1].y - s[0].y, s[1].z - s[0].z);
      const n = Math.max(4, Math.min(150, Math.ceil(len / 0.02)));
      for (let i = 0; i <= n; i += 1) {
        const u = i / n;
        const p = {
          x: s[0].x + (s[1].x - s[0].x) * u,
          y: s[0].y + (s[1].y - s[0].y) * u,
          z: s[0].z + (s[1].z - s[0].z) * u,
        };
        const k = zoneOf(p);
        const bodySkip = [];
        if (bodyObs.length) {
          // 접속구 바로 자리(5cm 안)는 연결부 자체라 본체 장비와 겹쳐도 충돌로 보지 않는다
          const nearEnd = (A && Math.hypot(p.x - A.x, p.y - A.y, p.z - A.z) <= 0.05)
            || (B && Math.hypot(p.x - B.x, p.y - B.y, p.z - B.z) <= 0.05);
          if (nearEnd) bodySkip.push(...bodyObs);
        }
        if (k >= 0 && corridors.length) {
          corridors.forEach((c) => { if (!bodySkip.includes(c.obId) && inCorridor(c.obId, p)) bodySkip.push(c.obId); });
        }
        probes.push({ p, len: len / (n + 1), skip: k === 0 ? exemptA : (k === 1 ? exemptB : null), bodySkip });
      }
    });
    const hitMap = new Map();
    obstacles.forEach((ob) => {
      const thr = (ob.kind === 'pipe' ? ob.r : 0) + newR + margin;
      let hit = false;
      let overlap = 0;
      probes.forEach((pr) => {
        if (pr.skip && pr.skip.has(ob.id)) return;
        if (pr.bodySkip && pr.bodySkip.includes(ob.id)) return;
        if (straightSkip && straightSkip.has(ob.id)) return;
        const p = pr.p;
        // 빠른 상자 걸러내기 — 장애물 상자는 이미 (반지름+여유)만큼 부풀려 두었다.
        if (p.x < ob.box.min.x || p.x > ob.box.max.x) return;
        if (p.y < ob.box.min.y || p.y > ob.box.max.y) return;
        if (p.z < ob.box.min.z || p.z > ob.box.max.z) return;
        let d = Infinity;
        if (ob.kind === 'pipe') {
          for (let i = 0; i < ob.segs.length; i += 1) {
            const q = segSegDist(p, p, ob.segs[i][0], ob.segs[i][1]);
            if (q < d) d = q;
          }
        } else {
          const rb = ob.rawBox || ob.box;
          d = Math.sqrt(pointBoxDist2(p, rb.min, rb.max));
        }
        if (d < thr - 1e-4) { hit = true; overlap += pr.len; }
      });
      if (hit) hitMap.set(ob.id, { id: ob.id, kind: ob.kind, name: ob.name, box: ob.box, overlap });
    });
    const hits = [...hitMap.values()];
    return { count: hits.length, overlap: hits.reduce((s, h) => s + h.overlap, 0), hits };
  }

  // 부속(엘보·45°엘보·티·밸브·레듀샤·플랜지 …)에 **사용자가 입힌** 라인 색 — 기본 재질색이면 null.
  //  · 부속 spec.color 는 EQUIP_TYPES 기본색(은색·회색)으로 늘 채워져 있어, 그대로 이어받으면
  //    색 없는 라인이 은색으로 변한다. 기본색과 다를 때만 '색 지정'으로 본다.
  equipLineColor(e) {
    if (!e) return null;
    const c = String(e.color || '').toLowerCase();
    if (!/^#[0-9a-f]{6}$/.test(c)) return null;
    const base = String((EQUIP_TYPES[e.type] || {}).color || '').toLowerCase();
    if (base && c === base) return null;
    return c;
  }

  // 커서 자리 근처(접속 끝·몸통)에 있는 색 지정 배관·부속의 색 — 없으면 null.
  //  v124 — 부속(엘보·45°엘보·티·밸브·레듀샤·플랜지 …) 끝에서 잇기·이어 그리기를 시작해도 색을 잇는다.
  //   · 예전에는 this.state.pipes 중심선 50mm 안만 보아, **파란 엘보 끝**에서 시작하면(면까지 114mm)
  //     색을 못 찾아 새 배관이 기본 재질색으로 그려졌다(사용자 제보).
  //   · 이제 ⓐ 그 부속에 색이 입혀 있으면 그 색, ⓑ 아니면 그 부속의 **다른 쪽 접속구에 물린 배관**의 색.
  pipeColorNear(p, tol) {
    const t = tol == null ? 0.05 : tol;
    let best = null;
    const take = (color, d) => { if (color && (!best || d < best.d)) best = { d, color }; };
    const d3 = (q) => Math.hypot(q.x - p.x, q.y - p.y, q.z - p.z);
    const d3to = (a, b) => Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z);
    this.state.pipes.forEach((pl) => {
      if (!pl.color) return;
      const pts = pl.points || [];
      if (!pts.length) return;
      for (let i = 1; i < pts.length; i += 1) {
        const d = segSegDist(p, p, pts[i - 1], pts[i]);
        if (d <= t) take(pl.color, d);
      }
    });
    // 부속 — 커서가 그 부속의 접속구(용접 접합면·플랜지 면·노즐)에 닿아 있으면 부속도 본다.
    const boreRef = BORES[this.cmdBore] ? this.cmdBore : '50A';
    const attach = Math.max(elbowDims('elbow', boreRef).face, t);   // 다른 쪽 면에 물린 배관까지
    this.state.equipment.forEach((e) => {
      const ports = [];
      equipPorts(e).forEach((n) => { if (n && n.tip) ports.push(n.tip); });
      equipConnectFaces(e).forEach((n) => { if (n && n.tip) ports.push(n.tip); });
      if (!ports.length) return;
      let dPort = Infinity;
      ports.forEach((q) => { dPort = Math.min(dPort, d3(q)); });
      if (dPort > t + 1e-3) return;                // 이 부속 끝에 커서가 서 있지 않다
      const own = this.equipLineColor(e);
      if (own) { take(own, dPort); return; }
      // 부속에 색이 없을 때 — 그 부속의 접속구에 **물려 있는** 색 배관의 색을 이어받는다
      //  (지나가는 배관이 아니라 끝이 접속구에 닿아 있는 배관만 — 먼 배관 색을 끌어오지 않게)
      ports.forEach((q) => {
        this.state.pipes.forEach((pl) => {
          if (!pl.color) return;
          const pts = pl.points || [];
          if (pts.length < 2) return;
          const dEnd = Math.min(d3to(pts[0], q), d3to(pts[pts.length - 1], q));
          if (dEnd <= Math.max(attach, 0.05)) take(pl.color, dEnd + dPort);
        });
      });
    });
    return best ? best.color : null;
  }

  // 커서 자리에 놓을 부속이 물려받을 **도장 색** — 없으면 null (v128).
  //  · 커서에 닿은 색 배관·색 부속의 색(pipeColorNear) → 없으면 조금 넓게 한 번 더.
  //  · 파랑 버터플라이처럼 기본색이 뜻을 가진 특수 밸브와
  //    장비·계기는 제 색을 유지한다(색을 덮으면 현장 구분이 사라진다).
  //    Y 스트레이너는 v135부터 기본이 은색·회색 금속 재질색이라 이 목록에서 빠져 있다.
  equipPaintAt(p, type) {
    if (!p || !type || !PAINT_INHERIT_TYPES.has(type)) return null;
    return this.pipeColorNear(p, 0.04) || this.pipeColorNear(p, 0.12) || null;
  }

  // 커서 자리(p)에 **물려 있는** 부속·배관의 관경 — 없으면 null (v126).
  //  · 자동 잇기는 출발 쪽 관경을 먼저 따른다. 사용자 2026-12-16: "밸브 50a인데 왜 80a로 그려?"
  //    예전에는 도착 접속구(t.bore)를 먼저 써서, 50A 게이트밸브 끝에서 80A 배관으로 이으면
  //    밸브 바로 위부터 80A 배관·엘보가 그려졌다.
  //  · 레듀샤는 어느 면에 서 있느냐로 관경이 갈리므로 접합면의 관경(faceBore)을 그대로 쓴다.
  boreAtPoint(p, tol) {
    const t = tol == null ? 0.05 : tol;
    const dist = (q) => Math.hypot(q.x - p.x, q.y - p.y, q.z - p.z);
    let best = null;
    const take = (bore, d) => {
      if (!BORES[bore]) return;
      if (!best || d < best.d) best = { d, bore };
    };
    this.state.equipment.forEach((e) => {
      equipPorts(e).forEach((n) => {
        if (!n || !n.tip) return;
        const d = dist(n.tip);
        if (d > t) return;
        take(BORES[n.bore] ? n.bore : this.faceBore(e, n), d);
      });
      equipConnectFaces(e).forEach((n) => {
        if (!n || !n.tip) return;
        const d = dist(n.tip);
        if (d > t) return;
        take(BORES[n.bore] ? n.bore : this.faceBore(e, n), d);
      });
    });
    this.state.pipes.forEach((pl) => {
      const pts = pl.points || [];
      if (pts.length < 2) return;
      [0, pts.length - 1].forEach((i) => {
        const d = dist(pts[i]);
        if (d <= t) take(pl.bore, d);
      });
    });
    return best ? best.bore : null;
  }

  tryLinkAt(ev) {
    const from = { ...this.cmdCursor };
    // v133 — 커서 자기 자리(2cm 이내)는 후보에서 빼고 찾는다. 그래야 바로 위·옆의 다른 노즐·엘보 끝을
    //  눌렀을 때 자기 자리가 잡혀 "이미 그 자리에 커서가 있습니다"가 뜨지 않는다(`47011`).
    //  자기 자리를 빼고 남은 접속구면 두 점 사이가 5cm 미만이어도 직관으로 바로 이어 준다.
    const t = this.connectTargetAt(ev, 38, { exclude: from, excludeTol: 0.02 });
    if (!t) {
      this.toast('연결할 접속구·배관 끝을 찾지 못했습니다. 대상에 조금 더 가까이 눌러 주세요.', { type: 'err' });
      return;
    }
    const d = Math.hypot(t.p.x - from.x, t.p.y - from.y, t.p.z - from.z);
    if (d < 0.002) { this.toast('이미 그 자리에 커서가 있습니다.'); return; }
    // v126 — **출발 쪽 관경 우선**. ① 출발지에 물린 부속·배관의 관경 → ② 지금 커서 관경(cmdBore)
    //  → ③ 그래도 없을 때만 도착 접속구 관경. 둘이 다르면 미리보기 바의 [🔁 50A→80A] 버튼으로
    //  한 번에 도착 관경 기준으로 다시 계산할 수 있다(경로·엘보 크기까지 그 관경으로).
    const boreTo = BORES[t.bore] ? t.bore : null;
    const boreFrom = this.boreAtPoint(from) || (BORES[this.cmdBore] ? this.cmdBore : null);
    const bore = boreFrom || boreTo || '50A';
    const fromDir = this.outDirAtCursor(from, t.p);
    const toDir = t.axis ? { x: -t.axis.x, y: -t.axis.y, z: -t.axis.z } : null;
    // 45° 모드에서는 정확한 45° 경사로 잇는다 (v85) — 후보는 그 한 가지.
    let cands;
    if (this.diag45) {
      const dp = this.diag45Path(from, t.p, { bore, portAxis: t.seat === 'flange' ? t.portAxis : null });
      cands = [{ points: dp.points.length ? dp.points : [from, t.p], runs: dp.runs, elbows: dp.elbows, len: d, score: 0 }];
    } else {
      cands = this.linkRoutes(from, t.p, { fromDir, toDir, bore });
    }
    if (!cands.length) { this.toast('연결 경로를 만들지 못했습니다 — 다른 자리를 눌러 보세요.', { type: 'err' }); return; }
    // v123 — 색 이어받기: 출발쪽 배관의 color → 없으면 도착쪽 배관의 color (둘 다 없으면 기본 재질색)
    const color = this.pipeColorNear(from) || t.color || null;
    // 바로 확정하지 않고 **미리보기**부터 — [🔗 연결]을 눌러야 배관이 생긴다 (v114).
    this.linkRoute = {
      from, target: t, bore, boreFrom, boreTo, fromDir, toDir, cands, index: 0, color,
      diag45: !!this.diag45, dist: d,
    };
    this.showLinkRoute();
    // 모든 후보가 부득이하게 장애물과 겹치면 — 가장 덜 겹치는 길을 골랐다고 알린다.
    const top = cands[0];
    // v154 — 실제 간섭 때문에 우회로가 1순위가 되면 어떤 부품을 피했는지 짧은 토스트로 알린다
    //  (모바일 390px 에서 #linkBarInfo 는 말줄임으로 잘릴 수 있어 토스트를 함께 띄운다).
    const avoid0 = (cands && cands.avoidOf) ? cands.avoidOf(top) : null;
    if (avoid0) {
      const more = avoid0.names.length > 1 ? ` 외 ${avoid0.names.length - 1}곳` : '';
      this.toast(`🚧 ${avoid0.name}${more} 걸려 우회 — 직선은 🔀 다른 길`);
    }
    if (top && top.colCount > 0) {
      this.toast(`⚠️ 장애물을 완전히 피하는 길이 없어 가장 덜 겹치는 길을 골랐습니다 · 충돌 ${top.colCount}곳 · 겹침 ${Math.round(top.colOverlap * 1000)}mm`, { type: 'err' });
    }
  }

  // 미리보기 점선을 그리고 아래 확인 바를 띄운다.
  showLinkRoute() {
    const st = this.linkRoute;
    if (!st) return;
    const r = st.cands[st.index];
    this.clearLinkPreview();
    const pts = r.points.map((p) => new THREE.Vector3(p.x, p.y, p.z));
    if (pts.length >= 2) {
      const geo = new THREE.BufferGeometry().setFromPoints(pts);
      const mat = new THREE.LineDashedMaterial({
        color: 0x49c7ff, dashSize: 0.06, gapSize: 0.035, transparent: true, opacity: 0.95,
      });
      const line = new THREE.Line(geo, mat);
      line.computeLineDistances();
      line.renderOrder = 999;
      this.scene.add(line);
      this.linkPreviewObj = line;
    }
    const bar = $('#linkBar');
    if (bar) {
      bar.hidden = false;
      const info = $('#linkBarInfo');
      // v154 — 직선·최단 후보가 실제로 걸려서 우회로를 골랐으면 어떤 부품을 피했는지 표시한다.
      //  모바일에서 긴 대상 이름에 밀려 말줄임으로 잘리지 않게 관경 바로 뒤에 둔다.
      const avoid = (st.cands && st.cands.avoidOf) ? st.cands.avoidOf(r) : null;
      st.avoid = avoid;
      if (info) {
        const parts = [st.bore];
        if (avoid) parts.push(`↪ ${avoid.name} 피함`);
        parts.push(st.target.label || '접속구');
        if (r.elbows.length) parts.push(`엘보 ${r.elbows.length}개`);
        parts.push(`${fmt(r.len)}m`);
        if (r.colCount) parts.push(`⚠ 장애물 ${r.colCount}곳 겹침`);
        if (st.cands.length > 1) parts.push(`${st.index + 1}/${st.cands.length}길`);
        info.textContent = parts.join(' · ');
        info.title = avoid
          ? `${avoid.name}${avoid.names.length > 1 ? ` 외 ${avoid.names.length - 1}곳` : ''}이 ${avoid.straight ? '직선' : '최단'} 경로에 걸려 우회했습니다 — 직선은 🔀 다른 길`
          : '';
      }
      const alt = $('#linkBarAlt');
      if (alt) alt.disabled = st.cands.length < 2;
    }
    // v126 — 출발/도착 관경이 다르면 [🔁 50A→80A] 전환 버튼을 띄운다.
    const bbtn = $('#linkBarBore');
    if (bbtn) {
      const diff = !!(st.boreFrom && st.boreTo && st.boreFrom !== st.boreTo);
      bbtn.hidden = !diff;
      if (diff) {
        const other = st.bore === st.boreFrom ? st.boreTo : st.boreFrom;
        bbtn.textContent = `🔁 ${st.bore}→${other}`;
        bbtn.title = `관경 바꾸기 — 지금 ${st.bore} 기준입니다. 누르면 ${other} 기준으로 경로와 엘보 크기를 다시 계산합니다.`;
        bbtn.setAttribute('aria-label', `${other} 관경으로 바꾸기`);
      }
    }
  }

  clearLinkPreview() {
    if (this.linkPreviewObj) {
      this.scene.remove(this.linkPreviewObj);
      if (this.linkPreviewObj.geometry) this.linkPreviewObj.geometry.dispose();
      if (this.linkPreviewObj.material) this.linkPreviewObj.material.dispose();
      this.linkPreviewObj = null;
    }
    const bar = $('#linkBar');
    if (bar) bar.hidden = true;
  }

  cancelLinkRoute() {
    this.linkRoute = null;
    this.clearLinkPreview();
    this.setLinkMode(false);
  }

  cycleLinkRoute() {
    const st = this.linkRoute;
    if (!st || st.cands.length < 2) return;
    st.index = (st.index + 1) % st.cands.length;
    this.showLinkRoute();
  }

  // v126 — 미리보기 바의 관경 전환. 고른 관경으로 **경로 후보와 엘보 크기를 다시 만든다**.
  toggleLinkBore() {
    const st = this.linkRoute;
    if (!st || !st.boreFrom || !st.boreTo || st.boreFrom === st.boreTo) return;
    st.bore = st.bore === st.boreFrom ? st.boreTo : st.boreFrom;
    if (!this.rebuildLinkCands()) return;
    this.showLinkRoute();
    this.toast(`🔁 ${st.bore} 기준으로 다시 계산했습니다 — 배관·엘보가 ${st.bore}로 그려집니다.`);
  }

  // 지금 linkRoute 의 관경(st.bore)으로 후보 경로를 다시 만든다.
  rebuildLinkCands() {
    const st = this.linkRoute;
    if (!st) return false;
    const t = st.target;
    const bore = st.bore;
    let cands;
    if (st.diag45) {
      const dp = this.diag45Path(st.from, t.p, { bore, portAxis: t.seat === 'flange' ? t.portAxis : null });
      cands = [{ points: dp.points.length ? dp.points : [st.from, t.p], runs: dp.runs, elbows: dp.elbows, len: st.dist, score: 0 }];
    } else {
      cands = this.linkRoutes(st.from, t.p, { fromDir: st.fromDir, toDir: st.toDir, bore });
    }
    if (!cands || !cands.length) return false;
    st.cands = cands;
    st.index = 0;
    return true;
  }

  commitLinkRoute() {
    const st = this.linkRoute;
    if (!st) return;
    const r = st.cands[st.index];
    const t = st.target;
    const bore = st.bore;
    const path = r.points;
    const color = st.color || null;         // v123 — 이어받은 배관 색
    const ink = color ? { color } : {};
    this.linkRoute = null;
    this.clearLinkPreview();
    this.pushUndo(this.diag45 ? '🔗 45° 잇기' : '🔗 잇기');
    let lastPipe = null;
    const addedSpecs = [];
    if (r.runs && r.runs.length) {
      r.runs.forEach((seg) => {
        const pipe = makePipe({
          name: this.nextPipeName(), bore, material: this.cmdMaterial, conn: this.cmdConn,
          points: [{ ...seg[0] }, { ...seg[1] }], ...ink,
        });
        this.state.pipes.push(pipe);
        addedSpecs.push(pipe);
        lastPipe = pipe;
      });
      // 꺾임에 엘보를 세운다 — 45° 꺾임은 45° 엘보, 90°는 엘보 (v123 — 색도 같이 이어받는다)
      (r.elbows || []).forEach((eb) => {
        const seq = this.state.equipment.filter((q) => q.type === eb.type).length + 1;
        const elName = (eb.type === 'elbow' && eb.bend && Math.abs(eb.bend - 90) > 0.05)
          ? `${EQUIP_TYPES[eb.type].short}-${100 + seq} ${Math.round(eb.bend)}° 엘보`
          : `${EQUIP_TYPES[eb.type].short}-${100 + seq} ${EQUIP_TYPES[eb.type].label}`;
        const el = makeEquipment(eb.type, {
          name: elName,
          x: eb.at.x, y: eb.at.y, z: eb.at.z, bore: eb.bore,
          inDir: eb.inDir, outDir: eb.outDir,
          // v148 — 대각 연결의 임의 각도 회전 엘보(예: 118°)는 bend 를 그대로 물려 만든다
          ...(eb.type === 'elbow' && eb.bend && Math.abs(eb.bend - 90) > 0.05 ? { bend: eb.bend } : {}),
          rot: this.rotForDir({ x: eb.outDir[0], y: eb.outDir[1], z: eb.outDir[2] }, this.cmdRot),
          ...ink,
        });
        this.state.equipment.push(el);
        addedSpecs.push(el);
      });
    } else {
      const pipe = makePipe({
        name: this.nextPipeName(), bore, material: this.cmdMaterial, conn: this.cmdConn, points: path, ...ink,
      });
      this.state.pipes.push(pipe);
      addedSpecs.push(pipe);
      lastPipe = pipe;
    }
    // v136 — 잇기로 놓은 배관·엘보가 기존 접합면·중심축에 1~15mm 미세 어긋났으면 0.0mm로 맞춘다.
    if (this.magnetSnap) addedSpecs.forEach((sp) => this.microAlignSnap([sp], {}));
    if (lastPipe) this.lastAdded = { kind: 'pipe', id: lastPipe.id };
    this.selection = null;
    // 커서·방향을 대상 접속구로 넘긴다 — 바로 이어서 그린다.
    const prev = path[path.length - 2] || st.from;
    const last = path[path.length - 1];
    const dx = last.x - prev.x;
    const dy = last.y - prev.y;
    const dz = last.z - prev.z;
    const len = Math.hypot(dx, dy, dz) || 1;
    this.lastDirV = { x: dx / len, y: dy / len, z: dz / len };
    this.cmdAxis = Math.abs(dx) >= Math.abs(dy) && Math.abs(dx) >= Math.abs(dz) ? 'x'
      : (Math.abs(dz) >= Math.abs(dy) ? 'z' : 'y');
    this.cmdSign = (this.cmdAxis === 'x' ? dx : this.cmdAxis === 'z' ? dz : dy) < 0 ? -1 : 1;
    this.cmdRot = this.cmdRotFor(this.cmdAxis, this.cmdSign);
    this.setCmdBore(bore, true);
    this.setCmdCursor({ x: t.p.x, y: Math.max(0, t.p.y), z: t.p.z }, true);
    this.rebuild();
    this.setLinkMode(false);
    const nEl = (r.elbows || []).length;
    if (r.colCount > 0) {
      this.toast(`🔗 ${t.label}에 연결했습니다 · ${fmt(r.len)}m · ${bore}${nEl ? ` · 엘보 ${nEl}개` : ''} · ⚠ 장애물 ${r.colCount}곳과 겹칩니다(겹침 ${Math.round(r.colOverlap * 1000)}mm) — 우회할 길이 없는 형상입니다`, { type: 'err' });
    } else {
      this.toast(`🔗 ${t.label}에 연결했습니다 · ${fmt(r.len)}m · ${bore}${nEl ? ` · 엘보 ${nEl}개` : ''}`);
    }
  }

  // 보이는 것만 레이캐스트 — 집중 보기로 숨긴 배관·장비(또는 숨긴 구간)는 레이캐스트·터치 픽에서
  // 빠진다 (v121). Three.js Raycaster 는 visible=false 를 스스로 거르지 않으므로 직접 걸러 준다.
  raycastVisible(rc) {
    const out = [];
    if (!this.root) return out;
    const walk = (o) => {
      if (!o || o.visible === false) return;
      if (o.layers.test(rc.layers)) o.raycast(rc, out);
      const ch = o.children;
      for (let i = 0; i < ch.length; i += 1) walk(ch[i]);
    };
    const kids = this.root.children;
    for (let i = 0; i < kids.length; i += 1) walk(kids[i]);
    if (out.length > 1) out.sort((a, b) => a.distance - b.distance);
    return out;
  }

  // v143 — 가장 가까운 히트 하나만 필요한 경로(근접 확대 표면 찾기)용 레이캐스트.
  //  raycastVisible 처럼 모든 히트를 모아 정렬하지 않고, 최소 거리 하나만 추적한다.
  raycastNearest(rc) {
    const scratch = this._rcScratch || (this._rcScratch = []);
    const best = this._rcBest || (this._rcBest = { distance: Infinity, point: new THREE.Vector3(), object: null });
    best.distance = Infinity; best.object = null;
    if (!this.root) return null;
    const walk = (o) => {
      if (!o || o.visible === false) return;
      if (o.layers.test(rc.layers)) {
        scratch.length = 0;
        o.raycast(rc, scratch);
        for (let i = 0; i < scratch.length; i += 1) {
          const h = scratch[i];
          if (h.distance < best.distance) {
            best.distance = h.distance;
            best.point.copy(h.point);
            best.object = o;
          }
        }
      }
      const ch = o.children;
      for (let i = 0; i < ch.length; i += 1) walk(ch[i]);
    };
    const kids = this.root.children;
    for (let i = 0; i < kids.length; i += 1) walk(kids[i]);
    return best.distance < Infinity ? best : null;
  }

  // 광선이 실제로 맞은 것 중 가장 가까운 선택 대상(장비·배관).
  // 3D 화면 픽(노즐·작은 부속)이 눈앞의 물체를 가로채지 않게 하는 기준점이다(v80).
  firstPickHit(ray) {
    if (!this.root) return null;
    const hits = this.raycastVisible(ray);
    for (const h of hits) {
      let o = h.object;
      while (o && o !== this.root) {
        if (o.userData && o.userData.pick) {
          // point — 레이가 실제로 맞은 3D 좌표(끼인 플랜지 판별에 쓴다, v93)
          return {
            kind: o.userData.pick.kind, id: o.userData.pick.id,
            distance: h.distance, point: h.point ? { x: h.point.x, y: h.point.y, z: h.point.z } : null,
          };
        }
        o = o.parent;
      }
    }
    return null;
  }

  // 카메라에서 그 점으로 광선을 쏴, 그 점보다 앞(tol 이상)에서 장비·배관이 막고 있으면 가려진 것으로 본다.
  // 캔버스 루트에는 장비·배관만 들어 있어(치수선·라벨은 scene 쪽) 선이 가림으로 잘못 잡히지 않는다.
  portHidden(p, dist, tol) {
    if (!this.root) return false;
    const rc = this.pickRay || (this.pickRay = new THREE.Raycaster());
    const dir = new THREE.Vector3(p.x, p.y, p.z).sub(this.camera.position);
    const len = dir.length();
    if (len < 1e-4) return false;
    rc.set(this.camera.position, dir.normalize());
    rc.far = len + tol;         // 그 점보다 확실히 앞에서 막은 것만 본다
    rc.near = 0;
    const hits = this.raycastVisible(rc);
    return hits.some((h) => h.distance < dist - tol);
  }

  // 손가락으로 장비의 노즐 끝을 직접 눌렀는가 — 32px 안이고, 그 장비 본체 중심보다 그 노즐에
  // 더 가까운 경우에만 노즐 터치로 본다(본체를 눌러 장비를 고른 것과 구분).
  // equipNozzles()를 쓰는 장비 6종(펌프·열교환기·헤더·탱크·대형 원통탱크·사각 탱크)이 모두 같은 길을 쓴다.
  //
  // v80 — 화면 좌표만 보던 예전 판은 앞쪽 엘보·밸브를 누르면 그 뒤(카메라에서 더 먼) 장비의
  // 접합면·노즐이 32px 안에 투영되기만 하면 탭을 가져갔다. 사용자 제보(2026-11-27):
  //   "엘보를 선택하려는데 가까이 있는건 선택안되고 보이지도 않는 멀리있는게 선택되"
  //   이제 ① 손가락이 실제로 맞은 앞쪽 물체(firstHit)보다 뒤에 있으면 제외 ② 카메라에서
  //   그 끝이 다른 장비·배관에 가려져 있으면 제외 ③ 남은 후보가 여럿이면 화면 거리가 비슷할 때
  //   카메라에 가까운(앞에 보이는) 노즐을 고른다.
  nozzlePickAt(ev, radiusPx, firstHit) {
    if (!this.root) return null;
    const rect = this.renderer.domElement.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    const px = ev.clientX - rect.left;
    const py = ev.clientY - rect.top;
    const screen = (p) => {
      const v = new THREE.Vector3(p.x, p.y, p.z).project(this.camera);
      return { x: (v.x * 0.5 + 0.5) * rect.width, y: (-v.y * 0.5 + 0.5) * rect.height, z: v.z };
    };
    const cam = this.camera.position;
    // 가림 판정 여유 — 플랜지 두께·표면 오차만큼(8cm)은 앞으로 봐준다.
    const TOL = 0.08;
    // 화면에서 이만큼(px) 차이 나면 '비슷한 자리'로 보고 카메라에 가까운 쪽을 고른다.
    const PX_TIE = 8;
    let best = null;
    this.state.equipment.forEach((e) => {
      // 집중 보기로 숨긴 장비의 노즐·접합면은 찍히지 않는다 (v121)
      if (!this.focusSpecVisible('equipment', e.id)) return;
      // 엘보 — 끝면을 '노즐'로 집으면 몸통을 눌러도 설정창(회전)이 안 열린다. 엘보는 예전처럼
      //  몸통 탭 = 엘보 선택(aimAt이 출구로 커서를 놓는다) 그대로 둔다 (v1.0.21).
      if (e.type === 'elbow' || e.type === 'elbow45') return;
      // 노즐이 있는 장비는 노즐 끝, 티는 직진 양끝 + 분기 끝 — 둘 다 같은 방식으로 집는다.
      const list = equipPorts(e);
      if (!list.length) return;
      // 본체 중심 — nearestPick이 장비를 고를 때 쓰는 자리와 같다.
      // v99 — 티·캡은 **실제 중심(e.x, e.y, e.z)** 을 쓴다. 예전처럼 y + h/2로 잡으면 줌아웃에서
      // 본체 중심이 포트와 거의 같은 화면 자리에 겹쳐, 몸통을 톡 눌러도 32px 안의 포트가
      // 먼저 잡혀 설정창이 닫혔다(2026-12-06 사용자 캡처).
      // v100 — 니쁠·레듀샤·유니온도 같은 규칙: 몸통을 누르면 설정창(회전 등)이고,
      // 끝점(14px)을 정확히 찍고 몸통 중심보다 그 끝에 가까울 때만 포트로 잡는다.
      const finePick = e.type === 'tee' || e.type === 'cap' || FACE_PORT_TYPES.has(e.type);
      const body = screen(finePick
        ? { x: e.x, y: e.y || 0, z: e.z }
        : { x: e.x, y: (e.y || 0) + Math.min(0.4, (e.h || 0.3) * 0.5), z: e.z });
      if (body.z > 1 || body.z < -1) return;
      const bodyD = Math.hypot(body.x - px, body.y - py);
      // 이 장비 본체를 직접 눌렀으면 그 장비의 노즐 목을 누른 것으로 본다(노즐에서 이어 그리기).
      const sameEquip = !!firstHit && firstHit.kind === 'equipment' && firstHit.id === e.id;
      // 티·캡은 몸통을 누르면 **설정창(회전 등)을 여는 본체 선택**이다. 포트는 끝점을 14px 안에서
      // 정확히 찍고, 몸통 중심보다 그 끝에 더 가까울 때만 이어 그리기로 잡는다(v99).
      const portR = finePick ? Math.min(radiusPx, 14) : radiusPx;
      list.forEach((n) => {
        const s = screen(n.tip);
        if (s.z > 1 || s.z < -1) return;
        const d = Math.hypot(s.x - px, s.y - py);
        if (d > portR || d >= bodyD) return;
        const camDist = Math.hypot(n.tip.x - cam.x, n.tip.y - cam.y, n.tip.z - cam.z);
        // v93 — 배관이 이미 물려 있는 노즐은 그 배관이 조금 앞에서 레이에 맞는다. 맞은 물체가
        //  **이 노즐 끝 바로 곁(0.3m)** 이면 가려진 게 아니라 노즐을 눌렀다고 보고 선택을 받는다.
        const atNoz = !!(firstHit && firstHit.point
          && Math.hypot(firstHit.point.x - n.tip.x, firstHit.point.y - n.tip.y, firstHit.point.z - n.tip.z) < 0.3);
        // 손가락이 실제로 맞은 앞쪽 물체보다 뒤에 있는 노즐 — 앞의 엘보·배관에 가려졌으므로 제외.
        if (firstHit && !sameEquip && !atNoz && camDist > firstHit.distance + TOL) return;
        // 그 노즐 끝 자체가 다른 장비·배관 뒤에 숨어 있으면(탱크 뒤쪽 노즐 등) 제외.
        //  단, 손가락이 노즐 바로 곁을 맞았으면(atNoz) 그 배관은 이 노즐에 물린 것이라 통과시킨다.
        if (!atNoz && this.portHidden(n.tip, camDist, TOL)) return;
        if (!best) { best = { kind: 'equipment', id: e.id, nozzle: n, d, camDist }; return; }
        // 화면 거리가 비슷하면 카메라에 가까운 쪽(앞에 보이는 쪽)이 이긴다 — 멀리 있는 노즐이
        // 몇 픽셀 차이로 눈앞의 노즐을 가져가지 않게.
        if (d < best.d - PX_TIE || (Math.abs(d - best.d) <= PX_TIE && camDist < best.camDist)) {
          best = { kind: 'equipment', id: e.id, nozzle: n, d, camDist };
        }
      });
    });
    return best;
  }

  // 노즐 끝을 직접 눌렀을 때 — 그 장비를 고르고 그 노즐에서 바로 이어 그린다.
  // select()가 기본 노즐(펌프 OUT·나머지 첫 방향)로 잡은 커서를 aimAtNozzle()이 그 노즐 끝으로 덮는다.
  selectNozzle(id, n) {
    if (!n) return;
    this.selection = { kind: 'equipment', id };
    this.multiSel = [];
    this.multiMode = false;
    this.selTap = null;
    this.ensureVisibleInFocus('equipment', id);
    // v93 — 이 노즐 끝을 화면 가운데로. 장비 본체 중심으로 옮기면 큰 장비에서 노즐이
    //  화면 끄트머리로 밀려 보이지 않았다(사용자 `32700`·`32702`).
    this.focusAt = { x: n.tip.x, y: n.tip.y, z: n.tip.z };
    this.focusKey = null;
    this.refreshHighlight();
    this.renderProps();
    this.renderLists();
    // 바로 조이스틱·명령으로 이어 그릴 수 있게 속성 창은 접어 둔다(모바일에서 64dvh를 가리지 않게).
    const panel = $('#props');
    if (panel) panel.hidden = true;
    this.releaseOverlayEntry();
    this.aimAtNozzle(n);
    if (window.innerWidth <= 860) this.setDrawerOpen(false);
    if (this.fromCanvasTap) this.guardPropsFromGhostTap();
    const c = this.cmdCursor;
    this.toast(`📍 ${n.label || NOZZLE_LABELS[n.dir]} 노즐 ${n.bore}에서 이어 그립니다 · 커서 (${fmt(c.x)}, ${fmt(c.y)}, ${fmt(c.z)})m`);
  }

  // 손가락 터치가 작은 부속을 빗나가도 화면 기준 32px 안의 가장 가까운 것을 고른다.
  nearestPick(ev, radiusPx) {
    if (!this.root) return null;
    const rect = this.renderer.domElement.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    const px = ev.clientX - rect.left;
    const py = ev.clientY - rect.top;
    const v = new THREE.Vector3();
    const cam = this.camera.position;
    // 화면에서 이만큼(px) 차이 나면 '비슷한 자리'로 보고 카메라에 가까운 쪽을 고른다(v80).
    const PX_TIE = 8;
    let best = null;
    const test = (pick, x, y, z) => {
      v.set(x, y, z).project(this.camera);
      if (v.z > 1 || v.z < -1) return;
      const sx = (v.x * 0.5 + 0.5) * rect.width;
      const sy = (-v.y * 0.5 + 0.5) * rect.height;
      const d = Math.hypot(sx - px, sy - py);
      if (d > radiusPx) return;
      const camDist = Math.hypot(x - cam.x, y - cam.y, z - cam.z);
      if (!best || d < best.d - PX_TIE
        || (Math.abs(d - best.d) <= PX_TIE && camDist < best.camDist)) {
        best = { pick, d, camDist };
      }
    };
    this.state.equipment.forEach((e) => {
      if (!this.focusSpecVisible('equipment', e.id)) return;   // 숨긴 장비는 픽 대상에서 뺀다 (v121)
      test({ kind: 'equipment', id: e.id }, e.x, e.y + Math.min(0.4, (e.h || 0.3) * 0.5), e.z);
    });
    this.state.pipes.forEach((p) => {
      if (!this.focusSpecVisible('pipe', p.id)) return;        // 숨긴 배관은 픽 대상에서 뺀다 (v121)
      const pts = p.points || [];
      if (!pts.length) return;
      const pick = { kind: 'pipe', id: p.id };
      pts.forEach((q) => test(pick, q.x, q.y, q.z));
      for (let i = 1; i < pts.length; i += 1) {
        const a = pts[i - 1], b = pts[i];
        test(pick, (a.x + b.x) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2);
      }
    });
    return best ? best.pick : null;
  }

  // ── 패널 렌더 ────────────────────────────────────────────
  renderLists() {
    const eqList = $('#eqList');
    eqList.innerHTML = '';
    if (!this.state.equipment.length) {
      eqList.innerHTML = '<li class="empty">장비가 없습니다. 위 버튼으로 추가하세요.</li>';
    }
    this.state.equipment.forEach((e) => {
      const li = document.createElement('li');
      if (this.selection && this.selection.kind === 'equipment' && this.selection.id === e.id) li.classList.add('active');
      li.innerHTML = `<span class="dot" style="background:${esc(e.color)}"></span>
        <span class="nm">${esc(e.name)}</span>
        <span class="meta">${EQUIP_TYPES[e.type].short}</span>`;
      li.addEventListener('click', () => this.select('equipment', e.id));
      eqList.appendChild(li);
    });
    $('#eqCount').textContent = String(this.state.equipment.length);

    const pipeList = $('#pipeList');
    pipeList.innerHTML = '';
    if (!this.state.pipes.length) {
      pipeList.innerHTML = '<li class="empty">배관이 없습니다. 3D에서 그려보세요.</li>';
    }
    this.state.pipes.forEach((p) => {
      const li = document.createElement('li');
      if (this.selection && this.selection.kind === 'pipe' && this.selection.id === p.id) li.classList.add('active');
      // 배관에 고른 색(spec.color)이 있으면 목록 점도 그 색으로 — 라인 구분이 한눈에 (v114)
      const col = p.color || (MATERIALS[p.material] || MATERIALS.carbon).color;
      li.innerHTML = `<span class="dot" style="background:${col}"></span>
        <span class="nm">${esc(p.name)}</span>
        <span class="meta">${p.bore}</span>`;
      li.addEventListener('click', () => this.select('pipe', p.id));
      pipeList.appendChild(li);
    });
    $('#pipeCount').textContent = String(this.state.pipes.length);
  }

  renderProps() {
    const panel = $('#props');
    const spec = this.getSelectedSpec();
    if (!spec) {
      panel.hidden = true;
      this.focusKey = null;
      this.hideEndPick();
      this.releaseOverlayEntry();
      if (this.twoD && this.mode !== '3d') this.positionTwoPad();   // v134 — 속성 창을 닫으면 2D 바 복귀(모바일)
      return;
    }
    const wasHidden = panel.hidden;
    panel.hidden = false;
    // v139 — 모바일 바텀시트: 속성 창이 열리면 ≡ 도구 서랍이 열려 있을 때 자동으로 닫아 겹침을 막는다(`#48057`).
    if (wasHidden && this.isMobileLayout()) {
      const dr = $('#drawer');
      if (dr && dr.classList.contains('open')) this.setDrawerOpen(false);
    }
    if (wasHidden && this.twoD && this.mode !== '3d') this.positionTwoPad();   // v134 — 속성 창이 열리면 2D 바가 겹치지 않게
    // 속성 창을 열 때 다른 곳(명령창 등)에 잡혀 있던 초점은 놓아 준다.
    // 창 안의 입력칸에는 자동 초점을 주지 않는다 — 사용자가 그 칸을 직접 눌렀을 때만 키보드가 뜬다.
    this.blurForeignInput();
    this.syncOverlayEntry();
    // 창이 막 열렸으면 3D 탭의 후속 click(고스트 클릭)이 입력칸을 건드리지 못하게 잠근다.
    if (wasHidden) this.guardPropsFromGhostTap();
    const body = $('#propBody');
    // v148 — 이동 버튼 등으로 속성 창을 다시 그려도 스크롤이 아래로 밀리지 않게, 그리기 전 스크롤을
    // 기억해 두고 다시 그린 직후와 다음 프레임에 그대로 되돌린다(줄 수 변화로 생기는 스크롤 앵커링·포커스 점프 차단).
    const prevScroll = (!wasHidden && body) ? body.scrollTop : null;
    const keepScroll = () => {
      if (prevScroll == null) return;
      body.scrollTop = prevScroll;
      requestAnimationFrame(() => { if ($('#propBody') === body) body.scrollTop = prevScroll; });
    };

    // ☑️ 여러 개를 골랐으면 — 고른 것 목록 + 한 번에 이동·복사·삭제 (v73)
    if (this.selectionList().length > 1) {
      const n = this.selectionList().length;
      $('#propBadge').textContent = `함께 선택 ${n}`;
      body.innerHTML = this.multiPropsHtml();
      keepScroll();
      this.fitPanelsToView();
      this.focusSelectedInView();
      return;
    }

    if (spec.kind === 'equipment' || this.state.equipment.includes(spec)) {
      $('#propBadge').textContent = EQUIP_TYPES[spec.type].label;
      body.innerHTML = `
        ${this.selToolsRow()}
        <label class="field">이름<input type="text" data-f="name" value="${esc(spec.name)}"></label>
        <label class="field">📝 메모<input type="text" data-f="memo" maxlength="160" data-memo="1"
          placeholder="예: 기존 배관 / 철거 예정" value="${esc(spec.memo || '')}"
          title="이 부속·장비에 메모를 달면 3D 화면에 📝 라벨로 항상 표시됩니다"></label>
        ${this.colorField(spec)}
        ${this.rot3Field(spec)}
        ${this.gaugeHeadFields(spec)}
        ${this.nippleThreadFields(spec)}
        ${this.movFields(spec)}
        ${this.boreFields(spec)}
        ${this.connField(spec)}
        ${this.axisField(spec)}
        ${this.handleFields(spec)}
        ${spec.type === 'hx' ? `
        <div class="prop-section">헤드 타입</div>
        <div class="field-row">
          <label class="field">타입<select data-f="hxType">
            ${HX_TYPES.map((k) => `<option value="${k}"${hxTypeOf(spec) === k ? ' selected' : ''}>${HX_TYPE_LABELS[k]}</option>`).join('')}
          </select></label>
          <label class="field">지금<span class="readonly">${HX_TYPE_DESC[hxTypeOf(spec)]}</span></label>
        </div>` : ''}
        ${spec.type === 'pump' ? `
        <div class="prop-section">펌프 모양</div>
        <label class="field">모양<select data-f="pumpType">
          ${PUMP_TYPES.map((k) => `<option value="${k}"${pumpTypeOf(spec) === k ? ' selected' : ''}>${PUMP_TYPE_LABELS[k]}</option>`).join('')}
        </select></label>
        <p class="hint">지금 — <b>${PUMP_TYPE_LABELS[pumpTypeOf(spec)]}</b> · ${PUMP_TYPE_DESC[pumpTypeOf(spec)]}</p>` : ''}
        ${this.nozzleFields(spec)}
        ${this.teeFields(spec)}
        ${this.portFields(spec)}
        ${this.nearFlangeRow(spec)}
        ${this.copyPasteRow(spec)}
        <div class="prop-section">위치 (m)</div>
        <div class="prop-grid3">
          <label class="field">X<input type="number" step="0.1" data-f="x" value="${fmt(spec.x)}"></label>
          <label class="field">높이<input type="number" step="0.1" data-f="y" value="${fmt(spec.y)}"></label>
          <label class="field">Z<input type="number" step="0.1" data-f="z" value="${fmt(spec.z)}"></label>
        </div>
        ${(spec.type === 'elbow' || spec.type === 'elbow45') ? `
        <div class="prop-section">방향 (배관에 맞춤)</div>
        <p class="hint">${Array.isArray(spec.inDir)
    ? `진입 ${spec.inDir.join(', ')} → 진출 ${(spec.outDir || []).join(', ')} — 회전값을 바꾸면 도면 축 기준으로 다시 놓입니다.`
    : '회전값(도)으로만 놓인 엘보입니다. 배관을 이어 그리면 방향이 자동으로 맞춰집니다.'}</p>` : ''}
        <div class="prop-section">크기 (m)</div>
        <div class="prop-grid3">
          <label class="field">가로<input type="number" step="${sizeStep(spec)}" min="${sizeMin(spec)}" data-f="w" value="${fmtSize(spec.w)}"></label>
          <label class="field">높이<input type="number" step="${sizeStep(spec)}" min="${sizeMin(spec)}" data-f="h" value="${fmtSize(spec.h)}"></label>
          <label class="field">폭<input type="number" step="${sizeStep(spec)}" min="${sizeMin(spec)}" data-f="d" value="${fmtSize(spec.d)}"></label>
        </div>
        ${this.movePanelHtml()}
        <div class="prop-section">회전</div>
        <div class="field-row">
          <label class="field">회전(°)<input type="number" step="15" data-f="rot" value="${fmt(spec.rot)}"></label>
        </div>
        ${Array.isArray(spec.dir) ? `
        <p class="hint">배관 축 정렬 — 진행 방향 (${spec.dir.join(', ')})에 맞춰 원판·바디가 배관에 수직으로 서 있습니다. 회전값을 바꾸면 도면 축 기준(수평)으로 다시 놓입니다.</p>` : ''}
        ${this.portActionsRow(spec)}
        <div class="prop-actions">
          <button class="btn small ghost" data-act="ground">바닥에</button>
          <button class="btn small ghost" data-act="dup">복제</button>
          <button class="btn small danger" data-act="del">삭제</button>
        </div>`;
      keepScroll();
    } else {
      $('#propBadge').textContent = '배관 ' + spec.bore;
      // 어느 끝에서 이어 그릴지 — 열린 끝을 먼저 잡고, 🔁로 반대쪽도 고를 수 있다 (v76).
      const endSide = this.pipePrefEnd(spec);
      const sOpen = !this.pipeEndAttached(spec, 'start');
      const eOpen = !this.pipeEndAttached(spec, 'end');
      const rows = spec.points.map((p, i) => `
        <div class="pt-row">
          <span class="idx">${i + 1}</span>
          <input type="number" step="0.1" data-pt="${i}" data-ptf="x" value="${fmt(p.x)}">
          <input type="number" step="0.1" data-pt="${i}" data-ptf="y" value="${fmt(p.y)}">
          <input type="number" step="0.1" data-pt="${i}" data-ptf="z" value="${fmt(p.z)}">
          <button class="del" data-act="rmpt" data-i="${i}" title="점 삭제">✕</button>
        </div>`).join('');
      body.innerHTML = `
        ${this.selToolsRow()}
        ${this.dimQuickHtml(spec)}
        <label class="field">이름<input type="text" data-f="name" value="${esc(spec.name)}"></label>
        <div class="field-row">
          <label class="field">구경<select data-f="bore">
            ${Object.keys(BORES).map((b) => `<option value="${b}"${b === spec.bore ? ' selected' : ''}>${b} (${BORES[b].mm}mm)</option>`).join('')}
          </select></label>
          <label class="field">재질<select data-f="material">
            ${Object.keys(MATERIALS).map((m) => `<option value="${m}"${m === spec.material ? ' selected' : ''}>${MATERIALS[m].label}</option>`).join('')}
          </select></label>
        </div>
        ${this.connField(spec)}
        ${this.colorField(spec)}
        <label class="field">📝 메모<input type="text" data-f="memo" maxlength="160" data-memo="1"
          placeholder="예: 냉수 공급 메인 / 기존 배관" value="${esc(spec.memo || '')}"
          title="배관에 메모를 달면 3D 화면에 📝 라벨로 항상 표시됩니다"></label>
        <div class="pipe-summary">길이 ${fmt(pipeLength(spec.points))} m · 점 ${spec.points.length}개</div>
        ${this.cutListHtml(spec)}
        ${this.movePanelHtml()}
        <div class="prop-section">포인트 (X / 높이 Y / Z)</div>
        <div class="pt-head"><span>#</span><span>X</span><span>Y</span><span>Z</span><span></span></div>
        <div class="pt-list">${rows}</div>
        <div class="prop-actions pipe-actions">
          <button class="btn small accent" data-act="from">📍 ${endSide === 'start' ? '시작점' : '끝점'}에서 이어 그리기</button>
          <button class="btn small ghost" data-act="fromend"
            title="이어 그릴 끝을 반대쪽(시작점↔끝점)으로 바꿉니다">🔁 반대쪽 끝</button>
          <button class="btn small accent" data-act="insert"
            title="이 배관을 가운데에서 둘로 나누고 티·밸브·부속을 같은 관경으로 끼워 넣습니다">✂️ 중간에 끼워넣기</button>
        </div>
        <p class="hint">시작점 ${sOpen ? '열림' : '연결됨'} · 끝점 ${eOpen ? '열림' : '연결됨'} — 열린 끝을 먼저 잡고, 🔁로 반대쪽 끝을 고릅니다.</p>
        ${this.copyPasteRow(spec)}
        <div class="prop-actions">
          <button class="btn small ghost" data-act="addpt">점 추가</button>
          <button class="btn small danger" data-act="del">배관 삭제</button>
        </div>`;
      keepScroll();
    }
    // 지금 이어 그릴 끝에 미리보기 링을 띄운다 — 양쪽 다 열렸거나 반대쪽을 골랐을 때 눈에 보이게 (v76).
    if (Array.isArray(spec.points)) this.showEndPick(spec, this.pipePrefEnd(spec));
    else this.hideEndPick();
    // 화면이 확대된 상태에서 창을 열어도 잘리지 않게 보이는 영역에 맞춘다.
    this.fitPanelsToView();
    // 시트에 가리지 않게 고른 것을 남은 3D 영역 한가운데로 (v67 `31583`).
    this.focusSelectedInView();
  }

  // ── ✂️ 치수 수정 (속성 창 맨 위 · v122) ────────────────────────────────
  //  사용자 요청(2026-12-16): "배관을 선택했을 때 맨 위에서 바로 치수(mm)를 고칠 수 있게" —
  //  현장에서 가장 많이 쓰는 기능인데 지금까지는 창을 내려야 했다.
  //  · 3D 치수 말풍선은 보기 전용이 되었으므로(탭 통과), 치수 수정은 여기와 직관 절단 목록에서 한다.
  //  · 지금 탭한 구간(selTap)을 기본으로 고른다 — 긴 배관에서 고치려는 구간이 바로 뜼다.
  dimQuickSegIndex(spec) {
    const pts = (spec && spec.points) || [];
    if (pts.length < 2) return 0;
    const n = pts.length - 1;
    const chosen = Number(this.dimQuickSeg);
    if (this.dimQuickPipe === spec.id && Number.isInteger(chosen) && chosen >= 1 && chosen <= n) return chosen;
    const t = this.selTap && this.selTap.kind === 'pipe' && this.selTap.id === spec.id ? this.selTap.point : null;
    if (!t || pts.length < 3) return 1;
    let best = 1;
    let bd = Infinity;
    for (let i = 1; i <= n; i += 1) {
      const a = pts[i - 1], b = pts[i];
      const vx = b.x - a.x, vy = b.y - a.y, vz = b.z - a.z;
      const L2 = vx * vx + vy * vy + vz * vz;
      let u = L2 > 1e-9 ? ((t.x - a.x) * vx + (t.y - a.y) * vy + (t.z - a.z) * vz) / L2 : 0;
      u = Math.max(0, Math.min(1, u));
      const d = Math.hypot(t.x - (a.x + vx * u), t.y - (a.y + vy * u), t.z - (a.z + vz * u));
      if (d < bd) { bd = d; best = i; }
    }
    return best;
  }

  dimQuickHtml(spec) {
    const pts = (spec && spec.points) || [];
    if (pts.length < 2) return '';
    const n = pts.length - 1;
    const seg = this.dimQuickSegIndex(spec);
    const a = pts[seg - 1], b = pts[seg];
    if (!a || !b) return '';
    const cen = Math.round(Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z) * 1000);
    const s = this.segCutInfo(spec, seg);
    const cut = s && s.cut > 0.0005 ? Math.round(s.cut * 1000) : null;
    const fits = (s && s.fa && s.fb && s.fa.label === s.fb.label && Math.abs(s.fa.std - s.fb.std) < 0.0005)
      ? `${s.fa.label} ${Math.round(s.fa.std * 1000)}×2`
      : [s && s.fa, s && s.fb].filter(Boolean).map((f) => `${f.label} ${Math.round(f.std * 1000)}`).join(' + ');
    const opts = [];
    for (let i = 1; i <= n; i += 1) {
      const p0 = pts[i - 1], p1 = pts[i];
      const mm = Math.round(Math.hypot(p1.x - p0.x, p1.y - p0.y, p1.z - p0.z) * 1000);
      opts.push(`<option value="${i}"${i === seg ? ' selected' : ''}>${i}구간 · ${mm.toLocaleString()}mm</option>`);
    }
    return `
        <div class="prop-section dim-quick-title">✂️ 치수 수정 (mm)</div>
        <div class="dim-quick">
          ${n > 1 ? `<select class="dim-quick-seg" data-dimsel title="고칠 구간을 고릅니다">${opts.join('')}</select>` : '<span class="dim-quick-seg one">1구간</span>'}
          <label class="dim-quick-in">
            <input type="number" inputmode="numeric" step="10" min="50" data-dimseg="${seg}"
              value="${cen}" aria-label="${seg}번 구간 치수(mm)">
            <span>mm</span>
          </label>
          <button class="btn small accent dim-quick-apply" data-act="dimapply">적용</button>
        </div>
        <p class="hint dim-quick-sub">중심선 ${cen.toLocaleString()}mm${cut != null ? ` · 직관 ${cut.toLocaleString()}mm` : ''}${fits ? ` · ${fits}` : ''}</p>`;
  }

  // 속성 창 맨 위 입력값을 적용 — 그 구간 끝과 뒤로 이어진 배관·장비가 따라 움직인다.
  applyDimQuick(input) {
    const spec = this.getSelectedSpec();
    if (!spec || !Array.isArray(spec.points)) return;
    const el = input || $('#propBody [data-dimseg]');
    if (!el) return;
    const seg = Number(el.dataset.dimseg);
    const mm = parseFloat(el.value);
    const r = this.resizeSegment(spec.id, seg, mm);
    if (!r || !r.ok) {
      this.toast(r && r.reason === 'range'
        ? '길이는 50 ~ 100000mm 사이 숫자로 넣어 주세요.'
        : '길이를 잴 수 없는 구간입니다.', { type: 'err' });
      if (r && r.reason === 'range') el.focus();
      return;
    }
    this.dimQuickPipe = spec.id;
    this.dimQuickSeg = seg;
    if (r.changed) this.toast(`치수 수정 · ${r.oldMm} → ${r.newMm}mm${r.fit ? ` · ${r.fit}` : ''}`);
    this.renderProps();
  }

  // ☑️ 여러 개 선택 · 🔗 연결된 것 모두 · 👁️ 집중 보기 — 속성 창 맨 위 (v73 · v121)
  selToolsRow() {    const n = this.selectionList().length;
    const f = this.focusView;
    const focusBtns = n > 1
      ? `<button class="noz-chip${f && f.mode === 'picked' ? ' on' : ''}" data-act="focuspicked"
            title="지금 고른 것들만 남기고 나머지 배관·부속은 숨깁니다">👁️ 고른 것만 보기</button>
          <button class="noz-chip${f && f.mode === 'isolate' ? ' on' : ''}" data-act="focusisolate"
            title="고른 것에 이어진 한 가닥만 남기고 나머지 배관·소형 부속은 숨깁니다 (큰 장비는 그대로)">👁️ 이 배관만 보기</button>
          <button class="noz-chip${f && f.mode === 'near' ? ' on' : ''}" data-act="focusnear"
            title="고른 곳 주변 ±2칸만 남기고 나머지 긴 배관·다른 배관은 숨깁니다">🔍 주변만 보기</button>`
      : `<button class="noz-chip${f && f.mode === 'isolate' ? ' on' : ''}" data-act="focusisolate"
            title="이 배관·부속에 이어진 한 가닥만 남기고 다른 배관·소형 부속은 숨깁니다 (화면에서 안 찍힘 · 큰 장비는 그대로)">👁️ 이 배관만 보기</button>
          <button class="noz-chip${f && f.mode === 'near' ? ' on' : ''}" data-act="focusnear"
            title="고른 곳 주변 ±2칸만 남기고 나머지 긴 배관·다른 배관은 숨깁니다 (칸 수는 위 배너에서 ±1칸)">🔍 주변만 보기</button>`;
    return `
        <div class="noz-presets sel-tools">
          <button class="noz-chip${this.multiMode ? ' on' : ''}" data-act="multitoggle"
            aria-pressed="${this.multiMode ? 'true' : 'false'}"
            title="켜면 3D에서 다른 장비·부속·배관을 톡톡 눌러 함께 고릅니다">☑️ 여러 개 선택</button>
          <button class="noz-chip" data-act="linkall"
            title="고른 것에 이어져 있는 밸브·배관·엘보를 줄줄이 함께 고릅니다">🔗 연결된 것 모두</button>
          ${n === 2 ? `<button class="noz-chip accent" data-act="join2"
            title="고른 두 개의 가장 가까운 접속구(배관 끝·엘보 면·티 포트·밸브 면·노즐 끝)를 0.000m로 딱 붙입니다">🔗 이어붙이기</button>` : ''}
          ${focusBtns}
          ${f ? `<button class="noz-chip" data-act="focusclear"
            title="숨겼던 배관·장비를 모두 다시 보여 줍니다">👁️ 전체 보기</button>` : ''}
        </div>
        ${this.multiMode ? `<p class="hint">켜짐 — 3D에서 다른 장비·부속·배관을 톡톡 누르면 함께 골라집니다(지금 ${n}개).</p>` : ''}`;
  }

  // ↔️ 위치 이동 — 장비·부속·배관이 모두 같은 패널을 쓴다.
  // v73: 배관도 통째로 이동 + 보폭에 50mm 추가(10·50·100·500·1000mm).
  movePanelHtml() {
    const steps = [10, 50, 100, 500, 1000];
    const cur = steps.includes(this.moveStep) ? this.moveStep : 500;
    const n = this.selectionList().length;
    const spec = this.getSelectedSpec();
    const isPipe = !!(spec && Array.isArray(spec.points));
    const lead = n > 1
      ? `고른 ${n}개가 같은 거리만큼 함께 움직입니다`
      : (isPipe ? '배관의 모든 점이 통째로 움직입니다' : '방향 버튼 한 번에 보폭만큼 움직입니다');
    return `
        <div class="prop-section">${n > 1 ? `↔️ 같이 이동 (${n}개)` : '↔️ 위치 이동'}</div>
        <div class="noz-presets move-pad">
          <button class="noz-chip" data-act="mv" data-axis="x" data-sign="-1" title="왼쪽으로">←</button>
          <button class="noz-chip" data-act="mv" data-axis="x" data-sign="1" title="오른쪽으로">→</button>
          <button class="noz-chip" data-act="mv" data-axis="z" data-sign="1" title="앞으로">앞</button>
          <button class="noz-chip" data-act="mv" data-axis="z" data-sign="-1" title="뒤로">뒤</button>
          <button class="noz-chip" data-act="mv" data-axis="y" data-sign="1" title="위로">↑</button>
          <button class="noz-chip" data-act="mv" data-axis="y" data-sign="-1" title="아래로">↓</button>
        </div>
        <div class="noz-presets move-steps">
          ${steps.map((mm) => `<button class="noz-chip${cur === mm ? ' on' : ''}"
            data-act="mvstep" data-mm="${mm}">${mm}mm</button>`).join('')}
          <button class="noz-chip${this.moveDrag ? ' on' : ''}" data-act="mvdrag"
            title="켜면 3D 바닥을 손가락으로 끌어 옮깁니다">✋ 드래그 이동</button>
          <button class="noz-chip${this.magnetSnap ? ' on' : ''}" data-act="magnet"
            aria-pressed="${this.magnetSnap ? 'true' : 'false'}"
            title="옮긴 배관·부속의 접합면이 60mm 안에 오면 0.0mm로 붙이고, 15mm 안 미세 어긋남은 중심축을 자동으로 맞춥니다">🧲 자석</button>
          <button class="noz-chip" data-act="alignsnap"
            title="고른 배관·부속을 60mm 안에서 가장 가까운 접합면·중심축에 0.0mm로 바로 맞춥니다">🧲 맞춤</button>
          <button class="noz-chip${this.pickAlignMode && this.pickAlignKind === 'y' ? ' on' : ''}" data-act="pickaligny"
            aria-pressed="${this.pickAlignMode && this.pickAlignKind === 'y' ? 'true' : 'false'}"
            title="고른 배관·부속의 높이(Y)만 3D에서 톡 누른 대상의 중심 높이에 0.0mm로 맞춥니다 (X·Z 유지)">↕️ 높이 맞춤</button>
          <button class="noz-chip${this.pickAlignMode && this.pickAlignKind !== 'y' && this.pickAlignKind !== 'all' ? ' on' : ''}" data-act="pickalign"
            aria-pressed="${this.pickAlignMode && this.pickAlignKind !== 'y' && this.pickAlignKind !== 'all' ? 'true' : 'false'}"
            title="고른 배관·부속을 3D에서 다른 배관·부속을 톡 눌러 그 중심선·포트 축에 0.0mm 수평(X·Z) 일직선으로 맞춥니다 (Y 유지)">↔️ 좌우 맞춤</button>
          <button class="noz-chip${this.pickAlignMode && this.pickAlignKind === 'all' ? ' on' : ''}" data-act="pickalign3d"
            aria-pressed="${this.pickAlignMode && this.pickAlignKind === 'all' ? 'true' : 'false'}"
            title="고른 배관·부속의 높이(Y)와 수평(X·Z) 어긋남을 한 번에 맞춰 가상 연장선이 바로 초록색(#4ade80)이 되게 합니다">🎯 전체 일직선</button>
        </div>
        ${this.pickAlignMode ? `<p class="hint pick-align-hint">${{ y: '↕️ 높이 맞춤', xz: '↔️ 좌우 맞춤', all: '🎯 전체 일직선' }[this.pickAlignKind || 'xz']} — 3D에서 맞출 배관·부속을 톡 누르세요 · 다시 누르거나 ESC·빈 곳을 누르면 취소</p>` : ''}
        <p class="hint mv-readout">${lead} · 보폭 <b>${cur}mm</b>${this.lastMove ? ` · 지난 이동 ${this.lastMove}` : ''}</p>`;
  }

  // ☑️ 여러 개를 골랐을 때의 속성 창 — 고른 것 목록과 한 번에 이동·복사·삭제.
  multiPropsHtml() {
    const items = this.selectedSpecs();
    const n = items.length;
    const rows = items.map(({ sel, spec }, i) => {
      const isPipe = Array.isArray(spec.points);
      const type = isPipe
        ? `배관 ${spec.bore}`
        : (EQUIP_TYPES[spec.type] ? EQUIP_TYPES[spec.type].label : String(spec.type));
      const col = isPipe
        ? (spec.color || (MATERIALS[spec.material] || MATERIALS.carbon).color)
        : (spec.color || '#8a939c');
      return `
        <div class="sel-row">
          <span class="idx">${i + 1}</span>
          <span class="dot" style="background:${esc(col)}"></span>
          <span class="nm">${esc(spec.name)}</span>
          <span class="meta">${esc(type)}</span>
          <button class="del only" data-act="selonly" data-kind="${sel.kind}" data-id="${esc(spec.id)}"
            title="이것만 따로 고치기">고치기</button>
          <button class="del" data-act="selremove" data-kind="${sel.kind}" data-id="${esc(spec.id)}"
            title="선택에서 빼기">✕</button>
        </div>`;
    }).join('');
    return `
        ${this.selToolsRow()}
        ${this.multiColorField()}
        ${this.movePanelHtml()}
        <div class="prop-section">고른 것 ${n}개</div>
        <div class="sel-list">${rows}</div>
        <div class="prop-actions">
          <button class="btn small ghost" data-act="copyall">📋 ${n}개 복사</button>
          <button class="btn small ghost" data-act="paste">📌 붙여넣기</button>
        </div>
        <div class="prop-actions">
          <button class="btn small ghost" data-act="selclear">선택 비우기</button>
          <button class="btn small danger" data-act="delall">🗑️ ${n}개 삭제</button>
        </div>`;
  }

  // 선택 목록에서 하나 빼기 — 주 선택이 빠지면 나머지 첫째가 주 선택이 된다.
  removeFromSelection(kind, id) {
    const key = `${kind}:${id}`;
    if (this.selection && `${this.selection.kind}:${this.selection.id}` === key) {
      if (!this.multiSel.length) { this.clearSelection(); return; }
      this.selection = this.multiSel.shift();
    } else {
      this.multiSel = this.multiSel.filter((s) => `${s.kind}:${s.id}` !== key);
    }
    this.multiMode = this.selectionList().length > 1;
    this.refreshHighlight();
    this.refreshDims();
    this.renderProps();
    this.renderLists();
  }

  // 목록의 한 줄을 '이것만' 고치기 — 다중 선택을 풀고 그 하나만 연다.
  selectOnly(kind, id) {
    this.multiSel = [];
    this.multiMode = false;
    this.select(kind, id);
  }

  // 📋 여러 개 한꺼번에 복사 — 붙여넣으면 한 벌이 옆으로 그대로 선다.
  copyAllSelected() {
    const items = this.selectedSpecs();
    if (!items.length) return;
    this.clipboard = {
      kind: 'group',
      id: items[0].sel.id,
      specs: items.map(({ sel, spec }) => ({ kind: sel.kind, spec: JSON.parse(JSON.stringify(spec)) })),
    };
    this.renderProps();
    this.toast(`📋 ${items.length}개 복사됨 — [📌 붙여넣기]로 한 벌 더 놓으세요.`);
  }

  // 레듀샤·티는 1차/2차 관경을 속성 패널에서 바꿀 수 있다 (바꾸면 길이도 실제 관경에 맞춰 다시 잡는다).
  boreFields(spec) {
    const isElbow = spec.type === 'elbow' || spec.type === 'elbow45';
    if (spec.type !== 'reducer' && spec.type !== 'tee' && !isElbow && !isBoreSized(spec.type)) return '';
    const opts = (cur) => Object.keys(BORES).map((b) =>
      `<option value="${b}"${b === cur ? ' selected' : ''}>${b} (${BORES[b].mm}mm)</option>`).join('');
    // 밸브·피팅 — 관경을 바꾸면 몸체·플랜지·핸들 크기가 그 외경 비율로 다시 잡힌다.
    if (isBoreSized(spec.type)) {
      const bore = BORES[spec.bore] ? spec.bore : SIZE_REF_BORE;
      const wallFit = spec.mount === 'side' && (spec.type === 'socket' || spec.type === 'nipple');
      const dimTxt = spec.type === 'socket'
        ? `소켓 Ø${Math.round(socketDims(bore).od * 1000)}mm · 길이 ${Math.round(socketDims(bore).len * 1000)}mm`
        : `${BORES[bore].mm}mm`;
      return `
        <div class="prop-section">${wallFit ? '분기 관경 (외벽 용접)' : '달린 배관 관경'}</div>
        <div class="field-row">
          <label class="field">관경<select data-f="bore">${opts(bore)}</select></label>
          <label class="field">${spec.type === 'socket' ? '소켓 외경' : '배관 외경'}<span class="readonly" title="${wallFit ? '외벽에 꽂는 소켓·니쁠의 관경 — 달린 모체 배관 관경과 별개입니다' : '이 관경에 비례해 밸브 몸체·핸들 크기가 정해집니다'}">${dimTxt}</span></label>
        </div>`;
    }
    if (isElbow) {
      const d = elbowDims(spec.type, spec.bore || '100A');
      return `
        <div class="prop-section">관경 · 곡률</div>
        <div class="field-row">
          <label class="field">관경<select data-f="bore">${opts(spec.bore || '100A')}</select></label>
          <label class="field">곡률 반경<span class="readonly" title="긴 반경 엘보(1.5D)">${fmt(d.R)} m</span></label>
        </div>`;
    }
    const tee = spec.type === 'tee';
    return `
        <div class="prop-section">${tee ? '주배관 · 분기 관경 (이경 티)' : '1차 · 2차 관경'}</div>
        <div class="field-row">
          <label class="field">${tee ? '주배관' : '1차'}<select data-f="bore1">${opts(spec.bore1 || '100A')}</select></label>
          <label class="field">${tee ? '분기' : '2차'}<select data-f="bore2">${opts(spec.bore2 || '50A')}</select></label>
        </div>`;
  }

  // ── 회전해도 연결면 유지 ────────────────────────────────────────────────
  // 회전 버튼은 부속을 제 중심으로 돌리므로, 아래에 딱 붙어 있던 면이 공중으로 떠 버린다.
  // (2026-11-25 `31585` 캡처 — 수직 게이트밸브 위 티가 20cm 떠 버렸다)
  //  · 회전 전: 지금 닿아 있는 접속면(플랜지 면·티 접속구·엘보 다리 끝)과 그 상대 점을 기억
  //  · 회전 뒤: 같은 면이 그 점에 0mm로 다시 앉도록 중심(x·y·z)만 옮긴다(자세는 그대로)
  connectionAnchor(spec) {
    const faces = equipConnectFaces(spec);
    if (!faces.length) return null;
    const pts = [];
    this.state.equipment.forEach((e) => {
      if (!e || e.id === spec.id) return;
      equipPorts(e).forEach((n) => pts.push({ x: n.tip.x, y: n.tip.y, z: n.tip.z, ax: n.axis || null }));
    });
    // 배관 점 — 끝·꼭짓점. 이웃 점에서 이 점으로 향하는 방향이 그 면의 바깥 법선이 된다.
    this.state.pipes.forEach((pl) => {
      const q = pl.points || [];
      q.forEach((pt, i) => {
        const nb = i === 0 ? q[1] : q[i - 1];
        let ax = null;
        if (nb) {
          const dx = pt.x - nb.x, dy = pt.y - nb.y, dz = pt.z - nb.z;
          const l = Math.hypot(dx, dy, dz);
          if (l > 1e-6) ax = { x: dx / l, y: dy / l, z: dz / l };
        }
        pts.push({ x: pt.x, y: pt.y, z: pt.z, ax });
      });
    });
    let best = null;
    faces.forEach((f) => {
      pts.forEach((q) => {
        const d = Math.hypot(f.tip.x - q.x, f.tip.y - q.y, f.tip.z - q.z);
        if (d > 0.16) return;                       // 닿아 있다고 볼 거리
        if (!best || d < best.d) best = { d, nid: f.nid, point: { x: q.x, y: q.y, z: q.z }, ax: q.ax };
      });
    });
    return best;
  }

  // 접합면이 배관·장비에 물려 있는 개수 — 양쪽이 다 물린 인라인 부속은 제자리 회전할 수 없다(v98).
  matedFaceCount(spec) {
    const faces = equipConnectFaces(spec);
    if (!faces.length) return 0;
    const pts = [];
    this.state.equipment.forEach((e) => {
      if (!e || e.id === spec.id) return;
      equipPorts(e).forEach((n) => pts.push({ x: n.tip.x, y: n.tip.y, z: n.tip.z }));
    });
    this.state.pipes.forEach((pl) => (pl.points || []).forEach((pt) => pts.push(pt)));
    let n = 0;
    faces.forEach((f) => {
      if (pts.some((q) => Math.hypot(f.tip.x - q.x, f.tip.y - q.y, f.tip.z - q.z) <= 0.02)) n += 1;
    });
    return n;
  }

  // 회전한 부속을 기억해 둔 접합면에 다시 앉힌다 — 옮겼으면 true.
  //  · 상대 면의 바깥 법선을 알고 있으면 **마주 보는 포트**(법선이 반대)를 고른다.
  //    티는 직진 A·B·분기 3개 포트를 모두 대칭으로 본다 — 세우든 눕히든 붙는 쪽이 이긴다.
  //  · 법선이 없으면(꼭짓점) 그 점에 가장 가까운 포트.
  reseatFitting(spec, anchor) {
    if (!anchor) return false;
    const faces = equipConnectFaces(spec);
    if (!faces.length) return false;
    let pick = null;
    if (anchor.ax) {
      faces.forEach((f) => {
        const facing = -(f.axis.x * anchor.ax.x + f.axis.y * anchor.ax.y + f.axis.z * anchor.ax.z);
        const d = Math.hypot(f.tip.x - anchor.point.x, f.tip.y - anchor.point.y, f.tip.z - anchor.point.z);
        // 분기구로 물려 둔 티는 그 면을 계속 우선한다 — 회전해도 분기구가 이탈하지 않게(v114).
        const pref = (spec.mateNid && f.nid === spec.mateNid) ? 0.6 : 0;
        const score = facing - d * 0.35 + pref;
        if (facing > 0.5 && (!pick || score > pick.score)) pick = { f, score, d };
      });
    }
    if (!pick) {
      faces.forEach((f) => {
        const d = Math.hypot(f.tip.x - anchor.point.x, f.tip.y - anchor.point.y, f.tip.z - anchor.point.z);
        if (!pick || d < pick.d) pick = { f, d };
      });
    }
    const f = pick && pick.f;
    if (!f) return false;
    const dx = anchor.point.x - f.tip.x;
    const dy = anchor.point.y - f.tip.y;
    const dz = anchor.point.z - f.tip.z;
    if (Math.hypot(dx, dy, dz) < 1e-4) return false;
    spec.x = r3((spec.x || 0) + dx);
    spec.y = r3((spec.y || 0) + dy);
    spec.z = r3((spec.z || 0) + dz);
    return true;
  }

  // ── 회전한 엘보의 새 출구로 커서·진행 방향을 옮긴다 (v128) ─────────────────
  // 사용자 제보(2026-12-17 `34595`·`34601`): 90° 엘보를 속성에서 45° 돌린 뒤 `2000`을 치면
  // 회전된 출구가 아니라 **회전 전 축(←)** 으로 나가거나, 그 자리에서 45° 엘보가 하나 더 붙었다.
  //  · 원인: 회전은 엘보 몸체만 돌리고 커서(cmdCursor)·lastDirV는 회전 전 출구에 그대로 두었다.
  //  · 이제 회전 전 커서가 엘보의 접합면(출구 우선)에 닿아 있었으면,
  //    회전 뒤 커서를 **새 출구 면(tip)** 으로 옮기고 진행 방향을 그 면의 축으로 바꾼다.
  //    패드에 남아 있던 방향 선택(pending)도 함께 지워, 옛 방향이 끼어들지 않게 한다.
  elbowFacesFor(spec) {
    if (!spec || !(spec.type === 'elbow' || spec.type === 'elbow45')) return null;
    const faces = equipConnectFaces(spec);
    const a = faces.find((f) => f.nid === 'legA');
    const b = faces.find((f) => f.nid === 'legB');
    return {
      legA: a ? { ...a.tip } : null,
      legB: b ? { ...b.tip } : null,
      axisB: b ? { ...b.axis } : null,
    };
  }

  syncCursorToElbow(spec, before) {
    const now = this.elbowFacesFor(spec);
    if (!now || !now.legB || !now.axisB) return false;
    const near = (p, q) => !!p && !!q
      && Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z) <= 0.14;
    const wasAt = !before || near(this.cmdCursor, before.legB) || near(this.cmdCursor, before.legA)
      || near(this.cmdCursor, now.legB);
    if (!wasAt) return false;
    this.pending = null;                 // 회전 전에 골라 둔 방향은 버린다 — 새 출구 축을 따른다
    this.setCmdCursor({ x: now.legB.x, y: now.legB.y, z: now.legB.z }, true);
    this.lastDirV = { x: now.axisB.x, y: now.axisB.y, z: now.axisB.z };
    const a = Math.abs(now.axisB.x) >= Math.abs(now.axisB.y) && Math.abs(now.axisB.x) >= Math.abs(now.axisB.z) ? 'x'
      : (Math.abs(now.axisB.z) >= Math.abs(now.axisB.y) ? 'z' : 'y');
    this.cmdAxis = a;
    this.cmdSign = (a === 'x' ? now.axisB.x : a === 'z' ? now.axisB.z : now.axisB.y) < 0 ? -1 : 1;
    this.cmdRot = this.cmdRotFor(this.cmdAxis, this.cmdSign);
    this.highlightPad();
    return true;
  }

  // ── 관경·길이를 바꿀 때 '물려 있는 접합면'을 그 자리에 고정 ─────────────────
  // 사용자 제보(2026-11-25 `31603`): "50a여서 80a로 변경하니까 배관을 잡아먹었어
  // 길이나 크기가 늘어나더라도 연결부를 넘기면 안돼지"
  //  · 바꾸기 전: 지금 0mm로 닿아 있는 접합면과 그 상대 점을 기억한다(상류 면 우선).
  //  · 바꾼 뒤 : 그 면이 같은 점에 0mm로 다시 앉도록 중심만 옮기고(reseatFitting),
  //              반대쪽 자유단이 밀린 만큼 그 뒤에 이어진 배관·부속을 함께 민다.
  //              그래서 중심을 기준으로 양쪽으로 커져 상류 배관을 파고드는 일이 없다.
  attachPoints() {
    const pts = [];
    this.state.equipment.forEach((e) => {
      if (!e) return;
      equipPorts(e).forEach((n) => pts.push({ id: e.id, x: n.tip.x, y: n.tip.y, z: n.tip.z, ax: n.axis || null }));
    });
    this.state.pipes.forEach((pl) => {
      const q = pl.points || [];
      q.forEach((pt, i) => {
        const nb = i === 0 ? q[1] : q[i - 1];
        let ax = null;
        if (nb) {
          const dx = pt.x - nb.x, dy = pt.y - nb.y, dz = pt.z - nb.z;
          const l = Math.hypot(dx, dy, dz);
          if (l > 1e-6) ax = { x: dx / l, y: dy / l, z: dz / l };
        }
        pts.push({ id: pl.id, x: pt.x, y: pt.y, z: pt.z, ax });
      });
    });
    return pts;
  }

  // 지금 0mm로 물려 있는 접합면 — 유로 반대(상류) 면을 먼저 고른다.
  matePoint(spec, tol) {
    const faces = equipConnectFaces(spec);
    if (!faces.length) return null;
    const limit = tol == null ? 0.02 : tol;
    const flow = equipFlowAxis(spec);
    const pts = this.attachPoints().filter((q) => q.id !== spec.id);
    let best = null;
    faces.forEach((f) => {
      const up = (f.axis.x * flow.x + f.axis.y * flow.y + f.axis.z * flow.z) < -0.5;
      pts.forEach((q) => {
        const d = Math.hypot(f.tip.x - q.x, f.tip.y - q.y, f.tip.z - q.z);
        if (d > limit) return;
        const score = d - (up ? limit : 0);   // 상류 면이면 거리보다 우선
        if (!best || score < best.score) best = { score, face: f, point: { x: q.x, y: q.y, z: q.z }, ax: q.ax };
      });
    });
    return best;
  }

  // 기준점에서 가장 먼 접합면 = 자유단.
  farFaceTip(spec, from) {
    const faces = equipConnectFaces(spec);
    let far = null;
    let best = -1;
    faces.forEach((f) => {
      const d = Math.hypot(f.tip.x - from.x, f.tip.y - from.y, f.tip.z - from.z);
      if (d > best) { best = d; far = { x: f.tip.x, y: f.tip.y, z: f.tip.z }; }
    });
    return best > 0.01 ? far : null;
  }

  // 자유단이 밀린 만큼, 그 자리에 이어진 배관·부속을 같은 방향으로 통째로 민다.
  // (밀린 것들은 서로의 상대 위치가 그대로라 이어진 자리는 유지되고, 부품이 겹쳐
  //  파고드는 일만 없어진다. 연결된 쪽(keep)에 닿은 것은 건드리지 않는다)
  pushDownstream(spec, from, delta, keep) {
    const tol = 0.012;
    const near = (a, b) => Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z) <= tol;
    const seen = new Set([spec.id]);
    const queue = [{ x: from.x, y: from.y, z: from.z }];
    let pushed = 0;
    for (let i = 0; i < queue.length && i < 80; i += 1) {
      const q = queue[i];
      this.state.pipes.forEach((pl) => {
        if (!pl || seen.has(pl.id) || !pl.points) return;
        if (!pl.points.some((pt) => near(pt, q))) return;
        if (keep && pl.points.some((pt) => near(pt, keep))) return;   // 연결된 쪽 배관은 그대로
        seen.add(pl.id);
        pl.points.forEach((pt) => {
          pt.x = r3(pt.x + delta.x);
          pt.y = r3(Math.max(0, pt.y + delta.y));
          pt.z = r3(pt.z + delta.z);
          queue.push({ x: pt.x, y: pt.y, z: pt.z });
        });
        pushed += 1;
      });
      this.state.equipment.forEach((e) => {
        if (!e || seen.has(e.id)) return;
        const ports = equipPorts(e);
        if (!ports.some((n) => near(n.tip, q))) return;
        if (keep && ports.some((n) => near(n.tip, keep))) return;
        seen.add(e.id);
        e.x = r3((e.x || 0) + delta.x);
        e.y = r3(Math.max(0, (e.y || 0) + delta.y));
        e.z = r3((e.z || 0) + delta.z);
        equipPorts(e).forEach((n) => queue.push({ x: n.tip.x, y: n.tip.y, z: n.tip.z }));
        pushed += 1;
      });
    }
    return pushed;
  }

  // ── 레듀샤 2차 관경 연동 (v114) ────────────────────────────────────────
  // 사용자 제보 `#42860`: "레듀샤 80인데 플렌지가 왜 125로 그려져?"
  //  레듀샤의 2차 관경(bore2)을 80A로 바꿔도 그 출구(faceB)에 물려 있던 게이트밸브·배관은
  //  125A 그대로 남아, 레듀샤 작은 끝에 큰 플랜지가 그려지고 구멍이 비었다.
  //  → 출구에서 시작해 **맞물린 체인**(밸브·부속·배관)을 따라가며 관경을 bore2로 맞춘다.
  //     부속은 붙은 면을 그 자리에 고정한 채 몸체·플랜지 크기를 새 관경 비율로 다시 잡고,
  //     배관은 관경만 바꾼다(점은 그대로 — 이어진 자리가 흔들리지 않는다).
  // 그 점에 맞물린 배관 끝·부속 접합면 하나 — syncChainBore가 쓴다.
  attachedAt(p, tol, seen) {
    const dist = (q) => Math.hypot(q.x - p.x, q.y - p.y, q.z - p.z);
    let best = null;
    this.state.pipes.forEach((pipe) => {
      if (!pipe || seen.has(pipe.id)) return;
      const pts = pipe.points || [];
      if (pts.length < 2) return;
      [0, pts.length - 1].forEach((i) => {
        const d = dist(pts[i]);
        if (d <= tol && (!best || d < best.d)) best = { kind: 'pipe', spec: pipe, index: i, d };
      });
    });
    // 부속·장비 접합면이 배관 끝과 같은 자리에 있어도 배관 쪽이 이긴다(같은 체인을 두 번 세지 않게).
    this.state.equipment.forEach((e) => {
      if (!e || seen.has(e.id)) return;
      equipConnectFaces(e).forEach((f) => {
        const d = dist(f.tip);
        if (d <= tol && (!best || d < best.d - 1e-6)) {
          best = { kind: 'equipment', spec: e, nid: f.nid, axis: f.axis, d };
        }
      });
    });
    return best;
  }

  // faceNid 면에서 시작해 이어진 체인의 관경을 bore로 맞춘다 — 바꾼 개수를 돌려준다.
  // prevPoint: 관경을 바꾸기 **전** 그 면의 좌표. 부속 길이가 바뀌어 면이 움직였으면
  //            예전 자리에서 물려 있던 부품을 찾아 새 면 자리로 끌어와 0mm를 유지한다.
  syncChainBore(spec, faceNid, bore, prevPoint) {
    if (!spec || !BORES[bore]) return 0;
    let face = equipConnectFaces(spec).find((f) => f.nid === faceNid);
    if (!face) return 0;
    const tol = 0.02;
    let point = { x: face.tip.x, y: face.tip.y, z: face.tip.z };
    // away = '우리가 온 쪽 면'의 바깥 법선 — 다음 부속은 이 법선과 마주 보는 면으로 붙는다.
    let away = { x: face.axis.x, y: face.axis.y, z: face.axis.z };
    const seen = new Set([spec.id]);
    let changed = 0;
    for (let hop = 0; hop < 20; hop += 1) {
      let pull = false;
      let hit = this.attachedAt(point, tol, seen);
      if (!hit && prevPoint) {
        // 관경이 바뀌어 면이 움직였으면, 예전 면 자리에 물려 있던 부품을 찾아 새 자리로 끌어온다.
        hit = this.attachedAt(prevPoint, tol, seen);
        pull = !!hit;
      }
      if (!hit) break;
      seen.add(hit.spec.id);
      if (hit.kind === 'pipe') {
        const pipe = hit.spec;
        const pts = pipe.points || [];
        if (pipe.bore !== bore) { pipe.bore = bore; changed += 1; }
        // 면이 움직였으면 그 끝점도 새 면 자리로 따라온다(배관 길이가 그만큼 늘고 준다).
        if (pull) {
          pts[hit.index] = { x: r3(point.x), y: Math.max(0, r3(point.y)), z: r3(point.z) };
        }
        const far = pts[hit.index === 0 ? pts.length - 1 : 0];
        const nb = pts[hit.index === 0 ? 1 : pts.length - 2];
        const dx = far.x - nb.x;
        const dy = far.y - nb.y;
        const dz = far.z - nb.z;
        const l = Math.hypot(dx, dy, dz) || 1;
        away = { x: dx / l, y: dy / l, z: dz / l };
        point = { x: far.x, y: far.y, z: far.z };
        prevPoint = null;
        continue;
      }
      const eq = hit.spec;
      // 관경을 따라 바꿀 수 있는 부속(밸브·플랜지·스트레이너·니쁠·캡…)만 체인을 잇는다.
      if (!isBoreSized(eq.type)) break;
      // 관경을 바꾸기 **전** 면 좌표를 기억해 둔다 — 몸체가 커지거나 작아지면 반대쪽 면도 움직인다.
      const oldFaces = equipConnectFaces(eq);
      if (eq.bore !== bore) {
        eq.bore = bore;
        applyBoreSize(eq);
        changed += 1;
      }
      // 관경이 커지거나 작아진 만큼 몸체가 양쪽으로 퍼진다 — 붙어 있던 면을 그 자리에 다시 앉힌다.
      const mine = equipConnectFaces(eq).find((f) => f.nid === hit.nid) || equipConnectFaces(eq)[0];
      if (mine) {
        eq.x = r3((Number(eq.x) || 0) + (point.x - mine.tip.x));
        eq.y = Math.max(0, r3((Number(eq.y) || 0) + (point.y - mine.tip.y)));
        eq.z = r3((Number(eq.z) || 0) + (point.z - mine.tip.z));
      }
      // 다음 지점 — 유로 방향(우리가 온 쪽의 반대) 면
      const faces = equipConnectFaces(eq);
      let next = null;
      faces.forEach((f) => {
        if (f.nid === hit.nid) return;
        const dot = f.axis.x * away.x + f.axis.y * away.y + f.axis.z * away.z;
        if (dot > 0.5 && (!next || dot > next.dot)) next = { f, dot };
      });
      if (!next) break;
      // 다음 지점의 '관경 변경 전' 자리 — 거기 물려 있던 배관·부속을 새 자리로 끌어오는 데 쓴다.
      const oldNext = oldFaces.find((f) => f.nid === next.f.nid);
      prevPoint = oldNext ? { x: oldNext.tip.x, y: oldNext.tip.y, z: oldNext.tip.z } : null;
      away = { x: next.f.axis.x, y: next.f.axis.y, z: next.f.axis.z };
      point = { x: next.f.tip.x, y: next.f.tip.y, z: next.f.tip.z };
    }
    return changed;
  }

  // 관경·길이 변경을 '물린 면 고정 + 자유단 방향 성장'으로 감싼다.
  resizeKeepingMate(spec, apply) {
    const anchor = this.matePoint(spec);
    const freeBefore = anchor ? this.farFaceTip(spec, anchor.point) : null;
    apply();
    const kept = anchor ? this.reseatFitting(spec, anchor) : false;
    let pushed = 0;
    if (anchor && freeBefore) {
      const freeAfter = this.farFaceTip(spec, anchor.point);
      if (freeAfter) {
        const delta = {
          x: freeAfter.x - freeBefore.x, y: freeAfter.y - freeBefore.y, z: freeAfter.z - freeBefore.z,
        };
        if (Math.hypot(delta.x, delta.y, delta.z) > 0.002) {
          pushed = this.pushDownstream(spec, freeBefore, delta, anchor.point);
        }
      }
    }
    if (spec.y < 0) spec.y = 0;
    return { kept, pushed };
  }

  // ── 3축 회전 — 모든 장비·부속 공통(좌·우 / 위·아래 / 축) ───────────────
  // 키보드가 올라오지 않는 버튼만 쓴다. 속성 창 맨 위에 둔다.
  // (2026-11-25 `31577` — "모든걸 회전할 수 있게 … 좌 우 위 아래 회전 기능을 넣는거야")
  // ── 계기 헤드(다이얼) 회전 — 니쁠·스템은 그대로, 케이스만 세로축 둘레로 (v95) ──────
  // 사용자 요청(`32746`·`32748`): "우측면에 부착하면 헤드부분도 돌릴수 있게 해주고"
  //  · 배관 우측·좌측·뒤쪽 어디에 달아도 다이얼 면을 원하는 쪽(정면)으로 돌려 읽는다.
  //  · 니쁠·스템이 박힌 자리·방향은 그대로라 배관과의 0mm 접촉이 흔들리지 않는다.
  gaugeHeadFields(spec) {
    if (!GAUGE_TYPES.has(spec.type)) return '';
    const deg = norm180(spec.headRot);
    const btn = (d, label, title) => `<button type="button" class="noz-chip${d === deg ? ' on' : ''}"
            data-act="grot" data-d="${d}" title="${title}">${label}</button>`;
    return `
        <div class="prop-section">🔄 헤드(다이얼) 회전 <span class="rot3-now">지금 ${deg}°</span></div>
        <div class="noz-presets">
          ${btn(norm180(deg - 90), '↺ -90°', '다이얼 케이스를 왼쪽으로 90° (옆면 부착을 정면으로)')}
          ${btn(norm180(deg - 45), '↺ -45°', '다이얼 케이스를 왼쪽으로 45°')}
          ${btn(norm180(deg + 45), '↻ +45°', '다이얼 케이스를 오른쪽으로 45°')}
          ${btn(norm180(deg + 90), '↻ +90°', '다이얼 케이스를 오른쪽으로 90°')}
          ${deg ? btn(0, '0° 초기화', '다이얼을 처음 자리로') : ''}
        </div>
        <p class="hint">니쁠·스템이 박힌 자리와 방향은 그대로 — <b>다이얼 케이스만</b> 세로축 둘레로 돌아 배관 우측·뒤쪽에 달아도 정면으로 읽을 수 있습니다. 저장·불러오기·퓨전360 내보내기에도 그대로 반영됩니다.</p>`;
  }

  // ── 니쁠 나사산 — 양쪽(양나사) / 한쪽(편나사) (v96) ──────────────────
  // 사용자 제보 `32761`·`32763`: 장니플은 양쪽 수나사가 기본이지만, 한쪽이 용접용 민자 끝단인
  // 편나사도 현장에서 쓴다. 니쁠을 고르면 속성창에서 바로 바꿀 수 있게 한다.
  nippleThreadFields(spec) {
    if (!spec || spec.type !== 'nipple' || spec.mount === 'side') return '';
    const cur = nippleThreadOf(spec);
    const btn = (v, label, title) => `<button type="button" class="noz-chip${cur === v ? ' on' : ''}"
            data-act="nth" data-th="${v}" title="${title}">${label}</button>`;
    return `
        <div class="prop-section">🔩 니쁠 나사산 <span class="rot3-now">길이 ${Math.round(NIPPLE_LEN * 1000)}mm · ${esc(NIPPLE_THREAD_LABELS[cur])}</span></div>
        <div class="noz-presets">
          ${btn('both', '양쪽 나사산(양나사)', '양 끝 모두 수나사 — 배관·소켓에 양쪽으로 돌려 끼우는 장니플')}
          ${btn('one', '한쪽 나사산(편나사)', '한쪽만 수나사, 반대쪽은 용접용 민자 끝단')}
        </div>
        <p class="hint">길이는 관경과 상관없이 <b>${Math.round(NIPPLE_LEN * 1000)}mm</b>이고 굵기만 배관 관경을 따릅니다. 나사산을 바꾸면 붙어 있는 배관·접합면은 그대로입니다.</p>`;
  }

  rot3Field(spec) {
    const yaw = norm180(spec.yaw);
    const pitch = norm180(spec.pitch);
    const roll = handleRotOf(spec);
    const elbowLike = spec.type === 'elbow' || spec.type === 'elbow45';
    const btn = (k, d, label, title) => `<button type="button" class="noz-chip"
            data-act="rot3" data-k="${k}" data-d="${d}" title="${title}">${label}</button>`;
    // v114 — 미세 회전(−5°·−1°·+1°·+5°). 사용자 제보 `#42961`: "엘보가 45도로만 돌아가니까
    // 다른각도일때는 연결이 안된다" → 1° 단위로 맞출 수 있게 한다.
    const fine = (k, label) => `
        <div class="field-row rot3-fine">
          <span class="rot3-axis">${label}</span>
          ${btn(k, -5, '−5°', `${label} −5°`)}
          ${btn(k, -1, '−1°', `${label} −1°`)}
          ${btn(k, 1, '＋1°', `${label} ＋1°`)}
          ${btn(k, 5, '＋5°', `${label} ＋5°`)}
        </div>`;
    // v114 — 각도(도) 직접 입력칸
    const numIn = (k, label, val) => `<label class="field">${label}
            <input type="number" inputmode="numeric" step="1" min="-180" max="180"
              data-rotf="${k}" value="${val}" title="${label} 각도를 도(°)로 직접 입력 — Enter 또는 다른 곳을 누르면 적용됩니다"></label>`;
    // v148 — 🎯 이쪽 보게 돌리기 — 분기(티)·바깥 방향(외벽 소켓·니쁠·계기)·출구(엘보)가 있는 부속.
    // v149 — 엘보(elbow·elbow45)도 포함: 출구가 3D에서 톡 누른 대상을 바라보게 입구 배관 축 둘레로 돈다(꺾임 각도 그대로).
    //  누른 뒤 3D에서 대상을 톡 누르면 분기·바깥 방향·출구가 그쪽을 정확히 바라보게 배관 축 둘레로 돈다.
    const aimEligible = spec.type === 'tee' || isSideMounted(spec) || elbowLike;
    const aimOn = !!this.pickAimId && this.pickAimId === spec.id;
    const aimWhat = elbowLike ? '엘보의 출구' : (spec.type === 'tee' ? '티의 분기 포트' : '바깥 방향(소켓·니쁠·계기)');
    const aimRow = aimEligible ? `
        <div class="prop-actions noz-actions">
          <button type="button" class="btn small accent${aimOn ? ' on' : ''}" data-act="pickaim"
            aria-pressed="${aimOn ? 'true' : 'false'}"
            title="${elbowLike
    ? '엘보의 출구가 3D에서 톡 누른 대상(티 분기·배관 끝·부속 포트)을 바라보도록 입구 배관 축 둘레로 돌립니다 — 꺾임 각도(90°·45°)는 그대로, 입구 접합면은 제자리'
    : (spec.type === 'tee'
      ? '티의 분기 포트가 3D에서 톡 누른 대상(엘보·배관 끝·부속 포트)을 바라보도록 본관 축 둘레로 자동으로 돌립니다'
      : '바깥 방향(소켓·니쁠·계기)이 3D에서 톡 누른 대상(엘보·배관 끝·부속 포트)을 바라보도록 배관 중심축 둘레로 자동으로 공전합니다')}">🎯 이쪽 보게 돌리기</button>
        </div>
        ${aimOn ? `<p class="hint pick-aim-hint">🎯 3D에서 ${aimWhat}가 바라볼 대상(${elbowLike ? '티 분기·배관 끝' : '엘보·배관 끝'}·부속 포트)을 톡 누르세요 · 다시 누르거나 ESC·빈 곳을 누르면 취소</p>` : ''}` : '';
    return `
        <div class="prop-section">3축 회전 <span class="rot3-now">좌우 ${yaw}° · 위아래 ${pitch}° · 축 ${roll}°</span></div>
        <div class="noz-presets">
          ${btn('yaw', -45, '↺ 좌 45°', '수평으로 왼쪽 45°')}
          ${btn('yaw', 45, '↻ 우 45°', '수평으로 오른쪽 45°')}
          ${btn('pitch', 45, '⤴ 위 45°', '앞머리를 위로 45°')}
          ${btn('pitch', -45, '⤵ 아래 45°', '앞머리를 아래로 45°')}
          ${btn('roll', -45, '⟲ -45°', '제 축 둘레로 -45°')}
          ${btn('roll', 45, '⟳ +45°', '제 축 둘레로 +45°')}
          ${spec.type === 'yvalve' ? `<button type="button" class="noz-chip${spec.yflip ? ' on' : ''}"
            data-act="yflip" title="Y가지를 앞뒤 180° 반전 — 배관 유로·플랜지·관경은 그대로, Y 바스켓만 반대쪽(하류)으로">⇄ 180° 뒤집기${spec.yflip ? ' · 뒤집힘' : ''}</button>` : ''}
          ${(yaw || pitch || roll) ? '<button type="button" class="noz-chip" data-act="rot3" data-k="reset" title="세 회전을 모두 처음(0°)으로">0° 초기화</button>' : ''}
        </div>
        ${aimRow}
        <div class="prop-section">각도 직접 입력 (도)</div>
        <div class="field-row">
          ${numIn('yaw', '좌·우', yaw)}
          ${numIn('pitch', '위·아래', pitch)}
          ${numIn('roll', '축', roll)}
        </div>
        <div class="prop-section">미세 회전 (±5° · ±1°)</div>
        ${fine('yaw', '좌·우')}
        ${fine('pitch', '위·아래')}
        ${fine('roll', '축')}
        <p class="hint">좌·우는 세로축, 위·아래는 지금 배관 축에 수직인 수평축 둘레로 돕니다. 밸브·스트레이너는 축 회전이 손잡이만 돌립니다.${elbowLike ? ' 엘보는 <b>🎯 이쪽 보게 돌리기</b>로 입구를 붙은 자리에 두고 출구를 대상 쪽으로 돌립니다 — 꺾임 각도(90°·45°)는 그대로입니다.' : ''}${spec.type === 'yvalve' ? ' Y자 스트레이너는 <b>⇄ 180° 뒤집기</b>로 배관 유로는 그대로 두고 Y가지만 앞뒤(하류·상류)로 돌릴 수 있습니다.' : ''}${GAUGE_TYPES.has(spec.type) ? ' 계기는 <b>배관 중심축 둘레를 따라 공전</b>해 니쁠이 외벽에 0mm로 붙은 채 움직이고, 축 회전은 다이얼 케이스만 돌립니다.' : (isSideMounted(spec) ? ' 용접 소켓·외벽 니쁠은 <b>배관 중심축 둘레를 따라 공전</b>해 외벽 용접 자리 0mm를 유지합니다(원통 대칭이라 축 회전은 모양이 같습니다).' : '')}</p>`;
  }

  // ── 각도(도) 직접 입력 (v114) — 속성 창 숫자칸 ────────────────────────────────
  setRotField(key, raw) {
    const spec = this.getSelectedSpec();
    if (!spec) return;
    const v = Number(raw);
    if (!Number.isFinite(v)) { this.renderProps(); return; }
    const k = key === 'roll' ? 'roll' : (key === 'pitch' ? 'pitch' : 'yaw');
    this.pushUndo('회전 각도 입력');
    const anchor = this.connectionAnchor(spec);
    const eb = this.elbowFacesFor(spec);        // v128 — 회전 전 엘보 출구 자리
    if (k === 'roll') {
      const next = ((v % 360) + 360) % 360;
      if (next) spec.roll = next; else delete spec.roll;
    } else {
      const next = norm180(v);
      if (next) spec[k] = next; else delete spec[k];
    }
    const kept = this.reseatFitting(spec, anchor);
    const synced = eb ? this.syncCursorToElbow(spec, eb) : false;
    this.refreshScene();
    this.renderProps();
    this.toast(`회전 — 좌우 ${norm180(spec.yaw)}° · 위아래 ${norm180(spec.pitch)}° · 축 ${handleRotOf(spec)}°`
      + (kept ? ' · 연결면 유지' : '') + (synced ? ' · 커서는 새 출구로' : ''));
  }

  // v149 — 예전 엘보 자동 조준(상대 배관 끝 찍기)은 사용자 지시로 제거했다. 엘보는 🎯 이쪽 보게 돌리기(turnElbowTo)를 쓴다.

  // ── 핸들(손잡이) 방향 — 유로는 그대로, 손잡이만 관 축 둘레로 45°·90° ───────────
  // 사용자가 수직관 위 게이트밸브에서 조이스틱 45°를 눌렀다가 밸브 전체가 돌아간 뒤
  // (2026-11-25 `31544` 캡처) 따로 만든 버튼이다. 키보드가 뜨지 않는 단순 버튼만 쓴다.
  handleFields(spec) {
    if (!HANDLE_TYPES.has(spec.type)) return '';
    const deg = handleRotOf(spec);
    const btn = (d, label, title) => `<button type="button" class="noz-chip${d === deg ? ' on' : ''}"
            data-act="hrot" data-deg="${d}" title="${title}">${label}</button>`;
    return `
        <div class="prop-section">핸들 방향 (관 축 둘레)</div>
        <div class="field-row">
          <label class="field">지금<span class="readonly">${deg}° · ${deg === 0 ? '기본' : '돌림'}</span></label>
        </div>
        <div class="noz-presets">
          ${btn((deg - 45 + 360) % 360, '↺ -45°', '핸들을 관 축 둘레로 -45°')}
          ${btn((deg + 45) % 360, '↻ +45°', '핸들을 관 축 둘레로 +45°')}
          ${btn((deg + 90) % 360, '↻ +90°', '핸들을 관 축 둘레로 +90°')}
          ${deg ? btn(0, '0° 초기화', '핸들 방향을 처음 자리로') : ''}
        </div>
        <p class="hint">배관(유로) 방향과 플랜지·몸체는 그대로 — 스템·핸드휠·레버·Y자 넷만 관 축 둘레로 돌립니다. 아래 회전(°)을 바꾸면 배관 축 정렬이 풀리니, 손잡이만 돌릴 때는 이 버튼을 쓰세요.</p>`;
  }

  // ── 티 — 분기 방향(위·아래·앞·뒤)과 세 접속구 이어그리기 ──────────────────
  // 티는 본관 축 둘레로 분기를 돌릴 수 있고, 직진 A·직진 B·분기 세 끝 모두에서
  // 커서·방향·관경을 그 접속구로 넘겨 배관을 이어 그린다(3D에서 직접 눌러도 같다).
  // ── 2포트 부속의 접합면 — 앞·뒤 어느 쪽에서든 '이어 그리기' ─────────────────
  // 사용자 지시(2026-11-26): "엘보 이어그리기 양쪽 다 되야하는데 한쪽만 되고" →
  // "엘보 뿐만 아니라 모두 다". 티는 3포트 UI(teeFields), 노즐 장비는 노즐 칸이 맡는다.
  portList(spec) {
    if (!spec || Array.isArray(spec.points) || spec.kind === 'pipe') return [];
    if (spec.type === 'tee' || spec.type === 'hx') return [];
    if (nozzleDirsOf(spec.type).length) return [];
    const faces = equipConnectFaces(spec);
    if (faces.length < 2) return [];
    const pts = this.attachPoints().filter((q) => q.id !== spec.id);
    const b1 = BORES[spec.bore] ? spec.bore : (BORES[spec.bore1] ? spec.bore1 : null);
    const b2 = BORES[spec.bore2] ? spec.bore2 : b1;
    return faces.map((f, i) => {
      const a = f.axis;
      const ax = Math.abs(a.x), ay = Math.abs(a.y), az = Math.abs(a.z);
      // 면이 스스로 이름을 들고 있으면 그 이름을 쓴다 (안전밸브 '토출' 등 · v94)
      const dirName = f.label || ((ay >= ax && ay >= az) ? (a.y >= 0 ? '위' : '아래')
        : (ax >= az ? (a.x >= 0 ? '오른쪽' : '왼쪽') : (a.z >= 0 ? '앞' : '뒤')));
      const used = pts.some((q) => Math.hypot(q.x - f.tip.x, q.y - f.tip.y, q.z - f.tip.z) < 0.02);
      return {
        nid: f.nid, tip: f.tip, axis: f.axis, bore: i === 0 ? b1 : b2, dirName, used,
      };
    });
  }

  portFields(spec) {
    const list = this.portList(spec);
    if (list.length < 2) return '';
    const btns = list.map((p) => `<button type="button" class="btn small${p.used ? ' ghost' : ' accent'}"
            data-act="port" data-port="${esc(p.nid)}"
            title="${p.dirName} 접합면 (${fmt(p.tip.x)}, ${fmt(p.tip.y)}, ${fmt(p.tip.z)})m 에서 ${p.bore || ''} 배관을 이어 그립니다">📍 ${p.dirName}${p.bore ? ` ${p.bore}` : ''}${p.used ? ' · 물림' : ''}</button>`).join('');
    return `
        <div class="prop-section">접합면 · 이어 그리기 (양쪽)</div>
        <div class="prop-actions noz-actions">${btns}</div>
        <p class="hint">앞·뒤 두 접합면 어디서든 그 자리·방향·관경 그대로 배관을 이어 그립니다. 3D에서 그 면을 손가락으로 톡 눌러도 같은 자리로 커서가 갑니다.</p>`;
  }

  // 양쪽 접합면 버튼이 있으면 아래의 기본 한 개짜리 버튼은 숨긴다.
  portActionsRow(spec) {
    if (this.portList(spec).length >= 2) return '';
    return `<div class="prop-actions">
          <button class="btn small accent" data-act="from">📍 여기서 이어 그리기</button>
        </div>`;
  }

  // ── 🔀 티 '분기구로 붙이기' (v114) ────────────────────────────────────────
  // 사용자 제보 `#43104`: "티를 그리면 분기쪽을 연결하고 양쪽으로 그림을 그려야 하는 경우가 있는데
  //  이거를 각도를 돌려서 맞추다보니 손이 많이가네 그리고 아무리 돌려도 분기쪽으로 안붙는 곳도 있고"
  //  · 지금은 배관 끝에 티를 놓으면 직진 A/B 구멍으로만 붙고, 분기구(가운데)로 긎으려면
  //    속성창에서 45°씩 돌려 맞춰야 했다(방향이 섞이면 아예 안 붙기도).
  //  · 이 버튼은 지금 맞물린 배관 끝·접속면을 기준으로 **분기구가 그 면에 0mm로 물리고**
  //    직진 양쪽이 그 축에 수직으로 뻗도록 티를 다시 세운다. 누를 때마다 직진이 90°씩 돈다.
  teeBranchAim(spec, cycle) {
    if (!spec || spec.type !== 'tee') return;
    const anchor = this.matePoint(spec, 0.03) || this.connectionAnchor(spec);
    if (!anchor) {
      this.toast('분기구로 붙일 자리를 찾지 못했습니다 — 티를 배관 끝에 가져다 놓은 뒤 다시 눌러 주세요.', { type: 'err' });
      return;
    }
    const ax = anchor.ax;
    if (!ax) {
      this.toast('평평한 꼭짓점에는 분기구를 물릴 수 없습니다 — 배관 끝·플랜지 면에 붙여 주세요.', { type: 'err' });
      return;
    }
    // 분기구가 마주 봐야 하는 방향 — 상대 면의 바깥 법선과 반대.
    const d = { x: -ax.x, y: -ax.y, z: -ax.z };
    // 직진 축 후보 — d에 수직인 월드 축 6방향
    const cands = [
      { x: 1, y: 0, z: 0 }, { x: -1, y: 0, z: 0 },
      { x: 0, y: 1, z: 0 }, { x: 0, y: -1, z: 0 },
      { x: 0, y: 0, z: 1 }, { x: 0, y: 0, z: -1 },
    ].filter((u) => Math.abs(u.x * d.x + u.y * d.y + u.z * d.z) < 0.2);
    const cur = this.teeRunDir(spec);
    const fits = [];
    cands.forEach((u) => {
      TEE_BRANCHES.forEach((b) => {
        const probe = {
          ...spec, dir: [u.x, u.y, u.z], branch: b,
          yaw: 0, pitch: 0, roll: 0,
        };
        const bp = teePorts(probe).find((p) => p.nid === 'branch');
        if (!bp) return;
        const align = bp.axis.x * d.x + bp.axis.y * d.y + bp.axis.z * d.z;
        if (align < 0.985) return;                      // 분기구가 정확히 마주 보는 조합만
        fits.push({ u, branch: b, pre: cur ? u.x * cur.x + u.y * cur.y + u.z * cur.z : 0 });
      });
    });
    if (!fits.length) {
      this.toast('이 면에는 분기구를 정확히 물릴 수 없습니다 — 배관 축에 맞춰 놓고 다시 시도해 주세요.', { type: 'err' });
      return;
    }
    // 지금 직진 방향과 가장 비슷한 것을 기본으로, [다시 누르면] 90°씩 돌아간다.
    fits.sort((p, q) => q.pre - p.pre);
    // 누를 때마다 직진 방향이 90°씩 돌아간다 — 같은 버튼을 다시 누르면 다음 방향.
    const turn = cycle ? ((Number(spec.teeBranchTurn) || 0) + 1) : 0;
    if (turn) spec.teeBranchTurn = turn; else delete spec.teeBranchTurn;
    const pick = fits[turn % fits.length];
    this.pushUndo('티 분기구로 붙이기');
    spec.branch = pick.branch;
    spec.dir = [pick.u.x, pick.u.y, pick.u.z];
    delete spec.axis;
    delete spec.yaw;
    delete spec.pitch;
    delete spec.roll;
    spec.mateNid = 'branch';
    // 분기구 끝을 상대 면 자리에 정확히 0mm로 앉힌다.
    const bp = teePorts(spec).find((p) => p.nid === 'branch');
    if (bp) {
      spec.x = r3((Number(spec.x) || 0) + (anchor.point.x - bp.tip.x));
      spec.y = Math.max(0, r3((Number(spec.y) || 0) + (anchor.point.y - bp.tip.y)));
      spec.z = r3((Number(spec.z) || 0) + (anchor.point.z - bp.tip.z));
    }
    this.refreshScene();
    this.renderProps();
    this.toast(`🔀 티를 ${TEE_BRANCH_LABELS[pick.branch]}쪽 분기구로 붙였습니다 — 가운데가 0mm로 물리고 직진 양쪽이 옆으로 뻗습니다`);
  }

  // 티의 지금 직진(본관) 방향 — dir/axis/rot 에서.
  teeRunDir(spec) {
    const p = teePorts(spec || {}).find((q) => q.nid === 'runB');
    return p && p.axis ? { x: p.axis.x, y: p.axis.y, z: p.axis.z } : null;
  }

  teeFields(spec) {
    if (spec.type !== 'tee') return '';
    const ports = teePorts(spec);
    const branchPort = ports.find((p) => p.nid === 'branch');
    const dirName = (a) => {
      if (!a) return '-';
      const ax = Math.abs(a.x), ay = Math.abs(a.y), az = Math.abs(a.z);
      if (ay >= ax && ay >= az) return a.y >= 0 ? '위' : '아래';
      if (ax >= az) return a.x >= 0 ? '오른쪽' : '왼쪽';
      return a.z >= 0 ? '앞' : '뒤';
    };
    const opts = TEE_BRANCHES.map((b) =>
      `<option value="${b}"${b === (spec.branch || 'up') ? ' selected' : ''}>${TEE_BRANCH_LABELS[b]}</option>`).join('');
    const btns = ports.map((p) => `<button class="btn small ghost" data-act="port" data-port="${p.nid}"
            title="${TEE_PORT_LABELS[p.nid]} 끝 (${fmt(p.tip.x)}, ${fmt(p.tip.y)}, ${fmt(p.tip.z)})m 에서 ${p.bore} 배관을 이어 그립니다">📍 ${TEE_PORT_LABELS[p.nid]} ${p.bore}</button>`).join('');
    return `
        <div class="prop-section">분기 방향 · 접속구</div>
        <div class="field-row">
          <label class="field">분기 방향<select data-f="branch">${opts}</select></label>
          <label class="field">지금 분기<span class="readonly">${dirName(branchPort && branchPort.axis)}</span></label>
        </div>
        <div class="prop-actions noz-actions">${btns}</div>
        <div class="prop-actions noz-actions">
          <button type="button" class="btn small accent" data-act="teeBranch"${spec.mateNid === 'branch' ? ' data-cycle="1"' : ''}
            title="지금 붙어 있는 배관 끝을 기준으로 티의 가운데 분기구를 그 자리에 0mm로 물리고, 직진 A·B 두 구멍이 옆으로 뻗게 다시 세웁니다. 다시 누르면 직진이 90° 돌아갑니다">🔀 분기구로 붙이기 (가운데로 물리기)</button>
        </div>
        <p class="hint">분기를 위·아래·앞·뒤로 돌릴 수 있고, 직진 A·직진 B·분기 세 끝 어디서든 이어 그릴 수 있습니다. 3D에서 그 끝을 손가락으로 톡 눌러도 같은 자리로 커서가 갑니다.${spec.mateNid === 'branch' ? ' <b>지금 분기구로 물려 있습니다.</b>' : ''}</p>`;
  }

  // ── 🎨 색상 구분 (v114, 제보 `#43171`) ────────────────────────
  //  배관을 여러 개 그리면 확대했을 때 다 똑같아 구분이 안 되었다 → 라인별로 색을 고른다.
  //  선택한 것(여러 개·연결된 것 모두 포함)의 배관·부속에 한 번에 적용한다.
  colorField(spec) {
    const isPipe = !!(spec && Array.isArray(spec.points));
    // v130 — 부속·장비는 spec.color에 EQUIP_TYPES 재질색(은색·회색)이 늘 채워져 있다.
    //  그래서 그대로 비교하면 [기본] 칩이 켜지지 않고 머리에 `#c9d0d6`가 뜨더(사용자 제보).
    //  재질색과 같으면 색 지정이 없는 것으로 보고 [기본]을 켠다 — 배관(색 없음)과 같은 판정.
    const cur = isPipe
      ? ((spec && spec.color) ? String(spec.color).toLowerCase() : '')
      : (this.equipLineColor(spec) || '');
    const chips = COLOR_PRESETS.map((c) => {
      const on = (c.col || '') === cur;
      return `<button type="button" class="noz-chip color-chip${on ? ' on' : ''}"
            data-act="pcol" data-col="${c.col}"
            style="background:${c.dot}"
            title="${c.label}${c.name ? ` · ${c.name}` : ''}">${c.col ? '' : '기본'}</button>`;
    }).join('');
    return `
        <div class="prop-section">🎨 색상 — 라인 구분 <span class="rot3-now color-now">${cur ? cur : '재질색'}</span></div>
        <div class="noz-presets">${chips}</div>
        <div class="field-row">
          <label class="field">직접 고르기<input type="color" data-f="color" value="${esc((spec && spec.color) || '#8a939c')}"></label>
        </div>
        <p class="hint">${isPipe ? '배관' : (EQUIP_TYPES[spec.type] && EQUIP_TYPES[spec.type].cat === 'equip' ? '장비' : '부속')} 색만 바꿉니다 — 관경·길이·접합은 그대로입니다. [기본]을 누르면 재질색으로 돌아갑니다. 여러 개를 골라 두면 한 번에 같은 색으로 바뀌어 라인을 통째로 구분할 수 있습니다.</p>`;
  }

  // 여러 개(또는 🔗 연결된 것 모두)를 골랐을 때 — 고른 배관·부속 색을 한 번에.
  multiColorField() {
    const items = this.selectedSpecs();
    if (!items.length) return '';
    // 고른 것 전부(배관·부속)의 "색 지정"을 본다 — 재질색이면 빈 값으로 친다(colorField와 같은 규칙).
    const cols = items.map(({ spec }) => (Array.isArray(spec.points)
      ? String(spec.color || '').toLowerCase()
      : (this.equipLineColor(spec) || '')));
    const cur = cols[0] || '';
    const same = cols.every((c) => c === cur);
    const chips = COLOR_PRESETS.map((c) => {
      const on = same && (c.col || '') === cur;
      return `<button type="button" class="noz-chip color-chip${on ? ' on' : ''}"
            data-act="pcol" data-col="${c.col}" style="background:${c.dot}"
            title="${c.label}${c.name ? ` · ${c.name}` : ''}">${c.col ? '' : '기본'}</button>`;
    }).join('');
    return `
        <div class="prop-section">🎨 고른 ${items.length}개 색 한 번에 <span class="rot3-now color-now">${same && cur ? cur : (same ? '재질색' : '여러 색')}</span></div>
        <div class="noz-presets">${chips}</div>
        <div class="field-row">
          <label class="field">직접 고르기<input type="color" data-pcol="1" value="${esc(cur || '#8a939c')}"></label>
        </div>
        <p class="hint">라인을 통째로 골라(🔗 연결된 것 모두) 색 칩을 한 번 누르면 그 계통 전체가 같은 색이 됩니다 — 확대해도 헷갈리지 않게.</p>`;
  }

  // 색을 바꿀 때마다 창을 다시 그리면 스크롤·초점을 잃는다 — 칩 켜짐과 머리 글자만 제자리에서 맞춘다.
  //  · 직접 고르기(안드로이드 색 고르기)로 바꿨을 때 쓴다 — 칩을 누를 때는 renderProps가 다시 그린다.
  syncColorChips(spec) {
    const body = $('#propBody');
    if (!body) return;
    const eff = (s) => (Array.isArray(s.points)
      ? String(s.color || '').toLowerCase()
      : (this.equipLineColor(s) || ''));
    const items = this.selectedSpecs();
    let cur = '';
    let same = true;
    if (items.length > 1) {
      const cols = items.map(({ spec: s }) => eff(s));
      cur = cols[0] || '';
      same = cols.every((c) => c === cur);
    } else if (spec) {
      cur = eff(spec);
    }
    body.querySelectorAll('.color-chip').forEach((b) => {
      const col = String(b.dataset.col || '').toLowerCase();
      b.classList.toggle('on', same && col === cur);
    });
    const now = body.querySelector('.color-now');
    if (now) now.textContent = same ? (cur || '재질색') : '여러 색';
  }

  // 선택한 것 전부의 색을 바꾼다(빈 값이면 재질색으로).
  setSelectedColor(col) {    const items = this.selectedSpecs();
    if (!items.length) return;
    const c = col && /^#[0-9a-f]{6}$/i.test(col) ? col.toLowerCase() : '';
    this.pushUndo(c ? '색상 변경' : '색상 기본으로');
    items.forEach(({ spec }) => {
      if (Array.isArray(spec.points)) {
        if (c) spec.color = c; else delete spec.color;
      } else {
        // 부속·장비는 재질색(t.color)이 기본 — 지우면 원래 색으로 돌아간다.
        const base = EQUIP_TYPES[spec.type] ? EQUIP_TYPES[spec.type].color : null;
        if (c) spec.color = c;
        else if (base) spec.color = base;
        else delete spec.color;
      }
    });
    this.refreshScene();
    this.renderProps();
    this.renderLists();
    const n = items.length;
    this.toast(c ? `🎨 ${n}개 색을 ${c}로 바꿨습니다` : `🎨 ${n}개 색을 기본(재질색)으로 돌렸습니다`);
  }

  // ── 📝 메모 (v114, 제보 `#43193`) ─────────────────────────────
  //  "그리고 메모 할 수 있게 텍스트도 넣을 수 있으면 좋겠다"
  //  · spec.memo — 배관·부속 하나하나에 달아 두는 글 (항상 📝 라벨로 보인다)
  //  · state.notes — 도면 위 원하는 자리에 놓는 독립 말풍선
  setupMemos() {
    this.memoLayer = $('#memoLayer');
    this.memoNodes = new Map();       // key → el
    this.memoV = new THREE.Vector3();
    if (this.memoLayer) {
      this.memoLayer.addEventListener('click', (ev) => {
        const el = ev.target && ev.target.closest ? ev.target.closest('.memo-label') : null;
        if (!el || el.hidden) return;
        const [kind, id] = String(el.dataset.key || '').split(':');
        if (kind === 'note') this.openNoteEditor(id);
        else if (kind === 'equipment' && this.state.equipment.some((e) => e.id === id)) this.select('equipment', id);
        else if (kind === 'pipe' && this.state.pipes.some((p) => p.id === id)) this.select('pipe', id);
      });
    }
  }

  // 메모 라벨이 붙을 3D 자리 — 배관은 가운데, 부속·장비는 몸통 위, 독립 메모는 제 좌표.
  memoAnchorOf(kind, spec) {
    if (kind === 'note') return { x: spec.x, y: spec.y + 0.06, z: spec.z };
    if (Array.isArray(spec.points)) {
      const pts = spec.points || [];
      let best = pts[0] || { x: 0, y: 0, z: 0 };
      let bestLen = -1;
      for (let i = 1; i < pts.length; i += 1) {
        const L = Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y, pts[i].z - pts[i - 1].z);
        if (L > bestLen) {
          bestLen = L;
          best = { x: (pts[i].x + pts[i - 1].x) / 2, y: (pts[i].y + pts[i - 1].y) / 2, z: (pts[i].z + pts[i - 1].z) / 2 };
        }
      }
      return { x: best.x, y: best.y + 0.18, z: best.z };   // 치수 라벨 위로 — 겹치지 않게
    }
    return { x: Number(spec.x) || 0, y: (Number(spec.y) || 0) + 0.22, z: Number(spec.z) || 0 };
  }

  refreshMemos() {
    this.markDirty();               // v142 — 말풍선이 바뀌면 잠든 3D 루프를 깨운다
    this.invalidateOverlay();       // v143 — 말풍선 내용·위치가 바뀌면 다시 계산
    if (!this.memoLayer) return;
    const want = new Map();
    this.state.equipment.forEach((e) => {
      if (e && typeof e.memo === 'string' && e.memo.trim()) want.set(`equipment:${e.id}`, { kind: 'equipment', spec: e, text: e.memo.trim() });
    });
    this.state.pipes.forEach((p) => {
      if (p && typeof p.memo === 'string' && p.memo.trim()) want.set(`pipe:${p.id}`, { kind: 'pipe', spec: p, text: p.memo.trim() });
    });
    (this.state.notes || []).forEach((n) => {
      if (n && n.text) want.set(`note:${n.id}`, { kind: 'note', spec: n, text: n.text });
    });
    // 사라진 메모는 노드를 걷어 낸다.
    this.memoNodes.forEach((el, key) => {
      if (!want.has(key)) { el.remove(); this.memoNodes.delete(key); }
    });
    want.forEach((it, key) => {
      let el = this.memoNodes.get(key);
      if (!el) {
        el = document.createElement('span');
        el.className = 'memo-label stem';
        el.dataset.key = key;
        const tx = document.createElement('span');
        tx.className = 'memo-txt';
        el.appendChild(tx);
        this.memoLayer.appendChild(el);
        this.memoNodes.set(key, el);
      }
      // v139 — 📝 이모지를 뻐고 글자만 깔끔하게(세련된 CAD 콜아웃 말풍선 · `#48078`)
      const tx = el.querySelector('.memo-txt');
      if (tx) tx.textContent = it.text;
      el.classList.toggle('note', it.kind === 'note');
      el.title = it.kind === 'note' ? '눌러서 고치기·옮기기·지우기' : '눌러서 이 항목 열기';
    });
    this.updateMemos();
  }

  updateMemos() {
    if (!this.memoNodes || !this.memoNodes.size || !this.memoLayer) return;
    if (this.mode && this.mode !== '3d') {
      this.memoNodes.forEach((el) => { el.hidden = true; });
      return;
    }
    const w = this.memoLayer.clientWidth || 1;
    const h = this.memoLayer.clientHeight || 1;
    const v = this.memoV;
    // v143 — 직전과 같은 자리·표시 상태(반올림 1px 이내)면 style.transform 쓰기를 건너뛴다.
    const hideMemo = (el) => {
      if (!el.hidden) el.hidden = true;
      el._memoTr = '';
    };
    this.memoNodes.forEach((el, key) => {
      const [kind, id] = key.split(':');
      const spec = kind === 'note'
        ? (this.state.notes || []).find((n) => n.id === id)
        : (kind === 'pipe' ? this.state.pipes.find((p) => p.id === id) : this.state.equipment.find((e) => e.id === id));
      if (!spec) { hideMemo(el); return; }
      // v121 — 집중 보기로 숨긴 배관·장비의 메모 라벨은 함께 숨긴다
      if (this.focusView && kind !== 'note' && !this.focusSpecVisible(kind, id)) { hideMemo(el); return; }
      const a = this.memoAnchorOf(kind, spec);
      // v142 — 카메라–앵커 거리가 일정 이상 멀면 말풍선을 숨긴다 (`#48854`)
      //  멀리서 전체를 조망할 때 말풍선이 도면을 가리지 않고, 그 부분을 확대해 들어오면 다시 나타난다.
      const cd = Math.hypot(a.x - this.camera.position.x, a.y - this.camera.position.y, a.z - this.camera.position.z);
      if (cd > (this.MEMO_HIDE_DIST || 17)) { hideMemo(el); return; }
      v.set(a.x, a.y, a.z).project(this.camera);
      if (v.z > 1 || v.x < -1.15 || v.x > 1.15 || v.y < -1.15 || v.y > 1.15) {
        hideMemo(el);
        return;
      }
      if (el.hidden) el.hidden = false;
      const sx = ((v.x + 1) / 2) * w;
      const sy = ((1 - v.y) / 2) * h;
      // v139 — 3안 · 도면 지시선 태그: 기준점(왼쪽 아래 모서리 = 빨간 점)이 투영 좌표에 꽂히고,
      //  태그 박스는 그 위 오른쪽으로 비켜 붙는다. transform-origin: 0 100% 라서
      //  줌아웃으로 scale이 줄어도 빨간 점은 이 3D 좌표 그대로 남는다(카메라 거리 비툀 · `#48069`).
      // v142 — 말풍선은 치수 라벨보다 더 과감하게 줄어든다(memoScaleAt · 최소 0.22).
      const sc = this.memoScaleAt(a.x, a.y, a.z);
      const tr = `translate(0, -100%) translate(${Math.round(sx)}px, ${Math.round(sy)}px) scale(${sc.toFixed(2)})`;
      if (el._memoTr !== tr) { el._memoTr = tr; el.style.transform = tr; }
    });
  }

  // 📝 명령창 말풍선 (v139 — 사용자 `#48030` "명령창에 말풍선 쓰면 나오게 해줘" · `#48045` "선택한거에 대한 말풍선")
  //  · 고른 배관·부속·장비가 있으면 → **그 대상의 말풍선(spec.memo)** 에 단다.
  //    - "말풍선 냉수 공급" · "메모 철거 예정" · "말풍선: 냉수 공급" → 곧바로 spec.memo 저장
  //    - "말풍선" 만 → "📝 <이름>에 말풍선 달기" 창(기존 memo 미리 채움)
  //    ☑️ 여러 개를 골랐으면 고른 대상 모두에 같은 말풍선을 단다.
  //  · 고른 것이 없으면 → 지금 커서(this.cmdCursor) 자리에 독립 말풍선(state.notes)으로 단다.
  //    - "말풍선" 만 → openNewNote() 창
  //  · 첫 낱어이 말풍선/메모/주석일 때만 받는다 — 판경·부속·길이 명령과 섞인 문장은 그대로 둔다.
  runNoteCommand(text) {
    const m = /^(?:말풍선|메모|주석)(?:\s*[:：]\s*|\s+|$)([\s\S]*)$/.exec(String(text || '').trim());
    if (!m) return false;
    const body = String(m[1] || '').trim();
    const picked = this.selectedSpecs();          // [{ sel, spec }] — 주 선택 + ☑️ 여러 개 선택
    if (picked.length) {
      if (!body) { this.openMemoModal(picked); return true; }
      this.applyMemoToSpecs(picked, body);
      return true;
    }
    if (!body) { this.openNewNote(); return true; }
    const at = { ...this.cmdCursor };
    this.pushUndo('📝 메모 달기');
    if (!Array.isArray(this.state.notes)) this.state.notes = [];
    this.state.notes.push({ id: uid('n'), text: body.slice(0, 200), x: r3(at.x), y: Math.max(0, r3(at.y)), z: r3(at.z) });
    this.refreshMemos();
    this.toast('📝 메모를 달았습니다');
    return true;
  }

  // 고른 대상(들)의 말풍선(spec.memo)에 글을 쓴다 — undo · 라벨 갱신 · 속성 창 갱신 · 토스트.
  applyMemoToSpecs(picked, text) {
    const body = String(text || '').trim().slice(0, 160);   // 속성 창 메모 칸과 같은 길이 제한
    if (!body || !picked.length) return;
    this.pushUndo('📝 메모');
    picked.forEach(({ spec }) => { spec.memo = body; });
    this.refreshMemos();
    this.renderProps();
    const name = picked[0].spec.name || '대상';
    this.toast(picked.length > 1
      ? `📝 ${name} 등 ${picked.length}개에 말풍선을 달았습니다`
      : `📝 ${name}에 말풍선을 달았습니다`);
  }

  // "말풍선"만 쳤고 고른 대상이 있을 때 — 그 대상에 말풍선 달기 창(기존 메모는 미리 채워 보여 준다).
  openMemoModal(picked) {
    const first = picked[0].spec;
    const multi = picked.length > 1;
    const title = multi
      ? `📝 ${first.name || '고른 것'} 등 ${picked.length}개에 말풍선 달기`
      : `📝 ${first.name || '고른 것'}에 말풍선 달기`;
    const cur = picked.map(({ spec }) => String(spec.memo || '').trim()).find((t) => t) || '';
    this.openModal({
      title,
      body: `
        <p class="hint">${multi ? `고른 ${picked.length}개에 같은 말풍선을 답니다.` : '고른 대상 위에 📝 말풍선으로 붙습니다.'}</p>
        <label class="field">내용
          <input type="text" id="noteText" maxlength="160" value="${esc(cur)}" placeholder="예: 냉수 공급 / 기존 배관 / 철거 예정" autocomplete="off">
        </label>`,
      actions: [
        { label: '달기', cls: 'accent', onClick: () => {
          const el = $('#noteText');
          const text = el ? String(el.value || '').trim() : '';
          if (!text) return;
          this.applyMemoToSpecs(picked, text);
        } },
        { label: '취소', cls: 'ghost' },
      ],
    });
    setTimeout(() => { const el = $('#noteText'); if (el) { el.focus(); el.select(); } }, 80);
  }

  // 📝 메모 버튼 — 지금 커서 자리에 독립 메모를 놓는다.
  openNewNote() {
    const at = { ...this.cmdCursor };
    this.openModal({
      title: '📝 메모 달기',
      body: `
        <p class="hint">지금 커서 자리 (${fmt(at.x)}, ${fmt(at.y)}, ${fmt(at.z)})m 에 메모를 답니다.
          나중에 3D에서 라벨을 톡 누르면 고치거나 옮기거나 지울 수 있습니다.</p>
        <label class="field">내용
          <input type="text" id="noteText" maxlength="200" placeholder="예: 냉수 공급 / 기존 배관 / 철거 예정" autocomplete="off">
        </label>`,
      actions: [
        { label: '달기', cls: 'accent', onClick: () => {
          const el = $('#noteText');
          const text = el ? String(el.value || '').trim() : '';
          if (!text) return;
          this.pushUndo('📝 메모 달기');
          if (!Array.isArray(this.state.notes)) this.state.notes = [];
          this.state.notes.push({ id: uid('n'), text: text.slice(0, 200), x: r3(at.x), y: Math.max(0, r3(at.y)), z: r3(at.z) });
          this.refreshMemos();
          this.toast('📝 메모를 달았습니다');
        } },
        { label: '취소', cls: 'ghost' },
      ],
    });
    setTimeout(() => { const el = $('#noteText'); if (el) el.focus(); }, 80);
  }

  // 메모 라벨을 눌렀을 때 — 내용 고치기·옮기기·지우기.
  openNoteEditor(id) {
    const note = (this.state.notes || []).find((n) => n.id === id);
    if (!note) return;
    const step = 0.1;
    const mv = (ax, sg) => {
      const el = $('#noteText');
      if (el) note.text = String(el.value || '').slice(0, 200);   // 옮기기 전에 고친 글도 살린다
      note[ax] = r3(Math.max(ax === 'y' ? 0 : -1000, note[ax] + sg * step));
      this.refreshMemos();
      this.openNoteEditor(id);
    };
    this.openModal({
      title: '📝 메모',
      body: `
        <label class="field">내용
          <input type="text" id="noteText" maxlength="200" value="${esc(note.text)}" autocomplete="off">
        </label>
        <div class="prop-section">자리 옮기기 (${fmt(note.x)}, ${fmt(note.y)}, ${fmt(note.z)})m · 보폭 100mm</div>
        <div class="noz-presets">
          <button type="button" class="noz-chip" data-nmv="x:-1">←</button>
          <button type="button" class="noz-chip" data-nmv="x:1">→</button>
          <button type="button" class="noz-chip" data-nmv="z:1">앞</button>
          <button type="button" class="noz-chip" data-nmv="z:-1">뒤</button>
          <button type="button" class="noz-chip" data-nmv="y:1">↑</button>
          <button type="button" class="noz-chip" data-nmv="y:-1">↓</button>
        </div>`,
      actions: [
        { label: '저장', cls: 'accent', onClick: () => {
          const el = $('#noteText');
          const text = el ? String(el.value || '').trim() : '';
          this.pushUndo('📝 메모 수정');
          if (!text) {
            this.state.notes = (this.state.notes || []).filter((n) => n.id !== id);
            this.toast('📝 메모를 지웠습니다');
          } else {
            note.text = text.slice(0, 200);
            this.toast('📝 메모를 고쳤습니다');
          }
          this.refreshMemos();
        } },
        { label: '삭제', cls: 'danger', onClick: () => {
          this.pushUndo('📝 메모 삭제');
          this.state.notes = (this.state.notes || []).filter((n) => n.id !== id);
          this.refreshMemos();
          this.toast('📝 메모를 지웠습니다');
        } },
        { label: '닫기', cls: 'ghost' },
      ],
    });
    const root = $('#modalBody');
    if (root) {
      root.querySelectorAll('[data-nmv]').forEach((b) => b.addEventListener('click', () => {
        const [ax, sg] = String(b.dataset.nmv).split(':');
        mv(ax, Number(sg) || 1);
      }));
    }
  }

  // ── MOV 밸브 구동부·색 (v145) ──────────────────────────────────────────────
  // 다이어프램형(파란 공압 구동기·기본) ↔ 전동(모터)형(핸드휠 포함), 구동기 하우징 색(파랑/적색).
  movFields(spec) {
    if (!spec || spec.type !== 'mov') return '';
    const style = movStyleOf(spec);
    const col = movActColorOf(spec);
    const styleOpts = MOV_STYLES.map((k) => `<option value="${k}"${style === k ? ' selected' : ''}>${MOV_STYLE_LABELS[k]}</option>`).join('');
    const colOpts = MOV_ACT_COLORS.map((c) => `<option value="${c.value}"${c.value === col ? ' selected' : ''}>${c.label}</option>`).join('');
    return `
        <div class="prop-section">MOV 구동부</div>
        <label class="field">구동 방식<select data-f="movStyle">${styleOpts}</select></label>
        <label class="field">구동기 색<select data-f="actColor">${colOpts}</select></label>
        <p class="hint">지금 — <b>${MOV_STYLE_LABELS[style]}</b> · 스텐 글로브 밸브 바디 + ${style === 'motor' ? '전동 액추에이터·수동 핸드휠' : '파란 U자 요크·다이어프램 챔버·볼트 링'} · 접합 방식은 아래 <b>연결 방식</b>에서 플랜지/나사(단조)를 고릅니다.</p>`;
  }

  // 연결 방식 선택 — 배관은 선택안함(기본)·플랜지·단조 3단계, 부속은 플랜지 ↔ 단조.  // 몸통이 플랜지로 그려지는 부속과 배관에서만 보여 준다 (플랜지 부속 자체는 항상 플랜지).
  connField(spec) {
    if (!spec) return '';
    if (isSideMounted(spec) && !GAUGE_TYPES.has(spec.type)) return '';   // v147 — 외벽 용접 부속은 연결 방식 선택 없음
    const isPipe = spec.kind === 'pipe' || Array.isArray(spec.points);
    if (!isPipe && (!CONN_TYPES.has(spec.type) || spec.type === 'flange')) return '';
    // 맞대기 용접 부속(티·엘보·레듀샤·캡)은 기본이 '선택안함 = 일반 용접'이다 (v98).
    // 그중 플랜지 판을 실제로 그리는 것은 **티의 분기 끝** 하나라, 플랜지 선택은 티에서만 보여 준다.
    const weld = !isPipe && WELD_CONN_TYPES.has(spec.type);
    const weldFlange = weld && spec.type === 'tee';
    const cur = isPipe ? connOf(spec)
      : (spec.conn === 'forged' ? 'forged' : (weld && spec.conn === 'none' ? 'none' : 'flange'));
    // 용접 부속은 '일반 용접'을 꺼내 놓고, 티에서는 플랜지·단조까지 세 가지를 보여 준다.
    const keys = (isPipe || weldFlange) ? ['none', 'flange', 'forged'] : (weld ? ['none', 'forged'] : ['flange', 'forged']);
    const opts = keys.map((m) =>
      `<option value="${m}"${m === cur ? ' selected' : ''}>${weld && m === 'none' ? '일반 용접(선택안함)' : CONN_MODES[m].label}</option>`).join('');
    const mark = cur === 'none' ? (weld ? '일반 용접 · 플랜지 없음' : '매끈 · 플랜지 없음')
      : (cur === 'forged' ? '단조 · 플랜지 없음' : '플랜지 원판');
    return `
        <div class="prop-section">연결 방식 (${isPipe ? '배관 끝단' : '접합'})</div>
        <div class="field-row">
          <label class="field">연결<select data-f="conn">${opts}</select></label>
          <label class="field">도면 표시<span class="readonly">${mark}</span></label>
        </div>`;
  }

  // 방향 선택 — 밸브·피팅을 수평 배관에 눕힐지, 수직 배관에 세울지.
  // (수직으로 세우면 유로가 Y축, 핸들은 옆으로 나온다)
  axisField(spec) {
    if (!isVerticalCapable(spec.type)) return '';
    if (isSideMounted(spec) && !GAUGE_TYPES.has(spec.type)) return '';   // v147 — 외벽 부속 방향은 normal(법선)로만 돈다
    // 진행 방향(dir)으로 놓인 부속은 그 방향을 그대로 보여 준다 — 선반은 눕혀 놓은 것이 아니다.
    const dv = Array.isArray(spec.dir) && spec.dir.length === 3 ? spec.dir : null;
    const dirAxis = dv ? (Math.abs(dv[1]) > 0.9 ? 'y' : (Math.abs(dv[2]) >= Math.abs(dv[0]) ? 'z' : 'x')) : null;
    const cur = dirAxis || (spec.axis === 'y' || spec.axis === 'x' || spec.axis === 'z' ? spec.axis : 'x');
    const opts = ['x', 'z', 'y'].map((a) =>
      `<option value="${a}"${a === cur ? ' selected' : ''}>${AXIS_LABELS[a]}</option>`).join('');
    const now = (dirAxis || spec.axis) === 'y' ? '세움 · 핸들 옆' : '눕힘 · 흐름 방향';
    return `
        <div class="prop-section">방향</div>
        <div class="field-row">
          <label class="field">배관 축<select data-f="axis">${opts}</select></label>
          <label class="field">지금<span class="readonly">${now}${dv ? ' · 배관에 맞춤' : ''}</span></label>
        </div>`;
  }

  // ── 장비 노즐 — 위·아래·왼쪽·오른쪽(펌프는 IN·OUT) 관경 선택 ─────────────
  // 고른 방향만 3D 외벽에 노즐·플랜지가 돌출되고, 그 끝점이 손 그리기 스냅 자리가 된다.
  // 모바일 390px에서도 두 열로 깔끔하게 들어가도록 2열 그리드를 쓴다.
  // 열교환기는 노즐이 정해져 있지 않으므로 자유 배치(hxNozzleFields)로 넘긴다.
  nozzleFields(spec) {
    if (spec.type === 'hx') return this.hxNozzleFields(spec);
    // 탱크 3종(사각·원통·대형)은 노즐 위치가 자유롭다 — wall·높이·가로를 직접 고른다 (v72).
    if (TANK_NOZ_TYPES.has(spec.type)) return this.tankNozzleFields(spec);
    const dirs = nozzleDirsOf(spec.type);
    if (!dirs.length) return '';
    const cur = nozzlesOf(spec);
    const opts = (v) => [`<option value="${NOZZLE_NONE}"${v === NOZZLE_NONE ? ' selected' : ''}>없음</option>`]
      .concat(NOZZLE_SIZES.map((b) => `<option value="${b}"${b === v ? ' selected' : ''}>${b} (${BORES[b].mm}mm)</option>`))
      .join('');
    const pump = spec.type === 'pump' || spec.type === 'mpump';
    const cells = dirs.map((d) => `<label class="field">${NOZZLE_LABELS[d]}
            <select data-noz="${d}" title="${NOZZLE_LABELS[d]} 노즐 관경 — 없음이면 노즐을 그리지 않습니다">${opts(cur[d] || NOZZLE_NONE)}</select>
          </label>`).join('');
    const live = equipNozzles(spec);
    // 노즐 끝 좌표를 한 줄로 보여 준다 — 어느 높이에 물리는지 바로 확인할 수 있게.
    const coords = live.length
      ? live.map((n) => `${NOZZLE_LABELS[n.dir]} ${fmt(n.tip.y)}m`).join(' · ')
      : '지금은 켜진 노즐이 없습니다.';
    const btns = live.map((n) => `<button class="btn small ghost" data-act="noz" data-dir="${n.dir}"
            title="${NOZZLE_LABELS[n.dir]} 노즐 끝(${fmt(n.tip.x)}, ${fmt(n.tip.y)}, ${fmt(n.tip.z)})m 에서 ${n.bore} 배관을 이어 그립니다">📍 ${pump ? (n.dir === 'in' ? 'IN' : 'OUT') : NOZZLE_LABELS[n.dir]}</button>`).join('');
    return `
        <div class="prop-section">노즐 (관경)</div>
        <div class="noz-grid">${cells}</div>
        <p class="noz-tip">노즐 끝 높이 · ${coords}</p>
        ${btns ? `<div class="prop-actions noz-actions">${btns}</div>` : ''}
        <p class="hint">✏️ 손 그리기로 노즐 끝을 누르면 그 높이·관경 그대로 배관이 이어집니다. 3D에서 노즐 끝을 손가락으로 톡 눌러도 그 노즐로 커서·관경이 바로 바뀝니다. 📍는 명령·조이스틱으로 이어 그릴 자리를 잡아 줍니다.</p>`;
  }

  // ── 열교환기 노즐 — 자유 배치 ────────────────────────────────────────────
  // 열교환기는 현장마다 노즐 위치·개수·방향·관경이 다르다. 노즐마다 [위치][방향][관경]을
  // 그대로 고르고, [+ 노즐]로 필요한 만큼 더 뽑고 [✕]로 지운다. 프리셋은 한 번에 고르는 지름길.
  hxNozzleFields(spec) {
    const list = hxNozzlesOf(spec);
    const live = equipNozzles(spec);
    const atOpts = (cur) => HX_AT.map((a) => `<option value="${a}"${a === cur ? ' selected' : ''}>${HX_AT_LABELS[a]}</option>`).join('');
    const dirOpts = (cur) => HX_NOZ_DIRS.map((d) => `<option value="${d}"${d === cur ? ' selected' : ''}>${HX_NOZ_DIR_LABELS[d]}</option>`).join('');
    const boreOpts = (cur) => NOZZLE_SIZES.map((b) => `<option value="${b}"${b === cur ? ' selected' : ''}>${b}</option>`).join('');
    // 같은 자리(위치+방향)에 두 개가 겹쳤는지 — 겹치면 카드에 표시만 해 둔다(지우거나 옮길 수 있게).
    const seen = new Set();
    const dup = new Set();
    list.forEach((n) => {
      const k = `${n.at}|${n.dir}`;
      if (seen.has(k)) dup.add(k);
      seen.add(k);
    });
    const cards = list.map((n, i) => {
      const axial = n.dir === 'left' || n.dir === 'right';
      const liveN = live.find((x) => x.nid === n.nid);
      const where = liveN ? `(${fmt(liveN.tip.x)}, ${fmt(liveN.tip.y)}, ${fmt(liveN.tip.z)})m` : '';
      return `
        <div class="noz-card${dup.has(`${n.at}|${n.dir}`) ? ' warn' : ''}" data-nid="${esc(n.nid)}">
          <div class="noz-card-head">
            <b>N${i + 1}</b>
            <span class="noz-card-at">${HX_AT_LABELS[n.at]} · ${HX_NOZ_DIR_LABELS[n.dir]} · ${n.bore}</span>
            <button type="button" class="noz-mini" data-act="nozgo" data-nid="${esc(n.nid)}"
              title="이 노즐 끝 ${where}에서 이어 그리기">📍</button>
            <button type="button" class="noz-mini del" data-act="nozdel" data-nid="${esc(n.nid)}"
              title="이 노즐 삭제">✕</button>
          </div>
          <div class="noz-grid3 noz-grid4">
            <label class="field">위치<select data-noz-at="${esc(n.nid)}"${axial
    ? ' disabled title="좌·우 끝 노즐은 경판(헤드) 자리에 고정됩니다"'
    : ''}>${atOpts(n.at)}</select></label>
            <label class="field">방향<select data-noz-dir="${esc(n.nid)}">${dirOpts(n.dir)}</select></label>
            <label class="field">관경<select data-noz-bore="${esc(n.nid)}">${boreOpts(n.bore)}</select></label>
            <label class="field" title="플랜지 = 볼트로 체결 · 소켓(니쁠) = 판 없이 소켓 보스만 · 용접 = 배관과 같은 외경의 직관 스텁(맞대기 용접)">연결<select data-noz-conn="${esc(n.nid)}">
              <option value="flange"${nozzleConnOf(n.conn) === 'flange' ? ' selected' : ''}>플랜지</option>
              <option value="socket"${nozzleConnOf(n.conn) === 'socket' ? ' selected' : ''}>소켓(니쁠)</option>
              <option value="weld"${nozzleConnOf(n.conn) === 'weld' ? ' selected' : ''}>용접</option>
            </select></label>
          </div>
          ${dup.has(`${n.at}|${n.dir}`) ? '<p class="noz-warn">⚠ 같은 자리에 노즐이 겹칩니다 — 위치나 방향을 바꿔 주세요.</p>' : ''}
        </div>`;
    }).join('');
    const presetBtns = HX_PRESETS.map((p) => `<button type="button" class="noz-chip${p.key === 'clear' ? ' ghost' : ''}"
            data-act="nozpreset" data-preset="${p.key}">${p.label}</button>`).join('');
    const heights = live.length ? `노즐 ${live.length}개 · 끝 높이 ${live.map((n) => `${fmt(n.tip.y)}m`).join(' · ')}` : '지금은 노즐이 없습니다.';
    return `
        <div class="prop-section">노즐 (열교환기 · 자유 배치)</div>
        <div class="noz-presets">${presetBtns}</div>
        <div class="noz-cards">${cards || '<p class="noz-tip">노즐이 없습니다. [+ 노즐 추가]로 원하는 자리에 뽑으세요.</p>'}</div>
        <div class="prop-actions">
          <button class="btn small accent" data-act="nozadd">＋ 노즐 추가</button>
        </div>
        <p class="noz-tip">${heights}</p>
        <p class="hint">열교환기는 노즐이 정해져 있지 않습니다 — 쉘 좌측·중앙·우측, 좌·우 헤드 중 원하는 자리에서 위·아래·앞·뒤, 또는 좌·우 끝(경판 축방향)으로 뽑습니다. 3D에서 노즐 끝을 톡 눌러도 그 노즐로 커서·관경이 바뀌고, ✏️ 손 그리기 스냅도 같은 자리입니다.</p>`;
  }

  // ── 탱크 3종(사각 · 원통 · 대형) 노즐 — 자유 배치 ───────────────────────
  // 노즐마다 [벽면][높이][가로 위치][관경]을 그대로 고르고, [+ 노즐]로 더 뽑고 [✕]로 지운다.
  // 예전에 끄던 방향별 관경(nozzles: {left:'50A'})과 기본 노즐은 같은 자리·같은 관경의
  // 노즐 카드로 보인다(하위 호환). 모바일 390px에서도 두 줄씩 접혀 들어간다.
  tankNozzleFields(spec) {
    const list = tankNozzlesOf(spec);
    const live = equipNozzles(spec);
    const G = tankDims(spec);
    const hyd = TANK_TYPE_LABELS[spec.type] || '탱크';
    const span = tankHeightSpan(spec);
    const topDepth = tankDepthScale(spec);
    // 면 안 가로 위치 1.0이 몇 m인가 — 사각 옆면은 반폭, 원통은 원주 45° 호 길이
    const latOf = (face) => tankLatScale(spec, face);
    void G;
    const faceOpts = (cur) => TANK_NOZ_FACES.map((f) =>
      `<option value="${f}"${f === cur ? ' selected' : ''}>${TANK_NOZ_FACE_LABELS[f]}</option>`).join('');
    const boreOpts = (cur) => NOZZLE_SIZES.map((b) =>
      `<option value="${b}"${b === cur ? ' selected' : ''}>${b}</option>`).join('');
    // 위치 빠른 선택 — 왼쪽/가운데/오른쪽 + 직접(mm 입력으로 미세 조정)
    const spotOpts = (v, labels) => {
      const keys = [['-1', labels[0]], ['-0.5', `${labels[0]}¼`], ['0', '가운데'], ['0.5', `${labels[1]}¼`], ['1', labels[1]]];
      const hit = keys.find(([k]) => Math.abs(Number(k) - v) < 0.04);
      return keys.map(([k, label]) => `<option value="${k}"${hit && hit[0] === k ? ' selected' : ''}>${label}</option>`)
        .concat(`<option value="custom"${hit ? '' : ' selected'}>직접</option>`).join('');
    };
    const hOpts = (h) => {
      const hit = TANK_HPOS.find(([, v]) => Math.abs(v - h) < 0.06);
      return TANK_HPOS.map(([k, v, label]) =>
        `<option value="${v}"${hit && hit[0] === k ? ' selected' : ''}>${label}</option>`)
        .concat(`<option value="custom"${hit ? '' : ' selected'}>직접</option>`).join('');
    };
    const cards = list.map((n, i) => {
      const liveN = live.find((x) => x.nid === n.nid);
      const where = liveN ? `(${fmt(liveN.tip.x)}, ${fmt(liveN.tip.y)}, ${fmt(liveN.tip.z)})m` : '';
      const cap = n.face === 'top' || n.face === 'bottom';
      const hmm = Math.round(n.h * span * 1000);
      const lat = Math.round(n.u * latOf(n.face) * 1000);
      const dep = Math.round(n.v * topDepth * 1000);
      const nid = esc(n.nid);
      return `
        <div class="noz-card" data-nid="${nid}">
          <div class="noz-card-head">
            <b>N${i + 1}</b>
            <span class="noz-card-at">${tankNozzleLabel(n)} · ${n.bore}</span>
            <button type="button" class="noz-mini" data-act="nozgo" data-nid="${nid}"
              title="이 노즐 끝 ${where}에서 이어 그리기">📍</button>
            <button type="button" class="noz-mini del" data-act="nozdel" data-nid="${nid}"
              title="이 노즐 삭제">✕</button>
          </div>
          <div class="noz-grid">
            <label class="field">벽면<select data-tnz-face="${nid}">${faceOpts(n.face)}</select></label>
            <label class="field">관경<select data-tnz-bore="${nid}">${boreOpts(n.bore)}</select></label>
            <label class="field" title="플랜지 = 볼트로 체결 · 소켓(니쁠) = 판 없이 소켓 보스만 · 용접 = 배관과 같은 외경의 직관 스텁(맞대기 용접)">연결<select data-tnz-conn="${nid}">
              <option value="flange"${nozzleConnOf(n.conn) === 'flange' ? ' selected' : ''}>플랜지</option>
              <option value="socket"${nozzleConnOf(n.conn) === 'socket' ? ' selected' : ''}>소켓(니쁠)</option>
              <option value="weld"${nozzleConnOf(n.conn) === 'weld' ? ' selected' : ''}>용접</option>
            </select></label>
          </div>
          ${cap ? `
          <div class="noz-grid">
            <label class="field">좌우<select data-tnz-u="${nid}">${spotOpts(n.u, ['왼쪽', '오른쪽'])}</select></label>
            <label class="field">좌우 (mm)<input type="number" inputmode="numeric" step="10" data-tnz-umm="${nid}" value="${lat}"></label>
          </div>
          <div class="noz-grid">
            <label class="field">앞뒤<select data-tnz-v="${nid}">${spotOpts(n.v, ['앞', '뒤'])}</select></label>
            <label class="field">앞뒤 (mm)<input type="number" inputmode="numeric" step="10" data-tnz-vmm="${nid}" value="${dep}"></label>
          </div>` : `
          <div class="noz-grid">
            <label class="field">높이<select data-tnz-h="${nid}">${hOpts(n.h)}</select></label>
            <label class="field">바닥에서 (mm)<input type="number" inputmode="numeric" step="10" data-tnz-hmm="${nid}" value="${hmm}"></label>
          </div>
          <div class="noz-grid">
            <label class="field">가로<select data-tnz-u="${nid}">${spotOpts(n.u, ['왼쪽', '오른쪽'])}</select></label>
            <label class="field">가로 (mm)<input type="number" inputmode="numeric" step="10" data-tnz-umm="${nid}" value="${lat}"></label>
          </div>`}
        </div>`;
    }).join('');
    const presetBtns = TANK_PRESETS.map((p) => `<button type="button" class="noz-chip${p.key === 'clear' ? ' ghost' : ''}"
            data-act="nozpreset" data-preset="${p.key}">${p.label}</button>`).join('');
    const heights = live.length
      ? `노즐 ${live.length}개 · ${live.map((n) => `${n.label} ${fmt(n.tip.y)}m`).join(' · ')}`
      : '지금은 노즐이 없습니다.';
    return `
        <div class="prop-section">노즐 (${hyd} · 자유 배치)</div>
        <div class="noz-presets">${presetBtns}</div>
        <div class="noz-cards">${cards || '<p class="noz-tip">노즐이 없습니다. [+ 노즐 추가]로 원하는 벽면·높이에 뽑으세요.</p>'}</div>
        <div class="prop-actions">
          <button class="btn small accent" data-act="nozadd">＋ 노즐 추가</button>
        </div>
        <p class="noz-tip">${heights}</p>
        <p class="hint">벽면은 탱크 기준 왼쪽·오른쪽·앞쪽·뒤쪽·위·아래입니다. 높이는 바닥에서 mm로, 가로는 그 면의 가운데에서 mm로 맞춥니다(원통은 둘레 45°까지). 3D에서 노즐 끝을 톡 누르면 그 노즐로 커서·관경이 바뀌고, ✏️ 손 그림기 스냅도 같은 자리입니다. 배관 끝을 탱크 벽면 가까이 가져가면 그 높이·자리에 노즐이 저절로 맞춰집니다.</p>`;
  }

  // 복사 · 붙여넣기 줄 — 장비·배관 속성 창의 액션 버튼 줄에 들어간다 (v72).
  // 펌프·탱크를 나란히 여러 대 놓을 때 한 번씩만 누르면 된다.
  copyPasteRow(spec) {
    const has = !!(this.clipboard && this.clipboard.spec);
    const nm = has ? this.clipboard.spec.name : '';
    return `
        <div class="prop-actions copy-actions">
          <button class="btn small ghost" data-act="copy"
            title="이 장비의 사양(관경·노즐 배치·회전·색)을 통째로 복사합니다">📋 복사</button>
          <button class="btn small ghost" data-act="paste"
            title="${has ? `복사한 ${esc(nm)}을(를) 바로 옆에 나란히 붙입니다` : '붙여넣을 것이 없습니다 — 먼저 [📋 복사]를 누르세요'}">📌 붙여넣기</button>
        </div>`;
  }

  updatePipeSummary() {
    const spec = this.getSelectedSpec();
    const el = $('.pipe-summary');
    if (spec && el && spec.points) el.textContent = `길이 ${fmt(pipeLength(spec.points))} m · 점 ${spec.points.length}개`;
  }

  updateStats() {
    const eq = this.state.equipment.length;
    const pp = this.state.pipes.length;
    const total = this.state.pipes.reduce((a, p) => a + pipeLength(p.points), 0);
    $('#sceneCount').textContent = `장비 ${eq} / 배관 ${pp}`;
    $('#sceneName').textContent = this.state.name || '내 배관 도면';
    $('#stats').innerHTML =
      `장비 <b>${eq}</b>개 · 배관 <b>${pp}</b>개 · 총 배관 길이 <b>${fmt(total)}</b>m<br>` +
      `단위: 미터(m) · 1m 격자 · 내보내기: Fusion 360(.py) / .obj / .json`;
  }

  // ── 장비·배관 편집 ───────────────────────────────────────
  pushUndo(label) {
    // 커서·관경·재질까지 같이 기억해 두어야 실행취소할 때 그리던 자리로 정확히 돌아간다.
    this.undoStack.push({
      snap: JSON.stringify(this.state),
      label,
      cur: {
        p: { ...this.cmdCursor },
        bore: this.cmdBore,
        material: this.cmdMaterial,
        conn: this.cmdConn,
        axis: this.cmdAxis,
        sign: this.cmdSign,
        rot: this.cmdRot,
        marked: this.cmdMarked,
        dir: this.lastDirV ? { ...this.lastDirV } : null,
      },
    });
    if (this.undoStack.length > 30) this.undoStack.shift();
  }

  undo() {
    const u = this.undoStack.pop();
    if (!u) { this.toast('되돌릴 작업이 없습니다.'); return; }
    this.closeHandDim();   // 치수 창이 가리키던 구간이 사라질 수 있다
    this.state = normalizeState(JSON.parse(u.snap));
    this.selection = null;
    this.multiSel = [];
    this.multiMode = false;
    if (u.cur) {
      this.cmdBore = u.cur.bore;
      this.updatePadInfo();
      this.cmdMaterial = u.cur.material;
      this.cmdConn = connOf({ conn: u.cur.conn });
      this.cmdAxis = u.cur.axis;
      this.cmdSign = u.cur.sign;
      this.cmdRot = u.cur.rot;
      this.cmdMarked = u.cur.marked;
      this.cmdCursor = { ...u.cur.p };
      this.lastDirV = u.cur.dir ? { ...u.cur.dir } : null;
      this.updateCmdMarker();
      this.updatePadInfo();
    }
    this.rebuild();
    this.toast(`되돌렸습니다 · ${u.label}`);
  }

  // ── 🎓 예시 도면 (v90) ─────────────────────────────────────
  // 예전의 「샘플 씬」은 발전소 계통 도면이라 지웠다. 대신 **튜토리얼 8단계 결과**를 그대로 보여 준다 —
  // 펌프 1대 · Y자 스트레이너(45°) · 게이트밸브 · 플랜지 · 배관 1000mm · 왼쪽 엘보 · 배관 500mm.
  // 튜토리얼과 같은 동작을 부르므로 두 곳의 그림이 어긋나지 않고, 기밀로 다룰 현장 정보가 없다.
  loadExample() {
    this.pushUndo('예시 도면');
    // v137 — 2D·P&ID 모드에서 눌러도 예시는 늘 3D 명령 경로로 만든다.
    //  예전에는 runCommandLine 이 2D 경로(twoD.runCommand)로 가서 '엘보 왼쪽' 이 꺾이지 않고
    //  1,000·500 이 일직선으로 이어져 합계 1,500 하나로 합쳐졌다(뮤즈 v136 재검증).
    const prevMode = this.mode;
    if (prevMode !== '3d') this.setMode('3d', true);
    // v137 — 예시 도면은 언제 불러도 같은 모양이 되도록 명령 커서·진행 방향·관경을 처음 상태로
    this.cmdCursor = { x: 0, y: 0.5, z: 0 };
    this.cmdRot = 0; this.cmdAxis = 'x'; this.cmdSign = 1;
    this.lastDirV = null; this.cmdMarked = false; this.pending = null; this.diag45 = false;
    this.cmdBore = '50A'; this.cmdMaterial = 'carbon'; this.cmdConn = 'none';
    this.state = emptyState();
    this.state.name = '튜토리얼 예시 도면';
    this.selection = null;
    this.focusView = null;      // v121 — 새 도면은 전체 보기로 시작
    this.planSrc = null;
    TUTORIAL_STEPS.forEach((st) => {
      let ok = false;
      try { ok = !!st.done(this); } catch (e) { ok = false; }
      if (ok) return;
      try { st.demo(this); } catch (e) { console.warn('예시 도면', e); }
    });
    this.selection = null;
    this.rebuild();
    this.syncPlanInputs();
    this.setView('iso');
    // 보던 2D 화면으로 돌아간다 — 이제 1,000·500 이 분리된 예시 도면이 제대로 보인다
    if (prevMode !== '3d') this.setMode(prevMode, true);
    this.toast('튜토리얼 예시 도면을 불러왔습니다 — ☰ → 🎓 튜토리얼로 직접 따라 그려 보세요.');
  }

  addEquipment(type, opts) {
    const t = EQUIP_TYPES[type];
    if (!t) return;
    const extra = opts || {};    // 커서가 배관 끝에 찍혀 있으면 그 끝에 접합면을 정확히 맞춰 놓는다 —
    // 예전에는 화면 가운데(카메라 중심)에 놓여 배관과 떨어져 '엘보가 안 이어진다'고 보였다.
    if (this.cmdMarked && (type === 'elbow' || type === 'elbow45' || INLINE_TYPES.has(type))) {
      this.addFittingAtCursor(type);
      return;
    }
    const target = this.controls.target;
    // 2D 모드에서는 화면 가운데(또는 마지막으로 톡 찍은 자리)에 놓는다 — 카메라가 아니라 2D 좌표.
    const twoTarget = (this.mode !== '3d' && this.twoD) ? this.twoD.targetWorld() : null;
    // 지금 넣는 부속은 **지금 작업 중인 관경**을 그대로 물려받는다 (v76).
    // (예전에는 팔레트로 넣은 티가 늘 표 기본값 100A로 들어가, 고른 80A 배관에 100A 티가 박혔다)
    const boreIn = isBoreSized(type) || type === 'tee' || type === 'reducer' || type === 'elbow' || type === 'elbow45'
      ? this.inheritedBore() : this.cmdBore;
    const spec = makeEquipment(type, {
      x: Math.round((twoTarget ? twoTarget.x : target.x) * 2) / 2,
      y: 0,
      z: Math.round((twoTarget ? twoTarget.z : target.z) * 2) / 2,
      bore: boreIn,
      bore1: boreIn,
      conn: this.cmdConn,
      ...(extra.hxType ? { hxType: extra.hxType } : {}),
      ...(extra.pumpType ? { pumpType: extra.pumpType } : {}),
    });
    if (boreIn !== this.cmdBore && (isBoreSized(type) || type === 'tee' || type === 'reducer')) this.setCmdBore(boreIn, true);
    this.pushUndo(t.label + ' 추가');
    if (isSideMounted(spec)) attachGaugeToPipe(this.state.pipes, spec);
    this.state.equipment.push(spec);
    // v136 — 놓은 자리가 기존 접합면·중심축에 1~15mm 미세하게 어긋났으면 0.0mm로 맞춘다.
    if (this.magnetSnap) this.microAlignSnap([spec], {});
    this.lastAdded = { kind: 'equipment', id: spec.id };
    this.selection = { kind: 'equipment', id: spec.id };
    this.rebuild();
    // v92 — 빈 그리드에 처음 놓은 장비는 점처럼 작다. 화면 가운데로 부드럽게 다가간다.
    if (!twoTarget) {
      this.focusNewEquipment(spec, {
        first: this.state.equipment.length === 1 && this.state.pipes.length === 0,
        force: this.state.equipment.length === 1 && this.state.pipes.length === 0,
      });
    } else if (this.twoD) {
      this.twoD.schedule();
    }
    this.toast(`${t.label}${extra.hxType ? ` (${HX_TYPE_LABELS[extra.hxType]})` : ''}${extra.pumpType ? ` (${PUMP_TYPE_LABELS[extra.pumpType]})` : ''}을(를) 추가했습니다. 속성 패널에서 위치·크기를 조정하세요.`);
  }

  // ── ☰ → 장비 탭에서 놓은 직후 (v91) ─────────────────────────
  // 모바일에서는 서랍(☰)과 속성 시트가 3D를 덮고 있어, 장비·부속을 놓자마자 방금 놓인 것이
  // 보이지 않았다(2026-11-30 `32656`). 놓은 뒤에는 서랍을 닫고 속성 시트도 닫아 3D를 보여 준다.
  // 회전·크기는 3D에서 그 부속을 톡 누르면(속성창) 다시 바꿀 수 있다.
  revealNewPlacement() {
    if (window.innerWidth > 860) return;
    this.setDrawerOpen(false);
    if (this.selection) {
      this.selection = null;
      this.multiSel = [];
      this.multiMode = false;
      this.renderProps();
    }
    // 놓인 자리가 화면 밖이면 커서를 화면 가운데로 당겨 바로 보이게 한다(배관 끝에 붙인 경우).
    // (v92 — 방금 장비로 다가가는 카메라 이동이 시작됐으면 그대로 둔다)
    if (this.cmdMarked && this.centerCursor
      && !(this.lastFocusAt && performance.now() - this.lastFocusAt < 700)) {
      try { this.centerCursor(240); } catch (e) { /* ignore */ }
    }
  }

  // 열교환기·펌프는 타입이 여러 가지 — 배치 전에 무엇을 쓸지 먼저 고른다.
  chooseAndAdd(type, fromPalette) {
    if (type === 'pump') { this.choosePumpType(fromPalette); return; }
    if (type !== 'hx') {
      this.addEquipment(type);
      if (fromPalette) this.revealNewPlacement();
      return;
    }
    const btns = HX_TYPES.map((k) => ({
      label: HX_TYPE_LABELS[k],
      keep: true,
      onClick: () => { this.closeModal(); this.addEquipment('hx', { hxType: k }); if (fromPalette) this.revealNewPlacement(); },
    }));
    btns.push({ label: '취소', cls: 'ghost' });
    this.openModal({
      title: '열교환기 타입 선택',
      body: `<p class="hint">쉘앤튜브 열교환기의 양 끝 모양을 고르세요. 배치한 뒤 속성 패널에서 언제든 바꿀 수 있습니다.</p>
        <div class="hx-type-list">
          ${HX_TYPES.map((k) => `<button class="hx-type" data-hx="${k}">
            <b>${HX_TYPE_LABELS[k]}</b><span>${HX_TYPE_DESC[k]}</span></button>`).join('')}
        </div>`,
      actions: [{ label: '취소', cls: 'ghost' }],
    });
    const root = $('#modalBody');
    if (root) {
      root.querySelectorAll('[data-hx]').forEach((b) => b.addEventListener('click', () => {
        const k = b.dataset.hx;
        this.closeModal();
        this.addEquipment('hx', { hxType: k });
        if (fromPalette) this.revealNewPlacement();
      }));
    }
  }

  // 펌프 모양 고르기 (v122) — "기본적으로 많이 쓰는 건 입형·횡형 펌프를 많이 써"(사용자 2026-12-16)
  choosePumpType(fromPalette) {
    this.openModal({
      title: '펌프 모양 선택',
      body: `<p class="hint">현장에서 많이 쓰는 모양을 고르세요. 배치한 뒤 속성 패널에서 언제든 바꿀 수 있습니다.</p>
        <div class="hx-type-list">
          ${PUMP_TYPES.map((k) => `<button class="hx-type${k === PUMP_DEFAULT_TYPE ? ' on' : ''}" data-pump="${k}">
            <b>${PUMP_TYPE_LABELS[k]}</b><span>${PUMP_TYPE_DESC[k]}</span></button>`).join('')}
        </div>`,
      actions: [{ label: '취소', cls: 'ghost' }],
    });
    const root = $('#modalBody');
    if (root) {
      root.querySelectorAll('[data-pump]').forEach((b) => b.addEventListener('click', () => {
        const k = b.dataset.pump;
        this.closeModal();
        this.addEquipment('pump', { pumpType: k });
        if (fromPalette) this.revealNewPlacement();
      }));
    }
  }

  // 커서(배관 끝)에 인라인 부속을 놓을 때의 진행 방향 — 마지막으로 그은 방향.
  inlineDirAtCursor() {
    const v = this.lastDirV;
    const l = v ? Math.hypot(v.x, v.y, v.z) : 0;
    if (l > 1e-6) return { x: r3(v.x / l), y: r3(v.y / l), z: r3(v.z / l) };
    const h = this.headingFromRot(this.cmdRot);
    return h.axis === 'x' ? { x: h.sign, y: 0, z: 0 }
      : h.axis === 'z' ? { x: 0, y: 0, z: h.sign } : { x: 0, y: h.sign, z: 0 };
  }

  // 엘보가 꺾이는 방향 — 수평 배관이면 위(+Y), 수직 배관이면 +X.
  // 조이스틱에서 고른 방향을 3D 벡터로 — 45° 모드의 위·아래·수평 대각선까지 그대로 넘긴다(v93).
  // padDirV()는 90° 직각만 넘기므로(부속 자세 계산이 축 하나를 전제로 하는 곳이 있다),
  // 엘보 방향에만 이 함수를 쓴다.
  padDirAny() {
    const sel = this.pending;
    if (!sel) return null;
    if (sel.op === 'seg' && sel.axis) return this.padDirV();
    if (sel.op === 'diag') {
      // v128 — 수평 방향(←·→·앞·뒤)을 골랐으면 **높이를 섞지 않고 바닥면 45°** 로 꺾는다.
      //  예전에는 언제나 y = ±0.707 을 섞어 반환해, 수평 배관 끝에서 ← + 45° 로 45° 엘보를
      //  놓으면 왼쪽 45°가 아니라 **위로 들려** 앉았다(사용자 2026-12-17 `34597`).
      if (sel.axis === 'x' || sel.axis === 'z') return this.horizDiagVec(sel.axis, sel.sign);
      const c = Math.SQRT1_2;
      const h = sel.axis ? this.dirToWorld(sel.axis, sel.sign)
        : (this.cmdAxis !== 'y' ? { axis: this.cmdAxis, sign: this.cmdSign } : this.heading());
      const vert = (sel.vert || 1) < 0 ? -1 : 1;
      return {
        x: r3((h.axis === 'x' ? (h.sign < 0 ? -1 : 1) : 0) * c),
        y: r3(vert * c),
        z: r3((h.axis === 'z' ? (h.sign < 0 ? -1 : 1) : 0) * c),
      };
    }
    if (sel.op === 'diagxz') return this.horizDiagVec(sel.axis, sel.sign);
    return null;
  }

  // 조이스틱에서 고른 방향을 **90° 직각 축 하나**로만 돌려준다 (v128).
  //  90° 엘보·부속은 대각선 방향을 받으면 꺾임이 90°가 아니게 되므로, 45° 모드에서도
  //  고른 쪽 수평 축(←·→·앞·뒤) 또는 위·아래만 넘긴다.
  padAxisPick() {
    const sel = this.pending;
    if (!sel) return null;
    if (sel.op === 'diag' && sel.axis == null) {
      return { x: 0, y: (sel.vert || 1) < 0 ? -1 : 1, z: 0 };
    }
    if (!sel.op || !sel.axis) return null;
    const w = this.dirToWorld(sel.axis, sel.sign);
    return {
      x: w.axis === 'x' ? w.sign : 0,
      y: w.axis === 'y' ? w.sign : 0,
      z: w.axis === 'z' ? w.sign : 0,
    };
  }

  // 45° 모드에서 고른 경사 종류(위·아래·수평)에 맞는 꺾임 방향 (v93)
  diagTurnFor(d) {
    if (this.diagMode === 'down' && Math.abs(d.y) < 0.9) return { x: 0, y: -1, z: 0 };
    if (this.diagMode === 'xz' && Math.abs(d.y) < 0.9) {
      return this.perpTurn(d, true) || { x: 0, y: 0, z: 1 };
    }
    return this.turnDirFor(d);
  }
  turnDirFor(d) {
    if (Math.abs(d.y) < 0.9) return { x: 0, y: 1, z: 0 };
    return { x: 1, y: 0, z: 0 };
  }

  // 화면 오른쪽(수평) 월드 벡터 — "왼쪽/오른쪽으로 꺾기"를 화면 기준으로 정할 때 쓴다(v91)
  screenRight() {
    const f = new THREE.Vector3();
    this.camera.getWorldDirection(f);
    f.y = 0;
    if (f.lengthSq() < 1e-8) return { x: 1, y: 0, z: 0 };
    f.normalize();
    return { x: -f.z, y: 0, z: f.x };   // 오른쪽 = 전방 × 위(0,1,0)
  }

  // 진행 방향 d 를 위(Y)축으로 90° 돌려 화면 왼쪽(또는 오른쪽)으로 꺾는 방향.
  // "엘보 왼쪽"처럼 말한 방향이 진행 축과 나란할 때(곧게/되돌아) 위로 솟지 않게 이쪽을 쓴다.
  perpTurn(d, screenLeft) {
    if (!d || Math.abs(d.y) > 0.9) return null;
    const r = this.screenRight();
    const a = { x: d.z, y: 0, z: -d.x };      // Y축 +90°
    const b = { x: -d.z, y: 0, z: d.x };     // Y축 −90°
    const sa = a.x * r.x + a.z * r.z;        // 화면 오른쪽 성분
    const sb = b.x * r.x + b.z * r.z;
    const pick = screenLeft ? (sa <= sb ? a : b) : (sa >= sb ? a : b);
    const l = Math.hypot(pick.x, pick.z) || 1;
    return { x: r3(pick.x / l), y: 0, z: r3(pick.z / l) };
  }

  // 조이스틱에서 골라 둔 90° 방향 → 월드 단위벡터 (「내 시점 기준」·「도면 축 기준」 반영).
  // 부속을 놓을 때 이 방향을 **출구 방향**으로 쓴다.
  padDirV() {
    // 엘보·부속을 놓을 때 쓰는 방향 — 직각(seg)을 골랐을 때만 넘긴다.
    // 45° 경사(diag)는 엘보 방향 계산이 축 하나를 전제하므로 넘기지 않는다 (v85 점검).
    const sel = this.pending;
    if (!sel || sel.op !== 'seg' || !sel.axis) return null;
    const w = this.dirToWorld(sel.axis, sel.sign);
    return {
      x: w.axis === 'x' ? w.sign : 0,
      y: w.axis === 'y' ? w.sign : 0,
      z: w.axis === 'z' ? w.sign : 0,
    };
  }

  // 라이브러리에서 고른 인라인 부속을 배관 끝(커서)에 붙인다.
  //  · 엘보 — 들어오는 쪽 접합면을 커서에 딱 맞추고(꺾임점은 face만큼 앞),
  //           나가는 방향으로 커서를 옮겨 바로 이어 그릴 수 있게 한다.
  //  · 그 밖(밸브·티·레듀샤 등) — 들어오는 접합면이 커서에 닿게 중심을 w/2 앞에 두고
  //           출구 끝으로 커서를 옮긴다. 부속은 배관 축(dir)에 맞춰 돌려 놓는다.
  // 커서 근처의 접합면 — 장비·티 노즐 끝, 플랜지 양면, 배관 끝.
  //  · p = 접합면 중심, axis = 그 면에서 배관이 나가는 방향, bore = 그 면의 관경
  //  플랜지에 배관 없이 바로 엘보·티·레듀샤를 용접하는 경우에도 이 면에 정확히 맞춘다.
  portNearCursor(radius) {
    const all = this.portsNearCursor(radius);
    return all.length ? all[0] : null;
  }

  // 커서 근처 접합면 **전부** — 가까운 순서 (v113).
  //  · 장비 노즐·접합면 → 플랜지 양면 → 배관 양끝 순으로 모으고 거리순으로 정렬한다.
  //  · 부속을 놓을 때 가장 가까운 면이 이미 배관으로 막혀 있으면 다음 면을 쓸 수 있다.
  portsNearCursor(radius) {
    const r = radius || 0.3;
    const cur = this.cmdCursor;
    const out = [];
    const take = (p, axis, bore, label, extra) => {
      if (!p || !axis) return;
      const d = Math.hypot(p.x - cur.x, p.y - cur.y, p.z - cur.z);
      if (d > r) return;
      out.push({ p: { x: p.x, y: p.y, z: p.z }, axis: { ...axis }, bore: bore || null, d, label, ...(extra || {}) });
    };
    this.state.equipment.forEach((e) => {
      // 노즐의 연결 타입(플랜지/소켓)도 함께 넘긴다 — 소켓 노즐에 붙이면 단조 부속으로 단다(v94).
      equipPorts(e).forEach((n) => take(n.tip, n.axis, n.bore, `${e.name} ${n.label || ''}`.trim(),
        { conn: n.conn || null }));
      if (e.type === 'flange') {
        // 플랜지 부속은 두 면이 모두 접합면 — 가까운 쪽을 고른다
        let ux = 1;
        let uy = 0;
        let uz = 0;
        if (Array.isArray(e.dir) && e.dir.length === 3) {
          const l = Math.hypot(e.dir[0], e.dir[1], e.dir[2]) || 1;
          ux = e.dir[0] / l; uy = e.dir[1] / l; uz = e.dir[2] / l;
        } else if (e.axis === 'y') { ux = 0; uy = 1; uz = 0; }
        const half = (e.w || 0) / 2;
        [1, -1].forEach((sgn) => {
          take({ x: e.x + ux * half * sgn, y: e.y + uy * half * sgn, z: e.z + uz * half * sgn },
            { x: ux * sgn, y: uy * sgn, z: uz * sgn }, e.bore, `${e.name} ${sgn > 0 ? '출구' : '입구'}`);
        });
      }
    });
    this.state.pipes.forEach((pipe) => {
      const pts = pipe.points || [];
      if (pts.length < 2) return;
      const a = pts[0];
      const b = pts[1];
      const z = pts[pts.length - 2];
      const y = pts[pts.length - 1];
      const u1 = { x: a.x - b.x, y: a.y - b.y, z: a.z - b.z };
      const l1 = Math.hypot(u1.x, u1.y, u1.z) || 1;
      take(a, { x: u1.x / l1, y: u1.y / l1, z: u1.z / l1 }, pipe.bore, `${pipe.name} 시작`);
      const u2 = { x: y.x - z.x, y: y.y - z.y, z: y.z - z.z };
      const l2 = Math.hypot(u2.x, u2.y, u2.z) || 1;
      take(y, { x: u2.x / l2, y: u2.y / l2, z: u2.z / l2 }, pipe.bore, `${pipe.name} 끝`);
    });
    // 가까운 순 (같은 거리면 장비·플랜지가 배관 끝보다 먼저 — 예전 순서 그대로)
    return out.map((c, i) => ({ c, i })).sort((p, q) => (p.c.d - q.c.d) || (p.i - q.i)).map((x) => x.c);
  }

  // 접합면(p)에서 u 방향으로 부속이 놓일 자리가 **이미 있는 배관 몸통**과 겹치는가 (v113).
  //  · 배관 중심선 선분의 **안쪽**을 지나가면 겹친다. 배관 끝 너머로 나가는 배치는 통과 —
  //    그래야 배관 끝에 부속을 이어 붙이는 정상 배치가 막히지 않는다.
  fittingHitsPipe(p, u, len, rFit) {
    const R = Math.max(0.008, Number(rFit) || 0.03);
    const L = Math.max(0.01, Number(len) || 0.03);
    const pipes = this.state.pipes || [];
    if (!pipes.length) return false;
    const N = Math.max(4, Math.min(14, Math.round(L / 0.02)));
    for (let i = 1; i <= N; i += 1) {
      const t = (i / N) * L;
      const sx = p.x + u.x * t;
      const sy = p.y + u.y * t;
      const sz = p.z + u.z * t;
      for (const pipe of pipes) {
        const pts = pipe.points || [];
        const rp = (boreOd(pipe.bore) / 2) + R * 0.6;
        for (let j = 1; j < pts.length; j += 1) {
          const a = pts[j - 1];
          const b = pts[j];
          const vx = b.x - a.x;
          const vy = b.y - a.y;
          const vz = b.z - a.z;
          const L2 = vx * vx + vy * vy + vz * vz;
          if (L2 < 1e-9) continue;
          const tt = ((sx - a.x) * vx + (sy - a.y) * vy + (sz - a.z) * vz) / L2;
          if (tt <= 0.02 || tt >= 0.98) continue;              // 배관 몸통 안쪽만
          const qx = a.x + vx * tt;
          const qy = a.y + vy * tt;
          const qz = a.z + vz * tt;
          if (Math.hypot(sx - qx, sy - qy, sz - qz) <= rp) return true;
        }
      }
    }
    return false;
  }

  // ── ✂️ 직관 절단 길이 (v84) ──────────────────────────────────────────
  // 배관의 점 두 개 사이(pts[i-1]~pts[i])가 곧 **실제 직관**이다. 양 끝에 부속이 물려 있으면
  // 중심선은 그 부속의 중심~면 값만큼 더 길어진다. 절단 길이는 저장된 직관 길이 그대로다.
  //
  // fittingAt(p, dir, tol) — 그 점에 0mm로 물린 부속의 중심~접합면 값(m)과 이름.
  //  · 티 : 직진 C · 분기 M (store.js TEE_C / TEE_M — 이경 티는 분기가 짧다)
  //  · 레듀샤 : 전체 길이 H의 절반 · 엘보 : face(B) · 플랜지·밸브 : 면간의 절반
  //  (spec.w가 표와 달라도 메시·포트와 정확히 맞도록 중심→접합면 거리를 그대로 쓴다)
  fittingAt(p, dirV, opts) {
    if (!p) return null;
    const o = opts || {};
    const lim = o.tol == null ? 0.012 : o.tol;
    const extra = o.extra;
    const types = o.types || null;   // null = 모든 부속
    const list = extra && extra.length ? this.state.equipment.concat(extra) : this.state.equipment;
    let best = null;
    list.forEach((e) => {
      if (!e || !e.type || !EQUIP_TYPES[e.type]) return;
      if (types && !types.has(e.type)) return;
      // 장비(펌프·탱크·헤더·열교환기)는 배관을 이어 그리는 상대지 직관을 먹는 부속이 아니다.
      if (EQUIP_TYPES[e.type].cat === 'equip') return;
      equipConnectFaces(e).forEach((n) => {
        if (!n || !n.tip) return;
        const d = Math.hypot(n.tip.x - p.x, n.tip.y - p.y, n.tip.z - p.z);
        if (d > lim) return;
        // 배관 방향과 면의 바깥 방향이 나란해야 그 면에 물린 배관이다.
        if (dirV && n.axis) {
          const dot = n.axis.x * dirV.x + n.axis.y * dirV.y + n.axis.z * dirV.z;
          if (Math.abs(dot) < 0.9) return;
        }
        const value = Math.hypot(n.tip.x - e.x, n.tip.y - e.y, n.tip.z - e.z);
        if (!(value > 0.001)) return;
        if (best && d >= best.d) return;
        // 표시용 표준값 — 좌표가 mm로 반올림돼도 63.5mm처럼 표 값을 그대로 보여 준다.
        let std = value;
        if (e.type === 'tee') {
          const td = teeDims(e.bore1, e.bore2);
          std = n.nid === 'branch' ? td.M : td.C;
        } else if (e.type === 'reducer') {
          std = reducerDims(e.bore1, e.bore2).H / 2;
        } else if (e.type === 'elbow' || e.type === 'elbow45') {
          std = elbowDims(e.type, e.bore || '100A').face;
        }
        best = {
          d, value, std, spec: e, port: n, type: e.type,
          label: e.type === 'tee'
            ? (n.nid === 'branch' ? '티 분기' : '티 직진')
            : (EQUIP_TYPES[e.type].label || '부속'),
        };
      });
    });
    return best;
  }

  // 이어 그릴 때 **입력한 길이에서 빼는** 부속값 — 티·레듀샤만.
  //  (플랜지·밸브·90° 엘보는 접합면 기준으로 그려 왔다 — v78 사용자 확정:
  //   플랜지 끝에서 100mm라고 하면 직관 100mm다)
  fitAllowanceAt(p, dirV, extra, tol) {
    return this.fittingAt(p, dirV, { extra, tol, types: FIT_DEDUCT_TYPES });
  }

  // 한 구간의 절단 길이·중심선 길이와 양 끝에 물린 부속 값.
  segCutInfo(pipe, i) {
    const pts = (pipe && pipe.points) || [];
    const a = pts[i - 1];
    const b = pts[i];
    if (!a || !b) return null;
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const dz = b.z - a.z;
    const cut = Math.hypot(dx, dy, dz);
    const dir = cut > 1e-6 ? { x: dx / cut, y: dy / cut, z: dz / cut } : null;
    const fa = this.fittingAt(a, dir);
    const fb = this.fittingAt(b, dir);
    const center = cut + (fa ? fa.std : 0) + (fb ? fb.std : 0);
    return { index: i, cut, center, fa, fb, dir, bore: (pipe && pipe.bore) || '100A' };
  }

  // ✂️ 직관 절단 길이 직접 수정 (v1.0.21)
  //  · 사용자(2026-12-09): "양쪽에 물린것이 없으면 어느방향으로 길어져도 상관없는데 한곳이라도
  //    물려있으면 안물려있는 쪽으로 길어져야돼"
  //  · 물린 쪽 점은 그대로 두고 **안 물린 쪽 끝**으로만 줄고 는다(그래야 엘보·티에 물린
  //    면이 떨어지거나 파고들지 않는다). 둘 다 안 물렸으면 끝점(b) 쪽으로.
  //  · 절단 길이 ↔ 중심선 길이: 입력값 + 양 끝 부속값(티 C·레듀샤 H/2·엘보 face) = 새 중심선.
  setSegCut(pipe, i, mmValue) {
    const pts = pipe && pipe.points;
    if (!Array.isArray(pts) || i < 1 || i >= pts.length) return null;
    const cur = this.segCutInfo(pipe, i);
    if (!cur || !cur.dir) return null;
    const wantMm = Number(mmValue);
    if (!Number.isFinite(wantMm)) return null;
    const want = Math.max(10, wantMm) / 1000;                     // 최소 10mm
    const fa = cur.fa ? cur.fa.std : 0;
    const fb = cur.fb ? cur.fb.std : 0;
    const newCenter = Math.max(0.01, want + fa + fb);
    const delta = newCenter - cur.center;
    if (Math.abs(delta) < 1e-6) return null;
    const startAttached = i === 1 ? this.pipeEndAttached(pipe, 'start') : true;
    const endAttached = i === pts.length - 1 ? this.pipeEndAttached(pipe, 'end') : true;
    // 물린 쪽을 고정하고 **안 물린 쪽**으로만 늘린다.
    //  · 시작만 물림 → 끝(b) 이동 · 끝만 물림 → 시작(a) 이동
    //  · 둘 다 열림·둘 다 물림 → 끝(b) 이동 (사용자 지시 2026-12-09)
    const growEnd = !(!startAttached && endAttached);
    const d = cur.dir;
    // 커서가 이 배관의 끝에 서 있었는지 — 옮기기 전에 확인한다
    const cursorAtEnd = this.cmdOnPipeEnd(pipe, this.cmdCursor);
    this.pushUndo('배관 길이 수정');
    if (growEnd) {
      // 끝점(b)과 그 뒤 점들을 진행 방향으로 — 물린 쪽(a)은 그대로
      for (let j = i; j < pts.length; j += 1) {
        pts[j] = { x: r3(pts[j].x + d.x * delta), y: Math.max(0, r3(pts[j].y + d.y * delta)), z: r3(pts[j].z + d.z * delta) };
      }
    } else {
      // 시작점(a)과 그 앞 점들을 반대 방향으로 — 물린 쪽(b)은 그대로
      for (let j = 0; j <= i - 1; j += 1) {
        pts[j] = { x: r3(pts[j].x - d.x * delta), y: Math.max(0, r3(pts[j].y - d.y * delta)), z: r3(pts[j].z - d.z * delta) };
      }
    }
    const movedEnd = growEnd ? pts[pts.length - 1] : pts[0];
    if (cursorAtEnd) this.setCmdCursor({ x: movedEnd.x, y: movedEnd.y, z: movedEnd.z }, this.cmdMarked);
    this.refreshScene();
    this.renderProps();
    this.updatePipeSummary();
    const s2 = this.segCutInfo(pipe, i);
    const mm = (v) => Math.round(v * 1000).toLocaleString();
    const bothTip = (startAttached && endAttached) ? ' — 양쪽 다 물려 있어 물린 면이 떨어질 수 있습니다' : '';
    this.toast(`✂ ${i}번 구간 직관 ${mm(s2.cut)}mm — ${growEnd ? '끝(b)' : '시작(a)'} 쪽으로 바꿨습니다${bothTip}`);
    return s2;
  }

  // 커서가 이 배관의 끝점에 서 있는가 (길이 수정으로 끝이 움직이면 커서도 따라가야 한다)
  cmdOnPipeEnd(pipe, c) {
    if (!c || !pipe || !Array.isArray(pipe.points) || !pipe.points.length) return false;
    const pts = pipe.points;
    const ends = [pts[0], pts[pts.length - 1]];
    return ends.some((q) => q && Math.hypot(c.x - q.x, c.y - q.y, c.z - q.z) < 0.05);
  }

  // 배관 한 개의 절단 길이 합계 — 직관 합계와 중심선 합계.
  pipeCutTotals(pipe) {
    const pts = (pipe && pipe.points) || [];
    let cut = 0;
    let center = 0;
    for (let i = 1; i < pts.length; i += 1) {
      const s = this.segCutInfo(pipe, i);
      if (!s) continue;
      cut += s.cut;
      center += s.center;
    }
    return { cut, center };
  }

  // 속성 패널 — 구간별 `✂ 절단 길이` 목록 (양 끝 부속값 포함 중심선 길이도 함께)
  cutListHtml(pipe) {
    const pts = (pipe && pipe.points) || [];
    if (pts.length < 2) return '';
    const mm = (v) => Math.round(v * 1000);
    // 0.1mm까지 — 45° 엘보 63.5mm처럼 표 값이 정수가 아니면 소수 한 자리를 보여 준다.
    const mmx = (v) => {
      const n = Math.round(v * 1000 * 10) / 10;
      return Number.isInteger(n)
        ? n.toLocaleString()
        : n.toLocaleString(undefined, { minimumFractionDigits: 1 });
    };
    const rows = [];
    let cutSum = 0;
    let ctrSum = 0;
    for (let i = 1; i < pts.length; i += 1) {
      const s = this.segCutInfo(pipe, i);
      if (!s || s.cut < 0.001) continue;
      cutSum += s.cut;
      ctrSum += s.center;
      // 양 끝이 같은 부속이면 한 번만 "45° 엘보 63.5×2"로 적는다 — 좁은 칸에서 잘리지 않게.
      const fits = (s.fa && s.fb && s.fa.label === s.fb.label && Math.abs(s.fa.std - s.fb.std) < 0.0005)
        ? `${s.fa.label} ${mmx(s.fa.std)}×2`
        : [s.fa, s.fb].filter(Boolean).map((f) => `${f.label} ${mmx(f.std)}`).join(' + ');
      rows.push(`        <div class="cut-row">
          <span class="cut-idx">${i}</span>
          <label class="cut-field" title="직관 절단 길이를 직접 고칩니다 — 한쪽이라도 부속에 물려 있으면 안 물린 끝으로만 늘고 줍어듭니다">
            <span class="cut-tick">✂</span>
            <input type="number" inputmode="decimal" class="cut-in" data-cutseg="${i}"
              value="${Math.round(s.cut * 1000)}" step="10" min="10" aria-label="${i}번 구간 직관 절단 길이(mm)">
            <span class="cut-mm">mm</span>
          </label>
          <span class="cut-sub">중심선 ${mm(s.center).toLocaleString()}mm${fits ? ` · ${fits}` : ''}</span>
        </div>`);
    }
    if (!rows.length) return '';
    return `
        <div class="prop-section">✂️ 직관 절단 길이 (Cut)</div>
        <div class="cut-list">${rows.join('')}</div>
        <div class="cut-sum">직관 합계 <b>${mm(cutSum).toLocaleString()}mm</b>
          ${Math.abs(ctrSum - cutSum) > 0.0005 ? `· 중심선 합계 ${mm(ctrSum).toLocaleString()}mm` : ''}</div>`;
  }

  // ── Y자 스트레이너 방향 자동 보정 (v92) ──────────────────────────────
  // 펌프 흡입(IN) 노즐에 붙이면 유체는 **배관 → 스트레이너 → 펌프**로 흐른다. 그리는 방향은
  // 펌프에서 바깥(상류)으로 나가므로, Y 바스켓은 **펌프(하류) 쪽**을 향해야 실제 배관과 같다.
  //  · 붙는 자리(inlet)가 펌프 흡입 노즐 끝 → 뒤집기
  //  · 그 자리에 닿은 배관의 반대 끝이 흡입 노즐(배관부터 그린 흡입관) → 뒤집기
  //  · 펌프 토출(OUT)·일반 배관이면 그대로 — 원래 방향(배치 진행 쪽)이 하류다.
  autoStrainerFlow(spec, inlet) {
    if (!spec || spec.type !== 'yvalve' || !inlet) return false;
    const T = 0.03;
    const pumps = (this.state.equipment || []).filter((e) => e && (e.type === 'pump' || e.type === 'vpump' || e.type === 'mpump'));
    if (!pumps.length) return false;
    const near = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z) < T;
    const nozzles = (dir) => {
      const out = [];
      pumps.forEach((e) => equipNozzles(e).forEach((n) => { if (!dir || n.dir === dir) out.push(n); }));
      return out;
    };
    const at = (p, dir) => nozzles(dir).some((n) => near(n.tip, p));
    let suction = at(inlet, 'in');
    if (!suction) {
      const hit = (this.state.pipes || []).find((pp) => {
        const q = (pp && pp.points) || [];
        if (q.length < 2) return false;
        return near(q[0], inlet) || near(q[q.length - 1], inlet);
      });
      if (hit) {
        const q = hit.points;
        const far = near(q[0], inlet) ? q[q.length - 1] : q[0];
        suction = at(far, 'in');
      }
    }
    if (suction) { spec.yflip = 1; return true; }
    if (at(inlet, 'out')) delete spec.yflip;
    return false;
  }

  addFittingAtCursor(type) {
    const t = EQUIP_TYPES[type];
    const cur = { ...this.cmdCursor };
    const elbow = type === 'elbow' || type === 'elbow45';
    // 조이스틱에서 골라 둔 방향(← → 앞 뒤) — 인라인 부속도 이 방향으로 놓는다 (v113).
    // (예전에는 엘보만 padDirV()를 읽고, 레듀샤·티·밸브류·니쁠·캡은 마지막 진행 방향을 썼다.)
    const pick = this.padDirV();
    // 커서 근처 접합면 후보 — 가까운 순서로 보고, **부속이 놓일 자리가 배관으로 막힌 면은 건너뛴다**.
    //  · 예전에는 가장 가까운 면 하나만 봤다 — 게이트밸브 왼쪽 짧은 배관 몸통에 커서를 두고
    //    레듀샤를 놓으면 더 가까운 '밸브 왼쪽 접합면'이 잡혀 배관 속으로 파고들었다
    //    (2026-12-10 사용자 캡처 `34155`, 조이스틱 ←도 무시됐다).
    const cands = this.portsNearCursor(0.3);
    const boreGuess = (cands[0] && cands[0].bore) || this.inheritedBore();
    const wGuess = Math.max(0.03, (Number(t && t.w) || 0.12) * (boreScale(boreGuess) || 1));
    const lenGuess = elbow ? Math.max(0.05, elbowDims(type, boreGuess).face) : wGuess;
    const rGuess = boreOd(boreGuess) / 2;
    let port = null;
    if (cands.length) {
      const free = cands.filter((c) => !this.fittingHitsPipe(c.p, c.axis, lenGuess, rGuess));
      const pool = free.length ? free : cands;
      const align = (c) => (pick ? pick.x * c.axis.x + pick.y * c.axis.y + pick.z * c.axis.z : 0);
      port = (pick && pool.find((c) => align(c) >= 0.3)) || pool[0];
    }
    if (port) {
      cur.x = port.p.x;
      cur.y = port.p.y;
      cur.z = port.p.z;
    }
    // 진행 방향 — 접합면이 있으면 그 면에서 배관이 나가는 바깥 방향(파이프 속으로 들어가지 않는다).
    //  · 접합면이 없을 때만 조이스틱 방향(있다면)을 그대로 쓴다.
    const d = port ? { x: port.axis.x, y: port.axis.y, z: port.axis.z }
      : (pick || this.inlineDirAtCursor());
    // 관경 — 붙는 접합면(배관 끝·플랜지 면·노즐 끝)의 관경을 그대로 물려받는다.
    // (예전에는 명령창 관경을 썼기 때문에, 80A 배관 끝에 100A 플랜지가 붙는 일이 있었다 — 2026-11-25 `31563` 캡처)
    const portBore = port && port.bore && BORES[port.bore] ? port.bore : null;
    const bore = portBore || this.inheritedBore();
    const same = this.state.equipment.filter((e) => e.type === type).length;
    // 소켓(니쁠) 노즐에 붙이면 이 부속도 **단조(소켓/나사)** 형으로 단다 (v94) —
    // 플랜지 원판 없이 소켓 보스만. 이어 그리는 배관도 같은 방식을 물려받는다.
    const connMode = (port && port.conn === 'socket') ? 'forged' : this.cmdConn;
    const paintAt = this.equipPaintAt(cur, type);
    const spec = makeEquipment(type, {
      name: `${t.short}-${100 + same + 1} ${t.label}`,
      x: cur.x, y: cur.y, z: cur.z,
      bore, bore1: bore,
      conn: connMode,
      // v128 — 색 이어받기: 커서에 닿아 있는 배관(또는 부속)의 도장 색을 새 부속도 입는다.
      //  예전에는 팔레트로 붙인 엘보가 늘 은색(EQUIP_TYPES 기본색)이라 보라 배관 끝에
      //  은색 엘보가 앉았다(사용자 2026-12-17 `34593`). 특수 밸브는 제 색을 유지한다.
      ...(paintAt ? { color: paintAt } : {}),
      ...(elbow ? {} : { dir: [d.x, d.y, d.z] }),
      ...(type === 'nipple' ? { thread: this.cmdNippleThread } : {}),
    });
    if (connMode === 'forged' && connOf({ conn: this.cmdConn }) !== 'forged') this.setCmdConn('forged', true);
    let out = d;
    let face = 0;
    if (elbow) {
      face = elbowDims(type, spec.bore || bore).face;
      // 진입 방향(d)은 접합면의 진행 축 — 조이스틱으로 고른 방향은 **출구**로 쓴다.
      // (예전에는 조이스틱 ←을 무시하고 수직관이면 언제나 +X로 꺾어, 플랜지 위 엘보가
      //  엉뚱한 쪽으로 나갔다 — 2026-11-25 `31552` 캡처)
      const dot = pick ? pick.x * d.x + pick.y * d.y + pick.z * d.z : 0;
      // 고른 방향이 진입 축과 나란하면(같거나 반대) 꺾임이 없으므로 그 쪽으로 90° 돌린다(v91).
      // (예전처럼 늘 위로 새우면 "← 누르고 엘보"가 왼쪽으로 꺾이지 않았다.)
      const sr = pick ? this.screenRight() : null;
      const pick90 = pick && Math.abs(dot) < 0.7 ? pick
        : (pick && sr ? this.perpTurn(d, (pick.x * sr.x + pick.z * sr.z) < 0) : null);
      if (type === 'elbow45') {
        // v128 — 조이스틱 45° 모드의 방향(수평 대각선 포함)은 **진행 방향에서 정확히 45°** 로 꺾는다.
        //  · 수평 배관 끝 + ←(45° 켬) → 바닥면 왼쪽 45° · ↑·↓ 를 골랐을 때만 위·아래 45°
        //  · (예전에는 diag 방향을 90°로 보고 늘 위로 들어 올렸다 — 사용자 `34597`)
        const pickAny = this.padDirAny();
        const o45 = this.outward45(d, pickAny || pick || this.diagTurnFor(d));
        out = o45 || pick90 || this.turnDirFor(d);
      } else {
        out = pick90 || this.turnDirFor(d);
      }
      spec.inDir = [-d.x, -d.y, -d.z];
      spec.outDir = [out.x, out.y, out.z];
      spec.x = r3(cur.x + d.x * face);
      spec.y = Math.max(0, r3(cur.y + d.y * face));
      spec.z = r3(cur.z + d.z * face);
    } else if (type === 'safety_valve') {
      // 안전·감압밸브 — 세로로 서는 부속이라 **아래 입구 플랜지 면**을 커서에 앉힌다(v94).
      // (중심을 커서에 두면 몸통이 배관·노즐을 파고들었다)
      const f0 = equipConnectFaces(spec);
      const inlet0 = f0.find((f) => f.nid === 'inlet') || f0[0];
      if (inlet0) {
        spec.x = r3(spec.x + (cur.x - inlet0.tip.x));
        spec.y = Math.max(0, r3(spec.y + (cur.y - inlet0.tip.y)));
        spec.z = r3(spec.z + (cur.z - inlet0.tip.z));
      }
      face = 0;
    } else {
      // 티는 본관 절반 길이(중심~직진 끝 C)가 곧 접합면 — 중심을 그만큼 앞에 둬야 들어오는 면이 커서에 딱 닿는다.
      // (v84 — 예전에는 2.6×외경/2라는 어림값이라 100A 티가 44mm 더 앞에 섰다)
      face = type === 'tee'
        ? teeDims(spec.bore1, spec.bore2).C
        : Math.max(0, (spec.w || 0) / 2);
      spec.x = r3(cur.x + d.x * face);
      spec.y = Math.max(0, r3(cur.y + d.y * face));
      spec.z = r3(cur.z + d.z * face);
    }
    // Y자 스트레이너 — 펌프 흡입(IN) 계통에 붙으면 Y 바스켓을 펌프 쪽으로 돌린다 (v92).
    if (spec.type === 'yvalve') this.autoStrainerFlow(spec, { x: cur.x, y: cur.y, z: cur.z });
    this.pushUndo(t.label + ' 이어 붙이기');
    this.state.equipment.push(spec);
    // v136 — 접합면에 1~15mm 미세하게 어긋나 앉았으면 0.0mm로 맞춘다(맞춘 뒤 커서도 그 면 기준).
    if (this.magnetSnap) {
      const fine = this.microAlignSnap([spec], {});
      if (fine) { cur.x = r3(cur.x + fine.delta.x); cur.y = Math.max(0, r3(cur.y + fine.delta.y)); cur.z = r3(cur.z + fine.delta.z); }
    }
    this.lastAdded = { kind: 'equipment', id: spec.id };
    this.selection = { kind: 'equipment', id: spec.id };
    this.rebuild();
    // 커서를 부속 출구 끝으로 — 바로 다음 배관을 이어 그린다.
    // 안전·감압밸브는 출구가 옆 토출 플랜지다 — 그 면으로 커서를 옮긴다(v94).
    let tip;
    if (type === 'safety_valve') {
      const f1 = equipConnectFaces(spec);
      const out1 = f1.find((f) => f.nid === 'outlet') || f1[1] || f1[0];
      tip = out1
        ? { x: r3(out1.tip.x), y: Math.max(0, r3(out1.tip.y)), z: r3(out1.tip.z) }
        : { x: spec.x, y: spec.y, z: spec.z };
      if (out1) out = { x: out1.axis.x, y: out1.axis.y, z: out1.axis.z };
    } else {
      tip = {
        x: r3(spec.x + out.x * face),
        y: Math.max(0, r3(spec.y + out.y * face)),
        z: r3(spec.z + out.z * face),
      };
    }
    this.cmdAxis = Math.abs(out.x) >= Math.abs(out.y) && Math.abs(out.x) >= Math.abs(out.z) ? 'x'
      : (Math.abs(out.z) >= Math.abs(out.y) ? 'z' : 'y');
    this.cmdSign = (this.cmdAxis === 'x' ? out.x : this.cmdAxis === 'z' ? out.z : out.y) < 0 ? -1 : 1;
    this.cmdRot = this.cmdRotFor(this.cmdAxis, this.cmdSign);
    // v128 — 엘보가 조이스틱에서 고른 방향을 썼으니 패드 방향 선택을 비운다.
    //  남겨 두면 이어서 친 `1000`이 45°를 또 꺾어(위로 솟거나) 엘보가 하나 더 붙었다
    //  (사용자 2026-12-17 `34597`·`34601`). 이제 다음 배관은 엘보 출구 방향으로 곧게 나간다.
    if (elbow) { this.pending = null; this.highlightPad(); }
    this.lastDirV = { x: out.x, y: out.y, z: out.z };
    // 붙은 부속의 관경을 그대로 다음 배관에 잇는다 (v74 — 예전에는 직접 대입해 표시가 어꿋났다).
    this.setCmdBore(this.aimBoreOf(spec), true);
    this.setCmdCursor(tip, true);
    // v92 — 붙인 부속의 출구가 화면 밖이면 카메라가 따라간다.
    this.followCursorIntoView();
    const flipNote = spec.type === 'yvalve' && spec.yflip ? ' · 흡입(IN) 계통이라 Y가지를 펌프 쪽으로 돌렸습니다' : '';
    // 조이스틱을 배관 속(반대 방향)으로 눌렀을 때는 접합면 바깥으로 놓았다 — 이유를 알려 준다(v113).
    const padNote = port && pick
      && (pick.x * port.axis.x + pick.y * port.axis.y + pick.z * port.axis.z) < -0.3
      ? ' · 배관 속으로 들어가지 않게 접합면 바깥으로 놓았습니다' : '';
    this.toast(`${t.label}을(를) 배관 끝에 이어 붙였습니다 · 커서 (${fmt(tip.x)}, ${fmt(tip.y)}, ${fmt(tip.z)})m${flipNote}${padNote}`);
  }

  deleteSelected() {
    const items = this.selectedSpecs();
    if (!items.length) return;
    const n = items.length;
    this.pushUndo(n > 1 ? `${n}개 삭제` : '삭제: ' + items[0].spec.name);
    const pipeIds = new Set();
    const eqIds = new Set();
    items.forEach(({ sel, spec }) => {
      if (sel.kind === 'pipe' || Array.isArray(spec.points)) pipeIds.add(spec.id);
      else eqIds.add(spec.id);
    });
    this.state.pipes = this.state.pipes.filter((p) => !pipeIds.has(p.id));
    this.state.equipment = this.state.equipment.filter((e) => !eqIds.has(e.id));
    this.selection = null;
    this.multiSel = [];
    this.multiMode = false;
    this.rebuild();
    this.toast(n > 1 ? `${n}개를 삭제했습니다` : `삭제했습니다 · ${items[0].spec.name}`,
      { action: '되돌리기', onAction: () => this.undo() });
  }

  // v140 — 장비의 XZ 바운딩 크기(m) — 회전(rot, Y축)을 반영한 축 정렬 폭(wx)·깊이(dz).
  //  사용자 제보 `#48293`(사각 물탱크 복제본이 원본과 겹침): 예전 복제는 크기와 무관하게 `+0.8m`만
  //  더해 가로 폭 0.8m보다 큰 탱크·제어반·펌프는 원본과 겹쳐 생겼다.
  equipXZSize(spec) {
    const w = Math.max(0.2, Number(spec && spec.w) || 0.6);
    const d = Math.max(0.2, Number(spec && spec.d) || 0.6);
    const th = ((Number(spec && spec.rot) || 0) * Math.PI) / 180;
    const c = Math.abs(Math.cos(th)), s = Math.abs(Math.sin(th));
    return { wx: Math.max(0.2, w * c + d * s), dz: Math.max(0.2, w * s + d * c) };
  }

  // v140 — 겹치지 않는 '바로 옆' 자리: 복제(duplicateSelected)·붙여넣기(pasteSpot) 공통 헬퍼.
  //  · 원본의 회전을 반영한 바운딩(wx·dz)으로, 짧은 쪽(보통 깊이)을 따라 나란히 세우고 여유 0.4m.
  //  · 이미 다른 장비가 그 자리에 있으면 AABB(회전 반영)로 겹침을 보고 한 칸씩 더 민다.
  sideSpot(src, anchor) {
    const a = this.equipXZSize(src);
    const size = Math.max(a.wx, a.dz);
    const gap = r3(Math.min(0.40, Math.max(0.15, 0.10 + 0.25 * size)));
    const base = anchor ? { x: Number(anchor.x) || 0, z: Number(anchor.z) || 0 } : { x: this.cmdCursor.x, z: this.cmdCursor.z };
    const snapAx = (vx, vz, fallback) => {
      if (Math.hypot(vx, vz) < 1e-6) return fallback;
      return Math.abs(vx) >= Math.abs(vz) ? { ax: 'x', sg: vx >= 0 ? 1 : -1 } : { ax: 'z', sg: vz >= 0 ? 1 : -1 };
    };
    let rv = { ax: 'x', sg: 1 }, fv = null;
    try {
      const f = this.camera.getWorldDirection(new THREE.Vector3());
      rv = snapAx(-f.z, f.x, rv);          // 화면 오른쪽 = (−f.z, 0, f.x)
      fv = snapAx(f.x, f.z, null);         // 화면 앞쪽(카메라에서 먼 쪽)
    } catch (e) { /* ignore */ }
    if (!fv || fv.ax === rv.ax) fv = rv.ax === 'x' ? { ax: 'z', sg: 1 } : { ax: 'x', sg: 1 };
    const dirs = [
      { name: 'right', txt: '오른쪽', ax: rv.ax, sg: rv.sg },
      { name: 'left', txt: '왼쪽', ax: rv.ax, sg: -rv.sg },
      { name: 'front', txt: '앞', ax: fv.ax, sg: fv.sg },
      { name: 'back', txt: '뒤', ax: fv.ax, sg: -fv.sg },
    ];
    const hit = (x, z) => this.state.equipment.some((e) => {
      if (!e || e === src || (src && e.id === src.id)) return false;
      const b = this.equipXZSize(e);
      return Math.abs(e.x - x) < (a.wx + b.wx) / 2 + 0.02
        && Math.abs(e.z - z) < (a.dz + b.dz) / 2 + 0.02;
    });
    const half = (ax) => (ax === 'x' ? a.wx : a.dz);
    let pick = null;
    for (let ring = 1; ring <= 8 && !pick; ring += 1) {
      for (const d of dirs) {
        const dist = ring * (half(d.ax) + gap);
        const x = r3(base.x + (d.ax === 'x' ? d.sg * dist : 0));
        const z = r3(base.z + (d.ax === 'z' ? d.sg * dist : 0));
        if (!hit(x, z)) { pick = { x, z, dir: d.name, dirTxt: d.txt, step: dist }; break; }
      }
    }
    if (!pick) {
      const d = dirs[0];
      const dist = 9 * (half(d.ax) + gap);
      pick = { x: r3(base.x + (d.ax === 'x' ? d.sg * dist : 0)), z: r3(base.z + (d.ax === 'z' ? d.sg * dist : 0)),
        dir: d.name, dirTxt: d.txt, step: dist };
    }
    return { x: pick.x, z: pick.z, dir: pick.dir, dirTxt: pick.dirTxt, step: r3(pick.step), gap,
      wx: a.wx, dz: a.dz, alongZ: pick.dir === 'front' || pick.dir === 'back' };
  }

  duplicateSelected() {
    const spec = this.getSelectedSpec();
    if (!spec || this.selection.kind !== 'equipment') return;
    this.pushUndo('복제: ' + spec.name);
    // v140 — 고정 +0.8m 대신 장비의 실제 회전 반영 크기(wx·dz)만큼 떨어뜨리고 기존 장비도 피한다.
    const spot = this.sideSpot(spec, spec);
    const copy = makeEquipment(spec.type, {
      ...spec, id: undefined, x: spot.x, z: spot.z, name: spec.name + ' (복제)',
    });
    // 복제한 계기도 배관 외벽에 다시 붙인다(니쁠이 허공을 향하지 않게).
    if (isSideMounted(copy)) attachGaugeToPipe(this.state.pipes, copy);
    this.state.equipment.push(copy);
    this.selection = { kind: 'equipment', id: copy.id };
    this.rebuild();
    this.toast(`장비를 복제했습니다. (${spot.dirTxt || '옆'} ${Math.round(spot.step * 1000)}mm 옆 · 겹침 없음)`);
  }

  // ── 복사 · 붙여넣기 (v72) ────────────────────────────────────────────────
  // 펌프·탱크는 나란히 여러 대 놓는 일이 많다. 고른 장비의 사양(관경·노즐 배치·회전·
  // 색·헤드 타입…)을 통째로 기억해 두고, [📌 붙여넣기]로 바로 옆에 같은 것을 세운다.
  // 이름은 같은 꼬리표의 마지막 번호 +1 (PUMP-101 → PUMP-102).
  copySelected() {
    const spec = this.getSelectedSpec();
    if (!spec) { this.toast('복사할 장비·배관을 먼저 고르세요.', { type: 'err' }); return; }
    const isPipe = Array.isArray(spec.points);
    this.clipboard = {
      kind: isPipe ? 'pipe' : 'equipment',
      id: spec.id,
      spec: JSON.parse(JSON.stringify(spec)),
    };
    this.renderProps();
    this.toast(`📋 ${spec.name} 복사됨 — [📌 붙여넣기]로 바로 옆에 붙이세요.`);
  }

  // 이름의 마지막 번호를 하나 올린다 — 같은 앞뒤 글자를 쓰는 이름 중 가장 큰 번호 +1.
  nextCopyName(name) {
    const s = String(name || '');
    const m = s.match(/^(.*?)(\d+)(\D*)$/);
    if (!m) return s ? `${s} (2)` : s;
    const prefix = m[1];
    const digits = m[2];
    const suffix = m[3];
    let max = Number(digits);
    const lists = [this.state.equipment, this.state.pipes];
    lists.forEach((ls) => (ls || []).forEach((x) => {
      const mm = String(x.name || '').match(/^(.*?)(\d+)(\D*)$/);
      if (!mm || mm[1] !== prefix || mm[3] !== suffix) return;
      max = Math.max(max, Number(mm[2]));
    }));
    return `${prefix}${String(max + 1).padStart(digits.length, '0')}${suffix}`;
  }

  // 붙일 자리 — 원본이 아직 있으면 그 옆, 없으면 지금 고른 것 옆, 그것도 없으면 커서.
  // v140 — sideSpot 공통 헬퍼: 회전 반영 바운딩(wx·dz)+0.4m 여유, 기존 장비 겹침 회피(90° 돌아간 탱크도 OK).
  pasteSpot(src) {
    const live = this.state.equipment.find((e) => e.id === (this.clipboard && this.clipboard.id));
    const sel = this.getSelectedSpec();
    const anchor = live || (sel && !Array.isArray(sel.points) ? sel : null);
    return this.sideSpot(src, anchor);
  }

  pasteClipboard() {
    const cb = this.clipboard;
    if (!cb || !cb.spec) {
      this.toast('복사한 것이 없습니다 — 먼저 [📋 복사]를 누르세요.', { type: 'err' });
      return;
    }
    const src = cb.spec;
    // ☑️ 여러 개 한꺼번에 붙여넣기 — 고른 것 전부를 x로 1m 옆에 그대로 한 벌 더.
    if (cb.kind === 'group' && Array.isArray(cb.specs)) {
      this.pushUndo(`${cb.specs.length}개 붙여넣기`);
      const dx = 1.0;
      const made = [];
      cb.specs.forEach((it) => {
        const s = it.spec;
        if (it.kind === 'pipe' || Array.isArray(s.points)) {
          const pipe = makePipe({
            name: this.nextCopyName(s.name),
            bore: s.bore,
            material: s.material,
            conn: s.conn,
            points: s.points.map((p) => ({ x: r3(p.x + dx), y: Math.max(0, p.y), z: p.z })),
          });
          this.state.pipes.push(pipe);
          made.push({ kind: 'pipe', id: pipe.id });
          return;
        }
        const copy = makeEquipment(s.type, {
          ...s, id: undefined, x: r3((s.x || 0) + dx), name: this.nextCopyName(s.name),
        });
        if (isSideMounted(copy)) attachGaugeToPipe(this.state.pipes, copy);
        this.state.equipment.push(copy);
        made.push({ kind: 'equipment', id: copy.id });
      });
      this.selection = made[0] || null;
      this.multiSel = made.slice(1);
      this.multiMode = made.length > 1;
      this.rebuild();
      this.toast(`📌 ${made.length}개 붙여넣음 · 옆으로 1m`);
      return;
    }
    const spot = this.pasteSpot(src);
    this.pushUndo('붙여넣기');
    if (cb.kind === 'pipe' || Array.isArray(src.points)) {
      // 배관 — 점 전체를 1m 옆으로 옮긴 채 같은 관경·재질·연결로 붙인다.
      const dx = 1.0;
      const pipe = makePipe({
        name: this.nextCopyName(src.name),
        bore: src.bore,
        material: src.material,
        conn: src.conn,
        points: src.points.map((p) => ({ x: r3(p.x + dx), y: Math.max(0, p.y), z: p.z })),
      });
      this.state.pipes.push(pipe);
      this.selection = { kind: 'pipe', id: pipe.id };
      this.rebuild();
      this.renderProps();
      this.renderLists();
      this.toast(`📌 ${pipe.name} 붙여넣음 · 옆으로 1m`);
      return;
    }
    const copy = makeEquipment(src.type, {
      ...src,
      id: undefined,
      x: spot.x,
      z: spot.z,
      name: this.nextCopyName(src.name),
    });
    if (isSideMounted(copy)) attachGaugeToPipe(this.state.pipes, copy);
    this.state.equipment.push(copy);
    // 다음 붙여넣기도 이 새 장비 옆으로 이어지게 원본을 새 장비로 바꿔 둔다.
    this.clipboard = { kind: 'equipment', id: copy.id, spec: JSON.parse(JSON.stringify(copy)) };
    this.selection = { kind: 'equipment', id: copy.id };
    this.lastAdded = { kind: 'equipment', id: copy.id };
    this.rebuild();
    this.refreshHighlight();
    this.renderProps();
    this.renderLists();
    this.toast(`📌 ${copy.name} 붙여넣음 · ${spot.dirTxt || '옆'}로 나란히 (${fmt(copy.x)}, ${fmt(copy.z)})m`);
  }

  // "지워/삭제/빼" — 선택한 것, 없으면 방금 추가한 것
  deleteLast(op) {
    const o = op || {};
    if (o.id || o.name) {
      const eq = this.state.equipment.find((e) => e.id === o.id || (o.name && e.name === o.name));
      const pp = this.state.pipes.find((p) => p.id === o.id || (o.name && p.name === o.name));
      const target = eq || pp;
      if (target) {
        this.selection = { kind: eq ? 'equipment' : 'pipe', id: target.id };
        this.deleteSelected();
        return;
      }
    }
    if (this.selection) { this.deleteSelected(); return; }
    const la = this.lastAdded;
    if (la) {
      const list = la.kind === 'pipe' ? this.state.pipes : this.state.equipment;
      if (list.some((x) => x.id === la.id)) {
        this.selection = { kind: la.kind, id: la.id };
        this.deleteSelected();
        return;
      }
    }
    if (this.state.pipes.length) {
      this.selection = { kind: 'pipe', id: this.state.pipes[this.state.pipes.length - 1].id };
      this.deleteSelected();
      return;
    }
    if (this.state.equipment.length) {
      this.selection = { kind: 'equipment', id: this.state.equipment[this.state.equipment.length - 1].id };
      this.deleteSelected();
      return;
    }
    this.toast('지울 것이 없습니다.');
  }

  // 🗑️ 새 도면 — 장비·배관을 모두 비우고 커서를 원점 (0, 0.5, 0)으로. 실행취소 한 번이면 되돌아온다.
  // 🗑️ 하단 휴지통 — 3D에서 고른 배관·장비·부속(다중 선택 포함)만 지운다 (v129).
  //  예전에는 이 버튼이 도면을 **통째로** 지워, 잘못 누르면 다 날아갔다(사용자 2026-12-17
  //  "잘못 삭제했을때 되돌리는 버튼도 만들어줘"). 전체 삭제는 ☰ 메뉴에 따로 두고 한 번 더 묻는다.
  deletePicked() {
    const items = this.selectedSpecs();
    if (!items.length) {
      this.toast('삭제할 배관·장비를 먼저 선택하세요 — 3D에서 톡 누르면 고를 수 있어요. (전체 삭제는 ☰ 메뉴)',
        { type: 'err', timeout: 2600 });
      return false;
    }
    this.deleteSelected();
    return true;
  }

  // ☰ 메뉴 · 🗑️ 전체 삭제 · 다시 그리기 (v129) — 도면을 통째로 지우기 전에 한 번 더 묻는다.
  confirmClearAll() {
    const n = (this.state.pipes || []).length + (this.state.equipment || []).length;
    if (!n) { this.toast('지울 것이 없습니다.'); return false; }
    this.setDrawerOpen(false);
    this.openModal({
      title: '전체 삭제 · 다시 그리기',
      body: `<p class="hint">장비 ${(this.state.equipment || []).length}개 · 배관 ${(this.state.pipes || []).length}개를 모두 지우고 빈 그리드로 돌아갑니다.</p>
        <p class="hint">지운 뒤에도 <b>↩ 되돌리기</b> 한 번이면 그대로 돌아옵니다.</p>`,
      actions: [
        { label: '전체 삭제', cls: 'danger', onClick: () => this.clearAll() },
        { label: '취소', cls: 'ghost' },
      ],
    });
    return true;
  }

  clearAll(opts) {
    const o = opts || {};
    this.closeHandDim();
    this.pushUndo(o.label || '새 도면');
    this.state.equipment = [];
    this.state.pipes = [];
    this.state.name = '내 배관 도면';
    this.selection = null;
    this.focusView = null;      // v121 — 새 도면은 전체 보기로
    this.lastDirV = null;
    this.cmdBore = '50A';
    this.cmdMaterial = 'carbon';
    this.cmdConn = 'none';
    this.cmdAxis = 'x';
    this.cmdSign = 1;
    this.cmdRot = 0;
    this.setCmdCursor({ x: 0, y: 0.5, z: 0 }, false);
    this.rebuild();
    if (!o.silent) {
      this.toast('새 도면 — 장비·배관을 모두 지웠습니다.', { action: '되돌리기', onAction: () => this.undo() });
    }
  }

  // "옮겨" — 이름/ID로 장비·배관 위치 이동 (AI 명령 폴백용)
  moveTarget(op) {
    const o = op || {};
    const eq = this.state.equipment.find((e) => e.id === o.id || (o.name && e.name === o.name));
    const pp = this.state.pipes.find((p) => p.id === o.id || (o.name && p.name === o.name));
    if (!eq && !pp) { this.toast('옮길 대상을 찾지 못했습니다.', { type: 'err' }); return; }
    this.pushUndo('이동');
    if (eq) {
      if (Number.isFinite(Number(o.x))) eq.x = Number(o.x);
      if (Number.isFinite(Number(o.y))) eq.y = Math.max(0, Number(o.y));
      if (Number.isFinite(Number(o.z))) eq.z = Number(o.z);
    } else {
      const dx = Number.isFinite(Number(o.x)) ? Number(o.x) - pp.points[0].x : 0;
      const dy = Number.isFinite(Number(o.y)) ? Number(o.y) - pp.points[0].y : 0;
      const dz = Number.isFinite(Number(o.z)) ? Number(o.z) - pp.points[0].z : 0;
      pp.points = pp.points.map((p) => ({ x: r3(p.x + dx), y: Math.max(0, r3(p.y + dy)), z: r3(p.z + dz) }));
    }
    this.selection = null;
    this.rebuild();
    this.toast('옮겼습니다.', { action: '되돌리기', onAction: () => this.undo() });
  }

  nextPipeName() {
    const n = this.state.pipes.length + 1;
    return `PL-${String(n).padStart(3, '0')} 새 배관`;
  }

  // ── 배관 그리기 ──────────────────────────────────────────
  setDrawMode(on) {
    this.drawMode = on;
    $('#drawHud').hidden = !on;
    $('#cmdForm').hidden = on; // 그리기 HUD와 자리를 비켜 준다
    if (on) this.setPadOpen(false);
    $('#btnDrawPipe').textContent = on ? '그리기 취소' : '3D에서 배관 그리기';
    if (!on) {
      this.draft = [];
      this.updateDraft();
    } else {
      this.clearSelection();
      $('#draftHeight').value = String(this.draftHeight);
      if (window.innerWidth <= 860) this.setDrawerOpen(false);
      this.toast('배관 그리기: 바닥을 터치해 점을 찍으세요.');
    }
  }

  addDraftPoint(point) {
    this.draftHeight = parseFloat($('#draftHeight').value) || 0;
    this.draft.push({
      x: Math.round(point.x * 20) / 20,
      y: this.draftHeight,
      z: Math.round(point.z * 20) / 20,
    });
    this.updateDraft();
  }

  updateDraft() {
    while (this.draftGroup.children.length) {
      const c = this.draftGroup.children.pop();
      if (c.geometry) c.geometry.dispose();
    }
    $('#draftCount').textContent = String(this.draft.length);
    if (!this.draft.length) return;

    this.draft.forEach((p) => {
      const s = new THREE.Mesh(new THREE.SphereGeometry(0.09, 12, 8), this.draftMat);
      s.position.set(p.x, p.y, p.z);
      this.draftGroup.add(s);
      if (p.y > 0.02) {
        const g = new THREE.BufferGeometry().setFromPoints([
          new THREE.Vector3(p.x, 0, p.z), new THREE.Vector3(p.x, p.y, p.z),
        ]);
        this.draftGroup.add(new THREE.Line(g, this.draftLineMat));
      }
    });

    if (this.draft.length >= 2) {
      const g = new THREE.BufferGeometry().setFromPoints(
        this.draft.map((p) => new THREE.Vector3(p.x, p.y, p.z)),
      );
      this.draftGroup.add(new THREE.Line(g, this.draftLineMat));
    }
  }

  finishDraft() {
    if (this.draft.length < 2) {
      this.toast('점을 2개 이상 찍어야 배관이 만들어집니다.');
      return;
    }
    const spec = makePipe({
      name: this.nextPipeName(),
      bore: $('#newBore').value,
      material: $('#newMaterial').value,
      points: this.draft.slice(),
    });
    this.pushUndo('배관 추가');
    this.state.pipes.push(spec);
    this.draft = [];
    this.setDrawMode(false);
    this.selection = { kind: 'pipe', id: spec.id };
    this.rebuild();
    this.toast(`배관 생성 · ${fmt(pipeLength(spec.points))}m`);
  }

  // ── mm 한 줄 배관 명령 ──────────────────────────────────
  // 노란 커서 — 작은 반투명 점 + 얇은 링 + 정확한 위치를 짚는 작은 심.
  // 예전에는 반지름 70mm(지름 140mm) 공 하나라서 50A(외경 60.5mm) 배관 끝과 플랜지를
  // 통째로 가렸다(2026-11-23 사용자 지적). 크기는 화면에서 늘 비슷하게 보이도록
  // 카메라 거리에 비례해 줄이고(updateCmdMarkerScale), 뒤 형상은 점 사이로 비쳐 보인다.
  setupCmdCursor() {
    const g = new THREE.Group();
    // 뒤 형상이 비치는 반투명 점
    this.cmdDot = new THREE.Mesh(
      new THREE.SphereGeometry(1, 14, 10),
      new THREE.MeshBasicMaterial({ color: 0xf5a623, transparent: true, opacity: 0.34, depthTest: false, depthWrite: false }),
    );
    this.cmdDot.renderOrder = 998;
    g.add(this.cmdDot);
    // 정확한 커서 위치를 짚는 작은 심 (불투명)
    this.cmdPin = new THREE.Mesh(
      new THREE.SphereGeometry(0.34, 12, 8),
      new THREE.MeshBasicMaterial({ color: 0xf5a623, depthTest: false, depthWrite: false }),
    );
    this.cmdPin.renderOrder = 999;
    g.add(this.cmdPin);
    // 얇은 링 — 점이 작아도 한눈에 찾아지게 (늘 카메라를 본다)
    this.cmdRing = new THREE.Mesh(
      new THREE.RingGeometry(1.5, 1.9, 32),
      new THREE.MeshBasicMaterial({ color: 0xffb020, transparent: true, opacity: 0.8, depthTest: false, depthWrite: false, side: THREE.DoubleSide }),
    );
    this.cmdRing.renderOrder = 1000;
    g.add(this.cmdRing);
    g.visible = false;
    this.cmdMarker = g;
    this.scene.add(this.cmdMarker);
    this.updateCmdMarker();
  }

  updateCmdMarker() {
    if (!this.cmdMarker) return;
    const c = this.cmdCursor;
    this.cmdMarker.position.set(c.x, c.y, c.z);
    // 손 그리기 중에는 시작점 표시(handAnchorDot)가 그 자리를 보여 주므로 주황 커서는 숨긴다.
    this.cmdMarker.visible = !!this.cmdMarked && !this.handMode;
    this.updateCmdMarkerScale();
  }

  // 커서 크기 — 보는 거리에 맞춰 늘 화면에서 ~14px 지름(링 ~27px)이 되게 한다.
  // 가까이 확대해도 커서가 커지지 않아 소구경 배관 끝·플랜지·밸브를 가리지 않는다.
  updateCmdMarkerScale() {
    if (!this.cmdMarker || !this.cmdMarker.visible) return;
    const d = this.camera.position.distanceTo(this.cmdMarker.position);
    const R = Math.min(0.11, Math.max(0.01, d * 0.0075));
    this.cmdMarker.scale.setScalar(R);
    this.cmdMarker.quaternion.copy(this.camera.quaternion);   // 링이 배관이 아니라 화면을 향한다
    this.cmdMarker.userData.R = R;                               // 검증용
  }

  setCmdCursor(p, mark) {
    this.cmdCursor = {
      x: Math.round(Number(p.x) * 1000) / 1000,
      y: Math.round(Math.max(0, Number(p.y)) * 1000) / 1000,
      z: Math.round(Number(p.z) * 1000) / 1000,
    };
    if (mark) this.cmdMarked = true;
    this.invalidateOverlay();   // v143 — 명령 커서가 바뀌면 다음 프레임에 라벨과 함께 다시 계산
    this.updateCmdMarker();
    this.updatePadInfo();
  }

  // 지금 그리는 수평 방향 (45° 경사·패드 90° 돌리기에 쓴다)
  heading() {
    if (this.cmdAxis !== 'y') return { axis: this.cmdAxis, sign: this.cmdSign };
    if (this.cmdRot === 90) return { axis: 'z', sign: 1 };
    if (this.cmdRot === 180) return { axis: 'x', sign: -1 };
    if (this.cmdRot === 270) return { axis: 'z', sign: -1 };
    return { axis: 'x', sign: 1 };
  }

  // 부속·장비는 커서(마지막 끝점) 위치에, 진행 방향(lastDir)에 맞춰 놓는다.
  cmdRotFor(axis, sign) {
    if (axis === 'x') return sign > 0 ? 0 : 180;
    if (axis === 'z') return sign > 0 ? 90 : 270;
    return this.cmdRot; // 수직 이동 중에는 직전 수평 방향 유지
  }

  // 명령 입력칸 초점 — 모바일 키보드가 내려가지 않게 유지한다(연속 명령).
  focusCmdInput() {
    const input = $('#cmdInput');
    if (!input) return;
    try { input.focus({ preventScroll: true }); } catch (e) { input.focus(); }
  }

  // 3D 그림창을 터치했을 때 — 입력칸이 초점을 잡고 있으면 놓아 키보드를 즉시 내린다.
  blurCmdInput() {
    const input = $('#cmdInput');
    if (input && document.activeElement === input) input.blur();
  }

  // 속성 창 밖(명령창·설정 등)에 초점이 남아 있으면 놓아 준다.
  // (창 안에서 치수를 고치는 중이면 건드리지 않는다)
  blurForeignInput() {
    const ae = document.activeElement;
    if (!ae || !/INPUT|TEXTAREA|SELECT/.test(ae.tagName || '')) return;
    const panel = $('#props');
    if (panel && panel.contains(ae)) return;
    ae.blur();
  }

  // ── 모바일 고스트 클릭 방어 ──────────────────────────────
  // 3D에서 장비를 톡 누르면 그 pointerup 자리에서 속성 창이 열린다. 모바일 브라우저(안드로이드
  // 크롬·삼성 인터넷·iOS 사파리)는 그 터치를 마우스 클릭으로도 한 번 더 보내는데(호환 클릭),
  // 새로 열린 창이 그 자리를 덮고 있어서 그 click이 '이름' 칸에 그대로 꽂혀 키보드가 올라왔다.
  //  ① 창을 연 직후 350ms : 창 안의 터치·클릭·초점을 통째로 막는다.
  //  ② 그 뒤 900ms까지     : 창 안을 직접 누른 적 없는(앞선 pointerdown이 없는) 마우스 클릭과
  //                          그로 인한 초점만 막는다 — 기기·브라우저에 따라 호환 클릭이 500ms쯤
  //                          늦게 도착하기 때문. 직접 누른 탭은 ②에서도 그대로 통과한다.
  guardPropsFromGhostTap(ms = 350, ghostMs = 900) {
    const panel = $('#props');
    if (!panel || panel.hidden) return;
    const now = performance.now();
    this.propsGuardUntil = now + ms;
    this.propsGhostUntil = now + Math.max(ghostMs, ms);
    this.propsRealDownAt = 0;
    const drop = () => {
      const ae = document.activeElement;
      if (!ae || !panel.contains(ae)) return;
      if (!/INPUT|TEXTAREA|SELECT/.test(ae.tagName || '')) return;
      try { ae.blur(); } catch (e) { /* ignore */ }
    };
    // 이미 잡힌 초점이 있으면 즉시, 관통한 click이 다음 틱에 초점을 잡으면 그때 한 번 더 놓는다.
    drop();
    if (this.propsGuardRaf) cancelAnimationFrame(this.propsGuardRaf);
    this.propsGuardRaf = requestAnimationFrame(() => { this.propsGuardRaf = 0; drop(); });
    if (this.propsGuardTimer) clearTimeout(this.propsGuardTimer);
    this.propsGuardTimer = setTimeout(() => {
      this.propsGuardTimer = 0;
      drop();
    }, ms);
  }

  runCommandLine(raw) {
    const text = String(raw || '').trim();
    this.lastRawCommand = text;
    // 📝 말풍선 명령 (v139 — 사용자 `#48030` "명령창에 말풍선 쓰면 나오게 해줘")
    //  "말풍선"만 → 메모 달기 창 · "말풍선 냉수 공급" → 커서 자리에 그 내용으로 바로 말풍선.
    if (text && this.runNoteCommand(text)) return;
    // 2D 모드 — 같은 명령을 2D 좌표로 실행한다(`150a 1000`, `위로 500`, `el+2700`).
    if (this.mode !== '3d' && this.twoD) {
      this.twoD.runCommand(text);
      this.updatePadInfo();
      return;
    }
    const { ops, unknown } = parseCommand(text);
    // 조이스틱에서 방향을 골라 둔 상태 — 길이(숫자)만 치고 실행하면 그 방향으로 그린다.
    if (this.pending) {
      // 관경·재질·연결이 함께 와도(`150a 1000`) 조이스틱에서 고른 방향을 지킨다 (v98).
      // 예전에는 ops가 1개(느슨한 seg)일 때만 padDraw로 가서, `150a 1000`은 방향키(↑)를
      // 무시하고 마지막 축으로 그렸다 — 사용자 화면 캡처 `방향 위로 해봤는데 왜 옆으로 그려져?`.
      const META = new Set(['bore', 'material', 'conn', 'nippleThread']);
      const moves = ops.filter((o) => !META.has(o.op));
      const onlyLen = moves.length === 1 && moves[0].op === 'seg' && moves[0].loose
        && ops.length === moves.length + ops.filter((o) => META.has(o.op)).length;
      if (!ops.length || onlyLen) {
        if (unknown.length) { this.toast(`일부만 알아들었습니다 · ${unknown.join(' ')}`, { type: 'err' }); return; }
        const meters = onlyLen ? moves[0].meters : this.padLen / 1000;
        if (!(meters > 0)) { this.toast('길이(mm)를 숫자로 넣어 주세요. 예: 1000', { type: 'err' }); return; }
        // 숫자와 함께 온 관경·재질·연결을 먼저 반영한 뒤 고른 방향으로 그린다.
        ops.forEach((o) => {
          if (o.op === 'bore') this.cmdBore = o.bore;
          else if (o.op === 'material') this.cmdMaterial = o.material;
          else if (o.op === 'conn') this.cmdConn = connOf({ conn: o.conn });
          else if (o.op === 'nippleThread') this.cmdNippleThread = o.thread === 'one' ? 'one' : 'both';
        });
        this.updatePadInfo();
        this.padDraw(this.pending, meters);
        return;
      }
    }
    if (!text) return;
    if (!ops.length) {
      this.naturalCommand(text, unknown);
      return;
    }
    if (unknown.length) this.toast(`일부만 알아들었습니다 · ${unknown.join(' ')}`, { type: 'err' });
    this.execOps(ops, { source: 'cmd' });
  }

  // ── 자유로운 말 → 명령 (로컬 파서가 못 알아들었을 때만 Gemini 사용) ──
  sceneSummary() {
    return {
      cursor: { ...this.cmdCursor },
      bore: this.cmdBore,
      material: this.cmdMaterial,
      equipment: this.state.equipment.slice(0, 40).map((e) => ({
        id: e.id, type: e.type, name: e.name, x: e.x, y: e.y, z: e.z, rot: e.rot, w: e.w,
        bore1: e.bore1 || null, bore2: e.bore2 || null, conn: connOf(e),
      })),
      pipes: this.state.pipes.slice(0, 40).map((p) => ({
        id: p.id, name: p.name, bore: p.bore, material: p.material, points: p.points, conn: connOf(p),
      })),
    };
  }

  // Gemini가 돌려준 동작 JSON을 앱 내부 op로 바꾼다.
  toOps(list) {
    const OUT = [];
    const DIRS = { '오른쪽': ['x', 1], '우': ['x', 1], '왼쪽': ['x', -1], '좌': ['x', -1], '위': ['y', 1], '아래': ['y', -1], '앞': ['z', 1], '뒤': ['z', -1] };
    (Array.isArray(list) ? list : []).forEach((o) => {
      if (!o || !o.op) return;
      const mm = Number(o.mm);
      if (o.op === 'seg') {
        let axis = ['x', 'y', 'z'].includes(o.axis) ? o.axis : null;
        let sign = Number(o.sign) || 1;
        if (!axis && DIRS[o.dir]) { axis = DIRS[o.dir][0]; sign = DIRS[o.dir][1]; }
        if (axis && Number.isFinite(mm) && mm > 0) OUT.push({ op: 'seg', axis, sign, meters: mm / 1000 });
      } else if (o.op === 'diag') {
        if (Number.isFinite(mm) && mm > 0) {
          OUT.push({
            op: 'diag',
            axis: ['x', 'z'].includes(o.axis) ? o.axis : null,
            sign: Number(o.sign) || 1,
            vert: Number(o.vert) < 0 ? -1 : 1,
            angle: Number(o.angle) || 45,
            meters: mm / 1000,
          });
        }
      } else if (o.op === 'bore') {
        if (BORES[o.bore]) OUT.push({ op: 'bore', bore: o.bore });
      } else if (o.op === 'material') {
        if (MATERIALS[o.material]) OUT.push({ op: 'material', material: o.material });
      } else if (o.op === 'conn') {
        OUT.push({ op: 'conn', conn: connOf({ conn: o.conn }) });
      } else if (o.op === 'equip') {
        if (EQUIP_TYPES[o.type]) {
          OUT.push({
            op: 'equip', type: o.type, size1: o.bore1, size2: o.bore2,
            ...(o.conn === 'forged' ? { conn: 'forged' } : {}),
          });
        }
      } else if (o.op === 'connect') {
        OUT.push({
          op: 'connect',
          target: o.target === 'pipe' ? 'pipe' : 'equip',
          type: EQUIP_TYPES[o.type] ? o.type : null,
          axis: ['x', 'y', 'z'].includes(o.axis) ? o.axis : null,
          sign: Number(o.sign) || 1,
        });
      } else if (o.op === 'delete') {
        OUT.push({ op: 'delete', id: o.id || null, name: o.name || null });
      } else if (o.op === 'move') {
        OUT.push({ op: 'move', id: o.id || null, name: o.name || null, x: o.x, y: o.y, z: o.z });
      } else if (o.op === 'newpipe' || o.op === 'undo' || o.op === 'reset') {
        OUT.push({ op: o.op });
      }
    });
    return OUT;
  }

  async naturalCommand(text, unknown) {
    const key = this.apiKey();
    if (!key) {
      this.toast(
        `명령을 이해하지 못했습니다${unknown && unknown.length ? ' · ' + unknown.join(' ') : ''}. 설정에서 Gemini API 키를 넣으면 "밸브 하나 달아줘" 같은 자유로운 말도 알아듣습니다.`,
        { type: 'err', action: 'API 키 넣기', onAction: () => this.openSettings() },
      );
      return;
    }
    if (this.aiRunning) { this.toast('AI가 아직 처리 중입니다. 끝나면 다시 말해 주세요.'); return; }
    this.aiRunning = true;
    this.acquireWakeLock();
    this.showAiProgress();
    try {
      const planned = await planCommand({ apiKey: key, model: this.model(), text, scene: this.sceneSummary() });
      const ops = this.toOps(planned.ops);
      if (!ops.length) {
        this.toast(planned.say || '문장을 명령으로 바꾸지 못했습니다. 조금 더 구체적으로 말해 주세요.', { type: 'err' });
        return;
      }
      this.execOps(ops, { source: 'ai' });
      if (planned.say) this.toast(`🤖 ${planned.say}`);
    } catch (e) {
      this.openModal({
        title: '자유 명령 해석 실패',
        body: `<p class="err-text">${esc(e.message || e)}</p>
               <p class="hint">API 키와 모델을 확인하거나, 명령 예시처럼 짧게 말해 보세요. (예: <code>밸브 하나 달아줘</code>)</p>`,
        actions: [
          { label: '설정 열기', keep: true, onClick: () => this.openSettings() },
          { label: '닫기', cls: 'accent' },
        ],
      });
    } finally {
      this.aiRunning = false;
      this.releaseWakeLock();
      this.hideAiProgress();
    }
  }

  // ── 방향 기준: 내 시점 / 도면 축 ─────────────────────────
  // 카메라의 수평 전방·우측 벡터를 가장 가까운 90° 축으로 스냅한다.
  viewBasis() {
    const f = new THREE.Vector3();
    this.camera.getWorldDirection(f);
    f.y = 0;
    if (f.lengthSq() < 1e-8) f.set(0, 0, -1);
    f.normalize();
    const fwd = Math.abs(f.x) >= Math.abs(f.z)
      ? { axis: 'x', sign: f.x >= 0 ? 1 : -1 }
      : { axis: 'z', sign: f.z >= 0 ? 1 : -1 };
    // 화면 오른쪽 = 카메라 전방 × 위(0,1,0) = (−fz, 0, fx)
    const right = fwd.axis === 'x'
      ? { axis: 'z', sign: f.x >= 0 ? 1 : -1 }
      : { axis: 'x', sign: -f.z >= 0 ? 1 : -1 };
    return { fwd, right };
  }

  // 명령·패드가 말하는 방향(도면 축 x/z) → 실제 월드 축
  dirToWorld(axis, sign) {
    const s = sign < 0 ? -1 : 1;
    if (this.dirFrame !== 'me' || axis === 'y') return { axis, sign: s };
    const b = this.viewBasis();
    const t = axis === 'z' ? b.fwd : b.right;
    return { axis: t.axis, sign: t.sign * s };
  }

  // 월드 방향 벡터 → 부속 rot(도)
  rotForDir(v, fallback) {
    const ax = Math.abs(v.x) >= Math.abs(v.z) ? 'x' : 'z';
    const s = ax === 'x' ? v.x : v.z;
    if (Math.abs(s) < 0.2) return fallback == null ? this.cmdRot : fallback;
    return this.cmdRotFor(ax, s > 0 ? 1 : -1);
  }

  // 명령 뒤에 오는 첫 이동 op (엘보 명시 여부를 미리 보기)
  nextMoveOp(list, from) {
    for (let j = from + 1; j < list.length; j += 1) {
      const o = list[j];
      if (o.op === 'seg' || o.op === 'diag') return o;
      if (o.op === 'equip' || o.op === 'delete' || o.op === 'reset' || o.op === 'undo' || o.op === 'connect') return null;
    }
    return null;
  }

  // 명령·패드가 함께 쓰는 실행기. 커서·관경·재질·방향을 이어받아 그림을 그리고,
  // 끝나면 커서를 다음 명령이 이어 쓸 수 있게 남겨 둔다.
  execOps(ops, opts) {
    if (!ops || !ops.length) return null;
    this.lastBlocked = '';                  // 이번 명령에서 그리지 못한 이유(있으면 안내 문구)
    let cursor = { ...this.cmdCursor };
    let bore = this.cmdBore;
    let material = this.cmdMaterial;
    let conn = connOf({ conn: this.cmdConn });
    let pipeColor = null;            // v123 — 커서에 닿은 배관의 색을 이어 그리기에서도 이어받는다
    let rot = this.cmdRot;
    let axis = this.cmdAxis;
    let sign = this.cmdSign;
    let pts = null;
    let pipeSeq = this.state.pipes.length;
    const pipes = [];
    const equip = [];
    const edits = [];       // 이미 있던 배관 끝을 엘보 자리만큼 당기는 수정
    const equipSeq = {};
    const notes = [];
    let prevDir = null;     // 이번 명령에서 마지막으로 그린 구간의 진행 방향
    let equipDir = null;    // 명령 첫 부속의 진행 방향(뒤따르는 이동에서 미리 알아낸 것)
    let wantElbow = null;   // "엘보써서 위로 1000" — 다음 꺾임에 쓸 엘보

    const put = (p) => ({ x: r3(p.x), y: Math.max(0, r3(p.y)), z: r3(p.z) });

    const flush = () => {
      if (pts && pts.length >= 2) {
        pipeSeq += 1;
        pipes.push(makePipe({
          name: `PL-${String(pipeSeq).padStart(3, '0')} 새 배관`,
          bore, material, conn, points: pts.slice(),
          ...(pipeColor ? { color: pipeColor } : {}),
        }));
      }
      pts = null;
    };

    // 커서에 닿아 있는 **직전 배관 구간**을 찾는다 — 이 명령에서 그린 배관(아직 커밋 전) →
    // 이미 놓인 배관 순서로 본다. 끝점뿐 아니라 시작점(양쪽 끝 이어 그리기)도 본다.
    // 되돌아가는 방향(back)으로 뻗은 구간만 고른다 — 같은 점에 다른 방향 배관이 붙어 있어도 헷갈리지 않게.
    const prevPipeEnd = (p, back) => {
      const tol = 0.03;
      const pick = (points, local, spec) => {
        const n = points ? points.length : 0;
        if (n < 2) return null;
        const cands = [{ at: n - 1, inn: n - 2 }, { at: 0, inn: 1 }];
        for (let k = 0; k < cands.length; k += 1) {
          const c = cands[k];
          const B = points[c.at];
          const A = points[c.inn];
          if (Math.hypot(B.x - p.x, B.y - p.y, B.z - p.z) > tol) continue;
          const len = Math.hypot(B.x - A.x, B.y - A.y, B.z - A.z);
          if (len < 1e-4) continue;
          const ux = (B.x - A.x) / len;
          const uy = (B.y - A.y) / len;
          const uz = (B.z - A.z) / len;
          // 그린 방향과 **같거나 반대**로 놓인 배관을 모두 받는다 (v86).
          //  · 끝점이 꼭짓점이면 u = 그 배관의 진행 방향(같은 쪽, dot +1)
          //  · 시작점이 꼭짓점이면 u = 몸통에서 꼭짓점으로 나오는 방향(반대 쪽, dot −1)
          //  예전에는 같은 쪽만 받아서, 배관 '시작점'에서 이어 그릴 때 앞 배관을 못 찾고
          //  엘보를 꼭짓점에 그대로 세워 배관이 엘보 안으로 파고들었다(2026-11-28 `32527`).
          const dirDot = back ? (ux * back.x + uy * back.y + uz * back.z) : 0;
          if (back && dirDot < 0.9 && dirDot > -0.9) continue;
          return { points, at: c.at, inn: c.inn, len, ux, uy, uz, local, spec, dirDot };
        }
        return null;
      };
      if (pts) {
        const r = pick(pts, true, null);
        if (r) return r;
      }
      for (let i = pipes.length - 1; i >= 0; i -= 1) {
        const r = pick(pipes[i].points, true, pipes[i]);
        if (r) return r;
      }
      for (let i = this.state.pipes.length - 1; i >= 0; i -= 1) {
        const r = pick(this.state.pipes[i].points, false, this.state.pipes[i]);
        if (r) return r;
      }
      return null;
    };

    // 찾은 구간의 끝을 안쪽 점 쪽으로 f만큼 당긴다 — 엘보가 앉을 자리를 비운다.
    // (시작점이면 pts[0]을, 끝점이면 pts[n-1]을 옮긴다)
    const trimPipeEnd = (seg, f) => {
      if (!seg || !(f > 1e-4)) return false;
      const B = seg.points[seg.at];
      const np = put({ x: B.x - seg.ux * f, y: B.y - seg.uy * f, z: B.z - seg.uz * f });
      if (seg.local) seg.points[seg.at] = np;
      else edits.push({ id: seg.spec.id, index: seg.at, point: np });
      return true;
    };

    const nextEqSeq = (type) => {
      equipSeq[type] = (equipSeq[type] || this.state.equipment.filter((e) => e.type === type).length) + 1;
      return equipSeq[type];
    };

    // 지금 커서에 **배관이 실제로 닿아 있을 때만** 직전 진행 방향(lastDirV)을 이어받는다 (v98).
    // 예전에는 도면 다른 곳에 그린 배관의 방향을 그대로 받아, 아무것도 없는 새 시작점에서
    // `위로 1000`을 치면 허공에 엘보가 붙었다 — 사용자 제보 `빈 시작점에서 1000 입력 시 뜬금없는 엘보`.
    //  · 이번 명령에서 이미 그린 구간(prevDir)은 그대로 쓴다(연속 명령의 정상적인 꺾임).
    //  · 그 밖에는 커서에 배관 끝(prevPipeEnd)이나 장비 접합면(노즐 끝·플랜지 면)이 닿아 있을 때만.
    // 커서에 **실제로 닿아 있는 접합부**(배관 끝·부속 포트)의 바깥 방향 — 없으면 null (v128).
    //  · 배관 끝: 그 배관이 커서 쪽으로 나아가는 방향(ux·uy·uz) 그대로.
    //  · 부속 포트: 그 면의 실제 축(n.axis) — 45° 돌린 엘보 출구처럼 회전한 면도 따라간다.
    //  · 마지막으로 그은 방향(lastDirV)과 상관없이 실제 기하를 먼저 본다.
    const dirAtPoint = (p, tol) => {
      const t = tol == null ? 0.025 : tol;
      const hit = prevPipeEnd(p, null);
      if (hit) return { x: hit.ux, y: hit.uy, z: hit.uz };
      let best = null;
      this.state.equipment.forEach((e) => {
        equipPorts(e).forEach((n) => {
          if (!n || !n.tip || !n.axis) return;
          const d = Math.hypot(n.tip.x - p.x, n.tip.y - p.y, n.tip.z - p.z);
          if (d > t) return;
          if (!best || d < best.d) best = { d, ax: n.axis };
        });
      });
      return best ? { x: best.ax.x, y: best.ax.y, z: best.ax.z } : null;
    };

    const dirAtCursor = () => dirAtPoint(cursor);

    const putEquip = (type, extra) => {
      const t = EQUIP_TYPES[type];
      void t;
      // 지금 커서에 들어오는 배관의 진행 방향 — 인라인 부속은 이 벡터로 3D 회전을 맞춘다.
      const dv = prevDir || equipDir || dirAtCursor();
      const dir = INLINE_TYPES.has(type) && dv
        ? [r3(dv.x), r3(dv.y), r3(dv.z)] : null;
      // v128 — **색 이어받기**: 앞 배관(또는 앞 부속)에 칠한 도장 색을 새 부속도 그대로 입는다.
      //  예전에는 flush()로 만드는 직관에만 pipeColor가 들어가, 보라 배관 끝에 앉은 엘보·티만
      //  은색으로 그려졌다(사용자 2026-12-17 `34593`·`34599`·`34601` "색을 이어받아야지").
      //  · 칠한 색이 이미 있으면 그 색 → 이번 명령에서 물려받은 색 → 커서에 닿은 배관·부속의 색.
      //  · 특수 밸브(파랑 버터플라이)와 장비·계기는 제 색을 유지한다(Y 스트레이너는 v135부터 기본 재질색).
      const paint = (extra && extra.color)
        || pipeColor
        || this.pipeColorNear(cursor, 0.04)
        || null;
      const paintOk = !!paint && PAINT_INHERIT_TYPES.has(type);
      if (paintOk) pipeColor = paint;          // 뒤따르는 직관도 같은 색으로
      // bore — 밸브·피팅은 이 관경의 외경에 비례해 몸체·핸들 크기가 정해진다.
      const spec = makeEquipment(type, {
        name: `${t.short}-${100 + nextEqSeq(type)} ${t.label}`,
        x: cursor.x, y: cursor.y, z: cursor.z, rot,
        bore,
        conn,
        ...(paintOk ? { color: paint } : {}),
        ...(dir ? { dir } : {}),
        ...(extra || {}),
      });
      equip.push(spec);
      return spec;
    };

    // 꺾이는 자리 근처의 접합면(플랜지 면·노즐 끝·밸브 면) — 이 위에서 꺾이면 배관을 당겨
    // 자르는 대신 엘보를 **면 바깥에** 세워야 플랜지 구멍 안으로 파고들지 않는다.
    // 커서가 판 속에 살짝 물려 있어도 진행 방향에서 **가장 앞선 접합면**을 기준으로 삼는다
    // (플랜지 안쪽 면·바깥 면이 둘 다 가까울 때 안쪽 면에 세우면 판을 21mm 뚫고 들어갔다).
    const portBase = (p, tol, dirV) => {
      let hit = null;
      this.state.equipment.forEach((e) => {
        equipPorts(e).forEach((n) => {
          const d = Math.hypot(n.tip.x - p.x, n.tip.y - p.y, n.tip.z - p.z);
          if (d > (tol || 0.025)) return;
          const along = (n.tip.x - p.x) * dirV.x + (n.tip.y - p.y) * dirV.y + (n.tip.z - p.z) * dirV.z;
          if (!hit || along > hit.along) hit = { along, tip: { x: n.tip.x, y: n.tip.y, z: n.tip.z }, n, e };
        });
      });
      if (!hit) return null;
      // 면이 커서보다 앞(진행 방향)에 있으면 그 면 기준 — 뒤에 있으면 관 끝(커서) 기준
      return hit.along > 1e-4 ? hit.tip : { x: p.x, y: p.y, z: p.z };
    };

    // 꺾이는 꼭짓점: 각도에 맞는 엘보를 놓고 배관을 접합면에서 끊는다.
    //  · 각도는 **배관이 놓인 자리**로 잰다 — 앞 배관의 몸통 쪽으로 들어가는 방향(into)과
    //    새로 그리는 방향(next) 사이의 각. 135°면 45° 엘보, 90°면 엘보.
    //    (예전에는 '마지막으로 그린 방향(prev)'만 봐서는 배관 '시작점'에서 이어 그릴 때
    //     몸통이 반대쪽에 있는데도 135°로 재 45° 엘보를 빠뜨렸다 — 2026-11-28 `32527`)
    const cornerJoin = (next, prev) => {
      const seg0 = prevPipeEnd(cursor, prev);
      // v128 — 꺾임에 앉는 엘보도 앞 배관의 도장 색을 그대로 입는다.
      // (배관을 face만큼 당겨 자른 뒤에는 배관 끝이 76mm 넘게 떨어져 색을 못 찾는다)
      if (!pipeColor && seg0 && seg0.spec && seg0.spec.color) pipeColor = seg0.spec.color;
      // 앞 배관 몸통 쪽으로 들어가는 방향 — 엘보 다리는 이 방향으로 뻗는다.
      const into = seg0
        ? { x: -seg0.ux, y: -seg0.uy, z: -seg0.uz }
        : { x: -prev.x, y: -prev.y, z: -prev.z };
      // 꼭짓점으로 '들어오는' 진행 방향 — 엘보를 접합면 바깥에 세울 때 이쪽으로 밀어낸다.
      const arrive = { x: -into.x, y: -into.y, z: -into.z };
      const dot = into.x * next.x + into.y * next.y + into.z * next.z;
      const legs = THREE.MathUtils.radToDeg(Math.acos(Math.max(-1, Math.min(1, dot))));
      const auto = (legs > 120 && legs < 150) ? 'elbow45' : ((legs > 80 && legs < 100) ? 'elbow' : null);
      if (!auto && legs > 30 && legs < 60) {
        // 두 배관이 같은 쪽으로 접혀(다리 사이 45°) 엘보 하나로는 이을 수 없는 꺾임.
        // 비스듬히 겹쳐 놓으면 파고든 것처럼 보이므로 그리지 않고 방향을 알려 준다.
        wantElbow = null;
        this.lastBlocked = '이 꺾임은 45° 엘보 하나로 이을 수 없습니다 — 앞 배관 반대쪽으로 그려 주세요.';
        this.toast(this.lastBlocked, { type: 'err' });
        return { face: 0, fixed: false, abort: true };
      }
      const type = auto || wantElbow;
      wantElbow = null;
      if (!type) return { face: 0, fixed: false };
      const dims = elbowDims(type, bore);
      // 엘보 다리 방향 — 엘보45는 두 다리가 into와 **135°**, 90° 엘보는 90° 벌어져 있다.
      //  · w = into에 수직인 성분(next 쪽) → 45° 엘보 다리 둘째 = 0.707·(w − into), 90° 엘보 = w
      //  · 그은 방향이 딱 45°면 outLeg = next 그대로다(각도가 조금 틀어져도 관은 이 면 위에서 시작한다).
      const perp = {
        x: next.x - dot * into.x,
        y: next.y - dot * into.y,
        z: next.z - dot * into.z,
      };
      const pl = Math.hypot(perp.x, perp.y, perp.z);
      const w = pl > 1e-6
        ? { x: perp.x / pl, y: perp.y / pl, z: perp.z / pl }
        : { x: next.x, y: next.y, z: next.z };
      const c22 = Math.SQRT1_2;
      const outLeg = type === 'elbow45'
        ? {
          x: c22 * (w.x - into.x),
          y: c22 * (w.y - into.y),
          z: c22 * (w.z - into.z),
        }
        : { x: w.x, y: w.y, z: w.z };
      // 엘보는 **플랜지·노즐·배관 시작점을 뚫고 뒤로 넘어가면 안 된다** (2026-11-27 `32270`).
      //  · 접합면 위에서 꺾으면 → 그 면 바깥에 세운다.
      //  · 앞 배관이 짧거나(len <= face+20mm) 피팅값 자동계산 OFF면 → 배관은 그대로 두고
      //    엘보 입구를 배관 끝에 0mm로 붙인다 (사용자: "배관 끝에 엘보가 붙어야지").
      //  · 자동계산 ON + 배관이 충분히 길 때만 → 중심선 기준으로 face만큼 당겨 자르고 꼭짓점에 앉힌다.
      const elbowAt = () => putEquip(type, {
        bore,
        inDir: [r3(into.x), r3(into.y), r3(into.z)],
        outDir: [r3(outLeg.x), r3(outLeg.y), r3(outLeg.z)],
        rot: this.rotForDir(next, rot),
      });
      const note = (suffix) => notes.push(
        (type === 'elbow45' ? '45° 엘보 ' : '엘보 ') + suffix,
      );
      // 새 구간이 시작할 자리 — **엘보 출구 면 위**의 점(중심 + outLeg×face).
      //  직관을 꼭짓점에서 outLeg 대신 그은 방향(next)으로 띄우면 각도가 조금만
      //  어긋나도 엘보 끝면 안쪽에서 시작해 파고든 것처럼 보인다(2026-11-28 `32527`).
      const done = (fixed) => ({
        face: dims.face,
        fixed,
        startAt: put({
          x: cursor.x + outLeg.x * dims.face,
          y: cursor.y + outLeg.y * dims.face,
          z: cursor.z + outLeg.z * dims.face,
        }),
      });
      // ① 꺾임점이 플랜지·노즐 접합면 위 → 엘보를 그 면 바깥(면 + 진행방향×face)에 세운다.
      //    입구 면이 접합면에 0mm로 앉고, 새 구간은 엘보 출구 면에서 시작한다.
      //    커서가 면에 살짝 물려 있어도 **실제 접합면(tip)**을 기준으로 세워 판을 뚫지 않는다.
      //    (2026-11-26 `31611` — 손 그리기·플랜지 위에서 꺾으면 엘보 몸통이 판을 뚫고 들어갔다)
      const atFace = portBase(cursor, 0.025, arrive);
      if (atFace) {
        flush();
        cursor = put({
          x: atFace.x + arrive.x * dims.face,
          y: atFace.y + arrive.y * dims.face,
          z: atFace.z + arrive.z * dims.face,
        });
        elbowAt();
        note('(접합면 밖)');
        return done(true);   // 접합면 밖 배치는 고정 — 짧은 구간이라도 줄이지 않는다
      }
      // ② 배관 끝에서 꺾임 — 앞 배관을 당겨 자를 수 있을 때만 자른다.
      const seg = seg0;
      if (seg && this.fitAuto && seg.len > dims.face + 0.02) {
        trimPipeEnd(seg, dims.face);
        flush();
        elbowAt();
        note('자동');
        return done(false);
      }
      flush();
      if (!seg) {
        // 앞 배관을 찾지 못했다 — 예전처럼 꼭짓점에 앉힌다.
        elbowAt();
        note('자동');
        return done(false);
      }
      // 앞 배관은 그대로 두고, 엘보 입구 면을 배관 끝에 0mm로 맞춰 붙인다.
      cursor = put({
        x: cursor.x + arrive.x * dims.face,
        y: cursor.y + arrive.y * dims.face,
        z: cursor.z + arrive.z * dims.face,
      });
      elbowAt();
      note('(배관 끝)');
      return done(true);
    };

    // 한 구간을 그린다. 방향이 바뀌는 꼭짓점이면 엘보를 자동으로 앉힌다.
    let aborted = false;                      // 엘보로 이을 수 없는 꺾임 — 이 명령의 나머지 구간도 그리지 않는다
    const drawSegment = (v, meters) => {
      const prevV = prevDir || dirAtCursor();
      // v123 — 이어 그리기: 커서에 닿아 있는 배관이 색 지정돼 있으면 새 배관도 그 색으로 그린다.
      if (!pipeColor) {
        const c = this.pipeColorNear(cursor, 0.04);
        if (c) pipeColor = c;
      }
      let face = 0;
      let fixed = false;
      let startAt = null;
      if (prevV) {
        const dot = prevV.x * v.x + prevV.y * v.y + prevV.z * v.z;
        if (dot < 0.999) {
          const r = cornerJoin(v, prevV) || { face: 0, fixed: false };
          if (r.abort) { aborted = true; return; }   // 엘보 하나로 이을 수 없는 꺾임 — 그리지 않는다
          face = r.face || 0;
          fixed = !!r.fixed;
          startAt = r.startAt || null;
        } else if (wantElbow) wantElbow = null; // 일직선에는 꺾임이 없다
      }
      // 접합면 밖에 세운 엘보·엘보 출구 면(startAt)은 그 자리에서 시작해야 하므로 짧은 구간이라도 줄이지 않는다.
      if (this.fitAuto && !fixed && !startAt) face = meters > face + 1e-6 ? face : Math.min(face, meters * 0.45);
      const from = startAt
        ? put(startAt)
        : (face > 0
          ? put({ x: cursor.x + v.x * face, y: cursor.y + v.y * face, z: cursor.z + v.z * face })
          : { ...cursor });
      // 피팅값 자동계산(ON) — 입력한 길이는 **중심선 기준**이라 엘보가 차지한 face만큼 빼고
      //   실제 직관을 그린다 (200A 엘보 304.8mm + `500` → 직관 195.2mm).
      //   꺾임 없이 티·레듀샤의 접합면에서 바로 이어 그리는 경우에도 그 부속의
      //   중심~면 값(C·M·H/2)을 뺀다 — 입력한 길이가 부속 중심에서 잰 값이 된다 (v84).
      // OFF — 엘보 출구 면에서부터 입력한 길이를 그대로 직관으로 그린다 (`500` → 직관 500mm).
      // fixed(엘보를 접합면·배관 끝 바깥에 세운 경우)는 face가 입력 길이보다 클 수 있으므로
      //   뒤로 넘어가지 않게 최소 20mm만 남긴다.
      let fitOff = 0;
      let fitHit = null;
      if (this.fitAuto && !(face > 0)) {
        const hit = this.fitAllowanceAt(from, v, equip);
        // 입력한 길이가 부속 값보다 짧으면(직관 50mm도 남지 않으면) 그대로 그린다.
        if (hit && meters > hit.value + 0.05) {
          fitOff = hit.value;
          fitHit = hit;
        }
      }
      const run = this.fitAuto ? Math.max(0.02, meters - face - fitOff) : meters;
      if (fitHit) notes.push(`${fitHit.label} ${Math.round(fitHit.value * 1000)}mm 빼고 직관 ${Math.round(run * 1000)}mm`);
      const to = put({ x: from.x + v.x * run, y: from.y + v.y * run, z: from.z + v.z * run });
      if (!pts) pts = [from];
      pts.push(to);
      cursor = to;
      prevDir = { x: v.x, y: v.y, z: v.z };
      this.lastDirV = { ...prevDir };
    };

    for (let i = 0; i < ops.length; i += 1) {
      if (aborted) break;
      const op = ops[i];
      if (op.op === 'bore') { bore = op.bore; continue; }
      if (op.op === 'material') { material = op.material; continue; }
      if (op.op === 'conn') { conn = connOf({ conn: op.conn }); continue; }
      if (op.op === 'nippleThread') {
        // 니쁠 나사산 — 이후에 놓는 니쁠의 기본값 (v96).
        this.cmdNippleThread = op.thread === 'one' ? 'one' : 'both';
        notes.push(`니쁠 ${NIPPLE_THREAD_LABELS[this.cmdNippleThread]}`);
        continue;
      }
      if (op.op === 'newpipe') { flush(); this.lastDirV = null; prevDir = null; pipeColor = null; continue; }
      if (op.op === 'seg') {
        // world: 손 그리기가 고른 축은 화면 기준이 아니라 실제 3D 축이다.
        // dir: 45° 대각선처럼 축 하나로 말할 수 없는 방향은 3D 단위 벡터로 그대로 받는다.
        let v;
        if (op.world && op.dir) {
          const l = Math.hypot(op.dir.x || 0, op.dir.y || 0, op.dir.z || 0) || 1;
          v = { x: (op.dir.x || 0) / l, y: (op.dir.y || 0) / l, z: (op.dir.z || 0) / l };
          // 다음 명령·커서가 이어 쓸 대표 축은 가장 큰 성분으로 남긴다.
          axis = Math.abs(v.y) > Math.max(Math.abs(v.x), Math.abs(v.z)) ? 'y'
            : (Math.abs(v.x) >= Math.abs(v.z) ? 'x' : 'z');
          sign = v[axis] < 0 ? -1 : 1;
          rot = this.cmdRotFor(axis, sign);
        } else {
          // 방향을 지정하지 않은 길이 명령(`50`) — 직전 구간이 45° 경사(비축)면 **그 방향 그대로**
          // 직진한다 (v118). cmdAxis(90° 축)로 그리면 45° 엘보 출구에서 방향이 꺾여 엘보가 하나
          // 더 앉고 배관이 다른 쪽으로 나간다(사용자 `44055`·`44078` "45도 엘보를 썼으면 그 방향으로
          // 배관이 그려져야지"). 커서에 배관 끝·접합면이 닿아 있을 때만(dirAtCursor) 이어받는다.
          const cont = (!op.world && !op.axis) ? dirAtCursor() : null;
          const contDiag = !!cont && (() => {
            const c = [Math.abs(cont.x), Math.abs(cont.y), Math.abs(cont.z)].sort((p, q) => q - p);
            return c[1] > 0.2;      // 두 번째 성분이 0.2 이상 = 축이 아닌 경사 방향
          })();
          if (contDiag) {
            v = { x: cont.x, y: cont.y, z: cont.z };
            axis = Math.abs(v.y) > Math.max(Math.abs(v.x), Math.abs(v.z)) ? 'y'
              : (Math.abs(v.x) >= Math.abs(v.z) ? 'x' : 'z');
            sign = v[axis] < 0 ? -1 : 1;
            rot = this.cmdRotFor(axis, sign);
          } else {
            const m = op.world
              ? { axis: op.axis || axis, sign: (op.sign || 1) < 0 ? -1 : 1 }
              : (op.axis ? this.dirToWorld(op.axis, op.sign) : { axis, sign });
            axis = m.axis;
            sign = m.sign < 0 ? -1 : 1;
            rot = this.cmdRotFor(axis, sign);
            v = { x: axis === 'x' ? sign : 0, y: axis === 'y' ? sign : 0, z: axis === 'z' ? sign : 0 };
          }
        }
        drawSegment(v, op.meters);
        continue;
      }
      if (op.op === 'offset45') {
        // 45° 오프셋 — 수평 방향 h로 나가면서 위로 45° 오르는 대각선. 길이는 빗변(중심선).
        // 양 끝 꺾임에 45° 엘보가 자동으로 앉고, 두 번째 엘보는 이어지는 직관이 생길 때 앉는다.
        const ang = THREE.MathUtils.degToRad(op.angle || 45);
        const h = op.axis
          ? { axis: op.axis, sign: op.sign < 0 ? -1 : 1 }
          : this.heading();
        const c = Math.cos(ang);
        const v = {
          x: (h.axis === 'x' ? (h.sign < 0 ? -1 : 1) : 0) * c,
          y: Math.sin(ang),
          z: (h.axis === 'z' ? (h.sign < 0 ? -1 : 1) : 0) * c,
        };
        axis = h.axis;
        sign = h.sign < 0 ? -1 : 1;
        rot = this.cmdRotFor(axis, sign);
        drawSegment(v, op.meters);
        // 계산 근거를 남긴다 — 빗변·엘보값·직관 절단 길이
        const info = this.offset45Info((op.offset || op.meters * Math.SQRT1_2) * 1000);
        notes.push(`45° 오프셋 ${Math.round(info.H * 1000)}mm · 빗변 ${Math.round(info.hyp * 1000)}mm`
          + ` · 직관 절단 ${Math.round(info.cut * 1000)}mm`);
        this.lastOffset45 = info;
        continue;
      }
      if (op.op === 'diag') {
        // 45° 경사 — 길이는 경사관 실제 길이, 수평·수직 성분으로 나뉜다.
        const ang = THREE.MathUtils.degToRad(op.angle || 45);
        const h = op.axis
          ? this.dirToWorld(op.axis, op.sign)
          : (axis !== 'y' ? { axis, sign } : this.heading());
        const vert = op.vert < 0 ? -1 : 1;
        const c = Math.cos(ang);
        let v = {
          x: (h.axis === 'x' ? (h.sign < 0 ? -1 : 1) : 0) * c,
          y: vert * Math.sin(ang),
          z: (h.axis === 'z' ? (h.sign < 0 ? -1 : 1) : 0) * c,
        };
        // 조이스틱 45° — 직전 배관 방향을 그대로 이어받아 **바깥 45°** 로만 꺾는다 (v94).
        if (this.diag45 && op.pad && Math.abs(ang - Math.PI / 4) < 1e-6) {
          const snap = this.outward45(prevDir || dirAtCursor(), v);
          if (snap) v = snap;
        }
        axis = h.axis;
        sign = h.sign < 0 ? -1 : 1;
        rot = this.cmdRotFor(axis, sign);
        drawSegment(v, op.meters);
        notes.push(`${op.angle}° 경사 ${fmt(op.meters * Math.cos(ang))}·${fmt(op.meters * Math.sin(ang))}m`);
        continue;
      }
      if (op.op === 'turn') {
        const m = this.dirToWorld(op.axis, op.sign);
        axis = m.axis;
        sign = m.sign < 0 ? -1 : 1;
        rot = this.cmdRotFor(axis, sign);
        notes.push('방향 전환');
        continue;
      }
      if (op.op === 'delete') {
        flush();
        this.commitCmd(pipes, equip, edits);
        this.deleteLast(op);
        return null;
      }
      if (op.op === 'move') {
        flush();
        this.commitCmd(pipes, equip, edits);
        this.moveTarget(op);
        return null;
      }
      if (op.op === 'connect') {
        flush();
        const hit = this.resolveConnect(op, cursor);
        if (!hit) {
          this.toast(op.target === 'pipe' ? '연결할 다른 배관을 찾지 못했습니다.' : '연결할 부속·장비를 찾지 못했습니다.', { type: 'err' });
          continue;
        }
        // 45° 모드 — 90° 직교 대신 정확한 45° 경사 경로로 잇는다 (v85)
        // v123 — 출발쪽 배관 색 → 없으면 도착쪽 배관 색을 이어받는다
        if (!pipeColor && hit.color) pipeColor = hit.color;
        if (this.diag45) {
          const dp = this.diag45Path(cursor, hit.p, {
            bore: hit.bore && BORES[hit.bore] ? hit.bore : bore,
            portAxis: hit.seat === 'flange' ? hit.portAxis : null,
          });
          if (hit.bore && BORES[hit.bore]) {
            bore = hit.bore;
            notes.push(`노즐 관경 ${bore}`);
          }
          dp.runs.forEach((r) => {
            pipeSeq += 1;
            pipes.push(makePipe({
              name: `PL-${String(pipeSeq).padStart(3, '0')} 연결`,
              bore, material, conn, points: [{ ...r[0] }, { ...r[1] }],
              ...(pipeColor ? { color: pipeColor } : {}),
            }));
          });
          dp.elbows.forEach((eb) => {
            equip.push(makeEquipment(eb.type, {
              name: `${EQUIP_TYPES[eb.type].short}-${100 + nextEqSeq(eb.type)} ${EQUIP_TYPES[eb.type].label}`,
              x: eb.at.x, y: eb.at.y, z: eb.at.z, bore: eb.bore,
              inDir: eb.inDir, outDir: eb.outDir,
              rot: this.rotForDir({ x: eb.outDir[0], y: eb.outDir[1], z: eb.outDir[2] }, rot),
            }));
          });
          const P = dp.points;
          const prev = P[P.length - 2] || cursor;
          const last = P[P.length - 1] || hit.p;
          const lx = last.x - prev.x, ly = last.y - prev.y, lz = last.z - prev.z;
          const ln = Math.hypot(lx, ly, lz) || 1;
          prevDir = { x: lx / ln, y: ly / ln, z: lz / ln };
          this.lastDirV = { ...prevDir };
          axis = Math.abs(lx) >= Math.abs(ly) && Math.abs(lx) >= Math.abs(lz) ? 'x'
            : (Math.abs(lz) >= Math.abs(ly) ? 'z' : 'y');
          sign = (axis === 'x' ? lx : axis === 'z' ? lz : ly) < 0 ? -1 : 1;
          rot = this.cmdRotFor(axis, sign);
          cursor = { x: hit.p.x, y: Math.max(0, hit.p.y), z: hit.p.z };
          const n45 = dp.elbows.filter((e) => e.type === 'elbow45').length;
          notes.push(`${hit.label}에 연결 ${fmt(hit.d)}m`);
          if (dp.elbows.length) notes.push(`45° 엘보 ${n45} · 엘보 ${dp.elbows.length - n45}`);
          continue;
        }
        // 플랜지 접합면이면 축 방향으로 꺾어 앉힌다 — 엘보 + 맞물림 플랜지 (v67).
        const seated = hit.seat === 'flange'
          ? this.seatAtFlangePort(cursor, { p: hit.p, portAxis: hit.portAxis, bore: hit.bore || bore })
          : null;
        const path = seated ? seated.path : this.orthoPath(cursor, hit.p);
        // 노즐 끝에 붙었으면 그 노즐 관경으로 배관을 뽑는다(이후 명령도 그 관경으로 이어진다).
        if (hit.bore && BORES[hit.bore]) {
          bore = hit.bore;
          notes.push(`노즐 관경 ${bore}`);
        }
        pipeSeq += 1;
        pipes.push(makePipe({
          name: `PL-${String(pipeSeq).padStart(3, '0')} 연결`,
          bore, material, conn, points: path,
          ...(pipeColor ? { color: pipeColor } : {}),
        }));
        if (seated && seated.elbow) {
          const eb = seated.elbow;
          equip.push(makeEquipment(eb.type, {
            name: `${EQUIP_TYPES[eb.type].short}-${100 + this.state.equipment.filter((q) => q.type === eb.type).length + equip.filter((q) => q.type === eb.type).length + 1} ${EQUIP_TYPES[eb.type].label}`,
            x: eb.at.x, y: eb.at.y, z: eb.at.z, bore: eb.bore,
            inDir: eb.inDir, outDir: eb.outDir,
            rot: this.rotForDir({ x: eb.outDir[0], y: eb.outDir[1], z: eb.outDir[2] }, rot),
          }));
          notes.push('엘보 자동');
        }
        // 마지막 구간 방향으로 다음 명령을 이어갈 수 있게 방향을 맞춘다.
        const prev = path[path.length - 2] || cursor;
        const last = path[path.length - 1];
        const dx = last.x - prev.x, dy = last.y - prev.y, dz = last.z - prev.z;
        axis = Math.abs(dx) >= Math.abs(dy) && Math.abs(dx) >= Math.abs(dz) ? 'x'
          : (Math.abs(dz) >= Math.abs(dy) ? 'z' : 'y');
        const dv = axis === 'x' ? dx : axis === 'z' ? dz : dy;
        sign = dv < 0 ? -1 : 1;
        rot = this.cmdRotFor(axis, sign);
        const len = Math.hypot(dx, dy, dz) || 1;
        prevDir = { x: dx / len, y: dy / len, z: dz / len };
        this.lastDirV = { ...prevDir };
        cursor = { x: hit.p.x, y: Math.max(0, hit.p.y), z: hit.p.z };
        notes.push(`${hit.label}에 연결 ${fmt(hit.d)}m`);
        continue;
      }
      if (op.op === 'equip') {
        const t = EQUIP_TYPES[op.type];
        if (!t) continue;
        // 열교환기는 타입(양쪽·한쪽 둥근 / 양쪽 평판)을 먼저 고른다.
        // 명령에 타입까지 말했으면(열교환기 양쪽) 바로 놓고, 아니면 선택 창을 띄운다.
        let hxType = op.hxType && HX_TYPES.includes(op.hxType) ? op.hxType : null;
        if (op.type === 'hx' && !hxType) {
          const rawTxt = String(this.lastRawCommand || '');
          if (/양쪽|양면/.test(rawTxt)) hxType = 'both';
          else if (/한쪽|단면/.test(rawTxt)) hxType = 'one';
          else if (/평판|플랫/.test(rawTxt)) hxType = 'flat';
        }
        if (op.type === 'hx' && !hxType) {
          if (opts.source !== 'ai' && opts.source !== 'hand') {
            this.commitCmd(pipes, equip, edits);
            this.chooseAndAdd('hx');
            return null;
          }
          hxType = 'both';
        }
        const isElbow = op.type === 'elbow' || op.type === 'elbow45';
        // v93 — 조이스틱 45°가 켜져 있으면 명령창의 `엘보`만으로도 **45° 엘보**를 놓는다.
        //  (명시적으로 `90도 엘보`라고 쓴 경우만 90° — 사용자 제보 `32688`~`32692`)
        let eqType = op.type;
        if (op.type === 'elbow' && (op.deg === 45 || (this.diag45 && op.deg !== 90))) eqType = 'elbow45';
        // "엘보써서 위로 1000" — 다음 구간이 꺾이면 그 꼭짓점에 엘보를 앉힌다 (중복 방지)
        if (isElbow && this.nextMoveOp(ops, i) && (prevDir || dirAtCursor())) {
          wantElbow = eqType;
          continue;
        }
        const inline = INLINE_TYPES.has(op.type);
        if (inline) flush(); // 부속이 들어가는 자리에서 배관을 끊고, 부속 뒤에서 다시 이어 그린다.
        // 이 명령에서 아직 움직이지 않았으면 바로 뒤에 오는 이동 방향으로 부속을 앉힌다.
        // (`25a 볼벨브 위로 600` — 예전에는 직전 명령의 방향으로 놓여 배관에서 옆으로 비껴났다)
        if (inline && !prevDir) {
          const nx = this.nextMoveOp(ops, i);
          if (nx && nx.axis) {
            axis = nx.axis;
            sign = nx.sign === -1 ? -1 : 1;
            equipDir = { x: axis === 'x' ? sign : 0, y: axis === 'y' ? sign : 0, z: axis === 'z' ? sign : 0 };
          }
        }
        // "단조 볼밸브"처럼 부속 앞에 단조/소켓/나사가 붙어 온 부속은 그것만 단조형으로 놓는다.
        const pieceConn = op.conn === 'forged' ? 'forged' : conn;
        const extra = isElbow
          ? { bore, conn: pieceConn }
          : (op.size1 && op.size2 ? { bore1: op.size1, bore2: op.size2, conn: pieceConn } : { conn: pieceConn });
        if (op.type === 'hx' && hxType) extra.hxType = hxType;
        // 펌프 모양(v122) — 명령·AI가 말한 모양(입형·수직·다단 / 횡형·엔드석션 / 측면)을 그대로 쓴다.
        if (op.type === 'pump') {
          let pumpType = op.pumpType && PUMP_TYPES.includes(op.pumpType) ? op.pumpType : null;
          if (!pumpType) {
            const rawTxt = String(this.lastRawCommand || '');
            if (/입형|수직|다단|인라인|부스터/.test(rawTxt)) pumpType = 'vertical';
            else if (/측면|옆\s*모터|기존\s*모양/.test(rawTxt)) pumpType = 'side';
            else if (/횡형|엔드석션|수평|end\s*suction/i.test(rawTxt)) pumpType = 'horizontal';
          }
          extra.pumpType = pumpType || PUMP_DEFAULT_TYPE;
        }
        // 니쁠 — 이 명령에 붙은 나사산(양나사·편나사)이나 마지막으로 고른 기본값을 따른다(v96)
        if (op.type === 'nipple') {
          const th = op.thread === 'one' || op.thread === 'both' ? op.thread : this.cmdNippleThread;
          extra.thread = th === 'one' ? 'one' : 'both';
        }
        const spec = putEquip(eqType, extra);
        if (isElbow) {
          // 엘보 — 커서(직전 배관 끝)에 **입구 면**을 맞추고 꺾임점을 face만큼 앞에 둔다.
          // 예전에는 커서에 꺾임점을 두고 로컬 +X를 진행 방향으로 돌려 세워, 입구가 위를 향해
          // 뒤집힌 채 등이 밸브 위에 얹혔다(2026-11-25 `31597` 캡처).
          // v128 — dv는 **커서에 실제로 닿아 있는 배관 끝·부속 포트의 방향**을 먼저 본다.
          //  회전한 엘보 출구처럼 lastDirV(= 마지막으로 그은 방향)와 실제 축이 다를 때
          //  lastDirV를 쓰면 엘보 입구가 배관 끝에서 떠서 어긋나 붙었다(사용자 `34599`).
          const atDir = dirAtPoint(cursor);
          const dv = atDir || prevDir || equipDir || this.lastDirV
            || { x: axis === 'x' ? sign : 0, y: axis === 'y' ? sign : 0, z: axis === 'z' ? sign : 0 };
          const dims = elbowDims(eqType, spec.bore || bore);
          // "엘보 왼쪽"처럼 명령에 방향을 함께 썼으면 그 방향으로 꺾는다(v91).
          const faceV = op.face && op.face.axis
            ? (() => {
              const w = this.dirToWorld(op.face.axis, op.face.sign);
              return { x: w.axis === 'x' ? w.sign : 0, y: w.axis === 'y' ? w.sign : 0, z: w.axis === 'z' ? w.sign : 0 };
            })() : null;
          // 조이스틱에서 고른 방향 — 90° 엘보는 **축 하나**(padAxisPick), 45° 엘보는 45° 모드의
          // 수평·수직 대각선까지 그대로 받아 45° 꺾임을 만든다(v128).
          const pick = faceV || (eqType === 'elbow45' ? this.padDirAny() : this.padAxisPick());
          const dot = pick ? pick.x * dv.x + pick.y * dv.y + pick.z * dv.z : 0;
          let pick90 = pick && Math.abs(dot) < 0.7 ? pick : null;
          // 말한 방향이 진행 축과 나란하면(왼쪽/오른쪽) 그 쪽으로 90° 돌린다 — 예전에는 위로 솟았다.
          if (!pick90 && faceV && faceV.x) pick90 = this.perpTurn(dv, faceV.x < 0);
          let outV = pick90 || this.turnDirFor(dv);
          if (eqType === 'elbow45') {
            // v128 — 고른 방향이 어떤 방향이든 **진행 방향에서 정확히 45°** 로 꺾는다.
            //  · 수평 배관 + ←·→·앞·뒤 → 고른 쪽으로 바닥면 45° (예전에는 늘 위로 들렸다 — `34597`)
            //  · ↑·↓ 를 골랐을 때만 위·아래 45°
            const o45 = this.outward45(dv, pick || this.diagTurnFor(dv));
            outV = o45 || this.turnDirFor(dv);
          }
          // 바닥(0m)보다 아래로 꺾는 45°는 그리지 않고 알려 준다 — 몸통이 바닥을 뚫는다
          if (outV.y < -0.1 && cursor.y + outV.y * dims.face < -1e-6) {
            this.lastBlocked = '바닥(0m)보다 아래로는 꺾을 수 없습니다 — 45° 위·수평을 쓰세요.';
            this.toast(this.lastBlocked, { type: 'err' });
            continue;
          }
          spec.inDir = [r3(-dv.x), r3(-dv.y), r3(-dv.z)];
          spec.outDir = [r3(outV.x), r3(outV.y), r3(outV.z)];
          delete spec.dir;
          spec.x = r3(cursor.x + dv.x * dims.face);
          spec.y = Math.max(0, r3(cursor.y + dv.y * dims.face));
          spec.z = r3(cursor.z + dv.z * dims.face);
          cursor = put({
            x: r3(spec.x + outV.x * dims.face),
            y: Math.max(0, r3(spec.y + outV.y * dims.face)),
            z: r3(spec.z + outV.z * dims.face),
          });
          axis = Math.abs(outV.x) >= Math.abs(outV.y) && Math.abs(outV.x) >= Math.abs(outV.z) ? 'x'
            : (Math.abs(outV.z) >= Math.abs(outV.y) ? 'z' : 'y');
          sign = (axis === 'x' ? outV.x : axis === 'z' ? outV.z : outV.y) < 0 ? -1 : 1;
          rot = this.cmdRotFor(axis, sign);
          prevDir = { x: outV.x, y: outV.y, z: outV.z };
          this.lastDirV = { ...prevDir };
          // v128 — 엘보가 조이스틱에서 고른 방향을 **이미 썼으니** 그 선택을 비운다.
          //  남겨 두면 이어서 친 `1000`이 같은 45°를 한 번 더 꺾어(위로 솟아 오르거나)
          //  그 꺾임에 45° 엘보가 또 붙었다(사용자 `34597`·`34601`
          //  "45도 엘보를 썼으면 그 방향으로 배관이 그려져야지").
          this.pending = null;
          notes.push(eqType === 'elbow45' ? '45° 엘보' : '엘보');
          continue;
        }
        // spec.w = builders.js 메시의 실제 좌우 접합면 폭. 그래서 이 값만큼만 전진시키면 틈이 생기지 않는다.
        const len = inline ? (spec.w || 0) : 0;
        // 양쪽 4mm씩 살짝 물리게 놓아 접합면에 실금 같은 틈이 보이지 않게 한다.
        const ov = len > 0 ? Math.min(0.004, len * 0.15) : 0;
        const half = len > 0 ? len / 2 - ov : 0;
        // 놓는 방향은 putEquip 이 실제로 쓴 진행 벡터(spec.dir)를 그대로 따른다 (v119).
        //  45° 경사 배관 끝에서는 부속의 기울기만 45°이고 자리·커서는 대각선으로 전진해야
        //  입구 접합면이 배관 끝에 맞물린다. 예전에는 위치·커서를 직교 axis 한 축으로만
        //  옮겨, 티가 45°로 기울어진 채 수평으로 비껴 앉아 배관에서 떨어져 보였다
        //  (사용자 2026-12-15 `34406` "45도에 티를 그리니까 이렇게 그려지네").
        const dvDir = (() => {
          if (Array.isArray(spec.dir)) {
            const dx = Number(spec.dir[0]) || 0;
            const dy = Number(spec.dir[1]) || 0;
            const dz = Number(spec.dir[2]) || 0;
            const dl = Math.hypot(dx, dy, dz);
            if (dl > 1e-6) return { x: dx / dl, y: dy / dl, z: dz / dl };
          }
          return {
            x: axis === 'x' ? sign : 0,
            y: axis === 'y' ? sign : 0,
            z: axis === 'z' ? sign : 0,
          };
        })();
        spec.x = r3(cursor.x + dvDir.x * half);
        spec.y = ON_FLOOR_TYPES.has(op.type) ? 0 : Math.max(0, r3(cursor.y + dvDir.y * half));
        spec.z = r3(cursor.z + dvDir.z * half);
        // Y자 스트레이너 — 커서(붙는 자리)가 펌프 흡입(IN) 노즐이면 Y 바스켓을 펌프 쪽으로 (v92)
        if (op.type === 'yvalve' && this.autoStrainerFlow(spec, { x: cursor.x, y: cursor.y, z: cursor.z })) {
          notes.push('Y가지 펌프(하류) 쪽으로');
        }
        if (inline) {
          cursor = put({
            x: r3(cursor.x + dvDir.x * (len - ov * 2)),
            y: Math.max(0, r3(cursor.y + dvDir.y * (len - ov * 2))),
            z: r3(cursor.z + dvDir.z * (len - ov * 2)),
          });
          // 부속을 지나온 방향을 그대로 남겨, 뒤에 이어지는 배관·부속도 45° 방향을 잃지 않게 한다.
          prevDir = { x: dvDir.x, y: dvDir.y, z: dvDir.z };
          this.lastDirV = { ...prevDir };
        }
        // 레듀샤는 2차 관경으로 커서 관경을 바꿔, 이어지는 배관이 작은 관경으로 나가게 한다.
        if (op.type === 'reducer' && op.size2 && BORES[op.size2]) {
          bore = op.size2;
          notes.push(`레듀샤 ${op.size1}→${op.size2} · 이후 ${op.size2}`);
        }
        continue;
      }
      if (op.op === 'undo') {
        flush();
        this.commitCmd(pipes, equip, edits);
        this.undo();
        return null;
      }
      if (op.op === 'reset') {
        flush();
        this.commitCmd(pipes, equip, edits);
        this.clearAll({ silent: true });
        this.toast('새 도면 — 장비·배관을 모두 지웠습니다.', { action: '되돌리기', onAction: () => this.undo() });
        return null;
      }
      if (op.op === 'help') { this.openCmdHelp(); return null; }
    }
    flush();

    this.cmdBore = bore;
    this.cmdMaterial = material;
    this.cmdConn = conn;
    this.cmdAxis = axis;
    this.cmdSign = sign;
    this.cmdRot = rot;
    this.updatePadInfo();

    if (!pipes.length && !equip.length) {
      const tail = `커서 (${fmt(cursor.x)}, ${fmt(cursor.y)}, ${fmt(cursor.z)})m`;
      this.toast(this.lastBlocked || (notes.length
        ? `${notes.join(' · ')} · ${tail}`
        : `다음 배관: ${bore} ${MATERIALS[material].label} · ${tail}`),
      this.lastBlocked ? { type: 'err' } : undefined);
      return { cursor };
    }

    this.commitCmd(pipes, equip, edits);
    // v72 — 방금 그린 배관 끝이 탱크 외벽 가까이오면 그 높이·자리에 노즐을 맞춘다.
    let fitNote = null;
    if (pipes.length) {
      const lastPipe = pipes[pipes.length - 1];
      const fi = this.autoFitTankNozzle(lastPipe, lastPipe.points.length - 1);
      if (fi) {
        fitNote = fi.text;
        cursor = { ...lastPipe.points[lastPipe.points.length - 1] };
        this.rebuild();
      }
    }
    // 다음 명령이 같은 자리에서 이어지도록 커서를 남긴다 (선택은 비어 있어도 커서는 유지).
    this.setCmdCursor(cursor, true);
    // v92 — 새로 그린 끝점이 화면 밖으로 나가지 않게 카메라가 따라간다(첫 장비는 다가간다).
    this.afterDrawCamera(pipes, equip);

    const bits = [];
    if (pipes.length) bits.push(`배관 ${pipes.length}개 ${fmt(pipes.reduce((s, p) => s + pipeLength(p.points), 0))}m`);
    if (equip.length) {
      const last = EQUIP_TYPES[equip[equip.length - 1].type].label;
      bits.push(equip.length > 1 ? `부속 ${equip.length}개 (${last} 등)` : last);
    }
    if (notes.length) bits.push(notes.join(' · '));
    if (fitNote) bits.push(fitNote);
    if (this.lastBlocked) bits.push(this.lastBlocked);
    this.toast(`${bits.join(' · ')} · ${bore} · 커서 (${fmt(cursor.x)}, ${fmt(cursor.y)}, ${fmt(cursor.z)})m`,
      this.lastBlocked ? { type: 'err' } : undefined);
    return { cursor };
  }

  commitCmd(pipes, equip, edits) {
    const hasEdits = Array.isArray(edits) && edits.length;
    if (!pipes.length && !equip.length && !hasEdits) return;
    this.pushUndo('명령 실행');
    if (hasEdits) {
      edits.forEach((ed) => {
        const target = this.state.pipes.find((p) => p.id === ed.id);
        if (target && target.points[ed.index]) target.points[ed.index] = ed.point;
      });
    }
    if (pipes.length) this.state.pipes.push(...pipes);
    if (equip.length) this.state.equipment.push(...equip);
    // 엘보 접합면 ↔ 직관 끝을 **0mm** 로 마무리한다 (v86).
    //  어떤 경로로 그렸든(fitAuto ON/OFF·연속 꺾기·손 그리기·이어 그리기) 틈이나 파고듦을 남기지 않는다.
    this.repairJoints(pipes, equip);
    // v136 — 새로 놓은 배관·부속이 기존 접합면·중심축에 1~15mm 미세하게 어긋났으면 0.0mm로 맞춘다.
    if (this.magnetSnap) {
      (pipes || []).forEach((p) => { if (p) this.microAlignSnap([p], {}); });
      (equip || []).forEach((e) => { if (e) this.microAlignSnap([e], {}); });
    }
    // 계기는 방금 그린 배관 외벽에 바로 붙인다(니쁠이 배관 중심을 향해 직각으로 꽂힘).
    equip.forEach((e) => {
      if (isSideMounted(e)) attachGaugeToPipe(this.state.pipes, e);
    });
    if (equip.length) this.lastAdded = { kind: 'equipment', id: equip[equip.length - 1].id };
    else if (pipes.length) this.lastAdded = { kind: 'pipe', id: pipes[pipes.length - 1].id };
    // 연속으로 명령을 칠 수 있게 선택은 비워 둔다 (모바일에서 속성 패널이 명령창을 가리는 것 방지)
    this.selection = null;
    this.rebuild();
  }

  // ── 엘보 ↔ 직관 끝면 0mm 마무리 (v86) ───────────────────────────────
  // fitAuto ON/OFF·연속 꺾기 어느 쪽이든, 엘보가 섰으면 그 **양쪽 접합면 위에** 배관 끝이
  // 정확히 앉아야 한다(사용자 2026-11-29 `32544`·`32546`·`32548` — 엘보가 빠지거나 뒤집혀
  // 직관을 파고들고, 앞뒤로 빈 틈이 생김). 엘보는 그대로 두고, 아주 가까운(face×1.6+20mm)
  // 배관 끝만 접합면 위로 옮겨 붙인다 — 옮기는 거리는 한 face 이내라 배관 방향은 그대로다.
  repairJoints(pipes, equips) {
    const all = (this.state.pipes || []).slice();
    (pipes || []).forEach((p) => {
      if (p && Array.isArray(p.points) && !all.includes(p)) all.push(p);
    });
    if (!all.length) return;
    const pipeEnds = () => {
      const out = [];
      all.forEach((p) => {
        const pts = p && p.points;
        if (!Array.isArray(pts) || pts.length < 2) return;
        out.push({ pipe: p, i: 0 }, { pipe: p, i: pts.length - 1 });
      });
      return out;
    };
    const elbowList = () => (this.state.equipment || [])
      .concat((equips || []).filter((e) => e && !this.state.equipment.includes(e)))
      .filter((e) => e && (e.type === 'elbow' || e.type === 'elbow45'));
    // 이번 명령에서 새로 그린 배관 — 예전에 그려 둔 이음은 건드리지 않는다.
    const fresh = new Set((pipes || []).filter((p) => p && Array.isArray(p.points)));
    // ── ① 엘보 없이 맞닿은 배관 끝 — 두 배관의 사잇각에 맞는 엘보를 세운다 ──
    //   (45° 꺾임 → 45° 엘보, 90° 꺾임 → 90° 엘보. 어느 경로로 그렸든 빈 이음을 남기지 않는다)
    const ends0 = pipeEnds();
    const made = [];                      // 이 함수에서 새로 세운 엘보
    const hasElbowAt = (p) => elbowList().some((e) =>
      Math.hypot(e.x - p.x, e.y - p.y, e.z - p.z) < 0.3);
    const outward = (en) => {
      const pts = en.pipe.points;
      const q = pts[en.i];
      const o = pts[en.i === 0 ? 1 : pts.length - 2];
      const l = Math.hypot(o.x - q.x, o.y - q.y, o.z - q.z) || 1;
      return { x: (o.x - q.x) / l, y: (o.y - q.y) / l, z: (o.z - q.z) / l };
    };
    for (let i = 0; i < ends0.length; i += 1) {
      for (let j = i + 1; j < ends0.length; j += 1) {
        const A = ends0[i];
        const B = ends0[j];
        if (A.pipe === B.pipe) continue;
        if (!fresh.has(A.pipe) && !fresh.has(B.pipe)) continue;
        const pa = A.pipe.points[A.i];
        const pb = B.pipe.points[B.i];
        const gap = Math.hypot(pa.x - pb.x, pa.y - pb.y, pa.z - pb.z);
        if (gap > 0.002 || hasElbowAt(pa)) continue;
        const intoA = outward(A);
        const intoB = outward(B);
        const dot = intoA.x * intoB.x + intoA.y * intoB.y + intoA.z * intoB.z;
        const legs = Math.acos(Math.max(-1, Math.min(1, dot))) * 180 / Math.PI;
        const type = (legs > 120 && legs < 150) ? 'elbow45' : ((legs > 78 && legs < 102) ? 'elbow' : null);
        if (!type) continue;
        const bore = BORES[A.pipe.bore] ? A.pipe.bore : (BORES[B.pipe.bore] ? B.pipe.bore : '100A');
        const dims = elbowDims(type, bore);
        const same = this.state.equipment.filter((e) => e.type === type).length;
        const spec = makeEquipment(type, {
          name: `${EQUIP_TYPES[type].short}-${100 + same + 1} ${EQUIP_TYPES[type].label}`,
          x: r3(pa.x), y: Math.max(0, r3(pa.y)), z: r3(pa.z), bore,
          inDir: [r3(intoA.x), r3(intoA.y), r3(intoA.z)],
          outDir: [r3(intoB.x), r3(intoB.y), r3(intoB.z)],
          rot: this.rotForDir(intoB, this.cmdRot),
        });
        this.state.equipment.push(spec);
        made.push(spec);
      }
    }
    // ── ② 이번 명령에서 세운 엘보의 양쪽 접합면에 배관 끝을 0mm로 앉힌다 ──
    const els = (equips || []).concat(made)
      .filter((e) => e && (e.type === 'elbow' || e.type === 'elbow45'));
    if (!els.length) return;
    const ends = pipeEnds();
    // ── v1.0.21 — 엘보가 **다른 부속을 밟고 넘어가지** 않게 한다 ──────────────
    //  레듀샤·니쁠·밸브·플랜지 같은 부속 뒤에 엘보를 붙이면, 엘보 면 너머에 있는
    //  **배관 끝**을 엘보 면까지 끌어와 그 사이 부속을 통째로 덮어 버렸다.
    //  (사용자 2026-12-09: `150a 왼쪽 1000` → `150x100 레듀샤` → 조이스틱 ↑ `500`
    //   에서 레듀샤가 사라지고 150A 배관 끝이 엘보와 겹쳐 Z-파이팅 톱니가 생겼다)
    const nonElbow = this.state.equipment
      .concat((equips || []).filter((x) => x && !this.state.equipment.includes(x)))
      .filter((x) => x && x.type !== 'elbow' && x.type !== 'elbow45');
    const faceOwner = [];          // { p: 접합면 좌표, e: 그 면의 부속 }
    nonElbow.forEach((x) => {
      let fs = [];
      try { fs = equipConnectFaces(x) || []; } catch (err) { fs = []; }
      fs.forEach((g) => { if (g && g.tip) faceOwner.push({ p: g.tip, e: x }); });
    });
    const distTo = (p, q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z);
    // 이 자리에 이미 **다른 부속의 접합면**이 앉아 있는가
    const faceTaken = (p, self) => faceOwner.some((o) => o.e !== self && distTo(o.p, p) < 0.006);
    // 배관 끝(또는 엘보 면) 에서 엘보 면(또는 배관 끝) 사이에 부속 몸통이 끼어 있는가
    const partBetween = (a, b, self) => {
      const dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z;
      const L = Math.hypot(dx, dy, dz);
      if (L < 1e-6) return false;
      const u = { x: dx / L, y: dy / L, z: dz / L };
      const owners = [];
      faceOwner.forEach((o) => { if (o.e !== self && !owners.includes(o.e)) owners.push(o.e); });
      return owners.some((e2) => {
        const f2 = faceOwner.filter((o) => o.e === e2).map((o) => o.p);
        if (f2.length < 2) return false;                       // 접합면이 하나뿐인 부속은 몸통 폭을 모른다
        const ss = f2.map((p) => (p.x - a.x) * u.x + (p.y - a.y) * u.y + (p.z - a.z) * u.z)
          .sort((m, n) => m - n);
        if (ss[0] <= 0.005 || ss[1] >= L - 0.005) return false; // 두 면이 모두 사잇구간 안쪽일 때만
        // 축에서 멀리 비켜 난 부속은 그 사이를 지나가는 것이 아니다
        return f2.some((p) => {
          const t = (p.x - a.x) * u.x + (p.y - a.y) * u.y + (p.z - a.z) * u.z;
          const lx = p.x - a.x - u.x * t;
          const ly = p.y - a.y - u.y * t;
          const lz = p.z - a.z - u.z * t;
          return Math.hypot(lx, ly, lz) < 0.08;
        });
      });
    };
    els.forEach((e) => {
      const bore = BORES[e.bore] ? e.bore : '100A';
      const dims = elbowDims(e.type, bore);
      const reach = dims.face * 1.35 + 0.01;
      equipConnectFaces(e).forEach((f) => {
        let best = null;
        ends.forEach((en) => {
          const q = en.pipe.points[en.i];
          const d = Math.hypot(f.tip.x - q.x, f.tip.y - q.y, f.tip.z - q.z);
          if (d > reach) return;
          if (!best || d < best.d) best = { d, en, q };
        });
        // 이미 0.5mm 안으로 앉아 있으면 그대로 둔다 — 다른 이음의 배관을 끌어오지 않게.
        if (!best || best.d <= 0.0005) return;
        // 접합면 **바로 앞뒤**에 놓인 배관 끝만 옮긴다 — 면을 옆으로 스치는 다른 배관은 건드리지 않는다.
        const q = best.q;
        const ax = f.axis || { x: 0, y: 0, z: 0 };
        const dxq = q.x - f.tip.x;
        const dyq = q.y - f.tip.y;
        const dzq = q.z - f.tip.z;
        const along = dxq * ax.x + dyq * ax.y + dzq * ax.z;   // 면 법선 방향(음수 = 엘보 안쪽)
        const lat = Math.hypot(dxq - along * ax.x, dyq - along * ax.y, dzq - along * ax.z);
        if (Math.abs(along) > dims.face * 1.2 + 0.005 || lat > dims.face * 0.5) return;
        const pts = best.en.pipe.points;
        const other = pts[best.en.i === 0 ? 1 : pts.length - 2];
        if (!other || Math.hypot(f.tip.x - other.x, f.tip.y - other.y, f.tip.z - other.z) < 0.02) return;
        // ── 다른 부속을 건너뛰어 앉히지 않는다 (v1.0.21) ────────────────────
        //  ① 엘보 면 자리에 이미 다른 부속의 면이 있다 ② 그 부속이 배관 끝과 엘보 면 사이에
        //  끼어 있다 — 둘 중 하나면 배관 끝을 옮기지 않는다(사이에 낀 부속을 덮어 버린다).
        if (faceTaken(f.tip, e)) return;
        if (partBetween(q, f.tip, e)) return;
        pts[best.en.i] = { x: r3(f.tip.x), y: Math.max(0, r3(f.tip.y)), z: r3(f.tip.z) };
      });
    });
  }

  // ── 모바일 보기 바: '등각 ▲' 1개로 접혀 있다가, 누르면 위로 펼쳐진다 ────────
  // 넓은 화면(>860px)은 기존 상단 가로 보기 바 그대로 — 접힘 규칙은 모바일 CSS에만 있다.
  isMobileLayout() {
    return window.innerWidth <= 860;
  }

  setViewbar(open) {
    const bar = $('#viewbar');
    this.viewbarOpen = !!open;
    if (!bar) return;
    bar.classList.toggle('open', this.viewbarOpen);
    const iso = bar.querySelector('[data-view="iso"]');
    if (iso) {
      if (this.isMobileLayout()) iso.setAttribute('aria-expanded', this.viewbarOpen ? 'true' : 'false');
      else iso.removeAttribute('aria-expanded');
    }
    // 펼친 보기 바는 작은 창처럼 다룬다 — 휴대폰 뒤로가기로 페이지를 나가지 않고 먼저 접힌다.
    if (this.viewbarOpen) this.syncOverlayEntry();
    else this.releaseOverlayEntry();
  }

  // 접힌 보기 바의 [등각]을 누르면 뷰 전환 대신 펼치기만 한다. true를 돌려주면 클릭을 소비한 것.
  viewbarTap(btn) {
    const bar = $('#viewbar');
    if (!bar || !btn || !this.isMobileLayout()) return false;
    if (bar.classList.contains('open')) return false;   // 펼쳐진 상태의 등각 = 등각 뷰 + 접힘
    if (btn.dataset.view !== 'iso') return false;
    this.setViewbar(true);
    return true;
  }

  // ── 콤팩트 방향 조이스틱 (3×2 D패드) ─────────────────────────
  // 방향을 고르면 그 방향이 강조되고, 명령창에 길이(mm)만 치고 [실행]하면 그 방향으로 그려진다.
  setPadOpen(on) {
    this.padOpen = !!on;
    const el = $('#dirPad');
    if (el) el.hidden = !this.padOpen;
    const btn = $('#cmdPad');
    if (btn) {
      btn.classList.toggle('active', this.padOpen);
      btn.setAttribute('aria-expanded', this.padOpen ? 'true' : 'false');
    }
  }

  updatePadInfo() {
    const el = $('#padInfo');
    if (el) {
      const c = this.cmdCursor;
      const mat = (MATERIALS[this.cmdMaterial] || MATERIALS.carbon).label;
      const conn = (CONN_MODES[this.cmdConn] || CONN_MODES.none).label;
      el.textContent = `${this.cmdBore} · ${conn} · ${mat} · ${fmt(c.x)}, ${fmt(c.y)}, ${fmt(c.z)}m`;
    }
    this.highlightPad();
  }

  // 관경 바꾸기 — 노즐에서 이어 그릴 때·관경 이어받기에서 쓴다.
  // (조이스틱 정보 줄과 배관 탭 관경 선택란을 같이 맞춘다)
  setCmdBore(bore, quiet) {
    if (!BORES[bore]) return;
    this.cmdBore = bore;
    const sel = $('#newBore');
    if (sel) sel.value = bore;
    this.updatePadInfo();
    this.updateKbDirBar();
    if (!quiet) this.toast(`관경 ${bore} (${BORES[bore].mm}mm)`);
  }

  // 연결 방식 순환 — 선택안함(기본) → 플랜지 → 단조 → 선택안함.
  setCmdConn(mode, quiet) {
    this.cmdConn = connOf({ conn: mode });
    this.updatePadInfo();
    if (!quiet) {
      const msg = {
        none: '선택안함 — 배관 끝에 플랜지를 그리지 않습니다. 플랜지가 필요하면 `플랜지` 부속을 직접 놓으세요.',
        forged: '단조형 — 이후 배관·부속을 플랜지 없이 소켓 보스로 그립니다. (단조 볼밸브 · 소켓 엘보)',
        flange: '플랜지형 — 이후 배관 끝에 플랜지 원판을 그립니다.',
      };
      this.toast(msg[this.cmdConn] || msg.none);
    }
  }

  // 📐 피팅값 자동계산 — ON이면 입력한 길이에서 엘보·티·레듀샤 값(face)을 빼고
  // 실제 직관을 그린다(중심선 기준). OFF면 엘보 출구에서부터 입력 길이 그대로.
  setFitAuto(on, quiet) {
    this.fitAuto = !!on;
    try { localStorage.setItem('smilePiping3D.fitAuto', this.fitAuto ? 'on' : 'off'); } catch (e) { /* ignore */ }
    this.applyFitAuto();
    if (!quiet) {
      this.toast(this.fitAuto
        ? '📐 피팅값 자동계산 켜짐 — 500을 넣으면 엘보값을 빼고 직관을 그립니다(중심선 기준)'
        : '📐 피팅값 자동계산 꺼짐 — 500을 넣으면 직관 500mm를 그대로 그립니다');
    }
  }

  applyFitAuto() {
    const on = !!this.fitAuto;
    const btn = $('#btnFitAuto');
    if (btn) {
      btn.dataset.fit = on ? 'on' : 'off';
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.textContent = `📐 피팅값 자동계산 · ${on ? 'ON' : 'OFF'}`;
    }
    const sw = $('#fitAutoSwitch');
    if (sw && sw.checked !== on) sw.checked = on;
  }

  // ── 📐 45° 오프셋 계산 (v84) ─────────────────────────────────
  // 배관을 수직으로 H만큼 올리거나 내릴 때, 두 45° 엘보 사이의 대각선 길이와 직관 절단 길이.
  //  · 빗변(중심선) = H × √2  — 꼭짓점과 꼭짓점 사이
  //  · 직관 절단 = 빗변 − 2 × 45° 엘보값(B)  — 양 끝 엘보가 먹는 몫
  //  · 100A·오프셋 500mm → 빗변 707.1mm · 엘보 63.5×2 = 127mm → 절단 580.1mm
  offset45Info(offsetMm) {
    const bore = BORES[this.cmdBore] ? this.cmdBore : '100A';
    const H = Math.max(1, Number(offsetMm) || 0) / 1000;
    const hyp = H * Math.SQRT2;
    const B = elbowDims('elbow45', bore).face;
    return { bore, H, hyp, B, cut: hyp - 2 * B };
  }

  // 계산 결과 문구 — 패널(또는 토스트)에 그대로 쓴다
  offset45Text(offsetMm) {
    const i = this.offset45Info(offsetMm);
    const mm = (v) => (Math.round(v * 1000 * 10) / 10).toLocaleString();
    return `빗변(중심선) ${mm(i.hyp)}mm · 45° 엘보 ${mm(i.B)}×2 = ${mm(i.B * 2)}mm`
      + ` → 직관 절단 ${mm(i.cut)}mm (${i.bore})`;
  }

  // 45° 오프셋을 그린다 — 대각선은 빗변 길이(중심선)로 그리고, 이어지는 직관 L이 있으면
  // 두 번째 45° 엘보까지 함께 세운다(두 번째 엘보가 대각선 끝을 B만큼 당겨 자른다).
  drawOffset45(offsetMm, runMm) {
    const i = this.offset45Info(offsetMm);
    const h = this.heading();
    const ops = [{ op: 'offset45', axis: h.axis, sign: h.sign, meters: i.hyp, offset: i.H }];
    const run = Number(runMm) || 0;
    if (run > 0) ops.push({ op: 'seg', axis: h.axis, sign: h.sign, meters: run / 1000 });
    const res = this.execOps(ops, { source: 'cmd' });
    this.toast(`📐 45° 오프셋 ${Math.round(i.H * 1000)}mm — ${this.offset45Text(offsetMm)}`
      + (run > 0 ? '' : ' · 이어서 직관을 그리면 두 번째 45° 엘보가 붙습니다'));
    return res;
  }

  // 45° 오프셋 계산기 — 배관 탭에서 오프셋(mm)을 넣으면 빗변·절단 길이를 바로 보여 준다.
  setupOffset45() {
    const H = $('#off45H');
    const L = $('#off45L');
    const out = $('#off45Out');
    const btn = $('#off45Draw');
    if (!btn) return;
    const refresh = () => {
      const mm = Number(H && H.value) || 0;
      if (out) out.textContent = mm > 0 ? this.offset45Text(mm) : '오프셋(mm)을 넣으면 빗변·절단 길이를 계산합니다';
    };
    if (H) H.addEventListener('input', refresh);
    btn.addEventListener('click', () => {
      const mm = Number(H && H.value) || 0;
      if (!(mm > 0)) { this.toast('오프셋(mm)을 먼저 넣어 주세요.', { type: 'err' }); return; }
      const i = this.offset45Info(mm);
      if (i.cut < 0.005) {
        this.toast(`오프셋 ${mm}mm는 ${i.bore} 45° 엘보 2개(${Math.round(i.B * 2000)}mm)보다 짧아 그릴 수 없습니다.`, { type: 'err' });
        return;
      }
      const run = Number(L && L.value) || 0;
      this.drawOffset45(mm, run);
    });
    refresh();
  }

  // ── 🧮 오프셋 계산기 (v157) ──────────────────────────────────
  // 45° 엘보 절단길이 · 각도 구하기. 모달(#offsetCalcRoot)은 offset-calc.js 가 만든다.
  setupOffsetCalc() {
    this.offsetCalc = new OffsetCalc({ app: this });
    this.offsetCalc.setup();
  }

  // [내 시점 기준] ↔ [도면 축 기준]
  setDirFrame(mode, quiet) {
    this.dirFrame = mode === 'plan' ? 'plan' : 'me';
    try { localStorage.setItem('smilePiping3D.dirFrame', this.dirFrame); } catch (e) { /* ignore */ }
    this.highlightPad();
    if (!quiet) {
      this.toast(this.dirFrame === 'me'
        ? '내 시점 기준 — 지금 보는 화면의 좌·우·앞·뒤로 나갑니다.'
        : '도면 축 기준 — 도면의 X·Z 축(고정)으로 나갑니다.');
    }
  }

  highlightPad() {
    const sel = this.pending;
    const on = (axis, sign) => {
      if (!sel) return false;
      const ax = sel.axis;
      // 45° 경사에서 위/아래만 고른 경우(수평 방향은 지금 그리는 방향)는 ↑·↓ 를 켠다.
      if (sel.op === 'diag' && sel.axis == null) return axis === 'y' && sign === (sel.vert < 0 ? -1 : 1);
      return ax === axis && (sel.sign < 0 ? -1 : 1) === sign;
    };
    // 방향 버튼은 늘 ←·→·앞·뒤 그대로 (v94 — 45°에서 대각 화살표로 바꾸지 않는다).
    const TITLES = { 'x:-1': '왼쪽', 'x:1': '오른쪽', 'z:1': '앞', 'z:-1': '뒤' };
    $$('#dirPad [data-dir]').forEach((b) => {
      const [axis, s] = b.dataset.dir.split(':');
      if (TITLES[b.dataset.dir]) b.title = TITLES[b.dataset.dir];
      b.classList.toggle('active', on(axis, Number(s)));
    });
    const d45 = $('#pad45');
    if (d45) {
      d45.classList.toggle('active', !!this.diag45);
      d45.setAttribute('aria-pressed', this.diag45 ? 'true' : 'false');
      d45.title = this.diag45
        ? '45° 경사 모드 켜짐 — 방향 버튼이 45° 위 경사로 그립니다 (다시 누르면 90°)'
        : '45° 경사 모드 — 방향 버튼이 45° 위 경사로 그립니다';
    }
    this.updateKbDirBar();
    const fr = $('#btnFrame');
    if (fr) {
      fr.textContent = this.dirFrame === 'me' ? '내 시점 기준' : '도면 축 기준';
      fr.dataset.frame = this.dirFrame;
      fr.setAttribute('aria-pressed', this.dirFrame === 'me' ? 'true' : 'false');
    }
    const cn = $('#btnConn');
    if (cn) {
      const c = connOf({ conn: this.cmdConn });
      cn.textContent = `연결 · ${(CONN_MODES[c] || CONN_MODES.none).label}`;
      cn.dataset.conn = c;
      cn.setAttribute('aria-pressed', c !== 'none' ? 'true' : 'false');
    }
  }

  // 방향 버튼 하나 — 처음 누르면 선택(강조), 같은 방향을 한 번 더 누르면 바로 그린다.
  tapDir(axis, sign) {
    const sel = this.dirPending(axis, sign);
    const same = this.pending && JSON.stringify(this.pending) === JSON.stringify(sel);
    if (same) { this.padDraw(sel, this.padLen / 1000); return; }
    this.pending = sel;
    this.highlightPad();
    this.toast(this.pendingToast(sel, axis, sign));
  }

  // 지금 모드(90° / 45° 위·아래·수평)에 맞는 pending을 만든다 (v85).
  //  · 45° OFF            → 90° 직각 {op:'seg'}
  //  · 45° ON · 위/아래   → {op:'diag', vert:±1}  (수평 방향으로 오르내리는 경사관)
  //  · 45° ON · 수평     → {op:'diagxz'}           (높이 그대로 바닥면 45° 대각선)
  //  · ↑·↓ 는 45° 모드에서 지금 그리는 수평 방향으로 오르내리는 경사가 된다.
  dirPending(axis, sign) {
    const s = sign < 0 ? -1 : 1;
    if (!this.diag45) return { op: 'seg', axis, sign: s };
    if (axis === 'y') return { op: 'diag', axis: null, sign: 1, vert: s, angle: 45 };
    if (this.diagMode === 'xz') return { op: 'diagxz', axis, sign: s };
    return { op: 'diag', axis, sign: s, vert: this.diagMode === 'down' ? -1 : 1, angle: 45 };
  }

  // pending → 누른 버튼(패드 좌표의 축·부호). 모드를 바꿀 때 방향을 잃지 않게 되돌린다.
  pendingKey(p) {
    if (!p) return null;
    if (p.op === 'diag' && p.axis == null) return { axis: 'y', sign: p.vert < 0 ? -1 : 1 };
    if (!p.axis) return { axis: 'x', sign: 1 };
    return { axis: p.axis, sign: p.sign < 0 ? -1 : 1 };
  }

  pendingToast(sel, axis, sign) {
    const s = sign < 0 ? -1 : 1;
    const name = { x: s > 0 ? '우' : '좌', y: s > 0 ? '위' : '아래', z: s > 0 ? '앞' : '뒤' }[axis];
    if (sel.op === 'diagxz') {
      const tag = { 'x:1': '오른쪽+앞', 'x:-1': '왼쪽+뒤', 'z:1': '앞+왼쪽', 'z:-1': '뒤+오른쪽' }[`${axis}:${s}`] || name;
      return `45° 수평 ${tag} 선택 — 높이 그대로 바닥면 대각선으로 그립니다.`;
    }
    if (sel.op === 'diag') {
      const up = (sel.vert < 0) ? '아래' : '위';
      return sel.axis == null
        ? `45° ${up} 선택 — 지금 그리는 수평 방향으로 45° ${up === '위' ? '오르' : '내려'}갑니다.`
        : `45° ${name} · ${up} 선택 — 길이(mm)는 경사관 길이입니다.`;
    }
    return `${name} 선택 — 명령창에 1000처럼 길이만 넣고 실행하세요.`;
  }

  // 45° 모드 켜기/끄기 — 골라 둔 방향을 **즉시** 새 모드로 바꾼다 (v85).
  //  예전에는 45°를 끄어도 pending이 'diag'로 남아, 일반 → 버튼이 켜져 보이는데
  //  실제로는 대각선이 그려졌다 — "45도 껐는데 지 맘대로 그려 버리네"(2026-11-28).
  setDiag45(on, quiet) {
    const next = !!on;
    if (next === this.diag45) { this.highlightPad(); return; }
    this.diag45 = next;
    const k = this.pendingKey(this.pending);
    if (k) this.pending = this.dirPending(k.axis, k.sign);
    this.highlightPad();
    this.updateHandBadge();
    if (quiet) return;
    this.toast(next
      ? (this.handMode
        ? '45° 모드 — 손으로 끌면 45° 대각선으로도 그려집니다.'
        : '45° 경사 모드 — 위·아래·수평 중 하나를 고르고 방향을 누르세요.')
      : '90° 직각 모드로 돌아왔습니다 — 이제 대각선으로 그리지 않습니다.');
  }

  // 45° 경사 종류 — 위 45° / 아래 45° / 수평 45° (v85)
  setDiagMode(mode) {
    // v94 — 조이스틱은 '45°' 토글 하나뿐이라 위 45°만 쓴다. (명령창 `45도 아래 …`는 그대로)
    const m = (mode === 'down' || mode === 'xz') ? mode : 'up';
    const changed = m !== this.diagMode || !this.diag45;
    this.diagMode = m;
    this.diag45 = true;                        // 경사를 고르면 45° 모드도 같이 켜진다
    const k = this.pendingKey(this.pending);
    if (k) this.pending = this.dirPending(k.axis, k.sign);
    this.highlightPad();
    this.updateHandBadge();
    if (!changed) return;
    this.toast(m === 'up' ? '45° 위 — 고른 방향으로 45° 오릅니다.'
      : m === 'down' ? '45° 아래 — 고른 방향으로 45° 내려갑니다.'
        : '45° 수평 — 높이 그대로 바닥면 대각선으로 그립니다.');
  }

  // 수평 45° — 누른 방향에서 '앞'(화면 안쪽)으로 45° 꺾인 바닥면 대각선 (v85).
  //  → = 오른쪽+앞 · ← = 왼쪽+뒤 · 앞 = 앞+왼쪽 · 뒤 = 뒤+오른쪽 — 네 방향이 서로 겹치지 않는다.
  horizDiagVec(axis, sign) {
    const s = sign < 0 ? -1 : 1;
    const c = Math.SQRT1_2;
    let R = { x: 1, y: 0, z: 0 };
    let F = { x: 0, y: 0, z: 1 };
    if (this.dirFrame === 'me') {
      const b = this.viewBasis();
      const vec = (t) => (t.axis === 'x' ? { x: t.sign, y: 0, z: 0 } : { x: 0, y: 0, z: t.sign });
      R = vec(b.right);
      F = vec(b.fwd);
    }
    const ux = axis === 'x' ? 1 : -1;          // x축은 오른쪽+앞 · z축은 앞+왼쪽
    const v = { x: (R.x * ux + F.x) * c * s, y: 0, z: (R.z * ux + F.z) * c * s };
    return { x: r3(v.x), y: 0, z: r3(v.z) };
  }

  // 45° 경사 방향을 **직전 배관 진행 방향 기준 '바깥 45°'** 로 맞춘다 (v94).
  //  · into = 배관 몸통 쪽(직전 진행의 반대) · 고른 방향 w 의 into 수직 성분으로 꺾는 쪽을 정하고
  //    나가는 방향 = √½(w − into) — 언제나 into 와 135°다(45° 엘보 다리와 정확히 같은 방향).
  //  · 이렇게 하면 ① 엘보 출구 면의 법선 = 새 배관 방향 ② 배관이 옆으로 비틀리거나
  //    엘보를 파고들지 않는다. 고른 방향이 진행 축과 나란하면 진행 축에 수직인 쪽으로 꺾는다.
  outward45(prev, want) {
    if (!prev || !want) return null;
    const pl = Math.hypot(prev.x, prev.y, prev.z);
    if (pl < 1e-6) return null;
    const wl0 = Math.hypot(want.x, want.y, want.z);
    if (wl0 < 1e-6) return null;
    // 이미 같은 방향이면 꺾지 않는다 (v118) — 45° 엘보 출구(√½,√½,0)에서 45° + ↑를 누르면
    // 두 벡터가 같아져 into = −prev 와 want 가 정반대가 되고, w 길이가 0 이 되어 폴백이
    // 엘보를 한 번 더 꺾었다(사용자 `44055`·`44078` "45도 엘보를 썼으면 그 방향으로
    // 배관이 그려져야지"). 내적 0.96(사잇각 약 16°) 이상이면 그 방향 그대로 직진한다.
    const pn = { x: prev.x / pl, y: prev.y / pl, z: prev.z / pl };
    const wn = { x: want.x / wl0, y: want.y / wl0, z: want.z / wl0 };
    if (pn.x * wn.x + pn.y * wn.y + pn.z * wn.z > 0.96) {
      return { x: r3(wn.x), y: r3(wn.y), z: r3(wn.z) };
    }
    const into = { x: -pn.x, y: -pn.y, z: -pn.z };
    const dot = want.x * into.x + want.y * into.y + want.z * into.z;
    let w = { x: want.x - dot * into.x, y: want.y - dot * into.y, z: want.z - dot * into.z };
    let wl = Math.hypot(w.x, w.y, w.z);
    if (wl < 1e-3) {
      const t = this.turnDirFor(prev);
      const dt = t.x * into.x + t.y * into.y + t.z * into.z;
      w = { x: t.x - dt * into.x, y: t.y - dt * into.y, z: t.z - dt * into.z };
      wl = Math.hypot(w.x, w.y, w.z);
      if (wl < 1e-6) return null;
    }
    const c = Math.SQRT1_2;
    const u = { x: w.x / wl, y: w.y / wl, z: w.z / wl };
    return {
      x: r3(c * (u.x - into.x)),
      y: r3(c * (u.y - into.y)),
      z: r3(c * (u.z - into.z)),
    };
  }

  padDraw(sel, meters) {
    if (!sel) return null;
    const m = Math.max(0.005, Number(meters) || (this.padLen / 1000));
    this.padLen = Math.round(m * 1000);
    // 45° 껏는데 diag·diagxz가 남아 있으면 90° 직각으로 꺾는다 — 어떤 경우에도 대각선을 그리지 않는다.
    const kind = (sel.op === 'diag' || sel.op === 'diagxz') && !this.diag45 ? 'seg' : sel.op;
    // 바닥(0m)보다 아래로 내려가는 '45° 아래'는 그리지 않고 알려 준다 — 그리면 바닥에 눌려 각도가 깨진다.
    if (kind === 'diag' && (sel.vert || 1) < 0
      && this.cmdCursor.y - Math.SQRT1_2 * m < -1e-6) {
      this.toast('바닥(0m)보다 아래로는 내려갈 수 없습니다 — 커서를 위로 띄우거나 45° 위·수평을 쓰세요.', { type: 'err' });
      return null;
    }
    let op;
    if (kind === 'diag') {
      op = { op: 'diag', axis: sel.axis, sign: sel.sign, vert: sel.vert || 1, angle: sel.angle || 45, meters: m, pad: true };
    } else if (kind === 'diagxz') {
      op = { op: 'seg', world: true, dir: this.horizDiagVec(sel.axis, sel.sign), meters: m };
    } else {
      op = { op: 'seg', axis: sel.axis, sign: sel.sign, meters: m };
    }
    const res = this.execOps([op], { source: 'pad' });
    this.updatePadInfo();
    return res;
  }

  // ── 조이스틱 위치 이동(드래그) ──────────────────────────────
  // 상단 헤더(내 시점 · 연결)나 정보 줄을 끌면 화면 안 원하는 곳으로 옮겨진다.
  // 화면 밖으로는 나가지 않고, 그냥 톡 누르면(4px 미만) 원래 버튼 클릭으로 동작한다.
  // v133 — 위치는 **아래쪽 여백(bottom)** 기준으로 잡는다. 폴드를 접었다 펴 화면 높이가 바뀌어도
  //  패드가 항상 화면 아래쪽에 붙어 제자리에 있게(전에는 top 좌표로 저장해 위/가운데에 붕 떴다 — `47099`).
  padPosClamp(left, bottom) {
    const pad = $('#dirPad');
    if (!pad) return { left: 0, bottom: 0 };
    const host = pad.parentElement;
    const hr = host.getBoundingClientRect();
    const pr = pad.getBoundingClientRect();
    const m = 4;
    const maxL = Math.max(m, hr.width - pr.width - m);
    const maxB = Math.max(m, hr.height - pr.height - m);
    const l = Math.min(Math.max(left, m), maxL);
    // 명령창·보기 바가 있는 아래 띠 위로만 놓는다 — 조이스틱을 끌어도 이들은 가릴 수 없다.
    // bottom(host 아래에서 pad 아래까지) >= host height - bar top + barGap 이면 pad 가 바 위에 있다.
    const barGap = 4;
    let minB = m;
    ['#cmdForm', '#viewbar'].forEach((sel) => {
      const b = $(sel);
      if (!b || b.hidden) return;
      const br = b.getBoundingClientRect();
      if (!br.width || !br.height) return;
      const bx = br.left - hr.left;
      const by = br.top - hr.top;
      if (by < hr.height / 2) return;   // 위쪽(상단 바)에 있는 것은 아래 띠 장애물이 아니다
      const hOverlap = l < bx + br.width && l + pr.width > bx;
      if (hOverlap) minB = Math.max(minB, hr.height - by + barGap);
    });
    const bt = Math.min(Math.max(bottom, minB), maxB);
    return { left: l, bottom: bt };
  }

  // 모바일(≤860px)과 넓은 화면은 하단 기본 자리가 달라서 위치를 따로 기억한다.
  // v133 — bottom 기준 새 형식({ left, bottom })만 신뢰한다. v132까지 쓰던 키(`smilePiping3D.padPos` ·
  //  `.padPos.wide`)에는 위쪽으로 붕 뜬 `{ left, top }` 좌표가 이미 들어 있으므로 "새 키(.v2)"로 옮기고,
  //  구키 및 bottom 없는 구버전 저장값은 무시한다(사용자 `47215` — 폴드 접은 화면에서도 패드가 위로 붕 떰).
  padPosKeys() {
    return ['smilePiping3D.padPos.v2', 'smilePiping3D.padPos.wide.v2'];
  }
  padPosKey() {
    return window.innerWidth <= 860 ? 'smilePiping3D.padPos.v2' : 'smilePiping3D.padPos.wide.v2';
  }

  // left/bottom 은 #viewport 기준 px. save=true 면 다음에 열 때도 같은 자리에 둔다.
  setPadPos(left, bottom, save) {
    const pad = $('#dirPad');
    if (!pad) return;
    const p = this.padPosClamp(left, bottom);
    pad.style.left = Math.round(p.left) + 'px';
    pad.style.bottom = Math.round(p.bottom) + 'px';
    pad.style.top = 'auto';
    pad.style.right = 'auto';
    if (save) {
      try {
        localStorage.setItem(this.padPosKey(), JSON.stringify({ left: Math.round(p.left), bottom: Math.round(p.bottom) }));
      } catch (e) { /* ignore */ }
    }
  }

  restorePadPos() {
    // 구버전 키에 남은 {left, top} 저장값은 버린다 — 무시하고 CSS 기본(아래쪽) 자리로 돌아간다.
    try { ['smilePiping3D.padPos', 'smilePiping3D.padPos.wide'].forEach((k) => localStorage.removeItem(k)); } catch (e) { /* ignore */ }
    let pos = null;
    try { pos = JSON.parse(localStorage.getItem(this.padPosKey()) || 'null'); } catch (e) { pos = null; }
    if (!pos || !isFinite(pos.left) || pos.bottom == null || !isFinite(Number(pos.bottom))) return;
    // 레이아웃(모바일/데스크톱)이 잡힌 뒤에 적용하고, 화면 밖 좌표는 clamp 한다
    requestAnimationFrame(() => {
      const pad = $('#dirPad');
      if (!pad) return;
      this.setPadPos(Number(pos.left), Number(pos.bottom), false);
    });
  }

  resetPadPos(quiet) {
    const pad = $('#dirPad');
    if (pad) {
      pad.style.left = '';
      pad.style.top = '';
      pad.style.right = '';
      pad.style.bottom = '';
    }
    try { this.padPosKeys().forEach((k) => localStorage.removeItem(k)); } catch (e) { /* ignore */ }
    if (!quiet) this.toast('조이스틱을 기본 위치(왼쪽 아래)로 되돌렸습니다.');
  }

  bindPadDrag() {
    const pad = $('#dirPad');
    if (!pad) return;
    const head = $('#padHead');
    const infoRow = $('#padInfoRow');
    const handles = [head, infoRow].filter(Boolean);
    if (!handles.length) return;
    let drag = null;
    let suppressClick = false;

    const start = (e, handle) => {
      if (e.button != null && e.button !== 0) return;
      if (e.target && e.target.closest && e.target.closest('#padReset')) return; // 리셋 버튼은 그냥 클릭
      // 머리 줄의 '내 시점 기준'·'연결' 버튼은 끌기가 아니라 클릭으로 동작해야 한다.
      // (포인터 캡처가 걸리면 mouseup·click이 머리로 바뀌어 버튼이 먹통이 됨)
      if (e.target && e.target.closest && e.target.closest('#btnFrame, #btnConn, #btnFitAuto')) return;
      const r = pad.getBoundingClientRect();
      drag = { id: e.pointerId, x: e.clientX, y: e.clientY, left: r.left, top: r.top, moved: false, handle };
      try { handle.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
    };

    const move = (e) => {
      if (!drag || e.pointerId !== drag.id) return;
      const dx = e.clientX - drag.x;
      const dy = e.clientY - drag.y;
      if (!drag.moved) {
        if (Math.hypot(dx, dy) < 4) return;      // 손가락이 살짝 흔들린 것은 클릭으로 본다
        drag.moved = true;
        pad.classList.add('dragging');
      }
      e.preventDefault();
      const host = pad.parentElement.getBoundingClientRect();
      const pr = pad.getBoundingClientRect();
      const top = drag.top + dy - host.top;
      this.setPadPos(drag.left + dx - host.left, host.height - top - pr.height, false);
    };

    const end = (e) => {
      if (!drag || e.pointerId !== drag.id) return;
      const moved = drag.moved;
      const handle = drag.handle;
      drag = null;
      try { handle.releasePointerCapture(e.pointerId); } catch (err) { /* ignore */ }
      pad.classList.remove('dragging');
      if (!moved) return;
      // 드래그가 끝난 뒤 따라오는 click 은 버튼 동작으로 넘기지 않는다
      suppressClick = true;
      setTimeout(() => { suppressClick = false; }, 400);
      const p = this.padPosClamp(parseFloat(pad.style.left) || 0, parseFloat(pad.style.bottom) || 0);
      this.setPadPos(p.left, p.bottom, true);
      if (!this.padHintShown) {
        this.padHintShown = true;
        this.toast('조이스틱 위치를 옮겼습니다 · ⟲ 을 누르면 기본 위치로 돌아갑니다.');
      }
    };

    handles.forEach((h) => {
      h.addEventListener('pointerdown', (e) => start(e, h));
      h.addEventListener('pointermove', move);
      h.addEventListener('pointerup', end);
      h.addEventListener('pointercancel', end);
    });

    // 드래그 직후의 click 한 번만 막는다 (버튼이 눌린 것으로 처리되지 않게)
    pad.addEventListener('click', (e) => {
      if (!suppressClick) return;
      e.stopPropagation();
      e.preventDefault();
    }, true);

    const reset = $('#padReset');
    if (reset) reset.addEventListener('click', (e) => { e.stopPropagation(); this.resetPadPos(); });

    // 화면을 돌리거나 창 크기(폴드 접음·펼침)가 바뀌어도 조이스틱이 화면 밖에 남지 않게.
    //  bottom 기준이라 화면 높이가 바뀌어도 아래쪽에 그대로 붙어 있다.
    window.addEventListener('resize', () => {
      if (!pad.style.left) return;
      const p = this.padPosClamp(parseFloat(pad.style.left) || 0, parseFloat(pad.style.bottom) || 0);
      this.setPadPos(p.left, p.bottom, false);
    });

    this.restorePadPos();
  }

  bindPad() {
    const pad = $('#dirPad');
    if (!pad) return;
    $('#cmdPad').addEventListener('click', () => this.setPadOpen(!this.padOpen));
    $('#btnFrame').addEventListener('click', () => this.setDirFrame(this.dirFrame === 'me' ? 'plan' : 'me'));
    $('#btnConn').addEventListener('click', () => {
      const next = { none: 'flange', flange: 'forged', forged: 'none' };
      this.setCmdConn(next[connOf({ conn: this.cmdConn })] || 'none');
    });
    const fitBtn = $('#btnFitAuto');
    if (fitBtn) fitBtn.addEventListener('click', () => this.setFitAuto(!this.fitAuto));
    $('#pad45').addEventListener('click', () => {
      // 켤 때는 늘 '위 45°' — 예전의 위/아래/수평 서브 바를 없애 방향 버튼만으로 그린다(v94).
      if (!this.diag45) this.diagMode = 'up';
      this.setDiag45(!this.diag45);
    });
    $('#padUndo').addEventListener('click', () => this.undo());
    $$('#dirPad [data-dir]').forEach((b) => {
      const [axis, s] = b.dataset.dir.split(':');
      b.addEventListener('click', () => this.tapDir(axis, Number(s)));
    });
    this.bindPadDrag();
  }

  // ── 🎤 음성 명령 (Web Speech API) ─────────────────────────
  setupVoice() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    this.speechSupported = !!SR;
    if (!SR) return;
    try {
      const rec = new SR();
      rec.lang = 'ko-KR';
      rec.interimResults = true;
      rec.continuous = false;
      rec.maxAlternatives = 1;
      rec.onstart = () => { this.listening = true; this.updateMicUi(); };
      rec.onend = () => { this.listening = false; this.updateMicUi(); };
      rec.onerror = (ev) => {
        this.listening = false;
        this.updateMicUi();
        const code = (ev && ev.error) || '';
        if (code === 'not-allowed' || code === 'service-not-allowed') {
          this.toast('마이크 권한이 필요합니다. 주소창 자물쇠 → 마이크를 허용한 뒤 다시 눌러 주세요.', { type: 'err' });
        } else if (code === 'no-speech') {
          this.toast('소리가 들리지 않았습니다. 버튼을 누르고 다시 말해 주세요.');
        } else if (code === 'audio-capture') {
          this.toast('마이크를 찾지 못했습니다. 마이크가 연결돼 있는지 확인해 주세요.', { type: 'err' });
        } else if (code === 'network') {
          this.toast('음성 인식 서버에 연결하지 못했습니다. 잠시 뒤 다시 시도해 주세요.', { type: 'err' });
        } else if (code !== 'aborted') {
          this.toast(`음성 인식이 중단되었습니다 (${code}).`, { type: 'err' });
        }
      };
      rec.onresult = (ev) => {
        let text = '';
        for (let i = ev.resultIndex; i < ev.results.length; i += 1) {
          text += ev.results[i][0].transcript || '';
        }
        const t = String(text).trim();
        if (!t) return;
        const input = $('#cmdInput');
        if (input) input.value = t;
        const last = ev.results[ev.results.length - 1];
        if (last && last.isFinal) {
          try { rec.stop(); } catch (e) { /* ignore */ }
          this.listening = false;
          this.updateMicUi();
          if (input) input.value = '';
          this.runCommandLine(t);
        }
      };
      this.recognition = rec;
    } catch (e) {
      this.speechSupported = false;
      this.recognition = null;
    }
  }

  updateMicUi() {
    const btn = $('#cmdMic');
    if (!btn) return;
    btn.classList.toggle('listening', !!this.listening);
    btn.setAttribute('aria-pressed', this.listening ? 'true' : 'false');
    btn.title = this.listening ? '듣는 중… 다시 누르면 멈춥니다' : '말로 명령 (예: 50에이 오른쪽 1000)';
  }

  toggleVoice() {
    if (!this.speechSupported || !this.recognition) {
      this.toast('이 브라우저는 음성 인식을 지원하지 않습니다. Chrome 최신 버전에서 사용해 주세요.', { type: 'err' });
      return;
    }
    if (this.listening) {
      try { this.recognition.stop(); } catch (e) { /* ignore */ }
      return;
    }
    if (this.drawMode) this.setDrawMode(false);
    try {
      $('#cmdInput').value = '';
      this.recognition.start();
    } catch (e) {
      this.listening = false;
      this.updateMicUi();
      this.toast('음성 인식을 시작하지 못했습니다. 잠시 뒤 다시 눌러 주세요.', { type: 'err' });
    }
  }

  openCmdHelp() {
    this.openModal({
      title: '한 줄 배관 명령 · mm 단위',
      body: CMD_HELP,
      actions: [{ label: '확인', cls: 'accent' }],
    });
  }

  // ── 카메라 ─────────────────────────────────────────────
  frameFor(name) {
    const box = new THREE.Box3();
    if (this.root) {
      // v121 — 집중 보기 중에는 보이는 부분만 기준으로 맞춤한다.
      try {
        this.root.updateMatrixWorld(true);
        this.root.children.forEach((ch) => {
          if (ch.visible === false) return;
          const b = this.visibleBox(ch);
          if (!b.isEmpty()) box.union(b);
        });
      } catch (e) { /* ignore */ }
    }
    if (box.isEmpty()) box.set(new THREE.Vector3(-7, 0, -6), new THREE.Vector3(7, 4, 4));
    const center = box.getCenter(new THREE.Vector3());
    const dir = name === 'top'
      ? new THREE.Vector3(0, 1, 0.0016).normalize()
      : name === 'front'
        ? new THREE.Vector3(0, 0.18, 1).normalize()
        : new THREE.Vector3(0.92, 0.62, 0.95).normalize();
    const target = name === 'top'
      ? new THREE.Vector3(center.x, 0, center.z)
      : new THREE.Vector3(center.x, Math.max(0.6, center.y * 0.7), center.z);

    const corners = [];
    for (let i = 0; i < 8; i += 1) {
      corners.push(new THREE.Vector3(
        (i & 1) ? box.max.x : box.min.x,
        (i & 2) ? box.max.y : box.min.y,
        (i & 4) ? box.max.z : box.min.z,
      ));
    }

    const vFov = THREE.MathUtils.degToRad(this.camera.fov);
    const hFov = 2 * Math.atan(Math.tan(vFov / 2) * Math.max(0.5, this.camera.aspect));
    const fov = Math.min(vFov, hFov);
    const fillRatio = name === 'top' ? 0.74 : 0.84;
    const radius = Math.max(2, box.getSize(new THREE.Vector3()).length() / 2);
    let dist = radius / Math.sin(fov / 2);

    // 화면을 꽉 채우도록 거리 반복 보정
    const probe = new THREE.PerspectiveCamera(this.camera.fov, this.camera.aspect, 0.1, 3000);
    for (let i = 0; i < 9; i += 1) {
      probe.position.copy(target).addScaledVector(dir, dist);
      probe.lookAt(target);
      probe.updateMatrixWorld(true);
      let m = 0.0001;
      corners.forEach((c) => {
        const p = c.clone().project(probe);
        m = Math.max(m, Math.abs(p.x), Math.abs(p.y));
      });
      if (Math.abs(m - fillRatio) < 0.02) break;
      dist = Math.max(2, dist * (m / fillRatio));
    }
    return { pos: target.clone().addScaledVector(dir, dist), target };
  }

  setView(name, immediate) {
    const activeName = name === 'reset' ? 'iso' : name;
    $$('.vbtn[data-view]').forEach((b) => b.classList.toggle('active', b.dataset.view === activeName));
    const f = this.frameFor(activeName);
    if (immediate) {
      this.camera.position.copy(f.pos);
      this.controls.target.copy(f.target);
      this.controls.update();
      this.markDirty();             // v142 — 보기 전환 → 잠든 3D 루프를 깨운다
      return;
    }
    this.camAnim = {
      p0: this.camera.position.clone(), p1: f.pos,
      t0: this.controls.target.clone(), t1: f.target,
      start: performance.now(), dur: 560,
    };
    this.markDirty();
  }

  updateCamAnim() {
    // v156 — 핀치 시작 중심 이동(150ms) — 카메라 위치는 그대로, controls.target 만 옮긴다.
    if (this.pinchPivotAnim) {
      const pp = this.pinchPivotAnim;
      let k = Math.min(1, (performance.now() - pp.start) / pp.dur);
      k = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
      this.controls.target.lerpVectors(pp.t0, pp.t1, k);
      if (k >= 1) this.pinchPivotAnim = null;
    }
    if (!this.camAnim) return;
    const a = this.camAnim;
    let k = Math.min(1, (performance.now() - a.start) / a.dur);
    k = k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
    this.camera.position.lerpVectors(a.p0, a.p1, k);
    this.controls.target.lerpVectors(a.t0, a.t1, k);
    if (k >= 1) this.camAnim = null;
  }

  // ── 카메라 자동 추적 (v92) ────────────────────────────────────────────
  // 사용자(2026-12-01 `32669`·`32675`): ① 빈 그리드에 펌프를 놓으면 점처럼 작다
  //  ② 1000·500 배관을 이어 그리면 새로 그은 끝점이 화면 밖으로 잘린다.
  //  · 3D가 실제로 보이는 세로 구간을 재고(위: 튜토리얼 바, 아래: 명령창·속성 시트),
  //    그 구간의 한가운데로 대상이 오도록 **표적과 카메라를 같이** 부드럽게 옮긴다.
  //  · 보는 방향(각도)·거리는 그대로 둔다 — 사용자가 돌려 놓은 시점을 존중한다.
  visibleBand() {
    if (!this.renderer || !this.camera) return null;
    const cv = this.renderer.domElement;
    if (!cv) return null;
    const r = cv.getBoundingClientRect();
    if (!(r.width > 60) || !(r.height > 60)) return null;
    const box = (sel) => {
      const el = document.querySelector(sel);
      if (!el || el.hidden) return null;
      const st = window.getComputedStyle(el);
      if (!st || st.display === 'none' || st.visibility === 'hidden' || Number(st.opacity) === 0) return null;
      const b = el.getBoundingClientRect();
      if (!b.height || b.bottom <= r.top || b.top >= r.bottom) return null;
      return b;
    };
    let top = r.top + 6;
    let bottom = r.bottom - 6;
    // 위 — 🎓 튜토리얼 가이드 바
    const tut = box('#tutBar');
    if (tut) top = Math.max(top, Math.min(r.bottom, tut.bottom) + 8);
    const focusBar = box('#focusBar');   // v121 — 집중 보기 배너 아래로는 내려가지 않게
    if (focusBar) top = Math.max(top, Math.min(r.bottom, focusBar.bottom) + 8);
    // 아래 — 명령창 · 속성 시트 (넓은 화면의 옆 패널은 3D를 덮지 않는다)
    ['#cmdForm'].concat(window.innerWidth <= 860 ? ['#props'] : []).forEach((sel) => {
      const b = box(sel);
      if (!b) return;
      bottom = Math.min(bottom, Math.max(r.top, b.top) - 8);
    });
    if (bottom - top < 140) return { top: r.top + 6, bottom: r.bottom - 6, rect: r, narrow: true };
    return { top, bottom, rect: r, narrow: false };
  }

  // 표적 t1과 거리 dist로 카메라를 부드럽게 옮긴다 — 보는 방향은 그대로,
  // 대상은 3D가 보이는 구간의 한가운데에 온다.
  camPanTo(t1, dist, dur) {
    if (!t1 || !this.camera || !this.controls) return;
    const off = new THREE.Vector3().subVectors(this.camera.position, this.controls.target);
    if (off.lengthSq() < 1e-8) off.set(1, 0.9, 1);
    off.normalize();
    // v115 — 가까이 확대해 둔 거리(0.08~1.2m)를 그대로 지킨다. 예전에는 1.2m 아래로는 못 가게
    //  막아, 커서를 따라갈 때마다 1.2m 로 되돌려 확대가 풀렸다.
    const d = Math.max(0.12, dist == null ? 1.2 : (Number(dist) || 0));
    const band = this.visibleBand();
    const r = band ? band.rect : this.renderer.domElement.getBoundingClientRect();
    const t = t1.clone();
    if (band && r.height > 10) {
      const tanHalf = Math.tan((this.camera.fov * Math.PI / 180) / 2);
      const visibleH = 2 * d * tanHalf;
      const wpp = visibleH / Math.max(1, r.height);
      const canvasMid = r.top + r.height / 2;
      const want = (band.top + band.bottom) / 2;
      const shift = Math.max(-visibleH * 0.45, Math.min(visibleH * 0.45, (canvasMid - want) * wpp));
      const up = new THREE.Vector3(0, 1, 0).applyQuaternion(this.camera.quaternion);
      t.addScaledVector(up, -shift);
    }
    const p = t.clone().addScaledVector(off, d);
    if (p.y < 0.7) { const lift = 0.7 - p.y; p.y += lift; t.y += lift; }
    this.camAnim = {
      p0: this.camera.position.clone(), p1: p,
      t0: this.controls.target.clone(), t1: t,
      start: performance.now(), dur: dur == null ? 420 : (typeof dur === 'number' ? dur : 420),
    };
  }

  // ── 가까이 확대·화면 이동 (v115) ───────────────────────────────────────
  // 사용자 제보 `#43252`·`#43267`:
  //  "처음에는 화면 이동이 잘 되다가 조금 지나면 이동이 느려지고 확대도 줄어드는데 이유가 뭐야?"
  //  "이게 확대 다 된거야 / 동작 리셋하면 다시 되다가 또 느려져"
  //  · 회전 중심(controls.target)은 줌·이동을 해도 그 자리에 남는다. 확대할수록 카메라-중심
  //    거리가 줄어 1.2m(minDistance)에 닿으면 **확대가 완전히 멈추고**, 화면 이동은 그 거리에
  //    비례(OrbitControls pan)해서 손가락을 끌어도 화면이 찔끔찔끔 움직였다.
  //    '리셋'을 누르면 중심이 도면 가운데로 돌아가 거리가 벌어져 잠깐 풀리고, 다시 확대하면 반복.
  //  · 이제 ① 상자(stepOrbit) 안에서 ② 중심을 **화면 가운데 물체 표면**으로 당기고(계속 파고들기)
  //    ③ 아주 가까워도 화면 이동이 손가락을 따라오도록 속도를 보정한다.
  stepOrbit() {
    const c = this.controls;
    const cam = this.camera;
    if (!c || !cam) return;
    const t0 = this.orbitT0 || (this.orbitT0 = new THREE.Vector3());
    t0.copy(c.target);
    c.update();
    // 자동 카메라 이동 중에는 손대지 않는다 — 다만 거리 기준값은 지금 값으로 따라가게 둔다
    // (애니메이션이 끝난 첫 프레임을 '확대'로 잘못 읽지 않도록).
    if (this.camAnim) { this._orbitD = cam.position.distanceTo(c.target); return; }
    // v156 — 핀치 시작 직후(150ms) 중심이 손가락 밑 물체로 날아가는 동안에는 거리 변화를 확대·축소로
    //  읽지 않는다. 중심이 멀어지며 늘어난 거리를 '축소'로 오인해 카메라를 뒤로 밀지 않도록.
    //  (이 구간의 두 손가락 확대는 OrbitControls 의 비례 확대 그대로 동작한다)
    if (this.pinchPivotAnim) {
      this._orbitD = cam.position.distanceTo(c.target);
      this._zoomIntent = 0; this._zoomSrc = '';
      return;
    }
    // ① 화면 이동(Pan) — 손가락을 끈 만큼 화면 픽셀에 비례해 따라오게 (v129).
    //    OrbitControls 의 이동량은 카메라-중심 거리에 비례해서, 코앞(8cm)에서는 같은 120px 를
    //    끌어도 1/25 밖에 안 움직였다. 이제 기준 거리(panGainRef 2m)의 보폭과 같아질 때까지
    //    보정하고, 상한은 코앞 한계에서의 배율(panGainMax 25)로 둔다.
    //    (회전은 중심을 건드리지 않고 확대는 카메라만 움직이므로, 이 차이는 '이동'에서만 생긴다)
    const dx = c.target.x - t0.x;
    const dy = c.target.y - t0.y;
    const dz = c.target.z - t0.z;
    if (Math.hypot(dx, dy, dz) > 1e-7) {
      const d = cam.position.distanceTo(c.target);
      const nearD = this.orbitMinD || 0.08;
      let gain = Math.max(1, Math.min(this.panGainMax || 25,
        (this.panGainRef || 2.0) / Math.max(nearD, d)));
      // v156 — 두 손가락 핀치 중·직후(320ms)에는 이동 보정을 최대 3배로 눌러 둔다. 손가락을 벌리면서
      //  중간점이 살짝 밀린 것을 코앞 배율(최대 25배)로 키우면 화면이 훅 튀었다.
      if (gain > 3 && this.pinchGuardActive()) gain = 3;
      if (gain > 1.001) {
        const k = gain - 1;
        c.target.x += dx * k; c.target.y += dy * k; c.target.z += dz * k;
        cam.position.x += dx * k; cam.position.y += dy * k; cam.position.z += dz * k;
      }
    }
    // ② 확대·축소 — 보폭 하한 + 코앞에서 앞으로 파고들기 (v129)
    const dNow = cam.position.distanceTo(c.target);
    const prev = this._orbitD;
    this._orbitD = dNow;
    const intent = this._zoomIntent || 0;    // 이번 프레임에 들어온 확대(+1)·축소(−1) 손짓
    const src = this._zoomSrc || '';         // 'wheel' | 'pinch' — 보폭 하한이 다르다
    this._zoomIntent = 0;
    this._zoomSrc = '';
    if (prev == null || !(prev > 1e-6)) return;
    const nearD = this.orbitMinD || 0.08;
    const minStep = src === 'wheel'
      ? (this.orbitMinStep || 0.015) : (this.orbitMinStepTouch || 0.001);
    const step = prev - dNow;                // +면 다가감(확대), −면 멀어짐(축소)
    // 카메라가 '지난 프레임 끝'보다 움직였는지 — 휠은 OrbitControls 가 이벤트 안에서 바로 update()
    // 하므로(프레임 시작 뒤), 프레임 시작 위치와 견주면 놓친다. 그래서 루프가 프레임 끝마다 남기는
    // orbitPPrev 와 견준다. (톡으로 중심만 옮긴 경우는 카메라가 안 움직이므로 확대가 아니다)
    const moved = this._orbitHasP ? cam.position.distanceTo(this.orbitPPrev) > 1e-7
                                  : cam.position.distanceTo(c.target) > 1e-7;
    // ②-1 코앞 한계(0.08m) — 반경이 더 줄지 않아 카메라가 멈춘 자리에서 계속 확대하면
    //   카메라·중심을 함께 시선 앞으로 나아가게 해 **앞 배관을 지나 안쪽으로 파고든다**.
    //   (반경이 한계에 걸리면 update() 가 0.1mm 쯤 흔들기만 하므로 '거의 안 줄었다'로 본다)
    if (intent > 0 && dNow <= nearD + 1e-4 && step < 1e-3) {
      const fwd = this.orbitFwd || (this.orbitFwd = new THREE.Vector3());
      fwd.subVectors(c.target, cam.position).normalize();
      const adv = this.orbitFlyStep || 0.02;
      c.target.addScaledVector(fwd, adv);
      cam.position.addScaledVector(fwd, adv);
      this._zoomAt = performance.now();
      this._zoomIdle = 0;
      return;                                // 파고드는 중에는 중심을 표면에 앉히지 않는다
    }
    if (!moved || Math.abs(step) < 1e-7) return;   // 회전·정지·중심 이동은 건드리지 않는다
    // 손짓(휠·두 손가락) 없이 거리만 바뀐 것은 **바깥에서 카메라를 옮긴 것**이다(보기 맞춤·
    // 불러오기 등) — 보폭 보정을 하지 않고 예전(v122)처럼 다가갈 때만 중심을 표면에 앉힌다.
    if (!intent) {
      if (dNow < prev - 1e-6) this.anchorOrbitTarget();
      return;
    }
    const back = this.orbitBack || (this.orbitBack = new THREE.Vector3());
    back.subVectors(cam.position, c.target);
    if (back.lengthSq() < 1e-10) return;
    back.normalize();
    let flew = false;
    if (step > 0) {
      // 확대 — 코앞이라도 이번 프레임에 최소 minStep(1.5cm)은 다가간다.
      // v142 — 상한 0.6m 고정을 풀어 거리에 비례(Math.max(0.6, prev × 0.25), 최대 3.5m)로 다가간다 (`#48865`).
      //  멀리(30~40m) 축소해 둔 상태에서 다시 확대할 때 0.6m씩 찔끔찔끔 당겨지던 문제 — 이제 코앞에서는 예전처럼 정밀하게,
      //  멀리서는 한 번에 시원하게 들어온다.
      // v156 — 두 손가락 핀치는 거리 비례 보폭 그대로(먼 20~40m 에서도 3.5m 절대 상한에 막히지 않게).
      const capIn = src === 'pinch'
        ? Math.max(0.6, prev * 0.35)
        : Math.min(3.5, Math.max(0.6, prev * 0.25));
      const want = Math.min(Math.max(step, minStep), capIn);
      const room = Math.max(0, prev - nearD);       // 반경을 줄여 흡수할 수 있는 여유
      if (want <= room) {
        cam.position.copy(c.target).addScaledVector(back, prev - want);
      } else {
        // 한계에 닿았다 — 남은 만큼은 앞으로 나아가며(파고들기) 통과한다.
        const fwd = this.orbitFwd || (this.orbitFwd = new THREE.Vector3());
        fwd.copy(back).negate();
        c.target.addScaledVector(fwd, want - room);
        cam.position.copy(c.target).addScaledVector(back, nearD);
        flew = true;
      }
      if (Number.isFinite(cam.position.x)) cam.lookAt(c.target);
    } else {
      // 축소 — 코앞에서도 최소 minStep 만큼은 물러난다(찔끔찔끔 풀리지 않게).
      const capOut = src === 'pinch' ? Math.max(0.6, prev * 0.35) : 3.0;
      const want = Math.min(Math.max(-step, minStep), capOut);
      const newD = Math.min(c.maxDistance || 80, Math.max(nearD, prev + want));
      cam.position.copy(c.target).addScaledVector(back, newD);
      cam.lookAt(c.target);
    }
    this._zoomAt = performance.now();
    this._zoomIdle = 0;
    // ③ 중심을 물체 표면에 앉힌다 — 다가가는 중에만(v122). 파고들 때는 앉히지 않는다
    //    (지나가려는 배관 표면에 중심이 다시 붙으면 또 발목 잡힌다).
    if (!flew && cam.position.distanceTo(c.target) < prev - 1e-6) this.anchorOrbitTarget();
  }

  // ── 확대·축소 손짓 감지 (v129) ────────────────────────────────────────────
  //  코앞 한계(0.08m)에 닿으면 OrbitControls 의 반경이 clampDistance 로 묶여 더 줄지 않는다.
  //  그래서 '거리 변화'만으로는 계속 확대하려는 손짓을 알 수 없다 — 휠 방향과 두 손가락
  //  벌어짐을 따로 적어 둔다(화면 조작은 건드리지 않고, 방향만 센다).
  watchZoomIntent() {
    const el = this.renderer && this.renderer.domElement;
    if (!el || this._zoomWatch === el) return;
    this._zoomWatch = el;
    this._zoomIntent = 0;
    this._ptr = new Map();
    const span = () => {
      const it = [...this._ptr.values()];
      if (it.length < 2) return 0;
      return Math.hypot(it[0].x - it[1].x, it[0].y - it[1].y);
    };
    const mid = () => {
      const it = [...this._ptr.values()];
      if (it.length < 2) return null;
      return { x: (it[0].x + it[1].x) / 2, y: (it[0].y + it[1].y) / 2 };
    };
    el.addEventListener('wheel', (e) => {
      this.markDirty();
      this.noteManip();   // v143 — 휠 확대 중에는 낮은 해상도로
      if (e.deltaY) { this._zoomIntent = e.deltaY < 0 ? 1 : -1; this._zoomSrc = 'wheel'; }
    }, { passive: true });
    el.addEventListener('pointerdown', (e) => {
      this.markDirty();
      this._ptr.set(e.pointerId, { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, moved: false });
      this._pinch0 = this._ptr.size === 2 ? span() : 0;
      if (this._ptr.size >= 2) {
        // v156 — 두 손가락 제스처(핀치·두 손가락 이동) 시작: 지금부터 손가락을 모두 떼고 300ms 동안은 탭이 아니다.
        const now = performance.now();
        this._lastMultiTouchAt = now;
        this._pinchGesture = true;
        this._pinchGuardUntil = now + 320;
        this.noteManip();   // v143 — 두 손가락 핀치 시작 → 조작 중 동적 해상도
        if (this._ptr.size === 2) {
          // v156 — 두 손가락 중간 지점의 배관·부속·노즐·장비(또는 바닥)로 확대·회전 중심을 옮긴다.
          //  (노즐을 톡 찍은 것과 같은 상태 — 따로 찍지 않고 바로 두 손가락으로 시원하게 들어간다)
          const m = mid();
          if (m) this.pinchPivotTarget(m.x, m.y);
        }
      }
    }, { passive: true });
    el.addEventListener('pointermove', (e) => {
      this.markDirty();
      const pt = this._ptr.get(e.pointerId);
      if (!pt) return;
      pt.x = e.clientX; pt.y = e.clientY;
      // v143 — 8px 넘게 실제로 끌기 시작했을 때만 낮은 해상도로 전환(톡 누르기·잔떨림은 그대로)
      if (!pt.moved && Math.hypot(e.clientX - pt.x0, e.clientY - pt.y0) > 8) { pt.moved = true; this.noteManip(); }
      else if (pt.moved) this._manipUntil = performance.now() + (this.MANIP_IDLE_MS || 160);
      if (this._ptr.size >= 2) this._lastMultiTouchAt = performance.now();
      if (this._ptr.size !== 2) return;
      const s = span();
      if (!this._pinch0) { this._pinch0 = s; return; }
      if (Math.abs(s - this._pinch0) > 1.5) {
        this._zoomIntent = s > this._pinch0 ? 1 : -1;
        this._zoomSrc = 'pinch';
        this._pinch0 = s;
      }
    }, { passive: true });
    const up = (e) => {
      this.markDirty();
      this._ptr.delete(e.pointerId);
      this._pinch0 = 0;
      // v156 — 핀치에서 손가락이 하나씩 떨어질 때: 남은 손가락·직후 탭·이동 보정이 튀지 않게 잠시 가드.
      //  (손가락이 모두 떨어질 때까지 _pinchGesture 는 true — 남은 손가락을 떼도 탭이 아니다)
      if (this._pinchGesture) {
        const now = performance.now();
        this._lastMultiTouchAt = now;
        this._pinchGuardUntil = now + 320;
        if (this._ptr.size === 0) this._pinchGesture = false;
      }
    };
    el.addEventListener('pointerup', up, { passive: true });
    el.addEventListener('pointercancel', up, { passive: true });
  }

  // v156 — 두 손가락 제스처(핀치·두 손가락 이동) 중이거나 손가락을 떼고 300ms 안에는 한 손가락 탭으로 보지 않는다.
  //  두 손가락 중 한 손가락이 늦게 떨어지면서 바닥 탭(`새 시작점으로 커서를 옮겼습니다`·선택 해제)으로
  //  오인되던 문제(사용자 영상 2026-12-27 20:27 · 12~14초).
  multiTouchTapBlocked() {
    if (this._ptr && this._ptr.size >= 2) return true;
    if (this._pinchGesture) return true;
    return (performance.now() - (this._lastMultiTouchAt || 0)) < (this.MULTI_TAP_GUARD_MS || 300);
  }

  // v156 — 핀치 중·직후(320ms) 구간인가 — 이 동안에는 panGain 을 낮춰 화면이 훅 튀지 않게 한다.
  pinchGuardActive() {
    if (this._ptr && this._ptr.size === 2) return true;
    return performance.now() < (this._pinchGuardUntil || 0);
  }

  // 확대가 멈춘 뒤 중심을 시선 앞쪽으로 다시 펴 준다 (v129).
  //  코앞에서 파고든 뒤에는 중심이 바로 눈앞(8cm)에 남아, 돌리면 아주 좁은 점을 축으로 돈다.
  //  화면 가운데 광선 위의 표면(0.8m 안)이나 0.55m 앞으로 중심만 옮긴다 — 광선 위라 보는 그림은
  //  그대로이고, 다음 회전·확대의 축이 눈앞 물체에 자연스럽게 앉는다.
  settleOrbitTarget() {
    const c = this.controls;
    const cam = this.camera;
    if (!c || !cam || !this.root) return;
    const d = cam.position.distanceTo(c.target);
    if (d >= (this.nearTargetDist || 0.55)) return;      // 이미 멀면 그대로
    const dir = this.orbitSettleDir || (this.orbitSettleDir = new THREE.Vector3());
    dir.subVectors(c.target, cam.position).normalize();
    const rc = this.orbitSettleRay || (this.orbitSettleRay = new THREE.Raycaster());
    rc.set(cam.position, dir);
    rc.near = 0;
    rc.far = this.orbitSettleDist || 0.8;
    const hit = this.raycastNearest(rc);   // v143 — 가장 가까운 히트 하나만(정렬 없이)
    if (hit && hit.distance > (this.orbitMinD || 0.08)) {
      c.target.copy(hit.point);
    } else {
      c.target.copy(cam.position).addScaledVector(dir, this.nearTargetDist || 0.55);
    }
    cam.lookAt(c.target);                                // 광선 위라 화면은 그대로
  }

  // 화면 가운데(카메라 → 중심 방향) 실제 물체까지의 거리를 재어, 중심을 그 표면에 앉힌다.
  //  · 표면이 멀면 중심은 계속 카메라 앞 0.55m에 머물며 **파고들기**가 이어진다(빈 하늘·먼 배관).
  //  · 표면이 가까워지면 중심이 표면에 앉고, 그때부터는 카메라만 표면 코앞(8cm)까지 다가간다.
  //  · 표면을 이미 지나쳤으면(배관을 뚫고 들어갈 자리) 그 표면으로 당긴다.
  anchorOrbitTarget(force) {
    const c = this.controls;
    const cam = this.camera;
    if (!c || !cam || !this.root) return;
    const near = this.nearTargetDist || 0.55;
    const d = cam.position.distanceTo(c.target);
    if (d >= near) return;
    // v143 — 확대 조작 중 레이캐스트 비용 절감: 직전 앵커링에서 카메라가 4cm 안쪽으로만 움직였고
    //  110ms 도 안 지났으면 이번 프레임은 건너뛴다(예전엔 프레임마다 9발 레이스트를 쐈다).
    const now = performance.now();
    if (!force && this._anchorAt) {
      const movedSq = this._anchorCam ? cam.position.distanceToSquared(this._anchorCam) : Infinity;
      const minMove = this.ANCHOR_MIN_MOVE || 0.04;
      if (now - this._anchorAt < (this.ANCHOR_MIN_MS || 110) && movedSq < minMove * minMove) return;
    }
    this._anchorAt = now;
    if (!this._anchorCam) this._anchorCam = new THREE.Vector3();
    this._anchorCam.copy(cam.position);
    const dir = this.orbitDir || (this.orbitDir = new THREE.Vector3());
    dir.subVectors(c.target, cam.position).normalize();
    const hit = this.surfaceAhead(dir, !force);   // v143 — 중심 1발 우선(맞으면 끝) + 빗나갔을 때만 보조 4발
    let p = null;
    // ① 시선 앞 표면이 코앞(0.55m 안)이면 그 표면에 앉힌다.
    if (hit && hit.dist <= near) p = hit.point;
    // ② 시선 광선이 놓쳤으면 — 중심 **바로 옆(0.45m 안)**의 물체 표면으로 붙인다.
    //   가는 배관은 중심에서 9cm만 벗어나도 광선이 빗나간다. 상자 기준으로 가까운 점을 찾아
    //   중심을 그 관에 앉힌다 — 카메라는 안 움직이므로 화면은 그대로이고,
    //   다음 확대는 그 관을 향해 들어가며, 화면 이동도 그 거리에 맞춰 따라온다.
    if (!p) {
      const nb = this.nearestObjectTo(c.target, 0.45);
      if (nb) p = nb.point;
    }
    // ③ 중심이 표면을 지나쳐 있으면(배관을 뚫고 들어가려는 순간) 표면으로 당겨진다.
    if (p) {
      if (c.target.distanceTo(p) > 0.005) c.target.copy(p);
      if (cam.position.distanceTo(c.target) < 0.08) c.target.copy(cam.position).addScaledVector(dir, 0.08);
      return;
    }
    // ④ 앞이 트였으면 시선 방향으로 0.55m까지 **계속 전진** — 벽에 턱 막히지 않고 파고든다.
    if (near > d + 0.005) c.target.copy(cam.position).addScaledVector(dir, near);
  }

  // root 자식(배관·장비)마다 월드 경계 상자 — 회전 중심을 가까운 물체에 붙일 때 쓴다.
  //  rebuild(refreshScene) 때 root 가 통째로 새로 만들어지므로 그때만 다시 계산한다.
  pickBoxes() {
    if (this._pickBoxes && this._pickBoxes.root === this.root) return this._pickBoxes.list;
    const list = [];
    if (this.root) {
      this.root.updateMatrixWorld(true);
      this.root.children.forEach((ch) => {
        if (ch.visible === false) return;              // 집중 보기로 숨긴 것은 뺜다 (v121)
        const b = this.visibleBox(ch);                  // 부분으로 보이는 배관은 보이는 구간만
        if (!b.isEmpty()) list.push(b);
      });
    }
    this._pickBoxes = { root: this.root, list };
    return list;
  }

  // 점 p 에서 가장 가까운 배관·부속까지 — maxD 안에 있으면 { point, dist }
  nearestObjectTo(p, maxD) {
    const list = this.pickBoxes();
    let best = null;
    for (let i = 0; i < list.length; i += 1) {
      const b = list[i];
      const cx = Math.min(Math.max(p.x, b.min.x), b.max.x);
      const cy = Math.min(Math.max(p.y, b.min.y), b.max.y);
      const cz = Math.min(Math.max(p.z, b.min.z), b.max.z);
      const dd = Math.hypot(cx - p.x, cy - p.y, cz - p.z);
      if (dd <= maxD && (!best || dd < best.dist)) best = { dist: dd, point: { x: cx, y: cy, z: cz } };
    }
    return best;
  }

  // 화면 가운데(+미세 8방향)에서 가장 가까운 배관·부속 표면 — { point, dist } 또는 null.
  //  화면 가운데 한 줄로만 찾으면 중심점이 배관에서 조금 벗어나 있을 때 아무것도 못 찾아
  //  허공으로 계속 날아간다. 아주 좁은 원(0.8°·2°)으로 주변까지 훑어 가는 관도 놓치지 않는다.
  surfaceAhead(dirCenter, quick) {
    const cam = this.camera;
    const rc = this.orbitRay || (this.orbitRay = new THREE.Raycaster());
    if (rc.camera !== cam) rc.camera = cam;
    const right = this.orbitRight || (this.orbitRight = new THREE.Vector3());
    const up = this.orbitUp || (this.orbitUp = new THREE.Vector3());
    const d2 = this.orbitDir2 || (this.orbitDir2 = new THREE.Vector3());
    const found = this.orbitHit || (this.orbitHit = { dist: 0, point: new THREE.Vector3() });
    right.setFromMatrixColumn(cam.matrixWorld, 0).normalize();
    up.setFromMatrixColumn(cam.matrixWorld, 1).normalize();
    const tanHalf = Math.tan((cam.fov * Math.PI / 180) / 2);
    // 가는 배관(반지름 3cm)은 조금만 벗어나도 광선이 빗나간다 — 화면 중심 둘레의
    //  아주 작은 원(약 0.8°·2°)으로 8방향까지 훑어 눈앞의 관을 놓치지 않는다.
    // v143 — 확대 조작 중(quick)에는 중심 1발을 먼저 쏘고, 맞으면 거기서 끝낸다(빗나갔을 때만 보조 4발).
    const ring = quick
      ? [[0, 0], [0.02, 0], [-0.02, 0], [0, 0.02], [0, -0.02]]
      : [
        [0, 0],
        [0.02, 0], [-0.02, 0], [0, 0.02], [0, -0.02],
        [0.05, 0], [-0.05, 0], [0, 0.05], [0, -0.05],
      ];
    let best = null;
    rc.near = 0;
    rc.far = 60;
    for (let i = 0; i < ring.length; i += 1) {
      const a = ring[i][0] * tanHalf;
      const b = ring[i][1] * tanHalf;
      d2.copy(dirCenter).addScaledVector(right, a).addScaledVector(up, b).normalize();
      rc.set(cam.position, d2);
      const h = this.raycastNearest(rc);   // v143 — 정렬 없는 최소 히트 하나
      if (!h) continue;
      if (!best || h.distance < best.dist) {
        best = found;
        best.dist = h.distance;
        best.point.copy(h.point);
      }
      if (quick && i === 0) break;          // 중심 광선이 맞았으면 보조 광선은 보지 않는다
    }
    return best;
  }

  // 커서 주변(반경 m)에 그려진 배관·장비를 묶은 상자 — 따라갈 때 '보여 줄 범위'.
  runBoxNear(p, radius) {
    const box = new THREE.Box3();
    const c = new THREE.Vector3(p.x, Math.max(0, p.y), p.z);
    box.expandByPoint(c);
    const r = radius || 3.5;
    const near = (x, y, z) => Math.hypot(x - c.x, y - c.y, z - c.z) <= r;
    (this.state.pipes || []).forEach((pp) => {
      (pp.points || []).forEach((q) => {
        if (near(q.x, q.y, q.z)) box.expandByPoint(new THREE.Vector3(q.x, q.y, q.z));
      });
    });
    (this.state.equipment || []).forEach((e) => {
      const w = Math.max(0.25, Number(e.w) || 0.4);
      const h = Math.max(0.25, Number(e.h) || 0.4);
      const d = Math.max(0.25, Number(e.d) || 0.4);
      const cx = Number(e.x) || 0;
      const cy = (Number(e.y) || 0) + h / 2;
      const cz = Number(e.z) || 0;
      if (!near(cx, cy, cz)) return;
      box.expandByPoint(new THREE.Vector3(cx - w / 2, Math.max(0, cy - h / 2), cz - d / 2));
      box.expandByPoint(new THREE.Vector3(cx + w / 2, cy + h / 2, cz + d / 2));
    });
    return box;
  }

  // 상자 하나가 화면(limitX·limitY = NDC 한계)에 들어오는 거리 — 반복 보정.
  fitBoxDistance(box, limitX, limitY, from, dir) {
    const center = box.getCenter(new THREE.Vector3());
    const corners = [];
    for (let i = 0; i < 8; i += 1) {
      corners.push(new THREE.Vector3(
        (i & 1) ? box.max.x : box.min.x,
        (i & 2) ? box.max.y : box.min.y,
        (i & 4) ? box.max.z : box.min.z,
      ));
    }
    let dist = Math.max(1.2, from || 4);
    const probe = new THREE.PerspectiveCamera(this.camera.fov, this.camera.aspect, 0.1, 3000);
    for (let i = 0; i < 12; i += 1) {
      probe.position.copy(center).addScaledVector(dir, dist);
      probe.lookAt(center);
      probe.updateMatrixWorld(true);
      let m = 1e-4;
      corners.forEach((c) => {
        const q = c.clone().project(probe);
        m = Math.max(m, Math.abs(q.x) / limitX, Math.abs(q.y) / limitY);
      });
      if (Math.abs(m - 1) < 0.03) break;
      dist = Math.max(1.2, Math.min(60, dist * m));
    }
    return dist;
  }

  // 그린 것들이 지금 화면의 보이는 구간에 다 들어와 있는지.
  // 그린 것들이 지금 화면의 보이는 구간에 다 들어와 있는지(여유 margin px).
  boxInBand(box, band, margin) {
    if (!box || box.isEmpty() || !band) return true;
    const r = band.rect;
    const mg = margin == null ? 8 : Math.max(0, margin);
    for (let i = 0; i < 8; i += 1) {
      const v = new THREE.Vector3(
        (i & 1) ? box.max.x : box.min.x,
        (i & 2) ? box.max.y : box.min.y,
        (i & 4) ? box.max.z : box.min.z,
      ).project(this.camera);
      if (v.z < -1 || v.z > 1) return false;
      const px = r.left + (v.x * 0.5 + 0.5) * r.width;
      const py = r.top + (-v.y * 0.5 + 0.5) * r.height;
      if (px < r.left + mg || px > r.right - mg || py < band.top + mg || py > band.bottom - mg) return false;
    }
    return true;
  }

  // 그린 끝점(활성 커서)이 화면에서 잘리지 않게 카메라가 따라간다.
  //  · **확대해서 그리는 중에는 절대 줌아웃하지 않는다** (v94 · 사용자 `32733`).
  //    예전에는 커서 주변 3.5m의 그림(runBoxNear)을 상자로 잡고 그 상자가 화면에 들어오게
  //    거리를 다시 계산했다 — 열교환기처럼 큰 장비 위에서 확대해 놓고 부속 하나만 달아도
  //    상자에 장비 전체가 들어와 '화면 밖'으로 판정, 멀리 줌아웃해 버렸다.
  //  · 지금은 ① 커서가 보이는 구간 안이면 **카메라를 건드리지 않고**
  //           ② 커서가 구간 밖으로 나갔을 때만 **지금 거리(dist) 그대로** 커서 쪽으로 옮긴다.
  //    (확대 배율을 지키므로 그리던 결이 그대로 이어진다.)
  followCursorIntoView(dur) {
    const c = this.cmdCursor;
    if (!c || !this.camera || !this.controls || !this.renderer) return false;
    if (this.camAnim) return false;
    const band = this.visibleBand();
    if (!band) return false;
    const p = new THREE.Vector3(c.x, Math.max(0, c.y), c.z);
    const band2 = { ...band, margin: 34 };
    if (this.pointInBand(p, band2)) return false;
    const off = new THREE.Vector3().subVectors(this.camera.position, this.controls.target);
    const dist = off.length() || 1;
    // 거리는 그대로 — 커서가 보이는 구간 한가운데로만 부드럽게 옮긴다.
    this.camPanTo(p, dist, dur == null ? 420 : dur);
    return true;
  }

  // 3D 점 하나가 보이는 구간(위 튜토리얼 바 ~ 아래 명령창·속성 시트) 안에 있는가.
  //  band = { rect, top, bottom, margin } — visibleBand()가 돌려주는 값에 margin을 더한 것.
  pointInBand(p, band) {
    if (!p || !band || !band.rect) return false;
    const r = band.rect;
    const mg = band.margin == null ? 0 : band.margin;
    const v = new THREE.Vector3(p.x, p.y, p.z).project(this.camera);
    if (v.z < -1 || v.z > 1) return false;
    const px = r.left + (v.x * 0.5 + 0.5) * r.width;
    const py = r.top + (-v.y * 0.5 + 0.5) * r.height;
    return px >= r.left + mg && px <= r.right - mg
      && py >= band.top + mg && py <= band.bottom - mg;
  }

  // 새로 놓은 장비가 화면에서 점처럼 작으면 부드럽게 다가간다.
  //  · 씬이 비었던 첫 장비는 무조건, 그 밖에는 화면에서 너무 작거나(90px 이하)
  //    보이는 구간 밖일 때만 움직인다 — 이미 보던 자리에 붙이는 부속은 건드리지 않는다.
  focusNewEquipment(spec, opts) {
    const o = opts || {};
    if (!spec || !this.camera || !this.controls || !this.renderer) return false;
    if (this.camAnim && !o.force) return false;
    const obj = this.findObject({ kind: 'equipment', id: spec.id });
    if (!obj) return false;
    const box = new THREE.Box3().setFromObject(obj);
    if (box.isEmpty()) return false;
    const band = this.visibleBand();
    if (!band) return false;
    const r = band.rect;
    const bh = band.bottom - band.top;
    const corners = [];
    for (let i = 0; i < 8; i += 1) {
      corners.push(new THREE.Vector3(
        (i & 1) ? box.max.x : box.min.x,
        (i & 2) ? box.max.y : box.min.y,
        (i & 4) ? box.max.z : box.min.z,
      ));
    }
    // 지금 화면에서의 크기(px)
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    let behind = false;
    corners.forEach((v) => {
      const q = v.clone().project(this.camera);
      if (q.z > 1 || q.z < -1) behind = true;
      const px = r.left + (q.x * 0.5 + 0.5) * r.width;
      const py = r.top + (-q.y * 0.5 + 0.5) * r.height;
      minX = Math.min(minX, px); maxX = Math.max(maxX, px);
      minY = Math.min(minY, py); maxY = Math.max(maxY, py);
    });
    const already = !behind && (maxY - minY) >= 90 && (maxY - minY) <= bh * 0.92
      && minY >= band.top - 6 && maxY <= band.bottom + 6
      && minX >= r.left - 6 && maxX <= r.right + 6;
    if (already && !o.force) return false;
    const center = box.getCenter(new THREE.Vector3());
    const dir = new THREE.Vector3().subVectors(this.camera.position, this.controls.target);
    if (dir.lengthSq() < 1e-8) dir.set(1, 0.9, 1);
    dir.normalize();
    // 거리 — 현재 보는 방향 그대로, 장비가 **화면 폭의 62%·보이는 구간 높이의 46%** 안에
    // 꽉 차게 들어오도록 반복 보정한다. (휴대폰 390×844는 세로로 길어 폭이 먼저 걸린다)
    const limitX = 0.62;
    const limitY = (o.fill || 0.46) * (bh / Math.max(1, r.height));
    let dist = Math.max(1.6, center.distanceTo(this.camera.position));
    const probe = new THREE.PerspectiveCamera(this.camera.fov, this.camera.aspect, 0.1, 3000);
    for (let i = 0; i < 12; i += 1) {
      probe.position.copy(center).addScaledVector(dir, dist);
      probe.lookAt(center);
      probe.updateMatrixWorld(true);
      let m = 1e-4;
      corners.forEach((c) => {
        const q = c.clone().project(probe);
        m = Math.max(m, Math.abs(q.x) / limitX, Math.abs(q.y) / limitY);
      });
      if (Math.abs(m - 1) < 0.03) break;
      dist = Math.max(1.4, Math.min(60, dist * m));
    }
    // 보이는 구간 한가운데로 — 새 거리 기준으로 화면 위쪽 여백만큼 위 벡터로 민다.
    this.lastFocusAt = performance.now();
    this.camPanTo(center, dist, 520);
    return true;
  }

  // 명령 실행 뒤 — 새로 놓은 **큰 장비**는 다가가고, 그 밖에는 그린 끝점을 따라간다.
  // (엘보·밸브·플랜지 같은 인라인 부속까지 다가가면 그린 그림이 화면에서 사라진다)
  afterDrawCamera(pipes, equip) {
    const news = (equip || []).filter((e) => e && BIG_EQUIP_TYPES.has(e.type));
    if (news.length) {
      const last = news[news.length - 1];
      const restEq = (this.state.equipment || []).length - news.length;
      const restPipe = (this.state.pipes || []).length - (pipes || []).length;
      if (this.focusNewEquipment(last, { first: restEq === 0 && restPipe === 0 })) return;
    }
    if ((pipes || []).length || (equip || []).length) this.followCursorIntoView();
  }

  // ── 입력 ────────────────────────────────────────────────
  bindSceneEvents() {
    const canvas = this.renderer.domElement;
    let down = null;
    canvas.addEventListener('pointerdown', (e) => {
      // 3D 그림창을 만지면 명령 입력칸 초점을 풀어 모바일 키보드를 내린다 —
      // 그림을 넓게 보며 손 그리기·조이스틱으로 계속 그릴 수 있게(2026-11-25 사용자 요청).
      this.blurCmdInput();
      // v156 — 두 손가락 제스처(핀치·두 손가락 이동) 중·직후(300ms)에는 탭을 시작하지 않는다.
      //  둘째 손가락이 내려오면 앞의 손가락으로 잡아 둔 down 도 버린다(늦게 떨어진 손가락이 바닥 탭이 되던 문제).
      if (this.multiTouchTapBlocked()) { down = null; return; }
      if (down) return;
      down = { x: e.clientX, y: e.clientY, t: performance.now(), id: e.pointerId };
    }, { passive: true });
    canvas.addEventListener('pointerup', (e) => {
      if (!down) return;
      const moved = Math.hypot(e.clientX - down.x, e.clientY - down.y);
      const dt = performance.now() - down.t;
      if (down.id != null && e.pointerId !== down.id) return; // 다른 손가락의 이동
      down = null;
      // v156 — 핀치 직후 300ms 안에 떨어진 손가락은 탭이 아니다(새 시작점 이동·선택 해제 차단)
      if (this.multiTouchTapBlocked()) return;
      // 모바일 손가락은 미세하게 흔들리므로 탭으로 볼 여유를 둔다.
      if (moved > 14 || dt > 1600) return;
      this.onCanvasClick(e);
    });
    canvas.addEventListener('pointercancel', () => { down = null; });
    canvas.addEventListener('contextmenu', (e) => e.preventDefault());

    // ✋ 드래그 이동 — 켜 두면 3D 바닥을 끌어 선택한 장비·부속을 옮긴다.
    // (capture 단계에서 잡아 OrbitControls 회전보다 먼저 가져간다)
    canvas.addEventListener('pointerdown', (e) => {
      if (!this.moveDrag || this.moveDragState) return;
      if (this.moveDragStart(e)) {
        e.stopPropagation();
        e.preventDefault();
        if (canvas.setPointerCapture) { try { canvas.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ } }
      }
    }, true);
    canvas.addEventListener('pointermove', (e) => {
      if (!this.moveDragState) return;
      this.moveDragMove(e);
      e.stopPropagation();
    }, true);
    ['pointerup', 'pointercancel'].forEach((type) => {
      canvas.addEventListener(type, () => this.moveDragEnd(), true);
    });
  }

  raycastAt(ev) {
    const rect = this.renderer.domElement.getBoundingClientRect();
    const p = new THREE.Vector2(
      ((ev.clientX - rect.left) / rect.width) * 2 - 1,
      -((ev.clientY - rect.top) / rect.height) * 2 + 1,
    );
    this.raycaster.setFromCamera(p, this.camera);
    return this.raycaster;
  }

  // 3D 캔버스의 탭 한 번 — 이 안에서 속성 창이 열리면 이어지는 고스트 클릭으로부터 창을 잠근다.
  onCanvasClick(ev) {
    this.fromCanvasTap = true;
    try { this.handleCanvasTap(ev); } finally { this.fromCanvasTap = false; }
  }

  // ── v156 — 두 손가락 핀치 시작: 두 손가락 중간 지점의 물체를 확대·회전 중심으로 ────────────
  //  사용자 영상(2026-12-27 20:27): 원점(0, 1.2, -1.6)에서 -20m 떨어진 배관을 따로 찍지 않고
  //  두 손가락으로 벌리면, 회전 중심이 그 자리에 없어 카메라가 허공으로 날아가고 카메라-중심 거리가
  //  0.55m 로 줄어드는 순간부터 확대 보폭이 그 거리에 비례해 깔짝깔짝(1.7%×0.55m) 느려졌다.
  //  접합면 노즐을 톡 찍으면 pivotOnPoint 가 중심을 그 끝으로 옮겨 확대가 시원하게 된 것과 같다.
  //  이제 핀치가 시작될 때 두 손가락 중간 좌표로 레이캐스트해 배관·부속·노즐·장비(빗나가면 그 근처
  //  nearestPick, 그래도 없으면 바닥)를 잡아 controls.target 을 그 자리로 옮긴다.
  //  카메라 위치·거리는 그대로 두고 중심만 150ms 동안 부드럽게 옮겨(pinchPivotAnim → updateCamAnim)
  //  시선이 툭 튀지 않고 이어진다. 화면 각도가 바뀌는 양은 손가락 중간점이 화면 가운데에서 벗어난 만큼뿐이다.
  pinchPivotTarget(clientX, clientY) {
    if (!this.controls || !this.camera || !this.root) return null;
    if (this.mode !== '3d') return null;
    const cam = this.camera;
    const rect = this.renderer.domElement.getBoundingClientRect();
    if (!(rect.width > 10) || !(rect.height > 10)) return null;
    const rc = this.pinchRay || (this.pinchRay = new THREE.Raycaster());
    const ndc = (x, y) => new THREE.Vector2(
      ((x - rect.left) / rect.width) * 2 - 1,
      -((y - rect.top) / rect.height) * 2 + 1,
    );
    const maxD = this.controls.maxDistance || 80;
    rc.near = 0;
    rc.far = maxD;
    let hit = null;
    // ① 두 손가락 중간 한 점 — 가는 배관은 조금만 벗어나도 빗나가므로, 중간이 빗나갔을 때만 ±16px 둘레를 훑는다.
    const ring = [[0, 0], [16, 0], [-16, 0], [0, 16], [0, -16], [11, 11], [-11, 11], [11, -11], [-11, -11]];
    for (let i = 0; i < ring.length; i += 1) {
      rc.setFromCamera(ndc(clientX + ring[i][0], clientY + ring[i][1]), cam);
      const h = this.raycastNearest(rc);
      if (!h) continue;
      if (!hit || h.distance < hit.distance) hit = { distance: h.distance, x: h.point.x, y: h.point.y, z: h.point.z };
      if (i === 0) break;                    // 중간 광선이 맞았으면 그 자리로 끝
    }
    let p = hit ? new THREE.Vector3(hit.x, hit.y, hit.z) : null;
    // ② 빗나갔으면 화면 32px 안의 가장 가까운 배관·장비(nearestPick)의 그 자리
    if (!p) {
      const near = this.nearestPick({ clientX, clientY }, 32);
      if (near) {
        const obj = this.findObject(near);
        if (obj) {
          const box = new THREE.Box3().setFromObject(obj);
          if (!box.isEmpty()) {
            rc.setFromCamera(ndc(clientX, clientY), cam);
            const c = box.getCenter(new THREE.Vector3());
            const dC = cam.position.distanceTo(c);
            const q = rc.ray.at(Math.min(maxD - 0.5, Math.max(0.2, dC)), new THREE.Vector3());
            p = box.clampPoint(q, new THREE.Vector3());
          }
        }
      }
    }
    // ③ 그래도 없으면 손가락 중간 밑의 바닥
    if (!p) {
      rc.setFromCamera(ndc(clientX, clientY), cam);
      const fl = (this.ground && this.ground.isObject3D) ? rc.intersectObject(this.ground, false) : [];
      if (fl && fl.length) p = fl[0].point.clone();
      else {
        const plane = this.pinchGroundPlane || (this.pinchGroundPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0));
        const pl = rc.ray.intersectPlane(plane, new THREE.Vector3());
        if (pl && cam.position.distanceTo(pl) <= maxD) p = pl.clone();
      }
    }
    if (!p) return null;
    if (p.y < -0.01) p.y = 0;
    const dNew = cam.position.distanceTo(p);
    // 카메라 바로 코앞(0.12m 안)·최대 거리 밖은 중심으로 쓰지 않는다(OrbitControls 거리 제한으로 화면이 튐)
    if (!(dNew > 0.12) || dNew > maxD - 0.05) return null;
    if (this.controls.target.distanceTo(p) < 0.02) return null;
    this._pinchPivot = { at: performance.now(), point: { x: p.x, y: p.y, z: p.z }, dist: dNew };
    // 다른 자동 카메라 이동(보기 맞춤 등)이 겹치면 중단 — 사용자가 지금 만지고 있다.
    this.camAnim = null;
    // 카메라는 제자리 — 중심만 부드럽게(150ms) 옮긴다. 매 프레임 OrbitControls 가 lookAt(target) 하므로
    //  시선이 툭 끊기지 않고 이어진다. 이 동안 stepOrbit 은 거리 변화를 확대·축소로 읽지 않는다.
    this.pinchPivotAnim = {
      t0: this.controls.target.clone(), t1: p,
      start: performance.now(), dur: 150,
    };
    this.markDirty();
    return p;
  }

  // ── 톡 / 투톡 — 회전·확대의 중심 맞추기 (v115) ──────────────────────────
  //  사용자 제보(#43252·#43267) 뒤: 확대한 군데서 배관을 돌려 보려면 **그 부속**이 중심이어야 한다.
  //  · 톡 한 번 — 누른 자리를 회전·확대 중심으로 조용히 옮긴다(화면은 그대로, 보이는 그림이 안 움직인다).
  //  · 투톡 — 같은 자리를 화면 가운데로 부드럽게 옮긴다(보는 방향·거리는 그대로).
  pivotOnPoint(pt) {
    if (!pt || !this.controls || !this.camera) return false;
    if (!(Number.isFinite(pt.x) && Number.isFinite(pt.y) && Number.isFinite(pt.z))) return false;
    const p = new THREE.Vector3(pt.x, pt.y, pt.z);
    const dNew = this.camera.position.distanceTo(p);
    const dOld = this.camera.position.distanceTo(this.controls.target);
    // 코앞(8cm)·아주 먼 곳(보던 거리의 4배 밖)·지면 아래는 중심으로 쓰지 않는다.
    //  (중심이 멀어지면 다음 확대·이동의 배율이 갑자기 커져 화면이 튄다)
    if (!(dNew > 0.12) || dNew > Math.max(4, dOld * 4)) return false;
    if (p.y < -0.01) p.y = 0;
    if (this.controls.target.distanceTo(p) < 1e-3) return false;
    this.controls.target.copy(p);
    return true;
  }

  // 두 번 톡 — 누른 자리를 화면 가운데로. 잇기·그리기·다중 선택 같은 특수 모드에서는 쓰지 않는다.
  tryDoubleTapCenter(ev) {
    if (this.drawMode || this.multiMode || this.linkMode || this.pickAlignMode || this.pickAimId) { this.lastTap = null; return false; }
    const now = performance.now();
    const prev = this.lastTap;
    const same = !!prev && (now - prev.t) < 380
      && Math.hypot(ev.clientX - prev.x, ev.clientY - prev.y) < 36;
    this.lastTap = { t: now, x: ev.clientX, y: ev.clientY };
    if (!same) return false;
    this.lastTap = null;
    const ray = this.raycastAt(ev);
    const hit = this.firstPickHit(ray);
    let p = null;
    if (hit && hit.point) p = new THREE.Vector3(hit.point.x, hit.point.y, hit.point.z);
    else {
      const floor = ray.intersectObject(this.ground, false);
      if (floor.length) p = floor[0].point.clone();
    }
    if (!p) return false;
    if (p.y < 0) p.y = 0;
    this.centerOnPoint(p, 300);
    return true;
  }

  // 보는 방향(각도)과 거리는 그대로 두고, 회전 중심만 그 점으로 부드럽게 옮긴다.
  centerOnPoint(p, dur) {
    if (!p || !this.controls || !this.camera) return false;
    const off = new THREE.Vector3().subVectors(this.camera.position, this.controls.target);
    const d = off.length();
    if (!(d > 1e-4)) return false;
    if (this.controls.target.distanceTo(p) < 1e-3) return false;
    const t1 = p.clone();
    const p1 = t1.clone().add(off);
    // 지면(0m) 아래로 내려가지 않게 — 카메라가 바닥 밑에서 보지 않게.
    if (p1.y < 0.5) { const lift = 0.5 - p1.y; p1.y += lift; t1.y += lift; }
    this.camAnim = {
      p0: this.camera.position.clone(), p1,
      t0: this.controls.target.clone(), t1,
      start: performance.now(), dur: dur == null ? 300 : dur,
    };
    return true;
  }

  handleCanvasTap(ev) {
    // 손 그리기 중에는 한 손가락 탭이 그리기 시작점이 된다 — 선택으로 새지 않게 한다.
    if (this.handMode) return;
    // 👆👆 두 번 톡 — 누른 곳을 회전·확대의 중심으로 부드럽게 옮긴다 (v115).
    //  배관·부속 코앞까지 파고들어 본 뒤 그 자리를 중심으로 돌려 보게 한다(화면 방향·거리는 그대로).
    if (this.tryDoubleTapCenter(ev)) return;
    // 🎯 직선 맞춤 (v146) — 탭한 다른 배관·부속의 중심선·포트 축에 고른 것을 0.0mm 일직선으로.
    if (this.pickAlignMode) { this.tryPickAlignAt(ev); return; }
    // 🎯 이쪽 보게 돌리기 (v148) — 탭한 대상 쪽으로 티 분기·외벽 부속 바깥 방향을 돌린다.
    if (this.pickAimId) { this.tryPickAimAt(ev); return; }
    // 🔗 잇기 모드 — 탭한 접속구(티·노즐·배관 끝)까지 커서에서 바로 배관을 연결한다.
    // (속성 창이 열려 있어도 잇기 탭은 그대로 동작해야 한다)
    if (this.linkMode) { this.tryLinkAt(ev); return; }
    // ☑️ 여러 개 선택 — 3D에서 톡톡 누를 때마다 선택에 더하고 빼며(속성 창은 닫지 않는다).
    if (this.multiMode) { this.tapMulti(ev); return; }
    // 열려 있는 창(도구 서랍·속성 창)은 3D 도면을 톡 누르면 먼저 닫는다 — 도면이 가려지지 않게.
    if (this.closeCoveringPanel()) return;
    const ray = this.raycastAt(ev);

    if (this.drawMode) {
      const hits = ray.intersectObject(this.ground, false);
      if (hits.length) this.addDraftPoint(hits[0].point);
      return;
    }

    // 장비 노즐 끝을 직접 눌렀으면 그 노즐에서 이어 그린다 — 본체를 눌러 기본 노즐로
    // 잡히던 자리(노즐 목이 본체 픽에 걸리는 자리)도 노즐 터치가 먼저 가져간다.
    // v80 — 다만 손가락이 실제로 맞은 앞쪽 물체를 먼저 구해 두고, 그보다 뒤에 있는(가려진)
    // 노즐은 탭을 가져가지 못하게 한다. 눈앞의 엘보를 눌렀는데 뒤쪽 장비의 접합면이
    // 선택되던 문제(2026-11-27 제보). 가려진 노즐이면 아래 firstHit 로 넘어간다.
    const firstHit = this.firstPickHit(ray);
    const noz = this.nozzlePickAt(ev, 32, firstHit);
    if (noz) { this.selectNozzle(noz.id, noz.nozzle); return; }
    if (firstHit) {
      // 니쁠(장니플) — 맞은 점이 니쁠 몸통 주변이면 그 니쁠을 먼저 고른다 (v96).
      //  · 위에 달린 밸브·유니온처럼 니쁠 끝보다 바깥에 있는 것은 판정 밖(along)이라 안 걸린다.
      //  · 소켓 노즐 끝을 직접 누른 경우는 아래 nozzlePickAt이 가져간다.
      const npl = this.nippleHitAt(firstHit.point);
      if (npl && !(firstHit.kind === 'equipment' && firstHit.id === npl.id)) {
        this.select('equipment', npl.id);
        return;
      }
      // 끼인 플랜지 — 레이가 맞은 점이 따로 놓인 플랜지의 판 위면 그 플랜지를 고른다 (v93)
      const fl = this.flangeHitAt(firstHit.point);
      if (fl && !(firstHit.kind === 'equipment' && firstHit.id === fl.id)) {
        this.select('equipment', fl.id);
        return;
      }
      // v115 — 톡 누른 그 자리를 회전·확대 중심으로 먼저 삼는다(화면은 그대로).
      //  카메라 맞춤(focusSelectedInView)이 이 중심을 보고 거리·방향을 잡게 순서를 앞에 둔다.
      if (firstHit.point) this.pivotOnPoint(firstHit.point);
      this.select(firstHit.kind, firstHit.id, firstHit.point);
      return;
    }
    // 작은 밸브·피팅은 정확한 광선이 빗나가기 쉬우므로 화면 32px 안에서 가장 가까운 것을 고른다.
    const near = this.nearestPick(ev, 32);
    if (near) { this.select(near.kind, near.id); return; }
    // 아무것도 없는 바닥을 톡 누르면 — 선택을 풀고 커서를 그 자리로 옮겨 새 그림을 시작한다.
    // (2026-11-25 사용자 요청: "그리던 중 다른 곳에서 다른 그림을 시작하려면")
    const floor = ray.intersectObject(this.ground, false);
    if (floor.length) {
      this.clearSelection();
      const p = floor[0].point;
      const nx = Math.round(p.x * 10) / 10;   // 0.1m 격자에 맞춘다
      const nz = Math.round(p.z * 10) / 10;
      this.lastDirV = null;                    // 새 시작 — 앞 배관 방향으로 엘보가 붙지 않게
      this.setCmdCursor({ x: nx, y: this.cmdCursor.y, z: nz }, true);
      this.toast(`새 시작점으로 커서를 옮겼습니다 · (${fmt(nx)}, ${fmt(this.cmdCursor.y)}, ${fmt(nz)})m`);
      return;
    }
    this.clearSelection();
  }

  // ☑️ 여러 개 선택 중의 3D 탭 — 누른 것을 선택에 더하거나 빼고, 빈 바닥을 누르면 그만 고른다.
  // 속성 창은 닫지 않는다(닫히면 개수를 확인하며 고를 수 없다).
  tapMulti(ev) {
    if (!this.root) return;
    const ray = this.raycastAt(ev);
    const hits = this.raycastVisible(ray);
    for (const h of hits) {
      let o = h.object;
      while (o && o !== this.root) {
        if (o.userData && o.userData.pick) {
          this.toggleMulti(o.userData.pick.kind, o.userData.pick.id);
          return;
        }
        o = o.parent;
      }
    }
    // 작은 밸브·피팅은 정확한 광선이 빗나가기 쉬우므로 화면 32px 안 가장 가까운 것을 고른다.
    const near = this.nearestPick(ev, 32);
    if (near) { this.toggleMulti(near.kind, near.id); return; }
    // 빈 바닥 — 다중 선택을 그만두고 속성 창을 닫는다.
    this.clearSelection();
  }

  onKey(e) {
    const tag = (e.target && e.target.tagName) || '';
    const typing = /INPUT|SELECT|TEXTAREA/.test(tag);
    if (e.key === 'Escape') {
      // v157 — 🧮 오프셋 계산기가 열려 있으면 먼저 닫는다
      if (this.offsetCalc && this.offsetCalc.isOpen()) { this.offsetCalc.close(); return; }
      if (!$('#modalRoot').hidden) { this.closeModal(); return; }
      if (this.mode !== '3d' && this.twoD && (this.twoD.drawMode || this.twoD.anchor)) {
        this.twoD.setDrawMode(false); this.twoD.anchor = null; this.twoD.schedule(); return;
      }
      if (this.handMode) { this.setHandMode(false); return; }
      if (this.pickAlignMode) { this.cancelPickAlign(); return; }
      if (this.pickAimId) { this.cancelPickAim(); return; }
      if (this.drawMode) { this.setDrawMode(false); return; }
      if (this.selection) { this.clearSelection(); return; }
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z' && !typing) {
      e.preventDefault();
      this.undo();
    }
  }

  resize() {
    const el = $('#viewport');
    const w = el.clientWidth || 1;
    const h = el.clientHeight || 1;
    // v143 — 조작 중 동적 해상도 상태를 지키며 크기 변경
    const pr = this._manipActive ? this.activePixelRatio() : this.basePixelRatio();
    this._pixelRatio = pr;
    this.renderer.setPixelRatio(pr);
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    if (this.twoD) this.twoD.resize();
    if (this.twoD) this.positionTwoPad();   // v134 — 창 크기가 바뀌면 2D 바 자리도 다시
    this.invalidateOverlay();       // v143 — 레이어 픽셀 크기가 바뀌면 라벨 겹침을 다시 계산
    this.markDirty();               // v142 — 크기가 바뀌면 잠든 3D 루프를 깨워 바로 다시 그린다
  }

  // ── v142 — On-Demand 3D 렌더링 (정지 화면 배터리 절전, `#48900`) ──────────────
  //  예전에는 화면을 만지지 않고 가만히 보고만 있어도 1초에 60번 updateCmdMarker·updateDims·
  //  updateMemos·renderer.render 를 그대로 돌려 모바일 GPU·CPU·배터리를 계속 썼다.
  //  이제 화면이 바뀔 일이 있을 때만(깨어 있을 때만) 한 프레임을 그리고,
  //  마지막 움직임 뒤 IDLE_GRACE_MS(0.4초) 동안 아무 변화가 없으면 루프 자체를 끈다.
  //  · 깨우기: markDirty() — OrbitControls change · 캔버스 포인터/휠 · UI 클릭/입력 ·
  //    장면·치수·말풍선 수정(refreshScene/refreshDims/refreshMemos/refreshHighlight) ·
  //    resize · setMode · setCadView · setView · camAnim 등.
  //  · 잠들 때: tick3d 가 다음 틱에 setAnimationLoop(null) 을 불러 rAF 를 취소한다.
  //  · captureView(컷 담기·인쇄) 는 기존처럼 그 자리에서 바로 render() 하므로 영향 없다.
  markDirty() {
    this._dirty = true;
    this._activeUntil = performance.now() + (this.IDLE_GRACE_MS || 400);
    if (this._tick && !this._loopOn) {
      this._loopOn = true;
      this.renderer.setAnimationLoop(this._tick);
    }
  }

  sleep3d() {
    // 지금 프레임의 onAnimationFrame 이 끝나고 다음 rAF 예약까지 끝난 뒤에 취소해야 확실히 멈춘다.
    if (this._sleepTimer) return;
    this._sleepTimer = setTimeout(() => {
      this._sleepTimer = 0;
      if (this._loopOn) return;            // 그 사이 다시 깼다
      this.renderer.setAnimationLoop(null);
    }, 0);
  }

  loop() {
    this._tick = () => this.tick3d();
    this._dirty = true;
    this._loopOn = true;
    this._activeUntil = performance.now() + (this.IDLE_GRACE_MS || 400);
    this._stableUntil = performance.now() + 1000;   // 첫 로드 후 안정화 구간(약 1초)
    this._overlayDirty = true;
    this._ovCam = null;
    this.renderer.setAnimationLoop(this._tick);
  }

  // ── v143 — 프레임 비용 최적화 훅 ──────────────────────────────────────────
  //  · 그림자 맵: 씬이 바뀔 때만 한 번(refreshScene · applyFocusView → markShadowDirty)
  //  · 레이캐스트: raycastNearest(정렬 없음) · surfaceAhead(중심 1발) · anchorOrbitTarget 스로틀
  //  · 라벨 갱신: 카메라·내용이 바뀐 프레임에만(tick3d) + 좌표가 같으면 style 쓰기 생략
  //  · 동적 해상도: 드래그·휠 중에는 ACTIVE_PIXEL_RATIO(1.5) 이하, 멈추면 기기 DPR(최대 2)로 복원
  markShadowDirty() {
    if (this.renderer && this.renderer.shadowMap) this.renderer.shadowMap.needsUpdate = true;
  }

  invalidateOverlay() {
    this._overlayDirty = true;
  }

  basePixelRatio() {
    return Math.min(2, window.devicePixelRatio || 1);
  }

  activePixelRatio() {
    return Math.min(this.basePixelRatio(), this.ACTIVE_PIXEL_RATIO || 1.5);
  }

  setRenderPixelRatio(pr) {
    if (!this.renderer) return false;
    if (pr === this._pixelRatio) return false;
    this._pixelRatio = pr;
    // setPixelRatio 는 캔버스 버퍼 크기만 다시 잡는다(CSS 크기는 그대로) — 같은 틱에서 바로 다시 그린다.
    this.renderer.setPixelRatio(pr);
    return true;
  }

  // 드래그·휠·핀치가 들어오면 조작 중 표시 + 낮은 픽셀 비율로 전환
  noteManip() {
    this._manipUntil = performance.now() + (this.MANIP_IDLE_MS || 160);
    this._manipActive = true;
    const lo = this.activePixelRatio();
    if (this._pixelRatio !== lo) this.setRenderPixelRatio(lo);
  }

  // v143 — 직전 라벨 갱신 때와 카메라(위치·타겟·회전)가 달라졌는가
  //  OrbitControls 감쇠가 스스로 멈추는 기준(약 1mm)과 맞춘다 — 관성이 끝나면 바로 잠들고 해상도도 복원된다.
  overlayCamMoved() {
    const cam = this.camera;
    const c = this.controls;
    if (!cam || !c || !this._ovCam) return true;
    const s = this._ovCam;
    return s.p.distanceToSquared(cam.position) > 1e-6
      || s.t.distanceToSquared(c.target) > 1e-6
      || (1 - Math.abs(s.q.dot(cam.quaternion))) > 1.25e-7
      || Math.abs((s.zoom || 1) - (cam.zoom || 1)) > 1e-6;
  }

  syncOverlayCam() {
    const cam = this.camera;
    const c = this.controls;
    const s = this._ovCam || (this._ovCam = { p: new THREE.Vector3(), t: new THREE.Vector3(), q: new THREE.Quaternion(), zoom: 1 });
    s.p.copy(cam.position); s.t.copy(c.target); s.q.copy(cam.quaternion); s.zoom = cam.zoom || 1;
  }

  tick3d() {
    const now = performance.now();
    // 깨어 있을 조건: 수정 표시(dirty) · 자동 카메라 애니메이션 · 방금까지의 조작(유예) · 첫 로드 안정화
    const awake = this._dirty || !!this.camAnim || !!this.pinchPivotAnim
      || now < (this._activeUntil || 0) || now < (this._stableUntil || 0);
    if (!awake) {
      this._loopOn = false;
      this.sleep3d();
      return;
    }
    this._dirty = false;
    this.updateCamAnim();
    this.stepOrbit();          // v115 — 확대·화면 이동(가까이 붙어도 시원하게)
    // v129 — 확대가 멈춘 뒤(0.6초 · 12프레임) 중심을 시선 앞쪽으로 다시 펴 둔다(손을 떼고
    //  돌릴 때 눈앞 물체를 축으로 돌도록). 조작 중이거나 천천히 확대하는 중에는 건드리지 않는다.
    if (this._zoomAt) {
      this._zoomIdle = (this._zoomIdle || 0) + 1;
      if (this._zoomIdle >= 12 && performance.now() - this._zoomAt > 600
        && !(this._ptr && this._ptr.size)) {
        this._zoomAt = 0;
        this._zoomIdle = 0;
        this.settleOrbitTarget();
      }
    }
    // v129 — 이 프레임 끝의 카메라 자리를 남긴다(다음 프레임에서 '확대·축소로 움직였는지' 판단).
    if (this.orbitPPrev) { this.orbitPPrev.copy(this.camera.position); this._orbitHasP = true; }
    // v143 — 카메라가 실제로 바뀐 프레임, 또는 씬·치수·메모·선택·명령 커서가 바뀐 프레임에만
    //  라벨·커서 레이어를 갱신한다(가만히 있는 프레임에서 헛되게 DOM·겹침 계산을 돌리지 않는다).
    const camMoved = this.overlayCamMoved();
    if (camMoved || this._overlayDirty) {
      this._overlayDirty = false;
      this.syncOverlayCam();
      this.updateCmdMarker();   // 커서 위치·크기·링 방향·표시 규칙
      this.updateAxisLabelScale();
      this.updateDims();
      this.updateMemos();
      // 정렬 배지는 카메라를 돌려도 그 3D 자리를 따라간다(v76).
      if (this.alignBadgeAt) this.placeAlignBadge();
      // 방금 그은 구간의 치수 창은 배관을 따라간다 — 화면을 돌려도 자리를 잃지 않는다.
      if (this.handDimItem) this.positionHandDim();
    }
    // v143 — 감쇠 관성(damping 0.075)으로 카메라가 아직 움직이는 중이면 잠들지 않고 계속 그린다.
    //  완전히 멈추면 이 갱신이 멈추고, 유예 시간이 지난 뒤 sleep3d() 로 절전에 들어간다.
    if (camMoved) this._activeUntil = Math.max(this._activeUntil || 0, now + (this.IDLE_GRACE_MS || 400));
    // v143 — 조작 중 동적 해상도: 손을 떼고 관성까지 멈추면 기기 픽셀 비율(최대 2)로 복원한다.
    if (this._pixelRatio !== this.basePixelRatio()) {
      const pointerDown = !!(this._ptr && this._ptr.size);
      const busy = pointerDown || !!this.camAnim || now < (this._manipUntil || 0) || camMoved;
      if (!busy) {
        this._manipActive = false;
        this.setRenderPixelRatio(this.basePixelRatio());
      }
    }
    // 2D 모드에서는 3D를 다시 그리지 않는다 — 2D 캔버스가 위를 덮고 있어 보이지도 않는다.
    // (저사양 폰에서 배터리·발열을 아끼고, 모드 전환 때 한 번만 새로 그린다)
    if (this.mode !== '3d') return;
    this.renderer.render(this.scene, this.camera);
  }

  // ── 📐 2D 평면 · 2D P&ID 모드 (v101) ────────────────────────────────
  // 3D와 같은 state 를 직교 화면에 그린다 — 2D에서 그린 배관이 곧바로 3D 입체가 되고,
  // 3D에서 고친 것도 2D에 그대로 나타난다. 화면은 겹쳐 두고 한쪽만 보여 준다(WebGL 유지).
  setupTwoD() {
    this.mode = '3d';
    this.twoD = new TwoD(this);
    this.twoD.attach();
    this.twoD.fit();

    $$('#modeBar .mb-btn').forEach((b) => b.addEventListener('click', () => this.setMode(b.dataset.mode)));
    const on = (sel, ev, fn) => { const el = $(sel); if (el) el.addEventListener(ev, fn); };
    on('#twoDraw', 'click', () => this.twoD.setDrawMode(!this.twoD.drawMode));
    on('#twoOrtho', 'click', () => {
      this.twoD.ortho = !this.twoD.ortho;
      this.toast(this.twoD.ortho ? '직교 — 가로·세로로만 그립니다' : '자유각 — 45° 대각선도 그립니다', { timeout: 1400 });
      this.updateTwoBar();
    });
    on('#twoSnap', 'click', () => {
      this.twoD.snapOn = !this.twoD.snapOn;
      this.toast(this.twoD.snapOn ? '끝점·장비·격자에 붙습니다' : '끝 맞춤 꺼짐', { timeout: 1400 });
      this.updateTwoBar();
    });
    on('#twoFit', 'click', () => this.twoD.fit());
    // v140 — 2D에서도 📐 CAD 뷰 토글 (3D 보기 바는 2D에서 숨겨지므로 2D 도구 바에 따로 둔다).
    on('#twoCadView', 'click', () => this.setCadView(!this.cadView));

    // ── 2D 보기 방향(평면·정면·측면) + 방향 조이스틱 (v103) ──────────────
    $$('#twoViews [data-view]').forEach((b) => b.addEventListener('click', () => {
      this.twoD.setView(b.dataset.view);
      requestAnimationFrame(() => this.twoD.fit());
      const v = b.dataset.view;
      const T = {
        top: '평면(TOP) — 가로 X · 세로 Z',
        front: '정면(FRONT) — 가로 X · 세로 높이(EL)',
        side: '측면(SIDE) — 가로 Z · 세로 높이(EL)',
        'iso-l': '좌대각(ISO) — 왼쪽 위에서 본 등각',
        'iso-r': '우대각(ISO) — 오른쪽 위에서 본 등각',
      };
      this.toast(`📐 ${T[v] || T.top}`, { timeout: 1800 });
      this.updateTwoBar();
    }));
    $$('#twoPad [data-tpdir]').forEach((b) => b.addEventListener('click', () => {
      const [du, dv] = b.dataset.tpdir.split(':').map(Number);
      if (!this.twoD.padTap(du, dv)) {
        this.toast('여기서는 그을 수 없습니다 — 화면을 한 번 톡 누르거나 배관 끝에서 다시 누르세요', { type: 'err', timeout: 1800 });
      }
    }));
    // v104 — 길이 칩은 없어졌다(방향키 한 칸 = 1,000mm 고정). 명령창으로 길이를 바꾼다.
    on('#twoPadUndo', 'click', () => this.undo());
    on('#twoDims', 'click', () => {
      this.twoD.showDims = !this.twoD.showDims;
      this.toast(this.twoD.showDims ? '📏 치수선 표시' : '치수선 숨김', { timeout: 1200 });
      this.updateTwoBar();
      this.twoD.schedule();
    });
    on('#twoZin', 'click', () => this.twoD.zoomAt(...[this.twoD.size().w / 2, this.twoD.size().h / 2], 1.25));
    on('#twoZout', 'click', () => this.twoD.zoomAt(...[this.twoD.size().w / 2, this.twoD.size().h / 2], 0.8));
    on('#twoElDown', 'click', () => this.twoD.setEl(Math.max(0, this.twoD.el - 0.1)));
    on('#twoElUp', 'click', () => this.twoD.setEl(this.twoD.el + 0.1));
    const elIn = $('#twoEl');
    if (elIn) {
      elIn.value = String(Math.round(this.twoD.el * 1000));
      const applyEl = () => {
        const v = parseFloat(String(elIn.value).replace(/[^0-9.\-]/g, ''));
        if (Number.isFinite(v)) this.twoD.setEl(v / 1000);
      };
      elIn.addEventListener('change', applyEl);
      elIn.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); applyEl(); elIn.blur(); } });
    }
    // 참조 DXF 도면 조절
    const bindRef = (sel, ev, key, scale) => {
      const el = $(sel);
      if (!el) return;
      el.addEventListener(ev, () => {
        const ref = this.state.dxfRef;
        if (!ref) return;
        const v = parseFloat(el.value);
        if (!Number.isFinite(v)) return;
        ref[key] = scale ? v : v;
        ref.rev = (ref.rev || 0) + 1;
        this.updateRefLabels();
        this.refreshScene();
      });
    };
    bindRef('#refOpacity', 'input', 'opacity');
    bindRef('#refScale', 'input', 'scale');
    bindRef('#refX', 'change', 'x');
    bindRef('#refZ', 'change', 'z');
    bindRef('#refRot', 'input', 'rot');
    on('#refVisible', 'change', () => {
      const ref = this.state.dxfRef; if (!ref) return;
      ref.visible = !!$('#refVisible').checked;
      ref.rev = (ref.rev || 0) + 1;
      this.refreshScene();
    });
    on('#refClear', 'click', () => this.clearDxfRef());
    on('#refFit', 'click', () => this.fitDxfRef());

    // CAD 입출력
    on('#dxfInBtn', 'click', () => { const f = $('#dxfFile'); if (f) f.click(); });
    on('#dxfOutBtn', 'click', () => gateOutput('DXF 내보내기', () => this.dxfExport()));
    on('#dwgInBtn', 'click', () => this.dwgImportPick());
    on('#dwgOutBtn', 'click', () => gateOutput('DWG 내보내기', () => this.dwgExport()));
    const dxfFile = $('#dxfFile');
    if (dxfFile) {
      dxfFile.addEventListener('change', () => {
        const f = dxfFile.files && dxfFile.files[0];
        dxfFile.value = '';
        this.dxfImport(f);
      });
    }
    const dwgFile = $('#dwgFile');
    if (dwgFile) {
      dwgFile.addEventListener('change', () => {
        const f = dwgFile.files && dwgFile.files[0];
        dwgFile.value = '';
        this.dwgImport(f);
      });
    }
    // 2D DWG 입력이 있으면 그대로 전용 파일 선택창을 연다
    const dwgPick = $('#dwgFilePick');
    if (dwgPick) dwgPick.addEventListener('change', () => {
      const f = dwgPick.files && dwgPick.files[0];
      dwgPick.value = '';
      this.dwgImport(f);
    });
    this.updateRefPanel();

    // 저장된 모드를 되살린다
    let saved = null;
    try { saved = localStorage.getItem('smilePiping3D.mode'); } catch (e) { /* ignore */ }
    this.setMode(['3d', 'plan', 'pid'].includes(saved) ? saved : '3d', true);
  }

  setMode(mode, quiet) {
    const m = ['3d', 'plan', 'pid'].includes(mode) ? mode : '3d';
    this.mode = m;
    const vp = $('#viewport');
    if (vp) {
      vp.classList.toggle('mode-2d', m !== '3d');
      vp.classList.toggle('mode-plan', m === 'plan');
      vp.classList.toggle('mode-pid', m === 'pid');
    }
    document.body.classList.toggle('mode-2d', m !== '3d');
    $$('#modeBar .mb-btn').forEach((b) => {
      const act = b.dataset.mode === m;
      b.classList.toggle('active', act);
      b.setAttribute('aria-pressed', act ? 'true' : 'false');
    });
    const bar = $('#twoBar');
    if (bar) bar.hidden = m === '3d';
    if (this.twoD) {
      this.twoD.setMode(m === 'pid' ? 'pid' : 'plan');
      // 2도 캔버스는 표시될 때만 크기를 잴 수 있다 — 보이게 된 다음 프레임에 맞춘다.
      if (m === '3d') this.twoD.schedule();
      else requestAnimationFrame(() => { this.twoD.fit(); this.positionTwoPad(); });
    }
    if (m !== '3d' && this.handMode) this.setHandMode(false, true);
    if (m !== '3d' && this.pickAlignMode) this.cancelPickAlign(true);
    if (m !== '3d' && this.pickAimId) this.cancelPickAim(true);
    try { localStorage.setItem('smilePiping3D.mode', m); } catch (e) { /* ignore */ }
    this.updateTwoBar();
    this.positionTwoPad();
    this.resize();
    this.updateAxisGuides();        // v146 — 2D·P&ID에서는 가상 연장선을 숨긴다
    this.markDirty();               // v142 — 모드 전환(2D↔3D) → 잠든 3D 루프를 깨운다
    if (!quiet) {
      this.toast(m === '3d' ? '🧊 3D 모드'
        : (m === 'plan' ? '📐 2D — 평면·정면·측면·좌대각·우대각으로 보고, 방향 키로 톡톡 그으세요'
          : '📋 P&ID — 2D 평면 그대로, 선·기호·길이 치수 · 아래 평면·정면·측면·대각과 방향키로 그으세요'), { timeout: 2400 });
    }
  }

  updateTwoBar() {
    const two = this.twoD;
    if (!two) return;
    const b = $('#twoDraw');
    if (b) {
      b.classList.toggle('draw', !!two.drawMode);
      b.classList.toggle('active', two.drawMode);
      b.setAttribute('aria-pressed', two.drawMode ? 'true' : 'false');
    }
    const el = $('#twoEl');
    if (el && document.activeElement !== el) el.value = String(Math.round(two.el * 1000));
    const elL = $('#twoElLabel');
    if (elL) elL.textContent = `EL ${fmtSigned(two.el)}`;
    const o = $('#twoOrtho');
    if (o) { o.classList.toggle('active', two.ortho); o.setAttribute('aria-pressed', two.ortho ? 'true' : 'false'); }
    const s = $('#twoSnap');
    if (s) { s.classList.toggle('active', two.snapOn); s.setAttribute('aria-pressed', two.snapOn ? 'true' : 'false'); }
    const d = $('#twoDims');
    if (d) { d.classList.toggle('active', two.showDims); d.setAttribute('aria-pressed', two.showDims ? 'true' : 'false'); }
    const cv = $('#twoCadView');
    if (cv) {
      const on = !!this.cadView;
      cv.classList.toggle('active', on);
      cv.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    const hint = $('#twoHint');
    if (hint) {
      const vName = two.view === 'front' ? '정면' : two.view === 'side' ? '측면'
        : two.view === 'iso-l' ? '좌대각' : two.view === 'iso-r' ? '우대각' : '평면';
      const axis = two.view === 'front' ? '가로 X · 세로 높이(EL)'
        : two.view === 'side' ? '가로 Z · 세로 높이(EL)'
          : two.view === 'top' ? '가로 X · 세로 Z · 높이는 EL 입력' : 'X·Z 대각 · 높이는 EL 입력';
      hint.textContent = this.mode === 'pid'
        ? `P&ID ${vName} — 단선·기호·길이 치수 · ${axis}`
        : `${vName} — ${axis}`;
    }
    $$('#twoViews [data-view]').forEach((b) => {
      const on = b.dataset.view === two.view;
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    this.positionTwoPad();
  }

  /** 2D 조이스틱을 2D 도구 바 **바로 위**에 붙인다 — 겹침 0px (v103 · P&ID도 v106부터) */
  positionTwoPad() {
    const pad = $('#twoPad');
    const bar = $('#twoBar');
    if (!pad || !bar) return;
    if (this.mode !== 'plan' && this.mode !== 'pid') {
      pad.style.bottom = '';
      document.body.classList.remove('two-sheet');
      return;
    }
    this.layoutTwoBars();
    const host = pad.parentElement.getBoundingClientRect();
    const br = bar.getBoundingClientRect();
    if (!br.height) return;
    const gap = Math.max(0, host.bottom - br.top) + 8;
    pad.style.bottom = `${Math.round(gap)}px`;
  }

  /**
   * v134 — 2D 하단 바(#twoBar·#twoPad)가 왼쪽 도구 패널(#drawer)·오른쪽 속성 패널(#props)을
   *  가로질러 덮지 않게 한다. 넓은 화면(>860px): 두 패널 사이의 빈 폭에만 바를 놓는다
   *  (전에는 twoPad 가 left:8·right:8 전폭이라 서랍 하단 버튼 위를 덮었고, twoBar 중심도 서랍에 걸렸다).
   *  모바일(≤860px): 서랍·속성 창이 바텀 시트로 열리면 2D 바를 잠시 숨긴다(body.two-sheet).
   */
  layoutTwoBars() {
    const bar = $('#twoBar');
    const pad = $('#twoPad');
    if (!bar || !pad) return;
    const vw = window.innerWidth || 0;
    const clearWide = () => {
      ['left', 'right', 'maxWidth', 'width', 'transform', 'marginLeft', 'marginRight'].forEach((k) => { bar.style[k] = ''; });
      ['left', 'right', 'maxWidth'].forEach((k) => { pad.style[k] = ''; });
    };
    if (vw <= 860) {
      clearWide();
      const drawer = $('#drawer');
      const props = $('#props');
      const sheetOpen = (drawer && drawer.classList.contains('open')) || (props && !props.hidden);
      document.body.classList.toggle('two-sheet', !!sheetOpen);
      return;
    }
    document.body.classList.remove('two-sheet');
    const visBox = (el) => {
      if (!el) return null;
      const st = getComputedStyle(el);
      if (st.display === 'none' || st.visibility === 'hidden' || el.hidden) return null;
      const q = el.getBoundingClientRect();
      if (q.width < 40 || q.height < 40) return null;
      if (q.bottom <= 0 || q.top >= window.innerHeight || q.right <= 0 || q.left >= vw) return null;
      return q;
    };
    const dw = visBox($('#drawer'));
    const pr = visBox($('#props'));
    const pp = visBox($('#printPanel'));
    const l = dw ? Math.max(8, Math.round(dw.right + 10)) : 8;
    let r = pr ? Math.min(vw - 8, Math.round(pr.left - 10)) : vw - 8;
    // v136 — 인쇄·컷 패널이 오른쪽에 떠 있으면(접어 둔 한 줄이어도) 그 왼쪽까지만 쓴다.
    //  예전에는 높이 40px 미만인 패널을 visBox 가 걸러, 펼친 패널이 하단 바 위까지 내려오면
    //  바·조이스틱이 패널 안의 저장/인쇄 버튼을 가렸다. 이제 패널이 화면 오른쪽 절반에 있으면
    //  높이와 무관하게 그 왼쪽 여백 10px 까지 비운다.
    if (pp && pp.left > vw * 0.4) r = Math.min(r, Math.round(pp.left - 12));
    // 왼쪽·오른쪽 패널 사이가 좁아도 바가 패널 위로 넘어가지 않게 — 남는 폭에 맞춘다(최소 120px).
    r = Math.max(l + 120, Math.min(r, vw - 8));
    const avail = Math.max(120, r - l);
    pad.style.left = `${l}px`;
    pad.style.right = `${Math.max(0, vw - r)}px`;
    pad.style.maxWidth = `${avail}px`;
    // 두 패널 사이 빈 폭에서 가운데 정렬 — left/right 를 양쪽 다 묶고 margin auto + fit-content
    bar.style.left = `${l}px`;
    bar.style.right = `${Math.max(0, vw - r)}px`;
    bar.style.marginLeft = 'auto';
    bar.style.marginRight = 'auto';
    bar.style.width = 'fit-content';
    bar.style.maxWidth = `${Math.min(720, Math.max(120, avail - 4))}px`;
    bar.style.transform = 'none';
  }

  // ── DXF · DWG 입출력 ─────────────────────────────────────────────────
  // v140 — 버튼을 눌렀는데 아무 일도 없어 보이지 않게:
  //  ① 도면을 만들다 실패하면 안내 토스트  ② 결과 안내를 먼저 띄우고  ③ Blob → data: URL 순으로 내려받기
  //  ④ 내려받기가 막힌 환경에서는 다시 시도·내용 복사 안내 창(안드로이드 WebView는 Downloads에 저장).
  dxfExport(modeHint) {
    const mode = modeHint || (this.mode === 'pid' ? 'pid' : 'plan');
    const view = this.twoD ? this.twoD.view : 'top';
    // 2D 화면의 `📏 치수` 상태와 **보는 방향(평면·정면·측면)**을 그대로 따른다.
    const opt = { selId: null, dimAll: this.twoD ? this.twoD.showDims : this.dimMode === 'all', view };
    let sheet = null, txt = '', name = '';
    try {
      sheet = mode === 'pid' ? buildPid(this.state, opt) : buildPlan(this.state, opt);
      if (!sheet.prims.length) {
        this.toast('내보낼 도면이 없습니다 — 배관이나 장비를 먼저 그려 주세요', { type: 'err' });
        return false;
      }
      txt = toDXF(sheet.prims, { title: this.state.name });
      const base = String(this.state.name || '이지배관').replace(/[\\/:*?"<>|\s]+/g, '-');
      const tag = mode === 'pid' ? 'PANDID' : (view === 'front' ? '2D정면' : view === 'side' ? '2D측면' : '2D평면');
      name = `${base}-${tag}.dxf`;
    } catch (e) {
      console.warn('DXF 내보내기 실패', e);
      this.toast('DXF를 만들지 못했습니다 — 다시 시도하거나 잠시 후 이용해 주세요', { type: 'err' });
      return false;
    }
    // v141 — 내보내기 직전에 파일 이름을 묻는다(기본 이름을 미리 채워 둠 — 그대로 저장해도 됨).
    this.askSaveName({
      title: '📤 DXF 내보내기', def: name, ext: 'dxf', okText: '저장',
      hint: 'AutoCAD·캐디안에서 바로 열리는 표준 도면 파일입니다.',
      onOk: (fname) => {
        // 결과 안내를 먼저 띄우고 파일을 내려받는다 — 다운로드가 가려져도 화면에 결과가 남는다.
        this.toast(`📤 DXF 내보냄 — ${fname} (도형 ${sheet.prims.length}개 · AutoCAD·캐디안에서 바로 열립니다)`, { timeout: 3200 });
        const ok = this.saveDxfFile(fname, txt);
        if (!ok) this.showDxfFallback(fname, txt);
      },
    });
    return true;
  }

  /** DXF 파일을 내려받는다 — Blob URL, 실패하면 data: URL. 성공하면 true. */
  saveDxfFile(name, txt) {
    const fire = (href) => {
      try {
        const a = document.createElement('a');
        a.href = href;
        a.download = name;
        a.rel = 'noopener';
        document.body.appendChild(a);
        a.click();
        a.remove();
        return true;
      } catch (e) { return false; }
    };
    try {
      if (window.Blob && window.URL && typeof URL.createObjectURL === 'function') {
        const url = URL.createObjectURL(new Blob([txt], { type: 'application/dxf;charset=utf-8' }));
        if (fire(url)) {
          setTimeout(() => { try { URL.revokeObjectURL(url); } catch (e) { /* ignore */ } }, 5000);
          return true;
        }
      }
    } catch (e) { console.warn('DXF Blob 내려받기 실패 — data URL로 다시 시도', e); }
    try { return fire('data:application/dxf;charset=utf-8,' + encodeURIComponent(txt)); } catch (e) { return false; }
  }

  /** 내려받기가 막힌 환경의 안내 창 — 다시 시도·내용 복사. */
  showDxfFallback(name, txt) {
    this.openModal({
      title: '📤 DXF 내려받기 안내',
      body: `<p class="hint">브라우저가 파일 내려받기를 막았을 수 있습니다. <b>다시 시도</b>를 누르거나, 아래 내용을 복사해 메모장·AutoCAD에 붙여넣어 <b>${esc(name)}</b>으로 저장해 주세요.</p>
        <p class="hint">안드로이드 앱에서는 파일이 자동으로 <b>Downloads</b> 폴더에 저장됩니다.</p>
        <textarea id="dxfFallbackText" readonly rows="6" style="width:100%;font-size:10.5px">${esc(String(txt).slice(0, 2000))}</textarea>`,
      actions: [
        { label: '📤 다시 시도', cls: 'accent', onClick: () => { if (this.saveDxfFile(name, txt)) this.toast(`📤 DXF 내보냄 — ${name}`); } },
        { label: '📋 내용 복사', onClick: () => {
          try {
            const ta = document.getElementById('dxfFallbackText');
            if (ta) { ta.select(); document.execCommand('copy'); }
            this.toast('📋 DXF 앞부분을 복사했습니다');
          } catch (e) { this.toast('복사하지 못했습니다 — 직접 선택해 복사해 주세요', { type: 'err' }); }
        } },
        { label: '닫기' },
      ],
    });
  }

  async dxfImport(file) {
    if (!file) return;
    let text = '';
    try {
      // 예전 DXF(AC1015 이하)는 한글이 EUC-KR(CP949)로 들어 있다 — UTF-8로 읽다 깨지면 다시 읽는다.
      const buf = await file.arrayBuffer();
      text = new TextDecoder('utf-8').decode(buf);
      if (text.includes('\uFFFD')) {
        try {
          const kr = new TextDecoder('euc-kr').decode(buf);
          if (!kr.includes('\uFFFD')) text = kr;
        } catch (e) { /* ignore */ }
      }
    } catch (e) { this.toast('파일을 읽지 못했습니다', { type: 'err' }); return; }
    let parsed;
    try { parsed = parseDXF(text, { maxEntities: 8000 }); } catch (e) {
      this.toast('DXF를 해석하지 못했습니다 — ASCII DXF인지 확인해 주세요', { type: 'err' });
      return;
    }
    if (!parsed.prims.length) {
      this.toast('DXF 안에서 그릴 수 있는 선·원·글자를 찾지 못했습니다', { type: 'err' });
      return;
    }
    this.showDxfPreview(parsed, file.name);
  }

  /** DXF(또는 서버가 바꾼 DWG) 미리보기 — 참조 도면으로 깔지, 배관으로 바꿀지 고른다 */
  showDxfPreview(parsed, name, opt) {
    const o = opt || {};
    if (!parsed || !parsed.prims.length) {
      this.toast('도면 안에서 그릴 수 있는 선·원·글자를 찾지 못했습니다', { type: 'err' });
      return;
    }
    this.pendingDxf = { parsed, name };
    const st = parsed.stats;
    const layerRows = parsed.layers.slice(0, 8)
      .map((l) => `<tr><td>${esc(l.name)}</td><td>${l.count}</td></tr>`).join('');
    this.openModal({
      title: o.dwg ? 'DWG 불러오기 — 서버에서 DXF로 변환됨' : 'DXF 불러오기',
      body: `<p class="hint">${esc(name)} — 도형 <b>${parsed.prims.length}</b>개
        (선 ${st.line} · 폴리라인 ${st.polyline} · 원 ${st.circle} · 호 ${st.arc} · 글자 ${st.text})
        ${parsed.truncated ? '<br><b>도형이 많아 앞부분까지만 불러옵니다.</b>' : ''}</p>
        <div class="dxf-layers"><div class="dxf-layers-head"><span>레이어</span><span>도형</span></div>
        <table>${layerRows}</table></div>
        <p class="hint">2D 화면에 <b>참조 도면</b>으로 깔면 스냅해 그릴 수 있고, 크기·이동·투명도를 바꿀 수 있습니다.</p>`,
      actions: [
        { label: '📐 참조 도면', cls: 'accent', onClick: () => this.applyDxfRef(parsed, name) },
        { label: '🔧 배관 변환', onClick: () => this.applyDxfPipes(parsed, name) },
        { label: '취소' },
      ],
    });
  }

  // ── DWG ↔ DXF (서버 변환, v102) ──────────────────────────────────────
  dwgImportPick() {
    const f = $('#dwgFile');
    if (f) { f.click(); return; }
    this.openDwgInfo('import', '이 화면에서 파일 선택을 열 수 없습니다');
  }

  /** .dwg 를 골랐을 때 — 서버에서 DXF로 바꿔 같은 미리보기 화면으로 넘긴다. */
  async dwgImport(file) {
    if (!file) return;
    const name = file.name || 'drawing.dwg';
    if (!/\.dwg$/i.test(name)) {
      this.toast('DWG 파일(.dwg)을 골라 주세요', { type: 'err' });
      return;
    }
    this.toast('📡 DWG를 서버에서 DXF로 변환하는 중…', { timeout: 2600 });
    try {
      const out = await dwgConvert(file, 'dwg2dxf');
      const buf = await out.blob.arrayBuffer();
      let text = new TextDecoder('utf-8').decode(buf);
      if (text.includes('\uFFFD')) {
        try {
          const kr = new TextDecoder('euc-kr').decode(buf);
          if (!kr.includes('\uFFFD')) text = kr;
        } catch (e) { /* ignore */ }
      }
      let parsed;
      try { parsed = parseDXF(text, { maxEntities: 8000 }); } catch (e) {
        this.toast('변환된 DXF를 해석하지 못했습니다', { type: 'err' });
        return;
      }
      this.toast(`DWG → DXF 변환 완료${out.ms ? ` (${(out.ms / 1000).toFixed(1)}초)` : ''}`, { timeout: 2200 });
      this.showDxfPreview(parsed, out.name || name.replace(/\.dwg$/i, '.dxf'), { dwg: true });
    } catch (e) {
      this.openDwgInfo('import', String((e && e.message) || e));
    }
  }

  /** 2D 도면을 DXF로 만든 뒤 서버에서 DWG로 바꿔 내려받는다. */
  async dwgExport() {
    const mode = this.mode === 'pid' ? 'pid' : 'plan';
    const view = this.twoD ? this.twoD.view : 'top';
    const opt = { selId: null, dimAll: this.twoD ? this.twoD.showDims : this.dimMode === 'all', view };
    const sheet = mode === 'pid' ? buildPid(this.state, opt) : buildPlan(this.state, opt);
    if (!sheet.prims.length) {
      this.toast('내보낼 도면이 없습니다 — 배관이나 장비를 먼저 그려 주세요', { type: 'err' });
      return;
    }
    const txt = toDXF(sheet.prims, { title: this.state.name });
    const base = String(this.state.name || '이지배관').replace(/[\\/:*?"<>|\s]+/g, '-');
    const tag = mode === 'pid' ? 'PANDID' : (view === 'front' ? '2D정면' : view === 'side' ? '2D측면' : '2D평면');
    const dxfName = `${base}-${tag}.dxf`;
    // v141 — 파일 이름을 먼저 묻고, 확인한 이름으로 변환 결과를 저장한다(취소하면 변환하지 않는다).
    this.askSaveName({
      title: '📤 DWG 내보내기', def: dxfName.replace(/\.dxf$/i, '.dwg'), ext: 'dwg', okText: '변환 후 저장',
      hint: '서버에서 DXF를 DWG로 바꿔 입력한 이름으로 내려받습니다.',
      onOk: async (chosen) => {
        this.toast('📡 DXF를 서버에서 DWG로 변환하는 중…', { timeout: 2600 });
        try {
          const file = new File([txt], dxfName, { type: 'application/dxf' });
          const out = await dwgConvert(file, 'dxf2dwg');
          this.downloadBlob(chosen, out.blob);
          this.toast(`📤 DWG 내보냄 — ${chosen} (${Math.max(1, Math.round(out.blob.size / 1024))}KB)`
            + (out.ms ? ` · 변환 ${(out.ms / 1000).toFixed(1)}초` : ''), { timeout: 3600 });
        } catch (e) {
          this.openDwgInfo('export', String((e && e.message) || e));
        }
      },
    });
  }

  downloadBlob(name, blob) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 6000);
  }

  dxfRefBox(prims) {
    const b = { min: [Infinity, Infinity], max: [-Infinity, -Infinity] };
    (prims || []).forEach((p) => {
      const pts = p.k === 'l' ? [p.a, p.b]
        : (p.k === 'p' || p.k === 'f') ? p.pts
          : (p.k === 'c' || p.k === 'a') ? [[p.c[0] - p.r, p.c[1] - p.r], [p.c[0] + p.r, p.c[1] + p.r]]
            : [p.p];
      (pts || []).forEach((q) => {
        if (!q || !Number.isFinite(q[0])) return;
        b.min[0] = Math.min(b.min[0], q[0]); b.min[1] = Math.min(b.min[1], q[1]);
        b.max[0] = Math.max(b.max[0], q[0]); b.max[1] = Math.max(b.max[1], q[1]);
      });
    });
    if (!Number.isFinite(b.min[0])) return { min: [0, 0], max: [1, 1] };
    return b;
  }

  applyDxfRef(parsed, name) {
    const b = this.dxfRefBox(parsed.prims);
    const cx = (b.min[0] + b.max[0]) / 2;
    const cz = (b.min[1] + b.max[1]) / 2;
    this.pushUndo('DXF 참조 도면');
    this.state.dxfRef = {
      name: name || 'DXF', rev: 1,
      prims: parsed.prims.map((p) => {
        const q = { ...p };
        delete q.ref; delete q.sel;
        return q;
      }),
      visible: true, opacity: 0.5, snap: true,
      x: cx, z: cz, bx: cx, bz: cz, scale: 1, rot: 0,
      box: [b.min[0], b.min[1], b.max[0], b.max[1]],
    };
    this.refreshScene();
    if (this.mode === '3d') this.setMode('plan');
    this.twoD.fit();
    this.updateRefPanel();
    this.toast(`DXF 참조 도면을 깔았습니다 — ${parsed.prims.length}개 도형 · 투명도·크기·이동을 조절하세요`, { timeout: 3000 });
  }

  applyDxfPipes(parsed, name) {
    const segs = demoteToPipes(parsed, { y: this.twoD ? this.twoD.el : 1.5, bore: this.cmdBore, max: 60 });
    if (!segs.length) {
      this.toast('배관으로 바꿀 선을 찾지 못했습니다', { type: 'err' });
      return;
    }
    this.pushUndo('DXF 배관으로 불러오기');
    const made = segs.map((s) => makePipe({ bore: s.bore, material: this.cmdMaterial, conn: this.cmdConn, points: s.pts, name: '배관' }));
    this.state.pipes.push(...made);
    this.repairJoints(made, []);
    this.state.name = String(name || this.state.name).replace(/\.dxf$/i, '');
    this.rebuild();
    if (this.mode === '3d') this.setMode('plan');
    this.twoD.fit();
    this.toast(`DXF 선을 배관 ${made.length}개로 불러왔습니다 (EL ${fmtSigned(this.twoD.el)})`, { timeout: 3000 });
  }

  clearDxfRef() {
    if (!this.state.dxfRef) return;
    this.pushUndo('DXF 참조 도면 지우기');
    this.state.dxfRef = null;
    this.refreshScene();
    this.updateRefPanel();
    this.toast('DXF 참조 도면을 지웠습니다', { timeout: 1600 });
  }

  fitDxfRef() {
    const ref = this.state.dxfRef;
    if (!ref || !this.twoD) return;
    const b = ref.box || [0, 0, 1, 1];
    const s = Number(ref.scale) || 1;
    ref.scale = 1; ref.rot = 0;
    ref.x = (b[0] + b[2]) / 2; ref.z = (b[1] + b[3]) / 2;
    ref.rev = (ref.rev || 0) + 1;
    this.updateRefLabels();
    this.refreshScene();
    this.twoD.fit();
    if (this.mode === '3d') this.setMode('plan');
    this.toast('참조 도면을 원래 크기·위치로 맞췄습니다', { timeout: 1800 });
  }

  updateRefLabels() {
    const ref = this.state.dxfRef;
    const set = (sel, v) => { const el = $(sel); if (el && document.activeElement !== el) el.value = v; };
    const txt = (sel, v) => { const el = $(sel); if (el) el.textContent = v; };
    if (!ref) { txt('#refOpacityVal', '—'); return; }
    set('#refOpacity', Math.round((ref.opacity == null ? 0.5 : ref.opacity) * 100) / 100);
    set('#refScale', Math.round((ref.scale || 1) * 100) / 100);
    set('#refRot', Math.round(ref.rot || 0));
    set('#refX', Math.round((ref.x || 0) * 100) / 100);
    set('#refZ', Math.round((ref.z || 0) * 100) / 100);
    txt('#refOpacityVal', `${Math.round((ref.opacity == null ? 0.5 : ref.opacity) * 100)}%`);
    txt('#refScaleVal', `${Math.round((ref.scale || 1) * 100)}%`);
    txt('#refRotVal', `${Math.round(ref.rot || 0)}°`);
  }

  updateRefPanel() {
    const ref = this.state.dxfRef;
    const box = $('#refBox');
    const empty = $('#refEmpty');
    if (box) box.hidden = !ref;
    if (empty) empty.hidden = !!ref;
    const name = $('#refName');
    if (name) name.textContent = ref ? String(ref.name || 'DXF').slice(0, 40) : '';
    const vis = $('#refVisible');
    if (vis) vis.checked = ref ? !!ref.visible : true;
    this.updateRefLabels();
  }

  // DWG — 변환 서버(도쿄·LibreDWG)가 답하지 않을 때의 안내. 서버가 살아 있으면 버튼이 바로 변환한다.
  openDwgInfo(kind, reason) {
    const out = kind === 'export';
    this.openModal({
      title: out ? 'DWG로 내보내기' : 'DWG 불러오기',
      body: `<p class="hint">DWG는 AutoCAD의 <b>닫힌(바이너리) 형식</b>이라 앱 안에서 직접 열 수 없습니다.
        그래서 이지배관은 <b>변환 서버(LibreDWG)</b>에 맡겨 DXF로 바꿔 읽고, 내보낼 때도 서버에서 DWG로 바꿉니다.</p>
        ${reason ? `<p class="hint err"><b>지금은 서버에 닿지 못했습니다</b> — ${esc(reason)}</p>` : ''}
        <p class="hint">서버 주소: <code>${esc(dwgApiBase())}</code><br>
        인터넷이 연결되어 있는지 확인한 뒤 다시 시도해 주세요. 당장은 <b>DXF</b>로 주고받아도 됩니다 —
        AutoCAD·캐디안·ZWCAD 모두 DXF를 그대로 열고 저장합니다.</p>`,
      actions: [
        out
          ? { label: '🔁 다시 시도', cls: 'accent', onClick: () => gateOutput('DWG 내보내기', () => this.dwgExport()) }
          : { label: '🔁 다시 시도', cls: 'accent', onClick: () => this.dwgImportPick() },
        out
          ? { label: '📤 DXF로 내보내기', onClick: () => gateOutput('DXF 내보내기', () => this.dxfExport()) }
          : { label: '📂 DXF 불러오기', onClick: () => $('#dxfFile') && $('#dxfFile').click() },
        { label: '닫기' },
      ],
    });
  }

  // ── 🖨️ 도면 인쇄 · 컷 담기 (v81 · A4 가로 v82) ──────
  // 3D 화면을 HTML UI(버튼·조이스틱·명령창) 없이 그대로 담는다 — 캔버스만 그리므로 UI는
  // 애초에 섞이지 않는다. 흰 배경(인쇄 기본)은 **투명 배경으로 렌더 → 흰 종이에 합성**이라
  // 배경이 톤매핑에 눌려 회색으로 뜨지 않고 #ffffff 그대로 나온다. 화면의 어두운 테마는
  // 담는 순간에만 바꿨다가 finally에서 곧바로 되돌리므로 작업 화면은 그대로다.
  // v141 — 숨김 개발자 모드(대표님 전용 · 광고 면제).
  //  왼쪽 위 버전 배지(#appVer)를 2.5초 안에 5번 연속 터치/클릭하면 켜고/끄고,
  //  상태는 localStorage(DEV_AD_FREE_KEY='easypipe_dev_ad_free_v1')에 '1'로 남아 앱을 다시 열어도 유지된다.
  //  일반 사용자 화면에는 어떤 버튼·라벨·힌트도 보여 주지 않는다.
  setupDevMode() {
    const badge = $('#appVer');
    if (!badge) return;
    const WINDOW_MS = 2500;       // 이 시간 안에 이어서 누른 것만 한 번으로 센다
    const TAPS = 5;               // 5번 연속
    let taps = [];
    badge.addEventListener('click', (e) => {
      e.preventDefault();
      const now = performance.now();
      taps = taps.filter((t) => now - t <= WINDOW_MS);
      taps.push(now);
      if (taps.length < TAPS) return;
      taps = [];
      const on = !isDevAdFree();
      try {
        if (on) localStorage.setItem(DEV_AD_FREE_KEY, '1');
        else localStorage.removeItem(DEV_AD_FREE_KEY);
      } catch (err) { return; }
      this.toast(on ? '개발자 모드: 광고 면제 켜짐' : '개발자 모드: 광고 면제 꺼짐');
    });
  }

  setupPrint() {
    this.cuts = [];            // 담은 컷 — 메모리에만 둔다(localStorage에 이미지를 쌓지 않는다)
    this.cutSeq = 0;
    this.ppOpen = false;
    this.ppMin = false;
    try { this.ppBg = localStorage.getItem('smilePiping3D.printBg') === 'dark' ? 'dark' : 'white'; } catch (e) { this.ppBg = 'white'; }
    try { this.ppDims = localStorage.getItem('smilePiping3D.printDims') !== 'off'; } catch (e) { this.ppDims = true; }
    // 한 장에 1·2·4컷(v83) · 용지 방향 가로/세로(v83)
    try { this.ppPerPage = [1, 2, 4].includes(Number(localStorage.getItem('smilePiping3D.printPerPage'))) ? Number(localStorage.getItem('smilePiping3D.printPerPage')) : 1; } catch (e) { this.ppPerPage = 1; }
    try { this.ppOrient = localStorage.getItem('smilePiping3D.printOrient') === 'portrait' ? 'portrait' : 'landscape'; } catch (e) { this.ppOrient = 'landscape'; }
    this.ppPerPage = [1, 2, 4].includes(this.ppPerPage) ? this.ppPerPage : 1;
    // 자재·배관 수량표는 기본 해제(v82) — 저장해 두지 않고 매번 꺼진 상태로 시작한다.
    this.ppBom = false;
    // 인쇄 업체명(v84) — localStorage에 저장, 기본값 '이지배관'. 비우면 업체명 없이 인쇄.
    // v87: 이름 변경 전 기본값('스마일산업')이 저장돼 있으면 새 기본값으로 옮긴다.
    try {
      const co = localStorage.getItem('smilePiping3D.printCompany');
      this.ppCompany = (co == null || co === '스마일산업') ? '이지배관' : String(co);
    } catch (e) { this.ppCompany = '이지배관'; }

    const on = (sel, ev, fn) => { const el = $(sel); if (el) el.addEventListener(ev, fn); };
    on('#ppClose', 'click', () => this.closePrintPanel());
    on('#ppMin', 'click', () => this.setPrintMin(!this.ppMin));
    on('#ppBgWhite', 'click', () => this.setPrintBg('white'));
    on('#ppBgDark', 'click', () => this.setPrintBg('dark'));
    on('#ppDims', 'change', (e) => { this.ppDims = !!e.target.checked; this.persistPrintOptions(); });
    on('#ppCompany', 'input', (e) => {
      this.applyPrintCompany(e.target.value);
    });
    on('#ppBom', 'change', (e) => {
      this.ppBom = !!e.target.checked;
      this.toast(this.ppBom ? '🧾 자재·배관 수량표를 마지막 장에 함께 인쇄합니다' : '🧾 수량표 없이 도면만 인쇄합니다');
      this.refreshPrintSheet();
    });
    on('#ppAdd', 'click', () => this.addCut());
    on('#ppQuickPng', 'click', () => gateOutput('PNG 저장', () => this.saveCutPng()));
    on('#ppQuickPrint', 'click', () => gateOutput('바로 인쇄', () => this.printOneCut()));
    on('#ppPrint', 'click', () => gateOutput('도면 인쇄 · PDF 저장', () => this.printAllCuts()));
    on('#ppClear', 'click', () => this.clearCuts());
    // v141 — 담은 컷 모두 PNG 저장(이름은 한 번만 접두어로 묻고 이름-1.png …)
    on('#ppSaveAll', 'click', () => gateOutput('컷 모두 PNG 저장', () => this.downloadAllCuts()));
    on('#ppPerPage', 'change', (e) => {
      const n = Number(e.target.value);
      this.ppPerPage = [1, 2, 4].includes(n) ? n : 1;
      this.persistPrintOptions();
      this.renderCutList();
      this.refreshPrintSheet();
      const paper = this.ppOrient === 'portrait' ? 'A4 세로' : 'A4 가로';
      const how = this.ppPerPage === 1 ? '1컷씩 크게' : `${this.ppPerPage}컷씩`;
      this.toast(`한 장에 ${how} 인쇄합니다 (${paper})`);
    });
    on('#ppOrient', 'change', (e) => {
      this.ppOrient = e.target.value === 'portrait' ? 'portrait' : 'landscape';
      this.applyPrintPageStyle();
      this.persistPrintOptions();
      this.syncPrintOptions();
      this.refreshPrintSheet();
      this.toast(this.ppOrient === 'portrait' ? '📄 A4 세로로 인쇄합니다' : '📄 A4 가로로 인쇄합니다 (기본)');
    });
    on('#btnPrintSheet', 'click', () => { this.setDrawerOpen(false); this.openPrintPanel(); });
    const list = $('#ppList');
    if (list) {
      list.addEventListener('click', (e) => this.onCutListClick(e));
      list.addEventListener('input', (e) => this.onCutListInput(e));
    }
    // 인쇄 창을 닫으면 시트를 지금 컷 목록으로 다시 맞춘다(다음 인쇄가 바로 되게).
    // v141 — 인쇄 복귀를 여러 갈래로 보장한다: afterprint · window.print() 반환 직후 · 안전 타이머 ·
    //  탭 복귀(focus·visibilitychange) · 다음 조작(pointerdown·keydown). afterprint 이벤트가 오지 않는
    //  환경(모바일 WebView PrintManager · 헤드리스 등)에서도 버튼이 먹통으로 남지 않는다.
    window.addEventListener('afterprint', () => this.recoverAfterPrint('afterprint'));
    window.addEventListener('beforeprint', () => {
      document.body.classList.add('printing');
      this.printing = true;
      this.markPrintReturned();     // beforeprint 만 오고 afterprint 가 없어도 안전 타이머로 복구된다
    });
    window.addEventListener('focus', () => this.recoverAfterPrint('focus'));
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') this.recoverAfterPrint('visible');
    });
    // 인쇄 창이 닫힌 뒤의 첫 조작(탭·키)은 반드시 먹히게 — 남은 인쇄 상태를 먼저 풀고 그대로 진행한다.
    document.addEventListener('pointerdown', () => this.recoverAfterPrint('pointer'), true);
    document.addEventListener('keydown', () => this.recoverAfterPrint('key'), true);
    this.syncPrintOptions();
    this.applyPrintPageStyle();
    this.renderCutList();
  }

  // 인쇄 업체명 적용(v88) — 인쇄 설정 입력칸과 첫 실행 업체명 팝업이 함께 쓴다.
  // 비우면 업체명 없이 인쇄하고, 저장해 둔 값이 다음 실행에도 그대로 남는다.
  applyPrintCompany(value) {
    this.ppCompany = String(value == null ? '' : value).slice(0, 20);
    try { localStorage.setItem('smilePiping3D.printCompany', this.ppCompany); } catch (err) { /* ignore */ }
    const co = $('#ppCompany');
    if (co && document.activeElement !== co) co.value = this.ppCompany;
    // 입력하는 대로 시트를 다시 맞춘다 — 인쇄 버튼을 누르는 순간 이미 반영돼 있게.
    if (this.ppCompanyTimer) clearTimeout(this.ppCompanyTimer);
    this.ppCompanyTimer = setTimeout(() => { this.refreshPrintSheet(); }, 200);
  }

  // 인쇄 용지 방향(v83) — @page는 클래스로 못 바꾸므로 인쇄 직전에 규칙 한 줄을 갈아 끼운다.
  // 여백은 실제 프린터의 인쇄 불가 영역(기종에 따라 5~10mm)보다 넉넉한 사방 12mm/13mm.
  // 프린터가 알려 주는 자체 여백에 맡기지 않고 종이-본문 사이를 이만큼 띄워야 테두리 글자가 잘리지 않는다.
  printPageRule(orient) {
    const size = orient === 'portrait' ? 'A4 portrait' : 'A4 landscape';
    return `@media print { @page { size: ${size}; margin: 12mm 13mm; } }`;
  }

  applyPrintPageStyle() {
    const st = $('#printPageStyle');
    if (st) st.textContent = this.printPageRule(this.ppOrient);
    const sheet = $('#printSheet');
    if (sheet) sheet.classList.toggle('ps-port', this.ppOrient === 'portrait');
    const hint = $('#ppHint');
    if (hint) {
      const paper = this.ppOrient === 'portrait' ? 'A4 세로' : 'A4 가로';
      hint.textContent = `${paper} · 사방 여백 12mm · 인쇄 창에서 ‘PDF로 저장’을 고르면 PDF가 됩니다`;
    }
    return this.printPageRule(this.ppOrient);
  }

  persistPrintOptions() {
    try {
      localStorage.setItem('smilePiping3D.printBg', this.ppBg);
      localStorage.setItem('smilePiping3D.printDims', this.ppDims ? 'on' : 'off');
      localStorage.setItem('smilePiping3D.printPerPage', String(this.ppPerPage));
      localStorage.setItem('smilePiping3D.printOrient', this.ppOrient);
    } catch (e) { /* ignore */ }
  }

  syncPrintOptions() {
    const w = $('#ppBgWhite');
    const d = $('#ppBgDark');
    if (w) w.classList.toggle('active', this.ppBg === 'white');
    if (d) d.classList.toggle('active', this.ppBg === 'dark');
    const dims = $('#ppDims');
    if (dims) dims.checked = !!this.ppDims;
    const per = $('#ppPerPage');
    if (per) per.value = String(this.ppPerPage);
    const orient = $('#ppOrient');
    if (orient) orient.value = this.ppOrient === 'portrait' ? 'portrait' : 'landscape';
    const bom = $('#ppBom');
    if (bom) bom.checked = !!this.ppBom;      // 기본은 꺼짐
    const co = $('#ppCompany');
    if (co && document.activeElement !== co) co.value = this.ppCompany == null ? '' : this.ppCompany;
  }

  // 인쇄 옵션(컷 수량표·모아찍기)이 바뀌면 시트를 다시 맞춰 둔다 — 누르는 순간 바로 인쇄되게.
  refreshPrintSheet() {
    if (!this.cuts.length) return Promise.resolve(null);
    return this.buildPrintSheet(this.cuts);
  }

  setPrintBg(bg) {
    this.ppBg = bg === 'dark' ? 'dark' : 'white';
    this.syncPrintOptions();
    this.persistPrintOptions();
    this.toast(this.ppBg === 'white' ? '⬜ 흰 배경으로 담습니다 — 인쇄에 잉크가 덜 듭니다' : '⬛ 화면과 같은 어두운 배경으로 담습니다');
  }

  openPrintPanel() {
    const el = $('#printPanel');
    if (!el) return;
    el.hidden = false;
    this.ppOpen = true;
    this.setPrintMin(false);
    this.renderCutList();
    this.syncOverlayEntry();
    // v136 — 오른쪽 인쇄 패널이 열리면 2D 하단 바(#twoBar·#twoPad)가 패널을 가리지 않게 다시 배치
    requestAnimationFrame(() => { if (this.twoD && this.mode !== '3d') this.positionTwoPad(); });
  }

  closePrintPanel() {
    const el = $('#printPanel');
    if (!el) return;
    el.hidden = true;
    this.ppOpen = false;
    this.releaseOverlayEntry();
    // v136 — 패널을 닫으면 2D 하단 바가 다시 빈 폭 전체를 쓴다
    requestAnimationFrame(() => { if (this.twoD && this.mode !== '3d') this.positionTwoPad(); });
  }

  setPrintMin(on) {
    this.ppMin = !!on;
    const el = $('#printPanel');
    if (el) el.classList.toggle('min', this.ppMin);
    // v136 — 패널 접기/펴기로 높이가 바뀌어도 2D 하단 바 자리를 다시 계산
    if (this.twoD && this.mode !== '3d' && el && !el.hidden) {
      requestAnimationFrame(() => this.positionTwoPad());
    }
    const b = $('#ppMin');
    if (b) {
      b.textContent = this.ppMin ? '▴' : '▾';
      b.title = this.ppMin ? '펼치기' : '접기 (3D 화면을 넓게)';
      b.setAttribute('aria-label', this.ppMin ? '펼치기' : '접기');
    }
  }

  // 현재 화면을 컷으로 담는다 — 흰 배경이면 그리는 동안만 장면 테마를 바꿨다가 되돌린다.
  captureView(opts) {
    const o = Object.assign({ white: this.ppBg === 'white', dims: !!this.ppDims }, opts || {});
    // 2D 모드 — 2D 캔버스를 흰 종이(표제란 포함)로 다시 그려 담는다.
    if (this.mode !== '3d' && this.twoD) {
      const c = this.twoD.capture({ white: !!o.white });
      this.lastCapture = { url: c.url, w: c.w, h: c.h, white: !!o.white, dims: 0 };
      return this.lastCapture;
    }
    const renderer = this.renderer;
    const scene = this.scene;
    const gl = renderer.domElement;
    const prev = {
      bg: scene.background,
      fog: scene.fog,
      ground: this.ground ? this.ground.visible : null,
      alpha: renderer.getClearAlpha(),
      helpers: (this.helpers || []).map((h) => h.visible),
      marker: this.cmdMarker ? this.cmdMarker.visible : null,
      hand: this.handPreviewGroup ? this.handPreviewGroup.visible : null,
      anchor: this.handAnchorDot ? this.handAnchorDot.visible : null,
      guides: this.axisGuideGroup ? this.axisGuideGroup.visible : null,
    };
    // 고른 것의 주황 상자·커서·손그리기 미리보기·가상 연장선은 종이에 넣지 않는다.
    (this.helpers || []).forEach((h) => { h.visible = false; });
    if (this.axisGuideGroup) this.axisGuideGroup.visible = false;
    if (this.cmdMarker) this.cmdMarker.visible = false;
    if (this.handPreviewGroup) this.handPreviewGroup.visible = false;
    if (this.handAnchorDot) this.handAnchorDot.visible = false;
    let out = null;
    let labels = 0;
    try {
      if (o.white) {
        scene.background = null;                        // 배경을 비우고
        renderer.setClearAlpha(0);                      // 투명하게 지운 뒤
        scene.fog = new THREE.Fog(0xffffff, 90, 220);   // 먼 곳은 흰 종이로 옅게
        // 바닥 판은 끈다 — 어두운 격자 텍스처가 종이에 잉크로 깔리지 않게.
        // 종이의 1m 격자는 아래 2D 합성(paintFloorGrid)이 가는 회색 선으로 그린다.
        if (this.ground) this.ground.visible = false;
      }
      // 댐핑이 남긴 미세한 카메라 이동을 반영하고, 애니메이션 루프와 같은 한 프레임을 그린다.
      this.controls.update();
      renderer.render(scene, this.camera);
      // 그린 직후 **곧바로** 캔버스를 읽어 둔다(합성·격자 그리기보다 먼저).
      // 흰 배경은 배경이 투명하므로, 아무것도 안 남았으면(드로잉 버퍼가 비워진 경우) 한 번 더 그려 읽는다.
      const shot = document.createElement('canvas');
      shot.width = gl.width;
      shot.height = gl.height;
      const sg = shot.getContext('2d');
      for (let attempt = 0; attempt < 3; attempt += 1) {
        if (attempt) { renderer.render(scene, this.camera); }
        sg.clearRect(0, 0, shot.width, shot.height);
        sg.drawImage(gl, 0, 0);
        if (!o.white || this.canvasHasInk(sg, shot)) break;
      }
      out = document.createElement('canvas');
      out.width = shot.width;
      out.height = shot.height;
      const g = out.getContext('2d');
      const k = gl.width / (gl.clientWidth || 1);
      if (o.white) {
        g.fillStyle = '#ffffff';
        g.fillRect(0, 0, out.width, out.height);
        this.paintFloorGrid(g, k);      // 종이 위 1m 격자(가는 회색 선) — 3D보다 아래에 깔린다
      }
      g.imageSmoothingEnabled = true;
      g.drawImage(shot, 0, 0);
      labels = o.dims ? this.paintDimLabels(g, k, !!o.white) : 0;
    } finally {
      scene.background = prev.bg;
      scene.fog = prev.fog;
      if (this.ground) this.ground.visible = prev.ground;
      renderer.setClearAlpha(prev.alpha);
      (this.helpers || []).forEach((h, i) => { h.visible = prev.helpers[i]; });
      if (this.cmdMarker) this.cmdMarker.visible = prev.marker;
      if (this.handPreviewGroup) this.handPreviewGroup.visible = prev.hand;
      if (this.handAnchorDot) this.handAnchorDot.visible = prev.anchor;
      if (this.axisGuideGroup) this.axisGuideGroup.visible = prev.guides !== null ? prev.guides : true;
      renderer.render(scene, this.camera);   // 화면을 원래 테마로 곧바로 되돌린다
    }
    const url = out.toDataURL('image/png');
    this.lastCapture = { url, w: out.width, h: out.height, white: !!o.white, dims: labels };
    return this.lastCapture;
  }

  // 담은 화면에 실제로 무언가 그려졌는지 — 투명 배경(흰 종이)에서 빈 캔버스를 걸러 낸다.
  canvasHasInk(ctx, canvas) {
    try {
      const step = Math.max(1, Math.floor(Math.min(canvas.width, canvas.height) / 24));
      const d = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
      for (let y = 0; y < canvas.height; y += step) {
        for (let x = 0; x < canvas.width; x += step) {
          if (d[(y * canvas.width + x) * 4 + 3] > 8) return true;
        }
      }
      return false;
    } catch (e) {
      return true;   // 못 재면 그냥 쓴다
    }
  }

  // 흰 종이 위 1m 격자 — 3D 바닥 판(어두운 텍스처) 대신 담은 그림 위에 가는 회색 선으로 긋는다.
  // 5m마다 조금 진하게, 먼 쪽은 옅게. 선은 화면(캔버스) 좌표로 직접 그려 인쇄에서 또렷하다.
  paintFloorGrid(ctx, k) {
    const cam = this.camera;
    if (!cam) return;
    const W = ctx.canvas.width;
    const H = ctx.canvas.height;
    const scale = k || 1;
    const inv = cam.matrixWorldInverse;
    const proj = cam.projectionMatrix;
    const near = cam.near * 1.2;
    const a3 = this._gridA || (this._gridA = new THREE.Vector3());
    const b3 = this._gridB || (this._gridB = new THREE.Vector3());
    const half = 45;
    const st = ctx.strokeStyle;
    const lw = ctx.lineWidth;
    const ga = ctx.globalAlpha;
    ctx.lineCap = 'butt';

    const seg = (x0, z0, x1, z1, color, width, fadeFrom) => {
      a3.set(x0, 0, z0).applyMatrix4(inv);
      b3.set(x1, 0, z1).applyMatrix4(inv);
      if (a3.z > -near && b3.z > -near) return;
      if (a3.z > -near) { const t = (-near - a3.z) / (b3.z - a3.z); a3.lerpVectors(a3, b3, t); }
      else if (b3.z > -near) { const t = (-near - b3.z) / (a3.z - b3.z); b3.lerpVectors(b3, a3, t); }
      const d = Math.min(-a3.z, -b3.z);
      const alpha = Math.max(0.18, Math.min(1, 1 - (d - fadeFrom) / 40));
      a3.applyMatrix4(proj);
      b3.applyMatrix4(proj);
      const ax = (a3.x * 0.5 + 0.5) * W;
      const ay = (-a3.y * 0.5 + 0.5) * H;
      const bx = (b3.x * 0.5 + 0.5) * W;
      const by = (-b3.y * 0.5 + 0.5) * H;
      if ((ax < 0 && bx < 0) || (ax > W && bx > W) || (ay < 0 && by < 0) || (ay > H && by > H)) return;
      ctx.globalAlpha = alpha;
      ctx.strokeStyle = color;
      ctx.lineWidth = width * scale;
      ctx.beginPath();
      ctx.moveTo(ax, ay);
      ctx.lineTo(bx, by);
      ctx.stroke();
    };

    for (let i = -half; i <= half; i += 1) {
      if (i % 5 === 0) continue;                       // 5m 선은 따로 (조금 진하게)
      seg(i, -half, i, half, '#dfe6ee', 0.9, 22);
      seg(-half, i, half, i, '#dfe6ee', 0.9, 22);
    }
    for (let i = -half; i <= half; i += 5) {
      seg(i, -half, i, half, '#c9d4e1', 1.35, 22);
      seg(-half, i, half, i, '#c9d4e1', 1.35, 22);
    }
    // 원점 축 (X 빨강 · Z 파랑) — 화면의 X·Y·Z 글자와 같은 색으로 옅게
    seg(0, 0, 2.4, 0, '#e08a86', 1.4, 0);
    seg(0, 0, 0, 2.4, '#7fa8ea', 1.4, 0);

    ctx.globalAlpha = ga;
    ctx.strokeStyle = st;
    ctx.lineWidth = lw;
  }

  // 치수 라벨(`1000mm (50A)`)은 HTML이라 캔버스에 없다 — 담은 그림 위에 같은 자리·같은 글로
  // 다시 그려 넣는다(흰 종이에는 진한 글씨, 어두운 화면에는 원래 색).
  paintDimLabels(ctx, k, white) {
    const layer = this.dimLayer;
    const nodes = this.dimNodes || [];
    if (!layer || !nodes.length) return 0;
    const base = layer.getBoundingClientRect();
    if (!base.width || !base.height) return 0;
    const scale = k || 1;
    let n = 0;
    ctx.save();
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    nodes.forEach((el) => {
      if (!el || el.hidden || el.style.display === 'none' || !el.textContent) return;
      const r = el.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) return;
      const x = (r.left - base.left) * scale;
      const y = (r.top - base.top) * scale;
      const w = r.width * scale;
      const h = r.height * scale;
      if (x + w < 0 || y + h < 0 || x > ctx.canvas.width || y > ctx.canvas.height) return;
      const rad = Math.max(2, 4 * scale);
      ctx.beginPath();
      ctx.moveTo(x + rad, y);
      ctx.lineTo(x + w - rad, y);
      ctx.quadraticCurveTo(x + w, y, x + w, y + rad);
      ctx.lineTo(x + w, y + h - rad);
      ctx.quadraticCurveTo(x + w, y + h, x + w - rad, y + h);
      ctx.lineTo(x + rad, y + h);
      ctx.quadraticCurveTo(x, y + h, x, y + h - rad);
      ctx.lineTo(x, y + rad);
      ctx.quadraticCurveTo(x, y, x + rad, y);
      ctx.closePath();
      ctx.fillStyle = white ? 'rgba(255, 255, 255, 0.94)' : 'rgba(13, 17, 22, 0.78)';
      ctx.fill();
      ctx.lineWidth = Math.max(1, 1 * scale);
      ctx.strokeStyle = white ? 'rgba(70, 84, 102, 0.55)' : 'rgba(245, 166, 35, 0.38)';
      ctx.stroke();
      let fs = 10.5;
      try { fs = parseFloat(getComputedStyle(el).fontSize) || 10.5; } catch (e) { /* ignore */ }
      ctx.font = `600 ${Math.max(9 * scale, fs * scale)}px "Pretendard", -apple-system, "Malgun Gothic", system-ui, sans-serif`;
      ctx.fillStyle = white ? '#1b2430' : '#ffd28a';
      ctx.fillText(el.textContent, x + w / 2, y + h / 2 + 0.5 * scale);
      n += 1;
    });
    ctx.restore();
    return n;
  }

  // ── 컷 목록 ──────────────────────────────────────────────
  // 목록용 작은 그림(JPEG). 원본 PNG는 그대로 두고 목록에만 작은 사본을 쓴다 —
  // <img>를 만든 직후 drawImage하면 아직 안 풀렸을 때 검은 칸이 되므로 onload 뒤에 줄인다.
  // v134 — 컷 썸네일. 예전에는 2200px 도면을 168px 로 그냥 줄여 JPEG 로 만들었다 — 가는 선이
  //  0.2px 로 옅어져 패널 안 썸네일이 빈 종이처럼 보였다(뮤즈 v133 재검증). 이제 같은 PNG 원본을
  //  360px 로 줄인 뒤 곱하기 합성으로 두 번 더 얹어, 흰 배경은 그대로 두고 회색으로 옅어진 선만 진하게
  //  만든다. 목록 CSS 는 object-fit: contain 이라 도면 전체가 잘리지 않고 보인다.
  makeThumb(url, white) {
    return new Promise((resolve) => {
      const img = new Image();
      const fallback = () => resolve(url);
      img.onload = () => {
        try {
          const nw = img.naturalWidth || img.width || 1;
          const nh = img.naturalHeight || img.height || 1;
          const w = 360;
          const h = Math.max(1, Math.round(w * (nh / nw)));
          const c = document.createElement('canvas');
          c.width = w;
          c.height = h;
          const g = c.getContext('2d');
          if (white) { g.fillStyle = '#ffffff'; g.fillRect(0, 0, w, h); }
          g.imageSmoothingEnabled = true;
          g.imageSmoothingQuality = 'high';
          g.drawImage(img, 0, 0, w, h);
          if (white) {
            const tmp = document.createElement('canvas');
            tmp.width = w; tmp.height = h;
            tmp.getContext('2d').drawImage(c, 0, 0);
            g.globalCompositeOperation = 'multiply';
            g.drawImage(tmp, 0, 0);
            g.drawImage(tmp, 0, 0);
            g.globalCompositeOperation = 'source-over';
          }
          const t = c.toDataURL('image/jpeg', 0.9);
          resolve(t.length > 64 ? t : url);
        } catch (e) { fallback(); }
      };
      img.onerror = fallback;
      img.src = url;
    });
  }

  addCut() {
    const MAX = 12;
    if (this.cuts.length >= MAX) {
      this.toast(`컷은 ${MAX}장까지 담을 수 있습니다 — 하나 지우고 다시 담아 주세요.`);
      return null;
    }
    const cap = this.captureView();
    // v140 — 컷 썸네일은 **저장 PNG 원본을 그대로 줄여** 만든다(2D·P&ID 포함).
    //  예전(v134~139) 2D는 벡터로 따로 다시 그려(캡쳐Thumb) 썸네일이 원본과 달랐다 — 펌프가 잘리고
    //  치수 라벨이 없으며 아래 빈 공간이 큰 썸네일(뮤즈 v139 재검증: "썸네일과 PNG 원본 불일치").
    //  이제 모든 모드가 같은 makeThumb 경로 — 썸네일 = 원본 PNG의 축소본(비율·외곽틀·표제란·치수 모두 같다).
    const cut = {
      id: `cut${++this.cutSeq}`,
      title: `컷 ${this.cuts.length + 1}`,
      memo: '',
      url: cap.url,
      thumb: cap.url,       // 작은 사본이 준비되면 바꿔 끼운다
      w: cap.w,
      h: cap.h,
      bg: cap.white ? 'white' : 'dark',
      at: Date.now(),
    };
    this.cuts.push(cut);
    this.renderCutList();
    // 방금 담은 컷이 목록 아래에 가려지지 않게 그쪽으로 굴려 준다.
    const list = $('#ppList');
    const box = list && list.closest ? list.closest('.pp-body') : null;
    if (box) box.scrollTop = box.scrollHeight;
    this.makeThumb(cap.url, cap.white).then((t) => {
      cut.thumb = t;
      // 다시 그리지 않고 그 칸의 그림만 바꾼다(제목을 치는 중이면 초점을 잃지 않게).
      const el = document.querySelector(`#ppList img[data-id="${cut.id}"]`);
      if (el && el.src !== t) el.src = t;
    });
    this.toast(`📷 ${cut.title} 담았습니다 — ${this.mode === '3d' ? '3D를' : '화면을'} 다음 구역으로 옮겨 또 담으세요.`);
    return cut;
  }

  renderCutList() {
    const host = $('#ppList');
    const cnt = $('#ppCount');
    if (cnt) cnt.textContent = `컷 ${this.cuts.length}장`;
    const b = $('#ppPrint');
    if (b) b.textContent = this.cuts.length > 1 ? `🖨️ A4 도면 인쇄 / PDF 저장 (${this.cuts.length}컷)` : '🖨️ A4 도면 인쇄 / PDF 저장';
    if (!host) return;
    if (!this.cuts.length) {
      host.innerHTML = '<li class="pp-empty">아직 담은 컷이 없습니다.<br>3D를 원하는 구역으로 옮긴 뒤 <b>📷 현재 화면 컷 담기</b>를 누르면 차례로 쌓입니다.</li>';
      return;
    }
    host.innerHTML = this.cuts.map((c, i) => `
      <li class="pp-cut" data-id="${c.id}">
        <img class="pp-thumb${c.bg === 'white' ? ' white' : ''}" data-id="${c.id}" alt="" src="${c.thumb || c.url}">
        <div class="pp-cut-body">
          <input class="pp-title-in" data-id="${c.id}" value="${esc(c.title)}" maxlength="40" placeholder="제목 (예: 펌프 구역)" aria-label="컷 ${i + 1} 제목">
          <input class="pp-memo-in" data-id="${c.id}" value="${esc(c.memo)}" maxlength="70" placeholder="메모 (선택 · 예: P-101 토출 정면)" aria-label="컷 ${i + 1} 메모">
          <div class="pp-cut-acts">
            <button type="button" class="pp-mini" data-act="png" data-id="${c.id}">PNG 저장</button>
            <button type="button" class="pp-mini del" data-act="del" data-id="${c.id}">삭제</button>
            <span class="pp-dim">${c.bg === 'dark' ? '⬛ ' : ''}${c.w}×${c.h}</span>
          </div>
        </div>
      </li>`).join('');
  }

  onCutListInput(e) {
    const t = e.target;
    if (!t || !t.dataset || !t.dataset.id) return;
    const cut = this.cuts.find((c) => c.id === t.dataset.id);
    if (!cut) return;
    if (t.classList.contains('pp-title-in')) cut.title = t.value;
    else if (t.classList.contains('pp-memo-in')) cut.memo = t.value;
  }

  onCutListClick(e) {
    const b = e.target && e.target.closest ? e.target.closest('button[data-act]') : null;
    if (!b) return;
    const cut = this.cuts.find((c) => c.id === b.dataset.id);
    if (!cut) return;
    const i = this.cuts.indexOf(cut);
    if (b.dataset.act === 'png') {
      // v141 — 컷 PNG 저장도 파일 이름을 묻는다
      this.askSaveName({
        title: `📷 ${cut.title} PNG 저장`, def: this.cutFileName(i), ext: 'png', okText: '저장',
        hint: '이 컷을 PNG 이미지로 저장합니다.',
        onOk: (name) => {
          this.downloadDataUrl(name, cut.url);
          this.toast(`📷 ${cut.title} PNG로 저장했습니다 — ${name}`);
        },
      });
    } else if (b.dataset.act === 'del') {
      this.cuts.splice(i, 1);
      this.renderCutList();
      this.toast(`${cut.title}을(를) 뺐습니다 — 남은 컷 ${this.cuts.length}장`);
    }
  }

  clearCuts() {
    if (!this.cuts.length) { this.toast('지울 컷이 없습니다.'); return; }
    const n = this.cuts.length;
    this.cuts = [];
    this.renderCutList();
    this.toast(`담은 컷 ${n}장을 모두 지웠습니다`);
  }

  cutFileName(i) {
    const d = new Date();
    const p2 = (n) => String(n).padStart(2, '0');
    return `smile-piping-cut${i + 1}-${d.getFullYear()}${p2(d.getMonth() + 1)}${p2(d.getDate())}-${p2(d.getHours())}${p2(d.getMinutes())}.png`;
  }

  downloadDataUrl(filename, dataUrl) {
    try {
      // data: URL을 그대로 a[download]에 넣으면 iOS Safari가 새 탭으로 열어 버린다 —
      // Blob URL로 바꿔 내려받게 한다(못 만들면 data: URL 그대로).
      let href = dataUrl;
      let blobUrl = null;
      const m = /^data:([^;,]*)(;base64)?,([\s\S]*)$/.exec(String(dataUrl || ''));
      if (m && m[2] && window.Blob && window.URL && URL.createObjectURL) {
        const bin = atob(m[3]);
        const arr = new Uint8Array(bin.length);
        for (let i = 0; i < bin.length; i += 1) arr[i] = bin.charCodeAt(i);
        blobUrl = URL.createObjectURL(new Blob([arr], { type: m[1] || 'image/png' }));
        href = blobUrl;
      }
      const a = document.createElement('a');
      a.href = href;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      if (blobUrl) setTimeout(() => URL.revokeObjectURL(blobUrl), 4000);
      return true;
    } catch (e) {
      console.warn('PNG 저장 실패', e);
      this.toast('PNG를 저장하지 못했습니다 — 브라우저 다운로드 설정을 확인해 주세요.', { type: 'err' });
      return false;
    }
  }

  // 지금 화면 한 장만 PNG로 저장 (v141 — 저장 직전에 파일 이름을 묻는다)
  saveCutPng() {
    this.askSaveName({
      title: '📷 지금 화면 PNG 저장', def: this.cutFileName(0).replace('cut1', 'view'), ext: 'png', okText: '저장',
      hint: this.ppBg === 'white' ? '흰 배경(인쇄용)으로 담습니다.' : '화면 그대로 담습니다.',
      onOk: (name) => {
        const cap = this.captureView();
        if (this.downloadDataUrl(name, cap.url)) {
          this.toast(`📷 지금 화면을 PNG로 저장했습니다 — ${name}`);
        }
      },
    });
    return null;
  }

  // v141 — 담은 컷 모두를 PNG로 한 번에 저장. 이름은 한 번만(접두어) 묻고 이름-1.png, 이름-2.png … 순서로 저장한다.
  downloadAllCuts() {
    if (!this.cuts.length) {
      this.toast('저장할 컷이 없습니다 — 먼저 📷 현재 화면 컷 담기로 담아 주세요.', { type: 'err' });
      return;
    }
    const d = new Date();
    const p2 = (n) => String(n).padStart(2, '0');
    const stamp = `${d.getFullYear()}${p2(d.getMonth() + 1)}${p2(d.getDate())}-${p2(d.getHours())}${p2(d.getMinutes())}`;
    this.askSaveName({
      title: '📥 담은 컷 모두 PNG 저장', label: '파일 이름 접두어', def: `이지배관-컷-${stamp}.png`, ext: 'png',
      hint: `담은 컷 ${this.cuts.length}장을 접두어-1.png, 접두어-2.png … 순서로 저장합니다.`, okText: '모두 저장',
      onOk: (first) => {
        const prefix = first.replace(/\.png$/i, '');
        const cuts = this.cuts.slice();
        let done = 0;
        cuts.forEach((c, i) => {
          setTimeout(() => {
            this.downloadDataUrl(`${prefix}-${i + 1}.png`, c.url);
            done += 1;
            if (done === cuts.length) {
              this.toast(`📥 담은 컷 ${cuts.length}장을 PNG로 저장했습니다 — ${prefix}-1.png … ${prefix}-${cuts.length}.png`);
            }
          }, i * 180);
        });
      },
    });
  }

  // ── A4 인쇄 시트 ─────────────────────────────────────────
  buildPrintSheet(list, opts) {
    const host = $('#printSheet');
    if (!host) return Promise.resolve({ pages: 0, cuts: 0 });
    const src = (list || this.cuts || []).filter((c) => c && c.url);
    const wantPer = Number((opts && opts.perPage) || this.ppPerPage) || 1;
    const per = [1, 2, 4].includes(wantPer) ? wantPer : (wantPer >= 4 ? 4 : wantPer >= 2 ? 2 : 1);
    const portrait = this.ppOrient === 'portrait';
    this.applyPrintPageStyle();       // @page 규칙과 시트 클래스를 지금 방향으로 맞춘다
    // 자재·배관 수량표는 기본으로 넣지 않는다 — 인쇄 창에서 체크했을 때만 마지막 장에 붙는다(v82).
    const withBom = opts && typeof opts.bom === 'boolean' ? opts.bom : !!this.ppBom;
    const d = new Date();
    const p2 = (n) => String(n).padStart(2, '0');
    const stamp = `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())} ${p2(d.getHours())}:${p2(d.getMinutes())}`;
    const scene = this.state.name || '내 배관 도면';
    const groups = [];
    for (let i = 0; i < src.length; i += per) groups.push(src.slice(i, i + per));
    // 수량표를 켰을 때만 수량표 1장 + 직관 절단표(24줄마다 1장)
    const bom = withBom ? this.buildBom() : null;
    const cutPages = bom && bom.cuts.length ? Math.ceil(bom.cuts.length / 24) : 0;
    const total = groups.length + (withBom ? 1 + cutPages : 0);
    const brand = this.printBrand();

    const head = (right) => `
      <header class="ps-head">
        <div class="ps-brand"><b>${brand.title}</b><span>${esc(scene)}</span></div>
        <div class="ps-meta">${stamp} · 컷 ${src.length}장 · ${right}</div>
      </header>`;

    let html = '';
    groups.forEach((group, gi) => {
      const figs = `<div class="ps-figs">${group.map((c) => `
        <figure class="ps-fig">
          <div class="ps-img"><img data-cut="${esc(c.id)}" alt="${esc(c.title || '도면 컷')}"></div>
          <figcaption><b>${esc(c.title || '')}</b>${c.memo ? `<span>${esc(c.memo)}</span>` : ''}</figcaption>
        </figure>`).join('')}</div>`;
      html += `
      <section class="ps-page ps-per-${per}">
        ${head(`${gi + 1}/${total}`)}
        ${figs}
        <footer class="ps-foot">${brand.foot} · 단위 m · A4 ${portrait ? '세로' : '가로'} · 컷 ${gi * per + 1}~${gi * per + group.length}</footer>
      </section>`;
    });

    if (withBom) html += this.bomPageHtml(stamp, src.length, `${groups.length + 1}/${total}`);
    if (withBom) html += this.cutListPagesHtml(stamp, src.length, groups.length + 2, total);
    host.innerHTML = html;

    // 이미지는 innerHTML에 넣지 않고 프로퍼티로 — base64가 길어 마크업이 무거워진다.
    const byId = {};
    src.forEach((c) => { byId[c.id] = c; });
    const imgs = Array.from(host.querySelectorAll('img[data-cut]'));
    imgs.forEach((img) => {
      const c = byId[img.dataset.cut];
      if (c) img.src = c.url;
    });
    const done = Promise.all(imgs.map((img) => (img.decode ? img.decode().catch(() => {}) : Promise.resolve())));
    this.ppPrinted = true;
    this.printSheetInfo = { pages: total, cuts: imgs.length, per, bom: withBom, cutPages, landscape: !portrait, orientation: portrait ? 'portrait' : 'landscape' };
    return done.then(() => this.printSheetInfo);
  }

  // 자재 · 배관 수량표 — 지금 도면의 배관 길이(관경·재질별)와 부속·장비 개수를 센다.
  // v84 — 길이는 **직관 절단 길이**로 센다. 양 끝에 티·레듀샤가 물린 구간은 중심선 길이도 함께 센다.
  buildBom() {
    const matLabel = (m) => (MATERIALS[m] && MATERIALS[m].label) || '흑관·카본스틸';
    const pipeMap = new Map();
    const cuts = [];
    let totalLen = 0;
    let totalCenter = 0;
    (this.state.pipes || []).forEach((p) => {
      const mat = matLabel(p.material);
      const key = `${p.bore}|${mat}`;
      const row = pipeMap.get(key) || { bore: p.bore, material: mat, len: 0, center: 0, segs: 0, count: 0 };
      const pts = p.points || [];
      for (let i = 1; i < pts.length; i += 1) {
        const s = this.segCutInfo(p, i);
        if (!s || s.cut < 0.001) continue;
        row.len += s.cut;
        row.center += s.center;
        row.segs += 1;
        totalLen += s.cut;
        totalCenter += s.center;
        cuts.push({
          pipe: p.name, index: i, bore: p.bore, cut: s.cut, center: s.center,
          fits: [s.fa, s.fb].filter(Boolean)
            .map((f) => `${f.label} ${Math.round(f.std * 1000 * 10) / 10}`).join(' + '),
        });
      }
      row.count += 1;
      pipeMap.set(key, row);
    });
    cuts.sort((a, b) => (b.cut - a.cut) || String(a.pipe).localeCompare(String(b.pipe)) || (a.index - b.index));
    const catLabel = { equip: '장비', valve: '밸브', fitting: '부속', instr: '계기' };
    const partMap = new Map();
    let eqCount = 0;
    (this.state.equipment || []).forEach((e) => {
      const t = EQUIP_TYPES[e.type];
      if (!t) return;
      let spec = e.bore || t.bore || '';
      if (e.type === 'tee') spec = `${e.bore1 || t.bore1 || ''} × ${e.bore2 || t.bore2 || e.bore1 || t.bore1 || ''}`;
      else if (e.type === 'reducer') spec = `${e.bore1 || t.bore1 || ''} → ${e.bore2 || t.bore2 || ''}`;
      const key = `${t.cat}|${t.label}|${spec}`;
      const row = partMap.get(key) || { type: catLabel[t.cat] || '부속', name: e.type === 'nipple' && e.mount === 'side' ? '니쁠 (외벽 용접)' : t.label, spec, qty: 0 };
      row.qty += 1;
      partMap.set(key, row);
      if (t.cat === 'equip') eqCount += 1;
    });
    const order = { 장비: 0, 밸브: 1, 부속: 2, 계기: 3 };
    const parts = Array.from(partMap.values()).sort((a, b) => (order[a.type] - order[b.type]) || a.name.localeCompare(b.name));
    return {
      pipes: Array.from(pipeMap.values()).sort((a, b) => b.len - a.len),
      parts,
      cuts,
      totalLen,
      totalCenter,
      pipeCount: (this.state.pipes || []).length,
      equipCount: eqCount,
      partCount: (this.state.equipment || []).length - eqCount,
    };
  }

  // 인쇄 시트 머리글·바닥글의 업체명 — 비우면 업체명 없이 깔끔하게 (v84).
  printBrand() {
    const co = String(this.ppCompany == null ? '' : this.ppCompany).trim();
    return {
      title: co ? `${esc(co)} 3D 배관 도면` : '3D 배관 도면',
      foot: co ? `${esc(co)} · 3D 배관 레이아웃` : '3D 배관 레이아웃',
    };
  }

  bomPageHtml(stamp, cutCount, pageLabel) {
    const b = this.buildBom();
    const m2 = (v) => Number(v || 0).toFixed(2);
    const mm = (v) => Math.round(v * 1000).toLocaleString();
    // 배관 표 — 길이는 **직관 절단 길이(mm)** 합계, 중심선은 티·레듀샤 값까지 더한 길이
    const pipeRows = b.pipes.length
      ? b.pipes.map((r) => `<tr><td>${esc(r.bore)}</td><td>${esc(r.material)}</td><td class="num">${r.segs}</td><td class="num">${mm(r.len)}</td><td class="num">${mm(r.center)}</td></tr>`).join('')
      : '<tr><td colspan="5" class="none">배관 없음</td></tr>';
    const partRows = b.parts.length
      ? b.parts.map((r) => `<tr><td>${esc(r.type)}</td><td>${esc(r.name)}</td><td>${esc(r.spec || '—')}</td><td class="num">${r.qty}</td></tr>`).join('')
      : '<tr><td colspan="4" class="none">부속 없음</td></tr>';
    const brand = this.printBrand();
    return `
      <section class="ps-page ps-bom">
        <header class="ps-head">
          <div class="ps-brand"><b>${brand.title}</b><span>자재 · 배관 수량표</span></div>
          <div class="ps-meta">${stamp} · 컷 ${cutCount}장 · ${pageLabel}</div>
        </header>
        <p class="ps-sum">장비 <b>${b.equipCount}</b> · 배관 <b>${b.pipeCount}</b>개 직관 <b>${m2(b.totalLen)}</b>m · 부속·계기 <b>${b.partCount}</b></p>
        <h4 class="ps-sub">배관 (관경 · 재질별)</h4>
        <table class="ps-table ps-pipe">
          <thead><tr><th>관경</th><th>재질</th><th class="num">구간</th><th class="num">직관 절단 (mm)</th><th class="num">중심선 (mm)</th></tr></thead>
          <tbody>${pipeRows}</tbody>
          <tfoot><tr><th colspan="2">합계</th><td class="num">${b.pipes.reduce((a, r) => a + r.segs, 0)}</td><td class="num">${mm(b.totalLen)}</td><td class="num">${mm(b.totalCenter)}</td></tr></tfoot>
        </table>
        <h4 class="ps-sub">부속 · 장비 수량</h4>
        <table class="ps-table ps-parts">
          <thead><tr><th>구분</th><th>품명</th><th>규격</th><th class="num">수량</th></tr></thead>
          <tbody>${partRows}</tbody>
        </table>
        <p class="ps-note">직관 절단은 도면에 그린 배관 점 사이 길이 그대로입니다(양 끝 부속값 제외). 중심선은 티·레듀샤의 중심~접합면 값까지 더한 길이입니다. 현장 실측·여유율은 반영되지 않았습니다.</p>
        <footer class="ps-foot">${brand.foot}</footer>
      </section>`;
  }

  // ✂️ 직관 절단표 — 자재 수량표를 켜면 한 장 더 붙는다. 긴 직관부터 관경·배관별로 늘어놓아
  // 현장에서 그대로 자를 수 있게 한다(길이 내림차순). 한 장에 24줄까지, 넘으면 다음 장.
  cutListPagesHtml(stamp, cutCount, startPage, totalPages) {
    const b = this.buildBom();
    if (!b.cuts.length) return '';
    const per = 24;
    const mm = (v) => Math.round(v * 1000).toLocaleString();
    const brand = this.printBrand();
    let html = '';
    for (let p = 0; p * per < b.cuts.length; p += 1) {
      const rows = b.cuts.slice(p * per, (p + 1) * per);
      html += `
      <section class="ps-page ps-cut">
        <header class="ps-head">
          <div class="ps-brand"><b>${brand.title}</b><span>직관 절단표</span></div>
          <div class="ps-meta">${stamp} · 컷 ${cutCount}장 · ${startPage + p}/${totalPages}</div>
        </header>
        <table class="ps-table ps-cut-table">
          <thead><tr><th class="num">#</th><th>배관</th><th class="num">구간</th><th>관경</th>
            <th class="num">절단 (mm)</th><th class="num">중심선 (mm)</th><th>양 끝 부속</th></tr></thead>
          <tbody>${rows.map((c, i) => `<tr><td class="num">${p * per + i + 1}</td><td>${esc(c.pipe)}</td>
            <td class="num">${c.index}</td><td>${esc(c.bore)}</td><td class="num"><b>${mm(c.cut)}</b></td>
            <td class="num">${mm(c.center)}</td><td>${esc(c.fits || '—')}</td></tr>`).join('')}</tbody>
        </table>
        <p class="ps-note">긴 직관부터 차례대로 적었습니다. 절단 길이는 배관 점 사이 그대로이고, 중심선은 양 끝 티·레듀샤 값까지 더한 길이입니다. 절단 여유(톱날·면취)는 넣지 않았습니다.</p>
        <footer class="ps-foot">${brand.foot} · 직관 ${b.cuts.length}구간</footer>
      </section>`;
    }
    return html;
  }

  // 🖨️ A4 도면 인쇄 / PDF 저장 — 담은 컷 전부(없으면 지금 화면)를 A4 시트로 인쇄한다.
  //  v141 — 캡처·시트 만들기(수 초 걸릴 수 있다)는 클릭 처리에서 바로 돌리지 않고 다음 틱으로 미룬다 —
  //  버튼·토스트가 먼저 반응하고, 앱이 멈춘 것처럼 보이지 않게.
  printAllCuts() {
    return new Promise((resolve) => setTimeout(resolve, 0)).then(() => {
      if (!this.cuts.length) {
        const cut = this.addCut();
        if (!cut) return null;
      }
      return this.buildPrintSheet(this.cuts).then((info) => {
        this.toast('🖨️ 인쇄 창에서 프린터를 고르거나 “PDF로 저장”을 선택하세요.');
        setTimeout(() => this.doPrint(), 80);
        return info;
      });
    });
  }

  // 🖨️ 바로 인쇄 — 지금 화면 한 장만 A4로 인쇄(컷 목록은 건드리지 않는다)
  printOneCut() {
    return new Promise((resolve) => setTimeout(resolve, 0)).then(() => {
      const cap = this.captureView();
      const one = { id: `one${Date.now()}`, title: '지금 화면', memo: '', url: cap.url, bg: cap.white ? 'white' : 'dark' };
      return this.buildPrintSheet([one], { perPage: 1 }).then((info) => {
        this.toast('🖨️ 지금 화면 한 장을 인쇄합니다 — “PDF로 저장”도 같은 창에서 고를 수 있습니다.');
        setTimeout(() => this.doPrint(), 80);
        return info;
      });
    });
  }

  // v141 — 인쇄 실행 + 복귀 보장.
  //  · window.print() 는 보통 인쇄 창을 닫은 뒤 돌아온다(차단형) — 돌아오자마자, 그리고 비차단형(WebView
  //    PrintManager·헤드리스)은 반환 직후·beforeprint/afterprint·안전 타이머·탭 복귀·다음 조작에서
  //    recoverAfterPrint() 로 상태를 되돌린다.
  //  · 인쇄 창이 떠 있는 동안 다시 누르면 중복 인쇄하지 않고 안내만 한다 — 단, 이미 반환된 뒤라면 먼저 풀고 진행한다.
  doPrint() {
    if (this.printing) {
      if (this._printReturnedAt) {
        this.recoverAfterPrint('retry');    // 앞선 인쇄가 이미 끝났는데 플래그만 남은 경우 — 먼저 풀고 다시 인쇄
      } else {
        this.toast('🖨️ 인쇄 창이 이미 열려 있습니다 — 창을 닫은 뒤 다시 눌러 주세요', { timeout: 2400 });
        return;
      }
    }
    this.printing = true;
    this.ppRestorePending = true;
    this._printReturnedAt = 0;
    document.body.classList.add('printing');
    try { clearTimeout(this._printWatch); } catch (e) { /* ignore */ }
    // 안전망: 인쇄 창이 막혀 afterprint 도 늦게 오면 2분 뒤 자동 복구(버튼이 영영 먹통이 되지 않게)
    this._printWatch = setTimeout(() => this.recoverAfterPrint('watch'), 120000);
    try {
      window.print();
    } catch (e) {
      console.warn('인쇄 창을 열지 못했습니다', e);
      this.toast('인쇄 창을 열지 못했습니다 — 브라우저의 인쇄를 이용해 주세요.', { type: 'err' });
    }
    // 창을 닫고 돌아온 직후(또는 WebView·헤드리스처럼 바로 돌아온 경우) 상태를 되돌린다 — 여러 경로로.
    this.markPrintReturned();
  }

  // v141 — window.print() 가 돌아온(또는 beforeprint 가 온) 시각을 적고, afterprint 가 끝내 오지 않아도
  //  잠시 뒤(1.2초) 폴링으로 recoverAfterPrint() 를 부른다. 인쇄 창이 화면을 막고 있는 동안에는
  //  타이머가 아예 돌지 않으므로 오복구가 없고, 창이 닫히면 곧바로 타이머가 돌아 복구된다.
  markPrintReturned() {
    this._printReturnedAt = Date.now();
    try { clearTimeout(this._printRecoverTimer); } catch (e) { /* ignore */ }
    this._printRecoverTimer = setTimeout(() => this.recoverAfterPrint('timer'), 0);
    try { clearInterval(this._printPoll); } catch (e) { /* ignore */ }
    this._printPoll = setInterval(() => {
      if (!this.printing) { clearInterval(this._printPoll); this._printPoll = null; return; }
      if (this._printReturnedAt && Date.now() - this._printReturnedAt > 1200) this.recoverAfterPrint('poll');
    }, 300);
  }

  // 인쇄·복귀 뒤 화면 상태 복구 — 인쇄 패널·컷 목록·2D 버튼·손가락 상태를 정상으로 되돌린다.
  // v141 — 여러 경로(afterprint · window.print 반환 · 안전 타이머 · 탭 복귀 · 다음 조작)에서 불려도
  //  안전하도록 이미 복구됐으면 즉시 반환하는 멱등 함수로 두고, 단계마다 따로 try/catch 로 감싼다.
  recoverAfterPrint(/* reason */) {
    const wasPrinting = !!this.printing;
    const hadClass = document.body.classList.contains('printing');
    const pending = !!this.ppRestorePending;
    if (!wasPrinting && !hadClass && !pending && !this._printReturnedAt) return;
    this.printing = false;
    this._printReturnedAt = 0;
    try { clearTimeout(this._printWatch); } catch (e) { /* ignore */ }
    this._printWatch = null;
    try { clearTimeout(this._printRecoverTimer); } catch (e) { /* ignore */ }
    try { clearInterval(this._printPoll); } catch (e) { /* ignore */ }
    this._printPoll = null;
    try { document.body.classList.remove('printing'); } catch (e) { /* ignore */ }
    // 인쇄 창이 떠 있는 동안 pointerup 없이 끊긴 조이스틱·끌기·손그리기 상태를 푼다.
    try {
      if (this.twoD) {
        if (this.twoD.pointers && this.twoD.pointers.clear) this.twoD.pointers.clear();
        this.twoD.gesture = null;
        this.twoD.pinch = null;
        this.twoD.preview = null;
      }
    } catch (e) { /* ignore */ }
    try { if (this.moveDragState) { this.moveDragState = null; this.moveDrag = false; } } catch (e) { /* ignore */ }
    try { if (this._ptr && this._ptr.clear) this._ptr.clear(); this._pinch0 = 0; this._pinchGesture = false; this.pinchPivotAnim = null; } catch (e) { /* ignore */ }
    try { if (this.handTouches && this.handTouches.clear) this.handTouches.clear(); this.handDown = null; } catch (e) { /* ignore */ }
    // 인쇄가 실제로 돌았다면 컷 목록·인쇄 옵션 표시를 다시 맞춘다.
    //  (인쇄 시트 #printSheet 는 인쇄 직전에 이미 지금 컷으로 만든 상태다 — WebView PrintManager 가
    //   아직 읽는 중일 수 있어 여기서 다시 그리지 않는다. 다음 인쇄 때 printAllCuts 가 다시 만든다.)
    if (pending || wasPrinting || hadClass) {
      this.ppRestorePending = false;
      try { this.renderCutList(); } catch (e) { /* ignore */ }
      try { this.syncPrintOptions(); } catch (e) { /* ignore */ }
    }
    try { this.updateTwoBar(); } catch (e) { /* ignore */ }
    if (this.twoD && this.mode !== '3d') {
      try { this.positionTwoPad(); } catch (e) { /* ignore */ }
      try { this.twoD.schedule(); } catch (e) { /* ignore */ }
    }
  }

  // ── 저장 / 불러오기 / 내보내기 ───────────────────────────
  scheduleSave() {
    if (this.saveTimer) clearTimeout(this.saveTimer);
    // 600ms → 150ms (v81). 폰에서 배관을 옮기자마자 앱을 전환·종료해도 마지막 이동이 남게
    // 대기 시간을 줄이고, 화면이 가려지거나 탭이 닫힐 때는 아래 flushPendingSave()가 바로 기록한다.
    this.saveTimer = setTimeout(() => this.flushSave(), 150);
  }

  // 대기 중인 저장이 있으면 곧바로 기록한다 — pagehide · beforeunload · 화면 숨김에서 부른다.
  flushPendingSave() {
    if (!this.saveTimer) return false;
    clearTimeout(this.saveTimer);
    this.saveTimer = null;
    return this.flushSave();
  }

  // 저장 공간이 모자라면 도면 이미지(src)만 빼고 장비·배관은 반드시 남긴다.
  flushSave() {
    this.saveTimer = null;
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(this.state));
      this.saveWarned = false;
      return true;
    } catch (e) {
      if (!isQuotaError(e)) {
        console.warn('자동 저장 실패', e);
        return false;
      }
      try {
        const slim = Object.assign({}, this.state, {
          floorPlan: Object.assign({}, this.state.floorPlan, { src: null }),
        });
        localStorage.setItem(STORAGE_KEY, JSON.stringify(slim));
        if (!this.saveWarned) {
          this.saveWarned = true;
          this.toast('장비·배관은 저장했습니다. 도면 사진은 저장 공간이 모자라 함께 저장하지 못했어요.');
        }
        return true;
      } catch (e2) {
        console.warn('자동 저장 실패(도면 제외 저장도 실패)', e2);
        if (!this.saveWarned) {
          this.saveWarned = true;
          this.toast('자동 저장에 실패했습니다. [파일] 탭에서 JSON으로 저장해 두세요.', { type: 'err' });
        }
        return false;
      }
    }
  }

  // ── v141 — 저장·내보내기 파일 이름 지정 ──────────────────────────
  //  사용자 지적("저장할때 이름변경하는게 없어")을 반영해 저장 직전에 파일 이름을 묻는다.
  //  · 기본 이름(확장자 뺀 본명)을 미리 채워 두고, 그대로 [저장]을 누르거나 고쳐서 누른다.
  //  · 확장자를 빼고 써도 원래 확장자(ext)가 자동으로 붙는다(이미 붙었으면 중복 추가 안 함).
  //  · [취소]하면 아무것도 저장하지 않는다.
  sanitizeBaseName(name) {
    let n = String(name == null ? '' : name).trim();
    // 경로가 붙어 와도 파일 이름만 남긴다
    n = n.split(/[\\/]/).pop() || '';
    n = n.replace(/[\\/:*?"<>|\u0000-\u001f]+/g, '-').replace(/\s+/g, ' ').trim();
    n = n.replace(/[-.\s]+$/, '');         // 끝의 점·하이픈 정리(윈도우 파일명 규칙)
    return n || '이지배관';
  }

  /** 입력한 이름에 확장자를 알맞게 붙인다 — 이미 그 확장자(대소문자 무시)면 그대로. */
  withExt(name, ext) {
    const e = String(ext || '').replace(/^\./, '').toLowerCase();
    let base = this.sanitizeBaseName(name);
    if (!e) return base;
    const re = new RegExp('\\.' + e.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '$', 'i');
    base = base.replace(re, '').replace(/[-.\s]+$/, '') || '이지배관';
    return `${base}.${e}`;
  }

  /**
   * 저장 파일 이름을 묻는 간단한 모달 — 실제 다운로드 직전에 부른다.
   * @param {{title?:string, label?:string, def?:string, ext?:string, hint?:string, okText?:string, onOk:(name:string)=>void}} o
   */
  askSaveName(o) {
    const opt = o || {};
    const ext = String(opt.ext || '').replace(/^\./, '').toLowerCase();
    const defFull = this.withExt(opt.def || '', ext);
    const defBase = ext ? defFull.slice(0, -(ext.length + 1)) : defFull;
    const label = opt.label || '파일 이름';
    const okText = opt.okText || '저장';
    const hint = opt.hint || (ext ? `확장자(.${ext})는 빼고 써도 자동으로 붙습니다.` : '');
    this.openModal({
      title: opt.title || '💾 저장 이름',
      body: `
        <p class="hint">저장할 파일 이름을 정해 주세요. 그대로 저장하려면 <b>${esc(okText)}</b>을 누르면 됩니다.</p>
        <label class="field">${esc(label)}${ext ? ` (.${esc(ext)})` : ''}
          <input type="text" id="fileNameIn" maxlength="80" autocomplete="off" spellcheck="false"
                 value="${esc(defBase)}" placeholder="${esc(defBase)}" aria-label="${esc(label)}">
        </label>
        <p class="hint" id="fileNamePreview">저장 이름: <b id="fileNameFull">${esc(defFull)}</b></p>
        ${hint ? `<p class="hint">${esc(hint)}</p>` : ''}`,
      actions: [
        { label: '취소', cls: 'ghost' },
        { label: okText, cls: 'accent', keep: true, onClick: () => {
          const el = $('#fileNameIn');
          const full = this.withExt(el ? el.value : defBase, ext);
          this.closeModal();
          try { opt.onOk(full); } catch (err) { console.warn('저장 이름 적용 실패', err); }
        } },
      ],
    });
    const input = $('#fileNameIn');
    const fullEl = $('#fileNameFull');
    const refresh = () => { if (fullEl && input) fullEl.textContent = this.withExt(input.value, ext); };
    if (input) {
      input.focus();
      try { input.select(); } catch (e) { /* ignore */ }
      input.addEventListener('input', refresh);
      refresh();
      input.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter') {
          ev.preventDefault();
          const btns = document.querySelectorAll('#modalActions button');
          if (btns.length) btns[btns.length - 1].click();   // 마지막 버튼 = 저장
        }
      });
    }
  }

  saveJson() {
    this.askSaveName({
      title: '💾 JSON 저장', def: timestampName('json'), ext: 'json', okText: '저장',
      hint: '도면(장비·배관·메모)을 그대로 다시 열 수 있는 파일입니다.',
      onOk: (name) => {
        downloadText(name, JSON.stringify(this.state, null, 2), 'application/json');
        this.toast(`JSON 파일을 저장했습니다 — ${name}`);
      },
    });
  }

  loadJson(file) {
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const parsed = JSON.parse(String(reader.result));
        const next = normalizeState(parsed);
        if (!next.equipment.length && !next.pipes.length && !next.floorPlan.src) {
          this.toast('불러온 파일에서 장비·배관을 찾지 못했습니다.', { type: 'err' });
          return;
        }
        this.pushUndo('JSON 불러오기');
        this.state = next;
        this.selection = null;
        this.focusView = null;      // v121 — 불러온 도면은 전체 보기로
        this.planSrc = null;
        this.rebuild();
        this.syncPlanInputs();
        this.toast(`불러왔습니다 · 장비 ${next.equipment.length} / 배관 ${next.pipes.length}`);
      } catch (e) {
        this.toast('JSON 파일을 읽지 못했습니다.', { type: 'err' });
      }
    };
    reader.readAsText(file);
  }

  exportFusion() {
    const text = buildFusionScript(this.state);
    this.askSaveName({
      title: '💾 Fusion 360 스크립트 저장', def: timestampName('py'), ext: 'py', okText: '저장',
      hint: 'Fusion 360 → 스크립트 및 추가기능에서 실행할 Python 파일입니다.',
      onOk: (name) => {
        downloadText(name, text, 'text/x-python;charset=utf-8');
        this.openModal({
          title: 'Fusion 360 스크립트 저장됨',
          body: `
            <p><b>${esc(this.state.name)}</b> 기준으로 Fusion 360용 Python 스크립트를 만들었습니다.<br>
            장비 <b>${this.state.equipment.length}</b>개 · 배관 <b>${this.state.pipes.length}</b>개가 실제 3D 바디로 생성됩니다.</p>
            <p class="hint">저장한 파일: <b>${esc(name)}</b></p>
            <ol>
              <li>Fusion 360 → <b>도구(Tools) → 스크립트 및 추가기능</b>을 엽니다.</li>
              <li><b>스크립트</b> 탭 → <b>생성(Create)</b> → <b>스크립트</b> → 언어 <code>Python</code>, 이름 <code>SmilePiping3D</code>.</li>
              <li>생성된 폴더의 <code>SmilePiping3D.py</code>를 방금 받은 파일로 덮어씁니다.</li>
              <li>목록에서 선택하고 <b>실행(Run)</b>을 누르면 새 문서에 배관 모델이 만들어집니다.</li>
            </ol>
            <p class="hint">단위: 웹앱 1m = Fusion 100cm(내부 단위). Fusion 화면 단위를 mm로 두면 치수가 그대로 보입니다.</p>`,
          actions: [{ label: '확인', cls: 'accent' }],
        });
      },
    });
  }

  exportObj() {
    this.askSaveName({
      title: '💾 3D 모델(.obj) 저장', def: timestampName('obj'), ext: 'obj', okText: '저장',
      hint: '3D 모델을 다른 프로그램에서 열 수 있는 OBJ 파일입니다.',
      onOk: (name) => {
        const res = buildOBJ(this.root, this.state.name);
        downloadText(name, res.text, 'text/plain;charset=utf-8');
        this.toast(`OBJ 저장 완료 — ${name} · 메쉬 ${res.meshCount}개 / 삼각형 ${res.triCount}개`);
      },
    });
  }

  // ── 도면 이미지 ─────────────────────────────────────────
  applyPlanImage(dataUrl) {
    const img = new Image();
    img.onload = () => {
      this.state.floorPlan.src = dataUrl;
      this.state.floorPlan.aspect = img.naturalWidth / Math.max(1, img.naturalHeight);
      if (this.state.floorPlan.width < 4) this.state.floorPlan.width = 12;
      this.planSrc = null;
      this.applyPlan();
      this.syncPlanInputs();
      this.scheduleSave();
      this.toast('도면을 바닥에 깔았습니다. 투명도·크기를 조절해 보세요.');
    };
    img.onerror = () => this.toast('이미지를 읽지 못했습니다. JPG/PNG 파일을 사용해 주세요.', { type: 'err' });
    img.src = dataUrl;
  }

  syncPlanInputs() {
    const p = this.state.floorPlan;
    const has = !!p.src;
    $('#planControls').hidden = !has;
    $('#planEmpty').hidden = has;
    $('#planVisible').checked = !!p.visible;
    this.syncPlanOptions(!!p.visible);
    $('#planOpacity').value = String(p.opacity);
    $('#planOpacityVal').textContent = Math.round(p.opacity * 100) + '%';
    $('#planWidth').value = String(p.width);
    $('#planWidthVal').textContent = fmt(p.width) + ' m';
    $('#planRot').value = String(p.rot);
    $('#planRotVal').textContent = Math.round(p.rot) + '°';
    $('#planX').value = fmt(p.x);
    $('#planZ').value = fmt(p.z);
    $('#btnPlanUpload').textContent = has ? '다른 도면 올리기' : '도면·현장 사진 올리기';
  }

  // '바닥에 표시'가 꺼져 있으면 그 아래 투명도·크기·회전·위치·도면 지우기를 접는다.
  // (체크하면 다시 펼침 — 페이지 초기 로드·씬 복원 때도 syncPlanInputs가 상태에 맞춰 준다)
  syncPlanOptions(visible) {
    const box = $('#planOptions');
    const cb = $('#planVisible');
    if (box) box.hidden = !visible;
    if (cb) cb.setAttribute('aria-expanded', visible ? 'true' : 'false');
  }

  // 휴대폰 고해상도 사진은 긴 변 2048px · JPEG 0.86로 줄여서 넘긴다.
  // (예전 1600px · 0.82는 멀리 있는 밸브·배관 굵기 차이가 뭉개져 AI가 라인을 놓쳤다 —
  //  사용자 요청 "사진을 확대해서 더 디테일하게 보고 그려줄수없어?")
  readImageFile(file, cb) {
    if (!file) return;
    if (!/^image\//.test(file.type)) { this.toast('이미지 파일만 올릴 수 있습니다.', { type: 'err' }); return; }
    const MAX_SIDE = 2048;
    const QUALITY = 0.86;

    const viaFileReader = () => {
      const reader = new FileReader();
      reader.onload = () => cb(String(reader.result));
      reader.onerror = () => this.toast('이미지를 읽지 못했습니다. JPG/PNG 파일을 사용해 주세요.', { type: 'err' });
      reader.readAsDataURL(file);
    };

    let url = '';
    try { url = URL.createObjectURL(file); } catch (e) { viaFileReader(); return; }

    const img = new Image();
    img.onload = () => {
      let out = null;
      try {
        const w = img.naturalWidth || img.width;
        const h = img.naturalHeight || img.height;
        if (!w || !h) throw new Error('이미지 크기를 읽지 못했습니다.');
        const scale = Math.min(1, MAX_SIDE / Math.max(w, h));
        const tw = Math.max(1, Math.round(w * scale));
        const th = Math.max(1, Math.round(h * scale));
        const canvas = document.createElement('canvas');
        canvas.width = tw;
        canvas.height = th;
        const ctx = canvas.getContext('2d');
        if (!ctx) throw new Error('캔버스를 만들지 못했습니다.');
        ctx.fillStyle = '#ffffff'; // 투명 PNG도 JPEG에서 까맣게 나오지 않도록
        ctx.fillRect(0, 0, tw, th);
        ctx.imageSmoothingEnabled = true;
        if ('imageSmoothingQuality' in ctx) ctx.imageSmoothingQuality = 'high';
        ctx.drawImage(img, 0, 0, tw, th);
        const dataUrl = canvas.toDataURL('image/jpeg', QUALITY);
        if (!dataUrl || dataUrl.indexOf('data:image/jpeg') !== 0 || dataUrl.length < 128) {
          throw new Error('압축 결과가 올바르지 않습니다.');
        }
        canvas.width = 0;
        canvas.height = 0;
        out = dataUrl;
      } catch (e) {
        console.warn('이미지 자동 압축 실패, 원본으로 대체', e);
      } finally {
        if (url) URL.revokeObjectURL(url);
      }
      if (out) cb(out); else viaFileReader();
    };
    img.onerror = () => {
      if (url) URL.revokeObjectURL(url);
      console.warn('이미지 디코드 실패, 원본으로 대체');
      viaFileReader();
    };
    img.src = url;
  }

  // ── AI ─────────────────────────────────────────────────
  // 분석하는 동안 폰 화면이 자동으로 꺼지지 않게 잡아 둔다.
  // Wake Lock은 부가 기능이라, 지원하지 않거나 막힌 브라우저에서는 조용히 넘어간다.
  async acquireWakeLock() {
    try {
      const wl = navigator.wakeLock;
      if (!wl || typeof wl.request !== 'function') return;
      if (this.wakeLock && !this.wakeLock.released) return;
      const sentinel = await wl.request('screen');
      if (!this.aiRunning) {
        // 요청이 늦게 끝났는데 이미 분석이 끝난 경우 — 잡은 화면을 바로 풀어둔다.
        try { if (sentinel && !sentinel.released && typeof sentinel.release === 'function') sentinel.release(); } catch (e) { /* ignore */ }
        return;
      }
      this.wakeLock = sentinel;
      if (sentinel && typeof sentinel.addEventListener === 'function') {
        sentinel.addEventListener('release', () => {
          if (this.wakeLock === sentinel) this.wakeLock = null;
        });
      }
    } catch (e) {
      this.wakeLock = null;
    }
  }

  releaseWakeLock() {
    const sentinel = this.wakeLock;
    this.wakeLock = null;
    try {
      if (sentinel && !sentinel.released && typeof sentinel.release === 'function') {
        const p = sentinel.release();
        if (p && typeof p.catch === 'function') p.catch(() => {});
      }
    } catch (e) { /* 이미 풀렸거나 지원하지 않는 경우 */ }
  }

  showAiProgress() {
    const el = $('#aiProgress');
    if (el) el.hidden = false;
  }

  hideAiProgress() {
    const el = $('#aiProgress');
    if (el) el.hidden = true;
  }

  apiKey() { return localStorage.getItem(KEY_API) || ''; }

  // 예전 기본값(gemini-2.5-flash 등)이 남아 있으면 신규 키에서 거절되므로 한 번만 새 기본값으로 옮긴다.
  // 옮긴 뒤 사용자가 직접 구형 모델을 고르면 그 선택은 존중한다.
  model() {
    let saved = (localStorage.getItem(KEY_MODEL) || '').trim().replace(/^models\//, '');
    const migrated = localStorage.getItem(KEY_MODEL_MIGRATED) === '1';
    if (!migrated) {
      if (saved && LEGACY_MODELS.includes(saved)) {
        saved = DEFAULT_MODEL;
        try { localStorage.setItem(KEY_MODEL, saved); } catch (e) { /* 저장 불가 시 메모리 값 사용 */ }
      }
      try { localStorage.setItem(KEY_MODEL_MIGRATED, '1'); } catch (e) { /* ignore */ }
    }
    return saved || DEFAULT_MODEL;
  }

  // 사진은 최대 6장 · 원본 20MB까지 — 넘으면 안내하고 건너뛴다.
  aiPhotoLimit() { return 6; }
  aiPhotoMaxBytes() { return 20 * 1024 * 1024; }

  async startAI() {
    if (this.aiRunning) {
      this.toast('AI 분석이 아직 진행 중입니다. 끝나면 결과를 알려 드립니다.');
      return;
    }
    const key = this.apiKey();
    if (!key) {
      // 키가 없으면 에러로 막지 않고, 무료 발급 방법을 4단계로 쉽게 안내한다(v90).
      this.openApiKeyGuide({ next: 'ai' });
      return;
    }
    this.openAiPhotos();
  }

  // ── 🆓 무료 Gemini API 키 발급 안내 (v90) ─────────────────────────────
  // 현장직·연령대가 있는 사용자도 그대로 따라 할 수 있게, 한 화면에 4단계 + 붙여넣기 칸을 둔다.
  //  · ✨ AI 분석을 키 없이 누르면 이 안내가 열린다.
  //  · ⚙ 설정·AI 탭의 「무료 API 키 발급 방법 보기」로도 열린다.
  openApiKeyGuide(opts) {
    const next = opts && opts.next;           // 'ai' = 저장 뒤 사진 첨부 창으로 이어 간다
    const cur = this.apiKey();
    this.openModal({
      title: '🆓 무료 API 키 발급 방법',
      wide: true,
      body: `
        <p class="key-lead">이지배관의 <b>✨ AI 분석</b>은 구글 <b>Gemini</b>를 씁니다.
          아래 <b>4단계</b>면 끝나고, <b>돈이 들지 않습니다.</b> (5분)</p>
        <ol class="key-steps">
          <li><span class="key-no">1</span><div class="key-body">
            <b>아래 <span class="key-mark">Google AI Studio 열기</span> 버튼을 누르세요.</b>
            <a class="btn accent key-open" href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">🌐 Google AI Studio 열기</a>
            <span class="key-sub">버튼이 안 열리면 주소를 직접 넣으세요: <b>aistudio.google.com/apikey</b></span>
          </div></li>
          <li><span class="key-no">2</span><div class="key-body">
            <b>본인 구글(Gmail) 계정으로 로그인하세요.</b>
            <span class="key-sub">이미 로그인돼 있으면 그대로 넘어갑니다. 계정이 없으면 <b>[계정 만들기]</b>로 무료로 만들면 됩니다.</span>
          </div></li>
          <li><span class="key-no">3</span><div class="key-body">
            <b>파란 <span class="key-mark">Create API key</span>(API 키 만들기) 버튼을 누르세요.</b>
            <span class="key-sub">프로젝트를 고르라고 나오면 <b>새 프로젝트</b>를 그대로 고르고 <b>[Create]</b>를 누르면 됩니다.</span>
          </div></li>
          <li><span class="key-no">4</span><div class="key-body">
            <b><span class="key-mark">AIza...</span> 로 시작하는 글자를 <span class="key-mark">복사</span>해서,
              아래 칸에 <span class="key-mark">붙여넣고 [저장]</span>을 누르세요.</b>
            <span class="key-sub">글자를 길게 눌러 [복사] → 아래 칸을 길게 눌러 [붙여넣기] 하면 됩니다.</span>
          </div></li>
        </ol>
        <label class="field key-field">여기에 붙여넣기
          <input type="text" id="keyGuideInput" value="${esc(cur)}" placeholder="AIza..."
                 autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false">
        </label>
        <p class="key-safe">🔒 <b>신용카드 등록 없이 무료</b>로 발급되며, 입력한 키는 <b>내 폰(이 브라우저)에만</b> 저장됩니다. 서버로 보내지 않습니다.</p>
        <p class="hint">키가 없어도 3D 배관 그리기 · 도면 깔기 · 인쇄·저장은 그대로 쓸 수 있습니다.</p>`,
      actions: [
        { label: '나중에', cls: 'ghost' },
        { label: '저장', cls: 'accent', keep: true, onClick: () => this.saveApiKeyFromGuide(next) },
      ],
    });
  }

  saveApiKeyFromGuide(next) {
    const el = $('#keyGuideInput');
    const v = el ? String(el.value || '').trim() : '';
    if (!v) {
      this.toast('키를 붙여넣어 주세요 — AIza 로 시작하는 글자입니다.', { type: 'err' });
      return;
    }
    try {
      localStorage.setItem(KEY_API, v);
      localStorage.setItem(KEY_MODEL, this.model());
      localStorage.setItem(KEY_MODEL_MIGRATED, '1');
    } catch (e) { /* 저장 공간이 모자라면 아래 알림 */ }
    const saved = this.apiKey() === v;
    this.closeModal();
    if (!saved) { this.toast('키를 저장하지 못했습니다. 다시 한 번 붙여넣어 주세요.', { type: 'err' }); return; }
    this.toast('API 키를 저장했습니다 — 이제 ✨ AI 분석을 쓸 수 있어요.');
    if (next === 'ai') this.openAiPhotos();
    else if (next === 'settings') this.openSettings();
  }

  // ── AI 사진 첨부 창 (여러 장) ─────────────────────────────
  // 바닥에 깔린 도면이 있으면 첫 사진으로 넣어 두고, 사진을 더 붙일 수 있게 한다.
  openAiPhotos() {
    if (!Array.isArray(this.aiPhotos)) this.aiPhotos = [];
    const plan = this.state.floorPlan && this.state.floorPlan.src;
    if (plan && !this.aiPhotos.length) {
      this.aiPhotos.push({ src: plan, name: '바닥에 깔린 도면', size: 0 });
    }
    this.openModal({
      title: 'AI 자동 분석 · 사진 첨부',
      body: `
        <div class="ai-photo-box">
          <div class="ai-photo-grid" id="aiPhotoGrid"></div>
          <p class="hint" id="aiPhotoHint"></p>
          <div class="ai-photo-btns">
            <button class="btn accent shoot" id="aiPhotoShoot" type="button">📷 바로 촬영</button>
            <button class="btn" id="aiPhotoAdd" type="button">🖼 사진첩에서 추가</button>
            <button class="btn ghost small" id="aiPhotoClear" type="button">전체 비우기</button>
          </div>
          <input type="file" id="aiPhotos" accept="image/*" multiple hidden>
          <!-- 바로 촬영 — 휴대폰에서는 카메라가 바로 열리고, 촬영한 사진이 목록에 들어간다. -->
          <input type="file" id="aiPhotosCam" accept="image/*" capture="environment" hidden>
        </div>
        <p class="hint">현장 사진·도면·손그림을 최대 6장까지 올릴 수 있습니다. <b>📷 바로 촬영</b>으로 지금 현장을 찍어 바로 분석할 수 있습니다.</p>
        <p class="hint">정면 사진과 함께 <b>다른 각도(측면·위쪽) 추가 사진</b>을 올리면 3D 깊이와 배관 연결을 훨씬 정확하게 잡습니다.</p>`,
      actions: [
        { label: 'AI 분석 시작', cls: 'accent', keep: true, onClick: () => this.runAiFromPhotos() },
        { label: '닫기' },
      ],
    });
    const add = $('#aiPhotoAdd', $('#modalRoot'));
    const shoot = $('#aiPhotoShoot', $('#modalRoot'));
    const clear = $('#aiPhotoClear', $('#modalRoot'));
    const input = $('#aiPhotos', $('#modalRoot'));
    const camInput = $('#aiPhotosCam', $('#modalRoot'));
    const grid = $('#aiPhotoGrid', $('#modalRoot'));
    if (add && input) add.addEventListener('click', () => input.click());
    if (shoot && camInput) shoot.addEventListener('click', () => camInput.click());
    if (clear) clear.addEventListener('click', () => { this.aiPhotos = []; this.renderAiPhotos(); });
    if (input) input.addEventListener('change', async (e) => {
      const files = e.target.files ? Array.from(e.target.files) : [];
      e.target.value = ''; // 같은 사진을 다시 골라도 change가 오도록
      await this.addAiPhotos(files);
    });
    if (camInput) camInput.addEventListener('change', async (e) => {
      const files = e.target.files ? Array.from(e.target.files) : [];
      e.target.value = ''; // 다시 찍어도 change가 오도록
      if (!files.length) return;
      await this.addAiPhotos(files);
      // "바로 분석"이 되도록 분석 시작 버튼 위치를 알려 준다(여러 각도로 더 찍을 수 있게 자동 시작은 하지 않는다).
      if (this.aiPhotos.length) this.toast('촬영한 사진을 넣었습니다. 더 찍거나 [AI 분석 시작]을 누르세요.');
    });
    // 썸네일의 × — 누른 사진만 지운다.
    if (grid) grid.addEventListener('click', (e) => {
      const x = e.target && e.target.closest ? e.target.closest('.ai-photo-x') : null;
      if (x) {
        const i = Number(x.dataset.i);
        if (Number.isInteger(i) && i >= 0) { this.aiPhotos.splice(i, 1); this.renderAiPhotos(); }
        return;
      }
    });
    this.renderAiPhotos();
  }

  async addAiPhotos(files) {
    if (!Array.isArray(this.aiPhotos)) this.aiPhotos = [];
    const max = this.aiPhotoLimit();
    const maxBytes = this.aiPhotoMaxBytes();
    let added = 0;
    for (let i = 0; i < files.length; i += 1) {
      const f = files[i];
      if (this.aiPhotos.length >= max) {
        this.toast(`사진은 최대 ${max}장까지만 올릴 수 있습니다.`, { type: 'err' });
        break;
      }
      if (!f || !/^image\//.test(f.type)) {
        this.toast(`${f && f.name ? f.name : '선택한 파일'}: 이미지(JPG/PNG)만 올릴 수 있습니다.`, { type: 'err' });
        continue;
      }
      if (f.size > maxBytes) {
        this.toast(`${f.name}: 사진 용량이 너무 큽니다. 20MB 이하 사진을 써 주세요.`, { type: 'err' });
        continue;
      }
      if (this.aiPhotos.some((p) => p.name === f.name && p.size === f.size)) {
        this.toast(`${f.name}은(는) 이미 올린 사진입니다.`, { type: 'err' });
        continue;
      }
      const src = await this.readImageFileAsync(f);
      if (!src) continue;
      this.aiPhotos.push({ src, name: f.name || `사진 ${this.aiPhotos.length + 1}`, size: f.size });
      added += 1;
      this.renderAiPhotos();
    }
    if (added > 0) this.toast(`사진 ${added}장을 추가했습니다. (${this.aiPhotos.length}/${max})`);
  }

  // readImageFile은 콜백식인데 오류 때 콜백이 오지 않을 수 있어, 기다림에 한도를 둔다.
  readImageFileAsync(file) {
    return new Promise((resolve) => {
      let done = false;
      const finish = (v) => { if (!done) { done = true; resolve(v || null); } };
      const timer = setTimeout(() => finish(null), 8000);
      try {
        this.readImageFile(file, (src) => { clearTimeout(timer); finish(src); });
      } catch (e) {
        clearTimeout(timer);
        finish(null);
      }
    });
  }

  renderAiPhotos() {
    const grid = $('#aiPhotoGrid', $('#modalRoot'));
    if (!grid) return;
    const photos = Array.isArray(this.aiPhotos) ? this.aiPhotos : [];
    const max = this.aiPhotoLimit();
    grid.innerHTML = photos.length
      ? photos.map((p, i) => `
          <div class="ai-photo" title="${esc(p.name || '')}">
            <img src="${p.src}" alt="${esc(p.name || `사진 ${i + 1}`)}">
            <span class="ai-photo-no">${i + 1}</span>
            <button class="ai-photo-x" type="button" data-i="${i}" title="이 사진 빼기" aria-label="${i + 1}번 사진 빼기">×</button>
          </div>`).join('')
      : `<div class="ai-photo-empty">아직 사진이 없습니다.<br><b>📷 바로 촬영</b>으로 지금 현장을 찍거나 <b>🖼 사진첩에서 추가</b>로 올려 주세요.</div>`;
    const hint = $('#aiPhotoHint', $('#modalRoot'));
    if (hint) {
      hint.textContent = photos.length
        ? `사진 ${photos.length}장 / 최대 ${max}장 — 정면과 함께 측면·위쪽 사진을 더 올리면 3D 깊이와 연결이 더 정확해집니다.`
        : `사진을 한 장만 올려도 되고, 현장을 여러 각도에서 찍어 함께 올리면 더 정확합니다. (최대 ${max}장)`;
    }
  }

  // 첨부한 사진들을 한 번에 Gemini로 보낸다.
  async runAiFromPhotos() {
    const photos = (Array.isArray(this.aiPhotos) ? this.aiPhotos : []).map((p) => p.src).filter(Boolean);
    if (!photos.length) {
      this.toast('분석할 사진을 먼저 올려 주세요.', { type: 'err' });
      return;
    }
    // 사진을 처음 올렸고 바닥에 깔 도면이 없다면 첫 사진을 도면으로도 쓴다(예전과 같은 동작).
    if (!this.state.floorPlan.src && photos[0]) this.applyPlanImage(photos[0]);
    // 창은 닫지 않고 그대로 둔 채 내용만 ‘분석 중’으로 바뀐다 — 닫았다 열면
    // 히스토리 항목(뒤로가기)이 어긋나 앞 페이지로 넘어갈 수 있다.
    await this.runAI(photos);
  }

  async runAI(dataUrl) {
    if (this.aiRunning) return; // 한 번에 하나만 — 진행 중인 분석을 다른 창으로 덮어쓰지 않는다.
    const photos = (Array.isArray(dataUrl) ? dataUrl : [dataUrl]).filter(Boolean);
    if (!photos.length) return;
    this.aiRunning = true;
    this.acquireWakeLock(); // 분석하는 동안 폰 화면이 꺼지지 않게 (지원하지 않으면 조용히 무시)
    this.showAiProgress();
    this.openModal({
      title: 'AI 자동 분석',
      body: `<p><span class="loader"></span>사진 ${photos.length}장에서 장비와 배관을 읽는 중입니다. 잠시만 기다려 주세요.</p>
             <p class="hint" id="aiZoomHint">고해상도(2048px) 원본 사진 그대로 읽습니다.</p>
             <p class="hint">분석은 화면을 닫아도 계속됩니다. 결과가 나오면 다시 알려 드립니다.</p>`,
      actions: [],
    });
    try {
      // 사진을 자르지 않고 고해상도 원본 그대로 보낸다 — 4분할 크롭은 AI가 사진마다 다른 시점으로
      // 착각해 방향을 잃는 문제가 있어 뺐다. 깊이·연결은 다른 각도 추가 사진으로 잡는다.
      const parts = await buildAiImageParts(photos);
      const zoomHint = $('#aiZoomHint', $('#modalRoot'));
      if (zoomHint) {
        zoomHint.textContent = `사진 ${photos.length}장(2048px 원본)을 한 번에 분석합니다.`;
      }
      const asked = this.model();
      const { data: res, model: usedModel } = await analyzeImages({ apiKey: this.apiKey(), model: asked, dataUrls: parts });
      if (usedModel && usedModel !== asked) {
        // 구형 모델이 막혀 다른 모델로 성공한 경우 — 다음에도 같은 문제를 겪지 않게 저장해 둔다.
        try { localStorage.setItem(KEY_MODEL, usedModel); localStorage.setItem(KEY_MODEL_MIGRATED, '1'); } catch (e) { /* ignore */ }
        this.toast(`${asked} 모델을 쓸 수 없어 ${usedModel}(으)로 자동 전환했습니다.`);
      }
      const eq = Array.isArray(res.equipment) ? res.equipment : [];
      const pp = Array.isArray(res.pipes) ? res.pipes : [];
      if (!eq.length && !pp.length) throw new Error('이미지에서 장비·배관을 찾지 못했습니다. 다른 사진으로 시도해 보세요.');
      const plan = typeof res.layoutPlan === 'string' ? res.layoutPlan.trim() : '';
      this.openModal({
        title: 'AI 분석 결과',
        body: `
          <div class="ai-result">
            장비 <b>${eq.length}</b>개 · 배관 <b>${pp.length}</b>개를 찾았습니다.<br>
            <span>사진 ${photos.length}장(고해상도 원본)으로 읽었습니다.</span><br>
            ${res.inputKind === 'drawing' ? '<span>도면으로 인식 — 도면에 그려진 것만 배치합니다(자동 연결 없음).</span><br>' : ''}
            ${res.notes ? `<span>${esc(res.notes)}</span>` : ''}
          </div>
          ${plan ? `<div class="ai-plan"><b>구조 정리</b><br>${esc(plan)}</div>` : ''}
          <p class="hint">“씬 교체”를 누르면 지금 씬을 지우고 AI 배치로 바꿉니다. “추가”는 기존 씬에 덧붙입니다.</p>`,
        actions: [
          // keep: true — 열린 창을 먼저 정리한 뒤(closeOverlaysForResult) 배치를 적용한다.
          { label: '씬 교체', cls: 'accent', keep: true, onClick: () => this.applyAiAndClose(res, 'replace') },
          { label: '추가', keep: true, onClick: () => this.applyAiAndClose(res, 'append') },
          { label: '취소' },
        ],
      });
    } catch (e) {
      this.openModal({
        title: 'AI 분석 실패',
        body: `<p class="err-text">${esc(e.message || e)}</p>
               <p class="hint">API 키와 모델을 확인하거나, 사진을 바닥에 깔고 직접 배치해 보세요.</p>`,
        actions: [
          // keep: true — 다음 창을 연 뒤 이 핸들러의 closeModal()이 새 모달까지 닫지 않게 한다.
          { label: '무료 키 발급 방법', keep: true, onClick: () => this.openApiKeyGuide({ next: 'ai' }) },
          { label: '설정 열기', keep: true, onClick: () => this.openSettings() },
          { label: '닫기', cls: 'accent' },
        ],
      });
    } finally {
      this.aiRunning = false;
      this.releaseWakeLock();
      this.hideAiProgress();
    }
  }

  // AI 결과를 적용하기 전에 열린 창(분석 결과 모달·모바일 도구 서랍·속성 창·보기 바)을
  // 모두 닫고, 적용한 뒤에는 새 배치에 맞춰 등각으로 화면을 맞춘다.
  // — 창이 3D 화면을 가리고 있어 결과 그림이 안 보이는 문제를 막는 부분.
  applyAiAndClose(result, mode) {
    try { this.closeOverlaysForResult(); } catch (e) { /* 이미 닫힌 경우 */ }
    let ok = true;
    try {
      this.applyAIResult(result, mode);
    } catch (e) {
      ok = false;
      this.toast(`AI 배치를 적용하지 못했습니다: ${e && e.message ? e.message : e}`, { type: 'err' });
    }
    if (ok) this.setView('iso'); // 새로 들어온 장비가 화면 안에 꽉 차게
    return ok;
  }

  // 히스토리 항목은 한 번만 되돌린다(창마다 되돌리면 페이지가 뒤로 갈 수 있다).
  closeOverlaysForResult() {
    const modal = $('#modalRoot');
    if (modal) modal.hidden = true;
    const body = $('#modalBody');
    if (body) body.innerHTML = '';
    const actions = $('#modalActions');
    if (actions) actions.innerHTML = '';
    const props = $('#props');
    if (props && !props.hidden) {
      props.hidden = true;
      this.selection = null;
    }
    const drawer = $('#drawer');
    if (drawer) drawer.classList.remove('open');
    if (this.viewbarOpen) this.setViewbar(false);
    this.hideAiProgress();
    this.releaseOverlayEntry();
  }

  applyAIResult(result, mode) {
    // 1차 정리(layoutPlan) → 기하 보정(Sanitize) → 장비·배관 생성 → 후처리 보정.
    // 이 경로는 store.js aiResultToScene() 하나만 타므로, 검증 페이지도 같은 코드를 검증한다.
    const { equipment: eq, pipes, report } = aiResultToScene(result);
    if (!eq.length && !pipes.length) throw new Error('채울 장비·배관이 없습니다.');

    this.pushUndo('AI 배치');
    if (mode === 'replace') {
      this.state.equipment = eq;
      this.state.pipes = pipes;
      this.focusView = null;      // v121 — 통째로 바뀐 도면은 전체 보기로
    } else {
      this.state.equipment.push(...eq);
      this.state.pipes.push(...pipes);
    }
    this.selection = null;
    this.rebuild();
    // 보정한 내용을 짧게 알려 준다 — 무엇이 자동으로 바로잡혔는지 보이게.
    const notes = [];
    if (report.straightened) notes.push(`기운 수직관 ${report.straightened}곳 바로 세움`);
    if (report.stood) notes.push(`수직 배관 밸브 ${report.stood}개 세움`);
    if (report.seated) notes.push(`배관 끝 ${report.seated}곳 헤더 윗면에 맞춤`);
    if (report.lifted) notes.push(`묻힌 부속 ${report.lifted}개 올림`);
    if (report.gauged) notes.push(`계기 ${report.gauged}개 관 밖으로`);
    if (report.welded) notes.push(`배관 이음 ${report.welded}곳 붙임`);
    if (report.snapped) notes.push(`끊긴 배관 끝 ${report.snapped}곳 이어 붙임`);
    if (report.branched) notes.push(`허공에 뜬 배관 끝 ${report.branched}곳 연결`);
    if (report.inputKind === 'drawing') notes.push(`도면 그대로 · 열린 끝 ${report.drawHeld || 0}곳 유지`);
    if (report.spread) notes.push(`겹친 장비 ${report.spread}대 띄움`);
    const extra = notes.length ? ` · ${notes.join(' · ')}` : '';
    this.toast(`AI 배치 완료 · 장비 ${eq.length} / 배관 ${pipes.length}${extra}`,
      { action: '되돌리기', onAction: () => this.undo() });
  }

  // ── UI 바인딩 ───────────────────────────────────────────
  bindUI() {
    // 뷰 — 모바일은 접힌 보기 바의 [등각]을 먼저 펼치고, 뷰를 고르면 다시 접는다.
    $$('.vbtn[data-view]').forEach((b) => b.addEventListener('click', () => {
      if (this.viewbarTap(b)) return;
      this.setView(b.dataset.view);
      const bar = $('#viewbar');
      if (bar && bar.classList.contains('open')) this.setViewbar(false);
    }));
    // 펼친 보기 바 바깥(3D 화면·명령창 등)을 누르면 접힌다.
    document.addEventListener('pointerdown', (e) => {
      const bar = $('#viewbar');
      if (!bar || !bar.classList.contains('open')) return;
      if (e.target && e.target.closest && e.target.closest('#viewbar')) return;
      this.setViewbar(false);
    }, true);
    window.addEventListener('resize', () => {
      if (!this.isMobileLayout() && this.viewbarOpen) this.setViewbar(false);
    });
    // 👁️ 집중 보기 상단 배너 (v121) — −1칸/+1칸 · 전체 보기
    const fbMinus = $('#focusMinus');
    if (fbMinus) fbMinus.addEventListener('click', () => this.setFocusHops(-1));
    const fbPlus = $('#focusPlus');
    if (fbPlus) fbPlus.addEventListener('click', () => this.setFocusHops(1));
    const fbClear = $('#focusClear');
    if (fbClear) fbClear.addEventListener('click', () => this.clearFocusView());
    // 📏 치수 버튼 — 선택 배관만 → 전체 → 끔 순환 (localStorage에 기억 · v139)
    const btnDims = $('#btnDims');
    if (btnDims) btnDims.addEventListener("click", () => this.cycleDimMode());
    // 📝 메모 — 지금 커서 자리에 독립 메모를 단다 (v114)
    const btnMemo = $('#btnMemo');
    if (btnMemo) btnMemo.addEventListener('click', () => this.openNewNote());
    // 피팅값 자동계산 — 배관 탭 스위치(조이스틱 버튼과 같은 상태)
    const fitSw = $('#fitAutoSwitch');
    if (fitSw) fitSw.addEventListener('change', () => this.setFitAuto(!!fitSw.checked, true));
    // ✏️ 손 그리기 토글 — 모바일에서는 접힌 보기 바에도 항상 보인다.
    const btnHand = $('#btnHand');
    if (btnHand) btnHand.addEventListener('click', () => this.setHandMode(!this.handMode));

    // 탭
    $$('#tabs .tab').forEach((t) => t.addEventListener('click', () => {
      $$('#tabs .tab').forEach((x) => x.classList.toggle('active', x === t));
      $$('.tabpane').forEach((p) => p.classList.toggle('active', p.dataset.pane === t.dataset.tab));
    }));

    // 장비 버튼 (카테고리별)
    const grid = $('#equipGrid');
    const icons = {
      header: '▬', hx: '▭', pump: '◉', vpump: '⊕', tank: '▮', stank: '▯', rtank: '▣', panel: '▤',
      valve: '✳', bfly: '⊗', yvalve: '⊘', ball: '⊙', check: '◑', safety_valve: '⌂',
      bellows: '≡', elbow: '⌐', tee: '┳', reducer: '◁', flange: '◎', support: '⊥', rack: '⌸', gauge: '◐', thermometer: '🌡',
      nipple: '⬡', elbow45: '◜', cap: '◕', union: '⋈', flow: '⏲', steam_trap: '♨', mov: 'Ⓜ',
    };
    EQUIP_CATEGORIES.forEach((cat) => {
      const types = typesByCategory(cat.id);
      if (!types.length) return;
      const head = document.createElement('div');
      head.className = 'equip-cat';
      head.textContent = cat.label;
      grid.appendChild(head);
      types.forEach((type) => {
        const t = EQUIP_TYPES[type];
        const b = document.createElement('button');
        b.className = 'equip-btn';
        b.dataset.type = type;            // 🎓 튜토리얼이 지금 눌러야 할 버튼을 짚어 줄 때 쓴다(v90)
        b.title = `${t.label} · ${t.defaults.w}×${t.defaults.h}×${t.defaults.d} m`;
        b.innerHTML = `<span class="ico">${icons[type] || '■'}</span><span class="lbl">${t.label}</span>
          <span class="sub">${t.defaults.w}×${t.defaults.h}×${t.defaults.d} m</span>`;
        b.addEventListener('click', () => this.chooseAndAdd(type, true));
        grid.appendChild(b);
      });
    });

    // 배관 옵션
    const boreSel = $('#newBore');
    Object.keys(BORES).forEach((b) => {
      const o = document.createElement('option');
      o.value = b;
      o.textContent = `${b} (${BORES[b].mm}mm)`;
      boreSel.appendChild(o);
    });
    boreSel.value = '100A';

    const matSel = $('#newMaterial');
    Object.keys(MATERIALS).forEach((m) => {
      const o = document.createElement('option');
      o.value = m;
      o.textContent = MATERIALS[m].label;
      matSel.appendChild(o);
    });
    matSel.value = 'carbon';

    $('#btnDrawPipe').addEventListener('click', () => this.setDrawMode(!this.drawMode));
    $('#draftUndo').addEventListener('click', () => { this.draft.pop(); this.updateDraft(); });
    $('#draftFinish').addEventListener('click', () => this.finishDraft());
    $('#draftCancel').addEventListener('click', () => this.setDrawMode(false));

    // 속성 패널 이벤트 (위임)
    const body = $('#propBody');
    // 고스트 클릭 차단 — 창을 연 직후 350ms 동안 창 안으로 들어오는 터치·마우스·클릭·초점을
    // 캡처 단계에서 먼저 잡아 막는다. 그래야 3D 탭의 후속 click이 '이름' 입력칸에 닿지 않고,
    // 같은 좌표에 있던 [삭제]·[위치 이동] 버튼이 잘못 눌리지도 않는다.
    const propsPanel = $('#props');
    const swallow = (ev) => {
      ev.preventDefault();
      ev.stopPropagation();
      if (ev.stopImmediatePropagation) ev.stopImmediatePropagation();
    };
    const blockGhost = (ev) => {
      const now = performance.now();
      const isStart = ev.type === 'pointerdown' || ev.type === 'touchstart';
      if (isStart) {
        // 창 안을 손·마우스로 직접 누른 것 — 하드 창(350ms) 안이면 이 누름도 버퍼고,
        // 그 뒤라면 이제부터 오는 클릭·초점은 모두 정상이다.
        if (now < this.propsGuardUntil) { swallow(ev); return; }
        this.propsRealDownAt = now;
        this.propsGhostUntil = 0;
        return;
      }
      const hard = now < this.propsGuardUntil;
      // 앞선 '창 안 누름'도, 키 입력도 없이 오는 마우스·클릭·초점 = 3D 탭의 후속(고스트)
      const compat = /^(mousedown|mouseup|click|focusin)$/.test(ev.type);
      const ghostLike = compat && now < this.propsGhostUntil
        && (now - this.propsRealDownAt) > 400 && (now - this.propsLastKeyAt) > 400;
      if (!hard && !ghostLike) return;
      if (ev.type === 'focusin') {
        const t = ev.target;
        if (t && /INPUT|TEXTAREA|SELECT/.test(t.tagName || '') && typeof t.blur === 'function') t.blur();
        return;
      }
      swallow(ev);
    };
    ['pointerdown', 'pointerup', 'touchstart', 'touchend', 'mousedown', 'mouseup', 'click', 'focusin']
      .forEach((type) => propsPanel.addEventListener(type, blockGhost, { capture: true, passive: false }));
    // 키보드로 옮겨 다니는 초점은 막지 않는다.
    document.addEventListener('keydown', () => { this.propsLastKeyAt = performance.now(); }, true);

    body.addEventListener('input', (ev) => {
      const spec = this.getSelectedSpec();
      if (!spec) return;
      const t = ev.target;
      // 📝 메모 — 입력하는 대로 3D 라벨도 따라 바뀐다
      if (t.dataset.memo) {
        spec.memo = String(t.value || '').slice(0, 160);
        this.refreshMemos();
        return;
      }
      if (t.dataset.f === 'bore1' || t.dataset.f === 'bore2') {
        // 레듀샤·티 — 관경이 바뀌면 길이도 바뀐다. 물린 면을 그 자리에 두고 자유단으로만 자란다.
        const field = t.dataset.f;
        const face = equipConnectFaces(spec).find((f) => f.nid === (field === 'bore2' ? 'faceB' : 'faceA'));
        const prevPoint = face ? { ...face.tip } : null;
        this.pushUndo(field === 'bore2' ? '2차 관경' : '1차 관경');
        this.resizeKeepingMate(spec, () => {
          spec[field] = t.value;
          spec.w = fittingNaturalWidth(spec.type, spec.bore1, spec.bore2);
        });
        this.refreshScene();
        // 레듀샤 2차 관경 — 출구에 물린 밸브·부속·배관 관경도 함께 맞춘다 (v114 · 제보 `#42860`)
        if (spec.type === 'reducer' && field === 'bore2' && BORES[spec.bore2]) {
          const bore2 = spec.bore2;
          const n = this.syncChainBore(spec, 'faceB', bore2, prevPoint);
          this.setCmdBore(bore2, true);
          this.refreshScene();
          this.renderProps();
          this.toast(`레듀샤 2차 관경 ${bore2} — 출구에 이어진 밸브·배관 ${n}개를 같은 관경으로 맞췄습니다`
            + ` · 작업 관경 ${bore2}`);
          return;
        }
        // 티는 접속구 관경 표시(📍 직진 A 100A 등)도 같이 바뀌어야 한다.
        if (spec.type === 'tee') this.renderProps();
        return;
      }
      // 열교환기 헤드 타입 — 양쪽 둥근 ↔ 한쪽 둥근 ↔ 양쪽 평판
      if (t.dataset.f === 'hxType') {
        this.pushUndo('헤드 타입');
        spec.hxType = HX_TYPES.includes(t.value) ? t.value : 'both';
        this.refreshScene();
        this.renderProps();
        return;
      }
      // 펌프 모양 — 입형 다단 ↔ 횡형 엔드석션 ↔ 측면 모터(기존). 노즐 자리도 모양에 맞춰 바뀐다.
      if (t.dataset.f === 'pumpType') {
        const next = PUMP_TYPES.includes(t.value) ? t.value : PUMP_DEFAULT_TYPE;
        if (pumpTypeOf(spec) === next) return;
        this.pushUndo('펌프 모양');
        spec.pumpType = next;
        // 모양별 기본 비율로 다시 잡는다 — 세로로 긴 입형이 납작하게 찌그러지지 않게.
        const pd = PUMP_DEFAULT_SIZE[next] || PUMP_DEFAULT_SIZE.side;
        spec.w = pd.w; spec.h = pd.h; spec.d = pd.d;
        this.refreshScene();
        this.renderProps();
        this.toast(`펌프 모양 — ${PUMP_TYPE_LABELS[next]} · 노즐 자리 ${next === 'vertical' ? '좌·우 일직선' : (next === 'horizontal' ? '앞 흡입·위 토출' : '앞 흡입·위 토출(측면 모터)')}`);
        return;
      }
      // 티 분기 방향 — 위·아래·앞·뒤로 90°씩 돌리고 분기 접속구 좌표를 다시 계산한다.
      if (t.dataset.f === 'branch') {
        this.pushUndo('분기 방향');
        spec.branch = TEE_BRANCHES.includes(t.value) ? t.value : 'up';
        this.refreshScene();
        this.renderProps();
        return;
      }
      // 밸브·피팅 관경을 바꾸면 몸체·플랜지·핸들 크기를 그 외경 비율로 다시 잡는다.
      //  · 50A→80A처럼 키울 때 중심을 기준으로 양쪽으로 커지면 상류 배관·레듀샤를 파고든다.
      //    물려 있던 면을 0mm로 고정하고 자유단 방향으로만 자라게 한다(`31603`).
      if (t.dataset.f === 'bore' && isBoreSized(spec.type)) {
        const r = this.resizeKeepingMate(spec, () => {
          spec.bore = BORES[t.value] ? t.value : SIZE_REF_BORE;
          applyBoreSize(spec);
        });
        this.refreshScene();
        this.renderProps();
        if (r.kept) this.toast(`관경 ${spec.bore} — 연결부 그대로, 자유단 쪽으로만 커졌습니다`);
        return;
      }
      // 엘보 관경을 바꾸면 외경·곡률·접합면 폭을 다시 뽑는다.
      if (t.dataset.f === 'bore' && (spec.type === 'elbow' || spec.type === 'elbow45')) {
        this.resizeKeepingMate(spec, () => {
          spec.bore = BORES[t.value] ? t.value : '100A';
          const d = elbowDims(spec.type, spec.bore);
          spec.w = d.face;
          spec.h = d.r * 2;
          spec.d = d.r * 2;
        });
        this.refreshScene();
        this.renderProps();
        return;
      }
      // 방향(수평·수직)을 바꾸면 배관 축 벡터보다 이 선택을 우선한다.
      if (t.dataset.f === 'axis') {
        spec.axis = t.value === 'y' ? 'y' : (t.value === 'z' ? 'z' : 'x');
        delete spec.dir;
        this.refreshScene();
        this.renderProps();
        return;
      }
      // 노즐 관경 — 그 방향 노즐을 바로 다시 그린다(없음이면 없앤다).
      if (t.dataset.noz) {
        setNozzle(spec, t.dataset.noz, t.value);
        this.refreshScene();
        this.renderProps();
        return;
      }
      // 열교환기 자유 노즐 — 위치·방향·관경·연결 타입을 바꾸면 3D와 노즐 카드를 바로 다시 그린다.
      if (t.dataset.nozAt || t.dataset.nozDir || t.dataset.nozBore || t.dataset.nozConn) {
        const nid = t.dataset.nozAt || t.dataset.nozDir || t.dataset.nozBore || t.dataset.nozConn;
        const patch = t.dataset.nozAt ? { at: t.value }
          : (t.dataset.nozDir ? { dir: t.value }
            : (t.dataset.nozConn ? { conn: nozzleConnOf(t.value) } : { bore: t.value }));
        this.pushUndo('노즐 수정');
        setHxNozzle(spec, nid, patch);
        this.refreshScene();
        this.renderProps();
        return;
      }
      // 탱크 자유 노즐 — 벽면·높이·가로·관경·연결 타입을 바꾸면 3D와 노즐 카드를 바로 다시 그린다.
      if (t.dataset.tnzFace || t.dataset.tnzBore || t.dataset.tnzConn || t.dataset.tnzH || t.dataset.tnzHmm
        || t.dataset.tnzU || t.dataset.tnzUmm || t.dataset.tnzV || t.dataset.tnzVmm) {
        const d = t.dataset;
        const nid = d.tnzFace || d.tnzBore || d.tnzConn || d.tnzH || d.tnzHmm || d.tnzU || d.tnzUmm || d.tnzV || d.tnzVmm;
        const cur = tankNozzlesOf(spec).find((n) => n.nid === nid);
        if (!cur) return;
        const patch = {};
        const span = tankHeightSpan(spec);
        if (d.tnzFace) patch.face = t.value;
        else if (d.tnzBore) patch.bore = t.value;
        else if (d.tnzConn) patch.conn = nozzleConnOf(t.value);
        else if (d.tnzH) { if (t.value !== 'custom') patch.h = Number(t.value); else return; }
        else if (d.tnzHmm) {
          const mm = parseFloat(t.value);
          if (!Number.isFinite(mm)) return;
          patch.h = Math.max(0, Math.min(1, mm / 1000 / span));
        } else if (d.tnzU) { if (t.value !== 'custom') patch.u = Number(t.value); else return; }
        else if (d.tnzUmm) {
          const mm = parseFloat(t.value);
          if (!Number.isFinite(mm)) return;
          patch.u = Math.max(-1, Math.min(1, mm / 1000 / tankLatScale(spec, cur.face)));
        } else if (d.tnzV) { if (t.value !== 'custom') patch.v = Number(t.value); else return; }
        else if (d.tnzVmm) {
          const mm = parseFloat(t.value);
          if (!Number.isFinite(mm)) return;
          patch.v = Math.max(-1, Math.min(1, mm / 1000 / tankDepthScale(spec)));
        }
        if (!Object.keys(patch).length) return;
        this.pushUndo('노즐 수정');
        setTankNozzle(spec, nid, patch);
        this.refreshScene();
        this.renderProps();
        return;
      }
      if (t.dataset.f) {
        let v = t.type === 'number' ? parseFloat(t.value) : t.value;
        if (t.type === 'number' && !Number.isFinite(v)) return;
        // MOV 밸브 구동부 스타일·구동기 색 (v145)
        if (t.dataset.f === 'movStyle') {
          const next = MOV_STYLES.includes(v) ? v : 'diaphragm';
          if (movStyleOf(spec) === next) return;
          this.pushUndo('MOV 구동부');
          spec.movStyle = next;
          this.refreshScene();
          this.renderProps();
          this.toast(`MOV 구동부 — ${MOV_STYLE_LABELS[next]}`);
          return;
        }
        if (t.dataset.f === 'actColor') {
          const next = /^#[0-9a-f]{6}$/i.test(String(v)) ? String(v).toLowerCase() : MOV_ACT_DEFAULT;
          if (movActColorOf(spec) === next) return;
          this.pushUndo('MOV 구동기 색');
          spec.actColor = next;
          this.refreshScene();
          this.renderProps();
          return;
        }
        if (t.dataset.f === 'name') v = String(v);
        // 엘보 회전값을 직접 바꾸면 자동 방향(inDir/outDir)을 풀고 도면 축 기준으로 놓는다.
        if (t.dataset.f === 'rot' && (spec.type === 'elbow' || spec.type === 'elbow45')) {
          delete spec.inDir;
          delete spec.outDir;
        }
        // 배관 축에 맞춰 놓인 부속도 회전값을 직접 바꾸면 진행 방향을 풀고 축 기준(수평)으로 돌린다.
        if (t.dataset.f === 'rot') delete spec.dir;
        // 계기 — 가로를 바꾸면 높이·폭도 같은 비율로 커진다(다이얼은 언제나 동그랗다, v95).
        if (t.dataset.f === 'w' && GAUGE_TYPES.has(spec.type)) {
          const ratio = Math.max(0.05, v) / Math.max(0.01, Number(spec.w) || 0.1);
          spec.w = v;
          spec.h = Math.round((Number(spec.h) || 0.17) * ratio * 1000) / 1000;
          spec.d = Math.round((Number(spec.d) || 0.10) * ratio * 1000) / 1000;
          this.refreshScene();
          this.renderProps();
          return;
        }
        // 길이(가로)를 바꾸면 몸체가 양쪽으로 커져 연결부를 파고들 수 있다 — 물린 면 고정.
        if (t.dataset.f === 'w' && spec.kind !== 'pipe') {
          this.resizeKeepingMate(spec, () => { spec.w = v; });
          this.refreshScene();
          return;
        }
        spec[t.dataset.f] = v;
        this.refreshScene();
        // 직접 고르기로 색을 바꿈 — 다시 그리지 않고 칩·머리 글자만 맞춘다
        if (t.dataset.f === 'color') this.syncColorChips(spec);
        if (t.dataset.f === 'conn') this.renderProps();
      } else if (t.dataset.ptf) {
        const i = Number(t.dataset.pt);
        const v = parseFloat(t.value);
        if (!Number.isFinite(v) || !spec.points[i]) return;
        spec.points[i][t.dataset.ptf] = v;
        this.refreshScene();
        this.updatePipeSummary();
        // 점을 직접 옮겨 탱크 벽면 가까이 대면 그 자리에 노즐이 맞춰진다 (v72).
        const fi = this.autoFitTankNozzle(spec, i);
        if (fi) {
          this.rebuild();
          this.renderProps();
          this.toast(fi.text);
        }
      }
    });
    // ✂ 직관 절단 길이 입력 — 다 쓰고 Enter·포커스 이동(change)했을 때 한 번에 반영한다.
    //  (input마다 반영하면 속성 창이 다시 그려져 커서 자리를 잃는다)
    body.addEventListener('change', (ev) => {
      const t = ev.target;
      if (!t || !t.dataset) return;
      // 고른 여러 개에 직접 고른 색을 한 번에 — 칩과 같다(창을 다시 그려 칩이 맞춰진다)
      if (t.dataset.pcol) { this.setSelectedColor(t.value); return; }
      // 3축 회전 각도(도) 직접 입력 (v114)
      if (t.dataset.rotf) { this.setRotField(t.dataset.rotf, t.value); return; }
      // v122 — 속성 창 맨 위 치수(mm) 입력 · 구간 고르기
      if (t.dataset.dimseg) { this.applyDimQuick(t); return; }
      if ('dimsel' in t.dataset) {
        const spec = this.getSelectedSpec();
        const seg = Number(t.value);
        if (!spec || !Array.isArray(spec.points)) return;
        this.dimQuickPipe = spec.id;
        this.dimQuickSeg = seg;
        // 다시 그리지 않고 제자리에서 숫자만 바꾼다 — 입력 중 포커스·스크롤을 잃지 않게
        const inp = body.querySelector('[data-dimseg]');
        const pts = spec.points;
        const a = pts[seg - 1], b = pts[seg];
        if (inp && a && b) {
          inp.dataset.dimseg = String(seg);
          inp.value = String(Math.round(Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z) * 1000));
        }
        // 아래 설명줄도 그 구간 값으로 바꾼다(다시 그리지 않고 제자리에서)
        const sub = body.querySelector('.dim-quick-sub');
        if (sub && a && b) {
          const s = this.segCutInfo(spec, seg);
          const cen = Math.round(Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z) * 1000);
          const cut = s && s.cut > 0.0005 ? Math.round(s.cut * 1000) : null;
          const fits = (s && s.fa && s.fb && s.fa.label === s.fb.label && Math.abs(s.fa.std - s.fb.std) < 0.0005)
            ? `${s.fa.label} ${Math.round(s.fa.std * 1000)}×2`
            : [s && s.fa, s && s.fb].filter(Boolean).map((f) => `${f.label} ${Math.round(f.std * 1000)}`).join(' + ');
          sub.textContent = `중심선 ${cen.toLocaleString()}mm`
            + (cut != null ? ` · 직관 ${cut.toLocaleString()}mm` : '')
            + (fits ? ` · ${fits}` : '');
        }
        return;
      }
      if (!t.dataset.cutseg) return;
      const spec = this.getSelectedSpec();
      if (!spec) return;
      this.setSegCut(spec, Number(t.dataset.cutseg), t.value);
    });
    body.addEventListener('keydown', (ev) => {
      const t = ev.target;
      if (!t || !t.dataset) return;
      if (!t.dataset.cutseg && !t.dataset.rotf && !t.dataset.dimseg) return;
      if (ev.key === 'Enter') { ev.preventDefault(); t.blur(); }
    });
    body.addEventListener('click', (ev) => {
      const btn = ev.target.closest('[data-act]');
      if (!btn) return;
      const act = btn.dataset.act;
      const spec = this.getSelectedSpec();
      if (!spec) return;
      if (act === 'multitoggle') {
        this.multiMode = !this.multiMode;
        if (!this.multiMode) this.multiSel = [];
        // 고르는 동안에는 ✋ 드래그 이동을 잠시 꺼 둔다 — 켜 두면 3D 탭이 선택이 아니라
        // 드래그 시작으로 잡혀 다른 것을 고를 수 없다(다 고른 뒤 다시 켜면 같이 끌 수 있다).
        const draggedOff = this.multiMode && this.moveDrag;
        if (draggedOff) {
          this.moveDrag = false;
          if (this.renderer) {
            this.renderer.domElement.classList.remove('move-drag');
            const vp = $('#viewport');
            if (vp) vp.classList.remove('move-drag');
          }
        }
        this.renderProps();
        this.refreshHighlight();
        this.refreshDims();
        this.toast(this.multiMode
          ? `☑️ 여러 개 선택 켜짐${draggedOff ? ' (드래그 이동은 잠시 꺼 둠)' : ''} — 3D에서 다른 장비·부속·배관을 톡톡 누르면 함께 골라집니다.`
          : '여러 개 선택을 껐습니다 — 하나씩 고릅니다.');
        return;
      }
      if (act === 'linkall') { this.linkAllConnected(); return; }
      if (act === 'focusisolate') { this.startFocusView('isolate'); return; }
      if (act === 'focusnear') { this.startFocusView('near'); return; }
      if (act === 'focuspicked') { this.startFocusView('picked'); return; }
      if (act === 'focusclear') { this.clearFocusView(); return; }
      if (act === 'join2') { this.joinSelectedPair(); return; }
      if (act === 'selremove') { this.removeFromSelection(btn.dataset.kind, btn.dataset.id); return; }
      if (act === 'selonly') { this.selectOnly(btn.dataset.kind, btn.dataset.id); return; }
      if (act === 'selclear') { this.clearSelection(); return; }
      if (act === 'copyall') { this.copyAllSelected(); return; }
      if (act === 'delall') { this.deleteSelected(); return; }
      if (act === 'del') this.deleteSelected();
      else if (act === 'dimapply') { this.applyDimQuick(btn.closest('.dim-quick') ? btn.closest('.dim-quick').querySelector('[data-dimseg]') : null); return; }
      else if (act === 'from') this.fromHere();
      else if (act === 'fromend') this.togglePipeEnd();
      else if (act === 'insert') this.openInsertPicker();
      else if (act === 'noz') this.nozContinue(btn.dataset.dir);
      else if (act === 'nozgo') this.nozContinue(btn.dataset.nid);
      else if (act === 'port') this.portContinue(btn.dataset.port);
      else if (act === 'mv') { if (btn.blur) btn.blur(); this.moveSelectedStep(btn.dataset.axis, Number(btn.dataset.sign), (this.moveStep || 500) / 1000); }
      else if (act === 'mvstep') {
        // 보폭 — 10·50·100·500·1000mm (v73에서 50mm 추가)
        const mm = Number(btn.dataset.mm);
        if (!mm) return;
        this.moveStep = mm;
        this.renderProps();
        this.toast(`이동 보폭 ${mm}mm`);
      }
      else if (act === 'magnet') { this.setMagnetSnap(!this.magnetSnap); }
      else if (act === 'alignsnap') { this.snapSelectedToNearest(); return; }
      else if (act === 'pickalign' || act === 'pickaligny' || act === 'pickalign3d') {
        this.togglePickAlign(act === 'pickaligny' ? 'y' : (act === 'pickalign3d' ? 'all' : 'xz'));
        return;
      }
      else if (act === 'pickaim') { this.togglePickAim(spec); return; }
      else if (act === 'mvdrag') {
        this.moveDrag = !this.moveDrag;
        this.renderProps();
        if (this.renderer) {
          this.renderer.domElement.classList.toggle('move-drag', !!this.moveDrag);
          const vp = $('#viewport');
          if (vp) vp.classList.toggle('move-drag', !!this.moveDrag);
        }
        this.toast(this.moveDrag
          ? '✋ 드래그 이동 — 3D 바닥을 끌어 선택한 것을 옮기세요. 다시 누르면 꺼집니다.'
          : '드래그 이동을 껐습니다 — 화면은 다시 회전·확대입니다.');
      }
      else if (act === 'nozadd') {
        this.pushUndo('노즐 추가');
        if (TANK_NOZ_TYPES.has(spec.type)) addTankNozzle(spec); else addHxNozzle(spec);
        this.refreshScene();
        this.renderProps();
      } else if (act === 'nozdel') {
        this.pushUndo('노즐 삭제');
        if (TANK_NOZ_TYPES.has(spec.type)) removeTankNozzle(spec, btn.dataset.nid);
        else removeHxNozzle(spec, btn.dataset.nid);
        this.refreshScene();
        this.renderProps();
      } else if (act === 'nozpreset') {
        this.pushUndo('노즐 프리셋');
        if (TANK_NOZ_TYPES.has(spec.type)) applyTankPreset(spec, btn.dataset.preset);
        else applyHxPreset(spec, btn.dataset.preset);
        this.refreshScene();
        this.renderProps();
      }
      else if (act === 'pcol') { this.setSelectedColor(btn.dataset.col || ''); }
      else if (act === 'teeBranch') { this.teeBranchAim(spec, btn.dataset.cycle === '1'); }
      else if (act === 'copy') this.copySelected();
      else if (act === 'paste') this.pasteClipboard();
      else if (act === 'dup') this.duplicateSelected();
      else if (act === 'rot3') {
        // 3축 회전 — 어떤 장비·부속이든 좌·우(yaw)·위·아래(pitch)·축(roll)으로 45°씩.
        const k = btn.dataset.k;
        const dStep = Number(btn.dataset.d) || 0;
        // ── 계기(압력계·온도계) · 외벽 용접 소켓·니쁠 — 배관 외벽을 따라 공전 (v98 · v147) ─────────
        // 파이프에 매달린 계기는 제자리 중심 회전을 하면 니쁠·다이얼이 배관 속을 파고들었다.
        // 좌·우와 위·아래는 **관 중심축 둘레를 따라 외벽에 0mm로 붙은 채 공전**하고,
        // 축 회전(roll)은 다이얼 케이스만 제자리에서 돌린다(헤드 회전과 같은 값).
        // v147 — 용접 소켓·외벽 니쁠도 같은 공전 규칙(외벽 접합 0mm 유지).
        if (isSideMounted(spec)) {
          const gaugeLike = GAUGE_TYPES.has(spec.type);
          if (k === 'reset') {
            this.pushUndo(gaugeLike ? '계기 자리 초기화' : '외벽 부속 자리 초기화');
            delete spec.yaw; delete spec.pitch; delete spec.roll;
            const ok = attachGaugeToPipe(this.state.pipes, spec);
            this.refreshScene();
            this.renderProps();
            this.toast(ok ? (gaugeLike ? '🌡️ 계기를 배관 외벽에 다시 맞췄습니다' : '🔩 외벽 부속을 배관 외벽에 다시 맞췄습니다') : '붙일 배관을 찾지 못해 자세만 초기화했습니다');
            return;
          }
          if (k === 'roll') {
            if (!gaugeLike) {
              this.toast('🔩 용접 소켓·외벽 니쁠은 원통 대칭이라 축 회전해도 모양이 같습니다 — ↺ 좌·위·아래로 배관 둘레를 따라 공전하세요');
              return;
            }
            this.pushUndo('헤드(다이얼) 회전');
            const next = norm180(norm180(spec.headRot) + dStep);
            if (next) spec.headRot = next; else delete spec.headRot;
            this.refreshScene();
            this.renderProps();
            this.toast(`🔄 헤드(다이얼) ${next}° — 니쁠·스템은 제자리`);
            return;
          }
          // yaw · pitch → 관 축 둘레 공전. 위·아래는 반대 방향으로 돌려 네 방향이 모두 다르게 보이게 한다.
          //  · undo 를 **먼저** 쌓아야 공전 전 자리로 돌아온다(공전은 normal·위치를 바로 바꾼다).
          const deg = k === 'pitch' ? -dStep : dStep;
          this.pushUndo(gaugeLike ? '계기 공전' : '외벽 부속 공전');
          const moved = orbitGaugeOnPipe(this.state.pipes, spec, deg);
          if (!moved) {
            this.undoStack.pop();
            this.toast(gaugeLike ? '배관에 붙은 계기만 공전할 수 있습니다 — 붙일 배관을 찾지 못했습니다'
              : '배관에 붙은 용접 소켓·니쁠만 공전할 수 있습니다 — 붙일 배관을 찾지 못했습니다', { type: 'err' });
            return;
          }
          // 공전 결과는 normal·위치에 남는다 — 각도 누적값은 비운다.
          delete spec.yaw; delete spec.pitch;
          this.refreshScene();
          this.renderProps();
          this.toast(gaugeLike
            ? `🌡️ 계기를 배관 외벽을 따라 ${Math.abs(dStep)}° 공전 — 니쁠 접합 0mm 유지`
            : `🔩 ${spec.type === 'socket' ? '용접 소켓' : '외벽 니쁠'}을 배관 외벽을 따라 ${Math.abs(dStep)}° 공전 — 용접 자리 0mm 유지`);
          return;
        }
        // 양쪽이 배관·장비에 물린 인라인 부속은 제자리 회전하면 반대쪽 접합이 뜨거나 배관을 파고든다 (v98).
        // v153 — 그래도 회전축이 **유로 축과 나란하면**(수직 체크밸브의 좌·우 45° = 월드 Y 둘레)
        //  접합면 0.0mm를 그대로 유지한 채 배관 축 둘레로 제자리 회전한다. (사진 34872)
        let spinInPlace = false;
        if ((k === 'yaw' || k === 'pitch') && this.matedFaceCount(spec) >= 2) {
          const flow = equipFlowAxis(spec);
          let rotAx;
          if (k === 'yaw') rotAx = { x: 0, y: 1, z: 0 };
          else {
            const hl = Math.hypot(flow.x, flow.z);
            rotAx = hl > 1e-3 ? { x: -flow.z / hl, y: 0, z: flow.x / hl } : { x: 1, y: 0, z: 0 };
          }
          const par = Math.abs(flow.x * rotAx.x + flow.y * rotAx.y + flow.z * rotAx.z);
          if (par < 0.99) {
            this.toast('양쪽이 배관에 물려 이 방향은 못 돌립니다 — 수직 부속은 좌·우 45°(관 축), 가로 부속은 축 회전을 쓰세요', { type: 'err' });
            return;
          }
          spinInPlace = true;
        }
        this.pushUndo('3축 회전');
        // 회전 전에 '지금 닿아 있는 접속면'을 기억해 둔다 — 회전 뒤 그 자리에 다시 앉힌다.
        const anchor = this.connectionAnchor(spec);
        const eb = this.elbowFacesFor(spec);      // v128 — 회전 전 엘보 출구 자리
        if (k === 'reset') {
          delete spec.yaw; delete spec.pitch; delete spec.roll;
        } else if (k === 'roll') {
          const next = ((handleRotOf(spec) + Number(btn.dataset.d)) % 360 + 360) % 360;
          if (next) spec.roll = next; else delete spec.roll;
        } else if (k === 'yaw' || k === 'pitch') {
          const next = norm180(norm180(spec[k]) + Number(btn.dataset.d));
          if (next) spec[k] = next; else delete spec[k];
        }
        const kept = this.reseatFitting(spec, anchor);
        // v128 — 엘보는 돌린 뒤 커서를 **새 출구 면**으로 옮긴다(다음 `2000`이 회전 방향으로 나가게).
        const synced = eb ? this.syncCursorToElbow(spec, eb) : false;
        this.refreshScene();
        this.renderProps();
        this.toast(`회전 — 좌우 ${norm180(spec.yaw)}° · 위아래 ${norm180(spec.pitch)}° · 축 ${handleRotOf(spec)}°`
          + (kept ? ' · 연결면 유지' : '') + (spinInPlace ? ' · 접합면 0.0mm 유지' : '') + (synced ? ' · 커서는 새 출구로' : ''));
      }
      else if (act === 'pickfl') {
        // 끼인 플랜지 바로 고르기 — 3D에서 판을 눌러도 밸브 자기 판에 가려지기 쉬운 것들 (v93)
        const id = btn.dataset.id;
        if (id && this.state.equipment.some((e) => e.id === id)) this.select('equipment', id);
      }
      else if (act === 'yflip') {
        // Y자 스트레이너 — 배관 유로·플랜지·관경은 그대로 두고 Y 바스켓만 앞뒤 180° 반전한다 (v92).
        if (spec.type !== 'yvalve') return;
        this.pushUndo('Y가지 방향 반전');
        if (spec.yflip) delete spec.yflip; else spec.yflip = 1;
        this.refreshScene();
        this.renderProps();
        this.toast(spec.yflip
          ? '⇄ Y가지를 반대쪽(하류)으로 뒤집었습니다 — 배관 유로·관경은 그대로입니다'
          : '⇄ Y가지를 원래 방향으로 되돌렸습니다 — 배관 유로·관경은 그대로입니다');
      }
      else if (act === 'nth') {
        // 니쁠 나사산 — 양쪽(양나사) / 한쪽(편나사). 배관·접합면·길이는 그대로 (v96).
        if (!spec || spec.type !== 'nipple') return;
        const want = btn.dataset.th === 'one' ? 'one' : 'both';
        if (want === nippleThreadOf(spec)) return;
        this.pushUndo('니쁠 나사산');
        spec.nippleThread = want;
        this.refreshScene();
        this.renderProps();
        this.toast(want === 'one'
          ? '🔩 한쪽 나사산(편나사) — 반대쪽은 용접용 민자 끝단입니다'
          : '🔩 양쪽 나사산(양나사) — 양 끝 수나사 장니플입니다');
      }
      else if (act === 'grot') {
        // 계기 헤드(다이얼) 회전 — 니쁠·스템·배관 접촉은 그대로 두고 케이스만 돈다(v95).
        if (!GAUGE_TYPES.has(spec.type)) return;
        const d = Number(btn.dataset.d);
        const next = Number.isFinite(d) ? norm180(d) : 0;
        if (next === norm180(spec.headRot)) return;
        this.pushUndo('다이얼 돌리기');
        if (next) spec.headRot = next; else delete spec.headRot;
        this.refreshScene();
        this.renderProps();
        this.toast(`🔄 다이얼 ${next}° — 니쁠·스템과 배관 접촉은 그대로입니다`);
      }
      else if (act === 'hrot') {
        // 핸들 방향 — 유로·플랜지·몸체는 그대로 두고 손잡이만 관 축 둘레로 돈다.
        const cur0 = handleRotOf(spec);
        const want = Number(btn.dataset.deg);
        const next = Number.isFinite(want) ? ((want % 360) + 360) % 360 : cur0;
        if (next === cur0) return;
        this.pushUndo('핸들 방향');
        const anchor = this.connectionAnchor(spec);
        if (next) spec.roll = next; else delete spec.roll;
        this.reseatFitting(spec, anchor);
        this.refreshScene();
        this.renderProps();
        this.toast(`핸들 ${next}° — 배관 축은 그대로입니다`);
      }
      else if (act === 'ground') { this.pushUndo('바닥에 붙이기'); spec.y = 0; this.refreshScene(); this.renderProps(); }
      else if (act === 'addpt') {
        this.pushUndo('점 추가');
        const last = spec.points[spec.points.length - 1] || { x: 0, y: 0, z: 0 };
        spec.points.push({ x: last.x + 1, y: last.y, z: last.z });
        this.refreshScene();
        this.renderProps();
      } else if (act === 'rmpt') {
        if (spec.points.length <= 2) { this.toast('배관은 점이 2개 이상 필요합니다.', { type: 'err' }); return; }
        this.pushUndo('점 삭제');
        spec.points.splice(Number(btn.dataset.i), 1);
        this.refreshScene();
        this.renderProps();
      }
    });
    $('#btnPropClose').addEventListener('click', () => this.clearSelection());

    // 장비/배관 개수 HUD — 기본은 맨 위 구석의 작은 `▾` 칩, 누를 때만 펼친다.
    // (3D 캔버스 왼쪽 위를 가린다는 지적 — 2026-11-25 `31557` 캡처)
    const hud = $('#viewHud');
    if (hud) {
      const toggleHud = () => {
        const open = hud.classList.toggle('open');
        hud.setAttribute('aria-expanded', open ? 'true' : 'false');
      };
      hud.addEventListener('click', (ev) => { ev.stopPropagation(); toggleHud(); });
      hud.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); toggleHud(); }
      });
    }

    // 도면
    $('#btnPlanUpload').addEventListener('click', () => $('#planFile').click());
    $('#planFile').addEventListener('change', (e) => {
      const f = e.target.files && e.target.files[0];
      this.readImageFile(f, (src) => this.applyPlanImage(src));
      e.target.value = '';
    });
    $('#planVisible').addEventListener('change', (e) => {
      this.state.floorPlan.visible = e.target.checked;
      this.syncPlanOptions(!!e.target.checked);
      this.applyPlan();
      this.scheduleSave();
    });
    $('#planOpacity').addEventListener('input', (e) => {
      this.state.floorPlan.opacity = parseFloat(e.target.value);
      $('#planOpacityVal').textContent = Math.round(this.state.floorPlan.opacity * 100) + '%';
      this.applyPlan();
      this.scheduleSave();
    });
    $('#planWidth').addEventListener('input', (e) => {
      this.state.floorPlan.width = parseFloat(e.target.value);
      $('#planWidthVal').textContent = fmt(this.state.floorPlan.width) + ' m';
      this.applyPlan();
      this.scheduleSave();
    });
    $('#planRot').addEventListener('input', (e) => {
      this.state.floorPlan.rot = parseFloat(e.target.value);
      $('#planRotVal').textContent = Math.round(this.state.floorPlan.rot) + '°';
      this.applyPlan();
      this.scheduleSave();
    });
    $('#planX').addEventListener('input', (e) => {
      const v = parseFloat(e.target.value);
      if (!Number.isFinite(v)) return;
      this.state.floorPlan.x = v;
      this.applyPlan();
      this.scheduleSave();
    });
    $('#planZ').addEventListener('input', (e) => {
      const v = parseFloat(e.target.value);
      if (!Number.isFinite(v)) return;
      this.state.floorPlan.z = v;
      this.applyPlan();
      this.scheduleSave();
    });
    $('#btnPlanClear').addEventListener('click', () => {
      this.state.floorPlan.src = null;
      this.planSrc = null;
      this.applyPlan();
      this.syncPlanInputs();
      this.scheduleSave();
      this.toast('도면을 지웠습니다.');
    });

    // 파일 — 인쇄·내보내기·공유는 앱에서 광고 게이트를 거친다(v114)
    $('#btnSave').addEventListener('click', () => gateOutput('JSON 저장', () => this.saveJson()));
    $('#btnLoad').addEventListener('click', () => $('#loadFile').click());
    $('#loadFile').addEventListener('change', (e) => {
      const f = e.target.files && e.target.files[0];
      if (f) this.loadJson(f);
      e.target.value = '';
    });
    $('#btnFusion').addEventListener('click', () => gateOutput('Fusion 360 스크립트 저장', () => this.exportFusion()));
    $('#btnObj').addEventListener('click', () => gateOutput('3D 모델(.obj) 저장', () => this.exportObj()));
    $('#btnExample').addEventListener('click', () => this.loadExample());
    $('#btnClear').addEventListener('click', () => this.confirmClearAll());
    // 🆓 무료 API 키 발급 안내 — AI 탭 카드의 버튼(v90)
    const keyGuide2 = $('#btnKeyGuide2');
    if (keyGuide2) keyGuide2.addEventListener('click', () => this.openApiKeyGuide({ next: 'ai' }));
    $('#btnHelp').addEventListener('click', () => this.openHelp());
    // 🎓 단계별 튜토리얼 (v90) — ☰ 메뉴(장비·파일 탭)에서 연다
    ['#btnTut', '#btnTut2', '#btnTutHelp'].forEach((sel) => {
      const el = $(sel);
      if (el) el.addEventListener('click', () => { this.closeModal(); this.setDrawerOpen(false); this.startTutorial(); });
    });
    const tutBar = $('#tutBar');
    if (tutBar) {
      $('#tutPrev') && $('#tutPrev').addEventListener('click', () => this.tutorialGo((this.tutStep || 0) - 1));
      $('#tutNext') && $('#tutNext').addEventListener('click', () => this.tutorialNext());
      $('#tutDemo') && $('#tutDemo').addEventListener('click', () => this.tutorialDemo());
      $('#tutClose') && $('#tutClose').addEventListener('click', () => this.closeTutorial());
    }
    // [파일] 탭에서도 설정을 바로 열 수 있게 (모바일에서 상단 ⚙를 못 찾는 경우 대비)
    $('#btnSettings2').addEventListener('click', () => this.openSettings());
    // 내보내기 = 🖨️ 도면 인쇄 · 컷 담기 (v81). JSON·Fusion·OBJ는 ☰ → 파일 탭에 그대로 있다.
    $('#btnExport').addEventListener('click', () => this.openPrintPanel());

    // AI
    $('#btnAi').addEventListener('click', () => this.startAI());
    $('#btnAi2').addEventListener('click', () => this.startAI());

    // 한 줄 배관 명령 (mm)
    const cmdForm = $('#cmdForm');
    cmdForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const input = $('#cmdInput');
      this.runCommandLine(input.value);
      input.value = '';
      // 명령을 연달아 칠 수 있게 입력칸 초점(모바일 키보드)을 그대로 둔다.
      // 예전에는 모바일에서 초점을 빼서, 명령 한 번마다 채팅창을 다시 눌러야 했다.
      this.focusCmdInput();
      // 키보드가 떠 있는 채로 연속 입력할 때도 커서가 화면 한가운데 오게 따라간다.
      if (this.isKeyboardOpen && this.isKeyboardOpen()) this.centerCursor(240);
    });
    // [실행]을 손가락으로 눌러도 입력칸이 초점을 잃지 않게 한다 —
    // mousedown 기본 동작(초점 이동)만 막고 click은 그대로 두어 submit이 정상으로 일어난다.
    // (pointerdown = 마우스·터치 공통) 기본 동작(초점 이동)만 막고 click은 그대로 둔다 —
    // mousedown·touchstart를 막으면 모바일에서 click(=submit) 자체가 사라진다.
    $('#cmdRun').addEventListener('pointerdown', (e) => {
      if (document.activeElement === $('#cmdInput')) e.preventDefault();
    });
    $('#cmdHelp').addEventListener('click', () => this.openCmdHelp());
    // 화면에서 한 번에 누르는 실행취소 — 직전 명령·패드 입력과 커서까지 되돌린다.
    $('#cmdUndo').addEventListener('click', () => this.undo());
    // 🎤 말로 명령
    $('#cmdMic').addEventListener('click', () => this.toggleVoice());
    // 🔗 잇기 — 커서에서 탭한 접속구까지 바로 연결
    $('#cmdLink').addEventListener('click', () => this.setLinkMode(!this.linkMode));
    // 🔗 잇기 미리보기 확인 바 (v114) — [연결]·[다른 길]·[취소]
    const lbGo = $('#linkBarGo');
    if (lbGo) lbGo.addEventListener('click', () => this.commitLinkRoute());
    const lbAlt = $('#linkBarAlt');
    if (lbAlt) lbAlt.addEventListener('click', () => this.cycleLinkRoute());
    const lbNo = $('#linkBarCancel');
    if (lbNo) lbNo.addEventListener('click', () => this.cancelLinkRoute());
    // 🎯 직선 맞춤 대상 선택 바 (v146) — [✕] 취소
    const pbNo = $('#pickBarCancel');
    if (pbNo) pbNo.addEventListener('click', () => { if (this.pickAimId) this.cancelPickAim(); else this.cancelPickAlign(); });
    // 🔁 관경 전환 — 출발/도착 관경이 다를 때 도착 관경 기준으로 경로·엘보를 다시 계산 (v126)
    const lbBore = $('#linkBarBore');
    if (lbBore) lbBore.addEventListener('click', () => this.toggleLinkBore());
    // 🗑️ 하단 휴지통 — **고른 것만** 삭제한다(v129). 전체 삭제는 ☰ 메뉴의 [전체 삭제 · 다시 그리기].
    //  (예전에는 이 버튼이 도면을 통째로 지워, 잘못 누르면 한 번에 다 날아갔다 — 사용자 2026-12-17)
    $('#cmdClear').addEventListener('click', () => this.deletePicked());

    // 설정 · 모달
    $('#btnSettings').addEventListener('click', () => this.openSettings());
    $('#modalClose').addEventListener('click', () => this.closeModal());
    $('#modalRoot').addEventListener('click', (e) => {
      if (!e.target || !e.target.dataset || !e.target.dataset.close) return;
      // AI 분석 중에는 바깥(배경)을 터치해도 창이 닫히지 않게 막는다.
      if (this.aiRunning) return;
      this.closeModal();
    });

    // 모바일 도구함
    $('#btnDrawer').addEventListener('click', () => this.setDrawerOpen(!$('#drawer').classList.contains('open')));

    this.syncPlanInputs();
  }

  // ── 휴대폰 뒤로가기: 페이지는 그대로, 열린 창만 닫기 ─────
  anyOverlayOpen() {
    const modal = $('#modalRoot');
    const props = $('#props');
    const drawer = $('#drawer');
    const bar = $('#viewbar');
    // 조이스틱은 상시 도구라 뒤로가기로 닫지 않는다.
    const pp = $('#printPanel');
    const calc = this.offsetCalc && this.offsetCalc.isOpen();
    return !!(calc || (modal && !modal.hidden) || (props && !props.hidden)
      || (pp && !pp.hidden)
      || (bar && bar.classList.contains('open'))
      || (drawer && drawer.classList.contains('open')));
  }

  // 창이 열려 있는 동안 히스토리 항목 하나만 깔아 둔다 (중복 push 없음).
  // 돌려놓은 항목의 popstate가 아직 오지 않았으면(suppressPop>0) 새로 깔지 않는다 —
  // back()과 pushState가 엇갈리면 우리 항목 대신 앞 페이지가 밀려 나갈 수 있다.
  syncOverlayEntry() {
    if (!this.anyOverlayOpen() || this.overlayEntry || this.suppressPop > 0) return;
    try {
      history.pushState({ smileOverlay: 1 }, '');
      this.overlayEntry = true;
    } catch (e) { /* pushState를 못 쓰는 환경이면 그냥 동작 */ }
  }

  // 모든 창을 닫았으면 빌려온 히스토리 항목을 거둔다.
  releaseOverlayEntry() {
    if (!this.overlayEntry || this.anyOverlayOpen()) return;
    this.overlayEntry = false;
    // 이미 back()을 건네고 그 popstate를 기다리는 중이면 또 back()하지 않는다.
    if (this.suppressPop > 0) return;
    this.suppressPop += 1;
    try { history.back(); } catch (e) { this.suppressPop -= 1; }
  }

  onPopState() {
    // 우리가 방금 건 history.back()이 만든 이벤트는 무시
    if (this.suppressPop > 0) { this.suppressPop -= 1; return; }
    this.overlayEntry = false; // 뒤로가기가 우리 항목을 소비했다
    // 지금 열려 있는 창을 하나씩 닫는다 — 모달 → 속성 창 → 펼친 보기 바 → 도구 서랍.
    // 방향 조이스틱은 화면에 늘 떠 있는 도구라 창으로 치지 않는다( 여기서 먼저 닫으면
    // 서랍이 열려 있어도 뒤로가기가 조이스틱만 꺼 버려 창이 안 닫히던 원인).
    if (this.offsetCalc && this.offsetCalc.isOpen()) this.offsetCalc.close(true);   // v157 — 🧮 오프셋 계산기
    else if (!$('#modalRoot').hidden) this.closeModal();
    else if (!$('#props').hidden) this.clearSelection();
    else if (this.ppOpen) this.closePrintPanel();
    else if (this.viewbarOpen) this.setViewbar(false);
    else if ($('#drawer').classList.contains('open')) this.setDrawerOpen(false);
    // 다른 창이 아직 열려 있으면 항목을 다시 깔아, 다음 뒤로가기도 페이지를 지키게 한다.
    this.syncOverlayEntry();
    // AI 분석 중이면 창만 접히고 분석은 계속된다.
    if (this.aiRunning) this.showAiProgress();
  }

  setDrawerOpen(on) {
    const el = $('#drawer');
    if (!el) return;
    // v139 — 모바일 바텀시트: ≡ 도구 서랍을 열면 속성 창(#props, z 45)이 아래에 깔려 겹쳤다(사용자 `#48057`).
    //  서랍을 여는 순간 속성 시트만 닫아 준다 — 선택(고른 강조 상자)은 그대로 둔다.
    if (on && this.isMobileLayout()) this.closePropsSheet();
    el.classList.toggle('open', !!on);
    // 화면이 확대된 상태에서도 서랍이 화면 밖으로 잘리지 않게 보이는 영역에 맞춘다.
    this.fitPanelsToView();
    if (this.twoD && this.mode !== '3d') this.positionTwoPad();   // v134 — 2D 바가 서랍과 겹치지 않게
    if (on) this.syncOverlayEntry();
    else this.releaseOverlayEntry();
  }

  // 속성 시트(#props)만 닫는다 — 선택은 유지한다(선택 해제는 clearSelection).
  closePropsSheet() {
    const p = $('#props');
    if (!p || p.hidden) return;
    p.hidden = true;
    this.hideEndPick();
    if (this.twoD && this.mode !== '3d') this.positionTwoPad();   // v134 — 속성 창을 닫으면 2D 바 복귀(모바일)
    this.releaseOverlayEntry();
  }

  // ── 모달 ────────────────────────────────────────────────
  openModal({ title, body, actions, wide }) {
    $('#modalTitle').textContent = title || '';
    $('#modalBody').innerHTML = body || '';
    const card = document.querySelector('#modalRoot .modal-card');
    if (card) card.classList.toggle('wide', !!wide);
    const host = $('#modalActions');
    host.innerHTML = '';
    (actions || []).forEach((a) => {
      const b = document.createElement('button');
      b.className = 'btn ' + (a.cls || 'ghost');
      b.textContent = a.label;
      b.addEventListener('click', () => {
        if (a.onClick) a.onClick();
        if (!a.keep) this.closeModal();
      });
      host.appendChild(b);
    });
    $('#modalRoot').hidden = false;
    this.syncOverlayEntry();
  }

  closeModal() {
    $('#modalRoot').hidden = true;
    $('#modalBody').innerHTML = '';
    this.releaseOverlayEntry();
  }

  // ── 첫 실행 업체명 묻기 (v88) ─────────────────────────────
  // 회원가입 없이, 아직 업체명을 정하지 않은 기기에서 **한 번만** 가볍게 묻는다.
  // 저장한 값은 인쇄 업체명(smilePiping3D.printCompany)으로 들어가 도면 머리글·바닥글에 쓰인다.
  companyAsked() {
    try { return localStorage.getItem('smilePiping3D.companyAsked') === '1'; } catch (e) { return true; }
  }

  maybeAskCompany() {
    let saved = null;
    try { saved = localStorage.getItem('smilePiping3D.printCompany'); } catch (e) { /* ignore */ }
    if (saved != null || this.companyAsked()) return false;
    this.openModal({
      title: '업체명을 알려주세요',
      body: `
        <p class="hint">도면 인쇄·저장에 들어갈 업체명을 입력해 주세요 (인쇄 설정에서 언제든 바꿀 수 있어요)</p>
        <label class="field">업체명
          <input type="text" id="companyAskInput" maxlength="20" autocomplete="off"
                 placeholder="예) 스마일산업 / 개인 이름" aria-label="도면 인쇄에 넣을 업체명">
        </label>`,
      actions: [
        { label: '건너뛰기', cls: 'ghost', keep: true, onClick: () => this.finishCompanyAsk(null) },
        {
          label: '저장하고 시작', cls: 'accent', keep: true,
          onClick: () => this.finishCompanyAsk($('#companyAskInput') ? $('#companyAskInput').value : ''),
        },
      ],
    });
    const input = $('#companyAskInput');
    if (input) {
      // 저장하고 시작 — 엔터로도 끝낼 수 있게(키보드가 올라온 폰에서 한 번에)
      input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') { e.preventDefault(); this.finishCompanyAsk(input.value); }
      });
      setTimeout(() => { try { input.focus(); } catch (e) { /* ignore */ } }, 120);
    }
    return true;
  }

  // value == null(건너뛰기) 또는 빈 입력 → 기본 업체명 '이지배관'. 어느 쪽이든 다시 묻지 않는다.
  finishCompanyAsk(value) {
    const co = value == null ? '' : String(value).trim().replace(/\s+/g, ' ').slice(0, 20);
    this.applyPrintCompany(co || '이지배관');
    try { localStorage.setItem('smilePiping3D.companyAsked', '1'); } catch (e) { /* ignore */ }
    this.closeModal();
    if (co) this.toast(`업체명 ‘${co}’ — 도면 인쇄에 넣습니다. 인쇄 설정에서 바꿀 수 있어요`);
    else this.toast('업체명 없이 시작합니다 — 인쇄 설정에서 언제든 넣을 수 있어요');
    // 첫 설치(빈 도면)면 업체명 입력 뒤에 **튜토리얼 안내 팝업**을 먼저 띄운다(v91).
    // 가이드 바를 바로 띄우면 "무엇을 하는 화면인지" 모른 채 튜토리얼이 시작돼 버린다.
    if (this.freshStart && !this.tutorialSeen()) this.openTutorialIntro();
  }

  // ── 🎓 튜토리얼 시작 안내 팝업 (v91) ──────────────────────
  // 업체명을 정한 직후, 튜토리얼 가이드 바보다 **한 단계 먼저** 물어본다.
  // [나중에 보기]를 누르면 다시 묻지 않고(☰ → 🎓 튜토리얼로 언제든 열 수 있음),
  // [튜토리얼 시작하기]를 누르면 1단계부터 안내 바가 뜬다.
  openTutorialIntro() {
    this.openModal({
      title: '🎓 1분 만에 끝내는 이지배관 튜토리얼',
      body: `
        <p class="tut-intro-lead">처음 쓰셔도 어렵지 않아요! 펌프 하나 놓고 배관·밸브를 이어 보는 <b>8단계</b>만 딱 따라 해 보시면, 현장 도면도 금방 그리실 수 있어요.</p>
        <ul class="tut-intro-list">
          <li>버튼을 찾아 헤맬 필요 없이 <b>명령창에 한 단어씩</b> 쓰면 그려집니다 — <b>펌프</b> · <b>스트레이너</b> · <b>게이트밸브</b> · <b>플랜지</b> · <b>1000</b> · <b>엘보 왼쪽</b> · <b>500</b></li>
          <li>1분이면 끝나고, 안내 바는 <b>☰ → 🎓 튜토리얼</b>에서 언제든 다시 열 수 있어요.</li>
        </ul>`,
      actions: [
        { label: '나중에 보기', cls: 'ghost', onClick: () => this.deferTutorialIntro() },
        { label: '튜토리얼 시작하기', cls: 'accent', onClick: () => this.startTutorial({ auto: true }) },
      ],
    });
  }

  // [나중에 보기] — 안내 팝업을 다시 띄우지 않는다(튜토리얼 자체는 메뉴에서 열 수 있다).
  deferTutorialIntro() {
    try { localStorage.setItem('smilePiping3D.tutorialSeen', '1'); } catch (e) { /* ignore */ }
    this.toast('🎓 튜토리얼은 ☰ → 🎓 튜토리얼에서 언제든 다시 볼 수 있어요.');
  }

  openSettings(notice) {
    const key = this.apiKey();
    const model = this.model();
    this.openModal({
      title: '설정 · Gemini API 키',
      body: `
        ${notice ? `<p class="err-text">${esc(notice)}</p>` : ''}
        <div class="key-cta">
          <b>🆓 API 키가 없으신가요?</b>
          <span>구글 계정만 있으면 <b>신용카드 없이 무료</b>로 발급받습니다.</span>
          <button class="btn small accent" id="btnKeyGuide" type="button">무료 API 키 발급 방법 보기</button>
        </div>
        <label class="field">Gemini API 키
          <input type="password" id="keyInput" value="${esc(key)}" placeholder="AIza..." autocomplete="off">
        </label>
        <label class="field">모델
          <select id="modelInput">
            ${(() => {
              const list = MODEL_OPTIONS.slice();
              if (model && !list.some((o) => o.id === model)) list.unshift({ id: model, label: `${model} (저장된 모델)` });
              return list.map((o) => `<option value="${esc(o.id)}"${o.id === model ? ' selected' : ''}>${esc(o.label)}</option>`).join('');
            })()}
          </select>
        </label>
        <p class="hint">모델을 못 쓰면 최신 flash 모델로 자동 전환해 시도합니다(구형 모델은 신규 키에서 거절됨).</p>
        <p class="key-safe">🔒 <b>신용카드 등록 없이 무료</b>로 발급되며, 입력한 키는 <b>내 폰(이 브라우저)에만</b> 저장됩니다. 서버로 보내지 않습니다.</p>
        <p class="hint">키가 없어도 장비·배관 수동 편집, 도면 바닥 깔기, 인쇄·저장, Fusion 360·OBJ 내보내기는 모두 동작합니다.</p>`,
      actions: [
        {
          label: '저장', cls: 'accent', keep: true,
          onClick: () => {
            const v = ($('#keyInput').value || '').trim();
            const m = $('#modelInput').value;
            if (v) localStorage.setItem(KEY_API, v); else localStorage.removeItem(KEY_API);
            localStorage.setItem(KEY_MODEL, m);
            localStorage.setItem(KEY_MODEL_MIGRATED, '1');
            this.toast(v ? 'API 키를 저장했습니다.' : 'API 키를 지웠습니다.');
            this.closeModal();
          },
        },
        { label: '닫기' },
      ],
    });
    const guide = $('#btnKeyGuide');
    if (guide) guide.addEventListener('click', () => this.openApiKeyGuide({ next: 'settings' }));
  }

  // ── 🎓 단계별 튜토리얼 (v90) ──────────────────────────────
  // 빈 화면에서 펌프 한 대부터 배관 500mm까지, 8단계를 실제로 그려 보며 배우는 안내 바.
  //  · 처음 설치(빈 도면)에서 한 번 저절로 뜨고, ☰ → 🎓 튜토리얼로 언제든 다시 연다.
  //  · [다음]은 늘 누를 수 있고(따라 했으면 ✓), [자동 시연]은 그 단계까지를 대신 그려 준다.
  tutorialSeen() {
    try { return localStorage.getItem('smilePiping3D.tutorialSeen') === '1'; } catch (e) { return true; }
  }

  startTutorial(opts) {
    const bar = $('#tutBar');
    if (!bar) return;
    // v137 — 튜토리얼 명령(펌프·1000·엘보 왼쪽…)은 3D 화면 기준이다. 2D에서 시작해도 3D로 돌려 놓는다.
    //  (2D 명령 경로로 가면 '엘보 왼쪽' 이 꺾이지 않아 예시가 일직선 1,500 이 돼 버렸다)
    if (this.mode !== '3d') this.setMode('3d', true);
    this.tutOpen = true;
    this.tutStep = 0;
    this.tutSig = null;
    bar.hidden = false;
    document.body.classList.add('tutorial-on');
    this.renderTutorial();
    if (!this.tutTimer) this.tutTimer = setInterval(() => this.renderTutorial(), 700);
    if (!opts || !opts.auto) this.toast('🎓 튜토리얼 — 안내를 따라 8단계를 그려 보세요.');
  }

  closeTutorial() {
    this.tutOpen = false;
    const bar = $('#tutBar');
    if (bar) bar.hidden = true;
    document.body.classList.remove('tutorial-on');
    if (this.tutTimer) { clearInterval(this.tutTimer); this.tutTimer = 0; }
    this.tutorialPulse(null);
    try { localStorage.setItem('smilePiping3D.tutorialSeen', '1'); } catch (e) { /* ignore */ }
  }

  tutorialGo(n) {
    const last = TUTORIAL_STEPS.length - 1;
    this.tutStep = Math.max(0, Math.min(last, n));
    this.renderTutorial();
  }

  tutorialNext() {
    const last = TUTORIAL_STEPS.length - 1;
    const i = this.tutStep || 0;
    if (i >= last) {
      this.closeTutorial();
      this.toast('🎓 튜토리얼 끝 — 이제 내 도면을 그려 보세요. 다시 보려면 ☰ → 🎓 튜토리얼.');
      return;
    }
    this.tutorialGo(i + 1);
  }

  // 지금 눌러야 할 버튼을 깜빡인다 (모바일 ☰ / 넓은 화면 도구 서랍처럼 보이는 것만)
  tutorialPulse(target) {
    $$('.tut-pulse').forEach((el) => el.classList.remove('tut-pulse'));
    if (!this.tutOpen || !target) return;
    const list = Array.isArray(target) ? target : [target];
    list.forEach((sel) => {
      const el = $(sel);
      if (!el) return;
      const r = el.getBoundingClientRect();
      // 화면에 실제로 보이는 것만 (모바일 ☰ / 넓은 화면의 장비 목록·조이스틱)
      if (r.width < 4 || r.height < 4) return;
      if (r.bottom < 0 || r.top > window.innerHeight || r.right < 0 || r.left > window.innerWidth) return;
      el.classList.add('tut-pulse');
    });
  }

  renderTutorial() {
    if (!this.tutOpen) return;
    const bar = $('#tutBar');
    if (!bar) return;
    const steps = TUTORIAL_STEPS;
    const i = Math.max(0, Math.min(steps.length - 1, this.tutStep || 0));
    const st = steps[i];
    let ok = false;
    try { ok = !!st.done(this); } catch (e) { ok = false; }
    const sig = `${i}|${ok}`;
    if (this.tutSig === sig) return;   // 바뀐 게 없으면 그대로 (700ms 갱신이 깜박이지 않게)
    this.tutSig = sig;
    const no = $('#tutStepNo');
    if (no) no.textContent = `${i + 1} / ${steps.length}`;
    const dots = $('#tutDots');
    if (dots) dots.innerHTML = steps.map((s, k) => `<i class="tut-dot${k === i ? ' on' : (k < i ? ' past' : '')}"></i>`).join('');
    const title = $('#tutTitle');
    if (title) title.textContent = st.title;
    const text = $('#tutText');
    if (text) text.innerHTML = st.text;
    const mark = $('#tutMark');
    if (mark) { mark.textContent = ok ? '✓ 했어요' : ''; mark.hidden = !ok; }
    const prev = $('#tutPrev');
    if (prev) prev.disabled = i === 0;
    const next = $('#tutNext');
    if (next) {
      next.textContent = i === steps.length - 1 ? (ok ? '완료 ✓' : '완료') : '다음 ›';
      next.classList.toggle('ready', ok);
    }
    this.tutorialPulse(st.target);
  }

  tutSleep(ms) { return new Promise((res) => setTimeout(res, ms)); }

  // [자동 시연] — 지금 단계부터 마지막까지를 대신 그려 보여 준다. 이미 된 단계는 건너뜀다.
  async tutorialDemo() {
    if (this.tutBusy) return;
    const last = TUTORIAL_STEPS.length - 1;
    const from = Math.max(0, Math.min(last, this.tutStep || 0));
    this.tutBusy = true;
    const btn = $('#tutDemo');
    if (btn) { btn.disabled = true; btn.textContent = '시연 중…'; }
    try {
      this.setDrawerOpen(false);
      if (this.mode !== '3d') this.setMode('3d', true);   // v137 — 튜토리얼 시연은 3D 명령 경로로
      if (window.innerWidth <= 860) this.setPadOpen(true);
      for (let i = from; i <= last; i += 1) {
        let ok = false;
        try { ok = !!TUTORIAL_STEPS[i].done(this); } catch (e) { ok = false; }
        if (ok) continue;
        this.tutStep = i;
        this.tutSig = null;
        this.renderTutorial();
        await this.tutSleep(180);
        try { TUTORIAL_STEPS[i].demo(this); } catch (e) { console.warn('튜토리얼 시연', e); }
        // 한 단계 그릴 때마다 그 그림이 화면 가운데에 오도록 시점을 맞춰 준다
        try { this.setView('iso'); } catch (e) { /* ignore */ }
        await this.tutSleep(900);
      }
      this.tutStep = last;
      this.tutSig = null;
      this.renderTutorial();
      this.toast('🎓 시연 끝 — 펌프 → 스트레이너 → 밸브 → 1m → 엘보 → 500mm. 이제 직접 해 보세요!');
    } finally {
      this.tutBusy = false;
      if (btn) { btn.disabled = false; btn.textContent = '자동 시연'; }
      this.tutSig = null;
      this.renderTutorial();
    }
  }

  // 스트레이너 같은 인라인 부속을 축 회전 45° (속성의 ⟳ +45°와 같은 동작)
  tutorialRotate(type) {
    const spec = ((this.state && this.state.equipment) || []).filter((e) => e && e.type === type).pop();
    if (!spec) return;
    this.pushUndo('3축 회전');
    const anchor = this.connectionAnchor(spec);
    const next = norm180(norm180(spec.roll) + 45);
    if (next) spec.roll = next; else delete spec.roll;
    const kept = this.reseatFitting(spec, anchor);
    this.refreshScene();
    this.selection = { kind: 'equipment', id: spec.id };
    this.renderProps();
    this.toast(`스트레이너 방향 — 축 ${handleRotOf(spec)}°${kept ? ' · 연결면 유지' : ''}`);
  }

  openHelp() {
    this.openModal({
      title: '사용 방법',
      wide: true,
      body: `
        <p class="help-lead">이지배관 — 현장 사진·도면 위에 장비와 배관 루트를 3D로 잡고, 그대로 A4 도면으로 인쇄합니다.</p>
        <div class="help-grid">
          <section class="help-sec">
            <h4>🎓 단계별 튜토리얼 (처음이면 여기부터)</h4>
            <ul>
              <li>처음 설치한 기기는 <b>빈 그리드</b>로 시작하고, 업체명을 넣으면 <b>🎓 튜토리얼 안내 팝업</b>이 먼저 뜹니다. <b>[튜토리얼 시작하기]</b>를 누르면 안내 바가 이어집니다.</li>
              <li>버튼을 찾아 헤매지 않고 <b>명령창에 한 단어씩</b> 쓰면 그려집니다 — <b>펌프 → 흡입(IN) → 스트레이너 → 방향 회전 → 게이트밸브 → 플랜지 → 1000 → 엘보 왼쪽 → 500</b>까지 8단계.</li>
              <li>가이드 바의 <b>자동 시연</b>을 누르면 그 단계까지를 대신 그려 주고, <b>✕</b>로 언제든 닫습니다. 다시 보려면 <b>☰ → 장비 탭의 🎓 튜토리얼</b>을 누르세요.</li>
            </ul>
            <button class="btn small accent" id="btnTutHelp" type="button">🎓 튜토리얼 시작</button>
          </section>
          <section class="help-sec">
            <h4>① 내 업체명 등록</h4>
            <ul>
              <li>앱을 처음 열면 <b>업체명</b>을 한 번 묻습니다(회원가입 없음). 입력한 이름이 도면 인쇄의 <b>머리글·바닥글</b>에 자동으로 들어갑니다.</li>
              <li>바꾸려면 <b>🖨️ 도면 인쇄 · 컷 담기</b>의 <b>업체명</b> 칸에서 언제든 고치세요. 비우면 업체명 없이 깔끔하게 인쇄됩니다.</li>
            </ul>
          </section>
          <section class="help-sec">
            <h4>② 도면·사진 깔기</h4>
            <ul>
              <li><b>AI</b> 탭에서 사진·도면을 올리면 3D 바닥에 반투명으로 깔립니다. 크기·회전·투명도를 맞춰 스케일을 잡으세요.</li>
              <li>도면은 <b>도면 기준</b>으로, 사진은 대략적인 배치로 쓰면 좋습니다.</li>
            </ul>
          </section>
          <section class="help-sec">
            <h4>③ 관경·방향 고르기</h4>
            <ul>
              <li><b>배관</b> 탭에서 관경(15A~600A)·재질·연결방식을 고릅니다. 조이스틱 아래 줄에도 지금 설정이 보입니다.</li>
              <li><b>내 시점 기준</b>을 켜면 화면에서 보는 방향대로, 끄면 도면 축(X·Z)대로 그립니다.</li>
            </ul>
          </section>
          <section class="help-sec">
            <h4>④ 조이스틱으로 긋기</h4>
            <ul>
              <li>방향(<b>← ↑ → 앞 ↓ 뒤</b>)을 누르고 <b>길이(mm)</b>를 입력해 <b>실행</b>하면 그 방향으로 배관이 이어집니다. 방향만 누르면 기본 길이로 바로 그립니다.</li>
              <li>방향이 꺾이면 <b>엘보가 저절로</b> 앉고, 앞 배관은 엘보 면만큼 잘려 틈·파고듦이 없습니다.</li>
              <li><b>45°</b>를 켜면 <b>↗ 위45° · ↘ 아래45° · ⤢ 수평45°</b> 줄이 나옵니다. 위/아래는 고른 방향으로 오르내리고, 수평은 높이 그대로 바닥면 대각선입니다(버튼 글자가 ↙↗↖↘로 바뀜).</li>
              <li>45° 엘보는 표준값(예: 100A 63.5mm)으로 앉고, 꺾임마다 <b>45° 엘보</b>가 자동으로 들어갑니다. 앞 배관 쪽으로 되돌아가는 45°는 엘보 하나로 이을 수 없어 그리지 않고 안내합니다.</li>
              <li><b>카메라 자동 추적</b> — 빈 그리드에 펌프·탱크를 놓으면 그 장비로 부드럽게 다가가고, 배관·부속을 이어 그리면 새로 그린 끝점이 화면 밖으로 나가지 않게 화면이 따라갑니다(내가 보던 시점은 그대로).</li>
            </ul>
          </section>
          <section class="help-sec">
            <h4>한 줄 명령 · 음성</h4>
            <ul>
              <li>아래 입력창에 <code>50a 오른쪽 1000 위로 1500</code>처럼 쓰고 <b>실행</b>.</li>
              <li><code>45도 오른쪽 1000</code> → 45° 경사, <code>오프셋 500 오른쪽</code> → 45° 오프셋 두 번 꺾기.</li>
              <li><code>플렌지</code>·<code>버터</code>·<code>엘보</code>처럼 부속 이름을 함께 쓰면 그 자리에 배치됩니다. 🎤로 말해도 됩니다.</li>
            </ul>
          </section>
          <section class="help-sec">
            <h4>📐 피팅값 자동계산 (ON/OFF)</h4>
            <ul>
              <li><b>ON</b> — 입력한 길이를 <b>중심선</b>으로 보고 엘보·티·레듀샤가 차지하는 값(KS·ASME B16.9 표준)을 빼고 직관을 그립니다.</li>
              <li><b>OFF</b> — 엘보 면에서부터 입력한 길이를 그대로 직관으로 그립니다. 그리는 사람 취향대로 고르세요(설정은 브라우저에 기억됩니다).</li>
            </ul>
          </section>
          <section class="help-sec">
            <h4>✂ 직관 절단 길이 · 45° 오프셋</h4>
            <ul>
              <li>배관을 고르면 속성 패널에 <b>구간별 ✂ 직관 절단 길이</b>(중심선·양 끝 부속값)가 나옵니다. 치수 라벨도 <code>✂580mm</code>로 보입니다.</li>
              <li><b>45° 오프셋 계산기</b>에 오프셋(mm)을 넣으면 빗변과 양쪽 45° 엘보를 뺀 <b>절단 길이</b>가 계산되고, <b>45° 오프셋 그리기</b>로 바로 그릴 수 있습니다.</li>
            </ul>
          </section>
          <section class="help-sec">
            <h4>🔗 잇기 · 🧲 자석 · 🎯 직선 맞춤 · 📏 가상 연장선</h4>
            <ul>
              <li><b>🔗 잇기</b>를 켜고 다른 배관 끝·부속·노즐을 누르면 현재 커서에서 자동으로 연결합니다. 45°가 켜져 있으면 <b>45° 엘보 + 경사</b>로 잇습니다.</li>
              <li><b>🧲 자석</b>은 60mm 안의 접합면에서만 붙고, 끌어 옮길 때 <b>정렬 점선·배지</b>는 45mm 안에서 표시만 합니다(좌표를 강제로 당기지 않음).</li>
              <li><b>🎯 직선 맞춤</b> — 배관·부속을 고르고 누른 뒤 3D에서 맞출 다른 배관·부속을 톡 누르면, 그 중심선·포트 축에 <b>0.0mm 일직선</b>으로 옮깁니다. 어긋난 수평 축(X·Z) 하나만 움직입니다(높이·얹힌 배관 축 유지). 다시 누르거나 ESC·빈 곳을 누르면 취소.</li>
              <li><b>🎯 이쪽 보게 돌리기</b> — 엘보·티·외벽 용접 소켓·외벽 니쁠·계기의 속성 창에서 누른 뒤 3D에서 대상(티 분기·엘보 끝·배관 끝·접속구)을 톡 누르면, <b>엘보 출구·티 분기 포트·바깥 방향이 그쪽을 정확히 바라보도록</b> 배관 축 둘레로 회전합니다(엘보는 입구를 붙은 자리에 두고 출구만 돌며 꺾임 각도 90°·45°는 그대로, 외벽 부속은 공전). 대각선 배관에서도 각도를 몰라도 바로 맞습니다 — 되돌리기 한 번이면 원래 각도로.</li>
              <li><b>🔗 비스듬한 연결</b> — 대각선 배관의 티 분기·엘보 끝처럼 직교 축(X·Y·Z)이 아닌 방향으로도 🔗 잇기가 그 실제 방향으로 나가고 들어오는 길을 찾습니다(일직선이면 직관, 꺾이면 임의 각도 회전 엘보).</li>
              <li><b>📏 가상 연장선</b> — 배관·부속을 고르면 각 포트와 배관 끝 진행 방향으로 <b>±6m</b> 레이저 가이드선이 뻗습니다. 다른 배관 중심선·부속 포트와 <b>5mm 안 일직선</b>이면 <b>밝은 초록색</b>으로 바뀝니다.</li>
            </ul>
          </section>
          <section class="help-sec">
            <h4>✏️ 손 그리기</h4>
            <ul>
              <li>보기 바의 <b>✏️ 손 그리기</b>를 켜고 화면을 끌면 끄는 방향에 가장 가까운 3D 축으로 그려집니다. 길이는 100mm 단위, 미리보기에 표시됩니다.</li>
              <li>이미 있는 배관 끝·몸통·노즐·플랜지에 손끝을 대면 그 자리에서 이어 그립니다(관경도 물려받음).</li>
            </ul>
          </section>
          <section class="help-sec">
            <h4>고치기 · 옮기기</h4>
            <ul>
              <li>치수 라벨(<code>1000mm (50A)</code>)을 누르면 그 구간 길이를 숫자로 고칩니다. 뒤에 이어진 배관도 함께 움직입니다.</li>
              <li>속성 패널의 <b>↔️ 위치 이동</b>(10·50·100·500·1000mm)·<b>✋ 드래그 이동</b>으로 배관·부속·장비를 옮깁니다.</li>
              <li><b>✂️ 중간에 끼워넣기</b>로 이미 그린 배관 중간에 티·밸브·플랜지·레듀샤를 넣고, 옮기면 좌우 배관이 자동으로 늘고 줍니다.</li>
              <li><b>☑️ 여러 개 선택</b>·<b>🔗 연결된 것 모두</b>로 여러 개를 한 번에 옮기고, 펌프·탱크는 <b>📋 복사 · 📌 붙여넣기</b>로 복제합니다.</li>
              <li><b>Y자 스트레이너</b>는 펌프 흡입(IN) 노즐에 붙이면 <b>Y가지가 펌프 쪽(하류)</b>을 향하게 자동으로 놓입니다. 반대면 속성 패널 <b>3축 회전</b>의 <b>⇄ 180° 뒤집기</b>로 배관 유로·관경은 그대로 두고 Y가지만 앞뒤로 돌립니다.</li>
            </ul>
          </section>
          <section class="help-sec">
            <h4>🖨️ 도면 인쇄 · 컷 담기</h4>
            <ul>
              <li>상단 <b>내보내기</b> 또는 ☰ → 파일 → <b>🖨️ 도면 인쇄 · 컷 담기</b>. 3D를 원하는 구역으로 옮겨 <b>📷 현재 화면 컷 담기</b>를 누를 때마다 컷이 쌓입니다(컷마다 제목·메모).</li>
              <li><b>A4 가로/세로</b>, 한 장에 <b>1·2·4컷</b>을 고르고, <b>자재·배관 수량표</b>·<b>직관 절단표</b>를 켜면 마지막 장에 붙습니다. <b>업체명</b>은 처음 등록한 내 업체명이 그대로 들어가고, 칸에서 언제든 바꿀 수 있습니다(비우면 없이 인쇄).</li>
              <li>기본은 <b>흰 배경</b>이라 잉크가 덜 들고, 버튼·조이스틱·명령창은 그림에 들어가지 않습니다. 인쇄 창에서 “PDF로 저장”을 고르면 PDF가 됩니다.</li>
            </ul>
          </section>
          <section class="help-sec">
            <h4>보기 조작 · 저장</h4>
            <ul>
              <li>한 손가락(마우스 왼쪽) 회전, 두 손가락(휠) 확대, 두 손가락 이동. 상단·하단의 <b>등각·위에서·정면·리셋</b>.</li>
              <li>작업은 이 기기에 자동 저장됩니다(브라우저·앱 모두). 되돌리기는 알림의 <b>되돌리기</b> 또는 <code>Ctrl+Z</code>.</li>
              <li>[파일] 탭에서 <b>JSON 저장·불러오기</b>(도면을 나눠 그리기), <b>Fusion 360 .py</b>, <b>.obj</b>로 내보냅니다.</li>
              <li>안드로이드 앱에서는 사진을 고를 때 <b>사진첩(포토 피커)</b>이 바로 열리고, 내려받은 PNG·JSON·.py·.obj 는 <b>Downloads</b> 폴더에 저장됩니다. 인쇄는 안드로이드 <b>인쇄/PDF 저장</b> 창으로 열립니다.</li>
              <li>🎤 음성 명령은 마이크 권한을 허용하면 됩니다(앱은 🎤를 처음 누를 때 묻습니다).</li>
            </ul>
          </section>
        </div>`,
      actions: [{ label: '확인', cls: 'accent' }],
    });
    // 사용 방법 안의 🎓 튜토리얼 시작 — 창을 닫고 가이드 바를 연다
    const tb = $('#btnTutHelp');
    if (tb) tb.addEventListener('click', () => { this.closeModal(); this.startTutorial(); });
  }

  // ── 토스트 ──────────────────────────────────────────────
  // 알림은 **최대 1개**만 띄운다(v76). 위치 이동·방향 버튼처럼 연달아 누르는 조작에서
  // 알림이 세로로 5개씩 쌓여 3D 화면을 덮던 문제(`32251` 캡처)를 없앴다 —
  // 새 알림이 오면 같은 한 줄의 글자만 바꾸고 시간을 다시 센다.
  toast(message, opts) {
    const o = opts || {};
    const host = $('#toastHost');
    if (!host) return;
    let el = host.querySelector('.toast');
    if (!el) {
      el = document.createElement('div');
      host.appendChild(el);
    }
    el.className = 'toast' + (o.type === 'err' ? ' err' : '');
    el.textContent = '';
    el.title = message;
    el.style.transition = '';
    el.style.opacity = '1';
    const span = document.createElement('span');
    span.textContent = message;
    el.appendChild(span);
    if (o.action) {
      const b = document.createElement('button');
      b.className = 'act';
      b.textContent = o.action;
      b.addEventListener('click', () => {
        this.dismissToast();
        if (o.onAction) o.onAction();
      });
      el.appendChild(b);
    }
    // 한 요소를 계속 쓰므로 예전 타이머가 새 알림을 지우지 않게 모두 정리한다.
    if (this.toastTimer) clearTimeout(this.toastTimer);
    if (this.toastFadeTimer) clearTimeout(this.toastFadeTimer);
    this.toastTimer = setTimeout(() => {
      el.style.transition = 'opacity .3s';
      el.style.opacity = '0';
      this.toastFadeTimer = setTimeout(() => this.dismissToast(), 320);
    }, o.action ? 6000 : 3200);
  }

  dismissToast() {
    const host = $('#toastHost');
    if (!host) return;
    const el = host.querySelector('.toast');
    if (el) el.remove();
  }
}

const app = new App();
app.init();
window.__app = app;
