"""Voice-over: speak each scene's `vo` text and fit the reel to it.

Storyboard:
  "voice": {"provider": "google", "voice": "en-IN-Chirp3-HD-Charon", "lang": "en-IN", "rate": 1.0, "lead": 0.3}
  scene:  "vo": "Google Meet now translates sixty-three languages, live."      (or "voFile": "assets/vo-3.webm" = your recording)
          "vo_hi": "…" for the Hindi version (like every other text field)

Providers (choose in Studio → Settings → Voice; storyboard "voice" overrides):
  google      Google Cloud Text-to-Speech (Chirp 3 HD, WaveNet, Neural2). Free monthly allowance. GOOGLE_TTS_KEY
  azure       Microsoft Azure Neural voices. Free tier. AZURE_SPEECH_KEY + AZURE_SPEECH_REGION
  elevenlabs  ElevenLabs (paid plan needed for business use). ELEVENLABS_API_KEY
  kokoro      Free, offline on this PC (downloads ~350 MB once). Good for drafts.
  none        no voice-over

What happens: every scene with `vo` is spoken (cached in build/vo, so nothing is generated twice), each scene is
lengthened to whole beats so the voice fits, word timings are stored for the word-by-word captions, and produce()
lays the voice track over the music, ducking the music under it.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import re
import subprocess
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from .util import FFMPEG, load, save

SR = 48000
DEFAULT_VOICES = {"google": ("en-IN-Chirp3-HD-Charon", "en-IN"), "azure": ("en-IN-PrabhatNeural", "en-IN"),
                  "elevenlabs": ("JBFqnCBsd6RMkjVDRZzb", "en"), "kokoro": ("am_michael", "en-us")}
KOKORO_DIR = Path(os.environ.get("KOKORO_DIR", Path.home() / ".oddlambda" / "kokoro"))
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"


def plain(text: str) -> str:
    """Storyboard markup → spoken text."""
    return re.sub(r"[*~^_]", "", text or "").replace("·", ",").strip()


def config(sb: dict) -> dict:
    v = dict(sb.get("voice") or {})
    prov = v.get("provider") or os.environ.get("VOICE_PROVIDER") or ""
    if not prov:
        prov = "google" if os.environ.get("GOOGLE_TTS_KEY") else "azure" if os.environ.get("AZURE_SPEECH_KEY") else \
               "elevenlabs" if os.environ.get("ELEVENLABS_API_KEY") else "kokoro"
    dv, dl = DEFAULT_VOICES.get(prov, ("", "en"))
    env_voice = os.environ.get("VOICE_NAME") if os.environ.get("VOICE_PROVIDER", "") in ("", prov) else None
    return {"provider": prov, "voice": v.get("voice") or env_voice or dv, "lang": v.get("lang") or os.environ.get("VOICE_LANG") or dl,
            "rate": float(v.get("rate") or os.environ.get("VOICE_RATE") or 1.0), "lead": float(v.get("lead", 0.3)), "tail": float(v.get("tail", 0.35)),
            "volume": float(v.get("volume", 1.0)), "duck": float(v.get("duck", 0.22))}


# ------------------------------------------------------------------ providers (each returns a WAV path, optional word timings)
def _to_wav(src: Path, out: Path, rate: float = 1.0) -> Path:
    af = f"atempo={rate}," if abs(rate - 1) > 0.01 else ""
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(src), "-af", f"{af}aresample={SR}", "-ac", "1", str(out)], check=True)
    return out


def _google(text, c, out: Path):
    import requests
    key = os.environ.get("GOOGLE_TTS_KEY")
    if not key: raise RuntimeError("Google voice needs GOOGLE_TTS_KEY (Studio → Settings → Voice).")
    body = {"input": {"text": text}, "voice": {"languageCode": c["lang"], "name": c["voice"]},
            "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": SR}}
    if abs(c["rate"] - 1) > 0.01: body["audioConfig"]["speakingRate"] = c["rate"]
    r = requests.post(f"https://texttospeech.googleapis.com/v1/text:synthesize?key={key}", json=body, timeout=60)
    if r.status_code >= 400: raise RuntimeError(f"Google voice error: {r.json().get('error', {}).get('message', r.text[:300])}")
    raw = out.with_suffix(".src.wav"); raw.write_bytes(base64.b64decode(r.json()["audioContent"]))
    _to_wav(raw, out); raw.unlink(missing_ok=True)
    return None


def _azure(text, c, out: Path):
    import requests
    from xml.sax.saxutils import escape
    key, region = os.environ.get("AZURE_SPEECH_KEY"), os.environ.get("AZURE_SPEECH_REGION", "centralindia")
    if not key: raise RuntimeError("Azure voice needs AZURE_SPEECH_KEY and AZURE_SPEECH_REGION (Studio → Settings → Voice).")
    pct = f"{(c['rate'] - 1) * 100:+.0f}%"
    ssml = f"<speak version='1.0' xml:lang='{c['lang']}'><voice name='{c['voice']}'><prosody rate='{pct}'>{escape(text)}</prosody></voice></speak>"
    r = requests.post(f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1", data=ssml.encode("utf-8"), timeout=60,
                      headers={"Ocp-Apim-Subscription-Key": key, "Content-Type": "application/ssml+xml",
                               "X-Microsoft-OutputFormat": "riff-48khz-16bit-mono-pcm", "User-Agent": "oddlambda-studio"})
    if r.status_code >= 400: raise RuntimeError(f"Azure voice error {r.status_code}: {r.text[:300] or 'check key and region'}")
    raw = out.with_suffix(".src.wav"); raw.write_bytes(r.content); _to_wav(raw, out); raw.unlink(missing_ok=True)
    return None


def _elevenlabs(text, c, out: Path):
    import requests
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key: raise RuntimeError("ElevenLabs needs ELEVENLABS_API_KEY (Studio → Settings → Voice).")
    body = {"text": text, "model_id": os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2"),
            "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "speed": c["rate"]}}
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{c['voice']}/with-timestamps?output_format=mp3_44100_128",
                      json=body, headers={"xi-api-key": key}, timeout=120)
    if r.status_code >= 400: raise RuntimeError(f"ElevenLabs error {r.status_code}: {r.text[:300]}")
    j = r.json(); raw = out.with_suffix(".src.mp3"); raw.write_bytes(base64.b64decode(j["audio_base64"]))
    _to_wav(raw, out); raw.unlink(missing_ok=True)
    al = j.get("alignment") or {}
    chars, st, en = al.get("characters", []), al.get("character_start_times_seconds", []), al.get("character_end_times_seconds", [])
    words, cur, t0, prev_end = [], "", None, 0.0
    for ch, a, b in zip(chars, st, en):
        if ch.isspace():
            if cur: words.append({"w": cur, "t0": t0, "t1": prev_end}); cur = ""
            continue
        if not cur: t0 = a
        cur += ch; prev_end = b
    if cur: words.append({"w": cur, "t0": t0, "t1": prev_end})
    return words or None


def _kokoro_model():
    from kokoro_onnx import Kokoro
    KOKORO_DIR.mkdir(parents=True, exist_ok=True)
    for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        p = KOKORO_DIR / f
        if not p.exists() or p.stat().st_size < 1_000_000:
            import requests
            print(f"Downloading the free offline voice ({f}, once)…")
            with requests.get(KOKORO_URL + f, stream=True, timeout=600) as r:
                r.raise_for_status()
                with open(p.with_suffix(".part"), "wb") as fh:
                    for chunk in r.iter_content(1 << 20): fh.write(chunk)
            p.with_suffix(".part").replace(p)
    return Kokoro(str(KOKORO_DIR / "kokoro-v1.0.onnx"), str(KOKORO_DIR / "voices-v1.0.bin"))


_KOKORO = None
def _kokoro(text, c, out: Path):
    global _KOKORO
    try:
        _KOKORO = _KOKORO or _kokoro_model()
    except ImportError:
        raise RuntimeError("The free offline voice needs:  .venv\\Scripts\\python.exe -m pip install kokoro-onnx")
    lang = c["lang"].lower()
    lang = "hi" if lang.startswith("hi") else "en-gb" if lang in ("en-gb", "en-uk") else "en-us"
    voice = c["voice"] if c["voice"] in _KOKORO.get_voices() else ("hm_omega" if lang == "hi" else "am_michael")
    s, sr = _KOKORO.create(text, voice=voice, speed=c["rate"], lang=lang)
    raw = out.with_suffix(".src.wav"); wavfile.write(raw, sr, (np.clip(s, -1, 1) * 32767).astype(np.int16))
    _to_wav(raw, out); raw.unlink(missing_ok=True)
    return None


PROVIDERS = {"google": _google, "azure": _azure, "elevenlabs": _elevenlabs, "kokoro": _kokoro}


# ------------------------------------------------------------------ timing helpers
def _duration(wav: Path) -> float:
    sr, a = wavfile.read(wav); return len(a) / sr


def _speech_span(wav: Path) -> tuple[float, float]:
    sr, a = wavfile.read(wav); a = a.astype(np.float32)
    if a.ndim > 1: a = a.mean(axis=1)
    win = int(sr * 0.02); n = len(a) // win
    if n < 2: return 0.0, len(a) / sr
    rms = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(axis=1))
    thr = max(rms.max() * 0.06, 1e-4); on = np.where(rms > thr)[0]
    return (on[0] * win / sr, (on[-1] + 1) * win / sr) if len(on) else (0.0, len(a) / sr)


def estimate_words(text: str, wav: Path) -> list[dict]:
    """Spread the words over the spoken part of the clip, weighted by length (good enough for captions)."""
    words = [w for w in plain(text).split() if w]
    if not words: return []
    a, b = _speech_span(wav)
    weights = [len(re.sub(r"\W", "", w)) + 1.5 for w in words]
    tot = sum(weights); t = a; out = []
    for w, k in zip(words, weights):
        d = (b - a) * k / tot; out.append({"w": w, "t0": round(t, 3), "t1": round(t + d, 3)}); t += d
    return out


# Monthly safety cap so paid-above-free services never bill you: Google Chirp 3 HD is free up to 1M characters/month,
# Azure neural up to 0.5M. The cap stops a little below (change with VOICE_MONTHLY_LIMIT; 0 = no cap).
CAPS = {"google": 950_000, "azure": 480_000}


def _budget(provider: str, n: int, add: bool = False):
    from .util import ROOT
    cap = int(os.environ.get("VOICE_MONTHLY_LIMIT") or CAPS.get(provider, 0))
    if not cap: return
    f = ROOT / ".voice-usage.json"; month = __import__("datetime").date.today().strftime("%Y-%m")
    use = load(f) if f.exists() else {}
    used = use.get(month, {}).get(provider, 0)
    if add:
        use.setdefault(month, {})[provider] = used + n; save(f, use); return
    if used + n > cap:
        raise RuntimeError(f"Voice-over paused: {used:,} of the {cap:,} free {provider} characters used this month. "
                           "Switch to the free offline voice in Settings → Voice-over, or raise VOICE_MONTHLY_LIMIT if you accept charges.")


def usage() -> dict:
    from .util import ROOT
    f = ROOT / ".voice-usage.json"; month = __import__("datetime").date.today().strftime("%Y-%m")
    return {"month": month, "used": (load(f) if f.exists() else {}).get(month, {}), "caps": CAPS}


def _cache_key(text, c) -> str:
    return hashlib.sha1(json.dumps([text, c["provider"], c["voice"], c["lang"], round(c["rate"], 3)], ensure_ascii=False).encode()).hexdigest()[:16]


def speak(pdir: Path, text: str, c: dict) -> dict:
    vo = pdir / "build" / "vo"; vo.mkdir(parents=True, exist_ok=True)
    key = _cache_key(text, c); wav = vo / f"{key}.wav"; meta = vo / f"{key}.json"
    if wav.exists() and meta.exists(): return load(meta)
    fn = PROVIDERS.get(c["provider"])
    if not fn: raise RuntimeError(f"Unknown voice provider '{c['provider']}'. Use google, azure, elevenlabs or kokoro.")
    _budget(c["provider"], len(plain(text)))
    words = fn(plain(text), c, wav)
    _budget(c["provider"], len(plain(text)), add=True)
    rec = {"file": str(wav), "dur": round(_duration(wav), 3), "words": words or estimate_words(text, wav), "text": text, "provider": c["provider"], "voice": c["voice"]}
    save(meta, rec)
    return rec


def recording(pdir: Path, src: str, text: str = "") -> dict:
    """Your own recording for a scene (any audio/video file, e.g. recorded in the Studio)."""
    vo = pdir / "build" / "vo"; vo.mkdir(parents=True, exist_ok=True)
    p = pdir / src
    key = hashlib.sha1(f"{src}:{p.stat().st_mtime}".encode()).hexdigest()[:16]
    wav = vo / f"rec-{key}.wav"
    if not wav.exists():
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(p), "-af", f"silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,aresample={SR}",
                        "-ac", "1", str(wav)], check=True)
    return {"file": str(wav), "dur": round(_duration(wav), 3), "words": estimate_words(text, wav) if text else [], "text": text, "provider": "recording"}


# ------------------------------------------------------------------ apply to a storyboard
def has_voice(sb: dict) -> bool:
    if (sb.get("voice") or {}).get("provider") == "none": return False
    return any(s.get("vo") or s.get("voFile") for s in sb.get("scenes", []))


def apply(pdir: Path, sb: dict, log=print) -> dict:
    """Speak every scene's vo, lengthen scenes to fit (whole beats), and attach timings. Returns the updated storyboard."""
    if not has_voice(sb): return sb
    c = config(sb); beat = 60 / (sb.get("bpm") or 120)
    track = []
    for i, s in enumerate(sb["scenes"]):
        if not (s.get("vo") or s.get("voFile")): continue
        rec = recording(pdir, s["voFile"], s.get("vo", "")) if s.get("voFile") else speak(pdir, s["vo"], c)
        need = c["lead"] + rec["dur"] + c["tail"]
        if "beats" in s or "dur" not in s:
            s["beats"] = max(int(s.get("beats") or 0), math.ceil(need / beat))
        else:
            s["dur"] = max(float(s["dur"]), need)
        s["voWords"] = [dict(w, t0=round(w["t0"] + c["lead"], 3), t1=round(w["t1"] + c["lead"], 3)) for w in rec["words"]]
        if not s.get("caption"): s["caption"] = plain(s.get("vo", ""))
        track.append({"scene": i, "file": rec["file"], "dur": rec["dur"], "lead": c["lead"]})
    sb["_vo"] = {"track": track, "volume": c["volume"], "duck": c["duck"], "provider": c["provider"]}
    sb.setdefault("subs", True)                 # voiced reels get word-by-word captions unless turned off
    return sb


def voices(provider: str, lang: str = "") -> list[dict]:
    """List voices for the Studio's voice picker."""
    import requests
    if provider == "google":
        key = os.environ.get("GOOGLE_TTS_KEY")
        if not key: return []
        r = requests.get("https://texttospeech.googleapis.com/v1/voices", params={"key": key, **({"languageCode": lang} if lang else {})}, timeout=30).json()
        return sorted(({"name": v["name"], "lang": v["languageCodes"][0], "gender": v.get("ssmlGender", "")} for v in r.get("voices", [])),
                      key=lambda v: (0 if "Chirp3-HD" in v["name"] else 1 if "Neural2" in v["name"] else 2 if "Wavenet" in v["name"] else 3, v["name"]))
    if provider == "azure":
        key, region = os.environ.get("AZURE_SPEECH_KEY"), os.environ.get("AZURE_SPEECH_REGION", "centralindia")
        if not key: return []
        r = requests.get(f"https://{region}.tts.speech.microsoft.com/cognitiveservices/voices/list", headers={"Ocp-Apim-Subscription-Key": key}, timeout=30).json()
        return [{"name": v["ShortName"], "lang": v["Locale"], "gender": v.get("Gender", "")} for v in r if not lang or v["Locale"].lower().startswith(lang.lower())]
    if provider == "elevenlabs":
        key = os.environ.get("ELEVENLABS_API_KEY")
        if not key: return []
        r = requests.get("https://api.elevenlabs.io/v1/voices", headers={"xi-api-key": key}, timeout=30).json()
        return [{"name": v["voice_id"], "lang": (v.get("labels") or {}).get("accent", ""), "gender": (v.get("labels") or {}).get("gender", ""), "label": v.get("name")} for v in r.get("voices", [])]
    if provider == "kokoro":
        en = ["af_heart", "af_bella", "af_nicole", "af_sarah", "am_michael", "am_adam", "am_eric", "am_liam", "bf_emma", "bm_george", "bm_daniel"]
        hi = ["hf_alpha", "hf_beta", "hm_omega", "hm_psi"]
        return [{"name": v, "lang": "hi" if v[0] == "h" else "en", "gender": "female" if v[1] == "f" else "male"} for v in (hi if lang.startswith("hi") else en + hi)]
    return []


def preview(pdir: Path, file: str = "reel.json", lang: str | None = None) -> dict:
    """Generate the voice for a storyboard and write one listenable track: build/vo/preview-<file>.wav."""
    from .render import localize
    sb = localize(load(pdir / file), lang)
    sb = apply(pdir, sb)
    if not sb.get("_vo"): return {"track": None, "message": "No scene has a `vo` line."}
    beat = 60 / (sb.get("bpm") or 120); t = sb.get("start", 0); times = []
    for s in sb["scenes"]:
        times.append(t); t += s["beats"] * beat if "beats" in s else s.get("dur", 3)
    total = t; out = pdir / "build" / "vo" / f"preview-{Path(file).stem}.wav"
    mix = np.zeros(int(total * SR) + SR, dtype=np.float32)
    for tr in sb["_vo"]["track"]:
        sr, a = wavfile.read(tr["file"]); a = a.astype(np.float32) / 32768
        st = int((times[tr["scene"]] + tr["lead"]) * SR); mix[st: st + len(a)] += a[: len(mix) - st]
    wavfile.write(out, SR, (np.clip(mix, -1, 1) * 32767).astype(np.int16))
    return {"track": str(out), "total": round(total, 2), "scenes": [{"scene": tr["scene"] + 1, "dur": tr["dur"]} for tr in sb["_vo"]["track"]], "provider": sb["_vo"]["provider"]}
