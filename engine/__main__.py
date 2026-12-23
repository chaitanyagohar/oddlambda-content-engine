"""OddLambda Content Engine CLI.   python -m engine <command> ...

  new <slug> --name "Client" --url https://x.vercel.app      scaffold a project
  capture <project> [--url U] [--pages / /about] [--limit 8] [--block host1,host2]
  brief <project>                       print captured copy, colours, fonts, ledger + learnings (planning input)
  check <project> [reel.json]           render scene snapshots + transition snapshots, audit, novelty → build/qa/
  produce <project> [--only reel,covers,carousel,stories] [--workers 4]
  qa-video <file.mp4> [--kind reel|story]
  package <project>                     build packages/<date>-<slug>/ (review page, manifest, captions)
  approve <package> [--by name]
  publish <package> [--only ig-reel,fb-reel] [--dry-run] [--yes]
  limits                                Instagram publishing quota
  ledger show [--brand oddlambda] | ledger add <package> --scores '{"hook":8,...}' [--feedback "..."]
  music <project> [reel.json]           compose just the soundtrack (to audition)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import settings  # loads .env into the environment
from .util import PACKAGES, PROJECTS, load, project_dir, save, slugify


def main(argv=None):
    # Windows consoles default to cp1252; print UTF-8 so ×, “ ” and ₹ never crash the CLI
    for st in (sys.stdout, sys.stderr):
        try: st.reconfigure(encoding="utf-8", errors="replace")
        except Exception: pass
    ap = argparse.ArgumentParser(prog="engine", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("new"); a.add_argument("slug"); a.add_argument("--name", required=True); a.add_argument("--url", default=""); a.add_argument("--brand", default="oddlambda"); a.add_argument("--kind", choices=["client", "showcase", "insight", "promo", "audit", "testimonial", "talk"], default="client")
    a = sp.add_parser("capture"); a.add_argument("project"); a.add_argument("--url"); a.add_argument("--pages", nargs="*"); a.add_argument("--limit", type=int, default=8); a.add_argument("--block", default=""); a.add_argument("--prefix", default="", help='e.g. "before-" to capture an old site for before/after')
    a.add_argument("--click", default="", help='text of an intro button to press first, e.g. "ENTER" (comma-separated for several)'); a.add_argument("--wait", type=int, default=0, help="ms to wait after the intro for 3D/WebGL to load, e.g. 8000")
    a.add_argument("--wheel", action="store_true", help="scroll with the mouse wheel (scroll-jacked / 3D sites; detected automatically)")
    a.add_argument("--show", action="store_true", help="show the browser window while capturing (to see what happens)")
    a = sp.add_parser("brief"); a.add_argument("project")
    a = sp.add_parser("check"); a.add_argument("project"); a.add_argument("file", nargs="?", default="reel.json"); a.add_argument("--kind", default=None)
    a = sp.add_parser("produce"); a.add_argument("project"); a.add_argument("--only", default="", help="reel,cuts,covers,carousel,stories,ads,lang"); a.add_argument("--workers", type=int); a.add_argument("--lang", default="", help="comma list, e.g. hi")
    a = sp.add_parser("qa-video"); a.add_argument("file"); a.add_argument("--kind", default="reel")
    a = sp.add_parser("package"); a.add_argument("project")
    a = sp.add_parser("approve"); a.add_argument("package"); a.add_argument("--by", default="owner")
    a = sp.add_parser("publish"); a.add_argument("package"); a.add_argument("--only", default=""); a.add_argument("--dry-run", action="store_true"); a.add_argument("--yes", action="store_true"); a.add_argument("--now", action="store_true", help="ignore schedules and post now")
    sp.add_parser("limits")
    a = sp.add_parser("ledger"); a.add_argument("action", choices=["show", "add"]); a.add_argument("package", nargs="?"); a.add_argument("--brand", default="oddlambda"); a.add_argument("--scores", default="{}"); a.add_argument("--feedback", default="")
    a = sp.add_parser("music"); a.add_argument("project"); a.add_argument("file", nargs="?", default="reel.json")
    a = sp.add_parser("template", help="build storyboards from a template (promo, audit, testimonial, before/after, launch kit)"); a.add_argument("project"); a.add_argument("--force", action="store_true")
    a = sp.add_parser("audit", help="capture + audit a prospect's site and build the private video storyboard"); a.add_argument("slug"); a.add_argument("--name", required=True); a.add_argument("--url", required=True)
    a = sp.add_parser("promo", help="create an offer campaign"); a.add_argument("slug"); a.add_argument("--name", required=True); a.add_argument("--price", required=True); a.add_argument("--ends", required=True, help="YYYY-MM-DD"); a.add_argument("--terms", required=True)
    a.add_argument("--original", default=""); a.add_argument("--festival", default=""); a.add_argument("--include", action="append", default=[]); a.add_argument("--note", default=""); a.add_argument("--keyword", default="OFFER")
    a = sp.add_parser("calendar", help="upcoming festivals and campaign reminders"); a.add_argument("--days", type=int, default=60)
    a = sp.add_parser("landing", help="build the offer landing page inside a package"); a.add_argument("package")
    a = sp.add_parser("host", help="put a package online on Vercel (media URLs for Instagram, landing page)"); a.add_argument("package")
    sp.add_parser("publish-due", help="post every approved item whose scheduled time has come")
    a = sp.add_parser("schedule", help="set when an item posts, e.g. ig-reel 2026-11-01T19:00"); a.add_argument("package"); a.add_argument("item"); a.add_argument("when")
    a = sp.add_parser("insights", help="pull reach/saves/shares for published posts"); a.add_argument("package", nargs="?")
    sp.add_parser("meta-test", help="check the Meta connection and token")
    a = sp.add_parser("meta-discover", help="find Page and Instagram IDs + a non-expiring Page token"); a.add_argument("--user-token", required=True); a.add_argument("--app-id", default=""); a.add_argument("--app-secret", default="")
    a = sp.add_parser("bundle", help="zip a project for planning in a Claude chat (mode A)"); a.add_argument("project")
    a = sp.add_parser("import", help="import storyboard/caption files from Claude (zip or json)"); a.add_argument("project"); a.add_argument("files", nargs="+")
    a = sp.add_parser("ai", help="plan storyboards and captions with the Claude API (mode B)"); a.add_argument("project"); a.add_argument("--brief", default=""); a.add_argument("--rounds", type=int, default=2)
    a = sp.add_parser("grab", help="grab a real post (X, Threads, Instagram, LinkedIn, YouTube) or article as an image"); a.add_argument("project"); a.add_argument("url"); a.add_argument("--name", default=None)
    a = sp.add_parser("voice", help="generate the voice-over for a storyboard and write a preview track"); a.add_argument("project"); a.add_argument("file", nargs="?", default="reel.json"); a.add_argument("--lang", default=None)
    a = sp.add_parser("voices", help="list voices for a provider"); a.add_argument("--provider", default="google"); a.add_argument("--lang", default="")
    a = sp.add_parser("breaking", help="one-story breaking reel from a link: grabs the real post and builds the reel"); a.add_argument("slug"); a.add_argument("--url", required=True)
    a.add_argument("--take", required=True, help="what it means for a business owner, one sentence"); a.add_argument("--headline", default=""); a.add_argument("--voice", action="store_true")
    a = sp.add_parser("trends", help="refresh the trend radar (Google Trends India, Hacker News, Reddit, Product Hunt)"); a.add_argument("--ideas", action="store_true", help="ask Claude for hooks (API key)")
    a = sp.add_parser("autopilot", help="weekly autopilot: mix, brief, plan, materialize, build, issue, act, report")
    a.add_argument("action", choices=["mix", "skeleton", "brief", "pack-plan", "pack-write", "import", "status", "materialize", "build", "issue", "act", "comment", "approve-all", "plan-api", "write-api", "run-api", "report", "prepare", "sync"])
    a.add_argument("--week", default=None, help="YYYY-Www (default: next week for planning, this week for status/act)")
    a.add_argument("--item", default=None); a.add_argument("--do", default=None, help="approve|unapprove|drop|move|redo|restore|rebuild"); a.add_argument("--note", default="")
    a.add_argument("--set", default=None, help="mix JSON to save, e.g. '{\"reels\":5}'"); a.add_argument("--default", action="store_true", help="also save the mix as the default")
    a.add_argument("--by", default="owner"); a.add_argument("--limit", type=int, default=None); a.add_argument("--body-file", default=None); a.add_argument("--comment-file", default=None); a.add_argument("--file", default=None, help="zip/json from Claude (import)")
    a = sp.add_parser("prospect", help="find businesses with no/weak websites, check them, make review pages and draft pitches (never sends)")
    a.add_argument("step", choices=["run", "discover", "qualify", "video", "page", "draft", "refresh", "portfolio", "report", "insights"])
    a.add_argument("--force", action="store_true")
    a.add_argument("--city", nargs="*"); a.add_argument("--niche", nargs="*"); a.add_argument("--limit", type=int); a.add_argument("--id", type=int, nargs="*")
    a.add_argument("--videos", action="store_true", help="with run: also make videos for tier A")
    a = sp.add_parser("record", help="record the site scrolling (real 3D/animation motion) for the clip scene"); a.add_argument("project"); a.add_argument("--url"); a.add_argument("--seconds", type=float, default=14); a.add_argument("--click", nargs="*", default=None); a.add_argument("--wait", type=int); a.add_argument("--speed", type=float, default=1.0); a.add_argument("--only", choices=["desktop", "mobile"])
    a = sp.add_parser("pack", help="content packs: import a zip, list the calendar, send approved posts live"); a.add_argument("action", choices=["import", "list", "live", "schedule"]); a.add_argument("file", nargs="?")
    sp.add_parser("results-zip", help="make the results file for the next content pack")
    sp.add_parser("scrub", help="remove tokens that older versions saved in error messages")
    a = sp.add_parser("sync", help="get the latest from GitHub (and with --send, send your changes); merges result files safely"); a.add_argument("--send", action="store_true")
    a = sp.add_parser("studio", help="open OddLambda Studio in your browser"); a.add_argument("--port", type=int, default=int(__import__("os").environ.get("STUDIO_PORT", 8765))); a.add_argument("--no-browser", action="store_true")
    args = ap.parse_args(argv)

    if args.cmd == "new":
        pdir = PROJECTS / slugify(args.slug)
        if pdir.exists(): sys.exit(f"{pdir} exists")
        (pdir / "captures").mkdir(parents=True); (pdir / "assets").mkdir()
        if args.kind in ("client", "showcase") and not args.url: sys.exit("--url is required for client and showcase projects")
        pj = {"name": args.name, "slug": slugify(args.slug), "brand": args.brand, "url": args.url, "kind": args.kind,
              "facts": [], "style": {"palette": {}, "type": {"display": "archivo-cond", "text": "Archivo"}}}
        if args.kind == "client": pj["client"] = {"name": args.name, "instagram": "", "city": "", "about": ""}
        if args.kind == "showcase": pj["showcase"] = {"subject": args.name, "credit": "", "why": ""}
        if args.kind == "insight": pj.update({"news": True, "sources": [], "topic": args.name})
        save(pdir / "project.json", pj)
        print(pdir)
    elif args.cmd == "capture":
        from .capture import capture
        pdir = project_dir(args.project); pj = load(pdir / "project.json")
        cfg = pj.get("capture", {})
        if args.block: cfg["block"] = args.block.split(",")
        if args.click or args.wait or args.wheel:          # remember for next time (and for Studio's "Capture again")
            if args.click: cfg["click"] = [x.strip() for x in args.click.split(",") if x.strip()]
            if args.wait: cfg["wait"] = args.wait
            if args.wheel: cfg["wheel"] = True
            pj["capture"] = cfg; save(pdir / "project.json", pj)
        if args.show: cfg = dict(cfg, headed=True)
        print(capture(args.url or pj["url"], pdir, args.pages, args.limit, cfg, prefix=args.prefix))
    elif args.cmd == "brief":
        from . import ledger
        pdir = project_dir(args.project); pj = load(pdir / "project.json")
        c = pdir / "captures" / "content.json"
        print("# PROJECT\n" + json.dumps(pj, indent=2, ensure_ascii=False))
        if c.exists(): print("\n# SITE CONTENT\n" + json.dumps(load(c), indent=1, ensure_ascii=False)[:12000])
        b = pj.get("brand", "oddlambda")
        print("\n# RECENT POSTS (beat these)\n" + ledger.summary(b))
        print("\n# LEARNINGS (apply every line)\n" + (ledger.learnings(b) or "(none yet)"))
        print("\n# RUBRIC\n" + "\n".join(f"- {k}: {v}" for k, v in ledger.RUBRIC.items()))
    elif args.cmd == "check":
        from .qa import check_storyboard
        kind = args.kind or ("story" if "stor" in args.file else "reel")
        rep = check_storyboard(project_dir(args.project), args.file, kind)
        print(json.dumps(rep, indent=2, ensure_ascii=False))
    elif args.cmd == "produce":
        from .produce import all_outputs
        print(json.dumps(all_outputs(project_dir(args.project), args.workers, [x for x in args.only.split(",") if x] or None, [x for x in args.lang.split(",") if x] or None), indent=2))
    elif args.cmd == "qa-video":
        from .qa import check_video
        print(json.dumps(check_video(Path(args.file), args.kind), indent=2))
    elif args.cmd == "package":
        from .package import build
        from .qa import check_video
        pdir = project_dir(args.project)
        rep = {}
        r = pdir / "build" / "qa" / "reel" / "report.json"
        if r.exists(): rep = load(r)
        v = pdir / "build" / "reel.mp4"
        if v.exists():
            cv = check_video(v); rep.setdefault("errors", []).extend(cv["errors"]); rep.setdefault("warnings", []).extend(cv["warnings"]); rep["video"] = cv
        print(build(pdir, rep))
    elif args.cmd == "approve":
        from .publish import approve
        approve(Path(args.package), args.by); print("approved")
    elif args.cmd == "publish":
        from .publish import publish
        res = publish(Path(args.package), [x for x in args.only.split(",") if x] or None, args.dry_run, args.yes, args.now)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        bad = [k for k, v in res["results"].items() if v and v.get("error")]
        if not res["results"]: print("Nothing to post now (already posted, waiting for its scheduled time, or optional and not enabled).")
        if bad: sys.exit("Some posts failed: " + ", ".join(bad) + ". The error is shown on each post in the Studio.")
    elif args.cmd == "limits":
        from .publish import limits
        print(json.dumps(limits(), indent=2))
    elif args.cmd == "ledger":
        from . import ledger
        if args.action == "show":
            print(ledger.summary(args.brand, 20)); print("\n" + ledger.learnings(args.brand))
        else:
            pkg = Path(args.package); m = load(pkg / "manifest.json")
            pdir = project_dir(m["slug"]); sb = load(pdir / "reel.json") if (pdir / "reel.json").exists() else {}
            from .util import resolve_storyboard
            ledger.add(args.brand, {"project": m["project"], "package": pkg.name, "fingerprint": ledger.fingerprint(resolve_storyboard(pdir, sb)) if sb else {},
                                    "scores": json.loads(args.scores), "feedback": args.feedback, "published": {k: v.get("ok") for k, v in m.get("published", {}).items()}})
            print("ledger updated")
    elif args.cmd == "template":
        from .templates import build
        print("wrote:", build(project_dir(args.project), args.force))
    elif args.cmd == "audit":
        from .audit import run
        from .capture import capture
        from .templates import audit as tpl
        pdir = PROJECTS / slugify(args.slug); (pdir / "assets").mkdir(parents=True, exist_ok=True)
        save(pdir / "project.json", {"name": args.name, "slug": slugify(args.slug), "brand": "oddlambda", "url": args.url, "kind": "audit", "private": True, "facts": []})
        print(capture(args.url, pdir, ["/"], 1)); rep = run(args.url, pdir)
        print(f"score {rep['score']} · " + "; ".join(f"{f['severity']}: {f['title']}" for f in rep["findings"]))
        print("wrote:", tpl(pdir, True))
    elif args.cmd == "promo":
        from .templates import promo
        pdir = PROJECTS / slugify(args.slug); (pdir / "captures").mkdir(parents=True, exist_ok=True); (pdir / "assets").mkdir(exist_ok=True)
        save(pdir / "project.json", {"name": args.name, "slug": slugify(args.slug), "brand": "oddlambda", "kind": "promo", "url": "",
             "offer": {"name": args.name, "price": args.price, "original": args.original or None, "ends": args.ends, "terms": args.terms, "festival": args.festival,
                       "includes": args.include, "note": args.note, "keyword": args.keyword, "currency": "₹"}, "facts": [], "style": {}})
        print("wrote:", promo(pdir, True))
    elif args.cmd == "calendar":
        import datetime as dt
        cal = load(Path(__file__).resolve().parent.parent / "brands" / "oddlambda" / "calendar.json"); today = dt.date.today()
        for e in cal["events"]:
            d = dt.date.fromisoformat(e["date"]); left = (d - today).days
            if 0 <= left <= args.days:
                flag = "  ← start the campaign now" if left <= e.get("lead_days", 14) else ""
                print(f"{e['date']}  {e['name']:<28} in {left:>3} days{' (tentative)' if e.get('tentative') else ''}{flag}")
    elif args.cmd == "landing":
        from .landing import build as lb
        pkg = Path(args.package); m = load(pkg / "manifest.json"); print(lb(project_dir(m["slug"]), pkg))
    elif args.cmd == "host":
        from .host import host
        print(host(Path(args.package)).rstrip("/") + "/index.html")
    elif args.cmd == "voice":
        from .voice import preview
        print(json.dumps(preview(project_dir(args.project), args.file, args.lang), indent=2))
    elif args.cmd == "voices":
        from .voice import voices
        for v in voices(args.provider, args.lang): print(v)
    elif args.cmd == "breaking":
        from .grab import grab
        from .templates import breaking
        pdir = PROJECTS / slugify(args.slug)
        if not (pdir / "project.json").exists():
            (pdir / "captures").mkdir(parents=True, exist_ok=True); (pdir / "assets").mkdir(exist_ok=True)
            save(pdir / "project.json", {"name": args.headline or args.slug, "slug": slugify(args.slug), "brand": "oddlambda", "url": "", "kind": "insight", "format": "breaking",
                                         "news": True, "sources": [], "facts": [], "style": {"palette": {}, "type": {"display": "archivo-cond", "text": "Geist"}},
                                         "breaking": {"url": args.url, "take": args.take, "headline": args.headline, "voice": bool(args.voice)}})
        rec = grab(pdir, args.url); print("grabbed:", rec["file"], rec["credit"], rec["date"])
        print("wrote:", breaking(pdir, True))
    elif args.cmd == "trends":
        from .trends import ideas, refresh
        res = refresh()
        for it in res["items"][:15]: print(f"{it['rank']:5.1f}  {it['format']:<26} {it['title'][:80]}  [{it['source']}]")
        if res["errors"]: print("unavailable:", "; ".join(res["errors"]))
        if args.ideas:
            for it in ideas(res): print("-", it["title"][:60], "→", it.get("hook"), "|", it.get("takeaway"))
    elif args.cmd == "grab":
        from .grab import grab
        rec = grab(project_dir(args.project), args.url, args.name)
        print(json.dumps(rec, indent=2, ensure_ascii=False))
        print(f"Use it in a scene: {{\"type\": \"post\", \"image\": \"{rec['file']}\", \"source\": \"{rec['credit']}\", \"date\": \"{rec['date']}\"}}")
    elif args.cmd == "publish-due":
        from .publish import publish_due
        print(json.dumps(publish_due(), indent=2, ensure_ascii=False))
    elif args.cmd == "schedule":
        pkg = Path(args.package); m = load(pkg / "manifest.json")
        hit = [it for it in m["items"] if it["id"] == args.item]
        if not hit: sys.exit("No item " + args.item + " (items: " + ", ".join(i["id"] for i in m["items"]) + ")")
        hit[0]["schedule"] = args.when; hit[0]["enabled"] = True; save(pkg / "manifest.json", m); print("scheduled", args.item, args.when, "(India time unless the time has an offset)")
    elif args.cmd == "insights":
        from .meta_tools import insights, insights_all
        print(json.dumps(insights(Path(args.package)) if args.package else insights_all(), indent=2))
    elif args.cmd == "meta-test":
        from .meta_tools import test
        print(json.dumps(test(), indent=2, ensure_ascii=False))
    elif args.cmd == "meta-discover":
        from .meta_tools import discover
        print(json.dumps(discover(args.user_token, args.app_id, args.app_secret), indent=2, ensure_ascii=False))
    elif args.cmd == "bundle":
        from .bundle import bundle
        print(bundle(project_dir(args.project)))
    elif args.cmd == "import":
        from .bundle import import_
        print("wrote:", import_(project_dir(args.project), [(f, Path(f).read_bytes()) for f in args.files]))
    elif args.cmd == "ai":
        from .ai import generate
        print(json.dumps(generate(project_dir(args.project), brief=args.brief, rounds=args.rounds), indent=2, ensure_ascii=False))
    elif args.cmd == "autopilot":
        from . import autopilot as ap
        act = args.action
        wk = args.week or (ap.next_week() if act in ("mix", "skeleton", "brief", "pack-plan", "pack-write", "import", "plan-api", "write-api", "run-api", "prepare") else ap.this_week())
        if act == "report":
            from .performance import report, to_md
            wk = args.week or ap.week_id(ap.today() - __import__("datetime").timedelta(days=7))
            r = report(wk); print(to_md(r)); return
        if act == "mix":
            print(json.dumps(ap.set_mix(wk, json.loads(args.set), args.default) if args.set else ap.get_mix(wk), indent=2)); return
        res = {"skeleton": lambda: ap.skeleton(wk), "brief": lambda: (ap.brief(wk), {"brief": f"weeks/{wk}/brief.md", "plan": f"weeks/{wk}/plan.json"})[1], "status": lambda: ap.status(wk),
               "materialize": lambda: ap.materialize(wk), "build": lambda: ap.build(wk, limit=args.limit), "issue": lambda: {"issue": ap.issue(wk)},
               "act": lambda: ap.act(wk, args.item, args.do, args.note, args.by), "approve-all": lambda: ap.approve_all(wk, args.by),
               "comment": lambda: ap.apply_comment(wk, Path(args.body_file).read_text(encoding="utf-8") if args.body_file else "", Path(args.comment_file).read_text(encoding="utf-8"), args.by),
               "plan-api": lambda: ap.plan_with_api(wk), "write-api": lambda: ap.write_with_api(wk), "run-api": lambda: ap.run_api(wk),
               "prepare": lambda: ap.prepare(wk), "pack-plan": lambda: {"pack": str(ap.pack_plan(wk))}, "pack-write": lambda: {"pack": str(ap.pack_write(wk))},
               "import": lambda: ap.import_pack(wk, args.file, Path(args.file).read_bytes()), "sync": lambda: ap.sync()}[act]()
        if isinstance(res, dict) and "items" in res:
            for it in res["items"]: print(f"{it.get('n', '-'):>2} {it['day']} {it['time']} {it['format']:<8} {it['kind']:<9} {it['status']:<10} {it.get('title', '')[:60]}" + (f"  ! {it['error'][:100]}" if it.get("error") else ""))
            print("week", res["week"], "status", res.get("status"))
        else:
            print(json.dumps(res, indent=2, ensure_ascii=False, default=str))
    elif args.cmd == "record":
        from .record import record
        pdir = project_dir(args.project); pj = load(pdir / "project.json"); cfg = dict(pj.get("capture", {}))
        if args.click is not None: cfg["click"] = args.click
        if args.wait: cfg["wait"] = args.wait
        url = args.url or pj.get("url")
        if not url: sys.exit("No URL: pass --url or set it on the project.")
        print(json.dumps(record(url, pdir, args.seconds, cfg, [args.only] if args.only else None, args.speed), indent=2))
    elif args.cmd == "prospect":
        from . import prospect as P
        st = args.step
        if st == "run": P.run(videos=True if args.videos else None)
        elif st == "discover": print(P.discover(args.city, args.niche, args.limit), "new")
        elif st == "qualify": print(P.qualify(args.limit, args.id), "qualified")
        elif st == "video": print(P.video(args.limit, args.id), "videos")
        elif st == "page": print(P.pages(args.limit, args.id), "pages")
        elif st == "draft": print(P.draft(args.limit, args.id), "drafted")
        elif st == "refresh": print(P.refresh(args.limit, args.id), "refreshed")
        elif st == "portfolio": print(P.portfolio(force=args.force), "portfolio sites captured")
        elif st == "report": P.report()
        else: print(json.dumps(P.insights(), indent=2, ensure_ascii=False))
    elif args.cmd == "pack":
        from . import pack as CP
        try:
            if args.action == "import": print(json.dumps(CP.import_pack(Path(args.file or sys.exit("Which zip?"))), indent=2, ensure_ascii=False))
            elif args.action == "live": print(json.dumps(CP.go_live(), indent=2))
            elif args.action == "schedule":
                from .host import publish_schedule
                print(publish_schedule(), "posting times on the timer list")
            else:
                for r in CP.rows(): print(f"{r['at']:<17} {r['state']:<10} {r['title']}")
        except CP.PackError as ex: sys.exit(str(ex))
    elif args.cmd == "results-zip":
        from .results_pack import export
        print(export())
    elif args.cmd == "scrub":
        from .safe import scrub_manifests
        print(scrub_manifests(), "files cleaned")
    elif args.cmd == "sync":
        from . import gitsync
        try:
            gitsync.repair()
            print(gitsync.pull())
            if args.send: gitsync.commit("Studio: changes"); print(gitsync.push())
            bad = gitsync.check_json()
            print("All files OK." if not bad else "Broken files (conflict marks): " + ", ".join(bad))
        except Exception as ex: sys.exit(str(ex))
    elif args.cmd == "studio":
        from studio.server import serve
        serve(args.port, not args.no_browser)
    elif args.cmd == "music":
        import asyncio
        from .music import compose, plan_from
        from .render import info_of, prepare
        pdir = project_dir(args.project); sb, b = prepare(pdir, args.file)
        info = asyncio.run(info_of(pdir, sb, b)); m = sb.get("music", {})
        print(compose(plan_from(info, sb), m.get("preset", "drive"), m.get("seed", 7), m.get("key", "A"), m.get("mode"), sb.get("bpm"), pdir / "build" / "music-preview.wav"))


if __name__ == "__main__":
    main()
