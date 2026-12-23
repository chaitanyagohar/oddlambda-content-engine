"""Shared paths and helpers."""
from __future__ import annotations

import datetime as _dt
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

def _find_tool(name: str) -> str:
    """Find ffmpeg/ffprobe on PATH, or where winget / common installers put them on Windows (works without a restart)."""
    hit = shutil.which(name)
    if hit: return hit
    import glob, os
    la = os.environ.get("LOCALAPPDATA", ""); pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    wg = [os.path.join(la, "Microsoft", "WinGet"), os.path.join(pf, "WinGet")]          # per-user and machine-wide winget
    pats = [p for w in wg for p in (os.path.join(w, "Links", name + ".exe"),
                                    os.path.join(w, "Packages", "*FFmpeg*", "**", "bin", name + ".exe"))] + [
            os.path.join(pf, "FFmpeg", "**", "bin", name + ".exe"),
            os.path.join(pf, "ffmpeg", "bin", name + ".exe"), os.path.join("C:\\", "ffmpeg", "bin", name + ".exe"),
            os.path.join(os.environ.get("ChocolateyInstall", r"C:\ProgramData\chocolatey"), "bin", name + ".exe")]
    for pat in pats:
        found = sorted(glob.glob(pat, recursive=True))
        if found:
            os.environ["PATH"] = os.path.dirname(found[-1]) + os.pathsep + os.environ.get("PATH", "")
            return found[-1]
    # Last resort: the static-ffmpeg package (pip) downloads ffmpeg + ffprobe once into the virtual environment
    try:
        import static_ffmpeg
        static_ffmpeg.add_paths(weak=False)
        hit = shutil.which(name)
        if hit: return hit
    except Exception as ex:
        print(f"Could not set up {name} automatically ({ex}). Install it: winget install --id Gyan.FFmpeg -e")
    return name


FFMPEG = _find_tool("ffmpeg")
FFPROBE = _find_tool("ffprobe")


def load(p: Path | str):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def save(p: Path | str, data, indent=2):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(data, indent=indent, ensure_ascii=False), encoding="utf-8")


IST = _dt.timezone(_dt.timedelta(hours=5, minutes=30))


def now_ist() -> "_dt.datetime":
    """India time without an offset: every saved time uses it, on this PC and in the cloud (which runs on UTC)."""
    return _dt.datetime.now(IST).replace(tzinfo=None)


def stamp(spec: str = "seconds") -> str:
    return now_ist().isoformat(timespec=spec)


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


KINDS = ("client", "showcase", "insight", "promo", "audit", "testimonial", "talk")


def project_kind(project: dict) -> str:
    """client = a site OddLambda built · showcase = a great site by someone else, framed as inspiration ·
    insight = tech / web / AI news and education (no single site)."""
    k = project.get("kind", "client")
    return "client" if k in ("website", "client", "") else k


def resolve_storyboard(pdir: Path, sb: dict) -> dict:
    """Merge brand defaults <- project style <- storyboard, and attach brand assets."""
    project = load(pdir / "project.json")
    brand, _ = brand_for(project)
    kind = project_kind(project)
    base = deep_merge(brand.get("defaults", {}), brand.get("kinds", {}).get(kind, {}).get("defaults", {}))
    base = deep_merge(base, project.get("style", {}))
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
