---
name: capy-motion
description: Capy Motion — complete reverse engineering of a video (ad, explainer, motion design, reel, trailer, AI-generated video) from a URL (X, YouTube, Instagram, TikTok…) or a file — cutting, camera moves and animation curves, palette, typography and fonts, on-screen text, music (tempo, key, structure), sound effects, voice, picture/sound sync — measured frame by frame with a local toolbox (`capy`), then gathered into a reproduction blueprint precise enough to remake the video without the original, an analysis (why it works, style and references, a recipe transposable to another product), a compact export package (card, documentation, resources, ready-to-paste prompts for a coding agent, a video model or a music model) and, on request, a clean-room reproduction compared in numbers, or a transposition for another product (inventory of its resources, scenario to fill in, energy measurement, side-by-side review kit). Use it whenever the user wants to break down, reverse-engineer, analyze in detail or understand how a video is made, extract its style, storyboard, rhythm, music, font or animations, take inspiration from it for their own product, or reproduce it — even if they only say "analyze this video", "how was this made?", "why does this work?", "I want the same one for my product", "what font / music / style is this?", or paste a video link asking what makes it effective, or name "Capy Motion". Also use it to create and animate characters, real animals in their habitat, creatures or objects that come alive, and journeys over the Earth, the solar system and space; and to explain something with a film ("why does…", "how does … work"): a place in volume invented for the subject, or flat animated diagrams and charts.
---

# Capy Motion — video reverse engineering: you don't watch a video, you measure it

Two ideas carry the whole method.

1. **You do not see motion and you hear nothing.** You see still frames and you read numbers. The `capy` toolbox makes both: consecutive frames to read an animation, camera trajectories, easing curves, exact colors, texts dated to the frame, the beat grid of the music. Everything you write rests on a measurement (with its frame number, `f123`) or on a frame you actually opened.
2. **A blueprint is complete when someone who has never seen the video can remake it.** That is the test: a "clean room" reproduction, made by an agent that has only the blueprint, then compared to the original with the same tools. Each gap points to a piece of information the blueprint was missing.

## When to use this skill

- Break down a video: how it is made, what style, what animations, what typography, what music, what rhythm.
- Understand why it works and how it explains its product.
- Draw a recipe from it for another product, or reproduce it.
- Answer a precise question ("what font?", "what tempo?", "what does the camera do at 0:05?"): a single command is often enough, see the table of tools.

This skill is not for writing the script of a new video or for generating shots with a video model: for that, the `video-pedagogique` and `prompt-video-ia` skills if they are installed. It supplies them with material.

## Guiding principles for answers

- **Measure before asserting.** Cite the frame (`f79`), the value, and the tool when it is not obvious.
- **Three levels, never mixed**: *measured* (a tool says so), *observed* (it can be seen on a given frame), *interpreted* (hypothesis, with its clue). Sound is never "heard": it is measured or labeled by a model.
- **Look at your check images.** Every tracking or measuring tool produces a sheet: open it before believing the number.
- **Take notes as you go** in `notes/study.md` of the analysis folder: a complete study is long, and what is not written down is lost.
- **Everything local.** The network is used only to download the video, free fonts and, once, models (transcription, sound tagging): it is announced each time.
- **Have someone else judge what you cannot judge.** A made video (reproduction, transposition, new pass) is delivered with its review kit (`$CAPY review`), not with a "it is well reproduced": the person watches the two videos side by side, jumps from one gap to the next, and their remarks come back to you dated to the frame.
- **Deliver files**, and in the answer a short summary: what was found, where the files are, what was not checked.

## Getting started

The toolbox is in `scripts/` of this skill. A single entry point, which installs its Python environment on the first call (it needs `uv`, `ffmpeg`, `yt-dlp`):

```bash
CAPY="<folder of this skill>/scripts/capy.sh"
$CAPY --help                      # all the commands
$CAPY selftest                    # checks the installation on a synthetic video with known ground truth (≈ 1 min)
$CAPY all "https://x.com/…/status/…"   # full extraction → ~/capy-motion/analyses/<name>/
```

Everything goes into **one folder for the whole machine**, `~/capy-motion/` (`analyses/`, `reproductions/`, `transpositions/`), whatever the current folder: `$CAPY list` and `/capy-remake <name>` find it from anywhere. `CAPY_HOME` moves it; `--here` (on `all`, `ingest`, `remake`) keeps a project in `./capy-motion/` of the current folder instead. Give the user absolute paths.

Each video has its **analysis folder**: `source/` (video and metadata of the post), `data/` (measurements in JSON), `frames/` (sheets, keyframes), `viz/` (timelines, palettes, spectrograms), `probes/` (outputs of the on-demand tools), `notes/`, then the deliverables `OVERVIEW.md`, `blueprint.json`, `BLUEPRINT.md`, `ANALYSIS.md`.

## Standard workflow

Do not skip a step: each one rests on the previous one. For a one-off question, steps 1 and 2 are enough, limited to what is asked.

### 1. Extract

```bash
$CAPY all <url or file>           # ingest, shots, sheets, keyframes, motion, color, audio, text, rhythm, overview
$CAPY transcribe <folder>         # if there may be a voice
$CAPY tags <folder>               # puts words on the music and the sound events
```

Read `OVERVIEW.md` in full, then open `frames/sheets/overview_*.png` and `viz/timeline.png`. You now know what kind of video it is (edited with cuts, continuous animation, mixed), its length in bars, its colors, its texts. Nothing is understood yet.

### 2. Study, frame by frame

Follow `references/study-method.md`. In short:

1. Go through **the whole** video in frame strips (`$CAPY strip`) and write what you see, frame by frame, in `notes/study.md`. You come out of it with a table of sequences.
2. For each tableau (each shot, each state of a long take): **survey it in full**, summarizing nothing. `regions` cuts the frame into all its shapes; you file them into named elements and depth layers (background, midground, subject, foreground, overlay) in `notes/tableaux/<name>.json`; `layers` writes the card, one plan per layer and one detail per element, and rejects the survey as long as a share of the frame is left without an element. It is this survey, not a description in sentences, that carries the style: without it, whoever remakes the video can only guess the drawing. A card describes a still frame: once the tableaux are surveyed, `pieces --all` measures what moves around each one (how each element enters and exits, what lives while the tableau holds, what stays on screen when the scene slides) and writes its notice, the sheet of its states and one strip per moving piece.
3. For each sequence: **look** (`strip`, `zoom`, `frame --grid`) → **name** each element and each move → **measure** (layout: `layout`, `measure`, `pick`; motion: `campath`, `track`, `watch --follow`, `ease`; text: `text`, `ocr`, `font`; sound: `spectro`) → **note**.
4. Check your key events against the music: `$CAPY rhythm <folder> --events "15:title,79:click,113:video revealed"`.

The level of detail aimed at: anything a reproducer would have to guess is a gap.

### 3. Write the reproduction blueprint

```bash
$CAPY campath <folder> --from f61 --to f375 --ref f172 --every 3   # one trajectory per scene with a moving camera
$CAPY fonts-fetch ; $CAPY font <folder> --t f40 --box x,y,w,h --text "…"   # closest font for each role
$CAPY cues <folder>                                                 # editable sound cue sheet
$CAPY blueprint <folder>                                            # gathers the measurements into blueprint.json
```

Then write `BLUEPRINT.md` from `assets/blueprint-template.md`: conventions and spaces, structure, visual system (colors, typography, effects), dimensioned components, frame-by-frame timeline of each scene, embedded media described, soundtrack, priorities. Fill in `blueprint.json` the sections that only the eye can fill (`tokens`, `fonts`…), and **store as data what another agent must not have to guess**: `scenes` (the space of each scene: the screen, or the world of a trajectory), `components` (the elements dimensioned in that space) and `mechanics` (each animated device as tables: counts, start and end frames, paths). What stays in sentences in the blueprint does not go into the export package: two agents who had only the package had to guess a layout and the number of pieces in a cycle that had in fact been measured. Shape of these sections: `references/export.md`, § 4.

### 4. Analyze

Write `ANALYSIS.md` from `assets/analysis-template.md`, with the grid of `references/analysis-grid.md`: the hook, the way the message is explained, the rhythm (bar-by-bar table), the mood, the references and the probable production, and above all **the transposable recipe** — what is the technique, separated from what is the brand.

### 5. Reproduce and compare (when asked, or to prove the blueprint)

Follow `references/reproduction.md`: a `~/capy-motion/reproductions/<name>/` folder that contains only the blueprint, the render engine (`assets/renderer/`), the fonts and the resynthesized soundtrack (`$CAPY synth`); a fresh agent, launched with `assets/reproduction-brief.md`, which never sees the original; then

```bash
$CAPY compare <analysis folder> ~/capy-motion/reproductions/<name>/out/reproduction.mp4
```

A good score is not enough: read the exhaustive check, look at `details_full_resolution_*.png`, have all the frames reviewed (`compare --all-frames`) by a fresh agent, then measure the original where it diverges (`glow`, `bands`, `zoom`) and correct **the blueprint** with numbers. Start again. Two levels of proof, to be stated clearly: *strict clean room* (descriptions only, substitute media, resynthesized sound) and *with extracted resources* (`$CAPY assets` for the embedded shots, original sound track). It is long and costly: warn the user before committing to it if they did not ask for it. To look at a precise frame of the rendered file without analyzing it, `$CAPY stills`; to have it judged in playback by the user, `$CAPY review <analysis folder> <reproduction>` (step 7, review).

### 6. Export (to reuse the analysis)

When the user wants to reuse the video — remake it elsewhere, transpose its recipe, give it to a generation model — condense the analysis into a package:

```bash
$CAPY export <analysis folder> --init     # skeleton of notes/export.json: what is judged
$CAPY export <analysis folder> --zip      # card.json, CARD.md, prompts/, assets/, bricks/, sequences/ → export/
$CAPY export <analysis folder> --only transitions,sound --sequence 2   # only these modules → export-selection/
$CAPY export <analysis folder> --check    # rereads a package already written, without rewriting anything
```

The package is modular: one standalone brick per dimension (transitions, camera, layout, mechanics, music, style…) and one module per sequence, so as to take only what is of interest (`--list` shows them). Each piece of data and each file exists in it only once. Write `notes/export.json` from your analysis (theme, role of each sequence, transitions, motion vocabulary, rules, English versions for the video models) before running the export: without it the package contains only what is measured, and the command lists what is missing. The export rereads its package before handing back: it must not contradict itself, cut a text, or repeat itself, and the command exits with an error otherwise. A rejected package is corrected in the analysis (a written rule left on an old number, a misread text), not in the package. Then open the dimensioned plans of `bricks/layout/`: each box must fall on its element, otherwise a dimension or a space is wrong. This check does not see a written sentence that the measurements contradict: before handing over a package that will be used to remake the video, have it **read blind** by a fresh agent that has only this folder and about fifteen precise production questions (`references/export.md`, § 6); correct at the source what it finds. Reread `CARD.md` and the prompts, then give the user the path of the package and tell them which file to start with depending on their goal. Details: `references/export.md`.

### 7. Transpose for another product ("the same one for my product")

Follow `references/transposition.md`. It is not a reproduction: the story changes, only the kind of animation, the rhythm and the sound remain.

```bash
$CAPY export <analysis folder> --transpose -o ~/capy-motion/transpositions/<product>/modules   # the bricks without the subject, and SCENARIO.md to fill in
$CAPY kit <project folder> -o ~/capy-motion/transpositions/<product>/product                  # what the product owns: animations, photos, fonts, colors, where it is used
$CAPY cutout <animation on a plain background> -o …                             # characters and objects cut out, frame by frame
$CAPY stills <the delivered video> --frames 1,7,15,300-312 -o …                  # check of the scenario: the frames it names, pulled from the final file
$CAPY review <analysis folder> <the delivered video> -o ~/capy-motion/transpositions/<product>/review --open
                                                                               # review: energy measurement, then the kit to have judged (side by side, sheets, page)
```

Four rules, each paid for by a failed trial. **Ask for the project folder**, not just the public website: the brand resources are there, in better quality. **Write the scenario from what the product really does**, on the grid and the key moments of the reference, inventing nothing. **Do not hand the energy meter to the agent that makes the video**: it receives the cue sheet (where the key moments are), the measurement is done at review. **Never judge the result on still frames**: `review` measures the energy and prepares the review kit; check the scenario on sheets, then open the kit's `index.html` for the user, telling them what you could not judge. Their remarks, copied from the page, each carry their frame number: it is these, translated into staging words, that you hand back to whoever makes the video. Review each new pass in the same folder: the table of passes builds itself.

### 8. Create and animate characters

Any request with a character (a person, an animal, a fantastic creature, an object that must act) goes through `references/characters.md`. Do not draw a character by hand: choose bricks, invent with `build`, `parts` and `art`, have the **sheet approved**, then write one line per beat.

```bash
$CAPY character bricks                 # everything that can be chosen
$CAPY character init <folder>          # cast.js (who plays) and scene.js (what happens), with an example
$CAPY character sheet <folder>         # five angles, six moods: STOP, have it approved
$CAPY character check <folder>         # feet, pelvis, chest, head, hands, jumps
$CAPY character render <folder>        # the video; `pose` gives a still for a slide or a page
$CAPY character style                  # six finished scenes in six styles, from flat to realistic, to adapt: see section 8 of the reference
```

### 9. Animals in nature, the Earth and the sky

A nature film, real animals doing what they really do, a trip over the globe, the solar system or a nebula: follow `references/world.md`. Start each gesture from real footage, and check on stills what is attached, what pushes, what is free.

```bash
$CAPY world init <folder>              # the engine, trip.js (the journey), an example scene with its sound
$CAPY world species <folder>           # the sheet of the animals that exist
$CAPY world check <folder>             # planted feet, scenes drawn over their whole length, legs against ground
$CAPY world render <folder> [piece]    # the film with its sound; one piece, or --stills, to look first
```

### 10. Explain: a film that makes something understood

Why a thing happens, how it works, what it is made of: follow `references/explain.md`. Invent a place for the subject (point of view, matter, light, journey) in `WORLD.md`, build it in volume, and let the camera show it; never a decorated diagram. Flat diagrams, charts, a hand that draws, a punchy post: `references/explain-flat.md`, when the user asks for that. Never invent a number: every chart carries its source. Someone on screen, in volume: model them in one skin and make them act with `references/volume-character.md` (Blender), and show the character alone before any film.

```bash
$CAPY explain init <folder> [--format 9:16]   # the stage and a bare film to replace (--genre calm|punch|story|notebook: the flat ones)
$CAPY explain voices --lang fr -o <folder>/voice/samples   # a voice-over: ask the user which provider, let them listen and choose (references/explain.md, § 6)
$CAPY explain voice <folder> --pick provider:voice   # the lines spoken, the second of every word
$CAPY explain render <folder> --stills 0,2,5 --sheet   # look first: one numbered sheet
$CAPY explain closeups <folder>        # every object alone, from four sides: gaps, floating parts
$CAPY explain check <folder>           # every frame played: empty or flashing pictures, words cut, parts that float, a camera through a wall
$CAPY explain render <folder>          # the film, with its sound
```

### 11. Make a video from a package (the way back)

The other skill of this repository, `capy-remake`, does the reverse of steps 1 to 6: from an analysis or an export package and a free prompt, a new video. `/capy-remake <package> [prompt]`. Without a prompt it prepares a clean-room reproduction; with one, a transposition on the user's subject, and it stops after the scenario for the user's go. The mechanical part is a command of this toolbox:

```bash
$CAPY remake <analysis name | analysis folder | export/ | export-transposition/ | export.zip> [prompt…] [--product <folder>] [-o folder]
```

**Before delivering any video you made** (reproduction, transposition, characters, journey), have it reviewed with the sibling skill `/capy-check`: a fresh agent looks at every subject part by part, in close-up, for anatomy, gestures, contacts and coherence. The measuring tools do not see a badly drawn mouth or a hand that holds nothing.

`$CAPY list` (the third skill, `/capy-list`, runs it) shows what is already there, with absolute paths: the analyses, their export packages, and the videos made from them (`list exports`, `list videos`, a part of a name to filter, `--json`).

It writes the production folder: render engine, brief for whoever makes the video (`BRIEF.md`), `NEXT.md` (the steps left), and either the blueprint (reproduction) or `modules/` with `SCENARIO.md` to fill and `PROMPT.md`, the prompt kept word for word with the sites and folders it names (transposition).

## The toolbox at a glance

| Need | Command | Output |
|---|---|---|
| Extract everything at once | `all` | analysis folder + `OVERVIEW.md` |
| Fetch and probe a video | `ingest` | `meta.json`, audio as wav |
| Cuts, transitions, pops, pauses | `shots` | `data/shots.json` |
| Overview / keyframes | `sheets`, `keyframes` | sheets in `frames/sheets/` |
| Read an animation frame by frame | `strip` | strip of consecutive frames |
| Sheet of frames from any video file or folder of images, without an analysis folder; a second video underneath | `stills` (`--against`) | numbered sheet: precise frames, ranges, cropped detail with markers |
| See a detail, read positions | `zoom`, `frame --grid` | enlarged details, graduated frame |
| What changed, which way it went | `diff`, `trail` | difference map, trail |
| Camera moves and their curves | `motion` | `data/motion.json`, `viz/motion.png` |
| Reproducible camera trajectory | `campath` | keyframes `zoom, tx, ty` relative to a reference frame |
| Link two frames of the same scenery | `align` | exact zoom and offset, without drift |
| Track an element, fit its curve | `track`, `ease` | trajectory, `cubic-bezier`, spring |
| At which frame it changes in a zone | `watch --follow` | moments of change, successive states |
| Palette, accents, background, grain | `color` | `data/color.json`, `viz/palette.png` |
| Exact color, edge, gradient, glow | `pick`, `profile` | hexadecimal, segments along a line |
| Dimensions of an element, inventory of a frame | `measure`, `layout` | box, radius, fill, glow; blocks and media |
| All the shapes of a drawn frame | `regions` | each flat and each gradient: box, tint, stops, silhouette, nesting; numbered map, frame in flats |
| List of the tableaux to survey, and status of the survey | `tableaux` | one held frame per shot and per state of a long take; `--status`: the table of surveyed tableaux, and what is left |
| Survey of a tableau by depth layers | `layers` | card per layer and per element (box, share of the frame, tones, tints), one plan per layer, one detail per element; fails if the frame is not filed in full |
| Construction rules of a video: what repeats from one tableau to the next | `rules` | `tableaux/rules/RULES.md`: the shading (a base, its shadow shape, its light shape, per material), the dimensions of the overlay, the templates per family, the detail density per role and per size, the shape vocabulary; one sheet of examples per role |
| What moves in a surveyed tableau: dated entries and exits, entry curve frame by frame, moving pieces, pivot, loop, attachment to the scenery or to the screen | `pieces` | `tableaux/<name>/MOTION.md`, `motion.json`, `motion.jpg` (the states of the tableau, from the start to the end of its range), `pieces/` (one strip per element that enters, exits or moves); the card and the rules take it up |
| Vector drawing of a tableau: its outlines, not just its boxes | `layers` (`drawing.svg`) | each measured shape as a path, filed by layer and by element, in its tint or its gradient; fidelity to the frame quantified in the card; `--all` redoes all the cards |
| Glow around an element: permanent or flash | `glow` | resting level, flashes (start, peak, end), color, reach |
| Animated background (bands of light sweeping the screen) | `bands` | position, strength, width, slant frame by frame |
| Small objects in flight (coins, particles) | `dots` | position, size and count frame by frame, in world space |
| Map of a scatter of objects (constellation, crowd) | `blobs` | position, size, color and frame of appearance of each object, in world space |
| Texts over time, sizes, entries/exits | `text`, `ocr` | `data/text.json`, `viz/text_timeline.png` |
| Closest font | `font`, `fonts-fetch` | measured ranking + comparison sheet |
| Music, sound effects, levels, beat grid | `audio`, `spectro` | `data/audio.json`, annotated spectrograms |
| Voice, nature of the music | `transcribe`, `tags` | `data/speech.json`, `data/audio_tags.json` |
| Picture/sound sync, bar by bar | `rhythm` (`--events`) | `data/rhythm.json`, `viz/timeline.png` |
| Numeric skeleton of the blueprint | `blueprint` | `blueprint.json` |
| Remake a soundtrack | `cues`, `synth` | `audio_cues.json`, wav |
| Substitute images for the embedded media | `media` | images generated locally from their descriptions |
| Extract the background alone of a sequence (glows, bands, veils) | `plate` | series of small images of the background, without texts or objects |
| Extract the embedded media themselves | `assets` | shot rectified frame by frame following the camera, thumbnails, logo |
| Reusable package: card, documentation, prompts, resources | `export` | `export/` (3 to 5 MB, about ten with the sheets and the model tableaux): `card.json`, `CARD.md`, sixteen bricks, one module per sequence; reread by a consistency check (`--check`) |
| Have something else drawn in the same style | `export --only drawing` (or `--transpose`) | `bricks/drawing/`: the direction page, the construction rules, one sheet per role, model tableaux as vector drawings, the brief to fill in |
| Layout and mechanics, with nothing to guess | `export` (bricks `layout`, `mechanics`) | spaces, dimensioned elements, on-screen boxes at the keyframes, dimensioned plans; devices as tables and paths frame by frame |
| Energy: key moments, what moves in the frame, density of the sound | `energy` | profile and cue sheet of the key moments; `--against`: the measurement alone of another video (gaps per sequence, second by second, key moments found) |
| Review a made video and have it judged: transposition, reproduction, new pass | `review` | the energy measurement, then the kit: synchronized side-by-side video, sheets on each key moment and each gap, a page to jump from one gap to the next and write down remarks, table of passes |
| Package for another subject: bricks without the story, scenario to fill in | `export --transpose` | `export-transposition/`: `SCENARIO.md`, `bricks/` |
| The way back: a production folder from an analysis or an export package, to reproduce it or to make a video on another subject from a prompt | `remake` | `BRIEF.md`, `NEXT.md`, the blueprint or `modules/` + `SCENARIO.md` + `PROMPT.md` |
| Resources of a product: animations, images, fonts, colors, where they are used | `kit` | `INVENTORY.md`, sheets |
| New characters in the same style, animated with verbs: humans, animals, dinosaurs, dragons, objects that come alive (a CV, a pencil, a logo) | `character` (`bricks`, `init`, `sheet`, `check`, `render`, `pose`) | a working folder; one sheet per character, the scene as a video, poses as transparent SVG or PNG |
| Real animals in their habitat, a journey over the Earth, the solar system, a nebula, with sound | `world` (`init`, `species`, `check`, `sound`, `render`) | a working folder; one scene per place, the whole film; only what changed is rendered again |
| A film that explains: a place invented for the subject, in volume; or flat: diagrams, charts with their sources | `explain` (`init`, `voices`, `voice`, `closeups`, `check`, `sound`, `render`) | a working folder; the film |
| Cut out an animation or an image on a plain background | `cutout` | transparent PNG series, check sheet of the edge |
| Fidelity of a reproduction | `compare` | scores per dimension, exhaustive check (frame by frame, motion, waveform), sheets and side-by-side video; `--all-frames` to review every frame |
| What is already there: analyses, export packages, videos made from them | `list` | absolute paths, sizes, formats; `--json` |
| Check the installation, quantify the precision | `selftest` | 98 checks on a synthetic video (a few less without text reading), study, export, transposition, way back and review tools included |

Details of each command, options, limits: `references/tools.md`.

## Architecture of the skill — where to look for what

| Topic | File |
|---|---|
| Each command: role, options, outputs, limits | `references/tools.md` |
| Studying frame by frame: strategy, measurements, traps already met | `references/study-method.md` |
| Typography: reading the text tracks, identifying a font | `references/typography.md` |
| Sound: reading the analysis, the cue sheet, what can and cannot be asserted | `references/audio.md` |
| Why it works, references, transposable recipe | `references/analysis-grid.md` |
| Clean-room reproduction, render engine, comparison | `references/reproduction.md` |
| Export package: contents, layout and mechanics to store in `blueprint.json`, consistency check, what must be written, prompts | `references/export.md` |
| Transposing for another product: resources, scenario, production, review | `references/transposition.md` |
| Characters: creating, inventing, animating, checking the movement | `references/characters.md` |
| Real animals in their habitat, journey over the Earth and out to the nebula, their sound | `references/world.md` |
| Explaining with a film: inventing the world, light, matter, journey, voice, checks | `references/explain.md` |
| A character in volume for such a film: one skin, rigged, lip sync, checks (Blender) | `references/volume-character.md` |
| The flat films: which form for which idea, the kit, charts | `references/explain-flat.md` |
| The same with impact: close camera, huge words, hits on the beat, sound | `references/explain-punch.md` |
| The same as a story: people who act, a place, a wrong belief turned round | `references/explain-story.md` |
| The same drawn by a hand on a page, step by step | `references/explain-notebook.md` |
| Exact words to describe cuts, camera, animations, typography, sound | `references/vocabulary.md` |

## Ready-to-use templates

| Template | File |
|---|---|
| Reproduction blueprint | `assets/blueprint-template.md` |
| Analysis report | `assets/analysis-template.md` |
| Brief for the reproducing agent | `assets/reproduction-brief.md` |
| Brief for an agent that surveys a batch of tableaux | `assets/tableau-survey-brief.md` |
| Render engine (HTML page → video, motion blur) and animation library | `assets/renderer/` |
| Review page, filled in by `review` (side-by-side player, timeline of the measurements, remarks to copy) | `assets/review/index.html` |

## Cross-cutting warnings

- **Sound is not listened to.** Tempo, key, levels and moments are measured; the genre and the nature of a sound effect are model labels; the timbre is not described. The track is not identified by its title.
- **A font is "the closest available"**, with a score. Above 0.85 similarity and clearly ahead of the next one, it is very probably the right one; otherwise it is a substitute.
- **Embedded media** (filmed or generated shots) are described, not remade: a reproduction replaces them with substitutes, and says so.
- **Automatic measurements have blind spots**: thin text on a gradient, very blurry frames, very small events. The table of traps in `references/study-method.md` lists them; the study by eye catches them.
- **Long videos** (more than two or three minutes): extract everything, but study frame by frame only the requested or representative passages, and say so.
- **Rights.** A reproduction is for understanding. It takes up a third party's brand and texts: it is not published as is. For public use, apply the recipe to your own brand.
- **Cost.** Every frame opened counts: prefer the numeric outputs when the question is "when" or "where", and crops over full frames.

## Sources

- ffmpeg and ffprobe: https://ffmpeg.org/documentation.html
- yt-dlp: https://github.com/yt-dlp/yt-dlp
- OpenCV: https://docs.opencv.org/
- librosa: https://librosa.org/doc/latest/
- Apple Vision, text recognition: https://developer.apple.com/documentation/vision/recognizing-text-in-images
