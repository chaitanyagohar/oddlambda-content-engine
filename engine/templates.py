"""Ready-made storyboards built from simple inputs, so common jobs work in one click (no Claude needed).

kind=promo         offer / festive campaign  (reel, short, covers, carousel, countdown stories, captions)
kind=audit         private prospect audit video + WhatsApp message (never posted)
kind=testimonial   client video testimonial with burned-in subtitles
kind=client + before captures   before/after redesign reel
kind=client + kit: true          launch kit: content in the CLIENT's brand for the client's own pages

Claude (chat or API) can refine any of these; templates give a strong, rule-compliant starting point.
"""
from __future__ import annotations

import datetime as dt
import shutil
import zlib
from pathlib import Path

from .util import BRANDS, PROJECTS, load, project_kind, save

TODAY = lambda: dt.date.today()


def _brand(project: dict) -> dict:
    return load(BRANDS / project.get("brand", "oddlambda") / "brand.json")


def _calendar(project: dict) -> dict:
    p = BRANDS / project.get("brand", "oddlambda") / "calendar.json"
    return load(p) if p.exists() else {"events": [], "themes": {}}


def portfolio(pdir: Path, n=6) -> list[str]:
    """Copy hero shots of OddLambda's own client projects into this project (assets/portfolio-*.jpg)."""
    shots = []
    for pj in sorted(PROJECTS.glob("*/project.json")):
        try: d = load(pj)
        except Exception: continue
        if project_kind(d) != "client" or pj.parent == pdir or d.get("private"): continue
        cap = pj.parent / "captures"
        for name in ("d-home-0.jpg", "m-home-0.jpg"):
            if (cap / name).exists(): shots.append(cap / name)
    out = []
    (pdir / "assets").mkdir(exist_ok=True)
    for i, s in enumerate(shots[:n]):
        dst = pdir / "assets" / f"portfolio-{i + 1}-{s.parent.parent.name}-{s.name}"
        shutil.copy(s, dst); out.append(dst.relative_to(pdir).as_posix())
    return out


def _wa(brand: dict) -> tuple[str, str]:
    c = brand.get("contact", {})
    return c.get("whatsapp", ""), c.get("wa_link", "")


def _write(pdir: Path, files: dict, force=False) -> list[str]:
    written = []
    for name, data in files.items():
        p = pdir / name
        if p.exists() and not force: continue
        save(p, data); written.append(name)
    return written


# ---------------------------------------------------------------- promo / festive offer
def promo(pdir: Path, force=False) -> list[str]:
    pj = load(pdir / "project.json"); brand = _brand(pj); cal = _calendar(pj)
    o = pj.get("offer", {})
    ends = dt.date.fromisoformat(o["ends"]) if o.get("ends") else None
    days_left = (ends - TODAY()).days if ends else None
    ev = next((e for e in cal["events"] if e["id"] == o.get("festival")), None)
    theme = cal["themes"].get(o.get("theme") or (ev or {}).get("theme") or "sparkle", {})
    fx = theme.get("fx", "sparkle")
    style = {"palette": theme.get("palette", {}), "type": {"display": theme.get("display", "archivo-cond"), "text": "Geist"}}
    pj.setdefault("style", {}).update({k: v for k, v in style.items() if not pj["style"].get(k)})
    save(pdir / "project.json", pj)
    occasion = (ev or {}).get("name") or o.get("occasion") or "Limited"
    cur = o.get("currency", "₹")
    head = o.get("headline") or [f"This {occasion},", "get a website", "that ^sells.^"]
    ends_label = ("Offer ends " + f"{ends.day} {ends.strftime('%b')}") if ends else "Limited time"
    num, link = _wa(brand)
    port = portfolio(pdir)
    music = {"preset": theme.get("music", "house"), "seed": 100 + (zlib.crc32(pdir.name.encode()) % 900), "key": "D"}
    offer_scene = {"type": "offerCard", "chip": o.get("name", f"{occasion} offer"), "lines": o.get("card_lines", ["What you get"]), "currency": cur,
                   "original": o.get("original"), "price": o.get("price"), "note": o.get("note"), "includes": o.get("includes", [])[:5],
                   "ends": ends_label, "terms": o.get("terms"), "size": 12}
    urgency = ({"type": "slots", "chip": "Limited", "lines": ["Only a few", "*this season.*"], "total": o["slots_total"], "left": o["slots_left"], "label": o.get("slots_label", "slots left at this price")}
               if o.get("slots_total") and o.get("slots_left") is not None else
               {"type": "countdown", "chip": occasion, "value": max(0, days_left or 0), "unit": "days left" if (days_left or 0) != 1 else "day left", "lines": [ends_label]})
    wa = {"type": "waCta", "chip": "Book in one message", "lines": ["Say hi on", "*WhatsApp.*"], "message": f"Hi OddLambda! I want the {o.get('name', occasion + ' offer')}.",
          "reply": "Hi! Happy to help. Let's plan your website 🙂", "number": num or None, "size": 12}
    outro = {"type": "outro", "bg": "paper", "in": "circle", "impact": True, "chip": f"{ends_label} · DM “{o.get('keyword', 'OFFER')}”", "url": brand.get("website", "oddlambda.com")}
    scenes = [
        {"type": "hook", "beats": 6, "bg": "ink", "fx": fx, "kicker": f"{occasion} · OddLambda", "lines": head, "size": 20, "textFx": "blur", "caption": " ".join(head)},
    ]
    desk = [x for x in port if "d-" in Path(x).name]
    if desk:
        scenes.append({"type": "grid", "beats": 7, "bg": "paper", "in": "iris", "drop": True, "lines": ["Websites that", "look *premium.*"], "images": desk[:4], "cols": 1 if len(desk) <= 2 else 2, "size": 14})
    scenes += [dict(offer_scene, beats=10, bg="ink", fx=fx, **({"in": "zoom"} if desk else {"in": "zoom", "drop": True})),
               dict(urgency, beats=6, bg="accent", **{"in": "blinds"}),
               dict(wa, beats=9, bg="paper", **{"in": "pushUp"}),
               dict(outro, beats=7)]
    reel = {"bpm": 120, "music": music, "meta": {"hook": " ".join(head), "angle": f"{occasion} offer", "newTechniques": [f"promo template · {occasion}"]}, "scenes": scenes}
    short = {"bpm": 120, "music": dict(music, seed=music["seed"] + 1), "meta": {"hook": " ".join(head)},
             "scenes": [dict(scenes[0], beats=5), dict(offer_scene, beats=9, bg="ink", fx=fx, **{"in": "zoom", "drop": True}), dict(wa, beats=8, bg="paper", **{"in": "pushUp"}), dict(outro, beats=6)]}
    covers = {"base": {"hud": False}, "items": [
        {"name": "cover-9x16", "size": [1080, 1920], "alt": f"{occasion} website offer from OddLambda", "scene": {"type": "cover", "bg": "ink", "fx": fx, "kicker": f"{occasion} offer", "lines": head, "size": 20, "chip": f"{cur}{o.get('price')} · {ends_label}", "image": port[1] if len(port) > 1 and "m-" in port[1] else None, "device": "phone"}},
        {"name": "cover-4x5", "size": [1080, 1350], "alt": f"{occasion} website offer from OddLambda", "scene": {"type": "cover", "bg": "ink", "fx": fx, "kicker": f"{occasion} offer", "lines": head, "size": 15, "chip": f"{cur}{o.get('price')} · {ends_label}"}}]}
    slides = [{"type": "cover", "bg": "ink", "fx": fx, "kicker": f"{occasion} offer · Swipe →", "lines": head, "size": 14, "chip": ends_label, "alt": f"{occasion} website offer"},
              {"type": "checklist", "bg": "paper", "icon": "spark", "lines": ["What's", "*included*"], "size": 14, "items": o.get("includes", [])[:5], "alt": "What's included"}]
    for i, im in enumerate(port[:3]):
        if "d-" in Path(im).name:
            slides.append({"type": "browser", "bg": "ink", "image": im, "url": "oddlambda · recent work", "titlePos": "bottom", "chip": "Recent work", "lines": ["Built by", "*OddLambda*"], "size": 11, "alt": "A website recently built by OddLambda"})
    slides += [dict(offer_scene, bg="ink", fx=fx, alt=f"Offer price {cur}{o.get('price')}"),
               dict(urgency, bg="accent", alt="Limited offer"),
               {"type": "cta", "bg": "paper", "fx": fx, "lines": ["Message us", "on *WhatsApp*"], "size": 15, "body": (num + " · " if num else "") + f"DM “{o.get('keyword', 'OFFER')}”", "alt": "Message us on WhatsApp"}]
    carousel = {"base": {"size": [1080, 1350], "hud": {"label": "OddLambda / Offer", "counter": False, "progress": False}}, "slides": slides}
    st_items = [{"name": "story-teaser", "music": dict(music, seed=music["seed"] + 2), "scenes": [dict(scenes[0], beats=5, kicker="Coming soon"), dict(offer_scene, beats=8, bg="ink", fx=fx, **{"in": "zoom", "drop": True})]}]
    if days_left is not None and days_left >= 1:
        for d in sorted({d for d in (7, 3, 1) if d <= days_left}, reverse=True):
            st_items.append({"name": f"story-{d}-days-left", "still": True, "scenes": [{"type": "countdown", "bg": "accent", "fx": fx, "chip": occasion, "value": d, "from": d + 3, "unit": "days left" if d != 1 else "day left · last chance", "lines": [o.get("name", "Offer")], "body": "Tap the link or DM us “" + o.get("keyword", "OFFER") + "”"}]})
    stories = {"base": {"size": [1080, 1920], "bpm": 120, "safe": {"t": 25, "b": 34, "x": 8}, "hud": False}, "items": st_items}
    terms = o.get("terms", "")
    inc = "\n".join(f"→ {x}" for x in o.get("includes", []))
    tags_extra = [f"#{occasion.replace(' ', '').replace(chr(39), '')}Offer", "#WebsiteOffer", "#SmallBusinessIndia"]
    content = {
        "instagram": {
            "reel_caption": f"{' '.join(h.replace('^', '').replace('*', '') for h in head)} 🪔\n\n{o.get('name', 'Our offer')}: {cur}{o.get('price')}" + (f" (was {cur}{o.get('original')})" if o.get('original') else "") + (f" {o.get('note')}" if o.get('note') else "") + f"\n\n{inc}\n\n{ends_label}." + (f" {terms}" if terms else "") + f"\n\nDM us “{o.get('keyword', 'OFFER')}” or message us on WhatsApp (link in bio).",
            "short_caption": f"{o.get('name', 'Offer')}: {cur}{o.get('price')}. {ends_label}. DM “{o.get('keyword', 'OFFER')}” 💬",
            "carousel_caption": f"Swipe → everything in our {o.get('name', 'offer')}.\n\n{ends_label}." + (f" {terms}" if terms else "") + f"\n\nDM “{o.get('keyword', 'OFFER')}” or WhatsApp us (link in bio).",
            "story_texts": ["Link sticker → offer page", "Countdown sticker → " + (ends.isoformat() if ends else ""), "Question sticker: “What would your website need?”"],
            "first_comment": "Questions about the offer? Ask here or WhatsApp us 👇"},
        "facebook": {
            "reel_description": f"{o.get('name', 'Our offer')}: {cur}{o.get('price')}" + (f" (was {cur}{o.get('original')})" if o.get('original') else "") + f".\n\n{inc}\n\n{ends_label}." + (f" {terms}" if terms else "") + (f"\n\nWhatsApp: {link or num}" if (link or num) else "") + f"\nWebsite: {brand.get('website', '')}",
            "post_text": f"{o.get('name', 'Our offer')} is live 🎉\n\n{inc}\n\n{ends_label}." + (f" {terms}" if terms else "") + (f"\n\nWhatsApp: {link or num}" if (link or num) else "")},
        "hashtags": {"instagram": brand.get("hashtags", [])[:8] + tags_extra + ["#Delhi", "#DelhiNCR"], "facebook": ["#OddLambda", "#WebsiteOffer"] + tags_extra[:1]},
        "schedule": {}, "notes": f"Offer campaign for {occasion}. Post the teaser story first, the reel on launch day, the carousel 2 days later, and countdown stories on the marked days."}
    return _write(pdir, {"reel.json": reel, "reel-short.json": short, "covers.json": covers, "carousel.json": carousel, "stories.json": stories, "content.json": content}, force)


# ---------------------------------------------------------------- prospect audit (private)
def audit(pdir: Path, force=False) -> list[str]:
    pj = load(pdir / "project.json"); brand = _brand(pj)
    a = load(pdir / "captures" / "audit.json")
    biz = pj.get("name", "your business")
    port = portfolio(pdir, 4)
    num, link = _wa(brand)
    finds = sorted(a.get("findings", []), key=lambda f: {"high": 0, "medium": 1, "low": 2}.get(f.get("severity"), 3))[:4]
    pal = {"ink": "#101114", "paper": "#F5F4F0", "accent": "#FF5A36", "accent2": "#23262E"}
    pj.setdefault("style", {}).setdefault("palette", pal); pj["style"].setdefault("type", {"display": "space", "text": "Geist"}); pj["private"] = True
    save(pdir / "project.json", pj)
    scenes = [{"type": "hook", "beats": 6, "bg": "ink", "fx": "grid", "kicker": "A quick look · just for you", "lines": [f"Hi {biz},", "we looked at", "^your website.^"], "size": 18, "textFx": "blur"},
              {"type": "browser", "beats": 7, "bg": "paper", "in": "iris", "drop": True, "image": "captures/d-home-0.jpg", "url": a.get("url", ""), "titlePos": "bottom", "chip": "Today", "lines": ["Here's what", "*visitors see.*"], "size": 13}]
    bgs = ["ink", "accent2", "ink", "accent2"]
    for i, f in enumerate(finds):
        img = "captures/m-home-0.jpg" if f.get("view") == "mobile" else "captures/d-home-0.jpg"
        if f.get("metric") is not None and f.get("unit"):
            scenes.append({"type": "bigNumber", "beats": 9, "bg": bgs[i % 4], "in": ["push", "wipeUp", "diag", "whip"][i % 4], "chip": f"{i + 1} · {f['title']}", "value": f["metric"], "decimals": 1 if f["metric"] < 20 else 0, "suffix": f["unit"], "lines": [f.get("short", f["title"])], "body": f["fix"]})
        else:
            scenes.append({"type": "split", "beats": 10, "bg": bgs[i % 4], "in": ["push", "wipeUp", "diag", "whip"][i % 4], "device": "phone" if f.get("view") == "mobile" else "browser", "image": img, "url": a.get("url", ""), "chip": f"{i + 1} · {f['title']}", "lines": [f.get("short", f["title"])], "small": f["fix"], "size": 11})
    desk = [x for x in port if "d-" in Path(x).name]
    if desk:
        scenes.append({"type": "grid", "beats": 7, "bg": "paper", "in": "circle", "lines": ["What a modern", "site *looks like.*"], "images": desk[:4], "cols": 1 if len(desk) <= 2 else 2, "size": 13})
    scenes.append({"type": "waCta", "beats": 9, "bg": "paper", "in": "pushUp", "chip": "Free, no obligation", "lines": ["Want a", "*free plan?*"], "message": f"Hi OddLambda, can you share the plan for {biz}?", "reply": "Of course! Sending it today.", "number": num or None, "size": 12})
    scenes.append({"type": "outro", "beats": 7, "bg": "paper", "in": "circle", "impact": True, "chip": "Reply to this message", "url": brand.get("website", "oddlambda.com")})
    reel = {"bpm": 112, "music": {"preset": "minimal", "seed": 500 + (zlib.crc32(pdir.name.encode()) % 400), "key": "E"}, "hud": {"label": f"For {biz}", "counter": False, "progress": True}, "meta": {"hook": f"Hi {biz}", "private": True}, "scenes": scenes}
    msg = (f"Hi {biz} team! I'm from OddLambda. We took a quick look at your website and made you a 40-second video with "
           f"{len(finds)} things that could bring you more enquiries: " + "; ".join(f["title"].lower() for f in finds) +
           ". Happy to share a free plan to fix them. Shall I send it over?")
    content = {"private": True, "whatsapp_message": msg, "email_subject": f"A quick website review for {biz}", "notes": "Private outreach. Send only to the business itself; never post publicly."}
    return _write(pdir, {"reel.json": reel, "content.json": content}, force)


# ---------------------------------------------------------------- testimonial
def testimonial(pdir: Path, force=False) -> list[str]:
    pj = load(pdir / "project.json"); brand = _brand(pj)
    t = pj.get("testimonial", {})
    if not t.get("consent"): raise SystemExit("Testimonials need the client's permission: set testimonial.consent = true in project.json.")
    dur = float(t.get("duration", 15))
    beats = max(8, int(round(dur * 2)))
    scenes = [{"type": "hook", "beats": 5, "bg": "ink", "fx": "grid", "kicker": "Client story", "lines": t.get("hook", ["“" + t.get("quote_short", "In their words") + "”"]), "size": 16, "textFx": "blur"},
              {"type": "clip", "beats": beats, "bg": "ink", "in": "iris", "drop": True, "video": t["video"], "srcStart": t.get("srcStart", 0), "device": t.get("device", "plain"), "name": t.get("name", ""), "role": t.get("role", ""), "subs": t.get("subs", []), "noDrift": True}]
    if t.get("site_image"):
        scenes.append({"type": "browser", "beats": 7, "bg": "paper", "in": "push", "image": t["site_image"], "url": t.get("site_url", ""), "titlePos": "bottom", "chip": "The website", "lines": t.get("site_lines", ["Built by", "*OddLambda*"]), "size": 12})
    scenes.append({"type": "outro", "beats": 7, "bg": "paper", "in": "circle", "impact": True, "chip": "DM us “WEBSITE”", "url": brand.get("website", "oddlambda.com")})
    reel = {"bpm": 100, "music": {"preset": "lofi", "seed": 300 + (zlib.crc32(pdir.name.encode()) % 600), "key": "F"}, "duck": 0.12, "meta": {"hook": " ".join(scenes[0]["lines"])}, "scenes": scenes}
    q = t.get("quote", t.get("quote_short", ""))
    content = {"instagram": {"reel_caption": f"“{q}”\n\n— {t.get('name', '')}{', ' + t.get('role') if t.get('role') else ''}\n\nThank you for trusting us with your website 🙏\n\nWant yours? DM us “WEBSITE”.", "first_comment": ""},
               "facebook": {"reel_description": f"“{q}” — {t.get('name', '')}\n\nWant a website your customers love? Message us or visit {brand.get('website', '')}."},
               "hashtags": {"instagram": brand.get("hashtags", [])[:10] + ["#ClientLove", "#Testimonial"], "facebook": ["#OddLambda", "#ClientLove"]}, "schedule": {}}
    return _write(pdir, {"reel.json": reel, "content.json": content}, force)


# ---------------------------------------------------------------- before / after
def before_after(pdir: Path, force=False) -> list[str]:
    pj = load(pdir / "project.json"); brand = _brand(pj)
    cap = pdir / "captures"
    if not (cap / "before-d-home-0.jpg").exists(): raise SystemExit("Capture the old site first: python -m engine capture <slug> --url <old-site> --prefix before-")
    name = pj.get("client", {}).get("name") or pj["name"]
    scenes = [{"type": "hook", "beats": 5, "bg": "ink", "fx": "grid", "kicker": f"Redesign · {name}", "lines": ["Before.", "*After.*"], "size": 26, "textFx": "stamp"},
              {"type": "compare", "beats": 9, "bg": "paper", "in": "iris", "drop": True, "before": "captures/before-d-home-0.jpg", "after": "captures/d-home-0.jpg", "labels": ["Before", "After"], "lines": ["The *homepage*"], "size": 12},
              {"type": "compare", "beats": 9, "bg": "ink", "in": "push", "before": "captures/before-m-home-0.jpg", "after": "captures/m-home-0.jpg", "labels": ["Before", "After"], "lines": ["On *mobile*"], "size": 12}]
    for i, f in enumerate(pj.get("facts", [])[:3]):
        scenes.append({"type": "statement", "beats": 5, "bg": ["accent", "paper", "ink"][i % 3], "in": ["wipeUp", "diag", "whip"][i % 3], "chip": "What changed", "lines": [f[:60]], "size": 10})
    scenes.append({"type": "outro", "beats": 7, "bg": "paper", "in": "circle", "impact": True, "chip": "DM us “REDESIGN”", "url": brand.get("website", "oddlambda.com")})
    reel = {"bpm": 120, "music": {"preset": "future", "seed": 700 + (zlib.crc32(pdir.name.encode()) % 200), "key": "G"}, "meta": {"hook": "Before. After.", "newTechniques": ["before/after template"]}, "scenes": scenes}
    return _write(pdir, {"reel-before-after.json": reel}, force)


# ---------------------------------------------------------------- client launch kit
def launch_kit(pdir: Path, force=False) -> list[str]:
    """Content in the CLIENT's own brand, for the client's pages (a paid add-on). Small OddLambda credit only."""
    pj = load(pdir / "project.json")
    c = load(pdir / "captures" / "content.json")[0] if (pdir / "captures" / "content.json").exists() else {}
    name = pj.get("client", {}).get("name") or pj["name"]
    logo = next((f"assets/{x.name}" for x in (pdir / "assets").glob("client-logo.*")), None)
    h1 = (c.get("h1") or [name])[0][:60]
    h2s = [x[:28] for x in (c.get("h2") or []) if 3 < len(x) < 40][:4]
    url = pj.get("site_url_public") or pj.get("url", "").replace("https://", "").rstrip("/")
    scenes = [{"type": "hook", "beats": 5, "bg": "ink", "kicker": "New website", "lines": [name, "is *live.*"], "size": 20, "textFx": "blur"},
              {"type": "browser", "beats": 7, "bg": "paper", "in": "iris", "drop": True, "image": "captures/d-home-0.jpg", "url": url, "titlePos": "bottom", "lines": [h1], "size": 11},
              {"type": "phone", "beats": 7, "bg": "accent2", "in": "pushUp", "image": "captures/mf-home.jpg" if (pdir / "captures/mf-home.jpg").exists() else "captures/m-home-0.jpg", "lines": ["On your", "*phone, too.*"], "size": 14, "scroll": 0.3}]
    if h2s:
        imgs = sorted((pdir / "captures").glob("d-*-[1-4].jpg"))
        scenes.append({"type": "rows", "beats": 8, "bg": "ink", "in": "wipeLeft", "items": [{"label": h, "image": f"captures/{imgs[i % len(imgs)].name}" if imgs else None} for i, h in enumerate(h2s)], "size": 14})
    scenes.append({"type": "clientOutro", "beats": 8, "bg": "paper", "in": "circle", "impact": True, "logo": logo, "lines": ["Visit us"], "url": url})
    reel = {"bpm": 118, "music": {"preset": "house", "seed": 900 + (zlib.crc32(pdir.name.encode()) % 90), "key": "C"}, "hud": {"label": name, "counter": False, "progress": True},
            "brand": {"markLight": None, "mark": None}, "meta": {"hook": f"{name} is live", "for_client": True}, "scenes": scenes}
    return _write(pdir, {"reel-launch-kit.json": reel}, force)


# ---------------------------------------------------------------- breaking news (one story, real post, 15-20 s)
def _split(text: str, n=3, width=16) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width and len(lines) < n - 1: lines.append(cur); cur = w
        else: cur = (cur + " " + w).strip()
    return lines + [cur] if cur else lines


def breaking(pdir: Path, force=False) -> list[str]:
    """project.breaking = {headline, take, url?, voice?}; uses the grabbed post in assets/media.json (newest first)."""
    pj = load(pdir / "project.json"); brand = _brand(pj); b = pj.get("breaking", {})
    media = load(pdir / "assets" / "media.json") if (pdir / "assets" / "media.json").exists() else []
    post = next((m for m in reversed(media) if not b.get("url") or m["url"] == b["url"]), media[-1] if media else None)
    if not post: raise SystemExit("Grab the post or article first (Overview → Add a real post or article), then build the template.")
    head = b.get("headline") or post.get("title") or pj["name"]
    take = b.get("take") or (pj.get("facts") or [""])[0]
    if not take: raise SystemExit("Add 'What it means for you' (one sentence) so the reel gives viewers a takeaway.")
    hl = _split(head, 3, 15); hl[-1] = f"*{hl[-1]}*"
    when = post.get("date") or TODAY().isoformat()
    try: when_txt = dt.date.fromisoformat(when[:10]).strftime("%d %b %Y").lstrip("0")
    except ValueError: when_txt = when
    seed = zlib.crc32(pdir.name.encode()) % 900 + 50
    voice = b.get("voice")
    scenes = [
        {"type": "hook", "beats": 6, "bg": "accent", "fx": "stripes", "in": "none", "kicker": f"Breaking · {when_txt}", "lines": hl, "size": 19, "textFx": "stamp", "caption": head},
        {"type": "post", "beats": 9, "bg": "ink", "in": "zoom", "drop": True, "chip": f"Source · {post['platform'] if post['platform'] != 'Web' else post['credit']}", "image": post["file"],
         "source": post["credit"], "date": when_txt, "caption": f"Source: {post['credit']}"},
        {"type": "statement", "beats": 8, "bg": "paper", "fx": "grid", "in": "wipeUp", "chip": "What it means for you", "lines": ["What it means", "*for you.*"], "size": 15, "body": take, "caption": take},
        {"type": "outro", "beats": 6, "bg": "paper", "in": "circle", "impact": True, "chip": "Follow for the weekly tech brief", "url": brand.get("website", "oddlambda.com")},
    ]
    if voice:
        scenes[0]["vo"] = head.rstrip(".") + "."
        scenes[1]["vo"] = f"Here's the {('post from ' + post['credit'].split(' · ')[0]) if post['platform'] != 'Web' else 'story'}."
        scenes[2]["vo"] = "What it means for you: " + take
        scenes[3]["vo"] = "Follow for the weekly tech brief."
    reel = {"bpm": 124, "music": {"preset": "minimal", "seed": seed, "key": "E"}, "subs": bool(voice),
            "meta": {"hook": head, "angle": "Breaking: one story, the real post, one takeaway", "newTechniques": ["breaking template"]}, "scenes": scenes}
    if voice: reel["voice"] = {} if voice is True else voice
    cov = lambda size, s: {"type": "cover", "bg": "accent", "fx": "stripes", "kicker": f"Breaking · {when_txt}", "lines": hl, "size": s, "chip": post["credit"]}
    covers = {"base": {"hud": False}, "items": [{"name": "cover-9x16", "size": [1080, 1920], "alt": head, "scene": cov(None, 20)},
                                               {"name": "cover-4x5", "size": [1080, 1350], "alt": head, "scene": cov(None, 16)}]}
    stories = {"base": {"size": [1080, 1920], "bpm": 124, "safe": {"t": 25, "b": 34, "x": 8}, "hud": False}, "items": [
        {"name": "story-breaking", "music": {"preset": "minimal", "seed": seed + 7, "key": "A"}, "scenes": [dict(scenes[0], beats=5), dict(scenes[1], beats=7, drop=False, **{"in": "zoom"})]},
        {"name": "story-poll", "still": True, "scenes": [{"type": "statement", "bg": "ink", "chip": "Quick poll", "lines": ["Useful for", "*your business?*"], "size": 16}]}]}
    tags = brand.get("hashtags", [])[:6] + ["#TechNews", "#AINews", "#AIForBusiness", "#Breaking"]
    content = {"instagram": {"reel_caption": f"{head} 🚨\n\nWhat it means for you: {take}\n\nSource: {post['credit']} ({when_txt}) · {post['url']}\n\nFollow for the weekly tech brief. Want a free website check? DM us “AUDIT” 💬",
                             "short_caption": f"{head} 🚨 Source: {post['credit']}.", "story_texts": ["Breaking 🚨 Link sticker → the post", "Poll: Useful / Not for me"],
                             "first_comment": f"Source: {post['url']}", "collaborators": []},
               "facebook": {"reel_description": f"{head}\n\nWhat it means for you: {take}\n\nSource: {post['credit']}, {when_txt}: {post['url']}"},
               "hashtags": {"instagram": tags, "facebook": ["#OddLambda", "#TechNews", "#AIForBusiness"]}, "schedule": {}}
    pj.setdefault("sources", [])
    if not any(x.get("url") == post["url"] for x in pj["sources"]): pj["sources"].append({"title": post.get("title") or post["credit"], "url": post["url"], "date": when[:10]})
    pj.setdefault("facts", [])
    if take not in pj["facts"]: pj["facts"].append(take)
    pj["news"] = True; save(pdir / "project.json", pj)
    return _write(pdir, {"reel.json": reel, "covers.json": covers, "stories.json": stories, "content.json": content}, force)


# ---------------------------------------------------------------- talking head (your own video + captions + cut-aways)
def talk(pdir: Path, force=False) -> list[str]:
    """project.talk = {video, hook: [lines], start?, end?, lang?}; cut-aways use grabbed posts (assets/media.json)."""
    from .transcribe import transcribe
    from .util import probe
    pj = load(pdir / "project.json"); brand = _brand(pj); t = pj.get("talk", {})
    if not t.get("video") or not (pdir / t["video"]).exists(): raise SystemExit("Upload your video first (New content → Talking head, or Overview → Assets).")
    dur = float(probe(pdir / t["video"])["format"]["duration"])
    a = float(t.get("start", 0)); b = min(float(t.get("end") or dur), dur); T = round(b - a, 2)
    if T < 5: raise SystemExit("The video is shorter than 5 seconds.")
    words, text = [], ""
    try:
        tr = transcribe(pdir / t["video"], t.get("lang"), pdir / "assets"); text = tr["text"]
        words = [{"w": w["w"], "t0": round(w["t0"] - a, 3), "t1": round(w["t1"] - a, 3)} for w in tr["words"] if a <= w["t0"] < b]
    except Exception as ex:
        print(f"No captions: {ex}")
    media = load(pdir / "assets" / "media.json") if (pdir / "assets" / "media.json").exists() else []
    hook = t.get("hook") or ["Watch *this.*"]
    hook_d = min(3.0, T / 3)
    cuts = []
    if media and T > 12:
        for k, m in enumerate(media[:3]):
            at = round(T * [0.35, 0.6, 0.82][k], 2)
            if at + 3.2 < T - 1.5: cuts.append((at, 3.2, m))
    scenes, cur = [], 0.0
    def clip(t0, t1, first=False):
        s = {"type": "clip", "dur": round(t1 - t0, 3), "bg": "#000000", "in": "none", "device": "full", "video": t["video"], "srcStart": round(a + t0, 3), "audio": False, "noDrift": True}
        if first: s.update({"lines": hook, "size": 15, "textFx": "stamp"})
        return s
    scenes.append(clip(0, hook_d, True)); cur = hook_d
    for at, d, m in cuts:
        if at > cur + 0.5: scenes.append(clip(cur, at))
        scenes.append({"type": "post", "dur": d, "bg": "ink", "in": "cut", "image": m["file"], "source": m["credit"], "date": m.get("date", ""), "noDrift": True})
        cur = at + d
    scenes.append(clip(cur, T))
    scenes.append({"type": "outro", "dur": 3.2, "bg": "paper", "in": "circle", "impact": True, "chip": t.get("cta") or "Follow for more", "url": brand.get("website", "oddlambda.com")})
    seed = zlib.crc32(pdir.name.encode()) % 900 + 50
    reel = {"bpm": 100, "music": {"preset": "lofi", "seed": seed, "key": "F"}, "hud": False, "subs": bool(words), "subsWords": words,
            "talk": {"file": t["video"], "start": a, "duck": 0.12, "volume": 1.5},
            "meta": {"hook": " ".join(hook).replace("*", ""), "angle": "Talking head with captions and cut-aways", "newTechniques": ["talking-head template"]}, "scenes": scenes}
    first = (text.split(". ")[0] if text else " ".join(hook).replace("*", "")).strip()
    content = {"instagram": {"reel_caption": f"{first}\n\n(Edit this caption.)\n\nFollow @oddlambda for more. Want a website that works as hard as you do? DM us “WEBSITE” 💬", "short_caption": first, "first_comment": "", "collaborators": []},
               "facebook": {"reel_description": first + "\n\nMessage us or visit oddlambda.com."},
               "hashtags": {"instagram": brand.get("hashtags", [])[:10], "facebook": ["#OddLambda"]}, "schedule": {}, "transcript": text}
    return _write(pdir, {"reel.json": reel, "content.json": content}, force)


def build(pdir: Path, force=False) -> list[str]:
    pj = load(pdir / "project.json"); k = project_kind(pj)
    if pj.get("format") == "breaking": return breaking(pdir, force)
    if k == "talk": return talk(pdir, force)
    if k == "promo": return promo(pdir, force)
    if k == "audit": return audit(pdir, force)
    if k == "testimonial": return testimonial(pdir, force)
    if k == "client" and pj.get("kit"): return launch_kit(pdir, force)
    if k == "client" and (pdir / "captures" / "before-d-home-0.jpg").exists(): return before_after(pdir, force)
    raise SystemExit(f"No template for kind '{k}'. Client, showcase and insight content is planned by Claude (chat or API mode).")
