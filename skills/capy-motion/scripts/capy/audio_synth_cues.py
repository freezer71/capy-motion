"""Converter of `capy cues`: the measurements of `data/audio.json` → a first-draft cue sheet (`audio_cues.json`).

Every value of the cue sheet comes from a measurement; what is not measured takes a default value, and the name of the
field is then listed in the "assumed" of the object concerned. This module only reads the analysis JSON: never the
original sound. The schema is described in `scripts/notes/synth.md`.
"""
from __future__ import annotations

import math

from .audio_synth import FORMAT
from .common import die

VOICES = {"kick": "kick", "snare/clap": "snare", "hat": "hat", "other": "perc"}  # analysis voice → engine voice
VOICE_DEFAULTS = {
    "kick": {"tone_hz": 55.0, "drop_st": 24.0, "decay_ms": 120.0, "tone_mix": 0.85, "noise_hz": 2500.0},
    "snare": {"tone_hz": 190.0, "drop_st": 5.0, "decay_ms": 120.0, "tone_mix": 0.2, "noise_hz": 2500.0},
    "hat": {"tone_hz": 0.0, "drop_st": 0.0, "decay_ms": 40.0, "tone_mix": 0.0, "noise_hz": 8000.0},
    "perc": {"tone_hz": 330.0, "drop_st": 0.0, "decay_ms": 80.0, "tone_mix": 0.3, "noise_hz": 2000.0},
}
SFX_KIND = {"impact": "impact", "click/tick": "click", "tonal/chime": "chime", "sub-drop": "sub_drop",
            "noise-burst": "noise", "whoosh": "whoosh", "riser": "riser"}
BAND_HZ = {"low": [30, 250], "mid": [250, 4000], "high": [4000, 16000]}
DECAY_FLOOR_MS = {"impact": 120.0, "click": 25.0, "chime": 300.0, "sub_drop": 400.0}  # when the measured decay is cut off
HANN_DB = 1.76  # gap between a true RMS level and the `level_db` convention (summed power of a Hann frame)


def _g(d, *path, default=None):
    for k in path:
        if not isinstance(d, dict) or d.get(k) is None:
            return default
        d = d[k]
    return d


def _wmedian(pairs):
    """Weighted median of a list of (value, weight)."""
    pairs = sorted(pairs)
    half, acc = 0.5 * sum(w for _, w in pairs), 0.0
    for v, w in pairs:
        acc += w
        if acc >= half:
            return v
    return pairs[-1][0]


def _noise_center(centroid, low_share, tone_centroid, default):
    """Noise center of a hit: what is needed for tonal body (low) + noise to give back the measured centroid."""
    if centroid is None or low_share is None or low_share >= 0.97:
        return default, False
    return round(min(9000.0, max(300.0, (centroid - low_share * tone_centroid) / (1.0 - low_share)))), True


def build_cues(audio: dict, seed: int = 1) -> tuple[dict, list[str]]:
    """Measurements → (cue sheet, remarks to display)."""
    import numpy as np

    remarks: list[str] = []
    src = audio.get("source") or {}
    pf = audio.get("per_frame") or {}
    fps = src.get("video_fps") or pf.get("fps")
    offset = float(src.get("audio_offset_s") or 0.0)
    n_frames = int(pf.get("n_frames") or src.get("video_frames") or 0)
    duration = float(src.get("duration") or 0.0)
    if duration <= 0 and fps and n_frames:
        duration = n_frames / float(fps)
    if duration <= 0:
        die("data/audio.json does not give the track duration (source.duration): rerun `capy audio`.")

    def frame(t):
        if not fps:
            return None
        f = int(math.floor((float(t) + offset) * float(fps) + 1e-6))
        return max(0, min(f, n_frames - 1)) if n_frames else max(0, f)

    # ---- frame-by-frame curves (overall level and per band) ----
    curves, centers = {}, None
    if fps and pf.get("rms_db"):
        for k in ("rms_db", "low", "mid", "high"):
            if pf.get(k):
                curves[k] = np.array([-120.0 if x is None else x for x in pf[k]], dtype=float)
        centers = (np.arange(curves["rms_db"].size) + 0.5) / float(fps) - offset

    def level(name, t0, t1, how="power"):
        """Level of a curve over [t0, t1): power mean, or median of the frames."""
        v = curves.get(name)
        if v is None or v.size != centers.size:
            return None
        sel = (centers >= t0) & (centers < t1)
        x = v[sel] if sel.any() else v[[int(np.argmin(np.abs(centers - 0.5 * (t0 + t1))))]]
        return float(np.median(x)) if how == "median" else float(10.0 * np.log10(np.mean(10.0 ** (x / 10.0))))

    p50 = _g(audio, "spectral", "dynamics", "level_p50_db")
    if p50 is None and "rms_db" in curves and np.any(curves["rms_db"] > -70):
        p50 = float(np.median(curves["rms_db"][curves["rms_db"] > -70]))

    # ---- header ----
    loud = audio.get("loudness") or {}
    master, m_assumed = {"target_lufs": loud.get("integrated_lufs"), "true_peak_max_dbtp": -1.0}, []
    if master["target_lufs"] is None:
        master["target_lufs"] = -16.0
        m_assumed.append("target_lufs")
    tp = loud.get("true_peak_dbtp")
    if tp is not None and tp <= -1.0:
        master["true_peak_max_dbtp"] = tp
    else:
        m_assumed.append("true_peak_max_dbtp")
        if tp is not None:
            master["measured_true_peak_dbtp"] = tp
    if _g(audio, "spectral", "stereo", "width") is not None:
        master["stereo_width"] = audio["spectral"]["stereo"]["width"]
    if m_assumed:
        master["assumed"] = m_assumed
    key_in = audio.get("key") or {}
    key = None
    if key_in.get("tonic"):
        key = {k: key_in[k] for k in ("tonic", "mode", "name", "confidence", "a4_hz") if key_in.get(k) is not None}

    # ---- grid ----
    tempo = audio.get("tempo") or {}
    bars_in = [b for b in (tempo.get("bars") or []) if b.get("t") is not None and b.get("n") is not None]
    bpb = int(tempo.get("beats_per_bar") or 4)
    full = next((b for b in bars_in if not b.get("partial") and b.get("beats") == bpb), None)
    grid = None
    if tempo.get("bpm") and tempo.get("stable") and len(tempo.get("beats") or []) >= 4 and full:
        beat = 60.0 / float(tempo["bpm"])
        grid = {"bpm": tempo["bpm"], "meter": tempo.get("meter") or f"{bpb}/4", "beats_per_bar": bpb, "steps_per_bar": 4 * bpb,
                "beat_s": beat, "bar_s": beat * bpb, "first_downbeat_s": full["t"], "first_downbeat_bar": full["n"],
                "note": "constant tempo: bar n starts at first_downbeat_s + (n − first_downbeat_bar) × bar_s. "
                        "\"bars\" recalls these times and the frame of the downbeat, for reading; the engine recomputes them.",
                "bars": [{"n": b["n"], "t": b["t"], "frame": b.get("frame", frame(b["t"])), "beats": b.get("beats"),
                          **({"pickup": True} if b.get("partial") and b["t"] < full["t"] else {})} for b in bars_in]}
    else:
        if not tempo.get("bpm"):
            why = tempo.get("verdict") or "no measured tempo"
        else:
            why = "tempo.stable is false" if not tempo.get("stable") else "too few beats, or no complete bar"
        remarks.append(f"no stable pulse ({why}): \"sound effects only\" cue sheet, without grid or music track.")

    events = [e for e in (audio.get("events") or []) if e.get("t") is not None]
    tracks = []

    if grid:
        beat, steps = grid["beat_s"], grid["steps_per_bar"]
        # ---- drums: transcription of the measured attacks, bar by bar ----
        on = audio.get("onsets") or {}
        taken = [e["t"] for e in events if "strength_db" in e]  # these attacks become sound effects
        hits, levels = {}, {}
        base = p50 if p50 is not None else -18.0
        for i, t in enumerate(on.get("t") or []):
            bar, bt = on["bar"][i], on["beat"][i]
            if bar is None or bt is None or any(abs(t - x) < 0.002 for x in taken):
                continue
            step = int(round((float(bt) - 1.0) * 4))
            if step >= steps:
                bar, step = bar + 1, step - steps
            if step < 0:
                continue
            voice = VOICES.get(on["voice"][i], "perc")
            # hit level = background just before it (previous frame) + what its measured jump adds to it
            bg = float(curves["rms_db"][max(0, frame(t) - 1)]) if "rms_db" in curves else base
            lv = max(bg, -80.0) + HANN_DB + 10.0 * math.log10(max(10.0 ** (float(on["rise_db"][i] or 0.0) / 10.0) - 1.0, 0.063))
            cell = hits.setdefault(int(bar), {}).setdefault(voice, {})
            cell[step] = max(cell.get(step, -200.0), lv)
            levels.setdefault(voice, []).append(lv)
        hint_voices = _g(audio, "synthesis_hints", "drums", "voices", default={})
        back = {v: k for k, v in VOICES.items()}
        voices = {}
        for v in ("kick", "snare", "hat", "perc"):
            if v not in levels:
                continue
            h, d = hint_voices.get(back[v]) or {}, dict(VOICE_DEFAULTS[v])
            assumed = ["tone_hz", "drop_st"]
            d["level_db"] = round(float(np.percentile(levels[v], 75)), 1)  # level of an accent (X): 75th percentile of the voice's hits
            if "rms_db" not in curves and p50 is None:
                assumed.append("level_db")
            if h.get("decay_ms"):
                d["decay_ms"] = h["decay_ms"]
            else:
                assumed.append("decay_ms")
            # the measured rise time does not go below ~5 ms (analysis window): remove that floor
            d["attack_ms"] = round(max(0.5, h["attack_ms"] - 5.0), 1) if h.get("attack_ms") is not None else 1.0
            low = _g(h, "bands", "low")
            if low is not None and d["tone_hz"] > 0:
                d["tone_mix"] = round(low, 2)
            else:
                assumed.append("tone_mix")
            d["noise_hz"], ok = _noise_center(h.get("centroid_hz"), low if d["tone_hz"] > 0 else 0.0, 1.5 * d["tone_hz"], d["noise_hz"])
            if not ok:
                assumed.append("noise_hz")
            d["assumed"] = assumed
            voices[v] = d
        rows = []
        for bar in sorted(hits):
            row = {}
            for v in voices:
                chars = ["."] * steps
                for step, lv in hits[bar].get(v, {}).items():  # X = 0 dB, x = −5 dB, o = −10 dB relative to level_db
                    chars[step] = "X" if lv >= voices[v]["level_db"] - 2.5 else "x" if lv >= voices[v]["level_db"] - 7.5 else "o"
                row[v] = "".join(chars)
            if rows and rows[-1]["bars"][1] == bar - 1 and all(rows[-1][v] == row[v] for v in voices):
                rows[-1]["bars"][1] = bar
            else:
                rows.append({"bars": [bar, bar], **row})
        if voices and rows:
            tracks.append({"id": "drums", "type": "drums", "gain_db": 0.0,
                           "note": "one line per bar, one column per sixteenth note; X accent, x hit, o ghost note, . rest. "
                                   "Transcription of the measured attacks (except those that became sound effects); \"kick\" = any low attack.",
                           "voices": voices, "patterns": rows})

        # ---- bass: one note per bar ----
        bass_in = audio.get("bass") or {}
        per_bar = [b for b in (bass_in.get("per_bar") or []) if b.get("note") and b.get("bar") is not None]
        good = [b for b in per_bar if (b.get("voiced") or 0) >= 0.5 and (b.get("level") or 0) >= 0.3]
        if good:
            ref = float(np.median([b["level"] for b in good]))
            good_bars = {b["bar"] for b in good}
            rests = [b["bar"] for b in per_bar if b["bar"] not in good_bars]
            notes = []
            for b in good:
                gain = round(min(6.0, max(-12.0, 20.0 * math.log10(b["level"] / ref))), 1)
                last = notes[-1] if notes else None
                if last and last["bars"][1] == b["bar"] - 1 and last["note"] == b["note"] and abs(last["gain_db"] - gain) <= 1.5:
                    k = b["bar"] - last["bars"][0]
                    last["gain_db"] = round((last["gain_db"] * k + gain) / (k + 1), 1)
                    last["bars"][1] = b["bar"]
                else:
                    notes.append({"bars": [b["bar"], b["bar"]], "note": b["note"], "gain_db": gain})
            tr = {"id": "bass", "type": "bass", "gain_db": 0.0}
            assumed = []
            lv = None
            if "low" in curves:
                lv = float(np.percentile(curves["low"][curves["low"] > -70], 40)) if np.any(curves["low"] > -70) else None
            if lv is not None:
                tr["level_db"] = round(lv, 1)
            else:
                tr["level_db"] = -14.0
                assumed.append("level_db")
            sub, bas = _g(audio, "spectral", "bands", "sub", "share"), _g(audio, "spectral", "bands", "bass", "share")
            reg = _g(bass_in, "register", "median", "hz")
            if sub and bas and reg and reg < 60:
                # fundamental below 60 Hz: the 60-250 Hz band carries its harmonics (half of it is left to the percussion)
                harm = round(min(-3.0, max(-18.0, 10.0 * math.log10(bas / sub) - 3.0)), 1)
                tr["wave"] = "saw" if harm > -12.0 else "sine"
                if tr["wave"] == "saw":
                    tr["harmonics_db"] = harm
            else:
                tr["wave"] = "sine"
                assumed.append("wave")
            if _g(bass_in, "register", "median", "note"):
                tr["register"] = [_g(bass_in, "register", "low", "note"), _g(bass_in, "register", "high", "note")]
            tr["note"] = ("dominant note of each bar, gain from its measured level"
                          + (f"; bars without a clear bass (silence): {', '.join(str(n) for n in rests)}" if rests else ""))
            if assumed:
                tr["assumed"] = assumed
            tr["notes"] = notes
            tracks.append(tr)

        # ---- pad: one chord per bar ----
        chords = []
        for c in _g(audio, "chords", "per_bar", default=[]):
            name, bar = c.get("chord"), c.get("bar")
            if not name or name == "N" or bar is None:
                continue
            if chords and chords[-1]["bars"][1] == bar - 1 and chords[-1]["chord"] == name:
                chords[-1]["bars"][1] = bar
            else:
                chords.append({"bars": [bar, bar], "chord": name})
        if chords:
            tr = {"id": "pad", "type": "pad", "gain_db": 0.0}
            assumed = ["octave"]
            lv = float(np.percentile(curves["mid"][curves["mid"] > -70], 25)) if "mid" in curves and np.any(curves["mid"] > -70) else None
            if lv is not None:
                tr["level_db"] = round(lv, 1)
            else:
                tr["level_db"] = -26.0
                assumed.append("level_db")
            tr["octave"] = 3
            roll = _g(audio, "spectral", "rolloff95_hz")
            if roll:
                tr["lowpass_hz"] = round(min(8000.0, max(800.0, roll)))
            else:
                tr["lowpass_hz"] = 1800
                assumed.append("lowpass_hz")
            w = _g(audio, "spectral", "stereo", "per_band", "mid", "width")
            if w is not None:
                tr["width"] = w
            tr["note"] = "measured chord of each bar (triads and sevenths), held; level = mids between the hits (25th percentile)"
            tr["assumed"] = assumed
            tr["chords"] = chords
            tracks.append(tr)

    # ---- sound effects: one per measured event; dips and silences become automation ----
    sfx, dips, unknown = [], [], set()
    for e in events:
        kind, t = e.get("kind"), float(e["t"])
        if kind in ("break", "silence"):
            d = {"type": "dip", "t0": t, "t1": e.get("t_end") or t + float(e.get("duration") or 0.0)}
            if kind == "silence":
                d.update(depth_db=80.0, target="master")
            elif e.get("depth_db") is not None:
                d["depth_db"] = round(e["depth_db"], 1)
            else:
                d.update(depth_db=12.0, assumed=["depth_db"])
            d["from_event"] = e.get("id")
            dips.append(d)
            continue
        if kind not in SFX_KIND:
            unknown.add(str(kind))
            continue
        k = SFX_KIND[kind]
        s = {"id": f"s{len(sfx) + 1:02d}", "t": t, "frame": e.get("frame", frame(t)), "kind": k, "duration_s": e.get("duration")}
        assumed = []
        cen = e.get("centroid_hz")
        if e.get("level_db") is not None:
            s["level_db"] = round(e["level_db"], 1)
        else:
            s["level_db"] = round(p50 if p50 is not None else -18.0, 1)
            assumed.append("level_db")
        if k in DECAY_FLOOR_MS:  # sounds with an attack: impact, click, chime, sub drop
            s["attack_ms"] = round(max(0.5, e["attack_ms"] - 5.0), 1) if e.get("attack_ms") is not None else 1.0
            dec = e.get("decay_ms")
            if not dec or e.get("decay_truncated"):  # decay cut off by the next attack: the measurement is only a minimum
                s["decay_ms"] = round(max(dec or 0.0, DECAY_FLOOR_MS[k]))
                assumed.append("decay_ms")
            else:
                s["decay_ms"] = round(dec)
            if k == "impact":
                low = _g(e, "bands", "low")
                s["tone_hz"] = 60.0
                assumed.append("tone_hz")
                s["tone_mix"] = round(low, 2) if low is not None else 0.6
                if low is None:
                    assumed.append("tone_mix")
                s["noise_hz"], ok = _noise_center(cen, low, 90.0, 1500)
                if not ok:
                    assumed.append("noise_hz")
            elif k == "click":
                s["tone_hz"] = s["noise_hz"] = round(cen) if cen else 3000
                s["tone_mix"] = round(min(0.8, e.get("tonality") or 0.3), 2)
                if not cen:
                    assumed += ["tone_hz", "noise_hz"]
            elif k == "chime":
                p = e.get("pitch") or {}
                if p.get("note"):
                    s["note"], s["cents"] = p["note"], p.get("cents", 0)
                    if p.get("hz") and p.get("partials_hz"):
                        s["partials"] = [round(x / p["hz"], 3) for x in p["partials_hz"]]
                else:
                    s["hz"] = round(cen) if cen else 880
                    assumed.append("hz")
            else:
                f = min(160.0, max(45.0, cen or 80.0))
                s["sweep_hz"] = [round(f), round(f / 2)]
                assumed.append("sweep_hz")
            if abs(e.get("pan") or 0.0) >= 0.05:
                s["pan"] = round(e["pan"], 2)
        elif k in ("noise", "whoosh"):
            s["attack_s"] = round(max(0.003, e["t_peak"] - t if e.get("t_peak") is not None else e.get("rise_s") or 0.01), 3)
            if e.get("fall_s") is not None:
                s["decay_s"] = round(max(0.03, e["fall_s"]), 3)
            else:
                s["decay_s"] = 0.3
                assumed.append("decay_s")
            c0, c1 = e.get("centroid_start_hz"), e.get("centroid_end_hz")
            if c0 and c1:
                s["sweep_hz"] = [round(c0), round(c1)]
            elif cen:
                s["sweep_hz"] = [round(cen), round(cen)]
            else:
                s["sweep_hz"] = [2500, 2500]
                assumed.append("sweep_hz")
            p0, p1 = e.get("pan_start"), e.get("pan_end")
            if p0 is not None and p1 is not None and max(abs(p0), abs(p1)) >= 0.05:
                s["pan"] = [round(p0, 2), round(p1, 2)]
        else:  # riser
            rise = e.get("gain_db") if e.get("gain_db") is not None else e.get("excess_db")
            s["rise_db"] = round(rise, 1) if rise is not None else 12.0
            if rise is None:
                assumed.append("rise_db")
            c0, c1 = e.get("centroid_start_hz"), e.get("centroid_end_hz")
            if e.get("band") in BAND_HZ:
                s["band"], s["band_hz"] = e["band"], BAND_HZ[e["band"]]
            elif c0 and c1:
                s["band_hz"] = [round(max(100.0, min(c0, c1) / 2)), round(min(16000.0, max(c0, c1) * 2))]
            else:
                s["band_hz"] = BAND_HZ["mid"]
                assumed.append("band_hz")
            s["release_ms"] = 120
            assumed.append("release_ms")
        s["from_event"] = e.get("id")
        nv = e.get("near_visual") or {}
        if nv.get("frame") is not None:
            s["sync"] = f"{nv.get('type', 'image')} f{int(nv['frame']):04d}"
        if assumed:
            s["assumed"] = assumed
        sfx.append(s)
    if unknown:
        remarks.append(f"events of unknown type left aside: {', '.join(sorted(unknown))}.")

    # ---- automation: what changes from one section to another, fades, dips ----
    auto = []
    fades = audio.get("fades") or {}
    fade_list = [(typ, fades[typ]) for typ in ("fade_in", "fade_out")
                 if isinstance(fades.get(typ), dict) and fades[typ].get("t0") is not None and fades[typ].get("t1") is not None]
    secs = [s for s in (audio.get("sections") or []) if s.get("t0") is not None and s.get("t1") is not None and s["t1"] > s["t0"]]

    def faded(s):
        return sum(max(0.0, min(s["t1"], f["t1"]) - max(s["t0"], f["t0"])) for _, f in fade_list) / (s["t1"] - s["t0"])

    steady = [s for s in secs if faded(s) < 0.5]
    ref = {}
    for name in ("low", "high"):
        pairs = [(level(name, s["t0"], s["t1"], "median"), s["t1"] - s["t0"]) for s in steady] if name in curves else []
        ref[name] = _wmedian(pairs) if pairs else None
    density = max([s.get("onsets_per_s") or 0.0 for s in steady], default=0.0)
    ids = {t["id"] for t in tracks}
    for s in secs:
        a = {"type": "section", "section": s.get("label"), "t0": s["t0"], "t1": s["t1"]}
        if s.get("bars"):
            a["bars"] = s["bars"]
        if s.get("frame0") is not None:
            a["frames"] = [s["frame0"], s.get("frame1")]
        why = []
        if faded(s) >= 0.5:
            a["gain_db"] = 0.0
            why.append("level carried by the fade (fade_in / fade_out entry)")
        else:
            a["gain_db"] = round(s.get("level_vs_track_db") or 0.0, 1)
            mute = []
            ops = s.get("onsets_per_s")
            if "drums" in ids and ops is not None and density > 0 and ops < 0.45 * density:
                mute.append("drums")
                why.append(f"{ops:.1f} attacks/s versus {density:.1f} at the densest: drums muted")
            for name, tid in (("low", "bass"), ("high", None)):
                lv = level(name, s["t0"], s["t1"], "median") if ref[name] is not None else None
                if lv is None or lv > ref[name] - 6.0:
                    continue
                if tid and tid in ids:
                    mute.append(tid)
                    why.append(f"low end {lv - ref[name]:+.0f} dB relative to the other sections: bass muted")
                elif not tid and tracks:  # 12 dB/octave filter that removes at 4 kHz the gap measured in the highs
                    a["lowpass_hz"] = round(max(300.0, 4000.0 / 2.0 ** ((ref[name] - lv) / 12.0)))
                    why.append(f"highs {lv - ref[name]:+.0f} dB relative to the other sections: low-pass")
            if mute:
                a["mute"] = mute
        a["why"] = "; ".join(why + ([s["summary"]] if s.get("summary") else []))
        auto.append(a)
    for typ, f in fade_list:
        a = {"type": typ, "t0": f["t0"], "t1": f["t1"]}
        for k in ("drop_db", "rise_db"):
            if f.get(k) is not None:
                a[k] = f[k]
        if "rms_db" in curves:  # shape of the fade: five measured level points, from t0 to t1
            half = 1.5 / float(fps)
            pts = np.array([level("rms_db", t - half, t + half, "median") for t in np.linspace(f["t0"], f["t1"], 5)])
            pts = np.minimum.accumulate(pts - pts[0]) if typ == "fade_out" else np.minimum(np.maximum.accumulate(pts - pts[-1]), 0.0)
            a["curve_db"] = [round(float(x), 1) for x in pts]
        auto.append(a)
    auto += dips

    # ---- measured energy, per bar and per band ----
    energy = None
    if all(k in curves for k in ("low", "mid", "high")):
        points = []

        def row(t0, t1, bar=None):
            g = {"bar": bar} if bar is not None else {}
            g.update(t0=round(t0, 4), t1=round(t1, 4))
            for name in ("low", "mid", "high"):
                g[f"{name}_db"] = round(level(name, t0, t1), 1)
            points.append(g)

        if grid:
            if grid["bars"][0]["t"] > 0.02:
                row(0.0, grid["bars"][0]["t"])
            for i, b in enumerate(grid["bars"]):
                row(b["t"], grid["bars"][i + 1]["t"] if i + 1 < len(grid["bars"]) else duration, b["n"])
        else:
            t = 0.0
            while t < duration - 1e-3:
                row(t, min(duration, t + 1.0))
                t += 1.0
        energy = {"follow": True, "max_correction_db": 12.0, "assumed": ["max_correction_db"],
                  "note": "measured levels (dBFS, level_db convention) of the lows 20-250 Hz, the mids 250-4000 Hz and the highs > 4 kHz, "
                          "one line per bar (per second without a grid). If \"follow\" is true, the engine corrects the music bus, "
                          "band by band and bar by bar, so that music + sound effects get back to these levels.",
                  "points": points}

    start = 0.0
    if "rms_db" in curves and p50 is not None:
        above = np.flatnonzero(curves["rms_db"] > p50 - 35.0)
        if above.size:
            start = round(max(0.0, above[0] / float(fps) - offset), 4)

    if not tracks and loud.get("integrated_lufs") is not None:
        # the measured integrated level includes the music: imposing it on sound effects alone would inflate them
        master["measured_lufs"], master["target_lufs"] = master["target_lufs"], None
        remarks.append(f"without a music track, the measured level ({master['measured_lufs']} LUFS, music included) is not imposed: "
                       "the sound effects keep their own level (set \"master.target_lufs\" to impose one).")
    score = {
        "format": FORMAT,
        "note": "Resynthesis cue sheet produced by `capy cues` from the measurements of data/audio.json, to be adjusted by hand then "
                "rendered with `capy synth`. Times in seconds, \"frame\" = video frame. The fields listed in an \"assumed\" are "
                "default values, not measurements. Schema: scripts/notes/synth.md.",
        "source": {"analysis": "data/audio.json", "analysis_version": audio.get("version")},
        "duration_s": duration,
        "sample_rate": 48000,
        "fps": fps,
        "seed": int(seed),
        "master": master,
        "key": key,
        "grid": grid,
        "music": {"start_s": start, "tracks": tracks, "automation": auto, "energy": energy},
        "sfx": sfx,
    }
    if offset:
        score["audio_offset_s"] = offset
    return score, remarks
