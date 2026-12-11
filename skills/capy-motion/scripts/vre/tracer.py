"""Vector tracing of a pixel mask: its outline rendered as straight lines and Bezier curves.

Three steps, each measurable:
1. the outline is read at the edge of the pixels (and not at the center of the edge pixels, which thins the shape by half a pixel);
2. sharp corners are detected and kept: the curve is cut there, never rounded;
3. between two corners, the points are fitted with straight lines then with Bezier cubics (Schneider, 1990) until the
   path passes within `tol` pixel of each one.

Coordinates: those of the SVG and of the image, pixel i going from i to i + 1. A path is a list of segments
`("M", x, y)`, `("L", x, y)`, `("C", x1, y1, x2, y2, x, y)`; each subpath is closed.
"""
from __future__ import annotations

import math

import numpy as np

TOL = 0.6           # tolerated gap between the path and the smoothed outline, in pixels
LINE_TOL = 0.6      # below this, a piece is a straight line (a slanted straight edge keeps, even smoothed, a slow wave)
THIN = 3.2          # mean width, in pixels, below which a shape is a line: its polygon is kept, without looking for its corners
SMOOTH = 1.0        # smoothing of the outline along itself, in pixels: the pixel staircase wavers by half a pixel around the true edge
CORNER_DEG = 48.0   # change of direction, read over 3 pixels on each side, from which a point is a sharp corner


def _unit(v):
    n = float(np.hypot(v[0], v[1]))
    return v / n if n > 1e-9 else np.zeros(2)


def _area(p):
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def contours(mask):
    """Outlines of a binary mask, brought back to the edge of the pixels → list of (N×2 points in x, y; is_a_hole).

    The mask is doubled so that two shapes touching at a corner do not weld together; the points read are the
    centers of the edge half-pixels, a quarter pixel inside: they are pushed out by as much towards the outside of the shape.
    """
    import cv2

    m2 = cv2.resize(mask.astype(np.uint8), None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)
    m2 = cv2.copyMakeBorder(m2, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
    cnts, hier = cv2.findContours(m2, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    out = []
    for k, c in enumerate(cnts):
        p = (c[:, 0, :].astype(np.float64) - 0.5) / 2.0
        hole = bool(hier[0][k][3] >= 0)
        if len(p) >= 4:
            t = np.roll(p, -2, axis=0) - np.roll(p, 2, axis=0)
            ln = np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)
            nrm = np.stack([t[:, 1], -t[:, 0]], axis=1) / ln[:, None]
            grown = abs(_area(p + 0.25 * nrm)) > abs(_area(p))
            # the material is outside a hole: the outline is pushed there too, so the hole shrinks
            sign = (1.0 if grown else -1.0) * (-1.0 if hole else 1.0)
            p = p + 0.25 * sign * nrm
        out.append((p, hole))
    return out


def _corners(p, k, deg, nms):
    """Indices of the sharp corners of a closed outline: local maximum of the change of direction read over k points on each side.

    Two corners stay distinct if they are more than `nms` points apart (the two corners at the end of a thick line).
    """
    a = p - np.roll(p, k, axis=0)
    b = np.roll(p, -k, axis=0) - p
    ang = np.degrees(np.abs(np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(axis=1))))
    n = len(p)
    idx = [int(i) for i in np.nonzero(ang > deg)[0]]
    keep = []
    for i in sorted(idx, key=lambda i: -ang[i]):
        if all(min((i - j) % n, (j - i) % n) > nms for j in keep):
            keep.append(i)
    return sorted(keep)


def _bez(c, u):
    m = 1.0 - u
    return (m ** 3)[:, None] * c[0] + (3 * m * m * u)[:, None] * c[1] + (3 * m * u * u)[:, None] * c[2] + (u ** 3)[:, None] * c[3]


def _generate(pts, u, t1, t2):
    """The cubic that leaves pts[0] in direction t1, arrives at pts[-1] from direction t2, as close as possible to the points."""
    p0, p3 = pts[0], pts[-1]
    m = 1.0 - u
    b0, b1, b2, b3 = m ** 3, 3 * u * m * m, 3 * u * u * m, u ** 3
    a1, a2 = b1[:, None] * t1[None, :], b2[:, None] * t2[None, :]
    c00, c01, c11 = float((a1 * a1).sum()), float((a1 * a2).sum()), float((a2 * a2).sum())
    tmp = pts - ((b0 + b1)[:, None] * p0[None, :] + (b2 + b3)[:, None] * p3[None, :])
    x0, x1 = float((a1 * tmp).sum()), float((a2 * tmp).sum())
    det = c00 * c11 - c01 * c01
    seg = float(np.hypot(*(p3 - p0)))
    al = ar = 0.0
    if abs(det) > 1e-12:
        al, ar = (x0 * c11 - x1 * c01) / det, (c00 * x1 - c01 * x0) / det
    if al < 1e-6 * seg or ar < 1e-6 * seg or al > 3 * seg or ar > 3 * seg:
        al = ar = seg / 3.0
    return np.array([p0, p0 + t1 * al, p3 + t2 * ar, p3])


def _reparam(c, pts, u):
    d1 = 3 * (c[1:] - c[:-1])
    d2 = 2 * (d1[1:] - d1[:-1])
    m = 1.0 - u
    q = _bez(c, u) - pts
    q1 = (m * m)[:, None] * d1[0] + (2 * m * u)[:, None] * d1[1] + (u * u)[:, None] * d1[2]
    q2 = m[:, None] * d2[0] + u[:, None] * d2[1]
    num = (q * q1).sum(axis=1)
    den = (q1 * q1).sum(axis=1) + (q * q2).sum(axis=1)
    return np.clip(np.where(np.abs(den) > 1e-12, u - num / np.where(np.abs(den) > 1e-12, den, 1), u), 0.0, 1.0)


def _fit(pts, t1, t2, tol, out, depth=0, line_tol=LINE_TOL):
    n = len(pts)
    p0, p3 = pts[0], pts[-1]
    chord = p3 - p0
    ln = float(np.hypot(*chord))
    if n <= 2 or ln < 1e-9 and n <= 3:
        out.append(("L", float(p3[0]), float(p3[1])))
        return
    if ln > 1e-9:
        dist = np.abs(chord[0] * (pts[:, 1] - p0[1]) - chord[1] * (pts[:, 0] - p0[0])) / ln
        along = ((pts - p0) @ chord) / (ln * ln)
        # a straight line: a long piece that does not stray from its chord, or a short one that is truly straight. A short, barely curved
        # piece is a bit of arc: a curve is preferred for it, otherwise a rounded corner comes out faceted.
        if float(dist.max()) <= (line_tol if ln >= 24 else min(line_tol, 0.25)) and float(along.min()) > -0.02 and float(along.max()) < 1.02:
            out.append(("L", float(p3[0]), float(p3[1])))
            return
    d = np.hypot(*(pts[1:] - pts[:-1]).T)
    u = np.concatenate([[0.0], np.cumsum(d)])
    u = u / u[-1] if u[-1] > 0 else np.linspace(0, 1, n)
    c = _generate(pts, u, t1, t2)
    e2 = ((_bez(c, u) - pts) ** 2).sum(axis=1)
    if float(e2.max()) > tol * tol and float(e2.max()) <= (4 * tol) ** 2:
        for _ in range(4):
            u = _reparam(c, pts, u)
            c = _generate(pts, u, t1, t2)
            e2 = ((_bez(c, u) - pts) ** 2).sum(axis=1)
            if float(e2.max()) <= tol * tol:
                break
    if float(e2.max()) <= tol * tol or n <= 4 or depth > 40:
        out.append(("C", float(c[1][0]), float(c[1][1]), float(c[2][0]), float(c[2][1]), float(p3[0]), float(p3[1])))
        return
    s = int(np.clip(int(e2.argmax()), 2, n - 3))
    kk = max(1, min(3, s, n - 1 - s))
    tc = _unit(pts[s - kk] - pts[s + kk])
    if not tc.any():
        tc = _unit(pts[s - 1] - pts[s + 1]) if (pts[s - 1] != pts[s + 1]).any() else -t1
    _fit(pts[:s + 1], t1, tc, tol, out, depth + 1, line_tol)
    _fit(pts[s:], -tc, t2, tol, out, depth + 1, line_tol)


def _smooth(p, sig_px, closed):
    """Smooths an outline along itself (Gaussian of `sig_px` pixels): erases the pixel staircase.

    When open, its two ends stay in place and keep their direction (extension by point symmetry).
    """
    n = len(p)
    step = float(np.hypot(*(np.roll(p, -1, axis=0) - p).T)[: n if closed else n - 1].mean()) if n > 1 else 1.0
    sig = sig_px / max(step, 1e-6)
    r = int(max(1, math.ceil(3 * sig)))
    if n < 4 or (not closed and n < 3):
        return p.copy()
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2)
    k /= k.sum()
    if closed:
        reps = int(math.ceil(r / n))
        ext = np.concatenate([p] * (2 * reps + 1))[reps * n - r: (reps + 1) * n + r]
    else:
        r = min(r, n - 1)
        k = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2)
        k /= k.sum()
        ext = np.concatenate([2 * p[0] - p[r:0:-1], p, 2 * p[-1] - p[-2:-r - 2:-1]])
    return np.stack([np.convolve(ext[:, 0], k, mode="valid"), np.convolve(ext[:, 1], k, mode="valid")], axis=1)


def fit_closed(p, tol: float = TOL, corner_deg: float = CORNER_DEG):
    """Closed outline (N×2 points) → segments of a subpath: an "M", then "L"s and "C"s."""
    import cv2

    n = len(p)
    step = float(np.hypot(*(np.roll(p, -1, axis=0) - p).T).mean()) if n > 1 else 1.0
    # a line: its two edges are less than 3 pixels apart. Its width matters more than anything: tight tolerances.
    per = n * step
    thin = n >= 4 and 2 * abs(_area(p)) / per < THIN and 4 * math.pi * abs(_area(p)) / (per * per) < 0.55    # narrow and elongated: a pill is not a line
    if n < 24 or (thin and n < 80):
        poly = cv2.approxPolyDP(_smooth(p, 0.5, True).astype(np.float32).reshape(-1, 1, 2), 0.25, True)[:, 0, :]
        return [("M", float(poly[0][0]), float(poly[0][1]))] + [("L", float(x), float(y)) for x, y in poly[1:]]
    if thin:
        # its two ends (the extreme points along its major axis) stay in place; each edge is smoothed between the two,
        # strongly: a slanted straight edge wavers slowly, and the tolerated gap must stay a small share of the width
        wid = 2 * abs(_area(p)) / (n * step)
        t_thin = float(np.clip(0.12 * wid + 0.03, 0.12, 0.3))
        c = p - p.mean(axis=0)
        pr = c @ np.linalg.eigh(c.T @ c)[1][:, -1]
        a, b = sorted((int(pr.argmin()), int(pr.argmax())))
        segs = [("M", float(p[a][0]), float(p[a][1]))]
        for s0, s1 in ((a, b), (b, a + n)):
            q = _smooth(p[np.arange(s0, s1 + 1) % n], 2.5, False)
            m = len(q)
            j = max(1, min(3, m - 1))
            _fit(q, _unit(q[j] - q[0]), _unit(q[m - 1 - j] - q[m - 1]), t_thin, segs, line_tol=0.8 * t_thin)
        return _merge_lines(segs)
    k = int(max(3, min(round(3.0 / step), n // 6)))             # about 3 pixels of outline
    ps = _smooth(p, SMOOTH, True)
    cs = []
    for i in _corners(ps, k, corner_deg, max(2, int(round(1.6 / step)))):
        # the smoothed corner is blunted: the most salient point of the neighborhood is taken back from the original outline
        a, b = ps[(i - k) % n], ps[(i + k) % n]
        ch = b - a
        ln = max(float(np.hypot(*ch)), 1e-9)
        idx = np.arange(i - k // 2, i + k // 2 + 1) % n
        d = np.abs(ch[0] * (p[idx, 1] - a[1]) - ch[1] * (p[idx, 0] - a[0])) / ln
        cs.append(int(idx[int(d.argmax())]))
    cs = sorted(set(cs))
    if not cs:
        segs = [("M", float(ps[0][0]), float(ps[0][1]))]
        h = n // 2
        t0, th = _unit(ps[k % n] - ps[-k % n]), _unit(ps[(h + k) % n] - ps[(h - k) % n])
        _fit(ps[:h + 1], t0, -th, tol, segs)
        _fit(np.concatenate([ps[h:], ps[:1]]), th, -t0, tol, segs)
        return _merge_lines(segs)
    segs = [("M", float(p[cs[0]][0]), float(p[cs[0]][1]))]
    for a, b in zip(cs, cs[1:] + [cs[0] + n]):
        q = _smooth(p[np.arange(a, b + 1) % n], SMOOTH, False)
        m = len(q)
        j = max(1, min(k, m - 1))
        _fit(q, _unit(q[j] - q[0]), _unit(q[m - 1 - j] - q[m - 1]), tol, segs)
    return _merge_lines(segs)


def _merge_lines(segs, tol: float = 0.5):
    """Merges consecutive straight lines when all their vertices stay within `tol` pixel of the straight line that replaces them.

    The straight edge of a filmed shape carries one-pixel steps (encoding noise): they are not redrawn.
    """
    out, gone = [segs[0]], []
    for s in segs[1:]:
        if s[0] == "L" and out[-1][0] == "L" and len(out) >= 2:
            a = np.array(out[-2][-2:], float)
            b = np.array(s[1:], float)
            ch = b - a
            ln = float(np.hypot(*ch))
            if ln > 1e-9:
                pts = np.array(gone + [out[-1][1:]], float)
                d = np.abs(ch[0] * (pts[:, 1] - a[1]) - ch[1] * (pts[:, 0] - a[0])) / ln
                t = ((pts - a) @ ch) / (ln * ln)
                if float(d.max()) <= tol and float(t.min()) > 0 and float(t.max()) < 1:
                    gone.append(out[-1][1:])
                    out[-1] = s
                    continue
        out.append(s)
        gone = []
    return out


def trace(mask, tol: float = TOL, offset=(0.0, 0.0)):
    """Binary mask → complete path (all its outlines, holes included, to fill with the even-odd rule)."""
    path = []
    for p, _hole in contours(mask):
        if len(p) < 3:
            continue
        path += fit_closed(p + np.array(offset, float), tol)
    return path


def _num(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def path_d(path) -> str:
    """Path → `d` attribute of an SVG path (coordinates to a tenth of a pixel)."""
    out, first = [], True
    for seg in path:
        if seg[0] == "M":
            if not first:
                out.append("Z")
            first = False
        out.append(seg[0] + " ".join(_num(v) for v in seg[1:]))
    if not first:
        out.append("Z")
    return "".join(out)


def count(path):
    """(straight lines, curves) of a path."""
    return sum(1 for s in path if s[0] == "L"), sum(1 for s in path if s[0] == "C")


def polylines(path, step: float = 2.0):
    """Path → list of closed polylines (N×2 points), curves sampled about every `step` pixels."""
    subs, cur, pos = [], [], None
    for seg in path:
        if seg[0] == "M":
            if len(cur) >= 3:
                subs.append(np.array(cur))
            pos = np.array(seg[1:3], float)
            cur = [pos]
        elif seg[0] == "L":
            pos = np.array(seg[1:3], float)
            cur.append(pos)
        else:
            c = np.array([pos, seg[1:3], seg[3:5], seg[5:7]], float)
            ln = float(np.hypot(*(c[1] - c[0])) + np.hypot(*(c[2] - c[1])) + np.hypot(*(c[3] - c[2])))
            m = int(min(64, max(4, math.ceil(ln / step))))
            cur.extend(list(_bez(c, np.linspace(0, 1, m + 1)[1:])))
            pos = c[3]
    if len(cur) >= 3:
        subs.append(np.array(cur))
    return subs


def coverage(path, shape, origin=(0, 0), ss: int = 4):
    """Share of each pixel covered by a path, from 0 to 1, over a window `shape` (h, w) whose corner is at `origin` (x, y).

    Even-odd fill, supersampled `ss` times: OpenCV's antialiasing, by contrast, thickens each shape by half a pixel.
    """
    import cv2

    h, w = shape
    canvas = np.zeros((h * ss, w * ss), np.uint8)
    polys = [np.round(((s - np.array(origin, float)) * ss - 0.5) * 16).astype(np.int32) for s in polylines(path)]
    if polys:
        cv2.fillPoly(canvas, polys, 255, lineType=cv2.LINE_8, shift=4)
    return cv2.resize(canvas, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
