# One-time setup: posting to Facebook and Instagram

> **Using OddLambda Studio on your PC?** Follow SETUP.md steps 4–5 instead: paste your token in Studio → Settings → *Find my Pages*, add Vercel, and posts go out from the Studio. This page has the background details and the optional GitHub route (step 5).

The engine posts through Meta's official Graph API. You need four things: an Instagram **professional** account linked to your Facebook **Page**, a Meta app, a long-lived Page token, and a public place for media (Instagram downloads videos and images by URL).

## 1. Link Instagram to your Page
Instagram app → Settings → Account type → switch to **Business** (or Creator). Then in Meta Business Suite → Settings → Accounts, connect the Instagram account to the OddLambda Facebook Page.

## 2. Create a Meta app
1. Go to developers.facebook.com → My Apps → **Create app** → type **Business**.
2. Add the products **Facebook Login for Business** and **Instagram** (Instagram API with Facebook Login).
3. Permissions needed: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `instagram_basic`, `instagram_content_publish` (and `business_management` if your Page lives in a Business portfolio).
   For your own Page you can use the app in **Development** mode with yourself as admin; App Review is only needed to post on other people's accounts.

## 3. Get a long-lived Page token (recommended: System User)
- Business Settings → Users → **System users** → Add (Admin) → **Add assets**: your Page (full control) and Instagram account → **Generate token** for your app with the permissions above, expiry **Never**.
- Alternative: Graph API Explorer → get a User token with the permissions → exchange for a long-lived token → `GET /me/accounts` → copy the Page `access_token` (this one does not expire).

Find the IDs:
```
GET https://graph.facebook.com/v26.0/me/accounts?access_token=TOKEN          → META_PAGE_ID
GET https://graph.facebook.com/v26.0/PAGE_ID?fields=instagram_business_account&access_token=TOKEN → META_IG_USER_ID
```

## 4. Public media hosting (Vercel)
Create an empty Vercel project called `oddlambda-social` (Production deployments are public). The publish workflow deploys the approved package folder there and passes its URL to Instagram as `MEDIA_BASE_URL`. Any public static host works too.

## 5. Add GitHub secrets
In the engine repo → Settings → Secrets and variables → Actions:
| Secret | Value |
|---|---|
| `META_PAGE_ID` | Page ID |
| `META_PAGE_TOKEN` | long-lived Page / system-user token |
| `META_IG_USER_ID` | Instagram business account ID |
| `VERCEL_TOKEN` | vercel.com → Account Settings → Tokens |
| `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` | from `oddlambda-social` → Settings → General |

## Limits worth knowing (from Meta's docs, Oct 2026)
- Instagram: 100 API posts per rolling 24 h (a carousel counts as one); images must be JPEG; carousels up to 20 items.
- Facebook Reels: 3–90 s, 9:16, 24–60 fps, H.264, AAC 48 kHz; 30 API reels per rolling 24 h.
- `python -m engine limits` shows your current Instagram quota.

## Running a publish
- **From Claude:** say "approve". Claude marks the package approved, pushes it and starts the *Publish* workflow.
- **From GitHub:** Actions → *Publish package* → Run workflow → enter the package folder (e.g. `packages/2026-10-26-crew-commune`).
- **From your computer:** export the env vars, then
  `python -m engine approve packages/… && python -m engine publish packages/… --dry-run` (check), then `--yes`.

Every item is posted once (re-running skips what already succeeded), and results are written back into `manifest.json`.
