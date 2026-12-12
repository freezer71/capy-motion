"""Figures of the audio module.

Everything is designed to be read back by a vision model: dark background, bottom axis in
seconds, top axis in video frame numbers, labels above the plots
(never on top of the spectrogram), one legend per figure, width ≤ 2000 px.
"""
from __future__ import annotations

import math
from pathlib import Path

from .audio_core import BANDS3, Track, adb, pdb

BG = "#0e0e12"
FG = "#e6e6e6"
GRID = "#3a3a44"

# color and short code per event type
KINDS = {
    "click/tick": ("#4dd0e1", "C"),
    "impact": ("#ff5252", "I"),
    "whoosh": ("#69f0ae", "W"),
    "riser": ("#ffab40", "R"),
    "tonal/chime": ("#ffee58", "T"),
    "sub-drop": ("#b388ff", "S"),
    "silence": ("#9e9e9e", "∅"),
    "break": ("#9e9e9e", "B"),
    "kick": ("#ef9a9a", "k"),
    "snare/clap": ("#ffcc80", "s"),
    "hat": ("#80deea", "h"),
    "noise-burst": ("#a5d6a7", "N"),
    "swell": ("#f48fb1", "V"),
}
KIND_LABELS = {
    "click/tick": "click / tick", "impact": "impact", "whoosh": "whoosh (noise sweep)", "riser": "riser",
    "tonal/chime": "tonal sound / chime", "sub-drop": "sub drop", "silence": "silence", "break": "dip / break",
    "kick": "kick drum (recurring)", "snare/clap": "snare / clap (recurring)", "hat": "hi-hat (recurring)",
    "noise-burst": "noise burst", "swell": "swell (pad that swells)",
}


def kind_color(kind: str) -> str:
    return KINDS.get(kind, ("#ffffff", "?"))[0]


def kind_code(kind: str) -> str:
    return KINDS.get(kind, ("#ffffff", "?"))[1]


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG, "text.color": FG,
        "axes.edgecolor": "#666", "axes.labelcolor": FG, "xtick.color": FG, "ytick.color": FG,
        "font.size": 9.5, "font.family": "DejaVu Sans", "axes.grid": False,
    })
    return plt


# --------------------------------------------------------------------------
# Spectrogram image (dB matrix + row ↔ frequency mapping)
# --------------------------------------------------------------------------


class SpecImage:
    """Spectrogram ready to display: `img` in dBFS, rows spaced according to the chosen scale."""

    def __init__(self, img, t_lo, t_hi, fmin, fmax, scale, n_fft, hop, sr):
        self.img, self.t_lo, self.t_hi = img, t_lo, t_hi
        self.fmin, self.fmax, self.scale = fmin, fmax, scale
        self.n_fft, self.hop, self.sr = n_fft, hop, sr
        self.n_rows = img.shape[0]

    def row_of(self, f):
        import numpy as np

        f = np.asarray(f, dtype=float)
        if self.scale == "log":
            r = np.log(np.maximum(f, 1e-6) / self.fmin) / math.log(self.fmax / self.fmin)
        elif self.scale == "mel":
            r = (_mel(f) - _mel(self.fmin)) / (_mel(self.fmax) - _mel(self.fmin))
        else:
            r = (f - self.fmin) / (self.fmax - self.fmin)
        return r * self.n_rows


def _mel(f):
    import numpy as np

    return 2595.0 * np.log10(1.0 + np.asarray(f, dtype=float) / 700.0)


def _imel(m):
    import numpy as np

    return 700.0 * (10.0 ** (np.asarray(m, dtype=float) / 2595.0) - 1.0)


def spec_image(tr: Track, t0: float, t1: float, scale: str = "log", fmin: float = 30.0, fmax: float | None = None,
               n_fft: int | None = None, hop: int | None = None, channel: str = "mono", n_rows: int = 520,
               max_cols: int = 1800) -> SpecImage:
    import librosa
    import numpy as np

    sr = tr.sr
    fmax = float(min(fmax or sr / 2, sr / 2))
    fmin = float(max(1.0 if scale == "lin" and fmin <= 0 else fmin, 0.0 if scale == "lin" else 10.0))
    if fmax <= fmin:
        fmax = sr / 2
    span = max(1e-3, t1 - t0)
    if n_fft is None:
        base = 1024 if span <= 1.2 else 2048 if span <= 14 else 4096
        n_fft = int(2 ** round(math.log2(base * sr / 48000)))
    n_fft = int(max(64, n_fft))
    if hop is None:
        hop = int(max(8, min(n_fft // 4, span * sr / max_cols)))
    a = max(0, int(t0 * sr) - n_fft)
    b = min(tr.n, int(math.ceil(t1 * sr)) + n_fft)
    y = tr.signal(channel)[a:b]
    if y.size < n_fft:
        y = np.pad(y, (0, n_fft - y.size))
    S = np.abs(librosa.stft(y, n_fft=n_fft, hop_length=hop, window="hann", center=True))
    times = a / sr + np.arange(S.shape[1]) * hop / sr
    keep = (times >= t0 - hop / sr) & (times <= t1 + hop / sr)
    S, times = S[:, keep], times[keep]
    P = (S * (4.0 / n_fft)) ** 2  # full-scale sine → 1 (0 dBFS)
    # too many STFT frames for the image width: keep the max per column (transients stay visible)
    if P.shape[1] > max_cols:
        k = int(math.ceil(P.shape[1] / max_cols))
        pad = (-P.shape[1]) % k
        Pp = np.pad(P, ((0, 0), (0, pad)), mode="edge")
        P = Pp.reshape(P.shape[0], -1, k).max(axis=2)
        times = times[::k][: P.shape[1]]
        hop_eff = hop * k
    else:
        hop_eff = hop
    D = 10.0 * np.log10(np.maximum(P, 1e-14))
    nb = D.shape[0]
    df = sr / n_fft
    if scale == "log":
        edges = fmin * (fmax / fmin) ** (np.arange(n_rows + 1) / n_rows)
    elif scale == "mel":
        edges = _imel(np.linspace(_mel(fmin), _mel(fmax), n_rows + 1))
    else:
        edges = np.linspace(fmin, fmax, n_rows + 1)
    img = np.empty((n_rows, D.shape[1]), dtype=np.float32)
    for r in range(n_rows):
        lo, hi = edges[r], edges[r + 1]
        b0, b1 = int(math.ceil(lo / df)), int(math.floor(hi / df))
        b0, b1 = max(0, min(b0, nb - 1)), max(0, min(b1, nb - 1))
        if b1 > b0:
            img[r] = D[b0:b1 + 1].max(axis=0)
        else:  # row thinner than a bin: interpolation between the two neighboring bins
            c = 0.5 * (lo + hi) / df
            k = max(0, min(int(math.floor(c)), nb - 2))
            frac = min(1.0, max(0.0, c - k))
            img[r] = D[k] * (1 - frac) + D[k + 1] * frac
    half = hop_eff / sr / 2
    t_lo = float(times[0] - half) if times.size else t0
    t_hi = float(times[-1] + half) if times.size else t1
    return SpecImage(img, t_lo, t_hi, fmin, fmax, scale, n_fft, hop, sr)


_FREQ_TICKS = [20, 30, 50, 100, 200, 300, 500, 1000, 2000, 3000, 5000, 10000, 15000, 20000]


def _spaced(freqs, sp, min_frac: float = 0.04):
    """Keeps the ticks at least 4% of the height apart (starting from the top, where the scale is most readable)."""
    out = []
    for f in sorted(freqs, reverse=True):
        r = float(sp.row_of(f))
        if all(abs(r - float(sp.row_of(g))) >= min_frac * sp.n_rows for g in out):
            out.append(f)
    return sorted(out)


def _freq_label(f: float) -> str:
    return f"{f / 1000:g} k" if f >= 1000 else f"{f:g}"


def draw_spec(ax, sp: SpecImage, db_range: float = 80.0, vmax: float | None = None, notes_axis: bool = True):
    """Draws the spectrogram in `ax`; returns the image object (for the colorbar)."""
    import numpy as np

    top = float(np.max(sp.img)) if vmax is None else vmax
    top = max(top, -100.0)
    im = ax.imshow(sp.img, origin="lower", aspect="auto", extent=[sp.t_lo, sp.t_hi, 0, sp.n_rows], cmap="magma",
                   vmin=top - db_range, vmax=top, interpolation="nearest")
    if sp.scale == "lin":
        step = 1000 if sp.fmax - sp.fmin <= 12000 else 2000
        if sp.fmax - sp.fmin <= 2500:
            step = 250 if sp.fmax - sp.fmin > 1200 else 100
        ticks = [f for f in np.arange(math.ceil(sp.fmin / step) * step, sp.fmax + 1, step)]
    else:
        ticks = [f for f in _FREQ_TICKS if sp.fmin <= f <= sp.fmax]
        if sp.fmax / max(sp.fmin, 1) < 8:  # narrow range: add more ticks
            ticks = sorted(set(ticks + [f for f in (40, 60, 80, 150, 250, 400, 600, 800, 1500, 2500, 4000, 6000, 8000, 12000)
                                        if sp.fmin <= f <= sp.fmax]))
    ticks = _spaced(ticks, sp)
    ax.set_yticks([float(sp.row_of(f)) for f in ticks])
    ax.set_yticklabels([_freq_label(f) for f in ticks])
    ax.set_ylim(0, sp.n_rows)
    ax.set_ylabel(f"frequency (Hz, {'log' if sp.scale == 'log' else 'mel' if sp.scale == 'mel' else 'linear'} scale)")
    if notes_axis and sp.scale != "lin":
        # note markers on the right: the Cs of each octave, to read a pitch at a glance
        cs = [(f"C{o}", 16.3516 * 2 ** o) for o in range(0, 11)]
        cs = [(n, f) for n, f in cs if sp.fmin <= f <= sp.fmax]
        keep_f = set(_spaced([f for _, f in cs], sp))
        cs = [(n, f) for n, f in cs if f in keep_f]
        ax2 = ax.twinx()
        ax2.set_ylim(0, sp.n_rows)
        ax2.set_yticks([float(sp.row_of(f)) for _, f in cs])
        ax2.set_yticklabels([n for n, _ in cs], fontsize=8, color="#b0b0b0")
        ax2.tick_params(axis="y", length=3, pad=2)
        ax2.set_facecolor("none")
    return im


# --------------------------------------------------------------------------
# Time axes and markers
# --------------------------------------------------------------------------


def _nice_step(span: float, target: int = 16) -> float:
    raw = span / target
    for s in (0.01, 0.02, 0.05, 0.1, 0.2, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600):
        if s >= raw:
            return s
    return 600.0


def time_axes(ax_top, ax_bottom, others, t0: float, t1: float, tr: Track):
    """Bottom axis in seconds, top axis in video frame numbers, shared vertical grid."""
    from matplotlib.ticker import AutoMinorLocator, FuncFormatter, MaxNLocator, MultipleLocator

    span = t1 - t0
    step = _nice_step(span)
    for ax in [ax_top, ax_bottom, *others]:
        ax.set_xlim(t0, t1)
        ax.xaxis.set_major_locator(MultipleLocator(step))
        ax.xaxis.set_minor_locator(AutoMinorLocator(5 if step in (0.05, 0.5, 5, 0.25) else 4))
        ax.tick_params(axis="x", which="both", labelbottom=False, length=0)
    ax_bottom.tick_params(axis="x", which="major", labelbottom=True, length=5)
    ax_bottom.tick_params(axis="x", which="minor", length=3)
    dec = 2 if (step < 0.1 or abs(step - 0.25) < 1e-9) else 1 if step < 1 else 0
    ax_bottom.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.{dec}f}"))
    ax_bottom.set_xlabel("time (seconds)")
    fps, off = tr.fps, tr.offset
    sec = ax_top.secondary_xaxis("top", functions=(lambda t: (t + off) * fps, lambda f: f / fps - off))
    sec.xaxis.set_major_locator(MaxNLocator(nbins=24, integer=True, steps=[1, 2, 3, 4, 5, 6, 10]))
    sec.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(round(v))}"))
    sec.set_xlabel(f"video frame number ({fps:g} fps)")
    sec.tick_params(axis="x", length=5)
    return sec


def frame_lines(ax, t0: float, t1: float, tr: Track, max_lines: int = 130):
    """Thin line at each video frame start (only if the range is short enough to stay readable)."""
    n = (t1 - t0) * tr.fps
    if n > max_lines:
        return
    f0 = int(math.ceil((t0 + tr.offset) * tr.fps))
    f1 = int(math.floor((t1 + tr.offset) * tr.fps))
    for f in range(f0, f1 + 1):
        ax.axvline(tr.t_of_frame(f), color="#ffffff", lw=0.4, alpha=0.16, zorder=1)


def collect_marks(analysis: dict | None, shots: dict | None, tr: Track) -> dict:
    """Gathers what is already known (data/audio.json, data/shots.json) to annotate it on a figure."""
    marks = {"events": [], "beats": [], "downbeats": [], "cuts": [], "transitions": [], "sections": [], "chords": [],
             "onsets": []}
    if analysis:
        marks["events"] = list(analysis.get("events") or [])
        tempo = analysis.get("tempo") or {}
        marks["beats"] = list(tempo.get("beats") or [])
        marks["downbeats"] = [(b.get("t"), b.get("n")) for b in (tempo.get("bars") or []) if b.get("t") is not None]
        marks["sections"] = list(analysis.get("sections") or [])
        marks["chords"] = list(((analysis.get("chords") or {}).get("per_bar")) or [])
        on = analysis.get("onsets") or {}
        if on.get("t"):
            marks["onsets"] = list(zip(on["t"], on.get("voice") or [None] * len(on["t"])))
    if shots:
        cuts, trans = cut_times(shots, tr.fps, tr.duration + abs(tr.offset) + 1.0)
        marks["cuts"] = [c - tr.offset for c in cuts]
        marks["transitions"] = [(a - tr.offset, b - tr.offset) for a, b in trans]
    return marks


def cut_times(shots, fps: float, duration: float) -> tuple[list[float], list[tuple[float, float]]]:
    """Reads the cuts in a `shots.json` whose format is not guaranteed.

    Looks first for a `cuts` list (numbers, or objects with `t` / `time` / `frame`), otherwise the start of each
    shot of `shots` (`t0`, `start`, `start_frame`…), first shot excluded. Also returns the transitions (t0, t1).
    """

    def to_t(item):
        if isinstance(item, bool):
            return None
        if isinstance(item, (int, float)):
            v = float(item)
            # an integer larger than the duration can only be a frame number
            return v / fps if (isinstance(item, int) and v > duration + 1) or v > duration + 1 else v
        if isinstance(item, dict):
            for k in ("t", "time", "t0", "start_s", "start_time", "time_s"):
                if isinstance(item.get(k), (int, float)) and not isinstance(item.get(k), bool):
                    return float(item[k])
            for k in ("frame", "start_frame", "f0", "frame_index"):
                if isinstance(item.get(k), (int, float)) and not isinstance(item.get(k), bool):
                    return float(item[k]) / fps
            if isinstance(item.get("start"), (int, float)) and not isinstance(item.get("start"), bool):
                return to_t(item["start"])
        return None

    cuts: list[float] = []
    trans: list[tuple[float, float]] = []
    try:
        data = shots if isinstance(shots, dict) else {"shots": shots}
        raw = data.get("cuts")
        if isinstance(raw, list) and raw:
            cuts = [t for t in (to_t(c) for c in raw) if t is not None]
        elif isinstance(data.get("shots"), list):
            starts = [t for t in (to_t(s) for s in data["shots"]) if t is not None]
            cuts = [t for t in sorted(starts) if t > 0.5 / fps]
        for tr_ in data.get("transitions") or []:
            if isinstance(tr_, dict):
                a = to_t(tr_)
                b = tr_.get("t1")
                if b is None and isinstance(tr_.get("end_frame"), (int, float)):
                    b = (tr_["end_frame"] + 1) / fps
                if a is not None and isinstance(b, (int, float)) and b > a:
                    trans.append((float(a), float(b)))
    except Exception:
        return [], []
    cuts = sorted(set(round(c, 4) for c in cuts if 0 <= c <= duration + 1))
    return cuts, trans


def draw_guides(axes, marks: dict, t0: float, t1: float, beats: bool = True, bar_labels_ax=None):
    """Shared vertical lines: beats, bars, picture cuts."""
    for ax in axes:
        if beats:
            for b in marks.get("beats") or []:
                if t0 <= b <= t1:
                    ax.axvline(b, color="#ffffff", lw=0.6, alpha=0.22, ls=(0, (2, 3)), zorder=2)
            for b, _ in marks.get("downbeats") or []:
                if t0 <= b <= t1:
                    ax.axvline(b, color="#ffffff", lw=1.0, alpha=0.5, zorder=2)
        for c in marks.get("cuts") or []:
            if t0 <= c <= t1:
                ax.axvline(c, color="#ffffff", lw=1.6, alpha=0.95, ls=(0, (6, 3)), zorder=4)
        for a, b in marks.get("transitions") or []:
            if b >= t0 and a <= t1:
                ax.axvspan(max(a, t0), min(b, t1), color="#ffffff", alpha=0.07, zorder=1)
    if bar_labels_ax is not None:
        for b, n in marks.get("downbeats") or []:
            if t0 <= b <= t1:
                bar_labels_ax.text(b, 0.02, f" m{n}", transform=bar_labels_ax.get_xaxis_transform(), color="#ffffff",
                                   fontsize=8, va="bottom", ha="left", alpha=0.9, zorder=6)


def draw_event_strip(ax, marks: dict, t0: float, t1: float, tr: Track, px_per_s: float, detail: str = "full",
                     line_axes=(), rows: int = 4, fontsize: float = 8.5):
    """Strip of event labels (above the plots) + colored lines in the other panels.

    `detail`: "full" = type + time + frame; "short" = one-letter code (overview, see legend).
    Returns the number of labels not shown for lack of room.
    """
    ax.set_ylim(0, rows)
    ax.set_yticks([])
    for s in ("left", "right", "top", "bottom"):
        ax.spines[s].set_visible(False)
    events = [e for e in (marks.get("events") or []) if e.get("t") is not None and
              (e["t"] + (e.get("duration") or 0)) >= t0 and e["t"] <= t1]
    events.sort(key=lambda e: e["t"])
    char_px = 0.62 * fontsize * 100 / 72  # approximate width of a character
    last_end = [-1e9] * rows
    hidden = 0
    # the strongest first for assigning the slots, then drawn in time order
    order = sorted(events, key=lambda e: -(e.get("salience") or 0))
    placed = {}
    for e in sorted(order[:400], key=lambda e: e["t"]):
        color = kind_color(e.get("kind", ""))
        t = e["t"]
        dur = e.get("duration") or 0.0
        if detail == "short":
            label = kind_code(e.get("kind", ""))
        else:
            label = f"{e.get('kind', '?')} {t:.2f}s·f{e.get('frame', tr.frame_of(t))}"
            if e.get("pitch") and e["pitch"].get("note"):
                label += f" {e['pitch']['note']}"
        w = (len(label) + 1.5) * char_px
        x_px = (t - t0) * px_per_s
        row = next((r for r in range(rows) if last_end[r] <= x_px), None)
        if row is None:
            hidden += 1
        else:
            last_end[row] = x_px + w
            placed[id(e)] = row
            y = rows - 1 - row + 0.5
            ax.text(t, y, " " + label, color=color, fontsize=fontsize, va="center", ha="left", clip_on=True,
                    fontweight="bold" if (e.get("salience") or 0) >= 0.6 else "normal", zorder=6)
            ax.plot([t, t], [0, y + 0.3], color=color, lw=1.0, alpha=0.9, zorder=5)
        if dur >= 0.12:
            ax.axvspan(t, min(t + dur, t1), ymin=0.0, ymax=0.12, color=color, alpha=0.9, zorder=4)
        for la in line_axes:
            la.axvline(t, color=color, lw=0.9, alpha=0.75, zorder=3)
            if dur >= 0.12:
                la.axvspan(t, min(t + dur, t1), color=color, alpha=0.10, zorder=1)
    return hidden


def legend_text(kinds_present: list[str], short: bool) -> str:
    parts = []
    for k in KINDS:
        if k in kinds_present:
            parts.append(f"{kind_code(k)} = {KIND_LABELS.get(k, k)}" if short else KIND_LABELS.get(k, k))
    return "   ".join(parts)


def draw_legend(fig, marks: dict, t0: float, t1: float, short: bool, y: float = 0.004, extra: str = ""):
    """Legend at the bottom of the figure: one color swatch per type present in the range."""
    present = []
    for e in marks.get("events") or []:
        if e.get("t") is not None and t0 <= e["t"] <= t1 and e.get("kind") not in present:
            present.append(e.get("kind"))
    x = 0.012
    items = [k for k in KINDS if k in present]
    for k in items:
        label = (f"{kind_code(k)} = " if short else "") + KIND_LABELS.get(k, k)
        fig.text(x, y + 0.017, "■ " + label, color=kind_color(k), fontsize=8.5, va="bottom", ha="left")
        x += 0.0042 * (len(label) + 2) + 0.012
    tail = []
    if marks.get("beats"):
        tail.append("dots = beats · thin solid lines = start of a bar (m1, m2…)")
    if marks.get("cuts"):
        tail.append("thick white dashes = picture cut")
    if marks.get("transitions"):
        tail.append("light band = picture transition")
    if extra:
        tail.append(extra)
    if tail:
        fig.text(0.012, y, " · ".join(tail), color="#bdbdbd", fontsize=8.5, va="bottom", ha="left")


def waveform(ax, tr: Track, t0: float, t1: float, cols: int = 1700):
    """Butterfly waveform: left upward, right downward, + RMS level in dB (right axis)."""
    import numpy as np

    a, b = max(0, int(t0 * tr.sr)), min(tr.n, int(math.ceil(t1 * tr.sr)))
    if b - a < 4:
        return
    left = np.abs(tr.y[a:b, 0])
    right = np.abs(tr.y[a:b, 1]) if tr.channels > 1 else left
    k = max(1, (b - a) // cols)
    m = (b - a) // k
    env_l = left[: m * k].reshape(m, k).max(axis=1)
    env_r = right[: m * k].reshape(m, k).max(axis=1)
    t = (a + (np.arange(m) + 0.5) * k) / tr.sr
    ax.fill_between(t, 0, env_l, color="#64b5f6", lw=0, alpha=0.95, zorder=2)
    ax.fill_between(t, 0, -env_r, color="#ffb74d", lw=0, alpha=0.95, zorder=2)
    ax.axhline(0, color="#888", lw=0.5, zorder=3)
    ax.set_ylim(-1.05, 1.05)
    ax.set_yticks([-1, -0.5, 0, 0.5, 1])
    ax.set_yticklabels(["1", "0.5", "0", "0.5", "1"])
    ax.set_ylabel("amplitude\n(L up · R down)")
    ax.text(0.003, 0.97, "left", transform=ax.transAxes, color="#64b5f6", fontsize=8, va="top")
    ax.text(0.003, 0.03, "right", transform=ax.transAxes, color="#ffb74d", fontsize=8, va="bottom")
    # RMS level (20 ms window) in dB on the right axis
    seg = tr.mono[a:b].astype(np.float64) ** 2
    w = max(4, int(0.02 * tr.sr))
    kk = max(1, w // 4)
    c = np.concatenate([[0.0], np.cumsum(seg)])
    idx = np.arange(0, len(seg) - w, kk)
    if idx.size > 2:
        rms = pdb((c[idx + w] - c[idx]) / w)
        ax2 = ax.twinx()
        ax2.plot((a + idx + w / 2) / tr.sr, rms, color="#ffffff", lw=0.8, alpha=0.9, zorder=4)
        ax2.set_ylim(-60, 0)
        ax2.set_yticks([-60, -48, -36, -24, -12, 0])
        ax2.set_ylabel("RMS 20 ms (dBFS)", fontsize=8.5)
        ax2.tick_params(axis="y", labelsize=8)
        ax2.set_facecolor("none")
        ax.set_zorder(ax2.get_zorder() + 1)
        ax.patch.set_visible(False)
        ax2.patch.set_visible(True)
        ax2.patch.set_facecolor(BG)


# --------------------------------------------------------------------------
# Microscope: `capy spectro`
# --------------------------------------------------------------------------


def spectro_figure(tr: Track, t0: float, t1: float, out: Path, marks: dict | None = None, scale: str = "log",
                   fmin: float = 30.0, fmax: float | None = None, n_fft: int | None = None, hop: int | None = None,
                   db_range: float = 80.0, channel: str = "mono", title: str | None = None, show_marks: bool = True,
                   width_px: int = 2000) -> dict:
    """High-resolution spectrogram + waveform of a range. Returns the parameters used."""
    plt = _plt()
    marks = marks or {}
    dpi = 100
    fig = plt.figure(figsize=(width_px / dpi, 10.6), dpi=dpi)
    gs = fig.add_gridspec(3, 2, height_ratios=[0.85, 1.7, 6.6], width_ratios=[1, 0.011], hspace=0.035, wspace=0.045,
                          left=0.052, right=0.955, top=0.915, bottom=0.092)
    ax_ev = fig.add_subplot(gs[0, 0])
    ax_w = fig.add_subplot(gs[1, 0], sharex=ax_ev)
    ax_s = fig.add_subplot(gs[2, 0], sharex=ax_ev)
    cax = fig.add_subplot(gs[2, 1])

    sp = spec_image(tr, t0, t1, scale=scale, fmin=fmin, fmax=fmax, n_fft=n_fft, hop=hop, channel=channel)
    im = draw_spec(ax_s, sp, db_range=db_range)
    cb = fig.colorbar(im, cax=cax)
    cb.set_label("dBFS (full-scale sine = 0)", fontsize=8.5)
    cb.ax.tick_params(labelsize=8)
    cax.set_position([0.972, cax.get_position().y0, 0.009, cax.get_position().height])
    waveform(ax_w, tr, t0, t1)
    time_axes(ax_ev, ax_s, [ax_w], t0, t1, tr)
    for ax in (ax_w, ax_s):
        ax.grid(axis="x", which="major", color=GRID, lw=0.6, alpha=0.9, zorder=0)
    frame_lines(ax_w, t0, t1, tr)
    frame_lines(ax_ev, t0, t1, tr)
    hidden = 0
    if show_marks:
        px_per_s = width_px * (0.955 - 0.052) / max(1e-6, t1 - t0)
        draw_guides([ax_w, ax_s], marks, t0, t1, bar_labels_ax=ax_s)
        hidden = draw_event_strip(ax_ev, marks, t0, t1, tr, px_per_s, detail="full", line_axes=(ax_w, ax_s))
        draw_legend(fig, marks, t0, t1, short=False)
    else:
        ax_ev.set_yticks([])
        for s in ("left", "right", "top", "bottom"):
            ax_ev.spines[s].set_visible(False)
    f0, f1 = tr.frame_of(t0), tr.frame_of(max(t0, t1 - 1e-6))
    head = title or f"{tr.label} — {t0:.3f} s → {t1:.3f} s (frames {f0} → {f1})"
    sub = (f"window {sp.n_fft} samples ({1000 * sp.n_fft / tr.sr:.0f} ms, resolution {tr.sr / sp.n_fft:.1f} Hz) · "
           f"hop {sp.hop} samples ({1000 * sp.hop / tr.sr:.2f} ms) · channel {channel}")
    fig.text(0.052, 0.985, head, fontsize=12.5, fontweight="bold", va="top")
    fig.text(0.955, 0.985, sub, fontsize=8.5, va="top", ha="right", color="#bdbdbd")
    fig.savefig(out, dpi=dpi)
    plt.close(fig)
    return {"n_fft": sp.n_fft, "hop": sp.hop, "freq_resolution_hz": tr.sr / sp.n_fft, "time_step_ms": 1000 * sp.hop / tr.sr,
            "labels_hidden": hidden}


# --------------------------------------------------------------------------
# Overview and zooms: `capy audio`
# --------------------------------------------------------------------------


def overview_figure(tr: Track, analysis: dict, marks: dict, out: Path, t0: float = 0.0, t1: float | None = None,
                    zoom: bool = False, title: str | None = None, width_px: int = 2000) -> int:
    """Waveform, mel spectrogram, attack curve + beats, per-band levels, chords and sections.

    `zoom=False`: the whole track, short labels (letters). `zoom=True`: one slice, full labels.
    Returns the number of event labels not shown for lack of room.
    """
    import numpy as np

    plt = _plt()
    t1 = tr.duration if t1 is None else t1
    dpi = 100
    fig = plt.figure(figsize=(width_px / dpi, 13.0), dpi=dpi)
    left, right = 0.052, 0.955
    gs = fig.add_gridspec(7, 1, height_ratios=[0.5, 0.95 if zoom else 0.75, 1.5, 4.6, 1.5, 1.9, 0.55], hspace=0.045,
                          left=left, right=right, top=0.925, bottom=0.078)
    ax_sec = fig.add_subplot(gs[0])
    ax_ev = fig.add_subplot(gs[1], sharex=ax_sec)
    ax_w = fig.add_subplot(gs[2], sharex=ax_sec)
    ax_s = fig.add_subplot(gs[3], sharex=ax_sec)
    ax_o = fig.add_subplot(gs[4], sharex=ax_sec)
    ax_l = fig.add_subplot(gs[5], sharex=ax_sec)
    ax_c = fig.add_subplot(gs[6], sharex=ax_sec)
    px_per_s = width_px * (right - left) / max(1e-6, t1 - t0)

    # --- sections (top banner)
    ax_sec.set_ylim(0, 1)
    ax_sec.set_yticks([])
    palette = ["#37474f", "#4e342e", "#1b5e20", "#4a148c", "#01579b", "#bf360c", "#33691e", "#880e4f"]
    for s in marks.get("sections") or []:
        a, b = s.get("t0", 0.0), s.get("t1", 0.0)
        if b < t0 or a > t1:
            continue
        col = palette[(ord(str(s.get("label", "A"))[0]) - 65) % len(palette)]
        ax_sec.axvspan(max(a, t0), min(b, t1), color=col, alpha=0.95, zorder=1)
        ax_sec.axvline(a, color="#ffffff", lw=1.0, zorder=2)
        txt = f" {s.get('label', '?')} · {s.get('summary', '')}"
        room = int((min(b, t1) - max(a, t0)) * px_per_s / 6.6) - 1  # characters that fit in the band
        if room < 2:
            continue
        if len(txt) > room:
            txt = txt[: max(2, room - 1)].rstrip(" ·") + "…"
        ax_sec.text(max(a, t0), 0.5, txt, fontsize=8.5, va="center", ha="left", color="#ffffff", clip_on=True, zorder=3)
    ax_sec.set_ylabel("sections", rotation=0, ha="right", va="center", fontsize=8.5)

    # --- waveform, spectrogram
    waveform(ax_w, tr, t0, t1)
    span = t1 - t0
    sp = spec_image(tr, t0, t1, scale="mel", fmin=30.0, fmax=min(16000.0, tr.sr / 2),
                    n_fft=int(2 ** round(math.log2((2048 if span <= 30 else 4096) * tr.sr / 48000))), n_rows=400)
    draw_spec(ax_s, sp, db_range=75.0)

    # --- attacks + beats
    pf = analysis.get("per_frame") or {}
    env = analysis.get("_onset_curve")  # (times, normalized values): fine curve, not saved in the JSON
    if env is not None:
        te, ve = env
        sel = (te >= t0) & (te <= t1)
        ax_o.fill_between(te[sel], 0, ve[sel], color="#90caf9", lw=0, alpha=0.9, zorder=2)
    for t, voice in marks.get("onsets") or []:
        if t0 <= t <= t1:
            ax_o.plot([t], [1.04], marker="v", ms=3.2, color=kind_color(voice) if voice else "#dddddd", zorder=5,
                      clip_on=False)
    ax_o.set_ylim(0, 1.08)
    ax_o.set_yticks([0, 0.5, 1])
    ax_o.set_ylabel("attack strength\n(0-1)")

    # --- levels
    lo = analysis.get("loudness") or {}
    ct = np.asarray(lo.get("curve_t") or [], dtype=float)
    if ct.size:
        mom = np.array([np.nan if v is None else v for v in lo.get("momentary_lufs") or []], dtype=float)
        sho = np.array([np.nan if v is None else v for v in lo.get("short_term_lufs") or []], dtype=float)
        ax_l.plot(ct - 0.2, mom, color="#ffffff", lw=1.5, label="momentary level (LUFS, 400 ms)", zorder=4)
        if np.isfinite(sho).any():
            ax_l.plot(ct - 1.5, sho, color="#ffffff", lw=1.0, ls="--", alpha=0.7, label="short term (LUFS, 3 s)", zorder=4)
    if pf.get("rms_db") is not None:
        tf = (np.arange(len(pf["rms_db"])) + 0.5) / tr.fps - tr.offset
        for key, col, lab in (("low", "#ef5350", "low 20-250 Hz"), ("mid", "#66bb6a", "mid 250 Hz-4 kHz"),
                              ("high", "#42a5f5", "high 4-20 kHz")):
            v = np.array([np.nan if x is None else x for x in pf[key]], dtype=float)
            ax_l.plot(tf, v, color=col, lw=0.9, alpha=0.95, label=f"{lab} (dBFS, per frame)", zorder=3)
    ax_l.set_ylim(-60, 0)
    ax_l.set_yticks([-60, -48, -36, -24, -12, 0])
    ax_l.set_ylabel("level (dB)")
    ax_l.legend(loc="lower left", ncol=5, fontsize=7.8, frameon=True, facecolor=BG, edgecolor="#555", labelcolor=FG)

    # --- chords per bar
    ax_c.set_ylim(0, 1)
    ax_c.set_yticks([])
    ax_c.set_ylabel("chords", rotation=0, ha="right", va="center", fontsize=8.5)
    for i, c in enumerate(marks.get("chords") or []):
        a, b = c.get("t0"), c.get("t1")
        if a is None or b is None or b < t0 or a > t1:
            continue
        conf = c.get("confidence") or 0.0
        ax_c.axvspan(max(a, t0), min(b, t1), color="#263238" if i % 2 else "#37474f", alpha=0.95, zorder=1)
        if (min(b, t1) - max(a, t0)) * px_per_s > 26:
            ax_c.text(0.5 * (max(a, t0) + min(b, t1)), 0.5, str(c.get("chord", "?")), fontsize=9.5 if zoom else 8.5,
                      va="center", ha="center", color="#ffffff" if conf >= 0.5 else "#9e9e9e", zorder=3, clip_on=True)

    time_axes(ax_sec, ax_c, [ax_ev, ax_w, ax_s, ax_o, ax_l], t0, t1, tr)
    for ax in (ax_w, ax_s, ax_o, ax_l):
        ax.grid(axis="x", which="major", color=GRID, lw=0.6, alpha=0.9, zorder=0)
    ax_l.grid(axis="y", color=GRID, lw=0.5, alpha=0.7, zorder=0)
    if zoom:
        frame_lines(ax_ev, t0, t1, tr, max_lines=260)
        frame_lines(ax_w, t0, t1, tr, max_lines=260)
    draw_guides([ax_w, ax_s, ax_o, ax_l], marks, t0, t1, bar_labels_ax=ax_o)
    hidden = draw_event_strip(ax_ev, marks, t0, t1, tr, px_per_s, detail="full" if zoom else "short",
                              line_axes=(ax_w, ax_s, ax_o), rows=4 if zoom else 3, fontsize=8.3 if zoom else 9.0)
    ax_ev.set_ylabel("events", rotation=0, ha="right", va="center", fontsize=8.5)
    draw_legend(fig, marks, t0, t1, short=not zoom,
                extra="triangles = detected attacks" if marks.get("onsets") else "")
    f0, f1 = tr.frame_of(t0), tr.frame_of(max(t0, t1 - 1e-6))
    fig.text(left, 0.99, title or f"soundtrack — {t0:.2f} s → {t1:.2f} s (frames {f0} → {f1})", fontsize=12.5,
             fontweight="bold", va="top")
    sub = analysis.get("_headline") or ""
    fig.text(right, 0.99, sub, fontsize=8.8, va="top", ha="right", color="#cfcfcf")
    fig.savefig(out, dpi=dpi)
    plt.close(fig)
    return hidden
