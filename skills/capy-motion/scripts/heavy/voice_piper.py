# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["piper-tts==1.3.0"]
# ///
"""Text → speech, locally (Piper). Reads jobs [{text, model, speaker, speed, out}] and writes each wav."""
import json
import sys
import wave
from pathlib import Path

from piper import PiperVoice, SynthesisConfig

loaded = {}
for j in json.loads(Path(sys.argv[1]).read_text()):
    voice = loaded.get(j["model"]) or loaded.setdefault(j["model"], PiperVoice.load(j["model"]))
    with wave.open(j["out"], "wb") as w:
        voice.synthesize_wav(j["text"], w, syn_config=SynthesisConfig(speaker_id=j["speaker"], length_scale=1 / j["speed"]))
