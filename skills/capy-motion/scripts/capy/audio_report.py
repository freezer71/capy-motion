"""Summary of the audio analysis: attack table, estimated content, resynthesis hints, printed summary."""
from __future__ import annotations

import math

from .audio_core import BANDS6_LABELS, Track, fmt_hz

KIND_LABELS = {
    "click/tick": "click/tick", "impact": "impact", "whoosh": "whoosh", "riser": "riser", "tonal/chime": "tonal",
    "sub-drop": "sub drop", "silence": "silence", "break": "dip", "noise-burst": "noise burst",
}


def public(obj):
    """Copy without the internal keys (prefixed with "_")."""
    if isinstance(obj, dict):
        return {k: public(v) for k, v in obj.items() if not str(k).startswith("_")}
    if isinstance(obj, (list, tuple)):
        return [public(v) for v in obj]
    return obj


def onsets_table(tr: Track, measured: list[dict]) -> dict:
    """All detected attacks, as parallel arrays (one column per measurement)."""
    cols = {
        "t": [round(e["t"], 4) for e in measured],
        "frame": [e["frame"] for e in measured],
        "strength": [round(e["strength"], 3) for e in measured],
        "rise_db": [round(e["rise_db"], 1) for e in measured],
        "voice": [e["voice"] for e in measured],
        "role": [e.get("role", "isolated") for e in measured],
        "bar": [(e["pos"] or {}).get("bar") if e.get("pos") else None for e in measured],
        "beat": [(e["pos"] or {}).get("beat") if e.get("pos") else None for e in measured],
        "dev_ms": [(e["pos"] or {}).get("dev_ms") if e.get("pos") else None for e in measured],
        "centroid_hz": [round(e["centroid_hz"]) for e in measured],
        "low": [round(e["bands"]["low"], 2) for e in measured],
        "mid": [round(e["bands"]["mid"], 2) for e in measured],
        "high": [round(e["bands"]["high"], 2) for e in measured],
        "decay_ms": [round(1000 * (e.get("decay_s") or 0.0)) for e in measured],
        "pan": [round(e.get("pan", 0.0), 2) for e in measured],
    }
    return {
        "note": "all detected attacks (including the hits of the rhythmic pattern), in parallel columns. "
                "strength: strength 0-1+ (normalized spectral flux); rise_db: level jump above the background; voice: "
                "family from the spectrum (kick = low, snare/clap = broadband mid, hat = short high, other); "
                "role: pattern (recurring pattern on the grid), isolated (outside the pattern), structural (opens a passage); "
                "bar / beat / dev_ms: musical position and gap to the sixteenth note (null without a reliable grid); "
                "low / mid / high: share of the added energy per band; pan: −1 left … +1 right.",
        "count": len(measured),
        **cols,
    }


# --------------------------------------------------------------------------
# Content: music / voice / sound effects / silences
# --------------------------------------------------------------------------


def estimate_content(tr: Track, tempo: dict, key: dict, chords: dict, bass: dict, events: list[dict], silent: list[dict],
                     measured: list[dict], extra: dict) -> dict:
    """Estimated presence of music, voice, sound effects and silences, with the clues and their limits.

    `extra`: results of the heavy tools already run (`speech`, `stems`, `tags`), which decide better than the core.
    """
    out: dict = {}
    # --- music
    ev = []
    score = 0.0
    if tempo.get("bpm"):
        c = tempo.get("confidence") or 0.0
        score += 0.45 * min(1.0, 0.4 + c)
        ev.append(f"regular pulse at {tempo['bpm']:.1f} BPM (confidence {c:.2f})")
    else:
        ev.append("no regular pulse")
    hr = key.get("harmonic_energy_ratio") or 0.0
    kc = key.get("confidence") or 0.0
    if key.get("tonic"):
        score += 0.35 * min(1.0, kc + 0.2)
        ev.append(f"tonal center {key.get('name')} (confidence {kc:.2f})")
    if hr >= 0.15:
        score += 0.1
        ev.append(f"{100 * hr:.0f}% of the energy in sustained sounds (notes, pads)")
    if (bass.get("voiced_share") or 0) >= 0.5 and bass.get("register"):
        score += 0.1
        ev.append("stable tonal bass")
    score = min(1.0, score)
    out["music"] = {"estimate": "present" if score >= 0.6 else "likely" if score >= 0.4 else "uncertain" if score >= 0.2 else "absent or not tonal",
                    "confidence": round(score, 2), "evidence": ev}
    # --- voice
    voice: dict = {"estimate": "undetermined", "confidence": 0.0, "evidence": []}
    speech, stems, tags = extra.get("speech"), extra.get("stems"), extra.get("tags")
    if speech is not None:
        n = len(speech.get("words") or [])
        if speech.get("speech_detected"):
            voice.update({"estimate": "present", "confidence": 0.9,
                          "evidence": [f"`capy transcribe` recognized {n} word(s): \"{(speech.get('text') or '')[:80]}\""]})
        else:
            voice.update({"estimate": "absent", "confidence": 0.8,
                          "evidence": ["`capy transcribe` recognized no speech (data/speech.json)"]})
    if stems is not None:
        rel = ((stems.get("stems") or {}).get("vocals") or {}).get("level_vs_mix_db")
        if rel is not None:
            voice["evidence"].append(f"\"vocals\" stem of the source separation at {rel:+.1f} dB from the mix"
                                     + (": nearly empty" if rel <= -25 else ""))
            if speech is None:
                voice.update({"estimate": "unlikely" if rel <= -25 else "possible", "confidence": 0.5 if rel <= -25 else 0.3})
    if tags is not None:
        sp = (tags.get("voice") or {})
        if sp.get("summary"):
            voice["evidence"].append(f"CLAP tagging: {sp['summary']}")
    if not voice["evidence"]:
        voice["evidence"] = ["the core of the analysis has no reliable voice detector in a mix: run "
                             "`capy transcribe` (speech recognition) or `capy tags` (CLAP tagging) to decide."]
    out["voice"] = voice
    # --- sound effects
    iso = [e for e in events if e.get("role") == "isolated"]
    sus = [e for e in events if e.get("role") == "sustained" and e["kind"] != "break"]
    counts: dict = {}
    for e in iso + sus:
        counts[e["kind"]] = counts.get(e["kind"], 0) + 1
    has_music = score >= 0.4
    n_pat = sum(1 for m in measured if m.get("role") == "pattern")
    note = ("in rhythmic music, an \"isolated\" attack can be a sound effect placed in the edit OR a variation "
            "in the playing (fill, bass note, flourish): the sound alone cannot decide. Cross-check with "
            "the picture (`near_visual`) and with `capy tags`.") if has_music else \
           "without rhythmic music, each event is most likely a sound effect or an ambient sound."
    out["sfx"] = {"estimate": ("likely" if (len(iso) + len(sus)) >= 3 else "few or none") + (" (to be confirmed)" if has_music else ""),
                  "isolated_onsets": len(iso), "sustained_noises": len(sus), "pattern_onsets": n_pat, "by_kind": counts,
                  "note": note}
    # --- silences
    total = sum(s["duration"] for s in silent)
    out["silence"] = {"share": round(total / max(tr.duration, 1e-6), 3), "total_s": round(total, 3), "count": len(silent),
                      "spans": [{"t0": round(s["t0"], 3), "t1": round(s["t1"], 3), "frame0": tr.frame_of(s["t0"]),
                                 "frame1": tr.frame_of(max(s["t0"], s["t1"] - 1e-4))} for s in silent[:40]]}
    return out


# --------------------------------------------------------------------------
# Resynthesis hints
# --------------------------------------------------------------------------


def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2])


def synthesis_hints(tr: Track, loud: dict, spectral: dict, tempo: dict, key: dict, chords: dict, bass: dict,
                    pattern: dict | None, subdivision: dict | None, sections: list[dict], events: list[dict],
                    measured: list[dict], fade: dict) -> dict:
    """What is needed to remake a similar soundtrack. Only measured values; nothing invented."""
    h: dict = {"note": "values measured on the mix, to be taken as resynthesis targets. What could not be "
                       "measured is absent rather than guessed."}
    if tempo.get("bpm"):
        t = {"bpm": tempo["bpm"], "meter": tempo.get("meter"), "bar_duration_s": tempo.get("bar_duration_s"),
             "first_downbeat_s": (tempo.get("downbeats") or [None])[0],
             "first_downbeat_frame": (tempo.get("downbeat_frames") or [None])[0], "constant": bool(tempo.get("stable"))}
        if tempo.get("bpm_rounded"):
            t["nominal_bpm"] = tempo["bpm_rounded"]
        if subdivision:
            t["feel"] = subdivision.get("feel")
            t["finest_subdivision"] = subdivision.get("finest_regular_subdivision")
            t["onsets_per_beat"] = subdivision.get("onsets_per_beat")
        alt = [c for c in (tempo.get("candidates") or []) if c.get("relation") in ("half", "double")]
        if alt:
            t["also_readable_as"] = [f"{c['bpm']:g} BPM ({c['relation']})" for c in alt]
        h["tempo"] = t
    else:
        h["tempo"] = {"bpm": None, "note": "no pulse: place the sounds at the absolute times of `events`."}
    if key.get("tonic"):
        h["key"] = {"name": key.get("name"), "tonic": key["tonic"], "mode": key["mode"], "scale_notes": key.get("scale_notes"),
                    "confidence": key.get("confidence"), "a4_hz": key.get("a4_hz")}
    if chords.get("per_bar"):
        h["harmony"] = {"progression": chords.get("progression"), "roman": chords.get("progression_roman"),
                        "per_bar": [f"{c['bar']}:{c['chord']}" if c.get("bar") is not None else c["chord"] for c in chords["per_bar"]],
                        "confidence": chords.get("mean_confidence")}
        if chords.get("warning"):
            h["harmony"]["warning"] = chords["warning"]
    if bass.get("register"):
        h["bass"] = {"register": bass["register"], "main_notes": bass.get("pitch_classes"),
                     "per_bar": [f"{b['bar']}:{b['note']}" for b in bass.get("per_bar") or [] if b.get("level", 0) >= 0.3]}
    if pattern:
        d = {"steps_per_bar": pattern["steps_per_bar"], "step_s": pattern["step_s"], "pattern": pattern["text"],
             "legend": pattern["legend"]}
        # typical envelope of each voice of the pattern
        for voice in pattern["text"]:
            ms = [m for m in measured if m.get("role") == "pattern" and m["voice"] == voice]
            if len(ms) >= 3:
                d.setdefault("voices", {})[voice] = {
                    "count": len(ms), "centroid_hz": round(_median([m["centroid_hz"] for m in ms])),
                    "decay_ms": round(1000 * _median([m.get("decay_s") or 0.0 for m in ms])),
                    "attack_ms": round(_median([m.get("attack_ms") for m in ms]) or 0),
                    "rise_db": round(_median([m["rise_db"] for m in ms]), 1),
                    "bands": {b: round(_median([m["bands"][b] for m in ms]), 2) for b in ("low", "mid", "high")}}
        h["drums"] = d
    sb = spectral.get("bands") or {}
    if sb:
        low = (sb.get("sub", {}).get("share") or 0) + (sb.get("bass", {}).get("share") or 0)
        cen = spectral.get("centroid_hz") or 0
        character = ("dark, carried by the low end" if low >= 0.75 else "balanced" if low >= 0.4 else "bright, little low end")
        h["timbre"] = {"band_shares": {k: v.get("share") for k, v in sb.items()}, "centroid_hz": cen, "character": character,
                       "third_octave_db_rel": spectral.get("third_octave_db_rel")}
        if spectral.get("upper_cutoff_hz"):
            h["timbre"]["upper_cutoff_hz"] = spectral["upper_cutoff_hz"]
    dyn = spectral.get("dynamics") or {}
    h["mix"] = {"integrated_lufs": loud.get("integrated_lufs"), "true_peak_dbtp": loud.get("true_peak_dbtp"),
                "lra_lu": loud.get("lra_lu"), "crest_factor_db": dyn.get("crest_factor_db"),
                "stereo_width": (spectral.get("stereo") or {}).get("width"),
                "stereo_verdict": (spectral.get("stereo") or {}).get("verdict")}
    if (loud.get("true_peak_dbtp") or -99) >= -0.1:
        h["mix"]["note"] = "true peak right at 0 dBTP: heavily limited master (limiter or clipping)."
    if fade:
        h["envelope"] = {k: {"t0": round(v["t0"], 3), "t1": round(v["t1"], 3), "duration": round(v["duration"], 3)}
                         for k, v in fade.items()}
    h["structure"] = [{"label": s["label"], "t0": s["t0"], "t1": s["t1"], "bars": s.get("bars"), "energy": s["energy"],
                       "bass_note": s.get("bass_note"), "chord": s.get("chord")} for s in sections]
    # typical envelopes of the sound effects, by type
    by: dict = {}
    for e in events:
        if e["kind"] in ("silence", "break"):
            continue
        by.setdefault(e["kind"], []).append(e)
    fx = {}
    for kind, es in by.items():
        item = {"count": len(es), "times_s": [round(e["t"], 3) for e in es][:24],
                "duration_ms": round(1000 * (_median([e.get("duration") for e in es]) or 0)),
                "centroid_hz": round(_median([e.get("centroid_hz") for e in es]) or 0)}
        att = _median([e.get("attack_ms") for e in es])
        if att is not None:
            item["attack_ms"] = round(att)
        bands = [e.get("bands") for e in es if e.get("bands")]
        if bands:
            item["bands"] = {b: round(_median([x[b] for x in bands]), 2) for b in ("low", "mid", "high")}
        sw = [e for e in es if e.get("centroid_start_hz")]
        if sw:
            item["sweep_hz"] = [round(_median([e["centroid_start_hz"] for e in sw])), round(_median([e["centroid_end_hz"] for e in sw]))]
            item["rise_ms"] = round(1000 * (_median([e.get("rise_s") for e in sw]) or 0))
        fx[kind] = item
    if fx:
        h["sfx_envelopes"] = fx
    return h


# --------------------------------------------------------------------------
# Printed summary (what the agent reads)
# --------------------------------------------------------------------------


def print_summary(tr: Track, A: dict, files: list[str], max_events: int = 28):
    lo, sp, tp, key = A["loudness"], A["spectral"], A["tempo"], A["key"]
    src = A["source"]
    print(f"soundtrack: {tr.duration:.2f} s · {tr.sr} Hz · {tr.channels} channel(s) · {tr.n_frames} frames at {tr.fps:g} fps"
          + (f" · audio/video offset {1000 * tr.offset:+.0f} ms" if abs(tr.offset) > 1e-4 else ""))
    if src.get("warning"):
        print(f"warning: {src['warning']}")
    i, tpk = lo.get("integrated_lufs"), lo.get("true_peak_dbtp")
    dyn = sp.get("dynamics") or {}
    line = f"level     : {i:.1f} LUFS integrated" if i is not None else "level     : below the measurement threshold (silence)"
    if lo.get("lra_lu") is not None:
        line += f" · LRA {lo['lra_lu']:.1f} LU"
    if tpk is not None:
        line += f" · true peak {tpk:+.1f} dBTP" + (" (master limited right at the ceiling)" if tpk >= -0.1 else "")
    if dyn.get("crest_factor_db") is not None:
        line += f" · crest factor {dyn['crest_factor_db']:.1f} dB"
    print(line)
    bands = sp.get("bands") or {}
    if bands:
        st = sp.get("stereo") or {}
        print("spectrum  : " + " · ".join(f"{BANDS6_LABELS[k].split(' (')[0]} {100 * v['share']:.0f}%" for k, v in bands.items())
              + f" · centroid {fmt_hz(sp.get('centroid_hz'))}"
              + (f" · cut at {fmt_hz(sp['upper_cutoff_hz'])} (codec)" if sp.get("upper_cutoff_note") else ""))
        if st.get("verdict"):
            print(f"stereo    : {st['verdict']}" + (f" (width {st['width']:.2f}, L/R correlation {st['correlation']:.2f})" if "width" in st else ""))
    if tp.get("bpm"):
        unc = tp.get("bpm_uncertainty")
        line = f"tempo     : {tp['bpm']:.2f} BPM" + (f" ± {unc:.2f}" if unc else "") + f" (confidence {tp['confidence']:.2f})"
        if tp.get("meter"):
            line += f" · {tp['meter']} · bar of {tp['bar_duration_s']:.3f} s"
        if tp.get("downbeats"):
            line += (f" · first downbeat at {tp['downbeats'][0]:.3f} s (frame {tp['downbeat_frames'][0]}, "
                     f"confidence {tp.get('downbeat_confidence', 0):.2f})")
        print(line)
        alt = [f"{c['bpm']:g} ({c['relation']})" for c in tp.get("candidates") or [] if c.get("relation") not in ("chosen", "other")][:3]
        print(f"            {tp.get('verdict', '')}" + (f" · other readings: {', '.join(alt)}" if alt else ""))
    else:
        print(f"tempo     : {tp.get('verdict', 'no measurable pulse')}")
    if key.get("tonic"):
        line = f"key       : {key['name']} (confidence {key['confidence']:.2f})"
        alt = (key.get("alternatives") or [])[:2]
        if alt:
            line += " · otherwise " + ", ".join(a["name"] for a in alt)
        print(line)
        ch = A.get("chords") or {}
        if ch.get("progression"):
            print(f"chords    : {ch['progression']} (mean confidence {ch.get('mean_confidence', 0):.2f})"
                  + (", unreliable" if ch.get("warning") else ""))
    else:
        print(f"key       : {key.get('note', 'undetermined')}")
    bs = A.get("bass") or {}
    if bs.get("pitch_classes"):
        reg = bs.get("register") or {}
        print("bass      : " + ", ".join(f"{p['note']} {100 * p['share']:.0f}%" for p in bs["pitch_classes"][:3])
              + (f" · register {reg['low']['note']}–{reg['high']['note']} ({reg['low']['hz']:.0f}–{reg['high']['hz']:.0f} Hz)" if reg.get("low") else ""))
    pat = A.get("percussion")
    if pat:
        first = True
        for voice, text in pat["text"].items():
            beats = " ".join(text[i:i + 4] for i in range(0, len(text), 4))
            print(f"{'pattern   :' if first else '           '} {voice:<10} {beats}")
            first = False
        print(f"            (one column per sixteenth note, {pat['bars_used']} bars; X ≥ 70%, x 40-70%)")
    secs = A.get("sections") or []
    if secs:
        print(f"sections  : {len(secs)}")
        for s in secs:
            print(f"   {s['label']}  {s['t0']:6.2f} → {s['t1']:6.2f} s  frames {s['frame0']:>4} → {s['frame1']:<4}  {s['summary']}")
    evs = A.get("events") or []
    counts: dict = {}
    for e in evs:
        counts[e["kind"]] = counts.get(e["kind"], 0) + 1
    on = A.get("onsets") or {}
    print(f"events    : {len(evs)} salient (" + ", ".join(f"{n} {KIND_LABELS.get(k, k)}" for k, n in sorted(counts.items(), key=lambda kv: -kv[1]))
          + f") · {on.get('count', 0)} attacks in total, of which {sum(1 for r in on.get('role') or [] if r == 'pattern')} in the rhythmic pattern")
    shown = sorted(sorted(evs, key=lambda e: -(e.get("salience") or 0))[:max_events], key=lambda e: e["t"])
    for e in shown:
        extra = []
        if e.get("duration") and e["duration"] >= 0.12:
            extra.append(f"lasts {e['duration']:.2f} s")
        if e.get("strength_db") is not None:
            extra.append(f"+{e['strength_db']:.0f} dB")
        if e.get("centroid_hz"):
            extra.append(fmt_hz(e["centroid_hz"]))
        if e.get("pitch"):
            extra.append(e["pitch"]["note"])
        pos = e.get("position")
        if pos:
            extra.append(f"bar {pos['bar']} beat {pos['beat']:g}" + ("" if e.get("on_grid", True) else " off grid"))
        if e.get("near_visual"):
            nv = e["near_visual"]
            extra.append(f"{'cut' if nv['type'] == 'cut' else 'transition'} frame {nv['frame']} ({nv['delta_frames']:+.0f} fr.)")
        print(f"   {e['t']:7.3f} s  frame {e['frame']:>4}  {KIND_LABELS.get(e['kind'], e['kind']):<16} {' · '.join(extra)}")
    if len(evs) > len(shown):
        print(f"   … {len(evs) - len(shown)} more in data/audio.json")
    c = A.get("content") or {}
    if c:
        print(f"content   : music {c['music']['estimate']} ({c['music']['confidence']:.2f}) · voice {c['voice']['estimate']}"
              f" · sound effects {c['sfx']['estimate']} · silence {100 * c['silence']['share']:.0f}%")
        if c["voice"]["estimate"] == "undetermined":
            print("            voice: the core does not decide; run `capy transcribe`")
    print("files     : " + " · ".join(files))
