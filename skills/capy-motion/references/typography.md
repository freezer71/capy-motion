# Typography: reading the text in a video and identifying a font

This document explains what `capy text`, `capy ocr`, `capy font` and `capy fonts-fetch` measure, how to read their outputs, and what they must not be made to say. `capy` stands for the launcher `scripts/capy.sh`, `D` for the analysis folder. Table of all the commands: `references/tools.md`; words to describe a text animation: `references/vocabulary.md`.

Three ideas to keep in mind:

- **Text is measured on its ink**, not on the OCR box. The OCR box overflows the letters: 1.15 to 1.45 times the cap height on the test videos, and 568 px wide for 539 px of ink on the title of the synthetic video. All the sizes and positions in `data/text.json` are those of the ink pixels.
- **A measured entry is a hypothesis with numbers**, not a finding. It is confirmed on the frame strip saved next to it.
- **A font found is "the closest available"** on this machine. It is an identification only if the score is high and the gap to the next family is clear.

## Contents

1. The four commands
2. Reading `data/text.json`
3. Reading a measured entry or exit
4. Identifying a font
5. Reproducing a text size: cap height and box width
6. Known limits
7. Verified

## 1. The four commands

| Command | Role | Outputs |
|---|---|---|
| `capy text D` | Tracks all the text over time and measures it | `D/data/text.json`, `D/viz/text_timeline.png`, `D/frames/text/tNN.png` (crop of each track), `tNN_enter.png` and `tNN_exit.png` (frame strips of the entry and the exit), `D/data/text_ocr.json` (cache of the readings) |
| `capy ocr D --t f500 [--crop x,y,w,h]` | Reads a frame or an area, once | table on screen: text, line box, measured cap height, confidence, color; with `--save`, annotated image and JSON in `D/probes/` |
| `capy font D --track t05` or `--t f40 --box x,y,w,h` | Ranks the available fonts by similarity with a line of text, and describes it with measurements independent of any font | summary on screen, `D/probes/font_<label>.png` (comparison sheet) and `.json` |
| `capy fonts-fetch` | Downloads a set of free fonts for comparison | `~/.cache/vre/fonts` (79 families, ≈ 40 MB), index in `~/.cache/vre/font_index.json` |

### `capy text`

Four stages: a coarse pass (OCR of the whole frame every ≈ 1/6 s), a refinement (re-reading every frame where something changes, then an enlarged re-reading of a track's area when the OCR missed it), the measurements on the pixels, the synthesis. The readings are kept in `data/text_ocr.json`: a rerun only redoes the measurements. Run `capy shots` first: with `data/shots.json`, each entry knows whether it falls on a cut or inside a global transition.

Useful options:

- `--from`, `--to`: restrict to a range (`12.5`, `0:12.5` or `f300`).
- `--min-height PX`: OCR box height a track must reach to be kept. Default: 1.5% of the frame height, at least 12 px (16 px in 1080p). Lower it if a small text matters, knowing that its measurements will be coarse.
- `--step N`: step of the coarse pass; `--no-refine`: stop there (fast, bounds within ± one step).
- `--max-gap N`: maximum gap, in frames, for joining two readings of the same text (default 0.5 s).
- `--fresh`: ignore the reading cache. `--no-strips`: do not write the frame strips.
- `--engine vision|tesseract`, `--lang en-US,fr-FR`, `--correction` (dictionary correction, off by default: an interface label is not prose).

### `capy ocr`

To answer "what is written here?" or to re-read a text that `capy text` ignored. Without `--crop`, the whole frame is read full-frame, then in two overlapping bands (Vision sometimes misses a thin isolated line in full frame). With `--crop`, the area is enlarged before reading (× 1 to 4, or `--scale`): this is the way to read tiny text. The boxes shown are the OCR's; the `h.cap` column is the cap height measured on the ink.

### `capy font` and `capy fonts-fetch`

See section 4.

## 2. Reading `data/text.json`

The file contains `meta` (settings and conventions), `tracks`, `styles`, `repeated` and `ignored`.

Conventions, restated in `meta.conventions`:

- frames are numbered from 0; `first_frame` and `last_frame` are **inclusive**; `t0 = first_frame / fps`, `t1 = (last_frame + 1) / fps` (end of the last frame);
- coordinates are in video pixels, **origin at the top left**; `box_norm` gives the same in fractions of the frame.

### A track

A track (`t01`, `t02`…) is a single inscription followed over time, even if it moves, grows or changes content. A line in two colors gives two tracks ("100%" in green and "CASHBACK" in white), linked by `same_line` and `line_text`.

| Field | Meaning |
|---|---|
| `text` | most stable content; if it changes, `kind` (`counter`, `fast counter`, `changing content`) and `states` (each content with its frames) |
| `first_frame`, `last_frame` | first and last frame where the text leaves a **visible** trace: start of the entry, end of the exit |
| `first_read_frame`, `last_read_frame` | first and last frame **readable by the OCR**; the gap with the previous ones is the part of the animation where the text is not yet readable |
| `box` | median ink box during the held phase: the letters alone, without the font's sidebearings or the card that carries the text |
| `cap_height_px`, `cap_height_pct` | cap height (baseline → top of the capitals), in pixels and in % of the frame height; `cap_height_range_px`: its bounds during the held phase (a camera zoom widens it) |
| `cap_basis` | where this height comes from. `capitals` or `digits`: measured letter by letter, reliable. `top of the ink (capitals or ascenders)`: letters that cannot be separated, height of the dense band. `… (estimate)`: derived from the ascenders or from the x-height. `OCR box ÷ 1.5 (measurement impossible)`: measurement impossible, order of magnitude only |
| `x_height_ratio` | x-height ÷ cap height, when the text has measurable lowercase letters |
| `color`, `background` | ink color (the pixels farthest from the background, so that anti-aliasing does not lighten it) and background color inside the box; `contrast_ratio` (WCAG), `polarity` |
| `weight` | `stroke_ratio` = stem thickness ÷ cap height, translated into `class` and `value` (100 to 900). This is an **apparent** weight: within ± one class depending on the family |
| `case`, `slant_deg`, `letter_gap_ratio` | case; slant of the stems (0 = upright, 8 to 14 = italic); median gap between letters ÷ cap height |
| `enter`, `exit` | measured entry and exit: section 3 |
| `motion` | `static`, amplitude of the movement (`travel_px`) and of the scale (`scale_range`) during the held phase |
| `path` | one row per frame: `[frame, x, y, w, h, opacity]`, the ink box measured at each frame (to plot a trajectory) |
| `best_frame`, `crop`, `crop_box` | reference frame of the measurements (sharp, text at full color); saved crop, deliberately wide to show the context |
| `align`, `block`, `same_line` | alignment (`left`, `center`, `right`, `undetermined`) and its justification (`align_basis`), block of lines the track belongs to |
| `style` | reference to `styles` |
| `confidence`, `read_stability`, `read_coverage` | OCR confidence weighted by the stability of the readings; share of identical readings; share of the track's frames where the text was read |
| `notes`, `occlusions`, `icon`, `spans`, `angle_deg`, `clipped_by_edge` | everything that makes the track less certain or special: read them before using its numbers |

### `styles`, `repeated`, `ignored`

- `styles` groups the tracks with the same size (within × 1.6, because the on-screen size depends on the framing), same case, same weight (± 100) and same colors: this is the video's **type system**. `role` comes from the cap height in % of the frame (≥ 8% main title, ≥ 4% title, ≥ 2.4% subtitle, ≥ 1.3% label, below that small text).
- `repeated`: thumbnail copies of a text already tracked in large (repeated cards seen from afar), counted but not detailed.
- `ignored.counts` says what was discarded and why (transients seen for fewer than 3 frames, tracks too small, unstable readings, symbols…); `ignored.small_text_samples` lists the small texts read most often. **Always read this section**: a text missing from `tracks` is not necessarily missing from the video.

## 3. Reading a measured entry or exit

Around each track, from 0.5 s before its first reading to 0.5 s after the last, the tool measures at each frame an "ink map" of the area (0 = background, 1 = text color) and derives six series from it, stored in `enter.measures` and `exit.measures` (`opacity`, `ink`, `sharpness` and `scale` equal 1 in the held state):

| Series | What it follows | What it gives away |
|---|---|---|
| `opacity` | peak value of the map | a fade: it rises in a ramp |
| `ink` | amount of ink | a fade (it rises with `opacity`); a halo (it goes above 1) |
| `sharpness` | steepness of the edges | a blur: it collapses while `ink` stays |
| `dx`, `dy` | center of the ink, in px relative to the held position | a slide |
| `scale` | size of the ink box | a change of scale |
| `chars` | number of characters read | progressive writing |

The classification follows from them:

| `type` | Component (`components`) | Rule |
|---|---|---|
| `typewriter`, `word-by-word` | `reveal`: `unit`, `chars_per_frame`, `steps` (frame, characters read) | the text read gets longer; by word if each step falls on a space |
| `mask-wipe` | `wipe`: `direction`, starting width or height | the box grows from one side, the other edge does not move, with no blur or fade |
| `slide-left`, `-right`, `-up`, `-down` | `slide`: `dx`, `dy`, `distance_px`, `distance_cap` | movement of at least 0.35 cap height (at least 8 px); the direction is that of the on-screen movement |
| `scale` | `scale`: `from`, `to`, `direction` | change of size of at least 10% (25% if the entry also includes a blur or a halo) |
| `blur-in`, `blur-out` | `blur`: `sharpness_min` | sharpness below 0.65 during the animation |
| `fade` | `fade`: `opacity_start`, `frames` | starting opacity below 0.7 and ink below 0.75, over at least 2 frames |
| `glow` | `glow`: `ink_max` | much more ink than the area of the text, edges still sharp |
| `cut` | none | appearance or disappearance from one frame to the next |
| `already present`, `still present` | none | visible from the first or up to the last analyzed frame |

`type` is the highest component in this order; `also` lists the ones playing at the same time (`slide-up` + `blur-in` + `fade` is a common entry). `start_frame` and `settled_frame` bound the entry (`start_frame` and `end_frame` for the exit), `duration_frames` is the gap between them. `easing` gives the easing curve of the dominant component when the animation lasts 3 frames or more.

Two details that change the reading:

- `cause: "camera"` on a `slide` or a `scale` means that the other texts present make the same movement: it is the camera, or the whole group, that moves. Do not animate it on this text alone. The same goes for `global_transition` (a whip pan or a zoom of the whole frame) and `shot_cut` (the entry falls on a cut).
- `confidence` starts at 0.85 and drops with each doubt, explained in `notes`: area already busy with an element of the same color (− 0.2), text that never settles in the window (− 0.2), trace visible up to the edge of the measurement window (− 0.25), text readable only long after its first trace (− 0.1), track shorter than 6 frames (− 0.15). Below 0.5, `first_frame` and `last_frame` fall back on the frames read by the OCR.

### Why confirm on the frame strip

The classification applies thresholds to noisy series. Three traps actually happened on the test videos:

- the first frame of a fade shows only part of the text: the box there is partial, hence a false scale (`scale.from` of 0.44 when the whole group goes from 0.65 to 1);
- a duration depends on the "held" threshold: a text still drifting slowly with the camera can be declared held 6 frames earlier or later;
- an element passing in front of the text (cursor, reflection, button being pressed) makes `opacity` drop in the middle of the held phase, without it being an exit.

So open `frames/text/tNN_enter.png` (the frames of the entry, with "start" and "held" marked) and check the type, the direction and both bounds. For more frames or a wider area: `capy strip D --from f10 --to f26 --crop x,y,w,h`. If the strip contradicts the measurement, the strip is right; note it in the blueprint.

## 4. Identifying a font

### Approach

1. **`capy fonts-fetch`**, once per machine. Without it, the comparison sees only the system fonts. It downloads 79 free families from the `google/fonts` repository (set `motion`: display and motion design; set `ui`: interface and body text; `--set` to take only one, `--dry-run` to see the list). It is a network action, announced on screen. Your own fonts: `--fonts-dir folder` on `capy font`.
2. **Choose one line per style** in `styles`: the largest, the longest, on a held, sharp frame. The more different letters there are, the better the comparison discriminates; three digits are not enough.
3. **`capy font D --track tNN`**. The command takes the track's text and its ink box, widened by 15% of its height, on a frame of the held phase (it shows the frame and the area chosen). To force the moment: `--track tNN --t f40`.
4. By hand, when there is no track: `capy font D --t f40 --box x,y,w,h --text "CASHBACK"`. The area must contain **a single line**, cropped tight to the letters with a background margin of about 10 to 15% of the height, and nothing else: anything that does not have the background color counts as ink, whatever its hue. Give `--text`: one misread letter skews the whole comparison.

Why a tight crop: the comparison overlays silhouettes. A card edge, a glow, a second line or a neighbor of another color enter the silhouette and make it unrecognizable. On the test video, the same word scored 21 on a wide crop ("measured" cap height 237 px) and 91 on its ink box (150 px).

### What the comparison does

The crop becomes a silhouette scaled to a fixed height. Each available font renders the same text at the same ink height, with the letter-spacing that gives the same total width (a video almost always tightens or loosens its titles); variable fonts are explored in weight, width and optical size. Two measurements: the overlap of the silhouettes (`IoU`, from 0 to 1) and the distance between outlines (`chamf.`, more sensitive to the shape of the letters than to the weight). The **score**, out of 100, is their average, lowered slightly when an implausible letter-spacing was needed. A score of 85 is what the rest of the skill calls "0.85 similarity".

### Reading the score and the verdict

The verdict shown combines the score of the first candidate and its gap to the first candidate **of another family**:

| Score of the first | Gap to the next family | Conclusion |
|---|---|---|
| ≥ 85 | 8 points or more (the command writes "clear") | very probably the right family |
| ≥ 85 | 3 to 8 points | probably the right one; confirm on a second line of the same style |
| ≥ 85 | less than 3 points ("several families are on a par") | cousins that this text does not separate: cite them all, or redo the comparison on a line with more letters |
| 75 to 85 | | close: good substitute, not an identification |
| 62 to 75 | | the original font is probably not on this machine (commercial, or custom-drawn) |
| < 62 | | nothing looks alike: only the measurements count |

Measured examples: "CASHBACK" → Space Grotesk [wght 700] at 90.9 with a 7.0-point gap, and "100%", on the same line, → the same at 88.0 with 8.7 points: identified, by two lines. A text rendered in Inter Bold → Inter 91.1 but Inter Tight 90.5: two fonts that differ only by their sidebearings, indistinguishable once the letter-spacing is adjusted. A 31 px label → 77.3 with three families within less than one point: "the closest available", nothing more.

In the blueprint, write "closest available font: X [setting], score N, gap M" and never "the font is X" without the two numbers. Look at the sheet (`probes/font_*.png`): the original is in red, the candidate in cyan, white is what coincides. To read it: fringes of the same color all around every letter point to a different weight; differences on some letters only (the G, the R, the 2), to another family.

### Measurements independent of any font

They describe the text even when no font looks alike, and are enough to choose a substitute:

- **weight**: stem thickness ÷ cap height, translated into a class (≈ 0.12 regular, 0.15 medium, 0.18 semibold, 0.21 bold, 0.24 extrabold). The calibration, done on six families, varies by one class from one family to another: Space Grotesk 700 comes out at 0.194, straddling semibold and bold;
- **width**: width of the text relative to Helvetica (or Arial) at the same height, letter-spacing included: very condensed, condensed, normal, wide, very wide;
- **slant** of the stems in degrees; from 5° on, italics enter the comparison;
- **x-height** ÷ cap height, when there are lowercase letters; thick/thin **contrast** (vertical stems ÷ horizontal bars); **median gap between letters** ÷ cap height;
- serifs: "yes" or "no" from the best candidates only, this is not measured on the pixels.

## 5. Reproducing a text size: cap height and box width

**A text size is passed on by its cap height and its box width, never by a point size.**

Why: a font's size is the height of its em square, a convention specific to each design. At equal size, two fonts have neither the same letter height nor the same width. Capitals take up 72.75% of the size in Inter and 70% in Space Grotesk: "78 px" says nothing as long as the font is unknown, and the original font is often unknown or replaced. The cap height and the width of the ink box, on the other hand, are measured on the image and checked on the reproduction with the same tool.

To reproduce a track with a given font:

1. size = `cap_height_px` ÷ (the font's cap height ÷ its em). Both values are in the font file (`OS/2.sCapHeight` and `head.unitsPerEm`, readable with fontTools). Example: 150 px capitals in Space Grotesk → 150 ÷ 0.70 ≈ 214 px;
2. letter-spacing: the one that brings the ink width to `box.w`. `capy font` gives it for each candidate (`tracking_em` in the JSON, `lsp.` column in thousandths of an em);
3. position: align **the ink** on `box`, not the layout box. A CSS box contains the sidebearings of the first and last letters: for "HELLO VRE 42" in Inter Bold at 78 px, it is 548 px wide when the ink is 539 px, and starts 5 px before the H;
4. check: rerun `capy text` (or `capy compare`) on the render and compare `cap_height_px`, `box` and `color` with the values in the blueprint.

A multi-colored text on one line is reproduced track by track, each with its own box.

## 6. Known limits

- **Thin or small text.** Below 12 px of cap height, a stroke is one or two pixels: anti-aliasing lightens the measured color and the weight becomes approximate (the track carries a note). Below 20 px of height, `capy font` warns that the shape of the letters is no longer reliable.
- **Gradient, photo or video background.** The background is summed up by a single color, taken around the edge of the box. If the background varies under the text, part of it can pass for ink: inflated box, overestimated weight, or the note "letter-by-letter segmentation impossible". The frame-by-frame measurements remove the slow background; the reference measurement (color, cap height, weight) does not. Check the color with `capy pick` and the height on a `capy zoom`.
- **Glow, halo, drop shadow.** A glow of the text's color counts as ink as soon as it exceeds half its value: the box widens and the weight goes up. A reflection crossing the text inflated a box from 30 to 42 px on the test video; it is now discarded when it comes from outside the area, not when it starts on the text.
- **Very small texts ignored.** Readings below 0.6 × `--min-height` and tracks that do not reach `--min-height` are discarded (294 readings and 9 tracks on the test video). They are counted in `ignored`, not described. Re-read them with `capy ocr --crop`.
- **Fast-moving or blurred text.** The OCR reads it late, half of it ("CASH" for "CASHBACK"), or not at all. The start of the entry is then found from the ink trace, with lower confidence, and the box of the whip-panned frames is stretched in the direction of motion. A track read on only 3 to 5 frames has no reliable entry or exit.
- **Text on a card or a button.** Dark text on a light card set on a dark background has the same polarity as what surrounds the card. This surround is recognized as foreign (it comes from the edge of the measurement area and does not fit in the read box) and removed. By construction, this stops working if the OCR box overflows the card by more than 30% of its height or if a letter touches the edge of the card (two cases not tried); and, before the first reading, if the card moves with its text: the note "area already busy" then flags it (seen on a pill sliding with its word).
- **Neighbor of another color.** Video encoding (chroma subsampling) leaves a gray fringe around a vividly colored letter that can pass for light ink: some frames of `path` have a box widened toward the neighbor. `box`, the median of the held phase, does not suffer from it.
- **Slanted text or text in perspective.** Flagged by `angle_deg`; the box encloses the tilted line, sizes and weight are approximate, and `capy font` does not straighten the text: its score then means nothing (14 out of 100 for a word tilted by 6° on the test video). Look for the same style elsewhere, horizontal.
- **Logos and custom lettering.** The OCR reads a logotype as text and a pictogram as a changing letter (`icon` field when it was removed). Custom lettering has no font: `capy font` will answer anyway, with a middling score.
- **Commercial fonts missing.** The comparison only knows the fonts of the machine: the system ones, the 79 free families from `fonts-fetch`, your folders. A paid font will never be named. In calibration (texts rendered in a known font, then degraded), the right family comes out between 77 and 90, a cousin around 78 to 80, an unrelated family below 62: between 75 and 85, the original cannot be told apart from a cousin.
- **Non-Latin scripts**: not verified. `--lang` accepts other languages for reading, but `capy font` only indexes fonts that cover the Latin alphabet.

## 7. Verified

On the synthetic video of `capy selftest` ("HELLO VRE 42", Inter Bold 78 px, `#122200` on a lime card, linear fade from frame 10 to frame 25):

| Measurement | Truth | Measured |
|---|---|---|
| entry | fade, opacity (frame − 10) ÷ 15 | `fade`, 14 frames, from f11 (opacity 0.07) to f25, linear curve |
| ink box | x 371, width 539, height 58 | x 371, width 539, height 57 |
| cap height | 56.7 px | 56.3 px |
| color, weight | `#122200`, 700 | `#112200`, bold |
| font | Inter Bold | Inter [wght 700] at 91.1 (Inter Tight at 90.5) |

The removal of foreign ink was also tried on fabricated images: a tight pill overflowing on all four sides, a dark card with light text on a light background, a neighboring line of the same color, text cut by the edge of the frame, an OCR box overflowing 12 px outside the card. In all these cases the ink box found is exact in x and in width.

On the test video (higgsfield, 1920 × 1080, 532 frames), `capy font --track` and a crop drawn by hand at the same frame give the same ranking. Not verified: the tesseract engine (fallback outside macOS), non-Latin scripts, text set on a photo or a strong gradient.

## Sources

- Apple Vision, text recognition (`VNRecognizeTextRequest`): https://developer.apple.com/documentation/vision/vnrecognizetextrequest
- Tesseract, documentation: https://tesseract-ocr.github.io/tessdoc/
- OpenType, `OS/2` table (`sCapHeight`, `sxHeight`, `usWeightClass`): https://learn.microsoft.com/en-us/typography/opentype/spec/os2
- OpenType, registered variation axes (`wght`, `wdth`, `opsz`): https://learn.microsoft.com/en-us/typography/opentype/spec/dvaraxisreg
- W3C, CSS Fonts Module Level 4, `font-weight` (scale from 100 to 900): https://www.w3.org/TR/css-fonts-4/#font-weight-prop
- W3C, WCAG 2.2, definition of contrast ratio: https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio
- Google Fonts, repository of the free fonts: https://github.com/google/fonts
- SIL Open Font License: https://openfontlicense.org/
- fontTools, reading the tables of a font: https://fonttools.readthedocs.io/
