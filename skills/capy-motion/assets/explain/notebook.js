// Kit of the genre "notebook", after kit.js: a hand draws the explanation on a page, then what it drew comes alive.
// The score is written once, at the top of the film: each step (ink, write, hatch, wash, mark, ring, arrowTo…) has a start and a length. The hand and the soundtrack both come from it.
// A step starts at a second, or after another step: ink(1.2, …), ink(previous, …). step.a is its start, step.b its end.
window.FPS = 30; const CUES = window.CUES = [], STEPS = [];
const sound = (t, name, o = {}) => (CUES.push({ t: o.until != null ? o.until - (o.d ?? .5) : t, sound: name, ...o }), t);
const BOOK = { ink: null, pen: null, sleeve: null, skin: "#E9B894", hand: .82, speed: 1500, gap: .2, boil: .8, paper: "plain", grid: null, desk: null, page: null };
// book({ paper: "grid" | "lines" | "dots" | "plain", page: [x, y, w, h], desk, pen, skin, sleeve: [colour, stripes], hand: size, left: true, speed, boil }): the notebook and the hand of THIS film
const book = (o) => Object.assign(BOOK, o);

// ---------- handwriting: letters of one stroke or a few, in the order a hand writes them ----------
// x,y pairs: baseline 0, height of a small letter 10, of a capital 15.5. "!" is a corner. "/" lifts the pen. The first number is the width
const ABC = {};
`a 9.8|8,-8.4 5.4,-10 2.1,-8.2 .7,-4.3 2.1,-.5 4.7,-.4 7.2,-3.4 8.3,-9.4! 8,-3 8.6,-.4 10.2,-.7
b 9.4|1.9,-17.2 1.2,-9 1.1,-.6! 1.6,-5.8 4.2,-9.7 7.2,-8.9 8.4,-5 6.9,-.9 3.8,.2 1.3,-1.4
c 8.4|7.6,-8.2 5.4,-10 2.2,-8.6 .7,-4.7 2,-.8 4.8,.1 7.8,-1.7
d 10.2|8,-8.2 5.4,-9.9 2.1,-8.2 .7,-4.2 2.1,-.5 4.7,-.3 7.3,-3.4 8.6,-9.6 9,-17.2! 8.4,-6 8.6,-.7 10.2,-.6
e 8.8|1.1,-4.9 4.4,-5.3 7.3,-7 6.8,-9.5 4.4,-10.1 1.8,-8.2 .7,-4.4 2.1,-.7 4.9,.1 8,-1.9
f 6.8|7.4,-15.8 5.6,-17.2 3.8,-15.4 3.2,-9 2.9,.2/.6,-9.5 3.2,-9.9 6.3,-10.2
g 9.6|8,-8.4 5.4,-10 2.1,-8.2 .8,-4.6 2.1,-1 4.6,-.8 7.1,-3.4 8.2,-9.4! 8.2,-2 7.4,4 4.4,6.4 1.2,4.9
h 9.8|1.9,-17.2 1.2,-8 1.1,0! 1.6,-5.4 4.2,-9.6 6.8,-8.9 7.4,-5 7.4,-1.5 8.2,-.2 9.6,-.7
i 4|1.5,-9.8 1.2,-3 1.7,-.4 3.4,-.8/1.8,-14 2.1,-13.6
j 4.6|3,-9.8 3,0 2.1,5.2 -.8,6/3.2,-14 3.5,-13.6
k 8.4|1.9,-17.2 1.2,-8 1.1,0/7.2,-9.7 4.2,-6.8 1.4,-5! 4.2,-3.8 5.6,-1.2 8,-.3
l 4|2,-17.2 1.3,-6 1.6,-.8 3.5,-.7
m 14|1.3,-9.8 1.2,0! 1.8,-5.6 3.9,-9.7 5.9,-8.8 6.3,-5 6.3,0! 6.9,-5.6 9,-9.7 11.1,-8.8 11.6,-5 11.6,-1.6 12.4,-.2 13.8,-.7
n 9.8|1.3,-9.8 1.2,0! 1.7,-5.4 4.2,-9.7 6.8,-8.9 7.4,-5 7.4,-1.5 8.2,-.2 9.6,-.7
o 9.4|5.2,-10 2.1,-8.6 .7,-4.7 2,-.8 4.8,.1 7.5,-1.4 8.6,-5.2 7.4,-8.8 4.8,-10
p 9.6|1.4,-9.7 1.2,0 1,6.8! 1.3,-4 3.4,-9.1 6,-9.8 8.3,-7.6 8.2,-3.4 6,-.2 3.2,-.2 1.5,-2
q 9.8|8,-8.4 5.4,-10 2.1,-8.2 .7,-4.3 2.1,-.5 4.7,-.4 7.2,-3.4 8.3,-9.4! 8.1,0 8,6.8! 10,4.6
r 7|1.3,-9.8 1.2,0! 1.6,-5 3.7,-9 6.6,-9.5
s 7.8|6.8,-8.6 4.8,-10.1 2.2,-9.1 2,-6.9 4.4,-5.2 6.6,-3.2 6.1,-.8 3.8,.2 1,-1.2
t 7|3.6,-14.8 3,-6 3.3,-1 4.9,.1 6.6,-1/.7,-9.5 3.5,-9.9 6.5,-10.2
u 10|1.4,-9.8 1.1,-4.6 1.9,-.8 4.2,-.1 6.7,-2.8 7.7,-9.8! 7.5,-3 8.2,-.4 9.7,-.8
v 8.4|.9,-9.8! 4,0! 7.7,-10!
w 12|.9,-9.8! 3.3,0! 6,-7.8! 8.5,0! 11.3,-10!
x 8.4|1,-9.8! 7.4,0!/7.4,-9.9! .8,0!
y 8.6|1.2,-9.8 1.4,-4.6 3.4,-1.6 5.9,-3.4 7.4,-9.8! 7,0 5.2,5.4 1.6,6
z 8.4|1,-9.4! 7.1,-9.8! .9,-.2! 7.5,-.5!
œ 15|5.2,-10 2.1,-8.6 .7,-4.7 2,-.8 4.8,.1 7.3,-2 7.9,-5 10.8,-5.5 13.4,-7.2 12.9,-9.5 10.6,-10 8.3,-8 7.7,-4.4 9,-.7 11.6,.1 14.4,-1.9
A 11.4|.6,0! 5.8,-15.6! 10.6,0!/2.5,-5.2 8.8,-5.7
B 10|1.6,-15.2 1.3,0/.9,-14.8 5.4,-15.6 8,-12.8 6.4,-9 2,-8.2! 6.8,-8 9,-4.4 6.6,-.5 1.2,-.1
C 10.8|9.6,-13 6.8,-15.6 2.7,-13.2 .8,-7.6 2.6,-1.6 6.2,.1 10,-2.2
D 11.4|1.6,-15.2 1.3,0/.8,-15 6,-14.8 9.8,-11 10,-5.6 6.4,-.9 1,-.1
E 9.6|8.4,-15.4! 1.6,-15.2! 1.3,-.1! 8.8,-.3!/1.5,-8 7.2,-8.3
F 9|8.6,-15.4! 1.6,-15.2! 1.3,0!/1.5,-8 7,-8.3
G 11.6|9.6,-13 6.8,-15.6 2.7,-13.2 .8,-7.6 2.6,-1.6 6.2,0 9.4,-2.2 10,-6.8! 6.2,-6.7!
H 11.4|1.6,-15.4 1.3,0/10,-15.5 9.8,0/1.5,-7.8 9.8,-8.1
I 3.8|1.9,-15.4 1.7,0
J 7.6|5.9,-15.4 5.9,-4 4.6,-.5 2.2,0 .5,-2.4
K 10|1.6,-15.4 1.3,0/9,-15.4 5,-10 1.5,-7.4! 5.2,-5.4 9.4,0
L 8.4|1.7,-15.4! 1.3,-.1! 7.8,-.3!
M 13.6|1,0! 2,-15.4! 6.9,-4.4! 11.7,-15.5! 12.6,0!
N 11.8|1.3,0! 1.6,-15.4! 10,-.2! 10.3,-15.6!
O 12|6.4,-15.6 2.5,-13.4 .8,-7.6 2.4,-1.8 5.8,.1 9.6,-2 11.2,-7.8 9.6,-13.4 5.9,-15.6
P 9.2|1.6,-15.2 1.3,0/.9,-14.8 5.4,-15.6 8.3,-12.2 6.8,-8.2 1.6,-7
Q 12|6.4,-15.6 2.5,-13.4 .8,-7.6 2.4,-1.8 5.8,.1 9.6,-2 11.2,-7.8 9.6,-13.4 5.9,-15.6/7,-4! 11.6,1.2!
R 10|1.6,-15.2 1.3,0/.9,-14.8 5.4,-15.6 8.3,-12.2 6.8,-8.4 1.8,-7.6! 5.2,-6 9.2,0
S 9|8,-13.4 5.4,-15.6 2,-13.8 2,-10.2 5.2,-8 8,-5.4 7.2,-1.2 4,.1 .9,-1.8
T 10|.7,-15.1 9.6,-15.5/5.1,-15.2 4.9,0
U 11|1.5,-15.4 1.2,-5.4 2.8,-.8 5.4,0 8.2,-1.4 9.6,-6 9.8,-15.5
V 10.6|.8,-15.4! 5.1,0! 10,-15.6!
W 15.4|.8,-15.4! 4,0! 7.6,-11! 11,0! 14.8,-15.6!
X 10|1,-15.4! 9.2,0!/9.2,-15.5! .7,0!
Y 9.8|.8,-15.4! 4.9,-7.6!/9.3,-15.6! 4.9,-7.6! 4.6,0!
Z 10|1.2,-15.1! 9,-15.5! .9,-.2! 9.4,-.4!
0 9.8|5.4,-15.4 2.1,-13 .9,-7.6 2,-1.8 4.6,.1 7.6,-1.8 8.8,-7.8 7.8,-13 5,-15.4
1 6.4|1.2,-11.6! 4.4,-15.5! 4.2,0!
2 9|1.4,-12 3.2,-15.2 6.4,-15 7.4,-11.8 5.4,-7 1,-.3! 8.2,-.5!
3 8.8|1.4,-13.6 4.2,-15.5 7.1,-13.4 6.2,-9.4 3.4,-8.2! 7,-7.2 7.8,-3.4 5,.1 .9,-1.6
4 9.4|6,-15.4! .9,-4.8! 8.6,-5.2!/6.6,-9.4 6.3,0
5 9|7.6,-15.3! 2.3,-15! 1.8,-8.6! 5,-9.5 7.9,-6.8 7.4,-2 4.2,.1 .9,-1.5
6 9.2|6.8,-15.4 3.2,-11.4 1,-5.4 2.2,-.8 5,.1 7.8,-2 7.8,-6.4 5.2,-8.2 1.4,-5.4
7 8.8|1,-15! 8,-15.4! 3.4,0!/2.8,-7.6 7.4,-8
8 9.2|7.4,-13 4.8,-15.5 2,-13.4 2.8,-10 6,-7.6 8.2,-4 6.2,-.2 2.8,-.1 1,-3.4 3,-7.2 6.6,-9.8 7.5,-13
9 9.2|7.9,-11.6 5.8,-15.2 2.4,-14.4 1.2,-10.4 3.2,-7.4 6.4,-8.4 8,-12 7.6,-5 5.6,0
. 3.6|1.3,-.6 1.6,-.2
, 3.8|1.9,-.7 1.9,.6 1,2.6
; 3.8|1.9,-.7 1.9,.6 1,2.6/1.9,-8 2.1,-7.6
: 3.8|1.5,-.8 1.8,-.4/1.7,-8 1.9,-7.6
! 4.4|2.4,-15.6 1.9,-4.6/1.6,-.6 1.9,-.2
? 8.6|1.2,-12.2 3,-15.4 6.4,-15 7.4,-11.8 5,-8.6 4,-4.6/3.8,-.6 4.1,-.2
' 3|1.9,-16 1.3,-12.4
- 7|1.2,-5.8 5.6,-6
– 11|1.2,-5.8 9.6,-6
… 10.4|1.3,-.6 1.6,-.2/4.7,-.6 5,-.2/8.1,-.6 8.4,-.2
( 5.4|4.4,-17 1.6,-11 1.6,-3 4.4,3
) 5.4|1,-17 3.8,-11 3.8,-3 1,3
/ 7|6.2,-16.4! .8,1!
+ 10|5,-11.6 4.9,-2/.8,-6.7 9.2,-6.9
= 10|1,-8.6 9,-8.9/1,-4.6 9,-4.9
× 9|1.4,-10! 7.6,-3.2!/7.6,-10! 1.4,-3.2!
% 12.6|10.6,-15.6! 2,0!/3.8,-15.4 1.4,-13.8 1.4,-10.6 3.6,-9.4 5.6,-11 5.6,-13.8 3.6,-15.4/9.8,-6.2 7.6,-4.6 7.6,-1.4 9.6,-.1 11.6,-1.6 11.6,-4.6 9.6,-6.2
° 6|3.2,-16 1.2,-14.6 1.4,-12 3.4,-11.2 5,-12.8 4.6,-15.2 3,-16
€ 11|10,-13 7.4,-15.4 3.8,-13.2 2.4,-7.6 3.8,-1.8 7,0 10,-2/.4,-9 7.4,-9.4/.4,-5.8 6.6,-6.2
« 9.4|4.2,-9! 1.2,-5.4! 4.2,-1.8!/8.2,-9! 5.2,-5.4! 8.2,-1.8!
» 9.4|1.2,-9! 4.2,-5.4! 1.2,-1.8!/5.2,-9! 8.2,-5.4! 5.2,-1.8!
< 9|8,-11! 1.2,-6.4! 8,-1.8!
> 9|1.2,-11! 8,-6.4! 1.2,-1.8!
≈ 10|1,-8.2 3.2,-9.6 6.4,-7.8 9,-9.2/1,-4.2 3.2,-5.6 6.4,-3.8 9,-5.2
² 5.6|.8,-16 2.4,-17.6 4.2,-16 .8,-11.4! 4.8,-11.6!
³ 5.6|.8,-16.6 2.6,-17.6 4,-16 2.2,-14.6! 4.4,-13 2.6,-11.2 .6,-12`.split("\n").forEach((l) => { const [h, g] = [l.slice(0, l.indexOf("|")), l.slice(l.indexOf("|") + 1)]; ABC[h[0]] = { w: +h.slice(2), s: g.split(/\/(?=[-.\d])/).map((s) => s.split(" ").map((p) => { const [x, y] = p.replace("!", "").split(","); return [+x, +y, p.endsWith("!")]; })) }; });
ABC["’"] = ABC["'"]; const MARKS = { "\u0301": [[[-.8, -1], [1.6, -4]]], "\u0300": [[[-1.6, -4], [.8, -1]]], "\u0302": [[[-2.4, -1.2, 0], [0, -4.2, 1], [2.4, -1.2, 0]]], "\u0308": [[[-2, -2.6], [-1.7, -2.2]], [[1.8, -2.6], [2.1, -2.2]]], "\u0303": [[[-2.6, -1.6], [-1, -3.2], [1, -1.6], [2.6, -3.2]]], "\u0327": [[[.2, .2], [1.4, 2], [0, 3.8], [-1.6, 3.2]]] };
// a smooth line through points; a point [x, y, true] is a corner. Returned as points `step` pixels apart
function flow(P, step = 5, closed = false) { const R = []; if (closed) P = [...P, P[0]]; let a = 0; const n = P.length - 1, loop = closed && !P[0][2]; for (let i = 1; i <= n; i++) if (P[i][2] || i === n) { const S = P.slice(a, i + 1), m = S.length - 1, q = (k) => k < 0 ? (loop && a === 0 ? P[n - 1] : S[0]) : k > m ? (loop && i === n ? P[1] : S[m]) : S[k]; for (let k = 0; k < m; k++) { const p0 = q(k - 1), p1 = q(k), p2 = q(k + 1), p3 = q(k + 2), d = Math.hypot(p2[0] - p1[0], p2[1] - p1[1]), N = Math.max(1, Math.ceil(d / step)); for (let j = 0; j < N; j++) { const u = j / N, f = (z) => .5 * (2 * p1[z] + (p2[z] - p0[z]) * u + (2 * p0[z] - 5 * p1[z] + 4 * p2[z] - p3[z]) * u * u + (3 * p1[z] - p0[z] - 3 * p2[z] + p3[z]) * u ** 3); R.push([f(0), f(1)]); } } a = i; } R.push(P[n].slice(0, 2)); return R; }
// straight sides: every point is a corner
const sides = (P) => P.map((p) => [p[0], p[1], true]), rectangle = (x, y, w, h) => sides([[x, y], [x + w, y], [x + w, y + h], [x, y + h]]);
// the strokes of a line of handwriting; returns { strokes, width }
function letters(s, x, y, size, seed = 1) { const k = size / 24, S = []; let X = x, n = seed * 97; for (const ch of s.normalize("NFC")) { if (ch === " " || ch === "\u00A0" || ch === "\u202F") { X += (ch === " " ? 6.4 : 4) * k; continue; } const [base, ...acc] = ch in ABC ? [ch] : [...ch.normalize("NFD")], g = ABC[base]; if (!g) throw new Error(`write: no letter "${ch}" in the handwriting. Add it to ABC`); n++; const r = (rnd(n) - .5) * .05, z = k * (1 + (rnd(n + 500) - .5) * .06), dy = (rnd(n + 900) - .5) * .9 * k, put = (p, ox = 0, oy = 0) => { const u = (p[0] + ox) * z, v = (p[1] + oy) * z; return [X + u - v * (.07 + r), y + v + dy + u * r * .4, p[2]]; };
    g.s.forEach((st, i) => { if (acc.length && (base === "i" || base === "j") && i === 1 && acc[0] !== "\u0327") return; S.push(flow(st.map((p) => put(p)), Math.max(1.6, size / 26))); }); for (const a of acc) { if (!MARKS[a]) throw new Error(`write: no accent for "${ch}"`); const up = a === "\u0327" ? 0 : base === base.toLowerCase() ? -11.2 : -16.4, cx = base === "i" ? 1.8 : g.w * .48; MARKS[a].forEach((st) => S.push(flow(st.map((p) => put(p, cx, up)), Math.max(1.6, size / 26)))); } X += g.w * k * 1.03; } return { strokes: S, width: X - x }; }
const widthOf = (s, size) => letters(s, 0, 0, size).width;

// ---------- a line of ink: its pressure, its small wobbles, and the picture redrawn 8 times a second ----------
const wave = (n, s) => { const i = Math.floor(s), u = s - i, k = u * u * (3 - 2 * u); return mix(rnd(n + i * 13), rnd(n + i * 13 + 13), k) * 2 - 1; };
const BEAT = (t) => Math.floor(t * 8 + 1e-6) % 3;
function inked(P, w, seed, wob, boil, flat) { const V = []; let L = [0]; for (let i = 1; i < P.length; i++) L.push(L[i - 1] + Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1])); const all = L.at(-1); for (let v = 0; v < 3; v++) { const Q = P.map((p, i) => { const s = L[i]; return [p[0] + wave(seed, s / 70) * wob + wave(seed + 31 + v * 101, s / 38) * boil, p[1] + wave(seed + 57, s / 70) * wob + wave(seed + 77 + v * 101, s / 38) * boil]; }), W_ = P.map((_, i) => { const s = L[i]; return flat ? w : w * (.94 + .2 * wave(seed + 7, s / 46)) * (all < w * 5 ? 1.15 : Math.min(1, .55 + s / (w * 4)) * Math.min(1, .42 + (all - s) / (w * 5))); }); V.push([Q, W_]); } return { V, L, all }; }
function strokeInk(S, v, upto, col) { const [Q, Wd] = S.V[v]; c.strokeStyle = col; c.lineCap = c.lineJoin = "round"; const n = Q.length, full = upto >= S.all, B = full && (S.done ||= [])[v]; if (B) { for (const [w, p] of B) { c.lineWidth = w; c.stroke(p); } return; } const M = new Map(), G = (w) => { w = Math.max(.5, Math.round(w * 3) / 3); if (!M.has(w)) M.set(w, new Path2D()); return M.get(w); };
  for (let i = 1; i < n; i++) { if (S.L[i - 1] > upto) break; const a = Q[i - 1], b = Q[i], u = cl((upto - S.L[i - 1]) / Math.max(1e-6, S.L[i] - S.L[i - 1])), g = G((Wd[i] + Wd[i - 1]) / 2); g.moveTo(a[0], a[1]); g.lineTo(mix(a[0], b[0], u), mix(a[1], b[1], u)); } if (full) S.done[v] = [...M]; for (const [w, p] of M) { c.lineWidth = w; c.stroke(p); } }
// for what moves or changes shape once drawn, called while drawing the frame: a whole line of ink through points
const sketch = (t, P, { col = BOOK.ink || THEME.ink, w = 5, seed = 1, closed = false, wob = 1.2, boil = BOOK.boil } = {}) => strokeInk(inked(flow(P, 7, closed), w, seed, wob, boil), BEAT(t), 1e9, col);

// ---------- watercolour ----------
const trace = (P) => { c.beginPath(); P.forEach((p, i) => c[i ? "lineTo" : "moveTo"](p[0], p[1])); c.closePath(); };
// a region filled with water and pigment: uneven inside, darker where it dried, at the edge. P: points close together (flow), or corners
function aquarelle(P, col, { seed = 1, k = 1, edge = true } = {}) { const xs = P.map((p) => p[0]), ys = P.map((p) => p[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), w = x1 - x0, h = y1 - y0; c.save(); c.globalCompositeOperation = "multiply"; const a0 = c.globalAlpha; c.globalAlpha = a0 * .62 * k; trace(P); c.fillStyle = col; c.fill(); c.clip(); const n = Math.min(26, 5 + Math.round(w * h / 26000)), R = Math.max(40, Math.min(230, Math.sqrt(w * h) * .42));
  for (let i = 0; i < n; i++) { const x = x0 + rnd(seed * 31 + i) * w, y = y0 + rnd(seed * 37 + i + 50) * h, r = R * (.5 + rnd(seed * 41 + i) * .8), dark = i % 3; const g = c.createRadialGradient(x, y, 0, x, y, r), q = dark ? tone(col, -.06) : "rgb(255,255,255)"; c.globalCompositeOperation = dark ? "multiply" : "source-over"; g.addColorStop(0, q); g.addColorStop(.72, q.replace("rgb", "rgba").replace(")", ",.5)")); g.addColorStop(1, q.replace("rgb", "rgba").replace(")", ",0)")); c.globalAlpha = a0 * (dark ? .16 : .13) * k; c.fillStyle = g; c.fillRect(x - r, y - r, 2 * r, 2 * r); }
  if (edge) { c.globalCompositeOperation = "multiply"; trace(P); c.lineJoin = "round"; c.strokeStyle = col; for (const [wd, al] of [[16, .14], [6, .3]]) { c.lineWidth = wd; c.globalAlpha = a0 * al * k; c.stroke(); } } c.restore(); }
const loose = (P, seed, r = 5) => P.map((p, i) => [p[0] + wave(seed, i / 9) * r, p[1] + wave(seed + 19, i / 9) * r]);          // the colour never follows the line exactly

// ---------- the score ----------
let GROUP = null; // what is written inside group(by, f) moves with by(t) → { x, y, r, sx, sy, at: [centre x, y], a: opacity }
const group = (by, f) => { const old = GROUP; GROUP = by; try { return f(); } finally { GROUP = old; } };
function step(start, kind, strokes, o) { const last = strokes.length - 1, z0 = typeof start === "number" ? null : start.strokes.at(-1).at(-1), a = !z0 ? start : start.b + (o.gap ?? Math.max(BOOK.gap, Math.hypot(strokes[0][0][0] - z0[0], strokes[0][0][1] - z0[1]) / 1900)), T = [], SP = o.speed ?? BOOK.speed; let s = 0; strokes.forEach((P, i) => { const M = [0]; for (let j = 1; j < P.length; j++) M.push(M[j - 1] + Math.hypot(P[j][0] - P[j - 1][0], P[j][1] - P[j - 1][1])); T.push({ i, M, a: s, b: s += Math.max(M.at(-1), 5, o.least || 0) }); if (i < last) { const q = strokes[i + 1][0], e = P.at(-1); s += Math.max(6, Math.hypot(q[0] - e[0], q[1] - e[1]) * .8); } });
  const d = o.d ?? Math.max(.12, s / SP), xs = strokes.flat().map((p) => p[0]), ys = strokes.flat().map((p) => p[1]), me = { kind, a, b: a + d, strokes, T, all: s, tool: "pen", hand: true, seed: STEPS.length * 7 + 3, by: GROUP, col: BOOK.ink || THEME.ink, box: [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)], ...o }; delete me.d; STEPS.push(me); const noise = o.sound ?? { pen: "scratch", pencil: "pencil", marker: "marker", brush: "brush" }[me.tool]; if (noise && a + d > 0) { if (kind === "wash" || kind === "mark") sound(Math.max(0, a), noise, { d, gain: .5 }); else for (const q of T) { const t0 = a + q.a / s * d, dd = (q.b - q.a) / s * d; if (t0 >= 0) sound(t0, noise, { d: Math.max(.035, dd), gain: .5 * (.7 + .5 * rnd(me.seed + q.i)), pitch: .9 + .2 * rnd(me.seed + q.i * 3) }); } } return me; }
const many = (P) => typeof P[0][0] === "number" ? [P] : P;
// a drawing: one line of points, or several. Points are joined by a smooth line; [x, y, true] is a corner; sides([...]) makes them all corners
const ink = (start, P, { closed = false, w = 5, ...o } = {}) => step(start, "ink", many(P).map((q) => flow(q, 6, closed)), { w, ...o });
const write = (start, s, x, y, size = 64, o = {}) => { const wd = widthOf(s, size), X = x - (o.al === "center" ? wd / 2 : o.al === "right" ? wd : 0), g = letters(s, X, y, size, STEPS.length + 1); return step(start, "ink", g.strokes, { w: size * .075, text: s, wob: 0, boil: BOOK.boil * .4, speed: size * 18, size, line: [X, y, g.width], ...o }); };
// parallel lines that fill a region, as a pencil or a pen shades
const hatch = (start, P, { gap = 16, angle = -.8, w = 2.6, closed = true, ...o } = {}) => { const R = flow(P, 8, true), ca = Math.cos(angle), sa = Math.sin(angle), Q = R.map(([x, y]) => [x * ca + y * sa, -x * sa + y * ca]), v0 = Math.min(...Q.map((q) => q[1])), v1 = Math.max(...Q.map((q) => q[1])), S = []; let k = 0; for (let v = v0 + gap * .6; v < v1; v += gap) { const X = []; for (let i = 0; i < Q.length; i++) { const a = Q[i], b = Q[(i + 1) % Q.length]; if ((a[1] - v) * (b[1] - v) < 0 || (a[1] === v && b[1] !== v)) X.push(mix(a[0], b[0], (v - a[1]) / (b[1] - a[1]))); } X.sort((a, b) => a - b); for (let i = 0; i + 1 < X.length; i += 2) if (X[i + 1] - X[i] > 5) { let l = [[X[i] + 2, v], [X[i + 1] - 2, v]].map(([a, b]) => [a * ca - b * sa, a * sa + b * ca]); if (k++ % 2) l.reverse(); S.push(flow(l, 8)); } } return step(start, "ink", S, { w, wob: .8, least: 120, speed: BOOK.speed * .7, ...o }); };
// watercolour laid by a brush that sweeps the region. cover: true hides what is under it, as gouache does (z orders the steps). P may be a function of t when the region changes later. hand: false lets the colour spread alone
const wash = (start, P, col, { d, passes, closed = true, ...o } = {}) => { const f = typeof P === "function" ? P : null, R = flow(f ? f(0) : P, 9, true), xs = R.map((p) => p[0]), ys = R.map((p) => p[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), n = passes ?? Math.max(1, Math.round((y1 - y0) / 95)), h = (y1 - y0) / n, Z = []; for (let i = 0; i < n; i++) { const y = y0 + h * (i + .5), l = [[x0 + h * .2, y - h * .12], [(x0 + x1) / 2, y + h * .08], [x1 - h * .2, y + h * .12]]; Z.push(...(i % 2 ? l.reverse() : l)); } return step(start, "wash", [flow(Z, 10)], { d: d ?? Math.max(.4, ((x1 - x0) * n) / 2600), tool: "brush", col, region: f ? (t) => loose(flow(f(t), 9, true), 5, o.r ?? 4) : loose(R, STEPS.length, o.r ?? 4), band: h * 1.5, ...o }); };
// the highlighter: a wide see-through band under the ink
const mark = (start, P, { col = "#FFE04A", w = 46, ...o } = {}) => step(start, "mark", many(P).map((q) => flow(q, 10)), { tool: "marker", col, w, z: -1, speed: 1500, ...o });
const under = (q) => q.line || [q.box[0], q.box[3], q.box[2] - q.box[0]];
// where a word stands in a line already written: underline(q, word(q, "steel")), mark(q, over(word(q, "steel")))
const word = (q, s) => { const i = q.text.indexOf(s); if (i < 0) throw new Error(`word: "${s}" is not in "${q.text}"`); const x = q.line[0] + widthOf(q.text.slice(0, i), q.size); return [x, q.line[1], widthOf(s, q.size), q.size]; }, over = ([x, y, w, h = 60]) => [[x - h * .08, y - h * .2], [x + w + h * .08, y - h * .24]];
const underline = (start, q, { dy = 16, from = 0, to = 1, ...o } = {}) => { const [x, y, w] = Array.isArray(q) ? q : under(q), a = x + w * from, b = x + w * to; return ink(start, [[a, y + dy + 2], [mix(a, b, .4), y + dy - 3], [b, y + dy + 1]], { w: 6, ...o }); };
const ring = (start, x, y, rx, ry, o = {}) => ink(start, Array.from({ length: 15 }, (_, i) => { const a = -2.2 + i / 14 * (TAU + .5), k = 1 + i * .006; return [x + Math.cos(a) * rx * k, y + Math.sin(a) * ry * k]; }), { w: 6, ...o }); // a circle around what matters: it overshoots, as a hand does
const arrowTo = (start, P, { head = 26, ...o } = {}) => { const e = P.at(-1), R = flow(P, 6), q = R[Math.max(0, R.length - 6)], a = Math.atan2(e[1] - q[1], e[0] - q[0]), h = (s) => [e[0] - Math.cos(a + s) * head, e[1] - Math.sin(a + s) * head]; return ink(start, [P, [h(.5), [...e.slice(0, 2), true], h(-.5)]], { w: 5.5, ...o }); };
const strike = (start, q, o = {}) => { const [x, y, w] = Array.isArray(q) ? q : under(q), s = q.size || 60; return ink(start, [[x - 8, y - s * .12], [x + w * .5, y - s * .24], [x + w + 8, y - s * .34]], { w: 7, ...o }); }; // crossed out
const tick = (start, x, y, s = 40, o = {}) => ink(start, sides([[x - s * .5, y], [x - s * .12, y + s * .4], [x + s * .6, y - s * .55]]), { w: 8, ...o }), crossOut = (start, x, y, s = 36, o = {}) => ink(start, [sides([[x - s / 2, y - s / 2], [x + s / 2, y + s / 2]]), sides([[x + s / 2, y - s / 2], [x - s / 2, y + s / 2]])], { w: 8, ...o });

// ---------- drawing the steps ----------
const moved = (by, t, f) => { if (!by) return f(); const m = by(t); A(m.a ?? 1, () => { const [ox, oy] = m.at || [0, 0]; c.translate(ox + (m.x || 0), oy + (m.y || 0)); c.rotate(m.r || 0); c.scale(m.sx ?? 1, m.sy ?? 1); c.translate(-ox, -oy); f(); }); };
const carry = (by, t, p) => { if (!by) return p; const m = by(t), [ox, oy] = m.at || [0, 0], x = (p[0] - ox) * (m.sx ?? 1), y = (p[1] - oy) * (m.sy ?? 1), r = m.r || 0; return [ox + (m.x || 0) + x * Math.cos(r) - y * Math.sin(r), oy + (m.y || 0) + x * Math.sin(r) + y * Math.cos(r)]; };
const seen = ([x0, y0, x1, y1]) => { const M = c.getTransform(), X = [x0, x1].flatMap((x) => [y0, y1].map((y) => M.a * x + M.c * y + M.e)), Y = [x0, x1].flatMap((x) => [y0, y1].map((y) => M.b * x + M.d * y + M.f)); return Math.max(...X) > 0 && Math.min(...X) < W && Math.max(...Y) > 0 && Math.min(...Y) < H; };
const along = (T, P, s) => { const l = cl((s - T.a) / (T.b - T.a)) * T.M.at(-1); let j = 0; while (j < P.length - 2 && T.M[j + 1] < l) j++; return [j, cl((l - T.M[j]) / Math.max(1e-6, T.M[j + 1] - T.M[j]))]; }; // where a line has got to: a point of P, and how far to the next
const pace = (q, t) => { const u = cl((t - q.a) / (q.b - q.a)); return (q.strokes.length > 1 ? u : mix(u, u * u * (3 - 2 * u), .7)) * q.all; };
const WET = document.createElement("canvas"); WET.width = W; WET.height = H; const WC = WET.getContext("2d");
function drawStep(q, t) { if (t <= q.a || (q.until != null && t >= q.until)) return; const s = pace(q, t), k = q.until != null && q.fade !== 0 ? 1 - sm(t, q.until - (q.fade ?? .3), q.until) : 1; A(k * (q.alpha ?? 1), () => moved(q.by, t, () => {
  if (q.kind === "wash") { const R = typeof q.region === "function" ? q.region(t) : q.region; if (q.cover) { trace(R); paint(THEME.bg); } if (t >= q.b) return aquarelle(R, q.col, { seed: q.seed, k: q.k }); const out = c, m = c.getTransform(); c = WC; c.setTransform(1, 0, 0, 1, 0, 0); c.globalCompositeOperation = "source-over"; c.clearRect(0, 0, W, H); c.save(); c.setTransform(m); aquarelle(R, q.col, { seed: q.seed, k: q.k }); c.globalCompositeOperation = "destination-in"; const P = q.strokes[0], n = along(q.T[0], P, s)[0] + 2; c.beginPath(); P.slice(0, n).forEach((p, i) => c[i ? "lineTo" : "moveTo"](p[0] + wave(9, i / 3) * 9, p[1] + wave(29, i / 3) * 9)); c.lineCap = c.lineJoin = "round"; c.lineWidth = q.band * (1 + .25 * u3(t, q)); c.strokeStyle = "#000"; c.stroke(); c.restore(); c = out; c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.globalCompositeOperation = "multiply"; c.drawImage(WET, 0, 0); c.restore(); return; }
  if (q.kind === "mark") { c.globalCompositeOperation = "multiply"; c.globalAlpha *= .85; c.strokeStyle = q.col; c.lineCap = "butt"; c.lineJoin = "round"; c.lineWidth = q.w; q.strokes.forEach((P, i) => { const T = q.T[i]; if (s <= T.a) return; const n = along(T, P, s)[0] + 2; c.beginPath(); P.slice(0, n).forEach((p, j) => c[j ? "lineTo" : "moveTo"](p[0], p[1] + wave(q.seed, j / 12) * 2)); c.stroke(); }); return; }
  const I = q.inked ||= q.strokes.map((P, i) => inked(P, q.w, q.seed + i * 5, q.wob ?? 1.4, q.boil ?? BOOK.boil)); const col = q.tool === "pencil" ? tone(q.col, .28) : q.col; I.forEach((S, i) => { const T = q.T[i]; if (s > T.a) strokeInk(S, BEAT(t), s >= T.b - 1e-6 ? 1e9 : (s - T.a) / (T.b - T.a) * T.M.at(-1), col); });
  if (q.text && seen(q.box)) { const [x, , w] = q.line; c.font = `100px ${THEME.font}`; c.textAlign = "left"; c.letterSpacing = "0px"; const m = c.measureText(q.text), mw = m.actualBoundingBoxRight + m.actualBoundingBoxLeft, mh = m.actualBoundingBoxAscent + m.actualBoundingBoxDescent; c.translate(x, q.box[1]); c.scale(w / mw, (q.box[3] - q.box[1]) / mh); c.fillStyle = "rgba(0,0,0,0)"; c.fillText(q.text, m.actualBoundingBoxLeft, m.actualBoundingBoxAscent); } })); } // the last line paints nothing: it tells `check` which word stands where
const u3 = (t, q) => cl((t - q.a) / (q.b - q.a)) ** 3;

// ---------- the hand ----------
let HANDED = null; const OUT = .42;
// where the tip is at t: { x, y, up: 0 on the paper → 1 lifted, away: 0 → 1 out of the frame, tool, col }; null when the hand is not there
function tip(t) { if (!HANDED) { HANDED = STEPS.filter((q) => q.hand && q.b > 0).sort((a, b) => a.a - b.a); for (let i = 1; i < HANDED.length; i++) { const p = HANDED[i - 1], q = HANDED[i], g = q.a - p.b; if (g < -.001) throw new Error(`two steps at once for one hand: at ${q.a.toFixed(2)} s the hand is still busy until ${p.b.toFixed(2)} s. Start it later, or give hand: false`); { const e = carry(p.by, p.b, p.strokes.at(-1).at(-1)), d = carry(q.by, q.a, q.strokes[0][0]), m = Math.hypot(d[0] - e[0], d[1] - e[1]); q.far = m / g > 3600; if (q.far && g < .5) throw new Error(`at ${q.a.toFixed(2)} s the hand crosses ${Math.round(m)} px in ${g.toFixed(2)} s: leave it ${(m / 1900).toFixed(2)} s, or start the step after the other one: ink(previous, …)`); } if (p.tool !== q.tool && g < .85) throw new Error(`at ${q.a.toFixed(2)} s the hand takes another tool (${p.tool} → ${q.tool}): leave it 0.85 s, there are ${g.toFixed(2)}`); } }
  const spot = (q, t) => { const s = pace(q, t); for (let i = 0; i < q.T.length; i++) { const T = q.T[i], P = q.strokes[i]; if (s <= T.b) { if (s >= T.a || i === 0) { const [j, f] = along(T, P, s); return [...carry(q.by, t, [mix(P[j][0], P[j + 1][0], f), mix(P[j][1], P[j + 1][1], f)]), 0]; } const b = q.T[i - 1], e = q.strokes[i - 1].at(-1), u = (s - b.b) / (T.a - b.b), v = u * u * (3 - 2 * u); return [...carry(q.by, t, [mix(e[0], P[0][0], v), mix(e[1], P[0][1], v)]), .16 * Math.sin(Math.PI * u)]; } } return [...carry(q.by, t, q.strokes.at(-1).at(-1)), 0]; };
  let p = null, n = null; for (const q of HANDED) { if (t >= q.a && t <= q.b) { const [x, y, up] = spot(q, t); return { x, y, up, away: 0, tool: q.tool, col: q.pen || q.col }; } if (q.b < t) p = q; else if (q.a > t) { n = q; break; } }
  const g = p && n ? n.a - p.b : 99; if (p && n && p.tool === n.tool && g < 1.15 && !n.far) { const u = (t - p.b) / g, v = io(u), a = spot(p, p.b), b = spot(n, n.a); return { x: mix(a[0], b[0], v), y: mix(a[1], b[1], v), up: Math.sin(Math.PI * cl(u)) ** .7, away: 0, tool: n.tool, col: (u < .5 ? p : n).pen || (u < .5 ? p : n).col }; }
  const o = Math.min(OUT, g / 2); if (p && t < p.b + o) { const u = (t - p.b) / o, a = spot(p, p.b); return { x: a[0], y: a[1], up: sm(u, 0, .35), away: u * u * (1.6 - .6 * u), tool: p.tool, col: p.pen || p.col }; } if (n && t > n.a - o) { const u = (n.a - t) / o, b = spot(n, n.a); return { x: b[0], y: b[1], up: sm(u, 0, .35), away: u * u * (1.6 - .6 * u), tool: n.tool, col: n.pen || n.col }; } return null; }
// a finger, a forearm: a supple shape along a line, with its width at each point, round at its first end
function finger(P, w, cap = true) { const C = flow(P, 6), n = C.length - 1, L = [], R = [], at_ = (u) => { const f = u * (w.length - 1), j = Math.min(w.length - 2, Math.floor(f)); return mix(w[j], w[j + 1], sm(f - j, 0, 1)); }; for (let i = 0; i <= n; i++) { const a = C[Math.max(0, i - 2)], b = C[Math.min(n, i + 2)], m = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, N = [-(b[1] - a[1]) / m, (b[0] - a[0]) / m], h = at_(i / n); L.push([C[i][0] + N[0] * h, C[i][1] + N[1] * h]); R.unshift([C[i][0] - N[0] * h, C[i][1] - N[1] * h]); if (!i && cap) { const A0 = Math.atan2(N[1], N[0]); for (let j = 1; j < 9; j++) L.unshift([C[0][0] + Math.cos(A0 + Math.PI * j / 9) * h * 1.02, C[0][1] + Math.sin(A0 + Math.PI * j / 9) * h * 1.02]); } } return [...L, ...R]; }
function tool(name, col) { const metal = "#C9CED4", line_ = THEME.ink, P = (Q, f, w = 3) => { poly(Q); paint(f, line_, w); };
  if (name === "brush") { P([[-2, 0], [30, -13], [66, -13], [66, 13], [30, 13]], col, 0); path([[-3, 0], [26, -12], [64, -12], [64, 12], [30, 13]]); paint(tone(col, -.1), line_, 3); P([[62, -12], [112, -10], [112, 10], [62, 12]], metal); P([[112, -10], [250, -13], [430, -5], [430, 5], [250, 13], [112, 10]], BOOK.pen || THEME.accent); return; }
  if (name === "marker") { P([[0, -7], [10, -10], [26, -10], [26, 10], [4, 10]], col); P([[26, -14], [58, -19], [58, 19], [26, 14]], tone(THEME.ink, .1)); box(58, -20, 330, 40, 6, col, line_, 3); box(300, -20, 60, 40, 2, tone(col, -.18), line_, 3); return; }
  if (name === "pencil") { P([[0, 0], [14, -4], [14, 4]], col); P([[12, -4], [46, -13], [46, 13], [12, 4]], "#E9CFA4"); P([[46, -13], [400, -13], [400, 13], [46, 13]], BOOK.pen || THEME.accent); c.fillStyle = "rgba(255,255,255,.28)"; c.fillRect(48, -7, 350, 6); P([[400, -13], [424, -13], [424, 13], [400, 13]], metal); P([[424, -12], [446, -11], [446, 11], [424, 12]], "#E58C8A"); return; }
  P([[0, 0], [5, -2.6], [22, -4], [22, 4], [5, 2.6]], metal, 2.4); P([[22, -5], [54, -13], [54, 13], [22, 5]], tone(THEME.ink, .16)); box(54, -14, 350, 28, 5, BOOK.pen || THEME.accent, line_, 3); c.fillStyle = "rgba(255,255,255,.3)"; c.fillRect(60, -8, 336, 5); box(402, -11, 22, 22, 5, col, line_, 3); box(300, -22, 92, 9, 4, metal, line_, 2.4); }
// the whole hand, drawn around the tip at (0, 0), from a real hand that writes (measured on a CC0 photograph): the index has three straight parts and bends at its joints, the inside of the hand is in the shade, the thumb passes in front of the pen and presses it. (dx, dy): how far the fingers reach from where the wrist rests; up: lifted
const RX = 403, RY = 718, RS = .6, PENK = 1.42;
function drawHand(dx, dy, up, name, col) {
  const K = BOOK.skin, warm = (k, to) => "rgb(" + [1, 3, 5].map((i, j) => Math.round(mix(parseInt(K.slice(i, i + 2), 16), to[j], k))).join(",") + ")", L = warm(.84, [44, 20, 22]), D1 = warm(.2, [128, 36, 22]), D2 = warm(.52, [92, 26, 24]), HI = tone(K, .2), s = 3.2, LEAN0 = Math.atan2(-658, 637), LEAN = Math.atan2(-395 - dy * .8, 382 - dx * .8), turn = LEAN - LEAN0;
  const g = (P) => P.map(([X, Y]) => { const x = (X - RX) * RS, y = (Y - RY) * RS, d = Math.hypot(x, y), k = 1 - sm(d, 110, 430), a = turn * k; return [x * Math.cos(a) - y * Math.sin(a) - dx * (1 - k), x * Math.sin(a) + y * Math.cos(a) - dy * (1 - k)]; });
  const body = g([[497, 598], [470, 590], [455, 558], [464, 508], [488, 455], [508, 408], [538, 350], [572, 292], [612, 250], [690, 211], [780, 178], [862, 157], [935, 150], [1010, 160], [1080, 186], [1180, 240], [1290, 306], [1390, 362], [1500, 420], [1600, 480], [1560, 860], [1440, 822], [1330, 808], [1210, 792], [1090, 766], [990, 735], [920, 700], [850, 672], [740, 652], [620, 650], [540, 640]]);
  const hollow = g([[606, 452], [636, 418], [676, 392], [704, 372], [752, 326], [812, 290], [880, 262], [940, 246], [968, 268], [962, 322], [934, 374], [880, 424], [800, 452], [700, 462], [640, 468]]), web = g([[968, 262], [966, 322], [936, 376], [872, 428], [862, 392], [878, 336], [914, 284]]);
  const thumb = g([[503, 572], [512, 540], [544, 512], [598, 474], [652, 453], [722, 455], [800, 452], [870, 432], [940, 398], [1040, 420], [1120, 520], [1080, 640], [980, 700], [900, 690], [820, 662], [740, 652], [672, 660], [606, 669], [552, 662], [520, 644], [507, 612]]), thumbTop = g([[503, 572], [512, 540], [544, 512], [598, 474], [652, 453], [722, 455], [800, 452], [870, 432], [936, 396], [985, 372]]), thumbLow = g([[503, 572], [507, 612], [520, 644], [552, 662], [606, 669], [672, 660], [740, 652], [820, 662], [880, 684]]);
  const middle = g([[560, 600], [517, 640], [519, 688], [543, 724], [585, 738], [626, 722], [651, 690], [668, 640], [640, 600]]), ring = g([[700, 640], [722, 676], [760, 702], [820, 706], [872, 690], [900, 660]]);
  const arm = g([[1440, 600], [1560, 668], [2100, 985], [6400, 3500]]), ux = arm[1][0] - arm[0][0], uy = arm[1][1] - arm[0][1], uq = Math.atan2(uy, ux);
  const skin = (P) => { path(P); paint(K, L, s); };
  // the shadow on the paper: one shape
  { const q = 10 + up * 46; c.save(); c.translate(q, q * 1.3); c.globalCompositeOperation = "multiply"; c.fillStyle = tone(THEME.bg, -.2); c.beginPath(); const add = (P) => { const r = P.reduce((m, p, i) => { const n = P[(i + 1) % P.length]; return m + p[0] * n[1] - n[0] * p[1]; }, 0) > 0 ? P : [...P].reverse(); const n = r.length, q = (i) => r[(i + n) % n]; c.moveTo(...r[0]); if (n === 4) { r.forEach((p) => c.lineTo(...p)); return c.closePath(); } for (let i = 0; i < n; i++) { const a = q(i - 1), b = q(i), d = q(i + 1), e = q(i + 2); c.bezierCurveTo(b[0] + (d[0] - a[0]) / 6, b[1] + (d[1] - a[1]) / 6, d[0] - (e[0] - b[0]) / 6, d[1] - (e[1] - b[1]) / 6, d[0], d[1]); } c.closePath(); }; const no = [-Math.sin(uq), Math.cos(uq)], ex = [arm[0][0] + Math.cos(uq) * 7000, arm[0][1] + Math.sin(uq) * 7000]; [body, middle, ring, [[arm[0][0] + no[0] * 130, arm[0][1] + no[1] * 130], [arm[0][0] - no[0] * 130, arm[0][1] - no[1] * 130], [ex[0] - no[0] * 290, ex[1] - no[1] * 290], [ex[0] + no[0] * 290, ex[1] + no[1] * 290]]].forEach(add); c.fill(); c.restore(); }
  skin(ring); within(ring, () => { path(g([[690, 630], [910, 640], [890, 672], [800, 690], [720, 668]])); paint(D2); }); path(ring); paint(null, L, s);
  skin(middle); within(middle, () => { path(g([[500, 600], [690, 600], [662, 672], [600, 694], [512, 676]])); paint(D1); }); path(middle); paint(null, L, s);
  path(body); paint(K);
  within(body, () => { // the light comes from the top left
    path(g([[500, 600], [540, 556], [580, 500], [606, 452], [560, 470], [520, 530]])); paint(D1); path(g([[606, 452], [660, 420], [704, 372], [672, 330], [650, 292], [668, 372], [628, 420]])); paint(D1); path(g([[704, 372], [790, 300], [880, 258], [960, 236], [940, 214], [840, 232], [760, 268], [692, 330]])); paint(D1);
    A(.8, () => { path(g([[1640, 900], [1440, 840], [1210, 810], [990, 752], [850, 690], [760, 662], [880, 660], [1020, 700], [1200, 736], [1400, 752], [1640, 780]])); paint(D1); });
    A(.55, () => { path(g([[545, 352], [580, 300], [620, 264], [700, 228], [640, 280], [590, 350], [540, 420], [520, 420]])); paint(HI); path(g([[860, 172], [940, 164], [1040, 184], [1180, 256], [1300, 326], [1160, 280], [1020, 216], [930, 190]])); paint(HI); }); });
  path(body); paint(null, L, s);
  path(hollow); paint(D2); path(web); paint(D1); path(hollow); paint(null, L, s * .9); line(g([[914, 284], [878, 336], [862, 392], [872, 428]]), L, s * .7);
  line(g([[636, 276], [652, 296], [668, 330], [700, 372]]), L, s * .85); line(g([[548, 406], [574, 420], [600, 446]]), L, s * .85); line(g([[618, 262], [632, 268], [640, 280]]), L, s * .7); // the two joints of the index
  at(0, 0, PENK, PENK, () => tool(name, col), LEAN);
  path(thumb); paint(K); within(thumb, () => { A(.8, () => { path(g([[500, 600], [530, 655], [610, 690], [740, 672], [900, 710], [1000, 720], [960, 672], [820, 636], [720, 626], [620, 636], [552, 630]])); paint(D1); }); A(.5, () => { path(g([[560, 516], [610, 482], [660, 466], [730, 468], [800, 466], [720, 486], [640, 496], [590, 520]])); paint(HI); }); });
  line(thumbTop, L, s); line(thumbLow, L, s);
  { const n = g([[506, 574], [514, 550], [534, 534], [547, 540], [553, 572], [549, 610], [546, 636], [530, 642], [514, 626], [507, 604]]); path(n); paint(tone(K, .42), L, s * .75); A(.7, () => line(g([[518, 566], [526, 552], [534, 548]]), "#FFFFFF", 3)); }
  for (const q of [[[700, 500], [712, 520], [712, 546]], [[726, 498], [738, 522], [737, 552]], [[1010, 690], [1034, 664], [1046, 634]], [[1080, 716], [1110, 684], [1126, 646]], [[1200, 742], [1228, 712], [1240, 678]]]) A(.6, () => line(g(q), L, 2.2));
  // the sleeve and its cuff, along the arm
  const [sc, st] = BOOK.sleeve || [tone(THEME.accent, -.1), null], E = tone(sc, -.55); at(arm[0][0], arm[0][1], 1, 1, () => { const S = [[26, -134], [200, -150], [600, -170], [1600, -214], [7000, -300], [7000, 300], [1600, 218], [600, 174], [200, 152], [26, 136]]; path(S); paint(sc); within(S, () => { if (st) for (let i = 0; i < 104; i++) line([[70 + i * 66, -310], [88 + i * 66, 0], [70 + i * 66, 310]], st, 24); A(.28, () => { path([[20, 60], [300, 84], [900, 100], [7000, 170], [7000, 340], [20, 340]]); paint(tone(sc, -.6)); }); }); path(S); paint(null, E, s); const F = [[-22, -138], [44, -146], [52, 0], [44, 146], [-22, 138], [-12, 0]]; path(F); paint(st ? sc : tone(sc, .16), E, s); A(.5, () => line([[32, -138], [40, 0], [32, 138]], E, 2)); for (const [x, y, l] of [[120, -96, 90], [170, 66, 120], [320, -60, 80]]) A(.45, () => line([[x, y], [x + l * .5, y + 14], [x + l, y + 8]], E, 2.4)); }, uq);
}
// the wrist rests and follows later, the fingers do the small moves
function hand(t, v) { const p = tip(t); if (!p || p.away >= 1) return; let mx = 0, my = 0, n = 0; for (let k = -8; k <= 8; k++) { const q = tip(t + k * .05); if (!q || q.away > 0) continue; const w = 9 - Math.abs(k); mx += q.x * w; my += q.y * w; n += w; } let dx = n ? p.x - mx / n : 0, dy = n ? p.y - my / n : 0; const k = BOOK.hand, m = Math.hypot(dx, dy), far = 70 * k, f = m ? far * Math.tanh(m / far) / m : 0; dx *= f; dy *= f; const go = p.away * 1300 / v.z; c.save(); c.translate(p.x + go * .62, p.y - p.up * 16 + go); c.scale(k * (BOOK.left ? -1 : 1), k); drawHand(dx / k * (BOOK.left ? -1 : 1), dy / k, p.up, p.tool, p.col); c.restore(); }

// ---------- the page and the camera ----------
const GRAIN = (() => { const g = document.createElement("canvas"); g.width = g.height = 256; const x = g.getContext("2d"), D = x.createImageData(256, 256); for (let i = 0; i < 65536; i++) { const v = rnd(i) < .5 ? 0 : 255; D.data.set([v, v, v, 3 + rnd(i + 9e4) * 4], i * 4); } x.putImageData(D, 0, 0); return g; })();
function paper(v, bare) { const x0 = v.x - W / 2 / v.z - 40, y0 = v.y - H / 2 / v.z - 40, x1 = v.x + W / 2 / v.z + 40, y1 = v.y + H / 2 / v.z + 40, P = BOOK.page || [x0, y0, x1 - x0, y1 - y0]; if (BOOK.page && !bare) { c.fillStyle = BOOK.desk || tone(THEME.ink, .1); c.fillRect(x0, y0, x1 - x0, y1 - y0); c.save(); c.globalAlpha = .3; c.fillStyle = "#000"; c.beginPath(); c.roundRect(P[0] + 26, P[1] + 34, P[2], P[3], 26); c.fill(); c.restore(); box(P[0] + 12, P[1] + 14, P[2], P[3], 26, tone(THEME.bg, -.14)); }
  c.save(); c.beginPath(); c.roundRect(P[0], P[1], P[2], P[3], BOOK.page ? 22 : 0); c.clip(); c.fillStyle = THEME.bg; c.fillRect(x0, y0, x1 - x0, y1 - y0); c.fillStyle = c.createPattern(GRAIN, "repeat"); c.fillRect(Math.max(x0, P[0]), Math.max(y0, P[1]), x1 - x0, y1 - y0); const G = BOOK.paper, u = 60; if (G !== "plain") { c.strokeStyle = c.fillStyle = BOOK.grid || THEME.hair; c.lineWidth = 2; c.beginPath(); if (G === "dots") { for (let y = Math.ceil(y0 / u) * u; y < y1; y += u) for (let x = Math.ceil(x0 / u) * u; x < x1; x += u) { c.moveTo(x + 3, y); c.arc(x, y, 3, 0, TAU); } c.fill(); } else { for (let y = Math.ceil(y0 / u) * u; y < y1; y += u) c.moveTo(x0, y), c.lineTo(x1, y); if (G === "grid") for (let x = Math.ceil(x0 / u) * u; x < x1; x += u) c.moveTo(x, y0), c.lineTo(x, y1); c.stroke(); } } c.restore(); }
// notebook(seconds, [[second, [centre x, centre y, zoom]], …], { under, over }): the film. under(t, view) and over(t, view) draw what moves, below and above the steps; paper(view, true) inside a clip shows the bare page again
function notebook(seconds, views, { under: U, over: O } = {}) { if (!THEME.chosen) throw new Error("no look chosen: call look({ bg, ink, accent, font, … }) before notebook()"); film(seconds, (t) => { const [x, y, z] = keys(t, views), v = { x, y, z }; c.save(); c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-x, -y); paper(v); const Q = STEPS.map((q, i) => [q, (q.z ?? (q.kind === "wash" ? -1 : 0)) * 1e4 + i]).sort((a, b) => a[1] - b[1]); for (const [q, o] of Q) if (o < 0) drawStep(q, t); U && U(t, v); for (const [q, o] of Q) if (o >= 0) drawStep(q, t); O && O(t, v); hand(t, v); c.restore(); }); }
// a small tune for the page: tune(bpm, "C4 E4 . G4", from, to, { sound, gain }), one note a beat, "." is a rest
const tune = (bpm, line_, from, to, { sound: s = "kalimba", gain = .3 } = {}) => { const N = line_.trim().split(/\s+/), d = 60 / bpm; for (let i = 0; from + i * d < to; i++) for (const n of N[i % N.length].split("+")) { if (n === ".") continue; const m = n.match(/^([A-G])(#|b)?(\d)$/); if (!m) throw new Error(`tune: "${n}" is not a note (C4, F#3, Bb4)`); const f = 12 * (+m[3] + 1) + { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 }[m[1]] + (m[2] === "#" ? 1 : m[2] === "b" ? -1 : 0); sound(from + i * d, s, { pitch: 2 ** ((f - 60) / 12), gain: gain * (i % 4 ? .8 : 1), d: 1.4, echo: .7 }); } };
