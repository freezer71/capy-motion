"""The little scene: he waves, holds up two fingers, pulls a face. Everything is a function of time."""
import os, sys, json, re, wave; exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rig.py")).read())
VOICE = os.environ.get("VOICE", "voice") # folder holding one <line id>.wav per line, and words.json (word timings)
FPS, START = 24, dict(salut=.6, savais=2.0, gout=6.45, beurk=8.3); END = 10.5; VOICE0 = {}
A_ = sys.argv[sys.argv.index("--") + 1:]; FIRST, STEP, WIDTH, HEIGHT, SAMPLES, OUT = int(A_[0]), int(A_[1]), int(A_[2]), int(A_[3]), int(A_[4]), A_[5]
# ---------- the mouth follows the words and the loudness of the voice ----------
SOUNDS = [("eur", (.34, .42, .05)), ("ou|eu|oû|u|û", (.2, .25, .04)), ("on|om|au|eau|o|ô", (.2, .32, .08)), ("oi", (.26, .42, .12)), ("an|en|am|em|a|à|â", (.36, .5, .18)), ("ai|ei|é|è|ê|er|et", (.18, .55, .2)), ("i|î|y", (.11, .55, .2)), ("e", (.11, .42, .14)), ("b|p|m", (0, .5, .14)), ("f|v", (.045, .5, .14)), ("[a-zçœ]", (.09, .47, .15))] # French spelling -> mouth shape (open, wide, corners)
N_ = int(END * 240) + 1; TT = np.arange(N_) / 240; ENV = np.zeros(N_)
for k, d in START.items():
    w = wave.open(f"{VOICE}/{k}.wav"); sr = w.getframerate(); y = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels())[:, 0] / 32768.; n = sr // 240; e = np.sqrt((y[:len(y) // n * n].reshape(-1, n)**2).mean(1)); e = np.convolve(e, np.ones(9) / 9, "same"); e = np.clip(e / np.percentile(e, 88), 0, 1.15); VOICE0[k] = d + float(np.argmax(e > .12)) / 240; i = int(d * 240); ENV[i:i + len(e)] = e[:N_ - i]
KEYS = []
for l in json.load(open(f"{VOICE}/words.json")):
    for m, a, b in l["words"]:
        a = max(a, VOICE0[l["id"]] - START[l["id"]]); b = max(b, a + .12)
        m = re.sub(r"(?<=[a-zé])[st](?=\W*$)|(?<=r)es(?=\W*$)", "", m.lower()); g = []; i = 0
        while i < len(m):
            c = sorted([(r.end(), v) for q, v in SOUNDS if (r := re.compile(q).match(m, i))], key=lambda z: -z[0])
            if c: g.append(c[0][1]); i = c[0][0]
            else: i += 1
        for j, v in enumerate(g): KEYS.append((START[l["id"]] + a + (b - a) * (j + .5) / len(g), v))
KT = np.array([c[0] for c in KEYS]); KV = np.array([c[1] for c in KEYS]); G = np.exp(-.5 * (np.arange(-24, 25) / 6)**2); G /= G.sum(); smooth = lambda x: np.convolve(np.pad(x, 24, "edge"), G, "valid")
MTH = np.stack([np.interp(TT, KT, KV[:, j]) for j in range(3)], 1); VOICED = smooth((ENV > .12).astype(float)); MTH[:, 0] = smooth(MTH[:, 0] * np.clip(ENV * 3, 0, 1.5)); MTH[:, 1] = smooth(MTH[:, 1]) * VOICED + .5 * (1 - VOICED); MTH[:, 2] = smooth(MTH[:, 2]) * VOICED + .2 * (1 - VOICED)
# ---------- the poses, and springs that link them ----------
REST = {s: ((s * 1.78, -.15, 3.75), (s * .6, 1, 0), (s * .12, -.25, -1), (-s, 0, 0), (.16, .2, .25, .3, .3), -.4) for s in (-1, 1)}
WAVE = ((-2.75, -.75, 6.9), (-1, .5, -.8), (-.12, -.1, 1), (.15, -1, 0), (.05, .03, .06, .13, .05), (.9, .9, .9, 1.1)); ONE = ((-2.3, -1.3, 6.2), (-1, .5, -1), (.05, -.12, 1), (.1, -1, 0), (.02, .98, 1, 1, 1), (1.2, 0, 0, 0)); TWO = ((-2.35, -1.35, 6.35), (-1, .5, -1), (.05, -.12, 1), (.1, -1, 0), (.02, .04, .98, 1, 1), (2.2, 2.2, 0, 0))
YOU = ((1.85, -1.6, 5.15), (.8, .6, -1), (.35, -.9, .25), (-.2, .1, 1), (.04, .1, .17, .24, .05), .5); ME = ((1.05, -1.5, 5.15), (1, .2, -.8), (-.85, -.1, .25), (0, 1, 0), (.1, .1, .12, .15, .1), -.3)
RECOIL = {s: ((s * 1.95, -1.5, 5.75), (s * .9, .5, -1), (s * .25, -.35, 1), (0, -1, .1), (.03, .06, .1, .16, .05), (.9, .7, .7, 1)) for s in (-1, 1)}
def P_(**k): d = dict(pelvis=(0, 0, 0), hip=0, lean=(0, 0, 0), head=(0, 0, 0), eyes=(0, 0), brow=0, shoulders=(0, 0), left=REST[1], right=REST[-1], squint=0); d.update(k); return d
SCENE = [(0, P_()), (0.28, P_(pelvis=(0, 0, -.16), lean=(5, 0, 0), head=(5, 0, 0))), (0.45, P_(pelvis=(-.16, 0, 0), hip=-3, lean=(-3, 4, 0), head=(-4, 8, 4), brow=1, shoulders=(.08, 0), right=WAVE)),
 (1.75, P_(pelvis=(.06, 0, -.02), head=(2, 0, 0), eyes=(0, 0))), (1.98, P_(pelvis=(.05, 0, -.03), lean=(6, -2, 0), head=(2, -7, -5), brow=.7, left=YOU)), (2.95, P_(pelvis=(.12, 0, -.03), hip=3, lean=(2, -3, 4), head=(-1, -5, 12), eyes=(10, 5), brow=.3, left=YOU)),
 (3.75, P_(pelvis=(-.1, 0, -.02), hip=-2, lean=(5, 3, -3), head=(3, 5, -3), brow=.9, right=ONE)), (4.08, P_(pelvis=(-.1, 0, -.02), hip=-2, lean=(5, 3, -3), head=(3, 5, -3), brow=.9, right=TWO)), (4.75, P_(pelvis=(-.12, 0, -.06), hip=-3, lean=(8, 4, -3), head=(4, 9, 0), brow=1, right=TWO)), (5.85, P_(pelvis=(0, 0, 0), lean=(-2, 0, 0), head=(-2, 0, 0), brow=.2)),
 (6.3, P_(pelvis=(.08, 0, 0), lean=(-3, -2, 0), head=(-4, -5, -3), eyes=(0, 3), brow=.6, left=ME)), (7.2, P_(pelvis=(.04, 0, -.06), lean=(3, 0, 0), head=(7, 0, 0), eyes=(0, -8), brow=-.2, left=ME)), (7.6, P_(pelvis=(0, .1, -.2), lean=(-8, 3, 9), head=(-5, 9, 14), brow=-.7, shoulders=(.26, .26), left=RECOIL[1], right=RECOIL[-1], squint=1)),
 (9.55, P_(pelvis=(.08, 0, 0), lean=(1, -3, 0), head=(1, -7, -3), brow=.6, shoulders=(.02, .02)))]
def flat(p): return np.array([*p["pelvis"], p["hip"], *p["lean"], *p["head"], *p["eyes"], p["brow"], *p["shoulders"], p["squint"]] + [x for m in (p["left"], p["right"]) for q in m[:4] for x in q] + [x for m in (p["left"], p["right"]) for x in ([m[4]] * 5 if np.isscalar(m[4]) else list(m[4])) + ([m[5]] * 4 if np.isscalar(m[5]) else list(m[5]))], float)
KP = np.array([flat(p) for _, p in SCENE]); n_ = KP.shape[1]; FREQ = np.full(n_, 2.3); ZETA = np.full(n_, .72); FREQ[0:4] = 1.9; ZETA[0:4] = .8; FREQ[4:7] = 2.0; FREQ[7:10] = 2.7; FREQ[10:12] = 9; ZETA[10:12] = 1; FREQ[12] = 5; FREQ[15] = 6; ZETA[15] = 1; FREQ[40:] = [4.4, 4.0, 3.6, 3.2, 3.8, 3.4, 3.4, 3.4, 3.4] * 2; ZETA[40:] = .85
X_ = np.zeros((N_, n_)); x = KP[0].copy(); v = np.zeros(n_); om = 2 * math.pi * FREQ
for i, t in enumerate(TT):
    X_[i] = x; c = KP[max(j for j, (a, _) in enumerate(SCENE) if a <= t)]; v += (om**2 * (c - x) - 2 * ZETA * om * v) / 240; x = x + v / 240
BLINKS = [.28, 1.95, 3.85, 6.1, 9.95]
def blink(t): return max([0] + [np.interp(t - c, [0, .07, .12, .26], [0, 1, 1, 0]) for c in BLINKS])
def pose_at(t):
    i = min(N_ - 1, int(round(t * 240))); q = X_[i]; m = q[16:40].reshape(2, 4, 3).copy(); f = q[40:].reshape(2, 9).copy(); o, w, k = MTH[i]; sq = float(np.clip(q[15], 0, 1)); r = math.sin(t * 2.1)
    wv = np.clip((t - .68) / .2, 0, 1) * np.clip((1.7 - t) / .25, 0, 1); a = math.sin((t - .68) * 2 * math.pi * 2.3) * wv; m[1][0] += [.24 * a, 0, -.03 * abs(a)]; m[1][2] = rot((0, 1, 0), .42 * a) @ m[1][2] # the forearm swings, the hand follows
    f[1][:4] += .07 * wv * np.array([math.cos((t - .68) * 2 * math.pi * 2.3 - .5 * k) for k in range(4)]) + .05 * wv; f[:, :4] += .012 * np.sin(t * 1.7 + np.arange(4) * .8) # the fingers drag behind the hand
    P = dict(pelvis=q[0:3] + [0, 0, -.012 * (1 + r)], hip=q[3], lean=q[4:7] + [.5 * r, 0, 0], head=q[7:10] + [-.5 * r + 3.2 * (MTH[max(0, i - 8), 0] - .1) * (ENV[i] > .05), 0, 0], eyes=q[10:12], brow=q[12], shoulder1=q[13] + .012 * r, blink=max(blink(t), .97 * sq))
    P["frown"] = sq; P["shoulder-1"] = q[14] + .012 * r; P["mouth"] = (max(o, 0), np.clip(w - .06 * sq, .22, .58), k * (1 - sq) - .16 * sq)
    for j, s in enumerate((1, -1)): P[f"hand{s}"] = (*m[j], np.clip(f[j][:5], -.05, 1.05), f[j][5:])
    return P
if "measure" in A_: print("MOUTH", [(round(t, 2), round(float(ENV[int(t * 240)]), 2), [round(float(x), 2) for x in MTH[int(t * 240)]]) for t in np.arange(.7, 10, .12)]); sys.exit()
if __name__ == "__main__":
    import time; cam = studio(WIDTH, HEIGHT, SAMPLES); t0 = time.time(); n = 0
    for fr in ([int(x) for x in A_[6].split(",")] if len(A_) > 6 else range(FIRST, min(int(END * FPS), STEP if STEP > FIRST + 60 else 9999), 1 if STEP > FIRST + 60 else STEP)):
        f = f"{OUT}/{fr:04d}.png"
        if os.path.exists(f): continue
        t = fr / FPS; set_pose(pose_at(t)); u = min(1, t / END); u = u * u * (3 - 2 * u); aim(cam, (-4 + 2.5 * u, -30, 8.2), (0, 0, 7.6 + .55 * u), 66 + 14 * u); render_to(f); n += 1
    print("TIME", round((time.time() - t0) / max(n, 1), 2), "s/frame", len(MOUTHS), "mouths")
