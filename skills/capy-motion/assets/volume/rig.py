"""Makes the character move: bones computed in numpy (dual quaternions, elbows do not collapse), replacement heads for the mouth, eyelids."""
import sys, os, json; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); SRC = open(HERE + "/model.py").read(); CACHE = HERE + "/model.blend"
if os.path.exists(CACHE) and os.path.getmtime(CACHE) > max(os.path.getmtime(HERE + "/model.py"), os.path.getmtime(HERE + "/sculpt.py")): # the sculpt is only rebuilt when it has changed
    import ast; from sculpt import *; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.wm.open_mainfile(filepath=CACHE, load_ui=False); RES = .03; E = V(.72, -1.13, 9.14); RO = .55; SKIN, MOUTH, TOOTH, TONGUE = [bpy.data.materials[n] for n in ("skin", "mouth", "tooth", "tongue")]
    for q in ast.parse(SRC).body:
        if isinstance(q, ast.FunctionDef) and q.name == "head": exec(ast.get_source_segment(SRC, q))
else: exec(SRC); [setattr(m, "use_fake_user", True) for m in bpy.data.materials]; bpy.ops.wm.save_as_mainfile(filepath=CACHE)
from mathutils import Quaternion
bpy.context.view_layer.update(); RIG = json.load(open("bones.json")); arr = lambda x: [np.array(p) for p in x]
ARM, LEG, FING = [{int(k): v for k, v in RIG[n].items()} for n in ("ARMS", "LEGS", "FINGERS")]
# ---------- the bones: (name, parent, start, end, radius) ----------
B_ = [("pelvis", None, V(0, .1, 3.4), V(0, .12, 4.2), .95), ("spine", 0, V(0, .12, 4.2), V(0, .2, 5.2), .95), ("chest", 1, V(0, .2, 5.2), V(0, .22, 6.3), .95), ("neck", 2, V(0, .24, 6.5), V(0, .28, 7.4), .5)]
IDX = {}
for s in (-1, 1):
    a, b1, c1 = arr(ARM[s]); n = len(B_); B_ += [(f"upperarm{s}", 2, a, b1, .42), (f"forearm{s}", n, b1, c1, .32), (f"hand{s}", n + 1, c1, c1 + (arr(FING[s][1])[0] - c1) * .95, .3)]
    for d, P in enumerate(FING[s]):
        P = arr(P); par = n + 2
        for q in range(3): B_.append((f"finger{s}{d}{q}", par, P[q], P[q + 1], .11)); par = len(B_) - 1
    a, b1, c1 = arr(LEG[s]); n = len(B_); B_ += [(f"thigh{s}", 0, a, b1, .6), (f"shin{s}", n, b1, c1, .4), (f"foot{s}", n + 1, c1, c1 + V(0, -.6, -.3), .35)]
IDX = {b[0]: i for i, b in enumerate(B_)}; NB = len(B_)
def weights(X, keep): # each point follows the nearby bones; keep: the bones allowed
    W = np.zeros((len(X), NB), np.float32)
    for i, (name, _, a, b, r) in enumerate(B_):
        if not keep(name): continue
        ba = b - a; h = np.clip((X - a) @ ba / (ba @ ba), 0, 1); d = np.linalg.norm(X - a - h[:, None] * ba, axis=1); W[:, i] = (r / np.maximum(d, .04 * r))**(7 if "finger" not in name else 9)
    for s in (-1, 1): # an arm does not pull the other side; the fingers only pull the hand
        W[X[:, 0] * s < .2, IDX[f"upperarm{s}"]:IDX[f"upperarm{s}"] + 18] = 0; W[X[:, 0] * s < -.02, IDX[f"thigh{s}"]:IDX[f"thigh{s}"] + 3] *= .0
    W /= W.sum(1, keepdims=True) + 1e-12; return W
def quat(R): # matrix -> quaternion (w,x,y,z)
    q = Matrix(R.tolist()).to_quaternion(); return np.array(q)
def qm(a, b): w1, x1, y1, z1 = a; w2, x2, y2, z2 = b; return np.array([w1*w2-x1*x2-y1*y2-z1*z2, w1*x2+x1*w2+y1*z2-z1*y2, w1*y2-x1*z2+y1*w2+z1*x2, w1*z2+x1*y2-y1*x2+z1*w2])
def skin(X, W, M): # dual quaternions
    R0 = [quat(m[:3, :3]) for m in M];
    for i, b in enumerate(B_): # each bone in the same hemisphere as its parent, otherwise the skin tears between the two
        if b[1] is not None and R0[i] @ R0[b[1]] < 0 and not globals().get("LEGACY"): R0[i] = -R0[i]
        if globals().get("LEGACY") and R0[i] @ R0[0] < 0: R0[i] = -R0[i]
    D0 = [.5 * qm(np.r_[0, m[:3, 3]], q) for m, q in zip(M, R0)]; R_ = W @ np.array(R0); D_ = W @ np.array(D0); n = np.linalg.norm(R_, axis=1, keepdims=True); R_ /= n; D_ /= n
    w, v = R_[:, :1], R_[:, 1:]; dw, dv = D_[:, :1], D_[:, 1:]; return X + 2 * np.cross(v, np.cross(v, X) + w * X) + 2 * (w * dv - dw * v + np.cross(v, dv))
SKINNED = []
for o in list(bpy.data.objects):
    n = o.name.split(".")[0]
    if n in ("body", "top", "pants", "sock", "shoe", "lace", "sole", "toecap"):
        dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me; X = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", X); X = X.reshape(-1, 3); cx = 1 if X[:, 0].mean() > 0 else -1
        g = {"body": lambda k: True, "top": lambda k: k in ("pelvis", "spine", "chest") or k.startswith("upperarm"), "pants": lambda k: k in ("pelvis",) or k.startswith("thigh")}.get(n, (lambda c_: lambda k: k == f"foot{c_}" or (k == f"shin{c_}" and n == "sock"))(cx)); SKINNED.append((me, X, weights(X, g)))
HEAD_PARTS = [o for o in bpy.data.objects if o.name.split(".")[0] in ("eye", "glint", "upperlid", "lowerlid", "brows", "lashes", "hair")]; BASE = {o.name: o.matrix_world.copy() for o in HEAD_PARTS}; GROW = Matrix.Translation((0, .2, 6.72)) @ Matrix.Scale(1.06, 4) @ Matrix.Translation((0, -.25, -7.2))
MOUTHS, LASHES, BROWS = {}, {}, {}
def mouth(o, w, k):
    c = (round(max(0, o) / .045) * .045, round(w / .05) * .05, round(k / .06) * .06)
    if c not in MOUTHS:
        before = set(bpy.data.objects); head(*c); bpy.context.view_layer.update(); L = [x for x in bpy.data.objects if x not in before]; MOUTHS[c] = L; [x.data.materials.__setitem__(0, x.data.materials[0]) for x in L]
    for q, L in MOUTHS.items():
        for x in L: x.hide_render = bool(q != c)
    return MOUTHS[c]
def rot(ax, a): return np.array(Matrix.Rotation(a, 3, Vector(ax)))
def toward(a, b): return np.array(Vector(a).rotation_difference(Vector(b)).to_matrix())
def two_bone(a, target, l1, l2, pole): # two bones and a goal: where the joint goes
    d = target - a; L = min(np.linalg.norm(d), (l1 + l2) * .999); d = d / np.linalg.norm(d); c = (l1**2 + L**2 - l2**2) / (2 * l1 * L); p = pole - d * (pole @ d); p /= np.linalg.norm(p); return a + d * l1 * c + p * l1 * math.sqrt(max(0, 1 - c * c)), a + d * L
def lash(o, c): # the lashes are the edge of the eyelid: they come down with it
    X = LASHES[o.name]; s = o["side"]; ce = E * V(s, 1, 1); x = np.clip(X[:, 0] - ce[0], -.52, .52); R = RO + .045
    z0 = .315 * (1 - (x / .54)**2) + .05 * x / .54 * s; z1 = -math.sin(math.radians(-54 + 82 * c)) * np.sqrt(R * R - x * x); z = np.minimum(z0, z1) if c > 0 else z0; f = lambda q: -np.sqrt(np.maximum(R * R - x * x - q * q, .01)); Y = X.copy(); Y[:, 2] += z - z0; Y[:, 1] += f(z) - f(z0); o.data.vertices.foreach_set("co", Y.ravel()); o.data.update()
def set_pose(P):
    """P: pelvis (offset), lean (torso x,y,z), head (x,y,z degrees), hand{s}: (wrist, elbow pole, finger axis, palm, curl 0-1, spread), eyes (x, z), blink 0-1, brow, mouth (o, w, k)"""
    M = [np.eye(4) for _ in B_]; rd = np.radians
    def put(i, R, a): M[i][:3, :3] = R; M[i][:3, 3] = a - R @ B_[i][2]
    def follow(i, p): return M[i][:3, :3] @ p + M[i][:3, 3]
    bx, by, bz = P["lean"]; t3 = lambda k: rot((0, 0, 1), rd(bz) * k) @ rot((0, 1, 0), rd(by) * k) @ rot((1, 0, 0), rd(bx) * k); rb = rot((0, 1, 0), rd(P.get("hip", 0)))
    put(0, rb, B_[0][2] + P["pelvis"]); put(1, t3(.45) @ rb.T if False else t3(.45), follow(0, B_[1][2])); put(2, t3(1), follow(1, B_[2][2])); put(3, t3(1), follow(2, B_[3][2]))
    for s in (-1, 1):
        n = IDX[f"upperarm{s}"]; a0, b0, c0 = arr(ARM[s]); wt, pole, axis, palm, cu, sp = P[f"hand{s}"]; sh = follow(2, a0) + np.array([0, 0, P.get(f"shoulder{s}", 0)]); el, wr = two_bone(sh, np.array(wt, float), np.linalg.norm(b0 - a0), np.linalg.norm(c0 - b0), np.array(pole, float))
        R1 = toward(b0 - a0, el - sh); put(n, R1, sh); R2 = toward(R1 @ (c0 - b0), wr - el) @ R1; put(n + 1, R2, el)
        f0, n0, l0 = arr(RIG["PALM"][str(s)]); F0 = np.stack([f0, n0, np.cross(f0, n0)], 1); f1 = np.array(axis, float); f1 /= np.linalg.norm(f1); n1 = np.array(palm, float); n1 -= f1 * (n1 @ f1); n1 /= np.linalg.norm(n1); R3 = np.stack([f1, n1, np.cross(f1, n1)], 1) @ F0.T; put(n + 2, R3, wr)
        ax = np.cross(f0, n0); lat = l0; cu = [cu] * 5 if np.isscalar(cu) else cu; sp = [sp] * 4 if np.isscalar(sp) else sp # curl and spread of each finger
        for d in range(5):
            par = n + 2
            if d < 4: R = R3 @ rot(n0, (d - 1.5) / 1.5 * (sp[d] - 1.5) * .22 * -s * (1 - min(1, cu[d] * .9)) + (d - 1.5) / 1.5 * .46 * s * min(1, cu[d] * .9)); P5 = arr(FING[s][d]); d0 = P5[1] - P5[0]; a1 = np.cross(d0, n0); a1 /= np.linalg.norm(a1); AX = [a1] * 3; AN = (1.45, 1.75, 1.0)
            else: # the thumb lies across the palm, then bends
                P5 = arr(FING[s][4]); d0 = P5[1] - P5[0]; d0 /= np.linalg.norm(d0); R = R3; a1 = np.cross(d0, n0 * .75 + lat * .55 + f0 * .1); a1 /= np.linalg.norm(a1); AX = [a1] * 3; AN = (.75, .45, .55)
            for q in range(3): i = IDX[f"finger{s}{d}{q}"]; R = R @ rot(AX[q], cu[d] * AN[q]); put(i, R, follow(par, B_[i][2])); par = i
        n = IDX[f"thigh{s}"]; a0, b0, c0 = arr(LEG[s]); hp = follow(0, a0); g, ch = two_bone(hp, c0, np.linalg.norm(b0 - a0), np.linalg.norm(c0 - b0), V(s * .25, -1, 0)); R1 = toward(b0 - a0, g - hp); put(n, R1, hp); put(n + 1, toward(R1 @ (c0 - b0), ch - g) @ R1, g); put(n + 2, np.eye(3), ch)
    for me, X, W in SKINNED: me.vertices.foreach_set("co", skin(X, W, M).ravel()); me.update()
    tx, ty, tz = P["head"]; piv = Vector(follow(3, V(0, .26, 6.9))); HT = Matrix.Translation(piv) @ Matrix((rot((0, 0, 1), rd(tz)) @ rot((1, 0, 0), rd(tx)) @ rot((0, 1, 0), rd(ty))).tolist()).to_4x4() @ Matrix.Translation((0, -.26, -6.9)) @ GROW
    for o in HEAD_PARTS:
        n = o.name.split(".")[0]; m = BASE[o.name]
        if n == "eye": m = m @ Matrix.Rotation(rd(P["eyes"][0]), 4, "Z") @ Matrix.Rotation(rd(-P["eyes"][1]), 4, "X")
        if n in ("upperlid", "lowerlid"): c = P["blink"]; m = m @ Matrix.Rotation(rd((-54 + 82 * c) if n == "upperlid" else (48 - 22 * c)), 4, "X")
        if n == "brows": m = Matrix.Translation((0, -.05 * abs(P["brow"]), .16 * P["brow"])) @ m
        if n == "brows": # frown: the inner end of the brow drops and moves in, the tail rises
            fr = P.get("frown", 0); Y = BROWS.setdefault(o.name, np.array([v.co[:] for v in o.data.vertices])).copy(); ax_ = np.clip((np.abs(Y[:, 0]) - .4) / .7, 0, 1); Y[:, 2] += fr * (-.13 + .27 * ax_); Y[:, 0] -= np.sign(Y[:, 0]) * .1 * fr * (1 - ax_); Y[:, 1] -= .05 * fr; o.data.vertices.foreach_set("co", Y.ravel()); o.data.update()
        if n == "lashes": lash(o, P["blink"])
        if n == "glint": o.hide_render = bool(P["blink"] > .55)
        o.matrix_world = HT @ m
    for o in mouth(*P["mouth"]): o.matrix_world = HT
for o in HEAD_PARTS:
    if o.name.split(".")[0] == "lashes": X = np.array([v.co.x for v in o.data.vertices]); o["side"] = 1 if X.mean() > 0 else -1; LASHES[o.name] = np.array([v.co[:] for v in o.data.vertices])
# ---------- the studio ----------
sc = bpy.context.scene
def studio(width, height, samples, floor="#D8A77C"):
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear(); b = nt.nodes.new("ShaderNodeBackground"); nt.links.new(b.outputs[0], nt.nodes.new("ShaderNodeOutputWorld").inputs[0]); b.inputs[0].default_value = lin("#A9BBD0"); b.inputs[1].default_value = .6; S_ = material("floor", floor, .95)
    bpy.ops.mesh.primitive_cylinder_add(radius=60, depth=.2, location=(0, 0, -.1), vertices=128); bpy.context.object.data.materials.append(S_); bpy.ops.mesh.primitive_uv_sphere_add(radius=60, segments=96, ring_count=48); d = bpy.context.object; d.data.materials.append(S_); d.visible_shadow = d.visible_diffuse = False; d.data.shade_smooth()
    for p, c_, e, t_, col in (((-9, -13, 15), (0, 0, 7), 5200, 6, "#FFE3C0"), ((11, -8, 8), (0, 0, 6), 900, 9, "#BFD4FF"), ((7, 11, 14), (0, 0, 8), 4200, 4, "#FFD2A0")): l = bpy.data.lights.new("l", "AREA"); l.energy = e; l.size = t_; l.color = lin(col)[:3]; o = bpy.data.objects.new("l", l); sc.collection.objects.link(o); o.location = p; o.rotation_euler = (Vector(c_) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; sc.render.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "METAL"; pr.get_devices(); [setattr(d, "use", d.type == "METAL") for d in pr.devices]; sc.cycles.device = "GPU"; sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.seed = 3; sc.render.use_persistent_data = False; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = .25; sc.render.resolution_x, sc.render.resolution_y = width, height; return cam
def aim(cam, p, l, f): cam.location = p; cam.data.lens = f; cam.rotation_euler = (Vector(l) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
def render_to(f): sc.render.filepath = os.path.abspath(f); bpy.ops.render.render(write_still=True)
