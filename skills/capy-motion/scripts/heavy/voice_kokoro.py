# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["kokoro-onnx==0.6.0", "soundfile"]
# ///
"""Text → speech, locally (Kokoro 82M, Apache 2.0). Reads jobs [{text, voice, lang, speed, out}], writes each wav and, beside it, <out>.json: the spans of the spoken groups."""
import json
import sys
from pathlib import Path

import soundfile as sf
from kokoro_onnx import Kokoro

jobs, models = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2])
kokoro = Kokoro(str(models / "kokoro-v1.0.fp16.onnx"), str(models / "voices-v1.0.bin"))
for j in jobs:
    audio, rate, spoken = kokoro.create_timed(j["text"], voice=j["voice"], speed=j["speed"], lang=j["lang"])
    sf.write(j["out"], audio, rate)
    groups, cur = [], None
    for p in spoken:  # a group: what is said between two spaces or signs
        if not any(ch.isalpha() for ch in p.phoneme):
            if p.phoneme.isspace() or p.phoneme in ".,;:!?…—":
                cur = None
            elif cur:
                cur[1] = p.end
            continue
        if cur is None:
            cur = [p.start, p.end]
            groups.append(cur)
        cur[1] = p.end
    Path(j["out"] + ".json").write_text(json.dumps([[float(a), float(b)] for a, b in groups]))
