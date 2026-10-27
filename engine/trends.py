"""Trend radar: what's rising today, filtered and ranked for OddLambda.   python -m engine trends

Sources (free, no keys): Google Trends daily searches for India, Hacker News front page, Reddit (r/technology,
r/artificial, r/webdev, r/OpenAI, r/ChatGPT), Product Hunt launches. YouTube is deliberately not used.
Each item gets a relevance score for a web / AI / business-tech account, a suggested format, and a link you can
turn into a breaking-news reel in one click (Studio → Trending).
Results are saved in trends/<date>.json. The Studio refreshes them every morning while it's open.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from .util import ROOT, load, save

TRENDS = ROOT / "trends"
UA = {"User-Agent": "oddlambda-studio/2.2 (trend radar; contact via oddlambda.com)"}
SUBREDDITS = ["technology", "artificial", "webdev", "OpenAI", "ChatGPT"]

# keyword → weight (word-boundary match, case-insensitive)
KEYWORDS = {
    3: ["ai", "a.i.", "artificial intelligence", "chatgpt", "gpt", "openai", "gemini", "claude", "anthropic", "llm", "copilot", "perplexity", "midjourney",
        "agent", "agents", "deepseek", "mistral", "llama", "grok", "sora", "veo", "website", "websites", "web design", "web development", "web dev", "browser",
        "chrome", "safari", "firefox", "javascript", "typescript", "react", "next.js", "nextjs", "vercel", "wordpress", "shopify", "wix", "webflow", "framer",
        "figma", "css", "html", "seo", "google search", "ui", "ux", "landing page", "no-code", "nocode", "automation", "chatbot", "voice ai"],
    2: ["instagram", "whatsapp", "facebook", "meta", "threads", "linkedin", "twitter", "x.com", "google", "microsoft", "apple", "startup", "startups",
        "small business", "ecommerce", "e-commerce", "upi", "payments", "app", "apps", "saas", "cloud", "cybersecurity", "hack", "data breach", "privacy",
        "deepfake", "jio", "airtel", "india", "indian", "digital"],
    1: ["iphone", "android", "samsung", "pixel", "windows", "macos", "ios", "laptop", "smartphone", "chip", "nvidia", "tesla", "robot", "tech", "software", "update", "launch", "released"],
}
NEGATIVE = ["cricket", "ipl", "match", "movie", "box office", "trailer", "election", "result", "weather", "football", "kabaddi", "serial", "bigg boss", "horoscope", "lottery"]


def _rel(text: str) -> tuple[int, list[str]]:
    t = " " + text.lower() + " "; score, hits = 0, []
    for w, words in KEYWORDS.items():
        for k in words:
            if re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", t):
                score += w; hits.append(k)
    if any(n in t for n in NEGATIVE): score -= 3
    return score, hits[:6]


def _get(url, **kw):
    import requests
    r = requests.get(url, headers=UA, timeout=25, **kw); r.raise_for_status(); return r


def _local(tag: str) -> str: return tag.rsplit("}", 1)[-1].split(":")[-1]


def parse_google_trends(xml: str) -> list[dict]:
    root = ET.fromstring(xml); out = []
    for it in root.iter():
        if _local(it.tag) != "item": continue
        f = {}; news = []
        for ch in it:
            n = _local(ch.tag)
            if n == "news_item":
                d = {_local(x.tag): (x.text or "").strip() for x in ch}
                news.append({"title": d.get("news_item_title", ""), "url": d.get("news_item_url", ""), "source": d.get("news_item_source", "")})
            else: f[n] = (ch.text or "").strip()
        traffic = int(re.sub(r"\D", "", f.get("approx_traffic", "0")) or 0)
        out.append({"source": "Google Trends India", "title": f.get("title", ""), "url": (news[0]["url"] if news else ""), "score": traffic,
                    "comments": 0, "date": f.get("pubDate", ""), "context": " · ".join(n["title"] for n in news[:2]), "news": news[:3]})
    return out


def parse_hn(j: dict) -> list[dict]:
    return [{"source": "Hacker News", "title": h.get("title", ""), "url": h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}",
             "discussion": f"https://news.ycombinator.com/item?id={h.get('objectID')}", "score": h.get("points") or 0, "comments": h.get("num_comments") or 0,
             "date": h.get("created_at", ""), "context": ""} for h in j.get("hits", []) if h.get("title")]


def parse_reddit(j: dict) -> list[dict]:
    out = []
    for c in j.get("data", {}).get("children", []):
        d = c.get("data", {})
        if d.get("stickied") or d.get("over_18"): continue
        out.append({"source": f"Reddit r/{d.get('subreddit', '')}", "title": d.get("title", ""), "url": d.get("url_overridden_by_dest") or ("https://www.reddit.com" + d.get("permalink", "")),
                    "discussion": "https://www.reddit.com" + d.get("permalink", ""), "score": d.get("score") or 0, "comments": d.get("num_comments") or 0,
                    "date": dt.datetime.fromtimestamp(d.get("created_utc", 0), dt.timezone.utc).isoformat() if d.get("created_utc") else "", "context": (d.get("selftext") or "")[:160]})
    return out


def parse_producthunt(xml: str) -> list[dict]:
    root = ET.fromstring(xml); out = []
    for e in root.iter():
        if _local(e.tag) not in ("entry", "item"): continue
        f, link = {}, ""
        for ch in e:
            n = _local(ch.tag)
            if n == "link": link = ch.get("href") or (ch.text or "").strip() or link
            else: f[n] = re.sub(r"<[^>]+>", " ", ch.text or "").strip()
        out.append({"source": "Product Hunt", "title": f.get("title", ""), "url": link, "score": 0, "comments": 0,
                    "date": f.get("published") or f.get("updated") or f.get("pubDate", ""), "context": re.sub(r"\s+", " ", f.get("content") or f.get("summary") or f.get("description", ""))[:160]})
    return out


def fetch(log=print) -> tuple[list[dict], list[str]]:
    items, errors = [], []
    def take(name, fn):
        try:
            got = fn(); items.extend(got); log(f"  {name}: {len(got)}")
        except Exception as ex:
            errors.append(f"{name}: {str(ex)[:120]}"); log(f"  {name}: failed ({str(ex)[:80]})")
    take("Google Trends India", lambda: parse_google_trends(_get("https://trends.google.com/trending/rss", params={"geo": "IN"}).text))
    take("Hacker News", lambda: parse_hn(_get("https://hn.algolia.com/api/v1/search", params={"tags": "front_page", "hitsPerPage": 40}).json()))
    for s in SUBREDDITS:
        take(f"Reddit r/{s}", lambda s=s: parse_reddit(_get(f"https://www.reddit.com/r/{s}/top.json", params={"t": "day", "limit": 20}).json()))
    take("Product Hunt", lambda: parse_producthunt(_get("https://www.producthunt.com/feed").text))
    return items, errors


def _fmt(it: dict) -> str:
    t = it["title"].lower()
    if re.search(r"\bvs\.?\b|versus| or ", t): return "This vs That"
    if it["source"] == "Product Hunt": return "Tool pick"
    if re.search(r"how to|tips|guide|ways to|mistakes", t): return "Tip reel"
    if it.get("url") and re.search(r"x\.com|twitter\.com|threads\.net|linkedin\.com|instagram\.com", it["url"]): return "Breaking reel (real post)"
    return "Breaking reel"


def rank(items: list[dict]) -> list[dict]:
    now = dt.datetime.now(dt.timezone.utc); seen = set(); out = []
    by_src: dict[str, float] = {}
    for it in items: by_src[it["source"]] = max(by_src.get(it["source"], 1), it.get("score") or 0)
    for it in items:
        key = re.sub(r"\W+", " ", it["title"].lower()).strip()[:60]
        if not key or key in seen: continue
        seen.add(key)
        rel, hits = _rel(it["title"] + " " + it.get("context", ""))
        if rel <= 0: continue
        pop = math.log1p(it.get("score") or 0) / math.log1p(by_src[it["source"]] or 1) if by_src[it["source"]] else 0.3
        if it["source"] == "Product Hunt": pop = 0.4
        age_h = 24.0
        try:
            d = it.get("date") or ""
            when = dt.datetime.fromisoformat(d.replace("Z", "+00:00")) if "T" in d or "-" in d[:10] else __import__("email.utils").utils.parsedate_to_datetime(d)
            age_h = max(0.0, (now - when).total_seconds() / 3600)
        except Exception: pass
        fresh = max(0.0, 1 - age_h / 48)
        india = 0.8 if it["source"].startswith("Google Trends") else 0
        s = round(min(rel, 9) * 0.6 + pop * 3 + fresh * 2 + india + min(it.get("comments", 0), 500) / 250, 2)
        out.append(dict(it, relevance=rel, matched=hits, rank=s, format=_fmt(it), age_hours=round(age_h, 1)))
    return sorted(out, key=lambda x: -x["rank"])


def refresh(log=print) -> dict:
    TRENDS.mkdir(exist_ok=True)
    items, errors = fetch(log)
    ranked = rank(items)
    res = {"date": dt.date.today().isoformat(), "fetched": dt.datetime.now().isoformat(timespec="minutes"), "items": ranked[:40], "errors": errors, "total": len(items)}
    save(TRENDS / f"{res['date']}.json", res); save(TRENDS / "latest.json", res)
    return res


def latest() -> dict:
    p = TRENDS / "latest.json"
    return load(p) if p.exists() else {"date": None, "items": [], "errors": [], "fetched": None}


def ideas(res: dict, n: int = 8) -> list[dict]:
    """Optional: ask Claude (API key needed) for a hook and angle per top item."""
    import os
    if not os.environ.get("ANTHROPIC_API_KEY"): raise SystemExit("Add your Anthropic API key in Settings to get hooks from Claude.")
    import anthropic
    top = res["items"][:n]
    msg = anthropic.Anthropic().messages.create(model=os.environ.get("CLAUDE_MODEL") or "claude-sonnet-5-5", max_tokens=3000,
        system="You write Instagram reel ideas for OddLambda, a web design & development studio in Delhi whose audience is Indian business owners. "
               "Be factual: only use what the trend item says. Reply with JSON only: a list of {i, hook (max 8 words), angle (one sentence), takeaway (one practical sentence for a business owner), skip (true if not useful for this audience)}.",
        messages=[{"role": "user", "content": json.dumps([{"i": k, "title": t["title"], "source": t["source"], "context": t.get("context", "")} for k, t in enumerate(top)], ensure_ascii=False)}])
    txt = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    data = json.loads(re.search(r"\[.*\]", txt, re.S).group(0))
    for d in data:
        if 0 <= d.get("i", -1) < len(top): top[d["i"]].update({k: d[k] for k in ("hook", "angle", "takeaway", "skip") if k in d})
    save(TRENDS / "latest.json", res)
    return top
