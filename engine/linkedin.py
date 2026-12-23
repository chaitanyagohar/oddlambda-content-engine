"""LinkedIn cross-posting: the reel as a native video post, the carousel as a swipeable document (PDF) post.

Setup (Studio → Settings → LinkedIn): create an app at linkedin.com/developers, add the products
"Sign In with LinkedIn using OpenID Connect" and "Share on LinkedIn", add the redirect URL
http://127.0.0.1:8765/linkedin/callback, paste Client ID + Secret, then click Connect LinkedIn.
That posts as YOU (your profile). Posting as a company Page needs LinkedIn's Community Management API approval:
then set LINKEDIN_ORG_ID and reconnect (the Studio also asks for w_organization_social).
Tokens last about 60 days; the Studio shows when to reconnect.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import time
import urllib.parse
from pathlib import Path

import requests

from .util import load

API = "https://api.linkedin.com"
AUTH = "https://www.linkedin.com/oauth/v2"


def version() -> str:
    return os.environ.get("LINKEDIN_VERSION", "202602")


def redirect_uri() -> str:
    return f"http://127.0.0.1:{os.environ.get('STUDIO_PORT', '8765')}/linkedin/callback"


def auth_url(state: str) -> str:
    scopes = ["openid", "profile", "w_member_social"] + (["w_organization_social"] if os.environ.get("LINKEDIN_ORG_ID") else [])
    q = {"response_type": "code", "client_id": os.environ.get("LINKEDIN_CLIENT_ID", ""), "redirect_uri": redirect_uri(), "state": state, "scope": " ".join(scopes)}
    return f"{AUTH}/authorization?{urllib.parse.urlencode(q)}"


def exchange(code: str) -> dict:
    r = requests.post(f"{AUTH}/accessToken", data={"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri(),
                                                    "client_id": os.environ.get("LINKEDIN_CLIENT_ID", ""), "client_secret": os.environ.get("LINKEDIN_CLIENT_SECRET", "")}, timeout=30)
    j = r.json()
    if "access_token" not in j: raise RuntimeError(j.get("error_description") or str(j))
    me = requests.get(f"{API}/v2/userinfo", headers={"Authorization": f"Bearer {j['access_token']}"}, timeout=30).json()
    exp = (dt.datetime.now() + dt.timedelta(seconds=int(j.get("expires_in", 5184000)))).date().isoformat()
    return {"LINKEDIN_TOKEN": j["access_token"], "LINKEDIN_PERSON": f"urn:li:person:{me.get('sub', '')}", "LINKEDIN_TOKEN_EXPIRES": exp, "LINKEDIN_NAME": me.get("name", "")}


def author() -> str:
    org = os.environ.get("LINKEDIN_ORG_ID", "").strip()
    return f"urn:li:organization:{org}" if org else os.environ.get("LINKEDIN_PERSON", "")


RESERVED = r"\|{}@[]()<>#*_~"
def little_text(text: str) -> str:
    """LinkedIn 'little text' commentary: escape reserved characters, keep #hashtags as real hashtags."""
    out, i = [], 0
    for m in re.finditer(r"#(\w+)", text):
        out.append(_esc(text[i:m.start()])); out.append("{hashtag|\\#|" + m.group(1) + "}"); i = m.end()
    out.append(_esc(text[i:]))
    return "".join(out)


def _esc(s: str) -> str:
    return "".join("\\" + ch if ch in RESERVED else ch for ch in s)


class LinkedIn:
    def __init__(self, dry=False):
        self.dry = dry; self.token = os.environ.get("LINKEDIN_TOKEN", "").strip(); self.author = author(); self.log = []

    def need(self):
        if self.dry: return
        if not self.token or not self.author: raise RuntimeError("LinkedIn isn't connected: Studio → Settings → LinkedIn → Connect.")
        exp = os.environ.get("LINKEDIN_TOKEN_EXPIRES")
        if exp and dt.date.fromisoformat(exp) < dt.date.today(): raise RuntimeError("The LinkedIn connection expired: Studio → Settings → LinkedIn → Connect again.")

    def h(self, extra=None):
        return {"Authorization": f"Bearer {self.token}", "LinkedIn-Version": version(), "X-Restli-Protocol-Version": "2.0.0", "Content-Type": "application/json", **(extra or {})}

    def call(self, method, path, **kw):
        self.log.append(f"{'DRY ' if self.dry else ''}{method} {path}")
        if self.dry: return {"value": {"video": "urn:li:video:dry", "document": "urn:li:document:dry", "uploadInstructions": [], "uploadToken": "", "uploadUrl": ""}}, {"x-restli-id": "urn:li:share:dry"}
        r = requests.request(method, API + path, headers=self.h(), timeout=120, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"LinkedIn {r.status_code}: {r.text[:400]}" + (" (LinkedIn-Version may be too old/new: set LINKEDIN_VERSION, e.g. 202602)" if "VERSION" in r.text.upper() else ""))
        return (r.json() if r.content else {}), r.headers

    def upload_video(self, path: Path) -> str:
        size = path.stat().st_size
        j, _ = self.call("POST", "/rest/videos?action=initializeUpload", json={"initializeUploadRequest": {"owner": self.author, "fileSizeBytes": size, "uploadCaptions": False, "uploadThumbnail": False}})
        v = j["value"]; etags = []
        with open(path, "rb") as fh:
            for ins in v["uploadInstructions"]:
                fh.seek(ins["firstByte"]); chunk = fh.read(ins["lastByte"] - ins["firstByte"] + 1)
                r = requests.put(ins["uploadUrl"], data=chunk, headers={"Content-Type": "application/octet-stream"}, timeout=600)
                if r.status_code >= 400: raise RuntimeError(f"LinkedIn upload failed {r.status_code}")
                etags.append(r.headers.get("etag") or r.headers.get("ETag"))
        self.call("POST", "/rest/videos?action=finalizeUpload", json={"finalizeUploadRequest": {"video": v["video"], "uploadToken": v.get("uploadToken", ""), "uploadedPartIds": etags}})
        if not self.dry:
            for _ in range(60):
                st, _ = self.call("GET", "/rest/videos/" + urllib.parse.quote(v["video"], safe=""))
                if st.get("status") == "AVAILABLE": break
                if st.get("status") == "PROCESSING_FAILED": raise RuntimeError(f"LinkedIn couldn't process the video: {st.get('processingFailureReason')}")
                time.sleep(5)
        return v["video"]

    def upload_document(self, pdf: Path) -> str:
        j, _ = self.call("POST", "/rest/documents?action=initializeUpload", json={"initializeUploadRequest": {"owner": self.author}})
        v = j["value"]
        if not self.dry:
            r = requests.put(v["uploadUrl"], data=pdf.read_bytes(), headers={"Content-Type": "application/octet-stream", "Authorization": f"Bearer {self.token}"}, timeout=600)
            if r.status_code >= 400: raise RuntimeError(f"LinkedIn document upload failed {r.status_code}")
        return v["document"]

    def post(self, text: str, media_urn: str, title: str) -> dict:
        body = {"author": self.author, "commentary": little_text(text), "visibility": "PUBLIC",
                "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
                "content": {"media": {"title": title[:200], "id": media_urn}}, "lifecycleState": "PUBLISHED", "isReshareDisabledByAuthor": False}
        _, hd = self.call("POST", "/rest/posts", json=body)
        return {"id": hd.get("x-restli-id") or hd.get("X-RestLi-Id"), "author": self.author}

    def publish_item(self, it: dict, pkg: Path) -> dict:
        self.need()
        from .publish import Meta
        m = Meta(dry=self.dry); m.base = ((load(pkg / "manifest.json").get("hosted") or {}).get("url") or "").rstrip("/")
        if it["kind"] == "video":
            urn = self.upload_video(m.local(pkg, it["video"]))
        else:
            urn = self.upload_document(m.local(pkg, it["document"]))
        return self.post(it.get("text", ""), urn, it.get("title", ""))


def carousel_pdf(images: list[Path], out: Path) -> Path:
    from PIL import Image
    ims = [Image.open(p).convert("RGB") for p in images]
    ims[0].save(out, "PDF", save_all=True, append_images=ims[1:], resolution=150)
    return out
