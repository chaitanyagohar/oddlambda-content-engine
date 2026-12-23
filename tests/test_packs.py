"""Checks for content packs, posting and results. Run:  python -m pytest tests -q   (uses temporary folders, posts nothing)"""
import datetime as dt
import json
import subprocess
import zipfile

import pytest
from PIL import Image

from engine import host, meta_tools, pack, performance, publish, results_pack, safe, util

FUTURE = (util.now_ist() + dt.timedelta(days=3)).strftime("%Y-%m-%d")


@pytest.fixture
def env(tmp_path, monkeypatch):
    pk = tmp_path / "packages"; pk.mkdir(); (tmp_path / "packs").mkdir(); (tmp_path / "brands/oddlambda").mkdir(parents=True); (tmp_path / "weeks").mkdir()
    (tmp_path / "brands/oddlambda/LEARNINGS.md").write_text("- lesson")
    for m in (util, pack, publish, meta_tools, performance, results_pack, safe):
        if hasattr(m, "PACKAGES"): monkeypatch.setattr(m, "PACKAGES", pk)
        if hasattr(m, "ROOT"): monkeypatch.setattr(m, "ROOT", tmp_path)
        if hasattr(m, "BRANDS"): monkeypatch.setattr(m, "BRANDS", tmp_path / "brands")
        if hasattr(m, "PACKS"): monkeypatch.setattr(m, "PACKS", tmp_path / "packs")
    monkeypatch.setattr(meta_tools, "ACCOUNT", tmp_path / "brands/oddlambda/account.json")
    monkeypatch.setattr(publish, "quiet", lambda now=None: False)
    return tmp_path


@pytest.fixture(scope="session")
def media(tmp_path_factory):
    d = tmp_path_factory.mktemp("media")
    subprocess.run([util.FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=270x480:d=4:r=30", "-f", "lavfi", "-i", "sine=d=4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-shortest", str(d / "v.mp4")], check=True)
    Image.new("RGB", (1080, 1920), "navy").save(d / "c.jpg"); Image.new("RGBA", (1080, 1350), (200, 20, 20, 120)).save(d / "s.png")
    return d


def make(tmp, media, posts=None, name="p.zip", skip=(), **top):
    posts = posts or [
        {"id": "angler", "date": FUTURE, "time": "21:00", "kind": "reel", "title": "Angler", "video": "media/v.mp4", "cover": "media/c.jpg", "caption": "Hello #a #b", "platforms": ["instagram", "facebook", "linkedin"], "captions": {"linkedin": "Li text"}, "why": "w"},
        {"id": "tips", "date": FUTURE, "time": "13:00", "kind": "carousel", "title": "Tips", "images": ["media/s.png", "media/s2.png"], "alt": ["one", "two"], "caption": "Tips", "hashtags": ["#x"]}]
    f = tmp / name
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("pack.json", json.dumps({"format": pack.FORMAT, "id": "test-pack", "title": "Test", "from": FUTURE, "to": FUTURE, "posts": posts, **top}))
        for n, s in (("v.mp4", "v.mp4"), ("c.jpg", "c.jpg"), ("s.png", "s.png"), ("s2.png", "s.png")):
            if n not in skip: z.write(media / s, "media/" + n)
        z.writestr("research.md", "# r"); z.writestr("learning.md", "# l")
    return f


def man(env, name): return json.loads((env / "packages" / name / "manifest.json").read_text())


def test_import_edit_reimport(env, media):
    r = pack.import_pack(make(env, media)); a = f"{FUTURE}-angler"; assert set(r["posts"].values()) == {"added"}
    m = man(env, a); assert [i["id"] for i in m["items"]] == ["ig-reel", "fb-reel", "li-video"] and not m["approved"]
    t = man(env, f"{FUTURE}-tips"); assert t["items"][0]["images"] == ["carousel/slide-01.jpg", "carousel/slide-02.jpg"] and t["items"][0]["alt_texts"] == ["one", "two"]
    assert Image.open(env / "packages" / f"{FUTURE}-tips/carousel/slide-01.jpg").format == "JPEG" and t["items"][0]["caption"].endswith("#x")
    pack.act(a, "approve"); assert pack.edit(a, {"schedule": f"{FUTURE}T20:15"}) == {"approved": True, "again": False}          # a new time keeps the approval
    assert pack.edit(a, {"texts": {"ig-reel": "Mine"}, "on": {"fb-reel": False}})["approved"] is False
    pack.set_cover(a, media / "s.png")
    assert pack.import_pack(make(env, media))["posts"][a] == "updated"
    m = man(env, a); ig, fb = m["items"][0], m["items"][1]
    assert ig["caption"] == "Mine" and ig["schedule"].endswith("20:15") and fb["enabled"] is False and ig["cover"] == m["own_cover"] and (env / "packages" / a / ig["cover"]).exists()
    d = results_pack.collect(); ch = next(p for p in d["posts"] if p["package"] == a)["owner_changes"]; assert any(c["used"] == "Mine" for c in ch)
    assert not [x for x in env.iterdir() if x.name.startswith("pack-")]


@pytest.mark.parametrize("bad", ["../evil.mp4", "/etc/passwd", "C:\\x.mp4", "media/../../x.mp4"])
def test_unsafe_names(env, media, bad):
    with pytest.raises(pack.PackError): pack.import_pack(make(env, media, [{"id": "aa", "date": FUTURE, "time": "10:00", "kind": "reel", "video": bad}]))
    assert not list((env / "packages").iterdir())


def test_clear_errors(env, media):
    with pytest.raises(pack.PackError, match="missing"): pack.import_pack(make(env, media, skip=("c.jpg",)))
    with pytest.raises(pack.PackError, match="date or time"): pack.import_pack(make(env, media, [{"id": "aa", "kind": "reel", "video": "media/v.mp4"}]))
    (env / "x.zip").write_text("no")
    with pytest.raises(pack.PackError, match="isn't a zip"): pack.import_pack(env / "x.zip")


def test_parts(env, media):
    r = pack.import_pack(make(env, media, skip=("s.png", "s2.png"), parts=2, part=1)); assert r["waiting"] == ["tips"]
    r = pack.import_pack(make(env, media, skip=("v.mp4", "c.jpg"), parts=2, part=2)); assert r["waiting"] == [] and len(pack.rows()) == 2


def test_no_surprise_posting(env, media):
    pack.import_pack(make(env, media)); a = f"{FUTURE}-angler"
    with pytest.raises(pack.PackError, match="already passed"): pack.edit(a, {"schedule": "2024-01-01T10:00"})
    m = man(env, a)
    for i in m["items"]: i["schedule"] = (util.now_ist() - dt.timedelta(hours=2)).isoformat(timespec="minutes")
    util.save(env / "packages" / a / "manifest.json", m)
    with pytest.raises(pack.PackError, match="already passed"): pack.act(a, "approve")
    r = pack.approve_all(); assert len(r["skipped"]) == 1 and r["skipped"][0].startswith("Angler (") and r["approved"] == ["Tips"]


def test_caption_rules(env, media):
    pack.import_pack(make(env, media)); a = f"{FUTURE}-angler"
    pack.edit(a, {"texts": {"ig-reel": "x #1a #2a #3a #4a #5a #6a"}}); m = man(env, a); assert m["items"][1]["description"] == m["items"][0]["caption"] and m["items"][2]["text"] == "Li text"
    with pytest.raises(pack.PackError, match="6 hashtags"): pack.act(a, "approve")
    pack.edit(a, {"texts": {"ig-reel": "ok", "fb-reel": "own fb"}}); assert man(env, a)["items"][1]["description"] == "own fb"
    pack.act(a, "approve")


def test_queue(env, media, monkeypatch):
    pack.import_pack(make(env, media)); now = dt.datetime.now(util.IST)
    for n, h in (("angler", 1), ("tips", 5)):
        f = env / "packages" / f"{FUTURE}-{n}/manifest.json"; m = util.load(f); m["approved"] = True
        for i in m["items"]: i["schedule"] = (now - dt.timedelta(hours=h)).replace(tzinfo=None).isoformat(timespec="minutes")
        util.save(f, m)
    w = publish.waiting(); assert [g["package"].name[11:] for g in w] == ["tips", "angler"] and w[1]["items"] == ["ig-reel", "fb-reel", "li-video"]          # oldest first, platforms together
    assert publish.waiting(skip_cloud=True) == []
    sent = []; monkeypatch.setattr(publish, "publish", lambda p, only, yes: sent.append((p.name[11:], only)) or {"results": {i: {"ok": True} for i in only}})
    monkeypatch.setenv("MAX_POSTS_PER_RUN", "1"); publish.publish_due(); assert sent == [("tips", ["ig-carousel", "fb-photos"])]
    pack.act(f"{FUTURE}-tips", "drop"); assert len(publish.waiting()) == 1
    f = env / "packages" / f"{FUTURE}-angler/manifest.json"; m = util.load(f)
    for i in m["items"]: i["schedule"] = "2024-01-01T10:00"
    util.save(f, m); assert publish.waiting() == [] and pack.rows()[0]["state"] == "missed"


def test_quiet_hours():
    q = lambda h: publish.quiet(dt.datetime(2026, 1, 1, h, 30, tzinfo=util.IST))
    assert q(0) and q(6) and not q(7) and not q(23)


def test_posts_and_hides_tokens(env, media, monkeypatch):
    pack.import_pack(make(env, media)); a = env / "packages" / f"{FUTURE}-angler"; tok = "AQ" + "x" * 80; calls = []
    m = util.load(a / "manifest.json"); m["approved"] = True; m["hosted"] = {"url": "https://m.example/packages/a"}; m["items"][0]["cover"] = "covers\\cover-9x16.jpg"; util.save(a / "manifest.json", m)
    for k, v in (("META_PAGE_ID", "1"), ("META_PAGE_TOKEN", "EAA" + "y" * 60), ("META_IG_USER_ID", "2"), ("LINKEDIN_TOKEN", tok + "\n"), ("LINKEDIN_PERSON", "urn:li:person:1")): monkeypatch.setenv(k, v)
    class R:
        status_code = 200; content = b"1"; headers = {}; text = ""
        def __init__(s, j): s.j = j
        def json(s): return s.j
    def req(method, url, **k): calls.append((url, k.get("data"))); return R({"status_code": "FINISHED", "id": "9", "video_id": "9", "upload_url": "https://up.example"})
    monkeypatch.setattr(publish.requests, "request", req); monkeypatch.setattr(publish.requests, "post", lambda *x, **k: R({}))
    from engine import linkedin
    def boom(*x, **k): raise RuntimeError(f"Invalid header value 'Bearer {tok}\\n'")
    monkeypatch.setattr(linkedin.LinkedIn, "call", boom)
    r = publish.publish(a, yes=True, now=True)["results"]
    assert r["ig-reel"]["ok"] and r["fb-reel"]["ok"] and not r["li-video"]["ok"]
    assert next(d for u, d in calls if u.endswith("/2/media"))["cover_url"] == "https://m.example/packages/a/covers/cover-9x16.jpg"
    assert tok not in (a / "manifest.json").read_text() and "[hidden]" in r["li-video"]["error"]


def test_scrub(env):
    d = env / "packages/x"; d.mkdir(); (d / "manifest.json").write_text(json.dumps({"published": {"li": {"error": "value: 'Bearer AQ" + "z" * 300 + "\\n'"}}}))
    assert safe.scrub_manifests(lambda m: 0) == 1 and "zzz" not in (d / "manifest.json").read_text() and safe.scrub_manifests() == 0


def test_score_is_fair():
    big, tiny = performance.score({"reach": 1512, "likes": 38, "comments": 2, "saved": 1}), performance.score({"reach": 6, "likes": 3, "saved": 1})
    assert big > tiny


def test_results_zip(env, media):
    pack.import_pack(make(env, media)); a = env / "packages" / f"{FUTURE}-angler/manifest.json"; m = util.load(a)
    m["published"] = {"ig-reel": {"ok": True, "at": "2026-12-25T21:01:00", "result": {"id": "77"}}}; m["results"] = {"ig-reel": {"reach": 900, "ig_reels_avg_watch_time": 17000, "reels_skip_rate": 20.9}}; util.save(a, m)
    util.save(meta_tools.ACCOUNT, {"followers": {"2026-12-24": 12, "2026-12-26": 20}, "posts": [{"id": "77", "at": "x", "kind": "reel"}, {"id": "88", "at": "2026-12-23T21:20", "kind": "reel", "caption": "By hand", "reach": 1512, "likes": 38}]})
    z = zipfile.ZipFile(results_pack.export()); d = json.loads(z.read("results.json")); md = z.read("results.md").decode()
    assert [p["id"] for p in d["posted_by_hand"]] == ["88"] and "12 on 2026-12-24" in md and "17.0" in md and "By hand" in md


def test_timer_list(env, media, monkeypatch):
    import sys, types
    pack.import_pack(make(env, media)); pack.act(f"{FUTURE}-angler", "approve"); put = {}
    b = types.ModuleType("boto3"); b.client = lambda *a, **k: types.SimpleNamespace(put_object=lambda **k: put.update(k)); monkeypatch.setitem(sys.modules, "boto3", b)
    for k in host.R2_KEYS: monkeypatch.setenv(k, "x" * 20)
    assert host.publish_schedule() == 1 and json.loads(put["Body"])["times"] == [f"{FUTURE}T15:30:00Z"]


def test_taking_back_a_live_post_must_reach_github():
    src = (__import__("pathlib").Path(__file__).parents[1] / "engine" / "pack.py").read_text(encoding="utf-8")
    assert 'm["recall"] = True' in src and 'm.pop("recall", None)' in src


def test_ai_label():
    from engine.publish import ai_label
    assert ai_label({"pack": "p"}, {"kind": "reel"}) and not ai_label({"pack": "p"}, {"kind": "image"})
    assert not ai_label({"pack": "p", "ai_label": False}, {"kind": "reel"}) and not ai_label({}, {"kind": "reel"})
