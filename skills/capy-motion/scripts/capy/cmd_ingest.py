"""`capy ingest`: fetches a video (URL or file), probes it and prepares the working folder."""
from __future__ import annotations

import html
import re
import shutil
from fractions import Fraction
from pathlib import Path

from .common import Workdir, die, place, ffmpeg, ffprobe_json, info, load_json, need, run, save_json, tc


def register(sub):
    p = sub.add_parser("ingest", help="downloads or copies a video, probes it, extracts the audio → meta.json")
    p.add_argument("source", help="URL (X, YouTube, Instagram, TikTok… anything yt-dlp can read) or path to a file")
    p.add_argument("-o", "--out", help="root folder of the analyses (default: ~/capy-motion/analyses, or $CAPY_HOME/analyses)")
    p.add_argument("--here", action="store_true", help="keeps the analysis in ./capy-motion/analyses of the current folder")
    p.add_argument("--name", help="name of the analysis folder (default: derived from the source)")
    p.add_argument("--workdir", help="exact analysis folder (takes precedence over --out/--name)")
    p.add_argument("--max-height", type=int, default=1080, help="maximum downloaded height (0 = no limit)")
    p.add_argument("--cookies-from-browser", help="browser whose cookies yt-dlp can read (videos that require a login)")
    p.add_argument("--force", action="store_true", help="downloads again even if the source is already there")
    p.set_defaults(func=cmd_ingest)


def _slug(text: str) -> str:
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:60] or "video"


def _is_url(s: str) -> bool:
    return bool(re.match(r"^https?://", s))


def _download(url: str, dest: Path, max_height: int, cookies: str | None) -> Path:
    need("yt-dlp")
    fmt = "bv*+ba/b" if not max_height else f"bv*[height<=?{max_height}]+ba/b[height<=?{max_height}]"
    cmd = ["yt-dlp", "--no-progress", "--no-update", "--no-playlist", "--write-info-json", "-f", fmt,
           "--merge-output-format", "mp4", "-o", str(dest / "source.%(ext)s")]
    if cookies:
        cmd += ["--cookies-from-browser", cookies]
    cmd.append(url)
    info(f"downloading: {url}")
    run(cmd)
    vids = [p for p in dest.iterdir() if p.stem == "source" and p.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov")]
    if not vids:
        die("yt-dlp produced no video file")
    return vids[0]


def _probe(path: Path) -> dict:
    data = ffprobe_json(path, "-show_format", "-show_streams")
    streams = data.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video" and s.get("disposition", {}).get("attached_pic", 0) == 0), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not v:
        die("no video track in this file")
    fmt = data.get("format", {})

    def frac(s):
        try:
            f = Fraction(s)
            return float(f) if f else 0.0
        except Exception:
            return 0.0

    avg, real = frac(v.get("avg_frame_rate", "0")), frac(v.get("r_frame_rate", "0"))
    fps = avg or real
    duration = float(v.get("duration") or fmt.get("duration") or 0)
    n_frames = int(v.get("nb_frames") or 0)
    if not n_frames:
        counted = ffprobe_json(path, "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets")
        n_frames = int((counted.get("streams") or [{}])[0].get("nb_read_packets") or round(duration * fps))
    rotation = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rotation = int(sd["rotation"])
    w, h = int(v["width"]), int(v["height"])
    if abs(rotation) in (90, 270):
        w, h = h, w
    video = {
        "codec": v.get("codec_name"), "profile": v.get("profile"), "width": w, "height": h,
        "aspect": f"{Fraction(w, h).numerator}:{Fraction(w, h).denominator}",
        "fps": round(fps, 5), "fps_rational": v.get("avg_frame_rate"), "r_frame_rate": v.get("r_frame_rate"),
        "n_frames": n_frames, "duration": round(duration, 4),
        "bitrate_kbps": round(float(v.get("bit_rate") or 0) / 1000, 1) or None,
        "pix_fmt": v.get("pix_fmt"), "color_space": v.get("color_space"), "color_transfer": v.get("color_transfer"),
        "color_primaries": v.get("color_primaries"), "color_range": v.get("color_range"), "rotation": rotation,
        "start_time": float(v.get("start_time") or 0),
    }
    audio = None
    if a:
        audio = {
            "codec": a.get("codec_name"), "profile": a.get("profile"), "sample_rate": int(a.get("sample_rate") or 0),
            "channels": int(a.get("channels") or 0), "channel_layout": a.get("channel_layout"),
            "bitrate_kbps": round(float(a.get("bit_rate") or 0) / 1000, 1) or None,
            "duration": round(float(a.get("duration") or fmt.get("duration") or 0), 4),
            "start_time": float(a.get("start_time") or 0),
        }
    container = {"format": fmt.get("format_name"), "duration": round(float(fmt.get("duration") or 0), 4),
                 "size_bytes": int(fmt.get("size") or 0), "bitrate_kbps": round(float(fmt.get("bit_rate") or 0) / 1000, 1)}
    return {"video": video, "audio": audio, "container": container}


def _frame_timing(path: Path, fps: float) -> dict:
    """Checks that the frame rate is constant (otherwise frame indices no longer equal time × frame rate)."""
    proc = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(path)])
    times = sorted(float(x.split(",")[0]) for x in proc.stdout.split() if x and x.split(",")[0] not in ("N/A", ""))
    if len(times) < 3:
        return {"vfr": False, "checked": False}
    deltas = [b - a for a, b in zip(times, times[1:])]
    mean = sum(deltas) / len(deltas)
    worst = max(abs(d - mean) for d in deltas)
    vfr = worst > 0.35 * mean
    return {"vfr": vfr, "checked": True, "first_pts": round(times[0], 5), "mean_frame_s": round(mean, 6),
            "max_deviation_s": round(worst, 6), "fps_from_pts": round(1.0 / mean, 4) if mean else None}


def cmd_ingest(args):
    src = args.source
    is_url = _is_url(src)
    if args.workdir:
        wd_path = Path(args.workdir)
    else:
        if args.name:
            name = _slug(args.name)
        elif is_url:
            m = re.search(r"(?:x|twitter)\.com/([^/]+)/status/(\d+)", src)
            name = _slug(f"{m.group(1)}-{m.group(2)}") if m else _slug(re.sub(r"^https?://(www\.)?", "", src))
        else:
            name = _slug(Path(src).stem)
        wd_path = (Path(args.out) if args.out else place("analyses", getattr(args, "here", False))) / name
    wd = Workdir(wd_path, create=True)
    sdir = wd.source_dir
    existing = [p for p in sdir.iterdir() if p.stem == "source" and p.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi")]

    if existing and not args.force:
        video_file = existing[0]
        info(f"source already present: {video_file.name} (—force to replace it)")
    elif is_url:
        video_file = _download(src, sdir, args.max_height, args.cookies_from_browser)
    else:
        local = Path(src).expanduser()
        if not local.is_file():
            die(f"file not found: {local}")
        video_file = sdir / f"source{local.suffix.lower()}"
        shutil.copy2(local, video_file)

    meta = _probe(video_file)
    timing = _frame_timing(video_file, meta["video"]["fps"])
    meta["video"]["timing"] = timing
    work_video = video_file
    if timing.get("vfr"):
        # variable frame rate: make a constant-frame-rate copy, on which index = time × frame rate
        fps = meta["video"]["fps"]
        cfr = sdir / "working_cfr.mp4"
        info(f"variable frame rate detected → constant-frame-rate copy ({fps} fps)")
        ffmpeg("-i", str(video_file), "-map", "0:v:0", "-map", "0:a?", "-fps_mode", "cfr", "-r", str(fps),
               "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "copy", str(cfr))
        work_video = cfr
        reprobe = _probe(cfr)
        meta["video"].update({k: reprobe["video"][k] for k in ("n_frames", "duration", "fps", "fps_rational")})
        meta["video"]["original_path"] = wd.rel(video_file)
    meta["video"]["path"] = wd.rel(work_video)

    transfer = (meta["video"].get("color_transfer") or "").lower()
    if transfer in ("smpte2084", "arib-std-b67"):
        meta["video"]["warning"] = "HDR source (PQ/HLG): the measured colors are not reliable sRGB values"

    # audio: 48 kHz stereo wav (level measurements) — the analyses resample on the fly
    if meta["audio"]:
        wav = wd.audio_dir / "audio.wav"
        ffmpeg("-i", str(video_file), "-map", "0:a:0", "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(wav))
        meta["audio"]["wav"] = wd.rel(wav)
        meta["audio"]["wav_sample_rate"] = 48000

    # platform metadata (title, post text, statistics): useful context to understand the intent
    platform = {}
    info_json = sdir / "source.info.json"
    if info_json.exists():
        try:
            j = load_json(info_json)
            for k in ("id", "title", "fulltitle", "description", "uploader", "uploader_id", "channel", "upload_date",
                      "timestamp", "duration", "view_count", "like_count", "repost_count", "comment_count", "tags",
                      "categories", "webpage_url", "extractor_key", "track", "artist", "album"):
                if j.get(k) not in (None, "", []):
                    platform[k] = html.unescape(j[k]) if isinstance(j[k], str) else j[k]
        except Exception:
            pass
    meta["platform"] = platform
    meta["source"] = src if is_url else str(Path(src).expanduser().resolve())
    save_json(wd.meta_path, meta)

    v = meta["video"]
    print(f"folder:  {wd.root}")
    print(f"video:   {v['width']}×{v['height']} ({v['aspect']}) · {v['fps']} fps · {v['n_frames']} frames · {tc(v['duration'])} · {v['codec']} {v.get('bitrate_kbps')} kb/s")
    if meta["audio"]:
        a = meta["audio"]
        print(f"audio:   {a['codec']} · {a['sample_rate']} Hz · {a['channels']} channels · {a.get('bitrate_kbps')} kb/s → {a['wav']}")
    else:
        print("audio:   no track")
    if platform.get("title"):
        print(f"title:   {platform['title'][:110]}")
    if timing.get("vfr"):
        print("note:    variable frame rate → analysis done on source/working_cfr.mp4")
    return 0
