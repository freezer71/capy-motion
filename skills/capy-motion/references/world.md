# Animals in their habitat, and a journey over the Earth

`capy world` holds what a nature film needs: species with their own anatomy and real gaits, plants, skies, clouds, a globe, the solar system, a nebula, and a sound kit. Use it when an animal must be believable and **do what it does in nature**. For a cartoon animal, a dragon, or an actor with gestures and speech, use `capy character` (`characters.md`).

## Contents

1. The steps
2. Writing a scene
3. Two rules for every gesture
4. A new species
5. The journey: trip.js
6. The sound
7. What the check sees, and what it does not
8. Sources and limits

## 1. The steps

1. `world init <folder>`, then `world species <folder>`: open the sheet, see what exists.
2. Decide, per place: which animals live **there**, at what hour, and what they are busy doing. Three to five shots, 15 to 30 s.
3. Write `scenes/<id>.js`. Read a finished one first (`assets/world/examples/`: savanna, bamboo, outback, ice) for the way it is built. Its colors and framing belong to that film: choose your own.
4. `world check`, then `world render <folder> <stop> --stills 0.5,2,4.1` and look, **close up too**: crop the heads and the points of contact. Faults seen by the first user of this engine were all there: a mouth drawn twice, a trunk that kinks, a bamboo stalk held by the sky.
5. `trip.js` (its example scene in `scenes/` can go), the sound, then `world render <folder>`. Only the pieces whose sources changed are rebuilt.
6. Look at consecutive frames around each cut and each fast gesture (`capy stills`). Deliver, and say that rhythm and sound are for the person to judge.

## 2. Writing a scene

A scene is a plain script: `frame(t)` returns the SVG of the instant `t` (a pure function: no clock, no `Math.random`, use `rnd(i)`), `TOTAL` is its length in seconds. Frame: 1920 × 1080. End with `Object.assign(window, { frame, TOTAL, ground })`.

`decor.js` is loaded before it: `W H`, `F` (Fauna), `X` (species), `P S el rect grad` (shapes), `key(t, [[t0, v0], …])`, `cl mx sm rnd mix tint`, `acacia blades reeds kili ridge many bird halo` (things), `blink twitch swish` (small life).

```js
const zeb = F.draw(X.zebra, { x, y, s: 1, dir: 1, gait: "walk", w: 1, ph: distance / (F.strideOf(X.zebra, "walk") * s), neck: 20, jaw: 0.4, ear: 0.3, blink: blink(t, 1), rim: "#FFE2A0" });
out += zeb.svg;            // zeb.mouth and zeb.head: where they are on screen, to make water ripple or grass bend there
```

- Angles are in degrees. `neck` lowers the neck when positive, `head` then turns the head alone, `reach` stretches the neck. Starting points: zebra drinking `{ neck: 104, head: 8, reach: 1.36, rp: 5, rc: 5, dy: 8, spread: 50 }`; horse grazing `{ neck: 112, head: 32, reach: 1.16, spread: 26 }`. Then adjust until `mouth` is where the water or the grass is.
- `gait`: walk, stalk, gallop. `w`: 0 standing, 1 moving; ease it to start or stop. `neck`, `head`, `jaw`, `tail`, `ear`, `rp` and `rc` (hips, chest), `dy`, `reach`, `spread` (front legs apart, to drink), `trunk`, `gulp`.
- **`ph` is a distance divided by the stride, never a clock.** It is the one thing that keeps a planted foot still.
- Give `ground(t)`, the distance the scenery scrolls (`scenes/savanna.js` shows it): the check then compares it with the legs. An animal standing on a farther plane, which scrolls at 0.4 of that speed, says so: `plane: 0.4`.
- Start `frame` with `F.draw.id = 0`: the ids inside the drawing then depend on the instant alone.
- The first and the last 0.45 s of a scene are under the clouds: no title and no key gesture there.
- `Penguin`, `Panda`, `Roo`, `Scorp` have their own poses: see how the examples call them.
- `halo(svg, y, k)` makes the cast shadow of a drawing. Any other copy (a reflection) needs ids of its own: see `own()` in `examples/outback.js`.
- In a still shot something always lives: breath, ears, grass, an eye. Depth comes from three planes at least, each with its own speed and contrast.

## 3. Two rules for every gesture

1. **Start from real footage.** Find a film or a plate of the real gesture, note its key poses and their times, then pose those. The gallops come from Muybridge's plates read picture by picture, the penguin's walk from a film. An invented gesture looks wrong even to someone who cannot say why. When there is no footage, say so in the delivery.
2. **Say what is attached, what pushes, what is free.** A stalk is rooted in the ground and held by one paw, so it bends between the two, and nothing holds its tip. A mouth is one line that opens. A foot pushes the ground backward. Check each contact on a still.

## 4. A new species

Write it in `species.js`, at the root of the folder, and add it to the library: `Object.assign(Fauna.species, { takhi, foal })`. It is then drawn by `world species`, measured by `world check`, and available in every scene as `X.takhi`. `assets/world/examples/species-takhi.js` is a complete one (a wild horse and its foal). Trace the proportions from a side photograph. Start from the closest species, `{ ...X.zebra, … }`: `zebra`, `gazelle` (hooves), `lioness` (paws), `elephant`.

Units: ground at `y = 0`, up is negative, the animal looks right; a zebra is 238 at the hip.

| Field | What it is |
|---|---|
| `run` | `"horse"` (level back) or `"cat"` (back that folds and stretches); leave it out if the animal never gallops |
| `hip`, `sho`, `legL` | the two joints that carry the legs; length of a leg, which sets the stride |
| `hind`, `fore` | `L`: three bone lengths; `w`: six pairs of half-widths `[behind, in front]`, from the joint to the foot; `foot`: how far the foot is from the joint, at rest; `tilt`: angle of the lower leg; `sole`: height of the foot; `fw`: its width; `low`: color of the lower leg; `ext`: how straight the leg stands (0 to 1) |
| `foot` | `"hoof"`, `"paw"` or `"pad"` (elephant) |
| `top`, `bottom`, `belly` | outline of the back, from tail to withers; of the underside, from chest to tail; pale area of the belly |
| `neck` | `at`: its base; `a`: its angle in degrees (−90 = upright); `L`: length; `w`: half-widths at the base and at the head; `curve`; `us`: points of the outline along it |
| `headA`, `muzzle` | angle of the head on the neck; where the mouth is, seen from the head |
| `tail` | `at`, `a`, `L`, `w`, `curl`, `fly` (its angle at the gallop), `tuft`, `color` |
| `c` | `coat dark belly hoof tuft shadeTo under` |
| `coat(ctx)`, `legCoat(limb, shade, i, hind)`, `overBody(ctx)` | pattern of the body, cut to its outline; of a leg; what is drawn over everything, such as a dorsal stripe |
| `head(ctx)` | returns `{ behind, front }`: mane or horns behind the neck, then the head |

In `ctx`: `B(x, y)` takes a point of the body at rest to where the pose puts it, `N(u, v)` a point of the neck (`u` 0 base to 1 head, `v` −1 nape to 1 throat); draw with them and the pattern follows the movement. `q` is the pose, `id` a prefix for your own clip and gradient ids, `G(H, hA, svg)` puts the head in place.

A young animal is not a small adult: longer legs, shorter body, larger eyes. An animal built otherwise (hop, flight, many legs) gets its own file, as `engine/outback.js` does for the kangaroo and the scorpion.

## 5. The journey: trip.js

- `stops`: `id, lon, lat, scene, sound`. From the second one on, the camera climbs, the globe turns the short way round and the camera dives, in one move of 2.7 s, through half a second of cloud on each side. It leaves at once and brakes for long: this curve (`snapper`) is what makes it feel alive; an even speed looked dull.
- The film opens on the globe and goes out to the planets by default. `intro: false` opens on the first scene; `retreat: { views: [] }` ends on the whole Earth; no `retreat` at all ends on the last scene. `retreat.earth.lon` and `lat` choose the side of the globe that faces us then: near the poles, set `lat` (−46 for Antarctica), otherwise the place one leaves goes out of sight.
- `music: false` removes the score of the sky and keeps the wind of the moves. `globe: { sea, land, sky }` gives the globe the palette of the film (4, 4 and 6 colors).
- `retreat.views`, any of `moon, inner, giants, solar, stars, inside, nebula`. Each is a quick move then a stop, so that one can look around. `hold` sets the stop; `title` and `sub` the words.
- The planets leave from their real position on `date` and keep their true relative speeds and distances; their **size is enlarged** and the tilts of the orbits are ignored: say it. The times in the default subtitles ("1 second = 12 days") are the real rates of each view: translate them, do not change them.
- Default words: earth "The Earth / 12,756 km across"; moon "The Earth and the Moon / 384,400 km · 1 second = 13 hours"; inner "150 million km to the Sun · 1 second = 12 days"; giants "1 second = 4 months"; solar "9 billion km · 1 second = 20 months"; stars "Alpha Centauri, 4.4 light-years away"; inside "The Orion nebula, 1,344 light-years away"; nebula "24 light-years wide: stars are born there".
- All the words are yours to translate: `title`, the `title`/`sub` of each view (including `earth`), and `names` (Moon, Earth, Sun, the planets, the stars).
- The example film names no place on the globe and puts the name of each place in its scene.

## 6. The sound

Each scene has its own wav; the score of the sky is made from the plan and follows every move. If `scenes/<id>.py` exists, it is run from the folder first and must write the wav named in `sound`: `from soundkit import *`, `k = Kit(seconds)`, `k.put(sound, t, gain, pan, reverb)`, `k.bed(…)`, `k.pad(…)`, `k.save(path)`. Time each step, gulp and call on the numbers of the scene, as `scenes/savanna.py` does for the hooves.

A synthesized call is the weakest part. Prefer a free recording (`load("calls/lion.wav", a, b)`, 48 kHz), and write down its author, its licence and its address: most must be credited. Announce every download.

## 7. What the check sees, and what it does not

Sees: a planted foot that slides or floats (every species of `fauna.js` and of your `species.js`, walk and gallop), a scene that breaks or draws two different images for one instant, an id used for two shapes, legs that do not match `ground(t)`. Correct the scene, never the threshold.

Does not see: an ugly head, a herd that hides itself, dust that looks like bubbles, a wrong anatomy, an object held by nothing, two animals overlapping, a dull shot. Penguin, panda, kangaroo and scorpion are not measured either: look at their feet.

## 8. Sources and limits

Map: Natural Earth (public domain), relief, land cover, coasts, cities. Gallops: E. Muybridge, 1887 (public domain). Sky, animals and clouds are drawn by code. Side views only, flat style, 1920 × 1080. The sky needs WebGL2: the graphics card is used when there is one; `--no-gpu` is about ten times slower. The Orion nebula is an artist's view, not a photograph.
