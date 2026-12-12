"""`capy compare`: measures how faithful a reproduction is to the original.

It is the numeric proof of the extraction work: if the reproduction was made from the reproduction
blueprint alone (without seeing the original), each gap measured here points to a piece of information the blueprint lacked.
"""
from __future__ import annotations

import json

import math
from pathlib import Path

from .common import Workdir, die, hex_of, info, make_sheet, rgb_of_hex, save_image, save_json, srgb_to_oklab, tc


def register(sub):
    p = sub.add_parser("compare", help="compares a reproduction to the original: structure, rhythm, camera, color, layout, text, sound")
    p.add_argument("original", help="analysis folder of the original")
    p.add_argument("reproduction", help="video file of the reproduction, or its analysis folder")
    p.add_argument("--name", default="reproduction", help="name of this comparison (default: reproduction)")
    p.add_argument("--force", action="store_true", help="redoes the analysis of the reproduction")
    p.add_argument("--no-video", action="store_true", help="does not build the side-by-side video")
    p.add_argument("--all-frames", action="store_true", help="also builds sheets of ALL the frames, pair by pair (to review the motion frame by frame)")
    p.set_defaults(func=cmd_compare)


def _ssim(a, b):
    import cv2
    import numpy as np

    a, b = a.astype(np.float64), b.astype(np.float64)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    blur = lambda x: cv2.GaussianBlur(x, (11, 11), 1.5)  # noqa: E731
    mu_a, mu_b = blur(a), blur(b)
    va, vb, vab = blur(a * a) - mu_a ** 2, blur(b * b) - mu_b ** 2, blur(a * b) - mu_a * mu_b
    return float((((2 * mu_a * mu_b + c1) * (2 * vab + c2)) / ((mu_a ** 2 + mu_b ** 2 + c1) * (va + vb + c2))).mean())


def _corr(a, b):
    import numpy as np

    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    n = min(len(a), len(b))
    if n < 3:
        return 0.0
    a, b = a[:n] - a[:n].mean(), b[:n] - b[:n].mean()
    den = math.sqrt(float((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / den) if den > 1e-12 else 0.0


def _best_lag(a, b, max_lag: int = 8):
    """Maximum correlation when shifting b from −max_lag to +max_lag frames (b late → positive lag)."""
    import numpy as np

    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    best = (-2.0, 0)
    for lag in range(-max_lag, max_lag + 1):
        if lag >= 0:
            r = _corr(a[: len(a) - lag] if lag else a, b[lag:])
        else:
            r = _corr(a[-lag:], b[: len(b) + lag])
        if r > best[0]:
            best = (r, lag)
    return best


def _match(a, b, tol):
    """Pairs two lists of instants (frames) within ±tol; returns pairs, unpaired from a, unpaired from b."""
    b_left = sorted(b)
    pairs, miss = [], []
    for x in sorted(a):
        cand = [y for y in b_left if abs(y - x) <= tol]
        if cand:
            y = min(cand, key=lambda v: abs(v - x))
            pairs.append((x, y))
            b_left.remove(y)
        else:
            miss.append(x)
    return pairs, miss, b_left


def _palette_distance(pa, pb):
    """Mean gap (ΔE OKLab × 100) between two palettes, weighted by the share of each color, in both directions."""
    import numpy as np

    def one(src, dst):
        tot, acc = 0.0, 0.0
        labs = srgb_to_oklab(np.array([rgb_of_hex(c["hex"]) for c in dst], dtype=np.float64))
        for c in src:
            lab = srgb_to_oklab(np.array(rgb_of_hex(c["hex"]), dtype=np.float64))
            d = np.linalg.norm(labs - lab, axis=1).min() * 100
            wgt = c.get("share", c.get("share_of_frame", 0.1))
            acc += wgt * d
            tot += wgt
        return acc / tot if tot else 0.0

    if not pa or not pb:
        return None
    return 0.5 * (one(pa, pb) + one(pb, pa))


def _ensure_analysis(parser, wd_path: Path, video_file: Path | None, force: bool, steps) -> Workdir:
    from .cmd_pipeline import run_step

    if video_file is not None:
        # An analysis already made under this name only holds for the file that produced it. If the reproduction has been
        # rendered again since, reusing it would silently compare the OLD render: everything is redone.
        stamp_file = wd_path / "source_stamp.json"
        st = video_file.stat()
        stamp = {"path": str(video_file.resolve()), "size": st.st_size, "mtime": int(st.st_mtime)}
        if (wd_path / "meta.json").exists() and not force:
            try:
                old_stamp = json.loads(stamp_file.read_text(encoding="utf-8"))
            except Exception:
                old_stamp = None
            if old_stamp != stamp:
                info("the reproduction has changed since the last comparison under this name: new analysis")
                force = True
        if not (wd_path / "meta.json").exists() or force:
            ok, err = run_step(parser, ["ingest", str(video_file), "--workdir", str(wd_path)] + (["--force"] if force else []))
            if not ok:
                die(f"cannot ingest the reproduction: {err}")
    wd = Workdir(wd_path)
    if video_file is not None:
        (wd_path / "source_stamp.json").write_text(json.dumps(stamp), encoding="utf-8")
    for name in steps:
        if name not in parser.capy_commands:
            continue
        if (wd.root / "data" / f"{name}.json").exists() and not force:
            continue
        info(f"analyzing the reproduction: {name}…")
        import contextlib
        import io

        with contextlib.redirect_stdout(io.StringIO()):
            ok, err = run_step(parser, [name, str(wd.root)])
        if not ok:
            info(f"  step {name} failed on the reproduction: {err}")
    return wd


def cmd_compare(args):
    import cv2
    import numpy as np

    from .cli import build_parser

    parser = build_parser()
    wo = Workdir(args.original)
    repro = Path(args.reproduction).expanduser()
    out_dir = wo.sub("compare") / args.name
    out_dir.mkdir(parents=True, exist_ok=True)
    # the reproduction is analyzed with exactly the same tools as the original
    wanted = [n for n in ("shots", "motion", "color", "audio", "text") if (wo.root / "data" / f"{n}.json").exists()]
    if repro.is_dir() and (repro / "meta.json").exists():
        wr = _ensure_analysis(parser, repro, None, args.force, wanted)
    elif repro.is_file():
        wr = _ensure_analysis(parser, out_dir / "analysis", repro, args.force, wanted)
    else:
        die(f"reproduction not found: {repro}")

    vo, vr = wo.meta["video"], wr.meta["video"]
    fps = wo.fps
    res = {"original": str(wo.root), "reproduction": str(wr.root), "scores": {}, "details": {}}
    lines = []

    def score(name, value, weight, text):
        res["scores"][name] = {"score": None if value is None else round(max(0.0, min(100.0, value)), 1), "weight": weight, "summary": text}
        lines.append((name, res["scores"][name]["score"], text))

    # ---- format ----
    fmt_ok = [vo["width"] == vr["width"] and vo["height"] == vr["height"], abs(vo["fps"] - vr["fps"]) < 0.01,
              abs(vo["duration"] - vr["duration"]) <= 2.0 / fps]
    res["details"]["format"] = {"original": {k: vo[k] for k in ("width", "height", "fps", "n_frames", "duration")},
                                "reproduction": {k: vr[k] for k in ("width", "height", "fps", "n_frames", "duration")}}
    score("format", 100.0 * sum(fmt_ok) / 3, 0.5,
          f"{vr['width']}×{vr['height']} at {vr['fps']} fps, {vr['duration']:.2f}s  (original: {vo['width']}×{vo['height']} at {vo['fps']} fps, {vo['duration']:.2f}s)")

    so, sr = wo.load_data("shots", required=False), wr.load_data("shots", required=False)
    ratio = wr.fps / fps  # to map the reproduction's frame numbers onto the original's

    def to_orig(f):
        return f / ratio

    # ---- structure: cuts and transitions at the same instants ----
    if so and sr:
        bo = sorted({c["frame"] for c in so["cuts"]} | {t["peak_frame"] for t in so["transitions"]})
        br = sorted({round(to_orig(c["frame"])) for c in sr["cuts"]} | {round(to_orig(t["peak_frame"])) for t in sr["transitions"]})
        pairs, miss, extra = _match(bo, br, 3)
        prec = len(pairs) / len(br) if br else (1.0 if not bo else 0.0)
        rec = len(pairs) / len(bo) if bo else 1.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        offs = [b - a for a, b in pairs]
        res["details"]["structure"] = {"original_boundaries": bo, "reproduction_boundaries": br, "matched": pairs, "missing_in_reproduction": miss,
                                       "extra_in_reproduction": extra, "mean_offset_frames": float(np.mean(offs)) if offs else None}
        score("structure", 100 * f1, 2.0,
              f"{len(pairs)}/{len(bo)} boundaries found within ±3 frames" + (f", mean offset {np.mean(offs):+.1f} fr" if offs else "")
              + (f" · missing: {', '.join('f%d' % m for m in miss)}" if miss else "") + (f" · extra: {', '.join('f%d' % m for m in extra)}" if extra else ""))

        # ---- visual rhythm: activity curve frame by frame ----
        do, dr = np.array(so["signals"]["diff"]), np.array(sr["signals"]["diff"])
        if abs(ratio - 1) > 1e-6:
            dr = np.interp(np.arange(len(do)) * ratio, np.arange(len(dr)), dr)
        r, lag = _best_lag(np.log1p(do), np.log1p(dr))
        still_o, still_r = so["stats"]["still_ratio"], sr["stats"]["still_ratio"]
        res["details"]["rhythm"] = {"activity_correlation": r, "best_lag_frames": lag, "still_ratio_original": still_o, "still_ratio_reproduction": still_r,
                                    "mean_activity_original": float(do.mean()), "mean_activity_reproduction": float(dr.mean())}
        score("visual rhythm", 100 * max(0.0, r), 2.0,
              f"correlation of the activity curves {r:.2f} (best lag {lag:+d} fr) · mean activity {dr.mean():.1f} vs {do.mean():.1f}")

    # ---- camera ----
    mo, mr = wo.load_data("motion", required=False), wr.load_data("motion", required=False)
    if mo and mr:
        zo, zr = np.log(np.array(mo["per_frame"]["scale"])), np.log(np.array(mr["per_frame"]["scale"]))
        po = np.hypot(mo["per_frame"]["dx"], mo["per_frame"]["dy"])
        pr = np.hypot(mr["per_frame"]["dx"], mr["per_frame"]["dy"]) * (vo["width"] / vr["width"])
        if abs(ratio - 1) > 1e-6:
            idx = np.arange(len(zo)) * ratio
            zr, pr = np.interp(idx, np.arange(len(zr)), zr) * ratio, np.interp(idx, np.arange(len(pr)), pr) * ratio
        # only frames where the motion is measurable on both sides are compared: during an unreadable transition,
        # one side may show a huge zoom rate and the other zero, without that saying anything about the camera
        oko = np.array(mo["per_frame"]["ok"], dtype=float)
        okr = np.array(mr["per_frame"]["ok"], dtype=float)
        if abs(ratio - 1) > 1e-6:
            okr = np.interp(np.arange(len(oko)) * ratio, np.arange(len(okr)), okr)
        nmin = min(len(zo), len(zr), len(oko), len(okr))
        both = (oko[:nmin] > 0.5) & (okr[:nmin] > 0.5)
        zo, zr, po, pr = zo[:nmin] * both, zr[:nmin] * both, po[:nmin] * both, pr[:nmin] * both
        rz, lagz = _best_lag(zo, zr, 6)
        rp, lagp = _best_lag(po, pr, 6)
        tot_o, tot_r = float(np.abs(zo).sum()), float(np.abs(zr).sum())
        pan_o, pan_r = float(po.sum()), float(pr.sum())
        res["details"]["camera"] = {"zoom_rate_correlation": rz, "zoom_lag": lagz, "pan_speed_correlation": rp, "pan_lag": lagp,
                                    "total_zoom_log_original": tot_o, "total_zoom_log_reproduction": tot_r,
                                    "total_pan_px_original": pan_o, "total_pan_px_reproduction": pan_r,
                                    "moves_original": len(mo["moves"]), "moves_reproduction": len(mr["moves"])}
        cam = 100 * (0.5 * max(0, rz) + 0.5 * max(0, rp))
        score("camera", cam, 2.0, f"zoom: correlation {rz:.2f} (total amount {tot_r:.2f} vs {tot_o:.2f}) · translation: correlation {rp:.2f} "
                                 f"({pan_r:.0f} px vs {pan_o:.0f} px)")

    # ---- color ----
    co, cr = wo.load_data("color", required=False), wr.load_data("color", required=False)
    if co and cr:
        dpal = _palette_distance(co["global"]["palette"], cr["global"]["palette"])
        dacc = _palette_distance(co["global"]["accents"][:2], cr["global"]["accents"][:2]) if co["global"]["accents"] and cr["global"]["accents"] else None
        mo_c = srgb_to_oklab(np.array([rgb_of_hex(h) for h in co["per_frame_mean_color"]], dtype=np.float64))
        mr_c = srgb_to_oklab(np.array([rgb_of_hex(h) for h in cr["per_frame_mean_color"]], dtype=np.float64))
        n = min(len(mo_c), int(len(mr_c) / ratio))
        idx = np.clip(np.round(np.arange(n) * ratio).astype(int), 0, len(mr_c) - 1)
        dmean = float(np.linalg.norm(mo_c[:n] - mr_c[idx], axis=1).mean() * 100)
        bg_o, bg_r = co["global"]["background"]["hex"], cr["global"]["background"]["hex"]
        dbg = float(np.linalg.norm(srgb_to_oklab(np.array(rgb_of_hex(bg_o), float)) - srgb_to_oklab(np.array(rgb_of_hex(bg_r), float))) * 100)
        res["details"]["color"] = {"palette_delta_e": dpal, "accent_delta_e": dacc, "per_frame_mean_delta_e": dmean, "background_delta_e": dbg,
                                   "background": [bg_o, bg_r], "accents_original": [a["hex"] for a in co["global"]["accents"][:3]],
                                   "accents_reproduction": [a["hex"] for a in cr["global"]["accents"][:3]],
                                   "luma_p50": [co["global"]["stats"]["luma_p50"], cr["global"]["stats"]["luma_p50"]]}
        parts = [d for d in (dpal, dacc if dacc is not None else None, dmean, dbg) if d is not None]
        # ΔE×100: ~2 = barely perceptible, 10 = clearly different
        score("color", 100 - 6.0 * float(np.mean(parts)), 1.5,
              f"palette ΔE {dpal:.1f} · accent ΔE {dacc if dacc is None else round(dacc, 1)} ({' '.join(res['details']['color']['accents_reproduction'][:1])} "
              f"vs {' '.join(res['details']['color']['accents_original'][:1])}) · background {bg_r} vs {bg_o} · mean color per frame ΔE {dmean:.1f}")

    # ---- layout frame by frame ----
    info("comparing frame by frame…")
    W = 320
    it_o, it_r = wo.video().frames(width=W, gray=True), wr.video().frames(width=W, gray=True)
    repro_frames = {}
    n_o = wo.n_frames
    need_idx = np.clip(np.round(np.arange(n_o) * ratio).astype(int), 0, wr.n_frames - 1)
    last_needed = int(need_idx.max())
    ssim_v, lay_v, edge_v = np.zeros(n_o), np.zeros(n_o), np.zeros(n_o)
    mot_v, mot_e = np.full(n_o, np.nan), np.zeros(n_o)  # where things move from one frame to the next, and how much
    prev_o = prev_r = None
    r_iter = iter(it_r)
    cur_r = None
    cur_r_idx = -1
    for i, go in it_o:
        tgt = int(need_idx[i])
        while cur_r_idx < tgt:
            try:
                cur_r_idx, cur_r = next(r_iter)
            except StopIteration:
                break
        if cur_r is None:
            break
        gr = cur_r if cur_r.shape == go.shape else cv2.resize(cur_r, (go.shape[1], go.shape[0]), interpolation=cv2.INTER_AREA)
        ssim_v[i] = _ssim(go, gr)
        lo_ = cv2.resize(cv2.GaussianBlur(go, (0, 0), 3), (64, 36), interpolation=cv2.INTER_AREA).astype(np.float64).ravel()
        lr_ = cv2.resize(cv2.GaussianBlur(gr, (0, 0), 3), (64, 36), interpolation=cv2.INTER_AREA).astype(np.float64).ravel()
        lay_v[i] = _corr(lo_, lr_)
        eo = cv2.GaussianBlur((cv2.Canny(go, 40, 120) > 0).astype(np.float32), (0, 0), 4).ravel()
        er = cv2.GaussianBlur((cv2.Canny(gr, 40, 120) > 0).astype(np.float32), (0, 0), 4).ravel()
        edge_v[i] = _corr(eo, er)
        if prev_o is not None and prev_r is not None and prev_r.shape == gr.shape:
            do = cv2.resize(cv2.GaussianBlur(cv2.absdiff(go, prev_o).astype(np.float32), (0, 0), 4), (64, 36), interpolation=cv2.INTER_AREA).ravel()
            dr = cv2.resize(cv2.GaussianBlur(cv2.absdiff(gr, prev_r).astype(np.float32), (0, 0), 4), (64, 36), interpolation=cv2.INTER_AREA).ravel()
            mot_e[i] = float(do.mean())
            if do.mean() > 0.6 and dr.mean() > 0.2:  # below that, the frame is almost still: nothing to correlate
                mot_v[i] = _corr(do.astype(np.float64), dr.astype(np.float64))
        prev_o, prev_r = go, gr
    segs = (so or {}).get("segments") or [{"id": 1, "start_frame": 0, "end_frame": n_o - 1}]
    per_seg = []
    for s in segs:
        a, b = s["start_frame"], min(s["end_frame"], n_o - 1)
        per_seg.append({"id": s["id"], "start_frame": a, "end_frame": b, "ssim": float(ssim_v[a:b + 1].mean()),
                        "layout_corr": float(lay_v[a:b + 1].mean()), "edge_corr": float(edge_v[a:b + 1].mean())})
    res["details"]["frames"] = {"ssim_mean": float(ssim_v.mean()), "layout_corr_mean": float(lay_v.mean()), "edge_corr_mean": float(edge_v.mean()),
                                "per_segment": per_seg, "per_frame": {"ssim": np.round(ssim_v, 3), "layout_corr": np.round(lay_v, 3), "edge_corr": np.round(edge_v, 3)},
                                "note": "layout_corr = correlation of heavily blurred luminances (where the light and dark masses are); "
                                        "edge_corr = correlation of blurred edge maps (where the shapes are); ssim = fine similarity."}
    worst = sorted(per_seg, key=lambda s: s["layout_corr"])[:3]
    score("layout", 100 * max(0.0, 0.5 * lay_v.mean() + 0.5 * edge_v.mean()), 3.0,
          f"masses {lay_v.mean():.2f} · shapes {edge_v.mean():.2f} · SSIM {ssim_v.mean():.2f} · least faithful segments: "
          + ", ".join(f"S{s['id']} ({s['layout_corr']:.2f})" for s in worst))

    # ---- text ----
    to, tr = wo.load_data("text", required=False), wr.load_data("text", required=False)
    if to and tr and to.get("tracks") is not None and tr.get("tracks") is not None:
        from rapidfuzz import fuzz

        def norm(sx):
            n = " ".join(str(sx).upper().split())
            for lead in ("V ", "✓ ", "√ "):  # check mark read as a letter in front of a label
                if n.startswith(lead) and len(n) > len(lead) + 2:
                    n = n[len(lead):]
            return n

        def tracks(tj):
            out = []
            for t in tj["tracks"]:
                if t.get("text"):
                    out.append(t)
            return out

        A, B = tracks(to), tracks(tr)

        # 1) Presence over time, text by text. The same text can be split into different tracks from one video
        #    to the other (it leaves the frame, comes back, changes size): so the frames where it is on screen are compared.
        def frames_of(t, scale=1.0):
            return set(range(int(round(t.get("first_frame", 0) / scale)), int(round(t.get("last_frame", 0) / scale)) + 1))

        raw_keys = sorted({norm(t["text"]) for t in A}, key=len, reverse=True)
        alias = {}
        for k in raw_keys:  # a truncated reading ("… AFTER COMPL") joins the full reading
            full = next((q for q in alias.values() if q != k and len(k) >= 6 and q.startswith(k)), None)
            alias[k] = full or k
        keys_a = sorted(set(alias.values()))

        def key_of(text):
            n = norm(text)
            if n in alias:
                return alias[n]
            best = max(keys_a, key=lambda k: fuzz.ratio(n, k), default=None)
            if best is not None and fuzz.ratio(n, best) >= 80:
                return best
            # piece of a text of the original ("GENERATE" for "GENERATE + 2,000"): same text, read in two parts
            inside = [k for k in keys_a if len(n) >= 4 and n in k and len(n) >= 0.35 * len(k)]
            return max(inside, key=len) if inside else n

        pres_a, pres_b = {}, {}
        for t in A:
            pres_a.setdefault(alias[norm(t["text"])], set()).update(frames_of(t))
        for t in B:
            pres_b.setdefault(key_of(t["text"]), set()).update(frames_of(t, ratio))
        presence, wsum, acc = [], 0.0, 0.0
        for k in sorted(set(pres_a) | set(pres_b), key=lambda k: min(pres_a.get(k) or pres_b.get(k))):
            fa_, fb_ = pres_a.get(k, set()), pres_b.get(k, set())
            union = len(fa_ | fb_)
            iou = len(fa_ & fb_) / union if union else 0.0
            # a tiny text seen on one side only weighs little: it is often one OCR reading too many or too few
            wgt = union * (1.0 if fa_ and fb_ else 0.5)
            wsum += wgt
            acc += wgt * iou
            presence.append({"text": k, "frames_original": len(fa_), "frames_reproduction": len(fb_), "overlap_iou": round(iou, 3),
                             "first_original": min(fa_) if fa_ else None, "first_reproduction": min(fb_) if fb_ else None})
        presence_score = acc / wsum if wsum else 1.0

        # 2) Geometry: each track of the original against the track of the same text that overlaps it most in time
        rows = []
        for a in A:
            fa_ = frames_of(a)
            cands = [(len(fa_ & frames_of(b, ratio)), b) for b in B if key_of(b["text"]) == alias[norm(a["text"])]]
            cands = [c for c in cands if c[0] > 0]
            if not cands:
                rows.append({"text": a["text"], "match": None, "first_frame": a.get("first_frame")})
                continue
            b = max(cands, key=lambda c: c[0])[1]
            row = {"text": a["text"], "match": b["text"],
                   "start_offset_frames": round(to_orig(b.get("first_frame", 0)) - a.get("first_frame", 0), 1),
                   "end_offset_frames": round(to_orig(b.get("last_frame", 0)) - a.get("last_frame", 0), 1)}
            ha, hb = a.get("cap_height_px"), b.get("cap_height_px")
            if ha and hb:
                row["size_ratio"] = round(hb * (vo["height"] / vr["height"]) / ha, 3)
            ba, bb = a.get("box"), b.get("box")
            if isinstance(ba, dict) and isinstance(bb, dict):
                kx, ky = vo["width"] / vr["width"], vo["height"] / vr["height"]
                row["position_offset_px"] = [round((bb["x"] + bb["w"] / 2) * kx - (ba["x"] + ba["w"] / 2), 1),
                                             round((bb["y"] + bb["h"] / 2) * ky - (ba["y"] + ba["h"] / 2), 1)]
            if a.get("color") and b.get("color"):
                try:
                    row["color_delta_e"] = round(float(np.linalg.norm(srgb_to_oklab(np.array(rgb_of_hex(a["color"]), float))
                                                                       - srgb_to_oklab(np.array(rgb_of_hex(b["color"]), float))) * 100), 1)
                except Exception:
                    pass
            rows.append(row)
        found = [r for r in rows if r["match"]]
        both = [q for q in presence if q["frames_original"] and q["frames_reproduction"]]
        only_a = [q["text"] for q in presence if q["frames_original"] and not q["frames_reproduction"]]
        only_b = [q["text"] for q in presence if q["frames_reproduction"] and not q["frames_original"]]
        starts = [abs(q["first_reproduction"] - q["first_original"]) for q in both]
        res["details"]["text"] = {"presence": presence, "presence_score": presence_score, "tracks": rows, "missing_in_reproduction": only_a,
                                  "extra_in_reproduction": only_b, "median_abs_first_appearance_offset_frames": float(np.median(starts)) if starts else None,
                                  "note": "presence = frames where each text is on screen, compared from one video to the other (overlap); "
                                          "tracks = size, position, color on the track that overlaps each original track most"}
        score("text", 100 * presence_score, 2.0,
              f"{len(both)}/{len(pres_a)} texts found · mean overlap of their on-screen presence {presence_score:.2f}"
              + (f" · first appearance within {np.median(starts):.0f} frame(s) (median)" if starts else "")
              + (f" · missing: {', '.join(only_a[:4])}" if only_a else "") + (f" · extra: {', '.join(only_b[:4])}" if only_b else ""))

    # ---- sound ----
    ao, ar = wo.load_data("audio", required=False), wr.load_data("audio", required=False)
    if ao and not ar:
        score("sound", 0.0, 2.0, "the reproduction has no analyzable soundtrack (the original has one)")
    elif ao and ar:
        det, parts = {}, []

        def g(d, *path):
            for k in path:
                if not isinstance(d, dict) or k not in d:
                    return None
                d = d[k]
            return d

        lo_, lr_ = g(ao, "loudness", "integrated_lufs"), g(ar, "loudness", "integrated_lufs")
        if lo_ is not None and lr_ is not None:
            det["lufs"] = [lo_, lr_]
            parts.append(max(0.0, 100 - 12 * abs(lo_ - lr_)))
        bo_, br_ = g(ao, "tempo", "bpm"), g(ar, "tempo", "bpm")
        if bo_ and br_:
            rt = br_ / bo_
            err = min(abs(rt - 1), abs(rt - 2), abs(rt - 0.5))
            det["bpm"] = [bo_, br_]
            parts.append(max(0.0, 100 - 500 * err))
        ko, kr = g(ao, "key"), g(ar, "key")
        if isinstance(ko, dict) and isinstance(kr, dict) and ko.get("tonic") and kr.get("tonic"):
            det["key"] = [f"{ko.get('tonic')} {ko.get('mode')}", f"{kr.get('tonic')} {kr.get('mode')}"]
            parts.append(100.0 if (ko.get("tonic"), ko.get("mode")) == (kr.get("tonic"), kr.get("mode")) else 40.0)
        for key, wname in (("onset_strength", "onsets"), ("rms_db", "level")):
            xo, xr = g(ao, "per_frame", key), g(ar, "per_frame", key)
            if xo and xr:
                xo, xr = np.array([v if v is not None else 0 for v in xo], float), np.array([v if v is not None else 0 for v in xr], float)
                if abs(ratio - 1) > 1e-6:
                    xr = np.interp(np.arange(len(xo)) * ratio, np.arange(len(xr)), xr)
                r, lag = _best_lag(xo, xr, 6)
                det[f"{key}_correlation"] = r
                det[f"{key}_lag"] = lag
                parts.append(100 * max(0.0, r))
        eo_ = [e.get("frame", round(e.get("t", 0) * fps)) for e in (ao.get("events") or []) if e.get("kind") not in ("silence",)]
        er_ = [round(to_orig(e.get("frame", round(e.get("t", 0) * wr.fps)))) for e in (ar.get("events") or []) if e.get("kind") not in ("silence",)]
        if eo_:
            pairs, miss, extra = _match(eo_, er_, 3)
            det["events"] = {"original": len(eo_), "reproduction": len(er_), "matched": len(pairs), "missing_frames": miss[:40], "extra_frames": extra[:40]}
            pr_ = len(pairs) / len(er_) if er_ else 0.0
            rc_ = len(pairs) / len(eo_)
            parts.append(100 * (2 * pr_ * rc_ / (pr_ + rc_) if pr_ + rc_ else 0.0))
        res["details"]["audio"] = det
        txt = []
        if "lufs" in det:
            txt.append(f"level {det['lufs'][1]:.1f} vs {det['lufs'][0]:.1f} LUFS")
        if "bpm" in det:
            txt.append(f"tempo {det['bpm'][1]:.1f} vs {det['bpm'][0]:.1f} BPM")
        if "key" in det:
            txt.append(f"key {det['key'][1]} vs {det['key'][0]}")
        if "onset_strength_correlation" in det:
            txt.append(f"onsets: correlation {det['onset_strength_correlation']:.2f}")
        if "rms_db_correlation" in det:
            txt.append(f"level over time: correlation {det['rms_db_correlation']:.2f}")
        if "events" in det:
            txt.append(f"events {det['events']['matched']}/{det['events']['original']} found within ±3 fr")
        score("sound", float(np.mean(parts)) if parts else None, 2.0, " · ".join(txt) or "nothing comparable")

    # ---- overall score ----
    num = sum(v["score"] * v["weight"] for v in res["scores"].values() if v["score"] is not None)
    den = sum(v["weight"] for v in res["scores"].values() if v["score"] is not None)
    res["global_score"] = round(num / den, 1) if den else None
    res["note"] = ("Indicative score: it aggregates structural measurements, not perceived quality. Inset media replaced by stand-ins "
                   "lower \"layout\" and SSIM without the reproduction being unfaithful. Always look at the side-by-side sheets.")

    # ---- exhaustive check: the whole duration, frame by frame, no sampling ----
    ex = {"frames": int(n_o),
          "layout_ge_0.8": int((lay_v >= 0.8).sum()), "layout_ge_0.6": int((lay_v >= 0.6).sum()),
          "edge_ge_0.8": int((edge_v >= 0.8).sum()), "edge_ge_0.6": int((edge_v >= 0.6).sum()),
          "frames_layout_below_0.5": [int(i) for i in np.where(lay_v < 0.5)[0]]}
    moving = ~np.isnan(mot_v)
    if moving.any():
        ex["motion_map"] = {"moving_frames": int(moving.sum()), "median_corr": float(np.nanmedian(mot_v)),
                            "ge_0.6": int((mot_v[moving] >= 0.6).sum()), "below_0.3": [int(i) for i in np.where(moving & (mot_v < 0.3))[0]],
                            "note": "for each frame that moves: correlation between the map of what changes since the previous frame in the original "
                                    "and in the reproduction (is the motion in the same place, at the same time)"}
    if so and sr and "signals" in so and "signals" in sr:
        d_o, d_r = np.array(so["signals"]["diff"], dtype=float), np.array(sr["signals"]["diff"], dtype=float)
        if abs(ratio - 1) > 1e-6:
            d_r = np.interp(np.arange(len(d_o)) * ratio, np.arange(len(d_r)), d_r)
        k = max(2, int(round(fps)))
        per_sec = []
        for a in range(0, min(len(d_o), len(d_r)) - k + 1, k):
            xo, xr = np.log1p(d_o[a:a + k]), np.log1p(d_r[a:a + k])
            per_sec.append({"second": a // k, "corr": round(_corr(xo, xr), 2), "activity_original": round(float(d_o[a:a + k].mean()), 2),
                            "activity_reproduction": round(float(d_r[a:a + k].mean()), 2)})
        ex["motion_per_second"] = per_sec
    # sound: the two waveforms themselves (1.00 = same track; close to 0 = remade music, even if tempo and structure are right)
    try:
        import subprocess

        def _pcm(path):
            raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                                 stdout=subprocess.PIPE).stdout
            return np.frombuffer(raw, dtype=np.float32)
        pa, pb = _pcm(wo.video_path), _pcm(wr.video_path)
        m = min(len(pa), len(pb))
        if m > 16000:
            best = max((float(np.corrcoef(pa[max(0, l):m + min(0, l)], pb[max(0, -l):m - max(0, l)])[0, 1]), l) for l in range(-800, 801, 8))
            ex["audio_waveform"] = {"corr": round(best[0], 4), "lag_ms": round(best[1] / 16.0, 1), "seconds": round(m / 16000, 2)}
    except Exception:
        pass
    # color and background frame by frame: a reproduction can have the right masses and be bathed in a glow the original does not have
    try:
        def _col(v, idx=None):
            sh, md = [], []
            for _, im in v.frames(width=240):
                a = im.astype(np.int16)
                sh.append(float(((a.max(axis=2) - a.min(axis=2)) > 40).mean()) * 100)
                md.append(float(np.median(a.mean(axis=2))))
            sh, md = np.array(sh), np.array(md)
            return (sh, md) if idx is None else (sh[np.clip(idx, 0, len(sh) - 1)], md[np.clip(idx, 0, len(md) - 1)])
        sh_o, md_o = _col(wo.video())
        sh_r, md_r = _col(wr.video(), need_idx)
        m_ = min(len(sh_o), len(sh_r))
        sh_o, sh_r, md_o, md_r = sh_o[:m_], sh_r[:m_], md_o[:m_], md_r[:m_]
        k = max(2, int(round(fps)))
        secs = [{"second": a // k, "from_frame": a, "colored_original": round(float(sh_o[a:a + k].mean()), 1), "colored_reproduction": round(float(sh_r[a:a + k].mean()), 1),
                 "median_level_original": round(float(md_o[a:a + k].mean()), 1), "median_level_reproduction": round(float(md_r[a:a + k].mean()), 1)}
                for a in range(0, m_ - k + 1, k)]
        ex["colored_share"] = {"original_mean": round(float(sh_o.mean()), 2), "reproduction_mean": round(float(sh_r.mean()), 2),
                               "mean_abs_gap": round(float(np.abs(sh_o - sh_r).mean()), 2), "per_second": secs,
                               "note": "share of clearly colored pixels (gap between channels > 40); a lasting gap betrays glows too many or too few"}
        ex["median_level_gap"] = round(float(np.abs(md_o - md_r).mean()), 2)
    except Exception:
        pass
    res["details"]["exhaustive"] = ex
    # full-resolution details: the sheets' thumbnails hide outlines, glows and small objects
    try:
        dm = sorted({s["start_frame"] + (s["end_frame"] - s["start_frame"]) // 2 for s in segs} | {int(n_o * q) for q in (0.02, 0.2, 0.45, 0.62, 0.8, 0.93)})
        dm = [m for m in dm if m < n_o][:12]
        fo_ = wo.video().get_many(dm)
        fr2 = wr.video().get_many([int(need_idx[m]) for m in dm])
        dt, dl = [], []
        for m in dm:
            a, b = fo_.get(m), fr2.get(int(need_idx[m]))
            if a is None or b is None:
                continue
            if b.shape != a.shape:
                b = cv2.resize(b, (a.shape[1], a.shape[0]))
            h_, w_ = a.shape[:2]
            cw, chh = min(w_, 940), min(h_, 530)
            x0, y0 = (w_ - cw) // 2, (h_ - chh) // 2
            dt += [a[y0:y0 + chh, x0:x0 + cw], b[y0:y0 + chh, x0:x0 + cw]]
            dl += [f"ORIGINAL f{m:04d} · center, actual pixels", "REPRODUCTION"]
        detail_sheets = [save_image(out_dir / f"details_full_resolution_{k0 // 8 + 1:02d}.png",
                                    make_sheet(dt[k0:k0 + 8], dl[k0:k0 + 8], cols=2, title="full-resolution details — ORIGINAL on the left, REPRODUCTION on the right"))
                         for k0 in range(0, len(dt), 8)]
    except Exception:
        detail_sheets = []
    # the least faithful frames, to look first where things go wrong
    cand = [int(i) for i in np.argsort(0.5 * lay_v + 0.5 * edge_v)]
    picked = []
    for i in cand:
        if all(abs(i - j) > 6 for j in picked):
            picked.append(i)
        if len(picked) == 12:
            break
    picked.sort()
    wf_o = wo.video().get_many(picked, width=470)
    wf_r = wr.video().get_many([int(need_idx[m]) for m in picked], width=470)
    wt, wl = [], []
    for m in picked:
        a, b = wf_o.get(m), wf_r.get(int(need_idx[m]))
        if a is None or b is None:
            continue
        if b.shape != a.shape:
            b = cv2.resize(b, (a.shape[1], a.shape[0]))
        wt += [a, b]
        wl += [f"ORIGINAL f{m:04d}", f"REPRO · masses {lay_v[m]:.2f} · shapes {edge_v[m]:.2f}"]
    worst_sheet = save_image(out_dir / "least_faithful_frames.png", make_sheet(wt, wl, cols=4, title="the 12 least faithful frames — ORIGINAL on the left, REPRODUCTION on the right"))
    all_sheets = []
    if args.all_frames:
        info("sheets of all the frames…")
        per = 40
        for k0 in range(0, n_o, per):
            idx = list(range(k0, min(n_o, k0 + per)))
            ao_ = wo.video().get_many(idx, width=236)
            ar_ = wr.video().get_many([int(need_idx[m]) for m in idx], width=236)
            tt, ll = [], []
            for m in idx:
                a, b = ao_.get(m), ar_.get(int(need_idx[m]))
                if a is None or b is None:
                    continue
                if b.shape != a.shape:
                    b = cv2.resize(b, (a.shape[1], a.shape[0]))
                tt += [a, b]
                ll += [f"O f{m:04d}", f"R {lay_v[m]:.2f}"]
            all_sheets.append(save_image(out_dir / f"all_frames_{k0 // per + 1:02d}.png",
                                         make_sheet(tt, ll, cols=8, title=f"all frames f{idx[0]:04d} → f{idx[-1]:04d} — in pairs: O = original, R = reproduction (similarity of the masses)")))

    # ---- side-by-side sheets ----
    marks = sorted({s["start_frame"] + min(3, (s["end_frame"] - s["start_frame"]) // 2) for s in segs}
                   | {k["frame"] for k in (wo.load_data("keyframes", required=False) or {}).get("keyframes", [])}
                   | set(range(0, n_o, max(1, int(round(fps))))))
    marks = [m for m in marks if m < n_o]
    if len(marks) > 48:
        marks = marks[:: math.ceil(len(marks) / 48)]
    fo = wo.video().get_many(marks, width=470)
    fr_ = wr.video().get_many([int(need_idx[m]) for m in marks], width=470)
    tiles, labels, colors = [], [], []
    for m in marks:
        ro = fo.get(m)
        rr = fr_.get(int(need_idx[m]))
        if ro is None or rr is None:
            continue
        if rr.shape != ro.shape:
            rr = cv2.resize(rr, (ro.shape[1], ro.shape[0]))
        tiles += [ro, rr]
        labels += [f"ORIGINAL f{m:04d} · {m / fps:.2f}s", f"REPRO · masses {lay_v[m]:.2f} · shapes {edge_v[m]:.2f}"]
        colors += [(200, 200, 200), (214, 250, 33)]
    sheets = []
    for k in range(0, len(tiles), 16):
        sheet = make_sheet(tiles[k:k + 16], labels[k:k + 16], cols=4, label_colors=colors[k:k + 16],
                           title="comparison — each pair: ORIGINAL on the left, REPRODUCTION on the right, at the same instant")
        sheets.append(save_image(out_dir / f"side_by_side_{k // 16 + 1:02d}.png", sheet))
    res["sheets"] = [str(p) for p in sheets]

    # ---- side-by-side video, for the human eye ----
    if not args.no_video:
        from .common import ffmpeg

        dst = out_dir / "side_by_side.mp4"
        try:
            ffmpeg("-i", str(wo.video_path), "-i", str(wr.video_path), "-filter_complex",
                   f"[0:v]scale=960:-2,setsar=1[a];[1:v]scale=960:-2,fps={fps},setsar=1[b];[a][b]vstack=inputs=2[v]",
                   "-map", "[v]", "-map", "1:a?", "-c:v", "libx264", "-crf", "20", "-preset", "fast", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-shortest", str(dst))
            res["side_by_side_video"] = str(dst)
        except SystemExit:
            info("side-by-side video not produced (ffmpeg failed)")

    save_json(out_dir / "compare.json", res)
    md = [f"# Reproduction fidelity — {args.name}", "", f"Indicative overall score: **{res['global_score']} / 100**", "",
          "| Dimension | Score | Detail |", "|---|---|---|"]
    for name, sc, text in lines:
        md.append(f"| {name} | {'—' if sc is None else sc} | {text} |")
    md += ["", res["note"], "", "Per segment (masses / shapes / SSIM):", ""]
    for s in per_seg:
        md.append(f"- S{s['id']} f{s['start_frame']:04d}-f{s['end_frame']:04d}: {s['layout_corr']:.2f} / {s['edge_corr']:.2f} / {s['ssim']:.2f}")
    exl = [f"frame by frame ({ex['frames']} frames): masses ≥ 0.8 on {ex['layout_ge_0.8']}, ≥ 0.6 on {ex['layout_ge_0.6']}; shapes ≥ 0.8 on {ex['edge_ge_0.8']}, "
           f"≥ 0.6 on {ex['edge_ge_0.6']}; masses < 0.5: " + (", ".join(f"f{i}" for i in ex["frames_layout_below_0.5"][:20]) or "none")]
    if "motion_map" in ex:
        mm = ex["motion_map"]
        exl.append(f"motion frame by frame ({mm['moving_frames']} moving frames): same place at the same time, median correlation {mm['median_corr']:.2f}, "
                   f"≥ 0.6 on {mm['ge_0.6']}; < 0.3: " + (", ".join(f"f{i}" for i in mm["below_0.3"][:20]) or "none"))
    if "motion_per_second" in ex:
        exl.append("motion second by second (activity correlation): " + " ".join(f"{r['corr']:.2f}" for r in ex["motion_per_second"]))
    if "colored_share" in ex:
        cs = ex["colored_share"]
        gaps = sorted(cs["per_second"], key=lambda r: -abs(r["colored_original"] - r["colored_reproduction"]))[:3]
        exl.append(f"share of colored pixels: {cs['reproduction_mean']:.1f}% vs {cs['original_mean']:.1f}% on average, mean gap frame by frame {cs['mean_abs_gap']:.1f} point(s); "
                   "largest gaps: " + ", ".join(f"second {r['second']} ({r['colored_reproduction']:.1f} vs {r['colored_original']:.1f}%)" for r in gaps)
                   + f" · median background level: mean gap {ex.get('median_level_gap', 0):.1f} level(s)")
    if "audio_waveform" in ex:
        aw = ex["audio_waveform"]
        exl.append(f"sound, waveform against waveform: correlation {aw['corr']:.3f} (lag {aw['lag_ms']} ms) over {aw['seconds']} s")
    md += ["", "Exhaustive check (the whole duration, no sampling):", ""] + [f"- {l}" for l in exl]
    (out_dir / "COMPARE.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"reproduction fidelity ({args.name}) — indicative overall score: {res['global_score']} / 100")
    for name, sc, text in lines:
        print(f"  {name:<14} {'—' if sc is None else f'{sc:5.1f}'}  {text}")
    print("  per segment (masses/shapes): " + "  ".join(f"S{s['id']} {s['layout_corr']:.2f}/{s['edge_corr']:.2f}" for s in per_seg))
    print("  exhaustive check:")
    for l in exl:
        print(f"    {l}")
    print(f"→ {out_dir / 'compare.json'}\n→ {out_dir / 'COMPARE.md'}\n→ {worst_sheet}  (the least faithful frames)")
    if all_sheets:
        print(f"→ {len(all_sheets)} sheets of all the frames: {all_sheets[0]} …")
    for p_ in detail_sheets:
        print(f"→ {p_}  (full-resolution details: outlines, glows, small objects)")
    for p in sheets:
        print(f"→ {p}")
    if res.get("side_by_side_video"):
        print(f"→ {res['side_by_side_video']}  (original on top, reproduction below)")
    return 0
