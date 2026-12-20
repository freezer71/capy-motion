// Torréfaction Lune, the year in figures. The gesture: the last drop, the one that makes the cup overflow.
//   matter   coffee: it pours, swells above the brim, gives way, runs; jute sags; beans roll
//   colours  the field follows the roast: raw green → cherry red (the big hit only) → straw → cinnamon → dark roast
//   letters  Gill Sans UltraBold, swollen like a bean in the heat
//   impact   drops that fly, weight that squashes. Nothing else
const GREEN = "#B9D27C", RED = "#E5232F", STRAW = "#F6D983", CINNAMON = "#CF7431", ROAST = "#2A120B", COFFEE = "#4B2112", CREMA = "#D6924A", MILK = "#FFF4DF", JUTE = "#E8C892", LEAF = "#5D7A35";
look({ bg: GREEN, ink: ROAST, accent: RED, locale: "fr-FR", font: '"Gill Sans", "Gill Sans MT", "Arial Black", sans-serif' });
const SOURCE = "Données d’exemple", LAST = 31000, YEAR = 48000;

// ---------- the score, in beats ----------
tempo(132); const B = beat, END = B(43.8);
hit(0, 18, "thud"); sound(0, "bubble", { d: .6, gain: .5 }); hit(B(2), 22, "hit", { pitch: .8 });
const G1 = hit(B(4), 18, "thud"), G2 = hit(B(6), 24, "hit"), G3 = hit(B(8), 34, "hit", { pitch: .8 }); sound(B(9), "snap", { gain: .6 });
[4, 5, 6, 7, 8].forEach((b, i) => sound(B(b) + .05, "bubble", { pitch: .8 + i * .12, gain: .45 }));
const STOP = B(9.1), BIG = hit(B(12), 60, "boom"), LOOSE = BIG - .3; sound(LOOSE, "fall", { d: .3, gain: .5 }); sound(BIG, "shatter", { gain: .35, pitch: .6 }); sound(BIG + .1, "bubble", { d: .8 });
const FLOOD = B(13.3), UNDER = B(14.5); sound(FLOOD, "whoosh", { d: UNDER - FLOOD }); sound(B(14.7), "riser", { d: B(2.3), gain: .6 });
const ALL = hit(B(17), 38, "boom"); hit(B(18), 15, "thud"); const OLD = hit(B(19.5), 18, "snap");
const STREET = hit(B(23), 20, "thud"); sound(STREET - .3, "whoosh", { d: .3 }); const S2 = hit(B(25), 32, "hit"), S3 = hit(B(26), 38, "hit", { pitch: .82 }); hit(B(27), 12, "snap");
const SACK0 = B(29.3), SACKS = B(32), TONS = hit(SACKS, 42, "boom"); sound(B(28.4), "fall", { d: B(.8), gain: .6 }); hit(B(29.2), 26, "thud", { pitch: .7 }); [.25, .42, .56, .68, .78, .86, .93].forEach((k, i) => hit(mix(SACK0, SACKS, k), 9 + i * 2.4, "thud", { pitch: 1.1 - i * .05 })); hit(B(33), 14, "thud");
const BEANS = B(35), CUPS = B(36); sound(BEANS - .05, "rumble", { d: .55 }); const FILL0 = B(36.2), FILL1 = B(38); for (let i = 0; i < 10; i++) sound(mix(FILL0, FILL1, (i + .5) / 10), "pop", { pitch: .8 + i * .07, gain: .4 });
const BACKS = hit(FILL1, 40, "boom"); hit(B(39), 14, "thud"); const LUNE = B(40.6); sound(LUNE - .3, "whoosh", { d: .4 }); hit(B(41.2), 26, "boom"); sound(B(41.2), "ding"); hit(B(42), 14, "thud");
music([[0, B(9)], [BIG, STREET], [STREET, END - B(1)]], { groove: "funk", root: 49, line: [0, 0, 10, 12, 0, 7, 10, 5] }); // nothing while the drop swells

// darker, towards the roast: tone() of the kit darkens towards a navy blue
const shade = (h, k) => { const v = (s) => [1, 3, 5].map((i) => parseInt(s.slice(i, i + 2), 16)), a = v(h), b = v(ROAST); return "#" + a.map((q, i) => Math.round(mix(q, b[i], k)).toString(16).padStart(2, "0")).join(""); };
// ---------- helpers that another film could use ----------
// drops: a liquid struck. Round drops that fly, fall, and stretch along their way. u in seconds since the hit
function drops(x, y, u, { n = 14, v = 1300, size = 22, cols = [COFFEE], aim = -Math.PI / 2, open = 2, g = 3600, seed = 0, life = 1.2, wide = 0 } = {}) { if (u <= 0 || u > life) return; for (let i = 0; i < n; i++) { const q = aim + (rnd(i * 3 + seed) - .5) * open, s = v * (.45 + .65 * rnd(i * 7 + seed)), r = size * (.35 + .9 * rnd(i * 11 + seed)) * (1 - sm(u, life * .6, life)), vx = Math.cos(q) * s, vy = Math.sin(q) * s + g * u, e = cl(Math.hypot(vx, vy) / 3200, 0, .45); oval(x + (rnd(i * 17 + seed) - .5) * wide + vx * u, y + Math.sin(q) * s * u + g * u * u / 2, r * (1 + e), r * (1 - e * .6), cols[i % cols.length], null, 0, Math.atan2(vy, vx)); } }
// landed: a solid thing that comes from above and lands at T. Returns [height still to fall, squash]: at(x, y + h, 1 + q, 1 - q, …)
const landed = (t, T, { g = 24000, soft = .16, hop = 22 } = {}) => { const u = t - T; return u < 0 ? [-g * u * u / 2, -cl(-u * 2, 0, .08)] : [u < .15 ? -hop * Math.sin(u / .15 * Math.PI) : 0, soft * Math.exp(-u * 13) * Math.cos(u * 38)]; };
// tide: a liquid that covers the frame from below, its crest in waves. u 0 → 1
function tide(u, t, col, crest) { if (u <= 0) return; const y = mix(H + 160, -200, u), P = (dy, k) => { const L = [[-60, H + 60]]; for (let x = -60; x <= W + 60; x += 30) L.push([x, y + dy + 46 * Math.sin(x / 130 + t * 11 + k) + 26 * Math.sin(x / 61 - t * 15 + k)]); L.push([W + 60, H + 60]); return L; }; poly(P(-34, .5)); paint(crest); poly(P(0, 0)); paint(col); }
function moon(x, y, r, col, turn = -.5) { at(x, y, 1, 1, () => { const a = .55, d = r * .42, px = r * Math.cos(a), py = r * Math.sin(a), f = Math.atan2(py, px - d); c.beginPath(); c.arc(0, 0, r, a, TAU - a); c.arc(d, 0, Math.hypot(px - d, py), -f, f, true); c.closePath(); paint(col); }, turn); }
function bean(x, y, r, a, col) { at(x, y, 1, 1, () => { oval(0, 0, r, r * .7, shade(col, .45)); oval(-r * .02, -r * .04, r * .93, r * .62, col); path([[-r * .88, r * .04], [-r * .4, -r * .1], [0, 0], [r * .4, r * .1], [r * .88, -r * .04]], false); paint(null, shade(col, .55), r * .13); path([[-r * .6, -r * .34], [-r * .2, -r * .5], [r * .25, -r * .47]], false); paint(null, tone(col, .28), r * .09); }, a); }

// ---------- 1. the cup. 18 px for 1 000 cups: its brim is last year, 31 000 ----------
const PX = 18, BRIM = -LAST / 1000 * PX, HALF = 300, SPOUT = -850;
const FILL = [[0, 0], [B(2), 4], [G1 - .13, 5.5], [G1, 10], [G2 - .13, 14], [G2, 20], [G3 - .13, 24.5], [G3, 31]];
const level = (t) => { if (t <= 0) return 0; for (let i = 1; i < FILL.length; i++) if (t < FILL[i][0]) return mix(FILL[i - 1][1], FILL[i][1], (t - FILL[i - 1][0]) / (FILL[i][0] - FILL[i - 1][0])); return 31; };
const swell = (t) => 30 * sm(t, G3 + .05, LOOSE) ;                                                                   // above the brim, held by its own skin
const wave = (x, t) => { let y = 0; for (const [k, a] of [[0, 20], [G1, 20], [G2, 22], [G3, 13]]) if (t > k) y += a * Math.exp(-(t - k) * 3.2) * Math.cos(x / 62 - (t - k) * 17) * Math.cos(x / 400); return y + (t < STOP ? 3.5 * Math.sin(Math.abs(x) / 24 - t * 24) * Math.exp(-Math.abs(x) / 160) : 0) + 1.6 * Math.sin(t * 37) * Math.cos(x / 95) * sm(t, LOOSE - .7, LOOSE) * (t < BIG ? 1 : 0); };
const surface = (x, t) => -level(t) * PX - swell(t) * (1 - (x / HALF) ** 2) ** .6 + wave(x, t) * (1 - .75 * sm(t, G3, G3 + .4));
function liquid(t) { const top = [], crema = []; for (let x = -HALF; x <= HALF; x += 10) { const y = surface(x, t); top.push([x, y]); crema.unshift([x, y + Math.min(30, level(t) * 5) + 5 * Math.sin(x / 37 + t * 3)]); }
  poly([[-HALF, 0], ...top, [HALF, 0]]); paint(COFFEE); c.save(); c.clip(); c.fillStyle = "#5E2C18"; c.fillRect(-HALF + 34, -700, 30, 900); c.fillRect(-HALF + 78, -700, 10, 900); c.fillStyle = "#3C190D"; c.fillRect(HALF - 70, -700, 80, 900);
  for (let i = 0; i < 26; i++) { const r = 4 + 9 * rnd(i * 5), k = (t * (.5 + rnd(i)) + rnd(i * 3)) % 1, y = -level(t) * PX * k; disc((rnd(i * 9) - .5) * 300 + 10 * Math.sin(t * 6 + i), y, r * cl(k * 5), null, "#7A4022", 3.5); } c.restore();
  poly([...top, ...crema]); paint(CREMA); line(top, "#F3C586", 6); for (let i = 0; i < 9; i++) { const x = (rnd(i * 23) - .5) * 520; disc(x, surface(x, t) + 12, Math.min(3 + 4 * rnd(i), level(t)), "#F3C586"); } }
const inner = () => c.roundRect(-HALF, -760, HALF * 2, 760, [0, 0, 46, 46]);
function cupBack(bg) { const G = tone(bg, .5), E = shade(bg, .62); const h = [[HALF + 10, -470], [HALF + 120, -478], [HALF + 178, -400], [HALF + 176, -240], [HALF + 116, -150], [HALF + 10, -140]]; line(h, E, 66); line(h, G, 50); line(h.slice(1, 4).map(([x, y]) => [x - 10, y]), tone(bg, .85), 9); c.beginPath(); inner(); c.save(); c.clip(); c.fillStyle = tone(bg, .2); c.fillRect(-HALF, BRIM, HALF * 2, 800); c.restore(); }
function cupFront(bg) { const G = tone(bg, .5), E = shade(bg, .62); c.beginPath(); c.roundRect(-HALF - 30, BRIM - 4, HALF * 2 + 60, 64 - BRIM, [14, 14, 70, 70]); c.roundRect(-HALF, BRIM - 40, HALF * 2, 40 - BRIM, [0, 0, 46, 46]); c.fillStyle = G; c.save(); c.clip("evenodd"); c.fillRect(-400, BRIM - 4, 800, 900); c.fillStyle = tone(bg, .85); c.fillRect(-HALF - 22, BRIM + 20, 8, 420); c.fillRect(-200, 34, 260, 9); c.restore();
  c.beginPath(); c.moveTo(-HALF, BRIM + 4); c.lineTo(-HALF, -46); c.arcTo(-HALF, 0, -HALF + 46, 0, 46); c.lineTo(HALF - 46, 0); c.arcTo(HALF, 0, HALF, -46, 46); c.lineTo(HALF, BRIM + 4); c.arc(HALF + 15, BRIM + 11, 15, Math.PI, TAU); c.lineTo(HALF + 30, -6); c.arcTo(HALF + 30, 60, HALF - 40, 60, 70); c.lineTo(-HALF + 40, 60); c.arcTo(-HALF - 30, 60, -HALF - 30, 0, 70); c.lineTo(-HALF - 30, BRIM + 11); c.arc(-HALF - 15, BRIM + 11, 15, Math.PI, TAU); paint(null, E, 8); }
const graduations = (t) => { for (let v = 1; v < 31; v++) { const y = -v * PX, big = v % 10 === 0, wet = v < level(t); c.fillStyle = wet ? "#F3C586" : shade(GREEN, .5); c.fillRect(HALF - (big ? 74 : v % 5 ? 20 : 40), y - (big ? 3 : 1.5), big ? 74 : v % 5 ? 20 : 40, big ? 6 : 3); } };
function machine(t) { const E = "#1B1210"; at(0, SPOUT, 1, 1, () => { // the filter holder of the espresso machine, its spout, its handle
    box(96, -156, 1200, 58, 26, E); box(150, -146, 1000, 12, 6, "#5B4038"); box(86, -164, 74, 74, 14, "#C9CFCB", "#59605C", 7);
    poly([[-34, -70], [34, -70], [24, 0], [-24, 0]]); paint("#AEB6B1", "#59605C", 7); poly([[-118, -190], [118, -190], [104, -96], [56, -62], [-56, -62], [-104, -96]]); paint("#D7DDD9", "#59605C", 7); box(-134, -214, 268, 44, 12, "#EEF2EF", "#59605C", 7); c.fillStyle = "#fff"; c.fillRect(-92, -160, 14, 60); c.fillStyle = "#AEB6B1"; c.fillRect(62, -160, 26, 58); }); }
function stream(t) { if (t < STOP + .34) { const a = t < STOP ? SPOUT : SPOUT + 2600 * (t - STOP) ** 2 * 1.2, b = surface(0, t) + 16; if (a < b) { const L = [], R = [], surge = [G1, G2, G3].reduce((m, k) => Math.max(m, win(t, k - .2, k + .12, .08)), 0); for (let i = 0; i <= 24; i++) { const y = mix(a, b, i / 24), w = (19 + 13 * surge) * (1 - .25 * i / 24) + 2.6 * Math.sin(y / 34 - t * 42) + 16 * cl((i - 18) / 6) ** 3 - (t > STOP ? 15 * cl(1 - i / 4) : 0); L.push([-w, y]); R.unshift([w, y]); } poly([...L, ...R]); paint(COFFEE); line(L.slice(1, -2).map(([x, y]) => [x + 11, y]), "#8A4B28", 6); } }
  if (t > STOP + .25 && t < BIG) { const g = sm(t, STOP + .25, LOOSE), r = 6 + 25 * g, f = t > LOOSE ? (surface(0, BIG) - 18 - SPOUT - 44) * ((t - LOOSE) / .3) ** 2 : 0, y = SPOUT + 6 + r * 1.25 * g + f, e = t > LOOSE ? .16 * (t - LOOSE) / .3 : .08 * Math.sin(t * 21) * g; path([[0, y - r * (1.9 + e * 2)], [r * .62, y - r * .45], [r * (1 - e), y + r * .25], [0, y + r * (1.05 + e)], [-r * (1 - e), y + r * .25], [-r * .62, y - r * .45]]); paint(COFFEE); oval(-r * .36, y + r * .1, r * .14, r * .3, "#B9733F", null, 0, .3); if (t < LOOSE) { c.fillStyle = COFFEE; c.fillRect(-18 * (1 - g * .4), SPOUT - 2, 36 * (1 - g * .4), 8); } } }
// the cup gives way: a crown of coffee stands up, sheets run down the glass
function overflow(t) { const u = t - BIG; if (u < 0) return; const up = u < .34 ? outC(u / .34) : 1 - .75 * ((u - .34) / .75) ** 2, M = 620 * up, P = [], n = 15, tips = [];
  for (let i = 0; i < n; i++) { const k = i / (n - 1) * 2 - 1, tip = i % 2, h = M * (tip ? .62 + .5 * rnd(i * 13) : .3 + .16 * rnd(i * 7)) * (1 - .35 * k * k), x = k * (HALF + 24) * (1 + .62 * h / 620 * (tip ? 1 : .8)); if (tip) tips.push([x, BRIM - h, 26 + 20 * rnd(i * 3)]); P.push([x, BRIM - h]); }
  const run = (s) => { const L = [], len = 1500 * u * u + 520 * u; for (let y = 0; y <= len; y += 40) L.push([s * (HALF + 24 + 54 * outC(u * 4) + 13 * Math.sin(y / 70 - u * 16 + s)), BRIM + y]); return [...L, [s * (HALF + 40), BRIM + len + 56], [s * (HALF - 14 - 20 * rnd(3)), BRIM + len * .86]]; };
  const body = () => { path([[-HALF - 30, BRIM + 70], ...P, [HALF + 30, BRIM + 70]]); };
  for (const s of [-1, 1]) { path([[s * (HALF - 24), BRIM - 20], ...run(s)]); paint(COFFEE); } body(); paint(COFFEE); for (const [x, y, r] of tips) disc(x, y - 6, r, COFFEE);
  c.save(); body(); c.clip(); P.forEach(([x, y], i) => { if (i % 2 && u > .1) { path([[x - 10, y + 24], [x * .8 - 8, y + 130], [x * .62, BRIM - 10]], false); paint(null, "#7A4022", 13); } }); c.restore(); if (u > .1) line(P.map(([x, y]) => [x * .93, mix(y, BRIM, .35)]).slice(1, -1), CREMA, 11);
  drops(0, BRIM - 60, u, { n: 46, v: 2500, size: 40, open: 2.5, wide: 560, cols: [COFFEE, COFFEE, CREMA], g: 3300, seed: 5, life: 1.6 }); }
function cup(t) { const bg = t < BIG ? GREEN : RED, back1 = t - BIG;
  const look3 = keys(t, [[B(3.35), [40, -665, 1]], [G1, [0, -300, 1.5]], [G2 - .1, [0, -330, 1.5]], [G2, [0, -450, 1.5]], [G3 - .12, [0, -480, 1.5]], [G3 + .1, [0, -560, 1.5]], [STOP, [0, -565, 1.5]], [LOOSE, [0, -650, 1.72]], [BIG, [0, -650, 1.72]]]);
  const V = t < BIG ? look3 : [mix(0, 30, outC(back1 / .25)), mix(-650, -640, outC(back1 / .25)), mix(1.72, .86, outC(back1 / .25))]; V[2] *= 1 + .05 * (pulse(t, G1) + pulse(t, G2) + pulse(t, G3)) * (t < BIG ? 1 : 0); flat(bg);
  shot(t, V, () => { c.fillStyle = shade(bg, .16); c.fillRect(-3000, 64, 6000, 3000); oval(20, 66, 420, 20, shade(bg, .38)); machine(t); cupBack(bg); within(inner, () => { if (t > 0) liquid(t); graduations(t); }); stream(t); within(inner, () => { drops(0, -10, t, { n: 18, v: 1350, size: 17, open: 2.6, seed: 2, life: .7 }); [G1, G2].forEach((k, i) => drops(0, surface(0, k), t - k, { n: 14, v: 1250 + i * 150, size: 14, open: 1.7, seed: 40 + i, life: .6 })); }); cupFront(bg); drops(0, BRIM, t - G3, { n: 12, v: 900, size: 18, open: 1.5, seed: 77, life: .6 }); overflow(t); });
  slam(t, -.2, B(3.6), "CETTE ANNÉE,", 540, 335, 150); slam(t, B(2), B(3.6), "ÇA DÉBORDE.", 540, 478, 168, { col: COFFEE });
  const deep = { col: MILK, room: 800 }; slam(t, G1, G2 - .12, "10 000", 540, 1250, 230, deep); slam(t, G2, G3 - .12, "20 000", 540, 1250, 230, deep); slam(t, G3, B(10.3), "31 000", 540, 1200, 250, deep); slam(t, B(9), B(10.6), "L’AN DERNIER", 540, 1385, 120, { col: "#F3C586", room: 800 });
  tide(cl((t - FLOOD) / (UNDER - FLOOD)) ** 1.5, t, ROAST, COFFEE); }

// ---------- 2. 48 000 cups, one drawn for each: 160 × 300 ----------
const CW = 512, CH = 512 * 6.4 / 6.75;
// a cup from above, radius 140 on a saucer of 212. fill 0 → 1
function cupTop(saucer, a, fill = 1) { disc(0, 5, 214, "rgba(0,0,0,.28)"); disc(0, 0, 212, saucer); disc(0, 0, 178, null, shade(saucer, .14), 9); at(0, 0, 1, 1, () => { box(120, -24, 92, 48, 22, "#E9D6B4"); box(120, -27, 88, 42, 20, MILK); }, a); disc(0, 0, 146, "#E9D6B4"); disc(-3, -4, 141, MILK); disc(0, 0, 121, "#D9C29B"); if (fill > 0) { const r = 117 * fill; disc(0, 0, r, CREMA); disc(1, 2, r * .88, COFFEE); c.beginPath(); c.arc(0, 0, r * .66, 3.5, 4.6); paint(null, "#8A4B28", 13 * fill); } }
const TABLE = "#B8521F", SAUCERS = [MILK, "#F0A94F", GREEN, MILK, "#F6D983"];
const field = crowd({ cols: 160, rows: 300, w: CW, h: CH, near: .78, draw: (i, j) => { c.fillStyle = TABLE; c.fillRect(0, 0, CW, CH); at(CW / 2, CH / 2, 1.08, 1.08, () => cupTop(SAUCERS[(i * 2 + j * 3 + (i * j) % 3) % 5], rnd(i * 5 + j * 31) * TAU)); } });
function many(t) { const u = sm(t, UNDER + .1, ALL) , j = jolt(t); flat(t < ALL - .1 ? ROAST : TABLE);
  wipe(outC((t - UNDER + .02) / .3), "circle", () => { flat(TABLE); field(u, null, j); });
  if (t > ALL - .02) { // last year's 31 000: 193 rows from the bottom, and 120 cups of the next one
    const y = H - 193 * 6.4 + j[1], x = 120 * 6.75 + j[0], k = cl((t - OLD + .24) / .24) ** 2, zone = () => { c.beginPath(); c.moveTo(-40, H + 40); c.lineTo(-40, y - 6.4); c.lineTo(x, y - 6.4); c.lineTo(x, y); c.lineTo(W + 40, y); c.lineTo(W + 40, H + 40); c.closePath(); };
    c.save(); c.beginPath(); c.rect(-40, mix(H + 60, y - 30, k), W + 80, H + 100); c.clip(); zone(); paint("rgba(42,18,11,.8)"); c.restore(); if (k > .98) { c.beginPath(); c.moveTo(-40, y - 6.4); c.lineTo(x, y - 6.4); c.lineTo(x, y); c.lineTo(W + 40, y); paint(null, MILK, 7); }
    plate(t); slam(t, ALL, STREET - .12, "48 000", 540, 377, 208, { col: ROAST }); slam(t, B(18), STREET - .12, "TASSES SERVIES", 540, 510, 88, { col: ROAST }); slam(t, B(18.5), STREET - .12, "1 point = 1 tasse", 540, 592, 46, { col: CINNAMON, w: 700 });
    slam(t, OLD, STREET - .12, "31 000", 540, 1010, 190, { col: MILK }); slam(t, OLD + B(.5), STREET - .12, "L’AN DERNIER", 540, 1150, 94, { col: MILK }); }
  figure("crowd", { source: SOURCE, at: ALL }, [YEAR, LAST]); }
const plate = (t) => { const k = outC((t - ALL + .05) / .12) * (1 - sm(t, STREET - .2, STREET - .1)), h = mix(222, 372, outC((t - B(18) + .05) / .12)); if (k > 0) box(540 - 480 * k, 264, 960 * k, h, 56 * k, MILK); }; // a pool of milk under the words: they stay readable on 48 000 cups

// ---------- 3. one shop, then three ----------
function shop(h, wall, trim, seed) { const E = shade(wall, .62), w = 164; box(-w, -h, w * 2, h, [10, 10, 0, 0], wall, E, 5); box(-w - 12, -h - 14, w * 2 + 24, 34, 6, trim, E, 5);
  const floors = Math.floor((h - 420) / 170); for (let f = 0; f < floors; f++) for (const s of [-1, 1]) { const y = -h + 62 + f * ((h - 440) / floors); box(s * 78 - 42, y, 84, 112, [42, 42, 4, 4], "#FFE9AE", E, 5); c.fillStyle = E; c.fillRect(s * 78 - 2, y, 4, 112); c.fillRect(s * 78 - 42, y + 54, 84, 4); box(s * 78 - 52, y + 112, 104, 13, 4, trim, E, 4); }
  box(-w + 8, -396, w * 2 - 16, 80, 8, ROAST, E, 4); moon(-84, -356, 24, "#F0A94F"); txt("LUNE", 24, -339, 50, { w: 900, col: MILK, al: "center" });
  box(-w + 18, -300, 182, 236, 6, "#FFF1C9", E, 5); box(-w + 18, -64, 182, 64, 0, trim, E, 5); box(60, -300, 88, 300, [6, 6, 0, 0], trim, E, 5); box(74, -214, 60, 116, 4, "#FFF1C9", E, 4); disc(72, -74, 6, MILK);
  c.fillStyle = E; c.fillRect(-w + 18, -142, 182, 7); for (const [x, kind] of [[-118, 0], [-60, 1], [-4, (seed + 1) % 2]]) { if (kind) { box(x - 22, -202, 44, 60, [10, 10, 2, 2], "#B5652B", E, 3.5); disc(x, -168, 11, MILK); } else { c.beginPath(); c.roundRect(x - 22, -176, 44, 34, [2, 2, 16, 16]); paint(MILK, E, 3.5); c.beginPath(); c.arc(x + 23, -162, 9, -1.4, 1.5); paint(null, E, 4); } } for (let i = 0; i < 7; i++) bean(-132 + i * 24, -72, 13, i * 1.3, "#7A4022"); // the sill: beans
  for (let i = 0; i < 8; i++) { const x = -w - 6 + i * 42.5; poly([[x + 5, -312], [x + 37.5, -312], [x + 42.5, -252], [x, -252]]); c.roundRect(x, -254, 42.5, 34, [0, 0, 21, 21]); paint(i % 2 ? MILK : trim, E, 3); } c.fillStyle = "rgba(42,18,11,.16)"; c.fillRect(-w - 6, -258, 340, 7); }
const STREETS = [[0, 640, "#FFF4DF", "#4B2112", STREET], [-354, 810, GREEN, LEAF, S2], [354, 940, "#EFA55A", "#8C3F1B", S3]];
function street(t, now = t) { const V = keys(t, [[S2 - .42, [0, -410, 1.65]], [S2 - .06, [0, -620, 1]]]); V[2] *= 1 + .1 * Math.exp(-(t - STREET) * 7) + .03 * pulse(t, S3); flat(STRAW);
  shot(t, V, () => { c.fillStyle = "#E3B654"; c.fillRect(-3000, 0, 6000, 3000); c.fillStyle = "#C99637"; c.fillRect(-3000, 0, 6000, 16); for (let i = -9; i < 10; i++) c.fillRect(i * 150 + 40, 70, 80, 10);
    STREETS.forEach(([x, h, wall, trim, T], i) => { const [fall, q] = i ? landed(t, T, { g: 60000, soft: .09, hop: 14 }) : [0, .05 * pulse(t, STREET, 9)], hop = STREETS.reduce((a, s) => { const u = t - s[4]; return s[4] > T && u > 0 && u < .22 ? -34 * Math.sin(u / .22 * Math.PI) : a; }, 0); if (fall < -2600) return; oval(x, 8, 180, 12, "#C99637"); at(x, fall + hop, 1 + q, 1 - q, () => shop(h, wall, trim, i)); if (i) for (const s of [-1, 1]) for (let k = 0; k < 4; k++) { const u = (t - T) / .4; if (u > 0 && u < 1) disc(x + s * (150 + (60 + 40 * k) * outC(u)), -8 - 26 * k * u, (30 - 4 * k) * (1 - u), "#FFF4DF"); } }); });
  figure("shops", { source: SOURCE, at: S3 }, [1, 3]); slam(now, STREET, S2 - .15, "1 BOUTIQUE", 540, 360, 190); slam(t, B(23.2), S2 - .15, "L’AN DERNIER", 540, 490, 92, { col: COFFEE }); slam(t, S3, B(29), "3 BOUTIQUES", 540, 360, 190); slam(t, B(27), B(29), "CETTE ANNÉE", 540, 490, 92, { col: COFFEE }); }
// the awning that comes down over the cups and opens the street
function awning(t) { const u = (t - STREET + .3) / .34, y = mix(-260, H + 40, u * u); c.save(); c.beginPath(); c.rect(0, 0, W, Math.max(0, y + 20)); c.clip(); street(Math.max(t, STREET), t); c.restore(); for (let i = 0; i < 8; i++) { const w = W / 8; c.beginPath(); c.rect(i * w, y - 130, w, 180); c.roundRect(i * w, y + 48, w, 74, [0, 0, 60, 60]); paint(i % 2 ? MILK : COFFEE); } c.fillStyle = "rgba(42,18,11,.18)"; c.fillRect(0, y + 38, W, 12); }

// ---------- 4. twelve tonnes: 200 sacks of 60 kg, 10 × 20 ----------
const KG = 60, NS = 12000 / KG, SP = 49, ORDER = (() => { const L = []; for (let r = 0; r < NS / 10; r++) { const row = [...Array(10).keys()].sort((a, b) => rnd(r * 31 + a * 7) - rnd(r * 31 + b * 7)); row.forEach((i, k) => L.push({ r, i, T: mix(SACK0, SACKS - .05, ((r * 10 + k) / (NS - 1)) ** .62) })); } return L; })();
function sack(w, h, s = 0, mark = true) { const E = "#8A5A2B", a = w / 2, b = h / 2; const P = [[-a * 1.02, -b * 1.02], [-a * .8, -b * .86], [-a * .3, -b * (1.02 + .1 * s)], [a * .35, -b * (1 + .12 * (1 - s))], [a * .8, -b * .86], [a * 1.02, -b * 1.02], [a * .97, -b * .3], [a * 1.0, b * .4], [a * .9, b * .96], [a * .2, b * 1.02], [-a * .4, b], [-a * .9, b * .96], [-a, b * .4], [-a * .97, -b * .3]]; path(P); paint(null, E, h * .1); path(P); paint([JUTE, "#DDB97E", "#F0D3A2"][Math.floor(s * 3)]); c.save(); c.clip(); c.fillStyle = "rgba(138,90,43,.28)"; c.fillRect(-a * 1.1, b * .5, w * 1.1, b); c.restore(); c.setLineDash([h * .09, h * .07]); line([[-a * .88, -b * .55], [-a * .86, b * .6]], E, h * .035); line([[a * .88, -b * .55], [a * .86, b * .6]], E, h * .035); c.setLineDash([]); if (mark) moon(0, 0, b * .52, "#7A4022"); }
function load(t) { flat(CINNAMON); const k = io((t - SACK0 - .25) / (SACKS - SACK0 - .25)), V = [0, mix(-380, -705, k), mix(1.75, 1, k) * (1 + .05 * pulse(t, SACKS))], crush = .035 * Math.exp(-Math.max(0, t - SACKS) * 9) * Math.cos((t - SACKS) * 40) * (t >= SACKS ? 1 : 0);
  shot(t, V, () => { c.fillStyle = "#8C4519"; c.fillRect(-3000, 0, 6000, 3000); c.fillStyle = "#B56027"; c.fillRect(-3000, 0, 6000, 14); at(0, 0, 1 + crush * .5, 1 - crush, () => { for (const { r, i, T } of ORDER) { if (t < T - .34) continue; const [f, q] = landed(t, T, { soft: .2, hop: 5 }); at((i - 4.5) * 101 + (r % 2 ? 13 : -13), -(r + .5) * SP + f, 1 + q * .5, 1 - q, () => sack(103, 53, rnd(r * 13 + i * 5))); } }); });
  figure("sacks", { source: SOURCE, at: SACKS }, [12, NS, KG]); slam(t, TONS, BEANS + .1, "12 TONNES", 540, 365, 200, { col: MILK }); slam(t, B(33), BEANS + .1, "DE CAFÉ TORRÉFIÉ", 540, 492, 92); slam(t, B(33.5), BEANS + .1, "= 200 SACS DE 60 KG", 540, 590, 54, { col: MILK }); }
const SA = B(28.2), SB = B(29.4); // one huge sack falls through the frame and carries the cut
const bigSack = (t) => { const u = (t - SA) / (SB - SA); if (u > 0 && u < 1) at(W / 2, mix(-1500, H + 1500, u), 1, 1, () => sack(1900, 2500, .2)); };

// ---------- 5. a hundred customers: 92 cups filled again ----------
const CUT2 = BEANS + .42;
function beans(t) { const u = (t - BEANS) / .55; if (u <= 0 || u >= 1.25) return; const y = mix(-420, H + 420, u); c.fillStyle = ROAST; if (u < .99) c.fillRect(0, 0, W, Math.max(0, y - 150)); for (let r = 0; r < 5; r++) for (let i = 0; i < 9; i++) bean((i + (r % 2) * .5 - .1 + (rnd(i + r * 9) - .5) * .3) * 135, y - 290 + r * 92 + rnd(i * 5 + r) * 70 + (r === 4 ? 120 * rnd(i * 3) : 0), 92, rnd(i * 7 + r * 3) * 6 + t * (4 + 5 * rnd(i)), ["#6E3419", "#83441F", "#5A2813"][(i + r) % 3]); }
const TURN = [...Array(100).keys()], KEPT = 92, HERO = [4, 5];
function regulars(t) { flat(ROAST); const z = io((t - B(40)) / B(1.2)), s0 = .205, s = Math.exp(mix(Math.log(s0), Math.log(1.78), z)), j = jolt(t), hx = 90 + HERO[0] * 100, hy = 700 + HERO[1] * 96, spread = Math.pow(s / s0, 1.32);
  for (const n of TURN) { const i = n % 10, r = Math.floor(n / 10), T = mix(FILL0, FILL1 - .1, n / 91), q = n < KEPT ? back((t - T) / .16) : 0, own = i === HERO[0] && r === HERO[1], x = mix(hx, 540, z) + (i - HERO[0]) * 100 * spread + j[0], y = mix(hy, 1060, z) + (r - HERO[1]) * 96 * spread + j[1]; if (x < -500 || x > W + 500 || y < -500 || y > H + 500) continue;
    const p = n < KEPT ? 1 + .32 * Math.max(0, pulse(t, T, 12)) * (t > T ? 1 : 0) : 1; at(x, y, s * p, s * p, () => A(n < KEPT || t < FILL1 ? 1 : 1 - .5 * sm(t, FILL1, FILL1 + .2), () => { cupTop(n < KEPT || t < FILL1 ? "#F0A94F" : "#A98F6F", -.6, Math.max(0, q)); if (own && t > LUNE - .2) { const m = back((t - LUNE) / .4); if (m > 0) { disc(0, 0, 117, CREMA); disc(1, 2, 104, COFFEE); moon(-4, 2, 74 * m, MILK, -.5 - 1.2 * (1 - outC((t - LUNE) / .6))); } } })); }
  figure("regulars", { source: SOURCE, at: BACKS }, [92]);
  slam(t, BACKS, B(40.3), "92 %", 540, 372, 250, { col: MILK }); slam(t, B(39), B(40.3), "DES CLIENTS REVIENNENT", 540, 530, 92, { col: "#F0A94F" });
  slam(t, B(41.2), END + 1, "LUNE", 540, 500, 270, { col: MILK }); slam(t, B(41.2), END + 1, "TORRÉFACTION", 540, 335, 100, { col: "#F0A94F" }); slam(t, B(42), END + 1, "MERCI !", 540, 1500, 110, { col: MILK }); }

film(END, (t) => {
  if (t < UNDER) cup(t); else if (t < STREET) { many(t); if (t > STREET - .3) awning(t); } else if (t < mix(SA, SB, .5)) { street(t); if (t < STREET + .05) awning(t); } else if (t < CUT2) load(t); else regulars(t);
  bigSack(t); beans(t);
  const dark = (t > UNDER - .05 && t < STREET - .19) || t > BEANS + .2; source(t, dark);
});
// under what the phone lays at the top, above everything, all along
function source(t, dark) { const w = 270; box(60, 196, w, 46, 23, dark ? MILK : ROAST); txt(SOURCE, 60 + w / 2, 228, 29, { w: 600, al: "center", col: dark ? ROAST : MILK }); }
