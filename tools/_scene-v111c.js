// v111 사례 C — 45° 엘보(elbow45) + 수직 꺾임. 2D 좌·우대각에서 호가 그려지는지.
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

  // ① 45° 엘보 — 수평 X → 대각(X+Z)
  const e1 = add(store.makeEquipment('elbow45', { bore: '100A', x: 0, y: 1.6, z: 0, inDir: [-1, 0, 0], outDir: [0.7071, 0, 0.7071], name: 'E45-1' }));
  const a1 = tip(e1, 'legA'), b1 = tip(e1, 'legB');
  pipe('100A', [[a1.x - 1.0, a1.y, a1.z], [a1.x, a1.y, a1.z]]);
  pipe('100A', [[b1.x, b1.y, b1.z], [b1.x + 1.0, b1.y, b1.z + 1.0]]);

  // ② 90° 엘보 — 수평 X → 수직 아래 (화면 밖으로 꺾임)
  const e2 = add(store.makeEquipment('elbow', { bore: '100A', x: 0, y: 1.6, z: 3.0, inDir: [-1, 0, 0], outDir: [0, -1, 0], name: 'EL-1' }));
  const a2 = tip(e2, 'legA'), b2 = tip(e2, 'legB');
  pipe('100A', [[a2.x - 1.0, a2.y, a2.z], [a2.x, a2.y, a2.z]]);
  pipe('100A', [[b2.x, b2.y, b2.z], [b2.x, b2.y - 1.0, b2.z]]);

  a.state.equipment = eq;
  a.state.pipes = pipes;
  a.rebuild();
  return { pipes: pipes.length, eq: eq.length };
}
