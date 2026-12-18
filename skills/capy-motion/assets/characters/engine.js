// Character engine: a 2.5D puppet (style + bricks + pose → SVG, at any angle). Needs runtime.js (VR).
// Space of the character: lx = side, y = height (up), z = forward. yaw 0 = facing us, 90 = right profile, 180 = back.
// One rule above all: the pelvis carries the torso, the arms and the head. Nothing above the hips has a height of its own.
(function (root) {
  const { clamp, lerp } = VR, rad = (d) => (d * Math.PI) / 180, sin = (d) => Math.sin(rad(d)), cos = (d) => Math.cos(rad(d));
  const n = (v) => Math.round(v * 10) / 10;
  const rot = (p, c, a) => { const s = sin(a), k = cos(a), x = p[0] - c[0], y = p[1] - c[1]; return [c[0] + x * k - y * s, c[1] + x * s + y * k]; };
  // convex envelope of discs [x, y, r]: every rounded mass is made with it
  function hull(cs, seg = 28) {
    const P = [];
    for (const [x, y, r] of cs) for (let i = 0; i < seg; i++) P.push([x + r * Math.cos((i * 2 * Math.PI) / seg), y + r * Math.sin((i * 2 * Math.PI) / seg)]);
    P.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    const half = (Q) => { const h = []; for (const p of Q) { while (h.length > 1 && cr(h[h.length - 2], h[h.length - 1], p) <= 0) h.pop(); h.push(p); } h.pop(); return h; };
    return "M" + [...half(P), ...half([...P].reverse())].map((p) => n(p[0]) + " " + n(p[1])).join("L") + "Z";
  }
  const path = (d, fill, x = "") => `<path d="${d}" fill="${fill}" ${x}/>`;
  const disc = (x, y, r, f) => `<circle cx="${n(x)}" cy="${n(y)}" r="${n(r)}" fill="${f}"/>`;
  function tubeD(A, B, C, k) { // a limb A → B (joint) → C; k = softness of the bend (0 sharp, 0.6 rubber)
    const p = [lerp(B[0], A[0], k), lerp(B[1], A[1], k)], q = [lerp(B[0], C[0], k), lerp(B[1], C[1], k)];
    return `M${n(A[0])} ${n(A[1])}L${n(p[0])} ${n(p[1])}Q${n(B[0])} ${n(B[1])} ${n(q[0])} ${n(q[1])}L${n(C[0])} ${n(C[1])}`;
  }
  const tube = (d, w, c, part = 1, cap = "round") => `<path d="${d}" fill="none" stroke="${c}" stroke-width="${n(w)}" stroke-linecap="${cap}" ${part < 1 ? `pathLength="1" stroke-dasharray="${part} 2"` : ""}/>`;
  function ik(A, T, l1, l2, pole) { // two-bone inverse kinematics in 3D; pole = where the elbow or the knee points
    const v = [0, 1, 2].map((i) => T[i] - A[i]), m = (l1 + l2) * 0.998; let d = Math.hypot(...v) || 1e-6; const u = v.map((q) => q / d); d = Math.min(d, m);
    const a = (l1 * l1 - l2 * l2 + d * d) / (2 * d), h = Math.sqrt(Math.max(0, l1 * l1 - a * a));
    const dot = pole[0] * u[0] + pole[1] * u[1] + pole[2] * u[2]; let p = pole.map((q, i) => q - dot * u[i]); const L = Math.hypot(...p) || 1; p = p.map((q) => q / L);
    return [[0, 1, 2].map((i) => A[i] + u[i] * a + p[i] * h), [0, 1, 2].map((i) => A[i] + u[i] * d)];
  }
  const MOODS = { // brows: height, slope (+ = inner end up), bend; eyelid; mouth curve and opening
    neutral: { by: 0, ba: 0, bc: 3, lid: 1, m: 0.15, o: 0, asym: 0 }, happy: { by: -5, ba: 4, bc: 7, lid: 1, m: 1, o: 0.25, asym: 0 },
    surprised: { by: -14, ba: 6, bc: 9, lid: 1.18, m: 0, o: 0.8, asym: 0 }, doubtful: { by: -3, ba: -10, bc: 3, lid: 0.72, m: -0.35, o: 0, asym: 13 },
    focused: { by: 6, ba: -15, bc: 1, lid: 0.8, m: -0.1, o: 0, asym: 0 }, worried: { by: -3, ba: 20, bc: 5, lid: 1, m: -0.8, o: 0, asym: 0 },
  };
  const REST = { x: 0, y: 0, s: 1, yaw: 0, hyaw: 0, twist: 0, tilt: 0, lean: 0, hip: 0, chest: null, headY: null, hem: 0, blink: 0, talk: 0, crouch: 0, air: 0, breath: 0,
    mood: MOODS.neutral, feet: [[0, 0, 0], [0, 0, 0]], hands: [[14, -186, 10], [14, -186, 10]], grip: ["hand", "hand"], light: null, ground: "#00000026" };
  const lit = (h, [r, g, b]) => "#" + [r, g, b].map((m, i) => Math.round(clamp(parseInt(h.slice(1 + i * 2, 3 + i * 2), 16) * m, 0, 255)).toString(16).padStart(2, "0")).join("");
  let uid = 0;

  // c = a character resolved by Bricks.character(); returns { svg, at } — `at` = where each joint was really drawn, on screen
  function draw(c, pose = {}) {
    const P = { ...REST, ...pose }, id = "ch" + uid++, st = c.style, B = c.body, G = c.top, at = {};
    const C = P.light ? Object.fromEntries(Object.entries(c.colors).map(([k, v]) => [k, lit(v, P.light)])) : c.colors;
    const frame = (a) => { const S = sin(a), K = cos(a); return [S, K, (p) => [p[0] * K + p[2] * S, -p[1]], (p) => p[2] * K - p[0] * S]; };
    const Y = P.yaw + P.twist, [S, K, prj, dep] = frame(Y), chest = P.chest ?? P.hip, headY = P.headY ?? chest;
    const hipY = B.hip + P.hip, hy = B.hip, c0 = [0, -hy], lean = P.lean, R = B.head, limb = B.limb * st.limb;
    const up = (p) => rot(prj(p), c0, lean), carried = (s) => `<g transform="translate(0 ${n(-chest)})">${s}</g>`, out = (p, dy) => [P.x + p[0] * P.s, P.y + (p[1] - dy) * P.s];
    const L = [], add = (z, s) => L.push([z, s]), flat = 0.62, half = (w) => Math.hypot(w * K, w * flat * S);
    const hemY = G.hem(B), top = B.shoulderY; at.hip = out([0, -hy], P.hip); at.feet = []; at.hands = []; at.handFree = []; at.reach = [];
    // ---- legs; each thigh also tells the garment how far it is pushed
    const thighs = [], legW = limb + (c.bottom.width ?? 5);
    [1, -1].forEach((s, i) => {
      const [S, K, prj, dep] = frame(P.yaw), f = P.feet[i], A = [s * B.hipGap * 0.9, hipY, 0], bone = B.leg / 2 + 2;
      const T = [s * (B.hipGap + 2), 24 + f[1], f[0]]; at.reach.push(Math.hypot(T[0] - A[0], T[1] - A[1], T[2] - A[2]) / (2 * bone));
      const [k, e] = ik(A, T, bone, bone, [s * (0.12 + P.crouch * 0.6), 0, 1]);
      const yc = Math.max(k[1], hemY + P.hip + 18), uc = clamp((A[1] - yc) / (A[1] - k[1] || 1)), pc = prj([0, 1, 2].map((q) => lerp(A[q], k[q], uc)));
      thighs.push([pc[0] * 0.94, pc[1] + chest, legW / 2 + 1]);
      const a = prj(A), b = prj(k), q = prj(e), far = dep([s, 0, 0]) < -0.25; at.feet.push(out(q, 0));
      const toe = [0, 1].map((j) => rot([q[0] + (j ? 46 : -4) * S, q[1] + (j ? 10 + Math.max(0, K) * 9 : 2)], q, f[2] * S));
      const sole = hull([[q[0], q[1] - 2, limb * 0.53], [toe[0][0], toe[0][1] + 5, 17], [toe[1][0], toe[1][1] + 2, 12 + 7 * Math.abs(K)]]), d = tubeD(a, b, q, st.bend * 0.8);
      add(-20 + dep([s * 10, 0, 0]), tube(d, limb + 2, far ? C.skinFar : C.skin) + path(sole, far ? C.shoesFar : C.shoes) + (c.bottom.part ? tube(d, legW, far ? C.bottomFar : C.bottom, c.bottom.part, "butt") : ""));
    });
    // ---- torso: an elliptic section; phi = angle around the body
    const wide = (y) => lerp(B.shoulder + 8, B.shoulder * G.flare + B.belly, clamp((top - y) / (top - hemY))), eHem = half(wide(hemY)) - 16, eTop = half(B.shoulder) - 14, eHip = half(wide(hy)) - 24;
    const front = Math.sign(S) * Math.max(0, ...thighs.map((t) => t[0] * Math.sign(S) + t[2] - (eHem + 16 + P.hem * Math.sign(S)))); // the front of the garment pushed by the leg
    const surf = (ph, y) => { const w = wide(y), low = clamp((hy - y) / (hy - hemY || 1)), p = [w * sin(ph) * K + w * flat * cos(ph) * S, -y], q = y > hy ? rot(p, c0, lean) : p;
      return [q[0] + (P.hem + front * Math.max(0, cos(ph))) * low, q[1], cos(ph + Y)]; };
    const e1 = rot([-eTop, -top + 12], c0, lean), e2 = rot([eTop, -top + 12], c0, lean), cr = 24 * st.round;
    const upper = hull([[...e1, 24], [...e2, 24], [-eHip, -hy, 24], [eHip, -hy, 24], ...(B.belly > 12 ? [20, 60, 100].map((d, i) => { const p = surf(0, hy + d); return [p[0] - Math.sign(S) * 34 * Math.abs(S), p[1], 44 - Math.abs(i - 1) * 6]; }) : [])]);
    const skirt = hull([[-eHip, -hy, 24], [eHip, -hy, 24], [-eHem + P.hem, -hemY - cr, cr], [eHem + P.hem, -hemY - cr, cr], ...thighs]);
    const panel = (p1, p2, y0, y1, f) => { const a = [], b = []; // a band of cloth between two angles, only its visible part
      for (let i = 0; i <= 12; i++) { const u = i / 12, y = lerp(y0, y1, u), g = lerp(p1[0], p1[1], u), h = lerp(p2[0], p2[1], u); let A = null, Z = null;
        for (let q = 0; q <= 24; q++) { const r = surf(lerp(g, h, q / 24), y); if (r[2] > 0) { A = A || r; Z = r; } } if (A) { a.push(A); b.push(Z); } }
      return a.length > 1 ? path("M" + [...a, ...b.reverse()].map((p) => n(p[0]) + " " + n(p[1])).join("L") + "Z", f) : ""; };
    let t = `<clipPath id="${id}b"><path d="${upper}"/><path d="${skirt}"/></clipPath>` + path(upper, C.top) + path(skirt, C.top) + `<g clip-path="url(#${id}b)">`;
    if (c.pattern) t += c.pattern({ surf, top, hemY, color: C.pattern, n, open: G.open });
    t += G.draw({ panel, surf, tube, n, C, B, hy, hemY, top }) + "</g>" + (G.over ? G.over({ surf, tube, n, C, hy, hemY, top }) : "");
    add(0, carried(t));
    // ---- arms
    [1, -1].forEach((s, i) => {
      const h = P.hands[i], A = [s * (B.shoulder - 2), top - 12 + P.breath, 0], T = [A[0] + s * h[0], A[1] + h[1], h[2]], [k, e] = ik(A, T, B.arm, B.forearm, [s * (h[3] ?? 0.5), h[4] ?? -0.6, h[5] ?? -0.8]);
      const a = up(A), b = up(k), q = up(e), far = dep([s, 0, 0]) < -0.25, skin = far ? C.skinFar : C.skin, dx = q[0] - b[0], dy = q[1] - b[1], l = Math.hypot(dx, dy) || 1;
      const dir = l < 14 ? [0, -1] : [dx / l, dy / l], ang = (Math.atan2(dir[1], dir[0]) * 180) / Math.PI, d = tubeD(a, b, q, st.bend * 0.88), g = P.grip[i], inFront = h[2] > 55 && K > 0.3, hs = limb / 45;
      const th = (S > 0.3 ? 1 : S < -0.3 ? -1 : -s) * (dir[1] > 0 ? -1 : 1) * (K < -0.3 ? -1 : 1);
      const hand = `<g transform="translate(${n(q[0])} ${n(q[1])}) rotate(${n(ang)}) scale(${n(hs * 100) / 100})">` + (g === "point" ? path(hull([[2, 0, 21], [18, 0, 18]]), skin) + tube("M18 -7L52 -8", 13, skin) + tube(`M4 ${12 * th}L20 ${24 * th}`, 14, skin)
        : g === "open" ? path(hull([[2, 0, 19], [30, 0, 18]]), skin) + tube(`M2 ${10 * th}Q8 ${28 * th} 24 ${30 * th}`, 14, skin) : path(hull([[0, 0, 20], [24, 0, 16]]), skin) + tube(`M2 ${9 * th}L20 ${21 * th}`, 13, skin)) + "</g>";
      const z = dep([s * 30, 0, h[2] * 0.35]), w = limb + G.sleeveWidth, pos = out(q, chest); at.hands.push(pos); at.handFree.push(inFront || z > 0 || Math.abs(q[0]) > half(wide(clamp(-q[1], hemY, top))) - 8 || -q[1] > top);
      add(z, carried(tube(d, limb - 3, skin) + (inFront ? "" : hand) + disc(a[0], a[1], w / 2, far ? C.topFar : C.top) + tube(d, w, far ? C.cuffFar : C.cuff, G.sleeve, "butt") + tube(d, w + 0.5, far ? C.topFar : C.top, G.sleeve - 0.075, "butt") + (inFront ? hand : "")));
    });
    // ---- head
    const neck = up([0, top + 4, 2]), HC = up([0, top + R * 1.54, 0]), hY = P.hyaw, hx = (ph, r = R) => r * sin(ph + hY), hv = (ph) => cos(ph + hY), k = R / 66, fwd = 7 * sin(hY) * k;
    const ph3 = (lx, z) => [lx * cos(hY) + z * sin(hY), z * cos(hY) - lx * sin(hY)], kit = { R, k, hx, hv, ph3, hY, C, disc, tube, hull, path, n, sin, cos, st }, hair = c.hair(kit);
    const ear = (s, near) => { const x = s * R * cos(hY) * 0.97, z = -s * sin(hY); return z > 0.08 !== near ? "" : disc(x, 6 * k, 17 * k, near ? C.skin : C.skinFar) + (near ? disc(x - 2 * Math.sign(x || 1), 7 * k, 8 * k, C.skinFar) : ""); };
    const face = hull([[fwd * 0.3, -4 * k, R - 2], [fwd, 20 * k, R * 0.84 * st.jaw]]);
    let q = (hair.back || "") + ear(1, false) + ear(-1, false) + path(face, C.skin) + `<clipPath id="${id}f"><path d="${face}"/></clipPath>`;
    const w1 = hY - 72 > -90 ? R * sin(clamp(hY - 72, -90, 90)) : -R * (1 + (-18 - hY) / 30), w2 = hY + 72 < 90 ? R * sin(hY + 72) : R * (1 + (hY - 18) / 30), seen = Math.abs(hY) <= 160, line = -48 * k;
    if (seen && st.hairShadow && hair.cap) q += `<g clip-path="url(#${id}f)"><rect x="${n(w1 - 4)}" y="${n(line - 36)}" width="${n(w2 - w1 + 8)}" height="50" rx="22" fill="${C.skinFar}"/></g>`;
    const M = P.mood, lid = M.lid * (1 - P.blink), eyeR = 10.5 * k * st.eye;
    [-1, 1].forEach((s) => { const v = hv(s * 25); if (v < 0.12) return; const x = hx(s * 25, R * 0.97), sx = clamp(0.45 + v * 0.62, 0, 1), ey = 4 * k;
      if (st.eyeWhite) q += `<ellipse cx="${n(x)}" cy="${n(ey)}" rx="${n(eyeR * 1.7 * sx)}" ry="${n(Math.max(2, eyeR * 1.75 * lid))}" fill="#FFFFFF"/>`;
      q += `<ellipse cx="${n(x + 2 * sin(hY))}" cy="${n(ey)}" rx="${n(eyeR * sx)}" ry="${n(Math.max(2.2, eyeR * lid))}" fill="${C.ink}"/>`;
      const by = (-29 + M.by - (s > 0 ? M.asym : 0)) * k, l = 15 * sx * k, dy = Math.tan(rad(M.ba)) * 15 * k;
      q += tube(`M${n(x - s * l)} ${n(by - dy)}Q${n(x)} ${n(by - M.bc * 1.6 * k)} ${n(x + s * l)} ${n(by + dy)}`, 10.5 * k * st.brow, C.brow); });
    for (const x of c.extras) if (x.under) q += x.under(kit);
    if (hv(0) > 0.06) { const x = hx(0, R * 0.93), sx = clamp(0.35 + hv(0) * 0.7, 0, 1) * k, o = clamp(Math.max(M.o * (P.talk ? 0.4 : 1), P.talk)), w = (M.o > 0.6 && !P.talk ? 13 : 19) * sx, b = M.m * 9 * k, y0 = 31 * k;
      if (st.nose) q += tube(`M${n(hx(0, R))} ${n(8 * k)}L${n(hx(0, R) + 7 * sin(hY || 20) * k)} ${n(16 * k)}`, 8 * k, C.skinFar);
      if (o > 0.12) { const h = (5 + 17 * o) * k; q += `<path d="M${n(x - w)} ${n(y0 - b * 0.35)}Q${n(x)} ${n(y0 + b * 0.1 - (M.m < 0.5 ? h * 0.55 : 0))} ${n(x + w)} ${n(y0 - b * 0.35)}Q${n(x + w * 0.9)} ${n(y0 + h)} ${n(x)} ${n(y0 + h)}Q${n(x - w * 0.9)} ${n(y0 + h)} ${n(x - w)} ${n(y0 - b * 0.35)}Z" fill="${C.mouth}" stroke="${C.mouth}" stroke-width="5" stroke-linejoin="round"/>`; }
      else q += tube(`M${n(x - w * 0.8)} ${n(34 * k - b)}Q${n(x)} ${n(34 * k + b)} ${n(x + w * 0.8)} ${n(34 * k - b)}`, 9 * k * st.brow, C.lip); }
    for (const x of c.extras) if (x.face) q += x.face(kit);
    if (hair.cap) { const r = 22 * k, win = seen ? `M${n(w1 + r)} ${n(line)}H${n(w2 - r)}Q${n(w2)} ${n(line)} ${n(w2)} ${n(line + r)}V220H${n(w1)}V${n(line + r)}Q${n(w1)} ${n(line)} ${n(w1 + r)} ${n(line)}Z` : "";
      q += `<mask id="${id}m" maskUnits="userSpaceOnUse" x="-300" y="-300" width="600" height="600"><rect x="-300" y="-300" width="600" height="600" fill="#fff"/>${win ? path(win, "#000") : ""}</mask>` + path(hair.cap, C.hair, `mask="url(#${id}m)"`); }
    q += ear(1, true) + ear(-1, true) + (hair.front || ""); for (const x of c.extras) if (x.over) q += x.over(kit);
    at.head = out(HC, headY); at.headR = R * P.s; at.chest = out(up([0, top, 0]), chest); at.ground = P.y + P.air * P.s;
    add(K < -0.2 ? -1 : 1.5, carried(tube(`M${n(lerp(neck[0], HC[0], 0.55))} ${n(lerp(neck[1], HC[1], 0.55))}L${n(neck[0] + 5 * S)} ${n(neck[1] + 10)}`, 42 * k * st.neck, C.skinFar)));
    L.sort((a, b) => a[0] - b[0]);
    const svg = `<g transform="translate(${n(P.x)} ${n(P.y)}) scale(${P.s})"><ellipse cx="${n(P.hem * 0.3)}" cy="${n(4 + P.air)}" rx="${n((wide(hemY) + 26) * (1 - P.air / 420))}" ry="22" fill="${P.ground}"/>${L.map((l) => l[1]).join("")}<g transform="translate(${n(HC[0])} ${n(HC[1] - headY)}) rotate(${n(lean * 0.45 + P.tilt)})">${q}</g></g>`;
    return { svg, at };
  }
  const any = (c, pose) => (c.kind === "creature" ? root.Creature.draw(c, pose) : c.kind === "prop" ? root.Prop.draw(c, pose) : draw(c, pose));
  root.Character = { draw: any, MOODS, REST, kit: { hull, path, disc, tube, tubeD, ik, lit, n, sin, cos, rad } };
})(window);
