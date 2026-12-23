"""Demo website library: references you like, the templates built from them, and a pack for a Claude chat.

Studio → Demos. For each business type (gym, interior, café, restaurant, real estate, or one you add):
  references   links + screen recordings/screenshots + a note on what you like (brands/oddlambda/demo-refs/<kind>/)
  template     engine/demos/<kind>.html, personalised for every lead ({{NAME}}, {{CITY}} …)
  assets       optional photos/models the template uses, at {{ASSETS}}/<file> (brands/oddlambda/demo-assets/<kind>/)
Design pack → attach it in a Claude chat → import the zip Claude sends back → preview → it goes to new leads.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import re
import shutil
import subprocess
import uuid
import zipfile
from pathlib import Path

from .util import BRANDS, FFMPEG, FFPROBE, load, save, slugify
from . import prospect as P

REFS = BRANDS / "oddlambda" / "demo-refs"
LABELS = {"gym": "Gyms and fitness studios", "interior": "Interior designers and architects", "cafe": "Cafés, tea rooms and bakeries",
          "restaurant": "Restaurants", "realestate": "Real estate agents and developers"}
SAMPLE = {
    "gym": {"business_name": "Pulse Fitness", "category": "gym", "city": "Delhi", "address": "Tilak Nagar, New Delhi", "phone": "98100 12345", "rating": 4.6, "reviews": 212},
    "interior": {"business_name": "Shabad Interiors", "category": "interior designer", "city": "Delhi", "address": "Rajouri Garden, New Delhi", "phone": "98111 22233", "rating": 4.8, "reviews": 64},
    "cafe": {"business_name": "Brew & Bloom Cafe", "category": "cafe", "city": "Pune", "address": "Koregaon Park, Pune", "phone": "98220 11111", "rating": 4.5, "reviews": 318},
    "restaurant": {"business_name": "Bhatia Da Dhaba", "category": "restaurant", "city": "Amritsar", "address": "Lawrence Road, Amritsar", "phone": "98140 55555", "rating": 4.3, "reviews": 980},
    "realestate": {"business_name": "Shree Ganesh Realty", "category": "real estate agency", "city": "Ahmedabad", "address": "SG Highway, Ahmedabad", "phone": "98250 12345", "rating": 4.9, "reviews": 41},
}
MEDIA = (".mp4", ".mov", ".webm", ".mkv", ".png", ".jpg", ".jpeg", ".webp", ".gif")
PLACEHOLDERS = ["NAME", "NAME_L1", "NAME_L2", "NAME_UP", "CITY", "CITY_UP", "AREA", "ADDRESS", "PHONE", "RATING", "WA", "KIND", "CATEGORY", "ASSETS", "YEAR"]


def _cfg() -> dict:
    return load(P.DEMO_CFG) if P.DEMO_CFG.exists() else {"kinds": {}}


def kinds() -> list[dict]:
    custom = _cfg().get("kinds") or {}
    keys = list(dict.fromkeys([*P.DEMO_KINDS, *custom]))
    out = []
    for k in keys:
        tpl = P.DEMOS / f"{k}.html"
        refs = load(REFS / k / "refs.json") if (REFS / k / "refs.json").exists() else []
        assets = sorted(f.name for f in (P.DEMO_ASSETS / k).glob("*") if f.is_file()) if (P.DEMO_ASSETS / k).exists() else []
        out.append({"kind": k, "label": (custom.get(k) or {}).get("label") or LABELS.get(k, k.replace("_", " ").title()),
                    "match": (custom.get(k) or {}).get("match") or P.DEMO_KINDS.get(k, ""), "template": tpl.exists(),
                    "updated": dt.datetime.fromtimestamp(tpl.stat().st_mtime).strftime("%d %b %Y") if tpl.exists() else None,
                    "size_kb": round(tpl.stat().st_size / 1024) if tpl.exists() else 0, "refs": refs, "assets": assets, "custom": k in custom})
    return out


def add_kind(key: str, label: str, match: str) -> dict:
    key = slugify(key).replace("-", "_")[:30]
    if not key: raise ValueError("Give the business type a short name, e.g. salon")
    re.compile(match)
    c = _cfg(); c.setdefault("kinds", {})[key] = {"label": label or key.title(), "match": match}; save(P.DEMO_CFG, c)
    return {"kind": key}


def add_ref(kind: str, url: str = "", note: str = "", files: list[tuple[str, bytes]] | None = None) -> dict:
    d = REFS / kind; d.mkdir(parents=True, exist_ok=True)
    refs = load(d / "refs.json") if (d / "refs.json").exists() else []
    rid = uuid.uuid4().hex[:8]; saved = []
    for name, data in files or []:
        ext = Path(name).suffix.lower()
        if ext not in MEDIA: continue
        fn = f"{rid}-{slugify(Path(name).stem)[:40]}{ext}"; (d / fn).write_bytes(data); saved.append(fn)
        if ext in (".mp4", ".mov", ".webm", ".mkv"):
            sheet = _contact_sheet(d / fn)
            if sheet: saved.append(sheet.name)
    ref = {"id": rid, "url": url.strip(), "note": note.strip(), "files": saved, "added": dt.date.today().isoformat()}
    refs.append(ref); save(d / "refs.json", refs)
    return ref


def set_show(kind: str, rid: str, show: bool):
    """Whether this reference is linked on review pages ("Websites in this style")."""
    d = REFS / kind; refs = load(d / "refs.json") if (d / "refs.json").exists() else []
    for r in refs:
        if r["id"] == rid: r["show"] = bool(show)
    save(d / "refs.json", refs)


def delete_ref(kind: str, rid: str):
    d = REFS / kind; refs = load(d / "refs.json") if (d / "refs.json").exists() else []
    for r in [r for r in refs if r["id"] == rid]:
        for f in r.get("files", []): (d / f).unlink(missing_ok=True)
    save(d / "refs.json", [r for r in refs if r["id"] != rid])


def _contact_sheet(video: Path) -> Path | None:
    """16 evenly spaced frames in one image, so the motion can be read without playing the video."""
    try:
        dur = float(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                                    "-of", "csv=p=0", str(video)], capture_output=True, text=True, timeout=60).stdout.strip() or 0)
        if not dur: return None
        out = video.with_name(video.stem + "-frames.jpg")
        subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-i", str(video), "-vf", f"fps={16 / dur},scale=480:-1,tile=4x4", "-frames:v", "1", str(out)], timeout=180, check=True)
        return out if out.exists() else None
    except Exception:
        return None


def preview_html(kind: str, lead: dict | None = None) -> str:
    html = P.demo_html(lead or SAMPLE.get(kind) or {"business_name": "Sample Business", "category": kind, "city": "Delhi"}, kind=kind, local_assets=True)
    if html is None: raise FileNotFoundError(f"No template for {kind} yet")
    return html


PROMPT = """# Build a premium demo website template · {label}

You are designing the **demo website template** that OddLambda (a web studio in India) sends to {label_l} that have no website or a weak one.
Each business gets its own copy, filled in automatically with its name and details, as a private link in a cold message. It must make the owner
think "I want this". It must look like the work of a top studio, at the level of the references in this pack.

## References (what the owner likes)
{refs}
Each video also has a `*-frames.jpg` contact sheet (16 frames in order) so you can read the motion. Watch the videos if you can.
Do not copy the references: take their level of craft, motion and layout ideas, and make an original design for {label_l} in India.

## Deliverable
Send back **one zip** named `demo-{kind}.zip` containing:
- `{kind}.html`: a single self-contained HTML file (inline CSS and JS).
- `assets/` (optional): photos, videos or 3D models the page uses, referenced as `{{{{ASSETS}}}}/file.jpg`. Keep the total under 6 MB;
  use only images the owner supplied in this pack's `assets/` folder or that you generate yourself (canvas, SVG, WebGL). No hotlinked stock photos.

## Placeholders (filled in per business; use them as plain text)
{placeholders}
`{{{{RATING}}}}` is ready-made HTML (or empty when there is no Google rating). `{{{{WA}}}}` is OddLambda's WhatsApp link for the demo bar.
Long names must still fit: fit the business name to the width with JS (it can be 3 to 40 characters).

## Technical rules
- External code only from cdn.jsdelivr.net, cdnjs.cloudflare.com or unpkg.com with exact versions (e.g. three@0.160.0 via an import map,
  gsap@3.12.5, lenis@1.1.13). Fonts from Google Fonts.
- Fast on a mid-range Android phone: draw WebGL only when something changes or keep scenes light; pixel ratio ≤ 2; no layout jank.
- Fully responsive (390 px phones first), keyboard focus visible, `prefers-reduced-motion` respected.
- Keep `<meta name="robots" content="noindex,nofollow">` and this demo bar at the bottom of the body, unchanged:
  `<div class="demo-bar"><span>Demo website for <b>{{{{NAME}}}}</b> by OddLambda</span><a href="{{{{WA}}}}">Get this website</a></div>` (style it to suit).
- Buttons inside the demo (book, order, call) must not send anything: show a short "This is a demo" note or scroll to contact.
- The engine adds its own view-tracking script before `</body>`; don't add analytics.

## Honesty rules (important)
- Never invent facts about the business: no fake reviews, testimonials, awards, years in business, prices, project names or team members.
- Sample content (services, menu items, listings) must be generic and clearly marked as sample, e.g. a small line
  "Sample content for this demo. Your real photos, prices and projects go here."
- Only `{{{{RATING}}}}` may show a rating (it is their real Google rating).

## Current template
`current-{kind}.html` is the template in use now (if present). Replace it completely with something better.
Sample business for your own testing: `sample.json`.
"""


def pack(kind: str) -> bytes:
    info = next((k for k in kinds() if k["kind"] == kind), None)
    if not info: raise ValueError(f"Unknown business type {kind}")
    d = REFS / kind
    refs = info["refs"]
    lines = []
    for i, r in enumerate(refs, 1):
        files = ", ".join(f"`references/{f}`" for f in r.get("files", []))
        lines.append(f"{i}. {r.get('url') or '(no link)'}" + (f": {r['note']}" if r.get("note") else "") + (f"  \n   Files: {files}" if files else ""))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("PROMPT.md", PROMPT.format(label=info["label"], label_l=info["label"].lower(), kind=kind, refs="\n".join(lines) or "(none added yet)",
                                              placeholders="\n".join(f"- `{{{{{p}}}}}`" for p in PLACEHOLDERS)))
        z.writestr("sample.json", json.dumps(SAMPLE.get(kind) or {"business_name": "Sample Business", "category": kind, "city": "Delhi"}, indent=2))
        tpl = P.DEMOS / f"{kind}.html"
        if tpl.exists(): z.write(tpl, f"current-{kind}.html")
        total = 0
        for r in refs:
            for f in r.get("files", []):
                p = d / f
                if not p.exists(): continue
                big = p.suffix.lower() in (".mp4", ".mov", ".webm", ".mkv")
                if big and total + p.stat().st_size > 180 * 1024 * 1024: continue          # keep the pack uploadable
                total += p.stat().st_size; z.write(p, f"references/{f}")
        a = P.DEMO_ASSETS / kind
        if a.exists():
            for f in sorted(a.rglob("*")):
                if f.is_file(): z.write(f, f"assets/{f.relative_to(a).as_posix()}")
    return buf.getvalue()


def import_template(kind: str, name: str, data: bytes) -> dict:
    """Accept {kind}.html or a zip with {kind}.html (+ assets/). The old template is kept in engine/demos/_old/."""
    html, assets = None, {}
    if name.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for n in z.namelist():
                if n.endswith("/") or "__MACOSX" in n: continue
                base = n.split("/")
                if n.lower().endswith(".html") and (html is None or base[-1] == f"{kind}.html") and "assets" not in base[:-1] and not base[-1].startswith("current-"):
                    html = z.read(n).decode("utf-8")
                elif "assets" in base[:-1]:
                    rel = "/".join(base[base.index("assets") + 1:])
                    if rel and Path(rel).suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".avif", ".svg", ".mp4", ".webm", ".glb", ".gltf", ".bin", ".woff2", ".json"):
                        assets[rel] = z.read(n)
    else:
        html = data.decode("utf-8")
    if not html: raise ValueError(f"No {kind}.html found in the upload")
    problems = []
    if "{{NAME}}" not in html: problems.append("it never uses {{NAME}}")
    if "</body>" not in html.lower(): problems.append("it has no </body>")
    if "demo-bar" not in html: problems.append("the 'Demo website for … by OddLambda' bar is missing")
    if "noindex" not in html: problems.append("the noindex meta tag is missing")
    if problems: raise ValueError("Not imported: " + "; ".join(problems) + ".")
    if sum(len(v) for v in assets.values()) > 15 * 1024 * 1024: raise ValueError("The assets are over 15 MB; compress the images first.")
    tpl = P.DEMOS / f"{kind}.html"
    if tpl.exists():
        (P.DEMOS / "_old").mkdir(exist_ok=True); shutil.copy(tpl, P.DEMOS / "_old" / f"{kind}-{dt.datetime.now():%Y%m%d-%H%M}.html")
    tpl.write_text(html, encoding="utf-8")
    if assets:
        a = P.DEMO_ASSETS / kind
        if a.exists(): shutil.rmtree(a)
        for rel, b in assets.items():
            f = a / rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b)
    return {"kind": kind, "assets": len(assets), "size_kb": round(len(html) / 1024)}


def upload_assets(kind: str, files: list[tuple[str, bytes]]) -> list[str]:
    a = P.DEMO_ASSETS / kind; a.mkdir(parents=True, exist_ok=True); out = []
    for name, data in files:
        fn = re.sub(r"[^A-Za-z0-9._-]+", "-", Path(name).name)
        if Path(fn).suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".avif", ".svg", ".mp4", ".webm", ".glb", ".gltf"):
            (a / fn).write_bytes(data); out.append(fn)
    return out
