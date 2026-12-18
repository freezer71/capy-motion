// The library: bodies, hair, accessories, clothes, patterns, tempers, styles. A character is a choice, never coordinates.
//   Bricks.character({ style, body, temper, hair, extras, top, bottom, pattern, colors })
// Adding a brick: write it here (or Bricks.add(kind, name, value) in the project), then run `capy character sheet` and `check`.
(function (root) {
  const { clamp } = VR;
  // ---- colors: 4 to 7 are given, the rest is derived
  const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)), str = (c) => "#" + c.map((v) => Math.round(clamp(v, 0, 255)).toString(16).padStart(2, "0")).join("");
  const mix = (a, b, u) => { const p = hex(a), q = hex(b); return str(p.map((v, i) => v + (q[i] - v) * u)); }, lum = (h) => { const [r, g, b] = hex(h); return (0.3 * r + 0.59 * g + 0.11 * b) / 255; };

  // ---- styles: how things are drawn, whoever the character is. Values measured on a reference go in a new entry.
  const STYLES = {
    "flat-tubes": { limb: 1, bend: 0.62, round: 0.67, jaw: 1, eye: 1, eyeWhite: false, nose: false, brow: 1, neck: 1, hairShadow: true, shade: "#5A0F3C", shadeBy: 0.26, patternBy: 0.2 }, // flat explainer: constant-width limbs, dot eyes, no outline
    "slim-minimal": { limb: 0.6, bend: 0.3, round: 0.3, jaw: 0.86, eye: 0.6, eyeWhite: false, nose: true, brow: 0.6, neck: 0.72, hairShadow: false, shade: "#1C2A4A", shadeBy: 0.16, patternBy: 0.12 }, // product illustration: thin limbs, small features
    "round-toy": { limb: 1.22, bend: 0.66, round: 1, jaw: 1.06, eye: 1.05, eyeWhite: true, nose: false, brow: 0.9, neck: 1, hairShadow: true, shade: "#3A1466", shadeBy: 0.22, patternBy: 0.22 }, // soft and chubby, eyes with a white
  };
  const BODIES = {
    adult: { leg: 278, hip: 300, hipGap: 33, shoulder: 60, shoulderY: 508, arm: 102, forearm: 96, limb: 45, head: 66, belly: 0 },
    slim: { leg: 296, hip: 318, hipGap: 27, shoulder: 52, shoulderY: 528, arm: 106, forearm: 100, limb: 38, head: 62, belly: 0 },
    stout: { leg: 232, hip: 256, hipGap: 42, shoulder: 78, shoulderY: 470, arm: 98, forearm: 92, limb: 52, head: 69, belly: 24 },
    child: { leg: 210, hip: 232, hipGap: 29, shoulder: 52, shoulderY: 408, arm: 82, forearm: 78, limb: 42, head: 70, belly: 0 },
  };
  const TEMPERS = { // how the character moves: the same action never looks the same
    calm: { swing: 0.9, bounce: 0.9, stride: 166, lean: 3, pace: 1, posture: 0, gaze: 0 }, energetic: { swing: 1.2, bounce: 1.1, stride: 184, lean: 5, pace: 0.94, posture: 2, gaze: 0 },
    shy: { swing: 0.55, bounce: 0.7, stride: 128, lean: 2, pace: 1.06, posture: 5, gaze: 5 }, tired: { swing: 0.6, bounce: 1.15, stride: 132, lean: 9, pace: 1.3, posture: 8, gaze: 7 },
    confident: { swing: 1.1, bounce: 0.95, stride: 186, lean: -1, pace: 1.08, posture: -3, gaze: -2 },
  };
  const capOf = (u, low, r) => u.hull([[0, -8 * u.k, u.R + 10 * u.k], [-u.R + 8 * u.k, low * u.k, r * u.k], [u.R - 8 * u.k, low * u.k, r * u.k]]);
  const tufts = (u, list, c) => list.map(([p, y, r]) => (u.hv(p) > -0.1 ? u.disc(u.hx(p, u.R * 0.97), y * u.k, r * u.k, c) : "")).join("");
  const HAIR = { // back = behind the face, cap = opened by the engine for the face, front = on top
    bob: (u) => ({ back: u.path(capOf(u, 36, 24), u.C.hair), cap: capOf(u, 30, 20), front: tufts(u, [[-40, -56, 20], [-17, -66, 23], [8, -66, 20]], u.C.hairLight) }),
    bun: (u) => { const x = u.ph3(0, -16 * u.k)[0], k = u.k; return { back: u.disc(x, -u.R - 22 * k, 31 * k, u.C.hair) + u.disc(x + 9 * k, -u.R - 28 * k, 14 * k, mix(u.C.hair, "#FFFFFF", 0.13)) + u.path(capOf(u, 12, 20), u.C.hair), cap: capOf(u, 8, 18), front: tufts(u, [[-34, -62, 19], [-10, -68, 22]], u.C.hairLight) }; },
    short: (u) => ({ cap: capOf(u, -6, 16), front: tufts(u, [[-30, -62, 18], [-6, -70, 24], [22, -66, 20]], u.C.hairLight) }),
    curly: (u) => { let b = ""; for (const [x, y, r] of [[-58, -34, 32], [-34, -70, 34], [4, -84, 36], [40, -66, 34], [60, -30, 32], [-64, 4, 24], [64, 4, 24]]) b += u.disc(x * u.k, y * u.k, r * u.k, u.C.hair); return { back: b, cap: capOf(u, 16, 16), front: tufts(u, [[-28, -66, 20], [2, -72, 22], [30, -66, 19]], u.C.hairLight) }; },
    long: (u) => { const x = u.ph3(0, -14 * u.k)[0], k = u.k, d = u.hull([[0, -8 * k, u.R + 10 * k], [x - u.R + 4 * k, 104 * k, 26 * k], [x + u.R - 4 * k, 104 * k, 26 * k]]); return { back: u.path(d, u.C.hair), cap: Math.abs(u.hY) > 110 ? d : capOf(u, 34, 18), front: tufts(u, [[-30, -60, 18], [-8, -66, 20]], u.C.hairLight) }; },
    bald: (u) => ({}),
  };
  const EXTRAS = {
    "round-glasses": { face(u) { let q = ""; const { k, R } = u; [-1, 1].forEach((s) => { const v = u.hv(s * 25); if (v > 0.12) q += `<ellipse cx="${u.n(u.hx(s * 25, R * 0.97))}" cy="${u.n(4 * k)}" rx="${u.n(21 * k * clamp(0.45 + v * 0.62, 0, 1))}" ry="${u.n(21 * k)}" fill="none" stroke="${u.C.ink}" stroke-width="${u.n(6 * k)}"/>`; });
      if (u.hv(-11) > 0.1 && u.hv(11) > 0.1) q += u.tube(`M${u.n(u.hx(-11, R))} ${2 * k}L${u.n(u.hx(11, R))} ${2 * k}`, 6 * k, u.C.ink);
      [-1, 1].forEach((s) => { if (-s * u.sin(u.hY) > 0.2 && u.hv(s * 25) > -0.35) q += u.tube(`M${u.n(u.hx(s * 42, R))} ${2 * k}L${u.n(s * R * u.cos(u.hY) * 0.97)} 0`, 6 * k, u.C.ink); }); return q; } },
    beard: { under(u) { if (u.hv(0) < -0.35) return ""; const { k, R } = u, x = 7 * u.sin(u.hY) * k, m = u.hx(0, R * 0.9); let q = u.path(u.hull([[x - R * 0.62, 34 * k, 18 * k], [x + R * 0.62, 34 * k, 18 * k], [x + m * 0.1, 74 * k, 30 * k]]), u.C.hair); return q; } },
    earrings: { over(u) { return [-1, 1].map((s) => (-s * u.sin(u.hY) > 0.08 ? u.disc(s * u.R * u.cos(u.hY) * 0.97, 27 * u.k, 7 * u.k, u.C.accent) : "")).join(""); } },
    "pencil-in-hair": { over(u) { const x = u.ph3(0, -16 * u.k)[0], k = u.k, y = -u.R; return u.tube(`M${u.n(x + 14 * k)} ${u.n(y - 24 * k)}L${u.n(x + 54 * k)} ${u.n(y - 46 * k)}`, 9 * k, u.C.accent) + u.tube(`M${u.n(x + 54 * k)} ${u.n(y - 46 * k)}L${u.n(x + 62 * k)} ${u.n(y - 50 * k)}`, 9 * k, u.C.ink); } },
    beanie: { over(u) { const { k, R } = u; return u.path(u.hull([[0, -30 * k, R + 4 * k], [0, -62 * k, R * 0.8]]).replace("Z", "Z"), u.C.accent, `clip-path="inset(0 0 45% 0)" style="clip-path:polygon(0 0,100% 0,100% 47%,0 47%);transform-box:fill-box"`) + u.tube(`M${u.n(-R - 2 * k)} ${u.n(-42 * k)}H${u.n(R + 2 * k)}`, 24 * k, u.C.accentFar); } },
  };
  // ---- clothes. hem(B) = height of the lower edge; flare = width at the hem; sleeve = share of the arm covered
  const around = (d, y0, y1, f) => d.panel([-180, -180], [180, 180], y0, y1, f);
  const TOPS = {
    tshirt: { hem: (B) => B.hip - 14, flare: 1.2, sleeve: 0.4, sleeveWidth: 10, draw: (d) => "" },
    sweater: { hem: (B) => B.hip - 8, flare: 1.28, sleeve: 0.9, sleeveWidth: 8, draw: (d) => around(d, d.hemY + 22, d.hemY - 4, d.C.cuff) },
    hoodie: { hem: (B) => B.hip + 4, flare: 1.38, sleeve: 0.9, sleeveWidth: 8, draw: (d) => around(d, d.hemY + 18, d.hemY - 4, d.C.cuff) + d.panel([-38, -50], [38, 50], d.hy + 72, d.hy + 8, d.C.cuff) },
    coat: { hem: (B) => B.hip * 0.5, flare: 1.63, sleeve: 0.97, sleeveWidth: 13, open: true,
      draw: (d) => d.panel([-15, -27], [15, 27], d.top + 8, d.hemY - 4, d.C.under) + d.panel([-15, -27], [15, 27], d.hy - 12, d.hemY - 4, d.C.bottom) + d.panel([-17, -17], [17, 17], d.hy + 4, d.hy - 14, d.C.ink)
        + d.panel([-34, -26], [-13, -18], d.top + 8, d.top - 118, d.C.cuff) + d.panel([13, 18], [34, 26], d.top + 8, d.top - 118, d.C.cuff) + d.panel([38, 37], [72, 70], d.hy - 28, d.hy - 84, d.C.cuff) + d.panel([-72, -70], [-38, -37], d.hy - 28, d.hy - 84, d.C.cuff)
        + d.panel([-180, -180], [-27, -27], d.hemY + 13, d.hemY - 4, d.C.cuff) + d.panel([27, 27], [180, 180], d.hemY + 13, d.hemY - 4, d.C.cuff) },
    dress: { hem: (B) => B.hip * 0.58, flare: 1.85, sleeve: 0.34, sleeveWidth: 8, draw: (d) => around(d, d.hemY + 18, d.hemY - 4, d.C.cuff) + around(d, d.hy + 30, d.hy + 8, d.C.accent) },
  };
  const BOTTOMS = { trousers: { part: 0.95, width: 6 }, wide: { part: 0.94, width: 14 }, shorts: { part: 0.46, width: 12 }, bare: { part: 0, width: 4 } };
  const rows = (top, hemY, dy) => { const r = []; let i = 0; for (let y = top - 34; y > hemY + 26; y -= dy) r.push([y, i++]); return r; };
  const each = (d, dy, step, f) => { let s = ""; for (const [y, i] of rows(d.top, d.hemY, dy)) for (let p = -180 + (i % 2) * (step / 2); p < 180; p += step) { const a = p > 180 ? p - 360 : p; if (d.open && Math.abs(a) < 40) continue; const q = d.surf(a, y); if (q[2] > 0.12) s += f(q); } return s; };
  const PATTERNS = {
    pills: (d) => each(d, 56, 62, (q) => `<rect x="-19" y="-10" width="38" height="20" rx="10" fill="${d.color}" transform="translate(${d.n(q[0])} ${d.n(q[1])}) scale(${d.n(Math.min(1, q[2] * 1.25))} 1) rotate(-42)"/>`),
    dots: (d) => each(d, 40, 40, (q) => `<ellipse cx="${d.n(q[0])}" cy="${d.n(q[1])}" rx="${d.n(8 * q[2])}" ry="8" fill="${d.color}"/>`),
    stripes: (d) => { let s = ""; for (const [y] of rows(d.top, d.hemY, 46)) { const p = []; for (let a = -180; a <= 180; a += 10) { const q = d.surf(a, y); if (q[2] >= 0) p.push(q); } p.sort((a, b) => a[0] - b[0]); if (p.length > 1) s += `<path d="M${p.map((q) => d.n(q[0]) + " " + d.n(q[1])).join("L")}" fill="none" stroke="${d.color}" stroke-width="16" stroke-linecap="square"/>`; } return s; },
  };
  const SETS = { style: STYLES, body: BODIES, temper: TEMPERS, hair: HAIR, extras: EXTRAS, top: TOPS, bottom: BOTTOMS, pattern: PATTERNS };
  const DEFAULTS = { style: "flat-tubes", body: "adult", temper: "calm", hair: "short", extras: [], top: "sweater", bottom: "trousers", pattern: null };
  const pick = (kind, v) => { if (v === null || v === undefined || v === "none") return null; if (typeof v === "object" || typeof v === "function") return v; if (!Object.hasOwn(SETS[kind], v)) throw new Error(`${kind}: no brick "${v}". Choose among: ${Object.keys(SETS[kind]).join(", ")}`); return SETS[kind][v]; };
  function palette(c, st) {
    const need = ["skin", "hair", "top", "bottom"], bad = Object.entries(c).filter(([, v]) => !/^#[0-9a-f]{6}$/i.test(v)); for (const k of need) if (!c[k]) throw new Error(`colors: "${k}" is missing (required: ${need.join(", ")}; optional: under, shoes, accent, hairLight, pattern, ink)`);
    if (bad.length) throw new Error(`colors: "${bad[0][0]}" must be written #RRGGBB, got ${bad[0][1]}`);
    const dark = (h, k = 1) => mix(mix(h, "#000000", st.shadeBy * k * 0.62), st.shade, st.shadeBy * k * 0.35), // darker first, tinted second: a plain mix turns greens grey
      ink = c.ink || mix(c.hair, "#14081E", 0.6), accent = c.accent || mix(c.top, "#FFC23D", 0.8), shoes = c.shoes || accent;
    return { ink, accent, accentFar: dark(accent), shoes, shoesFar: dark(shoes), skin: c.skin, skinFar: dark(c.skin), hair: c.hair, hairLight: c.hairLight || mix(c.hair, "#B06AE0", 0.28), brow: lum(c.hair) > 0.6 ? dark(c.hair, 1.6) : mix(c.hair, c.skin, 0.22),
      lip: mix(c.skin, "#5A0F1E", 0.55), mouth: "#4A1020", top: c.top, topFar: dark(c.top, 0.7), cuff: dark(c.top, 0.85), cuffFar: dark(c.top, 1.5), pattern: c.pattern || (lum(c.top) > 0.75 ? mix(c.top, "#FFFFFF", 0.55) : mix(c.top, "#FFFFFF", st.patternBy)), under: c.under || accent, bottom: c.bottom, bottomFar: dark(c.bottom) };
  }
  function character(spec) {
    const unknown = Object.keys(spec).filter((k) => !["name", "colors", ...Object.keys(DEFAULTS)].includes(k)); if (unknown.length) throw new Error(`character: unknown field "${unknown[0]}" (fields: name, colors, ${Object.keys(DEFAULTS).join(", ")})`);
    const s = { ...DEFAULTS, ...spec }, style = pick("style", s.style), out = { name: s.name || "character", spec, style, body: pick("body", s.body), temper: pick("temper", s.temper), hair: pick("hair", s.hair) || HAIR.bald, extras: [].concat(s.extras).map((e) => pick("extras", e)), top: pick("top", s.top), bottom: pick("bottom", s.bottom) || BOTTOMS.bare, pattern: pick("pattern", s.pattern) };
    out.colors = palette(s.colors || {}, style); return out;
  }
  function add(kind, name, value) { if (!SETS[kind]) throw new Error(`Bricks.add: no kind "${kind}" (${Object.keys(SETS).join(", ")})`); SETS[kind][name] = value; }
  root.Bricks = { character, add, palette, mix, pick, list: () => Object.fromEntries(Object.entries(SETS).map(([k, v]) => [k, Object.keys(v)])) };
})(window);
