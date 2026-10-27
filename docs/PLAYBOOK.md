# Creative playbook

The engine guarantees craft (fit, timing, specs). This playbook is about the ideas. Read it before every storyboard.

## 1. Find the angle before the scenes
Answer in one sentence each: **Who is the client and who are *their* customers? What is the one thing this site does that others don't? What would make a business owner stop scrolling?** The angle is the answer to the last question, e.g. "a sports site as bold as its race days", "a law firm site that feels like a top-tier firm", "a furnace maker that looks like a global brand".

## 2. Hook formulas (rotate; never reuse the exact line)
| Formula | Example |
|---|---|
| Bold claim | "We built a website that moves." |
| Before → after tease | "Their old site vs. what we shipped." |
| Question to the viewer | "Would your customers trust your website?" |
| Number first | "7 pages. 1 voice. 0 templates." |
| Client voice (real quote only) | "“Bookings doubled.” (only if true and approved)" |
| Challenge | "Make a furnace company look like Apple. Go." |
| POV | "POV: your website finally matches your business." |
| Process reveal | "From Figma to live in 14 days." (only if true) |

The hook scene: 2–3.5 s, ≤ 7 words, motion in the first 0.3 s, readable with sound off.

## 3. Story arcs (pick one; vary between posts)
- **Case study**: hook → client × OddLambda → the brief → 4–8 feature proofs → numbers → CTA → outro.
- **Before / after**: hook → old problem → `compare` → 3 fixes → result → CTA.
- **Process**: hook → brief → sketch/wireframe → design → build → launch → CTA.
- **Feature drop**: hook → one hero feature explained in 3 scenes (`callouts`, `phoneCard`, `bigNumber`) → CTA.
- **Listicle**: "5 things we built into X" → numbered `rows`/`split` scenes → CTA.
- **Industry flex**: "Websites for [industry] that don't look like websites for [industry]" → montage of work → CTA.

## 4. Pacing and rhythm
- 120–124 bpm suits 2–4 s scenes; 100 bpm (cinematic) suits slower reveals; 140 (future) suits half-time hits.
- Drop on the first big visual reveal (usually scene 3–5). One breakdown (`energy: "low"`) around 60% is enough.
- Reels: 30–70 s; total 15–22 scenes. Stories: 5–15 s each. Carousel: 7–10 slides, slide 1 = cover, last = CTA.
- Text: at most about 5.5 words per second of scene; one idea per scene; the engine flags crowded scenes.

## 5. Visual rules
- Use the **client's palette and display face** so the work looks like theirs; OddLambda shows in the corner label, the collab card and the outro.
- Alternate backgrounds (ink → paper → accent) so cuts read clearly; avoid 3 of the same in a row.
- Every scene needs one hero element. Devices > raw screenshots; full-page mobile captures make the best phone scrolls.
- Mix text effects: mostly `rise`, plus `beat`, `stamp`, `chars`, `blur` or `scramble` in a few places (tech → `scramble`, editorial → `blur` with `^serif^` accents).
- Never repeat the same transition twice in a row; save `blinds`/`slab`/`circle` for section changes.

## 6. Truth rules (non-negotiable)
- Every number and claim comes from `project.json → facts` or the live site. If unsure, leave it out.
- Never invent testimonials, results, client names or logos. Real quotes need the client's OK.
- Tag the client; credit stock media sources in captions if they appear prominently.

## 7. Captions
- Line 1 repeats or sharpens the hook (it's what shows before "more").
- 3–6 arrows/bullets of concrete things built, then a one-line stack mention, then a CTA ("DM us WEBSITE").
- Instagram: 8–15 hashtags mixing brand, craft, industry and city. Facebook: plainer, 3–5 hashtags.
- Alt text on every carousel slide. Story texts suggest stickers (link, poll, question).

## 8. Getting better every time
Before planning, run `python -m engine brief <project>`: it shows the last posts, their scores and feedback, and LEARNINGS.md.
Each new piece must:
1. use a different hook formula and music preset/seed than the last post,
2. declare at least one **new technique** in `meta.newTechniques` (a new scene type, a `custom` scene, a new arc, a new transition combo, a new type pairing),
3. fix every lesson in LEARNINGS.md,
4. score itself honestly against the rubric (`engine/ledger.py → RUBRIC`), and after posting, record the score and the owner's feedback in the ledger.

## 9. The three content types (`project.json → kind`)

### client: sites OddLambda built
Case-study framing ("we built", "case study", collab × card), real facts only, and tag the client with their permission. Use Instagram collaborator posts so the reel appears on both profiles.

### showcase: great sites by someone else, as inspiration
Purpose: show what a world-class website looks like and say "you can have one like this". **Never say or imply OddLambda built it.** The engine blocks "we built / our work / case study / our client" and the collab card, and labels the corner "OddLambda / Inspiration".
- Formats that work: "Website inspiration #12", "3 things this coffee brand's site gets right", "Steal this idea for your website", "Would this work for your business?".
- Talk about the *ideas*: motion, type, storytelling, how products are shown, what a business can borrow.
- CTA: "Want a website like this? DM us WEBSITE" (optionally "We build sites at this level").
- Don't put a person's face or a brand's logo on the cover. Lead with design. Credit the studio if known (optional, recommended).

### insight: web, software, AI, automation and tech news, plus education
Purpose: be the account business owners follow to understand tech. Two flavours:
- **News** (`news: true`): something from the last 14 days. Research with web search and record every source in `project.json → sources` with url and date. Formats: `newsCard` ("Tech brief"), then 2–4 scenes on what changed, then "What it means for your business".
- **Evergreen education** (`news: false`): explainers, myths, comparisons (`versus`), 30-second tips (`codeCard`), tool picks (`chips`), checklists, before/after.
Rules: one practical takeaway per post, numbers exactly as sources state them, no hype, and cite sources in the caption ("Source: …").

## 10. Cuts for reach
Make a 15–30 s cut of every long reel (`reel-short.json`): hook, the 3 best scenes, then CTA. Post the short cut first as a Trial Reel (shown to non-followers first), and keep the long version for the profile or a week later.

## 11. Formats that travel (reach)
- **Breaking** (one story, < 20 s): the real post (`post` scene, credited) → what it means for a business owner → follow. Speed beats polish: post within hours.
- **POV** (`pov`): "POV: your website finally looks like your price tag." Relatable, then the proof.
- **This vs That** (`versus`): two tools, two approaches, one verdict.
- **Rate this website /10** (`rating`): inspiration sites with criteria bars. Always "our take"; be fair and specific.
- **Reaction**: a real grabbed post, then our honest take in 2–3 scenes.
- **Save / send endings** (`ask`): end carousels with "Save this for your next website brief" or "Send this to a friend who needs a website". Saves and shares weigh more than likes.
- **Talking head**: the owner on camera with captions and real posts as cut-aways builds trust fastest. Mix one in every week.
- **Hook tests**: give `reel-short.json` 2–3 openings (`hooks`) with different formulas; the winner goes into LEARNINGS.

## 12. Voice-over scripts
Write `vo` lines like a person talking to one business owner: "Here's what changed this week." not "This reel presents…". Hook line in the first 2 seconds. One idea per scene, max ~2.5 words per second. Numbers in words. Never read the on-screen text word for word; the voice adds, the screen shows. End with the ask ("Follow for the weekly tech brief").
