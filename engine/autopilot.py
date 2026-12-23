"""Weekly autopilot: the system plans, makes and schedules next week's tech-insight and website-inspiration posts;
the owner reviews once on Monday (Studio → This week, or the GitHub issue on the phone); approved posts go out all week
from the cloud (GitHub Actions) while the PC is off.

Files
  brands/oddlambda/autopilot.json   default weekly mix (Studio → Weekly mix)
  weeks/<YYYY-Www>/mix.json         the mix for one week (set a week ahead; defaults to autopilot.json)
  weeks/<W>/brief.json + brief.md   research pack for the planner (trends, last week's report, calendar, learnings)
  weeks/<W>/plan.json               the plan: one item per post, with status
  weeks/<W>/report.json + .md       report card (performance.py)

Item status flow
  planned → captured (site captured / posts grabbed) → written (storyboards + captions) → rendered (package, hosted,
  scheduled) → approved → posted        side exits: dropped · moved (to next week) · redo (with a note) · failed (error)

Who does what
  Sunday 19:00 IST  cloud: `autopilot prepare`  (trends, results, report card, brief)
  Monday            the planner (the owner pastes WEEKLY_PROMPT.md into Claude, or the Claude API with AUTOPILOT_BRAIN=api) writes next week
  on push           cloud: `autopilot materialize` (capture/grab), planner writes storyboards, `autopilot build` renders
  Monday            owner: approve this week / edit / drop / move / redo
  Tue–Sun           cloud: `publish-due` posts approved items at their times; results pulled daily
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import time
import traceback
from pathlib import Path

from .util import BRANDS, PACKAGES, PROJECTS, ROOT, load, save, slugify

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
WEEKS = ROOT / "weeks"
CFG = BRANDS / "oddlambda" / "autopilot.json"
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DEFAULT_MIX = {
    "enabled": False,          # replaced by content packs (Studio -> Content packs); turn on again in Weekly mix
    "reels": 4, "carousels": 2, "images": 1, "stories_per_day": 2,
    "split": {"insight": 40, "showcase": 40, "trending": 20},
    "days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
    "your_slots": [{"day": "Thu", "note": "Your slot: client work / offer / testimonial"}],
    "times": {"reel": "19:30", "carousel": "13:30", "image": "13:30", "stories": "10:30", "alt": "12:30"},
    "linkedin": True, "voice": False, "hook_tests": 1,
    "series": {"insight": "Tech brief", "showcase": "Website inspiration", "trending": "Breaking"},
}


def today() -> dt.date:
    return dt.datetime.now(IST).date()


def week_id(d: dt.date) -> str:
    y, w, _ = d.isocalendar(); return f"{y}-W{w:02d}"


def week_start(wid: str) -> dt.date:
    y, w = wid.split("-W"); return dt.date.fromisocalendar(int(y), int(w), 1)


def next_week() -> str:
    t = today(); return week_id(t + dt.timedelta(days=7 - t.weekday()))


def this_week() -> str:
    return week_id(today())


def wdir(wid: str) -> Path:
    d = WEEKS / wid; d.mkdir(parents=True, exist_ok=True); return d


# ------------------------------------------------------------------ mix
def default_mix() -> dict:
    return {**DEFAULT_MIX, **(load(CFG) if CFG.exists() else {})}


def get_mix(wid: str) -> dict:
    p = WEEKS / wid / "mix.json"
    return {**default_mix(), **(load(p) if p.exists() else {})}


def set_mix(wid: str | None, mix: dict, as_default: bool = False) -> dict:
    clean = {k: v for k, v in mix.items() if k in DEFAULT_MIX}
    for k in ("reels", "carousels", "images", "stories_per_day", "hook_tests"):
        if k in clean: clean[k] = max(0, min(14, int(clean[k])))
    if as_default:
        base = load(CFG) if CFG.exists() else {}
        if clean.get("hook_tests"): base.pop("trial_reels_blocked", None)          # you turned hook tests back on
        save(CFG, {**base, **default_mix(), **clean} if not base else {**base, **clean})
    if wid: save(wdir(wid) / "mix.json", {**get_mix(wid), **clean})
    return get_mix(wid) if wid else default_mix()


def slots(wid: str, mix: dict | None = None) -> list[dict]:
    """Spread the week's posts over the posting days (your-slot days get none), one format per slot."""
    mix = mix or get_mix(wid); start = week_start(wid)
    yours = {s["day"] for s in mix.get("your_slots", [])}
    days = [d for d in mix["days"] if d not in yours] or mix["days"]
    fmts = []
    queue = {"reel": mix["reels"], "carousel": mix["carousels"], "image": mix["images"]}
    while any(queue.values()):                                  # interleave: reel, carousel, reel, image, …
        for f in ("reel", "carousel", "reel", "image"):
            if queue[f] > 0: fmts.append(f); queue[f] -= 1
    out, used = [], {}
    for k, f in enumerate(fmts):
        day = days[k % len(days)]
        t = mix["times"].get(f, "19:30")
        if (day, t) in used: t = mix["times"].get("alt", "12:30") if t != mix["times"].get("alt") else "17:30"
        used[(day, t)] = 1
        date = start + dt.timedelta(days=DAYS.index(day))
        out.append({"day": day, "date": date.isoformat(), "time": t, "format": f})
    return sorted(out, key=lambda s: (s["date"], s["time"]))


def kinds_for(n: int, split: dict) -> list[str]:
    """Largest-remainder split of n posts into insight / showcase / trending."""
    tot = sum(split.values()) or 1
    raw = {k: n * v / tot for k, v in split.items()}
    got = {k: int(v) for k, v in raw.items()}
    for k in sorted(raw, key=lambda k: -(raw[k] - got[k]))[: n - sum(got.values())]: got[k] += 1
    order = []
    while any(got.values()):
        for k in ("insight", "showcase", "trending"):
            if got.get(k, 0) > 0: order.append(k); got[k] -= 1
    return order


# ------------------------------------------------------------------ plan
def plan_path(wid: str) -> Path: return WEEKS / wid / "plan.json"


def get_plan(wid: str) -> dict:
    p = plan_path(wid)
    return load(p) if p.exists() else {"week": wid, "start": week_start(wid).isoformat(), "status": "empty", "items": []}


def save_plan(plan: dict):
    plan["updated"] = dt.datetime.now(IST).isoformat(timespec="minutes")
    st = [i["status"] for i in plan["items"] if not i.get("your_slot")]
    plan["status"] = ("empty" if not st else "approved" if all(s in ("approved", "posted", "dropped", "moved") for s in st)
                      else "review" if all(s in ("rendered", "approved", "posted", "dropped", "moved", "failed", "redo") for s in st) else "in progress")
    save(plan_path(plan["week"]), plan)


def skeleton(wid: str) -> dict:
    """An empty plan with one slot per post (format, day, time, suggested kind) for the planner to fill in."""
    mix = get_mix(wid); S = slots(wid, mix); K = kinds_for(len(S), mix["split"])
    # trending stories work best as quick reels: move them onto reel slots where possible
    for a in [k for k, s in enumerate(S) if K[k] == "trending" and s["format"] != "reel"]:
        b = next((k for k, s in enumerate(S) if s["format"] == "reel" and K[k] != "trending"), None)
        if b is not None: K[a], K[b] = K[b], K[a]
    carried = [i for i in get_plan(week_id(week_start(wid) - dt.timedelta(days=7))).get("items", []) if i.get("status") == "moved"]
    items = []
    for n, (s, k) in enumerate(zip(S, K), start=1):
        it = {"id": f"{wid.lower()}-{n}", "n": n, **s, "kind": k, "title": "", "slug": "", "url": "", "links": [], "brief": "", "take": "", "status": "open"}
        c = next((c for c in carried if c.get("format") == s["format"]), None)
        if c:                                           # moved from last week: same format, new day; re-rendered with the new time
            carried.remove(c)
            it.update({x: c[x] for x in ("kind", "title", "slug", "url", "links", "brief", "take", "note") if c.get(x)}); it["carried_from"] = c["id"]
            it["status"] = "written" if c.get("package") else ("planned" if c.get("slug") else "open")
        items.append(it)
    for y in mix.get("your_slots", []):
        d = week_start(wid) + dt.timedelta(days=DAYS.index(y["day"]))
        items.append({"id": f"{wid.lower()}-you-{y['day'].lower()}", "day": y["day"], "date": d.isoformat(), "time": mix["times"].get("reel", "19:30"),
                      "format": "reel", "kind": "yours", "title": y.get("note", "Your slot"), "status": "yours", "your_slot": True})
    plan = {"week": wid, "start": week_start(wid).isoformat(), "mix": mix, "items": sorted(items, key=lambda i: (i["date"], i["time"]))}
    save_plan(plan)
    return plan


# ------------------------------------------------------------------ brief for the planner
def used_sites() -> list[str]:
    out = []
    for pj in PROJECTS.glob("*/project.json"):
        d = load(pj)
        if d.get("kind") == "showcase" and d.get("url"): out.append(d["url"])
    return out


def brief(wid: str | None = None, refresh_trends: bool = True) -> dict:
    from . import ledger
    from .trends import latest, refresh
    wid = wid or next_week()
    mix = get_mix(wid)
    if not plan_path(wid).exists() or get_plan(wid)["status"] == "empty": skeleton(wid)
    tr = latest()
    if refresh_trends and tr.get("date") != today().isoformat():
        try: tr = refresh(log=lambda *_: None)
        except Exception as ex: tr = dict(tr, errors=[str(ex)])
    prev = week_id(week_start(wid) - dt.timedelta(days=7))
    rep_p = WEEKS / prev / "report.json"
    if not rep_p.exists():
        try:
            from .performance import report
            report(prev)
        except Exception:
            pass
    rep = load(rep_p) if rep_p.exists() else {}
    cal = load(BRANDS / "oddlambda" / "calendar.json") if (BRANDS / "oddlambda" / "calendar.json").exists() else {"events": []}
    s, e = week_start(wid), week_start(wid) + dt.timedelta(days=7)
    events = [x for x in cal["events"] if s.isoformat() <= x["date"] < e.isoformat()]
    pins = {}
    if os.environ.get("SUPABASE_SERVICE_ROLE_KEY"):
        try:
            from .prospect import insights
            pins = insights()
        except Exception:
            pass
    if not pins and (BRANDS / "oddlambda" / "prospect-insights.json").exists(): pins = load(BRANDS / "oddlambda" / "prospect-insights.json")
    learn = (BRANDS / "oddlambda" / "LEARNINGS.md").read_text(encoding="utf-8") if (BRANDS / "oddlambda" / "LEARNINGS.md").exists() else ""
    b = {"week": wid, "from": s.isoformat(), "to": (e - dt.timedelta(days=1)).isoformat(), "mix": mix, "plan": get_plan(wid)["items"],
         "trends": [{k: t.get(k) for k in ("title", "url", "source", "format", "rank", "context", "age_hours")} for t in tr.get("items", [])[:20]],
         "last_week": {k: rep.get(k) for k in ("week", "totals", "best", "by_format", "by_kind", "suggestions", "hook_tests", "removed")} if rep else None,
         "calendar": events, "used_inspiration_sites": used_sites(), "recent_posts": ledger.summary("oddlambda"), "learnings": learn,
         "prospect_insights": pins or None,
         "rules": ["Fill every item with status 'open': title, slug (lowercase-hyphen, unique), kind, brief; showcase: url of a real, impressive, "
                   "working website (not one in used_inspiration_sites; prefer ones relevant to Indian small businesses: restaurants, clinics, "
                   "real estate, salons, D2C brands, studios); trending: url of the real post/article + take (one sentence: what it means for a business owner); "
                   "insight: links (real post/article URLs to grab, optional) + sources in brief. Set status to 'planned'.",
                   "Only real, checkable things: dated sources ≤ 14 days for news; never invent posts, numbers or quotes.",
                   "Keep the format, day and time of each slot (the owner's weekly mix). Don't touch 'yours' slots.",
                   "Vary hooks and formats; use last_week suggestions; use one hook test (hooks on reel-short.json) per week when hook_tests > 0."]}
    d = wdir(wid); save(d / "brief.json", b)
    md = [f"# Planner brief · {wid} ({b['from']} → {b['to']})", "", "## Weekly mix", json.dumps({k: mix[k] for k in ('reels', 'carousels', 'images', 'stories_per_day', 'split', 'days', 'your_slots')}, ensure_ascii=False), "",
          "## Slots to fill (weeks/" + wid + "/plan.json)"] + [f"- {i['id']} · {i['day']} {i['time']} · {i['format']} · {i['kind']} · {i['status']}" for i in b["plan"]]
    md += ["", "## Trending now"] + [f"- [{t['source']}] {t['title']} ({t['format']}) {t.get('url') or ''}" for t in b["trends"][:15]]
    if b["last_week"]: md += ["", "## Last week"] + [f"- {x}" for x in (b["last_week"].get("suggestions") or [])]
    if events: md += ["", "## Calendar this week"] + [f"- {x['date']} {x['name']}" for x in events]
    if pins.get("websites_checked"):
        md += ["", "## Our own website checks (anonymised, for insight posts)",
               f"- {pins['websites_checked']} local business websites checked, {pins['no_website']} businesses with no website, {pins['site_down']} sites down (as of {pins['date']})",
               f"- slow on mobile (4 s+): {pins.get('pct_slow_mobile_over_4s')}% · not mobile-friendly: {pins.get('pct_not_mobile_friendly')}% · no HTTPS: {pins.get('pct_no_https')}% · "
               f"missing Google basics: {pins.get('pct_missing_google_basics')}% · no WhatsApp/call button: {pins.get('pct_no_whatsapp_or_call_button')}% · median score {pins.get('median_score')}/100",
               *[f"- {k}: {v['businesses']} businesses, {v['no_website']} without a website, {v['weak']} of {v['checked']} sites weak" for k, v in list(pins.get("by_niche_city", {}).items())[:8]],
               f"- Rule: {pins['rules']}"]
    try:
        from . import style_refs as SR
        liked = SR.brief_lines()
    except Exception:
        liked = []
    if liked:
        md += ["", "## Posts the owner liked (borrow the style, not the content)", *liked,
               "- Rule: plan at least two items this week that use these formats or angles, and say in the brief which liked post (L1, L2…) each one borrows from. "
               "Details and screenshots: style-refs/STYLE_REFS.md. " + SR.RULES]
    md += ["", "## Rules"] + [f"- {r}" for r in b["rules"]]
    (d / "brief.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return b


# ------------------------------------------------------------------ materialize: create projects, capture sites, grab posts
def _project_for(it: dict, mix: dict) -> dict:
    kind = it["kind"]
    fmts = [it["format"]] + (["stories"] if mix.get("stories_per_day", 0) > 0 else [])
    pj = {"name": it["title"] or it["slug"], "slug": it["slug"], "brand": "oddlambda", "url": it.get("url", "") if kind == "showcase" else "",
          "kind": "showcase" if kind == "showcase" else "insight", "facts": [], "sources": [], "formats": fmts,
          "style": {"palette": {}, "type": {"display": "archivo-cond", "text": "Geist"}},
          "autopilot": {"week": None, "item": it["id"], "brief": it.get("brief", "")}}
    if kind == "showcase": pj["showcase"] = {"subject": it["title"], "credit": it.get("credit", ""), "why": it.get("brief", "")}
    if kind in ("insight", "trending"): pj.update({"news": bool(it.get("news", True)), "topic": it.get("title", "")})
    if kind == "trending" and it["format"] == "reel":
        pj.update({"format": "breaking", "news": True, "breaking": {"url": it.get("url", ""), "take": it.get("take", ""), "headline": it.get("title", ""), "voice": bool(mix.get("voice"))}})
    if mix.get("voice") and kind != "trending": pj["voice_wanted"] = True
    if not mix.get("linkedin", True): pj["linkedin"] = False
    return pj


def materialize(wid: str, log=print) -> dict:
    """Create the projects, capture the sites, record the scroll videos and grab the posts.
    Two sites are captured at a time (AUTOPILOT_PARALLEL); scroll recordings run one at a time so their motion stays smooth.
    Each finished post is saved straight away, so a stuck site never blocks the others."""
    import threading
    from concurrent.futures import ThreadPoolExecutor
    from .capture import capture
    from .grab import grab
    from .templates import breaking
    plan = get_plan(wid); mix = plan.get("mix") or get_mix(wid)
    todo = [it for it in plan["items"] if it.get("status") == "planned"]
    if not todo: return plan
    rec_lock, log_lock = threading.Lock(), threading.Lock()

    def say(msg):
        with log_lock: log(msg)

    def work(it):
        try:
            if not it.get("slug"): it["slug"] = slugify(it.get("title") or it["id"])[:48]
            pdir = PROJECTS / it["slug"]
            (pdir / "captures").mkdir(parents=True, exist_ok=True); (pdir / "assets").mkdir(exist_ok=True)
            pj = _project_for(it, mix); pj["autopilot"]["week"] = wid
            if (pdir / "project.json").exists(): pj = {**load(pdir / "project.json"), **{k: pj[k] for k in ("formats", "autopilot")}}
            save(pdir / "project.json", pj)
            cfg = load(pdir / "project.json").get("capture", {})
            if it["kind"] == "showcase" and it.get("url"):
                t = time.monotonic(); say(f"capture {it['slug']} {it['url']}")
                res = capture(it["url"], pdir, None, 3, cfg)
                if res.get("warning"): raise RuntimeError(res["warning"] if "Nothing could" in res["warning"] else "Capture came out blank (intro screen or 3D didn't load). Pick another site or recapture with --click.")
                say(f"  {it['slug']}: captured in {time.monotonic() - t:.0f}s")
                with rec_lock:                              # real motion for the reel; one recording at a time
                    try:
                        from .record import record
                        t = time.monotonic(); say(f"record {it['slug']}"); record(it["url"], pdir, 14, cfg, log=say)
                        say(f"  {it['slug']}: recorded in {time.monotonic() - t:.0f}s")
                    except BaseException as ex: say(f"  no scroll recording for {it['slug']}: {ex}")
            for link in [l for l in ([it.get("url")] if it["kind"] == "trending" else []) + list(it.get("links") or []) if l]:
                try: say(f"grab {link}"); grab(pdir, link)
                except BaseException as ex: say(f"  could not grab {link}: {ex}")
            if it["kind"] == "trending" and it["format"] == "reel":
                breaking(pdir, True); it["status"] = "written"           # template: ready to render without the planner
            else:
                it["status"] = "captured"
            it.pop("error", None)
        except BaseException as ex:
            it["status"] = "failed"; it["error"] = str(ex)[:400]; say(f"  {it.get('slug')}: failed: {ex}")
        with log_lock: save_plan(plan)              # progress survives a stop or a crash

    n = max(1, int(os.environ.get("AUTOPILOT_PARALLEL", "2") or 2))
    t0 = time.monotonic()
    with ThreadPoolExecutor(max_workers=n) as ex:
        list(ex.map(work, todo))
    save_plan(plan)
    log(f"done: {len(todo)} posts in {(time.monotonic() - t0) / 60:.1f} min")
    return plan


# ------------------------------------------------------------------ written? (storyboards present)
NEEDS = {"reel": ["reel.json", "content.json"], "carousel": ["carousel.json", "content.json"], "image": ["carousel.json", "content.json"]}


def detect_written(wid: str) -> dict:
    plan = get_plan(wid); changed = False
    for it in plan["items"]:
        if it.get("status") in ("captured", "redo") and it.get("slug"):
            pdir = PROJECTS / it["slug"]
            if all((pdir / f).exists() for f in NEEDS[it["format"]]) and (it.get("status") != "redo" or _hash(pdir) != it.get("rendered_hash")):
                it["status"] = "written"; changed = True
    if changed: save_plan(plan)
    return plan


def _hash(pdir: Path) -> str:
    h = hashlib.sha1()
    for f in sorted(pdir.glob("*.json")): h.update(f.name.encode()); h.update(f.read_bytes())
    return h.hexdigest()[:12]


# ------------------------------------------------------------------ build: render, package, host, schedule
def build(wid: str, log=print, limit: int | None = None) -> dict:
    from .host import host, r2_ready
    from .package import build as package_build
    from .produce import all_outputs
    from .qa import check_storyboard
    plan = detect_written(wid); mix = plan.get("mix") or get_mix(wid); n = 0
    for it in plan["items"]:
        if it.get("status") != "written": continue
        if limit is not None and n >= limit: break
        pdir = PROJECTS / it["slug"]
        try:
            log(f"build {it['id']} {it['slug']} ({it['format']})")
            pj = load(pdir / "project.json")
            first = "reel.json" if it["format"] == "reel" else "carousel.json"
            if first == "reel.json":
                rep = check_storyboard(pdir, "reel.json", "reel")
                if rep["errors"]: raise RuntimeError("Check failed: " + "; ".join(map(str, rep["errors"][:3])))
            only = {"reel": ["reel", "hooks", "covers"], "carousel": ["carousel", "covers"], "image": ["carousel", "covers"]}[it["format"]]
            if "stories" in (pj.get("formats") or []) and (pdir / "stories.json").exists(): only.append("stories")
            all_outputs(pdir, None, only)
            pkg = package_build(pdir)
            if r2_ready() or os.environ.get("VERCEL_TOKEN"): host(pkg)
            schedule_package(pkg, it, mix)
            m = load(pkg / "manifest.json"); m["week"] = wid; m["plan_item"] = it["id"]; save(pkg / "manifest.json", m)
            it.update({"status": "rendered", "package": pkg.name, "rendered_hash": _hash(pdir), "rendered_at": dt.datetime.now(IST).isoformat(timespec="minutes")})
            it.pop("error", None); n += 1
        except BaseException as ex:
            it["status"] = "failed"; it["error"] = str(ex)[:400]; log(f"  failed: {ex}"); traceback.print_exc()
        save_plan(plan)
    return plan


def schedule_package(pkg: Path, it: dict, mix: dict):
    """Times from the plan: the post at its slot, stories that morning, Trial Reels for hook tests on the next days."""
    m = load(pkg / "manifest.json")
    day = dt.date.fromisoformat(it["date"]); t = it["time"]
    at = lambda d, hm: f"{d.isoformat()}T{hm}"
    trials = sorted([i for i in m["items"] if i.get("trial")], key=lambda i: i.get("hook", ""))
    for i in m["items"]:
        if i.get("trial"):
            k = trials.index(i); i["schedule"] = at(day + dt.timedelta(days=k + 1), mix["times"].get("alt", "12:30"))
        elif "stories" in i["id"]: i["schedule"] = at(day, mix["times"].get("stories", "10:00"))
        else: i["schedule"] = at(day, t)
        if i["platform"] == "linkedin": i["enabled"] = bool(mix.get("linkedin", True)) and bool(os.environ.get("LINKEDIN_TOKEN"))
    save(pkg / "manifest.json", m)


# ------------------------------------------------------------------ owner actions
def _item(plan: dict, ref: str) -> dict:
    for it in plan["items"]:
        if it["id"] == ref or str(it.get("n")) == str(ref): return it
    raise KeyError(f"No item {ref} in {plan['week']}")


def act(wid: str, ref: str, action: str, note: str = "", by: str = "owner") -> dict:
    from .publish import approve as approve_pkg
    plan = get_plan(wid); it = _item(plan, ref)
    if action == "approve":
        if not it.get("package"): raise ValueError(f"Item {ref} isn't rendered yet ({it['status']}).")
        approve_pkg(PACKAGES / it["package"], by); it["status"] = "approved"; it["approved_by"] = by
    elif action == "unapprove":
        if it.get("package"):
            m = load(PACKAGES / it["package"] / "manifest.json"); m["approved"] = False; save(PACKAGES / it["package"] / "manifest.json", m)
        it["status"] = "rendered"
    elif action == "drop":
        _unapprove(it); it["status"] = "dropped"
    elif action == "move":
        _unapprove(it); it["status"] = "moved"; it["note"] = note
    elif action == "redo":
        _unapprove(it); it["status"] = "redo"; it["note"] = note
    elif action == "rebuild":                       # storyboard/captions edited after rendering: render again
        _unapprove(it); it["status"] = "written"
    elif action == "restore":
        it["status"] = "rendered" if it.get("package") else "planned"
    else:
        raise ValueError(action)
    it.setdefault("log", []).append({"at": dt.datetime.now(IST).isoformat(timespec="minutes"), "action": action, "note": note, "by": by})
    save_plan(plan)
    return it


def _unapprove(it):
    if it.get("package") and (PACKAGES / it["package"] / "manifest.json").exists():
        m = load(PACKAGES / it["package"] / "manifest.json"); m["approved"] = False; save(PACKAGES / it["package"] / "manifest.json", m)


def approve_all(wid: str, by="owner") -> list[str]:
    plan = get_plan(wid); done = []
    for it in plan["items"]:
        if it.get("status") == "rendered": act(wid, it["id"], "approve", by=by); done.append(it["id"])
    return done


# ------------------------------------------------------------------ phone approval: a GitHub issue per week
def issue_body(wid: str) -> str:
    plan = get_plan(wid)
    L = [f"## Weekly plan · {wid} (from {plan['start']})", "",
         "Tick the posts to approve, then comment **/approve**. Other commands: `/approve all` · `/drop 3` · `/move 3` (to next week) · `/redo 3 make the hook punchier` · `/restore 3`.",
         "Nothing posts without approval. Edit captions and scenes in the Studio (This week).", ""]
    for it in plan["items"]:
        if it.get("your_slot"):
            L.append(f"- 🟨 **{it['day']} {it['time']}** · {it['title']}"); continue
        m = load(PACKAGES / it["package"] / "manifest.json") if it.get("package") and (PACKAGES / it["package"] / "manifest.json").exists() else {}
        base = (m.get("hosted") or {}).get("url", "")
        prev = ""
        if base:
            media = (m.get("files") or {})
            if media.get("reel_preview"): prev = f" · [▶ preview]({base}/{media['reel_preview']})"
            elif media.get("carousel"): prev = f" · [🖼 slides]({base}/{media['carousel'][0]['file']})"
            prev += f" · [review page]({base}/index.html)"
        box = "x" if it["status"] in ("approved", "posted") else " "
        flag = {"failed": " ⚠️ failed: " + it.get("error", "")[:120], "redo": " 🔁 redo: " + it.get("note", ""), "dropped": " ✖ dropped", "moved": " ➡ moved to next week"}.get(it["status"], "")
        cap = ""
        if m:
            first = next((i for i in m["items"] if i["platform"] == "instagram" and i.get("caption")), None)
            if first: cap = "\n  > " + first["caption"].split("\n")[0][:140]
        L.append(f"- [{box}] **{it['n']}** · {it['day']} {it['time']} · {it['format']} · {it['kind']} · **{it.get('title') or '(open)'}** · _{it['status']}_{prev}{flag}{cap}")
    rep = WEEKS / week_id(week_start(wid) - dt.timedelta(days=7)) / "report.md"
    if rep.exists(): L += ["", "<details><summary>Last week's report card</summary>", "", rep.read_text(encoding="utf-8"), "</details>"]
    return "\n".join(L)


def _gh(method, path, **kw):
    import requests
    tok, repo = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not tok or not repo: raise RuntimeError("GITHUB_TOKEN / GITHUB_REPOSITORY not set (runs inside GitHub Actions)")
    r = requests.request(method, f"https://api.github.com/repos/{repo}/{path}", headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}, timeout=30, **kw)
    if r.status_code >= 400: raise RuntimeError(f"GitHub {r.status_code}: {r.text[:200]}")
    return r.json() if r.content else {}


def issue(wid: str) -> int:
    plan = get_plan(wid); body = issue_body(wid)
    title = f"Weekly plan {wid} · {sum(1 for i in plan['items'] if i['status'] == 'rendered')} to review"
    if plan.get("issue"):
        _gh("PATCH", f"issues/{plan['issue']}", json={"title": title, "body": body}); return plan["issue"]
    try: _gh("POST", "labels", json={"name": "weekly-plan", "color": "E3202C"})
    except Exception: pass
    n = _gh("POST", "issues", json={"title": title, "body": body, "labels": ["weekly-plan"]})["number"]
    plan = get_plan(wid); plan["issue"] = n; save_plan(plan)
    return n


def apply_comment(wid: str, body_text: str, comment: str, by: str = "owner") -> list[str]:
    """Apply a phone command from the issue: ticked boxes + /approve, /approve all, /drop n, /move n, /redo n note, /restore n."""
    out = []
    c = comment.strip()
    if re.match(r"^/approve\s+all\b", c, re.I):
        return [f"approved {x}" for x in approve_all(wid, by)]
    if re.match(r"^/approve\b", c, re.I):
        for n in re.findall(r"- \[[xX]\] \*\*(\d+)\*\*", body_text):
            try:
                it = _item(get_plan(wid), n)
                if it["status"] == "rendered": act(wid, n, "approve", by=by); out.append(f"approved {n}")
            except Exception as ex: out.append(f"{n}: {ex}")
        return out or ["Nothing ticked (or nothing ready). Tick the boxes first, then comment /approve."]
    m = re.match(r"^/(drop|move|redo|restore|unapprove)\s+(\d+)\s*(.*)$", c, re.I | re.S)
    if m:
        try: act(wid, m.group(2), m.group(1).lower(), m.group(3).strip(), by); out.append(f"{m.group(1).lower()} {m.group(2)}")
        except Exception as ex: out.append(str(ex))
        return out
    return ["Commands: /approve (ticked) · /approve all · /drop N · /move N · /redo N note · /restore N"]


# ------------------------------------------------------------------ API brain (optional: AUTOPILOT_BRAIN=api)
def plan_with_api(wid: str, log=print) -> dict:
    import anthropic
    b = brief(wid)
    model = os.environ.get("CLAUDE_MODEL") or "claude-sonnet-5-5"
    sys_p = ("You are OddLambda's content planner. Fill next week's plan for an Instagram/Facebook account of a web design & development studio in Delhi "
             "whose audience is Indian small-business owners. Follow every rule. Use web search to confirm news (last 7-14 days) and find real, working, impressive websites. "
             "Reply with JSON only inside <plan>…</plan>: a list of items {id, title, slug, kind, url, links, brief, take, news} for the items with status 'open' (keep their id).")
    msg = anthropic.Anthropic().messages.create(model=model, max_tokens=8000, system=sys_p,
                                                tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": 12}],
                                                messages=[{"role": "user", "content": (WEEKS / wid / "brief.md").read_text(encoding="utf-8") + "\n\nFULL BRIEF JSON:\n" + json.dumps(b, ensure_ascii=False)[:60000]}])
    txt = "".join(getattr(x, "text", "") for x in msg.content)
    items = json.loads(re.search(r"<plan>\s*(\[.*\])\s*</plan>", txt, re.S).group(1))
    plan = get_plan(wid)
    for d in items:
        try: it = _item(plan, d["id"])
        except KeyError: continue
        if it.get("status") != "open": continue
        it.update({k: d[k] for k in ("title", "slug", "kind", "url", "links", "brief", "take", "news") if k in d}); it["status"] = "planned"
    save_plan(plan); log(f"planned {sum(1 for i in plan['items'] if i['status'] == 'planned')} items")
    return plan


def write_with_api(wid: str, log=print) -> dict:
    from .ai import generate
    plan = get_plan(wid)
    for it in plan["items"]:
        if it.get("status") not in ("captured", "redo"): continue
        pdir = PROJECTS / it["slug"]
        want = {"reel": ["reel.json", "reel-short.json", "covers.json", "stories.json", "content.json"],
                "carousel": ["carousel.json", "covers.json", "stories.json", "content.json"], "image": ["carousel.json", "covers.json", "content.json"]}[it["format"]]
        note = (" Owner's note: " + it["note"]) if it.get("note") else ""
        extra = " Make the carousel ONE slide (a single image post)." if it["format"] == "image" else ""
        voice = " Add a spoken `vo` line to every reel scene." if (plan.get("mix") or {}).get("voice") else ""
        try:
            generate(pdir, want, brief=(it.get("brief") or "") + note + extra + voice, rounds=1, log=log); it["status"] = "written"
        except BaseException as ex:
            it["status"] = "failed"; it["error"] = str(ex)[:400]
        save_plan(plan)
    return plan


def status(wid: str) -> dict:
    plan = get_plan(wid)
    for it in plan["items"]:
        if it.get("package") and (PACKAGES / it["package"] / "manifest.json").exists():
            m = load(PACKAGES / it["package"] / "manifest.json")
            pub = m.get("published") or {}
            if pub and all((pub.get(i["id"]) or {}).get("ok") for i in m["items"] if not i.get("optional") or i.get("enabled")) and it["status"] == "approved":
                it["status"] = "posted"
    return plan


def sync(wid: str | None = None) -> dict:
    """Mark posted items, for this week and next."""
    out = {}
    for w in [wid] if wid else [this_week(), next_week()]:
        if not plan_path(w).exists(): continue
        plan = status(w); save_plan(plan); out[w] = plan["status"]
    return out


def prepare(wid: str | None = None, log=print) -> dict:
    """Sunday evening (cloud): pull results, write last week's report card, refresh trends, write next week's brief.
    With AUTOPILOT_BRAIN=api it also plans, writes and renders the whole week with the Claude API."""
    from .performance import report
    wid = wid or next_week()
    try:
        from .meta_tools import insights_all
        insights_all()
    except BaseException as ex:
        log(f"results: {ex}")
    try: report(this_week() if today().weekday() == 6 else week_id(today() - dt.timedelta(days=7)))
    except BaseException as ex: log(f"report: {ex}")
    if not get_mix(wid).get("enabled", True):
        log("Autopilot is off for " + wid); return {"week": wid, "enabled": False}
    b = brief(wid)
    if os.environ.get("AUTOPILOT_BRAIN", "").lower() == "api" and os.environ.get("ANTHROPIC_API_KEY"):
        return run_api(wid, log)
    return {"week": wid, "slots": len(b["plan"])}


def run_api(wid: str, log=print) -> dict:
    plan_with_api(wid, log); materialize(wid, log); write_with_api(wid, log); plan = build(wid, log)
    try: issue(wid)
    except BaseException as ex: log(f"issue: {ex}")
    return plan


# ------------------------------------------------------------------ chat packs: plan in a normal Claude chat (no GitHub access for Claude)
DOCS = ["docs/PLAYBOOK.md", "docs/SCENES.md", "docs/GROWTH.md", "brands/oddlambda/LEARNINGS.md", "skill/SKILL.md", "brands/oddlambda/brand.json"]
PLAN_FIELDS = ("title", "slug", "kind", "url", "links", "brief", "take", "news", "credit")


def _zip_docs(z):
    for d in DOCS:
        if (ROOT / d).exists(): z.write(ROOT / d, d)


def pack_plan(wid: str) -> Path:
    """Zip for step 1: the planner brief + plan for a Claude chat. Claude returns claude-plan-<week>.zip (plan.json)."""
    import zipfile
    if not (WEEKS / wid / "brief.md").exists(): brief(wid)
    plan = get_plan(wid); n = sum(1 for i in plan["items"] if i.get("status") == "open")
    prompt = f"""# For Claude: plan OddLambda's week {wid} (step 1 of 2)

Use the **oddlambda-social** skill (section "Mode W", chat version). OddLambda is a web design & development studio in Delhi;
the audience is Indian small-business owners. Read everything in this zip first: brief.md (trends, last week's report card,
festival calendar, used sites, rules), plan.json, docs/PLAYBOOK.md, docs/GROWTH.md, brands/oddlambda/LEARNINGS.md (mandatory).

Fill the {n} items in plan.json whose status is "open":
- keep id, n, day, date, time and format; never touch "yours" items; you may swap kinds between open items;
- set title, slug (lowercase-hyphen, unique, ≤ 40 chars), brief (angle, hook idea, sources with dates), status "planned";
- showcase: url of a real, working, impressive website (search the web; not in used_inspiration_sites; relevant to Indian
  small businesses where possible; no intro/3D-only sites); never imply OddLambda built it; credit if known;
- insight: news from the last 14 days with primary sources and exact dates; links = real post/article URLs to show (optional);
- trending (reel slots): url of the real post/article from the last 7 days + take (one sentence: what it means for a business owner).
Only real, checkable things. Use last week's suggestions, the calendar and the trends.
LIKED POSTS: if style-refs/STYLE_REFS.md is in this zip, the owner saved posts they like (with screenshots and frame sheets).
Plan at least two items in those formats or angles and write in each brief which liked post (L1, L2…) it borrows from and what.
Borrow the style, never the content.

First show me the plan as a table (day · time · format · kind · title · site/source) and wait for my changes or OK.
Then send me **claude-plan-{wid}.zip** containing only the updated plan.json.
"""
    out = WEEKS / wid / f"planner-pack-{wid}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("PROMPT.md", prompt)
        for f in ("brief.md", "brief.json", "plan.json"): z.write(WEEKS / wid / f, f)
        _zip_docs(z)
        try:
            from . import style_refs as SR; SR.add_to_zip(z)
        except Exception:
            pass
    return out


def pack_write(wid: str) -> Path:
    """Zip for step 2: captures + project files for every captured/redo item. Claude returns claude-posts-<week>.zip."""
    import zipfile
    plan = get_plan(wid); todo = [i for i in plan["items"] if i.get("status") in ("captured", "redo") and i.get("slug")]
    if not todo: raise ValueError("Nothing to write: no item is 'captured' or 'redo'. Import the plan and capture first.")
    mix = plan.get("mix") or get_mix(wid)
    want = {"reel": "reel.json (+ reel-short.json with 2 alternative `hooks` for ONE reel this week" + (")" if mix.get("hook_tests") else ", only if hook tests are on: they are off)") + ", covers.json, stories.json, content.json",
            "carousel": "carousel.json (7–10 slides, last one an `ask` slide), covers.json, stories.json, content.json",
            "image": "carousel.json with exactly ONE slide, covers.json, content.json (with instagram.image_caption)"}
    lines = [f"- **{i['slug']}** · {i['day']} {i['time']} · {i['format']} · {i['kind']} · {i.get('title', '')}" + (f"\n  REDO, owner's note: {i['note']}" if i.get("status") == "redo" and i.get("note") else "")
             + f"\n  files: {want[i['format']]}" for i in todo]
    prompt = f"""# For Claude: write OddLambda's posts for week {wid} (step 2 of 2)

Use the **oddlambda-social** skill (Mode A rules for each project). For each project below, the folder projects/<slug>/ has
project.json, captures/ (screenshots, contact sheets sheet-desktop.jpg / sheet-mobile.jpg, content.json with the site's text)
and assets/ (grabbed posts in assets/media.json). Look at the contact sheets and key captures before writing.
Follow docs/SCENES.md exactly (schema, image paths must match files in captures/ and assets/, ≤ 5.5 words per second of scene),
docs/PLAYBOOK.md and brands/oddlambda/LEARNINGS.md. Every post needs a different hook formula, music preset and seed.
{"Add a spoken `vo` line to every reel scene (voice-over is on)." if mix.get("voice") else "No voice-over this week."}
Showcase: "you can have a website like this", never imply OddLambda built it. Insight/trending: every claim sourced, with dates.
Showcase projects also have SCROLL RECORDINGS of the live site (real 3D / animation): captures/scroll-desktop.mp4 and
captures/scroll-mobile.mp4 (about 14 s each; captures/scroll-*-mid.jpg shows a frame). The videos aren't in this zip
but exist on the owner's PC: use them in reels with the `clip` scene, e.g.
{{"type": "clip", "video": "captures/scroll-desktop.mp4", "device": "browser", "url": "site.com", "srcStart": 2, "beats": 8, "chip": "…", "lines": ["…"]}}
or "device": "phone" with scroll-mobile.mp4. Use 2–3 clip scenes per showcase reel for the motion moments; stills for the rest.

STYLE: if style-refs/STYLE_REFS.md is in this zip, the owner saved posts they like. Look at the screenshots and frame sheets
(…-frames.jpg = 16 frames of a reel) and write in that style, but only the aspects the owner marked (hook, pacing, text, colours…).
Build it with docs/SCENES.md scenes and custom scenes, OddLambda's own topics, captures and brand. Borrow the style, never the content:
no copied words, footage, characters, logos or exact designs. If a plan brief names a liked post (L1, L2…), follow it.
In your 1-line summary per post, say which liked post it borrows from (or "none").

{chr(10).join(lines)}

Send me **claude-posts-{wid}.zip** with the files at projects/<slug>/<file>.json (and project.json only if you changed facts,
sources, style or meta). Then 1 line per post: hook · music.
"""
    out = WEEKS / wid / f"writer-pack-{wid}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("PROMPT.md", prompt); z.write(WEEKS / wid / "plan.json", "plan.json"); _zip_docs(z)
        try:
            from . import style_refs as SR; SR.add_to_zip(z)
        except Exception:
            pass
        for i in todo:
            pdir = PROJECTS / i["slug"]
            for f in pdir.glob("*.json"): z.write(f, f"projects/{i['slug']}/{f.name}")
            for sub in ("captures", "assets"):
                for f in sorted((pdir / sub).glob("*")) if (pdir / sub).exists() else []:
                    if f.is_file() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".json") and not f.name.startswith("_") and f.stat().st_size < 4_000_000:
                        z.write(f, f"projects/{i['slug']}/{sub}/{f.name}")
    return out


def import_pack(wid: str, name: str, data: bytes) -> dict:
    """Import what Claude sent back: a plan (plan.json) and/or post files (projects/<slug>/*.json)."""
    import io
    import zipfile
    from .bundle import import_
    entries = {}
    if name.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for n in z.namelist():
                if n.endswith(".json") and not n.startswith("__MACOSX"): entries[n] = z.read(n)
    elif name.endswith(".json"):
        entries[name] = data
    out = {"planned": [], "written": {}, "skipped": []}
    pj = next((v for k, v in entries.items() if Path(k).name == "plan.json"), None)
    if pj:
        new = json.loads(pj.decode("utf-8")); plan = get_plan(wid)
        if new.get("week") and new["week"] != wid: raise ValueError(f"This plan is for {new['week']}, not {wid}. Open that week and import there.")
        taken = {i.get("slug") for i in plan["items"] if i.get("slug")}
        for d in new.get("items", []):
            try: it = _item(plan, d.get("id") or d.get("n"))
            except KeyError: continue
            if it.get("status") != "open" or d.get("status") != "planned" or it.get("your_slot"): continue
            upd = {k: d[k] for k in PLAN_FIELDS if d.get(k) not in (None, "")}
            slug = slugify(upd.get("slug") or upd.get("title") or it["id"])[:48]; base = slug; k = 2
            while slug in taken or ((PROJECTS / slug).exists() and not it.get("slug") == slug): slug = f"{base}-{k}"; k += 1
            taken.add(slug); upd["slug"] = slug
            if upd.get("kind") not in ("insight", "showcase", "trending"): upd["kind"] = it["kind"]
            it.update(upd); it["status"] = "planned"; out["planned"].append(it["id"])
        save_plan(plan)
    groups = {}
    for k, v in entries.items():
        parts = Path(k).parts
        if "projects" in parts and len(parts) >= parts.index("projects") + 3:
            slug = parts[parts.index("projects") + 1]; groups.setdefault(slug, []).append((Path(k).name, v))
    if not groups and not pj:
        loose = [(Path(k).name, v) for k, v in entries.items()]
        if loose: raise ValueError("No plan.json or projects/<slug>/ files found. Send the whole zip Claude made (claude-plan-… or claude-posts-…).")
    plan = get_plan(wid); slugs = {i.get("slug"): i for i in plan["items"] if i.get("slug")}
    for slug, files in groups.items():
        if slug not in slugs or not (PROJECTS / slug / "project.json").exists():
            out["skipped"].append(f"{slug}: not a project in {wid}"); continue
        try: out["written"][slug] = import_(PROJECTS / slug, files)
        except Exception as ex: out["skipped"].append(f"{slug}: {ex}")
    if groups: detect_written(wid)
    return out
