// v108 검증용 장면 — 2D 평면 티·엘보·인라인 부속 연결(이중선) 케이스
//  각 부속의 접합면(equipConnectFaces) 끝에 배관을 정확히 물린다.
() => {
  const a = window.__app;
  const store = a.__store;
  const eq = [];
  const pipes = [];
  const add = (e) => { eq.push(e); return e; };
  const pipe = (bore, pts) => {
    const p = store.makePipe({ bore, points: pts.map(([x, y, z]) => ({ x, y, z })) });
    pipes.push(p);
    return p;
  };
  const faceOf = (e, nid) => (store.equipConnectFaces(e) || []).find((f) => f.nid === nid);
  const tip = (e, nid) => {
    const f = faceOf(e, nid);
    return f ? f.tip : { x: e.x, y: e.y, z: e.z };
  };
  const P = (p) => [p.x, p.z];
  void P;

  // ── ① 티 (100A, 분기 위 = 화면 밖 라이저) ──────────────────────────────
  const t1 = add(store.makeEquipment('tee', { bore: '100A', x: 0, y: 1.2, z: 0, branch: 'up', name: 'TE-101' }));
  const a1 = tip(t1, 'runA'), b1 = tip(t1, 'runB'), c1 = tip(t1, 'branch');
  pipe('100A', [[a1.x - 1.6, a1.y, a1.z], [a1.x, a1.y, a1.z]]);
  pipe('100A', [[b1.x, b1.y, b1.z], [b1.x + 1.6, b1.y, b1.z]]);
  pipe('100A', [[c1.x, c1.y, c1.z], [c1.x, c1.y + 1.0, c1.z]]);

  // ── ② 티 (100A, 분기 앞 = 화면 안 평면 분기) ───────────────────────────
  const t2 = add(store.makeEquipment('tee', { bore: '100A', x: 4.2, y: 1.2, z: 0, branch: 'front', name: 'TE-102' }));
  const a2 = tip(t2, 'runA'), b2 = tip(t2, 'runB'), c2 = tip(t2, 'branch');
  pipe('100A', [[a2.x - 1.6, a2.y, a2.z], [a2.x, a2.y, a2.z]]);
  pipe('100A', [[b2.x, b2.y, b2.z], [b2.x + 1.6, b2.y, b2.z]]);
  pipe('100A', [[c2.x, c2.y, c2.z], [c2.x, c2.y, c2.z + 1.4]]);

  // ── ③ 엘보 90° — 두 다리 모두 평면 안 (X → Z) ──────────────────────────
  const e3 = add(store.makeEquipment('elbow', {
    bore: '100A', x: 0, y: 1.2, z: 3.4, inDir: [-1, 0, 0], outDir: [0, 0, 1], name: 'EL-101',
  }));
  const a3 = tip(e3, 'legA'), b3 = tip(e3, 'legB');
  pipe('100A', [[a3.x - 1.6, a3.y, a3.z], [a3.x, a3.y, a3.z]]);
  pipe('100A', [[b3.x, b3.y, b3.z], [b3.x, b3.y, b3.z + 1.6]]);

  // ── ④ 엘보 90° — 출구 다리가 수직(화면 밖) ─────────────────────────────
  const e4 = add(store.makeEquipment('elbow', {
    bore: '100A', x: 4.2, y: 1.2, z: 3.4, inDir: [-1, 0, 0], outDir: [0, 1, 0], name: 'EL-102',
  }));
  const a4 = tip(e4, 'legA'), b4 = tip(e4, 'legB');
  pipe('100A', [[a4.x - 1.6, a4.y, a4.z], [a4.x, a4.y, a4.z]]);
  pipe('100A', [[b4.x, b4.y, b4.z], [b4.x, b4.y + 1.2, b4.z]]);

  // ── ⑤ 엘보 45° — 두 다리 평면 안 ───────────────────────────────────────
  const e5 = add(store.makeEquipment('elbow45', {
    bore: '100A', x: 1.0, y: 1.2, z: 6.6, inDir: [-1, 0, 0], outDir: [-0.7071, 0, 0.7071], name: 'E45-101',
  }));
  const a5 = tip(e5, 'legA'), b5 = tip(e5, 'legB');
  pipe('100A', [[a5.x - 1.6, a5.y, a5.z], [a5.x, a5.y, a5.z]]);
  pipe('100A', [[b5.x, b5.y, b5.z], [b5.x + 1.2, b5.y, b5.z + 1.2]]);

  // ── ⑥ 인라인 부속 — 접합면 끝에 배관을 정확히 물린다 ────────────────────
  const rows = [
    ['valve', '100A'], ['ball', '100A'], ['check', '100A'], ['bfly', '100A'],
    ['yvalve', '100A'], ['reducer', '100A'], ['flange', '100A'], ['nipple', '100A'],
    ['union', '100A'], ['bellows', '100A'], ['cap', '100A'],
  ];
  const inline = [];
  rows.forEach(([type, bore], i) => {
    const z = 9.4 + i * 1.15;
    const e = add(store.makeEquipment(type, { bore, x: 1.0, y: 1.2, z, dir: [1, 0, 0], name: `${type}-${i}` }));
    const fs = (store.equipConnectFaces(e) || []).filter((f) => f && f.tip);
    // 유로 축 방향으로 가장 먼 두 면
    let f0 = null, f1 = null, best = 0;
    for (let m = 0; m < fs.length; m += 1) {
      for (let n = m + 1; n < fs.length; n += 1) {
        const d = Math.hypot(fs[m].tip.x - fs[n].tip.x, fs[m].tip.y - fs[n].tip.y, fs[m].tip.z - fs[n].tip.z);
        if (d > best) { best = d; f0 = fs[m]; f1 = fs[n]; }
      }
    }
    if (!f0) return;
    inline.push({ type, z, f0: f0.tip, f1: f1.tip });
    pipe(bore, [[f0.tip.x - 1.4, f0.tip.y, f0.tip.z], [f0.tip.x, f0.tip.y, f0.tip.z]]);
    pipe(bore, [[f1.tip.x, f1.tip.y, f1.tip.z], [f1.tip.x + 1.4, f1.tip.y, f1.tip.z]]);
  });


  // ── ⑦ 티 — 분기는 3D 위(라이저)인데 분기 배관은 평면 안 + 본관 배관이 6cm 짧다 (사용자 34008 재현)
  const t7 = add(store.makeEquipment('tee', { bore: '50A', x: 0, y: 1.2, z: 26, branch: 'up', name: 'TE-107' }));
  const a7 = tip(t7, 'runA'), b7 = tip(t7, 'runB');
  pipe('50A', [[a7.x - 1.6, a7.y, a7.z], [a7.x - 0.06, a7.y, a7.z]]);
  pipe('50A', [[b7.x + 0.06, b7.y, b7.z], [b7.x + 1.6, b7.y, b7.z]]);
  pipe('50A', [[t7.x, t7.y, t7.z], [t7.x, t7.y, t7.z - 1.4]]);

  // ── ⑧ 밸브 — 양쪽 배관이 접합면에서 6cm 떨어져 있다
  const v8 = add(store.makeEquipment('valve', { bore: '100A', x: 2.6, y: 1.2, z: 26, dir: [1, 0, 0], name: 'GV-108' }));
  const f8 = (store.equipConnectFaces(v8) || []).filter((f) => f && f.tip);
  const x8 = [Math.min(...f8.map((f) => f.tip.x)), Math.max(...f8.map((f) => f.tip.x))];
  pipe('100A', [[x8[0] - 1.4, 1.2, 26], [x8[0] - 0.06, 1.2, 26]]);
  pipe('100A', [[x8[1] + 0.06, 1.2, 26], [x8[1] + 1.4, 1.2, 26]]);

  a.state.equipment = eq;
  a.state.pipes = pipes;
  a.rebuild();
  return { pipes: pipes.length, eq: eq.length, inline: inline.map((r) => r.type) };
}
