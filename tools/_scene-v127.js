// v127 작업·검증용 장면 — 펌프(횡형·입형), 열교환기, 밸브류, 90°/45° 꺾임이 모두 있는 복합 배관.
//  사용자 캡처(2026-12-17 아침): "2d랑 p&id는 이게 최선이야?" · "펌프랑 열교환기 모양 못알아보겠다"
//  밸브류는 실제 앱에서처럼 배관을 접합면에서 나눠 끼워 넣는다(배관이 밸브를 관통하지 않게).
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=127');
  a.__dxf = await import('./js/dxf.js?v=127');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }

  const S = a.__store;
  const V = (x, y, z) => ({ x, y, z });
  const nrm = (v) => { const l = Math.hypot(v.x, v.y, v.z) || 1; return V(v.x / l, v.y / l, v.z / l); };
  const addv = (p, v, s) => V(p.x + v.x * s, p.y + v.y * s, p.z + v.z * s);

  a.__clear = () => {
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.focusView = null; a.pending = null;
  };
  a.__mkPipe = (bore, pts, color) => {
    const p = S.makePipe({ bore, points: pts.map((q) => ({ x: q.x, y: q.y, z: q.z })), color });
    a.state.pipes.push(p); return p;
  };
  // 꺾임(elbow: 90° / elbow45: 45°) — 코너 P 에서 tIn 방향으로 들어와 tOut 방향으로 나간다.
  a.__bend = (bore, type, P, tIn, tOut) => {
    const t1 = nrm(tIn), t2 = nrm(tOut);
    const f = S.elbowDims(type, bore).face;
    const c = addv(P, t1, f);
    const e = S.makeEquipment(type, {
      bore, x: c.x, y: c.y, z: c.z,
      inDir: [-t1.x, -t1.y, -t1.z], outDir: [t2.x, t2.y, t2.z],
    });
    a.state.equipment.push(e);
    const faces = (S.equipConnectFaces(e) || []);
    const A = faces.find((q) => q.nid === 'legA') || faces[0];
    const B = faces.find((q) => q.nid === 'legB') || faces[1];
    return { e, A: A && A.tip, B: B && B.tip };
  };
  // 직선 한 구간 — 중간에 밸브류(valves: [{type,name,at,opts}])를 접합면에서 나눠 끼운다.
  a.__seg = (start, dir, len, bore, valves) => {
    let cur = V(start.x, start.y, start.z);
    const endPt = addv(cur, dir, len);
    const list = (valves || []).slice().sort((m, n) => m.at - n.at);
    list.forEach((spec) => {
      const c = addv(start, dir, spec.at);
      const e = S.makeEquipment(spec.type, Object.assign({
        bore, x: c.x, y: c.y, z: c.z, dir: [dir.x, dir.y, dir.z],
      }, spec.opts || {}, spec.name ? { name: spec.name } : {}));
      a.state.equipment.push(e);
      const fs = (S.equipConnectFaces(e) || []).filter((f) => f && f.tip);
      const along = (f) => (f.tip.x - c.x) * dir.x + (f.tip.y - c.y) * dir.y + (f.tip.z - c.z) * dir.z;
      fs.sort((p, q) => along(p) - along(q));
      const fIn = fs[0], fOut = fs[fs.length - 1];
      if (fIn) a.__mkPipe(bore, [cur, fIn.tip]);
      if (fOut) cur = V(fOut.tip.x, fOut.tip.y, fOut.tip.z);
    });
    a.__mkPipe(bore, [cur, endPt]);
    return endPt;
  };
  // 노즐 끝(T)에서 방향·길이 목록대로 배관을 긋는다. 꺾이는 자리마다 엘보를 넣는다.
  //  valvesBySeg[i] = 그 구간에 끼울 밸브 목록(선택)
  a.__route = (T, bore, dirs, lens, bendType, valvesBySeg) => {
    let cur = V(T.x, T.y, T.z);
    for (let i = 0; i < dirs.length; i += 1) {
      if (i === dirs.length - 1) {
        cur = a.__seg(cur, dirs[i], lens[i], bore, valvesBySeg && valvesBySeg[i]);
      } else {
        // 꺾임까지 직관(밸브 포함)을 긋고, 코너에서 엘보로 이어 다음 방향으로
        const corner = addv(cur, dirs[i], lens[i]);
        const vs = (valvesBySeg && valvesBySeg[i]) || [];
        if (vs.length) {
          const last = vs.reduce((m, n) => Math.max(m, n.at || 0), 0);
          if (last < lens[i] - 0.25) {
            // 꺾임 직전까지 밸브 포함 구간을 긋고 코너는 엘보 접합면으로
            const b = a.__bend(bore, bendType || 'elbow', corner, dirs[i], dirs[i + 1]);
            // 밸브를 포함한 직관: cur → 엘보 A 까지
            const bLen = Math.hypot(b.A.x - cur.x, b.A.y - cur.y, b.A.z - cur.z);
            a.__seg(cur, dirs[i], bLen, bore, vs);
            cur = b.B;
            continue;
          }
        }
        const b = a.__bend(bore, bendType || 'elbow', corner, dirs[i], dirs[i + 1]);
        a.__mkPipe(bore, [cur, b.A]);
        cur = b.B;
      }
    }
    return cur;
  };
  a.__noz = (e, dir) => (S.equipNozzles(e) || []).find((n) => n.dir === dir);

  a.__scene = (kind) => {
    a.__clear();
    const X = V(1, 0, 0), NX = V(-1, 0, 0), Z = V(0, 0, 1), NZ = V(0, 0, -1);
    const UP = V(0, 1, 0), DN = V(0, -1, 0);
    const kindName = kind || 'main';

    // ── P-101 횡형 엔드석션 펌프 ────────────────────────────────────────
    const p1 = S.makeEquipment('pump', { name: 'P-101', pumpType: 'horizontal', x: -3.2, y: 0, z: 0 });
    a.state.equipment.push(p1);
    {
      const ni = a.__noz(p1, 'in'), no = a.__noz(p1, 'out');
      // 흡입: -X 0.55 → +Z 1.55 (GV-101) → +X 0.9
      a.__route(ni.tip, '150A', [NX, Z, X], [0.55, 1.55, 0.9], null, [null, [{ type: 'valve', name: 'GV-101', at: 0.78 }], null]);
      // 토출: +Y 0.85 → +X 1.55 (GV-102) → +Z 1.15 (CV-101) → +X 0.55
      a.__route(no.tip, '100A', [UP, X, Z, X], [0.85, 1.55, 1.15, 0.55], null, [null, [{ type: 'valve', name: 'GV-102', at: 0.78 }], [{ type: 'check', name: 'CV-101', at: 0.58 }], null]);
    }

    // ── P-102 입형 인라인 펌프 ─────────────────────────────────────────
    const p2 = S.makeEquipment('pump', { name: 'P-102', pumpType: 'vertical', x: 0.35, y: 0, z: 0 });
    a.state.equipment.push(p2);
    {
      const ni = a.__noz(p2, 'in'), no = a.__noz(p2, 'out');
      // 흡입: -X 0.45 → +Y 1.05 → -X 0.65 → +Z 0.5
      a.__route(ni.tip, '100A', [NX, UP, NX, Z], [0.45, 1.05, 0.65, 0.5]);
      // 토출: +X 0.55 → +Z 1.35 (BV-101) → +Y 0.5 → +X 0.4
      a.__route(no.tip, '100A', [X, Z, UP, X], [0.55, 1.35, 0.5, 0.4], null, [null, [{ type: 'ball', name: 'BV-101', at: 0.68 }], null, null]);
    }

    // ── P-103 입형 다단 부스터 펌프 ────────────────────────────────────
    const p3 = S.makeEquipment('mpump', { name: 'P-103', x: 0.35, y: 0, z: -2.05 });
    a.state.equipment.push(p3);
    {
      const ni = a.__noz(p3, 'in'), no = a.__noz(p3, 'out');
      a.__route(ni.tip, '100A', [NX], [0.9]);
      a.__route(no.tip, '100A', [X, UP, X], [0.45, 0.75, 0.55]);
    }

    // ── E-101 열교환기(쉘앤튜브) ───────────────────────────────────────
    const hx = S.makeEquipment('hx', { name: 'E-101', x: 3.45, y: 0, z: 2.35 });
    a.state.equipment.push(hx);
    {
      const nz = S.equipNozzles(hx) || [];
      const nu = nz.find((n) => n.dir === 'up'), nd = nz.find((n) => n.dir === 'down');
      if (nu) {
        // 상단: +Y 0.55 → -Z 1.05 (BF-101) → -X 0.9
        a.__route(nu.tip, nu.bore, [UP, NZ, NX], [0.55, 1.05, 0.9], null, [null, [{ type: 'bfly', name: 'BF-101', at: 0.52 }], null]);
      }
      if (nd) {
        // 하단 드레인: -Y 0.22 → +Z 0.75
        a.__route(nd.tip, nd.bore, [DN, Z], [0.22, 0.75]);
      }
    }

    // ── 45° 오프셋 배관 (위층) ─────────────────────────────────────────
    {
      const D = nrm(V(1, 0, 1));                 // XZ 45° 대각
      const start = V(-1.15, 2.05, -1.65);
      const b1 = a.__bend('100A', 'elbow45', V(-0.35, 2.05, -1.65), X, D);
      a.__mkPipe('100A', [start, b1.A]);
      const b2 = a.__bend('100A', 'elbow45', addv(b1.B, D, 0.62), D, Z);
      a.__mkPipe('100A', [b1.B, b2.A]);
      a.__mkPipe('100A', [b2.B, addv(b2.B, Z, 0.62)]);
    }

    // ── 좁은 꺾임 구간 (사용자 첫 캡처와 같은 밀집 배치) ──────────────
    // 50A 두 가닥이 나란히 지그재그로 꺾이며 게이트밸브가 붙어 있는 구간.
    {
      for (let k = 0; k < 2; k += 1) {
        const zz = -0.95 - k * 0.34;
        const yy = 1.25 + k * 0.16;
        const s0 = V(1.55, yy, zz);
        let cur = s0;
        const b1 = a.__bend('50A', 'elbow', addv(s0, X, 0.46), X, Z);
        a.__seg(cur, X, Math.hypot(b1.A.x - cur.x, b1.A.y - cur.y, b1.A.z - cur.z), '50A',
          [{ type: 'valve', at: 0.15 }]);
        cur = b1.B;
        const b2 = a.__bend('50A', 'elbow', addv(b1.B, Z, 0.26), Z, X);
        a.__mkPipe('50A', [cur, b2.A]);
        cur = b2.B;
        const b3 = a.__bend('50A', 'elbow', addv(b2.B, X, 0.46), X, Z);
        a.__seg(cur, X, Math.hypot(b3.A.x - cur.x, b3.A.y - cur.y, b3.A.z - cur.z), '50A',
          [{ type: 'valve', at: 0.2 }]);
        cur = b3.B;
        a.__mkPipe('50A', [cur, addv(cur, Z, 0.38)]);
      }
    }

    // ── 탱크 · 사각 탱크 · 헤더 (P&ID 보기 확인용) ────────────────────
    const tk = S.makeEquipment('rtank', { name: 'T-101', x: 4.1, y: 0, z: -2.2, w: 1.6, h: 1.4, d: 1.2 });
    a.state.equipment.push(tk);
    a.state.equipment.push(S.makeEquipment('header', { name: 'HDR-101', x: -1.0, y: 0, z: 3.35, w: 2.0, h: 0.32, d: 0.32 }));

    a.rebuild();
    return { equipment: a.state.equipment.length, pipes: a.state.pipes.length, kind: kindName };
  };
  return true;
}
