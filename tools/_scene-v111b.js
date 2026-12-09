// v111 사례 B — 실제 현장 장면처럼 **끝점이 몇 cm 어긋난** 배관 (사용자 `34133`·`34135`의 흐물흐물 재현)
//  · 100A 대각 배관 끝이 엘보 면에서 4cm 모자라고 1.5cm 옆으로 비켜 있다.
//  · 레듀샤 100×50 양쪽 배관이 면에서 5cm 떨어져 있다.
//  · 아래 엘보는 대각(Z) 배관과 만난다.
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

  const e1 = add(store.makeEquipment('elbow', { bore: '100A', x: 0, y: 2.4, z: 0, inDir: [-1, 0, 0], outDir: [0, -1, 0], name: 'EL-1' }));
  const a1 = tip(e1, 'legA'), b1 = tip(e1, 'legB');
  pipe('100A', [[a1.x - 1.3, a1.y + 0.04, a1.z + 0.015], [a1.x - 0.04, a1.y + 0.02, a1.z + 0.015]]);
  const r1 = add(store.makeEquipment('reducer', { bore1: '100A', bore2: '50A', x: b1.x + 0.012, y: b1.y - 0.16, z: b1.z, dir: [0, -1, 0], name: 'RD-1' }));
  const rf1 = face(r1, 'faceA'), rs1 = face(r1, 'faceB');
  pipe('100A', [[b1.x, b1.y, b1.z], [rf1.tip.x - 0.02, rf1.tip.y - 0.05, rf1.tip.z + 0.01]]);
  const e2 = add(store.makeEquipment('elbow', { bore: '50A', x: 0.02, y: 0.9, z: 0, inDir: [0, 1, 0], outDir: [0, 0, 1], name: 'EL-2' }));
  const a2 = tip(e2, 'legA'), b2 = tip(e2, 'legB');
  pipe('50A', [[rs1.tip.x - 0.03, rs1.tip.y - 0.05, rs1.tip.z], [a2.x, a2.y + 0.05, a2.z + 0.02]]);
  pipe('50A', [[b2.x, b2.y, b2.z + 0.03], [b2.x + 0.03, b2.y, b2.z + 1.2]]);

  a.state.equipment = eq;
  a.state.pipes = pipes;
  a.rebuild();
  return { pipes: pipes.length, eq: eq.length };
}
