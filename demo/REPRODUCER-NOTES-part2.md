# Notes on the reproduction, part 2 (f264 → f600)

## How it is built

- `src/part2.js` holds all the drawing for f264 → f600. `src/blueprint2.js` is `blueprint-part2.json` wrapped in
  `window.BP2` (an unchanged copy), so the page reads every per-frame table directly.
- Changes to the existing files are kept small:
  - `index.html` loads `blueprint2.js` and `part2.js`.
  - `main.js` exposes `window.AM`: the flat-layer `ctx`, the inks, `mono`, `lin`, `clamp`, `prog`, the easing curves,
    the diamond helpers and a `parts` list.
  - `renderAt` dispatches on the frame number. The part with the largest `from` ≤ F draws the flat layer, then the
    shared composite runs (plate plus shading). With no part registered, or F < 263.5, the old code runs unchanged.
    Frame f263's sub-frames (F ≤ 263.25) still come from part 1.
- **For part 3:** push `{ from: 600.5, draw(F) { … } }` into `AM.parts` from `src/part3.js`, and load it after
  `part2.js`. Part 2 defines the state up to F ≈ 601: its tables carry the f601 values (outer R 135.5, hole 110), so
  the sub-frames of f600 are right. Optionally add `magentaByDistance` (see below) to keep the same magenta shading.
- **Magenta shading:** the blueprint gives the full magenta screen as measured by distance (§ 2.1). The opening's
  composite (blue-derived factor plus lift) was up to 10 levels off that table (d 300: `#c81e68` against `#c1286e`).
  So `composite()` takes an optional table, `part.magentaByDistance`. Magenta-hued pixels are then shaded per channel
  by colour(d) / colour(0) from that table. The weight is (R − B)/40 + 0.5, clamped to 0…1: magenta and darkened
  magenta get 1, blue, grey and white get 0. Part 1 passes nothing, so its frames are untouched.
- Per-frame tables are interpolated with a monotone cubic, or linearly where the curve has corners. The 16 sub-frames
  then give continuous motion blur. The tick flights use Hermite keys (position and velocity per frame). Each velocity
  is read from the blurred width the blueprint gives: width ≈ tick length + v/2.

## (a) Guesses (information missing from the blueprint)

| Where in the blueprint | What I chose |
|---|---|
| § 4 A, between f263 and f264 | Linear-in-time (monotone) interpolation from the f263 target (28.5 / 52.5 / 92.5 / 128.5) to the f264 row. |
| § 4 A, f269 "3 px light dot at the centre" | A hole of r 1.5 in the disc, for F within 0.5 of f269. |
| § 4 B, flight in (extents only, curve not fitted) | Straight line from the target centre at heading −14.7°. Centre x per frame 440 (f267), 518, 771, 918, 977 (f271), with velocities 254, 272, 148, 96 px/frame from the blurred widths. The f271 extent 936–1019 runs past the ring centre: I read it as a small overshoot (stops at x 997 at f271.5) and a return to (968.6, 208) at f272. |
| § 4 B, the tick at the centre during the explosion (O f272–f275) | Magenta, oriented −14.7° like its flight, visible while the palindrome time G = min(F, 566 − F) < 275.6. |
| § 4 B, each tick's flight inside the ring (observed on 3 frames) | A straight radial flight from the centre. Launch at A − 1.25, ≥ 100 % of its slot at A − 0.1 (A = arrival in the JSON), easeOutCubic. Not drawn before launch. The implosion is the same function of G = min(F, 566 − F), so the palindrome is exact, motion blur included. |
| § 4 B, arrivals per frame (text: f274 6, f275 13, f276 14, f277 20, f278 21) | I followed the JSON table, which counts 5, 12, 13, 19, 20 for those frames: one fewer than the text each time. |
| § 4 B, flight out (f295 extent 944–1023 lies to the right of the centre) | A small anticipation: the tick moves up-right to x ≈ 992 around f295.5, then shoots down-left. Its orientation turns from −14.7° to −27.8° over f294.3–f295.8. Velocities −98, −210, −278, −138 px/frame at f297–f300. |
| § 4 B/C, "f301 sharp blue tick at (310, 557)" against "tick at the centre f301–f305" | At x 308 on the flight line at f301, at (298, 561) from f302, held there to f305 (orientation −27.8°). |
| § 4 C, the tick between f305 and f317 | Hidden from f305.5 to f316.6: it "becomes" the rings. Back at the centre f317–f320, oriented −30.9° (the heading of flight 3), with its length growing 22, 24, 30, 36 px (from the table's half-extents 11, 12, 15, 23). |
| § 4 C, ring identity across frames unknown | The ring table is drawn as it stands, one state per frame (`Math.round(F)`). Each ring is a blue annulus with opacity = the table's opacity. The table already includes blur, so the rings get no extra blur and no interpolation between frames. |
| § 4 C, flight to the pie (f323 ~330–447, f324 338–601, f325 568–655: not consistent with one smooth motion) | Centre x 306 (f322), 382, 482, 611, 641.3 (f326), with velocities 30, 170, 300, 112, 0. The f324 streak comes out narrower than measured. |
| § 4 C/D, colour cross-fades (observed, not measured) | Linear RGB interpolation over the flight: f267.5–271.5 blue→magenta, f296.3–300.5 magenta→blue, f322–325.5 blue→magenta. |
| § 4 D, the white gap's start (f334–f336 observed) | Gap end angle 0 (f334), 25 (f335), 70 (f336), then the table (132 at f337). The gap starts at 0° (the text). The pie itself starts at −3°, so a 3° solid slice remains until the hold. |
| § 4 D, disc and ring radii before f341 | Disc r 96 and ring inner radius 110 (the text's "gap r ≈ 96–110") from f336. Then the measured table from f341. The ring's outer radius is the pie radius up to f341, then the table. |
| § 4 D, the 1–3 px white slit at 0° | Only during the erase. The remaining arcs end at 357.5°. During the hold f345–f356 the disc and ring are full circles. |
| § 4 D, pie curves | I followed the per-frame tables (sweep, radii, erase), not the fitted cubic-beziers: the tables prevail. |
| § 4 E, how a ray "appears" | Each ray is revealed by a clockwise angular wipe from its start edge, over [k − 0.8, k + 0.2] (k = its first frame in the JSON). The rays are drawn under the pie: ray 345° (first frame f370) shows only outside the pie at first. |
| § 4 E, rotation before f369 | The centre angle is 9 + 24k + 0.235·(F − 369) from f363 on. It gives 11.58 + 24k at f380 (the blueprint has 11.7) and a start edge of 6.29° at f383 (table 6.5) and 10.29° at f400 (table 10.5). |
| § 4 F, dashes f391–f406 | Radii interpolated from 294–313 (f391) to 291–315 (f406), then the dash table. "Pale": opacity 1 (f410), 0.6 (f411), 0.25 (f412), 0 at f412.7. |
| § 4 F, how the disc lines open (runs in one direction only) | Three white (empty) rings. Each is born at the disc edge r 126, 0.7 frame before its first measured run (f400.3, f403.3, f407.3), then follows the direction-0 runs linearly. At f412 each reaches the construction values (85–89, 98.5–103, 110.5–115.5; outer 125). The pale ring inside (O): white at α 0.35, 5 px wide, r 40 → 60 over f403.6–f406.5. |
| § 4 G, blue range where the JSON leaves it empty (f415–f419, f466–f473) | Blue = the complement of the magenta sector. f431–f466: magenta −2…182°, blue 182.5…357.5° (the f431 values, held). Angles are linear between frames. |
| § 4 G, fan outer radius beyond the screen (clipped there f434–f444) | I used the "outer max" column (the median is screen-clipped). For f434–f444, where it is clipped: 780, 950, 1000, 950, 760, i.e. beyond the corners. From f445 the table (659, 583, …). |
| § 4 G, the cut ray on the horizontal (how it is cut is not measured) | Magenta is clipped to 1.5°…178.5° and blue to 181.5°…358.5°: nothing within ±1.5° of the horizontal. A ray across the horizontal shows as two thin slivers. |
| § 4 G, the reveal before f429 and after f436 | Nothing revealed at f428.2. Linear through the JSON ranges, complete at f437. The rays grow from r 125 at f428.4. |
| § 4 H, line growth (measured on 4 lines; one series given) | The 206° series applied to every line relative to its first frame k: tip r 125 (k − 1.3), 135 (k − 1), 192 (k), 262, 358, 486, 642 (k + 4), then beyond the screen. Each line runs from the disc edge (r 125, at its own angle) to its end: the dot centre for "dot at …", r N for "r N", far beyond the screen for "screen edge". |
| § 4 H, line width and darkness (blur-dependent) | 3 px `#1c1e20`. Opacity = darkness/215 at r 170 and darkness/190 at r 300 (the darkest a full line can be against the plate there), with a linear gradient along the line, constant beyond. So the lines with darkness ≈ 0 at r 300 (128.8°, 324.6°, 336.65°, 358.5°) fade out before r 300. |
| § 4 H, dot pop | The JSON curve 0.35, 0.9, 1.03, 1.08, 1.02, 1.0 from the dot's first frame, 0 at k − 1. The 56.3° dot is at α 0.65 until the flood, then opaque. |
| § 4 I, flood radii after f534 (dots "merged", only coverage measured) | Normal dots 212 (f535), 285 (f536), 800 (f537). The 5 fast dots 52, 105, 190 (f532–f534), then 235 and 285, capped so that the 21.6° dot (276 px from the centre) has not covered the centre at f535, where the blob is still visible. Coverage measured on my frames: 0.947 (f535), 0.998 (f536), 1.000 (f537), against 0.956, 0.995, 1.000. |
| § 4 I, disc collapse (observed) | Scale 1 (f533) → 0.72 (f534, "thins") → solid blob r 14.5 (f535, 29 px) → 0 at f535.6. The lines start from the shrinking disc edge, so they converge on it inside the white star. f536: a 22 × 5 px dash, `#1c1e20`, at the centre, drawn over the dots. The full field is drawn from F 536.6. |
| § 4 J, outline width (drawn width not separated from blur) | A band 8 + 0.06·R px wide (diamond metric) of black at 21 % (field × 0.79). The rest of the softness comes from motion blur. Peak measured on my f561: `#b51662`, against `#b01761`. |
| § 4 J, waves before their first measured frame | Wave 1: the corners darken from f539 but the field is otherwise static to f548, so I keyed it to stay in the corners: R 1100 (f538), 1030, 960, 880 (f548), 800, 712, then the table from f551. Waves 2–6: back-extrapolated by ×1/0.88 per frame until R > 1150, beyond the corners. Each wave goes to R 0 one frame after its last measured value. |
| § 4 K, field before f588 and its centre | Diamond R 1600 (f586) and 1290 (f587), then the table (995 at f588, off the corners). The centre moves linearly from (640, 358) at f588 to (639.5, 359.5) at f600. The outlines keep their own centre (640, 362) and are clipped to the field diamond. |
| § 4 K, the hole | R 0 (f598), 7 (f599), 55 (f600), 110 (f601): transparent, so the plate (`#fefefe` at the centre) shows. Its soft edge at f600 comes from motion blur (≈ 50 px/frame). |
| § 2.1, magenta shading | The full-screen table is applied per channel to every magenta in part 2 (pie, ticks, dots, fan, field, diamond), not only to the full screen. |

## (b) Simplifications

- Rings (C): drawn per frame as measured (step function); the blur already in the table stands in for motion blur.
- Tunnel outlines: hard-edged bands; all softness from the sub-frames.
- Colour cross-fades of the tick: plain linear RGB (gives the observed violet mid-flight).
- The f343 "hairline at r ≈ 128" is only what the table gives (ring 128–129 at f343); no separate drawing.
- Network line darkness is modelled with opacity only (one width for all), since the blueprint says width and
  darkness cannot be separated.
- `tools/probe.mjs` (my own check helper) is the only extra file. It reads my rendered frames, never the original.

## (c) What I checked and what I did not

Checked on my own frames (`tools/probe.mjs` averages 16 sub-frames like `render.mjs`, threshold 4 levels):
- Full magenta field f545 at d 0/100/200/300/362/450/550+: `#e21977 #df1c79 #d52678 #c0286e #b32365 #a31858
  #990e50`. Table: `#e31977 #e01c79 #d62678 #c1286e #b42365 #a41858 #9a0e50` (≤ 1 level off).
- Tick flight extents (blur included):
  - Flight 1: f268 454–595, f269 690–840, f270 870–960, f271 943–1010. Blueprint: 437–599, 686–857, 864–973,
    936–1019.
  - Flight 2: f295 955–1009, f296 948–1002, f297 889–971, f298 693–829, f299 452–605, f300 320–411. Blueprint:
    944–1023, 946–1001, 896–977, 694–831, 440–611, 314–415.
  - Flight 3: f325 tick ≈ 587–648 (568–655). My blurred streaks are 10–20 px shorter than measured.
- f412 disc along y = 362 from the centre: ink 0–84, 89–98, 103–111, 115–125, pale dashes 217–263. Blueprint:
  85, 89–98.5, 103–110.5, 115.5–125, dashes 209–265.
- f600 diamond: tips x 497–781, y 218–500 (blueprint 498–781, 218–501). Hole ≈ R 46 at a 30-level threshold, soft.
  Colour at 90 px `#df1c79` (blueprint `#e11c79`), hole `#fefefe`.
- f283 tick ring: magenta at the 0° slot (r 117), background between slots.
- Flood coverage: see (a).
- Contact sheets at about 120 frames across f264–f600: order, direction and timing of every sequence (target
  collapse, flight in, explosion and palindrome, rings, flights, pie sweep and split and erase, starburst reveal and
  spring, dashes, disc lines, wedge, bow-tie, "^" overshoot, fan reveal, fan beyond the screen, retraction, wedge
  closing, network and dots, pulse, flood with blob and star, tunnel, diamond spring, hole).
- Part 1 is untouched by construction: for F < 263.5 no part is selected and `composite()` runs the same arithmetic.

Not checked:
- Ray angles to the tenth of a degree on rendered pixels (they are exact by construction from the counts and phases).
- Network line darkness against the table's values (only visually).
- Shading of blue in this part beyond the opening's table (the blue path is the opening's).
- Any comparison with the original (clean room).

## Final file

`out/reproduction.mp4` (16 sub-frames, 180° shutter), checked with ffprobe:
- h264, yuv420p, 1280 × 720, r_frame_rate 2997/100;
- **601 frames counted** (f0 → f600), duration 20.053 s;
- no audio stream;
- no page errors during the render.

Frames f263, f269, f299, f324, f411, f440, f535, f575 and f600, pulled from the file, show the expected states with
motion blur.
