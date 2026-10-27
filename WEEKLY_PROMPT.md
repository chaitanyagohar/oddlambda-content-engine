# Monday: plan next week with Claude (chat, no GitHub access for Claude)

Claude never sees your GitHub or your keys. You give it a zip in a normal Claude chat and import the zip it sends back.
About 20–30 minutes, mostly Claude working.

**Studio → This week → Next week → ↓ Sync**, then the "Plan this week with Claude (chat)" box:

1. **Download planner pack.** Open a new chat at claude.ai, attach the zip and type:
   ```
   Follow PROMPT.md in this zip.
   ```
   Claude researches and shows the plan as a table (day · time · format · kind · title · site/source).
   Change anything ("swap Wednesday for a restaurant site", "Friday: the new Gemini release"), then say **OK**.
   Claude sends `claude-plan-<week>.zip`.
2. **Import claude-plan zip.** The Studio captures the websites and grabs the posts on your PC (a few minutes, see the jobs panel).
   A blank capture (intro screen / 3D site) shows as Failed: tell Claude to pick another site and import again.
3. **Download writer pack.** In the same chat, attach it and type:
   ```
   Follow PROMPT.md in this zip.
   ```
   Claude looks at the screenshots and writes every reel, carousel, image post, stories and captions. It sends `claude-posts-<week>.zip`.
4. **Import claude-posts zip**, then **↑ Send to cloud**. The cloud renders, uploads, schedules and opens the "Weekly plan" issue
   (about 30–60 minutes). Or click **Render on this PC**.

Then approve (now, or next Monday): This week page → Approve / Approve all → ↑ Send to cloud. Or on the phone: issue → tick → comment `/approve`.

**Redo a post later:** Redo… with a note → Download writer pack (it contains only redo items) → same 2 lines in a chat → import → Send to cloud.

**Change the amounts first:** Studio → Weekly mix, before downloading the planner pack.
