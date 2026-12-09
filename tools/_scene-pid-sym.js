// v109 검증용 장면 — P&ID 기호 정비(레듀샤 삼각형·밸브류·플랜지·캡·계기)
//  · 부속마다 유로 축 ±X 로 배관을 접합면에 정확히 물린다 (가로 한 줄).
//  · z 를 1.6m 씩 띄워 겹치지 않게 놓는다.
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
  // 유로 축(X) 방향 양끝 면
  const farFaces = (e) => {
    const fs = (store.equipConnectFaces(e) || []).filter((f) => f && f.tip);
    let f0 = null, f1 = null, best = -1;
    for (let i = 0; i < fs.length; i += 1) {
      for (let j = i + 1; j < fs.length; j += 1) {
        const d = Math.hypot(fs[i].tip.x - fs[j].tip.x, fs[i].tip.y - fs[j].tip.y, fs[i].tip.z - fs[j].tip.z);
        if (d > best) { best = d; f0 = fs[i]; f1 = fs[j]; }
      }
    }
    return [f0, f1];
  };

  let z = 0;
  const rows = [
    ['valve', { bore: '100A' }],
    ['ball', { bore: '100A' }],
    ['bfly', { bore: '150A' }],
    ['check', { bore: '100A' }],
    ['yvalve', { bore: '100A' }],
    ['reducer', { bore1: '150A', bore2: '100A' }],
    ['reducer', { bore1: '100A', bore2: '50A' }],
    ['flange', { bore: '100A' }],
    ['nipple', { bore: '50A' }],
    ['union', { bore: '100A' }],
    ['bellows', { bore: '100A' }],
    ['cap', { bore: '100A' }],
    ['flow', { bore: '100A' }],
  ];
  rows.forEach(([type, extra], i) => {
    z = i * 1.7;
    const e = store.makeEquipment(type, { ...extra, x: 0, y: 1.2, z, dir: [1, 0, 0], name: `${type}-${i + 1}` });
    eq.push(e);
    const [f0, f1] = farFaces(e);
    if (!f0) return;
    const bore = extra.bore || extra.bore1 || '100A';
    pipe(bore, [[f0.tip.x - 1.4, f0.tip.y, f0.tip.z], [f0.tip.x, f0.tip.y, f0.tip.z]]);
    pipe(bore, [[f1.tip.x, f1.tip.y, f1.tip.z], [f1.tip.x + 1.4, f1.tip.y, f1.tip.z]]);
  });

  // ── 계기 — 배관 위에 바로 꽂힌 압력계·온도계 ──────────────────────────
  const gz = rows.length * 1.7;
  pipe('100A', [[-1.4, 1.2, gz], [1.4, 1.2, gz]]);
  const pg = store.makeEquipment('gauge', { bore: '100A', x: 0, y: 1.2, z: gz, name: 'PG-101' });
  eq.push(pg);
  try { a.attachGaugeToPipe(pipes, pg); } catch (err) { /* 무시 */ }
  const tg = store.makeEquipment('thermometer', { bore: '100A', x: 0.9, y: 1.2, z: gz, name: 'TG-101' });
  eq.push(tg);
  try { a.attachGaugeToPipe(pipes, tg); } catch (err) { /* 무시 */ }

  // ── 안전밸브 — 수직 배관 위 ────────────────────────────────────────────
  const sz = gz + 1.7;
  const sv = store.makeEquipment('safety_valve', { bore: '100A', x: 0, y: 1.2, z: sz, name: 'SV-101' });
  eq.push(sv);
  const sf = (store.equipConnectFaces(sv) || []).filter((f) => f && f.tip);
  const inlet = sf.find((f) => f.nid === 'inlet');
  if (inlet) pipe('100A', [[inlet.tip.x, Math.max(0, inlet.tip.y - 1.0), inlet.tip.z], [inlet.tip.x, inlet.tip.y, inlet.tip.z]]);

  a.state.equipment = eq;
  a.state.pipes = pipes;
  a.rebuild();
  return { pipes: pipes.length, eq: eq.length, types: rows.map((r) => r[0]) };
}
