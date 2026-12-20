// Pourquoi un bateau en acier flotte ? One kilo of steel, two shapes: what changes is the water it pushes aside.
look({ bg: "#F7F3E8", ink: "#1E2B45", accent: "#CF4327", font: '"Bradley Hand", "Segoe Print", cursive', locale: "fr-FR" });
book({ paper: "grid", grid: "#D9E1E4", sleeve: ["#F5F2EA", "#2A3F74"], skin: "#E2A97F", page: [-70, -70, 3980, 2340], desk: "#3E5C63" });
const RED = "#CF4327", SEA = "#79B4C6", STEEL = "#9AA9B8", DEEP = "#2C7A94", P = (...a) => a;

// ---------- the physics, drawn to scale: the same area of steel in every shape; what floats pushes aside 7.85 times that area of water ----------
const SIDE = 110, AREA = SIDE * SIDE, DENS = 7.85, TANK = 1000, DEPTH = 300, BASE = 440, LONG = 1020, TILT = 68 * Math.PI / 180;
const areaOf = (Q) => Math.abs(Q.reduce((s, p, i) => { const q = Q[(i + 1) % Q.length]; return s + p[0] * q[1] - q[0] * p[1]; }, 0)) / 2;
// the steel bent by b (0 flat → 1 a hull) and beaten to a length: its thickness is what is left. Centre of the bottom at (0, 0)
function steel(len, b) { const th = AREA / len, half = Math.min(BASE, len) / 2, up = (len - 2 * half) / 2, a = TILT * b, dir = [Math.cos(a), -Math.sin(a)], n = [Math.sin(a), Math.cos(a)], m = [Math.tan(a / 2), 1], h = th / 2, R = [], L = [];
  const C = up > 1 ? [[half, 0, m], [half + dir[0] * up, dir[1] * up, n]] : [[half, 0, [0, 1]]]; for (const [x, y, q] of C) R.push([x + q[0] * h, y + q[1] * h]), L.push([x - q[0] * h, y - q[1] * h]); const O = [...R.map((p) => [-p[0], p[1]]).reverse(), ...R], I = [...L].reverse().concat(L.map((p) => [-p[0], p[1]])); return { all: [...O, ...I], outer: O, inner: I, th }; }
const HULL = steel(LONG, 1), LOW = HULL.th / 2, TOP = Math.min(...HULL.outer.map((p) => p[1]));
const wet = (d) => { const y = LOW - d, O = HULL.outer, R = []; for (let i = 0; i < O.length; i++) { const p = O[i], q = O[i + 1]; if (p[1] >= y) R.push(p); if (q && (p[1] - y) * (q[1] - y) < 0) R.push([mix(p[0], q[0], (y - p[1]) / (q[1] - p[1])), y]); } return R; }; // the part of the hull under the water, when it sinks by d
const sinkFor = (load) => { let a = 0, b = LOW - TOP; for (let i = 0; i < 40; i++) { const d = (a + b) / 2; areaOf(wet(d)) < AREA * DENS * load ? a = d : b = d; } return a; }, FLOAT = sinkFor(1), LOADED = sinkFor(1.4);
const settle = (t, at_, f = 1.0, k = 3) => t < at_ ? 0 : 1 - Math.exp(-(t - at_) * k) * Math.cos((t - at_) * f * TAU);

// ---------- 1. the question, over a ship ----------
const bob = (t) => ({ at: [1080, 760], y: 5 * Math.sin(t * 1.7) * sm(t, 3.6, 5), r: .011 * Math.sin(t * 1.25 + .6) * sm(t, 3.6, 5) });
const hullP = P([420, 560, true], [560, 588], [900, 600], [1300, 590], [1560, 556], [1700, 520, true], [1660, 620], [1610, 740], [1560, 850, true], [1000, 862], [520, 850, true], [460, 720], [420, 560, true]);
group(bob, () => {
  const o = { hand: false, sound: false }, B = { ...o, d: .1 };
  wash(-9, P([420, 560, true], [560, 588], [900, 600], [1300, 590], [1560, 556], [1700, 520, true], [1655, 640], [1625, 712, true], [1000, 722], [458, 712, true], [420, 560, true]), STEEL, { ...B, cover: true });
  wash(-9, P([456, 712, true], [1000, 722], [1627, 712, true], [1560, 850, true], [1000, 862], [520, 850, true]), RED, { ...B, cover: true });
  wash(-9, rectangle(640, 440, 520, 150), "#F2D9A4", B); wash(-9, rectangle(800, 250, 110, 190), RED, B); wash(-9, rectangle(800, 250, 110, 44), "#3A4763", B);
  ink(-9, [hullP, P([458, 712], [1000, 722], [1627, 712])], { ...B, w: 7 });
  ink(-9, [sides([[640, 594], [640, 440], [1160, 440], [1160, 596]]), sides([[690, 440], [690, 372], [1080, 372], [1080, 440]]), P([640, 512], [900, 515], [1160, 512]), sides([[800, 372], [800, 250], [910, 250], [910, 372]]), P([800, 294], [910, 294])], { ...B, w: 5.5 });
  ink(-9, [...[700, 790, 880, 970, 1060].map((x) => Array.from({ length: 9 }, (_, i) => [x + 19 * Math.cos(i / 8 * 6.5), 552 + 19 * Math.sin(i / 8 * 6.5)])), ...[680, 760, 840, 920, 1000, 1080].map((x) => sides([[x, 462], [x + 44, 462], [x + 44, 494], [x, 494], [x, 462]]))], { ...B, w: 4 });
  ink(-9, [P([1380, 584], [1380, 330]), P([1380, 340], [1520, 440], [1650, 528]), P([1380, 340], [1270, 440], [1160, 500]), sides([[1380, 336], [1444, 356], [1380, 380]]), P([470, 560], [470, 500], [560, 512], [640, 516]), P([555, 584], [555, 512]), P([1560, 640], [1560, 690], [1536, 672]), P([1560, 690], [1584, 670])], { ...B, w: 4.5 });
  wash(-9, sides([[1380, 336], [1444, 356], [1380, 380]]), RED, B);
});
const q1 = write(-1.1, "Pourquoi un bateau en acier flotte ?", 190, 190, 118, { d: 3.5 });
const red = underline(q1, word(q1, "acier"), { col: RED, w: 9, dy: 26 });
const seaTop = (t, x) => 742 + 9 * Math.sin(x / 92 + t * 1.6) + 5 * Math.sin(x / 41 - t * 1.1);
wash(3.75, (t) => [...Array.from({ length: 24 }, (_, i) => P(130 + i * 72.2, seaTop(t, 130 + i * 72.2), i % 23 === 0)), P(1790, 980, true), P(1000, 1000), P(130, 975, true)], SEA, { d: 1.05, passes: 2, k: .85, z: -3 });
const waves = (t) => A(sm(t, 4.5, 4.9), () => { sketch(t, Array.from({ length: 40 }, (_, i) => P(130 + i * 42.6, seaTop(t, 130 + i * 42.6))), { w: 5.5, col: DEEP, wob: .5 }); [[260, 905, 1], [760, 925, 2], [1180, 915, 3], [1600, 900, 4]].forEach(([x, y, s]) => sketch(t, P([x, y], [x + 34, y - 13], [x + 68, y], [x + 102, y - 13], [x + 136, y]).map(([a, b]) => [a + 10 * Math.sin(t * 1.2 + s), b]), { w: 4, col: DEEP, seed: s, wob: .5 })); });

// ---------- a tank: its glass, its water, the level that climbs by exactly what is pushed aside ----------
const tank = (a, x, y, o = {}) => ink(a, [P([x - 532, y - 480], [x - 478, y - 482]), sides([[x - 500, y - 480], [x - 500, y], [x + 500, y], [x + 500, y - 480]]), P([x + 478, y - 480], [x + 532, y - 482])], { w: 7, d: .85, ...o });
const water = (a, x, y, level, seed) => wash(a, (t) => { const h = level(t); return [...Array.from({ length: 14 }, (_, i) => P(x - 494 + i * 76, y - h.y + h.a * Math.sin(i * 1.05 + t * 7) * Math.cos(i * .4), i % 13 === 0)), P(x + 494, y - 6, true), P(x - 494, y - 6, true)]; }, SEA, { d: .8, hand: false, sound: "brush", passes: 2, seed, r: 2 });

// ---------- 2. the block sinks ----------
const X1 = 2880, Y1 = 900, FALL = 9.75, HIT = FALL + .46, REST = HIT + .62, BY = 360;
const blockY = (t) => t < FALL ? 0 : t < HIT ? (Y1 - DEPTH - BY) * ((t - FALL) / (HIT - FALL)) ** 2 : t < REST ? mix(Y1 - DEPTH - BY, Y1 - 5 - BY, outC((t - HIT) / (REST - HIT)) * .35 + .65 * (t - HIT) / (REST - HIT)) : Y1 - 5 - BY;
const lev1 = (t) => ({ y: DEPTH + AREA / TANK * cl((blockY(t) + BY - (Y1 - DEPTH)) / SIDE), a: t < HIT ? 1.5 : 1.5 + 22 * Math.exp(-(t - HIT) * 2.4) });
tank(6.0, X1, Y1); water(6.9, X1, Y1, lev1, 4);
const SQ = rectangle(X1 - SIDE / 2, BY - SIDE, SIDE, SIDE), one = group((t) => ({ y: blockY(t), r: .0, at: [X1, BY - 55] }), () => { wash(7.3, SQ, STEEL, { d: .3, hand: false, sound: false, r: 1.5, z: 2 }); const b = ink(7.15, SQ, { closed: true, w: 6, z: 3 }); return hatch(b, SQ, { gap: 28, w: 2.6, z: 3 }); });
const kg = write(one, "1 kg d'acier", X1 + 110, 330, 76);
sound(HIT, "splash", { gain: .8 }); sound(REST, "thud", { gain: .5, pitch: .8 }); for (let i = 0; i < 6; i++) sound(HIT + .25 + i * .13, "bubble", { gain: .25, pitch: 1 + .2 * rnd(i) });
const coule = write(10.95, "Il coule !", 1975, 660, 92, { col: RED });
const less = write(coule, "Il pousse", 3440, 560, 72, { d: .55 }), less2 = write(less, "0,13 kg d'eau.", 3436, 660, 60, { d: .9 }), less3 = write(less2, "C'est trop peu.", 3436, 750, 58, { d: .8 });

// ---------- 3. the same kilo, beaten into a hull ----------
const X2 = 960, Y2 = 1700, HAM = [18.5, 19.05, 19.6], BEND = 20.2, LEN = [SIDE, 330, 640, LONG], GO = 24.15, DROP = 25.0;
const same = write(15.35, "Le même kilo d'acier…", 700, 1355, 92, { d: 1.2 });
const ghost = ink(same, [[-1, -1], [1, -1], [1, 1], [-1, 1]].flatMap(([a, b], i, Q) => { const [c_, d_] = Q[(i + 1) % 4], k = 55; return [0, 1, 2].map((j) => [P(X2 + mix(a, c_, j / 3 + .04) * k, Y2 + mix(b, d_, j / 3 + .04) * k, true), P(X2 + mix(a, c_, j / 3 + .24) * k, Y2 + mix(b, d_, j / 3 + .24) * k, true)]); }), { w: 5, d: .42 });
hatch(ghost, rectangle(X2 - 55, Y2 - 55, SIDE, SIDE), { gap: 28, w: 2.6, until: HAM[0] + .001, fade: 0 });
wash(17.2, rectangle(X2 - 55, Y2 - 55, SIDE, SIDE), STEEL, { d: .4, hand: false, sound: false, r: 1.5, until: HAM[0] + .001, fade: 0 });
const other = write(21.15, "…mais une autre forme.", 900, 2060, 92, { d: 1.3 });
HAM.forEach((h, i) => { sound(h, "metal", { gain: .8, pitch: 1 + i * .12, d: .7 }); sound(h, "thud", { gain: .45, pitch: 1.4 }); }); sound(BEND, "boing", { gain: .55, pitch: .8 });
const lenAt = (t) => HAM.reduce((L, h, i) => mix(L, LEN[i + 1], back((t - h) / .22) * (t > h)), SIDE);
// ---------- 4. the hull floats ----------
const X3 = 2880, Y3 = 1980, LOADS = [29.95, 30.5];
const F1 = sinkFor(1.2), sink = (t) => FLOAT * settle(t, DROP + .42) + (F1 - FLOAT) * settle(t, LOADS[0], 1.2, 3) + (LOADED - F1) * settle(t, LOADS[1], 1.2, 3);
const lev2 = (t) => { const d = cl(sink(t), 0, LOW - TOP - 4); return { y: DEPTH + areaOf(d > 1 ? wet(d) : [P(0, 0)]) / TANK, a: 1.5 + (t > DROP ? 20 * Math.exp(-(t - DROP - .4) * 1.8) * sm(t, DROP + .35, DROP + .5) : 0) + LOADS.reduce((m, l) => m + (t > l ? 8 * Math.exp(-(t - l) * 3) : 0), 0) }; };
// where the hull is: beaten on its place, carried over to the tank, laid on the water, then afloat
const hullAt = (t) => { const surf = Y3 - lev2(t).y, float = surf + sink(t) - LOW, u = io((t - GO) / .9); if (t < GO) return [X2, Y2 + (SIDE / 2) - 4, 0]; const rest_ = Y3 - DEPTH - LOW; if (t < DROP + .42) { const v = cl((t - DROP) / .42); return [mix(X2, X3, u), mix(mix(Y2 + 51, 1480, sm(t, GO, GO + .75)), rest_, v * v), .10 * Math.sin(Math.PI * u)]; } return [X3, float, .05 * Math.exp(-(t - DROP - .42) * 1.3) * Math.sin((t - DROP) * 6) + .009 * Math.sin(t * 1.6)]; };
const tankB = tank(23.0, X3, Y3); water(23.6, X3, Y3, lev2, 8);
sound(GO, "whoosh", { d: .8, gain: .3 }); sound(DROP + .42, "splash", { gain: .9, pitch: .8, d: 1.1 });
const pousse = write(26.3, "Il pousse", 1975, 1620, 72), kilo = write(pousse, "1 kg d'eau.", 1965, 1720, 72, { col: DEEP });
const flotte = write(kilo, "Il flotte !", 3440, 1640, 88, { col: RED }), cerne = tick(flotte, 3600, 1740, 70, { col: RED, w: 11 });
const crate = (t, i) => { const x = i ? 96 : -96, a = LOADS[i]; if (t < a - .45) return null; const v = cl((t - a + .45) / .45); return [x, mix(-900, -LOW - 1, v * v)]; };
LOADS.forEach((l) => { sound(l, "thud", { gain: .6, pitch: 1.2 }); sound(l + .06, "splash", { gain: .25, d: .5 }); });
const plus = write(31.0, "Chargé de 0,4 kg, il s'enfonce.", 2180, 1350, 78, { d: 1.9 }), non = strike(plus, kilo, { col: RED }), oui = write(non, "1,4 kg d'eau.", 1965, 1815, 68, { col: DEEP });

// ---------- 5. the rule ----------
const rule = write(36.1, "Il flotte quand l'eau poussée pèse autant que lui.", 1920, 1145, 180, { al: "center", d: 2.6 });
mark(rule.b + .86, over(word(rule, "pèse autant")), { w: 130, d: .6 });

sound(5.1, "page", { d: .7, gain: .5 }); sound(14.85, "page", { d: .7, gain: .5 }); sound(35.1, "page", { d: .9, gain: .5 });
tune(176, "C4 G4 E5 G4 A3 E4 C5 E4 F3 C4 A4 C4 G3 D4 B4 D4", .2, 10.2, { gain: .2 }); tune(176, "A3 E4 C5 E4 F3 C4 A4 C4 C4 G4 E5 G4 G3 D4 B4 D4", 14.4, 24, { gain: .2 }); tune(176, "C4 G4 E5 G4 F3 C4 A4 C4 G3 D4 B4 D4 C4 G4 E5 C5", 25.9, 40.2, { gain: .22 });

// ---------- what lives ----------
const drops = (t, at_, x, y, n, pow, wide = 1) => { const a = t - at_; if (a < 0 || a > .9) return; for (let i = 0; i < n; i++) { const u = (rnd(i * 7 + n) - .5) * 2, vx = u * 420 * pow * wide, vy = -(520 + 420 * rnd(i + 40)) * pow * (1 - .4 * Math.abs(u)), px = x + u * 60 + vx * a, py = y + vy * a + 1100 * a * a; if (py < y + 4) oval(px, py, 7 + 5 * rnd(i), 9 + 6 * rnd(i), SEA, DEEP, 3, Math.atan2(vx, 900 * a)); } };
const bubbles = (t) => { for (let i = 0; i < 12; i++) { const a = t - HIT - .12 - i * .09, y = blockY(Math.min(t, HIT + .12 + i * .09)) + BY - 60 - a * 230; if (a > 0 && y > Y1 - lev1(t).y + 14) disc(X1 + (rnd(i) - .5) * 100 + 8 * Math.sin(a * 9 + i), y, 5 + 7 * rnd(i + 9), "rgba(255,255,255,.55)", DEEP, 2.6); } };
const surface = (t, x, y, lev, from) => A(sm(t, from, from + .5), () => { const h = lev(t), Q = Array.from({ length: 27 }, (_, i) => P(x - 494 + i * 38, y - h.y + h.a * Math.sin(i * .525 + t * 7) * Math.cos(i * .2))); sketch(t, Q, { w: 5, col: DEEP, wob: .4 }); });
const start = (t, x, y, a) => A(sm(t, a, a + .4), () => { c.setLineDash([16, 12]); line([[x - 560, y - DEPTH], [x + 494, y - DEPTH]], DEEP, 3); c.setLineDash([]); }); // where the water stood before
const hammer = (t) => { const a = outC((t - 18.1) / .3) * (1 - sm(t, 19.85, 20.2)); if (a <= 0) return; let r = .75; for (const h of HAM) { const u = (t - h + .2) / .2; if (u > 0 && u <= 1) r = .75 * (1 - u * u); else if (t > h && t < h + .3) r = .75 * sm(t, h + .04, h + .3); } const th = AREA / lenAt(t), y = Y2 + 55 - th; A(1, () => at(X2 + 432 + 620 * (1 - a), y - 62 - 420 * (1 - a), 1, 1, () => { box(-470, -34, 76, 96, 8, "#8794A4", THEME.ink, 5); box(-486, 44, 108, 18, 5, "#6E7B8C", THEME.ink, 5); box(-394, -14, 430, 36, 14, "#D9A45B", THEME.ink, 5); line([[-360, 4], [-200, 0], [-40, 6]], "#B27E3C", 3); }, r * .8)); for (const h of HAM) { const u = (t - h) / .22; if (u > 0 && u < 1) for (let i = 0; i < 8; i++) { const g = -Math.PI * (i + .5) / 8, d = mix(70, 150, outC(u)); line([[X2 + Math.cos(g) * d, Y2 + 20 + Math.sin(g) * d * .7], [X2 + Math.cos(g) * (d + 40 * (1 - u)), Y2 + 20 + Math.sin(g) * (d + 40 * (1 - u)) * .7]], RED, 6); } } };
const metalShape = (t) => { if (t < HAM[0] + .001) return; const S = steel(lenAt(t), back((t - BEND) / .55) * (t > BEND)), [x, y, r] = hullAt(t), Q = sides(S.all), drop = t < BEND ? -S.th / 2 + LOW : 0; at(x, y + (t < GO ? -S.th / 2 + 4 : 0), 1, 1, () => { LOADS.forEach((_, i) => { const p = crate(t, i); if (!p) return; const [cx, cy] = p, w = 148, h = 116; trace(rectangle(cx - w / 2, cy - h, w, h)); paint(THEME.bg); aquarelle(flow(rectangle(cx - w / 2, cy - h, w, h), 9, true), "#D9A45B", { seed: 60 + i }); sketch(t, rectangle(cx - w / 2, cy - h, w, h), { closed: true, w: 5, seed: 70 + i }); sketch(t, P([cx - w / 2, cy - h * .66], [cx + w / 2, cy - h * .66]), { w: 3.5, seed: 80 + i }); sketch(t, P([cx - w / 2, cy - h * .33], [cx + w / 2, cy - h * .33]), { w: 3.5, seed: 90 + i }); }); trace(S.all); paint("#B4C0CB"); aquarelle(flow(Q, 9, true), STEEL, { seed: 12, edge: false }); sketch(t, Q, { closed: true, w: 5.5, seed: 33, wob: .7 }); }, r); };
// the water pushed aside: the part of the hull under the level, shaded in the colour of water
const pushed = (t) => { const k = sm(t, 26.0, 26.8); if (k <= 0) return; const [x, y, r] = hullAt(t), d = cl(sink(t), 2, LOW - TOP - 4), O = wet(d); A(k, () => at(x, y, 1, 1, () => { within(() => trace(O), () => { c.fillStyle = "rgba(44,122,148,.30)"; c.fillRect(-500, -400, 1000, 500); for (let i = -24; i < 24; i++) line([[i * 30, 60], [i * 30 + 300 * k, 60 - 340 * k]], DEEP, 3); }); }, r)); };
const emptyHull = (t, v) => { if (t < DROP + .3) return; const [x, y, r] = hullAt(t), I = HULL.inner.map(([a, b]) => P(x + a * Math.cos(r) - b * Math.sin(r), y + a * Math.sin(r) + b * Math.cos(r))), s = Y3 - lev2(t).y; within(() => trace(I), () => within(() => { c.beginPath(); c.rect(x - 500, s - 14, 1000, 400); }, () => paper(v, true))); }; // no water inside the hull: the page shows

notebook(41.2, [[0, [960, 540, 1]], [4.95, [960, 540, 1]], [6.0, [2880, 560, 1]], [14.8, [2880, 560, 1]], [15.75, [960, 1660, 1]], [16.75, [960, 1660, 1]], [17.65, [960, 1700, 1.6]], [20.45, [960, 1700, 1.6]], [21.2, [960, 1660, 1]], [22.15, [960, 1660, 1]], [23.0, [1992, 1700, .69]], [24.2, [1992, 1700, .69]], [25.4, [2880, 1680, 1]], [35.0, [2880, 1680, 1]], [36.2, [1920, 1100, .455]]], {
  under: (t) => { if (t > 6.5) start(t, X1, Y1, HIT); if (t > GO) { c.setLineDash([22, 16]); trace(HULL.all.map(([x, y]) => P(X2 + x, Y2 + 55 - LOW + y))); paint(null, THEME.ink2, 4); c.setLineDash([]); } if (t > 23) start(t, X3, Y3, DROP + .5); },
  over: (t, v) => { waves(t); surface(t, X1, Y1, lev1, 7.4); drops(t, HIT, X1, Y1 - DEPTH, 16, 1); bubbles(t); surface(t, X3, Y3, lev2, 24.1); emptyHull(t, v); pushed(t); metalShape(t); hammer(t); drops(t, DROP + .42, X3 - 400, Y3 - DEPTH, 9, .9, .3); drops(t, DROP + .42, X3 + 400, Y3 - DEPTH, 9, .9, .3); },
});
