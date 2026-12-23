"""Liked posts: Instagram (or any) posts the owner likes, so the weekly planner and writer make content in that style.

Each reference = a link, optional screenshots / screen recording, which aspects the owner likes (hook, pacing, text style…)
and a note. Recordings get a 16-frame sheet so Claude can read the motion without playing the video.
The rule travels with every pack: borrow the style, never the content.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import tempfile
import uuid
from pathlib import Path

from .util import BRANDS, load, save, slugify

STORE = BRANDS / "oddlambda" / "style-refs"
INDEX = STORE / "refs.json"
MEDIA = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".mp4", ".mov", ".webm", ".mkv"}
VIDEO = {".mp4", ".mov", ".webm", ".mkv"}
IMAGE = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

ASPECTS = {
    "hook": "the opening hook (first 1–2 seconds / first slide)",
    "pacing": "pacing and cuts (how fast scenes change, on the beat)",
    "transitions": "transitions and motion between scenes",
    "text": "text style (font, size, how words appear and animate)",
    "colours": "colours and overall look",
    "layout": "layout and composition (device mockups, grids, split screens)",
    "cover": "cover / thumbnail design",
    "music": "music and sound",
    "caption": "caption style (length, tone, line breaks, CTA)",
    "format": "the format itself (e.g. 'rate this website', before/after, carousel tutorial)",
    "topic": "the topic or angle",
}
FORMATS = ("reel", "carousel", "post", "story")

RULES = ("Borrow the style, never the content: no copying their words, footage, characters, logos or exact designs, and never "
         "present their post as OddLambda's. Recreate the feel with OddLambda's own topics, captures and brand, using what "
         "docs/SCENES.md can do.")


def _platform(url: str) -> str:
    u = url.lower()
    for k, v in (("instagram.com", "Instagram"), ("tiktok.com", "TikTok"), ("youtube.com", "YouTube"), ("youtu.be", "YouTube"),
                 ("linkedin.com", "LinkedIn"), ("x.com", "X"), ("twitter.com", "X"), ("threads.net", "Threads"),
                 ("facebook.com", "Facebook"), ("pinterest.", "Pinterest"), ("behance.net", "Behance"), ("dribbble.com", "Dribbble")):
        if k in u: return v
    return "Web" if u else ""


def listing() -> list[dict]:
    return load(INDEX) if INDEX.exists() else []


def _save(refs: list[dict]):
    STORE.mkdir(parents=True, exist_ok=True); save(INDEX, refs)


def _clean_aspects(aspects) -> list[str]:
    if isinstance(aspects, str): aspects = [a.strip() for a in aspects.split(",")]
    return [a for a in (aspects or []) if a in ASPECTS]


def _try_grab(url: str, rid: str) -> str | None:
    """Best effort: screenshot the post with the engine's grabber (public posts only). Never fails the add."""
    if not url: return None
    try:
        from .grab import grab
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp); save(p / "project.json", {"name": "style-ref", "kind": "style-ref"})
            rec = grab(p, url, f"ref-{rid}")
            src = p / rec["file"]
            if not src.exists(): return None
            fn = f"{rid}-post{src.suffix.lower()}"; STORE.mkdir(parents=True, exist_ok=True); shutil.copy(src, STORE / fn)
            return fn
    except BaseException:  # grab raises SystemExit on private / login-walled posts
        return None


def add(url: str = "", note: str = "", fmt: str = "", aspects=None, files: list[tuple[str, bytes]] | None = None,
        grab: bool = True) -> dict:
    url = (url or "").strip()
    if not url and not files: raise ValueError("Add a link or a screenshot / recording")
    STORE.mkdir(parents=True, exist_ok=True)
    rid = uuid.uuid4().hex[:8]; saved: list[str] = []
    for name, data in files or []:
        ext = Path(name).suffix.lower()
        if ext not in MEDIA or not data: continue
        fn = f"{rid}-{slugify(Path(name).stem)[:40] or 'file'}{ext}"; (STORE / fn).write_bytes(data); saved.append(fn)
        if ext in VIDEO:
            from .demo_refs import _contact_sheet
            sheet = _contact_sheet(STORE / fn)
            if sheet: saved.append(sheet.name)
    if grab and url and not any(Path(f).suffix.lower() in IMAGE for f in saved):
        shot = _try_grab(url, rid)
        if shot: saved.append(shot)
    fmt = fmt if fmt in FORMATS else ("reel" if re.search(r"/(reel|reels|shorts)/", url) else "")
    ref = {"id": rid, "url": url, "platform": _platform(url), "format": fmt, "aspects": _clean_aspects(aspects),
           "note": (note or "").strip(), "files": saved, "active": True, "added": dt.date.today().isoformat()}
    refs = listing(); refs.append(ref); _save(refs)
    return ref


def update(rid: str, **kw) -> dict:
    refs = listing()
    for r in refs:
        if r["id"] != rid: continue
        if "note" in kw and kw["note"] is not None: r["note"] = str(kw["note"]).strip()
        if kw.get("format") is not None: r["format"] = kw["format"] if kw["format"] in FORMATS else ""
        if kw.get("aspects") is not None: r["aspects"] = _clean_aspects(kw["aspects"])
        if kw.get("active") is not None: r["active"] = bool(kw["active"])
        _save(refs); return r
    raise KeyError(rid)


def delete(rid: str):
    refs = listing()
    for r in [r for r in refs if r["id"] == rid]:
        for f in r.get("files", []): (STORE / f).unlink(missing_ok=True)
    _save([r for r in refs if r["id"] != rid])


def active() -> list[dict]:
    return [r for r in listing() if r.get("active", True)]


def _images(r: dict) -> list[str]:
    return [f for f in r.get("files", []) if Path(f).suffix.lower() in IMAGE]


def brief_lines() -> list[str]:
    """Short lines for brief.md (the planner)."""
    out = []
    for i, r in enumerate(active(), 1):
        likes = ", ".join(r.get("aspects") or []) or "overall style"
        out.append(f"- L{i} · {r.get('format') or 'post'} · likes: {likes}" + (f" · “{r['note']}”" if r.get("note") else "") + (f" · {r['url']}" if r.get("url") else ""))
    return out


def digest(with_files: bool = True) -> str:
    refs = active()
    if not refs: return ""
    md = ["# Posts the owner liked (copy the style, not the content)", "", RULES, "",
          "Each one says WHAT the owner likes about it. Use only those aspects; ignore the rest of the post.", ""]
    for i, r in enumerate(refs, 1):
        md.append(f"## L{i} · {r.get('format') or 'post'}" + (f" · {r['platform']}" if r.get("platform") else ""))
        if r.get("url"): md.append(f"- Link: {r['url']}")
        md.append("- Likes: " + ("; ".join(ASPECTS[a] for a in r.get("aspects", []) if a in ASPECTS) or "the overall style"))
        if r.get("note"): md.append(f"- Owner's note: {r['note']}")
        if with_files:
            imgs = _images(r)
            if imgs: md.append("- Look at: " + ", ".join(f"style-refs/{f}" for f in imgs) + ("  (…-frames.jpg = 16 frames of the video, left→right, top→bottom)" if any(f.endswith("-frames.jpg") for f in imgs) else ""))
        md.append("")
    return "\n".join(md)


def add_to_zip(z) -> int:
    """Write style-refs/STYLE_REFS.md + the images into a planner/writer pack. Returns the number of references."""
    refs = active()
    if not refs: return 0
    z.writestr("style-refs/STYLE_REFS.md", digest(True))
    for r in refs:
        for f in _images(r):
            p = STORE / f
            if p.exists() and p.stat().st_size < 6_000_000: z.write(p, f"style-refs/{f}")
    return len(refs)


if __name__ == "__main__":
    print(json.dumps(listing(), indent=1, ensure_ascii=False))
