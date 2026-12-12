*Template to adapt — do not publish raw.* Outline of the reproduction blueprint (`BLUEPRINT.md`). Each section answers a question that whoever remakes the video without having seen it will ask. Delete what does not apply; leave no "to complete".

---

# Reproduction blueprint — [title of the video]

This document is enough, with `blueprint.json`, to remake the video **without ever seeing the original**. Everything in it is measured on the source or described from the frames; what is estimated by eye is marked "≈".

## 0. Conventions

- Format: **[width] × [height], [frame rate] fps, [N] frames (f0 → f[N−1]), [duration] s**, [sound: mono / stereo / none].
- Instants in frame numbers; pixels, origin at top left.
- Spaces used: [screen for such scenes; world A = the screen at f… for such others; …].
- Camera: `screen = zoom × world + (tx, ty)`, keyframes in `blueprint.json → measured.camera_paths`.
- Musical grid: [tempo], one bar = [x] frames, downbeat of bar k at frame [formula] — or "no regular pulse".
- Motion blur: [yes, shutter ≈ 180° / no].

## 1. Idea and structure

[Two to four sentences: what the video tells, through what device, to whom.]

| Sequence | Frames | Bars | What happens |
|---|---|---|---|
| 1. … | f… → f… | … | … |

Events synced on a downbeat: [list "event (frame, bar)", from `capy rhythm --events`].

## 2. Visual system

### 2.1 Colors
| Role | Value |
|---|---|
| Background | `#……` |
| Accent | `#……` |
| Main / secondary text | `#……` / `#……` |
| … | … |

[One sentence on the balance: high or low key, share of the accent in the frame.]

### 2.2 Typography
| Role | Probable original font | Closest available (`capy font`) | Weight | Case |
|---|---|---|---|---|
| Headings | … | … | … | … |
| Body text / interface | … | … | … | … |

Matching rule: cap height then box width, text by text.

### 2.3 Shapes and effects
[Radii, rule thicknesses, shadows, glows (color, reach), grain, vignetting, chromatic aberration, depth of field: where and how much.]

## 3. Components

For each recurring element, in its space:

**[Name]** — [shape] x,y w × h, radius r, fill `#……`, stroke, shadow or glow. Texts carried: "…" ([font], [color], cap height [n], position). States: [rest / hover / pressed / active…] and what changes between them.

[For a 3D object or an illustration: silhouette, visible faces, colors per face, highlights, angle.]

### 3.1 Surveyed tableaux

One tableau per shot and per state of a long take, surveyed in full with `capy regions` then `capy layers` (`references/study-method.md`, § 5). The blueprint gives the list; the detail is in `tableaux/<name>/CARD.md`, with a plan per layer, a detail per element and the vector drawing of the tableau (`drawing.svg`, the starting point for whoever must redo it).

| Tableau | Frame | Family | Layers (from farthest to nearest) | Elements | Range where it holds |
|---|---|---|---|---|---|
| [name] | f… | [framed card, profile scene…] | [background · midground · subject · foreground · overlay] | [n] | f… → f… |

For each family: what does not change from one tableau to another (the grid, the layers, the tints), and what changes.

## 4. Scenes

One subsection per scene or sequence.

### [Name of the scene] (f… → f…, space …)

**Background.** […]

**Settled state (frame f…).**
| Element | Box | Text size | Color |
|---|---|---|---|

**Camera.** [Trajectory to follow in `blueprint.json`, plus 6 to 10 markers in plain text: frame, zoom, (tx, ty).]

**Timeline.**
| Frame | Element | What happens (property, from → to, duration, curve) |
|---|---|---|
| f… | … | … |

**Scene entry and exit.** [Type of transition, duration, frame-by-frame detail if it lasts less than 8 frames.]

## 5. Embedded media

| Where | When | Content (subject, framing, dominant colors, motion) | Generation prompt (if generated shot) |
|---|---|---|---|

[Specify: to be replaced by substitutes, or media supplied by the user.]

## 6. Soundtrack

- **Music**: [labeled genre, tempo, meter, key, register, rhythmic pattern, level].
- **Structure**: [sections with start frames, and what distinguishes them].
- **Voice**: [full text with timestamps, pace, described timbre — or "no voice"].
- **Sound effects**: [frame, nature, what they accompany on screen].
- Synthesis cue sheet: `audio_cues.json`.

## 7. What matters most (in order)

1. […]
2. […]

[This list tells the reproducer where to put its effort, and the analyst what to check first in the comparison.]

## Review before handover

- [ ] Each dimension has a single value (text and `blueprint.json` agree, or "such file prevails").
- [ ] Each box given during a camera move has its reference frame.
- [ ] Each entry has its starting point, its direction, its starting scale, its duration, its curve.
- [ ] Text sizes are cap heights (flat letters), with the box width.
- [ ] We know what becomes of each element between two states, and the phase of the repeated elements.
- [ ] The camera is defined on every frame, transitions included.
- [ ] In `blueprint.json`: `scenes` gives the space of each range, `components` dimensions the elements, `mechanics` puts each device into tables — what stays in sentences here does not go into the export package.
- [ ] The effects are described by measured colors and distances.
- [ ] Each glow is stated as permanent or passing (`glow`), with its start, peak and end frames.
- [ ] Each bare background has been measured over time (`bands`): fixed, or table of the bands frame by frame.
- [ ] Each element has been re-examined in real pixels in each sequence where it appears (a style does not carry over from one sequence to another).
- [ ] The small moving objects (pieces, particles, cursor) are described from crops in real pixels. Their trajectory is surveyed frame by frame (`dots`), not described.
- [ ] What has not been surveyed is stated as such.
