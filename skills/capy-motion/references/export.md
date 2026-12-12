# Exporting an analysis — the reusable package

A complete analysis weighs hundreds of megabytes and runs to dozens of pages. `capy export` condenses it into a package of a few megabytes that can be reused without the original: remake the video, transpose its recipe for another product, or hand it to a generation model.

## Contents

1. What the package contains
2. The modules: bricks and sequences
3. What is measured, what is written
4. Layout and mechanics: what to store in `blueprint.json`
5. Writing `notes/export.json`
6. The consistency check
7. The `card.json` format
8. The prompts
9. Levels and precautions

## 1. What the package contains

```
export/
  README.md        where to start depending on what you want to do, what prevails, what is not delivered
  card.json        the recipe in a single file, for a machine (format "vre.card/1")
  CARD.md          its summary, to read in two minutes
  index.json       the catalog of modules (format "vre.index/1")
  prompts/
    reproduce.md   brief for a coding agent: the task, the reading order, what prevails
    images.md      prompts for the embedded media (if the analysis described any)
  assets/          what fits in no brick: sheet.png, timeline.png, motion.png, media.json
  bricks/<name>/   one brick per dimension of the video
  sequences/NN-<role>/   one module per sequence
```

**Each file exists only once**, in the module it serves: the palette and the CSS tokens in `bricks/style/`, the sound cue sheet in `bricks/music/`, the camera trajectories in `bricks/camera/`, the video prompt of a sequence in its folder, the scenario to fill in `bricks/recipe/`. **A piece of data has one home, its brick.** It is repeated in three places, always from the same source: in the module of each sequence for what falls within its range (it must be copyable on its own), and in `card.json` and `CARD.md`, which summarize. The scenario to fill also restates the sync rules and what the reference gets right, because it is given alone to whoever produces. In case of a gap, the brick prevails; and between a written sentence and a table of measurements, the table. The package README tells this to whoever receives it.

This rule comes from a trial: an agent that had been handed a package where `tokens.css`, the cue sheet and the palette each existed in two copies, and where three documents overlapped, lost time looking for which one to believe.

## 2. The modules: bricks and sequences

Each folder is **self-contained**: it restates the source, the frame rate and the conventions, and can be copied alone into another project. `brick.json` (format "vre.brick/1") carries the data, `BRICK.md` makes it readable **in full**: no cell cut, no column left out. A table that is too wide becomes one card per row.

| Brick | Contains | Attached files |
|---|---|---|
| `theme` | subject, promise, tone, audience, references, device | |
| `editing` | sequences, durations, shares, cuts, fades | |
| `transitions` | each passage: type, duration, camera move and curve, sync to the bar, associated sound, description, prompt | a strip of three frames per transition |
| `camera` | the coverage (what is known about the camera over the whole duration, scene by scene), the moves with their curves, the sign convention | `trajectories.json`: the keys of each scene |
| `layout` | the space of each scene, the elements dimensioned in that space, and at the keyframes the on-screen box of each element and each text | one dimensioned plan per keyframe (`plan_fNNNN.jpg`) |
| `mechanics` | each animated device in numbers: counts, tables (start and end frames, values before and after), paths frame by frame | |
| `animation` | named gestures and effects | |
| `style` | palette, accents (mean share of the frame), background, tokens, grain, vignetting, rules | `tokens.css`, `palette.png` |
| `drawing` | how the video is drawn: its construction rules (`capy rules`: shading per material, overlay dimensions, templates, detail density, shape vocabulary), the number of surveyed tableaux, the chosen model tableaux. Empty as long as the tableaux are not surveyed | `DIRECTION.md` (which prevails between the brief, the project and the reference; the decisions to make once), `RULES.md`, `rules.json`, `prompt-tableau.md` (the brief to fill), `sheets/` (one sheet of examples per role), `models/` (the image, the card and the vector drawing of a few tableaux) |
| `typography` | fonts, roles, sizes, weights | |
| `texts` | two tables. What each text displays and when: content, instants, entry and exit, successive values of a counter. Where it is: the frames between which it stays in place, its box and its cap height — on screen in a scene without a camera, in the world (with its dispersion) in a scene with a camera | `paths.json`: the on-screen box of each text, frame by frame |
| `music` | tempo, key, progression, sections, direction | `prompt.md`, `sound-cue-sheet.json`, `music-resynthesis.m4a` |
| `sfx` | each measured sound event (type, duration, level), with its place in the bar and its sequence: the only list that prevails | |
| `rhythm` | bar grid (exact position and nearest frame), checked events, sync points, sync rules | |
| `energy` | the cue sheet: visual key moments frame by frame, what lives in the frame, sound density, calm ranges | `CUE_SHEET.md`, `energy-cue-sheet.json` |
| `recipe` | why it works, storyline, to prepare | `scenario-template.md` |

The `drawing` brick is for drawing **something else in the same style**. It takes its model tableaux from `notes/export.json` (`"model_tableaux": ["f51599", …]`), otherwise one per family of tableaux, the richest one with the most faithful drawing. Its direction page exists because a draftsman receives three directions at once (the brief, the elements of the project, the reference) and settles their contradictions alone: in a trial, an agent gave two different blues to a tricolor flag and a tricolor scarf, and two light directions in the same image. Have the table of decisions filled before the first drawing. At the `mini` level it carries neither sheets nor models; at the `full` level, all the sheets. When the tableaux have been measured by `capy pieces`, each model leaves with its motion notice (`<tableau>-motion.md`), the sheet of its states and the strips of its moving pieces (four, all at the `full` level); the rules gain their section 7 on motion, and the direction page three lines to settle: what is a separate piece, how an overlay piece enters, what is held on screen. Without this, a draftsman does not know what will have to move and draws in one piece.

The `energy` brick describes, it does not score: no measuring tool is delivered with the package. The complete numeric profile stays in `data/energy.json` of the analysis, and the comparison is done at review (`capy review <analysis> the_video.mp4`, which also prepares the kit to be judged). An agent that has the counter in hand tunes its video to it.

**For another subject**, do not give the whole package: `capy export D --transpose` writes `export-transposition/` with only the bricks that do not depend on the subject (animation, transitions, camera, rhythm, energy, music, sfx, style, drawing, typography), `SCENARIO.md`, and `tools/sheet.py`, the self-contained sheet tool with which whoever produces checks their file (it measures nothing). The layout and the mechanics of the reference are not part of it: they are its objects, not its recipe. Procedure: `references/transposition.md`.

In the transitions brick, a camera move long enough to cover several transitions is described only once, under the one it covers the most; the others refer to it by its number.

A **sequence module** (`sequence.json`, format "vre.sequence/1", and `SEQUENCE.md`) gathers what happens within its frame range: entry, internal and exit transitions (named, with their number in the transitions brick), texts, scenes and camera moves, camera keys, bars, sound events, energy — in absolute frames and relative to the start of the sequence (`from_rel`, `to_rel`, `image_rel`) — plus three frames, the resynthesized sound excerpt and its video prompt. The frames are never taken on a plain frame (the black of a fade): the first one moves forward, the last one moves back, until a frame that shows something.

```bash
$CAPY export <analysis> --list                           # what is available
$CAPY export <analysis> --only transitions,sound         # these bricks only → export-selection/
$CAPY export <analysis> --only reproduction              # layout, mechanics, camera, texts
$CAPY export <analysis> --sequence 2,5                   # these sequences only
$CAPY export <analysis> --only camera --sequence 4 --zip
```

Shortcuts for `--only`: `sound` (music + sfx), `motion` (camera + animation), `content` (theme + texts), `reproduction`, `all`. A partial export contains neither `card.json` nor the brief: only `index.json`, a `README.md` and the requested modules. When a module refers to another that was not taken, `index.json` → `missing` names it.

Transitions are described in `notes/export.json` → `transitions` (one entry per peak frame: `name`, `description`, `prompt_en`, and if needed `type` to say plainly what it is). An entry whose frame matches no measured transition is added as "surveyed by the analyst": this is the way to declare a passage that detection did not classify. Then give it its surveyed bounds (`from`, `to`) and `"motion_blur": false` if there is none: without this the export assumes nine frames around the peak and a blur, which quickly contradicts the description. The same keys apply to a transition that the measurement found: if you looked at it, your bounds and your verdict on the blur take precedence, and its origin becomes "measured, refined by the analyst". This is necessary as soon as the measurement gets the nature wrong: it calls "blurred" any transition that loses sharpness, so also a white flash or a cross-fade during a zoom. A fade is dated on its ramp, from the first frame whose light has dropped to the last one before the solid frame; "solid from / solid to" give the frames that are entirely black or white.

## 3. What is measured, what is written

| Comes from the measurements (automatic) | Comes from the analyst |
|---|---|
| format, duration, cuts, transitions, fades, sequences and their durations | theme: subject, promise, tone, audience, references (`notes/export.json`) |
| on-screen texts, sizes, colors, boxes frame by frame, recognized fonts | corrections of the text reading (`notes/export.json` → `texts`) |
| camera moves, curves, trajectories | the scenes and their space (`blueprint.json` → `scenes`) |
| palette, accents, background, grain, vignetting | the dimensioned elements (`blueprint.json` → `components`) |
| tempo, key, sections, sound events, picture/sound sync | the mechanics in tables (`blueprint.json` → `mechanics`) |
| energy: key moments, life in the frame, calm ranges | role and description of each sequence, motion vocabulary, rules, recipe (`notes/export.json`) |

The export works with nothing written: it then produces the measured part and **lists what remains to be completed**. A package without a theme or sequence roles is for remaking the video, not for transposing it; a package without scenes or dimensioned elements forces one to guess the layout from frames.

## 4. Layout and mechanics: what to store in `blueprint.json`

Everything that stays as prose in `BLUEPRINT.md` does not go into the package. Two agents that had only the package had to guess, from 640-pixel keyframes, the position of the elements, the number of pieces in a cycle, their start and end frames and the order of appearance of a grid: all of this was measured, but in sentences, in the blueprint. Three sections of `blueprint.json` therefore have a form that the export can read.

```json
"scenes": [
  {"id": "title", "from": 0, "to": 60, "space": "screen", "camera": "the elements are what moves", "keyframes": [40]},
  {"id": "unit", "from": 61, "to": 375, "trajectory": "campath_f0061-f0375_ref0172", "keyframes": [76, 172]},
  {"id": "constellation", "from": 376, "to": 490, "trajectory": "campath_f0378-f0528_ref0430",
   "camera_keys": [{"image": 376, "zoom": 3.7, "tx": -2592, "ty": -1458, "note": "≈; surveyed on the frame"}]}
],
"components": {
  "unit": {"button": {"rect": [208, 154, 678, 126], "radius": 33},
           "cursor": {"point": [680, 246]},
           "video_frame": {"rect": [130, 545, 833, 468], "badge_done": {"rect": [161, 937, 121, 45]}},
           "dotted_line": {"points": [[208, 430], [100, 480], [130, 780]]}}
},
"mechanics": [
  {"id": "cycle", "name": "The cycle", "scene": "unit", "from": 79, "to": 236, "principle": "…",
   "counts": {"slots per card": 8, "pieces per click": "3, 3, then 2"},
   "tables": [{"title": "Click and counter", "columns": ["cycle", "from", "to", "before", "after"],
               "rows": [[1, 79, 84, "6,000 left", "4,000 left"]], "source": "blueprint § 5"}],
   "series": [{"title": "piece 1", "columns": ["image", "x", "y"], "space": "unit", "points": [[84, 183, 440], [85, 144, 453]]}]}
]
```

- **`scenes`**: one entry per range where the space does not change. With a `trajectory` (the name of a `probes/campath_*.json` file), the space is a **world**: the screen as it is at the reference frame of that trajectory. With `"space": "screen"`, the camera does not move: the elements are what moves, and the global moves that `capy motion` measured there are labeled "elements" everywhere in the package (camera brick, transitions, sync points, video prompts). Without either one, the scene is flagged "not measured". `camera_keys` adds keys surveyed by hand where the measurement is missing (the two frames of a transition); a scene that has only `camera_keys` says which screen is its world with `"reference_frame"`. `keyframes` chooses the frames where the brick gives the on-screen boxes and draws a dimensioned plan. A title where the words enter one by one and then "the camera" travels through the letters is two scenes: screen space, then world.
- **`components`**: per scene `id`, the elements dimensioned **in the space of the scene**. An element is a dictionary that carries a geometry — `rect` [x, y, width, height], `point` [x, y], `center` [x, y] with `size` or `diameter`, or `points` [[x, y], …]; its other keys are free (color, radius, note) and it can contain sub-elements. `present` [[from, to], …] dates the frames where an element is displayed at that place (a cursor once set down, a loading indicator, a badge): outside these ranges, it is neither placed nor drawn at the keyframes. A key that starts with `_` is ignored. Do not dimension the texts: their boxes are measured by tracking and prevail.
- **`mechanics`**: one animated device per entry, with its principle, its counts, its `tables` (free columns and rows; the columns `image`, `from`, `to`, `start`, `end` are checked against the duration of the video) and its `series` (paths frame by frame, in a named space). Cite the source of each table.

**Open the dimensioned plans** after the export (`bricks/layout/plan_fNNNN.jpg`): each box must fall on its element. An offset plan points to a wrong dimension, a badly chosen space or a trajectory that drifts. The `texts` brick gives, for each text of a scene with a camera, its box **in the world** and its dispersion: a dispersion of a few pixels says that the text is fixed to the world and that the chain trajectory → space is right. A box set on screen only makes sense in a scene without a camera: as a median over a zoom-out, it no longer describes anything.

## 5. Writing `notes/export.json`

`capy export <analysis> --init` creates the skeleton, with one entry per measured segment. Fill it from `ANALYSIS.md` — it is a structured summary of the analysis, not new work:

- **`sequences`**: take the narrative beats of the analysis (`from`, `to` in frames), which do not always coincide with the measured segments. For each: `role` (its function: promise, demonstration, call to action…), `description` (what happens, with the frame numbers of the key moments), `title_en` and `prompt_en` (the same thing in English, in the present tense, for video models).
- **`sequences[].inner_life`**: what moves in the frame apart from the camera — media playing, counters, objects in flight, bursts, animated background — and at what rate. This is the field that carries the energy: without it, a transposition takes over the cutting and the camera, pans across still images, and looks limp.
- **`texts`**: the corrections of the automatic reading, by track identifier (`data/text.json`). `text` replaces a misread content ("V DONE" for "✓ DONE", a cut word); `values` gives the successive contents of a text that changes, with their frames (a counter read only once by tracking); `ignore` discards a false read, and with it the text style that it alone carried. The package keeps under `read` what the reading had given. On a long video or one mixed with live-action footage, false reads number in the hundreds (patterns of the scenery read as letters, filmed texts): discard them by rule, based on the confidence of each track (`confidence` in `data/text.json`), after checking the rule on a sheet of crops (`frames/text/`).
- **`motion_vocabulary`**: five to eight named gestures, each with its description, when it is used, its duration in frames and its curve.
- **`effects`**, **`style_rules`**, **`sync_rules`**: complete sentences, with numbers when it is measured. **A number restated in a sentence goes stale**: if the measurement changes, the sentence stays. Write "9 events out of 19" knowing that the check will compare it to the measurement, and say what a percentage is the share of ("4% of the frame on average over the video", not "less than 5%").
- **`transposition.storyline`**: the structure in shares of the duration (or in bars), stripped of the subject.
- **`video_ai`**: `style_en`, `principles_en`, `locks_en`. **`music.prompt_en`**: genre, exact tempo, key, instruments, then the structure.

## 6. The consistency check

At the end of each export, the package is reread: it must neither contradict itself, nor cut a text, nor repeat itself. The command prints the gaps and exits with an error if there are any; the package stays written, so that it can be looked at.

```bash
$CAPY export <analysis> --check [-o folder]     # rereads a package already written, without rewriting anything
```

| Rule | What it refuses | The defect it comes from |
|---|---|---|
| whole text | a string of a `brick.json` or a `sequence.json` that is not whole in its readable file; a table one of whose rows does not have its columns | descriptions cut at 160 characters, columns beyond the ninth left out |
| same fact, same value | tempo, bar grid, sequence bounds, key moments, format: read in all the files, they must agree; the card and the brick give the same list of transitions and sound events | downbeats at 14, 47, 80 in one file and 15, 48, 81 in another; 5 transitions in the card, 8 in the brick |
| whole quoted text | a text of the video quoted between quotation marks and cut before its end | a label shortened to 40 characters upstream |
| number in a sentence | "174 BPM", "one bar = 33 frames", "9 events out of 27" that no longer match the measurement | a written rule left on an old count |
| a single home | the same file in two places, two files with the same name, the same block of text copied from one readable file to another (except in the declared self-contained documents: video prompts, `CARD.md`, scenario to fill) | `tokens.css`, cue sheet and palette in duplicate |
| reference | a cited path that does not exist in the package; `capy` commands cited without the package saying that the toolbox is not delivered | a font file cited and missing, `capy synth` not found |
| well-formed data | an incomplete mechanics table row, a frame number outside the video | |

Three hints are printed without refusing the package: a property **denied here and asserted there** (a grain measured as "none" and described as "very fine" elsewhere; the word alone is not enough: "vignettes" is not vignetting, "grain bowl" is not image grain, and the same sentence repeated in two modules is flagged only once), a **range where the camera is not known**, and a **camera described in a scene declared without a camera**. This check reads only the package: it also applies to a package retouched by hand.

What it does not see: a text misread by tracking, an offset dimension, and above all **a written sentence that the measurements contradict**. For the first two, reread the table of texts and the dimensioned plans. For the third, have **the package read blind**: a fresh agent, who has only the package folder, answers about fifteen precise production questions (where is such element at such frame, how many objects leave and when, what does the camera do from such frame to such frame, does the package say the same thing everywhere) and lists what it found cut, contradictory, repeated or ambiguous. The time this test was run, on a package that the check let through, it found the fifteen answers and twenty-nine defects in a quarter of an hour: a written rule ("three pieces three frames apart after each click") true for the first cycle only, a transition described as "zoom 3.7 → 1 in one second" that the camera keys spread over more than two, a text called "settled" while it was still being pushed by another, an automatically measured table that dated some objects about twenty frames too late. Each defect is fixed at its source (the notes, the numbered blueprint, or the tool); then the same reader checks again.

## 7. The `card.json` format

Sections: `source`, `in_one_sentence`, `theme`, `device`, `editing` (type, cuts, transitions, fades, `sequences`, `rhythm`, sync rules), `motion` (camera, `vocabulary`, measured types, list of `moves`, effects), `style` (look, background, palette, accents, tokens, rules), `typography` (fonts, styles, texts), `sound` (level, tempo, key, progression, sections, events, music), `energy` (the key moments and the density per sequence; the complete cue sheet stays in its brick), `why_it_works`, `transposition`, `production`, `priorities`, `resources`, and `to_complete` if something is missing. The layout and the mechanics are only in their bricks.

Conventions: instants in **frame numbers** (first frame = 0); positions and boxes in pixels of the original frame, a box is written [x, y, width, height]; camera: screen = zoom × world + (tx, ty); a downbeat has an exact, decimal position, and a nearest whole frame. No list is shortened: the card of a twenty-second video is about fifty kilobytes.

## 8. The prompts

- **`prompts/reproduce.md`** is enough, with the package, to launch a reproducing agent. It gives the task, the reading order and what prevails; it copies no table. At the `full` level, it refers to the blueprint (`docs/BLUEPRINT.md`), which prevails over everything.
- **`bricks/recipe/scenario-template.md`** is a scenario to fill, not a brief to paste: the bar grid, a table of the sequences (role, key moments to carry, density, exit transition) with the columns "real step of the product", "what is seen" and "resources of the product" left as `{{…}}`, and a table of the key moments in which to write the event that falls on each one. `--transpose` writes it under the name `SCENARIO.md`. On a long video it summarizes instead of listing: beyond 24 sound sections it refers to the music brick, and beyond 40 key moments it keeps only the 40 strongest (12 per sequence), the rest being in the energy cue sheet.
- **`sequences/NN-…/prompt-video.md`** follows the order that video models respect best: header, context and style, active references, shot (camera, first frame, timing), locks, animation principles. The timing comes from the measurements. To go further on these prompts, see the `prompt-video-ia` skill if it is installed.
- **`bricks/music/prompt.md`**: the tempo must be exact, since the whole video is cut into bars.

Reread the prompts before handing them over: they are assembled, not written; a sequence description that is too short gives a poor prompt.

## 9. Levels and precautions

| Level | Content | Typical size |
|---|---|---|
| `mini` | card, brief, modules without image or sound | ≈ 0.6 MB |
| `standard` (default) | + frames of the sequences and transitions, dimensioned plans, palette, sheet, resynthesized sound | 3 to 5 MB |
| `full` | + blueprint, analysis, `blueprint.json` in `docs/`; with `--assets`, the extracted resources | depends on the resources |

- The frames and, even more, the extracted resources (`--assets`) are pieces of the original video: they serve as reference. Reuse them in another video only if you have the right to.
- The soundtrack supplied is the **resynthesis**, never the original track.
- The fonts are not included: `bricks/typography/` says which ones and with what certainty.
- `capy` is not in the package. The README and `index.json` → `external_tools` say so, with what can be done without it.
- `--zip` produces `export.zip` next to the folder.
