// v122 작업용 장면 — 사용자 캡처(`34442`·`34444`·`34447`)와 같은 복합 배관.
//  · 150A 헤더 + 90° 엘보 + 게이트밸브 2개
//  · 50A 수직 U자 점프(엘보 2개) — 자유 끝 2개
//  · 밸브 뒤쪽 50A 배관(엘보 1개)
//  · 평면에서 겹치지만 높이가 다른 배관 3+2가닥 (2D 에서 엉뚱한 엘보로 끌려가던 자리)
async () => {
  const a = window.__app;
  a.__store = await import('./js/store.js?v=121');
  a.__dxf = await import('./js/dxf.js?v=121');
  try { a.closeModal(); } catch (e) {}
  try { a.setTutorial(false); } catch (e) {}
  try { a.setDrawerOpen(false); } catch (e) {}
  try { a.setPadOpen(false); } catch (e) {}
  const dw = document.querySelector('#drawer'); if (dw) { dw.style.display = 'none'; dw.hidden = true; }

  const S = a.__store;
  const V = (x, y, z) => ({ x, y, z });
  a.__clear = () => {
    a.state.equipment.length = 0; a.state.pipes.length = 0; a.state.notes = [];
    a.selection = null; a.multiSel = []; a.multiMode = false; a.camAnim = null;
    a.focusView = null; a.pending = null;
  };
  a.__mkPipe = (bore, pts) => {
    const p = S.makePipe({ bore, points: pts.map((q) => ({ x: q.x, y: q.y, z: q.z })) });
    a.state.pipes.push(p); return p;
  };
  const nrm = (v) => { const l = Math.hypot(v.x, v.y, v.z) || 1; return V(v.x / l, v.y / l, v.z / l); };
  const addv = (p, v, s) => V(p.x + v.x * s, p.y + v.y * s, p.z + v.z * s);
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

  a.__scene = (kind) => {
    a.__clear();
    const X = V(1, 0, 0), Z = V(0, 0, 1), UP = V(0, 1, 0), DN = V(0, -1, 0);

    // ① 150A 헤더 — 왼쪽에서 와서 90° 엘보로 +Z 로 꺾인다 (EL 1.5)
    {
      const b = a.__bend('150A', 'elbow', V(0, 1.5, 0), X, Z);
      a.__mkPipe('150A', [V(-6, 1.5, 0), b.A]);
      a.__mkPipe('150A', [b.B, V(0, 1.5, 6)]);
    }
    // ② 헤더 위 게이트밸브 2개
    ['150A', '150A'].forEach((bore, i) => {
      const e = S.makeEquipment('valve', { bore, x: -2.2 - i * 1.6, y: 1.5, z: 0 });
      e.rot = 0;
      a.state.equipment.push(e);
    });
    // ③ 50A 수직 U자 점프 — 아래(EL 0.9)에서 올라가 헤더 위를 넘고 반대쪽으로 내려간다
    {
      const x0 = 0.06, z0 = -0.34;
      const x1 = x0 + 1.4, z1 = z0 + 1.4;
      const yBot = 0.9, yTop = 1.62;
      const b1 = a.__bend('50A', 'elbow', V(x0, yTop, z0), UP, X);
      const b2 = a.__bend('50A', 'elbow', V(x1, yTop, z1), X, DN);
      a.__mkPipe('50A', [V(x0, yBot, z0), b1.A]);
      a.__mkPipe('50A', [b1.B, b2.A]);
      a.__mkPipe('50A', [b2.B, V(x1, yBot, z1)]);
      // 밸브 뒤쪽으로 이어지는 50A 배관 — 엘보 하나로 위로 꺾인다
      const b3 = a.__bend('50A', 'elbow', V(-2.2, 1.5, 1.6), Z, UP);
      a.__mkPipe('50A', [V(-2.2, 1.5, 0.6), b3.A]);
      a.__mkPipe('50A', [b3.B, V(-2.2, 2.4, 1.6)]);
    }
    // ④ 같은 자리(평면)에서 높이만 다른 50A 가지관 3개
    for (let i = 0; i < 3; i += 1) {
      const y = 0.35 + i * 0.12;
      const b = a.__bend('50A', 'elbow', V(2.4 + i * 0.02, y, 2.4), X, UP);
      a.__mkPipe('50A', [V(0.9, y, 2.4), b.A]);
      a.__mkPipe('50A', [b.B, V(2.4 + i * 0.02, y + 0.9, 2.4)]);
    }
    // ⑤ 위층 수평 배관 — 끝이 **평면에서는** 헤더 엘보 접합면 바로 옆, 높이는 0.9m 위
    a.__mkPipe('50A', [V(-3.2, 2.4, 0.02), V(-0.15, 2.4, 0.02)]);
    // ⑥ 밸브 뒤쪽 위층 50A — 끝이 아래층 엘보 접합면 2D 근처
    a.__mkPipe('50A', [V(-3.6, 1.9, 0.0), V(-0.10, 1.9, 0.0)]);

    a.rebuild();
    return a.state.equipment.length + '장비 / ' + a.state.pipes.length + '배관';
  };
  return true;
}
