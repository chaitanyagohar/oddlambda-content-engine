// Run:  node tests/timer.test.mjs
import assert from "node:assert"; import fs from "node:fs";
const src = fs.readFileSync(new URL("../cloud/timer-worker.js", import.meta.url), "utf8") + "\nexport { due, resultsDue, tick };";
const { due, resultsDue, tick } = await import("data:text/javascript;base64," + Buffer.from(src).toString("base64"));
const T = (s) => Date.parse(s), L = ["2026-12-25T15:30:00Z"];
assert(!due(L, T("2026-12-25T15:20Z"), T("2026-12-25T15:25Z"))); assert(due(L, T("2026-12-25T15:25Z"), T("2026-12-25T15:30Z"))); assert(!due(L, T("2026-12-25T15:30Z"), T("2026-12-25T15:35Z")));
assert(due(L, T("2026-12-25T15:50Z"), T("2026-12-25T15:55Z"))); assert(due(L, T("2026-12-25T15:20Z"), T("2026-12-25T16:20Z"))); assert(!due(L, T("2026-12-25T10:00Z"), T("2026-12-26T10:00Z")));
assert.equal(resultsDue("2026-12-24", T("2026-12-25T16:44Z")), null); assert.equal(resultsDue("2026-12-24", T("2026-12-25T16:45Z")), "2026-12-25"); assert.equal(resultsDue("2026-12-25", T("2026-12-25T20:00Z")), null);
const store = { "system/schedule.json": { times: L } }, calls = []; let ok = false;
globalThis.fetch = async (u, o) => { calls.push(JSON.parse(o.body).inputs.job); return { ok, status: ok ? 204 : 401, text: async () => "bad" }; };
const env = { REPO: "a/b", GITHUB_TOKEN: "t", BUCKET: { get: async (k) => store[k] && { json: async () => store[k] }, put: async (k, v) => { store[k] = JSON.parse(v); } } };
store["system/timer-state.json"] = { last: T("2026-12-25T15:25Z"), day: "2026-12-25" };
await assert.rejects(tick(env, T("2026-12-25T15:30Z"))); ok = true; assert.deepEqual(await tick(env, T("2026-12-25T15:35Z")), ["post"]); assert.deepEqual(await tick(env, T("2026-12-25T15:40Z")), []);
console.log("timer ok");
