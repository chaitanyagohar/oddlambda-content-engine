"""Website audit for prospect outreach: measures what a business owner cares about and turns it into plain findings.

Writes <project>/captures/audit.json: {url, metrics, findings[], score}. Findings are factual measurements of the
prospect's site on a mobile phone and a desktop; the audit video is private and only sent to that business.
"""
from __future__ import annotations

import asyncio
import datetime as dt
from pathlib import Path
from urllib.parse import urlparse

from .util import save

LCP_JS = """
window.__lcp = 0; window.__cls = 0;
try { new PerformanceObserver(l => { for (const e of l.getEntries()) window.__lcp = Math.max(window.__lcp, e.startTime); }).observe({type: 'largest-contentful-paint', buffered: true}); } catch (e) {}
try { new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; }).observe({type: 'layout-shift', buffered: true}); } catch (e) {}
"""

PAGE_JS = """() => {
  const nav = performance.getEntriesByType('navigation')[0] || {};
  const q = s => document.querySelector(s); const qa = s => [...document.querySelectorAll(s)];
  const meta = n => (q(`meta[name="${n}"],meta[property="${n}"]`) || {}).content || '';
  const imgs = qa('img');
  const links = qa('a[href]').map(a => a.getAttribute('href') || '');
  let small = 0, checked = 0;
  for (const el of qa('p, li, a, span, td, label, small')) {
    if (checked > 400) break; const t = (el.childNodes[0] && el.childNodes[0].nodeType === 3) ? el.childNodes[0].textContent.trim() : '';
    if (!t) continue; checked++; const r = el.getBoundingClientRect(); if (!r.width) continue;
    if (parseFloat(getComputedStyle(el).fontSize) < 12) small++;
  }
  let tiny = 0; for (const el of qa('a, button')) { const r = el.getBoundingClientRect(); if (r.width && r.height && (r.height < 32 || r.width < 32)) tiny++; }
  return {
    title: document.title, description: meta('description'), ogImage: meta('og:image'), viewport: !!q('meta[name="viewport"]'),
    lang: document.documentElement.lang || '', h1: qa('h1').length, images: imgs.length, imagesNoAlt: imgs.filter(i => !i.hasAttribute('alt')).length,
    jsonld: qa('script[type="application/ld+json"]').length, favicon: !!q('link[rel*="icon"]'),
    tel: links.some(h => h.startsWith('tel:')), whatsapp: links.some(h => /wa\\.me|whatsapp\\.com|api\\.whatsapp/.test(h)), mailto: links.some(h => h.startsWith('mailto:')), forms: qa('form').length,
    overflow: document.documentElement.scrollWidth > window.innerWidth + 2, smallText: small, smallTargets: tiny,
    dcl: nav.domContentLoadedEventEnd || 0, load: nav.loadEventEnd || 0, lcp: window.__lcp || 0, cls: window.__cls || 0,
  };
}"""


async def _measure(url: str, mobile: bool) -> dict:
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1440, "height": 900}, device_scale_factor=2 if mobile else 1, is_mobile=mobile, has_touch=mobile)
        page = await ctx.new_page()
        await page.add_init_script(LCP_JS)
        sizes = {"bytes": 0, "requests": 0, "img_bytes": 0, "biggest_img": 0, "js_bytes": 0}
        async def fin(req):
            try:
                s = await req.sizes(); n = s.get("responseBodySize", 0) + s.get("responseHeadersSize", 0)
                sizes["bytes"] += n; sizes["requests"] += 1
                if req.resource_type == "image": sizes["img_bytes"] += n; sizes["biggest_img"] = max(sizes["biggest_img"], n)
                if req.resource_type == "script": sizes["js_bytes"] += n
            except Exception: pass
        page.on("requestfinished", lambda r: asyncio.ensure_future(fin(r)))
        t0 = asyncio.get_event_loop().time()
        resp = await page.goto(url, wait_until="load", timeout=90000)
        try: await page.wait_for_load_state("networkidle", timeout=15000)
        except Exception: pass
        await page.wait_for_timeout(2500)
        m = await page.evaluate(PAGE_JS)
        m.update(sizes); m["status"] = resp.status if resp else None; m["final_url"] = page.url
        m["wall"] = asyncio.get_event_loop().time() - t0
        await b.close()
    return m


async def measure_both(url: str, shots_dir: Path | None = None, launch_args: list[str] | None = None, timeout_ms=60000) -> tuple[dict, dict, str]:
    """Mobile + desktop measurements in ONE browser (lighter, used by the nightly prospect run).
    Optionally saves viewport screenshots as shots_dir/m-home-0.jpg and d-home-0.jpg. Returns (mobile, desktop, html)."""
    from playwright.async_api import async_playwright
    out, html = {}, ""
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=launch_args or [])
        try:
            for mobile in (True, False):
                ctx = await b.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1440, "height": 900}, device_scale_factor=2 if mobile else 1,
                                          is_mobile=mobile, has_touch=mobile, ignore_https_errors=True)
                page = await ctx.new_page(); await page.add_init_script(LCP_JS)
                sizes = {"bytes": 0, "requests": 0, "img_bytes": 0, "biggest_img": 0, "js_bytes": 0}
                async def fin(req, sizes=sizes):
                    try:
                        s = await req.sizes(); n = s.get("responseBodySize", 0) + s.get("responseHeadersSize", 0)
                        sizes["bytes"] += n; sizes["requests"] += 1
                        if req.resource_type == "image": sizes["img_bytes"] += n; sizes["biggest_img"] = max(sizes["biggest_img"], n)
                        if req.resource_type == "script": sizes["js_bytes"] += n
                    except Exception: pass
                page.on("requestfinished", lambda r: asyncio.ensure_future(fin(r)))
                t0 = asyncio.get_event_loop().time()
                resp = await page.goto(url, wait_until="load", timeout=timeout_ms)
                try: await page.wait_for_load_state("networkidle", timeout=10000)
                except Exception: pass
                await page.wait_for_timeout(2000)
                m = await page.evaluate(PAGE_JS)
                m.update(sizes); m["status"] = resp.status if resp else None; m["final_url"] = page.url
                m["wall"] = asyncio.get_event_loop().time() - t0
                if not mobile:
                    try: html = await page.content()
                    except Exception: html = ""
                if shots_dir:
                    shots_dir.mkdir(parents=True, exist_ok=True)
                    try: await page.screenshot(path=str(shots_dir / ("m-home-0.jpg" if mobile else "d-home-0.jpg")), type="jpeg", quality=78, timeout=20000)
                    except Exception: pass
                out["m" if mobile else "d"] = m
                await ctx.close()
        finally:
            await b.close()
    return out["m"], out["d"], html


def analyse(url: str, mob: dict, desk: dict) -> dict:
    """Plain-language findings + a 0–100 score from the two measurements."""
    https = urlparse(mob.get("final_url") or url).scheme == "https"
    F = []
    def add(sev, title, short, fix, view="mobile", metric=None, unit=None):
        F.append({"severity": sev, "title": title, "short": short, "fix": fix, "view": view, "metric": metric, "unit": unit})
    lcp = (mob.get("lcp") or mob.get("load") or 0) / 1000
    if not https: add("high", "Not secure", "Browsers warn *“Not secure”*", "Move the site to HTTPS so visitors (and Google) trust it.")
    if lcp >= 4: add("high", "Slow on mobile", "Seconds before the main content shows on a phone", "Compress images, cut heavy scripts and use modern hosting.", metric=round(lcp, 1), unit="s")
    elif lcp >= 2.5: add("medium", "Slower than ideal on mobile", "Seconds to show the main content on a phone", "Optimise images and fonts to get under 2.5 s.", metric=round(lcp, 1), unit="s")
    mb = mob.get("bytes", 0) / 1e6
    if mb >= 5: add("high", "Very heavy page", "MB downloaded on every visit", "Resize and convert images to WebP/AVIF and trim unused code.", metric=round(mb, 1), unit="MB")
    elif mb >= 3: add("medium", "Heavy page", "MB downloaded on every visit", "Resize images and lazy-load what's below the fold.", metric=round(mb, 1), unit="MB")
    if not mob.get("viewport") or mob.get("overflow"): add("high", "Not built for phones", "The page *doesn't fit* a phone screen", "Rebuild the layout mobile-first so it fits every screen.")
    if mob.get("smallText", 0) > 20: add("medium", "Text too small on phones", "Visitors have to *zoom to read*", "Use at least 16px body text on mobile.")
    if mob.get("smallTargets", 0) > 15: add("low", "Buttons hard to tap", "Links and buttons are *too small to tap*", "Make tap targets at least 44px.")
    if not (desk.get("description") and desk.get("title")): add("medium", "Hard to find on Google", "Missing the basics *Google reads*", "Add a page title and meta description for every page.", view="desktop")
    if not (mob.get("whatsapp") or mob.get("tel")): add("medium", "No one-tap contact", "No *WhatsApp or call* button", "Add a WhatsApp click-to-chat and a tap-to-call button.")
    if not desk.get("ogImage"): add("low", "Plain when shared", "Shares on WhatsApp show *no preview*", "Add an Open Graph image and title.", view="desktop")
    if desk.get("imagesNoAlt", 0) > 5: add("low", "Images without descriptions", "Images *Google can't read*", "Add alt text to images.", view="desktop")
    if not desk.get("jsonld"): add("low", "No rich results", "No structured data for *Google*", "Add LocalBusiness structured data.", view="desktop")
    penalty = sum({"high": 18, "medium": 9, "low": 4}[f["severity"]] for f in F)
    rep = {"url": url, "date": dt.date.today().isoformat(), "score": max(5, 100 - penalty), "metrics": {"mobile": mob, "desktop": desk, "https": https},
           "findings": F, "note": "Measured once from this computer's connection; real-world numbers vary. Share privately with the business only."}
    return rep


def run(url: str, pdir: Path) -> dict:
    mob = asyncio.run(_measure(url, True))
    desk = asyncio.run(_measure(url, False))
    rep = analyse(url, mob, desk)
    save(pdir / "captures" / "audit.json", rep)
    return rep
