"""Keep secrets out of logs, error messages and committed files.

`redact(text)` hides tokens; `scrub_manifests()` cleans files written by older versions; `clean_env()` removes the line
breaks and quotes that slip into secrets when they are pasted into GitHub (they make every request fail).
"""
from __future__ import annotations

import json
import os
import re

SECRET_HINT = re.compile(r"(TOKEN|SECRET|API_KEY|_KEY|PASSWORD)", re.I)
PATTERNS = [re.compile(p) for p in (
    r"(?<=Bearer )[A-Za-z0-9._~+/=\\-]{16,}(?:\\[nr])*", r"(?<=access_token=)[^&\s'\"]{12,}", r"\bAQ[A-Za-z0-9_-]{60,}", r"\bEAA[A-Za-z0-9]{30,}",
    r"\bsk-[A-Za-z0-9_-]{20,}", r"\bgh[pousr]_[A-Za-z0-9]{30,}", r"\bgithub_pat_[A-Za-z0-9_]{30,}", r"\bAIza[A-Za-z0-9_-]{30,}", r"\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}")]
HIDDEN = "[hidden]"


def clean_env():
    for k, v in list(os.environ.items()):
        if (SECRET_HINT.search(k) or k.startswith(("META_", "R2_", "LINKEDIN_", "SUPABASE_", "VERCEL_"))) and v != v.strip().strip("\"'"):
            os.environ[k] = v.strip().strip("\"'").strip()


def redact(text) -> str:
    s = str(text)
    for k, v in os.environ.items():
        if SECRET_HINT.search(k) and v and len(v.strip()) >= 12: s = s.replace(v.strip(), HIDDEN)
    for p in PATTERNS: s = p.sub(HIDDEN, s)
    return s


def scrub_manifests(log=print) -> int:
    from .util import PACKAGES
    n = 0
    for mf in PACKAGES.glob("*/manifest.json"):
        t = mf.read_text(encoding="utf-8"); new = t
        for p in PATTERNS: new = p.sub(HIDDEN, new)
        if new != t:
            json.loads(new); mf.write_text(new, encoding="utf-8"); n += 1; log(f"removed a saved token from {mf.parent.name}")
    return n
