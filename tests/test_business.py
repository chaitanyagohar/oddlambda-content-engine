import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from engine import autopilot as ap, business as b, campaigns as c
from engine.util import load, save

TODAY = dt.date(2026,12,18)
WEEK = "2026-W52"
LABEL = "Interior Designers · Delhi"
OTHER = "Restaurants · Delhi"
AUDIT = {"date": "2026-12-14", "by_niche_city":{
    LABEL:dict(checked=38,weak=24,no_website=18,businesses=60),
    OTHER:dict(checked=22,weak=16,no_website=23,businesses=45),
    "Small · Test":dict(checked=4,weak=4,no_website=80,businesses=84)}}


class TestBusiness(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.p = root / "projects"
        self.p.mkdir()
        for module, name, value in [(ap,"WEEKS",root/"weeks"),(ap,"today",lambda:TODAY),
                                    (ap,"CFG",root/"mix.json"),(c,"PROJECTS",self.p),
                                    (b,"CACHE",root/"cache.json"),(b,"PACKAGES",root/"packages")]:
            self.enterContext(patch.object(module,name,value))
        ap.skeleton(WEEK)
        self.data = {"week":WEEK,"audit":AUDIT,"markets":b.markets(AUDIT,None)}
        self.data["drafts"]=c.proposals(WEEK,self.data["markets"],AUDIT["date"],TODAY)

    def test_server_side_limit_and_missing_score(self):
        from engine import prospect
        rows = [dict(id=i,category="Test",city="City",segment="weak_site",outreach_status="drafted") for i in range(1,1003)]
        db=Mock()
        def select(_,q):
            i=int(q["id"][3:])
            return rows[i:i+250]
        db.select.side_effect=select
        with patch.object(prospect,"DB",return_value=db):
            data=prospect.insights(save_file=False)
            self.assertEqual(data["websites_checked"],1002)
            self.assertIsNone(data["median_score"])
            self.assertEqual(prospect.report(log=lambda s:None)["waiting_for_review"],1002)
            self.assertEqual(len(list(b.crm_rows(db))),1002)

    def test_prior_contact_under_another_record(self):
        rows = [dict(id=15,category="Interior Designers",city="Delhi",segment="weak_site",outreach_status="drafted"),
                dict(id=1,lead_key="same",outreach_status="sent",whatsapp_sent_at="yesterday")]
        db=Mock()
        db.select.return_value=[dict(lead_key="same",email="a@example.test",outreach_status="drafted")]
        db.suppressed.return_value=False
        self.assertEqual(b.shortlist(db,rows,self.data["markets"]),[])

    def test_outcomes_above_volume(self):
        self.assertEqual([m["gap"] for m in self.data["markets"]],[42,39])
        self.assertEqual(b.markets(AUDIT,{"groups":{OTHER:{"won":1}}})[0]["label"],OTHER)

    def test_sales_only_outputs_aggregate(self):
        data=b.summary([dict(id=3,email="private@example.test",category="Test",city="X",outreach_status="drafted"),
                        dict(id=4,outreach_status="won",email_sent_at="x",viewed_at="x")],TODAY)
        self.assertEqual([data[k] for k in ("contacted","viewed","replied","won","waiting_for_review")],[1]*5)
        self.assertFalse(data["groups"])
        self.assertNotIn("private",json.dumps(data))

    def test_no_duplicate_opted_out_or_sent_leads(self):
        db=Mock()
        rows=[dict(id=i,category="Interior Designers",city="Delhi",segment="weak_site",tier="A",outreach_status="drafted") for i in range(1,12)]
        rows[0]["opted_out"]=True
        rows[1]["whatsapp_sent_at"]="sent"
        def select(_,q):
            i=int(q["id"][3:])
            return [dict(outreach_status="drafted",email=f"{i}@example.test",lead_key=str(max(i,5)),opted_out=i==3)]
        db.select.side_effect=select
        db.suppressed.side_effect=lambda email,num: email.startswith("6@")
        picks=b.shortlist(db,rows,self.data["markets"])
        self.assertEqual([r["id"] for r in picks],[4,7,8,9,10])
        self.assertNotIn("@",json.dumps(picks))

    def test_unsupported_watchlist_and_filtering(self):
        self.assertFalse(b.market_signals([{"title":"iPhone news","url":"https://example.org"}]))
        self.assertFalse(b.market_signals([{"title":"Shopify","url":"javascript:alert(1)"}]))
        mock=Mock(return_value={"business_discovery":{"media":{"data":[dict(caption="WhatsApp",media_type="VIDEO",like_count=3)]}}})
        watch=b.competitor_signals(["@Example","example","bad!","oddlambda"],mock)
        self.assertEqual(len(watch),1)
        self.assertEqual(watch[0]["themes"],{"Direct enquiries":1})
        mock.side_effect=RuntimeError("token")
        self.assertEqual(b.competitor_signals(["Example"],mock),[dict(handle="example",unavailable=True)])

    def test_stale_or_off(self):
        self.assertEqual(c.proposals(WEEK,self.data["markets"],"2026-08-01",TODAY),[])
        plan=ap.get_plan(WEEK)
        plan["mix"]["enabled"]=False
        ap.save_plan(plan)
        self.assertEqual(c.proposals(WEEK,self.data["markets"],AUDIT["date"],TODAY),[])

    def test_current_mix_and_non_insight_slots(self):
        plan = ap.get_plan(WEEK)
        self.assertEqual(len(self.data["drafts"]),3)
        slots = {d["id"] for d in self.data["drafts"]}
        self.assertTrue(all(i["kind"]=="insight" for i in plan["items"] if i["id"] in slots))
        save(ap.WEEKS/WEEK/"mix.json",{"enabled":False})
        self.assertFalse(c.stage(self.data))
        self.assertEqual(list(self.p.iterdir()),[])

    def test_staging_and_qa(self):
        from engine.qa import check_kind
        old=ap.get_plan(WEEK)
        created=c.stage(self.data)
        self.assertEqual(len(created),3)
        self.assertEqual(c.stage(self.data),[])
        plan=ap.get_plan(WEEK)
        self.assertEqual([i for i in old["items"] if i.get("your_slot")],[i for i in plan["items"] if i.get("your_slot")])
        self.assertEqual(sum(i["status"]=="written" for i in plan["items"]),3)
        self.assertFalse(any(i["status"]=="approved" for i in plan["items"]))
        self.assertEqual(len(list(self.p.glob("*/stories.json"))),3)
        for slug in created:
            self.assertEqual(check_kind(self.p/slug)["errors"],[])
            self.assertFalse((self.p/slug/"manifest.json").exists())
            self.assertIn("ROOM",load(self.p/slug/"content.json")["instagram"]["reel_caption"])
        self.assertEqual(len(load(self.p/"field-2026-w52-image"/"carousel.json")["items"]),1)

    def test_preserves_edit_and_existing_folder(self):
        plan=ap.get_plan(WEEK)
        plan["items"][0]["title"]="Keep this"
        ap.save_plan(plan)
        with self.assertRaises(ValueError):
            c.stage(self.data)
        self.data["drafts"]=c.proposals(WEEK,self.data["markets"],AUDIT["date"],TODAY)
        save(self.p/"field-2026-w52-image"/"project.json",{"marker":True})
        self.assertEqual(c.stage(self.data),["field-2026-w52-reel"])
        self.assertEqual(load(self.p/"field-2026-w52-image"/"project.json"),{"marker":True})
        self.assertEqual(ap.get_plan(WEEK)["items"][0]["title"],"Keep this")

    def test_dashboard_escaping(self):
        page=b.html({"notice":"</script><script>alert(1)</script>"})
        self.assertEqual(page.count("</script>"),1)

    def test_studio_origin_review_and_draft_round_trip(self):
        from fastapi.testclient import TestClient
        from studio.server import app
        cli=TestClient(app)
        headers={"Origin":"http://testserver","X-Odd-Studio":"business"}
        payload=json.loads(json.dumps({"drafts":self.data["drafts"]}))
        with patch.object(b,"dashboard",return_value=self.data):
            self.assertEqual(cli.get("/business").status_code,200)
            self.assertEqual(cli.post("/api/business/draft",json=payload).status_code,403)
            self.assertEqual(cli.post("/api/business/draft",headers=headers,json={}).status_code,409)
            r=cli.post("/api/business/draft",headers=headers,json=payload)
            self.assertEqual(r.status_code,200)
            self.assertEqual(len(r.json()["created"]),3)

    def test_only_eligible_instagram_posts(self):
        now=dt.datetime.combine(TODAY,dt.time(18),tzinfo=ap.IST)
        items=[dict(id="ig-"+str(k),kind="image",schedule=str(now-dt.timedelta(hours=k))) for k in (1,12,14)]
        m={"approved":True,"items":items,"published":{"ig-14":{"ok":True,"at":str(now)}}}
        save(b.PACKAGES/"a"/"manifest.json",m)
        save(b.PACKAGES/"b"/"manifest.json",dict(m,private=True))
        result=b.social(now)
        self.assertEqual([result["due"],result["late"],result["last"]],[1,1,str(TODAY)])


if __name__=="__main__":
    unittest.main()
