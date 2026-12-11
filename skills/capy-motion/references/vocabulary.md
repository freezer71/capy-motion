# Vocabulary for describing a video precisely

A reproduction blueprint reads without ambiguity when every movement carries its exact name. The terms below are the ones used by software, generation models and animation libraries.

## Contents

1. Editing and transitions
2. Camera
3. Animating an element
4. Easing curves
5. Typography
6. Image and material
7. Sound

## 1. Editing and transitions

| Term | What it is | How to recognize it in the measurements |
|---|---|---|
| Cut (hard cut) | Instant switch from one shot to another | One-frame spike, more than 45% of the frame changes (`shots.cuts`) |
| Pop | An element appears with no transition over an unchanged background | One-frame spike over a small area (`shots.pops`) |
| Cross dissolve (cross-fade) | Two images blend | Moderate, steady change over several frames, with no motion |
| Fade to black / to white (fade out, dip to white) | The image goes out | `shots.fades`, brightness falling in a ramp |
| Flash frame | 1 to 3 white or very bright frames | `shots.flashes` |
| Whip pan | A pan so fast that the image becomes a directional blur; often hides a cut | Transition with motion blur, translation of more than 100 px per frame |
| Zoom through, dolly through | The camera rushes into an element until it passes through it | Zoom that accelerates up to the transition ("takeoff"), radial blur |
| Match cut | Cut between two shots whose shape or motion carries on | Cut with no break in the motion curve |
| Wipe | A line sweeps across the frame and reveals the next one; hard or soft edge | Changed area that advances from frame to frame (`diff`) |
| Long take (one-take, continuous shot) | No cut: the camera links all the scenes | Very few cuts, several transitions made by movement |

## 2. Camera

| Term | What it is |
|---|---|
| Pan / truck | The frame slides horizontally (in 2D, the two are the same) |
| Tilt / pedestal | The frame slides vertically |
| Zoom in, push in, dolly in | The subject gets bigger |
| Zoom out, pull back, dolly out | The subject gets smaller, the scenery is revealed |
| Drift, creep | Slow, continuous movement at a roughly constant speed, which avoids a frozen image |
| Impulse | Short movement: accelerates, reaches a peak, decelerates |
| Landing, settle | Arriving at speed out of a transition and decelerating to a stop |
| Take-off | Accelerating up to the transition |
| Roll | The frame rotates around the lens axis |
| Handheld, camera shake | Fast, irregular jitter |
| Parallax | Near layers scroll faster than far ones: the sign of real depth |
| Virtual camera | Camera of an animation program, with no inertia and no shake |

Tool convention: `dx`, `dy` describe the movement **of the content** on screen. Content that moves left is a camera that moves right.

## 3. Animating an element

| Term | What it is |
|---|---|
| Fade in / fade out | Opacity rises or falls |
| Slide | The element comes in from one side |
| Scale in / out, pop | The element grows from a point |
| Blur in | Sharp on arrival, blurred at the start |
| Typewriter | The text is written character by character; note the rate (characters per frame) |
| Word-by-word, staggered lines | Reveal by offset units |
| Stagger | Several elements make the same movement with a fixed delay between them |
| Mask reveal, wipe on | The element is uncovered by a moving matte |
| Overshoot | The element goes past its place, then comes back to it |
| Bounce, spring | Overshoot followed by one or more damped oscillations |
| Anticipation | Small move back before the start |
| Squash and stretch | Deformation that conveys speed and impact |
| Counter roll, ticker | The digits roll up to the final value |
| Draw on, trim path | A stroke draws itself from one end to the other |
| Animating "on twos" | Each pose held two frames: 12 poses per second at 24 fps |
| Layout shift | The elements already present push aside to make room for a new one |

## 4. Easing curves

| Family | Feel | Typical use |
|---|---|---|
| Linear | Mechanical, constant speed | Drifts, continuous rotations |
| Ease-in | Starts slowly, ends fast | Exits, take-offs |
| Ease-out | Starts fast, settles gently | Entries, landings |
| Ease-in-out (S-curve) | Gentle start and end, fast middle | Camera moves from one point to another |
| Back, overshoot | Goes past, then comes back | Lively appearances |
| Spring | Oscillates while damping | Interfaces, "physical" elements |

The degrees (`Quad`, `Cubic`, `Quart`, `Quint`, `Expo`) tell the hardness: `easeInOutQuad` is soft, `easeInOutExpo` is almost a cut with a whip pan in the middle. A curve is always given in a reusable form: `cubic-bezier(x1, y1, x2, y2)`, or a spring `stiffness` / `damping` / `mass`.

Reference values: `easeOutCubic` = `cubic-bezier(0.33, 1, 0.68, 1)`; `easeInOutCubic` = `(0.65, 0, 0.35, 1)`; `easeInOutQuart` = `(0.76, 0, 0.24, 1)`; `easeOutExpo` = `(0.16, 1, 0.3, 1)`; `easeOutBack` = `(0.34, 1.56, 0.64, 1)`.

## 5. Typography

| Term | What it is |
|---|---|
| Cap height | Height of a flat capital (H, E): the size measurement that survives a change of font |
| x-height | Height of lowercase letters without ascenders or descenders; its ratio to the cap height characterizes a font |
| Weight | From 100 (thin) to 900 (black); estimated from the stroke thickness relative to the cap height |
| Width | Narrow (condensed), normal, wide (extended, expanded) |
| Tracking, letter-spacing | Space added between all the letters |
| Kerning | Adjustment between two specific letters |
| Leading, line-height | Distance between two baselines |
| Sans-serif / grotesque | No serifs; "grotesque" = a 19th-century design, with slightly irregular shapes |
| Geometric sans | Sans-serif built on the circle and the straight line |
| Slab serif | Thick rectangular serifs |
| Ink traps | Notches at the joins of strokes; they have become a style marker of recent display fonts |
| Monospace | All the letters have the same width |
| Uppercase / lowercase | |
| Variable font | One file, several axes (weight `wght`, width `wdth`…) |

## 6. Image and material

| Term | What it is |
|---|---|
| Low-key / high-key | Image dominated by the darks / by the lights |
| Lifted blacks | The darkest black is a gray: hazy, "film" look |
| Glow, bloom | Diffuse halo around a bright area |
| Motion blur | Smear proportional to speed; "180° shutter" = half the duration of a frame |
| Depth of field | Sharp zone; outside it, background blur (bokeh) |
| Chromatic aberration | Colored fringes, mostly toward the edges |
| Vignette | Darkened corners |
| Film grain, noise | Fine, moving texture |
| Glassmorphism, frosted glass | Semi-transparent surface that blurs what it covers |
| 2.5D | Flat layers laid out and animated in a 3D space |
| Placeholder, stand-in | Replacement media that holds the place of media that cannot be reproduced |

## 7. Sound

| Term | What it is |
|---|---|
| Tempo, BPM | Beats per minute; often readable at half or double as well |
| Beat / downbeat | The pulse / the first beat of each bar |
| Bar | Group of beats (4 in 4/4); at 24 fps and 174.5 BPM, one bar = 33 frames |
| Pickup, anacrusis | What comes before the first downbeat |
| Key | Tonal center and mode (major, minor) |
| Sub bass | Fundamental below 60 Hz, felt more than heard |
| Drum pattern | Placement of the hits over the 16 sixteenth notes of a bar |
| Riser, build-up | Sound whose level or pitch rises to prepare a key moment |
| Drop | The moment everything comes back after a build-up |
| Breakdown | Stripped-down passage (often with no bass or drums) |
| Hit, impact | Short, loud hit that marks an event |
| Whoosh, swoosh | Swept noise that accompanies a fast movement |
| Tick, click | Very short, high-pitched transient (interface) |
| Chime, ding | Short, bright sound with a definite pitch |
| Ducking, sidechain | The music dips when a voice or a kick drum comes through |
| Integrated loudness, LUFS | Average perceived level; −14 LUFS for platforms, louder for an ad |
| Sync point, hit point | Sound event placed on a visual event |
| SFX, sound effect | Sound added for an event in the image |
| Voice-over | Off-screen narration |

## Sources

- Named curves and their cubic-bezier equivalents: https://easings.net/
- Recommendation ITU-R BS.1770 (measuring loudness in LUFS): https://www.itu.int/rec/R-REC-BS.1770
