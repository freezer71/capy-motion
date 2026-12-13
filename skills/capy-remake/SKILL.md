---
name: capy-remake
description: Capy Remake — the way back of Capy Motion. From a video already taken apart (an analysis folder, an export package, export.zip, or just its name) and a free prompt, makes a new video. Without a prompt, remakes the same video from its blueprint (clean-room reproduction). With a prompt ("a video for my site about…", a URL, a project folder), writes a scenario on your subject with the reference's motion, rhythm and transitions, stops for your approval, then has an agent that never saw the reference make the video, and prepares the review kit. Use it whenever the user wants to make, remake, reproduce or transpose a video from a Capy Motion analysis or export, says "/capy-remake", "make a video from this export", "the same video for my product", "refais la vidéo", "fais une vidéo à partir de l'export", even if they do not name the skill. Requires the capy-motion skill installed next to it.
---

# Capy Remake — from a package back to a video

`capy-motion` takes a video apart. This skill goes the other way: from what came out of it, a new video.

```
/capy-remake <package> [prompt]
/capy-remake                      # no argument: what is there to start from
```

- `<package>`: the name of an analysis (`launch-film`, searched in `~/capy-motion/analyses/`, then in `./capy-motion/analyses/` and an older `./analyses/` of the current folder), or the full path of an analysis folder, of an export package (`…/export`, `…/export-transposition`) or of an `export.zip`.
- `[prompt]`: what the new video is about, in the user's words. It may name a site to read, a project folder to take the logo and colors from, a tone, a length. **No prompt: a reproduction of the same video.**

Examples:

```
/capy-remake launch-film
/capy-remake /Users/me/capy-motion/analyses/launch-film/export.zip
/capy-remake launch-film a video for https://example.com that shows how the booking works, assets in ~/work/example-brand
```

## The toolbox

The `capy` toolbox lives in the `capy-motion` skill, installed next to this one:

```bash
CAPY="<folder of this skill>/../capy-motion/scripts/capy.sh"
[ -x "$CAPY" ] || CAPY="$HOME/.claude/skills/capy-motion/scripts/capy.sh"
```

If neither exists, say that `capy-motion` must be installed (`npx skills add freezer71/capy-motion`) and stop. For everything about the method (scenario, review, clean room), the reference is `capy-motion`: `references/transposition.md` and `references/reproduction.md`. Read the one that applies before step 2.

## Workflow

**No argument, or the user asks what exists** ("which videos did I export?", "list my exports"): run `$CAPY list` (`$CAPY list exports`, `$CAPY list videos`, a part of a name to filter) and show what it prints, absolute paths included. Then ask which package to start from and what the new video is about; stop there.

### 1. Prepare the production folder

Split the arguments: the first is the package, the rest is the prompt, kept word for word. If the prompt names an existing local folder of the product (a repository, a brand kit), pass it as `--product`.

```bash
$CAPY remake <package> <prompt…> [--product <folder>] [-o <folder>]
```

It finds the package, then writes the production folder (`~/capy-motion/transpositions/<name>/` with a prompt, `~/capy-motion/reproductions/<name>/` without; `--here` puts it in `./capy-motion/` of the current folder): the render engine, the brief for whoever makes the video (`BRIEF.md`), `NEXT.md` (the steps left), and

- **reproduction**: the blueprint (`BLUEPRINT.md`, `blueprint.json`, or the export package in `package/`), the fonts it names, the resynthesized sound if there is one;
- **transposition**: `modules/` (the bricks that do not depend on the subject, and `SCENARIO.md` to fill), `PROMPT.md` (the prompt, the sites and folders it names), `product/` if a folder was given.

If it stops with an error (name not found, several matches, a package without its analysis for a transposition), tell the user what it said and what to give instead. Read `NEXT.md`.

### 2. Transposition: gather, then write the scenario

1. **Gather the facts.** Read every site the prompt names (its pages, not only the home page) and the product folder's `INVENTORY.md` if there is one. Write in `PROMPT.md`, under "Facts gathered", one line per fact with its source: what the product does, step by step, its real texts and figures, its colors and logo. If the prompt names only a site, ask the user once for the project or brand folder (better resources than the site); if they have none, go on with the site.
2. **Write `modules/SCENARIO.md`**, following `capy-motion/references/transposition.md`, § 3: the thread (one object that travels), an event at its size on each key moment, the calm moments, the full frame, the place of each resource. Nothing invented: every text on screen comes from the facts. The motion, the rhythm and the transitions are the reference's; the story, the objects and the look are the subject's.
3. **Stop and show the scenario to the user.** In the reply: the subject in one sentence, the sequences in a short table (frames, what is seen), the on-screen texts, the resources used, and what was decided for lack of material. End with the question, in its own paragraph: "Do you approve this scenario so that I launch the making (one pass costs roughly ten dollars of agent time)?" **Do not launch the making before their go.** Apply their remarks to `SCENARIO.md` and show it again if they change the story.

For a reproduction there is no scenario: say what will be remade (format, length, what the blueprint holds, what is missing per `NEXT.md`) and ask for the go in the same way.

### 3. Make

Launch a fresh agent (a strong model; it works long) with this prompt, adapted:

> You work only inside the folder `<production folder>` (cd there first). Read `BRIEF.md` in that folder and do exactly what it asks. Never open, list or search anything outside that folder, on this machine or on the network; no git, no skills. When done, reply with a short report: what is done, what is approximate, your decisions, and the ffprobe check of the final file.

It must never receive the path of the analysis, the reference video or its address. If `node_modules` is missing in the folder, run `npm install` there first (Playwright), so the agent does not need the network.

### 4. Check and review

1. `ffprobe` the delivered file: size, frame rate, exact frame count.
2. Sheets at the frames the scenario names: `$CAPY stills <video> --frames … -o <folder>/out/sheet.jpg`. Open them: texts readable, events on their frames, resources in their place.
3. Transposition: `$CAPY review <analysis> <video> -o <folder>/review --open`. Reproduction: `$CAPY compare <analysis> <video>`.
4. Open the video for the user and say plainly what you could not judge: you do not see the motion and you do not hear the sound. Their remarks, dated to the frame, go back to the same agent in staging words, never as figures to reach; a new pass is reviewed in the same folder.

### 5. Sound, if asked

The making is silent unless the scenario says otherwise. `out/timing.json` (delivered by the maker) gives the frame of every event: place sound effects and any voice on it, then mix with ffmpeg. Never use a soundtrack the user has not chosen.

## Reporting

Give every file as a full absolute path, ready to copy. Separate what is measured, what is seen on frames, and what remains to be judged in playback. Never present a video as successful on the strength of stills or figures.
