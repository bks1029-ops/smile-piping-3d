// 이지배관 — Fusion 360 스크립트(.py) 생성기
// 씬 상태(미터)를 Fusion 360 API(내부 단위 cm)로 변환하는 자립형 스크립트를 만든다.
import { elbowBasis, dirBasis, gaugeBasis, equipNozzles, NOZZLE_TYPES, rollBasis, HANDLE_TYPES, FLANGE_MATE_TYPES, handleRotOf, flangeOd, flangeTh, equipBasis, gaugeHeadParts, gaugeScaleOf, nippleThreadOf, flexibleLen, pumpTypeOf } from './store.js?v=150';

// 수직(axis: 'y')으로 세운 부속의 로컬 축 → 월드 축 (행 우선 3×3).
// rot은 세워진 채로 수직축 둘레로 핸들 방향을 돌린다 (웹앱 buildEquipment와 같은 규칙).
function verticalMatrix(rot) {
  const b = dirBasis([0, 1, 0]);
  const th = (Number(rot) || 0) * Math.PI / 180;
  const round6 = (v) => Math.round(v * 1e6) / 1e6;
  if (!th) return b.map(round6);
  const c = Math.cos(th);
  const s = Math.sin(th);
  const r0 = [b[0], b[1], b[2]];
  const r2 = [b[6], b[7], b[8]];
  return [
    c * r0[0] + s * r2[0], c * r0[1] + s * r2[1], c * r0[2] + s * r2[2],
    b[3], b[4], b[5],
    -s * r0[0] + c * r2[0], -s * r0[1] + c * r2[1], -s * r0[2] + c * r2[2],
  ].map(round6);
}

function pyString(text) {
  // JSON을 파이썬 raw 삼중 문자열로 안전하게 담기
  const safe = String(text).replace(/'''/g, '\\u0027\\u0027\\u0027');
  return "r'''" + safe + "'''";
}

export function buildFusionScript(state) {
  const scene = {
    name: state.name || '이지배관 도면',
    equipment: state.equipment.map((e) => {
      const item = {
        type: e.type, name: e.name, x: e.x, y: e.y, z: e.z,
        w: e.w, h: e.h, d: e.d, rot: e.rot, axis: e.axis || null,
        bore1: e.bore1 || null, bore2: e.bore2 || null,
        conn: e.conn === 'forged' ? 'forged' : 'flange',
        // 펌프 모양(v122) — 퓨전360도 같은 모양으로 그린다.
        pumpType: e.type === 'pump' ? pumpTypeOf(e) : null,
        // 이 관경의 KS 10K 플랜지 외경·두께(m) — 부속 자기 플랜지도 배관 끝 플랜지와 같은 크기로.
        // (yvalve는 v69에서 HANDLE_TYPES에서 빠졌지만 플랜지 부속이므로 FLANGE_MATE_TYPES로 잡는다)
        fod: e.bore && (HANDLE_TYPES.has(e.type) || FLANGE_MATE_TYPES.has(e.type)
          || e.type === 'flange' || e.type === 'safety_valve')
          ? flangeOd(e.bore) : null,
        ft: e.bore ? flangeTh(e.bore) : null,
      };
      // 자세 — 웹앱 buildEquipment()와 **같은 함수**(store.js equipBasis)로 회전행렬을 만든다.
      //  · 기본 자세(계기 법선 · 엘보 두 다리 · 진행 방향 dir · 수직 axis:'y' · rot)
      //  · 3축 회전 — 위·아래(pitch)를 먼저, 좌·우(yaw)를 나중에(월드 Y 둘레). 순서는 extraBasis 하나로 고정.
      //  행 우선 3×3의 각 열 = 로컬 X·Y·Z가 향하는 월드 방향.
      item.rmat = equipBasis(e).map((v) => Math.round(v * 1e6) / 1e6);
      // 엘보·배관 끝 부속은 방향 벡터도 함께 넘긴다(스크립트 안에서 참고·디버깅용).
      if (e.type === 'elbow' || e.type === 'elbow45') {
        item.bore = e.bore || e.bore1 || '100A';
        if (Array.isArray(e.inDir) && Array.isArray(e.outDir)) {
          item.inDir = e.inDir;
          item.outDir = e.outDir;
        }
      }
      if (Array.isArray(e.dir) && e.dir.length === 3) item.dir = e.dir;
      // 니쁠 나사산 양쪽/한쪽 — 퓨전360에도 같은 형상으로 그린다(v96)
      if (e.type === 'nipple') item.nippleThread = nippleThreadOf(e);
      // 계기(압력계·온도계)의 배관 바깥 법선 — 압력계가 옆면/윗면 부착을 구분해 다이얼을 세운다(v94)
      if ((e.type === 'gauge' || e.type === 'thermometer') && Array.isArray(e.normal)) item.normal = e.normal;
      // 계기 헤드(다이얼) 배치 — 웹앱 buildPressureGauge/buildThermometer와 **같은 함수**
      // (store.js gaugeHeadParts)로 뽑은 최종 로컬 좌표. headRot 만큼 돌린 결과가 그대로 담긴다(v95).
      if (e.type === 'gauge' || e.type === 'thermometer') {
        const hl = gaugeHeadParts(e);
        item.gaugeLayout = {
          top: !!hl.top, thermo: !!hl.thermo, k: gaugeScaleOf(e), R: hl.dialR,
          headRot: hl.headRot, pivot: hl.pivot, dial: hl.dial, normal: hl.normal,
          neck: hl.neck, valve: hl.valve, lever: hl.lever,
        };
      }
      if (e.mount === 'side') item.mount = 'side';   // v147 — 외벽 용접 소켓·니쁠
      if (e.type === 'socket') item.bore = e.bore || '25A';
      if (e.yaw) item.yaw = e.yaw;
      if (e.pitch) item.pitch = e.pitch;
      if (e.roll) item.roll = handleRotOf(e);
      // 플렉시블 조인트 — 관경·표준 면간거리(m)를 넘겨 .py가 웹앱과 같은 실치수로 그린다(v97)
      if (e.type === 'bellows') {
        item.bore = e.bore || '100A';
        item.flexLen = flexibleLen(e.bore);
      }
      // 스팀트랩·MOV 밸브(v145) — 구동부 스타일·구동기 색을 .py에도 넘긴다
      if (e.type === 'steam_trap') item.bore = e.bore || '100A';
      if (e.type === 'mov') {
        item.bore = e.bore || '100A';
        item.movStyle = e.movStyle === 'motor' ? 'motor' : 'diaphragm';
        item.actColor = e.actColor || '#1f5fd0';
      }
      // 노즐 — 웹앱과 **같은 끝점 좌표**를 넘겨 Fusion에도 같은 자리에 목·플랜지가 생긴다.
      // 노즐을 쓰는 장비는 빈 목록이라도 넣어, 각 타입 빌더의 고정 노즐은 그리지 않게 한다.
      if (NOZZLE_TYPES.has(e.type)) {
        item.nozzles = equipNozzles(e).map((n) => ({
          dir: n.dir, bore: n.bore, r: n.r,
          fod: flangeOd(n.bore),          // 노즐 판도 배관 끝 플랜지와 같은 KS 10K 외경
          conn: n.conn || 'flange',       // flange | socket — 소켓이면 판 없이 보스만 (v93)
          base: [n.base.x, n.base.y, n.base.z],
          tip: [n.tip.x, n.tip.y, n.tip.z],
          axis: [n.axis.x, n.axis.y, n.axis.z],
        }));
      }
      return item;
    }),
    pipes: state.pipes.map((p) => ({
      name: p.name, bore: p.bore, material: p.material,
      conn: p.conn === 'none' ? 'none' : (p.conn === 'forged' ? 'forged' : 'flange'),
      points: p.points.map((pt) => ({ x: pt.x, y: pt.y, z: pt.z })),
    })),
  };
  const jsonText = JSON.stringify(scene, null, 1);
  const counts = `장비 ${state.equipment.length}개 · 배관 ${state.pipes.length}개`;

  return `# -*- coding: utf-8 -*-
# =============================================================================
#  이지배관 → Autodesk Fusion 360 자동 생성 스크립트
#  생성: 이지배관 3D 배관 앱 · ${counts}
#
#  사용법
#   1) Fusion 360 실행 → 도구(Tools) → 스크립트 및 추가기능(Scripts and Add-Ins)
#   2) 스크립트 탭 → 생성(Create) → 스크립트(Script)
#   3) 언어: Python, 이름: EasyPipe 로 만든 뒤,
#      생성된 폴더의 EasyPipe.py 를 이 파일로 덮어쓰기
#   4) 스크립트 목록에서 선택 → 실행(Run)
#
#  좌표: 웹앱의 1m = Fusion 100cm(내부 단위). Fusion 화면 단위는 mm로 맞춰 두면
#        편합니다. 장비는 박스/원통, 배관은 원통(파이프)+짧은 원통(엘보)으로 생성됩니다.
# =============================================================================
import adsk.core
import adsk.fusion
import traceback
import math
import json

SCENE_JSON = ${pyString(jsonText)}

# 웹앱 단위(m) → Fusion 내부 단위(cm)
S = 100.0


def _to_fusion(p):
    """웹앱 (x, y=높이, z) → Fusion (x, y, z=높이), m → cm"""
    return (p[0] * S, p[2] * S, p[1] * S)


def _norm(v):
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if l < 1e-9:
        return (0.0, 0.0, 1.0)
    return (v[0] / l, v[1] / l, v[2] / l)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def add_cylinder(comp, a, b, radius, name):
    """a, b: 웹앱 좌표(m). 두 점을 잇는 원통 바디를 만든다."""
    fa = _to_fusion(a)
    fb = _to_fusion(b)
    dx = fb[0] - fa[0]
    dy = fb[1] - fa[1]
    dz = fb[2] - fa[2]
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    if length < 1e-2 or radius * S < 1e-2:
        return None
    sk = comp.sketches.add(comp.xYConstructionPlane)
    sk.name = ('SK_' + name)[:30]
    sk.sketchCurves.sketchCircles.addByCenterRadius(
        adsk.core.Point3D.create(0, 0, 0), radius * S)
    prof = sk.profiles.item(0)
    if prof is None:
        return None
    ext_in = comp.features.extrudeFeatures.createInput(
        prof, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    ext_in.setDistanceExtent(False, adsk.core.ValueInput.createByReal(length))
    body = comp.features.extrudeFeatures.add(ext_in).bodies.item(0)
    body.name = name
    z = _norm((dx, dy, dz))
    up = (0.0, 0.0, 1.0) if abs(z[2]) < 0.9 else (1.0, 0.0, 0.0)
    x = _norm(_cross(up, z))
    y = _cross(z, x)
    m = adsk.core.Matrix3D.create()
    m.setWithCoordinateSystem(
        adsk.core.Point3D.create(fa[0], fa[1], fa[2]),
        adsk.core.Vector3D.create(x[0], x[1], x[2]),
        adsk.core.Vector3D.create(y[0], y[1], y[2]),
        adsk.core.Vector3D.create(z[0], z[1], z[2]))
    body.transform(m)
    return body


def add_box(comp, cx, cy, cz, w, h, d, rot, name, rmat=None):
    """바닥 중심 (cx, cy, cz), 크기 w(가로) x h(높이) x d(깊이), rot 도(deg).
    rmat: 배관 축 정렬 행렬(행 우선 3x3). 주어지면 rot 대신 이 축으로 돌린다."""
    if w * S < 1e-2 or h * S < 1e-2 or d * S < 1e-2:
        return None
    sk = comp.sketches.add(comp.xYConstructionPlane)
    sk.name = ('SK_' + name)[:30]
    lines = sk.sketchCurves.sketchLines
    lines.addTwoPointRectangle(
        adsk.core.Point3D.create(-w * S / 2.0, -d * S / 2.0, 0),
        adsk.core.Point3D.create(w * S / 2.0, d * S / 2.0, 0))
    prof = sk.profiles.item(0)
    if prof is None:
        return None
    ext_in = comp.features.extrudeFeatures.createInput(
        prof, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    ext_in.setDistanceExtent(False, adsk.core.ValueInput.createByReal(h * S))
    body = comp.features.extrudeFeatures.add(ext_in).bodies.item(0)
    body.name = name
    if rmat:
        # 로컬 X·Y·Z 축을 웹앱 (x, y=높이, z) → Fusion (x, 높이, z) 로 옮긴다.
        xaxis = (rmat[0], rmat[6], rmat[3])
        yaxis = (rmat[1], rmat[7], rmat[4])
        zaxis = (rmat[2], rmat[8], rmat[5])
    else:
        th = math.radians(rot or 0)
        xaxis = (math.cos(th), -math.sin(th), 0.0)
        zaxis = (0.0, 0.0, 1.0)
        yaxis = _cross(zaxis, xaxis)
    m = adsk.core.Matrix3D.create()
    m.setWithCoordinateSystem(
        adsk.core.Point3D.create(cx * S, cz * S, cy * S),
        adsk.core.Vector3D.create(xaxis[0], xaxis[1], xaxis[2]),
        adsk.core.Vector3D.create(yaxis[0], yaxis[1], yaxis[2]),
        adsk.core.Vector3D.create(zaxis[0], zaxis[1], zaxis[2]))
    body.transform(m)
    return body


def local_to_world(e, local):
    """장비 회전(엘보는 rmat, 나머지는 rot)까지 반영한 로컬 좌표 → 웹앱 좌표"""
    lx, ly, lz = local
    m = e.get('rmat')
    if m:
        return (e['x'] + m[0] * lx + m[1] * ly + m[2] * lz,
                e['y'] + m[3] * lx + m[4] * ly + m[5] * lz,
                e['z'] + m[6] * lx + m[7] * ly + m[8] * lz)
    th = math.radians(e.get('rot', 0) or 0)
    c = math.cos(th)
    s = math.sin(th)
    return (e['x'] + lx * c + lz * s,
            e['y'] + ly,
            e['z'] - lx * s + lz * c)


def forged(e):
    """단조형(소켓웰드·나사식) 접합인가 — 플랜지 원판 대신 소켓 보스를 만든다."""
    return (e or {}).get('conn') == 'forged'


def socket_boss(comp, e, tag, pos, axis, r, sc=(1.0, 1.0, 1.0)):
    """부속 로컬 접합면(pos)에 소켓 보스 3개 바디를 만든다.
    axis: 배관이 빠져나가는 바깥 방향(로컬), r: 관·바디 외경 반지름,
    sc: 부속 배율(가로·높이·폭). 칼라(소켓 몸통) + 육각 조임부 + 가는 목 순서."""
    made = 0
    ax = _norm(axis)
    sxx, syy, szz = sc

    def P(t):
        return local_to_world(e, ((pos[0] + ax[0] * t) * sxx,
                                  (pos[1] + ax[1] * t) * syy,
                                  (pos[2] + ax[2] * t) * szz))

    if add_cylinder(comp, P(-0.024), P(0.026), r * 1.5, tag + '_Socket'):
        made += 1
    if add_cylinder(comp, P(0.012), P(0.04), r * 1.62, tag + '_Hex'):
        made += 1
    if add_cylinder(comp, P(-0.062), P(-0.032), r * 1.16, tag + '_Neck'):
        made += 1
    return made


BORES = {
    '15A': 0.0217, '20A': 0.0272, '25A': 0.0340, '32A': 0.0427, '40A': 0.0486,
    '50A': 0.0605, '65A': 0.0763, '80A': 0.0891, '100A': 0.1143, '125A': 0.1398,
    '150A': 0.1652, '200A': 0.2163, '250A': 0.2674, '300A': 0.3185, '350A': 0.3556,
    '400A': 0.4064, '450A': 0.4572, '500A': 0.5080, '550A': 0.5588, '600A': 0.6096,
}
JACKET = {'insulated': 0.035}
# KS B 1522 / ASME B16.9 롱엘보(LR) 중심~끝(m) — 90° face. 45°는 이 값 x tan(22.5°).
# 웹앱 store.js ELBOW_FACE와 같은 표다 (200A(8") = 304.8mm).
ELBOW_FACE = {
    '15A': 0.0381, '20A': 0.0381, '25A': 0.0381, '32A': 0.0476, '40A': 0.0572,
    '50A': 0.0762, '65A': 0.0953, '80A': 0.1143, '100A': 0.1524, '125A': 0.1905,
    '150A': 0.2286, '200A': 0.3048, '250A': 0.3810, '300A': 0.4572, '350A': 0.5334,
    '400A': 0.6096, '450A': 0.6858, '500A': 0.7620, '550A': 0.8382, '600A': 0.9144,
}
# 45° LR 엘보 중심~끝(B) · 티 중심~끝(C) · 레듀샤 전체 길이(H, 큰 관경 기준) — 웹앱과 같은 표
ELBOW45_FACE = {
    '15A': 0.0159, '20A': 0.0190, '25A': 0.0222, '32A': 0.0254, '40A': 0.0286,
    '50A': 0.0349, '65A': 0.0445, '80A': 0.0508, '100A': 0.0635, '125A': 0.0794,
    '150A': 0.0953, '200A': 0.1270, '250A': 0.1588, '300A': 0.1905, '350A': 0.2223,
    '400A': 0.2540, '450A': 0.2858, '500A': 0.3175, '550A': 0.3429, '600A': 0.3810,
}
TEE_C = {
    '15A': 0.0254, '20A': 0.0286, '25A': 0.0381, '32A': 0.0476, '40A': 0.0572,
    '50A': 0.0635, '65A': 0.0762, '80A': 0.0857, '100A': 0.1048, '125A': 0.1238,
    '150A': 0.1429, '200A': 0.1778, '250A': 0.2159, '300A': 0.2540, '350A': 0.2794,
    '400A': 0.3048, '450A': 0.3429, '500A': 0.3810, '550A': 0.4191, '600A': 0.4318,
}
# 엔드캡 전체 길이 E(m) — KS B 1522 / ASME B16.9 (store.js CAP_DIMS와 같은 값, v99)
CAP_DIMS = {
    '15A': 0.025, '20A': 0.025, '25A': 0.038, '32A': 0.038, '40A': 0.038,
    '50A': 0.038, '65A': 0.038, '80A': 0.051, '100A': 0.064, '125A': 0.076,
    '150A': 0.089, '200A': 0.102, '250A': 0.127, '300A': 0.152, '350A': 0.165,
    '400A': 0.178, '450A': 0.203, '500A': 0.216, '550A': 0.229, '600A': 0.254,
}
# 이경 티 분기 중심~끝 M — ASME B16.9 Table 6.1-8 (store.js TEE_M과 같은 값)
TEE_M = {
    '50A×40A': 0.060, '50A×32A': 0.057, '50A×25A': 0.051, '50A×20A': 0.044,
    '65A×50A': 0.070, '65A×40A': 0.067, '65A×32A': 0.064, '65A×25A': 0.057,
    '80A×65A': 0.083, '80A×50A': 0.076, '80A×40A': 0.073, '80A×32A': 0.070,
    '100A×80A': 0.098, '100A×65A': 0.095, '100A×50A': 0.089, '100A×40A': 0.086,
    '125A×100A': 0.117, '125A×80A': 0.111, '125A×65A': 0.108, '125A×50A': 0.105,
    '150A×125A': 0.137, '150A×100A': 0.130, '150A×80A': 0.124, '150A×65A': 0.121,
    '200A×150A': 0.168, '200A×125A': 0.162, '200A×100A': 0.156,
    '250A×200A': 0.203, '250A×150A': 0.194, '250A×125A': 0.191, '250A×100A': 0.184,
    '300A×250A': 0.241, '300A×200A': 0.229, '300A×150A': 0.219, '300A×125A': 0.216,
    '350A×300A': 0.270, '350A×250A': 0.257, '350A×200A': 0.248, '350A×150A': 0.238,
    '400A×300A': 0.295, '400A×250A': 0.283, '400A×200A': 0.273, '400A×150A': 0.264,
    '450A×400A': 0.330, '450A×350A': 0.330, '450A×300A': 0.321, '450A×250A': 0.308, '450A×200A': 0.298,
    '500A×450A': 0.368, '500A×400A': 0.356, '500A×350A': 0.356, '500A×300A': 0.346, '500A×250A': 0.333, '500A×200A': 0.324,
    '550A×500A': 0.406, '550A×450A': 0.394, '550A×400A': 0.381, '550A×350A': 0.381, '550A×300A': 0.371, '550A×250A': 0.359,
    '600A×450A': 0.419, '600A×400A': 0.406, '600A×350A': 0.406, '600A×300A': 0.397, '600A×250A': 0.384,
}
REDUCER_H = {
    '15A': 0.0381, '20A': 0.0381, '25A': 0.0508, '32A': 0.0508, '40A': 0.0635,
    '50A': 0.0762, '65A': 0.0889, '80A': 0.0889, '100A': 0.1016, '125A': 0.1270,
    '150A': 0.1397, '200A': 0.1524, '250A': 0.1778, '300A': 0.2032, '350A': 0.3302,
    '400A': 0.3556, '450A': 0.3810, '500A': 0.5080, '550A': 0.5080, '600A': 0.5080,
}


def build_nozzles(comp, e, tag):
    """장비 노즐 — 웹앱 store.js equipNozzles()가 계산한 끝점(base → tip)으로
    목(neck)과 플랜지 원판을 만든다. tip이 바로 배관이 시작되는 접합면이다."""
    made = 0
    for nz in (e.get('nozzles') or []):
        r = nz.get('r') or 0.05
        base = nz.get('base')
        tip = nz.get('tip')
        if not base or not tip:
            continue
        dx = tip[0] - base[0]
        dy = tip[1] - base[1]
        dz = tip[2] - base[2]
        length = math.sqrt(dx * dx + dy * dy + dz * dz)
        if length < 0.02:
            continue
        fl = min(0.035, length * 0.4)
        u = (dx / length, dy / length, dz / length)
        neck_end = (tip[0] - u[0] * fl, tip[1] - u[1] * fl, tip[2] - u[2] * fl)
        dr = nz.get('dir', 'x')
        # v133 — 용접(맞대기) 노즐: 플랜지·소켓 없이 배관과 같은 외경의 직관 스텁 + 끝단 얇은 용접 비드
        if nz.get('conn') == 'weld':
            if add_cylinder(comp, base, tip, r, tag + '_NozWeld_' + dr):
                made += 1
            bw = max(0.004, min(0.012, length * 0.1))
            bead_a = (tip[0] - u[0] * bw, tip[1] - u[1] * bw, tip[2] - u[2] * bw)
            if add_cylinder(comp, bead_a, tip, r * 1.12, tag + '_NozWeldBead_' + dr):
                made += 1
            continue
        if add_cylinder(comp, base, neck_end, r, tag + '_Noz_' + dr):
            made += 1
        # 플랜지 판 반지름 — 웹앱과 같은 KS 10K 표(fod). 없으면 예전처럼 노즐 외경의 1.55배.
        fr = (float(nz.get('fod')) / 2.0) if nz.get('fod') else r * 1.55
        # 소켓(니쁠) 연결 — 판 없이 소켓 보스만 올린다(웹앱 buildNozzles와 같은 규칙, v93)
        if nz.get('conn') == 'socket':
            fr = r * 1.35
            bl = min(0.05, max(0.018, length * 0.32))
            boss_a = (tip[0] - u[0] * bl, tip[1] - u[1] * bl, tip[2] - u[2] * bl)
            if add_cylinder(comp, boss_a, tip, fr, tag + '_NozSocket_' + dr):
                made += 1
            continue
        if add_cylinder(comp, neck_end, tip, fr, tag + '_NozFlg_' + dr):
            made += 1
    return made


def build_header(comp, e, tag):
    """스팀/배관 헤더 — 가로 원통 분배기 + 볼트 플랜지 + 새들 지지 프레임"""
    made = 0
    L = max(0.6, e.get('w', 2.4))
    dia = max(0.15, e.get('h', 0.4))
    R = dia / 2.0
    stand = max(0.3, min(1.2, dia * 1.5))
    cy = stand + R
    rot = e.get('rot', 0)
    if add_cylinder(comp, local_to_world(e, (-L / 2, cy, 0)),
                    local_to_world(e, (L / 2, cy, 0)), R, tag + '_Shell'):
        made += 1
    for sx in (-1, 1):
        if add_cylinder(comp, local_to_world(e, (sx * L / 2, cy, 0)),
                        local_to_world(e, (sx * (L / 2 + R * 0.5), cy, 0)), R * 0.92, tag + '_Head'):
            made += 1
    # 원통을 나누는 볼트 플랜지 2쌍
    for f in (-0.3, 0.3):
        for sx in (-1, 1):
            a = L * f + sx * 0.01
            b = L * f + sx * 0.04
            if add_cylinder(comp, local_to_world(e, (a, cy, 0)),
                            local_to_world(e, (b, cy, 0)), R * 1.18, tag + '_Flange'):
                made += 1
    # 상부 노즐 3개 (수직 분기관 자리) + 플랜지 — 노즐 목록이 오면 build_nozzles가 그린다
    if e.get('nozzles') is None:
        for f in (-0.32, 0.0, 0.32):
            x = L * f
            if add_cylinder(comp, local_to_world(e, (x, cy + R, 0)),
                            local_to_world(e, (x, cy + R + 0.14, 0)), R * 0.34, tag + '_Nozzle'):
                made += 1
            if add_cylinder(comp, local_to_world(e, (x, cy + R + 0.12, 0)),
                            local_to_world(e, (x, cy + R + 0.17, 0)), R * 0.46, tag + '_NozzleFlange'):
                made += 1
        # 하부 드레인
        for f in (-0.18, 0.18):
            if add_cylinder(comp, local_to_world(e, (L * f, cy - R, 0)),
                            local_to_world(e, (L * f, cy - R - 0.14, 0)), 0.035, tag + '_Drain'):
                made += 1
    # 새들 지지 프레임
    for f in (-0.3, 0.3):
        w = local_to_world(e, (L * f, 0, 0))
        if add_box(comp, w[0], w[1], w[2], 0.08, stand, R * 2.2, rot, tag + '_Saddle'):
            made += 1
    return made


def build_heat_exchanger(comp, e, tag):
    """열교환기(쉘앤튜브) — 현장 사진(2026-11-25) 형상.
    쉘 양끝 볼트 체결 바디 플랜지 2쌍 + 둥근 접시형 경판(여러 단 원판 근사) + 사각 새들 2개와
    가로 보강 바. 노즐은 자유 목록(nozzles)으로 build_nozzles가 그린다 — 위치·방향·개수·관경 자유."""
    made = 0
    L = max(0.6, e.get('w', 3.0))
    dia = max(0.2, e.get('h', 0.75))
    R = dia / 2.0
    leg = max(0.22, min(0.55, dia * 0.62))
    cy = leg + R
    body_len = max(0.3, L * 0.58)
    ft = min(0.09, max(0.04, R * 0.18))            # 플랜지 한 장 두께
    fr = R * 1.2                                    # 플랜지 반지름
    head_len = max(0.06, min(body_len * 0.2, R * 0.85))
    head_r = R * 0.86
    cap_d = head_r * 0.6                            # 둥근 경판 깊이
    saddle_x = body_len * 0.31
    rot = e.get('rot', 0)

    def W(x, y, z):
        return local_to_world(e, (x, y, z))

    # 쉘
    if add_cylinder(comp, W(-body_len / 2, cy, 0), W(body_len / 2, cy, 0), R, tag + '_Shell'):
        made += 1
    for sx in (-1, 1):
        face = sx * body_len / 2.0
        # 바디 플랜지 2쌍
        if add_cylinder(comp, W(face, cy, 0), W(face + sx * ft, cy, 0), fr, tag + '_FlangeA'):
            made += 1
        if add_cylinder(comp, W(face + sx * (ft + 0.008), cy, 0),
                        W(face + sx * (ft * 2 + 0.008), cy, 0), fr * 0.965, tag + '_FlangeB'):
            made += 1
        # 둘레 볼트 10개 (스터드)
        ring = fr * 0.9
        for i in range(10):
            a = 2 * math.pi * i / 10 + 0.2
            by = cy + math.cos(a) * ring
            bz = math.sin(a) * ring
            if add_cylinder(comp, W(face + sx * ft * 0.2, by, bz),
                            W(face + sx * ft * 1.0, by, bz),
                            max(0.008, ft * 0.16), tag + '_Bolt'):
                made += 1
        # 경판(채널) 원통
        hs = face + sx * ft * 2
        he = hs + sx * head_len
        if add_cylinder(comp, W(hs, cy, 0), W(he, cy, 0), head_r, tag + '_Head'):
            made += 1
        # 둥근 접시형 경판 — 3단 원판으로 근사
        for k in range(3):
            t0 = cap_d * (0.16 + 0.28 * k)
            t1 = t0 + cap_d * 0.24
            rr = head_r * (0.9 - 0.26 * k)
            if add_cylinder(comp, W(he + sx * t0, cy, 0), W(he + sx * t1, cy, 0), rr, tag + '_Cap'):
                made += 1

    # 새들 지지대 — 사각 기둥 2개 + 가로 보강 바 + 바닥 보
    post_w = max(0.1, min(0.26, R * 0.55))
    post_d = dia * 0.88
    post_h = leg - 0.05
    tie_h = max(0.07, leg * 0.18)
    for sx in (-1, 1):
        x = sx * saddle_x
        p = W(x, 0, 0)
        if add_box(comp, p[0], p[1], p[2], post_w * 2.1, 0.05, post_d * 1.24, rot, tag + '_SaddleBase'):
            made += 1
        p = W(x, 0.05, 0)
        if add_box(comp, p[0], p[1], p[2], post_w, post_h, post_d, rot, tag + '_SaddlePost'):
            made += 1
        p = W(x, leg - 0.04, 0)
        if add_box(comp, p[0], p[1], p[2], post_w * 1.2, 0.04, post_d * 1.04, rot, tag + '_SaddleTop'):
            made += 1
    p = W(0, leg * 0.42 - tie_h / 2, 0)
    if add_box(comp, p[0], p[1], p[2], saddle_x * 2 - post_w * 0.5, tie_h, post_w * 0.7, rot, tag + '_SaddleTie'):
        made += 1
    for sz in (-1, 1):
        p = W(0, 0, sz * post_d * 0.5)
        if add_box(comp, p[0], p[1], p[2], saddle_x * 2 + post_w * 2.1, 0.055,
                   max(0.07, post_d * 0.12), rot, tag + '_BaseBar'):
            made += 1
    return made


def build_pump(comp, e, tag):
    """원심펌프 — 모양(pumpType: vertical/horizontal/side)별 근사 형상 (v122).
    웹 builders.js 와 같은 로컬 좌표·배율을 쓴다(퓨전 내보내기도 같은 모양으로 보이게).
    노즐 목록이 있으면 목·플랜지는 build_nozzles() 가 그린다."""
    pt = e.get('pumpType') or 'side'
    if pt == 'vertical':
        return build_pump_vertical(comp, e, tag)
    if pt == 'horizontal':
        return build_pump_horizontal(comp, e, tag)
    return build_pump_side(comp, e, tag)


def build_pump_vertical(comp, e, tag):
    """입형 다단 인라인(그룬포스 CR형) — 발판 · 하부 헤드 · 다단 슬리브 · 상부 수직 모터"""
    made = 0
    sx, sy, sz = _scaled(e, 0.44, 1.12, 0.44)
    rot = e.get('rot', 0)

    def P(lx, ly, lz):
        return local_to_world(e, (lx * sx, ly * sy, lz * sz))

    p = P(0, 0, 0)
    if add_box(comp, p[0], p[1], p[2], 0.30 * sx, 0.03 * sy, 0.30 * sz, rot, tag + '_Base'):
        made += 1
    if add_cylinder(comp, P(0, 0.03, 0), P(0, 0.19, 0), 0.11 * sx, tag + '_Head'):
        made += 1
    if add_cylinder(comp, P(0, 0.21, 0), P(0, 0.60, 0), 0.086 * sx, tag + '_Stack'):
        made += 1
    if add_cylinder(comp, P(0, 0.60, 0), P(0, 0.70, 0), 0.075 * sx, tag + '_Stool'):
        made += 1
    if add_cylinder(comp, P(0, 0.70, 0), P(0, 1.06, 0), 0.098 * sx, tag + '_Motor'):
        made += 1
    if add_cylinder(comp, P(0, 1.06, 0), P(0, 1.12, 0), 0.062 * sx, tag + '_FanCap'):
        made += 1
    tb = P(0, 0.84, 0.112)
    if add_box(comp, tb[0], tb[1], tb[2], 0.085 * sx, 0.075 * sy, 0.06 * sz, rot, tag + '_TerminalBox'):
        made += 1
    return made


def build_pump_horizontal(comp, e, tag):
    """횡형 엔드석션(KSB 에타놈형) — 베이스 · 앞 볼류트 · 커플링 가드 · 뒤쪽 수평 모터"""
    made = 0
    sx, sy, sz = _scaled(e, 1.15, 0.85, 0.6)
    rot = e.get('rot', 0)

    def P(lx, ly, lz):
        return local_to_world(e, (lx * sx, ly * sy, lz * sz))

    p = P(0.25, 0, 0)
    if add_box(comp, p[0], p[1], p[2], 1.58 * sx, 0.075 * sy, 0.40 * sz, rot, tag + '_Base'):
        made += 1
    if add_cylinder(comp, P(-0.41, 0.40, 0), P(-0.11, 0.40, 0), 0.24 * sx, tag + '_Casing'):
        made += 1
    if add_cylinder(comp, P(-0.10, 0.40, 0), P(0.10, 0.40, 0), 0.07 * sx, tag + '_BearingBracket'):
        made += 1
    cg = P(0.19, 0.40, 0)
    if add_box(comp, cg[0], cg[1], cg[2], 0.20 * sx, 0.19 * sy, 0.20 * sz, rot, tag + '_CouplingGuard'):
        made += 1
    if add_cylinder(comp, P(0.34, 0.40, 0), P(0.92, 0.40, 0), 0.165 * sx, tag + '_Motor'):
        made += 1
    tb = P(0.60, 0.78, 0)
    if add_box(comp, tb[0], tb[1], tb[2], 0.20 * sx, 0.12 * sy, 0.16 * sz, rot, tag + '_TerminalBox'):
        made += 1
    return made


def build_pump_side(comp, e, tag):
    made = 0
    sx = e.get('w', 1.15) / 1.15
    sy = e.get('h', 0.85) / 0.85
    sz = e.get('d', 0.6) / 0.6
    rs = (sx + sy + sz) / 3.0
    rot = e.get('rot', 0)

    def L(lx, ly, lz):
        return local_to_world(e, (lx * sx, ly * sy, lz * sz))

    # 베이스
    base = L(0.02, 0, 0)
    if add_box(comp, base[0], base[1], base[2], 1.08 * sx, 0.12 * sy, 0.5 * sz, rot, tag + '_Base'):
        made += 1
    # 볼류트 케이싱 (축 Z)
    if add_cylinder(comp, L(0.12, 0.42, -0.15), L(0.12, 0.42, 0.2), 0.24 * rs, tag + '_Casing'):
        made += 1
    # 모터
    if add_cylinder(comp, L(0.6, 0.42, 0), L(1.02, 0.42, 0), 0.165 * rs, tag + '_Motor'):
        made += 1
    # 토출·흡입 노즐 — 노즐 목록이 오면 build_nozzles가 그린다
    if e.get('nozzles') is None:
        if add_cylinder(comp, L(0.12, 0.42, 0), L(0.12, 0.74, 0), 0.085 * rs, tag + '_Discharge'):
            made += 1
        if add_cylinder(comp, L(0.12, 0.42, 0.15), L(0.12, 0.42, 0.4), 0.11 * rs, tag + '_Suction'):
            made += 1
    return made


def build_tank(comp, e, tag):
    r = max(0.15, e.get('w', 0.6) / 2.0)
    h = max(0.2, e.get('h', 0.9))
    if add_cylinder(comp, local_to_world(e, (0, 0, 0)), local_to_world(e, (0, h, 0)), r, tag + '_Shell'):
        return 1
    return 0


def build_panel(comp, e, tag):
    p = local_to_world(e, (0, 0, 0))
    if add_box(comp, p[0], p[1], p[2], e.get('w', 1.2), e.get('h', 2.0), e.get('d', 0.7),
               e.get('rot', 0), tag + '_Cabinet'):
        return 1
    return 0


def build_valve(comp, e, tag):
    """게이트밸브 — 몸체·플랜지·스템·핸드휠.
    기본 치수(0.264 × 0.58 × 0.3)는 100A 배관 기준이라, sx = 몸체 지름·면간거리(관경 비례),
    sy = 스템·핸들 높이(대구경에서 덜 솟게) 로 나눠 배율을 잡는다. 웹앱 builders.js와 같은 비율."""
    made = 0
    sx = e.get('w', 0.264) / 0.264
    sy = e.get('h', 0.58) / 0.58
    sz = e.get('d', 0.3) / 0.3

    def P(lx, ly, lz):
        # local_to_world 가 장비 회전(rot)을 적용하므로 로컬 좌표로 전달한다
        return local_to_world(e, (lx * sx, ly * sy, lz * sz))

    def on_axis(dist, ly):
        return P(dist, ly, 0)

    # 몸체
    if add_cylinder(comp, on_axis(-0.08, 0), on_axis(0.08, 0), 0.085 * sx, tag + '_Body'):
        made += 1
    # 플랜지 2개 (단조형이면 소켓 보스)
    for d in (-1, 1):
        if forged(e):
            made += socket_boss(comp, e, tag, (d * 0.1, 0, 0), (d, 0, 0), 0.085 * sx, (sx, sy, sz))
        elif add_cylinder(comp, on_axis(d * 0.085, 0), on_axis(d * 0.125, 0), flange_radius(e, 0.13 * sx), tag + '_Flange'):
            made += 1
    # 보닛 + 스템
    if add_cylinder(comp, P(0, 0.04, 0), P(0, 0.32, 0), 0.045 * sx, tag + '_Stem'):
        made += 1
    # 핸드휠 (원판)
    if add_cylinder(comp, P(0, 0.38, 0), P(0, 0.41, 0), 0.17 * sx, tag + '_Handwheel'):
        made += 1
    return made


def build_safety_valve(comp, e, tag):
    """안전·감압밸브 — 하부 입구 플랜지 → 둥근 보울(몸통) + 측면 토출 플랜지 →
    본넷 플랜지 쌍 → 원통 스프링 커버 → 캡 + 조정 나사 (웹앱 safetyDims와 같은 배치·v94)"""
    made = 0
    sx, sy, sz = _scaled(e, 0.22, 0.52, 0.22)
    H = max(0.22, e.get('h', 0.52))
    od = max(0.02, (e.get('fod') or 0.31) / 2.0 * 1.4)      # 대략적인 배관 외경

    def P(lx, ly, lz):
        return local_to_world(e, (lx * sx, ly * sy, lz * sz))

    T = e.get('ft') or 0.016
    Rf = (e.get('fod') or 0.31) / 2.0
    Rb = max(0.042, min(H * 0.34, od * 0.95))
    yBot = -H / 2.0
    neckTop = yBot + T + max(0.018, Rb * 0.42)
    yb = neckTop + Rb * 0.85
    bowlTop = neckTop + Rb * 1.7
    bonnetT = T * 0.9
    bonnetTop = bowlTop + bonnetT * 2 + 0.006
    capH = max(0.042, H * 0.16)
    yCap = H / 2.0 - capH
    springR = max(0.03, Rb * 0.62)
    xOut = Rb + 0.045 + T

    # ① 입구 플랜지 (바깥면 = −H/2) + 목
    if add_cylinder(comp, P(0, yBot, 0), P(0, yBot + T, 0), Rf, tag + '_InletFlange'):
        made += 1
    if add_cylinder(comp, P(0, yBot + T, 0), P(0, neckTop, 0), od * 0.62, tag + '_Neck'):
        made += 1
    # ② 보울 — 둥근 주물 몸통(원기둥으로 근사) + 위·아래 살집
    if add_cylinder(comp, P(0, neckTop, 0), P(0, bowlTop, 0), Rb, tag + '_Bowl'):
        made += 1
    if add_cylinder(comp, P(0, yb - Rb * 0.86, 0), P(0, yb + Rb * 0.86, 0), Rb * 0.86, tag + '_BowlCore'):
        made += 1
    # ③ 측면 토출 — 옆 목 + 토출 플랜지 (바깥면 = xOut)
    if add_cylinder(comp, P(Rb * 0.35, yb, 0), P(xOut - T, yb, 0), od * 0.56, tag + '_Outlet'):
        made += 1
    if add_cylinder(comp, P(xOut - T, yb, 0), P(xOut, yb, 0), Rf, tag + '_OutletFlange'):
        made += 1
    # ④ 본넷 플랜지 쌍
    bonR = min(Rf * 0.92, Rb * 1.02)
    if add_cylinder(comp, P(0, bowlTop, 0), P(0, bowlTop + bonnetT, 0), bonR, tag + '_BonnetFlangeA'):
        made += 1
    if add_cylinder(comp, P(0, bowlTop + bonnetT + 0.006, 0), P(0, bonnetTop, 0), bonR, tag + '_BonnetFlangeB'):
        made += 1
    # ⑤ 원통 스프링 커버 + 캡 + 조정 나사
    if add_cylinder(comp, P(0, bonnetTop, 0), P(0, yCap, 0), springR, tag + '_SpringCover'):
        made += 1
    if add_cylinder(comp, P(0, yCap, 0), P(0, yCap + capH * 0.62, 0), springR * 0.96, tag + '_Cap'):
        made += 1
    if add_cylinder(comp, P(0, yCap + capH * 0.62, 0), P(0, yCap + capH, 0), springR * 0.40, tag + '_AdjustScrew'):
        made += 1
    return made


def flange_radius(e, fallback):
    """관경별 KS 10K 플랜지 반지름(m) — 웹앱 flangeK와 같은 기준(80A 0.0925 · 100A 0.105)."""
    fod = e.get('fod')
    return (float(fod) / 2.0) if fod else fallback


def _scaled(e, w0, h0, d0):
    """기본 치수 대비 배율 (웹앱에서 사용자가 바꿀 수 있음)"""
    return (max(0.05, e.get('w', w0)) / w0,
            max(0.05, e.get('h', h0)) / h0,
            max(0.05, e.get('d', d0)) / d0)


def build_vpump(comp, e, tag):
    """입형 인라인 펌프 — 하부 흡입 플랜지 · 볼류트 · 세로 모터 · 단자함"""
    made = 0
    sx, sy, sz = _scaled(e, 0.42, 0.85, 0.42)
    rot = e.get('rot', 0)

    def P(lx, ly, lz):
        return local_to_world(e, (lx * sx, ly * sy, lz * sz))

    p = P(0, 0, 0)
    if add_box(comp, p[0], p[1], p[2], 0.5 * sx, 0.06 * sy, 0.5 * sz, rot, tag + '_Base'):
        made += 1
    if add_cylinder(comp, P(0, 0.1, 0), P(0, 0.14, 0), 0.155 * sx, tag + '_SuctionFlange'):
        made += 1
    if add_cylinder(comp, P(0, 0.18, 0), P(0, 0.38, 0), 0.15 * sx, tag + '_Volute'):
        made += 1
    if add_cylinder(comp, P(0, 0.4, 0), P(0, 0.44, 0), 0.155 * sx, tag + '_DischargeFlange'):
        made += 1
    if add_cylinder(comp, P(0, 0.5, 0), P(0, 0.76, 0), 0.115 * sx, tag + '_Motor'):
        made += 1
    tb = P(-0.01, 0.6, 0.125)
    if add_box(comp, tb[0], tb[1], tb[2], 0.12 * sx, 0.1 * sy, 0.08 * sz, rot, tag + '_TerminalBox'):
        made += 1
    return made


def build_mpump(comp, e, tag):
    """입형 다단 부스터 펌프 (v98) — 스테인리스 각관 받침 프레임 · 다단 스테이지 · 검은 모터
    하부 양엄 흔입(IN)·토출(OUT)은 build_nozzles()가 equipNozzles() 자리에 그린다."""
    made = 0
    sx, sy, sz = _scaled(e, 0.62, 1.15, 0.52)
    rot = e.get('rot', 0)

    def P(lx, ly, lz):
        return local_to_world(e, (lx * sx, ly * sy, lz * sz))

    # ① 받침 프레임 — 다리 4 + 상부 사각 링
    for sxg in (-1, 1):
        for szg in (-1, 1):
            p = P(sxg * 0.26, 0.10, szg * 0.21)
            if add_box(comp, p[0], p[1], p[2], 0.042 * sx, 0.20 * sy, 0.042 * sz, rot, '%s_Leg%d%d' % (tag, sxg, szg)):
                made += 1
    for szg in (-1, 1):
        p = P(0, 0.22, szg * 0.21)
        if add_box(comp, p[0], p[1], p[2], 0.56 * sx, 0.04 * sy, 0.042 * sz, rot, '%s_RailX%d' % (tag, szg)):
            made += 1
    for sxg in (-1, 1):
        p = P(sxg * 0.26, 0.22, 0)
        if add_box(comp, p[0], p[1], p[2], 0.042 * sx, 0.04 * sy, 0.40 * sz, rot, '%s_RailZ%d' % (tag, sxg)):
            made += 1
    # ② 펌프 받침 판 · 다단 스테이지 5단 · 상단 커버
    p = P(0, 0.254, 0)
    if add_box(comp, p[0], p[1], p[2], 0.24 * sx, 0.028 * sy, 0.24 * sz, rot, tag + '_Pad'):
        made += 1
    if add_cylinder(comp, P(0, 0.27, 0), P(0, 0.37, 0), 0.105 * sx, tag + '_StageBase'):
        made += 1
    for i in range(5):
        y0 = 0.38 + i * 0.046
        if add_cylinder(comp, P(0, y0, 0), P(0, y0 + 0.042, 0), 0.095 * sx, '%s_Stage%d' % (tag, i + 1)):
            made += 1
    if add_cylinder(comp, P(0, 0.61, 0), P(0, 0.66, 0), 0.10 * sx, tag + '_StageTop'):
        made += 1
    # ③ 모터 브래킷 · 모터 · 팬 카울
    if add_cylinder(comp, P(0, 0.66, 0), P(0, 0.72, 0), 0.075 * sx, tag + '_Bracket'):
        made += 1
    if add_cylinder(comp, P(0, 0.72, 0), P(0, 1.08, 0), 0.095 * sx, tag + '_Motor'):
        made += 1
    if add_cylinder(comp, P(0, 1.08, 0), P(0, 1.14, 0), 0.09 * sx, tag + '_FanCowl'):
        made += 1
    # ④ 단자함
    p = P(0, 0.86, 0.115)
    if add_box(comp, p[0], p[1], p[2], 0.10 * sx, 0.075 * sy, 0.07 * sz, rot, tag + '_TerminalBox'):
        made += 1
    return made


def build_butterfly(comp, e, tag):
    """기어식 버터플라이 밸브 — 웨이퍼 몸체(볼트원 안쪽) · 볼트 플랜지 · 기어박스 · 핸드휠 (v93)
    웹앱 buildButterfly()와 같은 m 단위 실제 치수 — 150A에서 몸체가 판(280mm)보다
    커지지 않도록 외경을 볼트원(PCD) 안쪽으로 잡는다."""
    made = 0
    bore = e.get('bore') or '100A'
    od = BORES.get(bore, 0.1143)
    plan = od / 0.1143
    rise = plan ** 0.65
    w = max(0.09, float(e.get('w') or 0.174 * plan))
    half = w / 2.0
    T = min(float(e.get('ft') or 0.02), half * 0.45)
    R = flange_radius(e, od * 0.88)
    # 웨이퍼 몸체 외경 — 웹앱 applyBoreSize가 e.d에 넣어 둔 볼트원(PCD) 안쪽 값.
    #  없으면(예전 저장분) 판 외경의 0.855배로 본다 — 150A 280×0.855 = 239mm < 280.
    fod = float(e.get('fod') or 0.21)
    wafer = float(e.get('d') or (fod * 0.855))
    rw = min(wafer / 2.0, R * 0.97)

    def P(lx, ly, lz):
        return local_to_world(e, (lx, ly, lz))

    if add_cylinder(comp, P(-(half - T), 0, 0), P(half - T, 0, 0), rw, tag + '_Body'):
        made += 1
    for d in (-1, 1):
        if forged(e):
            if add_cylinder(comp, P(d * (half - T), 0, 0), P(d * half, 0, 0), rw * 0.93, tag + '_Socket'):
                made += 1
        elif add_cylinder(comp, P(d * (half - T), 0, 0), P(d * half, 0, 0), R, tag + '_Flange'):
            made += 1
    y0 = rw * 0.9
    if add_cylinder(comp, P(0, y0, 0), P(0, y0 + 0.1 * rise, 0), 0.034 * plan, tag + '_Neck'):
        made += 1
    gb = P(0, y0 + 0.15 * rise, 0)
    if add_box(comp, gb[0], gb[1], gb[2], 0.15 * plan, 0.11 * rise, 0.12 * plan, e.get('rot', 0), tag + '_GearBox', e.get('rmat')):
        made += 1
    if add_cylinder(comp, P(0, y0 + 0.29 * rise, 0), P(0, y0 + 0.32 * rise, 0), 0.095 * plan, tag + '_Handwheel'):
        made += 1
    return made


def build_yvalve(comp, e, tag):
    """Y자 스트레이너 — 유로 직선 바디 + 양단 KS 10K 링 플랜지 + 45° Y 바스켓·볼트 캡.
    손잡이(핸드휠·스템)는 없다(v69 '31601'). 치수는 웹앱 buildYValve()와 같이
    m 단위 실제 치수 — 판 외경 fod(KS 10K), 몸체 배관 외경×0.62."""
    made = 0
    bore = e.get('bore') or '100A'
    od = BORES.get(bore, 0.1143)
    w = max(0.06, float(e.get('w') or 0.296 * (od / 0.1143)))
    half = w / 2.0
    T = min(float(e.get('ft') or 0.02), half * 0.4)
    R = flange_radius(e, od * 0.86)
    rb = od * 0.62
    br = od * 0.52

    def P(lx, ly, lz):
        return local_to_world(e, (lx, ly, lz))

    if add_cylinder(comp, P(-(half - T), 0, 0), P(half - T, 0, 0), rb, tag + '_Body'):
        made += 1
    for d in (-1, 1):
        if forged(e):
            made += socket_boss(comp, e, tag, (d * half, 0, 0), (d, 0, 0), rb, (1.0, 1.0, 1.0))
        elif add_cylinder(comp, P(d * (half - T), 0, 0), P(d * half, 0, 0), R, tag + '_Flange'):
            made += 1
    # Y 바스켓 — 아래로 45°, 하류 쪽으로. yflip이면(펌프 흡입처럼 유체가 반대로 흐르는 계통)
    # 바스켓을 −X(펌프 쪽 하류)로 180° 돌린다 — 웹앱 buildYValve()와 같은 규칙(v92).
    fy = -1.0 if e.get('yflip') else 1.0
    dx = math.sqrt(0.5) * fy
    dy = -math.sqrt(0.5)
    cap_r = max(0.016, br * 1.26)
    x0 = -0.8 * half * fy
    run = max(od * 0.72, (half - cap_r * 0.9) + 0.8 * half)
    Lb = run / math.sqrt(0.5)
    ax0, ay0 = x0, -rb * 0.12
    ax1, ay1 = x0 + dx * Lb, ay0 + dy * Lb
    if add_cylinder(comp, P(ax0, ay0, 0), P(ax1, ay1, 0), br, tag + '_YBasket'):
        made += 1
    cap_t = max(0.012, min(0.020, T * 0.9))
    if add_cylinder(comp, P(ax1, ay1, 0), P(ax1 + dx * cap_t, ay1 + dy * cap_t), cap_r, tag + '_YCap'):
        made += 1
    if add_cylinder(comp, P(ax1 + dx * cap_t, ay1 + dy * cap_t),
                    P(ax1 + dx * (cap_t + 0.03), ay1 + dy * (cap_t + 0.03)), br * 0.5, tag + '_YPlug'):
        made += 1
    return made


def build_ball(comp, e, tag):
    """볼밸브 — 바디 + 레버 핸들"""
    made = 0
    sx, sy, sz = _scaled(e, 0.234, 0.34, 0.24)
    rot = e.get('rot', 0)

    def P(lx, ly, lz):
        return local_to_world(e, (lx * sx, ly * sy, lz * sz))

    if add_cylinder(comp, P(-0.1, 0, 0), P(0.1, 0, 0), 0.055 * sx, tag + '_Body'):
        made += 1
    if add_cylinder(comp, P(-0.075, 0, 0), P(0.075, 0, 0), 0.078 * sx, tag + '_Housing'):
        made += 1
    for d in (-1, 1):
        if forged(e):
            made += socket_boss(comp, e, tag, (d * 0.1, 0, 0), (d, 0, 0), 0.055 * sx, (sx, sy, sz))
        elif add_cylinder(comp, P(d * 0.09, 0, 0), P(d * 0.115, 0, 0), flange_radius(e, 0.085 * sx), tag + '_Flange'):
            made += 1
    if add_cylinder(comp, P(0, 0.06, 0), P(0, 0.13, 0), 0.022 * sx, tag + '_Stem'):
        made += 1
    lv = P(0.03, 0.13, 0)
    if add_box(comp, lv[0], lv[1], lv[2], 0.19 * sx, 0.02 * sy, 0.025 * sz, rot, tag + '_Lever', e.get('rmat')):
        made += 1
    return made


def build_check(comp, e, tag):
    """체크밸브 — 웨이퍼 · 스윙 바디"""
    made = 0
    sx, sy, sz = _scaled(e, 0.108, 0.26, 0.22)
    rot = e.get('rot', 0)

    def P(lx, ly, lz):
        return local_to_world(e, (lx * sx, ly * sy, lz * sz))

    if add_cylinder(comp, P(-0.03, 0, 0), P(0.03, 0, 0), 0.1 * sx, tag + '_Body'):
        made += 1
    for d in (-1, 1):
        if forged(e):
            made += socket_boss(comp, e, tag, (d * 0.045, 0, 0), (d, 0, 0), 0.09 * sx, (sx, sy, sz))
        elif add_cylinder(comp, P(d * 0.03, 0, 0), P(d * 0.05, 0, 0), flange_radius(e, 0.115 * sx), tag + '_Flange'):
            made += 1
    bs = P(0, 0.09, 0)
    if add_box(comp, bs[0], bs[1], bs[2], 0.1 * sx, 0.05 * sy, 0.06 * sz, rot, tag + '_Boss', e.get('rmat')):
        made += 1
    return made


def build_steam_trap(comp, e, tag):
    """스팀트랩(v145) — 흑철 몸통 + 양단 플랜지/단조 보스 + 볼트 덮개 + 뒤쪽 둥근 플로트 챔버."""
    made = 0
    w = max(0.05, float(e.get('w') or 0.406))
    F = float(e.get('fod') or 0.21)
    T = float(e.get('ft') or 0.016)
    half = w / 2.0
    rb = 0.30 * F
    Rf = F / 2.0
    rm = e.get('rmat')

    def C(lx, ly, lz):
        return local_to_world(e, (lx, ly, lz))

    def B(lx, ly, lz, sx, sy, sz, name):
        p = C(lx, ly, lz)
        return 1 if add_box(comp, p[0], p[1], p[2], sx, sy, sz, 0, name, rm) else 0

    if add_cylinder(comp, C(-(half - T), 0, 0), C(half - T, 0, 0), rb, tag + '_Body'):
        made += 1
    for d in (-1, 1):
        if forged(e):
            made += socket_boss(comp, e, tag, (d * half, 0, 0), (d, 0, 0), rb * 0.82)
        elif add_cylinder(comp, C(d * (half - T), 0, 0), C(d * half, 0, 0), Rf, tag + '_Flange'):
            made += 1
    yPlate = rb * 0.82 + 0.34 * F
    ct = 0.16 * F
    cw = min(1.18 * F, (half - T) * 1.55)
    made += B(0, yPlate + ct / 2.0, 0, cw, ct, 1.42 * F, tag + '_Cover')
    made += B(0, yPlate + ct + 0.06 * F, 0, cw * 0.94, ct * 0.72, 1.42 * F * 0.94, tag + '_CoverLid')
    # 플로트 챔버(둥근 공) — 원통 2개로 근사
    bc = (-0.06 * F, rb + 0.55 * F, -1.02 * F)
    if add_cylinder(comp, C(bc[0], bc[1] - 0.66 * F, bc[2]), C(bc[0], bc[1] + 0.66 * F, bc[2]), 0.66 * F, tag + '_Chamber'):
        made += 1
    if add_cylinder(comp, C(0, rb + 0.24 * F, -0.20 * F), C(0, rb + 0.24 * F, -0.92 * F), 0.40 * F, tag + '_ChamberNeck'):
        made += 1
    return made


def build_mov_valve(comp, e, tag):
    """MOV 밸브(v145) — 스텐 글로브 바디 + 본넷 볼트 + 파란 요크·다이어프램 구동기(또는 전동 모터)."""
    made = 0
    w = max(0.05, float(e.get('w') or 0.292))
    F = float(e.get('fod') or 0.21)
    T = float(e.get('ft') or 0.016)
    half = w / 2.0
    Rf = F / 2.0
    rm = e.get('rmat')
    motor = (e.get('movStyle') == 'motor')

    def C(lx, ly, lz):
        return local_to_world(e, (lx, ly, lz))

    def B(lx, ly, lz, sx, sy, sz, name):
        p = C(lx, ly, lz)
        return 1 if add_box(comp, p[0], p[1], p[2], sx, sy, sz, 0, name, rm) else 0

    for d in (-1, 1):
        if forged(e):
            made += socket_boss(comp, e, tag, (d * half, 0, 0), (d, 0, 0), 0.30 * F)
        elif add_cylinder(comp, C(d * (half - T), 0, 0), C(d * half, 0, 0), Rf, tag + '_Flange'):
            made += 1
    if add_cylinder(comp, C(-(half - T), 0, 0), C(half - T, 0, 0), 0.30 * F, tag + '_Body'):
        made += 1
    if add_cylinder(comp, C(0, -0.45 * F, 0), C(0, 0.40 * F, 0), 0.44 * F, tag + '_Bowl'):
        made += 1
    if add_cylinder(comp, C(0, 0.40 * F, 0), C(0, 0.62 * F, 0), 0.45 * F, tag + '_Bonnet'):
        made += 1
    # 요크 기둥 + 스템
    for d in (-1, 1):
        made += B(d * 0.30 * F, (0.62 + (0.31 if motor else 0.56)) * F, 0, 0.115 * F, 0.62 * F if motor else 1.12 * F, 0.22 * F, tag + '_Yoke')
    made += B(0, 0.68 * F, 0, 0.76 * F, 0.12 * F, 0.25 * F, tag + '_YokeBase')
    y_act = (0.62 + (0.62 if motor else 1.12)) * F
    if add_cylinder(comp, C(0, 0.62 * F, 0), C(0, y_act, 0), 0.052 * F, tag + '_Stem'):
        made += 1
    if add_cylinder(comp, C(0, y_act + 0.10 * F, 0), C(0, y_act + 0.30 * F, 0), 0.97 * F, tag + '_Actuator'):
        made += 1
    if add_cylinder(comp, C(0, y_act + 0.22 * F, 0), C(0, y_act + 0.30 * F, 0), 1.04 * F, tag + '_ActuatorRim'):
        made += 1
    if motor:
        if add_cylinder(comp, C(0.50 * F, y_act + 0.23 * F, 0), C(1.15 * F, y_act + 0.23 * F, 0), 0.32 * F, tag + '_Motor'):
            made += 1
        if add_cylinder(comp, C(-0.85 * F, y_act + 0.21 * F, 0), C(-0.50 * F, y_act + 0.21 * F, 0), 0.40 * F, tag + '_Handwheel'):
            made += 1
    return made


def build_bellows(comp, e, tag):
    """플렉시블 조인트 — 양단 KS 10K 플랜지 + 짧은 목/칼라 + 금속 벨로우즈(주름) 몸통.
    v97: 타이로드·너트를 없애고(기본형), flexibleLen·flangeOd·flangeTh 기준 m 실치수로 그린다."""
    made = 0
    bore = e.get('bore') or '100A'
    od = _bore(bore, 0.1143)
    w = float(e.get('flexLen') or e.get('w') or 0.230)
    half = w / 2.0
    T = float(e.get('ft') or 0.02)
    R = flange_radius(e, 0.105)
    neckLen = min(0.045, max(0.018, od * 0.30))
    bodyLen = max(0.02, w - 2.0 * T - 2.0 * neckLen)
    convR = min(od * 0.62, R * 0.94)
    tr = max(0.0022, min(od * 0.105, max(0.0022, (convR - od / 2.0) * 0.95)))
    rings = max(5, min(10, int(round(bodyLen / max(od * 0.42, 0.006)))))

    def P(lx, ly, lz):
        return local_to_world(e, (lx, ly, lz))

    # 가운데 몸통 — 골 원통 + 주름 링(짧은 원통으로 한 겹)! Fusion에는 토러스 대신
    # 같은 바깥 반지름의 얇은 원판을 주름마다 하나씩 놓아 같은 형상을 만든다.
    if add_cylinder(comp, P(-bodyLen / 2, 0, 0), P(bodyLen / 2, 0, 0), convR - tr * 1.05, tag + '_Body'):
        made += 1
    step = bodyLen / float(rings)
    for i in range(rings):
        x = -bodyLen / 2 + step * (i + 0.5)
        if add_cylinder(comp, P(x - tr * 1.6, 0, 0), P(x + tr * 1.6, 0, 0), convR, tag + '_Conv'):
            made += 1
    # 양단 — 짧은 목/칼라 + KS 10K 판. 판 바깥면 = ±w/2.
    for d in (-1, 1):
        if add_cylinder(comp, P(d * (half - T - neckLen), 0, 0), P(d * (half - T), 0, 0), convR * 0.99, tag + '_Neck'):
            made += 1
        if forged(e):
            made += socket_boss(comp, e, tag, (d * half, 0, 0), (d, 0, 0), max(od * 0.62, convR * 0.86))
        elif add_cylinder(comp, P(d * (half - T), 0, 0), P(d * half, 0, 0), R, tag + '_Flange'):
            made += 1
    return made


def build_elbow(comp, e, tag):
    """90도 엘보 — 꼭짓점에서 +X·+Y 두 다리, 안쪽 곡관(중심 (R,R)) + 양단 직관 스텁
       (예전엔 곡관이 바깥으로 불룩해 배관을 뚫었다)"""
    made = 0
    bore = e.get('bore') or e.get('bore1') or '100A'
    od = BORES.get(bore, 0.1143)
    r = od / 2.0
    # KS B 1522 / ASME B16.9 롱엘보 — 중심~끝(face)이 곧 곡률 반경, 직관 스텁 없음
    R = ELBOW_FACE.get(bore, 0.1524)
    Ls = 0.0

    def P(lx, ly, lz):
        return local_to_world(e, (lx, ly, lz))

    # 곡관 — 중심 (R,R) 원호를 8분할 원통으로 (phi 180° → 270°)
    steps = 8
    prev = None
    for i in range(steps + 1):
        phi = (180.0 + 90.0 * i / float(steps)) * math.pi / 180.0
        cur = (R + R * math.cos(phi), R + R * math.sin(phi), 0.0)
        if prev is not None:
            if add_cylinder(comp, P(prev[0], prev[1], prev[2]), P(cur[0], cur[1], cur[2]), r, '%s_Bend%d' % (tag, i)):
                made += 1
        prev = cur
    # 양단 직관 스텁 (배관 접합면)
    if add_cylinder(comp, P(R, 0, 0), P(R + Ls, 0, 0), r, tag + '_StubX'):
        made += 1
    if add_cylinder(comp, P(0, R, 0), P(0, R + Ls, 0), r, tag + '_StubY'):
        made += 1
    if forged(e):
        made += socket_boss(comp, e, tag, (R + Ls, 0, 0), (1, 0, 0), r)
        made += socket_boss(comp, e, tag, (0, R + Ls, 0), (0, 1, 0), r)
    return made


def _bore(b, default):
    """관경 이름 → 외경(m). 모르는 값이면 default."""
    return BORES.get(b, default)


def forged_port_boss(comp, e, tag, pos, axis, face_len, r, suffix=''):
    """단조(소켓·나사식) 포트 칼라 — **접합면 안쪽([pos-Lc, pos])에만** 앉는다 (v99).
    웹앱 builders.js forgedPortCollar와 같은 규칙 — 바깥 돌출 0mm라 회전해도 니쁠을 파고들지 않는다."""
    made = 0
    ax = _norm(axis)
    Lc = max(0.004, min(face_len * 0.42, r * 2.4, 0.030))

    def P(t):
        return local_to_world(e, (pos[0] + ax[0] * t, pos[1] + ax[1] * t, pos[2] + ax[2] * t))

    if add_cylinder(comp, P(-Lc), P(0.0), r * 1.20, tag + '_Collar' + suffix):
        made += 1
    lip = max(0.0025, Lc * 0.20)
    if add_cylinder(comp, P(-lip), P(0.0), r * 1.26, tag + '_Lip' + suffix):
        made += 1
    return made


def build_tee(comp, e, tag):
    """티 분기관 — 주배관 1차 관경 + 분기 2차 관경 (분기 노즐 지름 반영)"""
    made = 0
    b1 = e.get('bore1') or '100A'
    b2 = e.get('bore2') or b1
    r1 = _bore(b1, 0.1143) / 2.0
    r2 = _bore(b2, _bore(b1, 0.1143)) / 2.0
    # KS B 1522 / ASME B16.9 — 중심~끝 C에서 본관 전체 길이 2C, 분기 길이는 M(이경 티)
    C = TEE_C.get(b1, 0.1048)
    L = 2.0 * C
    branch = TEE_M.get(b1 + '×' + b2, C) if b2 != b1 else C
    # 웹앱은 메시 폭(spec.w)에 맞춰 균일 배율을 준다 — 퓨전에서도 같은 배율을 쓴다.
    s = max(0.05, e.get('w') or L) / L
    L *= s
    branch *= s
    r1 *= s
    r2 *= s

    def P(lx, ly, lz):
        return local_to_world(e, (lx, ly, lz))

    if add_cylinder(comp, P(-L / 2, 0, 0), P(L / 2, 0, 0), r1, tag + '_Run'):
        made += 1
    if add_cylinder(comp, P(0, 0, 0), P(0, branch, 0), r2, tag + '_Branch'):
        made += 1
    if forged(e):
        # 단조 티(ASME B16.11) — 3방향에만, 접합면 안쪽에만 앉는 소켓 칼라 (v99)
        made += forged_port_boss(comp, e, tag, (-L / 2, 0, 0), (-1, 0, 0), L / 2, r1, 'A')
        made += forged_port_boss(comp, e, tag, (L / 2, 0, 0), (1, 0, 0), L / 2, r1, 'B')
        made += forged_port_boss(comp, e, tag, (0, branch, 0), (0, 1, 0), branch, r2, 'C')
    elif add_cylinder(comp, P(0, branch, 0), P(0, branch + 0.03, 0), r2 * 1.4, tag + '_BranchFlange'):
        made += 1
    return made


def build_reducer(comp, e, tag):
    """레듀샤 — 1차 관경에서 2차 관경으로 줄어드는 이경 원뿔(전체 길이 H)"""
    made = 0
    b1 = e.get('bore1') or '100A'
    b2 = e.get('bore2') or '50A'
    r1 = _bore(b1, 0.1143) / 2.0
    r2 = _bore(b2, 0.0605) / 2.0
    # KS B 1522 / ASME B16.9 — 큰 관경 기준 전체 길이 H가 곰 혼 길이 그대로
    big = b1 if _bore(b1, 0.1143) >= _bore(b2, 0.0605) else b2
    L = REDUCER_H.get(big, 0.1016)
    s = max(0.05, e.get('w') or L) / L
    L *= s
    r1 *= s
    r2 *= s

    def P(lx, ly, lz):
        return local_to_world(e, (lx, ly, lz))

    # 원뿔을 3단 원통으로 근사 — 1차 관경에서 2차 관경으로 줄어드는 모양
    steps = 3
    for i in range(steps):
        xa = -L / 2 + (L / steps) * i
        xb = -L / 2 + (L / steps) * (i + 1)
        ra = r1 + (r2 - r1) * (float(i) / steps)
        if add_cylinder(comp, P(xa, 0, 0), P(xb, 0, 0), ra, '%s_Cone%d' % (tag, i + 1)):
            made += 1
    if forged(e):
        made += socket_boss(comp, e, tag, (-L / 2, 0, 0), (-1, 0, 0), r1)
        made += socket_boss(comp, e, tag, (L / 2, 0, 0), (1, 0, 0), r2)
    # 웹앱(v68부터)처럼 원뿔만 그린다 — 양단 판을 더하면 표준 전체 길이(H)보다 길어진다.
    return made


def build_nipple(comp, e, tag):
    """니쁠(장니플) — 매끈한 원통 몸통 + 양 끝 수나사 (v96)

    웹앱 buildNipple과 같은 규칙: 길이 100mm 고정(접합면 ±0.05m) · 굵기(h)만 관경 외경 ·
    nippleThread 'one'이면 한쪽 끝만 수나사이고 반대쪽은 용접용 민자 끝단이다.
    """
    made = 0
    L = 0.10                        # NIPPLE_LEN — 장니플 100mm
    bore = e.get('bore') or '100A'
    od = float(e.get('h') or BORES.get(bore, 0.1143))
    r = od / 2.0
    thL = min(0.030, L * 0.30)       # 나사산 길이 30mm
    thread = 'one' if e.get('nippleThread') == 'one' else 'both'

    def P(lx, ly, lz):
        return local_to_world(e, (lx, ly, lz))

    # ① 몸통 — 중앙 육각 너트 없이 매끈한 원통 (끝면이 접합면 ±L/2)
    if add_cylinder(comp, P(-L / 2.0, 0, 0), P(L / 2.0, 0, 0), r * 0.97, tag + '_Body'):
        made += 1
    # ② 수나사 끝 — 살짝 굵은 나사 부분
    ends = [1] if thread == 'one' else [-1, 1]
    for sx in ends:
        a = sx * (L / 2.0 - thL)
        b = sx * (L / 2.0)
        if add_cylinder(comp, P(a, 0, 0), P(b, 0, 0), r * 1.02, tag + '_Thread%d' % (0 if sx < 0 else 1)):
            made += 1
    # ③ 편나사 반대쪽 — 용접용 민자 끝단
    if thread == 'one':
        if add_cylinder(comp, P(-L / 2.0, 0, 0), P(-(L / 2.0 - 0.006), 0, 0), r * 0.99, tag + '_PlainEnd'):
            made += 1
    return made


def build_socket(comp, e, tag):
    """용접 소켓(외벽) — v147: 배관 외벽에 수직(local +Z)으로 꽂힌 두꺼운 암나사 소켓 + 용접 비드"""
    made = 0
    L = float(e.get('w') or 0.043)
    od = float(e.get('h') or 0.044)
    r = od / 2.0

    def P(lx, ly, lz):
        return local_to_world(e, (lx, ly, lz))

    if add_cylinder(comp, P(0, 0, 0), P(0, 0, L), r, tag + '_Body'):
        made += 1
    if add_cylinder(comp, P(0, 0, -r * 0.3), P(0, 0, 0), r * 1.3, tag + '_WeldBead'):
        made += 1
    return made


def build_wall_nipple(comp, e, tag):
    """외벽 용접 니쁠(mount side) — v147: 배관 외벽에 수직(local +Z)으로 꽂힌 수나사 니쁠 + 용접 비드"""
    made = 0
    L = float(e.get('w') or 0.07)
    od = float(e.get('h') or 0.06)
    r = od / 2.0

    def P(lx, ly, lz):
        return local_to_world(e, (lx, ly, lz))

    if add_cylinder(comp, P(0, 0, 0), P(0, 0, L), r, tag + '_Body'):
        made += 1
    if add_cylinder(comp, P(0, 0, L * 0.38), P(0, 0, L), r * 1.05, tag + '_Thread'):
        made += 1
    if add_cylinder(comp, P(0, 0, -r * 0.3), P(0, 0, 0), r * 1.3, tag + '_WeldBead'):
        made += 1
    return made


def build_elbow45(comp, e, tag):
    """45° 엘보 — 두 다리가 135° 벌어진 곡관 (배관은 45°만 꺾인다)"""
    made = 0
    bore = e.get('bore') or e.get('bore1') or '100A'
    od = BORES.get(bore, 0.1143)
    r = od / 2.0
    # KS B 1522 / ASME B16.9 롱엘보 45° — F x tan(22.5°) = 중심~끝, 직관 스텁 없음
    R = ELBOW_FACE.get(bore, 0.1524)
    T = R * math.tan(math.pi / 8.0)
    Ls = 0.0
    cx, cy = T, R

    def P(lx, ly, lz):
        return local_to_world(e, (lx, ly, lz))

    # 곡관 — 중심 (T,R) 원호, phi -135° → -90°
    steps = 6
    prev = None
    for i in range(steps + 1):
        phi = (-135.0 + 45.0 * i / float(steps)) * math.pi / 180.0
        cur = (cx + R * math.cos(phi), cy + R * math.sin(phi), 0.0)
        if prev is not None:
            if add_cylinder(comp, P(prev[0], prev[1], prev[2]), P(cur[0], cur[1], cur[2]), r, '%s_Bend%d' % (tag, i)):
                made += 1
        prev = cur
    ux = -math.sqrt(0.5)
    uy = math.sqrt(0.5)
    if add_cylinder(comp, P(T, 0, 0), P(T + Ls, 0, 0), r, tag + '_StubX'):
        made += 1
    if add_cylinder(comp, P(T * ux, T * uy, 0), P((T + Ls) * ux, (T + Ls) * uy, 0), r, tag + '_Stub45'):
        made += 1
    if forged(e):
        made += socket_boss(comp, e, tag, (T + Ls, 0, 0), (1, 0, 0), r)
        made += socket_boss(comp, e, tag, (T * ux, T * uy, 0), (ux, uy, 0), r)
    return made


def build_cap(comp, e, tag):
    """엔드캡 — 직관 스커트 + 2:1 반타원 경판. v99 실치수(외경 = 배관 외경, 길이 E)."""
    made = 0
    bore = e.get('bore') or '100A'
    r = _bore(bore, 0.1143) / 2.0
    E = float(e.get('w') or CAP_DIMS.get(bore, 0.064))
    hd = min(r * 0.5, E * 0.5)
    skirt = max(0.004, E - hd)
    x0 = -E / 2.0                                  # 입구 끝면 = 접합면

    def P(lx):
        return local_to_world(e, (lx, 0.0, 0.0))

    if add_cylinder(comp, P(x0), P(x0 + skirt), r, tag + '_Skirt'):
        made += 1
    # 돔은 원통 3단으로 근사한다(퓨전 스크립트의 원통 프리미티브 한계).
    steps = 3
    for i in range(steps):
        t0 = float(i) / steps
        t1 = float(i + 1) / steps
        rr = r * math.sqrt(max(0.02, 1.0 - t0 * t0))
        if add_cylinder(comp, P(x0 + skirt + hd * t0), P(x0 + skirt + hd * t1), rr,
                        '%s_Dome%d' % (tag, i)):
            made += 1
    if forged(e):
        # 단조형 — 입구 보강 칼라만 접합면 안쪽에 앉힌다(밖으로 돌출 0)
        Lc = min(E * 0.30, max(0.008, r * 0.55))
        if add_cylinder(comp, P(x0), P(x0 + Lc), r * 1.12, tag + '_Collar'):
            made += 1
    return made


def build_union(comp, e, tag):
    """유니온 — 육각 조임 너트 3단 + 배관 외경과 1:1인 소켓 끝단 (v147)"""
    made = 0
    W = float(e.get('w') or 0.206)
    od = float(e.get('h') or 0.1143)
    r = od / 2.0
    half = W / 2.0
    socL = min(half * 0.42, max(0.016, W * 0.15))

    def P(lx, ly, lz):
        return local_to_world(e, (lx, ly, lz))

    if add_cylinder(comp, P(-half, 0, 0), P(-half + socL, 0, 0), r, tag + '_SocketA'):
        made += 1
    if add_cylinder(comp, P(half - socL, 0, 0), P(half, 0, 0), r, tag + '_SocketB'):
        made += 1
    if add_cylinder(comp, P(-(half - socL), 0, 0), P(half - socL, 0, 0), r * 1.14, tag + '_Body'):
        made += 1
    if add_cylinder(comp, P(-W * 0.19, 0, 0), P(W * 0.19, 0, 0), r * 1.58, tag + '_NutCenter'):
        made += 1
    for sx in (-1, 1):
        c = sx * (half - socL - W * 0.07)
        if add_cylinder(comp, P(c - W * 0.052, 0, 0), P(c + W * 0.052, 0, 0), r * 1.42, tag + '_Nut%d' % (0 if sx < 0 else 1)):
            made += 1
    return made


def build_flow(comp, e, tag):
    """유량계 — 플랜지 바디 + 상부 트랜스미터 헤드"""
    made = 0
    sx, sy, sz = _scaled(e, 0.24, 0.42, 0.24)
    rs = (sx + sy + sz) / 3.0

    def P(lx, ly, lz):
        return local_to_world(e, (lx * sx, ly * sy, lz * sz))

    if add_cylinder(comp, P(-0.09, 0, 0), P(0.09, 0, 0), 0.06 * rs, tag + '_Body'):
        made += 1
    for d in (-1, 1):
        if forged(e):
            made += socket_boss(comp, e, tag, (d * 0.1, 0, 0), (d, 0, 0), 0.06 * sx, (sx, sy, sz))
        elif add_cylinder(comp, P(d * 0.088, 0, 0), P(d * 0.12, 0, 0), 0.1 * rs, tag + '_Flange'):
            made += 1
    if add_cylinder(comp, P(0, 0.04, 0), P(0, 0.16, 0), 0.035 * rs, tag + '_Stem'):
        made += 1
    if add_cylinder(comp, P(0, 0.19, 0), P(0, 0.35, 0), 0.082 * rs, tag + '_Head'):
        made += 1
    if add_cylinder(comp, P(0, 0.35, 0), P(0, 0.38, 0), 0.086 * rs, tag + '_HeadCap'):
        made += 1
    return made


def build_flange(comp, e, tag):
    """플랜지 — 얇은 링 판(두께 = 접합면 간격 w) + PCD 볼트 구멍 8개.

    웹앱 buildFlange와 같은 치수 체계 — 판 두께가 곰 w 그대로이고,
    접시 외경은 관경별 KS 10K(h·d)이다. 그래서 플랜지 끝면이 ±w/2 접합면과 일치한다.
    """
    made = 0
    w = max(0.008, float(e.get('w') or 0.02))
    od = max(0.04, float(e.get('h') or e.get('d') or 0.24))
    R = od / 2

    def P(lx, ly, lz):
        return local_to_world(e, (lx, ly, lz))

    if add_cylinder(comp, P(-w / 2, 0, 0), P(w / 2, 0, 0), R, tag + '_Disc'):
        made += 1
    # 볼트 구멍은 웹 화면의 표시용이다 — 퓨전 솔리드는 판 하나로 내보낸다
    # (구멍 컷 피처는 생성 스크립트에서 지원하지 않아, 실행 오류가 나지 않게 하지 않는다).
    return made


def build_support(comp, e, tag):
    """파이프 서포트 — 베이스 플레이트 + 지주 + 새들 + U볼트"""
    made = 0
    sx, sy, sz = _scaled(e, 0.5, 0.85, 0.4)
    rot = e.get('rot', 0)

    def P(lx, ly, lz):
        return local_to_world(e, (lx * sx, ly * sy, lz * sz))

    H = 0.7
    b = P(0, 0, 0)
    if add_box(comp, b[0], b[1], b[2], 0.34 * sx, 0.03 * sy, 0.26 * sz, rot, tag + '_BasePlate'):
        made += 1
    post = P(0, 0.028, 0)
    if add_box(comp, post[0], post[1], post[2], 0.075 * sx, H * sy, 0.075 * sz, rot, tag + '_Post'):
        made += 1
    sad = P(0, 0.028 + H, 0)
    if add_box(comp, sad[0], sad[1], sad[2], 0.17 * sx, 0.03 * sy, 0.18 * sz, rot, tag + '_Saddle'):
        made += 1
    for dx in (-0.06, 0.06):
        for dz in (-0.075, 0.075):
            a = P(dx, 0.028 + H, dz)
            c = P(dx, 0.028 + H + 0.12, dz)
            if add_cylinder(comp, a, c, 0.009 * sx, tag + '_UBolt'):
                made += 1
    return made


def build_rack(comp, e, tag):
    """H볌 파이프 랙 — 기둥 2 + 가로대 1 + 베이스 플레이트 (v138)"""
    made = 0
    sx, sy, sz = _scaled(e, 2.4, 1.6, 0.9)
    rot = e.get('rot', 0)
    W, H = 2.4, 1.6
    beamH, colW = 0.20, 0.14
    colH = H - beamH

    def P(lx, ly, lz):
        return local_to_world(e, (lx * sx, ly * sy, lz * sz))

    # 가로대 H볌 — 상·하 플랜지 + 웨브
    for (cy, bh, dz, nm) in ((H - 0.011, 0.022, 0.16, 'BeamTopFlange'),
                             (H - beamH + 0.011, 0.022, 0.16, 'BeamBottomFlange'),
                             (H - beamH / 2, beamH - 0.044, 0.016, 'BeamWeb')):
        p = P(0, cy, 0)
        if add_box(comp, p[0], p[1], p[2], W * sx, bh * sy, dz * sz, rot, tag + '_' + nm):
            made += 1
    # 기둥 2개 + 베이스 플레이트
    for sxCol in (-1, 1):
        cx = sxCol * (W / 2 - 0.12)
        p = P(cx, colH / 2, 0)
        if add_box(comp, p[0], p[1], p[2], colW * sx, colH * sy, colW * sz, rot, tag + '_Column'):
            made += 1
        p = P(cx, 0.012, 0)
        if add_box(comp, p[0], p[1], p[2], (colW + 0.16) * sx, 0.024 * sy, (colW + 0.16) * sz, rot, tag + '_BasePlate'):
            made += 1
    return made


def _gauge_p(e, p, k):
    """계기 로컬 좌표(배율 전, m) → 월드 좌표. 웹앱은 그룹 전체에 배율 k를 곱한다."""
    return local_to_world(e, (p[0] * k, p[1] * k, p[2] * k))


def _gauge_layout(e):
    """계기 헤드 배치 — 웹앱과 같은 값(store.js gaugeHeadParts). 없으면 기본값."""
    G = e.get('gaugeLayout') or {}
    R = G.get('R', 0.048)
    dial = G.get('dial') or [0, 0, 0.13]
    nrm = _norm(G.get('normal') or [0, 0, 1])
    return {
        'k': G.get('k', 1.0), 'R': R, 'top': bool(G.get('top')),
        'pivot': G.get('pivot') or [0, 0, 0.07],
        'dial': dial, 'normal': nrm,
        'neck': G.get('neck') or [0, 0, 0.08],
        'valve': G.get('valve') or [0, 0, 0.08],
        'lever': G.get('lever') or [0.026, 0, 0.08],
    }


def build_thermometer(comp, e, tag):
    """온도계 — 써모웰(스템) 끝면이 배관 외벽에 0mm 접촉, 다이얼 Ø96mm, 헤드 회전 반영 (v95)
    로컬 규약: 원점 = 배관 외벽 접합점, +Z = 배관 바깥 법선."""
    made = 0
    L = _gauge_layout(e)
    k, R, nrm, dial = L['k'], L['R'], L['normal'], L['dial']
    nip = 0.05                      # GAUGE_NIP_LEN — 외벽 접합점 → 육각 너트
    if add_cylinder(comp, _gauge_p(e, (0, 0, 0), k), _gauge_p(e, (0, 0, nip), k), 0.008 * k, tag + '_Well'):
        made += 1
    if add_cylinder(comp, _gauge_p(e, (0, 0, nip), k), _gauge_p(e, (0, 0, nip + 0.016), k), 0.017 * k, tag + '_Nut'):
        made += 1
    if add_cylinder(comp, _gauge_p(e, (0, 0, nip + 0.016), k), _gauge_p(e, L['neck'], k), 0.010 * k, tag + '_Neck'):
        made += 1
    da = (dial[0] - nrm[0] * R * 0.18, dial[1] - nrm[1] * R * 0.18, dial[2] - nrm[2] * R * 0.18)
    db = (dial[0] + nrm[0] * R * 0.18, dial[1] + nrm[1] * R * 0.18, dial[2] + nrm[2] * R * 0.18)
    if add_cylinder(comp, _gauge_p(e, da, k), _gauge_p(e, db, k), R * k, tag + '_Case'):
        made += 1
    return made


def build_pressure_gauge(comp, e, tag):
    """압력계 — 니쁠 + 90° 엘보로 위로 꺾고 황동 미니 볼밸브 + **세운 다이얼** (v95)
    v95: 다이얼 Ø96mm 실물 비율 · 니쁠 끝면이 배관 외벽에 0mm 접촉 · 헤드(headRot) 회전 반영.
    수평 배관(윗면 부착)이면 곧게 위로 올라가 다이얼을 세운다."""
    made = 0
    L = _gauge_layout(e)
    k, R, nrm, dial = L['k'], L['R'], L['normal'], L['dial']
    pivot, vc, lev, neck = L['pivot'], L['valve'], L['lever'], L['neck']
    nip = 0.05                      # GAUGE_NIP_LEN
    if add_cylinder(comp, _gauge_p(e, (0, 0, 0), k), _gauge_p(e, (0, 0, nip), k), 0.0095 * k, tag + '_Nipple'):
        made += 1
    if add_cylinder(comp, _gauge_p(e, (0, 0, nip), k), _gauge_p(e, (0, 0, nip + 0.02), k), 0.018 * k, tag + '_Socket'):
        made += 1
    if L['top']:
        if add_cylinder(comp, _gauge_p(e, (0, 0, nip + 0.02), k), _gauge_p(e, (0, 0, pivot[2]), k), 0.011 * k, tag + '_Riser'):
            made += 1
    else:
        if add_cylinder(comp, _gauge_p(e, (0, 0, nip + 0.02), k),
                        _gauge_p(e, (0, pivot[1], nip + 0.02), k), 0.011 * k, tag + '_Elbow'):
            made += 1
    vax = _norm((dial[0] - pivot[0], dial[1] - pivot[1], dial[2] - pivot[2]))
    a = (vc[0] - vax[0] * 0.012, vc[1] - vax[1] * 0.012, vc[2] - vax[2] * 0.012)
    b = (vc[0] + vax[0] * 0.012, vc[1] + vax[1] * 0.012, vc[2] + vax[2] * 0.012)
    if add_cylinder(comp, _gauge_p(e, a, k), _gauge_p(e, b, k), 0.017 * k, tag + '_BallValve'):
        made += 1
    if add_cylinder(comp, _gauge_p(e, vc, k), _gauge_p(e, lev, k), 0.0055 * k, tag + '_Lever'):
        made += 1
    if add_cylinder(comp, _gauge_p(e, neck, k),
                    _gauge_p(e, (dial[0] - nrm[0] * R * 0.18, dial[1] - nrm[1] * R * 0.18,
                                dial[2] - nrm[2] * R * 0.18), k), 0.008 * k, tag + '_Neck'):
        made += 1
    da = (dial[0] - nrm[0] * R * 0.18, dial[1] - nrm[1] * R * 0.18, dial[2] - nrm[2] * R * 0.18)
    db = (dial[0] + nrm[0] * R * 0.18, dial[1] + nrm[1] * R * 0.18, dial[2] + nrm[2] * R * 0.18)
    if add_cylinder(comp, _gauge_p(e, da, k), _gauge_p(e, db, k), R * k, tag + '_Case'):
        made += 1
    return made


def build_storage_tank(comp, e, tag):
    """대형 원통 저장탱크 — 지지다리 + 원통 쉘 + 콘 헤드 + 맨홀 + 노즐"""
    made = 0
    sx, sy, sz = _scaled(e, 2.0, 3.0, 2.0)
    rot = e.get('rot', 0)

    def P(lx, ly, lz):
        return local_to_world(e, (lx * sx, ly * sy, lz * sz))

    R = 0.9
    legH = 0.55
    shellTop = 2.42
    for dx in (-0.62, 0.62):
        for dz in (-0.62, 0.62):
            p = P(dx, 0, dz)
            if add_box(comp, p[0], p[1], p[2], 0.1 * sx, legH * sy, 0.1 * sz, rot, tag + '_Leg'):
                made += 1
    if add_cylinder(comp, P(0, legH, 0), P(0, legH + 0.24, 0), R * 0.75 * sx, tag + '_BottomHead'):
        made += 1
    if add_cylinder(comp, P(0, legH + 0.24, 0), P(0, shellTop, 0), R * sx, tag + '_Shell'):
        made += 1
    if add_cylinder(comp, P(0, shellTop, 0), P(0, shellTop + 0.3, 0), R * 0.6 * sx, tag + '_TopHead'):
        made += 1
    if add_cylinder(comp, P(0, shellTop + 0.3, 0), P(0, shellTop + 0.42, 0), 0.2 * sx, tag + '_Manhole'):
        made += 1
    if e.get('nozzles') is None:
        for y in (0.95, 2.15):
            if add_cylinder(comp, P(R, y, 0), P(R + 0.24, y, 0), 0.07 * sx, tag + '_Nozzle'):
                made += 1
    return made


def build_rect_tank(comp, e, tag):
    """사각 탱크·수조 — 박스 본체 + 보강 리브 + 맨홀 + 측면 노즐"""
    made = 0
    sx, sy, sz = _scaled(e, 2.4, 1.8, 1.8)
    rot = e.get('rot', 0)

    def P(lx, ly, lz):
        return local_to_world(e, (lx * sx, ly * sy, lz * sz))

    W, H, D = 2.2, 1.62, 1.62
    b = P(0, 0, 0)
    if add_box(comp, b[0], b[1], b[2], (W + 0.16) * sx, 0.1 * sy, (D + 0.16) * sz, rot, tag + '_Base'):
        made += 1
    body = P(0, 0.1, 0)
    if add_box(comp, body[0], body[1], body[2], W * sx, H * sy, D * sz, rot, tag + '_Body'):
        made += 1
    for f in (-0.333, 0, 0.333):
        for sd in (-1, 1):
            r = P(W * f, 0.1, sd * (D / 2 + 0.018))
            if add_box(comp, r[0], r[1], r[2], 0.07 * sx, H * sy, 0.035 * sz, rot, tag + '_Rib'):
                made += 1
    mh = P(0.5, H + 0.1, 0.35)
    if add_cylinder(comp, mh, P(0.5, H + 0.16, 0.35), 0.26 * sx, tag + '_Manhole'):
        made += 1
    if e.get('nozzles') is None:
        if add_cylinder(comp, P(-W / 2, 0.95, 0), P(-W / 2 - 0.24, 0.95, 0), 0.075 * sx, tag + '_NozzleIn'):
            made += 1
        if add_cylinder(comp, P(W / 2, 1.35, 0), P(W / 2 + 0.2, 1.35, 0), 0.06 * sx, tag + '_NozzleOut'):
            made += 1
    return made


def build_pipe(comp, p, tag):
    made = 0
    pts = p.get('points') or []
    if len(pts) < 2:
        return 0
    radius = BORES.get(p.get('bore'), 0.1143) / 2.0 + JACKET.get(p.get('material'), 0.0)
    for i in range(1, len(pts)):
        a = (pts[i - 1]['x'], pts[i - 1]['y'], pts[i - 1]['z'])
        b = (pts[i]['x'], pts[i]['y'], pts[i]['z'])
        if add_cylinder(comp, a, b, radius, '%s_Seg%d' % (tag, i)):
            made += 1
    # 엘보: 꺾이는 지점에 짧은 원통(비스듬한 방향)
    for i in range(1, len(pts) - 1):
        pa = pts[i - 1]
        pb = pts[i]
        pc = pts[i + 1]
        d1 = (pb['x'] - pa['x'], pb['y'] - pa['y'], pb['z'] - pa['z'])
        d2 = (pc['x'] - pb['x'], pc['y'] - pb['y'], pc['z'] - pb['z'])
        n1 = _norm(d1)
        n2 = _norm(d2)
        bis = _norm((-n1[0] + n2[0], -n1[1] + n2[1], -n1[2] + n2[2]))
        half = radius * 1.15
        a = (pb['x'] - bis[0] * half, pb['y'] - bis[1] * half, pb['z'] - bis[2] * half)
        b = (pb['x'] + bis[0] * half, pb['y'] + bis[1] * half, pb['z'] + bis[2] * half)
        if add_cylinder(comp, a, b, radius * 0.98, '%s_Elbow%d' % (tag, i)):
            made += 1
    # 단조형 배관 — 양 끝단에 플랜지 원판 대신 소켓 보스 바디
    if p.get('conn') == 'forged':
        for pt, nb in ((pts[0], pts[1]), (pts[-1], pts[-2])):
            u = _norm((pt['x'] - nb['x'], pt['y'] - nb['y'], pt['z'] - nb['z']))
            a = (pt['x'] - u[0] * 0.045, pt['y'] - u[1] * 0.045, pt['z'] - u[2] * 0.045)
            b = (pt['x'] + u[0] * 0.02, pt['y'] + u[1] * 0.02, pt['z'] + u[2] * 0.02)
            if add_cylinder(comp, a, b, radius * 1.42, tag + '_Socket'):
                made += 1
            a2 = (pt['x'] + u[0] * 0.006, pt['y'] + u[1] * 0.006, pt['z'] + u[2] * 0.006)
            b2 = (pt['x'] + u[0] * 0.036, pt['y'] + u[1] * 0.036, pt['z'] + u[2] * 0.036)
            if add_cylinder(comp, a2, b2, radius * 1.56, tag + '_SocketHex'):
                made += 1
    return made


def build(comp, scene, report):
    builders = {
        'header': build_header,
        'hx': build_heat_exchanger,
        'pump': build_pump,
        'vpump': build_vpump,
        'mpump': build_mpump,
        'tank': build_tank,
        'stank': build_storage_tank,
        'rtank': build_rect_tank,
        'panel': build_panel,
        'valve': build_valve,
        'bfly': build_butterfly,
        'yvalve': build_yvalve,
        'ball': build_ball,
        'check': build_check,
        'steam_trap': build_steam_trap,
        'mov': build_mov_valve,
        'safety_valve': build_safety_valve,
        'bellows': build_bellows,
        'elbow': build_elbow,
        'tee': build_tee,
        'reducer': build_reducer,
        'nipple': build_nipple,
        'elbow45': build_elbow45,
        'cap': build_cap,
        'union': build_union,
        'socket': build_socket,
        'flow': build_flow,
        'flange': build_flange,
        'support': build_support,
        'rack': build_rack,
        'gauge': build_pressure_gauge,
        'thermometer': build_thermometer,
    }
    for idx, e in enumerate(scene.get('equipment', [])):
        tag = '%02d_%s' % (idx + 1, (e.get('name') or e.get('type') or 'EQ'))
        fn = builders.get(e.get('type'), build_tank)
        if e.get('type') == 'nipple' and e.get('mount') == 'side':
            fn = build_wall_nipple
        try:
            n = fn(comp, e, tag)
            n += build_nozzles(comp, e, tag)
            report['bodies'] += n
            report['equipment'] += 1
            if n == 0:
                report['failed'].append(tag)
        except Exception as ex:
            report['failed'].append('%s: %s' % (tag, ex))
    for idx, p in enumerate(scene.get('pipes', [])):
        tag = 'P%02d_%s' % (idx + 1, (p.get('name') or 'PIPE'))
        try:
            n = build_pipe(comp, p, tag)
            report['bodies'] += n
            report['pipes'] += 1
            if n == 0:
                report['failed'].append(tag)
        except Exception as ex:
            report['failed'].append('%s: %s' % (tag, ex))
    return report


def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        scene = json.loads(SCENE_JSON)

        # 새 문서 생성 (기존 문서를 건드리지 않음)
        app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(app.activeProduct)
        if not design:
            ui.messageBox('Fusion 360 디자인 문서를 열 수 없습니다. 디자인 워크스페이스에서 다시 실행해 주세요.')
            return
        try:
            design.unitsManager.defaultLengthUnits = 'mm'
        except Exception:
            pass

        root = design.rootComponent
        comp = root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component
        comp.name = 'SmilePiping3D'

        report = {'bodies': 0, 'equipment': 0, 'pipes': 0, 'failed': []}
        build(comp, scene, report)

        try:
            cam = app.activeViewport.camera
            cam.isFitView = True
            app.activeViewport.camera = cam
        except Exception:
            pass

        msg = ('이지배관\\n\\n'
               '문서: %s\\n'
               '장비: %d개\\n'
               '배관: %d개\\n'
               '생성된 바디: %d개' % (scene.get('name', ''), report['equipment'],
                                     report['pipes'], report['bodies']))
        if report['failed']:
            msg += '\\n\\n생성 실패 %d건:\\n%s' % (len(report['failed']),
                                                '\\n'.join(report['failed'][:12]))
        ui.messageBox(msg)
    except Exception:
        if ui:
            ui.messageBox('이지배관 스크립트 오류:\\n{}'.format(traceback.format_exc()))


if __name__ == '__main__':
    run(None)
`;
}

export function downloadText(filename, text, mime) {
  const blob = new Blob([text], { type: mime || 'text/plain;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

export function timestampName(ext) {
  const d = new Date();
  const p = (n) => String(n).padStart(2, '0');
  return `smile-piping-${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}.${ext}`;
}
