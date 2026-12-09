// v112 사례 — 45° 엘보가 낀 배관런 (사용자 `34146` 2D 우대각 X자 꼬임 재현)
//  · 모든 접합면 좌표를 **엘보 치수(face)에서 계산**해 배관이 접합면에 정확히 물리게 한다.
//    진행 방향 t_in → t_out 으로 꺾일 때: 중심 = 접합점 + t_in·face, 다음 접합점 = 중심 + t_out·face.
() => {
  const a = window.__app;
  const store = a.__store;
  const eq = [];
  const pipes = [];
  const d = Math.SQRT1_2;
  const face = (type) => store.elbowDims(type, '100A').face;
  const V = (x, y, z) => ({ x, y, z });
  const add = (p, v, s) => V(p.x + v.x * s, p.y + v.y * s, p.z + v.z * s);
  const nrm = (v) => { const l = Math.hypot(v.x, v.y, v.z) || 1; return V(v.x / l, v.y / l, v.z / l); };
  const pipe = (pts) => {
    const p = store.makePipe({ bore: '100A', points: pts.map((q) => ({ x: q.x, y: q.y, z: q.z })) });
    pipes.push(p);
    return p;
  };
  const tip = (e, nid) => {
    const f = (store.equipConnectFaces(e) || []).find((q) => q.nid === nid);
    return f ? f.tip : { x: e.x, y: e.y, z: e.z };
  };
  // 접합점 P(들어오는 배관 끝) · tIn(들어오는 진행) · tOut(나가는 진행)
  const bend = (type, P, tIn, tOut) => {
    const t1 = nrm(tIn), t2 = nrm(tOut);
    const f = face(type);
    const c = add(P, t1, f);
    const e = store.makeEquipment(type, {
      bore: '100A', x: c.x, y: c.y, z: c.z,
      inDir: [-t1.x, -t1.y, -t1.z], outDir: [t2.x, t2.y, t2.z],
    });
    eq.push(e);
    return { e, A: tip(e, 'legA'), B: tip(e, 'legB') };
  };

  const X = V(1, 0, 0), UP = V(0, 1, 0);

  // 런 A — +X → 45°(평면 -Z) → +X : 평면 45° 두 개
  {
    const t1 = X, t2 = nrm(V(1, 0, -1));
    const P1 = V(0.0, 0, 0);
    pipe([add(P1, t1, -1.6), P1]);
    const b1 = bend('elbow45', P1, t1, t2);
    const P2 = add(b1.B, t2, 0.9);
    pipe([b1.B, P2]);
    const b2 = bend('elbow45', P2, t2, X);
    pipe([b2.B, add(b2.B, X, 1.2)]);
  }
  // 런 B — +X → 45° 상향 → 45°(수직) → 라이저 : z=2.4 에 따로
  {
    const P1 = V(0.0, 0, 2.4);
    const t1 = X, t2 = nrm(V(1, 1, 0));
    pipe([add(P1, t1, -1.2), P1]);
    const b1 = bend('elbow45', P1, t1, t2);
    const P2 = add(b1.B, t2, 0.9);
    pipe([b1.B, P2]);
    const b2 = bend('elbow45', P2, t2, UP);
    pipe([b2.B, add(b2.B, UP, 1.4)]);
  }
  // 런 C — 아래에서 올라와 45° → 수평, 다시 45° → 수평 : x=3.6
  {
    const P1 = V(3.6, 0, 0);
    const t1 = UP, t2 = nrm(V(1, 1, 0));
    pipe([add(P1, t1, -1.2), P1]);
    const b1 = bend('elbow45', P1, t1, t2);
    const P2 = add(b1.B, t2, 0.8);
    pipe([b1.B, P2]);
    const b2 = bend('elbow45', P2, t2, X);
    pipe([b2.B, add(b2.B, X, 1.0)]);
  }
  // 런 D — 90° 엘보 대조(라이저 → 수평)
  {
    const P1 = V(6.0, 0, 0);
    const t1 = UP, t2 = V(0, 0, 1);
    pipe([add(P1, t1, -1.2), P1]);
    const b1 = bend('elbow', P1, t1, t2);
    pipe([b1.B, add(b1.B, t2, 1.2)]);
  }

  a.state.equipment = eq;
  a.state.pipes = pipes;
  a.rebuild();
  return { pipes: pipes.length, eq: eq.length };
}
