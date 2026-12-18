<p align="center">
  <img src="brand/banner.png" alt="Capy Motion, a motion framework for coding agents" width="100%">
</p>

# Capy Motion

**Make animated videos by talking to your coding agent.** Describe a film, or show it one you like. Capy Motion gives [Claude Code](https://claude.com/claude-code) and other agents what they need to draw it, animate it, add the sound and check the result.

```bash
npx skills add freezer71/capy-motion
```

<p align="center">
  <a href="showcase/world-tour.mp4"><img src="showcase/world-tour.gif" alt="Highlights of a film made with Capy Motion: savanna, lion, panda, kangaroos, penguins, the solar system, the Orion nebula." width="100%"></a>
</p>

<p align="center"><em>Every image here is drawn by code: no video model, no stock footage.<br><a href="showcase/world-tour.mp4">Watch the whole film, with sound (2 min 34)</a></em></p>

## What you can do

### Create characters

People, creatures, or objects that come to life. You approve the character first, then it walks, talks, points and jumps.

<img src="showcase/characters.gif" alt="A teacher in a white coat, a CV with arms and legs, and a dragon act together." width="100%">

> "Make a short video where a CV comes to life and gets hired."

### Film nature, the Earth and space

Animals in their habitat, a globe to travel over, the solar system, a nebula. That is the film at the top of this page.

> "Show penguins leaping out of the water, then pull back to the whole Earth."

### Take a video apart, and remake it

Give it a link. It measures the cuts, camera, colors, fonts, text, music and timing, then writes a blueprint. Below, the original is on the left. On the right, a first pass by agents that never saw it and only had the blueprint.

<img src="showcase/remake.gif" alt="Left: the original film. Right: its reproduction from the blueprint alone." width="100%">

> "Analyze this video: https://…"

[What worked and what did not, in numbers](demo/README.md)

### Use its rhythm for your own story

Keep the pace, transitions and camera moves of a video you like. Change the subject, the images and the words.

<img src="showcase/own-story.gif" alt="A short film with an original story, built on the rhythm of another film." width="100%">

> "I want the same energy, for my product."

## Get started

**1. Install the tools** (macOS, with [Homebrew](https://brew.sh)):

```bash
brew install node uv ffmpeg yt-dlp
npx playwright install chromium     # the browser that draws the images
```

**2. Add Capy Motion.** Keep the four skills together, they share one toolbox:

```bash
npx skills add freezer71/capy-motion -g
```

**3. Open a new session of your agent and ask**, in your own words and your own language. The first run installs the rest by itself (about 460 MB).

## The four skills

You rarely need their names: your agent picks the right one. You can also call them directly.

| Skill | What it does |
|---|---|
| `/capy-motion` | creates characters and nature films, takes videos apart |
| `/capy-remake` | makes a new video from one already taken apart, after you approve the scenario |
| `/capy-check` | reviews a video in close-up: bodies, gestures, contacts, coherence |
| `/capy-list` | shows your analyses and your videos, and where they are |

## How it works

```
 your idea, or a video you like
              │
              ▼
   1. PLAN      a character sheet, a scenario or a blueprint
              │
              ▼
   2. DRAW      each image is computed by code, then assembled with the sound
              │
              ▼
   3. CHECK     feet that slide, broken gestures, badly drawn faces
              │
              ▼
          your video
```

- **An agent does not see motion and does not hear sound.** So Capy Motion turns a video into what it can read: still images, curves and numbers.
- **Everything is code.** To change a color, a gesture or a word, ask. Nothing is generated at random, so the rest stays the same.
- **Everything runs on your computer.** The network is only used to download the video you ask for, fonts, tools and, when needed, speech and sound models.

Analyses and the videos made from them go into `~/capy-motion/`.

## Good to know

- **Watch the result yourself.** The agent cannot judge the rhythm in playback, the beauty of a movement or the sound, and it still misses some badly drawn faces.
- **It draws, it does not film.** The style is illustration and motion design. Live footage inside a video is described, not remade.
- **Tested on macOS (Apple Silicon)**, not on Linux or Windows.
- **Long videos** (over two or three minutes) are slow to analyze.
- **Other people's videos:** a remake is for learning. To publish, use your own story, brand and images.

## Go further

- [Every command of the toolbox](skills/capy-motion/references/tools.md)
- [Characters](skills/capy-motion/references/characters.md) · [Nature, Earth and space](skills/capy-motion/references/world.md) · [The whole method](skills/capy-motion/SKILL.md)
- [Credits of the films and sounds](showcase/CREDITS.md)

Check your installation, in about a minute and a half (it must end on `67/67 checks passed`):

```bash
~/.claude/skills/capy-motion/scripts/capy.sh selftest
```

## License

[MIT](LICENSE). The recordings and the film excerpts in the demos keep their own licenses: see the [credits](showcase/CREDITS.md).
