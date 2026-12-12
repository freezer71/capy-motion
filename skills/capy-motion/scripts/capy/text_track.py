"""From text read frame by frame to tracks: cleaning the readings, association over time, states.

Vocabulary:
- detection: a line (or a single-color segment of a line) read by the OCR in a frame;
- track    : the same inscription followed over time, even if it moves, grows or changes content;
- state    : stable content of a track during an interval (counter "6,000 left" → "4,000 left").
"""
from __future__ import annotations

import math
import re
from collections import Counter

# Cyrillic and Greek letters the OCR sometimes outputs instead of their Latin look-alikes (blurry text).
_HOMOGLYPHS = str.maketrans({
    "А": "A", "В": "B", "С": "C", "Е": "E", "Н": "H", "І": "I", "Ј": "J", "К": "K", "М": "M", "О": "O", "Р": "P",
    "Ѕ": "S", "Т": "T", "Х": "X", "У": "Y", "З": "3", "а": "a", "с": "c", "е": "e", "і": "i", "ј": "j", "о": "o",
    "р": "p", "ѕ": "s", "х": "x", "у": "y", "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K",
    "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X", "ο": "o", "ν": "v", "И": "N", "Л": "A",
    "Я": "R", "Д": "A", "Ь": "b",
})
_NON_LATIN_LANGS = ("ru", "uk", "el", "bg", "sr", "zh", "ja", "ko", "th", "ar", "hi", "yue", "mr", "ars", "vi")
_DOT_CHARS = set("•.·°oO0-_~:,;'`\"*●○◦∙ ")


def clean_text(text: str, latin_only: bool = True) -> str:
    t = text.translate(_HOMOGLYPHS) if latin_only else text
    return re.sub(r"\s+", " ", t).strip()


def is_symbol_noise(text: str) -> bool:
    """True for a line with no letter or digit, or a row of dots read as "••0••"."""
    if not any(c.isalnum() for c in text):
        return True
    return len(text) >= 2 and all(c in _DOT_CHARS for c in text)


def latin_only_for(langs) -> bool:
    return not any(str(l).split("-")[0].lower() in _NON_LATIN_LANGS for l in (langs or []))


# --------------------------------------------------------------------------
# OCR lines → detections (single-color segments)
# --------------------------------------------------------------------------


def _union(boxes):
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2] for b in boxes)
    y1 = max(b[1] + b[3] for b in boxes)
    return [x0, y0, x1 - x0, y1 - y0]


def make_det(frame: int, words: list[dict], conf: float, angle: float, src: str, W: int, H: int) -> dict:
    box = _union([w["box"] for w in words])
    inks = [w["ink"] for w in words if w.get("ink")]
    bgs = [w["bg"] for w in words if w.get("bg")]
    widest = max(words, key=lambda w: w["box"][2])
    det = {
        "f": int(frame), "text": " ".join(w["text"] for w in words), "box": [round(float(v), 2) for v in box],
        "conf": float(conf), "angle": float(angle), "src": src,
        "ink": widest.get("ink") or (inks[0] if inks else None), "bg": widest.get("bg") or (bgs[0] if bgs else None),
        "words": [{"text": w["text"], "box": [round(float(v), 2) for v in w["box"]], "ink": w.get("ink")} for w in words],
    }
    x, y, w, h = det["box"]
    det["clipped"] = bool(x <= 2 or y <= 2 or x + w >= W - 2 or y + h >= H - 2)
    return det


def lines_to_dets(lines: list[dict], img, frame: int, floor_h: float, stats: Counter, small_texts: Counter,
                  latin_only: bool = True, src: str = "full") -> list[dict]:
    """Cleans the OCR lines, measures the color of each word, splits two-color lines.

    `floor_h`: box height below which a line is ignored (and counted in `stats`).
    """
    from .text_measure import crop_box, different_hue, quick_colors

    H, W = img.shape[:2]
    dets: list[dict] = []
    for ln in lines:
        text = clean_text(ln["text"], latin_only)
        if not text:
            continue
        if is_symbol_noise(text):
            stats["symbols"] += 1
            continue
        if ln["box"][3] < floor_h:
            stats["small"] += 1
            small_texts[text] += 1
            continue
        words = []
        for w in ln.get("words") or []:
            wt = clean_text(w["text"], latin_only)
            if wt:
                words.append({"text": wt, "box": list(w["box"])})
        if not words or " ".join(w["text"] for w in words) != text:
            words = [{"text": text, "box": list(ln["box"])}]
        for w in words:
            crop, _ = crop_box(img, w["box"])
            q = quick_colors(crop)
            if q:
                w["ink"], w["bg"] = [round(v, 1) for v in q[0]], [round(v, 1) for v in q[1]]
        # inheritance: a word without a measurable color takes its neighbor's
        last = None
        for w in words:
            if w.get("ink"):
                last = w
            elif last:
                w["ink"], w["bg"] = last["ink"], last["bg"]
        runs, cur = [], [words[0]]
        for w in words[1:]:
            ref = cur[-1]
            if w.get("ink") and ref.get("ink") and different_hue(w["ink"], ref["ink"]):
                runs.append(cur)
                cur = [w]
            else:
                cur.append(w)
        runs.append(cur)
        for run in runs:
            seg_text = " ".join(w["text"] for w in run)
            if is_symbol_noise(seg_text):
                stats["symbols"] += 1
                continue
            dets.append(make_det(frame, run, ln["conf"], ln.get("angle", 0.0), src, W, H))
    return merge_same_line(dets, W, H)


def merge_same_line(dets: list[dict], W: int, H: int) -> list[dict]:
    """Joins two neighboring detections on the same line, of the same color (word cut by a cursor, etc.)."""
    from .text_measure import different_hue

    dets = sorted(dets, key=lambda d: d["box"][0])
    changed = True
    while changed:
        changed = False
        for i in range(len(dets)):
            for j in range(i + 1, len(dets)):
                a, b = dets[i], dets[j]
                ha, hb = a["box"][3], b["box"][3]
                h = max(ha, hb)
                if max(ha, hb) / max(1e-6, min(ha, hb)) > 1.35:
                    continue
                cya, cyb = a["box"][1] + ha / 2, b["box"][1] + hb / 2
                if abs(cya - cyb) > 0.3 * h:
                    continue
                gap = b["box"][0] - (a["box"][0] + a["box"][2])
                if gap < -0.3 * h or gap > 0.9 * h:
                    continue
                if a.get("ink") and b.get("ink") and different_hue(a["ink"], b["ink"]):
                    continue
                words = [dict(w, bg=a.get("bg")) for w in a["words"]] + [dict(w, bg=b.get("bg")) for w in b["words"]]
                dets[i] = make_det(a["f"], words, min(a["conf"], b["conf"]), a.get("angle", 0.0), a.get("src", "full"), W, H)
                del dets[j]
                changed = True
                break
            if changed:
                break
    return dets


# --------------------------------------------------------------------------
# Similarity of two readings
# --------------------------------------------------------------------------


def text_sim(a: str, b: str) -> float:
    """0 → 1. Case counts ("Cashback" ≠ "CASHBACK"), a prefix or a piece counts almost as much as equality."""
    from rapidfuzz import fuzz

    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    s = 0.6 * fuzz.ratio(a, b) / 100.0 + 0.4 * fuzz.ratio(a.lower(), b.lower()) / 100.0
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    if len(short) >= 3 and len(long_) > len(short):
        pr = fuzz.partial_ratio(short, long_) / 100.0
        if pr >= 0.85:
            s = max(s, 0.78 + 0.1 * pr)
    return float(s)


_NUM_TOKEN = re.compile(r"^[+\-−]?[\d.,]*\d[\d.,]*%?$")


def same_but_numbers(a: str, b: str) -> bool:
    """True if two readings differ only in their numbers ("0 left" / "2,000 left"): two values of a counter."""
    ta, tb = a.split(" "), b.split(" ")
    if len(ta) != len(tb) or a == b:
        return False
    diff = False
    for x, y in zip(ta, tb):
        if x == y:
            continue
        if _NUM_TOKEN.match(x) and _NUM_TOKEN.match(y):
            diff = True
        else:
            return False
    return diff


def is_partial_of(short: str, long_: str) -> bool:
    """True if `short` is a readable piece of `long_` (text being written, or partly masked)."""
    from rapidfuzz import fuzz

    if not short or len(short) >= len(long_) or same_but_numbers(short, long_):
        return False
    if long_.startswith(short):
        return True
    if len(short) < 3:
        return False
    i = long_.find(short)
    if i > 0:
        # the cut falls in the middle of a number: it is another number, not a piece
        return not (short[0].isdigit() and (long_[i - 1].isdigit() or long_[i - 1] in ",."))
    if len(short) >= 6 and not short[0].isdigit() and fuzz.partial_ratio(short, long_) >= 90:
        return True
    return False


def prefix_len(short: str, long_: str) -> int:
    """Number of characters of `long_` already written if `short` is a start of it (tolerates one misreading)."""
    n = 0
    for x, y in zip(short, long_):
        if x != y:
            break
        n += 1
    if n >= len(short) - 1:
        return len(short)
    return n


# --------------------------------------------------------------------------
# Association into tracks
# --------------------------------------------------------------------------


def _center(box):
    return box[0] + box[2] / 2.0, box[1] + box[3] / 2.0


def _color_de(c1, c2) -> float:
    if not c1 or not c2:
        return 0.0
    from .text_measure import color_delta

    return color_delta(c1, c2)["de"]


class Track:
    __slots__ = ("obs", "counts", "mode_text")

    def __init__(self, det):
        self.obs = [det]
        self.counts = Counter({det["text"]: 1})
        self.mode_text = det["text"]

    def add(self, det):
        self.obs.append(det)
        self.counts[det["text"]] += 1
        if self.counts[det["text"]] > self.counts[self.mode_text]:
            self.mode_text = det["text"]

    @property
    def last(self):
        return self.obs[-1]

    @property
    def first_frame(self):
        return self.obs[0]["f"]

    @property
    def last_frame(self):
        return self.obs[-1]["f"]

    def predicted_center(self, f: int):
        last = self.obs[-1]
        cx, cy = _center(last["box"])
        if len(self.obs) >= 2:
            prev = self.obs[-2]
            dt0 = last["f"] - prev["f"]
            if 0 < dt0 <= 4:
                px, py = _center(prev["box"])
                k = min(f - last["f"], 3) / dt0
                return cx + (cx - px) * k, cy + (cy - py) * k
        return cx, cy

    def peak_height(self) -> float:
        hs = sorted(o["box"][3] for o in self.obs)
        return hs[min(len(hs) - 1, int(0.9 * len(hs)))]


def _pair(track: Track, det: dict, f: int):
    """Measurements of a track/detection pair: (similarity, distance in text heights, size ratio, color gap)."""
    last = track.last
    dt = f - last["f"]
    sim = max(text_sim(last["text"], det["text"]), text_sim(track.mode_text, det["text"]))
    lb, db = last["box"], det["box"]
    h = max(lb[3], db[3], 1.0)
    pcx, pcy = track.predicted_center(f)
    lcx, lcy = _center(lb)
    dcx, dcy = _center(db)
    # a text being written keeps a fixed edge: the best of the three anchors (left, center, right) is taken
    dx = min(abs(db[0] - lb[0]), abs(dcx - lcx), abs(db[0] + db[2] - lb[0] - lb[2]), abs(dcx - pcx))
    dy = min(abs(dcy - lcy), abs(dcy - pcy))
    dist = math.hypot(dx, dy) / h
    rs = max(lb[3], db[3]) / max(1e-6, min(lb[3], db[3]))
    return sim, dist, rs, _color_de(last.get("ink"), det.get("ink")), dt


def _digits(s: str) -> bool:
    return any(c.isdigit() for c in s) or len(s.strip()) <= 1


def _gate(track: Track, det: dict, f: int, unique: bool):
    sim, dist, rs, de, dt = _pair(track, det, f)
    ok = False
    if sim >= 0.9:
        ok = (unique or dist <= 2.5 + 3.0 * dt) and rs <= (1.9 if dt <= 2 else 3.2)
    elif sim >= 0.55:
        ok = dist <= 1.0 + 0.8 * dt and rs <= 1.6
    else:
        # different content at the same place: only for a counter (digits), same size, same color
        ok = dist <= 0.45 + 0.15 * dt and rs <= 1.3 and de < 0.16 and _digits(det["text"]) and _digits(track.last["text"])
    if not ok:
        return None
    return 2.0 * (1.0 - sim) + 0.35 * min(dist, 6.0) + 0.8 * math.log(rs) + 1.5 * min(de, 0.4) + 0.02 * dt


def build_tracks(frames: dict[int, list[dict]], max_gap: int = 12) -> list[Track]:
    """Associates the detections into tracks, frame after frame (optimal assignment at each frame)."""
    import numpy as np
    from scipy.optimize import linear_sum_assignment

    done: list[Track] = []
    active: list[Track] = []
    for f in sorted(frames):
        dets = frames[f]
        still = []
        for t in active:
            (still if f - t.last_frame <= max_gap else done).append(t)
        active = still
        if not dets:
            continue
        if active:
            BIG = 1e6
            cost = np.full((len(active), len(dets)), BIG)
            # uniqueness: a single track and a single detection carry (almost) this text → distance no longer counts
            near = np.zeros((len(active), len(dets)), dtype=bool)
            for i, t in enumerate(active):
                for j, d in enumerate(dets):
                    near[i, j] = len(d["text"]) >= 3 and max(text_sim(t.last["text"], d["text"]), text_sim(t.mode_text, d["text"])) >= 0.9
            for i, t in enumerate(active):
                for j, d in enumerate(dets):
                    unique = bool(near[i, j] and near[i].sum() == 1 and near[:, j].sum() == 1)
                    c = _gate(t, d, f, unique)
                    if c is not None:
                        cost[i, j] = c
            rows, cols = linear_sum_assignment(cost)
            used = set()
            for i, j in zip(rows, cols):
                if cost[i, j] < BIG / 2:
                    active[i].add(dets[j])
                    used.add(j)
            for j, d in enumerate(dets):
                if j not in used:
                    active.append(Track(d))
        else:
            active.extend(Track(d) for d in dets)
    return stitch_tracks(done + active, max_gap)


def stitch_tracks(tracks: list[Track], max_gap: int) -> list[Track]:
    """Joins two tracks of the same text separated by a short gap (whip pan, missed reading) when there is no ambiguity."""
    tracks = sorted(tracks, key=lambda t: (t.first_frame, t.last_frame))
    changed = True
    while changed:
        changed = False
        for a in tracks:
            if len(a.mode_text) < 3:
                continue
            nxt = [b for b in tracks if b is not a and 0 < b.first_frame - a.last_frame <= max_gap
                   and text_sim(a.mode_text, b.mode_text) >= 0.9]
            if len(nxt) != 1:
                continue
            b = nxt[0]
            rivals = [c for c in tracks if c is not a and c is not b and 0 < b.first_frame - c.last_frame <= max_gap
                      and text_sim(c.mode_text, b.mode_text) >= 0.9]
            ha, hb = a.last["box"][3], b.obs[0]["box"][3]
            if rivals or max(ha, hb) / max(1e-6, min(ha, hb)) > 2.2:
                continue
            for o in b.obs:
                a.add(o)
            tracks.remove(b)
            changed = True
            break
    return tracks


# --------------------------------------------------------------------------
# Readings of a track → reference text, states, progressive writing, maskings
# --------------------------------------------------------------------------


def strip_icon_noise(obs: list[dict]) -> dict | None:
    """Spots a first (or last) "word" of one or two characters read differently from one frame to the next.

    An icon stuck to the text (logo, check mark) is read as a letter that changes ("z", "2", "v"): it is
    removed from the text and the box. Returns `{"side", "variants"}` if something was removed.
    """
    for side in ("lead", "trail"):
        rests = Counter()
        variants: dict[str, Counter] = {}
        for o in obs:
            toks = o["text"].split(" ")
            if len(toks) >= 2:
                tok, rest = (toks[0], " ".join(toks[1:])) if side == "lead" else (toks[-1], " ".join(toks[:-1]))
                if len(tok) <= 2:
                    rests[rest] += 1
                    variants.setdefault(rest, Counter())[tok] += 1
        if not rests:
            continue
        rest, n = rests.most_common(1)[0]
        bare = sum(1 for o in obs if o["text"] == rest)
        var = variants[rest]
        if len(var) + (1 if bare else 0) < 2 or (n + bare) < 0.6 * len(obs) or len(rest) < 3:
            continue
        for o in obs:
            toks = o["text"].split(" ")
            if len(toks) < 2:
                continue
            tok, r = (toks[0], " ".join(toks[1:])) if side == "lead" else (toks[-1], " ".join(toks[:-1]))
            if len(tok) <= 2 and (r == rest or text_sim(r, rest) >= 0.8) and len(o["words"]) == len(toks):
                o["words"] = o["words"][1:] if side == "lead" else o["words"][:-1]
                o["text"] = r
                o["box"] = [round(float(v), 2) for v in _union([w["box"] for w in o["words"]])]
        return {"side": "start" if side == "lead" else "end", "variants": sorted(var)}
    return None


def fix_lookalike_digits(obs: list[dict]):
    """In a track where a word is usually a number, "O" read at that place is a zero ("O left" → "0 left")."""
    by_len: dict[int, list[list[str]]] = {}
    for o in obs:
        toks = o["text"].split(" ")
        by_len.setdefault(len(toks), []).append(toks)
    for o in obs:
        toks = o["text"].split(" ")
        peers = by_len[len(toks)]
        changed = False
        for k, tok in enumerate(toks):
            if tok in ("O", "o", "l", "I"):
                numeric = sum(1 for q in peers if _NUM_TOKEN.match(q[k]))
                if numeric >= max(2, 0.15 * len(obs)):
                    toks[k] = "0" if tok in ("O", "o") else "1"
                    changed = True
        if changed:
            o["text"] = " ".join(toks)
            if len(o.get("words") or []) == len(toks):
                for w, tok in zip(o["words"], toks):
                    w["text"] = tok


def near_prefix(t: str, full: str) -> bool:
    """Is `t` a start of `full` (tolerating an error on the last character read)?"""
    if not t or len(t) >= len(full):
        return False
    return full.startswith(t) or (len(t) >= 4 and full.startswith(t[:-1]))


def _reveal_chain(seq: list[tuple[int, str]], full: str, increasing: bool, fps: float) -> list[dict]:
    """Series of longer and longer (or shorter) readings of the same text: progressive writing."""
    chain: list[dict] = []
    bad = 0
    for f, t in seq:
        if not near_prefix(t, full):
            continue
        n = len(t)
        if not chain:
            chain.append({"frame": f, "chars": n, "text": t})
        elif n == chain[-1]["chars"]:
            continue
        elif (n > chain[-1]["chars"]) == increasing:
            chain.append({"frame": f, "chars": n, "text": t})
        else:
            bad += 1
    if len(chain) < 2 or bad > 1:
        return []
    shortest = chain[0]["chars"] if increasing else chain[-1]["chars"]
    if shortest > 0.8 * len(full) or (chain[-1]["frame"] - chain[0]["frame"]) > 4.0 * fps:
        return []
    return chain


def analyse_readings(obs: list[dict], fps: float) -> dict:
    """Reference text, stable states, progressive writing at the start/end, partial readings (masking).

    Modifies `obs` in place: removes the icon read as a letter, fixes "O" → "0" in a counter.
    """
    icon = strip_icon_noise(obs)
    fix_lookalike_digits(obs)
    total = len(obs)
    counts = Counter(o["text"] for o in obs)
    main = counts.most_common(1)[0][0]
    stable = {t for t, c in counts.items() if c >= max(3, 0.08 * total)} | {main}
    # a stable reading that is only a piece of another stable reading is a partial reading
    canon = {}
    for t in stable:
        sup = [u for u in stable if u != t and is_partial_of(t, u)]
        canon[t] = max(sup, key=lambda u: (len(u), counts[u])) if sup else t
    for t in list(canon):
        seen = set()
        while canon[canon[t]] != canon[t] and canon[t] not in seen:
            seen.add(canon[t])
            canon[t] = canon[canon[t]]
    full_texts = {t for t in stable if canon[t] == t}

    def rle(seq):
        out: list[dict] = []
        for o in seq:
            if out and out[-1]["text"] == o["text"]:
                out[-1]["last_frame"] = o["f"]
                out[-1]["n"] += 1
            else:
                out.append({"frame": o["f"], "text": o["text"], "last_frame": o["f"], "n": 1})
        return out

    states = rle([o for o in obs if o["text"] in full_texts])
    # a state interrupted by another (A, B, A): hesitant reading → merge
    merged = True
    while merged and len(states) >= 3:
        merged = False
        for i in range(1, len(states) - 1):
            a, b, c = states[i - 1], states[i], states[i + 1]
            if a["text"] == c["text"] and b["n"] <= max(2, 0.25 * min(a["n"], c["n"])):
                a["last_frame"], a["n"] = c["last_frame"], a["n"] + c["n"]
                del states[i:i + 2]
                merged = True
                break
    if not states:
        states = [{"frame": obs[0]["f"], "text": main, "last_frame": obs[-1]["f"], "n": counts[main]}]
    exact = sum(1 for o in obs if o["text"] in full_texts)
    stability = exact / max(1, total)

    kind = None
    # skeleton of a reading: its words, numbers replaced by "#" ("1,250 left" → "# left")
    def skeleton(t):
        return " ".join("#" if _NUM_TOKEN.match(tok) else tok for tok in t.split(" "))

    skel = Counter(skeleton(o["text"]) for o in obs if "#" in skeleton(o["text"]))
    top_skel = skel.most_common(1)[0][0] if skel else None
    numeric = [o for o in obs if top_skel and skeleton(o["text"]) == top_skel]
    if stability < 0.6 and len(numeric) >= 0.7 * total and len({o["text"] for o in numeric}) >= 5:
        # scrolling number: each frame carries another value, none is "stable"
        kind = "fast counter"
        states = rle(numeric)
        stability = len(numeric) / max(1, total)
    elif len(states) > 1:
        kind = "counter" if all(_digits(s["text"]) for s in states) else "changing content"
    text = max(states, key=lambda s: s["n"])["text"]

    first_full, last_full = states[0], states[-1]
    reveal_in = [] if kind == "fast counter" else _reveal_chain(
        [(o["f"], o["text"]) for o in obs if o["f"] < first_full["frame"]], first_full["text"], True, fps)
    reveal_out = [] if kind == "fast counter" else _reveal_chain(
        [(o["f"], o["text"]) for o in obs if o["f"] > last_full["last_frame"]], last_full["text"], False, fps)
    in_frames = {r["frame"] for r in reveal_in} | {r["frame"] for r in reveal_out}

    # partial readings outside progressive writing: something masks the text (cursor, another layer, edge)
    runs: list[dict] = []
    for o in obs:
        if o["f"] in in_frames or o["text"] in full_texts or kind == "fast counter":
            continue
        cur = next((s for s in states if s["frame"] <= o["f"] <= s["last_frame"]), None)
        ref = cur["text"] if cur else (first_full["text"] if o["f"] < first_full["frame"] else last_full["text"])
        if not is_partial_of(o["text"], ref):
            continue
        if runs and o["f"] - runs[-1]["last_frame"] <= 6:
            runs[-1]["last_frame"] = o["f"]
            runs[-1]["reads"][o["text"]] += 1
        else:
            runs.append({"frame": o["f"], "last_frame": o["f"], "reads": Counter({o["text"]: 1})})
    partials = [{"frame": r["frame"], "last_frame": r["last_frame"], "read": r["reads"].most_common(1)[0][0],
                 "n": int(sum(r["reads"].values()))} for r in runs if sum(r["reads"].values()) >= 3]

    return {"text": text, "states": states, "kind": kind, "reveal_in": reveal_in, "reveal_out": reveal_out,
            "partials": partials, "icon": icon, "read_stability": stability}
