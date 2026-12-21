# Explaining with a film: a world for the subject

For "why does the Moon change shape", "how does bread rise", "what happens in a battery". A film that only decorates a diagram (the thing on the left, an arrow, its name on the right) is a slide that moves, and people say so. Here the viewer is **put in a place where the idea can be seen happening**, lit, deep, crossed by one camera. No two films share a place, a matter or a light.

A flat film (charts, a lesson diagram, a hand that draws, a punchy post) is made only when the user asks for it: `explain-flat.md`. Characters: `characters.md`; a character in volume, modelled in one skin and made to act (Blender): `volume-character.md`. Animals and the globe: `world.md`.

## 1. Invent the world: `WORLD.md`, before any code

Write in `<folder>/WORLD.md`:

1. **Understood at the end**: one sentence, checked against a source opened now.
2. **Three places**, each in two lines: where the viewer stands, and what they SEE from there that makes the idea obvious without a word. Three different scales or points of view (inside it, very small beside it, living with it). Cross out the one anybody would have thought of first, and any that resembles a film already made here (`$CAPY list videos`). Keep the one that still explains with the sound off.
3. **Matter**: what everything is made of, taken from the subject or from what it brings to mind, and how it is seen up close (fibres, strips, seams, fingerprints, grain). One matter for the whole film.
4. **The light**: one source, which exists in the place, and what it does for the idea. The rest is dark or tinted, never evenly lit.
5. **Who is there**: somebody or something familiar that gives the scale.
6. **The journey**: the camera as one line of travel, 4 to 7 positions, each tied to a sentence of the voice. Each move answers the question the sentence before has raised.
7. **The picture of the film**: the single strongest frame, and its second.
8. **The sound** of that place.

Example, the phases of the Moon: not Sun–Earth–Moon seen from outside, but standing behind a child on a small planet, following the Moon as it goes round; one lamp, the Sun, really lights the ball, so the phases draw themselves.

**The cause is built, the effect is not drawn.** Light, distance, pressure, pins: compute the thing that causes, and let the picture show what follows. If the effect has to be drawn by hand, the place is the wrong one.

## 2. Build it

```bash
$CAPY explain init <folder> [--format 9:16]      # the stage (three.js, world.js) and a bare film.js to replace entirely
$CAPY explain voice <folder> …                   # § 6: first, since the picture follows the voice
$CAPY explain render <folder> --stills 0,4,9 --sheet   # look, often
$CAPY explain closeups <folder>                  # every named thing alone, from four sides
$CAPY explain check <folder>
$CAPY explain render <folder>                    # out/film.mp4
```

Read the comments of `world.js` (they are the manual) and the starter `film.js`. What matters most:

| Call | What it does |
|---|---|
| `look({ bg, ink, accent, font, locale })` | mandatory: the words laid over the picture |
| `stage.open({ light, fill, background, post, … })` | the scene, one light with its shadows, the lens (blur of depth, rays, glow) |
| `stage.thing("name", group)` | names an object: **every** object one recognises, so that the checks see it |
| `stage.add`, `cut`, `mould`, `smooth`, `texture`, `rng` | a part; a shape cut out of a sheet; a ball pushed into a stone or a loaf; a matter drawn on a canvas (colour, or relief with `bumpMap`) |
| `stage.path([[second, "view"], …], views)` | held between two equal names, travelled between two different ones |
| `say`, `when("line", "word")`, `sound(second, "whoosh", { d, gain })`, `captions(t)` | the voice, the second of a word, the noises, the words on screen |

Sounds: `boing boom brush bubble chalk clack click ding fall hit kalimba marker metal note page pencil pop riser rumble scrape scratch shatter snap splash tap thud tick whoosh wind`, each with `gain`, `pitch` (2 = an octave up), `pan`, and `d` for the lasting ones.

Everything is a pure function of `t`: no `Math.random`, no clock, no state carried from one frame to the next.

Order of work: the light and two grey volumes → stills at the 4 to 7 positions: is it deep, does one understand? → the matter → the objects, one by one, each seen in `closeups` → the small life (wind, dust, breath) → the sound.

## 3. What makes it look like a place

- **Depth in every frame**: something close to the lens, the subject, something far. The camera travels through it: near things pass faster than far ones.
- **Dark and light**: the key light comes from the side or from behind, the shadows keep a colour. `fill.power` well under the key. An evenly lit scene is a catalogue.
- **The matter is seen**: relief on every surface, edges with a thickness, small irregularities. A smooth plastic ball says "3D software".
- **Nothing is perfectly still, nothing moves for nothing**: the air, a cloth, a breath; and one real movement at a time.
- **Fast, then slow**: a travel of 1.2 to 2 s that lands softly, then a hold where one looks.
- **Air**: the first frame holds the title, the subject, and little else. Take away whatever is there "because it is pretty": supports, threads, stars behind the words. If a decoration is seen before the subject, it goes.
- No label, no arrow, no panel. If a word is needed, it is said; at most one word or number on screen at a time.

## 4. Objects hold together

- Parts that meet are built to meet: a roof is one folded sheet, not planks laid side by side; a tier of a tree covers the tip of the one below; a limb bends in one shape.
- Open `closeups` and look at **each thing from its four sides** before the first full render: a gap at a ridge, a tip that floats, a part that comes through, a hollow back. The film shows sides one did not think of, as soon as the camera turns.
- A hand, a face, an animal, a tool held close: from three or four real photographs opened first, never from memory. Seen from behind or from afar when the film allows it.
- What rests on the ground touches it; what hangs hangs from something or is openly weightless.

## 5. Facts and figures

- **Never invent a number.** It comes from the user, or from a source opened during this work. Every chart takes `source` and writes it on screen; without one it refuses to draw. Invented for a demo: `source: "Example data"`.
- Open the source and read the number **and its label** there: what a figure counts is wrong as often as the figure. Numbers spoken in a title or a label need the same check, and the tool does not see those. List them all in the answer, with their sources, and say which were not verified.
- Only known values are written: between two points of a curve the line moves, the number waits.
- A colour means one thing for the whole film. Bars share one colour, unless each already has its own meaning.
- A picture that is not to scale says so on screen: `note("Diagram: not to scale")`.

## 6. The voice

Most films that teach are better with someone speaking. **Ask the user**: with a voice or not, and if so from where. They choose the provider and the voice, by ear; do not choose for them, nor send their text online without their word. If nobody can answer: `qwen` on an Apple Silicon Mac, else `kokoro` when the language has a voice there, else `piper`, and say so in the answer.

| Provider | Where | To know |
|---|---|---|
| `qwen` | this machine (Apple Silicon), free | the most natural here; three voices ready, `storyteller`, `teacher`, `friend`, and any other from a description; 3 GB once, 6 GB to invent one |
| `kokoro` | this machine, free | natural; one French voice, many English ones; 192 MB once |
| `piper` | this machine, free | many languages and voices, plainer; each voice has its own licence, linked beside its sample |
| `system` | this machine, free | the voices of macOS: a draft; read Apple's terms before publishing |
| `elevenlabs` | online, paid | key in `ELEVENLABS_API_KEY`, set by the user in their terminal, never typed in the conversation; the text is sent there |
| `command` | anything else | a service or a tool of theirs, set by the user in their own terminal (never in `script.json`, a project file does not run programs): `export CAPY_VOICE_COMMAND='["my-tts", "--voice", "{voice}", "--in", "{text_file}", "--out", "{out}"]'` |
| `files` | their own voice | one recording per line, `voice/own/<id>.wav` (mp3, m4a…) |

```bash
$CAPY explain voice <folder>                      # writes voice/script.json to fill: lang, speed, lines [{id, text}]
$CAPY explain voices --lang fr [--provider …] [--text "a line of the film"] -o <folder>/voice/samples   # a page to listen to: give its path to the user, STOP, wait for their choice
$CAPY explain voice <folder> --pick kokoro:ff_siwis   # speaks the lines; run again after a change, only the changed lines are spoken (and paid)
```

- **None suits them?** Invent one from what they say: `$CAPY explain voices --lang fr --describe grandfather="man, about 70, deep and slightly husky, slow, tender" -o …`. It is kept under its name in `~/capy-motion/voices/` and stays the same in every film. Describe a kind of person, never a real one.
- **Write for the ear**: one idea per line, short sentences, the words of someone speaking. About 2.5 words a second. `"say"` beside `"text"` when a word is badly pronounced: `"text": "CO₂"`, `"say": "cé o deux"`.
- **The picture follows the voice.** At the top of `film.js`, place the lines: `const END = say("why", say("hook", .6) + .4)`. Then hang each movement on a word: `when("why", "lâche")`. No second is written by hand.
- What is said is not written again in full: on screen, the key word, the name, the number. `captions(t)` shows the words as they are said, for a film watched without sound.
- Leave silences: half a second after an idea, more before the strongest one. The music goes down by itself under the voice.
- The seconds of the words are given by the provider, or recognised (whisper.cpp), or estimated: the command says which. "to listen to" names the words that were perhaps badly said. You do not hear: say that the voice, its tone and its pronunciation are for the user to judge.
- A published film says that its voice is synthetic when the provider or the law asks for it; a person's voice is never imitated without their agreement.

## 7. Check, then look

`check` plays every frame and refuses: a first frame without a picture, an empty screen, words cut or over other words, a flash of one to three frames, a frame that changes from one time to the next, a part that touches nothing, a camera that goes through a named thing. A part that is meant to float: `stage.thing(name, g, { loose: true })`. It does not see a gap hidden behind another part, a wrong fact, an ugly object or a stiff gesture. So, before delivering:

1. `closeups`, every sheet opened;
2. stills at every position **and in the middle of every travel**, opened: is the voice true of this very picture (a "black sky" over an orange one)?
3. the first frame alone: what can be taken away?
4. the film reviewed with `/capy-check`.

Say what you could not judge: the sound, the voice, the fluidity.
