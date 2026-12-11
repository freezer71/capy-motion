# Reproduction fidelity — pass-1

Indicative overall score: **96.2 / 100**

| Dimension | Score | Detail |
|---|---|---|
| format | 100.0 | 1280×720 at 29.97 fps, 8.81s  (original: 1280×720 at 29.97 fps, 8.81s) |
| structure | 100.0 | 0/0 boundaries found within ±3 frames |
| visual rhythm | 90.8 | correlation of the activity curves 0.91 (best lag +0 fr) · mean activity 1.7 vs 2.0 |
| camera | 95.4 | zoom: correlation 0.99 (total amount 0.67 vs 0.78) · translation: correlation 0.91 (700 px vs 652 px) |
| color | 96.3 | palette ΔE 0.9 · accent ΔE 0.7 (#0567ae vs #0968b0) · background #aaaeae vs #aeaeae · mean color per frame ΔE 0.3 |
| layout | 94.8 | masses 0.97 · shapes 0.93 · SSIM 0.91 · least faithful segments: S1 (0.97) |
| text | 100.0 | 0/0 texts found · mean overlap of their on-screen presence 1.00 |

Indicative score: it aggregates structural measurements, not perceived quality. Inset media replaced by stand-ins lower "layout" and SSIM without the reproduction being unfaithful. Always look at the side-by-side sheets.

Per segment (masses / shapes / SSIM):

- S1 f0000-f0263: 0.97 / 0.93 / 0.91

Exhaustive check (the whole duration, no sampling):

- frame by frame (264 frames): masses ≥ 0.8 on 254, ≥ 0.6 on 262; shapes ≥ 0.8 on 239, ≥ 0.6 on 254; masses < 0.5: none
- motion frame by frame (160 moving frames): same place at the same time, median correlation 0.80, ≥ 0.6 on 115; < 0.3: f40, f71, f72, f124, f125, f126, f127, f142, f143, f144, f149, f155
- motion second by second (activity correlation): 0.81 0.49 0.81 0.93 0.71 0.93 1.00 1.00
- share of colored pixels: 16.4% vs 16.9% on average, mean gap frame by frame 0.6 point(s); largest gaps: second 5 (10.1 vs 12.1%), second 4 (37.7 vs 38.4%), second 2 (18.4 vs 19.0%) · median background level: mean gap 1.4 level(s)
