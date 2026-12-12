# The `capy` audio module

The agent reading these outputs hears nothing: everything is given in seconds **and** in video frame numbers
(`frame = floor((t + audio_offset_s) × fps)`, frame `i` covers `[i/fps, (i+1)/fps[`).
Note names in English notation (`A4` = A 440 Hz). The enumerations (`kind`, `role`, `voice`) are English
tokens, and the explanations (`why`, `note`, `verdict`) are in English too.

## Commands

| Command | Role | Outputs | Status |
|---|---|---|---|
| `capy audio <folder>` | full analysis (≈ 6 s for 22 s of sound) | `data/audio.json`, `viz/audio_overview.png`, `viz/audio_zoom_NN.png` | done, verified |
| `capy spectro <folder> --from T --to T` | microscope: spectrogram + waveform of a range | `probes/spectro_<from>_<to>.png` + numeric summary | done, verified |
| `capy transcribe <folder>` | speech → timestamped words (Parakeet MLX, fallback whisper.cpp) | `data/speech.json` | done, verified |
| `capy tags <folder>` | zero-shot CLAP tagging: genre, mood, instruments, voice, each event | `data/audio_tags.json` | done, verified on one video |
| `capy stems`, `capy notes`, `capy music-id` | source separation, MIDI notes, online identification | — | **not written** |

Useful options:
- `audio`: `--no-viz` (JSON only), `--zoom-len 7` (length of the zooms, bounded to 5-8 s), `--max-zooms 12`.
- `spectro`: times as `12.5`, `0:12.5` or `f300`; `--scale log|mel|lin`, `--fmin`, `--fmax`,
  `--nfft` (8192 to read a bass, 512 to date a click), `--hop`, `--db-range`, `--channel mono|left|right|side`,
  `--stem <name or wav path>`, `--no-marks`, `-o`.
- `transcribe`: `--engine auto|parakeet|whisper`, `--language` (whisper only). Whisper model: variable
  `VRE_WHISPER_MODEL`, then `~/.cache/vre/models/ggml-*.bin`, then the Typeless model if it is there. No
  automatic download of a ggml model: the error message says where to put it.
- `tags`: `--model` (default `laion/larger_clap_general`, ≈ 0.8 GB downloaded once, announced), `--max-events 60`.

Recommended order: `audio` → `transcribe` and `tags` → rerun `audio` (it reads `speech.json` and `audio_tags.json`
to fill in `content.voice`).

The heavy tools are PEP 723 scripts in `scripts/heavy/` (`tags_clap.py`, `transcribe_parakeet.py`),
run by `uv run --script` in an isolated environment: nothing is added to `pyproject.toml`.

## `data/audio.json`

- `source`: wav, sample rate, duration, video frame rate, `audio_offset_s`, `warning` if sound and picture do not have the same duration.
- `loudness`: `integrated_lufs`, `lra_lu`, `true_peak_dbtp`, curves `momentary_lufs` / `short_term_lufs` (step of 0.1 s,
  dated at the end of their window).
- `spectral`: `bands` (sub, bass, low_mid, mid, high_mid, air: share and dB), `centroid_hz`, `rolloff*`,
  `upper_cutoff_hz` (codec cutoff), `third_octave_db_rel`, `dynamics`, `stereo` (correlation, width, per band).
- `tempo`: `bpm`, `bpm_uncertainty`, `confidence`, `pulse_confidence`, `stable`, `verdict`, `candidates`
  (half, double, ×2/3…), `beats`, `beat_frames`, `beat_strength`, `meter`, `downbeats`, `downbeat_frames`,
  `downbeat_confidence`, `bars` (`n`, `t`, `frame`, `t_end`), `fit` (score, chance, gap to the grid, drift), `subdivision`.
  `bpm` is `null` when there is no pulse (the `verdict` says why).
- `key`: `tonic`, `mode` (`major` / `minor`), `name`, `confidence`, `alternatives`, `scale_notes`, `tuning_cents`.
- `chords`: `per_beat`, `per_bar` (chord, confidence, degree), `progression`, `warning` if unreliable.
- `bass`: `register`, `pitch_classes`, `per_beat`, `per_bar`.
- `percussion`: pattern per sixteenth note of the bar, per voice (`kick`, `snare/clap`, `hat`, `other`).
- `events`: salient events. `id`, `t`, `frame`, `t_end`, `duration`, `kind`, `role`, `salience`, `why`,
  and depending on the case `strength_db`, `bands`, `centroid_hz`, `attack_ms`, `decay_ms`, `pan`, `pitch`, `position`
  (bar, beat, gap), `on_grid`, `near_visual` (cut or picture transition less than 3 frames away).
  `kind`: `click/tick`, `impact`, `whoosh`, `riser`, `tonal/chime`, `sub-drop`, `noise-burst`, `break`, `silence`.
  `role`: `isolated`, `structural`, `sustained`, `silence`. The hits of the drum pattern are not in it.
- `onsets`: **all** the attacks, in parallel columns (time, frame, strength, voice, role, position, bands).
- `sections`: `label` (same letter = same texture), bounds, level, brightness, bands, density, bars, chord, bass.
- `fades`, `novelty`, `content` (music, voice, sound effects, silence, with evidence), `synthesis_hints`.
- `per_frame`: one value per video frame: `rms_db`, `peak_db`, `onset_strength` (0-1), `centroid_hz`, `flux`,
  `flatness`, `low`, `mid`, `high` (dB). Never `null` in the levels (floor −120 dB).

## Methods, in brief

- **Tempo**: grid (period, phase) that maximizes `F = 2A / (S + K)` over the attacks, compared with chance, then
  regression; stability checked slice by slice. Bars: low attack on the 1, snare elsewhere.
- **Events**: for each attack, what the sound *adds* to the background that precedes it. Sounds without an attack come
  from elsewhere: bumps in the harmonic/percussive residual (whoosh, burst), level trends (riser), dips.
- **Sections**: distance in dB, over six bands, between the bar before and the bar after.

## Verified

- Synthetic track with known truth (click 1.0 s; whoosh 2.0-2.8; riser 4.0-6.0; impact 6.0; chime E6 7.5;
  sub drop 9.0; silence 10.5-11.0): all seven are found with the right type, the note E6, and nothing else.
  Times: click 0.997 s, impact 6.000 s, sub 8.997 s; the riser is announced at 3.46 s (0.5 s too early).
- Clicks at 120 BPM: `120.00 BPM`, attacks dated within 2-3 ms.
- Synthetic French voice: text rendered word for word (18 words), language `fr`.
- No audio track: clear message, code 2. Silent track, pure tone, 0.6 s, voice alone: no error, cautious verdicts.

## Known limits

- In rhythmic music, an "isolated" attack can be a sound effect placed in the edit **or** a variation in the playing:
  the sound alone cannot decide. Without source separation, sound effects buried in the music are not isolated.
- `kick` means any low attack (kick drum **or** bass note): the voices come from the spectrum, not from separated instruments.
- The start of a riser is known within ± 0.5 s (fixed-length windows). A click less than 50 ms from a loud hit can be missed.
- The voice is not detected by the core: only `transcribe` and `tags` fill in `content.voice`.
- Chords: major / minor triads (+ seventh) only; unreliable when bass and percussion dominate.
- Parakeet words: 80 ms step, realigned on the sound only if the voice is surrounded by silence.
- CLAP: probabilities relative to the list offered; on a short excerpt the background music weighs heavily (read `distinctive`).
- Metrical level of the tempo ambiguous by nature (174.5 or 87.25): both readings are in `candidates`.
- Not tested: long videos (> 3 min), non-integer frame rates (23.976, 29.97), non-zero audio/video offset, 3-beat bar, variable tempo.

## Measured on the test video (higgsfield, 22.21 s, 532 frames at 24 fps)

- −12.2 LUFS, LRA 3.8 LU, true peak +0.2 dBTP; 84% of the energy below 250 Hz; codec cutoff at 16.2 kHz; narrow stereo.
- 174.50 BPM ± 0.11 in 4/4 (other readings: 87.25 and 116.36), bar of 1.375 s, first downbeat at 0.615 s (frame 14).
- F minor (confidence 0.95), Fm / Fm7 chord held, C# on the last two bars; bass F1 (44 Hz) and A#1 (58 Hz).
- Pattern: snare on beats 2 and 4; low attacks on the 1 and the "and of 3".
- Sections: 0-3.37 intro · 3.37-12.99 full · 12.99-15.74 breakdown without sub bass · 15.74-17.12 loud return ·
  17.12-21.25 full · fade-out from 20.84 s.
- No speech (Parakeet: 0 words; CLAP: "instrumental music without voice", p = 0.97).
- CLAP: future bass 0.48 · drum and bass 0.29; futuristic, energetic; fast breakbeat drums.

---

## Resynthesizing the soundtrack: `capy cues` and `capy synth`

Goal: rebuild a soundtrack that has **the same structure, the same tempo, the same key, the same energy over
time and the same sync points** as the original, from the measurements of `data/audio.json` alone. It is not
a copy of the music. Clean room: neither command opens `audio/audio.wav` or the source video.

| Command | Role | Output |
|---|---|---|
| `capy cues <folder> [-o file] [--force] [--seed N]` | measurements → first-draft cue sheet, readable and editable | `<folder>/audio_cues.json` |
| `capy synth <cue_sheet.json> [-o output.wav] [--no-follow] [--lufs X]` | cue sheet → sound (numpy), brought to the target level | `audio/resynth.wav` next to the cue sheet, WAV 48 kHz stereo 24-bit |

Files: `capy/cmd_synth.py` (commands), `capy/audio_synth_cues.py` (converter), `capy/audio_synth.py` (engine).
Render ≈ 3 s for 22 s of sound, deterministic (same cue sheet → same file, byte for byte).
`cues` refuses to overwrite an existing cue sheet without `--force` (it may have been edited by hand).

## Cue sheet (`audio_cues.json`, format `vre.audio_cues/1`)

Times in seconds, `frame` = video frame. **Any field cited in the `assumed` of its object is a default value,
not a measurement.** The fields `note`, `why`, `from_event`, `sync`, `frames`, `grid.bars` are there for reading: the engine ignores them.

- **Header**: `duration_s`, `sample_rate`, `fps`, `seed`, `key` (`tonic`, `mode`, `a4_hz` = measured tuning),
  `master`: `target_lufs` (measured integrated loudness; `null` = no level imposed), `true_peak_max_dbtp` (peak
  ceiling, −1 by default), `stereo_width` (share of energy in the side channel, measured).
- **`grid`** (`null` without a stable pulse): `bpm`, `beats_per_bar`, `first_downbeat_s`, `first_downbeat_bar`. Bar
  `n` starts at `first_downbeat_s + (n − first_downbeat_bar) × bar_s` (so the pickup can start before 0).
  `bars[]` restates the start time and the frame of the downbeat of each bar.
- **`music.tracks[]`**: each track has `id`, `type`, `gain_db`. A range is given in bars (`"bars": [3, 6]`) or in
  seconds (`t0`, `t1`).
  - `drums`: `voices` (one per voice: `level_db` of an accent, `tone_hz` + `drop_st` = tonal body and its pitch
    drop, `tone_mix` = share of energy in the body, `noise_hz` = center of the noise, `decay_ms`, `attack_ms`) and
    `patterns[]`: one row per bar (or range of identical bars), one string per voice, one column per sixteenth
    note: `X` accent (0 dB), `x` hit (−5 dB), `o` ghost note (−10 dB), `.` rest.
  - `bass`: `level_db`, `wave` (`sine`, `saw`, `square`), `harmonics_db` (power of the harmonics below the
    fundamental), `notes[]` = `{bars, note, gain_db}`; a missing bar is a rest.
  - `pad`: `level_db`, `octave`, `lowpass_hz`, `width`, `detune_cents` (0 by default), `chords[]` = `{bars, chord}`
    (`F`, `Fm`, `F7`, `Fm7`, `Fmaj7`, `dim`, `aug`, `sus2`, `sus4`, `5`).
- **`music.automation[]`**, by `type`:
  - `section`: `t0`, `t1`, `gain_db` (level of the section relative to the piece), `mute` (tracks muted),
    `lowpass_hz` (filter on the music bus), `why` (the measurements that decided);
  - `fade_in` / `fade_out`: `t0`, `t1`, `curve_db` (five measured levels, from `t0` to `t1`) or failing that `drop_db`;
  - `dip`: dip of `depth_db` between `t0` and `t1` (`break` event; a `silence` targets `"target": "master"`).
- **`music.start_s`**: first moment when the original is no longer silent (the music does not play before it).
- **`music.energy`**: `points[]` = measured levels of the lows (20-250 Hz), the mids (250-4000 Hz) and the highs, one
  row per bar. If `follow` is true, the engine corrects the music bus, band by band and bar by bar
  (by at most `max_correction_db`), so that music + sound effects get back to these levels. `--no-follow` turns it off.
- **`sfx[]`**: one sound effect per measured event: `id`, `t` (or `frame` alone), `kind`, `duration_s`, `level_db`,
  `gain_db` (adjustment), `pan` (−1…+1, or `[start, end]`), `from_event`, `sync` (nearby cut or picture transition).
  - `impact`, `click`: `attack_ms`, `decay_ms`, `tone_hz`, `tone_mix`, `noise_hz`, `drop_st`;
  - `noise` (burst with a sharp attack), `whoosh` (swelling breath of air): `attack_s`, `decay_s`, `sweep_hz: [start, end]`;
  - `riser`: `rise_db` gained steadily over `duration_s`, `band_hz`, `release_ms`, optional `tone_hz: [start, end]`;
  - `chime`: `note` + `cents` (or `hz`), `partials` (ratios to the fundamental), `decay_ms`;
  - `sub_drop`: `sweep_hz: [start, end]`, `decay_ms`.

**Levels**: a `level_db` is in dBFS as `capy audio` measures it (43 ms frame; for a sound with an attack, it is
the `level_db` of the event). Raising a sound effect by 3 dB = adding 3 to its `level_db`.

## Where each value comes from

| Cue sheet | Measurement |
|---|---|
| drum patterns | `onsets` table (voice, bar, beat), except the attacks that became sound effects; symbol from the level jump of each hit |
| drum voices | `synthesis_hints.drums.voices` (decay, rise, centroid, share of lows) |
| bass | `bass.per_bar` (note, level); rest if `voiced` < 0.5 or `level` < 0.3; level = 40th percentile of `per_frame.low` |
| pad | `chords.per_bar`; level = 25th percentile of `per_frame.mid`; filter = `rolloff95_hz` |
| sections | `sections`: drums muted if below 45% of the maximum attack density, bass muted if the median low end is 6 dB below the other sections, low-pass if the highs are |
| fades, dips | `fades`, `break` / `silence` events, shape read from `per_frame.rms_db` |
| sound effects | `events` (time, level, duration, centroid, bands, balance, pitch) |

## Checking a render

```
ffmpeg -nostdin -y -f lavfi -i color=c=black:s=320x180:r=24 -i audio/resynth.wav -shortest -c:a pcm_s24le silent.mov
capy compare <analysis folder> silent.mov --name resynth --no-video     # "sound" line
```

Then read `compare/resynth/analysis/data/audio.json` (sections, bands, events).

Measured on the test video (higgsfield, 22.2 s), cue sheet not edited:

| | Original | Resynthesis |
|---|---|---|
| Level, dynamics | −12.2 LUFS, LRA 3.8 LU, peak +0.2 dBTP | −12.2 LUFS, LRA 3.5 LU, peak −1.1 dBTP |
| Tempo, meter, first downbeat | 174.50 BPM, 4/4, 0.615 s | 174.49 BPM, 4/4, 0.614 s |
| Key | F minor (0.95) | F minor (0.80) |
| Frame-by-frame correlation | — | attacks 0.75 · level 0.92 |
| Events within ±3 frames | 27 | 19 found, 43 detected |
| Section boundaries | 3.37 · 12.99 · 15.74 · 17.12 · 21.25 s | all five, plus 7.49 · 10.24 · 14.37 · 18.50 s |
| Return (15.74-17.12 s) | −9.4 LUFS | −9.4 LUFS |
| Sub / bass / low-mid / mid / high-mid / air | 52 / 32 / 6 / 5 / 3 / 2% | 42 / 42 / 4 / 4 / 7 / 1% |

Without energy following (`--no-follow`): attacks 0.74, level 0.88, 20 events, LRA 5.2 LU. So the cue sheet
carries most of it; the following tightens the dynamics.

## Limits

- **Generic timbres**: hits = sine + noise, bass = sine and harmonics, pad = filtered sawtooth. The
  structure and the energy are reproduced, not the texture of the instruments nor the melody (neither is measured).
- **Extra events**: the analysis of the resynthesis sees 22 impacts and 14 noise bursts in it, against 16 and 5. The
  synthetic hits stand out from the background more than the real ones, and a continuous high background is missing (5 bars out of 18
  at the correction limit in the highs). The two risers and the tonal sound (F3) are not found within ±3 frames.
- **Fine spectral balance**: only three bands are followed; the low end leans toward 60-250 Hz instead of the sub.
- **Harmony**: under the B-flat bass (A#1), the analysis of the resynthesis reads an A# chord where the original holds F minor.
- **`kick`** means any low attack (kick drum or bass note): the transcription plays them all on the kick drum.
- **Without a stable pulse**: no grid and no music track, sound effects only, and no target level imposed
  (the measured level includes the music). A pad can be added by hand with `t0` / `t1`.
- Constant tempo only; peaks are rounded off (soft clipping), no look-ahead limiter.
- Memory: about 450 MB for 22 s of sound, i.e. on the order of 1 GB per minute (everything is rendered in one block).
- Not tested: any video other than the test one, 3-beat bar, non-zero audio/video offset, durations of more than one minute.
