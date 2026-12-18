// Gallops read frame by frame on Muybridge's plates (1887, public domain): a full stride in 12 pictures.
// Unit: 1 % of the width of a picture, counted from the hip (hind legs) or the shoulder (fore legs) for x, from the ground (up) for y.
(function (root) {
  const horse = { // "Horse galloping": hip height 32, the croup rises and falls while the withers stay level
    hipH: 32, stride: 128, step: 128 / 12,
    hipY: [-2.4, -1.4, -0.4, 1.6, 1.6, 2.6, 1.6, 1.1, 0.6, -1.4, -2.4, -2.9], shoY: [0.3, -0.5, -0.1, -0.5, 0, -0.5, 0.6, 0.4, 0.4, 0, 0, 0.3],
    len: [1.04, 1.04, 1.02, 1, 0.98, 0.96, 0.95, 0.95, 0.96, 0.98, 1.0, 1.03], arch: [0, 0, 0, 0.4, 0.8, 1.2, 1.4, 1.3, 0.9, 0.5, 0.2, 0],
    hipA: [4, 5, 4, 2, 0, -5, -8, -9, -7, -3, 1, 3], shoA: [0, 1, 2, 2, 1, 0, -2, -3, -3, -2, 0, 0], neck: [12, 12, 12, 11, 11, 12, 12, 13, 15, 20, 20, 17], tail: [0, -2, -4, 0, 5, 8, 6, 3, -2, -4, -3, -1],
    legs: [ // near hind, far hind, near fore, far fore: foot x, foot y, joint above x, y; on = pictures on the ground
      { x: [-11, -18, -24, -22, -16, -7, 3, 13, 22, 25, 16, 4], y: [0, 0, 6, 12, 10, 10, 8, 11.5, 7.5, 4, 0, 0], jx: [-12, -13, -12, -13, -12, -10, -6, 0, 5, 9, 5, -5], jy: [14, 13.5, 17, 24, 25, 25, 20, 17.5, 15.5, 14, 12.5, 12.5], on: [9.7, 13.2] },
      { x: [-27, -27, -23, -15, -4, 7, 15, 18, 11, -1, -13, -23], y: [5.5, 9.5, 11, 11, 9, 7, 7, 2.5, 0, 0, 0, 0], jx: [-15, -15, -14, -10, -9, -4, 1, 5, 2, -9, -13, -13], jy: [15.5, 18.5, 22.5, 23, 22, 21, 17, 14.5, 14.5, 13, 15, 13.5], on: [7.8, 11.3] },
      { x: [25, 28, 19, 8, -3, -14, -19, -13, -4, 2, 10, 17], y: [8.5, 6.5, 0, 0, 0, 0, 7, 12.5, 14.5, 13, 11, 12.5], jx: [16, 15, 11, 2, -5, -7, -5, 1, 8, 13, 14, 15], jy: [20.5, 15.5, 10.5, 11, 10, 11, 9, 10.5, 14.5, 19, 23, 22.5], on: [1.9, 5.2] },
      { x: [4, -6, -16, -22, -18, -11, -2, 5, 16, 23, 25, 14], y: [0, 0, 0, 2, 10, 13, 12, 10.5, 8.5, 6, 5, 0], jx: [0, -6, -10, -10, -4, 3, 9, 13, 15, 18, 13, 6], jy: [11.5, 12.5, 11.5, 11, 9, 11, 16, 20.5, 21.5, 17, 15, 12.5], on: [10.9, 14.2] }] };
  const cat = { // "Cat galloping", plate 719: the back folds, then stretches; it nearly doubles the distance from hip to shoulder
    hipH: 23.5, stride: 126, step: 126 / 12,
    hipY: [0.3, -0.2, -1.7, -2.7, -2.7, -4.5, -2.7, 0.8, 3.4, 3.8, 3.5, 2.4], shoY: [-3.2, -2.9, -4, -2.4, -1.2, 0.8, 4.6, 5.4, 4.6, 2.4, 0.2, -2],
    len: [0.95, 0.88, 0.84, 0.85, 0.95, 1.05, 1.12, 1.17, 1.17, 1.15, 1.1, 1.0], arch: [3.6, 4.6, 5.4, 4.6, 2.4, 0.6, 0, 0, 0.4, 1.4, 2.2, 3],
    hipA: [-12, -18, -22, -19, -12, -2, 7, 10, 8, 3, -3, -8], shoA: [8, 7, 4, -2, -9, -13, -13, -8, -2, 4, 8, 9], neck: [4, 3, 1, -1, -2, -3, 0, 2, 2, 1, 1, 3], tail: [0, 2, 3, 3, 4, 3, 0, -4, -5, -4, -2, 0],
    legs: [
      { x: [0, 9, 18.5, 17, 6.5, -4, -15, -19, -18, -13, -8, -4], y: [5, 4, 2.5, 0, 0, 0, 0, 6, 9.5, 11, 9, 7.5], jx: [-4, -1, 6, 4, -6, -10, -16, -11, -11, -8, -6, -8], jy: [14, 11.5, 7, 3.2, 5, 8.5, 7, 12.5, 16, 19.5, 20, 17.5], on: [2.9, 6.3] },
      { x: [-3, 3, 12, 13, 5, -6, -17, -21, -20, -15, -10, -6], y: [6, 5, 4, 0.6, 0, 0, 1, 9.5, 13.5, 13, 11, 9], jx: [-5, -3, 1, 2, -7, -12, -17, -13, -12, -9, -7, -8], jy: [15, 12, 8, 4, 6, 9, 8, 14.5, 18.5, 20.5, 20.5, 18], on: [3.9, 5.5] },
      { x: [18.5, 10, -0.5, -11, -13, -4, 4, 10, 16, 21, 23, 24], y: [0.6, 0, 0, 0, 8, 8, 13, 15.5, 15.5, 12.5, 10.5, 8], jx: [6, 2, -5, -10, -6, 3, 7, 12, 10, 9, 10, 12], jy: [8, 9.5, 8.5, 7, 9, 13, 19, 20, 20, 16, 14, 12], on: [0.6, 3.3] },
      { x: [-6, -16.5, -20, -18, -13, -2, 2, 7, 10, 15, 19, 5], y: [0, 0, 3, 8, 8.5, 8, 12, 11.5, 11.5, 11.5, 4.5, 0], jx: [-9, -15, -13, -10, -6, 3, 6, 10, 6, 7, 10, 1], jy: [8, 8.5, 9, 11, 9, 13, 18, 19, 17, 14, 11, 9.5], on: [10.9, 13.2] }] };
  const N = 12, at = (a, f) => { const i = Math.floor(f), u = f - i, g = (k) => a[((i + k) % N + N) % N], p = g(-1), q = g(0), r = g(1), s = g(2); return q + 0.5 * u * (r - p + u * (2 * p - 5 * q + 4 * r - s + u * (3 * (q - r) + s - p))); };
  // on the ground a foot goes backward at exactly the speed of the run: a straight line through the readings
  for (const g of [horse, cat]) for (const l of g.legs) { const a = l.on[0], b = l.on[1]; let s = 0, c = 0; for (let i = Math.ceil(a); i <= Math.floor(b); i++) { s += l.x[i % N] + g.step * i; c++; } l.c = s / c; }
  const leg = (g, l, f) => { const a = l.on[0], b = l.on[1]; let k = f; while (k < a - N / 2) k += N; while (k > a + N / 2 + 2) k -= N; const line = (q) => l.c - g.step * q, jx = at(l.jx, f) - at(l.x, f), jy = at(l.jy, f) - Math.max(0, at(l.y, f));
    if (k >= a && k <= b) return { x: line(k), y: 0, jx, jy: at(l.jy, f), on: 1 };
    const far = k < a ? a - k : k - b, e = Math.exp(-far * 1.5), edge = k < a ? a : b, fix = line(edge) - at(l.x, edge), lift = Math.max(0, at(l.y, f)) - Math.max(0, at(l.y, edge)) * e; return { x: at(l.x, f) + fix * e, y: Math.max(0, lift), jx, jy, on: 0 }; };
  root.Gallop = { horse, cat, sample(kind, ph) { const g = root.Gallop[kind], f = (((ph % 1) + 1) % 1) * N, o = { g }; for (const k of ["hipY", "shoY", "len", "arch", "hipA", "shoA", "neck", "tail"]) o[k] = at(g[k], f); o.legs = g.legs.map((l) => leg(g, l, f)); return o; } };
})(window);
