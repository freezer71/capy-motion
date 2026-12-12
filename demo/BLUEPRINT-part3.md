# Reproduction blueprint — "Abstract Motion graphics" (part 3: f600 → f929, 11.0 s)

This document, with `blueprint-part3.json`, is enough to remake the last third of the film **without seeing it**. It is read together with the opening's blueprint (`demo/BLUEPRINT.md`, `demo/blueprint.json`), whose conventions it keeps and does not repeat. Levels: **M** measured (script or `capy` command in `notes/study.md`), **O** observed on frames, **I** interpreted. "≈" = read by eye. When this text and `blueprint-part3.json` give the same table, the JSON prevails.

Source: "Abstract Motion graphics" by I-Cheng Lee, CC BY 3.0 (Wikimedia Commons).

## 0. Conventions

- Same as the opening: **1280 × 720, 29.97 fps, frame numbers of the whole film (this part f600 → f929, 330 frames), no sound**; one space, the screen; no camera; no cut; motion blur by sub-frames, shutter 180°; plate (radial gradient) and **shading rule** (draw flat, multiply the whole frame by the plate falloff) unchanged. Diamond metric as in the opening.
- **Centre of this part: (640, 360).** Every figure below is centred on it (the opening used (640,365) for the plate — unchanged — and y = 373 for its row). The plate is re-measured at f920: the opening's table within 1–3 levels (M).
- No camera (M): `capy align f640/f641` finds no transform, and at one frame the squares of the tunnel grow by different factors (×1.40, ×1.22, ×1.14, ×1.07 from the inside out between f640 and f641). Every "zoom", "rotation" and "impulse" of `capy motion` in this range is an element. The "cut" of `capy shots` at f853 is the bands collapsing (§ 4.12).
- "Cell (x0,y0)" = top-left corner of a 216 × 216 box holding one right isosceles triangle (legs 216). **Blue triangles have the right angle at the bottom-right** (vertices (x0+216,y0), (x0+216,y0+216), (x0,y0+216)); **magenta ones at the top-left** (vertices (x0,y0), (x0+216,y0), (x0,y0+216)). The hypotenuse of both runs lower-left → upper-right.
- "Apothem a" of a square outline = distance from the centre to the middle of its stroke.

## 1. Idea and structure

The outline left by part 2 becomes the first of a tunnel of square outlines that grow, turn and drift from magenta to blue; the last one stops, fills like a liquid, is cut into two triangles; ten more triangles unfold like folded paper, slide and stack, meet, split and blow up into two hatched fields that cover the screen, turn a quarter turn, collapse into the row of triangles that opened the film, which folds away. The plate stays alone to the end.

| # | Sequence | Frames | What happens |
|---|---|---|---|
| 3.0 | Diamond to outline | f600 → f606 | the solid magenta diamond hollows from its centre into a 13 px outline |
| 3.1 | Tunnel | f607 → f720 | 17 square outlines born at the centre grow past the edges while turning 135° clockwise; ink magenta → violet → blue |
| 3.2 | Last square, liquid fill | f699 → f721 | the last square stops at 240 px, contracts to 216 px while blue fills it from the top; solid f715–f721 |
| 3.3 | Cut | f722 → f740 | the square is cut along its diagonal; the halves slide along the cut, the upper one turns magenta |
| 3.4 | Paper folds | f725 → f752 | 10 triangles (5 blue, 5 magenta) unfold about their diagonals with a grey back face |
| 3.5 | Slides and stacks | f741 → f778 | 10 straight moves, most with anticipation, stack all blue on one cell and all magenta on another |
| 3.6 | Meet, split, hatch | f779 → f792 | the two triangles back off, meet along x=638, split to the bottom and top edges; hatching on at f789 |
| 3.7 | Growth | f793 → f801 | both scale ×3.4 about their outer corners into two half-screen hatched fields |
| 3.8 | Corners, cover | f802 → f826 | 6 hatched corner triangles fly in with overshoot; the fields then cover the screen: vertical split |
| 3.9 | Split held | f826 → f835 | blue left, magenta right of x = 634.5 |
| 3.10 | Quarter turn | f836 → f851 | the split turns 90° counter-clockwise about (640,360) with a spring; held from f848 |
| 3.11 | Collapse | f851 → f855 | both bands collapse onto y = 360, uncovering five hatched row triangles |
| 3.12 | Row | f855 → f892 | hatching fades (f856–f859); the five triangles fold away right to left |
| 3.13 | Plate | f893 → f929 | empty plate |

## 2. Visual system — what changes from the opening

### 2.1 Colours
Inks, plate and shading rule: the opening's (`#0668b1`, `#e21977`, plate table, multiply by the falloff). Measured in this part (near the centre): blue `#0367b2` (square, f716), magenta `#e01b78` (row, f860).

New in this part:

| Role | Value (near the centre, before shading) |
|---|---|
| Tunnel ink | one colour per frame for all squares: mix t from `#e21977` (t=0) to `#0668b1` (t=1), linear in RGB; t = 0 (f607), 0.15 (f613), 0.2 (f629), 0.5 (f641), 0.7 (f648), 0.85 (f655), 1 (f666 →); per-frame measures in `mechanics.tunnel` (M, ±0.05) |
| Newborn squares | paler: apparent opacity 0.55, 0.7, 0.75, 0.8 at ages 1–4 frames, 1 from age 5 (O) |
| Grey back face of a fold | gradient perpendicular to the hinge: `#b4b1b0` on the hinge (plate − 57), `#bebcba`, `#c9c6c5`, `#d4d2d0`, `#dcdad8` at 0.12, 0.25, 0.38, 0.5 of the half height, plate beyond 0.55 (M f729) |
| Hatching, blue | ground `#0565ad`, light stripe `#4190cb` |
| Hatching, magenta | ground `#de1872`, light stripe `#ef519e` |
| Square while being cut | upper half `#5e5ba3` (f723), `#a35996` (f724), magenta from f725 |

**Shading of the full-screen hatched fields (M f830):** the same multiply rule, ground and stripe darkened together: blue ground `#0565ad` (d ≤ 60) → `#1568a7` (200) → `#196296` (300) → `#115486` (400) → `#034678` (500) → `#024476` (≥ 550), stripe `#4190cb` → `#4b8dc0` → `#4882ae` → `#3c729c` → `#2d638d` → `#2a608b`; magenta ground `#de1872` → `#d12673` → `#bb286a` → `#a91e5d` → `#991150` → `#950f4d`, stripe `#ef519e` → `#e35799` → `#cd528c` → `#b8457d` → `#aa376f` → `#a6356c`. The fields thus show the plate's vignette as a dark rim.

### 2.2 Typography
None.

### 2.3 Shapes and effects
- Square outlines: stroke = 0.14 × apothem (inner half-side 0.93 a, outer 1.07 a) at every size (M FWHM, 0.13–0.15) — an outline that scales with its square.
- **Hatching** (f789 → f858): light stripes on the ink, parallel to the hypotenuse "/" (lower-left → upper-right), **perpendicular period 19.3 px** (27.3 px along a row), light stripe 24 % of the period (≈ 4.6 px, soft). The stripes keep their screen size when the triangles grow (I: a screen-size pattern clipped by the shapes) and turn with the fields (they are "\" after § 4.10). Appears at once at f789 at full contrast; fades on the row f856–f859 (contrast 1, 0.67, 0.48, 0.23, 0.06).
- Paper fold lighting: § 4.4. Row fold colours: § 4.12. No glow, no grain, no shadow other than the fold's grey back face.

## 3. Components (screen space)

| Figure | Geometry (M) |
|---|---|
| Diamond outline (f601–f606) | centre (640,360), outer tips 135.5, inner 117 (diamond metric), stroke 13 px perpendicular |
| Tunnel square | centre (640,360), apothem a(n) and angle θ(n) per frame (`mechanics.tunnel`), stroke 0.14 a |
| Filled square (f715–f721) | x 532–747, y 252–467 (216 px), `#0367b2` |
| Triangles | cells and inks in § 4.4; legs 216 |
| Fields (settled f801–f819) | blue: x ≤ 633.5 and x + y ≥ 622 (right angle at (634,723), below the frame); magenta: x ≥ 634.5 and x + y ≤ 1357 (right angle at (634,−1)) |
| Corner triangles | blue cells (216,−2), (0,214), (0,−4); magenta (1065,284), (844,508), (1062,508) |
| Row (f855) | base line y = 360; magenta apex-up triangles centred x = 30, 640, 1250, apex y 208; blue apex-down at x = 335, 945, apex y 512; bases 304 wide (half-diamonds of radius 152; outer ones cut by the frame) |

## 4. Scenes

### 4.0 Diamond to outline (f600 → f606)
**At f600 (M):** one solid magenta diamond centred (640,360), outer tips 141 px from the centre (x 499–781, y 219–501), soft edges (it is shrinking: 145 at f599, 135.5 from f601); in its centre a **plate-coloured diamond hole** opening, tip radius 54 (6 at f599), soft edge. Nothing else on screen.

| frame | f599 | f600 | f601 | f602 | f603 | f604 | f605–f606 |
|---|---|---|---|---|---|---|---|
| outer tip | 145 | 141 | 135.5 | 135.5 | 135.5 | 135.5 | 135.5 |
| hole tip | 6 | 54 | 110 | 128 | 104 | 118 | 117 |

(the hole overshoots — thin outline f602 — rebounds — thick f603 — settles f605). From f607 this outline is square D of the tunnel.

### 4.1 Tunnel (f607 → f720)
**Not a camera** (§ 0): concentric square outlines that each scale on a size-by-age curve, all under one common rotation angle and one ink.

**Squares (17).** D (the diamond, a = 92 at f607) grows from f607. New squares are born at the centre (first frame a ≈ 3–5 px, pale), at **f611, f614, f618, f621, f626** (phase A), **f631, f636, f641, f645, f650, f655** (phase B, every 5 frames, once 4), **f665, f673, f684, f690, f699** (phase C). From f621 to f655 every square follows the **ladder** (apothem by age 0, 1, 2 … frames):

3.0 · 7.6 · 14.0 · 22.4 · 33.2 · 46.4 · 62.3 · 81.2 · 103.0 · 127.9 · 156.0 · 187.6 · 222.1 · 259.5 · 299.4 · 340.8 · 383.5 · 426.0 · 467.6 · 507.4 · 544.6 · 579.2 · 610.9

(`capy ease`: ease-in, cubic-bezier(0.498, 0.091, 0.674, 0.665); increments rise to 43 px/frame at a ≈ 380 and fall to 31 near the edge). Phase-A squares grow faster early (Q1: 10.0, 34.0, 66.6, 104.6, 146.0 …; D: 92.4, 100.9, 115.1, 135.6, 162.0, 194.0, 230.8, 272.0, 316.2, 362.3, 407.7, 455.0, 497.4, 538.7, 576.8, 611.9 at f607–f622); phase-C squares are slower (Q12, Q13: 33 at age 5, 97 at age 10, 205 at age 15, 353 at age 20), Q14, Q15 in between, Q16 is the last square (§ 4.2). **The per-frame apothem of every square is in `blueprint-part3.json → mechanics.tunnel` (series "square …")**: use it. Squares are measured up to a ≈ 610–650; they keep growing off-screen (continue with decreasing increments, −3 px/frame per frame, I); the last ink leaves the frame at f720 (M). 3 to 5 squares are visible at once.

**Rotation θ (M, clockwise on screen, 45 = diamond):**

| f | ≤613 | 620 | 625 | 630 | 635 | 640 | 645 | 650 | 655 | 660 | 665 | 669–672 | 680 | 690 | 700 | 706 | 708 | 709 | 710 | ≥711 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| θ | 45.0 | 47.5 | 52.5 | 61.2 | 73.2 | 88.4 | 103.8 | 116.8 | 126.0 | 131.8 | 134.5 | 135.5 | 142.8 | 148.2 | 162.4 | 171.0 | 178.8 | 182.8 | 181.5 | 180 |

First turn 45 → 135 f613–f669, ease-in-out (cubic-bezier(0.489, 0.02, 0.489, 0.978)); a pause; second turn 135 → 180 f672–f711 with a 2.8° overshoot at f709. All squares share θ (spread ±0.5° in the first turn, ±3° in the second; every frame in `mechanics.tunnel`).

**Ink:** § 2.1 (t per frame), then shading by distance; newborn squares pale for 4 frames.

### 4.2 Last square and liquid fill (f699 → f721)
Q16, born f699: a = 4.3, 11.5, 21.8, 36.1, 53.3, 70.5, 85.0, 95.4, 102.1, 105.6, 106.9, 109.6, 112.3 (f711) — it stops while the others leave. Outline outer box (M): 526–753 (f709), 522–755, **520–759 × 240–479 (f711, 240 px, stroke 15)**, 526–753 × 246–473 (f712), 532–745 × 254–467 (f713), **532–747 × 252–467 (f715 →, 216 px)**.
**Liquid fill f712–f714**, from the top, front y (50 %) at x = 560, 580 … 720:

| f | 560 | 580 | 600 | 620 | 640 | 660 | 680 | 700 | 720 | front |
|---|---|---|---|---|---|---|---|---|---|---|
| 712 | 302 | 292 | 276 | 272 | ≤266 | ≤266 | ≤266 | ≤266 | 272 | soft ≈ 20 px |
| 713 | 386 | 378 | 362 | 352 | 346 | 340 | 336 | 336 | 334 | sharp, small bulge on the left wall |
| 714 | 410 | 414 | 412 | 410 | 404 | 398 | 392 | 386 | 378 | soft ≈ 20 px |

f715 full: solid blue square held to f721.

### 4.3 Cut (f722 → f740)
f722: a white hairline on the square's diagonal (bottom-left → top-right). The halves **slide along the cut**: the lower-right half (blue triangle, cell (532,252) at f722) goes down-left — (378,413) f724, (333,460) f725 — the upper-left half goes up-right — (696,91) f724, (742,47) f725 — and turns violet → magenta (f723–f725). Then both glide ≈ 45 px more, easing out: blue to (290,505) at f740 (B1), magenta to (792,2) at f738 (M1). Per-frame cells: `mechanics.split`.

### 4.4 Paper folds (f725 → f752)
Ten triangles appear by unfolding about their hypotenuse (the hinge); the face first shows its grey back on the **other** half of the cell, then flips onto its own half.

| id | ink | cell | k |
|---|---|---|---|
| B2 | blue | (517,71) | 725 |
| M2 | magenta | (792,220) | 725 |
| B3 | blue | (70,507) | 727 |
| M3 | magenta | (1008,218) | 727 |
| B4 | blue | (70,294) | 733 |
| M4 | magenta | (1009,444) | 734 |
| B5 | blue | (288,71) | 736 |
| M5 | magenta | (561,444) | 739 |
| B6 | blue | (290,292) | 743 |
| M6 | magenta | (790,442) | 744 |

(B1 and M1 come from the square, § 4.3: 6 blue + 6 magenta triangles in all.) Back half = upper-left half for blue, lower-right half for magenta.

| | k | k+1 | k+2 | k+3 | k+4 | k+5 | k+6 | k+7 | k+8 | k+9 |
|---|---|---|---|---|---|---|---|---|---|---|
| grey back face (share of the back half covered) | 0.01 | 0.08 | 0.38 | 0.61 | 0.65 | 0.61 | 0.56 | 0.48 | 0.28 | 0.01 |
| ink face height (fraction of 153 px, from the hinge) | 0 | 0 | 0 | 0 | 0 | 0.13 | 0.56 | 0.91 | 1 | 1 |

- k: hairlines on the hinge and along the two legs of the back half (O).
- k+1 → k+4: the grey back face is uncovered by a curved front moving from the far corner toward the hinge (O); its colour is the gradient of § 2.1 (darkest on the hinge, plate beyond 0.55 of the half height).
- k+5 → k+8: the ink face unfolds from the hinge onto its own half (easeInOutQuad, cubic-bezier(0.403, −0.056, 0.501, 1.035)), **darker near the hinge**: blue `#182b39` (k+5, a thin sliver), `#174261` → `#1b5888` along it (k+6), `#1c5588` → `#0e63a2` (k+7), flat at k+8. Same timing for magenta (colours not measured separately, I: same darkening).
- k+5 → k+9: the grey fades out (share above).
All ten agree within 0.03 (M).

### 4.5 Slides and stacks (f741 → f778)
Each move is a straight slide without rotation onto a neighbour of the same ink, ending in an exact overlap (stack); most start with a short move the other way (anticipation). Motion-blurred.

| triangle | from cell | to cell | frames | anticipation |
|---|---|---|---|---|
| B2 | (517,71) | (288,71), onto B5 | f741–f750 | +53 px right f741–f742, back to 520 f746, then left |
| B4 | (70,294) | (70,507), onto B3 | f746–f760 | −32 px up f746–f747 |
| M4 | (1009,444) | (1008,218), onto M3 | f749–f762 | +50 px down f749–f750 |
| M1 | (792,2) | (792,220), onto M2 | f752–f758 | none seen |
| B1 | (290,505) | (290,292), onto B6 | f755–f761 | none seen |
| M5 | (561,444) | up-right; I: onto M2 (792,220) | f757–f765 | (−33,+35) f757–f758, back f761 |
| M6 | (790,442) | (792,220), onto M2 | f760–f768 | +40 px down f760–f761 |
| B5+B2 | (288,71) | (290,292), onto B6 | f761–f773 | −61 px up f761–f762 |
| B3+B4 | (70,507) | (290,292), onto B6 | f763–f768 | none; straight up-right diagonal |
| M3+M4 | (1008,218) | (793,220), onto M2 | f763–f775 | +52 px right f763–f764 |

Curves (`capy ease`): B4 cubic-bezier(0.432, −0.478, 0.311, 1.023); M3+M4 (0.559, −0.902, 0.531, 1.209); B5+B2 (0.52, −0.985, 0.607, 1.087). Per-frame cells: `mechanics.slides`. Held f773–f778: **one blue triangle at (290,292), one magenta at (793,220)**.

### 4.6 Meet, split, hatch (f779 → f792)
Blue cell: (290,292) → (257,304) → (226,317) [backs away] → (240,311) → (288,286) → (358,252) → (406,232) → **(422,230) f785**. Magenta: (793,220) → (830,212) → (860,202) → (845,206) → (793,222) → (712,244) → (652,256) → **(638,250) f785**. At f785 they touch along the vertical line x = 638 (blue left, magenta right). Then blue drops — (420,278), (419,437), **(419,507) f788** (bottom edge) — and magenta rises — (638,210), (636,63), **(636,−1) f788** (top edge). **f789: hatching on**, full contrast at once. f789–f792 both shrink slightly about their outer right-angle corners (leg 215, 217, 205, 201): the wind-up of § 4.7.

### 4.7 Growth into fields (f793 → f801)
Blue scales about its right-angle corner (634,723), magenta about (634,−1) (I: their vertical legs stay on x ≈ 634). Leg L (both, M):

| f | 792 | 793 | 794 | 795 | 796 | 797 | 798 | 799 | 800 | 801 → |
|---|---|---|---|---|---|---|---|---|---|---|
| L | 201 | 239 | 375 | 577 | 703 | 735 | 715 | 691 | 713 | 735 |

(scale 3.40 for 216, with a 6 % recoil f798–f800). The stripes keep their screen size and direction while the shapes grow. Settled: blue x ≤ 633.5, x + y ≥ 622; magenta x ≥ 634.5, x + y ≤ 1357; the top-left and bottom-right corners show the plate.

### 4.8 Corner triangles and cover (f802 → f826)
Six hatched triangles fill the plate corners in a checker, leaving triangular holes of plate between them (upper-left: blue; lower-right: magenta). Each slides in from off-screen, overshoots its cell and comes back:

| ink | cell | enters from | frames | overshoot |
|---|---|---|---|---|
| blue | (216,−2) | above | f803–f808 | 62 px past (y 60 at f806) |
| magenta | (1065,284) | the right | f804–f808 | 56 px past (x 1009 at f806) |
| magenta | (844,508) | below | f806–f813 | 67 px past (y 441 at f808) |
| blue | (0,214) | the left | f807–f814 | 48 px past (x 48 at f809) |
| magenta | (1062,508) | lower right, diagonal | f809–f813 | 42 px past ((1020,465) at f811) |
| blue | (0,−4) | upper left, diagonal | f810–f814 | 50 px past ((50,41) at f812) |

Per-frame cells: `mechanics.corners`. Held f814–f819. Then the hypotenuse of each field backs off and sweeps out to the far corner, covering the holes (x + y = c): blue c = 622 (f819), 636, 660, 676, 570, 396, 198 (f825), off; magenta 1357, 1343, 1323, 1307, 1419, 1593, 1789. **f826–f835: blue x ≤ 634.5, magenta x ≥ 634.5, full screen**, stripes "/".

### 4.9–4.10 Quarter turn (f836 → f851)
f836 the boundary sits at x = 639.5; f837–f848 the split turns about (640,360) (±2 px), **counter-clockwise** on screen, stripes turning with it: turn = 0 (f836), 9.5, 45.7, 82.8, **92.9 (f840)**, 91.8, 88.3, 87.0, 87.8, 90.1, 91.0, 89.1, **90.0 (f848)** (spring: ζ 0.688, stiffness 557.8, damping 32.48). End: magenta above y = 359.5, blue below, stripes "\". Held f848–f851.

### 4.11 Collapse (f851 → f855)
The magenta band (top) and the blue band (bottom) shrink onto y = 360 (edges, blur included: 0/719 f851, 54/639 f852, 238/479 f853, 330/383 f854, gone f855), heavily motion-blurred vertically, uncovering the five hatched row triangles that are already in place behind them.

### 4.12 Row and fold-away (f855 → f892)
Row: § 3. The hatching fades f856–f859 (flat from f859). Each triangle folds about its base (base fixed, apex toward the base): apex height / 152 = **1.05, 1.08, 1.07, 1.05, 0.86, 0.24, 0** from its frame k — the opening's fold-out curve played backwards. Order, right to left: **magenta x=1250 k=f864, blue 945 f873, magenta 30 f879, blue 335 f883, magenta 640 f887** (gone f870, f879, f885, f889, f893). While folding the blue lightens (`#1a6299` → `#518cbb` at k+4 → `#6fa0c6` at k+5) and the magenta darkens (`#e01e78` → `#c41969` at k+3, `#be226a` at k+4); the edge magenta 1250 darkens from 2 frames before its k (`#9a1051` → `#880c46`).

### 4.13 Plate (f893 → f929)
Empty plate, unchanged to the last frame (M).

## 5. Embedded media
None.

## 6. Soundtrack
None (no audio track).

## 7. What matters most (in order)

1. The tunnel is shapes, not a camera: per-square sizes from the tables, one rotation θ(n), one ink t(n), stroke 0.14 a, pale newborns.
2. The paper fold: hairline, grey back face uncovered from the far corner, ink face unfolding across the hinge in 4 frames, grey fading; the ten start frames.
3. The slides: straight, with anticipation, stacking exactly, ending on two stacks.
4. The hatched fields: "/" stripes 19.3 px period fixed on screen, growth about the outer corners with its recoil, the overshooting corner pieces, the 90° turn with a 3° spring.
5. The row: the opening's row as half-diamonds on y = 360, folding away right to left on the reversed fold-out curve.
6. Motion blur 180° and the plate's shading on everything.

## Review before handover

- [x] Each dimension has a single value; the JSON prevails for per-frame tables.
- [x] Screen space everywhere; no camera on any frame (checked against `capy motion`'s false moves).
- [x] Entries: start point, direction, size, duration, curve — tunnel births, folds, corner pieces, growth; slides with anticipation; exits of the tunnel by off-screen growth.
- [x] No text.
- [x] What becomes of each element: every triangle is tracked to its stack; the stacks become the fields; the fields become the row; the row folds away.
- [x] `scenes`, `components`, `mechanics`, `timeline`, `priorities` in `blueprint-part3.json`.
- [x] Effects by measured colours and distances (fold back face, hatching, field shading).
- [x] Glow: none seen. Bare plate measured over time (f895–f929).
- [ ] Tableaux not surveyed with `regions`/`layers` (flat geometric figures described analytically instead).

## Known gaps (said rather than guessed)

- Tunnel: squares are measured only while their four sides are on screen (a ≤ 610–650); growth beyond is extrapolated (I). The ink t(n) is noisy (±0.05) and its "one ink per frame" is I. Newborn opacity is O (thin strokes, blur included). Births dated by one frame from the ladder for f631, f636, f641, f645, f650, f655.
- Last square f712–f713: whether the outline contracts while the liquid enters or the liquid pushes it is O; the meniscus shape at f713 is O.
- Cut f723: positions of the halves not tracked (blur); the colour change of the upper half measured on two frames only.
- Folds: the curved front of the grey back face (k+1 → k+3) is described, not measured; magenta face colours while unfolding not measured; whether the grey is the back of the paper or its shadow is I.
- Slides: frames hidden by blur or overlap are absent from the series (B2 f747–f749, M1, B1, M5's end, B3+B4 f768); M5's target cell is I; anticipations of M1 and B1 not seen.
- Growth f793–f801: the fixed corners (634,723) and (634,−1) are I (below/above the frame).
- Corner pieces: their paths are from template matching on 4–6 frames each; the frames before the first detection are off-screen or blurred.
- Collapse f852–f854: the shape of the band edges under the blur is O.
- Row: colour change while folding measured on three triangles; the hatching phase (offset of the stripes) is not given anywhere.
