"""Assemble a reviewable, publishable package: media + captions + manifest + review page.

packages/<date>-<slug>/
  index.html          review page (open locally, deploy to Vercel, or publish as a Claude artifact)
  manifest.json       what gets posted where, with captions; approval + publish log
  captions.md         every caption, ready to paste
  reel.mp4 reel.srt covers/ carousel/ stories/
"""
from __future__ import annotations

import datetime as dt
import os
import html
import shutil
import subprocess
from pathlib import Path

from .util import FFMPEG, PACKAGES, load, save


MAX_TAGS = 5          # Instagram allows five hashtags per post since December 2025


def _cap(*parts, tags=None):
    s = "\n\n".join(p.strip() for p in parts if p and p.strip())
    if tags: s += "\n\n" + " ".join(tags)
    return s


def build(pdir: Path, qa: dict | None = None) -> Path:
    project = load(pdir / "project.json")
    content = load(pdir / "content.json")
    outs = load(pdir / "build" / "outputs.json")
    slug = project.get("slug") or pdir.name
    pkg = PACKAGES / f"{dt.date.today().isoformat()}-{slug}"
    if pkg.exists(): shutil.rmtree(pkg)
    pkg.mkdir(parents=True)
    rel = lambda p: Path(p).relative_to(pkg).as_posix()          # forward slashes: these become web addresses
    files = {}

    if outs.get("reel"):
        for k in ("video",):
            dst = pkg / "reel.mp4"; shutil.copy(outs["reel"][k], dst); files["reel"] = rel(dst)
        # light 720p copy for phone review pages (the full file is what gets posted)
        (pkg / "preview").mkdir(exist_ok=True)
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(pkg / "reel.mp4"), "-vf", "scale=720:-2", "-c:v", "libx264", "-crf", "26", "-preset", "veryfast",
                        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(pkg / "preview" / "reel-720.mp4")], check=True)
        files["reel_preview"] = "preview/reel-720.mp4"
        srt = Path(outs["reel"]["video"]).with_suffix(".srt")
        if srt.exists(): shutil.copy(srt, pkg / "reel.srt"); files["srt"] = "reel.srt"
    for extra in (outs.get("lang") or []) + (outs.get("ads") or []):
        nm = f"reel.{extra['lang']}.mp4" if extra.get("lang") else f"{extra['name']}.mp4"
        shutil.copy(extra["video"], pkg / nm); files.setdefault("extras", []).append(nm)
    for cut in outs.get("cuts", []) or []:
        dst = pkg / f"{cut['name']}.mp4"; shutil.copy(cut["video"], dst); files.setdefault("cuts", []).append(rel(dst))
    # versions without music (add a trending sound in the Instagram app)
    for src in [outs.get("reel")] + (outs.get("cuts") or []):
        if src and src.get("nomusic") and Path(src["nomusic"]).exists():
            (pkg / "no-music").mkdir(exist_ok=True); dst = pkg / "no-music" / Path(src["nomusic"]).name
            shutil.copy(src["nomusic"], dst); files.setdefault("nomusic", []).append(rel(dst)); files.setdefault("extras", []).append(rel(dst))
    # hook test variants
    for h in outs.get("hooks") or []:
        if h.get("base"): files.setdefault("hooks", []).append({**h, "video": None}); continue
        (pkg / "hooks").mkdir(exist_ok=True); dst = pkg / "hooks" / Path(h["video"]).name; shutil.copy(h["video"], dst)
        files.setdefault("hooks", []).append({**h, "video": rel(dst)}); files.setdefault("extras", []).append(rel(dst))
    for group in ("covers", "carousel"):
        if outs.get(group):
            (pkg / group).mkdir()
            files[group] = []
            for it in outs[group]:
                dst = pkg / group / Path(it["file"]).name; shutil.copy(it["file"], dst); files[group].append({"file": rel(dst), "alt": it.get("alt", "")})
    if outs.get("stories"):
        (pkg / "stories").mkdir(); files["stories"] = []
        for it in outs["stories"]:
            dst = pkg / "stories" / Path(it["file"]).name; shutil.copy(it["file"], dst)
            e = {"file": rel(dst), "type": it["type"]}
            if it.get("poster"): p2 = pkg / "stories" / Path(it["poster"]).name; shutil.copy(it["poster"], p2); e["poster"] = rel(p2)
            files["stories"].append(e)

    if project.get("kind") == "audit" or content.get("private"):
        msg = content.get("whatsapp_message", "")
        (pkg / "whatsapp-message.txt").write_text(msg, encoding="utf-8")
        manifest = {"project": project.get("name"), "slug": slug, "created": dt.datetime.now().isoformat(timespec="seconds"), "private": True,
                    "approved": False, "items": [], "files": files, "qa": qa or {}, "published": {}, "whatsapp_message": msg}
        save(pkg / "manifest.json", manifest)
        (pkg / "index.html").write_text(review_html(manifest, content), encoding="utf-8")
        (pkg / "review-artifact.html").write_text(fragment(review_html(manifest, content)), encoding="utf-8")
        return pkg
    ig, fb = content.get("instagram", {}), content.get("facebook", {})
    tags_ig, tags_fb = content.get("hashtags", {}).get("instagram", [])[:MAX_TAGS], content.get("hashtags", {}).get("facebook", [])
    cover = next((c["file"] for c in files.get("covers", []) if "9x16" in c["file"]), None)
    items = []
    if "reel" in files:
        items.append({"id": "ig-reel", "platform": "instagram", "kind": "reel", "video": files["reel"], "cover": cover, "caption": _cap(ig.get("reel_caption"), tags=tags_ig), "share_to_feed": True, "collaborators": ig.get("collaborators", [])})
        items.append({"id": "fb-reel", "platform": "facebook", "kind": "reel", "video": files["reel"], "description": _cap(fb.get("reel_description"), tags=tags_fb)})
    tested = {h["file"] for h in files.get("hooks", [])}
    for k, cut in enumerate(files.get("cuts", [])):
        if "launch-kit" in cut: continue          # made for the client's own pages, not ours
        if Path(cut).stem + ".json" in tested: continue     # becomes hook-test trial A below
        items.append({"id": f"ig-{Path(cut).stem}", "platform": "instagram", "kind": "reel", "video": cut, "cover": cover, "caption": _cap(ig.get("short_caption") or ig.get("reel_caption"), tags=tags_ig), "share_to_feed": True, "optional": True})
    # hook test: Trial Reels (shown to non-followers first; Instagram shares the best performer with followers automatically)
    for h in files.get("hooks", []):
        if h.get("base") and h["file"] == "reel.json":
            for it in items:
                if it["id"] == "ig-reel": it["hook"] = "A"; it["hook_text"] = h["hook"]
            continue
        video = h["video"] or next((c for c in files.get("cuts", []) if Path(c).stem == Path(h["file"]).stem), None)
        if not video: continue
        items.append({"id": f"ig-trial-{h['variant']}", "platform": "instagram", "kind": "reel", "video": video, "cover": cover, "hook": h["variant"], "hook_text": h["hook"],
                      "trial": content.get("trial_strategy", "SS_PERFORMANCE"), "share_to_feed": True,
                      "caption": _cap(ig.get("short_caption") or ig.get("reel_caption"), tags=tags_ig)})
    if files.get("carousel"):
        imgs = [c["file"] for c in files["carousel"]]
        items.append({"id": "ig-carousel", "platform": "instagram", "kind": "carousel", "images": imgs, "alt_texts": [c["alt"] for c in files["carousel"]], "caption": _cap(ig.get("carousel_caption"), tags=tags_ig)})
        items.append({"id": "fb-photos", "platform": "facebook", "kind": "photos", "images": imgs, "message": _cap(fb.get("post_text"), tags=tags_fb)})
    # LinkedIn: the reel as a video post, the carousel as a swipeable PDF document (posted when LinkedIn is connected)
    li = content.get("linkedin", {}); li_on = bool(os.environ.get("LINKEDIN_TOKEN")) and content.get("linkedin_enabled", True)
    li_text = li.get("post_text") or fb.get("reel_description") or ig.get("reel_caption") or ""
    li_tags = " ".join((content.get("hashtags", {}).get("linkedin") or tags_fb or [])[:4])
    if "reel" in files:
        items.append({"id": "li-video", "platform": "linkedin", "kind": "video", "video": files["reel"], "title": project.get("name", ""),
                      "text": (li_text + ("\n\n" + li_tags if li_tags else "")).strip(), "optional": True, "enabled": li_on})
    if files.get("carousel"):
        from .linkedin import carousel_pdf
        pdf = carousel_pdf([pkg / c["file"] for c in files["carousel"]], pkg / "carousel.pdf"); files["carousel_pdf"] = rel(pdf)
        items.append({"id": "li-document", "platform": "linkedin", "kind": "document", "document": rel(pdf), "title": (li.get("document_title") or project.get("name", ""))[:120],
                      "text": (li.get("carousel_text") or fb.get("post_text") or ig.get("carousel_caption") or "").strip(), "optional": True, "enabled": li_on})
    if files.get("stories"):
        media = [{"file": s["file"], "type": s["type"]} for s in files["stories"]]
        items.append({"id": "ig-stories", "platform": "instagram", "kind": "stories", "media": media})
        items.append({"id": "fb-stories", "platform": "facebook", "kind": "stories", "media": media})
    # single image post: the first carousel slide (or the 4:5 cover) as one feed image
    fmts = project.get("formats")                     # autopilot / weekly mix: only what was planned for this post
    if fmts and "image" in fmts:
        img = (files.get("carousel") or [None])[0] or next((c for c in files.get("covers", []) if "4x5" in c["file"]), None)
        if img:
            items.append({"id": "ig-image", "platform": "instagram", "kind": "image", "image": img["file"], "alt": img.get("alt", ""), "caption": _cap(ig.get("image_caption") or ig.get("carousel_caption") or ig.get("reel_caption"), tags=tags_ig)})
            items.append({"id": "fb-photo", "platform": "facebook", "kind": "photo", "image": img["file"], "message": _cap(fb.get("post_text") or fb.get("reel_description"), tags=tags_fb)})
    if fmts:
        keep = set()
        if "reel" in fmts: keep |= {"ig-reel", "fb-reel", "li-video"} | {i["id"] for i in items if i["id"].startswith("ig-trial-")}
        if "carousel" in fmts: keep |= {"ig-carousel", "fb-photos", "li-document"}
        if "image" in fmts: keep |= {"ig-image", "fb-photo"}
        if "stories" in fmts: keep |= {"ig-stories", "fb-stories"}
        if "short" in fmts: keep |= {i["id"] for i in items if i["id"].startswith("ig-reel-")}
        items = [i for i in items if i["id"] in keep]
    for it in items:
        sched = content.get("schedule", {}).get(it["id"])
        if sched: it["schedule"] = sched
    manifest = {"project": project.get("name"), "slug": slug, "created": dt.datetime.now().isoformat(timespec="seconds"),
                "approved": False, "approved_by": None, "items": items, "files": files, "qa": qa or {}, "published": {},
                "first_comment": ig.get("first_comment", ""), "story_texts": ig.get("story_texts", [])}
    save(pkg / "manifest.json", manifest)
    (pkg / "captions.md").write_text(captions_md(manifest, content), encoding="utf-8")
    (pkg / "index.html").write_text(review_html(manifest, content), encoding="utf-8")
    (pkg / "review-artifact.html").write_text(fragment(review_html(manifest, content)), encoding="utf-8")
    return pkg


def fragment(doc: str) -> str:
    """Strip the document skeleton (for hosts that add their own, e.g. Claude artifacts)."""
    import re
    head = re.search(r"<head>(.*)</head>", doc, re.S).group(1)
    head = re.sub(r'<meta charset="utf-8">|<meta name="viewport"[^>]*>', "", head)
    body = re.search(r"<body>(.*)</body>", doc, re.S).group(1)
    return head.strip() + "\n" + body.strip()


def captions_md(m: dict, c: dict) -> str:
    out = [f"# {m['project']} · social package\n"]
    for it in m["items"]:
        txt = it.get("caption") or it.get("description") or it.get("message")
        if txt: out.append(f"## {it['platform'].title()} · {it['kind']}\n\n{txt}\n")
    if m.get("first_comment"): out.append(f"## Instagram first comment\n\n{m['first_comment']}\n")
    if m.get("story_texts"): out.append("## Story text / stickers\n\n" + "\n".join(f"- {s}" for s in m["story_texts"]) + "\n")
    if c.get("notes"): out.append(f"## Posting notes\n\n{c['notes']}\n")
    return "\n".join(out)


def review_html(m: dict, c: dict) -> str:
    e = lambda s: html.escape(s or "")
    f = m["files"]
    def copy_block(title, txt):
        return f'<div class="cap"><div class="caph"><b>{e(title)}</b><button data-copy>Copy</button></div><pre>{e(txt)}</pre></div>' if txt else ""
    caps = "".join(copy_block(f"{it['platform'].title()} · {it['kind']}", it.get("caption") or it.get("description") or it.get("message")) for it in m["items"])
    if m.get("first_comment"): caps += copy_block("Instagram · first comment", m["first_comment"])
    qa = m.get("qa") or {}
    warn = "".join(f"<li>{e(w)}</li>" for w in qa.get("warnings", [])) or "<li>None</li>"
    errs = "".join(f"<li>{e(w)}</li>" for w in qa.get("errors", []))
    reel = f'<div class="ph"><video src="{f.get("reel_preview") or f["reel"]}" controls playsinline preload="metadata" poster="{(f.get("covers") or [{}])[0].get("file","")}"></video></div>' if f.get("reel") else ""
    cuts = "".join(f'<div class="ph"><video src="{x}" controls playsinline preload="metadata"></video></div>' for x in f.get("cuts", []))
    covers = "".join(f'<figure><img src="{x["file"]}" alt="{e(x.get("alt"))}"><figcaption>{e(Path(x["file"]).stem)}</figcaption></figure>' for x in f.get("covers", []))
    car = "".join(f'<img src="{x["file"]}" alt="{e(x.get("alt"))}">' for x in f.get("carousel", []))
    st = "".join((f'<div class="ph sm"><video src="{x["file"]}" controls playsinline preload="metadata" poster="{x.get("poster","")}"></video></div>' if x["type"] == "video" else f'<div class="ph sm"><img src="{x["file"]}"></div>') for x in f.get("stories", []))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(m['project'])} Social Review</title><meta name="claude:viewport-fit-sides" content="cover"><style>
:root{{--bg:#f4f3ef;--fg:#1d1d1d;--mut:#66625a;--card:#ffffff;--line:#e2e0da;--acc:#E3202C;--ok:#1f7a45;--wait:#9a5b06}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{--bg:#131312;--fg:#f1f0ec;--mut:#a7a39b;--card:#1d1c1a;--line:#2e2d2a;--ok:#3fbf75;--wait:#e0a03c;color-scheme:dark}}}}
:root[data-theme=dark]{{--bg:#131312;--fg:#f1f0ec;--mut:#a7a39b;--card:#1d1c1a;--line:#2e2d2a;--ok:#3fbf75;--wait:#e0a03c;color-scheme:dark}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
main{{max-width:1180px;margin:0 auto;padding-block:28px 80px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}}h1{{font-size:clamp(28px,5vw,44px);margin:0 0 6px;letter-spacing:-.02em}}h2{{margin:44px 0 14px;font-size:22px}}
.meta{{color:var(--mut)}}.status{{display:inline-block;padding:4px 12px;border-radius:99px;background:{'var(--ok)' if m.get('approved') else 'var(--wait)'};color:var(--bg);font-weight:600;font-size:13px;margin-left:8px}}
.row{{display:flex;gap:18px;flex-wrap:wrap;align-items:flex-start}}.ph{{width:min(360px,100%);aspect-ratio:9/16;border-radius:22px;overflow:hidden;background:#000;box-shadow:0 10px 40px rgba(0,0,0,.18)}}.ph.sm{{width:min(230px,46%)}}
.ph video,.ph img{{width:100%;height:100%;object-fit:cover;display:block}}figure{{margin:0;width:min(230px,46%)}}figure img{{width:100%;border-radius:14px;display:block}}figcaption{{font-size:13px;color:var(--mut);margin-top:6px}}
.strip{{display:flex;gap:12px;overflow-x:auto;scroll-snap-type:x mandatory;padding-bottom:8px}}.strip img{{height:min(420px,70vw);max-width:none;border-radius:14px;scroll-snap-align:start}}
.cap{{background:var(--card);border:1px solid var(--line);border-radius:16px;margin:0 0 14px;overflow:hidden}}.caph{{display:flex;justify-content:space-between;align-items:center;padding:12px 16px;border-bottom:1px solid var(--line)}}
.cap pre{{white-space:pre-wrap;margin:0;padding:16px;font:15px/1.55 system-ui,sans-serif}}button{{border:0;border-radius:99px;padding:7px 16px;background:var(--fg);color:var(--bg);font-weight:600;cursor:pointer}}
.box{{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px 20px}}.box li{{margin:4px 0}}code{{background:rgba(127,127,127,.15);padding:2px 6px;border-radius:6px}}
</style></head><body><main>
<p class="meta">OddLambda content package · {e(m['created'][:10])}</p>
<h1>{e(m['project'])}<span class="status">{'Approved' if m.get('approved') else 'Waiting for review'}</span></h1>
<p class="meta">{len(m['items'])} posts planned: {e(', '.join(i['platform'] + ' ' + i['kind'] for i in m['items']))}</p>
{'<h2>Reel</h2><div class="row">' + reel + covers + '</div>' if reel or covers else ''}
{'<h2>Short cuts</h2><div class="row">' + cuts + '</div>' if cuts else ''}
{'<h2>Carousel</h2><div class="strip">' + car + '</div>' if car else ''}
{'<h2>Stories</h2><div class="row">' + st + '</div>' if st else ''}
{'<h2>Private outreach message</h2>' + copy_block('WhatsApp message', m.get('whatsapp_message', '')) if m.get('private') else ''}
{'<h2>Extra versions</h2><div class="row">' + ''.join(f'<div class="ph{" sm" if "ad-" in x else ""}"><video src="{x}" controls playsinline preload="metadata"></video><p class="meta">{e(x)}</p></div>' for x in f.get('extras', [])) + '</div>' if f.get('extras') else ''}
<h2>Captions</h2>{caps}
<h2>Quality check</h2><div class="box">{('<b>Errors</b><ul>' + errs + '</ul>') if errs else '<b>No errors.</b>'}<p><b>Notes</b></p><ul>{warn}</ul></div>
<h2>Approve &amp; publish</h2><div class="box"><p>Tell Claude <b>“approve”</b> (or list changes). On approval it posts everything above to Facebook and Instagram and logs the result. Manual alternative: <code>python -m engine publish packages/{e(Path(m['slug']).name)} --approve</code>.</p></div>
</main><script>document.querySelectorAll('[data-copy]').forEach(b=>b.onclick=()=>{{const t=b.closest('.cap').querySelector('pre').innerText;try{{navigator.clipboard.writeText(t).then(()=>{{b.textContent='Copied';setTimeout(()=>b.textContent='Copy',1400)}},()=>{{const r=document.createRange();r.selectNodeContents(b.closest('.cap').querySelector('pre'));getSelection().removeAllRanges();getSelection().addRange(r)}})}}catch(e){{}}}})</script></body></html>"""
