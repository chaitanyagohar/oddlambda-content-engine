"""OddLambda business review. Read sales aggregates, plan an experiment, prepare drafts.
No messages, publishing, approvals, charges or writes to the CRM.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

from . import autopilot as ap
from .util import ROOT, BRANDS, PACKAGES, load, save

BRAND = BRANDS / "oddlambda"
STATIC = ROOT / "studio" / "static"
CACHE = ROOT / ".business" / "sales.json"
TERMS = {
    "Local search": r"google (?:maps|business profile)|local seo|near me|map pack",
    "Direct enquiries": r"whatsapp|lead generation|click.to.chat|enquiry|lead form|booking",
    "Online stores": r"shopify|checkout|e.?commerce|online store|product page|cart abandonment",
    "Site quality": r"core web vitals|accessibility|page speed|landing page|mobile conversion",
    "Agency offers": r"web design|website redesign|webflow|wordpress|portfolio site",
}
# Each hypothesis has an observable outcome, an experiment and a stopping rule.
OFFERS = {
    "interior": ("Portfolio to consultation", "Turn one finished room into a page that qualifies renovation enquiries.",
                 "Compare a gallery with a project page that asks for locality, room and budget range.",
                 "Qualified consultations per 100 project visits", "ROOM",
                 ["Show one finished room", "Explain scope and timeline", "Ask for locality and budget"],
                 "Clients save the room. Do they book a call?", "Which details do you ask for before a site visit?",
                 "A project brief builder that turns a saved room into a consultation request."),
    "estate": ("Property visit pilot", "Give one listing a mobile page with clear availability and visit requests.",
               "Compare the usual brochure with a page offering two visit windows. Confirm each request manually.",
               "Confirmed site visits per 100 listing visits", "VISIT",
               ["Show the location first", "Clarify price and availability", "Offer two visit windows"],
               "A brochure download or a site visit?", "What stops buyers from choosing a visit time?",
               "A property comparison sheet that saves buyers a shortlist and requests one tour."),
    "food": ("Menu to booking", "Make a mobile menu that leads directly to a table request.",
             "Test a fast text menu against the current menu link. Confirm the booking with staff.",
             "Confirmed bookings per 100 menu opens", "MENU",
             ["Open without a PDF", "Show hours and directions", "Ask for party size and time"],
             "Can diners book from your menu?", "How often do diners call just to ask about availability?",
             "A shareable group menu that turns selections into a kitchen enquiry."),
    "general": ("Mobile enquiry check", "Help visitors reach the right person from one high-traffic page.",
                "Compare the current page with a single enquiry action and a useful prefilled question.",
                "Qualified enquiries per 100 page visits", "CHECK",
                ["Lead with the service", "Show one piece of proof", "Ask one useful question"],
                "Can a visitor take the next step?", "What makes an enquiry worth following up?",
                "A simple enquiry router that prepares a short brief before opening WhatsApp.")
}


def segment(label):
    name = label.split(" · ")[0].lower()
    for key, pattern in [("interior", "interior|architect"), ("estate", "real.estate|builder|property"),
                         ("food", "cafe|restaurant|bakery")]:
        if re.search(pattern, name):
            return key
    return "general"


def topic(text):
    return next((k for k, exp in TERMS.items() if re.search(exp, text, re.I)), None)


def market_signals(items):
    """Keep reference links for review. Never copy a headline into a public post."""
    out, seen = [], set()
    for t in items:
        title, url = t.get("title") or "", t.get("url") or ""
        tag = topic(title)
        if not tag or url in seen or not re.match(r"^https://[^/\s]+", url):
            continue
        seen.add(url)
        out.append(dict(title=title[:155], url=url, theme=tag, source=str(t.get("source") or "Web")[:40]))
    return out[:5]


def competitor_signals(handles, get):
    """Meta Business Discovery, counts only. Watchlist supplied by the owner."""
    out = []
    for name in list(dict.fromkeys(h.strip().lstrip("@").lower() for h in handles))[:8]:
        if not re.fullmatch(r"[a-z0-9_.]{1,30}", name) or name == "oddlambda":
            continue
        fields = "business_discovery.username(" + name + "){media.limit(12){caption,media_type,like_count,comments_count,timestamp}}"
        try:
            posts = get(fields)["business_discovery"]["media"]["data"]
            counts = Counter(filter(None, (topic(p.get("caption") or "") for p in posts)))
            best = max((p for p in posts if p.get("like_count") is not None),
                       key=lambda p: p["like_count"] + (p.get("comments_count") or 0), default={})
            out.append(dict(handle=name, samples=len(posts), themes=dict(counts),
                            format=best.get("media_type"), latest=max((p.get("timestamp","")[:10] for p in posts),default=None)))
        except (KeyError, ValueError, RuntimeError, OSError, TypeError):
            out.append(dict(handle=name, unavailable=True))
    return out


def crm_rows(db):
    from .prospect import aggregate_rows
    columns = ("category,city,outreach_status,segment,tier,viewed_at,"
               "email_sent_at,whatsapp_sent_at,replied_at,opted_out,lead_key")
    yield from aggregate_rows(db, columns)


def summary(rows, date):
    """Only counts leave the job. Use the existing outreach report's definition of contacted."""
    total = Counter({k: 0 for k in ("waiting_for_review","contacted","viewed","replied","meetings","won")})
    by = defaultdict(Counter)
    for row in rows:
        st = row.get("outreach_status")
        if st == "new" or not st:
            continue
        label = (row.get("category") or "") + " · " + (row.get("city") or "")
        is_sent = bool(row.get("email_sent_at") or row.get("whatsapp_sent_at"))
        c = dict(waiting_for_review=int(st == "drafted" and not row.get("opted_out") and not is_sent),
                 contacted=int(is_sent), viewed=int(is_sent and bool(row.get("viewed_at"))),
                 replied=int(is_sent and bool(row.get("replied_at") or st in ("replied","meeting","won"))),
                 meetings=int(st == "meeting"), won=int(st == "won"))
        total.update(c)
        by[label].update(c, records=1)
    return dict(total, date=str(date), groups={k:dict(v) for k,v in by.items() if v["records"] >= 10})


def shortlist(db, rows, markets):
    """Only numeric CRM IDs and review reasons. Contact details stay in the CRM."""
    from .prospect import TABLE
    picks = []
    seen = {str(r["lead_key"]).strip().lower() for r in rows if r.get("lead_key") and
            (r.get("opted_out") or r.get("email_sent_at") or r.get("whatsapp_sent_at") or r.get("replied_at")
             or r.get("outreach_status") in ("opted_out","sent","viewed","replied","meeting","won"))}
    priority = {m["label"]:i for i,m in enumerate(markets)}
    for row in rows:
        if row.get("opted_out") or row.get("outreach_status") != "drafted":
            continue
        if any(row.get(k) for k in ("email_sent_at","whatsapp_sent_at","replied_at")):
            continue
        label = (row.get("category") or "") + " · " + (row.get("city") or "")
        if label not in priority or row.get("segment") not in ("weak_site","no_website","social_only"):
            continue
        picks.append((priority[label], {"A":0,"B":1}.get(row.get("tier"),2), row["id"],label))
    out = []
    for _, _, rid, label in sorted(picks)[:30]:
        if len(out) == 5:
            break
        match = db.select(TABLE, {"select":"email,phone,whatsapp_number,lead_key,opted_out,outreach_status,segment,qualified_at,email_sent_at,whatsapp_sent_at,replied_at",
                                  "id":f"eq.{rid}", "limit":1})
        if not match:
            continue
        r = match[0]
        if r.get("opted_out") or r.get("outreach_status") != "drafted" or any(r.get(k) for k in ("email_sent_at","whatsapp_sent_at","replied_at")):
            continue
        numbers = set(filter(None, (r.get("phone"),r.get("whatsapp_number"))))
        email = r.get("email")
        keys = {str(x).strip().lower() for x in (email, r.get("lead_key")) if x}
        keys.update(re.sub(r"\D","",p)[-10:] for p in numbers)
        if (not email and not numbers) or seen.intersection(keys) or any(db.suppressed(email, p) for p in numbers or [None]):
            continue
        seen.update(keys)
        out.append(dict(id=int(rid), market=label, reason="Check the mobile enquiry path" if r.get("segment")=="weak_site" else "Verify whether they now have a site",
                        checked=(r.get("qualified_at") or "")[:10]))
    return out


def markets(snapshot, sales):
    ranked = []
    for label, row in snapshot.get("by_niche_city",{}).items():
        if not re.fullmatch(r"[\w &'-]{2,48} · [\w .'-]{2,30}", label):
            continue
        n, weak, missing = row["checked"], row["weak"], row["no_website"]
        if n < 10 or not 0 <= weak <= n or not 0 <= missing <= row["businesses"] - n:
            continue
        metrics = (sales or {}).get("groups",{}).get(label,{})
        # Rank by evidence of a conversation, then the count of addressable cases.
        # No extrapolation to all businesses, conversion forecasts or invented prices.
        keys = ("offer","scope","experiment","metric","keyword","steps","hook","question","product")
        idea = dict(zip(keys, OFFERS[segment(label)]))
        ranked.append(dict(row, label=label, gap=weak+missing, funnel=metrics, **idea))
    return sorted(ranked, key=lambda m: (-m["funnel"].get("won",0), -m["funnel"].get("meetings",0),
                  -m["funnel"].get("replied",0), -m["gap"], -m["checked"], m["label"]))


def social(now):
    last, late, due, formats = None, 0, 0, defaultdict(list)
    for path in PACKAGES.glob("*/manifest.json"):
        m = load(path)
        if m.get("private"):
            continue
        for it in m.get("items",[]):
            key = it["id"]
            if not key.startswith("ig-") or it.get("trial"):
                continue
            result = m.get("published",{}).get(key,{})
            if result.get("ok") and not result.get("dry"):
                last = max(last or "",result.get("at","")[:10])
                metrics = m.get("results",{}).get(key,{})
                if metrics.get("reach") and not result.get("removed") and not metrics.get("removed"):
                    formats[it["kind"]].append(metrics)
            elif m.get("approved") and it.get("schedule") and (not it.get("optional") or it.get("enabled")):
                when = dt.datetime.fromisoformat(it["schedule"])
                age = now - (when if when.tzinfo else when.replace(tzinfo=ap.IST))
                if age >= dt.timedelta(hours=12) or result.get("attempts",0) >= 3:
                    late += 1
                elif age >= dt.timedelta():
                    due += 1
    stats = []
    for fmt, vals in formats.items():
        reach = sum(x["reach"] for x in vals)
        actions = sum((x.get("saved") or 0)+(x.get("shares") or 0) for x in vals)
        stats.append(dict(format=fmt, n=len(vals), avg=round(reach/len(vals)), actions=actions,
                          per100=round(actions*100/reach,1)))
    return dict(last=last, late=late, due=due, formats=sorted(stats,key=lambda x:-x["n"]))


def dashboard(*, live=False, leads=False, sales=None, now=None):
    now = now or dt.datetime.now(ap.IST)
    today = now.date()
    wid = ap.week_id(today+dt.timedelta(days=7))
    warnings, picks, rivals = [], [], []
    source = BRAND / "prospect-insights.json"
    audit = load(source) if source.exists() else {}
    if not audit.get("date") or not 0 <= (today - dt.date.fromisoformat(audit["date"])).days <= 14:
        warnings.append("Website checks need a refresh before using the numbers in public.")
    rows = None
    if live:
        try:
            from .prospect import DB
            db = DB()
            rows = list(crm_rows(db))
            sales = summary(rows,today)
            save(CACHE, sales)
        except (Exception, SystemExit):
            warnings.append("CRM unavailable. Showing the most recent local counts if available.")
        handles = os.getenv("ODD_WATCHLIST","").split(",")
        if any(handles):
            from .meta_tools import _get
            def fetch(fields):
                return _get(os.environ["META_IG_USER_ID"], os.environ["META_PAGE_TOKEN"], fields=fields)
            rivals = competitor_signals(handles, fetch)
    if sales is None and CACHE.exists():
        sales = load(CACHE)
    ranked = markets(audit, sales)
    if sales and sales.get("date")!=str(today):
        warnings.append("Sales totals are from a previous day. Refresh before using them.")
    if leads and rows:
        try:
            picks = shortlist(db, rows, ranked)
        except (Exception, SystemExit):
            warnings.append("Could not confirm suppression checks. No lead IDs returned.")
    brief_path = ap.WEEKS / wid / "brief.json"
    brief = load(brief_path) if brief_path.exists() else {}
    from .trends import latest
    feed = latest()
    use_daily = bool(feed.get("date") and 0 <= (today-dt.date.fromisoformat(feed["date"])).days <= 3)
    signals = market_signals(feed.get("items",[]) if use_daily else brief.get("trends",[]))
    queue = []
    for week in (ap.week_id(today),wid):
        plan = ap.get_plan(week)
        if not plan.get("items"):
            warnings.append(f"{week} has no plan yet.")
        for it in plan.get("items",[]):
            queue.append({k:it.get(k) for k in ("id","day","date","time","format","title","status","your_slot")})
    research = BRAND / "market-research.json"
    references = load(research) if research.exists() else {}
    media = social(now)
    if media["late"]:
        warnings.append(f'{media["late"]} Instagram items need manual review. Check dates before rescheduling.')
    from .campaigns import proposals
    drafts = proposals(wid, ranked, audit.get("date"), today)
    return dict(date=str(today), audit={k:audit.get(k) for k in ("date","websites_checked","businesses","no_website","site_down")},
                markets=ranked, sales=sales, shortlist=picks, watch=rivals, trends=signals, media=media, references=references,
                week=wid, queue=queue, drafts=drafts, warnings=warnings)


def html(data, studio=False):
    page = (STATIC / "business.html").read_text(encoding="utf-8")
    logo = base64.b64encode((BRAND/"mark.png").read_bytes()).decode()
    payload = json.dumps(dict(data, studio=studio),ensure_ascii=False).replace("<","\\u003c")
    demo = base64.b64encode((STATIC/"room-brief.html").read_bytes()).decode()
    return page.replace("__ODD_LOGO__",logo).replace("__ODD_DEMO__",demo).replace("__ODD_DATA__",payload)


def main():
    from . import settings  # load an existing .env
    from .campaigns import stage
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--live",action="store_true",help="Read aggregate CRM counts and configured watchlist")
    cli.add_argument("--html", type=Path, help="Write a private offline report without lead IDs")
    cli.add_argument("--drafts",action="store_true",help="Write next week's draft projects only")
    cli.add_argument("--summary",action="store_true",help="Append a GitHub Actions job summary")
    args = cli.parse_args()
    data = dashboard(live=args.live)
    if args.html:
        args.html.write_text(html(data),encoding="utf-8")
    if args.drafts:
        print(stage(data))
    lines = ["## OddLambda · " + data["date"]]
    s = data["sales"]
    if s is not None:
        lines.append(f'CRM as of {s["date"]} · {s["waiting_for_review"]} drafts · {s["contacted"]} contacted · {s["replied"]} replies · {s["won"]} wins')
    if data["markets"]:
        m = data["markets"][0]
        lines += [f'**{m["label"]}** · {m["weak"]} of {m["checked"]} checked sites flagged. Test {m["offer"]}.',
                  m["experiment"], "Review five relevant leads in /outreach. Check consent and the finding before any contact.",
                  "Ask owners this question first. " + m["question"], "Track " + m["metric"].lower() + "."]
    lines += [f'{data["week"]} · {len(data["drafts"])} proposed drafts. Last recorded Instagram publication {data["media"]["last"] or "unknown"}.']
    lines.extend(data["warnings"])
    for r in data["watch"]:
        lines.append(r["handle"] + " · " + ("unavailable" if r.get("unavailable") else str(r["themes"])))
    for t in data["trends"]:
        lines.append("Research " + t["theme"] + " · " + re.sub(r"[^\w .,!?-]", "", t["title"]))
    report = "\n\n".join(lines) + "\n"
    print(report)
    if args.summary and os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as f:
            f.write(report)


if __name__ == "__main__":
    main()
