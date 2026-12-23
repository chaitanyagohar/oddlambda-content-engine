"""Download results: one small zip with everything the next content pack should learn from.

Contains the numbers of every post (also the ones posted by hand), followers over time, what you changed in the last packs
(so the next captions sound more like you), your notes, and the lessons so far. No tokens, no media, no prospect data.
"""
from __future__ import annotations

import datetime as dt
import json
import zipfile
from pathlib import Path

from .pack import PACKS, TEXT, post_state
from .performance import MIN_REACH, score
from .safe import redact
from .util import BRANDS, PACKAGES, ROOT, load, now_ist, stamp

NUM = ("reach", "views", "likes", "comments", "shares", "saved", "reposts", "follows", "profile_visits", "ig_reels_avg_watch_time", "reels_skip_rate")


def _changes(m: dict) -> list[dict]:
    out = []
    for i in m.get("items", []):
        o = (m.get("original") or {}).get(i["id"]) or {}
        for k in (*TEXT, "schedule"):
            if k in o and i.get(k) != o[k]: out.append({"item": i["id"], "what": k, "planned": o[k], "used": i.get(k)})
    return out


def collect() -> dict:
    from .meta_tools import ACCOUNT
    acc = load(ACCOUNT) if ACCOUNT.exists() else {"followers": {}, "posts": []}
    posts, ours = [], set()
    for mf in sorted(PACKAGES.glob("*/manifest.json")):
        try: m = load(mf)
        except Exception: continue
        if m.get("private"): continue
        pub, res, hist = m.get("published") or {}, m.get("results") or {}, m.get("history") or {}; items = []
        for i in m.get("items", []):
            p = pub.get(i["id"]) or {}
            r = p.get("result"); ids = [x.get("id") or x.get("video_id") for x in ([r] if isinstance(r, dict) else r or []) if isinstance(x, dict)]
            ours |= {str(x) for x in ids if x}
            v = res.get(i["id"]) or {}
            items.append({"id": i["id"], "planned": i.get("schedule"), "posted_at": p.get("at") if p.get("ok") else None, "error": redact(p["error"])[:300] if p.get("error") and not p.get("ok") else None, "removed": bool(p.get("removed")),
                          "results": {k: v[k] for k in NUM if v.get(k) is not None}, "history": hist.get(i["id"]) or {}, "score": score(v) if v else None})
        posts.append({"package": mf.parent.name, "pack": m.get("pack"), "title": m.get("project"), "state": post_state(m) if m.get("pack") else ("posted" if any(x["posted_at"] for x in items) else "not posted"),
                      "info": m.get("info") or {}, "items": items, "owner_changes": _changes(m), "owner_note": m.get("owner_note", "")})
    return {"format": "oddlambda-results/1", "made": stamp(), "account": {"username": acc.get("username"), "followers": acc.get("followers", {}), "updated": acc.get("updated")}, "posts": posts,
            "posted_by_hand": [{**p, "score": score(p)} for p in acc.get("posts", []) if str(p["id"]) not in ours],
            "packs": [{k: load(f).get(k) for k in ("id", "title", "from", "to")} for f in PACKS.glob("*/pack.json")]}


def to_md(d: dict) -> str:
    n = lambda v: "" if v is None else f"{v:,.0f}" if isinstance(v, (int, float)) else str(v)
    L = [f"# OddLambda results · {d['made'][:10]}", ""]
    f = d["account"]["followers"]
    if f:
        k = sorted(f); L += [f"Followers: {f[k[0]]} on {k[0]} → **{f[k[-1]]}** on {k[-1]}", ""]
    R = [(i["posted_at"], p["title"], i["id"], i["results"], i["score"]) for p in d["posts"] for i in p["items"] if i["posted_at"] and i["id"].startswith("ig-") and "stories" not in i["id"] and i["results"]]
    R += [(p["at"], (p.get("caption") or "").split("\n")[0][:60] or p["kind"], p["kind"] + " (by hand)", p, p["score"]) for p in d["posted_by_hand"]]
    L += ["## Instagram posts, best first", "", "| Posted | Post | Type | Reach | Views | Watch s | Skip % | Likes | Comments | Shares | Saves | Follows | Score |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for at, t, k, r, s in sorted(R, key=lambda x: -(x[4] or 0)):
        w = r.get("ig_reels_avg_watch_time"); L.append("| " + " | ".join([str(at)[:16].replace("T", " "), str(t).replace("|", "/"), k, n(r.get("reach")), n(r.get("views")), f"{w / 1000:.1f}" if w else "", n(r.get("reels_skip_rate")), n(r.get("likes")), n(r.get("comments")), n(r.get("shares")), n(r.get("saved")), n(r.get("follows")), str(s or "")]) + " |")
    small = sum(1 for x in R if (x[3].get("reach") or 0) < MIN_REACH)
    if small: L += ["", f"{small} of {len(R)} posts reached fewer than {MIN_REACH} people: treat those numbers as noise, not as lessons."]
    ch = [(p["title"], c) for p in d["posts"] for c in p["owner_changes"]]
    if ch: L += ["", "## What the owner changed"] + [f"- **{t}** {c['item']} {c['what']}: {json.dumps(c['planned'], ensure_ascii=False)[:400]} → {json.dumps(c['used'], ensure_ascii=False)[:400]}" for t, c in ch]
    notes = [(p["title"], p["owner_note"]) for p in d["posts"] if p["owner_note"]]
    if notes: L += ["", "## Owner's notes"] + [f"- **{t}**: {x}" for t, x in notes]
    prob = [(p["title"], i["id"], i["error"]) for p in d["posts"] for i in p["items"] if i["error"]]
    if prob: L += ["", "## Posting problems"] + [f"- {t} · {i}: {e[:160]}" for t, i, e in prob]
    return "\n".join(L) + "\n"


def export() -> Path:
    d = collect(); out = ROOT / ".results"; out.mkdir(exist_ok=True)
    p = out / f"oddlambda-results-{now_ist():%Y-%m-%d}.zip"
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("results.json", json.dumps(d, indent=1, ensure_ascii=False)); z.writestr("results.md", to_md(d))
        for f in (BRANDS / "oddlambda" / "LEARNINGS.md", *PACKS.glob("*/learning.md")): z.write(f, "lessons/" + (f.name if f.parent.name == "oddlambda" else f"{f.parent.name}.md"))
        old = (now_ist() - dt.timedelta(days=70)).date().isoformat()
        for f in sorted((ROOT / "weeks").glob("*/report.json")):
            r = load(f)
            if r.get("measured") and r.get("to", "") >= old: z.write(f, f"weeks/{f.parent.name}.json")
    return p
