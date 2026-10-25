"""Shared paths and helpers."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / "runtime"
BRANDS = ROOT / "brands"
PROJECTS = ROOT / "projects"
PACKAGES = ROOT / "packages"

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"


def load(p: Path | str):
    return json.loads(Path(p).read_text())


def save(p: Path | str, data, indent=2):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(data, indent=indent, ensure_ascii=False))


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def project_dir(slug_or_path: str) -> Path:
    p = Path(slug_or_path)
    if p.exists():
        return p.resolve()
    return (PROJECTS / slug_or_path).resolve()


def deep_merge(a: dict, b: dict) -> dict:
    """b overrides a (recursively for dicts)."""
    out = dict(a)
    for k, v in (b or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def brand_for(project: dict) -> tuple[dict, Path]:
    name = project.get("brand", "oddlambda")
    bdir = BRANDS / name
    brand = load(bdir / "brand.json")
    return brand, bdir


def resolve_storyboard(pdir: Path, sb: dict) -> dict:
    """Merge brand defaults <- project style <- storyboard, and attach brand assets."""
    project = load(pdir / "project.json")
    brand, _ = brand_for(project)
    base = deep_merge(brand.get("defaults", {}), project.get("style", {}))
    merged = deep_merge(base, sb)
    merged["brand"] = deep_merge(brand.get("assets", {}), merged.get("brand", {}))
    merged["brand"].setdefault("name", brand.get("name", ""))
    return merged


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, **kw)


def probe(path: Path) -> dict:
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries",
                          "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)
