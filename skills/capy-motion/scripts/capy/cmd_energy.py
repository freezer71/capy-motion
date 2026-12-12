"""`capy energy`: the energy profile of a video, and its comparison to another video — even one on another subject.

`capy compare` says whether two videos look alike frame by frame. It is no use when the content changes (a
transposition for another product). Here we compare what makes the impression of rhythm: how much it moves, how many
things move inside the frame apart from the camera, at what rate, and whether the sound is as dense and present.

Two readings, to keep separate. The **cue sheet** (key moments frame by frame, sound attacks, calm ranges) is
given to whoever makes the video: it says what to do and when. The **comparison** (`--against`) is the review tool: by
sequence, second by second, and key moments found. A video tuned to the counter passes the means without
having the same profile over time; that is why the comparison is not entrusted to the agent that makes the video.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import energy_core as E
from .common import Workdir, add_workdir, die, info, save_json


def register(sub):
    p = sub.add_parser("energy", help="energy profile (activity, inner life of the frame, rate, density of sound) → data/energy.json; --against compares another video, even one on another subject")
    add_workdir(p)
    p.add_argument("--against", help="other video to compare to this one, sequence by sequence (the ranges are scaled to its duration)")
    p.add_argument("--force", action="store_true", help="redoes the measurement even if data/energy.json exists")
    p.set_defaults(func=cmd_energy)


def sequences_of(wd: Workdir):
    notes = wd.root / "notes" / "export.json"
    if notes.exists():
        try:
            seqs = [(q["from"], q["to"], f"{k}. {q.get('role') or 'sequence'}") for k, q in enumerate(json.loads(notes.read_text(encoding="utf-8")).get("sequences") or [], 1)
                    if q.get("from") is not None and q.get("to") is not None]
            if seqs:
                return seqs
        except Exception:
            pass
    shots = wd.load_data("shots", required=False) or {}
    return [(s["start_frame"], s["end_frame"], f"{s.get('id')}. segment") for s in shots.get("segments") or []] or None


def profile_of(wd: Workdir, force: bool = False):
    path = wd.root / "data" / "energy.json"
    seqs = sequences_of(wd)
    if path.exists() and not force:
        prof = json.loads(path.read_text(encoding="utf-8"))
        if prof.get("format") == E.FORMAT and [(s["from"], s["to"]) for s in prof["sequences"]] == [(a, b) for a, b, _ in (seqs or [])]:
            return prof
    info("measuring the energy (activity, inner life, sound)…")
    prof = E.profile(E.measure(wd.video_path), seqs)
    save_json(path, prof)
    return prof


def signals_of(wd: Workdir, force: bool = False):
    """Frame-by-frame signals of the analyzed video (activity, inner life, sound…), kept in data/energy_signals.json.

    The profile (`data/energy.json`) keeps only means and the cue sheet; the review needs the whole curves.
    """
    path = wd.root / "data" / "energy_signals.json"
    st = wd.video_path.stat()
    stamp = [E.FORMAT, st.st_size, int(st.st_mtime)]
    if path.exists() and not force:
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
            if d.get("stamp") == stamp:
                return d["signals"]
        except Exception:
            pass
    info("measuring the reference frame by frame…")
    m = E.measure(wd.video_path)
    clean = {k: ([None if isinstance(x, float) and x != x else x for x in v] if isinstance(v, list) else v) for k, v in m.items() if not k.startswith("_")}
    path.write_text(json.dumps({"stamp": stamp, "signals": clean}), encoding="utf-8")
    return clean


def cmd_energy(args):
    wd = Workdir(args.workdir)
    prof = profile_of(wd, args.force)
    if not args.against:
        print(f"energy profile — {prof['duration_s']} s")
        print("sequence".ljust(34) + "".join(lab[:17].rjust(19) for _, lab, _, _ in E.METRICS))
        for s in prof["sequences"] + [dict(prof["overall"], name="overall")]:
            print(str(s["name"])[:32].ljust(34) + "".join(("—" if s.get(k) is None else f"{s[k]:g}").rjust(19) for k, _, _, _ in E.METRICS))
        pt = prof.get("cue_sheet") or {}
        print(f"cue sheet: {len(pt.get('key_moments') or [])} visual key moments, {len(pt.get('sound_attacks') or [])} sound attacks, {len(pt.get('calm_ranges') or [])} calm ranges")
        print("key moments (frame × strength): " + " ".join(f"f{x['image']}×{x['strength']:g}" for x in pt.get("key_moments") or []))
        print(f"→ {wd.root / 'data' / 'energy.json'}")
        return 0
    other = Path(args.against).expanduser()
    if not other.is_file():
        die(f"video not found: {other}")
    info(f"measuring the energy of {other.name}…")
    m = E.measure(other)
    rows, alerts = E.compare(prof, m)
    tc = E.compare_time(prof, m)
    print(f"energy of {other.name} — measured / reference, by sequence")
    print(E.table(rows))
    print("\n" + ("gaps, from largest to smallest:\n" + "\n".join(f"  - {a}" for a in alerts) if alerts else "no energy gap beyond ± 50%"))
    print("\n" + E.time_report(tc))
    print("\nRead together: correct means with a low similarity or missed key moments point to a video tuned to the numbers, not to the reference. "
          "Motion and sound are judged by watching.")
    out = wd.sub("compare") / f"energy_{other.stem}.json"
    save_json(out, {"reference": str(wd.root), "video": str(other), "sequences": rows, "gaps": alerts, "over_time": tc})
    print(f"→ {out}")
    return 0
