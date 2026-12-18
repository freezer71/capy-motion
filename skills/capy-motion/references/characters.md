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

Flat vector drawing only: no painted, photorealistic or 3D style. The mouth follows the text of `say`, not a recorded voice. Objects never show their bare edge: they walk in three-quarter view. The reference's characters are not measured automatically: proportions and gait are read by eye on its frames.
