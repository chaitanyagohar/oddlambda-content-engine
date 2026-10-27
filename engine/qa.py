"""Automatic quality gate. Nothing ships with errors; warnings must be read and either fixed or justified."""
from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageDraw

from . import ledger
from .music import loudness
from .render import render_stills, prepare, info_of
import datetime as dt
import json

from .util import load, probe, project_kind, save

LIMITS = {
    "reel": (3, 90),     # Facebook Reels API 3-90 s (Instagram allows longer; 90 keeps both happy)
    "story": (1, 60),
}


def _words(s: dict) -> int:
    txt = " ".join(str(x) for k in ("lines", "body", "small", "chip", "kicker", "items", "words") for x in (s.get(k) if isinstance(s.get(k), list) else [s.get(k) or ""]) if not isinstance(x, dict))
    return len(re.findall(r"[\w’']+", txt))


def contact_sheet(files: list[Path], out: Path, cols=10, tw=270, labels=None):
    ims = [Image.open(f) for f in files if Path(f).exists()]
    if not ims:
        return
    th = int(tw * ims[0].height / ims[0].width)
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new("RGB", (cols * (tw + 6), rows * (th + 26)), "#777"); d = ImageDraw.Draw(sh)
    for i, im in enumerate(ims):
        x, y = (i % cols) * (tw + 6), (i // cols) * (th + 26)
        sh.paste(im.resize((tw, th)), (x, y + 20)); d.text((x + 4, y + 4), (labels or [str(j + 1) for j in range(len(ims))])[i], fill="white")
    out.parent.mkdir(parents=True, exist_ok=True); sh.save(out, quality=82)


def check_storyboard(pdir: Path, file="reel.json", kind="reel") -> dict:
    import asyncio
    sb_raw = load(pdir / file)
    sb, bdir = prepare(pdir, sb_raw)
    info = asyncio.run(info_of(pdir, sb, bdir))
    qa_dir = pdir / "build" / "qa" / Path(file).stem
    settle = [qa_dir / f"s{i + 1:02d}.jpg" for i in range(len(info["times"]))]
    mids = [qa_dir / f"t{i + 1:02d}.jpg" for i in range(1, len(info["times"]))]
    _, issues = render_stills(pdir, sb_raw, list(info["settle"]) + [t + 0.08 for t in info["times"][1:]], settle + mids, audit=True)
    contact_sheet(settle, qa_dir / "sheet-settle.jpg", labels=[f"{i + 1} {s['type']}" for i, s in enumerate(sb["scenes"])])
    contact_sheet(mids, qa_dir / "sheet-transitions.jpg", labels=[f"→{i + 2} {s.get('in', 'cut')}" for i, s in enumerate(sb["scenes"][1:])])
    errors = [f"Scene {x['scene']}: {x['issue']} “{x['text']}”" for x in issues]
    warns = []
    for i, s in enumerate(sb["scenes"]):
        d = info["durs"][i]; w = _words(s)
        if s["type"] not in ("montage", "outro", "logoReveal") and w > (d - 0.4) * 5.5:
            warns.append(f"Scene {i + 1} ({s['type']}): {w} words in {d:.1f}s is hard to read. Cut copy or add beats.")
        if i > 0 and info["durs"][i] < 1.5:
            warns.append(f"Scene {i + 1} is only {d:.1f}s long.")
    lo, hi = LIMITS.get(kind, (1, 600))
    if not lo <= info["total"] <= hi:
        errors.append(f"Duration {info['total']:.1f}s is outside {lo}-{hi}s for {kind}.")
    if kind == "reel":
        if info["durs"][0] > 3.6:
            warns.append("Hook scene is longer than 3.5 s. The first scene should land the hook fast.")
        types = [s["type"] for s in sb["scenes"]]
        if len(set(types)) < min(8, len(types) * 0.5):
            warns.append("Low scene variety. Use more scene types or a custom scene.")
        trans = [s.get("in", "cut") for s in sb["scenes"][1:]]
        for j in range(1, len(trans)):
            if trans[j] == trans[j - 1]:
                warns.append(f"Scenes {j + 1} and {j + 2} use the same transition back to back ({trans[j]}).")
    project = load(pdir / "project.json")
    kc = check_kind(pdir); errors += kc["errors"]; warns += kc["warnings"]
    nov = ledger.novelty(project.get("brand", "oddlambda"), sb) if (kind == "reel" and not project.get("private")) else {"warnings": []}
    rep = {"file": file, "total": info["total"], "scenes": len(info["times"]), "errors": errors, "warnings": warns + nov["warnings"],
           "new_techniques": nov.get("new_techniques", []), "sheets": [str(qa_dir / "sheet-settle.jpg"), str(qa_dir / "sheet-transitions.jpg")]}
    save(qa_dir / "report.json", rep)
    return rep


def check_video(path: Path, kind="reel") -> dict:
    pr = probe(path); errs, warns = [], []
    v = next((s for s in pr["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in pr["streams"] if s["codec_type"] == "audio"), None)
    dur = float(pr["format"]["duration"])
    if (v.get("width"), v.get("height")) != (1080, 1920): errs.append(f"Video is {v.get('width')}x{v.get('height')}, expected 1080x1920.")
    if v.get("codec_name") != "h264": errs.append("Video codec must be H.264.")
    fps = eval(v.get("r_frame_rate", "30/1"))
    if not 23.9 <= fps <= 60: errs.append(f"Frame rate {fps} outside 24-60.")
    lo, hi = LIMITS.get(kind, (1, 600))
    if not lo <= dur <= hi: errs.append(f"Duration {dur:.1f}s outside {lo}-{hi}s.")
    if a:
        if a.get("sample_rate") != "48000": warns.append("Audio should be 48 kHz.")
        ld = loudness(path)
        if ld.get("lufs") is not None and not -16.5 <= ld["lufs"] <= -11.5: warns.append(f"Loudness {ld['lufs']} LUFS, target -14.")
    else:
        ld = {}
        if kind == "reel": warns.append("No audio track.")
    size_mb = int(pr["format"]["size"]) / 1e6
    return {"file": str(path), "duration": dur, "fps": fps, "size_mb": round(size_mb, 1), "loudness": ld, "errors": errs, "warnings": warns}


# ---------------- content-type rules ----------------
AUTHORSHIP = re.compile(r"\b(we|i|our team|oddlambda)\s+(built|made|designed|developed|created|shipped|launched|crafted)\b|\bcase[\s-]?stud(y|ies)\b|\bour (work|client|project|build)s?\b|\bfor our client\b|\bbuilt by (us|oddlambda)\b|\bby oddlambda\b", re.I)


def _texts(obj, out):
    if isinstance(obj, str): out.append(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("css", "js", "image", "images", "url", "path", "src", "file", "html"): continue
            _texts(v, out)
    elif isinstance(obj, list):
        for v in obj: _texts(v, out)
    return out


def check_kind(pdir: Path) -> dict:
    """Rules per content type. showcase: no authorship claims anywhere. insight: dated sources required."""
    project = load(pdir / "project.json"); kind = project_kind(project)
    errors, warns = [], []
    files = sorted(pdir.glob("reel*.json")) + [pdir / f for f in ("covers.json", "carousel.json", "stories.json", "content.json") if (pdir / f).exists()]
    # real posts only: every `post` scene must show a grabbed post (assets/media.json) and credit it
    media = {m["file"]: m for m in (load(pdir / "assets" / "media.json") if (pdir / "assets" / "media.json").exists() else [])}
    def _scenes(o):
        if isinstance(o, dict):
            if o.get("type") == "post": yield o
            for v in o.values(): yield from _scenes(v)
        elif isinstance(o, list):
            for v in o: yield from _scenes(v)
    for f in files:
        if f.name == "content.json": continue
        for sc in _scenes(load(f)):
            img = sc.get("image", "")
            if img not in media:
                errors.append(f"{f.name}: post scene uses {img or 'no image'}, which wasn't grabbed from a real link. Use `grab <project> <link>` (Studio: Overview → Add a post from a link); never mock up a post.")
            elif not sc.get("source"):
                errors.append(f"{f.name}: post scene showing {img} needs a credit: \"source\": \"{media[img].get('credit', '')}\".")
    if kind == "showcase":
        for f in files:
            data = load(f)
            for t in _texts(data, []):
                m = AUTHORSHIP.search(t)
                if m: errors.append(f"{f.name}: implies OddLambda built this site (“{m.group(0)}” in “{t[:60]}”). Showcase posts are inspiration only.")
            for sc in (data.get("scenes") or data.get("slides") or []):
                if isinstance(sc, dict) and sc.get("type") == "collab": errors.append(f"{f.name}: no collab (×) scene in showcase posts; it reads as a client project.")
        if not project.get("showcase", {}).get("credit"):
            warns.append("No credit set (project.json showcase.credit). Crediting the original studio is optional but recommended; it often earns a reshare.")
    if kind == "insight":
        src = project.get("sources", [])
        if not src: errors.append("Insight posts need project.json sources: [{title, url, date}].")
        for x in src:
            if not x.get("url") or not x.get("date"): errors.append(f"Source missing url or date: {x}")
            elif project.get("news", True):
                try:
                    age = (dt.date.today() - dt.date.fromisoformat(x["date"][:10])).days
                    if age > 14: warns.append(f"Source is {age} days old: {x.get('title') or x['url']}. News posts should use the last 14 days.")
                except ValueError: errors.append(f"Bad source date (use YYYY-MM-DD): {x}")
    if kind == "promo":
        o = project.get("offer", {})
        for k in ("name", "price", "ends", "terms"):
            if not o.get(k): errors.append(f"Offer needs '{k}' (project.json offer.{k}). Clear price, end date and terms keep offers honest (ASCI).")
        try:
            if o.get("ends") and dt.date.fromisoformat(o["ends"]) < dt.date.today(): errors.append(f"Offer end date {o['ends']} is in the past.")
        except ValueError: errors.append("offer.ends must be YYYY-MM-DD.")
        def n(x):
            try: return float(str(x).replace(",", "").replace("₹", ""))
            except ValueError: return None
        if o.get("original") and n(o["original"]) is not None and n(o.get("price")) is not None and n(o["original"]) <= n(o["price"]):
            errors.append("Original price must be higher than the offer price.")
        if o.get("original") and not o.get("original_is_real"):
            warns.append("Only show a struck-through original price you actually charge (set offer.original_is_real: true to confirm).")
        if o.get("slots_left") is not None and not o.get("slots_are_real"):
            warns.append("Only show 'slots left' if the number is true (set offer.slots_are_real: true to confirm).")
    if kind == "testimonial" and not project.get("testimonial", {}).get("consent"):
        errors.append("Testimonials need the client's permission: set testimonial.consent = true.")
    if kind == "audit" and not project.get("private", True) is True:
        errors.append("Audit videos are private outreach and must stay private.")
    return {"kind": kind, "errors": errors, "warnings": warns}
