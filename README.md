<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="brand/banner.png">
    <img src="brand/banner.gif" alt="Capy Motion, a motion framework for coding agents. A capybara sleeps; its bubble pops, the letters jump, it opens one eye and dozes off again." width="100%">
  </picture>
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

Each example comes with a prompt to copy. A good prompt says **who**, **what happens** and **what it looks like**: the style, the colors, the light. Add the length and the sound you want. You can also attach an image or a link and say what to take from it.

### Create characters

People, animals, creatures, even objects that come to life, in the style you want: flat illustration, storybook, ink brush, printed poster, cut paper, pixel art, or realistic, like a 3D animated film.

<a href="showcase/characters.mp4"><img src="showcase/characters.gif" alt="Seven characters in seven styles: a basketball player dunks, a panda eats bamboo, an ink horse gallops, a saxophonist plays on a jazz poster, paper elephants walk, a pixel dragon breathes fire on a knight, a realistic old sailor laughs and waves." width="100%"></a>

```text
Use capy-motion, realistic style (real).
Who: an old sailor with a long white beard, navy wool hat, yellow raincoat, green boots.
Story: alone and sad by the sea, he notices us, is surprised, laughs, then waves.
Look: 3D animated film, not a photo. Visible skin texture, beard drawn hair by hair, snow on the wool.
Light: warm low sun on one side, cold blue sea behind, blurred background.
Camera: close-up on the face, then pull back to the whole body on a snowy wooden quay.
Format: 15 seconds, landscape, no sound. He ends looking back at the sea.
```

### Film nature, the Earth and space

Animals in their habitat, a globe to travel over, the solar system, a nebula. That is the film at the top of this page.

```text
Use capy-motion, nature film.
Scene: emperor penguins leap out of the water onto the ice and slide on their bellies,
then the camera pulls back to the whole Earth.
Look: flat illustration seen from the side, clean shapes, two or three tones per color, no outlines.
Colors: pale blue ice, deep blue water, a low cream sun, small orange touches on the penguins.
Sound: wind, splashes, the colony in the distance, no music.
Format: 20 seconds, landscape. Opens on the penguins, ends on the Earth, no text.
```

### Explain something with a film

Ask why something happens or how it works. It invents a small world for the subject, in volume, with its light, its sounds and a voice, and lets the camera show the answer instead of drawing a diagram.

<a href="showcase/explain.mp4"><img src="showcase/explain.gif" alt="A paper-craft night: a little bear points at the Moon hanging on a thread, the camera flies close to its craters, the Moon turns around a tiny Earth, then the Sun lights it from behind." width="100%"></a>

<p align="center"><em><a href="showcase/explain.mp4">Watch the whole film, with its voice in French (39 s)</a></em></p>

```text
Use capy-motion to explain why the Moon changes shape, for children.
Look: a paper and cardboard world at night, a Moon hanging on a thread, a little bear who watches it.
Show it: the Sun lights one side, the Moon goes around us, we see more or less of the lit side.
Voice: calm and warm, in French, short sentences. Sound: wind, soft hits, no music.
Format: 40 seconds, landscape, a title at the start.
```

### Borrow the rhythm of a video you like

Give it a link. It measures the cuts, camera, colors, fonts, text, music and timing, then keeps the pace and the transitions for your own subject, images and words.

<img src="showcase/own-story.gif" alt="A short film with an original story, built on the rhythm of another film." width="100%">

```text
Use capy-motion to take this video apart: <link>
Then use capy-remake to make one for my product: <your project folder>
Keep: its rhythm, its transitions and its camera moves.
Replace: the story, the words, the images and the characters.
Look: my own colors, fonts and logo, taken from the folder, and the images I attach here.
```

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
| `/capy-motion` | creates characters, nature films and films that explain, takes videos apart |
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
- **It draws, it does not film.** The style is illustration and motion design; even the realistic characters look like an animated film, not like a filmed person. Live footage inside a video is described, not remade.
- **Voices made on your computer read clearly but do not act.** For a voice with real emotion, record one or use a paid voice service: the skill takes either.
- **Tested on macOS (Apple Silicon)**, not on Linux or Windows.
- **Long videos** (over two or three minutes) are slow to analyze.
- **Other people's videos:** a remake is for learning. To publish, use your own story, brand and images.

## Go further

- [Every command of the toolbox](skills/capy-motion/references/tools.md)
- [Characters](skills/capy-motion/references/characters.md) · [Nature, Earth and space](skills/capy-motion/references/world.md) · [Films that explain](skills/capy-motion/references/explain.md) · [The whole method](skills/capy-motion/SKILL.md)
- [Credits of the films and sounds](showcase/CREDITS.md)

Check your installation, in a few minutes (it must end on `97/97 checks passed`):

```bash
~/.claude/skills/capy-motion/scripts/capy.sh selftest
```

## License

[MIT](LICENSE). The recordings and the film excerpts in the demos keep their own licenses: see the [credits](showcase/CREDITS.md).
