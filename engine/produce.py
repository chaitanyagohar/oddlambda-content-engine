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


def _has_audio(path) -> bool:
    try:
        r = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        return "Audio:" in r.stderr
    except Exception:
        return True


def mix_audio(music: Path | None, sb: dict, info: dict, out: Path) -> Path:
    """Final soundtrack: music (ducked under voice and clips) + voice-over + clip sound + talking-head track.
    music=None gives the voice-only version (for adding a trending sound in Instagram)."""
    clips = [(i, sc) for i, sc in enumerate(sb["scenes"]) if sc.get("type") == "clip" and sc.get("audio", True) and sc.get("_source") and not sb.get("_talk")
             and _has_audio(sc["_source"])]               # silent screen recordings: keep the music up
    vo = (sb.get("_vo") or {}).get("track", [])
    talk = sb.get("_talk")
    if music is not None and not clips and not vo and not talk:
        return music
    args = [FFMPEG, "-y", "-loglevel", "error"]
    filt, labels, k = [], [], 0
    if music is not None:
        args += ["-i", str(music)]
        win = [(info["times"][i], info["times"][i] + info["durs"][i], sb.get("duck", 0.18)) for i, _ in clips]
        win += [(info["times"][v["scene"]] + v["lead"] - 0.1, info["times"][v["scene"]] + v["lead"] + v["dur"] + 0.15, (sb.get("_vo") or {}).get("duck", 0.22)) for v in vo]
        if talk: win += [(0, info["total"], talk.get("duck", 0.15))]
        chain = "[0:a]" + "".join(f"volume=enable='between(t,{a:.3f},{b:.3f})':volume={d}," for a, b, d in win) + "anull[m]"
        filt.append(chain); labels.append("[m]"); k = 1
    else:
        args += ["-f", "lavfi", "-t", f"{info['total']:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]; labels.append("[0:a]"); k = 1
    for i, sc in clips:
        args += ["-i", sc["_source"]]
        t0, d = info["times"][i], info["durs"][i]; ms = int(t0 * 1000)
        filt.append(f"[{k}:a]atrim=start={float(sc.get('srcStart', 0)):.3f}:duration={d:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.08,afade=t=out:st={max(0, d - 0.25):.3f}:d=0.25,"
                    f"aresample=48000,aformat=channel_layouts=stereo,volume={sc.get('volume', 1.4)},adelay={ms}|{ms}[c{k}]")
        labels.append(f"[c{k}]"); k += 1
    for v in vo:
        args += ["-i", v["file"]]
        ms = int((info["times"][v["scene"]] + v["lead"]) * 1000)
        filt.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,volume={(sb.get('_vo') or {}).get('volume', 1.0) * 1.6},adelay={ms}|{ms}[v{k}]")
        labels.append(f"[v{k}]"); k += 1
    if talk:
        args += ["-i", talk["file"]]
        filt.append(f"[{k}:a]atrim=start={talk.get('start', 0):.3f}:duration={info['total']:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,volume={talk.get('volume', 1.5)}[t{k}]")
        labels.append(f"[t{k}]"); k += 1
    filt.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=first,loudnorm=I=-14:TP=-2:LRA=11[out]")
    subprocess.run(args + ["-filter_complex", ";".join(filt), "-map", "[out]", "-ar", "48000", "-ac", "2", str(out)], check=True)
    return out


mix_clip_audio = mix_audio      # old name


def no_music(video: Path, sb: dict, info: dict, out: Path) -> Path:
    """Same video with only voice / clip sound (or silence): add a trending sound inside Instagram on top of it."""
    wav = mix_audio(None, sb, info, out.with_suffix(".wav"))
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(video), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(out)], check=True)
    wav.unlink(missing_ok=True)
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
    wav = mix_audio(wav, sb, info, build / f"{stem}-mix.wav")
    out = build / f"{stem}.mp4"
    render_video(pdir, raw, out, audio=wav, workers=workers, lang=lang, size=size)
    srt(sb, info, build / f"{stem}.srt")
    res = {"video": str(out), "music": str(wav), "duration": info["total"]}
    if (raw.get("nomusic", True)) and not size:
        res["nomusic"] = str(no_music(out, sb, info, build / f"{stem}-nomusic.mp4"))
    return res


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
        mixed = mix_audio(wav, r, info, out_dir / f"{name}-mix.wav")
        render_video(pdir, sb, o, audio=mixed, workers=workers)
        wav.unlink(missing_ok=True); mixed.unlink(missing_ok=True) if mixed != wav else None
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
    # hook test: a storyboard with "hooks": [scene, scene] also renders one version per alternative opening scene
    if want("reel") or want("cuts") or want("hooks"):
        out["hooks"] = []
        for f in [pdir / "reel.json", *sorted(pdir.glob("reel-*.json"))]:
            if not f.exists(): continue
            raw = load(f); alts = raw.get("hooks") or []
            if not alts: continue
            base = out.get("reel") if f.name == "reel.json" else next((c for c in out.get("cuts", []) if c["name"] == f.stem), None)
            label = lambda sc: " ".join(sc.get("lines", [])).replace("*", "").replace("^", "").replace("~", "")[:80] or sc.get("caption", "")
            if base: out["hooks"].append({"file": f.name, "variant": "A", "video": base["video"], "hook": label(raw["scenes"][0]), "base": True})
            for k, alt in enumerate(alts[:3]):
                v = "BCD"[k]
                r = reel(pdir, f.name, workers=workers, name=f"{f.stem}-hook{v}", overrides={"scenes": [alt] + raw["scenes"][1:], "hooks": []})
                out["hooks"].append({"file": f.name, "variant": v, "video": r["video"], "hook": label(alt)})
    if want("covers"): out["covers"] = stills(pdir, "covers.json", "covers")
    if want("carousel"): out["carousel"] = stills(pdir, "carousel.json", "carousel")
    if want("stories"): out["stories"] = stories(pdir)
    save(pdir / "build" / "outputs.json", out)
    return out
