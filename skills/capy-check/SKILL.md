---
name: capy-check
description: Use when a drawn or animated video, or a still of a character, must be checked before delivery, or when the user points at something odd in one - anatomy, body structure, limbs, faces, contacts, objects that float, feet that slide, a gesture that makes no sense, shapes that overlap badly, things that change between two shots. Also for "/capy-check", "vérifie la vidéo", "contrôle la cohérence", "il y a un truc bizarre", "check the movements", and before delivering any film made with capy-motion or capy-remake. Requires the capy-motion skill installed next to it.
---

# Capy Check: see the defect before the viewer does

**A part is fine only when a close-up shows it is.** Without this, reviewers look at small thumbnails, write "no defect seen" over a part that is plainly wrong, and drown the rest in twenty remarks.

```
/capy-check <video> [what worries the user]
```

```bash
CAPY="<folder of this skill>/../capy-motion/scripts/capy.sh"
[ -x "$CAPY" ] || CAPY="$HOME/.claude/skills/capy-motion/scripts/capy.sh"
```

## Who reviews

If you made the video, have a fresh agent do steps 1 to 4: give it this skill, the path of the video and nothing else (no source, no list of what you fixed). You do step 5. If you did not make it, review it yourself.

## Steps

1. `$CAPY inspect start <video> -o <folder>` (a new folder): the shots, as sheets with rulers in pixels of the video. Open every one.
2. In `grid.json`, list the **subjects** of each shot: whoever a viewer looks at, and whatever touches or overlaps them (the tree behind a head, the tool in a hand). Write `expected` from what you know of the real thing, **with numbers**, then where to look:

```json
{ "name": "man with ladder", "kind": "living", "parts": {
  "gesture": { "expected": "carries a ladder: 2 hands on it, weight on the shoulder, 1 step per second",
               "at": { "4.6": [880, 320, 460, 600], "4.9": null, "5.2": null, "5.5": [940, 320, 460, 600] } },
  "back-limbs": { "hidden": "out of frame" } } }
```

| Kind | For | Parts |
|---|---|---|
| `living` | a main subject, once, in the shot where it is largest; 3 per shot are enough | mouth, eyes-ears, head-neck, back-belly, front-limbs, back-limbs (and tail), feet-ground, gesture |
| `again` | the same one, same name, in the other shots | mouth, gesture |
| `small` | far away, or one of a crowd | shape, gesture |
| `object` | an object, a piece of scenery | shape, attachment, gesture |
| `text` | a title | letters, placement |

   `at`: seconds and a box `[x, y, width, height]` that follows the subject **and the camera**; `null` = between its two neighbours. mouth, feet-ground and gesture need 4 instants or more. Widest box: 30% of the picture for mouth, eyes-ears and feet-ground, 45% for head-neck and limbs. A shot with nobody: `"empty": "why"`.
3. `$CAPY inspect crops <folder>`, then open **every page** of `pages/`. For what happens fast (a break, a catch, a landing, a turn), also look frame by frame before judging: `$CAPY stills <video> --frames "10.4s-10.8s" --crop x,y,w,h -o strip.png`. For each part, in this order:
   - `marks` (mouth, eyes-ears, head-neck, limbs): the separate shapes, by colour and place, **without saying what they are**: `["pale oval, left", "pale oval, right", "dark gap between the second oval and the bar"]`.
   - `seen`: what a stranger would take these marks for, and how many of each. Two marks that can each be read as the same thing count as two, even if you can explain why both are there.
   - `verdict`: `ok`, `defect` or `unsure`, against `expected`. For a defect: `when` (the second where it shows best), `level` (`obvious`, `visible`, `minor`), `fix`, and the same short `cause` on every line that comes from one fault.
4. Put what no close-up shows in `coherence`, after looking at each sheet again for **two subjects that touch or overlap** (does a piece of one read as part of the other?) and at both sides of each cut: `[{ "at": 8.4, "subject": "...", "seen": "...", "level": "...", "fix": "..." }]`. Then `$CAPY inspect report <folder>`. It refuses an unfinished grid.
5. Read `REPORT.md`, open the close-up of each `obvious` and `visible` defect yourself, and drop the false ones. Open `FACES.jpg` too and **show it to the user, with its path**: in trials, reviewers cleared the same badly drawn mouth three times out of three, and the user had seen it at once. Never say that the faces are fine because the report says so. Correct, render, and check the corrected parts again. Tell the user the two or three that matter, not the list, and what was not judged: the rhythm in playback, the beauty of a movement, the sound.

## What to ask of each part

| Part | Questions |
|---|---|
| mouth | How many lines could be read as a mouth? When a mouth opens, its line **becomes** the edges of the opening: a closed-mouth line that stays, full thickness, beside or above an opening or a separate lip is a second mouth. Do the lips belong to the head, or to a piece stuck under it? Between the instants, does it move when the animal drinks, eats, calls? |
| head-neck, limbs | Follow the outline with a finger: a kink, a corner, a step, a gap, a limb that leaves the body at the wrong place? Right number of joints, bending the right way? |
| feet-ground | On the ground, not above or inside it? Does a planted foot stay on the same mark of the ground? |
| gesture | What is it doing, and would someone see it without the title? **What is attached, what pushes, what is free?** List every point that holds an object: each must be something that can hold. Does what should touch really touch? Does anything stay still that should move? |
| attachment | What carries it? Does it bend between its supports and not elsewhere? |
| coherence | Same animals, same number, same place, same light on both sides of a cut? Two bodies through each other? |

`obvious` means a viewer sees it at normal speed without being told: a wrong number of something, a broken shape, an object held by nothing, a gesture that does not happen. Being small does not make it minor: people look at faces and hands first.
