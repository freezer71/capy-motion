# Reproduction blueprint — "Abstract Motion graphics" (opening, 8.8 s)

This document is enough, with `blueprint.json`, to remake the video **without ever seeing the original**. Everything in it is measured on the source or described from the frames. Levels: **M** measured by a tool (frame and tool in `notes/study.md`), **O** observed on frames, **I** interpreted. Values estimated by eye are marked "≈".

Source: opening of "Abstract Motion graphics" by I-Cheng Lee, CC BY 3.0 (Wikimedia Commons).

## 0. Conventions

- Format: **1280 × 720, 29.97 fps (30000/1001), 264 frames (f0 → f263), 8.809 s, no sound** (the file has no audio track: no music, no voice, no effects; nothing to resynthesize).
- Instants in frame numbers; pixels, origin at top left.
- **One space for the whole video: the screen.** There is no camera and no group move (M: `align` of f90…f158 against f118 gives zoom 1.0000 and offset 0; the background is identical on every frame). The "camera moves" listed by `capy motion` in `blueprint.json → measured.camera_moves` are elements moving: ignore them.
- No cut, no transition: one continuous take where shapes transform into each other.
- Musical grid: none (no sound).
- Motion blur: **yes, shutter ≈ 180°** (I: an edge moving 110 px/frame is smeared over ≈ 50 px, f190–f193). Render with sub-frames; do not blur by hand.
- Diamond metric: a "diamond of radius r" centred at (cx, cy) is the set |x−cx| + |y−cy| ≤ r (a square rotated 45°, tips r away horizontally and vertically, side r·√2). All tile decorations are concentric bands in this metric.

## 1. Idea and structure

A row of diamonds unfolds triangle by triangle on a pale plate, each diamond gets a pattern, the row turns into a 45° lattice of patterned tiles, the lattice comes apart tile by tile, and the last tile goes through a chain of metamorphoses (square, liquid fill, bar, dash, target). No text, no sound, two inks.

| Sequence | Frames | What happens |
|---|---|---|
| 0. Plate | f0 | background alone |
| 1. Fold-out row | f1 → f59 | 10 triangles unfold about the line y=373 into five diamonds; each diamond grows its pattern |
| 2. Lattice build | f56 → f112 | four row tiles jump to new cells, ten new tiles pop or wipe in: 15 tiles |
| 3. Lattice hold | f112 → f124 | complete, still |
| 4. Break-up | f124 → f175 | 14 tiles leave the frame one after another; the centre tile stays |
| 5. Tile to square | f157 → f179 | the centre tile fills, rotates 45°, becomes a 154 px square outline (held f171–f179) |
| 6. Fill, bar, dash | f180 → f238 | the square fills like a liquid, stretches into a bar across the screen, thins and shrinks to a dash (held f222–f235) |
| 7. Target | f239 → f263 | the dash darts left into a dot, inflates into a disc, hollows into a two-ring target (held f256–f263) |

## 2. Visual system

### 2.1 Colours

Base colours (at rest, near the screen centre — M):

| Role | Value |
|---|---|
| Background base (centre) | `#fefefe` |
| Blue ink | `#0668b1` |
| Magenta ink | `#e21977` |
| Light band inside framed tiles | `#e3e3e3` |
| Hairlines inside framed / multi-outline tiles | ≈ white `#ffffff` (O, 3 px, anti-aliased) |
| White inside the centre frame tile and the square | `#fefefe` |

**Background (M, fixed for the whole clip).** A circular radial gradient centred at **(640, 365)**, grey neutral (mid-tones 2–3 levels warmer: B below R). Luma by distance d from the centre:

| d (px) | 0–40 | 80 | 120 | 160 | 200 | 240 | 280 | 320 | 360 | 400 | 440 | 480 | ≥ 520 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| luma | 254 | 253 | 249 | 245 | 239 | 230 | 220 | 210 | 199 | 191 | 185 | 179 | 173 (`#adadad`, flat to the corners) |

**Shading rule — the most important colour fact (M + I).** Every shape is darker the farther it is from (640, 365), in **screen** space: a shape that moves changes tone as it moves, a bar has a darker end. Measured:

| d | ≤ 130 | 210 | 300 | 345 | 360 | 450 | 480 | ≥ 610 |
|---|---|---|---|---|---|---|---|---|
| blue | `#0668b1` | `#176aa9` | `#19639b` | `#195f93` | `#155c90` | `#0a4e83` | | `#01457a` |
| magenta | `#e21977` (≤ 150) | | | | | | `#a21557` | `#9b0e51` |

Reproduce it by drawing everything in its flat base colour and **multiplying the whole frame by the background falloff** (factor = luma/254: 1.00 at the centre, 0.68 beyond r 520). Far values match exactly (`#0668b1` × 0.68 = `#04477a`, measured `#01457a`; `#e21977` × 0.68 = `#9a1151`, measured `#9b0e51`). Between d 200 and 360 the measured blues are a little less saturated than a pure multiply (red up to +15): check your frames against the table. Consequence: the "dark magenta" tiles at the edges of the row are the same magenta.

Balance: high-key, light grey ≈ 84 % of the frame at the lattice peak, blue and magenta ≈ 6–7 % each (M `color`).

### 2.2 Typography

None (no text: `capy text` 0 track, none seen).

### 2.3 Shapes and effects

- Flat shapes, no outline, sharp corners (diamonds, squares), discs and rings. No glow, no grain, no shadow, no chromatic aberration.
- Motion blur 180° on every move (§ 0).
- **Fold lighting (O, approximate):** a triangle that is unfolding is lit during its first three frames: the face is lighter, more so toward its apex (blue down-fold f8–f9: `#6c9fcc` near the hinge, `#89a8c1` near the tip, against `#2b6fa4` at rest; magenta up-fold f1: hinge `#a4084e`, tip `#eba1c0`). Flat again from k+3.

## 3. Components

### 3.0 The lattice (M)

Cell (a, b) has its centre at **(640 + 152.5·a, 373 + 152.5·b)**, a + b even. A tile is a diamond of radius 150 (tips 300 apart); edge-adjacent tiles leave ≈ 5 px of background between their parallel sides. The row of sequence 1 is cells b = 0, a = −4, −2, 0, 2, 4 (x = 30, 335, 640, 945, 1250), tip to tip with ≈ 5 px gaps. Cells used: see `blueprint.json → components.lattice` (15 cells with their settled ranges).

### 3.1 Tile designs (M: profiles at f52 and f118; directions O)

Radii in the diamond metric, from the tile centre. "Background" means nothing is drawn (the plate shows through).

| # | Design | Construction (outer → inner) |
|---|---|---|
| D1 | solid | ink r ≤ 150 |
| D2 | framed | ink 150→126 · light `#e3e3e3` 126→100 · ink 100→91 · white line 90→86 · ink < 86 (±2 px between the blue and the magenta one) |
| D3 | multi-outline | ink 150→137 · white line 136→132 · ink 131→122 · line 121→117 · ink 116→109 · line 108→104 · ink < 104 |
| D4 | outline | ink 150→105 · inside: background (magenta) or `#fefefe` (blue centre tile) — identical at the centre once shaded |
| D5 | target (smaller tile) | ink 116→83 · background 83→47 · ink 47→24 · background < 24 (centre ≈ 3–6 px off its cell, see 3.2) |
| D6 | thin hatch "/" | stripes parallel to the tile's upper-left side (running lower-left → upper-right), 4 px wide, period 10.9 px measured perpendicular to them (20 stripes across the tile), background between, clipped to r 150 |
| D7 | hairline hatch "\" | stripes running upper-left → lower-right, 2 px wide, period 13.7 px perpendicular, background between |
| D8 | thick hatch "\" | ink border 150→142, white line ≈ 140, inside: ink stripes "\" with 3 px light gaps, period 13.8 px perpendicular |
| D9 | horizontal stripes | horizontal ink lines 3–4 px tall, period 18.75 px, clipped to r 150, background between (M f118 at x=1097: stripe centres y = 371.5 + 18.75·n, 17 stripes) |

### 3.2 The 15 tiles

| Tile | Ink · design | Cell(s) | Born | Pattern grows | Cell jump | Leaves |
|---|---|---|---|---|---|---|
| T1 | magenta · D2 | (0,0) → (1,−1) | folds f1 (up), f18 (down) | f24–f29 | f63–f70 | up-left f156–f164 |
| T2 | blue · D6 | (−2,0) | folds f8 (down), f24 (up) | f37–f42 | — | up-left, slow, fading f155–f175 |
| T3 | blue · D3 | (2,0) → (0,2) | folds f13 (down), f34 (up) | f44–f53 | f70–f78 | down f136–f143 |
| T4 | magenta · D9 | (4,0) → (3,1) | folds f20 (up), f41 (down) | f55–f59 | f76–f87, pale f80–f84 | right f141–f147 |
| T5 | magenta · D4 | (−4,0) → (−3,1) | folds f30 (up), f45 (down) | f53–f56 | f74–f79 | down-left f127–f131 |
| T6 | magenta · D5 | (−1,1), centre x ≈ 485 | pop f56–f58 | f60–f69 (see below) | — | down-left f160–f168 |
| T7 | blue · D4 white inside | (0,0) | pop f73–f77 | hole f76–f78 | — | stays (sequence 5) |
| T8 | blue · D5 | (4,2), centre x ≈ 1256 | pop f76–f82 | rings f80–f85 | — | right f130–f136 |
| T9 | magenta · D7 | (−1,−1) | stripes wipe in f86–f88 | — | — | up, pale, f137–f143 |
| T10 | magenta · D6 | (1,1) | stripes wipe in f88–f90 | — | — | down-left f148–f154 |
| T11 | blue · D2 | (−4,0) | pop f90–f93 | f94–f98 | — | left f133–f141 |
| T12 | magenta · D1 | (3,−1) | pop f92–f95 | — | — | up-left f143–f147 |
| T13 | magenta · D3 | (−3,−1) | pop f99–f102 | f104–f112 | — | up-right f148–f153 |
| T14 | blue · D8 | (2,0) | stripes wipe in f100–f102 (from its top tip ≈) | — | — | down-right f158–f168 |
| T15 | blue · D1 | (0,−2) | pop f102–f105 | — | — | up f124–f128 |

Dates are M (`capy watch` on each cell: change windows); directions are O. Before its pattern grows, a folded or popped tile is solid (D1) in its ink.

## 4. Scenes

### Sequence 0 — Plate (f0)
Background only (§ 2.1).

### Sequence 1 — Fold-out row (f1 → f59, screen)

**Fold.** Each triangle has its base on the line y = 373 (base = the tile's horizontal diagonal, 300 long; the triangles at x = 30 and 1250 are cut by the frame edges). It appears by unfolding about that base: the base stays, the apex moves away from the line, the visible height is 150 × h, with h by frame from its first visible frame k (M, same within ±0.02 for all ten):

| k | k+1 | k+2 | k+3 | k+4 | k+5 | k+6 |
|---|---|---|---|---|---|---|
| 0.28 | 0.88 | 1.05 | 1.07 | 1.08 | 1.04 | 1.00 |

(an overshoot of 7–8 % past the flat position, back at k+6), lit during k..k+2 (§ 2.3).

**Order (M):** k = 1 magenta upper at x 640 · 8 blue lower at 335 · 13 blue lower at 945 · 18 magenta lower at 640 · 20 magenta upper at 1250 · 24 blue upper at 335 · 30 magenta upper at 30 · 34 blue upper at 945 · 41 magenta lower at 1250 · 45 magenta lower at 30. Settled state f51 (M f52 grid): five diamonds, centres y = 373, x = 30, 335, 640, 945, 1250.

**Patterns (O, every-frame strips; growth from the tile centre outward unless said):**
| Frames | Tile | What happens |
|---|---|---|
| f24–f29 | T1 | a small diamond appears at the centre (f24), the light band and the line grow outward to their radii (f29) |
| f37–f42 | T2 | a hatched diamond patch grows from the centre over the solid tile until it covers it (f42); a thin outline at the tile's edge flashes f42–f43 and disappears |
| f44–f53 | T3 | the three white lines are born at the centre and expand outward one after another, each stopping at its radius |
| f53–f56 | T5 | a background hole grows from the centre to r 105 |
| f55–f59 | T4 | the stripes replace the solid tile with a wipe from the right edge, top first |

### Sequence 2 — Lattice build (f56 → f112, screen)

- **Pop-in** (T6, T7, T8, T11, T12, T13, T15): dot at the cell centre → full size in 5 frames, uniform scale about the centre, scale per frame from the last empty frame 0 · 0.07 · 0.35 · 0.74 · 0.97 · 1.00 (M, `ease`: easeInOutQuad, cubic-bezier(0.459, −0.036, 0.514, 1.114)). The tile pops solid, then its pattern grows from the centre.
- **T6 target in detail:** dot f56 → solid f58 → background hole grows f60–f62 → a dot at the centre f63 → inner diamond f64–f66 → its hole f67–f69 → settled f70.
- **T7:** solid f77 (half-widths 11, 53, 111, 144, 152 px at f73…f77, M) → white hole grows to r 104 f76–f78.
- **Wipe-in** (T9, T10, T14): the stripes appear progressively across the empty cell in 3 frames (direction ≈, not measured).
- **Cell jumps** (straight slide from cell centre to cell centre, motion-blurred; curve not measured, ease-in-out assumed): T1 (0,0)→(1,−1) f63–f70 · T3 (2,0)→(0,2) f70–f78 (a two-cell diagonal move, passing over (1,1) before T10 exists) · T5 (−4,0)→(−3,1) f74–f79 · T4 (4,0)→(3,1) f76–f87, faded to ≈ half opacity f80–f84 (O).

### Sequence 3 — Lattice hold (f112 → f124)
Settled state f118: the 15 cells of `components.lattice`; nothing moves (M: f104, f110 aligned to f118 at 0.01 px).

### Sequence 4 — Break-up (f124 → f175, screen)
Each tile leaves along a straight line until it is fully outside the frame, accelerating (ease-in, O on the blur; M for T2 below), with motion blur; dates and directions in § 3.2. "Up-left" etc. = along the lattice diagonals (45°); "up/down/left/right" = along the axes.
T2 is different: it slides up-left slowly while fading out, still visible when the square is settled. Its lower-right edge along the diagonal x = y, as a distance from (0, 0) along that diagonal (M): 606 (f154) 605 603 599 593 585 574 561 545 527 507 476 451 419 382 340 292 236 179 (f172); stripe contrast falls to ≈ 30 % by f165 (O: pale grey-blue).

### Sequence 5 — Tile to square (f157 → f179, screen)
| Frame | State (O, sizes ≈ read on a ×0.8 strip; settled state M) |
|---|---|
| f157 | T7: blue frame r 150 → 105, white inside |
| f158–f161 | a solid blue diamond grows at the centre (r ≈ 15, 38, 55, 95) while the frame thins toward its outer edge (≈ 3 px at f161) |
| f162 | solid blue diamond r ≈ 150, blurred edges |
| f163–f166 | rotates 45° to an axis-aligned square (octagon silhouettes = rotation blur), while a white square hole opens at the centre (≈ 0, 45, 110 px); f166: square ≈ 300 wide with a thick frame. Direction of rotation not readable |
| f167 | thin outline ≈ 300 wide, a blue dot at the centre |
| f168 | big outline faint (fading out); solid blue square ≈ 85 wide at the centre |
| f169–f170 | square ≈ 140 then ≈ 155, a white hole opens (≈ 55 at f170) |
| f171–f179 | **square outline: outer 564, 303, 154 × 154, stroke 12, inside `#fefefe`, centre (641, 380)** (M `regions` f176) |

### Sequence 6 — Fill, bar, dash (f180 → f238, screen)
All values M (`profile` every frame; tables in `blueprint.json → mechanics`).
- **Liquid fill f180–f187:** blue fills the inside (y 316–446) from the top; front y at x = 590 / 640 / 690: f180 319/338/343 · f181 334/359/358 · f182 360/368/359 · f183 386/388/362 · f184 399/409/398 · f185 410/437/434 · f186 422/full/438 · f187 full. Front soft (≈ 10 px), a wave that tilts alternately.
- **Stretch right f188–f194:** the filled square (x 564–717, y 302–456) keeps its left end; right end 717 (f188) 767 859 964 1080 1204, off-screen at f194 (accelerating).
- **Left end runs left f199–f209:** 557 535 494 430 345 247 152 81 35 9 1, 0 at f210 (ease-in-out); height unchanged (y 302–456): a full-width band, darker at both ends by the shading rule.
- **Thinning f208–f213:** top/bottom 310/448 · 323/435 · 337/421 · 350/407 · 363/394 · 372/385 (13 px), symmetric about y ≈ 378.5.
- **Shrinking f215–f222:** left end 26 112 270 464 671 817 896 918; right end 1275 1254 1212 1155 1100 1063 1044 1039 (ease-in-out).
- **Dash f222–f235:** x 918–1039 (122 × 13), y 372–385. Breath: left end 911 (f224), 905 (f225–f226), 911 (f227), back to 918 (f228). **Contraction** f236–f238: 921–1036, 931–1027, 933–1023 (anticipation).

### Sequence 7 — Target (f239 → f263, screen)
- **Dart f239–f243:** visible extent on y ≈ 380 (motion blur included): 896–976, 729–823, 474–590, 328–392, 296–330; f243 a dot ≈ 34 × 24 at (313, 379). The dash both travels (centre 936 → 776 → 532 → 360 → 313) and shrinks to a dot.
- **Disc and rings, centre (309, 381)** — radii (M):

| Frame | outer | hole | inner disc | inner hole |
|---|---|---|---|---|
| f244 | 75 | | | |
| f245 | 125.5 | | | |
| f246 | 130 | | | |
| f247 | 128 | 28 | | |
| f248 | 128.5 | 77 | | |
| f249 | 128.5 | 96.5 | 3.5 | |
| f250 | 128.5 | 92 | 30 | |
| f251 | 128.5 | 92.5 | 52.5 | |
| f252 | | | | 2 |
| f253 | | | | 16 |
| f254 | | | | 30 |
| f255 | | | | 31.5 |
| f256 → f263 | 128.5 | 92.5 | 52.5 | 28.5 |

Small overshoots: disc 130 for 128.5, hole 96.5 for 92.5, inner hole 31.5 for 28.5. Final colours (M f263): outer ring `#0a4e83` at its left edge to `#176aa9` at its right edge (shading rule), the gap and the hole are background.

## 5. Embedded media

None.

## 6. Soundtrack

None: the file has no audio track (`meta.json → audio = null`). No music, voice or sound effect to remake; render a silent video.

## 7. What matters most (in order)

1. The plate and the shading: the fixed radial vignette and the same darkening applied to every shape.
2. The fold-out: the order and the frames of the ten folds, and their overshooting curve.
3. The lattice: 300 px diamonds on a 152.5 px step, the 15 tiles, their 9 designs and stripe periods.
4. The order and direction of the exits, with T2's slow fade overlapping the square.
5. The bar sequence as measured end positions, frame by frame.
6. Motion blur on every move.

## Review before handover

- [x] Each dimension has a single value: `blueprint.json` prevails for the per-frame tables; this text quotes them.
- [x] Each box has its frame; there is no camera (screen space everywhere).
- [x] Entries: start point, direction, scale, duration, curve — given for folds, pops, the bar; **cell jumps and exits: curve not measured** (except T2), wipe directions ≈.
- [x] No text.
- [x] What becomes of each element between two states: § 3.2.
- [x] The camera is defined on every frame (none).
- [x] `scenes`, `components`, `mechanics` filled in `blueprint.json`.
- [x] Effects by measured colours and distances (background, shading).
- [x] Glow: none seen (`glow` not run: no element looks glowing).
- [x] Bare background measured over time with `profile` (fixed). `bands` not run (no band seen).
- [x] Tiles re-examined in real pixels at f52 and f118 (`zoom`).
- [ ] Small moving objects: the dart (f239–f243) is described by extents, not by `dots`.
- [x] Not surveyed, said: see "Known gaps" below.

## Known gaps (said rather than guessed)

- Curves of the cell jumps (sequence 2) and of 13 of the 14 exits: only start/end windows (M) and directions (O).
- Direction of the stripe wipes of T4, T9, T10, T14; how the rings of T3 / T13 and the bands of T11 expand frame by frame (only start and end frames).
- Sequence 5 sizes between f158 and f170 are read by eye (≈); the rotation direction is unknown.
- Fold lighting colours are read on two folds only.
- The pale travel of T4 (f80–f84) and the fade of T2: opacity not measured.
- Mid-distance shading deviates slightly from a pure multiply (red channel).
