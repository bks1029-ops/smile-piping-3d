// 이지배관 — 3D 오브젝트 빌더
import * as THREE from 'three';
import { BORES, MATERIALS, EQUIP_TYPES, boreOd, boreScale, SIZE_REF_BORE, elbowDims, elbowBendOf, teeDims, reducerDims, elbowBasis, dirBasis, gaugeBasis, headerBody, hxBody, hxHeadRound, equipNozzles, equipConnectFaces, teeBranch, teePorts, HANDLE_TYPES, flangeOd, flangeTh, butterflyWaferOd, equipBasis, equipFlowAxis, FLANGE_MATE_TYPES, extraBasis, rollBasis, rollOf, safetyDims, gaugeHeadParts, gaugeScaleOf, GAUGE_NIP_LEN, GAUGE_NIP_PEN, NIPPLE_LEN, nippleOd, nippleThreadOf, flexibleLen, capDims, pumpTypeOf, movStyleOf, movActColorOf, socketDims, wallNippleLen, unionDims, isSideMounted } from './store.js?v=153';

// 배관·부속 몸통의 원통 분할 수 — **한 값으로 통일**한다 (v113).
//  · 배관 18각·티 28각처럼 다르면, 같은 관경으로 딱 맞붙은 자리에서 한쪽 모서리가 다른 쪽
//    평면 밖으로 삐져나와 접합부 테두리가 톱니처럼 지글지글 깨져 보인다(2026-12-10 `34165`).
const PIPE_SEG = 28;
const geoCache = new Map();
const matCache = new Map();

// ── 📐 CAD 보기 모드 디테일 스위치 (v138) ────────────────────────────────────
// 켜면 플랜트 3D 풍 부속 디테일(플랜지 볼트·너트 링, 벨로우즈 타이로드, 압력계 눈금·바늘·니들밸브,
// 스트레이너·밸브 보닛 볼트, 버터플라이 레버)을 함께 그린다. 끄면(기본 다크 뷰) 예전과 똑같은
// 메시만 만들어 기존 화면·성능이 그대로다. main.js applyCadView() 가 buildScene 전에 이 값을 바꾼다.
let cadDetailOn = false;
export function setCadDetail(on) { cadDetailOn = !!on; }
export function isCadDetailOn() { return cadDetailOn; }

function G(key, make) {
  let g = geoCache.get(key);
  if (!g) { g = make(); geoCache.set(key, g); }
  return g;
}

function MAT(color, roughness, metalness) {
  const key = `${color}|${roughness}|${metalness}`;
  let m = matCache.get(key);
  if (!m) {
    m = new THREE.MeshStandardMaterial({ color, roughness, metalness });
    matCache.set(key, m);
  }
  return m;
}

// ── 부속 도장색 (v125) ───────────────────────────────────────────────────────
// 배관 직관은 사용자가 라인 색을 고르면 **도장한 관**처럼 그린다 — buildPipe 의
// MAT(spec.color, 0.86, 0.02)(거칠게·금속 반사 없음). 그런데 엘보·티·레듀샤·캡·플랜지·니쁠은
// 색만 갈아 끼우고 금속성(metalness 0.8)을 그대로 두어, 똑같은 파랑인데 직관은 밝은 파랑,
// 부속은 어두운 남색으로 갈라져 보였다(2026-12-16 사용자 "색이 왜 달라?" · 캡처 34468).
//  · 이제 색을 입힌 부속은 직관과 **완전히 같은 도장 재질**로 그린다.
//  · 색을 고르지 않은 기본 금속 부속(EQUIP_TYPES[type].color 그대로)은 예전 금속 재질 그대로.
const PAINT_ROUGHNESS = 0.86;     // buildPipe 도장값과 같은 값
const PAINT_METALNESS = 0.02;
const PAINT_BEAD_ROUGHNESS = 0.88;   // 테두리·비드도 같은 도장 톤

// 색의 채도(가장 진한 채널 − 가장 연한 채널) — 회색·은색이면 작다.
function chromaOf(hex) {
  const m = /^#([0-9a-f]{6})$/i.exec(String(hex || ''));
  if (!m) return 0;
  const v = parseInt(m[1], 16);
  const r = (v >> 16) & 255, g = (v >> 8) & 255, b = v & 255;
  return (Math.max(r, g, b) - Math.min(r, g, b)) / 255;
}

// 은색·아연도 같은 **중성의 밝은 회색** — 색을 골라도 금속 그대로 둔다.
// (사진에서 읽은 '은색' #c8ced4 를 부속에 입혀도 도금관처럼 보이게)
function isNeutralMetalHex(hex) {
  const m = /^#([0-9a-f]{6})$/i.exec(String(hex || ''));
  if (!m) return false;
  const v = parseInt(m[1], 16);
  const r = (v >> 16) & 255, g = (v >> 8) & 255, b = v & 255;
  const lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
  return Math.max(r, g, b) - Math.min(r, g, b) <= 26 && lum >= 0.58;
}

// 이 부속이 **도장 상태**인가.
//  · 은색·아연도 같은 중성 밝은 회색은 금속 그대로(사진에서 읽은 '은색' 포함).
//  · 색을 고르지 않았어도 부속 **기본색 자체가 도장색**이면(파란 버터플라이(`bfly`)
//    처럼 주물에 칠한 색) 그 색도 도장으로 본다 — 기계 회색(#c9d0d6·#9aa3ab …)만 금속이다.
//    (v135 — Y자 스트레이너 기본색도 은색·회색 금속 #b9bfc6 이라 무도장 금속으로 그린다)
//  · 그 밖의 색(파랑·초록·검정 …)은 사용자가 입힌 도장색.
export function isPaintedFitting(spec) {
  if (!spec) return false;
  const c = String(spec.color || '').toLowerCase();
  if (!/^#[0-9a-f]{6}$/.test(c)) return false;
  if (isNeutralMetalHex(c)) return false;
  const base = String(((EQUIP_TYPES || {})[spec.type] || {}).color || '').toLowerCase();
  if (base && c === base) return chromaOf(c) >= 0.25;   // 기본색이 곧 도장색인 부속
  return true;
}

// 부속 몸통 재질 — 도장색이면 직관과 똑같은 도장 재질, 아니면 원래 금속 재질.
function fittingMat(spec, rough, metal) {
  return isPaintedFitting(spec)
    ? MAT(spec.color, PAINT_ROUGHNESS, PAINT_METALNESS)
    : MAT(spec.color, rough, metal);
}

// 부속의 테두리·비드·나사산(몸통보다 한 톤 어두운 같은 색) — 도장색이면 같은 도장 톤.
function fittingShadeMat(spec, factor, rough, metal) {
  const c = shade(spec.color, factor);
  return isPaintedFitting(spec)
    ? MAT(c, PAINT_BEAD_ROUGHNESS, PAINT_METALNESS)
    : MAT(c, rough, metal);
}

// 접합면(플랜지 판·노즐·소켓 끝단) 재질 (v131) — 사용자가 색을 입힌 부속·장비는
// 몸통과 **같은 도장 재질**로 칠하고, 무도장 기본(은색 금속)은 예전 강재(steel) 그대로.
//  · 예전에는 체크·볼밸브·유량계·벨로우즈의 양단 플랜지에 steel 이 박혀, 몸통만 파래지고
//    플랜지가 은색으로 남았다(사용자 제보 "이건 왜 색상이 부분만 바뀌지?").
function facePaintMat(spec, bodyMat, steel) {
  return isPaintedFitting(spec) ? bodyMat : steel;
}

function add(parent, geo, material, x, y, z, rx, ry, rz) {
  const m = new THREE.Mesh(geo, material);
  m.position.set(x || 0, y || 0, z || 0);
  if (rx) m.rotation.x = rx;
  if (ry) m.rotation.y = ry;
  if (rz) m.rotation.z = rz;
  m.castShadow = true;
  m.receiveShadow = true;
  parent.add(m);
  return m;
}


const cyl = (r, h, seg = 24) => G(`cyl|${r.toFixed(4)}|${h.toFixed(4)}|${seg}`, () => new THREE.CylinderGeometry(r, r, h, seg));
const cyl2 = (rt, rb, h, seg = 24) => G(`cyl2|${rt.toFixed(4)}|${rb.toFixed(4)}|${h.toFixed(4)}|${seg}`, () => new THREE.CylinderGeometry(rt, rb, h, seg));
const box = (w, h, d) => G(`box|${w.toFixed(3)}|${h.toFixed(3)}|${d.toFixed(3)}`, () => new THREE.BoxGeometry(w, h, d));
const torus = (r, t) => G(`tor|${r.toFixed(4)}|${t.toFixed(4)}`, () => new THREE.TorusGeometry(r, t, 8, 32));
const sphere = (r, seg = 18) => G(`sph|${r.toFixed(4)}|${seg}`, () => new THREE.SphereGeometry(r, seg, Math.max(8, Math.round(seg * 0.65))));

// ── 플랜지 판 — 가운데 내경이 뚫린 링 + PCD 볼트 구멍 ────────────────────────
// 예전에는 속이 꽉 찬 원기둥이라 볼트를 빼자 '하키 퍽'처럼 보였다(2026-11-25 `31587`).
// 지금은 ① 가운데 내경 ② PCD 원주 볼트 구멍 ③ 두 구멍이 어둡게 보이도록 판 속에 숨긴
// 어두운 속판으로 그린다. 형상은 치수별로 캐시해 판이 늘어도 무거워지지 않는다.
const FLANGE_DARK = () => MAT('#1a2026', 0.9, 0.2);
const FLANGE_PIPE_T = 0.020;   // 배관 끝 플랜지 기본 두께(20mm)

// 볼트 구멍 규격 — KS 10K처럼 50A 이하는 4개, 65A 이상은 8개. PCD는 외경의 0.84.
function flangeBolts(R) {
  const nBolt = R * 2 <= 0.16 ? 4 : 8;
  return { nBolt, pcdR: R * 0.84, boltR: Math.max(0.0045, R * 0.055) };
}

// 원 둘레 점 배열 — 꼭짓점 수를 직접 정해 저폴리곤으로 유지한다(curveSegments 미사용).
function circlePts(cx, cy, r, n) {
  const out = [];
  for (let i = 0; i < n; i += 1) {
    const a = (Math.PI * 2 * i) / n;
    out.push(new THREE.Vector2(cx + Math.cos(a) * r, cy + Math.sin(a) * r));
  }
  return out;
}

function flangeGeo(R, boreR, T, b) {
  const key = `fring|${R.toFixed(4)}|${boreR.toFixed(4)}|${T.toFixed(4)}|${b.nBolt}|${b.boltR.toFixed(4)}`;
  return G(key, () => {
    const shape = new THREE.Shape(circlePts(0, 0, R, 40));
    shape.holes.push(new THREE.Path(circlePts(0, 0, boreR, 26)));
    for (let i = 0; i < b.nBolt; i += 1) {
      const a = (Math.PI * 2 * i) / b.nBolt;
      const px = Math.cos(a) * b.pcdR;
      const py = Math.sin(a) * b.pcdR;
      // 작은 관경(15A~25A 노즐)에서는 구멍이 내경이나 테두리에 붙을 수 있다 — 그럴 땐 빼고 그린다.
      if (b.pcdR - b.boltR < boreR + 0.002 || b.pcdR + b.boltR > R - 0.002) continue;
      shape.holes.push(new THREE.Path(circlePts(px, py, b.boltR, 8)));
    }
    const geo = new THREE.ExtrudeGeometry(shape, { depth: T, bevelEnabled: false, steps: 1 });
    geo.translate(0, 0, -T / 2);   // 판 중심을 원점에 — 어느 축으로 돌려도 제자리
    geo.computeVertexNormals();
    return geo;
  });
}

// 판 한 장 — pos 중심, dir 축(+Z를 dir로 돌린다), 외경 R, 내경 boreR, 두께 T.
// bore를 주면 이 판이 그 관경의 배관 접합 플랜지라는 표시(userData.flange.bore)를 남긴다 —
// v71 전수 검증(모든 판 월드 외경 = flangeOd(bore))이 장면을 훑어 확인하는 데 쓴다.
function flangeMesh(parent, pos, dir, R, boreR, T, material, bore) {
  const b = flangeBolts(R);
  const nd = dir.clone().normalize();
  const qAxis = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), nd);
  // 판 몸(원기둥 계열)은 Y축으로 서 있으므로 판 축(+Z)에 맞춰 눕힌다.
  const qCyl = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), Math.PI / 2);
  const mesh = new THREE.Mesh(flangeGeo(R, boreR, T, b), material || MAT('#9aa3ab', 0.4, 0.85));
  mesh.position.copy(pos);
  mesh.quaternion.copy(qAxis);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  mesh.userData.flange = { R, boreR, T, bore: bore || null, metres: true };
  parent.add(mesh);
  // 구멍 속을 채우는 어두운 속판 — 판 몸 안에 숨어 있다가 내경·볼트 구멍으로만 보인다.
  // (구멍으로 배경이 비쳐 밝은 점처럼 보이던 것을 막아, 가까이서도 '뚫린 구멍'으로 읽힌다)
  const plug = new THREE.Mesh(
    G(`fplug|${R.toFixed(4)}|${T.toFixed(4)}`, () => new THREE.CylinderGeometry(R * 0.985, R * 0.985, T * 0.55, 28)),
    FLANGE_DARK(),
  );
  plug.position.copy(mesh.position);
  plug.quaternion.copy(qAxis).multiply(qCyl);
  plug.receiveShadow = true;
  parent.add(plug);
  // 접합 경계선(v118) — 판 **앞뒤 모서리 끝**에 얇고 어두운 띠를 하나씩 두른다.
  //  · 두 판이 면 대 면으로 딱 붙으면(플랜지 2장·밸브 자기 플랜지+배관 플랜지) 같은 은색이 이어져
  //    **한 장처럼** 보였다(2026-12-15 사용자 "플렌지 두장인데 하나처럼 보인다" ·
  //    "밸브에 플렌지써도 플렌지가 딱붙어서 하나처럼 보여").
  //  · 판 밖으로 튀어나온 링·보스를 다시 두지 않고(그건 예전에 '하키 퍽'으로 보였다),
  //    **모서리 바로 안쪽**에 앉는 좁은 어두운 띠**만** 둔다 — 맞닿은 두 판 사이가 가스켓 틈·
  //    모따기 경계처럼 한 줄로 어둡게 남아 '두 장'으로 읽힌다.
  //  · 반지름 R × 1.002(0.03~0.4mm)라 판 표면에 묻히지 않고, 뚜껑 없는 띠(openEnded)라
  //    맞닿은 판의 끝면과 같은 평면에서 깨지지 않는다.
  //  · 판 자체 치수(userData.flange 의 R·boreR·T, flangeGeo)는 손대지 않는다 — v71 전수 검증 그대로.
  const edgeT = Math.min(0.0022, Math.max(0.0012, T * 0.14));
  const edgeGeo = G(`fedge|${R.toFixed(4)}|${edgeT.toFixed(4)}`,
    () => new THREE.CylinderGeometry(R * 1.002, R * 1.002, edgeT, 40, 1, true));
  [1, -1].forEach((sg) => {
    const band = new THREE.Mesh(edgeGeo, MAT('#1f252b', 0.85, 0.1));
    band.position.copy(mesh.position).addScaledVector(nd, sg * (T / 2 - edgeT / 2));
    band.quaternion.copy(qAxis).multiply(qCyl);
    band.castShadow = false;
    band.receiveShadow = true;
    band.userData.flangeEdge = { R: +R.toFixed(4), T: +T.toFixed(4), edgeT: +edgeT.toFixed(4), side: sg };  // 검증용
    parent.add(band);
  });
  // 📐 v138 — CAD 보기 모드: PCD 원주에 육각 볼트·너트 머리(관통 스터드)를 단다.
  //  · 판 두께(T)를 관통하는 육각 기둥 하나로 양쪽 면에 볼트 머리·너트가 튀어나온다.
  //  · InstancedMesh 1개(판당 draw call 1) + 치수별 공유 지오메트리(모듈 캐시 G) — 성능 최적화.
  //  · 레이캐스트(선택 픽)에는 잡히지 않게 raycast 를 비운다.
  if (cadDetailOn) addFlangeBoltRing(parent, mesh.position, qAxis, R, boreR, T, b);
  return mesh;
}

// v138 — CAD 보기 모드 전용: 플랜지 PCD 볼트·너트 링(InstancedMesh 하나).
//  · flangeGeo 의 볼트 구멍과 같은 구멍 자리(pcdR·boltR·nBolt)에, 구멍보다 한 치수 굵은 육각 머리.
//  · 공유 지오메트리(G 캐시)와 한 재질(MAT 캐시)을 쓴다.
function addFlangeBoltRing(parent, pos, qAxis, R, boreR, T, b) {
  const pts = [];
  for (let i = 0; i < b.nBolt; i += 1) {
    const a = (Math.PI * 2 * i) / b.nBolt;
    const px = Math.cos(a) * b.pcdR;
    const py = Math.sin(a) * b.pcdR;
    // flangeGeo 의 볼트 구멍과 같은 규칙 — 내경·테두리에 붙는 아주 작은 판은 구멍을 뺐으니 볼트도 뺀다.
    if (b.pcdR - b.boltR < boreR + 0.002 || b.pcdR + b.boltR > R - 0.002) continue;
    pts.push([px, py]);
  }
  if (!pts.length) return;
  const prot = Math.max(0.006, Math.min(0.014, b.boltR * 1.4));       // 판면에서 튀어나오는 머리 높이
  const hexR = b.boltR * 1.55;
  const len = T + prot * 2;
  const geo = G(`fbolt|${hexR.toFixed(4)}|${len.toFixed(4)}`, () => new THREE.CylinderGeometry(hexR, hexR, len, 6));
  const mat = MAT('#343b43', 0.45, 0.85);
  const inst = new THREE.InstancedMesh(geo, mat, pts.length);
  const qHex = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), Math.PI / 2);  // 원통 축 Y → 판 축 Z
  const baseM = new THREE.Matrix4().compose(pos, qAxis, new THREE.Vector3(1, 1, 1));
  const loc = new THREE.Matrix4();
  const one = new THREE.Vector3(1, 1, 1);
  pts.forEach(([px, py], i) => {
    loc.compose(new THREE.Vector3(px, py, 0), qHex, one);
    inst.setMatrixAt(i, loc.premultiply(baseM));
  });
  inst.instanceMatrix.needsUpdate = true;
  inst.castShadow = true;
  inst.receiveShadow = true;
  inst.userData.cadDetail = true;
  inst.userData.flangeBolts = { R: +R.toFixed(4), n: pts.length, hexR: +hexR.toFixed(4), prot: +prot.toFixed(4) };  // 검증용
  inst.raycast = () => {};
  parent.add(inst);
}

// ── 플랜지 판을 부모의 w/h/d 배율에서 떼어내는 'm 단위 자식 좌표계' ─────────────
// 부속(게이트밸브·볼밸브·체크밸브·유량계·벨로우즈·버터플라이)은 로컬 형상에 마지막으로
// g.scale.set(w/defW, h/defH, d/defD)를 곱한다. 그런데 h는 rise(외경비의 0.65제곱),
// d는 plan(외경비)이라 두 배율이 다르다 — 그 안에 원형으로 그린 판은 월드에서 **타원**이
// 되고 외경도 표 값에서 벗어났다(50A 게이트밸브 판이 194×155mm, 2026-11-26 `32074`).
//  · 판은 (1/xs, 1/ys, 1/zs)를 곱한 자식 그룹에 그린다. 부모 배율과 곱해져 상쇄되므로
//    월드에서 **정확한 원**이 되고, 그룹 안 좌표는 그대로 m(월드와 같은 단위)다.
//  · 그룹 원점 = 판 중심. 그래서 판 안쪽 좌표는 '판 중심에서 잰 m'이다.
function flangeFrame(parent, at, s) {
  const xs = Math.abs(Number(s && s.x)) || 1;
  const ys = Math.abs(Number(s && s.y)) || 1;
  const zs = Math.abs(Number(s && s.z)) || 1;
  const fg = new THREE.Group();
  fg.position.set((at.x || 0) / xs, (at.y || 0) / ys, (at.z || 0) / zs);
  fg.scale.set(1 / xs, 1 / ys, 1 / zs);
  parent.add(fg);
  return fg;
}

// 부속 로컬 X축 플랜지 판 — 판의 **바깥면이 접합면(±w/2)** 에 정확히 닿는다.
// (예전에는 판은 0.045 두께인데 접합면은 w/2=0.03이라 7~15mm 어긋나 있었고,
//  플랜지 위에 엘보를 올리면 엘보가 판 속으로 파묻히거나 떠 보였다 — 2026-11-25 `31589`)
//  · 판 외경 = flangeOd(bore), 두께 = flangeTh(bore) — Y 스트레이너·단독 플랜지·배관 끝
//    플랜지·장비 노즐 플랜지와 **같은 KS 10K 표**를 쓴다(v71: 전 관경 1:1 일치).
//  · opt.defW/defH/defD : 이 빌더가 마지막에 곱하는 g.scale의 기준값(로컬 기본 치수)
//  · opt.bodyEnd·neckR : 판 안쪽 면과 몸체 끝이 벌어지면 그 사이를 목으로 메운다
//  · opt.T : 판 두께를 표 값 대신 직접 줄 때(m). opt.od : 판 외경을 직접 줄 때(m)
function equipFlangeSide(g, spec, sgn, opt) {
  const o = opt || {};
  const bore = spec.bore || SIZE_REF_BORE;
  const plan = boreScale(bore).plan || 1;
  const defW = o.defW || 0.2;
  const defH = o.defH || defW;
  const defD = o.defD || defW;
  // 각 빌더의 g.scale.set(...)과 **같은 식** — 판을 이 배율에서 되돌린다.
  const S = {
    x: (Number(spec.w) || defW * plan) / defW,
    y: (Number(spec.h) || defH) / defH,
    z: (Number(spec.d) || defD) / defD,
  };
  const W = Math.abs(Number(spec.w) || defW * plan);     // 면간거리(월드 m)
  // 판 두께 — KS 10K 표. 다만 아주 작은 관경(15A 등)은 면간거리보다 판이 두꺼워
  // 양쪽 판이 몸통 안에서 겹치므로, 그릴 수 있는 한도(면간의 45%)까지만 쓴다.
  const T = Math.min(Number(o.T) || flangeTh(bore), W * 0.45);   // 판 두께(월드 m)
  const R = (Number(o.od) || flangeOd(bore)) / 2;       // 판 외경 반지름(월드 m)
  const mat = o.mat || MAT(spec.color, 0.35, 0.9);
  const face = W / 2;                                    // 접합면(월드 x)
  const fg = flangeFrame(g, { x: sgn * (face - T / 2), y: 0, z: 0 }, S);
  // 목 — 몸체 끝(로컬 bodyEnd × 배율)에서 판 안쪽 면까지. 반지름은 관경 비례(plan).
  const bodyEndW = S.x * (o.bodyEnd || 0);
  const innerW = face - T;
  const len = innerW - bodyEndW;
  if (o.neckR && len > 0.002) {
    const nr = o.neckR * plan;
    add(fg, cyl(nr, len, 20), o.neckMat || mat,
      -sgn * (len / 2 + T / 2), 0, 0, 0, 0, Math.PI / 2);
  }
  flangeMesh(fg, new THREE.Vector3(0, 0, 0), new THREE.Vector3(sgn, 0, 0),
    R, boreOd(bore) / 2 * 1.03, T, mat, bore);
}

// 두 점을 잇는 원통(단위 높이 원통을 회전·스케일) — 경사 분기관·타이로드·지주 등
function addTube(parent, a, b, r, material, seg = 18) {
  const va = new THREE.Vector3(a[0], a[1], a[2]);
  const vb = new THREE.Vector3(b[0], b[1], b[2]);
  const dir = new THREE.Vector3().subVectors(vb, va);
  const len = dir.length();
  if (len < 1e-5) return null;
  const mesh = new THREE.Mesh(cyl(r, 1, seg), material);
  mesh.scale.y = len;
  mesh.position.copy(va).add(vb).multiplyScalar(0.5);
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}

const D = (deg) => THREE.MathUtils.degToRad(deg || 0);

// ── 단조형(소켓웰드·나사식) 접합 보스 ────────────────────────────────────────
// conn === 'forged'인 부속·배관 끝은 플랜지 원판 대신 이 보스를 그린다.
//  · pos  : 접합면 중심 (부속의 로컬 좌표, 배관은 월드 좌표)
//  · axis : 배관이 빠져나가는 바깥 방향 단위벡터
//  · r    : 배관·바디 외경 반지름
// 짧은 원통 칼라(소켓 몸통) + 육각 조임부(단조 육각) + 가는 목 + 용접 비드 링으로
// 플랜지 볼트 구멍 없이 깔끔한 소켓·나사 이음으로 보이게 한다.
function socketBoss(parent, pos, axis, r, bodyMat, beadMat, opt) {
  const o = opt || {};
  const w = Math.max(0.008, Number(r) || 0.03);
  const mat = bodyMat || MAT('#c9d0d6', 0.4, 0.8);
  const bead = beadMat || MAT('#8f979f', 0.45, 0.85);
  const ax = new THREE.Vector3(Number(axis && axis[0]) || 0, Number(axis && axis[1]) || 0, Number(axis && axis[2]) || 0);
  if (ax.lengthSq() < 1e-9) ax.set(1, 0, 0);
  ax.normalize();
  const base = new THREE.Vector3(Number(pos[0]) || 0, Number(pos[1]) || 0, Number(pos[2]) || 0);
  const qY = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), ax);
  const qZ = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), ax);
  const put = (mesh, t, q) => {
    mesh.position.copy(base).addScaledVector(ax, t);
    mesh.quaternion.copy(q || qY);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    parent.add(mesh);
    return mesh;
  };
  // 소켓 몸통 — 배관을 받는 짧은 원통 칼라 (접합면 안쪽으로 앉는다)
  put(new THREE.Mesh(cyl(w * (o.collar || 1.5), o.h || 0.05, 22), mat), -(o.h || 0.05) * 0.24);
  // 단조 육각 조임부 — 나사식·소켓웰드의 육각 칼라 (배관 위를 살짝 물고 나간다)
  put(new THREE.Mesh(cyl(w * (o.hex || 1.62), 0.026, 6), mat), 0.026);
  // 목(네크) — 배관과 만나는 자리의 가는 칼라
  put(new THREE.Mesh(cyl(w * (o.neck || 1.16), 0.03, 18), bead), -(o.h || 0.05) * 0.24 - 0.038);
  // 용접 비드 링
  put(new THREE.Mesh(torus(w * (o.neck || 1.16) + 0.004, w * 0.085), bead), -(o.h || 0.05) * 0.24 - 0.03, qZ);
}

const isForged = (spec) => !!spec && spec.conn === 'forged';

// ── 용접형 부속 접합면 경계선 (v113) ────────────────────────────────────────
// 맞대기 용접 부속(엘보·티·레듀샤·캡)이 서로 바로 맞붙으면 같은 은색이라 경계 없이 한 덩어리로
// 보였다(2026-12-10 사용자 캡처 `34165` — 엘보+티, 티+레듀샤가 붙은 자리).
//  · v68에서 튀어나오는 용접 링·비드를 없앤 뒤 **끝면 구분선까지** 같이 사라진 것이 원인이다.
//  · 그래서 이번엔 돌출되는 두꺼운 링·보스가 아니라, **끝면 바로 안쪽**에 앉는 얇은 어두운 홈 띠만
//    두른다 — 이웃 부속·배관과 맞닿아도 두 부속 사이에 또렷한 경계선이 보인다.
//  · 반지름 = r × 1.0035 (0.1~0.3mm만 크다) — 튀어나온 링처럼 보이지 않고 z-fighting도 없다.
//  · 폭 1.5~2.5mm(관경 비례) · 띠는 접합면 **안쪽**으로만 그린다 — 끝면 밖 돌출 0mm.
const WELD_SEAM_MAT = new THREE.MeshStandardMaterial({
  color: '#3b4249', roughness: 0.55, metalness: 0.65, side: THREE.DoubleSide,
  // 몸통·배관 표면과 겨우 0.1mm 차이라 비스듬히 보면 depth가 엉켜 지글지글해진다 —
  // 깊이를 살짝 앞당겨(polygonOffset) 띠가 항상 이기게 한다.
  polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
});
function weldSeam(parent, pos, axis, r, opt) {
  const o = opt || {};
  const rr = Math.max(0.004, Number(r) || 0.02);
  const w = Math.max(0.0015, Math.min(0.0025, Number(o.width) || rr * 0.055));
  const ax = new THREE.Vector3(Number(axis[0]) || 0, Number(axis[1]) || 0, Number(axis[2]) || 0);
  if (ax.lengthSq() < 1e-9) ax.set(1, 0, 0);
  ax.normalize();
  // 뚜껑 없는 띠(openEnded) — 끝면의 원판이 이웃 부속 끝면과 같은 평면에서 z-fighting하는 것을 막는다.
  // (뚜껑을 두면 그 원판이 바로 맞닿은 부속·배관의 끝면과 정확히 같은 자리에 깔려 지글지글 깨진다.)
  const geo = G(`seam|${rr.toFixed(4)}|${w.toFixed(4)}`, () => new THREE.CylinderGeometry(rr * 1.0035, rr * 1.0035, w, 32, 1, true));
  const mesh = new THREE.Mesh(geo, WELD_SEAM_MAT);
  mesh.position.set(Number(pos[0]) || 0, Number(pos[1]) || 0, Number(pos[2]) || 0)
    .addScaledVector(ax, -w / 2);          // 띠의 바깥 모서리가 접합면(pos)에 딱 닿는다
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), ax);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  mesh.userData.weldSeam = { r: +rr.toFixed(4), w: +w.toFixed(4) };   // 검증용
  parent.add(mesh);
  return mesh;
}

// ── 스팀/배관 헤더 (가로 원통 분배기 + 볼트 플랜지 + 새들 지지 프레임) ────────
// 현장 사진(2026-11-22)처럼 가로로 누운 원통에 위·아래로 수직 배관이 꽂히는 설비.
// 위에서 아래로: 상부 노즐(수직 분기관 자리) — 원통 — 지지 새들 프레임.
// 치수는 headerBody()가 정한다(spec.y = 바닥, 원통 중심은 stand + h/2).
function buildHeader(spec) {
  const g = new THREE.Group();
  const H = headerBody(spec);
  const R = H.R;
  const L = H.L;
  const cy = H.cy;
  const stand = H.stand;

  const shellMat = MAT(spec.color, 0.55, 0.45);
  const bandMat = MAT(shade(spec.color, 0.86), 0.55, 0.5);
  const steel = MAT('#9aa3ab', 0.4, 0.8);
  const boltMat = MAT('#3f474e', 0.5, 0.85);
  const saddleMat = MAT('#8b949c', 0.6, 0.55);

  // 원통 본체 (X축) + 양단 접시형 경판
  add(g, cyl(R, L, 40), shellMat, 0, cy, 0, 0, 0, Math.PI / 2);
  [-1, 1].forEach((sx) => {
    const cap = add(g, sphere(R, 28), shellMat, sx * (L / 2), cy, 0);
    cap.scale.set(0.55, 1, 1);
    add(g, cyl(R * 0.45, 0.03, 24), bandMat, sx * (L / 2 + R * 0.5), cy, 0, 0, 0, Math.PI / 2);
  });

  // 볼트 플랜지 2쌍 — 사진처럼 원통을 나눠 잇는 두꺼운 접합부
  [-0.3, 0.3].forEach((f) => {
    const x = L * f;
    [-1, 1].forEach((sx) => {
      add(g, cyl(R * 1.18, 0.05, 40), bandMat, x + sx * 0.026, cy, 0, 0, 0, Math.PI / 2);
      for (let i = 0; i < 12; i += 1) {
        const a = (Math.PI * 2 * i) / 12;
        add(g, cyl(0.011, 0.13, 8), boltMat, x + sx * 0.026,
          cy + Math.cos(a) * R * 1.02, Math.sin(a) * R * 1.02, 0, 0, Math.PI / 2);
      }
    });
  });

  // 위·아래·왼쪽·오른쪽 노즐은 buildNozzles()가 속성 패널 설정대로 그린다
  // (예전 고정 노즐 3개·드레인 2개는 없앴다 — '없음'으로 끄면 정말 사라져야 한다).

  // 새들 지지 프레임 2개 — 바닥 보 + 두 기둥 + 원통 받침판
  [-0.3, 0.3].forEach((f) => {
    const x = L * f;
    add(g, box(R * 2.2, 0.05, R * 2.6), saddleMat, x, 0.025, 0);
    [-1, 1].forEach((sz) => {
      add(g, box(0.08, stand, 0.08), saddleMat, x, stand / 2, sz * R * 0.72);
      addTube(g, [x, 0.05, sz * R * 1.12], [x, stand * 0.62, sz * R * 0.72], 0.014, saddleMat, 8);
    });
    add(g, box(0.14, 0.07, R * 1.9), saddleMat, x, stand - 0.03, 0);
  });

  // 명판
  add(g, box(Math.min(0.34, L * 0.16), 0.13, 0.015), MAT('#e4ebf1', 0.4, 0.3), 0, cy + R * 0.1, R + 0.008);
  return g;
}

// ── 열교환기 (쉘앤튜브 — 볼트 체결 바디 플랜지 · 둥근 경판 · 새들 프레임) ────
// 현장 사진(2026-11-25)의 실물처럼: 쉘 양끝에 두꺼운 볼트 플랜지 2쌍,
// 그 밖으로 둥근 접시형 경판(채널)이 붙고, 아래에는 사각 새들 2개를 가로 보강 바로 잇는다.
// 노즐은 고정이 아니라 store.js hxNozzlesOf()의 자유 목록을 buildNozzles()가 그린다.
function buildHX(spec) {
  const g = new THREE.Group();
  const B = hxBody(spec);
  const { R, dia, bodyLen, flangeT, flangeR, headLen, headR, capDepth, leg, cy, saddleX } = B;

  const shellMat = MAT(spec.color, 0.42, 0.78);
  const flangeMat = MAT(shade(spec.color, 0.86), 0.5, 0.82);
  const headMat = MAT(shade(spec.color, 0.95), 0.45, 0.75);
  const boltMat = MAT('#3b444c', 0.55, 0.9);
  const saddleMat = MAT('#8b949c', 0.62, 0.5);
  const plateMat = MAT('#a2aab1', 0.6, 0.55);

  // ① 쉘 본체 + 이음매 밴드
  add(g, cyl(R, bodyLen, 44), shellMat, 0, cy, 0, 0, 0, Math.PI / 2);
  [-0.28, 0.28].forEach((f) => {
    add(g, cyl(R * 1.008, 0.018, 44), flangeMat, bodyLen * f, cy, 0, 0, 0, Math.PI / 2);
  });

  // ② 양끝 — 바디 플랜지 2쌍(볼트 링) + 둥근 경판
  [-1, 1].forEach((sx) => {
    const shellFace = sx * bodyLen / 2;
    // 쉘 쪽 플랜지
    add(g, cyl(flangeR, flangeT, 44), flangeMat, shellFace + sx * flangeT * 0.5, cy, 0, 0, 0, Math.PI / 2);
    // 헤드 쪽 플랜지 — 살짝 작고, 사이에 개스킷 틈이 보이게 띄운다
    add(g, cyl(flangeR * 0.965, flangeT, 44), flangeMat, shellFace + sx * (flangeT * 1.5 + 0.008), cy, 0, 0, 0, Math.PI / 2);
    // 둘레 볼트 16개 (스터드 + 너트)
    const ringR = flangeR * 0.9;
    const studX = shellFace + sx * flangeT;
    for (let i = 0; i < 16; i += 1) {
      const a = (Math.PI * 2 * i) / 16 + 0.2;
      const by = cy + Math.cos(a) * ringR;
      const bz = Math.sin(a) * ringR;
      addTube(g, [studX - sx * flangeT * 0.8, by, bz], [studX + sx * flangeT * 0.95, by, bz],
        Math.max(0.008, flangeT * 0.16), boltMat, 8);
      add(g, cyl(Math.max(0.011, flangeT * 0.22), flangeT * 0.5, 6), boltMat,
        studX + sx * flangeT * 0.95, by, bz, 0, 0, Math.PI / 2);
    }
    // 경판(채널) 원통 + (둥근 접시형 캡 또는 평판 커버)
    const headStart = shellFace + sx * flangeT * 2;
    const headEnd = headStart + sx * headLen;
    const round = hxHeadRound(spec, sx);
    add(g, cyl(headR, headLen, 40), headMat, (headStart + headEnd) / 2, cy, 0, 0, 0, Math.PI / 2);
    if (round) {
      const cap = add(g, sphere(headR, 28), headMat, headEnd, cy, 0);
      cap.scale.set(capDepth / headR, 1, 1);
      // 경판 꼭대기 보스 — 축방향 노즐 자리(비어 있으면 캡만 보인다)
      add(g, cyl(headR * 0.2, capDepth * 0.12, 20), flangeMat,
        headEnd + sx * capDepth * 0.9, cy, 0, 0, 0, Math.PI / 2);
    } else {
      // 평판 커버 — 볼트로 조인 두꺼운 원판 + 가운데 보스(축방향 노즐 자리)
      const coverT = Math.max(0.05, R * 0.18);
      const flatR = flangeR * 0.92;
      add(g, cyl(flatR, coverT, 44), headMat, headEnd + sx * coverT / 2, cy, 0, 0, 0, Math.PI / 2);
      const hubLen = Math.max(0.04, capDepth - coverT);
      add(g, cyl(headR * 0.62, hubLen, 32), flangeMat,
        headEnd + sx * (coverT + hubLen / 2), cy, 0, 0, 0, Math.PI / 2);
      // 커버 둘레 볼트
      for (let i = 0; i < 12; i += 1) {
        const a = (Math.PI * 2 * i) / 12 + 0.15;
        const by = cy + Math.cos(a) * flatR * 0.82;
        const bz = Math.sin(a) * flatR * 0.82;
        addTube(g, [headEnd - sx * coverT * 0.2, by, bz], [headEnd + sx * coverT * 1.15, by, bz],
          Math.max(0.008, flangeT * 0.15), boltMat, 8);
      }
      // 평판 면 테두리 링
      addTube(g, [headEnd + sx * coverT * 0.98, cy, 0], [headEnd + sx * coverT * 1.06, cy, 0],
        flatR * 0.98, plateMat, 44);
    }
    // 경판 하단의 작은 드레인·벤트 보스
    add(g, cyl(Math.max(0.02, R * 0.07), Math.max(0.03, R * 0.12), 14), boltMat,
      (headStart + headEnd) / 2, cy - headR * 0.9, 0);
  });

  // ③ 새들 지지대 — 사각 기둥 2개 + 가로 보강 바 + 바닥 보
  const postW = Math.max(0.1, Math.min(0.26, R * 0.55));
  const postD = dia * 0.88;
  const postH = leg - 0.05;
  [-saddleX, saddleX].forEach((x) => {
    add(g, box(postW * 2.1, 0.05, postD * 1.24), plateMat, x, 0.025, 0);            // 바닥 판
    add(g, box(postW, postH, postD), saddleMat, x, 0.05 + postH / 2, 0);             // 기둥
    add(g, box(postW * 1.2, 0.04, postD * 1.04), plateMat, x, leg - 0.02, 0);        // 쉘 받침판
  });
  // 두 새들 사이를 잇는 가로 보강 바 (사진의 아래 연결 프레임)
  add(g, box(saddleX * 2 - postW * 0.5, Math.max(0.07, leg * 0.18), postW * 0.7), saddleMat,
    0, leg * 0.42, 0);
  // 바닥 앞·뒤 보
  [-1, 1].forEach((sz) => {
    add(g, box(saddleX * 2 + postW * 2.1, 0.055, Math.max(0.07, postD * 0.12)), plateMat,
      0, 0.028, sz * postD * 0.5);
  });

  // ④ 명판 · 리프팅 러그
  add(g, box(Math.min(0.34, bodyLen * 0.18), 0.13, 0.012), MAT('#e4ebf1', 0.4, 0.3),
    bodyLen * 0.14, cy + R * 0.12, R + 0.006);
  [-1, 1].forEach((sx) => {
    const lx = sx * bodyLen * 0.42;
    add(g, box(0.05, 0.11, 0.02), saddleMat, lx, cy + R + 0.05, 0);
    add(g, cyl(0.028, 0.026, 12), boltMat, lx, cy + R + 0.12, 0, 0, 0, Math.PI / 2);
  });

  // 노즐은 buildNozzles()가 자유 목록대로 그린다 (위치·방향·개수·관경 자유)
  return g;
}

// ── 원심펌프 + 모터 ──────────────────────────────────────────────────────────
// v122 — 펌프 **모양 선택**(pumpType). 저장 도면(pumpType 없음)은 예전 모양(side) 그대로.
function buildPump(spec) {
  const t = pumpTypeOf(spec);
  if (t === 'vertical') return buildPumpVertical(spec);
  if (t === 'horizontal') return buildPumpHorizontal(spec);
  return buildPumpSide(spec);
}

// ── 입형(수직 다단) 인라인 펌프 — 그룬포스 CR형 ───────────────────────────────
// 사용자 사진(2·3번: 모터가 위로 꽂힌 펌프): 하부 주철 펌프 헤드의 **좌·우 일직선(180°)**
// 흡입·토출 + 그 위로 스테인리스 다단 슬리브(세로 타이로드 4줄) + 모터 스툴 + 위쪽 수직 모터
// (핀 몸통 · 팬 캡 · 옆 단자함). 로컬 상자: x·z ±0.22, y 0 ~ 1.12.
// 노즐은 buildNozzles()가 store.js nozzleAnchors()의 자리(헤드 양옆 · y 0.17)에 그린다.
function buildPumpVertical(spec) {
  const g = new THREE.Group();
  const cast = MAT(spec.color, 0.42, 0.5);                       // 하부 주물 헤드
  const steel = MAT('#c8d0d7', 0.25, 0.9);                       // 스테인리스 다단 슬리브
  const steelDk = MAT('#9aa3ab', 0.35, 0.82);
  const motorMat = MAT('#2b3138', 0.5, 0.55);                    // 어두운 모터
  const dark = MAT('#1d2228', 0.7, 0.4);

  // ① 바닥 발판 + 앙카 볼트
  add(g, box(0.30, 0.028, 0.30), steelDk, 0, 0.014, 0);
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sz]) => {
    add(g, cyl(0.012, 0.03, 8), steel, sx * 0.12, 0.042, sz * 0.12);
  });

  // ② 하부 펌프 헤드(주물) — 양옆으로 흡입·토출 플랜지가 일직선으로 뽑힌다
  add(g, cyl2(0.105, 0.118, 0.15, 30), cast, 0, 0.105, 0);       // 헤드 몸통
  add(g, cyl(0.115, 0.03, 30), cast, 0, 0.195, 0);               // 상부 플랜지 링
  [-1, 1].forEach((sx) => {
    add(g, cyl(0.072, 0.10, 24), cast, sx * 0.095, 0.17, 0, 0, 0, Math.PI / 2);   // 노즐 목(헤드 보스)
  });
  // 헤드 둘레 볼트 6개
  for (let i = 0; i < 6; i += 1) {
    const a = (Math.PI * 2 * i) / 6 + 0.26;
    add(g, cyl(0.011, 0.03, 6), steelDk, Math.cos(a) * 0.10, 0.213, Math.sin(a) * 0.10);
  }
  // 명판
  add(g, box(0.075, 0.045, 0.006), MAT('#e4ebf1', 0.4, 0.3), 0, 0.115, 0.118);

  // ③ 다단 슬리브(스테인리스) + 단별 링 + 타이로드 4줄
  const stackBot = 0.21;
  const stackTop = 0.60;
  add(g, cyl(0.086, stackTop - stackBot, 30), steel, 0, (stackBot + stackTop) / 2, 0);
  const stages = 6;
  for (let i = 0; i <= stages; i += 1) {
    const y = stackBot + ((stackTop - stackBot) * i) / stages;
    add(g, cyl(0.090, 0.008, 30), steelDk, 0, y, 0);
  }
  [45, 135, 225, 315].forEach((deg) => {
    const a = (deg * Math.PI) / 180;
    add(g, cyl(0.006, stackTop - stackBot, 8), steelDk, Math.cos(a) * 0.094, (stackBot + stackTop) / 2, Math.sin(a) * 0.094);
    add(g, cyl(0.011, 0.014, 6), steelDk, Math.cos(a) * 0.094, stackTop + 0.005, Math.sin(a) * 0.094);
  });

  // ④ 모터 스툴(커플링 브래킷) + 커플링
  add(g, cyl2(0.055, 0.088, 0.075, 24), motorMat, 0, stackTop + 0.038, 0);
  add(g, cyl(0.032, 0.05, 16), steelDk, 0, stackTop + 0.08, 0);

  // ⑤ 상부 수직 모터 — 핀 몸통 · 상단 팬 캡 · 옆 단자함 · 리프팅 아이
  const mBot = stackTop + 0.105;
  const mTop = mBot + 0.36;
  add(g, cyl(0.098, mTop - mBot, 30), motorMat, 0, (mBot + mTop) / 2, 0);
  const fins = 9;
  for (let i = 0; i < fins; i += 1) {
    const y = mBot + ((mTop - mBot) * (i + 0.5)) / fins;
    add(g, cyl(0.102, 0.007, 30), dark, 0, y, 0);
  }
  add(g, cyl2(0.100, 0.102, 0.045, 26), motorMat, 0, mTop + 0.022, 0);   // 팬 카울
  add(g, cyl(0.062, 0.028, 20), dark, 0, mTop + 0.058, 0);              // 팬 캡
  add(g, torus(0.022, 0.007), steelDk, 0.055, mTop - 0.02, 0, 0, 0, Math.PI / 2);   // 아이볼트
  add(g, box(0.085, 0.075, 0.06), motorMat, 0, mBot + 0.14, 0.112);     // 단자함
  add(g, box(0.062, 0.05, 0.008), dark, 0, mBot + 0.14, 0.146);
  add(g, cyl(0.016, 0.05, 10), dark, 0.045, mBot + 0.05, 0.09);         // 케이블 그랜드

  g.scale.set(spec.w / 0.44, spec.h / 1.12, spec.d / 0.44);
  return g;
}

// ── 횡형 엔드석션 원심펌프 — KSB 에타놈형 ───────────────────────────────────────
// 사용자 사진(4번: 모터가 뒤에 달린 펌프): **정면(축방향) 흡입 · 위 토출** + 뒤쪽 수평 모터.
// 공용 베이스 프레임 · 볼류트 케이싱(앞) · 베어링 브래킷 · 밝은 커플링 가드 · 모터(핀·단자함·팬 커버).
// 로컬 상자: x -0.55 ~ 1.06 (기존 측면 펌프와 같은 기준 — w/1.15 로 배율).
// 노즐은 store.js nozzleAnchors()의 자리(흡입 x -0.41 앞 · 토출 케이싱 위)에 그린다.
function buildPumpHorizontal(spec) {
  const g = new THREE.Group();
  const blue = MAT(spec.color, 0.4, 0.55);
  const motorMat = MAT('#33526f', 0.45, 0.65);
  const steel = MAT('#9aa3ab', 0.35, 0.85);
  const dark = MAT('#252b31', 0.7, 0.45);
  const guard = MAT('#d9b33a', 0.45, 0.5);            // 노란 커플링 가드(사진 그대로)

  // ① 공용 베이스 프레임 — 채널 두줄 + 바닥판 + 앙카판
  add(g, box(1.58, 0.075, 0.40), dark, 0.25, 0.037, 0);
  add(g, box(1.62, 0.022, 0.46), dark, 0.25, 0.011, 0);
  [-1, 1].forEach((sz) => add(g, box(1.58, 0.05, 0.05), dark, 0.25, 0.10, sz * 0.175));
  [-0.44, 0.95].forEach((x) => add(g, box(0.16, 0.02, 0.40), steel, x, 0.012, 0));

  // ② 볼류트 케이싱(앞 · -X) — 원형 몸통 + 앞판 + 중심 보스(흡입)
  const cx = -0.26;
  const cy = 0.40;
  add(g, cyl(0.24, 0.26, 30), blue, cx, cy, 0, 0, 0, Math.PI / 2);       // 케이싱 몸통
  add(g, cyl(0.255, 0.035, 30), blue, cx - 0.14, cy, 0, 0, 0, Math.PI / 2); // 앞 뚜껑 링
  add(g, cyl(0.15, 0.045, 26), blue, cx - 0.175, cy, 0, 0, 0, Math.PI / 2); // 흡입 보스
  // 케이싱 발 — 베이스에서 케이싱으로
  add(g, box(0.26, 0.14, 0.30), blue, cx, 0.15, 0);
  // 토출 목(케이싱 위) — 플랜지와 배관은 노즐쪽이 그린다
  add(g, cyl(0.10, 0.10, 22), blue, cx, cy + 0.24, 0);
  add(g, cyl(0.105, 0.02, 22), facePaintMat(spec, blue, steel), cx, cy + 0.30, 0);   // 토출 목 윗면 — 도장한 펌프는 몸통 색(v131)
  // 케이싱 볼트 둘레
  for (let i = 0; i < 10; i += 1) {
    const a = (Math.PI * 2 * i) / 10;
    add(g, cyl(0.010, 0.03, 6), steel, cx - 0.15, cy + Math.cos(a) * 0.20, Math.sin(a) * 0.20, 0, 0, Math.PI / 2);
  }
  // 명판 · 배수 플러그
  add(g, box(0.10, 0.06, 0.006), MAT('#e4ebf1', 0.4, 0.3), cx + 0.05, cy + 0.12, 0.245);
  add(g, cyl(0.018, 0.05, 10), steel, cx, cy - 0.25, 0);

  // ③ 베어링 브래킷 · 축 · 커플링 가드
  add(g, cyl2(0.075, 0.105, 0.20, 24), blue, -0.055, cy, 0, 0, 0, Math.PI / 2);
  add(g, cyl(0.032, 0.16, 16), steel, 0.065, cy, 0, 0, 0, Math.PI / 2);
  add(g, box(0.20, 0.19, 0.20), guard, 0.19, cy, 0);                       // 커플링 가드(노랑)
  add(g, box(0.205, 0.022, 0.205), guard, 0.19, cy + 0.10, 0);

  // ④ 뒤쪽 수평 모터 — 핀 몸통 · 단자함 · 아이볼트 · 뒤 팬 커버
  const mBot = 0.315;
  const mR = 0.165;
  add(g, cyl2(mR, mR, 0.05, 26), motorMat, 0.34, mBot + mR, 0, 0, 0, Math.PI / 2);   // 앞 플랜지
  add(g, cyl(mR, 0.52, 28), motorMat, 0.625, mBot + mR, 0, 0, 0, Math.PI / 2);       // 몸통
  const mFins = 8;
  for (let i = 0; i < mFins; i += 1) {
    const x = 0.40 + (0.45 * i) / mFins;
    add(g, cyl(mR * 1.035, 0.012, 28), dark, x, mBot + mR, 0, 0, 0, Math.PI / 2);
  }
  add(g, cyl(mR * 0.96, 0.06, 26), motorMat, 0.915, mBot + mR, 0, 0, 0, Math.PI / 2);  // 팬 커버
  add(g, cyl(mR * 0.62, 0.02, 20), dark, 0.952, mBot + mR, 0, 0, 0, Math.PI / 2);
  add(g, box(0.20, 0.12, 0.16), motorMat, 0.60, mBot + mR * 2 + 0.02, 0);               // 단자함(위)
  add(g, box(0.15, 0.02, 0.12), dark, 0.60, mBot + mR * 2 + 0.085, 0);
  add(g, torus(0.028, 0.009), steel, 0.50, mBot + mR * 2 + 0.02, 0, 0, 0, Math.PI / 2); // 아이볼트
  [-0.34, 0.34].forEach((dxx) => add(g, box(0.10, 0.10, 0.18), motorMat, 0.62 + dxx, mBot - 0.05, 0));  // 모터 발
  add(g, cyl(0.03, 0.05, 10), steel, 0.44, mBot - 0.06, 0.10);                          // 드레인

  g.scale.set(spec.w / 1.15, spec.h / 0.85, spec.d / 0.6);
  return g;
}

// ── 기존 측면 모터 펌프 (예전 저장 도면 그대로) ────────────────────────────────
function buildPumpSide(spec) {
  const g = new THREE.Group();
  const blue = MAT(spec.color, 0.4, 0.55);
  const motorMat = MAT('#33526f', 0.45, 0.65);
  const steel = MAT('#9aa3ab', 0.35, 0.85);
  const dark = MAT('#252b31', 0.7, 0.45);

  // 베이스 프레임
  add(g, box(1.08, 0.1, 0.5), dark, 0.02, 0.05, 0);
  add(g, box(1.08, 0.04, 0.52), dark, 0.02, 0.02, 0);

  // 볼류트 케이싱 (축 Z)
  add(g, cyl(0.24, 0.3, 28), blue, 0.12, 0.42, 0, Math.PI / 2, 0, 0);
  add(g, cyl(0.26, 0.05, 28), blue, 0.12, 0.42, 0.17, Math.PI / 2, 0, 0);
  // 흡입(IN)·토출(OUT) 노즐은 buildNozzles()가 그린다 — 속성 패널에서 관경을 고르면
  // 그 굵기로 케이싱 앞(+Z)·위(+Y)에 서고, 끝점이 손 그리기 스냅 자리가 된다.
  // 베어링 브래킷
  add(g, cyl(0.09, 0.22, 20), steel, 0.37, 0.42, 0, 0, 0, Math.PI / 2);
  // 커플링 가드
  add(g, cyl(0.075, 0.18, 16), dark, 0.52, 0.42, 0, 0, 0, Math.PI / 2);
  // 모터
  add(g, cyl(0.19, 0.04, 24), motorMat, 0.6, 0.42, 0, 0, 0, Math.PI / 2);
  add(g, cyl(0.165, 0.4, 24), motorMat, 0.8, 0.42, 0, 0, 0, Math.PI / 2);
  add(g, cyl(0.152, 0.07, 24), motorMat, 1.02, 0.42, 0, 0, 0, Math.PI / 2);
  add(g, box(0.18, 0.12, 0.16), motorMat, 0.8, 0.6, 0);
  add(g, box(0.05, 0.12, 0.3), dark, 0.68, 0.26, 0);
  add(g, box(0.05, 0.12, 0.3), dark, 0.93, 0.26, 0);
  // 펌프 지지대
  add(g, box(0.26, 0.2, 0.26), blue, 0.12, 0.2, 0);

  g.scale.set(spec.w / 1.15, spec.h / 0.85, spec.d / 0.6);
  return g;
}

// ── 탱크 / 드럼 ──────────────────────────────────────────────────────────────
function buildTank(spec) {
  const g = new THREE.Group();
  const r = Math.max(0.15, spec.w / 2);
  const h = Math.max(0.2, spec.h);
  const bodyMat = MAT(spec.color, 0.5, 0.45);
  const rimMat = MAT(shade(spec.color, 0.78), 0.55, 0.5);

  add(g, cyl(r, h * 0.96, 28), bodyMat, 0, h * 0.5, 0);
  add(g, cyl(r * 1.02, 0.035, 28), rimMat, 0, h * 0.03, 0);
  add(g, cyl(r * 0.99, 0.03, 28), rimMat, 0, h * 0.96, 0);
  [0.33, 0.66].forEach((f) => add(g, torus(r * 1.005, 0.012), rimMat, 0, h * f, 0, Math.PI / 2, 0, 0));
  // 상·하·좌·우 노즐은 buildNozzles()가 그린다 (예전 고정 상부 벤트는 제거)
  return g;
}

// ── 제어반 캐비닛 ────────────────────────────────────────────────────────────
function buildPanel(spec) {
  const g = new THREE.Group();
  const w = Math.max(0.4, spec.w), h = Math.max(0.5, spec.h), d = Math.max(0.25, spec.d);
  const bodyMat = MAT(spec.color, 0.38, 0.75);
  const doorMat = MAT(shade(spec.color, 0.93), 0.32, 0.8);
  const darkMat = MAT('#2b3238', 0.7, 0.4);

  add(g, box(w, h, d), bodyMat, 0, h / 2, 0);
  add(g, box(w * 0.94, h * 0.88, 0.02), doorMat, 0, h * 0.5, d / 2 + 0.011);
  add(g, box(w * 1.02, 0.05, d * 1.02), bodyMat, 0, h + 0.025, 0);
  // 손잡이
  add(g, box(0.03, 0.2, 0.05), darkMat, w * 0.42, h * 0.52, d / 2 + 0.035);
  // 통풍구
  for (let i = 0; i < 4; i += 1) {
    add(g, box(w * 0.4, 0.02, 0.012), darkMat, 0, h * (0.74 + i * 0.035), d / 2 + 0.022);
  }
  // 표시등 · 계기
  add(g, cyl(0.035, 0.03, 16), MAT('#d23b3b', 0.4, 0.2), -w * 0.2, h * 0.9, d / 2 + 0.03, Math.PI / 2, 0, 0);
  add(g, cyl(0.05, 0.03, 16), MAT('#1b2026', 0.5, 0.3), w * 0.18, h * 0.88, d / 2 + 0.03, Math.PI / 2, 0, 0);
  // 받침 · 상부 케이블
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sz]) => {
    add(g, box(0.09, 0.09, 0.09), darkMat, sx * (w / 2 - 0.08), 0.045, sz * (d / 2 - 0.08));
  });
  add(g, cyl(0.04, 0.22, 12), darkMat, -w * 0.3, h + 0.13, 0);
  add(g, cyl(0.03, 0.16, 12), darkMat, -w * 0.1, h + 0.1, 0);
  return g;
}

// ── 게이트밸브 (핸드휠 + 플랜지) ────────────────────────────────────────────
function buildValve(spec) {
  // 단조(A105) 연결이면 실물 단조 글로브밸브 형상으로 (v95 · 사용자 `32750`·`32752`)
  if (isForged(spec)) return buildForgedValve(spec);
  const g = new THREE.Group();
  const bodyMat = fittingMat(spec, 0.35, 0.9);
  const darkMat = MAT('#2c3238', 0.65, 0.5);

  // 몸체 (흐름 방향 X)
  add(g, cyl(0.085, 0.14, 20), bodyMat, 0, 0, 0, 0, 0, Math.PI / 2);
  add(g, cyl2(0.09, 0.09, 0.1, 20), bodyMat, 0, 0.05, 0, 0, 0, Math.PI / 2);
  // 양쪽 접합부 — 플랜지 원판 또는 단조 소켓 보스
  const forged = isForged(spec);
  [-1, 1].forEach((sx) => {
    if (forged) {
      socketBoss(g, [sx * 0.1, 0, 0], [sx, 0, 0], 0.085, bodyMat, darkMat);
      return;
    }
    // 얇은 링 판(내경·볼트 구멍) — 바깥면이 접합면(±w/2)에 정확히 닿는다.
    equipFlangeSide(g, spec, sx, { defW: 0.264, defH: 0.58, defD: 0.3, bodyEnd: 0.07, neckR: 0.085, mat: bodyMat });
  });
  // 보닛 · 스템
  add(g, cyl(0.07, 0.09, 20), bodyMat, 0, 0.11, 0);
  add(g, cyl(0.016, 0.26, 12), MAT('#aab2ba', 0.3, 0.95), 0, 0.27, 0);
  // 핸드휠
  add(g, torus(0.17, 0.018), darkMat, 0, 0.4, 0, Math.PI / 2, 0, 0);
  for (let i = 0; i < 3; i += 1) {
    add(g, box(0.33, 0.013, 0.022), darkMat, 0, 0.4, 0, 0, (Math.PI / 3) * i, 0);
  }
  add(g, cyl(0.032, 0.05, 14), darkMat, 0, 0.405, 0);

  // 📐 v138 — CAD 보기 모드: 보닛 둘레 육각 볼트 6개(솔듬한 주물 본넷의 플랜지 볼트)
  if (cadDetailOn) {
    for (let i = 0; i < 6; i += 1) {
      const a = (Math.PI * 2 * i) / 6 + Math.PI / 6;
      add(g, cyl(0.009, 0.014, 6), MAT('#3a4048', 0.5, 0.85), Math.cos(a) * 0.058, 0.158, Math.sin(a) * 0.058);
    }
  }
  g.userData.cadBonnetBolts = cadDetailOn ? 6 : 0;

  // x 배율의 기준값 0.264 = 이 메시의 실제 좌우 폭(m) — 커서 전진 폭과 1:1로 맞춘다.
  g.scale.set(spec.w / 0.264, spec.h / 0.58, spec.d / 0.3);
  return g;
}

// ── 대형 원통 저장탱크 (입형 원통 + 지지다리 + 콘 헤드 + 맨홀 + 노즐) ──────
function buildSTank(spec) {
  const g = new THREE.Group();
  const shellMat = MAT(spec.color, 0.42, 0.75);
  const headMat = MAT(shade(spec.color, 0.88), 0.45, 0.7);
  const legMat = MAT(shade(spec.color, 0.6), 0.6, 0.5);
  const steel = MAT('#8f979f', 0.4, 0.85);
  const dark = MAT('#2c3238', 0.65, 0.5);

  const R = 0.9;
  const legH = 0.55;
  const shellBot = legH + 0.24;
  const shellTop = 2.42;

  // 지지다리 4개 + 베이스 플레이트 · 거싯
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sz]) => {
    add(g, box(0.1, legH, 0.1), legMat, sx * 0.62, legH / 2, sz * 0.62);
    add(g, box(0.22, 0.028, 0.22), legMat, sx * 0.62, 0.014, sz * 0.62);
    add(g, box(0.16, 0.14, 0.02), legMat, sx * 0.62, legH - 0.1, sz * 0.44);
  });

  // 하부 원추 헤드 · 쉘 · 상부 콘 헤드
  add(g, cyl2(R, R * 0.5, 0.24, 32), headMat, 0, legH + 0.12, 0);
  add(g, cyl(R, shellTop - shellBot, 32), shellMat, 0, (shellBot + shellTop) / 2, 0);
  add(g, cyl2(R * 0.36, R, 0.3, 32), headMat, 0, shellTop + 0.15, 0);

  // 보강 링
  [0.95, 1.75].forEach((y) => add(g, torus(R * 1.005, 0.012), steel, 0, y, 0, Math.PI / 2, 0, 0));

  // 맨홀 (상부 노즐·측면 노즐은 buildNozzles()가 속성 패널 설정대로 그린다)
  add(g, cyl(0.2, 0.12, 20), headMat, 0, shellTop + 0.36, 0);
  add(g, cyl(0.28, 0.035, 24), facePaintMat(spec, headMat, steel), 0, shellTop + 0.43, 0);   // 맨홀 뚜껑 — 도장한 탱크는 몸통 색(v131)

  // 사다리 (뒤쪽) + 명판
  [-0.16, 0.16].forEach((dx) => add(g, cyl(0.014, 1.9, 8), dark, dx, legH + 1.0, -R - 0.08));
  for (let i = 0; i < 9; i += 1) add(g, cyl(0.011, 0.32, 8), dark, 0, legH + 0.2 + i * 0.2, -R - 0.08, 0, 0, Math.PI / 2);
  add(g, box(0.42, 0.22, 0.02), MAT('#e4ebf1', 0.4, 0.3), 0, 1.5, R + 0.012);

  g.scale.set(spec.w / 2.0, spec.h / 3.0, spec.d / 2.0);
  return g;
}

// ── 사각 탱크 · 수조 (보강 리브 프레임 + 맨홀 + 측면 노즐) ───────────────
function buildRTank(spec) {
  const g = new THREE.Group();
  const bodyMat = MAT(spec.color, 0.5, 0.5);
  const frameMat = MAT(shade(spec.color, 0.72), 0.55, 0.6);
  const baseMat = MAT('#5d666e', 0.65, 0.45);
  const steel = MAT('#9aa3ab', 0.35, 0.85);
  const dark = MAT('#2c3238', 0.65, 0.5);

  const W = 2.2;
  const H = 1.62;
  const Dd = 1.62;

  // 본체 · 바닥 베이스 · 상부 뚜껑
  add(g, box(W, H, Dd), bodyMat, 0, H / 2 + 0.1, 0);
  add(g, box(W + 0.16, 0.1, Dd + 0.16), baseMat, 0, 0.05, 0);
  add(g, box(W + 0.08, 0.07, Dd + 0.08), frameMat, 0, H + 0.13, 0);

  // 보강 리브 (앞뒤 수직 + 띠)
  [-0.333, 0, 0.333].forEach((f) => {
    [-1, 1].forEach((sz) => {
      add(g, box(0.07, H, 0.035), frameMat, W * f, H / 2 + 0.1, sz * (Dd / 2 + 0.018));
    });
  });
  [0.42, 0.78].forEach((f) => {
    [-1, 1].forEach((sz) => add(g, box(W + 0.02, 0.07, 0.035), frameMat, 0, H * f + 0.1, sz * (Dd / 2 + 0.018)));
    [-1, 1].forEach((sx) => add(g, box(0.035, 0.07, Dd + 0.02), frameMat, sx * (W / 2 + 0.018), H * f + 0.1, 0));
  });
  // 수평 코너 프레임
  [-1, 1].forEach((sx) => {
    [-1, 1].forEach((sz) => add(g, box(0.06, H, 0.06), frameMat, sx * W / 2, H / 2 + 0.1, sz * Dd / 2));
  });

  // 맨홀 + 경첩
  add(g, cyl(0.26, 0.07, 22), frameMat, 0.5, H + 0.19, 0.35);
  add(g, box(0.12, 0.05, 0.1), dark, 0.76, H + 0.2, 0.35);

  // 측면·상부·바닥 노즐은 buildNozzles()가 속성 패널 설정대로 그린다

  g.scale.set(spec.w / 2.4, spec.h / 1.8, spec.d / 1.8);
  return g;
}

function shade(hex, factor) {
  const c = new THREE.Color(hex);
  c.multiplyScalar(factor);
  return '#' + c.getHexString();
}

// ── 입형 인라인 펌프 (하부 흉입 플랜지 · 세로 모터 · 단자함 · 기초 베이스) ─────
function buildVPump(spec) {
  const g = new THREE.Group();
  const bodyMat = MAT(spec.color, 0.4, 0.6);
  const motorMat = MAT(shade(spec.color, 0.72), 0.45, 0.7);
  const steel = MAT('#9aa3ab', 0.35, 0.85);
  const dark = MAT('#252b31', 0.7, 0.45);

  // 기초 베이스 플레이트 · 앙커 볼트
  add(g, box(0.5, 0.04, 0.5), dark, 0, 0.02, 0);
  add(g, box(0.34, 0.06, 0.34), bodyMat, 0, 0.07, 0);
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sz]) => {
    add(g, cyl(0.016, 0.05, 10), steel, sx * 0.2, 0.045, sz * 0.2);
  });

  // 흉입(하부) 플랜지 — 얇은 링 판(내경·볼트 구멍) + 목
  const riseV = (Number(spec.h) || 0.85) / 0.85;
  const vT = 0.016 / riseV;                     // 판 두께(로컬) — 월드 16mm
  const vFace = facePaintMat(spec, bodyMat, steel);   // 도장한 펌프는 흡입·토출 플랜지도 몸통 색(v131)
  flangeMesh(g, new THREE.Vector3(0, 0.115, 0), new THREE.Vector3(0, 1, 0), 0.155, 0.1, vT, vFace);
  add(g, cyl(0.1, 0.05, 20), vFace, 0, 0.155, 0);

  // 볼류트 케이싱 + 볼트 이어
  add(g, cyl(0.15, 0.2, 28), bodyMat, 0, 0.28, 0);
  add(g, torus(0.152, 0.016), bodyMat, 0, 0.28, 0, Math.PI / 2, 0, 0);
  for (let i = 0; i < 6; i += 1) {
    const a = (Math.PI * 2 * i) / 6;
    add(g, cyl(0.017, 0.035, 8), steel, Math.cos(a) * 0.138, 0.385, Math.sin(a) * 0.138);
  }

  // 토출(상부) 플랜지
  flangeMesh(g, new THREE.Vector3(0, 0.415, 0), new THREE.Vector3(0, 1, 0), 0.155, 0.1, vT, vFace);

  // 모터 브래킷 · 모터(냉각핀) · 상단 캡 · 리프팅 아이
  add(g, cyl(0.11, 0.07, 20), motorMat, 0, 0.465, 0);
  add(g, cyl(0.115, 0.25, 26), motorMat, 0, 0.625, 0);
  for (let i = 0; i < 7; i += 1) add(g, cyl(0.121, 0.011, 26), motorMat, 0, 0.53 + i * 0.031, 0);
  add(g, cyl(0.1, 0.035, 20), dark, 0, 0.767, 0);
  add(g, torus(0.03, 0.009), steel, 0.055, 0.8, 0, 0, 0, Math.PI / 2);

  // 단자함 · 명판
  add(g, box(0.12, 0.1, 0.08), motorMat, -0.01, 0.65, 0.125);
  add(g, box(0.1, 0.05, 0.02), MAT('#e4ebf1', 0.4, 0.3), 0, 0.29, 0.152);

  g.scale.set(spec.w / 0.42, spec.h / 0.85, spec.d / 0.42);
  return g;
}

// ── 입형 다단 부스터 펌프 (v98) ──────────────────────────────────────────────
// 사용자 사진(2026-12-05, Grundfos 스타일): **스테인리스 각관 받침 프레임** 위에
// 세로로 선 **다단 스테이지(적층 케이싱 + 타이로드)** + 그 위 **검은 모터**(냉각핀·단자함·팬 카울).
// 하부 양옆으로 흡입(IN)·토출(OUT)이 **수평**으로 나란히 뽑힌다 — 목·플랜지는 buildNozzles()가
// equipNozzles()의 자리(-0.105, 0.34, 0 / +0.105, 0.34, 0)에 그린다.
function buildMPump(spec) {
  const g = new THREE.Group();
  const frameMat = MAT(spec.color, 0.35, 0.85);          // 스테인리스 받침 프레임
  const steel = MAT('#cfd6dc', 0.28, 0.9);               // 스테이지 케이싱
  const steelDark = MAT('#a9b1b9', 0.35, 0.8);
  const motorMat = MAT('#262c33', 0.55, 0.45);           // 검은 모터
  const dark = MAT('#1d2228', 0.7, 0.4);

  // ① 받침 프레임 — 각관 다리 4 + 바닥 판 + 상부 사각 링
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sz]) => {
    add(g, box(0.042, 0.20, 0.042), frameMat, sx * 0.26, 0.10, sz * 0.21);
    add(g, box(0.10, 0.012, 0.10), frameMat, sx * 0.26, 0.006, sz * 0.21);
  });
  [-1, 1].forEach((sz) => add(g, box(0.56, 0.04, 0.042), frameMat, 0, 0.22, sz * 0.21));
  [-1, 1].forEach((sx) => add(g, box(0.042, 0.04, 0.40), frameMat, sx * 0.26, 0.22, 0));

  // ② 펌프 받침 판 (프레임 위)
  add(g, box(0.24, 0.028, 0.24), steelDark, 0, 0.254, 0);

  // ③ 다단 스테이지 — 아래 흡입 케이싱 + 적층 스테이지 5단 + 상부 커버
  add(g, cyl(0.105, 0.10, 28), steel, 0, 0.32, 0);
  add(g, cyl(0.112, 0.014, 28), steelDark, 0, 0.372, 0);
  for (let i = 0; i < 5; i += 1) {
    add(g, cyl(0.095, 0.042, 28), steel, 0, 0.403 + i * 0.046, 0);
    add(g, cyl(0.101, 0.008, 28), steelDark, 0, 0.381 + i * 0.046, 0);
  }
  add(g, cyl(0.10, 0.05, 28), steelDark, 0, 0.635, 0);
  // 타이로드 4개 — 스테이지를 잡아 주는 가는 봉
  [45, 135, 225, 315].forEach((deg) => {
    const a = deg * Math.PI / 180;
    add(g, cyl(0.0065, 0.30, 8), steelDark, Math.cos(a) * 0.108, 0.46, Math.sin(a) * 0.108);
    add(g, cyl(0.011, 0.012, 8), steelDark, Math.cos(a) * 0.108, 0.615, Math.sin(a) * 0.108);
  });

  // ④ 커플링 브래킷 + 모터(냉각핀) + 팬 카울
  add(g, cyl(0.075, 0.06, 22), motorMat, 0, 0.69, 0);
  add(g, cyl(0.095, 0.36, 26), motorMat, 0, 0.90, 0);
  for (let i = 0; i < 8; i += 1) add(g, cyl(0.099, 0.008, 26), dark, 0, 0.755 + i * 0.041, 0);
  add(g, cyl(0.088, 0.06, 22), dark, 0, 1.11, 0);
  add(g, cyl(0.070, 0.018, 20), motorMat, 0, 1.149, 0);
  // 리프팅 아이
  add(g, torus(0.026, 0.008), steelDark, 0.05, 1.0, 0, 0, 0, Math.PI / 2);

  // ⑤ 단자함 · 명판
  add(g, box(0.10, 0.075, 0.07), motorMat, 0, 0.86, 0.115);
  add(g, box(0.084, 0.052, 0.006), dark, 0, 0.86, 0.152);
  add(g, box(0.075, 0.045, 0.006), MAT('#e4ebf1', 0.4, 0.3), 0, 0.32, 0.107);

  g.scale.set(spec.w / 0.62, spec.h / 1.15, spec.d / 0.52);
  return g;
}

// ── 기어식 버터플라이 밸브 (웨이퍼 바디 + 볼트 플랜지 + 기어박스 + 핸드휠) ──
// v93 — 웨이퍼 몸체를 **m 단위 실제 치수**로 그린다(Y스트레이너와 같은 방식).
//  예전에는 로컬 형상(반지름 0.115)에 x·y·z 배율을 따로 곱했는데, 150A의 d 배율(외경비 1.45)이
//  판 외경 비율(280/210 = 1.33)보다 커져 파란 몸체(≈332mm)가 플랜지 판(280mm)보다 튀어나왔다
//  (사용자 `32708`·`32710`). 지금은 몸체 외경 = butterflyWaferOd(bore) — 볼트원(PCD) 안쪽에
//  딱 맞는다: 80A 150 < 185 · 100A 175 < 210 · 150A 240 < 280 · 200A 290 < 330.
//  스템·기어박스·핸들은 몸체 위로 rise(외경비^0.65)만큼 세운다.
function buildButterfly(spec) {
  const g = new THREE.Group();
  const bodyMat = fittingMat(spec, 0.35, 0.72);
  const gearMat = fittingShadeMat(spec, 0.78, 0.5, 0.65);
  const steel = MAT('#9aa3ab', 0.35, 0.85);
  const dark = MAT('#2c3238', 0.65, 0.5);

  const bore = BORES[spec.bore] ? spec.bore : SIZE_REF_BORE;
  const bs = boreScale(bore);
  const plan = bs.plan || 1;
  const rise = bs.rise || 1;
  const od = boreOd(bore);
  const half = Math.max(0.035, (Number(spec.w) || 0.174 * plan) / 2);   // 접합면 = ±half
  const T = Math.min(flangeTh(bore), half * 0.45);                      // KS 10K 판 두께
  const R = flangeOd(bore) / 2;                                         // 판 외경 반지름
  const rw = Math.min(butterflyWaferOd(bore) / 2, R * 0.97);            // 웨이퍼 몸체 반지름
  const boreR = (od / 2) * 1.03;

  // 웨이퍼 바디 (흐름 X) — 판 사이를 채우는 원판
  add(g, cyl(rw, Math.max(0.01, 2 * (half - T)), 34), bodyMat, 0, 0, 0, 0, 0, Math.PI / 2);
  // 양단 접합부 — 플랜지면 얇은 링 판, 단조형이면 소켓 보스만
  const forged = isForged(spec);
  [-1, 1].forEach((sx) => {
    if (forged) {
      socketBoss(g, [sx * half, 0, 0], [sx, 0, 0], rw * 0.62, bodyMat, steel,
        { h: Math.max(0.02, 2 * T) });
      return;
    }
    flangeMesh(g, new THREE.Vector3(sx * (half - T / 2), 0, 0), new THREE.Vector3(sx, 0, 0),
      R, boreR, T, bodyMat, bore);
  });
  // 상·하 볼트 러그 — 판 안쪽에 앉는다
  const lugH = Math.max(0.018, 0.05 * rise);
  add(g, box(0.085 * plan, lugH, 0.055 * plan), bodyMat, 0, rw * 0.93, 0);
  add(g, box(0.085 * plan, lugH * 0.78, 0.055 * plan), bodyMat, 0, -rw * 0.93, 0);
  // 스템 넥 · 기어박스 · 핸드휠 — 몸체 위로
  const y0 = rw * 0.9;
  add(g, cyl(0.034 * plan, 0.1 * rise, 16), steel, 0, y0 + 0.05 * rise, 0);
  add(g, box(0.15 * plan, 0.11 * rise, 0.12 * plan), gearMat, 0, y0 + 0.15 * rise, 0);
  add(g, box(0.1 * plan, 0.04 * rise, 0.09 * plan), dark, 0, y0 + 0.22 * rise, 0.02 * plan);
  add(g, cyl(0.014 * plan, 0.06 * rise, 10), steel, 0, y0 + 0.27 * rise, 0);
  add(g, torus(0.095 * plan, 0.014 * plan), dark, 0, y0 + 0.31 * rise, 0, Math.PI / 2, 0, 0);
  for (let i = 0; i < 3; i += 1) add(g, box(0.19 * plan, 0.011 * rise, 0.02 * plan), dark, 0, y0 + 0.31 * rise, 0, 0, (Math.PI / 3) * i, 0);
  add(g, cyl(0.022 * plan, 0.03 * rise, 12), dark, 0, y0 + 0.335 * rise, 0);
  // 📐 v138 — CAD 보기 모드: 기어박스 옆 수동 레버 핸들 + 기어박스 뚜껑 육각 볼트 4개
  if (cadDetailOn) {
    const gy = y0 + 0.15 * rise;
    add(g, cyl(0.020 * plan, 0.055 * plan, 12), steel, -0.082 * plan, gy, 0, 0, 0, Math.PI / 2);
    add(g, box(0.40 * plan, 0.026 * rise, 0.030 * plan), dark, -0.305 * plan, gy, 0);
    add(g, cyl(0.022 * plan, 0.12 * plan, 12), MAT('#20252b', 0.6, 0.3), -0.455 * plan, gy, 0, 0, 0, Math.PI / 2);
    const boltM = MAT('#3a4048', 0.5, 0.85);
    [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([bx, bz]) => {
      add(g, cyl(0.0085 * plan, 0.010 * rise, 6), boltM, bx * 0.062 * plan, y0 + 0.208 * rise, bz * 0.050 * plan);
    });
  }
  g.userData.cadLever = cadDetailOn;
  return g;
}

// ── Y자 스트레이너 (경사형) ───────────────────────────────────────────────────
// 사용자 제보(2026-11-25 `31601`·`31603`): "스트레이너 모양 이거 아니야 손잡이 없는
// y자 스트레이너이고 플렌지 크기는 왜케 안맞아 스트레이너 너무 커 … 50a여서 80a로
// 변경하니까 배관을 잡아먹었어"
//  · 핸드휠·수직 스템은 이 부속에 없다 — 스트레이너는 손잡이 없는 부속이라 통째로 뺐다.
//  · 형상을 **처음부터 m 단위 실제 치수**로 그린다. 예전에는 로컬 형상(0.296×0.5×0.34)에
//    w·h·d 배율을 따로 곱해서, h와 d 배율이 달라 플랜지 판이 타원이 되고 50A 판(195mm)이
//    80A 판(185mm)보다 커졌다. 지금은 판 외경 = flangeOd(bore), 판 두께 = flangeTh(bore),
//    몸체 반지름 = 배관 외경×0.62로 다른 밸브·배관 끝 플랜지와 100% 같은 KS 10K 표를 쓴다
//    (50A 155 < 65A 175 < 80A 185 < 100A 210mm).
function buildYValve(spec) {
  const g = new THREE.Group();
  // v135 — 기본색(#b9bfc6)은 중성 금속이라 isPaintedFitting=false → 몸통·캡 판 모두 은색·회색 금속 톤.
  //  색을 입히면(파랑 등) 몸통·볼트 캡 판이 같은 도장 재질로 칠해진다(facePaintMat).
  const bodyMat = fittingMat(spec, 0.42, 0.62);
  const steel = MAT('#9aa3ab', 0.35, 0.85);
  const dark = MAT('#2c3238', 0.65, 0.5);
  const bore = BORES[spec.bore] ? spec.bore : SIZE_REF_BORE;
  const plan = boreScale(bore).plan || 1;
  const od = boreOd(bore);
  const half = Math.max(0.03, (Number(spec.w) || 0.296 * plan) / 2);   // 접합면 = ±half
  const T = Math.min(flangeTh(bore), half * 0.4);                     // KS 10K 판 두께
  const R = flangeOd(bore) / 2;                                       // KS 10K 판 외경 반지름
  const rb = od * 0.62;              // 몸체 반지름 — 배관보다 한 치수 굵은 주조 바디
  const br = od * 0.52;              // Y 바스켓(스크린실) 반지름
  const boreR = (od / 2) * 1.03;     // 판 가운데 내경

  // 유로 방향 직선 바디 (X) — 양 끝은 판 뒤로 들어가는 주조 숄더
  const bodyLen = Math.max(0.01, 2 * (half - T));
  add(g, cyl(rb, bodyLen, 26), bodyMat, 0, 0, 0, 0, 0, Math.PI / 2);
  [-1, 1].forEach((sx) => add(g, cyl(rb * 1.04, T * 0.9, 26), bodyMat,
    sx * (half - T * 1.45), 0, 0, 0, 0, Math.PI / 2));

  // 양단 접합부 — KS 10K 링 판(내경·볼트 구멍), 단조형이면 소켓 보스만
  const forged = isForged(spec);
  [-1, 1].forEach((sx) => {
    if (forged) {
      socketBoss(g, [sx * half, 0, 0], [sx, 0, 0], rb, bodyMat, steel);
      return;
    }
    flangeMesh(g, new THREE.Vector3(sx * (half - T / 2), 0, 0), new THREE.Vector3(sx, 0, 0),
      R, boreR, T, bodyMat, bore);
  });

  // ── Y 바스켓 — 아래로 45°, 하류 쪽으로 비스듬히 뻗고 끝에 볼트 캡(플러그) ──
  // 45°라 수평 이동 = 수직 낙하. 캡이 하류 플랜지 면을 넘지 않도록 방 길이를 잡는다.
  //  · 하류 = 로컬 +X(배치 진행 방향). 흡입(IN) 노즐처럼 유체가 **반대로** 흐르는 계통에서는
  //    yflip=1로 바스켓을 −X(펌프 쪽 하류)로 돌린다 — 유로·플랜지·캡 모양은 그대로다(v92).
  const fy = spec.yflip ? -1 : 1;
  const dx = Math.SQRT1_2 * fy;
  const dy = -Math.SQRT1_2;
  const capR = Math.max(0.016, br * 1.26);            // 캡 판 반지름
  const x0 = -0.8 * half * fy;                        // 바스켓 목이 몸체 상류 쪽에 붙는다
  const runX = Math.max(od * 0.72, (half - capR * 0.9) + 0.8 * half);
  const Lb = runX / Math.SQRT1_2;
  const A = [x0, -rb * 0.12, 0];
  const B = [x0 + dx * Lb, -rb * 0.12 + dy * Lb, 0];
  // 주조 필렛 — 몸체에서 바스켓으로 이어지는 살집
  addTube(g, A, [A[0] + dx * br * 1.15, A[1] + dy * br * 1.15, 0], br * 1.22, bodyMat, 26);
  addTube(g, A, B, br, bodyMat, 26);                  // 스크린실
  // 캡 자리 목 — 판이 앉는 짧은 칼라
  addTube(g, [B[0] - dx * 0.026, B[1] - dy * 0.026, 0], B, br * 1.04, bodyMat, 26);
  // 볼트 캡 — 링 판 + 가운데 육각 플러그 + 배수 마개
  const capT = Math.max(0.012, Math.min(0.020, T * 0.9));
  const capDir = new THREE.Vector3(dx, dy, 0);
  flangeMesh(g, new THREE.Vector3(B[0] + dx * capT / 2, B[1] + dy * capT / 2, 0), capDir,
    capR, br * 0.66, capT, facePaintMat(spec, bodyMat, steel));
  const qY = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), capDir);
  const put = (geo, mat, t) => {
    const m = new THREE.Mesh(geo, mat);
    m.position.set(B[0] + dx * t, B[1] + dy * t, 0);
    m.quaternion.copy(qY);
    m.castShadow = true;
    m.receiveShadow = true;
    g.add(m);
    return m;
  };
  put(cyl(br * 0.5, 0.026, 6), dark, capT + 0.013);   // 육각 플러그
  put(cyl(br * 0.2, 0.018, 6), steel, capT + 0.035);  // 배수 마개
  return g;
}

// ── 볼밸브 (바디 + 레버 핸들) ─────────────────────────────
function buildBall(spec) {
  // 단조(A105) 볼밸브는 흑철 몸통 + 소켓 보스 + 레버 (v95)
  if (isForged(spec)) return buildForgedBall(spec);
  const g = new THREE.Group();
  const bodyMat = fittingMat(spec, 0.35, 0.8);
  const steel = MAT('#9aa3ab', 0.35, 0.85);
  const dark = MAT('#2c3238', 0.6, 0.5);

  add(g, sphere(0.075, 20), bodyMat, 0, 0, 0);
  add(g, cyl(0.052, 0.2, 20), bodyMat, 0, 0, 0, 0, 0, Math.PI / 2);
  const forged = isForged(spec);
  [-1, 1].forEach((sx) => {
    if (forged) socketBoss(g, [sx * 0.092, 0, 0], [sx, 0, 0], 0.055, bodyMat, steel);
    else equipFlangeSide(g, spec, sx, { defW: 0.234, defH: 0.34, defD: 0.24, bodyEnd: 0.1, mat: facePaintMat(spec, bodyMat, steel) });
  });
  add(g, cyl(0.03, 0.04, 14), bodyMat, 0, 0.075, 0);
  add(g, cyl(0.024, 0.06, 12), steel, 0, 0.11, 0);
  // 레버 — 수직(세운) 밸브에서는 유로(X)를 따라가면 안 되므로 옆(Z)으로 뉘인다.
  // dir(배관 진행 벡터)로 세워 놓인 경우도 같은 규칙을 따른다 — 유로가 수직이면 레버는 옆으로.
  const verticalFlow = spec.axis === 'y' || (Array.isArray(spec.dir) && spec.dir.length === 3
    && Math.abs(Number(spec.dir[1]) || 0) > 0.95 * (Math.hypot(...spec.dir.map(Number)) || 1));
  if (verticalFlow) add(g, box(0.024, 0.02, 0.19), dark, 0, 0.145, 0.035);
  else add(g, box(0.19, 0.02, 0.024), dark, 0.035, 0.145, 0);
  add(g, cyl(0.026, 0.03, 12), dark, 0, 0.148, 0);

  g.scale.set(spec.w / 0.234, spec.h / 0.34, spec.d / 0.24);
  return g;
}

// ── 단조 밸브 (A105 · CLASS 800) ────────────────────────────────────────────
// 사용자 제보(`32750`)·실물 사진(`32752` — A105 단조 글로브밸브 나사식(PT) CLASS 800):
//  예전에는 은색 뭉툭한 캡 하나라 단조밸브로 보이지 않았다. 실물 특징 그대로 그린다 —
//   · 진한 흑철/단조색 몸통(#33383f 안팎)          · 양 끝 두꺼운 소켓(PT 나사) 보스
//   · 4볼트 타원 본넷 플랜지                        · 요크·패킹 글랜드 볼트
//   · 상단 원형(타원) 핸드휠 — 단조 **볼밸브는 실물처럼 레버** 그대로
//  양 끝 보스의 **바깥면이 접합면(±w/2)** 과 정확히 같다 — 배관·니쁠과 0mm로 맞물린다.
function forgedBodyMat(spec) {
  const c = String((spec && spec.color) || '');
  const m = /^#([0-9a-f]{6})$/i.exec(c);
  if (!m) return MAT('#33383f', 0.62, 0.55);
  const v = parseInt(m[1], 16);
  const r = (v >> 16) & 255, g = (v >> 8) & 255, b = v & 255;
  const lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
  // 기본 회색(#cfd4d8·#d8dde2)은 단조 흑철색으로, 사용자가 고른 어두운 색은 그대로.
  return lum > 0.55 ? MAT('#33383f', 0.62, 0.55) : MAT(c, 0.62, 0.55);
}

// 단조 소켓 보스 — 끝면이 접합면(±half)에 딱 맞고 **안쪽으로만** 자란다.
function forgedBoss(parent, sx, half, r, bodyMat, darkMat) {
  const L = Math.min(half * 0.55, Math.max(0.025, r * 1.15));
  const x = sx * half;
  const RX = Math.PI / 2;                       // 원통 축을 X로 눕힌다
  // 소켓 몸통 — 끝면(접합면) → 안쪽
  const bossMain = add(parent, cyl(r, L, 22), bodyMat, x - sx * L / 2, 0, 0, 0, 0, RX);
  bossMain.userData.forgedBoss = { face: x, r, L };   // 검증용 — 끝면이 접합면(±w/2)과 같은가
  // 끝 칼라 — 접합면 바로 안쪽의 두꺼운 소켓 입구
  const bossLip = add(parent, cyl(r * 1.14, L * 0.16, 22), bodyMat, x - sx * L * 0.08, 0, 0, 0, 0, RX);
  bossLip.userData.forgedBoss = { face: x, r, L };
  // 나사부 링 + 육각 조임부
  add(parent, cyl(r * 1.02, L * 0.18, 22), darkMat, x - sx * L * 0.30, 0, 0, 0, 0, RX);
  add(parent, cyl(r * 1.08, L * 0.22, 6), darkMat, x - sx * L * 0.62, 0, 0, 0, 0, RX);
  return L;
}

function buildForgedValve(spec) {
  const g = new THREE.Group();
  const bodyMat = forgedBodyMat(spec);
  const darkMat = MAT('#20252b', 0.68, 0.42);
  const steel = MAT('#8b939b', 0.42, 0.82);
  const half = Math.max(0.03, Math.abs(Number(spec.w) || 0.264) / 2);   // 접합면 = ±half
  const bore = BORES[spec.bore] ? spec.bore : SIZE_REF_BORE;
  const od = boreOd(bore);
  const rb = Math.max(0.026, Math.min(0.60 * half, 0.66 * od));         // 몸통 반지름
  const bossR = rb * 0.80;
  const bossL = Math.min(half * 0.55, Math.max(0.025, bossR * 1.15));

  // ① 몸통 — 가운데가 둥근 단조 바디(살짝 길쭉하게)
  const ball = add(g, sphere(rb, 22), bodyMat, 0, 0, 0);
  ball.scale.set(1.18, 0.92, 0.96);
  // ② 몸통 ↔ 보스 목
  const x0 = Math.min(rb * 0.62, Math.max(0.01, half - bossL));
  const neckL = Math.max(0.01, half - bossL - x0);
  [-1, 1].forEach((sx) => {
    add(g, cyl(rb * 0.70, neckL, 22), bodyMat, sx * (x0 + neckL / 2), 0, 0, 0, 0, Math.PI / 2);
    forgedBoss(g, sx, half, bossR, bodyMat, darkMat);
  });

  // ③ 본넷 플랜지 — 위에서 보면 길쭉한 타원판 + 4볼트
  const yBon = rb * 0.72;
  const tB = Math.max(0.010, rb * 0.15);
  const Rb = rb * 1.02;
  const plate = add(g, cyl2(Rb, Rb * 1.03, tB, 22), bodyMat, 0, yBon, 0);
  plate.scale.set(1.18, 1, 0.74);
  const plate2 = add(g, cyl2(Rb * 0.78, Rb * 0.80, tB * 0.9, 18), bodyMat, 0, yBon + tB * 0.9, 0);
  plate2.scale.set(1, 1, 0.86);
  const boltR = Math.max(0.0045, rb * 0.075);
  [[1, 1], [1, -1], [-1, 1], [-1, -1]].forEach(([sx, sz]) => {
    add(g, cyl(boltR, tB * 1.5, 6), darkMat, sx * Rb * 0.72, yBon + tB * 0.75, sz * Rb * 0.46);
    add(g, cyl(boltR * 0.78, tB * 0.5, 6), steel, sx * Rb * 0.72, yBon + tB * 1.62, sz * Rb * 0.46);
  });

  // ④ 요크(두 기둥) · 패킹 글랜드 · 스템
  const yBonTop = yBon + tB * 1.35;
  const rodR = Math.max(0.005, rb * 0.085);
  const rodX = rb * 0.46;
  const yokeTop = yBonTop + rb * 1.45;
  [-1, 1].forEach((sx) => {
    addTube(g, [sx * rodX, yBonTop, 0], [sx * rodX, yokeTop - tB * 0.5, 0], rodR, bodyMat, 10);
  });
  // 글랜드 받침 판 + 조임 너트
  add(g, box(rodX * 2.9, tB * 0.8, rodX * 2.2), bodyMat, 0, yokeTop - tB * 0.4, 0);
  add(g, cyl(rb * 0.24, tB * 1.0, 6), darkMat, 0, yokeTop, 0);
  add(g, cyl(rb * 0.10, tB * 0.9, 10), steel, 0, yokeTop + tB * 0.5, 0);

  // ⑤ 스템 · 상단 핸드휠(타원)
  const yWheel = yokeTop + rb * 0.62;
  add(g, cyl(rb * 0.085, Math.max(0.01, yWheel - yBonTop), 10), steel, 0, (yWheel + yBonTop) / 2, 0);
  const hwR = rb * 1.72;
  const hwT = Math.max(0.005, rb * 0.095);
  const wheel = add(g, torus(hwR, hwT), darkMat, 0, yWheel, 0, Math.PI / 2, 0, 0);
  wheel.scale.set(1.16, 1, 0.86);
  for (let i = 0; i < 3; i += 1) {
    add(g, box(hwR * 1.92, hwT * 0.7, hwT * 1.1), darkMat, 0, yWheel, 0, 0, (Math.PI / 3) * i, 0);
  }
  add(g, cyl(rb * 0.26, rb * 0.22, 14), darkMat, 0, yWheel, 0);

  // 키(height) — 실물 비율을 유지한 채 spec.h 쪽으로만 살짝 늘린다.
  const hNat = yWheel + hwT * 1.2;
  const hWant = Math.max(0.08, Math.abs(Number(spec.h) || hNat));
  const sy = Math.max(0.75, Math.min(1.45, hWant / hNat));
  const dz = Math.max(0.85, Math.min(1.15, Math.abs(Number(spec.d) || 2 * rb) / (2 * rb)));
  g.scale.set(1, sy, dz);
  return g;
}

// 단조 볼밸브 — 몸체·소켓은 단조 그대로, 손잡이는 실물처럼 **레버**.
function buildForgedBall(spec) {
  const g = new THREE.Group();
  const bodyMat = forgedBodyMat(spec);
  const darkMat = MAT('#20252b', 0.68, 0.42);
  const steel = MAT('#8b939b', 0.42, 0.82);
  const red = MAT('#c0392b', 0.45, 0.35);
  const half = Math.max(0.03, Math.abs(Number(spec.w) || 0.234) / 2);
  const bore = BORES[spec.bore] ? spec.bore : SIZE_REF_BORE;
  const od = boreOd(bore);
  const rb = Math.max(0.024, Math.min(half * 0.66, 0.78 * od));

  const ball = add(g, sphere(rb, 20), bodyMat, 0, 0, 0);
  ball.scale.set(1.1, 0.96, 0.96);
  add(g, cyl(rb * 0.82, half * 0.9, 22), bodyMat, 0, 0, 0, 0, 0, Math.PI / 2);
  const bossR = rb * 0.86;
  [-1, 1].forEach((sx) => forgedBoss(g, sx, half, bossR, bodyMat, darkMat));

  // 스템·레버 — 세워 놓은 밸브(수직 유로)에서는 레버를 옆(Z)으로 뉜다.
  add(g, cyl(rb * 0.32, rb * 0.5, 14), bodyMat, 0, rb * 0.88, 0);
  add(g, cyl(rb * 0.20, rb * 0.45, 12), steel, 0, rb * 1.25, 0);
  const verticalFlow = spec.axis === 'y' || (Array.isArray(spec.dir) && spec.dir.length === 3
    && Math.abs(Number(spec.dir[1]) || 0) > 0.95 * (Math.hypot(...spec.dir.map(Number)) || 1));
  const leverY = rb * 1.52;
  add(g, cyl(rb * 0.30, rb * 0.26, 12), darkMat, 0, leverY, 0);
  if (verticalFlow) {
    add(g, box(rb * 0.28, rb * 0.18, rb * 3.2), red, 0, leverY, rb * 1.5);
  } else {
    add(g, box(rb * 3.2, rb * 0.18, rb * 0.28), red, rb * 1.5, leverY, 0);
  }
  return g;
}

// ── 스윙 체크밸브 (플랜지형 · 둥근 보울 몸통 + 2단 볼트 커버 + 힌지 플러그) ────────
// v133 — 사용자 사진(`34648`, TGK 플랜지형 스윙 체크밸브) 실물 모양:
//  · 양쪽 KS 10K 플랜지 사이에 **아래로 둥글게 내려앉은 주철 보울 몸통**(배가 나온 형태)
//  · 그 위로 좁은 목 → **2단 원형 상부 커버**(본넷 링 + 홈 + 윗 커버 판) + 육각 볼트 6개
//  · 몸통 앞면(+Z) 위쪽 한쪽의 **둥근 힌지 핀 플러그 보스**
//  · 치수는 기본 100A 값(CHECK_DEF 0.26 × 0.26 × 0.24) 기준으로 g.scale 로 맞춘다.
//  · 플랜지 판은 equipFlangeSide(flangeFrame)로 그려 월드에서 정확한 원이 되고,
//    판의 **바깥면**이 접합면(±spec.w/2 = flangedPorts 의 ±w/2)에 딱 닿는다.
//  · v131 도장 규칙 유지: 색을 입히면 몸통·커버·플랜지가 모두 같은 도장 재질,
//    볼트·핀 같은 작은 금속 포인트만 금속색으로 남는다.
const CHECK_DEF = { w: 0.26, h: 0.26, d: 0.24 };
function buildCheck(spec) {
  const g = new THREE.Group();
  const bodyMat = fittingMat(spec, 0.4, 0.78);
  const seamMat = fittingShadeMat(spec, 0.58, 0.55, 0.45);   // 커버 사이 홈 · 핀 홈 — 도장이면 같은 색의 어두운 톤
  const steel = MAT('#9aa3ab', 0.35, 0.85);
  const dark = MAT('#2c3238', 0.6, 0.5);
  const faceMat = facePaintMat(spec, bodyMat, steel);

  // ① 양단 플랜지(또는 단조 소켓 보스) — 판 바깥면 = 접합면 ±w/2
  const forged = isForged(spec);
  [-1, 1].forEach((sx) => {
    if (forged) {
      socketBoss(g, [sx * CHECK_DEF.w / 2, 0, 0], [sx, 0, 0], 0.085, bodyMat, steel);
      return;
    }
    equipFlangeSide(g, spec, sx, {
      defW: CHECK_DEF.w, defH: CHECK_DEF.h, defD: CHECK_DEF.d,
      bodyEnd: 0.058, neckR: 0.052, mat: faceMat,
    });
  });

  // ② 몸통 — 아래로 둥글게 내려앉은 보울(배가 나온 형태) + 좌우 숄더 + 본넷 목
  const bowl = add(g, sphere(0.085, 26), bodyMat, 0, -0.030, 0);
  bowl.scale.set(0.86, 1.0, 1.0);
  add(g, cyl(0.058, 0.10, 24), bodyMat, 0, -0.012, 0, 0, 0, Math.PI / 2);   // 보울 좌우 숄더
  add(g, cyl(0.056, 0.048, 24), bodyMat, 0, 0.048, 0);                      // 보울 위 목(본넷 자리)

  // ③ 2단 원형 상부 커버 — 아래 본넷 링 → 홈 → 위 커버 판 → 육각 볼트 6개
  add(g, cyl(0.088, 0.020, 32), bodyMat, 0, 0.082, 0);      // 본넷 플랜지(아래 판)
  add(g, cyl(0.079, 0.007, 32), seamMat, 0, 0.0955, 0);     // 판 사이 홈(어두운 띠)
  add(g, cyl(0.083, 0.018, 32), bodyMat, 0, 0.108, 0);      // 윗 커버 판
  const boltN = 6;
  const boltR = 0.0085;
  for (let i = 0; i < boltN; i += 1) {
    const a = (Math.PI * 2 * i) / boltN + Math.PI / 6;
    const bx = Math.cos(a) * 0.060;
    const bz = Math.sin(a) * 0.060;
    add(g, cyl(boltR, 0.013, 6), steel, bx, 0.1235, bz);        // 육각 볼트 머리
    add(g, cyl(boltR * 0.5, 0.005, 8), dark, bx, 0.132, bz);    // 볼트 중심
  }

  // ④ 측상단 힌지 핀 플러그 보스 — 몸통 앞면(+Z) 위쪽 한쪽의 둥근 플러그
  add(g, cyl(0.027, 0.026, 20), bodyMat, 0.030, 0.004, 0.073, Math.PI / 2, 0, 0);
  add(g, cyl(0.010, 0.030, 14), seamMat, 0.030, 0.004, 0.075, Math.PI / 2, 0, 0);

  g.scale.set((Number(spec.w) || CHECK_DEF.w) / CHECK_DEF.w,
    (Number(spec.h) || CHECK_DEF.h) / CHECK_DEF.h,
    (Number(spec.d) || CHECK_DEF.d) / CHECK_DEF.d);
  return g;
}

// ── 스팀트랩 (v145) — 삼양 YAF-14F/S 볼플로트식 실물 형상 ──────────────────────
// 사용자 제안 사진(2026-12-20, 삼양 YAF-14F 플랜지 후렌지타입 15A) 그대로:
//  · 진한 흑철/주철(GCD450) 원통 몸통이 배관 축(X)을 따라 앉고 양 끝은 KS 10K 플랜지
//    (또는 나사·단조 소켓 보스)
//  · 몸통 위에는 둥근 모서리의 **볼트 체결 덮개**(아래 판 + 가스켓 홈 + 윗 뚜껑 + 육각 볼트 6개)
//  · 덮개 뒤쪽(-Z) 위로 **큰 둥근 플로트 챔버**(주물 공 모양)가 목으로 이어져 솟는다
//  · 몸통 앞면(+Z)에 작은 파란 명판
//  · 치수는 전부 플랜지 외경 F = flangeOd(bore) 배수 — 15A~600A 모두 실물 비율 유지.
//  · 양 끝 접합면은 정확히 ±w/2 (플랜지 판 바깥면 / 단조 보스 끝면).
function buildSteamTrap(spec) {
  const g = new THREE.Group();
  const bore = BORES[spec.bore] ? spec.bore : SIZE_REF_BORE;
  const od = boreOd(bore);
  const F = flangeOd(bore);
  const Rf = F / 2;
  const T = flangeTh(bore);
  const w = Math.max(0.05, Number(spec.w) || 0.406);
  const half = w / 2;
  const forged = isForged(spec);
  const bodyMat = fittingMat(spec, 0.55, 0.62);
  const darkMat = MAT(shade(spec.color || '#2b3036', 0.72), 0.62, 0.5);
  const steel = MAT('#9aa3ab', 0.35, 0.85);
  const boltMat = MAT('#3a4048', 0.45, 0.85);
  const gasket = MAT('#20252b', 0.85, 0.15);
  const nameMat = MAT('#1d4f9c', 0.45, 0.35);
  const RX = Math.PI / 2;                    // 원통 축을 X로 눕힌다
  const rb = 0.30 * F;                       // 몸통 반지름 (배관보다 살짝 굵은 주물)

  // ① 양 끝 접합 — KS 10K 플랜지 판(바깥면 = ±half) 또는 나사·단조 소켓 보스
  [-1, 1].forEach((sx) => {
    if (forged) {
      forgedBoss(g, sx, half, rb * 0.82, bodyMat, darkMat);
      return;
    }
    flangeMesh(g, new THREE.Vector3(sx * (half - T / 2), 0, 0), new THREE.Vector3(sx, 0, 0),
      Rf, (od / 2) * 1.03, T, bodyMat, bore);
  });
  // ② 몸통 — 가운데 원통 + 양쪽 가는 목(플랜지 안쪽 면까지) + 목 경계선
  const nL = Math.max(0.012, Math.min(0.34 * F, half - T - rb * 1.1));
  const bEnd = Math.max(rb * 0.9, half - T - nL);
  add(g, cyl(rb, bEnd * 2, 28), bodyMat, 0, 0, 0, 0, 0, RX);
  [-1, 1].forEach((sx) => {
    add(g, cyl(rb * 0.72, nL + 0.006, 24), bodyMat, sx * (bEnd + nL / 2 - 0.003), 0, 0, 0, 0, RX);
    add(g, cyl(rb * 0.76, Math.max(0.004, 0.035 * F), 24), darkMat, sx * (bEnd + Math.min(0.035 * F, nL * 0.5)), 0, 0, 0, 0, RX);
  });

  // ③ 볼트 체결 덮개 — 받침 목 → 아래 판 → 가스켓 홈 → 윗 뚜껑 → 육각 볼트 6개
  const y0 = rb * 0.82;
  const neckH = 0.34 * F;
  add(g, cyl(rb * 0.80, neckH + rb * 0.2, 24), bodyMat, 0, y0 + neckH / 2, 0);
  const yPlate = y0 + neckH;                 // 아래 판 밑면
  const cw = Math.min(bEnd * 1.55, 1.18 * F);   // 덮개 X 길이
  const cd = 1.42 * F;                          // 덮개 Z 폭
  const ct = 0.16 * F;                          // 판 두께
  add(g, box(cw, ct, cd), bodyMat, 0, yPlate + ct / 2, 0);
  add(g, box(cw * 0.90, 0.035 * F, cd * 0.90), gasket, 0, yPlate + ct + 0.012 * F, 0);   // 가스켓 홈
  add(g, box(cw * 0.94, ct * 0.72, cd * 0.94), bodyMat, 0, yPlate + ct + 0.024 * F + ct * 0.36, 0);
  const yLidTop = yPlate + ct + 0.024 * F + ct * 0.72;
  const boltR = 0.060 * F;
  const boltH = 0.16 * F;
  const boltSpots = [
    [-0.38 * cw, -0.36 * cd], [0.38 * cw, -0.36 * cd],
    [-0.38 * cw, 0.36 * cd], [0.38 * cw, 0.36 * cd],
    [0, -0.46 * cd], [0, 0.46 * cd],
  ];
  boltSpots.forEach(([bx, bz]) => {
    add(g, cyl(boltR * 1.45, boltH * 0.30, 18), bodyMat, bx, yLidTop + boltH * 0.15, bz);      // 볼트 자리 보스
    add(g, cyl(boltR * 1.35, boltH * 0.12, 18), steel, bx, yLidTop + boltH * 0.33, bz);      // 와셔
    add(g, cyl(boltR, boltH * 0.72, 6), boltMat, bx, yLidTop + boltH * 0.72, bz);             // 육각 볼트 머리
  });

  // ④ 둥근 플로트 챔버 — 덮개 뒤쪽(-Z) 위로 솟은 큰 주물 공 + 목 + 이음선
  const ballR = 0.66 * F;
  const ballC = new THREE.Vector3(-0.06 * F, rb + 0.55 * F, -1.02 * F);
  const ball = add(g, sphere(ballR, 28), bodyMat, ballC.x, ballC.y, ballC.z);
  ball.scale.set(1.14, 1.04, 1.0);
  add(g, cyl(0.40 * F, 0.72 * F, 24), bodyMat, 0, rb + 0.24 * F, -0.56 * F, RX, 0, 0);      // 몸통 ↔ 챔버 목 (Z축)
  const seam = add(g, torus(ballR * 1.005, 0.022 * F), darkMat, ballC.x, ballC.y, ballC.z);
  seam.scale.set(1.14, 1.04, 1.0);
  add(g, cyl(0.10 * F, 0.08 * F, 12), darkMat, ballC.x, ballC.y + ballR * 1.04 - 0.01 * F, ballC.z);  // 꼭대기 플러그

  // ⑤ 명판 — 몸통 앞면(+Z)의 작은 파란 명판
  add(g, box(0.40 * F, 0.20 * F, 0.02 * F), nameMat, 0.20 * F, 0.02 * F, rb * 0.98);
  add(g, box(0.30 * F, 0.11 * F, 0.012 * F), MAT('#c9d3de', 0.4, 0.45), 0.20 * F, 0.02 * F, rb * 0.98 + 0.011 * F);

  g.userData.steamTrap = {
    bore, w, conn: forged ? 'forged' : 'flange', flangeOd: F, bolts: boltSpots.length,
    chamber: 'ball', nameplate: true, metres: true,
  };
  return g;
}

// ── MOV 밸브 (v145) — 파란 다이어프램 구동기 + 스텐 글로브 밸브 바디 ─────────────
// 보내준 메인 사진(DN40 플랜지형 컨트롤밸브) 그대로:
//  · 아래쪽 은회색 스텐 글로브 밸브 바디 — 둥글게 부푼 보울 + 양쪽 숄더 + KS 10K 플랜지
//  · 상단 볼트 체결 본넷 플랜지(가스켓 홈 + 육각 볼트 6개) + 검은 명판
//  · 파란 U자 요크 프레임 기둥 2개 · 가운데 은색 스템과 육각 커플링
//  · 맨 위 파란 다이어프램 구동기 — 아래 셸 + 테두리 플랜지 + 테두리 볼트·너트 링(10) + 위 돔 셸
//  · movStyle: 'diaphragm'(기본) / 'motor' — 전동 액추에이터 + 옆면 수동 핸드휠 + 상단 표시기
//  · actColor: 구동기 하우징 색(기본 파랑 #1f5fd0 · 적색 #c0392b)
//  · 양 끝 접합면은 정확히 ±w/2 (플랜지 판 바깥면 / 단조 보스 끝면).
function buildMovValve(spec) {
  const g = new THREE.Group();
  const bore = BORES[spec.bore] ? spec.bore : SIZE_REF_BORE;
  const od = boreOd(bore);
  const F = flangeOd(bore);
  const Rf = F / 2;
  const T = flangeTh(bore);
  const w = Math.max(0.05, Number(spec.w) || 0.292);
  const half = w / 2;
  const forged = isForged(spec);
  const style = movStyleOf(spec);
  const actColor = movActColorOf(spec);
  const bodyMat = fittingMat(spec, 0.32, 0.86);
  const steel = MAT('#aab2ba', 0.28, 0.92);
  const dark = MAT('#2c3238', 0.6, 0.5);
  const blue = MAT(actColor, 0.42, 0.42);
  const blueDark = MAT(shade(actColor, 0.72), 0.5, 0.4);
  const gasket = MAT('#20252b', 0.85, 0.15);
  const plateMat = MAT('#22272d', 0.55, 0.45);
  const RX = Math.PI / 2;

  // ① 양 끝 접합 — 플랜지(바깥면 ±half) 또는 나사·단조 소켓 보스
  [-1, 1].forEach((sx) => {
    if (forged) {
      forgedBoss(g, sx, half, 0.30 * F, bodyMat, dark);
      return;
    }
    flangeMesh(g, new THREE.Vector3(sx * (half - T / 2), 0, 0), new THREE.Vector3(sx, 0, 0),
      Rf, (od / 2) * 1.03, T, bodyMat, bore);
  });
  // ② 스텐 글로브 밸브 바디 — 좌우 숄더 + 둥글게 부푼 보울 + 본넷 목
  [-1, 1].forEach((sx) => {
    add(g, cyl(0.295 * F, Math.max(0.02, half - T), 28), bodyMat, sx * ((half - T) / 2), 0, 0, 0, 0, RX);
  });
  const bowl = add(g, sphere(0.46 * F, 28), bodyMat, 0, -0.04 * F, 0);
  bowl.scale.set(1.06, 1.0, 0.95);
  add(g, cyl(0.30 * F, 0.44 * F, 26), bodyMat, 0, 0.28 * F, 0);

  // ③ 본넷 플랜지 쌍 + 가스켓 홈 + 육각 볼트 6개 + 명판
  const yB1 = 0.52 * F;
  const bt = 0.085 * F;
  add(g, cyl(0.46 * F, bt, 30), bodyMat, 0, yB1, 0);
  add(g, cyl(0.47 * F, 0.018 * F, 30), gasket, 0, yB1 + bt * 0.62, 0);
  const yB2 = yB1 + bt + 0.02 * F;
  add(g, cyl(0.45 * F, bt, 30), bodyMat, 0, yB2, 0);
  const yBonTop = yB2 + bt / 2;
  const bn = 6;
  for (let i = 0; i < bn; i += 1) {
    const a = (Math.PI * 2 * i) / bn + Math.PI / 6;
    const bx = Math.cos(a) * 0.36 * F;
    const bz = Math.sin(a) * 0.36 * F;
    add(g, cyl(0.052 * F, 0.16 * F, 6), steel, bx, yB2 + 0.02 * F, bz);
    add(g, cyl(0.062 * F, 0.05 * F, 6), dark, bx, yB2 + bt / 2 + 0.035 * F, bz);
  }
  add(g, box(0.42 * F, 0.15 * F, 0.02 * F), plateMat, 0, yB2, 0.44 * F);
  add(g, box(0.30 * F, 0.045 * F, 0.01 * F), MAT('#b9c2cc', 0.4, 0.6), 0, yB2, 0.452 * F);

  // ④ 요크(U자 프레임) · 스템 · 커플링
  const yokeH = style === 'motor' ? 0.62 * F : 1.12 * F;
  const yAct0 = yBonTop + yokeH;
  const postX = 0.30 * F;
  [-1, 1].forEach((sx) => add(g, box(0.115 * F, yokeH, 0.22 * F), blue, sx * postX, yBonTop + yokeH / 2, 0));
  add(g, box(0.76 * F, 0.12 * F, 0.25 * F), blue, 0, yBonTop + 0.06 * F, 0);
  add(g, box(0.76 * F, 0.10 * F, 0.25 * F), blue, 0, yAct0 - 0.05 * F, 0);
  [-1, 1].forEach((sx) => add(g, box(0.06 * F, yokeH * 0.36, 0.235 * F), blueDark, sx * postX, yBonTop + yokeH * 0.52, 0));
  add(g, cyl(0.052 * F, yokeH + 0.10 * F, 16), steel, 0, yBonTop + yokeH / 2, 0);
  const yCoup = yBonTop + yokeH * 0.52;
  add(g, cyl(0.115 * F, 0.23 * F, 6), steel, 0, yCoup, 0);
  add(g, cyl(0.118 * F, 0.035 * F, 20), dark, 0, yCoup - 0.085 * F, 0);
  add(g, cyl(0.118 * F, 0.035 * F, 20), dark, 0, yCoup + 0.085 * F, 0);
  add(g, cyl(0.085 * F, 0.10 * F, 18), steel, 0, yAct0 - 0.05 * F, 0);

  let rimBolts = 0;
  if (style === 'motor') {
    // ⑤ 전동(모터)형 — 기어박스 + 모터 원통 + 단자함 + 수동 핸드휠 + 상단 표시기
    add(g, box(0.98 * F, 0.42 * F, 0.80 * F), blue, 0, yAct0 + 0.21 * F, 0);
    add(g, box(1.04 * F, 0.06 * F, 0.86 * F), blueDark, 0, yAct0 + 0.45 * F, 0);
    add(g, cyl(0.32 * F, 0.66 * F, 24), blue, 0.82 * F, yAct0 + 0.23 * F, 0, 0, 0, RX);
    [0.56, 0.74, 0.92, 1.08].forEach((x) => add(g, cyl(0.345 * F, 0.035 * F, 24), blueDark, x * F, yAct0 + 0.23 * F, 0, 0, 0, RX));
    add(g, cyl(0.20 * F, 0.08 * F, 18), blueDark, 1.18 * F, yAct0 + 0.23 * F, 0, 0, 0, RX);
    add(g, box(0.34 * F, 0.24 * F, 0.36 * F), blueDark, -0.18 * F, yAct0 + 0.60 * F, 0);
    // 수동 핸드휠 — 기어박스 앞면(+Z)에 축을 Z로 세워 단다(앞에서 보면 동그란 핸드휠이 보인다)
    const hwZ = 0.62 * F;
    const hwY = yAct0 + 0.21 * F;
    add(g, cyl(0.055 * F, 0.26 * F, 12), steel, 0, hwY, 0.50 * F, RX, 0, 0);
    add(g, torus(0.40 * F, 0.048 * F), dark, 0, hwY, hwZ);
    [0, 60, 120].forEach((deg) => add(g, box(0.78 * F, 0.045 * F, 0.035 * F), dark, 0, hwY, hwZ, 0, 0, (deg * Math.PI) / 180));
    add(g, cyl(0.085 * F, 0.09 * F, 16), dark, 0, hwY, hwZ, RX, 0, 0);
    add(g, cyl(0.105 * F, 0.10 * F, 18), steel, -0.18 * F, yAct0 + 0.77 * F, 0);
    add(g, cyl2(0.08 * F, 0.10 * F, 0.07 * F, 18), MAT('#d23b2f', 0.4, 0.25), -0.18 * F, yAct0 + 0.855 * F, 0);
  } else {
    // ⑤ 다이어프램형(기본) — 파란 원형 챔버: 아래 셸 → 테두리 플랜지 + 볼트 링 → 위 돔 셸
    const caseR = 0.97 * F;
    add(g, cyl(caseR, 0.20 * F, 36), blue, 0, yAct0 + 0.10 * F, 0);
    add(g, cyl2(caseR * 0.80, caseR * 1.0, 0.12 * F, 36), blue, 0, yAct0 + 0.26 * F, 0);
    const rimY = yAct0 + 0.22 * F;
    add(g, cyl(1.035 * F, 0.065 * F, 40), blue, 0, rimY, 0);
    add(g, cyl(1.045 * F, 0.022 * F, 40), gasket, 0, rimY + 0.045 * F, 0);
    add(g, cyl(1.035 * F, 0.065 * F, 40), blue, 0, rimY + 0.088 * F, 0);
    rimBolts = 10;
    for (let i = 0; i < rimBolts; i += 1) {
      const a = (Math.PI * 2 * i) / rimBolts + Math.PI / 10;
      const bx = Math.cos(a) * 0.90 * F;
      const bz = Math.sin(a) * 0.90 * F;
      add(g, cyl(0.060 * F, 0.24 * F, 6), steel, bx, rimY + 0.05 * F, bz);
      add(g, cyl(0.076 * F, 0.045 * F, 6), dark, bx, rimY + 0.175 * F, bz);
      add(g, cyl(0.070 * F, 0.035 * F, 12), steel, bx, rimY - 0.075 * F, bz);
    }
    add(g, cyl(caseR, 0.10 * F, 36), blue, 0, rimY + 0.17 * F, 0);
    add(g, cyl2(caseR * 0.82, caseR, 0.24 * F, 36), blue, 0, rimY + 0.34 * F, 0);
    const dome = add(g, sphere(caseR * 0.82, 32), blue, 0, rimY + 0.46 * F, 0);
    dome.scale.set(1, 0.50, 1);
    add(g, cyl(0.12 * F, 0.07 * F, 16), blueDark, 0, rimY + 0.46 * F + caseR * 0.82 * 0.50, 0);
  }

  g.userData.mov = {
    bore, w, conn: forged ? 'forged' : 'flange', movStyle: style, actColor,
    yoke: true, bonnetBolts: bn, rimBolts, metres: true,
  };
  return g;
}

// ── 안전·감압밸브 (하부 입구 → 둥근 보울 + 측면 토출 → 본넷 → 스프링 커버 → 캡) ──
// 사용자 제보(2026-12-01 `32739`): "바닥에 얇은 플랜지 원판 3개가 겹쳐 뜬 것처럼 보인다".
// 실물 사진 그대로 다시 그린다 — 치수는 store.js safetyDims() 한 곳에서 정하고
// 3D(builders)·포트(equipConnectFaces)·Fusion 내보내기가 **같은 값**을 쓴다.
//  · 아래 입구 플랜지(KS 10K) → 짧은 목 → 둥근 주물 몸통(보울)
//  · 보울 옆면 토출 플랜지(KS 10K) — 그 바깥면이 토출 접합면(+xOut)
//  · 보울 위 본넷 플랜지 쌍(볼트 머리 6개) → 원통 스프링 커버 → 둥근 캡 + 테스트 레버
function buildSafetyValve(spec) {
  const g = new THREE.Group();
  const S = safetyDims(spec);
  const { bore, od, T, Rf, Rb, yBot, neckTop, yb, bowlTop, bonnetT, bonnetTop, capH, yCap, springR, xOut } = S;
  const bodyMat = fittingMat(spec, 0.42, 0.58);
  const bonnetMat = fittingShadeMat(spec, 0.93, 0.46, 0.56);
  const steel = MAT('#9aa3ab', 0.35, 0.82);
  const dark = MAT('#2c3238', 0.65, 0.5);
  const Y = new THREE.Vector3(0, 1, 0);
  const X = new THREE.Vector3(1, 0, 0);
  const boreR = Math.min(Rf * 0.8, (od / 2) * 1.03);

  // ① 입구 플랜지 — 판의 **바깥면이 접합면(−H/2)** 에 딱 닿는다.
  const face = facePaintMat(spec, bodyMat, steel);   // 도장한 안전밸브는 플랜지도 몸통과 같은 색(v131)
  flangeMesh(g, new THREE.Vector3(0, yBot + T / 2, 0), Y, Rf, boreR, T, face, bore);
  // ② 입구 목 — 플랜지 위에서 보울 아래까지 (배관 외경보다 살짝 굵은 주물 목)
  const neckH = Math.max(0.012, neckTop - (yBot + T));
  add(g, cyl(od * 0.62, neckH, 20), bodyMat, 0, yBot + T + neckH / 2, 0);

  // ③ 보울 — 둥근 주물 몸통. 세로로 살짝 눌러 접시형으로 만들고,
  //    위·아래에 살집(숄더)을 더해 주물 밸브 몸통처럼 보이게 한다.
  const bowl = add(g, sphere(Rb, 26), bodyMat, 0, yb, 0);
  bowl.scale.set(1, 0.86, 1);
  add(g, cyl(Rb * 0.74, Rb * 0.56, 24), bodyMat, 0, yb - Rb * 0.58, 0);
  add(g, cyl(Rb * 0.80, Rb * 0.42, 24), bodyMat, 0, yb + Rb * 0.60, 0);

  // ④ 측면 토출 — 보울 옆에서 나오는 짧은 목 + KS 10K 플랜지 (바깥면 = 토출 접합면)
  const outR = Rf * 0.90;
  const outLen = Math.max(0.018, xOut - T - Rb * 0.30);
  add(g, cyl(od * 0.56, outLen, 18), bodyMat, Rb * 0.30 + outLen / 2, yb, 0, 0, 0, Math.PI / 2);
  flangeMesh(g, new THREE.Vector3(xOut - T / 2, yb, 0), X, outR, boreR, T, face, bore);

  // ⑤ 본넷 플랜지 쌍 — 보울 위에 얹히는 두 판 + 둘레 볼트 머리 6개
  const bonR = Math.min(Rf * 0.92, Rb * 1.02);
  const yBon = bowlTop + bonnetT / 2;
  flangeMesh(g, new THREE.Vector3(0, yBon, 0), Y, bonR, boreR * 0.92, bonnetT, face);
  flangeMesh(g, new THREE.Vector3(0, yBon + bonnetT + 0.008, 0), Y, bonR, boreR * 0.92, bonnetT, face);
  const boltR = Math.max(0.005, bonR * 0.055);
  for (let i = 0; i < 6; i += 1) {
    const a = (Math.PI * 2 * i) / 6 + Math.PI / 12;
    add(g, cyl(boltR, bonnetT * 1.6 + 0.014, 6), dark,
      Math.cos(a) * bonR * 0.80, yBon + bonnetT / 2, Math.sin(a) * bonR * 0.80);
  }

  // ⑥ 원통 스프링 커버 — 보울 위에서 캡 밑까지 올라가는 보닛
  const springH = Math.max(0.05, yCap - bonnetTop);
  add(g, cyl2(springR * 0.94, springR, Math.min(0.03, springH * 0.25), 22), bonnetMat,
    0, bonnetTop + Math.min(0.03, springH * 0.25) / 2, 0);
  add(g, cyl(springR, springH, 22), bonnetMat, 0, bonnetTop + springH / 2, 0);
  add(g, cyl(springR * 1.06, Math.max(0.006, springH * 0.05), 22), steel, 0, yCap - 0.004, 0);

  // ⑦ 상단 캡 · 조정 나사 · 테스트 레버
  add(g, cyl2(springR * 0.92, springR * 1.02, capH * 0.62, 22), bonnetMat, 0, yCap + capH * 0.31, 0);
  add(g, cyl(springR * 0.42, Math.max(0.008, capH * 0.16), 18), dark, 0, yCap + capH * 0.70, 0);
  add(g, cyl(springR * 0.16, Math.max(0.01, capH * 0.20), 10), steel, 0, yCap + capH * 0.86, 0);
  // 테스트 레버 — 캡 옆에서 비스듬히 내려오는 쇠막대 (실물 캡 옆 레버)
  const lv = addTube(g, [springR * 0.55, yCap + capH * 0.22, 0], [springR * 1.55, yCap - capH * 0.55, 0],
    Math.max(0.0035, springR * 0.075), steel, 8);
  if (lv) lv.castShadow = true;
  add(g, box(Math.max(0.016, springR * 0.30), Math.max(0.008, springR * 0.10), Math.max(0.01, springR * 0.16)),
    dark, springR * 1.55, yCap - capH * 0.55, 0);
  return g;
}

// ── 플렉시블 조인트 (신축이음관) — 기본형 ─────────────────────────────────────
// v97 사용자 요청(`🌀 플렉시블 조인트 개편`, 2026-12-03): 실물 기본형에는 **타이로드 4개·너트가
// 없다.** 양단 KS 10K 플랜지 + 짧은 목/칼라 + 가운데 금속 벨로우즈(주름 링 + 원통 몸통)만 그린다.
//  · 면간거리 w = flexibleLen(bore) 표준값(15A~32A 200 · 40A~100A 230 · 125A~150A 280 ·
//    200A~300A 300 · 350A~450A 350 · 500A~600A 400mm) — 판 **바깥면**이 정확히 ±w/2에 앉는다.
//  · 판 외경·두께 = flangeOd(bore)·flangeTh(bore) — 게이트밸브·단독 플랜지·배관 끝 판과 1:1이라
//    이어 그리면 단차·틈이 없다(예전에는 g.scale(w/0.304, h/0.34, d/0.34)의 두 배율 차이로 판이
//    타원이 되고 외경도 표에서 벗어났다).
//  · 단위는 처음부터 m — 이 빌더는 g.scale을 쓰지 않는다.
function buildBellows(spec) {
  const g = new THREE.Group();
  const bore = BORES[spec.bore] ? spec.bore : SIZE_REF_BORE;
  const od = boreOd(bore);
  const w = Math.max(0.08, Number(spec.w) || flexibleLen(bore));
  const half = w / 2;
  const T = Math.min(flangeTh(bore), half * 0.35);        // KS 10K 판 두께
  const R = flangeOd(bore) / 2;                           // KS 10K 판 외경 반지름
  const bodyMat = fittingMat(spec, 0.30, 0.88);
  const steel = MAT('#8f979f', 0.40, 0.85);
  const neckLen = Math.min(0.045, Math.max(0.018, od * 0.30));
  const bodyLen = Math.max(0.02, w - 2 * T - 2 * neckLen);
  const convR = Math.min(od * 0.62, R * 0.94);            // 주름 바깥 반지름 — 판 안쪽
  const tr = Math.max(0.0022, Math.min(od * 0.105, Math.max(0.0022, (convR - od / 2) * 0.95)));

  // 가운데 몸통 — 골 원통 + 주름 링(토러스). 관경·길이에 맞춰 주름 수를 정한다.
  add(g, cyl(convR - tr * 1.05, bodyLen, 26), bodyMat, 0, 0, 0, 0, 0, Math.PI / 2);
  const nRings = Math.max(5, Math.min(10, Math.round(bodyLen / Math.max(od * 0.42, 0.006))));
  const step = bodyLen / nRings;
  for (let i = 0; i < nRings; i += 1) {
    const x = -bodyLen / 2 + step * (i + 0.5);
    add(g, torus(convR - tr, tr), bodyMat, x, 0, 0, 0, Math.PI / 2, 0);
  }

  // 양단 — 짧은 목/칼라 + KS 10K 판(또는 단조 소켓 보스). 판 바깥면 = ±w/2.
  const forged = isForged(spec);
  [-1, 1].forEach((sx) => {
    add(g, cyl(convR * 0.99, neckLen, 24), bodyMat, sx * (half - T - neckLen / 2), 0, 0, 0, 0, Math.PI / 2);
    if (forged) {
      socketBoss(g, [sx * half, 0, 0], [sx, 0, 0], Math.max(od * 0.62, convR * 0.86), bodyMat, steel);
      return;
    }
    flangeMesh(g, new THREE.Vector3(sx * (half - T / 2), 0, 0), new THREE.Vector3(sx, 0, 0),
      R, (od / 2) * 1.03, T, facePaintMat(spec, bodyMat, steel), bore);
  });

  // 📐 v138 — CAD 보기 모드: 양쪽 플랜지를 연결하는 타이로드 2~4개 + 양끝 너트.
  //  · 판 바깥 둘레(R + 막대 반지름)를 지나 플랜지 면 밖으로 살짝 튀어나오게 뻗는다 — 판 안쪽
  //    볼트 링과 겹치지 않는다.
  //  · 관경 100A 이상은 4개, 그 아래(50A·65A·80A)는 2개.
  //  · 단조형(소켓 보스)에는 달지 않는다 — 실물 단조형은 타이로드 없이 잇는다.
  let tieRodN = 0;
  if (cadDetailOn && !forged) {
    tieRodN = flangeOd(bore) >= 0.20 ? 4 : 2;
    const rodR = Math.max(0.0035, od * 0.045);
    const pcdRod = R + rodR * 1.6;
    const nutR = rodR * 1.9;
    const nutH = Math.max(0.006, rodR * 2.2);
    const rodMat = MAT('#8f979f', 0.4, 0.85);
    const nutMat = MAT('#343b43', 0.45, 0.85);
    for (let i = 0; i < tieRodN; i += 1) {
      const a = (Math.PI * 2 * i) / tieRodN + Math.PI / 4;
      const ry = Math.cos(a) * pcdRod;
      const rz = Math.sin(a) * pcdRod;
      // 막대 — 양 틀랜지 바깥면보다 nutH 만큼 더 튀어나온다
      add(g, cyl(rodR, w + nutH * 2, 8), rodMat, 0, ry, rz, 0, 0, Math.PI / 2);
      [-1, 1].forEach((sx) => {
        add(g, cyl(nutR, nutH, 6), nutMat, sx * (half + nutH / 2), ry, rz, 0, 0, Math.PI / 2);
      });
    }
  }

  g.userData.bellows = {
    bore, w: round4(w), flexLen: flexibleLen(bore), flangeOd: flangeOd(bore), flangeTh: T,
    rings: nRings, tieRods: tieRodN, metres: true,
  };
  return g;
}

function round4(v) {
  return Math.round(Number(v) * 1e4) / 1e4;
}

// ── 90° 엘보 피팅 ────────────────────────────────────────
// 꼭짓점(0,0,0)에서 두 다리가 +X·+Y로 나가는 모습으로 그리고, 배치할 때
// inDir/outDir 회전을 걸어 어느 평면에서 꺾여도 두 입구가 배관과 일직선이 되게 한다.
// 곡관은 꼭짓점 안쪽을 도는 원호(중심 (R,R)) — 예전처럼 바깥으로 불룩한 고리(배관을 뚫는) 모양이 아니다.
function buildElbow(spec) {
  const g = new THREE.Group();
  const bend0 = elbowBendOf(spec);
  if (Math.abs(bend0 - 90) > 0.05) return buildElbowAny(spec);   // 임의 각도(v114)
  const dims = elbowDims('elbow', spec.bore || spec.bore1);
  const { r, R, Ls } = dims;
  const bodyMat = fittingMat(spec, 0.4, 0.8);
  const beadMat = fittingShadeMat(spec, 0.82, 0.5, 0.7);

  const arc = new THREE.Mesh(
    G(`elbowarc|${R.toFixed(4)}|${r.toFixed(4)}|${PIPE_SEG}`, () => new THREE.TorusGeometry(R, r, PIPE_SEG, 30, Math.PI / 2)), bodyMat);
  arc.rotation.z = Math.PI;          // 0~90° 호를 돌려 (R,R) 중심의 안쪽 곡관으로
  arc.position.set(R, R, 0);
  arc.castShadow = true;
  arc.receiveShadow = true;
  g.add(arc);

  // 양단 직관 스텁 — 접합면까지 (배관은 이 면에서 끝난다)
  addTube(g, [R, 0, 0], [R + Ls, 0, 0], r, bodyMat, PIPE_SEG);
  addTube(g, [0, R, 0], [0, R + Ls, 0], r, bodyMat, PIPE_SEG);

  // 접합면 — 용접 부위에는 아무 링·비드를 두르지 않는다(사용자: "용접표시 다 없어도 돼").
  //  · 단조형만 소켓 보스를 그린다 — 그것이 소켓웰드·나사 이음의 모습이다.
  if (isForged(spec)) {
    socketBoss(g, [R + Ls, 0, 0], [1, 0, 0], r, bodyMat, beadMat);
    socketBoss(g, [0, R + Ls, 0], [0, 1, 0], r, bodyMat, beadMat);
  } else {
    // 용접형 — 두 다리 끝면 바로 안쪽의 얇은 경계선 (v113). 이웃 티·배관과 붙어도 구분된다.
    weldSeam(g, [R + Ls, 0, 0], [1, 0, 0], r);
    weldSeam(g, [0, R + Ls, 0], [0, 1, 0], r);
  }

  return g;
}

// ── 단조 티 포트 칼라 — 접합면 안쪽에만 앉는 두꺼운 소켓 림 (v99) ──────────────
// 2026-12-06 사용자 캡처: 15A 단조 티가 십자(+) 모양으로 보이고, 회전하면 니쁠을 깊게
// 파고들었다. 원인은 socketBoss가 접합면 바깥으로 39mm, 안쪽으로 65mm까지 뻗어 소구경 티
// (L 50.8mm)의 중심을 넘어 반대편 다리처럼 튀어나온 것이다.
//  · pos = 접합면 중심, axis = 배관이 나가는 바깥 방향, faceLen = 중심~그 끝 거리
//  · 칼라는 [pos - Lc, pos] 안에만 그린다 → 바깥 돌출 0mm, 인접 니쁠·배관 침범 없음.
//  · 지름은 관경(r)에 비례 — 15A는 14mm, 100A는 30mm 길이의 두꺼운 소켓 림.
function forgedPortCollar(parent, pos, axis, faceLen, r, bodyMat, rimMat) {
  const ax = new THREE.Vector3(axis[0], axis[1], axis[2]);
  if (ax.lengthSq() < 1e-9) ax.set(1, 0, 0);
  ax.normalize();
  const base = new THREE.Vector3(pos[0], pos[1], pos[2]);
  const qY = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), ax);
  const put = (mesh, t) => {
    mesh.position.copy(base).addScaledVector(ax, t);
    mesh.quaternion.copy(qY);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    parent.add(mesh);
    return mesh;
  };
  const Lc = Math.max(0.004, Math.min(faceLen * 0.42, r * 2.4, 0.030));
  // ① 두꺼운 소켓 칼라 — 바깥면이 정확히 접합면(pos)에 앉는다(돌출 0)
  put(new THREE.Mesh(cyl(r * 1.20, Lc, 24), bodyMat), -Lc / 2);
  // ② 접합면 바로 안쪽의 살짝 더 두꺼운 소켓 입구(모따기 느낌)
  const lip = Math.max(0.0025, Lc * 0.20);
  put(new THREE.Mesh(cyl(r * 1.26, lip, 24), bodyMat), -lip / 2);
  // ③ 칼라 안쪽 경계 홈 — 단조 몸통과 칼라가 만나는 자리
  const seam = Math.max(0.002, Lc * 0.18);
  put(new THREE.Mesh(cyl(r * 1.08, seam, 20), rimMat), -Lc + seam / 2 + Math.max(0.0006, Lc * 0.04));
  return Lc;
}

// ── 티 분기관 (주배관 1차 관경 + 분기 2차 관경) ──────────
// spec.bore1(주배관) · spec.bore2(분기)의 실제 외경으로 주배관·분기 노즐 지름을 그린다.
function buildTee(spec) {
  const g = new THREE.Group();
  const forged = isForged(spec);
  // 단조 티는 ASME B16.11 단조/흑철 톤 — 사용자가 고른 어두운 색은 그대로 살린다.
  const bodyMat = forged ? forgedBodyMat(spec) : fittingMat(spec, 0.4, 0.8);
  const beadMat = fittingShadeMat(spec, 0.82, 0.5, 0.7);
  const darkMat = MAT('#20252b', 0.68, 0.42);
  const b1 = spec.bore1 || '100A';
  const b2 = spec.bore2 || b1;
  const r1 = boreOd(b1) / 2;
  const r2 = boreOd(b2) / 2;
  // KS B 1522 / ASME B16.9 — 중심~끝 C에서 본관 전체 길이 2C, 분기 길이는 M(이경 티).
  const dims = teeDims(b1, b2);
  const L = dims.L;             // 주배관 길이 = 2C
  const branchH = dims.M;       // 분기 길이 = M (동경 티는 C)
  // s는 면간폭 w를 본관 길이 L로 나눈 값 — 직진 양 끝면이 정확히 ±w/2에 앉는다.
  const s = Math.max(0.05, spec.w) / L;

  // 분기 방향 — 본관(로컬 X) 축 둘레로 위·아래·앞·뒤 (기본 위)
  const B = teeBranch(spec);
  const end = [B[0] * branchH, B[1] * branchH, B[2] * branchH];

  add(g, cyl(r1, L, 28), bodyMat, 0, 0, 0, 0, 0, Math.PI / 2); // 주배관 (1차)
  // 분기 목 — 단조는 주물 크라운이 살짝 불룩하고, 용접형은 기존 그대로
  //  · v113 — 크라운 구가 본관 끝면(±L/2) 밖으로 삐져나오면, 바로 맞붙은 배관·부속 표면과
  //    스치며 지글지글 깨졌다(2026-12-10 `34165`의 티·배관 맞댐 자리). 본관 축으로는 끝면 안에
  //    들어가도록만 눌러 두고, 위·앞·뒤 불룩함은 그대로 둔다.
  const crownR = forged ? Math.max(r1, r2) * 1.06 : r1 * 1.1;
  const crown = add(g, sphere(crownR, 20), bodyMat, 0, 0, 0);
  crown.scale.x = Math.min(1, (L / 2 - 0.0015) / crownR);
  addTube(g, [0, 0, 0], end, r2, bodyMat, PIPE_SEG);   // 분기관 (2차) — 이경이면 실제 외경으로
  if (forged) {
    // 단조형(ASME B16.11) — **주배관 양끝(-L/2·+L/2)과 분기 끝(end) 3방향에만** 관경에 비례한
    // 두꺼운 소켓 칼라. 4번째 다리·십자 모양은 없다(칼라는 모두 접합면 안쪽에 앉는다).
    forgedPortCollar(g, [-L / 2, 0, 0], [-1, 0, 0], L / 2, r1, bodyMat, darkMat);
    forgedPortCollar(g, [L / 2, 0, 0], [1, 0, 0], L / 2, r1, bodyMat, darkMat);
    forgedPortCollar(g, end, B, branchH, r2, bodyMat, darkMat);
  } else {
    // 분기 플랜지 — **사용자가 '플랜지'를 직접 고른 경우에만** 분기 축에 수직인 얇은 원판.
    // 기본(선택안함 = 일반 용접)은 매끈한 맞대기 끝단이라 판이 없다 (v98 — 사용자 "티는 왜 플렌지가 붙어있어?").
    if (spec.conn === 'flange') {
      addTube(g, [end[0] - B[0] * 0.022, end[1] - B[1] * 0.022, end[2] - B[2] * 0.022],
        [end[0], end[1], end[2]], r2 * 1.4, bodyMat, 24);
    }
    // (용접 비드·보강 링은 v68에서 모두 제거 — 사용자: "용접표시 다 없어도 돼")
    // v113 — 다만 세 끝면 바로 안쪽에는 얇은 어두운 경계선을 둘러, 티+티·티+레듀샤가 맞붙어도 구분된다.
    weldSeam(g, [-L / 2, 0, 0], [-1, 0, 0], r1);
    weldSeam(g, [L / 2, 0, 0], [1, 0, 0], r1);
    weldSeam(g, end, B, r2);
  }

  g.scale.set(s, s, s);
  return g;
}

// ── 레듀샤 (이경관 · 1차 관경 → 2차 관경 원뿔) ───────────
// 100A→50A처럼 양단 지름이 실제로 다르게 그려진다. 1차는 −X, 2차는 +X.
function buildReducer(spec) {
  const g = new THREE.Group();
  const bodyMat = fittingMat(spec, 0.4, 0.8);
  const steel = MAT('#9aa3ab', 0.35, 0.85);
  const beadMat = fittingShadeMat(spec, 0.82, 0.5, 0.7);
  const b1 = spec.bore1 || '100A';
  const b2 = spec.bore2 || '50A';
  const r1 = boreOd(b1) / 2;
  const r2 = boreOd(b2) / 2;
  // KS B 1522 / ASME B16.9 — 큰 관경 기준 전체 길이 H가 곧 곰 혼 길이.
  const L = reducerDims(b1, b2).H;
  // 면간거리 w가 곰 혼의 길이 그대로 — 양 끝면이 ±w/2에 0mm로 앉아야
  // 플랜지·노즐 위에 바로 이어 놓았을 때 뜨지 않는다(2026-11-25 `31595`).
  const s = Math.max(0.05, spec.w) / L;

  // 매끈한 테이퍼 곰 혼 — 양떼의 링·용접 칼라는 그리지 않는다(2026-11-25 "레듀샤 양쪽에 링같은건 뭐야").
  add(g, cyl2(r1, r2, L, 28), bodyMat, 0, 0, 0, 0, 0, Math.PI / 2);
  if (isForged(spec)) {
    // 단조형 — 소켓웰드·나사식은 양 끝에 육각 소켓 부스가 있어야 한다(플랜지 판 없음).
    socketBoss(g, [-L / 2, 0, 0], [-1, 0, 0], r1, bodyMat, beadMat, { collar: 1.24, hex: 1.34, neck: 1.06 });
    socketBoss(g, [L / 2, 0, 0], [1, 0, 0], r2, bodyMat, beadMat, { collar: 1.3, hex: 1.42, neck: 1.08 });
  } else {
    // 용접형 — 곰 혼 양 끝면 바로 안쪽의 얇은 경계선 (v113)
    weldSeam(g, [-L / 2, 0, 0], [-1, 0, 0], r1);
    weldSeam(g, [L / 2, 0, 0], [1, 0, 0], r2);
  }

  // 곰 혼 끝면이 그대로 접합면이다 — 따로 칼라·링을 더하지 않는다.
  g.scale.set(s, s, s);
  return g;
}

// ── 니쁠 (장니플) — 매끈한 원통 몸통 + 양 끝 수나사 (v96) ───────────────────
// 사용자 제보 `32761`·`32763` + 사진 `32765`(엠케이 스텐 장니플 15A):
//  · 중앙 육각 너트를 **없애고** 배관처럼 매끈한 원통 몸통에 나사산만 롤링한 장니플 형상.
//  · 길이는 관경과 무관하게 **100mm 고정**(접합면 ±0.05m) · 굵기만 관경 외경을 따른다.
//    (예전엔 15A에서 길이가 28mm까지 줄어 소켓 노즐 위에서 손가락으로 잡기 어려웠다)
//  · `spec.nippleThread` — 'both'(양나사·기본)는 양 끝에 수나사, 'one'(편나사)은 한쪽만
//    수나사이고 반대쪽은 용접용 민자 끝단(베벨)이다.
function buildNipple(spec) {
  // v147 — 외벽에 수직으로 용접해 내미는 니쁠(mount === 'side')은 별도 형상(수나사·용접 비드·열영향부)
  if (spec && spec.mount === 'side') return buildWallNipple(spec);
  const g = new THREE.Group();
  const bodyMat = fittingMat(spec, 0.38, 0.84);
  const threadMat = fittingShadeMat(spec, 0.86, 0.55, 0.7);
  const edgeMat = MAT('#8b949c', 0.5, 0.7);

  const L = NIPPLE_LEN;                                    // 장니플 100mm
  const od = Math.max(0.012, Number(spec.h) || nippleOd(spec.bore || '100A'));
  const r = od / 2;                                        // 배관 외경 반지름
  const thread = nippleThreadOf(spec);
  const thL = Math.min(0.030, L * 0.30);                   // 나사산 길이 30mm

  // ① 몸통 — 매끈한 원통. 중앙 육각 너트 없음.
  add(g, cyl(r * 0.97, L, PIPE_SEG), bodyMat, 0, 0, 0, 0, 0, Math.PI / 2);

  // ② 수나사 끝 — 나사산 골(얇은 링)을 4.5mm 간격으로 롤링해 그린다.
  const ends = thread === 'one' ? [1] : [-1, 1];
  ends.forEach((sx) => {
    add(g, cyl(r * 1.02, thL, 22), bodyMat, sx * (L / 2 - thL / 2), 0, 0, 0, 0, Math.PI / 2);
    const n = Math.max(5, Math.round(thL / 0.0045));
    for (let i = 0; i < n; i += 1) {
      const x = sx * (L / 2 - 0.003 - i * (thL - 0.006) / Math.max(1, n - 1));
      add(g, cyl(r * 1.07, 0.0026, 22), threadMat, x, 0, 0, 0, 0, Math.PI / 2);
    }
    // 끝단 면취 — 나사 끝이 배관처럼 살짝 깎인 모양
    add(g, cyl2(r * 1.0, r * 0.86, 0.004, 22), edgeMat, sx * (L / 2 - 0.002), 0, 0, 0, 0, Math.PI / 2);
  });

  // ③ 한쪽 나사산(편나사)의 반대쪽은 용접용 민자 끝단 — 베벨(경사)과 깔끔한 끝면
  if (thread === 'one') {
    add(g, cyl2(r * 0.97, r * 0.99, 0.006, 26), bodyMat, -(L / 2 - 0.003), 0, 0, 0, 0, Math.PI / 2);
    add(g, cyl2(r * 0.99, r * 0.80, 0.004, 26), edgeMat, -(L / 2 - 0.002), 0, 0, 0, 0, Math.PI / 2);
  }

  g.userData.nipple = { len: L, od: +od.toFixed(4), thread, hex: false };   // 검증용
  return g;
}

// ── 외벽 부착 부속 공통 도우미 (v147) ─────────────────────────────────────────
// 로컬 규약은 계기와 같다: 원점 = 배관 외벽 접합점 · 로컬 +Z = 배관 바깥 법선.
const ringGeo = (rIn, rOut, seg = 36) => G(`ring|${rIn.toFixed(4)}|${rOut.toFixed(4)}|${seg}`,
  () => new THREE.RingGeometry(rIn, rOut, seg));
const openCyl = (r, h, seg = 28) => G(`ocyl|${r.toFixed(4)}|${h.toFixed(4)}|${seg}`,
  () => new THREE.CylinderGeometry(r, r, h, seg, 1, true));
let WALL_BORE_MAT = null;
function wallBoreMat() {
  if (!WALL_BORE_MAT) {
    // 안쪽에서 보는 면까지 그려야 어두운 나사 구멍이 뚫려 보인다(DoubleSide)
    WALL_BORE_MAT = new THREE.MeshStandardMaterial({ color: '#141a20', roughness: 0.9, metalness: 0.25, side: THREE.DoubleSide });
  }
  return WALL_BORE_MAT;
}
// 바닥이 배관 외벽 곡면 속으로 파고드는 깊이(m) — 관 반지름 r의 모서리가 곡면에 닿는 처짐(sagitta) + 여유
function wallPen(r, spec) {
  const R = Math.max(0.02, Number(spec && spec.wallR) || Math.max(r * 3.2, 0.06));
  const sag = (r * r) / (2 * R);
  return Math.max(0.004, Math.min(0.03, sag + Math.max(0.003, r * 0.12)));
}
// 접합부 둘레 용접 비드를 배관 원통 곡면을 따라 앉히는 폐곡선 튜브 지오메트리.
//  · 로컬 XY 평면의 반지름 rad 원 위에서, 배관 축에 수직인 방향 성분(u)만큼 원통이 내려앉는
//    처짐(sagitta = R − √(R²−u²))을 z에 반영한다 — 토러스 고리를 그대로 쓰면 배관 축 방향
//    (±X)에서 파묻히고 옆(±Z)에서 떠서 반원 호 조각처럼 보였다.
//  · wallAxis = 배관 축 방향을 로컬 XY에 적은 [ax, ay] — 배관이 어느 축으로 누워 있어도 같은 곡면.
function weldRingGeo(rad, tube, lift, R, ax, ay) {
  const key = `wring|${rad.toFixed(4)}|${tube.toFixed(4)}|${lift.toFixed(3)}|${R.toFixed(4)}|${ax.toFixed(2)}|${ay.toFixed(2)}`;
  return G(key, () => {
    const qx = -ay, qy = ax;         // 배관 축에 수직(원통 곡면이 가장 깊게 내려앉는) 방향
    const pts = [];
    const N = 40;
    for (let i = 0; i < N; i += 1) {
      const a = (i / N) * Math.PI * 2;
      const lx = Math.cos(a) * rad, ly = Math.sin(a) * rad;
      const u = lx * qx + ly * qy;
      const d = Math.min(Math.abs(u), R * 0.97);
      const sag = R - Math.sqrt(Math.max(0, R * R - d * d));
      pts.push(new THREE.Vector3(lx, ly, -sag + tube * lift));
    }
    const curve = new THREE.CatmullRomCurve3(pts, true, 'centripetal');
    return new THREE.TubeGeometry(curve, 56, tube, 8, true);
  });
}

// 접합부 둘레 용접 비드 — 다단 링 3겹(안쪽 높고 두꺼움 → 바깥 토(toe) 낮고 얇음) + 열영향부(HAZ) 링 2겹.
function wallWeldBead(g, spec, r, opt) {
  const o = opt || {};
  const R = Math.max(0.02, Number(spec && spec.wallR) || Math.max(r * 3.2, 0.06));
  const wa = Array.isArray(spec && spec.wallAxis) ? spec.wallAxis : [1, 0];
  const wx = Number(wa[0]) || 1, wy = Number(wa[1]) || 0;
  const wl = Math.hypot(wx, wy) || 1;
  const ax = wx / wl, ay = wy / wl;
  const beadMat = o.beadMat || (isPaintedFitting(spec) ? fittingShadeMat(spec, 0.72, 0.5, 0.78) : MAT('#868d94', 0.46, 0.8));
  // 낮게 옆으로 퍼지는 필렛 모양 — 안쪽이 높고 두꺼움 → 바깥 토(toe)으로 낮고 얇게, 서로 겹쳐 이음매가 안 보이게
  const rings = [
    { rad: r * 1.075, tube: Math.max(0.0014, r * 0.105), lift: 0.5 },
    { rad: r * 1.175, tube: Math.max(0.0011, r * 0.085), lift: 0.34 },
    { rad: r * 1.285, tube: Math.max(0.0008, r * 0.055), lift: 0.2 },
  ];
  rings.forEach((b, i) => {
    const m = add(g, weldRingGeo(b.rad, b.tube, b.lift, R, ax, ay), beadMat, 0, 0, 0);
    m.userData.weldBead = { ring: i + 1, rad: round4(b.rad), tube: round4(b.tube) };
  });
  // 열영향부(HAZ) — 배관 곡면을 따라 얇게 번진 금갈색·청회색 템퍼 띠
  const h1 = add(g, weldRingGeo(r * 1.47, Math.max(0.0014, r * 0.048), -0.28, R, ax, ay), MAT('#645a49', 0.62, 0.62), 0, 0, 0);
  h1.userData.heatZone = { ring: 1, rad: round4(r * 1.47) };
  const h2 = add(g, weldRingGeo(r * 1.63, Math.max(0.0010, r * 0.028), -0.32, R, ax, ay), MAT('#48546a', 0.52, 0.72), 0, 0, 0);
  h2.userData.heatZone = { ring: 2, rad: round4(r * 1.63) };
  g.userData.weld = { beads: rings.length, haz: 2, wallR: round4(R), wallAxis: [round4(ax), round4(ay)], pen: round4(wallPen(r, spec)) };
}

// ── 외벽 용접 니쁠 (mount === 'side', v147) ──────────────────────────────────
// 사용자 사진 `34831`: 굵은 배관 외벽에 수직으로 용접한 바깥 수나사 니쁠 + 두툼한 용접 비드.
function buildWallNipple(spec) {
  const g = new THREE.Group();
  const bore = spec.bore || '50A';
  const od = Math.max(0.012, Number(spec.h) || nippleOd(bore));
  const L = Math.max(0.02, Number(spec.w) || wallNippleLen(bore));
  const r = od / 2;
  const pen = wallPen(r, spec);
  const bodyMat = fittingMat(spec, 0.38, 0.84);
  const edgeMat = MAT('#8b949c', 0.5, 0.7);
  const threadMat = isPaintedFitting(spec) ? fittingShadeMat(spec, 0.86, 0.55, 0.7) : MAT('#d3d9df', 0.26, 0.93);
  const dark = wallBoreMat();

  // ① 몸통 — 용접 자리에서 나사 시작점까지 매끈한 강관
  const thL = Math.min(L * 0.62, Math.max(0.022, od * 0.95));
  const plainL = Math.max(0.006, L - thL);
  add(g, cyl(r * 0.985, plainL + pen, 30), bodyMat, 0, 0, (plainL - pen) / 2, Math.PI / 2, 0, 0);
  // ② 바깥 수나사 구간 — 밝은 강재 원통(속이 빈 관: 끝단 구멍이 보이게) + 나사산 롤링 링
  add(g, openCyl(r * 1.0, thL, 30), threadMat, 0, 0, L - thL / 2, Math.PI / 2, 0, 0);
  const pitch = Math.max(0.0026, Math.min(0.0044, od * 0.075));
  const n = Math.max(4, Math.min(12, Math.round((thL - 0.006) / pitch)));
  const tube = Math.max(0.0009, od * 0.032);
  const z0 = L - 0.0035;
  const z1 = L - thL + 0.0035;
  for (let i = 0; i < n; i += 1) {
    const z = n === 1 ? z0 : z0 - (i * (z0 - z1)) / (n - 1);
    const t = add(g, torus(r * 1.005, tube), threadMat, 0, 0, z);
    t.userData.nippleThread = i + 1;
  }
  // ③ 끝단 — 깔끔한 단면과 어두운 속(배관이 이어지면 가려진다)
  const ri = Math.max(0.003, r * 0.68);
  add(g, ringGeo(ri, r * 0.985, 30), edgeMat, 0, 0, L + 0.0003);
  add(g, torus(r * 0.986, Math.max(0.0007, r * 0.035)), edgeMat, 0, 0, L - Math.max(0.0007, r * 0.03));
  const bd = Math.min(L * 0.3, r * 0.8);
  add(g, cyl(ri, 0.002, 26), dark, 0, 0, L - bd, Math.PI / 2, 0, 0);
  add(g, openCyl(ri, bd, 26), dark, 0, 0, L - bd / 2, Math.PI / 2, 0, 0);
  // ④ 바닥 용접 비드 + 열영향부 링
  wallWeldBead(g, spec, r, { bodyMat });

  g.userData.nipple = { len: +L.toFixed(4), od: +od.toFixed(4), thread: 'male', hex: false, wall: true, threads: n, bead: 3, haz: 2, pen: +pen.toFixed(4) };
  return g;
}

// ── 용접 소켓 (외벽 용접 암나사 PT 소켓, v147) ──────────────────────────────
// 사용자 사진 `34827`(150A 스팀 헤더 외벽 소켓): 두꺼운 금속 원통 몸통 · 깔끔한 단면 링 ·
// 어두운 내경 구멍과 여러 줄의 암나사산(PT) 링 · 접합부 둘레 용접 비드 + 열영향부 링.
function buildSocket(spec) {
  const g = new THREE.Group();
  const bore = spec.bore || '25A';
  const dims = socketDims(bore);
  const od = Math.max(0.012, Number(spec.h) || dims.od);
  const L = Math.max(0.012, Number(spec.w) || dims.len);
  const r = od / 2;
  const ri = Math.max(0.004, r * 0.60);
  const pen = wallPen(r, spec);
  const bodyMat = fittingMat(spec, 0.38, 0.86);
  const edgeMat = facePaintMat(spec, bodyMat, MAT('#9aa3ab', 0.35, 0.88));
  const threadMat = isPaintedFitting(spec) ? fittingShadeMat(spec, 0.84, 0.55, 0.72) : MAT('#cfd6dc', 0.28, 0.92);
  const dark = wallBoreMat();

  // ① 두꺼운 금속 원통 몸통 — 바닥은 배관 외벽 곡면 속으로 pen만큼 파고들어 틈이 없다.
  //    속이 빈 관(openCyl)으로 그려야 끝단 안쪽의 어두운 내경·암나사산이 보인다(원통 캡이 구멍을 덮으면 안 됨).
  add(g, openCyl(r, L + pen, 36), bodyMat, 0, 0, (L - pen) / 2, Math.PI / 2, 0, 0);
  // ② 바깥 끝단 — 깔끔한 단면 링 + 둥근 모서리
  add(g, ringGeo(ri * 1.02, r * 0.995, 40), edgeMat, 0, 0, L + 0.0004);
  add(g, torus(r * 0.988, Math.max(0.0008, r * 0.035)), edgeMat, 0, 0, L - Math.max(0.0008, r * 0.03));
  // ③ 어두운 내경 구멍
  const depth = Math.min(L * 0.62, Math.max(0.012, r * 1.35));
  add(g, cyl(ri, 0.002, 32), dark, 0, 0, L - depth, Math.PI / 2, 0, 0);
  add(g, openCyl(ri, depth, 32), dark, 0, 0, L - depth / 2, Math.PI / 2, 0, 0);
  // ④ 암나사산(PT) — 구멍 안쪽 벽을 따라 여러 줄로 도는 밝은 나사 링
  const pitch = dims.thread;
  const n = Math.max(4, Math.min(8, Math.round((depth - 0.006) / pitch)));
  const tube = Math.min(0.0022, Math.max(0.0009, r * 0.075));
  const zTop = L - 0.0035;
  const zBot = L - depth + 0.004;
  for (let i = 0; i < n; i += 1) {
    const z = n === 1 ? zTop : zTop - (i * (zTop - zBot)) / (n - 1);
    const t = add(g, torus(ri - tube * 0.55, tube), threadMat, 0, 0, z);
    t.userData.socketThread = i + 1;
  }
  // ⑤ 입구 안쪽 모따기 링
  add(g, torus(ri * 1.01, Math.max(0.0007, r * 0.04)), threadMat, 0, 0, L - 0.001);
  // ⑥ 외벽 용접 — 바닥 둘레에 다단 토러스 용접 비드 + 열영향부 링
  wallWeldBead(g, spec, r, { bodyMat });

  g.userData.socket = {
    bore, od: +od.toFixed(4), len: +L.toFixed(4), innerR: +ri.toFixed(4), threads: n,
    side: spec.mount === 'side', bead: 3, haz: 2, pen: +pen.toFixed(4),
  };
  return g;
}

// ── 45° 엘보 — 두 다리가 135° 벌어진 곡관 (배관은 45°만 꺾인다) ─────
// 꼭짓점(0,0,0), 다리는 +X 와 (−0.707, +0.707). 곡관 중심은 (T, R).
function buildElbow45(spec) {
  const g = new THREE.Group();
  if (Math.abs(elbowBendOf(spec) - 45) > 0.05) return buildElbowAny(spec);   // 임의 각도(v114)
  const dims = elbowDims('elbow45', spec.bore || spec.bore1);
  const { r, R, T, Ls } = dims;
  const bodyMat = fittingMat(spec, 0.4, 0.8);
  const beadMat = fittingShadeMat(spec, 0.82, 0.5, 0.7);
  const A = Math.PI / 4;
  const u = [-Math.SQRT1_2, Math.SQRT1_2];

  const arc = new THREE.Mesh(
    G(`elbow45arc|${R.toFixed(4)}|${r.toFixed(4)}|${PIPE_SEG}`, () => new THREE.TorusGeometry(R, r, PIPE_SEG, 26, A)), bodyMat);
  arc.rotation.z = -Math.PI * 0.75;   // −135°~−90° 호 → 중심 (T,R) 의 45° 곡관
  arc.position.set(T, R, 0);
  arc.castShadow = true;
  arc.receiveShadow = true;
  g.add(arc);

  addTube(g, [T, 0, 0], [T + Ls, 0, 0], r, bodyMat, PIPE_SEG);
  addTube(g, [T * u[0], T * u[1], 0], [(T + Ls) * u[0], (T + Ls) * u[1], 0], r, bodyMat, PIPE_SEG);

  if (isForged(spec)) {
    socketBoss(g, [T + Ls, 0, 0], [1, 0, 0], r, bodyMat, beadMat);
    socketBoss(g, [(T + Ls) * u[0], (T + Ls) * u[1], 0], [u[0], u[1], 0], r, bodyMat, beadMat);
  } else {
    // 용접형 — 두 다리 끝면 바로 안쪽의 얇은 경계선 (v113)
    weldSeam(g, [T + Ls, 0, 0], [1, 0, 0], r);
    weldSeam(g, [(T + Ls) * u[0], (T + Ls) * u[1], 0], [u[0], u[1], 0], r);
  }
  // 용접 부위에는 링·비드를 두르지 않는다 — 두 다리 끝면이 그대로 접합면이다.
  return g;
}

// ── 임의 각도 엘보 (v114) — 자동 조준·각도 직접 입력으로 생긴 90°·45° 밖의 곡관 ─────
// 사용자 제보 `#42961`: "엘보가 45도로만 돌아가니까 다른각도일때는 연결이 안된다"
//  · 곡률 반경 R은 표준 LR 그대로 두고, 접합면 거리만 face = R·tan(bend/2).
//    (90°: face = R → 표 값 그대로 · 45°: R·tan22.5 = 표의 B 그대로)
//  · 로컬 +X = 입구 다리, 다리 B는 꺾임 각도만큼 돈 방향  a2 = (−cosθ, +sinθ).
//    → equipBasis(elbowBasis(inDir,outDir))와 같은 방향이라 접합면·배관이 정확히 맞는다.
function buildElbowAny(spec) {
  const bend = elbowBendOf(spec);
  const g = new THREE.Group();
  const dims = elbowDims(spec.type, spec.bore || spec.bore1, bend);
  const { r, R, Ls, face: F } = dims;
  const bodyMat = fittingMat(spec, 0.4, 0.8);
  const beadMat = fittingShadeMat(spec, 0.82, 0.5, 0.7);
  const th = bend * Math.PI / 180;
  const arc = new THREE.Mesh(
    G(`elbowany|${R.toFixed(4)}|${r.toFixed(4)}|${bend.toFixed(1)}|${PIPE_SEG}`,
      () => new THREE.TorusGeometry(R, r, PIPE_SEG, 30, th)), bodyMat);
  arc.rotation.z = -Math.PI / 2 - th;      // −90°−θ ~ −90° 호 — 꼭짓점을 도는 곡관
  arc.position.set(F, R, 0);
  arc.castShadow = true;
  arc.receiveShadow = true;
  g.add(arc);

  const a2 = [-Math.cos(th), Math.sin(th)];
  addTube(g, [F, 0, 0], [F + Ls, 0, 0], r, bodyMat, PIPE_SEG);
  addTube(g, [F * a2[0], F * a2[1], 0], [(F + Ls) * a2[0], (F + Ls) * a2[1], 0], r, bodyMat, PIPE_SEG);

  if (isForged(spec)) {
    socketBoss(g, [F + Ls, 0, 0], [1, 0, 0], r, bodyMat, beadMat);
    socketBoss(g, [(F + Ls) * a2[0], (F + Ls) * a2[1], 0], [a2[0], a2[1], 0], r, bodyMat, beadMat);
  } else {
    weldSeam(g, [F + Ls, 0, 0], [1, 0, 0], r);
    weldSeam(g, [(F + Ls) * a2[0], (F + Ls) * a2[1], 0], [a2[0], a2[1], 0], r);
  }
  g.userData.elbowBend = +bend.toFixed(1);   // 검증용
  return g;
}

// ── 엔드캡 (배관 끝단 마감 · 용접 캡) — v99 실물 형상 ───────────────────────
// KS B 1522 / ASME B16.9 캡 그대로: **짧은 직관 스커트 + 2:1 반타원 돔 경판**.
//  · 로컬 X축 = 유로 축. **입구 끝면이 정확히 -w/2, 돔 꼭대기가 정확히 +w/2**에 앉는다.
//    (예전엔 고정 크기 메시라 접합면 ±w/2와 16mm 어긋나 캡·니쁠이 공중에 떴다)
//  · 외경 = 배관 외경(boreOd) — 150A 배관에는 Ø165.2mm 캡이, 15A에는 Ø21.7mm 캡이 붙는다.
//  · 불필요하게 튀어나온 육각 렌치 자리·떠 있는 소켓 보스는 없앴다. 단조형만 **입구 쪽
//    보강 칼라**를 접합면 안쪽에 짧게 두른다(밖으로 0mm 돌출).
function buildCap(spec) {
  const g = new THREE.Group();
  const dims = capDims(spec.bore);
  const E = Math.max(0.012, Number(spec.w) || dims.E);        // 전체 길이(입구 끝면 ~ 돔 꼭대기)
  const od = Math.max(0.012, Number(spec.h) || dims.od);      // 외경 = 배관 외경
  const r = od / 2;
  const bodyMat = fittingMat(spec, 0.4, 0.8);
  const beadMat = fittingShadeMat(spec, 0.82, 0.5, 0.7);
  const x0 = -E / 2;                                          // 입구 끝면 = 접합면
  // 2:1 반타원 경판 깊이 = 반지름의 절반 — 단, 뒤쪽 반구가 입구면을 넘지 않게 길이의 50%까지
  const hd = Math.min(r * 0.5, E * 0.5);
  const skirt = Math.max(0.004, E - hd);

  // ① 직관 스커트 — 입구 끝면에서 돔 어깨까지, 배관과 같은 외경
  add(g, cyl(r, skirt, PIPE_SEG), bodyMat, x0 + skirt / 2, 0, 0, 0, 0, Math.PI / 2);
  // ② 돔 경판 — 반지름 r 구를 축 방향으로 hd/r 만큼 눌러 꼭대기 = +E/2
  const dome = add(g, sphere(r, 30), bodyMat, x0 + skirt, 0, 0);
  dome.scale.set(hd / r, 1, 1);
  // ③ 입구 안쪽 — 캡을 열어 봤을 때 보이는 어두운 속(배관이 물리면 가려진다)
  const bv = Math.min(0.004, E * 0.14);
  const bore = add(g, cyl2(r * 0.995, r * 0.90, bv, 32), MAT('#1a2026', 0.9, 0.2), x0 + bv / 2 + 0.0012, 0, 0, 0, 0, Math.PI / 2);
  bore.receiveShadow = true;

  if (isForged(spec)) {
    // 단조(소켓·나사식) 캡 — 입구 보강 칼라만 접합면 **안쪽**에 앉힌다(밖으로 돌출 0).
    const Lc = Math.min(E * 0.30, Math.max(0.008, r * 0.55));
    add(g, cyl(r * 1.12, Lc, 30), bodyMat, x0 + Lc / 2, 0, 0, 0, 0, Math.PI / 2);
    add(g, cyl(r * 1.16, Math.max(0.003, Lc * 0.22), 30), bodyMat, x0 + Lc * 0.11, 0, 0, 0, 0, Math.PI / 2);
    const seam = add(g, torus(r * 1.09, Math.max(0.0012, r * 0.03)), beadMat, x0 + Lc, 0, 0);
    seam.rotation.y = Math.PI / 2;
  } else {
    // 용접형 — 입구 끝면 바로 안쪽의 얇은 경계선 (v113)
    weldSeam(g, [x0, 0, 0], [-1, 0, 0], r);
  }
  // 형상은 로컬 m 그대로 — spec.w/spec.h가 표준값(applyCapSize)이라 배율을 따로 주지 않는다.
  return g;
}

// ── 유니온 (소켓) — 육각 조임 너트 3단 + 배관 외경과 1:1인 소켓 끝단 (v147) ──
// 예전에는 고정 형상(반지름 0.036m)을 spec.w/0.206·spec.h/0.1 배율로 늘려, 150A 배관 중간에
// 끼운 유니온 끝단이 Ø104mm밖에 안 돼 배관(Ø165.2)보다 가늘어져 양쪽이 붕 떴다(`34825`).
// 이제 로컬 m 그대로 — 소켓 끝단 반지름 r = boreOd(bore)/2, 끝면이 정확히 ±W/2다.
function buildUnion(spec) {
  const g = new THREE.Group();
  const bore = spec.bore || SIZE_REF_BORE;
  const dims = unionDims(bore);
  const od = Math.max(0.012, boreOd(bore));    // 소켓 끝단 외경 = 배관 외경(boreOd) 그대로 — 0.0mm 밀착
  const r = od / 2;                         // 소켓 끝단 반지름 = 배관 외경 / 2 (1:1)
  const W = Math.max(0.08, Number(spec.w) || dims.len);
  const half = W / 2;
  const nutMat = fittingMat(spec, 0.42, 0.82);
  const steel = MAT('#9aa3ab', 0.35, 0.88);
  const dark = MAT('#6f7880', 0.5, 0.7);
  const endMat = facePaintMat(spec, nutMat, steel);

  // ① 양쪽 소켓 끝단 — 배관과 같은 외경(r), 끝면이 정확히 ±W/2
  const socL = Math.min(half * 0.42, Math.max(0.016, W * 0.15));
  [-1, 1].forEach((sx) => {
    add(g, cyl(r, socL, 32), endMat, sx * (half - socL / 2), 0, 0, 0, 0, Math.PI / 2);
    add(g, torus(r * 0.985, Math.max(0.0012, r * 0.04)), dark, sx * (half - 0.0018), 0, 0, 0, Math.PI / 2, 0);
    add(g, cyl(r * 1.035, Math.max(0.003, W * 0.018), 30), endMat, sx * (half - socL - W * 0.009), 0, 0, 0, 0, Math.PI / 2);
  });
  // ② 몸통(중심 축) + 양쪽 육각 너트 + 가운데 조임 너트
  const bodyL = Math.max(0.02, W - socL * 2 - W * 0.036);
  add(g, cyl(r * 1.14, bodyL, 32), facePaintMat(spec, nutMat, steel), 0, 0, 0, 0, 0, Math.PI / 2);
  const hexR = r * 1.42, hexT = W * 0.105;
  [-1, 1].forEach((sx) => {
    add(g, cyl(hexR, hexT, 6), nutMat, sx * (half - socL - W * 0.07), 0, 0, 0, 0, Math.PI / 2);
    add(g, torus(hexR * 0.93, Math.max(0.0012, r * 0.05)), dark, sx * (W * 0.115), 0, 0, 0, Math.PI / 2, 0);
  });
  add(g, cyl(r * 1.58, W * 0.19, 6), nutMat, 0, 0, 0, 0, 0, Math.PI / 2);

  g.userData.union = { bore, w: +W.toFixed(4), od: +od.toFixed(4), endR: +r.toFixed(4), socketLen: +socL.toFixed(4), hex: 3 };
  return g;
}

// ── 유량계 (플랜지 바디 + 상부 트랜스미터 헤드) ──────────
function buildFlow(spec) {
  const g = new THREE.Group();
  const bodyMat = fittingMat(spec, 0.38, 0.75);
  const steel = MAT('#9aa3ab', 0.35, 0.85);
  const dark = MAT('#2c3238', 0.6, 0.5);
  const face = MAT('#e9f2f7', 0.35, 0.15);

  // 계기 바디 (흐름 X) + 양단 접합부
  add(g, cyl(0.06, 0.18, 24), bodyMat, 0, 0, 0, 0, 0, Math.PI / 2);
  const forged = isForged(spec);
  [-1, 1].forEach((sx) => {
    if (forged) {
      socketBoss(g, [sx * 0.1, 0, 0], [sx, 0, 0], 0.06, bodyMat, steel, { collar: 1.3, hex: 1.42, neck: 1.05 });
      return;
    }
    equipFlangeSide(g, spec, sx, { defW: 0.24, defH: 0.42, defD: 0.24, bodyEnd: 0.09, neckR: 0.06, mat: facePaintMat(spec, bodyMat, steel) });
  });
  // 상부 스템 · 트랜스미터 헤드 · 표시창
  add(g, cyl(0.035, 0.1, 18), steel, 0, 0.11, 0);
  add(g, cyl(0.055, 0.03, 20), steel, 0, 0.17, 0);
  add(g, cyl(0.082, 0.16, 24), bodyMat, 0, 0.27, 0);
  add(g, cyl(0.086, 0.02, 24), dark, 0, 0.36, 0);
  add(g, box(0.13, 0.08, 0.012), face, 0, 0.28, 0.083);
  add(g, box(0.05, 0.012, 0.014), dark, 0, 0.245, 0.086);
  add(g, cyl(0.014, 0.05, 10), dark, -0.04, 0.4, 0);

  g.scale.set(spec.w / 0.24, spec.h / 0.42, spec.d / 0.24);
  return g;
}

// ── 플랜지 (볼트 구멍 뚫린 링 판) ─────────────────────────────
// 두께는 store의 KS 10K 표(flangeTh) 그대로 — 접합면(±w/2)이 곧 판의 앞뒤 면이다.
// 그래서 이 플랜지 위에 엘보·파이프를 올리면 0mm로 딸 붙는다(2026-11-25 `31589`).
function buildFlange(spec) {
  const g = new THREE.Group();
  const bore = spec.bore || SIZE_REF_BORE;
  const R = Math.max(0.02, (Number(spec.h) || flangeOd(bore)) / 2);
  const T = Math.max(0.008, Number(spec.w) || flangeTh(bore));
  const boreR = Math.min(R * 0.78, boreOd(bore) / 2 * 1.03);
  // 판은 로컬 X축(유로 축)으로 세운다 — 부속 자세(equipBasis)가 이 축을 돌린다.
  flangeMesh(g, new THREE.Vector3(0, 0, 0), new THREE.Vector3(1, 0, 0), R, boreR, T, fittingMat(spec, 0.45, 0.8), bore);
  return g;
}

// ── 파이프 서포트 (베이스 플레이트 + 지주 + 새들 + U볼트) ─────────────────
function buildSupport(spec) {
  const g = new THREE.Group();
  const postMat = MAT(spec.color, 0.55, 0.6);
  const plateMat = MAT(shade(spec.color, 0.8), 0.6, 0.55);
  const boltMat = MAT('#3f474e', 0.5, 0.85);
  const H = 0.7;

  // 바닥 베이스 플레이트 + 앙커 볼트
  add(g, box(0.34, 0.028, 0.26), plateMat, 0, 0.014, 0);
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sz]) => {
    add(g, cyl(0.013, 0.032, 8), boltMat, sx * 0.135, 0.03, sz * 0.09);
  });

  // 수직 지주 + 보강 브레이스
  add(g, box(0.075, H, 0.075), postMat, 0, 0.028 + H / 2, 0);
  [0.34, 0.62].forEach((f) => {
    const y = 0.028 + H * f;
    add(g, box(0.19, 0.02, 0.022), postMat, 0, y, 0);
    [-1, 1].forEach((sx) => addTube(g, [sx * 0.095, y, 0], [sx * 0.02, y - 0.1, 0], 0.011, postMat, 8));
  });

  // 상부 새들 받침 + U볼트
  add(g, box(0.17, 0.03, 0.18), plateMat, 0, 0.028 + H + 0.015, 0);
  add(g, cyl(0.075, 0.13, 20), plateMat, 0, 0.028 + H + 0.05, 0, 0, 0, Math.PI / 2);
  [-1, 1].forEach((sx) => {
    [-1, 1].forEach((sz) => {
      addTube(g, [sx * 0.06, 0.028 + H + 0.02, sz * 0.075], [sx * 0.06, 0.028 + H + 0.12, sz * 0.075], 0.009, boltMat, 8);
    });
  });

  g.scale.set(spec.w / 0.5, spec.h / 0.85, spec.d / 0.4);
  return g;
}

// ── H빔 파이프 랙 (가대 + U볼트 클램프) — v138 —───────────────────────────────
// 배관/장비 패널에서 놓는 가벼운 플랜트 3D 풍 파이프 가대.
//  · 기둥 H빔 2개(바닥 베이스 플레이트 + 앵커 볼트 4개씩) + 상단 H빔 가로대 1개(상·하 플랜지 + 웨브)
//  · 가로대 윗면에 배관을 감는 U볼트 클램프 2조(클램프 판·다리·육각 너트) — 클램프 반지름은
//    spec.bore(기본 100A) 외경에 맞춰 조절된다.
//  · 기본 치수 w 2.4 · h 1.6(가로대 윗면 높이) · d 0.9(m), g.scale 로 spec.w/h/d 를 따른다.
function buildPipeRack(spec) {
  const g = new THREE.Group();
  const beamMat = MAT(spec.color, 0.6, 0.35);                 // 가로대(기본 적갈색 방청 도장)
  const colMat = MAT('#7f8892', 0.55, 0.55);                   // 기둥 · 강재
  const plateMat = MAT('#5d666e', 0.6, 0.5);
  const boltMat = MAT('#3a4048', 0.5, 0.85);
  const clampMat = MAT('#8f979f', 0.4, 0.8);
  const W = 2.4, H = 1.6, D = 0.9;
  const beamH = 0.20, flangeT = 0.022, webT = 0.016, beamW = 0.16;
  const colX = W / 2 - 0.12;
  const colW = 0.14;
  const colH = H - beamH;

  // ① 가로 H빔 (X 방향) — 상·하 플랜지 + 웨브
  add(g, box(W, flangeT, beamW), beamMat, 0, H - flangeT / 2, 0);
  add(g, box(W, flangeT, beamW), beamMat, 0, H - beamH + flangeT / 2, 0);
  add(g, box(W, beamH - flangeT * 2, webT), beamMat, 0, H - beamH / 2, 0);

  // ② H빔 기둥 2개 (Y 방향) — 플랜지 2장 + 웨브, 베이스 플레이트 + 앵커 볼트 4개
  [-1, 1].forEach((sx) => {
    const cx = sx * colX;
    [-1, 1].forEach((sz) => add(g, box(colW, colH, 0.018), colMat, cx, colH / 2, sz * (colW / 2 - 0.009)));
    add(g, box(0.018, colH, colW), colMat, cx, colH / 2, 0);
    add(g, box(colW + 0.04, 0.018, colW + 0.04), plateMat, cx, colH + 0.009, 0);   // 상부 캡 플레이트
    add(g, box(colW + 0.16, 0.024, colW + 0.16), plateMat, cx, 0.012, 0);         // 베이스 플레이트
    [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([ax, az]) => {
      const bx = cx + ax * (colW + 0.16) * 0.40;
      const bz = az * (colW + 0.16) * 0.40;
      add(g, cyl(0.011, 0.030, 6), boltMat, bx, 0.028, bz);
      add(g, cyl(0.016, 0.010, 6), boltMat, bx, 0.046, bz);
    });
  });

  // ③ U볼트 클램프 2조 — 가로대 윗면에 배관을 감는 U자 + 클램프 판 + 양쪽 다리·육각 너트
  const bore = BORES[spec.bore] ? spec.bore : SIZE_REF_BORE;
  const clampR = boreOd(bore) / 2 + 0.012;
  const wireR = 0.0075;
  [-1, 1].forEach((sx) => {
    const ux = sx * W * 0.20;
    // 토러스 기본은 XY 평면(축 Z) → Y축으로 90° 돌려 YZ 평면(배관 축 X)에 세운다
    add(g, torus(clampR, wireR), clampMat, ux, H + clampR * 0.92, 0, 0, Math.PI / 2, 0);
    add(g, box(0.075, 0.012, 2 * clampR + 0.06), clampMat, ux, H + 0.006, 0);
    [-1, 1].forEach((sz) => {
      add(g, cyl(wireR * 0.95, 0.055, 8), clampMat, ux, H - 0.020, sz * clampR);
      add(g, cyl(wireR * 1.9, 0.012, 6), boltMat, ux, H - 0.050, sz * clampR);
    });
  });

  g.scale.set(spec.w / W, spec.h / H, spec.d / D);
  g.userData.rack = { w: W, h: H, d: D, clampR: round4(clampR), uBolts: 2, beamH, colH };  // 검증용
  return g;
}

// ── 계기 (압력계 · 온도계) ──────────────────────────────────────────────────
// 로컬 규약 — 배관에 꽂히는 방향을 여기 한 곳에서 정한다(store.js attachGaugeToPipe·gaugeBasis와 짝):
//  · 원점(0,0,0) = 배관 외벽에 닿는 접합점
//  · −Z = 니쁠이 배관 속으로 들어가는 방향 · +Z = 배관 바깥 법선
//  · +Y = 12시(월드 위쪽에 가장 가까운 방향)
// buildEquipment가 로컬 +Z를 spec.normal 에 맞추므로 니쁠은 언제나 배관 중심을 향해 직각으로 꽂힌다.
// v94에서 압력계와 온도계를 **다른 모양**으로 나눴고(사용자 `32743` 사진),
// v95에서 실물 비율로 전체를 줄이고(다이얼 Ø96mm) 니쁠·스템 끝면이 배관 외벽에 **0mm**로 닿게 했으며
// 헤드(다이얼)만 따로 돌리는 `headRot` 을 넣었다(사용자 `32746`·`32748`).
const GAUGE_PEN = GAUGE_NIP_PEN;    // 배관 벽 안으로 들어가는 깊이 (v95 — 0mm 접촉)

// ── 📐 v138 CAD 보기 모드: 압력계·온도계 다이얼 눈금판 (캔버스 텍스처 1장 공유) ──
let dialFaceMat = null;
function dialFaceMaterial() {
  if (dialFaceMat) return dialFaceMat;
  const S = 512;
  const c = document.createElement('canvas');
  c.width = S; c.height = S;
  const g = c.getContext('2d');
  g.fillStyle = '#f7f9fb'; g.fillRect(0, 0, S, S);
  const cx = S / 2, cy = S / 2;
  g.strokeStyle = '#1d2733'; g.lineWidth = 16;
  g.beginPath(); g.arc(cx, cy, S * 0.47, 0, Math.PI * 2); g.stroke();
  // 눈금 — 왼쪽 아래 135°에서 오른쪽 아래 45°까지 270°, 큰 눈금 10칸(0~10) + 잔눈금 50칸
  const a0 = Math.PI * 0.75;
  const a1 = Math.PI * 2.25;
  const N = 50;
  for (let i = 0; i <= N; i += 1) {
    const t = i / N;
    const a = a0 + (a1 - a0) * t;
    const major = i % 5 === 0;
    const r1 = S * 0.425;
    const r2 = major ? S * 0.33 : S * 0.378;
    g.strokeStyle = (t >= 0.8 && major) ? '#c0392b' : '#1d2733';
    g.lineWidth = major ? 9 : 4;
    g.beginPath();
    g.moveTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1);
    g.lineTo(cx + Math.cos(a) * r2, cy + Math.sin(a) * r2);
    g.stroke();
    if (major) {
      g.fillStyle = (t >= 0.8) ? '#c0392b' : '#1d2733';
      g.font = 'bold 34px Arial, sans-serif';
      g.textAlign = 'center'; g.textBaseline = 'middle';
      g.fillText(String(Math.round(t * 10)), cx + Math.cos(a) * S * 0.262, cy + Math.sin(a) * S * 0.262);
    }
  }
  g.fillStyle = '#1d2733';
  g.font = 'bold 30px Arial, sans-serif';
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText('BAR', cx, cy + S * 0.19);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  dialFaceMat = new THREE.MeshStandardMaterial({ map: tex, roughness: 0.55, metalness: 0.05 });
  return dialFaceMat;
}
const circleGeo = (r, seg = 32) => G(`circ|${r.toFixed(4)}|${seg}`, () => new THREE.CircleGeometry(r, seg));

// 다이얼 한 장 — center에 놓고 면이 normal 을 본다. (원판 + 테두리 + 흰 면 + 눈금판 + 바늘)
function gaugeDial(parent, center, normal, R, caseMat, faceMat, dark, steel) {
  const d = new THREE.Group();
  d.position.set(center.x, center.y, center.z);
  d.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), normal.clone().normalize());
  add(d, cyl(R, R * 0.36, 30), caseMat, 0, 0, 0, Math.PI / 2, 0, 0);
  add(d, torus(R * 0.97, R * 0.09), steel, 0, 0, R * 0.17, 0, 0, 0);
  add(d, cyl(R * 0.86, R * 0.06, 30), faceMat, 0, 0, R * 0.19, Math.PI / 2, 0, 0);
  add(d, cyl(R * 0.60, R * 0.03, 26), MAT('#dfe7ee', 0.6, 0.05), 0, 0, R * 0.205, Math.PI / 2, 0, 0);
  if (cadDetailOn) {
    // 📐 v138 — CAD 보기 모드: 눈금판 텍스처(0~10 BAR) + 빨간 바늘(포인터·꼬리·축)
    d.userData.cadDial = { dialFace: true, needle: true };
    add(d, circleGeo(R * 0.80, 36), dialFaceMaterial(), 0, 0, R * 0.2235);
    const ng = new THREE.Group();
    ng.position.set(0, 0, R * 0.238);
    ng.rotation.z = 0.95;
    add(ng, box(R * 0.74, R * 0.045, R * 0.014), MAT('#b3261e', 0.45, 0.35), R * 0.31, 0, 0);
    add(ng, box(R * 0.20, R * 0.05, R * 0.016), dark, -R * 0.09, 0, 0);
    d.add(ng);
    add(d, cyl(R * 0.075, R * 0.035, 14), dark, 0, 0, R * 0.244, Math.PI / 2, 0, 0);
  } else {
    add(d, box(R * 0.66, R * 0.06, R * 0.03), dark, R * 0.10, 0, R * 0.22, 0, 0, -0.5);
    add(d, cyl(R * 0.10, R * 0.08, 10), dark, 0, 0, R * 0.23, Math.PI / 2, 0, 0);
  }
  parent.add(d);
  return d;
}

// 헤드(다이얼 케이스) 그룹 — 피벗에 걸고 headRot 만큼 돌린다.
//  · store.js gaugeHeadParts()가 같은 피벗·축·각도로 최종 좌표를 계산한다(Fusion 내보내기와 1:1).
function gaugeHeadGroup(g, spec, layout) {
  const head = new THREE.Group();
  head.position.set(layout.pivot[0], layout.pivot[1], layout.pivot[2]);
  g.add(head);
  if (layout.angle) {
    const ax = new THREE.Vector3(layout.axis[0], layout.axis[1], layout.axis[2]);
    if (ax.lengthSq() > 1e-9) head.rotateOnAxis(ax.normalize(), layout.angle);
  }
  return head;
}

// ── 온도계 (TG) ────────────────────────────────────────────────────────────
// 써모웰(스템)이 배관 외벽에 닿는 자리에서 직각으로 뻗고, 그 끝에 원형 다이얼이 선다.
// (압력계처럼 사이폰관·볼밸브로 세우지 않는다 — v94)
function buildThermometer(spec) {
  const g = new THREE.Group();
  const caseMat = MAT(spec.color, 0.35, 0.55);
  const steel = MAT('#9aa3ab', 0.35, 0.85);
  const faceMat = MAT('#f2f6fa', 0.5, 0.05);
  const dark = MAT('#1e242a', 0.6, 0.3);
  const L = GAUGE_NIP_LEN;
  const pen = GAUGE_PEN;
  const layout = gaugeHeadParts(spec);
  const R = layout.dialR;

  // ① 써모웰 — 끝면이 배관 외벽(0)에 0mm로 닿고 바깥으로만 뻗는다.
  add(g, cyl(0.008, L + pen, 14), steel, 0, 0, (L - pen) / 2, Math.PI / 2, 0, 0);
  // ② 육각 너트 · 목 — 배관 벽 바로 앞
  add(g, cyl(0.017, 0.016, 6), steel, 0, 0, L + 0.008, Math.PI / 2, 0, 0);
  add(g, cyl(0.010, 0.016, 16), steel, 0, 0, L + 0.026, Math.PI / 2, 0, 0);

  // ③ 헤드 — 목 끝을 피벗으로 다이얼 케이스만 돈다(headRot)
  const head = gaugeHeadGroup(g, spec, layout);
  const nOff = layout.neckOff;
  // 목은 언제나 로컬 +Z(배관 바깥) 방향 — 윗면 부착도 스템 방향 그대로다.
  add(head, cyl(0.011, 0.024, 16), steel, nOff[0], nOff[1], nOff[2], Math.PI / 2, 0, 0);
  const dOff = layout.dialOff;
  gaugeDial(head, { x: dOff[0], y: dOff[1], z: dOff[2] },
    new THREE.Vector3(layout.normalOff[0], layout.normalOff[1], layout.normalOff[2]),
    R, caseMat, faceMat, dark, steel);

  g.scale.setScalar(gaugeScaleOf(spec));
  g.userData.nipple = { len: GAUGE_NIP_LEN, pen: GAUGE_PEN };   // 검증용
  g.userData.gauge = { type: 'thermometer', topMount: layout.top, dialR: R, headRot: layout.headRot };
  return g;
}

// ── 압력계 (PG) ────────────────────────────────────────────────────────────
// 실무 설치 모습(사용자 `32743` 사진) — **니쁠 + 90° 엘보로 위로 꺾고, 황동 미니 볼밸브
// (빨간 레버)를 달고, 다이얼을 세워서** 단다. 사이폰관 역할의 수직 구간이 있어 증기·고온
// 배관에서도 다이얼이 배관 열을 바로 받지 않는다.
//  · 수직 배관(옆면 부착): 외벽에서 니쁠(가로) → 90° 엘보로 **위**로 → 볼밸브 → 세운 다이얼
//  · 수평 배관(윗면 부착): 위로 니쁠 → 볼밸브 → 다이얼을 **세워서** 옆을 보게
// 두 경우 모두 다이얼은 세워지고(면이 수직), 다이얼 밑동이 볼밸브 위에 앉는다.
function buildPressureGauge(spec) {
  const g = new THREE.Group();
  const caseMat = MAT(spec.color, 0.35, 0.55);
  const steel = MAT('#9aa3ab', 0.35, 0.85);
  const brass = MAT('#c8a02e', 0.34, 0.85);
  const faceMat = MAT('#f2f6fa', 0.5, 0.05);
  const dark = MAT('#1e242a', 0.6, 0.3);
  const red = MAT('#c0392b', 0.45, 0.35);
  const L = GAUGE_NIP_LEN;
  const pen = GAUGE_PEN;
  const layout = gaugeHeadParts(spec);
  const R = layout.dialR;
  const topMount = layout.top;

  // ① 니쁠 — 배관 외벽(0)에 끝면이 딱 닿고 바깥(+Z)으로만 뻗는다.
  add(g, cyl(0.0095, L + pen, 14), steel, 0, 0, (L - pen) / 2, Math.PI / 2, 0, 0);
  // ② 육각 소켓 — 배관 벽 바로 앞
  add(g, cyl(0.018, 0.020, 6), steel, 0, 0, L + 0.010, Math.PI / 2, 0, 0);

  // ③ 부착 방향 — 옆면(수직 배관)이면 위(+Y)로 꺾고, 윗면(수평 배관)이면 그대로 위로 간다.
  if (topMount) {
    add(g, cyl(0.011, 0.030, 16), brass, 0, 0, L + 0.020 + 0.015, Math.PI / 2, 0, 0);
  } else {
    // 90° 엘보 — 바깥(+Z)에서 위(+Y)로 꺾는다 (황동 구 + 목)
    add(g, sphere(0.014, 14), brass, 0, 0, L + 0.020);
    add(g, cyl(0.011, 0.045, 16), brass, 0, 0.0225, L + 0.020);
  }

  // ④ 헤드 — 볼밸브·레버·다이얼. 피벗(밸브 위)을 중심으로 headRot 만큼 돈다.
  const head = gaugeHeadGroup(g, spec, layout);
  const vOff = layout.valveOff;
  add(head, cyl(0.017, 0.024, 6), brass, vOff[0], vOff[1], vOff[2],
    topMount ? Math.PI / 2 : 0, 0, 0);
  // 레버 — 빨간 막대. 다이얼 바로 밑에서 옆으로 뻗는다(실물 사진과 같이).
  const lOff = layout.leverOff;
  add(head, box(0.05, 0.010, 0.013), red, lOff[0], lOff[1], lOff[2]);
  // 목(다이얼 밑동 → 케이스)
  const nOff = layout.neckOff;
  add(head, cyl(0.008, 0.020, 12), steel, nOff[0], nOff[1], nOff[2], topMount ? Math.PI / 2 : 0, 0, 0);
  const dOff = layout.dialOff;
  gaugeDial(head, { x: dOff[0], y: dOff[1], z: dOff[2] },
    new THREE.Vector3(layout.normalOff[0], layout.normalOff[1], layout.normalOff[2]),
    R, caseMat, faceMat, dark, steel);

  // 📐 v138 — CAD 보기 모드: 다이얼 아래 황동 볼밸브 자리에 작은 니들밸브 핸들
  //  · 윗면 부착(다이얼 옆면): 밸브 축(Z)에 작은 스탠드 휠
  //  · 옆면 부착(다이얼 세움): 밸브 옆으로 짧은 T자 핸들(다이얼 밑등과 겹치지 않게)
  if (cadDetailOn) {
    if (topMount) {
      add(head, cyl(0.0032, 0.014, 8), steel, 0, 0, 0.021, Math.PI / 2, 0, 0);
      add(head, torus(0.0085, 0.0026), dark, 0, 0, 0.028, 0, 0, 0);
      add(head, box(0.017, 0.003, 0.003), dark, 0, 0, 0.028);
      add(head, box(0.003, 0.017, 0.003), dark, 0, 0, 0.028);
      add(head, cyl(0.003, 0.010, 8), dark, 0, 0, 0.028, Math.PI / 2, 0, 0);
    } else {
      add(head, cyl(0.004, 0.020, 8), steel, -0.010, 0.012, 0, 0, 0, Math.PI / 2);
      add(head, box(0.008, 0.008, 0.034), dark, -0.026, 0.012, 0);
      add(head, box(0.010, 0.018, 0.010), dark, -0.026, 0.012, 0);
    }
  }

  g.scale.setScalar(gaugeScaleOf(spec));
  g.userData.nipple = { len: GAUGE_NIP_LEN, pen: GAUGE_PEN };   // 검증용
  g.userData.pressure = { topMount, dialR: R, headRot: layout.headRot };
  g.userData.gauge = { type: 'gauge', topMount, dialR: R, headRot: layout.headRot };
  return g;
}

// ── 배관 (파이프 + 엘보 조인트 + 플랜지) ─────────────────────────────────────
// 배관을 이으면 그 접합면에 배관 쪽 플랜지 한 장이 맞물리는 부속 — 실물에서 볼트 플랜지로
// 체결하는 밸브·신축관·유량계. (엘보·티·레듀샤는 용접, 장비는 제 노즐 플랜지가 있다)
// (v64) 'flange' 부속은 제 몸이 이미 플랜지 원판+볼트라 여기서 뺐다 —
//       넣어 두면 배관이 이어질 때 매끈한 원판이 한 장 더 덧대어져 튀어나와 보였다.
// (v67) FLANGE_MATE_TYPES는 store.js로 옮겼다 — 손 그리기 접합면(flangedPorts)과 같은 목록을 쓴다.

// 부속의 유로 축 — 배관이 이 축으로 빠져나가는 면이 접합면이다(본체 옆면·위는 다른 자리).
// (buildPipe 안에서 쓴다) 3축 회전(yaw·pitch)까지 반영한 실제 축을 돌려준다.
function flowAxis(e) {
  return equipFlowAxis(e);
}

// ── (v69) 자동 맞물림 플랜지는 그리지 않는다 ─────────────────────────────────
// 사용자 지시(2026-11-26): "자동으로 플렌지 붙는거 빼버려 따로 선택도 안돼서 지우지도
// 못하고 다 갖다 붙여버리네 벨브에 플렌지를 썼으면 다음은 플렌지가 없어야지
// 벨브자체에 플렌지가 있으니까 자동으로 붙이는건 빼자 너무 지저분이 났다"
//  → 밸브↔엘보·티·레듀샤 직결판(buildMateFlanges)과 배관 끝 맞물림 판을 없앴다.
//    플랜지는 사용자가 직접 놓은 `플랜지` 부속만 그린다(선택·삭제 가능).
//
// ── (v70) 배관 끝 자동 플랜지까지 완전 제거 — 연결 방식 3단계 ────────────────
// 사용자 제안(2026-11-26): "연결 선택에 플렌지, 단조 이렇게 있는데 선택안함을 기본으로 두면 어때?"
//  · 'none'   (선택안함 · 기본값) — 배관 양 끝에 아무것도 그리지 않는 매끈한 배관(맞대기 용접형).
//  · 'flange' (플랜지)           — 사용자가 직접 고른 경우에만 배관 끝에 플랜지 원판.
//  · 'forged' (단조)             — 사용자가 직접 고른 경우에만 소켓 보스(소켓웰드·나사식).
// 예전 `32072` 캡처처럼 펌프 노즐·엘보 양쪽·열린 배관 끝마다 선택·삭제도 안 되는 판이
// 자동으로 붙던 것을 없앤다.

export function buildPipe(spec, equipments, pipes) {
  const g = new THREE.Group();
  const m = MATERIALS[spec.material] || MATERIALS.carbon;
  const bore = BORES[spec.bore] || BORES['100A'];
  const r = bore.od / 2 + (m.jacket || 0);
  // 사진에서 읽은 관 색(적색 방청관·은색 아연도)이나 사용자가 고른 라인 색이 있으면 재질색 대신 입힌다.
  // v114 — 고른 색은 **도장한 관**처럼 보이게: 금속 반사를 줄이고 거칠기를 올린다.
  //  (금속값 그대로 두면 하이라이트가 세로로 타는 네온관처럼 보였다)
  const painted = !!spec.color;
  const mat = painted
    ? MAT(spec.color, 0.86, 0.02)
    : MAT(m.color, m.roughness, m.metalness);
  const flangeMat = MAT('#6a737b', 0.55, 0.7);

  const pts = (spec.points || []).map((p) => new THREE.Vector3(p.x, p.y, p.z));
  const up = new THREE.Vector3(0, 1, 0);
  const unit = G(`ucyl|${r.toFixed(4)}`, () => new THREE.CylinderGeometry(r, r, 1, PIPE_SEG));
  const forged = isForged(spec);

  const joints = equipments || [];
  // 연결 방식 — 'none'(기본) / 'flange'(직접 고름) / 'forged'(직접 고름).
  const connMode = spec.conn === 'forged' ? 'forged' : (spec.conn === 'none' ? 'none' : 'flange');
  // 배관 끝이 부속(엘보·밸브·플랜지 등)이나 장비 노즐 끝과 만나는 자리면 플랜지를 그리지 않는다 —
  // 용접 이음으로 보이게(노즐 플랜지 바로 앞에 판이 하나 더 생기는 것을 막는다).
  // 부속 **중심**에서 뭉뚱그려 재면 200A 엘보(면까지 0.305m)처럼 큰 부속을 놓치므로
  // 접합면 좌표(equipConnectFaces)·노즐 끝 좌표로 직접 확인한다 (2026-11-26 `32072`).
  const jointAt = (p) => joints.some((e) => {
    const near = (q) => Math.hypot(q.x - p.x, q.y - p.y, q.z - p.z) < 0.09;
    if (equipNozzles(e).some((n) => near(n.tip))) return true;
    if (equipConnectFaces(e).some((f) => near(f.tip))) return true;
    return Math.hypot((e.x || 0) - p.x, (e.y || 0) - p.y, (e.z || 0) - p.z) < 0.28;
  });

  // 이 배관 끝이 플랜지식 부속(밸브·스트레이너·유량계)의 접합면에 닿았는가.
  //  · v69부터 이 자리에 배관 쪽 판을 '자동으로' 더 그리지 않는다 — 부속 자체에 플랜지가
  //    있으니 다음에 또 판이 붙으면 지저분하다(2026-11-26 사용자 지시). 그 자리에 판이
  //    필요하면 사용자가 `플랜지` 부속을 직접 놓는다(선택·삭제 가능).
  // 단조형(소켓웰드·나사식) 부속은 플랜지가 없으므로 그대로 용접 이음으로 둔다.
  // 부속의 유로 축 — 모듈 수준 flowAxis()를 그대로 쓴다.
  const mateJoint = (p) => {
    for (const e of joints) {
      if (!FLANGE_MATE_TYPES.has(e.type)) continue;
      if ((e.conn || 'flange') === 'forged') continue;
      const dx = p.x - (e.x || 0), dy = p.y - (e.y || 0), dz = p.z - (e.z || 0);
      const half = Math.abs(Number(e.w) || 0) / 2;
      if (!(half > 0)) continue;
      const ax = flowAxis(e);
      const axial = dx * ax.x + dy * ax.y + dz * ax.z;          // 유로 축 방향 거리
      const lx = dx - ax.x * axial, ly = dy - ax.y * axial, lz = dz - ax.z * axial;
      const lateral = Math.hypot(lx, ly, lz);                    // 축에서 벗어난 거리
      // 면간거리(w/2)에 닿은 접합면인가 — 배관이 살짝 물려 있어 ±60mm 허용, 옆으로는 50mm 안
      if (Math.abs(Math.abs(axial) - half) > 0.06) continue;
      if (lateral > 0.05) continue;
      return e;
    }
    return null;
  };
  for (let i = 1; i < pts.length; i += 1) {
    const a = pts[i - 1];
    const b = pts[i];
    const dir = new THREE.Vector3().subVectors(b, a);
    const len = dir.length();
    if (len < 1e-4) continue;
    // v121 — 이 구간(점 i-1 → i)의 메시·끝 플랜지에 구간 번호(seg)를 단다.
    //  집중 보기(부분 수정)에서 긴 배관의 일부 구간만 보이게 할 때 쓴다.
    const segIdx = i - 1;
    const segStart = g.children.length;
    const pipe = new THREE.Mesh(unit, mat);
    pipe.scale.y = len;
    pipe.position.copy(a).add(b).multiplyScalar(0.5);
    pipe.quaternion.setFromUnitVectors(up, dir.clone().normalize());
    pipe.castShadow = true;
    pipe.receiveShadow = true;
    g.add(pipe);

    // 배관 끝 접합 — 순서대로 판단한다:
    //  · '선택안함'(기본)이면 **아무것도 그리지 않는다** — 매끈한 맞대기 용접형 배관.
    //  · 다른 배관 끝과 맞닿았으면 용접 비드만(이음선). 플랜지식 부속·장비 노즐이면
    //    아무 판도 그리지 않고(부속 자체 판), '플랜지'를 직접 골랐을 때만 배관 끝 플랜지.
    const endBoss = (p, out, radius) => {
      if (connMode === 'none') return;
      if (connMode === 'forged') socketBoss(g, [p.x, p.y, p.z], [out.x, out.y, out.z], radius, mat, flangeMat, { collar: 1.42, hex: 1.56 });
      // 배관 끝 플랜지 — 두께 KS 10K 표. 접합면(p)이 곧 판 앞뒤의 중심값이다.
      else addFlange(g, p, out, radius, flangeMat, flangeOd(spec.bore) / 2, flangeTh(spec.bore) || FLANGE_PIPE_T, spec.bore);
    };
    // 같은 배관끼리 맞닿은 끝 — 다른 배관의 끝점과 거의 같은 자리인가 (다른 배관은 넘겨받은 목록).
    // 같은 관경·같은 방향으로 이어진 직선 이음이므로 플랜지 원판 대신 용접 비드만 두른다.
    const others = Array.isArray(pipes) ? pipes : [];
    const pipeEndAt = (p) => others.some((op) => op && op.id !== spec.id
      && (op.points || []).some((q) => Math.hypot(q.x - p.x, q.y - p.y, q.z - p.z) < 0.05));
    // 용접 비드 — 매끈한 이음. (2026-11-25 사용자: "용접표시 다 없어도 돼" — 이제 그리지 않는다)
    const weldBead = () => {};
    const endJoint = (p, out, inward) => {
      if (connMode === 'none') return;   // 선택안함 — 배관 끝에 아무것도 그리지 않는다
      if (mateJoint(p)) return;   // 부속 자체 플랜지가 있으니 배관 쪽 판은 그리지 않는다
      if (pipeEndAt(p)) { weldBead(p, out); return; }   // 배관↔배관 직선 이음 — 매끈하게
      if (!jointAt(p)) endBoss(p, out, r);
    };
    if (i === 1) endJoint(a, dir.clone().negate(), dir.clone().normalize());
    if (i === pts.length - 1) endJoint(b, dir, dir.clone().normalize().negate());
    for (let k = segStart; k < g.children.length; k += 1) g.children[k].userData.seg = segIdx;
  }

  // 엘보 조인트 (구관 — 엘보 부속을 안 놓은 꼭짓점만. 엘보 관 안에 잠기도록 배관과 같은 반지름)
  // v121 — 꼭짓점 구는 양옆 두 구간(segIdx-1·segIdx) 중 하나라도 보이면 함께 보인다.
  for (let i = 1; i < pts.length - 1; i += 1) {
    const s = new THREE.Mesh(G(`sphere|${(r * 1.02).toFixed(4)}`, () => new THREE.SphereGeometry(r * 1.02, 18, 12)), mat);
    s.position.copy(pts[i]);
    s.castShadow = true;
    s.receiveShadow = true;
    s.userData.segs = [i - 1, i];
    g.add(s);
  }

  g.userData.pick = { kind: 'pipe', id: spec.id };
  g.userData.spec = spec;
  return g;
}

function addFlange(g, pos, dir, r, material, outer, thick, bore) {
  // outer를 주면 그 반지름으로(맞대는 플랜지와 같은 외경), 없으면 배관 외경의 1.9배.
  // 판 가운데에 배관이 지나가는 내경을 뚫어 두고, PCD 원주에 볼트 구멍을 낸다.
  const R = outer || r * 1.9;
  const T = thick || FLANGE_PIPE_T;
  flangeMesh(g, pos, dir, R, r * 1.03, T, material, bore);
}

// ── 장비 노즐 (목 + 플랜지) ──────────────────────────────
// store.js equipNozzles()가 돌려준 **월드 좌표**(base → tip)를 그대로 쓴다 —
// 속성 패널에서 고른 관경으로 장비 외벽에서 돌출되고, tip(플랜지 면)이 손 그리기 스냅 자리와 똑같다.
// 노즐은 장비 회전·배율이 이미 끝난 좌표라 별도 그룹에 그린다(buildEquipment 참고).
function buildNozzles(spec) {
  const list = equipNozzles(spec);
  if (!list.length) return null;
  const g = new THREE.Group();
  const steel = MAT('#9aa3ab', 0.4, 0.82);
  const ring = MAT('#6f7880', 0.5, 0.8);
  // v131 — 색을 입힌 장비(펌프·헤더·탱크 …)는 노즐 목·플랜지도 몸통과 같은 색으로 칠한다.
  //  예전에는 장비 색을 바꿔도 노즐·플랜지만 강재 회색이라 몸통과 따로 놀았다.
  const paintedNoz = isPaintedFitting(spec);
  const bodyMat = paintedNoz ? MAT(spec.color, 0.5, 0.5) : steel;
  const collarMat = paintedNoz ? MAT(shade(spec.color, 0.8), 0.55, 0.5) : ring;
  list.forEach((n) => {
    const dir = new THREE.Vector3(n.tip.x - n.base.x, n.tip.y - n.base.y, n.tip.z - n.base.z);
    const len = dir.length();
    if (len < 1e-4) return;
    dir.normalize();
    // 노즐 끝 플랜지 — 얇은 링 판(내경·볼트 구멍). 외경·두께는 **배관 끝 플랜지와 같은
    // KS 10K 표**(flangeOd·flangeTh)를 그대로 쓴다 — 예전에는 노즐 외경의 1.55배(50A
    // 노즐 94mm)라 같은 관경 게이트밸브 판(155mm)보다 훨씬 작아 나란히 보면 크기가 달라
    // 보였다(2026-11-26 `32076` 사용자: "배관 플렌지랑 스트레이너, 벨브, 크기가 다 달라").
    // v93 — 연결 타입이 `소켓(니쁠)`이면 플랜지 판을 그리지 않고 **소켓 보스만** 그린다.
    //  니쁠·벤트밸브를 판 없이 바로 올릴 수 있게(사용자 `32704`·`32706` 사진). 끝면(tip)은
    //  그대로라 배관·스냅·Fusion 좌표는 플랜지형과 똑같다.
    const T = Math.min(flangeTh(n.bore), Math.max(0.008, len * 0.35));
    const at = (t) => [
      n.base.x + dir.x * t, n.base.y + dir.y * t, n.base.z + dir.z * t,
    ];
    // 벽 접합 보강 칼라 → 노즐 목 → (플랜지 판 | 소켓 보스)
    addTube(g, at(0), at(0.012), n.r * 1.26, collarMat, 20);
    if (n.conn === 'socket') {
      const bl = Math.min(0.05, Math.max(0.018, len * 0.32));   // 보스 길이 (끝면까지)
      addTube(g, at(0), at(Math.max(0.02, len - bl)), n.r, bodyMat, 22);
      addTube(g, at(len - bl), at(len), n.r * 1.35, bodyMat, 22);        // 소켓 몸통
      addTube(g, at(len - bl), at(len - bl * 0.4), n.r * 1.55, collarMat, 6); // 육각 조임부
      addTube(g, at(len - bl * 0.4), at(len), n.r * 1.2, bodyMat, 18);    // 끝 칼라
      return;
    }
    // v133 — 용접 노즐: 플랜지 판·소켓 없이 배관과 같은 외경의 직관 스텁, 끝단에 얇은 용접 비드 링만.
    if (n.conn === 'weld') {
      addTube(g, at(0), at(len), n.r, bodyMat, 22);
      const bw = Math.max(0.004, Math.min(0.012, len * 0.1));
      addTube(g, at(Math.max(0, len - bw)), at(len), n.r * 1.12, collarMat, 22);
      return;
    }
    addTube(g, at(0), at(len - T), n.r, bodyMat, 22);
    const c = new THREE.Vector3(...at(len - T / 2));
    flangeMesh(g, c, dir, flangeOd(n.bore) / 2, n.r * 1.03, T, paintedNoz ? bodyMat : ring, n.bore);
  });
  return g;
}

// 도장색이 적용되는 부속 타입(v125) — 검증·2D 표시가 이 목록으로 판단한다.
export const PAINT_FITTING_TYPES = new Set([
  'elbow', 'elbow45', 'tee', 'reducer', 'nipple', 'cap', 'union', 'socket', 'flange', 'flow',
  'valve', 'bfly', 'yvalve', 'ball', 'check', 'safety_valve', 'bellows',
  'steam_trap', 'mov',
]);

export function buildEquipment(spec) {
  const build = EQUIP_BUILDERS[spec.type] || buildTank;
  const g = build(spec);
  g.position.set(spec.x, spec.y, spec.z);
  // v125 — 이 부속이 사용자가 색을 입힌 도장 상태인지, 어떤 마감(거칠기·금속성)으로
  // 그렸는지 남긴다. 배관 직관(buildPipe)의 도장값과 같은지 검증이 이 값으로 확인한다.
  if (spec && PAINT_FITTING_TYPES.has(spec.type)) {
    const painted = isPaintedFitting(spec);
    g.userData.finish = {
      painted,
      color: spec.color ? String(spec.color).toLowerCase() : null,
      roughness: painted ? PAINT_ROUGHNESS : null,
      metalness: painted ? PAINT_METALNESS : null,
    };
  }
  // 자세 — 장비·부속 공통. 회전행렬 하나로 정한다:
  //   · 기본 자세(계기 법선 · 엘보 두 다리 · 진행 방향 dir · 수직 axis:'y' · rot)
  //   · 3축 회전 — 위·아래(pitch, 유로에 수직인 수평축) → 좌·우(yaw, 월드 Y)
  //   · 축 회전(roll) — 유로 축(로컬 +X) 둘레 (밸브·스트레이너는 손잡이만 돈다)
  // store.js equipBasis()는 fusion.js 내보내기와 **같은 함수**라 웹·퓨전360의 자세가 같다.
  const basis = equipBasis(spec);
  g.quaternion.setFromRotationMatrix(new THREE.Matrix4().set(
    basis[0], basis[1], basis[2], 0,
    basis[3], basis[4], basis[5], 0,
    basis[6], basis[7], basis[8], 0,
    0, 0, 0, 1,
  ));
  g.userData.pick = { kind: 'equipment', id: spec.id };
  g.userData.spec = spec;
  // 노즐은 월드 좌표로 그리므로 본체 그룹(회전·배율 적용됨) 밖에 둔다.
  // 둘을 한 그룹으로 묶어 selection·내보내기가 한 장비로 다룰 수 있게 한다.
  const noz = buildNozzles(spec);
  if (!noz) return g;
  const root = new THREE.Group();
  root.add(g);
  root.add(noz);
  root.userData.pick = { kind: 'equipment', id: spec.id };
  root.userData.spec = spec;
  noz.userData.pick = { kind: 'equipment', id: spec.id };
  noz.userData.nozzleGroup = true;   // v133 — 장비 본체 충돌 상자에서 노즐은 뺀다(linkObstacles)
  return root;
}

const EQUIP_BUILDERS = {
  header: buildHeader,
  hx: buildHX,
  pump: buildPump,
  vpump: buildVPump,
  mpump: buildMPump,
  tank: buildTank,
  stank: buildSTank,
  rtank: buildRTank,
  panel: buildPanel,
  valve: buildValve,
  bfly: buildButterfly,
  yvalve: buildYValve,
  ball: buildBall,
  check: buildCheck,
  steam_trap: buildSteamTrap,
  mov: buildMovValve,
  safety_valve: buildSafetyValve,
  bellows: buildBellows,
  elbow: buildElbow,
  tee: buildTee,
  reducer: buildReducer,
  nipple: buildNipple,
  elbow45: buildElbow45,
  cap: buildCap,
  union: buildUnion,
  socket: buildSocket,
  flow: buildFlow,
  flange: buildFlange,
  support: buildSupport,
  rack: buildPipeRack,
  gauge: buildPressureGauge,
  thermometer: buildThermometer,
};

export function buildScene(state) {
  const root = new THREE.Group();
  root.name = 'sceneRoot';
  state.equipment.forEach((spec) => root.add(buildEquipment(spec)));
  state.pipes.forEach((spec) => root.add(buildPipe(spec, state.equipment, state.pipes)));
  return root;
}
