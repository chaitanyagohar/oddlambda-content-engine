"""Creative mode A: hand a project to Claude in a chat (no API cost) and import what comes back.

bundle(): projects/<slug>/build/claude-bundle-<slug>.zip  with project.json, captures (jpg), audit, current files,
          the planning brief and PROMPT.md (what to paste in the chat).
import_(): accepts a .zip or .json files from Claude and writes the allowed files (with backups).
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

from .ai import ALLOWED, apply
from .util import ROOT, load, project_kind


def bundle(pdir: Path) -> Path:
    pj = load(pdir / "project.json"); slug = pdir.name; kind = project_kind(pj)
    out = pdir / "build" / f"claude-bundle-{slug}.zip"; out.parent.mkdir(parents=True, exist_ok=True)
    brief = subprocess.run([sys.executable, "-m", "engine", "brief", slug], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", errors="replace").stdout
    prompt = f"""# For Claude

Use the **oddlambda-social** skill. This bundle is the OddLambda project **{pj.get('name')}** (type: **{kind}**).
Everything you need is inside: project.json, captures/ (screenshots, contact sheets, site text), the planning brief (recent posts, learnings, rubric) and any current storyboard files.

Please plan this package following the skill and the playbook, run your full quality process, and send me back a zip named
`claude-files-{slug}.zip` containing: reel.json, reel-short.json, covers.json, carousel.json, stories.json, content.json
(and project.json only if you changed facts/sources/style). Image paths must match the files in captures/ and assets/.
If I ask for a voice-over, add a spoken `vo` line to each scene (see SCENES.md: voice-over). For reach, consider a hook test (`hooks` on reel-short.json) and the formats in PLAYBOOK §11.
{"Real posts and articles I grabbed are listed in assets/media.json: show them with the `post` scene (image, source = credit, date). Only these; never mock up a post." if (pdir / "assets" / "media.json").exists() else ""}
"""
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("PROMPT.md", prompt); z.writestr("brief.txt", brief)
        z.write(pdir / "project.json", "project.json")
        for f in pdir.glob("*.json"):
            if ALLOWED.match(f.name): z.write(f, f.name)
        for sub in ("captures", "assets"):
            d = pdir / sub
            if d.exists():
                for f in d.iterdir():
                    if f.is_file() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".json", ".webp") and not f.name.startswith("_"): z.write(f, f"{sub}/{f.name}")
    return out


def import_(pdir: Path, uploads: list[tuple[str, bytes]]) -> list[str]:
    files, project = {}, {}
    def take(name, data):
        name = Path(name).name
        if name == "project.json":
            project.update(json.loads(data.decode("utf-8")))
        elif ALLOWED.match(name):
            files[name] = json.loads(data.decode("utf-8"))
    for name, data in uploads:
        if name.lower().endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for n in z.namelist():
                    if n.endswith(".json"): take(n, z.read(n))
        elif name.endswith(".json"):
            take(name, data)
    if not files and not project: raise ValueError("No storyboard or caption files found in the upload.")
    if project.get("slug") and project["slug"] != pdir.name:
        raise ValueError(f"These files are for the project '{project['slug']}', not '{pdir.name}'. Open that project and import there.")
    # every image/video the storyboards use must exist in this project
    import re as _re
    used = set(_re.findall(r'"((?:captures|assets)/[^"]+)"', json.dumps(files)))
    missing = sorted(u for u in used if not (pdir / u).exists())
    if used and len(missing) > len(used) / 2:
        raise ValueError(f"{len(missing)} of {len(used)} images these files use aren't in '{pdir.name}' (e.g. {missing[0]}). "
                         "Are you importing into the right project? If so, capture the site again first.")
    written = apply(pdir, {"files": files, "project": {k: v for k, v in project.items() if k in ("facts", "sources", "style", "meta", "showcase", "topic")}})
    if missing: written.append("WARNING missing images: " + ", ".join(missing[:5]))
    return written
