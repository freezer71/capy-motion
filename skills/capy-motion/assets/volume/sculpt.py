"""A sculpted character: one continuous skin (a distance field), clothes cut around it, hair made of strands."""
import bpy, math, sys, numpy as np, openvdb as vdb
from mathutils import Vector, Matrix
V = lambda *a: np.array(a, float)
# ---------- sculpting ----------
class Clay:
    def __init__(s, lo, hi, step):
        s.lo, s.step = np.array(lo, float), step; n = np.ceil((np.array(hi) - lo) / step).astype(int) + 1
        ax = [s.lo[i] + np.arange(n[i]) * step for i in range(3)]; s.X, s.Y, s.Z = [a.astype(np.float32) for a in np.meshgrid(*ax, indexing="ij")]; s.d = np.full(n, 9, np.float32)
    def ball(s, c, r): # ellipsoid
        r = np.broadcast_to(np.array(r, float), 3); p = [(s.X - c[0]) / r[0], (s.Y - c[1]) / r[1], (s.Z - c[2]) / r[2]]; k0 = np.sqrt(p[0]**2 + p[1]**2 + p[2]**2); k1 = np.sqrt((p[0] / r[0])**2 + (p[1] / r[1])**2 + (p[2] / r[2])**2) + 1e-9; return k0 * (k0 - 1) / k1
    def limb(s, a, b, ra, rb, flat=None): # limb: two radii
        a, b = np.array(a, float), np.array(b, float); ba = b - a; h = np.clip(((s.X - a[0]) * ba[0] + (s.Y - a[1]) * ba[1] + (s.Z - a[2]) * ba[2]) / (ba @ ba), 0, 1); return np.sqrt((s.X - a[0] - ba[0] * h)**2 + (s.Y - a[1] - ba[1] * h)**2 + (s.Z - a[2] - ba[2] * h)**2) - (ra + (rb - ra) * h)
    def tube(s, P, R, k=.02): # thick curve
        d = None
        for i in range(len(P) - 1): e = s.limb(P[i], P[i + 1], R[i], R[i + 1]); d = e if d is None else smin(d, e, k)
        return d
    def add(s, d, k=.1): s.d = smin(s.d, d, k); return s
    def carve(s, d, k=.05): s.d = -smin(-s.d, d, k); return s
    def mesh(s, name, mat, iso=0., smooth=2):
        g = vdb.FloatGrid(); g.background = 3.0; g.copyFromArray(np.clip(s.d, -3, 3)); pts, tri, quad = g.convertToPolygons(isovalue=iso, adaptivity=0); pts = pts * s.step + s.lo
        F = [tuple(f[::-1]) for f in quad] + [tuple(f[::-1]) for f in tri]; me = bpy.data.meshes.new(name); me.from_pydata(pts.tolist(), [], F); me.update(); o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); me.materials.append(mat); me.shade_smooth()
        if smooth: m = o.modifiers.new("l", "SMOOTH"); m.iterations = smooth; m.factor = .5
        return o
def smin(a, b, k): h = np.maximum(k - np.abs(a - b), 0) / k; return np.minimum(a, b) - h * h * h * k / 6
def curve(P, n=9): # Catmull-Rom
    P = [np.array(p, float) for p in P]; P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]; O = []
    for i in range(1, len(P) - 2):
        for u in np.linspace(0, 1, n, endpoint=False): O.append(.5 * ((2 * P[i]) + (-P[i-1] + P[i+1]) * u + (2*P[i-1] - 5*P[i] + 4*P[i+1] - P[i+2]) * u*u + (-P[i-1] + 3*P[i] - 3*P[i+1] + P[i+2]) * u**3))
    return O + [P[-2]]
# ---------- materials ----------
def lin(h): return tuple(((int(h[i:i+2], 16) / 255 + .055) / 1.055)**2.4 if int(h[i:i+2], 16) > 10 else int(h[i:i+2], 16) / 255 / 12.92 for i in (1, 3, 5)) + (1,)
def material(name, col, rough=.5, sss=0, bump=None, coat=0, zones=(), stripes=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = rough; b.inputs["Base Color"].default_value = lin(col); b.inputs["Coat Weight"].default_value = coat
    if sss: b.inputs["Subsurface Weight"].default_value = sss; b.inputs["Subsurface Radius"].default_value = (1, .35, .2); b.inputs["Subsurface Scale"].default_value = .22
    g = N.new("ShaderNodeNewGeometry"); out = None
    for c, r, tint, strength in zones: # flushes blended into the skin
        d = N.new("ShaderNodeVectorMath"); d.operation = "DISTANCE"; L.new(g.outputs["Position"], d.inputs[0]); d.inputs[1].default_value = c; mr = N.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHERSTEP"; mr.inputs["From Min"].default_value = 0; mr.inputs["From Max"].default_value = r; mr.inputs["To Min"].default_value = strength; mr.inputs["To Max"].default_value = 0; L.new(d.outputs["Value"], mr.inputs["Value"]); x = N.new("ShaderNodeMix"); x.data_type = "RGBA"; L.new(mr.outputs["Result"], x.inputs["Factor"]); x.inputs["A"].default_value = lin(col); x.inputs["B"].default_value = lin(tint)
        if out: L.new(out, x.inputs["A"])
        out = x.outputs["Result"]
    if stripes:
        c2, step, part = stripes; sx = N.new("ShaderNodeSeparateXYZ"); L.new(g.outputs["Position"], sx.inputs[0]); f = N.new("ShaderNodeMath"); f.operation = "DIVIDE"; L.new(sx.outputs["Z"], f.inputs[0]); f.inputs[1].default_value = step; fr = N.new("ShaderNodeMath"); fr.operation = "FRACT"; L.new(f.outputs[0], fr.inputs[0]); lt = N.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; L.new(fr.outputs[0], lt.inputs[0]); lt.inputs[1].default_value = part; x = N.new("ShaderNodeMix"); x.data_type = "RGBA"; L.new(lt.outputs[0], x.inputs["Factor"]); x.inputs["A"].default_value = lin(col); x.inputs["B"].default_value = lin(c2); out = x.outputs["Result"]
    if out: L.new(out, b.inputs["Base Color"])
    if bump: n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = bump[0]; n.inputs["Detail"].default_value = 4; bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump[1]; bp.inputs["Distance"].default_value = .05; L.new(g.outputs["Position"], n.inputs["Vector"]); L.new(n.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m

def eye_material(name, centre, gaze, radius, iris, back): # the iris and the pupil live in the eye's material: no disc laid on top
    m = material(name, "#FBF6EF", .06, .08, None, 1); N, L = m.node_tree.nodes, m.node_tree.links; co = N.new("ShaderNodeTexCoord"); dt = N.new("ShaderNodeVectorMath"); dt.operation = "NORMALIZE"; L.new(co.outputs["Object"], dt.inputs[0]); dd = N.new("ShaderNodeVectorMath"); dd.operation = "DOT_PRODUCT"; L.new(dt.outputs["Vector"], dd.inputs[0]); dd.inputs[1].default_value = gaze; ac = N.new("ShaderNodeMath"); ac.operation = "ARCCOSINE"; L.new(dd.outputs["Value"], ac.inputs[0]); r = N.new("ShaderNodeValToRGB"); e = r.color_ramp.elements; R_ = radius
    e[0].position = R_ * .46; e[0].color = lin("#060403"); e[1].position = R_ * .52; e[1].color = lin(back)
    for q, c in ((R_ * .8, iris), (R_ * .93, back), (R_, "#1C0E08"), (R_ * 1.06, "#FBF6EF")): x = e.new(min(q, 1)); x.color = lin(c)
    L.new(ac.outputs[0], r.inputs[0]); L.new(r.outputs[0], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"]); return m
