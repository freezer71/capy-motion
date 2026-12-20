// A mechanism, from its state: the height of each pin is computed from the profile of the key, then drawn in both sections.
// Comment marche une serrure à goupilles ? One lock, drawn from the same numbers in both cuts: from the side, and from the front through the second pin.
// Lock units: the axis of the rotor is y = 0, heights h go up (y = -h), x runs from the front face (0) to the back (L).
look({ bg: "#F3F5F2", ink: "#151C33", ink2: "#59617A", hair: "#D5DAD9", accent: "#2B3C9E", cat: ["#257de0", "#f47230", "#00b894", "#6a4ce2"], font: '"Avenir Next", "Segoe UI", Helvetica, Arial, sans-serif', locale: "fr-FR" });
const STEEL = "#AEBACB", BRASS = "#F0D08A", NICKEL = "#D3DAE4", PIN = "#F47230", DRIVER = "#257DE0", WIRE = "#59617A", OK = "#0E9F6E", NO = "#CF2F4B", HOLE = "#3A4460", DEEP = "#B08A45";
const edge = (h) => tone(h, -.5);
const R = 115, RH = 265, CY = 75, L = 560, TOP = CY + RH, BOT = RH - CY, CAP = 22, X5 = [78, 178, 278, 378, 478], PW = 28, HW = 31, REST = -60, DL = 85, SLOT = [50, -90];
// the keys: a cut per pin, 0 (high) to 9 (deep), and the pins made for the right one: length = what is missing up to the edge of the rotor
const cutH = (n) => 32 - 8.5 * n, RIGHT = { cuts: [3, 6, 2, 7, 4], col: OK }, WRONG = { cuts: [5, 2, 6, 3, 4], col: NO }, LEN = RIGHT.cuts.map((n) => R - cutH(n)), TIPX = 540;
const prof = (k, s) => s > TIPX ? -1e3 : s < 0 ? 36 : Math.min(36, -70 + (TIPX - s) * 1.15, ...k.cuts.map((n, i) => cutH(n) + 1.1 * Math.max(0, Math.abs(s - X5[i]) - 12)));
const tipH = (dx) => Math.max(0, Math.abs(dx) - 7) * .85;                                  // the pointed end of a pin
// where the pins stand, for a key pulled out by d: each one rides on the key, or rests at the bottom of its hole
const tops = (k, d) => X5.map((x, i) => { let h = REST; for (let dx = -PW; dx <= PW; dx += 1) h = Math.max(h, prof(k, x + d + dx) - tipH(dx)); return h + LEN[i]; });

// ---------- the parts ----------
const plate = (x0, h1, x1, h0, r, f, s, w = 3) => { c.beginPath(); c.roundRect(x0, -h1, x1 - x0, h1 - h0, r); paint(f, s, w); };
const steel = () => { const g = c.createLinearGradient(0, -TOP, 0, BOT); [[0, -.12], [.2, .42], [.5, 0], [1, -.32]].forEach(([p, k]) => g.addColorStop(p, tone(STEEL, k))); return g; };
function keyPin(x, top, i, hot) { const h = top - LEN[i], y = tipH(PW); poly([[x - 7, -h], [x + 7, -h], [x + PW, -h - y], [x + PW, -top + 4], [x + PW - 5, -top], [x - PW + 5, -top], [x - PW, -top + 4], [x - PW, -h - y]]); paint(PIN, edge(PIN), 3); plate(x - 18, top - 10, x - 10, h + y + 6, 4, tone(PIN, .4)); if (hot) glowing(hot, () => plate(x - PW, top, x + PW, h + y, 4)); }
function driver(x, h, hot) { plate(x - PW, h + DL, x + PW, h, 5, DRIVER, edge(DRIVER)); plate(x - 18, h + DL - 10, x - 10, h + 10, 4, tone(DRIVER, .4)); if (hot) glowing(hot, () => plate(x - PW, h + DL, x + PW, h, 5)); }
const glowing = (k, f) => A(k, () => { f(); paint(null, "#B0102E", 10); });
function coil(x, h0, h1, w = 21, n = 6) { const p = (h1 - h0 - 6) / n, y = (j) => -(h0 + 3 + j * p); c.lineCap = "round"; for (const front of [0, 1]) for (let j = 0; j < n; j++) { c.beginPath(); if (front) { c.moveTo(x - w, y(j)); c.lineTo(x + w, y(j + .5)); } else { c.moveTo(x + w, y(j + .5)); c.lineTo(x - w, y(j + 1)); } c.strokeStyle = front ? "#C9D1DF" : "#7F8AA3"; c.lineWidth = 6; c.stroke(); } }
const well = (x) => poly([[x - HW, -R - 2], [x + HW, -R - 2], [x + HW, -REST - 22], [x + 8, -REST + 2], [x - 8, -REST + 2], [x - HW, -REST - 22]]);
// the key, from the side; (0) is its shoulder, which stops against the front face
function key(k) { const P = [[0, 84], [TIPX - 14, 84], [TIPX, 70]]; for (let s = TIPX; s >= 0; s -= 2) P.push([s, -prof(k, s)]); poly(P); paint(NICKEL, edge(NICKEL), 3); line([[6, 46], [TIPX - 30, 46]], tone(NICKEL, -.28), 9); line([[6, 43], [TIPX - 30, 43]], tone(NICKEL, .6), 3);
  plate(-60, 62, 2, -100, 6, NICKEL, edge(NICKEL)); c.beginPath(); c.roundRect(-330, -150, 290, 300, 110); c.moveTo(-246, 0); c.arc(-268, 0, 22, 0, TAU, true); paint(k.col, edge(k.col), 4); c.beginPath(); c.roundRect(-306, -126, 242, 252, 90); paint(null, tone(k.col, .35), 4); }

// ---------- the cut from the side ----------
function side(k, d, hot) { const T = tops(k, d);
  cam(1, 0); plate(0, TOP, L, -BOT, 8, STEEL, edge(STEEL), 5); plate(6, TOP - 6, L - 6, TOP - 14, 3, tone(STEEL, .45));
  for (const x of X5) { plate(x - HW, TOP - CAP, x + HW, R - 2, 0, HOLE); plate(x - HW, TOP, x + HW, TOP - CAP, 2, tone(STEEL, -.22), edge(STEEL)); }
  plate(0, R, L, -R, 0, BRASS, edge(BRASS), 4); plate(8, -R + 14, L - 8, -R + 8, 2, tone(BRASS, .5)); plate(0, SLOT[0], L, SLOT[1], 0, DEEP); for (const x of X5) { well(x); paint(tone(DEEP, -.3)); }
  for (const x of X5) plate(x - HW, R, x + HW, SLOT[0] - 2, 0, tone(DEEP, -.3));
  at(-d, 0, 1, 1, () => key(k));
  X5.forEach((x, i) => { const off = Math.abs(T[i] - R) > 1.5 ? hot : 0; coil(x, T[i] + DL, TOP - CAP); driver(x, T[i], T[i] < R ? off : 0); keyPin(x, T[i], i, T[i] > R ? off : 0); }); return T; }
// ---------- the cut from the front, through the second pin; a: the angle of the rotor ----------
function front(k, d, a, hot) { const x = X5[1], T = tops(k, d)[1], off = Math.abs(T - R) > 1.5 ? hot : 0, s = x + d, h = prof(k, s);
  disc(0, -CY, RH, STEEL, edge(STEEL), 5); c.beginPath(); c.arc(0, -CY, RH - 12, -2.5, -1.75); paint(null, tone(STEEL, .45), 8); plate(-HW, TOP - CAP, HW, R - 8, 0, HOLE); plate(-HW, TOP - 3, HW, TOP - CAP, 2, tone(STEEL, -.22), edge(STEEL));
  at(0, 0, 1, 1, () => { disc(0, 0, R, BRASS, edge(BRASS), 4); c.save(); c.beginPath(); c.arc(0, 0, R - 1, 0, TAU); c.clip(); well(0); paint(tone(DEEP, -.3)); c.restore(); ward(SLOT[0] + 20, SLOT[1], 17); paint(tone(DEEP, -.3));
    if (h > -84) { c.save(); c.beginPath(); c.rect(-40, -h, 80, 200); c.clip(); ward(50, -85, 13); paint(NICKEL, edge(NICKEL), 3); c.clip(); line([[-20, -h + 1], [20, -h + 1]], edge(NICKEL), 3); c.restore(); } if (T <= R + 1.5) keyPin(0, T, 1); }, a);
  coil(0, T + DL, TOP - CAP); driver(0, T, T < R ? off : 0); if (T > R + 1.5) keyPin(0, T, 1, off); }
const ward = (h1, h0, w) => poly([[-w, -h1], [w, -h1], [w, -12], [w - 9, -4], [w - 9, 22], [w, 30], [w, -h0], [-w, -h0], [-w, 52], [-w + 9, 44], [-w + 9, 18], [-w, 10]]); // the section of the key and of its slot: grooves on both sides
// the cam, at the back of the rotor, seen from the front (sn = 0) or from the side (sn = 1)
const A0 = Math.PI / 4, CAM = 250;
function cam(sn, a, x = 0) { const C = "#8C96B0"; if (sn) return plate(L - 2, 34, L + 34, -CAM * Math.sin(A0) - 22, 6, C, edge(C), 4); at(0, 0, 1, 1, () => { poly([[-10, -46], [CAM, -22], [CAM, 22], [-10, 46]]); paint(C, edge(C), 4); disc(CAM, 0, 22, C, edge(C), 4); disc(CAM, 0, 8, tone(C, .6)); }, A0 + a); }
function bolt(a) { const x = CAM * Math.cos(A0 + a), C = "#C7CEDA"; poly([[x - 66, 150], [x - 25, 150], [x - 25, 277], [x + 25, 277], [x + 25, 150], [x + 66, 150], [x + 66, 212], [x + 362, 212], [x + 362, 302], [x - 66, 302]]); paint(C, edge(C), 4); plate(x + 78, -222, x + 340, -230, 3, tone(C, .6)); }

// ---------- the lock closed, turned by q: 0 from the front, 90° from the side. An exact projection: depth × sin, width × cos ----------
function closed(q, k, d) { const S = Math.sin(q), C = Math.cos(q), e = (x, r, y = 0) => { c.beginPath(); c.ellipse(x, -y, Math.max(r * C, .01), r, 0, 0, TAU); };
  const G = "#8C96B0"; for (const p of [0, 1]) for (let s = L + 34; s >= L; s -= 3) { c.beginPath(); const ca = Math.cos(A0) * CAM * C; c.moveTo(s * S - 40 * C, 34); c.lineTo(s * S + 40 * C, -34); c.lineTo(s * S + ca + 16 * C, CAM * Math.sin(A0) + 6); c.lineTo(s * S + ca - 16 * C, CAM * Math.sin(A0) + 22); c.closePath(); paint(p ? G : null, p ? G : edge(G), p ? 1 : 8); }
  union([() => e(L * S, RH, CY), () => { c.beginPath(); c.rect(0, -TOP, L * S, TOP + BOT); }, () => e(0, RH, CY)], steel(), edge(STEEL), 3);
  c.save(); e(0, RH, CY); paint(tone(STEEL, .35), edge(STEEL), 4); e(0, RH - 22, CY); paint(null, tone(STEEL, -.12), 3); e(0, R); paint(BRASS, edge(BRASS), 4); at(0, 0, C, 1, () => { ward(SLOT[0], SLOT[1], 17); paint(HOLE); }); c.restore();
  if (TIPX - d < 0) for (const p of [1, 0]) at(-d * S + p * 13 * C, 0, S, 1, () => key(k)); } // two faces: the key has a thickness

// a whole drawing faded as one picture: with A(), every part turns transparent on its own and what is behind shows through
const FADE = document.createElement("canvas"); FADE.width = W; FADE.height = H; const FC = FADE.getContext("2d");
function group(a, f) { if (a <= .004) return; if (a >= .996) return f(); const out = c; FC.setTransform(1, 0, 0, 1, 0, 0); FC.clearRect(0, 0, W, H); FC.save(); FC.setTransform(out.getTransform()); c = FC; f(); FC.restore(); c = out; c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha *= a; c.drawImage(FADE, 0, 0); c.restore(); }

// ---------- signs and words ----------
const mark = (x, y, ok, k) => { if (k <= 0) return; at(x, y, back(k), back(k), () => { disc(0, 0, 21, ok ? OK : NO); const P = ok ? [[[-9, 1], [-3, 8], [10, -7]]] : [[[-7, -7], [7, 7]], [[7, -7], [-7, 7]]]; P.forEach((q) => { c.beginPath(); q.forEach((p, i) => c[i ? "lineTo" : "moveTo"](...p)); paint(null, "#fff", 5); }); }); };
const under = (s, x, y, k) => A(k, () => txt(s, x, y, 26, { col: THEME.ink2, al: "center" }));
const key3 = (t, K) => { for (let i = 1; i < K.length; i++) if (t < K[i][0]) { const u = io((t - K[i - 1][0]) / (K[i][0] - K[i - 1][0])); return K[i - 1][1].map((v, j) => mix(v, K[i][1][j], u)); } return K.at(-1)[1]; }; // a place [x, y, scale, …] held, then moved: [[second, [...]], …]

// ---------- the figure: how many keys. The scale changes when the last bar arrives: bars() cannot ----------
function ladder(t, a, b, t4, source) { const N = [3, 4, 5, 6], V = N.map((n) => 10 ** n); figure("bars", { source, at: a }, V);
  A(win(t, a, b), () => { note(source); const x = 600, w = 960, u = io((t - t4) / 1.5), top = Math.max(1e5, 1e6 * u); c.fillStyle = THEME.ink; c.fillRect(x - 2, 388, 2, mix(370, 500, sm(t, t4 - .3, t4 + .2)));
    N.forEach((n, i) => { const t0 = i < 3 ? a + .4 + i * .7 : t4, y = 410 + i * 130, g = i < 3 ? outC((t - t0) / .8) : 1, v = V[i], bw = (i < 3 ? v * g : v * u) / top * w; A(sm(t, t0 - .25, t0 + .15), () => { // once the last bar fills the frame, the scale follows it and the others shrink: lengths stay true at every frame
        for (let j = 0; j < n; j++) { const px = 140 + j * 22; plate(px, -y + 2, px + 15, -y - 22, 3, DRIVER); poly([[px, y + 26], [px + 15, y + 26], [px + 15, y + 52], [px + 10, y + 60], [px + 5, y + 60], [px, y + 52]]); paint(PIN); }
        txt(n + " goupilles", x - 34, y + 28, 36, { w: 600, al: "right" }); txt(Array(n).fill("10").join(" × "), x - 34, y + 62, 22, { col: THEME.ink2, al: "right" }); if (bw > .5) { c.beginPath(); c.roundRect(x, y, bw, 62, [0, Math.min(8, bw / 2), Math.min(8, bw / 2), 0]); paint(OK); } A(sm(t, t0 + (i < 3 ? .35 : 1.2), t0 + (i < 3 ? .75 : 1.6)), () => txt(num(v), x + bw + 22, y + 47, 44, { w: 700 })); }); }); }); }

// ---------- the film ----------
const VIEW = [[0, [1010, 640, .95]], [3.9, [1010, 640, .95]], [5.3, [690, 735, 1.06]], [10.9, [690, 735, 1.06]], [12, [470, 700, 1.05]], [24.4, [470, 700, 1.05]], [25.7, [-900, 660, 1.1]]];
const TURN = (t) => { const K = [[25.9, 0], [26.9, 1], [27.3, 1], [28.1, 0], [28.4, 0], [29.3, 1]]; return key3(t, K.map(([s, v]) => [s, [v]]))[0]; };
film(35, (t) => {
  const wrong = t > 14 && t < 20.9, K = wrong ? WRONG : RIGHT, d = t < 6 ? mix(600, 578, sm(t, 0, 3.9)) + 1300 * io((t - 3.9) / 1.5) : wrong ? 1100 * (1 - io((t - 14.9) / 2)) + 1100 * io((t - 19.8) / 1.1) : t < 20 ? 1900 : 1100 * (1 - io((t - 20.9) / 2));
  const [x, y, s] = key3(t, VIEW), q = mix(.98, 1.04, sm(t, 0, 3.9)) + (Math.PI / 2 - 1.04) * io((t - 3.9) / 1.3), open = io((t - 5) / 1.1), T = tops(K, d);
  const push = wrong ? Math.sin(cl((t - 17.9) / 1.5) * TAU * 1.5) ** 2 * sm(t, 17.9, 18.1) * (1 - sm(t, 19.2, 19.4)) : 0, turn = TURN(t), a = turn * Math.PI / 2 + push * .03, free = T.every((h) => Math.abs(h - R) < 1.5);
  // what blocks is outlined: first without a key, then with the wrong one
  const hot = .9 * (win(t, 12.7, 14.9, .4) + win(t, 17, 19.9, .3)) * (1 - .35 * push);
  // 1 to 4. the lock from the side
  if (t < 26) at(x, y, s, s, () => { if (open < 1) closed(q, K, d); if (open > 0) { c.save(); c.beginPath(); c.rect(-2000, -600, 2000 + (L + 60) * open, 1200); c.clip(); side(K, d, hot); c.restore(); if (open < 1) line([[(L + 60) * open, -TOP - 14], [(L + 60) * open, BOT + 14]], "#fff", 5); }
    const l = outC((t - 11.9) / .9); A(sm(t, 11.9, 12.1), () => { c.setLineDash(free ? [] : [16, 11]); c.beginPath(); c.moveTo(-22, -R); c.lineTo(mix(-22, L + 50, l), -R); paint(null, "#fff", 9); c.beginPath(); c.moveTo(-22, -R); c.lineTo(mix(-22, L + 50, l), -R); paint(null, free ? OK : THEME.ink, 5); c.setLineDash([]); });
    X5.forEach((px, i) => mark(px, -TOP - 36, Math.abs(T[i] - R) < 1.5, (cl((t - 12.8 - i * .08) / .35) * (1 - sm(t, 14.7, 15))) + cl((t - 17 - i * .1) / .35) * (1 - sm(t, 19.6, 19.9)) + cl((t - 23 - i * .1) / .35))); });
  // the same lock, cut across: a slice leaves the second pin and turns to face us
  const u = io((t - 13.2) / 1.3), z = io((t - 24.4) / 1.4), [fx, fy, fs] = [mix(mix(x + X5[1] * s, 1500, u), 1060, z) + 1400 * io((t - 29.4) / 1.1), mix(700, 640, z), mix(1.05, 1.1, z)];
  if (t > 13.2 && t < 30.6) group(sm(t, 13.2, 13.35), () => at(fx, fy, fs, fs, () => {
    group(sm(t, 25, 25.7), () => { plate(-330, 372, 372, -318, 10, "#E7EBE9", THEME.hair, 4); plate(398, 372, 580, -318, 10, "#E3D3BD", "#B59C7C", 4); plate(398, -206, 560, -308, 4, "#6E5B45"); bolt(a); cam(0, a); });
    at(0, 0, Math.max(u, .02), 1, () => { front(K, d, a, hot); c.setLineDash(free ? [] : [16, 11]); c.beginPath(); c.arc(0, 0, R, 0, TAU); paint(null, free ? OK : THEME.ink, 5); c.setLineDash([]); }); }));
  title(t, -1, 3.9, "Comment marche une\nserrure à goupilles ?");
  title(t, 5.4, 10.9, "À l’intérieur", ["Cinq piles de goupilles, chacune sous un ressort."]);
  const on = (px, h) => [690 + px * 1.06, 735 - h * 1.06], name = (i, px, h, tx, ty, n, sub, al) => label(t, 6.4 + i * .45, 10.9, ...on(px, h), tx, ty, n, sub, al);
  name(0, 538, 250, 1400, 440, "Stator", "fixé dans la porte"); name(1, 538, 82, 1400, 600, "Rotor", "tourne avec la clé"); name(2, 78, 250, 570, 470, "Ressort", "pousse vers le bas", "right"); name(3, 78, 90, 570, 630, "Contre-goupille", "ici, toutes pareilles", "right"); name(4, 78, -10, 570, 790, "Goupille", "chacune sa longueur", "right"); name(5, 578, -150, 1400, 880, "Came", "actionne le pêne");
  title(t, 11.2, 14.7, "Sans clé, tout est bloqué", ["Les contre-goupilles traversent la ligne de césure."]);
  label(t, 12.1, 13.5, 470 + 608 * 1.05, 700 - R * 1.05, 1230, 520, "Ligne de césure", "entre rotor et stator");
  title(t, 15, 19.8, "La mauvaise clé", ["Trop haut ou trop bas : il suffit d’une goupille pour bloquer."]);
  title(t, 21, 24.5, "La bonne clé", ["Chaque entaille amène sa goupille pile à la ligne."]);
  under("en coupe, vue de côté", 470 + L / 2 * 1.05, 955, win(t, 14.2, 24.5)); under("en coupe, vue de face", 1500, 955, win(t, 14.2, 24.5));
  title(t, 25, 29.5, "Le rotor tourne", ["La came tire le pêne :", "la porte peut s’ouvrir."]);
  A(win(t, 25.7, 29.5), () => { txt("Porte", 717, 330, 26, { col: THEME.ink2 }); txt("Cadre", 1598, 330, 26, { col: "#6E5B45", al: "center" }); });
  A(win(t, 2, 29.5), () => note("Schéma : pas à l’échelle"));
  title(t, 29.8, 36, "Une goupille de plus,\ndix fois plus de clés");
  ladder(t, 30, 36, 32.2, "Calcul : 10 hauteurs d’entaille par goupille (Schlage, LFIC Service Manual, 2023). Maximum théorique : certaines suites d’entailles sont exclues.");
});
