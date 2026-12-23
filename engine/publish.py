"""Publish an approved package to Instagram and Facebook through the Meta Graph API.

Required environment (see docs/META_SETUP.md):
  META_PAGE_ID        Facebook Page ID
  META_PAGE_TOKEN     long-lived Page access token (pages_manage_posts, pages_read_engagement, pages_show_list,
                      instagram_basic, instagram_content_publish)
  META_IG_USER_ID     Instagram professional account ID linked to the Page
  MEDIA_BASE_URL      public https URL where this package folder is hosted (Instagram fetches media by URL)
Optional:
  META_GRAPH_VERSION  default v26.0

Facebook Reels are uploaded directly from disk (no hosting needed). Instagram requires public URLs (JPEG for images).
Nothing is posted unless the manifest is approved (`approve`) and --yes is passed; --dry-run prints the plan.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import time
from pathlib import Path
from urllib.parse import quote

import requests

from .safe import redact
from .util import IST, load, save, stamp

V = os.environ.get("META_GRAPH_VERSION", "v26.0")
G = f"https://graph.facebook.com/{V}"


class Meta:
    def __init__(self, dry=False):
        self.page = os.environ.get("META_PAGE_ID", "")
        self.token = os.environ.get("META_PAGE_TOKEN", "")
        self.ig = os.environ.get("META_IG_USER_ID", "")
        self.base = os.environ.get("MEDIA_BASE_URL", "").rstrip("/")
        self.dry = dry
        self.log: list[str] = []

    def need(self, *keys):
        miss = [k for k in keys if not getattr(self, k)]
        if miss and not self.dry:
            raise SystemExit("Missing env: " + ", ".join({"page": "META_PAGE_ID", "token": "META_PAGE_TOKEN", "ig": "META_IG_USER_ID", "base": "MEDIA_BASE_URL"}[k] for k in miss))

    def call(self, method, path, **params):
        if self.dry:
            self.log.append(f"DRY {method} {path} {sorted(k for k in params if k != 'access_token')}")
            return {"id": "dry-run", "video_id": "dry-run", "success": True}
        params["access_token"] = self.token
        url = path if path.startswith("http") else f"{G}/{path.lstrip('/')}"
        for attempt in range(4):
            r = requests.request(method, url, data=params if method == "POST" else None, params=params if method == "GET" else None, timeout=120)
            if r.status_code < 500 and r.status_code != 429:
                break
            time.sleep(5 * (attempt + 1))
        j = r.json() if r.content else {}
        if r.status_code >= 400 or "error" in j:
            raise RuntimeError(redact(f"{method} {path} failed: {j.get('error', j)}"))
        return j

    def url(self, rel):
        return f"{self.base}/" + quote(str(rel).replace("\\", "/"))          # older packages saved Windows paths (stories\\x.mp4)

    def local(self, pkg: Path, rel: str) -> Path:
        """The package file on this machine; in the cloud (or on another PC) download it from the hosted copy."""
        p = pkg / str(rel).replace("\\", "/")
        if p.exists() or self.dry or not self.base: return p
        p.parent.mkdir(parents=True, exist_ok=True)
        with requests.get(self.url(rel), stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(p, "wb") as fh:
                for ch in r.iter_content(1 << 20): fh.write(ch)
        return p

    def ig_image(self, it):
        p = {"image_url": self.url(it["image"]), "caption": it.get("caption", "")}
        if it.get("alt"): p["alt_text"] = it["alt"]
        cid = self.call("POST", f"{self.ig}/media", **p)["id"]; self.ig_wait(cid, 300); return self.ig_publish(cid)

    # ---------- Instagram ----------
    def ig_wait(self, cid, timeout=600):
        if self.dry: return
        t0 = time.time()
        while time.time() - t0 < timeout:
            s = self.call("GET", cid, fields="status_code,status").get("status_code")
            if s == "FINISHED": return
            if s in ("ERROR", "EXPIRED"): raise RuntimeError(f"Instagram container {cid} {s}")
            time.sleep(10)
        raise TimeoutError(f"Instagram container {cid} not ready")

    def ig_publish(self, cid):
        return self.call("POST", f"{self.ig}/media_publish", creation_id=cid)

    def ig_reel(self, it):
        p = {"media_type": "REELS", "video_url": self.url(it["video"]), "caption": it.get("caption", ""), "share_to_feed": "true" if it.get("share_to_feed", True) else "false"}
        if it.get("cover"): p["cover_url"] = self.url(it["cover"])
        if it.get("collaborators"): p["collaborators"] = ",".join(it["collaborators"])
        if it.get("ai"): p["is_ai_generated"] = "true"          # AI voice or realistic AI pictures: without the label Instagram stops recommending the post
        if it.get("trial"): p["trial_params"] = json.dumps({"graduation_strategy": it["trial"]})     # Trial Reel: non-followers first
        cid = self.call("POST", f"{self.ig}/media", **p)["id"]; self.ig_wait(cid); return self.ig_publish(cid)

    def ig_carousel(self, it):
        kids = []
        for i, im in enumerate(it["images"][:20]):
            p = {"image_url": self.url(im), "is_carousel_item": "true"}
            alt = (it.get("alt_texts") or [""] * 99)[i]
            if alt: p["alt_text"] = alt
            kids.append(self.call("POST", f"{self.ig}/media", **p)["id"])
        for k in kids: self.ig_wait(k, 300)
        cid = self.call("POST", f"{self.ig}/media", media_type="CAROUSEL", children=",".join(kids), caption=it.get("caption", ""), **({"is_ai_generated": "true"} if it.get("ai") else {}))["id"]
        self.ig_wait(cid); return self.ig_publish(cid)

    def ig_stories(self, it):
        out = []
        for m in it["media"]:
            key = "video_url" if m["type"] == "video" else "image_url"
            cid = self.call("POST", f"{self.ig}/media", media_type="STORIES", **{key: self.url(m["file"])})["id"]
            self.ig_wait(cid); out.append(self.ig_publish(cid))
        return out

    # ---------- Facebook ----------
    def fb_upload_video(self, endpoint, file: Path, **finish):
        start = self.call("POST", f"{self.page}/{endpoint}", upload_phase="start")
        vid = start.get("video_id")
        if not self.dry:
            size = file.stat().st_size
            r = requests.post(start.get("upload_url") or f"https://rupload.facebook.com/video-upload/{V}/{vid}",
                              headers={"Authorization": f"OAuth {self.token}", "offset": "0", "file_size": str(size)}, data=file.read_bytes(), timeout=600)
            if r.status_code >= 400: raise RuntimeError(f"Upload failed: {r.text}")
        res = self.call("POST", f"{self.page}/{endpoint}", upload_phase="finish", video_id=vid, **finish)
        return {"video_id": vid, **res}

    def fb_reel(self, it, pkg: Path):
        # Always publish immediately: the Studio (or publish-due) already waits for the scheduled time itself.
        fin = {"video_state": "PUBLISHED", "description": it.get("description", "")}
        return self.fb_upload_video("video_reels", self.local(pkg, it["video"]), **fin)

    def fb_photos(self, it, pkg: Path):
        ids = []
        for im in it["images"]:
            if self.base: r = self.call("POST", f"{self.page}/photos", url=self.url(im), published="false")
            else: r = self._fb_photo_file(self.local(pkg, im))
            ids.append(r["id"])
        attached = {f"attached_media[{i}]": f'{{"media_fbid":"{x}"}}' for i, x in enumerate(ids)}
        return self.call("POST", f"{self.page}/feed", message=it.get("message", ""), **attached)

    def _fb_photo_file(self, f: Path):
        if self.dry: return {"id": "dry-run"}
        r = requests.post(f"{G}/{self.page}/photos", data={"published": "false", "access_token": self.token}, files={"source": f.open("rb")}, timeout=300)
        j = r.json()
        if "error" in j: raise RuntimeError(j["error"])
        return j

    def fb_photo(self, it, pkg: Path):
        if self.base: return self.call("POST", f"{self.page}/photos", url=self.url(it["image"]), message=it.get("message", ""))
        if self.dry: return {"id": "dry-run"}
        r = requests.post(f"{G}/{self.page}/photos", data={"message": it.get("message", ""), "access_token": self.token}, files={"source": self.local(pkg, it["image"]).open("rb")}, timeout=300)
        j = r.json()
        if "error" in j: raise RuntimeError(j["error"])
        return j

    def fb_stories(self, it, pkg: Path):
        out = []
        for m in it["media"]:
            if m["type"] == "video":
                out.append(self.fb_upload_video("video_stories", self.local(pkg, m["file"])))
            else:
                ph = self.call("POST", f"{self.page}/photos", url=self.url(m["file"]), published="false") if self.base else self._fb_photo_file(self.local(pkg, m["file"]))
                out.append(self.call("POST", f"{self.page}/photo_stories", photo_id=ph["id"]))
        return out


def approve(pkg: Path, who="owner"):
    m = load(pkg / "manifest.json"); m["approved"] = True; m["approved_by"] = who; m["approved_at"] = stamp()
    save(pkg / "manifest.json", m)
    from .package import review_html
    content = {}
    (pkg / "index.html").write_text(review_html(m, content), encoding="utf-8")
    return m


def _due(it, now):
    sch = it.get("schedule")
    if not sch: return True
    t = dt.datetime.fromisoformat(sch)
    if t.tzinfo is None: t = t.replace(tzinfo=IST)
    return t <= now


def ai_label(m: dict, it: dict) -> bool:
    """Does this post need Instagram's AI label? The pack can say so (ai_label true/false); otherwise pack reels, which use AI voices, do."""
    v = m.get("ai_label")
    return bool(v) if v is not None else bool(m.get("pack")) and it.get("kind") == "reel"


def publish(pkg: Path, only: list[str] | None = None, dry=False, yes=False, now=False) -> dict:
    """Post an approved package. Scheduled items wait for their time unless now=True or they are named in `only`.
    Items marked optional (e.g. short cuts) post only when enabled or named. Instagram media are hosted first if needed."""
    m = load(pkg / "manifest.json")
    if m.get("private"): raise SystemExit("This package is private (prospect audit). It can't be posted.")
    if not m.get("approved") and not dry:
        raise SystemExit("Package is not approved. Review it, then run `approve` first.")
    if not yes and not dry:
        raise SystemExit("Refusing to post without --yes (use --dry-run to preview).")
    tnow = dt.datetime.now(IST)
    todo = [it for it in m["items"] if (not only or it["id"] in only)
            and not (it.get("optional") and not it.get("enabled") and not (only and it["id"] in only))
            and (now or (only and it["id"] in only) or _due(it, tnow))
            and not m.get("published", {}).get(it["id"], {}).get("ok")]
    base = os.environ.get("MEDIA_BASE_URL", "")          # explicit override (e.g. the GitHub workflow)
    host_error = None
    if any(it["platform"] == "instagram" for it in todo) and not base and not dry:
        base = (m.get("hosted") or {}).get("url") or ""
        if not base:
            from .host import host
            try: base = host(pkg); m = load(pkg / "manifest.json")
            except BaseException as ex: host_error = redact(f"Could not put the files online for Instagram: {ex}")
    api = Meta(dry=dry)
    if not base: base = (m.get("hosted") or {}).get("url") or ""          # cloud runs fetch files from the hosted copy
    from .linkedin import LinkedIn
    li = LinkedIn(dry=dry)
    api.base = base.rstrip("/")
    results = m.setdefault("published", {})
    for it in todo:
        if it.get("trial") and _trials_blocked():
            results[it["id"]] = {"ok": False, "skipped": True, "error": TRIAL_MSG, "attempts": 99, "at": stamp()}
            continue
        try:
            if host_error and it["platform"] == "instagram": raise RuntimeError(host_error)
            if it["platform"] == "linkedin":
                r = li.publish_item(it, pkg)
                results[it["id"]] = {"ok": not dry, "dry": dry, "result": r, "at": stamp()}
                continue
            if it["platform"] == "instagram":
                api.need("token", "ig", "base")
                r = {"reel": api.ig_reel, "carousel": api.ig_carousel, "stories": api.ig_stories, "image": api.ig_image}[it["kind"]]({**it, "ai": ai_label(m, it)})
            else:
                api.need("token", "page")
                r = {"reel": api.fb_reel, "photos": api.fb_photos, "stories": api.fb_stories, "photo": api.fb_photo}[it["kind"]](it, pkg)
            results[it["id"]] = {"ok": not dry, "dry": dry, "result": r, "at": stamp()}
        except BaseException as ex:  # keep going; report per item (attempts stop the scheduler retrying forever)
            if isinstance(ex, KeyboardInterrupt): raise
            if it.get("trial") and any(x in str(ex) for x in TRIAL_BLOCK):
                if not dry: _block_trials()
                results[it["id"]] = {"ok": False, "skipped": True, "error": TRIAL_MSG, "attempts": 99, "at": stamp()}
                continue
            prev = results.get(it["id"], {}).get("attempts", 0)
            results[it["id"]] = {"ok": False, "error": redact(ex), "attempts": prev + 1, "at": stamp()}
    if not dry: save(pkg / "manifest.json", m)
    pending = [it["id"] for it in m["items"] if not results.get(it["id"], {}).get("ok") and it not in todo]
    return {"results": {it["id"]: results.get(it["id"]) for it in todo}, "pending": pending, "log": api.log + li.log}


TRIAL_BLOCK = ("2207081", "Trial Reel Not Enough Followers", "trial reel follower requirement")
TRIAL_MSG = ("Skipped: Instagram only allows trial reels once the account has more followers. "
             "Hook tests are now off in the Weekly mix; turn them back on there when the account grows.")


def _trials_blocked() -> bool:
    try:
        from .autopilot import CFG
        return bool(load(CFG).get("trial_reels_blocked")) if CFG.exists() else False
    except Exception:
        return False


def _block_trials():
    """Remember that this account can't post trial reels yet and stop planning hook tests (this and future weeks)."""
    try:
        from .autopilot import CFG, WEEKS, week_id, today
        c = load(CFG) if CFG.exists() else {}
        c.update({"hook_tests": 0, "trial_reels_blocked": dt.date.today().isoformat()}); save(CFG, c)
        this = week_id(today())
        for mf in WEEKS.glob("*/mix.json"):
            if mf.parent.name >= this:
                mx = load(mf); mx["hook_tests"] = 0; save(mf, mx)
    except Exception:
        pass


LATE_HOURS = 20          # a post that is later than this is never sent on its own; it shows as "Missed" for you to decide


def waiting(skip_cloud: bool = False, now: dt.datetime | None = None) -> list[dict]:
    """Every approved item that is due, oldest first: [{package, items, at}]. One entry = one post (all platforms together)."""
    from .util import PACKAGES
    now = now or dt.datetime.now(IST); out = []
    for mf in sorted(PACKAGES.glob("*/manifest.json")):
        try: m = load(mf)
        except Exception: continue          # a broken file must not stop the other posts
        if not m.get("approved") or m.get("private") or m.get("dropped"): continue
        if skip_cloud and (m.get("plan_item") or m.get("pack")): continue          # the cloud posts these (avoids double posts)
        pub = m.get("published", {}); groups: dict[str, list[str]] = {}
        for it in m["items"]:
            p = pub.get(it["id"], {})
            if not it.get("schedule") or p.get("ok") or p.get("attempts", 0) >= 3 or (it.get("optional") and not it.get("enabled")): continue
            if not _due(it, now) or _due(it, now - dt.timedelta(hours=LATE_HOURS)): continue
            groups.setdefault(it["schedule"], []).append(it["id"])
        out += [{"package": mf.parent, "items": ids, "at": at} for at, ids in groups.items()]
    return sorted(out, key=lambda g: g["at"])


def quiet(now: dt.datetime | None = None) -> bool:
    """00:00-07:00 India time: a late post waits for the morning instead of going out while everyone sleeps."""
    return (now or dt.datetime.now(IST)).hour < 7


def publish_due(skip_autopilot: bool = False) -> dict:
    """Post every approved item whose scheduled time has come (Studio: every minute · cloud: when the timer calls)."""
    out = {}
    if quiet(): return out
    for g in waiting(skip_autopilot)[: max(1, int(os.environ.get("MAX_POSTS_PER_RUN", "3") or 3))]:
        r = publish(g["package"], only=g["items"], yes=True)
        prev = out.get(g["package"].name)
        out[g["package"].name] = {**r, "results": {**prev["results"], **r["results"]}} if prev else r
    return out


def limits():
    api = Meta(); api.need("token", "ig")
    return api.call("GET", f"{api.ig}/content_publishing_limit", fields="config,quota_usage")
