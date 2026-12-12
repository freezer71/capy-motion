# Brief: survey a batch of tableaux

To give to a fresh agent, with the number of its batch. Replace the three paths between square brackets; keep the rest. First write two model surveys yourself, of different families, check the first batch before launching the next ones, and add to the section "What the first batches taught" what each batch teaches you about this video.

---

You survey tableaux of an animated video, so that another agent can redraw it without having seen it. This is analysis work on still frames, with two commands of a local toolbox.

## Where things are
- Analysis: `A=[analysis folder]`
- Tool: `CAPY=[skill folder]/scripts/capy.sh` (to redefine at each command: the variable does not carry over from one call to the next)
- Your batch: `$A/notes/tableaux/batches/batch-NN.json`: for each tableau, its `id`, its `image`, the `range` of its shot.
- To read first, it is short: `[skill folder]/references/study-method.md`, § 5 only.
- Two model surveys: `[the two surveys written by the analyst]`. Open the `layer_plan.png` of one of them once to see the expected result.

## For each tableau of the batch
1. `$CAPY regions $A --t f<image>` then open `$A/probes/regions_f<image>.png`: the numbered map of all the shapes. To read the numbers of a dense area: `--crop x,y,w,h`.
2. Write the survey `$A/notes/tableaux/f<image>-<short-name>.json`:
   - `"name": "f<image> <short name>"`, `"image"`, `"family"` (framed card, site seen from above, profile scene, infographic, title card, close-up of objects, character seen from behind in the foreground…), `"range": "f… → f…"`, `"note"`: two sentences on what the tableau shows and its depths.
   - `"layers"`, from the farthest to the nearest. Each layer has a `"name"` and `"elements"`.
   - An element takes its shapes by their numbers (`"regions": [..]`), by a box that contains them (`"boxes": [[x, y, w, h]]`), or by their tint (`"tints": ["#58aa7f"]`, with `"within": [x, y, w, h]` and `"tint_tolerance"` if needed). `"except": [..]` removes shapes taken by mistake.
3. `$CAPY layers $A --spec <survey>` then open `$A/tableaux/<name>/layer_plan.png`. Correct and rerun until at least 98% of the frame is assigned **and** each layer shows what belongs to it and nothing else. `--show "<element>"` writes a map of the shapes of that element with their numbers.

## What makes a good survey
- **One element per thing that would be drawn separately**: a character, a tree, a rock, the ground, the sky, a label, a frame. No catch-all "scenery" element.
- **The layers that exist**, among: background, midground, subject, foreground (what passes in front), overlay (texts, labels, frames). Add one when two things are not at the same distance.
- **`"role"` for each element**, taken from this list: background, ground, relief, vegetation, building, character, animal, object, shadow, light, medallion, banner, label, pedestal, frame, text. The construction rules of the video are computed per role.
- **`"construction"` for each element**: what simple shapes it is made of, in what order they overlap, how many tones, from which side the light comes. Write what you see on the frame, not what you assume.
- **No invented motion**: you see only one frame. Write `"motion"` only if the brief gives it to you.
- On-screen texts are elements of the overlay layer; write their exact text in the name, between quotation marks.

## What the first batches taught
(Points surveyed on a 17-minute video, 189 tableaux, 19 batches: to keep, and to complete.)
- **Shape numbers change** when `regions` is rerun with another `--step`. A survey by boxes and by tints survives the change; a survey by numbers has to be redone.
- **A character's box takes the wall or the sky that passes behind it.** Add to the element `"except_tints": ["#…"]` with the tint of the background: the box will not take the shapes of that tint.
- **A gradient background swallows what has little contrast** (distant reliefs, fine lines, halos). Try `--step 3`; if the thing stays merged, describe it in the `construction` of the background and say so in your report.
- **The tint of a shape can be a misleading average**: if the card writes "variable tint", or if a background looks plain to you while the frame shows a gradient, open `$A/tableaux/<name>/image.jpg` and describe the gradient yourself (its colors, its direction).
- **The character seen from behind looking at the scene**, cut by the frame, goes in the "foreground" layer.
- **A shape that joins two things of the same tone** (a ring and its label): keep it in a single element and say so in its `construction`.
- **Several states of the same scenery in your batch**: survey the most complete one in full; for the others, write a survey without layers with `"same_tableau_as": "f…"` and `"differences": [...]`.
- **Always open the layer plan**, except for a tableau with one or two elements on a plain background: "99% assigned" does not say that each shape is in the right element, and several batches found on the plan errors that the number hid.
- **A background cut into several shapes** by what passes in front (a sky between branches): `"tints": ["#…"]` without `"within"` takes all the shapes of that tint in the whole frame.
- **A speech bubble, a blurred halo**: a separate element if they have their own shapes; otherwise describe them in the `construction` of what carries them.
- **The shapes left without an element**: `--leftovers` lists them all with their number, their box and their tint. The 98% threshold is counted in area: once it is reached, there often remain dozens of small shapes (ripples, small clouds, orbits, reflections). Assign them too, in the element that carries them: they are the details of the drawing.
- **Finding numbers without reading the JSON**: `$CAPY regions $A --t f<image> --list --crop x,y,w,h` lists the shapes of an area (number, box, tint, silhouette).
- **The step is given to both commands**: `regions --step 3` then `layers --step 3`. Otherwise `layers` redoes its segmentation at step 5 and no longer recognizes the numbers.
- **On a very cut-up scenery** (several hundred shapes), take the elements by tints with `"within"` rather than by numbers: it is faster and it survives a change of step. The stops of a gradient are read in `probes/regions_f….json`, field `gradient`.
- **A split screen** (two scenes side by side, separated by a sharp edge): survey both halves, each with its elements, in the same tableau; name the layers "… (left)" and "… (right)". If one half is already surveyed elsewhere, say so in its note and survey it anyway roughly (sky, ground, subject).
- **A shot whose states are different sceneries** that follow one another: survey each one in full.
- **"The most complete"** is the one that shows the most different things. A view that contains elements absent from the other (a sea, mountains, a text) is not a state: survey it in full too.
- **Reading the layer plan**: in each view, what belongs to the layer is in color, everything else is darkened. The first view shows the whole frame, with in hatched magenta what is assigned nowhere.
- **A cast shadow merged into what it darkens** (the shadow of a character on a wall): describe it in the `construction` of the element that carries it, with its tint and its place.
- **The two ends of a pan** often show things that the middle does not show (a wall, a whole character): survey them in full, not by differences.
- **The output folder** carries the name of the tableau without accents or special characters (`taş` becomes `tas`): the `layers` command prints its path.
- **An element made of several similar things** (houses, tents, trees): a single element in the plural, with one box per thing, and in its `construction` how a single one is made and how many there are.
- **A tiny character at the scale of the scenery** stays a "character" element; state its size in pixels in its `construction`.

## Special cases
- Transition frame, blurred, almost empty or filmed: do not survey it, and mark it "discarded: reason".
- Same tableau as another of the batch, except for a detail: survey the most complete one, and mark the other "same tableau as f…".
- Two neighboring tones stay merged in a single shape (a character in the ground): rerun `regions` and `layers` with `--step 4`, then `--step 3`.

## Rules
- Edit neither the code of the tool nor `index.json`. Do not open folders other than those cited here.
- Four attempts at most per tableau; beyond that, leave it incomplete and say why.
- Be sparing with the images you open: the numbered map, then the layer plan; a zoom only if needed.

## Final report, short
A table: id · name · layers · elements · share assigned · remark. Then the list of the discarded and the repeated ones. Then what bothered you in the tool or in this brief.
