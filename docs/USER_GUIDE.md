# OddLambda Content Engine: User Guide

This guide explains what the system is, how its parts fit together, and how to use it day to day, with examples you can copy.

---

## 1. What the system does

The OddLambda Content Engine turns a website, or a tech topic, into ready-to-post social content for Instagram and Facebook:

| Output | Size | What it is |
|---|---|---|
| **Reel** | 1080×1920, 30–70 s | Motion-graphics video with real site footage, kinetic type, transitions on the beat, and an original soundtrack |
| **Short cut** | 1080×1920, 15–30 s | The best moments of the reel, for reach and Trial Reels |
| **Covers** | 9:16 and 4:5 | Thumbnail for the reel and for the feed |
| **Carousel** | 1080×1350, 7–10 slides | Swipeable post with alt text on every slide |
| **Stories** | 1080×1920 | 2 short videos and a still with room for a link or poll sticker |
| **Captions** | text | Instagram caption, Facebook text, hashtags, first comment, subtitles (.srt) |
| **Review page** | HTML | Everything above on one page, with copy buttons, to check before posting |

It handles **three content types**:

| Type | Use it for | How it's framed |
|---|---|---|
| `client` | Sites **you built** for clients | Case study: "We built…", OddLambda × Client card, tag the client |
| `showcase` | Impressive sites by **others** that you can build too | "Website inspiration · Want a website like this?" It never claims you built them; the engine blocks "we built", "case study" and "our work" for this type |
| `insight` | Tech, AI, automation and web news; tips; explainers | "Tech brief". Every fact needs a dated source; news must be from the last 14 days |

---

## 2. How it works

```
 1. CAPTURE      the website → screenshots (desktop, tablet, phone), page text, colours, fonts
 2. PLAN         storyboard files: which scenes, which text, which music      ← the creative part (Claude)
 3. CHECK        renders every scene's last frame and every transition, checks for
                 cut-off text, crowded scenes, repeats of old posts, content-type rules
 4. PRODUCE      renders the reel(s) + original music + subtitles, covers, carousel, stories
 5. PACKAGE      puts everything in packages/<date>-<name>/ with a review page and captions
 6. POST         manually from the review page, or automatically after approval (Meta setup)
 7. LEARN        the ledger remembers every post, so the next one has to be different and better
```

### Folder map
| Folder | What's inside |
|---|---|
| `engine/` | The Python program (`python -m engine …`) |
| `runtime/` | The animation engine: scenes, transitions, fonts |
| `brands/oddlambda/` | Your logo files, brand settings, `ledger.json` (post history), `LEARNINGS.md` (rules learned from feedback) |
| `projects/<name>/` | One folder per piece of content: `project.json`, `captures/`, storyboards, `content.json`, `build/` |
| `packages/` | Finished, ready-to-post packages |
| `docs/` | This guide, `SCENES.md` (all scene types), `PLAYBOOK.md` (creative rules), `GROWTH.md` (reach plan), `META_SETUP.md` (auto-posting) |

### The files in a project
| File | Who writes it | What it controls |
|---|---|---|
| `project.json` | `new` command, then edited | Name, URL, type, **facts** (the only claims allowed), colours, fonts |
| `reel.json` | Claude (or you) | The reel: list of scenes, text, timing, music |
| `reel-short.json` | Claude (or you) | The 15–30 s cut |
| `covers.json`, `carousel.json`, `stories.json` | Claude (or you) | The other formats |
| `content.json` | Claude (or you) | All captions and hashtags |

---

## 3. Two ways to use it

### A. With Claude (recommended)
Claude researches, writes the storyboard and captions, checks every frame, renders, and sends you a review page. You just ask, review and approve.

**Example requests (start a new chat for each):**

**Client project:**
> Make social content for https://minhas-metals.vercel.app. Client: Minhas Metals Pvt Ltd, furnace manufacturer in Dera Bassi, Punjab. Instagram @minhasmetals. We built the full site in Next.js.

**Showcase:**
> Make a website-inspiration reel about https://deltacafes.com/en. Focus on how they present coffee products.

(If the site is blocked from Claude's environment, Claude will ask you to capture it on your PC and attach the zip; see section 4.)

**Tech news:**
> Make this week's Tech brief: the most important AI, web and automation news from the last 7 days for business owners. Carousel + reel.

**Evergreen tip:**
> Make an insight reel: "Why your website loads slowly: 5 fixes". Include a code tip and a before/after.

**Revising:**
> Make the hook punchier, swap scene 6 for the gallery, and use the house music preset.

**Approving:**
> Approve.  (or: Approve, but change the first line of the Instagram caption to "…")

### B. On your PC, by yourself
Everything except the creative planning runs locally. Use it to capture blocked sites, re-render, or make small edits.

---

## 4. Using it on your PC: step by step

### Every session
```powershell
cd C:\Users\Chait\Downloads\oddlambda-content-engine-v1\oddlambda-content-engine
.\.venv\Scripts\Activate.ps1
```

### Example 1: client project
```powershell
python -m engine new minhas-metals --name "Minhas Metals" --kind client --url https://minhas-metals.vercel.app/
python -m engine capture minhas-metals
start projects\minhas-metals\captures\sheet-desktop.jpg
```
Then either attach a zip of the captures in a Claude chat and ask Claude to make the content:
```powershell
Compress-Archive .\projects\minhas-metals\captures .\minhas-captures.zip
```
…or write the storyboards yourself (Example 4) and continue:
```powershell
python -m engine check minhas-metals
start projects\minhas-metals\build\qa\reel\sheet-settle.jpg
python -m engine produce minhas-metals --workers 4
python -m engine package minhas-metals
start packages\
```

### Example 2: showcase
```powershell
python -m engine new delta-cafes --name "Delta Cafés" --kind showcase --url https://deltacafes.com/en
python -m engine capture delta-cafes
Compress-Archive .\projects\delta-cafes\captures .\delta-captures.zip
```
Attach `delta-captures.zip` in Claude and say: *"Make a website-inspiration package from these captures."*

### Example 3: tech news / tip (no website)
```powershell
python -m engine new tech-brief-w44 --name "Tech brief week 44" --kind insight
```
News needs research, so ask Claude in a chat. Claude fills `sources` in `project.json` with links and dates.

### Example 4: write or edit a storyboard yourself
Copy a finished example and change it:
```powershell
Copy-Item projects\crew-commune\reel.json projects\minhas-metals\
notepad projects\minhas-metals\reel.json
```
A scene looks like this:
```json
{ "type": "browser", "beats": 7, "bg": "ink", "in": "zoom",
  "image": "captures/d-home-0.jpg", "url": "minhas metals · home",
  "chip": "01 · The homepage", "lines": ["Built like", "*a furnace.*"] }
```
- `beats`: length (at 120 bpm, 2 beats = 1 second)
- `bg`: `ink`, `paper`, `accent`, `accent2` or a colour like `"#FFD4AE"`
- `in`: transition (`circle`, `zoom`, `push`, `wipeUp`, `diag`, `blinds`, `whip`…)
- text markup: `*accent colour*`, `~outline~`, `^serif italic^`
- `image`: any file in `captures/` (the contact sheet shows the names)

All 30 scene types are in `docs/SCENES.md`. After editing, run `check` again.

### Example 5: re-render only part of it
```powershell
python -m engine produce minhas-metals --only covers,carousel     # fast: stills only
python -m engine produce minhas-metals --only reel --workers 4     # just the reel(s)
python -m engine music minhas-metals                               # just the soundtrack, to listen
```

### Example 6: record how a post did (makes the next one better)
```powershell
python -m engine ledger add packages\2026-10-27-minhas-metals --scores '{"hook":8,"story":8,"craft":9,"brand":9,"truth":10,"novelty":8,"platform":9}' --feedback "Reel: 4.2k reach, 61 saves, 9 DMs. Loved the furnace intro."
python -m engine ledger show
```

---

## 5. Command reference
| Command | What it does |
|---|---|
| `new <name> --name "…" --kind client\|showcase\|insight [--url …]` | Create a project (name: lowercase, no spaces) |
| `capture <name> [--pages / /about] [--url …]` | Screenshot the site + extract text and colours |
| `brief <name>` | Print everything needed to plan: site text, past posts, learnings |
| `check <name> [reel-short.json]` | Contact sheets + quality and rule checks |
| `produce <name> [--only reel,covers,carousel,stories] [--workers N]` | Render |
| `qa-video <file.mp4>` | Check a video meets Instagram/Facebook specs |
| `package <name>` | Build the review package in `packages\` |
| `approve <package>` / `publish <package> --dry-run` / `--yes` | Auto-posting (after Meta setup) |
| `ledger show` / `ledger add …` | Post history and feedback |

---

## 6. Posting manually
1. Open `packages\<date>-<name>\index.html` in your browser.
2. **Reel:** upload `reel.mp4`, choose `covers\cover-9x16.jpg` as the cover, and paste the Instagram caption. Add the first comment after posting. On Facebook, you can upload `reel.srt` as captions.
3. **Short cut:** post `reel-short.mp4` as a Trial Reel (Instagram → Reel → Advanced settings → Trial) a day before or after.
4. **Carousel:** upload `carousel\slide-01…` in order, paste the carousel caption, and add alt text from the review page.
5. **Stories:** post the files in `stories\` on reel day; add a link sticker to the last one.
6. **Client posts:** invite the client as a **collaborator** when posting.

Weekly rhythm and reach tips: `docs\GROWTH.md`.

---

## 7. Troubleshooting
| Problem | Fix |
|---|---|
| `invalid choice: 'Something'` | You typed a name where a command goes. Format: `python -m engine <command> <project-name>` |
| `UnicodeDecodeError … cp1252` | Old engine version. Update to v1.3, or run `$env:PYTHONUTF8 = "1"` first |
| `invalid int value` | Two commands were pasted on one line; run them separately |
| Project not found | Use the folder name you gave `new` (e.g. `minhas-metals`), not the display name |
| Capture shows a loader or cookie banner | Tell Claude the site; it will add a hiding rule in `project.json → capture.css` |
| Phone scroll is blank on a 3D site | Use `captures/ms-home.jpg` (stacked frames) instead of `mf-home.jpg` |
| `check` errors about "implies OddLambda built this site" | Showcase posts can't use "we built / case study / our work". Rephrase as inspiration |
| `check` error about sources | Insight posts need `sources` with url and date in `project.json` |
| Claude can't open a site | Add the domain in claude.ai Settings → Capabilities → allowed domains (new chat), or capture on your PC and attach the zip |

---

## 8. Rules the system enforces
- Every number and claim comes from `facts` or `sources`. Nothing invented, including no fake testimonials or results.
- Showcase posts never claim or imply you built the site.
- No reused hooks, scene sequences or music; each post must add a new technique.
- Nothing is posted without your approval.
