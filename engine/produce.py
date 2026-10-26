"""Produce every deliverable for a project: reel (+music, +subtitles), covers, carousel, stories."""
from __future__ import annotations

import asyncio
import shutil
import subprocess
from pathlib import Path

from .music import compose, plan_from
from .render import info_of, prepare, render_slide, render_video, render_stills
from .util import FFMPEG, load, save


def srt(sb: dict, info: dict, out: Path):
    def ts(s):
        ms = int(round(s * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); se, ms = divmod(ms, 1000)
        return f"{h:02}:{m:02}:{se:02},{ms:03}"
    rows, k = [], 1
    for i, s in enumerate(sb["scenes"]):
        cap = s.get("caption") or " ".join(x.replace("*", "").replace("~", "").replace("_", "").replace("^", "") for x in s.get("lines", []))
        if not cap: continue
        t, d = info["times"][i], info["durs"][i]
        rows.append(f"{k}\n{ts(t + 0.2)} --> {ts(t + d - 0.05)}\n{cap}\n"); k += 1
    out.write_text("\n".join(rows), encoding="utf-8")


def mix_clip_audio(music: Path, sb: dict, info: dict, out: Path) -> Path:
    """Duck the music under every clip that has `audio` (default on) and lay the clip's own sound on top."""
    clips = [(i, sc) for i, sc in enumerate(sb["scenes"]) if sc.get("type") == "clip" and sc.get("audio", True) and sc.get("_source")]
    if not clips:
        return music
    args = [FFMPEG, "-y", "-loglevel", "error", "-i", str(music)]
    duck = "+".join(f"between(t,{info['times'][i]:.3f},{info['times'][i] + info['durs'][i]:.3f})" for i, _ in clips)
    filt = [f"[0:a]volume=enable='{duck}':volume={sb.get('duck', 0.18)}[m]"]
    labels = ["[m]"]
    for k, (i, sc) in enumerate(clips, start=1):
        args += ["-i", sc["_source"]]
        t0, d = info["times"][i], info["durs"][i]
        ms = int(t0 * 1000)
        filt.append(f"[{k}:a]atrim=start={float(sc.get('srcStart', 0)):.3f}:duration={d:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.08,afade=t=out:st={max(0, d - 0.25):.3f}:d=0.25,"
                    f"aresample=48000,aformat=channel_layouts=stereo,volume={sc.get('volume', 1.4)},adelay={ms}|{ms}[c{k}]")
        labels.append(f"[c{k}]")
    filt.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=first,loudnorm=I=-14:TP=-2:LRA=11[out]")
    subprocess.run(args + ["-filter_complex", ";".join(filt), "-map", "[out]", "-ar", "48000", "-ac", "2", str(out)], check=True)
    return out


def reel(pdir: Path, file="reel.json", workers=None, lang: str | None = None, size=None, name: str | None = None, overrides: dict | None = None) -> dict:
    raw = load(pdir / file)
    if overrides: raw.update(overrides)
    sb, bdir = prepare(pdir, raw, lang=lang, size=size)
    info = asyncio.run(info_of(pdir, sb, bdir))
    m = sb.get("music", {})
    build = pdir / "build"; build.mkdir(exist_ok=True)
    stem = name or (Path(file).stem + (f".{lang}" if lang else ""))
    wav = compose(plan_from(info, sb), m.get("preset", "drive"), m.get("seed", 7), m.get("key", "A"), m.get("mode"), sb.get("bpm"), build / f"{stem}-music.wav")
    wav = mix_clip_audio(wav, sb, info, build / f"{stem}-mix.wav")
    out = build / f"{stem}.mp4"
    render_video(pdir, raw, out, audio=wav, workers=workers, lang=lang, size=size)
    srt(sb, info, build / f"{stem}.srt")
    return {"video": str(out), "music": str(wav), "duration": info["total"]}


def ads(pdir: Path, workers=None) -> list[dict]:
    """Ad version of the short cut (or the reel) at 4:5 for feed ads. Scenes re-lay themselves out per size."""
    src = "reel-short.json" if (pdir / "reel-short.json").exists() else "reel.json"
    out = []
    for size, nm in (([1080, 1350], "ad-4x5"),):          # 4:5 for feed ads; the 9:16 reel already covers Reels/Stories ads
        out.append(dict(reel(pdir, src, workers=workers, size=size, name=nm, overrides={"hud": False}), name=nm, size=size))
    return out


def stills(pdir: Path, file: str, sub: str) -> list[dict]:
    """covers.json / carousel.json: {"base": {...}, "items"|"slides": [{"name", "size"?, "scene"} | scene]}"""
    if not (pdir / file).exists():
        return []
    spec = load(pdir / file)
    base = spec.get("base", {})
    items = spec.get("items") or [{"name": f"slide-{i + 1:02d}", "scene": s} for i, s in enumerate(spec.get("slides", []))]
    out_dir = pdir / "build" / sub; shutil.rmtree(out_dir, ignore_errors=True); out_dir.mkdir(parents=True)
    res = []
    for it in items:
        o = out_dir / f"{it['name']}.jpg"
        issues = render_slide(pdir, base, it["scene"], o, size=it.get("size"))
        res.append({"file": str(o), "issues": issues, "alt": it.get("alt", "")})
    return res


def stories(pdir: Path, file="stories.json", workers=2) -> list[dict]:
    if not (pdir / file).exists():
        return []
    spec = load(pdir / file)
    base = spec.get("base", {})
    out_dir = pdir / "build" / "stories"; shutil.rmtree(out_dir, ignore_errors=True); out_dir.mkdir(parents=True)
    res = []
    for it in spec["items"]:
        sb = dict(base); sb.update({k: v for k, v in it.items() if k not in ("name", "still")})
        sb.setdefault("size", [1080, 1920]); sb.setdefault("hud", False)
        name = it["name"]
        if it.get("still"):
            o = out_dir / f"{name}.jpg"
            render_slide(pdir, sb, sb["scenes"][-1], o)
            res.append({"file": str(o), "type": "image"})
            continue
        r, bdir = prepare(pdir, sb)
        info = asyncio.run(info_of(pdir, r, bdir))
        m = r.get("music", {})
        wav = compose(plan_from(info, r), m.get("preset", "drive"), m.get("seed", 7), m.get("key", "A"), m.get("mode"), r.get("bpm"), out_dir / f"{name}.wav")
        o = out_dir / f"{name}.mp4"
        render_video(pdir, sb, o, audio=wav, workers=workers)
        wav.unlink(missing_ok=True)
        poster = out_dir / f"{name}.jpg"
        render_stills(pdir, sb, [info["settle"][-1]], [poster])
        res.append({"file": str(o), "poster": str(poster), "type": "video", "duration": info["total"]})
    return res


def all_outputs(pdir: Path, workers=None, only: list[str] | None = None, langs: list[str] | None = None) -> dict:
    import shutil
    if not (shutil.which(FFMPEG) or Path(FFMPEG).exists()):
        raise SystemExit("ffmpeg (needed to make video and music) isn't installed or can't be found.\n"
                         "Fix: run Setup.bat again, or in PowerShell: .\\.venv\\Scripts\\python.exe -m pip install static-ffmpeg\n"
                         "or: winget install --id Gyan.FFmpeg -e   then restart the Studio.")
    prev = pdir / "build" / "outputs.json"
    out = load(prev) if (only and prev.exists()) else {}
    project = load(pdir / "project.json")
    if project.get("kind") == "audit":                      # private prospect video: reel only, never posted
        out["reel"] = reel(pdir, workers=workers); save(pdir / "build" / "outputs.json", out); return out
    want = lambda k: not only or k in only
    langs = langs if langs is not None else project.get("languages", [])
    if want("lang") or (not only and langs):
        out["lang"] = [dict(reel(pdir, workers=workers, lang=lg), lang=lg) for lg in langs if (pdir / "reel.json").exists()]
    if want("ads") or (not only and project.get("ads")):
        out["ads"] = ads(pdir, workers)
    if want("reel") and (pdir / "reel.json").exists(): out["reel"] = reel(pdir, workers=workers)
    # extra cuts: reel-short.json, reel-teaser.json, … (e.g. a 15–30 s version for reach)
    if want("reel") or want("cuts"):
        out["cuts"] = [dict(reel(pdir, f.name, workers=workers), name=f.stem) for f in sorted(pdir.glob("reel-*.json"))]
    if want("covers"): out["covers"] = stills(pdir, "covers.json", "covers")
    if want("carousel"): out["carousel"] = stills(pdir, "carousel.json", "carousel")
    if want("stories"): out["stories"] = stories(pdir)
    save(pdir / "build" / "outputs.json", out)
    return out
