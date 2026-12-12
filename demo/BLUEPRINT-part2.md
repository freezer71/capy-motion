# Reproduction blueprint — "Abstract Motion graphics", part 2 (f264 → f600, 11.2 s)

Read together with the opening's blueprint (`demo/BLUEPRINT.md`, `demo/blueprint.json`): this part keeps all its
conventions and does not repeat them. With `blueprint-part2.json` it is meant to be enough to remake f264 → f600
without the film. Levels: **M** measured (script or tool in `notes/study.md`), **O** observed on frames, **I**
interpreted; "≈" = read by eye. `blueprint-part2.json` prevails for every per-frame table quoted here.

## 0. Conventions (what changes, what does not)

- Unchanged from the opening: 1280 × 720, 29.97 fps, frame numbers of the whole film, pixels from the top left, **screen
  space everywhere (no camera: M, ink-free pixels differ from f330 by ≤ 0.43 levels on f264–f600)**, no cut, no sound,
  the fixed radial background, the two inks `#0668b1` / `#e21977`, the shading rule (multiply the whole frame by the
  background falloff), motion blur 180° with sub-frames.
- Angles: **0° points right, angles grow clockwise** (screen y down). "Sector" = a wedge bounded by two radii and two arcs.
- Diamond metric as in the opening: diamond of radius R = |dx| + |dy| ≤ R.
- New in this part: a third ink, **near-black lines `#1c1e20`** (network); **translucency** (pale rings, one dot, faint
  lines); and **a full-screen magenta field**, shaded by the same rule (centre `#e31977` → `#9a0e50` beyond d 550, M f545).
- Every `capy motion` "camera move" in this range (zooms f306–f333, f366–f370, f557–f595; rotations f370–f386, f430–f462)
  is an element moving; `capy shots`' "hard cut f533–f534" is the flood (one-frame explosion of the dots).

## 1. Idea and structure

A single small **tick** (a 36 × 12 bar) carries the action from figure to figure: it leaves each figure, flies in a
straight line, changes ink in flight and becomes the seed of the next radial figure. The figures alternate inks and
grow in scale until the screen is flooded magenta, then the field folds back into a diamond.

| # | Sequence | Frames | What happens |
|---|---|---|---|
| A | Target leaves | f264 → f272 | the opening's target closes, fills, bursts into a disc that collapses; the tick leaves at f267 |
| B | Tick ring | f272 → f300 | 24 magenta ticks explode from a point (f272–f281), hold, implode (exact reverse, f285–f294); the tick flies away |
| C | Concentric rings | f301 → f334 | blue rings emitted from the tick, stacked, contracted, faded; the tick leaves f321 |
| D | Pie and arc | f326 → f373 | magenta pie sweeps clockwise, splits into disc + ring, holds, is erased clockwise |
| E | Starburst | f363 → f385 | 15 blue wedge rays appear behind the erase, spring scale, slow clockwise rotation |
| F | Disc in dashed orbit | f382 → f413 | a blue disc grows, rays shrink to 15 dashes, the disc gains three white lines, dashes leave |
| G | Split disc and rays | f414 → f474 | the disc splits blue/magenta; 26 rays sweep past the screen edges, rotate, retract |
| H | Network | f472 → f531 | 32 dark lines shoot from the disc, 15 magenta dots pop at their tips |
| I | Flood | f531 → f537 | the dots pulse then inflate until the screen is magenta |
| J | Magenta tunnel | f537 → f596 | shaded magenta screen; dark diamond outlines shrink into the centre |
| K | Diamond | f588 → f600 | the field shrinks into a diamond on the light background (spring); its hole opens at f599 |

## 2. Visual system

### 2.1 Colours
| Role | Value (base, at the centre; then shaded) |
|---|---|
| Blue ink | `#0668b1` (M here: disc f400 `#0466ad`, rays d 226 `#1f6ca8`) |
| Magenta ink | `#e21977` (M: pie f350 `#e31977`, full screen centre `#e31977`) |
| Lines (network) | `#1c1e20` near-black neutral (M f528 darkest pixels `#021217`–`#1c1e20`) |
| Diamond outlines on the magenta field | field × 0.79 (M f561 stroke `#b01761` between `#e01b76`) |
| Pale rings (C) | blue at opacity ≈ 0.15–0.5 (blueness 17–64 against 125 for full ink, M) |
| Translucent dot (H, 56.3°) | magenta at α ≈ 0.65 (M) |
| Full magenta screen | magenta × background falloff (M f545): d 0 `#e31977` · 100 `#e01c79` · 200 `#d62678` · 300 `#c1286e` · 362 `#b42365` · 450 `#a41858` · ≥ 550 `#9a0e50` |

### 2.2 Typography
None.

### 2.3 Shapes and effects
Flat shapes, sharp edges; rays and dashes are **circular sectors** (constant angle, not constant width). Motion blur on
every move (tick flights, ray reveal, dash implosion, flood, diamond shrink). No glow, grain, shadow.

## 3. Components (screen space, f-frame of the measurement)

| Component | Geometry (M) |
|---|---|
| Tick | rectangle 36 × 12–13 when travelling (f296, f326–f329), oriented along its flight; 40 × 10 in the ring |
| Tick ring (B) | centre (968.6, 208.0); **24 ticks at 0°, 15°, …, 345°** (one on each axis), radial, r 97 → 137, width 10 (f283) |
| Ring set (C) | centre (298, 561); rings up to r 156 (table) |
| Pie (D) | centre (640, 363); held f345–f356: disc r 89, gap 89–109 (background), ring 109–124 (stroke 15) |
| Starburst (E) | centre (639, 359.5); **15 sectors 12° wide, pitch 24°**, r 110 → 312 (f380), ray k at f380 spans [5.8 + 24k, 17.7 + 24k]° |
| Dashes (F) | the same 15 sectors cut to r 294 → 312 (18 px thick, 63 px of arc at r 300) |
| Disc (F–H) | centre (640, 362); disc r 85 · white 85–89 · ring 89–98.5 · white 98.5–103 · ring 103–110.5 · white 110.5–115.5 · ring 115.5–125 (f412) |
| Ray fan (G) | centre (640, 362); **26 sectors 4.3° wide, pitch 13.846°**, from r 125 outward |
| Network (H) | 32 lines from the disc edge; 15 dots r 24.5 (table of angles, ends, darkness, positions in JSON) |
| Final diamond (K) | f600: centre (639.5, 359.5), R 141.5 (tips x 498–781, y 218–501), diamond hole R ≈ 55 soft-edged, opening |

## 4. Scenes

### A — Target leaves (f264 → f272), centre (309, 381)
Radii (M, mean of 4 directions):

| Frame | inner disc | outer ring | note |
|---|---|---|---|
| f264 | 15 → 53 (hole closing) | 90.5 → 129.5 | |
| f265 | 0 → 58 | 86.5 → 129.5 | hole closed |
| f266 | 0 → 46, soft | 86.5 → 129.5 | inner disc shrinking |
| f267 | dot r 6 | 94.5 → 128 | tick leaves the right edge |
| f268 | — | 46 → 124 (soft inner edge) | ring thickens inward |
| f269 | full disc r 131 | | 3 px light dot at the centre |
| f270 | r 126, heavy blur | | |
| f271 | r 45, blurred | | |
| f272 | gone | | |

### B — Tick ring (f267 → f300)
- **Flight in (f267–f272)**: the tick flies from the target's right edge to (968.6, 208) along a straight line
  (heading −14.7°), decelerating; colour blue → violet → magenta in flight (O). Extents (incl. blur): f268 x 437–599,
  f269 686–857 (y 240–287), f270 864–973, f271 936–1019 (sharp tick + trail), f272 at the centre.
- **Explosion f272 → f281**: each of the 24 ticks shoots radially from the centre to its slot in 1–2 frames (long
  blurred streaks), in a scattered order (arrival per angle in JSON `tick_ring`); arrivals per frame:
  f273 1 · f274 6 · f275 13 · f276 14 · f277 20 · f278 21 · f279 23 · f281 24. A tick stays at the centre while they fly
  (O, f272–f275).
- **Hold f281 → f284.**
- **Implosion f285 → f294 = the explosion played backwards: frame f(566 − n) = frame n** (M, ≤ 0.15 levels). Render
  f285–f294 as the reverse of f272–f281.
- **Flight out (f295–f301)**: from (968.6, 208) to (298, 561), heading 27.8° below the horizontal down-left,
  accelerating then landing; magenta → blue. Extents: f295 x 944–1023, f296 946–1001 (sharp, −28°), f297 896–977,
  f298 694–831, f299 440–611, f300 314–415, f301 sharp blue tick at (310, 557).

### C — Concentric rings (f301 → f334), centre (298, 561)
The tick sits at the centre f301–f305 and again f317–f322. Rings are emitted from the centre one after another and
expand, decelerating; small and fast they are pale (translucent blue), settled they are solid strokes (≈ 9–13 px);
from f314 the outermost fades and the stack contracts; from f322 three thin rings r ≈ 28, 38, 50 shrink and fade, gone
f334. **Draw from the table `mechanics.rings`** (per frame: r_in, r_out, opacity): e.g. f305 tick + pale 47–62 +
solid 126–141; f309 pale 80–94, solid 121–133 and 143–156; f316 pale 39–47, solid 73–81 and 92–111, pale 127–137;
f320 tick + 43–49, 60–67, 74–82, 88–97 (all solid). The I-level reading "one ring per emission" is not separated in
the table: rings are given as they appear on each frame.
Flight out (f321–f326) to (641.3, 355.3), up-right, blue → magenta: f324 x 338–601, f325 568–655; lands f326,
orientation −31°, held f326–f329.

### D — Pie and arc (f330 → f373), centre (640, 363)
- **Sweep f330 → f341**: a magenta sector, start edge fixed at −3°, end edge clockwise, angle covered 2, 15, 38, 75,
  127, 186, 242, 288, 321, 343, 355, 360 (f330 … f341); **easeInOutQuad, cubic-bezier(0.484, −0.011, 0.462, 0.938)**.
  Radius grows with it: 67, 86, 102, 115, 123.5, 128, 132, 133, 134, 138, 142 (f330 … f340).
- **Split f334 → f345**: a white gap (r ≈ 96–110) sweeps clockwise from 0° behind the edge, covering to 132° (f337),
  184, 232, 276, 308, 332, 348, 356, 360 (f345), separating a disc and an outer ring. Disc radius 97 (f341) → 82
  (f347) → 89 (f350); ring 115–135 (f341), a hairline at r ≈ 128 on f343 (O), then 108–121 (f345) → 109–124 (f350).
- **Hold f345/f350 → f356**: disc r 89, ring 109–124.
- **Erase f357 → f373**: the start edge sweeps clockwise from 0° (end stays at 356–358°, leaving a 1–3 px white slit at
  0°): 2, 10, 23, 41, 64, 93, 128, 165, 203, 237, 268, 294, 315, 330, 342, 351, 360 (f357 … f373), the ring 0–3° behind;
  **easeInOutQuad, cubic-bezier(0.454, 0.036, 0.466, 0.855)**.

### E — Starburst (f363 → f385), centre (639, 359.5)
- 15 sector rays (12° wide, pitch 24°) appear clockwise, ≈ 2 per frame, in the area the erase clears: ray centres
  9° & 33° f363 · 57 f364 · 81, 105 f365 · 129 f366 · 153, 177 f367 · 201, 225 f368 · 249, 273 f369 · 297, 345 f370 ·
  321 f371.
- While they appear the whole burst scales about its centre (r_in/r_out ≈ 0.35): outer radius 57, 96, 142, 193, 238,
  274, 300, 316, 325, 328, 340, 350 (peak f374), 340, 309, 297 (dip f377), 299, 305, 312 (f380, held to f384).
- **Rotation 0.235°/frame clockwise**, constant from f363 to f412 (rays then dashes).

### F — Disc in a dashed orbit (f382 → f413), disc centre (640, 362)
- Disc grows from the centre: r 4, 20, 51, 88, 116, 130, 135, 136, 140, 143 (f391), 135, 124, 116 (f394), 119, 123,
  126 (f397 → f405): spring.
- Rays → dashes: their inner radius jumps 110 (f384) → 144 → 259 → 294 (f387) → 288 → 281 → 288 → 294 (f391); the 15
  dashes (r 294–312) keep rotating 0.235°/frame.
- Disc lines f401 → f412: white lines open in the disc from the edge inward (r ≈ 90 at f401, ≈ 104 at f404) and a pale
  translucent ring (r ≈ 50) expands inside the disc f404–f406 (O); settled f412 at the radii of § 3 (per-frame runs in
  JSON `orbit`).
- Dashes leave: r 291–315 → 302–328 (f408) → 314–341 → 348–378 (f410), then implode blurred and pale: 318–362 (f411),
  209–265 (f412), gone f413.

### G — Split disc and ray fan (f414 → f474), centre (640, 362)
- **Wedge f415 → f422**: magenta sector with its apex at the centre, centred on 90° (down), half-angle 0.5, 4.75,
  12.5, 25, 41.5, 60, 76, 88 (rings magenta inside it).
- **Bow-tie f423 → f426**: a white gap along the horizontal, apex at the centre, ≈ 8° half-angle each side at f425
  (blue 191..348.5, magenta 7..173).
- **Overshoot f427 → f429**: magenta covers less than half (8..172.5, 13..167.5, 10..170.5): boundary "^" with apex at
  the centre. **f430–f431 settled**: horizontal split, blue above, magenta below (disc, white lines and rings alike).
- **Ray fan f429 → f471**: 26 sectors 4.3° wide, pitch 13.846°, from r 125; blue above y = 362, magenta below; a ray
  on the horizontal is cut (pale/empty, O). Revealed by two opposite sweeps counter-clockwise from 180° and from 360°
  (lower: 132..178 f429 → 4..180 f436; upper: 311..357 → 180..354). They shoot out (outer 218, 322, 426 f429–f431),
  pass beyond the screen edges f434–f445, retract 583, 507, 431, 364, 320 (f446–f450), spring 331, 350, 369, 381
  (f454), 369, 352, 334, settle 317 (f458–f465), swell 335, 357, 373 (f468) and retract 301, 197 (f470), gone f471.
  **Rotation 1.576°/frame clockwise**, constant f431–f470; phase per frame in JSON `ray_fan`.
- **Closing f466 → f474**: the magenta sector widens a little upward (−2..182 f466 → −21..201 f469), then closes onto
  90°: 11.5..169 (f471), 39.5..140.5, 70..110.5, gone f474: disc all blue.

### H — Network (f472 → f531)
- **32 lines**, near-radial from the disc edge (r ≈ 125), fixed angles (no rotation); each shoots out accelerating to
  its end in ≈ 5 frames (206°: r 135, 192, 262, 358, 486, 642 on f503–f508). Ends: screen edge, or a dot. Width ≈ 2–4
  px drawn (FWHM 2.5–8 with blur); darkness varies per line from near-black to faint grey — table `network.lines`
  gives each line's angle, first frame, end and darkness (local background luma − line luma at r 170 and r 300; 200+
  = near-black, < 60 = faint). First lines f472 (214.9°, 295.5°), last f522 (282.75°).
- **15 dots**, radius 24.5, at the positions of the JSON (e.g. (262.4, 102.2) f474, (790.4, 26.2) f474, (485.1, 127.3)
  f477 … (897.1, 463.5) f522). Each pops in place when its line arrives: radius/24.5 from its first visible frame
  ≈ 0.35, 0.9, 1.03, 1.08, 1.02, 1.0. The dot at 56.3° (811.6, 619.5) is translucent (α ≈ 0.65).
- Settled f522 → f525. **Pulse**: all dots together 25.2 (f526), 26.6, 23.5, 19.0, 17.4 (f530), 21.5 (f531).

### I — Flood (f531 → f537)
All dots inflate: radius 37–39 (f532), ≈ 70 (f533), ≈ 120 (f534), merged f535; the dots at 21.6°, 125.2°, 171.5°,
312.8°, 346.6° grow about twice as fast. Edges heavily blurred. The disc stays to f533, thins f534, shrinks to a 29 px
blue blob f535 with the line ends converging as a white star around it, f536 a short dark dash at the centre, **f537
full magenta screen** (coverage 0.956, 0.995, 1.000 on f535–f537, M).

### J — Magenta tunnel (f537 → f596)
- The full screen is magenta shaded by the background falloff (§ 2.1), static f537–f548.
- Soft dark diamond outlines (diamond metric, centre (640, 362), colour field × 0.79, soft band ≈ 50 px wide far out,
  ≈ 20 px at R 100, ≈ 10 px at R 20) come in from beyond the corners (corners darken from f539) and shrink to the
  centre, accelerating proportionally; a new one every 5–9 frames: waves start (R ≈ 570–630 on the horizontal axis) at
  f551, f559, f568, f575, f582, f587. Typical wave (wave 4): R 607, 507, 411, 327, 238, 176, 120, 80, 48, 24, 8
  (f575 … f585). All six in JSON `tunnel`.

### K — Diamond (f588 → f600)
- The magenta field becomes a diamond about (640, 358) that shrinks with motion-blurred edges: R 995 (f588), 771, 619,
  495, 380, 281, 200, 139, 107, 94 (f597, undershoot), 120, 144 (f599, overshoot), 141.5 (f600). The light background
  reappears around it. The last outline (wave 6) reaches the centre f596.
- f599: a diamond hole opens at the centre (R ≈ 7), f600 R ≈ 55 with a soft edge.

### State at f600 (hand-over to part 3)
On the unchanged light background: **one magenta diamond outline**, centre (639.5, 359.5), outer R 141.5 (tips at
x 498 and 781, y 218 and 501), inner diamond hole R ≈ 55 with a soft (motion-blurred) edge, **the hole growing fast**
(R ≈ 7 at f599, ≈ 110 at f601, 126 at f602; outer R 135.5 from f601). Colour `#e11c79` at 90 px from the centre
(shading), hole `#fefefe`. Nothing else on screen; no rotation.

## 5. Embedded media
None.

## 6. Soundtrack
None (no audio track).

## 7. What matters most (in order)
1. The travelling tick linking every figure: straight flights, ink cross-fade, orientation along the flight.
2. Radial counts and pitches: 24 ticks / 15°; 15 rays / 24° (12° sectors) and their 15 dashes; 26 rays / 13.846°
   (4.3° sectors); 32 lines; 15 dots.
3. Rotations: 0.235°/frame (starburst, dashes), 1.576°/frame (26-ray fan), both clockwise.
4. The tick ring as an exact palindrome; pie sweep and erase clockwise with easeInOutQuad.
5. The 3-line disc, its blue/magenta split and bow-tie, the fan beyond the screen edges.
6. Flood and shaded magenta screen, the inward tunnel of diamonds, the final diamond spring and opening hole.
7. Motion blur on every move.

## Review before handover
- [x] One value per dimension; the JSON prevails for per-frame tables.
- [x] Screen space everywhere, no camera (measured).
- [x] Entries: start point, direction, scale, duration given for the tick flights, ticks, pie, rays, disc, lines, dots,
  diamonds; curves fitted for the pie; others given as per-frame series.
- [x] No text.
- [x] What becomes of each element between two states: the tick chain; each figure's exit is stated.
- [x] `scenes`, `components`, `mechanics`, `timeline`, `priorities` in `blueprint-part2.json`.
- [x] Effects by measured colours (magenta field, outline factor, translucency).
- [x] Glow: none seen. Background over time: fixed (M).
- [ ] Tableaux not surveyed with `regions`/`layers`/`pieces` (parametric geometry measured instead).
- [ ] Tick flights described by extents, not `dots`.

## Known gaps (said rather than guessed)
- **Rings (C)**: given as per-frame ring lists (angular means, ±2 px, blur included); the identity of each ring across
  frames (which ring is which emission) and the exact opacity law are interpreted.
- **Tick flights**: extents only (blur included); speed curve not fitted; colour cross-fade observed, not measured per
  frame; the tick's rotation while it lands in B (f271) not measured.
- **Tick explosion in B**: arrival frames per slot measured; the flight path inside the ring (straight radial from
  the centre) is observed on 3 frames only.
- **Pie (D)**: f343 hairline ring and the white gap's exact start (f334–f336) are observed, not measured.
- **Disc lines (F, f401–f411)**: per-frame runs in one direction only; the pale ring inside the disc f404–f406 is observed.
- **Ray fan (G)**: how a ray crossing the horizontal is cut (clip at y = 362, fade?) is not measured; colour rule
  "blue above, magenta below" is measured on 16 rays at f456/f462/f466 only.
- **Network (H)**: line widths and darkness are blur-dependent (a thin dark line and a wider translucent one read the
  same); pairing of 7 lines with a dot is uncertain (angles differ by up to 4–5°: 121.4° and 128.8° both end near the
  dot at 125.2°; 336.65°, 345.2°, 324.6°, 358.5°, 141.25°, 181.2° end in mid-air at the measured r); line growth curve
  measured on 4 lines only.
- **Flood (I)**: dot radii measured on 5 dots until they merge; the blue blob and dark dash of f535–f536 are observed.
- **Tunnel (J)**: outline radii measured on the horizontal axis only (diamond shape observed on strips); stroke width
  is the blurred band, the drawn width is not separated from motion blur; waves before f551 (at the corners) not dated.
- **Diamond (K)**: R from axis and 45° extents; the hole's growth after f600 belongs to part 3.
- Shading at mid distances: same deviation as the opening (less saturated than a pure multiply).
