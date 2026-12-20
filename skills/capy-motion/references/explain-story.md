# The story genre: understanding with someone

For "a story for children", "make it touching", "follow someone who…": someone wants something, meets the problem, and we understand because they do. Read `explain-flat.md` first (figures, drawing, truth). Kit: `kit.js` + `punch.js` (its `sound`, `hit`, `tempo`) + `story.js`.

Read `story.js`, and `assets/explain/examples/coat-story/film.js` (two children, two snowmen, one bet). **Take its way of telling, nothing else**: other people, other place, other light, other letters.

## 1. Find the story

Write these five lines before any drawing:

1. **Who, and what they want.** One person, one wish one can see ("that her snowman lasts").
2. **What people wrongly believe.** Someone in the film says it aloud. Without it, there is no surprise: choose another angle.
3. **What they try.** A gesture, not a speech: something is thrown, opened, put down, shared.
4. **Why it works.** One plunge inside the thing, 6 to 9 s: this is the lesson, and it must be exact. Read each sentence again as a physicist, a doctor, a historian would: "it gets lost" is not "it crosses slowly".
5. **What it changes for them.** The same idea serves a second time, the other way round, on the person themself. The last sentence is the one to remember.

If the person can be removed and the film still works, it is a `calm` film: go back to line 1.

## 2. Draw the people

`person(who, pose, t)` gives a supple figure, about 400 high, feet at (0, 0), turned to the right (flip with `at(x, y, -1, 1, …)`). `who` carries colours (`skin hair top cuff bottom boots scarf button hem seed`) and two functions: `back(dk)` draws what is behind the head, `front(dk, P, t)` what is in front (hair, hat, glasses, beard). **Change the silhouette, not only the colours**: one must know who is who from the shadow alone. Two people: one round and one pointed, one warm and one cold. For another species or a body seen from the front, see `characters.md`.

`play(t, REST, [[second, { what changes }, length], …])` is the acting. Only what is named changes; the move overshoots a little and settles.

| In a pose | What |
|---|---|
| `nx ny` / `fx fy` | near / far hand, from the shoulder (reach 115). **A raised hand is the far one**, at least 75 to the side: the near one hides the face |
| `nh fh` | 1: the hand closes, holds |
| `lean crouch head` | body, knees, tilt of the head |
| `lx ly eye up brow smile mouth tear blush` | where one looks, then what one feels: brow -1 worried, 1 angry |
| `feet: walk(distance, stride)` | a walk: the distance travelled decides the feet, which never slide. Arms swing against the legs |

- **The eyes first, the head, then the arm.** The others react 0.2 to 0.4 s later, and not in the same way.
- One acts, the others are nearly still. One feeling per moment, held at least one second.
- **Nothing moves by itself.** For something to change place, someone walks to it, reaches, takes it, puts it on.
- Change clothes behind something (the coat that passes), never in the open.

## 3. The place

- One place, three depths, one light. The light tells the time: it turns, reddens, falls; everything takes its colour.
- What melts, burns or grows changes shape; what does not (the hat, the carrot) keeps its own and falls with it.
- `brush` gives matter to a large shape, `grain` gives paper to the whole frame: last, and light.
- `camera(t, [[second, [x, y, zoom]], …])`: wide to say where, nearer to see a feeling. It moves between two actions, not during one.
- **The plunge**: zoom on a plain part of the thing until it fills the frame, then start the inside from that same colour. Come back by the same way. Hide the small moving things while the zoom is near its end.

## 4. The words

- `tell(t, from, to, "…")`: the sentence of the book, at the bottom, one at a time, 10 words at most. It says what the picture does not (the time, the thought), never what one already sees. 2.5 s at least, plus 0.1 s per word. Check its colour against the ground at each hour of the day.
- `bubble(t, from, to, x, y, mouthX, mouthY, ["line", "line"])`: only for the wrong belief, or the word that changes everything. Two bubbles at most in a film.
- A name inside the plunge: three at most.

## 5. The score

35 to 50 s. Order: the wish (4 s), the problem (4), the idea (3), the wrong belief (3), the plunge (8), what happened (5), the second time (6), the last sentence (4).

A small tune, `sound(second, "note", { pitch, gain: .15 })`, that thins out in the plunge; wind, steps, cloth, each on its gesture. No beat that hits, no shake above 8.

## 6. Check

`check`, then look yourself, full size: every hand that touches something, every face (is it hidden?), the frames just before and after something is taken or put on, the two ends of the plunge, each sentence at its darkest hour. Then `/capy-check`.
