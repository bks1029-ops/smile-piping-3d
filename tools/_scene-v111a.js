// v111 사례 A — 사용자 캡처 `34133` 재현: 대각 배관 → 수직 엘보 → 레듀샤 100×50 → 수직 50A → 엘보 → 대각 배관
//  · 우대각에서 수직관이 곧게 내려오는지, 레듀샤 삼각형이 큰 관 → 작은 관인지, 엘보에 겹침 선이 없는지 본다.
() => {
  const a = window.__app;
  const store = a.__store;
  const eq = [];
  const pipes = [];
  const pipe = (bore, pts) => {
    const p = store.makePipe({ bore, points: pts.map(([x, y, z]) => ({ x, y, z })) });
    pipes.push(p);
    return p;
  };
  const face = (e, nid) => (store.equipConnectFaces(e) || []).find((f) => f.nid === nid);
  const tip = (e, nid) => {
    const f = face(e, nid);
    return f ? f.tip : { x: e.x, y: e.y, z: e.z };
  };
  const add = (e) => { eq.push(e); return e; };

  // 위: 대각 배관(X) → 엘보 → 아래
  const e1 = add(store.makeEquipment('elbow', { bore: '100A', x: 0, y: 1.9, z: 0, inDir: [-1, 0, 0], outDir: [0, -1, 0], name: 'EL-1' }));
  const a1 = tip(e1, 'legA'), b1 = tip(e1, 'legB');
  pipe('100A', [[a1.x - 1.1, a1.y, a1.z], [a1.x, a1.y, a1.z]]);
  const r1 = add(store.makeEquipment('reducer', { bore1: '100A', bore2: '50A', x: b1.x, y: b1.y - 0.13, z: b1.z, dir: [0, -1, 0], name: 'RD-1' }));
  const rf1 = face(r1, 'faceA'), rs1 = face(r1, 'faceB');
  pipe('100A', [[b1.x, b1.y, b1.z], [rf1.tip.x, rf1.tip.y, rf1.tip.z]]);
  // 아래: 엘보 → 대각 배관(X)
  const e2 = add(store.makeEquipment('elbow', { bore: '50A', x: 0, y: 0.9, z: 0, inDir: [0, 1, 0], outDir: [1, 0, 0], name: 'EL-2' }));
  const a2 = tip(e2, 'legA'), b2 = tip(e2, 'legB');
  pipe('50A', [[rs1.tip.x, rs1.tip.y, rs1.tip.z], [a2.x, a2.y, a2.z]]);
  pipe('50A', [[b2.x, b2.y, b2.z], [b2.x + 1.1, b2.y, b2.z]]);

  a.state.equipment = eq;
  a.state.pipes = pipes;
  a.rebuild();
  return { pipes: pipes.length, eq: eq.length };
}
