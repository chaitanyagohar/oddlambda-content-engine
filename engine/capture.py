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
# Intro gates ("ENTER", "Explore", cookie "Accept") that hide the real site until clicked
GATE_RE = r"^\s*(enter|enter site|enter the site|enter experience|explore|start|begin|discover|continue|accept|accept all|allow all|agree|i agree|got it|ok)\s*[→›>]*\s*$"
SKIP_PAGES = re.compile(r"/(cookies?|cookie-policy|privacy|privacy-policy|terms|terms-and-conditions|legal|sitemap|imprint|disclaimer)(/|$)", re.I)
LAUNCH_ARGS = ["--ignore-gpu-blocklist", "--enable-unsafe-swiftshader", "--use-angle=swiftshader", "--enable-webgl"]   # software 3D (servers)
GPU_ARGS = ["--ignore-gpu-blocklist", "--enable-gpu-rasterization", "--enable-webgl"]                                       # your graphics card


def launch_args(software: bool | None = None) -> list[str]:
    """3D sites render many times faster (and recordings play smoother) on the PC's graphics card.
    CAPTURE_GPU=0 (default): software 3D, slower but reliable; 1 or auto = graphics card (auto: not on Linux servers)."""
    import os, sys
    if software is None:
        mode = os.environ.get("CAPTURE_GPU", "0")          # graphics card is opt-in: headless Chromium on some PCs hangs on WebGL
        software = mode == "0" or (mode == "auto" and sys.platform.startswith("linux"))
    return LAUNCH_ARGS if software else GPU_ARGS


async def _discover(page, url: str, limit: int) -> list[str]:
    hrefs = await page.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => a.href)")
    base = urlparse(url)
    seen, out = set(), [url.rstrip("/") or url]
    for h in hrefs:
        u = urlparse(h)
        if u.netloc != base.netloc or u.scheme not in ("http", "https"):
            continue
        p = u.path.rstrip("/") or "/"
        if re.search(r"\.(pdf|jpg|png|zip|xml|txt)$", p) or p in seen or SKIP_PAGES.search(p + "/"):
            continue
        seen.add(p)
        full = f"{u.scheme}://{u.netloc}{p}"
        if full.rstrip("/") not in out:
            out.append(full)
    return out[:limit]


def _name(url: str) -> str:
    p = urlparse(url).path.strip("/")
    return slugify(p.split("/")[-1]) if p else "home"


FIND_JS = """(want) => {
  want = want.toLowerCase().replace(/\\s+/g, ' ').trim();
  const txt = e => ((e.innerText || e.textContent || e.getAttribute('aria-label') || '') + '').replace(/\\s+/g, ' ').trim().toLowerCase();
  const all = [...document.querySelectorAll('body *')].filter(e => txt(e) === want || (e.getAttribute('aria-label') || '').toLowerCase().trim() === want);
  const leaf = all.filter(e => ![...e.children].some(c => all.includes(c)));
  for (const e of leaf) { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
    if (r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none') return [r.x + r.width / 2, r.y + r.height / 2]; }
  return null; }"""
VISIBLE_TEXTS_JS = """() => [...new Set([...document.querySelectorAll('body *')].filter(e => !e.children.length && e.getBoundingClientRect().width > 0)
  .map(e => (e.innerText || '').trim()).filter(t => t && t.length < 30))].slice(0, 25)"""
AUTO_WORDS = ["enter", "enter site", "enter the site", "enter experience", "explore", "start", "begin", "discover", "continue",
              "accept", "accept all", "allow all", "agree", "i agree", "got it", "ok"]


async def _pass_gate(page, cfg) -> list[str]:
    """Press intro gates: the texts in cfg["click"] (waiting up to 20 s for them to appear), then, unless auto_enter is false,
    any visible ENTER / Explore / Accept element. Uses a real mouse click at the element's position, so it works for
    styled divs, spans and canvas overlays too."""
    clicked = []
    texts = [t for t in (cfg.get("click") or []) if t]
    for t in texts:
        pos = None
        for _ in range(40):
            pos = await page.evaluate(FIND_JS, t)
            if pos: break
            await page.wait_for_timeout(500)
        if pos:
            await page.mouse.move(pos[0], pos[1]); await page.wait_for_timeout(200)
            await page.mouse.click(pos[0], pos[1]); clicked.append(t); await page.wait_for_timeout(1500)
        else:
            print(f"  could not find '{t}' on the page. Visible texts: {await page.evaluate(VISIBLE_TEXTS_JS)}")
    if cfg.get("auto_enter", True) and not clicked:
        for _ in range(2):          # e.g. cookie notice, then an ENTER gate
            hit = False
            for w in AUTO_WORDS:
                pos = await page.evaluate(FIND_JS, w)
                if pos:
                    await page.mouse.click(pos[0], pos[1]); clicked.append(w); hit = True; await page.wait_for_timeout(1500); break
            if not hit: break
    return clicked


async def _settle(page, cfg: dict):
    try:
        await page.wait_for_load_state("networkidle", timeout=cfg.get("idle", 8000))   # 3D sites keep streaming: don't wait forever
    except Exception:
        pass
    clicked = await _pass_gate(page, cfg)
    await page.add_style_tag(content=HIDE_CSS + (cfg.get("css") or ""))
    await page.keyboard.press("Escape")
    await page.wait_for_timeout(cfg.get("wait", 4000 if clicked else 1500))
    if clicked:
        try: await page.wait_for_load_state("networkidle", timeout=cfg.get("idle", 8000))
        except Exception: pass
    # trigger lazy content / scroll animations once through the page
    h = await page.evaluate("document.documentElement.scrollHeight")
    for y in range(0, h, 700):
        await page.evaluate(f"window.scrollTo(0,{y})"); await page.wait_for_timeout(60)
    await page.evaluate("window.scrollTo(0,0)"); await page.wait_for_timeout(600)
    return clicked


async def _shoot(ctx, url, name, kind, out: Path, cfg, index):
    page = await ctx.new_page()
    if cfg.get("block"):
        await page.route("**/*", lambda r: r.abort() if any(d in r.request.url for d in cfg["block"]) else r.continue_())
    if cfg.get("init_script"):
        await page.add_init_script(cfg["init_script"])
    for attempt in range(3):          # ride out brief network / DNS hiccups
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=60000); break
        except Exception as ex:
            if attempt == 2: await page.close(); raise
            print(f"  {name} ({kind}): {str(ex).splitlines()[0]} — retrying"); await page.wait_for_timeout(4000)
    clicked = await _settle(page, cfg)
    if clicked and kind == "d": print(f"  {name}: clicked intro gate {clicked}")
    H = await page.evaluate("document.documentElement.scrollHeight")
    vh = page.viewport_size["height"]
    # Sites with virtual / scroll-jacked scrolling (3D, Lenis, GSAP ScrollTrigger pins) don't grow the page:
    # drive them with real mouse-wheel input instead of scrollTo.
    wheel = cfg.get("wheel", "auto")
    if wheel == "auto":      # does normal scrolling move anything?
        await page.evaluate(f"window.scrollTo(0,{vh})"); await page.wait_for_timeout(150)
        moved = await page.evaluate("window.scrollY") > 10
        await page.evaluate("window.scrollTo(0,0)"); await page.wait_for_timeout(150)
        wheel = not moved
    wheel = wheel is True
    if kind in ("d", "m"):
        if wheel:
            vw = page.viewport_size["width"]
            await page.mouse.move(vw / 2, vh / 2)
            n = cfg.get("wheel_frames", 10); step = cfg.get("wheel_step", 600 if kind == "d" else 500)
            prev = None; same = 0; k = 0
            for i in range(n):
                if i:
                    for _ in range(4): await page.mouse.wheel(0, step / 4); await page.wait_for_timeout(110)
                await page.wait_for_timeout(cfg.get("frame_wait", 1400))
                p = out / f"{kind}-{name}-{k}.png"; await page.screenshot(path=str(p), timeout=45000)
                im = Image.open(p).convert("L").resize((64, 40))
                if prev is not None and sum(abs(a - b) for a, b in zip(im.getdata(), prev.getdata())) / 2560 < 1.5:
                    p.unlink(); same += 1
                    if same >= 2: break        # reached the end of the experience
                    continue
                prev = im; same = 0
                index.append({"file": _jpg(p, 1440 if kind == "d" else 780), "page": name, "device": kind, "y": i * step, "wheel": True}); k += 1
        else:
            for i, f in enumerate(cfg.get("fracs", FRACS)):
                y = int(f * max(0, H - vh)) if f <= 1 else int(f)
                await page.evaluate(f"window.scrollTo(0,{y})"); await page.wait_for_timeout(cfg.get("frame_wait", 900))
                p = out / f"{kind}-{name}-{i}.png"; await page.screenshot(path=str(p), timeout=45000)
                index.append({"file": _jpg(p, 1440 if kind == "d" else 780), "page": name, "device": kind, "y": y})
        await page.evaluate("window.scrollTo(0,0)"); await page.wait_for_timeout(500)
        p = out / f"{kind}f-{name}.png"
        await page.screenshot(path=str(p), full_page=True, timeout=45000)
        index.append({"file": _jpg(p, 1200 if kind == "d" else 600, q=84), "page": name, "device": kind + "f"})
    else:
        p = out / f"t-{name}-0.png"; await page.screenshot(path=str(p), timeout=45000)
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


def capture(url: str, pdir: Path, pages: list[str] | None = None, limit=8, cfg: dict | None = None, prefix: str = "") -> dict:
    """Capture url (and up to `limit` same-site pages, or the explicit `pages` list).
    prefix (e.g. "before-") captures into captures/ with every file name prefixed, e.g. an old site before a redesign."""
    cfg = cfg or {}
    if prefix:
        import shutil
        tmp = pdir / "captures" / "_tmpproj"; shutil.rmtree(tmp, ignore_errors=True)
        res = capture(url, tmp, pages, limit, cfg)
        src = pdir / "captures" / "_tmpproj" / "captures"
        for f in src.iterdir(): shutil.move(str(f), str(pdir / "captures" / (prefix + f.name)))
        shutil.rmtree(pdir / "captures" / "_tmpproj", ignore_errors=True)
        return res
    out = pdir / "captures"; out.mkdir(parents=True, exist_ok=True)

    async def main():
        from playwright.async_api import async_playwright
        index, content = [], []
        async with async_playwright() as pw:
            b = await pw.chromium.launch(args=launch_args(cfg.get("software")), headless=not cfg.get("headed"))
            ver = b.version.split(".")[0]   # look like a normal browser: some sites hold back 3D for "HeadlessChrome"
            ua_d = f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{ver}.0.0.0 Safari/537.36"
            ua_m = f"Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{ver}.0.0.0 Mobile Safari/537.36"
            d = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, user_agent=ua_d, reduced_motion=cfg.get("reduced_motion", "no-preference"))
            m = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=ua_m)
            t = await b.new_context(viewport={"width": 768, "height": 1024}, device_scale_factor=1, user_agent=ua_d)
            probe = await d.new_page(); await probe.goto(url, wait_until="domcontentloaded", timeout=60000)
            try: await probe.wait_for_load_state("networkidle", timeout=12000)
            except Exception: pass
            await _pass_gate(probe, cfg); await probe.wait_for_timeout(1500)
            urls = [urljoin(url, p) for p in pages] if pages else await _discover(probe, url, limit)
            await probe.close()
            hung = []

            async def one(ctx, u, n, kind):
                if hung: return                    # the site already froze once: don't burn minutes on its other pages
                try:
                    c = await asyncio.wait_for(_shoot(ctx, u, n, kind, out, cfg, index), cfg.get("page_timeout", 150))
                    if c: content.append(c)
                except asyncio.TimeoutError:
                    hung.append(n); print(f"  skipped {n} ({kind}): the page took too long (heavy 3D?) · skipping the rest of this site")
                    for pg in list(ctx.pages):
                        try: await pg.close()
                        except Exception: pass
                except Exception as ex:
                    print(f"  skipped {n} ({kind}): {str(ex).splitlines()[0]}")
            for u in urls:                 # one screen size at a time: heavy 3D sites freeze if drawn three times at once
                n = _name(u)
                for ctx, kind in ((d, "d"), (m, "m"), (t, "t")):
                    if kind == "t" and not (n == "home" or u == urls[0]): continue
                    await one(ctx, u, n, kind)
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
    # Warn when the captures are (nearly) all black or identical: usually an intro gate or a 3D scene that didn't load
    dark = 0; frames = [x["file"] for x in index if x["device"] in ("d", "m")]
    from PIL import ImageStat
    for f in frames:
        if ImageStat.Stat(Image.open(out / f).convert("L")).mean[0] < 14: dark += 1
    res = {"pages": len(content), "files": len(index), "dark_frames": f"{dark}/{len(frames)}"}
    if not frames:
        res["warning"] = "Nothing could be captured: every page timed out or failed (a very heavy 3D site, or it blocks automated browsers)."
        if not cfg.get("software") and launch_args() is GPU_ARGS:      # graphics card hung: try software 3D once
            print("  retrying with software 3D rendering…")
            return capture(url, pdir, pages, limit, {**cfg, "software": True}, prefix)
        print("WARNING:", res["warning"]); return res
    if frames and dark / len(frames) > 0.6:
        res["warning"] = ("Most captures are almost black: the site is probably stuck behind an intro (ENTER) screen or its 3D scene didn't load. "
                          "Try:  capture <slug> --click \"ENTER\" --wait 8000   (use the exact button text), and open captures/sheet-desktop.jpg to check.")
        if not cfg.get("software") and launch_args() is GPU_ARGS:      # graphics card couldn't draw it: try software 3D once
            print("  retrying with software 3D rendering…")
            return capture(url, pdir, pages, limit, {**cfg, "software": True}, prefix)
        print("WARNING:", res["warning"])
    return res
