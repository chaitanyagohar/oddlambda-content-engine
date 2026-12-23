"""Local settings and secrets in `.env` at the repo root (never committed; listed in .gitignore).

Keys: META_PAGE_ID, META_PAGE_TOKEN, META_IG_USER_ID, META_GRAPH_VERSION, META_APP_ID, META_APP_SECRET,
      VERCEL_TOKEN, VERCEL_ORG_ID, VERCEL_PROJECT_ID, ANTHROPIC_API_KEY, CLAUDE_MODEL, WHATSAPP_NUMBER, STUDIO_PORT
"""
from __future__ import annotations

import os
from pathlib import Path

from .util import BRANDS, ROOT, load, save

ENV = ROOT / ".env"
SECRET = {"META_PAGE_TOKEN", "META_APP_SECRET", "VERCEL_TOKEN", "ANTHROPIC_API_KEY", "GOOGLE_TTS_KEY", "AZURE_SPEECH_KEY", "ELEVENLABS_API_KEY", "LINKEDIN_CLIENT_SECRET", "LINKEDIN_TOKEN", "R2_SECRET_ACCESS_KEY", "SUPABASE_SERVICE_ROLE_KEY", "GEMINI_API_KEY", "GOOGLE_PLACES_API_KEY"}
KEYS = ["META_PAGE_ID", "META_PAGE_TOKEN", "META_IG_USER_ID", "META_GRAPH_VERSION", "META_APP_ID", "META_APP_SECRET",
        "VERCEL_TOKEN", "VERCEL_ORG_ID", "VERCEL_PROJECT_ID", "ANTHROPIC_API_KEY", "CLAUDE_MODEL", "WHATSAPP_NUMBER", "STUDIO_PORT", "AUTO_POST",
        "VOICE_PROVIDER", "VOICE_NAME", "VOICE_LANG", "VOICE_RATE", "GOOGLE_TTS_KEY", "AZURE_SPEECH_KEY", "AZURE_SPEECH_REGION", "ELEVENLABS_API_KEY", "TRANSCRIBE_MODEL",
        "LINKEDIN_CLIENT_ID", "LINKEDIN_CLIENT_SECRET", "LINKEDIN_TOKEN", "LINKEDIN_PERSON", "LINKEDIN_ORG_ID", "LINKEDIN_TOKEN_EXPIRES", "LINKEDIN_NAME", "LINKEDIN_VERSION", "TRENDS_HOUR", "VOICE_MONTHLY_LIMIT",
        "R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET", "R2_PUBLIC_URL", "MAX_POSTS_PER_RUN", "AUTOPILOT_CLOUD", "AUTOPILOT_BRAIN", "AUTOPILOT_PARALLEL", "CAPTURE_GPU",
        "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_ANON_KEY", "GEMINI_API_KEY", "GEMINI_MODEL", "GOOGLE_PLACES_API_KEY", "PROSPECT_VIDEOS", "OUTREACH_SENDER_NAME"]


def read() -> dict:
    vals = {}
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line: continue
            k, v = line.split("=", 1); vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def load_env():
    """Put .env values into os.environ (real environment variables win)."""
    for k, v in read().items():
        os.environ.setdefault(k, v)
    # after an update replaced brand.json, put the saved WhatsApp number back into the brand kit
    num = os.environ.get("WHATSAPP_NUMBER", "")
    try:
        bj = BRANDS / "oddlambda" / "brand.json"; b = load(bj)
        if num and (b.get("contact") or {}).get("whatsapp") != num:
            digits = "".join(ch for ch in num if ch.isdigit())
            b.setdefault("contact", {}).update({"whatsapp": num, "wa_link": f"https://wa.me/{digits}" if digits else ""}); save(bj, b)
    except Exception:
        pass


def write(updates: dict):
    vals = read()
    for k, v in updates.items():
        if v is None: continue
        if v == "": vals.pop(k, None)
        else: vals[k] = str(v)
        os.environ[k] = str(v) if v else os.environ.get(k, "")
        if v == "": os.environ.pop(k, None)
    ENV.write_text("# OddLambda Studio settings. Keep this file private; it is not committed.\n" + "".join(f"{k}={vals[k]}\n" for k in sorted(vals)), encoding="utf-8")
    gi = ROOT / ".gitignore"
    if gi.exists() and ".env" not in gi.read_text(encoding="utf-8"): gi.write_text(gi.read_text(encoding="utf-8") + "\n.env\n", encoding="utf-8")
    # mirror the WhatsApp number into the brand kit so templates and scenes can use it
    if "WHATSAPP_NUMBER" in updates:
        bj = BRANDS / "oddlambda" / "brand.json"; b = load(bj)
        num = updates["WHATSAPP_NUMBER"] or ""
        digits = "".join(ch for ch in num if ch.isdigit())
        b.setdefault("contact", {}).update({"whatsapp": num, "wa_link": f"https://wa.me/{digits}" if digits else ""})
        save(bj, b)


def public() -> dict:
    """Settings safe to show in the UI: secrets masked."""
    vals = read(); out = {}
    for k in KEYS:
        v = vals.get(k, "")
        out[k] = ("••••" + v[-4:]) if (k in SECRET and v) else v
    return out


from .safe import clean_env
clean_env()
load_env()
clean_env()
