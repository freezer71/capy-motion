# Resynthesis of the soundtrack: `capy cues` and `capy synth`

Goal: rebuild a soundtrack that has **the same structure, the same tempo, the same key, the same energy over
time and the same sync points** as the original, from the measurements of `data/audio.json` alone. It is not
a copy of the music. Clean room: neither command opens `audio/audio.wav` or the source video.

| Command | Role | Output |
|---|---|---|
| `capy cues <folder> [-o file] [--force] [--seed N]` | measurements → first-draft cue sheet, readable and editable | `<folder>/audio_cues.json` |
| `capy synth <cue_sheet.json> [-o output.wav] [--no-follow] [--lufs X]` | cue sheet → sound (numpy), brought to the target level | `audio/resynth.wav` next to the cue sheet, 48 kHz stereo 24-bit WAV |

Files: `capy/cmd_synth.py` (commands), `capy/audio_synth_cues.py` (converter), `capy/audio_synth.py` (engine).
Render ≈ 3 s for 22 s of sound, deterministic (same cue sheet → same file, byte for byte).
`cues` refuses to overwrite an existing cue sheet without `--force` (it may have been edited by hand).

## Cue sheet (`audio_cues.json`, format `vre.audio_cues/1`)

Times in seconds, `frame` = video frame. **Any field listed in the `assumed` of its object is a default value,
not a measurement.** The fields `note`, `why`, `from_event`, `sync`, `frames`, `grid.bars` are for reading: the engine ignores them.

- **Header**: `duration_s`, `sample_rate`, `fps`, `seed`, `key` (`tonic`, `mode`, `a4_hz` = measured tuning),
  `master`: `target_lufs` (measured integrated level; `null` = no imposed level), `true_peak_max_dbtp` (peak
  ceiling, −1 by default), `stereo_width` (energy share of the side channel, measured).
- **`grid`** (`null` without a stable pulse): `bpm`, `beats_per_bar`, `first_downbeat_s`, `first_downbeat_bar`. Bar
  `n` starts at `first_downbeat_s + (n − first_downbeat_bar) × bar_s` (so the pickup can start before 0).
  `bars[]` recalls the start and the downbeat frame of each bar.
- **`music.tracks[]`**: each track has `id`, `type`, `gain_db`. A range is given in bars (`"bars": [3, 6]`) or in
  seconds (`t0`, `t1`).
  - `drums`: `voices` (one per voice: `level_db` of an accent, `tone_hz` + `drop_st` = tonal body and its pitch
    drop, `tone_mix` = energy share of the body, `noise_hz` = noise center, `decay_ms`, `attack_ms`) and
    `patterns[]`: one line per bar (or range of identical bars), one string per voice, one column per sixteenth
    note: `X` accent (0 dB), `x` hit (−5 dB), `o` ghost note (−10 dB), `.` rest.
  - `bass`: `level_db`, `wave` (`sine`, `saw`, `square`), `harmonics_db` (power of the harmonics below the
    fundamental), `notes[]` = `{bars, note, gain_db}`; a missing bar is a rest.
  - `pad`: `level_db`, `octave`, `lowpass_hz`, `width`, `detune_cents` (0 by default), `chords[]` = `{bars, chord}`
    (`F`, `Fm`, `F7`, `Fm7`, `Fmaj7`, `dim`, `aug`, `sus2`, `sus4`, `5`).
- **`music.automation[]`**, by `type`:
  - `section`: `t0`, `t1`, `gain_db` (level of the section relative to the piece), `mute` (muted tracks),
    `lowpass_hz` (filter on the music bus), `why` (the measurements that decided);
  - `fade_in` / `fade_out`: `t0`, `t1`, `curve_db` (five measured levels, from `t0` to `t1`) or failing that `drop_db`;
  - `dip`: dip of `depth_db` between `t0` and `t1` (`break` event; a `silence` targets `"target": "master"`).
- **`music.start_s`**: first moment when the original is no longer silent (the music does not play before it).
- **`music.energy`**: `points[]` = measured levels of the lows (20-250 Hz), the mids (250-4000 Hz) and the highs, one
  line per bar. If `follow` is true, the engine corrects the music bus, band by band and bar by bar
  (by at most `max_correction_db`), so that music + sound effects get back to these levels. `--no-follow` turns it off.
- **`sfx[]`**: one sound effect per measured event: `id`, `t` (or `frame` alone), `kind`, `duration_s`, `level_db`,
  `gain_db` (adjustment), `pan` (−1…+1, or `[start, end]`), `from_event`, `sync` (neighboring picture cut or transition).
  - `impact`, `click`: `attack_ms`, `decay_ms`, `tone_hz`, `tone_mix`, `noise_hz`, `drop_st`;
  - `noise` (burst with a sharp attack), `whoosh` (swelling breath): `attack_s`, `decay_s`, `sweep_hz: [start, end]`;
  - `riser`: `rise_db` gained steadily over `duration_s`, `band_hz`, `release_ms`, optional `tone_hz: [start, end]`;
  - `chime`: `note` + `cents` (or `hz`), `partials` (ratios to the fundamental), `decay_ms`;
  - `sub_drop`: `sweep_hz: [start, end]`, `decay_ms`.

**Levels**: a `level_db` is in dBFS as `capy audio` measures it (43 ms frame; for a sound with an attack, it is
the `level_db` of the event). Raising a sound effect by 3 dB = adding 3 to its `level_db`.

## Where each value comes from

| Cue sheet | Measurement |
|---|---|
| drum patterns | `onsets` table (voice, bar, beat), except the attacks that became sound effects; symbol from the level jump of each hit |
| drum voices | `synthesis_hints.drums.voices` (decay, rise, centroid, low-end share) |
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
| Tempo, meter, downbeat | 174.50 BPM, 4/4, 0.615 s | 174.49 BPM, 4/4, 0.614 s |
| Key | F minor (0.95) | F minor (0.80) |
| Frame-by-frame correlation | — | attacks 0.75 · level 0.92 |
| Events within ±3 frames | 27 | 19 found, 43 detected |
| Section boundaries | 3.37 · 12.99 · 15.74 · 17.12 · 21.25 s | all five, plus 7.49 · 10.24 · 14.37 · 18.50 s |
| Restart (15.74-17.12 s) | −9.4 LUFS | −9.4 LUFS |
| Sub / bass / low-mid / mid / high-mid / air | 52 / 32 / 6 / 5 / 3 / 2% | 42 / 42 / 4 / 4 / 7 / 1% |

Without energy following (`--no-follow`): attacks 0.74, level 0.88, 20 events, LRA 5.2 LU. So the cue sheet
carries most of it; the following tightens the dynamics.

## Limits

- **Generic timbres**: hits = sine + noise, bass = sine and harmonics, pad = filtered sawtooths. The
  structure and the energy are reproduced, not the grain of the instruments nor the melody (none is measured).
- **Extra events**: the analysis of the resynthesis sees 22 impacts and 14 noise bursts in it, versus 16 and 5. The
  synthetic hits stand out more from the background than the real ones, and a continuous high background is missing (5 bars out of 18
  at the correction limit in the highs). The two risers and the tonal sound (F3) are not found within ±3 frames.
- **Fine spectral distribution**: only three bands are followed; the low end leans toward 60-250 Hz instead of the sub.
- **Harmony**: under the bass on B flat (A#1), the analysis of the resynthesis reads an A# chord where the original holds F minor.
- **`kick`** means any low attack (kick drum or bass note): the transcription plays them all on the kick drum.
- **Without a stable pulse**: no grid nor music track, sound effects only, and no imposed target level
  (the measured level includes the music). A pad can be added by hand with `t0` / `t1`.
- Constant tempo only; peaks are rounded (soft clipping), no look-ahead limiter.
- Memory: about 450 MB for 22 s of sound, so on the order of 1 GB per minute (everything is rendered in one block).
- Not tested: any video other than the test one, 3-beat bars, non-zero audio/video offset, durations longer than one minute.
