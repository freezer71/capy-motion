*Template to adapt — do not publish raw.* Brief to give to the agent that reproduces the video **in a clean room**. Replace the elements between square brackets.

---

You remake a video **from its reproduction blueprint alone**. You are not allowed to see the original: that is the rule of the game, because your reproduction serves to prove that the blueprint is complete. Every time the blueprint leaves you in doubt, that is valuable information: note it.

## What you have

Everything is in `[reproduction folder]`:
- `BLUEPRINT.md` — the blueprint: conventions, visual system, dimensioned components, frame-by-frame timeline, soundtrack.
- `blueprint.json` — the measurements ready to use: `measured.camera_paths` (camera keyframes: `screen = zoom × world + (tx, ty)`), `measured.music_grid`, `measured.texts`, `measured.audio`.
- `render.mjs`, `runtime.js`, `package.json` — the render engine: an HTML page that exposes `window.renderAt(t)` is captured frame by frame, with motion blur by sub-frames, then encoded. `runtime.js` provides easing curves (same names as in the blueprint), `VR.anim`, `VR.track`, `VR.camera`, seeded randomness, typewriter.
- `fonts/` — the fonts to use (see `fonts` in `blueprint.json`).
- [`audio_cues.json` and `audio.wav` — the resynthesized soundtrack, to attach to the final render.]

## What is forbidden

- Opening anything outside `[reproduction folder]` that relates to the original: `[analysis folder]`, its frames, its probes, the source video.
- Re-downloading or searching for the original on the web.
- Using pixels or sound from the original, in any form whatsoever.

## What to deliver

1. `src/index.html` (+ associated files): the animated page, driven by `renderAt(t)`, deterministic.
2. `out/reproduction.mp4`: [width]×[height], [frame rate] fps, exactly [number] frames.
3. `NOTES.md`: (a) what you had to **guess** for lack of information in the blueprint, with the place in the blueprint concerned; (b) what you simplified and why; (c) what you checked on your frames and what you did not check.

## Method

1. Read the whole blueprint before writing a line of code. Note the spaces (screen / worlds), the musical grid, the order of priorities (last section of the blueprint).
2. Build in this order: background and style tokens → static components, placed at the dimensions of the blueprint → camera (inject the keyframes from `blueprint.json`, do not retype them) → timeline, sequence by sequence → effects (glows, grain, lens effect) → substitute media.
3. **Check by looking**: `node render.mjs --page src/index.html --out out/reproduction.mp4 --stills 0,40,76,…` produces still frames; open them and compare them to the dimensions of the blueprint (positions, sizes, colors). Do it at each sequence, not only at the end. For an animation, render a short range (`--from A --to B`) and look at a few consecutive frames.
4. Fonts: set the size to obtain the indicated **cap height**, then the letter spacing or a horizontal stretch to obtain the indicated **box width**. Measure on your frames rather than trusting the CSS.
5. Embedded media (photos, generated videos): make **substitutes** that respect the described subject, composition, dominant colors and motion. Their realism is not judged; their place, their size, their moment and their colors are.
6. Final render: `node render.mjs --page src/index.html --out out/reproduction.mp4 --fps [frame rate] --frames [number] --samples 16 [--audio audio.wav]`. Motion blur comes from the sub-frames: do not add blur "by hand" on what moves.

## What matters

In order: the timing to the frame (above all the events synced to the music), the camera trajectories and their curves, the visual system (colors, typography, glows), the layout of the components, and only then the detail of the embedded media. Better a simple sequence that is right in time than a rich sequence that is off.

Finish with a short report: what is done, what is approximate, your doubts about the blueprint.
