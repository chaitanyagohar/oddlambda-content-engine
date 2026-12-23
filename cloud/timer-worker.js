/* OddLambda posting timer (Cloudflare Worker, free plan). Runs every 5 minutes.
 * It reads the list of posting times that the Studio puts on R2 and wakes the GitHub workflow "publish-due" exactly when a
 * post is due, and once more 25 minutes later in case something failed. At 22:15 India time it asks for the results.
 *
 * Settings (Worker -> Settings -> Variables and Secrets):
 *   GITHUB_TOKEN  secret  fine-grained token, only this repository, permission "Actions: Read and write"
 *   REPO          text    chaitanyagohar/oddlambda-content-engine
 * Binding (Worker -> Settings -> Bindings): R2 bucket, variable name BUCKET -> oddlambda-media
 * Trigger (Worker -> Settings -> Triggers -> Cron): every 5 minutes
 */
const RETRY = 25 * 60e3, MAX_LATE = 3 * 3600e3, STATE = "system/timer-state.json";

/** Which wake-ups fall between the last run and now? */
function due(times, last, now) {
  const all = (times || []).map((t) => Date.parse(t)).filter(Number.isFinite).flatMap((t) => [t, t + RETRY]);
  return all.some((t) => t <= now && t > Math.max(last, now - MAX_LATE));
}
/** 22:15 India time = 16:45 UTC, once a day. */
function resultsDue(lastDay, now) {
  const d = new Date(now), day = d.toISOString().slice(0, 10);
  return day !== lastDay && d.getUTCHours() * 60 + d.getUTCMinutes() >= 16 * 60 + 45 ? day : null;
}
async function wake(env, job) {
  const r = await fetch(`https://api.github.com/repos/${env.REPO}/actions/workflows/publish-due.yml/dispatches`, {
    method: "POST",
    headers: { Authorization: `Bearer ${env.GITHUB_TOKEN}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "oddlambda-timer" },
    body: JSON.stringify({ ref: "main", inputs: { job } }),
  });
  if (!r.ok) throw new Error(`GitHub answered ${r.status}: ${(await r.text()).slice(0, 200)}`);
}
const read = async (env, key) => { const o = await env.BUCKET.get(key); if (!o) return {}; try { return await o.json(); } catch { return {}; } };

async function tick(env, now = Date.now()) {
  const [list, st] = await Promise.all([read(env, "system/schedule.json"), read(env, STATE)]);
  const last = st.last || now - 6 * 60e3, did = [];
  if (due(list.times, last, now)) { await wake(env, "post"); did.push("post"); }
  st.last = now;          // saved only after a successful wake-up: a failed one is tried again in 5 minutes
  await env.BUCKET.put(STATE, JSON.stringify(st));
  const day = resultsDue(st.day, now);
  if (day) { await wake(env, "results"); did.push("results"); st.day = day; await env.BUCKET.put(STATE, JSON.stringify(st)); }
  return did;
}
export default {
  async scheduled(event, env) { const did = await tick(env, event.scheduledTime || Date.now()); if (did.length) console.log("woke GitHub for", did.join(" + ")); },
  async fetch() { return new Response("OddLambda timer is running.\n"); },
};
