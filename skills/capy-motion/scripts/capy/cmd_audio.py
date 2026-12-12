"""Audio commands of `capy`: full analysis of the soundtrack, microscope, and optional heavy tools."""
from __future__ import annotations

from pathlib import Path

from .common import Workdir, add_workdir, die, info, parse_time, tc


def register(sub):
    p = sub.add_parser("audio", help="full analysis of the soundtrack: levels, tempo, key, chords, events, sections → data/audio.json + viz/")
    add_workdir(p)
    p.add_argument("--zoom-len", type=float, default=7.0, help="target duration of each zoom in seconds (default 7, between 5 and 8)")
    p.add_argument("--max-zooms", type=int, default=12, help="maximum number of zoom images (default 12; beyond that, use `capy spectro`)")
    p.add_argument("--no-viz", action="store_true", help="writes only data/audio.json, without images")
    p.set_defaults(func=cmd_audio)

    p = sub.add_parser("transcribe", help="speech → text timestamped word by word, locally (Parakeet MLX, otherwise whisper.cpp) → data/speech.json")
    add_workdir(p)
    p.add_argument("--engine", choices=("auto", "parakeet", "whisper"), default="auto",
                   help="auto: Parakeet MLX on Apple Silicon, otherwise whisper.cpp (`whisper-cli` + ggml model)")
    p.add_argument("--language", default="auto", help="language forced on whisper (fr, en…); Parakeet recognizes it on its own")
    p.set_defaults(func=cmd_transcribe)

    p = sub.add_parser("tags", help="local semantic tagging (zero-shot CLAP): genre, mood, instruments, voice, and each event → data/audio_tags.json")
    add_workdir(p)
    p.add_argument("--model", default="laion/larger_clap_general", help="CLAP model from the Hugging Face hub (default: laion/larger_clap_general)")
    p.add_argument("--max-events", type=int, default=60, help="maximum number of tagged events, the most salient first (default 60)")
    p.set_defaults(func=cmd_tags)

    p = sub.add_parser("spectro", help="audio microscope: high-resolution spectrogram + waveform of a range → probes/")
    add_workdir(p)
    p.add_argument("--from", dest="t_from", default="0", help="start: `12.5`, `0:12.5` or `f300` (frame number); default 0")
    p.add_argument("--to", dest="t_to", default=None, help="end (same formats); default: end of the track")
    p.add_argument("--scale", choices=("log", "mel", "lin"), default="log", help="frequency scale (default: log)")
    p.add_argument("--fmin", type=float, default=30.0, help="lowest displayed frequency in Hz (default 30)")
    p.add_argument("--fmax", type=float, default=None, help="highest displayed frequency in Hz (default: half the sample rate)")
    p.add_argument("--nfft", type=int, default=None,
                   help="window size in samples: large = precise frequencies (8192 to read a bass), "
                        "small = precise time (512 to time a click). Default: depends on the range duration")
    p.add_argument("--hop", type=int, default=None, help="step between two windows, in samples (default: automatic)")
    p.add_argument("--db-range", type=float, default=80.0, help="displayed dynamic range in dB below the maximum (default 80)")
    p.add_argument("--channel", choices=("mono", "left", "right", "side"), default="mono",
                   help="analyzed channel: mono (L+R), left, right, or side (L−R: what is not in the center)")
    p.add_argument("--stem", default=None, help="analyzes a wav placed in audio/stems/ (e.g. drums, bass) or a wav path, instead of the mix")
    p.add_argument("--no-marks", action="store_true", help="does not annotate the known events, beats and cuts")
    p.add_argument("-o", "--out", default=None, help="image path (default: probes/spectro_<from>_<to>.png)")
    p.set_defaults(func=cmd_spectro)


def _load_optional(wd: Workdir, name: str):
    try:
        return wd.load_data(name, required=False)
    except Exception:
        return None


def _stem_path(wd: Workdir, stem: str) -> Path:
    cand = [wd.audio_dir / "stems" / f"{stem}.wav", wd.audio_dir / f"{stem}.wav", Path(stem)]
    for c in cand:
        if c.is_file():
            return c
    have = sorted(p.stem for p in (wd.audio_dir / "stems").glob("*.wav")) if (wd.audio_dir / "stems").is_dir() else []
    die(f"track \"{stem}\" not found in audio/stems/ " + (f"(available: {', '.join(have)})." if have else "(no separated stems: place wav files in audio/stems/, source separation is not provided by capy)."))


def cmd_spectro(args):
    import warnings

    import numpy as np

    warnings.filterwarnings("ignore")

    from . import audio_core as ac
    from . import audio_viz as av

    wd = Workdir(args.workdir)
    if args.stem:
        tr = ac.open_track(wd, _stem_path(wd, args.stem), label=f"track \"{args.stem}\"")
    else:
        tr = ac.open_track(wd)
    fps = wd.fps
    try:
        t0 = parse_time(args.t_from, fps)
        t1 = parse_time(args.t_to, fps) if args.t_to is not None else tr.duration
    except ValueError:
        die("unreadable time: use `12.5` (seconds), `0:12.5` or `f300` (frame number).")
    # frame numbers are on the video's axis: go back to the audio file's axis
    if str(args.t_from).lower().startswith("f"):
        t0 -= tr.offset
    if args.t_to is not None and str(args.t_to).lower().startswith("f"):
        t1 -= tr.offset
    t0, t1 = max(0.0, t0), min(tr.duration, t1)
    if t1 - t0 < 0.02:
        die(f"empty or too short range: {t0:.3f} → {t1:.3f} s (the track lasts {tr.duration:.3f} s).")

    analysis = None if args.no_marks else _load_optional(wd, "audio")
    shots = None if args.no_marks else _load_optional(wd, "shots")
    marks = av.collect_marks(analysis, shots, tr)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
    else:
        suffix = "".join(f"_{s}" for s in (args.stem, None if args.channel == "mono" else args.channel,
                                            None if args.scale == "log" else args.scale) if s)
        out = wd.probes_dir / f"spectro_{t0:.2f}_{t1:.2f}{suffix}.png"
    params = av.spectro_figure(tr, t0, t1, out, marks=marks, scale=args.scale, fmin=args.fmin, fmax=args.fmax,
                               n_fft=args.nfft, hop=args.hop, db_range=args.db_range, channel=args.channel,
                               show_marks=not args.no_marks)

    # numeric summary of the range: what the image shows, in numbers
    a, b = int(t0 * tr.sr), int(t1 * tr.sr)
    seg = tr.signal(args.channel)[a:b].astype(np.float64)
    rms = float(np.sqrt(np.mean(seg ** 2))) if seg.size else 0.0
    peak = float(np.max(np.abs(seg))) if seg.size else 0.0
    print(f"range    : {t0:.3f} → {t1:.3f} s · frames {tr.frame_of(t0)} → {tr.frame_of(max(t0, t1 - 1e-6))} · duration {t1 - t0:.3f} s · {tr.label}")
    print(f"level    : RMS {float(ac.adb(rms)):.1f} dBFS · peak {float(ac.adb(peak)):.1f} dBFS")
    peaks = ac.spectral_peaks(seg, tr.sr, fmin=args.fmin, fmax=args.fmax or tr.sr / 2)
    if peaks["bands"]:
        print("bands    : " + " · ".join(f"{ac.BANDS6_LABELS[k].split(' (')[0]} {100 * v:.0f}%" for k, v in peaks["bands"].items()))
        print(f"bright.  : centroid {ac.fmt_hz(peaks['centroid_hz'])}")
    if peaks["peaks"]:
        print("peaks    : " + " · ".join(f"{ac.fmt_hz(p['hz'])} ({p['note']}{p['cents']:+d}c) {p['db']:.0f} dB" for p in peaks["peaks"][:8]))
    if analysis and not args.no_marks:
        evs = [e for e in analysis.get("events") or [] if t0 <= e.get("t", -1) <= t1]
        if evs:
            print(f"known events in the range ({len(evs)}):")
            for e in evs[:24]:
                print(f"  {e['t']:7.3f} s · frame {e.get('frame')} · {e.get('kind')}")
            if len(evs) > 24:
                print(f"  … and {len(evs) - 24} more (see data/audio.json)")
    elif not args.no_marks:
        print("markers  : none (run `capy audio` to annotate beats and events)")
    if params.get("labels_hidden"):
        print(f"note     : {params['labels_hidden']} label(s) hidden for lack of room; narrow the range.")
    print(f"settings : window {params['n_fft']} samples ({params['freq_resolution_hz']:.1f} Hz) · hop {params['time_step_ms']:.2f} ms · {args.scale} scale")
    print(f"image    : {out}")
    return 0


def cmd_audio(args):
    import math
    import warnings

    warnings.filterwarnings("ignore")

    import numpy as np

    from . import audio_core as ac
    from . import audio_events as ae
    from . import audio_harmony as ah
    from . import audio_report as rp
    from . import audio_rhythm as ar
    from . import audio_sections as asec
    from . import audio_viz as av

    wd = Workdir(args.workdir)
    tr = ac.open_track(wd)
    meta_a = wd.meta.get("audio") or {}
    source = {"wav": wd.rel(tr.path), "sample_rate": tr.sr, "channels": tr.channels, "duration": round(tr.duration, 4),
              "source_codec": meta_a.get("codec"), "source_bitrate_kbps": meta_a.get("bitrate_kbps"),
              "video_fps": tr.fps, "video_frames": tr.n_frames, "video_duration": round(tr.n_frames / tr.fps, 4),
              "audio_offset_s": round(tr.offset, 4),
              "note": "times in seconds from the start of the wav; frame = floor((t + audio_offset_s) × fps). "
                      "Frame i covers [i / fps, (i + 1) / fps)."}
    gap = tr.duration + tr.offset - tr.n_frames / tr.fps
    if abs(gap) > 0.5:
        source["warning"] = (f"the audio track lasts {abs(gap):.2f} s {'longer' if gap > 0 else 'shorter'} than the video: "
                             + ("the end of the sound has no frame." if gap > 0 else "the last frames are silent."))
    info("audio: levels (EBU R128)…")
    loud = ac.loudness(tr.path)

    if tr.is_silent:
        # track present but silent: say so, without running analyses that would make no sense
        pf = ac.per_frame(tr)
        A = {"version": 1, "source": source, "loudness": loud, "spectral": {},
             "tempo": {"bpm": None, "confidence": 0.0, "beats": [], "downbeats": [], "bars": [], "candidates": [],
                       "verdict": "silent track: no pulse."},
             "key": {"tonic": None, "mode": None, "confidence": 0.0, "alternatives": []}, "chords": {"per_beat": [], "per_bar": []},
             "events": [{"id": "e01", "t": 0.0, "frame": 0, "t_end": round(tr.duration, 3), "duration": round(tr.duration, 3),
                         "kind": "silence", "role": "silence", "why": "the whole track is below −80 dBFS"}],
             "sections": [], "content": {"music": {"estimate": "absent", "confidence": 1.0, "evidence": ["silent track"]},
                                         "voice": {"estimate": "absent", "confidence": 1.0, "evidence": ["silent track"]},
                                         "sfx": {"estimate": "none"}, "silence": {"share": 1.0}},
             "synthesis_hints": {"note": "silent track: nothing to resynthesize."}, "per_frame": pf}
        out = wd.save_data("audio", A)
        print(f"soundtrack: {tr.duration:.2f} s · track present but SILENT (everything is below −80 dBFS): nothing to analyze.")
        print(f"files     : {out}")
        return 0

    info("audio: spectrum, per-frame descriptors…")
    spectral = ac.spectral_summary(tr)
    pf = ac.per_frame(tr)
    info("audio: attacks, tempo, bars…")
    measured = ae.measure_onsets(tr)
    for e in measured:
        e["voice"] = ae.voice_of(e)
    tempo = ar.estimate_tempo(tr)
    cc = ah.chroma_change_at(tr, tempo["beats"]) if tempo.get("beats") else None
    bars = ar.estimate_bars(tr, tempo, measured, cc)
    info("audio: key, chords, bass…")
    key = ah.estimate_key(tr)
    chords = ah.estimate_chords(tr, tempo, bars, key)
    bass = ah.bass_line(tr, tempo, bars)
    pattern = ae.annotate_onsets(tr, measured, tempo, bars)
    subdivision = ar.subdivision_profile(tr, tempo)
    info("audio: sections, events…")
    silent = ac.silences(tr, loud.get("integrated_lufs"))
    fade = ac.fades(tr)
    found = asec.find_sections(tr, tempo, bars)
    # sustained sounds: noise bumps (whoosh, burst) and risers. The same sound can be seen by both detectors:
    # the end of a riser looks like a whoosh that stops dead, the start of a whoosh looks like a short riser.
    noise = ae.noise_events(tr, measured)
    trends = ae.trend_events(tr, measured)

    def overlap(x, y):
        return max(0.0, min(x["t_end"], y["t_end"]) - max(x["t"], y["t"]))

    drop_n, drop_t = set(), set()
    for i, tv in enumerate(trends):
        for j, nv in enumerate(noise):
            ov = overlap(tv, nv)
            if ov <= 0:
                continue
            if (nv["kind"] != "noise-burst" and nv.get("fall_s", 1.0) <= 0.15 and ov >= 0.6 * nv["duration"]
                    and abs(nv["t_end"] - tv["t_end"]) <= 0.3):
                drop_n.add(j)  # bump that stops dead at the end of the riser: it is the end of the riser
            elif ov >= 0.3 * tv["duration"] or nv["t"] <= tv["t_end"] <= nv["t_end"]:
                drop_t.add(i)  # the "riser" is only the rising edge of the bump
    sustained = [nv for j, nv in enumerate(noise) if j not in drop_n] + [tv for i, tv in enumerate(trends) if i not in drop_t]
    sustained += ae.dip_events(tr, silent, fade)
    shots = _load_optional(wd, "shots")
    marks = av.collect_marks(None, shots, tr)
    events = ae.build_events(tr, measured, tempo, bars, sustained, silent, found["bounds"][1:-1], marks["cuts"],
                             marks["transitions"])
    sections = asec.describe_sections(tr, found, tempo, bars, chords, bass, measured, events, loud, fade)
    # two neighboring sections judged similar (same letter) count as one
    merged = [0.0] + [s_["t0"] for prev, s_ in zip(sections, sections[1:]) if s_["label"] != prev["label"]] + [tr.duration]
    if len(merged) != len(found["bounds"]):
        found["bounds"] = merged
        sections = asec.describe_sections(tr, found, tempo, bars, chords, bass, measured, events, loud, fade)
    extra = {"speech": _load_optional(wd, "speech"), "stems": _load_optional(wd, "stems"), "tags": _load_optional(wd, "audio_tags")}
    tempo_out = dict(tempo)
    for k in ("meter", "beats_per_bar", "bar_duration_s", "downbeats", "downbeat_frames", "downbeat_confidence", "bars",
              "downbeat_evidence", "downbeat_note"):
        if k in bars:
            tempo_out[k] = bars[k]
    if subdivision:
        tempo_out["subdivision"] = subdivision
    content = rp.estimate_content(tr, tempo_out, key, chords, bass, events, silent, measured, extra)
    hints = rp.synthesis_hints(tr, loud, spectral, tempo_out, key, chords, bass, pattern, subdivision, sections, events,
                               measured, fade)

    def r3(ev):
        out_ = {}
        for k, v in ev.items():
            if isinstance(v, float):
                out_[k] = round(v, 4 if k in ("t", "t_end", "t_peak") else 3)
            elif isinstance(v, dict):
                out_[k] = {kk: (round(vv, 3) if isinstance(vv, float) else vv) for kk, vv in v.items()}
            else:
                out_[k] = v
        return out_

    A = {
        "version": 1,
        "source": source,
        "loudness": loud,
        "spectral": spectral,
        "tempo": rp.public(tempo_out),
        "key": rp.public(key),
        "chords": rp.public(chords),
        "bass": rp.public(bass),
        "percussion": pattern,
        "events": [r3(e) for e in events],
        "sections": sections,
        "fades": fade,
        "content": content,
        "synthesis_hints": hints,
        "onsets": rp.onsets_table(tr, measured),
        "novelty": {"unit": found["unit"], "t": [round(x, 3) for x in found["novelty_t"]],
                    "value": [round(x, 3) for x in found["novelty"]],
                    "note": "novelty (0-1) at each unit boundary: the peaks are the section changes."},
        "per_frame": pf,
    }
    out = wd.save_data("audio", A)
    files = [wd.rel(out)]
    if not args.no_viz:
        info("audio: images…")
        env = ac.onset_envelopes(tr, "a")["all"]
        sc = float(np.percentile(env, 99.0)) or 1.0  # display only: the first hit does not crush the rest
        A_viz = dict(A)
        A_viz["_onset_curve"] = (tr.times("a"), np.clip(env / sc, 0, 1))
        head = []
        if tempo_out.get("bpm"):
            head.append(f"{tempo_out['bpm']:.1f} BPM {tempo_out.get('meter') or ''}".strip())
        if key.get("tonic"):
            head.append(key["name"])
        if loud.get("integrated_lufs") is not None:
            head.append(f"{loud['integrated_lufs']:.1f} LUFS")
        A_viz["_headline"] = " · ".join(head)
        marks = av.collect_marks(A, shots, tr)
        ov = wd.viz_dir / "audio_overview.png"
        av.overview_figure(tr, A_viz, marks, ov, 0.0, tr.duration, zoom=False,
                           title=f"soundtrack — overview ({tr.duration:.2f} s, {tr.n_frames} frames)")
        files.append(wd.rel(ov))
        for old in wd.viz_dir.glob("audio_zoom_*.png"):
            old.unlink()
        zl = min(8.0, max(5.0, args.zoom_len))
        n_z = max(1, int(math.ceil(tr.duration / zl)))
        win = tr.duration / n_z
        if win < 5.0 and n_z > 1:
            n_z = max(1, int(tr.duration // 5.0))
            win = tr.duration / n_z
        hidden = 0
        made = min(n_z, max(1, args.max_zooms))
        for i in range(made):
            a, b = i * win, min(tr.duration, (i + 1) * win)
            zp = wd.viz_dir / f"audio_zoom_{i + 1:02d}.png"
            hidden += av.overview_figure(tr, A_viz, marks, zp, a, b, zoom=True)
        files.append(f"viz/audio_zoom_01…{made:02d}.png ({win:.1f} s each)" if made > 1 else "viz/audio_zoom_01.png")
        if made < n_z:
            files.append(f"(zooms limited to {made} of {n_z}: `capy spectro --from … --to …` for the rest)")
    rp.print_summary(tr, A, files)
    return 0


# --------------------------------------------------------------------------
# Heavy tools (standalone scripts in scripts/heavy/)
# --------------------------------------------------------------------------


def _wav_or_die(wd: Workdir) -> Path:
    if not wd.meta.get("audio") or wd.audio_path is None:
        die("this video has no audio track (meta.json: audio = null): there is no sound to analyze.")
    if not wd.audio_path.is_file():
        die(f"audio file not found: {wd.audio_path} (rerun `capy ingest`).")
    return wd.audio_path


_STOPWORDS = {
    "fr": "le la les un une des de du et est que qui dans pour pas sur avec ce cette vous nous je il elle on au aux ne se plus mais ou où ça c'est d'un d'une".split(),
    "en": "the a an and is are of to in for that this with you we it on not be have has can your our how what when they but or from".split(),
    "es": "el la los las un una de y es que en por para con no se su al lo como más pero esta este".split(),
    "de": "der die das und ist nicht ein eine zu mit für auf den dem von sich es ich wir sie auch aber oder wie".split(),
    "it": "il lo la gli le un una di e è che in per con non si su come più ma questo questa".split(),
    "pt": "o a os as um uma de e é que em por para com não se seu sua como mais mas este esta".split(),
}


def _guess_language(words: list[str]) -> dict | None:
    """Likely language from the function words (no model); None if the text is too short to tell."""
    toks = [w.lower().strip(".,;:!?«»\"()") for w in words]
    toks = [t for t in toks if t]
    if len(toks) < 4:
        return None
    scores = {lang: sum(1 for t in toks if t in set(sw)) / len(toks) for lang, sw in _STOPWORDS.items()}
    best = max(scores, key=scores.get)
    ranked = sorted(scores.values(), reverse=True)
    if ranked[0] < 0.08:
        return None
    return {"code": best, "confidence": round(min(1.0, (ranked[0] - ranked[1]) / max(ranked[0], 1e-9) + 0.2), 2),
            "method": "function words (estimate without a model)"}


def _whisper_words(wav: Path, wd: Workdir, language: str) -> dict:
    import subprocess

    from . import audio_heavy as hv
    from .common import load_json

    cli, model = hv.whisper_cli(), hv.find_whisper_model()
    if not cli:
        die("`whisper-cli` (whisper.cpp) not found: `brew install whisper-cpp`, or use --engine parakeet on Apple Silicon.")
    if not model:
        die("no ggml model for whisper.cpp: give it with the VRE_WHISPER_MODEL variable or place a "
            f"ggml-*.bin file in {hv.MODELS_DIR} (e.g. ggml-large-v3-turbo-q5_0.bin, to download from "
            "https://huggingface.co/ggerganov/whisper.cpp).")
    info(f"transcribe: whisper.cpp with {model.name}…")
    prefix = wd.data_dir / "_whisper"
    proc = subprocess.run([cli, "-m", str(model), "-f", str(wav), "-l", language, "-oj", "-of", str(prefix), "-np", "-ml", "1",
                           "-sow"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out = Path(str(prefix) + ".json")
    if proc.returncode != 0 or not out.is_file():
        die(f"transcribe: whisper-cli failed (code {proc.returncode}).\n{(proc.stderr or '').strip()[-800:]}")
    j = load_json(out)
    out.unlink()
    words = []
    for seg in j.get("transcription") or []:
        txt = (seg.get("text") or "").strip()
        off = seg.get("offsets") or {}
        if not txt or txt.startswith("[") or txt.startswith("("):  # [MUSIC], (applause)…: not speech
            continue
        if not any(ch.isalnum() for ch in txt) and words:
            words[-1]["w"] += txt
            continue
        words.append({"w": txt, "t0": round(off.get("from", 0) / 1000.0, 3), "t1": round(off.get("to", 0) / 1000.0, 3), "conf": None})
    lang = (j.get("result") or {}).get("language")
    return {"engine": "whisper.cpp", "model": model.name, "text": " ".join(w["w"] for w in words), "words": words,
            "sentences": [], "_language": lang}


def _refine_words(wav: Path, words: list[dict]) -> bool:
    """Realigns the start and end of each word on the actual sound, when the voice is surrounded by silence.

    The model times words in 80 ms steps and makes each word last until the next one (the silence that follows is
    counted in it). If the level really drops between words (voice alone, clean voice-over), each word is trimmed
    to its audible part. On a voice mixed with music there is no silence: nothing is touched.
    Returns True if the realignment was done.
    """
    import numpy as np
    import soundfile as sf

    y, sr = sf.read(str(wav), dtype="float32", always_2d=True)
    m = y.mean(axis=1).astype(np.float64) ** 2
    win, hop = max(8, int(0.02 * sr)), max(1, int(0.005 * sr))
    if m.size <= win:
        return False
    c = np.concatenate([[0.0], np.cumsum(m)])
    idx = np.arange(0, m.size - win, hop)
    lv = 10.0 * np.log10((c[idx + win] - c[idx]) / win + 1e-12)
    t = (idx + win / 2) / sr
    inside = np.zeros(t.size, dtype=bool)
    for w in words:
        inside |= (t >= w["t0"]) & (t <= w["t1"])
    if inside.sum() < 10:
        return False
    thr = float(np.percentile(lv[inside], 90)) - 28.0
    quiet = lv < thr
    if quiet.mean() < 0.03:
        return False
    step = hop / sr
    for w in words:
        sel = np.flatnonzero((t >= w["t0"]) & (t <= w["t1"]))
        if sel.size < 4:
            continue
        q = quiet[sel]
        if q.all():
            continue
        # silence at the head of the word: the word starts when the sound starts
        lead = int(np.argmax(~q))
        if lead > 0:
            w["t0"] = round(float(t[sel[lead]]) - 0.01, 3)
        # silence of at least 0.12 s that goes (almost) to the end of the word: the word ends where that silence starts
        tail_ok = int(round(0.08 / step))
        k = q.size - 1
        while k >= 0 and not q[k] and (q.size - 1 - k) < tail_ok:
            k -= 1  # a few sounding frames are tolerated at the very end (start of the next word)
        end = k
        while k >= 0 and q[k]:
            k -= 1
        if end >= 0 and q[end] and (end - k) * step >= 0.12 and k >= lead:
            w["t1"] = round(float(t[sel[k]]) + 0.01, 3)
    return True


def cmd_transcribe(args):
    import platform
    import sys

    from . import audio_core as ac
    from . import audio_heavy as hv
    from .common import load_json

    wd = Workdir(args.workdir)
    wav = _wav_or_die(wd)
    fps, off = wd.fps, ac.audio_offset(wd.meta)
    n_frames = wd.n_frames
    apple = sys.platform == "darwin" and platform.machine() == "arm64"
    raw = None
    if args.engine in ("auto", "parakeet"):
        if not apple and args.engine == "parakeet":
            die("Parakeet MLX only runs on Apple Silicon: use --engine whisper.")
        if apple:
            tmp = wd.data_dir / "_speech_raw.json"
            try:
                hv.run_script("transcribe_parakeet.py", ["--wav", wav, "--out", tmp], "transcribe")
                raw = load_json(tmp)
            except SystemExit:
                if args.engine == "parakeet":
                    raise
                info("transcribe: Parakeet unavailable, falling back to whisper.cpp")
            finally:
                if tmp.exists():
                    tmp.unlink()
    if raw is None:
        raw = _whisper_words(wav, wd, args.language)

    def fr(t):
        return max(0, min(n_frames - 1, int((t + off) * fps + 1e-6)))

    base = [dict(w) for w in raw.get("words") or []]
    refined = _refine_words(wav, base) if base else False
    words = [{"w": w["w"], "t0": w["t0"], "t1": w["t1"], "f0": fr(w["t0"]), "f1": fr(w["t1"]), "conf": w.get("conf")}
             for w in base]
    n = len(words)
    confs = [w["conf"] for w in words if w["conf"] is not None]
    mean_conf = sum(confs) / len(confs) if confs else None
    out = {"speech_detected": False, "verdict": "", "engine": raw.get("engine"), "model": raw.get("model"),
           "language": None, "text": raw.get("text") or "", "words": words, "sentences": raw.get("sentences") or [],
           "rate": None, "pauses": []}
    if n == 0:
        out["verdict"] = ("no speech recognized: the soundtrack most likely contains no spoken voice "
                          "(or it is unintelligible, drowned in the music).")
        out["text"] = ""
    else:
        span = max(1e-6, words[-1]["t1"] - words[0]["t0"])
        pauses = []
        for a, b in zip(words, words[1:]):
            gap = b["t0"] - a["t1"]
            if gap >= 0.35:
                pauses.append({"t0": a["t1"], "t1": b["t0"], "duration": round(gap, 3), "f0": fr(a["t1"]), "f1": fr(b["t0"]),
                               "after": a["w"]})
        talk = max(1e-6, span - sum(p["duration"] for p in pauses))
        out["pauses"] = pauses
        out["rate"] = {"words": n, "span_s": round(span, 3), "first_word_s": words[0]["t0"], "last_word_end_s": words[-1]["t1"],
                       "words_per_min": round(60 * n / span, 1) if span >= 1 else None,
                       "words_per_min_without_pauses": round(60 * n / talk, 1) if talk >= 1 else None,
                       "mean_word_confidence": round(mean_conf, 3) if mean_conf is not None else None}
        lang = _guess_language([w["w"] for w in words])
        if raw.get("_language") and raw["_language"] != "auto":
            lang = {"code": raw["_language"], "confidence": None, "method": "whisper detection"}
        out["language"] = lang
        doubtful = n < 3 or (mean_conf is not None and mean_conf < 0.45) or (span >= 1 and n / span > 7)
        out["speech_detected"] = not doubtful
        if doubtful:
            why = ("fewer than 3 words" if n < 3 else "low mean confidence" if mean_conf is not None and mean_conf < 0.45
                   else "implausible speech rate")
            out["verdict"] = (f"{n} word(s) recognized but doubtful ({why}): possible false detection on music or "
                              "sound effects. Check against the picture (subtitles, mouth) before using it.")
        else:
            out["verdict"] = f"speech recognized: {n} words between {words[0]['t0']:.2f} s and {words[-1]['t1']:.2f} s."
    out["timing"] = ("realigned on the sound level: start and end of each word trimmed to the audible part (voice surrounded by "
                     "silence), precision on the order of 10 to 20 ms" if refined else
                     "model timestamps, in 80 ms steps (≈ 2 frames at 24 fps); the end of a word may include the silence "
                     "that follows it; no measurable silence between the words (voice over music, or no words)")
    out["note"] = ("t0 / t1 in seconds, f0 / f1 in video frame numbers. pauses = silences of at least 0.35 s between two words. "
                   "Parakeet does not give the language: it is estimated from the function words. Whisper can invent "
                   "text on music: prefer Parakeet, and be wary of a result of a few words.")
    path = wd.save_data("speech", out)
    print(f"engine    : {out['engine']} ({out['model']})")
    print(f"verdict   : {out['verdict']}")
    if n:
        lang = out["language"]
        r = out["rate"]
        print(f"language  : {lang['code'] if lang else 'undetermined'}" + (f" ({lang['method']})" if lang else ""))
        print(f"rate      : {r['words']} words over {r['span_s']:.1f} s"
              + (f" · {r['words_per_min']:.0f} words/min" if r["words_per_min"] else "")
              + (f" · {r['words_per_min_without_pauses']:.0f} excluding pauses" if r["words_per_min_without_pauses"] else "")
              + f" · {len(out['pauses'])} pause(s) ≥ 0.35 s")
        text = out["text"]
        print(f"text      : {text[:400]}" + ("…" if len(text) > 400 else ""))
        print("words     : " + "  ".join(f"{w['w']}@{w['t0']:.2f}(f{w['f0']})" for w in words[:14]) + (" …" if n > 14 else ""))
    print(f"file      : {wd.rel(path)}" + ("  (rerun `capy audio` to carry this verdict into content.voice)" if wd.data("audio").exists() else ""))
    return 0


def cmd_tags(args):
    from . import audio_heavy as hv
    from .common import load_json, save_json

    wd = Workdir(args.workdir)
    wav = _wav_or_die(wd)
    A = _load_optional(wd, "audio")
    if A is None:
        info("tags: data/audio.json missing; only the whole track will be tagged (run `capy audio` first to "
             "also tag each event and each section).")
    evs = [e for e in (A or {}).get("events") or [] if e.get("kind") not in ("silence", "break")]
    evs = sorted(sorted(evs, key=lambda e: -(e.get("salience") or 0))[: max(0, args.max_events)], key=lambda e: e["t"])
    req = {"events": [{"id": e.get("id"), "t": e["t"], "frame": e.get("frame"), "kind": e.get("kind"),
                       "duration": e.get("duration") or 0.0} for e in evs],
           "sections": [{"label": s.get("label"), "t0": s["t0"], "t1": s["t1"]} for s in (A or {}).get("sections") or []]}
    req_path = wd.data_dir / "_tags_request.json"
    save_json(req_path, req)
    out = wd.data("audio_tags")
    try:
        hv.run_script("tags_clap.py", ["--wav", wav, "--request", req_path, "--out", out, "--model", args.model], "tags")
    finally:
        if req_path.exists():
            req_path.unlink()
    T = load_json(out)

    def line(items, k=4):
        return " · ".join(f"{r['label']} {r['p']:.2f}" for r in items[:k])

    print(f"model       : {T['model']} (zero-shot; probabilities relative to each list)")
    print(f"genre       : {line(T['music']['genre'])}")
    print(f"mood        : {line(T['music']['mood'])}")
    print(f"instruments : {line(T['music']['instruments'], 6)}")
    print(f"voice       : {T['voice']['summary']}")
    for s in T.get("sections") or []:
        print(f"section {s['label']} {s['t0']:6.2f}–{s['t1']:6.2f} s : {s['genre'][0]['label']} · {s['mood'][0]['label']} · "
              + ", ".join(r["label"] for r in s["instruments"][:3]))
    if T.get("events"):
        print(f"events      : {len(T['events'])} tagged (what stands out compared with the whole track)")
        for e in T["events"]:
            d = ", ".join(f"{x['label']} ({x['delta']:+.2f})" for x in e["distinctive"][:2])
            print(f"   {e['t']:7.3f} s  frame {e.get('frame')!s:>4}  {(e.get('kind') or ''):<12} → {d}")
    print(f"file        : {wd.rel(out)}")
    return 0
