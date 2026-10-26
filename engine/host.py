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


def host(pkg: Path) -> str:
    m = load(pkg / "manifest.json")
    token = os.environ.get("VERCEL_TOKEN")
    if not token or not os.environ.get("VERCEL_ORG_ID") or not os.environ.get("VERCEL_PROJECT_ID"):
        raise SystemExit("Hosting needs VERCEL_TOKEN, VERCEL_ORG_ID and VERCEL_PROJECT_ID (Studio → Settings).")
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
