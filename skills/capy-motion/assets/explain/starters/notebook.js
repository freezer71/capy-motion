// A skeleton drawn by hand, to replace entirely: look, words, drawings. It only shows the calls at work. Method: references/explain-notebook.md
look({ bg: "#FBFAF4", ink: "#2B2B33", accent: "#3A7D5C", font: '"Bradley Hand", "Segoe Print", cursive' }); // yours comes from the subject
book({ paper: "dots", sleeve: ["#3A7D5C", null] });
const X = W / 2, Y = H * .56, S = NARROW ? 150 : 170;
// 1. the score: each step starts at a second, or after another step. Before 0: already on the page
const floor = ink(-1, [[X - 420, Y + S], [X, Y + S + 6], [X + 420, Y + S - 2]], { hand: false });
const name = write(-.4, "Replace me", X, H * .2, NARROW ? 110 : 130, { al: "center", d: 2 });
underline(name, word(name, "me"), { col: THEME.accent });
// 2. what is drawn inside a group comes alive once it is finished
const JUMP = 4.6, hop = (t) => ({ at: [X, Y + S], y: -120 * Math.max(0, Math.sin((t - JUMP) * 4.2)) * (t > JUMP && t < JUMP + .75), r: 0 });
const body = group(hop, () => { const r = sides([[X - S, Y - S], [X + S, Y - S], [X + S, Y + S], [X - S, Y + S]]); const a = ink(2.4, r, { closed: true, w: 7 }); wash(3.1, r, "#8CC2A0", { hand: false, d: .9 }); return a; });
sound(JUMP + .75, "thud", { gain: .5 });
const why = write(JUMP + 1, "It moves!", X, H * .86, 84, { al: "center", col: THEME.accent }); // then say what it shows
tune(120, "C4 G4 E5 G4", .2, 7);
// 3. the page, and where one looks: [second, [centre x, centre y, zoom]]
notebook(7.6, [[0, [X, H / 2, 1]], [4, [X, H / 2, 1]], [7, [X, H / 2, 1.06]]]);
