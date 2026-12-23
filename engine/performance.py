"""Weekly report card: how last week's posts did, what worked (format, topic, hook, time, voice) and what to do next.

Uses the numbers `insights` stores in each package (refreshed daily in the cloud, every 6 h while the Studio is open).
Score per post = engagement rate weighted toward what Instagram rewards most:
    (saves×3 + shares×3 + comments×2 + likes + follows×4) / reach × 100
The planner reads the report every Sunday; the owner sees it on Monday in Studio → This week.
"""
from __future__ import annotations

import datetime as dt
import math
import statistics
from collections import defaultdict
from pathlib import Path

from .util import PACKAGES, PROJECTS, ROOT, load, save

WEEKS = ROOT / "weeks"


def week_id(d: dt.date) -> str:
    y, w, _ = d.isocalendar(); return f"{y}-W{w:02d}"


def week_start(wid: str) -> dt.date:
    y, w = wid.split("-W"); return dt.date.fromisocalendar(int(y), int(w), 1)


def _num(v) -> float:
    try: return float(v or 0)
    except (TypeError, ValueError): return 0.0


MIN_REACH = 100          # below this a post says almost nothing about what works
MIN_POSTS = 3


def score(r: dict) -> float:
    """Quality x reach. The engagement rate is pulled towards a normal 3% when few people saw the post, so a carousel seen
    by 6 people can't beat a reel seen by 1,500. Shares, saves and follows count more than likes."""
    reach = _num(r.get("reach")) or _num(r.get("views")) or _num(r.get("post_impressions_unique"))
    if not reach: return 0.0
    acts = _num(r.get("shares")) * 5 + _num(r.get("saved")) * 4 + _num(r.get("follows")) * 4 + _num(r.get("reposts")) * 4 + _num(r.get("comments")) * 3 + _num(r.get("likes"))
    rate = (acts + 200 * .03) / (reach + 200) * 100
    return round(rate * math.log10(reach + 10), 2)


def _fmt(item_id: str) -> str:
    if "trial" in item_id: return "trial reel"
    for k, f in (("carousel", "carousel"), ("photos", "carousel"), ("document", "carousel"), ("image", "image"), ("photo", "image"), ("stories", "stories"), ("reel", "reel"), ("video", "reel")):
        if k in item_id: return f
    return "other"


def rows(start: dt.date, end: dt.date) -> list[dict]:
    """Every published item whose post time falls in [start, end)."""
    out = []
    for mf in PACKAGES.glob("*/manifest.json"):
        m = load(mf); pub = m.get("published") or {}; res = m.get("results") or {}; hist = m.get("history") or {}
        pj = load(PROJECTS / m.get("slug", "") / "project.json") if (PROJECTS / m.get("slug", "") / "project.json").exists() else {}
        reel = load(PROJECTS / m.get("slug", "") / "reel.json") if (PROJECTS / m.get("slug", "") / "reel.json").exists() else {}
        voiced = any(s.get("vo") or s.get("voFile") for s in reel.get("scenes", []))
        items = {i["id"]: i for i in m.get("items", [])}
        for iid, p in pub.items():
            if not p.get("ok") or not p.get("at"): continue
            t = dt.datetime.fromisoformat(p["at"][:19])
            if not (start <= t.date() < end): continue
            r = (hist.get(iid) or {}).get("7d") or (hist.get(iid) or {}).get("3d") or res.get(iid) or {}
            it = items.get(iid, {})
            out.append({"package": mf.parent.name, "project": m.get("project"), "item": iid, "platform": iid.split("-")[0], "format": _fmt(iid),
                        "kind": pj.get("format") or pj.get("kind", ""), "hook": it.get("hook_text") or (reel.get("meta") or {}).get("hook", ""),
                        "variant": it.get("hook"), "voice": voiced, "day": t.strftime("%a"), "hour": t.hour, "at": p["at"],
                        "reach": _num(r.get("reach") or r.get("post_impressions_unique")), "views": _num(r.get("views") or r.get("blue_reels_play_count")),
                        "saves": _num(r.get("saved")), "shares": _num(r.get("shares")), "comments": _num(r.get("comments")), "likes": _num(r.get("likes")),
                        "follows": _num(r.get("follows")), "watch_ms": _num(r.get("ig_reels_avg_watch_time")), "skip": r.get("reels_skip_rate"), "score": score(r), "removed": bool(p.get("removed") or r.get("removed")) and "stories" not in iid, "has_data": bool(r)})
    return sorted(out, key=lambda x: x["at"])


def _avg(group: dict[str, list[dict]], key="score") -> dict:
    return {k: {"posts": len(v), "avg_score": round(statistics.mean(x[key] for x in v), 2), "avg_reach": round(statistics.mean(x["reach"] for x in v))} for k, v in group.items() if v}


def report(wid: str | None = None) -> dict:
    """Report for a week (default: last week). Writes weeks/<week>/report.json and report.md."""
    if not wid: wid = week_id(dt.date.today() - dt.timedelta(days=7))
    start = week_start(wid); end = start + dt.timedelta(days=7)
    R = [r for r in rows(start, end) if r["platform"] in ("ig", "fb", "li")]
    ig = [r for r in R if r["platform"] == "ig" and r["has_data"] and r["format"] != "stories"]
    by = lambda key: _avg({k: [r for r in ig if str(r[key]) == k] for k in {str(r[key]) for r in ig}})
    rep = {"week": wid, "from": start.isoformat(), "to": (end - dt.timedelta(days=1)).isoformat(), "posted": len(R), "measured": len(ig),
           "removed": [f"{r['project']} · {r['item']}" for r in R if r["removed"]],
           "totals": {k: int(sum(r[k] for r in ig)) for k in ("reach", "views", "saves", "shares", "comments", "likes", "follows")},
           "best": sorted(ig, key=lambda r: -r["score"])[:3], "worst": sorted(ig, key=lambda r: r["score"])[:2] if len(ig) > 3 else [],
           "by_format": by("format"), "by_kind": by("kind"), "by_day": by("day"), "by_hour": by("hour"), "by_voice": by("voice"),
           "hook_tests": [r for r in ig if r["variant"]], "suggestions": [], "boost": []}
    s = rep["suggestions"]
    if not ig:
        s.append("No measured posts yet. Results arrive a few hours after posting; the next report will have numbers.")
    else:
        bf = rep["by_format"]
        solid = lambda g: {k: v for k, v in g.items() if v["posts"] >= MIN_POSTS and v["avg_reach"] >= MIN_REACH}
        if sum(r["reach"] >= MIN_REACH for r in ig) < MIN_POSTS:
            s.append(f"Too early for conclusions: fewer than {MIN_POSTS} posts reached {MIN_REACH} people. Keep testing hooks; watch time and shares come first.")
        bf = solid(bf)
        if len(bf) > 1:
            top = max(bf.items(), key=lambda kv: kv[1]["avg_score"]); low = min(bf.items(), key=lambda kv: kv[1]["avg_score"])
            if low[1]["avg_score"] and top[1]["avg_score"] >= 1.5 * low[1]["avg_score"]:
                s.append(f"{top[0].capitalize()}s scored {top[1]['avg_score']} vs {low[1]['avg_score']} for {low[0]}s. Consider one more {top[0]} and one less {low[0]} next week (Weekly mix).")
        bk = solid(rep["by_kind"])
        if len(bk) > 1:
            top = max(bk.items(), key=lambda kv: kv[1]["avg_score"]); s.append(f"Best topic type: {top[0]} (score {top[1]['avg_score']}). The planner will lean toward it within your mix.")
        bh = {int(k): v for k, v in solid(rep["by_hour"]).items()}
        if len(bh) > 1:
            h = max(bh.items(), key=lambda kv: kv[1]["avg_reach"])[0]; s.append(f"Highest reach around {h:02d}:00. Best-time scheduling uses this once enough posts have results.")
        bv = solid(rep["by_voice"])
        if "True" in bv and "False" in bv:
            better = "with" if bv["True"]["avg_score"] > bv["False"]["avg_score"] else "without"
            s.append(f"Reels {better} voice-over did better ({bv['True']['avg_score']} vs {bv['False']['avg_score']}).")
        if rep["removed"]: s.append("Instagram removed: " + "; ".join(rep["removed"]) + ". Check Account status in the Instagram app before reposting.")
        med = statistics.median([r["reach"] for r in ig]) if ig else 0
        rep["boost"] = [r for r in sorted(ig, key=lambda r: -r["score"]) if r["reach"] >= 300 and r["format"] in ("reel", "carousel")][:2]
        if rep["boost"]: s.append("Worth boosting with a small ad budget (already strong without ads): " + "; ".join(f"{r['project']} ({r['format']}, score {r['score']})" for r in rep["boost"]) + f". Median reach was {int(med)}.")
    d = WEEKS / wid; d.mkdir(parents=True, exist_ok=True)
    save(d / "report.json", rep); (d / "report.md").write_text(to_md(rep), encoding="utf-8")
    return rep


def to_md(rep: dict) -> str:
    L = [f"# Report card · {rep['week']} ({rep['from']} → {rep['to']})", "",
         f"Posted {rep['posted']} items · measured {rep['measured']} Instagram posts.", "",
         "| Reach | Views | Saves | Shares | Comments | Likes | Follows |", "|---|---|---|---|---|---|---|",
         "| " + " | ".join(str(rep["totals"].get(k, 0)) for k in ("reach", "views", "saves", "shares", "comments", "likes", "follows")) + " |", ""]
    if rep["best"]:
        L += ["## Best posts"] + [f"- **{r['project']}** ({r['format']}, {r['day']} {r['hour']:02d}:00): score {r['score']}, reach {int(r['reach'])}, saves {int(r['saves'])}, shares {int(r['shares'])}" for r in rep["best"]] + [""]
    for title, key in (("By format", "by_format"), ("By topic type", "by_kind"), ("By day", "by_day")):
        if rep[key]: L += [f"## {title}"] + [f"- {k}: score {v['avg_score']}, reach {v['avg_reach']} ({v['posts']} posts)" for k, v in sorted(rep[key].items(), key=lambda kv: -kv[1]["avg_score"])] + [""]
    if rep["hook_tests"]: L += ["## Hook tests"] + [f"- {r['variant']}: “{r['hook']}” score {r['score']}, reach {int(r['reach'])}" for r in rep["hook_tests"]] + [""]
    L += ["## What to do next"] + [f"- {x}" for x in rep["suggestions"]]
    return "\n".join(L) + "\n"
