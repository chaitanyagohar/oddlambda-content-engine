# OddLambda Business

Use the existing prospecting and content tools to decide which offer to test, make the creative and measure the work it brings in. The new code never approves a post, publishes content, contacts a lead or writes to the CRM. Existing Studio scheduling and cloud publishing of previously approved content continue under their existing settings.

## Start locally

1. Open this branch in your existing checkout, run **Start Studio.bat** or `python -m engine studio` and choose **Business**. Use the local Studio address on the same computer.
2. **Today** shows dated totals, the top market, a daily checklist and publication gaps. **Refresh CRM** reads the existing Supabase connection and any optional Meta watchlist. A failed refresh can show cached totals with their date. Up to five CRM record IDs appear after checking eligible drafted records, known prior contact and suppression. Confirm each record, the finding and permission to contact in the existing sales dashboard at `/outreach`. Access to that dashboard is separate.
3. **Markets** ranks groups with at least ten checked sites. CRM groups need ten non-new records for their outcome counts to appear. Wins, meetings and replies rank first, then the combined count of flagged sites and businesses with no site or a social profile only. Larger samples can rank higher. A website issue does not prove purchase intent.
4. **Research** has interviews, competitor observations, thematic matches from sales and research notes, and a proposed product experiment. Text matches are prompts for review. Check independent customers and their actual words. The interior design example includes public source links checked on 18 December 2026 and a separate, shareable [room brief demo](studio/static/room-brief.html). Show the demo on its own. Keep the report and CRM private.
5. **Campaigns** shows proposed captions, keywords and a checklist for a requested DM. **Create drafts in Studio** writes editable projects and marks their slots `written`. Inspect the scenes and claims, render in Studio and review the output before approving anything. The existing build can upload hosted assets when configured. Pushing project or plan JSON yourself may trigger the existing cloud build.
6. In **Sales**, log each enquiry once with an alias and the source keyword. Update its stage, fee, payment, hours, expenses and next action as the work progresses. Check all five delivery items before marking it delivered. The goal is cumulative across this log. Cash after costs deducts direct costs. Channel results also deduct recorded time at the hourly cost you set. The quote tool divides expected cost by one minus your chosen margin. Figures exclude tax and overhead.

Your sales log, project checklist and interview notes stay in this browser on this origin. Use **Export log** before switching devices, moving files or clearing browser data. Import replaces this browser’s log after confirmation. These private entries do not automatically sync to Supabase, GitHub or the daily ChatGPT brief. The CRM cache in `.business/` holds counts only. A downloaded report is a dated offline copy. Open it in a browser that runs JavaScript and keep a backup if it blocks local storage.

## First revenue test

For the 14 December sample, Delhi interior designers had 24 flagged sites among 38 checked, plus 18 businesses without a standalone site among 60 sampled. Validate the need before building a bigger product.

- Review five relevant drafts. In permitted conversations, ask what designers need before scheduling a visit and where enquiries stall.
- If two independently report the same problem, show one room's brief and offer a paid pilot covering a single project page, a working enquiry route and a results review. Use your own costs and margin to set a price.
- Agree on the definition of a qualified consultation with the designer. Compare consultations per 100 visits and the number of messages required per booking with the old gallery. Record visits and counts over comparable periods. Avoid conclusions from sparse traffic.
- Attribute incoming DMs to the Reel, carousel or image via its keyword. Record actual payments. If the problem does not repeat, change the offer and interview again before investing.

## Automation and limits

These commands run from the repository root with Studio's existing Python setup.

```bash
python -m engine.business
python -m engine.business --live --html .business-report.html
python -m engine.business --drafts
```

The first command is a local summary. The second reads the CRM and configured watchlist and writes a private snapshot with no lead IDs. The last stages the next week's eligible drafts. Add `--live` for fresh CRM counts or `--summary` to append the review to a GitHub Actions job summary. Use the existing weekly preparation to create the plan first.

The planner uses structured templates and the current week's market data. It looks for one open, untouched insight slot of each format next week, up to one supporting Story per campaign day, and avoids repeating the previous two weeks' campaign families. It skips disabled weeks, existing projects, owner slots, non-insight slots and audit data older than 14 days. Use Studio for remaining slots. No paid writing model is required. Trends and visible competitor signals inform the review. They never become claims in the drafts automatically.

**Cloud mode is opt-in.** Once the code is on the default branch, set the GitHub repository variable `AUTOPILOT_BRAIN` to `business` to use the existing nightly and Sunday jobs for business review. This choice replaces the optional API planner. The nightly job adds a summary after prospecting. The Sunday job with no explicit week stages draft JSON and commits the plan. Rendering and approval remain separate. To turn off these additions restore the previous variable value. No new schedule or paid service is required for the GitHub jobs. Provider quotas and the existing engine's optional services still apply.

Use the existing server settings `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`. For optional competitor monitoring add comma-separated professional Instagram handles as `ODD_WATCHLIST` in the local environment or as a repository variable for Sunday. The existing `META_IG_USER_ID` and `META_PAGE_TOKEN` need Business Discovery access. At most eight handles and twelve recent posts per handle are requested. The review reports theme counts and the format with the highest visible likes plus comments. Missing access shows as unavailable. Keep keys and CRM exports out of source control.

## Checks

Run `python -m unittest discover -s tests -v` with Python 3.12, the Studio requirements and the FastAPI test client's HTTP dependency installed. Run `node tests/business_ui.cjs` with Node 18+ to check the dashboard logic and room demo. Both use fixtures and temporary folders. These checks do not exercise real credentials, browser layout, video rendering or live workflows.
