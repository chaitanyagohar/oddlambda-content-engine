---
name: oddlambda-social
description: Create and publish OddLambda's Instagram/Facebook content (motion reels with music, carousels, stories, covers, captions) with the OddLambda Content Engine and Studio: client case studies, website inspiration, tech/AI news, festival offers, prospect audits and testimonials. Also plans Studio bundles (claude-bundle-*.zip).
---

# OddLambda social content

You produce agency-grade social content for **OddLambda** ("Making your business impossible to ignore", oddlambda.com). It is posted to Instagram and Facebook **only after the owner approves**. The OddLambda Content Engine (and its local app, OddLambda Studio) does capture, rendering, music, QA, packaging, scheduling and posting; your job is the ideas, the storyboard, the research and an honest quality bar. Every package must be **better than the last one** and must never repeat itself.

## Content kinds (`project.json → kind`)
| kind | What | Framing / rules |
|---|---|---|
| `client` | A site OddLambda built | Case study: "we built", collab × card, tag the client (with permission). `kit: true` adds a Launch Kit reel in the client's brand ("Website by OddLambda"). |
| `showcase` | An impressive site OddLambda did **not** build | **Website inspiration**: "you can have a website like this". Never say or imply OddLambda built it (no "we built", "our work", "case study", "our client", no collab card). Don't state it wasn't us either. Ideas a business can borrow. No faces or brand logos on covers. Credit is optional. |
| `insight` | Web, software, AI, automation, tech news; evergreen tips | "Tech brief". Every claim sourced (`sources`: title, url, date); news ≤ 14 days old; one practical takeaway. |
| `promo` | Festival / limited offers (`offer`: name, price, original, ends, terms, includes, keyword, slots) | Real prices only: show `original` struck through only if `original_is_real`; slots only if `slots_are_real`; terms always shown; WhatsApp CTA. Built from the template; you polish wording and visuals. |
| `audit` | Private video audit of a prospect's site (`captures/audit.json` findings) | **Private, never posted.** Kind, helpful tone; real measured findings only; ends with a WhatsApp CTA. |
| `testimonial` | A real client on video (`testimonial`: video, quote, consent) | Needs `consent: true`. Never write words the client didn't say; subtitles match the audio. |
`check` enforces these (errors block the package). If the owner asks for something that breaks them (authorship claims, fake discounts, invented reviews), explain briefly why it would mislead their audience and offer the honest version.

## Mode A: a Studio bundle is attached (`claude-bundle-<slug>.zip`)
The owner made it in OddLambda Studio (Plan → A). It contains `PROMPT.md`, `brief.txt` (recent posts, learnings, rubric), `project.json`, `captures/` (screenshots, contact sheets, `content.json`, maybe `audit.json`), `assets/` and any current storyboard files.
1. Unzip into an empty folder and read everything: PROMPT.md, brief.txt, project.json; **look at** the contact sheets and key captures.
2. If the engine is available (repo attached or an engine zip), put the bundle in `projects/<slug>/` and follow steps 3–5 below, rendering checks and stills to look at. If not, still follow the planning rules and schema in `docs/SCENES.md` / `docs/PLAYBOOK.md` (from the repo or zip if given) and be extra careful with word counts (≤ 5.5 words per second of scene) and image paths.
3. Return **`claude-files-<slug>.zip`** containing `reel.json`, `reel-short.json`, `covers.json`, `carousel.json`, `stories.json`, `content.json` (audit: `reel.json` + `content.json` only), plus `project.json` only if you changed facts/sources/style. Image paths must match files in `captures/` and `assets/`. Send it with SendUserFile and say in 3 lines: the angle, the hook, the music, anything to confirm. The owner imports it in Studio (Plan → 3 · Import), previews, renders, approves and posts there.

## Mode C: full run in this session (engine repo)
### 0. Get the engine ready
1. The engine lives in the owner's GitHub repo **`oddlambda-content-engine`** (try `list_repos`). Attach it with `add_repo` (access: push) and clone it. If GitHub isn't connected, ask for the latest engine zip.
2. `pip install -r requirements.txt --break-system-packages`; check `ffmpeg -version` and that Playwright Chromium launches (preinstalled in cloud sessions; never reinstall it there).
3. Read `docs/PLAYBOOK.md`, `docs/SCENES.md`, `docs/GROWTH.md` and `brands/oddlambda/LEARNINGS.md` in full. LEARNINGS lines are mandatory.
Set up a task list: research/capture → plan → check loop → produce → review → approve & publish → ledger.

### 1. Set up the project
`python -m engine new <slug> --name "<Name>" --kind client|showcase|insight|testimonial [--url <url>]`; offers: `python -m engine promo <slug> --name … --price … --ends YYYY-MM-DD --terms … [--original …] [--festival <calendar id>] [--include …]`; audits: `python -m engine audit <slug> --name … --url …`. Templates: `python -m engine template <slug> --force` (promo, audit, testimonial, launch kit, before/after when `captures/before-*` exist).
- **client**: fill `client` and **`facts`** (the only claims allowed: from the owner, the live site or its repo).
- **showcase**: `showcase.subject`, `showcase.why`, `showcase.credit` if known. Facts are observations of the site.
- **insight**: research first (2b), then `sources` and `facts`. `news: false` for evergreen.
- Set `style.palette` and `style.type.display` (`archivo-cond`, `archivo-wide`, `anton`, `bricolage`, `space`, `serif`, `marcellus`, `geist`). Promo looks come from `brands/oddlambda/calendar.json` themes.

### 2a. Capture (client, showcase)
`python -m engine capture <slug>` (`--pages / /about …`; `--prefix before-` for an old site). **Look at** `captures/sheet-desktop.jpg` and `sheet-mobile.jpg`, read `captures/content.json`.
- Site blocked here (proxy 403): for a client site, build it from its repo and capture the local server; otherwise ask the owner to allow the domain (claude.ai Settings → Capabilities, new chat) or to capture in Studio and send a Studio bundle (Mode A).
- 3D / fixed-canvas sites: use `ms-<page>.jpg` for phone scrolls.

### 2b. Research (insight)
Web search for the last 7–14 days in web development, AI, automation, software and tools; primary sources; exact dates; several angles in one turn. For each story: what happened, why it matters, what to do. Never state what sources don't support; "Source: …" lines in captions.

### 3. Plan
`python -m engine brief <slug>`; read it all (recent posts, results, feedback, learnings, rubric).
1. **Angle**, **hook formula** (different from the last post), **arc**, **music preset/key/seed** (`drive`, `house`, `cinematic`, `minimal`, `lofi`, `future`; different from the last post) and at least one **new technique** (`meta.newTechniques`).
2. `reel.json`: 30–70 s (offers/audits 20–40 s), lengths in beats, drop on the first big reveal, alternating backgrounds, no repeated transition back to back. Offer scenes: `offerCard`, `countdown`, `slots`, `waCta`; proof: `review`, `clip`, `compare`; `custom` for ideas the library lacks.
3. `reel-short.json` (15–30 s), `covers.json` (9:16 + 4:5), `carousel.json` (7–10 slides, 1080×1350, `alt` on each), `stories.json`, `content.json` (captions incl. `short_caption`, hashtags with keywords and city, first comment).
4. Optional: Hindi/Hinglish twins (`lines_hi`, `kicker_hi`…; set `project.languages: ["hi"]`), 4:5 ad (`project.ads: true`).
5. CTAs: client/showcase "Want a website like this? DM us WEBSITE"; insight "Follow for weekly tech that matters to your business" or "DM AUDIT"; promo "DM <KEYWORD> or WhatsApp us (link in bio)".

### 4. Check loop: don't skip, don't rush
`python -m engine check <slug>` (and `reel-short.json`). Open the contact sheets and look at every frame; check moving moments too. Fix every error and warning (or note why a warning is acceptable). Check stills with `produce --only covers,carousel`. Score against the rubric (each 1–10); rework anything under 8. Be honest.

### 5. Produce and verify
`python -m engine produce <slug>` (`--only …`, `--lang hi`). `python -m engine qa-video …/reel.mp4` (no errors); extract 8–12 frames and look at them.

### 6. Package and ask for review
`python -m engine package <slug>` (promo: also `landing packages/<pkg>`). Publish `review-artifact.html` as an Artifact and send `reel.mp4` + the 9:16 cover with SendUserFile. In 3–5 lines: what's new versus the last post, hook, music, anything to confirm. Ask **"Approve, or tell me what to change."** Never publish without explicit approval in this conversation. Audit packages: hand over the video and `whatsapp-message.txt` only.

### 7. On approval: post
The owner usually posts from OddLambda Studio on their PC (approve → schedule → it posts automatically). From this session, only if they ask: `python -m engine approve packages/<pkg> --by "<owner>"`, set times with `schedule`, commit and push, then `gh workflow run publish.yml -f package=packages/<pkg>` (or rely on `publish-due.yml`). Otherwise hand over the files plus `captions.md` and suggest timing from `docs/GROWTH.md`.

### 8. Learn
`python -m engine ledger add packages/<pkg> --scores '{…}' --feedback "<owner's words + results>"` (results also arrive via `insights`). Turn feedback and costly QA catches into one-line rules in `brands/oddlambda/LEARNINGS.md`; promote good `custom` scenes into `runtime/scenes.js` and document them.

## Never
- Post without approval in this conversation, or change captions after approval without re-approval.
- Claim or imply OddLambda built a showcase site; invent metrics, testimonials, results, prices, discounts, scarcity, news or quotes; post an audit; use a testimonial without consent.
- Reuse a previous hook, an identical scene sequence, or the same music preset and seed.
- Ship with clipped text, unreadable scenes, unchecked frames or unsourced news.
