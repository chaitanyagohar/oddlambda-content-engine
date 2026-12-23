"""Prospect engine: find local businesses with no website or a weak one, check them, and prepare a personal pitch.

    discover → qualify → video (tier A, optional) → page → draft        (python -m engine prospect run)

Everything lands in the sales dashboard's Supabase table `multi_business_leads` (the same table the Google Maps
scraper fills), where the owner reviews and approves each pitch on the /outreach page. Nothing is ever sent from here.

Free stack: OpenStreetMap (Overpass) for discovery (Google Places only if GOOGLE_PLACES_API_KEY is set), Playwright for
the website check, Gemini free tier for the wording (template fallback), Cloudflare R2 for screenshots, videos and the
private review pages. Needs SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY (server key; never put it in a web page) and
SUPABASE_ANON_KEY (public key; the review pages use it only to log a view and to opt out).
Config: brands/oddlambda/prospects.json.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import html as htmllib
import json
import math
import os
import re
import secrets
import shutil
import time
import urllib.parse
from pathlib import Path

import requests

from .util import BRANDS, ROOT, load, save, slugify

CFG_PATH = BRANDS / "oddlambda" / "prospects.json"
WORK = ROOT / "prospects"                      # local working folder (gitignored): screenshots, concept pages, videos
UA = "OddLambdaProspects/1.1 (+https://oddlambda.com; hello@oddlambda.com)"
TABLE = "multi_business_leads"

DEFAULT_CFG = {
    # Major cities get most of each night's search; the rest of India gets the remainder. "A|B" = names OpenStreetMap may use.
    "focus_cities": ["Delhi", "Mumbai", "Bengaluru|Bangalore", "Hyderabad", "Chennai", "Kolkata", "Pune", "Ahmedabad", "Gurugram|Gurgaon",
                     "Noida", "Jaipur", "Surat", "Lucknow", "Chandigarh"],
    "other_cities": [],
    "focus_share": 0.7,              # 70% of searches in focus cities
    "niches": ["restaurant", "cafe", "dentist", "clinic", "salon", "gym", "real_estate", "hotel", "jewellery", "coaching"],
    "discover_per_run": 60,          # new businesses added per night (all searches together)
    "searches_per_run": 6,           # city × business-type searches per night
    "per_query": 1500,
    "discover_minutes": 8,
    "draft_minutes": 12,             # stop drafting after this long; the rest wait for tomorrow           # stop searching after this long (the free map servers can be slow)               # OpenStreetMap results read per search (already-known businesses are skipped)
    "qualify_per_run": 40,           # website checks per night (~15-30 s each)
    "good_score": 75,                # a site scoring this or more with no serious problem is left alone
    "tier_a_per_run": 3,             # how many get a personal video (PROSPECT_VIDEOS=1 or --videos)
    "services": "websites, web apps and custom business software (booking, billing, CRM, inventory), Google visibility (SEO) and WhatsApp-first enquiry flows",
    "portfolio": [],                 # your real client sites, shown on every review page: {"name", "url", "what"}
    "proof_points": [],              # ONLY real, checkable facts, e.g. "Built the website for <real client>"
    "gemini_models": ["gemini-flash-latest", "gemini-2.5-flash", "gemini-2.5-flash-lite"],
    "language_note": "Write in simple, friendly Indian English.",
}

NICHE_TAGS = {
    "restaurant": ["amenity=restaurant"], "cafe": ["amenity=cafe"], "bakery": ["shop=bakery"],
    "dentist": ["amenity=dentist"], "clinic": ["amenity=clinic", "amenity=doctors"], "physio": ["healthcare=physiotherapist"],
    "salon": ["shop=hairdresser", "shop=beauty"], "spa": ["leisure=spa", "shop=massage"], "gym": ["leisure=fitness_centre"],
    "real_estate": ["office=estate_agent"], "hotel": ["tourism=hotel", "tourism=guest_house"],
    "jewellery": ["shop=jewelry"], "lawyer": ["office=lawyer"], "architect": ["office=architect"], "interior": ["shop=interior_decoration", "office=interior_design"],
    "school": ["amenity=school"], "coaching": ["amenity=college", "office=educational_institution", "amenity=training"],
    "clothes": ["shop=clothes", "shop=boutique"], "furniture": ["shop=furniture"], "optician": ["shop=optician"],
    "car_repair": ["shop=car_repair"], "pet": ["shop=pet", "amenity=veterinary"], "travel": ["shop=travel_agency"],
    "lab": ["healthcare=laboratory"], "ayurveda": ["healthcare=alternative"], "preschool": ["amenity=kindergarten"],
    "driving_school": ["amenity=driving_school"], "language_school": ["amenity=language_school"], "dance_yoga": ["leisure=dance", "sport=yoga"],
    "caterer": ["craft=caterer"], "venue": ["amenity=events_venue"], "photographer": ["craft=photographer", "shop=photo"],
    "tailor": ["craft=tailor", "shop=tailor"], "printing": ["shop=copyshop", "craft=printer"], "electronics": ["shop=electronics", "shop=mobile_phone", "shop=computer"],
    "hardware": ["shop=hardware", "shop=doityourself", "shop=paint"], "car_dealer": ["shop=car", "shop=motorcycle"], "cosmetics": ["shop=cosmetics", "shop=perfumery"],
    "sweets": ["shop=confectionery", "shop=pastry"], "florist": ["shop=florist", "shop=gift"], "shoes": ["shop=shoes", "shop=bag"],
    "hostel": ["tourism=hostel"], "accountant": ["office=accountant", "office=tax_advisor"], "insurance": ["office=insurance", "office=financial"],
    "logistics": ["office=logistics", "office=courier"], "manufacturer": ["man_made=works", "office=company"], "wholesale": ["shop=wholesale", "shop=trade"],
    "it_company": ["office=it"], "ngo": ["office=ngo"], "home_services": ["craft=electrician", "craft=plumber", "craft=carpenter"],
}
NICHE_LABEL = {"lab": "diagnostic labs", "ayurveda": "ayurveda and wellness clinics", "preschool": "preschools", "driving_school": "driving schools",
               "language_school": "language classes", "dance_yoga": "dance and yoga studios", "caterer": "caterers", "venue": "event venues",
               "photographer": "photographers", "tailor": "tailors", "printing": "printing shops", "electronics": "electronics shops",
               "hardware": "hardware stores", "car_dealer": "vehicle dealers", "cosmetics": "beauty stores", "sweets": "sweet shops",
               "florist": "florists and gift shops", "shoes": "footwear stores", "hostel": "hostels", "accountant": "accountants",
               "insurance": "insurance and finance advisors", "logistics": "logistics companies", "manufacturer": "manufacturers",
               "wholesale": "wholesalers", "it_company": "IT companies", "ngo": "NGOs", "home_services": "electricians and plumbers",
               "real_estate": "real estate agents", "car_repair": "car service centres", "jewellery": "jewellers", "pet": "pet shops and vets",
               "interior": "interior designers", "travel": "travel agents", "coaching": "coaching classes", "clothes": "boutiques"}
SOCIAL = ("facebook.com", "instagram.com", "linktr.ee", "wa.me", "whatsapp.com", "zomato.com", "swiggy.com", "justdial.com", "google.com",
          "goo.gl", "g.page", "business.site", "twitter.com", "x.com", "youtube.com", "linkedin.com", "tripadvisor.com", "tripadvisor.in",
          "magicpin.in", "practo.com", "sulekha.com", "indiamart.com", "dineout.co.in", "eazydiner.com", "booking.com", "makemytrip.com")
SKIP_SUFFIX = (".gov", ".gov.in", ".nic.in", ".edu", ".ac.in", ".mil")
FREEMAIL = ("gmail.com", "yahoo.com", "yahoo.in", "yahoo.co.in", "outlook.com", "hotmail.com", "rediffmail.com", "icloud.com")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")
JUNK = ("sentry", "wixpress", "example.", "domain.com", "yourdomain", "email.com", "godaddy", "schema.org", "w3.org", "yoursite")
BAD_LOCAL = ("noreply", "no-reply", "donotreply", "do-not-reply", "privacy", "abuse", "webmaster", "postmaster")
ROLE = ("info", "hello", "contact", "enquiry", "enquiries", "inquiry", "sales", "office", "admin", "bookings", "booking", "reservations", "care", "support")


# ------------------------------------------------------------------ config + small helpers
def cfg() -> dict:
    c = dict(DEFAULT_CFG)
    if CFG_PATH.exists():
        c.update(load(CFG_PATH))
    return c


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def norm_url(u: str | None) -> str | None:
    if not u: return None
    u = u.strip().split(";")[0].split(" ")[0].strip()
    if not u: return None
    return u if re.match(r"https?://", u, re.I) else "https://" + u


def domain_of(u: str | None) -> str:
    try: h = urllib.parse.urlparse(u or "").netloc.lower().split(":")[0]
    except Exception: return ""
    return re.sub(r"^www\.", "", h)


def is_social(dom: str) -> bool:
    return any(dom == s or dom.endswith("." + s) for s in SOCIAL)


def social_name(dom: str) -> str:
    for k, v in (("instagram", "Instagram"), ("facebook", "Facebook"), ("justdial", "Justdial"), ("zomato", "Zomato"), ("swiggy", "Swiggy"),
                 ("linktr", "Linktree"), ("business.site", "Google Business"), ("g.page", "Google Business"), ("practo", "Practo")):
        if k in dom: return v
    return "a listing site"


def valid_email(e: str | None) -> bool:
    e = (e or "").lower()
    if not EMAIL_RE.fullmatch(e): return False
    if e.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".css", ".js")): return False
    if any(j in e for j in JUNK): return False
    return not e.split("@")[0].startswith(BAD_LOCAL)


def find_emails(raw_html: str, site_dom: str) -> list[str]:
    text = urllib.parse.unquote(htmllib.unescape(raw_html or ""))
    keep = []
    for e in {m.lower() for m in EMAIL_RE.findall(text)}:
        if not valid_email(e): continue
        dom = e.split("@")[1]
        if dom.endswith(site_dom) or dom in FREEMAIL:     # not the web designer's address in the footer
            keep.append(e)
    return sorted(keep, key=lambda e: (0 if e.split("@")[1].endswith(site_dom) else 1, 0 if e.split("@")[0] in ROLE else 1, len(e)))


def wa_number(raw: str | None) -> str | None:
    """Same rule as the dashboard: Indian mobiles → 91XXXXXXXXXX; landlines → None."""
    if not raw: return None
    d = re.sub(r"\D", "", raw)
    if d.startswith("00"): d = d[2:]
    if len(d) == 11 and d.startswith("0"): d = d[1:]
    if len(d) == 10: d = "91" + d
    if d.startswith("91"): return d if len(d) == 12 and d[2] in "6789" else None
    return d if 11 <= len(d) <= 15 else None


def lead_key(name: str, city: str | None, website: str | None) -> str:
    dom = domain_of(website) if website else ""
    if dom and not is_social(dom): return dom
    return re.sub(r"\W+", "-", (name or "").lower()).strip("-") + "|" + (city or "").lower()


JUNK_NAMES = {"sponsored", "results", "ad", "ads", "map", "directions", "website", "more", "", "unnamed"}


def clean_name(raw: str | None) -> str:
    """'PULSE FITNESS | BEST GYM IN TILAK NAGAR' → 'Pulse Fitness'. Listing titles often carry SEO text after a separator."""
    n = re.sub(r"\s+", " ", (raw or "")).strip()
    first = re.split(r"\s*(?:\|\||\||–|—|:)\s*|\s+-\s*|\s*-\s+", n)[0].strip(" ,.-")
    if len(first) >= 3: n = first
    n = re.sub(r"\s+near\s+.*$", "", n, flags=re.I).strip(" ,.-")
    letters = [ch for ch in n if ch.isalpha()]
    if letters and sum(ch.isupper() for ch in letters) / len(letters) > 0.8 and len(letters) > 4:
        n = " ".join(w if (len(re.sub(r"\W", "", w)) <= 3 and w.isupper() and w not in ("THE", "AND", "GYM", "SPA", "PRO", "NEW", "TOP", "ONE", "FOR", "OF", "BEST", "BAR", "CAR", "ART")) else w.capitalize() for w in n.split(" "))
    return n


def biz(lead: dict) -> str:
    return clean_name(lead.get("business_name")) or (lead.get("business_name") or "").strip()


def niche_label(n: str | None) -> str:
    n = (n or "business").lower().strip()
    if n in NICHE_LABEL: return NICHE_LABEL[n]
    n = n.replace("_", " ")
    if n.endswith("s"): return n
    if n.endswith("y") and n[-2:-1] not in "aeiou": return n[:-1] + "ies"
    return n + ("es" if n.endswith(("ch", "sh", "x")) else "s")


# ------------------------------------------------------------------ Supabase (PostgREST with the service key)
class DB:
    def __init__(self):
        self.url = (os.environ.get("SUPABASE_URL") or os.environ.get("NEXT_PUBLIC_SUPABASE_URL") or "").rstrip("/")
        self.key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
        if not self.url or not self.key:
            raise SystemExit("Prospects need SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (Studio → Settings, or .env / GitHub secrets).")
        self.h = {"apikey": self.key, "Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}

    def _r(self, method: str, path: str, params=None, body=None, prefer: str | None = None):
        h = dict(self.h)
        if prefer: h["Prefer"] = prefer
        r = requests.request(method, f"{self.url}/rest/v1/{path}", params=params, json=body, headers=h, timeout=60)
        if r.status_code >= 300:
            raise RuntimeError(f"Supabase {method} {path}: {r.status_code} {r.text[:300]}")
        return r.json() if r.text.strip() else None

    def select(self, table: str, params: dict) -> list[dict]:
        return self._r("GET", table, params=params) or []

    def insert(self, table: str, rows: list[dict] | dict, upsert_on: str | None = None, ignore=False) -> list[dict]:
        if not rows: return []
        params = {"on_conflict": upsert_on} if upsert_on else None
        prefer = "return=representation" + (",resolution=ignore-duplicates" if ignore else (",resolution=merge-duplicates" if upsert_on else ""))
        return self._r("POST", table, params=params, body=rows, prefer=prefer) or []

    def update(self, table: str, match: dict, patch: dict):
        return self._r("PATCH", table, params={k: f"eq.{v}" for k, v in match.items()}, body=patch, prefer="return=minimal")

    def event(self, lead_id: int, type_: str, meta: dict | None = None):
        try: self.insert("lead_events", {"lead_id": lead_id, "type": type_, "meta": meta})
        except Exception: pass

    def suppressed(self, email: str | None, phone: str | None) -> bool:
        keys = []
        if email and "@" in email: e = email.lower().strip(); keys += [e, "@" + e.split("@")[1]]
        if phone: p = re.sub(r"\D", "", phone); keys += [p, p[-10:], "91" + p[-10:]] if p else []
        if not keys: return False
        vals = ",".join('"' + k.replace('"', "") + '"' for k in keys)
        return bool(self.select("suppression", {"select": "contact", "contact": f"in.({vals})", "limit": 1}))


# ------------------------------------------------------------------ R2 (public files: screenshots, videos, review pages)
_s3 = None
def r2_put(key: str, data: bytes | Path, ctype: str, cache="public, max-age=300") -> str:
    global _s3
    from .host import r2_ready
    if not r2_ready(): raise SystemExit("Prospect pages need Cloudflare R2 (R2_* settings), the same as the autopilot.")
    if _s3 is None:
        import boto3
        from botocore.config import Config
        _s3 = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                           aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                           region_name="auto", config=Config(signature_version="s3v4", retries={"max_attempts": 5}))
    body = data.read_bytes() if isinstance(data, Path) else data
    _s3.put_object(Bucket=os.environ["R2_BUCKET"], Key=key, Body=body, ContentType=ctype, CacheControl=cache)
    return os.environ["R2_PUBLIC_URL"].rstrip("/") + "/" + key


# ------------------------------------------------------------------ 1 · discover
OVERPASS = ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
            "https://maps.mail.ru/osm/tools/overpass/api/interpreter", "https://overpass.kumi.systems/api/interpreter")


_AREA: dict = {}


def _area_id(city: str) -> int | None:
    """OpenStreetMap relation of the city, found once with Nominatim (free, 1 request/second), cached in prospects/osm-areas.json."""
    cache_f = WORK / "osm-areas.json"
    if not _AREA and cache_f.exists():
        try: _AREA.update(load(cache_f))
        except Exception: pass
    if city in _AREA: return _AREA[city]
    found = None
    for n in [x.strip() for x in city.split("|") if x.strip()]:
        try:
            r = requests.get("https://nominatim.openstreetmap.org/search", params={"q": f"{n}, India", "format": "jsonv2", "limit": 5, "countrycodes": "in"},
                             headers={"User-Agent": UA, "Accept-Language": "en"}, timeout=30)
            for hit in (r.json() if r.status_code == 200 else []):
                if hit.get("osm_type") == "relation" and hit.get("category") in ("boundary", "place"):
                    found = int(hit["osm_id"]); break
        except Exception:
            pass
        time.sleep(1.1)
        if found: break
    if found:
        _AREA[city] = found
        try: WORK.mkdir(exist_ok=True); save(cache_f, _AREA)
        except Exception: pass
    return found


def _overpass(city: str, niche: str, limit: int) -> list[dict]:
    """city may be "Bengaluru|Bangalore". The city's area comes from Nominatim (fast, India only); if that fails,
    an exact-name search inside India is used."""
    parts = "".join(f'nwr(area.a)["{k}"="{v}"]["name"];' for k, v in (t.split("=") for t in NICHE_TAGS[niche]))
    rid = _area_id(city)
    if rid:
        head = f'[out:json][timeout:60];area(id:{3600000000 + rid})->.a;'
    else:
        names = [x.strip().replace('"', "") for x in city.split("|") if x.strip()]
        rels = "".join(f'rel["boundary"="administrative"]["name"="{n}"](area.in);' for n in names)
        head = f'[out:json][timeout:120];area["ISO3166-1"="IN"][admin_level=2]->.in;({rels})->.r;.r map_to_area->.a;'
    q = head + f'({parts});out tags center {int(limit)};'
    errs = []
    for host in OVERPASS:
        try:
            r = requests.post(host, data={"data": q}, headers={"User-Agent": UA, "Accept": "application/json,*/*"}, timeout=75)
            if r.status_code == 200 and r.text.lstrip().startswith("{"):
                d = r.json()
                if "runtime error" in (d.get("remark") or "") and not d.get("elements"): errs.append(f"{host.split('/')[2]}: {d['remark'][:80]}"); continue
                return d.get("elements", [])
            errs.append(f"{host.split('/')[2]}: HTTP {r.status_code}")
        except Exception as ex:
            errs.append(f"{host.split('/')[2]}: {type(ex).__name__}")
    raise RuntimeError("OpenStreetMap (Overpass) didn't answer (" + "; ".join(errs) + ")" + ("" if rid else " · city not found on Nominatim"))


def _places(city: str, niche: str, key: str) -> list[dict]:
    out, token = [], None
    for _ in range(3):
        body = {"textQuery": f"{niche.replace('_', ' ')} in {city}", "pageSize": 20}
        if token: body["pageToken"] = token
        r = requests.post("https://places.googleapis.com/v1/places:searchText", json=body, timeout=60, headers={
            "X-Goog-Api-Key": key, "X-Goog-FieldMask": "places.displayName,places.websiteUri,places.nationalPhoneNumber,places.internationalPhoneNumber,"
                                                       "places.formattedAddress,places.rating,places.userRatingCount,places.googleMapsUri,nextPageToken"})
        d = r.json()
        out += d.get("places", [])
        token = d.get("nextPageToken")
        if not token: break
        time.sleep(1.5)
    return out


def _pick_searches(c: dict, cities: list[str] | None, niches: list[str]) -> list[tuple[str, str]]:
    """Tonight's city × business-type searches: mostly focus cities, some of the rest of India. Different every night."""
    import random
    rng = random.Random(dt.date.today().toordinal())
    if cities:
        return [(ci, n) for ci in cities for n in niches]
    focus = c.get("focus_cities") or c.get("cities") or []
    other = c.get("other_cities") or []
    out, tries = [], 0
    while len(out) < int(c.get("searches_per_run", 6)) and tries < 200:
        tries += 1
        pool = focus if (not other or rng.random() < float(c.get("focus_share", 0.7))) else other
        if not pool: break
        pick = (rng.choice(pool), rng.choice(niches))
        if pick not in out: out.append(pick)
    return out


def _nkey(name: str | None) -> str:
    """Same business, differently written: 'PULSE FITNESS | Best gym…' and 'Pulse Fitness' match."""
    return re.sub(r"[^a-z0-9]", "", clean_name(name).lower())


def _pkey(phone: str | None) -> str:
    d = re.sub(r"\D", "", phone or "")
    return d[-10:] if len(d) >= 10 else ""


def _known_contacts(db: "DB") -> set:
    """Phone numbers (last 10 digits) and website domains of every lead you already have, including the Maps scraper's."""
    known: set = set()
    last = 0
    while True:
        rows = db.select(TABLE, {"select": "id,phone,whatsapp_number,website_url", "id": f"gt.{last}", "order": "id.asc", "limit": 1000})
        for r in rows:
            for p in (r.get("phone"), r.get("whatsapp_number")):
                if _pkey(p): known.add(_pkey(p))
            d = domain_of(norm_url(r.get("website_url")))
            if d and not is_social(d): known.add(d)
        if len(rows) < 1000: return known
        last = rows[-1]["id"]


def discover(cities: list[str] | None = None, niches: list[str] | None = None, limit: int | None = None, log=print) -> int:
    c = cfg(); db = DB()
    limit = limit or c["discover_per_run"]
    gkey = os.environ.get("GOOGLE_PLACES_API_KEY")
    niches = niches or c["niches"]
    combos = _pick_searches(c, cities, niches)
    quota = max(5, math.ceil(limit / max(1, len(combos))))
    added, known = 0, None
    deadline = time.time() + 60 * float(c.get("discover_minutes", 8))
    for city_q, niche in combos:
        city = city_q.split("|")[0].strip()
        if added >= limit: break
        if time.time() > deadline: log("discovery time budget used; the rest tomorrow"); break
        if not gkey and niche not in NICHE_TAGS:
            log(f"{city} · {niche}: unknown niche for OpenStreetMap (add it to NICHE_TAGS)"); continue
        try:
            rows = []
            if gkey:
                for p in _places(city + ", India", niche, gkey):
                    rows.append({"name": (p.get("displayName") or {}).get("text"), "website": p.get("websiteUri"), "phone": p.get("internationalPhoneNumber") or p.get("nationalPhoneNumber"),
                                 "address": p.get("formattedAddress"), "rating": p.get("rating"), "reviews": p.get("userRatingCount"), "maps_url": p.get("googleMapsUri"), "source": "Google Places"})
            else:
                for el in _overpass(city_q, niche, c["per_query"]):
                    t = el.get("tags", {})
                    addr = ", ".join(x for x in (t.get("addr:housenumber"), t.get("addr:street"), t.get("addr:suburb") or t.get("addr:neighbourhood"), t.get("addr:city")) if x)
                    rows.append({"name": t.get("name:en") or t.get("name"), "website": t.get("website") or t.get("contact:website") or t.get("url"),
                                 "phone": t.get("phone") or t.get("contact:phone") or t.get("contact:mobile") or t.get("mobile") or t.get("contact:whatsapp"),
                                 "email": t.get("email") or t.get("contact:email"), "address": addr or None,
                                 "social": t.get("contact:instagram") or t.get("contact:facebook"),
                                 "maps_url": f"https://www.openstreetmap.org/{el.get('type')}/{el.get('id')}", "source": "OpenStreetMap"})
            existing = {_nkey(r.get("business_name")) for r in db.select(TABLE, {"select": "business_name", "city": f"ilike.*{city}*", "limit": 20000})}
            if known is None: known = _known_contacts(db)
            batch = []
            for r in rows:
                name = (r.get("name") or "").strip()
                if not name or _nkey(name) in existing: continue
                site = norm_url(r.get("website"))
                dom = domain_of(site) if site else ""
                if dom and dom.endswith(SKIP_SUFFIX): continue
                ph = _pkey(r.get("phone"))
                if (ph and ph in known) or (dom and not is_social(dom) and dom in known): continue      # already in your list (any source, any city)
                if not (site or r.get("phone") or r.get("email") or r.get("social")): continue      # no way to reach them
                email = (r.get("email") or "").split(";")[0].strip().lower() or None
                batch.append({"business_name": name, "category": niche, "city": city, "address": r.get("address"), "phone": r.get("phone"),
                              "whatsapp_number": r.get("phone"), "email": email if valid_email(email) else None,
                              "website_url": site or norm_url(r.get("social")), "website_available": bool(site and not is_social(dom)),
                              "rating": r.get("rating"), "reviews": r.get("reviews"), "maps_url": r.get("maps_url"), "source": r["source"],
                              "status": "New Lead", "outreach_status": "new", "lead_key": lead_key(name, city, site), "token": secrets.token_urlsafe(16)})
                existing.add(_nkey(name)); known.update(x for x in (ph, dom if dom and not is_social(dom) else "") if x)
                if len(batch) >= quota or added + len(batch) >= limit: break
            got = db.insert(TABLE, batch, upsert_on="lead_key", ignore=True) if batch else []
            added += len(got)
            log(f"{city} · {niche}: {len(rows)} found, +{len(got)} new")
        except Exception as ex:
            log(f"{city} · {niche}: failed: {ex}")
        if not gkey: time.sleep(5)              # be polite to the free Overpass servers
    return added


# ------------------------------------------------------------------ 2 · qualify
def _fetch(url: str, timeout=12) -> tuple[int, str, str]:
    r = requests.get(url, headers={"User-Agent": UA, "Accept": "text/html"}, timeout=timeout, allow_redirects=True, verify=False)
    return r.status_code, r.text[:1_500_000], r.url


def _contact_email(html: str, url: str) -> str | None:
    sdom = domain_of(url)
    em = find_emails(html, sdom)
    if em: return em[0]
    links = re.findall(r'href=["\']([^"\']+)["\']', html or "", re.I)
    cands = []
    for h in links:
        if h.lower().startswith(("mailto:", "tel:", "javascript:", "#")) or not re.search(r"contact|about|reach", h, re.I): continue
        u = urllib.parse.urljoin(url, h)
        if domain_of(u) == sdom and u not in cands: cands.append(u)
    for u in cands[:2]:
        try:
            em = find_emails(_fetch(u)[1], sdom)
            if em: return em[0]
        except Exception:
            continue
    return None


def _no_site_findings(lead: dict, segment: str, social_dom: str = "") -> list[dict]:
    cat = niche_label(lead.get("category")); city = lead.get("city") or "your city"
    F = []
    if segment == "social_only":
        F.append({"severity": "high", "title": f"Only a {social_name(social_dom)} page", "fix": "A website of your own that you control, linked from that page."})
    elif segment == "unreachable":
        F.append({"severity": "high", "title": "The website didn't open when we tried it", "fix": "Fix the hosting or domain so customers who search for you don't hit an error."})
    else:
        F.append({"severity": "high", "title": "No website of your own", "fix": "A simple, fast site with your services, prices, photos and timings."})
    F.append({"severity": "medium", "title": f"People search for {cat} in {city} on Google", "fix": "A site with the right page titles helps you show up beyond your map pin."})
    F.append({"severity": "medium", "title": "No one-tap way to enquire online", "fix": "A WhatsApp button and a call button on every page."})
    if lead.get("rating") and (lead.get("reviews") or 0) >= 10:
        F.append({"severity": "low", "title": f"Your {lead['rating']}★ from {lead['reviews']} reviews isn't shown anywhere you control", "fix": "Show your reviews on your own site."})
    return F


def _tier(segment: str, score: int | None, lead: dict, demo: bool = False) -> str:
    rev = lead.get("reviews") or 0
    if segment in ("no_website", "social_only") and demo and (rev >= 20 or lead.get("email") or wa_number(lead.get("whatsapp_number") or lead.get("phone"))): return "A"
    if segment == "weak_site" and (score or 100) <= 50: return "A"
    if segment == "weak_site" and (score or 100) >= 65: return "C"
    return "B"


def qualify(limit: int | None = None, ids: list[int] | None = None, log=print) -> int:
    import urllib3
    urllib3.disable_warnings()
    from .audit import analyse, measure_both
    from .capture import launch_args
    c = cfg(); db = DB(); la = launch_args()
    limit = limit or c["qualify_per_run"]
    params = {"select": "*", "order": "id.asc", "limit": limit}
    if ids: params["id"] = f"in.({','.join(map(str, ids))})"
    else: params["outreach_status"] = "eq.new"
    rows = db.select(TABLE, params)
    done = 0

    def upd(lead: dict, patch: dict) -> bool:
        """Save; a website already used by another lead means a branch of a chain or a duplicate: skip it."""
        try:
            db.update(TABLE, {"id": lead["id"]}, patch); return True
        except RuntimeError as ex:
            if "lead_key" not in str(ex) or "lead_key" not in patch: raise
            p2 = {k: v for k, v in patch.items() if k not in ("lead_key",)}
            p2.update({"outreach_status": "skipped", "error": "Same website as another lead in your list (a branch of a chain, or a duplicate)"})
            db.update(TABLE, {"id": lead["id"]}, p2); log(f"{lead['business_name']}: same website as another lead, skipped"); return False
    for lead in rows:
        name = lead["business_name"]; patch: dict = {"qualified_at": now(), "error": None}
        if clean_name(name).lower() in JUNK_NAMES or len(clean_name(name)) < 2:
            upd(lead, dict(patch, outreach_status="skipped", error="Not a business name (the scraper picked up page text)")); continue
        try:
            if not lead.get("token"): patch["token"] = lead["token"] = secrets.token_urlsafe(16)
            if not lead.get("lead_key"): patch["lead_key"] = lead_key(name, lead.get("city"), lead.get("website_url"))
            if db.suppressed(lead.get("email"), lead.get("whatsapp_number") or lead.get("phone")):
                upd(lead, dict(patch, outreach_status="opted_out", opted_out=True)); continue
            work = WORK / lead["token"]; work.mkdir(parents=True, exist_ok=True)
            url = norm_url(lead.get("website_url")); dom = domain_of(url) if url else ""
            segment, score, findings, metrics, email = None, None, [], None, lead.get("email")
            if url and not is_social(dom):
                try:
                    st, html0, final = _fetch(url)
                    if st in (401, 403, 406, 429, 999):
                        raise PermissionError("site blocks automated checks")
                except PermissionError:
                    upd(lead, dict(patch, outreach_status="skipped", error="Their site blocks automated checks; review it by hand."))
                    log(f"{name}: site blocks checks, skipped"); continue
                except Exception:
                    st, html0, final = 0, "", url
                if not st or st >= 500 or st == 404:
                    segment = "unreachable"
                else:
                    mob, desk, html = asyncio.run(asyncio.wait_for(measure_both(final, work, la, 45000), 150))
                    rep = analyse(final, mob, desk)
                    score, findings = rep["score"], rep["findings"]
                    metrics = {"lcp": round((mob.get("lcp") or mob.get("load") or 0) / 1000, 1), "mb": round(mob.get("bytes", 0) / 1e6, 1),
                               "https": rep["metrics"]["https"], "mobile_ok": bool(mob.get("viewport")) and not mob.get("overflow"),
                               "seo_basics": bool(desk.get("title") and desk.get("description")), "wa_or_call": bool(mob.get("whatsapp") or mob.get("tel"))}
                    email = email or _contact_email(html or html0, final)
                    high = any(f["severity"] == "high" for f in findings)
                    segment = "good_site" if (score >= c["good_score"] and not high) else "weak_site"
            else:
                segment = "social_only" if dom else "no_website"
            if segment != "weak_site" and segment != "good_site":
                findings = _no_site_findings(lead, segment, dom)
            patch.update({"segment": segment, "score": score, "findings": findings, "metrics": metrics, "email": email,
                          "website_available": segment in ("weak_site", "good_site")})
            if segment == "good_site":
                upd(lead, dict(patch, outreach_status="skipped_good_site")); log(f"{name}: good site ({score}), left alone"); continue
            if not (email or wa_number(lead.get("whatsapp_number") or lead.get("phone"))):
                upd(lead, dict(patch, outreach_status="no_contact")); log(f"{name}: {segment}, but no email or mobile number"); continue
            shots = {}
            for k, f in (("desktop", "d-home-0.jpg"), ("mobile", "m-home-0.jpg")):
                if (work / f).exists(): shots[k] = r2_put(f"p/{lead['token']}/{k}.jpg", work / f, "image/jpeg", "public, max-age=604800")
            try: shots.update(build_demo(lead, work, la))
            except Exception as ex: log(f"{name}: demo website failed: {ex}")
            patch.update({"shots": shots, "tier": _tier(segment, score, dict(lead, email=email), bool(shots.get("demo"))), "outreach_status": "qualified"})
            if not upd(lead, patch): continue
            db.event(lead["id"], "qualified", {"segment": segment, "score": score})
            done += 1
            log(f"{name}: {segment}" + (f" · score {score}" if score is not None else "") + f" · tier {patch['tier']}")
        except Exception as ex:
            log(f"{name}: failed: {ex}")
            try: db.update(TABLE, {"id": lead["id"]}, {"outreach_status": "failed", "error": str(ex)[:500], "qualified_at": now()})
            except Exception as ex2: log(f"{name}: couldn't save the failure: {ex2}")
    return done


# ------------------------------------------------------------------ 3 · video (tier A, private, never posted)
def nosite_reel(pdir: Path, lead: dict) -> dict:
    """Private 30-second video for a business without a (working) website."""
    from .templates import _brand, _wa
    import zlib
    pj = load(pdir / "project.json"); brand = _brand(pj); num, _ = _wa(brand)
    bname = biz(lead); cat = niche_label(lead.get("category")); city = lead.get("city") or "your city"
    scenes = [{"type": "hook", "beats": 6, "bg": "ink", "fx": "grid", "kicker": "Made just for you", "lines": [f"Hi {bname},", "we made you", "^a demo website.^"], "size": 18, "textFx": "blur"},
              {"type": "search", "beats": 8, "bg": "paper", "in": "iris", "chip": "Every day on Google", "query": f"{cat} in {city}",
               "result": {"url": "your-website.in", "title": f"{bname} · {city}", "desc": "Services, prices, photos, timings and a WhatsApp button.", "links": ["Services", "Book", "Contact"]},
               "lines": ["Customers search", "*before they visit.*"], "size": 12}]
    if lead.get("rating") and (lead.get("reviews") or 0) >= 10:
        scenes.append({"type": "bigNumber", "beats": 7, "bg": "accent2", "in": "push", "chip": "Your Google rating", "value": float(lead["rating"]), "decimals": 1, "suffix": "★",
                       "lines": [f"from {lead['reviews']} reviews"], "body": "Customers already love you. A website puts that in front of new ones."})
    scenes += [{"type": "browser", "beats": 8, "bg": "paper", "in": "circle", "drop": True, "image": "captures/d-home-0.jpg", "url": "demo website", "titlePos": "bottom",
                "chip": "Demo · not live yet", "lines": ["Here's", f"*{bname}* online."], "size": 12},
               {"type": "split", "beats": 7, "bg": "ink", "in": "wipeUp", "device": "phone", "image": "captures/m-home-0.jpg", "chip": "On a phone",
                "lines": ["One tap to", "*WhatsApp you.*"], "size": 12},
               {"type": "checklist", "beats": 8, "bg": "accent2", "in": "diag", "icon": "spark", "lines": ["What it", "*does for you*"],
                "items": ["Shows up when people search", "Services, prices, timings", "WhatsApp and call buttons", "Your reviews, front and centre"]},
               {"type": "waCta", "beats": 9, "bg": "paper", "in": "pushUp", "chip": "Free, no obligation", "lines": ["Want the", "*full plan?*"],
                "message": f"Hi OddLambda, can you share the plan for {bname}?", "reply": "Of course! Sending it today.", "number": num or None, "size": 12},
               {"type": "outro", "beats": 7, "bg": "paper", "in": "circle", "impact": True, "chip": "Reply to this message", "url": brand.get("website", "oddlambda.com")}]
    pal = {"ink": "#101114", "paper": "#F5F4F0", "accent": "#FF5A36", "accent2": "#23262E"}
    pj.setdefault("style", {}).setdefault("palette", pal); pj["style"].setdefault("type", {"display": "space", "text": "Geist"}); save(pdir / "project.json", pj)
    reel = {"bpm": 112, "music": {"preset": "minimal", "seed": 500 + (zlib.crc32(pdir.name.encode()) % 400), "key": "E"},
            "hud": {"label": f"For {bname}", "counter": False, "progress": True}, "meta": {"hook": f"Hi {bname}", "private": True}, "scenes": scenes}
    save(pdir / "reel.json", reel)
    return reel


def video(limit: int | None = None, ids: list[int] | None = None, log=print) -> int:
    from .produce import reel as render_reel
    from .templates import audit as audit_tpl
    c = cfg(); db = DB()
    params = {"select": "*", "order": "qualified_at.desc", "limit": limit or c["tier_a_per_run"], "video_url": "is.null"}
    if ids: params["id"] = f"in.({','.join(map(str, ids))})"
    else: params.update({"tier": "eq.A", "outreach_status": "eq.qualified"})
    n = 0
    for lead in db.select(TABLE, params):
        try:
            work = WORK / lead["token"]
            pdir = WORK / "_videos" / (slugify(lead["business_name"])[:40] + "-" + lead["token"][:6])
            (pdir / "captures").mkdir(parents=True, exist_ok=True); (pdir / "assets").mkdir(exist_ok=True)
            sh = lead.get("shots") or {}
            weak = lead.get("segment") == "weak_site"
            if not weak and not sh.get("demo_desktop"): raise RuntimeError("no demo website for this business type, so no video")
            for f, key, local in (("d-home-0.jpg", "desktop" if weak else "demo_desktop", "d-home-0.jpg" if weak else "demo-d.jpg"),
                                  ("m-home-0.jpg", "mobile" if weak else "demo_mobile", "m-home-0.jpg" if weak else "demo-m.jpg")):
                src = work / local
                if not src.exists() and sh.get(key):
                    work.mkdir(parents=True, exist_ok=True)
                    src.write_bytes(requests.get(sh[key], timeout=60).content)
                if src.exists(): shutil.copy(src, pdir / "captures" / f)
            save(pdir / "project.json", {"name": biz(lead), "slug": pdir.name, "brand": "oddlambda", "url": lead.get("website_url") or "",
                                         "kind": "audit", "private": True, "facts": []})
            if weak:
                save(pdir / "captures" / "audit.json", {"url": lead.get("website_url"), "score": lead.get("score"), "findings": lead.get("findings") or []})
                audit_tpl(pdir, True)
            else:
                nosite_reel(pdir, lead)
            res = render_reel(pdir)
            url = r2_put(f"p/{lead['token']}/video.mp4", Path(res["video"]), "video/mp4", "public, max-age=604800")
            db.update(TABLE, {"id": lead["id"]}, {"video_url": url}); db.event(lead["id"], "video")
            n += 1; log(f"{lead['business_name']}: video ready")
        except Exception as ex:
            db.update(TABLE, {"id": lead["id"]}, {"error": f"video: {str(ex)[:400]}"}); log(f"{lead['business_name']}: video failed: {ex}")
    return n


def _beacon(token: str) -> str:
    sb_url = (os.environ.get("SUPABASE_URL") or os.environ.get("NEXT_PUBLIC_SUPABASE_URL") or "").rstrip("/")
    anon = os.environ.get("SUPABASE_ANON_KEY") or os.environ.get("NEXT_PUBLIC_SUPABASE_ANON_KEY") or ""
    if not (sb_url and anon): return ""
    return ("<script>try{if(!navigator.webdriver&&!/[?&]preview/.test(location.search))setTimeout(function(){fetch(%s+'/rest/v1/rpc/log_view',"
            "{method:'POST',headers:{apikey:%s,Authorization:'Bearer '+%s,'Content-Type':'application/json'},body:JSON.stringify({p_token:%s})})},1500)}catch(e){}</script>"
            % (json.dumps(sb_url), json.dumps(anon), json.dumps(anon), json.dumps(token)))


async def _shoot_html(html_path: Path, out: Path, launch_args: list[str]):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=launch_args)
        try:
            for mobile in (False, True):
                ctx = await b.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1440, "height": 900}, device_scale_factor=2 if mobile else 1)
                pg = await ctx.new_page(); await pg.goto(html_path.as_uri() + "?preview=1", wait_until="load", timeout=60000)
                await pg.wait_for_timeout(4500)                      # 3D templates need a moment to load and draw
                await pg.screenshot(path=str(out / ("demo-m.jpg" if mobile else "demo-d.jpg")), type="jpeg", quality=82)
                await ctx.close()
        finally:
            await b.close()


def build_demo(lead: dict, work: Path, launch_args: list[str]) -> dict:
    """Personalised live demo website (gym, interior, restaurant/café, real estate). Returns {demo, demo_desktop, demo_mobile} URLs."""
    src = demo_html(lead)
    if not src: return {}
    try: sync_demo_assets(demo_kind(lead))
    except Exception: pass
    work.mkdir(parents=True, exist_ok=True)
    src = src.replace("</body>", _beacon(lead["token"]) + "</body>")
    f = work / "demo.html"; f.write_text(src, encoding="utf-8")
    asyncio.run(_shoot_html(f, work, launch_args))
    out = {"demo": r2_put(f"p/{lead['token']}/demo/index.html", src.encode("utf-8"), "text/html; charset=utf-8"),
           "demo_kind": demo_kind(lead)}
    for k, fn in (("demo_desktop", "demo-d.jpg"), ("demo_mobile", "demo-m.jpg")):
        if (work / fn).exists(): out[k] = r2_put(f"p/{lead['token']}/{fn}", work / fn, "image/jpeg", "public, max-age=604800")
    return out


def _pslug(item: dict) -> str:
    return slugify(item.get("name") or domain_of(norm_url(item.get("url"))))[:40]


def portfolio_url(item: dict) -> str:
    return os.environ.get("R2_PUBLIC_URL", "").rstrip("/") + f"/portfolio/{_pslug(item)}.jpg"


def portfolio(force=False, log=print) -> int:
    """Screenshot your own client sites once (they appear on every review page). Re-shoot with --force after a redesign."""
    from .capture import launch_args
    items = cfg().get("portfolio") or []
    todo = []
    for it in items:
        if not it.get("url"): continue
        if not force:
            try:
                if requests.head(portfolio_url(it), timeout=15).status_code == 200: continue
            except Exception:
                pass
        todo.append(it)
    if not todo: return 0

    async def shoot():
        from playwright.async_api import async_playwright
        async with async_playwright() as pw:
            b = await pw.chromium.launch(args=launch_args())
            for it in todo:
                try:
                    ctx = await b.new_context(viewport={"width": 1440, "height": 900})
                    pg = await ctx.new_page()
                    await pg.goto(norm_url(it["url"]), wait_until="load", timeout=60000)
                    await pg.wait_for_timeout(int(it.get("wait", 7000)))          # 3D sites need a moment
                    f = WORK / "_portfolio" / f"{_pslug(it)}.jpg"; f.parent.mkdir(parents=True, exist_ok=True)
                    await pg.screenshot(path=str(f), type="jpeg", quality=84)
                    r2_put(f"portfolio/{_pslug(it)}.jpg", f, "image/jpeg", "public, max-age=86400")
                    log(f"portfolio: {it.get('name')} captured")
                    await ctx.close()
                except Exception as ex:
                    log(f"portfolio: {it.get('name')} failed: {ex}")
            await b.close()
    asyncio.run(shoot())
    return len(todo)


# ------------------------------------------------------------------ 4 · the private review page
# ------------------------------------------------------------------ live demo websites (premium templates, personalised per lead)
DEMOS = Path(__file__).resolve().parent / "demos"
DEMO_KINDS = {
    "gym": r"\bgym|fitness|crossfit|yoga|pilates|zumba|martial|mma|boxing|workout|dance_yoga",
    "interior": r"interior|architect|furniture|decor|modular|carpent|false ceiling|wallpaper|pvc panel",
    "cafe": r"\bcaf[eé]|coffee|espresso|roaster|\btea\b|chai|bakery|bake|patisserie|dessert|brew",
    "restaurant": r"restaurant|dhaba|kitchen|food|eatery|bistro|caterer|sweets|mithai|pizza|biryani|dine|diner|grill|bar\b",
    "realestate": r"real.?estate|realty|realtor|property|properties|estate agent|builder|developer|homes|housing|infra",
}


DEMO_CFG = BRANDS / "oddlambda" / "demos.json"          # extra demo types added in Studio → Demos: {"kinds": {key: {"label", "match"}}}
DEMO_ASSETS = BRANDS / "oddlambda" / "demo-assets"       # photos/models a template uses, at {{ASSETS}}/<file>


def demo_kinds() -> dict:
    kinds = dict(DEMO_KINDS)
    try:
        for k, v in (load(DEMO_CFG).get("kinds") or {}).items() if DEMO_CFG.exists() else []:
            if v.get("match"): kinds = {k: v["match"], **{a: b for a, b in kinds.items() if a != k}} if v.get("first") else {**kinds, k: v["match"]}
    except Exception:
        pass
    return {k: v for k, v in kinds.items() if (DEMOS / f"{k}.html").exists()}


def demo_kind(lead: dict) -> str | None:
    text = f"{lead.get('category') or ''} {lead.get('business_name') or ''}".lower()
    cat = (lead.get("category") or "").lower()
    kinds = demo_kinds()
    for k, rx in kinds.items():               # the category decides first, the name only if the category is unknown
        if re.search(rx, cat): return k
    for k, rx in kinds.items():
        if re.search(rx, text): return k
    return None


def demo_assets_url(kind: str, local: bool = False) -> str:
    if local: return f"/files/brands/oddlambda/demo-assets/{kind}"
    return os.environ.get("R2_PUBLIC_URL", "").rstrip("/") + f"/demo-assets/{kind}"


_ASSETS_SYNCED: set = set()
def sync_demo_assets(kind: str):
    """Upload a template's photos/models to R2 once (skips files already there with the same size)."""
    d = DEMO_ASSETS / kind
    if kind in _ASSETS_SYNCED or not d.exists(): return
    for f in sorted(d.rglob("*")):
        if not f.is_file(): continue
        url = demo_assets_url(kind) + "/" + f.relative_to(d).as_posix()
        try:
            h = requests.head(url, timeout=15)
            if h.status_code == 200 and int(h.headers.get("content-length", -1)) == f.stat().st_size: continue
        except Exception:
            pass
        from .host import TYPES
        r2_put(f"demo-assets/{kind}/{f.relative_to(d).as_posix()}", f, TYPES.get(f.suffix.lower(), {".webp": "image/webp", ".glb": "model/gltf-binary", ".webm": "video/webm", ".svg": "image/svg+xml"}.get(f.suffix.lower(), "application/octet-stream")), "public, max-age=604800")
    _ASSETS_SYNCED.add(kind)


def _split_name(name: str, extra: str) -> tuple[str, str]:
    w = name.split()
    if len(w) == 1: return name, extra
    best, cut = 10**9, 1
    for i in range(1, len(w)):
        d = abs(len(" ".join(w[:i])) - len(" ".join(w[i:])))
        if d < best: best, cut = d, i
    return " ".join(w[:cut]), " ".join(w[cut:])


def demo_html(lead: dict, kind: str | None = None, local_assets: bool = False) -> str | None:
    kind = kind or demo_kind(lead)
    if not kind or not (DEMOS / f"{kind}.html").exists(): return None
    e = htmllib.escape
    name = biz(lead)
    from .templates import _brand
    brand = _brand({"brand": "oddlambda"})
    num = re.sub(r"\D", "", (brand.get("contact") or {}).get("whatsapp", "") or os.environ.get("WHATSAPP_NUMBER", ""))
    wa = f"https://wa.me/{num}?text=" + urllib.parse.quote(f"Hi OddLambda, I saw the demo website for {name}. Can we talk?") if num else "https://oddlambda.com"
    cat = f"{lead.get('category') or ''} {lead.get('business_name') or ''}".lower()
    sub = {"gym": "Gym", "interior": "Interiors", "realestate": "Realty", "cafe": "Café",
           "restaurant": "Café" if re.search(r"caf[eé]|coffee|tea|chai", cat) else "Bakery" if re.search(r"bak", cat) else "Kitchen"}.get(kind, "")
    l1, l2 = _split_name(name, sub)
    city = lead.get("city") or ""
    addr = (lead.get("address") or "").strip() or city
    area = addr.split(",")[0].strip() if addr and len(addr.split(",")[0]) > 2 else city
    rating = (f'<span class="rating">★ {lead["rating"]} on Google, {lead.get("reviews") or 0} reviews</span>'
              if lead.get("rating") and (lead.get("reviews") or 0) >= 5 else "")
    vals = {"NAME": e(name), "NAME_L1": e(l1), "NAME_L2": e(l2), "CITY": e(city), "AREA": e(area or city or "your area"), "ADDRESS": e(addr or "Your address here"),
            "PHONE": e(lead.get("phone") or "Your number here"), "RATING": rating, "WA": e(wa), "KIND": e(sub.lower() if kind == "restaurant" else sub),
            "YEAR": str(dt.date.today().year), "NAME_UP": e(name.upper()), "CITY_UP": e(city.upper()),
            "ASSETS": demo_assets_url(kind, local_assets), "CATEGORY": e(niche_label(lead.get("category")))}
    src = (DEMOS / f"{kind}.html").read_text(encoding="utf-8")
    return re.sub(r"\{\{([A-Z0-9_]+)\}\}", lambda m: vals.get(m.group(1), ""), src)


def inspiration(kind: str, n: int = 3) -> list[dict]:
    """Reference sites saved in Studio → Demo websites for this business type (only those marked to show, by default all with a link)."""
    f = BRANDS / "oddlambda" / "demo-refs" / kind / "refs.json"
    if not f.exists(): return []
    out = []
    for r in load(f):
        if not r.get("url") or r.get("show") is False: continue
        out.append({"url": norm_url(r["url"]), "domain": domain_of(norm_url(r["url"])), "why": r.get("public_note") or ""})
    return out[:n]


def page_html(lead: dict, brand: dict) -> str:
    e = htmllib.escape
    sb_url = (os.environ.get("SUPABASE_URL") or os.environ.get("NEXT_PUBLIC_SUPABASE_URL") or "").rstrip("/")
    anon = os.environ.get("SUPABASE_ANON_KEY") or os.environ.get("NEXT_PUBLIC_SUPABASE_ANON_KEY") or ""
    bn = e(biz(lead)); seg = lead.get("segment") or ""; shots = lead.get("shots") or {}
    num = re.sub(r"\D", "", (brand.get("contact") or {}).get("whatsapp", "") or os.environ.get("WHATSAPP_NUMBER", ""))
    wa_text = urllib.parse.quote(f"Hi OddLambda, I saw the review for {biz(lead)}. Can we talk?")
    wa = f"https://wa.me/{num}?text={wa_text}" if num else "https://oddlambda.com"
    site = brand.get("website", "oddlambda.com")
    sev_col = {"high": "#E5482E", "medium": "#E8A33D", "low": "#8C8F98"}
    def _li(f: dict) -> str:
        metric = f'<span class="m">{e(str(f["metric"]))} {e(f.get("unit") or "")}</span>' if f.get("metric") is not None else ""
        return (f'<li><i style="background:{sev_col.get(f.get("severity"), "#8C8F98")}"></i><div><b>{e(f.get("title", ""))}</b>{metric}'
                f'<p>{e(f.get("fix") or f.get("text") or "")}</p></div></li>')
    items = "".join(_li(f) for f in (lead.get("findings") or [])[:6])
    demo = shots.get("demo") if isinstance(shots.get("demo"), str) else None
    if seg == "weak_site":
        intro = (f"We opened your website on a phone and on a laptop and measured what a visitor experiences. "
                 f"Here is what we found, in plain words, with how to fix each one.")
        head = f"A quick check of <em>{bn}</em>’s website"
        score = lead.get("score")
        score_html = f'<div class="score"><svg viewBox="0 0 36 36"><circle cx="18" cy="18" r="15.9" pathLength="100" class="bg"/><circle cx="18" cy="18" r="15.9" pathLength="100" class="fg" style="stroke-dasharray:{score} 100"/></svg><b>{score}<small>/100</small></b></div>' if score is not None else ""
    else:
        searched = f"People in {e(lead.get('city') or 'your city')} search for {e(niche_label(lead.get('category')))} on Google every day."
        intro = (f"{searched} We built a demo website for {bn} so you can see what yours could look like. Open it on your phone."
                 if demo else f"{searched} Here is what a website of your own would do for {bn}.")
        head = f"<em>{bn}</em>, online" if seg != "unreachable" else f"<em>{bn}</em>’s website didn’t open"
        score_html = ""
    today = "".join(f'<img src="{e(shots[k])}" alt="" class="{k}">' for k in ("desktop", "mobile") if isinstance(shots.get(k), str)) if seg == "weak_site" else ""
    today_html = f'<section><h2>What visitors see today</h2><div class="shots">{today}</div></section>' if today else ""
    demo_html_ = ""
    if demo:
        dimg = shots.get("demo_mobile") if isinstance(shots.get("demo_mobile"), str) else ""
        demo_html_ = (f'<section class="demo"><div class="dtext"><h2>{"Your demo website" if seg != "weak_site" else "What a fresh site could look like"}</h2>'
                      f'<p>A working demo with your name on it, made only for {bn}. Scroll it on your phone: your real photos, services and prices would go in.</p>'
                      f'<a class="btn dark" href="{e(demo)}">Open your demo website</a></div>'
                      + (f'<a class="phone" href="{e(demo)}"><img src="{e(dimg)}" alt="Your demo website on a phone"></a>' if dimg else "") + '</section>')
    vid = f'<section><h2>A 30-second walkthrough</h2><video src="{e(lead["video_url"])}" controls playsinline preload="metadata"></video></section>' if lead.get("video_url") else ""
    port = [it for it in (cfg().get("portfolio") or []) if it.get("url")]
    work_html = ""
    if port:
        cards = "".join(f'<a class="pf" href="{e(norm_url(it["url"]))}"><img src="{e(portfolio_url(it))}" alt="" loading="lazy" onerror="this.style.display=\'none\'">'
                        f'<b>{e(it.get("name", ""))}</b><span>{e(it.get("what", ""))}</span></a>' for it in port[:3])
        work_html = f'<section><h2>Websites we\'ve built</h2><div class="pfs">{cards}</div></section>'
    insp_html = ""
    kind = shots.get("demo_kind") or demo_kind(lead)
    insp = inspiration(kind) if kind else []
    if insp:
        rows = "".join(f'<li><a href="{e(r["url"])}" target="_blank" rel="noopener nofollow">{e(r["domain"])}</a>'
                       + (f'<span>{e(r["why"])}</span>' if r.get("why") else "") + "</li>" for r in insp)
        what = {"realestate": "real estate and architecture", "cafe": "café and coffee", "restaurant": "restaurant", "gym": "fitness", "interior": "interior design"}.get(kind, "")
        insp_html = (f'<section><h2>Websites in this style</h2><p class="small">A few of the best {what} websites from around the world. '
                     f'They show the kind of website {bn} could have.</p>'
                     f'<ul class="insp">{rows}</ul></section>')
    proof = "".join(f"<li>{e(p)}</li>" for p in cfg().get("proof_points") or [])
    proof_html = (f'<section><h2>Recent work</h2><ul class="proof">{proof}</ul></section>' if proof else "") + work_html
    date = dt.date.today().strftime("%d %b %Y")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow,noarchive"><title>For {bn} · OddLambda</title>
<meta property="og:title" content="A quick review for {bn}"><meta property="og:description" content="Prepared by OddLambda">
{f'<meta property="og:image" content="{e(shots.get("demo_desktop") or shots["desktop"])}">' if isinstance(shots.get("demo_desktop") or shots.get("desktop"), str) else ""}
<style>
:root{{--ink:#15161A;--paper:#F5F4F0;--card:#fff;--acc:#FF5A36;--mute:#6B6E76;--line:#E3E1DA}}
@media (prefers-color-scheme:dark){{:root{{--ink:#F1F0EC;--paper:#121316;--card:#1B1D21;--mute:#A0A3AA;--line:#2A2D33}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 Inter,Segoe UI,system-ui,sans-serif}}
.w{{max-width:860px;margin:0 auto;padding:28px 16px 80px}}header{{display:flex;flex-wrap:wrap;gap:6px 16px;justify-content:space-between;align-items:center;font-size:13px;color:var(--mute)}}
header b{{color:var(--ink);font-size:15px}}h1{{font-size:clamp(32px,6vw,54px);line-height:1.02;letter-spacing:-.03em;margin:36px 0 14px}}h1 em{{font-style:normal;color:var(--acc)}}
.lead{{font-size:18px;color:var(--mute);max-width:40em}}section{{margin-top:44px}}h2{{font-size:20px;margin:0 0 14px}}
.score{{position:relative;width:110px;height:110px;margin-top:18px}}.score svg{{width:100%;transform:rotate(-90deg)}}.score circle{{fill:none;stroke-width:3.2}}
.score .bg{{stroke:var(--line)}}.score .fg{{stroke:var(--acc);stroke-linecap:round}}.score b{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:30px}}.score small{{font-size:12px;color:var(--mute);font-weight:500;margin-left:2px}}
.shots{{display:flex;gap:14px;align-items:flex-start}}.shots img{{border-radius:14px;border:1px solid var(--line);background:var(--card)}}.shots .desktop{{width:72%;}}.shots .mobile{{width:24%}}
ul.f{{list-style:none;padding:0;margin:0;display:grid;gap:12px}}ul.f li{{display:flex;gap:12px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px}}
ul.f i{{flex:none;width:10px;height:10px;border-radius:50%;margin-top:8px}}ul.f p{{margin:4px 0 0;color:var(--mute);font-size:15px}}.m{{margin-left:8px;font-weight:700;color:var(--acc)}}
video{{width:100%;max-width:380px;border-radius:16px;background:#000}}.steps{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}}.steps div{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px}}.steps b{{display:block;color:var(--acc)}}
.cta{{background:var(--ink);color:var(--paper);border-radius:22px;padding:28px}}.cta h2{{font-size:26px;margin:0 0 8px}}.cta p{{opacity:.75;margin:0 0 18px}}
.btn{{display:inline-block;background:#25D366;color:#fff;text-decoration:none;font-weight:700;border-radius:999px;padding:14px 22px;margin:4px 8px 4px 0}}.btn.o{{background:transparent;border:1px solid currentColor;color:inherit}}
.demo{{display:grid;grid-template-columns:1.2fr .8fr;gap:24px;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:22px;padding:24px}}
.demo p{{color:var(--mute);margin:0 0 16px}}.btn.dark{{background:var(--ink);color:var(--paper)}}
.phone img{{width:100%;max-width:240px;display:block;margin:0 auto;border-radius:28px;border:6px solid var(--ink);box-shadow:0 20px 50px rgba(0,0,0,.18)}}
.pfs{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}.pf{{text-decoration:none;color:inherit;background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}}
.pf img{{width:100%;aspect-ratio:16/10;object-fit:cover;object-position:top}}.pf b{{padding:10px 12px 0}}.pf span{{padding:0 12px 12px;color:var(--mute);font-size:14px}}
.insp{{list-style:none;padding:0;margin:0;display:grid;gap:8px}}.insp li{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px;display:grid;gap:2px}}
.insp a{{font-weight:600;color:var(--ink)}}.insp span{{color:var(--mute);font-size:14px}}.small{{color:var(--mute);font-size:15px;margin:-6px 0 14px}}
.proof{{padding-left:18px}}footer{{margin-top:50px;font-size:13px;color:var(--mute)}}#optout button{{font:inherit;background:none;border:1px solid var(--line);color:var(--mute);border-radius:8px;padding:8px 12px;cursor:pointer}}
@media(max-width:640px){{.demo{{grid-template-columns:1fr}}.pfs{{grid-template-columns:1fr}}.shots{{flex-direction:column}}.shots .desktop,.shots .mobile{{width:100%}}.shots .mobile{{max-width:260px}}.steps{{grid-template-columns:1fr}}}}
</style></head><body><div class="w">
<header><b>OddLambda</b><span>Prepared for {bn} · {date}</span></header>
<h1>{head}</h1><p class="lead">{intro}</p>{score_html}
{"" if seg == "weak_site" else demo_html_}
{today_html}
<section><h2>{"What we found" if seg == "weak_site" else "Why it matters"}</h2><ul class="f">{items}</ul></section>
{demo_html_ if seg == "weak_site" else ""}
{vid}
{insp_html}
<section><h2>How we'd do it</h2><div class="steps"><div><b>1 · Plan</b>A free 15-minute call: your services, customers and what you want people to do.</div>
<div><b>2 · Build</b>{"A fast, mobile-first site that fixes the points above." if seg == "weak_site" else "A fast, mobile-first site with WhatsApp and call buttons."}</div>
<div><b>3 · Get found</b>Page titles, Google basics and a link from your map listing.</div></div></section>
{proof_html}
<section class="cta"><h2>Want the full plan?</h2><p>Free and no obligation. Message us and we'll send it over.</p>
<a class="btn" href="{wa}" id="wa">WhatsApp OddLambda</a><a class="btn o" href="https://{e(site)}">{e(site)}</a></section>
<footer><p>{"Measured once from our connection; real-world numbers vary. " if seg == "weak_site" else ""}This page is private and made only for {bn}. It is not listed on search engines.</p>
<p id="optout">Not interested? <button type="button" onclick="optOut()">Don't contact me again</button> <span id="oo"></span></p></footer>
</div>
<script>
const T={json.dumps(lead["token"])},U={json.dumps(sb_url)},K={json.dumps(anon)};
function rpc(fn){{if(!U||!K)return Promise.resolve();return fetch(U+"/rest/v1/rpc/"+fn,{{method:"POST",headers:{{apikey:K,Authorization:"Bearer "+K,"Content-Type":"application/json"}},body:JSON.stringify({{p_token:T}})}});}}
try{{if(!navigator.webdriver&&!/[?&]preview/.test(location.search))setTimeout(()=>rpc("log_view"),1500);}}catch(e){{}}
function optOut(){{rpc("opt_out").then(()=>{{document.getElementById("oo").textContent="Done. We won't contact you again.";}}).catch(()=>{{document.getElementById("oo").textContent="Please reply STOP to our message instead.";}});}}
if(location.hash==="#optout")document.getElementById("optout").scrollIntoView();
if(/[?&]preview/.test(location.search))document.querySelectorAll('a[href*="/demo/"]').forEach(function(a){{a.href+=(a.href.indexOf("?")<0?"?":"&")+"preview=1";}});
</script></body></html>"""


def pages(limit: int | None = None, ids: list[int] | None = None, log=print) -> int:
    from .templates import _brand
    db = DB(); brand = _brand({"brand": "oddlambda"})
    params = {"select": "*", "order": "qualified_at.desc", "limit": limit or 200}
    if ids: params["id"] = f"in.({','.join(map(str, ids))})"
    else: params["outreach_status"] = "eq.qualified"
    n = 0
    for lead in db.select(TABLE, params):
        try:
            url = r2_put(f"p/{lead['token']}/index.html", page_html(lead, brand).encode("utf-8"), "text/html; charset=utf-8")
            db.update(TABLE, {"id": lead["id"]}, {"page_url": url}); n += 1
        except Exception as ex:
            log(f"{lead['business_name']}: page failed: {ex}")
    log(f"{n} review pages online")
    return n


# ------------------------------------------------------------------ 5 · draft the messages (honest, short, specific)
_GEM_OFF: set = set()          # models that hit the free-tier limit (or don't exist) during this run


def _gemini(prompt: str, models: list[str]) -> dict | None:
    """One try per model; a model that answers 429 (free-tier limit) or 404 is skipped for the rest of the run,
    so a busy day falls back to the templates in seconds instead of waiting."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key: return None
    first = [os.environ["GEMINI_MODEL"]] if os.environ.get("GEMINI_MODEL") else []
    for m in first + [x for x in models if x not in first]:
        if m in _GEM_OFF: continue
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", params={"key": key}, timeout=35,
                              json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.6, "responseMimeType": "application/json"}})
            if r.status_code in (404, 429, 403): _GEM_OFF.add(m); continue
            if r.status_code != 200: continue
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            d = json.loads(re.sub(r"^```(json)?|```$", "", txt.strip()))
            if d.get("subject") and d.get("email") and d.get("whatsapp"): return d
        except Exception:
            continue
    return None


PLAIN = {"Not secure": "browsers mark it “Not secure”", "Slow on mobile": "it takes about {m} seconds to show on a phone",
         "Slower than ideal on mobile": "it takes about {m} seconds to show on a phone", "Very heavy page": "every visit downloads about {m} MB",
         "Heavy page": "every visit downloads about {m} MB", "Not built for phones": "it doesn't fit a phone screen",
         "Text too small on phones": "the text is too small to read on a phone", "Hard to find on Google": "it's missing the basics Google reads",
         "No one-tap contact": "there's no WhatsApp or call button"}


def _plain(f: dict) -> str:
    t = PLAIN.get(f.get("title", ""))
    return t.format(m=f.get("metric")) if t else f.get("title", "").lower()


def template_draft(lead: dict, sender: str) -> dict:
    bn = biz(lead); seg = lead.get("segment"); first = sender.split(" ")[0]
    demo = bool((lead.get("shots") or {}).get("demo"))
    fs = [_plain(f) for f in (lead.get("findings") or []) if f.get("severity") in ("high", "medium")][:2]
    if seg == "weak_site":
        sub = f"A quick website check for {bn}"
        extra = " There's also a demo of what a fresh site could look like." if demo else ""
        body = (f"Hi {bn} team,\n\nI'm {first} from OddLambda, a web studio. I opened your website on a phone and noticed "
                f"{' and that '.join(fs) if fs else 'a few things that could be smoother'}.\n\nI put the details and how to fix each one on a short page made just for you.{extra} "
                f"If it's useful, I'm happy to share a free plan. No pressure either way.\n\n{first}")
        wa = f"Hi! I'm {first} from OddLambda. I checked {bn}'s website on a phone and spotted {fs[0] if fs else 'a couple of quick fixes'}. I made you a short free review:"
    elif seg == "unreachable":
        sub = f"{bn}: your website isn't opening"
        what = "a demo of a fresh site you can open on your phone" if demo else "what a working site would do for you"
        body = (f"Hi {bn} team,\n\nI'm {first} from OddLambda. I tried to open your website today and it didn't load, so anyone who searches for you hits a dead end.\n\n"
                f"I made a short page with what we found and {what}. Happy to help get it back up.\n\n{first}")
        wa = f"Hi! I'm {first} from OddLambda. I tried to open {bn}'s website today and it didn't load. I made you a short page with {what}:"
    else:
        where = f"in {lead.get('city')}" if lead.get("city") else "near you"
        have = (f"I could only find {bn}'s {social_name(domain_of(lead.get('website_url')))} page, not a website of your own"
                if seg == "social_only" else f"I couldn't find a website for {bn}")
        if demo:
            sub = f"A demo website for {bn}"
            made = "so I made a demo website with your name on it that you can open on your phone"
        else:
            sub = f"A website for {bn}?"
            made = "so I put together a short page on what a website of your own could do for you"
        insp = " The page also links a few of the best websites of this kind from around the world, to show the kind of website you could have." if demo and inspiration(demo_kind(lead) or "") else ""
        body = (f"Hi {bn} team,\n\nI'm {first} from OddLambda, a web studio. People {where} search for {niche_label(lead.get('category'))} on Google every day. "
                f"{have}, {made}.{insp}\n\nIf you like it, I'm happy to share a free plan. No pressure either way.\n\n{first}")
        wa = f"Hi! I'm {first} from OddLambda. {have}, {made}. Have a look:"
    return {"subject": sub, "email": body, "whatsapp": wa}


def draft(limit: int | None = None, ids: list[int] | None = None, log=print) -> int:
    c = cfg(); db = DB()
    sender = os.environ.get("OUTREACH_SENDER_NAME", "Chaitanya Gohar")
    params = {"select": "*", "order": "tier.asc,qualified_at.desc", "limit": limit or 200}
    if ids: params["id"] = f"in.({','.join(map(str, ids))})"
    else: params["outreach_status"] = "eq.qualified"
    n, ai = 0, 0
    deadline = time.time() + 60 * float(c.get("draft_minutes", 12))
    for lead in db.select(TABLE, params):
        if time.time() > deadline: log("drafting time budget used; the rest are drafted tomorrow"); break
        facts = {"business": biz(lead), "category": niche_label(lead.get("category")), "city": lead.get("city"),
                 "situation": {"no_website": "has no website of its own", "social_only": "only has a social/listing page, no website",
                               "unreachable": "has a website that did not load when we tried", "weak_site": "has a website with problems we measured"}.get(lead.get("segment"), ""),
                 "findings": [{k: f.get(k) for k in ("severity", "title", "metric", "unit", "fix")} for f in (lead.get("findings") or [])[:4]],
                 "google_rating": lead.get("rating"), "reviews": lead.get("reviews"), "has_review_page": bool(lead.get("page_url")), "has_video": bool(lead.get("video_url")),
                 "has_demo_website": bool((lead.get("shots") or {}).get("demo")),
                 "page_links_inspiration_sites": bool(inspiration(demo_kind(lead) or ""))}
        prompt = f"""You write first-contact messages for {sender} of OddLambda, a small web studio in India ({c['services']}).
Write to this local business. Use ONLY these facts; never invent numbers, clients, results, awards or compliments:
{json.dumps(facts, ensure_ascii=False)}
Real proof points you may mention (or none): {json.dumps(c.get('proof_points') or [])}
Rules: {c.get('language_note', '')} Be specific: mention ONE or TWO findings in plain words (no jargon like LCP, CLS, meta). Respectful, no hype, no fake urgency,
no "I hope this finds you well". Say we made them a short private review page (the link is added automatically, do not write a URL) and offer a free plan.
If has_demo_website is true, the page includes a working demo website with their name on it: mention it ("a demo website you can open on your phone"); never call it finished or live.
If page_links_inspiration_sites is true, you may add that the page also links a few top websites of this kind (built by other studios) to show the level we aim for. Never say or imply we built them.
Email: 60-110 words, greeting "Hi <business> team,", sign off with just "{sender.split(' ')[0]}" (signature and opt-out are added automatically).
Subject: under 55 characters, specific to them, no clickbait, no emoji. WhatsApp: 1-2 short sentences, friendly, ends with a colon or a question (the link follows).
Return JSON: {{"subject": "...", "email": "...", "whatsapp": "..."}}"""
        g = _gemini(prompt, c.get("gemini_models") or [])
        ai += bool(g)
        d = g or template_draft(lead, sender)
        db.update(TABLE, {"id": lead["id"]}, {"email_subject": d["subject"][:120], "message_body": d["email"].strip(), "whatsapp_message": d["whatsapp"].strip(),
                                              "outreach_status": "drafted", "status": "Message Drafted"})
        db.event(lead["id"], "drafted"); n += 1
        if g: time.sleep(4)          # free tier: about 10 requests a minute
    log(f"{n} pitches drafted ({ai} by Gemini, {n - ai} from templates) · review them on the dashboard's /outreach page")
    return n


def refresh(limit: int | None = None, ids: list[int] | None = None, log=print) -> int:
    """Rebuild demo websites and review pages for leads you haven't contacted yet (after a template update)."""
    from .capture import launch_args
    from .templates import _brand
    db = DB(); la = launch_args(); brand = _brand({"brand": "oddlambda"})
    params = {"select": "*", "order": "id.asc", "limit": limit or 500}
    if ids: params["id"] = f"in.({','.join(map(str, ids))})"
    else: params["outreach_status"] = "in.(qualified,drafted,approved)"
    n = 0
    for lead in db.select(TABLE, params):
        try:
            shots = {k: v for k, v in (lead.get("shots") or {}).items() if k not in ("concept",)}
            built = build_demo(lead, WORK / lead["token"], la)
            shots = {k: v for k, v in shots.items() if not k.startswith("demo")}
            if lead.get("segment") != "weak_site": shots = {k: v for k, v in shots.items() if k not in ("desktop", "mobile")}   # old concept sketches
            shots.update(built)
            lead["shots"] = shots
            url = r2_put(f"p/{lead['token']}/index.html", page_html(lead, brand).encode("utf-8"), "text/html; charset=utf-8")
            patch = {"shots": shots, "page_url": url}
            if lead.get("outreach_status") == "drafted" and built and lead.get("segment") != "weak_site":
                patch["outreach_status"] = "qualified"            # re-draft so the message mentions the demo
            db.update(TABLE, {"id": lead["id"]}, patch); n += 1
            log(f"{biz(lead)}: {'demo + page' if built else 'page'} refreshed")
        except Exception as ex:
            log(f"{biz(lead)}: refresh failed: {ex}")
    return n


# ------------------------------------------------------------------ 6 · report + anonymised insights for content
def insights(save_file=True) -> dict:
    """Aggregate numbers across every website we checked. No business is ever named. Feeds the weekly planner brief."""
    db = DB()
    rows = db.select(TABLE, {"select": "category,city,segment,score,metrics,findings", "segment": "not.is.null", "limit": 20000})
    checked = [r for r in rows if r.get("segment") in ("weak_site", "good_site")]
    out = {"date": dt.date.today().isoformat(), "businesses": len(rows), "websites_checked": len(checked),
           "no_website": sum(r["segment"] in ("no_website", "social_only") for r in rows), "site_down": sum(r["segment"] == "unreachable" for r in rows)}
    def pct(f, pool):
        return round(100 * sum(1 for r in pool if f(r)) / len(pool)) if pool else None
    mt = [r for r in checked if r.get("metrics")]
    out.update({"pct_slow_mobile_over_4s": pct(lambda r: (r["metrics"].get("lcp") or 0) >= 4, mt),
                "pct_not_mobile_friendly": pct(lambda r: not r["metrics"].get("mobile_ok"), mt),
                "pct_no_https": pct(lambda r: r["metrics"].get("https") is False, mt),
                "pct_missing_google_basics": pct(lambda r: not r["metrics"].get("seo_basics"), mt),
                "pct_no_whatsapp_or_call_button": pct(lambda r: not r["metrics"].get("wa_or_call"), mt),
                "median_score": sorted(r["score"] for r in checked if r.get("score") is not None)[len(checked) // 2] if checked else None})
    by = {}
    for r in rows:
        k = f"{r.get('category')} · {r.get('city')}"
        b = by.setdefault(k, {"businesses": 0, "no_website": 0, "checked": 0, "weak": 0})
        b["businesses"] += 1; b["no_website"] += r["segment"] in ("no_website", "social_only")
        b["checked"] += r["segment"] in ("weak_site", "good_site"); b["weak"] += r["segment"] == "weak_site"
    out["by_niche_city"] = {k: v for k, v in sorted(by.items(), key=lambda x: -x[1]["businesses"]) if v["businesses"] >= 10}
    out["rules"] = ("Anonymised aggregates from OddLambda's own checks (one measurement each, from one connection). Fine for content like "
                    "'We checked N <niche> websites in <city>: X% ...'. Never name, show or hint at a specific business; round the numbers; "
                    "say how many were checked; use only groups with at least 10 businesses.")
    if save_file: save(BRANDS / "oddlambda" / "prospect-insights.json", out)
    return out


def report(log=print) -> dict:
    db = DB()
    rows = db.select(TABLE, {"select": "outreach_status,segment,tier,category,city,email_sent_at,whatsapp_sent_at,viewed_at,replied_at", "outreach_status": "neq.new", "limit": 20000})
    st = {}
    for r in rows: st[r["outreach_status"]] = st.get(r["outreach_status"], 0) + 1
    contacted = [r for r in rows if r.get("email_sent_at") or r.get("whatsapp_sent_at")]
    rep = {"by_status": st, "contacted": len(contacted), "viewed": sum(1 for r in contacted if r.get("viewed_at")),
           "replied": sum(1 for r in contacted if r.get("replied_at") or r["outreach_status"] in ("replied", "meeting", "won")),
           "won": st.get("won", 0), "waiting_for_review": st.get("drafted", 0)}
    log(json.dumps(rep, indent=1))
    return rep


# ------------------------------------------------------------------ the nightly run
def run(videos: bool | None = None, log=print) -> dict:
    c = cfg()
    videos = videos if videos is not None else os.environ.get("PROSPECT_VIDEOS", "0") in ("1", "true", "yes")
    out = {"discovered": discover(log=log), "qualified": qualify(log=log)}
    if videos: out["videos"] = video(log=log)
    try: portfolio(log=log)
    except Exception as ex: log(f"portfolio: {ex}")
    out["pages"] = pages(log=log)
    out["drafted"] = draft(log=log)
    try: insights()
    except Exception as ex: log(f"insights: {ex}")
    log(json.dumps(out))
    return out
