"""Content packs: finished posts made in a Claude chat, delivered as a zip, managed and posted from here.

  pack zip                                     after import
  pack.json      calendar + captions           packs/<id>/pack.json, research.md, learning.md   (kept in git)
  research.md    sources and reasons     ──▶   packages/<date>-<slug>/manifest.json + media      (media go to Cloudflare R2)
  learning.md    what past results showed
  media/…        videos, images, covers

A big pack can come as several zips (part 1 of 3 …) with the same id: import them in any order.
Your own changes (caption, time, cover) are never overwritten by importing the pack again. See docs/PACK_FORMAT.md.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from .util import FFMPEG, PACKAGES, ROOT, load, now_ist, probe, save, slugify, stamp

PACKS = ROOT / "packs"
FORMAT = "oddlambda-pack/1"
KINDS = ("reel", "carousel", "image", "story")
VIDEO, IMAGE = {".mp4", ".mov"}, {".jpg", ".jpeg", ".png", ".webp"}
MAX_FILE = 1_000_000_000          # 1 GB: Instagram's own ceiling for a reel
MAX_TOTAL = 6_000_000_000
TEXT = ("caption", "description", "message", "text")
INFO = ("why", "goal", "pillar", "language", "experiment", "sources", "checks", "warnings", "first_comment", "hook", "kind", "title", "concept")


class PackError(ValueError):
    pass


def _safe(name: str) -> str:
    """A media path inside the zip. Refuses anything that could write outside the package folder."""
    n = str(name or "").replace("\\", "/")
    p = PurePosixPath(n)
    if not n or p.is_absolute() or ".." in p.parts or ":" in n or n.startswith("~"): raise PackError(f"Unsafe file name in the pack: {name}")
    return p.as_posix()


def _files(post: dict) -> list[str]:
    out = [post.get("video"), post.get("cover"), *(post.get("images") or []), *[s if isinstance(s, str) else s.get("file") for s in post.get("stories") or []]]
    return [_safe(f) for f in out if f]


def validate(data: dict) -> list[dict]:
    """Check the calendar. Raises PackError with one readable message that lists every problem."""
    if data.get("format") != FORMAT: raise PackError("This zip isn't an OddLambda content pack (pack.json is missing or has another format).")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,60}", str(data.get("id", ""))): raise PackError("The pack has no valid id.")
    posts = data.get("posts")
    if not isinstance(posts, list) or not posts: raise PackError("The pack has no posts.")
    bad, seen = [], set()
    for n, p in enumerate(posts, 1):
        t = p.get("title") or p.get("id") or f"post {n}"
        pid = str(p.get("id", ""))
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,60}", pid): bad.append(f"{t}: missing or invalid id"); continue
        if pid in seen: bad.append(f"{t}: the id is used twice")
        seen.add(pid)
        if p.get("kind") not in KINDS: bad.append(f"{t}: unknown type {p.get('kind')}")
        try: dt.datetime.strptime(f"{p.get('date')} {p.get('time')}", "%Y-%m-%d %H:%M")
        except ValueError: bad.append(f"{t}: date or time is missing (needs 2026-12-25 and 21:00)")
        if p.get("kind") == "reel" and not p.get("video"): bad.append(f"{t}: no video")
        if p.get("kind") == "carousel" and not 2 <= len(p.get("images") or []) <= 10: bad.append(f"{t}: a carousel needs 2 to 10 images")
        if p.get("kind") == "image" and len(p.get("images") or []) != 1: bad.append(f"{t}: an image post needs exactly 1 image")
        if p.get("kind") == "story" and not p.get("stories"): bad.append(f"{t}: no story files")
        try: _files(p)
        except PackError as ex: bad.append(str(ex))
    if bad: raise PackError("The pack needs fixing: " + " · ".join(bad))
    return posts


def _jpeg(src: Path, dst: Path) -> None:
    """Instagram accepts only JPEG. Converts PNG/WebP and leaves good JPEGs untouched."""
    from PIL import Image
    with Image.open(src) as im:
        if im.format == "JPEG" and im.mode == "RGB" and src.stat().st_size < 8_000_000:
            shutil.copyfile(src, dst); return
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA"); bg = Image.new("RGB", im.size, (255, 255, 255)); bg.paste(im, mask=im.split()[-1]); im = bg
        im.convert("RGB").save(dst, "JPEG", quality=93, subsampling=0)


def _media_notes(kind: str, folder: Path, files: dict, caption: str, tags: list[str]) -> list[str]:
    """Things worth a look before posting (never blocks the import)."""
    out = []
    n = len(set(re.findall(r"#\w+", caption, re.U)))
    if n > 5: out.append(f"{n} hashtags: Instagram allows 5")
    if len(caption) > 2200: out.append(f"The Instagram caption has {len(caption)} characters (limit 2,200)")
    if not caption.strip() and kind != "story": out.append("No caption yet")
    vid = files.get("reel") or next((s["file"] for s in files.get("stories", []) if s["type"] == "video"), None)
    if vid:
        try:
            info = probe(folder / vid); v = next(s for s in info["streams"] if s["codec_type"] == "video"); d = float(info["format"]["duration"])
            if abs(v["width"] / v["height"] - 9 / 16) > .02: out.append(f"The video is {v['width']}x{v['height']}, not vertical 9:16")
            if v["codec_name"] not in ("h264", "hevc"): out.append(f"Video format {v['codec_name']}: Instagram wants H.264")
            if kind == "story" and d > 60: out.append(f"The story is {d:.0f} s (limit 60 s)")
            if kind == "reel" and d < 3: out.append("The reel is shorter than 3 s")
            if not any(s["codec_type"] == "audio" for s in info["streams"]): out.append("The video has no sound")
        except Exception as ex: out.append(f"Couldn't check the video ({str(ex)[:80]})")
    if kind in ("image", "carousel"):
        from PIL import Image
        for f in files.get("carousel", []):
            with Image.open(folder / f["file"]) as im: r = im.width / im.height
            if not .74 <= r <= 1.92: out.append(f"{Path(f['file']).name}: Instagram may crop this shape ({im.width}x{im.height})")
    if kind == "reel" and not files.get("covers"): out.append("No cover image: Instagram will pick a frame")
    return out


def _items(post: dict, files: dict, when: str) -> list[dict]:
    cap = post.get("captions") or {}; base = (post.get("caption") or "").strip()
    tags = " ".join(post.get("hashtags") or [])
    ig = base + (f"\n\n{tags}" if tags and "#" not in base else "")
    fb, li = (cap.get("facebook") or ig).strip(), (cap.get("linkedin") or "").strip()
    want = post.get("platforms") or ["instagram", "facebook"]
    out, title = [], post.get("title") or post["id"]
    cover = files["covers"][0]["file"] if files.get("covers") else None
    imgs = [c["file"] for c in files.get("carousel", [])]
    k = post["kind"]
    if k == "reel":
        if "instagram" in want: out.append({"id": "ig-reel", "platform": "instagram", "kind": "reel", "video": files["reel"], "cover": cover, "caption": ig, "share_to_feed": True, "collaborators": post.get("collaborators", [])})
        if "facebook" in want: out.append({"id": "fb-reel", "platform": "facebook", "kind": "reel", "video": files["reel"], "description": fb})
        if "linkedin" in want: out.append({"id": "li-video", "platform": "linkedin", "kind": "video", "video": files["reel"], "title": title, "text": li or fb, "optional": True, "enabled": True})
    elif k in ("carousel", "image"):
        if "instagram" in want: out.append({"id": "ig-carousel", "platform": "instagram", "kind": "carousel", "images": imgs, "alt_texts": [c["alt"] for c in files["carousel"]], "caption": ig} if k == "carousel"
                                           else {"id": "ig-image", "platform": "instagram", "kind": "image", "image": imgs[0], "alt": files["carousel"][0]["alt"], "caption": ig})
        if "facebook" in want: out.append({"id": "fb-photos", "platform": "facebook", "kind": "photos", "images": imgs, "message": fb} if k == "carousel" else {"id": "fb-photo", "platform": "facebook", "kind": "photo", "image": imgs[0], "message": fb})
        if "linkedin" in want: out.append({"id": "li-document", "platform": "linkedin", "kind": "document", "document": files["carousel_pdf"], "title": title[:120], "text": li or fb, "optional": True, "enabled": True})
    if files.get("stories"):
        media = [{"file": s["file"], "type": s["type"]} for s in files["stories"]]
        if "instagram" in want: out.append({"id": "ig-stories", "platform": "instagram", "kind": "stories", "media": media})
        if "facebook" in want: out.append({"id": "fb-stories", "platform": "facebook", "kind": "stories", "media": media})
    for it in out: it["schedule"] = when
    return out


def _build(data: dict, post: dict, get) -> tuple[str, str]:
    """Create or refresh one package. Returns (package name, what happened)."""
    name = f"{post['date']}-{post['id']}"
    prev_dir = next((mf.parent for mf in PACKAGES.glob("*/manifest.json") if _is(mf, data["id"], post["id"])), None)
    prev = load(prev_dir / "manifest.json") if prev_dir else None
    if prev and any(v.get("ok") for v in (prev.get("published") or {}).values()): return prev_dir.name, "already posted, left alone"
    pkg = prev_dir or PACKAGES / name
    if not prev and pkg.exists(): raise PackError(f"A package called {name} already exists and isn't part of this pack.")
    tmp = Path(tempfile.mkdtemp(prefix="pack-", dir=PACKAGES.parent)); files: dict = {}
    try:
        def put(src: str, dst: str) -> str:
            raw = tmp / ("_" + Path(dst).name); get(src, raw); out = tmp / dst; out.parent.mkdir(parents=True, exist_ok=True)
            if out.suffix == ".jpg": _jpeg(raw, out); raw.unlink()
            else: raw.replace(out)
            return dst
        ext = lambda f: Path(f).suffix.lower()
        for f in _files(post):
            if ext(f) not in VIDEO | IMAGE: raise PackError(f"{post['id']}: {f} isn't a video or image")
        if post.get("video"): files["reel"] = put(post["video"], "reel.mp4")
        if post.get("cover"): files["covers"] = [{"file": put(post["cover"], "covers/cover-9x16.jpg"), "alt": ""}]
        alts = post.get("alt") or []
        if post.get("images"): files["carousel"] = [{"file": put(f, f"carousel/slide-{i:02d}.jpg"), "alt": alts[i - 1] if i <= len(alts) else ""} for i, f in enumerate(post["images"], 1)]
        for i, s in enumerate(post.get("stories") or [], 1):
            f = s if isinstance(s, str) else s["file"]; v = ext(f) in VIDEO
            files.setdefault("stories", []).append({"file": put(f, f"stories/story-{i:02d}" + (".mp4" if v else ".jpg")), "type": "video" if v else "image"})
        if files.get("carousel") and "linkedin" in (post.get("platforms") or []):
            from .linkedin import carousel_pdf
            carousel_pdf([tmp / c["file"] for c in files["carousel"]], tmp / "carousel.pdf"); files["carousel_pdf"] = "carousel.pdf"
        if files.get("reel") and not files.get("covers"):          # a picture for the calendar (not sent to Instagram)
            import subprocess
            (tmp / "preview").mkdir(exist_ok=True)
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", "1", "-i", str(tmp / "reel.mp4"), "-frames:v", "1", "-vf", "scale=540:-2", str(tmp / "preview" / "frame.jpg")], check=False)
            if (tmp / "preview" / "frame.jpg").exists(): files["frame"] = "preview/frame.jpg"
        when = f"{post['date']}T{post['time']}"; items = _items(post, files, when)
        if not items: raise PackError(f"{post['id']}: no platform chosen")
        ig = next((i.get("caption", "") for i in items if i["platform"] == "instagram"), post.get("caption", ""))
        info = {k: post[k] for k in INFO if k in post}
        m = {"project": post.get("title") or post["id"], "slug": post["id"], "created": stamp(), "pack": data["id"], "post": post["id"], "info": info,
             "notes": _media_notes(post["kind"], tmp, files, ig, post.get("hashtags") or []) + list(post.get("warnings") or []),
             "ai_label": post.get("ai_label", post["kind"] == "reel"), "approved": False, "approved_by": None, "items": items, "files": files, "qa": {}, "published": {}, "first_comment": post.get("first_comment", ""),
             "original": {i["id"]: {**{k: i[k] for k in TEXT if k in i}, "schedule": when} for i in items}}
        did = "added"
        if prev:          # keep what the owner changed; approval has to be given again because the media may be new
            did = "updated"; ed = prev.get("edited") or {}
            for it in m["items"]:
                for k, v in (ed.get(it["id"]) or {}).items(): it[k] = v
            m["edited"] = ed
            for k in ("dropped", "owner_note"):
                if prev.get(k): m[k] = prev[k]
            if prev.get("own_cover") and (prev_dir / prev["own_cover"]).exists():
                (tmp / "covers").mkdir(exist_ok=True); shutil.copyfile(prev_dir / prev["own_cover"], tmp / prev["own_cover"])
                m["own_cover"] = prev["own_cover"]; m["files"]["covers"] = [{"file": prev["own_cover"], "alt": ""}]
                for it in m["items"]:
                    if it["id"] == "ig-reel": it["cover"] = prev["own_cover"]
        save(tmp / "manifest.json", m)
        if pkg.exists(): shutil.rmtree(pkg)
        tmp.replace(pkg); return pkg.name, did
    finally:
        if tmp.exists(): shutil.rmtree(tmp, ignore_errors=True)


def _is(mf: Path, pack: str, post: str) -> bool:
    try: m = load(mf)
    except Exception: return False
    return m.get("pack") == pack and m.get("post") == post


def import_pack(path: Path, log=print) -> dict:
    """Import one zip. Everything is checked before anything is written."""
    try: z = zipfile.ZipFile(path)
    except zipfile.BadZipFile: raise PackError("This file isn't a zip, or the download is incomplete.") from None
    with z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        pj = [i for i in infos if PurePosixPath(i.filename).name == "pack.json"]
        if len(pj) != 1: raise PackError("This zip isn't an OddLambda content pack (no pack.json inside).")
        root = pj[0].filename[: -len("pack.json")]
        if pj[0].file_size > 5_000_000: raise PackError("pack.json is too large.")
        try: data = json.loads(z.read(pj[0]).decode("utf-8-sig"))
        except ValueError as ex: raise PackError(f"pack.json can't be read: {ex}") from None
        posts = validate(data)
        by = {i.filename[len(root):]: i for i in infos if i.filename.startswith(root)}
        if sum(i.file_size for i in infos) > MAX_TOTAL: raise PackError("The pack is larger than 6 GB.")
        for i in infos:
            if i.file_size > MAX_FILE: raise PackError(f"{i.filename} is larger than 1 GB.")
        here, later, missing = [], [], []
        for p in posts:
            need = _files(p); gone = [f for f in need if f not in by]
            if not gone: here.append(p)
            elif len(gone) == len(need) and int(data.get("parts", 1)) > 1: later.append(p)          # this post is in another part
            else: missing.append(f"{p.get('title') or p['id']}: {', '.join(gone)}")
        if missing: raise PackError("Files are missing from the pack: " + " · ".join(missing))
        if not here: raise PackError("This part has no media for any post.")
        PACKAGES.mkdir(exist_ok=True)
        free = shutil.disk_usage(PACKAGES).free
        if free < sum(i.file_size for i in infos) * 1.2: raise PackError("Not enough free disk space on this PC.")
        def get(name: str, dst: Path):
            with z.open(by[_safe(name)]) as a, open(dst, "wb") as b: shutil.copyfileobj(a, b, 1 << 20)
        done = {}
        for p in here:
            pk, did = _build(data, p, get); done[pk] = did; log(f"{p.get('title') or p['id']}: {did}")
        d = PACKS / data["id"]; d.mkdir(parents=True, exist_ok=True)
        save(d / "pack.json", {**data, "imported": stamp()})
        for doc in ("research.md", "learning.md", "calendar.md"):
            if doc in by and by[doc].file_size < 5_000_000: (d / doc).write_bytes(z.read(by[doc]))
    waiting = [p["id"] for p in later if not any(_is(mf, data["id"], p["id"]) for mf in PACKAGES.glob("*/manifest.json"))]
    return {"pack": data["id"], "title": data.get("title"), "posts": done, "waiting": waiting, "parts": int(data.get("parts", 1))}


# ------------------------------------------------------------------ the calendar
def post_state(m: dict, now: dt.datetime | None = None) -> str:
    from .publish import LATE_HOURS
    now = now or now_ist(); pub = m.get("published") or {}
    on = [i for i in m.get("items", []) if not i.get("optional") or i.get("enabled")]
    ok = [i for i in on if (pub.get(i["id"]) or {}).get("ok")]
    if on and len(ok) == len(on): return "posted"
    if m.get("dropped"): return "dropped"
    if any((pub.get(i["id"]) or {}).get("error") and (pub.get(i["id"]) or {}).get("attempts", 0) >= 3 for i in on if i not in ok): return "failed"
    times = [dt.datetime.fromisoformat(i["schedule"][:16]) for i in on if i not in ok and i.get("schedule")]
    if times and min(times) < now - dt.timedelta(hours=LATE_HOURS): return "missed"
    if ok: return "partly"
    return ("scheduled" if times else "approved") if m.get("approved") else "review"


def rows(pack: str = "") -> list[dict]:
    out = []
    for mf in PACKAGES.glob("*/manifest.json"):
        try: m = load(mf)
        except Exception: continue
        if not m.get("pack") or (pack and m["pack"] != pack): continue
        f, base = m.get("files") or {}, f"/files/packages/{mf.parent.name}/"
        if not any((mf.parent / x).exists() for x in [f.get("reel") or "", *[c["file"] for c in f.get("carousel", []) + f.get("stories", [])]] if x) and (m.get("hosted") or {}).get("url"): base = m["hosted"]["url"].rstrip("/") + "/"
        pub = m.get("published") or {}
        out.append({"package": mf.parent.name, "pack": m["pack"], "title": m.get("project"), "info": m.get("info") or {}, "notes": m.get("notes") or [], "state": post_state(m), "recall": bool(m.get("recall")), "ai_label": m.get("ai_label", bool(m["files"].get("reel"))), "approved": bool(m.get("approved")),
                    "at": min((i["schedule"] for i in m["items"] if i.get("schedule")), default=""), "base": base, "video": f.get("reel") or next((s["file"] for s in f.get("stories", []) if s["type"] == "video"), None),
                    "cover": (f.get("covers") or [{}])[0].get("file") or f.get("frame"), "images": [c["file"] for c in f.get("carousel", [])] or [s["file"] for s in f.get("stories", []) if s["type"] == "image"],
                    "hosted": bool(m.get("hosted")), "owner_note": m.get("owner_note", ""), "edited": bool(m.get("edited")), "first_comment": m.get("first_comment", ""),
                    "items": [{"id": i["id"], "platform": i["platform"], "kind": i["kind"], "on": not i.get("optional") or bool(i.get("enabled")), "optional": bool(i.get("optional")), "text": next((i[k] for k in TEXT if k in i), None), "schedule": i.get("schedule"),
                               "ok": bool((pub.get(i["id"]) or {}).get("ok")), "error": (pub.get(i["id"]) or {}).get("error"), "posted_at": (pub.get(i["id"]) or {}).get("at")} for i in m["items"]],
                    "results": {k: v for k, v in (m.get("results") or {}).items() if k.startswith("ig-") and "stories" not in k}})
    return sorted(out, key=lambda r: (r["at"] or "9", r["package"]))


def packs() -> list[dict]:
    out = []
    for f in PACKS.glob("*/pack.json"):
        try: d = load(f)
        except Exception: continue
        here = {r["package"] for r in rows(d["id"])}
        out.append({"id": d["id"], "title": d.get("title") or d["id"], "from": d.get("from"), "to": d.get("to"), "posts": len(d["posts"]), "here": len(here), "parts": d.get("parts", 1), "imported": d.get("imported"),
                    "docs": {k: (f.parent / f"{k}.md").read_text(encoding="utf-8") for k in ("research", "learning") if (f.parent / f"{k}.md").exists()}})
    return sorted(out, key=lambda p: p.get("from") or "", reverse=True)


def _open(name: str) -> tuple[Path, dict]:
    if not re.fullmatch(r"[A-Za-z0-9._-]+", name) or name in (".", ".."): raise PackError("Unknown post")
    mf = PACKAGES / name / "manifest.json"
    if not mf.exists(): raise PackError("Unknown post")
    return mf, load(mf)


def edit(name: str, body: dict) -> dict:
    """Change texts, time, platforms or your note. New text or a new cover needs a fresh approval; a new time doesn't."""
    mf, m = _open(name); pub = m.get("published") or {}; ed = m.setdefault("edited", {}); again = False
    when = body.get("schedule")
    if when is not None:
        try: t = dt.datetime.fromisoformat(str(when)[:16])
        except ValueError: raise PackError("That date or time isn't valid") from None
        when = t.isoformat(timespec="minutes")
        if t < now_ist() - dt.timedelta(minutes=5) and any(i.get("schedule") != when for i in m["items"] if not (pub.get(i["id"]) or {}).get("ok")): raise PackError("That time has already passed. Pick a later one.")
    texts = dict(body.get("texts") or {}); old = {i["id"]: next((i[k] for k in TEXT if k in i), None) for i in m["items"]}
    ig = next((i["id"] for i in m["items"] if i["platform"] == "instagram" and old[i["id"]]), None)
    if ig and texts.get(ig, old[ig]) != old[ig]:          # Facebook had the same words: keep them the same
        for i in m["items"]:
            if i["platform"] == "facebook" and old[i["id"]] == old[ig] and texts.get(i["id"], old[i["id"]]) == old[i["id"]]: texts[i["id"]] = texts[ig]
    for it in m["items"]:
        if (pub.get(it["id"]) or {}).get("ok"): continue          # already on the page: nothing to change here
        if when and it.get("schedule") != when: it["schedule"] = when; ed.setdefault(it["id"], {})["schedule"] = when; pub.pop(it["id"], None)
        k = next((k for k in TEXT if k in it), None); new = texts.get(it["id"])
        if k and new is not None and new != it[k]: it[k] = new; ed.setdefault(it["id"], {})[k] = new; again = True
        on = (body.get("on") or {}).get(it["id"])
        if on is not None and bool(on) != (not it.get("optional") or bool(it.get("enabled"))):
            it["optional"] = True; it["enabled"] = bool(on); ed.setdefault(it["id"], {}).update(optional=True, enabled=bool(on))
    if "owner_note" in body: m["owner_note"] = str(body["owner_note"])[:2000]
    if not ed: m.pop("edited", None)
    if again and m.get("approved"): m["approved"] = False
    save(mf, m); return {"approved": bool(m.get("approved")), "again": again}


def set_cover(name: str, src: Path) -> None:
    mf, m = _open(name)
    it = next((i for i in m["items"] if i["id"] == "ig-reel"), None)
    if not it: raise PackError("Only reels have a separate cover")
    if (m.get("published") or {}).get("ig-reel", {}).get("ok"): raise PackError("This reel is already posted. Change its cover in the Instagram app.")
    rel = f"covers/own-{now_ist():%H%M%S}.jpg"; (mf.parent / "covers").mkdir(exist_ok=True)
    try: _jpeg(src, mf.parent / rel)
    except Exception: raise PackError("That file isn't a picture") from None
    it["cover"] = rel; m["own_cover"] = rel; m["files"]["covers"] = [{"file": rel, "alt": ""}]; m["approved"] = False; m.pop("hosted", None); save(mf, m)


def act(name: str, action: str, by: str = "owner") -> None:
    mf, m = _open(name); st = post_state(m)
    if action == "approve":
        if st in ("posted", "dropped"): raise PackError("This post can't be approved now")
        if _past(m): raise PackError("The posting time has already passed. Pick a new time first, otherwise it would go out right away.")
        cap = next((i["caption"] for i in m["items"] if i["platform"] == "instagram" and i.get("caption")), "")
        n = len({t.lower() for t in re.findall(r"#\w+", cap)})
        if n > 5: raise PackError(f"The Instagram caption has {n} hashtags and Instagram allows 5. Remove {n - 5} first.")
        if len(cap) > 2200: raise PackError(f"The Instagram caption is {len(cap) - 2200} characters too long.")
        m.update(approved=True, approved_by=by, approved_at=stamp())
    elif action in ("unapprove", "drop"):
        if m.get("hosted") and m.get("approved"): m["recall"] = True   # it may be live on GitHub: it must be told, or it still posts
        m["approved"] = False
        if action == "drop": m["dropped"] = True
    elif action == "restore": m.pop("dropped", None)
    elif action == "retry":
        for k in [k for k, v in (m.get("published") or {}).items() if not v.get("ok")]: m["published"].pop(k)
    else: raise PackError("Unknown action")
    save(mf, m)


def _past(m: dict) -> bool:
    pub = m.get("published") or {}
    t = [i["schedule"][:16] for i in m["items"] if i.get("schedule") and not (pub.get(i["id"]) or {}).get("ok")]
    return bool(t) and min(t) < now_ist().isoformat(timespec="minutes")


def approve_all(pack: str = "", by: str = "owner") -> dict:
    ok, skipped = [], []
    for r in rows(pack):
        if r["state"] != "review": continue
        try: act(r["package"], "approve", by); ok.append(r["title"])
        except PackError as ex: skipped.append(f"{r['title']} ({ex})")
    return {"approved": ok, "skipped": skipped}


def go_live(log=print) -> dict:
    """The one button: upload approved posts to Cloudflare R2, write the timer's list, send the calendar to GitHub."""
    from . import gitsync
    from .host import host, publish_schedule, r2_ready
    if not r2_ready(): raise PackError("Add the Cloudflare R2 details in Settings first: Instagram fetches the files from there.")
    todo = [r for r in rows() if r["state"] in ("scheduled", "approved", "partly") and r["approved"]]
    up = 0
    for r in todo:
        if r["hosted"]: continue
        log(f"uploading {r['title']}…"); host(PACKAGES / r["package"]); up += 1
    linked = (ROOT / ".git").exists()
    for mf in PACKAGES.glob("*/manifest.json"):
        m = load(mf)
        if m.pop("recall", None): save(mf, m)
    if linked:
        gitsync.commit("Studio: content calendar"); gitsync.push(log); log("calendar sent to GitHub")
    n = publish_schedule(); log(f"timer list updated: {n} times")
    if not linked: log("This folder isn't linked to GitHub: posts go out only while the Studio is open.")
    log(f"{len(todo)} posts are ready to go out")
    return {"uploaded": up, "ready": len(todo), "times": n, "cloud": linked}
