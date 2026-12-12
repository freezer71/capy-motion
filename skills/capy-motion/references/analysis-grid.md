# Analysis grid: why it works, and how to redo it for another product

The measurements say *what is done*. The analysis says *why it is effective* and *what is transposable*. It comes after the study, never before: every claim points to a measurement or a frame, and falls into one of three levels.

| Level | Wording | Example |
|---|---|---|
| **Measured** | "The tool gives…" | "A bar lasts 33.0 frames; 9 events out of 27 fall on a downbeat (chance: 4)." |
| **Observed** | "We see, at frame fN…" | "At f79 the button shrinks and gets surrounded by a glow." |
| **Interpreted** | "One may think that…", with the evidence | "The first cycle lasts three times longer than the following ones: it is there to teach the mechanic." |

Never present an interpretation as a fact, and never explain an audience success: the number of views depends on many other things than how the video was made.

## Contents

1. The hook
2. The structure: how the message is explained
3. The rhythm
4. The mood
5. Readability
6. References and lineage
7. Probable production method
8. The transposable recipe

## 1. The hook (the first two seconds)

- What is in the frame at f0, at 0.5 s, at 1 s, at 2 s? How many elements come in, in what order?
- Is the first element the **promise** (a number, a benefit), the **brand**, or a **question**?
- Is there a sound event on the first frame? A silence before it?
- How long before the first camera move, the first change of scene?

To note: the number of frames between the start and the first readable piece of information. An effective hook gives a reason to stay before the end of the first second.

## 2. The structure: how the message is explained

Cut the video into **narrative beats** (not into shots) and give each one its function: promise, setup, demonstration, repetition, generalization, proof, call to action. Measure each one's share of the total duration.

Questions that reveal the method of explanation:
- **Is the mechanic shown, or the result?** A mechanic shown working (a thing that moves from a point A to a point B) explains itself without words.
- **What is the object that travels?** In a successful explanation, a single object (a part, a file, a person) carries the thread: we follow it.
- **How many times is the cycle shown, and at what speed?** Once slowly to learn, then faster to recognize: note the duration of each pass.
- **How does it go from the particular case to the general one?** Multiplication (grid, crowd), change of scale (zoom out), accumulation (counter).
- **What share of the message goes through text?** Count the words on screen and how long they are displayed; compare with the text of the post, when there is one: does the video illustrate each line?
- **Where is the call to action**, how long does it last, is it preceded by a breather?

## 3. The rhythm

Rhythm is not "fast" or "slow": it is a relation between three clocks.

- **The musical clock** (`capy audio`): tempo, duration of a bar in frames, structure in sections.
- **The event clock** (`capy rhythm`): how many visual events per second, per bar; which ones fall on a downbeat (`--events`).
- **The camera clock** (`capy motion`): alternation of pauses, abrupt moves and drifts; duration of each move.

To establish:
- the **bar-by-bar table**: for each bar, the strong event that falls on it. A video that "lands right" has one strong event per bar or every two bars;
- the **lead of the picture over the sound** (anticipation of 1 to 3 frames, common and deliberate);
- the **density curve**: where it speeds up (shorter and shorter cycles, a zoom that runs away), where it breathes (held pause, silence);
- the share of time when the image is **held** (`still_ratio`): close to zero, the video never stops and holds the eye through continuous movement; high, it leaves time to read.

## 4. The mood

The mood comes from a few choices, held without exception. Note them down as rules:

- **Color**: background, number of accent colors, their share of the frame (`capy color`). A strong identity often comes down to *one* vivid color on less than 5% of the pixels.
- **Light**: high-key or low-key, deep or lifted blacks, glows (where do they come from, how far do they reach — `capy measure`, `capy profile`).
- **Material**: grain, motion blur, chromatic aberration, vignette. These are what make it look "filmed" rather than "screen".
- **Sound**: register (dominant lows or not), tagged genre, average level, place of the silences.
- **Motion**: dominant curves (soft starts and hard arrivals, or the reverse), presence of bounces, steady or shaky camera.

Then put the mood into one sentence that ties these choices together ("a dark interface screen filmed like a precious object, over nervous music"), and say which choices produce it.

## 5. Readability

- How many things move at the same time at the key moment? Just one is readable.
- Where is the focal point of each sequence, and how is the eye led to it (glow, contrast, camera move, cursor)?
- Typographic hierarchy: how many levels, what size ratio between them (`text.styles`)?
- Display time of the texts relative to their length (characters per second).

## 6. References and lineage

Naming a style means citing **clues**, then proposing a **movement**, with a level of certainty.

- Typographic clues: family (grotesque with ink traps, slab serif, geometric sans), weight, width, case.
- Graphic clues: real or stylized interface, 3D objects or flats, corners, shadows, glass.
- Motion clues: continuous camera with exponential curves, zoom through the text, typewriter, bounces.
- Sound clues: genre, tempo, interface sound effects.

Then: "these clues together evoke [movement or family of videos]; certainty [high / medium / low], because…". Cite a specific work, studio or tool only if a verifiable clue allows it (a logo, a credit, a recognizable tic); otherwise, describe the family. A font identification is "the closest available", never a certainty, unless there is a measured match.

## 7. Probable production method

For each component, the simplest production hypothesis that explains what is seen, and the clue:

| What is seen | Hypothesis | Clue to look for |
|---|---|---|
| Continuous camera over a large workspace, steady motion blur | 2.5D composition with a virtual camera | No parallax between elements of the same layer; blur proportional to speed |
| Object with consistent reflections and edges from every angle | 3D render | Reflections that turn with the object |
| Realistic shots with unstable details | Generated video | Hands, text, backgrounds that deform |
| Movements with identical curves everywhere | Reused animation presets | Same `cubic-bezier` measured on different elements |
| Colored fringes and blur at the edges | Lens effect added in post-production | Absent at the center, increasing toward the corners |

## 8. The transposable recipe

This is the part the user will reuse. It separates **what belongs to the brand** (color, logo, product) from **what is the technique**, and writes the technique as a template:

1. **The device** in one sentence ("show the mechanic working with an object that travels").
2. **The storyline**: the sequence of narrative beats with their duration in bars, emptied of their content ("2 bars: promise in one number; 3 bars: one slow cycle; 2 bars: two fast cycles; 4 bars: multiplication; 3 bars: generalization; 2 bars: call").
3. **The style rules**, worded to be applied: number of colors, treatment of the text, curves, effects.
4. **The sync rules**: target tempo, strong event per bar, lead of the picture.
5. **What to prepare** to apply it to another product: the object that travels, the two or three states to show, the promise sentence, the call sentence, the media.
6. **What does not transpose** as it is, and why.

Report template: see `assets/analysis-template.md`.

## Sources

- Richard E. Mayer, *Multimedia Learning* (contiguity and coherence principles, for the "how the message is explained" part).
- The rhythm, color and motion measurements come from the commands described in `references/tools.md`.
