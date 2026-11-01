"""Put a package online (Vercel) so Instagram can fetch its media by URL, and so offer landing pages are live.

Needs VERCEL_TOKEN, VERCEL_ORG_ID, VERCEL_PROJECT_ID (a project such as `oddlambda-social` with Deployment Protection
turned off), and Node.js (for `npx vercel`). Optionally VERCEL_PUBLIC_URL = the project's production domain.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import shutil
import subprocess
from pathlib import Path

from .util import load, save


R2_KEYS = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET", "R2_PUBLIC_URL")
TYPES = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".pdf": "application/pdf", ".html": "text/html; charset=utf-8",
         ".json": "application/json", ".srt": "text/plain; charset=utf-8", ".txt": "text/plain; charset=utf-8", ".md": "text/markdown; charset=utf-8", ".css": "text/css", ".js": "text/javascript"}


def r2_ready() -> bool:
    return all(os.environ.get(k) for k in R2_KEYS)


def host_r2(pkg: Path) -> str:
    """Upload the package folder to a Cloudflare R2 bucket (public URL). Free tier: 10 GB, no download fees."""
    import boto3
    from botocore.config import Config
    s3 = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                      aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                      region_name="auto", config=Config(signature_version="s3v4", retries={"max_attempts": 5}))
    bucket = os.environ["R2_BUCKET"]; prefix = f"packages/{pkg.name}"
    existing = {}
    try:
        for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix + "/"):
            for o in page.get("Contents", []): existing[o["Key"]] = o["Size"]
    except Exception:
        pass
    n = 0
    for f in sorted(pkg.rglob("*")):
        if not f.is_file() or f.name in ("manifest.json",) or f.suffix == ".wav": continue
        key = f"{prefix}/{f.relative_to(pkg).as_posix()}"
        if existing.get(key) == f.stat().st_size and f.suffix not in (".html",): continue
        s3.upload_file(str(f), bucket, key, ExtraArgs={"ContentType": TYPES.get(f.suffix.lower(), "application/octet-stream"), "CacheControl": "public, max-age=86400"})
        n += 1
    # R2 has no "index.html for folders": /packages/<name> and /packages/<name>/ would be 404. Small redirect pages fix
    # both forms (keeping ?src=… for landing links), for the package and every sub-folder with an index.html.
    for idx in sorted(pkg.rglob("index.html")):
        rel = idx.parent.relative_to(pkg).as_posix()
        folder = prefix + ("" if rel == "." else "/" + rel)
        leaf = folder.rsplit("/", 1)[-1]
        for key, target in ((folder, f"{leaf}/index.html"), (folder + "/", "index.html")):
            page = (f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url={target}">'
                    f'<script>location.replace("{target}"+location.search+location.hash)</script><a href="{target}">Open</a>')
            s3.put_object(Bucket=bucket, Key=key, Body=page.encode(), ContentType="text/html; charset=utf-8", CacheControl="public, max-age=300")
    url = os.environ["R2_PUBLIC_URL"].rstrip("/") + "/" + prefix
    m = load(pkg / "manifest.json")
    m["hosted"] = {"url": url, "provider": "r2", "at": dt.datetime.now().isoformat(timespec="seconds"), "uploaded": n}
    save(pkg / "manifest.json", m)
    return url


def host(pkg: Path) -> str:
    if r2_ready(): return host_r2(pkg)
    m = load(pkg / "manifest.json")
    token = os.environ.get("VERCEL_TOKEN")
    if not token or not os.environ.get("VERCEL_ORG_ID") or not os.environ.get("VERCEL_PROJECT_ID"):
        raise SystemExit("Hosting needs Cloudflare R2 (R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET, R2_PUBLIC_URL) or Vercel (VERCEL_TOKEN, VERCEL_ORG_ID, VERCEL_PROJECT_ID) in Studio → Settings.")
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx: raise SystemExit("Node.js is needed for hosting (install from nodejs.org, then reopen the terminal).")
    (pkg / "vercel.json").write_text('{"cleanUrls": true, "headers": [{"source": "/(.*)", "headers": [{"key": "Access-Control-Allow-Origin", "value": "*"}]}]}', encoding="utf-8")
    r = subprocess.run([npx, "--yes", "vercel@latest", "deploy", str(pkg), "--prod", "--yes", "--token", token],
                       capture_output=True, text=True, env=os.environ.copy(), timeout=900)
    out = (r.stdout or "") + "\n" + (r.stderr or "")
    urls = re.findall(r"https://[a-zA-Z0-9.-]+\.vercel\.app", out)
    if r.returncode != 0 or not urls:
        raise RuntimeError("Vercel deploy failed:\n" + out[-2000:])
    url = (os.environ.get("VERCEL_PUBLIC_URL") or urls[-1]).rstrip("/")
    m["hosted"] = {"url": url, "deployment": urls[-1], "at": dt.datetime.now().isoformat(timespec="seconds")}
    save(pkg / "manifest.json", m)
    return url
