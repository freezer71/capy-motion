# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["parakeet-mlx==0.8.0"]
# ///
"""Speech → text with word-by-word timestamps, locally (Parakeet TDT on MLX, Apple Silicon).

Launched by `capy transcribe`. Writes a raw JSON: text, words {w, t0, t1, conf}, sentences.
On music without voice, Parakeet usually returns an empty text: that is the intended behavior.
"""
import argparse
import json
import sys


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wav", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="mlx-community/parakeet-tdt-0.6b-v3")
    args = ap.parse_args()

    from huggingface_hub import try_to_load_from_cache
    from parakeet_mlx import from_pretrained

    if not isinstance(try_to_load_from_cache(args.model, "config.json"), str):
        log(f"transcribe: downloading the model {args.model} (≈ 2.5 GB) into the Hugging Face cache, only once…")
    else:
        log(f"transcribe: model {args.model} already in cache")
    model = from_pretrained(args.model)
    log("transcribe: recognizing…")
    try:
        result = model.transcribe(args.wav, chunk_duration=120.0, overlap_duration=15.0)
    except TypeError:
        result = model.transcribe(args.wav)
    words, sentences = [], []
    for s in getattr(result, "sentences", None) or []:
        sentences.append({"text": (getattr(s, "text", "") or "").strip(), "t0": round(float(s.start), 3), "t1": round(float(s.end), 3)})
        for tok in getattr(s, "tokens", None) or []:
            txt = getattr(tok, "text", "") or ""
            conf = getattr(tok, "confidence", None)
            start, end = float(tok.start), float(getattr(tok, "end", tok.start + getattr(tok, "duration", 0.0)))
            new_word = txt.startswith((" ", "▁")) or not words
            piece = txt.replace("▁", " ").strip()
            if not piece:
                continue
            if new_word and any(ch.isalnum() for ch in piece):
                words.append({"w": piece, "t0": round(start, 3), "t1": round(end, 3), "_c": [conf] if conf is not None else []})
            elif words:  # continuation of the current word, or punctuation attached to the previous word
                words[-1]["w"] += piece
                words[-1]["t1"] = round(end, 3)
                if conf is not None:
                    words[-1]["_c"].append(conf)
            else:
                words.append({"w": piece, "t0": round(start, 3), "t1": round(end, 3), "_c": [conf] if conf is not None else []})
    for w in words:
        c = w.pop("_c")
        w["conf"] = round(float(sum(c) / len(c)), 3) if c else None
    out = {"engine": "parakeet-mlx", "model": args.model, "text": (getattr(result, "text", "") or "").strip(),
           "words": words, "sentences": sentences}
    json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(f"transcribe: {len(words)} word(s)")


if __name__ == "__main__":
    main()
