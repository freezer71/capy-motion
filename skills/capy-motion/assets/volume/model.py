import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from sculpt import *
bpy.ops.wm.read_factory_settings(use_empty=True)
RES = .03
SKIN = material("skin", "#D9976E", .46, .35, (34, .035), zones=[(V(s * .98, -1.35, 8.55), .78, "#D4543F", .5) for s in (-1, 1)] + [(V(0, -1.98, 8.82), .34, "#D4543F", .45)] + [(V(s * 1.95, 0, 8.95), .5, "#D4543F", .4) for s in (-1, 1)] + [(V(0, -1.62, 8.0), .3, "#B8402F", .3)])
LID = material("lid", "#D9976E", .46, .35); HAIR = material("hair", "#3A1C12", .42, 0, (14, .12)); TOP = material("top", "#F3E9D2", .85, 0, (60, .25), stripes=("#2B4C7E", .42, .42)); PANTS = material("pants", "#C8512F", .85, 0, (60, .3)); LEATHER = material("shoe", "#F2B632", .5, 0, (30, .1)); SOLE = material("sole", "#F4EFE4", .6)
WHITE = material("eye", "#FBF6EF", .12, .1, None, 1); IRIS = material("iris", "#5A3218", .2, 0, None, 1); BLACK = material("pupil", "#080504", .08, 0, None, 1); MOUTH = material("mouth", "#5E1A1C", .4); TOOTH = material("tooth", "#FFF8EC", .25, .2)
# ---------- the head ----------
E = V(.72, -1.13, 9.14); RO = .55; TONGUE = material("tongue", "#D0605A", .35, .3)
def head(o=.2, w=.56, k=.2, zb=8.22):
    t = Clay((-2.5, -2.4, 6.6), (2.5, 2.2, 11.4), RES)
    t.d = t.ball((0, .12, 9.45), (1.78, 1.72, 1.62)); t.add(t.ball((0, -.3, 8.55), (1.5, 1.28, 1.0)), .9); t.add(t.ball((0, -1.05, 7.98 - .45 * max(0, o - .12)), (.55, .45, .34)), .6)
    for s in (-1, 1): t.add(t.ball((s * .95, -.98, 8.5), (.6, .52, .5)), .7)
    for s in (-1, 1): t.carve(t.ball((s * .68, -1.72, 9.16), (.5, .42, .42)), .35)
    t.add(t.limb((0, -1.5, 9.2), (0, -1.78, 8.86), .1, .17), .3); t.add(t.ball((0, -1.84, 8.82), (.2, .18, .165)), .12)
    for s in (-1, 1): t.add(t.ball((s * .15, -1.72, 8.76), (.11, .12, .1)), .1); t.carve(t.ball((s * .085, -1.86, 8.67), (.05, .07, .04)), .05)
    for s in (-1, 1): # eyelids: a shell around the eye, opened into an almond
        c = E * V(s, 1, 1); r = np.sqrt((t.X - c[0])**2 + (t.Y - c[1])**2 + (t.Z - c[2])**2); shell = np.maximum(r - (RO + .03 + .045 * np.clip((t.Z - c[2]) / .25 + .5, 0, 1)), (RO + .01) - r); t.add(np.maximum(shell, t.Y - c[1] - .25), .3)
        dx = (t.X - c[0]) / .54; upper = .315 * (1 - dx * dx) + .05 * dx * s; lower = -.3 * (1 - dx * dx) + .05 * dx * s; slit = np.maximum.reduce([(t.Z - c[2]) - upper, lower - (t.Z - c[2]), np.abs(t.X - c[0]) - .51, t.Y - c[1] + .0]); t.carve(np.maximum(slit, r - .8), .05)
    for s in (-1, 1): # ears
        t.add(t.ball((s * 1.82, .12, 8.98), (.17, .3, .42)), .18); t.carve(t.ball((s * 1.99, .0, 9.02), (.1, .17, .27)), .1); t.add(t.ball((s * 1.86, -.12, 8.93), (.08, .07, .1)), .08)
    # the mouth: a real opening, lips, corners
    rd = max(0, (.5 - w) / .3); fwd = .16 * rd; arc = [V(x, -1.5 - fwd - .13 * (1 - (x / w)**2), zb + k * (x / w)**2) for x in np.linspace(-w, w, 13)]
    t.add(t.tube([p + V(0, .02, .07 + .03 * rd) for p in arc], [.05 + .035 * (1 - abs(i - 6) / 6) for i in range(13)]), .13); t.add(t.tube([p + V(0, .02, -o * (1 - (p[0] / w)**2) - .03 - .03 * rd) for p in arc], [.05 + .06 * (1 - abs(i - 6) / 6) for i in range(13)]), .14)
    xm = t.X / w; hb = zb + k * xm**2; hole = np.maximum.reduce([t.Z - hb - .015, (hb - o * np.maximum(1 - xm**2, 0)**.7) - t.Z - .012, np.abs(t.X) - w * .9, t.Y + 1.02 + .3 * (o < .04)]); (t.carve(hole, .06 + .03 * min(1, o / .2)) if o > .05 else t.carve(t.tube([p + V(0, -.05, -.0) for p in arc], [.012 + .034 * math.sin(math.pi * i / 12)**.5 for i in range(13)]), .07))
    t.add(t.limb((0, .25, 8.2), (0, .3, 6.5), .52, .55), .35); t.mesh("head", SKIN, smooth=5)
    b = Clay((-.8, -1.7, 7.5), (.8, -.6, 8.7), RES); b.d = b.ball((0, -1.0, zb - .04 - o * .3), (max(.3, w + .06), .42, .16 + o * .75)); b.mesh("mouth_inside", MOUTH)
    if o > .07: b.d = np.maximum.reduce([b.ball((0, -1.08, zb + .04), (w * .92, .42, .2)), -(b.Z - (zb - .06 - .02 * o + k * (b.X / w)**2)), b.Y + 1.2]); b.mesh("teeth", TOOTH); b.d = b.ball((0, -1.18, zb - o * .95 - .03), (w * .55, .25, .12)); b.mesh("tongue", TONGUE)
def sphere(name, c, r, mat, scale=(1, 1, 1)): bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=r, location=c); o = bpy.context.object; o.name = name; o.scale = scale; o.data.materials.append(mat); o.data.shade_smooth(); return o
GAZE = V(.1, -1, .03) / np.linalg.norm(V(.1, -1, .03))
GAZE0 = V(0, -1, 0)
for s in (-1, 1):
    c = E * V(s, 1, 1); sphere("eye", c, RO, eye_material("eye", c, GAZE0, .72, "#B06A2C", "#5A2E14")); u = V(-.16, -1, .27); sphere("glint", c + u / np.linalg.norm(u) * (RO + .004), .05, material("glint", "#FFFFFF", .1, 0, None, 1))
    for name, sg in (("upperlid", 1), ("lowerlid", -1)): # a half shell under the sculpted eyelid, which rotates to blink
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=48, radius=RO + (.026 if sg > 0 else .012), location=c); o_ = bpy.context.object; o_.name = name; bm = o_.data; P_ = np.array([v.co for v in bm.vertices]); import bmesh; B_ = bmesh.new(); B_.from_mesh(bm); bmesh.ops.delete(B_, geom=[v for v in B_.verts if v.co.z * sg < -.001], context="VERTS"); B_.to_mesh(bm); B_.free(); o_.data.materials.append(LID); o_.data.shade_smooth()
s_ = Clay((-1.5, -2.1, 9.4), (1.5, -.9, 10.4), RES * .7) # eyebrows: strands lying flat
for s in (-1, 1): s_.add(s_.tube(curve([(s * .4, -1.6, 9.95), (s * .72, -1.54, 10.07), (s * 1.1, -1.28, 9.96)]), list(np.interp(np.linspace(0, 1, 19), [0, .3, 1], [.045, .062, .02]))), .04)
s_.mesh("brows", HAIR)
for s in (-1, 1): # upper lashes: a line that follows the eyelid
    k = Clay((s * .72 - .66, -1.95, 9.0), (s * .72 + .66, -1.0, 9.75), .018); P = []
    for u in np.linspace(-.5, .5, 13): z = .315 * (1 - (u / .54)**2) + .05 * u / .54 * s; y = -math.sqrt(max((RO + .07)**2 - u * u - z * z, .01)); P.append(E * V(s, 1, 1) + V(u, y, z))
    k.d = k.tube(P, [.012 + .02 * math.sin(math.pi * i / 12)**.6 for i in range(13)]); k.mesh("lashes", HAIR, smooth=1)
# ---------- the hair: a cap, then strands that start from the crown ----------
h = Clay((-2.7, -2.5, 7.6), (2.7, 2.6, 12.2), RES * 1.15); cap = h.ball((0, .2, 9.62), (1.84, 1.79, 1.66)); front = h.Y + .62 - .62 * (h.Z - 9.6); h.d = -smin(-cap, -np.maximum(-(h.Z - 8.35 - .5 * np.clip(-h.Y, 0, 2)), -front - .05), .1); rng = np.random.default_rng(5)
crown = V(.45, .55, 11.2)
def strand(P, r): n = len(curve(P)); h.add(h.tube(curve(P), [r * (.55 + .6 * math.sin(math.pi * min(1, u * 1.35 + .12))) * (1 - u**3 * .93) for u in np.linspace(0, 1, n)], .03), .07)
def scalp(az, el, r=1.0): return V(0, .2, 9.62) + V(math.sin(az) * math.cos(el) * 1.9, -math.cos(az) * math.cos(el) * 1.84, math.sin(el) * 1.68) * r
for i, az in enumerate(np.linspace(-1.25, 1.2, 9)): e = .46 + .1 * math.sin(i * 2.3) + .12 * abs(az); strand([crown * .55 + scalp(az * .5, 1.25, 1.06) * .45, scalp(az * .85 - .1, .95, 1.13), scalp(az - .06, .66, 1.12), scalp(az + .16, e - .08, 1.05)], .31)
for k, (el, n, r) in enumerate([(-.3, 13, .27), (-.05, 13, .31), (.28, 12, .34), (.62, 10, .35)]):
    for j in range(n): az = math.pi * (.36 if k else .43) + (2 * math.pi - 2 * math.pi * (.36 if k else .43)) * (j + .5 * (k % 2)) / (n - 1) + rng.uniform(-.06, .06); strand([scalp(az - .25, min(1.4, el + .75), 1.04), scalp(az - .08, el + .4, 1.1), scalp(az, el, 1.1), scalp(az + .1, el - .3 + rng.uniform(-.08, .05), 1.06)], r)
for a, b_, r in [((.5, .3, 11.2), (-.5, -.5, 12.0), .26), ((.4, .6, 11.2), (.9, .1, 12.0), .22), ((.3, .9, 11.1), (-.3, 1.3, 11.9), .2)]: a, b_ = V(*a), V(*b_); strand([a, (a + b_) / 2 + V(.15, 0, .28), b_], r)
h.mesh("hair", HAIR)
# ---------- the body ----------
P = dict(shoulder=V(1.0, .2, 6.25), pelvis=V(0, .1, 3.5)); ARMS = {s: [V(s * 1.0, .2, 6.2), V(s * 1.92, .26, 5.18), V(s * 2.66, .12, 4.22)] for s in (-1, 1)}; LEGS = {s: [V(s * .5, .1, 3.3), V(s * .58, -.02, 1.95), V(s * .64, .1, .62)] for s in (-1, 1)}
c = Clay((-3.9, -1.5, .3), (3.9, 1.5, 7.6), RES * 1.1); c.d = c.limb((0, .1, 3.5), (0, .18, 4.6), .86, .84); c.add(c.limb((0, .18, 4.6), (0, .22, 6.0), .84, .74), .4); c.add(c.limb((-.7, .22, 6.2), (.7, .22, 6.2), .42, .42), .5); c.add(c.limb((0, .25, 6.3), (0, .28, 7.4), .5, .5), .4)
for s in (-1, 1): a, b1, d1 = ARMS[s]; c.add(c.limb(a, b1, .4, .31), .35); c.add(c.limb(b1, d1, .31, .22), .12); a, b1, d1 = LEGS[s]; c.add(c.limb(a, b1, .56, .4), .3); c.add(c.limb(b1, d1, .4, .27), .15); c.add(c.ball(b1 + V(0, -.3, .03), (.22, .15, .24)), .25); c.add(c.ball((b1 + d1) / 2 + V(0, .16, .25), (.3, .26, .5)), .3)
FINGERS, PALM = {1: [], -1: []}, {}
def hand(s, wrist, axis, palm, spread, curls): # axis: towards the fingers; palm: where the palm faces
    f = axis / np.linalg.norm(axis); n = palm - f * (palm @ f); n /= np.linalg.norm(n); lat = np.cross(f, n) * s; g = c; m = wrist + f * .42
    for u in (-.16, 0, .16): g.add(g.limb(wrist + f * .12 + lat * u * .7, m + f * .12 + lat * u * 1.15, .17, .165), .16)
    for i in range(4):
        u = (i - 1.5) / 1.5; b0 = m + f * (.2 - .05 * u * u) + lat * u * .265; L = [.3, .34, .33, .25][i]; d = f + lat * u * spread; d /= np.linalg.norm(d); pts = [b0]; ang = 0
        for q, l in enumerate((L, L * .75, L * .55)): ang += curls[q]; pts.append(pts[-1] + (d * math.cos(ang) + n * math.sin(ang)) * l)
        g.add(g.tube(pts, [.1, .094, .087, .074], .05), .05); FINGERS[s].append(pts)
    b0 = wrist + f * .2 - lat * .2; d = (-lat * .95 + f * .75 + n * .35); d /= np.linalg.norm(d); g.add(g.tube([b0, b0 + d * .3, b0 + d * .52 + f * .06, b0 + d * .68 + f * .16], [.15, .12, .105, .085], .06), .1); FINGERS[s].append([b0, b0 + d * .3, b0 + d * .52 + f * .06, b0 + d * .68 + f * .16]); PALM[s] = (f, n, lat)
[hand(q, ARMS[q][2], V(q * .62, -.12, -.78), V(-q * .75, -.12, -.62), .55, (.12, .2, .2)) for q in (-1, 1)]; c.d = np.maximum(c.d, 1.0 - c.Z); c.mesh("body", SKIN)
# ---------- the clothes: the body, a little wider, hollowed, with a thickness and folds ----------
def folds(g, a, f): return a * (np.sin(g.X * f + 1.7 * np.sin(g.Z * 1.9)) * np.sin(g.Z * f * .55 + g.Y * 2.1) + .5 * np.sin(g.Z * f * 1.3 + g.X * 3))
def hollow(g, e): return np.maximum(g.d, -(g.d + e))
v = Clay((-2.7, -1.5, 3.0), (2.7, 1.7, 7.4), RES); v.d = v.limb((0, .1, 3.3), (0, .2, 4.8), 1.24, 1.04); v.add(v.limb((0, .2, 4.8), (0, .22, 6.1), 1.0, .86), .4); v.add(v.limb((-.75, .22, 6.22), (.75, .22, 6.22), .55, .55), .4)
for s in (-1, 1): a, b1, _ = ARMS[s]; m = a + (b1 - a) * .78; w = (b1 - a) / np.linalg.norm(b1 - a); v.add(np.maximum(v.limb(a, b1, .56, .56), (v.X - m[0]) * w[0] + (v.Y - m[1]) * w[1] + (v.Z - m[2]) * w[2]), .3); cut = (v.X - m[0]) * w[0] + (v.Y - m[1]) * w[1] + (v.Z - m[2]) * w[2]; SL = globals().setdefault("SLEEVES", []); SL.append((s, np.maximum(v.limb(a, b1 + w, .47, .47), -(cut + .5))))
v.d += folds(v, .022, 4.2); v.d = hollow(v, .1);
for s, hole_ in SLEEVES: v.d = np.maximum(v.d, -hole_)
v.d = np.maximum(v.d, 3.42 + .05 * np.sin(v.X * 4) - v.Z); collar = np.sqrt(v.X**2 + (v.Y - .22)**2) - .66; v.d = np.maximum(v.d, -np.maximum(collar, 6.45 - v.Z)); v.add(np.sqrt((np.sqrt(v.X**2 + (v.Y - .2)**2) - .66)**2 + (v.Z - 6.72 - .12 * (v.Y - .2))**2) - .1, .16); v.mesh("top", TOP)
p = Clay((-1.9, -1.5, 1.6), (1.9, 1.6, 4.4), RES); p.d = p.limb((0, .1, 3.45), (0, .12, 4.0), .95, .88)
for s in (-1, 1): a, b1, _ = LEGS[s]; p.add(p.limb(a, b1, .66, .66), .22)
p.d += folds(p, .03, 3.6); p.d = hollow(p, .12); p.d = np.maximum(p.d, 2.28 - p.Z)
for s in (-1, 1): x0 = LEGS[s][0] + (LEGS[s][1] - LEGS[s][0]) * .76; p.add(np.maximum(np.abs(np.sqrt((p.X - x0[0])**2 + (p.Y - x0[1])**2) - .68) - .055, np.abs(p.Z - 2.32) - .09) - .02, .04)
p.mesh("pants", PANTS)
for s in (-1, 1): # socks, shoes, soles
    x, y, _ = LEGS[s][2]; a = s * .22; D = V(math.sin(a), -math.cos(a), 0); g = Clay((x - 1.1, y - 1.5, -.1), (x + 1.1, y + .9, 1.5), RES)
    g.d = g.limb((x, y, .62), (x, y, 1.1), .35, .43); g.d = np.maximum(g.d, g.Z - 1.15); g.add(np.sqrt((np.sqrt((g.X - x)**2 + (g.Y - y)**2) - .4)**2 + (g.Z - 1.12)**2) - .07, .05); g.mesh("sock", SOLE)
    q = V(x, y, 0); g.d = g.limb(q + V(0, .12, .42), q + D * .62 + V(0, 0, .34), .42, .4); g.add(g.ball(q + D * .8 + V(0, 0, .34), (.44, .44, .33)), .25); g.add(g.limb(q + V(0, .08, .5), q + V(0, .06, .72), .4, .39), .2); g.d = np.maximum(g.d, .14 - g.Z); g.d = np.maximum(g.d, g.Z - .86); g.mesh("shoe", LEATHER)
    toe = np.maximum(g.d - .025, -((g.X - q[0]) * D[0] + (g.Y - q[1]) * D[1] - .98)); g.d = toe; g.mesh("toecap", SOLE)
    for k in range(3): y0 = .2 + k * .15; z = .9 - .1 * (y0 + .12) / .74; e = np.cross(D, V(0, 0, 1)); g.d = g.tube(curve([q + D * y0 + V(0, 0, z - .13) - e * .29, q + D * (y0 + .03) + V(0, 0, z - .02), q + D * y0 + V(0, 0, z - .13) + e * .29], 5), [.04] * 11); g.mesh("lace", SOLE)
    g.d = np.maximum(smin(g.limb(q + V(0, .12, .12), q + D * .82 + V(0, 0, .12), .47, .5), g.limb(q + V(0, .12, .12), q + D * .82 + V(0, 0, .12), .47, .5), .01), np.abs(g.Z - .1) - .1); g.mesh("sole", SOLE)
import json
json.dump(dict(ARMS={str(k): [list(p) for p in v_] for k, v_ in ARMS.items()}, LEGS={str(k): [list(p) for p in v_] for k, v_ in LEGS.items()}, FINGERS={str(k): [[list(p) for p in d] for d in v_] for k, v_ in FINGERS.items()}, PALM={str(k): [list(p) for p in v_] for k, v_ in PALM.items()}), open("bones.json", "w"))
