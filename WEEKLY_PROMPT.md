# Monday prompt: plan next week's content

Every Monday, open a new chat in Claude (with GitHub connected) and paste the prompt below.
It plans and writes **next week**; the cloud renders it, and next Monday you approve it while you paste the prompt again.
First time only: change "next week" to "this week" to fill the current week too.

---

```
Plan OddLambda's content for next week with the weekly autopilot.

Repo: chaitanyagohar/oddlambda-content-engine (attach it with push access and clone it).
Follow the oddlambda-social skill, section "Mode W: weekly autopilot planner" (also in the repo at skill/SKILL.md). Read AUTOPILOT.md, docs/PLAYBOOK.md, docs/SCENES.md, docs/GROWTH.md and brands/oddlambda/LEARNINGS.md first.

1. pip install -r requirements.txt --break-system-packages. Week = next week (python -c "from engine import autopilot as a; print(a.next_week())"). If weeks/<W>/brief.md is missing, run python -m engine autopilot brief --week <W>. Also handle any items in this week's plan with status open, captured or redo.
2. PLAN every "open" item in weeks/<W>/plan.json: keep format/day/time, never touch "yours" slots. Showcase: a real, working, impressive website not used before, relevant to Indian small businesses, never implying we built it. Insight: news from the last 14 days with primary sources and exact dates. Trending: a real post/article from the last 7 days plus a one-line takeaway. Use last week's report card, the festival calendar and trends from the brief. Set status "planned", commit, push.
3. WAIT for the GitHub workflow "Autopilot · build the week" to capture the sites (git pull every minute, up to 25 minutes). If a capture fails, choose another site, push, and wait again once.
4. WRITE the storyboards and captions for every "captured" or "redo" item (look at the captures first; for redo, do what the note says). Run python -m engine check on every reel and fix all errors and warnings. Commit and push; the cloud renders and updates the "Weekly plan" issue.
5. Before pushing the plan in step 2, show me the plan as a table (day · time · format · kind · title · source/site) so I can change it. Then carry on.

Rules: only real, checkable facts; never invent posts, quotes, numbers or prices; never approve or post anything.
At the end: a short summary per day and anything that failed.
```

---

**To change next week's mix first**, add a line such as: `Mix for next week: 5 reels, 1 carousel, no single image, Saturday is my slot.`
(or set it in Studio → Weekly mix and click ↑ Send to cloud before pasting).
