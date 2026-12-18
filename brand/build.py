"""Rebuild every Capy Motion brand file from the capybara picture.

    skills/capy-motion/scripts/.venv/bin/python3 brand/build.py

Input: `brand/source/capybara.jpeg` (or `capybara.png` when present: a lossless picture takes precedence).
Outputs: `brand/logo/`, `brand/banner.png`, `brand/banner-dark.png`, `brand/social-preview.png`, `brand/overview.png`.
Secondary text is set in DM Mono, taken from `~/.cache/vre/fonts` (`capy fonts-fetch` downloads it there).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

HERE = Path(__file__).resolve().parent
LOGO = HERE / "logo"
FONT = Path.home() / ".cache/vre/fonts/dmmono/DMMono-Medium.ttf"

# Colors. The first four are measured on the picture; "night" is added for dark backgrounds.
MEADOW = (0xA4, 0xC5, 0x76)   # the background of the picture
CREAM = (0xFA, 0xEE, 0xA8)    # the "Zzz"
OCHRE = (0xDD, 0x9D, 0x50)    # the fur in the light
EARTH = (0x2F, 0x10, 0x0B)    # the darkest shadow of the fur
NIGHT = (0x1C, 0x15, 0x12)

# Lettering: capitals drawn on a grid 10 cells high, with a 2-cell stroke, like the big "Z" of the picture.
GLYPHS = {
    "C": [".XXXXXXX", "XXXXXXXX", "XX......", "XX......", "XX......", "XX......", "XX......", "XX......", "XXXXXXXX", ".XXXXXXX"],
    "A": [".XXXXXX.", "XXXXXXXX", "XX....XX", "XX....XX", "XXXXXXXX", "XXXXXXXX", "XX....XX", "XX....XX", "XX....XX", "XX....XX"],
    "P": ["XXXXXXX.", "XXXXXXXX", "XX....XX", "XX....XX", "XXXXXXXX", "XXXXXXX.", "XX......", "XX......", "XX......", "XX......"],
    "Y": ["XX....XX", "XX....XX", "XX....XX", "XXX..XXX", ".XXXXXX.", "..XXXX..", "...XX...", "...XX...", "...XX...", "...XX..."],
    "M": ["XX......XX", "XXX....XXX", "XXXX..XXXX", "XXXXXXXXXX", "XX.XXXX.XX", "XX..XX..XX", "XX......XX", "XX......XX", "XX......XX", "XX......XX"],
    "O": [".XXXXXX.", "XXXXXXXX", "XX....XX", "XX....XX", "XX....XX", "XX....XX", "XX....XX", "XX....XX", "XXXXXXXX", ".XXXXXX."],
    "T": ["XXXXXXXX", "XXXXXXXX", "...XX...", "...XX...", "...XX...", "...XX...", "...XX...", "...XX...", "...XX...", "...XX..."],
    "I": ["XXXXXX", "XXXXXX", "..XX..", "..XX..", "..XX..", "..XX..", "..XX..", "..XX..", "XXXXXX", "XXXXXX"],
    "N": ["XX....XX", "XXX...XX", "XXXX..XX", "XXXXX.XX", "XX.XXXXX", "XX..XXXX", "XX...XXX", "XX....XX", "XX....XX", "XX....XX"],
}
HIGH, LETTER_GAP, WORD_GAP, LINE_GAP = 10, 2, 6, 2


def source() -> Image.Image:
    for name in ("capybara.png", "capybara.jpeg", "capybara.jpg"):
        if (HERE / "source" / name).exists():
            return Image.open(HERE / "source" / name).convert("RGB")
    sys.exit("brand: the source picture is missing from brand/source/ (capybara.png or capybara.jpeg)")


def cut_out(im: Image.Image, threshold: float = 22.0) -> Image.Image:
    """Remove the background connected to the edge of the picture, and only that: a tint close to the background inside the drawing stays."""
    a = np.asarray(im).astype(np.float32)
    gap = np.sqrt(((a - np.array(MEADOW, np.float32)) ** 2).sum(axis=2))
    zones, _ = ndi.label(gap < threshold)
    on_edge = set(zones[0]) | set(zones[-1]) | set(zones[:, 0]) | set(zones[:, -1])
    on_edge.discard(0)
    background = np.isin(zones, list(on_edge))
    return Image.fromarray(np.dstack([a.astype(np.uint8), (~background * 255).astype(np.uint8)]), "RGBA")


def zzz_in(character: Image.Image, color: tuple[int, int, int]) -> Image.Image:
    """The same capybara with its "Zzz" in another color: in cream they vanish on a light background."""
    a = np.asarray(character).copy()
    x0, y0, x1, y1 = 185, 190, 355, 320  # the box of the three letters in the source picture
    solid = a[y0:y1, x0:x1, 3] > 0
    a[y0:y1, x0:x1, :3][solid] = color
    return Image.fromarray(a, "RGBA")


def cells(text: str) -> np.ndarray:
    """One line of text as filled or empty cells."""
    blocks = []
    for k, letter in enumerate(text):
        if letter == " ":
            blocks.append(np.zeros((HIGH, WORD_GAP), bool))
            continue
        if blocks and text[k - 1] != " ":
            blocks.append(np.zeros((HIGH, LETTER_GAP), bool))
        blocks.append(np.array([[c == "X" for c in row] for row in GLYPHS[letter]]))
    return np.concatenate(blocks, axis=1)


def grid(lines: list[str]) -> np.ndarray:
    """Several lines, left-aligned."""
    rows = [cells(t) for t in lines]
    wide = max(r.shape[1] for r in rows)
    high = len(rows) * HIGH + (len(rows) - 1) * LINE_GAP
    g = np.zeros((high, wide), bool)
    for k, r in enumerate(rows):
        y = k * (HIGH + LINE_GAP)
        g[y:y + HIGH, :r.shape[1]] = r
    return g


def wordmark(lines: list[str], cell: int, color: tuple[int, int, int]) -> Image.Image:
    g = grid(lines)
    a = np.zeros((*g.shape, 4), np.uint8)
    a[g] = (*color, 255)
    return Image.fromarray(a, "RGBA").resize((g.shape[1] * cell, g.shape[0] * cell), Image.NEAREST)


def wordmark_svg(lines: list[str], color: tuple[int, int, int]) -> str:
    """The same wordmark as a path: one rectangle per run of filled cells."""
    g = grid(lines)
    strokes = []
    for y, row in enumerate(g):
        x = 0
        while x < len(row):
            if row[x]:
                x0 = x
                while x < len(row) and row[x]:
                    x += 1
                strokes.append(f"M{x0} {y}h{x - x0}v1h-{x - x0}z")
            else:
                x += 1
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {g.shape[1]} {g.shape[0]}" shape-rendering="crispEdges">'
            f'<title>Capy Motion</title><path fill="#{color[0]:02x}{color[1]:02x}{color[2]:02x}" d="{"".join(strokes)}"/></svg>\n')


def place(canvas: Image.Image, layer: Image.Image, xy: tuple[int, int]) -> None:
    canvas.paste(layer, xy, layer)


def write(canvas: Image.Image, xy: tuple[int, int], sentence: str, size: int, color, anchor: str = "la") -> None:
    if not FONT.exists():
        sys.exit(f"brand: the font {FONT} is missing (run `capy fonts-fetch`)")
    ImageDraw.Draw(canvas).text(xy, sentence, font=ImageFont.truetype(str(FONT), size), fill=color, anchor=anchor)


def banner(character: Image.Image, background, ink) -> Image.Image:
    """1280 × 400: the capybara on the left, the name on two lines on the right."""
    b = Image.new("RGB", (1280, 400), background)
    place(b, character.crop((0, 128, 1024, 928)).reduce(2), (112, 0))
    name = wordmark(["CAPY", "MOTION"], 8, ink)
    place(b, name, (668, 82))
    write(b, (670, 82 + name.height + 26), "a motion framework for coding agents", 24, ink)
    return b


def social_preview(character: Image.Image) -> Image.Image:
    """1280 × 640: the capybara on top, the name on one line, the motto."""
    b = Image.new("RGB", (1280, 640), MEADOW)
    place(b, character.crop((0, 170, 1024, 930)).reduce(2), (384, 28))
    name = wordmark(["CAPY MOTION"], 8, EARTH)
    place(b, name, ((1280 - name.width) // 2, 438))
    write(b, (640, 438 + name.height + 30), "You don't watch a video. You measure it.", 26, EARTH, "ma")
    return b


def overview() -> Image.Image:
    """Everything on one page, to judge at a glance."""
    W, M = 1600, 40
    p = Image.new("RGB", (W, 2010), (0xF4, 0xF1, 0xE8))
    gray = (0x55, 0x4E, 0x45)
    y = M
    write(p, (M, y), "Capy Motion — first brand pieces", 30, EARTH)
    y += 70
    # icons
    write(p, (M, y), "Icon: the whole capybara from 64 px up, the head alone below", 20, gray)
    y += 40
    x = M
    for n in (256, 128, 64):
        icon = Image.open(LOGO / f"icon-{n}.png")
        p.paste(icon, (x, y + 256 - n))
        write(p, (x, y + 266), f"{n}", 16, gray)
        x += n + 30
    for n in (64, 32, 16):
        icon = Image.open(LOGO / f"icon-head-{n}.png")
        p.paste(icon, (x, y + 256 - n))
        write(p, (x, y + 266), f"head {n}", 16, gray)
        x += max(n, 70) + 30
    # the head enlarged, to see what 32 and 16 px turn into
    for n in (32, 16):
        icon = Image.open(LOGO / f"icon-head-{n}.png").resize((192, 192), Image.NEAREST)
        p.paste(icon, (x, y + 64))
        write(p, (x, y + 266), f"head {n}, enlarged", 16, gray)
        x += 222
    y += 320
    # colors
    write(p, (M, y), "Colors", 20, gray)
    y += 40
    x = M
    for name, c in (("meadow", MEADOW), ("cream", CREAM), ("ochre", OCHRE), ("earth", EARTH), ("night", NIGHT)):
        ImageDraw.Draw(p).rectangle((x, y, x + 200, y + 110), fill=c, outline=(0xD8, 0xD2, 0xC2))
        write(p, (x, y + 120), f"{name}  #{c[0]:02x}{c[1]:02x}{c[2]:02x}", 18, gray)
        x += 230
    y += 190
    # lettering
    write(p, (M, y), 'Lettering: capitals drawn cell by cell, after the "Zzz" of the picture', 20, gray)
    y += 40
    for background, ink, x in ((MEADOW, EARTH, M), (NIGHT, CREAM, M + 770)):
        ImageDraw.Draw(p).rectangle((x, y, x + 750, y + 150), fill=background)
        place(p, wordmark(["CAPY MOTION"], 6, ink), (x + 69, y + 45))
    y += 190
    # banners
    write(p, (M, y), "README banner (1280 × 400), on meadow and on night", 20, gray)
    y += 40
    for k, name in enumerate(("banner.png", "banner-dark.png")):
        p.paste(Image.open(HERE / name).resize((750, 234), Image.LANCZOS), (M + k * 770, y))
    y += 274
    write(p, (M, y), "Social preview (1280 × 640) · the cut-out capybara on other backgrounds", 20, gray)
    y += 40
    p.paste(Image.open(HERE / "social-preview.png").resize((750, 375), Image.LANCZOS), (M, y))
    for k, (background, name) in enumerate((((0xF4, 0xEC, 0xD6), "capybara-on-light.png"), (NIGHT, "capybara.png"))):
        small = Image.open(LOGO / name).reduce(3)
        x = M + 770 + k * 375
        ImageDraw.Draw(p).rectangle((x, y, x + 365, y + 375), fill=background)
        place(p, small, (x + (365 - small.width) // 2, y + (375 - small.height) // 2))
    y += 415
    return p.crop((0, 0, W, y))


def main() -> None:
    LOGO.mkdir(parents=True, exist_ok=True)
    im = source()
    if im.size != (1024, 1024):
        sys.exit(f"brand: the source picture must be 1024 × 1024 (here {im.width} × {im.height}): the crops are dimensioned for that size")
    character = cut_out(im)

    # icon: the whole picture on its meadow; below 64 px, the head alone
    full = Image.new("RGB", im.size, MEADOW)
    place(full, character, (0, 0))
    for n in (1024, 512, 256, 128, 64):
        full.resize((n, n), Image.BOX).save(LOGO / f"icon-{n}.png")
    head = full.crop((0, 330, 580, 910))
    for n in (64, 32, 16):
        head.resize((n, n), Image.LANCZOS).save(LOGO / f"icon-head-{n}.png")

    # the capybara alone, without a background
    character.crop(character.getbbox()).save(LOGO / "capybara.png")
    zzz_in(character, EARTH).crop(character.getbbox()).save(LOGO / "capybara-on-light.png")

    # the name: one line and two lines, in earth (light backgrounds) and in cream (dark backgrounds)
    for shape, lines in (("line", ["CAPY MOTION"]), ("stacked", ["CAPY", "MOTION"])):
        for tone, color in (("earth", EARTH), ("cream", CREAM)):
            wordmark(lines, 8, color).save(LOGO / f"wordmark-{shape}-{tone}.png")
            (LOGO / f"wordmark-{shape}-{tone}.svg").write_text(wordmark_svg(lines, color))

    banner(character, MEADOW, EARTH).save(HERE / "banner.png")
    banner(character, NIGHT, CREAM).save(HERE / "banner-dark.png")
    social_preview(character).save(HERE / "social-preview.png")
    overview().save(HERE / "overview.png")
    for f in sorted([*LOGO.iterdir(), *HERE.glob("*.png")]):
        print(f"{f.relative_to(HERE)}  {f.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
