# Notes on the reproduction

Deliverables: `src/index.html` (+ `src/main.js`, `src/runtime.js`, `src/blueprint.js` = `blueprint.json` wrapped in `window.BP`, generated so the page reads the tables directly), `out/reproduction.mp4`.
How it works: shapes are drawn flat on a transparent canvas. A pixel pass then composites them over the plate and applies the shading rule pixel by pixel. All tables (fold curve, fold order, pop curve, designs D2/D3/D5/D6/D7/D9, T2 exit, fill, bar, target radii, plate luma, blue shading) are read from `blueprint.json`. Each per-frame table is interpolated with a monotone cubic, so the 180° sub-frames give continuous motion blur.

## (a) Guesses (information missing from the blueprint)

| Where in the blueprint | What I chose |
|---|---|
| §2.1 shading, "measured blues less saturated at d 200–360" | I did not use a pure multiply. The shape factor k(d) is the blue channel ratio from `effects.shading.blue_by_distance`, plus an additive lift on R and G taken from the same table, weighted by (1 − c/255) relative to the blue's own channel. The blue then matches the table exactly. Magenta gets the same k and a G lift of ≤ 8 at mid distance, which was **not measured** for magenta. |
| §2.1 plate tint "mid-tones 2–3 levels warmer" | R +1, B −2, ramped in from d 80–160 and out from d 440–520. |
| §2.3 fold lighting (two folds read, contradictory: the magenta hinge is darker, the blue hinge lighter) | A white overlay on the unfolding triangle: 30 % at the hinge to 50 % at the apex, scaled 1 / 0.66 / 0.33 / 0 at k / k+1 / k+2 / k+3. I did not reproduce the dark magenta hinge. |
| §4 seq. 1, fold curve before k | h = 0 at k−1, then the measured table (monotone interpolation). |
| §3.1 D6 / D7 / D8 stripe phase | D6: a gap on the tile centre (stripes at (n+½)·10.9, which gives 20 stripes). D7: a stripe through the centre. D8: white 3 px gaps at (n+½)·13.8. D9 phase as measured (cy − 4 + 18.75 n). |
| §3.1 D8 "light gaps", "white line ≈ 140" | Gaps are white `#ffffff` 3 px. The line is the ring 141→139. |
| §3.1 D2 "ink 100→91 · white 90→86" (1 px hole) | White from 90.5 to 86, so no gap. |
| §3.2 pop windows ("pop fA–fB" are not all 5 frames: T6 f56–58, T8 f76–82) | Pop from fA−1 (scale 0) to max(fB, fA+4) (scale 1), with the measured curve resampled over the window: T6 55→60, T7 72→77, T8 75→82, T11 89→94, T12 91→96, T13 98→103, T15 101→106. |
| §3.2 / §4 decoration growth (only start and end frames known) | D2 (T1, T11): the inner structure (light band and inward) scales from the centre, 0→1, easeOutQuad. D3 (T3, T13): line i starts at A+2i and reaches its radius at B−4+2i (outermost line first). D4 / D5 holes and inner diamonds: easeOutQuad over the stated windows. T8 rings: hole f79.5–81.5, inner f81.5–83.5, inner hole f83.5–85. |
| §4 T2 hatch growth, "outline flashes f42–f43" | Ring 150→147.5, drawn for F in (41.5, 43.5). |
| §4 T4 stripe wipe "from the right edge, top first" | Straight front with slope x = thr + 0.5·(y − cy), sweeping right → left from f54.5 to f59. |
| §4 seq. 2 wipe-in of T9, T10, T14 (direction ≈, only T14 "from its top tip") | All three are revealed from the top tip downward by a horizontal front over their windows (T9 85→88, T10 87→90, T14 99→102). |
| §3.2 T6 / T8 centre offsets ("≈ 3–6 px off") | T6 at (485, 525.5) and T8 at (1256, 678), as given by the x values. |
| §4 cell jumps (curve not measured) | Straight line, easeInOutCubic. Jumping tiles are drawn above the others. T4 opacity: 1 → 0.5 at f80.5, held to f83.5, back to 1 at f85. |
| §4 seq. 4 exit curves (13 of 14 not measured) | s = S·u^2.4, where 2.4 is the exponent fitted on the measured T2 series. S is the distance after which the diamond is fully outside the frame (separating-axis test). The tile is out at the end frame of its window. |
| §4 T2 fade (opacity not measured) | Opacity 1 (f155) → 0.3 (f165) → 0.12 (f175). The position follows the measured series (s = 606 − index), extrapolated after f172 to 490 / 560 / 640 at f173–175. |
| §3.2 T9 "up, pale" | Opacity 1 → 0.5 over f137–141. |
| §4 seq. 5, every size from f158 to f170 (≈) | Interior frame radius 105→120→132→140→147→150 and core 0→15→38→55→95→150 (f157–162). Rotation 0→10→25→39→45° (f162–166). Square half-side 106→150 and hole 0→4→22.5→55→105→144 (f162–167). Big outline opacity 1→0.3→0 (f167–169). Small square half-side 5→42.5→70→77.5→77 (f167–171), hole 4→27.5→65 (f169–171). |
| §4 seq. 5, rotation direction | Clockwise (unknown in the blueprint). |
| §4 seq. 5, centre moves from (640,373) to (641,380) | The rotating big shape stays at (640, 373). The new small square is born at (641, 380), the settled position. |
| §4 seq. 6 fill front | Piecewise linear between the three measured columns, extrapolated to the inner edges (x 576–706, y 315–445). Before f180 the interior is empty (front at 315). No extra softening: the softness comes only from the motion blur. |
| §4 seq. 6 bar off-screen | Right end hidden (x 1330) between f194 and f213, at 1281 at f214. The left end follows the table (0 from f210). Top and bottom go from 303/457 (square) at f187 to the bar table. Missing f223 interpolated. |
| §4 seq. 7 dart (only extents with blur and centres given) | Stadium shape. Width 90→56→24→15→18→26 and height 13→13→14→16→20→26 (f238–243), centre x 978→936→776→532→360→313. At f243 it becomes the r 13 disc, whose centre moves to (309, 381) at f244. |

## (b) Simplifications

- Shading is applied by the pixel pass to everything, including the white and light bands inside tiles. That is consistent with "multiply the whole frame".
- The fill front has no explicit 10 px softness (motion blur only) and no separate wave modelling beyond the three measured columns.
- There is no noise or grain (the blueprint says none).

## (c) What I checked and what I did not

Checked on my frames:
- Plate luma along y = 365 at d 0…600: 254, 253, 249, 246, 240, 231, 221, 211, 200, 192, 186, 179, 173 against the table (≤ 1 level off). Flat `#adadad` beyond d 520.
- Blue on the bar at f198, at d 0 / 210 / 300 / 345 / 360 / 450: `#0668b1 #176aa9 #19639b #195f93 #155c90 #0a4e83`, identical to the table. Far edge `#04487a` (table `#01457a`). Far magenta at f52: `#9c1152` (table `#9b0e51`). Light band `#e3e3e3`.
- Fold order and curve on stills f0–f38. Lattice build f56–f113 (every 3 frames). Settled lattice at full size, f118. Exit order and directions f124–f181. Morph f156–f175. Fill, bar and dash f180–f239. Dart and target f236–f255.
- With motion blur (16 sub-frames), visible extents along y = 380:
  - Dart: f236 920–1037, f237 930–1029, f238 932–1023, f239 890–981, f240 720–827, f241 482–585, f242 332–393, f243 288–337. Blueprint: 921–1036, 931–1027, 933–1023, 896–976, 729–823, 474–590, 328–392, 296–330.
  - Bar ends f187–f223 follow the table. Blurred ends extend a few px further, as expected for "any darkened pixel" extents.
- Final file (ffprobe): h264, 1280 × 720, yuv420p, r_frame_rate 2997/100, **264 frames** counted, duration 8.8088 s, no audio stream.

Not checked:
- Stripe counts and periods to the pixel, apart from visual inspection.
- The exact half-widths of the pops against the M values (11, 53, 111, 144, 152 for T7). They follow by construction from the table.
- The shading of magenta at mid distance (no reference values).
- Any side-by-side comparison with the original (clean room).

Helpers used for the checks: `tools/px.mjs` (pixel colours) and `tools/extent.mjs` (extent along a row). The contact sheets are in `out/sheet_*.png`.
