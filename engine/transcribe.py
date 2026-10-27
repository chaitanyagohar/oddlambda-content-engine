"""Speech to text with word timings, on this PC (faster-whisper; the model downloads once, ~150-500 MB).

Used for talking-head reels (word-by-word captions) and for your own voice recordings.
TRANSCRIBE_MODEL = base (fast) | small (default, better for Hinglish) | medium (best, slow).
"""
from __future__ import annotations

import hashlib
import os
import subprocess
from pathlib import Path

from .util import FFMPEG, load, save


def transcribe(media: Path, lang: str | None = None, cache_dir: Path | None = None) -> dict:
    cache_dir = cache_dir or media.parent
    key = hashlib.sha1(f"{media.name}:{media.stat().st_size}:{media.stat().st_mtime}:{lang}".encode()).hexdigest()[:12]
    out = cache_dir / f".transcript-{key}.json"
    if out.exists(): return load(out)
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise RuntimeError("Captions from speech need:  .venv\\Scripts\\python.exe -m pip install faster-whisper")
    wav = cache_dir / f".tmp-{key}.wav"
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(media), "-vn", "-ac", "1", "-ar", "16000", str(wav)], check=True)
    model = WhisperModel(os.environ.get("TRANSCRIBE_MODEL", "small"), device="cpu", compute_type="int8")
    segs, info = model.transcribe(str(wav), language=lang, word_timestamps=True, vad_filter=True)
    words, text = [], []
    for s in segs:
        text.append(s.text.strip())
        for w in s.words or []:
            words.append({"w": w.word.strip(), "t0": round(w.start, 3), "t1": round(w.end, 3)})
    wav.unlink(missing_ok=True)
    res = {"language": info.language, "duration": round(info.duration, 2), "text": " ".join(text), "words": [w for w in words if w["w"]]}
    save(out, res)
    return res
