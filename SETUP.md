# OddLambda Content Engine 2.0 — Setup (Windows)

This gets the engine and **OddLambda Studio** (the app you use in your browser) running on your PC, connected to Instagram + Facebook so approved posts go out automatically.

Time needed: about 30 minutes, once.

| Part | Needed for | Required? |
|---|---|---|
| Python 3.12, ffmpeg | everything (rendering) | **Yes** |
| Node.js | putting files online for Instagram, offer landing pages | Yes, for Instagram posting |
| Meta token + IDs | automatic posting | Yes, for posting |
| Vercel account (free) | Instagram fetches videos from a public link | Yes, for Instagram posting |
| Anthropic API key | Creative mode B (Claude plans automatically) | Optional — mode A uses your Claude chat |

---

## 1. Put the files in place

### If you already have the engine (v1.x) in `C:\Users\Chait\Downloads\oddlambda-content-engine-v1\oddlambda-content-engine`
Your projects, packages and post history stay as they are. Open **PowerShell** and paste (change the zip path if you saved it elsewhere):

```powershell
$repo = "C:\Users\Chait\Downloads\oddlambda-content-engine-v1\oddlambda-content-engine"
$zip  = "$HOME\Downloads\oddlambda-content-engine-v2.0.zip"

# 1. safety copy of the current version (projects, packages and settings included)
Copy-Item $repo "$repo-backup-v1" -Recurse

# 2. unpack v2 next to it and copy it over the old one
Expand-Archive $zip -DestinationPath "$env:TEMP\ol-v2" -Force
robocopy "$env:TEMP\ol-v2\oddlambda-content-engine" $repo /E /XF ledger.json .env /NFL /NDL /NJH /NJS
Remove-Item "$env:TEMP\ol-v2" -Recurse -Force
cd $repo
```

`robocopy` adds the new files and updates the engine, but keeps your post history (`ledger.json`) and your projects.

### If this is a fresh install
Unzip `oddlambda-content-engine-v2.0.zip` somewhere simple, e.g. `C:\OddLambda\oddlambda-content-engine`.

---

## 2. Install everything (one double-click)

In the engine folder, **double-click `Setup.bat`**. It:

1. creates the Python environment (`.venv`) — or reuses your existing one,
2. installs the Python packages (engine + Studio),
3. installs the Chromium browser used for rendering,
4. checks for **ffmpeg** and **Node.js** and installs them with `winget` if they're missing.

If it installed ffmpeg or Node.js, **close the window and run `Setup.bat` once more** (Windows only sees new programs in a fresh window). The last line should say `Setup complete`.

<details><summary>Prefer to do it by hand?</summary>

```powershell
cd C:\Users\Chait\Downloads\oddlambda-content-engine-v1\oddlambda-content-engine
py -3.12 -m venv .venv                      # skip if .venv already exists
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m playwright install chromium
winget install --id Gyan.FFmpeg -e          # if `ffmpeg -version` fails
winget install --id OpenJS.NodeJS.LTS -e    # if `node -v` fails
```
If `Activate.ps1` is blocked: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then try again.
</details>

---

## 3. Open the Studio

**Double-click `Start Studio.bat`.** A black window opens (keep it open — that's the Studio running) and your browser opens **http://127.0.0.1:8765**.

Same thing from PowerShell: `.\.venv\Scripts\python.exe -m engine studio`

Everything stays on your PC; the Studio is only reachable from your own computer.

The bottom-left of the Studio shows three dots: **Meta posting**, **Hosting**, **Claude API**. The next steps turn them green.

---

## 4. Connect Instagram + Facebook (your Meta token)

You already have a Meta app and an extended token. The Studio needs three values: **Page ID**, **Instagram account ID** and a **Page access token**.

**Easiest: let the Studio find them.**

1. Studio → **Settings** → *Meta* → open **“Don't know your IDs? Find them from your token”**.
2. Paste your extended token.
3. Also fill **App ID** and **App secret** (developers.facebook.com → your app → App settings → Basic). With these, the Studio exchanges your token so the **Page token never expires**.
4. Click **Find my Pages** → next to the OddLambda Page click **Use this Page**. Page ID, Instagram ID and Page token are filled in and saved.
5. Click **Test connection**. You want ✅ on *Facebook Page*, *Instagram account*, *Instagram posting quota* and (with app secret) *Token health → expires: never*.

**If your token is already a Page token**, paste it into *Page access token* and type the two IDs yourself (Meta Business Suite → Settings → Business assets shows both), then **Save settings** and **Test connection**.

The token must include these permissions: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `instagram_basic`, `instagram_content_publish` (plus `business_management` if the Page is in a Business portfolio, and `read_insights` / `instagram_manage_insights` for the Results page). The Instagram account must be a **Business/Creator** account linked to the Page. More detail: `docs/META_SETUP.md`.

> If *Token health* says the token expires (e.g. in 60 days), it is a user token, not a Page token. Use **Find my Pages** with App ID + secret to get a non-expiring Page token.

---

## 5. Hosting for Instagram (Vercel, free)

Instagram doesn't accept uploads: it downloads each video/image from a public link. The Studio uploads the approved package to your own Vercel project, then tells Instagram the link. (Facebook posts upload directly and don't need this.) The same hosting serves offer **landing pages**.

1. Sign up at **vercel.com** (free Hobby plan is fine).
2. Create the project once, in PowerShell:
   ```powershell
   mkdir $HOME\oddlambda-social; cd $HOME\oddlambda-social
   echo "OddLambda" > index.html
   npx vercel@latest login
   npx vercel@latest deploy --prod --yes      # answer: project name oddlambda-social
   type .vercel\project.json                   # shows "orgId" and "projectId"
   ```
3. In vercel.com → *oddlambda-social* → **Settings → Deployment Protection** → set *Vercel Authentication* to **Disabled** → Save. (Otherwise Instagram can't download the files.)
4. vercel.com → avatar → **Account Settings → Tokens** → *Create* (scope: your account, no expiry or 1 year) → copy.
5. Studio → **Settings → Hosting** → paste **Vercel token**, **Org / team ID** (`orgId`) and **Project ID** (`projectId`) → **Save settings**.

---

## 6. Claude (creative modes)

- **Mode A — Claude in chat (no setup).** The Studio makes a zip; you attach it in a claude.ai chat, Claude plans it with the `oddlambda-social` skill, and you import the zip it sends back. Uses your normal Claude plan.
- **Mode B — Claude API (optional, automatic).** Get a key at **console.anthropic.com** → *API Keys* (add a little credit under *Billing*; it is billed per use, separately from your Claude plan). Studio → **Settings → Claude API** → paste the key, choose the model (*Sonnet* is fast and cheaper, *Opus* is the most capable) → Save.

## 7. WhatsApp number

Studio → **Settings → WhatsApp** → your business number with country code (e.g. `+91 98765 43210`). Offer reels, captions and landing pages use it.

---

## 8. Check it works (5 minutes)

1. **Home** shows the *Diwali Website Offer* sample (sample prices — delete it when you're done: project → Overview → Delete project).
2. Open it → **Edit & preview**: the preview on the right plays; click a scene to jump to it.
3. **Render** → tick only *Main reel* → **Render**. Watch the job panel bottom-right; it finishes in a few minutes.
4. **Package & post → Create package** → in the package page click **Dry run**. The log lists what would be posted, without posting.

All green? You're set. Read **USER_GUIDE.md** for daily use.

---

## Keeping posts going out on time

Scheduled posts are sent by the Studio **while it is open** (it checks every minute; if it was closed at posting time, the post goes out when you open it, up to 12 hours late; after that, post it by hand). So on posting days, leave `Start Studio.bat` running.

Optional cloud backup: `.github/workflows/publish-due.yml` checks every 30 minutes on GitHub, even when your PC is off. It needs the package folders pushed to your GitHub repo and these repository secrets (repo → Settings → Secrets and variables → Actions): `META_PAGE_ID`, `META_PAGE_TOKEN`, `META_IG_USER_ID`, `VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID`. If you don't want it, delete that file.

Start with Windows (optional): press `Win + R`, type `shell:startup`, Enter, and put a shortcut to `Start Studio.bat` in that folder.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `Setup.bat` says Python not found | Install Python 3.12 from python.org (tick *Add python.exe to PATH*), then run `Setup.bat` again |
| `ffmpeg` / `node` not found after setup | Close every terminal, run `Setup.bat` again. Still missing: restart the PC |
| Studio page doesn't open | Open http://127.0.0.1:8765 yourself. *Address already in use*: a Studio is already running, or set `STUDIO_PORT=8770` in `.env` |
| Render fails with a Chromium error | `.\.venv\Scripts\python.exe -m playwright install chromium` |
| Test connection: *Invalid OAuth access token* | Token expired or copied with a space. Get a fresh one and use **Find my Pages** with App ID + secret |
| Instagram error *media could not be fetched* / *2207…* | Vercel Deployment Protection is still on (step 5.3), or the package wasn't uploaded: package page → **Put online** |
| Instagram error about permissions | The token lacks `instagram_content_publish`, or Instagram isn't linked to the Page as a Business account |
| A scheduled post shows *failed* | The Studio stops retrying after 3 attempts. Fix the cause, then press **Post only this now** on that post |
| Text looks odd (`â€™`) in old files | Python must read files as UTF-8; v2 does. Run things from the Studio or with `.venv\Scripts\python.exe` |

Settings live in `.env` in the engine folder. It is listed in `.gitignore` so it never goes to GitHub — don't share it.
