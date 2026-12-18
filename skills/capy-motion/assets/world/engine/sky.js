// The sky, drawn pixel by pixel: Earth, planets, orbits, stars, nebula, and the clouds one goes through. Flat inks and stepped light, as in the animal films.
const GLSL = `#version 300 es
precision highp float; precision highp sampler2D; out vec4 O; uniform float T; uniform vec2 C; uniform float R; uniform vec3 Lt;
#define PX (vec2(gl_FragCoord.x, 1080. - gl_FragCoord.y))
float h1(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float h3(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
float n2(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * f * (f * (f * 6. - 15.) + 10.); return mix(mix(h1(i), h1(i + vec2(1, 0)), f.x), mix(h1(i + vec2(0, 1)), h1(i + 1.), f.x), f.y); }
float n3(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(mix(h3(i), h3(i + vec3(1, 0, 0)), f.x), mix(h3(i + vec3(0, 1, 0)), h3(i + vec3(1, 1, 0)), f.x), f.y), mix(mix(h3(i + vec3(0, 0, 1)), h3(i + vec3(1, 0, 1)), f.x), mix(h3(i + vec3(0, 1, 1)), h3(i + 1.), f.x), f.y), f.z); }
const mat2 M2 = mat2(1.6, 1.2, -1.2, 1.6);
float f2(vec2 p, int k) { float a = .5, s = 0., w = 0.; for (int i = 0; i < k; i++) { s += a * n2(p); w += a; p = M2 * p + 7.3; a *= .5; } return s / w; }
float f3(vec3 p, int k) { float a = .5, s = 0., w = 0.; for (int i = 0; i < k; i++) { s += a * n3(p); w += a; p = p.yzx * 2.03 + 5.1; a *= .5; } return s / w; }
vec3 hx(int c) { return vec3(float((c >> 16) & 255), float((c >> 8) & 255), float(c & 255)) / 255.; }
float st(float e, float x) { float w = fwidth(x) * .75 + 1e-5; return smoothstep(e - w, e + w, x); }
`;
// trip.js, `globe`: sea (4 tones, deep to shore), land (4 tones, dark to light), sky (6 tones): the globe then takes the palette of the film
const PALETTE = (window.TRIP || {}).globe || {}, tones = (src, from, to) => (to ? from.reduce((s, c, i) => s.replaceAll("0x" + c, "0x" + to[i].slice(1).toUpperCase()), src) : src);
const recolor = (k) => { let s = FS[k]; if (k === "sky") s = tones(s, ["090D28", "13133C", "15163F", "1B1A4B", "231F58", "2E2768"], PALETTE.sky);
  if (k === "earth") { s = tones(s, ["1B5C93", "2471A6", "2F86B5", "439DC0"], PALETTE.sea); if (PALETTE.sea) s = tones(s, ["56B4C9", "8AD6D6"], [PALETTE.sea[3], PALETTE.sea[3]]);
    if (PALETTE.land) { const [a, b, c, d] = PALETTE.land.map((x) => `hx(0x${x.slice(1)})`); s = s.replace("vec3 c = mix(sea, ink, land);", `float lu = dot(ink, vec3(.3, .55, .15)); vec3 c = mix(sea, mix(mix(mix(${a}, ${b}, smoothstep(.50, .53, lu)), ${c}, smoothstep(.66, .69, lu)), ${d}, smoothstep(.86, .89, lu)), land);`); } }
  return s; };
const FS = {
  sky: `uniform float Z; uniform vec2 Off; void main() { vec2 p = (PX - 960.) / 1920.; vec3 c = mix(hx(0x090D28), hx(0x13133C), smoothstep(-.4, .5, p.y + p.x * .3)); float a = .5 + (Z - 1.) * .5; p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p * (1.5 - .55 * (Z - 1.)) + Off;
    float m = f2(p * vec2(2.4, 5.4) + 2.4 * f2(p * 2. + 9., 4), 6) + .40 - abs(p.y + .04) * 2.1;
    c = mix(c, hx(0x15163F), st(.60, m)); c = mix(c, hx(0x1B1A4B), st(.71, m)); c = mix(c, hx(0x231F58), st(.82, m)); c = mix(c, hx(0x2E2768), st(.93, m)); O = vec4(c, 1.); }`,
  earth: `uniform sampler2D Ink, Dat; uniform mat3 Rot; uniform float Cl, Night;
    vec2 uv(vec3 n) { return vec2(atan(n.x, n.z) / 6.2831853 + .5, acos(clamp(n.y, -1., 1.)) / 3.14159265); }
    float cloud(vec3 n, int k) { float la = n.y; float a = T * .010; vec3 p = vec3(n.x * cos(a) - n.z * sin(a), n.y, n.x * sin(a) + n.z * cos(a)); vec3 w = vec3(f3(p * 2.1 + 3., 3), f3(p * 2.1 + 19., 3), f3(p * 2.1 + 41., 3)) - .5;
      float band = .07 * cos(la * 9.5) + .05 * smoothstep(.55, .85, abs(la)); return f3(p * vec3(3.7, 7., 3.7) + w * 3.9, k) + band - .012; }
    void main() { vec2 d = (PX - C) / R; d.y = -d.y; float r2 = dot(d, d), r = sqrt(r2), aa = 1.2 / R; 
      // the air, in flat rings
      vec3 ld = normalize(Lt); float side = clamp(dot(normalize(vec3(d, .25)), ld) * .75 + .5, 0., 1.); float h = (r - 1.) * max(1., R / 430.) / .12;
      vec3 air = hx(0x6FC7F2); float g = .42 * (1. - smoothstep(.30, .36, h)) + .22 * (1. - smoothstep(.62, .70, h)) + .13 * (1. - smoothstep(.97, 1.07, h)); vec4 o = vec4(air, 1.) * g * side * smoothstep(3., 14., R);
      if (r < 1. + aa) { vec3 s = vec3(d, sqrt(max(0., 1. - r2))); vec3 n = Rot * s; vec2 u = uv(n); float lod = max(0., log2(8192. / 6.2831853 / R)); vec3 ink = textureLod(Ink, u, lod + .0).rgb; vec4 dt = textureLod(Dat, u, max(0., lod - 1.));
        float coast = (dt.r - .502) * 48.; // map pixels from the shore
        float soft = max(.35, 1304. / R * .8); float land = smoothstep(-soft, soft, coast);
        float dep = dt.g; vec3 sea = mix(hx(0x1B5C93), hx(0x2471A6), smoothstep(.42, .46, dep)); sea = mix(sea, hx(0x2F86B5), smoothstep(.58, .62, dep)); sea = mix(sea, hx(0x439DC0), smoothstep(.72, .76, dep));
        float near = smoothstep(-7. - soft, -6., coast); sea = mix(sea, hx(0x56B4C9), near * .75); sea = mix(sea, hx(0x8AD6D6), smoothstep(-2.4 - soft, -1.9, coast) * smoothstep(900., 1700., R) );
        float nl = dot(s, ld);
        vec3 c = mix(sea, ink, land);
        // a sheet of sun on the water
        vec3 hv = normalize(ld + vec3(0, 0, 1)); float sp = dot(s, hv) + (f3(n * 24., 3) - .5) * .012; c = mix(c, hx(0xBFEAF0), (1. - land) * (smoothstep(.986, .988, sp) * .25 + smoothstep(.9955, .9965, sp) * .4) * Cl);
        // clouds and the shadow they drop
        int ck = R > 1400. ? 7 : 6; vec3 sh = normalize(s + vec3(-ld.xy, 0.) * .012); float k0 = cloud(Rot * sh, ck - 1), k1 = cloud(n, ck); float e = .006 + .6 / R, tc = (1. - Cl) * .42; 
        c = mix(c, c * vec3(.52, .50, .68), smoothstep(.585 + tc - e, .585 + tc + e, k0) * .6); 
        vec3 cc = mix(hx(0xCFE0F2), hx(0xFFFDF6), smoothstep(.612 + tc - e, .612 + tc + e, k1 + (cloud(normalize(n - (Rot * vec3(ld.xy, 0.)) * .012), ck - 2) - k1) * -.9)); float ca = smoothstep(.59 + tc - e, .59 + tc + e, k1) * .95 + smoothstep(.565 - e, .565 + e, k1) * .0; c = mix(c, cc, ca);
        // light in steps, then the night with its real cities
        float wob = (f3(n * 5., 3) - .5) * .05, l = nl + wob; float q = smoothstep(-.02, .0, l) * .30 + smoothstep(.16, .18, l) * .28 + smoothstep(.40, .42, l) * .42; vec3 dk = c * vec3(.16, .17, .36) + vec3(.015, .015, .05); vec3 lit = mix(dk, c, q); lit = mix(lit, c * vec3(1.06, 1.05, 1.02) + .02, smoothstep(.80, .81, l));
        float city = smoothstep(.12, .75, dt.b) * (1. - ca * .8) * (1. - smoothstep(-.05, .02, l)) * land; lit += hx(0xFFC765) * city * 1.1 * Night;
        float rim = smoothstep(.40, .12, s.z); lit = mix(lit, air, (smoothstep(.36, .34, s.z) * .20 + smoothstep(.22, .20, s.z) * .26) * clamp(l * 1.6 + .35, 0., 1.));
        float cov = 1. - smoothstep(1. - aa, 1. + aa, r); o = mix(o, vec4(lit, 1.), cov); }
      O = o; }`,
  body: `uniform int K; uniform float Spin, Axis, Tilt, Seed; 
    void main() { vec2 d = (PX - C) / R; d.y = -d.y; float aa = 1.1 / R, r = length(d); vec4 o = vec4(0.); float ca = cos(Axis), sa = sin(Axis); vec2 q = vec2(d.x * ca + d.y * sa, -d.x * sa + d.y * ca); vec3 ld = normalize(Lt);
      bool ringed = K == 4; float rr = length(vec2(q.x, q.y / Tilt)); vec4 ring = vec4(0.);
      if (ringed) { float a = smoothstep(1.28, 1.28 + aa * 3., rr) * (1. - smoothstep(2.28, 2.28 + aa * 3., rr)); float gap = smoothstep(1.94, 1.95, rr) * (1. - smoothstep(2.03, 2.04, rr)); float b = sin(rr * 46.) * .5 + .5; vec3 rc = mix(hx(0xC79A63), hx(0xF3DCA8), smoothstep(.4, .6, b)); rc = mix(rc, hx(0x9A7355), 1. - smoothstep(1.50, 1.52, rr)); 
        vec2 sd = normalize(ld.xy + 1e-4), perp = vec2(-sd.y, sd.x); float shd = (1. - smoothstep(.93, 1.0, abs(dot(d, perp)))) * step(dot(d, sd), 0.); rc *= mix(1., .34, shd * smoothstep(1., 1.02, r)); ring = vec4(rc, 1.) * a * (1. - gap * .85) * .96; }
      if (r < 1. + aa) { vec3 s = vec3(q, sqrt(max(0., 1. - r * r))); vec3 sv = vec3(d, s.z); float ct = cos(.0), l = dot(sv, ld); vec3 n = vec3(s.x * cos(Spin) + s.z * sin(Spin), s.y, -s.x * sin(Spin) + s.z * cos(Spin)); vec3 c;
        float f = f3(n * 2.6 + Seed, 5), e = .012 + aa;
        if (K == 0) { c = mix(hx(0xB9B4BE), hx(0xDAD5D6), smoothstep(.47 - e, .47 + e, f)); c = mix(c, hx(0x8E8798), smoothstep(.56 - e, .56 + e, f3(n * 1.5 + Seed + 4., 4))); for (int i = 0; i < 12; i++) { vec3 k = normalize(vec3(h1(vec2(float(i), Seed)), h1(vec2(float(i), Seed + 1.)), h1(vec2(float(i), Seed + 2.))) - .5); float cr = .05 + .13 * h1(vec2(float(i), Seed + 3.)) * h1(vec2(float(i), Seed + 5.)), dd = distance(n, k); c = mix(c, hx(0xEDE8E4), smoothstep(cr * 1.25 + aa, cr * 1.25, dd)); c = mix(c, hx(0x9A93A2), smoothstep(cr + aa, cr, dd)); } }
        else if (K == 1) { float b = f3(vec3(n.x * 1.2, n.y * 5. + f * 1.5, n.z * 1.2) + Seed, 4); c = mix(hx(0xE9B866), hx(0xF8DC9B), smoothstep(.46 - e, .46 + e, b)); c = mix(c, hx(0xD4904C), smoothstep(.58 - e, .58 + e, b)); }
        else if (K == 2) { c = mix(hx(0xC9552F), hx(0xE58A4E), smoothstep(.50 - e, .50 + e, f)); c = mix(c, hx(0x8A3328), smoothstep(.57 - e, .57 + e, f3(n * 1.9 + Seed + 8., 5))); c = mix(c, hx(0xFFF4E8), smoothstep(.93 - e, .93 + e, abs(n.y) + (f - .5) * .1)); }
        else if (K == 3) { float y = n.y + (f3(vec3(n.x, n.y * 4., n.z) * 5. + Seed, 4) - .5) * .05, b = sin(y * 17. + .6) * .5 + .5; c = mix(hx(0xF4DDB4), hx(0xC98455), smoothstep(.52, .58, b)); c = mix(c, hx(0x9C5340), smoothstep(.86, .9, b) * step(abs(y), .6)); c = mix(c, hx(0xB98D78), smoothstep(.72, .74, abs(y))); vec3 k = normalize(vec3(.75, -.36, .55)); vec3 w = (n - k) * vec3(1., 1.9, 1.); float g = length(w); c = mix(c, hx(0xF9E7C6), smoothstep(.30 + e, .30, g)); c = mix(c, hx(0xD0553A), smoothstep(.23 + e, .23, g)); }
        else if (K == 4) { float y = n.y + (f - .5) * .03, b = sin(y * 15.) * .5 + .5; c = mix(hx(0xF2D79E), hx(0xDDB272), smoothstep(.55, .6, b)); c = mix(c, hx(0xC4935B), smoothstep(.80, .82, abs(y))); }
        else if (K == 5) { c = mix(hx(0x8FDADF), hx(0xB7EDE9), smoothstep(.1, .14, sin(n.y * 7. + 1.) * .5)); }
        else { c = mix(hx(0x3668D8), hx(0x4C86EA), smoothstep(.48, .52, sin(n.y * 9. + f * 3.) * .5 + .5)); c = mix(c, hx(0x24419F), smoothstep(.24 + e, .24, length((n - normalize(vec3(.5, -.35, .8))) * vec3(1., 1.8, 1.)))); c = mix(c, hx(0xE4F2FF), smoothstep(.60, .62, f3(n * vec3(2., 9., 2.) + Seed, 4))); }
        float qn = smoothstep(-.03, .0 + aa, l) * .34 + smoothstep(.22 - aa, .25 + aa, l) * .30 + smoothstep(.5 - aa, .53 + aa, l) * .36; c = mix(c * vec3(.40, .36, .58) + vec3(.02, .015, .07), c, qn); if (ringed) { float sy = (q.y - .0) / Tilt; c *= 1. - .35 * smoothstep(.03, .0, abs(q.y + .13)) * step(.0, l); }
        o = vec4(c, 1.) * (1. - smoothstep(1. - aa, 1. + aa, r)); }
      if (ringed) { o = (q.y < 0. || r > 1.) ? ring + o * (1. - ring.a) : o; }
      O = o; }`,
  sun: `void main() { vec2 d = (PX - C) / R; d.y = -d.y; float r = length(d), a = atan(d.y, d.x), aa = 1.1 / R; vec4 o = vec4(0.); float ray = n2(vec2(a * 5. + 20., T * .5)) * .5 + n2(vec2(a * 13. + 60., T * .9)) * .25; if (d.x < 0. ) { float a2 = a < 0. ? a + 6.2831853 : a; }
      float co = f2(normalize(d) * 2.6 + vec2(T * .22, -T * .17), 4) * .9; 
      o += vec4(hx(0xFF9A3C), .15) * .09 * (1. - smoothstep(4.6, 4.8, r)); o += vec4(hx(0xFFAF45), .3) * .15 * (1. - smoothstep(2.9, 3., r + (co - .45) * .9)); o += vec4(hx(0xFFC85E), 1.) * .30 * (1. - smoothstep(1.85, 1.9, r + (co - .45) * .9)); o += vec4(hx(0xFFDD86), 1.) * .5 * (1. - smoothstep(1.32, 1.35, r + (co - .45) * .5));
      if (r < 1. + aa) { vec3 s = vec3(d, sqrt(max(0., 1. - r * r))); vec3 n = vec3(s.x * cos(T * .15) + s.z * sin(T * .15), s.y, -s.x * sin(T * .15) + s.z * cos(T * .15)); float f = f3(n * 5. + T * .12, 4); vec3 c = mix(hx(0xFFC24A), hx(0xFFE08A), smoothstep(.46, .48, f)); c = mix(c, hx(0xFFF6D4), smoothstep(.56, .58, f)); c = mix(c, hx(0xFF9A38), smoothstep(.42, .38, s.z) * .7); o = mix(o, vec4(c, 1.), 1. - smoothstep(1. - aa, 1. + aa, r)); }
      float fade = 1.; O = o * fade; }`,
  orbits: `uniform vec4 Orb[10]; uniform vec4 Inf[10]; uniform vec3 Col[10]; uniform vec2 Cen[10]; uniform float Px, S, Az; // Orb: a, e, perihelion, planet angle; Inf: alpha, trail, width
    void main() { vec2 p = PX - C; p.y = -p.y / S; p *= Px; float c0 = cos(-Az), s0 = sin(-Az); vec4 o = vec4(0.); for (int i = 0; i < 10; i++) { if (Inf[i].x <= .003) continue; vec4 b = Orb[i]; vec2 q = p - Cen[i]; float w = b.z, x = q.x * cos(w) + q.y * sin(w), y = -q.x * sin(w) + q.y * cos(w); vec2 u = vec2((x + b.x * b.y) / b.x, y / (b.x * sqrt(1. - b.y * b.y))); float f = length(u) - 1.; vec2 g = vec2(dFdx(f), dFdy(f)); float gl = length(g); if (abs(f) > .3) continue; float dd = abs(f) / max(gl, 1e-9); float an = atan(q.y, q.x), bk = mod(b.w - an, 6.2831853) / 6.2831853; float tr = .28 + .72 * pow(1. - bk, 2.6); float wd = Inf[i].z * (.75 + .5 * pow(1. - bk, 4.)); float a = (1. - smoothstep(wd * .5 - .4, wd * .5 + .7, dd)) * tr * Inf[i].x; o = vec4(Col[i], 1.) * a + o * (1. - a); } O = o; }`,
  nebula: `uniform float A, Z; uniform vec2 Pan;
    float rid(vec2 p, int k) { float a = .5, s = 0., w = 0.; for (int i = 0; i < k; i++) { float v = 1. - abs(2. * n2(p) - 1.); s += a * v * v; w += a; p = M2 * p + 3.1; a *= .52; } return s / w; }
    vec2 wp(vec2 p, float s, float k) { return (vec2(f2(p + s, 4), f2(p + s + 31.7, 4)) - .5) * k; }
    float stp(float x, float k) { float f = x * k, i = floor(f); return (i + smoothstep(.36, .64, fract(f))) / k; }
    void main() { vec2 p0 = (PX - vec2(960., 540.)) / 1080.; p0.y = -p0.y; float t = T * .05; vec2 core = vec2(.16, .05);
      vec3 c = mix(hx(0x070A22), hx(0x12123C), smoothstep(-.7, .7, p0.y + p0.x * .4));
      // three sheets of gas, from the far veil to the bright wall around the young stars
      for (int i = 0; i < 3; i++) { float fi = float(i); vec2 p = (p0 + Pan * (.7 + fi * .2)) / pow(Z, .86 + fi * .14) - core; vec2 a = p + wp(p * 1.3 + t * .35, 3. + fi * 7., .62) + wp(p * 3.4 - t * .5, 13. + fi * 5., .20); a = mat2(.89, .45, -.45, .89) * a;
        float rr = length(a * vec2(1.0, 1.32) - vec2(.0, .04 * fi)); float ang = atan(a.y, a.x), wing = .84 + .22 * cos(ang * 2. - .5) + .10 * cos(ang * 3. + 1.2);
        float env = exp(-pow(rr / (wing * (1.02 - fi * .29)), 2.1) * 1.7); vec2 fl = p * 1.9 + wp(p * 1.9 + t * .4, 41. + fi * 3., 1.15); float fil = rid(fl, Z > 1.4 ? 8 : 6), soft = f2(fl * .8 + 5., 5);
        vec2 to = normalize(-a + 1e-4) * .030; float fil2 = rid(fl + to * 1.9, Z > 1.4 ? 7 : 5); float rel = clamp((fil - fil2) * 2.8, -.6, .6);
        float I = env * (.28 + .72 * fil + .62 * (soft - .42)) * 1.28; I = mix(I, stp(I, 11.), .62); float lit = exp(-rr * (2.0 - fi * .3));
        vec3 k0 = i == 0 ? hx(0x2B1F78) : i == 1 ? hx(0x8E2A86) : hx(0xE2506A), k1 = i == 0 ? hx(0x6A2F9E) : i == 1 ? hx(0xE4567C) : hx(0xFF9E5A), k2 = i == 0 ? hx(0x2E86B8) : i == 1 ? hx(0xFF9460) : hx(0xFFE2A0);
        vec3 k = mix(k0, k1, smoothstep(.12, .48, I)); k = mix(k, k2, smoothstep(.46, 1.02, I + lit * .20)); k *= 1. + rel * .75; float al = smoothstep(.03, .42, I) * (i == 0 ? .95 : .9); c = mix(c, k, al); 
        if (i == 1) { vec2 b = p * 1.6 + wp(p * 1.4 - t * .3, 77., 1.2); float o3 = rid(b, 5) * smoothstep(.95, .25, length(p * vec2(1., 1.2) + vec2(.10, .10))) * smoothstep(.02, .32, length(p)); o3 = mix(o3, stp(o3, 9.), .6); c = 1. - (1. - c) * (1. - hx(0x38C6C8) * o3 * .62); } }
      // the heart
      vec2 q = (p0 + Pan) / Z - core; float hr = length(q + wp(q * 5., 91., .10)); c = 1. - (1. - c) * (1. - hx(0xFFD08A) * (.42 * exp(-hr * hr * 60.) + .16 * exp(-hr * 6.))); 
      // cold dust in front: a bay that bites into the light, ragged pillars; the side that faces the stars glows
      for (int i = 0; i < 2; i++) { float fi = float(i); vec2 p = (p0 + Pan * (1.25 + fi * .4)) / pow(Z, 1.12 + fi * .2) - core; vec2 u = p * (1.5 + fi * .5) + wp(p * 1.7 + t * .2, 55. + fi * 9., .95), to = normalize(-p + 1e-4) * .05; float bay = i == 0 ? .50 * exp(-pow(length((p - vec2(-.30, .30)) * mat2(.77, -.64, .64, .77) * vec2(1.1, 3.0)) / .30, 2.)) : 0.;
        float r1 = length(p * vec2(.82, 1.15)), b = bay + (i == 0 ? -.07 : -.10) + smoothstep(.55, 1.25, r1) * (.20 + fi * .12) - .3 * exp(-r1 * r1 * 14.); float f = f2(u, 6) * .75 + rid(u * 1.3, 4) * .25 - .46 + b, g = f2(u + to, 5) * .75 + rid((u + to) * 1.3, 3) * .25 - .46 + b; float m = smoothstep(.02, .13, f), edge = smoothstep(.0, .06, f - g) * smoothstep(.02, .08, f) * (1. - smoothstep(.12, .24, f)); vec3 k = mix(hx(0x2A1240), hx(0x0B0A24), smoothstep(.08, .3, f)); k = mix(k, hx(0xFF9A70), edge * .85 * exp(-r1 * 1.3)); c = mix(c, k, m * (.94 - fi * .04)); }
      O = vec4(c, 1.) * A; }`,
  pts: `in vec4 vc; in float vs; void main() { vec2 d = (gl_PointCoord - .5) * 2.; float r = length(d), px = 2. / vs; float core = vs < 7. ? 1. - smoothstep(1. - px * 1.4, 1., r) : 0.; if (vs >= 7.) { float k = .16; core = 1. - smoothstep(k - px, k + px, r); core = max(core, .30 * (1. - smoothstep(.34, .34 + px, r))); core = max(core, .13 * (1. - smoothstep(.62, .62 + px, r))); float sp = max(0., 1. - abs(d.x) * abs(d.y) * 260. - r); core = max(core, sp * sp * .9); } O = vec4(vc.rgb, 1.) * vc.a * core; }`,
};
function Cosmos(cv) { const g = cv.getContext("webgl2", { preserveDrawingBuffer: true, antialias: false, premultipliedAlpha: true, alpha: true }); if (!g) throw new Error("WebGL2 is missing"); const sh = (t, s) => { const o = g.createShader(t); g.shaderSource(o, s); g.compileShader(o); if (!g.getShaderParameter(o, g.COMPILE_STATUS)) { const m = g.getShaderInfoLog(o); console.error(m); throw new Error(m); } return o; };
  const VS = "#version 300 es\nvoid main(){vec2 v=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(v*2.-1.,0,1);}", VP = "#version 300 es\nlayout(location=0) in vec3 a;layout(location=1) in vec4 c;out vec4 vc;out float vs;void main(){gl_Position=vec4(a.x/960.-1.,1.-a.y/540.,0,1);gl_PointSize=a.z;vs=a.z;vc=c;}";
  const P = {}, prog = (k) => P[k] || (P[k] = (() => { const p = g.createProgram(); g.attachShader(p, sh(g.VERTEX_SHADER, k === "pts" ? VP : VS)); g.attachShader(p, sh(g.FRAGMENT_SHADER, GLSL + recolor(k))); g.linkProgram(p); if (!g.getProgramParameter(p, g.LINK_STATUS)) throw new Error(g.getProgramInfoLog(p)); p.u = {}; return p; })());
  const vao = g.createVertexArray(), va = g.createVertexArray(), vb = g.createBuffer(); g.bindVertexArray(va); g.bindBuffer(g.ARRAY_BUFFER, vb); g.enableVertexAttribArray(0); g.enableVertexAttribArray(1); g.vertexAttribPointer(0, 3, g.FLOAT, false, 28, 0); g.vertexAttribPointer(1, 4, g.FLOAT, false, 28, 12); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA);
  const set = (p, U) => { for (const k in U) { const v = U[k], l = k in p.u ? p.u[k] : (p.u[k] = g.getUniformLocation(p, k)); if (!l) continue; if (k === "K" && p === P.body) g.uniform1i(l, v); else if (k === "Ink" || k === "Dat") g.uniform1i(l, v); else if (typeof v === "number") g.uniform1f(l, v); else if (k === "Rot") g.uniformMatrix3fv(l, false, v); else if (k === "Orb" || k === "Inf") g.uniform4fv(l, v); else if (k === "Col") g.uniform3fv(l, v); else if (k === "Cen") g.uniform2fv(l, v); else g["uniform" + v.length + "f"](l, ...v); } };
  const draw = (k, U, box) => { const p = prog(k); g.useProgram(p); g.bindVertexArray(vao); set(p, U); if (box) { const x = Math.max(0, Math.floor(box[0])), y = Math.max(0, Math.floor(box[1])), x2 = Math.min(1920, Math.ceil(box[2])), y2 = Math.min(1080, Math.ceil(box[3])); if (x2 <= x || y2 <= y) return; g.enable(g.SCISSOR_TEST); g.scissor(x, 1080 - y2, x2 - x, y2 - y); } g.drawArrays(g.TRIANGLES, 0, 3); g.disable(g.SCISSOR_TEST); };
  const points = (a) => { if (!a.length) return; const p = prog("pts"); g.useProgram(p); g.bindVertexArray(va); g.bindBuffer(g.ARRAY_BUFFER, vb); g.bufferData(g.ARRAY_BUFFER, new Float32Array(a), g.STREAM_DRAW); g.drawArrays(g.POINTS, 0, a.length / 7); };
  const tex = (unit, src, mip) => new Promise((ok, ko) => { const i = new Image(); i.onload = () => { g.activeTexture(g.TEXTURE0 + unit); g.bindTexture(g.TEXTURE_2D, g.createTexture()); g.pixelStorei(g.UNPACK_COLORSPACE_CONVERSION_WEBGL, g.NONE); g.texImage2D(g.TEXTURE_2D, 0, g.RGB, g.RGB, g.UNSIGNED_BYTE, i); g.generateMipmap(g.TEXTURE_2D); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR_MIPMAP_LINEAR); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_S, g.REPEAT); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE); ok(); }; i.onerror = ko; i.src = src; });
  return { g, draw, points, clear: () => { g.clearColor(0, 0, 0, 0); g.clear(g.COLOR_BUFFER_BIT); }, map: () => Promise.all([tex(0, EARTHMAP.ink), tex(1, EARTHMAP.data)]), flush: () => { const x = new Uint8Array(4); g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, x); } }; }
