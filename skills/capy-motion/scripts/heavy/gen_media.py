# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#   "torch>=2.4",
#   "diffusers>=0.30",
#   "transformers>=4.44",
#   "accelerate>=0.33",
#   "safetensors>=0.4",
#   "pillow>=10.4",
# ]
# ///
"""Substitute media generated locally, from descriptions (never from the pixels of the original).

Input: a JSON `{"items": [{"id": "lotus", "prompt": "…", "width": 768, "height": 432, "seed": 1}, …]}`.
Output: one image per entry in the given folder, plus `index.json`.

Default model: a fast diffusion model (a few steps), downloaded once into the Hugging Face cache.
Runs on a Mac's GPU (MPS), on CUDA, or failing that on the CPU (slow).
"""
import argparse
import json
import sys
import time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--model", default="SimianLuo/LCM_Dreamshaper_v7")
    ap.add_argument("--steps", type=int, default=6)
    ap.add_argument("--guidance", type=float, default=8.0)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--float32", action="store_true", help="full precision (slower; try it if the images come out black)")
    args = ap.parse_args()

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    items = spec["items"] if isinstance(spec, dict) else spec
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    todo = [it for it in items if args.force or not (out / f"{it['id']}.jpg").exists()]
    if not todo:
        print("all images already exist (--force to redo them)")
        return 0

    import torch
    from diffusers import DiffusionPipeline

    device = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    print(f"model {args.model} (downloaded on first use) · running on {device}", file=sys.stderr, flush=True)
    # half precision on GPU: half the memory and much faster (measured: 270 s per image at
    # full precision on a 16 GB Mac that was short of memory); attention slicing to avoid peaks
    dtype = torch.float32 if (device == "cpu" or args.float32) else torch.float16
    pipe = DiffusionPipeline.from_pretrained(args.model, torch_dtype=dtype, safety_checker=None, requires_safety_checker=False)
    pipe = pipe.to(device)
    pipe.enable_attention_slicing()
    pipe.set_progress_bar_config(disable=True)
    style = spec.get("style", "") if isinstance(spec, dict) else ""
    negative = spec.get("negative", "text, watermark, logo, caption, deformed, low quality") if isinstance(spec, dict) else None
    index = [{"id": it["id"], "file": f"{it['id']}.jpg", "width": int(it.get("width", 768)), "height": int(it.get("height", 432)), "prompt": it["prompt"]}
             for it in items if it not in todo]
    for k, it in enumerate(todo, 1):
        w, h = int(it.get("width", 768)) // 8 * 8, int(it.get("height", 432)) // 8 * 8
        gen = torch.Generator(device="cpu").manual_seed(int(it.get("seed", 1000 + k)))
        t0 = time.time()
        kwargs = dict(prompt=(it["prompt"] + (", " + style if style else "")), width=w, height=h, num_inference_steps=args.steps,
                      guidance_scale=args.guidance, generator=gen)
        try:
            img = pipe(negative_prompt=it.get("negative", negative), **kwargs).images[0]
        except TypeError:  # some fast pipelines do not accept a negative prompt
            img = pipe(**kwargs).images[0]
        path = out / f"{it['id']}.jpg"
        img.save(path, quality=92)
        index.append({"id": it["id"], "file": path.name, "width": w, "height": h, "prompt": it["prompt"]})
        print(f"  {k}/{len(todo)}  {path.name}  {time.time() - t0:.1f}s", file=sys.stderr, flush=True)
    (out / "index.json").write_text(json.dumps({"model": args.model, "items": index}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(index)} image(s) in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
