# The audio module of `capy`

The agent that reads these outputs hears nothing: everything is given in seconds **and** in video frame numbers
(`frame = floor((t + audio_offset_s) × fps)`, frame `i` covers `[i/fps, (i+1)/fps)`).
Note names in English notation (`A4` = 440 Hz). Enumerations (`kind`, `role`, `voice`) are tokens
in English, and so are the explanations (`why`, `note`, `verdict`).

## Commands

| Command | Role | Outputs | Status |
|---|---|---|---|
| `capy audio <folder>` | full analysis (≈ 6 s for 22 s of sound) | `data/audio.json`, `viz/audio_overview.png`, `viz/audio_zoom_NN.png` | done, verified |
| `capy spectro <folder> --from T --to T` | microscope: spectrogram + waveform of a range | `probes/spectro_<from>_<to>.png` + numeric summary | done, verified |
| `capy transcribe <folder>` | speech → timestamped words (Parakeet MLX, whisper.cpp fallback) | `data/speech.json` | done, verified |
| `capy tags <folder>` | zero-shot CLAP tagging: genre, mood, instruments, voice, each event | `data/audio_tags.json` | done, verified on one video |
| `capy stems`, `capy notes`, `capy music-id` | source separation, MIDI notes, online identification | — | **not written** |

Useful options:
- `audio`: `--no-viz` (JSON only), `--zoom-len 7` (zoom duration, kept within 5-8 s), `--max-zooms 12`.
- `spectro`: times as `12.5`, `0:12.5` or `f300`; `--scale log|mel|lin`, `--fmin`, `--fmax`,
  `--nfft` (8192 to read a bass, 512 to time a click), `--hop`, `--db-range`, `--channel mono|left|right|side`,
  `--stem <name or wav path>`, `--no-marks`, `-o`.
- `transcribe`: `--engine auto|parakeet|whisper`, `--language` (whisper only). Whisper model: the
  `VRE_WHISPER_MODEL` variable, then `~/.cache/vre/models/ggml-*.bin`, then the Typeless model if present. No
  automatic download of a ggml model: the error message says where to put it.
- `tags`: `--model` (default `laion/larger_clap_general`, ≈ 0.8 GB downloaded once, announced), `--max-events 60`.

Recommended order: `audio` → `transcribe` and `tags` → rerun `audio` (it reads `speech.json` and `audio_tags.json`
to fill in `content.voice`).

The heavy tools are PEP 723 scripts in `scripts/heavy/` (`tags_clap.py`, `transcribe_parakeet.py`),
run by `uv run --script` in an isolated environment: nothing is added to `pyproject.toml`.

## `data/audio.json`

- `source`: wav, sample rate, duration, video frame rate, `audio_offset_s`, `warning` if sound and picture do not have the same duration.
- `loudness`: `integrated_lufs`, `lra_lu`, `true_peak_dbtp`, `momentary_lufs` / `short_term_lufs` curves (0.1 s step,
  timestamped at the end of their window).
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
  (bar, beat, gap), `on_grid`, `near_visual` (picture cut or transition within 3 frames).
  `kind`: `click/tick`, `impact`, `whoosh`, `riser`, `tonal/chime`, `sub-drop`, `noise-burst`, `break`, `silence`.
  `role`: `isolated`, `structural`, `sustained`, `silence`. The hits of the rhythmic pattern are not in it.
- `onsets`: **all** attacks, in parallel columns (time, frame, strength, voice, role, position, bands).
- `sections`: `label` (same letter = same texture), bounds, level, brightness, bands, density, bars, chord, bass.
- `fades`, `novelty`, `content` (music, voice, sound effects, silence, with clues), `synthesis_hints`.
- `per_frame`: one value per video frame: `rms_db`, `peak_db`, `onset_strength` (0-1), `centroid_hz`, `flux`,
  `flatness`, `low`, `mid`, `high` (dB). Never `null` in the levels (floor −120 dB).

## Methods, in short

- **Tempo**: grid (period, phase) that maximizes `F = 2A / (S + K)` over the attacks, compared with chance, then
  regression; stability checked slice by slice. Bars: low attack on the 1, snare elsewhere.
- **Events**: for each attack, what the sound *adds* to the background that precedes it. Sounds without an attack come
  from elsewhere: bumps of the harmonic/percussive residual (whoosh, burst), level trends (riser), dips.
- **Sections**: distance in dB, over six bands, between the bar before and the bar after.

## Verified

- Synthetic track with known ground truth (click 1.0 s; whoosh 2.0-2.8; riser 4.0-6.0; impact 6.0; chime E6 7.5;
  sub drop 9.0; silence 10.5-11.0): all seven are found with the right type, the note E6, and nothing else.
  Times: click 0.997 s, impact 6.000 s, sub 8.997 s; the riser is reported at 3.46 s (0.5 s too early).
- Clicks at 120 BPM: `120.00 BPM`, attacks timed within 2-3 ms.
- Synthetic French voice: text returned word for word (18 words), language `fr`.
- Without an audio track: clear message, code 2. Silent track, pure tone, 0.6 s, voice alone: no error, cautious verdicts.

## Known limits

- In rhythmic music, an "isolated" attack can be a sound effect placed in the edit **or** a variation in the playing:
  the sound alone does not decide. Without source separation, sound effects buried in the music are not isolated.
- `kick` means any low attack (kick drum **or** bass note): the voices come from the spectrum, not from separated instruments.
- The start of a riser is known to ± 0.5 s (fixed-duration windows). A click less than 50 ms from a strong hit can be missed.
- The voice is not detected by the core: only `transcribe` and `tags` fill in `content.voice`.
- Chords: major / minor triads (+ seventh) only; unreliable when bass and percussion dominate.
- Parakeet words: 80 ms steps, realigned on the sound only if the voice is surrounded by silence.
- CLAP: probabilities relative to the proposed list; on a short excerpt the background music weighs heavily (read `distinctive`).
- Metric level of the tempo ambiguous by nature (174.5 or 87.25): both readings are in `candidates`.
- Not tested: long videos (> 3 min), non-integer frame rates (23.976, 29.97), non-zero audio/video offset, 3-beat bars, variable tempo.

## Measured on the test video (higgsfield, 22.21 s, 532 frames at 24 fps)

- −12.2 LUFS, LRA 3.8 LU, true peak +0.2 dBTP; 84% of the energy below 250 Hz; codec cutoff at 16.2 kHz; narrow stereo.
- 174.50 BPM ± 0.11 in 4/4 (other readings: 87.25 and 116.36), bar of 1.375 s, first downbeat at 0.615 s (frame 14).
- F minor (confidence 0.95), Fm / Fm7 chord held, C# on the last two bars; bass F1 (44 Hz) and A#1 (58 Hz).
- Pattern: snare on beats 2 and 4; low attacks on the 1 and the "and of 3".
- Sections: 0-3.37 intro · 3.37-12.99 full · 12.99-15.74 dip without sub-bass · 15.74-17.12 loud restart ·
  17.12-21.25 full · fade-out from 20.84 s.
- No speech (Parakeet: 0 words; CLAP: "instrumental music without voice", p = 0.97).
- CLAP: future bass 0.48 · drum and bass 0.29; futuristic, driving; fast breakbeat drums.
