"""Animate the README banner: the capybara sleeps, its snot bubble pops, the name jumps, it opens one eye and goes back to sleep.

    skills/capy-motion/scripts/.venv/bin/python3 brand/animate.py            → brand/banner.gif (needs ffmpeg)
    … brand/animate.py --sheet out.png                                       → a sheet of frames, to check

Every frame is a pure function of its time, and the last one leads back to the first. The drawing itself is only warped, never redrawn;
the eye, the bubble and the "Z" are added in cells of the size of the picture's pixels.
"""
from __future__ import annotations

import math
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from build import CREAM, EARTH, FONT, GLYPHS, HERE, LETTER_GAP, MEADOW, cut_out, source

FRAMES, DELAY = 100, 8  # hundredths of a second: 8 s, 12.5 images/s
POP = 5.6
W, H, CELL = 1280, 400, 3  # CELL: a pixel of the drawing, in pixels of the banner
OX, OY = 112, -64          # the 1024 px picture, halved, in the banner

Z = {5: ["XXXXX", "...X.", "..X..", ".X...", "XXXXX"],
     7: ["XXXXXXX", "XXXXXXX", "....XX.", "..XXX..", ".XX....", "XXXXXXX", "XXXXXXX"],
     9: ["XXXXXXXXX", "XXXXXXXXX", "......XXX", ".....XXX.", "...XXX...", ".XXX.....", "XXX......", "XXXXXXXXX", "XXXXXXXXX"]}


def ease(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def key(t: float, keys) -> float:
    for (a, x), (b, y) in zip(keys, keys[1:]):
        if t <= b:
            return x + (y - x) * ease((t - a) / (b - a))
    return keys[-1][1]


def flick(t: float, at: float, size: float = 1.0) -> float:
    """A quick twitch: out, back, a little past."""
    u = t - at
    return size * math.sin(u * 22) * math.exp(-u * 7) if 0 < u < 0.9 else 0.0


breath = lambda t: key(t, [(0, 0), (1.5, 1), (1.9, 1), (3.6, 0), (3.9, 0), (4.8, 1.1), (POP, 0.35), (POP + 0.16, 1.0), (6.6, 0.8), (8, 0)])
bubble = lambda t: 0 if t < 2 or t >= POP else key(t, [(2, 0), (3.6, 17), (3.9, 17), (4.7, 10), (POP, 37)])
lid = lambda t: key(t, [(POP + 0.1, 0), (POP + 0.3, 1), (6.9, 1), (7.0, 0.45), (7.2, 0.45), (7.4, 0)])  # 0 shut, 1 open


class Capybara:
    def __init__(self):
        a = np.asarray(cut_out(source())).copy()
        a[190:320, 185:355, 3] = 0  # the "Z" leave the drawing: they move on their own
        self.a = a
        self.y, self.x = np.mgrid[0:1024, 0:1024].astype(np.float32)
        x0, y0 = Image.fromarray(np.asarray(cut_out(source()))).getbbox()[:2]
        self.at = (x0, y0)  # positions below are read on the cropped drawing
        self.ears = [self._ear(188, 222, 200, 285), self._ear(492, 240, 478, 300)]
        x, y = self.x - x0, self.y - y0
        s = lambda v: np.clip(v, 0, 1) ** 2 * (3 - 2 * np.clip(v, 0, 1))
        rise = np.clip((600 - y) / 520, 0, 1)
        back = s((x - 330) / 330)
        self.up = rise * (5 + 15 * back)       # how far a full breath lifts each point
        self.out = back * rise * s((x - 700) / 290) * 7
        self.head = (1 - back) * np.clip((640 - y) / 300, 0, 1)

    def _ear(self, cx, cy, bx, by):
        x, y = self.x - self.at[0], self.y - self.at[1]
        d = np.hypot((x - cx) / 62, (y - cy) / 72)
        return np.clip((1.45 - d) / 0.45, 0, 1) * np.clip((by - y) / 45, 0, 1), bx, by

    def draw(self, t: float) -> tuple[Image.Image, float]:
        b, nod = breath(t), 9 * flick(t, POP)
        dy = -self.up * b - self.head * nod
        dx = self.out * b
        start = key(t, [(POP, 0), (POP + 0.12, 1), (6.9, 1), (7.5, 0)])
        for k, (w, bx, by) in enumerate(self.ears):
            turn = (-1 if k == 0 else 1) * -9 * start + (16 * flick(t, 1.0) + 16 * flick(t, 1.35) if k else 15 * flick(t, 3.1)) + 12 * flick(t, POP)
            r = math.radians(turn) * w
            x, y = self.x - self.at[0] - bx, self.y - self.at[1] - by
            dx = dx + x * np.cos(r) - y * np.sin(r) - x
            dy = dy + x * np.sin(r) + y * np.cos(r) - y
        yy = np.clip(np.rint(self.y - dy), 0, 1023).astype(int)
        xx = np.clip(np.rint(self.x - dx), 0, 1023).astype(int)
        im = Image.fromarray(self.a[yy, xx], "RGBA").reduce(2)
        return im, -(5 * b * 0.45 + nod * 0.9) / 2  # and how far the face has moved, in the banner


def blocks(d: ImageDraw.ImageDraw, rows, x: float, y: float, colors, cell: int = CELL) -> None:
    for j, row in enumerate(rows):
        for i, c in enumerate(row):
            if c in colors:
                d.rectangle((x + i * cell, y + j * cell, x + (i + 1) * cell - 1, y + (j + 1) * cell - 1), fill=colors[c])


def eye(d, t: float, x: float, y: float) -> None:
    o = lid(t)
    if o < 0.2:
        return
    look = 1 if POP + 0.45 < t < 6.8 else 0
    rows = ["..KKKKKKK..", ".KEEEEEEEK.", "KEEEEEEEEEK", "KEEEEEEEEEK", ".KEEEEEEEK.", "..KKKKKKK.."] if o > 0.7 else ["KKKKKKKKKKK", "KEEEEEEEEEK", ".KEEEEEEEK.", "..KKKKKKK.."]
    top = y + (6 - len(rows)) * CELL
    blocks(d, rows, x, top, {"K": (0x14, 0x08, 0x06), "E": (0x3A, 0x1A, 0x0E)})
    blocks(d, ["WW", "WW"], x + (4 + 3 * look) * CELL, top + CELL, {"W": (0xFF, 0xF8, 0xDC)})


def snot(im: Image.Image, t: float, x: float, y: float) -> None:
    """The bubble hangs from the nostril by its edge."""
    r = bubble(t)
    d = ImageDraw.Draw(im)
    if r >= 4:
        cx, cy, n = x - r * 0.8, y + r * 0.45, int(r // CELL) + 1
        px = im.load()
        for j in range(-n, n + 1):
            for i in range(-n, n + 1):
                q = math.hypot(i, j) * CELL
                if q > r:
                    continue
                X, Y = int(cx // CELL + i) * CELL, int(cy // CELL + j) * CELL
                edge = q > r - CELL * 1.2
                light = r > 12 and math.hypot(i * CELL + r * 0.38, j * CELL + r * 0.4) < r * 0.2
                base = px[min(W - 1, max(0, X + 1)), min(H - 1, max(0, Y + 1))]
                tint, k = ((0xFF, 0xFF, 0xFF), 1) if light else ((0xE4, 0xF6, 0xFA), 0.95) if edge else ((0xB4, 0xE0, 0xEE), 0.62)
                d.rectangle((X, Y, X + CELL - 1, Y + CELL - 1), fill=tuple(round(a + (b - a) * k) for a, b in zip(base, tint)))
    u = (t - POP) / 0.34
    if 0 <= u < 1:  # drops thrown outward
        for k in range(9):
            a, q = k * 2 * math.pi / 9 + 0.3, 34 + 34 * (1 - (1 - u) ** 2)
            X, Y = x - 30 + math.cos(a) * q, y + 16 + math.sin(a) * q + 14 * u * u
            s = CELL * (2 if u < 0.5 else 1)
            X, Y = int(X // CELL) * CELL, int(Y // CELL) * CELL
            d.rectangle((X, Y, X + s - 1, Y + s - 1), fill=(0xE4, 0xF6, 0xFA))


def zzz(d, t: float) -> None:
    """Three "Z" on one path: each takes the place of the next every 8/3 s, so the loop has no seam. The pop scatters them for a moment."""
    for k in range(3):
        u = ((t / 8 * 3 + k) % 3) / 3
        x, y = 286 - 112 * u + 5 * math.sin(u * 4 * math.pi), 84 - 106 * u
        size = 5 if u < 0.3 else 7 if u < 0.62 else 9
        rows = Z[size]
        if u < 0.06:  # it comes row by row, and leaves over the top edge
            rows = rows[len(rows) - round(len(rows) * u / 0.06):]
        blocks(d, rows, round((x - size * CELL / 2) / CELL) * CELL, round((y - size * CELL / 2) / CELL) * CELL, {"X": CREAM})


def hop(t: float, at: float, high: float) -> float:
    """A jump, then a small bounce."""
    u = t - at
    if 0 <= u < 0.44:
        return high * 4 * (u / 0.44) * (1 - u / 0.44)
    u -= 0.44
    return high * 0.25 * 4 * (u / 0.24) * (1 - u / 0.24) if 0 <= u < 0.24 else 0.0


def name(im: Image.Image, t: float) -> None:
    d, n = ImageDraw.Draw(im), 0
    awake = key(t, [(POP - 0.1, 0), (POP, 1), (7.2, 1), (8, 0)])
    for line, (word, y) in enumerate((("CAPY", 82), ("MOTION", 82 + 96))):
        x = 668
        for k, letter in enumerate(word):
            g = GLYPHS[letter]
            doze = 4 * math.sin(2 * math.pi * (t / 4 - (k + line) * 0.11)) * (1 - awake)
            up = doze + hop(t, POP + 0.06 + 0.07 * k + 0.05 * line, 30 - 6 * line)
            blocks(d, g, x, y - 2 * round(up / 2), {"X": EARTH}, 8)
            x += (len(g[0]) + LETTER_GAP) * 8
            n += 1
    font, x = ImageFont.truetype(str(FONT), 24), 670.0
    for k, c in enumerate("a motion framework for coding agents"):
        d.text((x, 82 + 176 + 26 - round(hop(t, POP + 0.25 + 0.016 * k, 9))), c, font=font, fill=EARTH)
        x += font.getlength(c)


def frame(capy: Capybara, t: float) -> Image.Image:
    im = Image.new("RGB", (W, H), MEADOW)
    body, face = capy.draw(t)
    im.paste(body, (OX, OY), body)
    at = lambda x, y: (OX + (capy.at[0] + x) / 2, OY + (capy.at[1] + y) / 2 + face)
    d = ImageDraw.Draw(im)
    eye(d, t, *at(389, 341))
    snot(im, t, *at(158, 458))
    zzz(d, t)
    name(im, t)
    return im


def main() -> None:
    capy = Capybara()
    if "--sheet" in sys.argv:
        times = [0, 1.1, 1.6, 2.8, 3.6, 4.6, 5.2, 5.52, 5.6, 5.68, 5.84, 6.0, 6.24, 6.72, 7.12, 7.92]
        sheet = Image.new("RGB", (4 * 640, 4 * 200))
        for k, t in enumerate(times):
            sheet.paste(frame(capy, t).resize((640, 200), Image.BOX), (k % 4 * 640, k // 4 * 200))
        sheet.save(sys.argv[sys.argv.index("--sheet") + 1])
        return
    out = HERE / "banner.gif"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", f"{100 / DELAY}", "-i", "-", "-filter_complex",
                          # the palette is taken from the picture plus the bubble enlarged: too small, its blues would be left out
                          "split=3[a][b][c];[c]crop=90:90:128:232,scale=1280:-1:flags=neighbor,crop=1280:400,trim=start_frame=62:end_frame=70,setpts=PTS-STARTPTS[blue];"
                          "[a]select='not(mod(n,10))',setpts=N/12.5/TB[few];[few][blue]concat=n=2:v=1,palettegen=max_colors=128:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle", "-loop", "0", str(out)], stdin=subprocess.PIPE)
    for k in range(FRAMES):
        p.stdin.write(frame(capy, k * DELAY / 100).tobytes())
    p.stdin.close()
    if p.wait():
        sys.exit("banner.gif: ffmpeg failed")
    print(f"banner.gif  {out.stat().st_size / 1024:.0f} KB, {FRAMES} frames")


if __name__ == "__main__":
    main()
