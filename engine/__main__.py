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

from .util import PROJECTS, load, project_dir, save, slugify


def main(argv=None):
    # Windows consoles default to cp1252; print UTF-8 so ×, “ ” and ₹ never crash the CLI
    for st in (sys.stdout, sys.stderr):
        try: st.reconfigure(encoding="utf-8", errors="replace")
        except Exception: pass
    ap = argparse.ArgumentParser(prog="engine", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("new"); a.add_argument("slug"); a.add_argument("--name", required=True); a.add_argument("--url", default=""); a.add_argument("--brand", default="oddlambda"); a.add_argument("--kind", choices=["client", "showcase", "insight"], default="client")
    a = sp.add_parser("capture"); a.add_argument("project"); a.add_argument("--url"); a.add_argument("--pages", nargs="*"); a.add_argument("--limit", type=int, default=8); a.add_argument("--block", default="")
    a = sp.add_parser("brief"); a.add_argument("project")
    a = sp.add_parser("check"); a.add_argument("project"); a.add_argument("file", nargs="?", default="reel.json"); a.add_argument("--kind", default=None)
    a = sp.add_parser("produce"); a.add_argument("project"); a.add_argument("--only", default=""); a.add_argument("--workers", type=int)
    a = sp.add_parser("qa-video"); a.add_argument("file"); a.add_argument("--kind", default="reel")
    a = sp.add_parser("package"); a.add_argument("project")
    a = sp.add_parser("approve"); a.add_argument("package"); a.add_argument("--by", default="owner")
    a = sp.add_parser("publish"); a.add_argument("package"); a.add_argument("--only", default=""); a.add_argument("--dry-run", action="store_true"); a.add_argument("--yes", action="store_true")
    sp.add_parser("limits")
    a = sp.add_parser("ledger"); a.add_argument("action", choices=["show", "add"]); a.add_argument("package", nargs="?"); a.add_argument("--brand", default="oddlambda"); a.add_argument("--scores", default="{}"); a.add_argument("--feedback", default="")
    a = sp.add_parser("music"); a.add_argument("project"); a.add_argument("file", nargs="?", default="reel.json")
    args = ap.parse_args(argv)

    if args.cmd == "new":
        pdir = PROJECTS / slugify(args.slug)
        if pdir.exists(): sys.exit(f"{pdir} exists")
        (pdir / "captures").mkdir(parents=True); (pdir / "assets").mkdir()
        if args.kind != "insight" and not args.url: sys.exit("--url is required for client and showcase projects")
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
        print(capture(args.url or pj["url"], pdir, args.pages, args.limit, cfg))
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
        print(json.dumps(all_outputs(project_dir(args.project), args.workers, [x for x in args.only.split(",") if x] or None), indent=2))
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
        print(json.dumps(publish(Path(args.package), [x for x in args.only.split(",") if x] or None, args.dry_run, args.yes), indent=2, ensure_ascii=False))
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
    elif args.cmd == "music":
        import asyncio
        from .music import compose, plan_from
        from .render import info_of, prepare
        pdir = project_dir(args.project); sb, b = prepare(pdir, args.file)
        info = asyncio.run(info_of(pdir, sb, b)); m = sb.get("music", {})
        print(compose(plan_from(info, sb), m.get("preset", "drive"), m.get("seed", 7), m.get("key", "A"), m.get("mode"), sb.get("bpm"), pdir / "build" / "music-preview.wav"))


if __name__ == "__main__":
    main()
