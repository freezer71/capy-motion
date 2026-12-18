// A person, seen in profile and looking right. The pose is made of JOINT ANGLES, so an elbow or a knee can only fold the way it does in a body.
// Angles in degrees. Limbs: 0 hangs straight down, 90 points forward, 180 straight up. Folds (elbow, knee) are always >= 0.
// pose: p hip joint, lp lean of the pelvis, lc lean of the chest, hd head, nA/fA [upper arm, elbow], nL/fL [thigh, knee, toes down], tw twist of the shoulders
const HU = (() => { const rad = Math.PI / 180, D = { th: 106, sn: 102, sole: 18, ua: 68, fa: 63, pel: 46, che: 72 };
  const dir = (a, l) => [Math.sin(a * rad) * l, Math.cos(a * rad) * l], add = (a, b) => [a[0] + b[0], a[1] + b[1]], rotv = (v, a) => { const c = Math.cos(a * rad), s = Math.sin(a * rad); return [v[0] * c - v[1] * s, v[0] * s + v[1] * c]; };
  // a curve through keys that never overshoots and never stops on a key (monotone cubic)
  const cur = (t, K) => { const N = K.length; if (t <= K[0][0]) return K[0][1]; if (t >= K[N - 1][0]) return K[N - 1][1]; let i = 0; while (t >= K[i + 1][0]) i++; const sl = (j) => (K[j + 1][1] - K[j][1]) / (K[j + 1][0] - K[j][0]), tg = (j) => { if (j === 0 || j === N - 1) return 0; const a = sl(j - 1), b = sl(j); return a * b <= 0 ? 0 : 2 * a * b / (a + b); }, h = K[i + 1][0] - K[i][0], u = (t - K[i][0]) / h, u2 = u * u, u3 = u2 * u; return (2 * u3 - 3 * u2 + 1) * K[i][1] + (u3 - 2 * u2 + u) * h * tg(i) + (3 * u2 - 2 * u3) * K[i + 1][1] + (u3 - u2) * h * tg(i + 1); };
  const curs = (t, K) => K[0][1].map((_, j) => cur(t, K.map((k) => [k[0], k[1][j]])));
  const fold = (v, l1, l2, s) => { const d = cl(Math.hypot(v[0], v[1]), Math.abs(l1 - l2) + 2, (l1 + l2) * 0.998), a = Math.atan2(v[0], v[1]) / rad, b = Math.acos(cl((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1)) / rad, e = 180 - Math.acos(cl((l1 * l1 + l2 * l2 - d * d) / (2 * l1 * l2), -1, 1)) / rad; return [a + s * b, e]; };
  const armTo = (v) => { const r = fold(v, D.ua, D.fa, -1); if (r[0] < -130) r[0] += 360; return r; }, legTo = (v) => fold(v, D.th, D.sn, 1);
  // every joint of the body, in the picture
  const bones = (q) => { const tw = q.tw || 0, wa = add(q.p, dir(180 - q.lp, D.pel)), ne = add(wa, dir(180 - q.lc, D.che)), sh = (x, y) => add(ne, rotv([x, y], q.lc)), sN = sh(-7 + tw, 13), sF = sh(9 - tw, 11), hN = add(q.p, [-3, 0]), hF = add(q.p, [5, 0]);
    const arm = (s, [a, e]) => { const el = add(s, dir(a, D.ua)); return { s, e: el, w: add(el, dir(a + e, D.fa)), a, f: a + e }; }, leg = (h, [a, k, pl]) => { const kn = add(h, dir(a, D.th)); return { h, k: kn, a: add(kn, dir(a - k, D.sn)), r: -(a - k) + (pl || 0), t: a }; };
    return { wa, ne, hip: q.p, aN: arm(sN, q.nA), aF: arm(sF, q.fA), lN: leg(hN, q.nL), lF: leg(hF, q.fL) }; };
  const shoulderFrom = (q, near = true) => { const b = bones({ ...q, p: [0, 0] }); return near ? b.aN.s : b.aF.s; };
  const along = (a, b, W) => { const J = W.map((w) => lerp2(a, b, w[0])); return F.ribbon(J, W.map((w) => [w[1], w[2]])); };
  const TH = [[-0.06, 24, 21], [0.25, 25, 25], [0.6, 19, 21], [0.9, 14, 16], [1.02, 12, 14]], SN = [[-0.03, 11, 13], [0.14, 16, 13], [0.32, 20, 11.5], [0.52, 16.5, 10], [0.78, 9.5, 8.5], [1, 8.5, 8]], UA = [[-0.04, 13, 13], [0.2, 15, 15], [0.5, 12.5, 14], [0.85, 10, 10], [1.02, 9.5, 9]], FA = [[-0.04, 9, 9], [0.22, 12.5, 11], [0.5, 10.5, 9.5], [0.85, 7, 7], [1, 6.5, 6.5]];
  return { D, rad, dir, add, rotv, cur, curs, fold, armTo, legTo, bones, shoulderFrom, along, TH, SN, UA, FA }; })();

// One cycle of running, from the way hips and knees really turn: 0 the foot lands, 0.35 it leaves. [thigh, knee, toes down]
const RUN = [[0, [30, 18, -4]], [0.15, [8, 36, 0]], [0.35, [-24, 16, 34]], [0.5, [-12, 78, 46]], [0.66, [26, 108, 26]], [0.82, [54, 86, 6]], [0.93, [46, 36, -8]], [1, [30, 18, -4]]];
const runLeg = (ph) => { ph = ((ph % 1) + 1) % 1; const K = [...RUN.slice(-3, -1).map(([p, v]) => [p - 1, v]), ...RUN, ...RUN.slice(1, 3).map(([p, v]) => [p + 1, v])]; return HU.curs(ph, K); };
