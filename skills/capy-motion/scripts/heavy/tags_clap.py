# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#   "torch>=2.4",
#   "transformers>=4.44,<6",
#   "soundfile>=0.12",
#   "numpy>=1.26",
#   "soxr>=0.5",
# ]
# ///
"""Local semantic tagging of a soundtrack with CLAP (zero-shot): words for what cannot be heard.

Launched by `capy tags` (isolated environment, installed on first use). The model compares the audio to sentences
in English; each group of tags (genre, mood, instruments, voice, sound effects) is ranked separately.
The probabilities are RELATIVE to the proposed list: the best tag of a list is not necessarily right.
"""
import argparse
import json
import sys

GENRES = [
    ("drum and bass music", "drum and bass"), ("jungle breakbeat music", "jungle / breakbeat"), ("dubstep music", "dubstep"),
    ("trap music", "trap"), ("hip hop beat", "hip-hop"), ("house music", "house"), ("techno music", "techno"),
    ("synthwave music", "synthwave"), ("lo-fi chill music", "lo-fi"), ("ambient music", "ambient"),
    ("cinematic orchestral music", "cinematic orchestral"), ("rock music", "rock"), ("pop music", "pop"),
    ("funk music", "funk"), ("jazz music", "jazz"), ("classical piano music", "classical piano"),
    ("acoustic folk music", "acoustic folk"), ("upbeat corporate music", "upbeat corporate music"),
    ("future bass music", "future bass"), ("electronic dance music", "EDM"), ("phonk music", "phonk"),
    ("UK garage music", "UK garage"), ("glitch hop music", "glitch hop"),
]
MOODS = [
    ("energetic music", "energetic"), ("dark music", "dark"), ("uplifting music", "uplifting"),
    ("tense suspenseful music", "tense"), ("calm relaxing music", "calm"), ("playful fun music", "playful"),
    ("aggressive music", "aggressive"), ("dreamy music", "dreamy"), ("epic music", "epic"),
    ("sad melancholic music", "melancholic"), ("happy music", "happy"), ("futuristic technological music", "futuristic"),
    ("mysterious music", "mysterious"), ("driving music", "driving"),
]
INSTRUMENTS = [
    ("deep sub bass", "deep sub-bass"), ("808 bass", "808 bass"), ("distorted synth bass", "distorted synth bass"),
    ("drum machine", "drum machine"), ("fast breakbeat drums", "fast breakbeat drums"),
    ("acoustic drum kit", "acoustic drum kit"), ("synth pad", "synth pad"), ("synth lead", "synth lead"),
    ("piano", "piano"), ("electric guitar", "electric guitar"), ("acoustic guitar", "acoustic guitar"),
    ("string section", "strings"), ("brass section", "brass"), ("singing vocals", "singing"),
    ("chopped vocal samples", "chopped vocal samples"), ("bells and chimes", "bells / chimes"),
    ("synth plucks", "synth plucks"), ("arpeggiated synthesizer", "arpeggiated synth"), ("hi-hats", "hi-hats"),
    ("snare drum", "snare drum"), ("kick drum", "kick drum"), ("hand claps", "claps"),
]
VOICE = [
    ("a person speaking", "speech"), ("a voice-over narration over music", "voice-over over music"),
    ("a person singing", "singing"), ("instrumental music with no vocals", "instrumental music without voice"),
    ("sound effects with no voice", "sound effects without voice"),
]
SFX = [
    ("a whoosh sound effect", "whoosh"), ("a swoosh transition sound effect", "transition swoosh"),
    ("a mouse click", "mouse click"), ("a user interface click sound", "interface click"), ("a pop sound", "pop"),
    ("a coin sound", "coin"), ("a cash register cha-ching", "cash register"),
    ("a notification chime", "notification chime"), ("a bell ding", "bell / ding"),
    ("a riser sound effect building tension", "riser"), ("a cinematic impact hit", "cinematic impact"),
    ("a deep boom", "deep boom"), ("a sub bass drop", "sub drop"), ("a glitch sound effect", "glitch"),
    ("keyboard typing", "keyboard typing"), ("a camera shutter", "camera shutter"),
    ("a swipe sound", "swipe"), ("a magical sparkle shimmer", "sparkle"), ("a kick drum hit", "kick drum"),
    ("a snare drum hit", "snare drum"), ("a hi-hat", "hi-hat"), ("a cymbal crash", "crash cymbal"),
    ("a reversed cymbal", "reversed cymbal"), ("a bass note", "bass note"), ("a vinyl scratch", "scratch"),
    ("a white noise sweep", "white noise sweep"), ("a laser zap", "laser"), ("a tape stop effect", "tape stop"),
    ("a synthesizer chord stab", "synth chord stab"), ("a drum fill", "drum fill"),
]
GROUPS = {"genre": GENRES, "mood": MOODS, "instruments": INSTRUMENTS, "voice": VOICE, "sfx": SFX}


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wav", required=True)
    ap.add_argument("--request", required=True, help="JSON: {events: [...], sections: [...]}")
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="laion/larger_clap_general")
    args = ap.parse_args()

    import numpy as np
    import soundfile as sf
    import soxr
    import torch
    from huggingface_hub import try_to_load_from_cache
    from transformers import ClapModel, ClapProcessor

    if not isinstance(try_to_load_from_cache(args.model, "config.json"), str):
        log(f"tags: downloading the model {args.model} (≈ 0.8 GB) into the Hugging Face cache, only once…")
    else:
        log(f"tags: model {args.model} already in cache")
    model = ClapModel.from_pretrained(args.model).eval()
    proc = ClapProcessor.from_pretrained(args.model)
    SR = 48000
    y, sr = sf.read(args.wav, dtype="float32", always_2d=True)
    y = y.mean(axis=1)
    if sr != SR:
        y = soxr.resample(y, sr, SR)
    dur = len(y) / SR

    def tensor_of(out, name):
        if isinstance(out, torch.Tensor):
            return out
        for key in (name, "pooler_output"):
            v = getattr(out, key, None)
            if v is not None:
                return v
        raise RuntimeError("unexpected model output")

    def embed_audio(clips):
        embs = []
        for i in range(0, len(clips), 8):
            batch = clips[i:i + 8]
            try:
                inputs = proc(audio=batch, sampling_rate=SR, return_tensors="pt")
            except TypeError:
                inputs = proc(audios=batch, sampling_rate=SR, return_tensors="pt")
            with torch.no_grad():
                e = tensor_of(model.get_audio_features(**inputs), "audio_embeds")
            embs.append(torch.nn.functional.normalize(e, dim=-1))
        return torch.cat(embs)

    def embed_text(prompts):
        tok = proc(text=prompts, return_tensors="pt", padding=True)
        with torch.no_grad():
            e = tensor_of(model.get_text_features(**tok), "text_embeds")
        return torch.nn.functional.normalize(e, dim=-1)

    scale = float(model.logit_scale_a.exp())
    text = {g: embed_text([p for p, _ in items]) for g, items in GROUPS.items()}

    def clip(t0, t1, min_len=0.5):
        t0 = max(0.0, t0)
        t1 = min(dur, max(t1, t0 + min_len))
        t0 = max(0.0, min(t0, t1 - min_len))
        return y[int(t0 * SR): int(t1 * SR)]

    def rank(emb, group, k=5):
        cos = (emb @ text[group].T).squeeze(0)
        p = torch.softmax(scale * cos, dim=-1)
        order = torch.argsort(-cos)[:k]
        return [{"label": GROUPS[group][i][1], "prompt": GROUPS[group][i][0], "p": round(float(p[i]), 3),
                 "similarity": round(float(cos[i]), 3)} for i in order.tolist()]

    def mean_emb(embs):
        return torch.nn.functional.normalize(embs.mean(dim=0, keepdim=True), dim=-1)

    # --- whole track: 10 s windows, half overlap
    wins = []
    t = 0.0
    while t < max(dur - 2.0, 0.1):
        wins.append((t, min(dur, t + 10.0)))
        t += 5.0
    log(f"tags: whole track ({len(wins)} window(s) of 10 s)…")
    track_embs = embed_audio([clip(a, b) for a, b in wins])
    track = mean_emb(track_embs)
    req = json.load(open(args.request, encoding="utf-8"))
    out = {"model": args.model, "duration": round(dur, 3),
           "music": {g: rank(track, g, 6) for g in ("genre", "mood", "instruments")},
           "voice": {"ranking": rank(track, "voice", 5)}}
    top_v = out["voice"]["ranking"][0]
    spoken = sum(r["p"] for r in out["voice"]["ranking"] if r["label"] in ("speech", "voice-over over music", "singing"))
    out["voice"]["p_any_voice"] = round(spoken, 3)
    out["voice"]["summary"] = f"\"{top_v['label']}\" ranks first (p = {top_v['p']:.2f}); speech or singing, in total p = {spoken:.2f}"

    # --- per section
    secs = req.get("sections") or []
    if secs:
        log(f"tags: {len(secs)} section(s)…")
        embs = embed_audio([clip(s["t0"], s["t1"], 1.0) for s in secs])
        out["sections"] = []
        for s, e in zip(secs, embs):
            e = e.unsqueeze(0)
            out["sections"].append({"label": s.get("label"), "t0": s["t0"], "t1": s["t1"],
                                    "genre": rank(e, "genre", 3), "mood": rank(e, "mood", 3),
                                    "instruments": rank(e, "instruments", 4)})

    # --- per event: short excerpt, compared with the whole track to bring out what is specific to it
    evs = req.get("events") or []
    if evs:
        log(f"tags: {len(evs)} event(s)…")
        clips = [clip(e["t"] - 0.04, e["t"] + max(float(e.get("duration") or 0.0), 0.25) + 0.2) for e in evs]
        embs = embed_audio(clips)
        base = (track @ text["sfx"].T).squeeze(0)
        out["events"] = []
        for e, emb in zip(evs, embs):
            emb = emb.unsqueeze(0)
            cos = (emb @ text["sfx"].T).squeeze(0)
            delta = cos - base
            order = torch.argsort(-delta)[:3].tolist()
            out["events"].append({
                "id": e.get("id"), "t": e["t"], "frame": e.get("frame"), "kind": e.get("kind"),
                "top": [{"label": r["label"], "p": r["p"]} for r in rank(emb, "sfx", 3)],
                "distinctive": [{"label": SFX[i][1], "delta": round(float(delta[i]), 3)} for i in order],
            })
    out["note"] = ("zero-shot tagging: `p` is a probability relative to the proposed list, not a certainty. "
                   "For an event, `top` describes the excerpt as it is (the background music weighs heavily) and `distinctive` "
                   "what stands out compared with the whole track (similarity delta): it is usually the most telling. "
                   "An excerpt shorter than one second is repeated to fill the model's window.")
    json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("tags: done")


if __name__ == "__main__":
    main()
