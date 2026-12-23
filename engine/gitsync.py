"""Sync this folder with GitHub safely (Studio ↓ Sync / ↑ Send to cloud, or `python -m engine sync`).

The cloud and this PC both write the same small JSON files (post results in manifest.json, statuses in plan.json).
When both changed one file, git stops with a conflict. Here such JSON conflicts are merged field by field instead:
your edits and approvals win, and results/posting logs from both sides are kept.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .util import ROOT

DIRS = ("weeks", "projects", "packages", "packs", "brands")
LOGS = {"published", "results", "history", "hosted"}          # written by the cloud: merge both sides


def git(*args, check=True, timeout=180) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    out = (r.stdout + r.stderr).strip()
    if check and r.returncode: raise RuntimeError(out[-1500:] or f"git {' '.join(args)} failed")
    return out


def _newer(a, b):
    """Pick the better of two log entries: a successful post beats a failure, otherwise the later one."""
    if not isinstance(a, dict) or not isinstance(b, dict): return b if b is not None else a
    if not any(k in a or k in b for k in ("ok", "at")): return {**b, **a}
    if bool(a.get("ok")) != bool(b.get("ok")): return a if a.get("ok") else b
    return a if str(a.get("at", "")) >= str(b.get("at", "")) else b


def merge(base, cloud, mine):
    """JSON merge after a conflict: my (local) edits win, logs from both sides are kept."""
    base = base if base is not None else {}
    if isinstance(cloud, dict) and isinstance(mine, dict):
        out = {}
        for k in set(cloud) | set(mine):
            if k not in mine: out[k] = cloud[k]; continue
            if k not in cloud: out[k] = mine[k]; continue
            c, m, b = cloud[k], mine[k], base.get(k) if isinstance(base, dict) else None
            if k in ("published", "results", "history") and isinstance(c, dict) and isinstance(m, dict):
                out[k] = {kk: (_newer(c[kk], m[kk]) if kk in c and kk in m else c.get(kk, m.get(kk))) for kk in set(c) | set(m)}
            elif k == "hosted": out[k] = _newer(c, m)
            elif m == b: out[k] = c                     # I didn't change it: take the cloud's value
            elif c == b: out[k] = m
            else: out[k] = merge(b, c, m)
        return out
    if isinstance(cloud, list) and isinstance(mine, list) and all(isinstance(x, dict) and "id" in x for x in cloud + mine):
        bmap = {x["id"]: x for x in base if isinstance(x, dict) and "id" in x} if isinstance(base, list) else {}
        cmap = {x["id"]: x for x in cloud}
        out = [merge(bmap.get(x["id"]), cmap[x["id"]], x) if x["id"] in cmap else x for x in mine]
        ids = {x["id"] for x in mine}
        return out + [x for x in cloud if x["id"] not in ids and x["id"] not in bmap]
    return mine if mine != base else cloud


def _resolve_conflicts() -> list[str]:
    """During a rebase :2 is the cloud's version and :3 this PC's; during a merge it is the other way round."""
    cloud_at, mine_at = (2, 3) if _rebasing() else (3, 2)
    files = [f for f in git("diff", "--name-only", "--diff-filter=U", check=False).splitlines() if f.strip()]
    done, left = [], []
    for f in files:
        if f.startswith("weeks/") and f.endswith(".md"): git("checkout", "--ours", "--", f, check=False); git("add", "--", f); done.append(f); continue
        if not f.endswith(".json"): left.append(f); continue
        show = lambda stage: git("show", f":{stage}:{f}", check=False)
        try:
            cloud, mine = json.loads(show(cloud_at) or "{}"), json.loads(show(mine_at) or "{}")
            try: base = json.loads(show(1) or "{}")
            except Exception: base = {}
        except Exception:
            left.append(f); continue
        (ROOT / f).write_text(json.dumps(merge(base, cloud, mine), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        git("add", "--", f); done.append(f)
    if left: raise RuntimeError("These files changed on both sides and need a person to choose: " + ", ".join(left))
    return done


def _rebasing() -> bool:
    g = ROOT / ".git"
    return (g / "rebase-merge").exists() or (g / "rebase-apply").exists()


def _finish_rebase(log) -> None:
    for _ in range(50):
        if not _rebasing(): return
        merged = _resolve_conflicts()
        if merged: log("merged: " + ", ".join(merged))
        r = subprocess.run(["git", "-c", "core.editor=true", "rebase", "--continue"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode and not _rebasing(): raise RuntimeError((r.stdout + r.stderr)[-800:])
    if _rebasing(): raise RuntimeError("Sync got stuck. Run: git rebase --abort   then try again.")


def _merging() -> bool:
    return (ROOT / ".git" / "MERGE_HEAD").exists()


def _finish_merge(log) -> None:
    try: merged = _resolve_conflicts()
    except Exception:
        git("merge", "--abort", check=False); raise      # leave the folder exactly as it was
    if merged: log("merged: " + ", ".join(merged))
    git("commit", "--no-edit")


def commit(msg: str) -> None:
    git("add", "-A", *[d for d in DIRS if (ROOT / d).exists()])
    git("commit", "-m", msg, check=False)


def unsent() -> list[str]:
    """Packages with approvals or edits that GitHub doesn't have yet (the cloud can't post those)."""
    if not (ROOT / ".git").exists(): return []
    out = set(git("diff", "--name-only", "HEAD", "--", "packages", check=False).splitlines()) | set(git("ls-files", "--others", "--exclude-standard", "--", "packages", check=False).splitlines())
    out |= set(git("diff", "--name-only", "@{upstream}...HEAD", "--", "packages", check=False).splitlines())
    return sorted({p.split("/")[1] for p in out if p.startswith("packages/") and p.endswith("manifest.json")})


def pull(log=print) -> str:
    if not (ROOT / ".git").exists(): raise RuntimeError("This folder isn't linked to GitHub yet. See AUTOPILOT.md, step 1.")
    if _rebasing(): _finish_rebase(log)
    if _merging(): _finish_merge(log)
    repair(log)
    commit("Studio: local changes")
    # Merge, never rebase: a rebase first puts every GitHub file back on disk, which fails on Windows for files in use.
    git("fetch", "origin", timeout=300)
    r = subprocess.run(["git", "merge", "--no-edit", "@{upstream}"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    out = (r.stdout + r.stderr).strip()
    if r.returncode:
        if not _merging(): raise RuntimeError(out[-1500:])
        _finish_merge(log)
    return out or "up to date"


def push(log=print) -> str:
    pull(log)
    return git("push") or "sent"


def check_json(log=print) -> list[str]:
    """Find JSON files broken by leftover conflict marks (<<<<<<<) and report them."""
    bad = []
    for d in DIRS:
        for f in (ROOT / d).rglob("*.json") if (ROOT / d).exists() else []:
            try: json.loads(f.read_text(encoding="utf-8"))
            except Exception: bad.append(str(f.relative_to(ROOT)))
    return bad


def _split_markers(text: str) -> tuple[str, str, str]:
    """Undo git conflict marks left inside a file: returns (first side, base if any, second side)."""
    a, base, b, mode = [], [], [], None
    for line in text.splitlines(keepends=True):
        if line.startswith("<<<<<<< "): mode = "a"; continue
        if line.startswith("||||||| ") and mode: mode = "base"; continue
        if line.startswith("=======") and mode: mode = "b"; continue
        if line.startswith(">>>>>>> ") and mode: mode = None; continue
        if mode is None: a.append(line); b.append(line); base.append(line)
        elif mode == "a": a.append(line)
        elif mode == "b": b.append(line)
        else: base.append(line)
    return "".join(a), "".join(base), "".join(b)


def repair(log=print) -> list[str]:
    """Fix JSON files that contain leftover conflict marks (<<<<<<< ======= >>>>>>>): both sides are merged field by field
    (the second side, usually this PC's change, wins; results and posting logs from both are kept)."""
    fixed, failed = [], []
    for d in DIRS:
        for f in (ROOT / d).rglob("*.json") if (ROOT / d).exists() else []:
            txt = f.read_text(encoding="utf-8", errors="replace")
            if "<<<<<<< " not in txt: continue
            first, base, second = _split_markers(txt)
            try:
                A, B = json.loads(first), json.loads(second)
                try: BASE = json.loads(base)
                except Exception: BASE = None
                f.write_text(json.dumps(merge(BASE, A, B), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                fixed.append(str(f.relative_to(ROOT)))
            except Exception as ex:
                failed.append(f"{f.relative_to(ROOT)} ({ex})")
    if fixed: log("repaired: " + ", ".join(fixed))
    if failed: log("could not repair: " + ", ".join(failed))
    return fixed
