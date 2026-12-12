"""`capy rhythm`: rhythm; what the picture does relative to the music, bar by bar.

Crosses the visual events (cuts, transitions, pops, starts and peaks of camera motion, texts)
with the beat grid, the downbeats and the sound events. Answers: "is it cut to
the music?", "what falls on the key moments?", "how does the energy evolve?".
"""
from __future__ import annotations

import math

from .common import Workdir, add_workdir, info, tc


def register(sub):
    p = sub.add_parser("rhythm", help="picture/sound sync, bar-by-bar breakdown, energy curve → data/rhythm.json + viz/timeline.png")
    add_workdir(p)
    p.add_argument("--tol", type=float, default=2.0, help="tolerance in frames to say that an event falls \"on\" a beat (default 2)")
    p.add_argument("--events", help="your own events to check against the grid: comma-separated frames, with an optional name "
                                    "(e.g. \"15:CASHBACK enters,80:click,113:video revealed\"). Used to check what you spotted by eye.")
    p.set_defaults(func=cmd_rhythm)


def _visual_events(shots, motion, text, fps):
    ev = []
    for c in (shots or {}).get("cuts", []):
        ev.append({"frame": c["frame"], "type": "cut", "label": "hard cut", "weight": 3})
    for t in (shots or {}).get("transitions", []):
        ev.append({"frame": t["peak_frame"], "type": "transition", "label": f"transition ({t['frames']} fr{', blur' if t.get('motion_blur') else ''})", "weight": 3})
    for q in (shots or {}).get("pops", []):
        ev.append({"frame": q["frame"], "type": "pop", "label": "element that pops in", "weight": 2})
    for f in (shots or {}).get("flashes", []):
        ev.append({"frame": f["start_frame"], "type": "flash", "label": f"flash {f['to']}", "weight": 2})
    for m in (motion or {}).get("moves", []):
        kind = m["kind"].split(" ")[0]
        if kind == "drift":
            continue
        if kind == "impulse":
            ev.append({"frame": m["start_frame"], "type": "camera-start", "label": f"camera start: {m['description']}", "weight": 2})
            if m.get("peak_frame") is not None:
                ev.append({"frame": m["peak_frame"], "type": "camera-peak", "label": f"camera speed peak: {m['description']}", "weight": 1})
        elif kind == "landing":
            ev.append({"frame": m["start_frame"], "type": "camera-landing", "label": f"landing at speed: {m['description']}", "weight": 2})
        elif kind == "takeoff":
            ev.append({"frame": m["end_frame"], "type": "camera-takeoff", "label": f"takeoff into the transition: {m['description']}", "weight": 2})
    for t in (text or {}).get("tracks", []):
        if (t.get("last_frame", 0) - t.get("first_frame", 0)) < 4:
            continue
        if (t.get("cap_height_pct") or 0) < 1.2 and (t.get("cap_height_px") or 0) < 14:
            continue
        ev.append({"frame": t["first_frame"], "type": "text", "label": f"text \"{str(t.get('text', ''))}\"", "weight": 2 if (t.get("cap_height_pct") or 0) >= 3 else 1})
    # activity bursts: the picture suddenly starts changing more (click, element that starts, wipe, flash…).
    # It is the visual equivalent of a sound attack, and it is what is usually synced to the music.
    import numpy as np

    diff = np.array((shots or {}).get("signals", {}).get("diff", []), dtype=float)
    if len(diff) > 12:
        base = np.array([np.median(diff[max(0, i - 6):i]) if i else 0.0 for i in range(len(diff))])
        novelty = np.clip(diff - base, 0, None)
        thr = max(1.0, 4.0 * float(np.median(novelty[novelty > 0])) if (novelty > 0).any() else 1.0)
        taken = [e["frame"] for e in ev if e["type"] in ("cut", "transition", "pop", "flash")]
        last = -99
        for i in range(1, len(diff) - 1):
            if novelty[i] >= thr and novelty[i] >= novelty[i - 1] and novelty[i] > novelty[i + 1] * 0.6 and i - last >= 5:
                # the burst is timed at its start (first frame above the background level), not at its peak
                j = i
                while j - 1 > 0 and novelty[j - 1] > 0.35 * novelty[i]:
                    j -= 1
                if all(abs(j - f) > 2 for f in taken) and j - last >= 5:
                    ev.append({"frame": int(j), "type": "burst", "label": f"activity burst (×{diff[i] / (base[i] + 0.3):.0f})", "weight": 2})
                    last = j
    ev.sort(key=lambda e: e["frame"])
    for e in ev:
        e["t"] = e["frame"] / fps
    return ev


def cmd_rhythm(args):
    import numpy as np

    wd = Workdir(args.workdir)
    fps, n = wd.fps, wd.n_frames
    shots = wd.load_data("shots", hint="shots")
    motion = wd.load_data("motion", required=False)
    text = wd.load_data("text", required=False)
    audio = wd.load_data("audio", required=False)
    events = _visual_events(shots, motion, text, fps)
    out = {"fps": fps, "n_frames": n, "tolerance_frames": args.tol, "visual_events": events}

    tempo = (audio or {}).get("tempo") or {}
    beats = [b * fps for b in tempo.get("beats") or []]
    downs = [b * fps for b in tempo.get("downbeats") or []]
    has_grid = bool(beats) and tempo.get("bpm") and tempo.get("stable", True) is not False
    a_events = [e for e in (audio or {}).get("events", []) if e.get("kind") not in ("silence",)]
    a_frames = np.array([e.get("frame", round(e.get("t", 0) * fps)) for e in a_events], dtype=float) if a_events else np.array([])

    def nearest(arr, f):
        if not len(arr):
            return None, None
        arr = np.asarray(arr, dtype=float)
        j = int(np.argmin(np.abs(arr - f)))
        return j, float(f - arr[j])

    for e in events:
        if has_grid:
            j, off = nearest(beats, e["frame"])
            e["beat_offset_frames"] = round(off, 2)
            e["on_beat"] = abs(off) <= args.tol
            j, off = nearest(downs, e["frame"])
            if j is not None:
                e["downbeat_offset_frames"] = round(off, 2)
                e["on_downbeat"] = abs(off) <= args.tol
                e["bar"] = j + 1 if off >= -args.tol else j
        if len(a_frames):
            j, off = nearest(a_frames, e["frame"])
            e["audio_event_offset_frames"] = round(off, 2)
            if abs(off) <= 2:
                e["audio_event"] = a_events[j].get("kind")

    lines = []
    if has_grid:
        beat_f = float(np.median(np.diff(beats))) if len(beats) > 1 else fps * 60 / tempo["bpm"]
        bar_f = float(np.median(np.diff(downs))) if len(downs) > 1 else beat_f * 4
        strong = [e for e in events if e["weight"] >= 2]
        pool = strong or events
        on_beat = sum(1 for e in pool if e.get("on_beat"))
        on_down = sum(1 for e in pool if e.get("on_downbeat"))
        chance_beat = min(1.0, (2 * args.tol + 1) / beat_f)
        chance_down = min(1.0, (2 * args.tol + 1) / bar_f)
        share_beat = on_beat / len(pool) if pool else 0.0
        share_down = on_down / len(pool) if pool else 0.0

        def z(share, chance, k):
            return (share - chance) / math.sqrt(max(1e-9, chance * (1 - chance) / max(1, k)))

        zb, zd = z(share_beat, chance_beat, len(pool)), z(share_down, chance_down, len(pool))
        if zd >= 3 and share_down >= 0.25:
            verdict = "cut to the bar: the major visual events fall on the downbeats"
        elif zb >= 3:
            verdict = "cut to the beat: the visual events follow the pulse"
        elif zb >= 1.5 or zd >= 1.5:
            verdict = "partial sync to the music"
        else:
            verdict = "no clear sync of the picture to the pulse"
        out["sync"] = {"bpm": tempo["bpm"], "beat_frames": beat_f, "bar_frames": bar_f, "events_counted": len(pool),
                       "on_beat_share": share_beat, "on_beat_chance": chance_beat, "on_beat_z": zb,
                       "on_downbeat_share": share_down, "on_downbeat_chance": chance_down, "on_downbeat_z": zd, "verdict": verdict}
        # bar-by-bar breakdown
        diff = np.array(shots["signals"]["diff"])
        rms = np.array([v if v is not None else np.nan for v in (audio.get("per_frame", {}).get("rms_db") or [])], dtype=float)
        zoom = np.abs(np.log(np.array(motion["per_frame"]["scale"]))) if motion else None
        edges = [0.0] + list(downs) + [float(n)]
        if downs and downs[0] <= args.tol:
            edges = list(downs) + [float(n)]
        bars = []
        sections = (audio or {}).get("sections", [])
        for bi in range(len(edges) - 1):
            a, b = edges[bi], edges[bi + 1]
            ia, ib = int(round(a)), max(int(round(a)) + 1, int(round(b)))
            inside = [e for e in events if a - args.tol <= e["frame"] < b - args.tol]
            sec = next((s for s in sections if s.get("frame0", -1) <= ia + 1 <= s.get("frame1", -1)), None)
            num = bi if (edges[0] == 0.0 and downs and downs[0] > args.tol) else bi + 1
            bars.append({
                "bar": num, "pickup": num == 0, "start_frame": ia, "end_frame": min(n, ib) - 1, "t0": a / fps, "frames": round(b - a, 2),
                "visual_activity": float(np.nanmean(diff[ia:ib])) if ib > ia else 0.0,
                "camera_zoom_pct_per_frame": float(100 * np.nanmean(zoom[ia:ib])) if zoom is not None and ib > ia else None,
                "audio_level_db": float(np.nanmean(rms[ia:ib])) if len(rms) >= ib and ib > ia else None,
                "audio_section": sec.get("index") if sec else None, "chord": (sec or {}).get("chord"),
                "events": [{"frame": e["frame"], "type": e["type"], "label": e["label"], "offset_from_downbeat": round(e["frame"] - a, 1)} for e in inside],
                "audio_events": [{"frame": int(f), "kind": a_events[k].get("kind")} for k, f in enumerate(a_frames) if a - 0.5 <= f < b - 0.5],
            })
        out["bars"] = bars
        lines.append(f"tempo {tempo['bpm']:.1f} BPM · one beat = {beat_f:.2f} frames · one bar = {bar_f:.2f} frames ({bar_f / fps:.3f} s) · {len(downs)} bars")
        lines.append(f"major visual events: {len(pool)} · on a beat (±{args.tol:g} fr): {100 * share_beat:.0f}% (chance {100 * chance_beat:.0f}%) · "
                     f"on a downbeat: {100 * share_down:.0f}% (chance {100 * chance_down:.0f}%)")
        lines.append(f"verdict: {verdict}")
    else:
        out["sync"] = {"verdict": "no stable pulse measured (or no sound): sync assessed on the sound events only"}
        lines.append(out["sync"]["verdict"])

    if len(a_frames):
        strong = [e for e in events if e["weight"] >= 2]
        hit = [e for e in strong if abs(e.get("audio_event_offset_frames", 99)) <= 2]
        out["hit_points"] = {"visual_events": len(strong), "with_audio_event_within_2_frames": len(hit),
                             "share": len(hit) / len(strong) if strong else 0.0,
                             "list": [{"frame": e["frame"], "visual": e["label"], "audio": e.get("audio_event"), "offset": e.get("audio_event_offset_frames")} for e in hit]}
        lines.append(f"sync points: {len(hit)}/{len(strong)} major visual events have a sound event within ±2 frames")

    # editing / animation pace
    segs = shots["segments"]
    d = np.array([s["duration"] for s in segs])
    out["pace"] = {"segments": len(segs), "segment_mean_s": float(d.mean()), "segment_median_s": float(np.median(d)),
                   "events_per_second": len(events) / (n / fps), "still_ratio": shots["stats"]["still_ratio"],
                   "segment_durations_s": [round(float(x), 3) for x in d]}
    lines.append(f"pace: {len(events) / (n / fps):.1f} visual events per second · mean segment {d.mean():.2f} s · held frame {100 * shots['stats']['still_ratio']:.0f}% of the time")

    # events spotted by eye by the agent, checked against the grid
    manual_lines = []
    if args.events:
        mine = []
        for item in args.events.split(","):
            item = item.strip()
            if not item:
                continue
            fr, _, name = item.partition(":")
            try:
                fr = int(fr.strip().lstrip("f"))
            except ValueError:
                continue
            row = {"frame": fr, "label": name.strip() or f"f{fr}"}
            if has_grid:
                j, off = nearest(beats, fr)
                row["beat_offset_frames"] = round(off, 2)
                j, off = nearest(downs, fr)
                row["downbeat_offset_frames"] = round(off, 2)
                row["bar"] = j + 1
                beat_in_bar = (fr - downs[j]) / beat_f if off >= -args.tol else None
                row["position"] = ("downbeat" if abs(off) <= args.tol else
                                   f"beat {int(round(beat_in_bar)) % 4 + 1}" if beat_in_bar is not None and abs(row["beat_offset_frames"]) <= args.tol else
                                   "on a beat" if abs(row["beat_offset_frames"]) <= args.tol else "between two beats")
            if len(a_frames):
                j, off = nearest(a_frames, fr)
                row["audio_event_offset_frames"] = round(off, 2)
                row["audio_event"] = a_events[j].get("kind") if abs(off) <= 2 else None
            mine.append(row)
        out["checked_events"] = mine
        if has_grid and mine:
            k_down = sum(1 for r in mine if abs(r["downbeat_offset_frames"]) <= args.tol)
            k_beat = sum(1 for r in mine if abs(r["beat_offset_frames"]) <= args.tol)
            out["checked_summary"] = {"n": len(mine), "on_downbeat": k_down, "on_beat": k_beat, "downbeat_chance": chance_down, "beat_chance": chance_beat}
            manual_lines.append(f"your {len(mine)} events: {k_down} on a downbeat (chance: {chance_down * len(mine):.1f}) · "
                                f"{k_beat} on a beat (chance: {chance_beat * len(mine):.1f}) · tolerance ±{args.tol:g} frame(s)")
        for r in mine:
            extra = f"  sound: {r['audio_event']} ({r['audio_event_offset_frames']:+.1f} fr)" if r.get("audio_event") else ""
            if has_grid:
                manual_lines.append(f"  f{r['frame']:04d}  {r['label'][:34]:<34}  bar {r['bar']:>2} · downbeat {r['downbeat_offset_frames']:+5.1f} fr · beat {r['beat_offset_frames']:+5.1f} fr → {r['position']}{extra}")
            else:
                manual_lines.append(f"  f{r['frame']:04d}  {r['label'][:34]:<34}{extra}")

    wd.save_data("rhythm", out)
    path = _plot_timeline(wd, shots, motion, text, audio, events, beats, downs, fps, n)
    for ln in lines:
        print(ln)
    if out.get("bars"):
        print("\nbar by bar (what happens in the picture; offset in frames from the downbeat):")
        for b in out["bars"]:
            what = " ; ".join(f"{e['label']} (f{e['frame']}, {e['offset_from_downbeat']:+.1f})" for e in b["events"][:4]) or "—"
            more = f" … +{len(b['events']) - 4}" if len(b["events"]) > 4 else ""
            snd = ",".join(sorted({a["kind"] for a in b["audio_events"]})) or "—"
            name = "pickup" if b["pickup"] else f"{b['bar']:>2}"
            lvl = f"{b['audio_level_db']:.0f} dB" if b["audio_level_db"] is not None else "—"
            print(f"  {name:>6}  f{b['start_frame']:04d}  {tc(b['t0'])}  {b.get('chord') or '':<5} sound {lvl:>7} [{snd}]  picture: {what}{more}")
    if manual_lines:
        print("\nyour events checked against the musical grid:")
        for ln in manual_lines:
            print(ln)
    print(f"\n→ {wd.rel(wd.data('rhythm'))} · {wd.rel(path)}")
    return 0


def _plot_timeline(wd, shots, motion, text, audio, events, beats, downs, fps, n):
    """Master timeline: everything on the same time axis."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    from .common import rgb_of_hex

    color = wd.load_data("color", required=False)
    tracks = [t for t in (text or {}).get("tracks", []) if (t.get("last_frame", 0) - t.get("first_frame", 0)) >= 4 and ((t.get("cap_height_pct") or 0) >= 1.2 or (t.get("cap_height_px") or 0) >= 14)]
    tracks = tracks[:26]
    heights = [0.5, 1.2, 1.2, 1.2, max(1.0, 0.2 * len(tracks)), 1.4]
    fig, axes = plt.subplots(len(heights), 1, figsize=(19, 2.2 + sum(heights) * 1.25), sharex=True, facecolor="#111",
                             gridspec_kw={"height_ratios": heights, "hspace": 0.32})
    x = np.arange(n)

    def style(ax, title):
        ax.set_facecolor("#111")
        ax.set_title(title, color="#ddd", fontsize=10, loc="left", pad=3)
        ax.tick_params(colors="#aaa", labelsize=8)
        for sp in ax.spines.values():
            sp.set_color("#444")
        for bfr in beats:
            ax.axvline(bfr, color="#ffffff", lw=0.3, alpha=0.16)
        for k, dfr in enumerate(downs):
            ax.axvline(dfr, color="#d6fa21", lw=0.8, alpha=0.5)
        for c in shots.get("cuts", []):
            ax.axvline(c["frame"], color="#ff4040", lw=1.2)
        ax.set_xlim(0, n)

    ax = axes[0]
    style(ax, "mean color of each frame · red lines = cuts · green lines = downbeats · thin white lines = beats")
    if color:
        bar = np.array([rgb_of_hex(h) for h in color["per_frame_mean_color"]], dtype=np.uint8)[None, :, :]
        ax.imshow(np.clip(bar.astype(float) * 2.2, 0, 255).astype(np.uint8), aspect="auto", extent=(0, len(color["per_frame_mean_color"]), 0, 1))
    for s in shots["segments"]:
        ax.text(s["start_frame"] + 2, 0.5, f"S{s['id']}", color="#fff", fontsize=8, va="center")
    for k, dfr in enumerate(downs):
        ax.text(dfr + 1, 1.05, str(k + 1), color="#d6fa21", fontsize=7, va="bottom")
    ax.set_yticks([])

    ax = axes[1]
    style(ax, "picture activity (mean change between frames) · white bands = transitions")
    ax.plot(x[: len(shots["signals"]["diff"])], shots["signals"]["diff"], color="#ffffff", lw=1.0)
    for t in shots.get("transitions", []):
        ax.axvspan(t["start_frame"], t["end_frame"], color="#ffffff", alpha=0.15)

    ax = axes[2]
    style(ax, "camera: zoom (% per frame, green) and translation (px per frame, blue)")
    if motion:
        pf = motion["per_frame"]
        ax.plot(x[: len(pf["scale"])], 100 * np.log(np.array(pf["scale"])), color="#d6fa21", lw=1.1)
        ax2 = ax.twinx()
        ax2.plot(x[: len(pf["dx"])], np.hypot(pf["dx"], pf["dy"]), color="#7fd4ff", lw=0.9, alpha=0.9)
        ax2.tick_params(colors="#7fd4ff", labelsize=7)
        for sp in ax2.spines.values():
            sp.set_color("#444")

    ax = axes[3]
    style(ax, "sound: level (dB, white) · attacks (orange) · triangles = detected sound events")
    if audio and audio.get("per_frame"):
        pfa = audio["per_frame"]
        rms = np.array([v if v is not None else np.nan for v in pfa.get("rms_db", [])], dtype=float)
        ax.plot(x[: len(rms)], rms, color="#ffffff", lw=1.0)
        if pfa.get("onset_strength"):
            on = np.array([v if v is not None else 0 for v in pfa["onset_strength"]], dtype=float)
            ax3 = ax.twinx()
            ax3.fill_between(x[: len(on)], on, color="#ffa64d", alpha=0.45, lw=0)
            ax3.set_yticks([])
            for sp in ax3.spines.values():
                sp.set_color("#444")
        lo = np.nanmin(rms) if len(rms) and not np.all(np.isnan(rms)) else -60
        for e in audio.get("events", []):
            if e.get("kind") == "silence":
                continue
            fr = e.get("frame", round(e.get("t", 0) * fps))
            ax.plot([fr], [lo], marker="^", color="#ff6fb5", ms=6)
            ax.text(fr, lo, " " + str(e.get("kind", ""))[:10], color="#ff9fd0", fontsize=6, rotation=60, va="bottom")

    ax = axes[4]
    style(ax, "on-screen texts (one line per text)")
    for k, t in enumerate(tracks):
        ax.barh(k, t["last_frame"] - t["first_frame"] + 1, left=t["first_frame"], height=0.7, color=t.get("color") or "#cccccc", edgecolor="#555", lw=0.5)
        ax.text(t["last_frame"] + 3, k, str(t.get("text", ""))[:38], color="#ddd", fontsize=7, va="center")
    ax.set_ylim(len(tracks) - 0.3, -0.7)
    ax.set_yticks([])

    ax = axes[5]
    style(ax, "visual events (height = importance): cut (red), transition (white), pop (orange), activity burst (pink), camera (green), text (blue)")
    palette = {"cut": "#ff4040", "transition": "#ffffff", "pop": "#ffa64d", "text": "#7fd4ff", "flash": "#ffff66", "burst": "#ff6fb5"}
    for e in events:
        ax.vlines(e["frame"], 0, e["weight"], color=palette.get(e["type"], "#d6fa21"), lw=1.6)
    ax.set_ylim(0, 3.4)
    ax.set_yticks([])
    ax.set_xlabel("frame", color="#aaa", fontsize=9)
    sec = axes[0].secondary_xaxis("top", functions=(lambda f: f / fps, lambda s: s * fps))
    sec.tick_params(colors="#aaa", labelsize=8)
    sec.set_xlabel("seconds", color="#aaa", fontsize=9)
    path = wd.viz_dir / "timeline.png"
    fig.savefig(path, dpi=100, facecolor="#111", bbox_inches="tight")
    plt.close(fig)
    return path
