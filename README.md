<p align="center">
  <img src="brand/banner.png" alt="Capy Motion — video reverse engineering" width="100%">
</p>

# Capy Motion

A skill for [Claude Code](https://claude.com/claude-code) and other coding agents that takes a video apart frame by frame: how it is made, why it works, and how to make another one of the same kind.

```bash
npx skills add freezer71/capy-motion
```

<p align="center">
  <img src="demo/capy-motion-film.gif" alt="A short film made with Capy Motion: a clip taken apart into its layers, shots, camera and colors, each part packed as a brick that can be reused on its own." width="100%">
</p>

*Made with the skill itself.* It took apart a [launch film](https://x.com/higgsfield_ai/status/2128999630969213057) and kept only its way of moving: its beat grid, where its key moments fall, its transitions and camera moves. An agent that never saw that film then made this one from the transposition package, on a story of our own.

You give it a link or a file (ad, explainer, motion design, reel, trailer). It measures everything that can be measured, locally, with its toolbox `capy`, then writes:

- **a reproduction blueprint**: cuts, camera, animation curves, colors, fonts, on-screen text, music, sound effects, all timed to the frame;
- **an analysis**: the hook, the rhythm, the references, and the recipe to reuse for another product;
- **an export package**: summary card, drawing rules, model tableaux, prompts ready to hand to a coding agent or a video model;
- and, on request, **a reproduction** made without seeing the original and then compared to it in numbers, or **a transposition** for your own product.

> You don't watch a video. You measure it.

## See it work

<p align="center">
  <img src="demo/side-by-side.gif" alt="Left: the original film. Right: its reproduction from the blueprint alone." width="100%">
</p>

**Left**: "Abstract Motion graphics" by I-Cheng Lee, the whole film, 31 seconds ([CC BY 3.0](https://creativecommons.org/licenses/by/3.0), [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Abstract_Motion_graphics.webm)). **Right**: the same film remade by agents that never saw it, from the blueprints other agents wrote with this skill. It is a first pass: nothing was corrected or retouched.

What the blueprints hold is the film as numbers: 15 tiles, 24 ticks, a starburst of 15 rays turning 0.235° per frame, a fan of 26 rays, a network of 32 lines and 15 dots, a tunnel of 17 squares with their size on every frame, ten paper folds on one 10-frame curve.

<p align="center">
  <img src="demo/measured.png" alt="Four series measured frame by frame: a fold curve, the growth of the 17 squares, their rotation, the two ends of a bar." width="100%">
</p>

| What came through | What did not |
|---|---|
| the colors, the background gradient and the shading rule (palette within ΔE 0.4) | one sequence of soft outlines, measured on one axis only and drawn at the wrong sizes |
| the count and the geometry of every figure | how things leave: of 14 tile exits, one curve was measured and 13 were guessed |
| the timing over the whole film (activity curves correlate at 0.99, no lag) | fades and in-between shapes: seen, not measured |
| the rotations, at their measured speeds | hatching 2 to 3 px out of phase |

On this film the tools also made mistakes of their own: `capy motion` reported a camera, with zooms up to ×114, in a film that has none, and `capy shots` reported cuts in one continuous take. The agents had to prove both wrong by measurement. And the demo says nothing about sound or text, because this film has neither. The full account, with the blueprints, the numbers and the frames that went wrong, is in [`demo/`](demo/README.md).

## Contents

- [See it work](#see-it-work)
- [Install](#install)
- [Use](#use)
- [How it works](#how-it-works)
- [What you get](#what-you-get)
- [Limits](#limits)
- [The repository](#the-repository)

## Install

### What you need

| Tool | Role | Install (macOS) |
|---|---|---|
| A coding agent | runs the skill | [Claude Code](https://claude.com/claude-code), or any agent supported by `npx skills` |
| Node.js | runs `npx skills`, and the render engine when a video is remade | `brew install node` |
| `uv` | creates the toolbox's Python environment | `brew install uv` |
| `ffmpeg` | reads and encodes videos | `brew install ffmpeg` |
| `yt-dlp` | downloads a video from a link | `brew install yt-dlp` |

The skill is developed and tested on macOS (Apple Silicon). On-screen text is read with Apple Vision; elsewhere it falls back to `tesseract`, and that path has not been put to the test.

### With `npx skills`

```bash
npx skills add freezer71/capy-motion                      # in the current project
npx skills add freezer71/capy-motion -g                   # for every project (user directory)
npx skills add freezer71/capy-motion -g -a claude-code    # for Claude Code only
```

Then open a new session of your agent: the skills `capy-motion`, `capy-remake` and `capy-list` are in its list. `capy-remake` and `capy-list` need `capy-motion` next to them (they use its toolbox): install all three.

### By hand

```bash
git clone https://github.com/freezer71/capy-motion.git
mkdir -p ~/.claude/skills
ln -s "$PWD/capy-motion/skills/capy-motion" ~/.claude/skills/capy-motion
ln -s "$PWD/capy-motion/skills/capy-remake" ~/.claude/skills/capy-remake
ln -s "$PWD/capy-motion/skills/capy-list" ~/.claude/skills/capy-list
```

### Check

```bash
~/.claude/skills/capy-motion/scripts/capy.sh selftest
```

The first call installs Python 3.12 and the dependencies into the skill's `scripts/.venv` (about 460 MB); `uv` also keeps its downloads in its own cache. The self-test then builds a synthetic video whose truth is known, analyzes it and compares: it must end on `55/55 checks passed`. It takes about a minute, plus the installation time the first time.

For a project-level install, the path is `.claude/skills/capy-motion/scripts/capy.sh`.

### Remove

```bash
npx skills remove capy-motion capy-remake capy-list   # when installed with npx skills
rm ~/.claude/skills/capy-motion ~/.claude/skills/capy-remake ~/.claude/skills/capy-list   # when linked by hand (the links only)
rm -rf ~/.cache/vre                        # the fonts downloaded by capy fonts-fetch
```

## Use

### In Claude Code

Ask in your own words, or call the skill by name:

```
/capy-motion https://www.youtube.com/watch?v=…
```

| You ask | You get |
|---|---|
| "Analyze this video: <link>" | the full extraction, the reproduction blueprint and the analysis |
| "What font is this? What tempo? What does the camera do at 0:05?" | a measured answer, with the frame number |
| "Why does it work?" | the hook, the rhythm, the references, the recipe |
| "Export the analysis" | the reusable package, proofread by a consistency check |
| "Reproduce it" | a reproduction made without seeing the original, compared in numbers |
| "I want the same for my product" | a transposition: same techniques, your story, your assets |

A full study is long: extracting a 20-second video takes a few minutes, the frame-by-frame study and the writing much longer. For a precise question, one measurement is often enough.

### The way back: make a video from a package

`capy-remake`, the second skill of the repository, goes the other way: from a video already taken apart, a new one.

```
/capy-remake <package> [prompt]
```

The package is the name of an analysis (`launch-film`) or the full path of an analysis folder, an export folder or an `export.zip`. The prompt is whatever you want the new video to be about.

```
/capy-remake                # no argument: lists your analyses, export packages and the videos made from them
/capy-remake launch-film
/capy-remake launch-film a video for https://example.com that shows how the booking works, brand assets in ~/work/example-brand
```

- **No prompt**: the same video, remade from its blueprint by an agent that never sees the original, then compared to it.
- **With a prompt**: it reads the sites and folders you name, writes a scenario on your subject with the reference's motion, rhythm and transitions, and **stops for your approval**. Once you say go, an agent that never sees the reference makes the video, and you get the side-by-side review kit to judge it.

### What is already there

`capy-list`, the third skill, shows what you have: the videos taken apart, their export packages and the videos made from them, each with its full path.

```
/capy-list                  # everything
/capy-list exports          # only the analyses that have an export package
/capy-list videos launch    # the videos made, whose name contains "launch"
```

### By hand

The toolbox also works on its own, from any folder: everything it writes goes into one folder for the whole machine, `~/capy-motion/` (set `CAPY_HOME` to put it elsewhere, or add `--here` to `all`, `ingest` or `remake` to keep a project in `./capy-motion/` of the current folder).

```bash
CAPY=~/.claude/skills/capy-motion/scripts/capy.sh
A=~/capy-motion/analyses

$CAPY --help                                  # the 56 commands
$CAPY <command> --help                        # the options of one command
$CAPY all "<link or file>"                    # full extraction → ~/capy-motion/analyses/<name>/
$CAPY strip $A/<name> --from f60 --to f84     # an animation, frame by frame
$CAPY export $A/<name> --zip                  # the reusable package → ~/capy-motion/analyses/<name>/export/
$CAPY review $A/<name> my-video.mp4 --open    # your video against the reference, side by side
$CAPY list                                    # what is there: analyses, export packages, videos made, with their paths
$CAPY remake <name> "a video for my site…"    # the way back → ~/capy-motion/transpositions/<name>/
```

Every command is detailed in [`skills/capy-motion/references/tools.md`](skills/capy-motion/references/tools.md).

## How it works

Two ideas carry the method.

1. **Claude does not see motion and hears nothing.** It sees still images and reads numbers. `capy` produces both: strips of consecutive frames, camera trajectories, easing curves, exact colors, dated text, the beat grid of the music. Every statement rests on a measurement, quoted with its frame number (`f123`), or on an image that was actually opened.
2. **A blueprint is complete when someone who has never seen the video can remake it.** That is the test: an agent that only has the blueprint remakes the video, the two are compared, and every gap points to a piece of information that was missing.

The work follows seven steps, described in [`skills/capy-motion/SKILL.md`](skills/capy-motion/SKILL.md):

| Step | What happens | Main commands |
|---|---|---|
| 1. Extract | cuts, camera, colors, sound, text, rhythm | `all`, `transcribe`, `tags` |
| 2. Study | every tableau surveyed in full, layer by layer; what moves, and how | `strip`, `regions`, `layers`, `pieces`, `rules` |
| 3. Write the blueprint | trajectories, fonts, sound cue sheet, frame-by-frame timeline | `campath`, `font`, `cues`, `blueprint` |
| 4. Analyze | why it works, the recipe to reuse | — |
| 5. Reproduce | a fresh agent remakes the video from the blueprint alone; comparison | `synth`, `compare` |
| 6. Export | the reusable package, brick by brick | `export` |
| 7. Transpose | the same for another product, then a side-by-side review | `kit`, `cutout`, `review` |

## What you get

Each video has its analysis folder, in `~/capy-motion/analyses/` wherever you run the command (the videos made from it go next to it, in `~/capy-motion/reproductions/` and `~/capy-motion/transpositions/`; `CAPY_HOME` moves the whole folder):

```
~/capy-motion/analyses/<name>/
├── OVERVIEW.md                    summary of the measurements
├── BLUEPRINT.md, blueprint.json   the reproduction blueprint
├── ANALYSIS.md                    why it works, references, recipe
├── notes/study.md                 the study notes, frame by frame
├── tableaux/                      one survey per tableau: card, vector drawing, motion notice, rules
├── export/                        the reusable package: card, bricks, one module per sequence
└── source/, data/, frames/, viz/, probes/    the video, the measurements, the sheets
```

## Limits

- **Sound is not listened to.** Tempo, key, levels and timings are measured; the genre and the nature of a sound effect are labels from a model. The track is not identified by its title.
- **Motion is not seen.** It is read from still frames and curves. A video that was made gets judged by a person, with the review kit (`capy review`).
- **A font is "the closest one available"**, with a similarity score.
- **Filmed or generated shots** embedded in a video are described, not remade.
- **Long videos** (more than two or three minutes) are extracted in full, but reading the on-screen text becomes very slow and several outputs are designed for short videos driven by music.
- **Rights.** A reproduction is a way to understand. It reuses a third party's brand and texts: it is not published as is. For public use, apply the recipe to your own brand.

Everything runs locally. The network is only used to download the video, free fonts (`capy fonts-fetch`, into `~/.cache/vre/fonts`) and, the first time they are needed, the transcription model (about 2.5 GB) and the sound-tagging model (about 0.8 GB), kept in the Hugging Face cache; every download is announced.

## The repository

```
capy-motion/                  the repository
├── skills/capy-motion/       the skill that takes a video apart
│   ├── SKILL.md              the instructions the agent reads: the method, the table of tools
│   ├── references/           tools, study method, typography, sound, analysis grid, reproduction, export, transposition, vocabulary
│   ├── assets/               blueprint and analysis templates, briefs, render engine, review page
│   └── scripts/              the toolbox: capy.sh (launcher), capy/ (Python package), heavy/ (heavy tools, isolated)
├── skills/capy-remake/       the way back: from a package and a prompt, a new video (uses the toolbox above)
├── skills/capy-list/         what is already there: analyses, export packages, videos made (uses the toolbox above)
├── demo/                     a whole film taken apart and remade: blueprints, comparison, what went wrong
├── brand/                    the logo, the colors, the banners (see brand/BRAND.md)
└── README.md
```

Analyses, reproductions and trials are not versioned (`.gitignore`): they are heavy and made from third-party videos.
