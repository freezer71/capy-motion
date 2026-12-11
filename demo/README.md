# Demo: one video taken apart, then remade from the description alone

![The original on the left, the reproduction on the right](side-by-side.gif)

**Source video.** "Abstract Motion graphics" by I-Cheng Lee (2012), licensed [CC BY 3.0](https://creativecommons.org/licenses/by/3.0), from [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Abstract_Motion_graphics.webm). This demo uses the first 264 frames (8.8 s) of that file, scaled down for the pictures on this page. The reproduction is an adaptation made from a written description of that excerpt.

## How it was made

1. **Analysis.** An agent (Claude Opus 5.5) followed the skill's instructions on the excerpt: extraction, frame-by-frame study, reproduction blueprint. 19 minutes, 114 tool calls.
2. **Reproduction.** A second agent (Claude Opus 5.5) that never saw the video remade it from the blueprint alone. Strict clean room: no frame, no crop and no asset from the original, only [`BLUEPRINT.md`](BLUEPRINT.md), [`blueprint.json`](blueprint.json) and the render engine. 9 minutes, 44 tool calls, none of them outside its folder.
3. **Comparison.** `vre compare`, the skill's own tool, on the two files.

This is a **first pass**: nobody corrected the blueprint and nobody retouched the reproduction. The two agents used about $9.50 of model usage at API prices (7.00 for the analysis, 2.50 for the reproduction).

## The numbers

From [`COMPARE.md`](COMPARE.md), written by `vre compare`:

| Dimension | Score | What was measured |
|---|---|---|
| format | 100.0 | 1280 × 720 at 29.97 fps, 8.81 s, same as the original |
| visual rhythm | 90.8 | the activity curves correlate at 0.91, with no lag |
| color | 96.3 | palette ΔE 0.9, accent ΔE 0.7, mean color per frame ΔE 0.3 |
| layout | 94.8 | masses 0.97, shapes 0.93, SSIM 0.91 |
| motion, frame by frame | — | same place at the same time: median correlation 0.80 over the 160 moving frames; under 0.3 on 12 of them |

The tool also prints an overall 96.2 out of 100. Read it with care: it counts two dimensions that had nothing to measure here (no cuts, no on-screen text), and one that measures a camera this video does not have.

## What came through

![Six moments, original and reproduction](pairs.jpg)

- **The picture system**: the two inks, the background gradient, and the rule that every shape darkens with its distance from the center. All three were measured, and the reproduction's palette is within ΔE 0.9 of the original's.
- **The geometry**: the row of five diamonds, the 45° lattice of 15 tiles, the nine tile designs with their bands and hatching, all rebuilt from numbers.
- **The timing of the main moves**: the ten folds with their overshoot, the pop-ins, the bar's two ends frame by frame, the dash, the target's radii.
- **Motion blur**, which comes from the render engine's sub-frames.

## What did not

![The twelve least faithful frames, picked by the tool](least-faithful-frames.jpg)

- **How the tiles leave.** The blueprint had the order and the frames of the 14 exits, but the curve of only one. The other 13 were guessed, so for a few frames a tile is not where it should be (f145 to f167).
- **Opacity.** Three tiles turn pale or fade while they move. This was seen but not measured, and the reproduction gets it wrong.
- **In-between shapes.** The tile that turns into a square (f158 to f170) was described by eye: the outline is too thin at f167.
- **Lighting during a fold.** The original shades a triangle while it folds; the reproduction only lightens it.
- **Small things**: the first fold starts one frame early, and the fast dash at f241 is too pale.

The reproducing agent lists everything it had to guess in [`REPRODUCER-NOTES.md`](REPRODUCER-NOTES.md).

## What the tools got wrong on this video

The analysis agent worked around these with other commands, but they are real defects:

- `vre motion` reported a shaky camera and two zooms. There is no camera: the shapes move, the background is fixed.
- `vre color` reported no darkening of the edges, on a video with a strong radial gradient.
- `vre tableaux` picked frames in the middle of a move as "held" frames, and missed three real ones.
- `vre pieces` inherited the false camera and gave wrong exit verdicts.
- `vre audio` fails on a file without sound, and `vre all` still exits as a success.

## What this demo does not show

- **Sound.** The source file has no audio track, so nothing here tests the music and sound-effect analysis.
- **Text and fonts.** The video has none.
- **Filmed or generated footage, characters, long videos.** This is eight seconds of flat geometric animation, the kind of picture this method handles best.

## Files

| File | What it is |
|---|---|
| [`BLUEPRINT.md`](BLUEPRINT.md), [`blueprint.json`](blueprint.json) | the reproduction blueprint written by the analysis agent |
| [`ANALYSIS.md`](ANALYSIS.md) | its short analysis |
| [`REPRODUCER-NOTES.md`](REPRODUCER-NOTES.md) | what the reproducing agent guessed, simplified and checked |
| [`COMPARE.md`](COMPARE.md) | the comparison report |
| `side-by-side.gif`, `pairs.jpg`, `least-faithful-frames.jpg` | the pictures of this page; they contain frames of the original, © I-Cheng Lee, CC BY 3.0 |
