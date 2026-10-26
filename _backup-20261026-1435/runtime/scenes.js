/* OddLambda Content Engine — scene library.
 * Each scene: (spec, c) => { layout?(), anim(tl, t, d) }.  c.safe is the content column inside the safe area.
 * Sizes are in rem (1rem = 10px on a 1080px-wide canvas). Every headline auto-fits its width.
 * See docs/SCENES.md for the parameters of each type.
 */
(function () {
  const R = window.OLR, S = R.scenes, h = R.h, $ = R.$, $$ = R.$$;
  const T = (tl, el, t, fx, o) => R.textIn(tl, el, t, fx, o || {});
  const add = (parent, el) => (el && parent.appendChild(el), el);
  const mid = (c, cls = "") => add(c.safe, h("div", { class: "mid " + cls }));

  /** kicker / chip / headline / body, in that order; returns refs */
  function block(c, spec, o = {}) {
    const r = {};
    const wrap = add(o.into || c.safe, h("div", { class: "blk", style: { display: "flex", flexDirection: "column", gap: "2.8rem", alignItems: o.center ? "center" : "flex-start", textAlign: o.center ? "center" : "left" } }));
    if (spec.kicker) r.kicker = add(wrap, h("p", { class: "mono kicker" }, R.md(spec.kicker)));
    if (spec.chip) r.chip = add(wrap, h("div", {}, c.chip(spec.chip, spec.chipKind || (o.chipKind ?? "a")).outerHTML));
    if (spec.lines) { r.head = add(wrap, c.headline(spec.lines, { size: spec.size || o.size || 18, maxh: spec.maxh || o.maxh, lineSizes: spec.lineSizes, align: o.center ? "center" : null })); r.head.style.width = "100%"; }
    if (spec.body) r.body = add(wrap, h("p", { class: "body" }, R.md(spec.body)));
    if (spec.small) r.small = add(wrap, h("p", { class: "small mono" }, R.md(spec.small)));
    r.wrap = wrap;
    return r;
  }
  function blockIn(tl, r, t, spec, o = {}) {
    let k = t;
    if (r.kicker) { tl.from(r.kicker, { opacity: 0, y: 20, duration: 0.6, ease: "power2.out" }, k); k += 0.1; }
    if (r.chip) { tl.from(r.chip, { opacity: 0, y: -30, duration: 0.6, ease: "expo.out" }, k); k += 0.15; }
    if (r.head) { T(tl, r.head, k + (o.headDelay || 0), spec.textFx || o.fx || "rise", { stagger: spec.stagger ?? o.stagger ?? 0.12 }); }
    const n = r.head ? $$(".ln", r.head).length : 0;
    const after = k + (o.bodyDelay ?? (0.5 + n * 0.14));
    if (r.body) tl.from(r.body, { opacity: 0, y: 40, duration: 0.8, ease: "power3.out" }, after);
    if (r.small) tl.from(r.small, { opacity: 0, y: 20, duration: 0.6, ease: "power2.out" }, after + 0.15);
    return after;
  }
  const img = (c, p, cls = "", st) => h("img", { src: c.src(p), class: cls, style: st, alt: "" });

  /* devices */
  function browser(c, image, url) {
    const el = h("div", { class: "browser" });
    el.appendChild(h("span", { class: "url" }, R.md(url || "")));
    const vp = add(el, h("div", { class: "vp" }));
    const im = add(vp, img(c, image));
    return { el, vp, im };
  }
  function phone(c, image) {
    const el = h("div", { class: "phone" }, '<div class="notch"></div>');
    const scr = add(el, h("div", { class: "scr" }));
    const im = add(scr, img(c, image));
    return { el, scr, im };
  }
  /** place a device of known aspect (w/h) inside box (mid), max fraction of width, alignment */
  function place(el, box, aspect, o = {}) {
    const bw = box.clientWidth, bh = box.clientHeight;
    let w = bw * (o.maxW || 1), hh = w / aspect;
    if (hh > bh * (o.maxH || 1)) { hh = bh * (o.maxH || 1); w = hh * aspect; }
    el.style.width = w + "px"; el.style.height = hh + "px";
    const ax = o.ax ?? 0.5, ay = o.ay ?? 0.5;
    el.style.left = (bw - w) * ax + (o.dx || 0) + "px"; el.style.top = (bh - hh) * ay + (o.dy || 0) + "px";
    return { w, h: hh };
  }
  const PHONE_AR = 0.475;            // outer phone incl. bezel
  const browserAR = (vpAR, w) => 1 / (1 / vpAR + 46 / w);

  /* ================= scenes ================= */

  S.hook = (spec, c) => {
    c.safe.style.justifyContent = spec.valign || "center";
    const r = block(c, spec, { size: 20, chipKind: "a" });
    return { anim(tl, t, d) { blockIn(tl, r, t + 0.2, spec, { fx: "rise", stagger: 0.18 }); tl.fromTo(r.wrap, { scale: 1 }, { scale: 1.04, duration: d, ease: "none", transformOrigin: "left center", immediateRender: false }, t); } };
  };

  S.logoReveal = (spec, c) => {
    c.safe.style.justifyContent = "center"; c.safe.style.alignItems = "center";
    const m = add(c.safe, img(c, spec.mark || (spec.light ? c.brand.markLight : c.brand.mark), "", { width: (spec.markSize || 26) + "rem" }));
    const w = c.brand.word ? add(c.safe, img(c, spec.light ? c.brand.wordLight : c.brand.word, "", { width: "80%" })) : null;
    const tg = c.brand.tag ? add(c.safe, img(c, spec.light ? c.brand.tagLight : c.brand.tag, "", { width: "60%" })) : null;
    return { anim(tl, t) { tl.from(m, { scale: 0, rotate: -90, duration: 0.9, ease: "back.out(1.8)" }, t + 0.15); if (w) tl.from(w, { clipPath: "inset(0 100% 0 0)", duration: 1, ease: "expo.inOut" }, t + 0.45); if (tg) tl.from(tg, { opacity: 0, y: 20, duration: 0.7 }, t + 1.1); } };
  };

  S.collab = (spec, c) => {
    c.safe.style.justifyContent = "center";
    const row = add(c.safe, h("div", { style: { display: "flex", justifyContent: "center", alignItems: "center", gap: "6rem" } }));
    const side = (o) => {
      if (!o) return null;
      if (o.img) { const box = h("div", { style: o.card ? { width: "30rem", height: "30rem", borderRadius: "4rem", background: "#fff", display: "grid", placeItems: "center", boxShadow: "0 3rem 6rem rgba(0,0,0,.12)" } : {} }); box.appendChild(img(c, o.img, "", { width: o.card ? "27rem" : (o.size || 26) + "rem" })); return add(row, box); }
      return add(row, h("div", { class: "disp", style: { fontSize: (o.size || 9) + "rem" } }, R.md(o.text)));
    };
    const a = side(spec.left || { img: c.brand.mark }); const x = add(row, h("span", { class: "disp acc", style: { fontSize: "15rem", fontFamily: "Archivo", fontWeight: 900 } }, "×")); const b = side(spec.right);
    const r = block(c, spec, { center: true, size: 11.8 });
    return { anim(tl, t) { tl.from(a, { x: -300, rotate: -20, opacity: 0, duration: 0.9 }, t + 0.15); if (b) tl.from(b, { x: 300, rotate: 20, opacity: 0, duration: 0.9 }, t + 0.15); tl.from(x, { scale: 0, rotate: -180, duration: 0.8, ease: "back.out(2)" }, t + 0.4); blockIn(tl, r, t + 0.5, spec, { stagger: 0.12 }); } };
  };

  S.statement = (spec, c) => {
    c.safe.style.justifyContent = spec.valign || "center";
    const r = block(c, spec, { size: 23, chipKind: "noi" });
    return { anim(tl, t) { blockIn(tl, r, t + 0.2, spec, { fx: "beat", bodyDelay: 0.4 + ($$(".ln", r.head || h("i")).length) * 0.5 }); } };
  };

  S.browser = (spec, c) => {
    const top = spec.titlePos !== "bottom";
    let bgw = null;
    if (spec.bgWord) { bgw = add(c.el, h("div", { class: "disp outl", style: { position: "absolute", left: "8rem", top: "22%", fontSize: "40rem", whiteSpace: "nowrap", "--fg": "rgba(128,128,128,.35)", zIndex: 0 } }, R.md(spec.bgWord))); c.el.insertBefore(bgw, c.safe); }
    let r = top ? block(c, spec, { size: 12 }) : null;
    const m = mid(c);
    const b = browser(c, spec.image, spec.url); m.appendChild(b.el);
    if (!top) r = block(c, spec, { size: 12 });
    return {
      layout() { const ar = browserAR(spec.vpAspect || 1.6, m.clientWidth); place(b.el, m, ar, { maxW: spec.width || 1 }); },
      anim(tl, t, d) {
        if (spec.motion === "tilt") tl.fromTo(b.el, { rotateX: 32, y: 260, scale: 1.25, transformPerspective: 1600 }, { rotateX: 0, y: 0, scale: 1, duration: 1.3, ease: "expo.out", immediateRender: false }, t);
        else tl.fromTo(b.el, { scale: 1.9, rotateX: 30, y: 200, transformPerspective: 1600 }, { scale: 1, rotateX: 0, y: 0, duration: 1.4, ease: "expo.out", immediateRender: false }, t);
        tl.to(b.el, { scale: 1.05, duration: Math.max(0.5, d - 1.4), ease: "none" }, t + 1.4);
        if (spec.scroll) { const dist = Math.max(0, b.im.getBoundingClientRect().height - b.vp.clientHeight) * spec.scroll; tl.to(b.im, { y: -dist, duration: d - 1.2, ease: "power2.inOut" }, t + 0.9); }
        if (bgw) tl.fromTo(bgw, { xPercent: 10 }, { xPercent: -25, ease: "none", duration: d + 0.6, immediateRender: false }, t);
        if (r) blockIn(tl, r, t + 0.55, spec);
      },
    };
  };

  S.phone = (spec, c) => {
    const r = block(c, spec, { size: 15 });
    const m = mid(c);
    const p = phone(c, spec.image); m.appendChild(p.el);
    let dist = 0;
    return {
      layout() { place(p.el, m, PHONE_AR, { ax: spec.align ?? 0.5, ay: 0 }); dist = Math.max(0, (p.im.naturalHeight / p.im.naturalWidth) * p.scr.clientWidth - p.scr.clientHeight); },
      anim(tl, t, d) {
        blockIn(tl, r, t + 0.15, spec);
        tl.from(p.el, { y: 900, rotate: spec.tilt ?? -8, duration: 1.1, ease: "expo.out" }, t + 0.1);
        if (spec.scroll !== 0) tl.fromTo(p.im, { y: 0 }, { y: -dist * (spec.scroll ?? 0.55), duration: d - 0.9, ease: "power2.inOut", immediateRender: false }, t + 0.6);
      },
    };
  };

  S.phoneCard = (spec, c) => {
    const r = block(c, spec, { size: 15 });
    const m = mid(c);
    const p = phone(c, spec.image); m.appendChild(p.el);
    const k = spec.card || {};
    const card = add(m, h("div", { class: "card", style: { position: "absolute", padding: "3.6rem", width: "54rem" } },
      `<p class="mono" style="font-size:2rem;color:#888">${R.md(k.label || "")}</p><p class="ty" style="font-size:4rem;font-weight:700;margin-top:1.2rem;min-height:5rem"></p>` +
      (k.label2 ? `<div style="height:.2rem;background:#ddd;margin:2.4rem 0"></div><p class="mono" style="font-size:2rem;color:#888">${R.md(k.label2)}</p><div style="height:1rem;border-radius:.5rem;background:#eee;margin-top:2rem;position:relative"><b class="sl" style="position:absolute;left:0;top:0;bottom:0;width:0;background:var(--accent);border-radius:.5rem"></b></div>` : "") +
      (k.button ? `<div class="btn" style="margin-top:3.4rem;display:inline-flex;background:var(--accent);color:#fff;padding:1.8rem 3rem;border-radius:999px;font-weight:700;font-size:2.8rem">${R.md(k.button)}</div>` : "")));
    return {
      layout() { const s = place(p.el, m, PHONE_AR, { ax: 0.05, ay: 0 }); card.style.left = Math.min(m.clientWidth - card.offsetWidth, s.w * 0.72) + "px"; card.style.top = s.h * 0.34 + "px"; },
      anim(tl, t, d) {
        blockIn(tl, r, t + 0.1, spec);
        tl.from(p.el, { x: -500, rotate: -6, duration: 1 }, t + 0.2).from(card, { x: 500, rotate: 6, opacity: 0, duration: 1 }, t + 0.45);
        const txt = k.typed || "", o = { n: 0 }, ty = $(".ty", card);
        tl.fromTo(o, { n: 0 }, { n: txt.length, duration: Math.min(1.4, txt.length * 0.05), ease: "none", immediateRender: false, onUpdate: () => (ty.textContent = txt.slice(0, Math.round(o.n)) + (o.n < txt.length ? "|" : "")) }, t + 1.0);
        if ($(".sl", card)) tl.to($(".sl", card), { width: (k.slider ?? 0.7) * 100 + "%", duration: 0.7, ease: "power2.out" }, t + 2.0);
        if ($(".btn", card)) tl.to($(".btn", card), { scale: 0.92, duration: 0.12, yoyo: true, repeat: 1, ease: "power1.inOut" }, t + Math.min(d - 0.5, 2.6));
      },
    };
  };

  S.rows = (spec, c) => {
    c.safe.style.justifyContent = "center"; c.safe.style.left = "0"; c.safe.style.right = "0"; c.safe.style.gap = "1.6rem";
    const items = spec.items || [];
    const rows = items.map((it) => {
      const row = add(c.safe, h("div", { style: { position: "relative", overflow: "hidden", flex: "1 1 0", minHeight: 0 } }));
      if (it.image) row.appendChild(h("div", { "data-bg": c.src(it.image), style: { position: "absolute", inset: "-10% -20%", backgroundImage: `url("${c.src(it.image)}")`, backgroundSize: "cover", backgroundPosition: "center", filter: "brightness(.32) saturate(1.1) blur(3px)" } }));
      else row.style.background = it.color || "var(--accent2)";
      const w = add(row, c.headline([it.label], { size: spec.size || 19 })); Object.assign(w.style, { position: "absolute", left: "7rem", right: "4rem", bottom: "2rem", "--fg": "#fff" });
      return { row, w, bg: row.firstChild };
    });
    let ch = null; if (spec.chip) { ch = add(c.safe, h("div", { style: { padding: "1.6rem 8rem 0" } }, c.chip(spec.chip, "noi").outerHTML)); ch.style.flex = "0 0 auto"; }
    return { anim(tl, t, d) {
      const step = spec.step || c.beat;
      rows.forEach((o, i) => { tl.from(o.row, { xPercent: i % 2 ? 100 : -100, duration: 0.7, ease: "expo.out" }, t + 0.25 + i * step); tl.from($(".ln>.in", o.w), { xPercent: i % 2 ? -30 : 30, opacity: 0, duration: 0.9 }, t + 0.4 + i * step); if (o.bg && o.bg.dataset && o.bg.dataset.bg) tl.fromTo(o.bg, { xPercent: i % 2 ? -6 : 6 }, { xPercent: i % 2 ? 6 : -6, ease: "none", duration: d + 0.6, immediateRender: false }, t); });
      if (ch) tl.from(ch, { y: 30, opacity: 0, duration: 0.6 }, t + 0.3 + rows.length * step);
    } };
  };

  S.fill = (spec, c) => {
    c.safe.style.justifyContent = "center";
    const r = block(c, { chip: spec.chip }, {});
    const words = (spec.words || []).map((w, i) => {
      const box = add(c.safe, h("div", { style: { position: "relative" } }));
      const o = add(box, c.headline([w], { size: spec.size || 21.5 })); o.style.setProperty("--fg", "rgba(128,128,128,.55)"); $(".in", o).classList.add("outl");
      const f = add(box, c.headline([w], { size: spec.size || 21.5 })); Object.assign(f.style, { position: "absolute", left: 0, top: 0, width: "100%", clipPath: "inset(0 100% 0 0)" });
      if (i === spec.words.length - 1 && spec.accentLast !== false) $(".in", f).classList.add("acc");
      return { box, o, f };
    });
    let cap = spec.caption ? add(c.safe, h("p", { class: "mono small" }, R.md(spec.caption))) : null;
    return {
      layout() { words.forEach((w) => { w.f.style.fontSize = w.o.style.fontSize; }); },
      anim(tl, t, d) {
        blockIn(tl, r, t + 0.2, {});
        tl.from(words.map((w) => w.box), { x: 120, opacity: 0, stagger: 0.12, duration: 0.8 }, t + 0.1);
        const step = Math.min(0.75, (d - 1.4) / Math.max(1, words.length));
        words.forEach((w, i) => tl.to(w.f, { clipPath: "inset(0 0% 0 0)", duration: 0.9, ease: "power2.inOut" }, t + 0.6 + i * step));
        if (cap) tl.from(cap, { opacity: 0, y: 20, duration: 0.6 }, t + 0.6 + words.length * step);
      },
    };
  };

  const PATHS = {
    route: "M80 640 C 160 420, 300 660, 380 460 S 560 160, 660 300 S 860 420, 820 120",
    growth: "M60 680 L 200 600 L 300 630 L 420 470 L 520 500 L 650 300 L 760 330 L 860 100",
    pulse: "M40 400 H 260 L 320 220 L 390 600 L 450 300 L 500 400 H 880",
  };
  S.lineDraw = (spec, c) => {
    const r = block(c, spec, { size: 15 });
    let tabs = null;
    if (spec.tabs) { tabs = add(c.safe, h("div", { class: "row" })); spec.tabs.forEach((x, i) => tabs.appendChild(h("span", { class: "chip noi " + (i === 0 ? "" : "o") }, R.md(x)))); }
    const m = mid(c);
    const NS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(NS, "svg"); svg.setAttribute("viewBox", "0 0 920 760"); svg.setAttribute("preserveAspectRatio", "xMidYMid meet"); Object.assign(svg.style, { position: "absolute", inset: 0, width: "100%", height: "100%" });
    svg.innerHTML = `<defs><pattern id="gp${c.index}" width="46" height="46" patternUnits="userSpaceOnUse"><path d="M46 0H0V46" fill="none" stroke="currentColor" stroke-opacity=".14"/></pattern></defs><rect width="920" height="760" fill="url(#gp${c.index})" rx="24"/><path class="rt" d="${PATHS[spec.path] || spec.path || PATHS.route}" fill="none" stroke="currentColor" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/><circle class="dt" r="26" fill="var(--accent)" stroke="currentColor" stroke-width="8"/>` +
      (spec.startLabel ? `<text x="60" y="730" fill="currentColor" font-family="Mono" font-size="26">${spec.startLabel}</text>` : "") + (spec.endLabel ? `<text x="680" y="70" fill="currentColor" font-family="Mono" font-size="26">${spec.endLabel}</text>` : "");
    svg.style.color = "var(--fg)"; m.appendChild(svg);
    const ct = spec.counter || {};
    const foot = add(c.safe, h("div", { style: { display: "flex", justifyContent: "space-between", alignItems: "flex-end" } }, `<span class="mono" style="font-size:2.8rem">${R.md(ct.label || "")}</span><span class="disp cnt" style="font-size:15rem">0</span>`));
    return {
      anim(tl, t, d) {
        blockIn(tl, r, t + 0.1, spec);
        if (tabs) { tl.from(tabs.children, { y: 30, opacity: 0, stagger: 0.08, duration: 0.6 }, t + 0.4); if (spec.switchTo != null) { const ch = tabs.children; tl.set(ch[0], { className: "chip noi o" }, t + d * 0.5).set(ch[spec.switchTo], { className: "chip noi" }, t + d * 0.5); } }
        const rt = $(".rt", svg), dt = $(".dt", svg), L = rt.getTotalLength(); rt.style.strokeDasharray = L;
        const p = { v: 0 }, cnt = $(".cnt", foot), dec = ct.decimals ?? 1, to = ct.to ?? 10, unit = ct.unit || "";
        const upd = () => { const q = rt.getPointAtLength(p.v * L); dt.setAttribute("cx", q.x); dt.setAttribute("cy", q.y); rt.style.strokeDashoffset = L * (1 - p.v); cnt.innerHTML = (p.v * to).toFixed(dec) + `<small style="font-size:.4em">${unit}</small>`; };
        tl.fromTo(p, { v: 0 }, { v: 1, duration: Math.min(2.4, d - 0.9), ease: "power2.inOut", onUpdate: upd, onStart: upd, immediateRender: false }, t + 0.6);
        tl.call(upd, null, t);
      },
    };
  };

  S.grid = (spec, c) => {
    const r = block(c, spec, { size: 17 });
    const m = mid(c);
    const cols = spec.cols || 3, imgs = spec.images || [];
    const g = add(m, h("div", { style: { position: "absolute", inset: 0, display: "grid", gridTemplateColumns: `repeat(${cols},1fr)`, gridAutoRows: "1fr", gap: "1.6rem" } }));
    const tiles = imgs.map((p) => add(g, h("div", { class: "tile", "data-bg": c.src(p), style: { backgroundImage: `url("${c.src(p)}")` } })));
    let chips = null; if (spec.chips) { chips = add(c.safe, h("div", { class: "row" })); spec.chips.forEach((x, i) => chips.appendChild(h("span", { class: "chip noi " + (i === 0 ? "a" : "") }, R.md(x)))); }
    return { anim(tl, t, d) {
      blockIn(tl, r, t + 0.1, spec);
      tiles.forEach((el, i) => tl.from(el, { y: 300 + i * 40, scale: 0.6, rotate: i % 2 ? 6 : -6, opacity: 0, duration: 0.8 }, t + 0.35 + i * 0.1));
      if (chips) tl.from(chips.children, { y: 30, opacity: 0, stagger: 0.07, duration: 0.5 }, t + 1.2);
      if (spec.pop != null && tiles[spec.pop]) tl.to(tiles[spec.pop], { scale: 1.12, zIndex: 5, duration: 0.5, ease: "back.out(2)" }, t + Math.min(2, d - 0.8));
    } };
  };

  S.devices = (spec, c) => {
    const r = block(c, spec, { size: 15 });
    const m = mid(c);
    const d1 = spec.desktop ? browser(c, spec.desktop, spec.desktopLabel || "1440px") : null;
    const tb = spec.tablet ? h("div", { class: "tablet" }) : null; if (tb) add(add(tb, h("div", { class: "scr" })), img(c, spec.tablet));
    const ph = spec.phone ? phone(c, spec.phone) : null;
    [d1 && d1.el, tb, ph && ph.el].forEach((x) => x && m.appendChild(x));
    const range = spec.range || [360, 1920];
    const foot = add(c.safe, h("div", { style: { display: "flex", justifyContent: "space-between" } }, `<span class="mono" style="font-size:3rem">${R.md(spec.label || "Tested")}</span><span class="mono" style="font-size:3rem"><b class="rw">${range[0]}</b>px → ${range[1]}px</span>`));
    return {
      layout() {
        const W = m.clientWidth, H = m.clientHeight;
        if (d1) { const w = W * 0.86; d1.el.style.width = w + "px"; d1.el.style.height = w / 1.6 + 46 + "px"; d1.el.style.left = "-2rem"; d1.el.style.top = H * 0.02 + "px"; }
        if (tb) { const hh = Math.min(H * 0.62, W * 0.62); tb.style.height = hh + "px"; tb.style.width = hh * 0.75 + "px"; tb.style.left = W * 0.38 + "px"; tb.style.top = H - hh - H * 0.08 + "px"; }
        if (ph) { const hh = Math.min(H * 0.6, W * 0.9); ph.el.style.height = hh + "px"; ph.el.style.width = hh * PHONE_AR + "px"; ph.el.style.borderRadius = "4.4rem"; ph.el.style.padding = "1.2rem"; ph.scr.style.borderRadius = "3.4rem"; ph.el.style.left = W - hh * PHONE_AR + 1 * R.u10 + "px"; ph.el.style.top = H - hh + "px"; $(".notch", ph.el).style.display = "none"; }
      },
      anim(tl, t, d) {
        blockIn(tl, r, t + 0.1, spec);
        [d1 && d1.el, tb, ph && ph.el].filter(Boolean).forEach((x, i) => tl.from(x, { y: 500 + i * 100, opacity: 0, duration: 1 }, t + 0.3 + i * 0.25));
        const o = { w: range[0] }, el = $(".rw", foot);
        tl.fromTo(o, { w: range[0] }, { w: range[1], duration: Math.min(2, d - 1), ease: "power2.inOut", immediateRender: false, onUpdate: () => (el.textContent = Math.round(o.w)) }, t + 0.8);
      },
    };
  };

  S.chips = (spec, c) => {
    const r = block(c, Object.assign({}, spec, { body: null }), { size: 17 });
    const box = add(c.safe, h("div", { style: { display: "flex", flexWrap: "wrap", gap: "2.2rem" } }));
    (spec.items || []).forEach((x, i) => box.appendChild(h("span", { class: "pill " + (i % 3 === 1 ? "a" : "") }, R.md(x))));
    const body = spec.body ? add(c.safe, h("p", { class: "body" }, R.md(spec.body))) : null;
    return { anim(tl, t) {
      blockIn(tl, r, t + 0.1, spec);
      [...box.children].forEach((s, i) => tl.from(s, { y: -900, rotate: i % 2 ? 14 : -12, duration: 0.9, ease: "bounce.out" }, t + 0.3 + i * 0.12));
      if (body) tl.from(body, { opacity: 0, y: 30, duration: 0.7 }, t + 0.5 + box.children.length * 0.12);
    } };
  };

  S.stats = (spec, c) => {
    const r1 = block(c, { chip: spec.chip }, {});
    const g = add(c.safe, h("div", { style: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "2.8rem", flex: "1 1 auto", minHeight: 0 } }));
    const items = (spec.items || []).map((it) => {
      const card = add(g, h("div", { style: { position: "relative", borderRadius: "3rem", background: "rgba(127,127,127,.12)", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: "1rem", padding: "2rem" } }));
      const col = it.color || (it.good ? "#2ecc71" : "var(--accent)");
      const ring = it.ring != null ? `<svg viewBox="0 0 200 200" style="position:absolute;inset:0;width:100%;height:100%;transform:rotate(-90deg)"><circle cx="100" cy="100" r="86" fill="none" stroke="rgba(127,127,127,.25)" stroke-width="12"/><circle class="rg" cx="100" cy="100" r="86" fill="none" stroke="${col}" stroke-width="12" stroke-linecap="round" stroke-dasharray="540.4" stroke-dashoffset="540.4"/></svg>` : "";
      card.innerHTML = `<div class="rw" style="position:relative;height:66%;aspect-ratio:1;display:grid;place-items:center">${ring}<b class="disp v" style="font-size:11rem;position:relative">0</b></div><span class="mono" style="font-size:2.3rem;color:var(--fg2);text-align:center">${R.md(it.label)}</span>`;
      return { card, it };
    });
    const r2 = spec.lines ? block(c, { lines: spec.lines }, { size: 13 }) : null;
    return { anim(tl, t) {
      blockIn(tl, r1, t + 0.2, {});
      tl.from(items.map((x) => x.card), { y: 200, opacity: 0, stagger: 0.1, duration: 0.8 }, t + 0.2);
      items.forEach(({ card, it }, i) => {
        const v = $(".v", card), o = { v: 0 }, to = Number(it.value), dec = it.decimals || 0;
        tl.fromTo(o, { v: 0 }, { v: to, duration: 1.4, ease: "power3.out", immediateRender: false, onUpdate: () => (v.textContent = (it.prefix || "") + o.v.toFixed(dec) + (it.suffix || "")) }, t + 0.5 + i * 0.12);
        tl.call(() => (v.textContent = (it.prefix || "") + (0).toFixed(dec) + (it.suffix || "")), null, t);
        const rg = $(".rg", card); if (rg) tl.to(rg, { strokeDashoffset: 540.4 * (1 - it.ring), duration: 1.4, ease: "power3.out" }, t + 0.5 + i * 0.12);
      });
      if (r2) blockIn(tl, r2, t + 1.6, {});
    } };
  };

  const ICONS = {
    lock: '<svg viewBox="0 0 200 240"><path class="sh" d="M50 110V70a50 50 0 0 1 100 0v40" fill="none" stroke="currentColor" stroke-width="22" stroke-linecap="round"/><rect x="20" y="105" width="160" height="125" rx="26" fill="currentColor"/><circle cx="100" cy="160" r="16" fill="var(--bgc)"/><rect x="93" y="160" width="14" height="36" rx="7" fill="var(--bgc)"/></svg>',
    bolt: '<svg viewBox="0 0 200 240"><path d="M120 10 30 140h60l-20 90 100-140h-62z" fill="currentColor"/></svg>',
    shield: '<svg viewBox="0 0 200 240"><path d="M100 10 20 40v70c0 60 35 100 80 120 45-20 80-60 80-120V40z" fill="currentColor"/><path d="m60 120 30 30 55-60" fill="none" stroke="var(--bgc)" stroke-width="18" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    search: '<svg viewBox="0 0 200 240"><circle cx="85" cy="100" r="60" fill="none" stroke="currentColor" stroke-width="22"/><path d="m130 145 50 50" stroke="currentColor" stroke-width="26" stroke-linecap="round"/></svg>',
    spark: '<svg viewBox="0 0 200 240"><path d="M100 10c8 60 30 82 90 90-60 8-82 30-90 90-8-60-30-82-90-90 60-8 82-30 90-90z" fill="currentColor"/></svg>',
  };
  S.checklist = (spec, c) => {
    c.safe.style.justifyContent = "center";
    const ic = spec.icon ? add(c.safe, h("div", { style: { width: "22rem", color: "var(--fg)" } }, ICONS[spec.icon] || "")) : null;
    const r = block(c, spec, { size: 18 });
    const list = add(c.safe, h("div", {}));
    (spec.items || []).forEach((x) => list.appendChild(h("div", { style: { display: "flex", gap: "2.8rem", alignItems: "center", fontSize: "5.2rem", fontWeight: 700, padding: "2.6rem 0", borderTop: ".2rem solid var(--line)" } }, `<b style="display:grid;place-items:center;width:6.4rem;height:6.4rem;flex:0 0 6.4rem;border-radius:50%;background:var(--fg);color:var(--bgc);font-size:3.6rem">✓</b><span>${R.md(x)}</span>`)));
    return { anim(tl, t) {
      if (ic) { tl.from(ic, { scale: 0, rotate: -20, duration: 0.7, ease: "back.out(2)" }, t + 0.15); const sh = $(".sh", ic); if (sh) tl.fromTo(sh, { y: -30 }, { y: 0, duration: 0.25, ease: "power4.in", immediateRender: false }, t + 0.75); }
      blockIn(tl, r, t + 0.25, spec, { stagger: 0.1 });
      tl.from(list.children, { x: -200, opacity: 0, stagger: 0.12, duration: 0.6 }, t + 0.7);
    } };
  };

  S.search = (spec, c) => {
    const r = block(c, spec, { size: 15 });
    const res = spec.result || {};
    const card = add(c.safe, h("div", { class: "card", style: { padding: "4rem 4.4rem" } },
      `<div style="display:flex;align-items:center;gap:1.8rem;height:8.4rem;border-radius:999px;border:.2rem solid #e3e3e3;padding:0 3.4rem;font-size:3.4rem;color:#333"><svg width="34" height="34" viewBox="0 0 24 24"><circle cx="10" cy="10" r="7" stroke="#888" stroke-width="2.5" fill="none"/><path d="M15 15l6 6" stroke="#888" stroke-width="2.5"/></svg><span class="q"></span></div>` +
      `<div class="res" style="margin-top:4.4rem"><p style="font-size:2.4rem;color:#555">${R.md(res.url || "")}</p><p style="font-size:4.4rem;color:#1a0dab;font-weight:600;margin-top:.8rem;line-height:1.15">${R.md(res.title || "")}</p><p style="font-size:2.8rem;color:#444;margin-top:1.2rem;line-height:1.4">${R.md(res.desc || "")}</p><div style="display:flex;gap:1.4rem;margin-top:2.2rem;flex-wrap:wrap">${(res.links || []).map((l) => `<span style="font-size:2.4rem;padding:1rem 2.2rem;border-radius:999px;background:#f1f1f1;color:#1a0dab">${R.md(l)}</span>`).join("")}</div></div>`));
    let chips = null; if (spec.chips) { chips = add(c.safe, h("div", { class: "row" })); spec.chips.forEach((x, i) => chips.appendChild(h("span", { class: "chip noi " + (i % 3 === 2 ? "a" : "") }, R.md(x)))); }
    return { anim(tl, t) {
      blockIn(tl, r, t + 0.1, spec);
      tl.from(card, { y: 200, opacity: 0, duration: 0.8 }, t + 0.3);
      const q = spec.query || "", o = { n: 0 }, qe = $(".q", card);
      tl.fromTo(o, { n: 0 }, { n: q.length, duration: Math.min(1, q.length * 0.045), ease: "none", immediateRender: false, onUpdate: () => (qe.textContent = q.slice(0, Math.round(o.n))) }, t + 0.6);
      tl.call(() => (qe.textContent = ""), null, t);
      tl.from($(".res", card), { opacity: 0, y: 30, duration: 0.6 }, t + 1.5);
      if (chips) tl.from(chips.children, { scale: 0, stagger: 0.07, duration: 0.5, ease: "back.out(2)" }, t + 1.7);
    } };
  };

  S.montage = (spec, c) => {
    c.safe.style.left = "0"; c.safe.style.right = "0"; c.safe.style.bottom = "0";
    const box = add(c.safe, h("div", { class: "mid", style: { borderRadius: "3.6rem 3.6rem 0 0", overflow: "hidden" } }));
    const frames = (spec.images || []).map((p) => add(box, h("div", { "data-bg": c.src(p), style: { position: "absolute", inset: 0, backgroundImage: `url("${c.src(p)}")`, backgroundSize: "cover", backgroundPosition: "center top", visibility: "hidden" } })));
    const num = spec.counter !== false ? add(c.el, h("div", { class: "disp", style: { position: "absolute", right: "7rem", bottom: "24rem", fontSize: "16rem", color: "#fff", textShadow: "0 1rem 4rem rgba(0,0,0,.5)", zIndex: 5, "--fg": "#fff" } }, "01")) : null;
    const ch = spec.chip ? add(c.el, h("div", { style: { position: "absolute", left: "8rem", bottom: "27rem", zIndex: 5 } }, c.chip(spec.chip, "a").outerHTML)) : null;
    return { anim(tl, t) {
      const step = (spec.beatsEach || 1) * c.beat;
      frames.forEach((f, i) => {
        tl.set(f, { visibility: "visible" }, t + i * step); if (i < frames.length - 1) tl.set(f, { visibility: "hidden" }, t + (i + 1) * step);
        tl.fromTo(f, { scale: 1.15 }, { scale: 1, duration: step, ease: "power2.out", immediateRender: false }, t + i * step);
        if (num) tl.set(num, { textContent: String(i + 1).padStart(2, "0") }, t + i * step);
        if (i > 0) tl.fromTo("#flash", { opacity: 0.4 }, { opacity: 0, duration: 0.18, immediateRender: false }, t + i * step);
      });
      if (ch) tl.from(ch, { y: 40, opacity: 0, duration: 0.5 }, t + 0.3);
    } };
  };

  S.cta = (spec, c) => {
    c.safe.style.justifyContent = spec.valign || "center";
    const r = block(c, spec, { size: 17 });
    const btn = spec.button ? add(c.safe, h("div", {}, `<span class="pill a">${R.md(spec.button)}</span>`)) : null;
    return { anim(tl, t) { blockIn(tl, r, t + 0.2, spec, { stagger: 0.2 }); if (btn) tl.from(btn, { scale: 0.6, opacity: 0, duration: 0.7, ease: "back.out(2)" }, t + 1.5); } };
  };

  S.outro = (spec, c) => {
    c.safe.style.justifyContent = "center"; c.safe.style.alignItems = "center"; c.safe.style.gap = "6rem";
    const light = spec.light; const b = c.brand;
    const m = add(c.safe, img(c, light ? b.markLight : b.mark, "", { width: (spec.markSize || 22) + "rem" }));
    const w = b.word ? add(c.safe, img(c, light ? b.wordLight : b.word, "", { width: "92%" })) : null;
    const tg = b.tag ? add(c.safe, img(c, light ? b.tagLight : b.tag, "", { width: "66%" })) : null;
    const foot = add(c.safe, h("div", { style: { display: "flex", flexDirection: "column", alignItems: "center", gap: "2.6rem", marginTop: "4rem" } }));
    if (spec.chip) foot.appendChild(h("span", { class: "chip", style: { fontSize: "3rem", padding: "2.2rem 4rem" } }, "<i></i>" + R.md(spec.chip)));
    if (spec.url) foot.appendChild(h("span", { class: "mono", style: { fontSize: "3.2rem", color: "var(--fg2)" } }, R.md(spec.url)));
    return { anim(tl, t, d) {
      tl.from(m, { scale: 0, rotate: -90, duration: 0.9, ease: "back.out(1.8)" }, t + 0.2);
      if (w) tl.from(w, { clipPath: "inset(0 100% 0 0)", duration: 1, ease: "expo.inOut" }, t + 0.5);
      if (tg) tl.from(tg, { opacity: 0, y: 20, duration: 0.7 }, t + 1.2);
      tl.from(foot.children, { opacity: 0, y: 30, stagger: 0.15, duration: 0.7 }, t + 1.6);
    } };
  };

  S.quote = (spec, c) => {
    c.safe.style.justifyContent = "center";
    const q = add(c.safe, h("div", { class: "disp acc", style: { fontFamily: "Serif", fontSize: "34rem", lineHeight: ".6", height: "14rem" } }, "“"));
    const r = block(c, { lines: spec.lines }, { size: spec.size || 11 });
    const who = add(c.safe, h("p", { class: "mono", style: { fontSize: "2.8rem", color: "var(--fg2)" } }, R.md((spec.author || "") + (spec.role ? " · " + spec.role : ""))));
    return { anim(tl, t) { tl.from(q, { y: -80, opacity: 0, duration: 0.7 }, t + 0.1); blockIn(tl, r, t + 0.3, spec, { fx: spec.textFx || "blur", stagger: 0.14 }); tl.from(who, { opacity: 0, x: -40, duration: 0.6 }, t + 1.6); } };
  };

  S.compare = (spec, c) => {
    const r = block(c, spec, { size: 14 });
    const m = mid(c, ""); m.style.borderRadius = "3rem"; m.style.overflow = "hidden";
    const a = add(m, h("div", { "data-bg": c.src(spec.before), style: { position: "absolute", inset: 0, backgroundImage: `url("${c.src(spec.before)}")`, backgroundSize: "cover", backgroundPosition: "center top", filter: "grayscale(.6)" } }));
    const b = add(m, h("div", { "data-bg": c.src(spec.after), style: { position: "absolute", inset: 0, backgroundImage: `url("${c.src(spec.after)}")`, backgroundSize: "cover", backgroundPosition: "center top", clipPath: "inset(0 0 0 100%)" } }));
    const bar = add(m, h("div", { style: { position: "absolute", top: 0, bottom: 0, left: "100%", width: ".6rem", background: "#fff", boxShadow: "0 0 3rem rgba(0,0,0,.5)" } }));
    const la = add(m, h("span", { class: "chip noi", style: { position: "absolute", left: "2.4rem", top: "2.4rem" } }, R.md((spec.labels || ["Before"])[0])));
    const lb = add(m, h("span", { class: "chip a noi", style: { position: "absolute", right: "2.4rem", top: "2.4rem" } }, R.md((spec.labels || [, "After"])[1] || "After")));
    return { anim(tl, t, d) {
      blockIn(tl, r, t + 0.1, spec);
      tl.from(m, { y: 300, opacity: 0, duration: 0.9 }, t + 0.2);
      const s = { p: 1 }; const upd = () => { b.style.clipPath = `inset(0 0 0 ${s.p * 100}%)`; bar.style.left = s.p * 100 + "%"; };
      tl.fromTo(s, { p: 1 }, { p: 0, duration: Math.min(2, d - 1.2), ease: "power3.inOut", onUpdate: upd, immediateRender: false }, t + 0.9);
      tl.call(upd, null, t); tl.from(lb, { opacity: 0, duration: 0.4 }, t + 1.6);
    } };
  };

  S.ticker = (spec, c) => {
    c.safe.style.left = "-20rem"; c.safe.style.right = "-20rem"; c.safe.style.justifyContent = "center"; c.safe.style.gap = "2rem";
    const rows = (spec.rows || [["Design", "Build", "Launch"]]).map((words, i) => {
      const row = add(c.safe, h("div", { class: "disp", style: { whiteSpace: "nowrap", fontSize: (spec.size || 16) + "rem", transform: `rotate(${spec.rotate ?? -6}deg)`, padding: "2rem 0", background: i % 2 ? "var(--accent)" : "transparent", color: i % 2 ? "#fff" : "var(--fg)" } }));
      const txt = (words.join("  ×  ") + "  ×  ").repeat(4);
      row.innerHTML = `<span class="mv" style="display:inline-block">${R.md(txt)}</span>`;
      return row;
    });
    const r = spec.lines ? block(c, { lines: spec.lines }, { size: 12 }) : null;
    return { anim(tl, t, d) { rows.forEach((row, i) => tl.fromTo($(".mv", row), { xPercent: i % 2 ? -40 : 0 }, { xPercent: i % 2 ? 0 : -40, ease: "none", duration: d + 0.8, immediateRender: false }, t - 0.4)); if (r) blockIn(tl, r, t + 0.4, {}); } };
  };

  S.callouts = (spec, c) => {
    const r = block(c, spec, { size: 13 });
    const m = mid(c); m.style.overflow = "hidden"; m.style.borderRadius = "3rem";
    const inner = add(m, h("div", { style: { position: "absolute", left: 0, top: 0, width: "100%", transformOrigin: "0 0" } }));
    const pic = add(inner, img(c, spec.image, "", { width: "100%", display: "block" }));
    const pins = (spec.pins || []).map((p) => add(inner, h("div", { style: { position: "absolute", left: p.x * 100 + "%", top: p.y * 100 + "%", display: "flex", flexDirection: p.side === "left" ? "row-reverse" : "row", alignItems: "center", gap: "1.4rem", whiteSpace: "nowrap" } }, `<i style="display:block;width:4rem;height:4rem;flex:0 0 4rem;border-radius:50%;background:var(--accent);box-shadow:0 0 0 1.2rem color-mix(in srgb,var(--accent) 35%,transparent)"></i><span class="chip noi" style="background:#0D0D0D;color:#fff">${R.md(p.label)}</span>`)));
    let iw = 0, ih = 0, oy = 0, z0 = 1;
    return {
      layout() {
        iw = m.clientWidth; ih = iw * (pic.naturalHeight / pic.naturalWidth);
        z0 = Math.max(1, m.clientHeight / ih);                      // base zoom so the image always fills the frame
        oy = 0; inner.style.height = ih + "px";
        const f = spec.focus || { x: 0.5, y: 0.5 }; const cl = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
        gsap.set(inner, { scale: z0, x: cl(m.clientWidth / 2 - f.x * iw * z0, m.clientWidth - iw * z0, 0), y: cl(m.clientHeight / 2 - f.y * ih * z0, m.clientHeight - ih * z0, 0) });
        pins.forEach((el, i) => { const left = spec.pins[i].side === "left"; gsap.set(el, { xPercent: left ? -100 : 0, x: left ? 20 : -20, yPercent: -50, transformOrigin: left ? `${el.offsetWidth - 20}px 50%` : "20px 50%", scale: 1 / z0 }); });
      },
      anim(tl, t, d) {
        blockIn(tl, r, t + 0.1, spec);
        tl.from(m, { opacity: 0, y: 200, duration: 0.8 }, t + 0.2);
        const step = (d - 1.2) / Math.max(1, pins.length);
        const mw = m.clientWidth, mh = m.clientHeight;
        const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
        pins.forEach((p, i) => { const sp = spec.pins[i]; const tt = t + 0.8 + i * step; const z = Math.max(z0, sp.zoom || z0 * 1.3);
          const x = clamp(mw / 2 - sp.x * iw * z, mw - iw * z, 0), y = clamp(mh / 2 - sp.y * ih * z, mh - ih * z, 0);
          const left = sp.side ? sp.side === "left" : (x + sp.x * iw * z) > mw / 2;
          p.style.flexDirection = left ? "row-reverse" : "row";
          gsap.set(p, { xPercent: left ? -100 : 0, x: left ? 20 : -20, transformOrigin: left ? `${p.offsetWidth - 20}px 50%` : "20px 50%" });
          tl.to(inner, { scale: z, x, y, duration: 0.7, ease: "expo.inOut" }, tt);
          tl.to(pins, { scale: 1 / z, duration: 0.7, ease: "expo.inOut" }, tt);
          tl.from(p, { opacity: 0, duration: 0.4 }, tt + 0.4);
          tl.fromTo($("i", p), { scale: 0 }, { scale: 1, duration: 0.5, ease: "back.out(3)", immediateRender: true }, tt + 0.4);
          if (i > 0) tl.to(pins[i - 1], { opacity: 0, duration: 0.3 }, tt); });
      },
    };
  };

  S.bigNumber = (spec, c) => {
    c.safe.style.justifyContent = "center";
    const r1 = block(c, { chip: spec.chip }, {});
    const num = add(c.safe, h("div", { class: "disp acc", style: { fontSize: (spec.size || 46) + "rem", lineHeight: ".85" } }, "0"));
    const r2 = block(c, { lines: spec.lines, body: spec.body }, { size: 12 });
    return { anim(tl, t) {
      blockIn(tl, r1, t + 0.1, {});
      const o = { v: 0 }, to = Number(spec.value), dec = spec.decimals || 0;
      const set = () => (num.textContent = (spec.prefix || "") + o.v.toFixed(dec) + (spec.suffix || ""));
      tl.fromTo(o, { v: 0 }, { v: to, duration: 1.4, ease: "power3.out", onUpdate: set, immediateRender: false }, t + 0.3); tl.call(set, null, t);
      tl.from(num, { scale: 0.5, opacity: 0, duration: 0.8, ease: "expo.out", transformOrigin: "left bottom" }, t + 0.25);
      blockIn(tl, r2, t + 1.1, spec);
    } };
  };

  S.split = (spec, c) => {
    const r = block(c, spec, { size: 13 });
    const m = mid(c);
    const kind = spec.device || "plain";
    let dev;
    if (kind === "phone") { dev = phone(c, spec.image); m.appendChild(dev.el); }
    else if (kind === "browser") { dev = browser(c, spec.image, spec.url); m.appendChild(dev.el); }
    else { dev = { el: add(m, h("div", { class: "tile", "data-bg": c.src(spec.image), style: { position: "absolute", inset: 0, backgroundImage: `url("${c.src(spec.image)}")` } })) }; }
    return {
      layout() { if (kind === "phone") place(dev.el, m, PHONE_AR, { ax: spec.align ?? 0.5 }); else if (kind === "browser") place(dev.el, m, browserAR(1.6, m.clientWidth)); },
      anim(tl, t) { blockIn(tl, r, t + 0.1, spec); tl.from(dev.el, { y: 400, opacity: 0, duration: 1 }, t + 0.25); },
    };
  };

  /** Static cover / thumbnail layout (also usable as an opening scene). */
  S.cover = (spec, c) => {
    const r = block(c, spec, { size: spec.size || 20 });
    const m = mid(c);
    let dev = null;
    if (spec.image) { dev = spec.device === "browser" ? browser(c, spec.image, spec.url) : phone(c, spec.image); m.appendChild(dev.el); }
    return {
      layout() { if (!dev) return; if (spec.device === "browser") place(dev.el, m, browserAR(1.6, m.clientWidth), { ax: 1, ay: 1, maxW: 0.9 }); else { place(dev.el, m, PHONE_AR, { ax: spec.align ?? 0.92, ay: 0, maxH: 1.25 }); dev.el.style.transform = `rotate(${spec.tilt ?? 8}deg)`; } },
      anim(tl, t) { blockIn(tl, r, t + 0.2, spec, { stagger: 0.15 }); if (dev) tl.from(dev.el, { y: 600, duration: 1.1 }, t + 0.4); },
    };
  };

  /** News headline card: source + date, the headline, and what it means for the viewer. */
  S.newsCard = (spec, c) => {
    c.safe.style.justifyContent = spec.valign || "center";
    const top = add(c.safe, h("div", { class: "row", style: { justifyContent: "space-between" } }));
    const ch = spec.chip ? add(top, h("span", { class: "chip a" }, "<i></i>" + R.md(spec.chip))) : null;
    const meta = add(top, h("span", { class: "mono", style: { fontSize: "2.4rem", color: "var(--fg2)" } }, ""));
    const metaTxt = [spec.source, spec.date].filter(Boolean).join(" · ");
    const card = add(c.safe, h("div", { class: "card", style: { padding: "5rem 5rem 5.6rem", position: "relative", overflow: "hidden" } }));
    card.appendChild(h("div", { style: { position: "absolute", left: 0, top: 0, bottom: 0, width: "1.2rem", background: "var(--accent)" } }));
    if (spec.image) card.appendChild(h("div", { class: "tile", "data-bg": c.src(spec.image), style: { height: "34rem", marginBottom: "4rem", backgroundImage: `url("${c.src(spec.image)}")`, boxShadow: "none" } }));
    const head = c.headline(spec.lines || [], { size: spec.size || 12 }); head.style.setProperty("--fg", "#0D0D0D"); head.style.width = "100%"; card.appendChild(head);
    let take = null;
    if (spec.body) { take = add(c.safe, h("div", {}, `<p class="mono" style="font-size:2.4rem;color:var(--accent);margin-bottom:1.6rem">${R.md(spec.takeLabel || "What it means for you")}</p><p class="body">${R.md(spec.body)}</p>`)); }
    return { anim(tl, t, d) {
      if (ch) tl.from(ch, { y: -30, opacity: 0, duration: 0.5 }, t + 0.15);
      const o = { n: 0 }; tl.fromTo(o, { n: 0 }, { n: metaTxt.length, duration: Math.min(0.9, metaTxt.length * 0.03), ease: "none", immediateRender: false, onUpdate: () => (meta.textContent = metaTxt.slice(0, Math.round(o.n))) }, t + 0.3);
      tl.call(() => (meta.textContent = ""), null, t);
      tl.from(card, { y: 260, rotate: -3, opacity: 0, duration: 0.9 }, t + 0.25);
      R.textIn(tl, head, t + 0.6, spec.textFx || "rise", { stagger: 0.1 });
      if (take) tl.from(take, { opacity: 0, y: 40, duration: 0.8 }, t + 1.4);
    } };
  };

  /** A vs B comparison in two columns with a verdict. */
  S.versus = (spec, c) => {
    const r = block(c, { chip: spec.chip, lines: spec.lines }, { size: 13 });
    const grid = add(c.safe, h("div", { style: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "2.4rem", position: "relative", flex: "1 1 auto", minHeight: 0 } }));
    const col = (o, i) => {
      const el = add(grid, h("div", { style: { borderRadius: "3rem", padding: "4rem 3.6rem", background: i ? "var(--accent)" : "rgba(127,127,127,.14)", color: i ? "#fff" : "var(--fg)", display: "flex", flexDirection: "column", gap: "2.4rem" } }));
      const t = c.headline([o.title || ""], { size: 9 }); t.style.setProperty("--fg", i ? "#fff" : "var(--fg)"); el.appendChild(t);
      (o.points || []).forEach((pt) => el.appendChild(h("p", { class: "pt", style: { fontSize: "3.4rem", lineHeight: 1.25, fontWeight: 600, paddingTop: "2rem", borderTop: `.2rem solid ${i ? "rgba(255,255,255,.3)" : "var(--line)"}` } }, R.md(pt))));
      return el;
    };
    const a = col(spec.left || {}, 0), b = col(spec.right || {}, 1);
    const vs = add(grid, h("div", { class: "disp", style: { position: "absolute", left: "50%", top: "50%", transform: "translate(-50%,-50%)", width: "11rem", height: "11rem", borderRadius: "50%", background: "var(--fg)", color: "var(--bgc)", display: "grid", placeItems: "center", fontSize: "4.6rem", zIndex: 2 } }, "vs"));
    const verdict = spec.verdict ? add(c.safe, h("p", { class: "body" }, R.md(spec.verdict))) : null;
    return { anim(tl, t, d) {
      blockIn(tl, r, t + 0.1, spec);
      tl.from(a, { x: -400, opacity: 0, duration: 0.8 }, t + 0.35).from(b, { x: 400, opacity: 0, duration: 0.8 }, t + 0.35);
      tl.from(vs, { scale: 0, rotate: -180, duration: 0.7, ease: "back.out(2)" }, t + 0.7);
      const pa = $$(".pt", a), pb = $$(".pt", b), n = Math.max(pa.length, pb.length);
      for (let i = 0; i < n; i++) { const tt = t + 1.0 + i * 0.35; if (pa[i]) tl.from(pa[i], { opacity: 0, y: 30, duration: 0.5 }, tt); if (pb[i]) tl.from(pb[i], { opacity: 0, y: 30, duration: 0.5 }, tt + 0.12); }
      if (verdict) tl.from(verdict, { opacity: 0, y: 30, duration: 0.6 }, t + 1.2 + n * 0.35);
    } };
  };

  /** Code window that types itself, with light syntax colouring. */
  S.codeCard = (spec, c) => {
    c.safe.style.justifyContent = spec.valign || "center";
    const r = block(c, { chip: spec.chip, lines: spec.lines }, { size: 13 });
    const win = add(c.safe, h("div", { style: { borderRadius: "2.6rem", background: "#0f1115", boxShadow: "0 4rem 8rem rgba(0,0,0,.35)", overflow: "hidden" } }));
    win.innerHTML = `<div style="display:flex;align-items:center;gap:1rem;padding:2rem 2.6rem;background:#181b21"><i style="width:1.3rem;height:1.3rem;border-radius:50%;background:#ff5f57"></i><i style="width:1.3rem;height:1.3rem;border-radius:50%;background:#febc2e"></i><i style="width:1.3rem;height:1.3rem;border-radius:50%;background:#28c840"></i><span class="mono" style="margin-left:auto;font-size:2rem;color:#8b93a1">${R.md(spec.file || spec.lang || "")}</span></div><pre class="code" style="margin:0;padding:3.4rem 3.6rem;font:500 3rem/1.5 Mono,monospace;color:#e6e6e6;white-space:pre-wrap;min-height:${(spec.code || "").split("\n").length * 4.5 + 7}rem"></pre>`;
    const pre = $(".code", win);
    const KW = /\b(const|let|var|function|return|import|from|export|default|await|async|if|else|for|new|class|def|print|true|false|null)\b/g;
    const esc = (x) => x.replace(/&/g, "&amp;").replace(/</g, "&lt;");
    const paint = (txt) => esc(txt).replace(/(\/\/[^\n]*|#[^\n]*)/g, '<span style="color:#6a7385">$1</span>').replace(/("[^"\n]*"?|'[^'\n]*'?|`[^`\n]*`?)/g, '<span style="color:#a5d6a7">$1</span>').replace(KW, '<span style="color:#ff8a65">$1</span>');
    const cap = spec.caption2 ? add(c.safe, h("p", { class: "body" }, R.md(spec.caption2))) : null;
    return { anim(tl, t, d) {
      blockIn(tl, r, t + 0.1, spec);
      tl.from(win, { y: 300, opacity: 0, duration: 0.8 }, t + 0.3);
      const code = spec.code || "", o = { n: 0 };
      const upd = () => (pre.innerHTML = paint(code.slice(0, Math.round(o.n))) + (o.n < code.length ? '<span style="background:#e6e6e6">&nbsp;</span>' : ""));
      tl.fromTo(o, { n: 0 }, { n: code.length, duration: Math.min(d - 1.6, code.length * 0.025), ease: "none", onUpdate: upd, immediateRender: false }, t + 0.8);
      tl.call(upd, null, t);
      if (cap) tl.from(cap, { opacity: 0, y: 30, duration: 0.6 }, t + Math.max(1.2, d - 1.2));
    } };
  };

  /** Escape hatch for one-off ideas: spec.html (string), spec.css (string), spec.js = "function body(el, tl, t, d, c, R)" */
  S.custom = (spec, c) => {
    if (spec.css) document.head.appendChild(h("style", {}, spec.css));
    const r = block(c, spec, { size: spec.size || 16 });
    const box = add(c.safe, h("div", { class: "mid" }, spec.html || ""));
    const fn = spec.js ? new Function("el", "tl", "t", "d", "c", "R", spec.js) : null;
    return { anim(tl, t, d) { blockIn(tl, r, t + 0.1, spec); if (fn) fn(box, tl, t, d, c, R); } };
  };
})();
