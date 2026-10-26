"""The quality ledger: memory of everything published, so each new piece must beat and differ from the last.

brands/<brand>/ledger.json   one entry per published package (what was used + scores + feedback)
brands/<brand>/LEARNINGS.md  durable lessons; the skill reads this before planning and must apply every line
"""
from __future__ import annotations

import datetime as dt
from difflib import SequenceMatcher
from pathlib import Path

from .util import BRANDS, load, save

RUBRIC = {
    "hook": "First 1.5 s stops the scroll: bold claim/question, motion within 0.3 s, readable without sound",
    "story": "Clear arc: hook → context → 3-6 proof points → payoff → CTA; one idea per scene",
    "craft": "No clipped/overlapping text, consistent margins, type hierarchy, transitions on the beat",
    "brand": "Client palette and type respected; OddLambda presence clear but not loud",
    "truth": "Every claim/number is real and sourced from the project facts; no invented quotes or results",
    "novelty": "At least one technique never used before; hook, music and structure differ from recent posts",
    "platform": "Safe zones respected, captions and on-screen text work muted, specs within Meta limits",
}


def path(brand: str) -> Path:
    return BRANDS / brand / "ledger.json"


def entries(brand: str) -> list[dict]:
    p = path(brand)
    return load(p) if p.exists() else []


def add(brand: str, entry: dict):
    e = entries(brand)
    entry.setdefault("date", dt.date.today().isoformat())
    e.append(entry)
    save(path(brand), e)


def fingerprint(sb: dict) -> dict:
    sc = sb.get("scenes", [])
    return {
        "hook": (sb.get("meta", {}).get("hook") or " ".join(sc[0].get("lines", [])) if sc else ""),
        "types": [s["type"] for s in sc],
        "transitions": sorted({s.get("in", "cut") for s in sc}),
        "textFx": sorted({s.get("textFx", "rise") for s in sc}),
        "music": {k: sb.get("music", {}).get(k) for k in ("preset", "seed", "key")},
        "display": (sb.get("type") or {}).get("display"),
        "duration_beats": sum(s.get("beats", 0) for s in sc),
        "techniques": sb.get("meta", {}).get("newTechniques", []),
    }


def novelty(brand: str, sb: dict, recent=6) -> dict:
    """Compare a planned storyboard to recent ledger entries. Returns warnings that the planner must resolve."""
    fp = fingerprint(sb)
    past = [e.get("fingerprint") for e in entries(brand)[-recent:] if e.get("fingerprint")]
    warns = []
    used_tech = {t for e in entries(brand) for t in (e.get("fingerprint", {}) or {}).get("techniques", [])}
    for p in past:
        if SequenceMatcher(None, fp["hook"].lower().split(), (p.get("hook") or "").lower().split()).ratio() > 0.6:
            warns.append(f"Hook too similar to an earlier post: “{p.get('hook')}”")
        if SequenceMatcher(None, fp["types"], p.get("types", [])).ratio() > 0.7:
            warns.append("Scene sequence is >70% the same as an earlier post. Reorder, swap scene types or add a custom scene.")
        if fp["music"].get("preset") == (p.get("music") or {}).get("preset") and fp["music"].get("seed") == (p.get("music") or {}).get("seed"):
            warns.append("Same music preset and seed as an earlier post. Change the seed (and ideally the preset or key).")
    if past and fp["music"].get("preset") == (past[-1].get("music") or {}).get("preset"):
        warns.append("Music preset repeats the most recent post. Prefer a different preset.")
    new = [t for t in fp["techniques"] if t not in used_tech]
    if entries(brand) and not new:
        warns.append("No new technique declared in meta.newTechniques (or all were used before). Add at least one genuinely new idea.")
    return {"warnings": sorted(set(warns)), "new_techniques": new, "compared_with": len(past)}


def learnings(brand: str) -> str:
    p = BRANDS / brand / "LEARNINGS.md"
    return p.read_text(encoding="utf-8") if p.exists() else ""


def summary(brand: str, n=8) -> str:
    lines = []
    for e in entries(brand)[-n:]:
        fp = e.get("fingerprint", {})
        sc = e.get("scores", {})
        avg = round(sum(sc.values()) / len(sc), 1) if sc else "-"
        lines.append(f"- {e.get('date')} · {e.get('project')} · hook “{fp.get('hook','')}” · music {fp.get('music',{}).get('preset')}/{fp.get('music',{}).get('seed')} · avg score {avg} · feedback: {e.get('feedback','-')}")
    return "\n".join(lines) or "(no entries yet)"
