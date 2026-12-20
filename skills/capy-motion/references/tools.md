# The `capy` toolbox: command reference

Single entry point: `scripts/capy.sh <command> [options]` (installs its Python environment on the first call; `capy.sh <command> --help` for all the options). In this document, `capy` stands for this launcher and `D` for the analysis folder.

Common conventions:
- a **moment** is written `12.5` (seconds), `0:12.5` or `f300` (frame number, starting at 0);
- a **box** is written `x,y,width,height` in pixels of the video (or in fractions from 0 to 1);
- measurements go to `D/data/*.json`, overviews to `D/viz/` and `D/frames/`, on-demand outputs to `D/probes/`;
- standard output is a summary to read; the details are in the JSON named on the last line;
- frames are read exactly to the frame and respect the color matrix of the file (BT.709): a color read is the true one.

## Contents

1. Extract: `all`, `ingest`
2. Structure: `shots`
3. Look: `sheets`, `keyframes`, `strip`, `frame`, `zoom`, `diff`, `trail`, `stills`
4. Motion: `motion`, `campath`, `align`, `track`, `watch`, `ease`
5. Color and measurement: `color`, `pick`, `profile`, `measure`, `layout`, `regions`, `layers`, `tableaux`
6. Text: `text`, `ocr`, `font`, `fonts-fetch`
7. Sound: `audio`, `spectro`, `transcribe`, `tags`, `cues`, `synth`
8. Rhythm: `rhythm`
9. Synthesis, export and transposition: `overview`, `blueprint`, `export`, `energy`, `kit`, `cutout`
10. Fidelity and review: `compare`, `review`, `selftest`
11. Dependencies and computing time

## 1. Extract

### `capy all <url | file | D>`
Chains `ingest → shots → sheets → keyframes → motion → color → audio → text → rhythm → overview`. Each step is independent: if one fails, the others go on and the final summary says so. Steps already done are skipped, unless `--force`. `--skip text,audio`, `--only motion,color`.

### `capy ingest <url | file>`
Downloads with yt-dlp (everything it can read: X, YouTube, Instagram, TikTok…) or copies a file; probes the video; extracts the sound as 48 kHz wav; writes `D/meta.json` with the platform metadata (title, text of the post, audience). Options: `-o` root of the analyses (default `~/capy-motion/analyses`, or `$CAPY_HOME/analyses`), `--here` (in `./capy-motion/analyses` of the current folder instead), `--name`, `--workdir`, `--max-height 1080`, `--cookies-from-browser chrome` (videos that require a login).
A variable frame rate video is copied at a constant frame rate, so that "frame = time × frame rate" stays true; this is noted in `meta.json`.

## 2. Structure

### `capy shots D` → `data/shots.json`
Measures, frame by frame, the change, the histogram, the sharpness, the light; draws from them:

| Section | Meaning |
|---|---|
| `cuts` | hard cuts: a one-frame peak that affects more than 45% of the frame |
| `pops` | element that appears at once on an unchanged background (not a cut) |
| `transitions` | bursts of global change over several frames (whip pan, zoom, fade), with `motion_blur` and `contains_cut` |
| `fades`, `flashes` | black or white frames and their ramps; flashes |
| `holds`, `moves` | pauses (held frame) and intervals of motion, with their scope (`local`, `partial`, `global`) |
| `shots` | shots: what separates two cuts |
| `segments` | what separates two cuts **or** two global transitions: the useful unit in a long take |
| `stats.kind` | "edited with cuts", "continuous animation" or "little or no cutting" |
| `signals` | the per-frame curves (`diff`, `area`, `sharp`, `luma`…) |

Settings: `--cut-ratio`, `--cut-min`, `--cut-area`, `--burst-ratio`. Limit: a slow cross-fade between two similar frames can go unnoticed; look at the sheets.

## 3. Look

| Command | What it is for | Key options |
|---|---|---|
| `capy sheets D` | Contact sheets of the whole video, labeled (frame, time, segment) | `--fps 2`, `--from`, `--to`, `--cols`, `--rows` |
| `capy keyframes D` | Held frame of each segment, start, end, peak of each transition, at full resolution + sheets | |
| `capy strip D --from f66 --to f101` | **Strip of consecutive frames**: the tool to read an animation | `--every N`, `--crop`, `--cols`, `--max 30` per sheet, `--name` |
| `capy frame D --t f172 --grid` | One frame (or one zone) at full quality; `--grid` adds pixel markers | `--crop`, `--scale 3`, `--t` repeatable |
| `capy zoom D --at f76:590,730,100,100 --at …` | Several enlarged details (different moments and zones) on a single sheet | `--tile`, `--cols` |
| `capy diff D --a f78 --b f80` | A, B and difference map; list of the changed zones | `--crop`, `--gain` |
| `capy trail D --from f82 --to f97` | Overlays a range: reveals a trajectory | `--mode max` (light object on a dark background), `min`, `mean` |

Labels are under the thumbnails, never on them. Beyond ×3, the enlargement keeps the real pixels.

### `capy stills <video | folder of images> [--frames …] [--against other.mp4] [--crop x,y,w,h] [--ticks N] [--mark …] -o sheet.png`
Sheet of numbered frames pulled from **any file**, without an analysis folder: the video an agent has just delivered, an intermediate pass, a series of cut-out images. The commands above only read the video under study (`D`); this one is for everything else, and replaces the script that used to be rewritten for every check.

- `--frames`: precise frames (`1,7,15`), a range (`300-312`), a range with a step (`0-end/24`), a moment (`12.5s`, `0:12.5`). Without `--frames`, `--every N` takes the whole source one frame in N; with nothing, twelve evenly spread frames.
- `--against`: a second video; the same frame, scaled to its duration, is placed just below (`--labels "TRIAL,REF"` names the two rows). This is the way to compare two passes, or a transposition with its reference, at chosen frames.
- `--crop` with `--ticks 50`: a detail followed frame by frame, with a marker every 50 pixels of the source under each thumbnail. A foot set on the ground must stay on the same marker from one frame to the next: if it moves forward, the character slides.
- `--mark` circles frames; `--max` splits into several numbered sheets; `--bg` puts a color under transparent images; `.jpg` as output for light sheets.

The number of a frame is its rank in the file (sequential reading, without approximation), the same as that of `energy` and `review`. Limits: color goes through the usual decoding, without the matrix correction of the analysis tools; to read an exact color, `ingest` then `pick`. A sheet shows neither motion nor sound.

The core of this command (`scripts/capy/stills_core.py`) is standalone: `export --transpose` delivers it to whoever makes the video under the name `tools/sheet.py` (`uv run tools/sheet.py …`, same options).

## 4. Motion

### `capy motion D` → `data/motion.json`, `viz/motion.png`
Global motion between consecutive frames (translation, zoom, rotation) by point tracking and robust estimation, then:
- `rotation`: does the camera rotate? Otherwise the model is locked to translation + zoom (more stable in blurry frames);
- `anchor_refinement`: the frame-by-frame chain is realigned on direct matches between sharp frames, on either side of each fast move;
- `moves`: each move with its **kind** — *impulse* (accelerates then decelerates), *landing* (arrives at speed from a transition), *takeoff* (accelerates into the transition), *slow drift* — its net amplitude, its curve (`easing.best`, `bezier`);
- `shake`, `cadence` (repeated frames: animation "on twos"?), `unreliable_ranges`, and all of `per_frame`.

Precision measured on a synthetic video (`capy selftest`): a ×1.600 zoom found at ×1.598, an 800 px pan at 800 px. The start and the end of a move with a very gentle curve (quart, expo) are dated up to 8 frames too late and too early — its first frames move less than the measurement noise — and its curve looks one step softer (`Cubic` for `Quart`): the trajectory of `campath`, on the other hand, stays exact.

Good to know: the global motion is that of the majority of the points. On an empty background where a single element moves, it is the element that is measured. `dx`, `dy` describe the displacement of the **content**.

### `capy campath D --from f61 --to f375 --ref f172 --every 3`
Exportable camera trajectory: for each keyframe, `zoom`, `tx`, `ty` such that `screen = zoom × world + (tx, ty)`, where the world is the screen at the `--ref` frame. Each key is realigned directly on the reference when they share enough scenery ("measured by" column: *direct to the reference*, *direct to fN*, *chain*). `--point x,y@f150` converts a point seen on screen into world coordinates. Writes `probes/campath_*.json`, taken up by `capy blueprint`. A trajectory crosses neither a cut nor an unreadable transition.

### `capy align D --a f76 --b f172 [--point x,y]`
Links directly two frames that show the same scenery: zoom, offset, number of consistent points, and a check overlay. Independent of the chain, hence without drift: it is the standard for checking a dimension or a trajectory.

### `capy track D --t f76 --box 523,615,874,213 --from f62 --to f104`
Tracks an element from a box set on a sharp frame. Gives its trajectory, its scale, the intervals of motion and their curves (position, scale), a check sheet and curves. `--model translation` when the content of the element changes or when it leaves the frame.

### `capy watch D --box x,y,w,h [--follow f172] [--from … --to …]`
Watches a zone: frames where its content changes, successive held states, sheet of the states. `--follow`: the zone is set at that frame and then follows the camera. `--threshold` according to the noise (1.2 by default; 3 to 6 when the camera moves).

### `capy ease --values "0,0.3,0.6,0.85,0.97,1" [--fps 24]`
Names a curve: family, closest named curve, fitted `cubic-bezier`, moments of 50% and 90%, spring (`stiffness`, `damping`) if there is overshoot.

## 5. Color and measurement

| Command | What it gives |
|---|---|
| `capy color D` | Global palette and per segment (k-means in OKLab), **accents** (vivid colors even if rare), background, light (blacks, median, whites), look in one line, grain, darkening of the edges; `viz/palette.png`, `viz/color_barcode.png` |
| `capy pick D --t f76 --xy 600,450 [--box …]` | Exact color of a point (hexadecimal, lightness, saturation); dominant colors of a zone |
| `capy profile D --t f76 --line 400,700,1500,700` | Segments between edges along a line: lengths, colors, gradients. For a thickness, a gradient stop, the reach of a glow |
| `capy measure D --t f76 --seed 600,450` | From a point set inside an element: box, shape, **corner radius** (arc fitted to the four corners), fill and its gradient, color just outside, extent of the glow or the shadow. `--seed` repeatable |
| `capy regions D --t f172 [--crop x,y,w,h]` | **All** the shapes of a held frame (a shape = a patch of color bounded by sharp edges, flat or gradient): box, area, tint, gradient and its stops, silhouette, corner radius, shape on which it rests. A label with a tip or a bubble with a stem is read by its body (`body`) and what sticks out of it (`appendage`: tip or stem, side, width, length); a banner whose ends are pointed is a "two-tipped band" (`tips`), not a pill. The sum of the areas makes the whole frame. `probes/regions_f….json`, numbered map, frame in flats |
| `capy layers D --spec notes/tableaux/x.json` | Files the shapes of a tableau into named elements and depth layers, from the analyst's survey; box, tints and tones of each element; one plan per layer, one detail per element, and the vector drawing of the tableau (`drawing.svg`); **fails if a share of the frame is left without an element**. `--all` redoes all the cards. `tableaux/<name>/` |
| `capy rules D` | The construction rules, drawn from all the surveyed tableaux: shading, overlay, templates, detail density, shapes, sheets per role. `tableaux/rules/` |
| `capy tableaux D [--exclude f56481-f62087] [--status]` | The list of the frames to survey: one held frame per shot, one per state of a long take, and views along a shot that moves without settling. `notes/tableaux/index.json`, sheets `viz/tableaux_*.png`. `--status` rereads the cards, writes `tableaux/INDEX.md` and fails if tableaux are left to survey |
| `capy layout D --t f172` | Inventory of the blocks of a frame (smooth regions bounded by edges: cards, buttons) and of the **embedded media** (textured rectangles): box, radius, fill; annotated frame |

### `capy regions D --t f12120 [--step 5] [--min-area 40] [--crop x,y,w,h --zoom 3]`
Cuts the frame into shapes and measures them all. Outputs in `probes/`: `regions_f….json` (one entry per shape, from the largest to the smallest: `x`, `y`, `w`, `h`, `area_pct`, `fill`, `gradient` with its stops, `shape`, `corner_radius_px`, `on` = number of the shape on which it rests, `details` = the shapes too small to be listed, counted with it; plus `palette` and `stats`), `regions_f….png` (numbered map), `regions_f…_flats.png` (the frame rendered with its measured shapes alone: if it looks like the original, the cutting is good), `regions_f…_labels.png` (label map, reread by `layers`). `--crop` adds an enlarged map where every shape carries its number. Boxes accurate to ± 1 px. Limits: a blurry or filmed frame gives thousands of meaningless shapes; a very soft edge (a foot in its shadow) is found by the tint and not by the edge, and can be misplaced by a few pixels; a diffuse glow reads as a gradient or merges into its support.

### `capy layers D --spec notes/tableaux/<name>.json [--tolerance 0.02] [--no-drawing] [--refresh]` · `capy layers D --all [--refresh]`
The survey is a JSON written by the analyst:

```json
{"name": "walkers in profile", "image": 12120, "family": "scene of characters in profile", "range": "f12014 → f12993", "camera": "…", "note": "…",
 "layers": [
  {"name": "background", "elements": [{"name": "sky", "regions": [1], "construction": "…"}]},
  {"name": "subject", "elements": [{"name": "man", "boxes": [[836, 296, 322, 740]], "regions": [25], "except": [178, 248], "motion": "…"}]}
 ]}
```

Layers go from the farthest to the nearest. An element takes the shapes named in `regions`, then those, still free, that lie at least four fifths inside one of its `boxes` (the smallest box of the survey helps itself first), except those in `except`. Outputs in `tableaux/<name>/`: `card.json`, `CARD.md`, `layer_plan.png` (all the layers, then one by one; in hatched magenta, the shapes without an element), `layer_N_….png`, `atlas/<element>.png`, `image.jpg`, `flats.png`, `drawing.svg` and `drawing_render.png`.

**The vector drawing.** `drawing.svg` contains each measured shape as a path (lines and Bezier curves, sharp corners kept), in its tint or its gradient: one `data-layer` group per layer, inside it one `data-element` group per element, and in each the paths `id="fN"` (shape N of the card, its area in `data-area`) followed by the small shapes that the cutting counts with their host. **The palette is at the top** (`<style>`): two flats whose measured tints are less than 6 (ΔE) apart carry the same class `tK`, from the most widespread tint to the least widespread; changing a tint of the tableau means changing one line. **Edge blur is not drawn**: a narrow shape, straddling two neighbors and of the color of their mix, is the anti-aliasing of their border, not a detail; it is merged into one of the two (`merged_edge_residues` in the card). Measured on one video: nine small shapes out of ten were this blur. The order of the document is the painting order: a shape painted before another runs 2 pixels under it, and a background whose whole content is painted after it is in one piece (a sky is a rectangle, not lace). `drawing_render.png` is this drawing rendered by the tool itself; the card gives in `drawing` the share of the surface where this render shows the same tint as the frame (`same_tint`, gap ΔE ≤ 8), the number of shapes, lines, curves and the size of the file. Three fills: a tint; a linear gradient (`linearGradient`, the measured stops); and, for a large shape that neither renders (a halo, a vignette, a gradient that turns), a **color field**: its mean tint per 24-pixel cell, i.e. an image of a few dozen pixels stretched over the shape (`pattern` "pN"). It is kept only if it reduces the per-pixel gap by at least 30%; the card gives their number (`color_fields`). Within an element, a piece separated from the rest by what passes in front (a sky between two posts) extends the gradient of the largest shape if it follows it better than its own tint: otherwise a sky comes out in steps. Limits: in a color field, the tone-on-tone shapes that the cutting did not separate (the rings of a halo, an engraving barely darker than its support) are blurry; hidden parts are not invented; the straight edge of a filmed shape sometimes comes out in several segments. `--no-drawing` skips this step. `--all` redoes the card of all the surveys in `notes/tableaux/`, each with the cutting setting cached for its frame: to run after an update of the tool. With `--refresh`, the frame is cut and measured again before its card is redone: to add when it is the measurement that changed (shapes keep their numbers, the cutting depends only on the frame and the setting).

 An element can also take all the shapes of a tint: `"tints": ["#58aa7f"]`, in the whole frame or in the zone `"within": [x, y, w, h]`, within `"tint_tolerance"` (16 by default): it is the shortest way for a background, a sea, a ground. Exit code 1 if more than `--tolerance` of the frame is left without an element or if an element received no shape: the card is written anyway, with the list of what is missing. `--show "<element>"` also writes `shapes_<element>.png`, the enlarged map of the shapes of that element with their numbers, to correct the survey.

### `capy rules D [--min 3] [--no-sheets]`
Rereads all the surveyed tableaux (those of `notes/tableaux/index.json`, otherwise all the cards) and draws from them what repeats, in `tableaux/rules/`: `RULES.md`, `rules.json` and one or two sheets per role (`sheet_<role>_N.png`).

- **The shading.** Each shape set tone on tone on a larger one, of the same material (tint within 30°, lightness within 3 to 32 points): gap in lightness, saturation and tint of the shadow shape and of the light shape, share of the material they cover, side where they sit (stated only if one side gathers a quarter of the cases). Per role, and for each base tint that comes back in several tableaux: its shadow tint and its light tint.
- **The overlay.** For labels, banners and pedestals: height, width, corner radius of the largest shape, cap height of the text set on them, margins, tints.
- **The templates.** Per family of tableaux: the roles present, the layer where they stand, their overall box in % of the frame.
- **The detail density.** Shapes and tones per element, per role and per on-screen height.
- **The shape vocabulary.** Share of each silhouette, diameters, radii, thicknesses. The silhouettes: disc, oval, pill, rectangle, rounded rectangle, two-tipped band, one-tipped box, line, point, edge-to-edge band, free shape.
- **The sheets.** Elements of the same role side by side, at their original pixels, from the largest to the smallest.
- **The motion** (if `pieces` has been run). Per role: how many elements enter, exit, stay fixed, carry a moving piece, stay on screen; for each entry or exit gesture, its duration in frames, its start size, its overshoot, its fixed point; for what lives, the loop, the angle, the displacement.

The role of an element is the one in the survey (`"role"`: background, ground, relief, vegetation, building, character, animal, object, shadow, light, medallion, banner, label, pedestal, frame, text), otherwise it is guessed from its name; the output says how many are. A rule is stated only from `--min` examples. Limits: the measurements describe shapes, not objects (a character surveyed as three elements counts three times); the direction of the light is given only if it stands out from the numbers; nothing says that a frequent rule is an intended rule. The cards must give the shape numbers of their elements: after an update, `capy layers D --all`.

### `capy pieces D --spec notes/tableaux/<name>.json [--from … --to …] [--reach 15]` · `capy pieces D --all [--refresh]`
Measures what moves around a surveyed tableau: a card describes a still frame, `pieces` rereads the frames of the shot on either side (one in two at 60 frames per second, at 960 px wide, up to `--reach` seconds on each side), brings them back into the frame of the tableau's frame with the camera of `motion`, then tracks by its tint each shape of the survey, step by step. It writes in `tableaux/<name>/`: `MOTION.md`, `motion.json`, `motion.jpg` (the states of the tableau, from the start to the end of its range) and `pieces/<element>.jpg` (one strip per element that enters, exits or moves, brought back to its place; for an entry reread at every frame, at a regular step, with its size under each thumbnail); the card gains a "What moves" section, which `layers` keeps as long as the cutting of the frame does not change.

- **The range.** It extends as long as the scene of the tableau is seen: background in place, or outlines found again, or half of the frame unchanged. It stops at a cut, at a hole in the camera measurement, or when another scene settles in.
- **The scene as a whole.** Its slides and its zooms, dated. The trajectory of `motion` is realigned on the shapes that only moved together (it is off by a few dozen pixels when a group slides over a plain background). The survey says whether the background follows (a real camera) or stays fixed on screen (a group of elements that slides).
- **The attachment.** An element holds to the scenery (it follows the scene) or to the screen (it stays in its place while the scene moves: an overlay). Undecidable when nothing slid: it is said.
- **The entry and the exit.** The gesture, read on the first visible frame: instantly, as a fade, by changing tint, by growing (start size, fixed point, overshoot), by opening in width or in height, by sliding (distance, or "through the edge of the frame"), by being uncovered little by little. An entry goes from the last frame where the piece is absent to the one where it reaches **90% of its size** (or of its place); when it takes longer to settle, the notice adds the frame where it is **fully in place** (within 1.5%, and it stays there).
- **The entry curve.** A piece that grows or opens is reread **at every frame**: the notice gives its first visible frame, its size at each frame until it is settled (as a share of its settled size, measured the same way at the tableau's frame), its peak if it exceeds its size, the point that stays fixed (read at half size) and the pace of its rise. This is the curve to take up to remake the gesture: a duration alone does not say whether the piece starts fast or grows at constant speed. This rereading also corrects the gesture when the overall measurement misnamed it (a label noted as "is uncovered little by little in its place (mask or stroke)" that in fact grows from its tip). Measured on a banner that opens: 90% of its width in 25 frames, in place in 36, where tracking its width to the pixel, done by hand, gave 25 and 39.
- **The life.** Fixed, or one or more moving pieces: rotates (angle, pivot, loop), changes silhouette in place (a cloth: the edge that holds it, the loop), moves (dated waypoints), changes size. Shapes are given by their number: they are the "fN" paths of `drawing.svg`, to take out as a separate piece.

Limits. Tracking is done by color: a shape in a gradient, or of the same tint as its neighbor, is not tracked (it is only known when it is in its place); the "Tracking" column says what share of each element was. Under a real camera, parallax distorts the gap of a shape to its place: the elements' own gesture is read only near the camera pose of the tableau's frame, and "(gesture not measured)" otherwise. An angle and a pivot can only be read on an elongated shape that stayed whole. An entry of fewer than four frames is said to be "instant". Only entries by size have a curve: neither slides nor exits. A hollow or thin shape (a rule, a frame) "is uncovered little by little in its place (mask or stroke)": a stroke that draws itself is not read by its size. What seems to enter during the move that opens the range is not counted: it is the scene arriving. When the numbers hesitate ("moves, without the measurement tracking it"), the strip shows what is going on: look at it. About 8 s per tableau. `--all` skips the tableaux already measured by the same version of the tool and redoes the others: an interrupted measurement resumes by running the command again. `--rewrite` rewrites the notices and the cards from the measurements in place, without rereading the video.

### `capy tableaux D [--exclude ranges] [--delta 11] [--max-per-shot 6] [--status]`
Draws up the list of tableaux from `data/shots.json`: for each shot, its held frames (the holds), plus one frame per second along the moving shots; only those that show something other than the previous ones of the same shot are kept (`--delta`, mean gap between thumbnails: 11 keeps every state, 26 only those that clearly differ). Black frames are left aside; `--exclude` sets aside whole ranges (live-action footage). A frame that resembles a tableau already seen earlier is flagged (`resembles`). The analyst can write in `index.json` the status "same tableau as f…" or "discarded: reason". `--status` attaches each card to the nearest tableau of the same shot, updates the statuses, writes `tableaux/INDEX.md` and exits with an error as long as a tableau is "to survey" or "incomplete". Two cards for the same tableau: the table keeps the complete survey, then the nearest, then the most recent. A card whose survey was renamed or reduced to a reference is stale. Both are listed under "Cards not counted", never counted silently.

### `capy glow D --rect x,y,w,h [--campath campath_….json] [--from … --to …] [--near 4,16] --name N`
Glow around an element, frame by frame, in a band just outside its frame (tracked through the camera if `--campath`, the frame then being in world space). Says whether it is **permanent or a flash**: resting level, and for each flash start, peak, end, color near the edge and farther away (reach). The median of the four sides sets aside an object that only brushes past the element. → `probes/glow_N.json`. To run on each element that seems to glow before writing "halo" in the blueprint.

### `capy bands D [--from … --to …] [--strips 20-110,970-1060] --name N`
Bands of light that cross a background: in two horizontal strips without content (top and bottom by default), position of the colored band and of the light band, strength, width at half height, slant, frame by frame, and verdict "still" or "sweeps the screen". → `probes/bands_N.json`. Measured on the test video: two bands at 14° that cross in 50 frames, replayed identically in the end card.

### `capy dots D --from … --to … [--color #d4fd19] [--campath campath_….json] [--exclude x,y,w,h]… --name N`
Small colored objects **in flight**, frame by frame: center, size and count of each object of the given color (by default the accent of the video), outside the fixed elements of the same color given by `--exclude`; in world space with `--campath`. → `probes/dots_N.json`. A width much smaller than the height signals an object seen edge-on (a coin that turns); a blob bigger than the object, a burst. To use for coins, particles and sparks: on the test video, coins described in words left 1 to 3 frames too late and in twos instead of threes.

### `capy blobs D --t f476 [--world campath_….json] [--since f378] [--thin 9] [--delta 34]`
Map of **everything that stands out from the background**, even small, blurry or slanted: for a scatter of objects (constellation of thumbnails, cloud of icons) that `layout` cannot inventory. Gives for each object its box, its mean color, its nature (image, gray box, vivid accent); with `--world`, its coordinates in the world space of a camera trajectory; with `--since`, **the frame where it appears** (time is traced back at the place of each object, following the camera). `--thin` erases what is thinner than N pixels: go up to 7-9 to separate objects linked by wires; a higher `--delta` cuts the glows. Measured on a constellation of ≈ 100 thumbnails: 37 merged objects with the default settings, 118 distinct objects with `--thin 9 --delta 34`.

Good to know: `measure` follows sharp edges; on an element drowned in a glow it falls back on the color tolerance and says so. `layout` misses very blurry media or media seen in perspective.

## 6. Text

Details and reading of the results: `references/typography.md`.

| Command | What it gives |
|---|---|
| `capy text D` | All the texts over time (`data/text.json`): content, frames of appearance and disappearance, box, **cap height**, color of the text and of the background, case, estimated weight, trajectory, **measured entry and exit** (fade, slide, blur, scale, typewriter and its rate), grouped styles; `viz/text_timeline.png`, crops and entry strips in `frames/text/` |
| `capy ocr D --t f500 [--crop …] [--save]` | Reads a frame or a zone: text, box, cap height, color |
| `capy font D --t f40 --box … --text "CASHBACK"` (or `--track t05`) | Compares the crop to the same text rendered in each available font; ranking, measurements independent of any font (weight, width, slant), verdict, comparison sheet |
| `capy fonts-fetch` | Installs a set of free fonts in `~/.cache/vre/fonts` (network action, announced) |

## 7. Sound

Details: `references/audio.md`.

| Command | What it gives |
|---|---|
| `capy audio D` | `data/audio.json`: levels (LUFS, peak), **tempo and grid** (beats, downbeats, bars, in seconds and in frames), key, chords and bass per bar, rhythmic pattern, sections, salient **events** (impact, whoosh, riser, click, tonal sound, dip, silence) with what grounds their classification, spectral balance, curves per video frame; `viz/audio_overview.png` and zooms |
| `capy spectro D --from 2.0 --to 4.0` | Spectrogram and waveform of a range, annotated |
| `capy transcribe D` | Speech → timestamped words (`data/speech.json`); says clearly when there is no voice |
| `capy tags D` | Labels from a local model: genre, mood, instruments, and nature of each event (`data/audio_tags.json`) |
| `capy cues D` | Editable cue sheet drawn from the analysis (`audio_cues.json`) |
| `capy synth cue-sheet.json -o sound.wav` | Plays the cue sheet locally |

### `capy assets D --name N --rect x,y,w,h [--campath campath_….json] [--from … --to …] [--width 640]`
Extracts an **embedded medium**: its frame, given in world space, is tracked through the camera moves and rectified into a series of fixed-size images (`D/assets/N/fNNNN.jpg`, one per video frame, plus `index.json` with the visible share of the frame at each frame). What leaves the field keeps its last known image. `--still f40`: a single crop (logo). `--blobs blobs_….json`: one thumbnail per object of a `capy blobs` map, taken at the frame where it is best visible. With `--sequence` (and `--from`, `--to`, `--every`, `--pad`): a series of images per object, which keeps its appearance and its animation (`nNNN/fNNNN.jpg`, world frames in `index.json`). A frame whose coordinates start with a minus sign is written `--rect=-4280,565,793,428`. `--matte` cuts out: everything that cannot be told apart from the background (estimated on the border of each image) becomes pure black, to set the resource in "lighten" mode without a rectangle showing; `--thin N` also erases what is thinner than N px on screen (the wires that cross the frame), keeping each large shape whole. With `--blobs`, the known footprint of each object is always kept as is: without that a dark thumbnail would be eaten away and a thumbnail that fills its frame taken for the background — hence the value of surveying the objects at several moments (`blobs` at 3 or 4 frames) and keeping the widest footprint. With `--sequence`, `--width` is a ceiling: each object comes out at the largest size it reaches on screen. Extract **at every frame** (`--every 1`) everything that is animated: one frame in two is then measured as a jerky move. Overlays set on the medium (badge, glow) are part of the extracted image.

### `capy plate D --name N [--from … --to …] [--width 240] [--exclude x,y,w,h] [--campath campath_….json]`
The **background alone**, frame by frame: everything that has sharp edges (texts, cards, thumbnails, wires) is removed and the hole filled from the surrounding background; what is soft — wide glows, bands, veils, gradients — stays. → `D/assets/N/fNNNN.png` (small images to stretch over the whole screen) and `index.json`, with for each frame the filled share (`covered`: beyond 0.6 the background is mostly guessed). To use when a background resists description: on the test video, three passes of measurements had not been enough to place the glows of the title and of the end card. Limits: a soft halo around a text and a heavily smeared text stay in the background (do not redraw them on top); a blurry embedded medium has no sharp edges and leaves its color in the background — remove it outright with `--exclude x,y,w,h` (repeatable, in world space with `--campath`). Always check the extracted backgrounds on a sheet before handing them to the reproducer.

### `capy media prompts.json -o folder`
Makes locally **substitute images** for the embedded media, from their descriptions (never from pixels of the original). Input: `{"style": "…", "items": [{"id": "lotus", "prompt": "…", "width": 768, "height": 432, "seed": 1}]}`, prompts in English. Fast diffusion model downloaded once (several GB, announced), isolated environment (`scripts/heavy/gen_media.py`). Measured on a Mac M5 16 GB: ≈ 2 s per 768 × 432 image in half precision (default setting); in full precision (`--float32` of the script), memory runs out and it takes ≈ 270 s per image. Images already made are skipped. Then animate them with a slow move and a light zoom.

## 8. Rhythm

### `capy rhythm D [--events "15:title enters,79:click 1,…"]` → `data/rhythm.json`, `viz/timeline.png`
Crosses the visual events (cuts, transitions, pops, bursts of activity, camera starts and peaks, texts) with the music grid: share of events on a beat and on a downbeat, compared to chance; **bar-by-bar table**; sync points with the sound events; cadence. `--events` checks your own markers against the grid (gap in frames to the nearest beat and downbeat, expected by chance). `viz/timeline.png` puts everything on the same axis: color, activity, camera, sound, texts, events.

The automatic verdict only sees global events; the events that carry the meaning are checked with `--events`.

## 9. Synthesis, export and transposition

- `capy overview D` → `OVERVIEW.md`: all the measurements in tables, what is missing, where to look next.
- `capy blueprint D` → `blueprint.json`: section `measured` (format, segments, colors, moves and **camera trajectories** found in `probes/`, texts, music grid, sound) refreshed at each call; sections `concept`, `tokens`, `fonts`, `components`, `scenes`, `mechanics`, `timeline`, `media`, `effects`, `priorities` created empty then kept as you fill them. Three of them have a shape that `export` can read and carries into the package: `scenes` (the space and the camera of each scene), `components` (the dimensioned elements, per scene) and `mechanics` (the animated devices as tables) — `references/export.md`, § 4. A measurement added by hand in `measured` is kept from one call to the next.

### `capy export D [--init] [--list] [--only bricks] [--sequence n,…] [--transpose] [--level mini|standard|full] [--assets] [--zip] [--check] [-o folder]`
Condenses the analysis into a reusable package: `card.json` (the recipe, format `vre.card/1`), `CARD.md` (its summary), `prompts/reproduce.md`, and standalone modules cataloged in `index.json` — sixteen bricks in `bricks/<name>/` (theme, editing, transitions, camera, layout, mechanics, animation, style, drawing, typography, texts, music, sfx, rhythm, energy, recipe) and one folder per sequence in `sequences/NN-<role>/`. Each piece of data and each file exists in it only once, in the module it serves. What is measured comes from `data/`, from `probes/` and from `blueprint.json`; what is judged comes from `notes/export.json`, whose skeleton `--init` creates. With nothing written the export works and lists what remains to be completed.

- **`layout`** says where each element is: the space of each scene (`blueprint.json` → `scenes`), the dimensioned elements (`components`), and at the keyframes the on-screen box of each element (computed through the camera of that frame) and of each text. An element whose presence the analyst has dated (`present`) appears only at the frames where it is displayed. A **dimensioned plan** per keyframe draws these boxes on the frame: open them, it is the check of the whole chain trajectory → space → dimensions.
- **`mechanics`** carries `blueprint.json` → `mechanics`: counts, tables, paths frame by frame, never cut.
- **`camera`** gives the coverage of the whole duration (measured trajectory, keys surveyed by the analyst, screen space, or "not measured"), the sign convention (positive `dx`: the content goes right, the camera left) and `trajectories.json`. In a scene declared in screen space, a measured global move is labeled "elements".
- **`texts`** gives the range where each text is really settled (tightened when it is still being pushed or catching up with its place) and its box in the space where it makes sense: on screen in a scene without camera, in the world, with its dispersion, in a scene with a camera. `paths.json` gives its on-screen box frame by frame. Reading corrections come from `notes/export.json` → `texts`.

`--list` lists bricks and sequences; `--only transitions,sound` and `--sequence 2,5` export only those, in `export-selection/`. `--level full` adds the blueprint and the analysis; `--assets` the extracted resources. `--transpose` makes the package of a transposition for another subject (`export-transposition/`): the bricks that do not depend on the subject and `SCENARIO.md`.

**Consistency check.** At the end of each export the package is reread, and the command exits with an error if it contradicts itself (tempo, bar grid, sequence bounds, key moments, transitions, sound events, number repeated in a sentence), cuts a text or a table, repeats itself (same file in two places, same block copied) or refers to what it does not contain. `--check` rereads a package already written without rewriting anything. Three hints do not reject the package: a property denied here and asserted there, a range where the camera is not known, a camera described in a scene declared without camera. Limit: it sees neither a misread text, nor an offset dimension, nor a written sentence that the measurements contradict — for that one, the blind read described in `references/export.md`, § 6. See `references/export.md` and `references/transposition.md`.

### `capy energy D [--against other.mp4] [--force]` → `data/energy.json`
Two outputs, not to be confused.

**The profile and the cue sheet** of the analyzed video, measured directly on the file. Profile, per sequence and per second: **activity** (change between frames, camera included), **inner life** and **live area** (what changes once the camera move is removed), **bursts per second**, share of **held frames**, **sound attacks per second**, **level** and **brightness** of the sound. Cue sheet: the **visual key moments** frame by frame with their strength (the magnitude of the change, relative to the median of the video), the sound attacks with their strength in decibels (detection works on a logarithmic scale: a faint tick counts as much as an impact; the strength tells them apart), the calm ranges, and the life in the frame second by second. It is the cue sheet that the export gives to whoever makes the video (`bricks/energy/CUE_SHEET.md`).

**The measurement** of another video, `--against`: it is the comparison to use when the **content changes**, where `compare` no longer means anything. To review a delivered video, run `review` instead (§ 10), which makes this measurement then prepares what is needed to have it judged; `--against` remains the measurement alone. Three readings: per sequence (ranges scaled to its duration, gaps of more than 50%); second by second (means, similarity of the profile from 0 to 1, seconds outside ± 40%); key moments of the reference found within ± 2 frames, missed (with the share of the screen they change, against that of the reference) and extra. Two lists then say **where** to act: the ranges where the picture stops for three frames or more, and the ranges where the activity differs from the reference by a factor of 1.5 ("f72 → f311: 1.6 to 5.7 times less"). Writes `compare/energy_<name>.json`. Read them together: right means with a low similarity signal a video that has the right total and not the right shape. This comparison is not handed to the agent that makes the video: with the meter in hand, it tunes the video to the numbers (`references/transposition.md`, § 4).

Limits: a key moment is an abrupt change of picture, whatever its cause; a transposition whose scenario moved an event will make it come out "missed", and it is up to the scenario to justify it. Nothing here judges motion or sound as they are perceived.

### `capy kit <project folder> -o output [--copy] [--max 600]` → `INVENTORY.md`, `inventory.json`, sheets
Inventory of the resources of a product, to run on the **project folder** (repository, brand kit), not on a copy of the public website. Goes through the folder (except `node_modules`, hidden folders, build outputs) and records: animations (size, frame rate, duration, transparency, **plain background to cut out**), images, fonts (files, families declared in the style sheets and `next/font`), color variables. The versions of a same resource (source, reduced web version, still image) are grouped, the largest designated as best source. For each resource: the code files that cite it, with the most telling line (label, line of dialogue, comment), the product code before the documents; and the list of files to read first. Sheets: `sheet-animations.png` (four moments of each), `sheet-images.png`. `--copy` copies the best version of each resource into `output/resources/`.
Limits: reads neither JSON files nor configuration files (no secrets in the inventory); the transparency of an HEVC or ProRes file comes out "to check"; the role of a resource is not guessed, it is read in the cited files; a very short or very common file name brings back unrelated citations.

### `capy cutout <video or image on a plain background> -o folder [--height N] [--outline "#hex"] [--outline-px R] [--keep-last]` → `000.png …`, `check.png`, `cutout.json`
Cuts out a subject shot on a plain background (blue, green, magenta, orange…) into a transparent PNG series, at the frame rate of the source. The background is read on the border of each image; for a saturated background, what keeps its tint is removed even if a little lighter or darker (gradient, compression noise); color spill on the edge is corrected; isolated crumbs are removed; all images are cropped to the same frame. A loop is recognized (the animation moves away from its first image then comes back to it) and its last image, which repeats the first, is removed. `--outline` adds a colored outline around the silhouette, for a dark line drawing meant for a dark background.
Always open `check.png`: the edge is judged there on a dark background and on a light background. Limits: refuses an image whose border is not plain; a subject that carries the color of the background, or a nearby tint, gets holes (the key removes, everywhere in the image, what is less than 70 levels from the background color, and partly up to 120: an ochre fur on a light green falls into it); cast shadows and semi-transparent objects (glass, smoke) are not kept.

### `capy character bricks | init F [--update] | sheet F [names…] | check F | render F [-o file] [--stills 0,45] [--audio wav] [--samples N] | pose F name --do '{…}' [--facing A] -o file.svg|.png`
Characters that act, in three families: humans, creatures, objects. `init` makes a self-contained folder; `--update` refreshes its engine and leaves `cast.js` and `scene.js` alone. `sheet` writes `sheets/<name>.png`. `check` exits with 1 if the movement does not hold together, 2 if a file is wrong (the message names the action and the possible choices). `render` runs `check` first and writes `out/scene.mp4`; `--no-check` skips it. Method: `characters.md`. Limits: flat vector styles only for the bricks (`style` gives six other finished looks, `real` needs a graphics card); no measurement of the reference's characters yet, the style settings are chosen by eye.

### `capy inspect start <video> -o F | crops F | report F`
The review of a finished video, body part by body part (the `/capy-check` skill, which says what to look for). `start` cuts it into shots: `shots/*.jpg` with rulers in pixels of the video, and `grid.json` to fill in. `crops` makes the close-ups asked for, gathered in `pages/`, and refuses a subject with a part left out, a box too wide to see a detail, or a movement judged on fewer than 4 instants. `report` refuses an empty answer, then writes `REPORT.md`, the worst first, one line per cause. Any video: no analysis folder needed.

### `capy world init F [--update] | species F | check F | sound F | render F [piece] [-o file] [--stills 0,1.5] [--no-gpu] [--no-check]`
Animals in their habitat and a journey over the Earth, out to the nebula. `init` makes a self-contained folder (about 10 MB, mostly the map); `--update` refreshes its engine and leaves `trip.js`, `species.js` (your own animals, optional) and the scenes alone. The pieces are `to_<stop>`, `<stop>` and `retreat`. `check` exits with 1 on a problem, 2 if a file is wrong. `sound` runs `scenes/<id>.py`, then mixes everything → `out/sound.wav`. `render` runs `check`, rebuilds only the pieces whose sources changed (`out/parts/`), counts their frames, joins them → `out/film.mp4`. `--stills` takes seconds and needs a piece. Method: `world.md`. Limits: side views, flat style, 1920 × 1080; without a graphics card the sky is about ten times slower.

### `capy explain voices --lang fr [--provider P]… [--voice V]… [--text "…"] [--describe name="…"]… [--limit 8] [--spend] [-o folder]` and `capy explain voice F [--pick P:voice] [--again]`
The voice-over. `voices`: one page with a player per voice, from `qwen` (Apple Silicon; `--describe` invents a voice and keeps it in `~/capy-motion/voices/`), `kokoro`, `piper`, `system` (on this machine) and `elevenlabs` (its own samples, free; `--spend` makes it say the sentence, on the user's credits). `voice`: reads `voice/script.json` (`provider, voice, lang, speed, lines: [{id, text, say?}]`), writes one wav per line, `voice/words.json` and `voice/voice.js`, and speaks again only what changed. Two more providers: `command` (any tool) and `files` (a recorded voice). Limits: nobody has listened; words that are not timed by the provider are recognised with whisper.cpp if it is installed, else estimated from the silences.

### `capy explain init F --genre calm|punch|story|notebook [--format 16:9|9:16|1:1|4:5] | init F --update | check F | sound F | render F [-o file] [--fps N] [--samples N] [--audio sound.wav] [--stills 0,1.5 [--sheet]] [--no-check]`
Films that explain. `kit.js`: labels, zoom across scales, building from pieces, mechanisms, bars, curve, shares, counter. `punch.js`: impacts, words that land, camera, weight, crowds. `story.js`: people who act, walk and feel, speech, the sentences of a book, a camera that dives. `notebook.js`: a hand that writes, draws and paints, a page, drawings that come alive. `film.js` is the film, to replace; it must choose its `look` and, with punch, declares its impacts (`hit`), from which come both the shake and the soundtrack. `check` plays every frame at a small size (about 30 s for a two-minute film) and exits with an error on a first frame without a picture, an empty screen, words cut or overlapping, a flash of one to three frames, a drawing that is not a pure function of time; it lists the sourced figures to verify. A chart without `source` refuses to draw. `sound` writes the soundtrack alone (`out/sound.wav`). Limits: flashes smaller than about 130 px, or during a move of the whole picture, wrong facts and poor drawing are not seen; the sound is not listened to. Method: `references/explain.md`.

### `capy list [all|analyses|exports|videos] [name] [--root R] [--all] [--json]`

What is already there, every path absolute. Looks in the global folder `~/capy-motion/` (or `$CAPY_HOME`: `analyses/`, `reproductions/`, `transpositions/`), then in the project folder `<root>` (the current folder by default): its `capy-motion/` and the older layout (`<root>/analyses`, `reproductions`, `transpositions`, `declinaisons`). For each analysis: its format and duration, its title, whether the blueprint and the analysis are written, and each export package (`export/`, `export.zip`, `export-selection`, `export-transposition`) with its size. For each production: reproduction or transposition, the analysis it comes from and its prompt (from `remake.json`), the 3 most recent video files of `out/` (`--all` for every one) and its GIFs. `name` keeps the entries whose name contains it. `--json` for a script.

### `capy remake <source> [prompt…] [--product folder] [--name N] [--root R] [-o folder] [--here] [--force]` → `BRIEF.md`, `NEXT.md`, `remake.json`

The way back. `source` is the name of an analysis (searched in `~/capy-motion/analyses`, then in `<root>/capy-motion/analyses` and an older `<root>/analyses`, exact name or a unique part of it), or the path of an analysis folder, of an export package, of a transposition package or of an `export.zip` (if the zip or the package sits inside an analysis folder, that analysis is used). **Without a prompt: a reproduction** in `~/capy-motion/reproductions/<name>/` (`--here`: `./capy-motion/…` of the current folder): `BLUEPRINT.md` and `blueprint.json` (or the export package in `package/`), the fonts the blueprint names when `fonts-fetch` has them, the resynthesized soundtrack if there is one, and the clean-room brief filled at the video's format. **With a prompt: a transposition** in `~/capy-motion/transpositions/<name>/` (name taken from the site the prompt names, otherwise from its words): `modules/` (`export --transpose`), `PROMPT.md` (the prompt word for word, the sites and folders it names, a section for the facts gathered), `BRIEF.md` for whoever makes the video (it delivers `out/video.mp4` and `out/timing.json`, the frame of every event, for placing sound afterwards), and `product/` with `--product` (`kit --copy`). Both get the render engine and `NEXT.md`. It prepares only: the scenario, the making and the review are the steps of `references/transposition.md` and `references/reproduction.md`. A transposition needs the analysis (or a `--transpose` package): an export package alone carries the story of the reference.

## 10. Fidelity and review

### `capy compare D <reproduction.mp4 | analysis folder> [--name round-1]`
Analyzes the reproduction with the same tools and compares: format, structure (boundaries within ± 3 frames), visual rhythm (correlation of the activity curves, best offset), camera, color (ΔE), layout frame by frame and per segment, text, sound. Writes `D/compare/<name>/`: `compare.json`, `COMPARE.md`, sheets `side_by_side_*.png` (each pair: original on the left, reproduction on the right, at the same moment), `side_by_side.mp4` (original on top), `least_faithful_frames.png` (the 12 worst pairs: start there). Reading the scores: `references/reproduction.md`, § 5.

If the reproduction file has changed since the last comparison made under the same `--name`, it is analyzed again (previously the old analysis was reused without saying anything, and the previous render was compared).

The **exhaustive check** displayed at the end covers the whole duration, without sampling, and replaces what an agent cannot do — watch it play, listen:
- *frame by frame*: how many frames exceed 0.8 and 0.6 similarity, and the list of those below 0.5 (often empty frames or the heart of a transition);
- *motion frame by frame*: for each frame that moves, correlation between the map of what changes since the previous frame in the original and in the reproduction — is the motion in the same place at the same moment. Median ≥ 0.8: faithful motion; the frames below 0.3 point to what animates differently (offset cycle, substitute medium that does not move the same way);
- *motion second by second*: correlation of the activity; a low second is either an almost motionless passage (nothing to correlate) or a real gap — look at the activity on both sides in `compare.json`;
- *share of colored pixels*: mean on both sides, and the seconds where the gap is largest — a glow too many or too few shows up at once, even when the masses are right;
- *sound, waveform against waveform*: ≈ 1 if it is the same track, ≈ 0 for a remade music track even if right in tempo and structure.

`details_full_resolution_*.png` shows the center of the frame in real pixels at a dozen moments: outlines, glows, wires, small objects — what the thumbnails hide. `--all-frames` also makes `all_frames_NN.png`: all the frames, in pairs, 40 pairs per sheet. It is the way to "watch" the reproduction frame by frame; preferably to hand to a fresh agent that flags the pairs that differ.

### `capy review D <video> [-o folder] [--label TRIAL] [--no-video] [--open]` → `index.html`, `REVIEW.md`, `side-by-side.mp4`, `sheets/`
**The review kit** of a made video (transposition, reproduction, new pass) against the reference analysis `D`. You do not see motion and you do not hear sound: this command makes the energy measurement (the same as `energy --against`, written to the same place), then prepares the judgment of the person who can watch and listen, so that it is quick and comes back to you precise. Ten seconds for 22 s in 1080p.

- `side-by-side.mp4`: the reference on the left, the reviewed video on the right, synchronized frame by frame over the duration of the reference, the frame number of each under its half (nothing is written on the picture). Sound of the reviewed video; `side-by-side_reference-sound.mp4` carries the same picture with the sound of the reference. A keyframe every half second: playback jumps and steps frame by frame without waiting.
- `sheets/`: six consecutive frames around **each key moment** of the reference (`km_f0166.jpg`, the reference above, the video below, the frame of the key moment circled); one sheet per **measured gap** (`range_…` for a range that moves clearly less or more, `freeze_…` for a freeze, `extra_…` for a jolt that the reference does not have); `overview.jpg` (one frame per second) and `key-moments.jpg` (all the key moments at their frame, the missed ones circled). These are the sheets to open for your own review: start with the last two.
- `index.html`: the page to open for the person who judges (`--open`). Side-by-side player; each point to look at can be clicked and plays **in a loop**, in slow motion if needed (0.25 ×, 0.5 ×), with the sound of the video or that of the reference; a timeline shows the motion of the two videos on a single scale, the key moments of one and the other, the gaps and the sound hits. For each measured gap, two buttons: "It shows" or "Not a problem". Four overall judgments that the measurement cannot give (rhythm and pace, motion of the elements, sound, legibility). Free remarks, attached to the current frame or range. The "Copy for Claude" button puts everything into text, each line with its frame numbers, to paste into the conversation. The "Measurements" button hides everything that was measured, for a first viewing without hints. Everything fits in a single file, without network; remarks are kept by the browser from one opening to the next.
- `REVIEW.md`: the same content as text, for you. The headline numbers, the points to review in sentences (the row `| f312 → f359 | Moves more than the reference | Over this range, the video moves 1.5 to 2.1 times more than the reference. | … |`), the table of key moments with the share of the screen each one changes, the table per sequence. `review.json` carries the same data.
- **The table of passes.** Review each new pass **in the same folder** (`-o`): `history.json` keeps one row per reviewed state of the file, and the summary as well as the page show the progress from one pass to the next (key moments found, freezes, motion similarity). `--no-video` is enough to record an intermediate pass.

What is listed "to review": a key moment of the reference missed, or found but twice smaller; an extra jolt; a freeze of three frames or more where the reference does not stop; a range whose activity differs by a factor of 1.5; a strong sound hit of the reference without any attack facing it within ± 2 frames, and the reverse. All frame numbers are those of the reference (the scale of the side-by-side video); if the reviewed video does not have the same duration, its own number is under its half of the picture.

Limits, to tell the person: the kit **locates** the gaps, it scores nothing and does not say whether the video is a success. A measured gap may not show, and an obvious defect (a character that slides, a badly synced sound, a text unreadable in motion) may leave no trace in the measurement: that is why the page asks for an overall judgment. A key moment moved on purpose by the scenario comes out "missed". Sound hits compare moments, not timbres. A video of another frame rate or another duration is brought to the scale of the reference (and its sound stretched accordingly in the side-by-side video); if its frame rate was obtained by duplicating frames, the measurement reads as many extra jolts there. The page was checked in a Chromium-family browser; elsewhere, frame-by-frame stepping may be less precise.

### `capy selftest [--keep folder] [--skip-text]`
Makes a synthetic video whose ground truth is known (two cuts, a ×1.6 zoom, an 800 px pan, a text fading in, clicks at 120 BPM), analyzes it and compares. Serves to check an installation and to quantify the precision of the tools. It also checks, on the same video, `dots` (colored object found in its place), `glow` (no flash on a card without glow), `plate` (an element with sharp edges is removed from the background), `bands`, `export` (card in the right format, each prompt present only once, transposition package without meter; a square dimensioned in the world of a measured trajectory must land at 480,200 320×320 after the zoom, within 8 pixels, and its dimension line must be drawn on the plan; the camera coverage must distinguish declared screen space, measured trajectory and scene without measurement; a mechanic table and a description of more than 300 characters must come out whole; the four packages made pass the consistency check, and six defects planted in a copy are each found by their rule; the final fade is dated from f286 to f297, where the light really drops), `energy` (the two cuts come out as key moments, the video finds itself), `kit` and `cutout` on a fake product, `stills`, and `review`: the kit of a video reviewed against itself flags nothing; that of a variant frozen for thirty frames must find the freeze, the missed key moment and the extra jolt, each with its sheet; a second review in the same folder must build the table of passes. A second clip serves `pieces`: a scenery that slides by 200 px, a banner fixed on screen that opens, a label that grows and overshoots its size, an arm that rotates by ±20° around a known pivot, a cloth that ripples, a card that enters through the edge, a disc fading in, a square that changes tint. Measured: the slide at 200 px, the pivot within 1 px, the two loops to the frame, the angle at 39° for 38, the entry dates within 1 to 3 frames; the curve of the label, frame by frame, within 0.01 or 0.02 (0.29 0.43 0.57 0.71 0.83 0.97 1.11 for 0.30 0.43 0.57 0.70 0.83 0.97 1.10), its peak and its stop to the frame.

## 11. Dependencies and computing time

- Required: `uv`, `ffmpeg` and `ffprobe`, `yt-dlp` (for URLs). The rest (Python 3.12, OpenCV, librosa…) is installed by `uv` in `scripts/.venv` on the first call.
- Text: Apple Vision on macOS (local); `tesseract` fallback elsewhere.
- Heavy tools (`transcribe`, `tags`): standalone scripts in `scripts/heavy/`, each with its isolated environment, created on first use; models downloaded once (announced).
- Reproduction: Node and Playwright (`assets/renderer/`).
- Orders of magnitude for 22 s in 1080p: `shots` 1 s, `motion` 6 s, `color` 6 s, `audio` 7 s, `text` 1 to 3 min, `compare` 1 min, `review` 10 s, `stills` 1 to 3 s, `export` 15 s (check included).

## Sources

- ffmpeg: https://ffmpeg.org/ffmpeg-filters.html
- OpenCV (optical flow, SIFT, transform estimation): https://docs.opencv.org/
- yt-dlp: https://github.com/yt-dlp/yt-dlp
- uv, scripts with declared dependencies: https://docs.astral.sh/uv/guides/scripts/
