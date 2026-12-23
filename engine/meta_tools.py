"""Meta helpers: find your Page / Instagram IDs and a non-expiring Page token, test the connection, pull results."""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

import requests

from . import ledger
from .safe import redact
from .util import BRANDS, PACKAGES, load, now_ist, save, stamp


def _v():
    return os.environ.get("META_GRAPH_VERSION", "v26.0")


def _get(path, token, **params):
    params["access_token"] = token
    r = requests.get(f"https://graph.facebook.com/{_v()}/{path.lstrip('/')}", params=params, timeout=60)
    j = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in j: raise RuntimeError(j.get("error", {}).get("message", str(j)))
    return j


def discover(user_token: str, app_id: str = "", app_secret: str = "") -> dict:
    """From a user token: (optionally) extend it to long-lived, then list Pages with their Page tokens and linked Instagram accounts.
    Page tokens obtained from a long-lived user token do not expire."""
    token, extended = user_token, False
    if app_id and app_secret:
        r = requests.get(f"https://graph.facebook.com/{_v()}/oauth/access_token", params={"grant_type": "fb_exchange_token", "client_id": app_id, "client_secret": app_secret, "fb_exchange_token": user_token}, timeout=60).json()
        if "access_token" in r: token, extended = r["access_token"], True
        elif "error" in r: raise RuntimeError(r["error"].get("message"))
    pages = _get("me/accounts", token, fields="id,name,access_token,instagram_business_account{id,username}").get("data", [])
    return {"extended": extended, "pages": [{"id": p["id"], "name": p["name"], "page_token": p.get("access_token"),
                                             "ig_user_id": (p.get("instagram_business_account") or {}).get("id"),
                                             "ig_username": (p.get("instagram_business_account") or {}).get("username")} for p in pages]}


def test() -> dict:
    out = {"ok": False, "checks": []}
    tok, page, ig = os.environ.get("META_PAGE_TOKEN"), os.environ.get("META_PAGE_ID"), os.environ.get("META_IG_USER_ID")
    def chk(name, fn):
        try: res = fn(); out["checks"].append({"name": name, "ok": True, "detail": res}); return res
        except Exception as ex: out["checks"].append({"name": name, "ok": False, "detail": str(ex)}); return None
    if not tok: out["checks"].append({"name": "Page token", "ok": False, "detail": "META_PAGE_TOKEN is empty"}); return out
    chk("Facebook Page", lambda: _get(page or "me", tok, fields="id,name"))
    if ig:
        chk("Instagram account", lambda: _get(ig, tok, fields="id,username,followers_count,media_count"))
        chk("Instagram posting quota", lambda: _get(f"{ig}/content_publishing_limit", tok, fields="config,quota_usage"))
    aid, sec = os.environ.get("META_APP_ID"), os.environ.get("META_APP_SECRET")
    if aid and sec:
        def dbg():
            d = _get("debug_token", f"{aid}|{sec}", input_token=tok).get("data", {})
            exp = d.get("expires_at", 0)
            return {"valid": d.get("is_valid"), "expires": "never" if not exp else dt.datetime.fromtimestamp(exp).isoformat(), "scopes": d.get("scopes", [])}
        chk("Token health", dbg)
    out["ok"] = all(c["ok"] for c in out["checks"])
    return out


REEL_SETS = [["reach", "views", "likes", "comments", "shares", "saved", "reposts", "total_interactions", "ig_reels_avg_watch_time", "reels_skip_rate"],
             ["reach", "views", "likes", "comments", "shares", "saved", "total_interactions", "ig_reels_avg_watch_time"], ["reach", "likes", "comments", "shares", "saved"], ["reach"]]
IG_SETS = [["reach", "likes", "comments", "shares", "saved", "reposts", "total_interactions", "views", "follows", "profile_visits"],
           ["reach", "likes", "comments", "shares", "saved", "total_interactions", "views"], ["reach", "likes", "comments", "shares", "saved"], ["reach"]]


def ig_metrics(media_id: str, tok: str, reel: bool) -> dict:
    """All numbers Instagram gives for one post. Falls back to shorter lists when a metric isn't available."""
    for metrics in REEL_SETS if reel else IG_SETS:
        try: rows = _get(f"{media_id}/insights", tok, metric=",".join(metrics)).get("data", [])
        except Exception: continue
        out = {}
        for r in rows:
            v = (r.get("values") or [{}])[0].get("value")
            out[r["name"]] = v if v is not None else (r.get("total_value") or {}).get("value", 0)
        return out
    return {}


ACCOUNT = BRANDS / "oddlambda" / "account.json"


def account_refresh(limit: int = 40) -> dict:
    """Followers over time, and the latest posts on the page with their numbers (also the ones posted by hand)."""
    tok, ig = os.environ.get("META_PAGE_TOKEN"), os.environ.get("META_IG_USER_ID")
    acc = load(ACCOUNT) if ACCOUNT.exists() else {"followers": {}, "posts": []}
    if not tok or not ig: return acc
    me = _get(ig, tok, fields="username,followers_count,media_count")
    acc["username"] = me.get("username"); acc["media_count"] = me.get("media_count")
    acc["followers"][stamp()[:10]] = me.get("followers_count")
    posts = []
    for x in _get(f"{ig}/media", tok, fields="id,caption,media_type,media_product_type,timestamp,permalink,like_count,comments_count", limit=limit).get("data", []):
        t = dt.datetime.strptime(x["timestamp"], "%Y-%m-%dT%H:%M:%S%z").astimezone(dt.timezone(dt.timedelta(hours=5, minutes=30)))
        reel = x.get("media_product_type") == "REELS"
        posts.append({"id": x["id"], "at": t.replace(tzinfo=None).isoformat(timespec="minutes"), "kind": "reel" if reel else {"CAROUSEL_ALBUM": "carousel", "IMAGE": "image"}.get(x.get("media_type"), "video"),
                      "permalink": x.get("permalink"), "caption": (x.get("caption") or "")[:600], **{"likes": x.get("like_count"), "comments": x.get("comments_count"), **ig_metrics(x["id"], tok, reel)}})
    acc["posts"] = posts; acc["updated"] = stamp("minutes"); save(ACCOUNT, acc)
    return acc


def insights(pkg: Path) -> dict:
    """Pull results for every published item of a package into manifest.results and the ledger."""
    tok = os.environ.get("META_PAGE_TOKEN"); m = load(pkg / "manifest.json"); res = m.setdefault("results", {})
    for item_id, pub in (m.get("published") or {}).items():
        if not pub.get("ok"): continue
        r = pub.get("result"); ids = []
        if isinstance(r, dict): ids = [r.get("id") or r.get("video_id")]
        elif isinstance(r, list): ids = [x.get("id") or x.get("video_id") for x in r if isinstance(x, dict)]
        vals = {}
        for mid in [i for i in ids if i]:
            if item_id.startswith("ig-") and "stories" not in item_id:
                kind = next((x.get("kind") for x in m.get("items", []) if x["id"] == item_id), "")
                for k, v in ig_metrics(mid, tok, kind == "reel").items(): vals[k] = v
            elif item_id == "fb-reel":
                try:
                    for row in _get(f"{mid}/video_insights", tok).get("data", []):
                        if row.get("name") in ("blue_reels_play_count", "post_impressions_unique", "post_video_social_actions", "post_video_avg_time_watched"):
                            vals[row["name"]] = row.get("values", [{}])[0].get("value")
                except Exception as ex: vals["error"] = redact(ex)
        # still live? (Instagram can remove a post after publishing it)
        if item_id.startswith("ig-") and "stories" not in item_id and ids:      # stories vanish after 24 h by design
            try: _get(ids[0], tok, fields="id"); pub.pop("removed", None); pub.pop("missing", None)
            except Exception as ex:          # one bad answer isn't proof: call it removed only after two checks on different days
                if "does not exist" in str(ex):
                    first = pub.setdefault("missing", stamp("minutes"))
                    if first[:10] != stamp()[:10]: pub["removed"] = stamp("minutes"); vals["removed"] = True
        if vals:
            res[item_id] = dict(vals, at=stamp("minutes"))
            # keep snapshots at 24 h, 3 days and 7 days after posting, for fair comparisons
            try:
                age = (now_ist() - dt.datetime.fromisoformat(pub.get("at", "")[:19])).total_seconds() / 3600
                hist = m.setdefault("history", {}).setdefault(item_id, {})
                for label, hrs in (("24h", 24), ("3d", 72), ("7d", 168)):
                    if age >= hrs and label not in hist: hist[label] = dict(vals, age_h=round(age))
            except ValueError:
                pass
    save(pkg / "manifest.json", m)
    # mirror into the ledger so planning sees real numbers
    entries = ledger.entries("oddlambda")
    for e in entries:
        if e.get("package") == pkg.name: e["results"] = res
    save(ledger.path("oddlambda"), entries)
    return res


def insights_all() -> dict:
    """Refresh every post of the last 60 days (older numbers no longer move) and the account itself."""
    old = (now_ist() - dt.timedelta(days=60)).isoformat(); out = {}
    for p in sorted(PACKAGES.glob("*")):
        try:
            pub = load(p / "manifest.json").get("published") or {}
            if any(v.get("ok") and str(v.get("at", "")) > old for v in pub.values()): out[p.name] = insights(p)
        except Exception as ex: out[p.name] = {"error": redact(ex)}
    try: account_refresh()
    except Exception as ex: out["account"] = {"error": redact(ex)}
    return out
