# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["mlx-audio==0.6.12", "soundfile", "numpy"]
# ///
"""Text → speech, locally, on Apple Silicon (Qwen3-TTS 1.7B, MLX). Reads {design: [{text, instruct, language, out}], say: [{text, ref, ref_text, language, out}]}.

`design` invents a voice from a description; `say` speaks with a voice already invented, so that it stays the same from line to line.
"""
import gc
import json
import sys
from pathlib import Path

import mlx.core as mx
import numpy as np
import soundfile as sf
from huggingface_hub import try_to_load_from_cache
from mlx_audio.tts.utils import load_model

NAME = "mlx-community/Qwen3-TTS-12Hz-1.7B-{}-8bit"


def model(kind):
    name = NAME.format(kind)
    if not isinstance(try_to_load_from_cache(name, "config.json"), str):
        print(f"voice: downloading {name} (several GB), only once…", file=sys.stderr, flush=True)
    return load_model(name)


def write(out, words, speak):
    """The model sometimes rambles or stops short: a length that no speaker would have is drawn again, twice at most."""
    for seed in (7, 8, 9):
        mx.random.seed(seed)
        r = list(speak())
        a, rate = np.concatenate([np.array(x.audio).reshape(-1) for x in r]), r[0].sample_rate
        if words * .12 <= len(a) / rate <= words * .8 + 2.5:
            break
    else:
        print(f"voice: {Path(out).name} has a strange length, listen to it", file=sys.stderr, flush=True)
    sf.write(out, a, rate)


jobs = json.loads(Path(sys.argv[1]).read_text())
if jobs["design"]:
    m = model("VoiceDesign")
    for j in jobs["design"]:
        write(j["out"], len(j["text"].split()), lambda: m.generate_voice_design(text=j["text"], instruct=j["instruct"], language=j["language"]))
    del m
    gc.collect(); mx.clear_cache()
if jobs["say"]:
    m = model("Base")
    for j in jobs["say"]:
        write(j["out"], len(j["text"].split()), lambda: m.generate(text=j["text"], ref_audio=j["ref"], ref_text=j["ref_text"], lang_code=j["language"]))
