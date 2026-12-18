# Characters: create, invent, animate

A character is judged **in motion**, not on its portrait. The engine does the geometry, the angles and the weight; you choose, invent and write the beats. Never draw a character by hand in a scene.

## Contents

1. The steps
2. Choosing the family
3. Keeping the style of the reference
4. Inventing
5. Making them act
6. What the check sees, and what it does not
7. Limits
8. Other drawing styles

## 1. The steps

1. From the reference, note what makes its characters: thickness of the limbs, size of the head, eyes with or without white, patterns, light. Note also how they move: pace, bounce, stillness. Open the frames; write "not seen" for what the reference does not show (a back, a run).
2. `character init <folder>`, then write `cast.js`.
3. `character sheet <folder>`, open each sheet yourself, correct, then **stop and have it approved**.
4. Write `scene.js`, `character check`, `character render`.
5. Open consecutive frames of the rendered video (`capy stills`), around each step, jump and turn. Look at head, chest, pelvis and feet **together**: a first version of this engine bounced the pelvis alone, and it was the first thing the user saw.

Create a **new** character in the spirit of the reference. Do not remake one of its characters.

## 2. Choosing the family

| It is… | Use | Starts from |
|---|---|---|
| a person | `Bricks.character` | body, hair, extras, top, bottom, pattern, temper |
| a believable animal in its habitat, seen in profile | `capy world`, see `world.md` | a species with its own anatomy and a real gait |
| a cartoon animal, a dinosaur, a dragon, a monster | `Creature.create` | a body `plan`: quadruped, biped (T. rex), crawler (crocodile), bird, serpent |
| a thing that must act: CV, pencil, phone, logo | `Prop.create` | a `shape`, or your own drawing with `art`; the engine adds face, arms, legs and weight |

`character bricks` prints the exact list. An unknown name fails and shows the choices.

## 3. Keeping the style of the reference

`style` holds how things are drawn (limb thickness, roundness, eyes, shadows); the other fields hold who it is. Give **the same `style` to the whole cast**, whatever the family: that is what makes a dragon and a teacher belong to the same film. Take the colors from the palette of the analysis. If no style fits, add one: `Bricks.add("style", "name", { … })`, copying the fields of an existing one in `bricks.js`, then look at a human, a creature and an object on their sheets.

`flat-tubes` was drawn from a real reference. `slim-minimal` and `round-toy` are starting points, not measurements.

## 4. Inventing

Start from the role, not from the bricks: what does this character want, and what single feature tells it from afar? Then push one proportion clearly. A creature with every option on reads as noise: one silhouette, one accent.

- **Proportions**: `build: { neck: 1.4, legs: 0.6, head: 1.25 }`, 1 being the plan. A dog is a quadruped with a short body and short legs; a giraffe, the same one with `neck: 2.4, legs: 1.5`.
- **Own parts on a creature**: chains of spheres `[side, up, forward, radius]`, in radii of the part that carries them, mirrored unless `mirror: false`. They turn with the body on their own.

```js
moonfox: Creature.create({ plan: "quadruped", style: "round-toy", build: { body: 0.8, legs: 0.75, head: 1.25 }, snout: "short", ears: "long", horns: "unicorn", tailTip: "flame",
  parts: [{ on: "chest", chain: [[0, 0.2, 0.75, 0.55], [0, -0.4, 0.9, 0.35]], color: "belly", mirror: false }],
  colors: { skin: "#3F5FBF", belly: "#E6E9FF", accent: "#FFD84A" } })
```

- **Any drawing as an actor**: origin at the bottom center, the drawing goes up to `-h`. `outline` gives it a thickness when it turns; `face: [side, height, size]` places the face.

```js
logo: Prop.create({ art: { svg: '<path d="M-120 0V-240H0A120 120 0 0 1 0 0Z" fill="#2E9C7B"/>', outline: "M-120 0V-240H0A120 120 0 0 1 0 0Z", w: 240, h: 240, depth: 30 },
  face: [0, 0.5, 0.6], colors: { main: "#2E9C7B", accent: "#F2743A" } })
```

With a product's own logo or mascot, ask before giving it a face.

## 5. Making them act

One line per beat, times in seconds: `{ t: 4.2, turn: "half-right", gesture: "point", at: 1500, mood: "happy", say: "Look!" }`.

- `walk: 800` goes to x = 800; the legs set the duration. `enter: true` if it comes from off screen, already walking. A new move before the end of the previous one is refused, with the time at which it ends.
- Humans and objects have `gesture`; creatures have `roar`, `wag`, `rear`, and with wings `flap` and `fly: [x, altitude]`. Landing is `fly: [x, 0]`.
- `temper` sets amplitude, pace and bounce for the whole scene: change it before multiplying the actions.
- One actor plays at a time, the others react, 0.2 to 0.4 s later. Leave stillness between beats.
- `pose` gives a still on a transparent background: `character pose <folder> cv --do '{"gesture":"point"}' -o cv.png`.

## 6. What the check sees, and what it does not

Sees: a planted foot that slides, a stretched leg, a chest or a head that does not follow the pelvis, a jump without crouch or landing, a gesture hidden by the body or covering the face, a jolt, an acting cut by the end of the scene. If it fails, correct the scene, never the threshold.

Does not see: two actors overlapping, an ugly character, a boring scene, a lip movement out of sync with a recorded voice. Those are judged on the rendered frames.

## 7. Limits

The bricks give flat vector drawing only; for ink, print, cut paper, pixels or a realistic person in volume, see section 8. Nothing here passes for filmed footage. The mouth follows the text of `say`, not a recorded voice. Objects never show their bare edge: they walk in three-quarter view. The reference's characters are not measured automatically: proportions and gait are read by eye on its frames.

## 8. Other drawing styles

The bricks are quick and simple. When the user wants a strong image or a style of its own, start from a finished scene:

```bash
$CAPY character style                              # the list
$CAPY character style ink <folder> --stills 0,30   # its source, and two frames to look at
$CAPY character style ink <folder>                 # the video → <folder>/out/ink.mp4 (paper takes about 2 minutes, real between 5 and 6)
```

| Style | Where the look comes from | What to change first |
|---|---|---|
| flat | `human.js`: a body made of joint angles; `player.js`: its poses, its drawing, cloth and braids that follow late | `KEY` (each joint over time), `C` (the colors) |
| ink | `ink.js`: any species of `world`, colored as ink; the `lavis` filter darkens the edges and keeps the volume, `dry` streaks only the mane and the tail | the species and its gait |
| riso | `riso.js`: four inks, halftone patterns clipped in each shape, grain on top | the person, the word, the beat `bt` |
| paper | `paper.js`: each `sheet(…)` gets an edge, a grain and a shadow | one `sheet` per piece that should stand out |
| pixel | `pixel.js`: drawn large, then reduced to 320 × 180 and 40 colors by the command | the sprites, written as rows of letters |
| real | `real-sculpt.js`: head, hands and clothes as distances; `real-light.js`: skin, eyes, snow, and each hair drawn one by one | `real-look.js` (colors, beard, lamp), then `real-act.js` (the story) |

- A style is a decision on the whole frame: palette, background, texture and rhythm. A filter laid on a finished scene looks like a filter.
- **A realistic person: pose the joints, not the hands and feet.** In `human.js` a limb is `[angle, fold]` and a fold is never negative, so an elbow or a knee cannot bend backwards. Placing only hands and feet gives arms crossed on the chest and squat legs. What carries the body decides the rest: the planted foot stays locked to the floor (`carry`), in the air the hips follow a parabola, hanging from a rim the body is placed from the hand.
- Proportions come first: about seven heads tall, legs half of the height. Then check that no arm hides the face on the strongest pose.
- **The realistic person** (`real`) looks like a fine 3D animated film, not like a photograph; say so before starting. What made him work, in order:
  - *Look at him closer than the film does.* Wide shots hide everything: open the page with `?_foc=14&_cam=0,-.1,9` and check nose, eyelids, mouth, hands.
  - *Emotion needs a visible mouth and mobile brows*, and a camera near enough to read them. Write a story of states (alone, surprised, recognizes, laughs), not a list of movements. The eyes leave before the head; a blink goes with the turn. Controls: `sad`, `brow`, `frown`, `lid`, `blink`, `squint`, `smile`, `open`.
  - *What lies on a moving thing is computed in the frame of that thing* (`cloth`): otherwise snow and drops slide over the hat and the sleeves as they move.
  - Approval: there is no `character sheet` here. Render three stills (face, emotion at its strongest, whole body) with `--stills`, show them, and wait for the go before the film.
  - The story is the list `BEATS` at the top of `real-act.js` (seconds per beat) and `END` (he turns back to the sea, or keeps looking at us). The film has **no sound**: say so, and add a track with `ffmpeg` if one is wanted.
  - Hair: thin, many, shorter and sparser at the edge of the beard. A thick strand or a sharp hairline reads as plastic.
  - Widen the box `b0`, `b1` in `real-light.js` if a gesture leaves it: a hand outside it is cut off.
  - Not proven: a beardless or young face, a walk, speech, cloth that really folds. Try it on stills before promising it.
- Files already in the folder are never overwritten: edit them, then run the command again.
- These scenes are not seen by `character check`: look at consecutive frames, at the hands, the joints and the planted feet, then use `/capy-check`.
- For a README, `scripts/light_gif.py` makes a GIF with one palette per scene and still grain.
