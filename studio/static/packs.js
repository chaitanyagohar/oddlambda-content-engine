/* Content packs: import a zip from Claude, look, change, approve, send live, download results. */
"use strict";
const PK_ST = { review: "Needs your OK", scheduled: "Scheduled", approved: "Approved, no time", partly: "Partly posted", posted: "Posted", failed: "Failed", missed: "Time passed", dropped: "Dropped" };
const PK_BADGE = { review: "review", scheduled: "approved", approved: "approved", partly: "review", posted: "posted", failed: "failed", missed: "failed", dropped: "private" };
const PK_KIND = { reel: "Reel", carousel: "Carousel", image: "Post", story: "Story" };
const PK_NET = { instagram: "Instagram", facebook: "Facebook", linkedin: "LinkedIn" };
let PK = null, PK_FILTER = "todo";
const pkDay = (s) => new Date(s.slice(0, 10) + "T00:00").toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long" });
const pkTime = (s) => new Date(s).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
async function pkName() { let by = who(); if (!by) { by = (prompt("Your name (saved with the approval)") || "").trim(); if (by) localStorage.setItem("ol-by", by); } return by; }

function pkCalendar(posts) {
  const live = posts.filter((p) => p.at && p.state !== "dropped"); if (!live.length) return "";
  const today = PK.now.slice(0, 10); const coming = live.filter((p) => p.at.slice(0, 10) >= today); const use = coming.length ? coming : live;
  const a = new Date((use[0].at.slice(0, 10) < today ? use[0].at.slice(0, 10) : coming.length ? today : use[0].at.slice(0, 10)) + "T00:00"), b = new Date(use[use.length - 1].at.slice(0, 10) + "T00:00");
  a.setDate(a.getDate() - ((a.getDay() + 6) % 7)); const cells = [];
  for (const d = new Date(a); (d <= b || cells.length % 7) && cells.length < 42; d.setDate(d.getDate() + 1)) {
    const k = iso(d), list = live.filter((p) => p.at.startsWith(k));
    cells.push(`<div class="pkc ${k === today ? "now" : ""} ${k < today ? "past" : ""}"><span>${d.getDate()}${d.getDate() === 1 || !cells.length ? " " + d.toLocaleDateString("en-IN", { month: "short" }) : ""}</span>${list.map((p) =>
      `<button class="pkm ${p.state}" data-go="${esc(p.package)}" title="${esc(p.title)} · ${PK_ST[p.state]}">${p.cover || p.images[0] ? `<img src="${p.base}${p.cover || p.images[0]}" alt="">` : ""}<b>${pkTime(p.at)}</b><i>${esc(p.title)}</i></button>`).join("")}</div>`);
  }
  return `<section class="pkcal"><div class="pkh">${["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((x) => `<span>${x}</span>`).join("")}</div><div class="pkg">${cells.join("")}</div></section>`;
}

function pkCard(p) {
  const i = p.info, done = p.state === "posted", main = p.items.find((x) => x.platform === "instagram" && x.text != null) || p.items.find((x) => x.text != null);
  const others = p.items.filter((x) => x.text != null && x !== main); const res = Object.values(p.results)[0];
  const media = p.video ? `<video src="${p.base}${p.video}" ${p.cover ? `poster="${p.base}${p.cover}"` : ""} controls preload="none" playsinline></video>`
    : p.images.length > 1 ? `<div class="gallery mini">${p.images.map((f) => `<img src="${p.base}${f}" loading="lazy" alt="">`).join("")}</div>` : p.images[0] ? `<div class="gallery one"><img src="${p.base}${p.images[0]}" loading="lazy" alt=""></div>` : "";
  const nets = [...new Map(p.items.map((x) => [x.platform, p.items.filter((y) => y.platform === x.platform)])).entries()];
  const errs = p.items.filter((x) => x.error && !x.ok);
  const num = (k, l, f = (v) => v.toLocaleString("en-IN")) => res && res[k] != null ? `<div><b>${f(res[k])}</b><span>${l}</span></div>` : "";
  return `<article class="card pkp ${p.state}" id="pk-${esc(p.package)}" data-p="${esc(p.package)}">
    <div class="pkmedia">${media}${p.items.some((x) => x.id === "ig-reel" && !x.ok) ? `<label class="btn sm ghost">Change cover<input type="file" accept="image/*" data-cover hidden></label>` : ""}</div>
    <div class="pkbody">
      <div class="spread"><div class="row">${badge("", PK_KIND[i.kind] || i.kind || "Post")}${i.pillar ? badge("insight", i.pillar) : ""}${i.language ? `<span class="small muted">${esc(i.language)}</span>` : ""}${i.concept ? `<span class="small muted">Concept work</span>` : ""}</div><span class="badge ${PK_BADGE[p.state]}">${PK_ST[p.state]}</span></div>
      <h3>${esc(p.title)}</h3>
      ${i.why ? `<p class="small muted pkwhy">${esc(i.why)}</p>` : ""}${i.experiment ? `<p class="small pkwhy"><b>Testing:</b> ${esc(i.experiment)}</p>` : ""}
      ${p.notes.length ? `<div class="note small"><b>Look at this first</b><ul>${p.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul></div>` : ""}
      ${errs.map((x) => `<div class="note red small"><b>${esc(PK_NET[x.platform])}:</b> ${esc(x.error)}</div>`).join("")}
      ${p.state === "missed" ? `<div class="note red small">This wasn't posted in time. Pick a new time and approve it again.</div>` : ""}
      ${res ? `<div class="pknum">${num("reach", "people")}${num("views", "views")}${num("ig_reels_avg_watch_time", "avg watch", (v) => (v / 1000).toFixed(1) + " s")}${num("reels_skip_rate", "skipped", (v) => Math.round(v) + "%")}${num("shares", "shares")}${num("saved", "saves")}${num("likes", "likes")}</div>` : ""}
      ${done ? `<details class="small"><summary>Caption</summary><pre class="cap">${esc(main?.text || "")}</pre></details>` : `
      ${main ? `<label>Caption <span class="hint">(${PK_NET[main.platform]}) <span data-count></span></span></label><textarea data-t="${main.id}" data-main rows="7">${esc(main.text)}</textarea>` : ""}
      ${others.length ? `<details class="small"><summary>${[...new Set(others.map((x) => PK_NET[x.platform]))].join(" and ")} text</summary>${others.map((x) => `<label>${PK_NET[x.platform]}</label><textarea data-t="${x.id}" rows="6">${esc(x.text)}</textarea>`).join("")}</details>` : ""}
      <div class="row pkset"><label>Post at <span class="hint">(India time)</span><input type="datetime-local" data-when value="${esc(p.at.slice(0, 16))}"></label>
        <div class="row pknets">${nets.map(([n, l]) => `<label class="check"><input type="checkbox" data-net="${l.map((x) => x.id).join(",")}" ${l.some((x) => x.on) ? "checked" : ""} ${l.every((x) => x.ok) ? "disabled" : ""}> ${PK_NET[n]}${l.every((x) => x.ok) ? " ✓" : ""}</label>`).join("")}</div></div>`}
      ${p.first_comment ? `<details class="small"><summary>First comment (add it by hand)</summary><pre class="cap">${esc(p.first_comment)}</pre></details>` : ""}
      ${p.ai_label ? `<div class="small muted">Instagram's AI label is added when this is posted (AI voice).</div>` : ""}
      ${(i.sources || []).length || (i.checks || []).length ? `<details class="small"><summary>Sources and checks</summary><ul>${(i.checks || []).map((c) => `<li>✓ ${esc(c)}</li>`).join("")}${(i.sources || []).map((s) => { const u = typeof s === "string" ? s : s.url || ""; const t = typeof s === "string" ? s : `${s.title || s.url}${s.date ? " · " + s.date : ""}`; return `<li>${/^https?:\/\//.test(u) ? `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(t)}</a>` : esc(t)}</li>`; }).join("")}</ul></details>` : ""}
      <details class="small" ${p.owner_note ? "open" : ""}><summary>Your note for the next pack</summary><textarea data-note rows="2" placeholder="What did you like? What should change next time?">${esc(p.owner_note)}</textarea></details>
      <div class="row pkact"><button class="btn sm" data-save disabled>Save changes</button>
        ${p.state === "review" ? `<button class="btn sm red" data-a="approve">Approve</button>` : ""}${["scheduled", "approved"].includes(p.state) ? `<button class="btn sm ghost" data-a="unapprove">Take back approval</button>` : ""}
        ${p.state === "failed" || errs.length ? `<button class="btn sm ghost" data-a="retry">Try again</button>` : ""}${p.state === "dropped" ? `<button class="btn sm ghost" data-a="restore">Restore</button>` : !done && p.state !== "partly" ? `<button class="btn sm ghost" data-a="drop">Don't post</button>` : ""}</div>
    </div></article>`;
}

async function packsView() {
  PK = await api("/api/packs"); const P = PK.posts, n = (...s) => P.filter((p) => s.includes(p.state)).length;
  const F = { todo: ["Coming up", (p) => ["review", "scheduled", "approved", "partly", "failed", "missed"].includes(p.state)], review: ["Needs your OK", (p) => p.state === "review"], posted: ["Posted", (p) => ["posted", "partly"].includes(p.state)], dropped: ["Dropped", (p) => p.state === "dropped"] };
  if (!F[PK_FILTER]) PK_FILTER = "todo";
  const show = P.filter(F[PK_FILTER][1]); if (PK_FILTER === "posted") show.reverse();
  const unsent = PK.unsent.length + P.filter((p) => p.state === "scheduled" && !p.hosted && !PK.unsent.includes(p.package)).length;
  const recall = P.filter((p) => p.recall && !p.approved).length;
  const fl = Object.entries(PK.followers).sort(); let day = "";
  const waiting = PK.packs.filter((k) => k.here < k.posts && k.parts > 1);
  VIEW.innerHTML = `<div class="head"><div><h1>Content packs</h1><p>${P.length ? `${n("review")} need your OK · ${n("scheduled")} scheduled · ${n("posted")} posted${fl.length ? ` · ${fl[fl.length - 1][1]} followers` : ""}` : "Import the zip that Claude made for you."}</p></div>
      <div class="row">${PK.git ? `<button class="btn ghost" id="pull" title="Get posting results from GitHub">↓ Sync</button>` : ""}<a class="btn ghost" href="/api/results/download" download>Download results</a><label class="btn ${P.length ? "ghost" : "red"}" id="impl">Import pack<input type="file" accept=".zip" multiple id="imp" hidden></label></div></div>
    ${PK.ready.meta && PK.ready.r2 ? "" : `<div class="note">Posting isn't connected yet: add ${[PK.ready.meta ? "" : "Meta", PK.ready.r2 ? "" : "Cloudflare R2"].filter(Boolean).join(" and ")} in <a href="#/settings">Settings</a>.</div>`}
    ${waiting.map((k) => `<div class="note"><b>${esc(k.title)}</b> has ${k.parts} parts: ${k.here} of ${k.posts} posts are here. Import the other zip files too.</div>`).join("")}
    ${recall ? `<div class="card pkgo"><div><b>${recall} taken-back ${recall === 1 ? "post is" : "posts are"} still live</b><div class="small muted">GitHub will post ${recall === 1 ? "it" : "them"} until you press this.</div></div><button class="btn red" id="${unsent ? "live2" : "live"}">Stop ${recall === 1 ? "it" : "them"} now</button></div>` : ""}
    ${unsent ? `<div class="card pkgo"><div><b>${unsent} approved ${unsent === 1 ? "post isn't" : "posts aren't"} live yet</b><div class="small muted">Send them once. They then go out on time, even when this PC is off.</div></div><button class="btn red" id="live" ${PK.ready.r2 ? "" : "disabled"}>Send live</button></div>` : ""}
    ${P.length ? pkCalendar(P) : `<div class="empty"><b>How it works</b><br>1. Ask Claude for content for the next 10 or 15 days.<br>2. Import the zip here.<br>3. Change what you like, approve, and press Send live.<br>4. Later, press Download results and give that file to Claude for the next pack.</div>`}
    ${P.length ? `<div class="spread" style="margin-bottom:14px"><div class="tabs" style="margin:0">${Object.entries(F).map(([k, [l, f]]) => `<a href="javascript:void 0" data-f="${k}" class="${k === PK_FILTER ? "on" : ""}">${l} ${P.filter(f).length}</a>`).join("")}</div>${n("review") > 1 ? `<button class="btn" id="all">Approve all ${n("review")}</button>` : ""}</div>` : ""}
    ${show.map((p) => { const d = p.at ? pkDay(p.at) : "No date"; const h = d !== day ? `<h2 class="pkday">${d}</h2>` : ""; day = d; return h + pkCard(p); }).join("") || (P.length ? `<div class="empty">Nothing here.</div>` : "")}
    ${PK.packs.length ? `<section style="margin-top:34px"><h2>Research and learning</h2>${PK.packs.map((k) => `<details class="card" style="margin-bottom:10px"><summary><b>${esc(k.title)}</b> <span class="small muted">${fmtDate(k.from || "")} to ${fmtDate(k.to || "")} · ${k.posts} posts</span></summary>${["research", "learning"].map((d) => k.docs[d] ? `<h3 style="margin:16px 0 6px">${d === "research" ? "Research" : "What we learned and are testing"}</h3><pre class="cap" style="max-height:none">${esc(k.docs[d])}</pre>` : "").join("")}</details>`).join("")}</section>` : ""}`;
  $$("[data-f]").forEach((a) => a.onclick = () => { PK_FILTER = a.dataset.f; packsView(); });
  $$("[data-go]").forEach((b) => b.onclick = async () => { const id = b.dataset.go; if (!document.getElementById("pk-" + id)) { const st = P.find((x) => x.package === id).state; PK_FILTER = st === "posted" ? "posted" : "todo"; await packsView(); } const el = document.getElementById("pk-" + id); el.scrollIntoView({ behavior: "smooth", block: "start" }); el.classList.add("flash"); setTimeout(() => el.classList.remove("flash"), 1200); });
  $("#imp").onchange = async (e) => {
    const l = $("#impl"), files = [...e.target.files]; if (!files.length) return;
    for (const f of files) { l.firstChild.textContent = `Importing ${f.name}…`; l.style.pointerEvents = "none"; const fd = new FormData(); fd.append("file", f);
      try { const r = await api("/api/packs/import", { method: "POST", body: fd }); toast(`${Object.keys(r.posts).length} posts imported${r.waiting.length ? `. ${r.waiting.length} more are in the other parts` : ""}`); } catch { } }
    PK_FILTER = "todo"; packsView();
  };
  $("#pull") && ($("#pull").onclick = async (e) => { e.target.disabled = true; try { await api("/api/git/pull", { method: "POST" }); toast("Up to date"); } catch { } packsView(); });
  $("#live") && ($("#live").onclick = () => { $("#live").disabled = true; startJob({ action: "go-live" }, () => { if (location.hash.startsWith("#/packs")) packsView(); }); });
  $("#live2") && ($("#live2").onclick = () => $("#live").click());
  $("#all") && ($("#all").onclick = async () => { if ($$("[data-save]:not(:disabled)").length) return toast("Save your changes first", true); if (!confirm(`Approve ${n("review")} posts? They go out at their times once you press Send live.`)) return; const by = await pkName(); if (!by) return; const r = await api("/api/packs/approve-all", { json: { by } }); if (r.skipped.length) toast(`Not approved: ${r.skipped.join(" · ")}`, true); toast(`${r.approved.length} approved. Now press Send live.`); packsView(); });
  $$(".pkp").forEach((c) => {
    const name = c.dataset.p, sv = $("[data-save]", c), ta = $("[data-main]", c), cnt = $("[data-count]", c), post = P.find((x) => x.package === name);
    const count = () => { if (!cnt) return; const tags = new Set(ta.value.match(/#[\p{L}\p{N}_]+/gu) || []).size; cnt.textContent = `${ta.value.length}/2200 · ${tags}/5 hashtags`; cnt.style.color = ta.value.length > 2200 || tags > 5 ? "var(--bad)" : ""; }; if (ta) count();
    const dirty = () => { sv.disabled = false; sv.classList.add("red"); count(); };
    $$("textarea,input:not([type=file])", c).forEach((x) => { x.addEventListener("input", dirty); x.addEventListener("change", dirty); });
    const collect = () => { const b = { texts: {}, on: {} }; $$("[data-t]", c).forEach((x) => b.texts[x.dataset.t] = x.value); $$("[data-net]", c).forEach((x) => x.dataset.net.split(",").forEach((id) => b.on[id] = x.checked)); const w = $("[data-when]", c); if (w && w.value && w.value !== post.at.slice(0, 16)) b.schedule = w.value; const nt = $("[data-note]", c); if (nt) b.owner_note = nt.value; return b; };
    const save = async () => { const r = await api(`/api/packs/post/${name}`, { method: "PUT", json: collect() }); toast(r.again && post.approved ? "Saved. The text changed, so please approve it again." : "Saved"); return r; };
    const back = async () => { const y = scrollY; await packsView(); scrollTo(0, y); };
    sv.onclick = async () => { await save(); back(); };
    $$("[data-a]", c).forEach((b) => b.onclick = async () => { const a = b.dataset.a; if (a === "drop" && !confirm("Take this post out of the plan? You can restore it later.")) return; const by = a === "approve" ? await pkName() : ""; if (a === "approve" && !by) return; if (!sv.disabled) await save(); await api(`/api/packs/post/${name}/act`, { json: { action: a, by } }); if (a === "approve") toast("Approved. Press Send live when you're done."); back(); });
    $("[data-cover]", c) && ($("[data-cover]", c).onchange = async (e) => { if (!e.target.files[0]) return; if (!sv.disabled) await save(); const fd = new FormData(); fd.append("file", e.target.files[0]); await api(`/api/packs/post/${name}/cover`, { method: "POST", body: fd }); toast("New cover saved. Please approve the post again."); back(); });
  });
}
