# Weekly autopilot (v2.3)

The system plans, makes and schedules next week's **tech insights**, **website inspiration** and **trending** posts.
You spend about 30 minutes on Monday: paste one prompt into Claude to plan next week, and approve this week's posts. Approved posts go out all week from the cloud, even when your PC is off.
Client work, offers, audits and testimonials stay with you (the yellow "your slot" days).

```
Sunday 19:00   GitHub (cloud)       results → last week's report card → trends → next week's brief + empty plan
Monday         You                  paste the Monday prompt (WEEKLY_PROMPT.md) into Claude, then approve THIS week's posts
               Claude (your plan)   researches and fills NEXT week's plan: real sites, real news, hooks (you see the table first)
               GitHub               captures the sites, grabs the posts
               Claude               writes the storyboards and captions, checks them
               GitHub               renders, uploads to Cloudflare R2, schedules, opens the "Weekly plan" issue for next Monday
Mon–Sat        GitHub               posts approved items at their times (hourly, 09:30–22:30 India time), pulls results daily
```

Nothing posts without your approval. Everything here is free on the tiers you already have:
GitHub Actions (private repo: 2,000 minutes a month; the autopilot uses roughly 800–1,200),
Cloudflare R2 (10 GB, no download fees) and your Claude plan (you paste the Monday prompt into a Claude chat, no API bill).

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

**A · The Monday prompt (recommended, uses your Claude plan).** Every Monday open a new Claude chat and paste the prompt in
**WEEKLY_PROMPT.md**. Claude opens the repo, reads `weeks/<next week>/brief.md`, researches, shows you the plan as a table
(change anything you like), waits for the cloud to capture the sites, writes and checks the storyboards and captions, and pushes.
By the evening the cloud has rendered next week and opened its "Weekly plan" issue. First Monday: say "this week" instead of "next week".
Claude needs GitHub connected (claude.ai → Settings → Connectors → GitHub) with access to this repo.

**B · Claude API (fully automatic, pay per use).** Set the variable `AUTOPILOT_BRAIN=api` and the secret `ANTHROPIC_API_KEY`.
Sunday's workflow then plans, writes and renders in one go, and `/redo` comments rewrite automatically. Roughly a few US dollars a week.

## 6. Monday: review this week (≈20 minutes)

**On the PC:** Studio → **This week** → **↓ Sync**. Each card shows the day, time, format, the video or slides, and the caption.
- **Approve** (or **Approve all**), then **↑ Send to cloud**. Done for the week.
- **Edit captions & times** opens the package (changing a caption needs approval again).
- **Edit scenes** → then **Re-render** (renders in the cloud after you send; or **Render on this PC**).
- **Redo…** with a note ("punchier hook", "different site"): send to cloud, then in your Monday chat say "do the redo items" (or the next Monday prompt picks them up).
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

## 8. If something goes wrong

| What you see | Do this |
|---|---|
| A card says **Failed: capture came out blank** | The site hides behind an intro screen or 3D. Redo it ("different site"), or capture it in the Studio with a click/wait and Re-render. |
| No "Weekly plan" issue on Monday | GitHub → Actions: open the latest run, read the red step. Usually a missing secret. Then Actions → *Autopilot · build the week* → Run workflow. |
| Plan has empty "(open slot)" cards | The Monday prompt wasn't run for that week: paste it (say "this week" if it's the current week). |
| A post failed | Package page → read the error → fix → **Post now**, or let the next hourly run retry (3 tries). |
| Actions minutes running low | Weekly mix: fewer reels or hook tests; turn off voice-over. Settings → Billing shows usage. |
| R2 full | Check the lifecycle rule (step 3.4). |

Command line equivalents (PowerShell, `.venv\Scripts\python.exe -m engine …`): `autopilot mix|brief|status|materialize|build|issue|act|approve-all|report`,
e.g. `python -m engine autopilot status --week 2026-W45`, `python -m engine autopilot act --week 2026-W45 --item 3 --do drop`.
