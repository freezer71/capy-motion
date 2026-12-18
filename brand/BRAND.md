# Capy Motion — the brand

A first state of the identity: one character, one drawn name, five colors. Everything is rebuilt with one command from the source picture (`build.py`).

![Overview sheet](overview.png)

## The name

- **Capy Motion**, two words. Under the name, when there is room: "a motion framework for coding agents".
- The motto, taken from the skill's own instructions: "You don't watch a video. You measure it."
- The skill is called `capy-motion` (folder, name in `SKILL.md`, command `/capy-motion`). Its toolbox keeps its name, `capy`.

## The character

The sleeping capybara of `source/capybara.jpeg`. The drawing is not retouched. Only two things are done to it:

- it is cut out from its green background (`logo/capybara.png`) so it can sit on another background;
- its cream "Zzz" are turned brown in `logo/capybara-on-light.png`: on a light background they vanish.

## The icon

| Size | File | What you see |
|---|---|---|
| 64 px and up | `logo/icon-1024.png`, `-512`, `-256`, `-128`, `-64` | the whole capybara on its meadow |
| under 64 px | `logo/icon-head-64.png`, `-32`, `-16` | the head alone: the whole body turns into a blob at 16 px |

## The colors

| Name | Value | Where it comes from | Use |
|---|---|---|---|
| meadow | `#a4c576` | the background of the picture (measured) | background of the icon and the banners |
| cream | `#faeea8` | the "Zzz" (measured) | the name on a dark background |
| ochre | `#dd9d50` | the fur in the light (measured) | accent |
| earth | `#2f100b` | the darkest shadow of the fur (measured) | the name and text on meadow or on light |
| night | `#1c1512` | added, it is not in the picture | dark background |

Computed contrast ratios: earth on meadow 9.0; cream on night 15.3; earth on cream 14.9. Cream on meadow is only 1.6: the name is never written in cream on the meadow.

## The lettering

- **The name** is drawn cell by cell, after the big "Z" of the picture: capitals 10 cells high, a 2-cell stroke, corners cut by one cell. Only the nine letters of the name exist (C, A, P, Y, M, O, T, I, N). Files: `logo/wordmark-line-*.svg` (one line) and `logo/wordmark-stacked-*.svg` (two lines), in earth and in cream, each with a PNG version.
- **Secondary text** is set in DM Mono Medium (a free font, OFL license), taken from the cache of `capy fonts-fetch`.

## The pieces

| Piece | File | Size |
|---|---|---|
| README banner | `banner.png` (meadow), `banner-dark.png` | 1280 × 400 |
| Animated README banner, 8 s loop | `banner.gif`, made by `animate.py` | 1280 × 400 |
| Social preview (the repository's "Social preview" setting) | `social-preview.png` | 1280 × 640 |
| Overview sheet | `overview.png` | 1600 × 1699 |

## Rebuilding the files

```bash
skills/capy-motion/scripts/capy.sh fonts-fetch        # once: downloads the free fonts, DM Mono among them
skills/capy-motion/scripts/.venv/bin/python3 brand/build.py
skills/capy-motion/scripts/.venv/bin/python3 brand/animate.py     # the animated banner (needs ffmpeg)
```

A lossless source picture placed next to it (`source/capybara.png`, 1024 × 1024) takes precedence over the JPEG file.

## Not done yet

- No full alphabet: the lettering can only write the name.
- The source picture is a JPEG file; the edges of the cut-out would be cleaner from the original file.
