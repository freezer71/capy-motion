// A skeleton with punch, to replace entirely: look, words, shots. It only shows the calls at work. Method: references/explain-punch.md
look({ bg: "#F2E9DC", ink: "#1C1C1C", accent: "#E4572E", font: '"Futura", "Century Gothic", sans-serif' }); // yours comes from the subject
tempo(120);
// 1. the score: every impact, once. beat(n) is the nth beat
const FALL = hit(beat(3), 40, "thud"), WORD = hit(beat(5), 16, "snap"), BIG = hit(beat(8), 60, "boom"); sound(0, "whoosh", { d: beat(1), until: BIG });
music([[beat(1), beat(7)], [beat(8), beat(11)]], { groove: "light" });
// 2. things with weight are simulated, not eased
const drop = thrown({ seconds: 6, from: 480, land: FALL, bounce: .55 });
film(6, (t) => {
  flat(t < BIG ? THEME.bg : THEME.accent);
  shot(t, [0, -200, mix(1, 1.5, sm(t, FALL, BIG)) + .12 * pulse(t, BIG)], () => { const h = drop(t), q = squash(drop, t); c.fillStyle = THEME.ink; c.fillRect(-4000, 0, 8000, 4000); at(0, -h - 150, 1 - q * .5, 1 + q, () => disc(0, 0, 150, t < BIG ? THEME.accent : THEME.bg)); burst(0, -10, (t - FALL) / .35, 330, THEME.ink, 14); });
  sticker(t, FALL, .5, "BAM", W * .74, H * .3, 90, { r: .12, col: THEME.ink, ink: THEME.bg, shade: THEME.accent });
  slam(t, WORD, BIG - .05, "REPLACE ME", W / 2, H * .86, 190, { col: THEME.bg }); slam(t, BIG, 9, "60", W / 2, H * .24, 300, { col: THEME.bg, cut: true });
});
