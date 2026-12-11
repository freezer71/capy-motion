# Reproduction fidelity — full-pass-1

Indicative overall score: **94.8 / 100**

| Dimension | Score | Detail |
|---|---|---|
| format | 100.0 | 1280×720 at 29.97 fps, 31.03s  (original: 1280×720 at 29.97 fps, 31.03s) |
| structure | 100.0 | 4/4 boundaries found within ±3 frames, mean offset +0.0 fr |
| visual rhythm | 98.8 | correlation of the activity curves 0.99 (best lag +0 fr) · mean activity 6.4 vs 6.6 |
| camera | 89.8 | zoom: correlation 0.94 (total amount 19.08 vs 20.42) · translation: correlation 0.86 (1456 px vs 1315 px) |
| color | 97.2 | palette ΔE 0.4 · accent ΔE 0.5 (#d52575 vs #d62877) · background #aaaeae vs #aeaeae · mean color per frame ΔE 0.4 |
| layout | 89.8 | masses 0.97 · shapes 0.82 · SSIM 0.92 · least faithful segments: S1 (0.96), S3 (0.98), S2 (0.99) |

Indicative score: it aggregates structural measurements, not perceived quality. Inset media replaced by stand-ins lower "layout" and SSIM without the reproduction being unfaithful. Always look at the side-by-side sheets.

Per segment (masses / shapes / SSIM):

- S1 f0000-f0533: 0.96 / 0.93 / 0.90
- S2 f0534-f0846: 0.99 / 0.72 / 0.94
- S3 f0847-f0852: 0.98 / -0.02 / 0.75
- S4 f0853-f0929: 1.00 / 0.51 / 0.99

Exhaustive check (the whole duration, no sampling):

- frame by frame (930 frames): masses ≥ 0.8 on 893, ≥ 0.6 on 927; shapes ≥ 0.8 on 767, ≥ 0.6 on 800; masses < 0.5: f588
- motion frame by frame (596 moving frames): same place at the same time, median correlation 0.97, ≥ 0.6 on 532; < 0.3: f40, f71, f72, f124, f125, f126, f127, f142, f143, f144, f148, f149, f155, f400, f588
- motion second by second (activity correlation): 0.81 0.49 0.81 0.93 0.71 0.93 1.00 1.00 0.96 0.97 0.99 0.98 0.99 0.96 1.00 1.00 0.80 1.00 0.99 0.97 1.00 0.95 1.00 1.00 0.98 1.00 0.99 0.99 0.99 0.98 0.94
- share of colored pixels: 22.5% vs 22.7% on average, mean gap frame by frame 0.5 point(s); largest gaps: second 5 (10.1 vs 12.1%), second 20 (13.1 vs 14.3%), second 21 (26.0 vs 27.1%) · median background level: mean gap 1.7 level(s)
