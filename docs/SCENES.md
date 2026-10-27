# Storyboard reference

A storyboard is JSON. The engine merges **brand defaults → project `style` → storyboard**, so most files only list scenes.

```jsonc
{
  "size": [1080, 1920],            // reel/story 9:16 · carousel/feed 1080x1350 (4:5) · square 1080x1080
  "bpm": 120,                      // scene lengths are in beats so every cut lands on the music
  "music": { "preset": "drive", "seed": 7, "key": "A", "mode": "minor" },
  "palette": { "ink": "#0D0D0D", "paper": "#F3F2EE", "accent": "#E3202C", "accent2": "#7E0A12" },
  "type": { "display": "archivo-cond", "text": "Archivo" },
  "hud": { "label": "OddLambda / Work", "counter": true, "progress": true },   // or false
  "safe": { "t": 26, "b": 38, "x": 8 },  // optional override, in rem (1rem = 10px @1080w)
  "meta": { "hook": "…", "angle": "…", "newTechniques": ["what is new this time"] },
  "scenes": [ { "type": "hook", "beats": 6, "bg": "ink", "in": "none", … } ]
}
```

## Fields every scene accepts
| Field | Meaning |
|---|---|
| `type` | one of the scene types below |
| `beats` (or `dur` seconds) | length; at 120 bpm 2 beats = 1 s |
| `bg` | `ink` · `paper` · `accent` · `accent2` · or a hex colour (+ `"tone": "light"` if the hex is light) |
| `fx` | background layer(s), space separated: `grid` `dots` `lanes` `glow` `stripes` `rings` |
| `in` | transition into this scene (see below) · `inOpts` e.g. `{ "at": "20% 30%" }` for `circle` |
| `kicker`, `chip`, `chipKind` | small mono label / pill above the headline (`chipKind`: `a` accent, `noi` no dot, `o` outline) |
| `lines` | headline lines. Markup: `*accent*` `~outline~` `_muted_` `^serif italic^` |
| `size`, `lineSizes`, `maxh` | starting size in rem (auto-shrinks to fit) · per-line multipliers · max height |
| `body`, `small` | paragraph / small mono note |
| `textFx` | `rise` (default) · `beat` (one line per beat) · `chars` · `blur` · `stamp` · `scramble` |
| `caption` | subtitle text for the .srt (defaults to the headline) |
| `drop: true` | music drop lands here · `impact: true` final boom + held chord · `energy: "low"` breakdown |
| `noDrift` | disable the subtle push-in |

Text **always auto-fits**: lines shrink until they fit the width, so long words never clip.

## Transitions (`in`)
`none` `cut` (flash) `fade` `circle` `wipeUp` `wipeDown` `wipeLeft` `wipeRight` `split` `iris` `diag` `push` `pushUp` `zoom` `whip` (motion blur) `blinds` (6 accent bars) `slab` (1 accent panel).
Rule: never use the same transition twice in a row. Use hard `cut`s inside fast sections and big ones (`circle`, `zoom`, `blinds`) on section changes.

## Scene types
| Type | Use for | Key fields |
|---|---|---|
| `hook` | opening line, 2–3 s | `kicker`, `lines`, `body?`, `valign` |
| `logoReveal` | brand sting | `light?`, `markSize` |
| `collab` | "OddLambda × Client" | `left?` `{img|text, card?}`, `right`, `lines`, `small` |
| `statement` | the brief / a belief; lines land on beats | `chip`, `lines`, `body` |
| `browser` | desktop screenshot in a browser frame | `image`, `url`, `bgWord`, `titlePos` top/bottom, `motion` dolly/tilt, `scroll` 0–1 (needs a full-page image) |
| `phone` | mobile page scrolling inside a phone | `image` (use `mf-*.jpg` full page), `scroll` 0–1, `tilt`, `align` |
| `phoneCard` | interaction demo: typing, slider, button | `image`, `card {label, typed, label2, slider, button}` |
| `rows` | 3–5 stacked labels over screenshots, sliding in | `items [{label, image|color}]`, `chip`, `step` |
| `fill` | outline words that fill in sequence | `words []`, `chip`, `caption`, `accentLast` |
| `lineDraw` | a path drawing with a counter (route, growth, pulse) | `path`, `tabs`, `switchTo`, `counter {to, unit, decimals, label}`, `startLabel`, `endLabel` |
| `grid` | gallery tiles flying in | `images []`, `cols`, `chips`, `pop` |
| `devices` | desktop + tablet + phone, width counter | `desktop`, `tablet`, `phone`, `range` |
| `chips` | stack / features as dropping pills | `items []`, `body` |
| `stats` | 2–4 metric cards with rings and count-ups | `items [{value, label, ring 0–1, good, prefix, suffix, decimals}]`, `chip`, `lines` |
| `bigNumber` | one huge count-up | `value`, `prefix`, `suffix`, `chip`, `lines` |
| `checklist` | icon + bullets | `icon` lock/bolt/shield/search/spark, `items` |
| `search` | search box typing + result card | `query`, `result {url, title, desc, links}`, `chips` |
| `callouts` | zoom around a screenshot to labelled pins | `image`, `pins [{x, y, label, zoom}]` (x, y as 0–1) |
| `compare` | before/after wipe | `before`, `after`, `labels` |
| `split` | text + one image/device | `image`, `device` phone/browser/plain |
| `ticker` | rotated marquee rows | `rows [[words]]`, `rotate`, `lines?` |
| `quote` | a real testimonial (never invent) | `lines`, `author`, `role` |
| `montage` | rapid cuts on the beat | `images []`, `beatsEach`, `counter`, `chip` |
| `cta` | the ask | `lines`, `body`, `button`, `fx` |
| `outro` | logo lockup + CTA | `chip`, `url`, `light?` |
| `cover` | thumbnails, carousel slide 1 | `kicker`, `lines`, `chip`, `image`, `device`, `tilt`, `align` |
| `newsCard` | tech news headline + "what it means for you" | `chip`, `source`, `date`, `lines`, `body`, `takeLabel`, `image?` |
| `versus` | A vs B comparison with verdict | `left {title, points}`, `right {title, points}`, `lines`, `chip`, `verdict` |
| `codeCard` | code window that types itself (tips, how-tos) | `code`, `file`/`lang`, `lines`, `chip`, `caption2` |
| `post` | a **real** social post or article, grabbed from its link with `grab` (X, Threads, Instagram, LinkedIn, YouTube, news sites) | `image` (from `assets/media.json`), `source` (credit, required), `date`, `highlight [top, bottom]` 0–1 to mark the key line, `tilt`, `zoom`, `chip`, `lines` |
| `rating` | "Rate this website /10" (our opinion, label it so) | `image`, `url`, `device` browser/phone, `score`, `outOf` (10), `criteria [{label, value}]` (≤ 4), `chip`, `lines` |
| `pov` | "POV:" opener | `tag` ("POV:"), `lines`, `image?`, `device` phone/browser, `tilt` |
| `ask` | ending that asks for one action (what Instagram rewards) | `action` save/send/comment/follow, `lines`, `body` |
| `custom` | anything new | `html`, `css`, `js` = body of `function(el, tl, t, d, c, R)` |

`custom` is how the library grows: when a custom idea works, promote it to a named scene in `runtime/scenes.js` and record it in `brands/<brand>/LEARNINGS.md`.

## Voice-over, captions, hook tests
- `vo` on any scene: the spoken line. Write it to be heard: short sentences, ~2.5 words per second, numbers as words ("sixty-three"). The scene stretches (in whole beats) to fit. `vo_hi` for the Hindi version. `voFile` = the owner's own recording (Studio records it).
- `"voice": {"provider": "google|azure|elevenlabs|kokoro|none", "voice": "...", "rate": 1.0}` at the top overrides Settings.
- `"subs": true` (default when voiced) shows big word-by-word captions synced to the voice (or spread over each scene's `caption` when there's no voice). `"subs": {"pos": "bottom|middle|top", "words": 3}`. Keep the bottom ~30% of key scenes free of important text when captions are on.
- `"hooks": [scene, scene]`: alternative opening scenes. Each renders as its own version and is posted as an Instagram Trial Reel; Results shows the winner. Use on `reel-short.json`.
- Every reel also gets a `*-nomusic.mp4` (voice/clip sound only) for adding a trending sound inside Instagram.

## Real posts and articles
`python -m engine grab <project> <link>` (or Studio → project → Overview → *Add a real post or article*) captures the post through the platform's official embed view, trims it, and records it in `assets/media.json` with link, author, platform and date. News projects also get it added to `sources`. Use only grabbed posts: the check fails a `post` scene whose image wasn't grabbed or that has no `source` credit. Article grabs also save the article's share image (`image` in media.json) for `newsCard`.

## Other deliverables
- **reel-*.json**: extra cuts of the reel (e.g. `reel-short.json`, a 15–30 s version). They are rendered and packaged next to the main reel.
- **covers.json**: `{ "base": {…}, "items": [ { "name": "cover-9x16", "size": [1080,1920], "alt": "…", "scene": {…} } ] }`
- **carousel.json**: `{ "base": { "size": [1080,1350] }, "slides": [ scene, … ] }` (each slide = the scene's final frame; add `alt`)
- **stories.json**: `{ "base": {…}, "items": [ { "name": "story-1", "music": {…}, "scenes": [ … ] }, { "name": "story-3", "still": true, "scenes": [ … ] } ] }`
- **content.json**: captions (see the Crew Commune example)

## Music presets
`drive` (sporty four-on-the-floor) · `house` (premium groove) · `cinematic` (launch / reveal) · `minimal` (tech, SaaS) · `lofi` (warm, behind-the-scenes) · `future` (half-time 808s, bold). Change `seed` every post; change `key` and preset often.


## `clip`: a video (screen recording, testimonial, talking head)
`{ "type": "clip", "video": "captures/scroll-desktop.mp4", "device": "browser", "url": "era.estate", "srcStart": 2, "beats": 8, "chip": "…", "lines": ["…"] }`
- `device`: `browser` (desktop recording in a browser frame, `vpAspect` 1.6) · `phone` (mobile recording in a phone) · `full` (fills the frame) · omitted = rounded panel.
- `srcStart`: second of the source video to start from. The clip plays in real time for the scene's length; keep scenes ≤ the recording.
- Scroll recordings: `python -m engine record <slug> [--click ENTER --wait 6000]` writes `captures/scroll-desktop.mp4` and `captures/scroll-mobile.mp4`
  (14 s of real scrolling, loading trimmed; `scroll-*-mid.jpg` = a frame to look at). The autopilot records every showcase site automatically.
- Use clips for the motion moments of 3D / animated sites (2–3 per reel); stills (`browser`, `phone`, `scroll`, `callouts`) for the rest.
