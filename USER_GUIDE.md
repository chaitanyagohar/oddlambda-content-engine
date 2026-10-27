# OddLambda Studio 2.3 — User Guide

How to make, approve and post OddLambda's Instagram + Facebook content with **OddLambda Studio**. Setup is in **SETUP.md**; do that first.

**Open the Studio:** double-click `Start Studio.bat` (keep the black window open) → your browser shows http://127.0.0.1:8765.

---

## 1. What you can make

Every piece of content is a **project**. There are six kinds:

| Kind | Use it for | How it's framed | Who plans it |
|---|---|---|---|
| **Client project** | Sites you built | Case study: “We built…”, collab with the client | Claude (chat or API) |
| **Website inspiration** | Impressive sites by others | “You can have a website like this.” Never claims or implies you built it — the check blocks it | Claude |
| **Tech insight / news** | Web, AI, software news and tips | “Tech brief”; every fact has a dated source; news ≤ 14 days old | Claude (API mode searches the news) |
| **Offer / festival** | Diwali, Black Friday, New Year… offers | Price countdown, slots, WhatsApp CTA, countdown stories, landing page | Template (instant), Claude can polish |
| **Prospect audit** | Winning a new client | Private video of *their* site's problems + your fix, sent on WhatsApp. **Never posted** | Template (instant) |
| **Testimonial** | A real client on video | Their words, subtitles, their website | Template, **needs their permission** |
| **Breaking news** | One story while it's trending | The real post (credited) → what it means for you → follow. 15–20 s | Template from a link (1 minute) |
| **Talking head** | You on camera | Your video, big captions from your speech, real posts as cut-aways | Template from your video |

Each finished project gives you a **package**:

| Output | Size |
|---|---|
| Reel (motion graphics, original music, subtitles) | 1080×1920, 20–70 s |
| Short cut (for Trial Reels / reach) | 1080×1920, 15–30 s |
| Covers | 9:16 and 4:5 |
| Carousel (with alt text) | 1080×1350, 5–10 slides |
| Stories | 1080×1920 videos + stills |
| Captions | Instagram, Facebook, hashtags, first comment, `.srt` |
| Without music | Same reel with only the voice, to add a trending sound in Instagram |
| Optional | Hindi version, 4:5 ad version, offer landing page, hook-test versions, LinkedIn video + document |

---

## 2. The Studio at a glance

| Screen | What it's for |
|---|---|
| **Home** | *Needs you* (packages to approve, scheduled posts, posting problems), *Coming up* (festivals with a **Create offer** button), all projects |
| **This week** | The autopilot's week: every planned post with its video or slides and caption; approve, edit, redo, move to next week, drop; ↓ Sync / ↑ Send to cloud; last week's report card |
| **Weekly mix** | How many reels, carousels, single images and stories next week; topic split; posting days, your own slots, times; LinkedIn, voice, hook tests |
| **New content** | Pick a kind, fill a short form |
| **Project** → tabs | **Overview** (captures, assets, facts) · **Plan** (Claude / template) · **Edit & preview** (scene editor with live preview) · **Render** · **Package & post** |
| **Package** | Approve, edit captions, set post times, post, put online, landing page, results |
| **Trending** | Today's rising AI / web / business-tech stories, ranked for OddLambda, with one-click breaking reels |
| **Festival calendar** | Every festival and sale day for the next year, with *prepare now* flags |
| **Results** | Reach, views, likes, comments, shares, saves for everything posted; a **Removed** badge if Instagram took a post down |
| **Settings** | Meta, hosting (Cloudflare R2 / Vercel), weekly autopilot, Claude API, voice, LinkedIn, WhatsApp number |

**Jobs panel (bottom right):** anything slow — capturing, rendering, Claude planning, posting — runs as a job with a live log. You can keep working; jobs for the same project wait their turn. **Stop** cancels one.

---

## 3. The everyday flow

```
New content → (Capture, automatic) → Plan → Edit & preview → Render → Package → Approve → Post / schedule → Results
```

1. **New content** → choose the kind → fill the form → **Create**. For websites the Studio captures the site straight away (desktop, tablet and phone screenshots, page text, colours, fonts; 1–3 min).
2. **Plan** — choose one:
   - **Build from template** (offers, audits, testimonials, before/after, launch kit): instant.
   - **A · Claude in chat**: free with your Claude plan (section 5).
   - **B · Claude API**: one click, Claude writes and self-checks everything (section 5).
3. **Edit & preview** — the right side plays the reel live. Click a scene to jump to it and edit its text, length, background, transition, images. Changes save automatically. Press **Run check** for the quality report.
4. **Render** — tick what you need → **Render**. A 25-second reel takes about 3–8 minutes.
5. **Package & post → Create package**.
6. In the **package**: read every caption, set the times, type your name → **Approve**.
7. **Post**: posts with a time go out automatically at that time (while the Studio is open). Posts without a time go out when you press **Post unscheduled now**.
8. **Results** fill in on their own (every 6 h) and Claude uses them when planning the next posts.

---

## 4. Recipes (with examples)

### 4.1 Client project — a site you built
**New content → Client project**
- Name: `Minhas Metals` · URL: `https://minhas-metals.vercel.app`
- Client's Instagram: `@minhasmetals` · City: `Dera Bassi`
- What the business does: `Industrial furnace manufacturer since 1998`
- Facts (only true things): `Built in Next.js` / `Live in 3 weeks` / `Enquiry form goes straight to WhatsApp`

After capture → **Plan** → mode A or B. Brief example for B: *“Lead with the furnace product pages; industrial, confident tone; end with the enquiry flow.”*
When posting the reel, invite the client as a **collaborator** in Instagram so it shows on their profile too.

**Launch Kit:** tick *Also make a Launch Kit* to get `reel-launch-kit.json`: a reel in the **client's** colours and logo, credited “Website by OddLambda”, for the client to post on their own page (it's in the package's *extra versions*, not posted by you).

**Before/after (redesigns):** project → **Overview → Capture old site (before/after)** → paste the old site's URL (or a Wayback Machine link) → **Plan → Build from template** gives a before/after reel with a slider reveal.

### 4.2 Website inspiration — a site you didn't build
**New content → Website inspiration**
- Name: `Delta Cafés` · URL: `https://deltacafes.com/en`
- Why it's impressive: `Product pages feel like a magazine; scroll-driven coffee story`
- Design credit: leave empty if unknown.

Framing is automatic: “Website inspiration · Want a website like this?”. Words like *we built*, *case study*, *our work*, *our client* fail the check for this kind. Credit isn't required; it's never said that you made it.
Name a series for reach: *Website inspiration #7*.

### 4.3 Tech insight / news
**New content → Tech insight / news**
- Topic: `This week in web & AI` · tick *News post*.
- **Plan → B · Claude API**: Claude searches the last 7 days, picks what matters to business owners, writes the reel + carousel, and records every source (title, link, date) in `project.json`. The check fails if a source is missing or older than 14 days.
- Evergreen tip instead: untick *News post*, topic e.g. `Why your website loads slowly: 5 fixes`.
- In mode A, ask in the chat: *“Make this week's Tech brief from the last 7 days' news, with sources.”*

**Real posts and images (news posts):** found the announcement on X, LinkedIn or a news site? Open the project → **Overview → Add a real post or article** → paste the link → **Grab**. The Studio captures the real post as an image (with author and date), adds it to the sources, and Claude shows it with the `post` scene (a floating card with the credit underneath and the key line highlighted). Works for X/Twitter, Threads, Instagram, LinkedIn public posts, YouTube (thumbnail) and news articles (headline + share image). Grab before you make the Claude bundle, so Claude can use them. Only real posts can be shown; the check blocks mock-ups and missing credits.

### 4.3b Breaking news (be first)
**Trending → Breaking reel** on a story (or **New content → Breaking news**):
- **Link**: the real post or article (X, Threads, LinkedIn, Instagram, news site).
- **Headline** (optional), **What it means for a business owner** (one sentence, required).
- Tick **voice-over** if you want it spoken.

The Studio grabs the post, credits it, and builds a 15–20 s reel (headline → the real post → what it means → follow), covers, a story and captions with the source. **Render → Package → Approve → Post now.** Aim to post within a few hours of the story breaking. Check the facts before posting: the takeaway is yours.

### 4.3c Talking head (you on camera)
Film 20–90 s on your phone, vertical, good light, phone at eye level, one idea. **New content → Talking head**: title, upload the video, a hook line for the first seconds (e.g. "Your website is / *losing you customers.*"), and the ending. The Studio writes captions from your speech (word by word), adds the real posts you grabbed in the project as cut-aways (your voice keeps playing), music underneath, and the OddLambda ending. Tip: grab 1–2 posts first (Overview → Add a real post), then **Plan → Build from template** again to place them.

### 4.4 Offer / festival campaign
**Home → Coming up → Create offer** next to a festival (or **New content → Offer / festival**).

| Field | Example | Notes |
|---|---|---|
| Festival | Diwali — 8 Nov 2026 | Sets colours, fonts, music and effects (diyas, sparkles, snow, colour powder, confetti, tricolour) |
| Offer name | Diwali Website Offer | |
| Price / Usual price | 24,999 / 34,999 | Usual price shows struck through **only** if you tick *“is what I really charge”* |
| Price note | + GST | |
| DM keyword | DIWALI | Used in captions: “DM DIWALI” |
| Ends | 8 Nov 2026 | Countdown on reel, stories, landing page; captions say “ends 8 Nov” |
| Included | 5-page website / Mobile-first / WhatsApp button | One per line |
| Terms | For new projects booked by 8 Nov. Domain & hosting extra. | Shown in captions and the landing page |
| Slots | 10 total, 4 left | Optional; tick *slot numbers are real* |

**Create** builds everything instantly: reel (price drop animation, what's included, slots or countdown, WhatsApp chat demo), short cut, covers, carousel, stories (*teaser*, *7 days left*, *3 days left*, *last day*) and captions.

Then:
1. **Edit & preview** if you want to change wording → **Render** → **Create package**.
2. Package page → **Build landing page** → **Put online**. You get a link like `https://oddlambda-social.vercel.app/landing/?src=ig-bio`.
3. Put that link in your **bio** and on the story **link sticker**. Change `src=` per place (`ig-bio`, `ig-story`, `fb-post`, `whatsapp-status`): the WhatsApp message a customer sends ends with *(via ig-story)*, so you see which post brought every enquiry.
4. Schedule the countdown stories on their days (e.g. *7 days left* on 1 Nov 10:00).
5. **Comment-to-DM:** in Meta Business Suite → Inbox → **Automations**, add a keyword reply for `DIWALI` that sends the landing page link. (Or a Meta-approved tool such as ManyChat.)

Honesty rules, enforced by the check: no invented discounts or fake scarcity; offer end date can't be in the past; terms are required.

### 4.5 Prospect audit — private
**New content → Prospect audit** → business name + their website → **Create**.
The Studio captures their site on phone and desktop, measures speed (LCP, layout shift, page weight), mobile problems (small text, tiny tap targets, sideways scroll), missing WhatsApp/call links, SEO basics, and gives a score. It builds a 30–40 s video: their site → the 3–4 biggest problems with the fix → your work → “Let's fix this, reply on WhatsApp”.

**Render → Create package**: the package page shows the video and a ready **WhatsApp message**. **Copy message**, download the video, send both from your WhatsApp. These packages can't be posted, ever.

Tip: be kind — the message offers help, it doesn't shame. Check the findings in *Overview* before sending.

### 4.6 Testimonial
**New content → Testimonial**: client name, role, the video file (vertical, 10–30 s), their exact words, a short quote for the hook, and tick *permission to post*. The Studio builds: hook with their quote → their video with subtitles (music ducks under their voice) → their website → your outro.
Subtitles: **Edit & preview → reel → clip scene → subs** (each line has `at` and `end` seconds).
Never write words the client didn't say.

### 4.7 Hindi and ad versions
- **Hindi (or Hinglish):** any text field can have a twin with `_hi`, e.g. `lines_hi`, `kicker_hi`, `chip_hi`. In **Edit & preview** open a scene → *Edit this scene as JSON* → add `"lines_hi": ["इस दिवाली,", "वेबसाइट लें"]`. Then **Render** with *Language versions* ticked (languages: `hi`). You get `reel.hi.mp4` (in the package as an extra version).
- **Ad version (4:5, no progress bar):** tick *4:5 ad version* in Render → `ad-4x5.mp4` for Meta ads.

---

## 5. Creative modes

### A · Claude in chat (uses your Claude plan, no API cost)
1. **Plan → 1 · Create bundle** — the zip downloads (`claude-bundle-<project>.zip`): project details, captures, contact sheets, the planning brief, recent posts and a `PROMPT.md`.
2. Open a **new chat** at claude.ai, attach the zip and write: *“Plan this with the oddlambda-social skill.”* Add any direction (“playful tone”, “focus on the menu page”).
3. Claude sends back `claude-files-<project>.zip`. **Plan → 3 · Import** → choose it. Your old files are kept in `build/history`.
4. **Edit & preview** → check → render.

### B · Claude API (automatic)
**Plan → B → write a brief (optional) → Plan with Claude.** Claude reads the captures and contact sheets, past posts and results, writes all files, then the Studio checks them and shows Claude the quality report and frames; Claude revises (1–3 rounds). Takes 2–6 minutes. Cost is per use on your Anthropic account; check console.anthropic.com → Usage after your first few runs to see what a package costs you.

Use **Sonnet** for everyday posts, **Opus** for flagship case studies (Settings → Claude API → Model).

---

## 5b. Voice-over, captions, hook tests

**Voice-over.** Open a reel in **Edit & preview** → open a scene → **Voice-over line**: what's said in that scene (write it like talking: short sentences, numbers as words). Each scene stretches to fit what's said. Or ask Claude in your brief: *"add a voice-over script"*. **Voice-over & captions → Generate & listen** plays the whole voice track before you render. Change the voice per reel there, or for everything in Settings. Prefer your own voice: **🎙 Record my voice** in a scene.
Hindi: write `vo_hi` lines (via *Edit this scene as JSON*) and render the language version, with a Hindi voice in Settings.

**Captions.** Voiced reels get big word-by-word captions automatically (tick/untick in *Voice-over & captions*). Without a voice-over, captions follow each scene's text.

**Without music.** Every render also makes a version without music (Render → *Without music*). Post it from the Instagram app and add a trending sound there, quietly under the voice; trending audio can widen reach. The Studio can't add trending sounds itself, because Instagram doesn't allow apps to.

**Hook test.** In **Edit & preview → reel-short → Hook test → + Add another opening**, change the copy (try a different formula: a question, a number, a POV). Render with *Hook test versions* ticked. The package posts each opening as an **Instagram Trial Reel** (shown to non-followers first; Instagram automatically shares the one that performs with your followers). After a day, the package page shows the winner; **Save as a lesson for Claude** adds it to LEARNINGS so future hooks follow what works for your audience.

**New formats** (ask Claude for them, or add the scenes yourself): **POV** (`pov`), **This vs That** (`versus`), **Rate this website /10** (`rating`, always "our take"), **reaction** to a real post (`post`), and endings that ask for a **save / send / comment / follow** (`ask`). Saves and shares count for more than likes.

## 6. Editing in the Studio

**Edit & preview** shows the files as buttons: `reel`, `reel-short`, `covers`, `carousel`, `stories`, `content` (captions), `project`.

**Scenes:** click a scene to open it. Common fields:

| Field | Meaning |
|---|---|
| `type` | Scene type (hook, browser, phone, grid, stats, checklist, offerCard, countdown, waCta, review, clip, outro… all 37 in `docs/SCENES.md`) |
| `beats` | Length. At 120 bpm, 2 beats = 1 second |
| `bg` | `ink`, `paper`, `accent`, `accent2` or a colour like `#FFD4AE` |
| `in` | Transition into this scene (circle, zoom, push, wipeUp, diag, blinds, whip, iris…) |
| `lines` | Headline, one line per row. Markup: `*accent colour*`, `~outline~`, `^serif italic^` |
| `kicker`, `chip` | Small label above / pill below |
| `image` | A file from `captures/` or `assets/` — start typing and pick from the list |
| `fx` | Background effect: grid, diyas, sparkle, snow, confetti, holi, tricolor |

Buttons on each scene: ↑ ↓ move · ⧉ duplicate · ✕ delete. **+ Add scene** at the bottom. To add a field the form doesn't show, use *Edit this scene as JSON*.
**Storyboard settings** (top): music preset (`drive`, `house`, `cinematic`, `minimal`, `lofi`, `future`) and seed (change the number for a different tune), tempo (`bpm`), colours.
**Revert** undoes everything since you opened the file.

**Captions:** `content` → Instagram caption, short caption, carousel caption, first comment, Facebook texts, story texts, hashtags. You can also edit each caption on the package page right before approving.

**Uploading images/videos:** project → **Overview → Assets → Upload** (logos, product photos, client clips). Use them as `assets/<file>`.

**Run check** (reel files) reports: text cut off or off-screen, too many words for the scene length, slow hooks, repeated hooks/scene orders/music vs earlier posts, and the kind rules (showcase wording, offer honesty, sources). Errors must be fixed; warnings are advice. *Contact sheet* shows the last frame of every scene.

---

## 7. Approving, scheduling and posting

On the package page:

1. **Read each post** (thumbnail + caption). Edit captions in place → **Save**. Editing after approval withdraws the approval, so you always approve the final text.
2. **Post at** (India time): set a date and time per post, then **Save**. Leave empty to post on demand. Optional posts (like the short cut) have *Post this one too*.
3. Type your name → **Approve**.
4. **Dry run** shows exactly what would be posted, without posting.
5. **Post unscheduled now** posts everything approved that has no time. **Post everything now** ignores the times. **Post only this now** posts one item.

What happens when posting:
- Instagram items: the package is uploaded to your Vercel project (once), then Instagram fetches the files from there. Facebook items upload directly.
- Each item is posted once; pressing again never double-posts. Results and errors appear on each item.
- Scheduled items: the Studio checks every minute while it's open. If your PC was off at the time, it posts when the Studio opens, up to 12 hours late; after that it waits for you (**Post only this now**). After 3 failed attempts it stops retrying and shows the error on Home.

**Suggest best times** (package page) fills in times for every post without one: the reel at the best slot, hook tests on the next good slots, the carousel two slots later, stories the morning of reel day, Facebook and LinkedIn alongside. Until 8+ of your posts have results it uses Indian defaults (Tue–Thu 19:30, weekends 11:00); after that it learns from your own Results which days and hours work.

**LinkedIn.** When LinkedIn is connected (Settings), packages include *li-video* (the reel) and *li-document* (the carousel as a swipeable PDF, which does very well on LinkedIn). Edit their text like any caption; untick *Post this one too* to skip.

Instagram allows 100 API posts per 24 hours; Facebook 30 reels per 24 hours.

---

## 8. Results and learning

**Results** pulls reach, views, likes, comments, shares and saves for each published post every 6 hours (or **Refresh now**). The numbers are stored in each package and in `brands/oddlambda/ledger.json`, the post history Claude reads before planning, so formats that work get repeated and weak ones get dropped.

Add your own notes about what worked to `brands/oddlambda/LEARNINGS.md` (one line per lesson). Claude follows them.

---

## 9. A sustainable week

**With the weekly autopilot (v2.3, see AUTOPILOT.md)** the system plans and makes the tech insights, website inspiration and trending posts for next week; you only:
- **Monday (≈30 min):** paste the prompt in **WEEKLY_PROMPT.md** into Claude (plans next week), then Studio → **This week** → ↓ Sync → watch each post → Approve / Edit / Redo / Next week / Drop → ↑ Send to cloud. Or on your phone: the GitHub issue "Weekly plan", tick + comment `/approve`.
- **Your slot days** (yellow cards): client work, offers, testimonials, made in New content as before.
- **Any day:** Studio → **Weekly mix** to change next week's amounts, formats, topics, days and times. Studio → This week → **Last week** shows the report card.

Without the autopilot, a good manual rhythm:

| Day | Post |
|---|---|
| Mon | Tech brief carousel (insight, news) |
| Tue | Website inspiration reel (showcase) |
| Wed | Tip reel (insight, evergreen) |
| Thu | Client case study + collab (client) |
| Fri | One-story news or AI tool pick (insight) |
| Weekend | Stories: polls, behind the scenes, reshare the best post |
| Festival season | Offer campaign 10–14 days before; countdown stories at 7, 3 and 1 days |
| Ongoing | 2–3 prospect audits a week, sent privately |

More reach ideas: `docs/GROWTH.md`. Creative rules Claude follows: `docs/PLAYBOOK.md`.

---

## 10. Rules the system enforces

- Every number and claim comes from the project's **facts**, the offer details or dated **sources**. Nothing invented: no fake reviews, results or discounts.
- Inspiration posts never claim or imply you built the site.
- Offers: real prices only, terms shown, no past end dates, scarcity only if real.
- Testimonials only with permission; audits are never posted.
- No reused hooks, scene orders or music; each post must add something new.
- Nothing is posted without your approval.

---

## 11. Command line (optional)

Everything in the Studio is also a command (`.\.venv\Scripts\python.exe -m engine <command>`):

| Command | Does |
|---|---|
| `studio [--port 8765] [--no-browser]` | Open the Studio |
| `new <slug> --name "…" --kind client\|showcase\|insight\|promo\|audit\|testimonial [--url …]` | Create a project |
| `capture <slug> [--url …] [--prefix before-]` | Capture a site |
| `promo <slug> --name "…" --price 24,999 --ends 2026-11-08 --terms "…" [--original …] [--festival diwali-2026] [--include "…"]` | Offer campaign |
| `audit <slug> --name "…" --url …` | Prospect audit |
| `template <slug> --force` | Build from template |
| `bundle <slug>` / `import <slug> <files…>` | Creative mode A |
| `ai <slug> [--brief "…"] [--rounds 2]` | Creative mode B |
| `check <slug> [file]` | Quality check |
| `produce <slug> [--only reel,cuts,covers,carousel,stories,ads,lang] [--lang hi]` | Render |
| `package <slug>` | Make the package |
| `approve <package> --by Name` · `schedule <package> <item> 2026-11-01T19:00` | Approve / set a time |
| `publish <package> --dry-run` · `--yes [--now] [--only ig-reel]` | Post |
| `publish-due` | Post everything due (what the Studio does every minute) |
| `landing <package>` · `host <package>` | Landing page / put online |
| `insights [package]` · `meta-test` · `limits` | Results / connection / quota |
| `calendar [--days 60]` | Upcoming festivals |
| `trends [--ideas]` | Refresh the trend radar (and Claude hooks) |
| `breaking <slug> --url <link> --take "…" [--headline "…"] [--voice]` | Breaking-news reel from a link |
| `grab <slug> <link>` | Capture a real post or article |
| `voice <slug> [file]` · `voices --provider google --lang en-IN` | Voice-over preview / list voices |

`<package>` is the folder, e.g. `packages\2026-11-01-diwali-offer`.

---

## 12. Where things are

| Folder / file | What's inside |
|---|---|
| `studio/` | The Studio app |
| `engine/` | The engine (Python) |
| `runtime/` | Animation engine: scenes, transitions, fonts |
| `brands/oddlambda/` | Logos, `brand.json` (voice, hashtags, rules), `calendar.json` (festivals and looks), `ledger.json` (post history), `LEARNINGS.md` |
| `projects/<slug>/` | One folder per project: `project.json`, `captures/`, `assets/`, storyboards, `content.json`, `build/` |
| `packages/` | Finished packages: media, captions, review page, `manifest.json` (approval, schedule, results) |
| `trash/` | Deleted projects (delete for real from Explorer) |
| `.env` | Your settings and tokens (private) |
| `docs/` | `SCENES.md`, `PLAYBOOK.md`, `GROWTH.md`, `META_SETUP.md` |

Problems? See the troubleshooting table at the end of **SETUP.md**.
