// Acting: a list of actions → the pose at time t. Weight, anticipation, follow-through and blinks are not written: they come with the action.
//   const pose = Acting.role(character, { x, y, scale, facing }, [ { t: 0, walk: 560 }, { t: 2.5, turn: "front", gesture: "wave", say: "Hello!" } ])
(function (root) {
  const { clamp, lerp, track, ease: E } = VR, STEP = 25 / 60; // one step every 0.42 s: measured on a reference (walkers of a Kurzgesagt film)
  const ANGLES = { front: 0, "half-right": 35, right: 78, "half-left": -35, left: -78, back: 180, "back-right": 140, "back-left": -140 };
  const GESTURES = { // hand from the shoulder, for an arm of 198: [out, up, forward, elbow out, elbow up, elbow forward]; `two` = both arms
    rest: { p: [14, -186, 10, 0.5, -0.6, -0.8], two: true }, wave: { p: [122, 84, 30, 1, -1, 0], hand: "open", free: true }, point: { p: [178, 52, 40, 0.3, -1, -0.3], hand: "point", free: true },
    explain: { p: [66, -84, 84, 0.8, -1, -0.3], hand: "open", two: true, free: true }, hips: { p: [-2, -128, 20, 1.6, 0.1, -0.3], two: true }, think: { p: [-46, 14, 92, 0.5, -1, 0.1] },
    cheer: { p: [112, 138, 20, 1, -0.5, 0], hand: "open", two: true, free: true }, heart: { p: [-50, -50, 70, 0.8, -1, 0.1], two: true },
  };
  const VERBS = ["t", "walk", "turn", "look", "gesture", "at", "mood", "lean", "tilt", "nod", "shake", "jump", "say", "enter", "for"];
  const bump = (u) => (u <= 0 || u >= 1 ? 0 : Math.sin(Math.PI * u)), smooth = (u) => { u = clamp(u); return u * u * (3 - 2 * u); }, FLIGHT = 0.5;
  const voice = (s) => [...s.toLowerCase()].map((c) => (/[aàâoôu]/.test(c) ? 0.85 : /[eéèêiy]/.test(c) ? 0.5 : /[\s,.!?:;]/.test(c) ? 0 : /[bmp]/.test(c) ? 0.02 : 0.25));
  const bad = (a, m) => { throw new Error(`action at t=${a.t}: ${m}`); };

  function role(ch, start, actions) {
    if (ch.kind === "creature") return root.Creature.role(ch, start, actions);
    const T = ch.temper, s = start.scale || 1, arm = (ch.body.arm + ch.body.forearm) / 198, hk = ch.body.hip / 300, pas = STEP * T.pace, deg = (v, a) => { if (typeof v === "number") return v; if (!(v in ANGLES)) bad(a, `unknown angle "${v}" (a number, or ${Object.keys(ANGLES).join(", ")})`); return ANGLES[v]; };
    const y0 = deg(start.facing ?? "front", { t: 0 }), MK = Object.keys(Character.MOODS.neutral), moodOf = (m, a) => { if (!Character.MOODS[m]) bad(a, `unknown mood "${m}" (${Object.keys(Character.MOODS).join(", ")})`); return MK.map((k) => Character.MOODS[m][k]); };
    const K = { yaw: [[-9, y0]], hyaw: [[-9, clamp(y0, -180, 180) * (Math.abs(y0) > 60 && Math.abs(y0) < 100 ? 0.56 : 1)]], lean: [[-9, 0]], tilt: [[-9, 0]], g0: [[-9, GESTURES.rest.p]], g1: [[-9, GESTURES.rest.p]], mood: [[-9, moodOf(start.mood || "neutral", { t: 0 })]] };
    const walks = [], lines = [], jumps = [], waves = [], heads = [], blinks = [], grips = [[-9, "hand", "hand"]], frees = [], ease = "easeInOutCubic";
    const to = (c, t, d, v, e = ease) => { const l = K[c][K[c].length - 1], a = Math.max(t, l[0] + 0.001); K[c].push([a, l[1], e], [Math.max(a + 0.02, t + d), v]); }, headFor = (y) => (Math.abs(y) > 60 && Math.abs(y) < 100 ? y * 0.56 : y); // in profile the head stays in three-quarter view: a rule read on the reference
    let x = start.x, busy = -1;
    for (const a of [...actions].sort((p, q) => p.t - q.t)) {
      const un = Object.keys(a).filter((k) => !VERBS.includes(k)); if (typeof a.t !== "number") throw new Error(`an action has no time: ${JSON.stringify(a)}`); if (un.length) bad(a, `unknown verb "${un[0]}" (${VERBS.join(", ")})`);
      if (a.mood) to("mood", a.t, 0.18, moodOf(a.mood, a), "easeOutCubic");
      if (a.walk !== undefined) {
        if (a.t < busy - 1e-6) bad(a, `walk starts before the previous one ends (t=${busy.toFixed(2)})`); if (a.walk === x) bad(a, "walk to the place where the character already is");
        const D = a.walk - x, dir = Math.sign(D), N = Math.max(2, Math.round(Math.abs(D) / (T.stride * hk * s)) + 1), S = D / (N - 1), t0 = a.t + (a.enter ? 0 : 0.3), F = [x, x]; for (let k = 1; k <= N; k++) F.push(k < N ? x + k * S : x + D);
        walks.push({ t0, t1: t0 + N * pas, N, F, dir }); busy = t0 + N * pas;
        if (a.enter) { K.yaw.push([t0 - 0.01, 78 * dir]); K.hyaw.push([t0 - 0.01, 44 * dir]); } else { to("hyaw", a.t, 0.28, 44 * dir); to("yaw", a.t, 0.36, 78 * dir); }
        to("lean", a.t, 0.4, T.lean * dir); to("lean", busy - 0.2, 0.45, 0, "easeOutBack"); x = a.walk;
      }
      if (a.turn !== undefined) { const y = deg(a.turn, a); if (a.t < busy - 1e-6) bad(a, `turn while walking (the walk ends at t=${busy.toFixed(2)})`); to("hyaw", a.t, 0.3, a.look !== undefined ? deg(a.look, a) : headFor(y)); to("yaw", a.t + 0.08, 0.42, y); blinks.push(a.t + 0.04); } // the head leads, with a blink
      else if (a.look !== undefined) { to("hyaw", a.t, 0.28, deg(a.look, a)); blinks.push(a.t + 0.04); }
      if (a.lean !== undefined) to("lean", a.t, 0.4, a.lean, "easeOutBack");
      if (a.tilt !== undefined) to("tilt", a.t, 0.35, a.tilt, "easeOutBack");
      if (a.gesture) { // "wave", or ["hips", "point"] = [arm on the left of the screen, arm on the right] for a character facing us
        const put = (g, i) => { if (!g) return; const G = GESTURES[g]; if (!G) bad(a, `unknown gesture "${g}" (${Object.keys(GESTURES).join(", ")})`); to("g" + i, a.t, 0.42, G.p, "easeOutBack"); const l = grips[grips.length - 1], q = [a.t + 0.12, l[1], l[2]]; q[i + 1] = G.hand || "hand"; grips.push(q); if (g === "wave") waves.push([a.t + 0.3, a.for || 1.3, i]); frees.push({ t: a.t + 0.5, i, free: !!G.free, g }); };
        if (Array.isArray(a.gesture)) { put(a.gesture[1], 0); put(a.gesture[0], 1); } else { const G = GESTURES[a.gesture]; if (!G) bad(a, `unknown gesture "${a.gesture}" (${Object.keys(GESTURES).join(", ")})`); if (G.two) { put(a.gesture, 0); put(a.gesture, 1); } else { const yw = K.yaw[K.yaw.length - 1][1], i = a.at !== undefined ? (a.at > x ? 0 : 1) : yw > 10 ? (a.gesture === "point" ? 0 : 1) : yw < -10 ? (a.gesture === "point" ? 1 : 0) : 1; put(a.gesture, i); put("rest", 1 - i); } }
      }
      if (a.nod) heads.push([a.t, "nod", 0.7]); if (a.shake) heads.push([a.t, "shake", 0.8]);
      if (a.jump) { if (a.t < busy) bad(a, "jump while walking"); jumps.push([a.t, a.jump === true ? 100 : a.jump]); }
      if (a.say) { const v = voice(a.say); lines.push({ t: a.t, d: v.length / 15, v, text: a.say }); }
    }
    const feet = (t) => { // feet are planted in the world, the body travels over them: they cannot slide
      let w = null; for (const q of walks) if (t >= q.t0) w = q; if (!w) return { X: start.x, f: [start.x, start.x], up: [0, 0], pitch: [0, 0], w: 0, b: 0, dir: 0 };
      if (t >= w.t1) { const X = w.F[w.F.length - 1]; return { X, f: [X, X], up: [0, 0], pitch: [0, 0], w: 0, b: 0, dir: 0 }; }
      const q = (t - w.t0) / pas, k = Math.floor(q), u = q - k, f = [0, 0], up = [0, 0], pitch = [0, 0], a = k % 2, b = 1 - a, v = clamp(u / 0.92), first = k ? 1 : 0; // step k: foot a goes from F[k] to F[k+2]
      f[a] = lerp(w.F[k], w.F[k + 2], E.easeInOutSine(v)); f[b] = w.F[k + 1]; const r = Math.min(1, Math.abs(w.F[k + 2] - w.F[k]) / (Math.abs(w.F[3] - w.F[1]) || 1));
      up[a] = (36 * bump(v) + 16 * (1 - v) * first) * r; pitch[a] = lerp(34 * first, -16, clamp(v * 1.25)) * (v < 0.85 ? 1 : (1 - v) / 0.15) * r; if (k < w.N - 1) { const l = clamp((u - 0.62) / 0.38); pitch[b] = 34 * l * l; up[b] = 16 * l * l; }
      const mid = (i) => (w.F[i + 1] + w.F[i]) / 2, vel = (i) => (i <= 0 || i >= w.N ? 0 : (mid(i + 1) - mid(i - 1)) / 2), h = u * u * (3 - 2 * u), on = Math.min(1, (t - w.t0) / pas, (w.t1 - t) / pas);
      const X = lerp(mid(k), mid(k + 1), h) + u * (1 - u) * (1 - u) * vel(k) - u * u * (1 - u) * vel(k + 1) + 9 * s * w.dir * on * Math.cos(2 * Math.PI * (u - 0.42));
      return { X, f, up, pitch, w: on, b: Math.cos(2 * Math.PI * (u - 0.15)), dir: w.dir }; // the body is lowest just after the foot lands
    };
    const jump = (t) => { let low = 0, air = 0, fly = -1, arms = 0, k = 0; for (const [a, h] of jumps) { const d = t - a; if (d < -0.34 || d > FLIGHT + 0.5) continue;
        if (d < 0) { const q = d < -0.12 ? smooth((d + 0.34) / 0.22) : 1 - smooth((d + 0.12) / 0.12); low = Math.max(low, q); k = Math.max(k, smooth((d + 0.34) / 0.2)); arms = Math.max(arms, q); }
        else if (d < FLIGHT) { fly = d / FLIGHT; air = 4 * fly * (1 - fly) * h; k = 1; arms = 0; }
        else { const e = d - FLIGHT, q = e < 0.1 ? Math.sin((e / 0.1) * Math.PI / 2) : Math.exp(-(e - 0.1) * 11) * Math.cos((e - 0.1) * 9); low = Math.max(low, q * 0.85); k = Math.max(k, 1 - smooth(e / 0.5)); arms = Math.max(arms, q * 0.35); } }
      return { low, air, fly, arms, k }; };
    const pelvis = (t) => { const P = feet(t); return (-25 - 22 * P.b * T.bounce) * P.w * hk + (1 - P.w) * (Math.sin((t * 2.1) / T.pace) * 1.2 - 1) - jump(t).low * 66 * hk; };
    const pose = (t) => {
      const yaw = track(t, K.yaw), P = feet(t), old = feet(t - 0.09), sy = Math.sin((yaw * Math.PI) / 180), side = Math.sign(sy || 1) * Math.max(0.5, Math.abs(sy)), J = jump(t), z = [0, 1].map((i) => (P.f[i] - P.X) / s / side);
      const o = { ...Character.REST, s, x: P.X, y: start.y + (start.slope || 0) * (P.X - start.x), yaw, hyaw: track(t, K.hyaw), tilt: track(t, K.tilt), lean: track(t, K.lean) + T.posture * sy, light: start.light || null, ground: start.ground || Character.REST.ground };
      o.hip = pelvis(t); o.chest = pelvis(t - 0.016); o.headY = pelvis(t - 0.033) - T.gaze; o.twist = clamp(z[0] * 0.09, -9, 9) * P.w; o.crouch = Math.max(0, J.low); o.breath = Math.sin((t * 2.1) / T.pace + 0.6) * 2.2;
      o.feet = [0, 1].map((i) => [z[i], P.up[i] * hk, P.pitch[i]]); o.hem = (clamp(-(P.X - old.X) * 0.16 / s, -16, 16) + (old.f[0] - old.X) * 0.05) * P.w; o.tilt += 2.2 * P.w * P.b * P.dir;
      const G = [track(t, K.g0), track(t, K.g1)].map((g) => [...g]);
      for (const [a, d, i] of waves) { const u = t - a; if (u > 0 && u < d) { const w = Math.min(1, u / 0.15, (d - u) / 0.15); G[i][0] += Math.sin(u * 15) * 30 * w; G[i][1] -= Math.abs(Math.sin(u * 15)) * 6 * w; } }
      const l = lines.find((q) => t >= q.t && t < q.t + q.d); if (l) { const p = (t - l.t) * 15, i = Math.floor(p), b = Math.sin((t - l.t) * 7.5); o.talk = lerp(l.v[i] ?? 0, l.v[i + 1] ?? 0, p - i); o.tilt += b * 1.8; o.lean += b * 0.8; G.forEach((g, j) => { if (g[2] > 60) { g[1] += (j ? -b : b) * 16 * T.swing; g[0] += b * 6; } }); }
      for (const [a, kind, d] of heads) { const u = (t - a) / d; if (u > 0 && u < 1) { const w = Math.sin(u * Math.PI * 4) * bump(u); if (kind === "nod") { o.headY -= Math.abs(w) * 12; o.tilt += w * 5 * (sy >= 0 ? 1 : -1); } else o.hyaw += w * 24; } }
      o.hands = G.map((g, i) => { const q = clamp(-z[i] * 1.25 * T.swing, -120, 120), w = [g[0], -Math.sqrt(194 * 194 - q * q) + Math.abs(q) * 0.2, q, 0.2, -0.2, -1], k = P.w * (g[1] < -170 ? 1 : 0.25); return g.map((v, j) => lerp(v, w[j], k) * (j < 3 ? arm : 1)); });
      const gr = [...grips].reverse().find((g) => t >= g[0]); o.grip = [gr[1], gr[2]]; const mv = track(t, K.mood); o.mood = Object.fromEntries(MK.map((k, i) => [k, mv[i]]));
      if (J.k) { o.y -= J.air * s; o.air = J.air; if (J.fly >= 0) o.feet = o.feet.map((f, i) => [f[0] - bump(J.fly) * (i ? 26 : 10), f[1] + bump(J.fly) * 30, 34 * (1 - J.fly)]);
        const back = [34, -150, -70, 0.6, -0.4, -1]; o.hands = o.hands.map((g) => g.map((v, j) => lerp(v, back[j] * (j < 3 ? arm : 1), clamp(J.arms)))); o.lean += sy * 16 * J.low; o.tilt -= sy * 5 * J.low; }
      const auto = Math.floor(t / 2.35); for (const a of [...blinks, 1.1 + auto * 2.35 + ((auto * 7) % 5) * 0.17 + (Math.abs(start.x) % 7) * 0.1 - 0.9]) { const u = (t - a) / 0.16; if (u > 0 && u < 1) o.blink = Math.max(o.blink, Math.sin(Math.PI * u)); }
      return o;
    };
    pose.plan = { walks, jumps, lines, frees, flight: FLIGHT, end: Math.max(busy, ...actions.map((a) => a.t), ...lines.map((l) => l.t + l.d)) }; return pose;
  }
  root.Acting = { role, voice, GESTURES: Object.keys(GESTURES), VERBS, ANGLES };
})(window);
