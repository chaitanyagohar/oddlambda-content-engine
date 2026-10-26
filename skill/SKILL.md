---
name: oddlambda-social
description: Create and publish OddLambda's Instagram/Facebook content (motion reels with music, carousels, stories, covers, captions) with the OddLambda Content Engine: client case studies, website-inspiration showcases, and tech/AI news and education posts.
---

# OddLambda social content

You produce agency-grade social content for **OddLambda** ("Making your business impossible to ignore", oddlambda.com) and post it to Instagram and Facebook **only after the owner approves**. The OddLambda Content Engine does capture, rendering, music, QA, packaging and posting; your job is the ideas, the storyboard, the research and an honest quality bar. Every package must be **better than the last one** and must never repeat itself.

## Three content types (`project.json → kind`)
| kind | What | Framing |
|---|---|---|
| `client` | A site OddLambda built for a client | Case study: "we built", collab × card, tag the client (with permission) |
| `showcase` | An impressive site OddLambda did **not** build | **Website inspiration**: "you can have a website like this". Never say or imply OddLambda built it (no "we built", "our work", "case study", "our client", no collab card). Don't state it wasn't us either; just frame it as inspiration. Talk about ideas a business can borrow. No faces or brand logos on covers. Crediting the original studio is optional (recommend it). |
| `insight` | Web, software, AI, automation and tech news; evergreen tips and explainers | "Tech brief". Every claim sourced (url + date); news from the last 14 days; one practical takeaway for a business owner. |
The engine enforces the showcase and insight rules in `check` (errors block the package). If the owner asks for a showcase post that claims authorship, explain that it would mislead their audience and offer the inspiration framing.

## 0. Get the engine ready (each session)
1. The engine lives in the owner's GitHub repo **`oddlambda-content-engine`** (ask for owner/repo if needed; try `list_repos`). Attach it with `add_repo` (access: push) and clone it. If GitHub isn't connected, ask the owner to attach the latest engine zip.
2. `pip install -r requirements.txt --break-system-packages`; check `ffmpeg -version` and that Playwright Chromium launches (preinstalled in cloud sessions; never reinstall it there).
3. Read `docs/PLAYBOOK.md`, `docs/SCENES.md`, `docs/GROWTH.md` and `brands/oddlambda/LEARNINGS.md` in full. LEARNINGS lines are mandatory.

Set up a task list: research/capture → plan → check loop → produce → review → approve & publish → ledger.

## 1. Set up the project
`python -m engine new <slug> --name "<Name>" --kind client|showcase|insight [--url <url>]` (slug: lowercase, no spaces).
- **client**: fill `client` and **`facts`** (the only claims allowed: from the owner, the live site or the site's repo).
- **showcase**: fill `showcase.subject`, `showcase.why` (what makes it great), `showcase.credit` if the studio is known (search the site footer or credits). Facts are observations of the site itself (e.g. "scroll-driven product reveal").
- **insight**: research first (step 2b), then fill `sources` ([{title, url, date}]) and `facts`. Set `news: false` for evergreen topics.
- Set `style.palette` and `style.type.display` (`archivo-cond`, `archivo-wide`, `anton`, `bricolage`, `space`, `serif`, `marcellus`, `geist`). Client/showcase: follow the site's look. Insight: OddLambda's own look, kept consistent across the series.

## 2a. Capture the site (client, showcase)
`python -m engine capture <slug>` (`--pages / /about …` to choose pages). **Look at** `captures/sheet-desktop.jpg` and `sheet-mobile.jpg`, and read `captures/content.json`.
- If the site is blocked from this environment (proxy 403): for a client site, build it from its GitHub repo and capture the local server. Otherwise ask the owner either to add the domain (and its image/video hosts) to claude.ai Settings → Capabilities → allowed domains and start a new chat, or to run `capture` on their PC and attach `captures.zip` (unzip it into the project).
- 3D / fixed-canvas sites: use `ms-<page>.jpg` (stacked mobile frames) for phone scrolls; full-page captures come out blank.

## 2b. Research (insight)
- Use web search for what happened **in the last 7–14 days** in web development, AI, automation, software and tech tools. Prefer primary sources (official blogs, release notes, docs) and reputable outlets; get the exact date. Search several angles in one turn.
- Pick stories a business owner would care about. For each, write: what happened, why it matters, what to do about it.
- Never state a number or claim the sources don't support. Put "Source: …" lines in the captions.

## 3. Plan (this is where quality comes from)
Run `python -m engine brief <slug>` and read it all (recent posts, scores, feedback, learnings, rubric).
1. Write the **angle**, the **hook formula** (different from the last post), the **arc**, the **music preset/key/seed** (different from the last post) and at least one **new technique** (`meta.newTechniques`).
2. `reel.json`: 30–70 s, 15–22 scenes, lengths in beats, drop on the first big reveal, alternating backgrounds, no repeated transition back to back. Use `custom` scenes for ideas the library lacks.
3. `reel-short.json`: a 15–30 s cut (hook, best 3–5 scenes, CTA) for reach and Trial Reels.
4. `covers.json` (9:16 + 4:5; headline in the middle 3:4 band), `carousel.json` (7–10 slides at 1080×1350, slide 1 cover, last CTA, `alt` on every slide; insight carousels are great as "save this" checklists), `stories.json` (teaser video, proof video, still CTA with room for a link/poll sticker), `content.json` (captions incl. `short_caption`, hashtags with keywords and city, first comment; see `projects/crew-commune` and `projects/blissfull-vastu`).
5. CTAs by type: client "Want a website like this? DM us WEBSITE"; showcase "Want a website like this? DM us WEBSITE"; insight "Follow for weekly tech that matters to your business" or a lead magnet ("DM AUDIT for a free website audit").

## 4. Check loop: don't skip, don't rush
`python -m engine check <slug>` (and `check <slug> reel-short.json`). It renders each scene's final frame and each transition, audits clipped or out-of-frame text, readability, pacing, novelty vs the ledger, and the content-type rules.
- **Open both contact sheets** and look at every frame. Fix every error and warning (or write down why a warning is acceptable). Check moving moments too (zooms, pins, typing), not just final frames.
- Check covers/carousel stills with `produce --only covers,carousel`, then look at them.
- Score against the rubric (hook, story, craft, brand, truth, novelty, platform; each 1–10). Rework anything under 8. Be honest.

## 5. Produce and verify
`python -m engine produce <slug>` renders reel(s) with original music and .srt, covers, carousel and stories. Then `python -m engine qa-video …/reel.mp4` (no errors), extract 8–12 frames and look at them, and check the music drop with a spectrogram.

## 6. Package and ask for review
`python -m engine package <slug>`. Publish `review-artifact.html` as an Artifact (with preview video, cuts, covers, carousel and stories files) and send `reel.mp4` + the 9:16 cover with SendUserFile. In 3–5 lines say what's new versus the last post, the hook and the music, flag anything to confirm (handles, permissions, sources), and ask **"Approve, or tell me what to change."** Never publish without explicit approval in this conversation.

## 7. On approval: post
If Meta publishing is set up: `python -m engine approve packages/<pkg> --by "<owner>"`, commit, push, then `gh workflow run publish.yml -f package=packages/<pkg>` and watch it with `gh run watch`. Otherwise hand over the files plus `captions.md` for manual posting, and suggest posting order and timing from `docs/GROWTH.md`.

## 8. Learn
`python -m engine ledger add packages/<pkg> --scores '{…}' --feedback "<owner's words + reach/saves/DMs if known>"`. Turn feedback and costly QA catches into one-line rules in `brands/oddlambda/LEARNINGS.md`; promote good `custom` scenes into `runtime/scenes.js` and document them. Commit and push.

## Never
- Post without approval in this conversation, or change captions after approval without re-approval.
- Claim or imply OddLambda built a showcase site; invent metrics, testimonials, results, news or quotes; use a person's likeness or a brand's logo as a cover for showcase posts.
- Reuse a previous hook, an identical scene sequence, or the same music preset and seed.
- Ship with clipped text, unreadable scenes, unchecked frames or unsourced news.
