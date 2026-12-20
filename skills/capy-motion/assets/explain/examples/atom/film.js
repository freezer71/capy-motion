// From the quark to the body, in one zoom, then the body in figures. Canvas 2D, everything a pure function of t.
const W = 1920, H = 1080, TAU = Math.PI * 2;
const BG = "#F3F5F2", INK = "#151C33", INK2 = "#59617A", HAIR = "#D5DAD9", FONT = '"Avenir Next", "Segoe UI", Helvetica, Arial, sans-serif';
const EL = { H: ["#257de0", "Hydrogène"], O: ["#f47230", "Oxygène"], C: ["#00b894", "Carbone"], N: ["#6a4ce2", "Azote"], X: ["#A4ABB8", "Autres"] };
const PROTON = "#EC4647", NEUTRON = "#8C96B0", ELEC = "#2B3C9E";
const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mix = (a, b, u) => a + (b - a) * u, sm = (x, a, b) => { const u = cl((x - a) / (b - a)); return u * u * (3 - 2 * u); };
const io = (u) => { u = cl(u); return u < .5 ? 8 * u ** 4 : 1 - (-2 * u + 2) ** 4 / 2; }, outC = (u) => 1 - (1 - cl(u)) ** 3, back = (u) => { u = cl(u); return 1 + 2.4 * (u - 1) ** 3 + 1.4 * (u - 1) ** 2; };
const win = (t, a, b, d = .5) => sm(t, a, a + d) * (1 - sm(t, b - d, b));
const rnd = (n) => { let x = (n * 374761393 + 668265263) | 0; x = Math.imul(x ^ (x >>> 13), 1274126177); return ((x ^ (x >>> 16)) >>> 0) / 4294967296; };
const hex = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16)), tone = (c, k) => { const t = k < 0 ? [21, 28, 51] : [255, 255, 255], u = Math.abs(k); return `rgb(${hex(c).map((v, i) => Math.round(mix(v, t[i], u))).join(",")})`; };

// ---------- the zoom: log10 of the height of the view, in metres ----------
const Z = [[0, -9.62], [6.6, -9.66], [7.9, -9.68], [10.4, -14.02], [14.4, -14.08], [16.2, -14.52], [22, -14.56], [25, -9.4], [26.4, -8.98], [31.6, -8.95], [33.6, -8.02], [37.2, -7.98], [39, -6.74], [43, -6.7], [45.4, -4.42], [52.4, -4.39], [54.4, -3.72], [58.6, -3.68], [61.4, -.63], [66.2, -.61], [68.8, .33], [400, .33]];
const zoom = (t) => { for (let i = 1; i < Z.length; i++) if (t <= Z[i][0]) { const [a, va] = Z[i - 1], [b, vb] = Z[i], u = (t - a) / (b - a); return mix(va, vb, Math.abs(vb - va) < .2 ? u : io(u)); } return Z.at(-1)[1]; };
const FOCUS = [[-14.5, [.95e-15, -.55e-15]], [-14.0, [0, 0]], [-9.4, [0, 0]], [-8.98, [-.35e-10, .05e-10]], [-8.0, [0, .2e-9]], [-4.4, [.4e-6, .6e-6]], [-3.7, [0, 0]], [-.62, [.004, -.024]], [.33, [.02, .41]]]; // what is at the centre of the view, per scale
let CX = 1090, CY = 560, ppm = 1, fx = 0, fy = 0, zz = 0;
function camera(t) { zz = zoom(t); const h = 10 ** zz; ppm = H / h; let i = 1; while (i < FOCUS.length - 1 && zz > FOCUS[i][0]) i++; const [za, a] = FOCUS[i - 1], [zb, b] = FOCUS[i], ha = 10 ** za, hb = 10 ** zb, u = cl((h - ha) / (hb - ha)); fx = mix(a[0], b[0], u); fy = mix(a[1], b[1], u); }
const X = (x) => CX + (x - fx) * ppm, Y = (y) => CY + (y - fy) * ppm;

// ---------- drawing ----------
const A = (a, f) => { if (a <= .004) return; g.save(); g.globalAlpha *= a; f(); g.restore(); };
const circ = (x, y, r, c) => { g.beginPath(); g.arc(x, y, Math.max(r, 0), 0, TAU); g.fillStyle = c; g.fill(); };
function ball(x, y, r, c) { if (r < .4) return; if (r < 4) return circ(x, y, r, c); const q = g.createRadialGradient(x - r * .34, y - r * .38, r * .05, x - r * .12, y - r * .14, r * 1.12);
  q.addColorStop(0, tone(c, .5)); q.addColorStop(.2, tone(c, .2)); q.addColorStop(.52, c); q.addColorStop(.84, tone(c, -.2)); q.addColorStop(1, tone(c, -.34)); circ(x, y, r, q); }
function txt(s, x, y, size, { w = 500, c = INK, al = "left", ls = 0 } = {}) { g.font = `${w} ${size}px ${FONT}`; g.textAlign = al; g.textBaseline = "alphabetic"; g.letterSpacing = ls + "px"; g.fillStyle = c; g.fillText(s, x, y); }
const title = (t, a, b, big, lines = []) => { const k = win(t, a, b, .45); A(k, () => { const dy = 22 * (1 - outC((t - a) / .8)); g.font = `700 70px ${FONT}`; big.split("\n").forEach((s, i) => txt(s, 110, 190 + i * 78 + dy, 70, { w: 700, ls: -1 })); const y0 = 190 + (big.split("\n").length - 1) * 78 + 62; lines.forEach((s, i) => A(sm(t, a + .5 + i * .12, a + 1 + i * .12), () => txt(s, 112, y0 + i * 44 + dy, 32, { c: INK2 }))); }); };
// a name tied to what it names by a thin line
const label = (k, x, y, tx, ty, s, sub, al = "left") => A(k, () => { const u = outC(k), ex = mix(x, tx, u), ey = mix(y, ty, u), d = al === "left" ? 1 : -1; g.strokeStyle = INK; g.lineWidth = 2; g.beginPath(); g.moveTo(x, y); g.lineTo(ex, ey); if (u > .9) g.lineTo(ex + 26 * d, ey); g.stroke(); circ(x, y, 5, INK); txt(s, tx + 38 * d, ty + 11, 32, { w: 600, al }); if (sub) txt(sub, tx + 38 * d, ty + 47, 25, { c: INK2, al }); });

// ---------- 1. the atom: where an electron may be found ----------
const RP = .84e-15, NUC = (() => { const p = []; const a = 1.0e-15; // twelve balls, in two layers around a core of four
  const raw = [[.95, -.55, .9], [-.9, -.75, .95], [-.15, .95, 1.05], [.1, -.1, 1.75], [1.75, .55, -.1], [-1.75, .4, .1], [.25, -1.75, .1], [-1.1, -1.3, -.5], [1.2, 1.4, -.3], [-.85, 1.6, -.35], [1.5, -1.05, -.5], [0, 0, -.9]];
  raw.forEach((q, i) => p.push({ p: q.map((v) => v * a), pr: [0, 2, 5, 6, 8, 7].includes(i), i })); return p.sort((u, v) => u.p[2] - v.p[2]); })();
function nucleus(t) { const r = RP * ppm; if (r < .02) return; const open = sm(zz, -14.2, -14.46); // the front proton opens up
  for (const q of NUC) { const s = q.i, main = s === 0, j = .07e-15 * (1 - .9 * open), x = X(q.p[0] + j * Math.sin(t * 5.1 + s * 2.1)), y = Y(q.p[1] + j * Math.cos(t * 4.3 + s * 1.7)); if (main) { inside(t, x, y, r, open); continue; }
    A(1 - .91 * open, () => { ball(x, y, r, q.pr ? PROTON : NEUTRON); if (q.pr && r > 14) txt("+", x, y + r * .3, r * .9, { w: 600, c: "#fff", al: "center" }); }); } }
// the atom as everyone draws it: its nucleus, two electrons close by, four further out. The nucleus is shown far too big, then takes its true size
const SHELL = [[.47e-10, 2, .62, .3], [.95e-10, 4, .35, 1.11]], electron = (t, s, i) => { const [r, n, v, a0] = SHELL[s], a = a0 + v * t + i * TAU / n; return [X(r * Math.cos(a)), Y(r * Math.sin(a)), a]; };
function atom(t, k) { A(k, () => { const R = SHELL.map((e) => e[0] * ppm), big = (1 - sm(t, 6.5, 7.6)) + sm(t, 23.8, 24.8), E = Math.max(1, 6200 * big), re = .037e-10 * ppm;
  A(1 - sm(R[0], 450, 1500), () => { circ(X(0), Y(0), Math.min(R[1], 5000), "#E9EDF6"); circ(X(0), Y(0), Math.min(R[0], 4000), "#DDE3F3"); }); SHELL.forEach(([q, n, v], s) => { if (R[s] > 4000) return; g.strokeStyle = "#A9B5DE"; g.lineWidth = 3; g.beginPath(); g.arc(X(0), Y(0), R[s], 0, TAU); g.stroke(); g.lineCap = "butt";
    for (let i = 0; i < n; i++) { const [x, y, a] = electron(t, s, i); for (let j = 0; j < 12; j++) { g.strokeStyle = `rgba(43,60,158,${.5 * (1 - j / 12) ** 1.5})`; g.lineWidth = re * .62 * (1 - j / 14); g.beginPath(); g.arc(X(0), Y(0), R[s], a - (j + 1) * .035, a - j * .035); g.stroke(); } ball(x, y, re, ELEC); g.strokeStyle = "#fff"; g.lineWidth = re * .24; g.beginPath(); g.moveTo(x - re * .42, y); g.lineTo(x + re * .42, y); g.stroke(); } });
  if (E > 60) for (const q of NUC) { const j = .07e-15, x = X(E * (q.p[0] + j * Math.sin(t * 5.1 + q.i * 2.1))), y = Y(E * (q.p[1] + j * Math.cos(t * 4.3 + q.i * 1.7))), r = RP * E * ppm; ball(x, y, r, q.pr ? PROTON : NEUTRON); if (q.pr && r > 9) txt("+", x, y + r * .3, r * .9, { w: 600, c: "#fff", al: "center" }); } }); }
// rings that open while one crosses the void: without them nothing would show that one is moving
const rings = (k) => A(k, () => { for (let e = -15; e < -10.6; e += .25) { const r = 10 ** e * ppm; if (r < 30 || r > 1500) continue; g.strokeStyle = `rgba(169,181,222,${.75 * sm(r, 30, 160) * (1 - sm(r, 700, 1500))})`; g.lineWidth = 2; g.beginPath(); g.arc(X(0), Y(0), r, 0, TAU); g.stroke(); } });

// ---------- 3. inside a proton ----------
const UP = "#F2A600", DOWN = "#008A17";
function inside(t, x, y, r, open) { A(1 - open, () => { ball(x, y, r, PROTON); if (r > 14) txt("+", x, y + r * .3, r * .9, { w: 600, c: "#fff", al: "center" }); }); if (open < .01) return;
  A(open, () => { circ(x, y, r, BG); const q = g.createRadialGradient(x, y, r * .2, x, y, r); q.addColorStop(0, "rgba(236,70,71,.07)"); q.addColorStop(.8, "rgba(236,70,71,.16)"); q.addColorStop(1, "rgba(236,70,71,.34)"); circ(x, y, r, q);
    const Q = quarks(t, x, y, r), jx = (Q[0][0] + Q[1][0] + Q[2][0]) / 3, jy = (Q[0][1] + Q[1][1] + Q[2][1]) / 3; // the gluons: a field that runs between the three
    g.lineCap = "round"; Q.forEach(([a, b], i) => { const L = Math.hypot(a - jx, b - jy), nx = -(b - jy) / L, ny = (a - jx) / L; for (const pass of [0, 1]) { g.beginPath(); for (let k = 0; k <= 60; k++) { const u = k / 60, w = Math.sin(u * Math.PI) * r * .045 * Math.sin(u * 34 - t * 13 + i * 2 + pass * Math.PI); g[k ? "lineTo" : "moveTo"](mix(jx, a, u) + nx * w, mix(jy, b, u) + ny * w); } g.strokeStyle = pass ? "rgba(21,28,51,.85)" : "rgba(21,28,51,.3)"; g.lineWidth = r * .014; g.stroke(); } });
    Q.forEach(([a, b], i) => { const c = i < 2 ? UP : DOWN; ball(a, b, r * .15, c); txt(i < 2 ? "u" : "d", a, b + r * .055, r * .17, { w: 700, c: i < 2 ? INK : "#fff", al: "center" }); }); }); }
const quarks = (t, x, y, r) => [0, 1, 2].map((i) => { const a = t * .9 + i * TAU / 3 + .35 * Math.sin(t * 1.7 + i * 2), d = r * (.52 + .1 * Math.sin(t * 2.3 + i * 2.4)); return [x + d * Math.cos(a), y + d * Math.sin(a) * .92]; });

// ---------- 4. the molecule: adenine, real coordinates (standard base geometry, in ångströms) ----------
const AD = { C5: [.071, 2.771], N9: [-1.291, 4.498], C8: [.024, 4.897], N7: [.877, 3.902], C6: [.369, 1.398], N6: [1.611, .909], N1: [-.668, .532], C2: [-1.912, 1.023], N3: [-2.32, 2.29], C4: [-1.267, 3.124] }, BO = [["C5", "N7"], ["N7", "C8", 2], ["C8", "N9"], ["N9", "C4"], ["C4", "C5", 2], ["C5", "C6"], ["C6", "N1", 2], ["N1", "C2"], ["C2", "N3", 2], ["N3", "C4"], ["C6", "N6"]];
(() => { const un = (v) => { const l = Math.hypot(...v); return v.map((x) => x / l); }, out = (n, a, b, h, l) => { const m = [0, 1].map((i) => (AD[a][i] + AD[b][i]) / 2), u = un([0, 1].map((i) => AD[n][i] - m[i])); AD[h] = AD[n].map((v, i) => v + u[i] * l); BO.push([n, h]); }; out("C8", "N9", "N7", "H8", 1.08); out("C2", "N1", "N3", "H2", 1.08); out("N9", "C8", "C4", "H9", 1.01);
  const u = un([0, 1].map((i) => AD.N6[i] - AD.C6[i])); [1, -1].forEach((s, k) => { const c = Math.cos(s * Math.PI / 3), n = Math.sin(s * Math.PI / 3); AD["H6" + k] = [AD.N6[0] + (u[0] * c - u[1] * n) * 1.01, AD.N6[1] + (u[0] * n + u[1] * c) * 1.01]; BO.push(["N6", "H6" + k]); });
  const o = [...AD.C5]; for (const k in AD) { const [x, y] = AD[k]; AD[k] = [(y - o[1]) * 1e-10, (x - o[0]) * 1e-10]; } })(); // turned on its side: it fits a wide frame
const RAD = { H: .34e-10, C: .5e-10, N: .48e-10 }, ORDER = Object.keys(AD).map((k) => [k, Math.hypot(...AD[k])]).sort((a, b) => a[1] - b[1]).map((x) => x[0]), T4 = 25.5;
const arrive = (k, t) => { const i = ORDER.indexOf(k); return i ? back((t - T4 - i * .16) / .9) : 1; };
const where = (k, t) => { const i = ORDER.indexOf(k), u = arrive(k, t), a = Math.atan2(AD[k][1], AD[k][0]) + .5 * (1 - u), d = Math.hypot(...AD[k]) + (1 - u) * 9e-10, b = .025e-10; return [d * Math.cos(a) + b * Math.sin(t * 6 + i), d * Math.sin(a) + b * Math.cos(t * 5 + i * 2)]; };
function molecule(t, k) { A(k, () => { const solid = sm(t, T4 - .4, T4 + .3);
  for (const [a, b, n = 1] of BO) { const p = where(a, t), q = where(b, t), u = Math.min(arrive(a, t), arrive(b, t)), late = Math.max(ORDER.indexOf(a), ORDER.indexOf(b)), born = T4 + late * .16 + .6, w = cl((t - born) / .35); if (w <= 0) continue; const x1 = X(p[0]), y1 = Y(p[1]), x2 = X(q[0]), y2 = Y(q[1]), L = Math.hypot(x2 - x1, y2 - y1), nx = -(y2 - y1) / L, ny = (x2 - x1) / L, th = .1e-10 * ppm;
    for (const s of n === 2 ? [-1, 1] : [0]) { const o = s * th * 1.25; g.strokeStyle = "#A9B2C2"; g.lineWidth = th * (n === 2 ? 1.25 : 1.7); g.lineCap = "round"; g.beginPath(); g.moveTo(x1 + nx * o, y1 + ny * o); g.lineTo(mix(x1, x2, w) + nx * o, mix(y1, y2, w) + ny * o); g.stroke(); }
    if (ppm * 1e-10 > 45) for (let e = 0; e < 2 * n; e++) { const f = .5 + .16 * Math.sin(t * 7 + e * Math.PI + late), o = th * (e % 2 ? 1 : -1) * (n === 2 ? 1.25 : .55); A(w, () => circ(mix(x1, x2, f) + nx * o, mix(y1, y2, f) + ny * o, Math.max(2, th * .42), ELEC)); } }
  for (const a of [...ORDER].reverse()) { const p = where(a, t), e = a[0], r = RAD[e] * ppm * (a === "C5" ? 1 : cl((t - T4 - ORDER.indexOf(a) * .16) / .4)); A(a === "C5" ? solid : 1, () => { ball(X(p[0]), Y(p[1]), r, EL[e][0]); if (r > 13) txt(e, X(p[0]), Y(p[1]) + r * .34, r * .95, { w: 700, c: e === "C" ? INK : "#fff", al: "center" }); }); } }); }

// ---------- 5. DNA ----------
const BASE = { A: "#EC4647", T: "#F2A600", G: "#008A17", C: "#EE7FAC" }, PAIR = { A: "T", T: "A", G: "C", C: "G" };
function dna(t, k) { A(k, () => { const R = 1e-9 * ppm, step = .34e-9 * ppm, turn = TAU / 10.5, n = Math.min(260, Math.ceil(1300 / step) + 4), rot = t * .55, thin = cl(R / 40); if (R < 1.1) { g.strokeStyle = INK; g.lineWidth = 2.2; g.beginPath(); g.moveTo(0, Y(.2e-9)); g.lineTo(W, Y(.2e-9)); g.stroke(); return; }
  const S = [], ox = X(0), oy = Y(.2e-9); for (let i = -n; i <= n; i++) { const a = i * turn + rot, x = ox + i * step, c = Math.cos(a), s = Math.sin(a), b = "ATGC"[Math.floor(rnd(i + 900) * 4)]; S.push([0, x, c, s, b, i]);
    const off = 2.3, M = R > 12 ? 5 : 1; for (const h of [0, off]) for (let m = 0; m < M; m++) { const b0 = a + h + turn * m / M, b1 = b0 + turn / M; S.push([Math.sin(b0 + turn / M / 2) * 1.02, x + step * m / M, Math.cos(b0), step / M, h, i, Math.cos(b1), 0, m]); } }
  S.sort((a, b) => a[0] - b[0]);
  for (const q of S) { if (q.length === 6) { const [, x, c, s, b] = q, o = 2.3, y1 = oy + c * R * .9, y2 = oy + Math.cos(Math.atan2(s, c) + o) * R * .9, m = (y1 + y2) / 2; g.lineWidth = step * .5; g.lineCap = "butt"; g.globalAlpha = k * (.55 + .45 * Math.abs(c)); g.strokeStyle = BASE[b]; const e = R > 60 ? Math.min(7, Math.abs(y2 - y1) * .07) * Math.sign(y2 - y1) : 0; g.beginPath(); g.moveTo(x, y1); g.lineTo(x, m - e); g.stroke(); g.strokeStyle = BASE[PAIR[b]]; g.beginPath(); g.moveTo(x, m + e); g.lineTo(x, y2); g.stroke(); if (R > 60) { const nb = b === "A" || b === "T" ? 2 : 3; for (let h = 0; h < nb; h++) circ(x + (h - (nb - 1) / 2) * step * .17, m, 1.9, INK2); } g.globalAlpha = k; }
    else { const [z, x, c, sx, , , c2] = q; const f = sm(z, -.75, .75); g.strokeStyle = `rgb(${Math.round(mix(168, 43, f))},${Math.round(mix(178, 60, f))},${Math.round(mix(216, 158, f))})`; g.lineWidth = Math.max(1.6, R * mix(.18, .26, f)); g.lineCap = "round"; g.beginPath(); g.moveTo(x, oy + c * R); g.lineTo(x + sx, oy + c2 * R); g.stroke(); if (q[8] === 0 && R > 60) ball(x, oy + c * R, R * .19 * mix(.8, 1.15, f), z > 0 ? "#3F55C4" : "#A9B5DE"); } } }); }

const letters = (t) => { const k = win(t, 34, 37.1); if (!k) return; let i = 0; while ("ATGC"[Math.floor(rnd(i + 900) * 4)] !== "A") i++; const a = i * TAU / 10.5 + t * .55; label(k, X(0) + i * .34e-9 * ppm, Y(.2e-9) + Math.cos(a) * 1e-9 * ppm * .45, 1230, 850, "L'adénine", "notre molécule");
  A(sm(t, 34.6, 35.1) * k, () => [["A", "adénine"], ["T", "thymine"], ["G", "guanine"], ["C", "cytosine"]].forEach(([b, n], j) => { const x = 112 + (j % 2) * 250, y = 830 + (j >> 1) * 60; g.fillStyle = BASE[b]; g.beginPath(); g.roundRect(x, y - 26, 34, 34, 6); g.fill(); txt(n, x + 50, y + 2, 30, { w: 500 }); })); };

// ---------- the thread on its spools: 11 nm across, the strand goes round almost twice ----------
const SPOOL = (() => { const o = []; for (let r = -7; r <= 7; r++) for (let i = -14; i <= 14; i++) { const u = i + (r & 1) * .5; o.push([(u * 21 + 5 * Math.sin(i * 2.1 + r * 3)) * 1e-9, (r * 30 + 8 * Math.sin(i * 1.3 + r * 1.9) + (i & 1 ? 5 : -5)) * 1e-9, r * 100 + i, r, i]); } return o; })();
function spools(t, k) { A(k, () => { const R = 5.5e-9 * ppm, P = SPOOL.map(([x, y, s, r, i]) => [X(x + .5e-9 * Math.sin(t * 1.4 + s)), Y(y + .6e-9 * Math.cos(t * 1.1 + s * 2)), s, r, i]); g.lineCap = "round";
  for (const [x, y, s, r, i] of P) { const n = P.find((q) => q[3] === r && q[4] === i + 1); if (!n || x < -400 || x > W + 400 || y < -300 || y > H + 300) continue; for (const [c, w] of [["#2B3C9E", .36], ["#8E9CD8", .13]]) { g.strokeStyle = c; g.lineWidth = Math.max(1.4, R * w); g.beginPath(); g.moveTo(x + R * .8, y + R * .45); g.bezierCurveTo(x + R * 2, y + R * 1.2, n[0] - R * 2, n[1] - R * 1.2, n[0] - R * .8, n[1] - R * .45); g.stroke(); } }
  for (const [x, y, s] of P) { if (x < -R * 2 || x > W + R * 2 || y < -R * 2 || y > H + R * 2) continue; if (R < 7) { circ(x, y, R, "#E59A3C"); continue; } const C = ["#F2A600", "#E98A3B", "#F4BE55", "#D9772E"]; for (let q = 0; q < 8; q++) { const a = q * TAU / 8 + s, d = q % 2 ? .46 : .4; ball(x + Math.cos(a) * R * d, y + Math.sin(a) * R * d, R * .42, C[q % 4]); }
    for (const [o, c, w] of [[-.28, "#2B3C9E", .3], [.3, "#2B3C9E", .3], [-.28, "#8E9CD8", .1], [.3, "#8E9CD8", .1]]) { g.strokeStyle = c; g.lineWidth = R * w; g.beginPath(); g.moveTo(x - R * .98, y + R * (o - .2)); g.quadraticCurveTo(x, y + R * (o + .62), x + R * .98, y + R * (o + .1)); g.stroke(); } } }); }

// ---------- 6. the cell ----------
const TANG = Array.from({ length: 2600 }, (_, i) => { const u = i / 2600 * TAU, r = 2.75e-6; return [r * (.62 * Math.sin(u * 13) + .36 * Math.sin(u * 29 + 1.3)) * 1, r * (.6 * Math.sin(u * 17 + .0) + .36 * Math.sin(u * 23))]; });
const tangle = (k) => A(k, () => { g.strokeStyle = ELEC; g.lineWidth = Math.max(1.1, .035e-6 * ppm); g.lineJoin = "round"; g.beginPath(); TANG.forEach(([x, y], i) => g[i ? "lineTo" : "moveTo"](X(x), Y(y))); g.closePath(); g.stroke(); });

const beatAt = (t) => { const u = (t % .95) / .95; return Math.exp(-(((u - .2) / .075) ** 2)) + .45 * Math.exp(-(((u - .42) / .06) ** 2)); };
function pieces(t) { const b = beatAt(t); c = g;
  const kc = sm(zz, -6.55, -6.1) * (1 - sm(zz, -4.1, -3.86)), km = sm(zz, -4.14, -3.9) * (1 - sm(zz, -2.95, -2.5)), kh = sm(zz, -3.1, -2.6) * (t < TB.organs + 2.4 ? 1 : 0);
  if (kh > 0) A(kh, () => at(X(0), Y(0), .062 * ppm, -.062 * ppm, () => drawHeart(b)));
  if (km > 0) A(km, () => drawMuscle(X(0), Y(0), 22e-6 * ppm, t, b));
  if (kc > 0) A(kc, () => drawCell(X(1.5e-6), Y(.6e-6), 12.6e-6 * ppm, t)); }

// ---------- 7. the body, piece by piece. Then its own points, taken from the picture, become the charts ----------
const TB = { organs: 67.2, bones: 73.6, flesh: 78.4, skin: 82.8, dust: 91.6 }, MX = 1400;
const base = (t) => { const s = .1 * ppm; return { x: X(0) - .16 * s + (MX - CX) * sm(t, 83.2, 85), y: Y(0) + 12.85 * s, s }; };
const at3 = (t, x, y) => { const q = base(t); return [q.x + x * WIDE * q.s, q.y - y * q.s]; };
function drawBody(t, to = g) { const q = base(t), U = [cl((t - TB.organs) / 3.6), cl((t - TB.bones) / 3), cl((t - TB.flesh) / 3), cl((t - TB.skin) / 2.1)], show = sm(t, 88.9, 89.7) * .85, blink = Math.max(...[85.25, 87.1, 89.3, 90.8].map((w) => Math.exp(-(((t - w) / .075) ** 2)))), wide = (f) => () => at(0, 0, WIDE, 1, f); c = to;
  if (U[2] < 1) { layer(q, U[0], 0, wide(() => organs(t, beatAt(t)))); layer(q, U[1], 0, wide(skeleton)); } if (U[3] <= 0) layer(q, U[2], 0, wide(() => muscles(t))); else if (U[3] < 1) layer(q, 1, 0, wide(() => muscles(t)), { mask: () => bodySkin(t, 0, true) });
  layer(q, U[3], show, () => bodySkin(t, blink), { band: .2 }); if (U[3] > 0) dressed(q, t); c = g; }
let BODY = null; const N = 9000;
function points() { const save = [zz, ppm, fx, fy]; camera(TB.dust); const c = document.createElement("canvas"); c.width = W; c.height = H; const k = c.getContext("2d", { willReadFrequently: true }); drawBody(TB.dust, k); const d = k.getImageData(0, 0, W, H).data; BODY = []; let i = 0; while (BODY.length < N && i < 4e6) { const x = Math.floor(rnd(i * 2 + 1) * 700) + MX - 350, y = Math.floor(rnd(i * 2 + 2) * H), o = (y * W + x) * 4; i++; if (d[o + 3] > 200) BODY.push([x, y, `rgb(${d[o]},${d[o + 1]},${d[o + 2]})`]); } [zz, ppm, fx, fy] = save; }
const ATOMS = { H: 62, O: 24, C: 12, N: 1, X: 1 }, MASS = { H: 10, O: 65, C: 18, N: 3, X: 4 };
const ROWA = ["H", "O", "C", "N", "X"], ROWM = ["O", "C", "H", "X", "N"].filter((k) => k !== "X").concat("X");
const BX = 470, BW = 17, BH = 62, rowY = (i) => 400 + i * 112, DOTS = (() => { const n = N, out = []; let i = 0; for (const e of ROWA) { const m = Math.round(n * ATOMS[e] / 100); for (let j = 0; j < m && i < n; j++, i++) out.push([e, rnd(i * 7 + 3), rnd(i * 7 + 4)]); } while (out.length < n) out.push(["H", rnd(out.length), rnd(out.length + 5)]); const ix = out.map((_, j) => j).sort((a, b) => rnd(a + 4000) - rnd(b + 4000)); return ix.map((j) => out[j]); })();
const T7 = 96.6; // the dots leave the body
function body(t) { if (zz < -.45) return; const solid_ = sm(t, T7 + 2.1, T7 + 2.7); if (solid_ >= 1) return; if (t < TB.dust) return drawBody(t);
  if (!BODY) points(); const F = mix(60, 1040, (t - TB.dust) / 2.4); if (F < 1040) { g.save(); g.beginPath(); g.rect(0, F, W, H); g.clip(); drawBody(t); g.restore(); }
  const tint = sm(t, TB.dust + 2.2, TB.dust + 3.4); A(1 - solid_, () => BODY.forEach(([x, y, c], i) => { if (y > F) return; const e = DOTS[i], u = io((t - T7 - .7 * rnd(i + 60)) / 1.3), j = sm(F - y, 0, 130), tx = BX + 2 + e[1] * (ATOMS[e[0]] * BW - 4), ty = rowY(ROWA.indexOf(e[0])) + 3 + e[2] * (BH - 6), px = mix(x + 2 * Math.sin(t * 2 + i) * j, tx, u), py = mix(y, ty, u) - Math.sin(u * Math.PI) * 70 * (rnd(i) - .3), r_ = mix(3.1, 3.4, u); circ(px, py, r_, rnd(i + 900) < tint ? EL[e[0]][0] : c); })); }

// ---------- 8. figures ----------
const fr = (n) => String(n).replace(/\B(?=(\d{3})+$)/g, "\u202f");
function counter(t) { const k = win(t, TB.dust + .6, T7 + .4, .5); A(k, () => { txt("Ton corps, en atomes :", 110, 300, 34, { c: INK2 }); // the zeros arrive three by three: that is what makes the number felt
  const groups = cl(Math.floor((t - TB.dust - 1) / .2), 0, 9), s = ["7", ...Array(groups).fill("000")], rows = [s.slice(0, 4), s.slice(4, 7), s.slice(7, 10)]; rows.forEach((r, i) => r.length && txt(r.join("\u2009\u202f"), 106, 420 + i * 112, 104, { w: 700, ls: -2 })); A(sm(t, TB.dust + 3, TB.dust + 3.5), () => { txt("7 milliards de milliards de milliards", 110, 740, 36, { w: 600 }); txt("pour une personne de 70 kg", 110, 786, 30, { c: INK2 }); }); }); }
const rr = (x, y, w, h, r) => { r = Math.min(r, w / 2, h / 2); g.beginPath(); g.roundRect(x, y, w, h, [0, r, r, 0]); };
function bars(t) { const a = T7 + 2.1, T = 103.8, k = win(t, T7 + .9, 110.2, .5); A(k, () => { source("Source : Wikipédia, composition du corps humain. Valeurs arrondies."); const solid = sm(t, a, a + .6);
  ROWA.forEach((e, i) => { const u = io((t - T) / 1.2), r = io((t - T - 1.1) / 1.1), v = mix(ATOMS[e], MASS[e], u), to = ROWM.indexOf(e), y = rowY(mix(i, to, r)), pass = to > i ? 1 - .9 * Math.sin(Math.PI * r) : 1; g.globalAlpha = k * pass; txt(EL[e][1], BX - 34, y + BH / 2 + 12, 36, { w: 600, al: "right" }); A(solid, () => { rr(BX, y, v * BW, BH, 8); g.fillStyle = EL[e][0]; g.fill(); }); A(sm(t, a - .2, a + .3), () => txt(Math.round(v) + "\u202f%", BX + v * BW + 22, y + BH / 2 + 16, 44, { w: 700 })); g.globalAlpha = k; });
  g.fillStyle = INK; g.fillRect(BX - 2, rowY(0) - 22, 2, rowY(4) + BH + 22 - rowY(0) + 22); }); }
const source = (s) => txt(s, 112, 1030, 22, { c: INK2 });
const KNOWN = [[1600, 14], [1800, 41], [1850, 60], [1900, 83], [1950, 97], [2000, 113], [2026, 118]];
function curve(t) { const T = 110.8, k = win(t, T - .4, 119.6, .5); A(k, () => { source("Source : Wikipédia, découverte des éléments. Sept repères, reliés par des droites."); const x0 = 200, x1 = 1640, y0 = 900, y1 = 380, px = (y) => mix(x0, x1, (y - 1600) / 426), py = (n) => mix(y0, y1, n / 120);
  for (const n of [0, 40, 80, 120]) { g.fillStyle = n ? HAIR : INK; g.fillRect(x0, py(n) - 1, (x1 - x0) * outC((t - T + .3) / .9), n ? 1.5 : 2.5); txt(String(n), x0 - 24, py(n) + 10, 28, { c: INK2, al: "right" }); } for (const y of [1600, 1700, 1800, 1900, 2000]) txt(String(y), px(y), y0 + 48, 28, { c: INK2, al: "center" });
  const yr = mix(1600, 2026, io((t - T - .3) / 3.6)); const at = (y) => { for (let i = 1; i < KNOWN.length; i++) if (y <= KNOWN[i][0]) return mix(KNOWN[i - 1][1], KNOWN[i][1], (y - KNOWN[i - 1][0]) / (KNOWN[i][0] - KNOWN[i - 1][0])); return 118; };
  const pts = [...KNOWN.filter((p) => p[0] < yr), [yr, at(yr)]]; g.beginPath(); pts.forEach((p, i) => g[i ? "lineTo" : "moveTo"](px(p[0]), py(p[1]))); g.strokeStyle = ELEC; g.lineWidth = 6; g.lineJoin = g.lineCap = "round"; g.stroke(); g.lineTo(px(yr), y0 - 2); g.lineTo(x0, y0 - 2); g.closePath(); A(.1, () => { g.fillStyle = ELEC; g.fill(); });
  for (const p of KNOWN) if (p[0] <= yr && p[0] < 2026) { const s = back((yr - p[0]) / 12); circ(px(p[0]), py(p[1]), 11 * s, BG); circ(px(p[0]), py(p[1]), 7.5 * s, ELEC); }
  const ex = px(yr), ey = py(at(yr)); circ(ex, ey, 16, BG); circ(ex, ey, 11, ELEC); const last = KNOWN.filter((q) => q[0] <= yr + .5).at(-1); txt(String(last[1]), ex + 30, ey + 16, 60, { w: 700 }); A(sm(t, T + .3, T + .8) * (1 - sm(t, T + 3.4, T + 3.9)), () => txt("en " + last[0], ex + 32, ey + 54, 28, { c: INK2 })); }); }

// ---------- the ruler of sizes: always there, so that one never gets lost ----------
const MARK = [[0, "1 mètre"], [-3, "1 millimètre"], [-6, "1 micromètre"], [-9, "1 nanomètre"], [-12, "1 picomètre"], [-15, "1 femtomètre"]];
function ruler(t) { const k = sm(t, .8, 1.6) * (1 - sm(t, 69.4, 70)); A(k, () => { const q = g.createLinearGradient(1540, 0, 1700, 0); q.addColorStop(0, "rgba(243,245,242,0)"); q.addColorStop(1, "rgba(243,245,242,.94)"); g.fillStyle = q; g.fillRect(1540, 0, 380, H); const x = 1808, a = 170, b = 930, y = (z) => mix(b, a, (z + 15.6) / 16.4); g.strokeStyle = "#AEB6BE"; g.lineWidth = 2; g.beginPath(); g.moveTo(x, a); g.lineTo(x, b); for (let z = -15; z <= 0; z++) { g.moveTo(x, y(z)); g.lineTo(x - (z % 3 ? 8 : 16), y(z)); } g.stroke(); const now = zz - .35, yy = y(now); for (const [z, s] of MARK) A(1 - sm(Math.abs(z - now), 1.2, 2.6), () => txt(s, x - 28, y(z) + 8, 22, { c: INK2, al: "right" })); circ(x, yy, 15, BG); circ(x, yy, 10, PROTON); }); }

window.renderAt = (t) => { camera(t); g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.fillStyle = BG; g.fillRect(0, 0, W, H); const s = ppm;
  if (zz > -7.4 && zz < -4.8) { spools(t, sm(zz, -7.25, -6.98) * (1 - sm(zz, -6.62, -6.35))); } if (zz < -6.2) dna(t, sm(zz, -8.7, -8.2) * (1 - sm(zz, -7.3, -7.02)));
  if (zz > -9.6 && zz < -7.9 && t > 20) molecule(t, 1 - sm(zz, -8.55, -8.2)); if (zz < -9.0 && zz > -14.3) { rings(win(t, 8.3, 10.5, .4) + win(t, 22.4, 24.8, .5)); atom(t, t < 20 ? 1 : 1 - sm(t, 25.2, 25.8)); } if (zz < -11) nucleus(t);
  if (zz > -11.5 && zz < -9.1) A(t < 20 ? sm(t, 7.2, 7.6) : 1 - sm(t, 23.8, 24.3), () => { circ(X(0), Y(0), 9, BG); circ(X(0), Y(0), 6, PROTON); });
  if (zz > -6.6) pieces(t); body(t); counter(t); bars(t); curve(t); ruler(t);
  title(t, -2, 6.6, "Voici un atome", ["Un atome de carbone,", "comme il y en a dans ton cœur."]); label(win(t, 1.6, 6.5), X(.1e-10), Y(.08e-10), 1500, 850, "Le noyau", "6 protons, 6 neutrons"); if (t < 7) { const [ex, ey] = electron(t, 1, 0); label(win(t, 3, 6.5), ex, ey, 570, 720, "6 électrons", "charge négative", "right"); } A(win(t, .6, 6.5), () => source("Schéma : le noyau et les électrons sont dessinés bien plus gros qu'en vrai."));
  title(t, 6.8, 10.2, "Presque rien", ["Si l'atome était un stade,", "son noyau serait un petit pois."]);
  title(t, 10.4, 15, "Le noyau", ["Il porte presque tout", "le poids de l'atome."]); label(win(t, 11.2, 14.9), X(-1.75e-15) - .5 * RP * s, Y(.4e-15), 560, 640, "6 protons", "charge positive", "right"); label(win(t, 12, 14.9), X(1.2e-15) + .6 * RP * s, Y(1.4e-15) - 1.0 * RP * s, 1360, 900, "6 neutrons", "aucune charge");
  title(t, 16, 22.4, "Dans un proton :\ntrois quarks", ["Personne n'a jamais réussi", "à en couper un."]); if (t > 16 && t < 22.5) { const c = win(t, 18.4, 22.3); A(c, () => { const y = 860; ball(138, y, 24, UP); ball(138, y + 66, 24, DOWN); txt("2 quarks « up »", 182, y + 11, 30, { w: 600 }); txt("1 quark « down »", 182, y + 77, 30, { w: 600 }); }); const Q = quarks(t, X(.95e-15), Y(-.55e-15), RP * ppm), G = [(Q[0][0] + Q[1][0] + Q[2][0]) / 3, (Q[0][1] + Q[1][1] + Q[2][1]) / 3]; label(win(t, 17.6, 22.3), G[0], G[1], 1370, 170, "Les gluons", "ils collent les quarks"); }
  title(t, 25.6, 31.8, "Les atomes\ns'accrochent", ["Ils partagent des électrons.", "Ici, 15 atomes : une molécule."]); title(t, 33, 37.4, "Les molécules\ns'enchaînent", ["Celle-ci est une lettre de l'ADN."]); letters(t);
  const veil = Math.max(win(t, 39, 43.6, .6), win(t, 54.4, 59.2, .6)); if (veil > 0) A(veil, () => { const v = g.createLinearGradient(0, 0, 900, 0); v.addColorStop(0, "rgba(243,245,242,.97)"); v.addColorStop(.55, "rgba(243,245,242,.9)"); v.addColorStop(1, "rgba(243,245,242,0)"); g.fillStyle = v; g.fillRect(0, 0, 900, H); });
  title(t, 39.2, 43.4, "Le fil s'enroule\nsur des bobines", ["Des millions par cellule,", "pour ranger 2 mètres d'ADN."]);
  title(t, 45.6, 52.8, "Et voici\nune cellule", ["Une petite usine,", "large de 25 micromètres."]); const c1 = (a, x, y, tx, ty, n, d, al) => label(win(t, a, 52.6), X(1.5e-6) + x * 12.6e-6 * s, Y(.6e-6) - y * 12.6e-6 * s, tx, ty, n, d, al);
  c1(46.6, -.2, -.02, 560, 560, "Le noyau", "il garde l'ADN", "right"); c1(47.4, -.62, .4, 620, 440, "Mitochondrie", "elle fournit l'énergie", "right"); c1(48.2, -.42, -.36, 560, 700, "Appareil de Golgi", "il trie et expédie", "right"); c1(49, .3, .12, 1450, 330, "Réticulum", "il fabrique", "left"); c1(49.8, .46, -.72, 1450, 900, "Lysosome", "il recycle", "left");
  title(t, 54.6, 59, "Des cellules\nfont un tissu", ["Ici, le muscle du cœur.", "Elles se contractent ensemble."]);
  title(t, 61.6, 66.6, "Des tissus\nfont un organe", ["Ton cœur : environ", "100 000 battements par jour."]); label(win(t, 63, 66.4), X(.46 * .062), Y(-1.72 * .062), 1440, 190, "L'aorte", "vers tout le corps"); label(win(t, 63.8, 66.4), X(.3 * .062), Y(.3 * .062), 1440, 760, "Les coronaires", "elles nourrissent le muscle");
  title(t, 69, 73.4, "Des organes", ["Chacun son travail."]); const o1 = (a, p, tx, ty, n, al) => { if (t > a && t < 73.6) { const [x, y] = at3(t, ...p); label(win(t, a, 73.5), x, y, tx, ty, n, "", al); } };
  o1(70, [0, 16.8, .5], 1330, 110, "Cerveau"); o1(70.3, [-.95, 13.2, .5], 800, 330, "Poumons", "right"); o1(70.6, [.3, 12.7, .6], 1330, 350, "Cœur"); o1(70.9, [-.75, 11.65, .6], 800, 470, "Foie", "right"); o1(71.2, [.8, 11.5, .4], 1330, 470, "Estomac"); o1(71.5, [.1, 9.9, .8], 1330, 600, "Intestins");
  title(t, 73.8, 78.2, "Un squelette", ["206 os pour tenir debout."]); title(t, 78.6, 82.6, "Des muscles", ["Environ 600, pour bouger."]);
  const k36 = win(t, 85.7, 91.6, .5); A(k36, () => { txt("Et voilà quelqu'un.", 110, 300, 70, { w: 700, ls: -1 }); A(sm(t, 88.7, 89.2), () => { txt("36 000 000 000 000", 106, 450, 92, { w: 700, ls: -2 }); txt("de cellules, qui travaillent ensemble", 110, 505, 34, { c: INK2 }); }); });
  title(t, 97.8, 103.7, "Sur 100 atomes de ton corps"); title(t, 103.7, 110.2, "Mais sur la balance, tout change", ["L'hydrogène est le plus nombreux, et le plus léger."]); title(t, 110.4, 119.6, "Les éléments connus", ["Combien de sortes d'atomes l'humanité a identifiées."]); };
window.DUR = 119;
