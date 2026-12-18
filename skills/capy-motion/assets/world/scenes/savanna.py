"""The sound of the example scene: wind, insects, and a hoof beat at the instant each foot really lands. Run by `capy world sound`."""
from soundkit import *
T = 6.0; k = Kit(T)
k.bed(lp(rng.standard_normal(k.N), 420) * 1.6 + bp(rng.standard_normal(k.N), 500, 1500) * .25, [[0, .08], [3, .14], [6, .08]])
tm = np.arange(k.N) / SR; k.bed(np.sin(2*np.pi*4300*tm) * np.clip(np.sin(2*np.pi*17*tm), 0, 1) ** 2, [[0, .006], [6, .006]])
# the same numbers as savanna.js: 620 units per second, a stride of 128 x 238 / 32 x 1.05 units; a foot lands at on[0] / 12 of the stride (gallop.js)
per = 128 * 238 / 32 * 1.05 / 620
for foot, on in enumerate((9.7, 7.8, 1.9, 10.9)):
    t = on / 12 * per
    while t < T - .2:
        k.put(skin(78 + foot * 7, .22, .5), t, .34, -.1 + foot * .07, .15); t += per
for i, m in enumerate([50, 57, 62, 64, 62, 57, 50, 57]): k.put(kal(m + 12, 1.6), .4 + i * .62, .12, (-1) ** i * .3, .5)
k.save("scenes/savanna.wav", .3, .6)
