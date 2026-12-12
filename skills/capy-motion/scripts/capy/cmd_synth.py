"""`capy cues` and `capy synth`: rebuild a soundtrack from the measurements alone, without the original sound.

`capy cues <folder>` converts `data/audio.json` into a readable, editable cue sheet (`audio_cues.json`): grid
of bars, tracks (drums, bass, pad), automation per section, one sound effect per measured event.
`capy synth <cue_sheet.json> -o <output.wav>` renders it with a numpy engine (48 kHz stereo WAV, brought to the target level).

Clean room: neither one opens `audio/audio.wav` or the source video. Schema, usage and limits:
`scripts/notes/synth.md`.
"""
from __future__ import annotations

import json
from pathlib import Path

from .common import Workdir, add_workdir, die, info


def register(sub):
    p = sub.add_parser("cues", help="first-draft resynthesis cue sheet (grid, tracks, automation, sound effects) from data/audio.json → audio_cues.json",
                       description="Converts the measurements of `capy audio` into an editable cue sheet. Every value comes from a measurement; "
                                   "the default values are listed in the \"assumed\" fields. Without a stable pulse, the cue sheet "
                                   "only holds the sound effects.")
    add_workdir(p)
    p.add_argument("-o", "--out", help="output file (default: <folder>/audio_cues.json)")
    p.add_argument("--force", action="store_true", help="overwrites an existing cue sheet (it may have been edited by hand)")
    p.add_argument("--seed", type=int, default=1, help="random seed written into the cue sheet (default: 1)")
    p.set_defaults(func=cmd_cues)

    p = sub.add_parser("synth", help="synthesizes a soundtrack from an audio_cues.json cue sheet, without the original sound → 48 kHz stereo WAV",
                       description="Renders a `capy cues` cue sheet (edited or not): synthetic drums, bass, pad and sound effects, "
                                   "automation, following of the measured energy, limiter, leveling to the target (LUFS measured by ffmpeg). "
                                   "The render is deterministic: same cue sheet, same file.")
    p.add_argument("score", metavar="cue_sheet.json", help="cue sheet produced by `capy cues`")
    p.add_argument("-o", "--out", help="output WAV (default: audio/resynth.wav next to the cue sheet)")
    p.add_argument("--no-follow", action="store_true", help="renders the cue sheet as is, without energy following (music.energy)")
    p.add_argument("--lufs", type=float, help="target level in LUFS (default: master.target_lufs of the cue sheet)")
    p.set_defaults(func=cmd_synth)


def cmd_cues(args):
    from .audio_synth import dump_score
    from .audio_synth_cues import build_cues

    wd = Workdir(args.workdir)
    src = wd.root / "data" / "audio.json"
    if not src.is_file():
        die(f"data/audio.json missing from {wd.root}: run `capy audio {args.workdir}` first.")
    try:
        audio = json.loads(src.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        die(f"unreadable data/audio.json (line {exc.lineno}): rerun `capy audio`.")
    if not isinstance(audio, dict):
        die("data/audio.json does not have the expected shape (JSON object): rerun `capy audio`.")
    out = Path(args.out).expanduser() if args.out else wd.root / "audio_cues.json"
    if out.exists() and not args.force:
        die(f"{out} already exists (maybe edited by hand): --force to overwrite it, or -o to write elsewhere.")
    try:
        score, remarks = build_cues(audio, seed=args.seed)
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        die(f"data/audio.json has an unexpected structure ({type(exc).__name__}: {exc}): rerun `capy audio` with the current version.")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(dump_score(score), encoding="utf-8")

    grid, music = score.get("grid"), score["music"]
    print(f"{out}")
    if grid:
        print(f"  grid: {grid['bpm']:g} BPM in {grid['meter']}, {len(grid['bars'])} bars of {grid['bar_s']:.3f} s, first downbeat at {grid['first_downbeat_s']:.3f} s"
              + (f" · {score['key'].get('name', score['key']['tonic'])}" if score.get("key") else ""))
    for tr in music["tracks"]:
        n = len(tr.get("patterns") or tr.get("notes") or tr.get("chords") or [])
        print(f"  track {tr['id']}: {n} {'patterns' if tr['type'] == 'drums' else 'notes' if tr['type'] == 'bass' else 'chords'}"
              + (f" · default: {', '.join(tr['assumed'])}" if tr.get("assumed") else ""))
    kinds: dict = {}
    for s in score["sfx"]:
        kinds[s["kind"]] = kinds.get(s["kind"], 0) + 1
    print(f"  automation: {len(music['automation'])} entries · sound effects: {len(score['sfx'])}"
          + (f" ({', '.join(f'{n} {k}' for k, n in sorted(kinds.items()))})" if kinds else ""))
    target = score["master"]["target_lufs"]
    print(f"  target: {f'{target} LUFS' if target is not None else 'no imposed level'}, peak ≤ {score['master']['true_peak_max_dbtp']} dBTP, {score['duration_s']:.2f} s")
    for r in remarks:
        print(f"  remark: {r}")
    print(f"→ render: capy synth {out} -o {out.parent / 'audio' / 'resynth.wav'}")
    return 0


def cmd_synth(args):
    from .audio_synth import load_score, master_to_file, render

    path = Path(args.score).expanduser()
    score = load_score(path)
    out = Path(args.out).expanduser() if args.out else path.resolve().parent / "audio" / "resynth.wav"
    if out.suffix.lower() != ".wav":
        die(f"the output must be a .wav file (got: {out.name}).")
    if out.name == "audio.wav" and out.parent.name == "audio":
        die("refusing to write over audio/audio.wav: it is the original sound extracted by `capy ingest`. Choose another name (e.g. audio/resynth.wav).")
    master = score.get("master") or {}
    try:
        y, sr, rep = render(score, follow=False if args.no_follow else None)
        target = args.lufs if args.lufs is not None else master.get("target_lufs")
        tp_max = master.get("true_peak_max_dbtp")
        res = master_to_file(y, sr, out, target, -1.0 if tp_max is None else float(tp_max))
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        die(f"invalid cue sheet ({type(exc).__name__}: {exc}). Check the last edit; schema: scripts/notes/synth.md.")

    print(f"{out}  ({y.shape[0] / sr:.2f} s, {sr} Hz, stereo)")
    for tid, what in rep["tracks"].items():
        print(f"  track {tid}: {what}")
    print(f"  sound effects: {rep['sfx']} · automation: {rep['automation']} entries · stereo width {rep['stereo_width']}")
    fol = rep.get("follow")
    if fol:
        print("  energy following: mean correction " + ", ".join(
            f"{label} {fol[k]['mean_abs_db']} dB ({fol[k]['at_limit']}/{fol['intervals']} at the limit)"
            for k, label in (("low", "low"), ("mid", "mid"), ("high", "high"))))
    elif args.no_follow:
        print("  energy following: disabled (--no-follow)")
    if res.get("integrated_lufs") is not None:
        print(f"  level: {res['integrated_lufs']} LUFS ({f'target {target}' if target is not None else 'no target'}), true peak {res['true_peak_dbtp']} dBTP, LRA {res.get('lra_lu')} LU "
              f"· gain {res['gain_db']:+.1f} dB, {res['limited_samples_pct']}% of samples limited, {res['passes']} pass(es)")
    if res.get("warning"):
        info(f"warning: {res['warning']}")
    return 0
