# OddLambda Content Engine 3.0 + Studio

Turns websites, offers, client reviews and tech news into scroll-stopping social content: **motion-graphic Reels with original music, 4:5 carousels, Stories, covers, captions and subtitles**, then **posts them to Instagram and Facebook after you approve**.

**Start here**
1. **SETUP.md**: install on Windows (`Setup.bat`), connect Meta, Vercel and (optionally) the Claude API.
2. **Start Studio.bat**: opens **OddLambda Studio** in your browser (http://127.0.0.1:8765).
3. **USER_GUIDE.md**: how to make each kind of content, edit, approve, schedule and post.
4. **Studio → Content packs**: import, approve and send live. Set up the posting timer once: **CLOUD_TIMER.md**.
5. **AUTOPILOT.md** + **WEEKLY_PROMPT.md**: the older weekly autopilot (off by default). The system plans, makes and schedules next week; you approve on Monday; it posts from the cloud while your PC is off.

New in 3.0: **content packs**. Claude makes 10 to 15 days of posts in a chat and gives you a zip; you import it, change anything, approve and press Send live; the Studio posts on time and gives you a results file for the next pack. Also: a reliable posting timer (CLOUD_TIMER.md), tokens can no longer end up in saved error messages, Facebook video stories work from Windows, and the report card no longer calls a post seen by 6 people the best one. The weekly autopilot is off by default.

New in 2.3: **weekly autopilot** (cloud on GitHub Actions + Cloudflare R2, Monday planning prompt for Claude (WEEKLY_PROMPT.md), Monday review in the Studio or from your phone via a GitHub issue), a **Weekly mix** (how many reels, carousels, single images and stories; topic split; days, times, your own slots), **performance tracking** with a weekly report card that feeds the next plan, single-image posts, a still-live check that flags posts Instagram removed, and spaced-out automated posting.

New in 2.2: human-sounding voice-over (Google / Azure / ElevenLabs / free offline / your own recording), word-by-word captions, a daily trend radar with one-click breaking-news reels, real posts and articles grabbed from links, talking-head reels with auto captions, hook tests as Instagram Trial Reels, best-time scheduling, no-music versions for trending sounds, LinkedIn cross-posting, and POV / Rate-this / save-send formats.

Eight kinds of content: breaking news, talking head, client case studies, website inspiration (never claims authorship), tech insight/news (with dated sources), festival offers (price countdown, WhatsApp CTA, landing page), private prospect audits, and testimonials (with consent). Planning is done by Claude, either in a claude.ai chat (mode A) or automatically via the API (mode B), or from built-in templates.

```
URL ──capture──▶ captures/ + content.json
                    │  (Claude or a template plans: reel.json, carousel.json, stories.json, covers.json, content.json)
                    ▼
               check ──▶ contact sheets, overflow audit, readability, novelty vs ledger, honesty rules per kind
                    ▼
              produce ──▶ reel.mp4 (+ original music, .srt) · cuts · covers · carousel · stories · Hindi / 4:5 ad versions
                    ▼
              package ──▶ packages/<date>-<slug>/ (review page, captions, manifest, optional landing page)
                    ▼
     you review → approve ──▶ publish on schedule (Meta Graph API) ──▶ results → ledger → better next posts
```

## What makes the output good
- **Motion runtime** (`runtime/`): GSAP timeline, deterministic and frame-accurate. 37 scene types, 18 transitions, 6 text effects, auto-fitting headlines, safe areas for 9:16 / 4:5 / 1:1, and a scene counter whose colour adapts to each scene.
- **Real site footage**: desktop, tablet and phone captures plus full-page scrolls, placed in device frames.
- **Original soundtrack** (`engine/music.py`): six genre presets composed from code to the storyboard, with the drop on the reveal, a breakdown, whooshes on every cut, and an impact on the outro. Royalty-free, mastered to −14 LUFS, 48 kHz.
- **Quality gate** (`engine/qa.py`): fails on clipped or out-of-frame text and wrong specs; warns on crowded scenes, repeated transitions, slow hooks, and anything too similar to recent posts.
- **Memory** (`brands/<brand>/ledger.json`, `LEARNINGS.md`): every post's fingerprint, scores and feedback; new work must differ and must declare a new technique.

## Setup (macOS / Linux; Windows: see SETUP.md)
```bash
pip install -r requirements.txt
python -m playwright install chromium     # skip if Chromium for Playwright is already installed
# ffmpeg must be on PATH (brew install ffmpeg / apt install ffmpeg)
```
Posting to Facebook and Instagram needs a one-time Meta + Vercel setup: see [docs/META_SETUP.md](docs/META_SETUP.md).

## Command line
Everything the Studio does is also a command (full list in USER_GUIDE.md §11):
```bash
python -m engine new acme --name "Acme Studio" --url https://acme.vercel.app
python -m engine capture acme                 # screenshots + copy + palette
python -m engine brief acme                   # planning input: site copy, past posts, learnings, rubric
#   write projects/acme/{reel,covers,carousel,stories,content}.json   (or: python -m engine ai acme · bundle/import · template)
python -m engine check acme                   # contact sheets in projects/acme/build/qa/
python -m engine produce acme                 # renders everything (about 3–5 min for a 60 s reel on 2 cores)
python -m engine package acme                 # packages/<date>-acme/index.html → review
python -m engine approve packages/<date>-acme
python -m engine publish packages/<date>-acme --dry-run   # then --yes, or run the GitHub "Publish package" workflow
python -m engine ledger add packages/<date>-acme --scores '{"hook":8,"story":8,"craft":9,"brand":9,"truth":10,"novelty":8,"platform":9}' --feedback "owner: loved the course map"
```

## Layout
| Path | What |
|---|---|
| `runtime/` | stage.html, runtime.js (timeline, transitions, text fx, auto-fit), scenes.js (scene library), base.css, fonts (OFL), GSAP |
| `engine/` | capture, audit, render, music, qa, templates, produce, package, landing, host, publish, meta_tools, ai, bundle, settings, ledger, CLI (`python -m engine`) |
| `brands/oddlambda/` | logo assets, brand.json (voice, hashtags, defaults), ledger.json, LEARNINGS.md |
| `projects/<slug>/` | project.json (facts!), captures/, storyboards, content.json, build/ |
| `packages/` | review-ready and published packages |
| `docs/` | SCENES.md (storyboard reference), PLAYBOOK.md (creative rules), META_SETUP.md |
| `studio/` | OddLambda Studio: local web app (FastAPI server + plain JS UI) |
| `.github/workflows/` | optional cloud posting: `publish.yml` (one package), `publish-due.yml` (scheduled posts, hourly 09:30–22:30 IST), `autopilot-*.yml` (weekly autopilot, see AUTOPILOT.md) |
| `skill/SKILL.md` | the Claude skill that drives the engine |

`projects/diwali-sample` is a worked example (sample prices; delete it before real use).

## Licences
Fonts: SIL OFL (see runtime/fonts/LICENSES.md). GSAP: free under the GreenSock standard licence. Music is generated by the engine and owned by you. Screenshots are of your clients' sites, so share with their consent.
