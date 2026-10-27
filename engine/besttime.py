"""Best times to post, learned from your own results (India time).

Until there are enough posted items with results (8+), it uses sensible Indian defaults:
reels Tue–Thu 19:30 (or 13:00), weekends 11:00; carousels two days after the reel; stories the morning of reel day.
`suggest(pkg)` fills in times for items that don't have one yet (it never changes a time you set).
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict
from pathlib import Path

from .util import PACKAGES, load, save

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
DEFAULT = {0: ["19:30", "13:00"], 1: ["19:30", "13:00"], 2: ["19:30", "13:00"], 3: ["19:30", "13:00"], 4: ["19:00", "13:00"], 5: ["11:00", "19:00"], 6: ["11:00", "18:30"]}
GOOD_DAYS = [1, 2, 3, 0, 4, 6, 5]      # Tue, Wed, Thu, Mon, Fri, Sun, Sat


def _metric(r: dict) -> float:
    return float(r.get("views") or r.get("reach") or r.get("blue_reels_play_count") or r.get("post_impressions_unique") or 0)


def learn() -> dict:
    """Per weekday+hour average performance relative to each post's package average."""
    cells = defaultdict(list); n = 0
    for mf in PACKAGES.glob("*/manifest.json"):
        m = load(mf); res = m.get("results") or {}; pub = m.get("published") or {}
        vals = {k: _metric(v) for k, v in res.items() if _metric(v) > 0 and k.startswith("ig-") and "stories" not in k}
        if not vals: continue
        avg = sum(vals.values()) / len(vals)
        for k, v in vals.items():
            at = (pub.get(k) or {}).get("at")
            if not at: continue
            t = dt.datetime.fromisoformat(at)
            t = t.replace(tzinfo=IST) if t.tzinfo is None else t.astimezone(IST)
            cells[(t.weekday(), t.hour)].append(v / avg if avg else 1); n += 1
    score = {f"{d}-{h}": round(sum(v) / len(v), 2) for (d, h), v in cells.items()}
    return {"posts": n, "cells": score}


def slots(n: int = 6, start: dt.date | None = None) -> list[dt.datetime]:
    """The next n good posting times (learned when there is enough data, otherwise the defaults)."""
    start = start or (dt.datetime.now(IST) + dt.timedelta(hours=2)).date()
    L = learn(); out = []
    if L["posts"] >= 8:
        ranked = sorted(L["cells"].items(), key=lambda kv: -kv[1])
        best = [(int(k.split("-")[0]), int(k.split("-")[1])) for k, v in ranked if v >= 1.0][:6] or [(int(k.split("-")[0]), int(k.split("-")[1])) for k, _ in ranked[:3]]
        for day in range(0, 21):
            d = start + dt.timedelta(days=day)
            for wd, hr in best:
                if d.weekday() == wd: out.append(dt.datetime(d.year, d.month, d.day, hr, 0, tzinfo=IST))
            if len(out) >= n: break
    if len(out) < n:
        for day in range(0, 21):
            d = start + dt.timedelta(days=day)
            if d.weekday() in GOOD_DAYS[:5] or day > 6:
                hh, mm = map(int, DEFAULT[d.weekday()][0].split(":"))
                t = dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=IST)
                if t > dt.datetime.now(IST) + dt.timedelta(minutes=30) and t not in out: out.append(t)
            if len(out) >= n: break
    return sorted(out)[:n]


def suggest(pkg: Path, apply: bool = True) -> dict:
    """Plan the package: reel at the best slot, trials / cuts on the following good slots, carousel two slots later,
    stories the morning of reel day, Facebook alongside Instagram. Only fills items without a time."""
    m = load(pkg / "manifest.json"); items = m["items"]; plan = {}
    free = [it for it in items if not it.get("schedule") and not (m.get("published", {}).get(it["id"], {}).get("ok"))]
    if not free: return {}
    S = slots(8); fmt = lambda t: t.strftime("%Y-%m-%dT%H:%M")
    reel_t = next((dt.datetime.fromisoformat(it["schedule"]).replace(tzinfo=IST) for it in items if it["id"] == "ig-reel" and it.get("schedule")), None)
    trials = sorted([it for it in free if it.get("trial")], key=lambda x: x.get("hook", ""))
    k = 0
    if trials:                     # hook tests go first, one per good slot
        for it in trials: plan[it["id"]] = fmt(S[k]); k += 1
    if not reel_t: reel_t = S[min(k, len(S) - 1)]; k += 1
    for it in free:
        if it["id"] in plan: continue
        i = it["id"]
        if i in ("ig-reel", "fb-reel"): plan[i] = fmt(reel_t)
        elif i in ("ig-stories", "fb-stories"): plan[i] = fmt(reel_t.replace(hour=10, minute=0) if reel_t.hour > 11 else reel_t + dt.timedelta(hours=1))
        elif i in ("ig-carousel", "fb-photos"): plan[i] = fmt(S[min(k + 1, len(S) - 1)])
        elif it.get("optional"): plan[i] = fmt(S[min(k + 2, len(S) - 1)])
        else: plan[i] = fmt(S[min(k, len(S) - 1)])
    if apply:
        for it in items:
            if it["id"] in plan: it["schedule"] = plan[it["id"]]
        save(pkg / "manifest.json", m)
    return plan


def hook_results(pkg: Path) -> list[dict]:
    m = load(pkg / "manifest.json"); res = m.get("results") or {}
    rows = [{"id": it["id"], "variant": it.get("hook"), "hook": it.get("hook_text", ""), "views": _metric(res.get(it["id"], {})), "data": res.get(it["id"], {})}
            for it in m["items"] if it.get("hook")]
    if rows and max(r["views"] for r in rows) > 0:
        best = max(rows, key=lambda r: r["views"])
        for r in rows: r["winner"] = r is best
    return rows
