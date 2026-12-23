# Posting timer (set up once, about 10 minutes)

**Why:** GitHub's own timer is unreliable. In November your posts went out 3 to 8 hours late, some at 3 am. This small free
Cloudflare Worker checks every 5 minutes and wakes GitHub exactly when a post is due. It uses the Cloudflare account you already have.

Menu names on these sites can change a little. Look for the closest match.

## 1. A key that can only start your posting job (GitHub)
1. github.com → your photo → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
2. Name: `oddlambda-timer`. Expiration: the longest you are comfortable with. **Note the date**: the timer stops when the key expires.
3. Repository access: **Only select repositories** → `oddlambda-content-engine`.
4. Permissions → Repository → **Actions: Read and write**. Nothing else.
5. Generate and copy the key. You see it only once. Never paste it into a chat.

## 2. The timer (Cloudflare)
1. dash.cloudflare.com → **Workers & Pages → Create → Worker**. Name: `oddlambda-timer`. Deploy the sample.
2. **Edit code** → delete everything → paste all of `cloud/timer-worker.js` → **Deploy**.
3. **Settings → Variables and Secrets**
   - add `REPO`, type Text: `chaitanyagohar/oddlambda-content-engine`
   - add `GITHUB_TOKEN`, type **Secret**: the key from step 1
4. **Settings → Bindings → Add → R2 bucket**: variable name `BUCKET`, bucket `oddlambda-media`.
5. **Settings → Triggers → Cron Triggers → Add**: `*/5 * * * *`
6. Deploy again if it asks.

## 3. Test it
1. In the Studio, approve a post and press **Send live** (this writes the timer's list).
2. Put a post's time 10 minutes ahead and press **Send live** again.
3. GitHub → **Actions → Autopilot · post what's due**: a run should start within 5 minutes of that time.

## If a post is late
| Check | Fix |
|---|---|
| Cloudflare → the Worker → **Logs** says `GitHub answered 401` | The key expired or was pasted wrong. Make a new one (step 1). |
| `GitHub answered 404` | `REPO` is misspelled, or the key has no access to this repository. |
| No run at all | The Cron Trigger is missing (step 2.5), or **Send live** wasn't pressed. |

A post that is more than 20 hours late never goes out by itself. It shows as **Time passed** in the Studio, and you pick a new time.
Between midnight and 7 am nothing is posted: a late post waits for the morning.
