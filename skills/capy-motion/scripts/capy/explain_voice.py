"""The voice of an explained film: who speaks (a provider the user chooses, on this machine or online), samples to choose from, and the second of every word.

Providers: qwen, kokoro, piper, system (on this machine), elevenlabs (online, key in ELEVENLABS_API_KEY), command (any other tool or service), files (a recorded voice).
A key is read from the environment, never written to a file, never shown.
"""
from __future__ import annotations

import base64
import difflib
import hashlib
import html
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .audio_heavy import MODELS_DIR, find_whisper_model, run_script, whisper_cli
from .common import capy_home, die, info, need

PROVIDERS = {"qwen": "this machine (Apple Silicon), free; the most natural; invented voices, or yours from a description; 3 GB once, 6 GB to invent one", "kokoro": "this machine, free; natural; few voices outside English", "piper": "this machine, free; many languages and voices, plainer",
             "system": "this machine, free; the voices of macOS (or espeak-ng): for a draft", "elevenlabs": "online, paid, key needed; the text is sent to ElevenLabs",
             "command": "any other tool or service, by a command of yours", "files": "a voice you recorded, one file per line"}
SAMPLE = {"fr": "Pourquoi les feuilles tombent en automne ? L’arbre les lâche, pour passer l’hiver.", "en": "Why do leaves fall in autumn? The tree lets them go, to get through the winter.",
          "es": "¿Por qué caen las hojas en otoño? El árbol las suelta para pasar el invierno.", "de": "Warum fallen im Herbst die Blätter? Der Baum lässt sie los, um den Winter zu überstehen.",
          "it": "Perché le foglie cadono in autunno? L’albero le lascia andare, per superare l’inverno.", "pt": "Por que as folhas caem no outono? A árvore as solta para passar o inverno."}
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"
KOKORO_LANG = {"a": "en-us", "b": "en-gb", "e": "es", "f": "fr-fr", "h": "hi", "i": "it", "p": "pt-br"}
KOKORO = ("af_heart af_bella af_nicole af_aoede af_kore af_sarah am_fenrir am_michael am_puck bf_emma bf_isabella bm_fable bm_george "
          "ef_dora em_alex ff_siwis hf_alpha hf_beta hm_omega hm_psi if_sara im_nicola pf_dora pm_alex").split()
PIPER_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"


QWEN_LANG = {"fr": "French", "en": "English", "de": "German", "es": "Spanish", "it": "Italian", "pt": "Portuguese", "ru": "Russian", "ja": "Japanese", "ko": "Korean", "zh": "Chinese"}
QWEN = {"storyteller": "woman, about 35, warm and clear storyteller voice, smiling, natural conversational pace, no accent.", "teacher": "man, about 40, friendly science teacher, curious and lively, clear articulation, natural intonation.",
        "friend": "young man, about 25, casual and funny, talks like to a friend, lively rhythm."}
READY = Path(__file__).resolve().parents[2] / "assets" / "explain" / "voices"


# ---------- small tools ----------
def _fetch(url: str, dest: Path, what: str) -> Path:
    if not dest.is_file():
        dest.parent.mkdir(parents=True, exist_ok=True)
        info(f"voice: downloading {what}, only once…")
        part = dest.with_name(dest.name + ".part")
        try:
            with urllib.request.urlopen(url, timeout=60) as r, open(part, "wb") as f:
                shutil.copyfileobj(r, f)
        except OSError as e:
            part.unlink(missing_ok=True)
            die(f"voice: {what} could not be downloaded ({e})")
        part.replace(dest)
    return dest


def _wav(src: Path, dest: Path, tempo: float = 1) -> None:
    """Any sound file → 48 kHz mono wav, what the soundtrack is mixed from."""
    need("ffmpeg")
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src), *(["-af", f"atempo={tempo}"] if tempo != 1 else []), "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", str(dest)], text=True, capture_output=True)
    if r.returncode:
        die(f"voice: {src.name} is not a readable sound\n{r.stderr[-400:]}")


def seconds(wav: Path) -> float:
    import wave
    with wave.open(str(wav)) as w:
        return w.getnframes() / w.getframerate()


def words_of(text: str) -> list[str]:
    """The words as they are written; a sign that stands alone ("lâche :", "automne ?") stays with the word before it."""
    out: list[str] = []
    for w in text.split():
        if any(ch.isalnum() for ch in w):
            out.append(w)
        elif out:
            out[-1] += "\u00a0" + w
    return out


def plain(w: str) -> str:
    w = unicodedata.normalize("NFD", w.lower().replace("’", "'"))
    return "".join(ch for ch in w if ch.isalnum())


def spread(words: list[str], spans: list[list[float]], share: bool = False) -> list[list[float]]:
    """One span per word from the spans that were heard. As many of both: one each. Otherwise, shared out by the length of the words."""
    if len(words) == len(spans) and not share:
        return [list(map(float, s)) for s in spans]
    total, spoken = sum(len(plain(w)) + 1 for w in words), sum(b - a for a, b in spans)

    def second(share: float) -> float:
        left = share * spoken
        for a, b in spans:
            if left <= b - a:
                return a + left
            left -= b - a
        return spans[-1][1]
    out, done = [], 0
    for w in words:
        a = done / total
        done += len(plain(w)) + 1
        out.append([second(a), second(done / total)])
    return out


def _loud(wav: Path) -> list[list[float]]:
    """Where somebody speaks: the parts between two silences of more than 0.12 s."""
    import wave
    import numpy as np
    with wave.open(str(wav)) as w:
        rate, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float)
    step = rate // 100
    e = np.sqrt((x[:len(x) // step * step].reshape(-1, step) ** 2).mean(1)) if len(x) >= step else np.zeros(1)
    on, out = e > max(e.max() * .03, 1), []
    for i in np.flatnonzero(on):
        if out and i * .01 - out[-1][1] < .12:
            out[-1][1] = (i + 1) * .01
        else:
            out.append([i * .01, (i + 1) * .01])
    return out or [[0., len(x) / rate]]


def listen(jobs: list[tuple[Path, str]], lang: str) -> list[tuple[list[list[float]], str, str]]:
    """For each (wav, text): the span of every word, how it is known, and the words not heard. Recognised by whisper.cpp when it is there, else shared out between the silences."""
    cli, model = whisper_cli(), find_whisper_model()
    heard: list[list | None] = [None] * len(jobs)
    if cli and model and jobs:
        with tempfile.TemporaryDirectory() as tmp:
            files = []
            for i, (wav, _) in enumerate(jobs):
                files.append(Path(tmp) / f"{i}.wav")
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(wav), "-ar", "16000", "-ac", "1", str(files[-1])], check=True)
            r = subprocess.run([cli, "-m", str(model), "-l", lang[:2], "-oj", "-np", "-ml", "1", "-sow", *[x for f in files for x in ("-f", str(f))]], stdin=subprocess.DEVNULL, capture_output=True, text=True)
            for i, f in enumerate(files):
                j = Path(str(f) + ".json")
                if r.returncode == 0 and j.is_file():
                    segs = json.loads(j.read_text(errors="replace")).get("transcription") or []
                    heard[i] = [(plain(s["text"]), s["offsets"]["from"] / 1000, s["offsets"]["to"] / 1000) for s in segs if plain(s["text"]) and not s["text"].strip().startswith(("[", "("))]
    out = []
    for (wav, text), H in zip(jobs, heard):
        W, loud = words_of(text), _loud(wav)
        T = spread(W, loud, share=True)
        if not H:
            out.append((T, "estimated", "")); continue
        P, known = [plain(w) for w in W], {}
        for a, b, n in difflib.SequenceMatcher(None, P, [h[0] for h in H], autojunk=False).get_matching_blocks():
            for k in range(n):
                known[a + k] = [H[b + k][1], H[b + k][2]]
        if len(known) < len(W) * .5:
            out.append((T, "estimated", " ".join(W))); continue
        end, i = seconds(wav), 0
        while i < len(W):  # the words that were not recognised share the hole between their neighbours
            if i in known:
                i += 1; continue
            j = i
            while j < len(W) and j not in known:
                j += 1
            a, b = known[i - 1][1] if i else loud[0][0], known[j][0] if j < len(W) else min(end, loud[-1][1])
            for k, s in enumerate(spread(W[i:j], [[a, max(a, b)]])):
                known[i + k] = s
            i = j
        out.append(([known[k] for k in range(len(W))], "recognised", " ".join(w for k, w in enumerate(W) if not any(ch.isdigit() for ch in P[k]) and max(difflib.SequenceMatcher(None, P[k], h[0]).ratio() for h in H) < .6)))
    return out


# ---------- the providers: each gives its voices, and speaks ----------
def _key() -> str:
    return os.environ.get("ELEVENLABS_API_KEY") or die("ElevenLabs: no key. The user sets it in their own terminal (export ELEVENLABS_API_KEY=…), never in the conversation nor in a file of the project")


def _eleven(path: str, body: dict | None = None) -> dict:
    base = os.environ.get("ELEVENLABS_BASE_URL", "https://api.elevenlabs.io").rstrip("/")
    req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body else None, headers={"xi-api-key": _key(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        die(f"ElevenLabs refused ({e.code}): {e.read().decode(errors='replace')[:400]}")
    except OSError as e:
        die(f"ElevenLabs does not answer: {e}")


def _piper_list() -> dict:
    return json.loads(_fetch(PIPER_URL + "voices.json", MODELS_DIR / "piper" / "voices.json", "the list of Piper voices").read_text())


def _piper(voice: str) -> tuple[str, int]:
    """fr_FR-upmc-medium#1 → the model on disk and the number of the speaker."""
    name, _, who = voice.partition("#")
    v = _piper_list().get(name) or die(f"piper: no voice called {name} (capy explain voices --provider piper --lang …)")
    f = next(p for p in v["files"] if p.endswith(".onnx"))
    model = _fetch(PIPER_URL + f, MODELS_DIR / "piper" / f"{name}.onnx", f"the voice {name} ({v['files'][f]['size_bytes'] // 1_000_000} MB)")
    _fetch(PIPER_URL + f + ".json", MODELS_DIR / "piper" / f"{name}.onnx.json", f"the settings of {name}")
    if who and who not in {str(n) for n in v["speaker_id_map"].values()}:
        die(f"piper: {name} has no speaker {who}")
    return str(model), int(who or 0)


def _apple() -> bool:
    return platform.system() == "Darwin" and platform.machine() == "arm64"


def _command(cfg: dict) -> list | None:
    """The command of the `command` provider is the user's, set in their own terminal; a project file never runs a program."""
    if "command" in cfg:
        die('voice: script.json may not hold a command, a project file must not run programs. Set it in your terminal instead: export CAPY_VOICE_COMMAND=\'["my-tts", "--voice", "{voice}", "--in", "{text_file}", "--out", "{out}"]\'')
    raw = os.environ.get("CAPY_VOICE_COMMAND", "")
    try:
        return json.loads(raw) if raw else die('voice: the provider "command" needs CAPY_VOICE_COMMAND, a JSON list set in your terminal: export CAPY_VOICE_COMMAND=\'["my-tts", "--in", "{text_file}", "--out", "{out}"]\'')
    except json.JSONDecodeError:
        die("voice: CAPY_VOICE_COMMAND is not a JSON list")


def _invented() -> Path:
    return capy_home() / "voices"


def describe(name: str, text: str, lang: str) -> None:
    """Keeps the description of a new voice; its reference is recorded the first time it speaks."""
    if not re.fullmatch(r"[a-z0-9-]+", name) or name in QWEN:
        die(f"--describe: {name!r} is not a free name (small letters, digits, -)")
    if not text.strip():
        die('--describe: name="who speaks, the age, the timbre, the tone, the pace"')
    f = _made(_invented() / f"{name}.json")
    if f.is_file() and json.loads(f.read_text())["about"] != text.strip():
        die(f"a voice called {name} exists with another description ({f}): take another name, films may be using it")
    f.write_text(json.dumps({"about": text.strip(), "lang": lang[:2]}, ensure_ascii=False) + "\n")


def _qwen(voice: str, lang: str) -> dict:
    """The reference recording of a voice in a language, and how to invent it if it is not there yet."""
    if not _apple():
        die("qwen runs on Apple Silicon only: choose another provider")
    l2 = lang[:2].lower()
    language = QWEN_LANG.get(l2) or die(f"qwen does not speak {lang}. Languages: {', '.join(QWEN_LANG)}")
    if not re.fullmatch(r"[a-z0-9-]+", voice or ""):
        die(f"qwen: {voice!r} is not a voice name (small letters, digits, -)")
    own = _invented() / f"{voice}.json"
    if voice not in QWEN and not own.is_file():
        die(f"qwen: no voice called {voice}. Ready: {', '.join(QWEN)}; or invent one: capy explain voices --lang {l2} --provider qwen --describe {voice}=\"…\"")
    ready = READY / f"{voice}-{l2}.wav"
    text = SAMPLE.get(l2)
    if not ready.is_file():
        ready = _invented() / f"{voice}-{l2}.wav"
        text = text or die(f"qwen: no sentence to invent a voice with in {lang}")
    about = QWEN.get(voice) or json.loads(own.read_text())["about"]
    return {"ref": ready, "text": text, "language": language, "instruct": f"Native {language} {about}" if voice in QWEN else f"Native {language} speaker. {about}"}


def voices(provider: str, lang: str) -> list[dict]:
    """The voices of a provider in a language: {id, name, about, preview?}."""
    l2 = lang[:2].lower()
    if provider == "qwen":
        if not _apple() or l2 not in QWEN_LANG or l2 not in SAMPLE:
            return []
        mine = [(f.stem, json.loads(f.read_text())["about"]) for f in sorted(_invented().glob("*.json"))] if _invented().is_dir() else []
        return [{"id": k, "name": k.title(), "about": v} for k, v in [*QWEN.items(), *mine]]
    if provider == "kokoro":
        return [{"id": v, "name": v[3:].title(), "about": f"{KOKORO_LANG[v[0]]}, {'female' if v[1] == 'f' else 'male'}"} for v in KOKORO if KOKORO_LANG[v[0]][:2] == l2]
    if provider == "piper":
        out = []
        for k, v in _piper_list().items():
            if v["language"]["family"] != l2:
                continue
            for who, n in list((v["speaker_id_map"] or {"": 0}).items())[:4]:
                out.append({"id": f"{k}#{n}" if who else k, "name": f"{v['name']} {who}".strip(), "about": f"{v['language']['code']}, quality {v['quality']}; licence: https://huggingface.co/rhasspy/piper-voices/blob/main/{next(p for p in v['files'] if p.endswith('MODEL_CARD'))}"})
        return out
    if provider == "system":
        if platform.system() == "Darwin":
            found = {}
            for x in subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout.splitlines():
                m = re.match(r"(.+?)\s+([a-z]{2,3}_\w+)\s+#", x)
                if m and m[2][:2] == l2:
                    found[m[1]] = {"id": m[1], "name": m[1].split(" (")[0], "about": m[2]}
            return list(found.values())
        return [{"id": l2, "name": "espeak-ng", "about": l2}] if shutil.which("espeak-ng") else []
    if provider == "elevenlabs":
        out, token = [], None
        while True:
            q = {"page_size": 100, "language": l2, **({"next_page_token": token} if token else {})}
            r = _eleven("/v2/voices?" + urllib.parse.urlencode(q))
            for v in r["voices"]:
                mine = next((x for x in v.get("verified_languages") or [] if x["language"][:2] == l2 and x.get("preview_url")), {})
                out.append({"id": v["voice_id"], "name": v.get("name") or v["voice_id"], "about": ", ".join(str(x) for x in (v.get("labels") or {}).values()), "preview": mine.get("preview_url") or v.get("preview_url")})
            token = r.get("next_page_token")
            if not r.get("has_more") or not token:
                return out
    return []


def speak(cfg: dict, jobs: list[tuple[str, str, Path]], folder: Path | None = None) -> list[list | None]:
    """jobs: (line id, text, wav to write). Returns the span of each word when the provider gives it, else None."""
    p, voice, lang, speed = cfg["provider"], cfg.get("voice"), cfg.get("lang", "en"), float(cfg.get("speed", 1))
    if p not in PROVIDERS:
        die(f"voice: no provider called {p}. Choose: {', '.join(PROVIDERS)}")
    if p not in ("command", "files") and not voice:
        die(f"voice: no voice chosen. Let the user hear some: capy explain voices --provider {p} --lang {lang}")
    out: list[list | None] = [None] * len(jobs)
    with tempfile.TemporaryDirectory() as t:
        tmp, raw = Path(t), [Path(t) / f"{i}.wav" for i in range(len(jobs))]
        if p == "qwen":
            q = _qwen(voice, lang)
            say = [{"text": x, "ref": str(q["ref"]), "ref_text": q["text"], "language": q["language"], "out": str(r)} for (_, x, _), r in zip(jobs, raw)]
            design = [] if q["ref"].is_file() else [{"text": q["text"], "instruct": q["instruct"], "language": q["language"], "out": str(_made(q["ref"]))}]
            (tmp / "jobs.json").write_text(json.dumps({"design": design, "say": say}))
            run_script("voice_qwen.py", [tmp / "jobs.json"], "voice")
        elif p == "kokoro":
            if voice not in KOKORO:
                die(f"kokoro: no voice called {voice}")
            d = MODELS_DIR / "kokoro"
            _fetch(KOKORO_URL + "kokoro-v1.0.fp16.onnx", d / "kokoro-v1.0.fp16.onnx", "Kokoro (164 MB)"); _fetch(KOKORO_URL + "voices-v1.0.bin", d / "voices-v1.0.bin", "its voices (28 MB)")
            (tmp / "jobs.json").write_text(json.dumps([{"text": x, "voice": voice, "lang": KOKORO_LANG[voice[0]], "speed": speed, "out": str(r)} for (_, x, _), r in zip(jobs, raw)]))
            run_script("voice_kokoro.py", [tmp / "jobs.json", d], "voice")
            for i, (_, text, _) in enumerate(jobs):
                spans = json.loads(Path(str(raw[i]) + ".json").read_text())
                if len(spans) == len(words_of(text)):  # otherwise (a number read as several words…) the words are recognised afterwards
                    out[i] = spans
        elif p == "piper":
            model, who = _piper(voice)
            (tmp / "jobs.json").write_text(json.dumps([{"text": x, "model": model, "speaker": who if "#" in voice else None, "speed": speed, "out": str(r)} for (_, x, _), r in zip(jobs, raw)]))
            run_script("voice_piper.py", [tmp / "jobs.json"], "voice")
        elif p == "elevenlabs":
            for i, (_, text, _) in enumerate(jobs):
                r = _eleven(f"/v1/text-to-speech/{urllib.parse.quote(voice, safe='')}/with-timestamps?output_format=mp3_44100_128", {"text": text, "model_id": cfg.get("model", "eleven_multilingual_v2"), "voice_settings": {"speed": speed}})
                raw[i] = tmp / f"{i}.mp3"
                raw[i].write_bytes(base64.b64decode(r["audio_base64"]))
                a = r.get("alignment")
                if a:
                    G, cur = [], None
                    for ch, s, e in zip(a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"]):
                        if ch.isspace():
                            cur = None; continue
                        if cur is None:
                            cur = ["", s, e]; G.append(cur)
                        cur[0] += ch; cur[2] = e
                    G = [[s, e] for w, s, e in G if any(ch.isalnum() for ch in w)]
                    out[i] = G if len(G) == len(words_of(text)) else None
        elif p == "system":
            for i, (_, text, _) in enumerate(jobs):
                (tmp / "text").write_text(text)
                if platform.system() == "Darwin":
                    raw[i] = tmp / f"{i}.aiff"
                    cmd = ["say", "-v", voice, "-r", str(round(175 * speed)), "-o", str(raw[i]), "-f", str(tmp / "text")]
                else:
                    need("espeak-ng")
                    cmd = ["espeak-ng", "-v", voice, "-s", str(round(160 * speed)), "-w", str(raw[i]), "-f", str(tmp / "text")]
                r = subprocess.run(cmd, capture_output=True, text=True)
                if r.returncode:
                    die(f"voice: {r.stderr.strip()[-300:]}")
        elif p == "command":
            c = _command(cfg)
            if not isinstance(c, list) or not all(isinstance(x, str) for x in c) or not any("{out}" in x for x in c) or not any("{text}" in x or "{text_file}" in x for x in c):
                die('voice: "command" is a list, with {out} and {text} or {text_file}: ["my-tts", "--voice", "{voice}", "--in", "{text_file}", "--out", "{out}"]')
            for i, (_, text, _) in enumerate(jobs):
                (tmp / f"{i}.txt").write_text(text)
                fill = {"{text}": text, "{text_file}": str(tmp / f"{i}.txt"), "{out}": str(raw[i]), "{voice}": voice or "", "{lang}": lang, "{speed}": str(speed)}
                r = subprocess.run([re.sub(r"\{(text|text_file|out|voice|lang|speed)\}", lambda m: fill[m[0]], x) for x in c], cwd=folder, capture_output=True, text=True)
                if r.returncode or not raw[i].is_file():
                    die(f"voice: the command failed or wrote nothing (code {r.returncode})\n{r.stderr[-400:]}")
        else:
            for i, (line, _, _) in enumerate(jobs):
                own = sorted(f for f in (folder / "voice" / "own").glob(f"{line}.*") if f.suffix.lower() in (".wav", ".mp3", ".m4a", ".aiff", ".flac", ".ogg"))
                raw[i] = own[0] if own else die(f"voice: no recording for the line {line}: put it in {folder / 'voice' / 'own'}/{line}.wav (or mp3, m4a…)")
        for (_, _, wav), r in zip(jobs, raw):
            wav.parent.mkdir(parents=True, exist_ok=True)
            _wav(r, wav, speed if p == "qwen" else 1)
    return out


# ---------- the commands ----------
def cmd_voices(args):
    """Samples to listen to: one page, one player per voice, and the name to give back."""
    lang = args.lang.lower()
    for x in args.describe or []:
        name, _, about = x.partition("=")
        describe(name.strip(), about, lang)
        args.provider, args.voice = ["qwen"], [*(args.voice or []), name.strip()]
    wanted = args.provider or [p for p in ("qwen", "kokoro", "piper", "system") if voices(p, lang)] + (["elevenlabs"] if os.environ.get("ELEVENLABS_API_KEY") else [])
    for p in wanted:
        if p in ("command", "files"):
            die(f"{p} has no list of voices: {PROVIDERS[p]}")
    out = Path(args.out).expanduser().resolve()
    text = args.text or SAMPLE.get(lang[:2]) or die(f"no sample sentence in {lang}: give one with --text")
    blocks, total = [], 0
    for p in wanted:
        V = voices(p, lang)
        if args.voice:
            V = [v for v in V if v["id"] in args.voice or v["name"] in args.voice]
        more, V = len(V) - args.limit, V[:args.limit]
        rows = []
        for i, v in enumerate(V):
            f = out / "samples" / f"{p}-{i + 1}.wav"
            own = True
            if p == "elevenlabs" and not args.spend:  # their own samples are free; saying our sentence uses the credits of the user
                own = False
                if not v["preview"]:
                    continue
                with tempfile.TemporaryDirectory() as t:
                    _wav(_fetch(v["preview"], Path(t) / "p", f"the sample of {v['name']}"), _made(f))
            else:
                speak({"provider": p, "voice": v["id"], "lang": lang}, [("sample", text, f)])
            total += 1
            rows.append((v, f, own))
        blocks.append((p, rows, max(0, more)))
        info(f"{p}: {len(rows)} voice(s){f', {more} more with --limit' if more > 0 else ''}")
    if not total:
        die(f"no voice in {lang} with {', '.join(wanted) or 'any provider'}")
    e, page = html.escape, out / "index.html"

    def about(v):
        return re.sub(r"(https://\S+)", r'<a href="\1">read it</a>', e(v["about"]))
    page.write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Voices to choose from</title>
<style>:root{{color-scheme:light dark}}body{{font:16px/1.5 system-ui;max-width:860px;margin:0 auto;padding:32px 20px 80px}}h1{{font-size:24px;margin:0 0 4px}}h2{{font-size:18px;margin:36px 0 2px}}p{{margin:0;opacity:.75}}
.v{{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:4px 20px;align-items:center;padding:12px 0;border-bottom:1px solid #8884}}audio{{width:100%;height:36px}}small{{opacity:.75;overflow-wrap:anywhere}}code{{font-size:13px;overflow-wrap:anywhere}}@media(max-width:640px){{.v{{grid-template-columns:1fr}}}}</style>
<h1>Voices to choose from</h1><p>“{e(text)}”</p>""" + "".join(
        f"<h2>{e(p)}</h2><p>{e(PROVIDERS[p])}{f'. {more} more not shown' if more else ''}</p>" + "".join(f'<div class="v"><div><b>{e(v["name"])}</b><br><small>{about(v)}{"" if own else ". Sample of the provider, not our sentence"}</small><br><code>{e(p)}:{e(v["id"])}</code></div><audio controls preload="none" src="samples/{f.name}"></audio></div>' for v, f, own in rows)
        for p, rows, more in blocks) + "<script>addEventListener('play',e=>document.querySelectorAll('audio').forEach(a=>a!==e.target&&a.pause()),true)</script></html>")
    print(page)


def _made(f: Path) -> Path:
    f.parent.mkdir(parents=True, exist_ok=True)
    return f


def cmd_voice(folder: Path, args):
    """voice/script.json → one wav per line, and voice/voice.js: the second of every word, which the film reads."""
    d = folder / "voice"
    f = d / "script.json"
    if not f.is_file():
        _made(f).write_text(json.dumps({"provider": None, "voice": None, "lang": "en", "speed": 1, "lines": [{"id": "hook", "text": "The first sentence, as it is said."}]}, ensure_ascii=False, indent=2) + "\n")
        info(f"{f}\n  write the lines, let the user choose a voice (capy explain voices --lang …), then run this again"); return 0
    try:
        cfg = json.loads(f.read_text())
        lines = [(str(x["id"]), str(x["text"]).strip(), str(x.get("say") or x["text"]).strip()) for x in cfg["lines"]]
    except (ValueError, KeyError, TypeError) as e:
        die(f"{f}: not readable ({e}). Expected: provider, voice, lang, speed, lines: [{{id, text}}]")
    if args.pick:
        p, _, v = args.pick.partition(":")
        if p not in PROVIDERS or (not v and p not in ("command", "files")):
            die("--pick provider:voice, as written under each sample")
        cfg["provider"], cfg["voice"] = p, v or None
        f.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")
    if not cfg.get("provider"):
        die("nobody has chosen the voice. Ask the user which provider, let them listen (capy explain voices), then --pick provider:voice. Providers:\n" + "\n".join(f"  {k}: {v}" for k, v in PROVIDERS.items()))
    if len({i for i, _, _ in lines}) != len(lines) or not all(re.fullmatch(r"[\w-]+", i) and words_of(t) and words_of(s) for i, t, s in lines):
        die(f"{f}: each line needs its own id (letters, digits, - and _) and some words")
    old = {}
    if (d / "words.json").is_file():
        old = {x["id"]: x for x in json.loads((d / "words.json").read_text())}

    def mark(i, text, say):
        own = [str(x.stat().st_mtime_ns) for x in sorted((d / "own").glob(f"{i}.*"))] if cfg["provider"] == "files" else []
        return hashlib.sha256(json.dumps([cfg.get(k) for k in ("provider", "voice", "lang", "speed", "model")] + [os.environ.get("CAPY_VOICE_COMMAND", "") if cfg.get("provider") == "command" else None] + [text, say, own]).encode()).hexdigest()[:16]
    todo = [x for x in lines if args.again or old.get(x[0], {}).get("mark") != mark(*x) or not (d / f"{x[0]}.wav").is_file()]
    if todo:
        if cfg["provider"] == "elevenlabs":
            info(f"voice: {sum(len(s) for _, _, s in todo)} characters sent to ElevenLabs")
        spans = speak(cfg, [(i, s, d / f"{i}.wav") for i, _, s in todo], folder)
        missing = [k for k, s in enumerate(spans) if s is None]
        found = dict(zip(missing, listen([(d / f"{todo[k][0]}.wav", todo[k][2]) for k in missing], cfg.get("lang", "en"))))
        for k, (i, text, say) in enumerate(todo):
            S, how, lost = (spans[k], "given by the provider", "") if spans[k] else found[k]
            if text != say:  # written one way, said another: the words on screen share the time of the words said
                S, how = spread(words_of(text), S), how if len(words_of(text)) == len(S) else "estimated"
            old[i] = {"id": i, "mark": mark(i, text, say), "text": text, "seconds": round(seconds(d / f"{i}.wav"), 3), "timing": how, "lost": lost, "words": [[w, round(a, 3), round(b, 3)] for w, (a, b) in zip(words_of(text), S)]}
    L = [old[i] for i, _, _ in lines]
    (d / "words.json").write_text(json.dumps(L, ensure_ascii=False, indent=1) + "\n")
    (d / "voice.js").write_text("// written by `capy explain voice`: the lines and the second of every word. Change script.json, not this file.\nwindow.VOICE = " + json.dumps([{k: x[k] for k in ("id", "text", "seconds", "words")} for x in L], ensure_ascii=False).replace("</", "<\\/") + ";\n")
    page = folder / "page.html"
    if "voice/voice.js" not in page.read_text():
        page.write_text(page.read_text().replace('<script src="film.js">', '<script src="voice/voice.js"></script><script src="film.js">'))
    for x in L:
        info(f"  {x['id']:<12} {x['seconds']:5.2f} s  words: {x['timing']}" + (f"  to listen to, perhaps badly said: {x['lost']}" if x["lost"] else ""))
    info(f"{d / 'voice.js'}  ({len(L)} lines, {sum(x['seconds'] for x in L):.1f} s; {len(todo)} spoken now)\n  in film.js: say(\"{L[0]['id']}\", 1) places a line and returns its end; when(\"{L[0]['id']}\", \"{L[0]['words'][0][0]}\") is the second of a word")
    return 0
