// A skeleton, not a film: someone, a thing, a plunge inside it. Replace the person, the place, the story, all the look. See explain-story.md.
look({ bg: "#DCE6D5", ink: "#26322B", accent: "#C4513A", font: "Georgia, serif" });
const WHO = { skin: "#B9805A", hair: "#2C2A33", top: "#8C9A5B", bottom: "#5B4B3F", boots: "#2F2A2A", seed: 2,
  back: () => shape([[-64, -40], [-70, -100], [0, -142], [62, -110], [40, -40]], "#2C2A33"),
  front: () => shape([[-62, -64], [-58, -112], [0, -142], [60, -116], [64, -84], [10, -104], [-40, -88]], "#2C2A33") };
tempo(90);
const TAKE = 3.2, IN = 5, OUT = 9; // the score: every time of the film hangs on these
sound(TAKE, "pop", { gain: .3 }); sound(IN, "whoosh", { d: .9, gain: .4 });
film(12, (t) => {
  const z = t < (IN + OUT) / 2 ? io((t - IN) / 1) : 1 - io((t - OUT) / 1);
  if (z > .98) { c.fillStyle = THEME.accent; c.fillRect(0, 0, W, H); for (let i = 0; i < 9; i++) disc(W / 2 + (i - 4) * 150, H * .42 + Math.sin(t * 2 + i) * 30, 34, tone(THEME.accent, .45)); tell(t, IN + 1, OUT, "Inside: what nobody sees.", { col: "#FFFFFF" }); return grain(.7); }
  camera(t, [[0, [W / 2, H / 2, 1]], [IN, [W / 2, H / 2, 1]], [IN + 1, [W / 2 + 150, H * .62, 30]], [OUT, [W / 2 + 150, H * .62, 30]], [OUT + 1, [W / 2, H / 2, 1]]], () => {
    c.fillStyle = THEME.bg; c.fillRect(-200, -200, W + 400, H + 400); c.fillStyle = tone(THEME.bg, -.2); c.fillRect(-200, H * .8, W + 400, H);
    const d = io(t / 2.6) * 300, P = play(t, { ...REST }, [[TAKE - .5, { nx: 96, ny: 30, lean: .12, ly: .5 }, .3], [TAKE + .3, { lean: 0, smile: 1, up: .6, ly: 0 }]]);
    if (t < 2.6) { P.feet = walk(d, 70); P.nx -= (P.feet.a.x - P.feet.b.x) * .5; }
    at(W / 2 - 320 + d, H * .8, 1.4, 1.4, () => person(WHO, P, t)); disc(W / 2 + 150, H * .62, 60, THEME.accent); });
  tell(t, -1, 2.8, "Someone wants something."); tell(t, OUT + 1, 99, "And now, they know why."); grain(.7);
});
