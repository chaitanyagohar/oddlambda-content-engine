"""Produce every deliverable for a project: reel (+music, +subtitles), covers, carousel, stories."""
from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

from .music import compose, plan_from
from .render import info_of, prepare, render_slide, render_video, render_stills
from .util import load, save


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


def reel(pdir: Path, file="reel.json", workers=None) -> dict:
    raw = load(pdir / file)
    sb, bdir = prepare(pdir, raw)
    info = asyncio.run(info_of(pdir, sb, bdir))
    m = sb.get("music", {})
    build = pdir / "build"; build.mkdir(exist_ok=True)
    wav = compose(plan_from(info, sb), m.get("preset", "drive"), m.get("seed", 7), m.get("key", "A"), m.get("mode"), sb.get("bpm"), build / f"{Path(file).stem}-music.wav")
    out = build / f"{Path(file).stem}.mp4"
    render_video(pdir, raw, out, audio=wav, workers=workers)
    srt(sb, info, build / f"{Path(file).stem}.srt")
    return {"video": str(out), "music": str(wav), "duration": info["total"]}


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


def all_outputs(pdir: Path, workers=None, only: list[str] | None = None) -> dict:
    prev = pdir / "build" / "outputs.json"
    out = load(prev) if (only and prev.exists()) else {}
    want = lambda k: not only or k in only
    if want("reel") and (pdir / "reel.json").exists(): out["reel"] = reel(pdir, workers=workers)
    # extra cuts: reel-short.json, reel-teaser.json, … (e.g. a 15–30 s version for reach)
    if want("reel") or want("cuts"):
        out["cuts"] = [dict(reel(pdir, f.name, workers=workers), name=f.stem) for f in sorted(pdir.glob("reel-*.json"))]
    if want("covers"): out["covers"] = stills(pdir, "covers.json", "covers")
    if want("carousel"): out["carousel"] = stills(pdir, "carousel.json", "carousel")
    if want("stories"): out["stories"] = stories(pdir)
    save(pdir / "build" / "outputs.json", out)
    return out
