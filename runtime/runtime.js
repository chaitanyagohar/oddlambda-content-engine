/* OddLambda Content Engine runtime.
 * Turns a storyboard (JSON) into a deterministic GSAP timeline that the renderer seeks frame by frame.
 * Everything is driven by timeline time: no Math.random, no real-time clocks, so renders are repeatable.
 */
(function () {
  const R = (window.OLR = { scenes: {}, transitions: {}, textFx: {} });
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  R.$ = $; R.$$ = $$;

  /* ---------- seeded PRNG (mulberry32) ---------- */
  R.rng = (seed) => { let a = seed >>> 0; return () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };
  const hash = (n) => { let x = Math.imul(n ^ 0x9E3779B9, 0x85EBCA6B); x ^= x >>> 13; x = Math.imul(x, 0xC2B2AE35); x ^= x >>> 16; return (x >>> 0) / 4294967296; };

  /* ---------- tiny markup: *accent*  ~outline~  _muted_  ^serif italic^  ---------- */
  const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  R.md = (s) => esc(s)
    .replace(/\*([^*]+)\*/g, '<em class="acc">$1</em>')
    .replace(/~([^~]+)~/g, '<span class="outl">$1</span>')
    .replace(/_([^_]+)_/g, '<span class="mut">$1</span>')
    .replace(/\^([^^]+)\^/g, '<span class="ser">$1</span>')
    .replace(/\n/g, "<br>");

  /* ---------- display type presets ---------- */
  const TYPE = {
    "archivo-cond": { f: '"Archivo"', w: 850, s: "72%", c: "uppercase", lh: 0.86, ls: "-0.01em" },
    "archivo-wide": { f: '"Archivo"', w: 900, s: "112%", c: "none", lh: 0.9, ls: "-0.035em" },
    "archivo": { f: '"Archivo"', w: 900, s: "100%", c: "none", lh: 0.9, ls: "-0.035em" },
    "anton": { f: '"Anton"', w: 400, s: "100%", c: "uppercase", lh: 0.92, ls: "0" },
    "bricolage": { f: '"Bricolage"', w: 800, s: "88%", c: "none", lh: 0.9, ls: "-0.045em" },
    "space": { f: '"Space"', w: 700, s: "100%", c: "none", lh: 0.92, ls: "-0.05em" },
    "serif": { f: '"Serif"', w: 400, s: "100%", c: "none", lh: 0.92, ls: "-0.015em" },
    "marcellus": { f: '"Marcellus"', w: 400, s: "100%", c: "none", lh: 0.98, ls: "-0.02em" },
    "geist": { f: '"Geist"', w: 800, s: "100%", c: "none", lh: 0.92, ls: "-0.05em" },
  };

  /* ---------- helpers for scenes ---------- */
  function h(tag, attrs = {}, html) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === "style" && typeof v === "object") Object.assign(el.style, v);
      else if (k === "class") el.className = v;
      else el.setAttribute(k, v);
    }
    if (html != null) el.innerHTML = html;
    return el;
  }
  R.h = h;

  /** Headline block: lines -> .disp with .ln > .in; auto-fits later. size in rem (10px @1080w). */
  function headline(lines, o = {}) {
    if (typeof lines === "string") lines = lines.split("\n");
    const el = h("div", { class: "disp " + (o.class || ""), "data-fit": "1", "data-size": o.size || 18, "data-maxh": o.maxh || "", style: o.align ? { textAlign: o.align } : null });
    el.style.fontSize = (o.size || 18) + "rem";
    lines.forEach((l, i) => {
      const ln = h("span", { class: "ln" }, `<span class="in">${R.md(l)}</span>`);
      if (o.lineSizes && o.lineSizes[i]) ln.style.fontSize = o.lineSizes[i] + "em";
      el.appendChild(ln);
    });
    return el;
  }

  /** shrink a .disp until every line fits its width (and optional max height) */
  function fit(el) {
    let fs = parseFloat(el.dataset.size) * R.u10;
    const maxH = el.dataset.maxh ? parseFloat(el.dataset.maxh) * R.u10 : 0;
    const lines = $$(".ln", el);
    for (let k = 0; k < 60; k++) {
      el.style.fontSize = fs + "px";
      const W = el.clientWidth;
      const over = lines.some((l) => l.scrollWidth > W + 1) || (maxH && el.scrollHeight > maxH + 1);
      if (!over) break;
      fs *= 0.965;
    }
  }

  function chip(text, kind = "") { return h("span", { class: "chip " + kind }, (kind.includes("noi") ? "" : "<i></i>") + R.md(text)); }

  /* ---------- text effects ---------- */
  function splitChars(el) {
    const walk = (n) => {
      if (n.nodeType === 3) {
        const frag = document.createDocumentFragment();
        for (const c of n.textContent) frag.appendChild(c === " " ? document.createTextNode(" ") : h("span", { class: "ch" }, esc(c)));
        n.replaceWith(frag);
      } else if (n.nodeType === 1 && !n.classList.contains("ch")) [...n.childNodes].forEach(walk);
    };
    walk(el);
    return $$(".ch", el);
  }
  R.textFx.rise = (tl, el, t, o) => tl.from($$(".ln>.in", el), { yPercent: 118, rotate: 3, duration: o.dur || 0.9, stagger: o.stagger ?? 0.1, ease: "expo.out" }, t);
  R.textFx.beat = (tl, el, t, o) => $$(".ln>.in", el).forEach((s, i) => tl.from(s, { yPercent: 120, duration: 0.7, ease: "expo.out" }, t + i * (o.beat || 0.5)));
  R.textFx.chars = (tl, el, t, o) => { const cs = []; $$(".ln>.in", el).forEach((s) => cs.push(...splitChars(s))); tl.from(cs, { yPercent: 110, opacity: 0, rotate: 8, duration: 0.7, stagger: o.stagger ?? 0.022, ease: "expo.out" }, t); };
  R.textFx.blur = (tl, el, t, o) => tl.from($$(".ln>.in", el), { filter: "blur(24px)", opacity: 0, y: 40, duration: 0.9, stagger: o.stagger ?? 0.12, ease: "power3.out" }, t);
  R.textFx.stamp = (tl, el, t, o) => tl.from($$(".ln>.in", el), { scale: 1.8, opacity: 0, duration: 0.55, stagger: o.stagger ?? (o.beat || 0.5), ease: "expo.out", transformOrigin: "left 60%" }, t);
  R.textFx.scramble = (tl, el, t, o) => {
    const glyphs = "ABCDEFGHJKLMNPQRSTUVWXYZ0123456789#%&*+=/<>";
    const nodes = []; const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    while (tw.nextNode()) nodes.push({ n: tw.currentNode, s: tw.currentNode.textContent });
    const total = nodes.reduce((a, b) => a + b.s.length, 0); const st = { p: 0 };
    const render = () => {
      let idx = 0; const rev = st.p * total; const frame = Math.floor(st.p * 40);
      nodes.forEach((o2) => { let out = ""; for (const c of o2.s) { out += idx < rev || c === " " ? c : glyphs[Math.floor(hash(idx * 131 + frame) * glyphs.length)]; idx++; } o2.n.textContent = out; });
    };
    tl.fromTo(st, { p: 0 }, { p: 1, duration: o.dur || 1.1, ease: "power1.inOut", onUpdate: render, immediateRender: true, onStart: render }, t);
    tl.from(el, { opacity: 0, duration: 0.2 }, t);
  };
  R.textIn = (tl, el, t, fx = "rise", o = {}) => { if (!el) return; (R.textFx[fx] || R.textFx.rise)(tl, el, t, o); };

  /* ---------- transitions (incoming scene `el`, previous `prev`, cut time `t`) ---------- */
  const TX = R.transitions;
  TX.none = { lead: 0 };
  TX.cut = { lead: 0, run: (tl, el, prev, t) => tl.fromTo("#flash", { opacity: 0.85 }, { opacity: 0, duration: 0.3, ease: "power2.out", immediateRender: false }, t) };
  TX.fade = { lead: 0.35, run: (tl, el, prev, t) => tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: 0.45, ease: "power1.inOut", immediateRender: false }, t - 0.35) };
  TX.circle = { lead: 0.15, run: (tl, el, prev, t, o) => tl.fromTo(el, { clipPath: `circle(0% at ${o.at || "50% 55%"})` }, { clipPath: `circle(125% at ${o.at || "50% 55%"})`, duration: 0.75, ease: "power3.inOut", immediateRender: false }, t - 0.15) };
  const inset = (from) => ({ lead: 0.2, run: (tl, el, prev, t) => tl.fromTo(el, { clipPath: from }, { clipPath: "inset(0% 0% 0% 0%)", duration: 0.65, ease: "expo.inOut", immediateRender: false }, t - 0.2) });
  TX.wipeUp = inset("inset(100% 0% 0% 0%)"); TX.wipeDown = inset("inset(0% 0% 100% 0%)");
  TX.wipeLeft = inset("inset(0% 0% 0% 100%)"); TX.wipeRight = inset("inset(0% 100% 0% 0%)");
  TX.split = inset("inset(50% 0% 50% 0%)");
  TX.iris = { lead: 0.2, run: (tl, el, prev, t) => tl.fromTo(el, { clipPath: "inset(42% 38% 42% 38% round 60px)" }, { clipPath: "inset(0% 0% 0% 0% round 0px)", duration: 0.7, ease: "expo.inOut", immediateRender: false }, t - 0.2) };
  TX.diag = { lead: 0.2, run: (tl, el, prev, t) => tl.fromTo(el, { clipPath: "polygon(0% 100%, 0% 100%, 0% 100%)" }, { clipPath: "polygon(0% -115%, 215% 100%, 0% 100%)", duration: 0.75, ease: "power3.inOut", immediateRender: false }, t - 0.2) };
  TX.push = { lead: 0.25, run: (tl, el, prev, t) => { tl.fromTo(el, { xPercent: 100 }, { xPercent: 0, duration: 0.65, ease: "expo.inOut", immediateRender: false }, t - 0.25); if (prev) tl.fromTo(prev, { xPercent: 0 }, { xPercent: -35, duration: 0.65, ease: "expo.inOut", immediateRender: false }, t - 0.25); } };
  TX.pushUp = { lead: 0.25, run: (tl, el, prev, t) => { tl.fromTo(el, { yPercent: 100 }, { yPercent: 0, duration: 0.65, ease: "expo.inOut", immediateRender: false }, t - 0.25); if (prev) tl.fromTo(prev, { yPercent: 0 }, { yPercent: -30, duration: 0.65, ease: "expo.inOut", immediateRender: false }, t - 0.25); } };
  TX.zoom = { lead: 0, run: (tl, el, prev, t) => { tl.fromTo(el, { scale: 1.35, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, t); if (prev) tl.fromTo(prev, { scale: 1 }, { scale: 0.85, duration: 0.6, ease: "expo.out", immediateRender: false }, t); } };
  TX.whip = { lead: 0.2, run: (tl, el, prev, t) => { tl.fromTo(el, { xPercent: 70, filter: "blur(40px)" }, { xPercent: 0, filter: "blur(0px)", duration: 0.5, ease: "expo.out", immediateRender: false }, t - 0.2); if (prev) tl.fromTo(prev, { xPercent: 0, filter: "blur(0px)" }, { xPercent: -70, filter: "blur(40px)", duration: 0.4, ease: "expo.in", immediateRender: false }, t - 0.4); } };
  const bars = (n, color) => ({ lead: 0, run: (tl, el, prev, t, o, ctx) => {
    const ov = h("div", { class: "tx" }); for (let i = 0; i < n; i++) ov.appendChild(h("b", { style: { background: color || o.color || "var(--accent)" } }));
    ctx.stage.appendChild(ov); const bs = $$("b", ov);
    tl.set(bs, { scaleY: 0, transformOrigin: "50% 100%" }, 0);
    tl.to(bs, { scaleY: 1, duration: 0.32, stagger: 0.03, ease: "power3.in" }, t - 0.32 - 0.03 * (n - 1));
    tl.set(bs, { transformOrigin: "50% 0%" }, t);
    tl.to(bs, { scaleY: 0, duration: 0.4, stagger: 0.03, ease: "power3.out" }, t);
  } });
  TX.blinds = bars(6); TX.slab = bars(1); TX.blinds.pre = 0.55; TX.slab.pre = 0.4; TX.whip.pre = 0.45;

  /* ---------- festive particle layers (deterministic; animated per scene in boot via .fl data) ---------- */
  let fxSeed = 1;
  const rnd = () => hash(fxSeed++ * 7919);
  const dot = (l, st, data) => { const d = h("i", { class: "fl", style: Object.assign({ position: "absolute", display: "block" }, st) }); Object.entries(data).forEach(([k, v]) => (d.dataset[k] = v)); l.appendChild(d); return d; };
  const FESTIVE = {
    diyas: (l) => { for (let i = 0; i < 26; i++) { const sz = 0.8 + rnd() * 2.6; dot(l, { left: rnd() * 100 + "%", top: 40 + rnd() * 70 + "%", width: sz + "rem", height: sz + "rem", borderRadius: "50%", background: "radial-gradient(circle, #FFE7A3 0%, #F2A33A 45%, rgba(242,163,58,0) 72%)", filter: "blur(.15rem)", opacity: 0.55 + rnd() * 0.45 }, { dy: -(30 + rnd() * 50) + "rem", dx: (rnd() - 0.5) * 8 + "rem" }); } },
    sparkle: (l) => { for (let i = 0; i < 22; i++) { const sz = 0.6 + rnd() * 1.6; dot(l, { left: rnd() * 100 + "%", top: rnd() * 100 + "%", width: sz + "rem", height: sz + "rem", background: "var(--accent)", clipPath: "polygon(50% 0,61% 39%,100% 50%,61% 61%,50% 100%,39% 61%,0 50%,39% 39%)", opacity: 0.8 }, { tw: 1, rot: 90 }); } },
    snow: (l) => { for (let i = 0; i < 40; i++) { const sz = 0.4 + rnd() * 1.2; dot(l, { left: rnd() * 100 + "%", top: -10 + rnd() * 60 + "%", width: sz + "rem", height: sz + "rem", borderRadius: "50%", background: "#fff", opacity: 0.5 + rnd() * 0.5 }, { dy: 40 + rnd() * 50 + "rem", dx: (rnd() - 0.5) * 10 + "rem" }); } },
    confetti: (l) => { const cols = ["var(--accent)", "var(--accent2)", "#ffffff", "#FFD166", "#06D6A0"]; for (let i = 0; i < 46; i++) { dot(l, { left: rnd() * 100 + "%", top: -15 + rnd() * 50 + "%", width: 0.8 + rnd() * 1.2 + "rem", height: 1.6 + rnd() * 1.6 + "rem", background: cols[i % cols.length], borderRadius: ".3rem" }, { dy: 60 + rnd() * 60 + "rem", dx: (rnd() - 0.5) * 16 + "rem", rot: (rnd() - 0.5) * 720 }); } },
    holi: (l) => { const cols = ["#FF3D8B", "#FFC300", "#2C7BE5", "#22C55E", "#A855F7", "#FF7A1A"]; for (let i = 0; i < 9; i++) { const sz = 30 + rnd() * 50; dot(l, { left: rnd() * 100 - 20 + "%", top: rnd() * 100 - 15 + "%", width: sz + "rem", height: sz + "rem", borderRadius: "50%", background: `radial-gradient(circle, ${cols[i % cols.length]} 0%, rgba(255,255,255,0) 65%)`, opacity: 0.55, mixBlendMode: "multiply" }, { burst: 1 }); } },
    tricolor: (l) => { [["#FF7A1A", "-8%"], ["#FFFFFF", "28%"], ["#138808", "64%"]].forEach(([c, top]) => dot(l, { left: "-30%", right: "-30%", top, height: "26%", background: `linear-gradient(90deg, rgba(0,0,0,0), ${c} 30%, ${c} 70%, rgba(0,0,0,0))`, opacity: 0.22, transform: "rotate(-12deg)" }, { dx: "6rem" })); },
  };
  R.FESTIVE = FESTIVE;

  /* ---------- background fx ---------- */
  function fxLayer(kind, el) {
    if (!kind || kind === "none") return null;
    const kinds = String(kind).split(" ");
    const out = [];
    kinds.forEach((k) => {
      let l;
      if (k === "lanes") l = h("div", { class: "fx-lanes" });
      else if (k === "rings") { l = h("div", { class: "layer fx-rings" }); for (let i = 1; i <= 6; i++) l.appendChild(h("i", { class: "rg", style: { width: i * 26 + "rem", height: i * 26 + "rem" } })); }
      else if (FESTIVE[k]) { l = h("div", { class: "layer fx-" + k }); FESTIVE[k](l); }
      else l = h("div", { class: "layer fx-" + k });
      el.appendChild(l); out.push(l);
    });
    return out;
  }

  /* ---------- boot ---------- */
  R.boot = async function (sb, opts = {}) {
    const [W, H] = sb.size || [1080, 1920];
    R.W = W; R.H = H; R.u10 = W / 108; // px per rem
    document.documentElement.style.fontSize = R.u10 + "px";
    const stage = $("#stage"); stage.style.width = W + "px"; stage.style.height = H + "px";
    document.body.style.width = W + "px"; document.body.style.height = H + "px";
    const root = document.documentElement.style;
    const P = Object.assign({ ink: "#0D0D0D", paper: "#F3F2EE", accent: "#E3202C", accent2: "#7E0A12" }, sb.palette || {});
    for (const [k, v] of Object.entries(P)) root.setProperty("--" + k, v);
    const ratio = H / W;
    const safe = Object.assign(ratio > 1.7 ? { t: 26, b: 38, x: 8 } : ratio > 1.15 ? { t: 14, b: 10, x: 8 } : { t: 9, b: 9, x: 8 }, sb.safe || {});
    const hudT = safe.hud ?? (ratio > 1.7 ? 11 : 4.6); root.setProperty("--hudT", hudT + "rem"); root.setProperty("--hudB", hudT + 6 + "rem");
    root.setProperty("--safeT", safe.t + "rem"); root.setProperty("--safeB", safe.b + "rem"); root.setProperty("--padX", safe.x + "rem");
    const ty = TYPE[(sb.type && sb.type.display) || "archivo-cond"] || TYPE["archivo-cond"];
    root.setProperty("--disp-font", ty.f); root.setProperty("--disp-weight", ty.w); root.setProperty("--disp-stretch", ty.s);
    root.setProperty("--disp-case", ty.c); root.setProperty("--disp-lh", ty.lh); root.setProperty("--disp-ls", ty.ls);
    root.setProperty("--text-font", (sb.type && sb.type.text) || "Archivo");

    const base = opts.base || ""; const brandBase = opts.brandBase || "";
    const src = (p) => !p ? "" : /^(https?:|file:|data:)/.test(p) ? p : p.startsWith("@brand/") ? brandBase + p.slice(7) : base + p;
    R.src = src;
    const brand = sb.brand || {};
    const beat = 60 / (sb.bpm || 120);
    const scenes = sb.scenes || [];
    const D = scenes.map((s) => (s.beats ? s.beats * beat : s.dur || 3));
    const T = []; { let t = sb.start || 0; for (const d of D) { T.push(t); t += d; } }
    const TOTAL = T.length ? T[T.length - 1] + D[D.length - 1] : 1;

    const ctx = { W, H, beat, stage, brand, src, md: R.md, h, headline, chip, sb, rng: R.rng(sb.seed || 7), $, $$ };
    R.ctx = ctx;

    /* HUD */
    let hud = null;
    if (sb.hud && sb.hud !== false) {
      const hu = sb.hud === true ? {} : sb.hud;
      hud = h("div", { id: "hud", class: "mono" }, `<div class="brand">${brand.markLight ? `<img src="${src(brand.markLight)}" alt="">` : ""}<span>${R.md(hu.label || (brand.name || "") + " / Work")}</span></div><span>${hu.counter === false ? "" : `<b id="hudN">01</b> / ${String(scenes.length).padStart(2, "0")}`}</span>`);
      stage.appendChild(hud);
      if (hu.progress !== false) stage.appendChild(h("div", { id: "hudbar" }, "<b></b>"));
    }
    stage.appendChild(h("div", { id: "flash" }));

    /* build scenes */
    const built = scenes.map((spec, i) => {
      const bg = spec.bg || "ink";
      const el = h("section", { class: "sc bg-" + (bg.startsWith("#") ? "custom" : bg), id: "s" + (i + 1) });
      if (bg.startsWith("#")) { el.style.background = bg; el.classList.add(spec.tone === "light" ? "bg-paper" : "bg-ink"); el.style.background = bg; }
      el.style.zIndex = i + 1;
      const fx = fxLayer(spec.fx, el);
      const safeEl = h("div", { class: "safe" }); el.appendChild(safeEl);
      stage.appendChild(el);
      const S = R.scenes[spec.type];
      if (!S) throw new Error("Unknown scene type: " + spec.type);
      const api = S(spec, Object.assign({}, ctx, { el, safe: safeEl, fx, index: i, dur: D[i], t0: T[i] })) || {};
      return { el, spec, api, fx };
    });

    /* wait for media and fonts */
    const urls = new Set();
    $$("img", stage).forEach((im) => urls.add(im.src));
    $$("[data-bg]", stage).forEach((d) => urls.add(d.dataset.bg));
    await Promise.all([...urls].filter(Boolean).map((u) => new Promise((res) => { const im = new Image(); im.onload = im.onerror = () => res(); im.src = u; if (im.decode) im.decode().then(res, res); })));
    await Promise.all(['"Archivo"', '"Mono"', '"Serif"', '"Marcellus"', '"Anton"', '"Bricolage"', '"Space"', '"Geist"'].map((f) => document.fonts.load(`700 40px ${f}`).catch(() => 0)));
    await document.fonts.load('italic 400 40px "Serif"').catch(() => 0);
    await document.fonts.load('700 40px "Devanagari"', "क").catch(() => 0);
    /* video clips (testimonials, screen recordings): wait until each can show a frame */
    R.clips = $$("video[data-clip]", stage).map((v) => ({ v, scene: +v.dataset.scene, srcStart: +(v.dataset.srcStart || 0), rate: +(v.dataset.rate || 1) }));
    await Promise.all(R.clips.map(({ v }) => new Promise((res) => { if (v.readyState >= 2) return res(); v.addEventListener("loadeddata", res, { once: true }); v.addEventListener("error", res, { once: true }); setTimeout(res, 8000); v.load(); })));
    await document.fonts.ready;

    /* layout: fit headlines, then let scenes measure */
    built.forEach((b) => { b.el.style.visibility = "visible"; });
    $$("[data-fit]", stage).forEach(fit);
    built.forEach((b) => b.api.layout && b.api.layout());
    built.forEach((b) => { b.el.style.visibility = ""; });

    /* timeline */
    const tl = gsap.timeline({ paused: true, defaults: { ease: "expo.out" } });
    built.forEach((b, i) => {
      const t = T[i]; const tr = TX[b.spec.in || (i === 0 ? "none" : "cut")] || TX.cut;
      const start = Math.max(0, t - (tr.lead || 0));
      const end = i < built.length - 1 ? T[i + 1] + 0.75 : TOTAL + 1;
      tl.set(b.el, { visibility: "visible" }, start === 0 ? 0 : start).set(b.el, { visibility: "hidden" }, end);
      if (i === 0 && start === 0) gsap.set(b.el, { visibility: "visible" });
      if (tr.run && i > 0) tr.run(tl, b.el, built[i - 1].el, t, b.spec.inOpts || {}, ctx);
      if (b.spec.drift !== false && !b.spec.noDrift) tl.fromTo($(".safe", b.el), { scale: 1 }, { scale: 1.025, duration: D[i] + 0.6, ease: "none", immediateRender: false }, t);
      b.api.anim && b.api.anim(tl, t, D[i]);
      (b.fx || []).forEach((layer) => $$(".fl", layer).forEach((d, k) => {
        const life = D[i] + 1.2, t0 = Math.max(0, t - 0.5);
        if (d.dataset.burst) tl.fromTo(d, { scale: 0.2, opacity: 0 }, { scale: 1, opacity: 0.55, duration: 1.2 + (k % 4) * 0.2, ease: "expo.out", immediateRender: false }, t + (k % 5) * 0.12);
        else if (d.dataset.tw) tl.fromTo(d, { scale: 0, rotate: 0 }, { scale: 1, rotate: 90, duration: 0.6, yoyo: true, repeat: Math.max(1, Math.floor(life / 1.2)), ease: "sine.inOut", immediateRender: false }, t0 + (k % 7) * 0.17);
        else tl.fromTo(d, { y: 0, x: 0, rotate: 0 }, { y: d.dataset.dy || 0, x: d.dataset.dx || 0, rotate: +(d.dataset.rot || 0), duration: life, ease: "none", immediateRender: false }, t0);
      }));
    });
    if (hud) {
      const tone = (i) => { const bg = scenes[i].bg || "ink"; return bg === "paper" || (bg.startsWith("#") && scenes[i].tone === "light"); };
      tl.eventCallback("onUpdate", () => {
        const ct = tl.time(); let n = 0; for (let i = 0; i < T.length; i++) if (ct >= T[i] + 0.25) n = i;
        const dark = tone(n); const c = dark ? "#0D0D0D" : "#ffffff";
        const N = $("#hudN"); if (N) N.textContent = String(n + 1).padStart(2, "0");
        hud.style.color = c; const bar = $("#hudbar"); if (bar) { bar.style.color = c; bar.style.background = dark ? "rgba(0,0,0,.15)" : "rgba(255,255,255,.25)"; }
        const im = $("img", hud); if (im && brand.mark && brand.markLight) { const want = src(dark ? brand.mark : brand.markLight); if (im.getAttribute("src") !== want) im.setAttribute("src", want); }
      });
      tl.fromTo(hud, { opacity: 0 }, { opacity: 1, duration: 0.6 }, (sb.hud.fadeIn ?? 0.3));
      if ($("#hudbar b")) tl.fromTo("#hudbar b", { scaleX: 0 }, { scaleX: 1, ease: "none", duration: TOTAL }, 0);
      const hideAt = sb.hud.hideFromScene ? T[sb.hud.hideFromScene - 1] + 0.2 : T[T.length - 1] + 0.2;
      tl.to([hud, "#hudbar"].filter(Boolean), { opacity: 0, duration: 0.5 }, hideAt);
    }
    /* word-by-word captions: from voice-over timings, or spread over each scene's caption */
    if (sb.subs) {
      const so = sb.subs === true ? {} : sb.subs;
      const voiced = scenes.some((s) => s.voWords && s.voWords.length);
      const clean = (x) => String(x || "").replace(/[*~^_]/g, "");
      const words = (sb.subsWords || []).map((w) => ({ w: clean(w.w), a: w.t0, b: w.t1 }));
      if (!words.length) scenes.forEach((s, i) => {
        if (s.subs === false) return;
        if (s.voWords && s.voWords.length) s.voWords.forEach((w) => words.push({ w: clean(w.w), a: T[i] + w.t0, b: T[i] + w.t1 }));
        else if (!voiced && (s.caption || s.lines)) {
          const ws = clean(s.caption || (s.lines || []).join(" ")).split(/\s+/).filter(Boolean);
          const a0 = T[i] + 0.35, span = Math.max(0.6, D[i] - 0.7);
          ws.forEach((w, k) => words.push({ w, a: a0 + (span * k) / ws.length, b: a0 + (span * (k + 1)) / ws.length }));
        }
      });
      const per = so.words || 3, chunks = [];
      for (let k = 0; k < words.length; ) {
        const c = [words[k]]; k++;
        while (k < words.length && c.length < per && words[k].a - c[c.length - 1].b < 0.35 && (c.map((x) => x.w).join(" ") + words[k].w).length < 22) { c.push(words[k]); k++; }
        chunks.push(c);
      }
      const box = h("div", { id: "subs", class: "pos-" + (so.pos || "bottom") + (so.box === false ? " nobox" : "") });
      stage.appendChild(box);
      let last = "";
      const draw = (ct) => {
        let html = "";
        for (let j = 0; j < chunks.length; j++) {
          const c = chunks[j], end = Math.min(c[c.length - 1].b + 0.25, j + 1 < chunks.length ? chunks[j + 1][0].a : 1e9);
          if (ct >= c[0].a - 0.04 && ct < end) { html = c.map((x) => `<span class="${ct >= x.a - 0.04 ? "on" : ""}${ct >= x.a - 0.04 && ct < x.b + 0.05 ? " now" : ""}">${x.w}</span>`).join(" "); break; }
        }
        if (html !== last) { box.innerHTML = html; box.style.opacity = html ? 1 : 0; last = html; }
      };
      tl.to({ v: 0 }, { v: 1, duration: TOTAL, ease: "none", onUpdate: () => draw(tl.time()) }, 0);
      R.subs = { words, chunks };
    }
    tl.set({}, {}, TOTAL);
    R.tl = tl;
    window.seek = (s) => { tl.time(Math.min(s, TOTAL - 1e-4), false); };
    /** seek + set every visible video to the matching frame (used by the renderer) */
    window.seekAsync = async (s) => {
      window.seek(s);
      await Promise.all((R.clips || []).map(({ v, scene, srcStart, rate }) => {
        const t0 = T[scene], t1 = t0 + D[scene];
        if (s < t0 - 0.8 || s > t1 + 0.8) return null;
        const want = Math.max(0, Math.min((v.duration || 1e9) - 0.05, srcStart + Math.max(0, s - t0) * rate));
        if (Math.abs(v.currentTime - want) < 0.004) return null;
        return new Promise((res) => { const done = () => res(); v.addEventListener("seeked", done, { once: true }); setTimeout(done, 3000); v.currentTime = want; });
      }));
    };
    window.seek(0);
    const info = { total: TOTAL, times: T, durs: D, settle: T.map((t, i) => { const nx = scenes[i + 1]; const tr = nx ? (TX[nx.in || "cut"] || TX.cut) : null; const pre = tr ? Math.max(tr.lead || 0, tr.pre || 0) : 0; return t + D[i] - pre - 0.06; }), size: [W, H] };
    window.REEL = info;
    return info;
  };

  /** Quality check run by the renderer: text/elements leaving the canvas or colliding at a scene's settle time. */
  R.audit = function (i) {
    const sc = $("#s" + (i + 1)); if (!sc) return [];
    const out = []; const W = R.W, H = R.H; const m = 6;
    $$(".disp .ln, .body, .chip, .pill, .small, .kicker", sc).forEach((el) => {
      const r = el.getBoundingClientRect(); if (!r.width) return;
      for (let a = el; a && a !== sc; a = a.parentElement) { const st = getComputedStyle(a); if (+st.opacity === 0 || st.visibility === 'hidden') return; }
      const cs = getComputedStyle(el);
      if (r.left < m || r.right > W - m || r.top < m || r.bottom > H - m) out.push({ scene: i + 1, issue: "outside-canvas", text: el.textContent.trim().slice(0, 40) });
      if (el.classList.contains("ln") && el.scrollWidth > el.clientWidth + 2 && cs.overflow === "hidden") out.push({ scene: i + 1, issue: "line-clipped", text: el.textContent.trim().slice(0, 40) });
    });
    return out;
  };
})();
