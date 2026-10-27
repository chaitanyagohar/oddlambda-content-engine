"""Render storyboards to video (frame-accurate, parallel) or stills, using headless Chromium."""
from __future__ import annotations

import asyncio
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

from .util import BRANDS, FFMPEG, RUNTIME, brand_for, load, resolve_storyboard

STAGE = (RUNTIME / "stage.html").as_uri()
ARGS = ["--allow-file-access-from-files", "--disable-web-security", "--font-render-hinting=none", "--force-color-profile=srgb"]

# Encoding tuned for Instagram/Facebook Reels: H.264 High, 4:2:0, CFR, closed 2 s GOP, AAC-LC 48 kHz stereo.
def venc(fps: int) -> list[str]:
    g = str(fps * 2)
    return ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "8M", "-bufsize", "16M",
            "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", g, "-keyint_min", g, "-sc_threshold", "0",
            "-flags", "+cgop", "-r", str(fps)]


async def _open(pw, sb: dict, pdir: Path, brand_dir: Path):
    browser = await pw.chromium.launch(args=ARGS)
    W, H = sb.get("size", [1080, 1920])
    page = await browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
    errors: list[str] = []; missing: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and errors.append(m.text))
    def _failed(req):
        from urllib.parse import unquote, urlparse
        if req.url.startswith("file:") and Path(unquote(urlparse(req.url).path.lstrip("/") if __import__("os").name == "nt" else urlparse(req.url).path)).exists():
            return                                       # cancelled/restarted (e.g. video range requests), not missing
        name = req.url
        for root, label in ((pdir, ""), (brand_dir, "@brand/")):
            rp = Path(unquote(urlparse(root.as_uri()).path))
            up = Path(unquote(urlparse(req.url).path))
            try: name = label + up.relative_to(rp).as_posix(); break
            except ValueError: continue
        missing.append(name)
    page.on("requestfailed", _failed)
    await page.goto(STAGE)
    info = await page.evaluate("([sb, o]) => OLR.boot(sb, o)", [sb, {"base": pdir.as_uri() + "/", "brandBase": brand_dir.as_uri() + "/"}])
    if missing:
        raise RuntimeError(f"The storyboard uses {len(missing)} file(s) that aren't in this project ({pdir.name}): " + ", ".join(sorted(set(missing))[:8])
                           + ". Check you're in the right project, re-import Claude's files there, or capture the site again.")
    if errors:
        raise RuntimeError("Runtime error while booting storyboard: " + " | ".join(errors[:3]))
    return browser, page, info


def localize(obj, lang: str | None):
    """Swap every field that has a `<field>_<lang>` twin (e.g. lines_hi, body_hi). Works at any depth."""
    if not lang:
        return obj
    if isinstance(obj, list):
        return [localize(x, lang) for x in obj]
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k.endswith("_" + lang):
                continue
            alt = obj.get(f"{k}_{lang}")
            out[k] = localize(alt if alt is not None else v, lang)
        return out
    return obj


def clip_proxies(pdir: Path, sb: dict) -> dict:
    """Headless Chromium can't decode H.264, so each clip gets a VP9 .webm proxy (cached) for rendering.
    The original file is kept in `_source` so its audio can be mixed into the soundtrack."""
    import hashlib
    for sc in sb.get("scenes", []):
        if sc.get("type") != "clip" or not sc.get("video"): continue
        src = (pdir / sc["video"]).resolve()
        if not src.exists(): raise FileNotFoundError(f"Clip not found: {sc['video']}")
        sc["_source"] = str(src)
        if src.suffix.lower() == ".webm": continue
        key = hashlib.md5(f"{src}:{src.stat().st_mtime}".encode()).hexdigest()[:10]
        out = pdir / "build" / "clips" / f"{src.stem}-{key}.webm"
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(src), "-an", "-vf", "scale=720:-2", "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "34",
                            "-deadline", "realtime", "-cpu-used", "8", "-row-mt", "1", str(out)], check=True)
        sc["video"] = out.relative_to(pdir).as_posix()
    return sb


def prepare(pdir: Path, sb_or_path, lang: str | None = None, size=None) -> tuple[dict, Path]:
    sb = load(pdir / sb_or_path) if isinstance(sb_or_path, (str, Path)) else sb_or_path
    sb = localize(json.loads(json.dumps(sb)), lang)
    from .voice import apply as apply_voice
    sb = apply_voice(pdir, sb)                       # speak `vo` lines and fit scene lengths to them (cached)
    if sb.get("talk"):                               # talking head: the speaker's own audio runs under the whole reel
        tk = sb["talk"]; sb["_talk"] = {"file": str((pdir / tk["file"]).resolve()), "start": float(tk.get("start", 0)), "duck": tk.get("duck", 0.12), "volume": tk.get("volume", 1.5)}
    if size: sb["size"] = list(size)
    sb = resolve_storyboard(pdir, sb)
    sb = clip_proxies(pdir, sb)
    project = load(pdir / "project.json")
    _, bdir = brand_for(project)
    return sb, bdir


async def info_of(pdir: Path, sb: dict, bdir: Path) -> dict:
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b, _, info = await _open(pw, sb, pdir, bdir)
        await b.close()
    return info


async def _render_range(sb, pdir, bdir, fps, a, b, out: Path, quality=93):
    from playwright.async_api import async_playwright
    ff = subprocess.Popen([FFMPEG, "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
                           *venc(fps), "-an", str(out)], stdin=subprocess.PIPE)
    async with async_playwright() as pw:
        browser, page, info = await _open(pw, sb, pdir, bdir)
        for i in range(a, b):
            await page.evaluate("t => seekAsync(t)", i / fps)
            ff.stdin.write(await page.screenshot(type="jpeg", quality=quality))
        await browser.close()
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg failed while encoding frames")


def render_video(pdir: Path, sb_or_path, out: Path, audio: Path | None = None, fps: int | None = None, workers: int | None = None,
                 lang: str | None = None, size=None) -> dict:
    """Render a storyboard to MP4. Splits frames across parallel browsers and joins the segments losslessly."""
    sb, bdir = prepare(pdir, sb_or_path, lang=lang, size=size)
    fps = fps or sb.get("fps", 30)
    info = asyncio.run(info_of(pdir, sb, bdir))
    n = int(round(info["total"] * fps))
    workers = workers or max(1, min(4, (os.cpu_count() or 2)))
    seg = math.ceil(n / workers)
    out = Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        parts = []
        jobs = []
        for w in range(workers):
            a, b = w * seg, min(n, (w + 1) * seg)
            if a >= b:
                continue
            p = Path(td) / f"part{w:02d}.mp4"; parts.append(p)
            jobs.append(_render_range(sb, pdir, bdir, fps, a, b, p))

        async def all_jobs():
            await asyncio.gather(*jobs)
        asyncio.run(all_jobs())
        lst = Path(td) / "list.txt"
        lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
        silent = Path(td) / "video.mp4"
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(silent)], check=True)
        if audio:
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(silent), "-i", str(audio), "-c:v", "copy",
                            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest", "-movflags", "+faststart", str(out)], check=True)
        else:
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(silent), "-c", "copy", "-movflags", "+faststart", str(out)], check=True)
    info["frames"] = n
    info["fps"] = fps
    return info


async def _stills(sb, pdir, bdir, times: list[float], outs: list[Path], audit=False, fmt="jpeg"):
    from playwright.async_api import async_playwright
    issues = []
    async with async_playwright() as pw:
        browser, page, info = await _open(pw, sb, pdir, bdir)
        for i, (t, o) in enumerate(zip(times, outs)):
            await page.evaluate("t => seekAsync(t)", t)
            o.parent.mkdir(parents=True, exist_ok=True)
            if fmt == "png":
                await page.screenshot(path=str(o), type="png")
            else:
                await page.screenshot(path=str(o), type="jpeg", quality=93)
        if audit:
            for i in range(len(info["times"])):
                await page.evaluate(f"seek({info['settle'][i]})")
                issues += await page.evaluate(f"OLR.audit({i})")
        await browser.close()
    return info, issues


def render_stills(pdir: Path, sb_or_path, times: list[float] | str, outs: list[Path], audit=False, fmt="jpeg"):
    """times may be 'settle' (end of every scene) or a list of seconds."""
    sb, bdir = prepare(pdir, sb_or_path)
    if times == "settle":
        info = asyncio.run(info_of(pdir, sb, bdir))
        times = info["settle"]
    return asyncio.run(_stills(sb, pdir, bdir, list(times), [Path(o) for o in outs], audit=audit, fmt=fmt))


def render_slide(pdir: Path, base: dict, scene: dict, out: Path, size=None) -> list:
    """Render a single scene as a finished still (carousel slide, cover, story frame)."""
    sb = dict(base)
    sb["scenes"] = [dict(scene, **{"in": "none"})]
    if size:
        sb["size"] = size
    sb.setdefault("hud", False)
    sbr, bdir = prepare(pdir, sb)
    info = asyncio.run(info_of(pdir, sbr, bdir))
    _, issues = asyncio.run(_stills(sbr, pdir, bdir, [info["total"] - 0.02], [Path(out)], audit=True))
    return issues
