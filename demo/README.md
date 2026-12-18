# Demo: a whole film taken apart, then remade from the description alone

![The original on the left, the reproduction on the right](../showcase/remake.gif)

**Source video.** "Abstract Motion graphics" by I-Cheng Lee (2012), licensed [CC BY 3.0](https://creativecommons.org/licenses/by/3.0), from [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Abstract_Motion_graphics.webm). The whole film is used: 930 frames, 31 seconds, scaled down for the pictures on this page. The reproduction is an adaptation made from a written description of the film.

Nobody who drew the right-hand side ever saw the left-hand side.

## How it was made

1. **Analysis.** Three agents (Claude Opus 5.5), one per third of the film, followed the skill's instructions: extraction, frame-by-frame study, reproduction blueprint. 58 minutes of agent time in all, 321 tool calls.
2. **Reproduction.** Three other agents (Claude Opus 5.5), one after the other, remade the film from the three blueprints alone. Strict clean room: no frame, no crop and no asset from the original, only the blueprint files and the render engine. 41 minutes, 181 tool calls, none of them outside the clean-room folder.
3. **Comparison.** `capy compare`, the skill's own tool, on the two files.

This is a **first pass**: nobody corrected a blueprint and nobody retouched the reproduction. The six agents used about $33 of model usage at API prices (22.50 for the analysis, 10.50 for the reproduction).

## What was measured

![Four series measured frame by frame](measured.png)

The blueprints hold the film as numbers. A few of them:

| In the film | In the blueprint |
|---|---|
| a lattice of tiles | 15 tiles in 9 designs, each with its cell, its birth frame and its exit frame |
| a ring of ticks that bursts and collapses | 24 ticks, one every 15°; the collapse is the burst played backwards, frame for frame |
| a starburst | 15 rays, 12° wide every 24°, turning 0.235° per frame |
| a fan of rays that sweeps the screen | 26 rays, 4.3° wide every 13.846°, turning 1.576° per frame |
| a network of lines and dots | 32 lines and 15 dots, each with its angle and the frame it appears on |
| a tunnel of squares | 17 squares with their size on every frame, one shared angle, a stroke 0.14 times their half-width |
| triangles that unfold like paper | ten folds on one 10-frame curve, with their start frames |
| the last move | a 90° turn with a 3° overshoot, then the opening's fold played backwards |

Two findings the tools could not give on their own, and that the agents had to establish by measurement: there is **no camera** anywhere in this film (the "zoom" through the tunnel is 17 shapes growing at different rates, which a zoom cannot do), and every shape **darkens with its distance from the center** by the same law as the background.

## The numbers

From [`COMPARE.md`](COMPARE.md), written by `capy compare`:

| Dimension | Score | What was measured |
|---|---|---|
| format | 100.0 | 1280 × 720 at 29.97 fps, 31.03 s, same as the original |
| visual rhythm | 98.8 | the activity curves correlate at 0.99, with no lag |
| color | 97.2 | palette ΔE 0.4, accent ΔE 0.5, mean color per frame ΔE 0.4 |
| layout | 89.8 | masses 0.97, shapes 0.82, SSIM 0.92 |
| motion, frame by frame | — | same place at the same time: median correlation 0.97 over the 596 moving frames; under 0.3 on 15 of them |

The tool also prints an overall 94.8 out of 100. Read it with care: its "structure" score counts four cuts that do not exist (the tool mistakes sudden moves for cuts, in both films alike), and its "camera" score measures a camera this film does not have.

## What came through

![Twelve moments, original and reproduction](pairs.jpg)

- **The picture system**: the two inks, the background gradient, the darkening of every shape with its distance from the center. The reproduction's palette is within ΔE 0.4 of the original's.
- **The counts and the geometry** of every figure: tiles, ticks, rays, lines, dots, squares, folds. Each is where it should be.
- **The timing**: over the whole film the two activity curves correlate at 0.99, and things are in the same place at the same time on most moving frames.
- **The rotations**: the two ray systems at their measured speeds, the tunnel's shared angle frame by frame, the last 90° turn with its overshoot.
- **Motion blur**, which comes from the render engine's sub-frames.

## What did not

![The twelve least faithful frames, picked by the tool](least-faithful-frames.jpg)

- **The magenta tunnel (f537 to f596).** Its soft outlines were measured along one axis only, and their earlier positions were extrapolated. They are the wrong size on most of these frames: seven of the twelve worst frames fall between f537 and f588.
- **Hatching out of phase.** The big hatched fields have stripes of the measured period and slope, but they sit 2 to 3 px off the original's. For thin stripes that is enough to make the tool's shape score collapse (f826 to f851).
- **How things leave.** In the opening, the curve of only one of the 14 tile exits was measured; the other 13 were guessed.
- **Opacity.** Tiles and lines that turn pale or fade were seen, not measured.
- **In-between shapes.** A tile turning into a square, the curved front of a paper fold, the meniscus of a liquid fill: described by eye, drawn approximately.
- **A flood of discs.** Their sizes were chosen to cover the screen at the right frames; their layout is not the original's.
- **Small things**: a fast dash too pale (f241), a field that shrinks a few frames late (f588), a leftover line on one frame (f893).

Each reproducing agent lists everything it had to guess: [part 1](REPRODUCER-NOTES-part1.md), [part 2](REPRODUCER-NOTES-part2.md), [part 3](REPRODUCER-NOTES-part3.md).

## What the tools got wrong on this film

The analysis agents worked around these with other commands and small scripts of their own, but they are real defects:

- `capy motion` reported a shaky camera, zooms up to ×114 and rotations. There is no camera: the shapes move, the background is fixed.
- `capy shots` reported hard cuts where shapes move fast. The film is one continuous take.
- `capy color` reported no darkening of the edges, on a film whose background is a strong radial gradient.
- `capy align`, the tool meant to settle camera questions, gave a meaningless answer or none on these nearly empty frames.
- `capy tableaux` picked frames in the middle of a move as "held" frames, and missed real ones.
- `capy pieces` inherited the false camera and gave wrong exit verdicts.
- No command gives the angle of a radial figure frame by frame; the agents wrote their own.
- `capy audio` fails on a file without sound, and `capy all` still exits as a success.

## What this demo does not show

- **Sound.** The source file has no audio track, so nothing here tests the music and sound-effect analysis.
- **Text and fonts.** The film has none.
- **Filmed or generated footage, characters, long videos.** This is 31 seconds of flat geometric animation, the kind of picture this method handles best.

## Files

| File | What it is |
|---|---|
| [`BLUEPRINT.md`](BLUEPRINT.md), [`BLUEPRINT-part2.md`](BLUEPRINT-part2.md), [`BLUEPRINT-part3.md`](BLUEPRINT-part3.md) | the reproduction blueprints written by the analysis agents (f0 to f263, f264 to f600, f600 to f929) |
| [`blueprint.json`](blueprint.json), [`blueprint-part2.json`](blueprint-part2.json), [`blueprint-part3.json`](blueprint-part3.json) | the same data, ready to use |
| [`ANALYSIS.md`](ANALYSIS.md) | the short analysis of the opening |
| [`REPRODUCER-NOTES-part1.md`](REPRODUCER-NOTES-part1.md), [`-part2`](REPRODUCER-NOTES-part2.md), [`-part3`](REPRODUCER-NOTES-part3.md) | what each reproducing agent guessed, simplified and checked |
| [`COMPARE.md`](COMPARE.md) | the comparison report |
| `../showcase/remake.gif`, `pairs.jpg`, `least-faithful-frames.jpg` | pictures of this page; they contain frames of the original, © I-Cheng Lee, CC BY 3.0 |
| `measured.png` | four series taken from the blueprints |
