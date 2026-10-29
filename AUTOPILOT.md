# Weekly autopilot (v2.3)

The system plans, makes and schedules next week's **tech insights**, **website inspiration** and **trending** posts.
You spend about 30–40 minutes on Monday: plan next week with Claude in a chat (two zips), and approve this week's posts. Approved posts go out all week from the cloud, even when your PC is off.
Client work, offers, audits and testimonials stay with you (the yellow "your slot" days).

```
Sunday 19:00   GitHub (cloud)       results → last week's report card → trends → next week's brief + empty plan
Monday         You + Claude chat    planner pack → Claude researches NEXT week's plan (you see the table first) → import
               Studio (your PC)     captures the sites, grabs the posts
               You + Claude chat    writer pack → Claude writes the storyboards and captions → import → ↑ Send to cloud
               GitHub               renders, uploads to Cloudflare R2, schedules, opens the "Weekly plan" issue for next Monday
Mon–Sat        GitHub               posts approved items at their times (hourly, 09:30–22:30 India time), pulls results daily
```

Nothing posts without your approval. Everything here is free on the tiers you already have:
GitHub Actions (private repo: 2,000 minutes a month; the autopilot uses roughly 800–1,200),
Cloudflare R2 (10 GB, no download fees) and your Claude plan (a normal Claude chat, no API bill; Claude never gets access to GitHub).

---

## 1. Link this folder to GitHub (once)

Your repo: `github.com/chaitanyagohar/oddlambda-content-engine` (keep it **private**).
In PowerShell, in the engine folder:

```powershell
cd C:\Users\Chait\Downloads\oddlambda-content-engine-v1\oddlambda-content-engine
git --version                      # if missing: winget install --id Git.Git -e   (then reopen PowerShell)
git status                         # "not a git repository"? run the next block; otherwise skip it
```
```powershell
git init -b main
git remote add origin https://github.com/chaitanyagohar/oddlambda-content-engine.git
git fetch origin
git reset origin/main              # keeps all your files; they become changes on top of GitHub's copy
```
(If `git fetch`/`reset` says the remote is empty, skip `reset`.) Then:
```powershell
git add -A
git commit -m "OddLambda v2.3 autopilot"
git push -u origin main
```
`.env` (your secrets), `.venv`, renders and package videos are never uploaded: `.gitignore` keeps them out.
After this, the Studio's **↓ Sync** and **↑ Send to cloud** buttons (This week page) do the git work for you.

## 2. Turn on the cloud (GitHub settings)

On github.com → your repo → **Settings**:

1. **Actions → General → Workflow permissions**: choose **Read and write permissions**, tick **Allow GitHub Actions to create and approve pull requests**, Save.
2. **Secrets and variables → Actions → Secrets → New repository secret**, one each (copy the values from Studio → Settings or your `.env`):

| Secret | Needed for |
|---|---|
| `META_PAGE_ID`, `META_PAGE_TOKEN`, `META_IG_USER_ID` | posting + results |
| `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `R2_PUBLIC_URL` | hosting (step 3) |
| `GOOGLE_TTS_KEY` | only if you turn on voice-over in the Weekly mix |
| `LINKEDIN_TOKEN`, `LINKEDIN_PERSON` (and `LINKEDIN_ORG_ID` for a Page) | only for LinkedIn |
| `ANTHROPIC_API_KEY` | only for the API brain (step 5, option B) |

3. **Variables** tab (optional): `MAX_POSTS_PER_RUN` = `3` (spacing), `AUTOPILOT_BRAIN` = `api` only for option B.
4. **Actions** tab: if GitHub asks, click **I understand my workflows, go ahead and enable them**.

The workflows (in `.github/workflows/`):
`autopilot-prepare` (Sunday), `autopilot-build` (on every plan/storyboard push), `autopilot-commands` (phone commands), `publish-due` (posting, hourly).

## 3. Cloudflare R2: free public hosting for the media (once, ~10 minutes)

Instagram downloads each video/image from a public link, and the cloud needs the files when your PC is off.
1. Sign in at dash.cloudflare.com (free account). Open **R2 Object Storage**. Cloudflare may ask for a card to switch R2 on; at this usage you stay inside the free tier (10 GB stored, free downloads).
2. **Create bucket** → name `oddlambda-media` → Create.
3. Bucket → **Settings → Public access → R2.dev subdomain → Allow**. Copy the **Public R2.dev Bucket URL** (`https://pub-….r2.dev`) → that's `R2_PUBLIC_URL`.
   (If oddlambda.com's DNS is on Cloudflare you can instead add a custom domain like `media.oddlambda.com`; the r2.dev link is fine for this.)
4. Bucket → **Settings → Object lifecycle rules → Add rule**: prefix `packages/`, delete objects after **45 days**. Keeps you far below 10 GB forever.
5. R2 overview → **Account ID** (right side) → `R2_ACCOUNT_ID`.
6. R2 overview → **Manage R2 API tokens → Create API token** → permission **Object Read & Write**, apply to bucket `oddlambda-media` → Create. Copy **Access Key ID** and **Secret Access Key** (shown once).
7. Put the five values in **Studio → Settings → Cloudflare R2** (for this PC) and in the GitHub secrets (step 2).
   Test: open any package in the Studio → **Put online**. The link it shows should open your video.

## 4. Set the weekly mix

Studio → **Weekly mix** (set a week ahead). Defaults: 4 reels, 2 carousels, 1 single image, stories with each post,
40% tech insights / 40% website inspiration / 20% trending, Monday–Saturday with **Thursday as your slot**,
reels 19:30, carousels and images 13:30, stories 10:30, one hook test a week, LinkedIn on, voice-over off.
"Your slot" days get no autopilot post: use them for client work, offers or testimonials.
The cloud posts on the half hour (09:30–22:30), so pick times ending in :30.

## 5. The planner (the "brain")

**A · Claude chat with zips (recommended, uses your Claude plan, Claude never touches GitHub).** Every Monday:
Studio → This week → Next week → ↓ Sync, then the **Plan this week with Claude (chat)** box: download the planner pack,
attach it in a new claude.ai chat with "Follow PROMPT.md in this zip", check the plan table, import the zip Claude sends,
let the Studio capture the sites, download the writer pack, same again, import, **↑ Send to cloud**. Step by step: **WEEKLY_PROMPT.md**.

**B · Claude API (fully automatic, pay per use).** Set the variable `AUTOPILOT_BRAIN=api` and the secret `ANTHROPIC_API_KEY`.
Sunday's workflow then plans, writes and renders in one go, and `/redo` comments rewrite automatically. Roughly a few US dollars a week.

## 6. Monday: review this week (≈20 minutes)

**On the PC:** Studio → **This week** → **↓ Sync**. Each card shows the day, time, format, the video or slides, and the caption.
- **Approve** (or **Approve all**), then **↑ Send to cloud**. Done for the week.
- **Edit captions & times** opens the package (changing a caption needs approval again).
- **Edit scenes** → then **Re-render** (renders in the cloud after you send; or **Render on this PC**).
- **Redo…** with a note ("punchier hook", "different site"): send to cloud, then download the writer pack (redo items only), give it to Claude in a chat, import, send to cloud.
- **Next week** moves the post to the same kind of slot next week. **Drop** removes it.

**On the phone:** open the issue **"Weekly plan 2026-Wxx"** in the GitHub app. Tick the posts, then comment **/approve**.
Other comments: `/approve all` · `/drop 3` · `/move 3` · `/redo 3 shorter, start with the price` · `/restore 3`.
Only you (the repo owner) can run these. The bot replies with what it did and refreshes the checklist.

## 7. During the week

- Posts go out at their times, at most 3 per hourly run (spacing), stories in the morning, hook-test Trial Reels on the following days.
- **Results** are pulled every evening and the **still-live check** marks posts Instagram removed (badge "Removed" in Results and the report card).
- Sunday's **report card** (`weeks/<week>/report.md`, also in the Studio and the issue) shows reach, saves, shares, follows,
  the best posts, what worked by format/topic/day/hour/voice, hook-test winners, and what to change. The planner reads it.
- The Studio on your PC doesn't post autopilot weeks (the cloud does, so nothing posts twice). Change that in Settings → Weekly autopilot.

## Speed of capturing (your PC)
Capturing takes a few minutes per inspiration site (pages × desktop/phone/tablet, then 14-second scroll recordings).
- Sites are captured 2 at a time (`AUTOPILOT_PARALLEL=2` in `.env`; 1 on a slow PC, 3 on a strong one). Each finished site is saved straight away.
- 3D is drawn in software by default (`CAPTURE_GPU=0`): reliable on every PC. `CAPTURE_GPU=1` uses the graphics card (faster on some PCs; if a site hangs or comes out black it retries in software). A site whose page hangs is skipped after 2.5 minutes instead of trying every page.

## Prospects (sales engine, v2.4)
`prospects-nightly` (02:30 India time) finds local businesses with no or weak websites, checks them, puts a private review page for each
on R2 and drafts a pitch into your sales dashboard (/outreach) for approval. Nothing is sent automatically. Setup and daily routine: **OUTREACH.md**.
The Sunday planner brief also gets anonymised totals from these checks for insight posts (never naming a business).

## 8. If something goes wrong

| What you see | Do this |
|---|---|
| A card says **Failed: capture came out blank** | The site hides behind an intro screen or 3D. Redo it ("different site"), or capture it in the Studio with a click/wait and Re-render. |
| No "Weekly plan" issue on Monday | GitHub → Actions: open the latest run, read the red step. Usually a missing secret. Then Actions → *Autopilot · build the week* → Run workflow. |
| Plan has empty "(open slot)" cards | That week wasn't planned yet: This week page → that week → planner pack (WEEKLY_PROMPT.md). |
| A post failed | Package page → read the error → fix → **Post now**, or let the next hourly run retry (3 tries). |
| Actions minutes running low | Weekly mix: fewer reels or hook tests; turn off voice-over. Settings → Billing shows usage. |
| R2 full | Check the lifecycle rule (step 3.4). |

Command line equivalents (PowerShell, `.venv\Scripts\python.exe -m engine …`): `autopilot mix|brief|status|materialize|build|issue|act|approve-all|report`,
e.g. `python -m engine autopilot status --week 2026-W45`, `python -m engine autopilot act --week 2026-W45 --item 3 --do drop`.
