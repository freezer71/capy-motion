"""Easing curves: reference library and fitting on a measured trajectory.

Input: a series of values measured frame by frame during a movement (position, scale, opacity…).
Output: the closest named curve, a fitted cubic-bezier (usable as is in CSS / After Effects /
Remotion), and a spring if the value overshoots its target before settling.
"""
from __future__ import annotations

import math

# cubic-bezier equivalents of the named curves (easings.net)
BEZIER = {
    "linear": (0.0, 0.0, 1.0, 1.0),
    "easeInSine": (0.12, 0, 0.39, 0), "easeOutSine": (0.61, 1, 0.88, 1), "easeInOutSine": (0.37, 0, 0.63, 1),
    "easeInQuad": (0.11, 0, 0.5, 0), "easeOutQuad": (0.5, 1, 0.89, 1), "easeInOutQuad": (0.45, 0, 0.55, 1),
    "easeInCubic": (0.32, 0, 0.67, 0), "easeOutCubic": (0.33, 1, 0.68, 1), "easeInOutCubic": (0.65, 0, 0.35, 1),
    "easeInQuart": (0.5, 0, 0.75, 0), "easeOutQuart": (0.25, 1, 0.5, 1), "easeInOutQuart": (0.76, 0, 0.24, 1),
    "easeInQuint": (0.64, 0, 0.78, 0), "easeOutQuint": (0.22, 1, 0.36, 1), "easeInOutQuint": (0.83, 0, 0.17, 1),
    "easeInExpo": (0.7, 0, 0.84, 0), "easeOutExpo": (0.16, 1, 0.3, 1), "easeInOutExpo": (0.87, 0, 0.13, 1),
    "easeInCirc": (0.55, 0, 1, 0.45), "easeOutCirc": (0, 0.55, 0.45, 1), "easeInOutCirc": (0.85, 0, 0.15, 1),
    "easeInBack": (0.36, 0, 0.66, -0.56), "easeOutBack": (0.34, 1.56, 0.64, 1), "easeInOutBack": (0.68, -0.6, 0.32, 1.6),
}


def _named():
    import numpy as np

    def io(fin):
        return lambda u: np.where(u < 0.5, fin(2 * u) / 2, 1 - fin(2 - 2 * u) / 2)

    def out(fin):
        return lambda u: 1 - fin(1 - u)

    ins = {
        "Sine": lambda u: 1 - np.cos(u * np.pi / 2),
        "Quad": lambda u: u ** 2,
        "Cubic": lambda u: u ** 3,
        "Quart": lambda u: u ** 4,
        "Quint": lambda u: u ** 5,
        "Expo": lambda u: np.where(u <= 0, 0.0, 2.0 ** (10 * u - 10)),
        "Circ": lambda u: 1 - np.sqrt(np.clip(1 - u ** 2, 0, 1)),
        "Back": lambda u: 2.70158 * u ** 3 - 1.70158 * u ** 2,
    }
    table = {"linear": lambda u: u}
    for name, f in ins.items():
        table[f"easeIn{name}"] = f
        table[f"easeOut{name}"] = out(f)
        table[f"easeInOut{name}"] = io(f)
    return table


def ease(name: str, u):
    """Value of a named curve for u between 0 and 1."""
    import numpy as np

    return _named()[name](np.clip(np.asarray(u, dtype=np.float64), 0, 1))


def bezier(u, x1, y1, x2, y2):
    """cubic-bezier(x1, y1, x2, y2) evaluated at u (normalized time), as in CSS."""
    import numpy as np

    u = np.clip(np.asarray(u, dtype=np.float64), 0, 1)
    lo, hi = np.zeros_like(u), np.ones_like(u)
    for _ in range(40):  # bisection on the parameter s such that x(s) = u
        s = (lo + hi) / 2
        x = 3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s ** 2 * x2 + s ** 3
        lo = np.where(x < u, s, lo)
        hi = np.where(x >= u, s, hi)
    s = (lo + hi) / 2
    return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s ** 2 * y2 + s ** 3


def spring(u, zeta, omega):
    """Damped spring (step response): overshoots 1 then settles on it. u = normalized time."""
    import numpy as np

    u = np.asarray(u, dtype=np.float64)
    zeta = min(max(zeta, 1e-3), 0.999)
    wd = omega * math.sqrt(1 - zeta ** 2)
    return 1 - np.exp(-zeta * omega * u) * (np.cos(wd * u) + (zeta * omega / wd) * np.sin(wd * u))


def fit_easing(values, duration_s: float | None = None, top: int = 4) -> dict:
    """Fits the curves on `values` (regular samples, from the start to the end of the movement).

    `values` is normalized into a 0 → 1 progress from the first and the last value.
    """
    import numpy as np
    from scipy.optimize import least_squares

    v = np.asarray(values, dtype=np.float64)
    ok = ~np.isnan(v)
    if ok.sum() < 3 or abs(v[ok][-1] - v[ok][0]) < 1e-9:
        return {"ok": False, "reason": "not enough points or no variation"}
    n = len(v)
    u = np.linspace(0, 1, n)
    p = (v - v[ok][0]) / (v[ok][-1] - v[ok][0])
    um, pm = u[ok], p[ok]

    def rmse(curve):
        return float(np.sqrt(np.mean((curve - pm) ** 2)))

    table = _named()
    scores = sorted(((rmse(f(um)), name) for name, f in table.items()))
    ranking = [{"name": name, "rmse": round(r, 4), "bezier": list(BEZIER[name])} for r, name in scores[:top]]
    best_name = scores[0][1]

    # free cubic-bezier, initialized on the best named curves
    best_bz, best_bz_r = None, 1e9
    for _, name in scores[:3]:
        x0 = np.array(BEZIER[name], dtype=np.float64)
        try:
            res = least_squares(lambda q: bezier(um, *q) - pm, x0, bounds=([0, -1.5, 0, -1.5], [1, 2.5, 1, 2.5]), max_nfev=200)
        except Exception:
            continue
        r = rmse(bezier(um, *res.x))
        if r < best_bz_r:
            best_bz, best_bz_r = res.x, r

    def reach(level):
        idx = np.where(pm >= level)[0]
        return float(um[idx[0]]) if len(idx) else None

    t50, t90 = reach(0.5), reach(0.9)
    overshoot = float(pm.max() - 1.0)
    undershoot = float(-pm.min())
    lin_r = rmse(um)
    if overshoot > 0.03:
        family = "bounce (overshoots the target then settles)"
    elif undershoot > 0.03:
        family = "anticipation (backs up before moving off)"
    elif lin_r < 0.03:
        family = "linear (constant speed)"
    elif t50 is not None and t50 < 0.36:
        family = "deceleration (ease-out: starts fast, settles gently)"
    elif t50 is not None and t50 > 0.64:
        family = "acceleration (ease-in: starts gently, ends fast)"
    else:
        family = "S (ease-in-out: accelerates then decelerates)"

    out = {
        "ok": True, "samples": int(ok.sum()), "family": family, "best": best_name, "best_rmse": round(scores[0][0], 4),
        "ranking": ranking,
        "bezier": [round(float(x), 3) for x in best_bz] if best_bz is not None else list(BEZIER[best_name]),
        "bezier_rmse": round(best_bz_r, 4) if best_bz is not None else None,
        "t50": round(t50, 3) if t50 is not None else None, "t90": round(t90, 3) if t90 is not None else None,
        "overshoot": round(overshoot, 4), "linear_rmse": round(lin_r, 4),
        "progress": [round(float(x), 4) if not math.isnan(x) else None for x in p],
    }
    if duration_s:
        out["duration_s"] = round(duration_s, 4)
        if t90 is not None:
            out["time_to_90pct_s"] = round(t90 * duration_s, 4)
    if overshoot > 0.03:
        try:
            res = least_squares(lambda q: spring(um, q[0], q[1]) - pm, [0.5, 12.0], bounds=([0.05, 1.0], [0.99, 80.0]))
            zeta, omega = float(res.x[0]), float(res.x[1])
            sp = {"zeta": round(zeta, 3), "omega_normalized": round(omega, 3), "rmse": round(rmse(spring(um, zeta, omega)), 4)}
            if duration_s:
                w = omega / duration_s  # rad/s
                sp.update({"omega_rad_s": round(w, 2), "stiffness": round(w * w, 1), "damping": round(2 * zeta * w, 2), "mass": 1,
                           "note": "spring with mass 1: stiffness = ω², damping = 2ζω (Remotion / Framer Motion convention)"})
            out["spring"] = sp
        except Exception:
            pass
    return out


def describe(fit: dict) -> str:
    """One readable line for the summary."""
    if not fit.get("ok"):
        return "curve not measurable"
    bz = ", ".join(f"{x:g}" for x in fit["bezier"])
    s = f"{fit['family']} · closest: {fit['best']} (gap {fit['best_rmse']:.3f}) · cubic-bezier({bz})"
    if fit.get("spring"):
        sp = fit["spring"]
        s += f" · spring ζ={sp['zeta']}" + (f", stiffness {sp['stiffness']}, damping {sp['damping']}" if "stiffness" in sp else "")
    if fit.get("overshoot", 0) > 0.03:
        s += f" · overshoot {100 * fit['overshoot']:.0f}%"
    return s
