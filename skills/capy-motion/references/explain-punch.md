# The genre "punch": explaining with impact

For a hook, a social post, an ad, a fact that must hit. 10 to 25 s, one idea, no voice needed. Calm lessons stay in `explain-flat.md`, whose rules on figures, mechanisms and checks hold here too.

```bash
$CAPY explain init <folder> --genre punch [--format 9:16]
$CAPY explain render <folder> --stills 0,.5,1.2 --sheet   # look at every hit: just before, on it, 0.1 s after
$CAPY explain check <folder> ; $CAPY explain render <folder>   # 60 frames a second, motion blur, soundtrack built from the hits
```

Read `punch.js` (the calls) and one whole film, the one whose subject is furthest from yours, in `assets/explain/examples/`: `lock-punch` (a mechanism that bites), `volcano-punch` (a foam that swells and tears, carved like a woodcut), `coffee-punch` (the figures of a year, 9:16: a cup that overflows). **Take their way of staging, nothing else**: the same genre, and not one shape, colour or letter in common. `dive` into a round thing, starbursts and rays are the lock's signature. If a still of yours could be taken from one of them, start the look again.

## 1. Find the gesture

Every subject has one physical gesture that contains the idea: the key that bites the pins, the lid that blows off, the foam that tears its own walls, the column that outgrows the frame. It may be a mechanism, a fluid, a growth, a tear, a fall, a crowd. Name it in one line, then build the film on it: **what holds it back, what releases it, what it changes**. No gesture found means the subject is for the calm genre.

## 2. Choose the look from the subject

Write four lines before any code, and check that each comes from the subject, not from habit:

- **matter**: what it is made of, how it behaves when hit (metal rings, rock splits, paper tears, water splashes, foam swells, coffee pours);
- **colours**: one field colour per state of the story, two at most on the thing, one kept for the biggest hit only;
- **letters**: a family with the character of the subject (on a Mac: Futura, Didot, Rockwell, American Typewriter, DIN Condensed, Avenir Next Condensed, Copperplate, Superclarendon, Impact…); give a fallback. **Say where words live**: carved in the mountain, printed on the bag, painted on the door. Words that belong to a surface of the subject never float, and never look like another film's;
- **how an impact shows**: chosen among `burst`, `ring`, `chips`, `sticker`, `squash`, `shatter` (the thing broken along its own pieces), cracks or splashes you draw. The ready ones are a start: draw the fragments of **this** matter. Two kinds in a film, not all of them.

## 3. Write the score first

`tempo(bpm)`, then one `hit(second, power, sound)` per impact, on beats. Shakes and soundtrack both come from it.

| Moment | Share | What happens |
|---|---|---|
| Hook | the first 2 s | the thing, huge, and a question or a claim of 3 to 6 words; it moves at once |
| Tension | about half | the gesture held back, in close-up; hits that come closer together and louder |
| Silence | 0.3 to 0.8 s | the music stops, the picture nearly too |
| The hit | one | power 60, the colour changes on that very frame, the camera recoils |
| What it means | the rest | the consequence shown, then the number or the line to remember, held at least 1.2 s |

**Several figures to show** (a year, a balance sheet): choose the main one, it alone gets the gesture, the silence and the hit. Each of the others gets one staging of its own (a height, a pile, a street, a share of a crowd), one secondary hit (38 to 42) and 2.5 to 3 s. One thing carries each cut to the next (a sack that falls, an awning that unrolls, a `tide`), and the last picture comes back to the subject.

Powers: 8 a tick, 15 a word, 25 a hit, 60 the hit. If everything is loud, nothing is.

Most sounds are real recordings, with several takes used in turn. Sounds: `hit` `thud` `boom` `clack` `metal` `click` `tick` `snap` `pop` `boing` `note` `ding` `shatter` `bubble`; lasting, with `{ d: seconds }`: `whoosh` `fall` `riser` `scrape` `rumble` `wind` `pencil` `marker` `chalk` `page`. Options: `pitch` `gain` `pan` `echo`. A `whoosh` or a `riser` announces a hit: `sound(0, "riser", { d: 1, until: BIG })` ends on it. Grooves for `music(ranges, { groove, root, line })`: `drive` `break` `funk` `heavy` `light`; change groove, tempo and `root` with the subject.

## 4. Stage it

- **Close**: the part that acts fills at least half of the frame. The background is the matter itself or one flat colour, not a page.
- **Slow, then sudden**: the thing creeps, then gives way within 2 to 6 frames. Equal speeds everywhere kill the impact.
- **Weight is computed**: `thrown` for what is pushed, falls, bounces (`land: second` to fall on a beat); `squash` for soft things only; `steps` for what gains a notch at each hit.
- **The camera takes part** (`shot`): it follows the point of contact, jumps forward on a hit (`pulse`), recoils on the big one.
- **Words**: two or three at a time (`slam`), on a beat, never over the part that acts, each on screen at least 0.7 s, 1.2 s for two lines, counted from the second. `slam` makes a word hold in the frame, not in the thing it is written on: give `room` (pixels) for that. On a busy picture, words get a solid ground. When the picture changes on the hit, the word takes `{ cut: true }`: it would otherwise fly in over the previous picture. A word leaves at least 0.1 s before another takes its place.
- **Cuts** on a hit, by a move that makes sense: into a hole (`dive`), through the thing, carried by it (`wipe`).
- **The source** of a figure is written on screen: `figure("name", { source, at }, [values])` lists it for `check`, `note(source, { x, y, col })` writes it.
- **A number** is shown as that many things (`crowd`, with `part` for a share of them), as a height, a weight, a distance, then written.
- Nothing is impossible because it is fast: what leaves a place was seen in it, a hole stays darker than what surrounds it, parts touch what they push.

Tall frames (9:16): the action runs top to bottom; keep words between 12% and 80% of the height, the phone covers the rest.

## 5. Check

`check` sets the declared shakes aside to look for errors. It can miss a flash while the whole picture is on the move: look at the stills yourself, at each hit and 0.05, 0.1 and 0.3 s after (they include the shake), then at a few frames taken **from the finished file** around the big hits: the motion blur exists only there. It does not hear: say that the sound was built and placed by calculation, not listened to.
