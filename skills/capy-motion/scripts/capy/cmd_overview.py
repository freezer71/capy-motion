"""`capy overview`: gathers all the measurements into a readable summary, OVERVIEW.md.

It is the first thing to read after `capy all`: it says what has been measured, where to look next, and what is
missing. It does not replace the frame-by-frame study: it guides it.
"""
from __future__ import annotations

from .common import Workdir, add_workdir, tc


def register(sub):
    p = sub.add_parser("overview", help="readable summary of all the measurements → OVERVIEW.md")
    add_workdir(p)
    p.set_defaults(func=cmd_overview)


def _get(d, *path, default=None):
    for k in path:
        if not isinstance(d, dict) or k not in d:
            return default
        d = d[k]
    return d


def cmd_overview(args):
    wd = Workdir(args.workdir)
    meta = wd.meta
    fps = wd.fps
    v, a, pl = meta["video"], meta.get("audio"), meta.get("platform") or {}
    shots = wd.load_data("shots", required=False)
    motion = wd.load_data("motion", required=False)
    color = wd.load_data("color", required=False)
    text = wd.load_data("text", required=False)
    audio = wd.load_data("audio", required=False)
    rhythm = wd.load_data("rhythm", required=False)
    speech = wd.load_data("speech", required=False)
    tags = wd.load_data("audio_tags", required=False)
    L = []
    w = L.append
    missing = []

    w(f"# Summary of the measurements — {wd.root.name}")
    w("")
    w("> Produced by `capy overview`. Everything below is **measured by the tools**; nothing is interpreted yet. "
      "Frame numbers (f0123) are the common reference across all files. Next step: the frame-by-frame study.")
    w("")
    w("## Technical sheet")
    w("")
    w(f"- Picture: {v['width']}×{v['height']} ({v['aspect']}), {v['fps']:g} fps, {v['n_frames']} frames, {v['duration']:.3f} s, {v['codec']} at {v.get('bitrate_kbps')} kb/s"
      + (" — variable frame rate in the original, analysis done on a constant-frame-rate copy" if _get(v, "timing", "vfr") else ""))
    w(f"- Sound: {a['codec']} {a['sample_rate']} Hz, {a['channels']} channels, {a.get('bitrate_kbps')} kb/s" if a else "- Sound: no track")
    if v.get("warning"):
        w(f"- Warning: {v['warning']}")
    if pl:
        w(f"- Source: {pl.get('uploader', '?')} ({pl.get('uploader_id', '')}), published on {pl.get('upload_date', '?')} — {pl.get('webpage_url', meta.get('source', ''))}")
        stats = " · ".join(f"{pl[k]} {lab}" for k, lab in (("view_count", "views"), ("like_count", "likes"), ("repost_count", "reposts"), ("comment_count", "comments")) if pl.get(k) is not None)
        if stats:
            w(f"- Audience at download time: {stats}")
        if pl.get("description"):
            w(f"- Post text: \"{pl['description'].strip()}\"")
    w("")

    # ---- structure ----
    w("## Editing structure")
    w("")
    if shots:
        st = shots["stats"]
        w(f"Type: **{st['kind']}**. {st['n_cuts']} hard cut(s), {st['n_transitions']} global transition(s), "
          f"{st['n_segments']} segments, held frame {100 * st['still_ratio']:.0f}% of the time.")
        w("")
        w("| Segment | Frames | Time | Duration | Entry → exit |")
        w("|---|---|---|---|---|")
        for s in shots["segments"]:
            w(f"| S{s['id']} | f{s['start_frame']:04d}–f{s['end_frame']:04d} | {tc(s['t0'])} → {tc(s['t1'])} | {s['duration']:.2f} s | {s['in']} → {s['out']} |")
        w("")
        if shots.get("transitions"):
            w("Global transitions: " + "; ".join(
                f"f{t['start_frame']:04d}–f{t['end_frame']:04d} (peak f{t['peak_frame']:04d}{', motion blur' if t.get('motion_blur') else ''}{', contains a cut' if t.get('contains_cut') else ''})"
                for t in shots["transitions"]) + ".")
        if shots.get("pops"):
            w("Elements that pop in all at once (not cuts): " + ", ".join(f"f{q['frame']:04d}" for q in shots["pops"]) + ".")
        if shots.get("fades"):
            w("Fades: " + ", ".join(f"{f['color']} f{f['start_frame']:04d}–f{f['end_frame']:04d}" for f in shots["fades"]) + ".")
        w("")
    else:
        missing.append("editing structure (`capy shots`)")

    # ---- camera ----
    w("## Camera moves")
    w("")
    if motion:
        w(f"{motion['shake']['verdict'].capitalize()}. {motion['cadence']['verdict'].capitalize()}. {motion['rotation']['verdict'].capitalize()}.")
        if motion.get("unreliable_ranges"):
            w("Unmeasurable ranges (blur, empty background): " + ", ".join(f"f{u['start_frame']:04d}–f{u['end_frame']:04d}" for u in motion["unreliable_ranges"]) + ".")
        w("")
        w("| Frames | Duration | Kind | Move | Measured curve |")
        w("|---|---|---|---|---|")
        for m in motion["moves"]:
            curve = "—"
            if m.get("easing"):
                e = m["easing"]
                curve = f"{e['best']} · cubic-bezier({', '.join(f'{x:g}' for x in e['bezier'])})"
            elif m.get("mean_zoom_pct_per_frame") is not None:
                curve = f"zoom {m['mean_zoom_pct_per_frame']:+.2f}%/frame, translation {m['mean_pan_px_per_frame']:.1f} px/frame"
            w(f"| f{m['start_frame']:04d}–f{m['end_frame']:04d} | {m['frames']} fr ({m['duration']:.2f} s) | {m['kind'].split(' (')[0]} | {m['description']} | {curve} |")
        w("")
        w("In a scene where a single element moves on an empty background, this \"camera move\" is actually the element's: check it on the frames.")
        w("")
    else:
        missing.append("motion (`capy motion`)")

    # ---- color ----
    w("## Color")
    w("")
    if color:
        g = color["global"]
        w(f"Look: **{g['look']}**. Background {g['background']['hex']} ({g['background']['name']}). "
          f"Grain: {color['grain']['verdict']}. Edges: {color['vignette']['verdict']}.")
        w("")
        w("- Palette: " + ", ".join(f"`{c['hex']}` {100 * c['share']:.0f}%" for c in g["palette"]))
        if g["accents"]:
            w("- Accents: " + ", ".join(f"`{c['hex']}` ({c['name']}, {100 * c['share_of_frame']:.1f}% of the frame)" for c in g["accents"]))
        w(f"- Light: median {g['stats']['luma_p50']:.0f}/255, blacks {g['stats']['luma_p01']:.0f}, whites {g['stats']['luma_p99']:.0f}")
        w("")
    else:
        missing.append("color (`capy color`)")

    # ---- text ----
    w("## On-screen text")
    w("")
    if text and text.get("tracks") is not None:
        tracks = sorted(text["tracks"], key=lambda t: t.get("first_frame", 0))
        w(f"{len(tracks)} texts tracked (engine: {_get(text, 'meta', 'engine', default='?')}). Sizes as cap height, in video pixels.")
        w("")
        w("| Text | Frames | Size | Color | Weight | Entry | Exit |")
        w("|---|---|---|---|---|---|---|")
        for t in tracks[:60]:
            ent, ext = t.get("enter") or {}, t.get("exit") or {}
            def anim(x):
                if not x:
                    return "—"
                d = x.get("duration_frames")
                return f"{x.get('type', '?')}" + (f" ({d} fr)" if d else "")
            w(f"| {str(t.get('text', ''))[:52]} | f{t.get('first_frame', 0):04d}–f{t.get('last_frame', 0):04d} | {t.get('cap_height_px', '?')} px | "
              f"`{t.get('color', '?')}` | {_get(t, 'weight', 'class', default='?')} | {anim(ent)} | {anim(ext)} |")
        w("")
        if text.get("styles"):
            w("Grouped type styles: " + "; ".join(
                f"{s.get('role', '?')} — {s.get('cap_height_px')} px, `{s.get('color')}`, {s.get('case')}, {_get(s, 'weight', 'class', default='?')} (e.g. \"{(s.get('examples') or [''])[0]}\")"
                for s in text["styles"][:10]) + ".")
            w("")
        ign = _get(text, "ignored", "counts")
        if ign:
            w("Discarded readings: " + ", ".join(f"{k}: {n}" for k, n in ign.items()) + ". An expected text missing here can be found with `capy ocr --t … --crop …`.")
            w("")
        w("Entry and exit types are automatic measurements: confirm them on the frame strips (`frames/text/`). "
          "The font is not identified here: `capy font`.")
        w("")
    else:
        missing.append("text (`capy text`)")

    # ---- sound ----
    w("## Soundtrack")
    w("")
    if audio:
        lo, tp, key = audio.get("loudness", {}), audio.get("tempo", {}), audio.get("key", {})
        w(f"- Level: {lo.get('integrated_lufs')} LUFS integrated, loudness range {lo.get('lra_lu')} LU, peak {lo.get('true_peak_dbtp')} dBTP")
        if tp.get("bpm"):
            w(f"- Tempo: {tp.get('verdict') or str(tp.get('bpm')) + ' BPM'}; bar {tp.get('meter', '?')} of {tp.get('bar_duration_s', 0):.3f} s = {tp.get('bar_duration_s', 0) * fps:.2f} frames")
        if key.get("tonic"):
            conf = key.get("confidence") or 0
            w(f"- Key: {key['tonic']} {'minor' if key.get('mode') == 'minor' else 'major'} (confidence {conf}"
              + (": unreliable, no clear tonal center" if conf < 0.4 else "") + ")")
        hints = audio.get("synthesis_hints") or {}
        if _get(hints, "harmony", "progression"):
            w(f"- Estimated harmony: {hints['harmony']['progression']} ({hints['harmony'].get('roman', '')})")
        if _get(hints, "drums", "pattern"):
            pat = hints["drums"]["pattern"]
            w("- Drum pattern (16 sixteenth notes per bar): " + " · ".join(f"{k} `{p}`" for k, p in pat.items()))
        if _get(hints, "bass", "main_notes"):
            w("- Bass: " + ", ".join(f"{n['note']} ({100 * n['share']:.0f}%)" for n in hints["bass"]["main_notes"][:4])
              + f"; register {_get(hints, 'bass', 'register', 'median', 'note', default='?')}")
        c = audio.get("content") or {}
        if c:
            w("- Estimated content: " + "; ".join(f"{name}: {_get(c, k, 'estimate', default='?')}" for k, name in (("music", "music"), ("voice", "voice"), ("sfx", "sound effects"))))
        if tags:
            top = _get(tags, "music", "top") or _get(tags, "track", "top") or []
            if top:
                w("- Tags (local model): " + ", ".join(f"{x.get('label')} ({x.get('score')})" for x in top[:8]))
        if speech:
            txt = (speech.get("text") or "").strip()
            lang = speech.get("language")
            lang = lang.get("code", "?") if isinstance(lang, dict) else (lang or "?")
            rate = speech.get("rate") or {}
            wpm = rate.get("words_per_min") if isinstance(rate, dict) else speech.get("wpm")
            w(f"- Transcribed voice (language: {lang}, {len(speech.get('words') or [])} words, {wpm if wpm is not None else '?'} words/min; timestamped words in `data/speech.json`): "
              f"\"{txt[:600]}{'…' if len(txt) > 600 else ''}\"" if txt else "- Voice: no speech recognized")
        w("")
        if audio.get("sections"):
            w("| Section | Frames | Time | Level | Chord | Events |")
            w("|---|---|---|---|---|---|")
            for s in audio["sections"]:
                w(f"| {s.get('index')} | f{s.get('frame0', 0):04d}–f{s.get('frame1', 0):04d} | {tc(s.get('t0', 0))} → {tc(s.get('t1', 0))} | {s.get('loudness_lufs', '?')} LUFS | {s.get('chord', '')} | {s.get('events', '')} |")
            w("")
        ev = [e for e in audio.get("events", []) if e.get("kind") != "silence"]
        if ev:
            w("Sound events detected (the tool describes the signal; it does not \"recognize\" a sound effect):")
            w("")
            w("| Frame | Time | Kind | Duration | What the classification rests on |")
            w("|---|---|---|---|---|")
            for e in ev[:60]:
                w(f"| f{e.get('frame', 0):04d} | {tc(e.get('t', 0))} | {e.get('kind')} | {e.get('duration', 0):.2f} s | {str(e.get('why', ''))[:110]} |")
            w("")
    elif a:
        missing.append("sound (`capy audio`)")
    else:
        w("No audio track.")
        w("")

    # ---- rhythm ----
    w("## Rhythm: the picture against the music")
    w("")
    if rhythm:
        sy = rhythm.get("sync", {})
        if sy.get("bpm"):
            w(f"One bar = {sy['bar_frames']:.2f} frames, one beat = {sy['beat_frames']:.2f} frames. "
              f"Visual events detected automatically: {100 * sy['on_downbeat_share']:.0f}% on a downbeat (chance {100 * sy['on_downbeat_chance']:.0f}%), "
              f"{100 * sy['on_beat_share']:.0f}% on a beat (chance {100 * sy['on_beat_chance']:.0f}%). Automatic verdict: **{sy['verdict']}**.")
            w("")
            w("This verdict only sees global events (cuts, transitions, bursts of activity). The events that carry the meaning "
              "(a click, a counter, a word that appears) are spotted by eye, then checked with `capy rhythm --events \"80:click,113:video revealed\"`.")
            w("")
            w("| Bar | First frame | Time | Chord | Sound | On screen |")
            w("|---|---|---|---|---|---|")
            for b in rhythm.get("bars", []):
                what = "; ".join(f"{e['label'][:60]} (f{e['frame']:04d})" for e in b["events"][:3]) or "—"
                snd = ", ".join(sorted({x["kind"] for x in b["audio_events"]})) or "—"
                w(f"| {'pickup' if b['pickup'] else b['bar']} | f{b['start_frame']:04d} | {tc(b['t0'])} | {b.get('chord') or ''} | {snd} | {what} |")
            w("")
        else:
            w(sy.get("verdict", "No rhythmic grid."))
            w("")
        if rhythm.get("checked_events"):
            cs = rhythm.get("checked_summary") or {}
            w(f"Events checked by hand: {cs.get('on_downbeat', '?')}/{cs.get('n', '?')} on a downbeat, {cs.get('on_beat', '?')}/{cs.get('n', '?')} on a beat.")
            w("")
    else:
        missing.append("rhythm (`capy rhythm`)")

    # ---- where to look ----
    w("## Where to look next")
    w("")
    for rel, what in (("frames/sheets/overview_01.png", "overview sheets (2 frames per second)"),
                      ("frames/sheets/keyframes_01.png", "keyframes: held state of each segment"),
                      ("viz/timeline.png", "master timeline: picture, camera, sound, texts on the same axis"),
                      ("viz/motion.png", "camera curves"), ("viz/palette.png", "palettes per segment"),
                      ("viz/audio_overview.png", "soundtrack: waveform, spectrogram, beats, events"),
                      ("viz/text_timeline.png", "text timeline")):
        if (wd.root / rel).exists():
            w(f"- `{rel}` — {what}")
    w("")
    if missing:
        w("## Missing measurements")
        w("")
        for m in missing:
            w(f"- {m}")
        w("")
    path = wd.root / "OVERVIEW.md"
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"{path}  ({len(L)} lines)" + (f" · missing: {', '.join(missing)}" if missing else ""))
    return 0
