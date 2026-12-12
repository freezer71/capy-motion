// A small library for writing renderAt(t): easing curves, interpolation, camera, seeded randomness.
// Used in the page: <script src="runtime.js"></script> then VR.anim(...), VR.camera(...), etc.
(function (root) {
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, u) => a + (b - a) * u;

  // ---- named curves (same names as `capy ease`) ----
  const pow = (p) => ({ in: (u) => Math.pow(u, p), out: (u) => 1 - Math.pow(1 - u, p),
                        inOut: (u) => (u < 0.5 ? Math.pow(2 * u, p) / 2 : 1 - Math.pow(2 - 2 * u, p) / 2) });
  const E = { linear: (u) => u };
  for (const [name, p] of [["Quad", 2], ["Cubic", 3], ["Quart", 4], ["Quint", 5]]) {
    const f = pow(p);
    E["easeIn" + name] = f.in; E["easeOut" + name] = f.out; E["easeInOut" + name] = f.inOut;
  }
  E.easeInSine = (u) => 1 - Math.cos((u * Math.PI) / 2);
  E.easeOutSine = (u) => Math.sin((u * Math.PI) / 2);
  E.easeInOutSine = (u) => -(Math.cos(Math.PI * u) - 1) / 2;
  E.easeInExpo = (u) => (u <= 0 ? 0 : Math.pow(2, 10 * u - 10));
  E.easeOutExpo = (u) => (u >= 1 ? 1 : 1 - Math.pow(2, -10 * u));
  E.easeInOutExpo = (u) => (u <= 0 ? 0 : u >= 1 ? 1 : u < 0.5 ? Math.pow(2, 20 * u - 10) / 2 : (2 - Math.pow(2, -20 * u + 10)) / 2);
  E.easeInCirc = (u) => 1 - Math.sqrt(1 - u * u);
  E.easeOutCirc = (u) => Math.sqrt(1 - (u - 1) * (u - 1));
  E.easeInOutCirc = (u) => (u < 0.5 ? (1 - Math.sqrt(1 - 4 * u * u)) / 2 : (Math.sqrt(1 - Math.pow(-2 * u + 2, 2)) + 1) / 2);
  E.easeInBack = (u) => 2.70158 * u * u * u - 1.70158 * u * u;
  E.easeOutBack = (u) => 1 + 2.70158 * Math.pow(u - 1, 3) + 1.70158 * Math.pow(u - 1, 2);
  E.easeInOutBack = (u) => { const c = 1.70158 * 1.525;
    return u < 0.5 ? (Math.pow(2 * u, 2) * ((c + 1) * 2 * u - c)) / 2 : (Math.pow(2 * u - 2, 2) * ((c + 1) * (u * 2 - 2) + c) + 2) / 2; };

  // cubic-bezier(x1, y1, x2, y2), as in CSS: returns a function u → progress
  function bezier(x1, y1, x2, y2) {
    const bx = (s) => 3 * (1 - s) * (1 - s) * s * x1 + 3 * (1 - s) * s * s * x2 + s * s * s;
    const by = (s) => 3 * (1 - s) * (1 - s) * s * y1 + 3 * (1 - s) * s * s * y2 + s * s * s;
    return (u) => {
      if (u <= 0) return 0; if (u >= 1) return 1;
      let lo = 0, hi = 1;
      for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (bx(m) < u) lo = m; else hi = m; }
      return by((lo + hi) / 2);
    };
  }

  // damped spring (step response): returns a function of elapsed time in SECONDS → 0 … 1 (may overshoot 1)
  function spring({ stiffness = 170, damping = 26, mass = 1 } = {}) {
    const w0 = Math.sqrt(stiffness / mass), zeta = damping / (2 * Math.sqrt(stiffness * mass));
    return (t) => {
      if (t <= 0) return 0;
      if (zeta < 1) { const wd = w0 * Math.sqrt(1 - zeta * zeta);
        return 1 - Math.exp(-zeta * w0 * t) * (Math.cos(wd * t) + ((zeta * w0) / wd) * Math.sin(wd * t)); }
      return 1 - Math.exp(-w0 * t) * (1 + w0 * t);
    };
  }

  const toEase = (e) => (typeof e === "function" ? e : Array.isArray(e) ? bezier(...e) : E[e] || E.linear);

  // value animated between t0 and t1 (clamped outside); v0/v1 are numbers or arrays of numbers
  function anim(t, t0, t1, v0, v1, ease = "linear") {
    const u = t1 === t0 ? (t >= t1 ? 1 : 0) : clamp((t - t0) / (t1 - t0));
    const p = toEase(ease)(u);
    return Array.isArray(v0) ? v0.map((a, i) => lerp(a, v1[i], p)) : lerp(v0, v1, p);
  }

  // keyframe track: [[t, value, easingToNext?], …] sorted by t
  function track(t, keys) {
    if (t <= keys[0][0]) return keys[0][1];
    for (let i = 0; i < keys.length - 1; i++) {
      const [ta, va, ea] = keys[i], [tb, vb] = keys[i + 1];
      if (t <= tb) return anim(t, ta, tb, va, vb, ea || "linear");
    }
    return keys[keys.length - 1][1];
  }

  // camera: keyframes {t, zoom, tx, ty} such that screen = zoom × world + (tx, ty) (the output of `capy campath`).
  // The zoom is interpolated on a log scale, and so is the world point aimed at the center of the screen, with a monotone
  // cubic that goes through every key: speed varies continuously (no steps between two keys, which would
  // show in the motion blur) and the curve never overshoots between two keys. Returns {zoom, tx, ty, css}.
  function tangents(x, y) {
    const n = x.length, d = [], m = new Array(n).fill(0);
    for (let i = 0; i < n - 1; i++) d.push((y[i + 1] - y[i]) / (x[i + 1] - x[i]));
    if (n < 2) return m;
    m[0] = d[0]; m[n - 1] = d[n - 2];
    for (let i = 1; i < n - 1; i++) m[i] = d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2;
    for (let i = 0; i < n - 1; i++) {
      if (d[i] === 0) { m[i] = 0; m[i + 1] = 0; continue; }
      const a = m[i] / d[i], b = m[i + 1] / d[i], q = a * a + b * b;
      if (q > 9) { const tau = 3 / Math.sqrt(q); m[i] = tau * a * d[i]; m[i + 1] = tau * b * d[i]; }
    }
    return m;
  }
  function hermite(x, y, m, i, t) {
    const h = x[i + 1] - x[i], u = (t - x[i]) / h, u2 = u * u, u3 = u2 * u;
    return (2 * u3 - 3 * u2 + 1) * y[i] + (u3 - 2 * u2 + u) * h * m[i] + (-2 * u3 + 3 * u2) * y[i + 1] + (u3 - u2) * h * m[i + 1];
  }
  const camCache = new WeakMap();
  function camera(t, keys, width = 1920, height = 1080) {
    const cx = width / 2, cy = height / 2;
    let c = camCache.get(keys);
    if (!c) {
      const T = keys.map((k) => k.t);
      const ys = [keys.map((k) => Math.log(k.zoom)), keys.map((k) => (cx - k.tx) / k.zoom), keys.map((k) => (cy - k.ty) / k.zoom)];
      c = { T, ys, ms: ys.map((y) => tangents(T, y)) };
      camCache.set(keys, c);
    }
    const n = c.T.length;
    let v;
    if (t <= c.T[0] || n === 1) v = c.ys.map((y) => y[0]);
    else if (t >= c.T[n - 1]) v = c.ys.map((y) => y[n - 1]);
    else { let i = 0; while (i < n - 2 && t > c.T[i + 1]) i++; v = c.ys.map((y, s2) => hermite(c.T, y, c.ms[s2], i, t)); }
    const zoom = Math.exp(v[0]), tx = cx - zoom * v[1], ty = cy - zoom * v[2];
    return { zoom, tx, ty, css: `matrix(${zoom}, 0, 0, ${zoom}, ${tx}, ${ty})` };
  }

  // hasard reproductible
  function rand(seed) {
    let a = seed >>> 0;
    return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }

  // typewriter: text visible at time t, starting at t0, at `cps` characters per second
  const typewriter = (text, t, t0, cps) => text.slice(0, clamp(Math.floor((t - t0) * cps + 1e-6), 0, text.length));

  root.VR = { clamp, lerp, ease: E, bezier, spring, anim, track, camera, rand, typewriter, f: (frame, fps = 24) => frame / fps };
})(typeof window !== "undefined" ? window : globalThis);
