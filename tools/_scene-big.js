
() => {
  const a = window.__app;
  const store = a.__store;
  const eqs = [];
  // 사각 탱크 3대 (나란히)
  const tanks = [];
  for (let i = 0; i < 3; i += 1) {
    const e = store.makeEquipment('rtank', { x: i * 3.4, y: 0, z: 0, w: 2.4, h: 1.8, d: 1.8, name: `RT-10${i + 1}` });
    tanks.push(e); eqs.push(e);
  }
  // 열교환기 1대 (앞쪽 왼편)
  const hx = store.makeEquipment('hx', { x: -5.4, y: 0, z: -2.6, w: 2.8, h: 0.8, d: 0.8, name: 'E-101' });
  eqs.push(hx);
  // 원심펌프 3대 — 0° · 90° · 180° 로 돌려 방향 표시를 검증한다
  const pumps = [];
  [0, 90, 180].forEach((rot, i) => {
    const e = store.makeEquipment('pump', { x: 0.7 + i * 3.4, y: 0, z: -3.6, rot, name: `P-10${i + 1}` });
    pumps.push(e); eqs.push(e);
  });
  a.state.equipment = eqs;
  a.state.pipes = [];
  a.rebuild();

  const nz = (e) => store.equipNozzles(e);
  let pipes = 0;
  const run = (bore, start, segs) => {
    a.cmdBore = bore;
    a.cmdCursor = { x: start[0], y: start[1], z: start[2] };
    const ops = [{ op: 'bore', bore }].concat(segs);
    a.execOps(ops, { source: 'test' });
    pipes += segs.length;
  };
  const S = (axis, sign, m) => ({ op: 'seg', axis, sign, meters: m });

  const HEAD_Y = 3.1, HEAD_Z = -5.2;
  // ① 메인 헤더(150A) — 12m, 왼쪽에서 오른쪽으로 (밸브 자리 남김)
  run('150A', [-8.0, HEAD_Y, HEAD_Z], [S('x', 1, 4.0), S('x', 1, 4.0), S('x', 1, 4.0)]);
  // ② 탱크마다: 상부 노즐 → 위 → 헤더로
  tanks.forEach((t, i) => {
    const top = nz(t).find((n) => n.face === 'top');
    if (!top) return;
    const p = top.tip;
    run('80A', [p.x, p.y, p.z], [S('y', 1, 0.9), S('z', -1, 2.0), S('z', -1, 1.6), S('y', 1, 1.2)]);
  });
  // ③ 펌프마다: 토출(OUT) → 위 → 헤더 / 흡입(IN) ← 탱크 측면
  pumps.forEach((pu, i) => {
    const out = nz(pu).find((n) => n.dir === 'out');
    const inn = nz(pu).find((n) => n.dir === 'in');
    if (out) run('100A', [out.tip.x, out.tip.y, out.tip.z], [S('y', 1, 0.8), S('z', -1, 1.0), S('y', 1, 0.9)]);
    if (inn) {
      const t = tanks[i];
      const side = nz(t).find((n) => n.face === 'right');
      const sp = side ? side.tip : { x: t.x + 1.2, y: 0.9, z: t.z };
      run('100A', [sp.x, sp.y, sp.z], [S('x', 1, 0.7), S('z', -1, 1.6), S('z', -1, 1.4)]);
    }
  });
  // ④ 열교환기 4노즐 배관
  const hn = nz(hx);
  ['up', 'down', 'front', 'back'].forEach((d, k) => {
    const n = hn.find((x) => x.dir === d);
    if (!n) return;
    if (d === 'up') run('50A', [n.tip.x, n.tip.y, n.tip.z], [S('y', 1, 1.2), S('x', 1, 1.2), S('z', -1, 1.0)]);
    else if (d === 'down') run('50A', [n.tip.x, n.tip.y, n.tip.z], [S('z', 1, 1.4), S('x', -1, 0.8)]);
    else if (d === 'front') run('80A', [n.tip.x, n.tip.y, n.tip.z], [S('z', 1, 1.6), S('x', 1, 1.4), S('z', 1, 0.8)]);
    else run('80A', [n.tip.x, n.tip.y, n.tip.z], [S('x', 1, 1.0), S('y', 1, 0.8)]);
  });
  // ⑤ 드레인·벤트 계통(작은 배관 10개) — 탱크 앞쪽에 모아 놓는다
  for (let i = 0; i < 5; i += 1) {
    const x = -2.0 + i * 0.8;
    run('25A', [x, 0.35, 2.2], [S('z', 1, 1.0), S('x', 1, 0.6)]);
  }
  // ⑥ 계기·벤트 루프 12개 — 앞쪽 빈 바닥에 펼쳐 놓는다
  for (let i = 0; i < 6; i += 1) {
    const x = -4.0 + i * 1.1;
    run('40A', [x, 0.6, 4.2], [S('z', 1, 0.9), S('y', 1, 0.7), S('x', 1, 0.6)]);
  }
  a.rebuild();

  // 밸브 15개 — 배관 구간 위에 (일부는 살짝 비껴 놓아 2D 스냅을 확인한다)
  const pick = (i, k) => a.state.pipes[i].points[k];
  const mid = (p, q) => ({ x: (p.x + q.x) / 2, y: (p.y + q.y) / 2, z: (p.z + q.z) / 2 });
  const dirOf = (p, q) => {
    const d = { x: q.x - p.x, y: q.y - p.y, z: q.z - p.z };
    const L = Math.hypot(d.x, d.y, d.z) || 1;
    return [d.x / L, d.y / L, d.z / L];
  };
  let vi = 0;
  const plan = [
    ['valve', 0.21], ['valve', 0.3], ['ball', 0.234], ['check', 0.108], ['bfly', 0.174],
    ['valve', 0.21], ['yvalve', 0.296], ['ball', 0.234], ['check', 0.108], ['valve', 0.3],
    ['bfly', 0.174], ['ball', 0.234], ['valve', 0.21], ['check', 0.108], ['valve', 0.3],
  ];
  const boreOf = ['150A', '150A', '100A', '100A', '80A', '80A', '80A', '50A', '50A', '25A', '25A', '80A', '100A', '150A', '80A'];
  plan.forEach(([type, w], k) => {
    const pi = (k * 2) % a.state.pipes.length;
    const pts = a.state.pipes[pi].points;
    if (pts.length < 2) return;
    const m = mid(pts[0], pts[1]);
    // 짝수 번째는 배관 위 정확히, 홀수 번째는 12cm 비껴 놓는다(스냅 확인)
    if (k % 2) m.z += 0.12;
    const e = store.makeEquipment(type, {
      bore: boreOf[k % boreOf.length], x: m.x, y: m.y, z: m.z, w, dir: dirOf(pts[0], pts[1]),
      name: `${type === 'valve' ? 'GV' : type === 'ball' ? 'BV' : type === 'check' ? 'CV' : type === 'bfly' ? 'BF' : 'YV'}-${101 + vi}`,
    });
    a.state.equipment.push(e);
    vi += 1;
  });
  a.rebuild();
  return { pipes: a.state.pipes.length, eq: a.state.equipment.length, valves: vi };
}
