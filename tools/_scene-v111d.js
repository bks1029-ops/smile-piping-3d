// v111 사례 D — 45° 엘보 하나만 (2D 대각에서 호 확인용)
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
  const tip = (e, nid) => {
    const f = (store.equipConnectFaces(e) || []).find((q) => q.nid === nid);
    return f ? f.tip : { x: e.x, y: e.y, z: e.z };
  };
  const e1 = store.makeEquipment('elbow45', { bore: '100A', x: 0, y: 0, z: 0, inDir: [-1, 0, 0], outDir: [0.7071, 0, 0.7071], name: 'E45-1' });
  eq.push(e1);
  const a1 = tip(e1, 'legA'), b1 = tip(e1, 'legB');
  pipe('100A', [[a1.x - 1.0, a1.y, a1.z], [a1.x, a1.y, a1.z]]);
  pipe('100A', [[b1.x, b1.y, b1.z], [b1.x + 1.0, b1.y, b1.z + 1.0]]);
  a.state.equipment = eq;
  a.state.pipes = pipes;
  a.rebuild();
  return { pipes: pipes.length, eq: eq.length, a1, b1 };
}
