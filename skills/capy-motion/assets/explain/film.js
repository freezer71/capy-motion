// Starter film: what the Earth is made of, then its water and its people in figures. Replace it with yours; the kit stays.
// Radii in km (PREM). The picture: centre of the Earth at (EX, EY), one km = K pixels.
look({ bg: "#F3F5F2", ink: "#151C33", ink2: "#59617A", hair: "#D5DAD9", accent: "#2B3C9E", cat: ["#257de0", "#f47230", "#00b894", "#6a4ce2"], font: '"Avenir Next", "Segoe UI", Helvetica, Arial, sans-serif' });
const EX = TALL ? W / 2 : 1180, EY = TALL ? H * .53 : 560, G = TALL ? Math.min(.825, H / 2200) : 1, TILT = TALL ? 1.4 : 0, K = 400 / 6371, // in a tall frame: smaller, the opening turned towards the names below
   LAYERS = [
  { name: "Inner core", sub: "solid iron", r: 1221, f: "#FFD166", s: "#C98500" }, { name: "Outer core", sub: "liquid iron", r: 3480, f: "#F58A3C", s: "#B9540F" },
  { name: "Mantle", sub: "hot rock, slowly flowing", r: 6336, f: "#E2665A", s: "#A93335" }, { name: "Crust", sub: "thinner than this line", r: 6371, f: "#7A5A48", s: "#4F382B" }];
const IN = [-1.6, .8, 2.4, 4.6], GRAINS = LAYERS.map((l) => tiles([-l.r * K, -l.r * K, l.r * K, l.r * K], 34, [0, 0]));
const LAND = [[[-250, -250], [-150, -330], [-60, -300], [-90, -210], [-40, -150], [-130, -60], [-190, -120], [-290, -140]], [[-120, 0], [-40, -20], [20, 60], [-20, 160], [-60, 280], [-110, 180], [-150, 80]], [[90, -290], [200, -300], [300, -200], [340, -80], [250, -60], [200, -140], [120, -130], [70, -210]], [[80, -90], [180, -90], [230, 10], [170, 130], [130, 190], [90, 90], [40, 0]]];
function rock(i) { const l = LAYERS[i], r = l.r * K; disc(0, 0, r, l.f, l.s, 5); c.save(); c.beginPath(); c.arc(0, 0, r, 0, TAU); c.clip(); if (i === 2) for (let k = 0; k < 10; k++) { const a = k / 10 * TAU; line([0, 1, 2, 3].map((j) => { const q = a + j * .16, d = mix(250, 385, j / 3); return [d * Math.cos(q), d * Math.sin(q)]; }), "#F08C7E", 7); } if (i === 1) for (let k = 0; k < 7; k++) oval(150 * Math.cos(k * .9), 150 * Math.sin(k * .9), 26, 11, "#FFB067", null, 0, k * .9 + 1.57); if (i === 0) oval(-22, -24, 24, 14, "#FFF0C2", null, 0, -.7); c.restore(); }
const cut = () => { c.beginPath(); c.moveTo(0, 0); c.arc(0, 0, 420, -1.25 + TILT, .55 + TILT); c.closePath(); }; // the opening through which the inside is seen
film(25, (t) => {
  // 1. the layers build up from the centre, then the surface closes on them, but for an opening
  A(1 - sm(t, 10, 10.6), () => at(EX, EY, G, G, () => { for (let i = 2; i >= 0; i--) build(GRAINS[i], cl((t - IN[i]) / 1.6), () => rock(i), { lines: LAYERS[i].s });
    const u = sm(t, IN[3], IN[3] + 1.3); if (u > 0) { c.save(); c.beginPath(); c.rect(-450, -450, 900, 900); c.moveTo(0, 0); c.lineTo(420 * Math.cos(-1.25 + TILT), 420 * Math.sin(-1.25 + TILT)); c.arc(0, 0, 420, -1.25 + TILT, .55 + TILT); c.closePath(); c.clip("evenodd"); c.beginPath(); c.rect(-450, 450 - 900 * u, 900, 900 * u); c.clip(); disc(0, 0, 400, "#4A9BE0", "#2763A0", 6); c.beginPath(); c.arc(0, 0, 400, 0, TAU); c.clip(); for (const P of LAND) shape(P, "#53B36B", "#2F7C46", 5); c.restore(); } }));
  title(t, -1, 9.9, "What is the Earth\nmade of?", ["Four layers, one inside the other."]);
  const name = (i, a, ang, d, tx, ty) => label(t, a, 9.9, EX + d * G * Math.cos(ang + TILT), EY + d * G * Math.sin(ang + TILT), tx, ty, LAYERS[i].name, LAYERS[i].sub);
  const P = TALL ? [[740, EY + 510 * G], [620, EY + 690 * G], [270, EY + 690 * G], [110, EY + 510 * G]] : [[1480, 120], [1530, 290], [1600, 470], [1600, 680]];
  name(3, 6.4, -1.15, 399, ...P[0]); name(2, 6.8, -.75, 310, ...P[1]); name(1, 7.2, -.2, 150, ...P[2]); name(0, 7.6, .2, 40, ...P[3]);
  // 2. the parts of a whole
  title(t, 10.4, 15.4, "All the water\non Earth", ["One dot: 1% of it."]);
  shares(t, { at: 10.6, out: 15.4, digits: 1, parts: [{ name: "salt water", value: 97.5 }, { name: "fresh water", value: 2.5, color: THEME.cat[2] }], x: TALL ? undefined : 760, source: "Source: USGS, Where is Earth's water?" });
  // 3. sizes compared
  title(t, 15.6, 19.8, "Where the fresh water is");
  bars(t, { at: 15.8, out: 19.8, digits: 1, unit: "%", rows: [{ name: "Ice", value: 68.7, color: THEME.cat[2] }, { name: "Underground", value: 30.1, color: THEME.cat[2] }, { name: "Everything else", value: 1.2, color: THEME.cat[2] }], source: "Source: USGS, Where is Earth's water?" });
  // 4. through time
  title(t, 20, 26, "The people who share it", ["Billions."]);
  curve(t, { at: 20.1, out: 26, digits: 1, dur: 2.8, points: [[1950, 2.5], [1960, 3.0], [1970, 3.7], [1980, 4.4], [1990, 5.3], [2000, 6.2], [2010, 7.0], [2020, 7.9]], ymax: 8, yticks: [0, 2, 4, 6, 8], xticks: [1950, 1970, 1990, 2010], source: "Source: Our World in Data, Population. Rounded." });
});
