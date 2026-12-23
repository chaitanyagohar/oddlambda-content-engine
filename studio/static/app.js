/* OddLambda Studio — no build step, plain JS. Talks to studio/server.py. */
"use strict";
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const clone = (o) => JSON.parse(JSON.stringify(o));
const VIEW = $("#view");
let STATE = null;

async function api(path, opts = {}) {
  const o = { ...opts };
  if (o.json !== undefined) { o.method = o.method || "POST"; o.headers = { "Content-Type": "application/json" }; o.body = JSON.stringify(o.json); delete o.json; }
  const r = await fetch(path, o);
  const t = await r.text(); let j;
  try { j = t ? JSON.parse(t) : {}; } catch { j = { detail: t }; }
  if (!r.ok) { const m = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail || j); toast(m, true); throw new Error(m); }
  return j;
}
function toast(msg, err) {
  const d = document.createElement("div"); d.className = "toast" + (err ? " err" : ""); d.textContent = msg;
  $("#toasts").append(d); setTimeout(() => d.remove(), err ? 7000 : 3500);
}
function debounce(fn, ms) { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; }
const fmtDate = (s) => { if (!s) return ""; const d = new Date(s.length <= 10 ? s + "T00:00" : s); return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) + (s.length > 10 ? " · " + d.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }) : ""); };
const ago = (ts) => { const s = Date.now() / 1000 - ts; return s < 60 ? "just now" : s < 3600 ? Math.round(s / 60) + " min ago" : s < 86400 ? Math.round(s / 3600) + " h ago" : Math.round(s / 86400) + " days ago"; };
function lightbox(src) { const d = document.createElement("div"); d.className = "lightbox"; d.innerHTML = `<img src="${src}">`; d.onclick = () => d.remove(); document.body.append(d); }
document.addEventListener("click", (e) => { const im = e.target.closest(".gallery img"); if (im) lightbox(im.src); });

const KINDS = {
  client: { label: "Client project", desc: "A website you built. Case-study reel, carousel, stories, captions." },
  showcase: { label: "Website inspiration", desc: "An impressive site you didn't build, framed as “you can have a website like this”." },
  insight: { label: "Tech insight / news", desc: "Web, AI and software news or tips. Claude finds this week's stories." },
  promo: { label: "Offer / festival", desc: "Limited offer: price countdown, WhatsApp CTA, story countdown, landing page." },
  audit: { label: "Prospect audit", desc: "Private video audit of a prospect's website to send on WhatsApp. Never posted." },
  testimonial: { label: "Testimonial", desc: "A real client's video review, only with their permission." },
  breaking: { label: "Breaking news", desc: "One story from a link: the real post, what it means, ready in minutes. Optional voice-over." },
  talk: { label: "Talking head", desc: "Your own selfie video with auto captions, cut-aways to real posts, and branding." },
};
const SHORT = { client: "Client", showcase: "Inspiration", insight: "Insight", promo: "Offer", audit: "Audit", testimonial: "Testimonial", talk: "Talking head", breaking: "Breaking" };
const badge = (k, txt) => `<span class="badge ${esc(k)}">${esc(txt || SHORT[k] || k)}</span>`;

/* ------------------------------------------------------------------ jobs dock */
const WATCHED = new Set();
async function startJob(body, onDone) {
  const r = await api("/api/jobs", { json: body });
  watch(r.job, onDone); return r.job;
}
function watch(id, onDone) {
  if (!id || WATCHED.has(id)) return; WATCHED.add(id);
  const el = document.createElement("div"); el.className = "job";
  el.innerHTML = `<div class="job-h"><span class="spin"></span><b>Working…</b><button class="icon" data-stop style="color:#aaa" title="Stop this job">Stop</button><button class="icon" data-close style="color:#aaa" title="Hide">✕</button></div><pre></pre>`;
  $("#dock").prepend(el);
  const pre = $("pre", el); let since = 0, stop = false;
  $(".job-h", el).onclick = async (e) => {
    if (e.target.closest("[data-close]")) { stop = true; el.remove(); return; }
    if (e.target.closest("[data-stop]")) { if (confirm("Stop this job?")) await api(`/api/jobs/${id}/stop`, { method: "POST" }); return; }
    el.classList.toggle("min");
  };
  const tick = async () => {
    if (stop) return;
    let j; try { j = await (await fetch(`/api/jobs/${id}?since=${since}`)).json(); } catch { return setTimeout(tick, 2000); }
    $("b", el).textContent = j.title + (j.status === "queued" ? " (waiting for the previous job)" : "");
    if (j.log && j.log.length) { pre.textContent += j.log.join("\n") + "\n"; since = j.lines; pre.scrollTop = pre.scrollHeight; }
    if (j.status === "done" || j.status === "failed" || j.status === "stopped") {
      $("[data-stop]", el)?.remove();
      $(".spin", el).outerHTML = j.status === "done" ? `<span style="color:#2ECC71">✓</span>` : `<span style="color:#FF6B6B">✕</span>`;
      $("b", el).textContent = j.title + (j.status === "done" ? " — done" : j.status === "stopped" ? " — stopped" : " — failed (see log)");
      if (j.status === "done") setTimeout(() => el.classList.add("min"), 2500);
      if (j.status === "done") setTimeout(() => el.remove(), 20000);
      onDone && onDone(j); loadState();
      return;
    }
    setTimeout(tick, 900);
  };
  tick();
}

/* ------------------------------------------------------------------ state + router */
async function loadState() {
  STATE = await api("/api/state");
  const r = STATE.ready;
  $("#ready").innerHTML = [["meta", "Meta posting"], ["vercel", "Hosting (R2 / Vercel)"], ["voice", "Voice-over"], ["linkedin", "LinkedIn"], ["claude", "Claude API"]]
    .map(([k, l]) => `<a href="#/settings"><span class="dot ${r[k] ? "ok" : "no"}"></span>${l}: ${r[k] ? "ready" : "not set"}</a>`).join("");
  return STATE;
}
const ROUTES = [
  [/^#?\/?$/, home], [/^#\/new(?:\?(.*))?$/, newView], [/^#\/p\/([^/?]+)(?:\/(\w+))?(?:\?(.*))?$/, projectView],
  [/^#\/pkg\/([^/?]+)$/, packageView], [/^#\/calendar$/, calendarView], [/^#\/results$/, resultsView], [/^#\/settings$/, settingsView], [/^#\/trending$/, trendingView],
  [/^#\/week(?:\?w=([\d-W]+))?$/, weekView], [/^#\/mix(?:\?w=([\d-W]+))?$/, mixView], [/^#\/demos$/, demosView], [/^#\/liked$/, likedView], [/^#\/packs$/, packsView],
];
let ROUTE_ID = 0;
async function route() {
  const h = location.hash || "#/"; const id = ++ROUTE_ID;
  stopPreview();
  for (const [re, fn] of ROUTES) {
    const m = h.match(re);
    if (m) {
      const nav = h.split("/")[1]?.split("?")[0] || "home";
      $$(".side nav a").forEach((a) => a.classList.toggle("on", a.dataset.nav === (nav === "p" || nav === "pkg" ? "home" : nav || "home")));
      try { await fn(...m.slice(1)); } catch (e) { if (id === ROUTE_ID) VIEW.innerHTML = `<div class="note red">${esc(e.message)}</div>`; }
      return;
    }
  }
  VIEW.innerHTML = `<div class="empty">Page not found. <a href="#/">Home</a></div>`;
}
const refreshIf = (hash) => () => { if (location.hash === hash || location.hash.startsWith(hash + "?") || location.hash.startsWith(hash + "/")) route(); };
window.addEventListener("hashchange", route);

/* ------------------------------------------------------------------ home */
async function home() {
  const s = await loadState();
  const review = s.packages.filter((p) => p.status === "review");
  const upcoming = s.packages.flatMap((p) => p.status === "approved" ? p.items.filter((i) => !i.posted && i.schedule && (!i.optional || i.enabled)).map((i) => ({ ...i, pkg: p.name, project: p.project })) : [])
    .sort((a, b) => a.schedule.localeCompare(b.schedule));
  const failed = s.packages.flatMap((p) => p.items.filter((i) => i.error && !i.posted).map((i) => ({ ...i, pkg: p.name })));
  const cal = s.calendar.slice(0, 6);
  VIEW.innerHTML = `
  <div class="head"><div><h1>OddLambda Studio</h1><p>${new Date().toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long" })} · everything runs on this computer.</p></div>
    <div class="row"><a class="btn ghost" href="#/new">+ New content</a><a class="btn red" href="#/packs">Content packs</a></div></div>
  ${failed.length ? `<div class="note red"><b>Posting problems:</b> ${failed.map((f) => `<a href="#/pkg/${f.pkg}">${esc(f.pkg)} · ${esc(f.id)}</a>: ${esc(f.error)}`).join("<br>")}</div>` : ""}
  <div class="cols">
    <section><h2>Needs you</h2>
      ${review.length ? review.map((p) => `<a class="card link" href="#/pkg/${p.name}" style="margin-bottom:10px"><div class="spread"><b>${esc(p.project)}</b>${badge("review", "Review")}</div><div class="small muted">${p.items.length} posts ready · approve to post</div></a>`).join("") : `<div class="empty">Nothing waiting for review.</div>`}
      ${upcoming.length ? `<h3 style="margin:18px 0 8px">Scheduled</h3><div class="card">${upcoming.slice(0, 8).map((u) => `<div class="spread small" style="padding:4px 0"><a href="#/pkg/${u.pkg}">${esc(u.project)} · ${esc(u.id)}</a><span class="muted">${fmtDate(u.schedule)}</span></div>`).join("")}<p class="small muted" style="margin:8px 0 0">Scheduled posts go out automatically while the Studio is open.</p></div>` : ""}
    </section>
    ${s.trends && s.trends.top && s.trends.top.length ? `<section><h2>Trending today</h2>${s.trends.top.slice(0, 4).map((t) => `<div class="card" style="margin-bottom:8px"><div class="spread"><div><b>${esc(t.title)}</b><div class="small muted">${esc(t.source)} · ${esc(t.format)}</div></div><a class="btn sm ghost" href="#/new?kind=breaking&url=${encodeURIComponent(t.url)}&title=${encodeURIComponent(t.title)}">Breaking reel</a></div></div>`).join("")}<a class="small" href="#/trending">All trends →</a></section>` : ""}
    <section><h2>Coming up</h2>
      ${cal.length ? cal.map((e) => `<div class="card" style="margin-bottom:10px"><div class="spread"><div><b>${esc(e.name)}</b> <span class="small muted">${fmtDate(e.date)} · ${e.days_left === 0 ? "today" : e.days_left + " days"}</span>${e.prepare_now ? ` <span class="badge promo">prepare now</span>` : ""}</div>
        ${e.type !== "awareness" ? `<a class="btn sm ghost" href="#/new?kind=promo&festival=${e.id}">Create offer</a>` : `<a class="btn sm ghost" href="#/new?kind=insight&topic=${encodeURIComponent(e.name)}">Make a post</a>`}</div></div>`).join("") : `<div class="empty">No events in the next 90 days.</div>`}
      <a class="small" href="#/calendar">Full calendar →</a>
    </section>
  </div>
  <section><h2>Projects</h2>
    ${s.projects.length ? `<div class="grid">${s.projects.map(projectCard).join("")}</div>` : `<div class="empty">No projects yet. <a href="#/new">Create your first one.</a></div>`}
  </section>
  ${s.log.length ? `<section><h2>Activity</h2><div class="card mono small">${s.log.slice().reverse().map(esc).join("<br>")}</div></section>` : ""}`;
}
function projectCard(p) {
  const thumb = p.thumb ? `/files/projects/${p.slug}/${p.thumb}` : "";
  const stage = { new: "Just created", captured: "Captured · plan next", planned: "Planned · render next", rendered: "Rendered · package & post" }[p.stage];
  return `<a class="card link" href="#/p/${p.slug}"><div class="thumb" style="background-image:url('${thumb}')"></div>
    <div class="spread"><b>${esc(p.name)}</b>${badge(p.kind)}</div><div class="small muted">${stage}${p.qa ? ` · QA ${p.qa.errors} errors, ${p.qa.warnings} warnings` : ""} · ${ago(p.updated)}</div></a>`;
}

/* ------------------------------------------------------------------ new */
let CAL_FULL = null;
async function calFull() { return CAL_FULL || (CAL_FULL = await api("/files/brands/oddlambda/calendar.json")); }
async function newView(q) {
  const params = new URLSearchParams(q || ""); let kind = params.get("kind") || "client";
  const cal = await calFull(); const today = new Date().toISOString().slice(0, 10);
  const events = cal.events.filter((e) => e.date >= today && e.type !== "awareness");
  VIEW.innerHTML = `<div class="head"><div><h1>New content</h1><p>Pick what you want to make.</p></div></div>
    <div class="kinds">${Object.entries(KINDS).map(([k, v]) => `<button class="kind ${k === kind ? "on" : ""}" data-k="${k}"><b>${v.label}</b><span>${v.desc}</span></button>`).join("")}</div>
    <form class="card" id="nf" style="max-width:820px"></form>`;
  $$(".kind").forEach((b) => b.onclick = () => { kind = b.dataset.k; $$(".kind").forEach((x) => x.classList.toggle("on", x === b)); draw(); });
  const f = $("#nf");
  function draw() {
    const fx = { client: `
      <label>Client / website name</label><input name="name" required placeholder="Blissfull Vastu">
      <label>Website URL</label><input name="url" required placeholder="https://…">
      <div class="cols"><div><label>Client's Instagram <span class="hint">(for the collab tag)</span></label><input name="instagram" placeholder="@handle"></div><div><label>City</label><input name="city"></div></div>
      <label>What the business does</label><textarea name="about"></textarea>
      <label>Facts you can stand behind <span class="hint">(one per line: results, features, timeline — only true things)</span></label><textarea name="facts"></textarea>
      <label class="check"><input type="checkbox" name="kit"> Also make a Launch Kit (a reel in the client's own brand for their page)</label>`,
      showcase: `
      <div class="note">Showcase posts are framed as <b>website inspiration</b> (“you can have a website like this”). The engine blocks any wording that says or implies we built it.</div>
      <label>Site name</label><input name="name" required placeholder="Delta Cafés">
      <label>Website URL</label><input name="url" required placeholder="https://…">
      <label>Why it's impressive <span class="hint">(what a business owner should notice)</span></label><textarea name="about"></textarea>
      <label>Design credit <span class="hint">(optional: studio/designer, if known)</span></label><input name="credit">`,
      insight: `
      <label>Topic</label><input name="name" required placeholder="This week in web & AI" value="${esc(params.get("topic") || "")}">
      <label>Angle / notes <span class="hint">(optional)</span></label><textarea name="about"></textarea>
      <label class="check"><input type="checkbox" name="news" checked> News post: Claude searches this week's stories and lists sources (API mode)</label>`,
      promo: `
      <label>Festival or occasion</label><select name="festival"><option value="">No festival (general offer)</option>${events.map((e) => `<option value="${e.id}" ${e.id === params.get("festival") ? "selected" : ""}>${esc(e.name)} — ${fmtDate(e.date)}</option>`).join("")}</select>
      <label>Look</label><select name="theme"><option value="">Match the festival</option>${Object.keys(cal.themes).map((t) => `<option>${t}</option>`).join("")}</select>
      <label>Offer name</label><input name="name" required placeholder="Diwali Website Offer">
      <div class="f4"><div><label>Price (₹)</label><input name="price" required placeholder="24,999"></div><div><label>Usual price <span class="hint">(optional)</span></label><input name="original" placeholder="34,999"></div><div><label>Price note</label><input name="note" value="+ GST"></div><div><label>DM keyword</label><input name="keyword" placeholder="DIWALI"></div></div>
      <label class="check"><input type="checkbox" name="original_is_real"> The usual price is what I really charge (required to show it struck through)</label>
      <label>Offer ends</label><input type="date" name="ends" required min="${today}">
      <label>What's included <span class="hint">(one per line)</span></label><textarea name="includes" placeholder="5-page custom website\nMobile-first design\nWhatsApp chat button"></textarea>
      <label>Terms <span class="hint">(shown in captions and the landing page)</span></label><input name="terms" required placeholder="For new projects booked by 8 Nov. Domain & hosting extra.">
      <div class="f4"><div><label>Slots total <span class="hint">(optional)</span></label><input name="slots_total" type="number" min="1"></div><div><label>Slots left</label><input name="slots_left" type="number" min="0"></div></div>
      <label class="check"><input type="checkbox" name="slots_are_real"> The slot numbers are real</label>
      <p class="small muted">The Studio builds the reel, short cut, covers, carousel, countdown stories and captions from this. Add a landing page from the package page.</p>`,
      audit: `
      <div class="note">Private: the video is for sending to the prospect on WhatsApp. It is never posted.</div>
      <label>Business name</label><input name="name" required placeholder="Sharma Sweets">
      <label>Their website</label><input name="url" required placeholder="https://…">`,
      testimonial: `
      <label>Client name</label><input name="name" required>
      <label>Role / business</label><input name="role" placeholder="Founder, Blissfull Vastu">
      <label>Video of the client <span class="hint">(mp4/mov, filmed vertically)</span></label><input type="file" name="video" accept="video/*" required>
      <label>Their words <span class="hint">(exactly as said)</span></label><textarea name="quote"></textarea>
      <label>Short quote for the hook</label><input name="quote_short">
      <label>Clip length in seconds</label><input name="duration" type="number" value="15" min="5" max="60">
      <label class="check"><input type="checkbox" name="consent" required> The client has given permission to post this</label>`,
      breaking: `
      <div class="note">Paste the link to the real post (X, Threads, LinkedIn, Instagram) or news article. The Studio captures it, credits it and builds a 15–20 s reel.</div>
      <label>Link</label><input name="url" required placeholder="https://x.com/…/status/…" value="${esc(params.get("url") || "")}">
      <label>Headline <span class="hint">(optional; taken from the post if empty)</span></label><input name="headline" value="${esc(params.get("title") || "")}" placeholder="ChatGPT now locks private chats">
      <label>What it means for a business owner <span class="hint">(one sentence, the takeaway)</span></label><textarea name="take" required placeholder="Lock chats that hold client or payment details if anyone else uses your laptop."></textarea>
      <label class="check"><input type="checkbox" name="voice" ${STATE?.ready?.voice ? "checked" : ""}> Add a voice-over (${STATE?.ready?.voice ? "uses your voice setting" : "set a voice in Settings first, or the free offline voice is used"})</label>`,
      talk: `
      <label>Title</label><input name="name" required placeholder="Why your website loses customers">
      <label>Your video <span class="hint">(vertical, filmed on your phone, up to ~90 s)</span></label><input type="file" name="video" accept="video/*" required>
      <label>Hook text over the first seconds <span class="hint">(one per line; *word* = red)</span></label><textarea name="hook" placeholder="Your website is\n*losing you customers.*"></textarea>
      <label>Ending</label><input name="cta" value="Follow for more">
      <p class="small muted">Captions come from your speech automatically. Real posts you grab in the project appear as cut-aways.</p>` }[kind];
    f.innerHTML = fx + `<div class="row" style="margin-top:20px"><button class="btn red" type="submit">Create</button><span class="small muted">${kind === "client" || kind === "showcase" ? "The Studio captures the website next (1–3 min)." : kind === "breaking" ? "About 1 minute, then render." : ""}</span></div>`;
    const fest = $("[name=festival]", f);
    if (fest) {
      const fill = () => {
        const e = cal.events.find((x) => x.id === fest.value); if (!e) return;
        const n = $("[name=name]", f), k = $("[name=keyword]", f), en = $("[name=ends]", f);
        if (!n.value || n.dataset.auto) { n.value = `${e.name} Website Offer`; n.dataset.auto = 1; }
        if (!k.value || k.dataset.auto) { k.value = e.name.split(/\s+/)[0].toUpperCase().replace(/[^A-Z]/g, ""); k.dataset.auto = 1; }
        if (!en.value || en.dataset.auto) { en.value = e.date; en.dataset.auto = 1; }
      };
      fest.onchange = fill; fill();
    }
  }
  draw();
  f.onsubmit = async (ev) => {
    ev.preventDefault();
    const v = Object.fromEntries(new FormData(f)); const bool = (n) => !!$(`[name=${n}]`, f)?.checked;
    const lines = (s) => (s || "").split("\n").map((x) => x.trim()).filter(Boolean);
    const body = { kind, name: v.name, url: v.url || "", about: v.about || "", facts: lines(v.facts), instagram: v.instagram, city: v.city, credit: v.credit, kit: bool("kit"), news: bool("news") };
    let video = null;
    if (kind === "promo") body.offer = { name: v.name, price: v.price, original: v.original || null, original_is_real: bool("original_is_real"), ends: v.ends, terms: v.terms, festival: v.festival, theme: v.theme || null,
      includes: lines(v.includes), note: v.note, keyword: v.keyword || "OFFER", slots_total: v.slots_total ? +v.slots_total : null, slots_left: v.slots_left !== "" && v.slots_left != null ? +v.slots_left : null, slots_are_real: bool("slots_are_real") };
    if (kind === "testimonial") {
      video = $("[name=video]", f).files[0];
      const ext = (video?.name.split(".").pop() || "mp4").toLowerCase();
      body.testimonial = { name: v.name, role: v.role, quote: v.quote, quote_short: v.quote_short, duration: +v.duration || 15, consent: bool("consent"), video: `assets/testimonial.${ext}` };
    }
    const btn = $("button[type=submit]", f); btn.disabled = true;
    if (kind === "breaking") {
      try { const r = await api("/api/breaking", { json: { url: v.url, take: v.take, headline: v.headline, voice: bool("voice") } }); watch(r.job, refreshIf(`#/p/${r.slug}`)); location.hash = `#/p/${r.slug}`; }
      finally { btn.disabled = false; } return;
    }
    if (kind === "talk") {
      video = $("[name=video]", f).files[0]; const ext = (video?.name.split(".").pop() || "mp4").toLowerCase();
      body.talk = { video: `assets/talk.${ext}`, hook: lines(v.hook).length ? lines(v.hook) : null, cta: v.cta };
    }
    try {
      const r = await api("/api/projects", { json: body });
      if (video) {
        const fd = new FormData(); fd.append("file", video);
        await api(`/api/projects/${r.slug}/upload?dest=assets&rename=${encodeURIComponent((body.testimonial || body.talk).video.split("/")[1])}`, { method: "POST", body: fd });
        await startJob({ action: "template", slug: r.slug }, refreshIf(`#/p/${r.slug}`));
      }
      if (r.job) watch(r.job, refreshIf(`#/p/${r.slug}`));
      location.hash = `#/p/${r.slug}`;
    } finally { btn.disabled = false; }
  };
}

/* ------------------------------------------------------------------ project */
let PROJ = null;
async function projectView(slug, tab = "overview", q = "") {
  PROJ = await api(`/api/projects/${slug}`);
  const s = PROJ.summary; const pj = PROJ.files["project.json"];
  const tabs = [["overview", "Overview"], ["plan", "Plan"], ["edit", "Edit & preview"], ["render", "Render"], ["publish", s.private ? "Package" : "Package & post"]];
  VIEW.innerHTML = `<a class="crumb" href="#/">← Home</a>
    <div class="head"><div><h1>${esc(s.name)}</h1><p>${badge(s.kind)} ${s.url ? `<a href="${esc(s.url)}" target="_blank" class="small">${esc(s.url)}</a>` : ""}${s.private ? ` <span class="badge private">private</span>` : ""}</p></div></div>
    <div class="tabs">${tabs.map(([k, l]) => `<a href="#/p/${slug}/${k}" class="${k === tab ? "on" : ""}">${l}</a>`).join("")}</div><div id="tab"></div>`;
  const T = $("#tab");
  ({ overview: tabOverview, plan: tabPlan, edit: tabEdit, render: tabRender, publish: tabPublish }[tab] || tabOverview)(T, slug, pj, new URLSearchParams(q));
}
const projHash = (slug, tab) => `#/p/${slug}/${tab}`;
const P = (slug, f) => `/files/projects/${slug}/${f}`;

function nextStep(s, slug) {
  const k = s.kind;
  if (s.stage === "new") return k === "insight" ? `Next: <a href="${projHash(slug, "plan")}">plan it with Claude</a>.` : k === "testimonial" ? `Building the storyboard… if nothing happens, use <a href="${projHash(slug, "plan")}">Plan → Build from template</a>.` : "Capturing the website… watch the job panel.";
  if (s.stage === "captured") return `Next: <a href="${projHash(slug, "plan")}">plan the content</a> (Claude in chat or via API).`;
  if (s.stage === "planned") return `Next: <a href="${projHash(slug, "edit")}">preview and tweak</a>, then <a href="${projHash(slug, "render")}">render</a>.`;
  return s.private ? `Rendered. <a href="${projHash(slug, "publish")}">Package it</a> to get the video and WhatsApp message.` : `Rendered. <a href="${projHash(slug, "publish")}">Package it</a>, approve and post.`;
}

function tabOverview(T, slug, pj) {
  const s = PROJ.summary; const caps = PROJ.captures; const a = PROJ.audit; const o = pj.offer;
  T.innerHTML = `<div class="note green">${nextStep(s, slug)}</div>
  ${a ? `<section class="card"><div class="spread"><h3>Website audit</h3><span class="stat">${a.score}/100</span></div><table>${(a.findings || []).map((f) => `<tr><td><span class="badge ${f.severity === "high" ? "failed" : "review"}">${esc(f.severity)}</span></td><td><b>${esc(f.title)}</b><div class="small muted">${esc(f.fix || "")}</div></td></tr>`).join("")}</table></section>` : ""}
  ${o ? `<section class="card"><h3>Offer</h3><p>${esc(o.name)} · <b>${esc(o.currency || "₹")}${esc(o.price)}</b>${o.original ? ` <s class="muted">${esc(o.currency || "₹")}${esc(o.original)}</s>` : ""} · ends ${fmtDate(o.ends)}</p><p class="small muted">${esc(o.terms || "")}</p><p class="small">Change the offer in <a href="${projHash(slug, "edit")}?file=project.json">Edit → project.json</a>, then <a href="${projHash(slug, "plan")}">rebuild from template</a>.</p></section>` : ""}
  <section><div class="spread"><h2>Captures</h2><div class="row">
    ${s.url ? `<button class="btn sm ghost" id="recap">Capture again</button>` : ""}
    ${s.kind === "client" ? `<button class="btn sm ghost" id="before">Capture old site (before/after)</button>` : ""}</div></div>
    ${caps.length ? `<div class="gallery">${caps.filter((c) => !c.startsWith("sheet-")).slice(0, 48).map((c) => `<img loading="lazy" src="${P(slug, "captures/" + c)}" title="${c}">`).join("")}</div>` : `<div class="empty">No captures yet.</div>`}
  </section>
  <section class="card"><h3>Add a real post or article</h3><p class="small muted">Paste a link to a post on X, Threads, Instagram, LinkedIn or YouTube, or a news article. The Studio captures it as an image with its author and date, adds it to the sources, and Claude can show it with the <code>post</code> scene.</p>
    <div class="row"><input id="gurl" placeholder="https://x.com/…/status/…" style="flex:1;min-width:240px"><button class="btn sm" id="gbtn">Grab</button></div>
    ${(PROJ.grabbed || []).length ? `<div class="gallery wide" style="margin-top:12px">${PROJ.grabbed.map((m) => `<figure style="margin:0"><img src="${P(slug, m.file)}" title="${esc(m.url)}" style="aspect-ratio:auto;object-fit:contain;background:#fff"><figcaption class="small muted">${esc(m.credit)}${m.date ? " · " + esc(m.date) : ""}</figcaption></figure>`).join("")}</div>` : ""}</section>
  <section><div class="spread"><h2>Assets</h2><label class="btn sm ghost" style="margin:0">Upload<input type="file" id="up" multiple hidden></label></div>
    <p class="small muted" style="margin-top:-6px">Logos, photos, client videos. Use them in scenes as <code>assets/&lt;file&gt;</code>.</p>
    ${PROJ.assets.length ? `<div class="gallery wide">${PROJ.assets.map((f) => /\.(mp4|mov|webm)$/i.test(f) ? `<video src="${P(slug, "assets/" + f)}" style="width:100%;border-radius:8px" muted controls></video>` : `<img loading="lazy" src="${P(slug, "assets/" + f)}" title="${esc(f)}">`).join("")}</div>` : ""}
  </section>
  <section class="card"><h3>Facts</h3><p class="small muted">Only true things: results, features, timeline. Claude uses only these and what it sees in the captures.</p>
    <textarea id="facts" rows="5">${esc((pj.facts || []).join("\n"))}</textarea><div class="row" style="margin-top:10px"><button class="btn sm" id="sf">Save facts</button></div></section>
  <section><button class="btn sm ghost" id="del" style="color:var(--bad);border-color:var(--bad)">Delete project</button> <span class="small muted">Moves it to the trash folder.</span></section>`;
  const re = refreshIf(`#/p/${slug}`);
  $("#recap") && ($("#recap").onclick = () => {
    const url = prompt("Website URL to capture", s.url); if (!url) return;
    const click = prompt("Does the site open on an intro screen? Type the button text to press first (e.g. ENTER).\nLeave empty to detect it automatically.", (pj.capture?.click || []).join(", "));
    if (click === null) return;
    startJob({ action: "capture", slug, url, click: click.trim(), wait: click.trim() ? 8000 : 0 }, re);
  });
  $("#before") && ($("#before").onclick = () => { const url = prompt("Old website URL (captured as before-*)"); if (url) startJob({ action: "capture", slug, url, prefix: "before-" }, re); });
  $("#gbtn").onclick = () => { const url = $("#gurl").value.trim(); if (!/^https?:\/\//.test(url)) return toast("Paste a full link starting with https://", true); startJob({ action: "grab", slug, url }, re); $("#gurl").value = ""; };
  $("#up").onchange = async (e) => { for (const file of e.target.files) { const fd = new FormData(); fd.append("file", file); await api(`/api/projects/${slug}/upload?dest=assets`, { method: "POST", body: fd }); } toast("Uploaded"); route(); };
  $("#sf").onclick = async () => { const p = clone(pj); p.facts = $("#facts").value.split("\n").map((x) => x.trim()).filter(Boolean); await api(`/api/projects/${slug}/file/project.json`, { method: "PUT", json: p }); toast("Facts saved"); };
  $("#del").onclick = async () => { if (confirm(`Delete ${s.name}? It moves to the trash folder.`)) { await api(`/api/projects/${slug}`, { method: "DELETE" }); location.hash = "#/"; } };
}

function tabPlan(T, slug, pj) {
  const s = PROJ.summary; const k = s.kind;
  const hasTpl = ["promo", "audit", "testimonial"].includes(k) || (k === "client" && (pj.kit || PROJ.captures.some((c) => c.startsWith("before-"))));
  const ready = STATE?.ready?.claude;
  T.innerHTML = `
  ${k === "showcase" ? `<div class="note">Showcase rule: frame it as inspiration (“you can have a website like this”). Never say or imply we built it — the check blocks it.</div>` : ""}
  ${s.files.length ? `<div class="note green">Current files: ${s.files.map((f) => `<code>${f}</code>`).join(", ")}. Planning again replaces them (old versions are kept in build/history).</div>` : ""}
  <div class="cols">
  ${hasTpl ? `<div class="card" style="grid-column:1/-1"><h3>Build from template</h3><p class="small muted">${k === "promo" ? "Offer reel, short cut, covers, carousel, countdown stories and captions from the offer details." : k === "audit" ? "Private audit video from the findings." : k === "testimonial" ? "Testimonial reel from the client's video." : pj.kit ? "Launch Kit reel in the client's brand." : "Before/after reel from the old and new captures."} Then polish with Claude below if you like.</p>
    <button class="btn red" id="tpl">Build from template</button></div>` : ""}
  <div class="card"><h3>A · Claude in chat <span class="badge">uses your Claude plan</span></h3>
    <ol class="small" style="padding-left:18px">
      <li>Create the bundle and download it.</li>
      <li>Open a new chat at claude.ai, attach the zip and say <i>“Plan this with the oddlambda-social skill.”</i> (PROMPT.md inside says the rest.)</li>
      <li>Download the zip Claude sends back and import it here.</li></ol>
    <div class="row"><button class="btn" id="bun">1 · Create bundle</button>${PROJ.bundle ? `<a class="btn ghost" href="/api/projects/${slug}/bundle-file">Download bundle</a>` : ""}</div>
    <label>3 · Import Claude's files <span class="hint">(.zip or .json)</span></label><input type="file" id="imp" multiple accept=".zip,.json">
  </div>
  <div class="card"><h3>B · Claude API <span class="badge">automatic · billed per use</span></h3>
    ${ready ? "" : `<div class="note">Add your Anthropic API key in <a href="#/settings">Settings</a> first.</div>`}
    <p class="small muted">Claude reads the captures, writes every storyboard and caption, then checks the result and revises${k === "insight" && pj.news !== false ? ", after searching this week's news" : ""}.</p>
    <label>Your brief <span class="hint">(optional: angle, what to highlight, tone)</span></label><textarea id="brief" placeholder="Focus on the booking flow; playful tone."></textarea>
    <div class="row" style="margin-top:10px"><label class="small" style="margin:0">Revision rounds</label><select id="rounds" style="width:80px"><option>1</option><option selected>2</option><option>3</option></select>
    <button class="btn red" id="ai" ${ready ? "" : "disabled"}>Plan with Claude</button></div>
  </div></div>`;
  const re = refreshIf(`#/p/${slug}`);
  $("#tpl") && ($("#tpl").onclick = () => { if (!s.files.length || confirm("Replace the current storyboards with the template?")) startJob({ action: "template", slug }, () => { location.hash = projHash(slug, "edit"); route(); }); });
  $("#bun").onclick = () => startJob({ action: "bundle", slug }, (j) => { if (j.status === "done") { location.href = `/api/projects/${slug}/bundle-file`; re(); } });
  $("#imp").onchange = async (e) => {
    const fd = new FormData(); for (const f of e.target.files) fd.append("files", f);
    const r = await api(`/api/projects/${slug}/import`, { method: "POST", body: fd });
    toast("Imported: " + r.written.join(", ")); location.hash = projHash(slug, "edit");
  };
  $("#ai").onclick = () => startJob({ action: "ai", slug, brief: $("#brief").value, rounds: +$("#rounds").value }, (j) => { if (j.status === "done") location.hash = projHash(slug, "edit"); });
}

/* ---------- storyboard editor */
const SB_FILES = /^(reel(-[a-z0-9-]+)?|covers|carousel|stories)\.json$/;
function tabEdit(T, slug, pj, q) {
  const names = Object.keys(PROJ.files).sort((a, b) => (a === "reel.json" ? -1 : b === "reel.json" ? 1 : a.localeCompare(b)));
  let file = q.get("file") || (names.includes("reel.json") ? "reel.json" : names[0]);
  if (!names.length || (names.length === 1 && names[0] === "project.json" && !q.get("file"))) {
    T.innerHTML = `<div class="empty">No storyboards yet. <a href="${projHash(slug, "plan")}">Plan the content first.</a></div>`; return;
  }
  T.innerHTML = `<div class="row" style="margin-bottom:16px">${names.map((n) => `<a class="btn sm ${n === file ? "" : "ghost"}" href="${projHash(slug, "edit")}?file=${n}">${n.replace(".json", "")}</a>`).join("")}</div><div id="ed"></div>`;
  const E = $("#ed");
  if (SB_FILES.test(file)) storyboardEditor(E, slug, file);
  else jsonFormEditor(E, slug, file);
}

function jsonFormEditor(E, slug, file) {
  const data = clone(PROJ.files[file]);
  E.innerHTML = `<div class="card" style="max-width:900px"><div class="spread"><h3>${file}</h3><span class="small muted" id="sv">Changes save automatically</span></div>
    <p class="small muted">${file === "content.json" ? "Captions, first comment, story texts and hashtags. The package uses these." : "Project details. After changing an offer, rebuild from the template in Plan."}</p><div id="form"></div>
    <details style="margin-top:16px"><summary class="small">Edit as JSON</summary><textarea id="raw" rows="18" class="mono"></textarea><button class="btn sm" id="rawsave" style="margin-top:8px">Save JSON</button></details></div>`;
  const save = debounce(async () => { await api(`/api/projects/${slug}/file/${file}`, { method: "PUT", json: data }); PROJ.files[file] = clone(data); $("#sv").textContent = "Saved " + new Date().toLocaleTimeString(); $("#raw").value = JSON.stringify(data, null, 2); }, 600);
  $("#form").append(form(data, save, 0));
  $("#raw").value = JSON.stringify(data, null, 2);
  $("#rawsave").onclick = async () => { let j; try { j = JSON.parse($("#raw").value); } catch (e) { return toast("Invalid JSON: " + e.message, true); } await api(`/api/projects/${slug}/file/${file}`, { method: "PUT", json: j }); toast("Saved"); route(); };
}

/** Generic recursive form for JSON objects: strings, numbers, booleans, string lists, nested objects. */
function form(obj, onChange, depth, skip = []) {
  const wrap = document.createElement("div"); wrap.className = depth ? "nest" : "";
  for (const key of Object.keys(obj)) {
    if (skip.includes(key)) continue;
    wrap.append(field(obj, key, onChange, depth));
  }
  return wrap;
}
function field(obj, key, onChange, depth) {
  const v = obj[key]; const d = document.createElement("div"); d.className = "fld";
  const lab = (hint = "") => `<label>${esc(key)} ${hint ? `<span class="hint">${hint}</span>` : ""}</label>`;
  const isStrList = Array.isArray(v) && v.length > 0 && v.every((x) => typeof x === "string");
  if (typeof v === "string" || v === null) {
    const long = (v || "").length > 70 || (v || "").includes("\n");
    d.innerHTML = lab() + (long ? `<textarea rows="${Math.min(10, 2 + (v || "").split("\n").length)}"></textarea>` : `<input>`);
    const inp = d.lastElementChild; inp.value = v ?? ""; inp.oninput = () => { obj[key] = inp.value === "" && v === null ? null : inp.value; onChange(); };
  } else if (typeof v === "number") {
    d.innerHTML = lab() + `<input type="number" step="any">`; const inp = d.lastElementChild; inp.value = v; inp.oninput = () => { if (inp.value !== "") { obj[key] = +inp.value; onChange(); } };
  } else if (typeof v === "boolean") {
    d.innerHTML = `<label class="check"><input type="checkbox" ${v ? "checked" : ""}> ${esc(key)}</label>`; $("input", d).onchange = (e) => { obj[key] = e.target.checked; onChange(); };
  } else if (isStrList || (Array.isArray(v) && v.length === 0 && /lines|items|includes|tags|facts|hashtags|story|texts|chips/i.test(key))) {
    d.innerHTML = lab("one per line") + `<textarea rows="${Math.min(10, v.length + 1)}"></textarea>`; const inp = d.lastElementChild; inp.value = v.join("\n");
    inp.oninput = () => { obj[key] = inp.value.split("\n").filter((x, i, a) => x.trim() || i < a.length - 1).map((x) => x.replace(/\s+$/, "")).filter((x) => x !== ""); onChange(); };
  } else if (v && typeof v === "object" && !Array.isArray(v) && depth < 3) {
    const det = document.createElement("details"); det.open = depth < 1 && Object.keys(v).length < 8; det.innerHTML = `<summary><b class="small">${esc(key)}</b></summary>`;
    det.append(form(v, onChange, depth + 1)); d.append(det);
  } else {
    d.innerHTML = lab("JSON") + `<textarea class="mono" rows="${Math.min(12, JSON.stringify(v, null, 1).split("\n").length + 1)}"></textarea>`; const inp = d.lastElementChild; inp.value = JSON.stringify(v, null, 1);
    inp.oninput = () => { try { obj[key] = JSON.parse(inp.value); inp.style.borderColor = ""; onChange(); } catch { inp.style.borderColor = "var(--bad)"; } };
  }
  return d;
}

/** Record from the microphone in the browser and upload to the project's assets. */
let REC = null;
async function recordVoice(btn, slug, name, done) {
  if (REC) { REC.stop(); return; }
  let stream; try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch { return toast("Allow the microphone in your browser to record", true); }
  const rec = new MediaRecorder(stream); const chunks = []; REC = rec;
  rec.ondataavailable = (e) => chunks.push(e.data);
  rec.onstop = async () => {
    stream.getTracks().forEach((t) => t.stop()); REC = null; btn.textContent = "🎙 Record my voice";
    const fd = new FormData(); fd.append("file", new Blob(chunks, { type: rec.mimeType || "audio/webm" }), name + ".webm");
    const r = await api(`/api/projects/${slug}/upload?dest=assets&rename=${encodeURIComponent(name + ".webm")}`, { method: "POST", body: fd });
    toast("Recording saved"); done(r.path);
  };
  rec.start(); btn.textContent = "■ Stop recording";
}

let PREVIEW = null;
function stopPreview() { if (PREVIEW) { PREVIEW.playing = false; PREVIEW = null; } }

function storyboardEditor(E, slug, file) {
  const sb = clone(PROJ.files[file]);
  let item = 0; let sel = -1;
  // where the scene list lives in each file type
  const listOf = () => file === "carousel.json" ? (sb.slides || (sb.slides = []))
    : file === "covers.json" ? (sb.items || []).map((it) => it.scene)
    : file === "stories.json" ? ((sb.items[item] || {}).scenes || [])
    : (sb.scenes || (sb.scenes = []));
  const qaKey = file.replace(".json", "");
  const qa = PROJ.qa[qaKey];
  E.innerHTML = `<div class="editor"><div>
      <div class="spread" style="margin-bottom:12px"><div class="row">
        ${file === "stories.json" ? `<select id="itm" style="width:auto">${sb.items.map((it, i) => `<option value="${i}">${esc(it.name)}${it.still ? " (still)" : ""}</option>`).join("")}</select>` : ""}
        <span class="small muted" id="sv">Changes save automatically and update the preview</span></div>
        <div class="row">${/^reel/.test(file) ? `<button class="btn sm ghost" id="chk">Run check</button>` : ""}<button class="btn sm ghost" id="revert">Revert</button></div></div>
      ${qa ? `<div class="card" style="margin-bottom:14px"><div class="spread"><b>Last check</b><span class="small muted">${qa.errors.length} errors · ${qa.warnings.length} warnings</span></div>
        <ul class="qa small">${qa.errors.map((x) => `<li class="e">${esc(typeof x === "string" ? x : JSON.stringify(x))}</li>`).join("")}${qa.warnings.map((x) => `<li class="w">${esc(typeof x === "string" ? x : JSON.stringify(x))}</li>`).join("")}</ul>
        ${(qa.sheets || []).length ? `<details><summary class="small">Contact sheet (final frame of every scene)</summary><div class="gallery wide" style="grid-template-columns:1fr;margin-top:8px">${qa.sheets.map((sh) => `<img src="${P(slug, `build/qa/${qaKey}/` + sh.split(/[\\/]/).pop())}?${Date.now()}" style="aspect-ratio:auto">`).join("")}</div></details>` : ""}</div>` : ""}
      <details class="card" style="margin-bottom:14px"><summary><b>Storyboard settings</b> <span class="small muted">music, tempo, palette, captions meta</span></summary><div id="sbset"></div></details>
      ${/^reel/.test(file) ? `<details class="card" style="margin-bottom:14px" ${sb.voice || (sb.scenes || []).some((x) => x.vo || x.voFile) ? "open" : ""}><summary><b>Voice-over & captions</b> <span class="small muted">${(sb.scenes || []).filter((x) => x.vo || x.voFile).length} scenes voiced</span></summary>
        <p class="small muted">Write the spoken line in each scene (open a scene → Voice-over line), or record your own. Ask Claude for "a voice-over script" and it fills these in.</p>
        <div class="row"><select id="vprov" style="width:auto"><option value="">Voice from Settings</option><option value="google">Google</option><option value="azure">Azure</option><option value="elevenlabs">ElevenLabs</option><option value="kokoro">Free offline</option><option value="none">No voice</option></select>
        <input id="vname" placeholder="Voice name (empty = Settings)" style="width:240px" value="${esc((sb.voice || {}).voice || "")}"><button class="btn sm" id="vgen">Generate & listen</button></div>
        <audio id="vaudio" controls style="width:100%;margin-top:10px;display:none"></audio>
        <label class="check"><input type="checkbox" id="vsubs" ${(sb.subs ?? (sb.scenes || []).some((x) => x.vo || x.voFile)) ? "checked" : ""}> Word-by-word captions on screen</label></details>
      <details class="card" style="margin-bottom:14px" ${(sb.hooks || []).length ? "open" : ""}><summary><b>Hook test</b> <span class="small muted">${(sb.hooks || []).length ? (sb.hooks.length + 1) + " openings" : "try 2–3 openings"}</span></summary>
        <p class="small muted">Each extra opening is rendered as its own version and posted as an Instagram Trial Reel (shown to non-followers first). Instagram shares the best one with your followers; Results shows the winner.</p>
        <div id="hooklist"></div><button class="btn sm ghost" id="addhook">+ Add another opening (copy of scene 1)</button></details>` : ""}
      <div id="scenes"></div>
      <div class="card row"><select id="newtype" style="width:auto"></select><button class="btn sm" id="add">+ Add scene</button><span class="small muted">Scene reference: docs/SCENES.md</span></div>
    </div>
    <div class="preview"><div class="stagebox"><div class="stagewrap" id="sw"></div>
      <div class="scrub"><button id="play">▶</button><input type="range" id="t" min="0" max="1" step="0.01" value="0"><span id="tt" class="mono">0.0s</span></div>
      <div class="small" style="color:#999" id="pinfo">Loading preview…</div></div></div></div>`;
  const save = debounce(async () => {
    await api(`/api/projects/${slug}/file/${file}`, { method: "PUT", json: sb }); PROJ.files[file] = clone(sb);
    $("#sv").textContent = "Saved " + new Date().toLocaleTimeString(); reload();
  }, 700);
  const changed = () => { $("#sv").textContent = "Saving…"; save(); };
  const settings = {}; for (const k of Object.keys(sb)) if (!["scenes", "slides", "items"].includes(k)) settings[k] = sb[k];
  const setForm = () => { $("#sbset").innerHTML = ""; $("#sbset").append(form(settings, () => { Object.assign(sb, settings); changed(); }, 1)); };
  setForm();
  if ($("#vprov")) {
    $("#vprov").value = (sb.voice || {}).provider || "";
    const vsync = () => { const pv = $("#vprov").value, vn = $("#vname").value.trim(); if (!pv && !vn) delete sb.voice; else sb.voice = Object.assign({}, sb.voice || {}, pv ? { provider: pv } : {}, { voice: vn || undefined }); if (sb.voice && !sb.voice.provider) delete sb.voice.provider; changed(); };
    $("#vprov").onchange = vsync; $("#vname").onchange = vsync;
    $("#vsubs").onchange = (e) => { sb.subs = e.target.checked; changed(); };
    $("#vgen").onclick = () => startJob({ action: "voice", slug, file }, (j) => { if (j.status === "done") { const a = $("#vaudio"); if (a) { a.src = P(slug, `build/vo/preview-${file.replace(".json", "")}.wav`) + "?" + Date.now(); a.style.display = "block"; a.play().catch(() => 0); } reload(); } });
    const drawHooks = () => {
      $("#hooklist").innerHTML = "";
      (sb.hooks || []).forEach((hk, k) => {
        const d = document.createElement("div"); d.className = "card"; d.style.margin = "8px 0";
        d.innerHTML = `<div class="spread"><b>Opening ${"BCD"[k]}</b><button class="icon" title="Remove">✕</button></div>`;
        d.append(form(hk, changed, 1, ["beats", "in", "voWords"]));
        $("button", d).onclick = () => { sb.hooks.splice(k, 1); if (!sb.hooks.length) delete sb.hooks; drawHooks(); changed(); };
        $("#hooklist").append(d);
      });
    };
    $("#addhook").onclick = () => { if ((sb.hooks || []).length >= 3) return toast("Up to 3 extra openings", true); sb.hooks = [...(sb.hooks || []), clone((sb.scenes || [])[0] || {})]; drawHooks(); changed(); };
    drawHooks();
  }
  $("#itm") && ($("#itm").onchange = (e) => { item = +e.target.value; sel = -1; draw(); reload(); });
  $("#revert").onclick = async () => { if (!confirm("Undo every change made since you opened this file?")) return; await api(`/api/projects/${slug}/file/${file}`, { method: "PUT", json: PROJ.files[file] = clone(ORIG) }); route(); };
  const ORIG = clone(PROJ.files[file]);
  $("#chk") && ($("#chk").onclick = () => startJob({ action: "check", slug, file }, () => { if (location.hash.includes(`file=${file}`) || (file === "reel.json" && location.hash.endsWith("/edit"))) route(); }));

  /* --- preview iframe */
  const sw = $("#sw"); let info = null; let W = 1080, H = 1920; let tNow = 0;
  const PW = 376;
  PREVIEW = { playing: false };
  const myPreview = PREVIEW;
  async function reload() {
    const params = file === "covers.json" || file === "stories.json" ? `?item=${file === "covers.json" ? Math.max(0, sel) : item}` : "";
    let r; try { r = await api(`/api/projects/${slug}/resolved/${file}${params}`); } catch { return; }
    [W, H] = r.sb.size || [1080, 1920]; const sc = PW / W;
    sw.style.width = PW + "px"; sw.style.height = Math.round(H * sc) + "px";
    const fr = document.createElement("iframe"); fr.width = W; fr.height = H; fr.style.width = W + "px"; fr.style.height = H + "px"; fr.style.transform = `scale(${sc})`;
    fr.src = "/runtime/stage.html?" + Date.now();
    fr.onload = async () => {
      const win = fr.contentWindow; const errs = [];
      win.addEventListener("error", (e) => errs.push(e.message));
      try {
        info = await win.OLR.boot(r.sb, { base: r.base, brandBase: r.brandBase });
        await win.document.fonts.ready;
        $$("iframe", sw).forEach((x) => x !== fr && x.remove());
        fillTypes(win);
        $("#t").max = info.total; tNow = Math.min(tNow, info.total - 0.01);
        if (sel >= 0 && file !== "covers.json" && info.settle[sel] != null && !myPreview.playing) tNow = info.settle[sel];
        await (win.seekAsync || win.seek)(tNow); show();
        $("#pinfo").textContent = `${info.total.toFixed(1)}s · ${info.times.length} scenes · ${W}×${H}` + (errs.length ? ` · error: ${errs[0]}` : "");
      } catch (e) { $("#pinfo").textContent = "Preview error: " + e.message; }
    };
    sw.append(fr);
  }
  const win = () => $$("iframe", sw).pop()?.contentWindow;
  function show() { $("#t").value = tNow; $("#tt").textContent = tNow.toFixed(1) + "s"; }
  $("#t").oninput = (e) => { tNow = +e.target.value; (win()?.seekAsync || win()?.seek)?.(tNow); show(); };
  $("#play").onclick = () => {
    if (!info) return; myPreview.playing = !myPreview.playing; $("#play").textContent = myPreview.playing ? "❚❚" : "▶";
    let last = performance.now();
    const step = (now) => {
      if (!myPreview.playing || PREVIEW !== myPreview) return;
      tNow += (now - last) / 1000; last = now; if (tNow >= info.total) tNow = 0;
      win()?.seek?.(tNow); show(); requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  let typesFilled = false;
  function fillTypes(w) {
    if (typesFilled) return; typesFilled = true;
    const types = Object.keys(w.OLR.scenes).sort(); const tx = Object.keys(w.OLR.transitions).sort();
    $("#newtype").innerHTML = types.map((t) => `<option>${t}</option>`).join("");
    E.dataset.types = JSON.stringify(types); E.dataset.tx = JSON.stringify(tx); draw();
  }

  /* --- scene list */
  function summary(sc) { return [sc.kicker, ...(Array.isArray(sc.lines) ? sc.lines : []), sc.title, sc.text, sc.quote].filter(Boolean).join(" ").replace(/[*^~_]/g, "").slice(0, 90); }
  function draw() {
    const list = listOf(); const types = JSON.parse(E.dataset.types || "[]"); const tx = JSON.parse(E.dataset.tx || "[]");
    const box = $("#scenes"); box.innerHTML = "";
    if (file === "stories.json" && sb.items[item]?.still) box.innerHTML = `<div class="note small">This story is a still image: the last scene's final frame is used.</div>`;
    list.forEach((sc, i) => {
      const d = document.createElement("div"); d.className = "scene" + (i === sel ? " sel" : "");
      const label = file === "covers.json" ? sb.items[i].name : `${i + 1}`;
      d.innerHTML = `<div class="scene-h"><span class="n">${esc(label)}</span><span class="t">${esc(sc.type)}</span><span class="s">${esc(summary(sc))}</span>
        <button class="icon" data-a="up" title="Move up">↑</button><button class="icon" data-a="down" title="Move down">↓</button><button class="icon" data-a="dup" title="Duplicate">⧉</button><button class="icon" data-a="del" title="Delete">✕</button></div>`;
      if (i === sel) {
        const b = document.createElement("div"); b.className = "scene-b";
        const hasBeats = file !== "covers.json" && file !== "carousel.json";
        b.innerHTML = `<div class="f4">
          <div><label>type</label><select data-k="type">${(types.length ? types : [sc.type]).map((t) => `<option ${t === sc.type ? "selected" : ""}>${t}</option>`).join("")}</select></div>
          ${hasBeats ? `<div><label>beats <span class="hint">(length)</span></label><input type="number" min="1" step="1" data-k="beats" value="${sc.beats ?? ""}"></div>` : "<div></div>"}
          <div><label>bg</label><input data-k="bg" list="bgs" value="${esc(sc.bg || "")}"><datalist id="bgs"><option>ink</option><option>paper</option><option>accent</option><option>accent2</option></datalist></div>
          ${hasBeats ? `<div><label>in <span class="hint">(transition)</span></label><select data-k="in"><option value="">default</option>${tx.map((t) => `<option ${t === sc.in ? "selected" : ""}>${t}</option>`).join("")}</select></div>` : "<div></div>"}</div>`;
        if (/^reel/.test(file) || file === "stories.json") {
          b.insertAdjacentHTML("beforeend", `<label>Voice-over line <span class="hint">(what's spoken in this scene; the scene stretches to fit)</span></label><textarea data-vo rows="2" placeholder="e.g. Google Meet now translates sixty-three languages, live.">${esc(sc.vo || "")}</textarea>
            <div class="row" style="margin-top:6px"><button class="btn sm ghost" data-rec>🎙 Record my voice</button>${sc.voFile ? `<audio controls src="${P(slug, sc.voFile)}?${Date.now()}" style="height:32px"></audio><button class="icon" data-unrec title="Remove recording">✕</button>` : ""}<span class="small muted">${sc.voFile ? "Your recording is used instead of the AI voice." : ""}</span></div>`);
          $("[data-vo]", b).oninput = (e) => { if (e.target.value.trim()) sc.vo = e.target.value; else delete sc.vo; changed(); };
          $("[data-rec]", b).onclick = (e) => recordVoice(e.target, slug, `vo-${file.replace(".json", "")}-${i + 1}`, (path) => { sc.voFile = path; draw(); changed(); });
          $("[data-unrec]", b) && ($("[data-unrec]", b).onclick = () => { delete sc.voFile; draw(); changed(); });
        }
        b.append(form(sc, changed, 1, ["type", "beats", "bg", "in", "vo", "voFile", "voWords"]));
        const imgs = [...PROJ.captures.map((c) => "captures/" + c), ...PROJ.assets.map((a) => "assets/" + a)];
        b.insertAdjacentHTML("beforeend", `<datalist id="imgs">${imgs.map((x) => `<option>${esc(x)}</option>`).join("")}</datalist>
          <details style="margin-top:12px"><summary class="small">Edit this scene as JSON (to add fields)</summary><textarea class="mono" rows="12">${esc(JSON.stringify(sc, null, 2))}</textarea><button class="btn sm" style="margin-top:6px">Apply</button></details>`);
        $$("input", b).forEach((inp) => { if (/image|src|before|after|video|logo|poster/i.test(inp.previousElementSibling?.textContent || "")) inp.setAttribute("list", "imgs"); });
        $$("[data-k]", b).forEach((inp) => inp.onchange = inp.oninput = () => {
          const k = inp.dataset.k; const v = inp.value;
          if (k === "beats") { if (v) sc.beats = +v; } else if (v === "") delete sc[k]; else sc[k] = v;
          if (k === "type") draw(); changed();
        });
        $("details button", b).onclick = () => { try { const j = JSON.parse($("details textarea", b).value); Object.keys(sc).forEach((k) => delete sc[k]); Object.assign(sc, j); draw(); changed(); } catch (e) { toast("Invalid JSON: " + e.message, true); } };
        d.append(b);
      }
      $(".scene-h", d).onclick = (e) => {
        const a = e.target.closest("[data-a]")?.dataset.a;
        if (!a) { sel = sel === i ? -1 : i; draw(); if (file === "covers.json") reload(); else if (info && sel >= 0) { tNow = info.settle[i]; (win()?.seekAsync || win()?.seek)?.(tNow); show(); } return; }
        const arr = file === "covers.json" ? sb.items : list;
        if (a === "up" && i > 0) { [arr[i - 1], arr[i]] = [arr[i], arr[i - 1]]; sel = i - 1; }
        if (a === "down" && i < arr.length - 1) { [arr[i + 1], arr[i]] = [arr[i], arr[i + 1]]; sel = i + 1; }
        if (a === "dup") { arr.splice(i + 1, 0, clone(arr[i])); if (file === "covers.json") arr[i + 1].name += "-copy"; sel = i + 1; }
        if (a === "del") { if (!confirm("Delete this scene?")) return; arr.splice(i, 1); sel = -1; }
        draw(); changed();
      };
      box.append(d);
    });
  }
  $("#add").onclick = () => {
    const type = $("#newtype").value || "statement";
    const sc = { type, beats: 4, bg: "paper", lines: ["New *scene*"], size: 12 };
    if (file === "carousel.json" || file === "covers.json") delete sc.beats;
    if (file === "covers.json") sb.items.push({ name: "cover-new", size: [1080, 1920], scene: sc });
    else listOf().push(sc);
    sel = listOf().length - 1; draw(); changed();
  };
  draw(); reload();
}

function tabRender(T, slug, pj) {
  const m = PROJ.media; const s = PROJ.summary; const priv = s.private;
  const opts = priv ? [["reel", "Video"]] : [["reel", "Main reel"], ["cuts", "Short cuts (reel-*.json)"], ["hooks", "Hook test versions"], ["covers", "Covers"], ["carousel", "Carousel"], ["stories", "Stories"], ["ads", "4:5 ad version"], ["lang", "Language versions"]];
  const qa = PROJ.qa.reel;
  T.innerHTML = `<div class="card" style="margin-bottom:24px"><h3>Render</h3>
    <div class="row" style="margin:10px 0">${opts.map(([k, l]) => `<label class="check" style="margin:0 14px 0 0"><input type="checkbox" value="${k}" ${["ads", "lang"].includes(k) ? "" : "checked"}> ${l}</label>`).join("")}</div>
    ${priv ? "" : `<div class="row"><label style="margin:0">Languages <span class="hint">(for language versions, e.g. hi)</span></label><input id="lang" style="width:120px" value="${esc((pj.languages || ["hi"]).join(","))}"></div>`}
    <div class="row" style="margin-top:14px"><button class="btn red" id="go">Render</button><span class="small muted">A 25-second reel takes about 3–8 minutes depending on your PC. You can keep working meanwhile.</span></div></div>
  ${qa ? `<div class="note ${qa.errors.length ? "red" : "green"}">Check: ${qa.errors.length} errors, ${qa.warnings.length} warnings. ${qa.errors.length ? `<a href="${projHash(slug, "edit")}">Fix in the editor</a>.` : ""}</div>` : ""}
  ${m.reel ? `<section><h2>Reel</h2><div class="media"><video src="${m.reel}?${Date.now()}" controls playsinline></video>${m.cuts.filter(Boolean).map((c) => `<video src="${c}?${Date.now()}" controls playsinline></video>`).join("")}${m.extras.filter(Boolean).map((c) => `<video src="${c}?${Date.now()}" controls playsinline></video>`).join("")}</div></section>` : `<div class="empty">Nothing rendered yet.</div>`}
  ${(m.hooks || []).length ? `<section><h2>Hook test</h2><div class="media">${m.hooks.map((x) => `<figure style="margin:0"><video src="${x.video}?${Date.now()}" controls playsinline></video><figcaption class="small"><b>${x.variant}</b> · ${esc(x.hook)}</figcaption></figure>`).join("")}</div></section>` : ""}
  ${(m.nomusic || []).length ? `<section><h2>Without music</h2><p class="small muted" style="margin-top:-6px">Post one of these and add a trending sound in the Instagram app (keep it quiet under the voice).</p><div class="media">${m.nomusic.map((x) => `<video src="${x}?${Date.now()}" controls playsinline></video>`).join("")}</div></section>` : ""}
  ${m.covers.length ? `<section><h2>Covers</h2><div class="gallery">${m.covers.filter(Boolean).map((c) => `<img src="${c}?${Date.now()}">`).join("")}</div></section>` : ""}
  ${m.carousel.length ? `<section><h2>Carousel</h2><div class="gallery" style="grid-template-columns:repeat(auto-fill,minmax(170px,1fr))">${m.carousel.filter(Boolean).map((c) => `<img src="${c}?${Date.now()}" style="aspect-ratio:4/5">`).join("")}</div></section>` : ""}
  ${m.stories.length ? `<section><h2>Stories</h2><div class="media">${m.stories.filter(Boolean).map((c) => c.endsWith(".mp4") ? `<video src="${c}" controls playsinline></video>` : `<img src="${c}?${Date.now()}">`).join("")}</div></section>` : ""}
  ${m.reel ? `<a class="btn" href="${projHash(slug, "publish")}">Next: package ${priv ? "" : "& post"} →</a>` : ""}`;
  $("#go").onclick = () => {
    const all = $$("input[type=checkbox]", T); const on = all.filter((c) => c.checked).map((c) => c.value);
    if (!on.length) return toast("Pick at least one output", true);
    const only = on.length === all.length ? "" : on.join(",");
    startJob({ action: "produce", slug, only, lang: on.includes("lang") ? $("#lang")?.value : "" }, refreshIf(`#/p/${slug}/render`));
  };
}

function tabPublish(T, slug) {
  const s = PROJ.summary;
  T.innerHTML = `<div class="card" style="margin-bottom:22px"><h3>Create a package</h3>
    <p class="small muted">${s.private ? "Collects the video and the WhatsApp message to send to the prospect." : "Collects the reel, covers, carousel, stories and captions into one folder, ready for review, approval and posting."} Render first.</p>
    <button class="btn red" id="pk" ${PROJ.media.reel ? "" : "disabled"}>Create package</button></div>
    <h2>Packages</h2>${PROJ.packages.length ? PROJ.packages.slice().reverse().map((n) => `<a class="card link" style="margin-bottom:10px" href="#/pkg/${n}"><b>${esc(n)}</b> <span class="small muted">open →</span></a>`).join("") : `<div class="empty">No packages yet.</div>`}`;
  $("#pk").onclick = () => startJob({ action: "package", slug }, (j) => { if (j.status === "done") api(`/api/projects/${slug}`).then((p) => { const n = p.packages.slice(-1)[0]; if (n) location.hash = `#/pkg/${n}`; }); });
}

/* ------------------------------------------------------------------ package */
async function packageView(name) {
  const [r] = await Promise.all([api(`/api/packages/${name}`), loadState()]);
  const m = r.manifest; const s = r.summary; const base = r.base; const ready = STATE.ready;
  if (m.pack) { PK_FILTER = s.status === "posted" ? "posted" : s.status === "dropped" ? "dropped" : "todo"; location.replace("#/packs"); return; }          // pack posts are managed on their own page
  const priv = m.private; const re = refreshIf(`#/pkg/${name}`);
  const thumb = (i) => (i.kind === "document" && m.files.carousel && m.files.carousel[0].file) || i.cover || (i.video && m.items.find((x) => x.cover)?.cover) || (i.images && i.images[0]) || (i.media && (i.media[0].type === "image" ? i.media[0].file : i.media[0].file.replace(/\.mp4$/, ".jpg"))) || "";
  const txtKey = (i) => ["caption", "description", "message", "text"].find((k) => k in i);
  const pub = m.published || {};
  let wa = "";
  if (priv) { try { wa = await (await fetch(base + "whatsapp-message.txt")).text(); } catch { } }
  VIEW.innerHTML = `<a class="crumb" href="#/p/${m.slug}/publish">← ${esc(m.project)}</a>
  <div class="head"><div><h1>${esc(m.project)}</h1><p>${badge(s.status, s.status)} <span class="small muted">${esc(name)}</span></p></div>
    <div class="row"><a class="btn ghost" href="${base}index.html" target="_blank">Open review page</a></div></div>
  ${priv ? `<div class="cols"><div class="card"><h3>Send to the prospect</h3><p class="small muted">Private: never posted. Send the video on WhatsApp with this message.</p>
      <textarea id="wa" rows="9">${esc(wa)}</textarea><div class="row" style="margin-top:10px"><button class="btn" id="cp">Copy message</button><a class="btn ghost" href="${base}reel.mp4" download>Download video</a></div></div>
      <div class="card"><video src="${base}reel.mp4" controls style="width:100%;max-width:340px;border-radius:12px;display:block;margin:auto"></video></div></div>` : `
  <div class="cols" style="margin-bottom:24px">
    <div class="card"><h3>1 · Approve</h3>
      ${m.approved ? `<p>Approved by <b>${esc(m.approved_by || "")}</b> ${m.approved_at ? "· " + fmtDate(m.approved_at) : ""}</p><button class="btn sm ghost" id="unap">Withdraw approval</button>`
      : `<p class="small muted">Nothing posts until you approve. Editing a caption afterwards asks for approval again.</p><div class="row"><input id="by" placeholder="Your name" style="width:200px" value="${esc(localStorage.getItem("ol-by") || "")}"><button class="btn red" id="ap">Approve</button></div>`}
    </div>
    <div class="card"><h3>2 · Post</h3>
      ${ready.meta ? "" : `<div class="note">Add your Meta details in <a href="#/settings">Settings</a> to post.</div>`}
      ${ready.vercel || m.hosted ? "" : `<div class="note small">Instagram needs the files online: add Cloudflare R2 (or Vercel) in <a href="#/settings">Settings</a> (Facebook works without it).</div>`}
      <p class="small muted">Items with a time post automatically at that time while the Studio is open (or with the GitHub schedule). Items without a time post when you press Post.</p>
      <div class="row" style="margin-bottom:10px"><button class="btn ghost sm" id="best">Suggest best times</button><span class="small muted">Fills in times for posts without one (learns from your results).</span></div>
      <div class="row"><button class="btn ghost sm" id="dry">Dry run</button><button class="btn sm" id="post" ${m.approved && ready.meta ? "" : "disabled"}>Post unscheduled now</button><button class="btn red sm" id="postall" ${m.approved && ready.meta ? "" : "disabled"}>Post everything now</button></div>
      <div class="row" style="margin-top:12px"><button class="btn ghost sm" id="host">${m.hosted ? "Re-upload online" : "Put online"}</button>
        ${m.slug && STATE.projects.find((p) => p.slug === m.slug)?.kind === "promo" ? `<button class="btn ghost sm" id="land">${r.landing ? "Rebuild landing page" : "Build landing page"}</button>` : ""}
        ${r.landing ? `<a class="btn ghost sm" href="${base}landing/index.html" target="_blank">Preview landing</a>` : ""}
        ${m.hosted ? `<a class="small" href="${esc(m.hosted.url || "")}${r.landing ? "/landing/index.html" : "/index.html"}" target="_blank">${esc(m.hosted.url || "")}${r.landing ? "/landing/index.html" : "/index.html"}</a>` : ""}</div>
      ${r.landing && m.hosted ? `<p class="small muted">Put <code>${esc(m.hosted.url)}/landing/index.html?src=ig-bio</code> in your bio. Each link's <code>src</code> shows up in the WhatsApp message.</p>` : ""}
    </div></div>
  <div id="hooktest"></div>
  <h2>Posts</h2><div class="card">${m.items.map((i) => {
    const k = txtKey(i); const p = pub[i.id] || {};
    const sch = (i.schedule || "").slice(0, 16);
    return `<div class="item" data-id="${i.id}"><div class="meta">${thumb(i) ? `<img src="${base}${thumb(i)}" style="width:100%;border-radius:8px;aspect-ratio:${i.kind === "carousel" || i.kind === "photos" ? "4/5" : "9/16"};object-fit:cover">` : ""}
        <b>${esc(i.id)}</b><span class="small muted">${esc(i.platform)} · ${esc(i.kind)}${i.trial ? " · Trial Reel" : ""}</span>${i.hook ? `<span class="small">Opening ${esc(i.hook)}: ${esc(i.hook_text || "")}</span>` : ""}
        ${p.ok ? `<span class="badge posted">posted</span>` : p.error ? `<span class="badge failed" title="${esc(p.error)}">failed</span>` : ""}</div>
      <div>${k ? `<label>${k}</label><textarea data-f="${k}" rows="7">${esc(i[k])}</textarea>` : `<p class="small muted">No caption for this item.</p>`}
        ${p.error ? `<div class="note red small">${esc(p.error)}</div>` : ""}
        <div class="row" style="margin-top:8px"><label style="margin:0">Post at <span class="hint">(India time)</span></label><input type="datetime-local" data-f="schedule" value="${esc(sch)}" style="width:220px">
        ${i.optional ? `<label class="check" style="margin:0"><input type="checkbox" data-f="enabled" ${i.enabled ? "checked" : ""}> Post this one too</label>` : ""}
        <button class="btn sm ghost" data-save>Save</button>${!p.ok ? `<button class="btn sm ghost" data-one ${m.approved && ready.meta ? "" : "disabled"}>Post only this now</button>` : ""}</div></div></div>`;
  }).join("")}</div>
  ${Object.keys(m.results || {}).length ? `<section style="margin-top:24px"><div class="spread"><h2>Results</h2><button class="btn sm ghost" id="ins">Refresh</button></div>${resultsTable({ [name]: m.results })}</section>` : (Object.keys(pub).length ? `<p><button class="btn sm ghost" id="ins">Pull results</button></p>` : "")}
  <details style="margin-top:24px"><summary><b>Review page</b></summary><iframe class="pkgframe" src="${base}index.html"></iframe></details>`}`;
  if (priv) { $("#cp").onclick = () => { navigator.clipboard.writeText($("#wa").value); toast("Copied"); }; return; }
  $("#ap") && ($("#ap").onclick = async () => { const by = $("#by").value.trim(); if (!by) return toast("Type your name", true); localStorage.setItem("ol-by", by); await api(`/api/packages/${name}/approve`, { json: { by } }); toast("Approved"); route(); });
  $("#unap") && ($("#unap").onclick = async () => { await api(`/api/packages/${name}/unapprove`, { method: "POST" }); route(); });
  $("#dry").onclick = () => startJob({ action: "dryrun", package: name });
  $("#best").onclick = async () => { const r2 = await api(`/api/packages/${name}/suggest-times`, { method: "POST" }); toast(Object.keys(r2.plan).length ? `Times set (${r2.learned_from >= 8 ? "learned from your results" : "Indian defaults until 8+ posts have results"})` : "Every post already has a time"); route(); };
  if (m.items.some((i) => i.hook)) api(`/api/packages/${name}/hooks`).then((rows) => {
    const anyData = rows.some((r) => r.views > 0); const win = rows.find((r) => r.winner);
    $("#hooktest").innerHTML = `<section><h2>Hook test</h2><div class="card"><table><tr><th>Opening</th><th>Hook</th><th>Views / reach</th><th></th></tr>${rows.map((r) => `<tr><td><b>${esc(r.variant)}</b></td><td>${esc(r.hook)}</td><td>${r.views || "—"}</td><td>${r.winner ? '<span class="badge approved">winner</span>' : ""}</td></tr>`).join("")}</table>
      <p class="small muted">${anyData ? "Results refresh every 6 hours." : "Numbers appear a few hours after posting (Results → Refresh)."}</p>${win ? `<button class="btn sm" id="learnwin">Save as a lesson for Claude</button>` : ""}</div></section>`;
    $("#learnwin") && ($("#learnwin").onclick = async () => { await api("/api/learn", { json: { line: `Hook test ${new Date().toISOString().slice(0, 10)} (${m.project}): "${win.hook}" won (${win.views}) over ${rows.filter((r) => !r.winner).map((r) => `"${r.hook}" (${r.views})`).join(", ")}. Prefer this hook style.` } }); toast("Saved to LEARNINGS.md"); });
  });
  $("#post").onclick = () => confirm("Post every approved item that has no time set, now?") && startJob({ action: "publish", package: name }, re);
  $("#postall").onclick = () => confirm("Post EVERYTHING now, ignoring the scheduled times?") && startJob({ action: "publish", package: name, now: true }, re);
  $("#host").onclick = () => startJob({ action: "host", package: name }, re);
  $("#land") && ($("#land").onclick = () => startJob({ action: "landing", package: name }, re));
  $("#ins") && ($("#ins").onclick = () => startJob({ action: "insights", package: name }, re));
  $$(".item").forEach((row) => {
    const id = row.dataset.id;
    const collect = () => { const b = {}; $$("[data-f]", row).forEach((x) => { b[x.dataset.f] = x.type === "checkbox" ? x.checked : x.value; }); if ("schedule" in b && b.schedule) b.schedule = b.schedule.slice(0, 16); return b; };
    $("[data-save]", row).onclick = async () => { const r2 = await api(`/api/packages/${name}/item/${id}`, { method: "PUT", json: collect() }); toast(r2.approved === false && m.approved ? "Saved. Caption changed, so approve again." : "Saved"); route(); };
    $("[data-one]", row) && ($("[data-one]", row).onclick = () => confirm(`Post ${id} now?`) && startJob({ action: "publish", package: name, only: id, now: true }, re));
  });
}

function resultsTable(byPkg) {
  const cols = ["reach", "views", "likes", "comments", "shares", "saved", "blue_reels_play_count", "post_impressions_unique"];
  const rows = Object.entries(byPkg).flatMap(([p, res]) => Object.entries(res || {}).map(([id, v]) => ({ p, id, v })));
  if (!rows.length) return `<div class="empty">No results yet. Results appear a few hours after posting.</div>`;
  const used = cols.filter((c) => rows.some((r) => r.v[c] != null));
  return `<div class="card" style="overflow-x:auto"><table><tr><th>Package</th><th>Post</th>${used.map((c) => `<th>${c.replace(/_/g, " ").replace("blue reels play count", "fb plays").replace("post impressions unique", "fb reach")}</th>`).join("")}<th>Updated</th></tr>
    ${rows.map((r) => `<tr><td><a href="#/pkg/${r.p}">${esc(r.p)}</a></td><td>${esc(r.id)}${r.v.removed ? ' <span class="badge failed" title="Instagram no longer shows this post. Check Account status in the Instagram app.">Removed</span>' : ""}</td>${used.map((c) => `<td>${r.v[c] ?? ""}</td>`).join("")}<td class="small muted">${fmtDate(r.v.at)}</td></tr>`).join("")}</table></div>`;
}

/* ------------------------------------------------------------------ calendar / results / settings */
async function calendarView() {
  const cal = await calFull(); const today = new Date().toISOString().slice(0, 10);
  const ev = cal.events.filter((e) => e.date >= today);
  const byMonth = {}; ev.forEach((e) => { const k = new Date(e.date + "T00:00").toLocaleDateString("en-IN", { month: "long", year: "numeric" }); (byMonth[k] = byMonth[k] || []).push(e); });
  const days = (d) => Math.round((new Date(d + "T00:00") - new Date(today + "T00:00")) / 864e5);
  VIEW.innerHTML = `<div class="head"><div><h1>Festival calendar</h1><p>Start an offer ${"~"}2 weeks before. Dates for lunar festivals: double-check each year.</p></div></div>
    ${Object.entries(byMonth).map(([mo, list]) => `<section><h2>${mo}</h2><div class="card">${list.map((e) => { const dl = days(e.date); const prep = dl <= (e.lead_days || 14);
      return `<div class="spread" style="padding:8px 0;border-bottom:1px solid var(--line)"><div><b>${esc(e.name)}</b> <span class="small muted">${fmtDate(e.date)} · ${dl === 0 ? "today" : dl + " days"} · ${esc(e.type)}</span>${prep ? ` <span class="badge promo">prepare now</span>` : ""}</div>
      ${e.type !== "awareness" ? `<a class="btn sm ghost" href="#/new?kind=promo&festival=${e.id}">Create offer</a>` : `<a class="btn sm ghost" href="#/new?kind=insight&topic=${encodeURIComponent(e.name)}">Make a post</a>`}</div>`; }).join("")}</div></section>`).join("")}
    <p class="small muted">Edit the list in <code>brands/oddlambda/calendar.json</code>.</p>`;
}

async function resultsView() {
  const s = await loadState();
  const by = {}; s.packages.forEach((p) => { if (Object.keys(p.results || {}).length) by[p.name] = p.results; });
  const posted = s.packages.reduce((n, p) => n + p.items.filter((i) => i.posted).length, 0);
  VIEW.innerHTML = `<div class="head"><div><h1>Results</h1><p>${posted} posts published. Results refresh every 6 hours while the Studio is open, and feed into Claude's planning.</p></div>
    <button class="btn" id="ins" ${s.ready.meta ? "" : "disabled"}>Refresh now</button></div>${resultsTable(by)}`;
  $("#ins").onclick = () => startJob({ action: "insights" }, refreshIf("#/results"));
}

async function settingsView() {
  const st = await api("/api/settings");
  const SECRET = ["R2_SECRET_ACCESS_KEY", "META_PAGE_TOKEN", "META_APP_SECRET", "VERCEL_TOKEN", "ANTHROPIC_API_KEY", "GOOGLE_TTS_KEY", "AZURE_SPEECH_KEY", "ELEVENLABS_API_KEY", "LINKEDIN_CLIENT_SECRET", "LINKEDIN_TOKEN", "SUPABASE_SERVICE_ROLE_KEY", "GEMINI_API_KEY", "GOOGLE_PLACES_API_KEY"];
  const inp = (k, label, hint = "", ph = "") => SECRET.includes(k)
    ? `<label>${label} ${hint ? `<span class="hint">${hint}</span>` : ""}</label><input type="password" name="${k}" autocomplete="off" placeholder="${st[k] ? "saved " + esc(st[k]) + " — type to replace" : esc(ph || "not set")}">`
    : `<label>${label} ${hint ? `<span class="hint">${hint}</span>` : ""}</label><input name="${k}" value="${esc(st[k] || "")}" placeholder="${esc(ph)}">`;
  VIEW.innerHTML = `<div class="head"><div><h1>Settings</h1><p>Saved in <code>.env</code> on this computer only (never committed to GitHub). Secrets are hidden after saving.</p></div></div>
  <form id="sf"><div class="cols">
    <div class="card"><h3>Meta (Instagram + Facebook)</h3>
      <details class="note" style="margin-top:12px"><summary><b>Don't know your IDs? Find them from your token</b></summary>
        <label>Your token <span class="hint">(user or long-lived token from Graph API Explorer)</span></label><textarea id="ut" rows="3"></textarea>
        <div class="cols"><div><label>App ID <span class="hint">(optional)</span></label><input id="aid" value="${esc(st.META_APP_ID || "")}"></div><div><label>App secret <span class="hint">(optional, makes a never-expiring token)</span></label><input id="asec" type="password"></div></div>
        <button type="button" class="btn sm" id="disc" style="margin-top:10px">Find my Pages</button><div id="pages"></div></details>
      ${inp("META_PAGE_ID", "Facebook Page ID")}${inp("META_IG_USER_ID", "Instagram account ID", "(the Instagram business account linked to the Page)")}
      ${inp("META_PAGE_TOKEN", "Page access token", "(long-lived)")}
      <div class="cols"><div>${inp("META_APP_ID", "App ID", "(optional)")}</div><div>${inp("META_APP_SECRET", "App secret", "(optional, for token health)")}</div></div>
      ${inp("META_GRAPH_VERSION", "Graph API version", "", "v26.0")}
      <label class="check"><input type="checkbox" id="auto" ${st.AUTO_POST === "0" ? "" : "checked"}> Post scheduled items automatically while the Studio is open</label>
      <div class="row" style="margin-top:10px"><button type="button" class="btn sm ghost" id="mt">Test connection</button></div><div id="mtres"></div></div>
    <div><div class="card" style="margin-bottom:20px"><h3>Cloudflare R2 (free hosting for the autopilot)</h3><p class="small muted">Instagram fetches media from a public link, and the cloud autopilot posts from here. Free up to 10 GB. Setup: AUTOPILOT.md, step 3. Used instead of Vercel when filled in.</p>
      <div class="cols"><div>${inp("R2_ACCOUNT_ID", "Account ID")}</div><div>${inp("R2_BUCKET", "Bucket", "", "oddlambda-media")}</div></div>
      <div class="cols"><div>${inp("R2_ACCESS_KEY_ID", "Access key ID")}</div><div>${inp("R2_SECRET_ACCESS_KEY", "Secret access key")}</div></div>
      ${inp("R2_PUBLIC_URL", "Public URL", "(the bucket's r2.dev link)", "https://pub-xxxx.r2.dev")}</div>
    <div class="card" style="margin-bottom:20px"><h3>Weekly autopilot</h3>
      <label>Who posts autopilot weeks <span class="hint">(cloud avoids double posts)</span></label><select name="AUTOPILOT_CLOUD"><option value="1" ${st.AUTOPILOT_CLOUD !== "0" ? "selected" : ""}>The cloud (GitHub), even when this PC is off</option><option value="0" ${st.AUTOPILOT_CLOUD === "0" ? "selected" : ""}>This Studio (only while it's open)</option></select>
      ${inp("MAX_POSTS_PER_RUN", "Max posts at once", "(spacing; default 3)", "3")}</div>
    <div class="card" style="margin-bottom:20px"><h3>Hosting (Vercel)</h3><p class="small muted">Instagram fetches videos from a public link. The Studio uploads each package to your Vercel project. Also hosts offer landing pages.</p>
      ${inp("VERCEL_TOKEN", "Vercel token")}${inp("VERCEL_ORG_ID", "Org / team ID")}${inp("VERCEL_PROJECT_ID", "Project ID")}</div>
    <div class="card" style="margin-bottom:20px"><h3>Claude API (creative mode B)</h3><p class="small muted">Optional. Billed per use at console.anthropic.com, separate from your Claude plan. Mode A (chat) needs no key.</p>
      ${inp("ANTHROPIC_API_KEY", "API key")}<label>Model</label><select name="CLAUDE_MODEL">${["claude-sonnet-5-5", "claude-opus-5-5"].map((x) => `<option ${st.CLAUDE_MODEL === x || (!st.CLAUDE_MODEL && x === "claude-sonnet-5-5") ? "selected" : ""}>${x}</option>`).join("")}</select>
      <p class="small muted">Sonnet is fast and cheaper; Opus is the most capable.</p></div>
    <div class="card" style="margin-bottom:20px"><h3>Voice-over</h3><p class="small muted">Used when a scene has a voice-over line. Google's free monthly allowance covers about 1,500 reels; the free offline voice needs no account.</p>
      <label>Voice service</label><select name="VOICE_PROVIDER" id="vp">${[["google", "Google Cloud (Chirp 3 HD, recommended)"], ["azure", "Microsoft Azure"], ["elevenlabs", "ElevenLabs (paid plan for business use)"], ["kokoro", "Free offline voice (drafts)"]].map(([v, l]) => `<option value="${v}" ${st.VOICE_PROVIDER === v ? "selected" : ""}>${l}</option>`).join("")}</select>
      <div id="vkeys"></div>
      <div class="cols"><div><label>Language</label><select name="VOICE_LANG">${[["en-IN", "English (India)"], ["hi-IN", "Hindi"], ["en-US", "English (US)"], ["en-GB", "English (UK)"]].map(([v, l]) => `<option value="${v}" ${(st.VOICE_LANG || "en-IN") === v ? "selected" : ""}>${l}</option>`).join("")}</select></div>
        <div><label>Speed</label><select name="VOICE_RATE">${["0.9", "1.0", "1.1", "1.2"].map((v) => `<option ${(st.VOICE_RATE || "1.0") === v ? "selected" : ""}>${v}</option>`).join("")}</select></div></div>
      <label>Voice <span class="hint">(save the key first, then pick)</span></label><div class="row"><select name="VOICE_NAME" id="vn" style="flex:1"><option value="${esc(st.VOICE_NAME || "")}">${esc(st.VOICE_NAME || "Default for the language")}</option></select><button type="button" class="btn sm ghost" id="vload">Load voices</button><button type="button" class="btn sm" id="vplay">▶ Listen</button></div>
      <audio id="vaud" controls style="width:100%;margin-top:8px;display:none"></audio></div>
    <div class="card" style="margin-bottom:20px"><h3>LinkedIn</h3>
      ${st.LINKEDIN_TOKEN ? `<div class="note green small">Connected as <b>${esc(st.LINKEDIN_NAME || "you")}</b>${st.LINKEDIN_ORG_ID ? " · posting to company " + esc(st.LINKEDIN_ORG_ID) : ""} · reconnect before ${esc(st.LINKEDIN_TOKEN_EXPIRES || "")}</div>` : `<p class="small muted">Posts your reel as a LinkedIn video and your carousel as a swipeable document. One-time setup in SETUP.md (LinkedIn app with redirect URL <code>http://127.0.0.1:8765/linkedin/callback</code>).</p>`}
      <div class="cols"><div>${inp("LINKEDIN_CLIENT_ID", "Client ID")}</div><div>${inp("LINKEDIN_CLIENT_SECRET", "Client secret")}</div></div>
      ${inp("LINKEDIN_ORG_ID", "Company Page ID", "(optional; needs LinkedIn approval)")}
      <div class="row" style="margin-top:10px"><button type="button" class="btn sm" id="liconn">${st.LINKEDIN_TOKEN ? "Reconnect" : "Connect"} LinkedIn</button><span class="small muted">Save settings first.</span></div></div>
    <div class="card" style="margin-bottom:20px"><h3>Prospects (sales engine)</h3><p class="small muted">Finds businesses with no or weak websites, checks them and drafts a pitch for your approval on the sales dashboard's /outreach page. Nothing is sent from here. Setup: OUTREACH.md.</p>
      ${inp("SUPABASE_URL", "Supabase project URL", "", "https://xxxx.supabase.co")}
      ${inp("SUPABASE_SERVICE_ROLE_KEY", "Service role key", "(server key: never put it in a web page)")}
      ${inp("SUPABASE_ANON_KEY", "Anon (public) key", "(review pages use it only to log views and opt-outs)")}
      <div class="cols"><div>${inp("GEMINI_API_KEY", "Gemini API key", "(free tier; optional)")}</div><div>${inp("GOOGLE_PLACES_API_KEY", "Google Places key", "(optional, needs billing)")}</div></div>
      <div class="cols"><div>${inp("OUTREACH_SENDER_NAME", "Your name in pitches", "", "Chaitanya Gohar")}</div><div><label>Personal videos for tier A</label><select name="PROSPECT_VIDEOS"><option value="0" ${st.PROSPECT_VIDEOS !== "1" ? "selected" : ""}>Off (make them on this PC)</option><option value="1" ${st.PROSPECT_VIDEOS === "1" ? "selected" : ""}>On</option></select></div></div></div>
    <div class="card"><h3>WhatsApp</h3>${inp("WHATSAPP_NUMBER", "Business WhatsApp number", "(with country code)", "+91 98xxxxxxx")}<p class="small muted">Used in offer reels, captions and landing pages.</p></div></div>
  </div><div class="row" style="margin-top:20px"><button class="btn red">Save settings</button></div></form>`;
  const vkeys = () => {
    const pv = $("#vp").value;
    $("#vkeys").innerHTML = pv === "google" ? inp("GOOGLE_TTS_KEY", "Google Cloud API key", "(Text-to-Speech API)") : pv === "azure" ? `<div class="cols"><div>${inp("AZURE_SPEECH_KEY", "Azure Speech key")}</div><div>${inp("AZURE_SPEECH_REGION", "Region", "", "centralindia")}</div></div>`
      : pv === "elevenlabs" ? inp("ELEVENLABS_API_KEY", "ElevenLabs API key") : `<p class="small muted">Downloads about 350 MB the first time it speaks. Needs: <code>.venv\\Scripts\\python.exe -m pip install kokoro-onnx</code> (Setup.bat does it).</p>`;
  };
  vkeys(); $("#vp").onchange = () => { vkeys(); $("#vn").innerHTML = `<option value="">Default for the language</option>`; };
  $("#vload").onclick = async () => {
    const list = await api(`/api/voices?provider=${$("#vp").value}&lang=${$("[name=VOICE_LANG]").value}`);
    if (!list.length) return toast("No voices: save the key for this service first", true);
    const cur = $("#vn").value; $("#vn").innerHTML = `<option value="">Default for the language</option>` + list.map((v) => `<option value="${esc(v.name)}" ${v.name === cur ? "selected" : ""}>${esc(v.label || v.name)} · ${esc(v.gender || "")} ${esc(v.lang || "")}</option>`).join("");
  };
  $("#vplay").onclick = async () => {
    $("#vplay").disabled = true;
    try { const r = await api("/api/voice/sample", { json: { provider: $("#vp").value, voice: $("#vn").value, lang: $("[name=VOICE_LANG]").value, rate: $("[name=VOICE_RATE]").value } }); const a = $("#vaud"); a.src = r.url + "?" + Date.now(); a.style.display = "block"; a.play().catch(() => 0); }
    finally { $("#vplay").disabled = false; }
  };
  $("#liconn").onclick = () => { location.href = "/api/linkedin/auth"; };
  $("#sf").onsubmit = async (e) => {
    e.preventDefault(); const body = {};
    $$("input[name],select[name]", $("#sf")).forEach((x) => { if (SECRET.includes(x.name) && !x.value) return; body[x.name] = x.value.trim(); });
    body.AUTO_POST = $("#auto").checked ? "1" : "0";
    await api("/api/settings", { method: "PUT", json: body }); toast("Settings saved"); await loadState(); route();
  };
  $("#disc").onclick = async () => {
    const r = await api("/api/meta/discover", { json: { user_token: $("#ut").value.trim(), app_id: $("#aid").value.trim(), app_secret: $("#asec").value.trim() } });
    $("#pages").innerHTML = (r.extended ? `<p class="small">Token extended: Page tokens from it don't expire.</p>` : `<p class="small">Tip: add App ID + secret to get a never-expiring Page token.</p>`) +
      (r.pages.length ? r.pages.map((p, i) => `<div class="spread card" style="margin-top:8px"><div><b>${esc(p.name)}</b><div class="small muted">Page ${esc(p.id)} · Instagram ${p.ig_username ? "@" + esc(p.ig_username) : "not linked"}</div></div><button type="button" class="btn sm" data-i="${i}">Use this Page</button></div>`).join("") : `<p class="small">No Pages found for this token. It needs pages_show_list permission.</p>`);
    $$("#pages [data-i]").forEach((b) => b.onclick = async () => {
      const p = r.pages[+b.dataset.i];
      await api("/api/settings", { method: "PUT", json: { META_PAGE_ID: p.id, META_PAGE_TOKEN: p.page_token, META_IG_USER_ID: p.ig_user_id || "", META_APP_ID: $("#aid").value.trim(), ...($("#asec").value.trim() ? { META_APP_SECRET: $("#asec").value.trim() } : {}) } });
      toast(`Saved ${p.name}`); await loadState(); route();
    });
  };
  $("#mt").onclick = async () => {
    $("#mtres").innerHTML = `<p class="small muted">Testing…</p>`;
    const r = await api("/api/meta/test", { method: "POST" });
    $("#mtres").innerHTML = `<table style="margin-top:10px">${r.checks.map((c) => `<tr><td>${c.ok ? "✅" : "❌"} ${esc(c.name)}</td><td class="small mono">${esc(typeof c.detail === "string" ? c.detail : JSON.stringify(c.detail))}</td></tr>`).join("")}</table>`;
  };
}

/* ------------------------------------------------------------------ trending */
async function trendingView() {
  const [t] = await Promise.all([api("/api/trends"), loadState()]);
  const projects = STATE.projects.filter((p) => p.kind === "insight");
  const age = (h) => (h < 1 ? "just now" : h < 24 ? Math.round(h) + " h ago" : Math.round(h / 24) + " d ago");
  VIEW.innerHTML = `<div class="head"><div><h1>Trending</h1><p>What's rising today in AI, web and business tech: Google Trends India, Hacker News, Reddit and Product Hunt. ${t.fetched ? "Updated " + fmtDate(t.fetched) : "Not fetched yet"}. Refreshes every morning while the Studio is open.</p></div>
    <div class="row"><button class="btn ghost" id="ideas" ${STATE.ready.claude ? "" : "disabled title='Add the Claude API key in Settings'"}>Hooks from Claude</button><button class="btn red" id="refresh">Refresh now</button></div></div>
    ${(t.errors || []).length ? `<div class="note small">Some sources didn't answer: ${esc(t.errors.join("; "))}</div>` : ""}
    <div class="note small">Speed wins: a breaking reel posted within hours of a trend reaches far more people than one posted the next day. Only post what you can explain accurately.</div>
    ${projects.length ? `<div class="row" style="margin-bottom:14px"><span class="small">Grab posts into</span><select id="intoP" style="width:auto">${projects.map((p) => `<option value="${p.slug}">${esc(p.name)}</option>`).join("")}</select></div>` : ""}
    ${(t.items || []).length ? (t.items || []).map((it, k) => `<div class="card" style="margin-bottom:10px"><div class="spread" style="align-items:flex-start;gap:16px"><div style="flex:1">
      <div class="small muted">#${k + 1} · ${esc(it.source)} · ${age(it.age_hours || 0)}${it.score ? " · " + it.score + (it.source.startsWith("Google") ? "+ searches" : " points") : ""}</div>
      <b style="font-size:17px">${esc(it.title)}</b>${it.context ? `<div class="small muted">${esc(it.context)}</div>` : ""}
      ${it.hook ? `<div class="small" style="margin-top:6px">💡 <b>${esc(it.hook)}</b> ${esc(it.angle || "")}<br><span class="muted">${esc(it.takeaway || "")}</span></div>` : ""}
      <div class="row" style="margin-top:8px"><span class="badge">${esc(it.format)}</span>${(it.matched || []).slice(0, 4).map((x) => `<span class="badge">${esc(x)}</span>`).join("")}${it.skip ? '<span class="badge failed">Claude: skip</span>' : ""}</div></div>
      <div class="row" style="flex-direction:column;align-items:stretch;gap:6px">
        <a class="btn sm red" href="#/new?kind=breaking&url=${encodeURIComponent(it.url || "")}&title=${encodeURIComponent(it.hook || it.title)}">Breaking reel</a>
        ${it.url ? `<a class="btn sm ghost" href="${esc(it.url)}" target="_blank">Open</a>` : ""}
        ${projects.length && it.url ? `<button class="btn sm ghost" data-grab="${esc(it.url)}">Grab into project</button>` : ""}</div></div></div>`).join("")
      : `<div class="empty">No trends yet. Click <b>Refresh now</b>.</div>`}`;
  $("#refresh").onclick = () => startJob({ action: "trends" }, refreshIf("#/trending"));
  $("#ideas").onclick = () => startJob({ action: "trend-ideas" }, refreshIf("#/trending"));
  $$("[data-grab]").forEach((b) => b.onclick = () => startJob({ action: "grab", slug: $("#intoP").value, url: b.dataset.grab }));
}

/* ------------------------------------------------------------------ v2.3: weekly autopilot */
const ST_LABEL = { open: "Planner fills this", planned: "Planned", captured: "Being written", written: "Rendering", rendered: "Ready for review", approved: "Approved", posted: "Posted",
  dropped: "Dropped", moved: "Moved to next week", redo: "Redo requested", failed: "Failed", yours: "Your slot" };
const ST_BADGE = { rendered: "review", approved: "approved", posted: "posted", failed: "failed", redo: "review", dropped: "private", moved: "private" };
const DAYN = { Mon: "Monday", Tue: "Tuesday", Wed: "Wednesday", Thu: "Thursday", Fri: "Friday", Sat: "Saturday", Sun: "Sunday" };
const who = () => localStorage.getItem("ol-by") || "";

function reportCard(r) {
  if (!r) return `<div class="empty small">No report card yet. The first one is written on Sunday evening after a week of posts.</div>`;
  const t = r.totals || {};
  const stat = (k, l) => `<div><div class="stat">${(t[k] ?? 0).toLocaleString("en-IN")}</div><div class="small muted">${l}</div></div>`;
  const best = (r.best || []).slice(0, 3).map((b) => `<li><b>${esc(b.project)}</b> <span class="muted small">${esc(b.format || b.item)} · reach ${b.reach} · score ${b.score}</span></li>`).join("");
  return `<div class="card"><div class="spread"><h3 style="margin:0">Report card · ${esc(r.week)}</h3><span class="small muted">${r.posted || 0} posted · ${r.measured || 0} measured</span></div>
    <div class="row" style="gap:28px;margin:12px 0">${stat("reach", "reach")}${stat("saves", "saves")}${stat("shares", "shares")}${stat("follows", "new follows")}</div>
    ${best ? `<div class="small"><b>Best</b><ol style="margin:4px 0 8px 18px;padding:0">${best}</ol></div>` : ""}
    ${(r.removed || []).length ? `<div class="note red small">Removed by Instagram: ${r.removed.map((x) => esc(typeof x === "string" ? x : x.title || x.item)).join(", ")}. Check Account status in the Instagram app.</div>` : ""}
    <div class="small"><b>What to do next</b><ul style="margin:4px 0 0 18px;padding:0">${(r.suggestions || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div></div>`;
}

function chatPanel(d) {
  const n = (s) => d.items.filter((i) => i.status === s).length;
  const open = n("open"), planned = n("planned"), toWrite = n("captured") + n("redo");
  if (!open && !planned && !toWrite) return "";
  const step = (k, on, html) => `<div class="cstep ${on ? "on" : ""}"><b>${k}</b><div>${html}</div></div>`;
  return `<div class="card chat"><h3 style="margin:0 0 4px">Plan this week with Claude (chat)</h3>
    <p class="small muted" style="margin:0 0 10px">Claude never touches GitHub: you give it a zip in a normal Claude chat and import what it sends back.</p>
    <div class="csteps">
      ${step("1", open > 0, `<a class="btn sm ${open ? "red" : "ghost"}" href="/api/week/${d.week}/pack/plan" download>Download planner pack</a><div class="small muted">${open} open slots. New Claude chat → attach it → type <i>Follow PROMPT.md</i>. Check the table, say OK.</div>`)}
      ${step("2", open > 0 || planned > 0, `<label class="btn sm ghost">Import claude-plan zip<input type="file" accept=".zip,.json" data-imp hidden></label><div class="small muted">${planned ? `${planned} planned: ` : ""}then the sites are captured on this PC.</div>${planned ? `<button class="btn sm red" id="cap">Capture now</button>` : ""}`)}
      ${step("3", toWrite > 0, `<a class="btn sm ${toWrite ? "red" : "ghost"}" ${toWrite ? `href="/api/week/${d.week}/pack/write" download` : "disabled"}>Download writer pack</a><div class="small muted">${toWrite} to write. Same chat (or a new one) → attach → <i>Follow PROMPT.md</i>.</div>`)}
      ${step("4", toWrite > 0, `<label class="btn sm ghost">Import claude-posts zip<input type="file" accept=".zip,.json" data-imp hidden></label><div class="small muted">Then <b>↑ Send to cloud</b>: it renders and schedules (or Render on this PC).</div>`)}
    </div></div>`;
}

async function weekView(w) {
  const d = await api("/api/week" + (w ? "?w=" + w : ""));
  const items = d.items.filter((i) => !i.your_slot), ready = items.filter((i) => i.status === "rendered").length;
  const nav = `<div class="row"><a class="btn sm ghost" href="#/week?w=${d.prev}">← ${d.prev}</a><a class="btn sm ghost" href="#/week?w=${d.this}">This week</a><a class="btn sm ghost" href="#/week?w=${d.next}">Next week</a><a class="btn sm ghost" href="#/week?w=${d.following}">${d.following} →</a></div>`;
  const media = (i) => {
    const p = i.pkg; if (!p) return `<div class="ph small muted">${esc(ST_LABEL[i.status] || i.status)}</div>`;
    if (p.video) return `<video src="${p.base}${p.video}" controls preload="metadata" playsinline></video>`;
    if (p.images.length) return `<div class="gallery mini">${p.images.map((f) => `<img src="${p.base}${f}" loading="lazy">`).join("")}</div>`;
    return p.cover ? `<img src="${p.base}${p.cover}">` : "";
  };
  const card = (i) => i.your_slot
    ? `<div class="card wk yours"><div class="small muted">${DAYN[i.day]} · ${i.time}</div><b>🟨 ${esc(i.title)}</b><p class="small muted">The autopilot leaves this slot for you: client work, an offer or a testimonial. Make it in <a href="#/new">New content</a>.</p></div>`
    : `<div class="card wk ${i.status}" data-item="${i.n}">
      <div class="spread"><span class="small muted">${DAYN[i.day]} · ${i.time} · ${esc(i.format)}</span><span class="badge ${ST_BADGE[i.status] || ""}">${esc(ST_LABEL[i.status] || i.status)}</span></div>
      <div class="row" style="margin:6px 0">${badge(i.kind === "trending" ? "breaking" : i.kind)}<b>${esc(i.title || "(open slot)")}</b></div>
      ${media(i)}
      ${i.pkg?.caption ? `<details class="small"><summary>Caption</summary><pre class="cap">${esc(i.pkg.caption)}</pre></details>` : ""}
      ${i.brief ? `<div class="small muted">${esc(i.brief)}</div>` : ""}
      ${i.url ? `<div class="small"><a href="${esc(i.url)}" target="_blank">${esc(i.url.replace(/^https?:\/\//, "").slice(0, 60))}</a></div>` : ""}
      ${i.error ? `<div class="note red small">${esc(i.error)}</div>` : ""}${i.note ? `<div class="note small">Note: ${esc(i.note)}</div>` : ""}
      <div class="row" style="margin-top:8px;flex-wrap:wrap">
        ${i.status === "rendered" ? `<button class="btn sm red" data-a="approve">Approve</button>` : ""}
        ${i.status === "approved" ? `<button class="btn sm ghost" data-a="unapprove">Unapprove</button>` : ""}
        ${i.package ? `<a class="btn sm ghost" href="#/pkg/${i.package}">Edit captions & times</a>` : ""}
        ${i.slug && ["rendered", "approved", "failed"].includes(i.status) ? `<a class="btn sm ghost" href="#/p/${i.slug}/edit">Edit scenes</a><button class="btn sm ghost" data-a="rebuild" title="Render again after editing scenes">Re-render</button>` : ""}
        ${["rendered", "approved", "failed", "planned", "captured", "written"].includes(i.status) ? `<button class="btn sm ghost" data-a="redo">Redo…</button><button class="btn sm ghost" data-a="move">Next week</button><button class="btn sm ghost" data-a="drop">Drop</button>` : ""}
        ${["dropped", "moved", "redo"].includes(i.status) ? `<button class="btn sm ghost" data-a="restore">Restore</button>` : ""}
      </div></div>`;
  VIEW.innerHTML = `<div class="head"><div><h1>Week ${esc(d.week)}</h1><p>From ${fmtDate(d.start)} · ${items.length} posts · ${ready} ready for review · plan ${esc(d.status || "empty")}. Approve, edit, move or drop; nothing posts without your approval. Approved posts go out from the cloud even when this PC is off.</p></div>
    <div class="row">${d.git ? `<button class="btn ghost" id="pull" title="Get the latest plan and renders from GitHub">↓ Sync</button>` : ""}${ready ? `<button class="btn red" id="all">Approve all ${ready}</button>` : ""}${d.git ? `<button class="btn" id="push" title="Send approvals and edits to GitHub so the cloud posts them">↑ Send to cloud</button>` : ""}</div></div>
    ${nav}
    ${!d.git ? `<div class="note small">This folder isn't linked to GitHub yet, so the cloud can't see your approvals. See <b>AUTOPILOT.md</b> (step 1).</div>` : ""}
    ${d.items.length ? "" : `<div class="empty">No plan for this week yet. The cloud writes it on Sunday evening. <button class="btn sm" id="sk">Create empty slots now</button></div>`}
    ${chatPanel(d)}
    <div class="wkgrid">${d.items.map(card).join("")}</div>
    <div class="row" style="margin-top:14px"><a class="btn sm ghost" href="#/mix?w=${d.next}">Weekly mix for ${d.next}</a>
      ${items.some((i) => ["captured", "written", "planned"].includes(i.status)) ? `<button class="btn sm ghost" id="bld" title="Render here instead of waiting for the cloud">Render on this PC</button>` : ""}</div>
    <section style="margin-top:22px"><h2>Last week</h2>${reportCard(d.report)}</section>`;
  const wid = d.week;
  const act = async (n, action, note = "") => { await api(`/api/week/${wid}/act`, { json: { item: n, action, note, by: who() || "owner" } }); route(); };
  $$("[data-item]").forEach((c) => $$("[data-a]", c).forEach((b) => b.onclick = async () => {
    const a = b.dataset.a, n = c.dataset.item;
    if (a === "approve" && !who()) { const by = prompt("Your name (saved with the approval)"); if (!by) return; localStorage.setItem("ol-by", by); }
    if (a === "redo") { const note = prompt("What should change? (e.g. punchier hook, different site, shorter)"); if (note === null) return; return act(n, "redo", note); }
    if (a === "drop" && !confirm("Drop this post?")) return;
    act(n, a);
  }));
  $("#all") && ($("#all").onclick = async () => { let by = who(); if (!by) { by = prompt("Your name (saved with the approval)"); if (!by) return; localStorage.setItem("ol-by", by); }
    if (!confirm(`Approve all ${ready} posts? They'll post at their times.`)) return; await api(`/api/week/${wid}/approve-all`, { json: { by } }); toast("Approved. Click ↑ Send to cloud."); route(); });
  $("#pull") && ($("#pull").onclick = async () => { await api("/api/git/pull", { method: "POST" }); toast("Up to date"); route(); });
  $("#push") && ($("#push").onclick = async () => { await api("/api/git/push", { method: "POST" }); toast("Sent. The cloud will post approved items at their times."); });
  $$("[data-imp]").forEach((inp) => inp.onchange = async () => {
    const f = inp.files[0]; if (!f) return; const fd = new FormData(); fd.append("file", f);
    const r = await api(`/api/week/${wid}/import`, { method: "POST", body: fd });
    const w2 = Object.keys(r.written || {}).length;
    toast(r.planned.length ? `Plan imported: ${r.planned.length} posts. Capturing the sites…` : w2 ? `Imported ${w2} posts. Click ↑ Send to cloud.` : "Nothing new in that file", !r.planned.length && !w2);
    if ((r.skipped || []).length) toast("Skipped: " + r.skipped.join("; "), true);
    if (r.planned.length) startJob({ action: "ap-materialize", week: wid }, refreshIf("#/week")); else route();
  });
  $("#cap") && ($("#cap").onclick = () => startJob({ action: "ap-materialize", week: wid }, refreshIf("#/week")));
  $("#sk") && ($("#sk").onclick = async () => { await api(`/api/week/${wid}/skeleton`, { method: "POST" }); route(); });
  $("#bld") && ($("#bld").onclick = () => startJob({ action: "ap-materialize", week: wid }, () => startJob({ action: "ap-build", week: wid }, refreshIf("#/week"))));
}

async function mixView(w) {
  const d = await api("/api/mix" + (w ? "?w=" + w : "")); const m = d.mix;
  const num = (k, l, hint = "") => `<div><label>${l} ${hint ? `<span class="hint">${hint}</span>` : ""}</label><input type="number" min="0" max="14" name="${k}" value="${m[k] ?? 0}"></div>`;
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const yours = (m.your_slots || []).map((y) => y.day);
  VIEW.innerHTML = `<div class="head"><div><h1>Weekly mix · ${esc(d.week)}</h1><p>How much and what the autopilot makes. Set it a week ahead: the Sunday planner uses it for ${esc(d.week)}.${d.planned ? " <b>This week is already planned</b>, so changes apply from the next one unless you drop posts." : ""}</p></div></div>
  <form id="mf"><div class="cols">
    <div class="card"><h3>Posts per week</h3><div class="cols">${num("reels", "Reels")}${num("carousels", "Carousels")}${num("images", "Single images")}${num("stories_per_day", "Stories", "(with each post)")}</div>
      <label>Hook tests <span class="hint">(Trial Reels with different openings; 0 = off)</span></label><input type="number" min="0" max="3" name="hook_tests" value="${m.hook_tests ?? 1}">
      <div class="row" style="margin-top:10px;gap:18px"><label class="check"><input type="checkbox" name="linkedin" ${m.linkedin ? "checked" : ""}> Also post to LinkedIn</label>
      <label class="check"><input type="checkbox" name="voice" ${m.voice ? "checked" : ""}> Voice-over on reels</label><label class="check"><input type="checkbox" name="enabled" ${m.enabled !== false ? "checked" : ""}> Autopilot on</label></div></div>
    <div class="card"><h3>Topics</h3><p class="small muted">Share of posts (%). Client work, offers, audits and testimonials stay with you (your slots).</p><div class="cols">
      <div><label>Tech insights</label><input type="number" min="0" max="100" name="split.insight" value="${m.split.insight}"></div>
      <div><label>Website inspiration</label><input type="number" min="0" max="100" name="split.showcase" value="${m.split.showcase}"></div>
      <div><label>Trending / breaking</label><input type="number" min="0" max="100" name="split.trending" value="${m.split.trending}"></div></div></div>
  </div><div class="cols">
    <div class="card"><h3>Days</h3><p class="small muted">Posting days, and days kept free for your own posts.</p>
      ${days.map((x) => `<div class="row" style="gap:16px"><b style="width:46px">${x}</b><label class="check"><input type="checkbox" name="day" value="${x}" ${m.days.includes(x) ? "checked" : ""}> post</label><label class="check"><input type="checkbox" name="yours" value="${x}" ${yours.includes(x) ? "checked" : ""}> your slot</label></div>`).join("")}</div>
    <div class="card"><h3>Times <span class="hint">(India time; the cloud posts on the half hour)</span></h3><div class="cols">
      ${["reel", "carousel", "image", "stories", "alt"].map((k) => `<div><label>${k === "alt" ? "Second post / trial reels" : k[0].toUpperCase() + k.slice(1)}</label><input type="time" name="t.${k}" value="${m.times[k] || ""}" step="1800"></div>`).join("")}</div>
      <h3 style="margin-top:16px">Slots this gives</h3><div id="slots" class="small">${d.slots.map((x) => `${x.day} ${x.time} · ${x.format}`).join("<br>")}</div></div>
  </div><div class="row"><button class="btn red">Save for ${esc(d.week)}</button><label class="check"><input type="checkbox" id="def" checked> Also make it the default for later weeks</label></div></form>`;
  $("#mf").onsubmit = async (e) => {
    e.preventDefault(); const f = new FormData(e.target), g = (k) => Number(f.get(k) || 0);
    const yrs = f.getAll("yours");
    const mix = { reels: g("reels"), carousels: g("carousels"), images: g("images"), stories_per_day: g("stories_per_day"), hook_tests: g("hook_tests"),
      linkedin: f.has("linkedin"), voice: f.has("voice"), enabled: f.has("enabled"), days: f.getAll("day"),
      split: { insight: g("split.insight"), showcase: g("split.showcase"), trending: g("split.trending") },
      your_slots: yrs.map((day) => (m.your_slots || []).find((y) => y.day === day) || { day, note: "Your slot: client work / offer / testimonial" }),
      times: Object.fromEntries(["reel", "carousel", "image", "stories", "alt"].map((k) => [k, f.get("t." + k) || m.times[k]])) };
    if (!mix.days.length) return toast("Pick at least one posting day", true);
    const r = await api("/api/mix", { method: "PUT", json: { week: d.week, mix, as_default: $("#def").checked } });
    $("#slots").innerHTML = r.slots.map((x) => `${x.day} ${x.time} · ${x.format}`).join("<br>"); toast("Saved");
  };
}

/* ------------------------------------------------------------------ boot */
(async () => {
  await loadState().catch(() => {});
  try { for (const j of await api("/api/jobs")) if (j.status === "running" || j.status === "queued") watch(j.id); } catch { }
  route();
})();


/* ------------------------------------------------------------------ demo websites (sent to prospects) */
async function demosView() {
  const { kinds } = await api("/api/demos");
  const refFile = (k, f) => `/files/brands/oddlambda/demo-refs/${k}/${encodeURIComponent(f)}`;
  const refHTML = (k, r) => {
    const img = (r.files || []).find((f) => /\.(jpe?g|png|webp|gif)$/i.test(f)); const vid = (r.files || []).find((f) => /\.(mp4|mov|webm|mkv)$/i.test(f));
    return `<div class="dref">${img ? `<div class="gallery"><img src="${refFile(k, img)}" alt=""></div>` : `<div class="dref-ph">${vid ? "video" : "link"}</div>`}
      <div><div>${r.url ? `<a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.url.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, ""))}</a>` : "<i>No link</i>"}</div>
      <div class="small muted">${esc(r.note || "")}</div>${vid ? `<a class="small" href="${refFile(k, vid)}" target="_blank">Play recording</a>` : ""}
      ${r.url ? `<label class="check small"><input type="checkbox" data-show="${k}/${r.id}" ${r.show === false ? "" : "checked"}> Link it on review pages (“Websites in this style”)</label>` : ""}</div>
      <button class="btn sm ghost" data-delref="${k}/${r.id}" title="Remove">✕</button></div>`;
  };
  VIEW.innerHTML = `<div class="head"><div><h1>Demo websites</h1><p>Every business without a website (or with a weak one) gets a personal demo site with its own name on it. Build each template from references you like.</p></div></div>
  <div class="note small"><b>How to make a template better:</b> 1. Add 2–4 reference sites below with a short screen recording and one line on what you like.
  2. <b>Download the design pack</b> and attach it in a new Claude chat with “Follow PROMPT.md in this zip”. 3. <b>Import</b> the zip Claude sends back and check the preview.
  4. <b>↑ Send to cloud</b> (This week page). New leads get the new design; Actions → Prospects · nightly → step <code>refresh</code> updates leads you haven't contacted yet.</div>
  ${kinds.map((k) => `<div class="card demo-card" id="k-${k.kind}">
    <div class="demo-top"><div><h3>${esc(k.label)}</h3><div class="small muted">Used for: ${esc(k.match.replace(/\\b|\[|\]|\\|\?/g, "").split("|").join(", "))}</div>
      <div class="small">${k.template ? `Template updated ${esc(k.updated)} · ${k.size_kb} KB${k.assets.length ? ` · ${k.assets.length} photo/asset files` : ""}` : "<b>No template yet</b>: these businesses get the review page without a demo."}</div></div>
      <div class="row">${k.template ? `<a class="btn sm ghost" href="/demo-preview/${k.kind}" target="_blank">Open preview</a>` : ""}
        <a class="btn sm" href="/api/demos/${k.kind}/pack">↓ Design pack for Claude</a>
        <label class="btn sm ghost">Import template<input type="file" accept=".zip,.html" data-import="${k.kind}" hidden></label>
        <label class="btn sm ghost">Add photos<input type="file" multiple accept="image/*,video/*,.glb,.gltf" data-assets="${k.kind}" hidden></label></div></div>
    <div class="demo-body">
      ${k.template ? `<div class="demo-prev"><div class="phone-frame"><iframe loading="lazy" src="/demo-preview/${k.kind}" title="${esc(k.label)} demo"></iframe></div>
        <input class="small" placeholder="Try a business name" data-tryname="${k.kind}"></div>` : ""}
      <div class="demo-refs"><b>References</b>${k.refs.length ? k.refs.map((r) => refHTML(k.kind, r)).join("") : `<p class="small muted">None yet. Add sites whose look and motion you want this template to reach.</p>`}
        <form class="dref-add" data-addref="${k.kind}"><input name="url" placeholder="https://reference-site.com"><input name="note" placeholder="What you like, e.g. the name splits open on load">
          <label class="btn sm ghost">Recording / screenshots<input type="file" name="files" multiple accept="video/*,image/*" hidden></label><span class="small muted" data-fcount></span>
          <button class="btn sm">Add reference</button></form></div>
    </div></div>`).join("")}
  <div class="card"><h3>Add a business type</h3><p class="small muted">e.g. salons, dentists or schools. Matching uses the lead's category, then its name.</p>
    <form id="addkind" class="row"><input name="key" placeholder="salon" style="max-width:160px"><input name="label" placeholder="Salons and spas"><input name="match" placeholder="salon|beauty|spa|parlour"><button class="btn sm">Add</button></form></div>`;
  $$("[data-delref]").forEach((b) => b.onclick = async () => { if (!confirm("Remove this reference?")) return; const [k, id] = b.dataset.delref.split("/"); await api(`/api/demos/${k}/refs/${id}`, { method: "DELETE" }); route(); });
  $$("[data-show]").forEach((c) => c.onchange = async () => { const [k, id] = c.dataset.show.split("/"); await api(`/api/demos/${k}/refs/${id}/show`, { json: { show: c.checked } }); toast(c.checked ? "Shown on review pages" : "Hidden from review pages"); });
  $$("form[data-addref]").forEach((f) => {
    const fi = f.querySelector("input[type=file]"); fi.onchange = () => f.querySelector("[data-fcount]").textContent = fi.files.length ? `${fi.files.length} file(s)` : "";
    f.onsubmit = async (e) => { e.preventDefault(); const fd = new FormData(f); const b = f.querySelector("button"); b.disabled = true; b.textContent = "Uploading…";
      try { await api(`/api/demos/${f.dataset.addref}/refs`, { method: "POST", body: fd }); toast("Reference added"); route(); } catch { b.disabled = false; b.textContent = "Add reference"; } };
  });
  $$("[data-import]").forEach((i) => i.onchange = async () => { const fd = new FormData(); fd.append("file", i.files[0]);
    try { const r = await api(`/api/demos/${i.dataset.import}/template`, { method: "POST", body: fd }); toast(`Imported (${r.size_kb} KB${r.assets ? `, ${r.assets} assets` : ""}). Check the preview, then ↑ Send to cloud.`); route(); } catch {} });
  $$("[data-assets]").forEach((i) => i.onchange = async () => { const fd = new FormData(); [...i.files].forEach((f) => fd.append("files", f));
    const r = await api(`/api/demos/${i.dataset.assets}/assets`, { method: "POST", body: fd }); toast(`Saved ${r.saved.length} file(s). They go into the next design pack.`); route(); });
  $$("[data-tryname]").forEach((i) => i.onchange = () => { const fr = i.closest(".demo-prev").querySelector("iframe"); fr.src = `/demo-preview/${i.dataset.tryname}?name=${encodeURIComponent(i.value)}`; });
  $("#addkind").onsubmit = async (e) => { e.preventDefault(); const d = Object.fromEntries(new FormData(e.target)); await api("/api/demos/kind", { json: d }); toast("Added. Now add references and import a template for it."); route(); };
}

// ------------------------------------------------------------------ liked posts: style references for the weekly content
async function likedView() {
  const { refs, aspects, formats } = await api("/api/style-refs");
  const file = (f) => `/files/brands/oddlambda/style-refs/${encodeURIComponent(f)}`;
  const isImg = (f) => /\.(jpe?g|png|webp|gif)$/i.test(f), isVid = (f) => /\.(mp4|mov|webm|mkv)$/i.test(f);
  const short = (u) => u.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "").slice(0, 48);
  const card = (r, i) => {
    const imgs = (r.files || []).filter(isImg); const sheet = imgs.find((f) => f.endsWith("-frames.jpg")); const img = sheet || imgs[0]; const vid = (r.files || []).find(isVid);
    return `<div class="liked${r.active === false ? " off" : ""}" data-id="${r.id}">
      <div class="liked-img">${img ? `<a href="${file(img)}" target="_blank"><img src="${file(img)}" alt=""></a>` : `<div class="dref-ph">${r.url ? "link only" : "no image"}</div>`}
        <span class="pill dark">L${i + 1}${r.format ? " · " + esc(r.format) : ""}</span></div>
      <div class="liked-body">
        <div class="small">${r.url ? `<a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(short(r.url))}</a>` : "<i>No link</i>"}${r.platform ? ` <span class="muted">· ${esc(r.platform)}</span>` : ""}
          ${vid ? ` · <a href="${file(vid)}" target="_blank">Play recording</a>` : ""}</div>
        <div class="chips-row">${Object.keys(aspects).map((a) => `<button class="pill${(r.aspects || []).includes(a) ? " on" : ""}" data-asp="${a}" title="${esc(aspects[a])}">${a}</button>`).join("")}</div>
        <textarea rows="2" data-note placeholder="What exactly you like, e.g. the hook freezes on a bad website, then a red circle and a 3-word verdict">${esc(r.note || "")}</textarea>
        <div class="row small"><label><input type="checkbox" data-active ${r.active === false ? "" : "checked"}> Use for new posts</label>
          <select data-fmt><option value="">format…</option>${formats.map((f) => `<option${f === r.format ? " selected" : ""}>${f}</option>`).join("")}</select>
          <span class="muted">added ${esc(r.added || "")}</span><button class="btn sm ghost" data-del>Remove</button></div>
      </div></div>`;
  };
  const on = refs.filter((r) => r.active !== false).length;
  VIEW.innerHTML = `<div class="head"><div><h1>Liked posts</h1><p>Save posts you like on Instagram. Every week's plan and posts copy their <b>style</b>: hook, pacing, text, colours. Never their content.</p></div></div>
  <div class="note small"><b>How:</b> 1. Paste the post link (Instagram: ⋯ → Copy link). 2. Add a screenshot, or a screen recording for reels: the Studio turns it into a 16-frame sheet Claude can read.
  Private posts can't be fetched, so a screenshot or recording is the safe way. 3. Tick what you like about it and add one line. ${on ? `<br><b>${on} active</b>: they go into the next planner and writer packs and the in-Studio AI.` : ""}</div>
  <div class="card"><form id="likedadd" class="liked-form">
    <div class="row"><input name="url" placeholder="https://www.instagram.com/reel/…" style="flex:2;min-width:240px">
      <select name="fmt"><option value="">Format (auto)</option>${formats.map((f) => `<option>${f}</option>`).join("")}</select>
      <label class="btn sm ghost">Screenshot / recording<input type="file" name="files" multiple accept="image/*,video/*" hidden></label><span class="small muted" data-fcount></span></div>
    <div class="aspects">${Object.entries(aspects).map(([a, d]) => `<label title="${esc(d)}"><input type="checkbox" name="aspects" value="${a}"> ${a}</label>`).join("")}</div>
    <div class="row"><input name="note" placeholder="What you like, in one line" style="flex:1"><button class="btn">Save liked post</button></div>
  </form></div>
  ${refs.length ? `<div class="liked-grid">${refs.map(card).join("")}</div>` : `<p class="muted">Nothing saved yet.</p>`}`;
  const f = $("#likedadd"); const fi = f.querySelector("input[type=file]");
  fi.onchange = () => f.querySelector("[data-fcount]").textContent = fi.files.length ? `${fi.files.length} file(s)` : "";
  f.onsubmit = async (e) => { e.preventDefault(); const b = f.querySelector("button.btn:not(.ghost)"); b.disabled = true; b.textContent = "Saving… (fetching the post)";
    try { const r = await api("/api/style-refs", { method: "POST", body: new FormData(f) });
      toast((r.files || []).some(isImg) ? "Saved" : "Saved. Couldn't fetch a picture of the post: add a screenshot so Claude can see it."); route(); }
    catch { b.disabled = false; b.textContent = "Save liked post"; } };
  $$(".liked").forEach((c) => {
    const id = c.dataset.id; const save = (body) => api(`/api/style-refs/${id}`, { json: body });
    c.querySelectorAll("[data-asp]").forEach((p) => p.onclick = async () => { p.classList.toggle("on");
      await save({ aspects: [...c.querySelectorAll("[data-asp].on")].map((x) => x.dataset.asp) }); });
    c.querySelector("[data-note]").onchange = async (e) => { await save({ note: e.target.value }); toast("Note saved"); };
    c.querySelector("[data-fmt]").onchange = (e) => save({ format: e.target.value });
    c.querySelector("[data-active]").onchange = async (e) => { await save({ active: e.target.checked }); c.classList.toggle("off", !e.target.checked); };
    c.querySelector("[data-del]").onclick = async () => { if (!confirm("Remove this liked post?")) return; await api(`/api/style-refs/${id}`, { method: "DELETE" }); route(); };
  });
}
