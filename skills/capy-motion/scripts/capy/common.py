"""Common base of the capy toolkit.

Everything the commands share: working folder, frame-exact frame reading
(through ffmpeg, correct BT.709 colors), contact sheets,
color conversions, JSON, timecodes.

Rule for the `cmd_*.py` modules: import at the top of the file only the
standard library and this module; heavy imports (cv2, librosa, torch…)
are done inside the functions, so that `capy --help` stays instant.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Iterator, Sequence

# --------------------------------------------------------------------------
# Errors and subprocesses
# --------------------------------------------------------------------------


# --------------------------------------------------------------------------
# Where things live: one folder for the whole machine
# --------------------------------------------------------------------------

KINDS = ("analyses", "reproductions", "transpositions")
OLDER = {"transpositions": ("transpositions", "declinaisons")}  # names used in a project folder before ./capy-motion/


def capy_home() -> Path:
    """The folder that holds every analysis and every video made: $CAPY_HOME, or ~/capy-motion."""
    import os
    return Path(os.environ.get("CAPY_HOME") or Path.home() / "capy-motion").expanduser().resolve()


def place(kind: str, here: bool = False) -> Path:
    """Where a new analysis, reproduction or transposition goes: the global folder, or ./capy-motion with --here."""
    return (Path.cwd() / "capy-motion" / kind).resolve() if here else capy_home() / kind


def places(kind: str, root: Path | None = None) -> list[Path]:
    """Where to look for existing ones: the global folder first, then <root>/capy-motion and the older
    <root>/analyses, <root>/reproductions, <root>/transpositions (root: the current folder by default)."""
    root = (root or Path.cwd()).expanduser().resolve()
    cands = [capy_home() / kind, root / "capy-motion" / kind, *(root / k for k in OLDER.get(kind, (kind,)))]
    seen, out = set(), []
    for b in cands:
        if b.is_dir() and b.resolve() not in seen:
            seen.add(b.resolve())
            out.append(b)
    return out


def die(msg: str, code: int = 2):
    """Stops the command with a readable message (no Python traceback)."""
    print(f"capy: error: {msg}", file=sys.stderr)
    raise SystemExit(code)


def info(msg: str):
    print(msg, file=sys.stderr, flush=True)


def need(binary: str) -> str:
    path = shutil.which(binary)
    if not path:
        die(f"\"{binary}\" not found. Install it (e.g. `brew install {binary}`).")
    return path


def run(cmd: Sequence[str], check: bool = True, binary: bool = False, stdin=None) -> subprocess.CompletedProcess:
    """Runs a command, returns stdout/stderr. Passing `-nostdin` to ffmpeg is up to the caller."""
    proc = subprocess.run(
        [str(c) for c in cmd],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=stdin if stdin is not None else subprocess.DEVNULL,
        text=not binary,
    )
    if check and proc.returncode != 0:
        err = proc.stderr if isinstance(proc.stderr, str) else proc.stderr.decode("utf-8", "replace")
        die(f"command failed ({proc.returncode}): {' '.join(str(c) for c in cmd[:6])}…\n{err.strip()[-1500:]}")
    return proc


def ffmpeg(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    need("ffmpeg")
    return run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *args], check=check)


def ffprobe_json(path: Path, *args: str) -> dict:
    need("ffprobe")
    proc = run(["ffprobe", "-v", "error", "-of", "json", *args, str(path)])
    return json.loads(proc.stdout or "{}")


# --------------------------------------------------------------------------
# JSON
# --------------------------------------------------------------------------


def _jsonable(o, nd=4):
    import numpy as np

    if isinstance(o, dict):
        return {str(k): _jsonable(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v, nd) for v in o]
    if isinstance(o, np.ndarray):
        return _jsonable(o.tolist(), nd)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, nd)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, Path):
        return str(o)
    return o


def save_json(path: Path, obj, nd: int = 4, compact_arrays: bool = True):
    """Writes readable JSON: indented, but lists of numbers stay on one line."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    obj = _jsonable(obj, nd)
    text = json.dumps(obj, ensure_ascii=False, indent=1)
    if compact_arrays:
        import re

        # folds the lists that contain only scalars
        def fold(m):
            return re.sub(r"\s+", " ", m.group(0)).replace("[ ", "[").replace(" ]", "]")

        text = re.sub(r"\[\s*(?:(?:-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|null|true|false|\"[^\"\n]{0,24}\")\s*,?\s*)+\]", fold, text)
    path.write_text(text + "\n", encoding="utf-8")
    return path


def load_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# --------------------------------------------------------------------------
# Time
# --------------------------------------------------------------------------


def tc(seconds: float) -> str:
    """Short timecode: m:ss.mmm."""
    seconds = max(0.0, float(seconds))
    m = int(seconds // 60)
    s = seconds - 60 * m
    return f"{m}:{s:06.3f}"


def parse_time(value: str, fps: float) -> float:
    """Accepts `12.5` (seconds), `0:12.5`, `f300` (frame number)."""
    v = str(value).strip()
    if v.lower().startswith("f"):
        return int(v[1:]) / fps
    if ":" in v:
        parts = [float(p) for p in v.split(":")]
        t = 0.0
        for p in parts:
            t = t * 60 + p
        return t
    return float(v)


# --------------------------------------------------------------------------
# Working folder
# --------------------------------------------------------------------------


class Workdir:
    """Analysis folder of a video.

    source/   original video and platform metadata
    audio/    extracted tracks (wav)
    data/     machine-readable results (json)
    frames/   exported frames (sheets, key frames)
    viz/      charts (timeline, palette, spectrograms)
    probes/   outputs of the "microscope" tools (frame strips, tracks, profiles)
    """

    def __init__(self, path, create: bool = False):
        self.root = Path(path).expanduser().resolve()
        if create:
            self.root.mkdir(parents=True, exist_ok=True)
        elif not self.root.is_dir():
            die(f"working folder not found: {self.root}")
        self._meta = None

    def sub(self, name: str) -> Path:
        p = self.root / name
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def source_dir(self) -> Path:
        return self.sub("source")

    @property
    def audio_dir(self) -> Path:
        return self.sub("audio")

    @property
    def data_dir(self) -> Path:
        return self.sub("data")

    @property
    def frames_dir(self) -> Path:
        return self.sub("frames")

    @property
    def viz_dir(self) -> Path:
        return self.sub("viz")

    @property
    def probes_dir(self) -> Path:
        return self.sub("probes")

    @property
    def meta_path(self) -> Path:
        return self.root / "meta.json"

    @property
    def meta(self) -> dict:
        if self._meta is None:
            if not self.meta_path.exists():
                die(f"meta.json missing from {self.root}: run `capy ingest` first.")
            self._meta = load_json(self.meta_path)
        return self._meta

    def resolve(self, rel: str) -> Path:
        p = Path(rel)
        return p if p.is_absolute() else self.root / p

    @property
    def video_path(self) -> Path:
        return self.resolve(self.meta["video"]["path"])

    @property
    def audio_path(self) -> Path | None:
        a = self.meta.get("audio") or {}
        return self.resolve(a["wav"]) if a.get("wav") else None

    @property
    def fps(self) -> float:
        return float(self.meta["video"]["fps"])

    @property
    def n_frames(self) -> int:
        return int(self.meta["video"]["n_frames"])

    @property
    def size(self) -> tuple[int, int]:
        v = self.meta["video"]
        return int(v["width"]), int(v["height"])

    @property
    def duration(self) -> float:
        return float(self.meta["video"]["duration"])

    def data(self, name: str) -> Path:
        return self.data_dir / f"{name}.json"

    def save_data(self, name: str, obj, nd: int = 4) -> Path:
        return save_json(self.data(name), obj, nd=nd)

    def load_data(self, name: str, required: bool = True, hint: str | None = None):
        p = self.data(name)
        if not p.exists():
            if required:
                die(f"data/{name}.json missing: run `capy {hint or name}` first.")
            return None
        return load_json(p)

    def video(self) -> "Video":
        v = self.meta["video"]
        return Video(self.video_path, fps=self.fps, n_frames=self.n_frames, width=int(v["width"]),
                     height=int(v["height"]), color_space=v.get("color_space"), color_range=v.get("color_range"))

    def rel(self, path: Path) -> str:
        try:
            return str(Path(path).resolve().relative_to(self.root))
        except ValueError:
            return str(path)


# --------------------------------------------------------------------------
# Exact video reading (ffmpeg → BGR frames)
# --------------------------------------------------------------------------


class Video:
    """Frame-exact frame reading, with the right color matrix.

    OpenCV ignores the BT.709 matrix of many files (slightly wrong
    hues) and its seeking is not guaranteed exact: we go through an ffmpeg
    pipe in `rawvideo`, with an explicit matrix and range.
    """

    def __init__(self, path: Path, fps: float, n_frames: int, width: int, height: int,
                 color_space: str | None = None, color_range: str | None = None):
        self.path = Path(path)
        self.fps = float(fps)
        self.n = int(n_frames)
        self.w = int(width)
        self.h = int(height)
        cs = (color_space or "").lower()
        if cs in ("bt709", "bt470bg", "smpte170m", "bt2020nc", "bt2020c"):
            matrix = {"bt470bg": "bt601", "smpte170m": "bt601", "bt2020nc": "bt2020", "bt2020c": "bt2020"}.get(cs, cs)
        else:
            matrix = "bt709" if self.h >= 720 or self.w >= 1280 else "bt601"
        self.matrix = matrix
        self.range = "pc" if (color_range or "").lower() in ("pc", "jpeg", "full") else "tv"

    def out_size(self, width: int | None = None, crop: tuple[int, int, int, int] | None = None) -> tuple[int, int]:
        w, h = (crop[2], crop[3]) if crop else (self.w, self.h)
        if width and width != w:
            h = max(2, int(round(h * width / w)))
            w = int(width)
        return w, h

    def frames(self, start: int = 0, end: int | None = None, step: int = 1, width: int | None = None,
               crop: tuple[int, int, int, int] | None = None, gray: bool = False) -> Iterator[tuple[int, "object"]]:
        """Iterates over (index, frame). `end` excluded. `crop` = (x, y, w, h) in source pixels.

        Frames are BGR uint8 (or grayscale if `gray`), ready for OpenCV.
        """
        import numpy as np

        need("ffmpeg")
        end = self.n if end is None else min(int(end), self.n)
        start = max(0, int(start))
        if end <= start:
            return
        step = max(1, int(step))
        count = (end - start + step - 1) // step
        vf = []
        if step > 1:
            vf.append(f"select='not(mod(n\\,{step}))'")
        if crop:
            x, y, cw, ch = [int(v) for v in crop]
            x = max(0, min(x, self.w - 2))
            y = max(0, min(y, self.h - 2))
            cw = max(2, min(cw, self.w - x))
            ch = max(2, min(ch, self.h - y))
            crop = (x, y, cw, ch)
            vf.append(f"crop={cw}:{ch}:{x}:{y}")
        ow, oh = self.out_size(width, crop)
        vf.append(
            f"scale={ow}:{oh}:flags=bicubic+accurate_rnd+full_chroma_int:"
            f"in_color_matrix={self.matrix}:in_range={self.range}:out_range=pc"
        )
        pix = "gray" if gray else "bgr24"
        cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error"]
        if start > 0:
            cmd += ["-ss", f"{max(0.0, (start - 0.5) / self.fps):.6f}"]
        cmd += ["-i", str(self.path), "-map", "0:v:0", "-vf", ",".join(vf), "-fps_mode", "passthrough",
                "-frames:v", str(count), "-f", "rawvideo", "-pix_fmt", pix, "-"]
        # stderr is not read: leaving it in a pipe freezes the reading as soon as ffmpeg writes more into it than the pipe
        # holds (one line per frame on files whose timestamps are rounded to the millisecond, like YouTube's).
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        nbytes = ow * oh * (1 if gray else 3)
        shape = (oh, ow) if gray else (oh, ow, 3)
        try:
            for i in range(count):
                buf = proc.stdout.read(nbytes)
                if len(buf) < nbytes:
                    break
                yield start + i * step, np.frombuffer(buf, dtype=np.uint8).reshape(shape).copy()
        finally:
            try:
                proc.stdout.close()
                proc.kill()
            except Exception:
                pass
            proc.wait()

    def get(self, index: int, width: int | None = None, crop=None, gray: bool = False):
        """One specific frame (None if out of range)."""
        index = max(0, min(int(index), self.n - 1))
        for _, img in self.frames(index, index + 1, 1, width=width, crop=crop, gray=gray):
            return img
        return None

    def get_many(self, indices: Sequence[int], width: int | None = None, crop=None) -> dict:
        """Several scattered frames, grouping nearby reads."""
        out = {}
        idx = sorted(set(max(0, min(int(i), self.n - 1)) for i in indices))
        if not idx:
            return out
        runs, cur = [], [idx[0]]
        for i in idx[1:]:
            if i - cur[-1] <= 48:
                cur.append(i)
            else:
                runs.append(cur)
                cur = [i]
        runs.append(cur)
        for r in runs:
            want = set(r)
            for i, img in self.frames(r[0], r[-1] + 1, 1, width=width, crop=crop):
                if i in want:
                    out[i] = img
        return out


# --------------------------------------------------------------------------
# Drawing: labels and contact sheets
# --------------------------------------------------------------------------

_FONT_CACHE: dict = {}
_FONT_CANDIDATES = [
    "/System/Library/Fonts/SFNSMono.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
]


def ui_font(size: int = 14):
    from PIL import ImageFont

    key = int(size)
    if key not in _FONT_CACHE:
        font = None
        for cand in _FONT_CANDIDATES:
            if Path(cand).exists():
                try:
                    font = ImageFont.truetype(cand, key)
                    break
                except Exception:
                    continue
        if font is None:
            try:
                font = ImageFont.load_default(size=key)
            except TypeError:
                font = ImageFont.load_default()
        _FONT_CACHE[key] = font
    return _FONT_CACHE[key]


def bgr_to_pil(img):
    from PIL import Image

    if img.ndim == 2:
        return Image.fromarray(img)
    return Image.fromarray(img[:, :, ::-1])


def pil_to_bgr(im):
    import numpy as np

    arr = np.asarray(im.convert("RGB"))
    return arr[:, :, ::-1].copy()


def save_image(path: Path, img, quality: int = 92) -> Path:
    """Saves a BGR image (lossless png or jpg depending on the extension)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    im = bgr_to_pil(img) if not hasattr(img, "save") else img
    if path.suffix.lower() in (".jpg", ".jpeg"):
        im.convert("RGB").save(path, quality=quality, subsampling=0)
    else:
        im.save(path)
    return path


def make_sheet(tiles: Sequence, labels: Sequence[str] | None = None, cols: int = 4, tile_w: int | None = None,
               pad: int = 6, bg=(16, 16, 16), label_h: int = 20, title: str | None = None,
               label_colors: Sequence | None = None):
    """Assembles BGR images into a sheet, with a label under each thumbnail.

    The label sits under the image (never on top of it) so it hides nothing.
    Returns a PIL image.
    """
    from PIL import Image, ImageDraw

    if not tiles:
        die("no image to assemble")
    ims = [bgr_to_pil(t) for t in tiles]
    if tile_w:
        ims = [im.resize((tile_w, max(1, round(im.height * tile_w / im.width))), Image.LANCZOS) if im.width != tile_w else im
               for im in ims]
    tw = max(im.width for im in ims)
    th = max(im.height for im in ims)
    cols = max(1, min(cols, len(ims)))
    rows = math.ceil(len(ims) / cols)
    lh = label_h if labels else 0
    title_h = 26 if title else 0
    W = pad + cols * (tw + pad)
    H = title_h + pad + rows * (th + lh + pad)
    sheet = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(sheet)
    if title:
        draw.text((pad, 5), title, fill=(235, 235, 235), font=ui_font(15))
    font = ui_font(max(10, min(14, label_h - 6)))
    for i, im in enumerate(ims):
        r, c = divmod(i, cols)
        x = pad + c * (tw + pad)
        y = title_h + pad + r * (th + lh + pad)
        sheet.paste(im, (x, y))
        if labels:
            color = (200, 200, 200)
            if label_colors and i < len(label_colors) and label_colors[i]:
                color = tuple(label_colors[i])
            draw.text((x + 2, y + th + 2), str(labels[i])[: max(8, tw // 7)], fill=color, font=font)
    return sheet


# --------------------------------------------------------------------------
# Color
# --------------------------------------------------------------------------


def hex_of(rgb) -> str:
    r, g, b = [int(max(0, min(255, round(float(v))))) for v in rgb[:3]]
    return f"#{r:02x}{g:02x}{b:02x}"


def rgb_of_hex(h: str) -> tuple[int, int, int]:
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def srgb_to_oklab(rgb):
    """rgb: array (..., 3) in 0-255 (R, G, B order) → OKLab (L 0-1, a, b)."""
    import numpy as np

    c = np.asarray(rgb, dtype=np.float64) / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = lin[..., 0], lin[..., 1], lin[..., 2]
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = np.cbrt(l), np.cbrt(m), np.cbrt(s)
    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    A = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    B = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return np.stack([L, A, B], axis=-1)


def oklab_to_srgb(lab):
    """OKLab → rgb 0-255 (float, clamped)."""
    import numpy as np

    lab = np.asarray(lab, dtype=np.float64)
    L, A, B = lab[..., 0], lab[..., 1], lab[..., 2]
    l_ = L + 0.3963377774 * A + 0.2158037573 * B
    m_ = L - 0.1055613458 * A - 0.0638541728 * B
    s_ = L - 0.0894841775 * A - 1.2914855480 * B
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    r = 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    lin = np.clip(np.stack([r, g, b], axis=-1), 0.0, 1.0)
    c = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    return np.clip(c * 255.0, 0, 255)


def color_name(rgb) -> str:
    """Approximate English name of a color (hue + lightness), to read a palette at a glance."""
    import colorsys

    r, g, b = [float(v) / 255.0 for v in rgb[:3]]
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if l < 0.06:
        return "black"
    if s < 0.10:
        if l > 0.93:
            return "white"
        return "very dark gray" if l < 0.2 else "dark gray" if l < 0.4 else "gray" if l < 0.65 else "light gray"
    deg = h * 360
    names = [(15, "red"), (40, "orange"), (65, "yellow"), (95, "yellow-green (lime)"), (150, "green"), (185, "turquoise"),
             (215, "cyan-blue"), (255, "blue"), (285, "violet"), (330, "magenta-pink"), (361, "red")]
    base = next(n for lim, n in names if deg < lim)
    tone = "very dark " if l < 0.15 else "dark " if l < 0.32 else "light " if l > 0.72 else ""
    sat = "desaturated " if s < 0.3 else "vivid " if s > 0.8 and 0.3 < l < 0.75 else ""
    return f"{sat}{tone}{base}"


# --------------------------------------------------------------------------
# Common arguments
# --------------------------------------------------------------------------


def add_workdir(parser):
    parser.add_argument("workdir", help="analysis folder created by `capy ingest`")
    return parser


def parse_box(value: str | None, w: int, h: int) -> tuple[int, int, int, int] | None:
    """`x,y,w,h` in pixels, or in 0-1 fractions (e.g. `0.25,0.1,0.5,0.3`)."""
    if not value:
        return None
    parts = [float(p) for p in str(value).replace(" ", "").split(",")]
    if len(parts) != 4:
        die("--crop/--box expects x,y,width,height")
    if all(0.0 <= p <= 1.0 for p in parts):
        parts = [parts[0] * w, parts[1] * h, parts[2] * w, parts[3] * h]
    x, y, bw, bh = [int(round(p)) for p in parts]
    return x, y, bw, bh
