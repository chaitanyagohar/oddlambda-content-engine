"""Produce editable, source-linked OddLambda drafts. Never approve or publish here."""
from __future__ import annotations

import datetime as dt
import shutil
import tempfile
import textwrap

from pathlib import Path

from . import autopilot as ap
from .util import PROJECTS, save

FORMATS = ("reel", "carousel", "image")
EXAMPLES = {
    "ROOM": ["A 3BHK in Dwarka", "Six weeks for the kitchen", "Which room and what budget?"],
    "VISIT": ["Walk from the nearest metro", "State what the price covers", "Saturday morning or Sunday?"],
    "MENU": ["Show the menu in the page", "Link to the right entrance", "Four people at 8 pm?"],
    "CHECK": ["What can I book here?", "Show a real finished job", "When do you need it?"],
}


def proposals(wid, markets, audit_date, today):
    """One connected test per week. Keep every human slot and every existing draft intact."""
    plan = ap.get_plan(wid)
    if (not markets or not audit_date or not plan.get("mix",{}).get("enabled",True)
            or not ap.get_mix(wid).get("enabled",True)):
        return []
    if not 0 <= (today-dt.date.fromisoformat(audit_date)).days <= 14:
        return []
    # Leave space for the other playbooks before repeating a topic.
    seen = set()
    for i in range(1,3):
        prev = ap.get_plan(ap.week_id(ap.week_start(wid)-dt.timedelta(weeks=i)))
        seen.update(it.get("campaign_family") for it in prev["items"] if it["status"] not in ("dropped","failed"))
    market = next((m for m in markets if m["keyword"] not in seen and m["weak"] > 0),None)
    if not market:
        return []
    out = []
    if any(i.get("campaign_family") and i["campaign_family"]!=market["keyword"] for i in plan["items"]):
        return []
    for fmt in FORMATS:
        if any(i.get("campaign_family") and i["format"]==fmt for i in plan["items"]):
            continue
        slot = next((i for i in plan["items"] if i["format"]==fmt and i["status"]=="open" and i.get("kind")=="insight" and
                     not i.get("your_slot") and not any(i.get(k) for k in ("title","slug","package","brief","url","links","note","take"))
                     and i["date"]>str(today)),None)
        if not slot:
            continue
        out.append(copy_for(slot,market,audit_date))
    return sorted(out, key=lambda d: (d["date"],d["time"]))


def copy_for(slot,m,date):
    fmt = slot["format"]
    segment, city = m["label"].split(" · ")
    proof = f'We checked {m["checked"]} websites for {segment.lower()} in {city.title()} on our audit list dated {date}. Our checks flagged {m["weak"]} for review.'
    keyword = m["keyword"] + {"reel":"1","carousel":"2","image":"3"}[fmt]
    example = EXAMPLES[m["keyword"]]
    cta = f'DM {keyword} for a one-page checklist.'
    if fmt=="reel":
        title = m["hook"]
        blocks = [(m["steps"][i], "For example, “"+example[i]+"”") for i in range(3)]
        intro = "Open your site on a phone and walk through it like a first-time customer."
    elif fmt=="carousel":
        title = "Three checks before you pay for traffic"
        blocks = [("01 / First screen",m["steps"][0]),("02 / Proof",m["steps"][1]),("03 / Next step",m["steps"][2])]
        intro = proof + " That flag is a prompt for a closer look. Here’s where to start."
    else:
        title = "Would a stranger know what to ask?"
        blocks = [("Try this on a phone", m["steps"][-1])]
        intro = f'Imagine a customer typing “{example[-1]}” Can they ask without hunting for a contact link?'
    # Rotate editorial treatments separately from markets.
    revision = ((dt.date.fromisoformat(slot["date"]).toordinal()-1)//7+2)%4
    if revision==1:
        title = {"image":"What would you tap first?", "reel":"Give a visitor ten seconds", "carousel":"A quick mobile audit"}[fmt]
    elif revision==2:
        title = {"image":"Make the next tap obvious", "reel":"Test the path to an enquiry", "carousel":"Before you redesign, check this"}[fmt]
    elif revision==3:
        title = {"image":"One question beats a blank form", "reel":"Where does your page send people?", "carousel":"Walk through your page as a buyer"}[fmt]
    if revision == 0 and m["keyword"]=="ROOM":
        if fmt=="carousel":
            title = "What belongs under a room photo?"
            intro = proof + " If your portfolio gets saves but few enquiries, test these three details under one photograph."
            blocks = [("01 / The brief","A family needs more storage in a compact kitchen."),
                      ("02 / The decision","Show why you chose drawers instead of deep shelves."),
                      ("03 / The invitation","Ask which room they want to change and where they live.")]
        if fmt=="image":
            title = "A better button for a kitchen photo"
            intro = "Try replacing “Contact us” with “Plan my kitchen”. Open a short brief that asks for the locality, room size and budget range."
            blocks = [("Test it","Count consultations per 100 visits.")]
    caption = "\n\n".join([title,intro,"\n".join(a+" — "+b for a,b in blocks),cta])
    return dict(id=slot["id"], date=slot["date"], time=slot["time"], format=fmt, title=title, blocks=[list(pair) for pair in blocks],
                family=m["keyword"], market=m["label"], keyword=keyword, caption=caption, proof=proof, source_date=date,
                checklist="\n".join("□ "+x for x in [*m["steps"],"Test the link on a second phone","Confirm the enquiry reached a person"]),
                cta=cta, metric=m["metric"])


def files(d, wid, slug, story):
    fmt = d["format"]
    def lines(s):
        return textwrap.wrap(s,width=14,break_long_words=False)
    source = dict(title="OddLambda anonymised website checks · "+d["market"],
                  url="brands/oddlambda/prospect-insights.json",date=d["source_date"])
    project = dict(name=d["title"],slug=slug,brand="oddlambda",kind="insight",news=False,
                   formats=[fmt]+(["stories"] if story else []), sources=[source], facts=[d["proof"]],
                   autopilot=dict(week=wid,item=d["id"],brief=d["metric"]), campaign=d)
    text = d["caption"]
    content = dict(instagram=dict(reel_caption=text,carousel_caption=text,image_caption=text,story_texts=[d["cta"]]),
                   facebook=dict(reel_description=text,post_text=text),
                   hashtags=dict(instagram=["#OddLambda","#WebsiteDesign"],facebook=["#OddLambda"]),
                   schedule={},notes="Owner review required. Verify the example and numbers. DM reply checklist follows.\n"+d["checklist"])
    kicker = d["market"].replace(" · "," / ")
    hook = dict(type="hook",lines=lines(d["title"]),kicker=kicker,bg="ink",size=14)
    cta = dict(type="cta",lines=["Want the","checklist?"],button="DM "+d["keyword"],size=14,bg="paper")
    cover = dict(hook,type="statement",size=12,chip="OddLambda")
    data = {"project.json":project,"content.json":content,
            "covers.json":{"base":{"hud":False},"items":[dict(name="cover-"+name, size=size, scene=cover,alt=d["title"])
                    for name,size in (("9x16",[1080,1920]),("4x5",[1080,1350]))]}}
    blocks = [dict(type="statement",bg=["paper","accent","ink"][i],kicker="OddLambda  /  0"+str(i+1),
                   lines=lines(a),body=b,size=12) for i,(a,b) in enumerate(d["blocks"])]
    if fmt=="reel":
        scenes = [dict(hook, beats=7)]
        for i,b in enumerate(blocks):
            scenes.append(dict(b,beats=10,**{"in":("pushUp","blinds","zoom")[i],"drop":i==0}))
        scenes += [dict(cta,beats=8,**{"in":"circle"}),dict(type="outro",beats=5,bg="paper",url="oddlambda.com")]
        data["reel.json"] = dict(bpm=120,music=dict(preset="drive",seed=int(wid[-2:])+91),
                                 meta=dict(hook=d["title"],angle=d["metric"],newTechniques=["Owner question and worked example"]),scenes=scenes)
    else:
        slides = [cover,*blocks,cta] if fmt=="carousel" else [dict(cover,body=("Try “Plan my kitchen”" if d["title"]=="A better button for a kitchen photo" else d["blocks"][0][1]),chip="DM "+d["keyword"])]
        data["carousel.json"] = dict(base=dict(size=[1080,1350],hud=False),
             items=[dict(name=f"slide-{i:02d}",scene=s,alt=" ".join(s["lines"]+[s.get("body",""),s.get("button","")]).strip())
                    for i,s in enumerate(slides,1)])
    if story:
        data["stories.json"] = dict(base=dict(size=[1080,1920],hud=False),
                                     items=[dict(name="story-checklist",still=True,scenes=[dict(cover,chip=d["cta"])])])
    return data


def stage(data):
    """Serialise competing requests and use same-filesystem renames. No overwrites."""
    wid = data["week"]
    if wid != ap.next_week():
        raise ValueError("Refresh before staging a different week.")
    lock = ap.WEEKS / wid / ".business-lock"
    if not data["drafts"]:
        return []
    lock.mkdir()
    created = []
    try:
        original = ap.plan_path(wid).read_bytes()
        plan = ap.get_plan(wid)
        live = proposals(wid,data["markets"],data["audit"].get("date"),ap.today())
        if not live:
            return []
        if data["drafts"] != live:
            raise ValueError("The plan changed. Review again.")
        PROJECTS.mkdir(exist_ok=True)
        for d in live:
            it = next(i for i in plan["items"] if i["id"]==d["id"])
            slug = f'field-{wid.lower()}-{d["format"]}'
            dest = PROJECTS / slug
            if dest.exists():
                continue
            # At most one supporting Story per campaign day.
            story = (plan["mix"].get("stories_per_day",0)>0 and
                     not any(i.get("campaign_family") and i["date"]==d["date"] for i in plan["items"]))
            tmp = Path(tempfile.mkdtemp(prefix="_draft-",dir=PROJECTS))
            try:
                for f,obj in files(d,wid,slug,story).items():
                    save(tmp/f,obj)
                tmp.rename(dest)
            finally:
                if tmp.exists():
                    shutil.rmtree(tmp)
            created.append(slug)
            it.update(title=d["title"],slug=slug,kind="insight",status="written",brief=d["metric"],
                      campaign_family=d["family"],keyword=d["keyword"])
        if created:
            if ap.plan_path(wid).read_bytes()!=original:
                raise ValueError("Weekly plan changed. Refresh and try again.")
            ap.save_plan(plan)
        return created
    except Exception:
        if created:
            for slug in created:
                if not any(it.get("slug")==slug for it in ap.get_plan(wid)["items"]):
                    shutil.rmtree(PROJECTS/slug)
        raise
    finally:
        lock.rmdir()
