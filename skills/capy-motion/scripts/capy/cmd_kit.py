"""`capy kit` and `capy cutout`: the resources of the product a video is transposed for.

Transposing a video for another product starts with knowing what this product already has: brand animations,
sample photos, fonts, colors, demo numbers. These resources are in the project folder, rarely on the public
site (which serves only reduced versions of them). `capy kit` takes their inventory and says where each one is
used, because that is where its role can be read. `capy cutout` cuts out an animation shot on a plain background.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from .common import die, hex_of, info, make_sheet, save_image, save_json

FORMAT = "vre.kit/1"
SKIP_DIRS = {"node_modules", "dist", "build", "out", "coverage", "__pycache__", "venv", "vendor", "target", "tmp", "temp"}
ANIM = {".mp4", ".webm", ".mov", ".m4v", ".gif", ".apng"}
OTHER_ANIM = {".lottie", ".riv"}
IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".svg"}
FONT = {".ttf", ".otf", ".woff", ".woff2"}
CODE = {".tsx", ".ts", ".jsx", ".js", ".mjs", ".vue", ".svelte", ".astro", ".html", ".css", ".scss", ".md", ".mdx", ".sh", ".py", ".php", ".rb", ".swift", ".kt", ".dart"}
PRODUCT = {".tsx", ".jsx", ".vue", ".svelte", ".astro", ".html", ".ts", ".js", ".mjs", ".swift", ".kt", ".dart", ".php", ".rb"}
VARIANT = re.compile(r"(-fixe|-poster|-still|-thumb|-preview|@[23]x|[-_]\d{3,4}(x\d{3,4})?|[-_](sm|md|lg|xl|small|large|mobile|desktop))$", re.I)


def register(sub):
    p = sub.add_parser("kit", help="inventory of a product's resources (animations, images, fonts, colors, and where each one is used) → INVENTORY.md, sheets")
    p.add_argument("folder", help="folder of the project or of the brand kit (the repository, not only the public site)")
    p.add_argument("-o", "--out", required=True, help="output folder")
    p.add_argument("--copy", action="store_true", help="also copies the best version of each resource into <output>/resources/")
    p.add_argument("--max", type=int, default=600, help="maximum number of media files examined (default: 600)")
    p.set_defaults(func=cmd_kit)
    p = sub.add_parser("cutout", help="cuts out an animation or an image shot on a plain background → transparent PNG sequence and check sheet")
    p.add_argument("source", help="video or image on a plain background")
    p.add_argument("-o", "--out", required=True, help="output folder (one frame per file: 000.png, 001.png, …)")
    p.add_argument("--height", type=int, help="working height in pixels (default: that of the source)")
    p.add_argument("--outline", help="color of an outline around the silhouette, \"#f7edd8\" (default: none). Useful when the line of the drawing gets lost on the destination background")
    p.add_argument("--outline-px", type=float, help="thickness of the outline in pixels (default: 0.65%% of the height)")
    p.add_argument("--keep-last", action="store_true", help="keeps the last frame even if it repeats the first one (loop)")
    p.set_defaults(func=cmd_cutout)


# ---------------------------------------------------------------- reading a file

def _probe(path: Path):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=codec_name,pix_fmt,width,height,r_frame_rate,nb_frames,duration:stream_tags=alpha_mode:format=duration", "-of", "json", str(path)],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=30)
        d = json.loads(r.stdout or b"{}")
        st = (d.get("streams") or [{}])[0]
    except Exception:
        return {}
    if not st.get("width"):
        return {}
    num, _, den = (st.get("r_frame_rate") or "0/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    dur = st.get("duration") or (d.get("format") or {}).get("duration")
    dur = float(dur) if dur not in (None, "N/A") else None
    nb = st.get("nb_frames")
    nb = int(nb) if nb and str(nb).isdigit() else (int(round(dur * fps)) if dur and fps else None)
    pix = st.get("pix_fmt") or ""
    alpha = "yes" if ("a" in pix.replace("gray", "").replace("pal8", "") and pix.startswith(("yuva", "rgba", "bgra", "argb", "abgr", "gbrap", "ya"))) or (st.get("tags") or {}).get("alpha_mode") == "1" \
        else "to check" if st.get("codec_name") in ("hevc", "prores", "png", "gif", "qtrle") else "no"
    return {"width": st["width"], "height": st["height"], "fps": round(fps, 2) or None, "images": nb, "duration_s": None if dur is None else round(dur, 2),
            "codec": st.get("codec_name"), "transparency": alpha}


def _flat_bg(img):
    """Background color if the border of the image is plain, otherwise None. `img`: BGR or BGRA."""
    import numpy as np

    if img is None or img.ndim < 3:
        return None
    if img.shape[2] == 4 and (img[..., 3] < 250).mean() > 0.02:
        return None
    h, w = img.shape[:2]
    b = max(2, min(h, w) // 40)
    ring = np.concatenate([img[:b, :, :3].reshape(-1, 3), img[-b:, :, :3].reshape(-1, 3), img[:, :b, :3].reshape(-1, 3), img[:, -b:, :3].reshape(-1, 3)]).astype(np.float32)
    med = np.median(ring, axis=0)
    if (np.linalg.norm(ring - med, axis=1) < 28).mean() < 0.9:
        return None
    return hex_of(tuple(int(round(x)) for x in med[::-1]))


def _hex_dist(a, b):
    from .common import rgb_of_hex

    return sum((x - y) ** 2 for x, y in zip(rgb_of_hex(a), rgb_of_hex(b))) ** 0.5


def _first_frames(path: Path, k=4):
    import cv2

    cap = cv2.VideoCapture(str(path))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    out = []
    for i in ([0] if n < 2 else [int(j * (n - 1) / k) for j in range(k)]):
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, im = cap.read()
        if ok:
            out.append(im)
    cap.release()
    return out


def _image_info(path: Path):
    import cv2
    import numpy as np

    if path.suffix.lower() == ".svg":
        m = re.search(r'viewBox="[\d.\-]+ [\d.\-]+ ([\d.]+) ([\d.]+)"', path.read_text(encoding="utf-8", errors="ignore")[:4000])
        return ({"width": round(float(m.group(1))), "height": round(float(m.group(2)))} if m else {}) | {"transparency": "yes (vector)"}, None
    try:
        from PIL import Image

        with Image.open(path) as im:
            im.load()
            rgba = np.array(im.convert("RGBA"))
    except Exception:
        return {}, None
    bgra = cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA)
    alpha = bool((rgba[..., 3] < 250).mean() > 0.005)
    info_ = {"width": int(rgba.shape[1]), "height": int(rgba.shape[0]), "transparency": "yes" if alpha else "no"}
    fb = None if alpha else _flat_bg(bgra)
    if fb:
        info_["plain_background"] = fb
    return info_, bgra


def _thumb(bgra, size=220, bg=(128, 128, 128)):
    import cv2
    import numpy as np

    if bgra.shape[2] == 4:
        a = bgra[..., 3:].astype(np.float32) / 255
        bgra = (bgra[..., :3].astype(np.float32) * a + np.array(bg, np.float32) * (1 - a)).astype(np.uint8)
    h, w = bgra.shape[:2]
    s = size / max(h, w)
    im = cv2.resize(bgra, (max(1, round(w * s)), max(1, round(h * s))), interpolation=cv2.INTER_AREA)
    cell = np.full((size, size, 3), bg, np.uint8)
    y, x = (size - im.shape[0]) // 2, (size - im.shape[1]) // 2
    cell[y:y + im.shape[0], x:x + im.shape[1]] = im
    return cell


# ---------------------------------------------------------------- inventory

def _walk(root: Path):
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if d not in SKIP_DIRS and not d.startswith("."))
        for f in sorted(fn):
            if not f.startswith("."):
                yield Path(dp) / f


def _key(path: Path):
    stem = path.stem
    while True:
        new = VARIANT.sub("", stem)
        if new == stem or not new:
            return stem.lower()
        stem = new


def cmd_kit(args):
    import numpy as np

    root = Path(args.folder).expanduser().resolve()
    if not root.is_dir():
        die(f"folder not found: {root}")
    out = Path(args.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    media, fonts, code, others = [], [], [], []
    for p in _walk(root):
        ext = p.suffix.lower()
        if out.resolve() in p.resolve().parents:
            continue
        if ext in ANIM or ext in IMAGE:
            media.append(p)
        elif ext in OTHER_ANIM:
            others.append(p)
        elif ext in FONT:
            fonts.append(p)
        elif ext in CODE and p.stat().st_size < 400_000 and not re.search(r"\.(test|spec|stories)\.", p.name):
            code.append(p)
    total = len(media)
    if total > args.max:
        # the largest first: working sources weigh more than thumbnails
        media = sorted(media, key=lambda p: -p.stat().st_size)[:args.max]
        info(f"{total} media files found, {args.max} examined (the heaviest) — `--max` to see more")
    info(f"examining {len(media)} media files…")
    groups = {}
    thumbs = {}
    for p in media:
        rel = str(p.relative_to(root))
        ext = p.suffix.lower()
        item = {"path": rel, "bytes": p.stat().st_size, "kind": "animation" if ext in ANIM else "image"}
        if ext in ANIM:
            pr = _probe(p)
            if not pr:
                continue
            item.update(pr)
            if (pr.get("images") or 2) <= 1:
                item["kind"] = "image"
            elif pr["transparency"] != "yes":
                # a background to cut out stays plain and the same color throughout; a finished video that opens on a flat does not
                bgs = [_flat_bg(f) for f in _first_frames(p, 4)]
                if bgs and all(bgs) and max(_hex_dist(bgs[0], b) for b in bgs) < 40:
                    item["plain_background"] = bgs[0]
        else:
            ii, bgra = _image_info(p)
            if not ii:
                continue
            item.update(ii)
            if bgra is not None:
                thumbs[rel] = _thumb(bgra)
        groups.setdefault(_key(p), []).append(item)

    def score(it):
        return (it.get("width") or 0) * (it.get("height") or 0) * (1 + (it.get("fps") or 0) / 24) if it["kind"] == "animation" else (it.get("width") or 0) * (it.get("height") or 0)

    # ---- where each resource is used
    keys = sorted((k for k in groups if len(k) >= 4), key=len, reverse=True)
    found = {k: {} for k in groups}
    per_file = {}
    if keys:
        # the name must be cited as a file or a value (in quotes, in a path, followed by an extension), not as a word of the sentence
        rx = re.compile(r"(?:(?<=[/\"'`(=\s])|^)(" + "|".join(re.escape(k) for k in keys) + r")(?=[\w@-]*\.(?:mp4|webm|mov|m4v|gif|png|webp|jpe?g|svg|avif)\b|[\"'`)])", re.I)
        says = re.compile(r"[\"'`]([^\"'`]*\s[^\"'`]*)[\"'`]")
        for cf in code[:4000]:
            try:
                lines = cf.read_text(encoding="utf-8", errors="ignore").splitlines()
            except Exception:
                continue
            rel = str(cf.relative_to(root))
            for n, line in enumerate(lines, 1):
                if len(line) > 2000:
                    continue
                hits = {m.group(1).lower() for m in rx.finditer(line)}
                if not hits:
                    continue
                # the most telling line of the file: the one that carries a sentence (label, line of dialogue, comment), not a size
                talk = max((len(x) for x in says.findall(line)), default=0) + (25 if re.search(r"(^\s*(#|//|\*|<!--))|\s(//|#)\s", line) else 0)
                for k in hits:
                    per_file.setdefault(rel, set()).add(k)
                    if len(found[k]) < 12 or rel in found[k]:
                        if rel not in found[k] or talk > found[k][rel]["relevance"]:
                            found[k][rel] = {"file": rel, "line": n, "text": re.sub(r"\s+", " ", line).strip()[:220], "relevance": talk}
    # the product code first: it is what tells the role; then the most telling lines
    usage = {k: [{kk: u[kk] for kk in ("file", "line", "text")}
                 for u in sorted(v.values(), key=lambda u: (Path(u["file"]).suffix.lower() not in PRODUCT, -u["relevance"]))[:4]] for k, v in found.items()}
    # ---- declared colors and fonts
    colors, families = [], []
    for cf in code:
        if cf.suffix.lower() in (".css", ".scss"):
            txt = cf.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{3,8}|(?:rgb|rgba|hsl|hsla|oklch|oklab|lab|lch)\([^)]*\))", txt):
                if not any(c["name"] == m.group(1) for c in colors) and len(colors) < 60:
                    colors.append({"name": m.group(1), "value": m.group(2), "file": str(cf.relative_to(root))})
            for m in re.finditer(r"font-family\s*:\s*([^;}{]+)", txt):
                v = re.sub(r"\s+", " ", m.group(1)).strip()
                if v and "var(" not in v and v not in families and len(families) < 12:
                    families.append(v)
        elif cf.suffix.lower() in (".tsx", ".ts", ".jsx", ".js", ".mjs"):
            txt = cf.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r"import\s*\{([^}]+)\}\s*from\s*[\"']next/font/google[\"']", txt):
                for name in m.group(1).split(","):
                    v = name.strip().replace("_", " ") + " (next/font/google)"
                    if name.strip() and v not in families:
                        families.append(v)
    # ---- formatting
    res = []
    for k, items in groups.items():
        best = max(items, key=score)
        res.append({"name": k, "kind": "animation" if any(i["kind"] == "animation" for i in items) else "image", "best_source": best["path"],
                    "versions": sorted(items, key=score, reverse=True), "used_in": usage.get(k) or []})
    res.sort(key=lambda r: (r["kind"] != "animation", r["name"]))
    anims = [r for r in res if r["kind"] == "animation"]
    images = [r for r in res if r["kind"] == "image"]
    ranked = sorted(per_file.items(), key=lambda kv: -len(kv[1]))
    first = [x for x in ranked if Path(x[0]).suffix.lower() in PRODUCT][:8]
    docs = [x for x in ranked if Path(x[0]).suffix.lower() not in PRODUCT][:6]
    inv = {"format": FORMAT, "folder": str(root), "animations": anims, "images": images, "other_animations": [str(p.relative_to(root)) for p in others],
           "fonts": {"files": [str(p.relative_to(root)) for p in fonts], "declared_families": families}, "colors": colors,
           "read_first": [{"file": f, "cited_resources": len(ks)} for f, ks in first],
           "documents_and_scripts": [{"file": f, "cited_resources": len(ks)} for f, ks in docs], "media_files_found": total, "media_files_examined": len(media)}
    save_json(out / "inventory.json", inv)
    # ---- sheets
    made = []
    tiles, labels = [], []
    for r in anims[:48]:
        b = next(i for i in r["versions"] if i["path"] == r["best_source"])
        fr = _first_frames(root / b["path"], 4)
        if not fr:
            continue
        row = np.hstack([_thumb(f, 180) for f in fr] + [np.full((180, 180, 3), 128, np.uint8)] * (4 - len(fr)))
        tiles.append(row)
        labels.append(f"{r['name']} · {b.get('width')}×{b.get('height')} · {b.get('fps') or '?'} fps · {b.get('duration_s') or '?'} s")
    if tiles:
        save_image(out / "sheet-animations.png", make_sheet(tiles, labels, cols=2, title="Animations (four moments of each)"))
        made.append("sheet-animations.png")
    tiles, labels = [], []
    for r in images[:96]:
        t = thumbs.get(r["best_source"])
        if t is not None:
            b = next(i for i in r["versions"] if i["path"] == r["best_source"])
            tiles.append(t)
            labels.append(f"{r['name'][:22]} {b.get('width')}×{b.get('height')}")
    if tiles:
        save_image(out / "sheet-images.png", make_sheet(tiles, labels, cols=8, title="Images"))
        made.append("sheet-images.png")
    if args.copy:
        dst = out / "resources"
        size = 0
        for r in res:
            src = root / r["best_source"]
            size += src.stat().st_size
            if size > 800e6:
                info("copy stopped at 800 MB")
                break
            (dst / r["best_source"]).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dst / r["best_source"])
        for p in fonts:
            (dst / p.relative_to(root)).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(p, dst / p.relative_to(root))
    (out / "INVENTORY.md").write_text(_inventory_md(inv, made, args.copy), encoding="utf-8")
    print(f"inventory of {root.name} → {out}")
    print(f"  {len(anims)} animations, {len(images)} images, {len(fonts)} font files, {len(colors)} declared colors")
    todo = [r["name"] for r in anims if any(v.get("plain_background") for v in r["versions"] if v["path"] == r["best_source"])]
    if todo:
        print(f"  {len(todo)} animations on a plain background to cut out with `capy cutout`: {', '.join(todo[:8])}" + (" …" if len(todo) > 8 else ""))
    return 0


def _dims(b):
    s = f"{b.get('width')} × {b.get('height')}" if b.get("width") else "—"
    if b.get("fps"):
        s += f", {b['fps']:g} fps"
    if b.get("duration_s"):
        s += f", {b['duration_s']:g} s"
    return s


def _inventory_md(inv, sheets, copied):
    L = [f"# Resource inventory — {Path(inv['folder']).name}", "",
         f"{len(inv['animations'])} animations, {len(inv['images'])} images, {len(inv['fonts']['files'])} font files, {len(inv['colors'])} declared colors "
         f"({inv['media_files_examined']} media files examined of {inv['media_files_found']}).", "",
         "A resource that exists in several versions (source, reduced web version, still image) is grouped under a single name; the \"best source\" is the largest. "
         "For a video, always start from it: the site versions are reduced and often at a divided frame rate.", ""]
    if sheets:
        L += ["Sheets: " + ", ".join(f"`{s}`" for s in sheets) + ". **Look at them**: the name of a file does not say what the animation does.", ""]
    if inv["read_first"]:
        L += ["## Read first", "", "The project files that cite the most resources. That is where the **role** of each one can be read, and where the sample texts "
              "and numbers that the product shows itself are found.", ""]
        L += [f"- `{x['file']}` ({x['cited_resources']} resources cited)" for x in inv["read_first"]] + [""]
    if inv.get("documents_and_scripts"):
        L += ["Documents and production scripts that talk about them (often the best description of what each animation shows, and of how the product cuts it out):", ""]
        L += [f"- `{x['file']}` ({x['cited_resources']} resources cited)" for x in inv["documents_and_scripts"]] + [""]
    if inv["animations"]:
        L += ["## Animations", "", "| Name | Best source | Size, frame rate, duration | Transparency | Other versions | Used in |", "|---|---|---|---|---|---|"]
        for r in inv["animations"]:
            b = next(i for i in r["versions"] if i["path"] == r["best_source"])
            tr = b.get("transparency") or "—"
            if b.get("plain_background"):
                tr = f"no — plain background `{b['plain_background']}`, to cut out (`capy cutout`)"
            others = "; ".join(f"`{v['path']}` ({_dims(v)}" + (", transparent" if v.get("transparency") == "yes" else "") + ")" for v in r["versions"] if v["path"] != r["best_source"])
            use = "; ".join(f"`{u['file']}:{u['line']}`" for u in r["used_in"][:3]) or "—"
            L.append(f"| {r['name']} | `{r['best_source']}` | {_dims(b)} | {tr} | {others[:300] or '—'} | {use} |")
        L += [""]
        quoted = [(r["name"], u) for r in inv["animations"] for u in r["used_in"][:1]]
        if quoted:
            L += ["What the project says about them (the most telling line that cites each one):", ""] + [f"- **{n}** — `{u['file']}:{u['line']}`: `{u['text'][:160]}`" for n, u in quoted[:40]] + [""]
    if inv["other_animations"]:
        L += ["Other animation formats (not examined): " + ", ".join(f"`{x}`" for x in inv["other_animations"][:20]) + ".", ""]
    if inv["images"]:
        L += ["## Images", "", "| Name | Best source | Size | Transparency | Used in |", "|---|---|---|---|---|"]
        for r in inv["images"][:160]:
            b = next(i for i in r["versions"] if i["path"] == r["best_source"])
            tr = (b.get("transparency") or "—") + (f" — plain background `{b['plain_background']}`" if b.get("plain_background") else "")
            use = "; ".join(f"`{u['file']}:{u['line']}`" for u in r["used_in"][:2]) or "—"
            L.append(f"| {r['name']} | `{r['best_source']}` | {_dims(b)} | {tr} | {use} |")
        if len(inv["images"]) > 160:
            L.append(f"| … | {len(inv['images']) - 160} more in `inventory.json` | | | |")
        L += [""]
    L += ["## Fonts", ""]
    L += [f"- declared: {x}" for x in inv["fonts"]["declared_families"]] + [f"- file: `{x}`" for x in inv["fonts"]["files"][:30]]
    if not inv["fonts"]["declared_families"] and not inv["fonts"]["files"]:
        L += ["No font found in the folder: ask for it, or survey it on the site."]
    L += ["", "## Declared colors", ""]
    L += ([f"- `{c['name']}`: `{c['value']}` ({c['file']})" for c in inv["colors"]] or ["No color variable found in the style sheets."])
    L += ["", "## What the inventory does not say", "",
          "- **The role of each resource.** Open the files under \"Read first\": a character, an illustration or a photo almost always has a precise place in the product's story.",
          "- **The sample texts and numbers.** They are in those same files. Everything the video asserts must come from them.",
          "- **What is missing.** If a step of the product has no resource, note it in the scenario rather than putting in the illustration of something else."]
    if copied:
        L += ["", "The best version of each resource is copied into `resources/`, at its original path."]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- cutout

def _alpha(im, bg):
    import cv2
    import numpy as np

    f = im.astype(np.float32)
    d = np.linalg.norm(f - bg, axis=2)
    a = np.clip((d - 70) / 50, 0, 1)
    hsv_bg = cv2.cvtColor(np.uint8([[bg]]), cv2.COLOR_BGR2HSV)[0, 0].astype(np.float32)
    if hsv_bg[1] > 110 and hsv_bg[2] > 80:
        # saturated background: what keeps its hue stays background, even slightly lighter or darker (gradient, compression noise)
        hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV).astype(np.float32)
        dh = np.abs(hsv[..., 0] - hsv_bg[0])
        dh = np.minimum(dh, 180 - dh) * 2
        same = np.clip(1 - dh / 30, 0, 1) * np.clip((hsv[..., 1] / 255 - 0.4) / 0.2, 0, 1) * np.clip((hsv[..., 2] / 255 - 0.2) / 0.15, 0, 1)
        a = a * (1 - same)
    return a


def cut_frame(im, outline=None, outline_px=None):
    """BGR on a plain background → cut-out BGRA. The background is read on the border of the image."""
    import cv2
    import numpy as np

    h, w = im.shape[:2]
    b = max(4, h // 60)
    ring = np.concatenate([im[:b].reshape(-1, 3), im[-b:].reshape(-1, 3), im[:, :b].reshape(-1, 3), im[:, -b:].reshape(-1, 3)]).astype(np.float32)
    bg = np.median(ring, axis=0)
    a = _alpha(im, bg)
    a = cv2.erode(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    a = cv2.GaussianBlur(a, (0, 0), 0.7)
    n, lab, st, _ = cv2.connectedComponentsWithStats((a > 0.5).astype(np.uint8), 8)
    keep = np.zeros(n, bool)
    keep[1:] = st[1:, cv2.CC_STAT_AREA] >= max(12, h * w // 14000)  # compression crumbs
    a = a * cv2.dilate(keep[lab].astype(np.float32), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    f = im.astype(np.float32)
    order = np.argsort(bg)
    if bg[order[2]] - bg[order[1]] > 60:
        # a single color dominates the background: on the edge, it does not exceed the stronger of the other two
        c = order[2]
        edge = (a > 0.02) & (a < 0.98)
        f[..., c] = np.where(edge, np.minimum(f[..., c], np.maximum(f[..., order[0]], f[..., order[1]])), f[..., c])
    alpha = a
    if outline:
        from .common import rgb_of_hex

        col = np.array(rgb_of_hex(outline)[::-1], np.float32)
        r = max(1, int(round(outline_px if outline_px else 0.0065 * h)))
        rim = cv2.GaussianBlur(cv2.dilate((a > 0.5).astype(np.float32), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))), (0, 0), 0.9)
        f = f * a[..., None] + col * (1 - a[..., None])
        alpha = np.maximum(a, rim)
    return np.dstack([np.clip(f, 0, 255), alpha * 255]).astype(np.uint8), hex_of(tuple(int(round(x)) for x in bg[::-1]))


def cmd_cutout(args):
    import cv2
    import numpy as np

    src = Path(args.source).expanduser()
    if not src.is_file():
        die(f"file not found: {src}")
    out = Path(args.out).expanduser()
    frames, fps = [], None
    if src.suffix.lower() in ANIM:
        cap = cv2.VideoCapture(str(src))
        fps = cap.get(cv2.CAP_PROP_FPS) or None
        while True:
            ok, im = cap.read()
            if not ok:
                break
            frames.append(im)
        cap.release()
    else:
        im = cv2.imread(str(src), cv2.IMREAD_COLOR)
        if im is not None:
            frames = [im]
    if not frames:
        die(f"nothing to read in {src}")
    if _flat_bg(frames[0]) is None:
        die("the border of the first frame is not plain: this is not a background to cut out (or the subject touches the edges)")
    loop = False
    if len(frames) > 8:
        sm = [cv2.resize(f, (160, 160), interpolation=cv2.INTER_AREA).astype(np.int16) for f in frames]
        back = float(np.abs(sm[0] - sm[-1]).mean())
        away = max(float(np.abs(sm[0] - sm[len(sm) * j // 4]).mean()) for j in (1, 2, 3))
        step = float(np.median([np.abs(sm[i] - sm[i - 1]).mean() for i in range(1, len(sm))]))
        # loop: the animation moves away from its first frame then comes back to it, and the last frame repeats it within one step
        loop = back < 0.8 * away and back <= max(2.5 * step, 4.0)
    if loop and not args.keep_last:
        frames = frames[:-1]
    res, bgs = [], []
    for im in frames:
        if args.height and args.height != im.shape[0]:
            s = args.height / im.shape[0]
            im = cv2.resize(im, (round(im.shape[1] * s), args.height), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LANCZOS4)
        r, bg = cut_frame(im, args.outline, args.outline_px)
        res.append(r)
        bgs.append(bg)
    union = np.max([r[..., 3] for r in res], axis=0) > 8
    if not union.any():
        die("everything was removed: the subject has the color of the background")
    ys, xs = np.where(union)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    out.mkdir(parents=True, exist_ok=True)
    for i, r in enumerate(res):
        cv2.imwrite(str(out / f"{i:03d}.png"), r[y0:y1, x0:x1])
    for old in out.glob("[0-9][0-9][0-9].png"):
        if int(old.stem) >= len(res):  # leftover from a previous, longer cutout
            old.unlink()
    # check sheet: the edge is judged on a dark background and on a light background
    pick = sorted({int(j * (len(res) - 1) / 3) for j in range(4)}) if len(res) > 1 else [0]
    tiles = []
    for bgc in ((30, 30, 30), (235, 235, 235)):
        tiles += [_thumb(res[i][y0:y1, x0:x1], 300, bgc) for i in pick]
    save_image(out / "check.png", make_sheet(tiles, [f"frame {i}" for i in pick] * 2, cols=len(pick), title="Cutout — check the edge on a dark background and on a light background"))
    meta = {"source": str(src), "images": len(res), "fps": None if fps is None else round(fps, 3), "width": int(x1 - x0), "height": int(y1 - y0),
            "loop": bool(loop), "removed_background": max(set(bgs), key=bgs.count), "outline": args.outline}
    save_json(out / "cutout.json", meta)
    print(f"cutout of {src.name} → {out}")
    print(f"  {len(res)} frames {meta['width']} × {meta['height']}" + (f" at {fps:g} fps" if fps else "") + (" · loop (last frame removed: it repeats the first one)" if loop and not args.keep_last else "")
          + f" · background {meta['removed_background']} removed · check: {out / 'check.png'}")
    return 0
