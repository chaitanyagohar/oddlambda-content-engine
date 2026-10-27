"""Grab a real social post or article as an image for a project:  python -m engine grab <project> <link> [--name x]

Supported: X / Twitter, Threads, Instagram, LinkedIn (public posts, through their official embed views), YouTube
(video thumbnail) and any web article (headline screenshot + its share image).
Everything is saved in the project's assets/ and recorded in assets/media.json with the link, author, platform and
date, so scenes can credit it and news posts list it as a source. Only real, captured posts: never make up a post.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import re
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from PIL import Image, ImageChops

from .util import load, save, slugify

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"


def detect(url: str) -> dict:
    u = urlparse(url); host = u.netloc.lower().removeprefix("www.").removeprefix("m."); path = u.path
    if host in ("x.com", "twitter.com", "mobile.twitter.com") and (m := re.search(r"/([^/]+)/status/(\d+)", path)):
        return {"platform": "X", "author": "@" + m.group(1), "id": m.group(2),
                "embed": f"https://platform.twitter.com/embed/Tweet.html?id={m.group(2)}&theme=light&dnt=true&lang=en"}
    if host in ("threads.net", "threads.com") and (m := re.search(r"/(@[^/]+)/post/([^/?]+)", path)):
        return {"platform": "Threads", "author": m.group(1), "id": m.group(2), "embed": f"https://www.threads.net/{m.group(1)}/post/{m.group(2)}/embed"}
    if host == "instagram.com" and (m := re.search(r"/(p|reel|tv)/([^/?]+)", path)):
        return {"platform": "Instagram", "author": "", "id": m.group(2), "embed": f"https://www.instagram.com/{m.group(1)}/{m.group(2)}/embed/captioned/"}
    if host.endswith("linkedin.com"):
        m = re.search(r"(urn:li:(?:activity|share|ugcPost):\d+)", url) or re.search(r"activity-(\d+)", path)
        if m:
            urn = m.group(1) if m.group(1).startswith("urn:") else f"urn:li:activity:{m.group(1)}"
            return {"platform": "LinkedIn", "author": "", "id": urn, "embed": f"https://www.linkedin.com/embed/feed/update/{urn}"}
    if host in ("youtube.com", "youtu.be"):
        vid = parse_qs(u.query).get("v", [None])[0] if host == "youtube.com" else path.strip("/")
        if host == "youtube.com" and (m := re.search(r"/(shorts|live|embed)/([^/?]+)", path)): vid = m.group(2)
        if vid: return {"platform": "YouTube", "author": "", "id": vid, "thumb": [f"https://img.youtube.com/vi/{vid}/maxresdefault.jpg", f"https://img.youtube.com/vi/{vid}/hqdefault.jpg"]}
    return {"platform": "Web", "author": "", "id": "", "article": True}


def _trim(png: Path, pad: int = 24) -> None:
    """Cut away the empty page around the post (whatever colour the corner pixel is)."""
    im = Image.open(png).convert("RGB")
    bg = Image.new("RGB", im.size, im.getpixel((2, 2)))
    box = ImageChops.difference(im, bg).convert("L").point(lambda v: 255 if v > 12 else 0).getbbox()
    if box:
        l, t, r, b = box
        im = im.crop((max(0, l - pad), max(0, t - pad), min(im.width, r + pad), min(im.height, b + pad)))
    if im.height > 2600: im = im.crop((0, 0, im.width, 2600))
    im.save(png)


async def _shoot(meta: dict, url: str, out: Path, extra: Path) -> dict:
    from playwright.async_api import async_playwright
    found: dict = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 560 if not meta.get("article") else 1280, "height": 1400 if not meta.get("article") else 900},
                                  device_scale_factor=2, user_agent=UA, locale="en-US")
        page = await ctx.new_page()
        target = meta.get("embed") or url
        await page.goto(target, wait_until="domcontentloaded", timeout=60000)
        try: await page.wait_for_load_state("networkidle", timeout=15000)
        except Exception: pass
        await page.wait_for_timeout(2500)
        # hide cookie / consent banners
        await page.add_style_tag(content='[class*="cookie" i],[id*="cookie" i],[class*="consent" i],[id*="consent" i],[class*="gdpr" i]{display:none!important}')
        found = await page.evaluate("""() => {
          const m = n => (document.querySelector(`meta[property="${n}"],meta[name="${n}"]`) || {}).content || '';
          const t = document.querySelector('time');
          return { title: m('og:title') || document.title, site: m('og:site_name'), image: m('og:image'),
                   date: (t && (t.getAttribute('datetime') || t.textContent)) || m('article:published_time') || m('date') || '',
                   author: m('author') || m('article:author') || '' }; }""")
        if meta.get("article"):
            await page.screenshot(path=str(out))                       # the headline area as readers see it
            if found.get("image"):
                try:
                    r = await page.request.get(found["image"], timeout=30000)
                    if r.ok: extra.write_bytes(await r.body()); found["image_file"] = extra.name
                except Exception: pass
        else:
            await page.screenshot(path=str(out), full_page=True)
            _trim(out)
        await b.close()
    return found


def grab(pdir: Path, url: str, name: str | None = None) -> dict:
    meta = detect(url)
    assets = pdir / "assets"; assets.mkdir(exist_ok=True)
    base = slugify(name or f"{meta['platform']}-{meta.get('author', '').lstrip('@') or meta.get('id') or urlparse(url).netloc}")[:48] or "post"
    out = assets / f"post-{base}.png"; extra = assets / f"post-{base}-image.jpg"
    info: dict = {}
    if meta.get("thumb"):
        import requests
        for t in meta["thumb"]:
            r = requests.get(t, timeout=30)
            if r.ok and len(r.content) > 5000: out = out.with_suffix(".jpg"); out.write_bytes(r.content); break
        else: raise SystemExit("Couldn't download the YouTube thumbnail. Check the link.")
    else:
        info = asyncio.run(_shoot(meta, url, out, extra))
        if not out.exists() or Image.open(out).size[1] < 60:
            raise SystemExit("The post didn't load (private, deleted or needs a login?). Open the link in your browser to check.")
    date = (info.get("date") or "").strip()
    try: date = dt.datetime.fromisoformat(date.replace("Z", "+00:00")).date().isoformat() if date else ""
    except ValueError: pass
    rec = {"file": f"assets/{out.name}", "url": url, "platform": meta["platform"], "author": meta.get("author") or info.get("author") or info.get("site") or "",
           "title": (info.get("title") or "").strip()[:200], "date": date, "grabbed": dt.date.today().isoformat(),
           "credit": " · ".join(x for x in [meta.get("author") or info.get("site") or urlparse(url).netloc.removeprefix("www."), meta["platform"] if meta["platform"] != "Web" else ""] if x)}
    if info.get("image_file"): rec["image"] = f"assets/{info['image_file']}"
    w, h = Image.open(out).size; rec["size"] = [w, h]
    mf = assets / "media.json"
    media = [m for m in (load(mf) if mf.exists() else []) if m.get("url") != url] + [rec]
    save(mf, media)
    # news posts: every grabbed post is also a source
    pj = load(pdir / "project.json")
    if pj.get("kind") == "insight":
        src = pj.setdefault("sources", [])
        if not any(s.get("url") == url for s in src):
            src.append({"title": rec["title"] or f"{rec['credit']}", "url": url, "date": rec["date"] or rec["grabbed"]})
            save(pdir / "project.json", pj)
    return rec
