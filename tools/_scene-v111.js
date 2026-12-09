// v111 검증용 장면 — P&ID 레듀샤 방향 · 엘보 겹침 · 수직관 직선성
//  · 사용자 캡처(2026-12-09 `34133`·`34135`)처럼 **대각(우대각) 보기에서 수직으로 내려오는 배관**을 만든다.
//  · ① 100A 수평 → 엘보 → 수직 100A → 레듀샤 100×50(축소) → 50A → 엘보 → 50A 수평
//  · ② 50A 수평 → 엘보 → 수직 50A → 레듀샤 50×100(확장) → 100A → 엘보 → 100A 수평
//  · ③ 두 레듀샤를 수직관 가운데에 붙여 놓은 경우 (캡처처럼 삼각형 두 개가 이웃)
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

  // ── ① 100A → 50A 축소 (수직으로 내려가며 좁아진다) ─────────────────────
  const e1 = add(store.makeEquipment('elbow', { bore: '100A', x: 0, y: 2.2, z: 0, inDir: [-1, 0, 0], outDir: [0, -1, 0], name: 'EL-1' }));
  const a1 = tip(e1, 'legA'), b1 = tip(e1, 'legB');
  pipe('100A', [[a1.x - 1.8, a1.y, a1.z], [a1.x, a1.y, a1.z]]);
  const r1 = add(store.makeEquipment('reducer', { bore1: '100A', bore2: '50A', x: b1.x, y: b1.y - 0.18, z: b1.z, dir: [0, -1, 0], name: 'RD-1' }));
  const rf1 = face(r1, 'faceA'), rs1 = face(r1, 'faceB');
  pipe('100A', [[b1.x, b1.y, b1.z], [rf1.tip.x, rf1.tip.y, rf1.tip.z]]);
  const e2 = add(store.makeEquipment('elbow', { bore: '50A', x: 0, y: 0.8, z: 0, inDir: [0, 1, 0], outDir: [1, 0, 0], name: 'EL-2' }));
  const a2 = tip(e2, 'legA'), b2 = tip(e2, 'legB');
  pipe('50A', [[rs1.tip.x, rs1.tip.y, rs1.tip.z], [a2.x, a2.y, a2.z]]);
  pipe('50A', [[b2.x, b2.y, b2.z], [b2.x + 1.8, b2.y, b2.z]]);

  // ── ② 50A → 100A 확장 (수직으로 내려가며 넓어진다) ─────────────────────
  const e3 = add(store.makeEquipment('elbow', { bore: '50A', x: 0, y: 2.2, z: 3.2, inDir: [-1, 0, 0], outDir: [0, -1, 0], name: 'EL-3' }));
  const a3 = tip(e3, 'legA'), b3 = tip(e3, 'legB');
  pipe('50A', [[a3.x - 1.8, a3.y, a3.z], [a3.x, a3.y, a3.z]]);
  const r2 = add(store.makeEquipment('reducer', { bore1: '50A', bore2: '100A', x: b3.x, y: b3.y - 0.18, z: b3.z, dir: [0, -1, 0], name: 'RD-2' }));
  const rf2 = face(r2, 'faceA'), rs2 = face(r2, 'faceB');
  pipe('50A', [[b3.x, b3.y, b3.z], [rf2.tip.x, rf2.tip.y, rf2.tip.z]]);
  const e4 = add(store.makeEquipment('elbow', { bore: '100A', x: 0, y: 0.8, z: 3.2, inDir: [0, 1, 0], outDir: [1, 0, 0], name: 'EL-4' }));
  const a4 = tip(e4, 'legA'), b4 = tip(e4, 'legB');
  pipe('100A', [[rs2.tip.x, rs2.tip.y, rs2.tip.z], [a4.x, a4.y, a4.z]]);
  pipe('100A', [[b4.x, b4.y, b4.z], [b4.x + 1.8, b4.y, b4.z]]);

  // ── ③ 수직관 가운데 레듀샤 두 개가 이웃한 경우 ───────────────────────────
  const r3 = add(store.makeEquipment('reducer', { bore1: '100A', bore2: '50A', x: 0, y: 1.7, z: 6.4, dir: [0, -1, 0], name: 'RD-3' }));
  const r3a = face(r3, 'faceA'), r3b = face(r3, 'faceB');
  const r4 = add(store.makeEquipment('reducer', { bore1: '50A', bore2: '100A', x: 0, y: r3b.tip.y - 0.06, z: 6.4, dir: [0, -1, 0], name: 'RD-4' }));
  const r4a = face(r4, 'faceA'), r4b = face(r4, 'faceB');
  pipe('100A', [[0, 2.4, 6.4], [r3a.tip.x, r3a.tip.y, r3a.tip.z]]);
  pipe('50A', [[r3b.tip.x, r3b.tip.y, r3b.tip.z], [r4a.tip.x, r4a.tip.y, r4a.tip.z]]);
  pipe('100A', [[r4b.tip.x, r4b.tip.y, r4b.tip.z], [0, 0.6, 6.4]]);

  // ── ④ 100A 수평에서 수직으로 꺾이는 엘보 (캡처 위쪽 모서리) ──────────────
  const e5 = add(store.makeEquipment('elbow', { bore: '100A', x: 0, y: 2.2, z: 9.4, inDir: [-1, 0, 0], outDir: [0, -1, 0], name: 'EL-5' }));
  const a5 = tip(e5, 'legA'), b5 = tip(e5, 'legB');
  pipe('100A', [[a5.x - 1.8, a5.y, a5.z], [a5.x, a5.y, a5.z]]);
  pipe('100A', [[b5.x, b5.y, b5.z], [b5.x, 0.6, b5.z]]);

  a.state.equipment = eq;
  a.state.pipes = pipes;
  a.rebuild();
  return { pipes: pipes.length, eq: eq.length };
}
