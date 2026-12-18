// A new species, made by an agent that had only this skill: Przewalski's horse (takhi) and its foal. Copied as species.js at the root of
// a journey folder, it is drawn by `world species`, measured by `world check`, and available in every scene as X.takhi, X.foal…
{
const horseHead = ({ q, c, G, H, hA, N, dark, spl, id }) => {
  // the brush mane: starts at the withers, highest in the middle, stops at the poll
  const low = Math.min(1, Math.max(0, q.neck) / 100), u0 = 0.04 + 0.3 * low, M = [], IN = [], n0 = 26;
  for (let i = 0; i <= n0; i++) { const u = u0 + i / n0 * (1.04 - u0), hgt = 0.62 * Math.min(1, 0.25 + i / 8) * (i > 22 ? 0.82 : 1) * (1 - low * 0.35 * Math.max(0, 1 - i / 9)); M.push(N(u + 0.012, -0.95 - hgt * (i % 2 ? 1.06 : 0.93))); }
  for (let i = n0; i >= 0; i -= 2) M.push(N(u0 + i / n0 * (1 - u0), -0.62));
  for (let i = 4; i < n0; i++) { const u = u0 + i / n0 * (1 - u0); IN.push([N(u, -0.9), N(u + 0.012, -1.18 - 0.1 * rnd(i, 3))]); }
  const mane = P(spl(M, true, 0.4), c.dark) + S(IN.map(([a, b]) => `M${n(a[0])} ${n(a[1])}L${n(b[0])} ${n(b[1])}`).join(""), 3, mix(c.coat, c.dark, 0.35), 'opacity=".8"');
  const ear = (f, a, inn) => G([-10, -28], a + q.ear * 15, `<g transform="scale(.88)">` + P("M-9 5C-15-10-12-32 1-45C12-32 14-12 9 5Z", f) + (inn ? P("M-3 1C-8-12-5-25 1-35C7-25 8-12 4 1Z", "#6B4636") : "") + P("M-5-31C-3-38-1-42 1-45C5-41 8-36 9-31C5-35 0-35-5-31Z", c.dark) + "</g>");
  const ja = q.jaw * 11, pale = c.pale, jawD = "M52 26C66 18 82 17 92 19C104 22 116 25 126 24C130 29 127 35 119 38C108 41 96 39 86 38C74 38 62 42 50 42Z", tip = F.rot([124, 27], [64, 26], ja);
  const jaw = (q.jaw > 0.05 ? P(`M84 17L128 22L${n(tip[0])} ${n(tip[1] + 2)}L84 28Z`, "#5C2730") : "") + G([64, 26], ja, `<g transform="translate(-64 -26)">${P(jawD, mix(c.coat, c.shadeTo, 0.14))}<clipPath id="${id}jw"><path d="${jawD}"/></clipPath><g clip-path="url(#${id}jw)">${P("M60 0H150V60H60Z", `url(#${id}mz)`)}</g></g>`);
  const base = "M-36 0C-38-24-18-39 8-37C38-35 70-27 96-22C120-19 137-11 140 5C141 16 135 24 124 25C111 26 98 22 87 19C82 28 74 36 62 43C44 54 8 60-14 47C-29 37-35 18-36 0Z";
  let s = ear(dark(c.coat), -58) + jaw + P(base, c.coat) + `<clipPath id="${id}hd"><path d="${base}"/></clipPath><g clip-path="url(#${id}hd)">`;
  s += P("M-40-50C0-46 60-38 104-24L98-8C64-22 20-28-30-24Z", mix(c.coat, c.dark, 0.3), 'opacity=".42"');   // browner bridge of the nose
  s += `<linearGradient id="${id}mz" gradientUnits="userSpaceOnUse" x1="66" y1="0" x2="108" y2="8"><stop offset="0" stop-color="${pale}" stop-opacity="0"/><stop offset="1" stop-color="${pale}"/></linearGradient>` + P("M60-50H160V60H60Z", `url(#${id}mz)`);   // mealy muzzle
  s += P("M-36 24C-4 42 42 34 84 18V70H-40Z", c.shadeTo, 'opacity=".16"') + (q.lit ? S("M-30-24C-18-39-10-38 8-37C38-35 70-27 96-22C120-19 137-11 140 5", 6, q.lit, 'opacity=".55"') : "") + "</g>";
  s += S("M50-2C62 12 58 32 40 42", 3, c.shadeTo, 'opacity=".2"') + S("M58-14C74-8 84-6 98-4", 2.6, c.shadeTo, 'opacity=".14"');   // cheek, facial crest
  s += S("M126 25C112 26 99 22 88 19", 2.6, "#4A2C26") + P("M118-5C125-10 133-5 132 3C126 6 119 2 118-5Z", "#3B2420") + P("M134-6C140 2 141 14 134 20C136 12 136 2 134-6Z", "#8A6A5A", 'opacity=".55"');
  s += `<ellipse cx="31" cy="-12" rx="14.5" ry="11" fill="${mix(c.coat, pale, 0.5)}" opacity=".75"/>` + F.eye(30, -12, 6.7, "#43261C", 10, q.blink) + ear(c.coat, -26, true);
  return { behind: mane, front: G(H, hA, s) };
};
// the dorsal stripe, drawn over the body (rim and light would cover it in `coat`): one line from the tail to the mane, wherever the neck is
const stripe = (back) => ({ B, N, q, c }) => { const low = Math.min(1, Math.max(0, q.neck) / 100), u0 = 0.1 + 0.3 * low, p = back.map(([x, y]) => B(x, y + 3)); for (const u of [0.1, 0.2, 0.28, 0.4, 0.5]) if (u > 0.25 ? low > 0.3 && u <= u0 - 0.08 : low <= 0.3) p.push(N(u, -1.0)); const L = spl(p, false); return (q.lit ? S(spl(p.map(([x, y]) => [x, y + 5]), false), 5, q.lit, 'opacity=".35"') : "") + S(L, 5.5, c.dark); };
const takhi = {
  run: "horse", legL: 226, foot: "hoof", hip: [-106, -232], sho: [90, -206], rimNeck: false, shadeH: 30, rimW: 11,
  c: { coat: "#CF9A5C", dark: "#3A2320", belly: "#F3DFB9", pale: "#F6E8CF", hoof: "#3B302E", tuft: "#33201F", shadeTo: "#5A2E22", under: "#8A5A34" },
  hind: { L: [100, 102, 78], w: [[64, 54], [40, 37], [18, 17], [13, 11], [9, 9], [12, 12]], foot: -22, tilt: -6, sole: 13, fw: 16, low: "#5B3A2C" },
  fore: { L: [78, 86, 62], w: [[44, 44], [30, 28], [16, 16], [13, 12], [9, 9], [12, 12]], foot: 2, tilt: 0, sole: 13, fw: 16, low: "#5B3A2C" },
  top: [[-170, -250], [-153, -284], [-106, -303], [-42, -293], [20, -292], [62, -300]],
  bottom: [[150, -226], [136, -176], [90, -140], [10, -126], [-52, -138], [-92, -168], [-166, -196]],
  belly: [[-120, -164], [-60, -168], [20, -160], [60, -146], [84, -120], [60, -90], [-130, -90]],
  neck: { at: [94, -250], a: -43, L: 128, w: [62, 40], us: [0.28, 0.52, 0.78, 1], curve: -8 }, headA: 84, muzzle: [128, 30],
  tail: { at: [-166, -262], a: 108, L: 92, w: [11, 9], tuft: 66, curl: -14, fly: 160 },
  coat: ({ B, c }) => {
    const hair = [[], []]; for (let i = 0; i < 60; i++) { const x = -155 + rnd(i, 21) * 290, y = -278 + rnd(i, 22) * 120, l = 8 + rnd(i, 23) * 9, a = B(x, y), b = B(x - l, y + l * 0.5); hair[i % 2].push(`M${n(a[0])} ${n(a[1])}L${n(b[0])} ${n(b[1])}`); }
    return P(spl([B(-175, -262), B(-150, -300), B(-100, -318), B(-40, -306), B(20, -302), B(70, -306), B(58, -288), B(20, -264), B(-50, -264), B(-110, -270), B(-150, -250)]), mix(c.coat, c.dark, 0.35), 'opacity=".3"')
      + S(hair[0].join(""), 2, mix(c.coat, c.pale, 0.6), 'opacity=".45"') + S(hair[1].join(""), 2, mix(c.coat, c.dark, 0.5), 'opacity=".28"');
  },
  legCoat: (r, f, i, hind) => { let d = ""; for (let k = 0; k < 5; k++) { const u = (hind ? 2.05 : 1.75) + k * 0.2; d += spl([r.at(u + 0.07, -1.3), r.at(u, -0.2), r.at(u + 0.06, 0.8)], false); } return S(d, 4.2, f("#5B3A2C"), 'opacity=".6"'); },
  overBody: stripe([[-172, -252], [-153, -284], [-106, -303], [-42, -293], [20, -292], [62, -300]]),
  head: horseHead,
};
// every animal of a herd has its own shade
const coatOf = (coat, dark = "#3A2320") => ({ ...takhi, c: { ...takhi.c, coat, dark } }), mare = coatOf("#C98F52"), stud = coatOf("#B98450", "#2E1C1B");
// the foal is not a small adult: long legs, short body, paler coat
const foal = { ...takhi, c: { ...takhi.c, coat: "#DDB27A", dark: "#5A3B2C", tuft: "#6A4632", belly: "#F8EACB" }, legL: 236, hip: [-84, -240], sho: [70, -222],
  hind: { ...takhi.hind, w: [[50, 42], [32, 30], [17, 16], [13, 12], [9, 9], [12, 12]], low: "#A67C55" }, fore: { ...takhi.fore, w: [[34, 34], [25, 23], [16, 16], [13, 12], [9, 9], [12, 12]], low: "#A67C55" },
  top: [[-134, -254], [-120, -282], [-84, -298], [-34, -290], [14, -286], [48, -296]], bottom: [[116, -236], [104, -194], [70, -172], [8, -166], [-42, -174], [-74, -190], [-130, -206]], belly: [[-96, -188], [-40, -196], [20, -188], [50, -176], [74, -150], [50, -120], [-110, -120]],
  neck: { at: [72, -256], a: -50, L: 104, w: [48, 34], curve: -6 }, tail: { ...takhi.tail, at: [-131, -262], L: 60, tuft: 40, w: [9, 8] },
  coat: () => "", overBody: stripe([[-132, -260], [-120, -282], [-84, -298], [-34, -290], [14, -286], [48, -296]]) };
Object.assign(Fauna.species, { takhi, mare, stud, foal });
}
