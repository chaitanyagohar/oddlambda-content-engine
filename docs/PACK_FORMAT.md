# Content pack format (`oddlambda-pack/1`)

A zip with `pack.json`, `research.md`, `learning.md` and `media/…`. Import it in **Studio → Content packs**.

```jsonc
{ "format": "oddlambda-pack/1", "id": "2027-01-10-pack", "title": "10 to 24 January", "from": "2027-01-10", "to": "2027-01-24",
  "part": 1, "parts": 1,                    // big packs: same id and the full posts list in every part; each part holds whole posts
  "posts": [ {
    "id": "anglerfish-hinglish",            // lowercase-with-hyphens, unique in the pack
    "date": "2027-01-10", "time": "21:00",  // India time, 24 h
    "kind": "reel",                         // reel | carousel | image | story
    "platforms": ["instagram", "facebook"], // plus "linkedin"
    "title": "…", "language": "Hinglish", "pillar": "3D story | News | Tip | Our work | Offer",
    "video": "media/x.mp4", "cover": "media/x.jpg",          // reel (H.264 + AAC, 9:16)
    "images": ["media/1.png"], "alt": ["…"],                 // carousel 2-10, image exactly 1 (4:5 works best; PNG becomes JPEG)
    "stories": ["media/s.mp4"],                              // story, or extra stories with any post
    "caption": "…",                         // Instagram, at most 2,200 characters and 5 hashtags
    "captions": { "facebook": "…", "linkedin": "…" },        // optional, otherwise the Instagram text
    "first_comment": "…", "concept": false, // concept: true for work without a real client
    "why": "…", "goal": "…", "experiment": "…",
    "sources": [{ "title": "…", "url": "https://…", "date": "2027-01-08" }], "checks": ["…"], "warnings": ["…"], "ai_label": true } ] }
```

Importing the same pack again replaces media but keeps the owner's own captions, times, platforms, cover and notes. Posts already on the page are left alone.

**Results file** (`Download results`): `results.json` (`oddlambda-results/1`) and `results.md`: every post's numbers, posts made by hand, followers by day,
what the owner changed, the owner's notes, and the lessons so far. Attach it when asking for the next pack.
