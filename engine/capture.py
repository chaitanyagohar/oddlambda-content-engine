"""Capture a website (live Vercel URL or local preview) as reel-ready footage and extract its copy.

Output in <project>/captures/:
  d-<page>-<n>.jpg   desktop 1440x900 viewport frames at scroll positions
  m-<page>-<n>.jpg   mobile 390x844 @2x frames (780 px wide)
  t-<page>-0.jpg     tablet 768x1024 top frame
  mf-<page>.jpg      mobile full page (600 px wide) for phone-scroll scenes
  df-<page>.jpg      desktop full page (1200 px wide)
  index.json         list of everything captured
  content.json       titles, descriptions, headings, CTA texts, colours and fonts used (for copywriting & palette)
  sheet-desktop.jpg / sheet-mobile.jpg   contact sheets for choosing shots
"""
from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

from PIL import Image

from .util import save, slugify

# Common intro loaders/cookie banners/cursors to hide so captures show the real page
HIDE_CSS = """
#intro,#loader,#preloader,.preloader,.loader,.loading-screen,[class*="preloader"],[id*="preloader"],
#shift,.page-transition,.cursor,#cursor,[class*="cookie"],[id*="cookie"],[class*="consent"]{display:none!important}
html,body{scroll-behavior:auto!important}
"""
FRACS = [0, 0.12, 0.25, 0.4, 0.55, 0.7, 0.85]


async def _discover(page, url: str, limit: int) -> list[str]:
    hrefs = await page.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => a.href)")
    base = urlparse(url)
    seen, out = set(), [url.rstrip("/") or url]
    for h in hrefs:
        u = urlparse(h)
        if u.netloc != base.netloc or u.scheme not in ("http", "https"):
            continue
        p = u.path.rstrip("/") or "/"
        if re.search(r"\.(pdf|jpg|png|zip|xml|txt)$", p) or p in seen:
            continue
        seen.add(p)
        full = f"{u.scheme}://{u.netloc}{p}"
        if full.rstrip("/") not in out:
            out.append(full)
    return out[:limit]


def _name(url: str) -> str:
    p = urlparse(url).path.strip("/")
    return slugify(p.split("/")[-1]) if p else "home"


async def _settle(page, extra_css: str, init_wait: int):
    try:
        await page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    await page.add_style_tag(content=HIDE_CSS + (extra_css or ""))
    await page.keyboard.press("Escape")
    await page.wait_for_timeout(init_wait)
    # trigger lazy content / scroll animations once through the page
    h = await page.evaluate("document.documentElement.scrollHeight")
    for y in range(0, h, 700):
        await page.evaluate(f"window.scrollTo(0,{y})"); await page.wait_for_timeout(60)
    await page.evaluate("window.scrollTo(0,0)"); await page.wait_for_timeout(600)


async def _shoot(ctx, url, name, kind, out: Path, cfg, index):
    page = await ctx.new_page()
    if cfg.get("block"):
        await page.route("**/*", lambda r: r.abort() if any(d in r.request.url for d in cfg["block"]) else r.continue_())
    if cfg.get("init_script"):
        await page.add_init_script(cfg["init_script"])
    await page.goto(url, wait_until="domcontentloaded", timeout=60000)
    await _settle(page, cfg.get("css", ""), cfg.get("wait", 1500))
    H = await page.evaluate("document.documentElement.scrollHeight")
    vh = page.viewport_size["height"]
    if kind in ("d", "m"):
        for i, f in enumerate(cfg.get("fracs", FRACS)):
            y = int(f * max(0, H - vh)) if f <= 1 else int(f)
            await page.evaluate(f"window.scrollTo(0,{y})"); await page.wait_for_timeout(cfg.get("frame_wait", 900))
            p = out / f"{kind}-{name}-{i}.png"; await page.screenshot(path=str(p))
            index.append({"file": _jpg(p, 1440 if kind == "d" else 780), "page": name, "device": kind, "y": y})
        await page.evaluate("window.scrollTo(0,0)"); await page.wait_for_timeout(500)
        p = out / f"{kind}f-{name}.png"
        await page.screenshot(path=str(p), full_page=True)
        index.append({"file": _jpg(p, 1200 if kind == "d" else 600, q=84), "page": name, "device": kind + "f"})
    else:
        p = out / f"t-{name}-0.png"; await page.screenshot(path=str(p))
        index.append({"file": _jpg(p, 768), "page": name, "device": "t"})
    content = None
    if kind == "d":
        content = await page.evaluate("""() => {
          const t = s => [...document.querySelectorAll(s)].map(e => e.innerText.trim().replace(/\\s+/g,' ')).filter(Boolean);
          const meta = n => (document.querySelector(`meta[name="${n}"],meta[property="${n}"]`)||{}).content || '';
          const cols = {}; const fonts = {};
          [...document.querySelectorAll('body *')].slice(0, 1500).forEach(e => { const cs = getComputedStyle(e);
            [cs.color, cs.backgroundColor].forEach(c => { if (c && c !== 'rgba(0, 0, 0, 0)') cols[c] = (cols[c]||0)+1; });
            const f = cs.fontFamily.split(',')[0].replace(/["']/g,''); fonts[f] = (fonts[f]||0)+1; });
          return { url: location.href, title: document.title, description: meta('description'), ogImage: meta('og:image'),
            h1: t('h1'), h2: t('h2').slice(0, 20), h3: t('h3').slice(0, 30), buttons: t('a.btn, button, .btn').slice(0, 20),
            colors: Object.entries(cols).sort((a,b)=>b[1]-a[1]).slice(0,10).map(x=>x[0]),
            fonts: Object.entries(fonts).sort((a,b)=>b[1]-a[1]).slice(0,5).map(x=>x[0]), height: document.documentElement.scrollHeight };
        }""")
    await page.close()
    return content


def _jpg(png: Path, width: int, q=88) -> str:
    im = Image.open(png).convert("RGB")
    if im.width != width:
        im = im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)
    # keep extremely tall full pages decodable by Chromium
    if im.height > 30000:
        im = im.crop((0, 0, im.width, 30000))
    jp = png.with_suffix(".jpg"); im.save(jp, quality=q); png.unlink()
    return jp.name


def sheet(out: Path, files: list[str], name: str, cols: int, tw: int):
    ims = [Image.open(out / f) for f in files]
    if not ims:
        return
    th = int(tw * ims[0].height / ims[0].width)
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new("RGB", (cols * (tw + 6), rows * (th + 6)), "#777")
    for i, im in enumerate(ims):
        sh.paste(im.resize((tw, int(tw * im.height / im.width))).crop((0, 0, tw, th)), ((i % cols) * (tw + 6), (i // cols) * (th + 6)))
    sh.save(out / name, quality=80)


def capture(url: str, pdir: Path, pages: list[str] | None = None, limit=8, cfg: dict | None = None) -> dict:
    """Capture url (and up to `limit` same-site pages, or the explicit `pages` list)."""
    cfg = cfg or {}
    out = pdir / "captures"; out.mkdir(parents=True, exist_ok=True)

    async def main():
        from playwright.async_api import async_playwright
        index, content = [], []
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            d = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, reduced_motion=cfg.get("reduced_motion", "no-preference"))
            m = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            t = await b.new_context(viewport={"width": 768, "height": 1024}, device_scale_factor=1)
            probe = await d.new_page(); await probe.goto(url, wait_until="domcontentloaded", timeout=60000)
            urls = [urljoin(url, p) for p in pages] if pages else await _discover(probe, url, limit)
            await probe.close()
            for u in urls:
                n = _name(u)
                c = await _shoot(d, u, n, "d", out, cfg, index)
                if c: content.append(c)
                await _shoot(m, u, n, "m", out, cfg, index)
                if n == "home" or u == urls[0]:
                    await _shoot(t, u, n, "t", out, cfg, index)
            await b.close()
        return index, content

    index, content = asyncio.run(main())
    # Stack each page's mobile viewport frames into one tall strip (ms-<page>.jpg). Full-page screenshots of
    # 3D / fixed-canvas sites come out blank; the stack is what phone-scroll scenes should use there.
    for page in sorted({x["page"] for x in index if x["device"] == "m"}):
        frames = [out / x["file"] for x in index if x["device"] == "m" and x["page"] == page]
        ims = [Image.open(f).convert("RGB") for f in frames]
        ims = [im.resize((600, int(im.height * 600 / im.width))) for im in ims]
        st = Image.new("RGB", (600, sum(i.height for i in ims)), "white"); y = 0
        for im in ims: st.paste(im, (0, y)); y += im.height
        if st.height > 30000: st = st.crop((0, 0, 600, 30000))
        st.save(out / f"ms-{page}.jpg", quality=84)
        index.append({"file": f"ms-{page}.jpg", "page": page, "device": "ms"})
    save(out / "index.json", index)
    save(out / "content.json", content)
    sheet(out, [x["file"] for x in index if x["device"] == "d"], "sheet-desktop.jpg", 7, 300)
    sheet(out, [x["file"] for x in index if x["device"] == "m"], "sheet-mobile.jpg", 14, 150)
    return {"pages": len(content), "files": len(index)}
