"""Creative mode B: Claude API writes the storyboards and captions, then the engine checks them and Claude revises.

Needs ANTHROPIC_API_KEY (console.anthropic.com; billed per use, separately from a claude.ai plan) and optionally
CLAUDE_MODEL (default claude-sonnet-5-5; use claude-opus-5-5 for the most demanding pieces).
For insight (news) projects Claude uses web search to find this week's stories and records the sources.
"""
from __future__ import annotations

import base64
import datetime as dt
import io
import json
import os
import re
import shutil
from pathlib import Path

from PIL import Image

from . import ledger
from .util import BRANDS, ROOT, load, project_kind, save

ALLOWED = re.compile(r"^(reel(-[a-z0-9-]+)?|covers|carousel|stories|content)\.json$")
DOCS = ["docs/PLAYBOOK.md", "docs/SCENES.md", "docs/GROWTH.md"]


def _img(path: Path, max_side=1568) -> dict:
    im = Image.open(path).convert("RGB"); im.thumbnail((max_side, max_side))
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=82)
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()}}


def system_prompt(pj: dict) -> str:
    brand = load(BRANDS / pj.get("brand", "oddlambda") / "brand.json")
    kind = project_kind(pj)
    parts = [
        "You are OddLambda's senior motion designer and social media strategist, working inside OddLambda Studio through the API.",
        "You cannot run commands. You plan content by writing the engine's JSON files exactly to the documented schema; the Studio renders and checks them and shows you the QA report so you can revise.",
        f"Today is {dt.date.today().isoformat()}. Content type: {kind}. Rules for this type: " + json.dumps(brand.get("kinds", {}).get(kind, {}).get("rules", [])),
        "Brand: " + json.dumps({k: brand.get(k) for k in ("name", "tagline", "website", "voice", "hashtags", "cta", "contact")}, ensure_ascii=False),
        "Truth rules: use only facts from project.json facts/sources/offer and what is visible in the captures. Never invent numbers, quotes, testimonials, results or news.",
        "Output format: reply with ONE JSON object inside <files>...</files> tags: {\"files\": {\"reel.json\": {...}, \"reel-short.json\": {...}, \"covers.json\": {...}, \"carousel.json\": {...}, \"stories.json\": {...}, \"content.json\": {...}}, \"project\": {optional updates: facts, sources, style, meta}, \"notes\": \"one paragraph: angle, hook, music, new technique\"}. Use image paths exactly as listed (e.g. captures/d-home-0.jpg).",
        "Reach: add 2 alternative openings as `hooks` on reel-short.json (different hook formulas), end carousels with an `ask` slide (save/send), and use the formats in PLAYBOOK §11 when they fit. If the brief asks for a voice-over, write a `vo` line per scene (PLAYBOOK §12).",
        "Craft bar (non-negotiable): hook in the first 2-3 s; one idea per scene; at most ~5.5 words per second of scene; never repeat a transition back to back; alternate backgrounds; drop on the first big reveal; at least one new technique vs the ledger; headlines 2-3 short lines.",
    ]
    for d in DOCS + [f"brands/{pj.get('brand', 'oddlambda')}/LEARNINGS.md"]:
        p = ROOT / d
        if p.exists(): parts.append(f"\n===== {d} =====\n" + p.read_text(encoding="utf-8"))
    try:
        from . import style_refs as SR
        liked = SR.digest(with_files=False)
        if liked: parts.append("\n===== Posts the owner liked =====\n" + liked)
    except Exception:
        pass
    return "\n".join(parts)


def user_prompt(pdir: Path, want: list[str], brief: str = "") -> list:
    pj = load(pdir / "project.json")
    cap = pdir / "captures"
    blocks = [{"type": "text", "text": "PROJECT (project.json):\n" + json.dumps(pj, indent=1, ensure_ascii=False)}]
    if (cap / "content.json").exists(): blocks.append({"type": "text", "text": "SITE CONTENT (captured text, colours, fonts):\n" + (cap / "content.json").read_text(encoding="utf-8")[:14000]})
    if (cap / "audit.json").exists(): blocks.append({"type": "text", "text": "AUDIT:\n" + (cap / "audit.json").read_text(encoding="utf-8")[:6000]})
    if (pdir / "assets" / "media.json").exists():
        blocks.append({"type": "text", "text": "GRABBED REAL POSTS AND ARTICLES (use with the `post` scene: image = file, source = credit, date; never invent posts):\n" + (pdir / "assets" / "media.json").read_text(encoding="utf-8")})
    files = sorted(x.name for x in cap.glob("*.jpg") if not x.name.startswith("sheet-"))
    assets = sorted(x.relative_to(pdir).as_posix() for x in (pdir / "assets").glob("*") if x.is_file()) if (pdir / "assets").exists() else []
    if files or assets: blocks.append({"type": "text", "text": "AVAILABLE IMAGES (use these exact paths):\n" + "\n".join([f"captures/{f}" for f in files] + assets)})
    for sheet in ("sheet-desktop.jpg", "sheet-mobile.jpg"):
        if (cap / sheet).exists():
            blocks.append({"type": "text", "text": f"Contact sheet {sheet} (thumbnails in file-name order: d-<page>-<n> desktop, m-<page>-<n> mobile):"}); blocks.append(_img(cap / sheet))
    blocks.append({"type": "text", "text": "RECENT POSTS (must differ and beat these):\n" + ledger.summary(pj.get("brand", "oddlambda"))})
    existing = {f.name: load(f) for f in pdir.glob("*.json") if ALLOWED.match(f.name)}
    if existing: blocks.append({"type": "text", "text": "CURRENT FILES (improve them, keep what works):\n" + json.dumps(existing, ensure_ascii=False)[:30000]})
    task = f"Write these files: {', '.join(want)}."
    if project_kind(pj) == "insight" and pj.get("news", True):
        task += " First use web search to find the most important web development, AI, automation, software and tech-tool news of the last 7 days for small-business owners (primary sources, exact dates). Put every source in project.sources [{title,url,date}] and facts in project.facts."
    if brief: task += "\nOWNER'S BRIEF: " + brief
    blocks.append({"type": "text", "text": task})
    return blocks


def _call(client, model, system, messages, tools):
    kw = dict(model=model, max_tokens=32000, system=system, messages=messages)
    if tools: kw["tools"] = tools
    while True:
        with client.messages.stream(**kw) as st:
            msg = st.get_final_message()
        if msg.stop_reason == "pause_turn":            # long server-tool turns (web search) continue
            kw["messages"] = kw["messages"] + [{"role": "assistant", "content": msg.content}]
            continue
        return msg


def _parse(text: str) -> dict:
    m = re.search(r"<files>\s*(\{.*\})\s*</files>", text, re.S) or re.search(r"```json\s*(\{.*\})\s*```", text, re.S)
    if not m: raise ValueError("Claude's reply had no <files> JSON block.")
    return json.loads(m.group(1))


def apply(pdir: Path, data: dict) -> list[str]:
    """Write returned files (with a backup of the previous versions) and merge allowed project.json fields."""
    hist = pdir / "build" / "history" / dt.datetime.now().strftime("%Y%m%d-%H%M%S"); written = []
    for name, body in (data.get("files") or {}).items():
        if not ALLOWED.match(name): continue
        if (pdir / name).exists(): hist.mkdir(parents=True, exist_ok=True); shutil.copy(pdir / name, hist / name)
        save(pdir / name, body); written.append(name)
    upd = data.get("project") or {}
    if upd:
        pj = load(pdir / "project.json")
        for k in ("facts", "sources", "style", "meta", "showcase", "topic"):
            if k in upd: pj[k] = upd[k]
        save(pdir / "project.json", pj); written.append("project.json (facts/sources/style)")
    return written


def generate(pdir: Path, want: list[str] | None = None, brief: str = "", rounds: int = 2, log=print) -> dict:
    import anthropic
    from .qa import check_storyboard
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key: raise SystemExit("Set ANTHROPIC_API_KEY in Studio → Settings to use API mode.")
    model = os.environ.get("CLAUDE_MODEL") or "claude-sonnet-5-5"
    pj = load(pdir / "project.json"); kind = project_kind(pj)
    want = want or (["reel.json", "content.json"] if kind == "audit" else ["reel.json", "reel-short.json", "covers.json", "carousel.json", "stories.json", "content.json"])
    client = anthropic.Anthropic(api_key=key)
    system = system_prompt(pj)
    tools = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 8}] if (kind == "insight" and pj.get("news", True)) else None
    messages = [{"role": "user", "content": user_prompt(pdir, want, brief)}]
    log(f"Asking {model} to plan {', '.join(want)}…")
    try:
        msg = _call(client, model, system, messages, tools)
    except anthropic.BadRequestError as ex:
        if tools: log(f"Web search unavailable ({ex}); retrying without it. Add sources yourself for news posts."); tools = None; msg = _call(client, model, system, messages, None)
        else: raise
    usage = [msg.usage.model_dump() if hasattr(msg.usage, "model_dump") else {}]
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    data = _parse(text); written = apply(pdir, data); log("Wrote " + ", ".join(written)); notes = data.get("notes", "")
    for r in range(rounds):
        rep = check_storyboard(pdir, "reel.json", "reel" if kind != "audit" else "reel")
        issues = rep["errors"] + rep["warnings"]
        log(f"QA round {r + 1}: {len(rep['errors'])} errors, {len(rep['warnings'])} warnings")
        if not issues: break
        messages += [{"role": "assistant", "content": msg.content},
                     {"role": "user", "content": [{"type": "text", "text": "QA REPORT for reel.json:\n" + json.dumps(issues, ensure_ascii=False) + "\nHere is the contact sheet of every scene's final frame. Fix every error and warning, improve anything that looks weak, and return the COMPLETE files again in the same <files> format."},
                                                  _img(Path(rep["sheets"][0]))]}]
        msg = _call(client, model, system, messages, None)
        usage.append(msg.usage.model_dump() if hasattr(msg.usage, "model_dump") else {})
        text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        try: data = _parse(text); apply(pdir, data); notes = data.get("notes", notes)
        except Exception as ex: log(f"Revision skipped: {ex}"); break
    return {"model": model, "written": written, "notes": notes, "usage": usage}
