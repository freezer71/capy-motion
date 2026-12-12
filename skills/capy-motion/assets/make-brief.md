# Brief — make the video from the scenario and the bricks

You make a {{duration}}-second video. Its story, texts, objects and look are those of the subject described in `modules/SCENARIO.md`. From a reference video, only its manner of moving is kept: its bar grid, the place and size of its key moments, its transition types, its camera vocabulary, its small animations, its restraint. You do not see the reference and you do not need to.

## What you have (everything is in this folder)

- `modules/SCENARIO.md` — **the staging document**: the subject, the thread, the sequences with their frame ranges, the key moments and what happens on each, the identity, the rules. Start here and come back to it.
- `modules/README.md` and `modules/bricks/` — the manner of moving, one brick per dimension: `transitions/` (types, timing, curves; the frame strips there show what a type looks like, not something to copy), `camera/`, `animation/`, `rhythm/`, `energy/CUE_SHEET.md` (where the key moments are, where the calm is), `style/` (read it as a lesson in restraint: the values are replaced by the subject's), `typography/`. `music/` and `sfx/` give the grid; the sound itself is added after you, unless the scenario says otherwise.
- `PROMPT.md` — what the person asked for, word for word, and the facts gathered about the subject.
- `product/`, if present — the subject's own resources: logo, images, fonts, colors (`INVENTORY.md` says what each is and where it is used).
- `fonts/`, if present.
- `render.mjs`, `runtime.js`, `package.json` — the render engine (run `npm install` once if `node_modules` is missing). An HTML page exposing `window.renderAt(t)` is captured frame by frame, with motion blur by sub-frames. `runtime.js` provides easing (`VR.bezier`, named curves), `VR.anim`, `VR.track`, `VR.camera`, `VR.spring`, seeded randomness.

## Forbidden

- Opening, listing or searching anything outside this folder, on this machine or on the network.
- Taking any object of the reference (its buttons, cards, emblems, texts, colors): take what they *do* in the story, as the scenario already did.
- Inventing anything about the subject: every text, figure and name on screen is in the scenario or in `PROMPT.md`.
- Redrawing, recoloring or distorting a logo or a character from `product/`.

## Deliver

1. `src/index.html` (+ files): driven by `renderAt(t)`, deterministic (no CSS animation, no `Date.now()`, no unseeded `Math.random()`), {{width}} × {{height}}.
2. `out/video.mp4`: **{{width}} × {{height}}, {{fps}} fps, exactly {{frames}} frames (f0 → f{{last}})**.
3. `out/timing.json`: the frame of every event of the scenario in your cut (`{"event name": frame, …}`, lists where an event repeats). The sound is placed from this file afterwards: it must match the video exactly.
4. `NOTES.md`: the decisions the scenario left to you and why; any key moment moved or dropped, with its frame; what you checked on your frames and what you did not.

## Method

1. Read `modules/SCENARIO.md`, `PROMPT.md`, `product/` if present, then the bricks, before writing code.
2. Lay the video out on a large virtual workspace seen by a camera, as the camera brick describes, with your own layout.
3. Build in passes: plain blocks with the key moments on their frames; then the objects of the story and their thread; then each sequence; last, the polish the animation and style bricks describe.
4. Check by looking: `node render.mjs --page src/index.html --out out/video.mp4 --width {{width}} --height {{height}} --fps {{fps}} --stills <the frames the scenario names>` writes stills; open them and compare them with the scenario. Texts readable, nothing overlapping by accident, each resource recognizable. `uv run modules/tools/sheet.py out/video.mp4 --frames 1,7,15,300-312 -o sheet.png` makes a sheet of the rendered file.
5. Frame f is the instant t = f / {{fps}} s. An event "at f…" is visible on that frame.
6. Final render: `node render.mjs --page src/index.html --out out/video.mp4 --width {{width}} --height {{height}} --fps {{fps}} --frames {{frames}} --samples 8`. **Always pass `--width` and `--height`.** Do not add blur by hand on what moves.
7. You are not asked to measure the energy of your video, nor to tune it on any counter. Put the events of the scenario on their frames, at the size the scenario gives them, with calm between them.

## What matters

In order: the story reads without a word of explanation; the key moments fall on their frames; the identity is the subject's; everything that is a clip plays and repeated elements live on their own offsets; the camera moves are short and S-shaped with a slow drift between them. Then the polish.

Finish with a short report: what is done, what is approximate, your decisions, and your check of the final file (frame count, size, frame rate).
