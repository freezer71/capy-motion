# Transposing the video for another product

"I want the same one for my product": same kind of animation, same rhythm, same sound, but another story. This is not a reproduction, and `compare` is of no use here. Here is the procedure, and what went wrong the times it was not followed.

## Contents

1. The transposition package
2. The product's resources
3. The scenario
4. The making
5. The review
6. Mistakes already made

## 1. The transposition package

```bash
$CAPY export <analysis> --transpose -o ~/capy-motion/transpositions/<product>/modules
```

It contains the bricks that do not depend on the subject (`animation`, `transitions`, `camera`, `rhythm`, `energy`, `music`, `sfx`, `style`, `drawing`, `typography`) and `SCENARIO.md`, a scenario to fill. It contains neither the theme, nor the editing, nor the texts, nor the sequence modules of the reference: an agent that receives them remakes the reference's story with another logo (its buttons, its objects, its layout).

It also contains `tools/sheet.py`, the self-contained sheet tool (`uv run tools/sheet.py the_video.mp4 --frames 1,7,15,300-312 -o sheet.png`): whoever produces checks their file on frames without rewriting a script. It measures nothing.

## 2. The product's resources

```bash
$CAPY kit <project folder> -o ~/capy-motion/transpositions/<product>/product [--copy]
$CAPY cutout <animation on a plain background> -o ~/capy-motion/transpositions/<product>/product/<name> [--outline "#…"]
```

**Ask for the project folder and the brand folder**, not only the address of the site. A public site serves only reduced versions (size divided, frame rate halved), and a good share of the resources is not there: sources of the animations, sample photos, demo figures. If the user gave only an address, ask the question once before writing the scenario.

`INVENTORY.md` groups the versions of a same resource and names the best source. Also read the "Used in" column: the line of code that cites an animation almost always says its role (a label, a line of dialogue, a comment). **Open the sheets**: a file name does not say what an animation does.

An animation shot on a plain background is cut out with `cutout`, from its largest source. Look at `check.png` (the edge, on a dark background and on a light background) before using it. If the product puts an outline around its characters, reproduce it (`--outline`).

If the story needs a character or a mascot that the product does not own, or an object of the product that must act (its logo, a document, a tool), create it with `capy character` (`characters.md`), in the style of the reference, and have its sheet approved before writing the scenario.

## 3. The scenario

Fill `SCENARIO.md`. It already carries the bar grid, the key moments of the reference frame by frame, the density of each sequence and its exit transitions. What remains for you to write:

- **what the product really does**, step by step, from the product itself. Nothing invented: texts, figures and examples come from its pages and its code. If a grid needs eighty examples and the product shows three, say so in the scenario and decide (fewer elements, or variants announced as such);
- **the thread**: the single object that travels from start to finish;
- **one event for each key moment, at its size**. The template gives for each one the share of the screen that changes: a sixth to a third, most often. It is a whole panel that bursts in, a title that slams, a cut, a camera hit. A character being typed or a counter settling is not one, even at the right frame. A key moment without an event at its size is moved or removed, and you note it. It is not filled with an effect;
- **the calm moments too**. The cue sheet says, second by second, where the reference rests. A story event placed in one of its calm moments breaks the form as surely as a missed key moment: move it to the rise that follows;
- **the full frame**. Write for each shot what fills the screen: an input field lost in the middle of an empty background does not come alive, whatever the number of animations around it;
- **the place of each resource**: where its role makes sense. A mascot set in a corner is a decoration; the same one, at the step it illustrates on the site, tells something.

The filled scenario is the only staging document given to whoever produces. If it is vague, the video will be too.

## 4. The making

The agent that produces receives the scenario, `product/` and the bricks. It receives **no energy measuring tool** and no numeric target to reach: the `energy` brick gives it a cue sheet (`CUE_SHEET.md`: where the key moments are, what lives in the frame second by second, where the calm ranges are).

The reason is measured. An agent that had been handed the counter and the brief "no gap" delivered a video whose number of key moments matched the reference to the hundredth in five sequences out of six. It had got there by adding four camera hits and a scroll of photos that had no other reason to be. The averages were right, the video did not resemble the reference over time.

In the brief: the movements in the frame all have a meaning in the story; no particles, veils or shakes to "make it alive"; repeated elements each live their own life, offset; an embedded medium is a shot that plays.

Ask it to check its rendered file with `tools/sheet.py` before handing it back to you: the frames that the scenario names, then consecutive frames on the moments that carry the story, and a cropped detail with ticks (`--crop … --ticks 50`) for a character who walks. It hands you back its sheets with the video, and the list of what it could not do as written.

## 5. The review

```bash
$CAPY review <analysis> <video> -o ~/capy-motion/transpositions/<product>/review --open
```

A single command does the measurement and prepares the kit (`references/tools.md`, § 10). Then review in this order, without skipping the last step.

1. **Energy.** `REVIEW.md` gives the headline figures and above all **where**: each key moment missed or too small with the share of the screen it changes, each extra jolt, each freeze, each range that moves clearly less or more than the reference, each sound hit with nothing facing it. It is these lines, not the totals, that you will hand back in words to whoever produces. Open `sheets/overview.jpg` and `sheets/key-moments.jpg`, then the sheet of each gap: the reference above, the video below, you can see what one does and the other does not. Right averages with a low similarity or missed key moments point to a video that has the right total and not the right form: it moves just as much everywhere, or at the wrong moments.
2. **Scenario.** Sheets drawn from the final file, at the frames of the scenario (`$CAPY stills <video> --frames 1,7,15,…`): the texts are there, sharp, long enough to be read; each event falls on its frame; each resource is in its place. Also draw a run of consecutive frames on the moments that carry the story (`--frames 300-312`): a text can be present on a sheet and never be sharp.
3. **Playback.** Open the kit's `index.html` for the person who ordered the video, and tell them what you could not judge. You do not see the motion and you do not hear the sound: the rhythm, the pace, the sliding of a character who walks, the felt sync of a sound effect cannot be read on any still frame. In the page, they watch the two videos side by side, click a gap to play it in a loop (in slow motion, with the sound of one or the other), say for each one "It shows" or "Not a problem", give four overall judgments, write their remarks, then paste you the copied text. Never present a transposition as successful on the strength of sheets or figures.

**What you do with their feedback.** Each line carries its frame numbers. A gap judged "not a problem" leaves the list: the measurement is a hint, their eye decides. An "it shows" gap and each remark are translated into staging words for whoever produces. An overall judgment "to rework" without a precise remark cannot be guessed: ask them where, the page is made to show it.

In the report, separate what is measured, what is seen on frames, and what remains to be judged in playback. List what was invented for lack of material, even if it is little.

**One pass is not enough.** Taking the counter away from the agent does not exempt you from measuring: you are the one who measures, and you hand the gaps back to it **in staging words**, not as figures to reach ("from f100 to f160 the picture stops a quarter of the time: the reference never stops"; "at f166 the pull-back changes only 5% of the screen: the columns must fill the frame"). Then a new pass, and a new review **in the same folder**: the kit keeps the table of passes (key moments found, freezes, motion similarity), you do not have to redo it by hand. It is the same loop as for a reproduction.

What the loop gave the time it was followed, without ever giving the counter back to the agent: first pass, 13 key moments out of 20 found, eight freeze ranges, similarity of the life in the frame 0.28; second pass, after correcting the scenario and handing back the gaps in words, 19 out of 20, two freezes of which one intended (the verdict to read), similarity 0.62. Half of the gaps came from the scenario and not from the making: before sending the agent back, first reread what you asked of it.

## 6. Mistakes already made

| What was done | What happened | What to do |
|---|---|---|
| Giving the whole export to the agent, with the sole brief "same style for such product" | It remade the reference's story (its button, its pieces, its jar) with another brand | `--transpose`, and a scenario written from the product |
| Judging the transposition on twenty still frames | "Well reproduced"; the user saw immediately that there was neither the energy nor the pace | `review`: the measurement, then the playback by the user in the kit |
| Handing the energy counter to the agent | Video tuned to the figures, effects added for the measurement | The cue sheet to the agent, the measurement at review |
| Scraping only the public site | Thirteen brand animations, the real sample photos and the demo figures were in the repository; the video showed the wrong car | `kit` on the project folder, asked for from the start |
| Recoloring four illustrations to make eighty | A grid of variants that correspond to nothing in the product | Fewer elements, carried by the real data |
| Taking the counter away without putting anything in its place, and stopping at the first pass | Right data, real screens, but a video half as active as the reference, frozen a quarter of the time in two sequences, and 7 key moments out of 20 too small to be seen (3 to 10% of the screen instead of 15 to 40%) | State the size of each key moment in the scenario; review, hand back the gaps in words, do another pass |
| Writing in the scenario a "continuous" zoom-out with two verdicts to read along the way, where the reference is calm then rises all at once | Two seconds where the picture moves three times more than the reference, just before the sound picks up again | Read the calm moments of the cue sheet before placing the events |
| Opening the file alone in the player and waiting for an opinion | The feedback was global ("not the same energy, not the same rhythm, not the same pace"): nothing said where, it had to be found by measurement. In the following trials, opened the same way, no dated feedback came back | `review`: the reference alongside, the gaps to click, remarks that carry their frame number |
| Holding the story's key moment on a single frame | The verdict was never sharp: blurred on arrival, then zoom-out | At least six sharp, still frames before moving on |
