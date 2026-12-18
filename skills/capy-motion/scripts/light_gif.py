"""A light GIF: one palette per scene, and a pixel only changes when it really does (grain and compression noise stay still).
light_gif.py in.mp4 out.gif 720 12 10 2.75,5.05   (width, images/s, tolerance, times of the cuts in seconds)"""
import subprocess, sys
import numpy as np
from PIL import Image, ImageFile, GifImagePlugin  # GifImagePlugin registers the encoder
src, out, w, fps, tol, cuts = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5]), [float(c) for c in sys.argv[6].split(",")]
h = round(w * 9 / 16); h += h % 2
raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", src, "-vf", f"fps={fps},scale={w}:{h}:flags=lanczos", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
A = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3); T = np.arange(len(A)) / fps; seg = np.searchsorted(cuts, T + 1e-6, side="right")
W = np.array([0.9, 1.2, 0.7], np.float32); frames = []
for s in range(seg.max() + 1):
    F = A[seg == s]; mosaic = Image.fromarray(np.concatenate(F[:: max(1, len(F) // 7)], 0)); pal = mosaic.quantize(160, Image.MEDIANCUT, kmeans=1)
    P = np.array(pal.getpalette()[: 160 * 3] + [0] * 288, np.uint8)[:768]; P = np.resize(P, 768); ref = Image.new("P", (1, 1)); ref.putpalette(list(P[:480]) + list(P[:3]) * 96); held = None
    for f in F:
        q = np.asarray(Image.fromarray(f).quantize(palette=ref, dither=Image.NONE)).copy(); q[q >= 160] = 0
        if held is None: held, shown = f.astype(np.float32), q; out_i = q
        else:
            move = (np.abs(f - held) * W).max(-1) > tol; move &= q != shown; held = np.where(move[..., None], f, held); out_i = np.where(move, q, 255).astype(np.uint8); shown = np.where(move, q, shown)
        im = Image.fromarray(out_i.astype(np.uint8), "P"); im.putpalette(list(P[:480]) + [0] * 288); frames.append((im, out_i))
# written by hand, so that nothing is recomputed: each frame is the smallest rectangle that changes, 255 is transparent
with open(out, "wb") as fo:
    fo.write(b"GIF89a" + w.to_bytes(2, "little") + h.to_bytes(2, "little") + b"\x00\x00\x00" + b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"); t100 = 0
    for k, (im, a) in enumerate(frames):
        ys, xs = np.where(a != 255); box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1) if len(xs) else (0, 0, 1, 1); d = round((k + 1) * 100 / fps) - t100; t100 += d
        c = im.crop(tuple(int(v) for v in box)); c.encoderinfo = {"optimize": False}
        fo.write(b"\x21\xf9\x04" + bytes([4 | 1]) + d.to_bytes(2, "little") + b"\xff\x00"); x0, y0, x1, y1 = (int(v) for v in box)
        fo.write(b"\x2c" + x0.to_bytes(2, "little") + y0.to_bytes(2, "little") + (x1 - x0).to_bytes(2, "little") + (y1 - y0).to_bytes(2, "little") + b"\x87" + bytes(im.getpalette()[:768])); fo.write(b"\x08")
        ImageFile._save(c, fo, [ImageFile._Tile("gif", (0, 0) + c.size, 0, "P")]); fo.write(b"\x00")
    fo.write(b"\x3b")
print(len(frames), "frames")
