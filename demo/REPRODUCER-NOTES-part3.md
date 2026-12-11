# Notes on the reproduction, part 3 (f600 → f929)

## How it is built

- `src/part3.js` draws f600.5 → f929. `src/blueprint3.js` is `blueprint-part3.json` wrapped in `window.BP3` (unchanged
  copy), so every per-frame table is read directly from the blueprint.
- `index.html` loads `blueprint3.js` and `part3.js` after `part2.js`. The part registers `{ from: 600.5, … }` in
  `AM.parts`, so the sub-frames of f600 (F ≤ 600.25) still come from part 2.
- `main.js`: one optional addition to `composite()`, `part.magentaAffine` (see (b)). Parts 1 and 2 do not pass it, so
  their frames go through the same arithmetic as before.
- Per-frame tables are interpolated with the shared monotone cubic, so the 16 sub-frames give continuous motion blur.
- `tools/fit_tunnel.py` (fit of the off-screen tunnel growth to the blueprint's exit pixel counts) and `tools/minmax.mjs`
  (ground / stripe colours on my frames) are my own check helpers. They read the blueprint and my frames only.

## (a) Guesses (information missing from the blueprint)

| Where in the blueprint | What I chose |
|---|---|
| § 4.0, joining part 2 | Outer tip 141.5 (f600, part 2's value) → 135.5 (f601). Hole 55 (f600, part 2) then the table. Centre (639.5, 359.5) at f600 → (640, 360) at f601. From f605 the outline is drawn as square D with a = 89.3: tips 117.4 / 135.1, which are the measured 117 / 135.5. |
| § 4.1, births before the first measured value (Q6–Q11 are measured from age 1 or 2) | Ages before the first measure take the ladder (3.0, 7.6 …). Every square has a = 0 one frame before its birth. |
| § 4.1, growth beyond the measures ("−3 px/frame per frame, I") | The increment falls by 3 px each frame, with a **floor of 4 px/frame**. Without a floor some squares would stop growing and stay in the corners once the angle goes back toward 45°. My exit strip widths on y = 360 give 141k, 95k, 52k, 16k, 10k, 4k px for f711–f716 (estimated as 2 × 720 × width), against 134k, 93k, 51k, 26k, 13k, 6.6k in the table. |
| § 4.1, θ where the squares disagree (half spread ≥ 2°, f670–f705) | A 3-frame mean of the series there, so the noise does not show as jitter. Elsewhere the series as given. |
| § 4.1, ink | The smoothed t table (`tables[3]`), not the noisy per-frame hex, mixed linearly in RGB and then shaded like the rest. |
| § 4.1, paleness at age 0 | Opacity 0.5 at age 0, then the table (0.55, 0.7, 0.75, 0.8, 1). I applied the "apparent" opacities as real opacities even though they include anti-aliasing. |
| § 4.2, Q16 f712–f714 (its a series, 105.7 / 111.4 / 99.5, disagrees with the boxes) | I followed the outer boxes (half-side 119.5, 113.5, 106.5, 106, then the solid 108 at f715) with a 15 px stroke. |
| § 4.2, liquid front | Linear between the measured columns and between frames, from y 245 (f711, empty) to y 480 (f715, full). The front is hard; its softness comes only from motion blur. No meniscus drawn. |
| § 4.3, cut | White hairline 1.5 px from f721.5 to f722.6. Halves follow `mechanics.split` (f723 interpolated). Upper-half colour: blue → `#5e5ba3` → `#a35996` → magenta, linear in RGB between f722 and f725. |
| § 4.4, the paper fold | Modelled as a sheet hinged on the diagonal. At k, black hairlines at 30 % (the colour is not given) on the hinge and the two legs of the back half. k → k+4: the projected tip of the rising sheet goes from the far corner (1.0) to 0.55 of the half height (1, 0.95, 0.85, 0.7, 0.55). Its grey is black at 24 % × (share / 0.65) on the hinge, fading linearly to 0 at the projected tip. That matches the k+4 gradient (`#b4b1b0` on the hinge, plate at 0.55). From k+5 the grey keeps the extent 0.55 and fades with the share. The front is straight, not curved (the curve is not measured). |
| § 4.4, ink face darkening | Black over the ink face, from the hinge to the tip: 0.67/0.67 (k+5), 0.45/0.23 (k+6), 0.23/0.08 (k+7), 0 (k+8). These values come from the blue colours. I used the same values for magenta (not measured). |
| § 4.5, B1 and M1 (only cell occupancy given) | Displacement = 216 · (1 − √occupancy) (a right triangle sliding along a leg). B1: f755–f760 values, (290, 292) at f761. M1: f752–f758 values, (792, 220) at f759. |
| § 4.5, M5 end | From (572, 436) at f761 to M2's cell (792, 220) at f765, as the blueprint interprets it. |
| § 4.5, M6 series after f768 (its last points duplicate the M3+M4 stack) | Ignored. M6 ends on (792, 220) at f769. |
| § 4.5, B2 blurred frames f747–f749, B3+B4 end | Monotone interpolation from (520, 70) at f746 to (288, 71) at f750. B3+B4 reaches (290, 292) at f768. |
| § 4.5, the two final stacks (M2 at 792, the M3+M4 stack at 793) | All magenta triangles are hidden at f776 except M2. M2 moves 792 → 793 over f775–f776, then follows the meet series. Same for blue: only B6 continues. |
| § 4.6 / 4.7, the corners the fields grow from | Blue corner (635, 723) at f788 → (634, 723) at f793. Magenta corner (636, −1) → (634, −1). The geometry switches from the meet track to the field model at F = 788. Hatching is on from F 788.5. Its ground colour (`#0565ad` / `#de1872`) replaces the flat ink at that instant. |
| § 3 / 4.7, magenta field settles at x+y = 1357 (L 724) while L = 735 | The magenta leg is L − 11 · (L − 216)/(735 − 216): equal to the blue leg at the start, 11 px shorter when settled. |
| § 4.8, corner pieces before their first tracked frame | One or two off-screen keys added before each series, consistent with the "start" frames of the table: blue (216, −2) from y −230 (f802); blue (0, 214) from x −230 (f805), −110 (f806); blue (0, −4) from (−216, −220) (f808), (−80, −85) (f809); magenta (1065, 284) from x 1300 (f802), 1180 (f803); magenta (844, 508) from y 730 (f804), 625 (f805); magenta (1062, 508) from (1290, 730) (f807), (1170, 625) (f808). The pieces are removed at f826, when the fields cover them. |
| § 4.8, the vertical boundary | Blue x < 634, magenta x ≥ 634 (no plate gap) from f801 to f835. The boundary moves to 639.5 at f836 and 640 at f837, then turns about (640, 360). |
| § 2.3, hatching phase | A light stripe centre passes through (640, 360). The stripes are drawn hard, 4.6 px wide. |
| § 4.10 / 4.12, stripe direction on the row | "\": the bands' pattern after the turn, so the row and the bands match when the bands uncover it. |
| § 4.11, collapse | The band edges are the series (blur included), with −4 / 724 at f851. I did not take the blur out of the measured edges. |
| § 4.12, colour while folding | Blue: white over the face at 0 (k), 0.1 (k+3), 0.27 (k+4), 0.4 (k+5). Magenta: black at 0 (k−1), 0.06 (k+1), 0.125 (k+3), 0.15 (k+4). These come from the three measured triangles. The edge magenta at x 1250 starts darkening at k−3. The same values are used for all the triangles of each ink. |

## (b) Simplifications

- **Magenta shading:** the hatched fields' ground and stripe colours by distance (§ 2.1, M f830) cannot both be
  matched by one per-channel factor: the stripe's green came out 37 levels too high with part 2's table. So part 3
  passes `magentaAffine`: per channel, c' = a(d)·c + b(d), fitted on the measured ground/stripe pairs. Every magenta
  of part 3 (diamond, tunnel, triangles, fields, row) is shaded this way. Blue keeps the opening's path (it already
  matched the f830 blue table within 2–5 levels).
- The composite measures distance from the plate centre (640, 365), not from this part's (640, 360).
- The tunnel's per-square angle spread (±0.5–3°) is not reproduced: one θ for all.
- Liquid fronts, fold fronts and hatching stripes are hard-edged; all softness comes from the 16 sub-frames.
- The row's lightening and darkening are flat overlays over the whole triangle, not gradients.

## (c) What I checked and what I did not

Checked on my own frames (sub-frame averaged where it matters, `tools/probe.mjs`, `tools/minmax.mjs`):
- **f600/f601 continuity:** f600 comes from part 2 (unchanged). My f601 outline on y = 360: 504–775 (outer tip 136,
  blueprint 135.5). f605 inner edge at 523/756 (hole 117 ✓). f607 square D outer 499–780 (tip 141, a 92.4 × 1.07 ×
  √2 = 139.8; 1.5 px of blur).
- **Tunnel exit (f709–f720):** edge strips on y = 360 shrink 98, 66, 36, 11, 7, 3 px (f711–f716) and are gone at f717.
  This fits the pixel-count table (see (a)). Q16 box at f711: 520–759 ✓. Solid square f715–f720: 532–747 ✓.
- **Liquid fill f713:** blue at y 360 from x 533 to 628, consistent with fronts 386 (x 560) and 346 (x 640).
- **Field shading f830** (ground / stripe by distance), blue: `#0565ad/#4190cb` (d 26), `#1167a7/#498fc4` (200),
  `#185f95/#4884b2` (300), `#0f5386/#3a729d` (400), `#07497d/#326994` (500), `#034677/#2d638c` (670). Magenta:
  `#de1872/#ef519e` (15), `#cc2671/#e05697` (214), `#b72667/#cd528c` (314), `#a51a59/#b7447c` (414), `#97104e/#a9366e`
  (514), `#950f4d/#a6356c` (699). All of these are within 1–6 levels of the § 2.1 table.
- Row magenta at the centre, f860: `#e01975` (blueprint `#e01b78`).
- Contact sheets of single-sub-frame stills at the brief's frame list, plus f601–f725 and every second frame
  f725–f795: order and direction of every sequence (hollowing, tunnel with ink drift and two turns, last square
  stopping, liquid, cut and slide, ten folds in the right order, slides with anticipation, two stacks, back-off and
  meet at x 638, drop to the edges, hatching, growth with recoil, corner pieces with overshoot, cover, quarter turn,
  collapse, row fold-away right to left, empty plate f893–f929).

Not checked:
- Grey back face and hinge colours against the § 2.1 / § 4.4 values on rendered pixels (only by eye).
- The tunnel ink per frame against the per-frame hex series (I used the smoothed t table).
- The 3–5 squares visible at once, frame by frame (seen on the contact sheets only).
- Any comparison with the original (clean room).

## Final file

`out/reproduction.mp4` (16 sub-frames, 180° shutter), checked with ffprobe:
- h264, yuv420p, 1280 × 720, r_frame_rate 2997/100;
- **930 frames counted** (f0 → f929), duration 31.03 s;
- video stream only, no audio;
- no page errors during the render.

Frames f600, f601, f720, f790, f840 and f929, pulled from the file, show the expected states with motion blur.
