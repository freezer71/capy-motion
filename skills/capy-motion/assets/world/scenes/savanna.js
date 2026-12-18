// A scene: frame(t) returns the SVG of the instant t (a pure function of t), TOTAL is its length in seconds.
// decor.js gives W, H, F (Fauna), X (the species), rect, el, ridge, acacia, blades, many, halo, key…
const TOTAL = 6, GY = 900, RUN = 620, Z = X.zebra, zs = 1.05;
// ph is a distance divided by the stride, never a free-running clock: that is what keeps a planted foot still
const ground = (t) => RUN * t, zph = (t) => ground(t) / (F.strideOf(Z, "gallop") * zs);
function frame(t) {
  t = Math.min(t, TOTAL - 1e-4); F.draw.id = 0; const sc = ground(t);
  let o = `<defs>${grad("sky", [[0, "#F08A4B"], [0.7, "#FFD08A"]])}</defs>` + rect(0, 0, W, H, "url(#sky)") + el(1350, 420, 130, 130, "#FFF0BE") + kili(900, 720, 0.7, "#B9705E", "#93506A", "#FFF3DC") + ridge(700, 18, 260, 1, "#C9703C", sc * 0.1) + rect(0, 760, W, H - 760, "#D98B3E");
  o += many(5, 760, sc, 0.35, (x, i) => acacia(x, 790, 0.5 + rnd(i) * 0.2, { t, seed: i + 1 })) + many(26, 120, sc, 1, (x, i) => el(x, 880 + rnd(i) * 150, 40 + rnd(i, 2) * 50, 5, "#B96A2C", 'opacity=".5"'));
  const z = F.draw(Z, { x: 960, y: GY, s: zs, ph: zph(t), w: 1, gait: "gallop", blink: blink(t, 1), ear: 0.5, rim: "#FFE2A0" });
  return o + z.svg + many(16, 190, sc, 1.5, (x, i) => blades(x, 1100, 1.2, i % 2 ? "#7A3A22" : "#8E4A26", t, i));
}
Object.assign(window, { frame, TOTAL, ground });
