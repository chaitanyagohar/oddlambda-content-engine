"""Scroll recordings: real motion from 3D / animated websites, for the `clip` scene.

capture() takes still screenshots, which can't show WebGL, scroll-driven animation or page transitions.
record() opens the site in Chromium, gets past intro gates (same rules as capture), then scrolls smoothly with the mouse
wheel (so scroll-jacked / Lenis / 3D sites react as they do for a visitor) while recording, and saves
captures/scroll-desktop.mp4 (1440×900) and captures/scroll-mobile.mp4 (390×844) with the loading part trimmed off.

  python -m engine record <slug> [--seconds 14] [--click ENTER] [--wait 6000] [--speed 1.0] [--only desktop|mobile]
"""
from __future__ import annotations

import asyncio
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from .capture import HIDE_CSS, _pass_gate, launch_args
from .util import FFMPEG, load, save

SIZES = {"desktop": {"viewport": {"width": 1440, "height": 900}, "mobile": False},
         "mobile": {"viewport": {"width": 390, "height": 844}, "mobile": True}}


async def _record_one(b, url: str, kind: str, tmp: Path, cfg: dict, seconds: float, speed: float, log) -> tuple[Path, float, float]:
    ver = b.version.split(".")[0]
    ua = (f"Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{ver}.0.0.0 Mobile Safari/537.36" if SIZES[kind]["mobile"]
          else f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{ver}.0.0.0 Safari/537.36")
    vp = SIZES[kind]["viewport"]
    ctx = await b.new_context(viewport=vp, device_scale_factor=1, is_mobile=SIZES[kind]["mobile"], has_touch=SIZES[kind]["mobile"], user_agent=ua,
                              record_video_dir=str(tmp / kind), record_video_size=vp)
    t0 = time.monotonic()
    page = await ctx.new_page()
    await page.goto(url, wait_until="domcontentloaded", timeout=60000)
    try: await page.wait_for_load_state("networkidle", timeout=cfg.get("idle", 8000))
    except Exception: pass
    clicked = await _pass_gate(page, cfg)
    try: await page.add_style_tag(content=HIDE_CSS + (cfg.get("css") or ""))
    except Exception: pass
    await page.wait_for_timeout(int(cfg.get("wait", 5000 if clicked else 3500)))
    await page.mouse.move(vp["width"] / 2, vp["height"] / 2)
    start = time.monotonic() - t0
    # smooth wheel scrolling: ~ 60 px every 50 ms at speed 1 (≈ 1200 px/s); a short pause at the top first
    await page.wait_for_timeout(800)
    step, every = 40 * speed, 50
    end = time.monotonic() + seconds - 0.8
    while time.monotonic() < end:
        try: await asyncio.wait_for(page.mouse.wheel(0, step), 5)
        except asyncio.TimeoutError:
            log(f"  {kind}: the page stopped responding, keeping what was recorded"); break
        await page.wait_for_timeout(every)
    stop = time.monotonic() - t0
    video = page.video
    await ctx.close()
    path = Path(await video.path())
    log(f"  {kind}: recorded {stop - start:.1f}s" + (f" (pressed {', '.join(clicked)})" if clicked else ""))
    return path, start, stop


def record(url: str, pdir: Path, seconds: float = 14, cfg: dict | None = None, only: list[str] | None = None, speed: float = 1.0, log=print) -> dict:
    cfg = cfg or {}
    out = pdir / "captures"; out.mkdir(parents=True, exist_ok=True)
    kinds = only or ["desktop", "mobile"]
    tmp = Path(tempfile.mkdtemp(prefix="olrec-"))

    async def main():
        from playwright.async_api import async_playwright
        res = {}
        async with async_playwright() as pw:
            b = await pw.chromium.launch(args=launch_args(cfg.get("software")), headless=not cfg.get("headed"))
            async def one(k):
                try: res[k] = await asyncio.wait_for(_record_one(b, url, k, tmp, cfg, seconds, speed, log), seconds + 120)
                except asyncio.TimeoutError: log(f"  {k}: gave up, the site didn't respond (too heavy)")
                except Exception as ex: log(f"  {k}: could not record ({str(ex).splitlines()[0]})")
            for k in kinds: await one(k)          # one at a time: smooth motion, and heavy 3D sites don't freeze
            await b.close()
        return res

    try:
        raw = asyncio.run(main())
        files = {}
        for k, (src, start, stop) in raw.items():
            dst = out / f"scroll-{k}.mp4"
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", f"{start:.2f}", "-i", str(src), "-t", f"{max(1, stop - start - 0.3):.2f}",
                            "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-an", "-movflags", "+faststart", str(dst)], check=True)
            files[k] = dst.relative_to(pdir).as_posix()
            # a still from the middle, so the planner can see what the clip shows
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", f"{(stop - start) / 2:.2f}", "-i", str(dst), "-frames:v", "1", "-q:v", "3",
                            str(out / f"scroll-{k}-mid.jpg")], check=False)
        if files:
            pj = load(pdir / "project.json"); pj["recordings"] = {**pj.get("recordings", {}), **files, "seconds": seconds, "url": url}; save(pdir / "project.json", pj)
        return files
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
