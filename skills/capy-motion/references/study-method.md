# Studying a video frame by frame

An agent does not watch a video: it looks at still frames and reads numbers. The whole method consists in making the right frames and the right numbers, then **writing nothing that does not rest on one or the other**. The final test is simple: someone who has never seen the video must be able to remake it with what you wrote.

## Contents

1. Read the overview and choose a strategy
2. Cut into sequences
3. The loop: look, name, measure, note
4. Measure a layout
5. Survey each tableau in full: shapes, layers, layout
6. Measure a move
7. Measure the text
8. Measure the sound and the rhythm
9. Traps already met
10. How far to go, and at what cost
11. Reread the blueprint as a reproducer

## 1. Read the overview and choose a strategy

After `capy all`, read `OVERVIEW.md`, then look at the sheets `frames/sheets/overview_*.png` and `viz/timeline.png`. The "Type" line of the cutting steers everything else:

| Measured type | What it is | Unit of study | Main tools |
|---|---|---|---|
| Edited with cuts | Live-action footage or generated shots, edited together | The shot | `shots`, `keyframes`, `color` per shot, `rhythm` (cuts on the beats) |
| Continuous animation | Motion design in a long take, virtual camera | The sequence (between two transitions) and the animated element | `strip`, `track`, `campath`, `align`, `measure`, `watch` |
| Mixed | Filmed shots with overlay (titles, embeds) | Both | Everything, separating the background picture and the overlay |

A video in a long take has very few cuts: the automatic **segments** (bounded by the transitions) are only a first draft. The real units are the narrative sequences, which you set yourself at the next step.

## 2. Cut into sequences

Go through the whole video a first time with frame strips (`capy strip`), in full, without measuring anything. Consecutive frames where it moves fast, one in two or one in four elsewhere. For each strip, write in `notes/study.md` what you see, with the frame numbers: who enters, from where, how; what changes; what exits.

At the end of this pass you must have a table of sequences (name, frame range, what happens in it in one sentence). It is the skeleton of the blueprint. Without this complete pass, one carefully measures details of a video one has not understood.

## 3. The loop: look, name, measure, note

For each sequence, and in this order:

1. **Look** — `strip` over the range (every frame if the animation lasts less than a second), `zoom` for the details, `frame --grid` for a held frame with pixel markers.
2. **Name** — give a name to each element ("Credits card", "coin", "jar") and to each move ("the camera goes down", "the counter changes"). The names become the sections of the blueprint.
3. **Measure** — what you have just named, with the right tool (next sections). One measurement per assertion.
4. **Note** — right away, in `notes/study.md`, with the frame number and the command that produced the number. A complete study is long: what is not written down is lost.

When a measurement contradicts what you thought you saw, the measurement is right — after checking it on its check sheet.

## 4. Measure a layout

First choose **the reference frame** of the scene: the one where the most elements are seen at once, sharp and held. It defines the "world" of the scene: all dimensions will be given in its pixels, and the camera will be described relative to it. In a long take, it is often the frame that follows an overall zoom-out.

- `capy frame --t f172 --grid`: the frame with a graduated grid, to read positions by eye.
- `capy layout --t f172`: automatic inventory of the blocks (cards, buttons, embedded media) with box, corner radius, fill color.
- `capy measure --t f172 --seed x,y`: fine measurement of an element from a point set inside it (box, radius, fill, gradient, color just outside, extent of the glow or the shadow). Look at the image produced: the green outline must stick to the element.
- `capy pick`: exact color of a point (text, rule) or dominant colors of a zone.
- `capy profile --line x1,y1,x2,y2`: values along a line — width of a stroke, stops of a gradient, reach of a glow.
- `capy zoom --at f76:590,730,100,100 --at …`: several enlarged details on one sheet, to describe an icon, a cursor, a logo.

For a scatter of dozens of objects (constellation, grid that fills up), do not survey the positions by hand: `capy blobs --t <final frame> --world <trajectory> --since <start>` gives the complete map with, for each object, its mean color and the frame where it appears. For elements repeated on a grid, measure the schedule cell by cell (when the cell enters the field, when its content appears) by following each cell with the camera trajectory.

An element visible only in another frame is related to the world with `capy align --a f150 --b f172 --point x,y` (direct matching, without drift) or `capy campath … --point x,y@f150`.

## 5. Survey each tableau in full: shapes, layers, layout

A description in sentences loses almost everything that makes a style: "flats without outline, rounded corners" says neither how many tones a rock carries, nor where it is in the frame, nor what is behind it. An agent that had only the blueprint wrote that what looked alike in its render came from the frames it had opened, not from the text. Two causes: only a few passages are studied closely, and the rest is summarized. The survey of a tableau removes both: **the whole** frame is cut into shapes, and **each** shape must be filed into a named element, itself filed into a depth layer. The tool rejects a survey that leaves a share of the frame without an element.

**Which frames.** One held frame per tableau: each shot, and each state of a long take when its content changes. `capy tableaux D` draws up the list (`notes/tableaux/index.json`) and shows it in sheets; set aside with `--exclude` the live-action footage, which is not surveyed. A tableau that comes back identical (a title card, a map) is surveyed once; the others get the status "same tableau as f…". Aim for all the tableaux of the video; on a long video, hand them in batches of ten to fresh agents, with the brief `assets/tableau-survey-brief.md` and two model surveys, and check the first batch before launching the next ones. On a 17-minute video: 189 tableaux, 19 batches, five to ten minutes per batch, four agents at a time. `capy tableaux D --status` says at any time what is left.

**The procedure.**
1. `capy regions D --t f12120`: all the shapes of the frame. A shape is a patch of color bounded by sharp edges, flat or gradient. Open the numbered map `probes/regions_f….png`, then the frame in flats `…_flats.png`: if the latter looks like the original frame, the cutting is good. To read the numbers of a dense zone, `--crop x,y,w,h`.
2. Write the survey in `notes/tableaux/<name>.json`: the layers from the farthest to the nearest, and in each layer the elements, each with the numbers of its shapes (`regions`) or a box that contains them (`boxes`).
3. `capy layers D --spec notes/tableaux/<name>.json`: open `tableaux/<name>/layer_plan.png`. Each layer must show what belongs to it and nothing else; the forgotten shapes are hatched in magenta. Correct the survey and run again, until everything is filed and each plan is right.
4. Write for each element what the measurement does not say: its `construction` (what simple shapes it is made of, in what order they overlap), its `motion`, its `role`.

**The layers.** At least: the background (sky, backdrop), the midground (the scenery behind the subject), the subject, the foreground (what passes in front: foreground framing elements, frames), and the overlay (labels, texts, interface). Add a layer each time two things are not at the same distance: in a pan, two sceneries that do not scroll at the same speed are two layers.

**The boxes.** A box takes the still free shapes that lie at least four fifths inside it. The smallest box helps itself first: so give a tight box to precise elements, a large one to backgrounds. What a box takes wrongly is removed with `except`; what sticks out of a box is named by its number.

**What the card gives.** `tableaux/<name>/CARD.md` and `card.json`: per layer and per element, the box in pixels and in percentage of the frame, the share of the frame, the number of tones and each tint with its share, the gradients with their stops, the main shapes and their silhouette (with, for a label with a tip or a bubble with a stem, its body and what sticks out of it; for a banner, the length of its tips); for the tableau, its tints and the style in numbers (share of flats and of gradients, number of tints that cover 90% of the frame, silhouettes). `atlas/`: one detail per element, at its original pixels, the rest dimmed. It is these images, with the card, that are given to whoever has to redraw.

**The construction rules, because a drawing is not a manner.** Give three model drawings to an agent and ask it for a new tableau: it takes up their overlay and scale, not their manner. Measured: its objects counted 5 to 13 shapes where a thumbnail of the reference is a small scene, and it had to measure itself, in the paths, the gap between a tint and its shadow shape. Once all the tableaux are surveyed, run `capy rules D`: it writes what repeats (the shading per material, the dimensions of the overlay, the templates per family, the number of shapes and tones of a character or an object according to its size) and assembles one sheet of examples per role. Write the `"role"` of each element in the survey: without it, it is guessed from the name. To whoever has to draw something else in the same style, give `RULES.md`, the sheets of the roles they will have to draw and two or three model drawings.

**The vector drawing, because a box is not an outline.** A card without outlines only gets the placement and the color remade. Measured on three tableaux redrawn by three agents that had only the card: the right tint in the right place on 93%, 80% and 68% of the frame, a skull turned into a disc with a hole, invented line drawings; their first gap, for all three, was the outline of the shapes. `layers` therefore also writes `drawing.svg`: each measured shape as a path, filed by layer and by element, in its tint. Rendered, it shows the same tint as the frame on 96.6% of the surface in median (measured on the 161 tableaux of one video: from 88 to 100%), halos and complex gradients included (they are color fields in it). With this drawing, the same three tableaux were remade at 99%, 98% and 95%, all their shapes in their place. It is from it that whoever has to remake the tableau starts; the card says what its paths represent. Open `drawing_render.png` next to `image.jpg`: what differs is what the measurement does not capture (a tone-on-tone shape merged into its support).

**What moves, because a still frame does not say how it came about.** Seven agents redrew a film with the cards, the drawings and the rules: all of them reported the same gap. Nothing said how a label enters, whether a ring rotates or draws itself, what is a separate piece, where a joint passes, how a cloth behaves, nor what there is under a piece that hides another; each one kept its own moves. Once the cards are written, run `capy pieces D --all` (8 s per tableau). For each tableau it writes the sheet of its states (`motion.jpg`: what was seen before, during and after), one strip per element that enters, exits or moves (`pieces/`), and a notice (`MOTION.md`): the range, what the scene as a whole does, what each element holds to (the scenery or the screen), its dated entry and exit with their gesture, and its moving pieces with their loop, their angle and their pivot. An entry by size is reread at every frame, and the notice gives its **curve**: on a map with five pinned labels, each one is born at 0.23 to 0.31 of its size, grows at constant speed, reaches its size in 7 frames, exceeds it by 19 to 21% at the twelfth and comes back to it in twelve more; the labels set under thumbnails, for their part, only overshoot by 5%. These measurements match those made by hand with `track` and `watch`: a banner tracked to the pixel reached 90% of its width at the 25th frame and stopped at the 39th; `pieces` gives 25 and 36. Always open the sheet before believing a number: tracking is done by color and gets lost on a gradient, on a tiny shape or when the camera travels; the notice then says "(gesture not measured)" or "moves, without the measurement tracking it (see the strip)". Run `capy rules D` again afterwards: its section 7 gives, per role, the most frequent entry gesture and its duration.

**What the survey does not capture.** A halo, rays, a gradient that starts from a center, a pale cloud, a very low-contrast stroke have no shape of their own: they stay in their support, about which the card then says "variable tint". Describe them by hand in the `construction` of that support, from `image.jpg`. Shape numbers change with `--step`: a survey by boxes and tints survives it, a survey by numbers has to be redone. The 98% threshold is counted in surface, so it does not see small shapes: on a 17-minute video, surveys filed at 99.9% in median left 8% of the shapes without an element (ripples, small clouds, eye sockets of a skull, reflections). These are the details of the drawing: read `--leftovers` to the end and file them into the element that carries them.

**Setting.** `--step` is the color gap that makes an edge (5 by default). If two neighboring tones stay merged (a character that gets lost in the ground), lower it; if a flat breaks into pieces, raise it. The `mixed_tint_shapes` line of the card counts the shapes where two tones stayed together: look at them on the map.

## 6. Measure a move

**The camera.** `capy motion` gives the list of moves (impulse, landing, takeoff, drift) with their curve. To reproduce, export the trajectory itself: `capy campath --from … --to … --ref <reference frame> --every 3`. Each keyframe says what it was measured by ("direct to the reference", "chain"): the former are pixel-accurate, the latter approximate. A trajectory does not cross a cut or an unreadable transition: one per scene.

**An element.** `capy track --t <sharp frame> --box x,y,w,h --from … --to …` tracks the element and fits its curves (position, scale). Always read the check sheet `*_check.png`. If the content of the element changes (counter, coins that leave) or if it half leaves the frame, the scale drifts: run again with `--model translation`.

**A moment.** To know at which frame a counter changes, a button lights up, a coin arrives: `capy watch --box … --follow <frame where the box is set>`. With `--follow`, the zone follows the camera — essential as soon as the frame drifts, otherwise everything "changes" all the time.

**A curve.** `capy ease --values "…"` names the curve of a series of values (one per frame): family, closest named curve, fitted `cubic-bezier`, spring if there is overshoot. Give the `cubic-bezier` in the blueprint: it can be reused as is in CSS, in After Effects or in Remotion.

**What changed.** `capy diff --a … --b …` shows the changed zones between two frames; `capy trail` overlays a range to reveal a trajectory (cursor, thrown object).

Vocabulary of moves and curves: see `references/vocabulary.md`.

## 7. Measure the text

`capy text` tracks each text over time: content, frames of appearance and disappearance, box, cap height, color, weight, measured kind of entry and exit (fade, slide, blur, typewriter with its rate). `capy ocr --t … --crop …` rereads a frame or a zone. `capy font` compares a crop to the available fonts and gives the closest one, with a comparison sheet; `capy fonts-fetch` installs a set of free fonts.

In the blueprint, a text size is given as **cap height** (pixels) and **box width**: these are the two measurements that survive a change of font. Details and limits: see `references/typography.md`.

## 8. Measure the sound and the rhythm

`capy audio` describes the soundtrack (level, tempo, meter, key, chords, rhythmic pattern, sections, events); `capy spectro` shows a range in detail; `capy transcribe` looks for speech; `capy tags` puts words on the music and the events. You cannot listen: always say "measured" or "labeled by the model", never "you can hear". Details: see `references/audio.md`.

`capy rhythm` crosses picture and music. Its automatic verdict only sees global events. **The events that carry the meaning — a click, a word, a number — are often tiny on screen**: spot them during the study, then check them against the grid:

```
capy rhythm <folder> --events "15:title enters,79:click 1,113:video revealed,146:+2000"
```

The output says for each one how many frames it falls from a beat and from a downbeat, and how many would be expected by chance. It is the numeric proof of "it is cut to the music".

## 9. Traps already met

| What one believes | What happens | Countermeasure |
|---|---|---|
| "The style fits in a few rules: flats, rounded corners, no outline" | Whoever remakes the video with these rules alone draws something else: a character with eyes two and a half times too big, a body in four tones instead of two. What looked alike came from the frames they had opened, not from the text | Survey each tableau in full (§ 5): all the shapes, filed by layers, with their boxes and their tints; and the characters separately (dimensions of the eyes, of the limbs, framing, walk) |
| "This label does not overshoot its size: the notice says nothing about it" | The tool related the size of a piece to that of its cutout, which counts the blended rim of its edge: a piece that came back exactly to its size read 2 to 3% too small, and a 5% overshoot fell below the threshold. It also dated the start at the last frame read without the piece, one to two frames before its birth, and gave no curve. A designer who had only these notices removed from the film a 5% overshoot that the reference does have, and slowed down the start | The size is related to the one measured the same way at the tableau's frame; an entry by size is reread at every frame and the notice gives its curve. A missing measurement is not a zero measurement: the notice says "no overshoot" only when the curve shows it |
| "The camera slides 588 px to the left" | The background was a plain gradient: nothing moved in it. It was the thumbnails that slid as a group to make room for the next one, while the top banner stayed on screen; and the camera trajectory, measured on these thumbnails alone, was off by 55 px | `pieces` realigns the trajectory on the shapes of the tableau, says whether the background follows ("a real camera") or not ("a group that slides over a fixed background"), and what each element holds to: the scenery or the screen |
| "This label has a 22 px radius" | Its box included its small tip: the corners left empty on that side passed for a rounding, its height counted the tip, and a two-tipped banner passed for a pill. A designer who had only the package saw it by placing their pieces next to the models | The card gives the `body` of the piece and what sticks out of it (`appendage`: tip or stem), and the `tips` of a banner; a radius of less than 5 px is confused with a sharp corner softened by the picture: look at the sheet before copying it |
| "I described the important passages" | The other tableaux have only one line, and that is where the reproducer invents | One survey per tableau; `layers` rejects the one that leaves a share of the frame without an element |
| "There is a cut at frame 1" | An element appears at once on an unchanged background | `shots` files these cases in `pops`: they are pops, not shots |
| "The camera moves at the start" | A single element moves on an empty background: the global motion is that element | Look at the strip; describe the element, not the camera |
| "The dimensions do not agree from one frame to the next" | The frame-by-frame chain drifts in blurry frames (up to 7% of zoom measured on a whip pan) | `campath` realigns each key on the reference; check with `align` |
| "The element shrinks during the move" | Tracking drifts because the content of the element changes | `track --model translation`, and read the check sheet |
| "This text does not exist" | Full-frame reading misses a thin text on a gradient background | `ocr --crop` on the zone; look at the overview sheets |
| "The title is 230 px high" | The glow around the letters inflates the box | Measure the cap height on a held frame, vertical `profile` if needed |
| "Nothing is synced to the music" | The automatic verdict ignores the small events that carry the meaning | `rhythm --events` with your own markers |
| "The click is early" | The picture deliberately precedes the sound by 1 to 3 frames (anticipation) | Note the offset: it is part of the recipe |
| "2-frame fade to black" | Often a longer ramp of which only the last frames are truly black | `watch` or `strip` on the last 12 frames |
| "The frame has a lime halo" | Seen on a still frame, it was a 14-frame flash at the moment the video ends; the rest of the time, nothing. A reproduction that makes it permanent bathes in a glow the original does not have | `glow` on each element that seems to glow: permanent or flash, start, peak, end, color, reach |
| "Dark background with a streak of light" | Two slanted bands sweep the screen in opposite directions and fade out; the same animation is replayed in the end card | `bands` on each sequence with a bare background; give the table frame by frame |
| "The card has a glowing outline" | The style of one screen was generalized to another: in the next sequence the same card has neither outline nor halo | Crop in real pixels (`zoom`) each element in each sequence; never carry a style from one sequence to another without having looked at it again |
| "The coins are points of light" | They are sharp discs that rotate in volume, grouped, and that pass behind a card | Crop the small moving objects over 3 or 4 consecutive frames, in real pixels |
| "The background gets lighter during the zoom-out" | The measured zone was a few screen pixels from a bright element: at small scale, its blur spills into the measurement (24 read for 8 to 22 real) | Measure a background in the middle of a real void, far from any element, at screen scale; check on a crop |
| "The coins have a diffuse glow" | In flight they are sharp; the big glow exists only at the place where they are absorbed, for 9 frames | Separate the object from the effect it triggers; date the effect (`glow` on a small fixed zone) |
| "On the click, the button gets lighter" | It sinks in (size × 0.86 in two frames), turns yellow, becomes blurry and casts a halo: four quantities that move together | For each micro-event, measure frame by frame the size, the color, the sharpness and the halo of the element, not just its brightness |
| "The transposition takes up the recipe well" (judged on a sheet of frames) | Cutting, camera and tempo were right, but the media were still images and the sound half as dense: the video had neither the energy nor the pace of the reference. Still frames do not show what moves | `review` before judging (the measurement, then the kit to have watched); describe in the blueprint and the export what lives in the frame (`inner_life`) |
| "No energy gap" (checked by the agent itself, meter in hand) | The number of key moments matched the reference to the hundredth; four camera jolts and a scroll of photos had been added for the measurement. The second-by-second profile did not resemble it for all that | The cue sheet to the agent, the measurement at review; read together the gaps per sequence, the second-by-second similarity and the key moments found |
| "The website has only four illustrations" | Only the public website had been scraped. The repository contained thirteen brand animations, the real sample photos and the demo figures | `kit` on the project folder; ask for it before writing the scenario |
| "The object is at this place, of this size" | Surveyed on a late frame where neighbors cover it: its frame is cut | `blobs` at several moments; keep for each object the frame of the image where it is whole |
| "The trajectory says zoom 1.06, it is a direct key" | Large animated, translucent elements covered the scenery: point matching latched onto them, and `campath` overestimated the zoom by 2 to 3%, "direct" keys included; `align` gave 1.04 | When animated elements cover the scenery, check two or three keys on a fixed pattern (correlation of a piece of scenery at several scales) or with `align` |
| "Each object arrives on its word" (seen on an overview at one frame per second) | The four objects were set in a cascade in 2 s, one to two seconds before being named | Date the entry of the object (`strip` every 6 frames, `watch`) and compare it to the frame of the word (`speech.json → words`) before writing "synced to the word" |
| "The voice pauses for 3 s" | The local transcription had skipped a whole sentence, without flagging anything (about a hundred words lost out of 2,640) | Cross-check with the official subtitles when the platform provides them, count the words per 30 s slice, and check a silence on the sound level |
| "A label lands on its word" | The rule came from three enumerations picked by eye. The complete inventory of the texts (`capy text`), matched against the spoken words, disproved it: out of 31 labels, 11 were on screen more than a second before being named, and the others were born from 0.6 s before to 0.85 s after their word | Write a text/voice sync rule only after the complete inventory, not from the cases one has looked at. Date the words of the official subtitles by aligning them on the local transcription, and give the whole distribution (how many before, how many after), not a mean |
| "The measurement says 4 blurry transitions in the animation" | `shots` calls blurry any transition that loses sharpness: they were a cross-fade during a zoom, two white flashes and a perfectly sharp whip pan | Look at each transition said to be blurry; for a whip pan, compare the sharpness of the edges along the direction of motion and across it (a motion blur erases only the former); declare the verdict in `notes/export.json` → `transitions` |
| "255 text styles" | On a long video, illustrated and mixed with live-action footage, text reading takes patterns of the scenery for letters (windows, bricks, crop rows) and tracks filmed texts (screens, packaging): 877 tracks out of 1,027 were not composed texts | Sort by the confidence of each track (`confidence`), check the threshold on a sheet of crops (`frames/text/`), set aside by rule in `notes/export.json` → `texts` |

## 10. How far to go, and at what cost

The useful level of detail is that of a reproducer: **anything they would have to guess is a gap**. Positions and sizes of recurring elements, to the pixel. Timing of events, to the frame. Curves of the main moves. Colors in hexadecimal. Content of the embedded media, in words (subject, framing, colors, motion).

Every frame looked at has a cost. To stay economical without losing precision:
- overview at one frame in 2 or in 4, consecutive frames only around events;
- crop (`--crop`) rather than look at the full frame when a single element interests you;
- prefer numeric outputs (`watch`, `track`, `campath`, `layout`) to images when the question is "when" or "where";
- one `zoom` sheet of eight details rather than eight frames.

## 11. Reread the blueprint as a reproducer

Before handing over the blueprint, reread it asking yourself, at each line, "would I know how to code it without guessing anything?". The holes below are those that a clean-room reproducer actually ran into.

- **A single value per dimension.** When the text of the blueprint and `blueprint.json` give the same thing, they must agree; otherwise say which one prevails.
- **The reference frame of each box**, as soon as the camera moves: a box without a moment means nothing.
- **Where each entry starts from and in which direction it goes.** "Enters from the right" and "streaks to the right" are two opposite moves: give the start point, the end point, and the start scale.
- **Cap height = flat letters** (H, E). Digits and round letters overshoot by a few pixels: say so, or give both.
- **What becomes of each element between two states**: does a badge stay during the next loading? where do the remaining objects go? in which direction does a counter scroll?
- **The phase of repeated elements** (grid, crowd): does each one start at the same time, offset, mid-cycle?
- **The camera on every frame**, transitions included: a trajectory that starts two frames after the transition leaves two frames to invent.
- **Counts consistent with the field.** "About a hundred visible objects" must fit in what the camera shows at that moment.
- **What must travel is in data, not in sentences.** The export package does not carry the prose of the blueprint. Store in `blueprint.json` the space of each scene (`scenes`), the dimensioned elements (`components`) and each animated device as tables (`mechanics`: how many elements, start and end frames, values before and after, paths). When a late precision corrects a section of the blueprint, it is the corrected value that goes into the table, with its source. Then open the dimensioned plans of the export: each box must fall on its element (`references/export.md`, § 4).
- **An effect is described by its measured result** (such color at the edge, such color at 75 px) rather than by an assumed setting ("40 px blur"): the reproducer will find the setting.
- **What was not surveyed is said** ("direction not surveyed", "free phase"): an announced hole costs less than an invented precision.

## Sources

- Method developed on the complete analysis of a motion design explainer (22 s, 532 frames), from which the traps of the table are drawn.
- OpenCV, tracking by pyramidal Lucas-Kanade optical flow and robust similarity estimation: https://docs.opencv.org/4.x/dc/d6b/group__video__track.html
- Named easing curves and their cubic-bezier equivalents: https://easings.net/
