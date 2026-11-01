# OddLambda outreach engine

Finds local businesses with **no website** or a **weak one**, checks them, builds each one a private review page
(and, for the best leads, a 30-second personal video), drafts an honest pitch, and waits for **you** to approve and send it.
Everything is on free tiers. Nothing is ever sent automatically.

```
02:30 every night (GitHub, cloud)          content engine: python -m engine prospect run
  1 Find       OpenStreetMap (free) → new businesses in your cities and niches      (+ rows your Google Maps scraper adds)
  2 Check      opens each website on a phone and a laptop: speed, mobile fit, HTTPS, Google basics, WhatsApp/call button
               → segment: No website · Social page only · Site down · Weak website · Good website (left alone)
  3 Tier       A = video + page · B = page · C = page, minor issues (lower priority)
  4 Page       private review page on R2 (noindex): their screenshots or a concept sketch, findings, fixes, your WhatsApp
  5 Draft      Gemini (free) writes a short, specific email + WhatsApp from the real findings; template if Gemini is off
Morning (you, ~20 min)                     sales dashboard → /outreach
  Review → edit → Send email (Resend, 15/day) or WhatsApp (opens on your phone/WhatsApp Web, 20/day)
  See who opened their page ("Viewed 🔥"), follow up on day 4 and day 11, mark replies, meetings, won/lost
Sunday                                    the content planner gets anonymised totals ("we checked 140 Ahmedabad clinic sites: 62% …")
```

---

## 1 · Database (Supabase, once, 5 minutes)

1. supabase.com → your project → **SQL Editor → New query** → paste all of `supabase/outreach_v1.sql` → **Run**.
   Safe to run twice. It adds the outreach columns, `lead_events` and `suppression`, and **locks every table**:
   the public (anon) key can no longer read or change leads. Until now anyone with your site's anon key could download all leads.
2. **Project Settings → API**: copy the **Project URL**, the **anon public** key and the **service_role** key.
   The service_role key is a master key: only in `.env.local`, `.env` and GitHub secrets, never in a browser or a commit.
3. Free plan note: a project pauses after 7 days without activity. The nightly job keeps it awake.

## 2 · Dashboard (this repo, your PC)

`.env.local` (gitignored):
```
NEXT_PUBLIC_SUPABASE_URL=https://xxxx.supabase.co
SUPABASE_SERVICE_ROLE_KEY=eyJ...            # server only (the browser now talks to /api/db, not to Supabase)
RESEND_API_KEY=re_...
OUTREACH_FROM=Chaitanya Gohar <hello@oddlambda.com>   # domain verified in Resend
OUTREACH_REPLY_TO=hello@oddlambda.com
OUTREACH_SENDER_NAME=Chaitanya Gohar
OUTREACH_CITY=New Delhi, India              # shown under your name in every email
# OUTREACH_POSTAL_ADDRESS=...               # optional; add one (a virtual office is fine) before emailing anyone in the US
OUTREACH_DAILY_CAP=15
OUTREACH_WHATSAPP_DAILY_CAP=20
GEMINI_API_KEY=...                          # used by the old scripts and /api/research
GEMINI_MODEL=gemini-flash-latest
DASHBOARD_PASSWORD=pick-a-long-one          # only needed if you ever run the dashboard anywhere but localhost
# RESEND_WEBHOOK_TOKEN=random-string        # optional, see step 4
```
`NEXT_PUBLIC_SUPABASE_ANON_KEY` is no longer needed by the dashboard (keep it for the content engine's review pages).

Run it: `npm install` → `npm run dev` → http://localhost:3000/outreach.
Keep it on your PC (free). Vercel's free Hobby plan is for non-commercial use, so don't host the dashboard there for the business.

What changed in the existing app:
- `lib/supabase.ts` is now a tiny client that sends every query to `/api/db`, which runs it with the server key (whitelisted tables only). Your existing pages work unchanged.
- `/api/send` and `/api/whatsapp`: opt-out list, daily caps, your name, city (or address) and opt-out line on every email, `List-Unsubscribe` header, events logged.
- `/api/scrape-multi`: no more shell command built from user input (it was injectable).
- Scripts read `SUPABASE_SERVICE_ROLE_KEY` and `GEMINI_MODEL`; the RERA line in `generate.js` only appears when the lead really came from RERA.

## 3 · Nightly engine (content engine repo + GitHub)

Content engine `.env` (Studio → Settings → **Prospects**): `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_ANON_KEY`, `GEMINI_API_KEY`, `OUTREACH_SENDER_NAME`.

GitHub → content engine repo → Settings → Secrets and variables → Actions:
| Secret | Value |
|---|---|
| `SUPABASE_URL` | Project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | service_role key |
| `SUPABASE_ANON_KEY` | anon public key (goes into review pages to log views and opt-outs; that's all it can do now) |
| `GEMINI_API_KEY` | aistudio.google.com → Get API key (free tier) |
| `GOOGLE_PLACES_API_KEY` | optional, needs a billing card; without it OpenStreetMap is used |

Variables tab: `WHATSAPP_NUMBER` (+91…, for the WhatsApp button on review pages), `OUTREACH_SENDER_NAME`, and optionally `PROSPECT_VIDEOS` = `1`.
The R2 secrets are already there from the autopilot.

Edit `brands/oddlambda/prospects.json` if you like (it's ready as is):
- **focus_cities** (14 metros) get 70% of each night's searches (`focus_share`); **other_cities** (40 cities across the other states) get the rest.
  Add any city; write both spellings as `"Bengaluru|Bangalore"`.
- **niches**: 48 business types, from restaurants and clinics to manufacturers and wholesalers. Each night picks 6 city × type searches
  (`searches_per_run`) at random, so all of India gets covered over the weeks.
- **proof_points**: only real, checkable facts such as "Built the website for <real client>"; leave it empty otherwise.

Test it: Actions → **Prospects · nightly** → Run workflow (step `run`). Then open /outreach → **To review**.
On the PC: `python -m engine prospect run` (add `--videos` for tier-A videos), or one step: `discover | qualify | video | page | draft | report | insights`,
e.g. `python -m engine prospect video --id 123` makes the video for one lead.

Free-tier budget: the nightly job takes ~8–12 minutes (≈300 of 2,000 GitHub minutes a month; the autopilot uses 800–1,200).
Videos add ~3 minutes each in the cloud, so they're off by default: make them on the PC (`prospect video`) or set `PROSPECT_VIDEOS=1` and keep `tier_a_per_run` at 3.

## Demo websites (v2.5)

Gyms, interior designers, restaurants/cafés and real estate businesses get a **live demo website** with their name, area, phone and Google rating
(`engine/demos/*.html`), hosted privately next to their review page. Review pages lead with it, emails and WhatsApp messages mention it,
and an opened demo counts as a view. Content in the demos is clearly marked as sample (no invented prices, reviews or projects).
Other business types get the review page with findings and your work, without a demo.

**Make the templates better: Studio → Demo websites.** Add reference sites (link, screen recording, one line on what you like), download the
*design pack*, attach it in a Claude chat ("Follow PROMPT.md in this zip"), import the zip Claude sends back, check the preview and send to cloud.
You can also add new business types (salons, dentists …) there. Real estate and cafés already have 3D templates built from your first references.

**Your work** on every review page comes from `portfolio` in `brands/oddlambda/prospects.json` (name, url, short description). The nightly
job screenshots each site once; after a redesign run `python -m engine prospect portfolio --force`.

**Refresh leads you haven't contacted yet** (after this update, or after editing a template): Actions → Prospects · nightly → Run workflow → step `refresh`,
or `python -m engine prospect refresh`. It rebuilds demos and review pages and re-drafts messages that should now mention the demo.
Links you open from /outreach add `?preview=1`, so your own clicks don't count as their views.

## 4 · Email replies and bounces (optional, free)

Resend → Webhooks → add `http://<public URL>/api/webhook/resend?token=<RESEND_WEBHOOK_TOKEN>` with `email.bounced`, `email.complained`
(and `email.received` if you use Resend inbound). Bounces and spam complaints go on the opt-out list automatically.
The dashboard runs on localhost, so this needs a public URL (e.g. a free Cloudflare Tunnel). Without it, mark replies by hand: **They replied**.

## 5 · Your daily routine (~20 minutes)

1. /outreach → **Viewed 🔥** first: they opened their review page. Call or WhatsApp them today.
2. **Follow-ups due**: one click each (day 4, then day 11; never more than 3 touches).
3. **To review**: tier A first. Read the findings, open their review page, tweak the message, **Send email** and/or **WhatsApp**.
   WhatsApp opens with the text filled in; you press send from your own number.
4. Mark **They replied / Meeting booked / Won / Lost**. **Report** shows which niches, cities and opening problems get replies.

## Rules this system keeps (please keep them too)

- Every pitch uses only what was measured or found. No invented numbers, clients or compliments. The concept sketch is labelled "concept, not live".
- Emails: one business at a time, ≤15 a day, your real name, company, website, city and a one-click way out; opt-outs and bounces are never contacted again.
- WhatsApp: personal click-to-chat from your phone, ≤20 a day, a "reply STOP" line. No bulk tools or the WhatsApp API for cold messages
  (numbers that do that get reported and banned).
- Review pages are private (noindex, random link). Audits are never posted publicly. Content uses only anonymised totals.

## Clean up the repo (once)

Your repo is public-facing on GitHub. The new `.gitignore` stops these coming back; remove the ones already committed:
```powershell
git rm --cached outreach.db leads_export.csv test.csv debug-maps.png rera-debug-*.png rera-debug-page.html tempCodeRunnerFile.java
git commit -m "Remove local data and debug files"
git push
```
Then make the repo **private** (GitHub → Settings → Danger zone → Change visibility). The legacy `oddlambda_outreach.py` still works but the nightly engine replaces it.
