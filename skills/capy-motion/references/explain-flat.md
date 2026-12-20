# Explaining flat: diagrams, charts, and the drawn genres

Read this when the user asks for a flat film (a diagram for a course, charts, a hand that draws, a punchy post), or for a chart laid over a world. Otherwise `explain.md`: a place invented for the subject.

| `--genre` | For | Guide |
|---|---|---|
| `calm` | a lesson, charts | this page |
| `punch` | a hook, a social post, an ad | this page, then `explain-punch.md` |
| `story` | a flat picture book | this page, then `explain-story.md` |
| `notebook` | a hand draws it step by step | this page, then `explain-notebook.md` |

`assets/explain/examples/lock/film.js` shows a mechanism, one state computed from `t`, two sections drawn from it; `examples/atom/` a zoom across scales. Their looks are theirs: not to be reused.

## 1. The form

Write one line per idea: **what the viewer understands at the end of this moment, and what moves to show it**. One idea per moment, one strong thing on screen. If nothing needs to move for the idea to be understood, it is a title or a still.

Then pick the form from what there is to understand:

| To understand | Form | In the kit |
|---|---|---|
| What it is made of | the thing whole, then opened, its parts named one by one | `union`, `within`, `label` |
| What its parts build | the pieces assemble, from the inside outwards | `tiles` + `build` |
| How big, what is inside what | one continuous zoom, with a ruler of sizes | `zoom`, `ruler` |
| How it works | the cause, then its effect, in real order, slowly, twice; first what fails, then what works | one state computed from `t`; `rest`, `spring`, `arrow`, `halo`, `badge`, `keys` |
| One number worth the frame | a counter | `counter` |
| Which is larger | bars from zero | `bars` |
| One more each time | rows that arrive one by one, the scale follows | `bars` with `at` on the rows |
| The same things before and after | the same bars change, then put themselves back in order | `bars` with `then` |
| A quantity through time | a curve, axis from zero | `curve` |
| Parts of a whole | 100 dots | `shares` |

The calls used everywhere (times in seconds, places in pixels of the frame, `W` × `H`):

| Call | What it does |
|---|---|
| `title(t, from, to, "Big\nline", ["small line"])` | where `look({ title: { x, y, size, al } })` says (else top left, first line at y = 190, 250 in a tall frame); each small line 44 px lower; keep the picture clear of it |
| `label(t, from, to, x, y, tx, ty, "Name", "detail", "right")` | (x, y) on the thing, (tx, ty) beside the name; `"right"` when the name stands to the left of the thing |
| `win(t, from, to)`, `sm(t, from, to)` | presence 0 → 1 → 0; progress 0 → 1 |
| `at(x, y, sx, sy, f, angle)` | draws `f` moved, scaled, turned |
| `fade(k, f)` / `A(k, f)` | a whole object fades / each shape fades alone, what is behind shows through |
| `keys(t, [[second, [x, y, scale]], …])` | a view, an angle, a travel: held, then moved |
| `build(tiles(box, size, centre), u, f)` | `f` laid piece by piece, `u` from 0 to 1 |
| `note("…")` | bottom left; charts write their source there: stop yours before a chart |

The names of the kit (`c`, `at`, `box`, `keys`, `line`, `ball`…) are taken: "already been declared" means one of yours is. French, or another language: `locale: "fr-FR"` in `look`, and the real apostrophe (’).

Not in the kit, on purpose: pies, 3D charts, two vertical axes. Two measures on different scales are two charts.

## 2. Drawing

- A mechanism is computed, not animated by hand: pins ride the profile of the key, springs take the room left. Every view is drawn from the same numbers, and a short script checks that nothing goes through anything.
- **The subject is recognisable on the first frame**, in the form people know. The classic diagram first; the truer, stranger picture afterwards, if it serves.
- Flat drawing: a soft fill, an outline in a darker shade of the same colour, one shadow shape, one highlight. Keep one style for the whole film.
- A thing made of parts shows **its real parts**: a body is laid by cells, not by dots. What is not made of them (clothes) is not drawn as if it were.
- Details earn their place by being true: look at reference pictures before drawing an organ, a machine, a tool.
- Limbs, hoses and arms: one supple shape bent at the joint (`limb`), never two sticks side by side. A gesture starts at the shoulder, the hand follows late, the rest of the body answers.
- **A hand, a face, an animal, a tool held close: never from memory.** Open three or four real photographs first (Wikimedia Commons, licence noted), keep the one seen from your angle, lay a grid on it, read off the joints. A finger has three straight parts and bends at its joints; a curved finger is a hook. What is held is touched, and between the fingers one sees the palm in the shade, not the background. Then look at your drawing at twice its size beside the photograph.
- A hole is darker than what surrounds it; lighter, it reads as a solid part. When something leaves a place, show it **in** that place first, then the place empty, then what that changes (the bolt in the frame, the empty hole, the door that opens).
- A name stands beside the thing, tied by a line whose end is **on** the thing.

## 3. Moving from one picture to the next

- The thing that is left is still there when the next one covers it. Never remove first, then draw.
- A layer that grows over another is opaque where it has grown, and the one below never sticks out of it.
- Each level of a zoom is drawn only near its own size, and fades; nothing is switched off.
- About 4 to 7 seconds per idea. Names arrive after the movement, not during it.
