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
};
const SHORT = { client: "Client", showcase: "Inspiration", insight: "Insight", promo: "Offer", audit: "Audit", testimonial: "Testimonial" };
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
  $("#ready").innerHTML = [["meta", "Meta posting"], ["vercel", "Hosting (Vercel)"], ["claude", "Claude API"]]
    .map(([k, l]) => `<a href="#/settings"><span class="dot ${r[k] ? "ok" : "no"}"></span>${l}: ${r[k] ? "ready" : "not set"}</a>`).join("");
  return STATE;
}
const ROUTES = [
  [/^#?\/?$/, home], [/^#\/new(?:\?(.*))?$/, newView], [/^#\/p\/([^/?]+)(?:\/(\w+))?(?:\?(.*))?$/, projectView],
  [/^#\/pkg\/([^/?]+)$/, packageView], [/^#\/calendar$/, calendarView], [/^#\/results$/, resultsView], [/^#\/settings$/, settingsView],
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
    <a class="btn red" href="#/new">+ New content</a></div>
  ${failed.length ? `<div class="note red"><b>Posting problems:</b> ${failed.map((f) => `<a href="#/pkg/${f.pkg}">${esc(f.pkg)} · ${esc(f.id)}</a>: ${esc(f.error)}`).join("<br>")}</div>` : ""}
  <div class="cols">
    <section><h2>Needs you</h2>
      ${review.length ? review.map((p) => `<a class="card link" href="#/pkg/${p.name}" style="margin-bottom:10px"><div class="spread"><b>${esc(p.project)}</b>${badge("review", "Review")}</div><div class="small muted">${p.items.length} posts ready · approve to post</div></a>`).join("") : `<div class="empty">Nothing waiting for review.</div>`}
      ${upcoming.length ? `<h3 style="margin:18px 0 8px">Scheduled</h3><div class="card">${upcoming.slice(0, 8).map((u) => `<div class="spread small" style="padding:4px 0"><a href="#/pkg/${u.pkg}">${esc(u.project)} · ${esc(u.id)}</a><span class="muted">${fmtDate(u.schedule)}</span></div>`).join("")}<p class="small muted" style="margin:8px 0 0">Scheduled posts go out automatically while the Studio is open.</p></div>` : ""}
    </section>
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
      <label class="check"><input type="checkbox" name="consent" required> The client has given permission to post this</label>` }[kind];
    f.innerHTML = fx + `<div class="row" style="margin-top:20px"><button class="btn red" type="submit">Create</button><span class="small muted">${kind === "client" || kind === "showcase" ? "The Studio captures the website next (1–3 min)." : ""}</span></div>`;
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
    try {
      const r = await api("/api/projects", { json: body });
      if (video) {
        const fd = new FormData(); fd.append("file", video);
        await api(`/api/projects/${r.slug}/upload?dest=assets&rename=${encodeURIComponent(body.testimonial.video.split("/")[1])}`, { method: "POST", body: fd });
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
        b.append(form(sc, changed, 1, ["type", "beats", "bg", "in"]));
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
  const opts = priv ? [["reel", "Video"]] : [["reel", "Main reel"], ["cuts", "Short cuts (reel-*.json)"], ["covers", "Covers"], ["carousel", "Carousel"], ["stories", "Stories"], ["ads", "4:5 ad version"], ["lang", "Language versions"]];
  const qa = PROJ.qa.reel;
  T.innerHTML = `<div class="card" style="margin-bottom:24px"><h3>Render</h3>
    <div class="row" style="margin:10px 0">${opts.map(([k, l]) => `<label class="check" style="margin:0 14px 0 0"><input type="checkbox" value="${k}" ${["ads", "lang"].includes(k) ? "" : "checked"}> ${l}</label>`).join("")}</div>
    ${priv ? "" : `<div class="row"><label style="margin:0">Languages <span class="hint">(for language versions, e.g. hi)</span></label><input id="lang" style="width:120px" value="${esc((pj.languages || ["hi"]).join(","))}"></div>`}
    <div class="row" style="margin-top:14px"><button class="btn red" id="go">Render</button><span class="small muted">A 25-second reel takes about 3–8 minutes depending on your PC. You can keep working meanwhile.</span></div></div>
  ${qa ? `<div class="note ${qa.errors.length ? "red" : "green"}">Check: ${qa.errors.length} errors, ${qa.warnings.length} warnings. ${qa.errors.length ? `<a href="${projHash(slug, "edit")}">Fix in the editor</a>.` : ""}</div>` : ""}
  ${m.reel ? `<section><h2>Reel</h2><div class="media"><video src="${m.reel}?${Date.now()}" controls playsinline></video>${m.cuts.filter(Boolean).map((c) => `<video src="${c}?${Date.now()}" controls playsinline></video>`).join("")}${m.extras.filter(Boolean).map((c) => `<video src="${c}?${Date.now()}" controls playsinline></video>`).join("")}</div></section>` : `<div class="empty">Nothing rendered yet.</div>`}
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
  const priv = m.private; const re = refreshIf(`#/pkg/${name}`);
  const thumb = (i) => i.cover || (i.video && m.items.find((x) => x.cover)?.cover) || (i.images && i.images[0]) || (i.media && (i.media[0].type === "image" ? i.media[0].file : i.media[0].file.replace(/\.mp4$/, ".jpg"))) || "";
  const txtKey = (i) => ["caption", "description", "message"].find((k) => k in i);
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
      ${ready.vercel || m.hosted ? "" : `<div class="note small">Instagram needs the files online: add Vercel in <a href="#/settings">Settings</a> (Facebook works without it).</div>`}
      <p class="small muted">Items with a time post automatically at that time while the Studio is open (or with the GitHub schedule). Items without a time post when you press Post.</p>
      <div class="row"><button class="btn ghost sm" id="dry">Dry run</button><button class="btn sm" id="post" ${m.approved && ready.meta ? "" : "disabled"}>Post unscheduled now</button><button class="btn red sm" id="postall" ${m.approved && ready.meta ? "" : "disabled"}>Post everything now</button></div>
      <div class="row" style="margin-top:12px"><button class="btn ghost sm" id="host">${m.hosted ? "Re-upload online" : "Put online (Vercel)"}</button>
        ${m.slug && STATE.projects.find((p) => p.slug === m.slug)?.kind === "promo" ? `<button class="btn ghost sm" id="land">${r.landing ? "Rebuild landing page" : "Build landing page"}</button>` : ""}
        ${r.landing ? `<a class="btn ghost sm" href="${base}landing/index.html" target="_blank">Preview landing</a>` : ""}
        ${m.hosted ? `<a class="small" href="${esc(m.hosted.url || "")}${r.landing ? "/landing/" : ""}" target="_blank">${esc(m.hosted.url || "")}</a>` : ""}</div>
      ${r.landing && m.hosted ? `<p class="small muted">Put <code>${esc(m.hosted.url)}/landing/?src=ig-bio</code> in your bio. Each link's <code>src</code> shows up in the WhatsApp message.</p>` : ""}
    </div></div>
  <h2>Posts</h2><div class="card">${m.items.map((i) => {
    const k = txtKey(i); const p = pub[i.id] || {};
    const sch = (i.schedule || "").slice(0, 16);
    return `<div class="item" data-id="${i.id}"><div class="meta">${thumb(i) ? `<img src="${base}${thumb(i)}" style="width:100%;border-radius:8px;aspect-ratio:${i.kind === "carousel" || i.kind === "photos" ? "4/5" : "9/16"};object-fit:cover">` : ""}
        <b>${esc(i.id)}</b><span class="small muted">${esc(i.platform)} · ${esc(i.kind)}</span>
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
    ${rows.map((r) => `<tr><td><a href="#/pkg/${r.p}">${esc(r.p)}</a></td><td>${esc(r.id)}</td>${used.map((c) => `<td>${r.v[c] ?? ""}</td>`).join("")}<td class="small muted">${fmtDate(r.v.at)}</td></tr>`).join("")}</table></div>`;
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
  const SECRET = ["META_PAGE_TOKEN", "META_APP_SECRET", "VERCEL_TOKEN", "ANTHROPIC_API_KEY"];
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
    <div><div class="card" style="margin-bottom:20px"><h3>Hosting (Vercel)</h3><p class="small muted">Instagram fetches videos from a public link. The Studio uploads each package to your Vercel project. Also hosts offer landing pages.</p>
      ${inp("VERCEL_TOKEN", "Vercel token")}${inp("VERCEL_ORG_ID", "Org / team ID")}${inp("VERCEL_PROJECT_ID", "Project ID")}</div>
    <div class="card" style="margin-bottom:20px"><h3>Claude API (creative mode B)</h3><p class="small muted">Optional. Billed per use at console.anthropic.com, separate from your Claude plan. Mode A (chat) needs no key.</p>
      ${inp("ANTHROPIC_API_KEY", "API key")}<label>Model</label><select name="CLAUDE_MODEL">${["claude-sonnet-5-5", "claude-opus-5-5"].map((x) => `<option ${st.CLAUDE_MODEL === x || (!st.CLAUDE_MODEL && x === "claude-sonnet-5-5") ? "selected" : ""}>${x}</option>`).join("")}</select>
      <p class="small muted">Sonnet is fast and cheaper; Opus is the most capable.</p></div>
    <div class="card"><h3>WhatsApp</h3>${inp("WHATSAPP_NUMBER", "Business WhatsApp number", "(with country code)", "+91 98xxxxxxx")}<p class="small muted">Used in offer reels, captions and landing pages.</p></div></div>
  </div><div class="row" style="margin-top:20px"><button class="btn red">Save settings</button></div></form>`;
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

/* ------------------------------------------------------------------ boot */
(async () => {
  await loadState().catch(() => {});
  try { for (const j of await api("/api/jobs")) if (j.status === "running" || j.status === "queued") watch(j.id); } catch { }
  route();
})();
