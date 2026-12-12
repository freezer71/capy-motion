"""`capy regions` and `capy layers`: the exhaustive survey of a tableau.

`regions` cuts a held frame into all its shapes. A shape is a color area bounded by sharp edges: a flat or a
gradient. Each one is measured: box, area, tint, gradient, silhouette, corner radius, shape it rests on. Nothing is
left out: shapes too small to be listed stay counted with the shape that hosts them, and the areas add up to the
whole frame.

`layers` files these shapes into named elements and depth layers (background, midground, foreground, overlay) from
the survey written by the analyst. It computes the box and tints of each element, draws one plan per layer and one
detail per element, and rejects a survey that leaves part of the frame without an element: this rejection is what
keeps the description from losing whatever nobody bothered to name.

`tableaux` lists the frames to survey: one held frame per shot, and one per state of a long take when its content
changes. With `--status`, it rereads the written cards and says what is left to survey.
"""
from __future__ import annotations

import math
import re
import unicodedata
from pathlib import Path

from .common import Workdir, add_workdir, color_name, die, hex_of, load_json, parse_box, parse_time, rgb_of_hex, save_image, save_json, tc

LAYER_COLORS = [(255, 170, 60), (120, 220, 120), (60, 210, 255), (255, 110, 200), (200, 160, 255), (160, 255, 230)]


def register(sub):
    p = sub.add_parser("regions", help="all the shapes of a frame: box, tint, gradient, silhouette, nesting → probes/regions_f….json + maps")
    add_workdir(p)
    p.add_argument("--t", required=True, help="time of a held frame (seconds, m:ss or f<frame>)")
    p.add_argument("--step", type=float, default=5.0, help="color gap that makes an edge, between two pixels 2 apart (default 5; lower, two very close tones are separated, at the cost of more small shapes)")
    p.add_argument("--min-area", type=int, default=40, help="minimum area of a listed shape, in pixels (default 40); smaller ones are counted with their host")
    p.add_argument("--ids-min", type=float, default=0.0004, help="share of the frame from which a shape carries its number on the map (default 0.0004)")
    p.add_argument("--crop", help="zone x,y,w,h to enlarge on a separate map, where every shape carries its number")
    p.add_argument("--zoom", type=float, default=3.0, help="zoom of the --crop map (default 3)")
    p.add_argument("--list", action="store_true", help="compact list of all shapes (number, box, tint, silhouette); with --crop, only those in the zone")
    p.set_defaults(func=cmd_regions)

    p = sub.add_parser("layers", help="files the shapes of a tableau into elements and depth layers; rejects an incomplete survey → tableaux/<name>/")
    add_workdir(p)
    p.add_argument("--spec", help="analyst's survey (JSON): image, layers, elements, shapes or boxes of each element")
    p.add_argument("--all", action="store_true", help="redoes the card of every survey in notes/tableaux/, each with the segmentation setting already cached for its frame")
    p.add_argument("--no-drawing", action="store_true", help="does not write the vector drawing of the tableau (drawing.svg)")
    p.add_argument("--refresh", action="store_true", help="re-segments and re-measures the frame before redoing the card (after an update of the measurement)")
    p.add_argument("--tolerance", type=float, default=0.02, help="share of the frame that may stay without an element (default 0.02)")
    p.add_argument("--step", type=float, default=5.0)
    p.add_argument("--min-area", type=int, default=40)
    p.add_argument("--show", help="name of an element: also writes an enlarged map of its shapes, each with its number (to correct the survey)")
    p.add_argument("--leftovers", action="store_true", help="shows every shape left without an element (number, box, tint), not only the twelve largest")
    p.set_defaults(func=cmd_layers)

    p = sub.add_parser("tableaux", help="list of the tableaux to survey (one held frame per shot and per state of a long take) → notes/tableaux/index.json + sheets; --status: how far the survey has got")
    add_workdir(p)
    p.add_argument("--exclude", help="ranges to leave out, for example live-action footage: f56481-f62087,f9433-f9500")
    p.add_argument("--delta", type=float, default=11.0, help="mean gap between two thumbnails (levels) from which two held frames of the same shot are two states (default 11)")
    p.add_argument("--max-per-shot", type=int, default=6, help="maximum states kept per shot (default 6)")
    p.add_argument("--status", action="store_true", help="rereads the cards in tableaux/, writes tableaux/INDEX.md, and fails if tableaux are left to survey")
    p.set_defaults(func=cmd_tableaux)


def slug(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "unnamed"


# --------------------------------------------------------------------------
# Cutting a frame into shapes
# --------------------------------------------------------------------------


def _fill_unlabeled(markers):
    """Unlabeled pixels (edges, leftovers) take the label of the nearest labeled pixel."""
    from scipy import ndimage

    bad = markers <= 0
    if not bad.any():
        return markers
    idx = ndimage.distance_transform_edt(bad, return_distances=False, return_indices=True)
    return markers[idx[0], idx[1]]


def _compact(labels):
    import numpy as np

    uniq, inv = np.unique(labels, return_inverse=True)
    return (inv.reshape(labels.shape) + 1).astype(np.int32), len(uniq)


def _pairs(labels, n, d=1, mask=None, values=None):
    """Pairs of neighboring shapes at distance d (horizontally and vertically) → keys, counts, and mean gap of `values`."""
    import numpy as np

    keys, diffs = [], []
    for a, b, sl_a, sl_b in ((labels[:, :-d], labels[:, d:], (slice(None), slice(None, -d)), (slice(None), slice(d, None))),
                              (labels[:-d, :], labels[d:, :], (slice(None, -d), slice(None)), (slice(d, None), slice(None)))):
        ok = a != b
        if mask is not None:
            ok &= mask[sl_a] & mask[sl_b]
        la, lb = a[ok].astype(np.int64), b[ok].astype(np.int64)
        keys.append(np.minimum(la, lb) * (n + 1) + np.maximum(la, lb))
        if values is not None:
            diffs.append(np.abs(values[sl_a][ok] - values[sl_b][ok]).max(axis=1))
    key = np.concatenate(keys)
    if not len(key):
        return np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0)
    uk, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    mean = np.bincount(inv, weights=np.concatenate(diffs)) / cnt if values is not None else np.zeros(len(uk))
    return uk, cnt, mean


class _Union:
    def __init__(self, n):
        self.p = list(range(n + 1))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def join(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def segment(img, step: float = 5.0, min_area: int = 40, with_small: bool = False):
    """Cuts a BGR image into shapes → (label map from 1 to n sorted by decreasing area, shapes, absorbed small shapes).

    With `with_small`, also returns the map of absorbed small shapes (0: none; k: the k-th one), to draw them.

    1. An edge is a place where the color changes by more than `step` between two pixels 2 apart, on one of the three
       channels L, a, b: a slow gradient makes no edge, a tone-on-tone change makes one.
    2. Areas without edges are the seeds; a watershed gives the edge pixels back to the neighboring shape.
    3. Lines and dots too thin to have a seed are picked up separately (top-hat).
    4. Two neighboring shapes whose color does not change across their boundary are merged (edge caused by noise).
    5. Shapes of fewer than `min_area` pixels are counted with the shape that hosts them.
    """
    import cv2
    import numpy as np

    h, w = img.shape[:2]
    sm = cv2.medianBlur(img, 3)        # removes encoding noise without softening an edge, even a weak one (a bilateral filter merged neighboring tones)
    lab8 = cv2.cvtColor(sm, cv2.COLOR_BGR2LAB)
    lab = lab8.astype(np.int16)
    edge = np.zeros((h, w), bool)
    edge[:, 1:-1] |= np.abs(lab[:, 2:] - lab[:, :-2]).max(axis=2) > step
    edge[1:-1, :] |= np.abs(lab[2:, :] - lab[:-2, :]).max(axis=2) > step
    num, cc = cv2.connectedComponents((~edge).astype(np.uint8), connectivity=4)
    areas = np.bincount(cc.ravel(), minlength=num)
    keep = areas >= 6
    keep[0] = False
    markers = np.where(keep[cc], cc, 0).astype(np.int32)
    if not markers.any():
        markers[:] = 1
    cv2.watershed(sm, markers)
    labels, n = _compact(_fill_unlabeled(markers))
    interior = ~edge

    def means_of(lbl, count):
        flat = lbl.ravel()
        wi = interior.ravel().astype(np.float64)
        ni = np.bincount(flat, weights=wi, minlength=count + 1)
        na = np.bincount(flat, minlength=count + 1).astype(np.float64)
        out = np.zeros((count + 1, 3))
        for c in range(3):
            v = lab[:, :, c].ravel().astype(np.float64)
            si = np.bincount(flat, weights=v * wi, minlength=count + 1)
            sa = np.bincount(flat, weights=v, minlength=count + 1)
            out[:, c] = np.where(ni >= 4, si / np.maximum(ni, 1), sa / np.maximum(na, 1))
        return out

    # 3. thin lines and dots: sharp local contrast, and a color far from that of the shape that swallowed them
    mean_lab = means_of(labels, n)
    kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    hat = np.zeros((h, w), np.float32)
    for c in range(3):
        ch = lab8[:, :, c]
        hat = np.maximum(hat, cv2.morphologyEx(ch, cv2.MORPH_TOPHAT, kern).astype(np.float32))
        hat = np.maximum(hat, cv2.morphologyEx(ch, cv2.MORPH_BLACKHAT, kern).astype(np.float32))
    far = np.abs(lab - mean_lab[labels]).max(axis=2) > 1.6 * step
    thin = ((hat > 2.2 * step) & far).astype(np.uint8)
    thin = cv2.morphologyEx(thin, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n2, cc2, st2, _ = cv2.connectedComponentsWithStats(thin, connectivity=8)
    if n2 > 1:
        ok2 = st2[:, cv2.CC_STAT_AREA] >= 4
        ok2[0] = False
        sel = ok2[cc2]
        labels = np.where(sel, n + cc2, labels)
        labels, n = _compact(labels)
        is_thin = np.zeros(n + 1, bool)
        is_thin[np.unique(labels[sel])] = True
    else:
        is_thin = np.zeros(n + 1, bool)

    # 4. merge the shapes that only a noise edge separates: same color on both sides, 4 pixels apart
    uk, cnt, mean = _pairs(labels, n, d=4, mask=interior, values=lab.astype(np.float32))
    uf = _Union(n)
    for k, c, m in zip(uk, cnt, mean):
        if c >= 6 and m < 0.5 * step:
            uf.join(int(k // (n + 1)), int(k % (n + 1)))
    root = np.array([uf.find(i) for i in range(n + 1)])
    thin_root = np.zeros(n + 1, bool)
    for i in range(1, n + 1):
        thin_root[root[i]] |= bool(is_thin[i])
    labels = root[labels]
    uniq, inv = np.unique(labels, return_inverse=True)
    labels = (inv.reshape(h, w) + 1).astype(np.int32)
    is_thin = np.concatenate([[False], thin_root[uniq]])
    n = len(uniq)

    # 4a. a shape with two distinct tones that their too-soft edge did not separate (a foot sinking into its shadow) is
    #     split between its two tones. A gradient does not have two distinct tones: its tints spread out, it stays whole.
    from scipy import ndimage

    for _ in range(2):
        flat = labels.ravel()
        cntl = np.bincount(flat, minlength=n + 1).astype(np.float64)
        sd = np.zeros(n + 1)
        for c in range(3):
            v = lab[:, :, c].ravel().astype(np.float64)
            m1 = np.bincount(flat, weights=v, minlength=n + 1) / np.maximum(cntl, 1)
            m2 = np.bincount(flat, weights=v * v, minlength=n + 1) / np.maximum(cntl, 1)
            sd = np.maximum(sd, np.sqrt(np.clip(m2 - m1 * m1, 0, None)))
        cand = [i for i in range(1, n + 1) if cntl[i] >= 300 and sd[i] >= 4.0]
        objs = ndimage.find_objects(labels)
        nxt = n
        for i in cand:
            sl = objs[i - 1]
            sub = labels[sl] == i
            px = lab[sl][sub].astype(np.float32)
            inner = interior[sl][sub]
            core = px[inner] if inner.sum() >= 50 else px
            mu = core.mean(axis=0)
            d = core - mu
            axis = np.linalg.eigh(d.T @ d / len(d))[1][:, -1]          # axis of greatest tint variation
            proj = d @ axis
            c0, c1 = (float(v) for v in np.percentile(proj, [20, 80]))
            for _it in range(12):
                g = proj > (c0 + c1) / 2
                if g.all() or not g.any():
                    break
                c0, c1 = float(proj[~g].mean()), float(proj[g].mean())
            g = proj > (c0 + c1) / 2
            if g.sum() < 30 or (~g).sum() < 30:
                continue
            within = math.sqrt((proj[g].var() * g.sum() + proj[~g].var() * (~g).sum()) / len(proj))
            if (c1 - c0) < 6 * max(within, 0.8) or (c1 - c0) < step:
                continue
            halves = np.zeros(sub.shape, np.uint8)
            halves[sub] = ((px - mu) @ axis > (c0 + c1) / 2).astype(np.uint8) + 1
            minor = 2 if (halves == 2).sum() <= (halves == 1).sum() else 1
            nc, ccm = cv2.connectedComponents((halves == minor).astype(np.uint8), connectivity=8)
            view = labels[sl]
            for k in range(1, nc):
                view[ccm == k] = nxt + k
            nxt += nc - 1
        if nxt == n:
            break
        flags = np.zeros(nxt + 1, bool)
        flags[:len(is_thin)] = is_thin
        uniq, inv = np.unique(labels, return_inverse=True)
        labels = (inv.reshape(h, w) + 1).astype(np.int32)
        is_thin = np.concatenate([[False], flags[uniq]])
        n = len(uniq)

    # 5. shapes that are too small join their most connected neighbor; their count and tints are kept
    area = np.bincount(labels.ravel(), minlength=n + 1)
    uk, cnt, _ = _pairs(labels, n, d=1)
    nb = {}
    for k, c in zip(uk, cnt):
        a, b = int(k // (n + 1)), int(k % (n + 1))
        nb.setdefault(a, []).append((int(c), b))
        nb.setdefault(b, []).append((int(c), a))
    mean_lab = means_of(labels, n)
    bgr_mean = np.zeros((n + 1, 3))
    for c in range(3):
        bgr_mean[:, c] = np.bincount(labels.ravel(), weights=img[:, :, c].ravel().astype(np.float64), minlength=n + 1) / np.maximum(area, 1)
    uf = _Union(n)
    grown = area.astype(np.int64).copy()
    absorbed = {}
    for i in sorted((i for i in range(1, n + 1) if area[i] < min_area), key=lambda i: area[i]):
        cands = [(c, j) for c, j in nb.get(i, []) if uf.find(j) != uf.find(i)]
        if not cands:
            continue
        target = uf.find(max(cands)[1])
        me = uf.find(i)
        big, small = (target, me) if grown[target] >= grown[me] else (me, target)
        uf.join(big, small)
        grown[big] += grown[small]
    root = np.array([uf.find(i) for i in range(n + 1)])
    for i in range(1, n + 1):
        if root[i] != i:
            absorbed.setdefault(int(root[i]), []).append((int(area[i]), tuple(int(v) for v in bgr_mean[i][::-1])))
    small = np.where(root[labels] != labels, labels, 0)
    labels = root[labels]
    uniq, inv, counts = np.unique(labels, return_inverse=True, return_counts=True)
    order = np.argsort(-counts, kind="stable")
    rank = np.empty(len(uniq), np.int64)
    rank[order] = np.arange(1, len(uniq) + 1)
    final = rank[inv].reshape(h, w).astype(np.int32)
    details = {int(rank[k]): absorbed[int(u)] for k, u in enumerate(uniq) if int(u) in absorbed}
    thin_final = np.zeros(len(uniq) + 1, bool)
    thin_final[rank] = is_thin[uniq]
    if with_small:
        su, sinv = np.unique(small, return_inverse=True)
        small = (sinv.reshape(h, w) + (0 if su[0] == 0 else 1)).astype(np.int32)
        return final, len(uniq), interior, details, thin_final, small
    return final, len(uniq), interior, details, thin_final


def _simplify(pos, cols, tol):
    """Keeps both ends of a tint profile, and the stops that deviate from the straight line by more than `tol` levels."""
    import numpy as np

    keep = [0, len(pos) - 1]
    while True:
        worst, at = tol, None
        for a, b in zip(keep[:-1], keep[1:]):
            for k in range(a + 1, b):
                u = (pos[k] - pos[a]) / (pos[b] - pos[a])
                dev = float(np.abs(cols[k] - (cols[a] + (cols[b] - cols[a]) * u)).max())
                if dev > worst:
                    worst, at = dev, k
        if at is None:
            return keep
        keep = sorted(keep + [at])


def _gradient(rgb, labels, rid, box, gxi, gyi):
    """Gradient of a shape: the tint read along its slope, in twelve slices → (description, geometry for the render) or (None, None).

    A gradient can have several stops (a sky blue, then gray, then pink): the ones that deviate from the straight line are kept.
    The shape is called "gradient" only if this profile explains its pixels: otherwise it is a mixed-tint shape.
    """
    import numpy as np

    x0, y0, x1, y1 = box
    ys, xs = np.nonzero(labels[y0:y1, x0:x1] == rid)
    if len(xs) < 400:
        return None, None
    if len(xs) > 60000:
        sel = np.random.default_rng(0).choice(len(xs), 60000, replace=False)
        ys, xs = ys[sel], xs[sel]
    cols = rgb[y0:y1, x0:x1][ys, xs]
    c = int(np.argmax(np.abs(gxi) * (x1 - x0) + np.abs(gyi) * (y1 - y0)))
    ang = math.atan2(gyi[c], gxi[c])
    ux, uy = math.cos(ang), math.sin(ang)
    t = (xs + x0) * ux + (ys + y0) * uy
    t0, t1 = (float(v) for v in np.percentile(t, [0.5, 99.5]))
    if t1 - t0 < 8:
        return None, None
    u = np.clip((t - t0) / (t1 - t0), 0, 1)
    nbin = 12
    idx = np.minimum((u * nbin).astype(int), nbin - 1)
    cnt = np.bincount(idx, minlength=nbin)
    means = np.stack([np.bincount(idx, weights=cols[:, k], minlength=nbin) / np.maximum(cnt, 1) for k in range(3)], axis=1)
    ok = cnt >= max(8, 0.002 * len(u))
    if ok.sum() < 3:
        return None, None
    pos, means = ((np.arange(nbin) + 0.5) / nbin)[ok], means[ok]
    pred = np.stack([np.interp(u, pos, means[:, k]) for k in range(3)], axis=1)
    # the gap to the profile, without the farthest twentieth of the pixels: a large shape carries absorbed small shapes and edge
    # pixels of a quite different tint, which made a clear gradient get rejected (a sky background counted as a flat)
    err = np.abs(cols - pred)
    keep = err.max(axis=1) <= np.percentile(err.max(axis=1), 95)
    res = float(np.sqrt((err[keep] ** 2).mean(axis=0)).max())
    span = float((means.max(axis=0) - means.min(axis=0)).max())
    if span < 16 or res > max(7.5, 0.15 * span):   # under 16 levels from one end to the other, it is a slightly noisy flat; above, the tolerated gap follows the span
        return None, None
    keep = _simplify(pos, means, 6.0)
    stops = [{"at": round(float((pos[k] - pos[0]) / (pos[-1] - pos[0])), 2), "fill": hex_of(means[k])} for k in keep]
    ta, tb = t0 + float(pos[0]) * (t1 - t0), t0 + float(pos[-1]) * (t1 - t0)
    desc = {"angle_deg": round(math.degrees(ang), 1), "from": stops[0]["fill"], "to": stops[-1]["fill"], "stops": stops, "span": round(span, 1),
            "axis": [round(ta * ux, 1), round(ta * uy, 1), round(tb * ux, 1), round(tb * uy, 1)],      # from the first to the last stop, in pixels
            "fit_error": round(res, 1)}          # mean gap, in levels, between this profile and the pixels: above 8, the gradient is only approximate (halo, second direction)
    return desc, (ux, uy, t0, t1, pos, means)


def silhouette_ends(S):
    """What sticks out of a solid silhouette, and the way its body ends on each side.

    A label with a small tip, a map bubble with a stem, a banner with two tips: read by their box alone, the first
    two pass for very rounded rectangles (the box corners are empty on the tip side) and the third for a pill (its
    ends are empty too). So the profile is read: the width of each row and the height of each column.

    S: boolean mask of the silhouette in its box. Returns (body, appendage, ends):
    - body: [x, y, width, height] in the box, without what sticks out;
    - appendage: None, or {"side", "kind" ("tip" that tapers or straight "stem"), "w", "len"};
    - ends: for each side of the body, ("straight" | "rounded" | "tip", length in pixels, position of the apex along the side, from 0 to 1).
    """
    import numpy as np

    bh, bw = S.shape
    body, app = [0, 0, bw, bh], None
    # a tip or a stem: narrow rows stuck to one edge, then the full width all at once
    for axis, sides in ((1, ("top", "bottom")), (0, ("left", "right"))):
        prof = S.sum(axis=axis).astype(float)
        n, full = len(prof), float(prof.max()) if prof.size else 0.0
        if full < 8:
            continue
        for side, seq in ((sides[0], prof), (sides[1], prof[::-1])):
            k = 0
            while k < n and seq[k] <= 0.45 * full:
                k += 1
            if not (6 <= k <= 0.6 * n and k + 1 < n and seq[k + 1] >= 0.75 * full):
                continue
            while k > 3 and seq[k - 1] > 2 * float(seq[:k - 1].max()):      # the last row, cut into by the edge of the body, belongs to the body
                k -= 1
            rest = n - k
            other = bw if axis == 1 else bh
            inner = S[k:, :] if side == "top" else S[:bh - k, :] if side == "bottom" else S[:, k:] if side == "left" else S[:, :bw - k]
            if inner.sum() < 0.85 * rest * other or min(rest, other) < 20:   # what remains is not a box: a tree and its trunk, not a label
                continue
            strip = S[:k, :] if side == "top" else S[bh - k:, :] if side == "bottom" else S[:, :k] if side == "left" else S[:, bw - k:]
            across = np.flatnonzero(strip.any(axis=0 if axis == 1 else 1))
            if across.size == 0 or across[-1] - across[0] + 1 > 1.5 * float(seq[:k].max()):   # two legs do not make a tip
                continue
            flush = across[0] < 0.03 * other or across[-1] > 0.97 * other - 1
            if flush and (float(seq[:k].max()) > 0.2 * other or k > 0.6 * rest):   # flush with a corner, only a small tip counts: a large step is an L of scenery
                continue
            if app is None or k > app["len"]:
                run = seq[:k]
                q25, q50, q75 = (float(v) for v in np.percentile(run, [25, 50, 75]))
                stem = q25 >= 0.75 * q75                                    # a stem keeps its width; a tip tapers
                app = {"side": side, "kind": "stem" if stem else "tip", "w": int(round(q50 if stem else float(run.max()))), "len": int(k)}
    if app:
        k = app["len"]
        body = {"top": [0, k, bw, bh - k], "bottom": [0, 0, bw, bh - k], "left": [k, 0, bw - k, bh], "right": [0, 0, bw - k, bh]}[app["side"]]
    bx, by, bl, bht = body
    B = S[by:by + bht, bx:bx + bl]
    ends = {}
    for side, prof, edge in (("left", B.sum(axis=0), B[:, :2]), ("right", B.sum(axis=0)[::-1], B[:, -2:]),
                             ("top", B.sum(axis=1), B[:2, :].T), ("bottom", B.sum(axis=1)[::-1], B[-2:, :].T)):
        full = float(prof.max()) if prof.size else 0.0
        if full <= 0:
            ends[side] = ("straight", 0, 0.5)
            continue
        g = prof / full
        p = int(np.argmax(g >= 0.92))                           # the first position where the body has its full thickness
        tip = np.flatnonzero(edge.any(axis=1))                  # the apex of the end: where the shape touches this side of its box
        at = float((tip.mean() + 0.5) / max(1, edge.shape[0])) if tip.size else 0.5
        if p <= 1:
            ends[side] = ("straight", 0, at)
        elif p >= 3 and g[0] <= 0.35 and float(g[:p].mean()) <= 0.56:   # a slanted straight edge: the mean is 0.46; a circular arc, 0.66
            ends[side] = ("tip", int(round(p / 0.92)), at)
        else:
            ends[side] = ("rounded", p, at)
    return body, app, ends


def ends_card(r: dict) -> dict:
    """The body of a shape and what sticks out of it, or its tips, in the words of the card (nothing for a shape without tip or stem)."""
    out = {}
    if r.get("appendage"):
        a = r["appendage"]
        out["body"] = r["body"]
        out["appendage"] = {"kind": a["kind"], "side": a["side"], "width": a["w"], "length": a["len"]}
    if r.get("tips"):
        out["tips"] = {"sides": r["tips"]["sides"], "length": r["tips"]["len"]}
    return out


def measure_regions(img, labels, n, interior, details, thin, shapes_max: int = 1500):
    """Measures each shape of a label map → list of dicts, largest first."""
    import cv2
    import numpy as np
    from scipy import ndimage

    from .cmd_color import _corner_radius

    h, w = labels.shape
    flat = labels.ravel()
    area = np.bincount(flat, minlength=n + 1).astype(np.float64)
    wi = interior.ravel().astype(np.float64)
    ni = np.bincount(flat, weights=wi, minlength=n + 1)
    use = np.where(ni >= 12, 1.0, 0.0)[flat] * wi + np.where(ni >= 12, 0.0, 1.0)[flat]   # interior pixels; failing that, all of them
    nn = np.maximum(np.bincount(flat, weights=use, minlength=n + 1), 1)
    yy, xx = np.mgrid[0:h, 0:w]
    X, Y = xx.ravel().astype(np.float64), yy.ravel().astype(np.float64)

    def acc(v):
        return np.bincount(flat, weights=v * use, minlength=n + 1)

    mx, my = acc(X) / nn, acc(Y) / nn
    sxx, syy, sxy = acc(X * X) - nn * mx * mx, acc(Y * Y) - nn * my * my, acc(X * Y) - nn * mx * my
    det = sxx * syy - sxy * sxy
    rgb = img[:, :, ::-1].astype(np.float64)
    mean = np.zeros((n + 1, 3))
    gx, gy, resid = np.zeros((n + 1, 3)), np.zeros((n + 1, 3)), np.zeros((n + 1, 3))
    for c in range(3):
        v = rgb[:, :, c].ravel()
        mc = acc(v) / nn
        sxc, syc = acc(X * v) - nn * mx * mc, acc(Y * v) - nn * my * mc
        ok = det > 1e-6
        gxc = np.where(ok, (sxc * syy - syc * sxy) / np.where(ok, det, 1), 0.0)
        gyc = np.where(ok, (syc * sxx - sxc * sxy) / np.where(ok, det, 1), 0.0)
        var = acc(v * v) / nn - mc * mc
        expl = (gxc * sxc + gyc * syc) / nn
        mean[:, c], gx[:, c], gy[:, c] = mc, gxc, gyc
        resid[:, c] = np.sqrt(np.clip(var - expl, 0, None))

    uk, cnt, _ = _pairs(labels, n, d=1)
    nb = {i: [] for i in range(1, n + 1)}
    for k, c in zip(uk, cnt):
        a, b = int(k // (n + 1)), int(k % (n + 1))
        nb[a].append((int(c), b))
        nb[b].append((int(c), a))
    border = np.zeros(n + 1, np.int64)
    sides = np.zeros((n + 1, 4), bool)
    for s, line in enumerate((labels[0], labels[-1], labels[:, 0], labels[:, -1])):
        u, c = np.unique(line, return_counts=True)
        border[u] += c
        sides[u, s] = True

    objs = ndimage.find_objects(labels)
    regions = []
    grads = {}
    for i in range(1, n + 1):
        sl = objs[i - 1]
        if sl is None:
            continue
        y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
        bw, bh = x1 - x0, y1 - y0
        m = mean[i]
        # gradient: the tint varies by at least 8 levels from one end of the box to the other along the fitted plane; its profile is then read
        span = np.abs(gx[i]) * bw + np.abs(gy[i]) * bh
        grad = None
        if span.max() >= 8 and area[i] >= 400:
            grad, geo = _gradient(rgb, labels, i, (x0, y0, x1, y1), gx[i], gy[i])
            if geo is not None:
                grads[i] = geo
        variation = None
        if grad is None and resid[i].max() >= 9 and area[i] >= 400:
            ys_, xs_ = np.nonzero(labels[y0:y1, x0:x1] == i)
            if len(xs_) > 20000:
                sel_ = np.random.default_rng(0).choice(len(xs_), 20000, replace=False)
                ys_, xs_ = ys_[sel_], xs_[sel_]
            cols_ = rgb[y0:y1, x0:x1][ys_, xs_]
            d_ = cols_ - cols_.mean(axis=0)
            proj_ = d_ @ np.linalg.eigh(d_.T @ d_ / len(d_))[1][:, -1]
            lo_, hi_ = np.percentile(proj_, [10, 90])
            variation = {"from": hex_of(cols_[proj_ <= lo_].mean(axis=0)), "to": hex_of(cols_[proj_ >= hi_].mean(axis=0))}
        per = sum(c for c, _ in nb[i]) + int(border[i])
        top = max(nb[i]) if nb[i] else None
        on = top[1] if top and border[i] == 0 and top[0] >= 0.8 * max(1, per) else None
        r = {"id": i, "x": int(x0), "y": int(y0), "w": int(bw), "h": int(bh), "cx": round(float(mx[i]), 1), "cy": round(float(my[i]), 1),
             "area_px": int(area[i]), "area_pct": round(100 * area[i] / (w * h), 4),
             "fill": hex_of(m), "fill_name": color_name(m), "gradient": grad, "mixed": bool(grad is None and resid[i].max() >= 9 and area[i] >= 400), "variation": variation,
             "rect_fill": round(float(area[i] / max(1, bw * bh)), 3), "cut_by_frame": [s for s, t in zip(("top", "bottom", "left", "right"), sides[i]) if t],
             "on": on, "thin": bool(thin[i]), "neighbors": [j for _, j in sorted(nb[i], reverse=True)[:8]]}
        if i in details:
            d = details[i]
            cols = {}
            for a_px, col in d:
                key = tuple(v // 16 * 16 + 8 for v in col)
                cols[key] = cols.get(key, 0) + 1
            r["details"] = {"count": len(d), "area_px": int(sum(a for a, _ in d)),
                            "colors": [{"fill": hex_of(k), "count": v} for k, v in sorted(cols.items(), key=lambda kv: -kv[1])[:4]]}
        regions.append(r)

    # silhouette: for shapes large enough to have one
    for r in regions[:shapes_max]:
        if r["area_px"] < 60:
            r["shape"] = "point" if max(r["w"], r["h"]) <= 12 else "line"
            continue
        x0, y0, bw, bh = r["x"], r["y"], r["w"], r["h"]
        sub = (labels[y0:y0 + bh, x0:x0 + bw] == r["id"]).astype(np.uint8)
        sub = cv2.copyMakeBorder(sub, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
        cnts, hier = cv2.findContours(sub, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        if not cnts:
            continue
        outer = [k for k in range(len(cnts)) if hier[0][k][3] < 0]
        k0 = max(outer, key=lambda k: cv2.contourArea(cnts[k]))
        c0 = cnts[k0]
        a0, p0 = cv2.contourArea(c0), cv2.arcLength(c0, True)
        hull = cv2.contourArea(cv2.convexHull(c0))
        r["holes"] = int(sum(1 for k in range(len(cnts)) if hier[0][k][3] == k0 and cv2.contourArea(cnts[k]) >= 6))
        r["solidity"] = round(float(a0 / hull), 3) if hull > 0 else 1.0
        circ = float(4 * math.pi * a0 / (p0 * p0)) if p0 > 0 else 0.0
        r["circularity"] = round(min(1.0, circ), 3)
        sil = np.zeros((h, w), np.uint8)
        cv2.drawContours(sil, [c0 + np.array([[x0 - 1, y0 - 1]])], -1, 1, -1)
        if not r["cut_by_frame"]:
            # the shape around the outer contour: the one found in a 2 px ring around the solid silhouette
            ya, yb, xa, xb = max(0, y0 - 3), min(h, y0 + bh + 3), max(0, x0 - 3), min(w, x0 + bw + 3)
            win = sil[ya:yb, xa:xb]
            ring = (cv2.dilate(win, np.ones((5, 5), np.uint8)) > 0) & (win == 0)
            around, cnt_a = np.unique(labels[ya:yb, xa:xb][ring], return_counts=True)
            keep_a = around != r["id"]
            if keep_a.any():
                k_top = int(np.argmax(np.where(keep_a, cnt_a, 0)))
                r["on"] = int(around[k_top]) if cnt_a[k_top] >= 0.8 * cnt_a[keep_a].sum() else None
        S = sil[y0:y0 + bh, x0:x0 + bw].astype(bool)
        fillr = float(S.sum()) / max(1, bw * bh)
        cut = r["cut_by_frame"]
        # the body of the shape, without the tip or stem sticking out of it, and the way it ends on each side
        body, app, ends = silhouette_ends(S) if not cut and min(bw, bh) >= 10 and fillr >= 0.7 else ([0, 0, bw, bh], None, {})
        cx, cy, cw, ch = body
        fillc = float(S[cy:cy + ch, cx:cx + cw].sum()) / max(1, cw * ch)
        # an overlay tip has its apex in the middle of the side; a slanted cut end of scenery has it in a corner
        tips = {s: ln for s, (kind, ln, at) in ends.items() if kind == "tip" and ln >= 0.2 * min(cw, ch) and 0.3 <= at <= 0.7}
        opposite = {"left": "right", "right": "left", "top": "bottom", "bottom": "top"}
        clean = False
        if tips and fillc >= 0.7 and min(cw, ch) >= 20:         # and the shape is convex: a banner, a marker, not a piece of landscape
            pts = cv2.findNonZero(S[cy:cy + ch, cx:cx + cw].astype(np.uint8))
            hull_c = cv2.contourArea(cv2.convexHull(pts)) if pts is not None and len(pts) >= 3 else 0.0
            clean = hull_c > 0 and float(S[cy:cy + ch, cx:cx + cw].sum()) / hull_c >= 0.93
        lens = sorted(tips.values())
        two_tips = clean and (set(tips) == {"left", "right"} and cw >= 1.5 * ch or set(tips) == {"top", "bottom"} and ch >= 1.5 * cw) and lens[0] >= 0.65 * lens[-1]
        one_tip = clean and len(tips) == 1 and ends[opposite[next(iter(tips))]][0] == "straight"
        radius = 0.0 if two_tips or one_tip else _corner_radius(sil, x0 + cx, y0 + cy, cw, ch) if fillc >= 0.7 and min(cw, ch) >= 10 else 0.0
        r["corner_radius_px"] = round(float(radius), 1)
        if app:
            r["body"] = [x0 + cx, y0 + cy, cw, ch]
            r["appendage"] = app
        if two_tips or one_tip:
            r["tips"] = {"sides": sorted(tips), "len": int(round(sum(tips.values()) / len(tips)))}
        if ("left" in cut and "right" in cut) or ("top" in cut and "bottom" in cut):
            shape = "edge-to-edge band"
        elif two_tips:
            shape = "two-tipped band"
        elif one_tip:
            shape = "one-tipped box"
        elif abs(cw - ch) <= max(2, 0.08 * cw) and abs(fillc - math.pi / 4) < 0.06:
            shape = "disc"
        elif not app and r["circularity"] >= 0.86 and fillr < 0.84:
            shape = "oval"
        elif fillc >= 0.7 and radius >= 0.46 * min(cw, ch):
            shape = "pill"
        elif fillc >= 0.9 and radius < 1.5:
            shape = "rectangle"
        elif fillc >= 0.7:
            shape = "rounded rectangle"
        elif max(bw, bh) >= 6 * max(1, min(bw, bh)) or (r["thin"] and r["solidity"] < 0.5):
            shape = "line"
        else:
            shape = "free shape"
        r["shape"] = shape
    depth = {r["id"]: r["on"] for r in regions}
    for r in regions:
        d, cur, seen = 0, r["on"], set()
        while cur and cur not in seen:
            seen.add(cur)
            d, cur = d + 1, depth.get(cur)
        r["depth"] = d
    return regions, {"mean": mean, "grads": grads}


def render_flat(labels, regions, fit):
    """"Flats" image: each shape rendered in its measured tint, its gradients on the fitted plane."""
    import numpy as np

    out = fit["mean"][labels]
    by_id = {r["id"]: r for r in regions}
    for rid, (ux, uy, t0, t1, pos, means) in fit["grads"].items():
        r = by_id[rid]
        x0, y0 = r["x"], r["y"]
        ys, xs = np.nonzero(labels[y0:y0 + r["h"], x0:x0 + r["w"]] == rid)
        u = np.clip(((xs + x0) * ux + (ys + y0) * uy - t0) / (t1 - t0), 0, 1)
        for k in range(3):
            out[y0 + ys, x0 + xs, k] = np.interp(u, pos, means[:, k])
    return np.clip(out, 0, 255).astype(np.uint8)[:, :, ::-1]


def _anchor(labels, r):
    """Innermost point of a shape: where to put its number."""
    import cv2
    import numpy as np

    sub = (labels[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]] == r["id"]).astype(np.uint8)
    sub = cv2.copyMakeBorder(sub, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
    d = cv2.distanceTransform(sub, cv2.DIST_L2, 3)
    y, x = np.unravel_index(int(np.argmax(d)), d.shape)
    return r["x"] + x - 1, r["y"] + y - 1


def draw_map(base, labels, regions, min_px: int, scale: float = 1.0, crop=None):
    """Numbered map: the frame in flats, the boundaries as a thin line, the number of shapes of at least min_px pixels."""
    import cv2
    import numpy as np

    h, w = labels.shape
    x0, y0, cw, ch = crop if crop else (0, 0, w, h)
    lab = labels[y0:y0 + ch, x0:x0 + cw]
    vis = base[y0:y0 + ch, x0:x0 + cw].copy()
    if scale != 1.0:
        vis = cv2.resize(vis, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
        lab = cv2.resize(lab, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
    edge = np.zeros(lab.shape, bool)
    edge[:, 1:] |= lab[:, 1:] != lab[:, :-1]
    edge[1:, :] |= lab[1:, :] != lab[:-1, :]
    luma = vis.astype(np.float32).mean(axis=2)
    vis[edge & (luma < 110)] = (235, 235, 235)
    vis[edge & (luma >= 110)] = (25, 25, 25)
    fs = 0.42 if scale <= 1.2 else 0.5
    for r in regions:
        if r["area_px"] < min_px:
            continue
        ax, ay = _anchor(labels, r)
        if not (x0 <= ax < x0 + cw and y0 <= ay < y0 + ch):
            continue
        txt = str(r["id"])
        (tw, th), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, fs, 1)
        px, py = int((ax - x0) * scale - tw / 2), int((ay - y0) * scale + th / 2)
        px, py = max(1, min(vis.shape[1] - tw - 1, px)), max(th + 1, min(vis.shape[0] - 2, py))
        cv2.putText(vis, txt, (px, py), cv2.FONT_HERSHEY_SIMPLEX, fs, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(vis, txt, (px, py), cv2.FONT_HERSHEY_SIMPLEX, fs, (255, 255, 255), 1, cv2.LINE_AA)
    return vis


def tints(items, tol: float = 12.0):
    """Groups shapes by close tint → [{color, share, shapes}] from the most widespread to the least."""
    import numpy as np

    groups = []
    for r in sorted(items, key=lambda r: -r["area_px"]):
        c = np.array(rgb_of_hex(r["fill"]), float)
        for g in groups:
            if np.abs(g["c"] / g["a"] - c).max() <= tol:
                g["c"] += c * r["area_px"]
                g["a"] += r["area_px"]
                g["n"] += 1
                break
        else:
            groups.append({"c": c * r["area_px"], "a": float(r["area_px"]), "n": 1})
    total = sum(g["a"] for g in groups) or 1.0
    return [{"color": hex_of(g["c"] / g["a"]), "name": color_name(g["c"] / g["a"]), "share": round(g["a"] / total, 4), "shapes": g["n"]}
            for g in sorted(groups, key=lambda g: -g["a"])]


def analyse_frame(wd: Workdir, f: int, step: float, min_area: int):
    """Cuts and measures a frame; writes probes/regions_f….json and the label map; returns (image, labels, survey)."""
    import cv2
    import numpy as np

    img = wd.video().get(f)
    labels, n, interior, details, thin, small = segment(img, step, min_area, with_small=True)
    regions, fit = measure_regions(img, labels, n, interior, details, thin)
    h, w = labels.shape
    flat_img = render_flat(labels, regions, fit)
    pal = tints(regions)
    area = np.array([r["area_px"] for r in regions], float)
    grad_area = sum(r["area_px"] for r in regions if r["gradient"])
    cum = np.cumsum([t["share"] for t in pal])
    shapes = {}
    for r in regions:
        shapes[r.get("shape", "unclassified")] = shapes.get(r.get("shape", "unclassified"), 0) + 1
    small_n = sum(r["details"]["count"] for r in regions if "details" in r)
    small_a = sum(r["details"]["area_px"] for r in regions if "details" in r)
    stats = {"shapes": len(regions), "small_shapes_counted_with_host": small_n,
             "flat_share": round(1 - grad_area / (w * h), 4), "gradient_share": round(grad_area / (w * h), 4),
             "tints_for_90_pct_of_frame": int(np.searchsorted(cum, 0.9) + 1), "tints_total": len(pal),
             "median_shape_area_px": int(np.median(area)), "shapes_over_1_pct": int((area >= 0.01 * w * h).sum()),
             "silhouettes": dict(sorted(shapes.items(), key=lambda kv: -kv[1])),
             "mixed_tint_shapes": int(sum(1 for r in regions if r["mixed"]))}
    name = f"regions_f{f:04d}"
    out = {"frame": f, "time": round(f / wd.fps, 3), "size": [w, h], "params": {"step": step, "min_area": min_area},
           "note": ("a shape = a color area bounded by sharp edges (flat or gradient); x, y, w, h in video pixels; \"on\" = number of the shape "
                    "it rests on; shapes of fewer than min_area pixels are counted in the \"details\" of their host, and their area in the host's: "
                    "the areas add up to the whole frame"),
           "stats": stats, "palette": pal[:40], "small": {"count": small_n, "area_px": int(small_a)}, "regions": regions}
    save_json(wd.probes_dir / f"{name}.json", out)
    cv2.imwrite(str(wd.probes_dir / f"{name}_labels.png"), labels.astype(np.uint16))
    cv2.imwrite(str(wd.probes_dir / f"{name}_small.png"), np.minimum(small, 65535).astype(np.uint16))
    save_image(wd.probes_dir / f"{name}_flats.png", flat_img)
    return img, labels, out, flat_img


def cmd_regions(args):
    wd = Workdir(args.workdir)
    f = int(round(parse_time(args.t, wd.fps) * wd.fps))
    img, labels, out, flat_img = analyse_frame(wd, f, args.step, args.min_area)
    h, w = labels.shape
    regions, st = out["regions"], out["stats"]
    name = f"regions_f{f:04d}"
    path = save_image(wd.probes_dir / f"{name}.png", draw_map(flat_img, labels, regions, int(args.ids_min * w * h)))
    print(f"frame f{f:04d} ({tc(f / wd.fps)}) · {st['shapes']} shapes, {st['small_shapes_counted_with_host']} smaller ones counted with their host")
    print(f"flats {100 * st['flat_share']:.1f}% of the frame, gradients {100 * st['gradient_share']:.1f}% · {st['tints_for_90_pct_of_frame']} tints cover 90% of the frame "
          f"({st['tints_total']} in total) · silhouettes: " + ", ".join(f"{v} {k}" for k, v in list(st["silhouettes"].items())[:6]))
    print("    #      x      y      w      h   share  tint     silhouette          rests on")
    for r in regions[:28]:
        g = (" gradient " + " → ".join(s_["fill"] for s_ in r["gradient"]["stops"]) + f" ({r['gradient']['angle_deg']:.0f}°)") if r["gradient"] else ""
        print(f"  {r['id']:>4}  {r['x']:>5}  {r['y']:>5}  {r['w']:>5}  {r['h']:>5}  {r['area_pct']:>5.2f}%  {r['fill']}  {r.get('shape', ''):<18}  {r['on'] or '—'}{g}")
    if len(regions) > 28:
        print(f"   … and {len(regions) - 28} more in {name}.json")
    print(f"→ {path}  (numbered map) · {name}_flats.png (the frame in flats) · {name}.json")
    if args.list:
        cb = parse_box(args.crop, w, h) if args.crop else (0, 0, w, h)
        inside = [r for r in regions if cb[0] <= r["cx"] < cb[0] + cb[2] and cb[1] <= r["cy"] < cb[1] + cb[3]]
        print(f"{len(inside)} shapes" + (f" in the zone {cb[0]},{cb[1]} {cb[2]}×{cb[3]}" if args.crop else "") + " (number · x,y · w×h · tint · silhouette):")
        for r in inside:
            print(f"  {r['id']} · {r['x']},{r['y']} · {r['w']}×{r['h']} · {r['fill']} · {r.get('shape', '')}")
    if args.crop:
        crop = parse_box(args.crop, w, h)
        zp = save_image(wd.probes_dir / f"{name}_crop{crop[0]}-{crop[1]}-{crop[2]}-{crop[3]}.png",
                        draw_map(flat_img, labels, regions, args.min_area, args.zoom, crop))
        print(f"→ {zp}  (zone enlarged ×{args.zoom:g}, every shape numbered)")
    return 0


# --------------------------------------------------------------------------
# Filing by elements and by layers
# --------------------------------------------------------------------------


def _load_regions(wd: Workdir, f: int, step: float, min_area: int):
    import cv2

    name = f"regions_f{f:04d}"
    jp, lp, ap = wd.probes_dir / f"{name}.json", wd.probes_dir / f"{name}_labels.png", wd.probes_dir / f"{name}_flats.png"
    if jp.exists() and lp.exists() and ap.exists():
        out = load_json(jp)
        if out.get("params") == {"step": step, "min_area": min_area}:
            return wd.video().get(f), cv2.imread(str(lp), cv2.IMREAD_UNCHANGED).astype("int32"), out, cv2.imread(str(ap))
    return analyse_frame(wd, f, step, min_area)


def _load_small(wd: Workdir, f: int, img, labels, step: float, min_area: int):
    """Map of the small shapes of a frame (those the segmentation counts with their host), or None if it cannot be recovered.

    A frame segmented before this map existed is segmented again: the map is kept only if the segmentation lands on the same shapes.
    """
    import cv2
    import numpy as np

    sp = wd.probes_dir / f"regions_f{f:04d}_small.png"
    if sp.exists():
        return cv2.imread(str(sp), cv2.IMREAD_UNCHANGED).astype("int32")
    again, *_rest, small = segment(img, step, min_area, with_small=True)
    if again.shape != labels.shape or not np.array_equal(again, labels):
        return None
    cv2.imwrite(str(sp), np.minimum(small, 65535).astype(np.uint16))
    return small


def _gradient_axis(labels, r):
    """Axis of a gradient measured before the segmentation kept it: redoes the computation of `_gradient` from its angle."""
    import numpy as np

    g = r["gradient"]
    if g.get("axis"):
        return g["axis"]
    x0, y0 = r["x"], r["y"]
    ys, xs = np.nonzero(labels[y0:y0 + r["h"], x0:x0 + r["w"]] == r["id"])
    if len(xs) > 60000:
        sel = np.random.default_rng(0).choice(len(xs), 60000, replace=False)
        ys, xs = ys[sel], xs[sel]
    ux, uy = math.cos(math.radians(g["angle_deg"])), math.sin(math.radians(g["angle_deg"]))
    t = (xs + x0) * ux + (ys + y0) * uy
    t0, t1 = (float(v) for v in np.percentile(t, [0.5, 99.5]))
    u = np.clip((t - t0) / max(t1 - t0, 1e-9), 0, 1)
    cnt = np.bincount(np.minimum((u * 12).astype(int), 11), minlength=12)
    ok = np.nonzero(cnt >= max(8, 0.002 * len(u)))[0]
    lo, hi = ((ok[0] + 0.5) / 12, (ok[-1] + 0.5) / 12) if len(ok) else (0.0, 1.0)
    ta, tb = t0 + lo * (t1 - t0), t0 + hi * (t1 - t0)
    return [round(ta * ux, 1), round(ta * uy, 1), round(tb * ux, 1), round(tb * uy, 1)]


def _color_field(img, own, cell: int = 24, cap=(64, 36)):
    """Color field of a shape: its mean tint per cell of about `cell` pixels → small BGR image (a few dozen pixels).

    For what neither a flat nor a straight gradient renders: a halo, a vignette, a gradient that turns. The cells the shape
    does not touch are filled step by step, so that the enlarged image stays smooth up to the edge of the shape.
    """
    import cv2
    import numpy as np

    h_, w_ = own.shape
    gw, gh = int(np.clip(round(w_ / cell), 2, cap[0])), int(np.clip(round(h_ / cell), 2, cap[1]))
    inner = cv2.erode(own.astype(np.uint8), np.ones((3, 3), np.uint8))
    m = (inner if inner.sum() >= 0.5 * own.sum() else own).astype(np.float32)
    num = cv2.resize(img.astype(np.float32) * m[..., None], (gw, gh), interpolation=cv2.INTER_AREA)
    den = cv2.resize(m, (gw, gh), interpolation=cv2.INTER_AREA)
    ok = den > 0.02
    grid = np.where(ok[..., None], num / np.maximum(den, 1e-6)[..., None], 0).astype(np.float32)
    k = np.ones((3, 3), np.float32)
    for _ in range(gw + gh):
        if ok.all():
            break
        okf = ok.astype(np.float32)
        sm = cv2.filter2D(grid * okf[..., None], -1, k, borderType=cv2.BORDER_CONSTANT)
        c = cv2.filter2D(okf, -1, k, borderType=cv2.BORDER_CONSTANT)
        fill = (~ok) & (c > 0)
        grid[fill] = sm[fill] / c[fill][..., None]
        ok = ok | fill
    return np.clip(grid + 0.5, 0, 255).astype(np.uint8)


def _drawing(img, labels, regions, groups, small, title: str, tol: float | None = None):
    """The vector drawing of a tableau → (SVG text, BGR check render, stats).

    `groups`: [(layer name, [(element name, [shape numbers])])], in painting order. Each measured shape becomes a path,
    in its tint or its gradient. A shape painted before another one runs 2 pixels under it, and its holes are filled when
    everything they contain is painted later: no gap between two shapes, and a background stays in one piece.
    """
    import base64
    import html

    import cv2
    import numpy as np
    from scipy import ndimage

    from . import tracer

    def _shade(spec, x0, y0, bw_, bh_):
        """BGR tint of a fill over a window: flat, straight gradient or color field."""
        if spec[0] == "flat":
            return np.broadcast_to(np.array(spec[1][::-1], np.float32), (bh_, bw_, 3))
        if spec[0] == "grad":
            ax, stops = spec[1], spec[2]
            dx, dy = ax[2] - ax[0], ax[3] - ax[1]
            yy, xx = np.mgrid[y0:y0 + bh_, x0:x0 + bw_].astype(np.float32)
            u = np.clip(((xx - ax[0]) * dx + (yy - ax[1]) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
            ats = [a_ for a_, _ in stops]
            return np.stack([np.interp(u, ats, [c[k] for _, c in stops]) for k in (2, 1, 0)], axis=2).astype(np.float32)
        (fx, fy, fw, fh), up, mean = spec[1], spec[2], spec[3]
        out = np.empty((bh_, bw_, 3), np.float32)
        out[:] = np.array(mean[::-1], np.float32)
        ax0, ay0, ax1, ay1 = max(x0, fx), max(y0, fy), min(x0 + bw_, fx + fw), min(y0 + bh_, fy + fh)
        if ax1 > ax0 and ay1 > ay0:
            out[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0] = up[ay0 - fy:ay1 - fy, ax0 - fx:ax1 - fx]
        return out

    tol = tracer.TOL if tol is None else tol
    h, w = labels.shape
    pad, grow = 3, np.ones((5, 5), np.uint8)
    k3 = np.ones((3, 3), np.uint8)
    nmax = int(labels.max())
    cnt_px = np.maximum(np.bincount(labels.ravel(), minlength=nmax + 1), 1)
    lab_img = cv2.cvtColor(img.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)
    mean_lab = np.stack([np.bincount(labels.ravel(), weights=lab_img[:, :, c].ravel(), minlength=nmax + 1) / cnt_px for c in range(3)], axis=1)

    def blend(col, around):
        """The neighboring shape into which to merge a color that is only the blend of two neighbors (edge blur), or None."""
        ids = [int(i) for i, _ in around[:4]]
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                a, b = mean_lab[ids[i]], mean_lab[ids[j]]
                d2 = float((b - a) @ (b - a))
                if d2 < 36:                                     # two neighbors of the same tint: nothing to blend
                    continue
                t = float(((col - a) @ (b - a)) / d2)
                if 0.08 < t < 0.92 and float(np.linalg.norm(col - (a + t * (b - a)))) <= 8.0:
                    return ids[i] if t < 0.5 else ids[j]
        return None

    # edge residues among the shapes: narrow (one pixel of erosion removes most of them), straddling two neighbors, in the color of their blend
    objs0 = ndimage.find_objects(labels)
    merge = {}
    for rid, r in regions.items():
        if r["area_px"] > 0.004 * w * h or r.get("gradient") or objs0[rid - 1] is None:
            continue
        sl = objs0[rid - 1]
        y0, y1, x0, x1 = max(0, sl[0].start - 2), min(h, sl[0].stop + 2), max(0, sl[1].start - 2), min(w, sl[1].stop + 2)
        m = (labels[y0:y1, x0:x1] == rid).astype(np.uint8)
        if int(cv2.erode(m, k3).sum()) > 0.15 * r["area_px"]:
            continue
        ring = (cv2.dilate(m, k3) > 0) & (m == 0)
        ids, c = np.unique(labels[y0:y1, x0:x1][ring], return_counts=True)
        if len(ids) < 2:
            continue
        to = blend(mean_lab[rid], sorted(zip(ids.tolist(), c.tolist()), key=lambda t: -t[1]))
        if to is not None:
            merge[rid] = to
    lut = np.arange(nmax + 1)
    for rid in merge:
        to, seen = merge[rid], {rid}
        while to in merge and to not in seen:
            seen.add(to)
            to = merge[to]
        lut[rid] = to
    merge = {rid: int(lut[rid]) for rid in merge if int(lut[rid]) != rid and int(lut[rid]) not in merge}
    lut = np.arange(nmax + 1)
    for rid, to in merge.items():
        lut[rid] = to
    labels = lut[labels]
    groups = [(layer, [(el, [rid for rid in ids if rid not in merge]) for el, ids in els]) for layer, els in groups]
    lab = cv2.copyMakeBorder(labels.astype(np.int32), pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    seq = [rid for _, els in groups for _, ids in els for rid in ids]
    rank = np.zeros(nmax + 1, np.int32)
    rank[seq] = np.arange(1, len(seq) + 1)
    rk = rank[lab]
    objs = ndimage.find_objects(lab)
    H, W = lab.shape
    paths = {}
    for rid in seq:
        sl = objs[rid - 1]
        if sl is None:
            continue
        y0, y1, x0, x1 = max(0, sl[0].start - 4), min(H, sl[0].stop + 4), max(0, sl[1].start - 4), min(W, sl[1].stop + 4)
        own = lab[y0:y1, x0:x1] == rid
        later = rk[y0:y1, x0:x1] > rank[rid]
        m = own | ((cv2.dilate(own.astype(np.uint8), grow) > 0) & later)
        holes = ndimage.binary_fill_holes(m) & ~m
        if holes.any():
            nh, cc = cv2.connectedComponents(holes.astype(np.uint8), connectivity=4)
            for k in range(1, nh):
                comp = cc == k
                if later[comp].all():
                    m |= comp
        paths[rid] = tracer.trace(m, tol, offset=(x0 - pad, y0 - pad))

    # the small shapes: drawn on top of their host, in the same element
    smalls = {}
    n_small = skipped = n_blur = 0
    if small is not None and small.any():
        rgb = img[:, :, ::-1].astype(np.float64)
        for k, sl in enumerate(ndimage.find_objects(small), start=1):
            if sl is None:
                continue
            y0, y1, x0, x1 = max(0, sl[0].start - 2), min(h, sl[0].stop + 2), max(0, sl[1].start - 2), min(w, sl[1].stop + 2)
            m = small[y0:y1, x0:x1] == k
            if int(m.sum()) < 4:
                skipped += 1
                continue
            # a small shape straddling two shapes, in the color of their blend, is not a detail: it is the edge blur
            ring = (cv2.dilate(m.astype(np.uint8), k3) > 0) & ~m
            ids, c = np.unique(labels[y0:y1, x0:x1][ring], return_counts=True)
            if len(ids) >= 2 and blend(lab_img[y0:y1, x0:x1][m].mean(axis=0), sorted(zip(ids.tolist(), c.tolist()), key=lambda t: -t[1])) is not None:
                n_blur += 1
                continue
            carrier = int(np.bincount(labels[y0:y1, x0:x1][m]).argmax())
            smalls.setdefault(carrier, []).append((tracer.trace(m, min(tol, 0.45), offset=(x0, y0)), hex_of(rgb[y0:y1, x0:x1][m].mean(axis=0)), int(m.sum())))
            n_small += 1

    # the palette: two flats whose measured tints are less than 6 (ΔE) apart are the same tint, that of the larger one
    pal = []                                                   # [Lab tint, hex, area]

    def classify(hexa, area_, found: bool = True, gap: float = 6.0):
        """The nearest palette tint, within `gap`; otherwise a new tint if the shape is large enough to found one."""
        c = cv2.cvtColor(np.array([[rgb_of_hex(hexa)[::-1]]], np.uint8).astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)[0, 0]
        d = [float(np.linalg.norm(c - e[0])) for e in pal]
        if d and min(d) <= gap:
            k = int(np.argmin(d))
            pal[k][2] += area_
            return k
        if not found:
            return None
        pal.append([c, hexa, area_])
        return len(pal) - 1

    # only a shape of 150 pixels or more founds a tint: a smaller one takes the neighboring tint, or keeps its own
    for rid in sorted(seq, key=lambda i: -regions[i]["area_px"]):
        if not regions[rid].get("gradient"):
            big = regions[rid]["area_px"] >= 150
            kc = classify(regions[rid]["fill"], regions[rid]["area_px"], found=big, gap=6.0 if big else 10.0)
            if kc is not None:
                regions[rid] = {**regions[rid], "_class": kc}
    defs, body, items = [], [], []
    n_l = n_c = n_fields = 0
    for layer, els in groups:
        body.append(f'<g data-layer="{html.escape(layer, quote=True)}">')
        for el, ids in els:
            body.append(f' <g data-element="{html.escape(el, quote=True)}">')
            extra = []
            ref = None                                          # the gradient of the element's largest shape: its pieces extend it
            for rid in ids:
                path = paths.get(rid)
                if not path:
                    continue
                r = regions[rid]
                tint = pal[r["_class"]][1] if "_class" in r else r["fill"]
                fill, spec = None, ("flat", rgb_of_hex(tint))
                bx0, by0, bw_, bh_ = r["x"], r["y"], r["w"], r["h"]
                own = labels[by0:by0 + bh_, bx0:bx0 + bw_] == rid
                px = img[by0:by0 + bh_, bx0:bx0 + bw_].astype(np.float32)
                cur = np.broadcast_to(np.array(rgb_of_hex(r["fill"])[::-1], np.float32), px.shape)
                if r.get("gradient"):
                    ax = _gradient_axis(labels, r)
                    stops = r["gradient"]["stops"]
                    defs.append(f'<linearGradient id="d{rid}" gradientUnits="userSpaceOnUse" x1="{ax[0] + 0.5:.1f}" y1="{ax[1] + 0.5:.1f}" x2="{ax[2] + 0.5:.1f}" y2="{ax[3] + 0.5:.1f}">'
                                + "".join(f'<stop offset="{st["at"]:g}" stop-color="{st["fill"]}"/>' for st in stops) + "</linearGradient>")
                    fill, spec = f"url(#d{rid})", ("grad", ax, [(st["at"], rgb_of_hex(st["fill"])) for st in stops])
                    if r["area_px"] >= 3000:
                        cur = _shade(spec, bx0, by0, bw_, bh_)
                    if ref is None:
                        ref = (fill, spec)
                elif ref is not None and r["area_px"] >= 200:
                    # a piece of the same element, cut off from the rest by what passes in front (a sky between two posts): if it follows
                    # the gradient of the large shape better than its own tint, it extends it, otherwise the sky comes out in steps
                    cand = _shade(ref[1], bx0, by0, bw_, bh_)
                    e_flat, e_ref = float(np.sqrt(((px - cur) ** 2)[own].mean())), float(np.sqrt(((px - cand) ** 2)[own].mean()))
                    if e_ref <= 6.0 and e_ref <= e_flat + 1.5:
                        fill, spec, cur = ref[0], ref[1], cand
                # a large shape that neither the flat nor the straight gradient renders (halo, vignette): its color field, if it does clearly better
                if r["area_px"] >= 3000:
                    e_cur = float(np.sqrt(((px - cur) ** 2)[own].mean()))
                    if e_cur >= 4.0:
                        grid = _color_field(px, own)
                        up = cv2.resize(grid, (bw_, bh_), interpolation=cv2.INTER_LINEAR).astype(np.float32)
                        if float(np.sqrt(((px - up) ** 2)[own].mean())) <= 0.7 * e_cur:
                            b64 = base64.b64encode(cv2.imencode(".png", grid)[1].tobytes()).decode("ascii")
                            defs.append(f'<pattern id="p{rid}" patternUnits="userSpaceOnUse" x="{bx0 - 3}" y="{by0 - 3}" width="{bw_ + 6}" height="{bh_ + 6}">'
                                        f'<rect width="{bw_ + 6}" height="{bh_ + 6}" fill="{r["fill"]}"/>'
                                        f'<image x="3" y="3" width="{bw_}" height="{bh_}" preserveAspectRatio="none" href="data:image/png;base64,{b64}"/></pattern>')
                            fill, spec = f"url(#p{rid})", ("field", (bx0, by0, bw_, bh_), up, rgb_of_hex(r["fill"]))
                            n_fields += 1
                a_, b_ = tracer.count(path)
                n_l, n_c = n_l + a_, n_c + b_
                paint = f'fill="{fill}"' if fill else f'class="t{r["_class"] + 1}"' if "_class" in r else f'fill="{tint}"'
                body.append(f'  <path id="f{rid}" data-area="{r["area_px"]}" {paint} d="{tracer.path_d(path)}"/>')
                items.append((path, spec))
                extra += smalls.get(rid, [])
            if extra:
                body.append(f'  <g data-small-shapes="{len(extra)}">')
                for path, fill, a_px in extra:
                    a_, b_ = tracer.count(path)
                    n_l, n_c = n_l + a_, n_c + b_
                    kc = classify(fill, a_px, found=False, gap=10.0)
                    body.append(f'   <path class="t{kc + 1}" d="{tracer.path_d(path)}"/>' if kc is not None else f'   <path fill="{fill}" d="{tracer.path_d(path)}"/>')
                    items.append((path, ("flat", rgb_of_hex(pal[kc][1] if kc is not None else fill))))
                body.append("  </g>")
            body.append(" </g>")
        body.append("</g>")
    svg = "\n".join(
        [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" fill-rule="evenodd">',
         f"<title>{html.escape(title)}</title>",
         "<desc>Vector drawing of the tableau, taken from its measured shapes. One group per layer, from the farthest to the nearest, then one group per element; "
         "each path \"fN\" is shape N of the card, with its area in pixels. The document order is the painting order: a shape painted before another one "
         "runs 2 pixels under it, and a background whose whole content is painted after it is in one piece. Small shapes are painted on their host. "
         "The edge blur between two flats (a narrow shape in the color of their blend) is not traced: it is merged into one of the two. "
         "The palette comes first: flats of the same tint carry the same class \"tK\". "
         "Fills: a tint, a straight gradient (linearGradient), or a color field (pattern \"pN\": an image of a few dozen pixels, "
         "stretched over the shape, for a halo, a vignette or a gradient that turns).</desc>"]
        + ["<style>", "/* the palette of the tableau: one class per tint, from the most widespread to the least */"]
        + [f".t{k + 1}{{fill:{e[1]}}}" for k, e in enumerate(pal)] + ["</style>"]
        + (["<defs>"] + defs + ["</defs>"] if defs else []) + body + ["</svg>"]) + "\n"

    # check render, without depending on an SVG engine: the same paths, painted in the same order
    out = np.zeros((h, w, 3), np.float32)
    for path, spec in items:
        polys = tracer.polylines(path)
        if not polys:
            continue
        pts = np.concatenate(polys)
        x0, y0 = int(max(0, math.floor(pts[:, 0].min()) - 1)), int(max(0, math.floor(pts[:, 1].min()) - 1))
        x1, y1 = int(min(w, math.ceil(pts[:, 0].max()) + 1)), int(min(h, math.ceil(pts[:, 1].max()) + 1))
        if x1 <= x0 or y1 <= y0:
            continue
        cov = tracer.coverage(path, (y1 - y0, x1 - x0), origin=(x0, y0), ss=4 if (x1 - x0) * (y1 - y0) <= 600000 else 2)[..., None]
        out[y0:y1, x0:x1] = out[y0:y1, x0:x1] * (1 - cov) + _shade(spec, x0, y0, x1 - x0, y1 - y0) * cov
    render = np.clip(out + 0.5, 0, 255).astype(np.uint8)
    la = cv2.cvtColor(img.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)
    lb = cv2.cvtColor(render.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)
    de = np.linalg.norm(la - lb, axis=2)
    stats = {"shapes": len(items) - n_small, "small_shapes": n_small, "small_shapes_not_drawn": skipped if small is not None else None,
             "merged_edge_residues": len(merge) + n_blur, "merged_shapes": sorted(int(k) for k in merge), "tints": len(pal),
             "color_fields": n_fields, "lines": n_l, "curves": n_c, "size_bytes": len(svg.encode("utf-8")),
             "same_tint": round(float((de <= 8).mean()), 4), "near_tint": round(float((de <= 20).mean()), 4), "tolerance_px": tol}
    return svg, render, stats


def _fmt_box(b):
    return f"{b[0]}, {b[1]}, {b[2]} × {b[3]}"


def cmd_layers(args):
    import cv2
    import numpy as np

    wd = Workdir(args.workdir)
    if getattr(args, "all", False):
        return _layers_all(wd, args)
    if not args.spec:
        die("give a survey (--spec), or --all to redo every card")
    sp = Path(args.spec).expanduser()
    if not sp.exists():
        die(f"survey not found: {sp}")
    spec = load_json(sp)
    if "image" not in spec or not spec.get("layers"):
        die("the survey must give \"image\" (frame number) and \"layers\" (from the farthest to the nearest)")
    f = spec["image"] if isinstance(spec["image"], int) else int(round(parse_time(str(spec["image"]), wd.fps) * wd.fps))
    name = slug(spec.get("name") or f"f{f:04d}")
    img, labels, rel, flat_img = analyse_frame(wd, f, args.step, args.min_area) if getattr(args, "refresh", False) else _load_regions(wd, f, args.step, args.min_area)
    h, w = labels.shape
    regions = {r["id"]: r for r in rel["regions"]}
    owner = {}

    # 1. the shapes named by their number; 2. the boxes, from the smallest to the largest (at equal size, the nearest layer
    #    first): a box takes the still-free shapes that fit in it for at least four fifths
    flat_elems = [(ci, ei, e) for ci, c in enumerate(spec["layers"]) for ei, e in enumerate(c.get("elements", []))]
    unknown = []
    for ci, ei, e in flat_elems:
        for rid in e.get("regions", []):
            if rid not in regions:
                unknown.append(rid)
            elif rid not in owner:
                owner[rid] = (ci, ei)
    if unknown:
        die(f"unknown shapes in the survey: {unknown[:12]} (see probes/regions_f{f:04d}.png)")
    rules = []
    for ci, ei, e in flat_elems:
        skip = set(e.get("except", []))
        tol = float(e.get("tint_tolerance", 16))
        # "except_tints": the tints a box must not take (the wall or the sky passing behind a character)
        skip_t = np.array([rgb_of_hex(c) for c in e["except_tints"]], float) if e.get("except_tints") else None
        for bx in e.get("boxes", []):
            rules.append((bx[2] * bx[3], 1, -ci, ei, bx, None, skip, skip_t, tol))
        if e.get("tints"):                    # every shape of a given tint, in a zone (`within`) or in the whole frame
            bx = e.get("within") or [0, 0, w, h]
            cols = np.array([rgb_of_hex(c) for c in e["tints"]], float)
            rules.append((bx[2] * bx[3], 0, -ci, ei, bx, cols, skip, skip_t, tol))
    for _, _, nci, ei, bx, tint, skip, skip_t, tol in sorted(rules, key=lambda t: t[:4]):       # the smallest zone first: the most precise one helps itself first
        x, y, bw, bh = [int(round(v)) for v in bx]
        sub = labels[max(0, y):y + bh, max(0, x):x + bw]
        ids, cnt = np.unique(sub, return_counts=True)
        for rid, c in zip(ids.tolist(), cnt.tolist()):
            if rid in owner or rid in skip or c < 0.8 * regions[rid]["area_px"]:
                continue
            fill = np.array(rgb_of_hex(regions[rid]["fill"]), float)
            if tint is not None and np.abs(tint - fill).max(axis=1).min() > tol:
                continue
            if skip_t is not None and np.abs(skip_t - fill).max(axis=1).min() <= tol:
                continue
            owner[rid] = (-nci, ei)

    out_dir = wd.sub("tableaux") / name
    (out_dir / "atlas").mkdir(parents=True, exist_ok=True)
    for old in list(out_dir.glob("layer_[0-9]*.png")) + list((out_dir / "atlas").glob("*.png")):
        old.unlink()
    total = float(w * h)
    lut_layer = np.full(int(labels.max()) + 1, -1, np.int32)
    lut_elem = np.full(int(labels.max()) + 1, -1, np.int32)
    for rid, (ci, ei) in owner.items():
        lut_layer[rid] = ci
        lut_elem[rid] = ci * 1000 + ei
    layer_map, elem_map = lut_layer[labels], lut_elem[labels]

    layers = []
    for ci, c in enumerate(spec["layers"]):
        els = []
        for ei, e in enumerate(c.get("elements", [])):
            mine = [regions[rid] for rid, o in owner.items() if o == (ci, ei)]
            if not mine:
                els.append({"name": e.get("name", f"element {ei + 1}"), "empty": True, "note": e.get("note")})
                continue
            x0, y0 = min(r["x"] for r in mine), min(r["y"] for r in mine)
            x1, y1 = max(r["x"] + r["w"] for r in mine), max(r["y"] + r["h"] for r in mine)
            a = sum(r["area_px"] for r in mine)
            tt = tints(mine)
            el = {"name": e.get("name", f"element {ei + 1}"), "box": [x0, y0, x1 - x0, y1 - y0],
                  "box_pct": [round(100 * x0 / w, 1), round(100 * y0 / h, 1), round(100 * (x1 - x0) / w, 1), round(100 * (y1 - y0) / h, 1)],
                  "share_of_frame": round(a / total, 4), "shapes": len(mine), "shape_ids": sorted(r["id"] for r in mine),
                  "small_shapes": int(sum(r.get("details", {}).get("count", 0) for r in mine)),
                  "tone_count": int(sum(1 for t in tt if t["share"] >= 0.01)), "tints": tt[:10],
                  "gradients": [{"shape": r["id"], "from": r["gradient"]["from"], "to": r["gradient"]["to"], "angle_deg": r["gradient"]["angle_deg"], "stops": r["gradient"]["stops"]}
                                for r in mine if r["gradient"]],
                  "variable_tints": [{"shape": r["id"], "from": r["variation"]["from"], "to": r["variation"]["to"], "share_of_element": round(r["area_px"] / a, 3)}
                                     for r in sorted(mine, key=lambda r: -r["area_px"]) if r.get("variation") and r["area_px"] >= 0.05 * a][:4],
                  "main_shapes": [{"id": r["id"], "silhouette": r.get("shape"), "box": [r["x"], r["y"], r["w"], r["h"]], "tint": r["fill"],
                                   "corner_radius_px": r.get("corner_radius_px"), "rests_on": r["on"], **ends_card(r)}
                                  for r in sorted(mine, key=lambda r: -r["area_px"])[:14]],
                  "cut_by_frame": sorted({s for r in mine for s in r["cut_by_frame"]})}
            for k in ("note", "construction", "motion", "role"):
                if e.get(k):
                    el[k] = e[k]
            els.append(el)
            # detail of the element: its original pixels, the rest dimmed
            m = 14
            cx0, cy0, cx1, cy1 = max(0, x0 - m), max(0, y0 - m), min(w, x1 + m), min(h, y1 + m)
            crop = img[cy0:cy1, cx0:cx1].astype(np.float32)
            mask = (elem_map[cy0:cy1, cx0:cx1] == ci * 1000 + ei)[..., None]
            det = np.where(mask, crop, crop * 0.22 + 18).astype(np.uint8)
            z = 1
            while max(det.shape[:2]) * z < 300 and z < 6:
                z += 1
            if z > 1:
                det = cv2.resize(det, None, fx=z, fy=z, interpolation=cv2.INTER_LANCZOS4)
            el["detail"] = f"atlas/{slug(el['name'])}.png"
            el["detail_zoom"] = z
            save_image(out_dir / el["detail"], det)
        mine_l = [regions[rid] for rid, o in owner.items() if o[0] == ci]
        layers.append({"name": c.get("name", f"layer {ci + 1}"), "depth": ci + 1, "note": c.get("note"),
                       "share_of_frame": round(sum(r["area_px"] for r in mine_l) / total, 4), "tints": tints(mine_l)[:10], "elements": els})

    free = sorted((r for rid, r in regions.items() if rid not in owner), key=lambda r: -r["area_px"])
    assigned = 1 - sum(r["area_px"] for r in free) / total
    card = {"name": spec.get("name") or name, "image": f, "instant": tc(f / wd.fps), "size": [w, h], "family": spec.get("family"), "note": spec.get("note"),
            "range": spec.get("range"), "camera": spec.get("camera"),
            "coverage": {"assigned": round(assigned, 4), "tolerance": args.tolerance,
                         "without_element": [{"id": r["id"], "x": r["x"], "y": r["y"], "w": r["w"], "h": r["h"], "fill": r["fill"], "area_pct": r["area_pct"], "shape": r.get("shape")}
                                             for r in free[:60]],
                         "shapes_without_element": len(free)},
            "stats": rel["stats"], "tints": rel["palette"][:24], "layers": layers,
            "files": {"layer_plan": "layer_plan.png", "image": "image.jpg", "flats": "flats.png", "shapes": wd.rel(wd.probes_dir / f"regions_f{f:04d}.json")}}

    # plans: one per layer (the layer in color, the rest dimmed, the boxes and names of the elements), then the sheet
    save_image(out_dir / "image.jpg", img, quality=90)
    save_image(out_dir / "flats.png", flat_img)
    panels, titles = [], []
    dim = (img.astype(np.float32) * 0.18 + 14).astype(np.uint8)
    for ci, c in enumerate(layers):
        vis = np.where((layer_map == ci)[..., None], img, dim)
        col = LAYER_COLORS[ci % len(LAYER_COLORS)]
        for el in c["elements"]:
            if el.get("empty"):
                continue
            x, y, bw, bh = el["box"]
            cv2.rectangle(vis, (x, y), (x + bw - 1, y + bh - 1), col, 2)
            ty = y + 22 if y < 26 else y - 7
            cv2.putText(vis, el["name"], (x + 4, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 0, 0), 4, cv2.LINE_AA)
            cv2.putText(vis, el["name"], (x + 4, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (255, 255, 255), 1, cv2.LINE_AA)
        save_image(out_dir / f"layer_{ci + 1}_{slug(c['name'])}.png", vis)
        panels.append(vis)
        titles.append(f"layer {ci + 1}: {c['name']} ({100 * c['share_of_frame']:.1f}% of the frame, {sum(1 for e in c['elements'] if not e.get('empty'))} elements)")
    allv = img.copy()
    if free:
        miss = layer_map < 0
        hatch = ((np.add.outer(np.arange(h), np.arange(w)) // 6) % 2 == 0)
        allv[miss & hatch] = (255, 0, 255)
    panels = [allv] + panels
    titles = [f"all layers · {100 * assigned:.1f}% of the frame assigned" + (f" · in magenta: {len(free)} shapes without element" if free else "")] + titles
    from .common import make_sheet

    sheet = make_sheet(panels, labels=titles, cols=2, tile_w=960, title=f"{card['name']} — f{f:04d} ({card['instant']})")
    save_image(out_dir / "layer_plan.png", sheet)
    # the vector drawing: the same shapes, with their outlines, filed like the card
    if not getattr(args, "no_drawing", False):
        groups = [(c["name"], [(el["name"], sorted(rid for rid, o in owner.items() if o == (ci, ei))) for ei, el in enumerate(c["elements"]) if not el.get("empty")])
                  for ci, c in enumerate(layers)]
        if free:
            groups.append(("without element", [("shapes without element", sorted(r["id"] for r in free))]))
        small = _load_small(wd, f, img, labels, args.step, args.min_area)
        svg, render, ch = _drawing(img, labels, regions, groups, small, card["name"])
        (out_dir / "drawing.svg").write_text(svg, encoding="utf-8")
        save_image(out_dir / "drawing_render.png", render)
        card["drawing"] = {"file": "drawing.svg", "render": "drawing_render.png", **ch}
        card["files"]["drawing"] = "drawing.svg"
    # the motion survey (`capy pieces`) stays attached to the card as long as the segmentation of the frame has not changed
    mv_path = out_dir / "motion.json"
    if mv_path.exists():
        mv = load_json(mv_path)
        if mv.get("image") == f and (mv.get("fingerprint") or {}).get("shapes") == len(regions):
            from .cmd_pieces import summary

            card["motion"] = summary(mv)
            card["files"]["motion"] = "motion.json"
        else:
            print("  the motion survey comes from another segmentation of the frame: run `capy pieces` again for this tableau")
    save_json(out_dir / "card.json", card)
    (out_dir / "CARD.md").write_text(_card_md(card), encoding="utf-8")

    print(f"tableau \"{card['name']}\" · f{f:04d} ({card['instant']}) · {len(layers)} layers, {sum(len(c['elements']) for c in layers)} elements, "
          f"{100 * assigned:.1f}% of the frame assigned")
    for c in layers:
        print(f"  layer {c['depth']} · {c['name']} · {100 * c['share_of_frame']:.1f}% of the frame")
        for el in c["elements"]:
            if el.get("empty"):
                print(f"      {el['name']:<28} no shape: box or numbers to check")
            else:
                print(f"      {el['name']:<28} {_fmt_box(el['box']):<24} {100 * el['share_of_frame']:>5.1f}%  {el['shapes']:>4} shapes  {el['tone_count']} tone(s)  "
                      + " ".join(t["color"] for t in el["tints"][:4]))
    if card.get("drawing"):
        dz = card["drawing"]
        print(f"  vector drawing: {dz['shapes']} shapes and {dz['small_shapes']} small ones, {dz.get('tints', 0)} tints, {dz.get('color_fields', 0)} color field(s), "
              f"{dz.get('merged_edge_residues', 0)} merged edge residue(s), {dz['lines']} lines and {dz['curves']} curves, {dz['size_bytes'] / 1024:.0f} KB; "
              f"same tint as the frame over {100 * dz['same_tint']:.1f}% of the area" + ("" if small is not None else "; small shapes not drawn (segmentation from an earlier version)"))
    print(f"→ {out_dir / 'layer_plan.png'} · CARD.md · card.json · atlas/" + (" · drawing.svg" if card.get("drawing") else ""))
    if args.show:
        want = slug(args.show)
        hit = [(ci, ei, el) for ci, c in enumerate(layers) for ei, el in enumerate(c["elements"]) if slug(el["name"]) == want and not el.get("empty")]
        if not hit:
            print(f"--show: no element named \"{args.show}\" (or it received no shape)")
        else:
            ci, ei, el = hit[0]
            x, y, bw, bh = el["box"]
            m = 16
            crop = (max(0, x - m), max(0, y - m), min(w, x + bw + m) - max(0, x - m), min(h, y + bh + m) - max(0, y - m))
            zoom = max(1.0, min(4.0, 1500 / crop[2], 1100 / crop[3]))
            mine = [regions[rid] for rid, o in owner.items() if o == (ci, ei)]
            base = np.where((elem_map == ci * 1000 + ei)[..., None], flat_img, (flat_img.astype(np.float32) * 0.25 + 12).astype(np.uint8))
            sp_ = save_image(out_dir / f"shapes_{want}.png", draw_map(base, labels, mine, args.min_area, zoom, crop))
            print(f"→ {sp_}  (the {len(mine)} shapes of \"{el['name']}\", numbered, ×{zoom:.1f})")
    empties = [el["name"] for c in layers for el in c["elements"] if el.get("empty")]
    if 1 - assigned > args.tolerance or empties:
        print(f"INCOMPLETE SURVEY: {len(free)} shape(s) without element, i.e. {100 * (1 - assigned):.1f}% of the frame (tolerance {100 * args.tolerance:g}%)"
              + (f"; element(s) without any shape: {', '.join(empties)}" if empties else ""))
        for r in (free if args.leftovers else free[:12]):
            print(f"      shape {r['id']:>4}  {r['x']:>5},{r['y']:>5}  {r['w']:>5}×{r['h']:<5}  {r['area_pct']:>5.2f}%  {r['fill']}  {r.get('shape', '')}")
        return 1
    if free and args.leftovers:
        print(f"shapes left without element ({100 * (1 - assigned):.2f}% of the frame):")
        for r in free:
            print(f"      shape {r['id']:>4}  {r['x']:>5},{r['y']:>5}  {r['w']:>5}×{r['h']:<5}  {r['area_pct']:>5.2f}%  {r['fill']}  {r.get('shape', '')}")
    return 0


def _layers_all(wd: Workdir, args):
    """Redoes the card of each survey in notes/tableaux/, with the segmentation setting cached for its frame."""
    import argparse
    import contextlib
    import io

    done, failed = 0, []
    for sp in sorted((wd.root / "notes" / "tableaux").glob("*.json")):
        if sp.name == "index.json":
            continue
        try:
            d = load_json(sp)
        except Exception:
            continue
        if not isinstance(d, dict) or not d.get("layers") or "image" not in d:
            continue
        ns = argparse.Namespace(**{**vars(args), "all": False, "spec": str(sp), "show": None, "leftovers": False})
        if isinstance(d["image"], int):
            jp = wd.probes_dir / f"regions_f{d['image']:04d}.json"
            if jp.exists():
                pr = load_json(jp).get("params") or {}
                ns.step, ns.min_area = float(pr.get("step", args.step)), int(pr.get("min_area", args.min_area))
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                code = cmd_layers(ns)
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
        except Exception as e:                                   # a survey that breaks must not stop the others
            code = 1
            buf.write(f"{type(e).__name__}: {e}")
        lines = [ln for ln in buf.getvalue().splitlines() if ln.strip()]
        first = lines[0] if lines else ""
        dz = next((ln.strip() for ln in lines if ln.strip().startswith("vector drawing")), "")
        if code == 0:
            done += 1
            print(f"ok     {sp.name} · {first}" + (f" · {dz}" if dz else ""))
        else:
            failed.append(sp.name)
            print(f"FAILED {sp.name} · " + (next((ln for ln in lines if "INCOMPLETE" in ln or "Error" in ln or "unknown" in ln or "not found" in ln), lines[-1] if lines else "")))
    print(f"{done} card(s) redone, {len(failed)} failed" + (": " + ", ".join(failed[:12]) + ("…" if len(failed) > 12 else "") if failed else ""))
    return 1 if failed else 0


def _card_md(fi: dict) -> str:
    w, h = fi["size"]
    L = [f"# Tableau \"{fi['name']}\" — f{fi['image']:04d} ({fi['instant']})", ""]
    if fi.get("family"):
        L.append(f"Family: {fi['family']}.")
    if fi.get("note"):
        L.append(str(fi["note"]))
    cv = fi["coverage"]
    L += ["", f"Survey: {100 * cv['assigned']:.1f}% of the frame assigned to {len(fi['layers'])} layers and {sum(len(c['elements']) for c in fi['layers'])} elements. "
          f"Frame of {w} × {h} px; boxes in pixels (x, y, width × height), origin at top left.",
          "", "Files: `layer_plan.png` (one plan per layer), `layer_N_….png` (each plan full size), `atlas/` (one detail per element), "
          "`image.jpg` (the original frame), `flats.png` (the same, reduced to its measured flats).", ""]
    if fi.get("drawing"):
        dz = fi["drawing"]
        L += [f"Vector drawing: `drawing.svg` ({dz['shapes']} shapes and {dz['small_shapes']} small ones, {dz['size_bytes'] / 1024:.0f} KB). Each measured shape is a path in its tint, "
              f"\"fN\" for shape N, filed by layer then by element, in painting order. Its render (`drawing_render.png`) shows the same tint as the frame over "
              f"{100 * dz['same_tint']:.1f}% of the area. To redo this tableau, start from this drawing: it gives the outlines, the card says what they represent.", ""]
        fields = dz.get("color_fields") or 0
        if fields or dz["same_tint"] < 0.93:
            L[-2] += ((f" **It contains {fields} color field{'s' if fields > 1 else ''}**: a blurry area (a glow, a moving material) is rendered there by an embedded "
                       "image, not by paths; do not copy its outline." if fields else "")
                      + (" **Drawing not faithful**: for the shapes, trust the frame; the drawing is still good for the tints." if dz["same_tint"] < 0.93 else ""))
    for c in fi["layers"]:
        L += [f"## Layer {c['depth']} — {c['name']} ({100 * c['share_of_frame']:.1f}% of the frame)", ""]
        if c.get("note"):
            L += [str(c["note"]), ""]
        L += ["| Element | Box | Share of frame | Tones | Tints (share of the element) | Shapes | Notes |", "|---|---|---|---|---|---|---|"]
        for el in c["elements"]:
            if el.get("empty"):
                L.append(f"| {el['name']} | — | — | — | no shape assigned | — | to check |")
                continue
            tt = ", ".join(f"`{t['color']}` {100 * t['share']:.0f}%" for t in el["tints"][:5])
            dg = "; ".join("gradient " + " → ".join(f"`{a_['fill']}`" for a_ in d["stops"]) + f" at {d['angle_deg']:.0f}°" for d in el["gradients"][:2])
            tv = "; ".join(f"variable tint `{v['from']}` ↔ `{v['to']}` over {100 * v['share_of_element']:.0f}% of the element (the mean says nothing)" for v in el.get("variable_tints", [])[:2])
            dg = "; ".join(x for x in (dg, tv) if x)
            notes = " ".join(str(el[k]) for k in ("note", "construction", "motion") if el.get(k))
            L.append(f"| {el['name']} | {_fmt_box(el['box'])} | {100 * el['share_of_frame']:.1f}% | {el['tone_count']} | {tt}{'; ' + dg if dg else ''} | "
                     f"{el['shapes']}{' + ' + str(el['small_shapes']) + ' small' if el['small_shapes'] else ''} | {notes} |")
        L.append("")
    mv = fi.get("motion")
    if mv:
        a, b = mv["range"]
        L += [f"## What moves (from f{a} to f{b})", "",
              "Measured on the frames of the shot, around the frame of the tableau. Detail, moving pieces and limits: `MOTION.md`. Sheets: `motion.jpg` (the states of the tableau) and `pieces/` "
              "(one strip per element that enters, exits or moves).", ""]
        for p_ in mv.get("scenery") or []:
            L.append(f"- {p_[0].upper() + p_[1:]}.")
        if mv.get("scenery") and mv.get("real_camera"):
            L.append("- It is a moving camera: the elements' own gesture is read only near its pose at the frame of the tableau.")
        elif mv.get("scenery") and mv.get("background_fixed_on_screen"):
            L.append("- The background does not follow: it is the elements that slide over a fixed background.")
        if mv.get("scenery"):
            L.append("")
        moving = [e for e in mv["elements"] if e.get("entry") or e.get("exit") or e.get("life") not in ("fixed", "not tracked")]
        if moving:
            L += ["| Element | Held by | Entry | While the tableau holds | Exit | Strip |", "|---|---|---|---|---|---|"]
            for e in moving:
                L.append(f"| {e['name']} | {'the screen' if e['attachment'] == 'screen' else 'the scenery'} | {e.get('entry') or '—'} | {e.get('life') or '—'} | {e.get('exit') or '—'} | "
                         f"{'`' + e['sheet'] + '`' if e.get('sheet') else '—'} |")
            L.append("")
        still = [e["name"] for e in mv["elements"] if e not in moving]
        if still:
            L += ["No motion measured over this range: " + ", ".join(still) + ".", ""]
    L += ["## Tints of the tableau", "", "| Tint | Name | Share of frame | Shapes |", "|---|---|---|---|"]
    for t in fi["tints"][:16]:
        L.append(f"| `{t['color']}` | {t['name']} | {100 * t['share']:.1f}% | {t['shapes']} |")
    st = fi["stats"]
    L += ["", "## Stats", "",
          f"- {st['shapes']} shapes, plus {st['small_shapes_counted_with_host']} too small to be listed.",
          f"- {100 * st['flat_share']:.1f}% of the frame in flats, {100 * st['gradient_share']:.1f}% in gradients.",
          f"- {st['tints_for_90_pct_of_frame']} tints cover 90% of the frame ({st['tints_total']} in total).",
          "- Silhouettes: " + ", ".join(f"{v} {k}" for k, v in st["silhouettes"].items()) + ".", ""]
    if cv["without_element"]:
        L += ["## Shapes left without element", "", "| Shape | Box | Share of frame | Tint |", "|---|---|---|---|"]
        for r in cv["without_element"][:30]:
            L.append(f"| {r['id']} | {r['x']}, {r['y']}, {r['w']} × {r['h']} | {r['area_pct']:.2f}% | `{r['fill']}` |")
        L.append("")
    return "\n".join(L)


# --------------------------------------------------------------------------
# List of the tableaux to survey, and status
# --------------------------------------------------------------------------


def _ranges(value):
    out = []
    for item in (value or "").replace(" ", "").split(","):
        if item:
            a, b = item.split("-")
            out.append((int(a.lstrip("f")), int(b.lstrip("f"))))
    return out


def cmd_tableaux(args):
    import numpy as np

    from .common import make_sheet

    wd = Workdir(args.workdir)
    idx_path = wd.sub("notes") / "tableaux" / "index.json"
    if args.status:
        return _status(wd, idx_path)
    shots = wd.load_data("shots", hint="run `capy shots` first")
    segs = shots.get("segments") or shots.get("shots") or []
    holds = shots.get("holds") or []
    excl = _ranges(args.exclude)

    def excluded(f):
        return any(a <= f <= b for a, b in excl)

    diffs = (shots.get("signals") or {}).get("diff")
    cands = []          # (segment, frame, hold start, hold end)
    for sg in segs:
        a, b = sg["start_frame"], sg["end_frame"]
        hs = [hd for hd in holds if a <= hd["settled_frame"] <= b and hd["end_frame"] - hd["start_frame"] >= 4]
        hs.sort(key=lambda hd: -(hd["end_frame"] - hd["start_frame"]))
        if not hs:
            mid = (a + b) // 2
            hs = [{"settled_frame": mid, "start_frame": mid, "end_frame": mid}]
        for hd in hs[:60]:
            if not excluded(hd["settled_frame"]):
                cands.append((sg["id"], int(hd["settled_frame"]), int(max(a, hd["start_frame"])), int(min(b, hd["end_frame"]))))
        # a shot that moves without ever settling (pan, tracking shot) changes content without a hold: there we also take,
        # every second, the frame that changes the least; the similarity sort keeps only those that show something else
        step_f = max(1, int(round(wd.fps)))
        for w0 in range(a + step_f // 2, b - step_f // 2, step_f):
            w1 = min(b, w0 + step_f)
            f_best = min(range(w0, w1), key=lambda f_: diffs[f_]) if diffs is not None and w1 <= len(diffs) else (w0 + w1) // 2
            if not excluded(f_best):
                cands.append((sg["id"], int(f_best), int(f_best), int(f_best)))
    video = wd.video()
    thumbs = video.get_many(sorted({c[1] for c in cands}), width=160)
    small = {f: im.astype(np.float32) for f, im in thumbs.items()}
    chosen = []
    by_seg = {}
    for seg, f, h0, h1 in cands:
        im = small.get(f)
        if im is None or np.percentile(im, 99) < 24:         # black frame: fade, nothing to survey (a night scene keeps bright points)
            continue
        mine = by_seg.setdefault(seg, [])
        if len(mine) >= args.max_per_shot:
            continue
        need = args.delta if h1 > h0 else 1.5 * args.delta      # a frame taken in mid-motion must show something clearly different from a held frame
        if all(np.abs(im - small[g]).mean() > need for g in mine):
            mine.append(f)
            chosen.append({"image": f, "segment": seg, "hold": [h0, h1]})
    chosen.sort(key=lambda t: t["image"])
    seg_of = {sg["id"]: sg for sg in segs}
    old = {t["id"]: t for t in (load_json(idx_path).get("tableaux", []) if idx_path.exists() else [])}
    tableaux = []
    for t in chosen:
        f = t["image"]
        sg = seg_of[t["segment"]]
        row = {"id": f"f{f}", "image": f, "instant": tc(f / wd.fps), "segment": t["segment"], "range": [sg["start_frame"], sg["end_frame"]], "hold": t["hold"], "status": "to survey"}
        # a tableau already seen earlier in the video: proposed as a repeat, to be confirmed by the analyst
        prev = [(float(np.abs(small[f] - small[u["image"]]).mean()), u["id"]) for u in tableaux]
        if prev and min(prev)[0] < 0.45 * args.delta:
            row["resembles"] = min(prev)[1]
        if row["id"] in old:
            for k in ("status", "name", "family", "note"):
                if old[row["id"]].get(k):
                    row[k] = old[row["id"]][k]
        tableaux.append(row)
    idx_path.parent.mkdir(parents=True, exist_ok=True)
    save_json(idx_path, {"note": ("one row per tableau to survey: one held frame per shot, and one per state of a long take. status: \"to survey\", then \"surveyed\" "
                                  "(set by `capy tableaux --status` when a card covers the frame), or, written by the analyst, \"same tableau as f…\" and \"discarded: reason\""),
                         "excluded": [[a, b] for a, b in excl], "tableaux": tableaux})
    for old_sheet in wd.viz_dir.glob("tableaux_*.png"):
        old_sheet.unlink()
    per = 30
    for k in range(0, len(tableaux), per):
        chunk = tableaux[k:k + per]
        tiles = video.get_many([t["image"] for t in chunk], width=384)
        sheet = make_sheet([tiles[t["image"]] for t in chunk],
                           labels=[f"{t['id']} · shot {t['segment']} · {t['instant']}" + (f" ≈ {t['resembles']}" if t.get("resembles") else "") for t in chunk],
                           cols=6, tile_w=320, title=f"tableaux to survey {k + 1} to {k + len(chunk)} of {len(tableaux)}")
        save_image(wd.viz_dir / f"tableaux_{k // per + 1:02d}.png", sheet)
    n_seg = len({t["segment"] for t in tableaux})
    print(f"{len(tableaux)} tableaux to survey in {n_seg} shots of {len(segs)}; {sum(1 for t in tableaux if t.get('resembles'))} resemble a tableau already seen")
    if excl:
        print("ranges left out: " + ", ".join(f"f{a} → f{b}" for a, b in excl))
    print(f"→ {idx_path} · sheets viz/tableaux_*.png")
    return 0


def _status(wd: Workdir, idx_path: Path):
    if not idx_path.exists():
        die("no list of tableaux: run `capy tableaux <folder>` first")
    idx = load_json(idx_path)
    cards = []
    tdir = wd.root / "tableaux"
    for fp in sorted(tdir.glob("*/card.json")) if tdir.exists() else []:
        fi = load_json(fp)
        empties = [e["name"] for c in fi.get("layers", []) for e in c.get("elements", []) if e.get("empty")]
        cv = fi.get("coverage") or {}
        cards.append({"image": fi.get("image"), "name": fp.parent.name, "card": fi, "written": fp.stat().st_mtime, "tableau": None,
                      "complete": cv.get("assigned", 0) >= 1 - cv.get("tolerance", 0.02) and not empties})
    # each card stands for one tableau of the list: the one whose hold contains its frame, otherwise the nearest in the same shot
    for x in cards:
        if x["image"] is None:
            continue
        same = [t for t in idx["tableaux"] if t["range"][0] <= x["image"] <= t["range"][1]]
        held = [t for t in same if (t.get("hold") or [t["image"]] * 2)[0] <= x["image"] <= (t.get("hold") or [t["image"]] * 2)[1]]
        pool = held or same
        if pool:
            x["tableau"] = min(pool, key=lambda t: abs(t["image"] - x["image"]))["id"]
    # the written surveys. With layers, a survey produces the folder named after its tableau; without layers, it refers to a
    # tableau already surveyed ("same_tableau_as") or discards the frame ("discarded"). A card whose frame has a survey, but that no
    # survey produces any more, is stale: its survey was renamed, or reduced to a reference.
    produced, surveyed_frames, references = set(), set(), {}
    for sp in sorted((wd.root / "notes" / "tableaux").glob("*.json")):
        if sp.name == "index.json":
            continue
        try:
            d = load_json(sp)
        except Exception:
            continue
        if not isinstance(d, dict) or "image" not in d:
            continue
        img_f = d["image"] if isinstance(d["image"], int) else None
        if img_f is not None:
            surveyed_frames.add(img_f)
        if d.get("layers"):
            if d.get("name") or img_f is not None:
                produced.add(slug(d.get("name") or f"f{img_f:04d}"))
            continue
        ref = d.get("same_tableau_as") or next((k.split("differences_with_", 1)[1] for k in d if k.startswith("differences_with_")), None)
        st = f"discarded: {d['discarded']}" if d.get("discarded") else f"same tableau as {ref}" if ref else None
        if not st:
            continue
        same = [t for t in idx["tableaux"] if img_f is not None and t["range"][0] <= img_f <= t["range"][1]]
        if same:
            references[min(same, key=lambda t: abs(t["image"] - img_f))["id"]] = (st, sp.name)
    for x in cards:
        x["stale"] = x["image"] in surveyed_frames and x["name"] not in produced
    rows, todo, others = [], 0, []
    for t in idx["tableaux"]:
        mine = [x for x in cards if x["tableau"] == t["id"]]
        # several cards for the same tableau: a complete survey first, then the nearest frame, then the most recent
        hits = sorted((x for x in mine if not x["stale"]), key=lambda x: (not x["complete"], abs(x["image"] - t["image"]), -x["written"]))
        st = str(t.get("status") or "to survey")
        if hits:
            x = hits[0]
            st = "surveyed" if x["complete"] else "incomplete"
            t["card"] = f"tableaux/{x['name']}/CARD.md"
            t.pop("survey", None)
            rows.append((t, x["name"], x["card"], st))
            others += [(y, f"duplicate of `{x['name']}`") for y in hits[1:]]
        else:
            t.pop("card", None)
            if t["id"] in references:
                st, t["survey"] = references[t["id"]][0], f"notes/tableaux/{references[t['id']][1]}"
            elif not (st.startswith("same") or st.startswith("discarded")):
                st = "to survey"
            rows.append((t, None, None, st))
        others += [(y, "stale: its survey was renamed, or is now only a reference") for y in mine if y["stale"]]
        t["status"] = st
        todo += st in ("to survey", "incomplete")
    others += [(y, "outside the list of tableaux") for y in cards if y["tableau"] is None]
    save_json(idx_path, idx)
    L = ["# Surveyed tableaux", "", f"{sum(1 for r in rows if r[3] == 'surveyed')} tableaux surveyed of {len(rows)}; {todo} left to survey or complete.", "",
         "| Tableau | Frame | Shot | Family | Layers, from the farthest to the nearest | Elements | Assigned | Status |", "|---|---|---|---|---|---|---|---|"]
    for t, name, fi, st in rows:
        if fi:
            layers = " · ".join(f"{c['name']} ({', '.join(e['name'] for e in c['elements'][:6])}{'…' if len(c['elements']) > 6 else ''})" for c in fi["layers"])
            L.append(f"| [`{name}`]({name}/CARD.md) | f{fi['image']} ({fi['instant']}) | {t['segment']} | {fi.get('family') or '—'} | {layers} | "
                     f"{sum(len(c['elements']) for c in fi['layers'])} | {100 * fi['coverage']['assigned']:.1f}% | {st} |")
        else:
            L.append(f"| — | {t['id']} ({t['instant']}) | {t['segment']} | {t.get('family') or '—'} | — | — | — | {st} |")
    if others:
        L += ["", "## Cards not counted", "", "These folders exist without counting in the table: delete them, or keep them knowingly.", "",
              "| Folder | Frame | Why |", "|---|---|---|"]
        L += [f"| `{y['name']}` | {'f' + str(y['image']) if y['image'] is not None else '—'} | {why} |" for y, why in others]
    tdir.mkdir(parents=True, exist_ok=True)
    (tdir / "INDEX.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"{sum(1 for r in rows if r[3] == 'surveyed')} tableaux surveyed of {len(rows)}; {sum(1 for r in rows if r[3] == 'incomplete')} incomplete; "
          f"{sum(1 for r in rows if r[3] == 'to survey')} to survey; {sum(1 for r in rows if r[3].startswith(('same', 'discarded')))} repeated or discarded")
    if others:
        print(f"{len(others)} card(s) not counted, duplicate or stale: " + ", ".join(y["name"] for y, _ in others[:8]) + ("…" if len(others) > 8 else ""))
    print(f"→ {tdir / 'INDEX.md'}")
    return 1 if todo else 0
