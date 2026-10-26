"""OddLambda Studio: a local web app for the content engine.  Run:  python -m engine studio

Everything stays on this computer. Jobs (capture, render, …) run the same `python -m engine` commands you could type,
one queue per project, with live logs. While the Studio is open it also posts scheduled items when they are due.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from pathlib import Path

from fastapi import Body, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from engine import settings
from engine.util import BRANDS, PACKAGES, PROJECTS, ROOT, RUNTIME, load, project_kind, resolve_storyboard, save, slugify

STATIC = Path(__file__).resolve().parent / "static"
FILE_RE = re.compile(r"^(reel(-[a-z0-9-]+)?|covers|carousel|stories|content|project)\.json$")
app = FastAPI(title="OddLambda Studio")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
app.mount("/runtime", StaticFiles(directory=RUNTIME), name="runtime")
PROJECTS.mkdir(exist_ok=True); PACKAGES.mkdir(exist_ok=True)
app.mount("/files/projects", StaticFiles(directory=PROJECTS), name="projects")
app.mount("/files/packages", StaticFiles(directory=PACKAGES), name="packages")
app.mount("/files/brands", StaticFiles(directory=BRANDS), name="brands")

# ------------------------------------------------------------------ jobs
JOBS: dict[str, dict] = {}
LOCK = threading.Lock()
QUEUES: dict[str, threading.Lock] = {}
STUDIO_LOG: list[str] = []
PROCS: dict[str, subprocess.Popen] = {}


def _log(msg):
    STUDIO_LOG.append(f"{dt.datetime.now():%H:%M} {msg}"); del STUDIO_LOG[:-200]


def run_job(args: list[str], key: str, title: str) -> str:
    jid = uuid.uuid4().hex[:10]
    job = {"id": jid, "title": title, "args": args, "key": key, "status": "queued", "log": [], "started": None, "ended": None, "code": None}
    JOBS[jid] = job
    def work():
        q = QUEUES.setdefault(key, threading.Lock())
        with q:
            if job["status"] == "stopped": return
            job["status"] = "running"; job["started"] = time.time()
            env = os.environ.copy(); env["PYTHONUTF8"] = "1"; env["PYTHONIOENCODING"] = "utf-8"; env["PYTHONUNBUFFERED"] = "1"
            try:
                if job["status"] == "stopped": return
                p = subprocess.Popen([sys.executable, "-m", "engine", *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env)
                PROCS[jid] = p
                for line in p.stdout:
                    job["log"].append(line.rstrip()); del job["log"][:-600]
                job["code"] = p.wait(); PROCS.pop(jid, None)
                if job["status"] != "stopped": job["status"] = "done" if job["code"] == 0 else "failed"
            except Exception as ex:
                job["log"].append(str(ex)); job["status"] = "failed"
            job["ended"] = time.time()
            _log(f"{title}: {job['status']}")
    threading.Thread(target=work, daemon=True).start()
    return jid


@app.post("/api/jobs")
def start_job(body: dict = Body(...)):
    a = body.get("action"); slug = body.get("slug", ""); pkg = body.get("package", "")
    m = {
        "capture": (["capture", slug] + (["--prefix", body["prefix"]] if body.get("prefix") else []) + (["--url", body["url"]] if body.get("url") else [])
                    + (["--click", body["click"]] if body.get("click") else []) + (["--wait", str(int(body["wait"]))] if body.get("wait") else []), f"Capture {slug}"),
        "check": (["check", slug, body.get("file", "reel.json")], f"Check {slug}"),
        "produce": (["produce", slug] + (["--only", body["only"]] if body.get("only") else []) + (["--workers", str(body["workers"])] if body.get("workers") else []) + (["--lang", body["lang"]] if body.get("lang") else []), f"Render {slug}"),
        "package": (["package", slug], f"Package {slug}"),
        "template": (["template", slug, "--force"], f"Template {slug}"),
        "ai": (["ai", slug, "--brief", body.get("brief", ""), "--rounds", str(body.get("rounds", 2))], f"Claude plans {slug}"),
        "bundle": (["bundle", slug], f"Bundle {slug}"),
        "audit": (["audit", slug, "--name", body.get("name", slug), "--url", body.get("url", "")], f"Audit {slug}"),
        "landing": (["landing", str(PACKAGES / pkg)], f"Landing page {pkg}"),
        "host": (["host", str(PACKAGES / pkg)], f"Host {pkg}"),
        "publish": (["publish", str(PACKAGES / pkg), "--yes"] + (["--now"] if body.get("now") else []) + (["--only", body["only"]] if body.get("only") else []), f"Post {pkg}"),
        "dryrun": (["publish", str(PACKAGES / pkg), "--dry-run"], f"Dry run {pkg}"),
        "insights": (["insights"] + ([str(PACKAGES / pkg)] if pkg else []), "Refresh results"),
        "meta-test": (["meta-test"], "Test Meta connection"),
    }
    if a not in m: raise HTTPException(400, "Unknown action")
    args, title = m[a]
    return {"job": run_job(args, slug or pkg or a, title)}


@app.post("/api/jobs/{jid}/stop")
def stop_job(jid: str):
    j = JOBS.get(jid)
    if not j: raise HTTPException(404)
    if j["status"] in ("queued", "running"):
        j["status"] = "stopped"; j["log"].append("Stopped by you.")
        p = PROCS.get(jid)
        if p: p.kill()
    return {"ok": True}


@app.get("/api/jobs/{jid}")
def job(jid: str, since: int = 0):
    j = JOBS.get(jid)
    if not j: raise HTTPException(404)
    return {**{k: v for k, v in j.items() if k != "log"}, "log": j["log"][since:], "lines": len(j["log"])}


@app.get("/api/jobs")
def jobs():
    return sorted(({k: v for k, v in j.items() if k != "log"} | {"tail": j["log"][-1:] } for j in JOBS.values()), key=lambda j: -(j["started"] or time.time()))[:20]


# ------------------------------------------------------------------ state
def _project_summary(pdir: Path) -> dict:
    pj = load(pdir / "project.json")
    files = sorted(f.name for f in pdir.glob("*.json") if FILE_RE.match(f.name) and f.name != "project.json")
    outs = load(pdir / "build" / "outputs.json") if (pdir / "build" / "outputs.json").exists() else {}
    qa = load(pdir / "build" / "qa" / "reel" / "report.json") if (pdir / "build" / "qa" / "reel" / "report.json").exists() else None
    caps = len(list((pdir / "captures").glob("*.jpg"))) if (pdir / "captures").exists() else 0
    stage = "rendered" if outs.get("reel") else "planned" if "reel.json" in files else "captured" if caps else "new"
    thumb = next((f.relative_to(pdir).as_posix() for f in [pdir / "captures" / "d-home-0.jpg", *sorted((pdir / "build" / "covers").glob("*4x5*.jpg")),
                  *sorted((pdir / "build" / "covers").glob("*.jpg")), *sorted((pdir / "assets").glob("*.jpg")), *sorted((pdir / "assets").glob("*.png"))] if f.exists()), None)
    return {"slug": pdir.name, "name": pj.get("name"), "thumb": thumb, "kind": project_kind(pj), "url": pj.get("url"), "files": files, "captures": caps,
            "stage": stage, "qa": {"errors": len(qa["errors"]), "warnings": len(qa["warnings"])} if qa else None,
            "updated": max((f.stat().st_mtime for f in pdir.rglob("*") if f.is_file()), default=0), "private": pj.get("private", False)}


def _package_summary(pkg: Path) -> dict:
    m = load(pkg / "manifest.json"); pub = m.get("published", {})
    items = [{"id": i["id"], "platform": i["platform"], "kind": i["kind"], "schedule": i.get("schedule"), "optional": i.get("optional", False), "enabled": i.get("enabled", False),
              "posted": bool(pub.get(i["id"], {}).get("ok")), "error": pub.get(i["id"], {}).get("error")} for i in m.get("items", [])]
    status = "private" if m.get("private") else "posted" if items and all(i["posted"] or (i["optional"] and not i["enabled"]) for i in items) else "approved" if m.get("approved") else "review"
    return {"name": pkg.name, "project": m.get("project"), "slug": m.get("slug"), "status": status, "items": items, "created": m.get("created"), "results": m.get("results", {}), "hosted": m.get("hosted")}


@app.get("/api/state")
def state():
    projects = sorted((_project_summary(p.parent) for p in PROJECTS.glob("*/project.json") if not p.parent.name.startswith("_")), key=lambda x: -x["updated"])
    packages = sorted((_package_summary(p.parent) for p in PACKAGES.glob("*/manifest.json")), key=lambda x: x["name"], reverse=True)
    return {"projects": projects, "packages": packages, "calendar": calendar(90), "settings": settings.public(), "log": STUDIO_LOG[-20:],
            "ready": {"meta": bool(os.environ.get("META_PAGE_TOKEN")), "vercel": bool(os.environ.get("VERCEL_TOKEN")), "claude": bool(os.environ.get("ANTHROPIC_API_KEY"))}}


@app.get("/api/calendar")
def calendar(days: int = 365):
    cal = load(BRANDS / "oddlambda" / "calendar.json"); today = dt.date.today(); out = []
    for e in cal["events"]:
        d = dt.date.fromisoformat(e["date"]); left = (d - today).days
        if 0 <= left <= days: out.append({**e, "days_left": left, "prepare_now": left <= e.get("lead_days", 14)})
    return out


# ------------------------------------------------------------------ projects
def _pdir(slug: str) -> Path:
    p = PROJECTS / slugify(slug)
    if not (p / "project.json").exists(): raise HTTPException(404, "Project not found")
    return p


@app.post("/api/projects")
def create(body: dict = Body(...)):
    kind = body.get("kind", "client"); name = body.get("name", "").strip()
    if not name: raise HTTPException(400, "Name is required")
    slug = slugify(body.get("slug") or name)
    pdir = PROJECTS / slug
    if pdir.exists(): raise HTTPException(409, f"A project called {slug} already exists")
    url = body.get("url", "").strip()
    if kind in ("client", "showcase", "audit") and not url: raise HTTPException(400, "Website URL is required")
    if kind == "testimonial" and not (body.get("testimonial") or {}).get("consent"): raise HTTPException(400, "Testimonials need the client's permission")
    if kind == "promo" and not all((body.get("offer") or {}).get(k) for k in ("price", "ends", "terms")): raise HTTPException(400, "Offer price, end date and terms are required")
    (pdir / "captures").mkdir(parents=True); (pdir / "assets").mkdir()
    pj = {"name": name, "slug": slug, "brand": "oddlambda", "url": url, "kind": kind, "facts": [x for x in body.get("facts", []) if x],
          "style": {"palette": {}, "type": {"display": body.get("display", "archivo-cond"), "text": "Geist"}}}
    if kind == "client": pj["client"] = {"name": name, "instagram": body.get("instagram", ""), "city": body.get("city", ""), "about": body.get("about", "")}; pj["kit"] = bool(body.get("kit"))
    if kind == "showcase": pj["showcase"] = {"subject": name, "credit": body.get("credit", ""), "why": body.get("about", "")}
    if kind == "insight": pj.update({"news": bool(body.get("news", True)), "sources": [], "topic": body.get("about", name)})
    if kind == "promo":
        pj["offer"] = {k: v for k, v in (body.get("offer") or {}).items() if v not in ("", None, [])}
        pj["offer"].setdefault("name", name); pj["offer"].setdefault("currency", "₹"); pj["style"] = {}   # the festival theme sets the look
    if kind == "testimonial":
        pj["testimonial"] = body.get("testimonial", {})
    if kind == "audit": pj["private"] = True
    save(pdir / "project.json", pj)
    job = None
    if kind == "audit": job = run_job(["audit", slug, "--name", name, "--url", url], slug, f"Audit {name}")
    elif kind == "promo": job = run_job(["template", slug, "--force"], slug, f"Build {name}")
    elif url: job = run_job(["capture", slug], slug, f"Capture {name}")
    return {"slug": slug, "job": job}


@app.get("/api/projects/{slug}")
def project(slug: str):
    pdir = _pdir(slug)
    files = {f.name: load(f) for f in pdir.glob("*.json") if FILE_RE.match(f.name)}
    caps = sorted(f.name for f in (pdir / "captures").glob("*.jpg")) if (pdir / "captures").exists() else []
    assets = sorted(f.name for f in (pdir / "assets").glob("*") if f.is_file()) if (pdir / "assets").exists() else []
    qa = {}
    for r in (pdir / "build" / "qa").glob("*/report.json") if (pdir / "build" / "qa").exists() else []:
        qa[r.parent.name] = load(r)
    outs = load(pdir / "build" / "outputs.json") if (pdir / "build" / "outputs.json").exists() else {}
    rel = lambda p: "/files/projects/" + Path(p).resolve().relative_to(PROJECTS.resolve()).as_posix() if p and Path(p).exists() else None
    media = {"reel": rel((outs.get("reel") or {}).get("video")), "cuts": [rel(c["video"]) for c in outs.get("cuts", []) or []],
             "covers": [rel(c["file"]) for c in outs.get("covers", []) or []], "carousel": [rel(c["file"]) for c in outs.get("carousel", []) or []],
             "stories": [rel(s["file"]) for s in outs.get("stories", []) or []], "extras": [rel(x["video"]) for x in (outs.get("lang") or []) + (outs.get("ads") or [])]}
    pkgs = [p.name for p in PACKAGES.glob(f"*-{pdir.name}") if (p / "manifest.json").exists()]
    audit = load(pdir / "captures" / "audit.json") if (pdir / "captures" / "audit.json").exists() else None
    return {"summary": _project_summary(pdir), "files": files, "captures": caps, "assets": assets, "qa": qa, "media": media, "packages": sorted(pkgs), "audit": audit,
            "bundle": (pdir / "build" / f"claude-bundle-{pdir.name}.zip").exists()}


@app.put("/api/projects/{slug}/file/{name}")
def save_file(slug: str, name: str, body: dict = Body(...)):
    pdir = _pdir(slug)
    if not FILE_RE.match(name): raise HTTPException(400, "Not an editable file")
    save(pdir / name, body); return {"ok": True}


@app.delete("/api/projects/{slug}/file/{name}")
def delete_file(slug: str, name: str):
    pdir = _pdir(slug)
    if not FILE_RE.match(name) or name == "project.json": raise HTTPException(400)
    (pdir / name).unlink(missing_ok=True); return {"ok": True}


@app.get("/api/projects/{slug}/resolved/{name}")
def resolved(slug: str, name: str, lang: str = "", size: str = "", item: int = 0):
    """Storyboard with brand + project style merged, for the live preview in the browser.
    covers.json: one cover (item); carousel.json: every slide, 3 s each; stories.json: one story (item)."""
    from engine.render import localize
    pdir = _pdir(slug)
    if not FILE_RE.match(name) or name in ("content.json", "project.json"): raise HTTPException(400, "Not a storyboard")
    sb = load(pdir / name)
    if name == "covers.json":
        items = sb.get("items") or []; it = items[min(item, len(items) - 1)] if items else {"scene": {"type": "cover"}}
        sb = dict(sb.get("base", {}), scenes=[dict(it["scene"], **{"in": "none", "dur": 3})])
        if it.get("size"): sb["size"] = it["size"]
        sb.setdefault("hud", False)
    elif name == "carousel.json":
        base = sb.get("base", {}); slides = sb.get("slides") or [it["scene"] for it in sb.get("items", [])]
        sb = dict(base, scenes=[dict(s, **{"in": "cut" if i else "none", "dur": 3}) for i, s in enumerate(slides)])
    elif name == "stories.json":
        base = sb.get("base", {}); items = sb.get("items") or [{}]; it = items[min(item, len(items) - 1)]
        sb = dict(base, **{k: v for k, v in it.items() if k not in ("name", "still")}); sb.setdefault("hud", False); sb.setdefault("size", [1080, 1920])
    sb = localize(sb, lang or None)
    if size: sb["size"] = [int(x) for x in size.split("x")]
    pj = load(pdir / "project.json")
    return {"sb": resolve_storyboard(pdir, sb), "base": f"/files/projects/{pdir.name}/", "brandBase": f"/files/brands/{pj.get('brand', 'oddlambda')}/"}


@app.post("/api/projects/{slug}/upload")
async def upload(slug: str, file: UploadFile = File(...), dest: str = "assets", rename: str = ""):
    pdir = _pdir(slug)
    if dest not in ("assets", "captures"): raise HTTPException(400)
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", rename or file.filename or "upload")
    out = pdir / dest / name; out.parent.mkdir(exist_ok=True)
    out.write_bytes(await file.read()); return {"path": f"{dest}/{name}"}


@app.post("/api/projects/{slug}/import")
async def import_files(slug: str, files: list[UploadFile] = File(...)):
    from engine.bundle import import_
    pdir = _pdir(slug)
    try: written = import_(pdir, [(f.filename, await f.read()) for f in files])
    except Exception as ex: raise HTTPException(400, str(ex))
    return {"written": written}


@app.get("/api/projects/{slug}/bundle-file")
def bundle_file(slug: str):
    p = _pdir(slug) / "build" / f"claude-bundle-{slug}.zip"
    if not p.exists(): raise HTTPException(404, "Create the bundle first")
    return FileResponse(p, filename=p.name)


@app.delete("/api/projects/{slug}")
def delete_project(slug: str):
    import shutil
    pdir = _pdir(slug); trash = ROOT / "trash"; trash.mkdir(exist_ok=True)
    shutil.move(str(pdir), str(trash / f"{pdir.name}-{int(time.time())}")); return {"ok": True}


# ------------------------------------------------------------------ packages
def _pkg(name: str) -> Path:
    p = PACKAGES / name
    if not (p / "manifest.json").exists(): raise HTTPException(404, "Package not found")
    return p


@app.get("/api/packages/{name}")
def package(name: str):
    p = _pkg(name); m = load(p / "manifest.json")
    return {"manifest": m, "summary": _package_summary(p), "base": f"/files/packages/{name}/", "landing": (p / "landing" / "index.html").exists()}


@app.post("/api/packages/{name}/approve")
def approve(name: str, body: dict = Body(default={})):
    from engine.publish import approve as ap
    ap(_pkg(name), body.get("by", "owner")); return {"ok": True}


@app.post("/api/packages/{name}/unapprove")
def unapprove(name: str):
    p = _pkg(name); m = load(p / "manifest.json"); m["approved"] = False; save(p / "manifest.json", m); return {"ok": True}


@app.put("/api/packages/{name}/item/{item}")
def edit_item(name: str, item: str, body: dict = Body(...)):
    p = _pkg(name); m = load(p / "manifest.json")
    it = next((i for i in m["items"] if i["id"] == item), None)
    if not it: raise HTTPException(404)
    changed_text = False
    for k in ("caption", "description", "message"):
        if k in body and body[k] != it.get(k): it[k] = body[k]; changed_text = True
    if "schedule" in body: it["schedule"] = body["schedule"] or None
    if "enabled" in body: it["enabled"] = bool(body["enabled"])
    if changed_text and m.get("approved"): m["approved"] = False      # edited text needs a fresh approval
    save(p / "manifest.json", m); return {"ok": True, "approved": m.get("approved")}


# ------------------------------------------------------------------ settings & Meta
@app.get("/api/settings")
def get_settings():
    return settings.public()


@app.put("/api/settings")
def put_settings(body: dict = Body(...)):
    clean = {k: v for k, v in body.items() if k in settings.KEYS and not str(v).startswith("••••")}
    settings.write(clean); return settings.public()


@app.post("/api/meta/discover")
def meta_discover(body: dict = Body(...)):
    from engine.meta_tools import discover
    try: return discover(body.get("user_token", ""), body.get("app_id", ""), body.get("app_secret", ""))
    except Exception as ex: raise HTTPException(400, str(ex))


@app.post("/api/meta/test")
def meta_test():
    from engine.meta_tools import test
    return test()


# ------------------------------------------------------------------ app shell + scheduler
@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC / "index.html").read_text(encoding="utf-8")


def scheduler():
    """Post due items every minute and refresh results every 6 hours while the Studio is open."""
    from engine.meta_tools import insights_all
    from engine.publish import publish_due
    last_ins = 0
    while True:
        time.sleep(60)
        busy = any(j["status"] in ("queued", "running") and j["args"][:1] == ["publish"] for j in JOBS.values())
        if not busy and os.environ.get("AUTO_POST", "1") == "1" and os.environ.get("META_PAGE_TOKEN"):
            try:
                res = publish_due()
                for pkg, r in res.items(): _log(f"Scheduled post {pkg}: " + ", ".join(f"{k} {'ok' if (v or {}).get('ok') else 'failed'}" for k, v in r.get("results", {}).items()))
            except BaseException as ex: _log(f"Scheduler: {ex}")
        if os.environ.get("META_PAGE_TOKEN") and time.time() - last_ins > 6 * 3600:
            try: insights_all(); last_ins = time.time()
            except BaseException as ex: _log(f"Results refresh: {ex}"); last_ins = time.time()


def serve(port: int = 8765, open_browser: bool = True):
    import uvicorn
    threading.Thread(target=scheduler, daemon=True).start()
    url = f"http://127.0.0.1:{port}"
    print(f"OddLambda Studio is running at {url}  (keep this window open; Ctrl+C to stop)")
    if open_browser: threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
