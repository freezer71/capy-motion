// Small helpers shared by the styled scenes, on top of fauna.js and decor.js.
const ez = { in: (u) => cl(u) ** 2.2, out: (u) => 1 - (1 - cl(u)) ** 2.6 }, ring = (u, f = 20, k = 6) => (u < 0 ? 0 : Math.exp(-u * k) * Math.cos(u * f)); // ring: what shakes, then settles
const arc = (a, b, h, u) => [mx(a[0], b[0], u), mx(a[1], b[1], u) - 4 * h * u * (1 - u)]; // a throw: h is the height above the straight line
const keyP = (t, K) => { let i = 0; while (i < K.length - 2 && t >= K[i + 1][0]) i++; const u = sm((t - K[i][0]) / (K[i + 1][0] - K[i][0])); return lerp2(K[i][1], K[i + 1][1], u); };
// stretch along the flight, read on the path itself
const fly = (path, t, gain = 0.00016, max = 0.35) => { const a = path(t - 0.008), b = path(t + 0.008), vx = (b[0] - a[0]) / 0.016, vy = (b[1] - a[1]) / 0.016; return { st: Math.min(max, Math.hypot(vx, vy) * gain), a: Math.atan2(vy, vx) * 180 / Math.PI }; };
const eyeW = (x, y, rx, ry, look, shut, c = "#1E1B3A") => (shut > 0.6 ? S(`M${n(x - rx)} ${n(y)}q${n(rx)} ${n(rx * 0.7)} ${n(rx * 2)} 0`, rx * 0.36, c) : el(x, y, rx, ry, "#FFFFFF") + el(x + look[0] * rx * 0.45, y + look[1] * ry * 0.45, rx * 0.5, ry * 0.5, c) + el(x + look[0] * rx * 0.45 - rx * 0.14, y + look[1] * ry * 0.45 - ry * 0.2, rx * 0.16, rx * 0.16, "#FFFFFF"));
const toward = (from, to) => { const x = to[0] - from[0], y = to[1] - from[1], d = Math.hypot(x, y) || 1, k = Math.min(1, d / 160); return [x / d * k, y / d * k]; };
const limb = (a, b, bend, w, c) => { const m = [(a[0] + b[0]) / 2 - (b[1] - a[1]) * bend, (a[1] + b[1]) / 2 + (b[0] - a[0]) * bend]; return S(`M${n(a[0])} ${n(a[1])}Q${n(m[0])} ${n(m[1])} ${n(b[0])} ${n(b[1])}`, w, c); };
const ik2 = (a, t, l1, l2, side) => { let dx = t[0] - a[0], dy = t[1] - a[1], d = Math.hypot(dx, dy); const m = (l1 + l2) * 0.995; if (d > m) { t = [a[0] + dx / d * m, a[1] + dy / d * m]; d = m; dx = t[0] - a[0]; dy = t[1] - a[1]; } d = Math.max(d, Math.abs(l1 - l2) + 1); const c = Math.acos(cl((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1)), b = Math.atan2(dy, dx) - side * c; return [[a[0] + Math.cos(b) * l1, a[1] + Math.sin(b) * l1], t]; };
const G2 = (p, a, b, s = "") => `<g transform="translate(${n(p[0])} ${n(p[1])}) rotate(${n(a)}) ${s}">${b}</g>`;
const lerp2 = (a, b, u) => [mx(a[0], b[0], u), mx(a[1], b[1], u)];
