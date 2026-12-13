# Reproducing the video from the blueprint alone

Reproduction is not an end in itself: it is **the test of the blueprint**. If an agent that has never seen the original remakes it faithfully with the blueprint as its only source, then the extraction is complete. Each gap measured afterwards points to a piece of information that was missing.

## Contents

1. The clean-room protocol
2. Which production chain for which video
3. The render engine supplied
4. Fonts, embedded media, sound
5. Measuring fidelity and correcting the blueprint
6. Precautions

## 1. The clean-room protocol

Two roles, which do not mix.

| | Analyst (you) | Reproducer (another agent) |
|---|---|---|
| Sees the original | yes | **never** |
| Writes | `BLUEPRINT.md`, `blueprint.json`, the sound cue sheet | the code of the reproduction, `NOTES.md` |
| Judges the result | with `capy compare` and the side-by-side sheets | on its own frames, against the dimensions of the blueprint |

Procedure:

1. Create `~/capy-motion/reproductions/<name>/` and copy into it **only**: `BLUEPRINT.md`, `blueprint.json`, the contents of `assets/renderer/`, the chosen fonts (`fonts/`), the resynthesized soundtrack if it exists.
2. Launch a fresh agent with the brief `assets/reproduction-brief.md`, adapted. It must receive neither the path of the analysis folder nor the address of the video.
3. When it has finished: `capy compare <analysis folder> ~/capy-motion/reproductions/<name>/out/reproduction.mp4`. Look at the side-by-side sheets **before** reading the score.
4. For each gap: *which sentence of the blueprint would have prevented this?* Correct the blueprint (a wrong dimension, a missing event, an ambiguous description), never the reproduction directly. Also read `NOTES.md`: what the reproducer had to guess is the list of holes in the blueprint.
5. Pass the corrections to the reproducer **as amendments to the blueprint** ("§ 5, f108: the wipe has a soft edge of 120 px"), never as frames of the original. New render, new comparison.

**Two levels of proof.** *Strict clean room*: the reproducer has only words and numbers; the embedded media are substitutes (`capy media`), the sound is resynthesized (`capy synth`). This is the proof that the blueprint describes everything. *With extracted resources*: the reproducer also receives what the tools can isolate from the video — embedded shots, straightened (`capy assets`), thumbnails, logo, original soundtrack — but still not the video itself. This is the closest reproduction that can be obtained, since everything else (layout, typography, animation, camera) is remade. Do the first level first, and say in the report which one produced each render. With extracted resources, three precautions learned on the trial video: they already contain the motion blur of the original (place them at the camera position of the center of the frame, not at each sub-frame); their background does not have the level of the reconstructed background (cut them out with `--matte`, otherwise a rectangle shows through); they must be extracted at every frame and at their real size on screen.

Two or three rounds are usually enough. Stop when the remaining gaps come from the substitute media or from deliberate choices.

When you have no secondary agent, you can reproduce yourself, but say so in the report: the proof is weaker, since you have seen the original.

## 2. Which production chain for which video

| The video is… | Recommended chain |
|---|---|
| Motion design (interface, typography, shapes, virtual camera) | HTML/CSS/SVG/canvas page driven by `renderAt(t)` + the render engine supplied. Everything is local and deterministic. |
| Filmed or AI-generated shots, edited together | The blueprint gives for each shot: exact duration, framing, camera move, light, action, and a **generation prompt**. The generation itself requires a video model (off the machine, and in the user's hands); the editing, however, is redone locally with ffmpeg at the measured cuts. To write these prompts: the `prompt-video-ia` skill if it is installed. |
| Mixed (shots + overlay) | Overlay with the render engine, on a transparent background or on substitute shots; shots as above. |
| Hand-drawn or 3D animation | Out of reach of a faithful automatic reproduction: deliver the blueprint, the frame-by-frame storyline and the recipe; say so clearly. |

What the machine cannot remake alone (live-action footage, generated shots, an actor's voice) is **described and replaced by a substitute**, never ignored.

## 3. The render engine supplied

`assets/renderer/` contains:

- `render.mjs` — captures a page frame by frame in headless Chromium (Playwright) and encodes with ffmpeg. The page exposes `window.renderAt(t)` (sets the exact state at instant *t*, pure function) and, if needed, `window.ready`.
- `runtime.js` — named curves (the same names as `capy ease`), `VR.bezier`, `VR.spring`, `VR.anim`, `VR.track`, `VR.camera` (smoothly interpolates — monotone cubic — the keyframes of `capy campath`), seeded `VR.rand`, `VR.typewriter`.
- `package.json` — a single dependency, Playwright. `npm install` then, if Chromium is missing, `npx playwright install chromium` (otherwise the engine falls back on the system Chrome).

```bash
# still frames for checking
node render.mjs --page src/index.html --out out/reproduction.mp4 --stills 0,40,76,172
# final render: motion blur over 16 sub-frames, 180° shutter
node render.mjs --page src/index.html --out out/reproduction.mp4 --fps 24 --frames 532 --samples 16 --audio audio.wav
```

Points to know:
- **Motion blur comes from the sub-frames** (`--samples`, `--shutter 0.5` = 180°), spread **around** the instant of the frame (centered shutter, as in After Effects): `renderAt(t)` therefore also receives instants slightly before the frame, and slightly negative ones for the first. 8 is enough for a draft; 16 to 32 for a clean whip pan on fast moves (at 8, a move of 200 px per frame shows steps).
- No real-time CSS animation, no `Date.now()`, no unseeded `Math.random()`: otherwise two renders differ and the sub-frames correspond to nothing.
- Output in BT.709 video range (conversion done by the engine): the colors measured by `capy pick` on the render must land on those of the blueprint within ± 3 levels.
- `<video>` elements cannot be positioned reliably frame by frame: for an embedded medium, prefer an image sequence or a canvas drawing driven by *t*.
- Measured speed: ≈ 80 captures per second on 3 pages in parallel (1080p); a render of 532 frames at 16 sub-frames takes 2 to 3 minutes.

## 4. Fonts, embedded media, sound

**Fonts.** `capy font` gives the closest free font for each role; `capy fonts-fetch` installs them in `~/.cache/vre/fonts`. Copy the chosen files into `fonts/` and load them with `@font-face`. The original font is often commercial: the reproduction therefore matches each text on **the measured cap height and box width**, not on a point size.

**Embedded media.** Photos and generated videos cannot be remade identically. The blueprint describes them (subject, framing, dominant colors, motion); the reproduction replaces them with substitutes. The most faithful: `capy media` generates locally one image per medium from its description (write the prompts in English, from the media table of the blueprint), which the page animates with a slow move and a slight zoom. Failing that, drawings. What is judged: their place, their size, their moment of appearance, their colors. If the user owns the original media or wants their own, they are dropped in place of the substitutes.

**Sound.** `capy cues` draws an editable cue sheet from the analysis (`audio_cues.json`: grid, tracks, automation, timestamped sound effects); `capy synth` plays it locally. After studying the picture, retouch the cue sheet: add the sound effects that the picture calls for (a click on each click), check that each strong event of the picture has its sound accent. The result has the structure, the tempo, the key and the sync points of the original, not its timbre: say so. A voice is remade with the user's speech synthesis tool from the transcribed text and its word-by-word timestamps.

## 5. Measuring fidelity and correcting the blueprint

`capy compare <analysis> <reproduction.mp4>` analyzes the reproduction with the same tools as the original and compares:

| Dimension | What is compared | Reading |
|---|---|---|
| format | size, frame rate, duration | must be exact |
| structure | cuts and transitions at the same frames (± 3) | a missing boundary = a transition forgotten in the blueprint |
| visual rhythm | activity curve frame by frame, with the best offset | a non-zero offset = global timing to correct |
| camera | zoom and translation curves | low correlation = trajectory badly reproduced or badly described |
| color | palette, accent, background, mean color per frame | ΔE ≈ 2 barely visible, 10 clearly different |
| layout | where the masses and the shapes are, frame by frame, and per segment | spots the least faithful segments |
| text | texts found, appearance gap, size, position, color | |
| sound | level, tempo, key, attacks, events | |

**A good score does not prove a faithful reproduction.** On the trial video, a reproduction scored 93.9 — masses at 0.95, motion at 0.94 — had permanent halos where the original has only flashes, twice too many threads in its constellation, an almost fixed background where two bands sweep the screen. The masses were right; the glows, the backgrounds and the small objects were not, and the thumbnails of the sheets did not show it. Before concluding, always:

1. read the **exhaustive check** of `compare` (frame by frame, motion, share of colored pixels second by second, waveform);
2. look at `details_full_resolution_*.png` and `least_faithful_frames.png`;
3. have `all_frames_*.png` (`compare --all-frames`) reviewed by a fresh agent, with the brief to list the gaps without indulgence;
4. for each gap, **measure the original** (`glow`, `bands`, `zoom`, `blobs`, `watch`) and correct the blueprint with numbers — never "a little less glow".

The overall score is **indicative**. Substitute media lower "layout" without the reproduction being unfaithful; conversely, a decent score can hide a missed key moment. The `side_by_side_*.png` sheets and the `side_by_side.mp4` video (original on top, reproduction below) prevail. In the report, give the score, the main gaps and their cause.

**Motion and sound are judged in playback, by the person.** `capy review <analysis folder> <reproduction.mp4> --label REPRODUCTION --open` prepares their judgment: the original and the reproduction side by side, synchronized; each motion gap to click and play in a loop, in slow motion; their remarks dated to the frame, to copy and hand back to you (`references/tools.md`, § 10). Review each round in the same folder: the table of passes builds itself. To look at specific frames of a render without analyzing it, `capy stills`.

## 6. Precautions

- A reproduction is for **understanding and learning**. It takes over the brand, the texts and the logo of a third party: it is not published as is. For public use, apply the recipe (see `references/analysis-grid.md`, § 8) to your own brand, your own texts, your own media.
- Never present the reproduction as the original nor as a creation of the third party.
- The original music is not reused: the resynthesis or music for which the user has the rights.

## Sources

- Playwright, page screenshot: https://playwright.dev/docs/api/class-page#page-screenshot
- ffmpeg, `tmix` (average of sub-frames) and `scale` (color ranges and matrices) filters: https://ffmpeg.org/ffmpeg-filters.html
